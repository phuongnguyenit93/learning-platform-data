# BulkIngester, lỗi từng phần tử và kiểm soát backpressure

Khi ứng dụng phải ghi hàng nghìn hoặc hàng triệu document, gửi từng request index riêng lẻ tạo nhiều chi phí HTTP, serialization và điều phối shard. Bulk API gom nhiều thao tác index, create, update hoặc delete vào một request để tăng hiệu suất. Tuy nhiên, Bulk API không bảo đảm mọi thao tác trong request cùng thành công: một response có thể chứa hàng thành công xen lẫn hàng thất bại.

Java API Client cung cấp BulkIngester để gom thao tác theo số lượng, dung lượng và thời gian, tự gửi request, giới hạn số request đồng thời và tạo backpressure khi Elasticsearch xử lý chậm. Ứng dụng vẫn phải nhận diện lỗi ở từng item, quyết định thao tác nào được retry, lưu những lỗi cần xử lý thủ công và bảo đảm dữ liệu không bị ghi trùng hoặc ghi đè sai thứ tự.

Bài học này tập trung vào ba năng lực vận hành: cấu hình BulkIngester, xử lý đúng lỗi request-level và item-level, và điều tiết tốc độ ingest theo sức chịu tải thực tế của cluster.

## 1. Bulk API và vì sao response có thể thành công một phần

Bulk API nhận nhiều thao tác trong một request. Mỗi thao tác gồm một dòng metadata mô tả hành động và, tùy loại hành động, một dòng source hoặc payload tiếp theo. Định dạng truyền là NDJSON: mỗi JSON object nằm trên một dòng riêng, không pretty-print và dòng cuối cùng phải có newline.

Ví dụ:

~~~http
POST /orders-write/_bulk
Content-Type: application/x-ndjson

{ "index": { "_id": "order-1001" } }
{ "orderId": "order-1001", "status": "PAID", "amount": 125000 }
{ "index": { "_id": "order-1002" } }
{ "orderId": "order-1002", "status": "PENDING", "amount": 89000 }
{ "delete": { "_id": "order-1003" } }
~~~

Bulk API hỗ trợ bốn hành động chính:

| Hành động | Ý nghĩa | Dòng payload tiếp theo |
|---|---|---|
| index | Tạo document hoặc thay thế document cùng ID | Có |
| create | Chỉ tạo nếu ID chưa tồn tại | Có |
| update | Cập nhật một phần hoặc chạy script trên document | Có |
| delete | Xóa document theo ID | Không |

Bulk request không phải một transaction. Nếu một item lỗi mapping, item khác vẫn có thể ghi thành công. Response chứa errors và danh sách items theo cùng thứ tự với các thao tác gửi lên. Mỗi phần tử có status riêng; item thất bại có error mô tả loại lỗi và nguyên nhân.

Ví dụ response có một item thành công và một item lỗi:

~~~json
{
  "took": 18,
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "orders-000001",
        "_id": "order-1001",
        "status": 201,
        "result": "created"
      }
    },
    {
      "index": {
        "_index": "orders-000001",
        "_id": "order-1002",
        "status": 400,
        "error": {
          "type": "mapper_parsing_exception",
          "reason": "failed to parse field [amount]"
        }
      }
    }
  ]
}
~~~

HTTP request đã được Elasticsearch xử lý và trả response, nhưng ứng dụng vẫn phải kiểm tra errors và từng items. Không được coi HTTP 200 là bằng chứng mọi document đều đã được ghi thành công.

## 2. Hai loại lỗi phải phân biệt

### 2.1. Request-level failure

Request-level failure xảy ra khi Bulk request không thể được gửi hoặc không nhận được response hợp lệ. Ví dụ:

- Kết nối TCP bị đóng, DNS lỗi hoặc TLS handshake thất bại.
- Request timeout ở client hoặc gateway.
- Cluster trả lỗi toàn request như HTTP 429, HTTP 413 hoặc lỗi xác thực.
- Response không thể deserialize do lỗi giao thức hoặc dữ liệu trả về không hợp lệ.

Với request-level failure, ứng dụng có thể không biết Elasticsearch đã nhận và xử lý được bao nhiêu thao tác. Nếu kết nối bị đứt sau khi server đã thực hiện một phần request, retry toàn bộ request có thể gửi lại những thao tác đã thành công.

Trong Java API Client, BulkListener.afterBulk(..., Throwable failure) được gọi khi bulk request không thể gửi thành công. Callback này không có BulkResponse để xác định item nào đã ghi; hãy xem đây là tình huống có kết quả chưa chắc chắn và áp dụng chiến lược idempotency.

### 2.2. Item-level failure

Item-level failure xảy ra khi request được xử lý và có response, nhưng một hoặc nhiều thao tác riêng lẻ thất bại. Ví dụ:

- mapper_parsing_exception: giá trị document không phù hợp mapping.
- version_conflict_engine_exception: optimistic concurrency hoặc version conflict.
- document_missing_exception: update yêu cầu document không tồn tại.
- es_rejected_execution_exception: node từ chối công việc do quá tải.
- security_exception: user/API key thiếu quyền.

Trong trường hợp này, response cho biết item nào thành công và item nào thất bại. Chỉ đưa những item phù hợp vào retry queue; không gửi lại toàn bộ bulk một cách mù quáng.

### 2.3. Bảng phân loại nhanh

| Dấu hiệu | Phạm vi | Hướng xử lý |
|---|---|---|
| HTTP 200, errors=false | Request và mọi item thành công | Xác nhận batch hoàn tất |
| HTTP 200, errors=true | Một hoặc nhiều item thất bại | Duyệt items, phân loại từng lỗi |
| HTTP 429 toàn request | Server từ chối request do quá tải | Giảm tốc độ và retry có backoff |
| Item status 429 | Một thao tác bị từ chối do quá tải | Retry riêng item đó theo backoff |
| HTTP 400 toàn request | Request sai cú pháp hoặc payload không hợp lệ | Sửa request; không retry nguyên trạng |
| HTTP 413 | Request quá lớn | Chia nhỏ batch, kiểm tra document lớn |
| HTTP 401/403 | Xác thực hoặc phân quyền thất bại | Sửa credential/privilege |
| Timeout hoặc connection reset | Kết quả có thể chưa xác định | Retry có kiểm soát và bảo đảm idempotency |

## 3. BulkIngester giải quyết việc gì?

BulkIngester thuộc package co.elastic.clients.elasticsearch._helpers.bulk của Java API Client. Nó nhận từng BulkOperation qua add(), lưu tạm thao tác, rồi tự tạo Bulk request khi một trong các ngưỡng được thỏa mãn.

Các điều kiện flush chính:

1. Số operation trong buffer đạt maxOperations.
2. Kích thước request tích lũy vượt maxSize.
3. Khoảng thời gian flushInterval đã hết.
4. Ứng dụng gọi flush() hoặc đóng ingester bằng close().

Các giá trị mặc định được tài liệu Java API Client hiện hành mô tả:

| Cấu hình | Mặc định | Tác dụng |
|---|---:|---|
| maxOperations | 1.000 | Số thao tác tối đa trước khi flush theo số lượng |
| maxSize | 5 MiB | Ngưỡng dung lượng request trước khi flush |
| maxConcurrentRequests | 1 | Số Bulk request tối đa đang được gửi đồng thời |
| flushInterval | Không đặt | Không tự flush theo thời gian nếu chưa cấu hình |
| backoffPolicy | Không retry theo policy được cấu hình | Có thể bật retry cho item lỗi 429 ở phiên bản hỗ trợ |

maxSize là ngưỡng kích hoạt flush, không phải cơ chế giới hạn cứng cho một document riêng lẻ. Một document rất lớn vẫn có thể làm request vượt xa ngưỡng dự kiến. Bulk API có giới hạn kích thước HTTP request ở server; không thiết kế batch sát giới hạn đó.

BulkIngester phù hợp với luồng ingest liên tục vì ứng dụng không cần tự quản lý danh sách request đang chờ. Nó không thay thế việc giám sát item failure, retry policy hoặc lưu trạng thái nguồn dữ liệu.

Phạm vi ví dụ trong bài là helper của Java API Client, có package bắt đầu bằng co.elastic.clients.elasticsearch._helpers.bulk. Spring Data Elasticsearch cũng có abstraction BulkIngester riêng trong package org.springframework.data.elasticsearch.core.bulk; API options, listener và lifecycle của abstraction đó thuộc phiên bản Spring Data tương ứng. Không trộn hai loại import hoặc giả định các method giống nhau.

## 4. Cấu hình BulkIngester cơ bản

Ví dụ dưới đây dùng Java API Client và một index alias ghi dữ liệu. Các ngưỡng chỉ là điểm khởi đầu để benchmark, không phải thông số tối ưu cho mọi cluster.

~~~java
import co.elastic.clients.elasticsearch._helpers.bulk.BulkIngester;
import java.util.concurrent.TimeUnit;

BulkIngester<Void> ingester = BulkIngester.of(b -> b
    .client(esClient)
    .maxOperations(500)
    .maxSize(5L * 1024 * 1024)
    .maxConcurrentRequests(2)
    .flushInterval(1, TimeUnit.SECONDS)
);

for (OrderEvent event : events) {
    ingester.add(op -> op
        .index(idx -> idx
            .index("orders-write")
            .id(event.id())
            .document(event)
        )
    );
}

ingester.close();
~~~

Ý nghĩa:

- client(esClient) gắn Elasticsearch client dùng để gửi request.
- maxOperations(500) flush khi buffer đạt ngưỡng số thao tác.
- maxSize(...) flush theo dung lượng.
- maxConcurrentRequests(2) cho phép tối đa hai Bulk request in-flight.
- flushInterval(1, TimeUnit.SECONDS) tránh giữ batch nhỏ quá lâu khi tốc độ đầu vào thấp.
- close() flush thao tác còn lại rồi đóng ingester.

close() không đóng Elasticsearch client hoặc transport được truyền vào. Client thường có vòng đời dài hơn ingester và được quản lý ở tầng ứng dụng.

Với ứng dụng có lifecycle rõ ràng, dùng try-with-resources để bảo đảm đóng ingester khi kết thúc:

~~~java
try (BulkIngester<Void> ingester = BulkIngester.of(b -> b
        .client(esClient)
        .maxOperations(500)
        .maxSize(5L * 1024 * 1024)
        .maxConcurrentRequests(2)
        .flushInterval(1, TimeUnit.SECONDS))) {

    for (OrderEvent event : events) {
        ingester.add(op -> op
            .index(idx -> idx
                .index("orders-write")
                .id(event.id())
                .document(event)
            )
        );
    }
}
~~~

Không tạo và đóng một ingester cho từng document. Giữ một instance sống trong phạm vi batch/job hoặc service ingest, rồi đóng khi hoàn tất lifecycle của luồng đó.

## 5. Chọn ngưỡng batch theo workload

Không có một con số maxOperations phù hợp cho mọi dữ liệu. 500 document nhỏ có thể nhẹ hơn 100 document chứa payload lớn hoặc nhiều nested fields. Hãy benchmark theo byte và độ trễ, không chỉ đếm document.

Một quy trình đo đơn giản:

1. Bắt đầu với khoảng 100 operation mỗi request.
2. Tăng dần 200, 400, 800, 1.000 operation.
3. Ghi throughput, p50/p95 request latency, CPU, heap, disk I/O và rejection.
4. Khi throughput gần như không tăng nhưng latency hoặc rejection tăng, dừng tăng batch.
5. Lặp lại với các mức concurrency khác nhau.

Tài liệu Elastic khuyến nghị tăng dần kích thước bulk và tránh request quá lớn. Các request lớn có thể làm tăng áp lực bộ nhớ khi nhiều request cùng được gửi. Với workload production, nên ưu tiên batch vừa phải và ổn định hơn là một request rất lớn.

### 5.1. Batch nhỏ và batch lớn

| Batch nhỏ | Batch lớn |
|---|---|
| Độ trễ mỗi lần flush thấp hơn | Giảm số HTTP request |
| Ít memory giữ trong client hơn | Tăng hiệu quả serialization/network ở một số workload |
| Có thể làm tăng overhead request | Có thể làm tăng heap, network burst và indexing pressure |
| Hữu ích cho event cần độ trễ thấp | Hữu ích cho backfill hoặc import theo lô |

### 5.2. Chọn flush interval

flushInterval đặt giới hạn thời gian chờ khi buffer chưa đủ số lượng hoặc dung lượng. Với luồng ít traffic, interval ngắn giúp dữ liệu được gửi đều. Với batch import tốc độ cao, flush theo size/operation thường xảy ra trước interval.

Interval quá ngắn có thể tạo nhiều request nhỏ. Interval quá dài làm tăng thời gian dữ liệu nằm trong bộ nhớ client và độ trễ ghi. Hãy chọn dựa trên yêu cầu latency và tốc độ phát sinh event.

### 5.3. Document lớn và mapping phức tạp

Một số yếu tố làm kích thước thực tế của bulk tăng:

- JSON có nhiều field, nested object hoặc array dài.
- Chuỗi message, stack trace hoặc payload được nhúng trực tiếp.
- Ingest pipeline thêm field hoặc tạo bản sao dữ liệu.
- Update request có script và partial document.
- Metadata của từng action trong NDJSON cũng chiếm byte.

Đo kích thước payload đã serialize gần với dữ liệu thực tế. Nếu document lớn bất thường, cân nhắc lưu binary hoặc nội dung thô ở object storage rồi chỉ index metadata và URI trong Elasticsearch.

## 6. Context: liên kết item với dữ liệu nguồn

BulkIngester hỗ trợ generic context. Khi gọi add(operation, context), context được chuyển tới listener cùng Bulk request. Đây là cách liên kết response item với event ID, file nguồn, Kafka partition/offset hoặc mã batch.

Ví dụ context là ID của event:

~~~java
BulkIngester<String> ingester = BulkIngester.of(b -> b
    .client(esClient)
    .maxOperations(300)
    .flushInterval(1, TimeUnit.SECONDS)
    .listener(listener)
);

for (OrderEvent event : events) {
    ingester.add(op -> op
        .index(idx -> idx
            .index("orders-write")
            .id(event.id())
            .document(event)
        ),
        event.id()
    );
}
~~~

Khi listener nhận contexts và response.items(), các phần tử được đối chiếu theo cùng thứ tự của thao tác trong Bulk request. Vì vậy, contexts.get(i) tương ứng với response.items().get(i).

Context nên nhỏ, bất biến và không chứa payload nhạy cảm. Dùng ID hoặc source offset để tìm lại dữ liệu trong durable store khi cần retry.

## 7. BulkListener: theo dõi request và từng item

BulkListener có ba callback:

- beforeBulk: chạy trước khi gửi request, nhận execution ID, request và contexts.
- afterBulk(..., BulkResponse): chạy khi Elasticsearch trả response; response có thể chứa cả item thành công và item thất bại.
- afterBulk(..., Throwable): chạy khi request không thể gửi thành công.

Ví dụ listener phân loại item lỗi:

~~~java
import co.elastic.clients.elasticsearch._helpers.bulk.BulkListener;
import co.elastic.clients.elasticsearch.core.BulkRequest;
import co.elastic.clients.elasticsearch.core.BulkResponse;
import co.elastic.clients.elasticsearch.core.bulk.BulkResponseItem;
import java.util.List;

BulkListener<String> listener = new BulkListener<>() {
    @Override
    public void beforeBulk(
            long executionId,
            BulkRequest request,
            List<String> contexts) {
        System.out.printf(
            "bulk-start id=%d items=%d%n",
            executionId,
            contexts.size()
        );
    }

    @Override
    public void afterBulk(
            long executionId,
            BulkRequest request,
            List<String> contexts,
            BulkResponse response) {

        for (int i = 0; i < response.items().size(); i++) {
            BulkResponseItem item = response.items().get(i);
            if (item.error() != null) {
                String eventId = contexts.get(i);
                System.err.printf(
                    "bulk-item-failed id=%s status=%d reason=%s%n",
                    eventId,
                    item.status(),
                    item.error().reason()
                );
            }
        }
    }

    @Override
    public void afterBulk(
            long executionId,
            BulkRequest request,
            List<String> contexts,
            Throwable failure) {
        System.err.printf(
            "bulk-request-failed id=%d items=%d cause=%s%n",
            executionId,
            contexts.size(),
            failure.getMessage()
        );
    }
};
~~~

Đoạn code tập trung vào quan sát và ghi nhận lỗi. Trong ứng dụng thực tế, thay System.out bằng metrics/logging có cấu trúc và đưa retry hoặc dead-letter work sang một component có queue riêng.

Nếu cho phép nhiều request đồng thời, các callback có thể được thực thi đồng thời. Listener cần thread-safe: không dùng ArrayList hoặc counter mutable không đồng bộ giữa các callback. Tránh thực hiện công việc blocking kéo dài trong callback vì nó làm chậm tiến trình xử lý listener. Nếu cần ghi database, gửi message hoặc thực hiện nghiệp vụ nặng, hãy đẩy công việc sang executor có giới hạn.

## 8. Kiểm tra BulkResponse đúng cách

Trong Java API Client:

- BulkResponse.errors() cho biết response có ít nhất một item thất bại hay không.
- BulkResponse.items() chứa kết quả từng thao tác.
- BulkResponseItem.status() là HTTP status của item.
- BulkResponseItem.error() khác null khi item thất bại.
- BulkResponseItem.error().type() và reason() giúp phân loại nguyên nhân.
- BulkResponseItem.id() và index() xác định document đích.

Ví dụ với Bulk API đồng bộ:

~~~java
BulkResponse response = esClient.bulk(bulkRequest);

if (response.errors()) {
    for (BulkResponseItem item : response.items()) {
        if (item.error() != null) {
            System.err.printf(
                "failed index=%s id=%s status=%d type=%s reason=%s%n",
                item.index(),
                item.id(),
                item.status(),
                item.error().type(),
                item.error().reason()
            );
        }
    }
}
~~~

Không chỉ kiểm tra errors(). Hãy lưu đủ index, ID, action, status, error type, reason và mã nguồn của event để điều tra hoặc retry. Tránh log toàn bộ document nếu payload có thông tin cá nhân, token hoặc dữ liệu bí mật.

## 9. Phân loại lỗi và quyết định retry

Retry chỉ hữu ích khi lỗi có khả năng tự phục hồi. Nếu gửi lại dữ liệu sai mapping hoặc thiếu quyền, hệ thống sẽ tiếp tục thất bại và tiêu thụ thêm tài nguyên.

| Status / error type | Nguyên nhân | Retry? | Hành động |
|---|---|---|---|
| 429, es_rejected_execution_exception | Node quá tải, queue hoặc indexing pressure | Có, có giới hạn | Backoff, giảm concurrency/batch, theo dõi rejection |
| 400, mapper_parsing_exception | Giá trị không đúng mapping | Không retry nguyên trạng | Sửa dữ liệu hoặc mapping, đưa vào DLQ |
| 400, illegal_argument_exception | Request hoặc field không hợp lệ | Không retry nguyên trạng | Sửa payload hoặc cấu hình |
| 401, security_exception | Credential không hợp lệ | Không | Sửa xác thực |
| 403, security_exception | Thiếu privilege | Không | Cấp đúng quyền tối thiểu |
| 404, document_missing_exception | Update document không tồn tại hoặc index sai | Thường không | Xác minh logic create/update và đích |
| 409, version conflict | Document thay đổi đồng thời hoặc create ID đã tồn tại | Không retry mù quáng | Đọc lại, merge hoặc áp dụng business rule |
| 413, request too large | Bulk body hoặc document quá lớn | Không retry cùng payload | Chia batch, tách document |
| 502/503/504 hoặc connection reset | Proxy, node hoặc mạng không ổn định | Có thể | Retry có backoff và idempotency |
| Timeout không có response | Không rõ server đã xử lý tới đâu | Có điều kiện | Đối soát và retry thao tác idempotent |

429 là tín hiệu backpressure từ server. Retry ngay lập tức và liên tục có thể làm cluster quá tải lâu hơn. Hãy chờ theo backoff, giảm tốc độ đầu vào và chỉ tăng tải trở lại khi rejection giảm.

## 10. Retry 429 với BackoffPolicy tích hợp

Ở các phiên bản Java API Client có hỗ trợ BulkIngester.Builder.backoffPolicy, có thể cấu hình retry cho item bị từ chối với HTTP 429. Release highlights của Java API Client 8.19 và 9.0 mô tả retry policy này; Javadoc 9.2 cũng có phương thức backoffPolicy. Hãy kiểm tra Javadoc đúng version dependency của ứng dụng.

Ví dụ dùng exponential backoff:

~~~java
import co.elastic.clients.transport.BackoffPolicy;

BulkIngester<Void> ingester = BulkIngester.of(b -> b
    .client(esClient)
    .maxOperations(500)
    .maxSize(5L * 1024 * 1024)
    .maxConcurrentRequests(2)
    .flushInterval(1, TimeUnit.SECONDS)
    .backoffPolicy(BackoffPolicy.exponentialBackoff(50L, 8))
);
~~~

BackoffPolicy.exponentialBackoff(50L, 8) bắt đầu với khoảng chờ 50 ms và cho phép tối đa 8 lần retry theo policy. Exponential backoff tăng thời gian chờ giữa các lần thử để giảm áp lực lên server.

Một số điểm cần nhớ:

- Policy tích hợp này xử lý item bị trả về với lỗi 429; nó không sửa lỗi mapping, authentication hoặc version conflict.
- Retry có giới hạn. Khi hết retry budget, ứng dụng vẫn cần ghi nhận item chưa thành công.
- Không đặt retry vô hạn. Một cluster đang quá tải cần giảm nguồn phát sinh tải.
- Retry policy không thay thế xử lý request-level failure trong callback Throwable.
- Với phiên bản client cũ không có backoffPolicy, phải tự xây dựng retry queue hoặc nâng cấp client theo compatibility policy của dự án.

Nếu cần thêm jitter, giới hạn retry theo thời gian hoặc điều phối nhiều nguồn ingest, hãy dùng retry coordinator ở tầng ứng dụng thay vì tạo nhiều vòng retry lồng nhau.

## 11. Retry item-level bằng queue riêng

Một retry queue cho phép chỉ gửi lại item có khả năng phục hồi. Ví dụ pseudocode:

~~~java
for (BulkResponseItem item : response.items()) {
    if (item.error() == null) {
        markSourceRecordSucceeded(item.id());
        continue;
    }

    FailureRecord failure = toFailureRecord(item, sourceContext);

    if (item.status() == 429 && failure.attempt() < MAX_RETRIES) {
        retryQueue.publish(
            failure.withNextAttemptAt(backoffTime(failure.attempt()))
        );
    } else {
        deadLetterQueue.publish(failure);
    }
}
~~~

Đây là pseudocode để minh họa quyết định; markSourceRecordSucceeded, FailureRecord và queue là thành phần do ứng dụng triển khai. Không gọi ingester.add() vô hạn ngay trong callback: nếu retry queue không có giới hạn, ứng dụng có thể tự tạo một backlog lớn hơn.

### 11.1. Retry queue cần lưu gì?

- Document ID và index/alias đích.
- Loại thao tác: index, create, update hoặc delete.
- Payload hoặc khóa để lấy lại payload từ durable source.
- Error type, status, reason và thời điểm thất bại.
- Số lần thử, thời điểm retry tiếp theo và thời hạn xử lý.
- Correlation ID, source partition/offset hoặc batch ID.

Không chỉ lưu thông báo lỗi. Cần đủ thông tin để tái tạo thao tác và kiểm tra tính đúng đắn trước khi retry.

### 11.2. Dead-letter queue (DLQ)

Đưa item vào DLQ khi:

- Lỗi dữ liệu cần con người hoặc quy trình sửa chữa.
- Hết retry budget.
- Lỗi không có khả năng tự phục hồi.
- Event vượt quá thời hạn nghiệp vụ.
- Request-level failure không thể xác định kết quả và cần đối soát.

DLQ phải có cảnh báo, retention và quy trình replay. Nếu DLQ không được giám sát, lỗi item-level có thể trở thành mất dữ liệu âm thầm.

## 12. Idempotency và tránh ghi trùng

Retry có thể gửi lại thao tác đã thành công nếu response bị mất hoặc client timeout. Vì vậy, cần xác định thao tác có thể chạy nhiều lần mà không làm sai trạng thái hay không.

### 12.1. Dùng deterministic document ID

Với dữ liệu event có khóa ổn định, dùng ID được xác định từ business key:

~~~java
ingester.add(op -> op
    .index(idx -> idx
        .index("orders-write")
        .id(event.id())
        .document(event)
    ),
    event.id()
);
~~~

Gửi lại cùng thao tác index với cùng ID thường ghi đè document đó, giúp tránh tạo nhiều document trùng ID. Tuy nhiên, nếu event cũ được gửi lại sau event mới, nó có thể ghi đè dữ liệu mới hơn. Deterministic ID giải quyết trùng document, nhưng không tự giải quyết thứ tự sự kiện.

### 12.2. Cẩn thận với create

create chỉ thành công nếu ID chưa tồn tại. Retry một thao tác create đã thành công nhưng response bị mất có thể trả 409 vì document đã được tạo. Đây có thể là kết quả đúng theo semantics của create, không phải lý do để retry vô hạn.

### 12.3. Update bằng script không luôn idempotent

Script tăng counter hoặc cộng tiền có thể tạo kết quả khác nếu chạy hai lần:

~~~json
{
  "script": {
    "source": "ctx._source.retry_count += params.increment",
    "params": {
      "increment": 1
    }
  }
}
~~~

Nếu request bị timeout sau khi server thực hiện update, gửi lại có thể tăng counter lần thứ hai. Hãy dùng event ID đã xử lý, version, sequence hoặc một cơ chế deduplication ở tầng nghiệp vụ.

### 12.4. Bảo vệ thứ tự sự kiện

Với event có thứ tự, lưu sequence/version từ nguồn và chỉ cho phép phiên bản mới hơn cập nhật document. Có thể dùng external versioning hoặc optimistic concurrency control với _seq_no và _primary_term tùy mô hình. Không dùng retry để ghi đè một event mới hơn bằng dữ liệu cũ.

## 13. Backpressure là gì?

Backpressure là cơ chế làm chậm producer khi consumer hoặc hệ thống đích không xử lý kịp. Trong ingest pipeline:

- Producer tạo event.
- Java API Client gom event vào BulkIngester.
- Elasticsearch xử lý bulk request qua coordinating, primary và replica stages.
- Nếu tốc độ producer lớn hơn tốc độ cluster xử lý, buffer và request in-flight tăng.
- Khi đạt giới hạn concurrency và buffer, add() có thể block để truyền áp lực ngược về producer.

BulkIngester giới hạn số request đồng thời. Khi đạt mức maxConcurrentRequests và buffer đã đầy, lời gọi add() mới sẽ block cho đến khi có request hoàn tất và chỗ trống được giải phóng. Đây là backpressure ở client, giúp tránh việc tạo một hàng đợi request không giới hạn.

~~~mermaid
flowchart LR
    P[Producer] --> Q[Bounded input queue]
    Q --> B[BulkIngester buffer]
    B --> C{In-flight limit}
    C -->|Còn slot| E[Elasticsearch]
    C -->|Đã đầy| W[add() chờ]
    E --> R[Bulk response]
    R --> B
    W --> B
~~~

Nếu producer đọc từ Kafka, database CDC hoặc file stream, backpressure nên lan tới nguồn: giảm poll rate, pause partition, giới hạn số record đang xử lý hoặc chỉ commit offset sau khi item đã được xác nhận thành công theo semantics của ứng dụng.

## 14. Tránh làm nghẽn thread khi add() block

BulkIngester.add() có thể block khi backpressure được kích hoạt. Vì vậy:

- Không gọi add() trên event loop của reactive framework.
- Không gọi từ Netty event loop, callback UI hoặc thread quản lý heartbeat.
- Dùng worker pool có giới hạn hoặc producer thread có thể chờ.
- Không tạo một thread mới cho mỗi document.
- Không đẩy toàn bộ backlog vào unbounded executor queue.
- Theo dõi thời gian chờ của add() như một chỉ số backpressure.

Với Spring WebFlux, không gọi add() trực tiếp trên event loop. Hãy chuyển thao tác sang bounded scheduler hoặc dùng một ingestion worker chuyên trách. Nếu ứng dụng dùng Spring MVC với request thread pool, tránh để request của người dùng bị block lâu do bulk ingestion; tốt hơn là đưa dữ liệu vào queue bền vững và xử lý nền.

### 14.1. Queue đầu vào cũng phải có giới hạn

Backpressure ở BulkIngester không bảo vệ ứng dụng nếu producer vẫn ghi vô hạn vào một queue không giới hạn trước đó. Thiết kế nên có:

- Capacity tối đa theo số item hoặc byte.
- Chính sách khi queue đầy: pause source, trả lỗi tạm thời, hoặc ghi vào durable broker.
- Timeout khi chờ slot.
- Metrics queue depth và tuổi của item cũ nhất.
- Cảnh báo khi backlog tăng liên tục.

## 15. Chọn concurrency và kiểm soát tải cluster

maxConcurrentRequests cho phép nhiều bulk request chạy đồng thời. Tăng concurrency có thể tăng throughput khi cluster còn tài nguyên, nhưng cũng làm tăng số request và byte đang in-flight.

Một cách tune an toàn:

1. Bắt đầu với maxConcurrentRequests(1).
2. Đo throughput và latency khi cluster ổn định.
3. Tăng lên 2, 4, 6... theo từng bước nhỏ.
4. Theo dõi CPU, heap, disk, indexing pressure, write thread pool và tỷ lệ 429.
5. Nếu 429 hoặc p95 latency tăng nhanh, giảm concurrency hoặc batch size.
6. Duy trì một khoảng dự phòng cho search, recovery, merge và các tác vụ khác.

Không tăng concurrency chỉ vì add() đang block. Block có thể là dấu hiệu backpressure đang bảo vệ cluster. Trước khi tăng, hãy xác minh server còn khả năng xử lý thêm.

### 15.1. Những yếu tố làm cluster bão hòa

- CPU bận do ingest pipeline, analyzer, script hoặc mapping phức tạp.
- Heap và indexing pressure tăng.
- Disk I/O hoặc merge backlog.
- Shard quá nhiều hoặc phân bố không đều.
- Một số shard nhận quá nhiều thao tác do routing skew.
- Replica hoặc node không theo kịp.
- Bulk body lớn kết hợp nhiều request đồng thời.

### 15.2. Không sửa server setting để che lỗi producer

Khi gặp 429, trước hết giảm batch/concurrency và xác định node bị quá tải. Không vội tăng queue size, heap hoặc indexing_pressure.memory.limit để tiếp tục đẩy tải. Các giới hạn phía server bảo vệ cluster khỏi cạn tài nguyên; thay đổi chúng cần đo đạc và đánh giá riêng.

## 16. Refresh và tác động đến tốc độ indexing

Bulk indexing không đồng nghĩa document lập tức xuất hiện trong search. Refresh làm segment mới có thể được tìm kiếm. Gửi nhiều bulk request với refresh=true tạo thêm chi phí và có thể giảm throughput.

Nguyên tắc:

- Giữ refresh mặc định cho ingest liên tục nếu không cần đọc ngay.
- Không đặt refresh=true cho từng bulk request.
- Nếu cần đọc sau khi một batch hoàn tất, cân nhắc refresh=wait_for ở ranh giới batch phù hợp.
- Với backfill lớn, có thể tạm điều chỉnh index.refresh_interval theo kế hoạch vận hành rồi khôi phục sau import.
- Không tắt refresh lâu trên index đang phục vụ search nếu chưa đánh giá tác động.

## 17. Theo dõi BulkIngester và đo backpressure

BulkIngester cung cấp các thống kê để quan sát buffer và contention:

| Metric/API | Ý nghĩa | Cách diễn giải |
|---|---|---|
| operationsCount() | Tổng operation đã add | Tổng đầu vào ingester |
| requestCount() | Tổng Bulk request đã tạo | Dùng tính trung bình item/request |
| pendingOperations() | Operation đang chờ trong buffer | Tăng liên tục có thể là backlog |
| pendingOperationsSize() | Byte đang buffer | Theo dõi áp lực bộ nhớ client |
| pendingRequests() | Request đang in-flight | So với maxConcurrentRequests |
| operationContentionsCount() | Số lần add phải chờ vì buffer đầy và request đạt giới hạn | Tín hiệu backpressure ở producer |
| requestContentionsCount() | Số request không gửi được ngay vì concurrency đã đầy | Tín hiệu giới hạn request in-flight |

Có thể xuất các metric này vào Micrometer hoặc hệ thống telemetry:

~~~java
gaugeRegistry.gauge(
    "es.bulk.pending.operations",
    ingester,
    BulkIngester::pendingOperations
);

gaugeRegistry.gauge(
    "es.bulk.pending.bytes",
    ingester,
    BulkIngester::pendingOperationsSize
);

gaugeRegistry.gauge(
    "es.bulk.pending.requests",
    ingester,
    BulkIngester::pendingRequests
);
~~~

Đoạn trên minh họa cách đăng ký gauge; gaugeRegistry là MeterRegistry do ứng dụng cấu hình. Các counter như operationsCount, requestCount, operationContentionsCount và requestContentionsCount nên được lấy theo chu kỳ, rồi tính delta/rate trong hệ thống metrics.

### 17.1. Metrics ở Elasticsearch

Khi throughput giảm hoặc 429 tăng, kiểm tra các API:

~~~http
GET /_cat/thread_pool?v=true&h=node_name,name,active,queue,rejected,completed
GET /_nodes/stats/indexing_pressure,thread_pool,fs,jvm,process
GET /_cat/nodes?v=true&h=name,cpu,heap.percent,ram.percent,disk.used_percent
GET /_cat/shards?v=true&h=index,shard,prirep,state,node
~~~

Ở các phiên bản mới, bulk coordination và write work có thể được thể hiện qua thread pool khác nhau. Đọc đúng thread pool settings của phiên bản đang chạy; không giả định mọi bản phát hành đều dùng cùng tên hoặc cùng cách phân chia pool.

Đối với indexing pressure, xem nodes.*.indexing_pressure trong Node Stats. Đây là thống kê tích lũy từ lúc node khởi động; khi phân tích tốc độ tăng, hãy lấy hai mẫu và tính delta thay vì chỉ đọc một con số tổng.

## 18. Quy trình xử lý khi 429 tăng

Khi ứng dụng nhận nhiều lỗi 429:

1. Ghi nhận thời điểm, index/alias, execution ID và số item thất bại.
2. Xác định lỗi là HTTP 429 toàn request hay item status 429.
3. Kiểm tra queue, in-flight requests và contention của BulkIngester.
4. Kiểm tra write thread pool, indexing pressure, CPU, heap, disk và shard allocation.
5. Giảm concurrency hoặc batch size; tạm pause producer nếu backlog tiếp tục tăng.
6. Bật retry có giới hạn với exponential backoff cho 429.
7. Theo dõi tỷ lệ thành công và latency trước khi tăng tải lại.
8. Nếu 429 không giảm, tìm nguyên nhân tại cluster: node nóng, shard skew, merge, pipeline hoặc capacity.
9. Đảm bảo item chưa thành công được giữ trong retry queue/DLQ và không bị mất khi restart ứng dụng.

Không retry đồng thời ở nhiều tầng mà không có một retry budget chung. Ví dụ, HTTP transport retry, BulkIngester retry và ứng dụng retry 10 lần mỗi tầng có thể nhân số request lên rất lớn.

## 19. Kiểm soát lỗi dữ liệu và mapping

Mapping failure thường không tự biến mất sau vài giây. Nếu field amount được map là long nhưng event gửi chuỗi unknown, retry nguyên payload chỉ làm tốn thêm tài nguyên.

Quy trình xử lý:

- Ghi error type và field gây lỗi.
- Lấy document từ source theo event ID.
- Chuẩn hóa dữ liệu hoặc sửa mapping theo quyết định schema.
- Đưa vào DLQ và replay sau khi kiểm tra tương thích.
- Theo dõi tỷ lệ lỗi mapping để phát hiện producer gửi sai contract.

Không tự động chuyển mọi lỗi 400 thành retry. Một số lỗi có thể cần sửa dữ liệu, index template, ingest pipeline hoặc phiên bản producer.

## 20. Bài toán thứ tự và nhiều producer

BulkIngester có thể gửi nhiều request đồng thời. Khi hai producer ghi cùng document ID, thứ tự hoàn tất request có thể khác thứ tự phát sinh event.

Ví dụ:

1. Event version 10 được add trước.
2. Event version 11 được add sau.
3. Request chứa version 11 hoàn tất trước.
4. Request version 10 hoàn tất sau và ghi đè dữ liệu mới hơn nếu dùng index operation thông thường.

Để kiểm soát:

- Dùng external versioning nếu nguồn có version đơn điệu và semantics phù hợp.
- Dùng optimistic concurrency control khi cần điều kiện _seq_no/_primary_term.
- Partition theo business key để giữ thứ tự trong producer.
- Không tăng concurrency vượt khả năng kiểm soát thứ tự nếu dữ liệu yêu cầu strict ordering.
- Xây dựng reconciliation job để phát hiện event bị thiếu hoặc ghi đè sai.

## 21. Thiết kế ingestion bền vững với Kafka hoặc CDC

Với nguồn có offset hoặc transaction log, không commit tiến độ chỉ vì BulkIngester.add() đã trả về. add() xác nhận operation được nhận vào ingester, không chứng minh Elasticsearch đã ghi thành công.

Một luồng xử lý an toàn:

1. Đọc event và lưu source identity (topic, partition, offset hoặc CDC LSN).
2. Add operation vào BulkIngester cùng context.
3. Listener nhận kết quả từng item.
4. Chỉ đánh dấu offset hoàn tất khi item thành công hoặc đã được xử lý theo chính sách nghiệp vụ.
5. Với item lỗi tạm thời, đưa vào retry queue có durable storage.
6. Với item lỗi dữ liệu, đưa vào DLQ và ghi nhận offset theo quy trình không làm mất khả năng replay.
7. Commit offset theo thứ tự an toàn của từng partition.

Nếu một bulk request có nhiều partition, kết quả hoàn tất không nhất thiết theo thứ tự offset. Hãy dùng per-partition completion tracker; không commit offset cao hơn khi các offset thấp hơn vẫn chưa được xác nhận.

## 22. Ví dụ tổng hợp: listener, retry và backpressure

Ví dụ sau ghép context, listener, retry policy và cấu hình giới hạn concurrency. Mã dùng Java API Client có hỗ trợ backoffPolicy:

~~~java
import co.elastic.clients.elasticsearch._helpers.bulk.BulkIngester;
import co.elastic.clients.elasticsearch._helpers.bulk.BulkListener;
import co.elastic.clients.elasticsearch.core.BulkRequest;
import co.elastic.clients.elasticsearch.core.BulkResponse;
import co.elastic.clients.elasticsearch.core.bulk.BulkResponseItem;
import co.elastic.clients.transport.BackoffPolicy;
import java.util.List;
import java.util.concurrent.TimeUnit;

BulkListener<String> listener = new BulkListener<>() {
    @Override
    public void beforeBulk(
            long executionId,
            BulkRequest request,
            List<String> contexts) {
        metrics.recordBulkStarted(executionId, contexts.size());
    }

    @Override
    public void afterBulk(
            long executionId,
            BulkRequest request,
            List<String> contexts,
            BulkResponse response) {

        for (int i = 0; i < response.items().size(); i++) {
            BulkResponseItem item = response.items().get(i);
            String eventId = contexts.get(i);

            if (item.error() == null) {
                metrics.recordItemSucceeded();
            } else {
                metrics.recordItemFailed(item.status(), item.error().type());
                retryCoordinator.handleItemFailure(
                    eventId,
                    item.status(),
                    item.error().type(),
                    item.error().reason()
                );
            }
        }
    }

    @Override
    public void afterBulk(
            long executionId,
            BulkRequest request,
            List<String> contexts,
            Throwable failure) {
        metrics.recordRequestFailure();
        retryCoordinator.handleUnknownRequestOutcome(
            executionId,
            contexts,
            failure
        );
    }
};

try (BulkIngester<String> ingester = BulkIngester.of(b -> b
        .client(esClient)
        .maxOperations(500)
        .maxSize(5L * 1024 * 1024)
        .maxConcurrentRequests(2)
        .flushInterval(1, TimeUnit.SECONDS)
        .listener(listener)
        .backoffPolicy(BackoffPolicy.exponentialBackoff(50L, 8)))) {

    for (OrderEvent event : source.readBatch()) {
        ingester.add(op -> op
            .index(idx -> idx
                .index("orders-write")
                .id(event.id())
                .document(event)
            ),
            event.id()
        );
    }
}
~~~

metrics và retryCoordinator là service minh họa do ứng dụng cung cấp. retryCoordinator cần có queue giới hạn, durable storage, idempotency và retry budget. Listener không tự commit source offset ngay khi add() được gọi.

## 23. Anti-patterns cần tránh

- Chỉ kiểm tra HTTP status: bỏ qua BulkResponse.errors() và items.
- Retry toàn bộ request khi một item lỗi: gửi lại cả item đã thành công, gây ghi lặp hoặc sai thứ tự.
- Retry 429 ngay lập tức: làm tăng áp lực lên cluster.
- Retry mapping error: gửi lại payload sai mà không sửa nguyên nhân.
- Tăng concurrency vô hạn: làm queue, heap và indexing pressure tăng.
- Dùng queue không giới hạn: chuyển backlog từ BulkIngester sang heap ứng dụng.
- Gọi add trên event loop: có thể block luồng xử lý reactive.
- Đóng ingester sau mỗi document: mất lợi ích gom batch và tạo nhiều scheduler/request.
- Commit offset ngay sau add(): có thể mất dữ liệu nếu item thất bại sau đó.
- Không có DLQ: lỗi vĩnh viễn bị mất hoặc lặp lại liên tục.
- Không có deterministic ID: retry có thể tạo document trùng.
- Refresh từng bulk: làm giảm throughput không cần thiết.
- Log toàn bộ payload: có thể lộ PII, token hoặc thông tin nghiệp vụ nhạy cảm.

## 24. Checklist production

**Batch và concurrency**

- [ ] Đã benchmark maxOperations và maxSize trên payload thật.
- [ ] Đã đặt flushInterval theo yêu cầu latency.
- [ ] Đã giới hạn maxConcurrentRequests.
- [ ] Đã kiểm tra document lớn và request vượt ngưỡng.
- [ ] Đã giữ bounded queue ở phía producer.

**Kết quả và retry**

- [ ] Listener kiểm tra từng item trong response.
- [ ] Request-level failure được phân biệt với item-level failure.
- [ ] Retry chỉ áp dụng cho lỗi tạm thời.
- [ ] 429 dùng exponential backoff và retry budget hữu hạn.
- [ ] Mapping, auth, privilege và version conflict có quy trình riêng.
- [ ] Có DLQ, durable retry queue và replay procedure.
- [ ] Operation có idempotency key hoặc deterministic document ID.

**Backpressure và quan sát**

- [ ] Không gọi add trên event loop hoặc thread không được phép block.
- [ ] Theo dõi pending operations/bytes/requests và contention.
- [ ] Theo dõi 429, item failure rate và request failure rate.
- [ ] Theo dõi CPU, heap, disk, indexing pressure và write thread pool.
- [ ] Có cảnh báo backlog tăng và tuổi item cũ nhất.
- [ ] Đã kiểm tra refresh policy và thứ tự event.

**Vận hành**

- [ ] Ingester được đóng đúng lifecycle; Elasticsearch client được quản lý riêng.
- [ ] Có xử lý shutdown và flush phần buffer còn lại.
- [ ] Có kiểm soát source offset/CDC checkpoint.
- [ ] Có quy trình điều chỉnh tải khi cluster quá tải.
- [ ] Có kiểm thử lỗi mạng, 429, mapping failure và process restart.

## 25. Bài tập thực hành

**Bài 1 — Gửi bulk với context**

Tạo 1.000 OrderEvent, dùng BulkIngester<String> với context là order ID. Ghi lại execution ID và số item trong mỗi request.

**Bài 2 — Tạo item-level failure**

Gửi một document có giá trị sai kiểu mapping xen giữa các document hợp lệ. Xác nhận response có thể chứa item thành công và thất bại trong cùng bulk request.

**Bài 3 — Thử backpressure**

Đặt maxConcurrentRequests(1), tạo tốc độ producer cao hơn khả năng xử lý của cluster và quan sát thời gian add() chờ cùng operationContentionsCount().

**Bài 4 — Thử 429**

Trong môi trường test được kiểm soát, tăng ingest đến khi có rejection. Bật backoff policy và so sánh retry count, throughput, latency trước/sau khi giảm concurrency.

**Bài 5 — Kiểm tra idempotency**

Gửi cùng event ID hai lần với operation index. So sánh kết quả với operation create, rồi giải thích vì sao retry create có thể nhận 409.

**Bài 6 — Phục hồi từ DLQ**

Đưa item mapping failure vào DLQ, sửa dữ liệu và replay. Xác nhận item đã thành công không bị gửi lại.

**Bài 7 — Theo dõi nguồn Kafka**

Mô phỏng nhiều partition. Chỉ commit offset khi item tương ứng đã được xác nhận; kiểm tra trường hợp offset hoàn tất không theo thứ tự.

## 26. Kết luận

BulkIngester giúp ứng dụng gom thao tác và điều tiết số request đang gửi đến Elasticsearch. Ba ngưỡng chính là số operation, dung lượng và thời gian flush; maxConcurrentRequests giới hạn request in-flight và tạo backpressure bằng cách làm add() chờ khi hệ thống đã đầy.

Bulk response có thể thành công một phần. Ứng dụng phải duyệt từng item, phân biệt lỗi tạm thời với lỗi dữ liệu hoặc quyền truy cập, rồi chỉ retry thao tác phù hợp. Retry 429 cần backoff và giới hạn; request-level failure cần idempotency vì kết quả có thể chưa xác định. Context, retry queue, DLQ, source checkpoint và metrics giúp luồng ingest không mất dữ liệu khi có sự cố.

Hãy benchmark batch size và concurrency trên workload thật, theo dõi áp lực ở cả client lẫn cluster, và giữ queue hữu hạn. Khi backpressure xuất hiện, điều tiết producer là một phần của thiết kế ingest, không phải một lỗi cần loại bỏ bằng cách tăng tải vô hạn.

## Tài liệu tham khảo chính thức

- [Bulk: indexing multiple documents with the Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java/usage/indexing-bulk)
- [BulkIngester API](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.2.0/co/elastic/clients/elasticsearch/_helpers/bulk/BulkIngester.html)
- [BulkIngester.Builder API](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.2.0/co/elastic/clients/elasticsearch/_helpers/bulk/BulkIngester.Builder.html)
- [BulkListener API](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.2.0/co/elastic/clients/elasticsearch/_helpers/bulk/BulkListener.html)
- [BulkResponseItem API](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.2.0/co/elastic/clients/elasticsearch/core/bulk/BulkResponseItem.html)
- [BackoffPolicy API](https://artifacts.elastic.co/javadoc/co/elastic/clients/elasticsearch-java/9.2.0/co/elastic/clients/transport/BackoffPolicy.html)
- [Java API Client release notes](https://www.elastic.co/docs/release-notes/elasticsearch/clients/java/9-0-0)
- [Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk)
- [Tune for indexing speed](https://www.elastic.co/docs/deploy-manage/production-guidance/optimize-performance/indexing-speed)
- [Rejected requests](https://www.elastic.co/docs/troubleshoot/elasticsearch/rejected-requests)
- [Indexing pressure settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/indexing-pressure-settings)
- [Thread pool settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/thread-pool-settings)

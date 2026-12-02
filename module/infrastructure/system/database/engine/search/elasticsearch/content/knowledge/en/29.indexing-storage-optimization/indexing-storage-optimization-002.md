# Điều chỉnh bulk size, số luồng ghi và cơ chế backpressure

Trong module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**, bạn học cách dùng Elasticsearch để lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search. Bài học này tập trung vào một phần quan trọng của đường ghi dữ liệu: điều chỉnh kích thước bulk, mức ghi đồng thời và cách kiểm soát tốc độ khi cụm Elasticsearch không theo kịp nguồn dữ liệu.

Mục tiêu là tăng thông lượng ghi mà vẫn giữ độ trễ, bộ nhớ và tỷ lệ lỗi trong giới hạn có thể kiểm soát. Ba yếu tố này phải được điều chỉnh cùng nhau: bulk quá nhỏ làm tăng chi phí mỗi request; bulk quá lớn tiêu thụ nhiều bộ nhớ và làm request chậm; quá nhiều request đồng thời có thể làm hàng đợi phía Elasticsearch đầy. Backpressure giúp ứng dụng tự giảm tốc trước khi tình trạng quá tải lan rộng.

## 1. Ba yếu tố trong một luồng ghi

Một luồng ingest thường có các bước sau:

1. Nguồn dữ liệu tạo document.
2. Ứng dụng đưa document vào một hàng đợi có giới hạn.
3. Bộ gom batch thu thập document cho đến khi đạt ngưỡng số document, số byte hoặc thời gian chờ.
4. Bộ điều phối chỉ gửi một số lượng bulk request giới hạn cùng lúc.
5. Elasticsearch xử lý từng item trong bulk và trả kết quả riêng cho từng item.
6. Ứng dụng xác nhận item thành công, thử lại lỗi tạm thời hoặc chuyển lỗi dữ liệu sang luồng xử lý riêng.

~~~mermaid
flowchart LR
    A["Nguồn dữ liệu"] --> B["Hàng đợi có giới hạn"]
    B --> C["Bộ gom batch<br/>số item / số byte / thời gian"]
    C --> D["Giới hạn request đang bay"]
    D --> E["Elasticsearch _bulk"]
    E --> F{"Kết quả từng item"}
    F -->|Thành công| G["Xác nhận / tiếp tục"]
    F -->|Lỗi tạm thời| H["Backoff và retry"]
    F -->|Lỗi dữ liệu| I["Dead-letter queue"]
    H --> D
    I --> G
~~~

**Bulk size** quyết định lượng dữ liệu trong một request. **Concurrency** quyết định có bao nhiêu request đang được xử lý đồng thời. **Backpressure** điều tiết tốc độ giữa nguồn dữ liệu và cụm đích khi tốc độ sản xuất lớn hơn tốc độ tiêu thụ.

Tối ưu một yếu tố riêng lẻ có thể làm yếu tố khác xấu đi. Ví dụ, tăng bulk size có thể giảm chi phí round-trip nhưng cũng làm tăng bộ nhớ cần cho mỗi request. Tăng concurrency có thể cải thiện thông lượng khi cụm còn dư tài nguyên, nhưng sẽ gây tranh chấp CPU, heap, I/O và shard khi cụm đã bão hòa.

## 2. Hiểu đúng bulk request

Bulk API cho phép gửi nhiều thao tác trong cùng một HTTP request. Nội dung request dùng định dạng NDJSON: mỗi thao tác có một dòng metadata, tiếp theo là dòng source hoặc body tương ứng. Thao tác delete chỉ cần dòng metadata.

Ví dụ file bulk.ndjson:

~~~json
{"index":{"_index":"orders","_id":"order-1001"}}
{"status":"PAID","amount":125000,"customer_id":"customer-42"}
{"index":{"_index":"orders","_id":"order-1002"}}
{"status":"PENDING","amount":89000,"customer_id":"customer-17"}
{"delete":{"_index":"orders","_id":"order-0999"}}
~~~

Gửi request:

~~~bash
curl -X POST "$ES_URL/_bulk" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @bulk.ndjson
~~~

Các điểm cần nhớ:

- Dùng Content-Type: application/x-ndjson.
- Mỗi dòng là một JSON object riêng; không bọc các thao tác trong một JSON array.
- File phải kết thúc bằng ký tự xuống dòng. Dùng --data-binary để giữ nguyên nội dung NDJSON khi gửi bằng curl.
- Kích thước cần đo là số byte của payload đã serialize, gồm cả dòng metadata và dấu xuống dòng, không chỉ là kích thước source document.
- Bulk API trả trạng thái cho từng item. HTTP request có thể thành công nhưng một số item vẫn thất bại.

Phản hồi có trường errors ở cấp bulk và mảng items chứa kết quả theo thứ tự thao tác. Vì vậy, ứng dụng phải đọc kết quả từng item. Không được xem HTTP 200 là bằng chứng rằng mọi document đã được ghi thành công.

## 3. Chọn kích thước bulk

Không có một bulk size tối ưu cho mọi cụm. Kích thước phù hợp phụ thuộc vào kích thước document, số shard nhận dữ liệu, mapping, phần cứng, cấu hình replica, tốc độ mạng và mức tải đọc đang chạy đồng thời.

Bulk nhỏ thường có các đặc điểm:

- Tốn nhiều request hơn để gửi cùng một lượng dữ liệu.
- Tăng chi phí kết nối, điều phối và xử lý request.
- Có thể phù hợp khi document đến thưa hoặc yêu cầu độ trễ ghi thấp.

Bulk lớn thường có các đặc điểm:

- Giảm số request và chi phí cố định trên mỗi document.
- Tăng lượng dữ liệu cần serialize, truyền và giữ trong bộ nhớ.
- Làm một request mất nhiều thời gian hơn; nếu lỗi, ứng dụng phải phân tích nhiều item hơn.
- Có thể làm tăng áp lực lên node điều phối và các shard nhận dữ liệu.

### 3.1. Đo theo byte, giới hạn cả số item

Không nên chỉ đặt giới hạn như “mỗi bulk có 1.000 document”. Một nghìn document vài trăm byte khác rất nhiều so với một nghìn document chứa payload lớn. Bộ gom batch nên hỗ trợ ít nhất ba ngưỡng:

| Ngưỡng | Vai trò |
|---|---|
| **maxOperations** | Giới hạn số thao tác để tránh batch có quá nhiều item nhỏ |
| **maxBytes** | Giới hạn dung lượng payload đã serialize |
| **flushInterval** | Gửi batch đang có khi đã chờ đủ lâu, kể cả khi chưa đạt hai ngưỡng trên |

Một điểm bắt đầu thực nghiệm có thể là bulk khoảng 5 MB, kèm giới hạn số item và thời gian flush khoảng 0,5–1 giây cho luồng dữ liệu liên tục. Đây chỉ là giá trị khởi đầu để benchmark, không phải cấu hình mặc định đúng cho mọi hệ thống. Với document lớn, số item trong batch phải thấp hơn; với document nhỏ, số item có thể cao hơn.

Không nên tăng bulk vô hạn. Request lớn đến hàng chục MB có thể gây áp lực bộ nhớ và độ trễ đáng kể; hãy tìm điểm mà tăng thêm dung lượng không còn cải thiện thông lượng. Đồng thời kiểm tra giới hạn request của proxy, load balancer và cấu hình HTTP ở môi trường triển khai.

### 3.2. Quy trình tìm điểm phù hợp

1. Tạo bộ dữ liệu thử có kích thước và phân bố gần với dữ liệu thật. Giữ mapping, số shard, replica và điều kiện tải tương tự môi trường dự kiến.
2. Bắt đầu với bulk nhỏ, chẳng hạn 1 MB hoặc một số lượng document vừa phải.
3. Ghi nhận document/giây, MB/giây, độ trễ request, tỷ lệ item lỗi và tài nguyên node.
4. Tăng dần giới hạn byte, ví dụ 1 MB, 2 MB, 5 MB, 10 MB rồi so sánh kết quả.
5. Dừng tăng khi thông lượng gần như không tăng, trong khi độ trễ, bộ nhớ hoặc tỷ lệ từ chối tăng lên.
6. Chọn mức thấp hơn điểm bắt đầu bão hòa để dành khoảng an toàn cho biến động tải.

Thay đổi từng tham số một trong mỗi lượt thử. Nếu đồng thời tăng bulk size và concurrency, bạn sẽ khó xác định yếu tố nào tạo ra cải thiện hoặc gây ra lỗi.

### 3.3. Cân đối bộ nhớ phía client

Payload 5 MB không có nghĩa ứng dụng chỉ cần thêm đúng 5 MB bộ nhớ. Client có thể giữ document gốc, buffer serialize, buffer HTTP và đối tượng phản hồi. Nếu có nhiều request đang bay, lượng bộ nhớ đồng thời tăng theo số request.

Một ước lượng ban đầu để lập ngân sách là:

\[
M_{\text{payload}} \approx B_{\text{bulk}} \times C_{\text{in-flight}}
\]

Trong đó \(B_{\text{bulk}}\) là giới hạn byte mỗi request và \(C_{\text{in-flight}}\) là số request đồng thời. Bộ nhớ thực tế thường cao hơn ước lượng này do overhead serialize, object và buffer. Hàng đợi đầu vào cũng phải có giới hạn để tránh giữ vô hạn document khi Elasticsearch chậm.

## 4. Điều chỉnh số luồng ghi đồng thời

Concurrency là số bulk request được gửi nhưng chưa hoàn tất tại cùng một thời điểm. Nếu chỉ gửi một request sau khi request trước hoàn tất, client có thể chưa tận dụng hết khả năng xử lý của cụm, đặc biệt khi mạng có độ trễ hoặc bulk nhỏ. Nếu gửi quá nhiều request, node và shard có thể bị quá tải.

Khi tăng concurrency, thông lượng thường tăng trong giai đoạn đầu. Sau một điểm, tài nguyên trở thành nút thắt: CPU tăng, heap và indexing pressure tăng, hàng đợi thread pool dài hơn, thời gian chờ lớn hơn hoặc Elasticsearch bắt đầu từ chối request. Từ điểm đó, gửi thêm request thường chỉ làm hệ thống kém ổn định.

### 4.1. Tăng concurrency có kiểm soát

- Bắt đầu với một hoặc hai bulk request đang bay trên toàn client.
- Tăng từng bước nhỏ, chẳng hạn 1 → 2 → 4 → 8, trong một bài benchmark có kiểm soát.
- Ở mỗi mức, đo thông lượng, p95/p99 latency, số request bị từ chối và tài nguyên từng node.
- Nếu thông lượng không tăng nhưng latency hoặc rejection tăng, quay lại mức concurrency thấp hơn.
- Đặt giới hạn toàn cục cho client; tránh để mỗi producer tự tạo một nhóm request không giới hạn.

Đây là quy trình thử nghiệm, không phải công thức suy ra concurrency từ số CPU. Số shard, phân bố routing, số data node, kích thước document và tải tìm kiếm đồng thời đều ảnh hưởng đến kết quả.

### 4.2. Chú ý phân bố shard

Bulk request có thể chứa thao tác thuộc nhiều shard. Một node điều phối tiếp nhận request rồi chuyển từng thao tác đến shard liên quan. Nếu dữ liệu tập trung vào một shard hoặc một routing key, shard đó có thể bão hòa trong khi các node khác còn tài nguyên.

Khi concurrency tăng mà chỉ một vài node có queue hoặc rejection cao, hãy kiểm tra phân bố shard, routing và kích thước shard. Tăng số luồng ghi ở client không giải quyết được một shard nóng. Cần xem lại cách phân phối document và thiết kế index nếu nút thắt nằm ở một shard cụ thể.

### 4.3. Theo dõi thread pool và indexing pressure

Có thể xem hàng đợi và số request bị từ chối của write thread pool:

~~~http
GET /_cat/thread_pool/write?v&h=node_name,name,active,queue,rejected,completed
~~~

Xem thêm thống kê node:

~~~http
GET /_nodes/stats/thread_pool,indices
GET /_nodes/stats/indexing_pressure
~~~

Tên metric và cấu trúc chi tiết có thể thay đổi theo phiên bản Elasticsearch. Hãy đọc số liệu theo từng node và theo thời gian; một ảnh chụp đơn lẻ không đủ để kết luận. queue tăng kéo dài hoặc rejected tăng là tín hiệu cần giảm tốc hoặc tìm nút thắt. active cao tự nó chưa chứng minh cụm bị quá tải.

## 5. Thiết kế backpressure

Backpressure là cơ chế khiến phía phát dữ liệu điều chỉnh theo khả năng tiếp nhận của phía ghi. Nếu producer tạo 20.000 document/giây trong khi cụm chỉ xử lý ổn định 12.000 document/giây, phần chênh lệch sẽ tích lũy thành backlog. Nếu hàng đợi không có giới hạn, ứng dụng có thể hết heap hoặc gây ra độ trễ ngày càng lớn.

Một thiết kế backpressure tốt cần có:

1. **Hàng đợi có giới hạn:** giới hạn theo số item hoặc tổng byte. Hàng đợi không được tăng vô hạn.
2. **Giới hạn request đang bay:** dùng semaphore hoặc cơ chế tương đương để giới hạn số bulk request đồng thời.
3. **Chính sách khi hàng đợi đầy:** tạm dừng đọc từ nguồn, giảm tốc producer, chặn có thời hạn hoặc ghi tạm vào hàng đợi bền vững.
4. **Phản hồi theo tải:** giảm concurrency hoặc kéo dài thời gian chờ khi xuất hiện dấu hiệu bão hòa.
5. **Retry có giới hạn:** chỉ retry lỗi tạm thời, có backoff và giới hạn số lần thử.
6. **Đường xử lý lỗi dữ liệu:** chuyển item không thể sửa tự động sang dead-letter queue để điều tra.

Với Kafka hoặc một message broker có khả năng lưu bền vững, ứng dụng có thể tạm dừng việc poll hoặc giảm số message lấy mỗi lần. Với nguồn dữ liệu không thể phát lại, cần xác định chính sách lưu tạm và xác nhận dữ liệu trước khi tiếp tục.

### 5.1. Xử lý lỗi theo loại

| Tình huống | Cách xử lý |
|---|---|
| HTTP 429 hoặc lỗi từ chối do quá tải | Giảm concurrency, chờ theo exponential backoff có jitter rồi retry item bị từ chối |
| HTTP 413 (payload quá lớn) | Giảm maxBytes, chia batch nhỏ hơn và gửi lại |
| Lỗi mapping hoặc document không hợp lệ | Không retry vô hạn; ghi nhận nguyên nhân và chuyển item sang dead-letter queue |
| Lỗi xác thực hoặc phân quyền | Dừng luồng ghi và sửa cấu hình quyền truy cập |
| Timeout hoặc mất kết nối | Kết quả có thể chưa rõ; chỉ retry theo chính sách bảo đảm tính lặp an toàn |
| Một số item lỗi trong bulk | Chỉ xử lý lại item lỗi; giữ lại kết quả thành công |

Bulk API có thể trả về một phần thành công. Vì thế, retry toàn bộ batch khi chỉ một vài item bị từ chối sẽ gửi lại các item đã thành công, làm tăng tải và có thể tạo tác dụng phụ với thao tác không idempotent.

Khi cần retry, hãy phân loại lỗi theo status và nội dung error của từng item. 429 thường là lỗi tạm thời có thể thử lại sau khi giảm tốc. Lỗi mapping như mapper_parsing_exception thường cần sửa dữ liệu hoặc mapping; gửi lại cùng payload sẽ tiếp tục thất bại.

### 5.2. Exponential backoff và jitter

Không nên retry ngay lập tức trong một vòng lặp chặt. Nhiều client cùng retry tại một thời điểm có thể tạo ra đợt tải mới đúng lúc cụm đang phục hồi. Exponential backoff tăng thời gian chờ theo số lần thử; jitter thêm độ ngẫu nhiên để các client không đồng bộ.

Ví dụ chính sách:

\[
t_n = \min(t_{\max}, t_0 \times 2^n) + \operatorname{jitter}
\]

Trong đó \(t_0\) là thời gian chờ ban đầu, \(n\) là số lần retry và \(t_{\max}\) là giới hạn thời gian chờ trước jitter. Giá trị cụ thể phải được chọn theo SLA và khả năng lưu backlog của hệ thống.

Sau một đợt 429, có thể giảm một nửa concurrency, chờ backoff rồi tăng lại từ từ khi thông lượng ổn định. Đây là một dạng điều khiển thích nghi đơn giản. Cần giới hạn số lần retry và tổng thời gian retry; sau giới hạn đó, chuyển item sang luồng xử lý lỗi hoặc báo lỗi lên tầng gọi.

### 5.3. Bảo đảm an toàn khi retry

Timeout không luôn có nghĩa Elasticsearch chưa ghi document. Server có thể đã xử lý xong nhưng phản hồi bị mất trên đường truyền. Nếu client gửi lại, thao tác có thể được thực hiện lần thứ hai.

Với thao tác ghi có thể retry, nên dùng _id ổn định từ nguồn dữ liệu và chọn semantics phù hợp:

- index với _id xác định sẽ thay thế document cùng ID, phù hợp khi ghi trạng thái mới nhất của một thực thể.
- create chỉ tạo document nếu ID chưa tồn tại; retry sau khi request trước đã thành công có thể trả lỗi xung đột 409.
- update có script hoặc phép tăng giảm có thể không idempotent; phải thiết kế riêng để retry an toàn.

Chỉ xác nhận offset hoặc message nguồn sau khi ứng dụng đã xử lý kết quả item theo chính sách đã chọn. Nếu cần bảo đảm không mất dữ liệu, hãy kết hợp retry, lưu bền vững và cơ chế xác nhận của nguồn.

## 6. Kết hợp batch, concurrency và backpressure

Một bộ điều phối bulk có thể được mô tả bằng logic sau:

~~~text
while service is running:
    batch = collect(
        max_operations = configured_limit,
        max_bytes = configured_limit,
        flush_interval = configured_interval
    )

    acquire one in_flight permit
    submit batch to Elasticsearch

    for each item result:
        if successful:
            acknowledge source item
        else if retryable:
            schedule item for bounded retry with backoff
        else:
            send item to dead-letter queue

    release in_flight permit

    if queue is near capacity or rejections increase:
        pause or slow the producer
        reduce write concurrency
    else if latency and resource usage remain stable:
        cautiously increase concurrency
~~~

Đây là mô tả thuật toán; khi triển khai thực tế, cần bảo đảm việc xử lý callback không làm mất permit, không xác nhận item trước khi có kết quả và không để nhiều luồng cùng retry một item.

Có thể dùng các thư viện bulk helper của Elasticsearch Java API Client để gom thao tác, flush theo số item hoặc dung lượng và giới hạn request đồng thời. Dù dùng helper hay tự triển khai, ứng dụng vẫn cần đặt giới hạn hàng đợi, xử lý kết quả từng item, quản lý retry và xác định thời điểm xác nhận dữ liệu nguồn. Không nên giả định thư viện tự giải quyết đầy đủ chính sách backpressure của toàn bộ pipeline.

## 7. Đọc số liệu để quyết định điều chỉnh

Theo dõi cả phía client và phía Elasticsearch. Một dashboard hữu ích nên có:

| Nhóm | Chỉ số nên quan sát | Ý nghĩa |
|---|---|---|
| Thông lượng | document/giây, MB/giây | Lượng dữ liệu thực sự được ghi |
| Độ trễ | p50, p95, p99 của bulk request | Thời gian chờ và mức biến động |
| Kết quả | item thành công, item lỗi theo status | Phân biệt lỗi dữ liệu với lỗi quá tải |
| Client | queue depth, queue bytes, số request đang bay | Phát hiện backlog và mức sử dụng giới hạn |
| Elasticsearch | write queue, rejected, indexing pressure | Phát hiện node không theo kịp |
| Hạ tầng | CPU, heap, GC, disk I/O, network | Xác định tài nguyên đang bão hòa |
| Index | refresh, merge, shard distribution | Phát hiện chi phí ghi và shard nóng |

Một vài cách đọc tình huống:

- **Thông lượng tăng khi tăng bulk size, latency vẫn ổn định:** tiếp tục thử tăng từng bước cho đến khi thông lượng đạt plateau.
- **Thông lượng đứng yên nhưng latency tăng:** bulk có thể đã quá lớn hoặc một tài nguyên khác đang là nút thắt.
- **rejected hoặc HTTP 429 tăng:** giảm concurrency, kích hoạt backpressure và retry có backoff.
- **Một node có queue cao hơn hẳn các node khác:** kiểm tra shard allocation, routing và shard nóng.
- **Queue phía client tăng liên tục:** nguồn đang phát nhanh hơn tốc độ xử lý bền vững; cần giảm tốc producer hoặc tăng năng lực xử lý sau khi xác định đúng nút thắt.
- **HTTP 413:** giảm dung lượng batch; tăng concurrency không giải quyết lỗi payload quá lớn.
- **Item lỗi mapping:** sửa schema hoặc dữ liệu; không dùng retry để xử lý lỗi mang tính xác định.

Đừng chỉ nhìn CPU trung bình toàn cluster. Một shard hoặc một node có thể bão hòa trong khi số liệu trung bình vẫn có vẻ thấp. Cũng không nên chỉ tối ưu tốc độ ghi nếu hệ thống đồng thời phục vụ truy vấn tìm kiếm; tải đọc có thể cạnh tranh cùng tài nguyên.

## 8. Ví dụ một vòng benchmark

Giả sử một ứng dụng nhập dữ liệu đơn hàng liên tục. Bộ dữ liệu thử có document kích thước không đồng đều và được phân phối qua nhiều shard. Có thể chạy benchmark theo bảng sau:

| Lượt | maxBytes | Request đồng thời | Mục đích |
|---|---:|---:|---|
| A | 1 MB | 1 | Lấy đường cơ sở |
| B | 5 MB | 1 | Đo tác động của bulk size |
| C | 10 MB | 1 | Kiểm tra lợi ích khi tăng batch |
| D | 5 MB | 2 | Đo tác động của concurrency |
| E | 5 MB | 4 | Tìm điểm bắt đầu bão hòa |

Các giá trị trong bảng là ví dụ cho một thử nghiệm, không phải kết quả hay cấu hình khuyến nghị cố định. Chạy mỗi lượt đủ lâu để hệ thống ổn định, dùng cùng dữ liệu và cùng điều kiện tải, đồng thời ghi lại thông lượng, p95/p99, rejection, queue, heap và disk I/O.

Giả sử lượt D đạt thông lượng cao hơn B và không có rejection; lượt E chỉ tăng rất ít thông lượng nhưng làm p95 tăng mạnh và rejected bắt đầu tăng. Khi đó, chọn concurrency gần mức D và tiếp tục tinh chỉnh bulk size quanh 5 MB. Nếu hàng đợi phía client vẫn tăng, cần giảm tốc producer hoặc tìm thêm nút thắt ở shard, mapping, merge hay I/O trước khi tăng concurrency tiếp.

## 9. Những lỗi thiết kế thường gặp

**Chỉ giới hạn số document mà không giới hạn byte.** Một batch có thể lớn bất thường khi gặp document chứa trường văn bản hoặc mảng lớn. Hãy đo payload đã serialize và đặt giới hạn byte.

**Tạo một request cho mỗi document.** Cách này dễ triển khai nhưng tạo nhiều round-trip và overhead. Gom batch phù hợp thường cải thiện hiệu quả ghi.

**Tạo vô hạn request bất đồng bộ.** Producer có thể đẩy request nhanh hơn tốc độ hoàn tất, làm tăng heap và backlog. Dùng giới hạn in-flight và hàng đợi có giới hạn.

**Retry toàn bộ bulk khi một item lỗi.** Việc này gửi lại item đã thành công, làm tăng tải và gây rủi ro với thao tác không idempotent. Hãy retry riêng item lỗi.

**Retry 429 ngay lập tức.** Nhiều client có thể tạo retry storm. Dùng exponential backoff có jitter và giảm concurrency trong thời gian cụm phục hồi.

**Bỏ qua kết quả từng item.** HTTP status của request không phản ánh đầy đủ trạng thái từng thao tác. Luôn kiểm tra errors và nội dung items.

**Dùng hàng đợi không giới hạn.** Khi Elasticsearch chậm, backlog tăng cho đến khi ứng dụng hết tài nguyên. Chọn giới hạn và chính sách rõ ràng khi hàng đợi đầy.

**Tối ưu bằng dữ liệu thử không đại diện.** Document nhỏ, ít shard hoặc không có tải đọc có thể tạo kết quả khác xa production. Benchmark phải phản ánh kích thước, phân bố và tải thực tế.

## 10. Quy trình áp dụng

1. Đo kích thước document và tốc độ phát dữ liệu thực tế.
2. Thiết lập batch theo byte, số item và thời gian flush.
3. Đặt concurrency thấp cùng hàng đợi đầu vào có giới hạn.
4. Chạy benchmark, ghi thông lượng, độ trễ, rejection và tài nguyên.
5. Tăng bulk size từng bước để tìm điểm plateau.
6. Giữ bulk size ổn định rồi tăng concurrency từng bước.
7. Bổ sung backpressure, retry theo item, backoff có jitter và dead-letter queue.
8. Chạy thử khi có tải tìm kiếm đồng thời và xác minh hệ thống vẫn đáp ứng SLA.
9. Đưa các ngưỡng, số liệu và cảnh báo vào cấu hình vận hành; tiếp tục điều chỉnh khi kích thước document hoặc tải thay đổi.

Một pipeline ghi ổn định cần duy trì ba giới hạn rõ ràng: dung lượng mỗi bulk, số bulk đang bay và lượng dữ liệu đang chờ ở client. Khi một giới hạn bị chạm, hệ thống phải giảm tốc có kiểm soát, ghi nhận nguyên nhân và tiếp tục từ trạng thái có thể phục hồi. Đó là nền tảng để tăng thông lượng mà không biến một đợt ingest lớn thành sự cố quá tải.

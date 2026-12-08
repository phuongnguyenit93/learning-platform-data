# Ghi theo lô qua bulk API và giới hạn kích thước yêu cầu

Trong module **OBSERVABILITY_TRACING_TOOLING_JAEGER**, bài học này trình bày cách ghi trace vào OpenSearch hoặc Elasticsearch theo lô và kiểm soát kích thước mỗi yêu cầu. Jaeger v2 tiếp nhận trace qua OpenTelemetry/OTLP, xử lý chúng trong pipeline Collector rồi chuyển dữ liệu tới storage integration được cấu hình. Khi backend dùng OpenSearch hoặc Elasticsearch, writer thường gom nhiều document và gửi qua Bulk API để giảm overhead của các request riêng lẻ. Batch quá nhỏ làm tăng số lần gọi và chi phí mạng; batch quá lớn làm tăng bộ nhớ, thời gian xử lý, nguy cơ vượt giới hạn request và phạm vi dữ liệu phải retry.

Mục tiêu là chọn batch theo cả số document, số byte và thời gian chờ; hiểu định dạng NDJSON của Bulk API; xử lý partial failure; giới hạn số bulk request chạy đồng thời; và chẩn đoán lỗi payload quá lớn. Kích thước phù hợp phụ thuộc kích thước span thực tế, mapping, cấu hình cluster, proxy và phiên bản integration. Không có một con số batch cố định phù hợp cho mọi Jaeger deployment.

## 1. Vì sao ghi theo lô

Nếu gửi từng span bằng một request riêng, một luồng có 10.000 span/giây có thể tạo ra số lượng request HTTP rất lớn. Mỗi request đều có chi phí thiết lập kết nối, header, xác thực, điều phối thread và xử lý phía backend. Bulk API cho phép gửi nhiều thao tác index trong một HTTP request.

Lợi ích chính:

- Giảm số request HTTP so với ghi từng document.
- Tăng khả năng tận dụng kết nối và throughput của backend.
- Cho phép writer điều chỉnh kích thước lô theo tải.
- Giảm overhead xử lý request ở OpenSearch/Elasticsearch.

Bulk không miễn phí. Một request lớn cần được parse, phân phối tới shard và xử lý trong backend. Nó có thể tạo áp lực bộ nhớ, CPU, network và write thread pool. Một batch rất lớn cũng làm tăng thời gian chờ phản hồi và khiến retry tốn kém hơn.

Vì vậy, hãy tối ưu throughput trong giới hạn latency và tài nguyên. Chỉ tăng batch size khi đã đo được backend còn năng lực và request hiện tại chưa đủ hiệu quả.

## 2. Bulk API dùng định dạng NDJSON

Bulk API của OpenSearch và Elasticsearch nhận nội dung theo định dạng Newline Delimited JSON (NDJSON). Mỗi thao tác thường gồm một dòng metadata/action và, với thao tác index/create/update, một dòng document hoặc payload tương ứng. Các dòng được phân tách bằng newline; request thường cần newline ở cuối.

Ví dụ minh họa thao tác index:

~~~http
POST /_bulk
Content-Type: application/x-ndjson

{"index":{"_index":"trace-documents","_id":"doc-001"}}
{"service":"checkout-api","operation":"checkout.submit","duration_ms":120}
{"index":{"_index":"trace-documents","_id":"doc-002"}}
{"service":"payment-api","operation":"payment.authorize","duration_ms":340}
~~~

Đây là ví dụ về framing của Bulk API; document JSON ở đây chỉ là dữ liệu minh họa, không phải schema span của Jaeger. Storage adapter của Jaeger quyết định cấu trúc document, index/alias, ID, mapping và metadata được ghi.

Các điểm cần nhớ:

- Dòng action xác định thao tác và metadata như index hoặc document ID.
- Dòng source chứa document được index; định dạng cụ thể do writer tạo.
- Không dùng pretty-printed JSON nhiều dòng cho một document trong bulk body.
- Mỗi action/source phải giữ đúng thứ tự.
- Dữ liệu phải được mã hóa UTF-8 và phân tách đúng bằng newline.
- Thiếu newline cuối có thể làm request bị parse lỗi hoặc document cuối không được nhận đúng, tùy client và API.

Với Jaeger, nên để storage integration tạo Bulk request. Không tự gửi document theo schema giả định hoặc ghi trực tiếp vào index nội bộ nếu chưa xác minh schema và API của đúng phiên bản.

## 3. Batch cần giới hạn theo bytes, số document và thời gian

Một writer ổn định thường dùng nhiều ngưỡng flush thay vì chỉ một ngưỡng. Có thể gửi batch khi điều kiện đầu tiên đạt:

1. **Byte limit:** tổng kích thước body đã gần ngưỡng mục tiêu.
2. **Document/action count:** số span hoặc thao tác trong batch đạt giới hạn.
3. **Flush interval:** đã hết thời gian chờ tối đa kể từ lần gửi trước, kể cả khi lưu lượng thấp.

Ví dụ một cấu hình thiết kế minh họa:

| Ngưỡng | Giá trị minh họa | Mục đích |
|---|---:|---|
| Target bulk body | 5 MiB | Giữ request ở kích thước vừa phải |
| Max actions | 2.000 | Tránh một batch có quá nhiều document nhỏ |
| Flush interval | 1 giây | Giới hạn độ trễ khi lưu lượng thấp |
| Max in-flight bulk requests | 2 | Hạn chế số request đồng thời và bộ nhớ |

Các con số trên chỉ để minh họa cách phối hợp ngưỡng. Hãy benchmark để chọn giá trị thực tế; một span có nhiều attributes, events hoặc stack trace có thể lớn hơn đáng kể span thông thường.

Byte limit cần được tính trên payload thực tế sau serialization, không chỉ cộng kích thước object trong bộ nhớ. Tổng body gồm action metadata, document source, dấu newline và các byte UTF-8. Chuỗi Unicode có thể chiếm nhiều byte hơn số ký tự. Nếu writer không cung cấp giới hạn byte trực tiếp, hãy xác định cách nó ước lượng kích thước và kiểm tra bằng request thực tế.

Không nên chờ batch đầy mới gửi. Khi traffic thấp, flush interval giúp trace sớm có thể truy vấn được. Ngược lại, interval quá ngắn khiến bulk nhỏ và tăng overhead. Hãy cân bằng throughput với độ trễ từ lúc Collector nhận span tới lúc trace xuất hiện trong Jaeger Query.

## 4. Chọn kích thước mục tiêu an toàn

Kích thước bulk tối ưu không đồng nghĩa kích thước lớn nhất mà cluster chấp nhận. Một batch nhỏ hơn giới hạn backend thường giúp giảm memory spike và thời gian xử lý, đồng thời để lại khoảng dự phòng cho metadata và biến động kích thước document.

Khi chọn target:

- Đo phân phối kích thước span sau serialization, gồm p50, p95 và p99.
- Ước lượng số span trong một batch theo byte limit, không chỉ theo số lượng.
- Chừa headroom dưới giới hạn request của backend và mọi proxy ở giữa.
- Kiểm tra payload lớn nhất, chẳng hạn span có nhiều events hoặc attributes.
- Đo thời gian bulk request và mức tải của write thread pool.
- Tăng từng bước và so sánh throughput, p95/p99 latency, lỗi và RAM.

Ví dụ nếu target body là 5 MiB và kích thước document trung bình khoảng 2 KiB, batch có thể chứa vài nghìn document. Nhưng nếu document ở đuôi phân phối lớn gấp nhiều lần trung bình, giới hạn theo count đơn thuần có thể tạo body quá lớn. Cần theo dõi byte thực tế của từng batch.

Đừng đặt target bằng đúng giới hạn **http.max_content_length**. Ngoài body còn có overhead ở client, proxy và transport; kích thước có thể thay đổi sau encoding hoặc khi metadata được thêm vào. Khoảng dự phòng giúp tránh request chạm giới hạn trong giờ cao điểm.

## 5. Giới hạn kích thước request ở backend và các tầng mạng

OpenSearch và Elasticsearch có cấu hình giới hạn kích thước HTTP request body, thường được gọi là **http.max_content_length**. Giá trị mặc định, phạm vi cấu hình, khả năng thay đổi động hay yêu cầu restart phụ thuộc sản phẩm và phiên bản. Hãy kiểm tra tài liệu của đúng release và cấu hình node thực tế trước khi điều chỉnh.

Request có thể bị từ chối trước khi Bulk API xử lý nếu body vượt giới hạn. Ngoài giới hạn ở backend, còn có thể có giới hạn thấp hơn tại:

- Ingress controller hoặc reverse proxy.
- API gateway hoặc load balancer.
- Service mesh proxy.
- HTTP client hoặc thư viện transport.
- Hệ thống kiểm tra bảo mật nằm trên đường truyền.

Do đó, việc tăng giới hạn tại OpenSearch/Elasticsearch không giải quyết được nếu ingress vẫn chặn request nhỏ hơn. Xác định chính xác thành phần trả lỗi và giới hạn áp dụng ở từng hop.

Không tăng **http.max_content_length** ngay khi gặp lỗi request quá lớn. Trước hết hãy giảm bulk body và kiểm tra có span/document bất thường hay không. Tăng giới hạn có thể khiến backend phải nhận và xử lý các request rất lớn, tạo memory pressure hoặc làm các request khác chậm hơn. Chỉ điều chỉnh sau khi đã đo RAM, heap, network, write queue và khả năng xử lý của cluster.

## 6. Hiểu phản hồi Bulk API và partial failure

Bulk API có thể trả HTTP thành công nhưng một số item bên trong thất bại. Vì vậy, chỉ kiểm tra status HTTP 200 là chưa đủ. Response bulk có trường tổng hợp **errors** và danh sách **items**; mỗi item có status và thông tin lỗi riêng.

Ví dụ phản hồi rút gọn:

~~~json
{
  "errors": true,
  "items": [
    {
      "index": {
        "_index": "trace-documents",
        "_id": "doc-001",
        "status": 201
      }
    },
    {
      "index": {
        "_index": "trace-documents",
        "_id": "doc-002",
        "status": 429,
        "error": {
          "type": "es_rejected_execution_exception",
          "reason": "rejected execution"
        }
      }
    }
  ]
}
~~~

Item đầu đã được ghi; item thứ hai bị từ chối do backend quá tải. Bulk request không phải transaction nguyên tử: thành công của một item không bị rollback chỉ vì item khác thất bại.

Writer cần đọc kết quả theo từng item và phân loại:

| Loại kết quả | Ví dụ | Hành động thường dùng |
|---|---|---|
| Thành công | 200, 201 | Xác nhận item đã ghi |
| Quá tải tạm thời | 429, một số lỗi 5xx | Retry có backoff và giới hạn số lần |
| Lỗi dữ liệu/mapping | 400 do mapping hoặc document không hợp lệ | Không retry nguyên trạng; sửa mapping hoặc dữ liệu |
| Không xác thực/không có quyền | 401, 403 | Sửa credential hoặc quyền, tránh retry liên tục |
| Không tìm thấy tài nguyên | 404 tùy endpoint/index | Kiểm tra index, alias và cấu hình đích |
| Body quá lớn | 413 hoặc thông báo content length vượt giới hạn | Chia nhỏ batch hoặc xử lý document quá lớn |

Mã status và kiểu lỗi cụ thể có thể khác giữa phiên bản và proxy. Hãy đọc response body và log phía backend để phân loại đúng thay vì chỉ dựa vào HTTP status.

## 7. Retry an toàn và tránh gửi lại toàn bộ dữ liệu không cần thiết

Khi một bulk request có partial failure, retry toàn bộ batch có thể gửi lại cả những item đã thành công. Hành vi này có thể tạo document trùng nếu writer dùng ID tự sinh hoặc thao tác không idempotent. Với thao tác index dùng document ID ổn định, việc ghi lại cùng ID có thể ghi đè document, nhưng vẫn tiêu tốn tài nguyên và có thể ảnh hưởng semantics nếu document đã thay đổi.

Nguyên tắc xử lý:

- Giữ kết quả từng item theo đúng thứ tự request.
- Chỉ retry item có lỗi tạm thời và được xác định là có thể retry.
- Không retry lỗi mapping hoặc document sai định dạng nếu chưa sửa nguyên nhân.
- Dùng exponential backoff cùng jitter cho 429 và lỗi tạm thời.
- Giới hạn số lần retry và tổng thời gian giữ item trong hàng đợi.
- Dùng ID ổn định hoặc cơ chế idempotency mà storage integration hỗ trợ.
- Ghi nhận item bị loại vĩnh viễn và lý do, tránh drop âm thầm.

Ví dụ chiến lược backoff minh họa:

~~~text
attempt 1: wait 200 ms + jitter
attempt 2: wait 400 ms + jitter
attempt 3: wait 800 ms + jitter
...
stop when retry limit or delivery deadline is reached
~~~

Các khoảng chờ chỉ là ví dụ; cần điều chỉnh theo latency và khả năng phục hồi của backend. Khi cluster trả 429 liên tục, tăng tốc retry sẽ làm tình trạng quá tải nặng hơn. Backoff giúp giảm áp lực trong lúc write queue và shard phục hồi.

Nếu writer chỉ hỗ trợ retry nguyên bulk request, hãy kiểm tra cách nó bảo đảm ID và xử lý item đã thành công. Không giả định retry toàn batch là an toàn với mọi storage adapter.

## 8. Xử lý request quá lớn và document quá lớn

Có hai tình huống khác nhau:

**Batch vượt giới hạn nhưng từng document hợp lệ**

Giảm số document trong batch hoặc chia batch thành các phần nhỏ hơn. Nếu nhận 413, request thường đã bị từ chối ở tầng HTTP và không có item nào trong body được xử lý, nhưng cần xác minh hành vi của proxy và backend cụ thể trước khi tự động gửi lại.

**Một document riêng lẻ đã vượt giới hạn**

Chia batch không giải quyết được. Cần xác định vì sao span/document quá lớn: quá nhiều attributes, event dày đặc, stack trace dài, payload hoặc nội dung request được ghi nhầm vào span. Hãy giảm dữ liệu ngay từ instrumentation hoặc dùng processor phù hợp để lọc/giới hạn thuộc tính theo chính sách.

Các bước điều tra:

1. Ghi nhận kích thước byte của bulk body và kích thước từng document nếu writer hỗ trợ.
2. Xác định request bị chặn ở client, proxy hay backend.
3. Tìm span có payload lớn bất thường và nhóm attributes/events tạo ra kích thước.
4. Kiểm tra có dữ liệu nhạy cảm hoặc nội dung request/response bị ghi vào span không.
5. Giảm batch size nếu tổng body quá lớn.
6. Giảm hoặc chuẩn hóa thuộc tính nếu một document quá lớn.
7. Chỉ tăng giới hạn backend sau khi đánh giá tài nguyên và các tầng mạng.
8. Gửi lại dữ liệu thử nghiệm và xác minh trace có thể truy vấn đầy đủ.

Không cắt tùy tiện document đã serialize ở giữa byte hoặc giữa trường JSON. Việc đó làm payload không hợp lệ và có thể làm mất toàn bộ batch. Nếu cần giới hạn span, hãy lọc hoặc truncate thuộc tính ở cấp instrumentation/processor theo quy tắc đã xác định trước khi serialization.

## 9. Backpressure, hàng đợi và số request đồng thời

Bulk writer thường có buffer hoặc queue giữa pipeline nhận span và thao tác ghi storage. Khi OpenSearch/Elasticsearch chậm hơn tốc độ ingest, queue tăng. Nếu tiếp tục nhận dữ liệu mà không giới hạn, bộ nhớ có thể tăng đến mức gây OOM hoặc làm mất span.

Các cơ chế cần xem xét:

- **Bounded queue:** giới hạn số batch hoặc số byte đang chờ.
- **Max in-flight requests:** giới hạn bulk request đồng thời.
- **Backpressure:** giảm tốc độ nhận hoặc trả lỗi tạm thời khi queue đầy nếu pipeline hỗ trợ.
- **Retry queue:** tách item lỗi tạm thời khỏi batch mới, có giới hạn.
- **Flush timeout:** tránh giữ batch quá lâu khi lưu lượng thấp.
- **Graceful shutdown:** flush dữ liệu còn trong buffer trong thời gian dừng được cấp.

Tăng số bulk request đồng thời không phải lúc nào cũng tăng throughput. Quá nhiều request có thể làm write thread pool bị từ chối, tăng merge pressure và khiến p99 latency xấu đi. Hãy tăng concurrency từng bước, quan sát CPU, heap, disk I/O, queue và 429.

Khi chạy nhiều Collector hoặc Jaeger replica, tổng số bulk request là tổng từ tất cả replica. Một cấu hình concurrency nhỏ trên mỗi pod vẫn có thể tạo tải lớn khi số pod tăng. Hãy tính ngân sách toàn cụm và bảo đảm autoscaling không tạo burst vượt năng lực storage.

## 10. Đặt batch và bulk writer trong pipeline Jaeger v2

Jaeger v2 dùng mô hình pipeline OpenTelemetry Collector để nhận và xử lý trace. Storage integration chịu trách nhiệm chuyển span sang định dạng và API của backend. Tùy distribution, writer có thể dùng exporter hoặc storage extension riêng; không phải mọi component đều cung cấp cùng tùy chọn batch, queue và retry.

Luồng khái quát:

~~~text
Ứng dụng
   |
   | OTLP
   v
Jaeger v2 receiver
   |
   v
Traces pipeline / processors
   |
   v
Storage writer hoặc exporter
   |
   +--> Serialize span document
   |
   +--> Buffer theo byte / count / thời gian
   |
   +--> Bulk API request
             |
             v
      OpenSearch / Elasticsearch
~~~

Khi kiểm tra cấu hình, xác định:

- Component storage nào thực sự được binary Jaeger v2 đóng gói.
- Batch processor của Collector có chỉ gom OTLP batch hay writer còn có bulk buffer riêng.
- Các ngưỡng batch, queue, timeout và retry thuộc component nào.
- Cấu hình endpoint, index/alias, TLS, authentication và request timeout.
- Backend trả lỗi item-level có được writer xử lý đúng hay không.

Không nhầm batch processor ở pipeline với bulk batching trong storage writer. Một batch OTLP có thể được chuyển thành nhiều bulk request; ngược lại, writer có thể gom nhiều batch OTLP vào một bulk request. Hãy đọc tài liệu đúng phiên bản của component và quan sát request thực tế để hiểu hai tầng này.

Tránh sao chép cấu hình exporter Elasticsearch/OpenSearch của một phiên bản Collector khác vào Jaeger v2 mà chưa kiểm tra schema. Tên trường, component type, khả năng retry và queue có thể khác giữa các distribution.

## 11. Theo dõi sức khỏe bulk ingestion

Để biết batch size có phù hợp hay không, cần theo dõi cả phía writer lẫn backend.

| Tín hiệu | Ý nghĩa |
|---|---|
| Bulk request size bytes | Phân phối kích thước body thực tế |
| Documents/actions per bulk | Số item trong mỗi request |
| Bulk request duration | Thời gian backend xử lý request |
| Bulk item failures | Số item thất bại theo loại lỗi |
| HTTP 413 / content length errors | Body vượt giới hạn tại một tầng |
| HTTP 429 / write rejections | Backend đang chịu áp lực hoặc queue đầy |
| Retry count và retry age | Mức độ phục hồi và thời gian dữ liệu bị trì hoãn |
| Queue size / queue bytes | Backlog giữa ingest và storage |
| Dropped spans | Dữ liệu không được ghi sau khi hết retry hoặc queue đầy |
| Backend heap, CPU, disk và merge | Khả năng tiếp nhận và lưu trữ |

Quan sát p50/p95/p99 của bulk request duration và request size, không chỉ giá trị trung bình. Một số batch lớn bất thường có thể gây spike dù trung bình vẫn thấp. Theo dõi số span được Collector nhận, số span writer gửi, số item backend xác nhận và số item bị drop để phát hiện chênh lệch.

Log lỗi cần có thông tin hữu ích như backend endpoint, index/alias, loại lỗi, số item trong batch và kích thước request. Tránh ghi toàn bộ document hoặc attributes nhạy cảm vào log. Có thể ghi Trace ID/Span ID khi cần điều tra nếu chính sách dữ liệu cho phép.

## 12. Ví dụ điều chỉnh khi gặp 413 và 429

Giả sử Jaeger v2 gửi bulk body khoảng 18 MiB qua một proxy có giới hạn 10 MiB. Backend OpenSearch chấp nhận request tới 100 MiB, nhưng proxy từ chối bằng HTTP 413. Tăng giới hạn backend không giải quyết được vì request bị chặn trước khi tới cluster. Cách xử lý là giảm byte target của writer xuống dưới giới hạn proxy, chừa headroom cho biến động payload, rồi kiểm tra lại đường truyền.

Trong tình huống khác, request body chỉ 4 MiB nhưng OpenSearch thường trả 429. Đây không phải lỗi request quá lớn. Backend có thể đang thiếu năng lực ghi, write queue đầy, shard đang bận hoặc concurrency quá cao. Hãy giảm concurrency hoặc tốc độ gửi, áp dụng backoff, kiểm tra shard/heap/disk và xem batch size có làm tăng thời gian xử lý hay không.

| Lỗi | Hướng xử lý đầu tiên |
|---|---|
| 413 / request body too large | Xác định tầng giới hạn; giảm batch bytes; tìm document bất thường |
| 429 / rejected execution | Backoff; giảm concurrency; kiểm tra write queue và năng lực cluster |
| 400 / mapping exception | Kiểm tra mapping/document; sửa dữ liệu hoặc mapping có kiểm soát |
| 401/403 | Kiểm tra credential, role và quyền index |
| 5xx hoặc timeout | Kiểm tra backend health, network và retry budget |
| Queue tăng liên tục | So sánh ingest rate với storage throughput; điều chỉnh backpressure và năng lực |

Không dùng cùng một cách xử lý cho 413 và 429. Một lỗi liên quan kích thước request; lỗi còn lại thường phản ánh khả năng tiếp nhận hoặc xử lý hiện tại. Chẩn đoán đúng giúp tránh tăng giới hạn body khi backend thực ra đang quá tải.

## 13. Quy trình triển khai và hiệu chỉnh

1. Xác định storage integration và phiên bản OpenSearch/Elasticsearch đang chạy.
2. Xác minh Bulk API, endpoint, authentication, TLS và giới hạn request ở backend cùng các proxy.
3. Đo kích thước span/document sau serialization, bao gồm phân phối và trường hợp lớn bất thường.
4. Chọn byte target thấp hơn giới hạn nhỏ nhất trên đường truyền.
5. Đặt thêm ngưỡng số action và flush interval để xử lý cả batch lớn lẫn traffic thấp.
6. Giới hạn queue, số bulk request đồng thời và tổng retry budget.
7. Kiểm tra writer có đọc partial item failures và retry đúng item hay không.
8. Tạo workload có document nhỏ, trung bình, lớn; có lỗi mapping và tải tăng đột biến.
9. Đo throughput, request latency, 413, 429, queue, dropped spans và tài nguyên backend.
10. Tăng batch/concurrency từng bước, chỉ giữ thay đổi cải thiện throughput mà không làm xấu latency hoặc reliability.
11. Kiểm tra trace sau ghi bằng Jaeger Query/UI, gồm Trace ID, số span, attributes và quan hệ cha-con.
12. Ghi lại cấu hình, giới hạn thực tế và runbook xử lý 413, 429, partial failure cùng queue backlog.

## 14. Checklist ghi trace theo lô

- [ ] Đã xác định storage writer và phiên bản OpenSearch/Elasticsearch.
- [ ] Bulk body dùng NDJSON đúng định dạng và có newline kết thúc.
- [ ] Byte size được đo sau serialization, tính cả metadata và newline.
- [ ] Batch có giới hạn theo bytes, số action và flush interval.
- [ ] Target body thấp hơn giới hạn nhỏ nhất ở backend, proxy và client.
- [ ] Đã kiểm tra kích thước document lớn bất thường.
- [ ] Bulk response được kiểm tra cả HTTP status lẫn từng item.
- [ ] Partial failure được phân loại; chỉ retry lỗi tạm thời.
- [ ] Retry có exponential backoff, jitter và giới hạn thời gian/số lần.
- [ ] ID và semantics ghi dữ liệu hỗ trợ retry an toàn theo integration.
- [ ] Queue và số bulk request đồng thời được giới hạn.
- [ ] 413 được phân biệt với 429 và lỗi mapping.
- [ ] Metrics theo dõi request size, latency, item failures, retry, queue và dropped spans.
- [ ] Trace sau ghi được truy vấn lại qua Jaeger UI/API.
- [ ] Cấu hình batch và component được xác minh theo đúng Jaeger v2 distribution.

Ghi theo lô giúp giảm overhead và tăng hiệu quả ingestion, nhưng chỉ bền vững khi batch được giới hạn theo byte, số document và thời gian. Hãy kiểm tra partial failure ở cấp item, retry có backoff, kiểm soát concurrency và xác định đúng tầng tạo lỗi kích thước request. Khi các giới hạn này được đo và xác minh theo integration đang chạy, Jaeger v2 có thể chuyển trace tới OpenSearch/Elasticsearch ổn định hơn mà không che giấu tình trạng quá tải hoặc mất dữ liệu.

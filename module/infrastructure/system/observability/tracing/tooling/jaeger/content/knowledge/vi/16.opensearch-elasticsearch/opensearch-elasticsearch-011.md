# Xử lý span bị từ chối lặp lại và lựa chọn fail, drop hoặc dead-letter

Jaeger cần lưu span đầy đủ để có thể tìm kiếm trace và phân tích quan hệ giữa các dịch vụ. Khi Jaeger v2 ghi trace vào OpenSearch hoặc Elasticsearch, backend có thể từ chối document hoặc bulk request do quá tải, lỗi mạng, mapping không tương thích, thiếu quyền hay index không sẵn sàng. Nếu cùng một span bị gửi lại nhiều lần mà nguyên nhân không được xử lý, hàng đợi có thể tăng, exporter tiếp tục retry, backend càng quá tải và dữ liệu mới cũng bị chậm hoặc mất.

Khi gặp lỗi ghi lặp lại, cần phân loại nguyên nhân trước khi quyết định **fail**, **drop** hay **dead-letter**. Fail giữ lỗi ở trạng thái có thể quan sát và yêu cầu tầng gửi xử lý theo chính sách retry hoặc báo thất bại. Drop loại bỏ dữ liệu có chủ đích và phải ghi nhận số lượng cùng lý do. Dead-letter chuyển dữ liệu không thể ghi vào một nơi lưu riêng, có thể bảo vệ và phát lại sau khi sửa lỗi. Không có lựa chọn nào phù hợp cho mọi loại lỗi; quyết định phải dựa trên khả năng phục hồi, mức độ quan trọng của trace và nguy cơ làm quá tải hệ thống.

## 1. Span bị từ chối xảy ra ở đâu trong luồng ghi?

Luồng lưu trữ thường bắt đầu ở ứng dụng instrument bằng OpenTelemetry, sau đó export OTLP tới Jaeger v2. Collector pipeline nhận, xử lý và chuyển span qua storage exporter. Storage exporter ghi dữ liệu vào OpenSearch hoặc Elasticsearch thông qua API của backend.

```mermaid
flowchart LR
    A["Ứng dụng / OTLP"] --> B["Jaeger v2 receiver"]
    B --> C["Collector processors"]
    C --> D["Storage exporter"]
    D --> E["Bulk API"]
    E --> F["OpenSearch / Elasticsearch"]
    F -->|Thành công| G["Trace có thể truy vấn"]
    F -->|Từ chối| H["Phân loại lỗi"]
    H --> I["Retry / Fail"]
    H --> J["Drop có kiểm soát"]
    H --> K["Dead-letter"]
```

Cần xác định lỗi phát sinh ở tầng nào:

- Receiver không nhận được OTLP do kết nối, xác thực hoặc payload không hợp lệ.
- Processor từ chối hoặc loại span do cấu hình, filter, sampling hay giới hạn bộ nhớ.
- Exporter không kết nối được backend hoặc không thể tạo bulk request.
- Backend nhận bulk request nhưng từ chối một số hoặc tất cả document.
- Backend đã ghi dữ liệu nhưng Query chưa tìm thấy do index, refresh, mapping hoặc cấu hình đọc.

Một phản hồi HTTP thành công cho bulk request không nhất thiết có nghĩa mọi document đều được ghi. API bulk của OpenSearch/Elasticsearch có thể trả phản hồi tổng thể thành công nhưng trường `errors` cho biết có item thất bại. Cần đọc kết quả từng item hoặc log của storage client; chỉ nhìn HTTP status 200 có thể bỏ sót lỗi ghi một phần.

## 2. Phân biệt lỗi tạm thời và lỗi vĩnh viễn

Retry phù hợp với lỗi có khả năng tự hết sau một khoảng thời gian. Nó không sửa được lỗi cấu hình hoặc dữ liệu không hợp lệ. Trước khi thiết lập retry, phân loại lỗi theo status, thông báo backend và item thất bại.

| Dấu hiệu | Nhóm lỗi thường gặp | Hướng xử lý ban đầu |
|---|---|---|
| Timeout, connection reset, DNS tạm thời | Tạm thời | Retry có backoff; kiểm tra mạng và backend |
| HTTP 429 / too many requests | Quá tải hoặc giới hạn tốc độ | Giảm áp lực, backoff và kiểm tra indexing pressure |
| HTTP 502/503/504 hoặc lỗi 5xx | Backend/proxy tạm thời không sẵn sàng | Retry có giới hạn; kiểm tra cluster health |
| HTTP 400 do mapping hoặc parse | Dữ liệu/cấu hình không hợp lệ | Không retry nguyên trạng; sửa mapping hoặc chuẩn hóa dữ liệu |
| HTTP 401/403 | Credential hoặc quyền không đúng | Sửa xác thực/role; retry liên tục không có ích |
| HTTP 404 do index/alias không tồn tại | Cấu hình hoặc lifecycle/index chưa sẵn sàng | Kiểm tra index prefix, template, alias và quyền tạo index |
| HTTP 413 / payload quá lớn | Bulk request vượt giới hạn | Chia nhỏ batch, giới hạn kích thước span/document |
| Lỗi chứng chỉ hoặc hostname TLS | Cấu hình bảo mật | Sửa CA, certificate hoặc hostname |
| Bulk response có một số item lỗi | Lỗi từng document | Phân loại từng item; tránh retry toàn bộ nếu có thể |

Một mã HTTP chỉ là manh mối ban đầu. Ví dụ 400 có thể do mapping conflict, trường sai kiểu hoặc request sai định dạng; cần đọc `error.type`, `reason` và index liên quan. Lỗi 404 có thể là index chưa được tạo, alias sai hoặc endpoint sai. Hãy dựa trên phản hồi thực tế của backend và log storage exporter.

Nếu lỗi là tạm thời, retry có thể thành công sau khi backend hồi phục. Nếu lỗi là vĩnh viễn, retry lặp lại chỉ tiêu thụ queue, CPU, mạng và log. Với bulk response có lỗi từng item, cần biết storage exporter đang xử lý lỗi item ra sao: có thể retry cả batch, chỉ retry item lỗi hoặc trả lỗi tổng hợp. Hành vi này phụ thuộc phiên bản và implementation; không giả định mọi exporter xử lý giống nhau.

## 3. Retry và backoff để tránh làm backend quá tải

Retry giúp phục hồi khi backend tạm thời không sẵn sàng. Tuy nhiên, retry ngay lập tức hoặc retry vô hạn có thể tạo vòng lặp áp lực: nhiều exporter cùng gửi lại, backend tiếp tục quá tải, queue đầy và các request mới bị chậm.

Một chính sách retry nên có:

- **Exponential backoff:** tăng dần thời gian chờ giữa các lần thử.
- **Jitter:** thêm biến thiên ngẫu nhiên để nhiều client không retry cùng một thời điểm.
- **Giới hạn thời gian hoặc số lần:** tránh giữ dữ liệu vô thời hạn trong bộ nhớ.
- **Phân loại lỗi:** chỉ retry lỗi có khả năng phục hồi; lỗi dữ liệu hoặc quyền cần xử lý cấu hình.
- **Giới hạn concurrency:** tránh tăng số bulk request trong lúc backend đã báo quá tải.
- **Quan sát queue:** theo dõi số item chờ, tuổi item cũ nhất và số lần retry.

Ví dụ về lịch backoff minh họa:

```text
Lần thử 1: 1 giây
Lần thử 2: 2 giây
Lần thử 3: 4 giây
Lần thử 4: 8 giây
Các lần sau: tăng đến giới hạn cấu hình
```

Jitter làm thời gian thực tế dao động quanh các mức cơ sở. Giá trị cụ thể cần dựa trên thời gian backend phục hồi và yêu cầu latency của trace. Không dùng ví dụ này như cấu hình mặc định cho mọi exporter.

Nếu retry hết thời gian cho phép, cần xác định bước tiếp theo: trả lỗi để tầng trước retry, ghi vào persistent queue, chuyển dead-letter hoặc drop theo chính sách đã phê duyệt. Một queue chỉ nằm trong RAM sẽ mất dữ liệu khi tiến trình restart hoặc OOM. Nếu cần chịu restart, dùng persistent queue được component hỗ trợ và lưu trên volume bền vững; kiểm tra cả dung lượng đĩa, quyền truy cập và cách xử lý queue sau khi nâng cấp.

## 4. Fail: giữ lỗi hiển thị và chuyển trách nhiệm xử lý lên tầng gửi

Fail phù hợp khi mất trace là điều không được phép xảy ra âm thầm và hệ thống gửi có khả năng nhận lỗi, retry hoặc lưu tạm. Khi exporter không thể ghi dữ liệu, nó trả lỗi cho pipeline hoặc caller theo hợp đồng của component. Collector có thể retry theo cấu hình; tầng upstream có thể nhận lỗi OTLP và áp dụng retry/backoff.

Fail có các lợi ích:

- Lỗi không bị biến thành thành công giả.
- Alert và metric có thể phản ánh tình trạng ghi thất bại.
- Tầng upstream có cơ hội giữ hoặc gửi lại dữ liệu nếu hỗ trợ.
- Dữ liệu không hợp lệ không bị retry vô hạn mà không có chẩn đoán nếu phân loại đúng.

Nhưng fail không tự bảo đảm dữ liệu được giữ. Nếu SDK hoặc Collector upstream không retry, không có queue bền vững và request đã bị từ chối, span vẫn có thể mất. Cần xác minh hành vi end-to-end của cả chuỗi exporter và receiver, bao gồm timeout, retry, queue và thời điểm ACK.

Không nên để fail tạo ra một vòng retry vô hạn giữa nhiều Collector. Ví dụ, gateway gửi OTLP tới Jaeger, Jaeger trả lỗi do backend từ chối, gateway retry vô thời hạn trong khi Jaeger cũng đang giữ queue retry. Hai tầng cùng retry có thể nhân số lần gửi và kéo dài backlog. Chọn một tầng sở hữu retry chính, đặt deadline hợp lý và thiết kế backpressure rõ ràng.

Fail là lựa chọn phù hợp khi:

- Trace có giá trị kiểm toán hoặc điều tra cao.
- Upstream có persistent queue và khả năng retry.
- Lỗi cần được xử lý ngay, không thể chấp nhận mất dữ liệu.
- Có cơ chế cảnh báo và vận hành để xử lý backlog.

## 5. Drop: loại bỏ có chủ đích và có số liệu

Drop có nghĩa là bỏ span hoặc document không thể ghi. Đây là lựa chọn có thể cần thiết khi dữ liệu không hợp lệ, không thể sửa tự động hoặc hệ thống phải bảo vệ backend trước tình trạng quá tải nghiêm trọng. Tuy nhiên, drop phải là quyết định có kiểm soát, có lý do và có metric.

Không nên drop chỉ vì retry đã thất bại một lần. Trước khi loại bỏ, xác định:

- Lỗi có thực sự vĩnh viễn hay chỉ là backend tạm thời quá tải?
- Span có thể được chuẩn hóa hoặc sửa trước khi gửi lại không?
- Có cần lưu bản sao vào dead-letter để điều tra không?
- Dữ liệu có thuộc nhóm trace quan trọng cần bảo toàn không?
- Chính sách retention và bảo mật có cho phép lưu payload lỗi ở nơi khác không?

Các trường hợp có thể cân nhắc drop:

- Span chứa document không hợp lệ và không thể sửa theo quy tắc an toàn.
- Dữ liệu bị loại theo chính sách bảo vệ thông tin hoặc giới hạn cardinality đã định.
- Queue đã đạt giới hạn và chính sách vận hành ưu tiên bảo vệ hệ thống cốt lõi, sau khi đã thử các biện pháp backpressure/overflow được thiết kế.
- Dữ liệu trùng lặp hoặc không còn giá trị theo quy tắc rõ ràng của pipeline.

Drop phải được đo lường bằng số span, số trace bị ảnh hưởng, nguyên nhân, service nguồn và khoảng thời gian. Nếu chỉ log một dòng cho mỗi span, lượng log có thể tăng theo chính lượng telemetry bị lỗi. Nên dùng metric tổng hợp, log có sampling hoặc rate limit và alert theo tỷ lệ drop.

Khi drop xảy ra, Jaeger UI sẽ không thể hiển thị span bị loại. Nếu chỉ một số item trong bulk bị drop, trace có thể còn một phần và trông giống như thiếu instrumentation. Hãy ghi nhận rõ dữ liệu bị drop ở tầng nào để người điều tra không kết luận nhầm rằng ứng dụng không tạo span.

## 6. Dead-letter: giữ dữ liệu lỗi để xử lý sau

Dead-letter queue (DLQ) là nơi lưu riêng các span hoặc batch không thể ghi vào storage chính. Mục tiêu là giữ lại dữ liệu thất bại để phân tích nguyên nhân, sửa dữ liệu hoặc cấu hình rồi phát lại. DLQ phù hợp khi không thể retry nguyên trạng mãi mãi nhưng vẫn cần bảo toàn telemetry.

DLQ có thể được xây dựng bằng một queue hoặc storage riêng, chẳng hạn Kafka, object storage hoặc một Collector pipeline chuyên dụng. Cần xác nhận component đang dùng có hỗ trợ dead-letter trực tiếp hay không. Không phải Jaeger v2 storage exporter hoặc mọi OpenTelemetry Collector exporter đều có tùy chọn DLQ tích hợp sẵn. Nếu không có, cần thiết kế một tầng trung gian hoặc consumer xử lý lỗi; không thêm một trường cấu hình DLQ không được component hỗ trợ.

Luồng tham khảo:

```mermaid
flowchart TD
    A["OTLP spans"] --> B["Jaeger v2 / storage exporter"]
    B --> C{"Ghi backend thành công?"}
    C -->|Có| D["OpenSearch / Elasticsearch"]
    C -->|Không| E{"Lỗi tạm thời?"}
    E -->|Có| F["Retry có backoff"]
    F --> B
    E -->|Không / hết retry| G["Dead-letter queue"]
    G --> H["Điều tra và sửa lỗi"]
    H --> I["Kiểm tra, replay có kiểm soát"]
    I --> B
    G --> J["Retention / cảnh báo DLQ"]
```

Một bản ghi DLQ hữu ích nên giữ:

- Payload OTLP hoặc biểu diễn span đủ để tái tạo dữ liệu gốc.
- Trace ID, span ID và service/resource attributes.
- Timestamp, batch ID hoặc metadata nhận dạng lần gửi.
- Backend đích, index/alias liên quan và loại thao tác.
- HTTP status, error type, reason và thời điểm lỗi.
- Số lần retry và thời điểm thử gần nhất.
- Phiên bản schema hoặc instrumentation nếu có.

Không chỉ lưu chuỗi thông báo lỗi rồi bỏ payload span. Nếu thiếu payload và metadata, sẽ không thể phát lại hoặc hiểu document nào bị từ chối. Ngược lại, payload trace có thể chứa URL, header, dữ liệu nghiệp vụ hoặc thông tin cá nhân; DLQ cần mã hóa, kiểm soát quyền truy cập, retention và audit tương đương hoặc nghiêm ngặt hơn storage chính.

## 7. Phân biệt lỗi toàn batch và lỗi từng item

Bulk API thường xử lý nhiều document trong một request. Phản hồi có thể chứa kết quả riêng cho từng item. Vì vậy, cần phân biệt:

- **Request-level failure:** kết nối thất bại, timeout, proxy từ chối hoặc toàn bộ bulk request không được xử lý.
- **Item-level failure:** bulk request được nhận nhưng một hoặc nhiều document bị từ chối.
- **Partial success:** một số document thành công, số khác thất bại.

Nếu exporter retry toàn bộ bulk sau partial success, các document đã ghi thành công có thể được gửi lại. Tùy cách Jaeger storage plugin tạo document ID và thao tác index, replay có thể ghi đè cùng document hoặc tạo bản sao. Cần kiểm tra tính idempotent của thao tác lưu và không tự giả định retry toàn batch luôn an toàn.

Với lỗi từng item, lý tưởng là phân loại và xử lý riêng các item thất bại. Tuy nhiên, khả năng này phụ thuộc storage client và exporter. Nếu component chỉ trả lỗi tổng hợp cho cả batch, cần hiểu rõ semantics trước khi xây dựng DLQ hoặc replay; nếu không, có thể đưa cả item thành công vào DLQ hoặc bỏ sót item lỗi.

Không đánh dấu batch thành công chỉ vì HTTP status là 2xx. Hãy kiểm tra cờ `errors` và từng phần tử `items` trong phản hồi bulk theo API backend. Log cần ghi index, operation, status và error reason ở mức đủ để điều tra nhưng không làm lộ toàn bộ payload nhạy cảm.

## 8. Chống vòng lặp retry và backlog tăng vô hạn

Một span bị từ chối lặp lại có thể tạo thành vòng lặp khi cùng dữ liệu được retry mà không thay đổi. Các dấu hiệu gồm retry count tăng, queue age kéo dài, log cùng một error lặp lại và bulk rejection liên tục.

Để kiểm soát:

1. Chỉ retry lỗi tạm thời.
2. Dùng exponential backoff và jitter.
3. Đặt thời gian hoặc số lần retry tối đa.
4. Giới hạn queue và xác định hành vi khi queue đầy.
5. Tách dữ liệu lỗi vĩnh viễn khỏi luồng retry chính.
6. Rate-limit log lỗi lặp lại.
7. Cảnh báo khi tuổi item cũ nhất hoặc tỷ lệ lỗi vượt ngưỡng.
8. Có runbook xử lý DLQ và replay.

Không để DLQ consumer tự động gửi lại mọi item ngay khi nhận được mà không kiểm tra nguyên nhân. Nếu mapping vẫn sai, DLQ sẽ biến thành một vòng lặp thứ hai. Nên giữ item, phân loại theo error type, sửa schema hoặc backend, replay một nhóm nhỏ và quan sát kết quả trước khi chạy toàn bộ.

Khi backend quá tải, giảm concurrency và tốc độ bulk có thể giúp phục hồi. Tăng queue size chỉ kéo dài thời gian trước khi đầy; nó không làm backend xử lý nhanh hơn. Nếu ingestion rate liên tục cao hơn storage throughput, cần tăng năng lực backend, giảm dữ liệu có chủ đích hoặc điều chỉnh sampling thay vì chỉ tăng buffer.

## 9. Ví dụ cấu hình retry và queue ở Collector upstream

Một Collector gateway ở phía trước Jaeger có thể dùng exporter OTLP để gửi trace tới Jaeger v2. Một số exporter dùng chung cơ chế exporter helper của OpenTelemetry Collector, hỗ trợ retry và sending queue. Ví dụ minh họa:

```yaml
exporters:
  otlp/jaeger:
    endpoint: jaeger-v2.observability.svc.cluster.local:4317
    retry_on_failure:
      enabled: true
      initial_interval: 1s
      max_interval: 30s
      max_elapsed_time: 5m
    sending_queue:
      enabled: true
      queue_size: 10000
```

Ví dụ này minh họa chính sách ở Collector upstream dùng OTLP exporter. Cấu hình queue, retry và persistent storage phụ thuộc phiên bản Collector và exporter; không có nghĩa các trường này có thể đặt nguyên trạng vào Jaeger v2 storage exporter. Nếu cần queue bền vững qua restart, phải cấu hình storage extension được hỗ trợ và volume persistent, rồi kiểm tra cách exporter sử dụng extension đó.

Ở phía Jaeger v2, storage exporter có thể có cơ chế retry hoặc queue riêng tùy component. Hãy kiểm tra cấu hình và tài liệu đúng phiên bản đang triển khai. Không nhân đôi retry ở mọi tầng mà không có ngân sách retry tổng thể. Nếu upstream retry trong 5 phút và storage exporter cũng retry trong 5 phút, thời gian lưu dữ liệu và lượng queue có thể lớn hơn dự kiến.

DLQ không được thể hiện trong ví dụ trên vì OTLP exporter thông thường không tự tạo DLQ chỉ bằng cách bật retry queue. Để có DLQ, cần một tuyến lỗi được hỗ trợ hoặc một tầng trung gian có khả năng nhận dữ liệu thất bại và lưu riêng.

## 10. Quy trình điều tra span bị từ chối lặp lại

Khi thấy log lặp lại hoặc trace thiếu, thực hiện theo thứ tự:

1. **Xác định nguồn lỗi:** receiver, processor, storage exporter, proxy hay OpenSearch/Elasticsearch.
2. **Thu thập error cụ thể:** status code, error type, reason, index, operation và thời điểm.
3. **Xác định phạm vi:** toàn bộ bulk hay một số item; một service hay nhiều service.
4. **Phân loại tạm thời/vĩnh viễn:** timeout/429/5xx khác với mapping/permission/TLS.
5. **Kiểm tra retry:** số lần, backoff, deadline, queue size và tuổi dữ liệu.
6. **Kiểm tra backend:** cluster health, disk watermark, indexing pressure, bulk rejection, mapping và quyền.
7. **Quyết định fail/drop/DLQ:** theo yêu cầu bảo toàn dữ liệu và khả năng phục hồi.
8. **Thử trên mẫu nhỏ:** sửa lỗi rồi replay một nhóm item, xác nhận không tạo duplicate ngoài ý muốn.
9. **Theo dõi backlog:** xác nhận queue giảm và ingestion trở lại bình thường.
10. **Đối chiếu Jaeger Query:** tìm trace ID thử nghiệm để xác minh span đã được lưu và hiển thị.

Nếu lỗi là 429, xem indexing pressure và tốc độ bulk; không chỉ tăng retry. Nếu lỗi mapping, tìm field có kiểu không nhất quán và sửa nguồn hoặc transform. Nếu 401/403, kiểm tra credential và role. Nếu bulk response có partial failure, xác định item nào thất bại và exporter xử lý phần còn lại ra sao.

## 11. Theo dõi retry, drop và dead-letter

Một hệ thống có chính sách fail/drop/DLQ cần metric và alert đủ để nhận biết dữ liệu đang đi đâu. Tên metric cụ thể phụ thuộc phiên bản Collector, exporter và storage plugin, nhưng các nhóm tín hiệu nên có gồm:

| Nhóm | Tín hiệu cần theo dõi | Ý nghĩa |
|---|---|---|
| Ingestion | Số span nhận và số span export | Xác định chênh lệch giữa đầu vào và đầu ra |
| Retry | Retry count, lỗi theo status, thời gian retry | Phát hiện backend chập chờn hoặc lỗi lặp |
| Queue | Queue size, queue utilization, oldest item age | Phát hiện backlog và nguy cơ đầy queue |
| Drop | Số span/item bị drop theo reason | Đo mức mất dữ liệu có chủ đích |
| DLQ | Số item mới, tổng backlog, tuổi item cũ nhất | Đảm bảo dữ liệu lỗi không bị quên |
| Backend | Bulk rejection, indexing latency, disk/heap pressure | Xác định nguyên nhân từ storage |
| Query | Trace ID thử nghiệm có tìm thấy không | Xác minh dữ liệu cuối cùng có thể truy vấn |

Đặt alert theo xu hướng và ngưỡng vận hành, không chỉ theo một log đơn lẻ. Ví dụ, cảnh báo khi queue tăng liên tục, oldest item age vượt mục tiêu hoặc DLQ nhận item mới trong thời gian dài. Một đợt 429 ngắn có thể tự phục hồi; 429 kéo dài cùng queue tăng là dấu hiệu cần giảm tải hoặc mở rộng backend.

Đối chiếu số span nhận, số span export và số item được lưu không phải lúc nào cũng là phép so sánh một-một vì sampling, processor filter, batching và retry có thể thay đổi số lượng. Cần hiểu metric ở mỗi tầng đo cái gì trước khi lập dashboard hoặc alert.

## 12. Replay DLQ an toàn

Replay giúp đưa dữ liệu đã lưu trong DLQ trở lại pipeline sau khi sửa nguyên nhân. Cần thực hiện có kiểm soát:

- Xác nhận nguyên nhân từ chối đã được sửa và backend ổn định.
- Kiểm tra schema, mapping và quyền với một payload mẫu.
- Giữ nguyên trace ID, span ID, timestamp, Resource và attributes gốc.
- Xác định thao tác ghi có idempotent hay có thể tạo duplicate.
- Replay theo batch nhỏ với tốc độ giới hạn.
- Theo dõi bulk response từng item và xác nhận dữ liệu xuất hiện trong Jaeger.
- Chỉ xóa bản DLQ sau khi xác nhận replay thành công theo chính sách.
- Giữ audit về số item, thời điểm, người/tiến trình replay và kết quả.

Nếu dữ liệu đã được ghi một phần trước khi bị từ chối, replay có thể gửi lại cả span đã thành công. Hãy xác minh cách storage plugin tạo document ID và hành vi ghi trùng trước khi replay toàn batch. Nếu không có cách bảo đảm idempotence, cần đối chiếu trace ID/span ID và xử lý duplicate theo khả năng backend.

DLQ cũng cần retention. Payload lỗi không nên tồn tại vô thời hạn vì tiêu tốn dung lượng và có thể chứa thông tin nhạy cảm. Đặt thời hạn, cảnh báo backlog cũ và quy trình xử lý item hết hạn. Nếu hết retention mà chưa khắc phục, phải có quyết định rõ ràng về drop hoặc chuyển archive theo chính sách dữ liệu.

## 13. Ma trận chọn fail, drop hoặc dead-letter

| Tình huống | Hành động ưu tiên | Lý do |
|---|---|---|
| Backend tạm thời timeout hoặc 503 | Retry có giới hạn; fail khi hết ngân sách | Có khả năng phục hồi, cần giữ dữ liệu nếu upstream hỗ trợ |
| Backend trả 429 kéo dài | Backoff, giảm tải; fail hoặc queue bền vững | Retry nhanh làm quá tải nặng hơn |
| Document lỗi mapping không thể tự sửa | Dead-letter | Giữ payload để sửa schema và replay |
| Credential 401/403 | Fail và cảnh báo | Sửa quyền; retry không giải quyết nguyên nhân |
| Payload quá lớn | Chia batch; nếu vẫn lỗi, dead-letter hoặc drop theo policy | Có thể sửa bằng giới hạn kích thước hoặc xử lý payload |
| Dữ liệu vi phạm chính sách bảo mật | Drop hoặc redact trước khi export | Không lưu payload nhạy cảm trong DLQ không kiểm soát |
| Queue đầy và backend chưa phục hồi | Backpressure/fail theo hợp đồng; drop chỉ khi policy cho phép | Bảo vệ hệ thống và tránh mất dữ liệu âm thầm |
| Item lỗi lặp lại dù backend đã khỏe | Dead-letter sau khi hết retry | Tránh một item chặn cả luồng ghi |

Quyết định cuối cùng cần được ghi thành chính sách vận hành. Ví dụ, trace phục vụ điều tra sự cố có thể cần persistent queue và DLQ; telemetry thử nghiệm có thể chấp nhận drop có metric; lỗi xác thực phải fail và alert ngay. Không để hành vi drop ngầm trở thành mặc định chỉ vì exporter không còn retry.

## 14. Checklist vận hành production

- Phân biệt lỗi request-level và item-level trong bulk response.
- Phân loại lỗi tạm thời với lỗi dữ liệu/cấu hình vĩnh viễn.
- Retry có exponential backoff, jitter và giới hạn thời gian.
- Không retry vô hạn lỗi mapping, quyền hoặc TLS.
- Giới hạn queue, theo dõi queue age và xác định hành vi khi đầy.
- Dùng persistent queue nếu cần chịu restart và component hỗ trợ.
- Chỉ drop theo chính sách rõ ràng, có metric và reason.
- Thiết kế DLQ có payload, metadata, error reason, bảo mật và retention.
- Xác minh storage exporter thực tế có hỗ trợ DLQ hay cần tầng trung gian.
- Kiểm tra partial bulk failure và tính idempotent khi replay.
- Giới hạn tốc độ replay và thử với batch nhỏ.
- Theo dõi ingestion, retry, drop, DLQ, backend rejection và Query.
- Có runbook xử lý 429, 5xx, mapping conflict, 401/403, 413 và TLS.
- Xác minh trace ID thử nghiệm xuất hiện đầy đủ trong Jaeger sau phục hồi.

Span bị từ chối lặp lại cần được xử lý theo nguyên nhân và giá trị của dữ liệu. Retry có backoff phù hợp với lỗi tạm thời; fail giúp giữ lỗi hiển thị và chuyển trách nhiệm phục hồi cho tầng gửi; drop chỉ nên dùng khi có chính sách và số liệu rõ ràng; dead-letter bảo toàn payload để điều tra và replay khi lỗi vĩnh viễn đã được sửa. Với Jaeger v2 và OpenSearch/Elasticsearch, hiểu phản hồi bulk ở cấp request lẫn item, kiểm soát queue và xác minh kết quả bằng trace ID giúp tránh vòng lặp retry, hạn chế mất span và duy trì khả năng truy vấn trace.

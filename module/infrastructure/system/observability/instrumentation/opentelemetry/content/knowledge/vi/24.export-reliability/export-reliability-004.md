# Thử lại có giãn cách, thời gian tối đa và điều kiện bỏ dữ liệu

Đường export telemetry có thể gặp lỗi mạng, backend quá tải, Collector khởi động lại hoặc credentials hết hạn. OpenTelemetry cần cơ chế retry để vượt qua lỗi tạm thời, nhưng retry vô hạn cũng có thể giữ dữ liệu trong queue quá lâu, làm cạn bộ nhớ và ảnh hưởng đến ứng dụng. Vì vậy, một pipeline đáng tin cậy phải xác định rõ lỗi nào có thể thử lại, khoảng chờ giữa các lần thử, tổng thời gian retry, timeout của từng request và thời điểm dữ liệu bị loại bỏ.

Trong module OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY, traces, metrics và logs được tạo từ ứng dụng Java/Spring Boot, chuyển qua SDK hoặc Java Agent, rồi thường được gửi đến OpenTelemetry Collector bằng OTLP. Cần quản lý độ tin cậy ở cả hai tầng: hàng đợi trong SDK và hàng đợi export của Collector. Hai tầng này có lifecycle, giới hạn và cách mất dữ liệu khác nhau.

## 1. Vì sao exporter cần retry?

Exporter gửi telemetry qua mạng nên chịu các lỗi nằm ngoài quyền kiểm soát của ứng dụng:

- Collector tạm thời không reachable hoặc đang restart.
- Backend trả lỗi quá tải hoặc rate limit.
- Kết nối TCP/gRPC bị reset.
- DNS hoặc service discovery tạm thời chưa cập nhật.
- Network bị gián đoạn trong một khoảng ngắn.
- Backend cần thêm thời gian để xử lý batch.
- Một gateway hoặc proxy tạm thời không thể chuyển tiếp request.

Nếu exporter bỏ ngay batch đầu tiên khi gặp lỗi mạng ngắn, telemetry có thể mất dù backend chỉ gián đoạn vài giây. Retry cho phép gửi lại batch sau một khoảng chờ.

Tuy nhiên, không phải lỗi nào cũng có thể khắc phục bằng cách thử lại. Cấu hình sai endpoint, payload không hợp lệ hoặc quyền truy cập bị từ chối thường cần sửa cấu hình hoặc dữ liệu. Retry liên tục các lỗi này chỉ tiêu thụ tài nguyên và trì hoãn việc phát hiện nguyên nhân.

## 2. Phân biệt lỗi tạm thời và lỗi lâu dài

Chính sách retry cần phân loại lỗi theo khả năng phục hồi:

| Nhóm lỗi | Ví dụ | Hành vi phù hợp |
|---|---|---|
| Lỗi mạng tạm thời | Connection reset, endpoint tạm thời không reachable | Retry theo backoff |
| Backend quá tải | Resource exhausted, rate limit, service unavailable | Retry nếu protocol/component xác định là có thể phục hồi; tôn trọng thời gian chờ phía server nếu có |
| Timeout | Không nhận response trong thời hạn request | Retry có giới hạn nếu request có thể gửi lại an toàn |
| Lỗi xác thực/quyền | Token không hợp lệ, permission denied | Thường không retry liên tục; sửa credentials hoặc policy |
| Lỗi cấu hình | Sai endpoint, TLS trust, protocol hoặc port | Không retry vô hạn; sửa cấu hình |
| Payload không hợp lệ | Sai schema, encoding hoặc giá trị không hỗ trợ | Loại hoặc cách ly record/batch theo policy và điều tra |
| Partial success | Server nhận một phần, từ chối một phần | Xử lý phần bị từ chối theo response; không tự gửi lại toàn batch một cách mù quáng |

Mã lỗi cụ thể được coi là retryable phụ thuộc protocol, exporter và phiên bản triển khai. Với OTLP, exporter nên tuân theo quy tắc retry của protocol và thông tin retry do server cung cấp. Không tự coi mọi lỗi HTTP hoặc gRPC là lỗi tạm thời.

## 3. Exponential backoff

Nếu retry ngay liên tục, một backend đang quá tải sẽ nhận thêm nhiều request và càng khó phục hồi. Exponential backoff tăng thời gian chờ sau mỗi lần thử thất bại.

Công thức cơ bản:

\[
d_n = \min(d_{max}, d_0 \times 2^n)
\]

Trong đó:

- \(d_0\) là khoảng chờ ban đầu.
- \(n\) là số lần retry đã thực hiện.
- \(d_{max}\) là khoảng chờ tối đa.
- \(d_n\) là thời gian chờ trước lần retry tiếp theo.

Ví dụ với khoảng chờ ban đầu 1 giây và giới hạn 30 giây:

| Lần retry | Khoảng chờ xấp xỉ |
|---:|---:|
| 1 | 1 giây |
| 2 | 2 giây |
| 3 | 4 giây |
| 4 | 8 giây |
| 5 | 16 giây |
| 6 trở đi | Tối đa 30 giây |

Đây là ví dụ minh họa, không phải default của mọi OpenTelemetry exporter. Cấu hình thực tế phụ thuộc SDK, Collector exporter và phiên bản component.

## 4. Jitter giúp tránh retry đồng loạt

Nếu nhiều Collector hoặc service cùng mất kết nối rồi cùng retry theo lịch giống nhau, chúng có thể đồng loạt gửi lại request khi backend vừa phục hồi. Hiện tượng này tạo thành retry storm.

Jitter thêm yếu tố ngẫu nhiên vào khoảng chờ. Một cách thường dùng là chọn thời gian chờ ngẫu nhiên trong khoảng từ 0 đến backoff hiện tại:

\[
d'_n \sim U(0, d_n)
\]

Một số implementation dùng công thức jitter khác. Mục tiêu chung là phân tán các lần retry theo thời gian.

Jitter đặc biệt hữu ích khi:

- Nhiều replica cùng export đến một backend.
- Một gateway hoặc DNS endpoint vừa phục hồi.
- Backend áp dụng rate limit theo thời gian.
- Một đợt rollout làm nhiều Collector restart gần nhau.

Không nên tự viết retry loop riêng quanh OTLP exporter nếu SDK hoặc Collector đã có cơ chế retry. Hai lớp retry chồng nhau có thể nhân số lần thử và làm tổng thời gian vượt xa dự kiến.

## 5. Retry budget và thời gian tối đa

Retry budget xác định một batch được giữ để thử lại trong bao lâu. Khi hết budget, hệ thống cần quyết định bỏ dữ liệu, chuyển sang vùng cách ly hoặc báo lỗi theo policy.

Các tham số cần phân biệt:

- Initial interval: khoảng chờ trước lần retry đầu.
- Maximum interval: giới hạn thời gian giữa hai lần thử.
- Maximum elapsed time: tổng thời gian retry cho một batch.
- Request timeout: thời gian tối đa chờ response cho một lần export.
- Queue residence time: tổng thời gian batch nằm trong queue.
- Shutdown deadline: thời gian process được phép flush dữ liệu khi dừng.

Maximum interval không phải maximum elapsed time. Một exporter có thể chờ tối đa 30 giây giữa các lần thử nhưng vẫn retry tổng cộng 5 phút, 1 giờ hoặc lâu hơn tùy budget.

Ví dụ một policy minh họa:

~~~yaml
retry_on_failure:
  enabled: true
  initial_interval: 5s
  max_interval: 30s
  max_elapsed_time: 300s
~~~

Trong ví dụ, exporter bắt đầu chờ 5 giây, tăng dần đến tối đa 30 giây và dừng retry khi tổng thời gian vượt 300 giây. Hãy xác minh tên và semantics của từng trường theo phiên bản Collector đang chạy.

Không đặt retry budget quá dài chỉ để giảm số liệu dropped. Queue có thể tích tụ, tiêu thụ bộ nhớ/đĩa và làm dữ liệu cũ đến backend sau khi không còn giá trị vận hành.

## 6. Timeout của một lần export

Request timeout giới hạn thời gian một lần gửi được phép chờ. Nếu backend không trả response trong thời hạn, exporter có thể xem request là thất bại và áp dụng retry nếu lỗi thuộc nhóm retryable.

Cần phân biệt timeout ở các tầng:

| Timeout | Phạm vi |
|---|---|
| SDK exporter timeout | Một lần gửi từ SDK đến Collector/backend |
| Collector exporter timeout | Một lần gửi từ Collector đến backend |
| Network/proxy timeout | Giới hạn do load balancer, service mesh hoặc proxy áp dụng |
| Queue retry budget | Tổng thời gian giữ batch để thử lại |
| Application request timeout | Thời gian xử lý request nghiệp vụ; không nên bị kéo dài chỉ vì telemetry |
| Shutdown grace period | Thời gian process có để flush và dừng |

Timeout của một request không đồng nghĩa batch bị bỏ ngay. Exporter có thể thử lại nếu còn retry budget. Ngược lại, retry budget dài không có nghĩa mỗi request được phép chờ vô hạn.

Đặt timeout phù hợp với latency của backend và network. Timeout quá ngắn gây retry giả khi backend chỉ phản hồi chậm; timeout quá dài làm worker bị chiếm dụng và queue tăng nhanh.

## 7. SDK queue và Collector sending queue là hai tầng khác nhau

Ứng dụng Java thường dùng BatchSpanProcessor để gom span trước khi gọi exporter. Metrics và logs có cơ chế reader/processor tương ứng. Collector exporter có thể có sending queue riêng trước khi gửi đến backend.

~~~mermaid
flowchart LR
    A["Application spans"] --> B["SDK batch queue"]
    B --> C["OTLP exporter"]
    C --> D["Collector receiver"]
    D --> E["Collector processors"]
    E --> F["Exporter sending queue"]
    F --> G["Backend"]
~~~

| Tầng | Queue giữ gì? | Khi đầy hoặc process lỗi |
|---|---|---|
| SDK batch queue | Span/log/metric data chờ exporter trong process ứng dụng | Có thể drop khi queue đầy; queue trong memory mất khi process chết |
| Collector sending queue | Batch chờ Collector exporter gửi đến backend | Có thể drop khi queue đầy; có thể dùng persistent storage nếu cấu hình |
| Backend ingest queue | Dữ liệu đã đến backend nhưng đang chờ xử lý/lưu | Do backend quản lý |

Retry ở Collector không thể phục hồi dữ liệu đã bị drop trước đó trong SDK queue. Tương tự, SDK export thành công đến Collector không bảo đảm backend cuối cùng đã lưu dữ liệu.

Cần giám sát từng tầng để biết dữ liệu mất ở đâu.

## 8. Giới hạn queue trong SDK Java

BatchSpanProcessor thường có queue giới hạn, batch size và lịch export. Khi producer tạo span nhanh hơn tốc độ exporter gửi, queue sẽ tăng. Khi queue đạt giới hạn, span mới có thể bị drop theo hành vi của SDK.

Các cấu hình Java SDK thường được quản lý qua builder hoặc thuộc tính cấu hình của SDK/Java Agent. Ví dụ các nhóm tham số cần kiểm tra:

- Maximum queue size.
- Maximum export batch size.
- Schedule delay.
- Export timeout.
- Exporter endpoint và protocol.

Tên property và default có thể thay đổi theo phiên bản SDK/agent. Đọc tài liệu của đúng bản đang chạy trước khi đặt giá trị.

Queue lớn giúp hấp thụ burst ngắn nhưng không sửa được tình trạng backend chậm kéo dài. Nó còn làm tăng memory footprint của ứng dụng. Không tăng queue đến mức có thể gây GC pressure hoặc OOM trong JVM.

## 9. Collector sending queue và retry_on_failure

Collector exporter helper hỗ trợ cấu hình queue và retry cho nhiều exporter. Ví dụ:

~~~yaml
exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    timeout: 10s
    sending_queue:
      enabled: true
      num_consumers: 10
      queue_size: 5000
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

Ví dụ trên minh họa queue trong memory và retry budget. Queue size thường tính theo request/batch theo mặc định; một số phiên bản cho phép chọn cách tính theo requests, items hoặc bytes. Cần kiểm tra cấu hình sizer và ý nghĩa queue_size của phiên bản đang triển khai.

num_consumers điều chỉnh số worker lấy batch từ queue để export. Tăng worker có thể tăng throughput nhưng cũng làm tăng kết nối đồng thời và tải backend. Không tăng chỉ để queue giảm nhanh nếu backend đang rate limit.

## 10. Persistent queue giúp chịu restart

Queue trong memory mất khi Collector process bị dừng đột ngột hoặc Pod bị xóa. Collector có thể dùng storage extension như file-backed storage để giữ queue trên volume bền vững.

Ví dụ minh họa:

~~~yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/queue

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage
      queue_size: 5000
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 300s

service:
  extensions: [file_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/backend]
~~~

Để persistent queue thực sự tồn tại qua Pod restart, thư mục storage phải nằm trên volume phù hợp, chẳng hạn PersistentVolumeClaim. Nếu thư mục chỉ nằm trên filesystem ephemeral của container, dữ liệu vẫn mất khi Pod bị thay thế.

Persistent queue tăng độ bền nhưng không bảo đảm exactly-once. Nếu Collector restart sau khi backend đã nhận batch nhưng trước khi queue ghi nhận acknowledgement, batch có thể được gửi lại. Backend có thể thấy dữ liệu trùng.

Cần kiểm thử dung lượng volume, quyền filesystem, tốc độ I/O, hành vi khi đĩa đầy và quá trình nâng cấp Collector. Không dùng chung một thư mục queue giữa nhiều replica nếu component/storage không hỗ trợ chia sẻ theo cách đó.

## 11. Partial success không giống lỗi toàn batch

Một số OTLP response có thể báo partial success: server đã nhận một phần dữ liệu và từ chối phần còn lại. Đây không giống trường hợp toàn bộ request thất bại.

Nếu exporter gửi lại toàn bộ batch sau partial success, những record đã được chấp nhận có thể xuất hiện trùng. Cần tuân theo semantics của OTLP và exporter implementation: xử lý thông tin số record bị từ chối, ghi diagnostic và không retry toàn batch một cách mù quáng.

Partial success cũng là dấu hiệu cần điều tra. Backend có thể từ chối record do giới hạn, schema, dữ liệu không hợp lệ hoặc policy. Retry cùng payload mà không thay đổi nguyên nhân thường không giúp ích.

## 12. Retry có thể tạo duplicate delivery

Retry là cơ chế tăng khả năng giao dữ liệu, nhưng không tự tạo bảo đảm exactly-once. Có thể xảy ra tình huống:

1. Collector gửi batch đến backend.
2. Backend lưu batch thành công.
3. Response bị mất trên mạng.
4. Collector không biết backend đã lưu.
5. Hết timeout, Collector gửi lại batch.
6. Backend nhận cùng dữ liệu lần thứ hai.

Đây là lý do delivery semantics thường gần với at-least-once khi retry batch đã gửi nhưng không rõ acknowledgement. Thực tế còn phụ thuộc queue, exporter, backend và cách xử lý lỗi.

Để giảm tác động duplicate:

- Tránh nhiều đường ingest cùng gửi một signal đến cùng backend.
- Theo dõi retry và timeout để nhận diện thời điểm có thể lặp.
- Dùng Trace ID và Span ID để hỗ trợ nhận diện span trùng nếu backend có cơ chế phù hợp.
- Không tự tạo ID mới cho cùng một span mỗi lần retry.
- Kiểm tra khả năng deduplication của backend; không giả định mọi backend đều hỗ trợ.
- Giữ pipeline idempotent ở những nơi có thể.

Không nên xóa dữ liệu chỉ vì hai record có cùng timestamp hoặc span name; nhiều operation hợp lệ có thể trùng các giá trị này.

## 13. Khi nào cần bỏ dữ liệu?

Retry không thể tiếp tục mãi. Một batch có thể bị loại khi:

- Retry budget hoặc maximum elapsed time đã hết.
- Queue đầy và policy không cho phép chặn producer.
- Memory limiter từ chối dữ liệu để bảo vệ Collector.
- Payload không hợp lệ hoặc server từ chối record vĩnh viễn.
- Disk persistent queue hết dung lượng hoặc không ghi được.
- Process bị OOMKilled hoặc node mất trước khi dữ liệu được lưu bền vững.
- Shutdown hết grace period trước khi flush hoàn tất.
- Sampling hoặc filter chủ động loại telemetry theo policy.
- Backend tiếp tục rate limit quá thời gian retry được phép.

Drop cần được quan sát. Nếu pipeline bỏ dữ liệu mà không có metric/log cảnh báo, đội vận hành có thể tin rằng backend đang nhận đầy đủ trong khi thực tế telemetry đã mất.

Cần phân biệt drop có chủ đích, như sampling hoặc filter, với drop do lỗi hạ tầng. Hai trường hợp cần dashboard và cảnh báo khác nhau.

## 14. Backpressure và lựa chọn block hoặc drop

Khi exporter chậm, queue sẽ tăng. Hệ thống cần quyết định producer phải chờ, dữ liệu phải bị drop hay queue phải ghi ra storage.

| Chiến lược | Ưu điểm | Rủi ro |
|---|---|---|
| Bounded queue + drop | Giữ đường nghiệp vụ không bị chặn vô hạn | Mất telemetry khi queue đầy |
| Block producer | Giảm tốc độ đưa dữ liệu vào queue | Có thể kéo latency telemetry vào request hoặc làm nghẽn ứng dụng |
| Persistent queue | Chịu được restart và outage trong giới hạn storage | Tốn I/O, cần quản lý volume và dung lượng |
| Sampling/filter | Giảm tải có chủ đích | Mất chi tiết quan sát theo policy |

Với ứng dụng nghiệp vụ, không nên để export telemetry chặn vô hạn request thread. Queue cần có giới hạn và policy rõ ràng. Nếu chọn block, phải hiểu component nào bị block, thời gian tối đa và ảnh hưởng đến request latency.

## 15. Batch size ảnh hưởng đến retry và memory

Batch lớn giảm số lần gọi export nhưng làm mỗi request tốn memory và khi lỗi có thể phải retry lượng dữ liệu lớn hơn. Batch nhỏ giảm kích thước request nhưng tăng số request và overhead.

Các yếu tố cân nhắc:

- Kích thước payload trung bình và tối đa.
- Backend request size limit.
- Network MTU và proxy limits.
- Tốc độ ingest và latency backend.
- Queue capacity.
- Mức memory được cấp cho SDK/Collector.
- Tỷ lệ retry và số record trong batch.

Batch processor trong Collector có thể dùng timeout và kích thước batch để cân bằng throughput với latency. Đặt send_batch_size và send_batch_max_size theo đúng semantics của component; một trường có thể là ngưỡng kích hoạt, trường còn lại là giới hạn cứng. Xác minh tài liệu phiên bản đang dùng.

## 16. Shutdown và flush telemetry

Khi JVM hoặc Collector dừng, dữ liệu có thể còn nằm trong batch processor hoặc queue. Cần dành thời gian cho flush và shutdown theo lifecycle.

Trong ứng dụng Java tự quản lý SDK:

- Gọi forceFlush khi cần bảo đảm dữ liệu đang chờ được export trước một điểm dừng.
- Đóng provider/exporter đúng lifecycle khi ứng dụng shutdown.
- Không gọi shutdown đồng thời từ nhiều hook.
- Giới hạn thời gian chờ để không treo shutdown vô hạn.
- Kiểm tra framework hoặc Java Agent đã sở hữu lifecycle hay chưa để tránh đóng provider ngoài quyền sở hữu.

Trong Kubernetes:

- Đặt terminationGracePeriodSeconds phù hợp.
- Kiểm tra preStop hook có làm giảm traffic hoặc flush theo kiến trúc không.
- Đảm bảo Collector nhận SIGTERM và có thời gian shutdown.
- Persistent queue cần được mount trên storage bền vững.
- Không giả định force flush đồng nghĩa backend đã lưu bền vững tất cả dữ liệu.

Nếu process bị kill -9, node mất hoặc volume hỏng, không có shutdown hook nào có thể bảo đảm flush. Đây là giới hạn cần phản ánh trong thiết kế reliability.

## 17. Collector outage và buffer ở từng tầng

Một topology có thể có queue tại SDK, agent Collector và gateway Collector. Mỗi tầng hấp thụ outage ở phạm vi riêng:

~~~mermaid
flowchart LR
    A["Application"] --> Q1["SDK batch queue"]
    Q1 --> C1["Node / sidecar Collector"]
    C1 --> Q2["Agent sending queue"]
    Q2 --> C2["Gateway Collector"]
    C2 --> Q3["Gateway sending queue"]
    Q3 --> B["Backend"]
~~~

Ví dụ:

- Backend outage: gateway queue giữ dữ liệu trong retry budget.
- Gateway outage: agent queue có thể giữ batch chờ gateway phục hồi.
- Agent outage: SDK queue trong ứng dụng có thể hấp thụ một phần gián đoạn ngắn.
- Ứng dụng restart: SDK in-memory queue có thể mất; Collector queue đã nhận được dữ liệu vẫn có thể tồn tại.

Không cộng tất cả queue thành một con số đơn giản. Mỗi tầng có tốc độ nhận, dung lượng, retry budget và failure mode riêng. Queue downstream đầy có thể truyền áp lực ngược lên upstream.

## 18. Ước lượng dung lượng queue

Một ước lượng sơ bộ cho queue theo bytes:

\[
Q_{bytes} \approx R_{bytes/sec} \times T_{outage}
\]

Trong đó:

- \(R_{bytes/sec}\) là tốc độ telemetry đầu vào sau batch/compression nếu biết.
- \(T_{outage}\) là khoảng thời gian muốn hấp thụ outage.
- \(Q_{bytes}\) là dung lượng queue cần thiết trước khi tính overhead và safety margin.

Ví dụ nếu một Collector nhận trung bình 2 MB/s và cần chịu outage 10 phút:

\[
2 \times 600 = 1200\ MB
\]

Đây chỉ là ước lượng payload. Cần cộng overhead của queue, metadata, serialization, storage format, burst traffic và safety margin. Nếu queue_size tính theo request thay vì bytes, phải ước lượng số batch và kích thước batch tương ứng.

Không đặt queue theo một con số tùy ý. Đo throughput thực tế và kiểm tra queue utilization trong thử nghiệm outage.

## 19. Theo dõi retry, queue và dropped telemetry

Cần giám sát từng tầng export để biết pipeline có đang phục hồi hay đang âm thầm bỏ dữ liệu.

Các nhóm chỉ số cần theo dõi:

| Nhóm | Nội dung |
|---|---|
| Queue occupancy | Số phần tử/bytes đang chờ và tỷ lệ sử dụng queue |
| Enqueue failure | Số lần không thể đưa batch vào queue |
| Export attempts | Số lần gửi, retry và batch thành công |
| Export failures | Timeout, connection error, auth failure và backend rejection |
| Dropped telemetry | Số span, metric point hoặc log record bị drop |
| Retry duration | Thời gian batch nằm trong retry |
| Export latency | Thời gian gửi một batch |
| Storage | Dung lượng persistent queue, disk usage và write errors |
| Shutdown | Flush duration, timeout và dữ liệu còn lại khi dừng |

Tên metric cụ thể phụ thuộc phiên bản Collector, exporter và SDK. Kiểm tra self-observability metrics của bản triển khai; không copy tên metric từ phiên bản khác mà chưa xác minh.

Tạo alert cho queue gần đầy, enqueue failures, retry kéo dài, exporter failures và dropped data. Một cảnh báo chỉ dựa trên backend ingest có thể phát hiện sự cố quá muộn.

## 20. Ví dụ policy cho traces, metrics và logs

Không nhất thiết mọi signal dùng cùng retry budget. Traces phục vụ điều tra request có thể cần giữ trong outage ngắn; metrics có thể được tổng hợp theo chu kỳ; logs có payload lớn và retention khác.

| Signal | Điều cần cân nhắc |
|---|---|
| Traces | Giữ trace có lỗi hoặc latency cao theo sampling policy; queue không được làm mất context trong thời gian retry |
| Metrics | Tránh queue kéo dài làm dữ liệu quá cũ; xem xét temporality và khoảng thời gian aggregation |
| Logs | Payload lớn, có thể chứa dữ liệu nhạy cảm; cần giới hạn kích thước, redaction và retention |
| Security/audit telemetry | Có thể có yêu cầu durability cao hơn; cần thiết kế storage và delivery guarantee riêng |

Nếu telemetry audit là yêu cầu tuân thủ hoặc nghiệp vụ, không nên dựa riêng vào một OTLP exporter queue trong memory. Cần xác định yêu cầu lưu bền vững, kiểm tra mất dữ liệu và cơ chế reconciliation riêng.

## 21. Kiểm thử retry và drop policy

Trước production, mô phỏng các lỗi để xác nhận hành vi đúng:

1. Tắt backend trong thời gian ngắn và khôi phục; xác nhận exporter retry.
2. Làm backend phản hồi chậm hơn request timeout; quan sát số lần retry và latency.
3. Trả rate limit hoặc service unavailable; kiểm tra backoff và việc tôn trọng retry hint nếu có.
4. Gửi lỗi xác thực hoặc payload không hợp lệ; xác nhận không retry vô hạn.
5. Làm queue đầy; kiểm tra drop hoặc block theo policy.
6. Khởi động lại Collector khi queue đang có dữ liệu; xác nhận persistent queue phục hồi nếu đã cấu hình.
7. Ngắt mạng sau khi backend nhận request nhưng trước acknowledgement; kiểm tra duplicate delivery.
8. Gửi partial success; xác nhận không gửi lại toàn batch một cách mù quáng.
9. Gửi SIGTERM khi còn queue; đo flush và shutdown duration.
10. Làm đầy disk thử nghiệm; xác nhận cảnh báo và hành vi khi persistent queue không thể ghi.
11. Tạo tải burst để kiểm tra memory limiter và queue sizing.
12. Xác nhận dropped telemetry có metric/log quan sát được.

Kiểm thử trong môi trường cô lập với dữ liệu không nhạy cảm. Không tạo outage hoặc làm đầy disk trên Collector production chỉ để kiểm tra retry.

## 22. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Retry liên tục nhưng không thành công | Endpoint, TLS hoặc auth sai | Kiểm tra cấu hình và lỗi response; phân biệt permanent với transient |
| Queue tăng mãi | Backend chậm hơn tốc độ ingest | Scale backend/exporter, giảm tải có chủ đích hoặc tăng capacity có đo lường |
| Queue đầy và telemetry bị drop | Retry budget dài hoặc outage vượt khả năng queue | Kiểm tra outage duration, queue size và persistent storage |
| CPU tăng sau outage | Nhiều exporter retry cùng lúc | Dùng backoff/jitter và giới hạn worker |
| Dữ liệu đến backend trùng | Response mất sau khi backend đã nhận batch | Kiểm tra retry semantics và deduplication |
| Log báo partial success | Server từ chối một phần record | Điều tra rejected data; không retry nguyên batch mù quáng |
| Dữ liệu mất khi Pod restart | Queue chỉ ở memory hoặc volume ephemeral | Cấu hình persistent storage và kiểm thử phục hồi |
| Shutdown kéo dài | Flush chờ exporter hoặc queue quá lớn | Đặt deadline và điều chỉnh queue/timeout |
| SDK drop span dù Collector khỏe | SDK batch queue đầy hoặc exporter chậm | Kiểm tra BSP queue, batch và export timeout |
| Collector không nhận được batch từ agent | Upstream queue đầy hoặc endpoint gateway lỗi | Theo dõi từng hop trong pipeline |

## 23. Checklist thiết kế export reliability

- [ ] Phân loại retryable và permanent failures.
- [ ] Dùng exponential backoff và jitter phù hợp.
- [ ] Có maximum interval và maximum elapsed time.
- [ ] Request timeout tách biệt retry budget.
- [ ] SDK batch queue và Collector sending queue được cấu hình/giám sát riêng.
- [ ] Queue có giới hạn và policy khi đầy.
- [ ] Persistent queue dùng volume bền vững nếu cần chịu restart.
- [ ] Hiểu partial success và không retry toàn batch một cách mù quáng.
- [ ] Chấp nhận khả năng duplicate delivery khi acknowledgement không rõ.
- [ ] Không để telemetry export block vô hạn request nghiệp vụ.
- [ ] Graceful shutdown có deadline và lifecycle đúng.
- [ ] Có dashboard cho retry, queue, exporter failure và dropped data.
- [ ] Đã thử outage, rate limit, timeout, auth failure, disk full và restart.
- [ ] Đã xác định signal nào được phép drop và signal nào cần durability cao hơn.

## 24. Kết luận

Retry giúp exporter vượt qua lỗi tạm thời, nhưng chỉ hiệu quả khi đi cùng backoff, jitter, request timeout và retry budget. Queue hấp thụ burst và outage ngắn; queue trong SDK thường nằm trong memory, còn Collector có thể dùng persistent storage nếu được cấu hình đúng. Không có queue hoặc retry nào tạo ra exactly-once delivery cho mọi backend.

Hãy phân biệt lỗi tạm thời với lỗi cấu hình/payload, theo dõi từng tầng queue và xác định rõ khi nào phải bỏ dữ liệu. Kiểm thử partial success, duplicate delivery, queue full và shutdown giúp biết pipeline thực sự hành xử thế nào khi gặp sự cố. Với ứng dụng Java/Spring Boot, giữ exporter bất đồng bộ và queue có giới hạn để độ tin cậy telemetry không làm suy giảm đường xử lý nghiệp vụ.

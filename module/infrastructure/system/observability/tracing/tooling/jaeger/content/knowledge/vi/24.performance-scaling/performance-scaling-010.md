# Thiết kế kiểm thử tải có dữ liệu đại diện cùng tỷ lệ lỗi, span đến muộn

Bài học này thuộc module **OBSERVABILITY_TRACING_TOOLING_JAEGER**: tìm hiểu Jaeger v2 như backend truy vết phân tán, tiếp nhận trace qua OpenTelemetry/OTLP, xử lý pipeline, lưu trữ và truy vấn. Kiểm thử tải cho Jaeger cần mô phỏng được cách ứng dụng thực sự tạo trace, gồm request thành công, request lỗi, trace có nhiều nhánh, tải tăng đột biến và span đến sau các span khác. Nếu chỉ gửi một luồng span đồng nhất, kết quả throughput cao chưa đủ chứng minh hệ thống hoạt động đúng khi tải production.

Mục tiêu của bài là xây dựng một phép thử có thể lặp lại, đo được cả hiệu năng lẫn độ đầy đủ dữ liệu, và phát hiện trường hợp trace bị thiếu hoặc bị quyết định sampling sai do span đến muộn.

## 1. Xác định điều cần kiểm thử

Jaeger v2 được xây dựng trên framework OpenTelemetry Collector. Một triển khai có thể chạy vai trò all-in-one hoặc tách collector và query; collector tiếp nhận trace, xử lý pipeline và ghi vào storage, còn query phục vụ API và UI. Khi đánh giá hiệu năng, cần xác định phạm vi phép thử:

- **Ingest:** ứng dụng hoặc load generator gửi OTLP đến Jaeger/Collector.
- **Processing:** receiver, processor, sampling, batch và exporter xử lý span.
- **Storage:** backend ghi và đọc dữ liệu trace.
- **Query:** Jaeger Query API và UI tìm trace, lọc theo service, operation, thời gian hoặc thuộc tính.
- **End-to-end:** thời gian từ lúc ứng dụng phát span đến khi trace đầy đủ có thể truy vấn.

Không nên dùng một con số throughput duy nhất làm kết luận. Hệ thống có thể nhận nhiều span mỗi giây nhưng vẫn mất dữ liệu ở exporter, queue bị đầy, query chậm hoặc trace xuất hiện thiếu span. Phép thử cần đo đồng thời năng lực, độ trễ và tính đúng đắn của dữ liệu.

### 1.1. Phân biệt request, trace và span

Một request nghiệp vụ thường tạo một trace, nhưng một trace có thể chứa nhiều span. Ví dụ một thao tác thanh toán đi qua gateway, order service, inventory service, payment service và database. Một request có thể tạo 6–12 span tùy nhánh xử lý, retry và các lời gọi phụ.

Các đại lượng cần phân biệt:

| Đại lượng | Ý nghĩa | Đơn vị thường dùng |
|---|---|---|
| Request rate | Số request nghiệp vụ được phát hoặc hoàn tất | request/giây (RPS) |
| Trace rate | Số trace ID mới được tạo | trace/giây |
| Span rate | Số span được tạo hoặc gửi | span/giây |
| Error rate ứng dụng | Tỷ lệ request kết thúc với lỗi theo định nghĩa nghiệp vụ | phần trăm |
| Span delivery loss | Tỷ lệ span dự kiến không đến được storage hoặc không truy vấn được sau thời gian chờ | phần trăm |
| Query latency | Thời gian Jaeger trả lời truy vấn | mili giây, p50/p95/p99 |
| Trace completeness | Tỷ lệ span mong đợi có mặt trong trace sau thời gian chờ | phần trăm |

Ví dụ 1.000 request/giây với trung bình 8 span/request tạo khoảng 8.000 span/giây nếu mọi request đều được trace đầy đủ. Nếu chỉ nhìn 1.000 request/giây, ta có thể đánh giá thấp tải ingest gần tám lần.

Khi sampling được bật, cần ghi rõ phép đo dùng số liệu trước hay sau sampling. Không thể lấy tổng số span đã tạo so trực tiếp với số span trong storage rồi kết luận mất dữ liệu nếu một phần trace được chủ động loại bỏ theo policy.

## 2. Xây dựng bộ dữ liệu đại diện

Bộ dữ liệu kiểm thử phải mô tả gần đúng traffic và cấu trúc trace của hệ thống thực. Có thể dùng dữ liệu tổng hợp, dữ liệu đã ẩn danh hoặc replay từ bộ trace đã được phê duyệt. Không đưa token, cookie, thông tin định danh cá nhân hoặc nội dung nghiệp vụ nhạy cảm vào bộ dữ liệu thử.

### 2.1. Mô phỏng topology dịch vụ

Tạo một tập service có vai trò khác nhau, ví dụ:

- **api-gateway:** nhận request và gọi các dịch vụ phía sau.
- **checkout-service:** điều phối luồng đặt hàng.
- **inventory-service:** kiểm tra tồn kho.
- **payment-service:** xử lý thanh toán, có cả trường hợp timeout và lỗi phụ thuộc.
- **database:** biểu diễn các thao tác đọc/ghi hoặc một dịch vụ giả lập database.
- **notification-service:** xử lý bất đồng bộ sau khi request chính hoàn tất.

Giữ đúng quan hệ parent-child giữa span. Với fan-out, một span cha có thể gọi nhiều service con; với async, span con hoặc consumer có thể kết thúc sau khi request ban đầu đã hoàn tất. Cấu trúc này quan trọng vì nó ảnh hưởng đến số span mỗi trace, độ lớn trace và thời điểm span đến Collector.

Mỗi span cần có các trường đại diện:

- Trace ID và Span ID duy nhất; Parent Span ID hợp lệ khi có quan hệ cha-con.
- service.name, operation name và resource attributes.
- Start time, end time, duration và status code.
- Span attributes, events và links ở mức gần với ứng dụng thực.
- Một số trace ít span, một số trace nhiều span, trace có fan-out và trace có thời gian chạy dài.

Không tạo một trace ID cho nhiều request độc lập. Việc tái sử dụng trace ID có thể làm các span từ nhiều request bị gộp thành một trace giả, khiến kết quả về trace completeness và sampling không còn đáng tin cậy.

### 2.2. Mô phỏng phân bố thay vì chỉ dùng giá trị trung bình

Traffic production thường có phân bố lệch: phần lớn trace nhỏ và ngắn, một tỷ lệ nhỏ có nhiều span, payload lớn hoặc thời gian chạy dài. Bộ dữ liệu kiểm thử nên có nhiều nhóm:

| Nhóm trace | Đặc điểm cần mô phỏng | Mục đích |
|---|---|---|
| Bình thường | Ít span, duration ngắn, ít attributes | Đo tải nền |
| Fan-out | Nhiều service con, nhiều span | Đo kích thước trace và tải xử lý |
| Chậm | Một hoặc nhiều span có duration dài | Kiểm tra latency policy và query |
| Lỗi | Status ERROR, exception event, retry | Kiểm tra error rate và giữ trace lỗi |
| Payload lớn | Nhiều attributes/events hoặc giá trị dài | Đo CPU, memory, network và storage |
| Bất đồng bộ | Span đến theo nhiều đợt, thứ tự khác thời gian sự kiện | Kiểm tra late spans |
| Trace dài | Nhiều span trải qua khoảng thời gian dài | Kiểm tra bộ nhớ, decision wait và trace completeness |

Đặc điểm dữ liệu cần gần thực tế ở cả số lượng và phân bố. Một bộ dữ liệu chỉ có một service, một operation, ba span và không có lỗi không đủ để đại diện cho hệ thống nhiều dịch vụ.

### 2.3. Ví dụ profile dữ liệu

Bảng dưới là profile minh họa để bắt đầu thiết kế, không phải chuẩn chung cho mọi hệ thống:

| Thuộc tính | Giá trị thử nghiệm minh họa |
|---|---|
| Service | 6 service |
| Request rate ổn định | 1.000 request/giây |
| Span trung bình mỗi trace | 8 |
| Span rate ước tính | 8.000 span/giây |
| Trace có status ERROR | 2% |
| Trace có fan-out từ 3 service con trở lên | 15% |
| Trace có duration trên 2 giây | 1% |
| Trace có payload/attributes lớn | 5% |
| Span đến muộn hơn span đầu tiên | 0,5% trace |
| Thời gian test ổn định | 30–60 phút |

Khi có số liệu production, thay các giá trị minh họa bằng phân vị thực tế như p50/p95/p99 của span count, trace duration, payload size, error rate và độ trễ gửi span. Lưu lại cách lấy mẫu dữ liệu để lần chạy sau dùng được cùng một profile.

## 3. Định nghĩa error rate và tiêu chí mất dữ liệu

Từ “lỗi” có thể chỉ lỗi nghiệp vụ, lỗi gửi telemetry hoặc lỗi lưu trữ. Ba nhóm này phải được đo riêng để không nhầm một hệ thống có nhiều request lỗi nhưng vẫn thu trace đầy đủ với một hệ thống đang làm rơi span.

### 3.1. Error rate của request nghiệp vụ

Định nghĩa trước request nào được tính là lỗi. Có thể dựa trên kết quả HTTP, status của span gốc hoặc kết quả nghiệp vụ. Công thức cơ bản:

**Application Error Rate = Số request lỗi / Tổng request hoàn tất × 100%**

Nếu load generator phát 100.000 request, trong đó 2.000 request kết thúc với lỗi được định nghĩa trước, error rate là 2%.

Cần phân biệt lỗi được chủ động tiêm vào kịch bản với lỗi phát sinh do hệ thống quá tải. Ví dụ, nếu test cố ý tạo 2% payment failure, kết quả 2% không phải dấu hiệu Jaeger bị lỗi. Ngược lại, nếu request thành công theo kịch bản nhưng OTLP receiver từ chối span, đó là lỗi telemetry delivery.

### 3.2. Tỷ lệ lỗi của telemetry pipeline

Theo dõi số span receiver chấp nhận, từ chối, exporter gửi thành công và exporter gửi thất bại. Các metric hữu ích trong Jaeger v2 gồm:

- **otelcol_receiver_accepted_spans:** tổng span receiver chấp nhận.
- **otelcol_receiver_refused_spans:** span receiver từ chối.
- **otelcol_exporter_sent_spans:** span exporter gửi thành công.
- **otelcol_exporter_send_failed_spans:** số lần gửi span thất bại.
- **otelcol_exporter_enqueue_failed_spans:** span không thể đưa vào sending queue.
- **otelcol_exporter_queue_size** và **otelcol_exporter_queue_capacity:** mức sử dụng queue.

Không nên cộng trực tiếp counter send_failed_spans vào số span mất: exporter có thể retry thành công sau một lần thất bại. Cần kiểm tra số liệu cuối cùng, trạng thái queue, log và số span thực sự truy vấn được trong storage.

Với phép thử không sampling và không filter, có thể tính:

**Span Loss Rate = (Span dự kiến − Span truy vấn được) / Span dự kiến × 100%**

Nếu sampling/filter đang hoạt động, mẫu số phải là số span dự kiến được giữ theo policy. Cần có trace ID và số span kỳ vọng cho từng trace để đối chiếu, thay vì chỉ so tổng counter.

### 3.3. Đo độ đầy đủ của trace

Đối với mỗi trace ID, load generator nên biết trước số span kỳ vọng. Sau khi gửi xong, đợi một khoảng settle window đủ dài cho retry, queue và storage hoàn tất, rồi truy vấn trace.

**Trace Completeness = Số span quan sát được / Số span kỳ vọng × 100%**

Tính thêm tỷ lệ trace hoàn chỉnh, tức số trace có đủ span kỳ vọng chia cho tổng trace dự kiến được giữ. Hai chỉ số này khác nhau: một trace có thể thiếu một span nhưng vẫn có completeness cao; tỷ lệ trace hoàn chỉnh sẽ đánh dấu trace đó là chưa đủ.

Nên báo cáo completeness theo nhóm: trace thành công, trace lỗi, fan-out, trace dài, payload lớn và trace có late span. Nếu chỉ dùng trung bình toàn bộ, nhóm lỗi nghiêm trọng có thể bị che bởi số lượng lớn trace bình thường.

## 4. Thiết kế profile tải và các pha kiểm thử

Một phép thử tốt có nhiều pha để phân biệt hành vi ổn định, giới hạn chịu tải và khả năng hồi phục. Không tăng tải liên tục mà không có giai đoạn nghỉ hoặc quan sát vì sẽ khó biết hệ thống chậm do tải hiện tại hay do backlog tích lũy từ trước.

| Pha | Cách chạy | Điều cần quan sát |
|---|---|---|
| Smoke | Tải thấp trong vài phút | Kết nối OTLP, cấu hình receiver/exporter, trace xuất hiện |
| Baseline | Tải đại diện ổn định | Throughput, CPU, memory, queue và query latency |
| Load | Tăng dần đến mức mục tiêu | Điểm bắt đầu tăng queue, lỗi và latency |
| Peak | Giữ tải cao trong khoảng định trước | Khả năng duy trì tải mà không mất trace |
| Spike | Tăng đột ngột rồi trở về bình thường | Backpressure, queue và thời gian xả backlog |
| Stress | Vượt mức mục tiêu có kiểm soát | Giới hạn chịu tải và hành vi từ chối |
| Soak | Giữ tải đại diện trong nhiều giờ | Memory growth, GC, disk growth và queue tích lũy |
| Recovery | Giảm tải hoặc phục hồi backend | Thời gian hệ thống trở lại bình thường và trace tồn đọng |

Dùng cùng một bộ dữ liệu và cùng điều kiện hạ tầng khi so sánh hai phiên bản hoặc cấu hình. Chỉ thay một biến mỗi lần, ví dụ batch size, số Collector replica, queue capacity hoặc storage node. Ghi rõ thời gian warm-up và thời gian đo; không lấy số liệu vài giây đầu khi cache và connection pool chưa ổn định làm kết luận.

### 4.1. Thay đổi tải theo RPS và span rate

Có thể điều khiển load generator bằng request rate, nhưng cần chuyển đổi thành span rate dự kiến. Nếu trace có kích thước khác nhau, một RPS cố định không đảm bảo số span/giây cố định.

Ví dụ:

- Giai đoạn đầu chạy 100 RPS để kiểm tra luồng dữ liệu.
- Tăng lên 250, 500, 750 và 1.000 RPS, giữ mỗi mức đủ lâu để queue đạt trạng thái quan sát được.
- Tại mức 1.000 RPS, thêm spike 2.000 RPS trong 2 phút.
- Trở về 1.000 RPS và đo thời gian queue xả về mức bình thường.
- Giảm tải về 100 RPS và kiểm tra query latency, error rate, completeness sau khi hệ thống ổn định.

Các mức trên chỉ là ví dụ. Tải mục tiêu phải dựa trên traffic dự kiến, hệ số tăng trưởng, peak thực tế và giới hạn hạ tầng.

### 4.2. Tách tải ingest và query

Trong production, ingest và query có thể diễn ra đồng thời. Nếu chỉ benchmark ingest, không phát hiện được trường hợp người dùng tìm trace làm storage bị quá tải. Tạo hai nhóm client:

- Nhóm phát trace liên tục với profile request và span cố định.
- Nhóm query theo nhiều mẫu: tìm theo service và time range, mở trace ID đã biết, lọc theo operation hoặc tag, và truy vấn trace dài.

Đo query latency riêng khi ingest thấp, khi ingest bình thường và khi ingest peak. Với Jaeger triển khai tách collector/query, ghi rõ số replica và tài nguyên của từng role; với all-in-one, cả hai loại tải cùng tiêu thụ tài nguyên của một tiến trình.

## 5. Thiết kế kịch bản span đến muộn

Span đến muộn là một phần quan trọng của kiểm thử. Trong một hệ thống phân tán, span có thể đến Collector khác thời điểm với lúc sự kiện xảy ra vì queue, retry, network delay, xử lý bất đồng bộ, batch flush hoặc sự cố tạm thời.

Cần phân biệt hai khái niệm:

- **Thời gian sự kiện (event time):** start/end timestamp được ghi trong span.
- **Thời gian đến (arrival time):** thời điểm receiver thực sự nhận span.

Một span có timestamp cũ nhưng được gửi muộn không nhất thiết là lỗi timestamp. Ngược lại, clock skew có thể làm timestamp của span sai dù span được gửi ngay. Load generator cần ghi lại cả hai thời điểm để phân tích.

### 5.1. Tạo trace có thứ tự đến khác thứ tự thời gian

Ví dụ một trace có bốn span:

| Span | Quan hệ | Event time tương đối | Arrival time tương đối |
|---|---|---:|---:|
| gateway.request | Root | 0 ms | 0 ms |
| checkout.validate | Con của root | 20 ms | 50 ms |
| payment.authorize | Con của checkout | 80 ms | 12.000 ms |
| inventory.reserve | Con của checkout | 40 ms | 120 ms |

Trong ví dụ này, payment.authorize xảy ra sớm hơn thời điểm nhận span 12 giây. Trace có thể xuất hiện trong Jaeger trước khi span payment đến, rồi được bổ sung sau đó. Nếu truy vấn quá sớm, người kiểm thử có thể nhầm trace chưa hoàn chỉnh với mất dữ liệu.

Nên sinh các nhóm độ trễ đến khác nhau, chẳng hạn 0 ms, 100 ms, 1 giây, 5 giây, 10 giây, 20 giây và 60 giây. Thêm các trường hợp gửi lại sau timeout, span con đến trước root, span đến sau khi parent đã được ghi, và span có timestamp nằm ngoài khoảng thời gian query ban đầu.

### 5.2. Span đến muộn khi không dùng tail sampling

Nếu pipeline chỉ nhận OTLP, batch và ghi storage, các span cùng trace có thể được ghi ở những thời điểm khác nhau. Query ngay sau span đầu tiên có thể trả về trace chưa đầy đủ; sau khi span đến muộn được ghi thành công, truy vấn lại có thể thấy thêm span.

Khi kiểm thử:

1. Gửi một trace theo nhiều đợt và ghi timestamp của từng lần gửi.
2. Truy vấn trace ngay sau đợt đầu để ghi nhận trạng thái chưa hoàn chỉnh.
3. Gửi các span trễ theo lịch.
4. Đợi exporter, queue và backend xử lý xong.
5. Truy vấn lại cùng trace ID và so sánh số span, parent-child, event và duration.
6. Đối chiếu với log/metric để xác định span bị trễ, bị từ chối hay bị mất thực sự.

Không kết luận mất dữ liệu chỉ từ một lần query trước khi settle window kết thúc. Ngược lại, cũng không được bỏ qua trace thiếu span sau khi đã chờ quá thời gian retry và storage indexing dự kiến.

### 5.3. Span đến muộn khi dùng tail sampling

Tail sampling đưa ra quyết định dựa trên dữ liệu của trace sau khi nhận span. Processor giữ các span trong bộ nhớ trong một khoảng chờ **decision_wait**, sau đó đánh giá policy. Do đó, span đến sau sampling decision có thể không tham gia quyết định ban đầu.

Một số tham số cần hiểu:

- **decision_wait:** khoảng thời gian chờ trước khi quyết định sampling theo chiến lược trace-complete.
- **num_traces:** số trace được giữ trong bộ nhớ processor; khi đầy, trace cũ có thể bị loại trước khi ra quyết định.
- **expected_new_traces_per_sec:** ước lượng số trace mới mỗi giây để cấp phát cấu trúc dữ liệu phù hợp.
- **decision_cache:** lưu kết quả sampled/non-sampled để span đến muộn có thể kế thừa quyết định cũ sau khi dữ liệu span đã được giải phóng.

Nếu không cấu hình decision cache, khi quyết định cũ không còn trong buffer, processor có thể coi span trễ như một trace mới và đưa ra quyết định khác dựa trên phần dữ liệu mới đến. Khi có cache, span đến muộn có thể kế thừa quyết định đã lưu, miễn là quyết định đó còn trong cache.

Tất cả span của cùng một trace phải đi qua cùng một tail sampling processor instance để quyết định nhất quán. Khi scale nhiều Collector phía sau load balancer, cần định tuyến theo trace ID (consistent/hash routing). Round-robin ngẫu nhiên có thể đưa các span của cùng trace đến những processor khác nhau.

### 5.4. Cấu hình thử nghiệm tail sampling

Ví dụ dưới đây dành cho một OpenTelemetry Collector distribution có component **tail_sampling**. Nó minh họa cách giữ trace có lỗi hoặc latency cao, đồng thời cấu hình thời gian chờ và cache để kiểm tra late span. Đây là pipeline Collector đặt trước Jaeger v2; không mặc định mọi Jaeger binary đều đóng gói component tail sampling.

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 2048

  tail_sampling:
    decision_wait: 10s
    num_traces: 20000
    expected_new_traces_per_sec: 1000
    decision_cache:
      sampled_cache_size: 100000
      non_sampled_cache_size: 100000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 2000

  batch:
    timeout: 1s
    send_batch_size: 1024

exporters:
  otlp/jaeger:
    endpoint: jaeger-collector.observability.svc.cluster.local:4317
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, tail_sampling, batch]
      exporters: [otlp/jaeger]
~~~

Trong cấu hình minh họa:

- **decision_wait: 10s** nghĩa là processor chờ dữ liệu trace trước khi quyết định theo timer; span đến sau mốc này cần được kiểm tra riêng.
- **num_traces** phải đủ lớn cho tốc độ trace mới và thời gian chờ. Không chọn theo số trace trung bình mỗi phút mà không xét peak.
- Hai cache giúp span trễ kế thừa quyết định sampled hoặc non-sampled đã ghi nhận.
- Policy **keep-errors** giữ trace có span báo lỗi; **keep-slow** giữ trace có duration vượt ngưỡng.
- **memory_limiter** và **batch** hỗ trợ giới hạn bộ nhớ và gom batch, nhưng vẫn phải đo queue và tài nguyên thực tế.

Các giá trị là điểm bắt đầu cho lab. Không dùng **tls.insecure: true** trong production. Cần cấu hình TLS, xác thực, queue/retry và tài nguyên theo môi trường. Nếu thay đổi decision_wait, phải kiểm thử lại cả memory footprint, thời gian quyết định và tỷ lệ span đến muộn.

## 6. Kịch bản kiểm thử tỷ lệ lỗi và late span

Một ma trận thử nên kết hợp error rate và độ trễ đến để kiểm tra các tình huống dễ bị bỏ sót:

| Kịch bản | Error rate tạo ra | Tỷ lệ span trễ | Độ trễ đến | Điều cần xác minh |
|---|---:|---:|---|---|
| Bình thường | 0% | 0% | Gần 0 | Baseline throughput và completeness |
| Lỗi nghiệp vụ | 2% | 0% | Gần 0 | Error rate ứng dụng và policy giữ trace lỗi |
| Lỗi kèm retry | 5% | 1% | 1–5 giây | Span retry, exception event và trace parent-child |
| Async chậm | 1% | 10% | 5–20 giây | Trace xuất hiện từng phần rồi hoàn chỉnh |
| Trễ vượt decision wait | 2% | 5% | 10–60 giây | Cache decision và hành vi span đến sau sampling |
| Spike + backend chậm | 2% | 5% | 1–30 giây | Queue, backpressure, drop và khả năng hồi phục |
| Soak | 1–2% | 1% | Phân bố hỗn hợp | Memory, cache eviction và backlog dài hạn |

Không chỉ thay đổi error rate mà giữ nguyên mọi thứ khác. Mỗi kịch bản cần có trace ID, số span kỳ vọng, thời gian gửi, status và nhóm late span để đối chiếu. Nếu có sampling, cần xác định trước trace nào phải được giữ theo policy để đánh giá kết quả đúng.

### 6.1. Kiểm tra trace lỗi có được giữ

Tạo một tỷ lệ request lỗi đã biết, ví dụ 2%. Gắn status ERROR và exception event vào span thích hợp. Nếu policy tail sampling được thiết kế để giữ trace lỗi, sau khi hết decision wait và settle window, các trace lỗi thuộc phạm vi policy phải có mặt trong storage.

Đừng chỉ kiểm tra span lỗi đơn lẻ. Cần kiểm tra toàn bộ trace để chắc chắn root span và các span liên quan cũng được giữ, parent-child relationship còn đúng và không có trace bị chia ra giữa nhiều Collector.

### 6.2. Kiểm tra error rate không bị méo bởi sampling

Nếu chỉ giữ trace lỗi và một tỷ lệ trace thành công, tỷ lệ error tính từ trace đã lưu sẽ cao hơn tỷ lệ error của ứng dụng. Đây là kết quả sampling có chủ đích, không phải bằng chứng hệ thống nghiệp vụ tăng lỗi.

Hãy dùng số request hoàn tất từ load generator hoặc metric nghiệp vụ làm mẫu số của application error rate. Dùng span/trace metrics để đánh giá telemetry pipeline và trace policy. Nếu dùng Jaeger Service Performance Monitoring (SPM) để tính RED metrics từ span, phải ghi rõ dữ liệu đầu vào có sampling hay không và có được điều chỉnh trọng số sampling hay không.

## 7. Thu thập metric và quan sát trong khi chạy

Jaeger v2 có thể cung cấp internal telemetry theo framework OpenTelemetry Collector. Tối thiểu nên thu thập:

| Nhóm | Metric hoặc dữ liệu | Ý nghĩa |
|---|---|---|
| Receiver | otelcol_receiver_accepted_spans | Span được tiếp nhận |
| Receiver | otelcol_receiver_refused_spans | Span bị từ chối |
| Exporter | otelcol_exporter_sent_spans | Span gửi thành công |
| Exporter | otelcol_exporter_send_failed_spans | Lần gửi thất bại |
| Exporter queue | otelcol_exporter_queue_size / otelcol_exporter_queue_capacity | Mức đầy queue |
| Exporter queue | otelcol_exporter_enqueue_failed_spans | Span không vào được queue |
| Tail sampling | otelcol_processor_tail_sampling_sampling_trace_dropped_too_early | Trace bị loại trước khi kịp ra quyết định |
| Tail sampling | otelcol_processor_tail_sampling_sampling_decision_timer_latency | Độ trễ xử lý sampling decision |
| Tail sampling | otelcol_processor_tail_sampling_sampling_late_span_age | Tuổi late span tính từ sampling decision |
| Process | CPU, RSS/heap, GC, goroutines, file descriptors | Tài nguyên và dấu hiệu quá tải |
| Storage | Write latency, rejection, disk/heap, compaction, shard health | Khả năng ghi dữ liệu |
| Query | Request rate, error rate, p50/p95/p99 latency | Khả năng truy vấn dưới tải |

Tên metric tail sampling có thể phụ thuộc phiên bản và feature gate của Collector distribution. Kiểm tra endpoint metrics thực tế và tài liệu component đúng phiên bản trước khi tạo dashboard.

### 7.1. Theo dõi queue và backlog

Nếu queue tăng liên tục trong khi tải giữ nguyên, exporter hoặc storage không theo kịp ingest. Khi queue chạm capacity, span có thể không được đưa vào queue. Một số lần send failure có thể được retry, nên cần quan sát queue size, enqueue failure, retry và sent spans cùng nhau.

Sau spike, đo thời gian queue trở lại mức nền. Nếu queue không giảm, tăng replica Collector có thể chỉ đẩy tải sang backend đang nghẽn. Cần xác định bottleneck là CPU Collector, network, exporter worker, storage write hay disk/compaction.

### 7.2. Theo dõi tail sampling

Các chỉ số đáng chú ý:

- **sampling_trace_dropped_too_early** tăng là dấu hiệu buffer không chứa đủ trace để chờ quyết định.
- **sampling_late_span_age** cho biết span đến muộn bao lâu sau sampling decision.
- **sampling_decision_timer_latency** tăng có thể làm decision thực tế chậm hơn mốc dự kiến.
- Cache hit và cache eviction giúp hiểu liệu quyết định cũ còn được nhớ khi span trễ đến hay không.

So sánh phân vị độ trễ late span với decision_wait. Nếu p99 late span lớn hơn decision wait, cần đánh giá khả năng tăng thời gian chờ hoặc điều chỉnh kiến trúc. Tăng decision_wait làm trace ở trong bộ nhớ lâu hơn; cần tăng dung lượng phù hợp và theo dõi num_traces, memory và eviction. Không chỉ tăng wait mà không kiểm tra giới hạn bộ nhớ.

### 7.3. Đo thời gian đến truy vấn được

Ghi lại ba mốc:

1. Thời điểm span được tạo (event time).
2. Thời điểm receiver nhận span (arrival time).
3. Thời điểm query tìm thấy span trong storage.

Từ đó tính:

- **Transport/ingest delay:** arrival time trừ thời điểm gửi hoặc thời điểm phát.
- **Storage visibility delay:** thời điểm query thấy span trừ arrival time.
- **End-to-end visibility delay:** thời điểm query thấy span trừ event time.

Chạy query ở nhiều mốc sau lần gửi cuối, ví dụ 1 giây, 5 giây, 15 giây và 60 giây. Ghi lại khi nào trace đủ span. Việc này giúp phân biệt span đến trễ với backend index chậm hoặc query chưa nhất quán.

## 8. Tiêu chí chấp nhận kết quả

Trước khi chạy test, đặt ngưỡng rõ ràng. Không chọn ngưỡng sau khi nhìn thấy kết quả vì sẽ làm giảm tính khách quan.

Ví dụ bộ tiêu chí cho một môi trường thử nghiệm:

| Chỉ tiêu | Ngưỡng minh họa |
|---|---|
| Receiver refused spans | 0 trong pha tải mục tiêu |
| Span loss sau settle window, không sampling | 0% trong phạm vi phép thử |
| Trace completeness cho trace được giữ | 100% sau thời gian chờ đã định |
| Error traces được policy yêu cầu giữ | 100% trong tập test xác định |
| Query API p95 | Dưới 1 giây ở tải query mục tiêu |
| Queue utilization | Không tăng liên tục; trở về mức nền sau spike |
| Tail sampling dropped-too-early | 0 trong pha tải mục tiêu |
| Late span decision consistency | Span trễ tuân theo quyết định cũ trong thời gian cache còn hiệu lực |
| CPU/memory | Không vượt giới hạn container và không tăng vô hạn trong soak |

Các ngưỡng này là ví dụ, cần điều chỉnh theo SLO, dung lượng và chi phí của hệ thống. Với sampling có chủ đích, không yêu cầu 100% mọi trace được lưu; yêu cầu là mọi trace thuộc nhóm phải giữ đều được giữ và các trace bị loại phù hợp policy.

Một kết quả tốt phải đồng thời cho thấy throughput đạt mục tiêu, queue không tích lũy, lỗi telemetry trong ngưỡng, trace được giữ đầy đủ và query đáp ứng SLO.

## 9. Quy trình chạy thử có thể lặp lại

1. **Ghi baseline:** Jaeger version, Collector distribution/version, cấu hình, storage version, CPU/memory limit, replica, network và trạng thái backend.
2. **Đóng băng profile dữ liệu:** lưu cấu hình load generator, phân bố service, span count, duration, attributes, error rate và late-span schedule.
3. **Tạo môi trường sạch:** dùng namespace hoặc backend test riêng, xóa dữ liệu cũ theo quy trình an toàn và xác nhận storage đủ dung lượng.
4. **Kiểm tra smoke:** gửi một số trace ID đã biết, gồm một trace lỗi và một trace có span trễ; xác nhận có thể truy vấn.
5. **Chạy baseline và load:** tăng tải theo từng bậc, ghi metric theo cùng khoảng thời gian.
6. **Chạy error/late-span matrix:** thay đổi error rate, độ trễ đến và tỷ lệ span trễ theo từng kịch bản.
7. **Chạy spike và soak:** theo dõi queue, memory, storage và khả năng phục hồi.
8. **Đợi settle window:** không dừng phép đo ngay khi load generator ngừng gửi; chờ queue và backend xử lý xong.
9. **Đối chiếu trace ID:** kiểm tra span count, status, timestamp, parent-child và sampling decision.
10. **Lưu kết quả:** xuất dashboard, log, cấu hình, số liệu load generator, danh sách trace ID và thời điểm chạy.

Khi so sánh hai cấu hình, giữ nguyên profile dữ liệu, thời gian warm-up, thời gian đo, storage dataset và query mix. Nếu thay đổi nhiều tham số cùng lúc, rất khó xác định yếu tố nào tạo ra cải thiện hoặc suy giảm.

## 10. Chẩn đoán kết quả bất thường

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| RPS đạt mục tiêu nhưng span rate thấp | Mỗi trace tạo ít span hơn profile hoặc SDK không tạo span ở một nhánh | So sánh số span kỳ vọng theo trace ID và số span generator phát |
| Receiver accepted thấp hoặc refused tăng | Collector quá tải, kết nối lỗi, giới hạn receiver | Kiểm tra CPU/memory, network, receiver logs và refused metric |
| Accepted tăng nhưng sent không theo kịp | Exporter queue, backend chậm hoặc lỗi kết nối | Kiểm tra queue size/capacity, send failure, retry và storage health |
| Trace thiếu span sau khi gửi muộn | Query quá sớm, exporter retry, sampling decision đã chốt hoặc cache không đủ | Đối chiếu arrival time, settle window, decision wait và decision cache |
| Trace lỗi không xuất hiện | Span status không được gắn ERROR, policy sai hoặc trace bị phân tán giữa các sampler | Kiểm tra status code, policy decision và routing theo trace ID |
| dropped_too_early tăng | num_traces không đủ cho tải và decision wait | Tăng capacity có kiểm soát, giảm wait nếu phù hợp, theo dõi memory |
| Query p99 tăng khi ingest peak | Storage contention, shard/compaction hoặc query mix quá nặng | Tách read/write, đo backend và kiểm tra index/shard |
| Memory tăng dần trong soak | Queue/cache tích lũy, trace quá lớn hoặc giới hạn chưa phù hợp | Kiểm tra heap, GC, queue, tail-sampling buffer và cache eviction |
| Error rate Jaeger cao nhưng app error rate bình thường | Lỗi telemetry pipeline hoặc query/storage | Tách metric ứng dụng khỏi receiver/exporter/query errors |

Một metric otelcol_exporter_send_failed_spans tăng tạm thời không nhất thiết đồng nghĩa mất dữ liệu nếu retry thành công. Ngược lại, accepted_spans tăng đều cũng không chứng minh dữ liệu đã được lưu. Cần xác minh cuối chuỗi bằng trace ID và truy vấn storage sau settle window.

## 11. Tình huống thực hành tổng hợp

Một nền tảng có sáu service, traffic dự kiến 1.000 RPS, trung bình tám span mỗi trace, application error rate bình thường 1,5%. Một số request có fan-out, một số payment span có thể đến chậm do retry hoặc callback bất đồng bộ.

Thiết kế phép thử:

- Tạo 100.000 trace với service topology và phân bố span count gần production.
- Gắn status ERROR cho 1,5% request theo kịch bản; thêm một đợt 5% để kiểm tra policy giữ trace lỗi.
- Tạo 5% trace có span đến muộn, phân bố độ trễ từ 1 đến 30 giây; một phần đến sau decision_wait.
- Chạy 1.000 RPS trong 30 phút, spike 2.000 RPS trong 2 phút, sau đó tiếp tục tải nền để quan sát backlog.
- Nếu có tail sampling, bật policy giữ error và latency, cấu hình decision cache và route tất cả span cùng trace ID đến cùng processor instance.
- Đo receiver accepted/refused, exporter sent/send_failed, queue, tail sampling late-span metrics, CPU, memory, storage write và query p95/p99.
- Sau khi gửi xong, đợi queue rỗng và settle window kết thúc, rồi đối chiếu toàn bộ trace ID được kỳ vọng giữ.

Phân tích kết quả theo ba câu hỏi:

1. **Hiệu năng:** hệ thống có giữ được throughput mục tiêu và query latency trong SLO không?
2. **Tính đúng:** trace được giữ có đủ span, đúng quan hệ và đúng status không?
3. **Khả năng chịu lỗi:** khi span đến muộn, storage chậm hoặc tải tăng đột ngột, hệ thống có phục hồi mà không mất dữ liệu ngoài ngưỡng cho phép không?

Một lần chạy chỉ đạt throughput nhưng không đạt trace completeness là chưa đạt yêu cầu. Một lần chạy giữ đầy đủ trace nhưng queue và memory tăng không giới hạn cũng chưa sẵn sàng cho production.

## Tài liệu tham khảo

- [Jaeger 2.23 — Monitoring](https://www.jaegertracing.io/docs/2.23/operations/monitoring/)
- [Jaeger 2.23 — Architecture và Sampling](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger 2.23 — Performance Tuning](https://www.jaegertracing.io/docs/2.23/operations/performance-tuning/)
- [OpenTelemetry Collector — Performance](https://opentelemetry.io/docs/collector/performance/)
- [OpenTelemetry Collector — Scaling](https://opentelemetry.io/docs/collector/scaling/)
- [OpenTelemetry Collector — Troubleshooting](https://opentelemetry.io/docs/collector/troubleshooting/)
- [OpenTelemetry Collector Contrib — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor)
- [OpenTelemetry Collector — Internal Telemetry](https://opentelemetry.io/docs/collector/internal-telemetry/)
- [Jaeger 2.23 — Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/)
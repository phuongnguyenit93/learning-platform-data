# Sampling, cardinality và tối ưu chi phí quan sát trên Alibaba Cloud

## 1. Mục tiêu học tập

Khi ứng dụng Java/Spring Boot chạy trên Alibaba Cloud, việc bật log, metrics và tracing giúp nhóm phát hiện lỗi và điều tra hiệu năng. Tuy nhiên, nếu thu thập mọi sự kiện ở mức chi tiết cao, chi phí lưu trữ và xử lý có thể tăng nhanh theo số request, số pod và số thuộc tính. Ngược lại, giảm dữ liệu một cách tùy tiện có thể khiến nhóm không còn bằng chứng khi xảy ra sự cố.

Trong chương **Quan sát hệ thống** của module `CLOUD_PROVIDERS_ALIBABA`, bài này hướng dẫn cân bằng **giá trị chẩn đoán, khả năng giám sát và ngân sách** khi vận hành ứng dụng trên ECS, ACK, cơ sở dữ liệu và các dịch vụ Alibaba Cloud. Trọng tâm là ba công cụ thiết kế: **sampling** (lấy mẫu), **cardinality** (số tổ hợp giá trị phân biệt của nhãn/thuộc tính) và **chính sách lưu giữ, chỉ mục, tần suất thu thập**.

Sau bài học, người học có thể:

1. Phân biệt việc lấy mẫu trace, lọc/lấy mẫu log và việc tổng hợp hoặc giảm độ phân giải metric.
2. Chọn head-based hoặc tail-based tracing sampling theo mục tiêu chi phí và nhu cầu giữ request lỗi/chậm.
3. Giải thích vì sao nhãn `user_id`, `request_id`, `trace_id`, `session_id` hoặc URL có ID động làm tăng cardinality metric.
4. Thiết kế metrics, structured logs và traces có khả năng tương quan nhưng không phát sinh số lượng time series quá lớn.
5. Xây dựng quy trình đo chi phí quan sát trên Alibaba Cloud Simple Log Service (SLS), Application Real-Time Monitoring Service (ARMS) và CloudMonitor theo mức sử dụng thực tế.
6. Thực hành thay đổi sampling, giới hạn nhãn và retention, rồi xác minh rằng SLO, cảnh báo và khả năng điều tra sự cố vẫn hoạt động.

Ví dụ xuyên suốt là dịch vụ `order-api` viết bằng Spring Boot chạy trên ACK, ghi log vào SLS, xuất metrics và distributed traces sang hệ thống quan sát có tích hợp OpenTelemetry/ARMS. Các tỷ lệ lấy mẫu, dung lượng và giới hạn được nêu trong bài đều là **giả định minh họa**, không phải định mức do Alibaba Cloud áp dụng mặc định.

## 2. Ba tín hiệu quan sát và ba kiểu chi phí

| Tín hiệu | Nội dung chính | Giá trị điều tra | Nguy cơ gây tăng chi phí |
| --- | --- | --- | --- |
| **Metrics** | Dãy số theo thời gian, ví dụ request count, error rate, p95 latency, CPU, memory | Phát hiện xu hướng, SLO, alert, capacity planning | Quá nhiều tổ hợp nhãn, số lượng series lớn, tần suất ghi cao |
| **Logs** | Sự kiện chi tiết, thông báo lỗi, trạng thái nghiệp vụ và metadata | Xem sự kiện cụ thể, ngữ cảnh lỗi và truy vết hoạt động | Lượng log đầu vào lớn, index nhiều trường, lưu giữ quá lâu |
| **Traces** | Chuỗi span biểu diễn hành trình request qua nhiều dịch vụ | Tìm bước chậm, lỗi phụ thuộc và điểm nghẽn phân tán | Số span/request lớn, sampling thấp hoặc cao không phù hợp, thuộc tính dày |

```mermaid
flowchart LR
    A[Spring Boot trên ECS / ACK] --> B[Metrics]
    A --> C[Logs]
    A --> D[Traces]
    B --> E[ARMS / CloudMonitor / metric backend]
    C --> F[SLS: ingestion, index, retention]
    D --> G[OpenTelemetry Collector / ARMS tracing]
    E --> H[Dashboard / SLO / Alert]
    F --> I[Điều tra sự cố]
    G --> I
    H --> I
    J[Giảm nhãn, aggregation] -.-> B
    K[Log level, lọc, TTL] -.-> C
    L[Head / tail sampling] -.-> D
```

Lựa chọn tiết kiệm tùy loại tín hiệu. **Trace** phù hợp để lấy mẫu từng hành trình; **log** có thể lọc theo mức độ, loại sự kiện hoặc lấy mẫu những sự kiện lặp lại; **metric** thường nên giữ số đếm tổng hợp đầy đủ và giảm số nhãn/tần suất khi cần. Việc chọn ngẫu nhiên 10% metric counter rồi coi đó là tổng số request sẽ làm sai cảnh báo và tỷ lệ lỗi nếu không có cơ chế ước lượng thích hợp.

Nguyên tắc thiết kế: xác định **câu hỏi vận hành cần trả lời** trước khi thu thập. Chẳng hạn, câu hỏi “5xx tăng lúc nào?” ưu tiên request/error metrics có độ phủ cao; “request nào chậm do RDS?” ưu tiên trace có span của database; “exception có message gì?” ưu tiên log lỗi kèm `trace_id`.

## 3. Sampling là gì và làm mất thông tin ra sao?

**Sampling** chọn một phần các quan sát để truyền/lưu thay vì giữ toàn bộ. Có nhiều đơn vị lấy mẫu: một **trace** gồm nhiều span, một **log event** hoặc một **request**. Phải ghi rõ đơn vị khi nói “sample 10%”.

Ví dụ hệ thống nhận `10.000 request/phút`, mỗi request tạo trung bình 8 span. Nếu lấy mẫu **10% trace** nhất quán từ đầu đến cuối, ta kỳ vọng giữ khoảng `1.000 trace/phút`, tương đương khoảng `8.000 span/phút` nếu các trace có số span tương đương. Nếu việc lấy mẫu ở các dịch vụ không nhất quán, nhiều trace có thể bị thiếu đoạn và khó chẩn đoán.

Lấy mẫu không chỉ làm giảm khối lượng dữ liệu; nó còn ảnh hưởng cách diễn giải:

- Nếu xác suất lấy mẫu đồng đều, một tập đủ lớn có thể dùng để ước lượng đặc điểm phân phối, nhưng luôn có sai số thống kê.
- Nếu ưu tiên giữ request lỗi hoặc request chậm, tập trace được giữ **không còn đại diện theo tỷ lệ tự nhiên** của mọi request.
- Nếu quyết định bỏ dữ liệu xảy ra tại SDK, hệ thống downstream không thể tạo lại dữ liệu đã mất.
- Một log vận hành có thể cho thấy `trace_id` dù trace liên quan không được lưu do sampling; cần chuẩn bị cách điều tra bằng logs/metrics khi trace không tồn tại.

### 3.1. Tách hai mục tiêu sampling

**Mục tiêu phát hiện:** cần metrics đủ độ tin cậy để biết có lỗi/chậm, thường dựa trên counter/histogram tổng hợp từ **toàn bộ** request (hoặc mô hình đo đã được hiệu chỉnh). **Mục tiêu chẩn đoán:** cần một số trace/log có ngữ cảnh đầy đủ để hiểu *vì sao* xảy ra vấn đề. Hai mục tiêu có thể dùng chính sách lưu lượng khác nhau.

Một ví dụ về sai lệch: trong 10.000 request có 100 lỗi (`1%`) và 9.900 thành công. Giữ **100% request lỗi**, nhưng chỉ giữ **10% request thành công**, ta thu được 100 lỗi + khoảng 990 thành công. Tỷ lệ lỗi của dữ liệu đã lấy mẫu là `100 / 1.090 ≈ 9,17%`, trong khi tỷ lệ thực là `1%`. Vì vậy **không tính error rate của hệ thống trực tiếp từ tập trace đã được ưu tiên giữ lỗi**. Đo error rate từ metric request counter hoặc nguồn ghi đầy đủ có định nghĩa rõ ràng.

## 4. Head-based tracing sampling

**Head-based sampling** quyết định giữ hay bỏ trace ngay từ đầu, thường tại entrypoint hoặc SDK. Ví dụ `parentbased_traceidratio` của OpenTelemetry giữ tỷ lệ xấp xỉ 10% các root trace và những span downstream được hướng dẫn bởi sampling decision của parent.

Ưu điểm: giảm lượng dữ liệu cần xử lý, truyền và lưu ngay từ nguồn; cấu hình tương đối đơn giản, chi phí dự đoán được. Giới hạn: lúc quyết định, hệ thống **chưa biết** request cuối cùng có timeout, lỗi hoặc chậm hay không. Một request đặc biệt nhưng bị bỏ ở đầu sẽ không thể được phục hồi ở backend.

### 4.1. Ví dụ cấu hình OpenTelemetry Java Agent

Giả sử ứng dụng đã cài Java agent tương thích phiên bản JDK/framework và có OTLP Collector nằm trong mạng nội bộ:

```bash
# Biến môi trường minh họa cho tiến trình Java; endpoint phải thay bằng địa chỉ thật.
export OTEL_SERVICE_NAME=order-api
export OTEL_RESOURCE_ATTRIBUTES=deployment.environment=staging,service.version=1.2.0
export OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.monitoring.svc:4317
export OTEL_TRACES_SAMPLER=parentbased_traceidratio
export OTEL_TRACES_SAMPLER_ARG=0.10

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar order-api.jar
```

`OTEL_TRACES_SAMPLER_ARG=0.10` minh họa tỷ lệ root trace 10%. Giá trị thực tế có thể được quản lý bằng cấu hình của Java agent/SDK, ARMS agent hoặc dịch vụ tracing tương ứng; **chỉ có một nguồn quyết định sampling chính cho cùng một luồng trace** để tránh hành vi mâu thuẫn. `OTEL_EXPORTER_OTLP_ENDPOINT` trong ví dụ dùng OTLP/gRPC mặc định nếu exporter/protocol được cấu hình phù hợp; nếu dùng HTTP/protobuf phải đặt đúng protocol và cổng. Trong môi trường production cần xác thực, TLS và đường mạng được phê duyệt.

**Parent-based** giúp các dịch vụ tham gia trace tôn trọng quyết định upstream khi trace context được truyền đúng theo W3C Trace Context/OTel. Nếu một service mất `traceparent`, nó có thể bắt đầu root trace mới và tự quyết định lấy mẫu; khi đó đường đi end-to-end sẽ bị đứt. Cần kiểm chứng trace context xuyên HTTP, message queue và async worker.

### 4.2. Chọn tỷ lệ head sampling

| Tình huống | Gợi ý |
| --- | --- |
| Hệ thống tải nhỏ, chi phí tracing chấp nhận được | Có thể giữ 100% trong thời gian phân tích hoặc lab |
| Lưu lượng lớn và ổn định, chủ yếu cần nhìn latency | Bắt đầu bằng tỷ lệ thấp, đo số trace/span và tính đại diện |
| Lỗi hiếm, quan trọng | Head sampling 1–5% có nguy cơ bỏ sót lỗi; cân nhắc tail sampling hoặc log lỗi đầy đủ |
| Tác vụ quan trọng theo tenant hoặc route | Cân nhắc sampling theo thuộc tính ở điểm vào, nhưng tránh xây quyết định trực tiếp dựa trên ID cá nhân chưa được kiểm soát |

Không có tỷ lệ 1%, 10% hay 100% đúng với mọi hệ thống. Nếu tổng số trace của một loại request quá ít, tỷ lệ nhỏ có thể khiến dashboard không có mẫu trong khoảng sự cố. Nên ghi nhận số lượng mẫu và khoảng thời gian quan sát khi diễn giải thống kê.

## 5. Tail-based tracing sampling

**Tail-based sampling** thu thập các span trước, đợi đủ thông tin về hành trình request, rồi quyết định có giữ trace hay không dựa trên tín hiệu như status `ERROR`, latency vượt ngưỡng hoặc tỷ lệ ngẫu nhiên cho những request bình thường.

Ví dụ chính sách:

- Giữ mọi trace kết thúc với lỗi được đánh dấu `ERROR`.
- Giữ mọi trace có thời gian xử lý từ 1.000 ms trở lên.
- Giữ khoảng 10% trace còn lại để có mẫu hoạt động bình thường.

```mermaid
flowchart TD
    A[Thu thập span của cùng trace] --> B{Có lỗi?}
    B -->|Có| C[Giữ trace]
    B -->|Không| D{Latency >= 1000 ms?}
    D -->|Có| C
    D -->|Không| E{Đạt xác suất mẫu nền?}
    E -->|Có| C
    E -->|Không| F[Bỏ trace khỏi backend]
```

Ưu điểm: tăng khả năng giữ trace lỗi/chậm và giảm lưu trữ trace ít giá trị. Đổi lại, collector phải **đệm spans trong thời gian chờ quyết định**, tiêu thụ CPU/RAM, và có nguy cơ thiếu span đến muộn. Nếu trace phân tán qua nhiều collector khác nhau, cần định tuyến dựa trên `trace_id` để mọi span của một trace đến cùng bộ quyết định.

### 5.1. Ví dụ OpenTelemetry Collector

Đây là **trích đoạn minh họa** cho collector hỗ trợ processor `tail_sampling`; cấu hình đầy đủ còn phụ thuộc phiên bản collector, đường nhận dữ liệu, exporter và authentication của môi trường:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1000
      - name: baseline
        type: probabilistic
        probabilistic:
          sampling_percentage: 10
  batch: {}

exporters:
  otlp:
    endpoint: traces-backend.internal.example:4317
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [tail_sampling, batch]
      exporters: [otlp]
```

Các policy ở ví dụ là điều kiện **giữ** trace: lỗi hoặc chậm hoặc trúng mẫu nền. Tên exporter endpoint chỉ là placeholder; backend thật cần chứng chỉ, credential và quyền tương ứng. Không mở cổng `0.0.0.0:4317` ra Internet. Kích thước buffer `num_traces`, thời gian `decision_wait` và mức CPU/RAM phải tính từ trace rate, số span và thời gian hoàn tất request. Với trace rất dài hoặc span đến trễ, `decision_wait: 10s` có thể quá ngắn.

**Điểm rất quan trọng:** Nếu Java SDK đã loại 90% trace bằng head sampling, tail collector **không thể lấy lại 90% trace đã bị bỏ**. Muốn tail collector có thể giữ các lỗi hiếm, các span cần được tạo và gửi đầy đủ tới điểm quyết định (thường dùng head sampler `always_on` cho luồng đó), rồi mới áp dụng tail sampling. Khi triển khai nhiều collector, cần kiểm chứng topology và trace-affinity, không chỉ thêm processor vào một node.

### 5.2. Khi nào nên dùng head hay tail?

| Tiêu chí | Head sampling | Tail sampling |
| --- | --- | --- |
| Điểm quyết định | Khi trace bắt đầu | Sau khi đã thu thập span một khoảng thời gian |
| Giảm traffic từ SDK | Tốt | Thường không giảm traffic trước collector quyết định |
| Giữ lỗi/trace chậm | Không bảo đảm nếu chưa biết kết quả | Tốt hơn khi policy và span đầy đủ |
| CPU/RAM collector | Thường thấp hơn | Cần buffer và xử lý chính sách |
| Điều phối nhiều collector | Đơn giản hơn khi context truyền đúng | Cần gom span cùng trace và tránh quá tải |
| Nên dùng | Lưu lượng cao, yêu cầu tracing đơn giản, ngân sách giới hạn | Điều tra lỗi hiếm, latency dài, yêu cầu chẩn đoán sâu |

Không đồng nhất tail sampling với **adaptive sampling** do một sản phẩm thương mại tự quản lý. Trong ARMS hoặc agent Alibaba Cloud, tên và cách cấu hình sampling có thể khác OpenTelemetry Collector; kiểm tra tính năng và phiên bản thực tế trước khi áp dụng cấu hình tương tự.

## 6. Sampling logs: loại bỏ dữ liệu ít giá trị có kiểm soát

Log sampling khác tracing sampling vì đơn vị được giữ là **log event** hoặc **nhóm sự kiện**. Ví dụ `order-api` ghi một dòng `INFO` sau mỗi request thành công, nhưng tất cả request này đã được đếm qua metric. Giữ 100% những dòng INFO này trong 30 ngày có thể tạo khối lượng lớn mà ít ích lợi điều tra.

Một chính sách thực hành có thể là:

| Nhóm log | Chính sách minh họa | Lý do |
| --- | --- | --- |
| `DEBUG` lặp lại từ thư viện | Tắt ở production, bật tạm trong khoảng có kiểm soát | Giảm log rác mà vẫn có cơ chế debug khi cần |
| `INFO` request thành công | Lấy mẫu 10–20% hoặc tổng hợp theo cửa sổ thời gian | Không cần giữ mọi request nếu metric đã đo đầy đủ |
| `WARN` bất thường | Giữ đầy đủ hoặc sampling có lý do rõ ràng | Dùng phát hiện điều kiện suy giảm |
| `ERROR` và exception | Thường giữ 100%, kết hợp gộp lỗi trùng lặp nếu quá tải | Phục vụ điều tra lỗi hiếm |
| Audit/security/transaction chứng cứ | Giữ theo yêu cầu kiểm toán và pháp lý; không lấy mẫu tùy tiện | Thiếu một sự kiện có thể làm mất bằng chứng |

Đây là ví dụ chính sách, không phải quy tắc áp dụng cho mọi nghiệp vụ. Sự kiện `INFO` có thể chứa kết quả giao dịch quan trọng cần giữ đầy đủ. Phải phân loại theo **mục đích của event**, không chỉ dựa trên `level`.

### 6.1. Lấy mẫu nhất quán theo request

Nếu log thông thường của cùng một request được lấy mẫu ngẫu nhiên độc lập từng dòng, quá trình điều tra có thể thấy dòng đầu nhưng mất dòng cuối. Có thể dùng một quyết định sampling theo `request_id`/`trace_id` (hash ổn định) để giữ hoặc bỏ các log cùng request. Tuy nhiên **đường ghi audit/lỗi cần quy tắc riêng** để bảo toàn sự kiện quan trọng.

Một minh họa logic ở mức ứng dụng:

```text
if event.category == AUDIT or event.level == ERROR:
    keep(event)
else if event.category == REQUEST_SUMMARY:
    keep_if_deterministic_sample(event.trace_id, sample_rate=0.20)
else if event.level == DEBUG:
    drop(event)
else:
    apply_policy_by_event_category(event)
```

Đây là **pseudocode**, không phải API của SLS. Trong hệ thống thực, chính sách có thể chạy ở logger, OpenTelemetry Collector hoặc pipeline xử lý log. Nếu lọc sau khi SLS đã ingest, chi phí **ingestion** có thể đã phát sinh; tiết kiệm tối đa lượng dữ liệu đi vào SLS cần lọc trước hoặc trong collector trước khi gửi.

### 6.2. Những rủi ro của log sampling

- Giữ tỷ lệ nhỏ các log ứng dụng nhưng không có metrics đầy đủ có thể làm giảm độ tin cậy của error rate.
- Gộp sự kiện lỗi trùng lặp cần lưu `suppressed_count` hoặc một metric tương đương để không che giấu tần suất sự cố.
- Nếu một request được lấy mẫu nhưng trace của nó không được lưu, log có `trace_id` vẫn có giá trị nhưng không bảo đảm mở được trace.
- Sampling có điều kiện có thể gây **bias**. Ví dụ khi chỉ giữ request rất chậm, latency trung bình tính từ log đã giữ sẽ cao hơn thực tế.
- Khi thay đổi log level hoặc tỷ lệ sampling, ghi chú mốc cấu hình trên dashboard để không nhầm sự thay đổi số log với sự thay đổi traffic.

## 7. Cardinality: vì sao một nhãn có thể tạo hàng triệu time series?

**Cardinality** của một nhãn là số giá trị phân biệt của nhãn đó; **cardinality của một metric** phụ thuộc vào số tổ hợp nhãn thực tế được phát sinh trong cửa sổ quan sát. Mỗi tổ hợp nhãn thường tạo ra một chuỗi thời gian riêng ở backend metrics.

Ví dụ metric `http_server_requests_seconds_count` có nhãn:

| Nhãn | Số giá trị giả định |
| --- | ---: |
| `route` (đường dẫn đã chuẩn hóa) | 12 |
| `method` | 4 |
| `status_class` | 5 |
| `environment` | 3 |
| `region` | 2 |

Giới hạn lý thuyết của số tổ hợp là:

\[
12 \times 4 \times 5 \times 3 \times 2 = 1.440\ \text{tổ hợp nhãn}
\]

Không phải tất cả tổ hợp đều xuất hiện thực tế; `GET` có thể không bao giờ trả một số trạng thái. Dù vậy, phép nhân cho thấy xu hướng tăng. Nếu thêm `customer_id` với 100.000 giá trị và mọi giá trị có thể xuất hiện với các nhãn còn lại, giới hạn lý thuyết tăng thành **144.000.000 tổ hợp**. Đây không phải số series hệ thống chắc chắn đã tạo, nhưng là tín hiệu thiết kế rất rủi ro.

Các nhãn nguy hiểm thường là `user_id`, `order_id`, `request_id`, `trace_id`, `email`, `ip_address`, `session_id`, full URL có ID động hoặc timestamp. `pod_name` cũng có thể thay liên tục khi ACK rollout/scale; nếu giữ series quá lâu hoặc có nhiều pod, lượng series có thể tăng theo *churn* dù số pod đang chạy cùng lúc thấp.

### 7.1. Churn khác cardinality tức thời

**Cardinality tức thời** là số series đang hoạt động, trong khi **series churn** là số series mới xuất hiện rồi biến mất qua thời gian. Ví dụ mỗi giờ có 20 pod được thay và mỗi pod tạo hàng trăm metric series, backend có thể phải xử lý nhiều series mới dù tại một thời điểm chỉ có vài pod.

Để giám sát, đo thêm `active series`, `new series/hour`, số label value khác nhau và số series theo từng metric; trong ARMS/Prometheus-managed backend, dùng dashboard hoặc API/thống kê được sản phẩm hỗ trợ. Không chỉ nhìn CPU của application pod để kết luận cardinality an toàn.

### 7.2. Chuẩn hóa đường dẫn trong Java/Spring Boot

**Không nên dùng URL thực với ID động làm nhãn metric:**

```text
route=/api/orders/712839
route=/api/orders/712840
route=/api/orders/712841
```

**Nên sử dụng route template:**

```text
route=/api/orders/{orderId}
method=GET
status_class=2xx
```

Với Spring Boot/Micrometer, ưu tiên instrumentation HTTP server chuẩn của framework, nơi có thể cung cấp **URI template** và các low-cardinality tags theo phiên bản instrumentation. Đọc lại dữ liệu export thực tế để xác nhận: middleware tự viết hoặc reverse proxy có thể vô tình ghi nguyên URL. Không đưa query string chứa token hoặc dữ liệu cá nhân vào nhãn.

### 7.3. Ví dụ Micrometer: nhãn hữu hạn

Đoạn Java dưới đây minh họa cách chọn nhãn từ tập giá trị đã định nghĩa:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class CheckoutMetrics {
    private final MeterRegistry registry;

    public CheckoutMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void record(String outcome, String region) {
        // Giá trị nhãn phải được chuẩn hóa trước khi gọi method này.
        String safeOutcome = "success".equals(outcome) ? "success" : "failure";
        String safeRegion = switch (region) {
            case "ap-southeast-1" -> "ap-southeast-1";
            case "cn-hangzhou" -> "cn-hangzhou";
            default -> "other";
        };

        Counter.builder("checkout.events")
            .tag("outcome", safeOutcome)
            .tag("region", safeRegion)
            .register(registry)
            .increment();
    }
}
```

`MeterRegistry` thường là bean được framework cung cấp; code này chỉ là phần minh họa logic và cần đặt trong service được Spring quản lý khi áp dụng. Giá trị `region` chỉ minh họa allowlist, phải thay bằng vùng triển khai thực tế. Với ứng dụng dùng JDK thấp hơn mức hỗ trợ `switch` expression, cần viết theo cú pháp Java tương thích.

**Anti-pattern cần tránh:**

```java
// Mỗi orderId có thể tạo một time series riêng: KHÔNG NÊN.
Counter.builder("checkout.events")
    .tag("order_id", orderId)
    .register(registry)
    .increment();
```

`order_id` nên xuất hiện trong **log có cấu trúc hoặc trace attributes** đã được kiểm soát quyền truy cập nếu cần điều tra một đơn hàng cụ thể. Một metric về giao dịch có thể chỉ cần nhãn `outcome`, `payment_method` (allowlist nhỏ), `region` và tên operation chuẩn hóa.

### 7.4. Histogram làm cardinality phình thêm

Một request duration histogram có nhiều bucket và các series bổ sung (ví dụ `*_bucket`, `*_sum`, `*_count` trong cách xuất Prometheus classic histogram). Nếu có `B` bucket và một tổ hợp nhãn, số series có thể xấp xỉ `B + 2` cho metric histogram đó. Vì vậy một nhãn high-cardinality trên histogram có thể đắt hơn nhiều so với một counter đơn giản.

Các backend có cách lưu native/exponential histogram khác nhau, nên không áp công thức classic histogram cho mọi hệ thống. Khi thay đổi bucket, SLO histogram hoặc exemplars, cần kiểm chứng cả độ chính xác phân vị và số lượng series phát sinh.

## 8. Giảm cardinality mà vẫn giữ khả năng điều tra

| Vấn đề | Phương án nên áp dụng | Trade-off |
| --- | --- | --- |
| Metric gắn `user_id`/`order_id` | Bỏ khỏi metric; lưu trong log/trace theo quyền | Truy vấn theo ID phải chuyển sang log/tracing |
| URL path có ID động | Dùng route template (`/orders/{id}`) | Mất độ chi tiết từng ID trong metric |
| Pod name thay liên tục | Tổng hợp theo deployment/service khi giám sát SLO; giữ per-pod ở dashboard chuyên dụng có TTL phù hợp | Giảm khả năng phân tích lịch sử từng pod qua metric tổng hợp |
| Error message dài thành label | Gắn `error_type`/mã lỗi có tập giá trị hữu hạn | Cần tra log để xem thông điệp cụ thể |
| Histogram quá nhiều bucket | Chọn bucket khớp ngưỡng SLO và phân phối thực tế | Độ phân giải giảm ở vùng không được ưu tiên |
| Metrics trùng lặp từ agent và app | Xác định owner và loại bỏ series không có người dùng | Có thể cần đổi dashboard/alert đang phụ thuộc metric cũ |
| Dynamic labels do SDK mới thêm | Thiết lập policy giới hạn label value và dashboard kiểm tra cardinality sau rollout | Cần giám sát để không bỏ nhãn hữu ích |

Trong OpenTelemetry, phân biệt **resource attributes**, **span attributes** và **metric attributes**: `service.instance.id` hoặc `trace_id` có thể hữu ích cho trace/log nhưng thường rất tốn khi trở thành nhãn gắn vào mọi metric. Một số backend tự biến một phần resource attributes thành metric labels. Cần xác nhận pipeline chuyển đổi thực tế thay vì nghĩ mọi thuộc tính đều miễn phí.

Không nên chỉ đặt một giới hạn thô như “tối đa 1.000 nhãn” rồi bỏ qua: rủi ro chủ yếu nằm ở **số tổ hợp giá trị**, chứ không chỉ số lượng tên nhãn. Một metric có 3 nhãn nhưng mỗi nhãn có 100.000 giá trị có thể tạo cardinality lớn hơn nhiều so với 10 nhãn chỉ có 2 giá trị mỗi nhãn.

## 9. Tối ưu SLS logs: index, retention và volume

Trong Simple Log Service (SLS), chi phí của Logstore có thể phụ thuộc vào loại Logstore, billing mode, dung lượng ingest, index, lưu trữ, truy vấn và các tính năng khác. **Lọc log trước khi gửi vào SLS** có thể làm giảm dữ liệu đầu vào; giảm index giúp hạn chế dữ liệu cần lập chỉ mục; rút ngắn retention giúp giảm lượng log lưu dài hạn. Mỗi biện pháp tác động lên một phần chi phí khác nhau.

### 9.1. Chỉ index những trường thực sự cần

Với log JSON của `order-api`, ta thường truy vấn theo `service`, `level`, `route`, `status_code`, `latency_ms` và `trace_id`. Nên khai báo field index phù hợp: `status_code` kiểu số nguyên, `latency_ms` kiểu số thực, `trace_id` kiểu text; chỉ bật SQL Analytics cho những field thực sự dùng trong `SELECT`/`GROUP BY` theo cấu hình Logstore tương ứng.

Không nên bật index rộng cho toàn bộ payload request, message dài hoặc ID nhạy cảm mà không có yêu cầu tra cứu. Index có thể làm chi phí và độ phức tạp quản lý tăng lên. Sau khi đổi index, nhớ rằng **index mới có thể chỉ áp dụng cho log mới**, dữ liệu lịch sử có thể cần reindex nếu muốn truy vấn theo cấu hình mới. Cần đo cả khả năng tìm kiếm và chi phí sau khi đổi.

### 9.2. Retention theo giá trị vận hành

| Loại log | Retention minh họa | Yêu cầu cần kiểm tra |
| --- | --- | --- |
| DEBUG cho thử nghiệm | 1–3 ngày | Có cần giữ sau khi lab kết thúc? |
| INFO ứng dụng thông thường | 7–30 ngày | Khoảng thời gian thường điều tra sự cố là bao lâu? |
| Log lỗi production | 30–90 ngày | Cần so sánh lỗi sau triển khai và theo chu kỳ kinh doanh nào? |
| Audit/security log | Theo chính sách pháp lý và kiểm toán của tổ chức | Có cần lưu bản sao, kiểm soát quyền và bảo toàn bằng chứng? |

Giá trị trên là ví dụ thiết kế, không phải quy định pháp lý hoặc SLA chính thức. Một số luồng audit phải giữ đầy đủ và lâu hơn; quyết định cần được chủ sở hữu hệ thống, an ninh và pháp chế phê duyệt nếu có yêu cầu tương ứng.

Thay đổi **time range của truy vấn** từ 15 phút sang 7 ngày không làm thay đổi retention của Logstore. Ngược lại, giảm retention có thể khiến dữ liệu cũ bị loại bỏ và không thể lấy lại bằng cách tăng retention sau đó. Trước khi giảm TTL, xác định nhu cầu điều tra lịch sử và bản sao sang OSS hoặc kho lưu trữ dài hạn nếu phù hợp.

### 9.3. Giảm dữ liệu ở đúng chỗ

Giả sử pipeline `application → collector → SLS`:

- **Giảm tại ứng dụng:** không tạo log DEBUG vô ích, giới hạn kích thước payload; giảm CPU ứng dụng, network và ingest.
- **Giảm tại collector:** lọc/sampling theo event type, redact dữ liệu nhạy cảm trước khi truyền; giảm network/backend ingest nhưng collector vẫn tiêu thụ compute.
- **Giảm sau ingest bằng truy vấn hoặc dashboard:** giảm công sức xem log, **không nhất thiết giảm dung lượng log đã lưu hoặc phí ingest**.
- **Giảm retention/lựa chọn storage tier:** giảm chi phí lưu lâu dài theo tính năng/billing mode; không thể khôi phục sự kiện đã hết hạn.

Với dữ liệu phân tích lâu dài, xem xét lưu bản sao xuống OSS theo cơ chế shipping/export phù hợp. Chi phí OSS, network, truy vấn sau lưu trữ và yêu cầu bảo mật vẫn tồn tại; không mặc nhiên coi lưu trữ lạnh là miễn phí.

## 10. Tối ưu metrics trong ARMS và CloudMonitor

Tùy kiến trúc, ứng dụng có thể sử dụng ARMS Application Monitoring, ARMS Managed Service for Prometheus, CloudMonitor và các thành phần OpenTelemetry/Micrometer khác nhau. Mỗi sản phẩm có **cách tính phí, đơn vị metric và khả năng cấu hình sampling/retention riêng**. Quy tắc thiết kế chung là:

1. Tách nhóm metrics **phục vụ SLO và cảnh báo** (request rate, error rate, latency, saturation) khỏi metrics debugging chỉ dùng ngắn hạn.
2. Ưu tiên counter, gauge và histogram với **low-cardinality labels** thay vì event-level metrics gắn ID động.
3. Chọn tần suất scrape/collection phù hợp: tăng khoảng cách lấy mẫu làm giảm số datapoint nhưng có thể che spike ngắn; không thay đổi tùy tiện metrics dùng cho alert quan trọng.
4. Dùng `service`, `environment`, `region`, `operation`/`route` làm nhãn ổn định khi thật sự cần so sánh; kiểm tra nhãn `pod`, `node`, `instance_id` có dùng trong dashboard/alert nào.
5. Kiểm kê metric trùng lặp: app instrumentation, sidecar, gateway và exporter có thể xuất cùng một đại lượng với tên khác nhau.
6. Quan sát `active time series`, tốc độ tạo series, số sample ingest và chi phí thực tế theo metric/namespace/product nếu backend hỗ trợ.

**Cảnh báo về downsampling:** lấy trung bình CPU trong 5 phút có thể hữu ích cho capacity planning nhưng có thể che burst kéo dài 30 giây. Với request latency, trung bình các p95 từng phút **không tạo ra p95 chính xác của cả giờ**; muốn aggregate đúng hơn cần histogram/distribution hoặc dữ liệu thô phù hợp. Không xây SLO từ các bản tổng hợp không bảo toàn ý nghĩa thống kê.

## 11. Mô hình chi phí quan sát và ví dụ số liệu

Một mô hình lập kế hoạch đơn giản là tách chi phí quan sát thành:

\[
C_{total} = C_{logs} + C_{traces} + C_{metrics} + C_{compute} + C_{network} + C_{other}
\]

Trong đó các hạng mục có thể do nhiều sản phẩm tính phí: SLS Logstore, ARMS, CloudMonitor, ECS/ACK chạy collector, OSS lưu lâu dài, băng thông và dashboard/alert tùy loại. Không được cộng cùng một khoản hai lần nếu billing mode đã bao gồm một hạng mục.

### 11.1. Ví dụ giảm lượng log

Giả sử `order-api` tạo 100 GB log/ngày gồm:

- `DEBUG`: 20 GB/ngày.
- `INFO` request thành công: 70 GB/ngày.
- `WARN/ERROR/AUDIT` quan trọng: 10 GB/ngày.

Nhóm tắt DEBUG ở production, chỉ giữ 20% log INFO request thành công và giữ toàn bộ nhóm quan trọng. Lượng ingest ước tính mới:

\[
0 + (70 \times 0{,}20) + 10 = 24\ \text{GB/ngày}
\]

Lượng log đi vào backend giảm khoảng `76%` trong ví dụ. Với retention 30 ngày và lưu lượng ổn định, dung lượng log **thô** trong cửa sổ ước khoảng `24 × 30 = 720 GB`, so với `100 × 30 = 3.000 GB` trước tối ưu. Đây chỉ là phép tính logic: thực tế còn compression, index, storage tier, overhead, phí truy vấn, collector và phương pháp billing; **không suy ra hóa đơn giảm đúng 76%**.

Nếu có những sự kiện INFO quan trọng về nghiệp vụ, phải chuyển chúng sang nhóm giữ đầy đủ trước khi áp chính sách trên. Dùng metric request counter không lấy mẫu để biết số lượng giao dịch thực và audit log theo chính sách riêng.

### 11.2. Ví dụ giảm traces

Giả sử hệ thống có `2.000.000 request/ngày`, mỗi request tạo trung bình 12 span, dung lượng xuất 1,5 KB/span trước overhead. Nếu giữ tất cả:

\[
2.000.000 \times 12 \times 1{,}5\ \text{KB} = 36.000.000\ \text{KB/ngày}
\]

Tức khoảng 36 GB/ngày nếu quy đổi 1 GB = 1.000.000 KB (đơn vị thập phân). Head sampling 10% có thể giảm dữ liệu trace xuất từ SDK về xấp xỉ 3,6 GB/ngày **nếu mỗi request có số span và kích thước tương đương nhau**. Tail sampling giữ thêm lỗi/chậm có thể tăng tỷ lệ giữ; chi phí CPU/buffer collector và lưu lượng truyền trước điểm quyết định vẫn cần tính riêng.

### 11.3. Công thức dự báo đơn giản

| Đầu vào | Ký hiệu | Cách đo |
| --- | --- | --- |
| Request mỗi ngày | `R` | Request counter/gateway không lấy mẫu |
| Span trung bình/request | `S` | Trên các trace đủ span, tách theo route |
| Kích thước trung bình/span | `B` | Bytes export hoặc telemetry backend |
| Tỷ lệ trace giữ | `p` | Số trace giữ / số trace đến điểm quyết định |
| Log ingest/ngày | `L` | SLS ingestion metric/billing |
| Retention ngày | `D` | Chính sách Logstore/trace backend |
| Active time series | `T` | Metric backend thống kê cardinality |

Ước lượng trace bytes khi head sampling nhất quán `≈ R × S × B × p`. Ước lượng log raw lưu ổn định `≈ L × D`. Metrics còn phụ thuộc `T`, scrape interval, histogram, nhãn và cách backend tính phí. Các biểu thức chỉ hỗ trợ **so sánh phương án**; để có chi phí bằng tiền cần áp đúng đơn giá, quota miễn phí, billing mode và giá theo region đang sử dụng.

## 12. Quy trình tối ưu có thể kiểm chứng

Thay đổi sampling và cardinality là một thay đổi về **khả năng phát hiện/điều tra**, nên đo baseline rồi kiểm tra hậu quả trước khi mở rộng áp dụng.

1. **Lập inventory:** liệt kê Project/Logstore SLS, ARMS/CloudMonitor workspace, exporters, collector, dashboards, alert và owner. Ghi nhãn metric có cardinality cao.
2. **Đo baseline ít nhất một chu kỳ tải phù hợp:** log ingest GB/ngày, index/storage, trace count/span count, active series, p95 query latency, alert coverage và chi phí hóa đơn thực tế. Ghi cả đỉnh tải.
3. **Xác định dữ liệu bắt buộc:** SLO signals, exception, security/audit và log giao dịch có yêu cầu giữ; đánh dấu các luồng không được sampling.
4. **Đề xuất thay đổi nhỏ:** ví dụ bỏ `order_id` khỏi metric, đổi `/orders/123` thành `/orders/{id}`, tắt DEBUG, giữ 20% INFO lặp và 100% ERROR.
5. **Triển khai staging hoặc canary:** quan sát trace continuity, error count, dashboards, cảnh báo và độ chính xác log query. Giữ cấu hình cũ để rollback.
6. **So sánh trước/sau theo cùng điều kiện:** bình thường hóa theo request hoặc traffic để tránh kết luận tiết kiệm giả do ngày hôm đó ít request.
7. **Đánh giá rủi ro:** lỗi hiếm có còn trace hay log? SLO có đủ dữ liệu? Audit có mất event? Truy vấn lịch sử có bị ảnh hưởng bởi TTL/index?
8. **Phát hành có kiểm soát:** ghi phiên bản cấu hình, tỷ lệ sampling, phạm vi áp dụng, thời điểm đổi và chủ sở hữu. Theo dõi 24–72 giờ hoặc một chu kỳ tương ứng hệ thống.

### KPI đánh giá hiệu quả

| KPI | Công thức/đơn vị | Cách diễn giải |
| --- | --- | --- |
| Log bytes/request | Ingest bytes / số request | So sánh sau khi chuẩn hóa theo traffic |
| Spans/request lưu trữ | Stored spans / request | Theo dõi lượng trace giữ theo chính sách |
| Trace retention rate | Traces giữ / traces đủ điều kiện tại điểm sampler | Phân biệt root trace và span count |
| Active time series | Số series đang hoạt động | Chỉ số trực tiếp của cardinality metric |
| Series churn | Series mới / giờ | Phát hiện pod/label biến động liên tục |
| Cost / 1 triệu requests | Chi phí quan sát liên quan / requests × 1.000.000 | So sánh các phiên bản ứng dụng/tỷ lệ sampling |
| Alert detection coverage | Tỷ lệ tình huống kiểm thử được alert phát hiện | Không hy sinh phát hiện lỗi để giảm chi phí |
| Investigation coverage | Tỷ lệ lỗi kiểm thử có đủ log/trace/metric để xác định nguyên nhân | Kiểm chứng giá trị quan sát sau tối ưu |

**Không đánh giá thành công chỉ bằng giảm GB.** Một dashboard rẻ hơn nhưng mất cảnh báo lỗi hoặc trace của request thanh toán có thể khiến tổng chi phí vận hành và rủi ro tăng.

## 13. Thực hành với Spring Boot, ACK, ARMS và SLS

**Mục tiêu lab:** tạo benchmark quan sát nhỏ, tái hiện hiện tượng high-cardinality, áp head sampling hoặc tail sampling theo thiết kế, giảm log INFO và so sánh metric chất lượng với dữ liệu trước thay đổi.

### 13.1. Thiết lập môi trường

1. Chọn một dịch vụ test `order-api` trên ECS hoặc deployment ACK, cô lập khỏi nghiệp vụ thật.
2. Bật Micrometer/Spring Boot Actuator metrics theo cấu hình hiện hành, đưa về backend metrics mà nhóm sử dụng (ARMS/CloudMonitor/managed Prometheus khi phù hợp).
3. Bật OpenTelemetry/ARMS tracing, bảo đảm `service.name`, `deployment.environment` và `traceparent` được truyền giữa ít nhất hai service.
4. Gửi structured logs vào một Standard Logstore của SLS cho lab, index các trường cần truy vấn (`service`, `level`, `route`, `status_code`, `trace_id`, `latency_ms`). Đặt retention ngắn phù hợp và không chứa dữ liệu người dùng thật.
5. Ghi lại region, loại ECS/pod, số replica, agent/collector version và phương pháp billing; đây là điều kiện để so sánh kết quả.

### 13.2. Đo baseline

Phát tải có kiểm soát với ba loại request: `GET /orders/{id}` thành công, một số request lỗi 500 giả lập và một số request chậm hơn 1.000 ms. Chỉ thực hiện trên môi trường được phép kiểm thử. Ghi **request count từ gateway hoặc metric không sampling** làm số gốc.

Lấy các thông số:

```text
Baseline window:                 <15–60 phút, số đo thực>
Requests total:                  <...>
HTTP 5xx:                        <...>
P95/p99 latency:                 <...>
SLS ingest bytes:                <...>
SLS indexed bytes / storage:     <... nếu có>
Trace count / span count:        <...>
Metric active series:            <...>
New series per hour:             <...>
Collector CPU/RAM:               <...>
Chi phí quan sát tương ứng:      <... theo nguồn hóa đơn hiện có>
```

### 13.3. Thử nghiệm cardinality

Trong nhánh lab riêng, tạo một metric có nhãn `order_id` ngẫu nhiên và quan sát số series tăng. Sau đó thay bằng nhãn `route=/api/orders/{id}` và `outcome` có giá trị cố định. Kiểm tra số active series/churn sau cùng khoảng thời gian và traffic. **Không đẩy metric high-cardinality thử nghiệm vào hệ thống production**, vì backend có thể phải xử lý thêm rất nhiều series và phát sinh phí.

### 13.4. Thử nghiệm sampling traces

Chọn **một trong hai thí nghiệm độc lập**:

- **Head sampling 10%:** dùng Java agent `parentbased_traceidratio`. Phát cùng số request, đếm trace được giữ và xác nhận một số trace lỗi hiếm có thể không xuất hiện. Kiểm tra metrics error rate không thay đổi.
- **Tail sampling:** cấu hình collector để nhận đủ span trước quyết định, giữ trace lỗi hoặc chậm và lấy mẫu nền 10%. Kiểm tra trace-affinity, bộ nhớ collector, trễ xuất trace và khả năng giữ đủ spans của một trace.

Không kết hợp head 10% trước tail sampler rồi tuyên bố tail sampler giữ được 100% mọi trace lỗi. Phải báo cáo tỷ lệ trace thực sự đến điểm quyết định và tỷ lệ lưu cuối cùng.

### 13.5. Thử nghiệm log sampling và retention

Giữ đầy đủ lỗi/audit, tắt DEBUG và giảm INFO request thành công (ví dụ 20%) tại ứng dụng/collector trước SLS. Sau đó so sánh số log theo `level`, lượng ingest, bộ lọc `trace_id`, thời gian điều tra và alert. Thay TTL chỉ trong lab không chứa dữ liệu cần giữ, ghi nhận khả năng truy vấn log cũ; không rút ngắn TTL của Logstore production khi chưa có phê duyệt phù hợp.

### 13.6. Tiêu chí nghiệm thu

Bài thực hành đạt khi:

- Request counter và error rate từ metrics vẫn phản ánh đúng lưu lượng thử nghiệm trong sai số đo được.
- Số series giảm rõ rệt sau khi bỏ dynamic label; route template và outcome vẫn đủ dùng cho dashboard.
- Tỷ lệ sample traces/log phù hợp chính sách, được đo tại đúng vị trí trong pipeline.
- Có ít nhất một request lỗi được điều tra từ metrics → log → trace (nếu trace được giữ) và ghi rõ giới hạn khi trace không được giữ.
- Báo cáo được mức ingest, retention, số series và ước lượng chi phí trước/sau; có kế hoạch rollback.

## 14. Tình huống vận hành thường gặp

| Triệu chứng | Giả thuyết | Hướng điều tra |
| --- | --- | --- |
| Chi phí metrics tăng sau phiên bản mới | Thêm nhãn động hoặc histogram bucket, series churn lớn | So sánh tên metric, label values và active series trước/sau deploy |
| Trace của request lỗi không tồn tại | Head sampling đã bỏ trace hoặc mất context | Kiểm tra sampler ở entrypoint, `traceparent` và đường đi Collector |
| Bật tail sampling nhưng collector OOM | Buffer quá lớn hoặc không đủ tài nguyên | Đo traces/s, spans/trace, `decision_wait`, `num_traces`, memory limiter và áp lực exporter |
| Error rate từ trace cao hơn từ gateway | Giữ 100% lỗi và chỉ 10% thành công gây bias | Dùng request counters không sampling để đo tỷ lệ thực |
| SLS giảm log count sau rollout | Thay log level/sampling hoặc collector lỗi | Đối chiếu tỷ lệ sampling, ingestion metrics và lỗi xuất log |
| Log vẫn tăng phí dù dashboard ít dữ liệu | Giảm truy vấn nhưng không giảm ingest/retention/index | Xem lại vị trí lọc trong pipeline và billing mode |
| Metric route quá nhiều giá trị | Ghi raw URL hoặc query string | Chuẩn hóa path template; kiểm tra SDK/agent và gateway |
| P95 sau giảm scrape interval trông tốt bất thường | Downsampling che spike hoặc tính percentile sai | So sánh histogram/rate tại độ phân giải phù hợp với SLO |
| Không mở được trace từ log có `trace_id` | Trace không được sample hoặc retention đã hết | Dùng logs/metrics dự phòng, xem tỷ lệ sampler và thời hạn lưu |

## 15. Câu hỏi tự kiểm tra

1. Vì sao head sampling 5% có thể làm nhóm bỏ lỡ một lỗi rất hiếm? Tail sampling giải quyết được điều gì và có thêm chi phí ở đâu?
2. Một hệ thống giữ 100% trace lỗi và 10% trace thành công. Có thể lấy số trace lỗi chia tổng trace đã lưu để tính tỷ lệ lỗi HTTP không? Hãy giải thích sai lệch.
3. `route=/api/orders/123` và `route=/api/orders/{id}` khác nhau thế nào về cardinality? Vì sao sự khác biệt quan trọng hơn trên histogram?
4. Tại sao không nên gắn `trace_id`, `order_id` và `email` vào mọi metric, dù những thông tin này hữu ích khi tìm một sự cố riêng lẻ?
5. Trong pipeline log → collector → SLS, lọc INFO ở bước nào mới có thể giảm trực tiếp lượng log ingest vào SLS?
6. Nếu tăng khoảng cách scrape từ 15 giây lên 5 phút, loại cảnh báo hoặc SLO nào có thể bị ảnh hưởng?
7. Tại sao giảm retention SLS từ 90 ngày xuống 7 ngày là thay đổi có rủi ro và cần đánh giá yêu cầu audit?
8. Khi ARMS hoặc managed Prometheus tăng chi phí nhưng traffic HTTP vẫn ổn định, bạn cần tìm những metric nào về cardinality và churn?
9. Số request tăng 2 lần và log ingest tăng 1,5 lần. Vì sao cần so sánh **log bytes/request** bên cạnh tổng GB/ngày?
10. Hãy đề xuất chính sách metrics, logs và tracing cho dịch vụ thanh toán có yêu cầu kiểm toán, latency thấp và lỗi hiếm nhưng quan trọng.

## 16. Tài liệu đọc tiếp

- [Alibaba Cloud Simple Log Service](https://www.alibabacloud.com/help/en/sls/): quản lý Logstore, index, retention và phương thức tính phí theo cấu hình đang sử dụng.
- [Alibaba Cloud Application Real-Time Monitoring Service](https://www.alibabacloud.com/help/en/arms/): application monitoring, tracing, managed Prometheus và chính sách đo lường/chi phí có liên quan.
- [Alibaba Cloud CloudMonitor](https://www.alibabacloud.com/help/en/cloudmonitor/): metrics hạ tầng, cảnh báo và lựa chọn thu thập theo dịch vụ.
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/): khái niệm head sampling, parent-based sampling và lựa chọn sampler.
- [OpenTelemetry Collector — Tail Sampling Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor): cấu hình policy, giới hạn bộ nhớ và điều kiện dùng tail sampling.
- [Micrometer Documentation](https://docs.micrometer.io/micrometer/reference/): meter, histogram, tags và hướng dẫn giảm cardinality ở ứng dụng Java.

**Điểm cần ghi nhớ:** Tối ưu observability hiệu quả bắt đầu từ việc xác định câu hỏi vận hành và dữ liệu cần bảo toàn. Giữ metrics nền đủ chính xác để phát hiện sự cố, lựa chọn logs/traces có giá trị chẩn đoán, giới hạn nhãn metric có cardinality cao và kiểm soát ingestion, index, retention trên Alibaba Cloud. Mọi quyết định giảm dữ liệu cần được kiểm chứng bằng cả **chi phí trước/sau** lẫn **khả năng phát hiện và điều tra lỗi**.

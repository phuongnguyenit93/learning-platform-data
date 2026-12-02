# Kết hợp metrics, logs, traces và kiểm thử tổng hợp để phát hiện sự cố

> **Chương:** Phát hiện sự cố — **module:** DEVOPS_INCIDENT_MANAGEMENT. Bài này tập trung vào cách kết hợp dữ liệu quan sát để phát hiện sớm lỗi dịch vụ, xác định phạm vi ảnh hưởng và cung cấp bằng chứng cho Incident Command, điều tra, giảm thiểu và xác nhận khôi phục.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài học, bạn có thể:

1. Phân biệt **metrics**, **logs**, **distributed traces** và **synthetic monitoring** theo câu hỏi mà mỗi nguồn trả lời, điểm mạnh và giới hạn.
2. Thiết kế tối thiểu một lớp quan sát từ hành trình người dùng đến tài nguyên nền tảng; liên kết các tín hiệu với service, môi trường, phiên bản và trace ID.
3. Xây dựng chiến lược cảnh báo tập trung vào triệu chứng và tác động của người dùng, đồng thời phát hiện mất dữ liệu giám sát.
4. Thực hiện một quy trình triage thực hành: từ cảnh báo đến metric phân nhóm, log liên quan, trace gây chậm/lỗi và bằng chứng synthetic.
5. Dùng các tín hiệu quan sát để phân cấp sự cố, phối hợp vai trò, truyền thông, giảm thiểu, xác nhận khôi phục và cập nhật runbook, postmortem.

## 2. Vì sao cần nhiều nguồn quan sát?

Một API có thể luôn trả HTTP 200 nhưng kết quả trả về sai; CPU có thể bình thường trong khi hàng đợi nghiệp vụ không xử lý; tracing có thể thiếu những yêu cầu lỗi do sampling; một synthetic probe có thể qua được vì chỉ gọi `/health` dù người dùng thật không thể thanh toán. Không có một loại telemetry đơn lẻ nào trả lời đầy đủ cả ba câu hỏi:

- **Có người dùng đang bị ảnh hưởng không, và ảnh hưởng đến mức nào?**
- **Thành phần hoặc tương tác nào đang gây triệu chứng?**
- **Biện pháp đã khôi phục trải nghiệm thực tế hay chưa?**

| Nguồn | Câu hỏi chính | Hình thức dữ liệu | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- | --- |
| **Metrics** | *Bao nhiêu? Từ bao giờ? Xu hướng thế nào?* | Chuỗi thời gian đếm, tỷ lệ, phân bố độ trễ, mức sử dụng | Tổng hợp nhanh, phù hợp dashboard, SLI/SLO và cảnh báo | Thiếu chi tiết từng yêu cầu; nhãn có cardinality lớn gây chi phí và giảm hiệu năng |
| **Logs** | *Sự kiện nào xảy ra, hệ thống đã quyết định gì?* | Bản ghi sự kiện có timestamp, mức độ, trường ngữ cảnh | Giải thích lỗi, thay đổi trạng thái, quyết định nghiệp vụ | Lượng lớn, thiếu nhất quán, có thể trễ hoặc thất lạc; chữ `ERROR` không luôn tương đương lỗi người dùng |
| **Traces** | *Một thao tác đi qua các thành phần ra sao?* | Chuỗi span cùng trace context, mốc thời gian và thuộc tính | Tìm dependency chậm/lỗi, truy vết đường đi và chi phí từng bước | Sampling làm thiếu trace; cần truyền context xuyên async/network; span lỗi không chứng minh được quy mô ảnh hưởng |
| **Synthetic tests** | *Từ một điểm bên ngoài, hành trình thiết yếu có thực sự chạy được không?* | Kết quả probe, ảnh chụp/kiểm tra nội dung, độ trễ từng bước | Phát hiện lỗi ngay cả khi ít người dùng thật; kiểm thử ngoài vào | Chỉ bao phủ kịch bản và điểm đo được chọn; môi trường kiểm thử có thể khác người dùng thật |

**Cách phối hợp hợp lý:** dùng metrics và SLI để xác nhận mức độ, logs và traces để điều tra, synthetic để chứng minh chức năng từ ngoài vào và kiểm tra khi lưu lượng thật ít. Với một số hệ thống, cần bổ sung **real user monitoring (RUM)** hoặc **domain events** vì synthetic không thấy đủ mọi thiết bị và metrics HTTP không phản ánh thành công nghiệp vụ.

### 2.1. Ba góc nhìn khác nhau

- **White-box:** đo bên trong dịch vụ bằng metrics, logs, traces; trả lời vì sao hệ thống hoạt động như vậy.
- **Black-box:** synthetic mô phỏng người sử dụng hoặc đối tác gọi hệ thống từ ngoài; trả lời có truy cập và hoàn thành hành trình được không.
- **Business outcome:** kết quả nghiệp vụ như đơn hàng được xác nhận, dữ liệu được cập nhật; trả lời hành động có thực sự thành công.

Có thể thấy CPU thấp, request HTTP thành công và synthetic `GET /health` xanh trong lúc người dùng bị treo ở bước xác nhận đơn. Vì vậy, định nghĩa thành công phải gắn với **hành trình người dùng**, không chỉ tình trạng container.

## 3. Kiến trúc kết hợp bốn tín hiệu

```mermaid
flowchart TB
    U[Người dùng thật] --> GW[Gateway / frontend]
    S[Synthetic từ các điểm đo] --> GW
    GW --> A[Dịch vụ ứng dụng]
    A --> B[Database / queue / dependency]

    GW --> T[Instrumentation]
    A --> T
    B --> T
    S --> P[Kết quả probe]

    T --> M[Metrics / SLI]
    T --> L[Logs có cấu trúc]
    T --> R[Distributed traces]
    P --> M
    M --> AL[Cảnh báo theo triệu chứng / SLO]
    AL --> IC[Người trực / Incident Command]
    IC --> D[Dashboard: xác nhận tác động]
    D --> L
    D --> R
    IC --> REC[Giảm thiểu và xác nhận khôi phục]
    P --> REC
    M --> REC
```

Các luồng có thể được thu thập qua collector (chẳng hạn OpenTelemetry Collector), rồi chuyển tới hệ thống metric, log và trace phù hợp. **Collector không tự bảo đảm tương quan:** ứng dụng vẫn phải phát thuộc tính chung, sử dụng đồng hồ được đồng bộ và truyền trace context qua ranh giới dịch vụ.

Một quy ước tối thiểu nên được thống nhất cho tất cả nhóm:

| Trường | Ý nghĩa | Ví dụ | Hướng dẫn |
| --- | --- | --- | --- |
| `service.name` | Dịch vụ phát sinh tín hiệu | `checkout-api` | Ổn định theo tên dịch vụ |
| `deployment.environment` | Môi trường | `production` | Không gộp staging với production |
| `service.version` | Phiên bản phát hành | `2026.12.1` | Giúp đối chiếu lỗi sau deploy |
| `region` hoặc `availability_zone` | Vùng ảnh hưởng | `ap-southeast-1` | Chỉ dùng vùng có ý nghĩa |
| `http.route` | Route đã chuẩn hóa | `/orders/{id}` | Tránh URL chứa ID cụ thể trong metric |
| `trace_id` / `span_id` | Tương quan theo một thao tác | ID ngẫu nhiên hợp lệ | Phù hợp logs và traces; **không dùng** làm label metric |

Các tên `service.name`, `deployment.environment` và `http.route` theo quy ước ngữ nghĩa thường gặp trong OpenTelemetry; hệ thống có thể dùng tên khác nếu được chuẩn hóa đồng nhất. **PII, token, mật khẩu, thông tin thẻ và nội dung nhạy cảm không được đưa vào thuộc tính quan sát chung.**

## 4. Metrics: phát hiện quy mô, tốc độ và xu hướng

### 4.1. Bắt đầu từ triệu chứng, sau đó đến nguyên nhân

Với dịch vụ xử lý yêu cầu, bộ chỉ số **RED** là:

- **Rate:** lượng yêu cầu hoặc thao tác nghiệp vụ theo thời gian.
- **Errors:** số và tỷ lệ thao tác không đạt điều kiện thành công.
- **Duration:** phân bố độ trễ, ví dụ p50/p95/p99 hoặc tỷ lệ vượt ngưỡng.

Với tài nguyên như CPU, bộ kết nối hay hàng đợi, bộ **USE** giúp điều tra:

- **Utilization:** tài nguyên đang được sử dụng bao nhiêu?
- **Saturation:** lượng công việc phải chờ hoặc đã vượt ngưỡng năng lực?
- **Errors:** lỗi từ chính tài nguyên đó.

RED phản ánh điều người dùng trải nghiệm tốt hơn CPU/RAM, nhưng nếu nhiệm vụ cần kết quả đúng nghiệp vụ, cần thêm metric về **thao tác logic thành công** và **độ mới, tính đầy đủ** của dữ liệu.

Ví dụ: thanh toán có thể trả HTTP 202 (đã nhận xử lý), song đơn hàng chỉ thành công khi callback được xác nhận và không tạo charge trùng. SLI giao dịch phải đo kết quả cuối cùng, không lấy HTTP 202 làm bằng chứng hoàn tất.

### 4.2. Metric nên dùng loại nào?

| Loại | Ví dụ | Khi nào dùng |
| --- | --- | --- |
| **Counter** | `http_requests_total`, `checkout_completed_total` | Tổng số sự kiện tăng dần; dùng `rate()` hoặc `increase()` để đo tốc độ |
| **Histogram** | `http_request_duration_seconds_bucket` | Phân bố độ trễ; có thể tính tỷ lệ dưới ngưỡng hoặc percentile xấp xỉ |
| **Gauge** | `queue_oldest_message_age_seconds`, `inflight_requests` | Giá trị có thể tăng/giảm tại thời điểm đo |
| **SLI nghiệp vụ** | `checkout_attempts_total{result="good|bad"}` | Tỷ lệ một hành trình logic đáp ứng yêu cầu |

Một tên metric chỉ có ý nghĩa nếu có **định nghĩa tử số, mẫu số, đơn vị và điểm ghi nhận**. Counter thanh toán cần quy tắc khử trùng lặp, xử lý retry, timeout, trạng thái pending quá hạn; nếu không một thao tác bị đếm nhiều lần.

### 4.3. Ví dụ PromQL

Giả sử ứng dụng có counter `checkout_attempts_total`, mỗi lần checkout hợp lệ được ghi đúng một kết quả cuối cùng; trường `result` bằng `good` hoặc `bad`. Đây là quy ước **minh họa**, không phải metric mặc định sẵn có.

```promql
# Tỷ lệ checkout không đạt trong 5 phút
sum(rate(checkout_attempts_total{result="bad"}[5m]))
/
sum(rate(checkout_attempts_total[5m]))
```

```promql
# Tỷ lệ không đạt theo region để tìm vùng bị ảnh hưởng
sum by (region) (rate(checkout_attempts_total{result="bad"}[5m]))
/
sum by (region) (rate(checkout_attempts_total[5m]))
```

```promql
# Burn rate cho SLO minh họa 99,9%
(
  sum(rate(checkout_attempts_total{result="bad"}[1h]))
  /
  sum(rate(checkout_attempts_total[1h]))
) / 0.001
```

Các phép chia này có thể trả giá trị không xác định khi không có request. **Không diễn giải "không có mẫu" là 100% thành công.** Để dùng trong production, cần kiểm tra số sự kiện tối thiểu, phát hiện telemetry mất, cân nhắc cửa sổ dài/ngắn và giám sát từng vùng. Burn rate nên được đánh giá cùng mức tác động và ngữ cảnh kinh doanh; không tự động suy ra severity chỉ bằng một con số.

### 4.4. Cẩn trọng với nhãn và aggregate

- Nên dùng nhãn có số giá trị có thể kiểm soát: `service`, `route` chuẩn hóa, `region`, `result`, `version`.
- Tránh `request_id`, `trace_id`, `session_id`, email hoặc URL chứa tham số động làm metric labels.
- Xem cả tỷ lệ **toàn hệ thống** và các nhóm quan trọng. Trung bình 99,5% có thể che việc một nhóm thiết bị không dùng được.
- Giám sát chính đường truyền metrics: exporter ngừng gửi, collector lỗi, scrape chậm, counter không tăng vì mất instrument.
- Với lượng truy cập thấp, kết hợp metric với synthetic và số lỗi tuyệt đối; một lỗi trên hai giao dịch không nên được diễn giải giống hàng nghìn lỗi trên cùng cửa sổ.

## 5. Logs: quan sát sự kiện và quyết định cụ thể

Metric cho biết tỷ lệ checkout thất bại tăng; log có thể nói **bước nào bị từ chối**, **dependency nào timeout** hoặc **trạng thái giao dịch chuyển như thế nào**.

### 5.1. Log có cấu trúc và trường tương quan

Ví dụ bản ghi JSON (đã lược bỏ dữ liệu nhạy cảm):

```json
{
  "timestamp": "2026-12-01T02:30:15.123Z",
  "severity": "ERROR",
  "service": "checkout-api",
  "environment": "production",
  "region": "region-a",
  "event": "payment_confirmation_timeout",
  "operation": "checkout_confirm",
  "dependency": "payment-callback-processor",
  "elapsed_ms": 120000,
  "trace_id": "9f8c1b4e89a74dfeb6aa7c682be510af",
  "span_id": "ec8cc7f8165ef55c",
  "error_type": "deadline_exceeded",
  "retryable": true
}
```

**Đồng nhất trường và mức độ log** giúp đặt truy vấn nhanh, lọc theo incident và gắn với trace. Không yêu cầu tất cả exception phải là `ERROR`: nếu ứng dụng retry thành công, một timeout ngắn có thể chưa ảnh hưởng người dùng; ngược lại, HTTP 200 nhưng dữ liệu sai cần event hoặc metric nghiệp vụ dù không có exception.

### 5.2. Thiết kế log phục vụ incident

- Ghi nhận **thay đổi trạng thái đáng kể** của thao tác, quyết định retry/rollback, timeout, circuit breaker mở, backlog tăng, kết quả đối soát.
- Sử dụng timestamp có timezone và độ chính xác thống nhất; đo duration bằng đồng hồ đơn điệu khi phù hợp để tránh đồng hồ hệ thống nhảy.
- Truyền request/trace context giữa gateway, service và consumer bất đồng bộ; đảm bảo log ở các bước có thể liên kết.
- Chọn retention, quyền truy cập và cơ chế ẩn dữ liệu theo mức nhạy cảm. Không ghi mật khẩu, bearer token, thông tin thẻ, payload chứa PII hoặc secret.
- Không dùng log volume làm SLI thành công. Tăng số dòng `ERROR` có thể do deploy thay đổi cách ghi log; giảm log có thể do exporter hỏng.

**Ví dụ truy vấn điều tra (ngôn ngữ giả lập):**

```text
service = "checkout-api"
AND environment = "production"
AND event = "payment_confirmation_timeout"
AND timestamp BETWEEN incident_start AND now
GROUP BY region, service_version
```

Cú pháp tìm kiếm cụ thể phụ thuộc backend lưu log; truy vấn trên trình bày **ý định điều tra** để so sánh thời gian, vùng, phiên bản và nguyên nhân.

## 6. Distributed traces: tìm đường đi gây lỗi hoặc chậm

Một trace biểu diễn các **span** của cùng một thao tác qua nhiều thành phần. Một span thường có tên công việc, mốc bắt đầu/kết thúc, status, thuộc tính và quan hệ cha–con hoặc link. Trong hệ phân tán:

```text
Trace: checkout
└── gateway POST /checkout                         2 450 ms
    └── checkout-api validate order                  18 ms
        ├── inventory-service reserve                32 ms
        ├── payment-service authorize               300 ms
        └── order-service persist                   2 010 ms
            └── database COMMIT                     1 990 ms
```

Từ trace này, phần lớn độ trễ nằm ở bước ghi cơ sở dữ liệu. Nhưng để khẳng định đây là **sự cố**, phải đối chiếu với metric toàn dịch vụ và mức ảnh hưởng: một trace chậm đơn lẻ không đủ chứng minh hệ thống đang suy giảm diện rộng.

### 6.1. Tương quan logs và traces

Khi trace context được truyền qua các service (thường theo W3C Trace Context: `traceparent`), ứng dụng có thể gắn `trace_id` và `span_id` vào log. Từ dashboard phát hiện nhóm request lỗi, người trực:

1. Chọn khoảng thời gian và nhóm bị ảnh hưởng.
2. Mở exemplar từ metric đến trace nếu hạ tầng hỗ trợ, hoặc tìm trace đại diện theo service/endpoint/latency/error.
3. Xem span nào chậm hoặc lỗi, dependency nào liên quan và các retry đã xảy ra.
4. Dùng `trace_id` truy vấn log tương ứng để đọc lý do và dữ liệu kỹ thuật đã được làm sạch.
5. Đối chiếu thêm trace thành công cùng thời gian để tìm khác biệt.

**Exemplar không tự xuất hiện** chỉ vì đã có Prometheus và tracing: cần hỗ trợ từ instrument/exporter và cấu hình backend để liên kết metric tới trace.

### 6.2. Bẫy cần biết

- **Sampling:** chỉ thu một phần trace nên có thể bỏ sót lỗi hiếm hoặc đường đi quan trọng. Cân nhắc sampling ưu tiên trace lỗi/chậm theo khả năng nền tảng, nhưng vẫn cần metric tổng hợp để đo tỷ lệ lỗi.
- **Async/queue:** consumer có thể tạo trace khác; hãy truyền context hoặc dùng span link để kết nối. Không giả định một trace luôn bao quát toàn bộ giao dịch nhiều giờ.
- **Thời gian:** đồng hồ lệch giữa máy có thể khiến timeline gây hiểu lầm; đồng bộ thời gian và xem độ trễ theo span.
- **Overhead và dữ liệu nhạy cảm:** hạn chế attribute dài/động, kiểm soát sampling và retention, tránh đính kèm payload khách hàng.
- **Cardinality:** trace có thể chứa ID riêng để điều tra nhưng không được sao chép ID đó thành label chuỗi thời gian metrics.

## 7. Kiểm thử tổng hợp: xác minh từ bên ngoài

**Synthetic monitoring** là các tác vụ chủ động chạy định kỳ từ một hoặc nhiều điểm đo để kiểm tra hành trình cụ thể. Có nhiều cấp:

| Cấp độ | Ví dụ | Tín hiệu thu được | Điểm mù |
| --- | --- | --- | --- |
| **DNS/TCP/TLS/HTTP cơ bản** | Phân giải tên miền, kết nối 443, kiểm tra status và chứng chỉ | Hạ tầng truy cập được hay không | Không biết nghiệp vụ có đúng không |
| **API transaction** | Tạo session thử, gọi tìm kiếm, kiểm tra nội dung và latency | API và một số dependency phối hợp được | Bỏ qua hành vi trình duyệt |
| **Browser journey** | Mở trang, đăng nhập, tìm sản phẩm, hoàn tất bước mô phỏng mua | Trải nghiệm gần người dùng, JS và assets | Chi phí cao, dễ nhiễu do automation |
| **End-to-end nghiệp vụ** | Tạo đơn thử trong sandbox, xác nhận hoàn tất và dọn dữ liệu | Xác nhận chuỗi chức năng chính | Có thể gây side effect; cần thiết kế tài khoản/dữ liệu kiểm thử an toàn |

### 7.1. Viết kiểm thử đúng hợp đồng thành công

Ví dụ với hành trình tìm kiếm sản phẩm, một probe phải xác minh **nội dung trả về**, không chỉ HTTP 200:

```text
Scenario: search_product
Given: tài khoản synthetic được tạo riêng, dữ liệu fixture còn hiệu lực
When: đăng nhập → tìm "fixture-known-product" → mở chi tiết
Then:
  - đăng nhập trả về session hợp lệ
  - kết quả tìm kiếm chứa fixture đã biết
  - trang chi tiết có giá trị cốt lõi đúng
  - toàn bộ hành trình hoàn tất trong 5 giây
Record:
  - success/failure từng bước
  - tổng duration, region, probe_version, timestamp
Cleanup: đóng session và xóa dữ liệu thử nếu có
```

Nếu kiểm thử dùng giao dịch có tiền thật hoặc thao tác ghi dữ liệu sản xuất, cần biện pháp an toàn cụ thể: account/tenant kiểm thử, sandbox/stub đáng tin cậy hoặc cơ chế hoàn tác được thiết kế từ đầu, khóa idempotency, giới hạn tần suất, theo dõi side effect và quy trình dọn dữ liệu. Không cho probe tạo thanh toán thật hàng loạt chỉ để kiểm tra availability.

### 7.2. Độ phủ và độ tin cậy của synthetic

- Chạy từ **nhiều vùng/vị trí mạng** khi người dùng phân tán; so sánh nơi probe thất bại với nhóm người dùng thật.
- Giám sát cả **kết quả** và **tuổi dữ liệu probe**. Một phép thử không chạy không tương đương thành công.
- Bảo vệ secrets của tài khoản probe; luân chuyển credential, kiểm soát quyền và ghi log tối thiểu.
- Quản lý fixture, phiên bản script, deadline, retry hợp lý và quy trình kiểm thử khi giao diện thay đổi.
- Tránh một lần failure do mạng probe khiến pager kêu liên tục: yêu cầu thất bại lặp lại hoặc xác thực từ điểm thứ hai, trừ khi hành trình đặc biệt nghiêm trọng.
- Không dùng synthetic làm nguồn bằng chứng duy nhất về trải nghiệm. Probe chạy từ data center có thể bình thường trong khi một phiên bản ứng dụng di động của người dùng thật bị hỏng.

### 7.3. Ví dụ metric cho probe

Với hệ thống probe có metric kiểu `probe_success{job="checkout-journey",region="..."}` nhận giá trị 1/0:

```promql
# Những điểm đo đang báo thất bại
probe_success{job="checkout-journey"} == 0
```

```promql
# Toàn bộ chuỗi probe bị mất hơn 10 phút (minh họa)
absent_over_time(probe_success{job="checkout-journey"}[10m])
```

Cảnh báo "probe mất dữ liệu" chỉ có thể xác minh với các chuỗi dự kiến: nếu một vùng riêng bị mất nhưng vùng khác vẫn phát metric, truy vấn `absent_over_time` tổng quát có thể **không** phát hiện. Cần cấu hình danh sách điểm đo kỳ vọng và rule tương ứng. Ngưỡng 10 phút phải phù hợp tần suất probe; probe chạy mỗi 15 phút thì ngưỡng 10 phút không hợp lý.

## 8. Quy trình liên kết tín hiệu khi có sự cố

```mermaid
flowchart TD
    A[Alert: SLI / synthetic thất bại] --> B{Dữ liệu đo còn tin cậy?}
    B -- Không --> C[Kiểm tra exporter, probe scheduler, collector, ingestion]
    C --> D[Khoanh vùng khoảng mù và dùng nguồn đo độc lập]
    B -- Có --> E[Xác định service, hành trình, thời điểm, vùng và mức tác động]
    D --> E
    E --> F[Metrics: tỷ lệ lỗi, latency, traffic, nhóm ảnh hưởng]
    F --> G[Traces: dependency và bước chậm/lỗi]
    G --> H[Logs: exception, thay đổi trạng thái, deploy, retry]
    H --> I[Giả thuyết và giảm thiểu an toàn]
    I --> J[Đo lại SLI + synthetic + kết quả nghiệp vụ]
    J --> K{Phục hồi có bền vững?}
    K -- Không --> F
    K -- Có --> L[Đóng incident theo quy trình, hậu kiểm và cải tiến runbook]
```

Một quy trình triage tối thiểu cho người trực:

1. **Xác minh nguồn cảnh báo:** chỉ số nào vượt ngưỡng, lúc nào, cửa sổ đo, số mẫu và dashboard gốc? Probe có đang chạy, có lỗi thu thập dữ liệu không?
2. **Ước lượng tác động:** bao nhiêu thao tác thất bại, người dùng/vùng/tenant quan trọng nào, chức năng thiết yếu nào không dùng được? Phân biệt outage thực với chỉ nguy cơ cạn tài nguyên.
3. **Khoanh phạm vi bằng metrics:** so sánh route, region, phiên bản, thay đổi traffic, RED/SLI, dependency latency và queue backlog.
4. **Mở trace đại diện:** chọn trace của nhóm lỗi/chậm đúng thời gian; theo chuỗi span và điểm rẽ giữa ca thành công với ca thất bại.
5. **Tìm log liên quan:** lọc theo trace ID hoặc thời gian + service + event; kiểm tra timeout, retry, exception, cấu hình, deploy, lỗi dependency.
6. **Thử xác minh độc lập:** synthetic end-to-end từ vùng bị ảnh hưởng; đối chiếu phản ánh người dùng và sự kiện kết quả nghiệp vụ.
7. **Đề xuất/áp dụng giảm thiểu:** rollback, failover, giảm tải, tắt feature hoặc xử lý backlog an toàn; đánh giá hệ quả của mỗi hành động.
8. **Xác nhận khôi phục:** SLI và synthetic trở lại mức chấp nhận **trong một khoảng đủ đại diện**; backlog, giao dịch dang dở và dữ liệu sai được kiểm tra riêng.
9. **Ghi timeline:** thời điểm bắt đầu tác động, thời điểm phát hiện, điều phối, thông báo, giảm thiểu, xác nhận và kết thúc; dữ liệu này dùng cho postmortem không đổ lỗi.

**Khi cần kích hoạt Incident Command**, người chỉ huy chịu trách nhiệm điều phối, phân công đầu mối kỹ thuật và truyền thông, chốt quyết định, nhịp cập nhật và tiêu chí phục hồi; người điều tra dùng metrics/logs/traces để chứng minh giả thuyết, tránh để cả nhóm cùng dò một dashboard mà không có owner.

## 9. Case study: hạ tầng xanh, checkout bị treo sau thay đổi consumer

### 9.1. Bối cảnh giả định

Dịch vụ thương mại điện tử có gateway, checkout-api, message queue và consumer xử lý callback thanh toán. Sau một lần triển khai consumer, các callback vẫn vào queue nhưng bị từ chối vì lỗi schema. Gateway tiếp tục trả HTTP 202. CPU/RAM và health check vẫn bình thường.

Tất cả số liệu bên dưới là **giả định phục vụ học tập**.

| Mốc | Metrics / synthetic | Logs / traces | Nhận định và hành động |
| --- | --- | --- | --- |
| **10:00** | Checkout hoàn tất đúng trong 2 phút: 99,95%; probe xanh | Trace thông thường; queue age dưới 20 giây | Dịch vụ bình thường |
| **10:05** | Phiên bản consumer mới được triển khai; API HTTP 5xx vẫn 0,1% | Log bắt đầu có `schema_validation_failed` | Tín hiệu nội bộ ban đầu, chưa biết tác động |
| **10:09** | SLI checkout hoàn tất giảm còn 91%; tuổi callback tăng trên 4 phút | Trace API thành công nhưng chuỗi xử lý async không có bước xác nhận; log consumer báo từ chối sự kiện | Alert theo SLI kích hoạt triage |
| **10:12** | Probe E2E thất bại ở bước xác nhận đơn tại hai vùng; API `/health` vẫn xanh | Log cùng phiên bản mới và loại message | Khoanh phạm vi và kích hoạt điều phối incident phù hợp |
| **10:20** | Sau rollback, callback bắt đầu xử lý; backlog giảm | Trace/log consumer ghi xử lý thành công trở lại | Theo dõi giao dịch tồn và kiểm tra idempotency |
| **10:32** | SLI và probe trở lại bình thường; giao dịch tồn đã đối soát | Không còn lỗi schema mới, log xử lý backlog hoàn tất | Xác minh khôi phục và cập nhật thông tin tác động cuối cùng |

Điểm cốt lõi: **metrics nghiệp vụ** báo rằng người dùng thực sự thất bại; **synthetic** chứng thực từ ngoài vào; **logs** cho biết lý do callback bị từ chối; **traces** mô tả đường đi và cho thấy chỗ thiếu liên kết async cần instrument thêm.

### 9.2. Từ bằng chứng đến quyết định ứng phó

- **Detection:** cảnh báo dựa trên SLI checkout đủ rõ để điều tra, dù HTTP 5xx và tài nguyên xanh.
- **Severity:** xác định dựa trên số lượng giao dịch, nhóm bị ảnh hưởng, tính nghiêm trọng của thanh toán, thời gian và nguy cơ sai trạng thái; không suy severity chỉ từ CPU hoặc một log `ERROR`.
- **Mitigation:** rollback consumer và chạy lại callback tồn theo quy tắc idempotency; tránh retry tạo charge trùng. Nếu phụ thuộc bên ngoài chưa ổn, sử dụng kênh truyền thông và phương án tạm thời đã được phê duyệt trong runbook.
- **Communication:** thông báo chức năng bị ảnh hưởng, thời điểm bắt đầu, phạm vi đã xác nhận, biện pháp đang làm và lần cập nhật tiếp theo; không khẳng định nguyên nhân trước khi có bằng chứng.
- **Recovery:** probe qua được, SLI ổn định, backlog về mức bình thường và các giao dịch đã được đối soát. Cần kiểm chứng cụ thể trường hợp khách hàng đã thanh toán nhưng thiếu xác nhận.
- **Postmortem:** xem xét vì sao API 202 làm hệ thống trông khỏe, vì sao trace không xuyên suốt queue, liệu cảnh báo schema ban đầu có đủ actionable, và bổ sung runbook/diễn tập kịch bản tương tự.

## 10. Thiết kế cảnh báo và dashboard hạn chế nhiễu

Không nên gửi page cho mọi thay đổi metrics/logs/traces. Hệ thống cảnh báo phải giúp người trực quyết định **hành động cần làm ngay**, đồng thời có kênh cảnh báo sớm cho nguy cơ chưa gây tác động.

| Tín hiệu | Cách dùng phù hợp | Chống nhiễu và bỏ sót |
| --- | --- | --- |
| **SLI tỷ lệ lỗi / burn rate** | Page khi một chức năng trọng yếu tiêu hao error budget nhanh | Kết hợp cửa sổ ngắn/dài, số mẫu, nhóm ảnh hưởng và tác động |
| **Synthetic E2E thất bại** | Phát hiện hỏng hành trình khi traffic ít | Kiểm tra probe scheduler, thất bại lặp hoặc từ nhiều vùng, phân biệt lỗi fixture |
| **Độ trễ tăng** | Cảnh báo khi tỷ lệ thao tác vượt ngưỡng người dùng chịu được tăng | Xem phân bố, số mẫu, đường đi client-to-server; không chỉ một trace chậm |
| **Log bất thường** | Bằng chứng điều tra, phát hiện lỗi mới/chưa có metric | Tránh đánh thức trực chỉ vì số dòng `ERROR` tăng nếu chưa có tác động |
| **Trace lỗi/chậm** | Khoanh dependency, tìm bottleneck | Chú ý sampling; không dùng số trace lỗi làm mẫu số SLI |
| **Capacity / saturation** | Chủ động ngăn sự cố sắp xảy ra | Đánh giá time-to-exhaust, khả năng autoscale, dependency và runbook |
| **Mất telemetry** | Cảnh báo không còn quan sát được hệ thống | Giám sát exporter, collector, scrape, probe scheduler và dữ liệu đến chậm |

**Dashboard vận hành theo thứ tự câu hỏi:**

1. **Trải nghiệm:** SLI, SLO, tỷ lệ thành công, latency, synthetic, RUM hoặc sự kiện nghiệp vụ, cùng cửa sổ thời gian rõ ràng.
2. **Phạm vi:** traffic và lỗi theo region, route, version, client/tenant quan trọng.
3. **Chẩn đoán:** dependency latency, backlog, saturation, deploy/change markers, liên kết tới log và trace.
4. **Chất lượng dữ liệu:** freshness của metric, tỷ lệ mất log/trace nếu đo được, probe không chạy và độ trễ thu thập.

Một ví dụ cảnh báo mang đủ ngữ cảnh:

```text
Alert: checkout completion SLO burn rate cao
Service / environment: checkout / production
Affected journey: Xác nhận checkout trong <= 2 phút
Observed: SLI 91% trong 5 phút; 420 thao tác không đạt
Scope: region-a, region-b; bắt đầu khoảng 10:09 UTC
Cross-check: synthetic E2E failed, API HTTP 5xx không tăng
Links: SLI dashboard | trace search | log search | runbook
Owner: on-call checkout
Next action: kiểm tra consumer callback và backlog; đánh giá mở incident
```

Dữ liệu minh họa ở cảnh báo phải được hệ thống lấy từ kết quả đo thực; không được dùng một bản ghi log hoặc kết quả synthetic đơn lẻ để tự suy ra số người bị ảnh hưởng.

## 11. Bài thực hành có hướng dẫn

**Đề bài:** Dịch vụ đăng nhập gồm frontend, identity-api, cache và identity provider. Trong 20 phút qua, người dùng trên phiên bản ứng dụng mobile mới báo đăng nhập quay vòng. CPU bình thường, số lỗi 5xx không tăng. Đội trực cần xác định sự cố thật hay nhiễu và biết điều tra ở đâu.

### 11.1. Nhiệm vụ

1. Định nghĩa thành công của **hành trình đăng nhập hợp lệ** từ phía người dùng, chỉ ra lý do không được xem mọi HTTP 401/403 là lỗi dịch vụ.
2. Chọn hai metric triệu chứng (ví dụ tỷ lệ xác thực thành công đối với yêu cầu hợp lệ, thời gian hoàn tất hành trình) và hai metric chẩn đoán (ví dụ auth refresh retry, cache latency).
3. Đề xuất trường log có cấu trúc và span cần có để theo hành trình qua frontend → identity-api → cache/identity provider, kể cả trường hợp redirect.
4. Viết một synthetic browser scenario có kết quả kiểm tra rõ ràng, chạy trên các phiên bản/điểm đo quan trọng nếu khả thi.
5. Tạo trình tự triage từ dashboard SLI đến log/trace, xác định nhóm bị ảnh hưởng và lập tiêu chí đóng incident.
6. Nêu hai bẫy khiến telemetry báo xanh giả và cách phát hiện: không có người dùng thật trong cửa sổ đo, hoặc chính collector/probe đã ngừng hoạt động.

### 11.2. Gợi ý đáp án

- **SLI:** trong số lần đăng nhập hợp lệ của tài khoản có quyền sử dụng, tỷ lệ tạo session có thể dùng được trong thời gian mục tiêu; nếu hệ thống phân biệt được mật khẩu sai một cách đáng tin cậy, không xem đây là lỗi dịch vụ. Retry của một phiên đăng nhập nên được gộp theo **thao tác logic**.
- **Segmentation:** so sánh `app_version`, `platform`, `region`, flow OAuth/SSO và kiểu thiết bị. Không đưa `user_id` vào label metric.
- **Logs/traces:** cần event token refresh, redirect callback, session validation; span tới identity provider và cache, trace context phù hợp với redirect và từng bước API. Kiểm tra xem mobile mới có sai cookie/nonce/state hay không.
- **Synthetic:** đăng nhập bằng account kiểm thử, xác minh session thực sự có thể truy cập một trang yêu cầu xác thực, sau đó logout và xóa dữ liệu thử. Probe nên kiểm tra cả bước cuối, không chỉ màn hình login trả 200.
- **Cảnh báo:** phát hiện giảm SLI ở phiên bản mới với số mẫu đủ và kiểm chứng cùng synthetic/RUM; nếu lỗi chỉ ở một phiên bản, aggregate toàn hệ thống có thể che mất.
- **Khôi phục:** rollback/correct cấu hình liên quan, xác minh phiên bản bị ảnh hưởng đăng nhập lại được, SLI ổn định và tài khoản dang dở không còn lỗi bất thường.

### 11.3. Checklist đưa vào vận hành

- [ ] Đã định nghĩa hành trình người dùng, điều kiện thành công/thất bại, điểm đo và owner.
- [ ] Metrics có đơn vị, nhãn chuẩn hóa, số mẫu, phương án phát hiện mất dữ liệu và ngưỡng đáng hành động.
- [ ] Logs có cấu trúc, đủ timestamp/trace ID/phiên bản/service, không lộ PII hay secrets.
- [ ] Trace context truyền qua ranh giới dịch vụ và async; có cách tìm trace lỗi/chậm và log cùng trace.
- [ ] Synthetic xác minh chức năng thật, có nhiều điểm đo khi cần, có kiểm soát dữ liệu thử và giám sát probe.
- [ ] Cảnh báo kèm mức tác động, dashboard, liên kết log/trace, runbook, on-call và escalation.
- [ ] Runbook nêu các giả thuyết chính, cách giảm thiểu an toàn, tiêu chí xác nhận khôi phục và đầu mối truyền thông.
- [ ] Đã diễn tập ít nhất một ca **hạ tầng xanh nhưng hành trình người dùng hỏng** và một ca **pipeline telemetry không phát dữ liệu**.

## 12. Ghi nhớ

**Metrics** cho biết mức độ và xu hướng, **logs** giải thích sự kiện cụ thể, **traces** chỉ ra đường đi và dependency, còn **synthetic** kiểm tra dịch vụ từ góc nhìn bên ngoài. Hãy liên kết bốn nguồn bằng ngữ cảnh nhất quán, phát hiện từ trải nghiệm người dùng, điều tra bằng bằng chứng và chỉ xác nhận khôi phục khi kết quả nghiệp vụ cùng chất lượng hành trình đã trở lại mức chấp nhận được. Những tín hiệu này là cơ sở để Incident Commander phân công, giảm thiểu, truyền thông đúng mức độ chắc chắn và tiến hành postmortem không đổ lỗi.

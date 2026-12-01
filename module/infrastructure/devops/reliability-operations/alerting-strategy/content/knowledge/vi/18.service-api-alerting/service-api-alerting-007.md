# Kiểm tra tổng hợp cho hành trình đăng nhập và giao dịch chính

Một API health endpoint trả HTTP 200 chưa chứng minh người dùng có thể đăng nhập hoặc hoàn tất giao dịch. DNS và TLS có thể hoạt động trong khi dịch vụ xác thực lỗi; API có thể trả 2xx nhưng token không dùng được; checkout có thể mở được nhưng bước xác nhận đơn hàng hoặc thanh toán thất bại. Để kiểm tra trải nghiệm đầu cuối, cần chạy các hành trình tổng hợp (synthetic journeys) mô phỏng những bước quan trọng mà người dùng thực hiện.

Trong `DEVOPS_ALERTING_STRATEGY`, synthetic journey cung cấp tín hiệu độc lập khi traffic thật thấp, giúp phát hiện lỗi trước khi có nhiều phản ánh từ người dùng và xác nhận các thành phần phối hợp được với nhau. Bài này tập trung vào hai hành trình tiêu biểu: đăng nhập và giao dịch chính. Mỗi hành trình cần có mục tiêu rõ, dữ liệu thử an toàn, bước xác minh có ý nghĩa, metric có thể cảnh báo và quy trình xử lý khi một bước thất bại.

## 1. Synthetic journey kiểm tra điều gì

Synthetic monitoring chủ động gửi yêu cầu kiểm tra theo lịch và xác minh kết quả. Nó trả lời câu hỏi: “Nếu một người dùng thử thực hiện hành trình này ngay bây giờ, các bước quan trọng có hoạt động không?”

Phân biệt các loại kiểm thử:

| Loại | Mục đích | Thời điểm chạy | Giá trị vận hành |
| --- | --- | --- | --- |
| Unit/integration test | Kiểm tra logic và tương tác trong phạm vi code hoặc môi trường test | CI/CD, trước khi phát hành | Phát hiện lỗi trong thay đổi phần mềm |
| Synthetic journey | Thực hiện hành trình qua các thành phần đang chạy | Định kỳ trong môi trường mục tiêu | Phát hiện lỗi runtime, dependency, định tuyến, xác thực và giao dịch |
| Real-user monitoring (RUM) | Quan sát trải nghiệm thực của người dùng | Liên tục khi có người dùng | Cho biết phân bố trải nghiệm thực tế theo client, thiết bị và mạng |
| Health/readiness check | Kiểm tra một thành phần có sống hoặc sẵn sàng nhận tải không | Liên tục hoặc theo orchestrator | Hỗ trợ điều phối workload; không chứng minh toàn bộ hành trình hoạt động |

Synthetic journey bổ sung cho RUM và telemetry thực. Nó không đại diện mọi thiết bị, tài khoản, mạng hoặc hành vi người dùng. Một probe thành công cũng không chứng minh toàn bộ người dùng đều thành công; cần đối chiếu với SLI từ traffic thật.

## 2. Chọn hành trình quan trọng theo giá trị người dùng

Không nên tạo probe cho mọi endpoint. Hãy chọn hành trình có giá trị nghiệp vụ cao, có thể kiểm tra lặp lại an toàn và có owner rõ ràng.

Ví dụ hai hành trình:

**Đăng nhập:**

1. Phân giải DNS và thiết lập kết nối TLS tới endpoint công khai hoặc endpoint theo góc nhìn người dùng.
2. Gửi yêu cầu bắt đầu đăng nhập tới identity service.
3. Xác thực bằng tài khoản synthetic chuyên dụng trong tenant thử nghiệm được phê duyệt.
4. Nhận session/token và kiểm tra các thuộc tính cần thiết như trạng thái, audience, expiry hoặc scope theo hợp đồng API.
5. Gọi một endpoint yêu cầu xác thực, ví dụ đọc hồ sơ thử nghiệm hoặc lấy cấu hình người dùng.
6. Xác nhận phản hồi thuộc đúng tài khoản thử và không có dữ liệu ngoài phạm vi.
7. Đăng xuất hoặc thu hồi session nếu hành trình và hệ thống hỗ trợ.

**Giao dịch chính:**

1. Tạo hoặc lấy một giỏ hàng/đối tượng thử nghiệm đã được chuẩn bị.
2. Tính giá, kiểm tra tồn kho hoặc xác nhận điều kiện nghiệp vụ cần thiết.
3. Tạo giao dịch thử bằng idempotency key duy nhất cho lần chạy.
4. Thực hiện bước thanh toán qua sandbox, test processor hoặc cơ chế giao dịch không thu tiền đã được phê duyệt.
5. Xác nhận giao dịch chuyển sang trạng thái mong đợi và có mã tham chiếu.
6. Kiểm tra kết quả đọc lại từ API hoặc hệ thống downstream liên quan.
7. Hủy/void/refund giao dịch thử hoặc dọn dữ liệu theo quy trình đã thiết kế.

Các bước chính xác phụ thuộc sản phẩm. Hành trình cần phản ánh một giao dịch thực sự có ý nghĩa với người dùng, không chỉ gọi từng endpoint rời rạc.

## 3. Xác định tiêu chí thành công cho từng bước

Không nên coi mọi HTTP 2xx là thành công. Mỗi bước cần kiểm tra cả giao thức và kết quả nghiệp vụ.

| Bước | Kiểm tra kỹ thuật | Kiểm tra ngữ nghĩa |
| --- | --- | --- |
| DNS/TLS | DNS resolve, handshake thành công, chứng chỉ hợp lệ | Hostname và endpoint đúng môi trường |
| Đăng nhập | Response trong timeout, status code đúng hợp đồng | Session/token hợp lệ, đúng audience/scope và chưa hết hạn |
| Gọi API có xác thực | Request được chấp nhận, không timeout | Trả đúng đối tượng test, không trả dữ liệu sai tenant |
| Tạo giao dịch | API trả mã giao dịch và trạng thái hợp lệ | Giao dịch gắn với idempotency key và dữ liệu test mong đợi |
| Thanh toán sandbox | Processor test phản hồi theo kịch bản | Trạng thái authorization/capture phù hợp với test case |
| Đọc lại kết quả | API downstream phản hồi trong giới hạn | Trạng thái giao dịch đã được lưu và nhất quán |
| Cleanup | Hành động dọn dữ liệu hoàn tất | Không còn giao dịch thử ở trạng thái gây ảnh hưởng vận hành |

Tiêu chí nên có expected status, schema tối thiểu, trường bắt buộc, giới hạn thời gian và điều kiện nghiệp vụ. Tránh log toàn bộ response body nếu có token, thông tin cá nhân hoặc dữ liệu nhạy cảm; chỉ lưu các trường kiểm tra đã được cho phép.

## 4. Thiết kế tài khoản và dữ liệu thử an toàn

Chất lượng synthetic journey phụ thuộc vào tài khoản và dữ liệu. Một probe chạy bằng tài khoản nhân viên thật hoặc dữ liệu khách hàng thật có thể gây side effect và tạo rủi ro bảo mật.

Nên dùng:

- Tài khoản synthetic riêng cho từng môi trường hoặc tenant được phê duyệt.
- Quyền tối thiểu, chỉ đủ thực hiện hành trình cần kiểm tra.
- Dữ liệu giả lập có định danh rõ, không chứa PII thật.
- Secret lưu trong secret manager, cấp qua workload identity hoặc short-lived credential khi có thể.
- Idempotency key duy nhất cho mỗi lần tạo giao dịch, nhưng không đưa key đó vào label metric.
- Cleanup có thể chạy lại an toàn và có cơ chế dọn các lần chạy bị gián đoạn.

Không hard-code mật khẩu, client secret, API key hoặc token trong source code, YAML alert rule, log hay dashboard. Không đưa credential vào URL. Khi credential hết hạn hoặc bị thu hồi, probe cần phát tín hiệu cấu hình/auth riêng để đội sở hữu sửa secret thay vì liên tục retry như lỗi dịch vụ.

Với production, chỉ chạy hành trình có tác động được kiểm soát. Giao dịch thanh toán phải dùng sandbox, test processor, test card hoặc cơ chế zero-value/void đã được bộ phận nghiệp vụ và tài chính phê duyệt. Không tự ý tạo giao dịch thật, giữ tiền, gửi hàng, phát hóa đơn hoặc kích hoạt thông báo tới khách hàng.

## 5. Cô lập side effect và bảo đảm cleanup

Một transaction probe có thể tạo order, reservation, payment intent, email hoặc message downstream. Nếu không cô lập, probe sẽ làm bẩn dữ liệu, tiêu thụ tồn kho, tạo chi phí hoặc kích hoạt quy trình nghiệp vụ thật.

Thiết kế an toàn nên có:

1. Tenant hoặc namespace dữ liệu thử riêng, có thể nhận diện bằng metadata nội bộ.
2. Tài khoản và sản phẩm thử không thể bị nhầm với người dùng hoặc đơn hàng thật.
3. Idempotency key để retry không tạo giao dịch mới ngoài ý muốn.
4. Cơ chế cleanup/void được gọi khi thành công và khi một bước giữa chừng thất bại.
5. Reconciliation job tìm các giao dịch thử còn dang dở và dọn theo chính sách.
6. Giới hạn số lần chạy và tốc độ probe để không tạo tải đáng kể.
7. Cơ chế kill switch để dừng journey khi test gây tác động ngoài dự kiến.

Cleanup thất bại là một tín hiệu cần theo dõi riêng. Một journey có thể kiểm tra được API nhưng để lại reservation hoặc payment intent chưa được đóng. Không đánh dấu toàn bộ bài kiểm tra thành công nếu cleanup là một yêu cầu bắt buộc của test case.

## 6. Chạy probe từ nhiều góc nhìn

Một hành trình chỉ chạy bên trong cluster có thể bỏ sót lỗi DNS công khai, CDN, WAF, ingress hoặc kết nối từ mạng người dùng. Ngược lại, chỉ chạy probe bên ngoài có thể khó phân biệt lỗi ứng dụng với lỗi mạng ở giữa.

Có thể bố trí:

- **External probe:** chạy từ một hoặc nhiều vị trí mạng gần người dùng để kiểm tra DNS, TLS, edge, gateway và API public.
- **Internal probe:** chạy từ mạng nội bộ hoặc cluster để kiểm tra service-to-service và dependency nội bộ.
- **Regional probe:** chạy tại các region phục vụ người dùng, đặc biệt khi traffic và dependency khác nhau theo vùng.
- **Canary probe:** chạy qua một phiên bản hoặc luồng triển khai cụ thể để phát hiện regression sau rollout.

Không cần chạy mọi hành trình từ quá nhiều điểm. Chọn vị trí theo vùng người dùng, kiến trúc và mục tiêu phát hiện. Nếu nhiều probe dùng chung một DNS resolver, một cloud account hoặc một secret backend, chúng có thể cùng thất bại vì một dependency chung; cần hiểu điểm phụ thuộc này khi diễn giải kết quả.

## 7. Đặt tần suất, timeout và retry phù hợp

Probe quá thưa có thể bỏ lỡ sự cố ngắn; probe quá dày có thể tạo tải, tăng chi phí và làm hệ thống bị kiểm tra giống một nguồn traffic thật.

Khi thiết kế, xác định:

- Tần suất chạy theo độ quan trọng của hành trình và mục tiêu phát hiện.
- Timeout cho từng request và tổng thời gian của cả journey.
- Khoảng cách giữa các lần chạy và cách tránh chạy chồng khi một lần bị treo.
- Số lần retry trong một journey và cách ghi nhận lần thử đầu tiên.
- Ngưỡng lỗi liên tiếp hoặc tỷ lệ lỗi trong cửa sổ để phát cảnh báo.
- Thời gian lưu kết quả và dữ liệu debug.

Retry cần thận trọng. Nếu login thất bại lần đầu rồi thành công ở lần retry, hành trình cuối cùng có thể thành công nhưng người dùng vẫn có thể gặp lỗi chập chờn. Hãy ghi cả first-attempt result và final result; không để retry che mất dấu hiệu suy giảm. Với thao tác tạo giao dịch, retry phải dùng idempotency key và tuân theo semantics của API.

Một lịch chạy ví dụ có thể là mỗi phút cho login và mỗi vài phút cho transaction journey, nhưng con số thực tế cần căn cứ tải, SLO, chi phí và khả năng cleanup. Tổng timeout cần nhỏ hơn khoảng cách chạy để tránh nhiều lần chạy tích tụ.

## 8. Đo kết quả bằng metric có cardinality kiểm soát

Probe nên xuất các metric có thể tổng hợp và cảnh báo. Ví dụ schema metric:

| Metric | Loại gợi ý | Ý nghĩa |
| --- | --- | --- |
| `synthetic_journey_runs_total` | Counter | Số lần chạy theo journey và kết quả cuối cùng |
| `synthetic_journey_step_runs_total` | Counter | Số lần thực hiện từng bước và kết quả |
| `synthetic_journey_duration_seconds` | Histogram | Tổng thời gian của hành trình |
| `synthetic_journey_step_duration_seconds` | Histogram | Thời gian của từng bước |
| `synthetic_journey_last_success_timestamp_seconds` | Gauge | Unix timestamp lần thành công gần nhất |
| `synthetic_runner_up` | Gauge | Runner/exporter có hoạt động và được scrape không |

Label hữu hạn có thể gồm `service`, `environment`, `region`, `journey`, `step` và `result`. Không đưa `run_id`, email, username, token, order ID, trace ID hoặc URL có tham số động vào label vì cardinality sẽ tăng nhanh và có thể làm lộ dữ liệu. Các định danh của từng lần chạy nên nằm trong log có kiểm soát, không nằm trong time-series labels.

Ghi nhận tối thiểu các kết quả `success`, `failed`, `timeout` và `cleanup_failed` nếu cần phân biệt nguyên nhân. Đừng gộp tất cả vào một trạng thái boolean nếu đội trực cần biết bước nào thất bại.

## 9. Ví dụ instrumentation cho kết quả journey

Một runner có thể tăng counter sau mỗi lần chạy và cập nhật timestamp thành công:

```text
synthetic_journey_runs_total{
  service="customer-api",
  environment="production",
  region="ap-southeast-1",
  journey="login",
  result="success"
} 1250

synthetic_journey_runs_total{
  service="customer-api",
  environment="production",
  region="ap-southeast-1",
  journey="login",
  result="failed"
} 3

synthetic_journey_last_success_timestamp_seconds{
  service="customer-api",
  environment="production",
  region="ap-southeast-1",
  journey="login"
} 1796120000
```

Các giá trị trên chỉ minh họa. Counter phải được khởi tạo và scrape ổn định; timestamp phải được cập nhật sau một hành trình hoàn tất thành công theo định nghĩa. Nếu runner ngừng xuất metric, cần cảnh báo riêng cho target/runner hoặc dùng `absent_over_time` để phát hiện chuỗi biến mất.

Không ghi credential hoặc response body vào metric. Với lỗi chi tiết, ghi một mã lỗi đã chuẩn hóa trong log và liên kết từ dashboard/runbook, tránh label theo message lỗi tự do.

## 10. Thiết kế cảnh báo cho login và transaction journey

Một cảnh báo tốt cần phát hiện cả thất bại lẫn việc probe không còn chạy. Ví dụ minh họa Prometheus rules:

```yaml
groups:
  - name: synthetic-critical-journeys
    rules:
      - alert: SyntheticLoginJourneyFailing
        expr: |
          sum by (service, environment, region) (
            increase(synthetic_journey_runs_total{
              journey="login",
              result="failed"
            }[5m])
          ) >= 2
        for: 1m
        labels:
          severity: page
          team: identity
        annotations:
          summary: "Hành trình đăng nhập tổng hợp thất bại"
          description: "Có ít nhất hai lần login journey thất bại trong 5 phút tại {{ $labels.region }}."

      - alert: SyntheticTransactionJourneyFailing
        expr: |
          sum by (service, environment, region) (
            increase(synthetic_journey_runs_total{
              journey="primary_transaction",
              result="failed"
            }[10m])
          ) >= 2
        for: 1m
        labels:
          severity: page
          team: transactions
        annotations:
          summary: "Hành trình giao dịch chính thất bại"
          description: "Các lần kiểm tra giao dịch tổng hợp liên tiếp không hoàn tất tại {{ $labels.region }}."

      - alert: SyntheticJourneyNoRecentSuccess
        expr: |
          time() - synthetic_journey_last_success_timestamp_seconds > 600
        for: 2m
        labels:
          severity: warning
          team: reliability
        annotations:
          summary: "Hành trình tổng hợp chưa có lần thành công gần đây"

      - alert: SyntheticRunnerMissing
        expr: |
          absent_over_time(synthetic_runner_up{environment="production"}[5m])
        for: 2m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Không thấy metric runner tổng hợp production"
```

Các ngưỡng trong ví dụ cần hiệu chỉnh theo tần suất probe, SLO và mức độ quan trọng. Rule lỗi đếm số lần thất bại trong cửa sổ, không chỉ dựa trên một lần chạy đơn lẻ. Nếu probe chạy mỗi 5 phút thì điều kiện `>= 2` trong 5 phút không phù hợp; phải đồng bộ cửa sổ với lịch chạy. Rule timestamp cần giới hạn label selector để tránh vô tình tạo alert cho các môi trường không thuộc phạm vi. Rule `absent_over_time` cần được thiết kế theo từng job/region nếu cần xác định đúng runner nào biến mất.

Không dùng duy nhất `SyntheticRunnerMissing` để kết luận API down. Nó cho biết nguồn kiểm tra không còn dữ liệu; service có thể vẫn hoạt động. Tương tự, nếu journey fail nhưng RUM và traffic thật vẫn tốt, hãy điều tra tài khoản test, secret, dữ liệu fixture hoặc đường mạng của probe trước khi kết luận người dùng bị ảnh hưởng.

## 11. Kết hợp synthetic với SLI/SLO và traffic thật

Synthetic journey là tín hiệu chủ động, còn request-based SLI đo sự kiện thật theo định nghĩa SLO. Cần xem chúng cùng nhau:

| Synthetic | Traffic thật/SLI | Diễn giải cần xem xét |
| --- | --- | --- |
| Fail | Error ratio tăng hoặc SLO burn tăng | Bằng chứng mạnh về tác động người dùng; page theo chính sách |
| Fail | Traffic thật bình thường | Có thể là lỗi tài khoản test, dữ liệu test, đường probe hoặc một cohort nhỏ; điều tra phạm vi trước khi kết luận |
| Success | Error ratio tăng | Probe không đại diện đủ hành trình hoặc traffic thật gặp lỗi theo client/cohort khác |
| Success | Không có traffic | Dịch vụ có thể đang idle; probe cho biết các bước kiểm tra vẫn hoạt động tại thời điểm chạy |
| No data | SLI bình thường | Kiểm tra runner/exporter/telemetry; không tự kết luận dịch vụ khỏe |
| No data | SLI cũng mất | Có thể mất quan sát ở nhiều nguồn; kích hoạt quy trình telemetry-health và kiểm tra độc lập |

Đừng cộng synthetic request vào denominator của SLO request-based nếu định nghĩa SLO không bao gồm chúng. Nếu cần SLI availability theo probe hoặc time-based, hãy định nghĩa riêng nguồn đo và cách tính. Synthetic success không phải một request người dùng thật.

## 12. Chẩn đoán khi một bước thất bại

Thông báo cần chỉ rõ journey, step, region, lần chạy và loại lỗi đã chuẩn hóa. Quy trình điều tra có thể đi theo thứ tự:

1. Xác định một bước hay toàn bộ hành trình thất bại.
2. So sánh kết quả từ các region và external/internal probe.
3. Kiểm tra DNS, TLS, gateway và status code trước khi điều tra logic ứng dụng.
4. Với login, kiểm tra identity provider, token issuance, audience/scope, session store và endpoint yêu cầu xác thực.
5. Với transaction, kiểm tra cart/order, pricing, inventory, payment sandbox, idempotency và trạng thái downstream.
6. Đối chiếu logs/traces bằng correlation ID của lần chạy; không đưa ID động vào metric labels.
7. Kiểm tra deploy, feature flag, certificate, secret rotation và dependency thay đổi gần đây.
8. Xác nhận cleanup và kiểm tra không có side effect còn tồn đọng.
9. Đối chiếu RUM/SLI thật để xác định phạm vi người dùng.

Một lỗi chỉ xảy ra ở cleanup có thể không làm người dùng không đăng nhập được, nhưng vẫn cần được xử lý để tránh tích tụ dữ liệu test. Một lỗi token audience có thể khiến login endpoint trả 200 nhưng bước gọi API được bảo vệ thất bại; do đó cần kiểm tra toàn hành trình thay vì dừng ở response đầu tiên.

## 13. Kiểm soát tải và tác động của probe

Probe cũng là traffic. Nếu nhiều region chạy cùng lịch, số lần chạy có thể dồn thành burst. Hãy:

- Phân tán thời điểm chạy (jitter) để tránh tất cả runner bắt đầu cùng giây.
- Giới hạn concurrency và tổng request theo service.
- Dùng timeout rõ ràng và hủy request khi journey đã hết hạn.
- Tránh retry tạo giao dịch mới; dùng idempotency cho thao tác ghi.
- Dùng endpoint và dữ liệu thử được thiết kế cho synthetic traffic.
- Theo dõi tỷ lệ synthetic traffic trong tổng request và chi phí phát sinh.
- Có kill switch khi probe gây tải hoặc side effect ngoài dự kiến.

Không chạy probe liên tục với tần suất cao chỉ để làm dashboard trông cập nhật. Tần suất cần đủ phát hiện trong mục tiêu thời gian nhưng không gây ảnh hưởng tới service được kiểm tra.

## 14. Bảo vệ dữ liệu và danh tính synthetic

Synthetic account vẫn là một danh tính có quyền. Hãy áp dụng:

- Tách tài khoản theo môi trường và mục đích; không dùng tài khoản khách hàng hoặc nhân viên.
- Chỉ cấp scope cần thiết, giới hạn tenant và dữ liệu truy cập.
- Lưu credential trong secret manager và rotate theo chính sách.
- Không ghi token, cookie, password, payment data hoặc PII vào logs, traces, screenshots hay alert annotations.
- Dùng dữ liệu giả và payment sandbox/test processor.
- Ghi audit cho thao tác có side effect và giới hạn quyền của runner.
- Xóa dữ liệu thử theo retention/cleanup policy.

Nếu một probe có thể tạo ra email, SMS hoặc webhook tới bên ngoài, cần dùng sink/test destination hoặc chặn delivery ra người dùng thật. Đừng để một lần chạy kiểm tra đăng nhập/giao dịch gửi thông báo thật hoặc tạo giao dịch có giá trị.

## 15. Kiểm thử ma trận tình huống

Trước khi bật cảnh báo production, hãy kiểm thử cả đường thành công, lỗi và lỗi của chính hệ thống probe:

| Tình huống | Kết quả mong đợi | Tín hiệu/alert cần kiểm tra |
| --- | --- | --- |
| Login hợp lệ và gọi API được bảo vệ thành công | Journey success | Counter success và duration được cập nhật |
| Credential synthetic hết hạn | Journey fail ở bước auth, lỗi được phân loại rõ | Alert auth/config; không lộ secret |
| Token cấp ra sai scope/audience | Bước API protected fail dù login endpoint có thể trả 2xx | Alert login journey fail và log mã lỗi |
| DNS/TLS endpoint lỗi ở một region | Probe region đó fail, region khác có thể success | Alert theo region, không gộp mất phạm vi |
| Transaction sandbox hoàn tất | Trạng thái và mã tham chiếu đúng; cleanup thành công | Journey success và không còn side effect |
| Payment sandbox từ chối theo test case | Bước payment fail theo expected outcome của test | Không nhầm lỗi mô phỏng được mong đợi với lỗi provider thật |
| API chậm vượt journey timeout | Journey timeout | Alert latency/timeout và duration histogram |
| Runner bị dừng hoặc metric không được scrape | Không có kết quả mới | Runner/target missing alert độc lập |
| Probe retry rồi mới thành công | Final result success nhưng first attempt failure được ghi nhận | Retry/intermittent-failure metric tăng |
| Cleanup thất bại | Journey cleanup_failed hoặc trạng thái riêng | Alert cleanup và reconciliation |
| Hai runner chạy đồng thời | Idempotency ngăn tạo giao dịch trùng | Không phát sinh duplicate order/payment |
| Một lần probe thất bại đơn lẻ rồi hồi phục | Không page nếu policy yêu cầu nhiều lần thất bại | Failure counter ghi nhận; alert theo ngưỡng |

Nên có test fixture cho mỗi lỗi và xác nhận notification tới đúng team, severity, dashboard, query và runbook. Kiểm tra cả trường hợp runner không chạy để không nhầm “không có kết quả” với “hành trình thành công”.

## 16. Triển khai và hiệu chỉnh theo từng bước

Không bật một journey mới với page ngay từ ngày đầu nếu chưa biết baseline và tác động của probe. Có thể triển khai theo giai đoạn:

1. Chạy trong sandbox để xác minh logic, fixture và cleanup.
2. Chạy staging qua cùng các thành phần gần production nhất có thể.
3. Chạy production canary với tài khoản và giao dịch an toàn đã phê duyệt; trước tiên gửi kết quả vào dashboard hoặc kênh theo dõi.
4. Quan sát baseline success, duration, retry, cleanup và khác biệt theo region.
5. Diễn tập lỗi có kiểm soát và xác nhận alert, routing, notification.
6. Chỉ bật paging khi tiêu chí lỗi, số lần liên tiếp và runbook đã được owner duyệt.
7. Rà soát false positive/false negative sau các lần deploy và thay đổi dependency.

Nếu probe thường xuyên fail do fixture hoặc credential, sửa hệ thống test trước khi nâng severity. Nếu probe ổn định nhưng RUM/SLI thật cho thấy lỗi mà probe không phát hiện, mở rộng hành trình hoặc thêm cohort/region/thiết bị phù hợp.

## 17. Ví dụ tổng hợp: login rồi hoàn tất giao dịch thử

Một nền tảng thương mại điện tử muốn kiểm tra hành trình chính từ góc nhìn người dùng tại hai region. Runner thực hiện login bằng tài khoản synthetic, gọi API lấy giỏ hàng, tạo order thử, thanh toán qua sandbox, đọc lại trạng thái order và cleanup.

Trong mỗi lần chạy, runner ghi:

- `journey=login` hoặc `journey=primary_transaction`.
- `step` theo danh mục hữu hạn như `authenticate`, `get_cart`, `create_order`, `sandbox_payment`, `verify_order`, `cleanup`.
- `result` là `success`, `failed`, `timeout` hoặc `cleanup_failed`.
- Tổng duration và duration từng bước.
- Timestamp thành công gần nhất và trạng thái runner.

Các metric được nhóm theo service, environment, region, journey và step. Correlation ID chỉ nằm trong log được bảo vệ. Nếu login thất bại liên tiếp ở cả hai region, alert identity được page. Nếu chỉ payment sandbox lỗi tại một region, alert được route tới đội giao dịch và cung cấp dashboard phân rã theo bước. Nếu runner mất metric, cảnh báo telemetry được gửi tới đội observability thay vì kết luận giao dịch thật đang thất bại.

Khi alert tới người trực, notification cho biết journey và step thất bại, region, số lần thất bại, thời điểm thành công gần nhất và liên kết dashboard/query/runbook. Người trực có thể xác định nhanh lỗi nằm ở identity, order service, payment sandbox hay chính runner.

## 18. Nguyên tắc cần ghi nhớ

- Kiểm tra hành trình đầu cuối thay vì chỉ dựa vào health endpoint hoặc HTTP 2xx.
- Chọn login và transaction journey theo giá trị người dùng; xác định rõ từng bước và điều kiện thành công.
- Dùng tài khoản synthetic, dữ liệu giả, tenant riêng và payment sandbox/test processor được phê duyệt.
- Cô lập side effect bằng idempotency, cleanup, reconciliation và kill switch.
- Chạy probe từ góc nhìn external, internal và region phù hợp với kiến trúc.
- Ghi nhận cả first-attempt và final result để retry không che lỗi chập chờn.
- Dùng metric có label hữu hạn; không đưa credential, PII hoặc ID từng lần chạy vào labels.
- Cảnh báo cả journey failure lẫn runner/telemetry missing; không coi no-data là success.
- Đối chiếu synthetic với RUM và SLI/SLO thật; không cộng synthetic request vào request-based SLO nếu định nghĩa không cho phép.
- Kiểm soát tần suất, timeout, concurrency, retry và chi phí để probe không gây tải hoặc side effect.
- Kiểm thử lỗi auth, token, DNS/TLS, payment, timeout, cleanup, runner failure và duplicate transaction trước khi bật paging.

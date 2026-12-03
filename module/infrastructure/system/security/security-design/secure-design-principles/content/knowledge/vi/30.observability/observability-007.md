# Alert có ngữ cảnh và mức độ

## 1. Vì sao một cảnh báo phải giúp người trực đưa ra quyết định?

Trong hệ thống phân tán, có thể phát sinh hàng nghìn sự kiện mỗi phút: đăng nhập thất bại, truy vấn chậm, lỗi HTTP, hàng đợi tăng độ trễ, token bị từ chối, hoặc thay đổi cấu hình. Không phải sự kiện nào cũng là sự cố. Một cảnh báo (alert) có ích phải giải đáp được ít nhất bốn câu hỏi:

1. **Điều gì đang xảy ra?** Tín hiệu quan sát được, điều kiện kích hoạt, thời điểm và phạm vi.
2. **Điều đó nguy hiểm tới mức nào?** Ảnh hưởng đối với người dùng, dữ liệu, mục tiêu bảo mật và khả năng phục hồi.
3. **Ai cần hành động, trong bao lâu?** Nhóm sở hữu, kênh thông báo, quy tắc nâng cấp mức độ.
4. **Hành động đầu tiên là gì?** Bước xác minh, đường dẫn dashboard/tracing/runbook, cách giảm thiểu an toàn.

Xét hai thông báo cùng xuất phát từ dịch vụ xác thực:

> **Thiếu ngữ cảnh:** "Authentication error rate high."

> **Có ngữ cảnh:** "P1 | production | auth-api | tỉ lệ đăng nhập hợp lệ bị lỗi 8,2% trong 10 phút, tăng từ 0,3%; ảnh hưởng khu vực ap-southeast-1; bắt đầu 09:42 UTC; SLO đăng nhập có nguy cơ bị tiêu hao nhanh; owner Identity On-call; dashboard và runbook kèm theo. Không thấy tín hiệu cấp quyền trái phép."

Thông báo thứ hai có thể kiểm tra, phân công và xử lý ngay. Nó cũng phân biệt một **lỗi khả dụng** với một **vi phạm phân quyền**: cùng liên quan đến xác thực nhưng mức độ, người chịu trách nhiệm và phương án ứng cứu khác nhau.

Trong module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**, thiết kế cảnh báo là một phần của thiết kế an toàn: củng cố **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, và hỗ trợ xác minh các **trust boundary** trước, trong và sau triển khai. Một cơ chế phát hiện đúng mà chuyển thông báo mơ hồ, quá muộn hoặc làm lộ bí mật có thể khiến hệ thống khó ứng cứu hơn.

### Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt event, log, metric, trace, alert và incident; nhận diện tín hiệu đáng cảnh báo.
- Thiết kế payload cảnh báo đủ ngữ cảnh để phân loại, kiểm chứng và xử lý.
- Xác định severity theo **tác động và tính cấp bách**; tách severity khỏi độ tin cậy của tín hiệu.
- Liên kết cảnh báo với SLO, tài sản bảo vệ, trust boundary, chủ sở hữu và runbook.
- Giảm nhiễu bằng tổng hợp, khử trùng lặp, ngưỡng, thời gian duy trì và kiểm tra khả năng hành động.
- Bảo vệ chính đường đi của cảnh báo khỏi giả mạo, rò rỉ dữ liệu và mất khả dụng.

## 2. Từ tín hiệu quan sát đến sự cố cần xử lý

| Khái niệm | Chức năng | Ví dụ |
| --- | --- | --- |
| **Event** | Ghi nhận một việc đã xảy ra | Policy engine trả về deny cho một yêu cầu |
| **Log** | Bản ghi có cấu trúc phục vụ điều tra | Thời điểm, service, decision, rule_id, request_id |
| **Metric** | Đại lượng định lượng theo thời gian | Tỷ lệ lỗi, độ trễ p95, số quyết định fail-open |
| **Trace** | Liên kết các span của một luồng xử lý | API Gateway → Auth Service → Policy Engine |
| **Alert** | Kết quả đánh giá điều kiện cần chú ý hoặc hành động | Tỷ lệ lỗi vượt ngưỡng đủ lâu, có owner và runbook |
| **Incident** | Sự cố đang được điều phối ứng cứu | Một loạt alert cùng liên quan đến lỗi policy deployment |

Một trace bị lỗi không nhất thiết tạo ra alert. Hàng trăm lỗi có cùng nguyên nhân cũng không nên tạo hàng trăm lần gọi người trực. Alert có thể được sinh từ metric, rule phát hiện vi phạm, hoặc sự kết hợp nhiều tín hiệu; incident được mở khi tác động thực tế và quy trình ứng cứu yêu cầu.

Luồng tham chiếu:

~~~text
Logs / Metrics / Traces / Security events
                  |
          Thu thập + kiểm tra
                  |
      Tính toán + đối chiếu điều kiện
                  |
   Alert có ngữ cảnh, severity, owner
                  |
      Group / Deduplicate / Route
                  |
      On-call / Security / Ticket
                  |
     Verify -> Contain -> Recover
                  |
         Timeline + Postmortem
~~~

Trong luồng này, **observability** cho biết hệ thống đang làm gì và có bằng chứng gì. **Alerting** chỉ chọn những trạng thái cần sự chú ý. **Incident management** điều phối trách nhiệm và quyết định khắc phục. Ba khâu có liên hệ nhưng không thay thế nhau.

### 2.1. Điều kiện để một tín hiệu đáng đánh thức người trực

Một alert gửi theo kênh khẩn cấp nên đáp ứng các điều kiện:

- **Liên quan đến một mục tiêu rõ ràng:** bảo mật, khả dụng, toàn vẹn, bí mật, khả năng truy vết hoặc chỉ tiêu dịch vụ.
- **Có ảnh hưởng hoặc rủi ro đủ lớn:** người dùng không thể hoàn thành tác vụ quan trọng; quyền truy cập vượt ranh giới; dữ liệu có nguy cơ bị thay đổi trái phép; biện pháp kiểm soát bị vô hiệu.
- **Đủ bằng chứng:** phép đo đáng tin, quy tắc xác định, có độ trễ và giới hạn dữ liệu được hiểu rõ.
- **Hành động được:** có chủ sở hữu, ít nhất một bước kiểm chứng, phương án giảm thiểu hoặc escalation.
- **Đúng thời điểm:** đánh thức ngay khi chậm trễ khiến hậu quả tăng; còn lại chuyển thành ticket, báo cáo hoặc tín hiệu trong dashboard.

Đăng nhập thất bại ở tỷ lệ bình thường là telemetry phục vụ điều tra. Đăng nhập thất bại tăng đột biến tại một tenant có thể là tín hiệu tấn công cần Security xem xét. Một yêu cầu không có quyền **được từ chối đúng chính sách** là hành vi an toàn; cùng yêu cầu **được cho phép trái chính sách** lại có thể là sự cố nghiêm trọng, dù chỉ xảy ra một lần.

## 3. Xây dựng ngữ cảnh đủ để ra quyết định

Ngữ cảnh là những dữ kiện giúp người nhận hiểu và xác minh tín hiệu mà không phải đoán. Nên thiết kế payload theo hợp đồng (schema) thống nhất giữa hệ thống giám sát và công cụ quản lý sự cố.

| Nhóm dữ liệu | Trường gợi ý | Câu hỏi trả lời |
| --- | --- | --- |
| Định danh | alert_id, rule_id, schema_version, fingerprint | Đây là alert nào và có trùng với alert đang mở không? |
| Thời gian | starts_at, detected_at, evaluation_window, last_seen_at | Xảy ra từ khi nào, đã kéo dài bao lâu? |
| Phạm vi | environment, service, region, operation, boundary_id | Ở đâu, tại thành phần và ranh giới nào? |
| Tín hiệu | metric, observed_value, baseline, threshold, sample_count | Nguyên nhân kích hoạt rule có thể kiểm tra không? |
| Tác động | user_impact, security_objective, affected_scope, slo | Người dùng hoặc bất biến bảo mật nào bị ảnh hưởng? |
| Ưu tiên | severity, confidence, urgency, reason | Vì sao phải phản ứng ở mức này? |
| Trách nhiệm | owner_team, escalation_policy, on_call | Ai nhận và điều phối? |
| Điều tra | dashboard_url, trace_query_url, runbook_url, deploy_ref | Nơi bắt đầu xác minh và khắc phục? |
| Trạng thái | firing, acknowledged, resolved, incident_id | Hiện ai xử lý, đã phục hồi chưa? |

Không nhất thiết đặt tất cả trường trong tin nhắn ngắn. Phần thông báo cần chỉ ra **triệu chứng, tác động, mức độ, owner và đường dẫn điều tra**; chi tiết còn lại nằm trong sự kiện chuẩn hóa có kiểm soát truy cập.

Ví dụ payload minh họa; tất cả ID và URL đều là giả định:

~~~json
{
  "schema_version": "1.0",
  "alert_id": "al-2026-000142",
  "rule_id": "authz-fail-open-confirmed",
  "fingerprint": "prod:policy-engine:authz-fail-open",
  "state": "firing",
  "starts_at": "2026-12-03T09:42:00Z",
  "detected_at": "2026-12-03T09:43:10Z",
  "environment": "production",
  "service": "policy-engine",
  "region": "ap-southeast-1",
  "boundary_id": "api-to-sensitive-resource",
  "signal": {
    "name": "security_authz_fail_open_total",
    "observed_increase": 1,
    "window": "5m",
    "source": "trusted-policy-audit"
  },
  "security_objective": "unauthorized-access-prevention",
  "impact": "Confirmed policy bypass; affected requests under investigation",
  "severity": "critical",
  "confidence": "high",
  "severity_reason": "A deny decision became an allow across a trust boundary",
  "owner_team": "identity-security",
  "runbook_url": "https://ops.example.invalid/runbooks/authz-fail-open",
  "dashboard_url": "https://ops.example.invalid/dashboards/policy-engine",
  "trace_query_url": "https://ops.example.invalid/traces?rule=authz-fail-open"
}
~~~

**Ý nghĩa bảo mật:** Giá trị boundary_id giúp tập trung điều tra tại nơi dữ liệu hoặc quyền hạn đi qua ranh giới tin cậy. Nếu chỉ dùng HTTP 200/500, hệ thống có thể bỏ sót một truy cập trái phép trả về HTTP 200. Mô tả security_objective ghi rõ bất biến bị vi phạm để người trực không đánh đồng sai chính sách với lỗi kỹ thuật chung.

### 3.1. Correlation và causal context

Các hệ thống có nhiều dịch vụ nên có **trace_id**, **span_id**, **request_id** hoặc **correlation_id** để liên kết dấu vết. Một thay đổi cấu hình hay deployment gần thời điểm sự cố có thể được đưa vào ngữ cảnh dưới dạng **đầu mối điều tra**, nhưng không được tự động kết luận là nguyên nhân.

Ví dụ, chuỗi Gateway → AuthN → AuthZ → Data API có cùng trace_id. Nếu AuthZ mất kết nối policy store, trace cho biết timeout xảy ra trước khi Data API truy xuất tài nguyên. Từ đó có thể kiểm chứng hệ thống đã **fail closed** (từ chối an toàn) hay **fail open** (cấp quyền trái quy tắc). Bản thân trace không chứng minh quyền hợp lệ; cần so sánh với chính sách và nhật ký quyết định từ nguồn tin cậy.

**Không chuyển toàn bộ trace/log vào alert.** Token, session ID, cookie, API key, payload chứa dữ liệu cá nhân, kết quả truy vấn nhạy cảm và chi tiết nội bộ không cần thiết phải được lược bỏ hoặc che theo quy tắc. Nếu cần truy vấn chứng cứ, cung cấp liên kết có RBAC và thời hạn truy cập phù hợp.

### 3.2. Ngữ cảnh và chất lượng dữ liệu

Người thiết kế rule phải xác định các giới hạn sau:

- **Độ trễ thu thập:** event có thể đến muộn; detected_at khác starts_at.
- **Mất dữ liệu:** agent hoặc pipeline lỗi làm telemetry im lặng; không đồng nghĩa hệ thống khỏe.
- **Lấy mẫu trace:** trace có thể không có cho mọi yêu cầu; không dùng số trace để thay trực tiếp số request.
- **Mẫu số và lượng mẫu:** tỷ lệ 50% trên 2 request khác hẳn 50% trên 200.000 request.
- **Thay đổi baseline:** lưu lượng biến động theo giờ/ngày; so sánh với cửa sổ thích hợp.
- **Độ tin cậy nguồn:** event do ứng dụng tự phát ra cần kiểm tra tính toàn vẹn, đặc biệt với dấu hiệu tấn công.

Một rule được coi là đủ ngữ cảnh khi người nhận phân biệt được **không có lỗi**, **chưa có dữ liệu** và **hệ thống đo lường bị hỏng**.

## 4. Severity: mức độ tác động và tính cấp bách

**Severity** diễn tả mức nghiêm trọng nếu trạng thái đang xảy ra là thật. Nó nên được xác định từ tác động đến mục tiêu dịch vụ và bảo mật, độ lan rộng, tốc độ hậu quả tăng, khả năng chặn/khôi phục và thời gian cần phản ứng.

**Confidence** là mức tin cậy rằng tín hiệu phản ánh đúng hiện tượng. Confidence thấp không tự động hạ severity của một sự cố có khả năng gây hậu quả rất lớn; khi đó cần ưu tiên bước xác minh nhanh, song song áp dụng biện pháp bảo vệ phù hợp.

**Priority** là thứ tự công việc ở thời điểm cụ thể, có thể tính thêm phụ thuộc nghiệp vụ và nguồn lực. Một P2 có deadline tuân thủ sát hơn có thể được xếp xử lý sớm trong hàng công việc, nhưng không vì vậy biến thành P0.

### 4.1. Thang phân loại tham chiếu

Tên P0–P3 chỉ để minh họa; tổ chức có thể dùng Critical/High/Medium/Low. Các ngưỡng phản ứng phải được thống nhất trong chính sách on-call của tổ chức.

| Mức | Tiêu chí minh họa | Ví dụ | Đường xử lý |
| --- | --- | --- | --- |
| **P0 / Critical** | Xâm phạm bí mật/toàn vẹn trọng yếu đang diễn ra, vi phạm ranh giới quyền hạn được xác nhận, hoặc ngừng dịch vụ diện rộng gây hậu quả đặc biệt nghiêm trọng | Policy engine cho phép truy cập trái phép tài nguyên nhạy cảm; nhiều khu vực không thể thanh toán | Đánh thức ngay các nhóm liên quan; mở incident; điều phối và bảo toàn chứng cứ |
| **P1 / High** | Chức năng quan trọng suy giảm mạnh; nguy cơ lan rộng nhanh hoặc lớp kiểm soát chính mất tác dụng nhưng chưa xác nhận xâm phạm | Đăng nhập hợp lệ thất bại diện rộng; audit pipeline của hệ thống nhạy cảm ngừng ghi trong production | Gọi on-call trong thời gian quy định; xác minh và giảm thiểu ngay |
| **P2 / Medium** | Ảnh hưởng cục bộ hoặc suy giảm có phương án dự phòng; cần xử lý trong giờ làm việc/ca trực đã định | Độ trễ tăng với một nhóm nhỏ; retry cao nhưng SLO chưa bị đe dọa nhanh | Ticket có owner, SLA, dashboard theo dõi |
| **P3 / Low** | Cảnh báo sớm, xu hướng hoặc việc tối ưu không gây hậu quả đáng kể hiện tại | Dung lượng tăng chậm; số lần quét endpoint bất thường nhưng đã bị chặn hiệu quả | Theo dõi, phân tích định kỳ hoặc backlog |

Không lấy **số lượng log lỗi** hoặc **HTTP status** làm đại diện trực tiếp cho severity:

- 1 quyết định **allow trái quyền** có thể nghiêm trọng hơn 10.000 quyết định **deny đúng**.
- 500 lỗi thử đăng nhập bị từ chối có thể là tín hiệu cần Security điều tra, nhưng không chứng minh tài khoản bị chiếm.
- 1.000 lỗi timeout ở môi trường thử nghiệm không mang cùng tác động với 1.000 lỗi ở production.
- Telemetry thiếu khi đường audit quan trọng bị vô hiệu có thể nghiêm trọng ngay cả khi tỷ lệ HTTP 5xx vẫn thấp.

### 4.2. Ma trận xác định mức độ theo mục tiêu

Khi thiết kế alert, hãy trả lời lần lượt:

1. **Tài sản/mục tiêu:** chức năng nào, dữ liệu gì, bất biến phân quyền nào đang chịu ảnh hưởng?
2. **Tác động hiện tại:** có bằng chứng người dùng mất khả năng thao tác, vượt quyền, thay đổi dữ liệu sai, hay chỉ là nguy cơ?
3. **Blast radius:** một yêu cầu, một tenant, một khu vực, nhiều hệ thống hay toàn bộ nền tảng?
4. **Tốc độ tăng hậu quả:** vài giây nữa có lan rộng; dữ liệu có tiếp tục bị lộ hoặc ghi sai?
5. **Kiểm soát còn hoạt động:** circuit breaker, rate limit, deny-by-default, rollback, cách ly, vùng dự phòng?
6. **Khả năng phát hiện và điều tra:** log/audit có đủ tin cậy; sự kiện đã được xác nhận hay đang nghi ngờ?

Ví dụ một dịch vụ xác thực mất policy store:

| Trạng thái triển khai | Tín hiệu | Đánh giá ban đầu |
| --- | --- | --- |
| **Fail closed**, toàn bộ yêu cầu nhạy cảm bị từ chối | Lỗi hợp lệ tăng, không thấy cấp quyền trái phép | Chủ yếu là availability; có thể P1 nếu ảnh hưởng rộng |
| **Fail open**, request nhạy cảm được cho phép mặc dù không đánh giá được policy | Counter được xác nhận từ audit và đối chiếu quyết định | Integrity/confidentiality; có thể P0 |
| Telemetry policy engine ngừng gửi | Thiếu dữ liệu trong khi traffic vẫn có | Vấn đề observability/control assurance; cần rule giám sát độc lập để xác minh mức độ |

**Lưu ý:** các mức trong bảng là minh họa, không thay thế chính sách phân loại của tổ chức. Chỉ nâng lên P0 khi bằng chứng và tác động đáp ứng định nghĩa đã thống nhất; khi chưa chắc chắn, ghi confidence và giả thuyết điều tra.

## 5. Đặt ngưỡng cảnh báo theo triệu chứng và mục tiêu

Một ngưỡng kỹ thuật đơn lẻ như "CPU > 80%" thường thiếu mối liên hệ với tác động. CPU cao có thể bình thường trong giờ cao điểm, trong khi một lỗi phân quyền nguy hiểm xuất hiện lúc CPU thấp. Nên ưu tiên **triệu chứng người dùng hoặc bất biến bảo mật**, đồng thời theo dõi các nguyên nhân hạ tầng bằng metric hỗ trợ điều tra.

### 5.1. Tỷ lệ, cửa sổ thời gian và mẫu số

Ví dụ dịch vụ checkout có SLO thành công **99,9% request hợp lệ** trong 30 ngày. Error budget tương ứng là **0,1%** các request thuộc phạm vi SLO.

Nếu tỷ lệ lỗi hiện tại trong cửa sổ xét là 2%, tốc độ tiêu thụ error budget (burn rate) xấp xỉ:

~~~text
Burn rate = observed_error_ratio / allowed_error_ratio
          = 0.02 / 0.001
          = 20 lần tốc độ cho phép trung bình
~~~

Burn rate = 20 không có nghĩa error budget đã cạn; nó biểu thị **tốc độ tiêu hao hiện tại** so với mức trung bình cho phép của SLO. Để quyết định gọi on-call, cần xét cả cửa sổ ngắn và dài, ảnh hưởng thực tế, lượng request tối thiểu và các ngoại lệ đã định nghĩa trong SLO.

Ví dụ rule Prometheus dưới đây dùng hai recording rule đã được hệ thống định nghĩa: **service:error_ratio:rate5m** và **service:error_ratio:rate1h**, đều là tỷ lệ lỗi trong khoảng 0..1, cùng nhãn service và environment. Không thể sử dụng nguyên mẫu nếu chưa có các recording rule và chuẩn hóa nhãn tương ứng.

~~~yaml
groups:
  - name: secure-design-alerts
    rules:
      - alert: CheckoutFastErrorBudgetBurn
        expr: |
          (service:error_ratio:rate5m{service="checkout",environment="prod"} > 14.4 * 0.001)
          and on(service, environment)
          (service:error_ratio:rate1h{service="checkout",environment="prod"} > 14.4 * 0.001)
        for: 2m
        labels:
          severity: high
          team: checkout-oncall
          environment: prod
        annotations:
          summary: "Checkout đang tiêu hao error budget nhanh"
          description: "Tỷ lệ lỗi vượt mức burn rate 14.4x trên hai cửa sổ."
          runbook_url: "https://ops.example.invalid/runbooks/checkout-slo"
~~~

Giả sử tạm dùng mức 14,4x làm ngưỡng cho SLO 99,9% thì tỷ lệ lỗi ngưỡng là **1,44%**. Cửa sổ 5 phút phản ứng nhanh; cửa sổ 1 giờ hạn chế nhiễu do spike ngắn. Số 14,4x, thời gian duy trì 2 phút và cách phân tuyến là **giá trị cấu hình minh họa**, cần kiểm thử theo lưu lượng, SLO, khả năng phản ứng và dữ liệu lịch sử.

Nếu service ít request, cần thêm điều kiện lượng mẫu để tránh chỉ một yêu cầu lỗi đã làm tỷ lệ thành 100%. Nếu request được phân loại critical/noncritical, thiết kế SLI đúng theo tác vụ và loại trừ hợp lệ trước khi đặt rule.

### 5.2. Không áp dụng một loại ngưỡng cho mọi rủi ro bảo mật

Một số tình huống có thể đợi để tích lũy bằng chứng (ví dụ tỷ lệ 401 tăng), trong khi số khác cần xử lý từ một sự kiện có độ tin cậy cao (ví dụ kiểm chứng thành công một lần cấp quyền trái chính sách tới dữ liệu nhạy cảm).

Có thể thiết kế **counter chỉ tăng khi kiểm tra được điều kiện fail-open**; event nguồn phải từ thành phần thực thi policy hoặc kiểm soát tin cậy, không phải dữ liệu request do client tự khai:

~~~yaml
groups:
  - name: policy-security-alerts
    rules:
      - alert: ConfirmedAuthorizationFailOpen
        expr: |
          increase(security_authz_fail_open_total{environment="prod"}[5m]) > 0
        labels:
          severity: critical
          team: identity-security
        annotations:
          summary: "Có dấu hiệu fail-open đã được xác nhận tại policy boundary"
          description: "Kiểm tra quyết định ủy quyền và cô lập đường truy cập liên quan."
          runbook_url: "https://ops.example.invalid/runbooks/authz-fail-open"
~~~

Quy tắc này chỉ đúng khi **security_authz_fail_open_total** thực sự đo một điều kiện đã được kiểm chứng. Nếu counter chỉ đếm timeout hoặc lỗi policy store, dùng tên và mức nghiêm trọng tương ứng; không được suy từ "policy store timeout" thành "truy cập trái phép đã xảy ra".

### 5.3. Các lớp guardrail đáng giám sát

| Guardrail | Tín hiệu hữu ích | Nguyên tắc phân loại |
| --- | --- | --- |
| Đặc quyền tối thiểu | Quyền mới được cấp ngoài policy; tài khoản dịch vụ có privilege tăng bất thường | Mức độ phụ thuộc loại quyền, tài sản và bằng chứng thay đổi |
| Mặc định an toàn | Policy engine unreachable; fallback decision; allow khi thiếu policy | Fail closed có thể ảnh hưởng khả dụng; fail open có nguy cơ vượt quyền |
| Phòng vệ chiều sâu | WAF/rate limit vô hiệu; audit bị tắt; IDS mất tín hiệu | Xét còn lớp kiểm soát nào hoạt động và phạm vi ảnh hưởng |
| Giảm bề mặt tấn công | Endpoint quản trị bị mở public; cổng/debug interface xuất hiện | Ưu tiên cao nếu đã có đường truy cập tới tài nguyên nhạy cảm |
| Integrity & recovery | Backup thất bại nhiều lần; restore test lỗi; checksum mismatch | Ưu tiên theo RPO/RTO, khả năng khôi phục và dữ liệu có nguy cơ |

## 6. Định tuyến, tổng hợp và vòng đời cảnh báo

### 6.1. Ai cần nhận?

Mỗi rule cần một **owner mặc định** theo service hoặc security control, một **escalation policy**, và kênh thông báo phù hợp:

| Loại cảnh báo | Người xử lý đầu tiên | Phối hợp khi cần |
| --- | --- | --- |
| SLO/API availability giảm | Service on-call/SRE | Hạ tầng, sản phẩm, đội phụ thuộc |
| Vi phạm phân quyền hoặc quyền hạn bị nâng bất thường | Security on-call và owner của policy | Identity, ứng dụng, incident commander |
| Mất audit trên luồng nhạy cảm | Owner telemetry/audit | Security, compliance, owner dịch vụ |
| Backup/restore lỗi | Platform/storage on-call | Chủ dịch vụ, đội khôi phục, Security nếu có dấu hiệu integrity |

Nếu alert thuộc nhiều nhóm, một nhóm vẫn phải chịu trách nhiệm **acknowledge** và điều phối; tránh việc mọi bên đều nghĩ bên còn lại đã xử lý. Routing dựa trên nhãn đáng tin như **service**, **environment**, **team**, **severity**; không cho dữ liệu client trực tiếp quyết định người nhận hoặc mức cảnh báo.

### 6.2. Grouping, deduplication, inhibition

- **Grouping:** gom các alert chung dịch vụ, môi trường và triệu chứng để người trực thấy một cụm sự cố.
- **Deduplication:** dùng fingerprint ổn định để cập nhật cùng một alert thay vì mở thông báo mới mỗi lần rule đánh giá.
- **Inhibition:** khi có alert gốc đã xác nhận như region-wide dependency outage, tạm giảm thông báo phụ thuộc có thể suy ra; vẫn lưu telemetry và không che giấu cảnh báo vi phạm bảo mật độc lập.
- **Silence/maintenance:** cho phép tắt thông báo theo thời gian có hạn, owner, lý do và audit trail, đặc biệt khi triển khai hoặc bảo trì.
- **Resolve:** tự kết thúc khi điều kiện phục hồi được chứng minh, hoặc người chịu trách nhiệm xác nhận; không suy rằng hết lỗi đo được đồng nghĩa mọi dữ liệu đã an toàn.

Fingerprint nên phản ánh vấn đề cần xử lý. Dùng request_id, user_id hoặc trace_id làm khóa nhóm sẽ tạo số lượng alert khổng lồ. Ngược lại, gộp tất cả security violation thành "security-alert" có thể giấu những sự cố độc lập.

### 6.3. Trạng thái và chuyển giao ca trực

~~~text
Pending -> Firing -> Acknowledged -> Mitigating -> Resolved
             |             |
             +--> Escalated +--> Incident
~~~

**Pending:** điều kiện vừa đúng nhưng chưa đủ thời gian duy trì; **Firing:** rule đang kích hoạt; **Acknowledged:** đã có người nhận; **Mitigating:** đang khống chế tác động; **Resolved:** tiêu chí phục hồi đạt yêu cầu. Công cụ khác nhau có tên trạng thái khác nhau; điều quan trọng là ghi lịch sử chuyển trạng thái, owner và mốc thời gian.

Khi bàn giao, cần lưu:

- Phạm vi đã xác nhận và ảnh hưởng chưa được xác nhận.
- Biện pháp đã triển khai, thời gian thực hiện, kết quả quan sát.
- Nguy cơ còn lại, dữ liệu/audit cần bảo toàn, điểm cần tiếp tục theo dõi.
- Người/nhóm nhận trách nhiệm và thời điểm kiểm tra tiếp theo.

## 7. Thiết kế an toàn cho chính hệ thống cảnh báo

Alert pipeline là một thành phần quan trọng của hệ thống bảo mật. Nếu attacker có thể giả mạo telemetry, spam alert, thay đổi severity, tắt rule hoặc đọc payload nhạy cảm, khả năng ứng cứu sẽ suy giảm.

### 7.1. Ranh giới tin cậy của pipeline

~~~text
[Application / Policy Engine]
           |
    signed / authenticated
           v
[Collector] -> [Metrics/Logs/Trace Storage]
                           |
                      [Rule Engine]
                           |
                     [Alert Router]
                           |
               [On-call / Incident System]
~~~

Ở mỗi đường nối cần xác định **nguồn gửi**, **quyền gửi/nhận**, **dữ liệu được phép truyền**, **cách phát hiện mất dữ liệu** và **nơi lưu bằng chứng**.

Các biện pháp thiết kế:

1. **Xác thực và phân quyền:** collector chỉ nhận từ workload đã định danh; rule/receiver thay đổi theo quyền tối thiểu, có audit.
2. **Bảo vệ tính toàn vẹn:** truyền qua kênh bảo vệ, hạn chế sửa metric và alert ngoài ý muốn; đối chiếu event quan trọng với nguồn đáng tin độc lập.
3. **Giảm lộ lọt:** không đưa token, cookie, secrets, toàn bộ request body hoặc PII vào nhãn/annotation; quyền xem dashboard và chứng cứ được kiểm soát riêng.
4. **Chống flood:** giới hạn cardinality, group/dedup và rate-limit thông báo; vẫn có kênh ưu tiên cho cảnh báo thực sự nghiêm trọng.
5. **Giám sát hệ thống giám sát:** đo độ trễ ingest, collector liveness, rule evaluation failure, notification delivery failure và tình trạng mất telemetry.
6. **Sẵn sàng khi sự cố lan rộng:** hạn chế phụ thuộc vòng tròn giữa service bị hỏng và đường gửi alert; cân nhắc đường thông báo hoặc lưu trữ độc lập cho sự kiện trọng yếu.
7. **Thay đổi có kiểm soát:** review rule, cấu hình silence, routing và severity như code; có người phê duyệt, lịch sử phiên bản và phương án hoàn tác.

Trong xử lý lỗi, **fail closed** phù hợp cho quyết định cấp quyền: không cho phép truy cập khi không xác minh được chính sách. Tuy nhiên, hệ thống thông báo lỗi không nên lặng lẽ biến lỗi gửi alert thành "đã xử lý". Nếu gửi notification thất bại, phải có trạng thái lỗi, retry phù hợp và một kênh giám sát độc lập.

### 7.2. Tránh cardinality explosion và rò rỉ nhãn

Nhãn metric nên có số giá trị hữu hạn như service, env, region, outcome. Tránh nhãn có giá trị biến đổi liên tục:

| Tránh đưa vào metric label | Thay bằng |
| --- | --- |
| Raw user_id, email, session/token | Thống kê theo nhóm/loại hành vi; tra cứu chứng cứ qua log có RBAC |
| request_id, trace_id | Trace/log search hoặc exemplars có giới hạn truy cập |
| Raw URL với query string | Route template như /orders/:id |
| Payload lỗi từ client | Mã lỗi đã chuẩn hóa; nội dung được làm sạch |

Cardinality cao làm chi phí và tải lưu trữ tăng, có thể khiến rule thất bại đúng lúc lưu lượng tấn công tăng. Đồng thời việc đưa dữ liệu cá nhân vào nhãn làm mở rộng phạm vi người có thể tiếp cận dữ liệu.

## 8. Quy trình thiết kế một alert từ yêu cầu đến vận hành

Một alert mới nên được mô tả như một **hợp đồng vận hành có thể kiểm thử**:

1. **Nêu bất biến hoặc SLO:** ví dụ "Yêu cầu vượt trust boundary chỉ được allow sau khi policy xác nhận quyền".
2. **Xác định tín hiệu đo được:** số quyết định allow trái policy đã xác nhận; độ trễ policy decision; kết quả fallback; tình trạng pipeline audit.
3. **Định nghĩa rule và giả định:** nguồn dữ liệu, phép tính, cửa sổ, điều kiện thiếu dữ liệu, sample count và độ trễ tối đa.
4. **Gắn tác động/severity:** phân biệt vấn đề bảo mật, khả dụng, độ tin cậy; mô tả căn cứ phân loại.
5. **Gắn ngữ cảnh và owner:** service, environment, boundary, dấu vết, runbook, tuyến escalation.
6. **Thử tín hiệu thật và nhiễu:** mô phỏng violation, traffic spike, mất collector, metric rỗng, flapping, deployment có bảo trì.
7. **Theo dõi hiệu quả:** giảm false positive/false negative, thời gian phát hiện/ack, số alert phải hành động.
8. **Review định kỳ:** cập nhật khi luồng dữ liệu, policy, SLO, ownership hoặc topology thay đổi.

### 8.1. Tiêu chí nghiệm thu thực dụng

| Câu hỏi kiểm tra | Tiêu chí đạt |
| --- | --- |
| Alert có giải thích rõ *vì sao* nó fire? | Có điều kiện, cửa sổ, giá trị, ngưỡng, phạm vi |
| Người trực biết mở đâu trước? | Có dashboard hoặc truy vấn chứng cứ và runbook dùng được |
| Có định tuyến đúng đội? | Routing dựa trên metadata đáng tin; escalation được thử |
| Có bỏ qua lỗi nguy hiểm không? | Kiểm thử fail-open, mất audit, thiếu metric, mất kết nối receiver |
| Có tạo nhiễu không? | Đã thử tỷ lệ thấp, lưu lượng lớn, trùng lặp, flapping |
| Có làm lộ dữ liệu không? | Kiểm tra nhãn, annotation, đường dẫn, RBAC và chính sách retention |
| Resolve có phản ánh an toàn thực tế? | Tiêu chí phục hồi rõ, còn bước rà soát hậu quả khi cần |

## 9. Tình huống thực hành: AuthZ suy giảm sau triển khai

**Bối cảnh:** một API quản lý hóa đơn yêu cầu người dùng đã xác thực và được policy engine xác nhận quyền truy cập invoice thuộc đúng tenant. Gateway kiểm tra danh tính, service gọi policy engine trước khi đọc dữ liệu. Một phiên bản mới được triển khai lúc 10:05 UTC.

### 9.1. Diễn biến quan sát

| Thời điểm | Bằng chứng | Nhận định hợp lý |
| --- | --- | --- |
| 10:05 | Deployment phiên bản mới của policy adapter | Tương quan thời gian; chưa đủ kết luận nguyên nhân |
| 10:07 | Policy store timeout tăng từ gần 0 lên 11% | Lớp kiểm soát gặp trục trặc |
| 10:08 | HTTP 403 tăng ở luồng nhạy cảm | Có thể hệ thống đang fail closed; ảnh hưởng availability |
| 10:09 | Audit cho thấy 1 request lẽ ra deny lại được allow | Dấu hiệu vi phạm bất biến; phải xác minh ngay |
| 10:10 | Trace xác nhận đường fallback trả allow khi mất kết nối | Giả thuyết fail-open được củng cố mạnh |

Tại 10:07–10:08, alert độ sẵn sàng có thể là P1 tùy quy mô. Tại 10:09–10:10, sự kiện cấp quyền trái chính sách có khả năng thành P0 nếu liên quan tài nguyên nhạy cảm và đáp ứng tiêu chí sự cố nghiêm trọng. Không nên đợi số request vượt quyền đạt 100 mới báo động.

### 9.2. Hai cảnh báo bổ sung nhau

**Alert A — Khả dụng**

~~~text
P1 | production | invoice-api
11% policy lookup timeout trong 5 phút; HTTP 403 tăng.
Boundary: invoice-api -> policy-engine.
Tác động: yêu cầu hợp lệ có thể bị từ chối.
Owner: Invoice On-call; phối hợp Identity.
Bước đầu: kiểm tra policy store, retry và tình trạng fail-closed.
~~~

**Alert B — Bảo mật**

~~~text
P0 (chờ xác nhận phân loại incident) | production | policy-engine
Audit phát hiện quyết định allow không phù hợp với policy tại
boundary invoice-api -> policy-engine; trace liên quan có sẵn
trong hệ thống điều tra được phân quyền.
Tác động: nguy cơ truy cập hóa đơn sai tenant.
Owner: Security On-call + Identity.
Bước đầu: xác minh quyết định; chặn đường fallback allow;
đánh giá phạm vi truy cập, giữ chứng cứ và mở incident nếu xác nhận.
~~~

Thông báo B cần **link điều tra an toàn**, không đưa invoice_id, tenant ID nhạy cảm hoặc token vào notification chat công khai. Nếu hệ thống phát hiện đã xác nhận vi phạm trước khi gửi, bỏ câu "chờ xác nhận" và phân loại theo chính sách incident.

### 9.3. Thứ tự ứng cứu

1. **Acknowledge và phân vai:** một người điều phối; service owner và Security cùng xác minh phạm vi.
2. **Bảo vệ ranh giới:** vô hiệu fallback allow hoặc rollback phiên bản có lỗi sau khi kiểm tra đường rollback; mặc định deny cho tài nguyên nhạy cảm nếu không đánh giá được quyền.
3. **Xác minh bằng nhiều nguồn:** audit decision, trace có kiểm soát, policy version, diff cấu hình và log deployment; không dựa độc nhất vào một metric.
4. **Đánh giá tác động:** phạm vi tài nguyên/tenant và khoảng thời gian bị ảnh hưởng; chuyển quy trình xử lý dữ liệu nhạy cảm theo chính sách nội bộ.
5. **Khôi phục và giám sát:** lỗi timeout giảm, không còn allow trái policy, SLO trở lại, pipeline audit hoạt động.
6. **Hậu kiểm:** xác định nguyên nhân, thêm kiểm thử fail-closed, rule theo dõi fallback, diễn tập rollback và review mức độ phù hợp của alert.

**Bài học chính:** cùng một trục trặc có thể tạo alert availability lẫn security. Độ nghiêm trọng của chúng xuất phát từ **mục tiêu bị tác động**, chứ không phải số lượng thông báo. Việc xây dựng alert có ngữ cảnh giúp con người ứng cứu đúng bất biến bảo mật tại trust boundary.

## 10. Sai lầm phổ biến và cách cải thiện

| Thiết kế thiếu hiệu quả | Hệ quả | Cải thiện |
| --- | --- | --- |
| "Error occurred" không có số liệu, owner hoặc link | Người trực phải tìm từ đầu | Có metric, phạm vi, mức độ, route và runbook |
| Mọi HTTP 4xx đều được đánh dấu critical | Ồn ào khi hệ thống từ chối đúng | Phân loại expected deny và policy violation riêng |
| Rule dựa trên một spike cực ngắn | Flapping, đánh thức không cần thiết | Dùng cửa sổ, ngưỡng mẫu, xác nhận qua nhiều tín hiệu |
| Tất cả lỗi hạ tầng đều page cùng mức | Mất khả năng ưu tiên | Đánh giá tác động tới SLO và security objective |
| Gắn request_id/user_id vào alert fingerprint | Một incident thành nhiều nghìn alert | Group theo service + symptom + phạm vi; ID nằm ở hệ thống truy vấn |
| Im lặng telemetry được hiểu là bình thường | Mù giám sát đúng lúc cần nhất | Heartbeat và alert độc lập cho collector/rule/receiver |
| Raw request hoặc token vào notification | Lộ dữ liệu qua công cụ on-call | Giảm dữ liệu trong payload, RBAC cho chứng cứ |
| Auto-resolve chỉ vì metric quay về 0 | Bỏ sót tác động kéo dài, dữ liệu đã bị lộ | Xác minh khôi phục và tiếp tục điều tra hậu quả bảo mật |
| Silence vô thời hạn hoặc không có owner | Kiểm soát bị vô hiệu lâu dài | Silence có thời hạn, lý do, người duyệt, audit và review |

## 11. Đo chất lượng hệ thống cảnh báo

Một hệ thống cảnh báo tốt cần đo cả **tốc độ phản ứng** lẫn **chất lượng tín hiệu**:

- **Time to detect (TTD):** từ lúc hiện tượng bắt đầu đến khi rule phát hiện; cần phân biệt thời điểm thực tế với thời điểm telemetry đến.
- **Time to acknowledge (TTA):** từ khi gửi cảnh báo đến khi người có trách nhiệm nhận.
- **Time to mitigate/restore:** từ phát hiện đến khi ngăn tác động tiếp diễn và khôi phục dịch vụ; hai mốc có thể khác nhau.
- **Actionable alert ratio:** tỷ lệ alert tạo ra hành động hợp lý, dựa trên định nghĩa đã thống nhất.
- **False positive rate:** alert báo động khi điều kiện/tác động thực tế không đúng; đánh giá kèm nguyên nhân rule.
- **Missed critical events:** các vi phạm nghiêm trọng có bằng chứng nhưng không được báo hoặc báo quá muộn.
- **Repeat/noise rate:** số thông báo trùng lặp, số lần escalation không cần thiết, số lần silence kéo dài.
- **Coverage of controls:** mỗi trust boundary và bất biến quan trọng có cơ chế phát hiện và owner không?

Không tối ưu chỉ bằng cách giảm số lượng alert. Xóa những rule phát hiện vi phạm bảo mật nghiêm trọng sẽ làm bảng thống kê "ít nhiễu" nhưng giảm năng lực phòng thủ. Cần cân bằng giữa thời gian nhận biết, độ chính xác, phạm vi bao phủ và công sức trực vận hành.

## 12. Bài tập ứng dụng

### Bài tập A — Phân loại tín hiệu

Hãy chọn có nên page, mở ticket hay chỉ lưu telemetry, đồng thời ghi rõ **mục tiêu bị ảnh hưởng**, **severity dự kiến**, **confidence** và **bằng chứng cần thu thập**:

1. Trong production, 3.000 request truy cập trái phép bị từ chối đúng policy trong 5 phút, cao gấp 20 lần baseline.
2. Một request đã được xác minh có thể đọc thông tin tenant khác do fallback allow.
3. p95 latency của endpoint báo cáo tăng từ 300 ms lên 450 ms, vẫn dưới SLO 800 ms.
4. Hệ thống audit ngừng nhận event từ policy engine trong 8 phút dù application còn traffic.
5. Dịch vụ checkout có error ratio 2% trong 5 phút và 1 giờ, SLO 99,9%; có lượng request đủ lớn.

**Gợi ý tự kiểm:** (1) có thể là tín hiệu tấn công cần triage, nhưng deny đúng là kiểm soát hoạt động; (2) là vi phạm security objective nghiêm trọng; (3) nên xem xu hướng trước khi page; (4) cần cảnh báo về blind spot và xác minh nguồn; (5) burn rate khoảng 20x, cần on-call theo chính sách SLO.

### Bài tập B — Viết một alert hành động được

Tạo một mô tả alert cho tình huống **policy store không truy cập được, ứng dụng chuyển sang deny-by-default**. Tối thiểu phải có:

- Tên rule, điều kiện kích hoạt, cửa sổ thời gian và giả định dữ liệu.
- Service, environment, boundary liên quan, tác động availability và chứng cứ fail-closed.
- Severity có lập luận, confidence, owner, kênh escalation và runbook.
- Dashboard/trace query truy xuất bằng quyền phù hợp.
- Cách thử tín hiệu và điều kiện để resolve.

Sau đó mở rộng tình huống: nếu phát hiện fallback **allow** trái chính sách, phải thay đổi những trường nào, kênh ứng cứu nào phải được thêm, và chứng cứ nào phải được giữ?

### Checklist trước khi bật rule trong production

- [ ] Alert gắn với SLO, bất biến bảo mật hoặc rủi ro được mô tả rõ.
- [ ] Tín hiệu có nguồn tin cậy, ngưỡng/cửa sổ hợp lý, xử lý trường hợp thiếu dữ liệu.
- [ ] Severity phản ánh tác động và tính cấp bách; confidence được phân biệt riêng.
- [ ] Ngữ cảnh có thời gian, service, môi trường, phạm vi, owner và liên kết điều tra.
- [ ] Payload không chứa thông tin xác thực, dữ liệu cá nhân hoặc chi tiết nhạy cảm không cần thiết.
- [ ] Group/dedup, routing, escalation, silence và resolve có quy tắc và đã được thử.
- [ ] Runbook đưa ra bước xác minh, bảo vệ trust boundary và khôi phục an toàn.
- [ ] Đã kiểm thử cả lỗi thật, nhiễu, mất telemetry và lỗi gửi notification.

**Ghi nhớ:** Alert tốt là một chỉ dẫn ứng cứu dựa trên bằng chứng. Ngữ cảnh giải thích *đang xảy ra điều gì và ở đâu*; severity giải thích *vì sao cần phản ứng nhanh đến vậy*; owner và runbook biến tín hiệu thành hành động bảo vệ hệ thống.

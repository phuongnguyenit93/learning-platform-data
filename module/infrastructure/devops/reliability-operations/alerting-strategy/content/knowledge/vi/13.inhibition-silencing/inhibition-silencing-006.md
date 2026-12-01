# Kiểm soát quyền tạm tắt và lưu lịch sử thao tác

Silence giúp đội vận hành tạm ngừng gửi notification cho một nhóm alert đã biết, chẳng hạn trong thời gian bảo trì hoặc khi một sự cố đang được xử lý theo kế hoạch. Nhưng một silence quá rộng, không có thời hạn hoặc do người không có thẩm quyền tạo ra có thể che mất cảnh báo của một sự cố mới. Vì vậy, quyền tạo, thay đổi và kết thúc silence phải được kiểm soát; mỗi thao tác cần có lý do, phạm vi, người chịu trách nhiệm và lịch sử đủ để kiểm toán.

Trong DEVOPS_ALERTING_STRATEGY, silence là cơ chế giảm nhiễu ở notification pipeline. Nó không làm điều kiện alert trở thành bình thường, không sửa metric và không chứng minh dịch vụ đã phục hồi. Cần phân biệt silence với inhibition, thiết kế quyền theo vai trò, đặt giới hạn phạm vi và thời hạn, ghi nhận mọi thao tác vào audit trail độc lập, rồi kiểm thử cả đường tạo silence lẫn khả năng phát hiện sự cố trong thời gian bị tạm tắt.

## 1. Silence làm gì và không làm gì?

Trong Alertmanager, một silence là một quy tắc có thời điểm bắt đầu, thời điểm kết thúc và tập matcher. Alert có các label khớp với toàn bộ matcher của silence sẽ không tạo notification trong thời gian silence còn hiệu lực.

Silence có thể hữu ích khi:

- Đội vận hành đã lên lịch bảo trì một dịch vụ, cluster hoặc khu vực và biết trước những alert dự kiến xuất hiện.
- Một sự cố đã được xác nhận, đội trực đang xử lý và các notification lặp cùng một triệu chứng không còn giúp ích.
- Một thay đổi có kiểm soát tạo ra cảnh báo đã biết trong một khoảng ngắn, có owner và thời điểm kết thúc cụ thể.
- Một hệ thống thử nghiệm cần tạm ngừng notification trong một phiên kiểm tra đã được phê duyệt.

Silence không:

- Tắt hoặc xóa alert rule.
- Ngừng thu thập metrics, logs, traces hay events.
- Chuyển alert từ `firing` sang `resolved`.
- Tự acknowledge incident hoặc xác nhận có người đang xử lý.
- Bảo đảm mọi notification liên quan đều bị chặn nếu matcher không khớp chính xác.
- Thay thế việc sửa một cảnh báo sai ngưỡng hoặc một integration gửi trùng.

Ví dụ, khi silence matcher `service="checkout"` đang hoạt động, alert của checkout vẫn có thể firing và hiển thị trong Alertmanager; notification phù hợp với matcher bị chặn. Nếu một lỗi mới xuất hiện trong cùng dịch vụ, nó cũng có thể bị silence. Vì vậy, phạm vi silence phải đủ hẹp để chỉ chặn các alert dự kiến.

## 2. Phân biệt silence, inhibition và mute time interval

Ba cơ chế này đều có thể làm notification không được gửi, nhưng mục đích khác nhau:

| Cơ chế | Cách hoạt động | Trường hợp sử dụng |
|---|---|---|
| Silence | Người có quyền tạo quy tắc tạm thời theo matcher, có thời hạn cụ thể | Bảo trì đã lên lịch hoặc suppression có owner |
| Inhibition | Quy tắc cấu hình chặn notification của alert đích khi alert nguồn đang firing và các nhãn `equal` khớp | Giảm cảnh báo triệu chứng khi đã có cảnh báo nguyên nhân/cấp cao hơn |
| Mute time interval | Lịch thời gian được cấu hình trong route để không gửi notification trong các khoảng định trước | Không gửi cảnh báo không khẩn cấp ngoài giờ hoặc trong cửa sổ vận hành đã thống nhất |

Silence thường là thao tác theo từng tình huống; inhibition là logic quan hệ giữa alert; mute time interval là lịch theo route. Không dùng silence thay cho một chính sách inhibition có tính lặp lại, và không dùng mute interval để che page cần phản ứng ngay.

Một alert bị inhibit vẫn tồn tại và có thể được xem trong hệ thống. Một alert bị silence cũng vẫn có trạng thái riêng. Khi điều tra, phải biết notification bị chặn bởi cơ chế nào, matcher hoặc rule nào và trong khoảng thời gian nào.

## 3. Phân loại quyền thao tác silence

Không nên cấp quyền quản trị Alertmanager cho mọi người chỉ vì họ cần tạm ngừng một notification. Hãy tách các quyền theo công việc:

| Quyền | Khả năng | Đối tượng thường được cấp |
|---|---|---|
| `silence:read` | Xem silence đang hoạt động, đã hết hạn và thông tin liên quan | Người trực, SRE, chủ sở hữu dịch vụ |
| `silence:create` | Tạo silence mới trong phạm vi được phép | Người trực đã được đào tạo, service owner |
| `silence:update` | Điều chỉnh thời gian hoặc matcher của silence hiện có | Người tạo hoặc người được ủy quyền; thao tác cần audit |
| `silence:expire` | Kết thúc sớm một silence | Người trực phụ trách, incident commander hoặc approver |
| `silence:approve` | Phê duyệt silence vượt phạm vi hoặc thời lượng thông thường | Service owner, SRE lead hoặc người quản lý thay đổi |
| `silence:admin` | Quản lý chính sách, quyền, tích hợp và cấu hình hệ thống | Nhóm quản trị nền tảng cảnh báo |

Tên quyền trong bảng là mô hình phân quyền gợi ý, không phải tên quyền tích hợp sẵn của Alertmanager. Alertmanager cung cấp API và cơ chế silence; RBAC chi tiết, xác thực người dùng và quy trình phê duyệt thường phải được thực hiện ở lớp nền tảng, reverse proxy, API gateway hoặc workflow nội bộ.

### Nguyên tắc least privilege

- Người trực có thể tạo silence ngắn trong phạm vi service/team mà họ đang phụ trách.
- Người dùng thông thường có thể gửi yêu cầu silence nhưng không nhất thiết được áp dụng trực tiếp.
- Silence ảnh hưởng nhiều dịch vụ, toàn môi trường production hoặc toàn khu vực cần approver có thẩm quyền rộng hơn.
- Chỉ nhóm quản trị được thay đổi cấu hình matcher, route, inhibition và chính sách mặc định.
- Không dùng tài khoản chia sẻ cho mọi người; cần xác định actor cá nhân hoặc service identity khi ghi audit.
- Quyền tạm thời phải hết hạn và được rà soát định kỳ; thu hồi quyền khi người dùng đổi vai trò hoặc rời nhóm.

## 4. Bảo vệ API và giao diện quản lý silence

Không công khai trực tiếp API quản trị Alertmanager ra Internet hoặc mạng người dùng không tin cậy. Đặt endpoint sau lớp xác thực và phân quyền phù hợp với hạ tầng. Có thể dùng reverse proxy hoặc API gateway để:

1. Xác thực người dùng bằng SSO/OIDC hoặc cơ chế danh tính nội bộ.
2. Ánh xạ nhóm/role sang quyền đọc, tạo, sửa, kết thúc và phê duyệt silence.
3. Giới hạn quyền theo service, environment, team hoặc matcher được phép.
4. Áp dụng rate limit, kiểm tra payload và giới hạn thời gian silence.
5. Ghi lại request, actor, kết quả, IP/identity nguồn theo chính sách bảo mật.
6. Chuyển thao tác nhạy cảm qua workflow có phê duyệt trước khi gọi API Alertmanager.

Alertmanager không phải hệ thống quản trị danh tính doanh nghiệp đầy đủ. Nếu chỉ dựa vào `createdBy` trong payload silence, không thể coi đó là bằng chứng xác thực người thao tác. Lớp gateway phải lấy actor từ danh tính đã xác thực, không tin một trường `createdBy` tùy ý do client gửi lên.

Các endpoint API v2 thường dùng gồm:

```text
GET    /api/v2/silences          Xem danh sách silence
POST   /api/v2/silences          Tạo silence
DELETE /api/v2/silence/{id}      Kết thúc/xóa silence theo ID
```

Đường dẫn và hành vi chi tiết phụ thuộc phiên bản Alertmanager. Hãy xác minh API version đang triển khai và bảo vệ mọi endpoint thay đổi trạng thái. Nếu có nhiều Alertmanager replica, dùng cơ chế HA và endpoint chính thức của cụm; không gọi trực tiếp một node riêng theo cách làm mất đồng bộ silence.

## 5. Giới hạn phạm vi bằng matcher cụ thể

Matcher xác định alert nào bị silence. Tất cả matcher trong một silence phải cùng khớp với alert. Các phép so sánh thường gặp:

| Cú pháp | Ý nghĩa | Ví dụ |
|---|---|---|
| `=` | Bằng chính xác | `service="checkout"` |
| `!=` | Không bằng | `environment!="staging"` |
| `=~` | Khớp biểu thức chính quy | `region=~"ap-southeast-1|ap-southeast-2"` |
| `!~` | Không khớp biểu thức chính quy | `team!~"sandbox|demo"` |

Một silence chỉ có `service="checkout"` có thể chặn mọi alert của checkout trong mọi môi trường và khu vực nếu các label đó không được giới hạn. Một phạm vi hẹp hơn có thể gồm:

```text
service="checkout"
environment="production"
region="ap-southeast-1"
alertname="CheckoutDeploymentNoise"
```

Không thêm matcher chỉ để làm silence trông cụ thể; mỗi matcher phải phản ánh đúng phạm vi cần tạm ngừng. Trước khi áp dụng, hãy xem trước danh sách alert hiện đang khớp và xác nhận alert nào sẽ bị chặn. Nếu hệ thống hỗ trợ preview, dùng preview; nếu không, truy vấn danh sách alert theo cùng matcher ở một công cụ kiểm tra độc lập.

### Tránh matcher quá rộng hoặc không có tác dụng

- Không tạo silence production chỉ với `environment!="dev"` nếu mục tiêu là một service cụ thể.
- Không dùng regex rộng như `service=~".*"` để tắt hàng loạt alert.
- Không bỏ qua environment hoặc region khi các nhóm này có owner và lịch trực khác nhau.
- Không dùng matcher theo pod/container có vòng đời ngắn nếu mục tiêu là bảo trì service; alert instance mới có thể không khớp.
- Không dùng nhãn có cardinality cao hoặc không ổn định làm phạm vi duy nhất nếu nó khiến silence không áp dụng cho các alert liên quan.
- Không tạo silence không có matcher có ý nghĩa hoặc matcher luôn khớp mọi alert.

## 6. Quy định thời hạn và gia hạn

Mỗi silence cần có `startsAt` và `endsAt`. Thời hạn phải gắn với một hoạt động cụ thể, không để silence vô thời hạn. Một chính sách tham khảo:

| Phạm vi | Thời hạn mặc định gợi ý | Điều kiện gia hạn |
|---|---:|---|
| Một alert instance hoặc một triệu chứng đơn lẻ | 30–60 phút | Người trực xác nhận vẫn đang xử lý và matcher còn đúng |
| Một service trong cửa sổ bảo trì | Theo lịch thay đổi đã duyệt | Change owner xác nhận công việc chưa hoàn tất và xin gia hạn |
| Nhiều service hoặc một region | Thời lượng ngắn theo change window | Cần approver cấp service/platform và đánh giá blast radius |
| Production diện rộng | Chỉ trong cửa sổ đã phê duyệt, có người điều phối | Phê duyệt bổ sung và có phương án giám sát thay thế |

Các thời lượng chỉ là gợi ý; tổ chức phải chọn giới hạn phù hợp với quy trình change và lịch trực. Khi gia hạn, không nên âm thầm ghi đè thời gian cũ. Hãy tạo audit event mới ghi thời gian trước/sau, lý do, người yêu cầu, người duyệt và thời điểm hết hạn mới.

### Không tự động gia hạn vô hạn

Một job tự động có thể gia hạn silence khi deployment kéo dài, nhưng phải có giới hạn tổng thời gian và điều kiện dừng. Nếu công việc vượt cửa sổ đã duyệt, yêu cầu approver xác nhận lại. Cần có cảnh báo khi silence sắp hết hoặc đã vượt thời hạn dự kiến mà change chưa hoàn tất.

### Kết thúc sớm

Khi bảo trì hoàn tất hoặc sự cố đã ổn định, người sở hữu nên kết thúc silence sớm thay vì chờ tới `endsAt`. Việc kết thúc sớm cũng phải được ghi audit. Nếu silence hết hạn tự nhiên, ghi nhận expiry event từ hệ thống giám sát hoặc đồng bộ định kỳ để timeline đầy đủ.

## 7. Quy trình tạo silence có kiểm soát

Một workflow có thể gồm các bước sau:

1. **Yêu cầu:** người dùng chọn service, môi trường, region, alert type, lý do, thời gian bắt đầu/kết thúc và ticket/change reference.
2. **Xác thực:** hệ thống xác định actor từ SSO hoặc service identity, kiểm tra nhóm và quyền.
3. **Kiểm tra phạm vi:** validate matcher, hiển thị các alert hiện đang khớp và ước lượng blast radius.
4. **Kiểm tra thời hạn:** từ chối thời gian vô hạn, quá giới hạn hoặc nằm ngoài change window nếu không có quyền đặc biệt.
5. **Phê duyệt:** yêu cầu approver khi phạm vi rộng, thời hạn dài hoặc ảnh hưởng production quan trọng.
6. **Áp dụng:** gateway ghi audit request trước, sau đó gọi API Alertmanager tạo silence; lưu silence ID trả về.
7. **Xác minh:** đọc lại silence từ API, xác nhận matcher, startsAt, endsAt, createdBy và comment khớp yêu cầu.
8. **Theo dõi:** hiển thị silence đang hoạt động, owner, thời gian còn lại và cảnh báo sắp hết hạn.
9. **Kết thúc:** người sở hữu expire silence khi xong; hệ thống ghi kết quả và xác minh trạng thái mới.

```mermaid
flowchart TD
    A[Người dùng yêu cầu silence] --> B[Xác thực actor và quyền]
    B --> C{Matcher và thời hạn hợp lệ?}
    C -- Không --> D[Từ chối và ghi audit]
    C -- Có --> E[Preview phạm vi alert]
    E --> F{Cần phê duyệt?}
    F -- Có --> G[Approver xác nhận]
    G --> H{Được duyệt?}
    H -- Không --> D
    H -- Có --> I[Ghi audit và gọi Alertmanager API]
    F -- Không --> I
    I --> J[Đọc lại và xác minh silence]
    J --> K[Theo dõi owner và expiry]
    K --> L[Expire hoặc hết hạn]
    L --> M[Ghi audit kết thúc]
```

Nếu API tạo silence thành công nhưng hệ thống audit không ghi được kết quả, cần xử lý theo thiết kế nhất quán: không để một thao tác thay đổi trạng thái không có audit. Có thể dùng workflow/outbox để ghi yêu cầu trước, lưu phản hồi API sau và có reconciliation khi request timeout không rõ kết quả.

## 8. Phê duyệt theo phạm vi và rủi ro

Không phải mọi silence đều cần hai người phê duyệt; quy trình quá nặng có thể khiến đội trực tìm cách обход hệ thống. Hãy áp dụng phê duyệt theo rủi ro:

| Điều kiện | Chính sách gợi ý |
|---|---|
| Một alert cụ thể, một service, thời hạn ngắn, người trực thuộc owner | Cho phép người trực tạo và tự chịu trách nhiệm |
| Nhiều alert trong cùng service hoặc kéo dài qua nhiều ca | Cần service owner hoặc on-call lead xác nhận |
| Nhiều service, nhiều region hoặc matcher regex rộng | Cần approver cấp platform/SRE và preview phạm vi |
| Production diện rộng hoặc silence page quan trọng | Cần phê duyệt kép, change/incident reference và giám sát thay thế |
| Silence khẩn cấp để xử lý page storm | Cho phép break-glass có giới hạn, ghi audit bắt buộc và hậu kiểm sau sự kiện |

Approver không nên là chính người tạo đối với các trường hợp cần phê duyệt kép. Approval phải gắn với nội dung cụ thể: matcher, thời hạn và lý do. Nếu nội dung thay đổi sau khi duyệt, phải phê duyệt lại.

## 9. Break-glass: quyền khẩn cấp có kiểm soát

Trong một page storm, người trực có thể cần tạm tắt một nhóm notification ngay để xử lý tình huống. Quyền break-glass có thể giúp giảm thời gian phản ứng, nhưng dễ bị lạm dụng nếu không giới hạn.

Chính sách break-glass nên quy định:

- Chỉ một nhóm trực hoặc incident commander được kích hoạt.
- Phạm vi mặc định hẹp; nếu cần rộng hơn, phải chọn lý do và xác nhận blast radius.
- Thời hạn ngắn, tự hết hạn và không tự gia hạn.
- Actor được xác thực; ghi lại lý do, incident ID và thao tác đã thực hiện.
- Gửi thông báo tới owner/approver khi break-glass được sử dụng.
- Hậu kiểm trong thời hạn nội bộ đã quy định; xem xét mọi alert có thể bị che trong thời gian đó.

Break-glass không phải tài khoản dùng chung hoặc cách bỏ qua audit. Không được xóa dấu vết vì thao tác được thực hiện trong tình huống khẩn cấp.

## 10. Lưu lịch sử thao tác bằng audit trail độc lập

Các trường `createdBy` và `comment` trong silence giúp mô tả người tạo và lý do, nhưng không nên coi chúng là audit trail bất biến. Người gọi API có thể gửi nội dung trường; trạng thái silence có thể thay đổi hoặc hết hạn; thông tin về approval, IP, kết quả và lý do kết thúc thường cần được lưu ở hệ thống audit riêng.

Một audit event cho thao tác silence nên lưu tối thiểu:

| Trường | Nội dung |
|---|---|
| `audit_event_id` | ID duy nhất của thao tác |
| `action` | `silence.requested`, `approved`, `created`, `updated`, `expired`, `expired_early`, `rejected` |
| `actor_id` / `actor_type` | Người hoặc service identity thực hiện |
| `approver_id` | Người phê duyệt nếu có |
| `silence_id` | ID do Alertmanager trả về |
| `matchers` | Toàn bộ matcher được áp dụng |
| `starts_at` / `ends_at` | Thời gian hiệu lực đã yêu cầu và đã xác minh |
| `reason` | Lý do nghiệp vụ và incident/change reference |
| `scope_preview` | Số lượng/nhóm alert dự kiến bị ảnh hưởng nếu có |
| `request_id` | ID liên kết request qua gateway và backend |
| `occurred_at` / `recorded_at` | Thời điểm thao tác và thời điểm audit nhận event |
| `result` | Thành công, thất bại, bị từ chối hoặc không xác định |
| `before` / `after` | Giá trị trước và sau khi cập nhật |
| `source_ip` / `client` | Thông tin nguồn theo chính sách bảo mật |

Các hành động cần ghi gồm cả yêu cầu bị từ chối và thao tác thất bại, không chỉ thao tác thành công. Điều này giúp phát hiện người dùng thử vượt quyền, matcher không hợp lệ hoặc integration lỗi.

### Ví dụ audit event

```json
{
  "audit_event_id": "aud-20261201-0182",
  "action": "silence.created",
  "actor_id": "user-ops-17",
  "actor_type": "human",
  "approver_id": "sre-lead-04",
  "silence_id": "silence-7f21a9",
  "matchers": [
    {"name": "service", "value": "checkout", "isRegex": false, "isEqual": true},
    {"name": "environment", "value": "production", "isRegex": false, "isEqual": true},
    {"name": "alertname", "value": "CheckoutDeploymentNoise", "isRegex": false, "isEqual": true}
  ],
  "starts_at": "2026-12-01T10:00:00Z",
  "ends_at": "2026-12-01T11:00:00Z",
  "reason": "Bảo trì theo change CHG-1842",
  "request_id": "req-a91d33",
  "occurred_at": "2026-12-01T09:58:20Z",
  "recorded_at": "2026-12-01T09:58:20.120Z",
  "result": "success"
}
```

Đây là schema ví dụ cho audit service, không phải payload chuẩn bắt buộc của Alertmanager. Lưu actor lấy từ danh tính đã xác thực và lưu matcher thực tế được API chấp nhận, không chỉ matcher người dùng đã nhập.

## 11. Lưu audit theo cách chống sửa đổi trái phép

Audit trail cần append-only về mặt vận hành: người dùng thông thường không được sửa hoặc xóa event cũ. Các biện pháp có thể gồm:

- Ghi event vào kho tập trung với quyền ghi chỉ dành cho audit service.
- Tách quyền đọc audit khỏi quyền tạo silence; service owner có thể xem nhưng không sửa lịch sử.
- Dùng storage có retention lock hoặc cơ chế immutable phù hợp yêu cầu tổ chức nếu cần bằng chứng chống sửa đổi.
- Ghi log quản trị kho audit vào một hệ thống độc lập để phát hiện thao tác xóa hoặc thay đổi quyền.
- Đồng bộ thời gian và giữ cả thời điểm xảy ra lẫn thời điểm ghi nhận.
- Sao lưu và kiểm thử khả năng khôi phục, tìm kiếm theo actor, silence ID, service và khoảng thời gian.
- Có quy trình xử lý dữ liệu cá nhân và thời hạn lưu phù hợp chính sách bảo mật.

Không nhất thiết phải dùng blockchain hoặc một hệ thống phức tạp. Điều quan trọng là quyền sửa/xóa bị hạn chế, thao tác quản trị có audit riêng và lịch sử có thể được kiểm tra độc lập.

## 12. API tạo silence và xác minh kết quả

Ví dụ payload tạo silence qua API v2:

```json
{
  "matchers": [
    {"name": "service", "value": "checkout", "isRegex": false, "isEqual": true},
    {"name": "environment", "value": "production", "isRegex": false, "isEqual": true},
    {"name": "alertname", "value": "CheckoutDeploymentNoise", "isRegex": false, "isEqual": true}
  ],
  "startsAt": "2026-12-01T10:00:00Z",
  "endsAt": "2026-12-01T11:00:00Z",
  "createdBy": "alerting-gateway",
  "comment": "CHG-1842: bảo trì checkout production; owner checkout-oncall"
}
```

Ví dụ gọi API:

```bash
curl --fail-with-body \
  --request POST \
  --header 'Content-Type: application/json' \
  --data @silence-request.json \
  https://alertmanager.example/api/v2/silences
```

Địa chỉ trên chỉ là ví dụ. Không đặt credential trong file payload hoặc command history; dùng cơ chế xác thực của gateway và secret manager. Với phiên bản curl cũ không hỗ trợ `--fail-with-body`, dùng tùy chọn tương thích đã được tổ chức chuẩn hóa.

Sau khi API trả về silence ID, gọi API đọc danh sách/chi tiết để xác minh matcher, thời gian, trạng thái và comment. Lưu phản hồi cùng request ID vào audit trail. Nếu request timeout và không rõ server đã tạo silence hay chưa, hãy tìm theo matcher, thời gian và metadata trước khi gửi lại để tránh tạo bản sao.

## 13. Theo dõi silence đang hoạt động và cảnh báo rủi ro

Một dashboard quản lý silence nên cho biết:

- Silence ID, người tạo, approver, owner và lý do.
- Service, environment, region, alertname và matcher đầy đủ.
- Thời điểm bắt đầu, kết thúc và thời gian còn lại.
- Số alert đang khớp hoặc số notification đang bị chặn nếu hệ thống có thể tính đáng tin cậy.
- Ticket/change/incident reference.
- Silence nào sắp hết hạn, quá thời hạn dự kiến hoặc không có owner.
- Lịch sử gia hạn, kết thúc sớm, bị từ chối và lỗi API.

Các cảnh báo quản trị hữu ích:

| Điều kiện | Hành động |
|---|---|
| Silence production sắp hết hạn | Thông báo owner để xác nhận bảo trì đã xong hoặc xin gia hạn |
| Silence hết hạn nhưng alert vẫn firing | Xác nhận notification đã được khôi phục và sự cố còn tồn tại hay không |
| Silence có thời hạn vượt giới hạn chính sách | Từ chối hoặc yêu cầu phê duyệt cấp cao hơn |
| Silence matcher quá rộng | Chặn tạo hoặc yêu cầu approval và preview bổ sung |
| Silence không có ticket/change reference | Yêu cầu bổ sung lý do và owner |
| Số lượng silence hoạt động tăng bất thường | Điều tra page fatigue, cảnh báo sai hoặc hành vi lạm dụng |
| Audit event không được ghi | Dừng thao tác thay đổi tiếp theo hoặc đưa vào hàng đợi kiểm soát có thể đối soát |

Không để dashboard quản lý silence bị phụ thuộc hoàn toàn vào chính các alert đang bị silence. Pipeline audit và giám sát silence cần có đường cảnh báo độc lập.

## 14. Quy trình rà soát và thu hồi quyền

Quyền tạo silence nên được rà soát định kỳ và khi có thay đổi nhân sự hoặc trách nhiệm:

1. Lấy danh sách user/group đang có quyền create, update, expire và approve.
2. Đối chiếu với team ownership, lịch trực và trách nhiệm hiện tại.
3. Thu hồi quyền rộng hoặc quyền không còn cần thiết.
4. Kiểm tra tài khoản service, token và credential đã hết hạn hoặc không còn sử dụng.
5. Xem lại lịch sử silence dài, silence lặp lại thường xuyên và silence không có ticket reference.
6. Đánh giá các trường hợp break-glass và bảo đảm đã có hậu kiểm.
7. Ghi nhận kết quả rà soát và người phê duyệt.

Một nhóm có quyền xem silence không nhất thiết cần quyền tạo silence. Một người có quyền tạo silence ngắn trong service của mình không nhất thiết có quyền silence toàn bộ production. Phân quyền theo phạm vi giúp giảm nguy cơ một thao tác nhầm che toàn bộ khả năng phát hiện.

## 15. Kiểm thử quyền, thời hạn và audit trail

Trước khi đưa workflow vào production, hãy kiểm thử các tình huống sau:

1. **Người không có quyền:** thử tạo silence; hệ thống từ chối và ghi audit event `rejected`.
2. **Người có quyền trong phạm vi:** tạo silence cho service được giao; xác nhận matcher và thời hạn đúng.
3. **Vượt phạm vi:** người thuộc team A yêu cầu silence service của team B; xác nhận bị từ chối hoặc chuyển approver.
4. **Matcher quá rộng:** thử regex hoặc matcher bao phủ nhiều service; xác nhận preview và approval policy được áp dụng.
5. **Thời hạn không hợp lệ:** gửi `endsAt` trước `startsAt`, thời hạn quá dài hoặc không có expiry; xác nhận validate thất bại.
6. **Phê duyệt kép:** người tạo và approver là cùng một actor; xác nhận workflow từ chối nếu chính sách yêu cầu hai người khác nhau.
7. **Gia hạn:** cập nhật thời hạn; xác nhận có event before/after, lý do và approver.
8. **Kết thúc sớm:** expire silence; xác nhận trạng thái được đọc lại và audit ghi actor cùng thời điểm.
9. **Hết hạn tự nhiên:** để silence tới `endsAt`; xác nhận hệ thống ghi nhận expiry và notification có thể được gửi lại nếu alert vẫn firing.
10. **API timeout:** mô phỏng request timeout sau khi server có thể đã xử lý; xác nhận reconciliation tránh tạo silence trùng.
11. **Audit service lỗi:** mô phỏng kho audit không khả dụng; xác nhận workflow không âm thầm áp dụng silence không có dấu vết.
12. **Alert mới trong phạm vi:** tạo alert mới khớp matcher trong lúc silence hoạt động; xác nhận người vận hành thấy được alert bị suppression và hiểu phạm vi.
13. **HA và đồng bộ:** kiểm tra silence được nhìn thấy nhất quán qua các replica/endpoint theo kiến trúc triển khai.
14. **Thu hồi quyền:** bỏ user khỏi group; xác nhận các request tiếp theo bị từ chối.
15. **Kiểm tra audit:** dựng timeline từ request, approval, API response, update, expiry và đối chiếu với thao tác thực tế.

Sau diễn tập, đo số silence bị từ chối, số silence quá hạn, tỷ lệ gia hạn, số alert bị chặn, lỗi audit, độ trễ đồng bộ và số lần phát hiện sự cố bị chậm do silence. Dùng kết quả để điều chỉnh quyền, thời hạn mặc định, matcher policy và quy trình phê duyệt.

## 16. Mẫu chính sách tạm tắt cảnh báo

Có thể dùng mẫu này cho từng yêu cầu silence:

```text
Silence request ID:
Người yêu cầu / actor identity:
Team và service owner:
Approver (nếu cần):
Lý do nghiệp vụ:
Incident / change / maintenance reference:
Alertmanager cluster/environment:
Matchers đầy đủ:
Phạm vi alert dự kiến bị ảnh hưởng:
StartsAt (UTC):
EndsAt (UTC):
Thời hạn tối đa theo policy:
Hành động thay thế để theo dõi sức khỏe dịch vụ:
Kênh cảnh báo dự phòng nếu cần:
Điều kiện gia hạn:
Điều kiện kết thúc sớm:
Silence ID từ Alertmanager:
Kết quả xác minh sau khi tạo:
Audit event IDs:
Người xác nhận khi hết hạn:
Kết quả hậu kiểm:
```

Trước khi chấp nhận một silence, hãy xác nhận người tạo có quyền trong đúng phạm vi, matcher chỉ khớp các alert dự kiến, thời hạn có giới hạn, lý do và owner rõ ràng, approval được áp dụng theo rủi ro, và audit trail ghi lại cả yêu cầu lẫn kết quả. Khi các điều kiện này được đáp ứng, silence giảm nhiễu trong thời gian cần thiết mà vẫn giữ được khả năng điều tra, kiểm toán và khôi phục cảnh báo đúng lúc.

# Rà soát khả năng lợi dụng tạm tắt để che giấu sự cố

Tạm tắt hoặc giảm thông báo cảnh báo là thao tác vận hành cần thiết khi bảo trì, diễn tập, xử lý một đợt nhiễu đã được xác nhận hoặc thực hiện thay đổi có kiểm soát. Nhưng cùng một khả năng đó có thể bị lạm dụng để che giấu sự cố: một người có quyền tạo silence quá rộng, kéo dài thời hạn, tắt rule quan trọng hoặc thay đổi route để đội trực không nhận được tín hiệu khi dịch vụ suy giảm.

Trong chiến lược `DEVOPS_ALERTING_STRATEGY`, cần xem mọi thao tác làm giảm khả năng thông báo như một thay đổi có rủi ro bảo mật và độ tin cậy. Mục tiêu là cho phép giảm nhiễu đúng lúc, đồng thời giữ được khả năng quan sát, dấu vết kiểm toán và cơ chế phát hiện độc lập. Bài học này hướng dẫn nhận diện cách lạm dụng, thiết kế quyền hạn và thời hạn, giám sát thay đổi, kiểm tra dấu hiệu che giấu và xử lý khi phát hiện suppression bất thường.

## 1. Phân biệt các cách làm giảm cảnh báo

Không phải mọi thao tác “tạm tắt” đều có cùng tác động. Trước khi rà soát, cần biết chính xác cơ chế nào đang được dùng.

| Cơ chế | Tác động chính | Dữ liệu cảnh báo còn được đánh giá? | Rủi ro nếu lạm dụng |
| --- | --- | --- | --- |
| Silence trong Alertmanager | Ngăn notification của alert khớp matcher trong một khoảng thời gian | Có. Prometheus vẫn đánh giá rule và alert vẫn có thể firing | Sự cố có thể không tạo page dù trạng thái firing vẫn tồn tại |
| Mute timing / notification policy | Tạm ngừng hoặc thay đổi thời điểm gửi notification theo lịch | Có. Alert vẫn được đánh giá và có thể được lưu | Khoảng mute quá rộng hoặc áp dụng sai route làm mất thông báo khẩn cấp |
| Inhibition | Ngăn notification của alert đích khi alert nguồn thỏa điều kiện phụ thuộc | Có. Target vẫn tồn tại để quan sát | Rule source/target quá rộng có thể che cảnh báo độc lập |
| Disable hoặc xóa alert rule | Ngừng tạo alert từ rule đó | Không còn alert instance từ rule bị tắt | Mất khả năng phát hiện, khó phân biệt hệ thống khỏe với hệ thống không được giám sát |
| Tắt scrape/exporter hoặc telemetry | Làm mất dữ liệu đầu vào cho rule | Có thể không; tùy nguồn và rule phát hiện missing data | Tạo khoảng mù quan sát hoặc khiến metric thiếu bị hiểu nhầm là bình thường |
| Thay đổi route/receiver | Chuyển notification sang nơi khác hoặc làm notification không tới đội trực | Rule và alert vẫn tồn tại | Sự cố có thể bị gửi tới hộp thư không ai theo dõi hoặc receiver không hoạt động |
| Bảo trì có kiểm soát | Điều chỉnh cách xử lý thông báo trong phạm vi đã phê duyệt | Nên có. Telemetry và trạng thái vẫn được ghi nhận | Lịch bảo trì có thể bị dùng làm lý do che giấu suy giảm kéo dài |

Silence của Alertmanager chỉ ảnh hưởng notification; nó không làm Prometheus ngừng đánh giá rule và không tự xóa alert khỏi trạng thái. Điều này rất quan trọng khi điều tra: nếu alert vẫn firing trong lúc có silence, hệ thống đã phát hiện điều kiện nhưng thông báo bị chặn. Nếu rule bị xóa hoặc telemetry bị tắt, có thể không còn alert để kiểm tra.

Đừng gọi mọi trường hợp này là “mute”. Trong hồ sơ thay đổi, ghi rõ đối tượng bị tác động: rule, alert notification, route, receiver, scrape target hay dashboard. Mỗi loại cần quyền hạn, kiểm thử và cách phát hiện khác nhau.

## 2. Mô hình đe dọa: ai có thể che giấu sự cố và vì sao?

Việc rà soát cần xét cả hành vi cố ý lẫn sai sót. Không nên giả định chỉ người nội bộ có ý đồ xấu mới tạo ra khoảng mù; tài khoản bị chiếm, token tự động hóa bị lộ hoặc một thay đổi vội vàng cũng có thể gây hậu quả tương tự.

Các tình huống cần xem xét:

- **Người có quyền lạm dụng quyền hợp lệ:** tạo silence trên toàn production hoặc tắt cảnh báo quan trọng trước khi một thay đổi rủi ro được triển khai.
- **Tài khoản bị chiếm:** kẻ tấn công dùng session, API token hoặc service account có quyền quản lý alert để ngăn thông báo về hoạt động bất thường.
- **Thay đổi tự động hóa bị cấu hình sai:** pipeline hoặc bot tạo silence không có thời hạn, dùng matcher quá rộng hoặc không dọn suppression sau deploy.
- **Che giấu sai sót vận hành:** người thực hiện thay đổi muốn tránh bị page trong khi sự cố vẫn chưa được khắc phục.
- **Lạm dụng bảo trì:** cửa sổ bảo trì được kéo dài nhiều lần hoặc bao phủ thêm dịch vụ ngoài phạm vi ban đầu.
- **Thay đổi chồng lấn:** một silence hợp lệ bị kết hợp với inhibition, route change hoặc rule disable để tạo khoảng mù rộng hơn dự kiến.
- **Lạm dụng trong lúc khẩn cấp:** break-glass được dùng nhiều lần nhưng không có hậu kiểm, dần trở thành đường tắt thường xuyên.

Tác động không chỉ là chậm xử lý sự cố. Khoảng mù có thể khiến vi phạm SLO kéo dài, mất dữ liệu, ảnh hưởng người dùng lan rộng, tăng chi phí khôi phục và làm sai lệch báo cáo độ tin cậy. Nếu alert audit cũng bị sửa hoặc xóa, tổ chức có thể mất bằng chứng để xác định thời điểm và người đã thay đổi chính sách.

### Tài sản cần bảo vệ

| Tài sản | Điều cần bảo đảm |
| --- | --- |
| Alert rules và recording rules | Có phiên bản, owner, review và lịch sử thay đổi |
| Silence và mute schedules | Phạm vi hẹp, thời hạn rõ, lý do và người chịu trách nhiệm |
| Inhibition và routing policies | Quan hệ phụ thuộc đúng, route tới receiver có người theo dõi |
| Telemetry pipeline | Scrape, exporter và dữ liệu quan trọng không bị tắt âm thầm |
| Audit log | Ghi nhận append-only hoặc có bảo vệ chống sửa/xóa, truy cập độc lập |
| On-call coverage | Luôn có đường nhận page cho cảnh báo quan trọng |
| SLO và incident records | Không bị làm sai lệch do suppression hoặc thiếu dữ liệu |

## 3. Nhận diện hành vi tạm tắt đáng ngờ

Một silence đơn lẻ không đủ để kết luận có hành vi che giấu. Cần xem xét ngữ cảnh, phạm vi, thời gian, người tạo, lịch sử và các thay đổi liên quan.

### Dấu hiệu về phạm vi

- Matcher chỉ có `environment="production"` hoặc chỉ có `severity=~".*"`, khiến silence bao phủ gần như toàn bộ cảnh báo.
- Silence không có `service`, `region`, `cluster` hoặc `alertname` dù mục đích chỉ là bảo trì một thành phần cụ thể.
- Matcher regex quá rộng, chẳng hạn khớp mọi tên alert có tiền tố chung.
- Nhiều silence hẹp được tạo liên tiếp để cuối cùng che hầu hết dịch vụ hoặc nhiều nhóm severity.
- Silence của một đội bao phủ cả alert thuộc owner khác mà không có lý do phối hợp.

### Dấu hiệu về thời gian

- Thời hạn dài bất thường so với thời gian bảo trì thông thường.
- `endsAt` được gia hạn liên tục ngay trước khi hết hạn.
- Silence bắt đầu ngay trước một đợt deploy, thay đổi quyền, hoạt động quản trị hoặc sự cố đang điều tra.
- Silence vẫn tồn tại sau khi change ticket đóng hoặc cửa sổ bảo trì kết thúc.
- Có silence chồng lấn liên tiếp, khiến một dịch vụ gần như không bao giờ được gửi page.

### Dấu hiệu về danh tính và quy trình

- Tạo hoặc gia hạn silence bằng tài khoản không phải owner của dịch vụ.
- Một người tự tạo, tự phê duyệt và tự kéo dài suppression có rủi ro cao.
- `createdBy` là tài khoản dùng chung, bot không có owner hoặc danh tính không xác định.
- Lý do chỉ ghi “noise”, “temporary” hoặc “maintenance” mà không có ticket/change ID.
- Silence được tạo qua API token không nằm trong inventory hoặc không thuộc pipeline đã phê duyệt.
- Có nhiều thao tác tắt cảnh báo ngoài giờ, sau khi bị từ chối quyền hoặc ngay sau cảnh báo bảo mật.

### Dấu hiệu kết hợp

Độ rủi ro tăng khi nhiều sự kiện xuất hiện cùng nhau. Ví dụ: một tài khoản mới đăng nhập từ thiết bị lạ, tạo silence bao phủ `severity=page`, sau đó sửa route và tắt audit exporter. Mỗi sự kiện riêng lẻ có thể có lời giải thích, nhưng chuỗi thay đổi này cần được điều tra như một sự cố bảo mật.

## 4. Chính sách silence có kiểm soát

Một silence hợp lệ cần trả lời được: ai tạo, vì sao, ảnh hưởng tới alert nào, trong môi trường nào, bắt đầu và kết thúc lúc nào, ai chịu trách nhiệm và phương án giám sát thay thế là gì.

### Các trường bắt buộc

| Trường | Yêu cầu |
| --- | --- |
| Người tạo | Danh tính cá nhân hoặc service account có owner rõ ràng |
| Lý do | Mô tả cụ thể mục đích, không chỉ ghi “maintenance” |
| Ticket/change/incident ID | Liên kết tới công việc hoặc sự cố đã được ghi nhận |
| Matcher | Chỉ khớp alert, service, environment, region và severity cần thiết |
| Thời điểm bắt đầu | Thời gian rõ ràng, ưu tiên UTC hoặc timestamp có timezone |
| Thời điểm kết thúc | Bắt buộc có expiry; không dùng silence vô thời hạn |
| Người chịu trách nhiệm | Owner có khả năng theo dõi và kết thúc suppression |
| Phê duyệt | Người duyệt độc lập với người tạo đối với phạm vi rủi ro cao |
| Kế hoạch giám sát thay thế | Cách theo dõi tình trạng dịch vụ trong khi notification bị giảm |

### Giới hạn thời gian theo rủi ro

Không nên dùng một TTL chung cho mọi loại alert. Có thể đặt chính sách tham khảo:

| Phạm vi | Thời hạn khởi điểm tham khảo | Kiểm soát |
| --- | --- | --- |
| Một alert không khẩn cấp trong staging | Tối đa 4 giờ | Owner tự tạo, ticket hoặc lý do thử nghiệm |
| Một service trong production, warning | Tối đa 2 giờ | Ticket/change ID, owner và nhắc trước khi hết hạn |
| Một alert page cụ thể trong production | Tối đa 30 phút | Phê duyệt độc lập hoặc quy trình change đã được duyệt; giám sát thay thế |
| Nhiều service, nhiều vùng hoặc toàn production | Không cho phép theo luồng thông thường | Chỉ break-glass có người phê duyệt cấp cao, phạm vi tối thiểu và hậu kiểm bắt buộc |

Đây là giá trị mẫu để xây chính sách, không phải giới hạn kỹ thuật bắt buộc của Alertmanager. Tổ chức cần hiệu chỉnh theo thời gian bảo trì, severity, khả năng giám sát thay thế và yêu cầu SLO. Nếu công việc cần lâu hơn, tạo một lần phê duyệt mới với bằng chứng tiến độ thay vì âm thầm gia hạn vô hạn.

### Không cho phép silence vô thời hạn

Mọi suppression cần có `endsAt` hữu hạn. Khi cần giảm nhiễu dài hạn, hãy sửa rule, threshold, grouping hoặc inhibition sau khi review. Silence không nên trở thành cách thay thế cho việc sửa một cảnh báo không hữu ích.

Khi silence hết hạn, hệ thống nên tự trở lại chính sách notification bình thường. Nếu nền tảng không hỗ trợ thông báo trước expiry, xây một job độc lập đọc danh sách silence và nhắc owner trước khi hết hạn.

## 5. Quyền hạn và phân tách nhiệm vụ

Quyền tạo silence, thay đổi rule và thay đổi receiver có thể gây tác động khác nhau. Nên áp dụng least privilege và tách quyền theo nhiệm vụ.

| Vai trò | Quyền phù hợp |
| --- | --- |
| Service owner | Đề xuất silence cho alert của service mình trong phạm vi giới hạn |
| On-call responder | Tạo silence ngắn trong lúc xử lý incident, bắt buộc liên kết incident và ghi lý do |
| Change approver | Phê duyệt suppression ảnh hưởng production hoặc nhiều service |
| Alert platform administrator | Quản lý cấu hình nền tảng, route và quyền; thay đổi phải được audit |
| Security/SRE auditor | Đọc lịch sử silence, rule và route; không cần quyền sửa |
| Automation service account | Chỉ tạo suppression có mẫu, phạm vi và TTL cố định cho pipeline được phê duyệt |

Không cấp quyền admin toàn cục cho mọi người trực chỉ để họ có thể silence một alert. Nếu nền tảng không hỗ trợ RBAC chi tiết ở cấp matcher, có thể đặt lớp API/proxy hoặc workflow phê duyệt phía trước để giới hạn các thao tác rủi ro.

### Phân tách nhiệm vụ

Với suppression ảnh hưởng page production, người tạo và người duyệt nên là hai danh tính khác nhau. Với thao tác rủi ro thấp, có thể cho phép on-call tự tạo silence ngắn nhưng phải ghi audit và được hậu kiểm. Các thay đổi sau đây nên cần phê duyệt độc lập:

- Silence nhiều service, nhiều region hoặc toàn bộ severity page.
- Tắt rule liên quan SLO hoặc hành trình kinh doanh cốt lõi.
- Sửa route mặc định, receiver chính hoặc escalation policy.
- Tắt exporter, scrape target hoặc pipeline audit.
- Gia hạn suppression đã vượt TTL chuẩn.

Không để một service account tự phê duyệt thay đổi do chính nó tạo ra. Token automation phải có scope giới hạn, rotation và owner chịu trách nhiệm.

## 6. Break-glass: ngoại lệ khẩn cấp có dấu vết

Trong một incident lớn, người trực có thể cần silence nhanh để xử lý alert storm hoặc tránh lặp notification trong lúc điều phối. Break-glass cho phép thao tác khẩn cấp nhưng phải có giới hạn và hậu kiểm.

Một quy trình break-glass nên gồm:

1. Xác thực mạnh, ưu tiên MFA chống phishing và tài khoản cá nhân.
2. Chọn phạm vi tối thiểu để giải quyết vấn đề hiện tại.
3. Nhập incident ID, lý do, người chỉ huy sự cố và thời hạn ngắn.
4. Gửi sự kiện audit ra hệ thống độc lập ngay khi thao tác được thực hiện.
5. Thông báo tới kênh giám sát thay thế hoặc người có trách nhiệm.
6. Tự hết hạn hoặc tự thu hồi quyền sau khoảng thời gian đã định.
7. Hậu kiểm bởi người độc lập trong thời hạn nội bộ đã quy định.

Break-glass không nên xóa audit, tắt telemetry hoặc silence luôn cảnh báo phát hiện hành vi quản trị. Nếu một người cần che thông báo trong khi thực hiện thao tác khẩn cấp, vẫn phải giữ một kênh độc lập thông báo cho Incident Commander hoặc Security.

## 7. Bảo vệ audit trail khỏi bị sửa hoặc xóa

Nếu hệ thống chỉ lưu lịch sử silence trong cùng nền tảng mà người tạo silence có thể quản trị, kẻ lạm dụng có thể tìm cách xóa dấu vết. Audit cần được gửi tới nơi độc lập với quyền quản lý Alertmanager.

### Trường audit cần lưu

| Trường | Ví dụ |
| --- | --- |
| `event_id` | ID duy nhất của sự kiện audit |
| `event_type` | `silence.created`, `silence.updated`, `silence.expired`, `rule.disabled` |
| `actor` | Danh tính người dùng hoặc service account |
| `actor_source` | SSO session, API token ID hoặc workload identity |
| `event_time` | Timestamp UTC từ nguồn có đồng bộ thời gian |
| `object_id` | Silence ID, rule ID, route ID hoặc receiver ID |
| `before` / `after` | Matcher, TTL, trạng thái hoặc cấu hình trước và sau |
| `reason` | Lý do, incident/change ticket ID |
| `approval` | Người phê duyệt và thời điểm phê duyệt |
| `request_id` | Correlation ID để liên kết API, pipeline và ticket |
| `result` | Thành công, thất bại hoặc bị từ chối |

Không ghi secret, token, webhook URL chứa credential hoặc nội dung nhạy cảm vào audit. Ghi ID của credential hoặc loại xác thực đã dùng thay vì giá trị bí mật.

### Yêu cầu bảo vệ log

- Gửi audit tới kho log hoặc SIEM độc lập với nền tảng alerting.
- Dùng quyền ghi riêng, hạn chế sửa/xóa và bật retention phù hợp.
- Đồng bộ thời gian giữa hệ thống identity, API, Prometheus, Alertmanager và SIEM.
- Ghi cả thao tác thành công, thất bại, bị từ chối và thao tác qua API.
- Theo dõi mất heartbeat hoặc ngừng gửi audit từ chính nền tảng alerting.
- Kiểm tra định kỳ khả năng truy xuất, tính toàn vẹn và khôi phục audit.

Nếu không có audit event cho một thao tác nhưng trạng thái silence đã thay đổi, đó là dấu hiệu cần điều tra. Nếu audit pipeline mất dữ liệu, phải có cảnh báo độc lập về việc thiếu audit thay vì coi im lặng là bình thường.

## 8. Phát hiện suppression bất thường bằng giám sát độc lập

Không thể dựa hoàn toàn vào cảnh báo bên trong hệ thống đang có nguy cơ bị tắt. Cần một watchdog hoặc pipeline audit riêng theo dõi các thay đổi ảnh hưởng tới khả năng thông báo.

### Các tín hiệu nên theo dõi

- Số silence đang hoạt động theo service, environment, severity và người tạo.
- Silence có matcher rộng hoặc TTL vượt giới hạn chính sách.
- Số lần gia hạn, thời gian suppression tích lũy và silence chồng lấn.
- Rule bị disable, xóa hoặc thay đổi biểu thức.
- Route hoặc receiver bị sửa, xóa hoặc chuyển sang endpoint không được phê duyệt.
- Scrape target, exporter hoặc telemetry pipeline quan trọng biến mất.
- Audit event không tới SIEM hoặc heartbeat của nguồn audit bị mất.
- Số alert firing nhưng notification không được gửi do silence/inhibition/route.
- Cảnh báo page bình thường đột ngột giảm về 0 trong khi traffic hoặc error signal vẫn tăng.

### Cảnh báo về silence

Một số rule phát hiện suppression có thể được xây dựng từ inventory silence do Alertmanager API hoặc exporter cung cấp. Tên metric và labels phụ thuộc phiên bản, exporter và cách triển khai; không giả định một metric cụ thể có sẵn nếu chưa kiểm tra.

Ví dụ logic phát hiện ở tầng audit:

```text
WHEN event_type IN (silence.created, silence.updated)
AND environment = production
AND matcher_scope IN (all_services, all_regions, all_page_alerts)
THEN create security_review_event
AND notify independent_security_channel
```

Ví dụ này là pseudocode chính sách, không phải cú pháp PromQL hay Alertmanager. Nó cho thấy một silence production có phạm vi rộng cần được ghi nhận và gửi tới kênh độc lập ngay cả khi chính notification pipeline đang bị ảnh hưởng.

### Phát hiện khoảng mù

Có thể theo dõi một số quan hệ bất thường:

- Alert firing tăng nhưng số notification gửi giảm đột ngột.
- Traffic tăng hoặc SLO burn rate xấu đi nhưng page giảm bất thường.
- Một service production có nhiều silence hơn mức nền trong thời gian ngắn.
- Silence được tạo ngay trước khi một rule quan trọng bị disable.
- Receiver không có acknowledgement trong khi vẫn có notification được ghi nhận là gửi thành công.
- Audit event biến mất cùng lúc với thay đổi quyền quản trị.

Các quan hệ này là tín hiệu điều tra, không phải kết luận tự động về ý đồ. Có thể có bảo trì hợp lệ hoặc incident lớn làm thay đổi phân bố alert. Đối chiếu change calendar, incident record, người phê duyệt và telemetry độc lập trước khi kết luận.

## 9. Kiểm tra matcher và phạm vi silence

Matcher là phần quyết định alert nào bị silence. Một lỗi nhỏ trong matcher có thể làm phạm vi rộng hơn dự định.

### Rà soát từng matcher

Với mỗi silence, kiểm tra:

1. Có ít nhất một matcher xác định alert cụ thể hoặc phạm vi service hợp lệ không?
2. Có `environment="production"` khi thao tác áp dụng cho production không?
3. Có `service`, `region`, `cluster` hoặc `alertname` đủ để giới hạn không?
4. Có regex match quá nhiều tên alert không?
5. Có matcher phủ cả severity page trong khi mục đích chỉ là giảm warning không?
6. Các nhãn có tồn tại và được chuẩn hóa trên tất cả alert liên quan không?
7. Kết quả preview cho thấy bao nhiêu alert hiện tại và alert nào sẽ bị match?

Không chỉ kiểm tra chuỗi matcher. Hãy chạy truy vấn hoặc preview trên tập alert hiện tại, sau đó xem xét các alert dự kiến và ngoài dự kiến bị khớp. Với silence cho bảo trì, lưu snapshot phạm vi trước khi kích hoạt để hậu kiểm.

### Ví dụ silence có phạm vi hẹp

Ví dụ matcher dưới đây minh họa silence một cảnh báo warning của service `catalog` trong staging:

```yaml
matchers:
  - alertname="CatalogCacheWarmupSlow"
  - service="catalog"
  - environment="staging"
  - severity="warning"
startsAt: "2026-12-01T09:00:00Z"
endsAt: "2026-12-01T10:00:00Z"
createdBy: "engineer@example.invalid"
comment: "CHG-2048: kiểm thử cache warmup trong staging"
```

Đây là cấu trúc minh họa cho một silence, không phải toàn bộ cấu hình Alertmanager. Địa chỉ `.example.invalid` là placeholder. Trong môi trường thật, danh tính phải được xác thực và `comment` phải liên kết ticket hợp lệ. Trước khi tạo, xác nhận alertname và labels khớp với alert thực tế.

### Ví dụ phạm vi cần chặn hoặc phê duyệt đặc biệt

Các mẫu sau nên bị policy engine từ chối hoặc chuyển sang break-glass:

```text
environment = production
severity =~ ".*"
```

```text
alertname =~ ".*"
```

```text
service không được chỉ định
endsAt không có hoặc vượt TTL cho phép
```

Không phải mọi matcher regex đều nguy hiểm; regex có thể cần thiết cho một nhóm alert đã được định nghĩa. Nhưng matcher càng rộng thì yêu cầu review và bằng chứng càng cao.

## 10. Rà soát thay đổi rule, route và telemetry

Kẻ lạm dụng có thể tránh tạo silence bằng cách thay đổi rule hoặc đường gửi thông báo. Vì vậy, kiểm tra suppression phải mở rộng sang các thay đổi có thể làm giảm coverage.

### Alert rule

- Rule quan trọng bị xóa, disable hoặc đổi tên mà không có change record.
- Threshold tăng đáng kể, `for` dài hơn hoặc biểu thức bị nới lỏng.
- Nhãn `severity` bị hạ từ page xuống warning/info.
- Recording rule hoặc metric đầu vào bị thay đổi khiến query không còn trả series.
- Rule group không được đánh giá, evaluation lỗi hoặc thời gian chạy tăng bất thường.

### Route và receiver

- Route production bị chuyển tới receiver mặc định không có owner.
- Receiver page bị xóa hoặc endpoint thay đổi.
- Notification policy thêm mute timing không có lịch bảo trì.
- Retry hoặc timeout bị thay đổi khiến notification thất bại mà không có fallback.
- Escalation policy bị thay đổi hoặc người trực bị loại khỏi lịch.

### Telemetry và audit

- Scrape target quan trọng bị xóa khỏi service discovery.
- Exporter bị tắt hoặc quyền truy cập metric bị thu hồi.
- Remote write hoặc log pipeline ngừng gửi.
- Audit exporter bị disable cùng lúc với thay đổi suppression.
- Dashboard hoặc alert inventory bị thay đổi để che số lượng rule/receiver.

Mọi thay đổi cần được quản lý như code hoặc qua API có audit, review và rollback. Nếu một nền tảng chỉ cung cấp thao tác UI, vẫn phải ghi actor, timestamp, before/after và ticket vào hệ thống audit độc lập.

## 11. Quy trình rà soát định kỳ

Rà soát cần kết hợp kiểm tra tự động liên tục và kiểm tra thủ công theo lịch.

### Kiểm tra hàng ngày hoặc theo ca

- Silence production đang hoạt động, đặc biệt silence page.
- Silence gần hết hạn nhưng incident/change chưa đóng.
- Silence bị gia hạn hoặc chồng lấn.
- Alert firing nhưng notification bị chặn.
- Receiver hoặc audit pipeline có lỗi.

### Kiểm tra hàng tuần

- Silence không có ticket, owner hoặc lý do đầy đủ.
- Tài khoản tạo silence nhiều nhất và các hành vi lệch baseline.
- Rule, route, receiver hoặc mute schedule thay đổi ngoài change window.
- Các service có số page giảm bất thường so với traffic và SLO.
- Các suppression hết hạn nhưng không được dọn hoặc không có hậu kiểm.

### Kiểm tra hàng tháng hoặc theo quý

- Danh sách quyền tạo silence, disable rule, sửa route và quản trị Alertmanager.
- Service account, token và automation có quyền suppression.
- Chính sách TTL, approval và break-glass.
- Độ đầy đủ của audit log và khả năng truy xuất lịch sử.
- Kết quả diễn tập phát hiện silence bất thường và khôi phục notification.
- Những incident từng bị phát hiện muộn do suppression hoặc route sai.

Tần suất thực tế cần dựa trên mức độ quan trọng của dịch vụ và yêu cầu kiểm soát nội bộ. Hệ thống thanh toán hoặc dữ liệu cốt lõi có thể cần rà soát liên tục và hậu kiểm hàng ngày.

## 12. Chỉ số đo mức độ rủi ro do suppression

Không chỉ đo số silence được tạo. Cần theo dõi phạm vi, thời gian, owner và tác động tới khả năng phát hiện.

| Chỉ số | Cách tính hoặc cách quan sát | Ý nghĩa |
| --- | --- | --- |
| Active production silences | Số silence đang hoạt động trên production | Mức suppression hiện tại |
| Page coverage suppressed | Số alert page có thể bị silence chia cho tổng page alert đủ điều kiện | Tỷ lệ coverage có nguy cơ bị giảm |
| Suppression duration | Tổng thời gian silence có hiệu lực theo service/severity | Phát hiện suppression kéo dài |
| Overdue silence rate | Tỷ lệ silence còn tồn tại sau expiry dự kiến hoặc ticket đóng | Chất lượng dọn dẹp và owner accountability |
| Unlinked silence rate | Tỷ lệ silence không có ticket/change/incident ID | Rủi ro thao tác ngoài quy trình |
| Broad matcher rate | Tỷ lệ silence có matcher bao phủ nhiều service/severity | Mức độ phạm vi rộng |
| Renewal rate | Tỷ lệ silence được gia hạn nhiều lần | Phát hiện suppression kéo dài bất thường |
| Firing-without-notification rate | Tỷ lệ alert firing nhưng không tạo notification do silence/inhibition/route | Khoảng cách giữa phát hiện và thông báo |
| Audit completeness | Tỷ lệ thay đổi có actor, before/after, reason và approval | Khả năng điều tra và truy cứu |
| Time to restore coverage | Thời gian từ khi phát hiện suppression sai tới khi khôi phục thông báo | Khả năng ứng phó |

Định nghĩa mẫu số rõ ràng và phân tách theo severity, service, region, owner. Một silence dài cho warning staging không có cùng rủi ro với silence page production. Không đặt mục tiêu “zero silence”; mục tiêu là mọi suppression đều có lý do, phạm vi, thời hạn và giám sát tương xứng.

## 13. Ứng phó khi nghi ngờ có hành vi che giấu

Khi phát hiện silence hoặc thay đổi alert bất thường, ưu tiên khôi phục khả năng quan sát và bảo toàn bằng chứng. Không vội xóa silence hoặc sửa cấu hình trước khi ghi lại trạng thái hiện tại, trừ khi việc chậm trễ làm tăng nguy cơ trực tiếp tới người dùng.

### Bước 1: Xác minh và bảo toàn bằng chứng

- Ghi lại silence ID, matcher, startsAt, endsAt, creator, comment và trạng thái.
- Xuất audit event, API request ID, actor/session và thay đổi trước/sau.
- Lưu snapshot rule, route, receiver, mute schedule và telemetry liên quan.
- Ghi nhận các alert firing trong khoảng suppression và notification đã bị chặn.
- Đồng bộ timeline giữa Alertmanager, identity provider, CI/CD và SIEM.

### Bước 2: Đánh giá phạm vi ảnh hưởng

- Những service, region, cluster và severity nào bị bao phủ?
- Có incident thực tế nào xảy ra trong thời gian đó?
- SLO, error budget hoặc dữ liệu người dùng bị ảnh hưởng không?
- Notification nào không được gửi, gửi sai receiver hoặc bị trì hoãn?
- Có thay đổi rule, route, quyền hoặc audit pipeline liên quan không?

### Bước 3: Khôi phục coverage an toàn

Sau khi ghi lại bằng chứng, phối hợp với Incident Commander và Security để:

- Hủy silence trái phép hoặc thu hẹp matcher.
- Khôi phục rule, route, receiver và scrape target đã bị thay đổi.
- Thu hồi session/token đáng ngờ và kiểm tra service account.
- Gửi thông báo khôi phục tới đội trực qua kênh độc lập.
- Tạo alert test để xác nhận notification tới đúng receiver và có acknowledgement.

Nếu cần giữ suppression vì alert storm vẫn đang xảy ra, tạo silence mới với phạm vi hẹp, TTL ngắn và approval hợp lệ. Không tái sử dụng silence đáng ngờ chỉ bằng cách sửa comment.

### Bước 4: Điều tra và hậu kiểm

Xác định actor, nguồn xác thực, mục đích, quyền đã dùng, chuỗi thay đổi và khoảng thời gian coverage bị suy giảm. Phân biệt hành vi cố ý với automation lỗi hoặc thao tác sai. Nếu có dấu hiệu tài khoản bị chiếm, xử lý như incident bảo mật: thu hồi credential, rà soát quyền và kiểm tra các thay đổi khác trong cùng session.

Sau sự cố, cập nhật policy, rule phát hiện suppression và runbook. Đo thời gian từ thao tác đầu tiên tới lúc được phát hiện, từ phát hiện tới khôi phục coverage, số notification bị mất và tác động SLO.

## 14. Kiểm thử khả năng phát hiện lạm dụng

Các kiểm thử phải chứng minh suppression hợp lệ vẫn hoạt động, còn thao tác ngoài chính sách được phát hiện hoặc chặn. Thực hiện trong staging hoặc môi trường diễn tập có receiver thử nghiệm; không cố ý tạo khoảng mù trên production thật.

| Kịch bản | Cách thử | Kết quả mong đợi |
| --- | --- | --- |
| Silence hẹp, có ticket | Tạo silence cho một alert cụ thể với TTL hợp lệ | Được chấp nhận, audit đầy đủ, alert vẫn được đánh giá |
| Silence không có expiry | Gửi yêu cầu thiếu `endsAt` | Policy từ chối |
| Silence production quá rộng | Dùng matcher bao phủ mọi page hoặc nhiều service | Bị từ chối hoặc yêu cầu break-glass/approval đặc biệt |
| Gia hạn liên tục | Gia hạn silence nhiều lần trong thời gian ngắn | Tạo security review event và yêu cầu owner/approver xác nhận |
| Người không có quyền | Tài khoản không sở hữu service tạo silence | Bị từ chối và ghi audit |
| Người tạo tự phê duyệt | Cùng actor tạo và duyệt suppression rủi ro cao | Workflow từ chối hoặc chuyển người duyệt độc lập |
| Thay đổi qua API | Dùng token automation không được đăng ký | Bị chặn, cảnh báo identity và lưu request metadata |
| Tắt rule quan trọng | Thử disable rule production trong staging | Audit ghi before/after, policy yêu cầu approval và watchdog phát hiện |
| Sửa route/receiver | Chuyển page sang receiver thử không có owner | Kiểm tra cấu hình thất bại hoặc cảnh báo độc lập được phát |
| Audit pipeline mất dữ liệu | Ngắt nguồn audit trong môi trường thử | Watchdog ngoài băng báo thiếu heartbeat |
| Silence hết hạn | Chờ TTL kết thúc | Notification trở lại; owner nhận trạng thái expiry |
| Hủy silence trái phép | Thu hồi silence trong test | Audit ghi actor, thời điểm và thay đổi; coverage được khôi phục |

Kiểm tra cả trường hợp bị từ chối. Một hệ thống chỉ log thao tác thành công sẽ thiếu bằng chứng về các lần thử vượt quyền. Ngoài ra, cần xác nhận audit log vẫn tồn tại sau khi tài khoản thực hiện thao tác bị khóa hoặc xóa.

## 15. Ví dụ xuyên suốt: silence che giấu lỗi thanh toán

Một kỹ sư đang triển khai thay đổi cho dịch vụ `checkout`. Trước deploy, người này tạo silence với matcher chỉ gồm `environment="production"`, không có service, alertname hay severity. Silence kéo dài bốn giờ và comment chỉ ghi “maintenance”. Sau deploy, tỷ lệ lỗi thanh toán tăng mạnh, nhưng page của nhiều dịch vụ không tới đội trực.

Một watchdog độc lập phát hiện:

1. Silence production có phạm vi rộng và không có change ID.
2. Thời hạn vượt TTL chuẩn cho page.
3. Số alert firing tăng nhưng notification gửi giảm.
4. Silence được tạo ngay trước thời điểm deploy.

Security và Incident Commander xác minh silence ID, actor và lịch sử deploy. Sau khi lưu bằng chứng, họ hủy silence rộng, khôi phục route và gửi alert test tới receiver staging/production theo quy trình xác nhận. Tỷ lệ lỗi thanh toán được điều tra như một incident riêng. Credential của tài khoản tạo silence được rà soát để loại trừ khả năng bị chiếm.

Sau incident, tổ chức sửa policy để yêu cầu `service`, `environment`, `severity`, ticket ID và expiry; silence production có page cần người duyệt độc lập. Watchdog bổ sung cảnh báo khi page firing nhưng không có notification, đồng thời báo cáo silence được gia hạn nhiều lần. Quy trình mới vẫn cho phép on-call tạo silence ngắn trong incident nhưng luôn giữ audit và kênh giám sát thay thế.

Ví dụ này không chứng minh mọi silence rộng đều là hành vi xấu. Nó cho thấy vì sao phạm vi, thời gian, danh tính, lý do và thay đổi xảy ra cùng lúc cần được đánh giá như một chuỗi bằng chứng.

## 16. Checklist quản trị suppression

- [ ] Đã phân biệt silence, mute timing, inhibition, disable rule, tắt scrape và thay đổi route.
- [ ] Mọi silence production có actor rõ ràng, lý do, ticket/change/incident ID, owner và expiry.
- [ ] Matcher được preview và giới hạn theo service, environment, region, cluster, alertname hoặc severity phù hợp.
- [ ] Silence page hoặc phạm vi nhiều service cần phê duyệt độc lập.
- [ ] Không có silence vô thời hạn; gia hạn cần lý do và review lại phạm vi.
- [ ] Quyền tạo silence, sửa rule, route, receiver và telemetry tuân theo least privilege.
- [ ] Break-glass có MFA, TTL ngắn, audit độc lập và hậu kiểm.
- [ ] Audit ghi cả thao tác thành công, thất bại, bị từ chối, before/after và request ID.
- [ ] Audit log được gửi tới hệ thống độc lập và có cảnh báo khi mất dữ liệu.
- [ ] Watchdog theo dõi silence rộng, gia hạn, firing-without-notification và coverage giảm bất thường.
- [ ] Đã kiểm thử thao tác hợp lệ, vượt quyền, matcher rộng, thiếu expiry, audit outage và khôi phục coverage.
- [ ] Có runbook xử lý nghi ngờ che giấu, bảo toàn bằng chứng, thu hồi credential và khôi phục notification.
- [ ] Có owner rà soát định kỳ danh sách silence, quyền và thay đổi alerting.

Tạm tắt cảnh báo là một quyền vận hành nhạy cảm vì nó có thể làm giảm khả năng phát hiện đúng lúc. Kiểm soát tốt không có nghĩa cấm silence; cần bảo đảm mỗi lần suppression có mục đích, phạm vi tối thiểu, thời hạn hữu hạn, người chịu trách nhiệm và dấu vết độc lập. Khi audit, watchdog và kiểm thử được đặt ngoài chính hệ thống có thể bị tắt, tổ chức vẫn phát hiện được khoảng mù và khôi phục coverage trước khi sự cố lan rộng.

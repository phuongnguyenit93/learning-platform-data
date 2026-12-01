# Định tuyến cảnh báo tới đúng người sở hữu dịch vụ

Một cảnh báo chỉ giúp giảm thời gian xử lý sự cố khi nó đến được người có trách nhiệm và khả năng hành động. Nếu cảnh báo của Payment API được gửi đến nhóm hạ tầng chung, nếu cảnh báo production đi vào kênh staging, hoặc nếu một cảnh báo nghiêm trọng chỉ xuất hiện trong dashboard mà không đánh thức người trực, hệ thống có thể phát hiện lỗi nhưng vẫn để sự cố kéo dài.

Định tuyến cảnh báo (alert routing) là quá trình xác định cảnh báo thuộc dịch vụ, môi trường và mức độ nào, sau đó chuyển nó đến đúng nhóm sở hữu, lịch trực hoặc đầu mối xử lý. Việc định tuyến phải duy trì được khi dịch vụ đổi owner, đổi tên, tách thành nhiều thành phần, chuyển vùng hoặc thay đổi lịch trực. Nó cũng cần có đường dự phòng khi kênh thông báo hay hệ thống quản lý on-call gặp lỗi.

Trong Operational Readiness Review (ORR), nhóm cần chứng minh rằng mỗi cảnh báo có ý nghĩa hành động đều có owner rõ ràng, được gửi đến đúng người theo mức độ khẩn cấp, có escalation khi không được xác nhận và có thể truy vết từ alert đến runbook, service catalog và người chịu trách nhiệm. Bằng chứng cần cho thấy đường đi của cảnh báo đã được kiểm thử, bao gồm cả trường hợp owner thiếu, lịch trực không có người hoặc notification provider không khả dụng.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, định tuyến cảnh báo là một phần của bàn giao vận hành. Dịch vụ chỉ thực sự sẵn sàng khi nhóm trực biết cảnh báo nào thuộc phạm vi của mình, nhận được thông báo qua kênh đã thống nhất và có thể bắt đầu hành động dựa trên runbook.

## 1. Phân biệt alert, event, notification và incident

Các khái niệm này liên quan nhưng có mục đích khác nhau:

- **Event:** một sự kiện đã xảy ra, ví dụ deployment hoàn tất, pod restart hoặc thay đổi cấu hình. Event không nhất thiết yêu cầu con người hành động.
- **Alert:** một điều kiện hoặc tín hiệu đã vượt ngưỡng, vi phạm quy tắc hoặc cho thấy nguy cơ cần chú ý. Alert thường có trạng thái firing/resolved hoặc active/cleared.
- **Notification:** thông điệp được gửi đến người hoặc hệ thống qua email, chat, SMS, push, pager hoặc webhook.
- **Incident:** sự cố cần được điều phối để giảm tác động, khôi phục dịch vụ và truyền thông. Một incident có thể được kích hoạt bởi một hoặc nhiều alert, nhưng không phải mọi alert đều cần mở incident.

Alert routing quyết định notification đi đâu và trong điều kiện nào. Incident management quyết định ai điều phối, mức độ ưu tiên, kênh phối hợp và cách khôi phục. Hai quy trình cần liên kết nhưng không nên đồng nhất.

Ví dụ, một pod restart đơn lẻ có thể chỉ tạo event hoặc metric. Nếu tỷ lệ restart tăng kéo dài và làm giảm số replica khỏe dưới ngưỡng, alert có thể được gửi đến on-call của dịch vụ. Nếu người dùng không thể thanh toán, nhóm trực có thể mở incident và bổ nhiệm incident commander.

## 2. Vì sao alert phải gắn với service owner?

Service owner là nhóm hoặc vai trò chịu trách nhiệm về hành vi, độ tin cậy và vận hành của một dịch vụ trong phạm vi đã xác định. Owner cần có khả năng:

- Hiểu hành trình nghiệp vụ và tác động của alert.
- Truy cập dashboard, log, trace và runbook.
- Thực hiện hoặc điều phối thao tác giảm tác động.
- Liên hệ owner của dependency khi nguyên nhân nằm ngoài phạm vi.
- Quyết định mức độ suy giảm chấp nhận được và điều kiện phục hồi.
- Theo dõi lỗi lặp lại và xử lý nguyên nhân gốc.

Định tuyến theo tên người tạo alert hoặc nhóm hạ tầng mặc định thường không đủ. Người tạo rule có thể không phải người vận hành dịch vụ; nhóm nền tảng có thể chỉ quản lý cluster nhưng không sở hữu logic nghiệp vụ. Cần có quan hệ rõ giữa alert, service identity và ownership record.

Một alert có thể cần nhiều bên tham gia:

- Service owner chịu trách nhiệm đầu cuối.
- Platform owner xử lý hạ tầng dùng chung.
- Database owner xử lý datastore.
- Security owner xử lý cảnh báo bảo mật.
- Vendor contact hỗ trợ dependency bên ngoài.

Định tuyến ban đầu nên đến owner chịu trách nhiệm phản ứng đầu tiên. Các nhóm phụ thuộc được gọi qua escalation hoặc collaboration path theo runbook.

## 3. Thiết lập nguồn dữ liệu ownership đáng tin cậy

Định tuyến bền vững cần một nguồn dữ liệu có thẩm quyền về service ownership, chẳng hạn service catalog, CMDB hoặc hệ thống đăng ký dịch vụ được tổ chức lựa chọn. Không nên để mỗi alert rule tự ghi một email cá nhân hoặc tên nhóm không được quản lý.

Một service ownership record nên có:

| Trường | Ý nghĩa |
|---|---|
| Service ID | Định danh ổn định của dịch vụ |
| Service name | Tên dễ đọc trong alert và dashboard |
| Owning team | Nhóm chịu trách nhiệm vận hành |
| Primary on-call schedule | Lịch trực chính |
| Secondary/escalation target | Nhóm hoặc lịch trực tiếp theo |
| Technical owner | Đầu mối kỹ thuật khi cần |
| Business owner | Đầu mối nghiệp vụ khi tác động cần quyết định |
| Environment | Production, staging, development hoặc môi trường khác |
| Criticality/tier | Mức độ quan trọng theo phân loại nội bộ |
| Runbook URL/reference | Hướng dẫn xử lý đã được duy trì |
| Dashboard reference | Nơi xem trạng thái và tín hiệu liên quan |
| Dependencies | Các dịch vụ hoặc nền tảng phụ thuộc |
| Support hours | Phạm vi thời gian có người trực |
| Last reviewed | Ngày xác minh thông tin |

Service ID nên ổn định qua các lần đổi tên hiển thị. Tên nhóm hoặc tên cá nhân có thể thay đổi; hệ thống routing nên tham chiếu đến ID của team hoặc on-call schedule thay vì hard-code một địa chỉ cá nhân vào từng alert.

### Ai chịu trách nhiệm cập nhật ownership?

Service owner cần cập nhật thông tin khi tạo dịch vụ, thay đổi team, đổi lịch trực, tách/ghép service hoặc kết thúc vận hành. Nền tảng observability có thể kiểm tra metadata, nhưng không nên tự suy ra owner từ tên repository hoặc namespace nếu không có quy ước được quản lý.

Quy trình thay đổi ownership nên có:

1. Người yêu cầu và lý do thay đổi.
2. Owner hiện tại và owner mới xác nhận bàn giao.
3. Ngày hiệu lực.
4. Cập nhật service catalog và on-call mapping.
5. Kiểm thử một alert mẫu đến đúng đích mới.
6. Rà soát alert đang firing và các incident đang mở.
7. Lưu change record và người xác nhận.

## 4. Thiết kế metadata cho alert

Alert cần mang đủ metadata để router chọn đúng đích. Một bộ nhãn tham khảo:

| Label | Ví dụ | Mục đích |
|---|---|---|
| service | order-api | Định danh dịch vụ |
| team | commerce-platform | Nhóm sở hữu hoặc route key |
| environment | production | Phân biệt môi trường |
| severity | critical, warning, info | Xác định mức phản ứng |
| region | ap-southeast-1 | Hỗ trợ phân vùng và chẩn đoán |
| component | database, worker, gateway | Xác định phần bị ảnh hưởng |
| alert_type | availability, latency, capacity, security | Phân loại nội dung |
| runbook | reference đã quản lý | Hướng dẫn xử lý |
| owner_id | team-commerce-platform | Liên kết ownership record |

Không phải mọi label đều phải có trên mọi alert. Chọn tập tối thiểu đủ để route và điều tra. Tránh đưa giá trị có cardinality cao như user ID, request ID hoặc transaction ID vào label nếu hệ thống alert không được thiết kế để xử lý chúng.

### Metadata phải nhất quán

- Dùng một giá trị chuẩn cho environment, severity và service ID.
- Không trộn prod, production, live nếu chưa có mapping rõ.
- Không dùng tên người làm team.
- Không để label owner rỗng hoặc dùng giá trị mặc định chung cho mọi dịch vụ.
- Kiểm tra alert rule có kế thừa metadata từ service catalog hoặc pipeline chuẩn.
- Nếu metadata không hợp lệ, route đến queue xử lý cấu hình/ownership và cảnh báo về lỗi metadata.

Metadata sai có thể gây định tuyến sai nhưng alert vẫn trông như được gửi thành công. Vì vậy, cần kiểm tra cả tính đầy đủ và tính đúng của label.

## 5. Xây dựng quy tắc định tuyến theo service, environment và severity

Một cây định tuyến thường gồm:

1. Xác định môi trường.
2. Xác định service ID hoặc owner team.
3. Xác định severity và loại alert.
4. Chọn on-call schedule hoặc notification target.
5. Áp dụng grouping, deduplication và thời gian chờ.
6. Chọn escalation khi không được xác nhận.
7. Chuyển sang fallback route nếu target không hợp lệ hoặc provider lỗi.

Ví dụ logic:

~~~text
if environment != "production":
    route to non-production channel
else:
    resolve service_id -> owning team
    if severity == "critical":
        notify primary on-call immediately
        escalate if not acknowledged within policy window
    elif severity == "warning":
        notify service operations channel
    else:
        record in dashboard or low-priority channel
~~~

Đây là logic minh họa, không phải cú pháp của một sản phẩm cụ thể. Chính sách thực tế cần thống nhất với định nghĩa severity, lịch trực và cam kết phản ứng của tổ chức.

### Không route chỉ theo severity

Một alert critical nhưng không có service ID có thể bị gửi đến một nhóm không liên quan. Một alert warning thuộc dịch vụ thanh toán có thể cần được theo dõi bởi nhóm chuyên trách. Routing cần kết hợp owner, environment, severity và loại alert.

### Không route chỉ theo team

Một team có thể sở hữu nhiều dịch vụ với lịch trực, giờ hỗ trợ và runbook khác nhau. Service ID giúp xác định đúng ngữ cảnh, còn team là đích liên hệ.

## 6. Định tuyến đến lịch trực thay vì địa chỉ cá nhân

Với cảnh báo cần phản ứng ngoài giờ, đích nên là on-call schedule hoặc rotation đã được quản lý. Lịch trực xác định người đang chịu trách nhiệm tại thời điểm alert phát sinh.

Một lịch trực cần có:

- Primary rotation và thứ tự người trực.
- Secondary hoặc backup rotation.
- Quy tắc chuyển ca và múi giờ.
- Thời gian trực và ngày nghỉ.
- Escalation policy.
- Người quản lý lịch và quy trình thay ca.
- Cách xử lý khi không có người nhận ca.

Không hard-code tên người trực hiện tại vào alert rule. Khi đổi ca, route đến schedule sẽ tự chọn người phù hợp; nếu route đến email cá nhân, alert có thể tiếp tục gửi cho người đã hết ca.

### Kiểm tra lịch trực

- Lịch có người trực trong toàn bộ khoảng thời gian yêu cầu không?
- Có người dự phòng khi primary không phản hồi không?
- Handoff giữa các ca có khoảng trống không?
- Người trực có quyền truy cập dashboard, runbook và môi trường cần thiết không?
- Có quy trình khi người trực nghỉ đột xuất hoặc không thể liên lạc không?
- Có cảnh báo khi schedule không có participant hợp lệ không?

Lịch trực tồn tại trong công cụ không đồng nghĩa người trực có đủ quyền hoặc được thông báo về trách nhiệm. Cần có xác nhận bàn giao và kiểm thử notification.

## 7. Severity và mức độ phản ứng

Severity nên phản ánh tác động và mức độ cần hành động, không chỉ mức độ bất thường của metric.

Ví dụ phân loại:

| Severity | Ý nghĩa vận hành | Route thường dùng |
|---|---|---|
| Critical / SEV1 | Hành trình cốt lõi gián đoạn diện rộng, mất dữ liệu hoặc rủi ro nghiêm trọng | Pager ngay đến primary on-call; escalation nhanh |
| High / SEV2 | Chức năng quan trọng suy giảm đáng kể hoặc phạm vi ảnh hưởng tăng | On-call hoặc nhóm dịch vụ theo chính sách |
| Warning | Có nguy cơ hoặc bất thường cần điều tra trong giờ hỗ trợ | Team operations channel/ticket |
| Info | Thông tin thay đổi hoặc xu hướng chưa cần hành động tức thời | Dashboard, log hoặc digest |

Tên và số mức severity phải theo chuẩn tổ chức. Điều quan trọng là mỗi mức có định nghĩa, thời gian phản ứng, kênh và escalation rõ.

Không đặt mọi alert thành critical để chắc chắn có người thấy. Điều này tạo alert fatigue và làm giảm khả năng nhận ra sự cố thật. Cũng không hạ severity chỉ để giảm số lần pager nếu tác động nghiệp vụ vẫn nghiêm trọng.

### Severity và priority

Severity mô tả mức độ ảnh hưởng hoặc tình trạng kỹ thuật. Priority có thể kết hợp urgency, business impact và thứ tự xử lý. Một tổ chức có thể dùng hai khái niệm riêng; cần ghi rõ mapping để router không diễn giải nhầm.

## 8. Grouping, deduplication và inhibition

Khi một dependency dùng chung lỗi, hàng trăm alert có thể cùng firing. Nếu gửi từng thông báo riêng, người trực có thể bị quá tải và bỏ lỡ tín hiệu chính.

### Grouping

Grouping gom nhiều alert có cùng ngữ cảnh thành một notification. Có thể nhóm theo service, environment, alertname, region hoặc incident key.

Chọn grouping key cẩn thận:

- Quá rộng: alert khác nhau bị gộp, che khuất nguyên nhân.
- Quá hẹp: một sự cố tạo hàng trăm notification.
- Có label thay đổi liên tục: nhóm bị tách không cần thiết.

### Deduplication

Deduplication nhận diện các alert lặp lại cùng một sự kiện để tránh gửi thông báo trùng. Cần xác định identity của alert dựa trên labels ổn định và xử lý khi label thay đổi.

### Inhibition

Inhibition tạm ngăn alert thứ cấp khi một alert nguyên nhân hoặc cấp cao hơn đã firing. Ví dụ, khi toàn bộ database cluster mất kết nối, không cần gửi hàng loạt cảnh báo query timeout từ mọi service nếu chúng chỉ là hệ quả của cùng một sự cố.

Inhibition phải được thiết kế cẩn thận. Nếu rule quá rộng, nó có thể che giấu một sự cố độc lập. Cần lưu dấu vết alert bị inhibit và lý do.

### Notification timing

Các hệ thống thường hỗ trợ group wait, group interval và repeat interval hoặc cơ chế tương đương:

- **Group wait:** chờ một khoảng ngắn để gom các alert liên quan trước khi gửi notification đầu tiên.
- **Group interval:** khoảng cách giữa các lần cập nhật notification cho một nhóm đang firing.
- **Repeat interval:** khoảng thời gian gửi lại nếu alert vẫn chưa resolved.

Không áp dụng cùng timing cho mọi severity. Critical cần thông báo nhanh; warning có thể được gom để giảm nhiễu. Dù vậy, repeat interval không thay thế escalation khi người nhận không xác nhận.

## 9. Escalation khi không có người nhận

Một notification được gửi đi chưa có nghĩa có người chịu trách nhiệm. Cần phân biệt:

- **Delivered:** hệ thống thông báo đã chuyển thông điệp đến kênh hoặc thiết bị.
- **Seen/read:** người nhận đã xem thông báo, nếu kênh hỗ trợ.
- **Acknowledged:** một người nhận trách nhiệm xử lý theo quy trình.
- **Resolved:** điều kiện alert đã hết hoặc sự cố đã được xử lý và xác minh.

Escalation policy xác định hành động tiếp theo nếu không có acknowledgment trong thời gian quy định.

Ví dụ:

1. Critical alert gửi primary on-call ngay.
2. Nếu chưa được acknowledge sau 5 phút, gửi secondary on-call.
3. Nếu vẫn chưa có người nhận sau 10 phút, gọi engineering manager hoặc incident commander.
4. Nếu sự cố vượt phạm vi dịch vụ, kích hoạt major incident process và các nhóm phụ thuộc.

Thời gian trong ví dụ chỉ minh họa. Phải lấy từ chính sách phản ứng và mức độ quan trọng của dịch vụ.

### Escalation không nên tạo vòng lặp

- Đích escalation không được trỏ lại chính schedule ban đầu.
- Không gửi lặp vô hạn đến cùng người.
- Có điều kiện dừng khi alert resolved hoặc incident được đóng.
- Khi người nhận acknowledge, trạng thái phải được cập nhật để tránh escalation không cần thiết.
- Nếu công cụ on-call không khả dụng, phải có kênh dự phòng được kiểm thử.
- Escalation manager không thay thế trách nhiệm của service owner; họ điều phối khi tuyến trực không phản hồi.

## 10. Định tuyến theo loại cảnh báo và nhóm chuyên môn

Không phải mọi alert của một service đều nên đến cùng một nhóm xử lý đầu tiên. Có thể dùng loại alert để bổ sung tuyến chuyên môn, nhưng cần giữ service owner trong luồng điều phối.

| Alert type | Owner đầu tiên có thể là | Nhóm phối hợp |
|---|---|---|
| Availability/latency của API | Service on-call | Platform/network nếu có bằng chứng hạ tầng |
| Database saturation | Data/database on-call hoặc service on-call theo RACI | Service owner |
| Queue lag của worker | Worker/service owner | Broker/platform |
| Certificate expiry | Certificate/platform owner | Service owner nếu endpoint thuộc dịch vụ |
| Security detection | Security operations/on-call | Service owner và incident commander |
| Quota/provider failure | Service owner hoặc integration owner | Vendor/provider contact |
| Backup/restore failure | Data protection/backup owner | Service owner, data owner |
| Cost anomaly | FinOps/platform hoặc service owner | Product/business owner khi cần |

Nếu alert liên quan đến nhiều dịch vụ, cần có một owner điều phối ban đầu và cách chuyển giao rõ. Tránh gửi cùng một critical alert đến quá nhiều nhóm mà không xác định ai chịu trách nhiệm đầu tiên.

## 11. Cấu hình routing có thể kiểm tra

Một ví dụ khái niệm về Alertmanager-style routing:

~~~yaml
route:
  receiver: unowned-alerts
  group_by: ["service", "environment", "alertname"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 2h
  routes:
    - matchers:
        - environment="production"
        - severity="critical"
      receiver: production-oncall
    - matchers:
        - environment="production"
        - severity="warning"
      receiver: service-operations
    - matchers:
        - environment=~"^(development|staging|test)$"
      receiver: nonproduction-notifications

receivers:
  - name: production-oncall
    # Integration points are configured in the approved secret store.
  - name: service-operations
  - name: nonproduction-notifications
  - name: unowned-alerts
~~~

Đây là ví dụ rút gọn để minh họa cây route, không phải cấu hình production hoàn chỉnh. Alertmanager có các quy tắc kế thừa và hành vi continue cần hiểu theo phiên bản đang dùng. Trong triển khai thực tế:

- Cần có bước resolve service ID sang receiver/on-call schedule, hoặc sinh route cấu hình từ service catalog.
- Default receiver phải là một queue có owner vận hành, không phải địa chỉ bỏ quên.
- Critical route cần escalation và acknowledgment được quản lý ở hệ thống on-call nếu alert router không cung cấp chức năng đó.
- Credential tích hợp phải được lưu trong secret manager.
- Phải test route match, route precedence, fallback và resolved notification.
- Không để comment hoặc template khiến người đọc tưởng endpoint giả trong ví dụ đã là tích hợp thật.

### Tránh hard-code receiver rải rác

Khi một team đổi lịch trực, sửa từng alert rule dễ bỏ sót. Ưu tiên mapping tập trung:

~~~text
service_id -> owning_team -> primary_schedule -> escalation_policy
           -> runbook -> dashboard -> support_hours
~~~

Pipeline có thể kiểm tra mapping trước khi publish rule hoặc cấu hình routing. Nếu service ID không tồn tại, deployment alert rule nên thất bại hoặc route vào unowned queue với cảnh báo cấu hình.

## 12. Fallback route khi owner hoặc notification provider không khả dụng

Một hệ thống routing cũng có thể gặp lỗi. Các tình huống:

- Service catalog không truy cập được.
- Service ID không có owner hoặc owner đã ngừng hoạt động.
- On-call schedule không có người trực.
- Webhook/chat integration token hết hạn.
- Email hoặc SMS provider bị outage.
- Pager service không gửi được push/call.
- Alert router mất kết nối hoặc cấu hình lỗi.

Thiết kế fallback:

1. Dùng cache hoặc bản mapping gần nhất đã xác minh nếu nguồn ownership tạm thời lỗi và chính sách cho phép.
2. Nếu không resolve được owner, chuyển đến unowned-alert queue có người chịu trách nhiệm giám sát.
3. Với critical, dùng kênh dự phòng độc lập đã được kiểm thử.
4. Cảnh báo riêng cho lỗi của alert pipeline.
5. Lưu notification pending hoặc retry có giới hạn khi provider khôi phục.
6. Có cách kiểm tra alert đã được giao, acknowledge hay bị thất lạc.

Không route tất cả alert không rõ owner đến một cá nhân duy nhất. Unowned queue cần có nhóm vận hành chịu trách nhiệm phân loại và gán owner, cùng SLA xử lý metadata lỗi.

### Độc lập của kênh dự phòng

Nếu cả kênh chính và dự phòng cùng phụ thuộc một identity provider, DNS hoặc nhà cung cấp mạng, chúng có thể cùng thất bại. Cần xác định failure domain của:

- Alert router.
- Service catalog/ownership database.
- On-call schedule.
- Notification provider.
- Network, DNS và identity.
- Kênh liên lạc khẩn cấp.

Kênh ngoài băng có thể hữu ích cho sự cố nghiêm trọng, nhưng phải có danh sách người được phép, cách xác thực, quyền riêng tư và quy trình cập nhật thông tin liên hệ.

## 13. Định tuyến theo môi trường và tránh nhầm lẫn production

Alert của development, staging và production thường có mục tiêu phản ứng khác nhau. Nếu label môi trường bị thiếu hoặc sai, alert production có thể rơi vào kênh ít được theo dõi.

Kiểm soát cần có:

- Environment là metadata bắt buộc với alert cần notification.
- Giá trị được chuẩn hóa và validate.
- Production critical có route rõ đến lịch trực.
- Non-production không được gửi pager production trừ khi có lý do và chính sách riêng.
- Alert từ test/synthetic có nhãn phân biệt để không tạo incident giả.
- Route mặc định xử lý trường hợp thiếu environment.
- Kiểm thử cả production và non-production.

Không suy ra environment chỉ từ hostname nếu có thể dùng metadata nguồn. Nếu buộc phải suy ra, phải có quy tắc chuẩn và test khi hostname hoặc deployment topology thay đổi.

## 14. Routing theo service, tenant, region và component

Một dịch vụ lớn có thể chạy nhiều region, tenant hoặc component. Routing có thể cần phân biệt phạm vi để đúng người phản ứng:

- Service owner vẫn chịu trách nhiệm đầu cuối.
- Regional operations có thể xử lý hạ tầng hoặc traffic trong một vùng.
- Component owner xử lý database, worker hoặc gateway.
- Tenant support có thể cần thông báo khi một khách hàng cụ thể bị ảnh hưởng.

Không để routing phân mảnh đến mức một alert không ai nhìn toàn cảnh. Với sự cố đa vùng, cần một owner tổng thể và một incident commander; các nhóm vùng là contributor.

Tránh đưa tenant ID hoặc user ID vào notification công khai nếu có thể chứa thông tin nhạy cảm. Sử dụng reference bảo mật và liên kết đến hệ thống nội bộ có kiểm soát truy cập.

## 15. Nội dung notification để người nhận hành động được

Một notification hữu ích cần cho người nhận biết:

- Dịch vụ và môi trường nào bị ảnh hưởng.
- Alert nào đang firing và mức severity.
- Tác động hoặc triệu chứng quan sát được.
- Thời điểm bắt đầu và thời gian kéo dài.
- Region/component liên quan.
- Giá trị hiện tại và ngưỡng nếu có ý nghĩa.
- Runbook và dashboard.
- Alert group hoặc incident reference.
- Owner/team và kênh phối hợp.

Ví dụ nội dung:

~~~text
[CRITICAL][PRODUCTION] order-api - elevated request failures
Service: order-api
Owner: commerce-platform
Region: ap-southeast-1
Signal: HTTP 5xx ratio 8.4% for 10 minutes (threshold 2%)
Impact: order creation is failing for a subset of requests
Started: 2026-12-01 14:32 UTC
Runbook: <managed runbook reference>
Dashboard: <managed dashboard reference>
Action: acknowledge and inspect the order-api error budget panel
~~~

Ví dụ trên chỉ minh họa trường nội dung. Không đưa secret, access token, dữ liệu cá nhân hoặc payload request vào notification. Người nhận cần mở liên kết nội bộ có xác thực để xem chi tiết.

### Dùng template nhất quán

Template notification nên được quản lý chung, có kiểm tra link và label. Thay đổi template cần test hiển thị trên kênh mobile, chat và email; một số kênh có giới hạn độ dài hoặc cách render khác nhau.

## 16. Alert lifecycle và thông báo resolved

Alert có thể firing trong thời gian dài, chuyển trạng thái, lặp lại hoặc được resolve. Routing phải xử lý vòng đời nhất quán:

- Notification đầu tiên khi alert bắt đầu.
- Update khi có alert liên quan mới hoặc mức độ thay đổi.
- Repeat khi vẫn firing theo chính sách.
- Resolved notification khi điều kiện hết.
- Suppression/inhibition khi có alert cấp cao hơn.
- Handoff khi incident chuyển owner hoặc shift.

Nếu alert resolved ngay sau khi gửi nhưng notification đến chậm, người nhận cần thấy trạng thái hiện tại khi mở dashboard. Notification resolved phải tham chiếu cùng alert/group để tránh hiểu nhầm là sự cố mới.

Không coi resolved metric là bằng chứng incident đã kết thúc. Có thể alert hết firing vì metric ngừng thu thập, rule bị tắt hoặc target biến mất. Cần phân biệt recovery thật với mất telemetry.

## 17. Quyền riêng tư và bảo mật của kênh thông báo

Notification có thể đi qua hệ thống bên ngoài tổ chức. Cần xác định dữ liệu nào được phép gửi:

- Chỉ gửi thông tin đủ để nhận diện và phân loại alert.
- Không gửi password, token, secret, private key hoặc connection string.
- Hạn chế customer data, email, phone, transaction detail và payload.
- Link đến dashboard/runbook phải yêu cầu xác thực và phân quyền.
- Kiểm soát thành viên của chat channel và mailing list.
- Rà soát webhook token, bot account và quyền ứng dụng.
- Xác định retention và khả năng export của notification provider.
- Audit thay đổi receiver, channel và escalation policy.

Với security alert, tránh gửi chi tiết có thể giúp kẻ tấn công biết cơ chế phát hiện hoặc thông tin nhạy cảm đến kênh không phù hợp. Dùng tuyến security operations đã được phê duyệt.

## 18. Kiểm tra chất lượng routing và tránh alert fatigue

Alert fatigue xuất hiện khi người nhận liên tục nhận thông báo ít giá trị, trùng lặp, sai owner hoặc không có hành động rõ. Hậu quả là người trực bỏ qua hoặc mute cả những cảnh báo quan trọng.

Theo dõi:

- Số notification theo service, severity và team.
- Tỷ lệ alert được acknowledge trong mục tiêu.
- Thời gian từ firing đến delivered và acknowledged.
- Tỷ lệ alert không có owner hoặc route fallback.
- Số alert bị silence/mute và thời gian silence.
- Tỷ lệ alert resolved trước khi con người phản ứng.
- Alert lặp lại hoặc không dẫn đến hành động.
- Tỷ lệ false positive và alert không có runbook.

Không tối ưu chỉ bằng cách giảm số notification. Cần giữ khả năng phát hiện vi phạm SLO và sự cố nghiêm trọng. Với alert không có hành động, cân nhắc chuyển sang dashboard, ticket hoặc metric trend thay vì pager.

### Review định kỳ

- Alert có còn phản ánh tác động người dùng không?
- Severity có phù hợp với hành động cần thiết không?
- Owner và lịch trực còn chính xác không?
- Runbook có tồn tại và được cập nhật không?
- Có alert nào liên tục bị silence không?
- Có notification nào không được acknowledge trong mục tiêu không?
- Có route fallback đang nhận quá nhiều alert không?
- Có cảnh báo nào bị inhibit nhầm không?

## 19. Kiểm thử routing trước khi go-live

Không đợi sự cố thật để biết alert có đến đúng người. Kiểm thử từ alert rule đến notification cuối cùng.

### Kiểm thử metadata

- Alert có service ID hợp lệ.
- Team/owner mapping tồn tại.
- Environment và severity nằm trong danh sách được phép.
- Runbook/dashboard reference còn truy cập được.
- Không có nhãn bắt buộc bị thiếu.

### Kiểm thử route

- Production critical đến đúng primary on-call.
- Production warning đến đúng service operations channel.
- Non-production đến đúng kênh non-production.
- Security alert đến security operations.
- Alert không có owner đi đến unowned queue.
- Alert nhiều region được nhóm đúng và không mất owner tổng thể.

### Kiểm thử escalation

- Notification được gửi đến primary.
- Acknowledge dừng escalation theo chính sách.
- Không acknowledge kích hoạt secondary và tuyến tiếp theo.
- Resolved alert dừng repeat/escalation.
- Không có người trực được phát hiện và xử lý theo fallback.

### Kiểm thử failure mode

- Notification provider lỗi hoặc webhook token hết hạn.
- Service catalog không truy cập được.
- On-call schedule rỗng hoặc người trực không phản hồi.
- Alert router restart hoặc mất kết nối.
- Network/DNS/identity của kênh chính gặp lỗi.
- Alert storm xảy ra khi dependency chung bị lỗi.

### Kiểm thử end-to-end

Tạo một alert test có nhãn rõ là test, kiểm tra notification trên thiết bị/kênh của người trực, acknowledge, theo dõi trạng thái và resolve. Đảm bảo alert test không tạo incident thật hoặc làm nhiễu metric production.

## 20. Ví dụ: định tuyến cảnh báo cho Order API

Giả sử Order API thuộc nhóm commerce-platform, chạy production ở hai region và có các thành phần API, worker và database.

Service catalog ghi:

- Service ID: order-api.
- Owning team: commerce-platform.
- Primary on-call: commerce-platform-primary.
- Secondary: commerce-platform-secondary.
- Runbook: tài liệu xử lý Order API.
- Dashboard: SLI/SLO, request error, queue lag và database.

Một alert OrderApiHigh5xx phát sinh ở production region A. Router:

1. Kiểm tra environment=production.
2. Resolve service=order-api trong service catalog.
3. Lấy owner và primary on-call schedule.
4. Xác định severity=critical.
5. Group với alert cùng service, region và symptom.
6. Gửi pager đến primary schedule kèm runbook và dashboard.
7. Nếu chưa acknowledge trong cửa sổ quy định, escalation đến secondary.
8. Nếu lỗi lan sang region B hoặc dependency chung, mở major incident và bổ sung platform/database owner.
9. Khi alert resolved, gửi trạng thái cập nhật và dừng repeat.

Nếu service catalog không truy cập được, router dùng mapping gần nhất đã xác minh theo chính sách hoặc chuyển alert đến unowned queue. Alert pipeline đồng thời phát cảnh báo riêng để nhóm nền tảng điều tra nguồn ownership.

Nếu primary schedule không có người trực, hệ thống không âm thầm bỏ notification. Nó chuyển sang escalation target được cấu hình và tạo dấu vết cho service owner cập nhật lịch.

## 21. Ví dụ: alert không có owner sau khi tách dịch vụ

Một nhóm tách order-api thành order-command và order-query. Một số alert rule cũ vẫn gắn service=order-api; service catalog đã ngừng định danh này. Khi alert firing, router không tìm thấy owner.

Quy trình đúng:

- Không tự gửi alert đến một team suy đoán từ namespace.
- Chuyển alert đến unowned-alert queue có owner vận hành.
- Gắn metadata cũ và nguồn rule để điều tra.
- Thông báo cho service catalog owner và nhóm thực hiện tách dịch vụ.
- Xác định alert thuộc order-command, order-query hay service tổng thể.
- Cập nhật rule, dashboard, runbook và owner mapping.
- Test lại route cho cả hai dịch vụ.
- Theo dõi alert không owner cho đến khi về 0 hoặc có ngoại lệ được chấp nhận.

Tình huống này cho thấy thay đổi kiến trúc phải bao gồm thay đổi ownership và alert routing. Nếu chỉ đổi deployment mà quên metadata, cảnh báo có thể bị thất lạc sau khi tách dịch vụ.

## 22. Quan sát chính hệ thống alert routing

Alert pipeline cũng là một dịch vụ production và cần được giám sát. Các tín hiệu:

| Lớp | Metric/log | Câu hỏi |
|---|---|---|
| Ingestion | Alert received, dropped, invalid label count | Alert có được nhận và parse không? |
| Rule evaluation | Evaluation duration, rule errors, missed evaluation | Rule có chạy đúng và đúng lịch không? |
| Routing | Match result, route duration, fallback count | Alert được route đến đâu và có rơi vào default không? |
| Ownership lookup | Lookup latency, cache hit, unknown service ID | Có resolve được owner không? |
| Notification provider | Delivery success/failure, latency, retry | Message có đến kênh không? |
| On-call | Acknowledge time, unacked count, escalation count | Có người nhận trách nhiệm không? |
| Lifecycle | Firing/resolved, repeat, silence, inhibition | Alert có được quản lý đúng vòng đời không? |
| Configuration | Route change, receiver change, schedule update | Ai thay đổi và có kiểm thử không? |

Theo dõi cả alert bị drop hoặc không có receiver. Không chỉ đo số alert gửi thành công; cần đo thời gian từ firing đến delivered và acknowledged.

### Cảnh báo cho alert pipeline

- Tỷ lệ delivery failure vượt ngưỡng.
- Alert có service ID không tồn tại tăng.
- Critical alert không có receiver hoặc rơi vào default route.
- On-call schedule không có participant hợp lệ.
- Notification chưa được acknowledge quá thời gian mục tiêu.
- Router hoặc rule evaluation lỗi.
- Webhook/token sắp hết hạn.
- Unowned queue tăng hoặc tồn tại alert quá lâu.

Các cảnh báo của alert pipeline cần có owner riêng, chẳng hạn observability/platform team, và một kênh thông báo dự phòng đã kiểm thử.

## 23. Quản lý silence, maintenance window và mute

Silence hoặc maintenance window giúp giảm thông báo khi có thay đổi đã biết, nhưng có thể che giấu sự cố nếu cấu hình quá rộng hoặc hết hạn không đúng.

Quy tắc:

- Có người yêu cầu và lý do.
- Giới hạn service, environment, alert matcher và thời gian.
- Có thời điểm hết hạn tự động.
- Critical alert chỉ được silence theo chính sách rõ ràng.
- Không dùng silence thay cho sửa alert noisy.
- Theo dõi silence đang hoạt động và alert bị che.
- Kiểm tra alert sau khi maintenance kết thúc.
- Audit ai tạo, sửa hoặc xóa silence.

Maintenance window nên được gắn với change record và service owner. Nếu thay đổi kéo dài quá dự kiến, cần gia hạn có xác nhận thay vì để mute vô thời hạn.

## 24. Thay đổi owner, team hoặc lịch trực

Routing dễ bị lỗi khi tổ chức thay đổi. Mọi thay đổi ownership cần có bước kiểm tra tác động đến alert:

- Service ID có đổi không?
- Owner team cũ có còn chịu trách nhiệm trong thời gian chuyển giao không?
- Lịch trực mới đã được tạo và có người tham gia chưa?
- Escalation policy có cập nhật không?
- Alert rules, dashboards và runbooks có tham chiếu ID cũ không?
- Các incident đang mở đã được chuyển giao chưa?
- Kênh thông báo cũ có thể ngừng sau thời điểm nào?

Không xóa route cũ trước khi kiểm tra các alert đang firing và các hệ thống còn phát metadata cũ. Có thể duy trì alias hoặc mapping chuyển tiếp trong một khoảng thời gian được kiểm soát.

## 25. Quyền truy cập và audit cho routing

Thay đổi routing có thể khiến cảnh báo quan trọng bị chuyển hướng, bị mute hoặc không còn người nhận. Quyền cần được giới hạn:

- Ai có thể sửa alert rule?
- Ai có thể thay đổi receiver và routing tree?
- Ai có thể sửa service ownership record?
- Ai có thể thay lịch trực và escalation?
- Ai có thể tạo silence hoặc mute?
- Ai có thể thay integration token?
- Ai xem được nội dung alert có dữ liệu nhạy cảm?

Tách quyền xem, sửa và phê duyệt khi phù hợp. Các thay đổi ảnh hưởng production critical route nên có review hoặc change record.

Audit log cần ghi actor, thời điểm, tài nguyên, giá trị trước/sau, lý do và kết quả. Không ghi token hoặc secret tích hợp vào log. Định kỳ rà soát quyền của bot, service account và người dùng đã rời nhóm.

## 26. Runbook khi cảnh báo không đến đúng owner

Runbook cần giúp người vận hành xác định alert bị mất ở lớp nào.

### A. Xác nhận alert có được tạo

- Kiểm tra rule evaluation và trạng thái firing.
- Xác định alert labels, fingerprint và thời điểm.
- Kiểm tra alert có bị inhibit hoặc silence không.
- Kiểm tra alert có bị drop do validation không.

### B. Kiểm tra ownership resolution

- Xác minh service ID, environment và team label.
- Kiểm tra record trong service catalog.
- Kiểm tra owner, schedule và escalation target.
- Kiểm tra cache hoặc mapping version nếu catalog không truy cập được.
- Nếu không resolve, đưa vào unowned queue và gán người xử lý metadata.

### C. Kiểm tra route và receiver

- Xem route match và thứ tự rule.
- Xác minh receiver thực tế.
- Kiểm tra group/dedup/inhibition.
- Kiểm tra cấu hình notification template.
- Kiểm tra credential và endpoint tích hợp.

### D. Kiểm tra delivery và acknowledgment

- Xem delivery status, provider response và retry.
- Kiểm tra on-call schedule và người đang trực.
- Kiểm tra thiết bị, push, SMS hoặc email theo chính sách.
- Kích hoạt fallback/escalation nếu chưa có người nhận.

### E. Khôi phục và đóng

- Sửa metadata hoặc route qua change process.
- Gửi lại notification nếu cần, tránh tạo incident trùng.
- Xác nhận người đúng đã acknowledge.
- Lưu log và thời gian ở từng bước.
- Tạo follow-up cho nguyên nhân và kiểm thử lại end-to-end.

Runbook phải chỉ rõ owner của alert platform và owner của service được cảnh báo. Khi hai nhóm khác nhau, cần có cách phối hợp và chuyển giao rõ ràng.

## 27. Bằng chứng cần có trong ORR

Hồ sơ định tuyến cảnh báo nên gồm:

| Hồ sơ | Nội dung cần chứng minh |
|---|---|
| Service ownership record | Service ID, owner team, technical/business owner và support hours |
| On-call schedule | Primary, secondary, handoff và coverage |
| Escalation policy | Điều kiện, thời gian, target và điểm dừng |
| Alert metadata standard | Label bắt buộc, giá trị hợp lệ và validation |
| Routing tree | Rule theo service, environment, severity và alert type |
| Receiver inventory | Kênh, integration owner, credential reference và fallback |
| Runbook/dashboard mapping | Liên kết còn hoạt động và người duy trì |
| Notification template | Nội dung, dữ liệu được phép và link nội bộ |
| Group/dedup/inhibition policy | Key, timing, dependency và kiểm tra tránh che alert |
| Unowned alert process | Queue, owner xử lý, SLA và cách sửa metadata |
| Delivery/acknowledgment evidence | Test notification, ack, escalation và resolved |
| Failure-mode test | Catalog/provider/schedule/router outage và fallback |
| Change/audit record | Thay đổi owner, route, schedule, silence và quyền |
| Alert quality review | Noise, false positive, unacknowledged và hành động cải thiện |

Ảnh chụp một notification đến chat channel không đủ chứng minh toàn bộ quy trình. Cần kiểm tra route đầu cuối, đúng người trực, acknowledgment và escalation khi không có phản hồi.

## 28. Checklist readiness

| Câu hỏi | Điều kiện có thể chấp nhận |
|---|---|
| Mỗi alert có service identity hợp lệ không? | Có service ID và metadata bắt buộc |
| Service catalog có owner chính xác không? | Có team, owner, lịch trực và ngày rà soát |
| Route có phân biệt environment không? | Production và non-production đến đúng kênh |
| Severity có định nghĩa hành động không? | Có route, thời gian phản ứng và escalation |
| Critical alert có đến primary on-call không? | Đã test notification và xác nhận người nhận |
| Có secondary/escalation khi không acknowledge không? | Đã thử cả nhánh không phản hồi |
| Grouping/dedup có giảm nhiễu mà không che sự cố không? | Có key, timing và test inhibition |
| Alert thiếu owner được xử lý ra sao? | Có unowned queue, owner và SLA |
| Kênh notification có fallback không? | Có provider/channel độc lập được kiểm thử |
| Nội dung alert có đủ hành động và an toàn không? | Có impact, runbook, dashboard và không lộ secret |
| Alert lifecycle có xử lý resolved và repeat không? | Có test firing/update/resolved |
| Thay đổi owner/schedule có được kiểm soát không? | Có handoff, audit và test lại route |
| Alert pipeline có được giám sát không? | Có delivery, routing, lookup và acknowledgment metrics |
| Runbook có thể được dùng khi routing lỗi không? | Có owner, kênh dự phòng và hướng dẫn rõ |

Nếu critical alert không có người nhận xác định, lịch trực có khoảng trống hoặc không có đường fallback khi notification provider lỗi, đây là khoảng trống readiness cần được xử lý trước khi bàn giao.

## 29. Những sai lầm thường gặp

**Gửi mọi alert về một kênh chung.** Không ai rõ trách nhiệm đầu tiên và cảnh báo dễ bị bỏ qua. Route theo service ownership và severity.

**Hard-code email cá nhân trong alert rule.** Khi người đổi vai trò hoặc nghỉ việc, alert có thể thất lạc. Dùng team và on-call schedule được quản lý.

**Dùng namespace hoặc repository để tự đoán owner.** Tên kỹ thuật có thể không phản ánh trách nhiệm vận hành. Dùng service catalog có owner xác nhận.

**Cho rằng delivered đồng nghĩa acknowledged.** Provider chấp nhận message không chứng minh người trực đã nhận trách nhiệm. Theo dõi acknowledgment và escalation.

**Không có fallback cho service ID không hợp lệ.** Alert có thể rơi vào default receiver không ai theo dõi. Dùng unowned queue có owner và SLA.

**Đặt mọi alert thành critical.** Pager fatigue làm giảm khả năng phản ứng. Severity phải gắn với tác động và hành động.

**Grouping quá rộng hoặc inhibition quá mạnh.** Alert độc lập có thể bị che. Kiểm thử bằng các sự cố đồng thời và ghi dấu vết alert bị inhibit.

**Không kiểm tra lịch trực ngoài giờ.** Schedule có thể tồn tại nhưng không có participant, hoặc người trực không có quyền truy cập. Kiểm tra coverage và access.

**Không kiểm thử provider outage.** Kênh chính có thể là điểm lỗi duy nhất. Cần fallback độc lập và cảnh báo cho alert pipeline.

**Để silence vô thời hạn.** Sự cố mới có thể bị che. Giới hạn thời gian, lý do và audit.

**Quên cập nhật route khi tách hoặc đổi owner dịch vụ.** Alert tiếp tục gửi về team cũ. Gắn ownership update vào quy trình thay đổi service.

**Chỉ kiểm tra alert rule mà không kiểm tra notification cuối cùng.** Rule firing không đảm bảo người trực được đánh thức. Test end-to-end gồm delivery, ack và escalation.

## 30. Tiêu chí hoàn tất định tuyến cảnh báo

Bước đánh giá có thể được xem là hoàn tất khi:

- Mỗi dịch vụ có service ID ổn định, owner team, lịch trực, escalation target và runbook.
- Alert production có metadata hợp lệ về service, environment, severity và loại tín hiệu.
- Quy tắc định tuyến đưa alert đến đúng owner hoặc nhóm chuyên môn theo RACI.
- Critical alert được gửi đến lịch trực phù hợp và có escalation khi không acknowledge.
- Grouping, deduplication, inhibition và repeat interval được kiểm tra để giảm nhiễu mà không che sự cố độc lập.
- Alert thiếu owner hoặc metadata sai được đưa vào unowned queue có người chịu trách nhiệm.
- Có fallback khi service catalog, on-call schedule, router hoặc notification provider không khả dụng.
- Nội dung notification hỗ trợ hành động, có runbook/dashboard và không tiết lộ secret hoặc dữ liệu không được phép.
- Firing, update, resolved, acknowledgment và escalation được kiểm thử đầu cuối.
- Thay đổi ownership, route, receiver, schedule và silence có audit, owner và quy trình kiểm soát.
- Alert pipeline có dashboard, cảnh báo và runbook riêng.
- Kết quả kiểm thử và rủi ro còn lại được lưu trong hồ sơ ORR với owner và thời hạn.

Khi nhóm có thể lần theo một alert từ tín hiệu, service ID và owner record đến đúng lịch trực, xác nhận người nhận đã acknowledge, và chứng minh có đường xử lý khi owner hoặc kênh thông báo không sẵn sàng, định tuyến cảnh báo mới đủ cơ sở để được chấp nhận trong ORR.

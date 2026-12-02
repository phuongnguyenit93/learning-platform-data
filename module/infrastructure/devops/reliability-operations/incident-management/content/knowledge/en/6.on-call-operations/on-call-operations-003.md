# Định tuyến cảnh báo đến đúng đội và đúng người đang trực

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích đường đi từ **tín hiệu giám sát → cảnh báo → chính sách định tuyến → lịch trực → người tiếp nhận → quy trình incident**.
- Xây dựng quy tắc chọn đúng **đội sở hữu dịch vụ** dựa trên metadata và phạm vi hỗ trợ, không phụ thuộc vào tên một cá nhân.
- Kết hợp **mức độ ảnh hưởng, môi trường, giờ hỗ trợ, primary/backup và escalation policy** để quyết định page, gửi thông báo hay tạo ticket.
- Xử lý cảnh báo thiếu chủ sở hữu, phụ thuộc nhiều đội, thay ca, lỗi tích hợp hoặc người nhận không phản hồi mà không bỏ quên cảnh báo nghiêm trọng.
- Kiểm thử đường đi end-to-end, phát hiện định tuyến sai và đo chất lượng routing để cải tiến runbook và ứng phó sau sự cố.

Bài thuộc chương **Trực vận hành** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ **phát hiện, phân cấp tác động, Incident Command, điều tra, giảm thiểu, xác nhận khôi phục** đến **truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Định tuyến cảnh báo kết nối **hệ thống phát hiện lỗi** với **người có khả năng hành động**; cầu nối này sai hoặc chậm có thể khiến việc xử lý bắt đầu muộn dù hệ thống giám sát đã phát hiện đúng.

## 1. Định tuyến cảnh báo là gì?

**Alert routing** là quá trình dùng thông tin của cảnh báo và chính sách vận hành để xác định:

1. **Đội nào** chịu trách nhiệm tiếp nhận đầu tiên cho dịch vụ bị ảnh hưởng?
2. Tín hiệu cần **page khẩn cấp, thông báo theo dõi hay ticket**?
3. **Lịch trực nào** áp dụng, **ai đang là primary và backup** tại thời điểm xảy ra sự cố?
4. Nếu không có người nhận hoặc người nhận thiếu năng lực, **leo thang đến đâu**?
5. Cách nào chứng minh đã gửi đúng nơi, có **ACK hợp lệ** và người nhận đang điều phối việc xử lý?

Một rule gửi email tới nhóm mà không có người theo dõi ngoài giờ không tạo được đường ứng phó cho Sev1. Ngược lại, gọi tất cả kỹ sư cho mọi cảnh báo sẽ gây nhiễu và làm giảm khả năng phản hồi những sự cố thật sự nghiêm trọng.

### 1.1. Phân biệt các cơ chế

| Cơ chế | Câu hỏi nó giải quyết | Ví dụ |
| --- | --- | --- |
| **Alert rule** | Khi nào có tín hiệu đủ điều kiện cảnh báo? | Tỷ lệ thanh toán thành công giảm trong cửa sổ quan sát |
| **Routing policy** | Cảnh báo này thuộc đội và kênh nào? | Payment API production → Core Payment on-call |
| **Schedule resolution** | Tại thời điểm này ai đang trực? | An là primary, Chi là backup |
| **Notification escalation** | Chưa ACK trong thời hạn thì ai được gọi tiếp? | Page backup rồi đầu mối khẩn cấp |
| **Functional escalation** | Đã ACK nhưng cần thêm quyền/chuyên môn thì ai hỗ trợ? | Gọi Data Platform khi database suy giảm |
| **Incident declaration** | Khi nào cần quy trình ứng phó chính thức? | Ảnh hưởng thanh toán vượt ngưỡng Sev1 |
| **Incident Command** | Ai điều phối nhiều đội, quyết định và nhịp cập nhật? | IC phân vai responder và truyền thông |

**ACK chỉ có nghĩa là responder đã xác nhận tiếp nhận trách nhiệm**, không phải hệ thống đã phục hồi. Tương tự, một cảnh báo được ghi là “sent” chưa chứng minh người đang trực đã nhận và có thể xử lý.

### 1.2. Đường đi tổng thể

~~~mermaid
flowchart LR
    A["SLI / metrics / logs / synthetic checks"] --> B["Alert rule"]
    B --> C["Chuẩn hóa và kiểm tra metadata"]
    C --> D{"Routing policy"}
    D -->|"Khẩn cấp"| E["Đội sở hữu + lịch trực"]
    D -->|"Không khẩn cấp"| T["Ticket / kênh theo dõi"]
    D -->|"Thiếu owner hoặc cấu hình"| F["Fallback có người chịu trách nhiệm"]
    E --> P["Primary đang trực"]
    P --> Q{"ACK hợp lệ?"}
    Q -->|"Có"| I["Triage / mở incident nếu cần"]
    Q -->|"Không"| S["Backup / tuyến leo thang"]
    S --> I
    F --> I
    I --> R["Giảm thiểu / xác minh khôi phục / hậu sự cố"]
~~~

Đây là **mô hình trách nhiệm**, không đại diện một sản phẩm cụ thể. Mỗi bước cần có dữ liệu theo dõi: nguồn alert, rule trúng, đội/lịch được chọn, người được gọi, mốc ACK và liên kết ticket/incident.

## 2. Nguồn sự thật về quyền sở hữu dịch vụ

Muốn đến **đúng đội**, trước hết phải biết ai chịu trách nhiệm về dịch vụ. Tránh suy đoán bằng tên máy chủ, chuỗi tự do trong message hoặc người gần đây nhất từng sửa lỗi.

### 2.1. Service catalog và ánh xạ owner

Một **service catalog** hoặc hệ thống quản lý ownership nên cung cấp:

| Trường | Ý nghĩa | Giá trị ví dụ |
| --- | --- | --- |
| `service_id` | Định danh dịch vụ ổn định | `payment-api` |
| `owning_team` | Đội chịu trách nhiệm tiếp nhận ban đầu | `core-payment` |
| `environment_scope` | Các môi trường được bao phủ | `prod`, `dr-prod` |
| `support_policy` | Loại hỗ trợ và giờ cam kết | `payment-24x7` |
| `primary_schedule` | Tham chiếu đến lịch trực chính | `core-payment-primary` |
| `backup_schedule` | Tham chiếu đến lịch dự phòng | `core-payment-backup` |
| `dependency_owners` | Đội chuyên môn có thể cần hỗ trợ | `data-platform`, `network` |
| `runbook_url` | Tài liệu tiếp nhận và giảm thiểu | Liên kết nội bộ được quản lý |
| `catalog_owner` | Người/đội duyệt metadata | Người duy trì danh mục dịch vụ |

Đây là dữ liệu **minh họa**, không phải tên đội thật. Quy trình thay đổi phải cập nhật catalog khi dịch vụ chuyển ownership, tách hoặc sáp nhập nhóm. Một mã dịch vụ ổn định giúp policy tiếp tục hoạt động khi tổ chức thay đổi.

### 2.2. Đừng gắn cứng một kỹ sư vào rule

Ví dụ cấu hình sai: “Khi Payment API lỗi thì nhắn An” vì An là người có kinh nghiệm nhất. Sau khi An chuyển ca/nghỉ phép, rule vẫn nhắn nhầm người.

Thiết kế đúng:

~~~text
Alert(service_id=payment-api, environment=prod, severity=sev1)
  → Catalog xác nhận owner = core-payment
  → Policy production critical = payment-24x7
  → Resolve schedule = core-payment-primary
  → Primary tại thời điểm page = người đang trực theo lịch chính thức
  → Nếu không ACK = backup theo lịch → tuyến escalation cuối
~~~

Danh tính cá nhân phải được **giải quyết tại thời điểm gửi page**, xét cả thay ca/override có hiệu lực. Không sao chép danh sách số điện thoại tĩnh vào nhiều alert rule.

### 2.3. Nếu cảnh báo không có owner

Một Sev1 có `service_id` thiếu hoặc không tồn tại **không được bị drop âm thầm**. Chính sách phải xác định:

- **Tuyến fallback khẩn cấp** có lịch trực và người chịu trách nhiệm triage ban đầu.
- Sự kiện kiểm toán giải thích vì sao không tìm được owner.
- Ticket sửa dữ liệu nguồn/catalog với người chịu trách nhiệm.
- Quy trình chuyển giao sang đội phù hợp **có xác nhận đã nhận việc**.

Fallback phải có **SLA/khung phản hồi nội bộ**, primary/backup và diễn tập. Hộp thư chung không người theo dõi không đủ làm fallback cho cảnh báo nghiêm trọng.

## 3. Chuẩn hóa hợp đồng dữ liệu của alert

Routing không đáng tin nếu nguồn giám sát gửi cùng một ý nghĩa với nhiều giá trị nhãn khác nhau, thiếu trường cần thiết hoặc chứa dữ liệu nhạy cảm.

### 3.1. Các trường cốt lõi

| Trường | Mục đích | Ví dụ / lưu ý |
| --- | --- | --- |
| `alertname` | Loại điều kiện hoặc triệu chứng | `PaymentSuccessRateDrop` |
| `service_id` | Khóa tra service catalog | `payment-api`, phải được kiểm soát |
| `environment` | Phân biệt production/staging/dev | `prod` |
| `severity` | Mức độ ảnh hưởng theo quy định tổ chức | `sev1`, có thể cần điều chỉnh sau triage |
| `region` / `cluster` | Phạm vi xảy ra lỗi nếu liên quan | Chỉ dùng chọn owner khi ownership theo vùng khác nhau |
| `source` | Nơi phát hiện sự cố | `prometheus`, `synthetic` |
| `starts_at` | Thời điểm tín hiệu bắt đầu | Thời gian có timezone/UTC |
| `alert_id` / `fingerprint` | Phục vụ theo dõi và chống trùng | Không đồng nghĩa ID incident |
| `summary` | Mô tả tác động hoặc triệu chứng | Không chứa token, PII, dữ liệu thẻ |
| `runbook_url` | Hướng dẫn xử lý | Cần còn hoạt động, đúng quyền truy cập |
| `dashboard_url` | Quan sát mức độ ảnh hưởng | Nên dẫn tới phạm vi dịch vụ liên quan |

`owning_team` có thể xuất hiện trong alert, nhưng phải đến từ nguồn **được tin cậy** hoặc đối chiếu với catalog. Một workload không được quản lý không nên được phép thay nhãn để tự chuyển page sang đội khác.

### 3.2. Ví dụ dữ liệu chuẩn hóa

~~~yaml
# Dữ liệu minh họa; không phải cấu hình hoàn chỉnh của công cụ paging.
alert_id: "evt-2026-1201-0042"
alertname: PaymentSuccessRateDrop
service_id: payment-api
environment: prod
region: ap-southeast-1
severity: sev1
source: synthetic-monitoring
starts_at: "2026-12-01T14:07:00Z"
summary: "Tỷ lệ giao dịch thanh toán thành công suy giảm"
runbook_url: "https://internal.example/runbooks/payment-success-rate"
dashboard_url: "https://internal.example/dashboards/payment-api"
~~~

**Severity phản ánh tác động đến khách hàng/kinh doanh và rủi ro**, không chỉ độ cao của CPU hoặc số pod khởi động lại. Tín hiệu an ninh, nguy cơ mất dữ liệu hay giao dịch sai có thể dùng tuyến khẩn cấp riêng theo chính sách.

### 3.3. Kiểm tra đầu vào

- **Giá trị hợp lệ:** severity, environment và loại sự kiện phải có danh sách cho phép; `prod` và `production` cần được chuẩn hóa một cách nhất quán.
- **Trường ổn định:** route theo service/team có thẩm quyền, tránh dùng request ID, pod ID hoặc IP tạm thời làm owner.
- **Metadata có nguồn:** ghi rõ hệ thống nào gắn severity, owner và thời điểm quyết định; không để payload tùy ý bỏ qua policy bảo mật.
- **Thông tin nhạy cảm:** lọc token, mật khẩu, dữ liệu cá nhân và thanh toán khỏi nhãn, URL hoặc message paging.
- **Thiếu trường:** đánh dấu metadata invalid, ghi nguyên nhân và route fallback thích hợp với rủi ro; không tự giảm Sev1 thành ticket chỉ vì thiếu nhãn.

## 4. Chính sách ưu tiên rule: chọn đúng đường đi

Một alert có thể khớp nhiều điều kiện cùng lúc như “production”, “payment”, “sev1” và “security”. Cần thứ tự ưu tiên **rõ ràng, xác định, kiểm thử được**. Ví dụ:

1. **Tuyến khẩn cấp đặc biệt** đã được phê duyệt: bảo mật, rủi ro mất dữ liệu hoặc quyền truy cập khẩn cấp.
2. **Owner theo dịch vụ và môi trường**: xác định đội có trách nhiệm tiếp nhận đầu tiên.
3. **Policy theo severity và khung giờ**: page ngay, page trong giờ cam kết hoặc ticket.
4. **Lịch trực có hiệu lực**: giải quyết primary và backup ở thời điểm phát cảnh báo.
5. **Fallback**: gọi đội intake đã định nghĩa nếu owner/lịch/route không hợp lệ.
6. **Escalation**: xử lý chưa ACK hoặc người đã ACK cần hỗ trợ thêm.

Đây là **thứ tự gợi ý**, mỗi công cụ có ngữ nghĩa chọn route khác nhau. Có sản phẩm dừng ở rule đầu tiên khớp; có sản phẩm tiếp tục nhiều nhánh. Khi triển khai phải xác định rõ **rule nào ưu tiên, khi nào dừng, khi nào đồng thời thông báo nhiều đội**.

### 4.1. Ma trận định tuyến minh họa

Giả sử Payment API do Core Payment sở hữu; cơ sở dữ liệu dùng chung do Data Platform sở hữu.

| Alert / ngữ cảnh | Đội nhận đầu tiên | Hình thức | Lý do |
| --- | --- | --- | --- |
| Payment API **production**, Sev1 vì thanh toán lỗi diện rộng | Core Payment on-call | Page primary; huy động IC/backup theo quy trình | Dịch vụ khách hàng đang bị ảnh hưởng |
| Payment API **production**, Sev2 | Core Payment on-call | Page theo cam kết hỗ trợ | Cần responder sớm và có backup |
| Payment API **staging**, lỗi kiểm thử không ảnh hưởng production | Core Payment backlog | Ticket trong giờ hỗ trợ | Không cần đánh thức người ngoài giờ |
| Database dùng chung suy giảm, ảnh hưởng nhiều ứng dụng | Data Platform on-call và các service owner liên quan | Page theo mức nghiêm trọng; điều phối đa đội | Cần owner hạ tầng và owner tác động nghiệp vụ |
| Dấu hiệu rò rỉ bí mật liên quan Payment API | Security on-call cùng Core Payment theo policy | Tuyến khẩn cấp chuyên trách | Bảo toàn bằng chứng, ngăn lan rộng |
| Sev1 với `service_id` không hợp lệ | Incident intake / fallback on-call | Page fallback và mở ticket sửa metadata | Không bỏ quên alert thiếu owner |
| Metric nhiễu không có hành động khẩn cấp | Queue của owner | Ghi sự kiện/ticket, không page | Giảm alarm fatigue |

**Sev1/Sev2/Sev3 là ví dụ về thang mức độ.** Tổ chức có thể dùng P0–P3 hay thang khác; cần phân biệt độ nghiêm trọng tác động với độ ưu tiên backlog.

### 4.2. Route theo môi trường và khung giờ

“Dịch vụ chạy 24×7” không nghĩa mọi alert đều page 24×7. Một policy có thể phân biệt:

- **Critical 24×7:** chức năng trọng yếu mất khả năng sử dụng, rủi ro dữ liệu/an ninh, tác động lớn.
- **Operational hours:** vấn đề vận hành chưa khẩn cấp trong khung như 08:00–17:00 theo chính sách.
- **Asynchronous:** ticket cho staging, tối ưu hiệu năng hoặc xử lý dài hạn.

Giờ hỗ trợ phải nêu timezone, cuối tuần, ngày lễ và override. Với lịch đa quốc gia, hệ thống phải xử lý giờ mùa hè (DST) và không dùng timestamp địa phương mơ hồ.

## 5. Gắn policy với lịch primary/backup

**Routing chọn đội**, còn **schedule resolution chọn con người**. Hai bước này có thể được điều chỉnh độc lập, nhưng phải có cùng nguồn thông tin được phê duyệt.

Ví dụ lịch Core Payment chạy từ 09:00 thứ hai đến 09:00 thứ hai tuần kế, múi giờ Asia/Ho_Chi_Minh:

| Tuần | Primary | Backup |
| --- | --- | --- |
| 1 | An | Chi |
| 2 | Bình | Dũng |
| 3 | Chi | An |
| 4 | Dũng | Bình |

Nếu Sev1 đến lúc **21:07 ICT tuần 1**, hệ thống gọi An trước, rồi Chi khi quá hạn ACK. Nếu alert mới đến sau mốc **09:00 ICT ngày đổi ca sang tuần 2**, hệ thống phải gọi Bình, với backup Dũng. Một **incident đang mở** được bàn giao theo quy trình riêng, không tự nhiên đổi người xử lý chỉ vì schedule vừa đổi.

### 5.1. Bất biến bắt buộc

- Trong toàn bộ giờ cam kết có primary và backup **hợp lệ, khác người**, hoặc cơ chế thay thế được phê duyệt.
- Người trong lịch thực sự đủ năng lực, quyền truy cập và thiết bị nhận thông báo.
- Hoán đổi ca, nghỉ phép, ca đặc biệt và thời điểm hiệu lực phải cập nhật **nguồn lịch chính thức**.
- Thông báo riêng trong chat không thay thế cấu hình pager; số điện thoại cá nhân không bị copy vào alert rule.
- Nếu không truy vấn được lịch hoặc lịch trống, hệ thống **ghi lỗi và route fallback** có người chịu trách nhiệm.
- Cả người mới và người cũ hiểu trách nhiệm đối với alert mới so với incident đang mở.

**Primary đã ACK vẫn có thể gọi backup ngay** khi mức ảnh hưởng lớn hoặc có nhiều incident đồng thời. Đó là huy động nguồn lực, khác với escalation vì primary không phản hồi.

## 6. Cấu hình chính sách minh họa

Ví dụ sau dùng **YAML giả lập** để giải thích cấu trúc; **không phải cú pháp chạy trực tiếp** của Alertmanager, PagerDuty hay nền tảng khác. Khi triển khai cần dùng schema thực của công cụ và xác minh hành vi khi nhiều rule cùng khớp.

~~~yaml
# PSEUDO-CONFIG: dùng cho đào tạo, không triển khai trực tiếp.
routing_policy:
  version: 1
  time_zone: Asia/Ho_Chi_Minh
  catalog_source: approved-service-catalog

  validation:
    required: [alertname, service_id, environment, severity]
    on_invalid_critical: emergency-intake-oncall
    on_invalid_routine: operations-triage-queue

  routes:
    - id: security-critical
      priority: 10
      match:
        signal_class: security-critical
      target: security-oncall
      notify_service_owner: true
      channel: page

    - id: payment-production-sev1
      priority: 20
      match:
        service_id: payment-api
        environment: prod
        severity: sev1
      team: core-payment
      primary_schedule: core-payment-primary
      backup_schedule: core-payment-backup
      channel: page

    - id: payment-production-sev2
      priority: 30
      match:
        service_id: payment-api
        environment: prod
        severity: sev2
      team: core-payment
      primary_schedule: core-payment-primary
      backup_schedule: core-payment-backup
      channel: page

    - id: staging-routine
      priority: 80
      match:
        environment: staging
        severity: sev3
      team_from_catalog: true
      channel: ticket

  fallback:
    critical: emergency-intake-oncall
    routine: operations-triage-queue

  escalation:
    first_page: "T+0m"
    no_ack_page_backup: "T+5m"
    no_ack_page_last_resort: "T+10m"
    last_resort: incident-escalation-lead

  audit:
    record_policy_version: true
    record_route_and_owner: true
    record_schedule_and_recipient: true
    record_delivery_ack_escalation: true
~~~

Các mốc **T+5/T+10 phút chỉ để diễn tập**, phải hiệu chỉnh theo severity và khả năng đáp ứng thực tế. Rule đặc biệt như security có thể cần **Security giữ vai trò lead, service owner hỗ trợ**, thay vì tạo nhiều cuộc điều phối độc lập.

### 6.1. Thuật toán mô tả

~~~text
route(alert, now):
    normalized = normalize_and_validate(alert)
    if invalid:
        record_metadata_error(normalized)
        return fallback_for_risk(normalized)

    owner = catalog.lookup(normalized.service_id,
                           normalized.environment)
    if owner missing:
        record_owner_resolution_error(normalized)
        return fallback_for_risk(normalized)

    policy = choose_policy_by_precedence(normalized, owner)
    if policy missing:
        record_unmatched_policy(normalized)
        return fallback_for_risk(normalized)

    if policy.delivery_mode == "ticket":
        return create_ticket(owner.queue, normalized)

    schedule = resolve_schedule(policy, owner, now)
    if schedule missing or invalid:
        record_schedule_gap(normalized)
        return fallback_for_risk(normalized)

    page(schedule.primary, normalized)
    if no_valid_ack_at(policy.backup_deadline):
        page(schedule.backup, normalized)
    if no_valid_ack_at(policy.last_resort_deadline):
        page(policy.last_resort, normalized)

    record_route_decision(owner, policy, schedule, normalized)
~~~

Đây là **pseudocode**: thực tế gửi page, nhận ACK và kích hoạt escalation diễn ra bất đồng bộ. Phải xử lý retry idempotent, ACK đến trễ, sự kiện lặp, sự cố mạng và việc nhận notification có thể khác thời gian gửi.

## 7. Khi nào escalation và khi nào mở incident?

### 7.1. Escalation do không ACK

| Mốc từ page đầu tiên | Điều kiện | Hành động minh họa |
| --- | --- | --- |
| **T+0** | Alert đủ điều kiện page | Gọi primary theo lịch |
| **T+5 phút** | Chưa có ACK hợp lệ | Gọi backup, ghi mốc và người liên hệ |
| **T+10 phút** | Vẫn chưa có ACK | Gọi tuyến escalation cuối hoặc intake |
| **Ngay khi ACK** | Có responder nhận trách nhiệm | Triage, đánh giá tác động, sử dụng runbook |
| **Trong incident** | Ảnh hưởng lớn hoặc vượt khả năng một người | Huy động IC/SME/backup, phân công và truyền thông |

Quy trình phải làm rõ **ai đang thực sự chịu trách nhiệm** khi ACK đến muộn: ví dụ primary ACK sau lúc backup đã nhận việc. Người xử lý và IC (nếu có) công bố phân công, tránh hai người cùng thực hiện thay đổi xung đột.

### 7.2. Đã ACK nhưng vẫn phải gọi hỗ trợ

Tình huống **thiếu quyền truy cập**: primary ACK trong một phút nhưng không có quyền thực hiện thao tác được phê duyệt. Timer “no ACK” sẽ không kích hoạt backup. Primary phải chủ động gọi người có quyền, theo runbook hoặc tuyến chuyên môn.

Tình huống **Sev1 ảnh hưởng nhiều dịch vụ**: primary ACK ngay nhưng cần người điều phối, người xử lý database và người cập nhật stakeholder. IC có thể được kích hoạt ngay khi mức ảnh hưởng đạt tiêu chí, **không cần đợi hết thời hạn escalation**.

Tình huống **ACK rồi mất liên lạc**: công cụ hiển thị ACK không đồng nghĩa tiến độ ứng phó đang được duy trì. Cần quy định cách nhận ra trạng thái không còn responder và bàn giao sang backup có xác nhận.

## 8. Giảm nhiễu: dedup, grouping, silence và inhibition

Một lỗi database có thể sinh hàng trăm alert từ API, queue, worker và hạ tầng. Gửi từng alert như một page độc lập tạo nhiễu, nhưng gom mọi thứ quá rộng lại có thể che một Sev1 mới.

| Cơ chế | Mục tiêu | Rủi ro |
| --- | --- | --- |
| **Deduplication** | Không phát thông báo trùng vô hạn cho cùng alert | Khóa dedup quá rộng làm mất sự kiện khác |
| **Grouping/correlation** | Gom thông tin liên quan cho responder | Gộp nhiều incident độc lập, bỏ sót owner |
| **Silencing** | Tạm dừng thông báo theo phạm vi/thời hạn đã duyệt | Silence hết hạn nhưng không ai gỡ, chặn cả critical |
| **Inhibition** | Ức chế alert phụ khi đã có alert nguyên nhân đại diện | Ẩn nhầm dấu hiệu tác động khách hàng |

Nguyên tắc thực hành:

- Page phải đi kèm **hành động mong đợi** và runbook. Không đánh thức người trực bằng thông báo không thể hành động.
- Dedup theo dấu hiệu ổn định, ví dụ loại alert + service + environment + phạm vi phù hợp; không dùng request ID thay đổi liên tục.
- Giữ khả năng **nâng mức thông báo** nếu trong group xuất hiện Sev1 mới hoặc ảnh hưởng lan rộng.
- Mọi silence cần **người sở hữu, lý do, phạm vi, thời hạn kết thúc** và nhật ký phê duyệt.
- Đừng ức chế alert ứng dụng chỉ vì đã có alert database nếu việc đó khiến không ai chịu trách nhiệm trải nghiệm thanh toán.
- Ưu tiên gửi đúng đội và đúng người hơn gửi rộng “cho chắc”; tăng cường fallback và kiểm tra metadata thay cho broadcast.

## 9. Xử lý tình huống phức tạp

### 9.1. Một sự cố nhiều đội

Payment API timeout khi gọi database dùng chung. Luồng hợp lý:

1. Alert tác động Payment API ban đầu đến **Core Payment**.
2. Primary xác minh giao dịch thất bại, ghi triệu chứng và thời điểm.
3. Có bằng chứng database liên quan thì gọi **Data Platform on-call** nhận đầu việc điều tra cụ thể.
4. Nếu mức tác động đủ nghiêm trọng, kích hoạt **IC** để phân vai, thống nhất mục tiêu và nhịp cập nhật.
5. Core Payment vẫn xác minh hành trình thanh toán; Data Platform xác minh nền tảng; các bên bàn giao công việc khi người nhận **xác nhận trách nhiệm**.

Không tự động chuyển mọi alert ứng dụng sang đội database chỉ vì có triệu chứng về kết nối; điều này có thể xóa mất góc nhìn tác động của người dùng.

### 9.2. Không rõ owner hoặc rule không khớp

- Ghi alert/metadata và lý do không xác định được route.
- Đưa cảnh báo nghiêm trọng đến **tuyến fallback có người trực**; giữ thông tin đủ để triage.
- Không chuyển Sev1 sang queue ít khẩn cấp chỉ do metadata thiếu.
- Ghi ticket sửa catalog/producer, thêm test và kiểm tra lại sau khi thay đổi.
- Nếu nghi nhãn bị giả mạo, xác minh nguồn và không để payload chưa tin cậy vượt ranh giới an ninh.

### 9.3. Dịch vụ chuyển chủ sở hữu

Khi chuyển Payment API từ đội A sang đội B, cần công bố mốc hiệu lực và kiểm tra:

- Catalog, routing policy, schedule primary/backup, runbook, escalation và quyền production.
- Người chịu trách nhiệm các incident đang mở, trạng thái các silence và việc tồn.
- Thử alert đúng hai bên mốc chuyển giao; test fallback nếu đội mới chưa sẵn sàng.
- Kiểm toán sau chuyển giao để bảo đảm không còn rule cũ gắn tên người của đội A.

### 9.4. Cảnh báo đến sai người sau giao ca

Kiểm tra timestamp và timezone, override có hiệu lực, cache của schedule, retry của notification cũ, alert được tạo trước hay sau giao ca và tình trạng incident đang mở. Không chỉ đổi số điện thoại rồi dừng: **cần tìm nguyên nhân route sai** và kiểm thử lại quanh mốc giao ca.

### 9.5. Provider paging hoặc mạng bị lỗi

Hệ thống phải có đường thông báo thay thế phù hợp: đầu mối khởi động call tree, kênh dự phòng đủ độc lập, cách xác minh một người thật đã nhận và cách lưu log tạm thời. Không lưu số điện thoại cá nhân, token hoặc bí mật trong runbook công khai; dùng danh bạ có kiểm soát truy cập.

## 10. Kiểm thử routing: mô phỏng và end-to-end

**Cấu hình hợp lệ về cú pháp chưa chứng minh routing đúng.** Lịch có thể trống, người trực có thể thiếu quyền, escalation có thể trỏ nhầm hoặc thiết bị không nhận thông báo.

### 10.1. Hai lớp kiểm thử

**Kiểm thử logic / simulation:** đưa alert và timestamp giả định, xác nhận route ID, đội, schedule, delivery mode và người nhận dự kiến. Không gửi page thật.

**Kiểm thử end-to-end có kiểm soát:** phát sự kiện thử qua đúng tích hợp, xác nhận router chọn đúng rule, notification đến đúng tài khoản/thiết bị, ACK và trường hợp backup khi primary giả lập không ACK. Thực hiện trong phạm vi đã được phép, tránh gây nhiễu ca trực thật.

### 10.2. Ma trận test đề xuất

| Test | Điều kiện | Kết quả kỳ vọng |
| --- | --- | --- |
| R01 | `payment-api/prod/sev1` trong giờ | Page primary Core Payment |
| R02 | Cùng alert Sev1 lúc 02:00 ICT | Vẫn page nếu critical 24×7 |
| R03 | `payment-api/staging/sev3` | Ticket đúng queue, không page ngoài giờ |
| R04 | Primary không ACK hết hạn | Backup được gọi, có log escalation |
| R05 | Primary/backup đều không ACK | Tuyến cuối được kích hoạt |
| R06 | Override hoặc đổi ca vừa có hiệu lực | Alert mới đến người mới đang trực |
| R07 | `service_id` không được đăng ký, Sev1 | Fallback khẩn cấp và ticket sửa metadata |
| R08 | Severity thiếu/không hợp lệ | Validator ghi lỗi, bảo toàn tuyến xử lý rủi ro cao |
| R09 | `signal_class=security-critical` | Đúng tuyến Security và owner liên quan |
| R10 | Nhiều alert lặp cùng nguyên nhân | Dedup/group đúng; Sev1 mới vẫn xuất hiện rõ |
| R11 | Hai route khớp cùng lúc | Đúng thứ tự và hành vi multi-route đã định nghĩa |
| R12 | Provider paging ngừng hoạt động | Kênh dự phòng có người nhận thực tế |
| R13 | Owner chuyển đội có mốc hiệu lực | Route trước/sau mốc theo catalog được duyệt |
| R14 | Retry notification sau ACK | Không mở xử lý trùng gây hại, vẫn có audit |
| R15 | Lỗi nền tảng lan sang nhiều sản phẩm | Có owner cho từng hạng mục và IC khi cần |

### 10.3. Bằng chứng cần lưu

- ID alert thử, severity, environment, timestamp với múi giờ.
- Phiên bản service catalog, routing policy và lịch on-call.
- Rule khớp, đội, schedule, người nhận thật và trạng thái delivery.
- Mốc ACK/escalation, link ticket hoặc incident tương ứng.
- Sai khác giữa kết quả dự kiến và quan sát; chủ sở hữu sửa và kết quả test lại.

Không chủ động gây lỗi production chỉ để chứng minh routing khi chưa được phê duyệt; ưu tiên test notification và mô phỏng trong môi trường an toàn.

## 11. Đo chất lượng định tuyến

Một hệ thống báo “notification sent” cho 100% alert vẫn có thể chậm ứng phó nếu gửi sai người. Theo dõi thêm:

| Chỉ số | Cách hiểu | Điều cần điều tra |
| --- | --- | --- |
| **Tỷ lệ route hợp lệ** | Alert có rule/owner/schedule hoặc ticket đích hợp lệ | Metadata thiếu, catalog lỗi |
| **First correct owner** | Alert đến đội có trách nhiệm đầu tiên theo đánh giá | Rule quá rộng, ownership cũ |
| **Fallback rate** | Tỷ lệ alert đi qua tuyến dự phòng | Catalog chưa đầy đủ, lịch bị lỗi |
| **Time to acknowledge (TTA)** | Từ lúc page đến ACK hợp lệ; xem median/P95 | Chậm gửi, sai người, quá tải |
| **No-ACK escalation rate** | Tỷ lệ page phải đến backup/tuyến cuối | Lịch không thực tế, thiết bị không nhận |
| **Misroute / off-hours noise** | Page sai đội, sai giờ hoặc không hành động được | Severity/rule sai, thông báo trùng |
| **Coverage gaps** | Phút trong giờ cam kết thiếu primary/backup hợp lệ | Nghỉ phép, override, thiếu nhân lực |
| **Chất lượng thay đổi policy** | Tỷ lệ change có simulation và test đạt | Lỗi tái diễn khi chuyển đội/đổi ca |

Công thức minh họa:

~~~text
First correct owner (%) =
    Số alert đã đánh giá và đến đúng đội chịu trách nhiệm lần đầu
    ------------------------------------------------------------- × 100
           Tổng số alert được đánh giá về quyền sở hữu
~~~

Cần thống nhất mẫu số, tránh chỉ đánh giá Sev1 và bỏ qua page sai của các ca bình thường. Phân tích theo dịch vụ, đội, severity, khung giờ và tuần; dùng dữ liệu để **cải tiến hệ thống**, không đơn lẻ quy trách nhiệm cá nhân.

### 11.1. Giám sát chính hệ thống routing

Nên có cảnh báo khi:

- Dịch vụ critical mất owner hoặc primary/backup trong giờ cam kết.
- Hệ thống paging/API báo lỗi hoặc hàng đợi notification tích tụ.
- Tỷ lệ route vào fallback tăng bất thường.
- Silence critical quá hạn, rule bị đổi không có đánh giá hoặc catalog không đồng bộ.
- Không thể xác minh lịch trực thực tế hoặc số lượng page sai tăng nhanh.

Cảnh báo về **provider paging bị lỗi** không nên chỉ đi qua chính provider đó. Cần tuyến giám sát/kênh dự phòng phù hợp.

## 12. Kiểm soát thay đổi rule và ownership

Một thay đổi nhỏ như đổi tên môi trường có thể khiến Sev1 không còn khớp policy. Quản lý routing như cấu hình sản xuất có version, review, kiểm thử và rollback.

1. **Ghi mục đích thay đổi:** dịch vụ nào, severity nào, giờ nào, nhóm nào bị tác động.
2. **Xác nhận owner và lịch:** đội nhận có đủ quyền, primary/backup, runbook và kênh liên hệ chưa?
3. **Đánh giá ảnh hưởng đang diễn ra:** alert đang mở, incident, silence và notification đang retry.
4. **Chạy test matrix:** các route thông thường, ngoại lệ, fallback, security, ngoài giờ và sát giao ca.
5. **Áp dụng có kiểm soát:** ghi phiên bản, người duyệt và mốc hiệu lực.
6. **Kiểm thử end-to-end:** xác nhận người trực thực sự nhận được notification và ACK trong bài test.
7. **Giám sát sau đổi:** misroute, fallback, time-to-ACK và dấu hiệu thiếu coverage.
8. **Rollback nếu cần:** khôi phục phiên bản policy đã kiểm chứng, đồng thời xác minh đội trong bản cũ còn có lịch và quyền hợp lệ.
9. **Cập nhật tài liệu:** catalog, runbook, hướng dẫn trực và lesson learned từ sự cố.

Với incident đang mở, **thay đổi policy không thay thế bàn giao trách nhiệm**. IC quyết định người giữ nhiệm vụ và mốc chuyển giao.

## 13. Case study: đến đúng đội nhưng sai người

**Bối cảnh giả định:** Core Payment chịu trách nhiệm Payment API production. Lịch đổi ca lúc **09:00 ICT**. Sau đổi ca, **Bình primary, Dũng backup**, nhưng một rule cũ vẫn page thẳng **An**, người vừa hết ca. Lúc **09:12 ICT**, tỷ lệ giao dịch thành công giảm mạnh, đủ tiêu chí Sev1.

### 13.1. Điều xảy ra với cấu hình sai

| Giờ ICT | Sự kiện | Tác động |
| --- | --- | --- |
| **09:12** | Alert Sev1 có `service_id=payment-api` | Xác định đúng đội Core Payment |
| **09:12** | Rule gọi An do gắn cứng recipient | Người đang trực Bình không nhận |
| **09:17** | An không ACK; backup cũng cấu hình sai | Mất thời gian huy động |
| **09:22** | Tuyến cuối tìm và gọi Bình | Responder tiếp nhận muộn |
| **Sau incident** | Review rule và lịch phát hiện cấu hình cũ | Có hành động sửa và test lại |

### 13.2. Hành vi khi routing đúng

1. Alert được chuẩn hóa và tra catalog, xác định `core-payment`.
2. Policy Sev1 production chọn lịch on-call của đội.
3. Tại **09:12 ICT**, resolver lấy **Bình primary, Dũng backup** theo ca đã có hiệu lực.
4. Bình ACK, triage. Khi xác minh ảnh hưởng giao dịch diện rộng, kích hoạt quy trình Incident Command và gọi các đội phụ thuộc theo bằng chứng.
5. Responder giảm thiểu theo runbook; IC điều phối và cập nhật; cả hai xác minh kết quả thanh toán, dữ liệu và backlog trước khi đóng.
6. Postmortem không đổ lỗi phân tích chuỗi alert → route → người nhận → ACK → giảm thiểu, đồng thời bổ sung test **trước và sau mốc giao ca** để lỗi không tái diễn.

Tất cả tên, thời điểm và diễn biến đều **giả định**. Bài học: “đến đúng đội” chưa đủ; đường đi phải đến **đúng người chịu trách nhiệm ở thời điểm cần ứng phó**, có backup và escalation đáng tin.

## 14. Bài thực hành thiết kế policy

Giả sử có:

- **Core Payment:** sở hữu Payment API; Sev1/Sev2 production được hỗ trợ 24×7.
- **Data Platform:** sở hữu database chung; trực sự cố nghiêm trọng 24×7.
- **Security:** có đường khẩn cấp cho xâm nhập và lộ thông tin bí mật.

Thời điểm giả định **23:30 ICT**, Core Payment đang có **An primary và Chi backup**.

| Alert | Dữ liệu đầu vào | Câu hỏi |
| --- | --- | --- |
| **A** | `payment-api/prod/sev1`, nhiều giao dịch thanh toán thất bại | Ai nhận đầu tiên, nếu không ACK thì sao? |
| **B** | `payment-api/staging/sev3`, một job kiểm thử lỗi | Có page ngoài giờ không? |
| **C** | `payment-api/prod/security-critical`, nghi lộ khóa | Đội nào tham gia, ai điều phối? |
| **D** | `service_id=unknown/prod/sev1` | Làm sao không bỏ quên sự cố? |
| **E** | `payment-api/prod/sev2`, nhiều lỗi kết nối database | Owner tiếp nhận và đội hỗ trợ là ai? |

### 14.1. Gợi ý đáp án

**A:** Catalog chỉ đến Core Payment; primary An được page. Nếu hết thời hạn không ACK, gọi Chi rồi tuyến cuối. Nếu tác động Sev1 được xác minh, kích hoạt IC.

**B:** Ticket tới queue staging của Core Payment theo khung cam kết, không đánh thức người ngoài giờ khi không có ngoại lệ khẩn cấp.

**C:** Theo policy an ninh, gọi Security và Core Payment ở vai trò tương ứng; dữ liệu nhạy cảm không được đưa vào thông báo rộng. Khi mở incident, phải có IC và người sở hữu việc giảm thiểu.

**D:** Kiểm tra metadata, route Sev1 tới fallback khẩn cấp có người trực, sau đó xác minh owner và mở ticket sửa nguồn nhãn/catalog.

**E:** Core Payment tiếp nhận triệu chứng của Payment API; gọi Data Platform khi có chứng cứ về database; IC phối hợp nếu ảnh hưởng lan rộng.

Người học cần nộp thêm **sơ đồ route có backup/escalation** và ít nhất **một test case quanh mốc giao ca**. Đáp án được đánh giá theo cách chọn route, lịch, người có hiệu lực, lý do leo thang và bằng chứng xác minh, không chỉ tên đội.

## 15. Checklist triển khai routing đáng tin cậy

### Metadata và ownership

- [ ] Dịch vụ quan trọng có `service_id` ổn định, owner được duyệt và giờ hỗ trợ rõ.
- [ ] Alert mang đủ service, environment, severity, dấu hiệu; có validation và chuẩn hóa nhãn.
- [ ] Policy dùng catalog/schedule, không gắn cứng tên người.
- [ ] Sev nghiêm trọng thiếu owner hoặc rule có tuyến fallback có người thật.

### Chính sách, lịch trực và escalation

- [ ] Thứ tự ưu tiên khi nhiều route khớp và cơ chế gửi đa đội đã được công bố.
- [ ] Page/ticket theo severity, môi trường và giờ hỗ trợ đã kiểm tra.
- [ ] Resolver dùng primary/backup thực tế, xét override, nghỉ phép, timezone và giao ca.
- [ ] Có timeout no-ACK, tuyến cuối và functional escalation ngay cả khi đã ACK.
- [ ] Có giới hạn dedup, grouping, silence, không che alert nghiêm trọng mới.
- [ ] Có quy trình phân vai Incident Command, người xử lý và đầu mối truyền thông.

### Kiểm thử, quan sát, cải tiến

- [ ] Đã mô phỏng route đúng, sai owner, thiếu metadata, ngoài giờ, đổi ca, security và nhiều đội.
- [ ] Đã thử notification end-to-end có kiểm soát, quan sát người nhận và ACK.
- [ ] Có kênh dự phòng khi provider paging không hoạt động.
- [ ] Có audit log cho alert, route ID, policy version, owner, lịch, recipient, delivery và escalation.
- [ ] Theo dõi misroute, fallback, first correct owner, TTA, noise và khoảng hở lịch.
- [ ] Mỗi thay đổi owner/rule có review, test và rollback; dùng postmortem không đổ lỗi để sửa nguyên nhân hệ thống.

## Tổng kết

Định tuyến đáng tin cậy tạo ra một chuỗi quyết định kiểm chứng được: **alert chuẩn hóa → owner đúng trong catalog → policy phù hợp severity và giờ hỗ trợ → lịch primary/backup có hiệu lực → người tiếp nhận thật → escalation và Incident Command khi cần**.

Chất lượng routing được đo bằng việc **tín hiệu có ý nghĩa đến đúng người có trách nhiệm và đủ khả năng hành động**; trạng thái “notification sent” không đủ. Mỗi lần gửi sai người, một lần diễn tập và mỗi incident thực tế đều là cơ hội cập nhật catalog, rule, lịch trực, runbook và fallback để rút ngắn thời gian huy động, giảm nhiễu và hỗ trợ quá trình giảm thiểu, truyền thông, xác nhận khôi phục cùng postmortem có ích.

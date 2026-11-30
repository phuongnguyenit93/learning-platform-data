# Alert routing, escalation và giảm cảnh báo nhiễu

> **Chương:** Quan sát hệ thống  
> **Module:** CLOUD_PROVIDERS_ALIBABA – xây dựng, vận hành và tối ưu ứng dụng trên Alibaba Cloud với ECS, VPC, OSS, cơ sở dữ liệu, container, serverless và dịch vụ sự kiện.  
> **Trọng tâm:** Thiết kế luồng từ tín hiệu giám sát đến đúng người xử lý, cơ chế leo thang khi chưa có người tiếp nhận và cách loại thông báo trùng/lặp/không cần hành động mà vẫn giữ cảnh báo quan trọng.
>
> Các ngưỡng, người nhận, dịch vụ mẫu và thời hạn trong bài là **ví dụ để thực hành**; cần điều chỉnh bằng SLO, hồ sơ rủi ro, lịch trực, region và chức năng thực tế của tài khoản Alibaba Cloud.

Một hệ thống quan sát có thể thu thập hàng nghìn metric và log mỗi giây nhưng vẫn không phát hiện kịp sự cố nếu cảnh báo đến sai nhóm, lặp lại liên tục hoặc chỉ xuất hiện trong hộp thư không ai trực. Điều cần đạt không phải số lượng cảnh báo nhiều, mà là **tín hiệu đủ chính xác, tới đúng người trong thời gian cần thiết và dẫn tới hành động rõ ràng**.

Trong ứng dụng trên Alibaba Cloud, nguồn tín hiệu có thể đến từ ECS/ACK, Application Load Balancer (ALB), RDS, OSS, Simple Log Service (SLS), Application Real-Time Monitoring Service (ARMS) hoặc CloudMonitor. Chúng có cấu trúc event và cách cấu hình khác nhau. Kiến trúc thông báo nên thống nhất danh tính sự cố, quy tắc sở hữu và mức ưu tiên, sau đó mới chọn công cụ gửi SMS, điện thoại, email, chatbot hoặc webhook.

## 1. Mục tiêu học tập và tình huống

Sau bài này, người học có thể:

1. Giải thích khác nhau giữa **alert rule**, **alert event**, **grouped issue/incident**, **notification** và **response action**.
2. Thiết kế nhãn cảnh báo đủ để phân luồng theo môi trường, dịch vụ, team sở hữu và mức độ ảnh hưởng.
3. Xây dựng chính sách thông báo và on-call escalation theo mức ưu tiên, ca trực, thời gian chờ ACK và trạng thái khôi phục.
4. Sử dụng grouping, deduplication, silence, suppression/inhibition, hysteresis và composite/SLO alert để giảm nhiễu.
5. Ánh xạ thiết kế vào Cloud Monitor 2.0, SLS Alert Management, CloudMonitor 1.0 và ARMS mà không nhầm chính sách của từng sản phẩm.
6. Kiểm thử end-to-end từ cảnh báo giả lập đến bàn giao và đóng sự cố; đo hiệu quả bằng MTTD, MTTA, độ chính xác và số thông báo trên một incident.

**Tình huống mẫu:** Dịch vụ `orders-api` triển khai trên ACK sau ALB, dùng ApsaraDB RDS và OSS. Trong đợt cao điểm, connection pool của `orders-api` hết chỗ do RDS phản hồi chậm. Hệ thống có thể đồng thời phát ra 200 sự kiện: CPU Pod, timeout DB, HTTP 5xx, ALB backend unhealthy, tăng request latency và các lần Pod restart. Nếu gửi mỗi sự kiện bằng SMS cho tất cả nhóm, người trực bị quá tải và khó xác định sự cố gốc. Thiết kế tốt cần có một **incident chính được phân công**, các triệu chứng liên quan để điều tra, và một đường escalation khi người chịu trách nhiệm chưa xác nhận.

## 2. Phân biệt các lớp của hệ thống cảnh báo

| Khái niệm | Nhiệm vụ | Ví dụ |
| --- | --- | --- |
| Telemetry | Số liệu, log, trace và system events thô | `http_5xx_rate`, lỗi timeout DB, ECS instance restart |
| Alert rule | Quy tắc xác định điều kiện bất thường có ý nghĩa | Error-rate vượt ngưỡng trong một cửa sổ đủ dài |
| Alert event | Một lần chuyển trạng thái firing/recovery hoặc sự kiện được nguồn giám sát phát | `orders-api-high-error-rate` bắt đầu firing |
| Grouped issue/incident | Đơn vị vận hành tổng hợp các event liên quan và có vòng đời | `INC-20261129-042` – checkout degraded |
| Notification | Thông điệp đến người/nhóm/hệ thống đã định | Điện thoại on-call SRE, DingTalk team orders |
| Acknowledgement (ACK) | Người trực xác nhận đã nhận và đang xử lý | SRE claim issue lúc 13:08 |
| Escalation | Chuyển/đồng gửi lên cấp kế tiếp khi điều kiện thời gian/trạng thái xảy ra | Sau 5 phút chưa ACK, gọi secondary |
| Resolution/recovery | Tín hiệu kỹ thuật đã phục hồi và quá trình đóng incident | 5xx trở về dưới ngưỡng; smoke test thành công |

**ACK không đồng nghĩa phục hồi.** Một người có thể nhận xử lý trong vòng 2 phút nhưng cần 30 phút khắc phục. Hệ thống nên đo riêng thời gian tới lần xác nhận và thời gian tới khi phục hồi. Tùy công cụ, escalation có thể dựa vào *unacknowledged*, *unresolved* hoặc cả hai; phải kiểm tra hợp đồng cấu hình và kiểm thử trạng thái thực.

### 2.1. Kiến trúc luồng xử lý

~~~mermaid
flowchart TD
    A["CloudMonitor / ARMS / SLS / ECS / ACK / ALB / RDS"] --> B["Alert rules / Event sources"]
    B --> C["Chuẩn hóa: severity, service, env, owner"]
    C --> D["Silence có phạm vi, có thời hạn"]
    D --> E["Dedup + grouping + correlation"]
    E --> F["Routing policy"]
    F --> G["On-call primary / team chủ sở hữu"]
    G --> H{"Có ACK đúng hạn?"}
    H -- "Không" --> I["Escalate: backup → incident commander"]
    H -- "Có" --> J["Điều tra + runbook"]
    I --> J
    J --> K["Recovery signal + xác minh"]
    K --> L["Resolve, postmortem, tuning alert"]
~~~

Đây là **luồng logic**, không khẳng định mọi sản phẩm chạy từng bước theo một thứ tự cứng. Ví dụ Cloud Monitor 2.0 có **silence policy được đánh giá trước notification policy**; SLS Alert Management có alert policy để xử lý nhiễu và action policy để phân phối. Khi triển khai, đọc đúng version console và kiểm tra thứ tự thực tế bằng test event.

### 2.2. Alert có giá trị phải trả lời được bốn câu hỏi

Trước khi tạo một alert rule mới, xác định:

- **Ai chịu trách nhiệm?** Team nào có quyền kiểm tra và sửa hệ thống; có on-call/backup rõ ràng?
- **Ảnh hưởng là gì?** Người dùng, SLO hoặc tài nguyên quan trọng nào bị ảnh hưởng, mức độ bao nhiêu?
- **Làm gì khi nhận?** Mở dashboard nào, truy vấn log nào, hành động đầu tiên là gì, khi nào cần phối hợp?
- **Cấp thiết thế nào?** Nếu chờ tới giờ làm việc tiếp theo thì hậu quả có vượt mức chấp nhận không?

Một metric tăng nhưng không có hành động cụ thể thường thích hợp để xem trên dashboard hoặc tạo ticket thay vì đánh thức người trực giữa đêm.

## 3. Chuẩn hóa severity, priority và metadata để routing

### 3.1. Severity và priority là hai khái niệm riêng

**Severity** mô tả mức ảnh hưởng của sự cố; **priority** quyết định tốc độ và kênh phản ứng. Không nhất thiết mọi metric có severity `Critical` đều là một incident P0. Một cảnh báo CPU 95% ở môi trường thử nghiệm không cùng mức ưu tiên với giao dịch thanh toán production bị lỗi hoàn toàn.

| Priority nội bộ | Ví dụ về tác động | Kênh đầu tiên | Mục tiêu ACK minh họa | Cách theo dõi |
| --- | --- | --- | --- | --- |
| **P0 – Khẩn cấp** | Mất toàn bộ đường thanh toán, mất dữ liệu đang xảy ra, lộ dữ liệu nghiêm trọng | Cuộc gọi/đường khẩn cấp và phòng xử lý chung | 5 phút | Kích hoạt incident commander, liên tục cập nhật |
| **P1 – Cao** | SLO production bị vi phạm trên diện rộng, phần lớn khách hàng không thể đặt hàng | Gọi primary on-call + kênh nhóm | 10 phút | Có secondary/escalation theo lịch |
| **P2 – Trung bình** | Giảm hiệu năng cục bộ, một replica lỗi nhưng còn dư công suất | Nhóm trực, ticket; gọi nếu mức ảnh hưởng tăng | 30 phút trong giờ trực quy định | Điều tra theo runbook |
| **P3 – Thấp** | Dung lượng sẽ hết trong nhiều ngày, cảnh báo không tác động tức thời | Ticket hoặc digest trong giờ làm việc | Theo SLA xử lý công việc | Theo dõi xu hướng và lịch bảo trì |

Bảng là quy ước **đề xuất của nhóm**, không phải mapping mặc định của CloudMonitor. Sản phẩm Alibaba Cloud có các nhãn như `Critical`, `Error`, `Warning`, `Normal`; tổ chức cần viết quy tắc chuyển đổi thành P0–P3 và giữ nhất quán giữa Cloud Monitor, ARMS, SLS và hệ thống incident.

Không nên cho phép mọi rule tự chọn P0 không kiểm soát: nếu khẩn cấp nào cũng đánh thức cả tổ chức, cảnh báo P0 thực sự sẽ bị bỏ qua.

### 3.2. Bộ nhãn tối thiểu

Một hợp đồng sự kiện chuẩn nên có:

~~~json
{
  "event_id": "evt-orders-20261129-00042",
  "event_status": "firing",
  "alert_name": "OrdersHigh5xxRate",
  "severity": "critical",
  "priority": "P1",
  "service": "orders-api",
  "owner_team": "payments-platform",
  "environment": "production",
  "region": "ap-southeast-1",
  "resource_type": "ack",
  "cluster": "orders-prod",
  "namespace": "orders",
  "source": "arms-prometheus",
  "started_at": "2026-11-29T06:08:00Z",
  "summary": "5xx rate exceeded the agreed SLO threshold",
  "dashboard_url": "https://monitoring.example.invalid/orders",
  "runbook_url": "https://runbooks.example.invalid/orders-5xx",
  "correlation_key": "production/orders-api/availability"
}
~~~

Đây là **schema logic minh họa** để thiết kế, **không phải payload chính thức** có thể import trực tiếp vào API của Alibaba Cloud. Các tên miền `example.invalid` là địa chỉ mẫu không hoạt động.

Các trường nên tuân thủ:

1. `service`, `environment`, `region`, `owner_team` và `priority` đủ ổn định để phân luồng.
2. `event_id` dùng để kiểm toán từng event; `correlation_key` để liên kết những event có cùng triệu chứng hoặc root cause dự kiến.
3. Không dùng request ID, IP từng Pod hoặc customer ID làm khóa grouping chính của mọi cảnh báo; số nhóm sẽ bùng nổ.
4. Đồng bộ cách viết `prod`/`production`, region ID và team ID bằng danh mục dùng chung.
5. Với dịch vụ chưa xác định được owner, đưa tới **catch-all SRE** và tạo nhiệm vụ bổ sung ownership; không loại bỏ sự kiện thầm lặng.
6. Tránh nhúng API key, access token, dữ liệu người dùng, payload đơn hàng hay webhook secret vào message.

## 4. Alert routing: gửi đúng người, đúng kênh, đúng thời điểm

**Alert routing** là quy tắc từ thuộc tính sự cố đến người nhận, kênh truyền và lịch hiệu lực. Một thiết kế tốt ưu tiên **team sở hữu dịch vụ** và mức độ tác động, không mặc định gửi mọi event tới một nhóm chung.

### 4.1. Ma trận routing

| Điều kiện | Chủ sở hữu chính | Kênh và thời gian | Dự phòng |
| --- | --- | --- | --- |
| `production` + `orders-api` + P0/P1 | Orders on-call primary | Điện thoại/SMS theo hỗ trợ region, kênh trực 24/7 | Secondary + SRE incident commander |
| `production` + RDS instance lỗi + P1 | Database on-call | Gọi/nhắn theo giờ trực | SRE và service owner liên quan |
| `production` + ALB/ACK availability P1 | Platform SRE | Gọi on-call, kênh sự cố hạ tầng | Platform lead |
| `staging` + bất kỳ P2/P3 | Team triển khai | Chat/ticket giờ làm việc | Digest hằng ngày |
| Production capacity còn 7 ngày + P3 | Capacity owner | Ticket hoặc email | Không gọi đêm |
| Event thiếu `owner_team` | Central SRE | Catch-all + ticket gán ownership | Kiểm tra sau phát hành |

Một incident có thể cần hai team phối hợp nhưng nên có **một người điều phối chịu trách nhiệm cuối cùng**. Phân nhóm technical owner khác với người điều phối. Với lỗi RDS khiến orders API 5xx, database engineer xử lý DB; orders owner theo dõi trải nghiệm người dùng và giảm tải; SRE phối hợp khôi phục.

### 4.2. Mẫu policy độc lập công cụ

Cấu hình sau là **đặc tả ý định** để chuyển thành form/API tương ứng trong Cloud Monitor 2.0 hoặc SLS, không phải YAML schema do Alibaba Cloud cung cấp:

~~~yaml
policy_id: prod-alert-routing-v3
subscribe:
  environment: production

group_by:
  - service
  - environment
  - priority
  - alert_name

routes:
  - match: { priority: P0 }
    target: sre-incident-commander
    channels: [phone, sms, chat]
    effective: "24x7"
  - match: { owner_team: payments-platform, priority: P1 }
    target: orders-primary-oncall
    channels: [phone, chat]
    effective: "24x7"
  - match: { owner_team: database, priority: P1 }
    target: database-primary-oncall
    channels: [phone, chat]
    effective: "24x7"
  - match: { priority: P2 }
    target: service-owner-oncall
    channels: [chat, ticket]
    effective: "business-hours"
  - match: {}
    target: central-sre
    channels: [chat, ticket]
    effective: "24x7"

lifecycle:
  recovery_notification: true
  repeat_unresolved_every: 30m
  escalation_policy: prod-p0-p1-escalation
~~~

Cấu hình minh họa P0 gửi cả incident commander ngay; tại hệ thống thực tế, có thể tuyến P0 tới primary và đồng thời tới incident commander theo thiết kế đã diễn tập. Nếu engine **có thể match nhiều routing rule**, cần kiểm tra chống gửi trùng. Nếu engine **chỉ chọn một rule**, bảo đảm điều kiện bao phủ và catch-all cuối cùng. Không áp đặt semantics của pseudo-YAML lên mọi sản phẩm.

### 4.3. Quy trình cấu hình trên Cloud Monitor 2.0

Với giao diện Cloud Monitor 2.0 được tài liệu Alibaba Cloud mô tả năm 2026:

1. Mở đúng **workspace**, vào **Alert Center → Notification Management → Notification Objects**; tạo contacts/contact groups, on-call schedules và các đích thông báo cần thiết. Kiểm tra thông tin liên lạc thực, người dự phòng và múi giờ.
2. Vào **Notification Policies → Create Notification Policy**. Tên policy phản ánh mục đích, ví dụ `prod-orders-p0p1`, tránh tạo một policy mới cho mỗi metric.
3. Cấu hình **Event Subscription**: match `environment=production`, service/team và priority/severity theo nhãn nguồn hỗ trợ. Khi nguồn không có nhãn mong muốn, chuẩn hóa từ rule hoặc integration trước.
4. Cấu hình **Grouping and Deduplication**, chọn nhóm trường đủ để gom event liên quan mà không trộn hai sự cố độc lập; sau đó xây **Routing Rules** theo nhóm/trực/khung giờ và **Notification Templates**.
5. Cấu hình **Repeat, Escalation and Recovery**: bật recovery cho incident quan trọng, đặt nhắc lại có giới hạn; gắn escalation policy đã tạo sẵn.
6. Nếu cần automation, cấu hình **Action Integration** (webhook, Function Compute, HTTP callback hoặc ITSM), giới hạn quyền và kiểm thử tránh lặp vô hạn.
7. Gắn policy từ **cấu hình alert rule** và phát test event để xác nhận người nhận/kênh/trạng thái; giám sát đường đi khi sửa policy dùng chung.

**Hai đặc điểm dễ nhầm:**

- Cloud Monitor 2.0 **không tự động đồng bộ/migrate notification policies của ARMS**. Policy ARMS hiện có phải được đánh giá và cấu hình lại khi chuyển nguồn giám sát sang Cloud Monitor 2.0.
- Cloud Monitor 2.0 có nhiều route và các hướng dẫn về xử lý khi nhiều rule cùng match cần được kiểm chứng theo giao diện/phiên bản đang dùng. Thiết kế điều kiện tường minh, có catch-all, sau đó thử một sự kiện giả khớp nhiều điều kiện; kiểm tra thông báo thực để tránh gửi trùng hoặc bỏ sót.

### 4.4. CloudMonitor 1.0, SLS và ARMS nằm ở đâu?

- **CloudMonitor 1.0:** Có **Alert Contacts/Groups**, rule trực tiếp và **Event Subscription** để lọc sự kiện/metric, merge/denoise, escalation và gửi qua contact group hoặc tích hợp. Menu cũ thường nằm ở `Event Center → Event Subscription`; hành vi có thể khác Cloud Monitor 2.0.
- **SLS Alerting:** Alert monitoring rule sinh event; **Alert Policy** áp dụng fingerprint/dedup, grouping, silence; **Action Policy** định tuyến tới user, user group hoặc on-duty group qua notification channels, có thể triển khai escalation. SLS còn có notification template và calendar.
- **ARMS:** Theo dõi hiệu năng ứng dụng/tracing/Prometheus alert; có hệ notification policy riêng ở những luồng cũ. Khi gom về Cloud Monitor 2.0, kiểm tra mapping nguồn và tái tạo chính sách theo hệ quản lý đích.
- **EventBridge/Function Compute:** Có thể được dùng trong nhánh tự động hóa sự cố hoặc kết nối hệ khác; đây là kênh xử lý sự kiện, không mặc định thay cho công cụ quản lý ACK/escalation và vòng đời incident.

Hãy ghi rõ mỗi alert rule đang dùng **hệ notification nào**. Nếu cùng một tín hiệu được cấu hình gửi trực tiếp từ SLS, CloudMonitor 1.0 và tiếp tục được subscribe ở Cloud Monitor 2.0, đội trực có thể nhận **ba thông báo cho cùng một lỗi**. Sử dụng một tuyến chính được xác định và kiểm tra nơi nào thực sự xử lý dedup/correlation.

## 5. Escalation: bảo đảm sự cố được tiếp nhận

Escalation là **quy trình chịu trách nhiệm**, không chỉ là gửi một thông điệp đắt tiền hơn. Mỗi cấp phải biết ai sẽ phản hồi, trong bao lâu và khi nào quyền điều phối được chuyển.

### 5.1. Thiết kế lịch trực

Một hệ on-call có thể có:

- **Primary:** Người trực đầu tiên theo schedule, chịu trách nhiệm ACK và triage.
- **Secondary:** Người dự phòng cho ca, đổi người trực khi primary vắng hoặc cần hỗ trợ.
- **Team lead / Incident commander:** Điều phối sự cố P0/P1, ưu tiên khôi phục, ra quyết định liên team và cập nhật tình trạng.
- **Service owner:** Nhóm sở hữu mã ứng dụng và runbook, có thể được gọi thêm khi incident liên quan chuyên môn.
- **Communications owner:** Cập nhật người dùng/các bộ phận liên quan theo tần suất thống nhất.

Lịch trực cần quy định múi giờ rõ ràng (ví dụ `Asia/Ho_Chi_Minh`), bàn giao lúc nào, người thay ca, ngày nghỉ, tài liệu liên hệ dự phòng và giới hạn phạm vi làm việc. Không đưa số điện thoại cá nhân trực tiếp vào source code hoặc notification template công khai; quản lý chúng bằng contact/on-call objects.

### 5.2. Ví dụ timeline P1

Giả sử alert `orders-api` P1 firing lúc **13:00**:

| Thời điểm | Điều kiện | Hành động |
| --- | --- | --- |
| 13:00 | Sự cố được tạo, đang firing | Gửi primary on-call qua kênh chính, đính kèm dashboard/runbook |
| 13:05 | Chưa ACK | Escalate tới secondary, nhắc primary theo chính sách |
| 13:10 | Vẫn chưa ACK | Escalate tới team lead hoặc SRE commander |
| 13:15 | Vẫn chưa có người xử lý | Kênh khẩn cấp và quy trình phối hợp trực tiếp |
| Khi đã ACK | Có người chịu trách nhiệm | Ghi assignee/incident ID, tiếp tục xử lý và cập nhật theo chu kỳ |
| Khi tín hiệu recovery | Dữ liệu đã phục hồi | Xác minh smoke test/SLO, gửi recovery và đóng incident theo quy trình |

**Các mốc thời gian là giả định nội bộ, không phải mặc định Alibaba Cloud.** Nếu vấn đề nghiêm trọng hơn dự kiến, người trực nâng priority ngay mà không đợi timer. Khi đã ACK nhưng chưa khôi phục, đội vẫn cần cập nhật tiến độ/escalation theo *impact* và thời gian xử lý, không chỉ dựa vào logic "unacknowledged" của công cụ.

### 5.3. Dùng escalation policy của Cloud Monitor 2.0

Theo cấu hình Cloud Monitor 2.0, có thể vào **Alert Center → Notification Management → Escalation Policies** để tạo các stage. Mỗi stage chọn điều kiện chưa được ACK/chưa giải quyết trong một khoảng thời gian, notification object, lịch hiệu lực và chế độ lặp phù hợp. Sau đó tham chiếu escalation policy trong notification policy.

Khuyến nghị:

1. Thử một event và **không ACK** để bảo đảm stage 2/3 được kích hoạt.
2. Thử lại và **ACK trước hạn** để xác nhận stage dựa trên ACK hoạt động như thiết kế.
3. Cho event **recovery** để kiểm tra lặp/điều phối dừng đúng lúc và thông báo phục hồi tới đúng nhóm.
4. Tách policy P0/P1 với P2/P3; đừng áp repeat vài phút cho các sự kiện có thể xử lý trong giờ làm việc.
5. Cần tối thiểu hai kênh độc lập hoặc một kế hoạch ngoại tuyến cho sự cố P0; không phụ thuộc duy nhất vào chatbot của một nền tảng.

**Phân biệt repeat và escalation:** Repeat gửi lại tới người nhận hiện tại theo chu kỳ; escalation bổ sung/chuyển trách nhiệm cho người tiếp theo. Hai cơ chế có thể cùng tồn tại, nhưng phải giới hạn số lần và khối lượng thông báo để không gây alert storm mới.

### 5.4. Mẫu nội dung thông báo

Một notification hữu ích nên đủ thông tin để phản ứng mà không phải mở 5 trang chỉ để biết vấn đề:

~~~text
[P1][PROD] orders-api: Tỷ lệ HTTP 5xx tăng
Bắt đầu: 2026-11-29 13:00 +07
Ảnh hưởng: checkout error rate 4.2% / 10 phút
Owner: payments-platform (primary on-call)
Nguồn: Cloud Monitor / ARMS
Incident: INC-20261129-042
Dashboard: <link nội bộ có phân quyền>
Runbook: <link nội bộ có phân quyền>
Hành động đầu: kiểm tra ALB 5xx, application error logs và RDS latency
ACK: mở incident và nhận xử lý theo quy trình
~~~

Template rút gọn cho SMS/điện thoại nên chứa **priority + service + loại ảnh hưởng + incident ID + đường dẫn ngắn đã kiểm soát**, không cố nhồi raw logs hoặc dữ liệu người dùng vào SMS.

## 6. Giảm cảnh báo nhiễu theo nhiều lớp

**Alert noise** gồm thông báo trùng, cảnh báo không hành động được, alert bật/tắt liên tục (*flapping*), báo động ở môi trường không cần trực, và hàng loạt triệu chứng của một sự cố gốc. Mỗi loại cần một giải pháp khác nhau.

| Vấn đề | Kỹ thuật | Ví dụ | Rủi ro nếu dùng sai |
| --- | --- | --- | --- |
| Nhiều bản sao của cùng event | **Deduplication** theo fingerprint | Cùng một rule + service + region firing mỗi phút | Fingerprint thiếu dimension quan trọng khiến che incident độc lập |
| Nhiều event liên quan | **Grouping/merging** | 20 Pod timeout được gom thành một nhóm orders-api | Group quá rộng có thể trộn P0 với P3 |
| Cảnh báo có nguyên nhân chung đã rõ | **Correlation/inhibition** | RDS outage gây nhiều app timeout | Che hỏng app thật nếu suy đoán root cause sai |
| Bảo trì có kế hoạch | **Silence** theo scope và TTL | Một cluster staging bảo trì 01:00–02:00 | Silence toàn production làm mất cảnh báo khẩn cấp |
| Alert dao động gần ngưỡng | **Hysteresis/debounce** | CPU tăng 1 phút rồi giảm; cần cửa sổ đủ dài | Cửa sổ dài làm phát hiện chậm |
| Metric tức thời không có ảnh hưởng | **Severity tuning / digest** | Dung lượng OSS tăng theo mùa | Chuyển mọi alert xuống P3 che sự cố thật |
| Cảnh báo bị lặp từ nhiều sản phẩm | **Single notification path** | SLS rule và Cloud Monitor đều gửi cùng alert | Route duy nhất bị lỗi sẽ tạo điểm thất bại nếu không giám sát delivery |
| Metric lệch do không có dữ liệu | **No-data policy** | Agent/collector ngừng gửi metric | Coi "không có số liệu" là khỏe khiến bỏ sót outage |

### 6.1. Deduplication và fingerprint

Fingerprint là khóa đại diện cho một alert cụ thể, thường tổng hợp từ rule và labels. Ví dụ thiết kế nội bộ:

~~~text
fingerprint = hash(
    environment + service + region + alert_name + severity
)
~~~

Đây là mô tả logic; SLS tính fingerprint theo thuộc tính riêng như Alibaba Cloud account, Project, rule ID và labels. Cloud Monitor 2.0 có grouping theo các trường như `_cms_rule_id`, `resource.entity.entity_id`, `service_name` và `cluster_name`. Muốn hai nguồn thống nhất, cần chủ động chuẩn hóa và test, không giả định hash mẫu trùng với fingerprint hệ thống.

Chọn khóa:

- Giữ **environment**, **service**, **alert identity** để tránh gom chung staging với production.
- Chỉ thêm **instance/pod ID** khi cần phân biệt sự cố từng máy; nếu một Deployment có 200 Pod hỏng cùng nguyên nhân, khóa theo Pod sẽ tạo 200 thông báo.
- Giữ **severity/priority** tách biệt khi gom có thể làm P0 bị ẩn trong nhóm P3.
- Không đưa timestamp, request ID hoặc thay đổi liên tục vào fingerprint.

Một alert được dedup không có nghĩa dữ liệu các lần firing biến mất: sự kiện thô, count và timeline cần còn sẵn để điều tra.

### 6.2. Grouping với thời gian chờ

SLS Alert Management phân biệt các khoảng:

- **Group wait / initial wait:** Chờ một thời gian ngắn trước notification đầu để thu thập các event đồng thời.
- **Change/group interval:** Khoảng tối thiểu trước thông báo tiếp theo khi thành phần/trạng thái nhóm thay đổi.
- **Repeat interval:** Khoảng nhắc lại khi nhóm vẫn chưa phục hồi.

Ví dụ `group_wait = 15s`, `group_interval = 5m`, `repeat_interval = 2h` cho nhóm alert P2; điều chỉnh **ngắn hơn cho P0** để không đẩy lùi thời gian phản ứng. Với một P0 cần phản ứng ngay, group wait có thể đặt 0 hoặc vài giây nếu sản phẩm cho phép, theo SLO của tổ chức.

Tài liệu SLS nêu grouping còn phụ thuộc action policy và các thông số thời gian; hai alert nhìn giống nhau nhưng dùng action policy khác có thể không nằm trong cùng nhóm. Vì vậy cần nhìn **thông báo thực tế** khi tuning, không chỉ danh sách alert firing.

### 6.3. Silence có thời hạn và trách nhiệm

Silence phù hợp cho bảo trì dự kiến, load test hay những phần tài nguyên đã cô lập. Một silence record nên bao gồm:

~~~yaml
# Đặc tả nội bộ, không phải định dạng import của Cloud Monitor.
match:
  environment: staging
  service: orders-api
  cluster: orders-staging
start: "2026-11-30T01:00:00+07:00"
end: "2026-11-30T02:00:00+07:00"
reason: "Thử nâng cấp runtime và drain traffic"
owner: "platform-oncall"
change_id: "CHG-20261130-15"
exceptions:
  - security-severity-critical
  - production-availability
~~~

**Các phần `exceptions` là mục tiêu chính sách nội bộ**, không mặc định là trường có sẵn trong giao diện silence của Alibaba Cloud. Để giữ ngoại lệ, phải thiết kế scope điều kiện sao cho critical security/production không match silence hoặc tạo luồng giám sát độc lập phù hợp. Với Cloud Monitor 2.0, **silence được áp dụng trước notification policy**: event match silence sẽ không đi tới bước gửi thông báo. Đây là lý do phải thu hẹp điều kiện và kiểm tra hết hạn.

Trước khi bật silence: xác định chủ sở hữu, lý do, giờ bắt đầu/kết thúc, tài nguyên áp dụng, kênh theo dõi ngoài luồng nếu cần và cơ chế tự hết hạn. Tránh silence dạng wildcard `environment=*` cho một hoạt động nhỏ. Sau bảo trì, kiểm tra đã khôi phục thông báo bình thường.

### 6.4. Inhibition và sự cố gốc

**Inhibition** là giảm các alert triệu chứng khi một alert gốc đã chắc chắn đang firing, ví dụ SRE đã có alert "RDS cluster unavailable" và hàng trăm cảnh báo "DB connection timeout" từ các ứng dụng phụ thuộc. Không phải mọi sản phẩm đều có cấu hình inhibition giống Alertmanager; nếu không có chức năng trực tiếp, dùng route/merge hoặc hệ tương quan riêng, giữ event gốc để tra cứu.

Điều kiện inhibition tốt:

1. Có bằng chứng phụ thuộc có quan hệ xác định (service-to-database mapping).
2. Chỉ suppress loại triệu chứng được liệt kê và trong phạm vi region/env phù hợp.
3. Không suppress mất dữ liệu, vi phạm bảo mật hoặc endpoint giao dịch quan trọng mà chưa được xác minh.
4. Khi alert gốc phục hồi nhưng triệu chứng còn firing, hệ thống phải cho triệu chứng xuất hiện trở lại.
5. Định kỳ kiểm thử giả định quan hệ phụ thuộc; sơ đồ kiến trúc có thể thay đổi.

### 6.5. Hysteresis, debounce và threshold theo SLO

CPU trên một Pod vượt 85% trong 15 giây chưa chắc là incident; request error budget bị đốt nhanh trên toàn dịch vụ có thể quan trọng hơn.

Một số kỹ thuật:

- **Cửa sổ thời gian:** Yêu cầu điều kiện vi phạm liên tục trong 5 phút trước khi firing (tùy hệ thống).
- **Hysteresis:** Firing khi CPU vượt 90% trong 5 phút, recovery khi giảm dưới 75% trong 10 phút, giúp tránh flapping quanh 90%.
- **Ngưỡng động/baseline:** Với tải có mùa vụ, so sánh với baseline có độ tin cậy, nhưng vẫn giữ hard guardrail cho tài nguyên nguy hiểm.
- **Composite alert:** Chỉ page khi vừa có 5xx tăng vừa có lưu lượng/ảnh hưởng người dùng đáng kể; cảnh báo CPU thuần chuyển thành evidence.
- **Multi-window burn rate:** Phát hiện tiêu hao error budget nhanh bằng hai cửa sổ ngắn/dài, tránh phụ thuộc một spike nhất thời.

Hysteresis và composite là **ý tưởng thiết kế rule**; khả năng cấu hình cụ thể phụ thuộc sản phẩm (Cloud Monitor 2.0, ARMS Prometheus, SLS SQL alert). Không giả định mọi giao diện hỗ trợ toán tử như nhau.

## 7. Alert theo SLI/SLO để giữ tập trung vào người dùng

Ví dụ dịch vụ đặt hàng đặt SLO availability **99,9% request hợp lệ thành công trong 30 ngày**, nghĩa là error budget là **0,1% số request hợp lệ** trong cửa sổ đó. Với traffic không đều, không được biến quy tắc dựa trên **request** thành "43 phút downtime" một cách cứng nhắc.

Đặt:

\[
r_\mathrm{error} =
\frac{\text{số request hợp lệ thất bại}}{\text{tổng số request hợp lệ}}
\]

\[
\text{burn rate} =
\frac{r_\mathrm{error}}{1-\mathrm{SLO}}
\]

Nếu SLO = 99,9% và error rate quan sát được = 2%, thì burn rate = 20. Trong một khoảng thời gian ngắn, dịch vụ đang tiêu hao error budget với tốc độ gấp 20 lần mức trung bình cho phép.

Một rule minh họa dùng PromQL khi metric/cấu hình ARMS Prometheus phù hợp:

~~~promql
(
  sum(rate(http_requests_total{service="orders-api",env="production",status=~"5.."}[5m]))
  /
  clamp_min(sum(rate(http_requests_total{service="orders-api",env="production"}[5m])), 1e-9)
) > 0.0144
and
(
  sum(rate(http_requests_total{service="orders-api",env="production",status=~"5.."}[1h]))
  /
  clamp_min(sum(rate(http_requests_total{service="orders-api",env="production"}[1h])), 1e-9)
) > 0.0144
~~~

Đây là **ví dụ biểu thức**, không có nghĩa metric `http_requests_total` đã tồn tại hoặc PromQL này được hỗ trợ nguyên trạng trong mọi giao diện. Nhãn `service`/`env`/`status` phải đúng schema thực tế; loại trừ request do client sai định dạng, đường health check và nhóm request không nằm trong SLO. Với SLO 99,9%, ngưỡng `0.0144` tương đương burn rate **14,4**. Việc dùng đồng thời cửa sổ 5 phút và 1 giờ giúp giảm nhiễu của spike ngắn nhưng có thể làm tăng độ trễ phát hiện; phải kiểm tra với log lịch sử.

Kết hợp thêm **minimum request volume** hoặc đánh giá theo số lượng mẫu để tránh một request thất bại trên tổng vài request làm page P0. Không dùng threshold cố định 5xx cho mọi loại traffic; với hệ thống ít request, synthetic monitoring và số lỗi tuyệt đối có thể phù hợp hơn.

### 7.1. Alert "no data" phải là quyết định rõ ràng

Không có metric có thể mang ba nghĩa: hệ thống không nhận request, agent chết hoặc đường truyền telemetry hỏng. Khi nguồn dữ liệu bị mất:

- Đối chiếu với ALB request count và synthetic check từ ngoài VPC.
- Có rule riêng kiểm tra heartbeat/collector/exporter hoặc thời điểm nhận mẫu cuối.
- Không tự coi "không có dữ liệu" là phục hồi; đồng thời không page tất cả service chỉ vì một collector chung bị hỏng.
- Với hệ thống low traffic, quy định khoảng vắng mặt được chấp nhận và dùng nguồn độc lập khi cần.

## 8. Thiết lập mẫu trên Alibaba Cloud

### 8.1. Sơ đồ tích hợp cho hệ thống orders

~~~mermaid
flowchart LR
    subgraph App["Vùng ứng dụng"]
        O["ACK orders-api"]
        D["ApsaraDB RDS"]
        L["ALB"]
        S["OSS"]
    end
    O --> M["ARMS / Managed Prometheus"]
    D --> C["CloudMonitor metrics/events"]
    L --> C
    S --> C
    O --> G["Simple Log Service logs"]
    M --> A["Alert Center / chính sách được chọn"]
    C --> A
    G --> B["SLS alert rules"]
    B --> A
    A --> N["Contacts / on-call / escalation"]
    N --> P["Responders / incident management"]
~~~

Sơ đồ này thể hiện kiến trúc có thể triển khai, **không ngụ ý** việc gom event từ ARMS/SLS/CloudMonitor vào một nền tảng làm dedup tự động hoàn toàn. Cần cấu hình nguồn, notification policy và kiểm tra xem đã có kênh gửi trực tiếp nào khác.

### 8.2. Dựng Cloud Monitor 2.0 notification policy

Các bước thao tác minh họa cho `orders-api`:

1. **Gán ownership:** Chuẩn hóa service name, environment, region/namespace, alert level ở nguồn; gán team `payments-platform`.
2. **Tạo notification objects:** Tạo contact, contact group và on-call schedule. Cấu hình kênh hỗ trợ region/tài khoản và giờ hiệu lực; test số điện thoại/chatbot.
3. **Tạo escalation policy:** Primary, secondary, commander với thời hạn ACK và lịch hiệu lực cho P0/P1.
4. **Tạo notification policy:** Ở `Alert Center → Notification Management → Notification Policies`, lọc sự kiện `orders-api` và production; grouping theo `service_name + alert_name + severity` hoặc trường hiện có tương đương; cấu hình route theo owner/priority; thêm catch-all.
5. **Bật recovery:** Khi nguồn có trạng thái recovery, ưu tiên dùng recovery event thật. Tính năng timed auto-recovery chỉ hợp lý khi nguồn không phát sự kiện recovery, ví dụ webhook được thiết kế như one-shot.
6. **Gắn policy:** Từ alert rule, chọn notification policy và dùng test event hoặc fault injection ở môi trường thử nghiệm để nghiệm thu.
7. **Đánh giá sau 1–2 tuần:** Đo alerts/incident, tỷ lệ ACK và false-positive, chỉnh grouping/threshold/khung giờ theo dữ liệu thật.

**Lưu ý thay đổi:** Notification policy có thể được nhiều rule tham chiếu. Khi thay shared policy, thay đổi có thể tác động đồng thời tới mọi rule liên quan. Nên lưu lịch sử cấu hình, ghi change ID và thực hiện thử nghiệm trước khi phát hành thay đổi quy mô lớn.

### 8.3. Dùng SLS Alert Management

Trong SLS, đường đi cơ bản là:

1. Tạo hoặc xác nhận alert monitoring rule trên log query/metric.
2. Chọn **Alert Policy** để định nghĩa route and merge, grouping baseline, dedup/silence và các khoảng `group wait`, `group interval`, `repeat interval` phù hợp.
3. Tạo **Action Policy** trong `Project → Alerts → Alert Center → Notification Management → Action Policy` để định tuyến thông báo theo điều kiện tới user/user group/on-duty group qua các channel được phép.
4. Cấu hình notification template và calendar/on-duty; kiểm tra quota và giới hạn channel theo region.
5. Phát alert có cùng fingerprint nhiều lần và alert khác fingerprint nhưng cùng service để quan sát khác biệt giữa **dedup** và **grouping**.
6. Kiểm tra trang xử lý lỗi thông báo/log chuyển phát nếu event đã firing nhưng không có người nhận.

Ví dụ logic: trong 5 phút, `orders-api` có 80 log `db_timeout` từ ba Pod. SLS alert monitoring rule phát sự kiện khi error count vượt ngưỡng. Alert Policy gom theo `environment + service + rule`; Action Policy gửi tới owners của orders, không phát 80 SMS. Nếu event trên RDS cũng đang firing, hệ điều phối có thể liên kết cả hai vào một incident, nhưng cần thiết kế correlation riêng.

### 8.4. Nhận cảnh báo từ CloudMonitor 1.0

Ở môi trường còn dùng CloudMonitor 1.0, có thể cấu hình `Event Center → Event Subscription` để nhận **system events** và **threshold-triggered metric events**, sau đó bật merge/noise reduction và notification/escalation. Các thay đổi cấu hình tài nguyên kiểu API operation không thuộc phạm vi event subscription này; nếu cần phát hiện đổi Security Group hay IAM/RAM policy, dùng audit/event nguồn phù hợp như **ActionTrail** rồi xây rule tương ứng.

Nếu đang chuyển sang Cloud Monitor 2.0, lập danh sách rule, contact groups, event subscriptions và policy cũ; kiểm tra chuyển tiếp, tránh route hai lần và không coi tên policy giống nhau là đồng bộ tự động.

## 9. Runbook xử lý alert storm và escalation thất bại

### 9.1. Runbook "nhiều cảnh báo cùng lúc"

**Bối cảnh:** 13:00, hàng loạt cảnh báo RDS latency, orders 5xx, ALB backend lỗi và Pod restart cùng xuất hiện.

1. **Xác nhận ảnh hưởng:** Dùng synthetic checkout, ALB 5xx, tỷ lệ đơn hàng lỗi và biểu đồ RDS để xác định có lỗi người dùng thật không. Ghi mốc bắt đầu và các region/service ảnh hưởng.
2. **Tạo một incident điều phối:** Chọn priority theo impact; gán incident commander và technical owner. Liên kết các alert có quan hệ, giữ toàn bộ raw events và timeline.
3. **Kiểm tra nguyên nhân chung:** So sánh DB latency, pool exhaustion, retry storm, network và thay đổi triển khai vừa xảy ra. Không tự động kết luận RDS là root cause khi chưa có bằng chứng.
4. **Điều chỉnh noise một cách có kiểm soát:** Group các alert Pod thuộc cùng symptom; dùng inhibition/silence có scope, TTL và người chịu trách nhiệm nếu đủ căn cứ. Giữ cảnh báo mất dữ liệu/bảo mật hoặc synthetic checkout độc lập.
5. **Khôi phục:** Thực hiện runbook chính (giảm tải, tắt retry amplification, scale hợp lý, rollback release hoặc phối hợp xử lý RDS). Ghi ai thực hiện mỗi hành động.
6. **Xác nhận recovery:** Xem ALB/checkout success, RDS latency, request queue và error budget; không đóng vì CPU giảm riêng lẻ.
7. **Hậu kiểm:** Bao nhiêu thông báo đã gửi? Bao nhiêu trùng? Có event quan trọng bị suppress không? Điều chỉnh rule, grouping và owner mapping theo nguyên nhân đã xác minh.

### 9.2. Runbook "alert firing nhưng không ai nhận"

- Xác nhận event **đã firing ở nguồn** hay rule chưa chạy vì query/metric rỗng.
- Kiểm tra nguồn có gắn đúng notification policy, điều kiện Event Subscription và labels có match không.
- Kiểm tra silence đang hiệu lực; với Cloud Monitor 2.0, silence có thể chặn toàn bộ thông báo trước khi policy được áp dụng.
- Kiểm tra grouping/repeat interval: có thể event đã được gom và đang chờ notification hoặc là duplicate không gửi lại.
- Xem on-call schedule, timezone, contact method, người thay ca và quyền sử dụng kênh; kiểm tra số điện thoại quốc gia có được kênh tương ứng hỗ trợ không.
- Kiểm tra webhook/IM bot, quota, trạng thái delivery, cấu hình secret và response HTTP của bên nhận.
- Nếu kênh chính lỗi, thực hiện **out-of-band escalation** đã chuẩn bị để bảo đảm người có trách nhiệm biết sự cố.
- Sau phục hồi hệ thông báo, tạo một **canary alert** ít rủi ro và ghi lại thời gian từ firing tới delivered/ACK.

### 9.3. Runbook "alert flapping"

Ghi timeline firing↔recovery, số lần lặp và giá trị metric thật. Kiểm tra sampling interval, window, threshold, tải có mùa vụ, việc scale Pod và giao tiếp chập chờn. Thêm hysteresis hoặc điều kiện `for` khi hợp lý, điều chỉnh thời gian recovery tách biệt với firing, hoặc nâng nhóm thành signal cấp dịch vụ thay vì từng Pod. Kiểm chứng bằng phát lại metric lịch sử nếu công cụ hỗ trợ; không tăng ngưỡng một cách tùy tiện làm bỏ sót outage thật.

## 10. Đo chất lượng hệ thống alerting

Không đánh giá giải pháp chỉ bằng số rule hoặc số kênh đã cấu hình. Duy trì một bảng điều khiển **hiệu quả thông báo và phản ứng**:

| Chỉ số | Cách hiểu | Điều cần kiểm tra |
| --- | --- | --- |
| **MTTD** – Mean Time To Detect | Trung bình từ lúc incident bắt đầu đến khi hệ thống nhận diện | Cần mốc incident onset đáng tin cậy; không nhầm với thời điểm nhận notification |
| **MTTA** – Mean Time To Acknowledge | Trung bình từ khi incident được báo đến ACK đầu tiên | Phân bố p90/p95 quan trọng hơn chỉ lấy trung bình |
| **MTTR** – Mean Time To Recover/Resolve | Trung bình từ incident bắt đầu đến phục hồi | Ghi rõ định nghĩa Recover hay Resolve để so sánh nhất quán |
| **Alert-to-incident ratio** | Số alert events hoặc notifications cho mỗi incident thực | Càng thấp không phải luôn tốt: giảm quá mức có thể che vấn đề |
| **Actionability rate** | Tỷ lệ alert dẫn tới hành động hợp lý | Mẫu phải được phân loại bởi responder, loại bỏ hành động giả |
| **False positive / non-actionable rate** | Tỷ lệ page không cần xử lý | Phân nhóm theo rule, time window, environment |
| **Notification delivery success** | Số notification delivered / attempted | Theo dõi lỗi webhook, quota, channel và provider |
| **Escalation effectiveness** | % P0/P1 ACK đúng hạn, % cần cấp 2/cấp 3 | Kiểm tra lịch trực và chất lượng on-call |
| **Missed-incident rate** | Số incident thực không có alert hữu ích | Cần đối chiếu với postmortem/ticket/hỗ trợ khách hàng |

Ví dụ một tuần có **500 notification** cho **20 incident**, trong đó 12 incident đúng loại P1/P2, 120 notification là sự kiện trùng quá mức và 35 event không có chủ sở hữu. Sau tuning, mục tiêu có thể là giảm notification/incident và tăng % ACK đúng hạn, đồng thời **không tăng missed-incident rate**.

Thực hiện đánh giá định kỳ: xem top noisy alerts, top alerts không hành động, nhóm thiếu owner, số silence chưa hết hạn, delivery failures, incident nào chỉ phát hiện nhờ người dùng. Sau mỗi postmortem, đặt câu hỏi: "Alert nào lẽ ra phải xuất hiện sớm hơn? Alert nào chỉ gây nhiễu? Ai thực tế nhận được?"

## 11. Kiểm thử end-to-end chính sách

Các test sau nên chạy ở staging hoặc bằng event giả, tránh làm gián đoạn production:

| Test case | Input | Kết quả mong đợi |
| --- | --- | --- |
| Routing đúng owner | P1, production, service=orders-api | Primary orders on-call nhận đúng kênh |
| Catch-all | P2 production nhưng không có owner | Central SRE nhận và tạo nhiệm vụ gán owner |
| Không page staging | P3, staging, giờ đêm | Không gọi primary production; vào ticket/digest |
| Dedup | 20 sự kiện cùng fingerprint trong 1 phút | Một nhóm incident, thông báo không lặp 20 lần |
| Grouping | 5 Pod cùng lỗi với cùng service | Một grouped issue có 5 thành phần/evidence |
| Nhiều rule match | Event P0 thuộc orders, match cả global và service | Không bỏ sót và không nhân đôi ngoài chủ đích |
| Silence scoped | Staging orders có maintenance 01:00–02:00 | Chỉ những event được phép im lặng; production vẫn báo |
| Escalate khi chưa ACK | P1 không được tiếp nhận sau 5 phút | Secondary nhận theo lịch trực |
| Dừng escalation sau ACK | Primary ACK trước hạn | Không phát escalation dựa trên chưa ACK; vẫn có tracking |
| Recovery | Rule gửi resolved event | Incident có trạng thái phục hồi và recovery notification phù hợp |
| Channel failure | Webhook/IM bot từ chối gửi | Có delivery failure telemetry và đường dự phòng |
| No data | Collector ngừng nhưng ứng dụng vẫn có traffic | Telemetry gap được nhận biết, không coi mặc định là healthy |

Ghi lại **thời gian dự kiến/thực tế**, người nhận, mã incident, số notification, kết quả ACK/resolve và các bất thường. Chỉ coi routing/escalation hoàn thành sau khi test event đi trọn đường từ nguồn đến responder.

## 12. An toàn, quyền truy cập và chi phí

1. **Phân quyền:** Người tạo rule, người quản lý notification policy, người cập nhật contact/on-call và người kích hoạt Function Compute cần các quyền RAM phù hợp. Tránh dùng tài khoản root cho vận hành thường ngày.
2. **Webhook secrets:** Coi URL webhook, token chatbot, ký HMAC hoặc credential kênh là bí mật; lưu qua secret manager/cơ chế quản lý bí mật, xoay vòng và giám sát lần gửi thất bại.
3. **Thông tin nhạy cảm:** Notification không chứa dữ liệu đặt hàng, PII, SQL connection string, AccessKey, token hay full stack trace. Cung cấp liên kết đến dashboard/log có kiểm soát truy cập.
4. **Tự động khắc phục:** Action integration nên có idempotency key, rate limit, timeout, audit log và điều kiện an toàn. Không cho một alert flapping kích hoạt scale/restart vô hạn.
5. **Giới hạn kênh:** Quota SMS/điện thoại, vùng hỗ trợ, chi phí thông báo và cấu hình quốc gia có thể khác theo sản phẩm; thử trên đối tượng người nhận thực trước khi dựa vào nó cho P0.
6. **Khả dụng của alerting:** Hệ giám sát cũng có thể lỗi. Kiểm tra heartbeat của rule/notification delivery và giữ kênh dự phòng độc lập cho các hệ thống thiết yếu.
7. **Retention và chi phí:** Giữ incident history, log sự kiện và audit trail đủ lâu cho RCA/đánh giá nhưng tránh log vô hạn. Cân nhắc chi phí SLS ingestion/storage, CloudMonitor/ARMS, SMS/voice và downstream integration.
8. **Thay đổi có kiểm soát:** Dùng review cho policy lớn, mô tả owner và thay đổi dự kiến, version cấu hình nếu có IaC/API hỗ trợ, diễn tập trước khi đổi production.

## 13. Bài thực hành tổng hợp: xây hệ thống alerting cho đơn hàng

**Đề bài:** Có ứng dụng `orders-api` trên ACK, RDS cho giao dịch, ALB nhận request, log ứng dụng vào SLS và metrics trên ARMS/CloudMonitor. Hãy thiết kế một cơ chế alert routing + escalation + noise reduction sử dụng tài nguyên Alibaba Cloud tương ứng.

### Các bước

1. **Lập bản đồ sở hữu:** Xác định owner của orders, database, platform; tạo contact/backup và on-call schedule cho môi trường production.
2. **Chọn SLI/SLO:** Thiết kế rule availability dựa vào 5xx/checkout success, latency p95 và một synthetic checkout; giữ CPU/memory ở mức evidence/capacity khi chưa có impact trực tiếp.
3. **Tạo 3–5 alert rules:** Ví dụ `OrdersHigh5xxRate`, `CheckoutSyntheticFailure`, `RDSConnectionsExhausted`, `ALBHealthyBackendLow`, `TelemetryMissing`. Gắn đủ nhãn và link runbook.
4. **Cấu hình notification policy:** Routing theo `environment + owner_team + priority`, grouping, khoảng nhắc lại và catch-all cho rule thiếu owner; tách kênh khẩn cấp và ticket.
5. **Cấu hình escalation:** Dựng primary/secondary/incident commander với timeline và lịch trực; kiểm thử ACK, no-ACK và recovery.
6. **Cấu hình silence có TTL:** Im lặng một số alert staging trong maintenance, vẫn giữ production P0/P1 đi qua đường riêng.
7. **Giả lập sự cố:** Phát nhiều event Pod timeout đồng thời với lỗi RDS, đo số thông báo; kiểm tra nhóm, tương quan sự cố gốc và khả năng tra raw event.
8. **Diễn tập lỗi kênh gửi:** Làm webhook test trả lỗi hoặc dùng test channel đã cô lập; xác nhận fallback không dựa vào cùng hệ thống đang hỏng.
9. **Viết báo cáo:** Cung cấp kiến trúc, policy logic, bảng test, timeline sự cố, MTTA, số duplicate bị triệt và những cảnh báo quan trọng vẫn được giữ.

### Tiêu chí nghiệm thu

- Mỗi P0/P1 có **người nhận chính, dự phòng, cách ACK và escalation** rõ ràng.
- Một event production hợp lệ đi tới đúng owner trong thời hạn đã thống nhất; event thiếu owner vẫn có catch-all.
- Khi bắn 20 event trùng, số thông báo giảm nhưng vẫn còn evidence và không đánh mất sự cố độc lập.
- Silence chỉ ảnh hưởng đúng tài nguyên, thời gian và severity được phê duyệt; hết hạn tự động.
- Test no-ACK thực sự leo thang; ACK và recovery đổi vòng đời incident đúng kỳ vọng.
- Hệ thống quan sát có dashboard để thấy **delivery failure**, noisy alerts, MTTA và missed incidents.
- Không có credential, API key hoặc dữ liệu đơn hàng nhạy cảm trong thông báo.

## 14. Tài liệu Alibaba Cloud đối chiếu

Các trang sau mô tả chức năng tại thời điểm biên soạn; khi thao tác, cần kiểm tra region, quyền, phiên bản CloudMonitor và khả năng sản phẩm đang bật:

- [Cloud Monitor 2.0 – Notification policy](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/cms-2-0-notification-policy): event subscription, grouping/dedup, routing, repeat, escalation, recovery và action integration.
- [Cloud Monitor 2.0 – Notification policy best practices](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/notification-strategy-best-practices): tổ chức chính sách theo priority/domain/time, catch-all, ownership và giảm nhiễu.
- [Cloud Monitor 2.0 – Escalation and silence policies](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/upgrade-silence-policy): cấu hình stage escalation và silence có phạm vi, thời hạn.
- [Cloud Monitor 2.0 – Notification objects](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/notification-object/): contacts, contact groups, on-call schedule và các kênh thông báo.
- [CloudMonitor 1.0 – Manage event subscriptions](https://www.alibabacloud.com/help/en/cms/cloudmonitor-1-0/user-guide/manage-notification-policies): system/metric event, merge/denoise và escalation.
- [SLS – Alert management](https://www.alibabacloud.com/help/en/sls/alert-management/): alert policies, grouping, silence, dedup và vòng đời cảnh báo.
- [SLS – Alert grouping and merging](https://www.alibabacloud.com/help/en/sls/deduplicate-alerts): grouping baseline và các khoảng chờ thông báo.
- [SLS – Action policies](https://www.alibabacloud.com/help/en/sls/create-an-action-policy/): định tuyến người nhận, channel, on-duty group và escalation.
- [SLS – Notification policy](https://www.alibabacloud.com/help/en/sls/notification-management/): mối quan hệ giữa alert policy, action policy, template và lịch gửi.

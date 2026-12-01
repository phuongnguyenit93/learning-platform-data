# Lập danh mục dịch vụ, ma trận trách nhiệm và tuyến gọi trực

> **Chương:** Bài thực hành  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Mục tiêu:** Xây dựng một service catalog có thể dùng khi sự cố xảy ra, xác định ai sở hữu dịch vụ và từng quyết định, sau đó thiết kế tuyến gọi trực để cảnh báo tới đúng người, được xác nhận và leo thang đúng lúc. Bài thực hành nối ba cấu phần: **danh mục dịch vụ → trách nhiệm → điều phối on-call**.

Bài học sử dụng một doanh nghiệp giả định cung cấp nền tảng đặt vé. Tên service, nhóm, lịch trực, contact reference và ngưỡng trong ví dụ đều là dữ liệu đào tạo. Hãy thay bằng thông tin đã được chủ sở hữu phê duyệt nếu áp dụng trong tổ chức. Không ghi số điện thoại cá nhân, email riêng, token hoặc thông tin liên hệ nhạy cảm vào tài liệu công khai của module.

## 1. Kết quả cần đạt

Sau bài thực hành, bạn có thể:

1. Xây dựng service catalog với định danh ổn định, tier/criticality, owner, dependency, runbook, dashboard, SLO và escalation policy.
2. Phân biệt service owner, technical owner, business owner, on-call responder và incident commander.
3. Vẽ dependency map để xác định dịch vụ nào cần được gọi khi một thành phần nền tảng gặp sự cố.
4. Tạo RACI cho phát hiện, phân cấp, containment, phục hồi, truyền thông và đóng incident.
5. Thiết kế role-based contact directory và lịch primary/secondary on-call có coverage rõ.
6. Xây dựng routing rules theo service, environment, severity và domain; xử lý cảnh báo cần nhiều nhóm phối hợp.
7. Phân biệt ACK, nhận trách nhiệm, bắt đầu điều tra và giải quyết cảnh báo.
8. Thiết kế escalation theo hai trục: không có ACK và mức tác động tăng.
9. Kiểm tra các tình huống thiếu người trực, nghỉ phép, đổi ca, vendor unavailable, timezone và paging provider lỗi.
10. Diễn tập call tree, đo thời gian phản hồi, đánh giá orphan alerts và cải tiến quy trình.

## 2. Bài toán giả định

Công ty giả định **Northstar Tickets** vận hành nền tảng đặt vé trực tuyến. Người dùng tìm sự kiện, đặt chỗ, thanh toán và nhận xác nhận. Khi checkout lỗi, nhiều nhóm có thể bị ảnh hưởng cùng lúc:

- Booking API không tạo được đơn.
- Identity Gateway không xác thực được người dùng hoặc workload.
- Payment Adapter không xác nhận giao dịch.
- Notification Worker không gửi xác nhận.
- Data Export Job không tạo báo cáo cuối ngày.

Một alert chỉ có tên pod hoặc host không cho biết ai chịu trách nhiệm nghiệp vụ. Một danh sách tên người trực cũng không cho biết ai có quyền quyết định. Vì vậy, nhóm cần một catalog có owner và dependency rõ, một ma trận trách nhiệm và một tuyến gọi trực có thể kiểm thử.

### 2.1. Sơ đồ dịch vụ

```mermaid
flowchart TD
    U[Customer] --> WEB[Web / Mobile]
    WEB --> ID[Identity Gateway]
    WEB --> BOOK[Booking API]
    BOOK --> PAY[Payment Adapter]
    BOOK --> DB[(Booking Store)]
    PAY --> PSP[External Payment Provider]
    BOOK --> Q[Event Queue]
    Q --> NOTIFY[Notification Worker]
    Q --> EXPORT[Data Export Job]
    ID --> IAM[Identity Platform]
    BOOK --> OBS[Telemetry Platform]
    PAY --> OBS
    NOTIFY --> OBS
```

Dependency map cần thể hiện cả **runtime dependency** và **operational dependency**. Ví dụ, Booking API phụ thuộc Identity Gateway và Booking Store khi xử lý request; đồng thời phụ thuộc telemetry platform để đội trực quan sát. Nếu telemetry platform lỗi, dịch vụ có thể vẫn hoạt động nhưng độ tin cậy của quyết định incident giảm.

## 3. Phân biệt các loại owner

| Vai trò | Chịu trách nhiệm về | Không mặc định có quyền |
| --- | --- | --- |
| **Business Owner** | Kết quả nghiệp vụ, ưu tiên khách hàng, tác động kinh doanh và chấp nhận trade-off nghiệp vụ | Thay đổi cấu hình production hoặc chấp nhận mọi rủi ro bảo mật |
| **Service Owner** | Vòng đời service, SLO, readiness, funding và remediation dài hạn | Tự phê duyệt mọi hành động khẩn cấp ngoài authority |
| **Technical Owner** | Kiến trúc, triển khai, dependency và technical debt | Đại diện business cho mọi quyết định |
| **Primary On-call** | Nhận page, triage, cập nhật và điều phối kỹ thuật ban đầu | Tự mình làm Incident Commander cho mọi sự cố |
| **Secondary On-call** | Backup, hỗ trợ chuyên môn hoặc tiếp quản khi primary không ACK | Bỏ qua primary mà không theo policy |
| **Incident Commander (IC)** | Điều phối incident, ưu tiên, phân vai, cadence, quyết định và escalation theo authority | Trực tiếp sở hữu mọi remediation kỹ thuật |
| **Security Incident Lead (SIL)** | Phạm vi bảo mật, threat response, containment và security evidence | Tự quyết mọi trade-off business hoặc data |
| **Data Owner** | Tính đúng, quyền truy cập, đối soát và xử lý dữ liệu thuộc domain | Chấp nhận mọi nghĩa vụ privacy/legal |
| **Communications Lead** | Nội dung, audience, cadence và thông báo đã duyệt | Tự công bố claim chưa được xác minh |
| **Vendor/Partner Liaison** | Đầu mối và quy trình phối hợp nhà cung cấp | Chia sẻ raw evidence ngoài thỏa thuận |
| **Scribe** | Timeline, decision log, action, owner và evidence references | Thay IC quyết định severity |

Một người có thể kiêm nhiều vai trò trong incident nhỏ nếu policy cho phép, nhưng phải ghi rõ mũ đang đội ở từng thời điểm. Trong incident lớn, tách vai để giảm xung đột lợi ích và tải nhận thức.

## 4. Service catalog là gì và cần phục vụ quyết định nào?

Service catalog là bản ghi có cấu trúc về dịch vụ, owner, dependency, mức quan trọng, vận hành và đường escalation. Catalog tốt phải trả lời nhanh:

- Dịch vụ này làm gì và ai sử dụng?
- Ai chịu trách nhiệm cuối cùng về service?
- Team nào nhận alert đầu tiên và team nào backup?
- Dịch vụ phụ thuộc thành phần nào và cung cấp năng lực cho dịch vụ nào?
- Runbook, dashboard, SLO và recovery procedure ở đâu?
- Dữ liệu nào được xử lý và ai là Data Owner?
- Service có yêu cầu 24/7, RTO/RPO hoặc vendor support nào?
- Khi alert không được ACK, paging system gọi ai tiếp?
- Ai có quyền chấp nhận residual risk hoặc phê duyệt recovery?

Catalog không phải danh bạ nhân sự hay tài liệu kiến trúc đầy đủ. Nó là điểm vào có liên kết tới các nguồn chính thức khác.

## 5. Thiết kế schema cho service catalog

Dùng các nhóm trường sau. Tổ chức có thể đổi tên field, nhưng phải giữ được ý nghĩa và quy tắc validation.

| Nhóm | Field | Ý nghĩa |
| --- | --- | --- |
| Identity | service_id | ID ổn định, duy nhất, dùng trong alert labels |
| Identity | display_name, description | Tên dễ hiểu và chức năng |
| Business | business_capability, business_owner_role | Năng lực nghiệp vụ và accountable business role |
| Criticality | tier, criticality_rationale | Tier và lý do phân loại |
| Ownership | service_owner_team, service_owner_role, technical_owner_role | Nhóm và role sở hữu |
| On-call | primary_schedule, secondary_schedule, escalation_policy | Lịch và chính sách gọi trực |
| Incident | incident_commander_pool, security_contact_role | Vai trò điều phối và bảo mật |
| Data | data_owner_role, data_classification | Trách nhiệm và phân loại dữ liệu |
| Dependency | depends_on, used_by | Runtime/operational dependencies |
| Operations | runbook_ref, dashboard_ref, slo_ref | Liên kết tài liệu vận hành |
| Resilience | rto_ref, rpo_ref, recovery_runbook_ref | Tham chiếu mục tiêu và hướng dẫn phục hồi đã phê duyệt |
| Support | support_hours, vendor_support_ref | Giờ hỗ trợ và đối tác |
| Alerting | alert_labels, paging_policy_id | Nhãn và route |
| Governance | lifecycle, last_reviewed, next_review_due | Trạng thái và lịch review |

### 5.1. Định danh service

Dùng ID ổn định, chữ thường, dễ đọc và không phụ thuộc tên nhóm hoặc tên cá nhân. Ví dụ:

- `booking-api`
- `identity-gateway`
- `payment-adapter`
- `notification-worker`
- `data-export-job`

Tránh ID như `team-a-service` nếu service có thể chuyển team. Đổi display name không nên làm thay đổi service ID hoặc phá liên kết dashboard/alert.

### 5.2. Tier và criticality

Một mô hình minh họa:

| Tier | Đặc điểm | Hướng vận hành |
| --- | --- | --- |
| **Tier 0** | Control plane hoặc năng lực nền tảng mà nhiều dịch vụ phụ thuộc | Coverage và escalation đặc biệt; thay đổi có kiểm soát |
| **Tier 1** | Hành trình kinh doanh quan trọng, ảnh hưởng lớn nếu gián đoạn | On-call 24/7 theo yêu cầu thực tế; runbook và recovery test |
| **Tier 2** | Năng lực hỗ trợ, có workaround hoặc độ trễ chấp nhận được | Coverage theo business hours hoặc on-call theo risk |
| **Tier 3** | Báo cáo/nội bộ/ít critical, có thể trì hoãn | Best effort hoặc support window đã công bố |

Tier là quy ước nội bộ, không có ý nghĩa phổ quát. Phân loại dựa trên business impact, customer impact, dependency fan-out, data sensitivity, regulatory/contractual needs, RTO/RPO và khả năng workaround. Không gán Tier 1 chỉ vì team muốn được page ít hơn hoặc gán Tier 3 chỉ vì service ít traffic.

## 6. Ví dụ service catalog cho Northstar Tickets

Dưới đây là dữ liệu giả để thực hành. Các team alias và role không phải contact thật.

| service_id | Tier | Service Owner Team | Primary Schedule | Secondary Schedule | Business Capability |
| --- | --- | --- | --- | --- | --- |
| booking-api | Tier 1 | team-booking | sched-booking-primary | sched-platform-secondary | Tạo và quản lý đặt chỗ |
| identity-gateway | Tier 0 | team-identity | sched-identity-primary | sched-platform-secondary | Xác thực user và workload |
| payment-adapter | Tier 1 | team-payments | sched-payments-primary | sched-platform-secondary | Ủy quyền và xác nhận thanh toán |
| notification-worker | Tier 2 | team-messaging | sched-messaging-primary | sched-platform-secondary | Gửi xác nhận và thông báo |
| data-export-job | Tier 3 | team-data-ops | sched-dataops-business-hours | sched-dataops-secondary | Báo cáo và export dữ liệu |

### 6.1. Ví dụ record YAML

Một record catalog có thể biểu diễn như sau:

```yaml
service_id: booking-api
display_name: Booking API
description: Creates and manages customer bookings
business_capability: ticket-booking
tier: tier-1
criticality_rationale:
  customer_journey: checkout
  workaround: limited
  dependency_fanout: high
ownership:
  business_owner_role: booking-business-owner
  service_owner_team: team-booking
  service_owner_role: booking-service-owner
  technical_owner_role: booking-tech-lead
  data_owner_role: booking-data-owner
on_call:
  primary_schedule: sched-booking-primary
  secondary_schedule: sched-platform-secondary
  escalation_policy: ep-tier1-service
incident:
  incident_commander_pool: pool-incident-commanders
  security_contact_role: security-incident-lead
  communications_role: incident-communications
data:
  classification: confidential-business
  systems_of_record:
    - booking-store
dependencies:
  runtime:
    - identity-gateway
    - payment-adapter
    - booking-store
    - event-queue
  operational:
    - telemetry-platform
operations:
  runbook_ref: docs/runbooks/booking-api
  dashboard_ref: dashboards/booking-api-overview
  slo_ref: slo/booking-api
resilience:
  rto_ref: continuity-plan/booking-api
  rpo_ref: continuity-plan/booking-store
  recovery_runbook_ref: docs/recovery/booking-api
support:
  support_hours: 24x7
  vendor_support_ref: partner-directory/payment-provider
alerting:
  required_labels:
    - service
    - environment
    - severity
    - domain
    - team
governance:
  lifecycle: active
  last_reviewed: 2026-11-15
  next_review_due: 2027-02-15
```

Các giá trị RTO/RPO được tham chiếu tới continuity plan đã duyệt thay vì tự điền một con số tùy ý. Khi có giá trị cụ thể, phải ghi đơn vị, phạm vi và nguồn phê duyệt. Một service có nhiều data store có thể có mục tiêu khác nhau cho từng data class.

### 6.2. Record ngắn cho các service còn lại

```yaml
services:
  - service_id: identity-gateway
    tier: tier-0
    owner_team: team-identity
    primary_schedule: sched-identity-primary
    secondary_schedule: sched-platform-secondary
    depends_on: [identity-platform, key-management, telemetry-platform]

  - service_id: payment-adapter
    tier: tier-1
    owner_team: team-payments
    primary_schedule: sched-payments-primary
    secondary_schedule: sched-platform-secondary
    depends_on: [identity-gateway, external-payment-provider, event-queue]

  - service_id: notification-worker
    tier: tier-2
    owner_team: team-messaging
    primary_schedule: sched-messaging-primary
    secondary_schedule: sched-platform-secondary
    depends_on: [event-queue, notification-provider]

  - service_id: data-export-job
    tier: tier-3
    owner_team: team-data-ops
    primary_schedule: sched-dataops-business-hours
    secondary_schedule: sched-dataops-secondary
    depends_on: [booking-store, analytics-store, object-storage]
```

Danh sách ngắn chỉ là minh họa; record hoàn chỉnh cần đủ field bắt buộc theo schema đã thống nhất.

## 7. Xây dựng dependency map có thể dùng trong incident

Dependency map cần thể hiện chiều phụ thuộc và loại dependency. Không chỉ liệt kê các thành phần có liên quan.

| Service | Phụ thuộc runtime | Phụ thuộc vận hành | Service downstream |
| --- | --- | --- | --- |
| identity-gateway | Identity Platform, Key Management | Telemetry, DNS | booking-api, payment-adapter |
| booking-api | identity-gateway, payment-adapter, booking-store, event-queue | Telemetry, secrets delivery | notification-worker, data-export-job |
| payment-adapter | identity-gateway, payment provider, event-queue | Telemetry, secrets delivery | booking-api |
| notification-worker | event-queue, notification provider | Telemetry | Customer notification |
| data-export-job | booking-store, analytics-store, object storage | Scheduler, telemetry | Finance/Operations reports |

### 7.1. Phân biệt dependency bắt buộc và dependency suy giảm

Một service có thể phụ thuộc telemetry để quan sát nhưng vẫn phục vụ request nếu telemetry ngừng. Ngược lại, identity gateway có thể là hard dependency của checkout. Gắn loại dependency:

- **Hard runtime:** không thể hoàn thành hành trình khi dependency lỗi.
- **Degraded runtime:** service hoạt động hạn chế hoặc có queue/workaround.
- **Operational:** cần cho deploy, monitoring, paging hoặc recovery.
- **Business/data:** cần cho reconciliation, reporting hoặc downstream process.
- **External/vendor:** do đối tác vận hành, có SLA và escalation riêng.

### 7.2. Blast radius

Khi một dependency lỗi, dùng catalog để xác định downstream service và business capability bị ảnh hưởng. Ghi cả dependency fan-out và failure mode:

- Identity Gateway lỗi: login, checkout và service-to-service authentication có thể cùng ảnh hưởng.
- Event Queue lỗi: checkout có thể vẫn nhận đơn nhưng notification/export bị trễ.
- Notification Provider lỗi: booking có thể thành công trong khi xác nhận gửi chậm.
- Telemetry lỗi: service có thể chạy nhưng detection/response confidence giảm.
- Object Storage lỗi: data export có thể fail nhưng checkout không nhất thiết bị ảnh hưởng.

Không suy ra outage downstream chỉ từ dependency name; cần kiểm tra timeout, fallback, cache, queue và actual user journey.

## 8. Xác định ownership khi dependency có nhiều nhóm

Một service có thể cần nhiều nhóm phối hợp. Hãy phân biệt:

- **Accountable owner:** người/role chịu trách nhiệm cuối về kết quả.
- **Operational responder:** người nhận page và xử lý bước đầu.
- **Technical contributor:** nhóm có chuyên môn cho một dependency.
- **Decision authority:** người có quyền phê duyệt hành động cụ thể.
- **Consulted stakeholder:** nhóm cần tham vấn.
- **Informed audience:** nhóm nhận status.

Ví dụ: khi Booking API không tạo được đơn do Payment Adapter, Booking on-call vẫn nhận alert từ hành trình checkout và điều phối triage ban đầu. Payment on-call chịu trách nhiệm điều tra adapter. Incident Commander giữ nhịp điều phối. Data Owner xác nhận trạng thái giao dịch. Không chuyển alert qua lại giữa hai team chỉ vì symptom xuất hiện ở caller.

### 8.1. Quy tắc ownership cho alert

Mỗi alert cần:

1. Một service label chính xác.
2. Một team/route nhận page đầu tiên.
3. Một runbook hoặc triage reference.
4. Severity và điều kiện trigger.
5. Action cụ thể người nhận có thể thực hiện.
6. Backup route nếu không có ACK.
7. Dependency/partner escalation nếu cần.
8. Owner chịu trách nhiệm review alert khi service đổi.

Nếu không thể xác định service/team từ alert, đó là lỗi chất lượng telemetry hoặc catalog cần được sửa.

## 9. Tạo ma trận trách nhiệm RACI

RACI giúp trả lời ai làm, ai chịu trách nhiệm cuối, ai cần tham vấn và ai cần thông báo. Mỗi hoạt động nên có một A rõ ràng. Tránh nhiều A làm mờ quyết định.

### 9.1. RACI mẫu cho vòng đời incident

| Hoạt động | IC | Service On-call | Service Owner | Security Lead | Data Owner | Comms Lead | Change/Risk Authority |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Nhận page và triage kỹ thuật | I | **A/R** | C | C | I | I | I |
| Khai báo incident | **A/R** | C | C | C | I | I | I |
| Đánh giá severity dịch vụ | **A** | R | C | C | C | I | I |
| Đánh giá security scope | C | C | I | **A/R** | C | I | I |
| Containment thuộc service | **A** | R | C | C | I | I | C |
| Containment thuộc security | C | C | I | **A/R** | C | I | C |
| Phê duyệt emergency change | C | R | C | C | I | I | **A** |
| Khôi phục service | C | R | **A** | C | C | I | C |
| Đối soát dữ liệu | I | C | C | C | **A/R** | I | C |
| Chấp nhận residual risk | C | I | C | C | C | I | **A/R** |
| Viết customer update | **A** | C | C | C | C | **R** | I |
| Bàn giao service follow-up | I | R | **A** | C | C | I | I |
| Bàn giao security follow-up | I | C | I | **A/R** | C | I | I |
| Bàn giao data follow-up | I | C | C | C | **A/R** | I | I |
| Đóng incident theo policy | **A** | R | C | C/sign-off | C/sign-off | I | C |
| Post-incident review | **A** | R | R | R | R | C | C |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Mỗi hàng chỉ có một A; các sign-off theo domain là điều kiện bắt buộc trước khi IC đóng incident, không tạo thêm accountable owner cho quyết định đóng. Change/Risk Authority đại diện role có thẩm quyền phê duyệt emergency change hoặc risk acceptance theo policy. Nếu cùng một người giữ nhiều vai trò, vẫn phải ghi rõ capacity và authority đang được sử dụng.

### 9.2. Kiểm tra chất lượng RACI

- Mỗi hoạt động có đúng một accountable owner hoặc có quy tắc authority rõ.
- Người thực hiện có quyền và kỹ năng để làm việc.
- Người phê duyệt không bị ẩn trong nhóm mailing list.
- Security/Data/Privacy/Legal tham gia khi loại quyết định yêu cầu.
- RACI phản ánh cả giờ ngoài hành chính và backup.
- Mỗi role có một contact reference có thể resolve trong directory.
- Handoff có người giao và người nhận, không chỉ “team nhận”.

## 10. Thiết kế contact directory theo role

Directory cần cung cấp đường liên hệ bền vững. Tài liệu học tập và service catalog nên lưu **role alias hoặc group reference**, không lưu số điện thoại cá nhân.

Ví dụ role references:

| Role reference | Mục đích | Nguồn resolve |
| --- | --- | --- |
| pool-incident-commanders | Gọi IC khi cần điều phối | Paging platform / protected directory |
| team-booking-oncall | Primary/secondary của Booking | On-call schedule |
| team-identity-oncall | Identity service responders | On-call schedule |
| team-payments-oncall | Payment responders | On-call schedule |
| security-incident-lead | Security incident lead | Security duty schedule |
| privacy-duty-contact | Tư vấn privacy theo quy trình | Restricted duty directory |
| data-protection-owner | Data owner/approver | Data governance directory |
| incident-communications | Communications lead | Communications rota |
| vendor-payment-escalation | Đầu mối support đối tác | Approved vendor directory |

### 10.1. Trường directory tối thiểu

- role_id/group_id ổn định.
- Mục đích và phạm vi hỗ trợ.
- Primary schedule và backup schedule.
- Kênh liên hệ chính thức.
- Kênh dự phòng/out-of-band.
- Giờ coverage và timezone.
- Quy tắc escalation.
- Authority và giới hạn quyền quyết định.
- Owner của directory entry.
- Last verified và next review date.

Không ghi số điện thoại cá nhân, địa chỉ nhà, tài khoản nhắn tin riêng hoặc dữ liệu nhạy cảm trong catalog. Paging platform hoặc directory được bảo vệ là nguồn chính thức để resolve người đang trực.

## 11. Lập lịch primary và secondary on-call

Một lịch trực phải có coverage liên tục theo yêu cầu service, không chỉ có tên người ở một tuần mẫu.

### 11.1. Quy tắc lập lịch

1. Xác định service tier và support hours đã được phê duyệt.
2. Chỉ định primary và secondary cho từng khoảng thời gian.
3. Kiểm tra timezone, daylight saving nếu có, ngày lễ và lịch nghỉ.
4. Đảm bảo có handoff khi đổi ca.
5. Xác nhận người trực có thiết bị, quyền và runbook cần thiết.
6. Có quy trình swap/override và audit người phê duyệt.
7. Kiểm tra lịch không có gap hoặc overlap không chủ ý.
8. Kiểm tra secondary có thể nhận page và tiếp quản.
9. Xác định backup cho paging provider/SSO outage.
10. Diễn tập test page và xác nhận ACK.

### 11.2. Mẫu lịch tuần

| Service | Thời gian | Primary | Secondary | IC pool | Coverage |
| --- | --- | --- | --- | --- | --- |
| booking-api | Mon 00:00–Sun 24:00 UTC | sched-booking-primary | sched-platform-secondary | pool-incident-commanders | 24x7 |
| identity-gateway | Mon 00:00–Sun 24:00 UTC | sched-identity-primary | sched-platform-secondary | pool-incident-commanders | 24x7 |
| payment-adapter | Mon 00:00–Sun 24:00 UTC | sched-payments-primary | sched-platform-secondary | pool-incident-commanders | 24x7 |
| notification-worker | 08:00–20:00 UTC | sched-messaging-primary | sched-platform-secondary | pool-incident-commanders | Extended hours |
| data-export-job | Mon–Fri business hours | sched-dataops-business-hours | sched-dataops-secondary | pool-incident-commanders | Business hours + batch escalation |

Bảng không ghi tên người cụ thể. Lịch thật phải được quản lý trong paging/on-call platform để xử lý swap, absence, ACK và audit.

### 11.3. Kiểm tra coverage

Một lịch hợp lệ phải trả lời:

- Ai là primary tại thời điểm UTC cụ thể?
- Nếu primary nghỉ đột xuất, ai được quyền đổi lịch?
- Nếu primary không ACK, secondary có tự động được page?
- Nếu cả hai không ACK, nhóm quản lý trực nào nhận?
- Ai cover service trong ngày lễ?
- Khi có overlap, ai là incident lead?
- Làm thế nào test page mà không gây incident giả?

## 12. Xây dựng tuyến gọi trực (call tree)

Call tree xác định cách alert đi từ hệ thống tới người có trách nhiệm, rồi tới backup/escalation.

```mermaid
flowchart TD
    A[Alert rule fires] --> B[Alert router]
    B --> C{Service and domain labels}
    C --> D[Primary service on-call]
    C --> S[Security on-call if security signal]
    D --> E{ACK within policy window?}
    E -- Yes --> F[Responder triages and updates]
    E -- No --> G[Secondary on-call]
    G --> H{ACK within next window?}
    H -- Yes --> F
    H -- No --> I[Service escalation manager]
    I --> J[Incident Commander pool]
    F --> K{Severity or blast radius increases?}
    K -- Yes --> J
    K -- No --> L[Work incident and communicate]
    S --> J
    J --> M[Add specialist roles as needed]
```

Call tree phải có hai nhánh độc lập:

- **No-ACK escalation:** người được page không xác nhận trong thời hạn.
- **Impact escalation:** có bằng chứng severity, blast radius hoặc loại rủi ro tăng, dù responder đã ACK.

Một người ACK không ngăn escalation nếu tác động tăng. Ngược lại, một cảnh báo không có ACK không tự động chứng minh severity cao hơn; nó cho biết response coverage đang gặp vấn đề.

## 13. Định nghĩa ACK, engage và resolve

| Trạng thái | Ý nghĩa | Bằng chứng |
| --- | --- | --- |
| **Delivered** | Paging system đã gửi notification | Delivery event |
| **ACKed** | Một responder xác nhận đã nhận page | ACK event gắn với actor |
| **Engaged** | Responder đã mở incident/task, kiểm tra tín hiệu và cập nhật trạng thái | Incident note/timeline |
| **Owned** | Có một người/role chịu trách nhiệm điều phối phần việc | Owner field và handoff |
| **Mitigated** | Biện pháp giảm tác động đã được áp dụng và xác minh | Change/evidence reference |
| **Resolved** | Điều kiện khôi phục theo tiêu chí đã đạt | Recovery gates |
| **Closed** | Incident đóng theo policy, residual đã có owner | Closure record |

ACK không có nghĩa là đã giải quyết. ACK message như “seen” mà không có owner, ETA hoặc next update có thể chưa đủ để coi là engaged.

### 13.1. Mẫu ACK có ích

```text
ACK: INC-2026-041
Responder role: booking-primary
Time: 2026-12-01T09:14:00Z
Status: Engaged
Initial scope: checkout requests in region-a
Next action: verify payment-adapter dependency and synthetic result
Next update: 09:20Z
Escalation needed: Security review requested for authorization signal
```

Không cần đưa số điện thoại hoặc thông tin cá nhân vào timeline. Hệ thống paging giữ actor identity và delivery audit.

## 14. Thiết kế escalation policy

Các thời gian dưới đây là ví dụ đào tạo. Thời hạn thật phải dựa trên severity policy, service tier, support contract, coverage và khả năng người trực hành động.

| Mức/điều kiện | Bước | Người nhận | Mục đích |
| --- | --- | --- | --- |
| SEV-1 production | Ngay | Primary + IC pool song song; Security nếu domain security | Bắt đầu điều phối nhanh |
| SEV-1 không ACK | Sau 2 phút | Secondary + duty manager | Bảo đảm có người nhận |
| SEV-1 vẫn không ACK | Sau 5 phút | Engineering escalation manager | Bổ sung authority |
| SEV-1 tác động tiếp tục tăng | Ngay khi xác nhận | Business owner + Communications + domain leads | Điều phối quyết định và thông tin |
| SEV-2 production | Primary trước | Primary service on-call | Triage theo runbook |
| SEV-2 không ACK | Sau 5 phút | Secondary on-call | Backup |
| SEV-2 vượt impact threshold | Ngay khi xác nhận | IC pool + dependency owner | Nâng response |
| SEV-3 | Theo support window | Service team queue/on-call tùy policy | Xử lý có kế hoạch |
| Security/privacy signal | Theo security policy | Security on-call; Privacy/Legal khi cần | Xác định phạm vi và nghĩa vụ |

### 14.1. Escalation phải có điều kiện dừng

- Người nhận xác nhận ACK/engaged.
- Có owner tiếp quản rõ ràng.
- Incident Commander đã nhận vai khi policy yêu cầu.
- Paging platform ghi nhận delivery và escalation.
- Nếu kênh chính lỗi, dùng fallback đã kiểm thử.
- Không tiếp tục page toàn bộ danh sách sau khi owner đã tiếp nhận, trừ khi policy yêu cầu parallel response.

### 14.2. Escalation không được phụ thuộc vào một cá nhân

Nếu một người là primary cho nhiều service Tier 1, lịch có thể không khả thi. Kiểm tra concurrent pages, sleep/fatigue, incident overlap, specialist coverage và giới hạn số incident có thể điều phối đồng thời.

## 15. Routing alert theo labels

Alert routing cần nhãn nhất quán. Một bộ labels tham khảo:

| Label | Ví dụ | Mục đích |
| --- | --- | --- |
| service | booking-api | Xác định service |
| team | team-booking | Team nhận page |
| environment | production | Phân biệt prod/staging/lab |
| severity | critical/warning/info | Mức phản ứng |
| domain | reliability/security/data | Chọn chuyên môn |
| customer_impact | high/medium/low/unknown | Phân loại impact |
| region | region-a | Khoanh vùng |
| runbook | booking-api-triage | Hướng dẫn xử lý |
| escalation_policy | ep-tier1-service | Chính sách page |

Không dùng label có cardinality cao như order ID, request ID, email, user ID hoặc raw IP làm nhãn metrics/alert. Những giá trị đó có thể thuộc log/tracing có kiểm soát và retention phù hợp.

### 15.1. Ví dụ Alertmanager routing

Đây là ví dụ cấu hình routing notification. Nó không tự thay thế lịch trực hoặc ACK-aware escalation của paging platform.

```yaml
route:
  receiver: platform-oncall
  group_by: [alertname, service, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 2h
  routes:
    - matchers:
        - environment="production"
        - domain="security"
      receiver: security-oncall
      continue: true

    - matchers:
        - environment="production"
        - severity="critical"
      receiver: incident-commander-pool
      continue: true

    - matchers:
        - environment="production"
        - team="team-booking"
      receiver: booking-oncall

    - matchers:
        - environment="production"
        - team="team-payments"
      receiver: payments-oncall

    - matchers:
        - environment="staging"
      receiver: staging-triage

receivers:
  - name: platform-oncall
  - name: security-oncall
  - name: incident-commander-pool
  - name: booking-oncall
  - name: payments-oncall
  - name: staging-triage
```

Đây là routing skeleton để minh họa, chưa phải cấu hình có thể gửi notification vì receiver mới chỉ có tên logic. Cấu hình triển khai cần receiver integration thực tế, secret được quản lý an toàn và test routing. Thứ tự route quan trọng; cờ continue cho phép alert tiếp tục khớp route kế tiếp, ví dụ security signal vừa page Security vừa page IC khi severity critical. Kiểm thử các tổ hợp labels để tránh gửi thiếu hoặc page trùng.

### 15.2. Alertmanager không phải paging schedule

Alertmanager có group, wait, repeat và route. Việc xác định người đang trực, ACK, no-ACK timeout và chuyển primary sang secondary thường thuộc paging/on-call platform hoặc hệ thống incident management. Không mô phỏng ACK escalation chỉ bằng repeat notification. Repeat alert không biết người nhận đã tiếp quản hay chưa.

## 16. Routing matrix cho dịch vụ mẫu

| Alert | Service | Severity | Domain | Primary route | Parallel route |
| --- | --- | --- | --- | --- | --- |
| Checkout success ratio breach | booking-api | critical | reliability | team-booking primary | IC pool |
| Identity token validation spike | identity-gateway | critical | security | team-identity primary | Security on-call + IC pool |
| Provider authorization failures | payment-adapter | warning/critical theo impact | reliability/security | team-payments primary | Security khi có signal compromise |
| Notification backlog | notification-worker | warning | reliability | team-messaging primary | Booking informed nếu customer impact |
| Export job missed deadline | data-export-job | warning | data | team-data-ops schedule | Data Owner |
| Audit source missing | telemetry-platform | critical nếu coverage ảnh hưởng response | security/observability | platform on-call | Security on-call + IC pool |

Severity phải do alert policy hoặc responder đánh giá theo impact. Không gán mọi lỗi payment thành security incident; cần tín hiệu về identity misuse, credential compromise hoặc unauthorized activity.

## 17. Coverage cho vendor và external dependencies

Service phụ thuộc vendor cần contact reference và escalation contract:

- Vendor service/status page.
- Support tier và thời gian hỗ trợ đã mua.
- Case/incident submission portal.
- Contractual response target và severity mapping.
- Customer/partner account owner.
- Kênh xác thực dự phòng.
- Dữ liệu có thể chia sẻ và giới hạn disclosure.
- Quy trình bridge call và timezone.
- Quy tắc escalation khi vendor không phản hồi.
- Owner nội bộ tiếp tục incident nếu vendor unavailable.

Vendor support không thay thế incident ownership nội bộ. Công ty vẫn chịu trách nhiệm điều phối impact tới người dùng và quyết định mitigation của hệ thống mình.

## 18. Quy trình handoff giữa ca trực

Handoff ngắn nhưng phải giữ đủ ngữ cảnh:

1. Incident IDs đang mở và severity hiện tại.
2. Service, region, customer journey và dependency bị ảnh hưởng.
3. Current state: detected, investigating, contained, recovering hoặc monitoring.
4. Verified facts, hypotheses và unknowns.
5. Actions đã thực hiện, người thực hiện và change references.
6. Residual risks, temporary controls và deadline.
7. Alerts đang firing/silenced và lý do.
8. Next update, next action và escalation trigger.
9. Ai đang là IC/SIL/Ops/Data/Comms lead.
10. Người nhận xác nhận đã tiếp quản.

Không chỉ gửi link chat rồi kết thúc ca. Người giao ca phải xác nhận người nhận đã thấy incident và biết việc tiếp theo.

### 18.1. Mẫu handoff

```text
SHIFT HANDOFF
Incident: INC-2026-041
Service: booking-api
Severity: SEV-2
Current state: contained; recovery validation ongoing
Impact: checkout completion reduced in region-a
Verified: payment provider 503 rate elevated; no confirmed data exposure
Unknown: partner-side recovery ETA
Actions: traffic shifted to approved fallback; queue preserved
Current owners: IC=pool-incident-commanders; Ops=team-booking
Next action: validate pending payment outcomes with Data Owner
Next update: 09:30 UTC
Escalate if: completion SLI remains below agreed threshold or cross-tenant signal appears
Receiving responder: booking-secondary
Accepted at: [UTC timestamp]
```

## 19. Quản trị directory và quyền truy cập

Contact directory và on-call schedule có thể chứa dữ liệu nhân sự nhạy cảm. Thiết kế quyền theo vai trò:

| Dữ liệu | Ai cần xem | Kiểm soát |
| --- | --- | --- |
| Service owner role/team | Nhân viên và responder | Có thể trong catalog nội bộ |
| Schedule alias | Responder và authorized users | Directory permission |
| Người đang trực hiện tại | Người cần page/incident response | Paging platform |
| Số điện thoại cá nhân | Chỉ hệ thống/role được phép | Protected directory, không export vào Markdown |
| Vendor contact | Partner liaison, incident roles liên quan | Approved partner directory |
| Security duty contact | Security/authorized incident roles | Restricted directory |
| Swap/absence history | Schedule owner/admin | Audit and retention |

Catalog công khai trong repo nên chứa alias. Không đưa số cá nhân, địa chỉ riêng, thông tin gia đình, lịch nghỉ chi tiết hoặc token vào YAML/Markdown. Cập nhật directory cần audit, owner và quy trình offboarding.

## 20. Kiểm tra readiness của on-call

Một người được xếp primary nhưng không có quyền truy cập hoặc chưa đọc runbook không tạo ra coverage thực.

Checklist cho mỗi schedule:

- [ ] Có ít nhất một primary và backup theo coverage requirement.
- [ ] Người trực đã ACK test page trong kỳ kiểm tra.
- [ ] Có quyền truy cập dashboard, logs, runbook và incident tool.
- [ ] Có break-glass process được phê duyệt và hiểu rõ.
- [ ] Biết cách gọi IC, Security, Data Owner và vendor.
- [ ] Có thiết bị/kết nối paging được kiểm tra.
- [ ] Có quy trình khi SSO hoặc paging platform lỗi.
- [ ] Có handoff giữa ca.
- [ ] Có giới hạn concurrency và backup khi nhiều incident đồng thời.
- [ ] Có training cho service changes và dependency changes.

Readiness cần được kiểm tra định kỳ và sau mỗi thay đổi lịch, quyền hoặc service ownership.

## 21. Bài thực hành A — Tạo service catalog

### 21.1. Nhiệm vụ

Tạo catalog cho năm service của Northstar Tickets:

- booking-api
- identity-gateway
- payment-adapter
- notification-worker
- data-export-job

Mỗi record phải có:

1. service_id, display_name, description.
2. business capability và tier.
3. criticality rationale.
4. business owner role, service owner team, technical owner role.
5. primary/secondary schedule và escalation policy.
6. incident commander pool và security contact role.
7. data owner role, classification và systems of record.
8. runtime/operational dependencies.
9. runbook, dashboard, SLO và recovery references.
10. support hours, vendor reference, RTO/RPO source.
11. required alert labels.
12. lifecycle, last reviewed và next review due.

### 21.2. Template

```yaml
service_id: ""
display_name: ""
description: ""
business_capability: ""
tier: ""
criticality_rationale:
  customer_journey: ""
  workaround: ""
  dependency_fanout: ""
ownership:
  business_owner_role: ""
  service_owner_team: ""
  service_owner_role: ""
  technical_owner_role: ""
  data_owner_role: ""
on_call:
  primary_schedule: ""
  secondary_schedule: ""
  escalation_policy: ""
incident:
  incident_commander_pool: ""
  security_contact_role: ""
  communications_role: ""
data:
  classification: ""
  systems_of_record: []
dependencies:
  runtime: []
  operational: []
operations:
  runbook_ref: ""
  dashboard_ref: ""
  slo_ref: ""
resilience:
  rto_ref: ""
  rpo_ref: ""
  recovery_runbook_ref: ""
support:
  support_hours: ""
  vendor_support_ref: ""
alerting:
  required_labels: [service, environment, severity, domain, team]
governance:
  lifecycle: active
  last_reviewed: ""
  next_review_due: ""
```

### 21.3. Kiểm tra catalog

- Không có service_id trùng.
- Mọi owner/team/schedule/policy reference resolve được.
- Không có service active thiếu primary hoặc backup theo coverage requirement.
- Dependency references đều trỏ tới service hoặc external dependency đã đăng ký.
- Không có vòng dependency bất thường chưa giải thích.
- Tier có rationale, không chỉ có nhãn.
- Runbook/dashboard/SLO references truy cập được với responder.
- RTO/RPO có nguồn phê duyệt.
- Dữ liệu nhạy cảm không bị copy vào catalog.
- Có last_reviewed và next_review_due hợp lệ.

## 22. Bài thực hành B — Xây RACI và quyền quyết định

### 22.1. Nhiệm vụ

Dùng vai trò sau: IC, Service On-call, Service Owner, Security Lead, Data Owner, Communications Lead, Privacy/Legal, Vendor Liaison và Scribe.

Tạo RACI cho các hoạt động:

- Declare incident.
- Severity assessment.
- Security scope assessment.
- Containment.
- Emergency change approval.
- Customer data reconciliation.
- Service restore.
- Customer/status-page communication.
- Vendor escalation.
- Residual risk acceptance.
- Handoff.
- Closure.
- Post-incident review.

### 22.2. Câu hỏi bắt buộc

1. Ai có quyền declare incident ngoài giờ?
2. Ai được phê duyệt disable payment integration?
3. Ai xác nhận giao dịch pending không bị mất/trùng?
4. Khi có nghi ngờ dữ liệu cá nhân bị truy cập trái phép, ai gọi Privacy/Legal?
5. Ai quyết định customer communication đã đủ bằng chứng?
6. Ai nhận ownership khi Service Owner vắng mặt?
7. Nếu Security và Service Owner bất đồng về việc mở lại traffic, escalation authority là ai?
8. Ai ghi decision log và ai xác nhận handoff?
9. Những quyết định nào cần dual approval?
10. RACI nào cần được kiểm thử trong tabletop?

Không giải quyết bất đồng bằng cách để tất cả mọi người cùng là A. Chỉ rõ decision authority theo loại quyết định và cơ chế escalation.

## 23. Bài thực hành C — Thiết kế call tree và escalation

### 23.1. Nhiệm vụ

Thiết kế routing cho các alert:

| Alert | Labels gợi ý | Kết quả cần |
| --- | --- | --- |
| Booking checkout SLI breach | service=booking-api, severity=critical, domain=reliability | Booking primary + IC pool |
| Identity suspicious token use | service=identity-gateway, severity=critical, domain=security | Identity primary + Security + IC pool |
| Payment provider latency | service=payment-adapter, severity=warning, domain=reliability | Payments primary |
| Notification backlog | service=notification-worker, severity=warning, domain=reliability | Messaging primary |
| Export deadline missed | service=data-export-job, severity=warning, domain=data | Data Ops schedule + Data Owner |

Định nghĩa:

- ACK window cho từng severity.
- No-ACK escalation recipient.
- Parallel notification khi cần.
- Impact escalation trigger.
- Thời điểm gọi IC pool.
- Fallback nếu paging platform hoặc SSO lỗi.
- Điều kiện ngừng page/repeat.
- Audit fields cần giữ.

### 23.2. Bảng escalation mẫu

| Điều kiện | Hành động | Recipient | Kết quả mong đợi |
| --- | --- | --- | --- |
| SEV-1 declared | Page ngay | Primary + IC pool; Security nếu liên quan | Có người điều phối và responder |
| Primary không ACK trong 2 phút | Page secondary | Secondary schedule | Backup nhận trách nhiệm |
| Không có ACK trong 5 phút | Escalate duty manager | Engineering duty manager | Có authority xử lý coverage |
| Impact mở rộng | Parallel page domain owners | Dependency/service owners | Tăng năng lực xử lý |
| Security signal được xác nhận | Page Security Lead | Security on-call | Scope/containment có owner |
| Vendor cần can thiệp | Mở case qua kênh duyệt | Vendor liaison | Partner case ID và ETA |

Thời gian là giả định lab. Không dùng chúng như policy mặc định cho production.

## 24. Bài thực hành D — Kiểm thử routing và no-ACK

Chạy tabletop hoặc test page trong môi trường paging sandbox. Không gửi test page tới nhân viên ngoài phạm vi đã thống nhất.

### 24.1. Test cases

| ID | Setup | Kỳ vọng |
| --- | --- | --- |
| RT-01 | Alert booking SEV-2 | Booking primary nhận page |
| RT-02 | Primary ACK đúng hạn | Không page secondary theo no-ACK rule |
| RT-03 | Primary không ACK | Secondary nhận page sau timeout |
| RT-04 | Primary và secondary không ACK | Duty manager/IC escalation nhận |
| RT-05 | Alert domain=security, severity=critical | Security và IC cùng nhận |
| RT-06 | Alert staging | Không page production on-call |
| RT-07 | Service label không hợp lệ | Alert vào triage queue có owner, không bị drop |
| RT-08 | Paging provider lỗi | Kích hoạt fallback contact process |
| RT-09 | Đổi ca trong lúc incident mở | Người nhận ca ACK handoff |
| RT-10 | Hai incident đồng thời cùng team | Có backup và concurrency handling |

### 24.2. Bằng chứng test

- Alert ID và labels.
- Notification delivery timestamp.
- Primary/secondary ACK timestamp.
- Escalation event.
- Người nhận thực tế theo schedule.
- Kết quả route và receiver.
- Handoff/ownership event.
- Thời gian từ firing đến engaged responder.
- Mọi route miss, duplicate hoặc stale schedule.

Không lưu số điện thoại hay screenshot chứa contact cá nhân trong bài nộp. Dùng event IDs và role aliases.

## 25. Bài thực hành E — Diễn tập incident liên dịch vụ

### 25.1. Kịch bản

Trong giờ cao điểm, checkout completion giảm. Booking API có 5xx tăng, Payment Adapter có latency cao, Identity Gateway ghi nhận nhiều token validation failure. Notification backlog bắt đầu tăng. Một alert security cho biết có principal bất thường, nhưng chưa xác định có compromise hay không.

### 25.2. Injects

| Thời điểm | Inject | Năng lực cần thể hiện |
| --- | --- | --- |
| T+0 | Booking checkout SLI breach | Catalog lookup và primary routing |
| T+3 | Primary Booking chưa ACK | Secondary escalation |
| T+5 | Payment Adapter p95 tăng | Dependency owner được page |
| T+7 | Identity token anomaly | Security route và IC parallel page |
| T+10 | IC pool có hai incident đang mở | Backup IC và workload management |
| T+13 | Vendor payment support chưa phản hồi | Partner escalation và workaround |
| T+17 | Queue notification tăng | Phân biệt downstream delay với booking failure |
| T+22 | Data Owner phát hiện pending transaction | Data workstream và reconciliation |
| T+27 | Communications cần customer impact | Approved facts và update cadence |
| T+35 | Primary quay lại nhưng chưa nhận handoff | Ownership transition có xác nhận |
| T+45 | Checkout hồi phục nhưng security investigation còn mở | Separate service/security state |
| T+55 | Đóng incident và review on-call route | Handoff, residual, action items |

### 25.3. Vai trò

- **IC:** điều phối incident và quyết định escalation.
- **Booking on-call:** xử lý symptom trên checkout.
- **Payment on-call:** điều tra provider/dependency.
- **Identity on-call:** xác minh token validation.
- **Security Lead:** đánh giá suspicious principal và containment.
- **Data Owner:** reconciliation pending transaction.
- **Communications:** update nội bộ/khách hàng theo approval.
- **Scribe:** timeline, decisions, ACK và ownership.
- **Vendor Liaison:** mở case và giữ contact với partner.

### 25.4. Đầu ra

1. Service catalog và dependency map.
2. RACI với decision authority.
3. Alert routing matrix.
4. Call tree và escalation policy.
5. ACK/delivery/engagement timeline.
6. Handoff record giữa primary và secondary.
7. Incident timeline và decision log.
8. Customer/internal update đã duyệt.
9. Post-incident review với action items.
10. Danh sách route miss, stale owner, schedule gap và coverage risk.

## 26. Đo lường chất lượng catalog và on-call

| Chỉ số | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Catalog completeness | Required fields hợp lệ / tổng required fields | Mức đầy đủ metadata |
| Owner resolution rate | Service có owner role resolve được / service active | Khả năng tìm đúng accountable owner |
| On-call coverage | Khoảng thời gian có primary + backup hợp lệ / coverage cần thiết | Khoảng trống lịch trực |
| Test page success | Test page ACK đúng hạn / tổng test page | Readiness của paging |
| Time to ACK | Firing đến ACK | Khả năng tiếp nhận |
| Time to engage | Firing đến responder có hành động và update | Khả năng bắt đầu xử lý |
| No-ACK escalation success | Escalation tới người nhận backup thành công / no-ACK tests | Tính đúng của call tree |
| Routing accuracy | Alert đến đúng team/domain / tổng alert test | Chất lượng labels và routes |
| Orphan alert rate | Alert không có owner/runbook / tổng actionable alert | Nợ vận hành |
| Stale schedule rate | Schedule quá hạn review / tổng schedule | Rủi ro contact lỗi thời |
| Handoff acceptance | Handoff được người nhận xác nhận / tổng handoff | Tính rõ ràng ownership |
| Concurrent incident coverage | Incident đồng thời có IC/responder đủ năng lực | Khả năng chịu tải response |

Không tối ưu riêng time-to-ACK bằng cách khuyến khích ACK giả. Đo cả time-to-engage, quality of triage và outcome. Một ACK nhanh nhưng không có hành động có thể làm chậm escalation thực.

## 27. Quản trị thay đổi service catalog

Catalog thay đổi khi service đổi owner, tier, dependency, SLO, vendor hoặc support hours. Mỗi thay đổi cần:

1. Owner của service đề xuất và giải thích.
2. Xác định alert labels, route, schedule và RACI bị ảnh hưởng.
3. Review dependency/downstream owners.
4. Cập nhật runbook/dashboard/recovery refs.
5. Kiểm tra coverage và escalation.
6. Phê duyệt bởi role có authority.
7. Test routing trước khi đưa thay đổi vào production.
8. Ghi version, effective date và change reference.
9. Thông báo các nhóm liên quan.
10. Đặt lịch review sau thay đổi.

Không chuyển ownership chỉ bằng cách sửa một dòng catalog nếu paging schedule, quyền truy cập, vendor contact và incident history chưa được bàn giao.

## 28. Các lỗi thiết kế thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Catalog chỉ có tên service | Không tìm được owner hoặc runbook | Bổ sung ownership, ops refs và schedule |
| Dùng tên cá nhân trong alert label | Routing nhanh lỗi thời, lộ dữ liệu | Dùng team/schedule aliases |
| Mọi alert gửi một team chung | Alert fatigue, thiếu chuyên môn | Route theo service/domain/severity |
| Chỉ có primary, không có backup | No-ACK thành incident response gap | Secondary và escalation policy |
| ACK được coi là resolved | Alert dừng nhưng chưa ai điều tra | Tách ACK, engaged, owned, mitigated, resolved |
| Dùng Alertmanager thay paging schedule | Không có ACK-aware escalation đáng tin | Tích hợp paging platform |
| Một người trực quá nhiều Tier 1 | Concurrent incident không được xử lý | Capacity/rotation review |
| RACI có nhiều A | Không rõ ai quyết định | Một accountable owner theo từng quyết định |
| Vendor là owner duy nhất | Tổ chức mất quyền điều phối | Internal service owner giữ accountability |
| Không test ngày lễ/đổi ca | Schedule gap | Coverage simulation |
| Directory ghi contact cá nhân trong repo | Lộ dữ liệu và nhanh lỗi thời | Protected directory + role aliases |
| Service dependency không được cập nhật | Blast radius sai | Change-driven dependency review |
| Không có fallback khi SSO/paging lỗi | Không thể gọi người trực | Out-of-band contact plan |
| Không có test route miss | Alert có thể bị drop | Unknown-label route và orphan queue |

## 29. Mẫu readiness review trước khi service go-live

Service Owner cần xác nhận:

- [ ] Service ID duy nhất và có description.
- [ ] Tier/criticality có rationale và business approval.
- [ ] Business, service, technical và data owner được chỉ định.
- [ ] Primary/secondary schedule có coverage theo yêu cầu.
- [ ] IC/Security/Communications contacts resolve được.
- [ ] Dependency map có upstream/downstream và vendor.
- [ ] Runbook, dashboard, SLO và recovery procedure truy cập được.
- [ ] Alert labels có service/team/environment/severity/domain.
- [ ] Routing matrix đã được test.
- [ ] No-ACK escalation đã được test.
- [ ] Test page và fallback channel hoạt động.
- [ ] RACI/decision authority được duyệt.
- [ ] Data classification và privacy contact rõ.
- [ ] RTO/RPO có nguồn phê duyệt.
- [ ] Handoff và post-incident review có owner.
- [ ] Catalog có last reviewed/next review date.

Không đánh dấu service production-ready nếu một mục critical chưa đạt mà không có exception được người có authority phê duyệt.

## 30. Bài nộp và rubric

### 30.1. Artifact cần nộp

1. Service catalog cho năm service.
2. Dependency map có runtime/operational/external dependency.
3. RACI matrix và decision authority.
4. Role-based contact directory schema.
5. Primary/secondary schedule và coverage map.
6. Routing matrix và cấu hình notification mẫu.
7. No-ACK/impact escalation policy.
8. Kết quả test page và routing test.
9. Incident timeline của tabletop.
10. Post-incident review với action owners và acceptance tests.

### 30.2. Rubric

| Năng lực | Trọng số | Đạt khi |
| --- | ---: | --- |
| Catalog và criticality | 20% | ID ổn định, metadata đủ, tier có rationale |
| Dependency/ownership | 15% | Dependency đúng hướng, owner resolve được |
| RACI/authority | 15% | Mỗi quyết định có accountable owner và approval rõ |
| On-call coverage | 15% | Primary/secondary, timezone, absence và handoff được xử lý |
| Routing/escalation | 20% | Alert đúng route, ACK/no-ACK và impact escalation được test |
| Tabletop/handoff | 15% | Vai trò, timeline, decisions và action items rõ |

Điều kiện bắt buộc: không ghi contact cá nhân vào bài nộp; không page người thật ngoài sandbox/đợt test đã duyệt; không để service active thiếu owner hoặc không có fallback escalation.

## 31. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Alert không có team label | Rule thiếu label hoặc service metadata không resolve | Đưa vào orphan-alert route và sửa rule |
| Alert tới sai team | Catalog team owner cũ hoặc route order sai | Kiểm tra labels, route match và catalog version |
| Primary không nhận page | Schedule gap, device/integration lỗi | Kiểm tra delivery event và backup route |
| Primary ACK nhưng không có update | ACK semantics quá yếu | Yêu cầu engaged status, owner và next update |
| Secondary bị page quá sớm | Timeout hoặc timezone/schedule sai | Kiểm tra ACK timer và schedule effective time |
| Hai team cùng nghĩ team kia sở hữu | Caller/callee ownership không rõ | Dùng service owner và dependency RACI |
| Security không được gọi | Domain label thiếu hoặc route không tiếp tục | Kiểm tra security matcher và parallel route |
| Alertmanager gửi lặp | Grouping/repeat/continue chưa đúng | Kiểm tra grouping key, sibling routes và paging integration |
| Vendor không phản hồi | Contact/tier/timezone sai hoặc case thiếu thông tin | Dùng approved escalation path, giữ internal owner |
| Lịch trực có gap | Swap chưa duyệt hoặc holiday chưa cover | Kiểm tra coverage report và backup |
| Không ai nhận IC | IC pool không có coverage/concurrent load | Duty manager fallback và backup IC |
| Handoff bị mất ngữ cảnh | Chỉ gửi transcript | Dùng structured handoff và receiver ACK |

## 32. Ghi nhớ

Danh mục dịch vụ chỉ hữu ích khi nó giúp người trực tìm được **dịch vụ, người chịu trách nhiệm, chuyên môn cần gọi và quyết định cần phê duyệt** trong thời gian ngắn. Service catalog phải có ID ổn định, tier có rationale, owner, dependency, runbook, dashboard, SLO, recovery và schedule references. RACI tách người thực hiện khỏi người chịu trách nhiệm cuối và decision authority. Call tree phải route theo service/domain/severity, có primary, secondary, no-ACK escalation, impact escalation và fallback. ACK chỉ xác nhận đã nhận page; engaged, owned, mitigated, resolved và closed là các trạng thái khác nhau. Lịch trực cần coverage, handoff, readiness test và quản lý quyền truy cập. Directory lưu role aliases; contact cá nhân nằm trong hệ thống được bảo vệ. Cuối cùng, hãy kiểm thử routing bằng sandbox/tabletop, đo time-to-engage và orphan alerts, rồi cập nhật catalog sau mỗi thay đổi service. Khi incident xảy ra, người đúng phải được gọi, có quyền hành động và biết rõ ai đang giữ trách nhiệm.

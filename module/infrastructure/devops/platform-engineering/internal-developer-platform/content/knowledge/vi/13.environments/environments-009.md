# Xử lý môi trường không được sử dụng, bị bỏ quên hoặc thiếu chủ sở hữu

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Khi số lượng nhóm và môi trường tăng lên, tổ chức thường tích lũy các môi trường thử nghiệm đã hết nhu cầu, namespace không còn workload, database không rõ owner hoặc tài nguyên được tạo ngoài catalog. Những môi trường này vẫn có thể tiêu thụ ngân sách, giữ dữ liệu, mở rộng bề mặt tấn công và gây khó khăn cho vận hành.

Quản lý môi trường không sử dụng, bị bỏ quên hoặc thiếu chủ sở hữu là một phần của vòng đời IDP. Nền tảng cần phát hiện bằng chứng sử dụng, xác định owner, thông báo trước khi hành động, bảo vệ dữ liệu và dependency, sau đó tạm ngưng hoặc thu hồi theo chính sách. Một quy trình tốt giúp giảm chi phí và rủi ro mà không xóa nhầm môi trường đang phục vụ công việc hợp lệ.

## Phân biệt các tình trạng cần xử lý

Không phải mọi môi trường ít hoạt động đều là môi trường không cần thiết. Cần định nghĩa trạng thái trước khi tự động hóa.

| Tình trạng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Không sử dụng (unused) | Không có hoạt động phù hợp trong một khoảng thời gian theo policy | Môi trường test không có deployment hoặc request trong 45 ngày |
| Bị bỏ quên (abandoned) | Không còn hoạt động và không có dấu hiệu owner đang quản lý | Sandbox tạo cho một thử nghiệm đã kết thúc, không có lần đăng nhập hoặc deploy gần đây |
| Thiếu chủ sở hữu (ownerless) | Không có owner hợp lệ hoặc owner không còn chịu trách nhiệm | Team bị giải thể, tài khoản người tạo bị vô hiệu hóa |
| Hết hạn (expired) | Đã vượt thời điểm hết hạn được khai báo | Môi trường preview gắn với pull request đã đóng |
| Mồ côi (orphaned) | Tài nguyên không còn quan hệ hợp lệ với service, environment hoặc dependency quản lý | Volume còn tồn tại sau khi namespace đã bị xóa |
| Tạm ngưng (suspended) | Nền tảng đã chặn một phần hoặc toàn bộ khả năng sử dụng nhưng giữ dữ liệu/tài nguyên để phục hồi | Tắt workload và endpoint trong thời gian grace period |
| Đã thu hồi (decommissioned) | Tài nguyên đã được xử lý theo quy trình xóa hoặc lưu giữ | Database đã được backup, xóa instance và cập nhật catalog |

Các trạng thái có thể đồng thời xuất hiện. Một môi trường có thể vừa hết hạn vừa thiếu owner; một resource có thể orphaned trong khi environment record vẫn còn. IDP nên lưu lý do và bằng chứng riêng, thay vì gom mọi trường hợp vào một nhãn “inactive”.

## Vì sao môi trường bị bỏ quên?

Những nguyên nhân phổ biến gồm:

- Developer tạo sandbox để thử nghiệm nhưng không khai báo ngày hết hạn.
- Pull request hoặc branch đã đóng nhưng preview environment chưa được thu hồi.
- Nhóm chuyển dự án hoặc đổi owner, nhưng catalog và quyền chưa cập nhật.
- Pipeline thất bại giữa chừng, tạo một phần tài nguyên mà không ghi nhận mapping đầy đủ.
- Môi trường staging chỉ được dùng trước đợt phát hành, sau đó không có hoạt động trong thời gian dài.
- Một thử nghiệm được chuyển sang giải pháp khác nhưng tài nguyên cũ vẫn tồn tại.
- Resource được tạo thủ công ngoài IDP, thiếu service ID, owner hoặc cost center.
- Người tạo rời tổ chức, tài khoản bị vô hiệu hóa hoặc team không còn trong directory.
- Hệ thống có nhiều nguồn trạng thái và không có reconciliation nên resource đã xóa vẫn xuất hiện trong catalog, hoặc resource thực tế không còn được catalog quản lý.

Không nên coi việc thiếu traffic là bằng chứng duy nhất. Một database có thể không nhận truy vấn thường xuyên nhưng vẫn giữ dữ liệu cần thiết. Một môi trường standby có thể không có workload hoạt động nhưng là thành phần của kế hoạch phục hồi. Một job chạy theo tháng có thể im lặng trong nhiều tuần. Quyết định phải dựa trên loại môi trường, mục đích, lịch hoạt động và các ràng buộc dữ liệu.

## Nguyên tắc quản lý vòng đời môi trường

Một chính sách bền vững dựa trên các nguyên tắc:

1. **Mỗi môi trường có định danh và owner rõ ràng.** Owner là nhóm chịu trách nhiệm; cá nhân liên hệ có thể thay đổi.
2. **Mọi môi trường có lifecycle và thời hạn phù hợp.** Môi trường tạm thời nên có TTL; môi trường dài hạn cần review định kỳ.
3. **Phát hiện bằng nhiều tín hiệu.** Kết hợp inventory, deployment, telemetry, billing, truy cập và trạng thái catalog.
4. **Thông báo trước khi thay đổi.** Owner có cơ hội gia hạn, xác nhận giữ lại hoặc chuyển giao.
5. **Có giai đoạn phục hồi.** Tạm ngưng hoặc quarantine trước khi xóa không thể đảo ngược.
6. **Bảo vệ dữ liệu và dependency.** Backup, retention, legal hold và consumer phải được kiểm tra.
7. **Tự động hóa có audit.** Mọi quyết định, ngoại lệ và hành động thu hồi phải truy vết được.
8. **Không xóa shared resource chỉ vì một consumer không còn dùng.** Phải kiểm tra owner và consumer còn lại.

IDP nên coi việc gia hạn, chuyển owner, tạm ngưng và thu hồi là các thao tác self-service có kiểm soát, không phải những tác vụ chỉ đội cloud phải xử lý thủ công.

## Mô hình định danh và metadata bắt buộc

Để phát hiện và xử lý chính xác, mỗi environment record cần có định danh ổn định và metadata đủ dùng:

| Trường | Mục đích | Ví dụ |
| --- | --- | --- |
| environmentId | Định danh logic không đổi theo tên hiển thị | env-491 |
| serviceId | Dịch vụ mà môi trường phục vụ | svc-7f31 |
| ownerTeamId | Nhóm chịu trách nhiệm chính | team-commerce |
| ownerContact | Kênh liên hệ hoặc on-call | commerce-oncall |
| createdBy | Danh tính tạo ban đầu để audit | user-128 |
| environmentType | Phân loại môi trường | preview, development, staging, production |
| lifecycle | Trạng thái vòng đời hiện tại | active, expiring, suspended |
| createdAt | Thời điểm tạo | timestamp có múi giờ |
| expiresAt | Thời điểm hết hạn nếu có | ngày giờ UTC |
| lastActivityAt | Hoạt động hợp lệ gần nhất | timestamp và nguồn |
| dataClassification | Mức phân loại dữ liệu | public, internal, confidential |
| costCenter | Đơn vị phân bổ chi phí | cc-commerce |
| retentionPolicy | Quy tắc lưu giữ dữ liệu | 30 ngày sau khi decommission |
| criticality/tier | Mức độ quan trọng | standard, critical |
| managedBy | Hệ thống quản lý có thẩm quyền | idp, terraform, platform-controller |

Không nên dùng email hoặc user ID của người tạo làm owner duy nhất. Người tạo có thể rời nhóm trong khi dịch vụ vẫn cần vận hành. Owner team cần là thực thể có thể xác minh trong directory hoặc service catalog; cá nhân liên hệ chỉ là thông tin bổ sung.

Metadata nên được truyền từ IDP đến provider resource dưới dạng tag hoặc label khi có thể. Nếu provider giới hạn tên hoặc độ dài tag, adapter ánh xạ sang key phù hợp nhưng vẫn lưu đầy đủ metadata chuẩn trong control plane. Không ghi secret, dữ liệu khách hàng hoặc thông tin nhạy cảm vào tag.

Ví dụ environment record:

~~~yaml
apiVersion: platform.example/v1
kind: Environment
metadata:
  environmentId: env-491
  name: order-api-preview-184
  serviceId: svc-7f31
  ownerTeamId: team-commerce
  createdBy: user-128
spec:
  type: preview
  expiresAt: "2026-12-08T00:00:00Z"
  dataClassification: internal
  retentionPolicy: preview-7d
  costCenter: cc-commerce
status:
  lifecycle: active
  lastActivityAt: "2026-12-01T02:15:00Z"
  activitySource: deployment-event
~~~

Đây là schema minh họa. Nền tảng cần định nghĩa trường nào do developer nhập, trường nào được lấy từ danh tính đã xác thực và trường nào do controller cập nhật. Client không được tự gán owner team hoặc ghi đè lastActivityAt để tránh làm sai kết quả policy.

## Xác định môi trường thực sự không còn sử dụng

Một bộ phát hiện tốt kết hợp tín hiệu từ nhiều hệ thống. Không có một chỉ số đơn lẻ nào đủ cho mọi loại môi trường.

### Tín hiệu từ service catalog và control plane

- Environment đã hết hạn hoặc service đã chuyển lifecycle sang Retired.
- Owner team không còn tồn tại hoặc không có owner hợp lệ.
- Không còn quan hệ service-resource hợp lệ.
- Không có operation, deployment hoặc thay đổi cấu hình trong cửa sổ quan sát.
- Environment được tạo bởi workflow preview và pull request tương ứng đã đóng.
- Resource inventory khác với mapping trong control plane.

### Tín hiệu từ runtime và deployment

- Không có pod, instance, task hoặc workload hoạt động.
- Không có deployment mới hoặc rollout trong khoảng thời gian dài.
- Không có request, job, queue consumption hoặc scheduled execution theo chu kỳ dự kiến.
- Endpoint không nhận traffic, nhưng cần phân biệt với endpoint chỉ dành cho standby.
- Workload đã scale về zero theo cấu hình hợp lệ; trạng thái này không tự động đồng nghĩa môi trường bỏ quên.

### Tín hiệu từ billing và utilization

- Compute, storage, IP, load balancer hoặc database vẫn phát sinh chi phí.
- CPU, memory, network và I/O thấp trong thời gian dài.
- Volume có dung lượng lớn nhưng không có attach hoặc I/O.
- Snapshot, backup hoặc log tiếp tục tích lũy chi phí sau khi workload đã biến mất.

### Tín hiệu từ hoạt động người dùng và delivery

- Không có lần đăng nhập, deploy hoặc truy cập quản trị trong cửa sổ quan sát.
- Repository hoặc branch gắn với preview đã bị xóa.
- Pipeline không còn tham chiếu environment.
- Không có người xác nhận review hoặc gia hạn khi đến kỳ.

Các tín hiệu cần có timestamp, nguồn và độ tin cậy. “Không thấy event” có thể do telemetry bị lỗi. Trước khi kết luận không sử dụng, hãy kiểm tra hệ thống quan sát có đang thu thập bình thường hay không.

## Phân loại theo loại môi trường

Policy phải khác nhau theo mục đích:

| Loại môi trường | Cách phát hiện | Cách xử lý thường phù hợp |
| --- | --- | --- |
| Preview theo pull request | PR/branch đóng, TTL ngắn, không còn deployment | Thông báo ngắn, quarantine nhanh, thu hồi sau grace period |
| Development cá nhân | Không hoạt động, owner còn hợp lệ, chi phí tồn tại | Nhắc gia hạn, scale down hoặc suspend trước khi xóa |
| Shared development | Không có consumer hoặc hoạt động, nhưng có nhiều nhóm liên quan | Xác nhận với platform owner và consumer trước khi thu hồi |
| Staging | Không có deployment hoặc kiểm thử trong nhiều chu kỳ phát hành | Review với service owner; có thể giữ theo lịch release |
| Production | Không thể suy ra chỉ từ idle signal | Chỉ xử lý qua quy trình decommission có phê duyệt và kiểm soát thay đổi |
| Disaster recovery/standby | Ít traffic là hành vi dự kiến | Loại khỏi idle cleanup thông thường; kiểm tra readiness diễn tập |
| Sandbox/experiment | TTL và budget rõ ràng | Gia hạn có giới hạn hoặc cleanup theo lịch |

Production, backup environment, security tooling và disaster recovery không nên đi qua cùng ngưỡng tự động xóa với preview environment. Nếu một môi trường có criticality cao, thiếu owner là sự cố governance cần escalation, không phải lý do để xóa ngay.

## Xây dựng policy idle và TTL

TTL (time to live) là thời hạn môi trường được phép tồn tại trước khi cần gia hạn hoặc chuyển sang bước xử lý tiếp theo. Idle policy xác định thế nào là không hoạt động. Hai khái niệm có liên quan nhưng khác nhau:

- TTL dựa trên thời điểm hết hạn được khai báo hoặc cấp khi tạo.
- Idle detection dựa trên bằng chứng sử dụng trong một cửa sổ quan sát.
- Review interval quy định khi nào owner phải xác nhận tiếp tục giữ môi trường dài hạn.
- Grace period là khoảng thời gian sau thông báo hoặc suspend để owner có thể phục hồi.

Ví dụ policy minh họa:

~~~yaml
apiVersion: platform.example/v1
kind: EnvironmentLifecyclePolicy
metadata:
  name: preview-default
spec:
  appliesTo:
    environmentTypes:
      - preview
  ttl:
    default: 7d
    maximum: 30d
  idleDetection:
    observationWindow: 14d
    minimumSignals: 2
    signals:
      - noDeployment
      - noRuntimeActivity
      - noOwnerConfirmation
  notifications:
    beforeExpiry: [72h, 24h]
  gracePeriod: 3d
  actions:
    onExpiry: quarantine
    afterGracePeriod: decommission
  exclusions:
    - legalHold
    - activeIncident
~~~

Các giá trị trên chỉ là ví dụ. Mỗi tổ chức cần chọn ngưỡng theo chi phí, loại workload, thời gian release và yêu cầu lưu trữ. Một preview environment có thể có TTL 7 ngày, trong khi staging dùng lâu dài cần review theo quý thay vì tự xóa sau vài tuần không có traffic.

TTL nên được gán ngay lúc tạo môi trường tạm thời. Nếu developer cần thêm thời gian, họ có thể yêu cầu gia hạn với lý do và thời hạn mới. Gia hạn cần có giới hạn hoặc phê duyệt bổ sung khi vượt ngưỡng để tránh biến sandbox thành môi trường production không được quản lý.

## State machine cho vòng đời cleanup

Một quy trình an toàn có thể dùng các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> EXPIRING: gần hết hạn
    EXPIRING --> ACTIVE: owner gia hạn
    EXPIRING --> SUSPECTED_IDLE: hết hạn hoặc idle signal
    SUSPECTED_IDLE --> ACTIVE: phát hiện hoạt động hợp lệ
    SUSPECTED_IDLE --> NOTIFIED: xác nhận đủ điều kiện review
    NOTIFIED --> ACTIVE: owner xác nhận giữ lại
    NOTIFIED --> QUARANTINED: hết grace period
    QUARANTINED --> ACTIVE: owner yêu cầu phục hồi và policy cho phép
    QUARANTINED --> DECOMMISSIONING: hết thời hạn phục hồi
    DECOMMISSIONING --> RETAINED: cần giữ dữ liệu theo policy
    DECOMMISSIONING --> DECOMMISSIONED: thu hồi hoàn tất
    NOTIFIED --> EXEMPT: được phê duyệt ngoại lệ
    EXEMPT --> ACTIVE: review lại
    RETAINED --> DECOMMISSIONED: hết retention
    DECOMMISSIONED --> [*]
~~~

Tên trạng thái có thể khác, nhưng mỗi chuyển tiếp cần có điều kiện và audit event. Ví dụ, chuyển sang QUARANTINED phải ghi rõ những thành phần nào bị tắt; chuyển sang DECOMMISSIONING cần xác nhận dependency, backup và retention đã được xử lý.

Không nên chuyển thẳng từ ACTIVE sang DECOMMISSIONED chỉ vì một metric bằng zero. Các trạng thái trung gian giúp owner phát hiện thông báo, sửa metadata hoặc phục hồi môi trường trước khi mất dữ liệu.

## Quy trình phát hiện và xác nhận

Một lifecycle controller có thể chạy theo lịch hoặc nhận event. Quy trình tham khảo:

1. Lấy inventory các environment và resource đang được quản lý.
2. Loại trừ các môi trường có legal hold, incident, exemption hoặc criticality đặc biệt.
3. Đọc TTL, idle policy, owner và environment type.
4. Thu thập activity signals từ catalog, runtime, deployment, billing và access log.
5. Kiểm tra độ đầy đủ của telemetry và thời gian quan sát.
6. Tính mức độ tin cậy và lý do bị đánh dấu idle/ownerless.
7. Đưa ứng viên vào trạng thái SUSPECTED_IDLE hoặc OWNER_REVIEW.
8. Gửi thông báo cho owner và nhóm liên quan.
9. Chờ phản hồi hoặc hết grace period.
10. Quarantine, xác minh dependency và thực hiện cleanup theo policy.
11. Cập nhật catalog, resource store, tag và audit.
12. Reconcile lại inventory để xác nhận không còn resource ngoài dự kiến.

Điều quan trọng là phát hiện và hành động phải tách rời. Bộ phát hiện có thể tạo candidate; policy engine quyết định hành động; workflow cleanup thực thi. Cách tách này cho phép review kết quả phát hiện, chạy dry-run và thay đổi policy mà không phải viết lại toàn bộ controller.

## Xác định owner và xử lý môi trường thiếu chủ sở hữu

Ownerless environment cần được xử lý như một vấn đề trách nhiệm. Không nên tự gán owner dựa trên người tạo gần nhất hoặc tên team trong resource tag mà không xác minh.

Thứ tự điều tra có thể gồm:

1. Tra service ID và owner team trong service catalog.
2. Kiểm tra repository CODEOWNERS, team registry và metadata của service.
3. Kiểm tra operation gần nhất, người yêu cầu, approver và lịch sử chuyển giao.
4. Kiểm tra dependency hoặc consumer còn hoạt động.
5. Liên hệ platform owner hoặc nhóm quản lý domain nếu team cũ đã giải thể.
6. Gán trạng thái OWNER_REVIEW và mở quy trình nhận bàn giao.

Phân biệt người tạo, người sử dụng gần nhất, service owner và resource owner. Người tạo có thể đã rời tổ chức; người sử dụng gần nhất có thể chỉ là người chạy pipeline; platform team có thể quản lý shared resource nhưng không sở hữu dữ liệu ứng dụng.

Nếu tìm được team kế nhiệm, việc chuyển owner cần được xác nhận và ghi audit. Nếu không xác định được owner, resource có thể bị giới hạn quyền hoặc quarantine theo mức rủi ro, nhưng việc xóa dữ liệu phải tuân thủ retention và legal hold.

Một record owner review minh họa:

~~~json
{
  "environmentId": "env-491",
  "serviceId": "svc-7f31",
  "status": "OWNER_REVIEW",
  "reason": "owner-team-not-found",
  "previousOwnerTeamId": "team-legacy",
  "candidateOwnerTeamId": null,
  "reviewDueAt": "2026-12-05T00:00:00Z",
  "evidence": [
    "team-registry-inactive",
    "no-owner-confirmation-90d"
  ]
}
~~~

Đây là dữ liệu minh họa. Candidate owner không nên được tự động xác lập nếu chưa có bằng chứng hoặc chấp nhận trách nhiệm.

## Thông báo, gia hạn và escalation

Thông báo cần gửi đến owner team và contact vận hành, không chỉ người tạo. Nội dung cần cho biết:

- Environment ID, tên, service và owner hiện tại.
- Lý do bị đánh dấu idle, expired hoặc ownerless.
- Bằng chứng và cửa sổ thời gian được dùng.
- Tài nguyên và chi phí ước tính bị ảnh hưởng.
- Ngày dự kiến quarantine và decommission.
- Các lựa chọn: gia hạn, xác nhận giữ lại, chuyển owner, export/backup hoặc yêu cầu hỗ trợ.
- Liên kết đến trang chi tiết và chính sách áp dụng.

Ví dụ chuỗi thông báo cho preview environment: nhắc trước 72 giờ; nhắc lại trước 24 giờ; sau expiry chuyển sang grace period 3 ngày; gửi thông báo cuối trước quarantine. Các khoảng thời gian cần phù hợp policy và lịch làm việc của tổ chức.

Nếu owner không phản hồi:

- Gửi escalation đến team lead hoặc platform owner theo directory.
- Với shared resource, thông báo các consumer còn hoạt động.
- Với resource có dữ liệu nhạy cảm hoặc criticality cao, chuyển sang review thủ công.
- Với preview không chứa dữ liệu quan trọng, có thể quarantine theo policy đã công bố.

Không nên gửi thông báo quá dày hoặc cho quá nhiều người. Notification phải có trạng thái gửi, người nhận, timestamp và kết quả để chứng minh owner đã có cơ hội phản hồi.

## Quarantine trước khi xóa

Quarantine là giai đoạn hạn chế khả năng sử dụng nhưng vẫn giữ khả năng phục hồi. Nó giảm rủi ro xóa nhầm và tạo một khoảng kiểm tra cuối.

Tùy loại môi trường, quarantine có thể gồm:

- Ngăn deploy hoặc tạo resource mới.
- Scale workload về zero hoặc dừng instance không cần thiết.
- Gỡ public ingress hoặc tắt endpoint truy cập từ bên ngoài.
- Thu hồi credential tạm thời hoặc giảm quyền runtime.
- Giữ database, volume và snapshot theo retention.
- Gắn tag lifecycle=quarantined và hiển thị rõ trong catalog.
- Lưu cấu hình, resource mapping và audit snapshot.

Không nên tắt tất cả thành phần theo một mẫu chung. Với database, dừng compute có thể tiết kiệm chi phí nhưng vẫn cần giữ dữ liệu. Với preview environment, có thể xóa cả workload và storage sau khi hết grace period. Với môi trường standby, quarantine có thể phá hỏng mục tiêu phục hồi nên phải có exemption.

Trước khi quarantine, cần kiểm tra traffic, active session, scheduled job, consumer, backup, replication và incident đang mở. Nếu một môi trường đang phục vụ yêu cầu hợp lệ nhưng telemetry không đầy đủ, chuyển sang manual review thay vì hành động tự động.

## Decommission an toàn

Decommission là chuỗi thao tác thu hồi tài nguyên và cập nhật metadata. Nó cần có dependency graph và thứ tự thực hiện.

Một trình tự điển hình:

1. Xác nhận policy, owner review, grace period và quyền thực hiện.
2. Kiểm tra environment không nằm trong legal hold, incident hoặc maintenance.
3. Liệt kê toàn bộ logical resource, physical binding và consumer.
4. Phân loại dữ liệu cần backup, retention hoặc xóa.
5. Tạo snapshot/export nếu policy yêu cầu; xác minh backup có thể đọc hoặc restore.
6. Chặn deployment mới và thông báo consumer.
7. Gỡ traffic, DNS, ingress hoặc endpoint theo thứ tự phù hợp.
8. Thu hồi workload identity, credential và quyền truy cập không còn cần.
9. Xóa resource chuyên biệt theo dependency order.
10. Giữ shared resource nếu còn consumer.
11. Xác minh provider resource đã xóa hoặc chuyển sang retained state.
12. Cập nhật catalog, resource store, tag và cost allocation.
13. Ghi audit kết quả, chi phí cuối kỳ và người phê duyệt.
14. Giữ tombstone hoặc decommission record theo thời hạn audit.

Không nên xóa database trước khi xác minh backup, retention và consumer. Cũng không nên xóa network hoặc shared storage nếu còn workload khác phụ thuộc. Với tài nguyên có side effect khó đảo ngược, có thể yêu cầu phê duyệt hai người hoặc change window.

### Kiểm tra dependency

Dependency có thể được lưu trong service catalog, IaC state, resource graph hoặc runtime inventory. Trước khi xóa, cần kiểm tra:

- Service hoặc workload nào đang kết nối đến endpoint.
- DNS record hoặc route nào tham chiếu resource.
- Secret reference hoặc workload identity nào còn dùng.
- Volume, snapshot hoặc backup nào cần giữ.
- Shared load balancer, cluster, subnet, queue hoặc database nào có consumer khác.
- Pipeline, scheduled job hoặc automation nào còn tham chiếu environment.

Nếu không thể xác định dependency đầy đủ, hành động nên chuyển sang manual review. Thiếu dữ liệu không phải bằng chứng rằng không có dependency.

## Chính sách lưu giữ dữ liệu

Việc xóa môi trường và việc xóa dữ liệu là hai quyết định khác nhau. Có thể decommission compute nhưng giữ database snapshot; có thể xóa resource vật lý nhưng giữ catalog record và audit history; có thể giữ dữ liệu trong thời hạn compliance trước khi xóa vĩnh viễn.

Policy cần phân biệt:

- Retention của backup và snapshot.
- Retention của log, metric và trace.
- Retention của dữ liệu nghiệp vụ.
- Retention của audit event và catalog history.
- Legal hold hoặc yêu cầu điều tra.
- Quy trình xóa vĩnh viễn và xác nhận hoàn tất.

Khi dữ liệu được phân loại confidential hoặc regulated, chỉ người có quyền mới được phê duyệt export, restore hoặc delete. Snapshot không tự động là backup hợp lệ nếu không có kiểm tra khả năng phục hồi và quyền truy cập phù hợp.

## Tự động hóa có kiểm soát

Một lifecycle controller có thể tự động phát hiện, thông báo và thu hồi các môi trường rủi ro thấp. Tuy nhiên, cần tách policy decision khỏi executor và hỗ trợ dry-run.

~~~mermaid
flowchart TD
    A[Inventory môi trường và resource] --> B[Thu thập TTL, activity, owner, cost]
    B --> C{Telemetry đủ tin cậy?}
    C -- Không --> M[Manual review]
    C -- Có --> D{Policy idle/expiry đạt?}
    D -- Không --> E[Giữ ACTIVE và tiếp tục quan sát]
    D -- Có --> F[Candidate SUSPECTED_IDLE]
    F --> G[Thông báo owner và consumer]
    G --> H{Gia hạn hoặc chuyển owner?}
    H -- Có --> I[Cập nhật metadata và ACTIVE]
    H -- Không --> J[Hết grace period]
    J --> K[Quarantine và kiểm tra dependency]
    K --> L{Được phép decommission?}
    L -- Không --> M
    L -- Có --> N[Backup/retention và cleanup]
    N --> O[Reconcile provider và catalog]
    O --> P[DECOMMISSIONED]
~~~

Các hành động tự động cần có:

- **Dry-run:** tạo danh sách ứng viên và kế hoạch hành động mà chưa thay đổi tài nguyên.
- **Idempotency:** chạy lại cùng cleanup operation không xóa hoặc tạo side effect trùng.
- **Concurrency control:** khóa hoặc kiểm tra version để cleanup không chạy song song với một operation gia hạn hoặc deploy.
- **Checkpoint:** ghi từng bước để có thể tiếp tục sau khi worker restart.
- **Retry có giới hạn:** retry lỗi tạm thời, chuyển lỗi nghiệp vụ sang manual review.
- **Compensation:** nếu quarantine không hoàn tất, có quy trình khôi phục hoặc đánh dấu trạng thái một phần.
- **Audit:** lưu policy version, evidence, actor, approver và kết quả.
- **Kill switch:** cho phép tạm dừng cleanup toàn cục hoặc theo loại môi trường khi phát hiện false positive.

Không nên bắt đầu với tự động xóa production hoặc database. Hãy bắt đầu bằng inventory, cảnh báo và dry-run; sau đó triển khai quarantine cho preview/sandbox có TTL rõ ràng; chỉ mở rộng hành động xóa khi đã có số liệu false positive thấp và quy trình phục hồi được kiểm thử.

## Ví dụ policy và workflow cleanup

Một policy cho preview environment có thể đặt TTL mặc định, grace period, loại trừ và điều kiện an toàn:

~~~yaml
apiVersion: platform.example/v1
kind: CleanupPolicy
metadata:
  name: preview-environment-cleanup
spec:
  selector:
    environmentType: preview
    lifecycle: active
  eligibility:
    expired: true
    ownerMustBeNotified: true
    minimumIdleSignals: 2
    excludeIf:
      - activeIncident
      - legalHold
      - sharedResource
  schedule:
    notificationLeadTime: 72h
    gracePeriod: 72h
  actions:
    quarantine:
      blockNewDeployments: true
      disablePublicIngress: true
      preservePersistentData: true
    decommission:
      requireDependencyCheck: true
      requireBackupVerification: true
      deleteAfterRetention: true
~~~

Đây là policy minh họa. Các điều kiện boolean thực tế cần được định nghĩa theo dữ liệu và policy engine của tổ chức. Trường sharedResource cần được đánh giá qua dependency graph, không chỉ dựa trên tag.

Một workflow cleanup cần lưu trạng thái từng bước:

~~~json
{
  "operationId": "cleanup-op-491",
  "environmentId": "env-491",
  "policy": "preview-environment-cleanup",
  "policyVersion": "2",
  "phase": "QUARANTINED",
  "steps": [
    {"name": "notify-owner", "status": "SUCCEEDED"},
    {"name": "block-deployments", "status": "SUCCEEDED"},
    {"name": "disable-ingress", "status": "SUCCEEDED"},
    {"name": "verify-dependencies", "status": "SUCCEEDED"},
    {"name": "backup-data", "status": "PENDING"}
  ]
}
~~~

Nếu worker dừng sau khi tắt ingress, operation có thể tiếp tục từ checkpoint thay vì chạy lại toàn bộ hoặc giả định đã xóa xong. Trước mỗi bước phá hủy, workflow nên đọc lại environment version và xác nhận không có request gia hạn hoặc thay đổi owner mới hơn.

## Xử lý yêu cầu gia hạn trong lúc cleanup

Gia hạn có thể đến cùng lúc với cleanup operation. Nếu không phối hợp, một worker có thể gia hạn environment trong khi worker khác vẫn xóa nó.

Quy trình nên:

1. Gán version cho environment lifecycle record.
2. Request gia hạn cập nhật expiresAt với conditional version check.
3. Cleanup worker kiểm tra version và lifecycle ngay trước quarantine/decommission.
4. Nếu version đổi do gia hạn hợp lệ, cleanup dừng hoặc chuyển sang trạng thái Cancelled/Superseded.
5. Nếu cleanup đã vượt qua điểm không thể đảo ngược, request gia hạn phải bị từ chối với lý do và trạng thái thực tế.

Có thể dùng lock/lease theo environment ID hoặc optimistic concurrency bằng ETag/resourceVersion. Idempotency key ngăn request gia hạn gửi lặp tạo nhiều operation; version check ngăn hai operation khác nhau ghi đè lifecycle. Hai cơ chế này bổ trợ nhau.

## Môi trường không có owner nhưng còn tài nguyên dùng chung

Một trường hợp khó là environment record không còn owner, nhưng resource liên quan vẫn phục vụ nhiều service. Không được xóa resource chỉ vì owner của một environment đã mất.

Hãy phân biệt:

- Owner của environment record.
- Owner của shared resource.
- Các service consumer còn hoạt động.
- Team/platform chịu trách nhiệm quản lý capability.
- Cost center đang chịu chi phí.

Nếu shared resource vẫn có consumer, hãy giữ tài nguyên, chuyển quan hệ ownership sang platform/shared system theo quy trình được phê duyệt và thông báo các consumer. Chỉ xóa khi tất cả dependency đã được xử lý và resource owner xác nhận.

## Bảo mật, audit và quyền hạn

Cleanup có thể dừng workload, thu hồi credential hoặc xóa dữ liệu nên cần authorization rõ ràng. Một controller được phép xóa preview environment không nên mặc nhiên có quyền xóa production database.

Các kiểm soát cần có:

- Phân tách quyền inventory, notify, quarantine, backup, delete và override.
- Workload identity riêng cho lifecycle controller với scope giới hạn theo environment type.
- Policy engine đánh giá classification, criticality, owner, legal hold và dependency.
- Phê duyệt bổ sung cho production, dữ liệu nhạy cảm hoặc shared resource.
- Audit append-only cho evidence, notification, approval, state transition và provider action.
- Bảo vệ API chống request giả mạo và event replay.
- Không ghi secret hoặc dữ liệu khách hàng vào log cleanup.
- Giới hạn khả năng đọc physical resource ID và thông tin topology theo vai trò.

Audit record nên có environment ID, service ID, owner trước/sau, policy ID/version, evidence, decision, operation ID, actor, approver, timestamps và kết quả từng bước. Khi có tranh chấp, tổ chức phải tái dựng được vì sao một môi trường bị đánh dấu không sử dụng và ai đã phê duyệt hành động cuối.

## Đo hiệu quả quản lý môi trường

Đội nền tảng cần đo cả tiết kiệm chi phí lẫn độ an toàn của cleanup:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Unused environment count | Số môi trường vượt idle policy |
| Ownerless environment count | Số môi trường thiếu owner hợp lệ |
| Orphan resource count | Số resource không có quan hệ service/environment hợp lệ |
| Cleanup candidate precision | Tỷ lệ ứng viên được xác nhận thực sự không còn cần dùng |
| False-positive rate | Tỷ lệ môi trường bị đánh dấu idle nhưng vẫn cần thiết |
| Notification response rate | Tỷ lệ owner phản hồi trước khi hết grace period |
| Renewal rate | Tỷ lệ môi trường được gia hạn hợp lệ |
| Quarantine recovery rate | Tỷ lệ môi trường được phục hồi sau quarantine |
| Decommission success rate | Tỷ lệ cleanup hoàn tất và được xác minh |
| Cost avoided | Chi phí định kỳ đã tránh được sau cleanup |
| Data recovery incidents | Số sự cố do backup/retention hoặc xóa nhầm |
| Time to assign owner | Thời gian xử lý một môi trường ownerless |

Nên theo dõi false positive và data recovery incident như chỉ số bảo vệ. Nếu chỉ đo số resource đã xóa hoặc chi phí tiết kiệm, đội nền tảng có thể bị khuyến khích thu hồi quá nhanh. Chi phí avoided cần tính theo thời gian thực tế sau cleanup và trừ chi phí backup, retention hoặc migration còn lại.

## Các lỗi thiết kế thường gặp

- **Dựa vào CPU bằng zero:** bỏ qua job chạy định kỳ, standby, database ít truy vấn hoặc môi trường phục hồi.
- **Chỉ dựa vào last login:** người dùng có thể không đăng nhập trực tiếp nhưng pipeline hoặc workload vẫn hoạt động.
- **Dùng createdBy làm owner:** người tạo rời tổ chức khiến môi trường bị đánh dấu ownerless sai cách.
- **Xóa ngay khi TTL hết hạn:** không có thông báo, grace period hoặc khả năng phục hồi.
- **Không phân biệt environment và shared resource:** xóa một môi trường làm hỏng tài nguyên của consumer khác.
- **Không kiểm tra telemetry health:** mất dữ liệu quan sát bị hiểu nhầm là không có hoạt động.
- **Gia hạn không có giới hạn:** sandbox tồn tại vô thời hạn và trở thành môi trường production ngoài kiểm soát.
- **Quarantine quá rộng:** tắt cả backup, DNS hoặc shared dependency dù chỉ cần dừng workload.
- **Xóa trước khi xác minh backup:** snapshot có thể thiếu, không restore được hoặc không đáp ứng retention.
- **Không có version check giữa renew và cleanup:** hai operation cùng thay đổi lifecycle gây race condition.
- **Không giữ tombstone/audit:** event cũ hoặc inventory sync có thể tạo lại record đã decommission.
- **Không có dry-run và kill switch:** false positive có thể tác động hàng loạt môi trường.

## Lộ trình triển khai

Nên triển khai theo mức độ tự động hóa tăng dần:

1. **Chuẩn hóa metadata:** yêu cầu environment ID, service ID, owner team, type, lifecycle, cost center và TTL cho môi trường tạm thời.
2. **Xây inventory:** đối chiếu catalog, control plane và provider inventory; phân loại resource có/không có mapping.
3. **Chạy dry-run:** tạo danh sách idle, expired, ownerless và orphaned; review với các nhóm sở hữu.
4. **Bổ sung notification:** gửi nhắc, gia hạn và owner transfer; đo response rate.
5. **Quarantine có kiểm soát:** bắt đầu với preview/sandbox; kiểm tra khả năng phục hồi và dependency.
6. **Tự động decommission phạm vi hẹp:** chỉ với loại resource có TTL rõ, không chứa dữ liệu quan trọng và đã kiểm chứng backup/retention.
7. **Mở rộng policy:** bổ sung development/staging theo owner review và criticality; production vẫn theo quy trình decommission riêng.
8. **Reconcile và cải tiến:** theo dõi false positive, orphan resource, chi phí và sự cố; điều chỉnh tín hiệu/ngưỡng.

Mỗi giai đoạn cần có owner sản phẩm, policy version, tiêu chí rollback và cách tạm dừng. Không mở rộng tự động hóa chỉ vì số lượng cleanup thành công tăng; cần bằng chứng rằng dữ liệu và dịch vụ hợp lệ được bảo vệ.

## Checklist trước khi xử lý một môi trường

1. Environment có ID ổn định, service ID và environment type chính xác không?
2. Owner team còn tồn tại và có contact nhận thông báo không?
3. TTL, idle window và policy version nào đang áp dụng?
4. Activity signals có đủ nguồn, timestamp và telemetry health không?
5. Có job định kỳ, standby, incident hoặc maintenance window không?
6. Có service consumer hoặc shared resource phụ thuộc không?
7. Data classification, legal hold, backup và retention đã được kiểm tra chưa?
8. Owner đã được thông báo và grace period đã hết chưa?
9. Quarantine có thể đảo ngược và đã xác định chính xác thành phần bị tắt chưa?
10. Cleanup operation có lock/version check để tránh xung đột với renew hoặc deploy không?
11. Các bước phá hủy có approval, checkpoint, idempotency và audit không?
12. Provider inventory và catalog đã được reconcile sau hành động chưa?
13. Có tombstone hoặc lịch sử đủ để ngăn event cũ tái tạo resource không?
14. Có số liệu false positive, cost avoided và data recovery incident để đánh giá policy không?

## Kết luận

Xử lý môi trường không sử dụng, bị bỏ quên hoặc thiếu chủ sở hữu là một quy trình quản trị vòng đời, không chỉ là thao tác xóa tài nguyên. IDP cần định danh môi trường, duy trì owner và metadata, kết hợp nhiều tín hiệu để phát hiện idle, áp dụng TTL/review policy, thông báo và tạo cơ hội gia hạn hoặc chuyển giao trước khi quarantine và decommission.

Quy trình an toàn phải kiểm tra dependency, shared consumer, backup, retention, legal hold và quyền thực thi; đồng thời dùng version/lock để tránh cleanup xung đột với hoạt động gia hạn hoặc deploy. Khi catalog, control plane và provider inventory được đồng bộ, tổ chức có thể giảm chi phí và tài nguyên mồ côi, giữ trách nhiệm rõ ràng và bảo vệ dịch vụ cũng như dữ liệu hợp lệ.

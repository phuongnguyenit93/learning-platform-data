# Khôi phục quy trình triển khai bình thường sau khi hệ thống ổn định

Một dịch vụ vừa trải qua incident nghiêm trọng do bản phát hành mới làm tăng lỗi checkout. Đội đã pause promotion, chuyển traffic về phiên bản ổn định, xử lý các giao dịch có trạng thái chưa rõ và theo dõi SLI. Sau một khoảng quan sát, dashboard chính đã trở lại mức bình thường. Product hỏi: **“Có thể mở lại CI/CD và tiếp tục release backlog chưa?”**

Nếu mở lại mọi pipeline ngay, một bản sửa nóng chưa được hòa giải vào source of truth có thể bị ghi đè; một release đang chờ có thể mang theo thay đổi không liên quan; canary có thể lại dùng guardrail cũ; stable pool chưa chắc đã có đủ headroom. Nếu giữ freeze vô thời hạn, đội không thể triển khai bản vá bảo mật, sửa lỗi đã xác nhận hoặc cập nhật cần thiết để duy trì dịch vụ. **Khôi phục quy trình triển khai bình thường là một quyết định vận hành có điều kiện**, không chỉ là bật lại nút deploy.

Bài **“Khôi phục quy trình triển khai bình thường sau khi hệ thống ổn định”** thuộc chương **Ứng phó thay đổi**, module **DEVOPS_INCIDENT_MANAGEMENT**. Bài hướng dẫn cách xác định điều kiện thoát emergency mode, đánh giá phần việc tồn, hòa giải thay đổi khẩn cấp, mở lại pipeline theo từng phạm vi, khôi phục canary/approval/guardrails, truyền thông và bàn giao theo dõi sau incident.

> **Nguyên tắc:** Chỉ khôi phục từng phần quyền triển khai khi có bằng chứng hệ thống ổn định trong phạm vi liên quan, các thay đổi khẩn cấp đã được kiểm kê và trạng thái mong muốn/runtime đã hội tụ, đồng thời guardrail, rollback path, owner và khả năng quan sát đã sẵn sàng. **Mở lại có kiểm soát theo rủi ro, không gỡ freeze hàng loạt.**

Các tên dịch vụ, mốc giờ, ngưỡng, phiên bản và số liệu trong bài là ví dụ đào tạo. Ngưỡng phục hồi, quyền phê duyệt, change freeze và release policy thực tế phải theo SLO, chính sách và kiến trúc của tổ chức. Không có một thời lượng “ổn định X phút” áp dụng cho mọi dịch vụ.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **incident mitigated, service restored, emergency mode exited và normal deployment resumed**.
2. Xác định bằng chứng ổn định phù hợp với hành trình người dùng, SLI/SLO, traffic, dữ liệu, queue, phụ thuộc và vùng/tenant.
3. Đánh giá residual risk, giao dịch pending, backlog và các thay đổi tạm thời trước khi mở lại release.
4. Hòa giải emergency changes vào source of truth, GitOps/IaC, config service, feature flags và pipeline.
5. Kiểm tra các deployment đang chạy dở, queue release, artifact, branch, approval và migration trước khi tiếp tục.
6. Thiết kế **gỡ change freeze theo phạm vi và mức rủi ro**, có authority, ngoại lệ và mốc review.
7. Mở lại pipeline theo từng service/region/cohort, dùng canary và guardrail đã xác minh.
8. Khôi phục monitoring, alerting, rollback readiness, change approval và ownership.
9. Truyền thông rõ phạm vi được phép deploy, phần còn đóng, lý do và điều kiện quay lại emergency mode.
10. Chuyển bài học incident thành thay đổi quy trình, diễn tập và cải tiến liên tục.

## 2. Các trạng thái không được đánh đồng

Một hệ thống có thể hết lỗi rõ rệt nhưng vẫn chưa đủ điều kiện nhận release bình thường. Cần dùng ngôn ngữ trạng thái chính xác.

| Trạng thái | Ý nghĩa | Bằng chứng cần có |
|---|---|---|
| **Mitigated** | Tác động đã được giảm hoặc giới hạn | Exposure/impact giảm theo phạm vi |
| **Service restored** | Hành trình dịch vụ chính đã phục hồi trong scope xác minh | SLI, traffic, user journey, data checks |
| **Residual work open** | Còn giao dịch, dữ liệu, khách hàng hoặc backlog cần xử lý | Owner, danh sách tổng hợp, checkpoint |
| **Emergency controls active** | Freeze, manual approval, route lock, elevated monitoring còn hiệu lực | Change/incident record và owner |
| **Ready for controlled release** | Có thể thực hiện một số thay đổi đã chọn theo gate | Source of truth, test, rollback, guardrail |
| **Normal deployment resumed** | Quy trình deploy thông thường đã mở lại trong phạm vi được phê duyệt | Approval, pipeline/guardrail và thông báo |
| **Incident closed** | Quy trình incident cho phép đóng sau bàn giao residual work | IC/service owner xác nhận theo policy |

### 2.1. Restored không đồng nghĩa hết mọi hậu quả

Ví dụ checkout giao dịch mới đã hoạt động đúng, nhưng còn 74 giao dịch timeout cần đối soát. Có thể công bố **luồng giao dịch mới đã restored** nếu đủ bằng chứng, trong khi giữ residual work mở. Không cần giữ toàn bộ release freeze nếu các giao dịch pending có owner và không còn nguy cơ bị release mới làm sai; cũng không được quên chúng chỉ vì dashboard xanh.

### 2.2. Exit emergency mode không phải mở toàn bộ production

Có thể:
- Mở lại deploy cho dịch vụ ít rủi ro.
- Giữ freeze với service vừa bị ảnh hưởng.
- Cho phép security patch theo quy trình khẩn.
- Giữ migration/data repair cần authority chuyên biệt.
- Tiếp tục chặn release artifact có lỗi.
- Cho phép read-only/observability changes nhưng giữ thay đổi runtime khác.

**Phạm vi quyết định phải cụ thể**: service, environment, region, repo, pipeline, loại change và thời hạn.

## 3. Vì sao cần một giai đoạn phục hồi sau incident?

Khi đang ứng phó, ưu tiên là giảm tác động. Sau khi SLI cải thiện, đội cần chuyển từ **chế độ containment** sang **chế độ vận hành có kiểm soát**.

Nếu bỏ qua bước này:
- Emergency hotfix thủ công có thể bị pipeline ghi đè.
- Config drift có thể khiến region khác nhau chạy hành vi khác.
- Pipeline tiếp tục promotion một artifact từng gây incident.
- Queue release cũ có thể deploy một tập thay đổi không còn đúng thứ tự.
- Tạm tắt alert/approval có thể bị quên.
- Quyền break-glass hoặc quyền deploy rộng có thể vẫn mở.
- Rollback artifact/schema chưa tương thích với dữ liệu đã tạo.
- Đội hỗ trợ không biết luồng nào đã được mở lại và luồng nào vẫn bị hạn chế.

### 3.1. Hai rủi ro của quyết định thời điểm

| Mở lại quá sớm | Giữ freeze quá lâu |
|---|---|
| Tái phát incident do guardrail chưa sẵn sàng | Chậm security patch và fix quan trọng |
| Hotfix/drift bị ghi đè | Backlog release tăng, phụ thuộc cũ kéo dài |
| Nhiều thay đổi chồng nhau trước khi residual work rõ | Teams tìm đường deploy ngoài quy trình |
| Pipeline có thể tự promotion artifact xấu | Monitoring/config fixes cần thiết bị trì hoãn |
| Không đủ người theo dõi sau deploy | Tổ chức không trở lại vận hành bền vững |

Mục tiêu là **khôi phục năng lực thay đổi an toàn**, không tối đa hóa số release trong ngày đầu sau incident.

## 4. Ai quyết định mở lại quy trình triển khai?

Quyết định cần được phối hợp giữa Incident Command và chủ sở hữu release/service. Cấu trúc cụ thể tùy tổ chức.

| Vai trò | Trách nhiệm khi exit emergency mode |
|---|---|
| **Incident Commander (IC)** | Xác nhận trạng thái incident, impact còn tồn, điều kiện handoff và change hold trong phạm vi incident |
| **Service Owner** | Xác nhận hành trình, SLI/SLO, dữ liệu, capacity và rủi ro còn tồn |
| **Release/Deployment Owner** | Kiểm tra pipeline, artifact, rollout state, rollback path, approval và lịch triển khai |
| **Technical/Operations Lead** | Tổng hợp bằng chứng ổn định, dependency, drift và readiness |
| **Platform/GitOps/IaC Owner** | Hòa giải desired/runtime state, controller, pipeline và quyền triển khai |
| **Data/Domain Owner** | Xác nhận migration, transaction pending, queue, schema và business invariants |
| **Security Lead** | Kiểm tra temporary access, security controls, secret, WAF và patch backlog |
| **Change Authority** | Phê duyệt gỡ freeze/khôi phục normal change theo thẩm quyền |
| **SRE/Observability Owner** | Xác nhận SLI, alerting, dashboard, synthetic checks và telemetry freshness |
| **Communications/Support Lead** | Thông báo phạm vi hoạt động, giới hạn và đầu mối residual issues |

### 4.1. IC không tự quyết mọi release

IC có thể tuyên bố incident mitigated/restored theo policy, nhưng quyền mở lại pipeline hoặc cho phép release thuộc Change Authority/Service/Release Owner theo cơ cấu thực. Ngược lại, release manager không nên tự gỡ incident freeze nếu IC/service owner chưa bàn giao phạm vi và residual risk.

### 4.2. RACI tham khảo

| Hoạt động | A — chịu trách nhiệm cuối | R — thực hiện | C — tham vấn |
|---|---|---|---|
| Xác nhận service restored | IC/Service Owner theo policy | Technical Lead | Data, SRE, Support |
| Kiểm kê emergency changes | Release/Platform Owner | Action Owners | Scribe, IC |
| Hòa giải source of truth | Platform/Service Owner | Config/GitOps Owner | Release Owner |
| Đánh giá release backlog | Release Owner | Team/Service Owners | SRE, Security |
| Gỡ freeze theo scope | Change Authority | Release/Platform Owner | IC, Service Owner |
| Khôi phục guardrails | SRE/Release Owner | Observability/Platform | Security |
| Công bố normal deployment resumed | Change Authority/Release Owner | Communications | IC, Service Owner |

RACI chỉ là mẫu; một người có thể kiêm nhiệm. **Không giả định người có quyền deploy cũng có quyền gỡ mọi kiểm soát bảo mật hoặc data freeze.**

## 5. Tiêu chí ổn định: bằng chứng trước khi mở lại

Không dùng một dashboard duy nhất hoặc một mốc thời gian cố định. Xác định tiêu chí theo **hành trình bị ảnh hưởng và failure mode của incident**.

### 5.1. Tín hiệu người dùng và nghiệp vụ

- Good-event rate của hành trình chính đạt mức chấp nhận theo SLO/incident criteria.
- Tổng traffic và eligible requests ở mức đại diện; không phải lỗi giảm vì traffic biến mất.
- SLI phân theo region, tenant, client version, cohort và service path.
- Synthetic tests đi qua luồng end-to-end thiết yếu.
- Support/customer reports không cho thấy nhóm quan trọng vẫn lỗi.
- Không có business invariant mới bị vi phạm.

### 5.2. Tín hiệu kỹ thuật và phụ thuộc

- Error rate, latency p95/p99 và saturation ổn định.
- Database, cache, provider và queue không còn xu hướng suy giảm.
- Retry/backoff và circuit breaker trở về hành vi được kiểm soát.
- Replication lag, worker lag, DLQ và scheduled jobs có owner/trạng thái.
- Autoscaling, readiness, routing và connection draining hoạt động bình thường.
- Không còn config/revision drift chưa biết phạm vi.

### 5.3. Tính đúng dữ liệu và hậu quả tồn

- Giao dịch unknown/pending đã được kiểm kê và giao owner.
- Không có duplicate, missing record hoặc invalid state mới tăng.
- Migration/backfill có checkpoint, trạng thái và khả năng tiếp tục an toàn.
- External side effects đã được đối soát theo nguồn có thẩm quyền.
- Residual tasks có owner, deadline/checkpoint và hướng dẫn support.
- Không cần giữ freeze toàn bộ nếu residual work độc lập với release scope, nhưng phải đánh giá quan hệ phụ thuộc.

### 5.4. Năng lực ứng phó và kiểm soát thay đổi

- Incident/technical owner đã bàn giao và còn người trực theo dõi.
- Change ledger được cập nhật; mọi emergency action đã có trạng thái.
- Source of truth và runtime đã hòa giải hoặc drift được kiểm soát.
- CI/CD, approval, monitoring, alerting và rollback path sẵn sàng.
- Temporary access, manual bypass và change holds có owner/expiry.
- Artifact gây incident đã bị quarantine/block hoặc có bằng chứng đã sửa.

### 5.5. Không có một “ổn định 30 phút” phổ quát

Observation window phải đủ bao phủ failure mode:
- Retry/backoff có chu kỳ dài: theo dõi qua các chu kỳ.
- Batch/scheduled jobs: bao phủ ít nhất một checkpoint/cycle liên quan.
- DNS/cache/client SDK: xét TTL, offline clients và propagation.
- Thanh toán/đối soát: xét đủ transaction outcomes và nguồn provider.
- Traffic theo giờ cao điểm: một khoảng thấp tải có thể chưa đủ.
- Failover/replication: xét lag, writer fencing và consistency.

Có thể cho phép **controlled release** trước khi mọi hậu quả dài hạn đóng, nếu residual risk được phân tách, owner rõ và release không tác động tới vùng chưa ổn định.

## 6. Exit gate: từ emergency mode sang controlled release

Dùng các cổng quyết định thay vì một cảm giác “có vẻ ổn”.

| Gate | Câu hỏi | Bằng chứng tối thiểu |
|---|---|---|
| **G1 — User impact** | Hành trình chính có restored theo scope? | SLI, traffic, synthetic và phân đoạn |
| **G2 — Data integrity** | Có rủi ro ghi sai/duplicate đang tiếp diễn? | Invariants, pending inventory, Data Owner |
| **G3 — Runtime state** | Emergency changes có hiệu lực đúng và source of truth đã rõ? | Revision, inventory, GitOps/IaC/config state |
| **G4 — Capacity/dependency** | Hệ thống chịu được release traffic mới? | Headroom, DB/provider/queue, autoscaling |
| **G5 — Deployment safety** | Pipeline, artifact, test, canary và rollback path sẵn sàng? | Release readiness evidence |
| **G6 — Governance** | Authority, approval, freeze scope và exceptions rõ? | Decision record/change authority |
| **G7 — Operations** | On-call, alerting, dashboard và support handoff sẵn sàng? | Roster, monitoring, runbook, owner |
| **G8 — Residual risk** | Công việc còn tồn có được cô lập và bàn giao? | Owner, deadline, dependency map |

Một gate có thể là:
- **Pass:** có đủ bằng chứng trong scope.
- **Conditional:** được mở một loại release cụ thể với điều kiện/giới hạn.
- **Fail:** chưa cho mở scope đó.
- **Unknown:** thiếu telemetry/inventory; không được tự coi là pass.

**Không dùng tổng điểm để bù cho một gate dữ liệu/bảo mật quan trọng đang fail.**

~~~mermaid
flowchart TD
    A["Service restored trong scope"] --> B["Kiểm kê residuals và emergency changes"]
    B --> C["Hòa giải desired / observed / effective state"]
    C --> D["Kiểm tra pipeline, artifact, alerts và rollback"]
    D --> E{"Exit gates đạt cho scope?"}
    E -- "Không / Unknown" --> F["Giữ freeze hoặc controlled exception"]
    F --> B
    E -- "Có / Conditional" --> G["Authority duyệt mở lại theo scope"]
    G --> H["Canary / staged release"]
    H --> I{"SLI và data guardrails đạt?"}
    I -- "Không" --> J["Stop promotion, mở lại incident"]
    J --> F
    I -- "Có" --> K["Mở rộng có kiểm soát và handoff"]
~~~

## 7. Kiểm kê và hòa giải emergency changes trước khi resume

Trong incident, có thể xuất hiện:
- Config revert qua console.
- Manual hotfix trên một node.
- Emergency route shift.
- Feature flag off.
- IAM exception hoặc secret rotation.
- Tạm pause GitOps/pipeline.
- Thay đổi migration/queue.
- Tắt alert hoặc điều chỉnh threshold.

Trước khi mở lại deployment, cần lập **emergency change inventory**.

### 7.1. Mỗi thay đổi cần có trạng thái

| Trạng thái | Ý nghĩa |
|---|---|
| **Proposed** | Chỉ là đề xuất, chưa thực hiện |
| **Approved/preauthorized** | Có quyền thực hiện trong scope |
| **Running/partial** | Đang chạy hoặc mới áp dụng một phần |
| **Effective** | Runtime/traffic/state đã nhận |
| **Verified** | Kết quả trong phạm vi được kiểm chứng |
| **Reconciled** | Desired/source-of-truth đã được đồng bộ |
| **Reverted/compensated** | Đã có thao tác đảo/bù đắp có kiểm chứng |
| **Residual/open** | Còn hậu quả hoặc công việc cần theo dõi |

### 7.2. Không mở lại pipeline khi có manual state chưa biết

Ví dụ:
- Một Pod có hotfix thủ công nhưng image registry chưa có artifact tương ứng.
- Runtime đang dùng env override không có trong manifest.
- GitOps controller bị pause, Git vẫn giữ cấu hình lỗi.
- Một WAF exception chưa có expiry.
- Secret mới đã được phân phối nhưng pipeline vẫn tham chiếu secret cũ.
- Một database migration đã chạy một phần nhưng release queue có migration tiếp theo.

**Phải biết trạng thái hiện tại và nguồn sở hữu nó** trước khi pipeline có thể ghi đè hoặc thay đổi tiếp.

### 7.3. Reconcile không có nghĩa tự động revert mọi thứ

Một emergency change có thể cần giữ:
- Tăng capacity tạm thời vì traffic đã đổi.
- Feature flag off cho tới khi fix.
- Security patch/credential rotation.
- Route shift để tránh vùng chưa an toàn.
- Migration đã commit và không thể đảo.

Cần quyết định mỗi change: giữ, chuyển thành trạng thái chuẩn, thay thế, hoàn tác hoặc tiếp tục theo dõi. Không “reset về trước incident” một cách máy móc.

## 8. Hòa giải source of truth, GitOps và config drift

Một emergency change có thể đã làm dịch vụ hoạt động lại nhưng chưa được lưu vào nguồn quản lý chuẩn. Nếu pipeline mở lại, controller có thể **đưa trạng thái lỗi trở lại**.

### 8.1. Phân biệt ba trạng thái

- **Desired state:** cấu hình/phiên bản mà Git, IaC, release manifest hoặc control plane yêu cầu.
- **Observed state:** tài nguyên đang tồn tại theo orchestrator/cloud.
- **Effective state:** giá trị/hành vi thực sự mà process, proxy, worker hoặc client đang sử dụng.

Ba trạng thái có thể khác nhau. Ví dụ Git khai báo retry=5, config service được chỉnh tay retry=2, nhưng một nhóm Pod còn environment override retry=5. Chỉ nhìn Git hoặc console không đủ để xác nhận runtime.

### 8.2. Quy trình hòa giải

1. Liệt kê emergency changes và resource bị tác động.
2. Đọc audit/revision để biết giá trị trước và sau, actor, thời điểm.
3. Xác định source of truth của từng resource: Git, IaC, config service, secret manager, flag service hay policy control plane.
4. Kiểm tra controller có bị pause, lỗi reconcile hoặc đang ghi đè không.
5. Đối chiếu desired, observed và effective state theo inventory.
6. Quyết định giữ, đưa emergency fix vào source of truth, hoặc hoàn tác có kiểm chứng.
7. Khôi phục reconciliation theo phạm vi nhỏ trước, quan sát, rồi mở rộng.
8. Ghi drift còn tồn, owner và thời điểm dọn dẹp.

### 8.3. Không bật reconciler mù

Trước khi bật lại GitOps/IaC:
- Đảm bảo commit/manifest không chứa cấu hình gây incident.
- Emergency hotfix có được đưa vào nhánh/manifest chuẩn chưa?
- Controller có thể xóa resource được tạo thủ công hoặc đảo một policy quan trọng không?
- Có drift ở region/tenant khác?
- Plan/diff có được review theo scope?
- Có resource stateful hoặc data migration mà apply lại không an toàn?

Nếu cần giữ manual state tạm thời, ghi **owner, lý do, expiry và cách hòa giải**. Manual override vô thời hạn là nguồn rủi ro cho lần deploy sau.

### 8.4. Ví dụ

| Thành phần | Desired | Observed/effective | Quyết định trước resume |
|---|---|---|---|
| Checkout retry | 5 trong Git | 2 trong config service | Cập nhật source of truth thành giá trị đã duyệt |
| Region B Pod | image v8.1 | Một Pod image v8.2 | Xác minh rollout drift và xử lý theo kế hoạch |
| WAF exception | Không có | Rule tạm được thêm | Review scope/expiry, hòa giải policy |
| GitOps | Paused | Runtime đang dùng emergency state | Review diff rồi resume theo service |
| Secret reference | version old | Workload đã nhận version new | Cập nhật pipeline/manifest, không re-enable secret bị thu hồi |

**Không đưa secret hoặc dữ liệu nhạy cảm vào change inventory**; chỉ ghi version/reference có phân quyền.

## 9. Khôi phục CI/CD và trạng thái pipeline

Pipeline có thể đang ở nhiều trạng thái khác nhau khi incident được khai báo. Không bật lại toàn bộ automation trước khi biết job nào sẽ tiếp tục.

### 9.1. Kiểm kê trạng thái pipeline

- Queued jobs chưa bắt đầu.
- Jobs đang chạy ở build/test/deploy.
- Deploy đã apply một phần.
- Promotion bị pause ở stage canary.
- Rollback job đã được gửi nhưng chưa hoàn tất.
- Pipeline retry tự động khi lỗi.
- Scheduled release hoặc bot đang chờ trigger.
- GitOps reconcile/Argo/Flux hoặc controller tương đương bị suspend.
- Artifact đã build nhưng chưa xác minh digest/provenance.
- Database migration hoặc post-deploy hook còn pending.

### 9.2. Không resume job cũ chỉ vì nó đang queued

Một queued job có thể chứa:
- Commit trước hotfix.
- Artifact được build trước khi dependency thay đổi.
- Config bundle không còn đúng.
- Migration đã được chạy thủ công.
- Approval đã hết hiệu lực hoặc không còn đúng scope.
- Environment/secret reference đã được rotation.
- Test result không còn đại diện cho source hiện tại.

Mỗi job cần được đánh giá **source commit, artifact, dependency, approval, migration state và target environment**. Có thể hủy, rebuild, reapprove hoặc chạy lại từ checkpoint phù hợp.

### 9.3. Xử lý deployment đang chạy dở

| Trạng thái | Hành động trước resume |
|---|---|
| Build/test chưa deploy | Kiểm tra commit và dependency; chạy lại nếu nguồn thay đổi |
| Deploy chưa bắt đầu | Giữ queued tới khi release được phân loại |
| Deploy apply một phần | Kiểm kê resource/runtime; không retry mù |
| Canary đang pause | Xác nhận artifact, traffic, guardrail và quyết định promote/abort |
| Rollback đang chạy | Xác nhận job kết thúc và runtime state |
| Migration đang chạy | Data Owner xác nhận checkpoint/lock và khả năng tiếp tục |
| Pipeline bị hủy | Đọc audit; cancel không chứng minh không có side effect |
| GitOps paused | Hòa giải desired/observed/effective rồi mới resume |

### 9.4. Kiểm tra job retry và trigger tự động

Có thể tạm disable trigger release không thiết yếu trong phạm vi freeze. Nhưng cần bảo đảm:
- Security scanning, backup và monitoring vẫn hoạt động.
- Autoscaling và health reconciliation không bị tắt ngoài ý muốn.
- Một webhook cũ không tự kích hoạt deploy lại artifact lỗi.
- Retry job không lặp migration hoặc data repair.
- Scheduler có thể khởi động lại theo thời gian có kiểm soát.

## 10. Xử lý release backlog sau incident

Release backlog thường tăng trong lúc freeze. **Không giải phóng toàn bộ hàng đợi theo thứ tự thời gian**; cần phân loại theo rủi ro, tính cấp bách, phụ thuộc và trạng thái kiểm thử.

### 10.1. Nhóm backlog

| Nhóm | Ví dụ | Hướng xử lý |
|---|---|---|
| **Security critical** | Vá lỗ hổng đang bị khai thác, credential/certificate | Ưu tiên theo Security Authority và emergency path |
| **Incident fix** | Bản sửa root cause đã xác minh | Test, review, canary có guardrail |
| **Operational safety** | Cập nhật alert, runbook, capacity | Đánh giá tác động, thường có thể ưu tiên sớm |
| **Business critical** | Sửa lỗi làm gián đoạn luồng trọng yếu | Xếp hạng theo impact và dependency |
| **Routine feature** | Tính năng mới không liên quan | Giữ tới khi normal deployment được mở phù hợp |
| **Dependency upgrade** | Thư viện/runtime mới | Review tương tác với incident, rebuild/test |
| **Migration/data** | Schema, backfill, data cleanup | Data Owner và kế hoạch riêng |
| **Unclear/old queued** | Job cũ, ticket thiếu owner hoặc artifact | Không tự động deploy; làm rõ hoặc hủy |

### 10.2. Thứ tự ưu tiên

Có thể dùng các câu hỏi:
1. Nếu trì hoãn, rủi ro bảo mật/dịch vụ là gì?
2. Change có liên quan tới incident hoặc remediation không?
3. Có dependency với emergency changes hay migration?
4. Artifact/test/approval còn hợp lệ không?
5. Có thể canary riêng với rollback không?
6. Có làm tăng biến số khi service chưa ổn định không?
7. Có người trực đủ khả năng theo dõi sau deploy?

### 10.3. Một release backlog không phải một đợt deploy

Tách queue thành **các release nhỏ, có owner và cửa sổ quan sát**. Những thay đổi độc lập có thể được mở lại sớm hơn, nhưng không gom nhiều change chưa liên quan thành một release “dọn backlog” lớn.

### 10.4. Xử lý stale approval

Approval có thể không còn hợp lệ nếu:
- Commit/artifact thay đổi.
- Scope region/tenant thay đổi.
- Thời hạn phê duyệt hết.
- Risk assessment thay đổi sau incident.
- Dependency hoặc migration đã chạy khác dự kiến.
- Người duyệt chỉ phê duyệt một lần thử canary cụ thể.

Không tái sử dụng approval cũ như một chữ ký chung cho artifact mới.

## 11. Gỡ change freeze theo phạm vi

Change freeze là công cụ giảm số biến số và bảo vệ hệ thống. Khi hệ thống ổn định, freeze cần được **nới theo scope** thay vì bỏ đồng loạt.

### 11.1. Các mức mở lại tham khảo

| Mức | Phạm vi cho phép | Điều kiện |
|---|---|---|
| **Level 0 — Emergency only** | Chỉ mitigation, security và recovery đã ủy quyền | Incident chưa đạt exit gates |
| **Level 1 — Operational safety** | Alerting, observability, runbook, capacity safety changes | Không làm thay đổi luồng nghiệp vụ rủi ro |
| **Level 2 — Controlled fixes** | Fix có kiểm thử, canary nhỏ, scope rõ | Service restored, emergency changes reconciled |
| **Level 3 — Normal releases** | Release thường lệ theo policy | Guardrails, approval, rollback và ownership hoạt động |
| **Level 4 — Full normal cadence** | Lịch phát hành thông thường, batch/feature release | Service owner/change authority xác nhận, residual risk được quản lý |

Tên mức chỉ là ví dụ. Tổ chức có thể dùng quy trình khác; quan trọng là **mỗi mức có phạm vi và điều kiện rõ**.

### 11.2. Không nhất thiết mở cùng lúc tất cả service

Một incident ở checkout có thể yêu cầu giữ freeze ở payment adapter và database nhưng cho phép deploy tài liệu/observability ở service độc lập. Tuy nhiên, “độc lập” cần dựa trên dependency map, không chỉ khác tên repository.

### 11.3. Mẫu quyết định gỡ freeze

> **DEC-RESUME-01 — Controlled deployment reopening**  
> **Scope:** checkout-api production region A, chỉ hotfix CHG-incident-validated.  
> **Không mở:** payment database migration, region B và feature releases.  
> **Điều kiện:** G1–G8 đạt trong scope; emergency config đã hòa giải; canary guardrails và rollback test sẵn sàng.  
> **Owner:** Release Owner; **Approval:** Change Authority theo policy; **Monitoring:** SRE/Service Owner.  
> **Checkpoint:** sau canary và trước khi tăng rollout.  
> **Expiry:** review lại tại mốc đã ghi hoặc khi stop condition xuất hiện.

### 11.4. Change freeze phải có expiry/review

Freeze không nên là trạng thái vô thời hạn. Ghi:
- Ai đặt freeze.
- Bắt đầu khi nào.
- Scope/ngoại lệ.
- Điều kiện gỡ.
- Mốc review.
- Người có quyền thay đổi quyết định.

Nếu chưa đạt exit gate tại mốc review, gia hạn có lý do và phạm vi cụ thể.

## 12. Khôi phục release guardrails trước khi mở rộng

Sau incident, có thể một số guardrail đã bị pause, threshold được điều chỉnh tạm hoặc canary analysis bị bypass. Trước khi resume, cần kiểm tra **guardrail đang hoạt động đúng và có khả năng dừng release**.

### 12.1. Kiểm tra canary analysis

- SLI đo đúng hành trình/business event, không chỉ HTTP 5xx.
- Có mẫu số và sample count; thiếu traffic không được coi là pass.
- Metric theo version/cohort/region.
- Baseline đủ đại diện và không bị incident làm lệch.
- Alert/analysis có freshness và thời gian đánh giá phù hợp.
- Guardrail có thể pause/abort đúng pipeline stage.
- Người trực nhận được cảnh báo và biết quyền thao tác.
- Threshold tạm thời có owner/expiry và đã được review.

### 12.2. Guardrail phải phát hiện cả regression và mất telemetry

Một pipeline không nên promotion khi:
- Error rate vượt ngưỡng.
- Business success giảm.
- Latency/saturation tăng.
- Data invariant vi phạm.
- Traffic/sample không đủ để kết luận.
- Telemetry stale/missing.
- Canary version không được gắn nhãn đúng.
- Synthetic path không đi qua đường thực tế.

**Không biến “không có dữ liệu” thành “không có lỗi”.**

### 12.3. Rollback path phải sẵn sàng

- Artifact stable được xác định rõ, digest tin cậy.
- Compatibility của schema/event/session được kiểm tra.
- Rollback không làm mất dữ liệu đã ghi.
- Config/flag/route fallback có owner và audit.
- Có stop condition và quy trình partial apply.
- Data/queue/worker side effects có kế hoạch.
- Người trực biết rollback authority và công cụ.

Một rollback button tồn tại trên giao diện không chứng minh đường rollback còn an toàn sau migration.

## 13. Chuẩn bị artifact và release trước khi mở pipeline

Mỗi release bị giữ cần được đánh giá lại sau incident.

### 13.1. Artifact readiness

- Source commit có chứa emergency fix mới nhất?
- Artifact digest/provenance được xác minh?
- Dependency lockfile và base image có thay đổi?
- Test/build được chạy lại trên đúng source?
- Không sử dụng artifact cũ được build trước hotfix?
- Secrets/certificates/config references còn hợp lệ?
- Migration hoặc post-deploy hooks đã chạy chưa?

### 13.2. Release readiness

- Owner chịu trách nhiệm trong cửa sổ triển khai?
- Service có capacity và observability?
- Rollout scope/percentage và stop condition?
- Canary baseline và control cohort?
- Rollback/fix-forward strategy?
- Dependency teams đã biết và đồng ý lịch?
- Có change hold nào còn áp dụng?
- Support/comms có cần chuẩn bị hướng dẫn?

### 13.3. Thay đổi sửa chính incident cần một lần xác minh riêng

Một hotfix có thể được viết trong incident nhưng chưa được kiểm tra đầy đủ. Trước khi đưa vào normal pipeline:
- Review diff với nguyên nhân/giả thuyết đã biết.
- Chạy test regression/failure mode.
- Kiểm tra khả năng tương thích dữ liệu.
- Xác nhận guardrail sẽ bắt lại failure.
- Deploy canary trong phạm vi giới hạn.
- Không để người viết hotfix tự là người duy nhất xác nhận mọi điều kiện nếu policy yêu cầu review độc lập.

## 14. Mở lại theo từng bước: từ canary tới normal cadence

Không nên chuyển từ freeze hoàn toàn sang 100% rollout cho mọi release trong một thao tác.

### 14.1. Một lộ trình tham khảo

1. **Read-only/operational changes:** monitoring, alerting, runbook, capacity visibility.
2. **Low-risk change:** thay đổi nhỏ, độc lập, dễ đảo ngược ở service đã ổn định.
3. **Validated incident fix:** artifact sửa lỗi đã qua review/test, canary nhỏ.
4. **Controlled production release:** mở rộng theo checkpoint/guardrail.
5. **Normal release queue:** mở từng nhóm backlog đã phân loại.
6. **Normal cadence:** trả về lịch release thông thường khi service/change owners xác nhận.

### 14.2. Phần trăm canary không phải tiêu chí duy nhất

Một rollout 1% có thể ảnh hưởng toàn bộ tenant lớn nếu targeting theo tenant. Một rollout 10% theo request có thể tạo 40% DB load nếu mỗi request gọi dependency nhiều hơn. Cần đánh giá:
- Exposure thật theo user/transaction.
- Capacity của stable/canary/dependency.
- Data compatibility.
- Cohort và traffic mix.
- Business SLI, không chỉ số Pod.
- Độ trễ của SDK/cache/queue.

### 14.3. Checkpoint trước mỗi lần tăng

| Trước khi tăng rollout | Câu hỏi |
|---|---|
| Baseline | SLI/traffic có đại diện và đủ mẫu? |
| Current stage | Artifact/config effective ở đâu? |
| Guardrails | Có alert/pause/abort và telemetry? |
| Capacity | Stable và dependency còn headroom? |
| Data | Không có duplicate/invalid state? |
| Residuals | Release mới có thể ảnh hưởng giao dịch pending? |
| Ownership | Ai theo dõi và ai có quyền dừng? |
| Decision | Có approval/scope phù hợp cho bước tiếp? |

### 14.4. Nếu một canary mới thất bại

- Dừng promotion theo guardrail.
- Giữ change ledger và artifact evidence.
- Xác định liệu lỗi liên quan incident cũ hay regression mới.
- Không tự mở rộng rollout để “thử thêm traffic” khi guardrail fail.
- Đưa release về trạng thái held và thông báo owner.
- Chỉ quay lại khi giả thuyết, fix, test và điều kiện được xác minh.

## 15. Khôi phục monitoring, alerting và khả năng quan sát

Trong incident, nhóm có thể mute alert, tăng threshold, tắt noisy check hoặc thêm dashboard tạm. Một số thay đổi là cần thiết trong lúc ứng phó, nhưng **không được để mất tín hiệu quan trọng khi mở lại release**.

### 15.1. Kiểm kê thay đổi observability

- Alert nào đã mute/silence? Ai tạo, scope và expiry?
- Threshold nào được nới/tắt?
- Synthetic check nào đã disable?
- Sampling/log level có thay đổi làm mất dữ liệu?
- Dashboard tạm có truy vấn đúng metric và timezone?
- Error budget/SLO burn alert còn hoạt động?
- Alert routing/paging policy có bị thay đổi?
- Security/audit monitoring có còn nguyên?

### 15.2. Phân biệt noise suppression với mất kiểm soát

Có thể giữ một silence hẹp để tránh spam khi incident còn residual, nhưng:
- Có lý do và owner.
- Có scope/label rõ.
- Có expiry hoặc review time.
- Alert khác vẫn hoạt động.
- Có cách theo dõi symptom chính.
- Không dùng silence để che một tín hiệu đang xấu.

### 15.3. Kiểm tra alert trước normal deployment

- Synthetic journey chạy thành công ở vùng/tenant đại diện.
- Alert nhận được event thử hoặc đã được xác minh bằng cơ chế phù hợp.
- Notification route tới đúng on-call.
- Alert có runbook/action link.
- Missing telemetry được báo riêng.
- Threshold tạm thời đã được review; không tự đưa về mặc định nếu default không còn phù hợp với tải hiện tại.
- Canary analysis đọc đúng labels/version và sample.

### 15.4. Không xóa dashboard/trace tạm trước khi lưu bằng chứng

Dashboard incident có thể chứa thông tin quan trọng cho postmortem và release guardrail. Chuyển truy vấn hữu ích thành dashboard/runbook được quản lý, nhưng không để một dashboard tạm chưa được kiểm chứng trở thành source of truth vĩnh viễn.

## 16. Thu hồi quyền tạm và khôi phục security controls

Emergency mode có thể mở rộng quyền truy cập hoặc bypass một số kiểm soát. Sau khi hành động hoàn tất:
- Thu hồi break-glass/elevated access đúng expiry.
- Kiểm tra session/token còn sống.
- Gỡ hoặc hết hạn exception WAF/IAM/firewall đã được cấp tạm.
- Xác minh credential rotation và references đã đồng bộ.
- Kiểm tra audit logging và alerting được bật.
- Loại bỏ tài khoản/chìa khóa tạm theo policy.
- Giữ lại bằng chứng an toàn và secure links.
- Xác nhận người trực không còn dùng credential chia sẻ hoặc quyền vượt nhu cầu.

### 16.1. Không gỡ một control khi chưa hiểu lý do nó còn tồn tại

Ví dụ một WAF exception có thể được giữ để cho phép thanh toán hợp lệ trong lúc vendor sửa client. Gỡ ngay có thể gây outage trở lại; giữ vô hạn có thể tạo exposure. Quyết định cần:
- Owner và expiry.
- Scope/traffic match cụ thể.
- Security review.
- Telemetry để nhận biết abuse.
- Kế hoạch sửa lâu dài và checkpoint.

### 16.2. Temporary access có thể còn hiệu lực sau khi pipeline được mở

Việc normal deployment resumed không tự thu hồi quyền. Access cleanup là một công việc riêng có trạng thái, người thực hiện và bằng chứng. Không coi nó hoàn thành chỉ vì incident ticket đã đóng.

## 17. Handover: chuyển từ Incident Command sang vận hành thường ngày

Khi incident được hạ cấp/đóng, những việc còn tồn cần chuyển giao có cấu trúc. Handover phải trả lời **ai tiếp tục theo dõi điều gì, trong bao lâu, khi nào phải mở lại incident hoặc escalation**.

### 17.1. Nội dung bàn giao

| Nhóm | Thông tin cần bàn giao |
|---|---|
| **Service state** | SLI hiện tại, scope restored, vùng/tenant chưa xác minh |
| **Emergency changes** | Change IDs, giá trị tạm, source-of-truth status, owner |
| **Residual data** | Pending/unknown/duplicate, nguồn đối soát và người sở hữu |
| **Queue/workers** | Lag, DLQ, in-flight jobs, checkpoint và retry plan |
| **Security** | Temporary access, exception, credential rotation và expiry |
| **Deployment** | Freeze scope, release queue, artifact bị block, stage đã pause |
| **Monitoring** | Silences, thresholds, dashboard tạm, missing telemetry |
| **Customer/support** | Ticket còn mở, hướng dẫn, mốc cập nhật, nhóm khách hàng ảnh hưởng |
| **Follow-up** | Postmortem, action items, owner, deadline và cách xác minh |

### 17.2. Bàn giao không phải chuyển hết trách nhiệm sang on-call kế tiếp

Người nhận cần xác nhận:
- Hiểu trạng thái hiện tại và giới hạn.
- Biết dashboard/runbook/audit links.
- Biết các stop conditions và escalation path.
- Có quyền phù hợp hoặc biết ai có quyền.
- Chấp nhận ownership của các residual items cụ thể.

Nếu không có người nhận cho một rủi ro quan trọng, **chưa thể coi handoff hoàn tất**.

### 17.3. Mẫu handover ngắn

> **INC-RESUME-01 — Handover lúc 11:30 UTC+7**  
> Checkout region A đã restored cho giao dịch mới theo SLI/synthetic được kiểm tra. Region B vẫn giữ change hold cho migration và feature rollout. Emergency retry config đã hòa giải vào Git, runtime inventory đạt. Còn 74 giao dịch UNKNOWN giao Payment Operations đối soát; WAF exception có expiry 18:00, Security Owner chịu trách nhiệm review. CI/CD chỉ mở controlled release CHG-FIX-01 ở region A; canary 2% với guardrail hiện hành. SRE theo dõi tới checkpoint 12:00; nếu duplicate payment hoặc SLI vượt stop threshold, gọi lại IC/on-call theo runbook.

Đây là ví dụ; dùng số liệu và người sở hữu thật của incident khi bàn giao.

## 18. Theo dõi sau khi normal deployment được mở lại

Ngay cả sau khi resume, một release đầu tiên có thể phơi lộ residual issue. Tăng cường theo dõi trong **một khoảng phục hồi có owner**, thay vì quay ngay về mức giám sát tối thiểu.

### 18.1. Monitoring tăng cường có thời hạn

Có thể theo dõi:
- User journey SLI theo region/tenant/version.
- Error/latency/saturation.
- Provider/DB/queue/backlog.
- Data invariants và duplicate/missing.
- Deployment events và config revisions.
- Canary exposure/traffic split.
- Support reports và client telemetry.
- Security events nếu incident liên quan IAM/WAF/secret.

### 18.2. Định nghĩa điều kiện quay lại emergency mode

Ví dụ:
- SLI xấu vượt ngưỡng trong cửa sổ quy định.
- Tỷ lệ lỗi business theo canary vượt control cohort.
- Database/provider saturation vượt guardrail.
- Data invariant/duplicate tăng.
- Runtime drift tái xuất hiện.
- Telemetry mất hoặc không thể xác minh hiệu quả.
- Một artifact bị block vẫn được pipeline promotion.

Nếu condition xuất hiện:
1. Dừng promotion theo quyền/runbook.
2. Mở incident hoặc escalation theo severity.
3. Ghi deployment/change ID liên quan.
4. Bảo vệ người dùng bằng mitigation đã được ủy quyền.
5. Không tiếp tục release backlog cho tới khi đánh giá lại.

### 18.3. Không để hypercare vô thời hạn

Tăng giám sát cần:
- Owner.
- Chỉ số/cửa sổ.
- Thời gian kết thúc hoặc review.
- Điều kiện gỡ.
- Cách chuyển về on-call bình thường.

Nếu phải giữ hypercare lâu vì residual risk, cần chuyển thành operational plan chính thức với staffing và quyền phù hợp.

## 19. Khôi phục nhịp triển khai bình thường

Khi các gate đạt, release cadence được khôi phục dần. Cần bảo đảm quy trình bình thường **không mất đi những kiểm soát mới học được từ incident**.

### 19.1. Quy trình chuẩn cần hoạt động

- Code review/required approvals.
- Unit/integration/contract tests.
- Build reproducibility và artifact provenance.
- Security/dependency scanning.
- Schema/API compatibility checks.
- Canary/gradual rollout.
- SLI-based promotion/abort.
- Rollback/fix-forward readiness.
- Change record và release owner.
- Post-deploy verification và monitoring.
- Handoff tới on-call/support.

### 19.2. Release đầu tiên sau incident

Nên chọn thay đổi:
- Có phạm vi rõ và ít phụ thuộc.
- Có thể kiểm thử độc lập.
- Dễ dừng hoặc đảo.
- Không làm thay đổi cùng một failure mode đang được xử lý.
- Có owner/observer đủ năng lực.
- Có expected signals và stop conditions.

Không chọn release lớn nhất trong backlog chỉ vì cần “lấy lại tiến độ”.

### 19.3. Mở rộng theo stage

Một lộ trình có thể là:
- Internal/non-customer test.
- Canary nhỏ theo cohort đại diện.
- Một region hoặc service scope.
- Tăng dần theo guardrail.
- Mở rộng region/tenant.
- Trở lại normal cadence.

Nếu stage đầu thất bại, dừng và đánh giá; không tăng traffic để bù mẫu khi guardrail đang fail.

### 19.4. Đừng giữ release freeze để tránh mọi rủi ro

Một quy trình triển khai tốt không thể loại bỏ hoàn toàn rủi ro. Mục tiêu là **rủi ro được hiểu, giới hạn, phê duyệt và quan sát**. Nếu service ổn định, guardrail và rollback sẵn sàng, việc trì hoãn vô thời hạn mọi thay đổi có thể tạo thêm rủi ro từ dependency lỗi thời, security exposure và fix backlog.

## 20. Mẫu quyết định normal deployment resumed

Mẫu này minh họa quyết định có phạm vi:

~~~yaml
resume_decision:
  id: DEC-RESUME-01
  incident: INC-EXAMPLE-909
  service: checkout
  decision_at: "2026-12-01T11:15:00+07:00"
  authority:
    role: change-authority
    identity: "authorized-release-approver"
  incident_state:
    user_journey: restored_in_verified_scope
    residual_work:
      - "74 unknown payments owned by payment-operations"
      - "Region B migration remains on hold"
  scope:
    allowed:
      - "checkout-api hotfix CHG-FIX-01"
      - "region-a controlled canary"
      - "operational monitoring changes"
    blocked:
      - "payment schema migration"
      - "region-b feature rollout"
      - "artifact checkout-v8.2"
  readiness:
    emergency_changes_reconciled: true
    runtime_inventory_verified: true
    data_safety_reviewed: true
    canary_guardrails_active: true
    rollback_path_tested: true
    alerting_and_oncall_ready: true
    security_exceptions_have_owner_and_expiry: true
  rollout:
    initial_scope: "2 percent eligible cohort"
    promotion_gate: "service SLI and data invariants"
    stop_conditions:
      - "duplicate payment trend"
      - "checkout success below agreed guardrail"
      - "database/provider saturation"
      - "missing critical telemetry"
  monitoring:
    owner: sre-oncall
    review_at: "2026-12-01T12:00:00+07:00"
  status: "controlled_release_authorized"
~~~

Mẫu này không tự thay thế approval trong hệ thống thật. Nếu các điều kiện readiness chỉ là true nhưng không có evidence link, người duyệt vẫn cần kiểm tra nguồn bằng chứng.

### 20.1. Mẫu thông báo gỡ freeze

> **DEC-RESUME-01 — Controlled deployment resumed từ 11:15 UTC+7.** Checkout API region A được phép triển khai hotfix CHG-FIX-01 theo canary và guardrail đã xác nhận. Feature rollout region B và payment schema migration vẫn bị giữ. Các giao dịch UNKNOWN tiếp tục được Payment Operations đối soát. Release Owner/SRE theo dõi checkpoint 12:00; nếu stop condition xuất hiện, dừng promotion và kích hoạt incident process.

Thông báo cần đến release owners, on-call, platform, support và nhóm phụ thuộc. Không chỉ gửi một dòng “freeze lifted” không nêu scope.

## 21. Case study A: dịch vụ restored nhưng GitOps còn trạng thái lỗi

**Kịch bản giả định:** Checkout bị incident do config retry. Đội trực sửa trực tiếp config service từ 5 về 2, traffic và SLI đã phục hồi. Tuy nhiên Git vẫn khai báo 5; GitOps controller bị pause trong incident. Một release khác đang chờ sẽ kích hoạt reconcile.

### 21.1. Rủi ro nếu resume ngay

- Controller có thể áp lại retry=5.
- Release tiếp theo có thể dùng manifest cũ.
- Một số region đã nhận config 2, region khác còn 5.
- Dashboard hiện xanh vì traffic thấp, nhưng peak load chưa được quan sát.
- Người duyệt release tưởng emergency change đã được hòa giải.

### 21.2. Kế hoạch phục hồi

1. Giữ GitOps pause trong scope checkout cho tới khi source-of-truth được kiểm tra.
2. Ghi audit/revision, giá trị hiệu lực và các instance chưa xác nhận.
3. Đưa retry=2 vào source of truth theo approval phù hợp.
4. Review diff/plan và dependency.
5. Reconcile từng scope có kiểm soát.
6. Kiểm tra effective revision và SLI theo region/cohort.
7. Chỉ sau đó mở lại controller/pipeline cho checkout.
8. Release Owner loại artifact/manifest cũ khỏi backlog hoặc rebuild.
9. Ghi residual risk và checkpoint.

### 21.3. Bài học

**Service restored ở runtime không đồng nghĩa deployment system đã an toàn.** Phải hòa giải desired state và effective state trước khi cho automation thay đổi tiếp.

## 22. Case study B: release backlog chứa artifact đã bị quarantine

**Kịch bản giả định:** Trong incident, đội xác định checkout-v8.2 gây lỗi. Pipeline promotion đã pause. Ba ngày sau, hệ thống ổn định và Product yêu cầu “resume tất cả release đang chờ”. Một queued job vẫn tham chiếu artifact v8.2.

### 22.1. Vì sao backlog không thể được chạy tuần tự máy móc?

Queue có thể chứa:
- Artifact v8.2 đã bị xác định lỗi.
- Hotfix branch chưa merge vào release branch.
- Build cũ không chứa security patch.
- Migration đã chạy một phần.
- Approval hết hiệu lực do commit thay đổi.
- Release phụ thuộc schema mới nhưng service khác chưa tương thích.

### 22.2. Phân loại từng job

| Job | Quyết định | Lý do |
|---|---|---|
| Deploy v8.2 | Block/quarantine | Artifact liên quan incident |
| Build hotfix v8.2.1 | Rebuild/retest | Xác minh diff và artifact provenance |
| Monitoring dashboard update | Có thể deploy sớm | Ít rủi ro runtime, review quyền truy cập |
| Payment schema migration | Hold | Data Owner cần xác nhận pending transactions |
| Security patch độc lập | Ưu tiên theo security authority | Rủi ro trì hoãn có thể cao |
| Feature release mới | Giữ trong backlog | Không cần thiết để phục hồi và thêm biến số |

### 22.3. Bài học

Release queue là tập **các quyết định cần xem xét lại**, không phải một danh sách công việc đã được phê duyệt vĩnh viễn. Mỗi job phải được đánh giá lại source, artifact, approval và dependency sau incident.

## 23. Case study C: mở lại canary khi telemetry chưa đầy đủ

**Kịch bản giả định:** Incident do một tenant enterprise lỗi khi dùng checkout mới. Global success đã về 99,8%; dashboard per-tenant bị mất label do thay đổi instrumentation trong incident. Release Owner muốn mở canary 10% cho tất cả tenants.

### 23.1. Vì sao global SLI chưa đủ?

- Tenant T có thể vẫn lỗi nhưng tỷ trọng nhỏ.
- Mất label làm lỗi biến mất khỏi phân đoạn.
- 99,8% có thể đạt nhờ traffic chuyển khỏi tenant T.
- Synthetic test chỉ chạy ở tenant internal.
- Release mới có thể tái kích hoạt đúng nhánh code gây lỗi.

### 23.2. Quyết định hợp lý

- Giữ feature rollout cho tenant T ở trạng thái block/hold.
- Khôi phục instrumentation và kiểm tra label/sample.
- Chạy test đại diện tenant với dữ liệu giả lập phù hợp.
- Mở canary giới hạn cho cohort đã xác minh tương thích, nếu authority cho phép.
- Giữ monitoring tăng cường và stop condition.
- Chỉ mở tenant T sau khi có bằng chứng riêng về hành trình và data invariants.

### 23.3. Bài học

**Telemetry thiếu là một rủi ro readiness**, không phải lý do để giả định service khỏe. Có thể controlled release ở scope có bằng chứng, nhưng không mở rộng sang cohort chưa xác minh.

## 24. Case study D: residual transactions còn tồn nhưng cần security patch

**Kịch bản giả định:** Checkout đã restored cho giao dịch mới. Payment Operations vẫn đang đối soát 120 giao dịch UNKNOWN. Cùng lúc Security thông báo một dependency có lỗ hổng nghiêm trọng cần vá sớm.

### 24.1. Có phải chờ đối soát xong mới deploy security patch?

Không nhất thiết. Cần xác định:
- Security patch có tác động tới payment transaction state không?
- Có thay API/schema/client contract không?
- Có thể canary riêng ở service/region khác?
- Có rollback/fix-forward path?
- Patch có urgency theo Security Authority?
- Data reconciliation có bị ảnh hưởng bởi deploy?
- Có thể giữ nguyên luồng ghi/consumer trong lúc cập nhật?

Nếu patch độc lập, có thể được mở theo emergency/security release path với owner và guardrail riêng, trong khi residual transactions vẫn được đối soát. Nếu patch thay payment library hoặc transaction semantics, Data/Service Owner cần đánh giá tương tác trước.

### 24.2. Bài học

Residual work không tự động khóa mọi release, nhưng **không được bỏ qua quan hệ phụ thuộc**. Quyết định phải giải thích vì sao release không làm tăng rủi ro cho phần dữ liệu còn tồn.

## 25. Runbook: khôi phục quy trình triển khai bình thường sau incident

~~~text
RUNBOOK — Restore normal deployment after service stabilization

PURPOSE
  Resume safe deployment capability without reintroducing incident risk.

TRIGGER
  Primary user journey appears restored and Incident Command is preparing
  to hand off from emergency response to controlled operations.

1. CONFIRM INCIDENT STATE
   - Record mitigated/restored scope and remaining affected cohorts.
   - Verify user SLI, traffic, synthetic journey and business invariants.
   - Confirm dependency, database, provider, queue and capacity stability.
   - Do not use a fixed observation duration for every failure mode.

2. INVENTORY RESIDUALS
   - List pending/unknown transactions, jobs, DLQ and customer cases.
   - Assign owner, source of truth, next checkpoint and escalation.
   - Determine whether each residual item blocks a particular release scope.

3. INVENTORY EMERGENCY CHANGES
   - Capture change IDs, actor, approval, scope and current status.
   - Distinguish proposed/applied/effective/verified/reconciled.
   - Identify manual overrides, temporary flags, exceptions and access.

4. RECONCILE DESIRED AND RUNTIME STATE
   - Review Git, IaC, config service, feature flags and controller state.
   - Inspect queued/running/partial deployments and migrations.
   - Update source of truth for approved emergency fixes.
   - Review diff/plan before re-enabling reconciliation.
   - Quarantine known-bad artifacts and stale jobs.

5. RESTORE CONTROLS
   - Verify alerts, synthetic checks, dashboards and telemetry freshness.
   - Restore canary analysis, promotion/abort and rollback path.
   - Review temporary thresholds/silences and their expiry.
   - Revoke break-glass access and temporary security exceptions safely.

6. TRIAGE RELEASE BACKLOG
   - Separate security critical, incident fix, operational safety,
     business critical, routine feature, migration and stale jobs.
   - Revalidate commit, artifact digest, dependencies and approvals.
   - Cancel/rebuild/reapprove jobs whose source or scope changed.
   - Do not replay a queued deployment blindly.

7. APPLY EXIT GATES AND AUTHORITY
   - Evaluate user impact, data integrity, runtime, capacity, deployment
     safety, governance, operations and residual-risk ownership.
   - Record pass/conditional/fail/unknown for each relevant scope.
   - Obtain release/change authority decision to lift freeze in scope.

8. REOPEN GRADUALLY
   - Start with selected low-risk or validated fix changes.
   - Use canary, representative cohort, SLI/data guardrails and stop rules.
   - Increase scope only after each checkpoint passes.
   - Keep blocked services/regions/artifacts frozen as required.

9. HAND OFF AND COMMUNICATE
   - Publish allowed/blocked scope, owner, monitoring and review time.
   - Transfer residual data/customer/security work to named owners.
   - Define conditions that re-enter emergency mode.
   - Confirm receiving on-call accepts the handoff.

10. REVIEW AND LEARN
   - Preserve incident/change/release audit links.
   - Complete blameless postmortem and assign tested action items.
   - Review first resumed release and remove temporary controls only
     after their owner verifies the intended replacement.
~~~

Runbook là khung quyết định, không thay thế quy trình triển khai riêng của nền tảng. Việc mở lại pipeline, GitOps, migration, IAM hoặc data repair phải do người có thẩm quyền của loại thay đổi đó thực hiện.

### 25.1. Checklist checkpoint trước khi promote

~~~text
POST-INCIDENT RELEASE CHECKPOINT

Incident ID:
Service / environment / region:
Release / artifact / commit:
Release owner:
Change authority / approval:
Emergency changes reconciled:
Desired vs observed vs effective state:
Residual risk and owner:
Current SLI / sample / traffic:
Data invariants:
Capacity and dependency headroom:
Canary scope and exposure:
Guardrails and telemetry freshness:
Rollback / fix-forward readiness:
Stop conditions:
Expected signals:
Observation window and next checkpoint:
Decision: hold / controlled release / expand / abort
~~~

## 26. Diễn tập: gỡ freeze có phạm vi

### 26.1. Tabletop tám lượt

**Lượt 1 — Dashboard xanh:** checkout success phục hồi, nhưng traffic còn thấp. Người học kiểm tra mẫu số, synthetic và giờ cao điểm.

**Lượt 2 — Emergency config drift:** runtime retry=2, Git retry=5, GitOps đang pause. Người học hòa giải source of truth trước khi resume controller.

**Lượt 3 — Artifact lỗi trong queue:** một job queued vẫn chứa image đã quarantine. Người học giữ/block job và kiểm tra artifact digest.

**Lượt 4 — Residual payments:** 74 giao dịch UNKNOWN chưa xong. Người học xác định owner và release nào có thể tác động tới chúng.

**Lượt 5 — Alert bị mute:** alert chính vẫn silence không expiry. Người học khôi phục hoặc tạo thay thế, kiểm tra route/on-call.

**Lượt 6 — Security exception:** WAF exception tạm còn hiệu lực. Người học xác định scope, expiry và Security Owner.

**Lượt 7 — Release đầu tiên:** hotfix đã test, canary 2% đạt SLI nhưng telemetry một tenant thiếu. Người học quyết định mở scope nào và giữ scope nào.

**Lượt 8 — Stop condition:** duplicate payment tăng sau canary. Người học dừng promotion, mở lại incident và giữ audit/decision record.

### 26.2. Diễn tập kỹ thuật trong sandbox

- Tạo pipeline có stage pause và queued release.
- Giả lập emergency hotfix ngoài Git để tạo drift.
- Cho GitOps reconcile lại giá trị cũ nếu không hòa giải.
- Thêm một artifact bị quarantine vào queue.
- Tắt một alert và thêm temporary IAM permission có TTL.
- Yêu cầu học viên lập exit gates và quyết định controlled release.
- Chạy canary nhỏ với một metric stale/missing.
- Kiểm tra hệ thống có chặn promotion khi telemetry không đủ.
- Giả lập stop condition và xác nhận đường quay lại emergency mode.

Không dùng production credentials, payment thật hay destructive migration trong diễn tập.

### 26.3. Tiêu chí đạt

| Năng lực | Bằng chứng |
|---|---|
| **Restoration** | Không đồng nhất dashboard xanh với normal resume |
| **Residual ownership** | Pending work có owner và release dependencies |
| **Reconciliation** | Desired/observed/effective được hòa giải |
| **Pipeline hygiene** | Artifact/job cũ được phân loại |
| **Freeze scope** | Cho phép đúng loại change, giữ đúng vùng |
| **Guardrails** | Alert/canary/rollback có thể bắt regression |
| **Security cleanup** | Temporary access/exception có owner và expiry |
| **Release decision** | Có authority, scope, checkpoint và stop condition |
| **Handoff** | On-call nhận được trạng thái và trách nhiệm |
| **Re-entry** | Biết dừng promotion và mở lại incident khi lỗi tái diễn |

## 27. Bài tập áp dụng có lời giải

### Bài A — Dashboard xanh nhưng traffic chưa trở lại

Checkout success đạt 99,9%, nhưng request volume còn 15% mức thường ngày và không có synthetic test ngoài region A.

**Câu hỏi:** Có thể gỡ toàn bộ freeze?

**Gợi ý:** Chưa đủ. Kiểm tra mẫu số, ingress/client traffic, các region/tenant, synthetic end-to-end và nguyên nhân traffic thấp. Có thể controlled release trong scope đã xác minh, giữ freeze ở phần chưa đủ bằng chứng.

### Bài B — Runtime đã sửa, Git vẫn lỗi

Emergency config revert đã đưa retry về 2, Git vẫn retry=5, GitOps controller đang pause.

**Câu hỏi:** Trước khi resume controller cần làm gì?

**Gợi ý:** Ghi audit và effective state, cập nhật source of truth theo approval, review diff/plan, kiểm tra region/override rồi reconcile có kiểm soát. Không bật controller mù.

### Bài C — Pipeline queued chứa artifact lỗi

Job queued tham chiếu image digest đã bị quarantine sau incident.

**Câu hỏi:** Có thể resume queue theo thứ tự?

**Gợi ý:** Không. Block/cancel job đó, xác định commit/artifact, build lại từ source đã sửa, chạy test/approval và kiểm tra các job phụ thuộc.

### Bài D — Incident restored nhưng pending payments còn tồn

Giao dịch mới hoạt động đúng; 120 giao dịch UNKNOWN đang được Payment Operations đối soát.

**Câu hỏi:** Có nhất thiết giữ toàn bộ release freeze?

**Gợi ý:** Không nhất thiết. Phân tích release nào có thể tác động transaction state/provider/ledger. Giao residual work có owner và giữ freeze có phạm vi ở các migration/payment changes có liên quan.

### Bài E — WAF exception không có expiry

Một exception WAF được thêm để giảm false positive; service đã ổn định nhưng exception vẫn mở.

**Câu hỏi:** Việc cần làm?

**Gợi ý:** Security Owner đánh giá traffic/risk, scope và phương án policy lâu dài; đặt expiry/review, gỡ khi có bằng chứng thay thế. Không xóa mù khi chưa biết luồng hợp lệ phụ thuộc.

### Bài F — Alert chính bị silence

Alert checkout critical được silence trong incident, không có expiry.

**Câu hỏi:** Có thể resume deployment?

**Gợi ý:** Chưa nếu không có giám sát thay thế đủ tin cậy. Khôi phục alert hoặc thiết lập check thay thế, xác minh routing/on-call và freshness trước controlled release.

### Bài G — Hotfix đã chạy thủ công

Một node production có hotfix thủ công; image registry chưa có artifact đó.

**Câu hỏi:** Pipeline có thể deploy phiên bản chuẩn cũ?

**Gợi ý:** Không trước khi kiểm kê diff/runtime, source of truth và cách hòa giải. Rebuild artifact, review/test, xác định rollback/fix-forward và xử lý node drift.

### Bài H — Freeze cho mọi dịch vụ

Incident ở checkout; người điều phối freeze toàn bộ tổ chức, kể cả security patch ở một service độc lập.

**Câu hỏi:** Cần đánh giá gì?

**Gợi ý:** Dependency map và blast radius thực. Có thể mở exception cho security patch nếu authority và safety gate đạt; freeze nên giới hạn theo service/region/change type.

### Bài I — Release backlog có migration cũ

Một migration đã chạy một phần trong incident; pipeline còn job migration tiếp theo.

**Câu hỏi:** Có thể resume job?

**Gợi ý:** Chưa. Data Owner xác định checkpoint, schema/data observed state, lock/partial commit và khả năng tiếp tục an toàn; không replay migration mù.

### Bài J — Canary 2% pass nhưng thiếu tenant label

Global SLI tốt, telemetry per-tenant không có dữ liệu cho tenant enterprise.

**Câu hỏi:** Có thể mở rộng tất cả tenants?

**Gợi ý:** Không. Khôi phục instrumentation hoặc dùng bằng chứng thay thế được chấp nhận; chỉ mở scope đã xác minh và giữ tenant chưa đo được ở trạng thái hold.

### Bài K — Temporary IAM elevated access

Break-glass access vẫn active sau khi incident được đóng.

**Câu hỏi:** Có phải chỉ cần ghi vào postmortem?

**Gợi ý:** Không. Thu hồi theo policy ngay khi không còn cần, xác minh session/token, audit việc sử dụng và xác nhận cleanup. Giao owner nếu quyền cần tiếp tục trong một nhiệm vụ cụ thể.

### Bài L — Stable pool ở mức thấp tải

Checkout ổn định trong giờ thấp tải; giờ cao điểm dự kiến tăng gấp ba.

**Câu hỏi:** Có thể mở normal cadence ngay?

**Gợi ý:** Có thể mở có điều kiện, nhưng cần capacity/headroom evidence, autoscaling, load test/canary và stop condition. Một cửa sổ thấp tải không đủ chứng minh capacity giờ cao điểm.

### Bài M — Security patch trong lúc đối soát dữ liệu

Còn 74 giao dịch UNKNOWN; Security yêu cầu vá dependency critical. Patch không chạm schema/payment code.

**Câu hỏi:** Có nhất thiết chờ hết đối soát?

**Gợi ý:** Không nếu Data/Service Owner xác nhận độc lập và Security Authority đánh giá urgency. Deploy theo scope, canary và guardrail riêng; giữ residual reconciliation mở.

### Bài N — CI/CD job báo success

Pipeline build/deploy success nhưng 2/20 Pod chưa cập nhật image và một region chưa nhận route rule.

**Câu hỏi:** Đã sẵn sàng cho release tiếp?

**Gợi ý:** Chưa. Đối chiếu inventory expected/confirmed, partial state và actual routing. Giải quyết drift trước khi mở rộng.

### Bài O — Freeze hết hạn tự động

Change freeze có expiry 12:00; đến giờ đó G2 data integrity vẫn unknown.

**Câu hỏi:** Hệ thống có nên tự gỡ freeze?

**Gợi ý:** Không tự động nếu gate quan trọng chưa đạt. Authority/owner review và gia hạn có scope/lý do hoặc cho phép một phạm vi độc lập có bằng chứng.

### Bài P — Artifact cũ được approval từ trước incident

Release có approval trước incident nhưng commit/dependency thay đổi trong lúc freeze.

**Câu hỏi:** Approval cũ còn dùng được?

**Gợi ý:** Kiểm tra policy và tính hợp lệ theo artifact/scope. Nếu source, dependency hoặc risk thay đổi, build/test/review và approval lại khi cần.

### Bài Q — Residual task không có owner

Dashboard restored nhưng DLQ và support tickets còn tồn, chưa ai nhận.

**Câu hỏi:** Có thể đóng handover?

**Gợi ý:** Chưa. Chỉ định owner, source of truth, deadline/checkpoint và escalation. Incident có thể hạ cấp theo policy nhưng không bỏ residual work vô chủ.

### Bài R — Release đầu tiên tái kích hoạt lỗi

Controlled canary đầu tiên sau resume làm duplicate transaction tăng.

**Câu hỏi:** Phản ứng?

**Gợi ý:** Dừng promotion theo guardrail, mở lại incident/escalation, ghi artifact/change ID, bảo vệ dữ liệu và đối soát. Đánh giá exit gates/guardrail trước khi resume lại; không tiếp tục tăng rollout để xem có tự hết không.

## 28. Những sai lầm khi khôi phục quy trình deploy

| Sai lầm | Vì sao nguy hiểm | Cách làm phù hợp |
|---|---|---|
| Gỡ freeze ngay khi dashboard xanh | Traffic/data/region khác có thể chưa ổn | Exit gates theo scope và user journey |
| Mở tất cả pipeline cùng lúc | Artifact cũ, job partial và release không liên quan được kích hoạt | Triage backlog và resume từng phần |
| Bật GitOps trước khi hòa giải | Controller có thể ghi đè emergency fix | Review desired/observed/effective |
| Chạy lại mọi queued job | Job có thể stale, migration đã chạy hoặc approval hết hạn | Revalidate commit/artifact/dependency |
| Xóa toàn bộ manual override | Một số override là mitigation/security control còn cần | Owner/expiry và plan reconcile |
| Giữ mọi freeze vô thời hạn | Chậm security fix và làm backlog rủi ro hơn | Scoped hold, review/expiry |
| Mở rộng canary chỉ vì 2% pass | Cohort/tenant/traffic không đại diện | Exposure và SLI theo nhóm |
| Bỏ qua residual transactions | Dữ liệu vẫn sai dù giao dịch mới tốt | Handover với owner/reconciliation |
| Để alert silence tồn tại | Incident tái phát không được phát hiện | Restore/replace alert, verify paging |
| Không thu hồi break-glass | Quyền cao tồn tại sau nhu cầu | TTL, revoke và audit |
| Deploy hotfix thủ công lần nữa | Tạo drift và khó truy vết | Hòa giải source of truth/artifact |
| Công bố “normal resumed” quá rộng | Các nhóm hiểu nhầm scope/ngoại lệ | Thông báo allowed/blocked cụ thể |
| Gọi hypercare là permanent | Giám sát tăng cường không có owner/expiry | Thời hạn, exit criteria, handoff |
| Đóng incident đồng nghĩa đóng residual work | Giao dịch/support/data chưa xử lý | Tách incident state và residual register |

## 29. Postmortem: làm cho lần mở lại tiếp theo an toàn hơn

Postmortem sau incident cần xem xét cả **nguyên nhân sự cố** và **cách tổ chức trở lại vận hành**. Việc gỡ freeze quá sớm hoặc quá chậm thường phản ánh lỗ hổng trong ownership, source-of-truth, release tooling và tiêu chí readiness.

### 29.1. Câu hỏi học hỏi

- Ai xác nhận user journey restored và bằng chứng theo scope nào?
- Có metric/tenant/region nào chưa đo được khi ra quyết định?
- Emergency changes đã được kiểm kê đầy đủ không?
- Manual state nào chưa hòa giải vào Git/IaC/config source?
- Pipeline có queued/partial jobs nào bị bỏ sót?
- Artifact lỗi đã được quarantine ở mọi promotion path?
- Release backlog có được phân loại theo risk/dependency không?
- Approval có stale sau khi commit/artifact thay đổi?
- Canary guardrail có phát hiện missing telemetry và data regressions?
- Alert/silence/threshold tạm thời có được review?
- Temporary IAM/WAF/secret exceptions có được thu hồi?
- Residual data/customer issues có owner và checkpoint?
- Handover có người nhận và có đủ quyền?
- Có thể gỡ freeze theo scope sớm hơn mà vẫn giữ service bị ảnh hưởng ở trạng thái an toàn?
- Có release nào bị trì hoãn không cần thiết do freeze quá rộng?
- Bài diễn tập nào chứng minh quy trình mới hoạt động?

### 29.2. Action items có phép kiểm chứng

| Lỗ hổng | Cải tiến | Owner theo vai trò | Bằng chứng hoàn thành |
|---|---|---|---|
| Không có exit gates | Chuẩn hóa readiness criteria theo service | Incident Process Owner | Tabletop phân loại pass/conditional/fail đúng |
| Emergency drift | Reconcile workflow và runtime inventory | Platform/GitOps Owner | Drill controller không ghi đè fix |
| Pipeline queued stale | Artifact/commit validation khi resume | Release Owner | Test job quarantine không được promotion |
| Freeze quá rộng | Scoped change hold với expiry/review | Change Authority | Diễn tập mở service độc lập, giữ service rủi ro |
| Canary guardrail yếu | Business SLI + missing telemetry gate | SRE/Observability | Canary không pass khi sample/labels thiếu |
| Rollback path cũ | Compatibility/rollback test sau migration | Service/Data Owner | Drill rollback không làm sai dữ liệu |
| Alert silence bị quên | Silence owner/expiry inventory | Observability Owner | Audit tìm được và gỡ silence quá hạn |
| Break-glass còn mở | TTL/revoke automation và audit alert | IAM/Security Owner | Drill access tự hết và được xác minh |
| Residual handoff thiếu owner | Residual register và acceptance | Service/Business Owner | Mỗi pending item có owner/checkpoint |
| Release backlog chưa triage | Backlog classification và stale approval check | Release Manager | Queue review có quyết định từng nhóm |
| Không theo dõi release đầu | Post-resume hypercare plan | SRE/Service Owner | Drill có stop/re-entry condition |
| Học hỏi không đo | Diễn tập exit emergency mode định kỳ | Training/Incident Owner | Kết quả drill và action closure có evidence |

Action item cần owner, priority, due date và test. **Cập nhật tài liệu không đủ nếu đội vẫn không thể phát hiện artifact stale, drift hoặc alert silence khi diễn tập.**

### 29.3. Blameless nhưng có accountability

Không nên kết luận “release manager quên bật lại pipeline” nếu không có inventory, owner và reminder. Cần hỏi:
- Ai sở hữu việc gỡ freeze?
- Hệ thống có hiển thị freeze scope/expiry không?
- Quyền resume có bị phân tán?
- Pipeline có kiểm tra guardrails trước khi mở?
- Có residual risk khiến việc giữ freeze là hợp lý?

Blameless không bỏ qua trách nhiệm; nó làm rõ **trách nhiệm được giao, điều kiện làm việc và cơ chế bảo vệ** để tránh lặp lại.

## 30. Checklist cuối: normal deployment resumed có đúng phạm vi?

- [ ] **Incident state:** Mitigated/restored theo scope nào, có phân đoạn user journey?
- [ ] **Observation:** SLI, traffic, sample, synthetic và dependency đã đủ đại diện?
- [ ] **Data:** Pending/unknown/duplicate/migration có owner và checkpoint?
- [ ] **Emergency changes:** Inventory đầy đủ, trạng thái proposed/applied/effective/verified?
- [ ] **Source of truth:** Git/IaC/config/flags đã hòa giải; drift có owner/expiry?
- [ ] **Runtime:** Desired/observed/effective state và inventory đã đối chiếu?
- [ ] **Pipeline:** Queued/running/partial jobs được phân loại; stale artifact bị block?
- [ ] **Backlog:** Security, incident fix, operational safety, routine và migration được ưu tiên?
- [ ] **Freeze:** Scope, ngoại lệ, authority, expiry/review và điều kiện gỡ rõ?
- [ ] **Guardrails:** SLI, data invariant, sample, telemetry freshness, pause/abort hoạt động?
- [ ] **Rollback:** Artifact, schema, event, session và side effects có đường an toàn?
- [ ] **Artifact:** Commit/digest/provenance và test hợp lệ?
- [ ] **Monitoring:** Alert/silence/threshold/dashboard/synthetic được khôi phục hoặc thay thế?
- [ ] **Security:** Break-glass, IAM/WAF exception, secret và session tạm đã được xử lý?
- [ ] **Capacity:** Stable/dependency headroom đủ cho rollout mới?
- [ ] **Authority:** Người có quyền phê duyệt gỡ freeze theo đúng scope?
- [ ] **Canary:** Exposure, cohort, rollout stage, expected signal và stop condition rõ?
- [ ] **Handover:** On-call/support nhận residual risks và runbook?
- [ ] **Communication:** Allowed/blocked scopes, owner, checkpoint và re-entry condition đã thông báo?
- [ ] **Hypercare:** Owner, thời hạn và exit criteria có rõ?
- [ ] **Postmortem:** Action items có owner, due date và phép kiểm chứng?

Năm câu hỏi trước khi thông báo mở lại bình thường:

> **Dịch vụ đã restored trong những hành trình, vùng và nhóm người dùng nào?**  
> **Các emergency change, manual override và controller đã được hòa giải về source of truth chưa?**  
> **Pipeline và release backlog có artifact/job stale hoặc migration đang chạy dở không?**  
> **Guardrail, rollback, on-call, alerting và quyền phê duyệt đã sẵn sàng cho release mới chưa?**  
> **Phần nào vẫn bị giữ, ai sở hữu residual work và điều kiện nào khiến đội quay lại emergency mode?**

## 31. Kết luận thực hành

Khôi phục quy trình triển khai bình thường sau incident là một phần của quá trình phục hồi dịch vụ. Nó cần xác nhận tác động người dùng, tính đúng dữ liệu và trạng thái runtime; hòa giải emergency changes; kiểm tra pipeline/backlog; khôi phục monitoring, guardrails, rollback và quyền; sau đó gỡ freeze theo phạm vi có thẩm quyền.

Một đội trưởng thành không coi **dashboard xanh** là tín hiệu duy nhất để bật lại CI/CD, cũng không giữ freeze vô hạn để tránh mọi rủi ro. Đội sử dụng exit gates, change inventory, source-of-truth reconciliation, release triage và staged rollout để trở lại nhịp triển khai bền vững. Những residual transactions, security exceptions, alert silences và manual overrides đều có owner cùng thời hạn rõ.

Khi một release đầu tiên sau incident được triển khai, tiếp tục quan sát SLI, traffic, dữ liệu và dependency theo guardrail. Nếu stop condition xuất hiện, dừng promotion và quay lại quy trình incident theo quyền. Sau đó, postmortem phải biến bài học thành tooling, runbook, quyền được ủy quyền và diễn tập có thể kiểm chứng.

**Normal deployment resumed không có nghĩa mọi thứ đã trở về như trước incident. Nó có nghĩa tổ chức đã chứng minh đủ điều kiện để thay đổi trở lại trong một phạm vi cụ thể, có khả năng quan sát, dừng và phục hồi khi cần.**

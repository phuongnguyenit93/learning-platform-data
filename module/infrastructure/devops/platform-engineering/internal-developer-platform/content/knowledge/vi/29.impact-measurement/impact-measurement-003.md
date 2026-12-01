# Đo thời gian tiếp nhận thành viên mới và tạo dịch vụ đầu tiên

Một developer vừa gia nhập team Rentals. Tài khoản công ty đã tồn tại, nhưng người đó chưa được thêm vào đúng nhóm, chưa nhìn thấy service catalog của team, chưa có quyền dùng template và chưa biết ai sở hữu golden path. Ba ngày sau, quyền truy cập portal mới hoạt động. Một ngày nữa trôi qua để tìm template phù hợp; repository được tạo trong vài phút, nhưng CI bootstrap lỗi vì thiếu secret binding. Sau một tuần, developer mới deploy được service mẫu lên môi trường development và chạy smoke test thành công.

Nếu chỉ đo từ lúc bấm “Create service” đến khi repository xuất hiện, platform có thể báo 90 giây. Nhưng developer đã mất nhiều ngày để có thể tự tạo và sử dụng dịch vụ đầu tiên. Để hiểu trải nghiệm onboarding, cần nhìn cả hành trình từ khi thành viên đủ điều kiện tham gia team, có quyền truy cập, hiểu lộ trình, tạo service và đạt kết quả đầu tiên có thể sử dụng.

Bài này tập trung vào **đo thời gian tiếp nhận thành viên mới và tạo dịch vụ đầu tiên** trong Internal Developer Platform (IDP). Hai kết quả cần được đo riêng nhưng liên kết với nhau:

- **Member onboarding time:** thời gian từ mốc thành viên bắt đầu thuộc phạm vi onboarding tới khi họ có thể truy cập và thực hiện những tác vụ nền tảng cần thiết trong vai trò được giao.
- **Time to first service:** thời gian từ lúc bắt đầu nhu cầu tạo service đầu tiên tới khi service đạt tiêu chí hoàn thành đã định nghĩa, ví dụ repository, catalog ownership và CI bootstrap hợp lệ.
- **Time to first usable service:** nếu mục tiêu là developer có thể chạy hoặc deploy service, đo tiếp tới khi workload được provision/deploy và verification đạt.

Một **Internal Developer Platform** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** khám phá service catalog, template, self-service API, guardrail, vận hành nền tảng và cách đo trải nghiệm nhà phát triển. Bài thuộc chương **Đo hiệu quả**, hướng dẫn định nghĩa mốc thời gian, instrument các bước, phân tích cohort và cải thiện trải nghiệm onboarding.

Các event, metric, schema và số liệu dưới đây là ví dụ kiến trúc. Mỗi tổ chức cần điều chỉnh theo quy trình identity, HR/team directory, quyền truy cập và service lifecycle của mình.

> **Nguyên tắc:** Không gộp “đã có tài khoản”, “đã vào được portal”, “đã tạo repository” và “đã có service dùng được” thành một trạng thái onboarding duy nhất. Mỗi milestone cần một contract, nguồn xác nhận và đồng hồ riêng; metric tổng hợp phải chỉ rõ start/end và nhóm thành viên đủ điều kiện.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt member onboarding, access readiness, first-service creation và first usable service.
2. Định nghĩa start/end events cho từng đồng hồ thời gian.
3. Xây dựng onboarding journey từ team membership tới first value.
4. Xác định eligible population, cohort và cách xử lý transfer/rehire/existing account.
5. Đo time-to-access, time-to-first-service và time-to-first-deploy riêng biệt.
6. Phân rã thời gian theo identity, access, learning, template, provisioning, CI và verification.
7. Thiết kế funnel, milestone, stage timing và completion criteria.
8. Xử lý pending, blocked, failed, cancelled, abandoned và censored journeys.
9. Thiết kế event taxonomy, schema, correlation IDs và authoritative sources.
10. Phân tích median, p75, p90, tail latency và cohort theo persona/team/service class.
11. Thiết lập SLO/targets cho onboarding và first-service journey.
12. Bảo vệ quyền riêng tư, không biến analytics thành bảng xếp hạng cá nhân.
13. Xác định bottleneck và ưu tiên cải tiến theo tác động tới developer.
14. Thiết kế dashboard, runbooks và metric governance.
15. Đánh giá thay đổi onboarding bằng cohort/experiment và guardrail metrics.

## 2. Ba kết quả cần đo riêng

Onboarding không phải một thao tác duy nhất. Một thành viên có thể hoàn tất identity provisioning nhưng chưa thể làm việc với platform; có thể truy cập portal nhưng chưa tạo service; có thể tạo repository nhưng chưa có pipeline hoặc môi trường để chạy ứng dụng.

| Kết quả | Câu hỏi | End condition ví dụ |
| --- | --- | --- |
| **Access ready** | Thành viên có thể truy cập những công cụ cần thiết cho vai trò không? | SSO/role/team scope hợp lệ, portal và catalog truy cập được |
| **Onboarding ready** | Thành viên đã sẵn sàng thực hiện tác vụ platform cơ bản chưa? | Access ready + hiểu golden path + biết owner/support route |
| **First service created** | Thành viên đã tạo service đầu tiên theo chuẩn chưa? | Repo, catalog entry, owner metadata và bootstrap checks hợp lệ |
| **First service usable** | Thành viên có thể chạy/deploy service đầu tiên không? | Environment/resource, deployment và smoke/health verification đạt |
| **Independent first success** | Thành viên tự hoàn thành journey trong phạm vi quyền được cấp chưa? | Journey hoàn tất qua self-service, không có thao tác hộ ngoài quy trình |

### 2.1. Không dừng onboarding ở tài khoản

Tài khoản active chỉ chứng minh identity tồn tại. Nó không chứng minh user thuộc đúng team, có quyền vào catalog, thấy template phù hợp hoặc có thể dùng self-service API.

### 2.2. Không dừng first service ở repository

Repository được tạo có thể thiếu owner, CI, policy checks, secrets binding hoặc deploy configuration. Nếu mục tiêu là tạo một service có thể tiếp tục phát triển, phải nêu các điều kiện cần đạt.

### 2.3. Tách first created khỏi first usable

Có thể cần hai metric:
- **Time to first service created:** đo scaffold và metadata.
- **Time to first usable service:** đo thêm resource, deploy và verification.

Sự tách này giúp xác định platform đang nhanh ở bước tạo code nhưng chậm ở bước làm cho service hoạt động.

## 3. Mô hình hành trình thành viên mới

Một journey tham khảo:

~~~mermaid
flowchart TD
    MEMBER["Team membership effective"] --> ID["Identity and group provisioning"]
    ID --> ACCESS["Portal / catalog access verified"]
    ACCESS --> ORIENT["Role guidance and golden path discovery"]
    ORIENT --> TEMPLATE["Choose service template"]
    TEMPLATE --> REQUEST["Submit first service request"]
    REQUEST --> REPO["Repository created"]
    REPO --> CATALOG["Catalog owner and metadata valid"]
    CATALOG --> CI["CI / policy bootstrap ready"]
    CI --> ENV["Development resource/environment ready"]
    ENV --> DEPLOY["First deployment"]
    DEPLOY --> VERIFY["Smoke / health verification"]
    VERIFY --> VALUE["First usable service"]
~~~

Không phải mọi role cần toàn bộ bước. Một SRE có thể cần catalog, observability và operational access; một application developer có thể cần template, CI và development environment. Journey phải được chọn theo persona/role và nhiệm vụ.

### 3.1. Một số milestone có thể chạy song song

Identity group assignment và laptop setup có thể diễn ra song song; repository scaffold có thể bắt đầu trước khi database được cấp. Khi phân tích end-to-end duration, dùng wall-clock và critical path, không cộng duration của các bước song song.

### 3.2. Onboarding có thể tiếp diễn sau first service

First service không có nghĩa developer đã thành thạo toàn bộ IDP. Onboarding có thể có các capability milestones khác: deploy staging, request production approval, setup observability, rollback và incident workflow. Đừng kéo tất cả vào một end event duy nhất.

## 4. Định nghĩa start event cho member onboarding

Mốc bắt đầu quyết định thời gian được tính. Có nhiều lựa chọn hợp lệ, tùy câu hỏi:

| Start event | Dùng khi muốn đo | Hạn chế |
| --- | --- | --- |
| Employment/contract start | Trải nghiệm từ ngày bắt đầu làm việc | Nhiều yếu tố ngoài IDP |
| Team membership effective | Thời điểm thành viên thuộc team có nhu cầu dùng IDP | Cần nguồn directory đáng tin |
| Onboarding task created | Quy trình onboarding được mở | Có thể tạo muộn so với membership |
| Access request submitted | Thời gian xử lý yêu cầu quyền | Bỏ qua thời gian trước khi request |
| First portal visit | Trải nghiệm từ lần đầu mở IDP | Không đo thời gian chờ cấp quyền trước đó |
| First onboarding action | Từ lúc developer chủ động bắt đầu | Không phản ánh readiness trước hành động |

### 4.1. Khuyến nghị: đo hai đồng hồ onboarding

Để tránh đổ mọi delay vào IDP, đo:
1. **Membership-to-access-ready:** từ khi membership có hiệu lực tới khi các quyền nền tảng cần thiết hoạt động.
2. **Onboarding-start-to-ready:** từ lúc member/onboarding journey bắt đầu tới khi đạt onboarding-ready contract.

Nếu access request được tạo trễ, hai metric sẽ cho thấy khoảng chờ nằm trước hay trong workflow.

### 4.2. Không dùng first login làm start duy nhất

Nếu user phải chờ ba ngày mới có quyền login, first-login-to-ready sẽ báo gần bằng không. Đó là metric hữu ích cho thời gian làm quen sau đăng nhập, nhưng không đại diện tổng thời gian onboarding.

### 4.3. Effective time và recorded time

Team directory có thể ghi membership hôm nay nhưng effective date là ngày trước đó. Lưu:
- <code>effectiveAt</code>: membership có hiệu lực.
- <code>recordedAt</code>: hệ thống ghi nhận thay đổi.
- <code>ingestedAt</code>: analytics nhận event.

Chọn mốc nào cho metric và giải thích rõ. Không dùng timestamp ghi nhận muộn thay cho effective time nếu đang đo trải nghiệm thực.

### 4.4. Start theo persona

Một intern, contractor, transfer và senior hire có thể có quy trình khác nhau. Ghi cohort/persona cần thiết, nhưng không thu thập thông tin cá nhân nhạy cảm không phục vụ phân tích.

## 5. Định nghĩa end event cho onboarding-ready

Onboarding-ready là một contract có thể kiểm chứng, không phải “đã xem tài liệu”.

Một end condition có thể gồm:
- Identity provider xác nhận principal active.
- Thành viên nằm trong team/group phù hợp.
- Portal đăng nhập được.
- Service catalog scope đúng và có thể đọc.
- Template/capability cần thiết được hiển thị.
- Self-service API trả lời theo permission đã cấp.
- Developer biết cách tìm owner/support route.
- Có hướng dẫn golden path theo role.
- Các prerequisite bắt buộc cho tác vụ đầu tiên đã đạt.

### 5.1. Readiness theo role

| Persona | Onboarding-ready contract gợi ý |
| --- | --- |
| Application developer | Portal/catalog access, template phù hợp, repo/CI path và support route |
| Service owner | Component ownership, lifecycle metadata, deployment path và health expectations |
| SRE/operator | Operational catalog, runbooks, observability và scoped operational access |
| Platform engineer | Platform docs, non-production sandbox, API/tooling access và change governance |
| Approver | Approval queue, policy semantics, scope/SoD và audit guidance |

Không bắt mọi persona có quyền production để được coi là onboarding-ready.

### 5.2. Tài liệu đã đọc không đồng nghĩa sẵn sàng

Có thể đo documentation engagement, nhưng end condition nên xác nhận khả năng thực hiện một tác vụ hoặc access contract. Đừng buộc developer xem hết video nếu họ đã hoàn thành đúng nhiệm vụ bằng cách khác.

### 5.3. Có thể dùng readiness checklist theo capability

Một checklist giúp platform hiển thị bước nào thiếu, ai sở hữu và next action. Mỗi item cần source/status, không chỉ checkbox do user tự đánh dấu.

## 6. Định nghĩa first-service journey

First-service journey bắt đầu khi developer có intent hợp lệ để tạo service đầu tiên trong scope. Journey có thể gồm:

1. Khám phá catalog và chọn service type.
2. Chọn template/golden path.
3. Cung cấp tên, owner, runtime và dependency metadata.
4. Validation và policy checks.
5. Repository được tạo từ template.
6. Catalog component được đăng ký.
7. Ownership/support metadata được xác nhận.
8. CI workflow và required checks được bootstrap.
9. Development configuration/resources được tạo nếu cần.
10. Developer truy cập repository và chạy bước xác minh đầu tiên.

### 6.1. First-service-created contract

Ví dụ:
- Repository tồn tại và user/team có quyền truy cập.
- Component ID canonical được tạo.
- Owner/team/support metadata hợp lệ.
- Template version được ghi.
- CI bootstrap workflow được cấu hình và validation pass.
- Required security/policy files hiện diện.
- Service xuất hiện trong catalog với links đúng.

### 6.2. First-usable-service contract

Nếu mục tiêu là service chạy được, thêm:
- Development resource/environment Ready.
- Workload identity/network/secrets bindings đúng.
- Build artifact được tạo.
- Deploy vào target được phép.
- Observed revision khớp desired revision.
- Smoke/health check đạt.
- Developer nhận được connection/run instructions.

### 6.3. Không mặc định cần production deploy

First usable service thường có thể được xác nhận ở development/staging. Production access là capability riêng theo role/risk. Không kéo approval production vào mẫu số onboarding của mọi developer.

## 7. Các đồng hồ thời gian cần theo dõi

Một metric tổng có thể che nhiều loại delay. Nên tách:

| Metric | Start | End |
| --- | --- | --- |
| Membership-to-access-ready | Team membership effective | Required portal/API access verified |
| Access request lead time | Access request accepted | Required permissions effective |
| Onboarding-ready time | Onboarding journey start | Role-specific onboarding contract passed |
| Time to first service request | Membership/onboarding start | First valid create-service request |
| First service creation time | First valid service request | Service-created contract passed |
| First usable service time | First valid service request | Usable-service contract passed |
| Membership-to-first-service | Membership effective | First service-created |
| Membership-to-first-usable-service | Membership effective | First service usable |
| First deploy time | First service request or service-created | First deployment health verified |

### 7.1. Chọn primary metric

Một nhóm sản phẩm có thể chọn:
- Primary onboarding: membership-to-onboarding-ready p90.
- Primary first-service: first valid request-to-service-created p90.
- Outcome metric: membership-to-first-usable-service p90.

Các diagnostic metrics giải thích sự thay đổi. Đừng gộp mọi thứ thành một “onboarding duration” không có semantics.

### 7.2. Đo cả pre-request friction

Nếu developer mất hai ngày để tìm đúng template trước khi gửi request, request-to-service-created không phản ánh discovery friction. Có thể đo onboarding-start-to-first-valid-request riêng.

### 7.3. Đo assisted và self-service separately

Nếu platform operator tạo repository hộ, service có thể hoàn tất nhanh nhưng developer chưa tự phục vụ. Ghi assisted journey và phân tích TTFS self-service riêng.

## 8. Funnel: tìm bước onboarding và first service bị mắc

### 8.1. Member onboarding funnel

~~~mermaid
flowchart TD
    M["Membership effective"] --> I["Identity active"]
    I --> G["Correct team/group assigned"]
    G --> P["Portal access verified"]
    P --> C["Catalog and template visible"]
    C --> O["Role guidance completed"]
    O --> R["Onboarding ready"]
    I --> B1["Identity/group blocked"]
    P --> B2["Permission denied"]
~~~

### 8.2. First-service funnel

~~~mermaid
flowchart TD
    START["First service intent"] --> DISCOVER["Template discovered"]
    DISCOVER --> SELECT["Template selected"]
    SELECT --> VALIDATE["Inputs and policy valid"]
    VALIDATE --> CREATE["Repository created"]
    CREATE --> CATALOG["Catalog metadata valid"]
    CATALOG --> CI["CI bootstrap verified"]
    CI --> DEV["Developer access verified"]
    DEV --> DONE["First service created"]
    DONE --> DEPLOY["First dev deployment"]
    DEPLOY --> HEALTH["Smoke / health check"]
    HEALTH --> USABLE["First service usable"]
~~~

### 8.3. Conversion theo từng bước

\[
\text{Step conversion}_i =
\frac{\text{Unique journeys reaching step } i+1}
{\text{Unique journeys reaching step } i} \times 100\%
\]

\[
\text{First-service completion rate} =
\frac{\text{Eligible first-service journeys completed}}
{\text{Eligible first-service journeys started}} \times 100\%
\]

Denominator cần được xác định rõ: member cohort, onboarding starts hay first-service requests. Những funnel khác nhau trả lời câu hỏi khác nhau.

### 8.4. Optional steps và role-specific branches

Một service không cần database; một developer chỉ cần catalog read access; một role có thể cần approval training. Bước không áp dụng phải được đánh dấu <code>NotApplicable</code>, không tính là failure.

### 8.5. Funnel không thay root-cause analysis

Funnel cho biết điểm rơi. Cần reason code, timestamps, interviews và support data để biết nguyên nhân là permission mapping, template mismatch, CI failure hay hướng dẫn không rõ.

## 9. Phân rã thời gian theo stage

Một first-service journey có thể phân rã:

\[
T_{\text{first-service}} =
T_{\text{discovery}} + T_{\text{input}} + T_{\text{validation}} +
T_{\text{repository}} + T_{\text{catalog}} + T_{\text{CI}} +
T_{\text{access}} + T_{\text{verification}}
\]

Đây là mô hình khi stage tuần tự. Nếu một số stage chạy song song, end-to-end wall-clock được quyết định bởi critical path.

| Stage | Nội dung | Owner thường gặp |
| --- | --- | --- |
| Identity/group | Account, team membership, group sync | Identity/IAM |
| Portal access | SSO, role, tenant scope | IDP/IAM |
| Discovery | Catalog, docs, template discovery | Developer Experience |
| Template selection | Chọn đúng service archetype | Service/platform owner |
| Validation | Input/schema/policy checks | Template/IDP service |
| Repository creation | Repo, permissions, bootstrap | SCM integration |
| Catalog registration | Component ID, owner, metadata | Catalog service |
| CI bootstrap | Workflow, runner, checks, secrets refs | CI/platform delivery |
| Resource provisioning | DB/queue/storage/environment | Provisioning platform |
| First deployment | Build, release, controller sync | CI/CD/GitOps |
| Verification | Smoke, health, access check | Service/runtime owner |
| Handoff | Links, docs, support route | Portal/Developer Experience |

### 9.1. Queue time và processing time

Repository có thể tạo trong 20 giây nhưng chờ worker 12 phút. Tách:
- Queue/scheduler wait.
- Actual processing.
- External API wait.
- Retry/rework.
- User input/approval wait.

### 9.2. Stage ownership không đồng nghĩa blame

Gắn owner để tìm nhóm có thể cải thiện. Một stage chậm do dependency ngoài quyền kiểm soát của owner vẫn cần được ghi đúng và escalated theo contract.

### 9.3. Parallel stage và critical path

Identity group sync và docs access có thể song song. CI bootstrap có thể chạy song song với catalog metadata validation nếu repository ID đã có. Dùng span/dependency graph để tính critical path, không cộng durations song song.

## 10. Activation: khi nào thành viên mới nhận giá trị đầu tiên?

Activation là first-value milestone. Với IDP, activation cần được chọn theo persona.

| Persona | First-value event gợi ý |
| --- | --- |
| Developer | First service-created hoặc first usable service |
| Service owner | Component ownership/catalog/operational metadata hợp lệ |
| SRE | Tìm đúng service owner/runbook và thực hiện một operational task |
| Platform engineer | Tạo hoặc thay đổi platform resource trong sandbox qua API |
| Approver | Xử lý một approval request theo scope/policy đúng |

### 10.1. Activation rate

\[
\text{Activation rate} =
\frac{\text{New eligible members reaching first value within window}}
{\text{New eligible members with a complete observation window}}
\times 100\%
\]

Người mới onboard chưa đủ thời gian theo activation window cần được đánh dấu incomplete/censored.

### 10.2. Time to first value

Có thể đo membership-to-first-value và onboarding-start-to-first-value. Chúng trả lời khác nhau:
- Membership-to-first-value cho thấy toàn bộ delay từ khi thuộc team.
- Journey-start-to-first-value cho thấy platform workflow sau khi user bắt đầu.

### 10.3. Activation không đồng nghĩa proficiency

Một developer tạo service đầu tiên thành công chưa chắc đã biết vận hành, rollback hay xử lý incident. Đo các capability milestones khác nếu chúng thuộc mục tiêu onboarding.

## 11. Cohort và eligible population

### 11.1. Ai thuộc cohort new member?

Cần quy định:
- Người mới gia nhập tổ chức.
- Người chuyển team nhưng đã có account.
- Contractor/vendor được cấp quyền.
- Người quay lại sau thời gian nghỉ.
- Người đổi role từ non-engineering sang engineering.
- Existing developer bắt đầu dùng IDP lần đầu.

Không trộn các nhóm này nếu quy trình và baseline khác nhau.

### 11.2. Effective-dated eligibility

Lưu:
- membership effective date.
- role/capability eligibility date.
- access grant date.
- onboarding journey start.
- first value date.

Team membership không nhất thiết đồng nghĩa đủ điều kiện dùng mọi capability. Một developer chưa được cấp quyền production vẫn có thể eligible cho service creation.

### 11.3. Denominator

Ví dụ:
\[
\text{First-service activation rate} =
\frac{\text{Eligible new developers with first service completed}}
{\text{Eligible new developers}}
\times 100\%
\]

Không đưa bot identities, non-developer personas hoặc người không có use case tạo service vào mẫu số nếu metric định nghĩa cho application developers.

### 11.4. Exclusions công khai

Nếu loại transfer/rejoin hoặc người chưa đủ observation window, ghi rule và số lượng. Không loại những người có onboarding lâu để làm p90 đẹp hơn.

## 12. Segmentation: so sánh đúng nhóm

Các dimension hữu ích:

| Dimension | Vì sao cần |
| --- | --- |
| New hire / transfer / rehire | Access và orientation khác nhau |
| Persona/role | Required capabilities khác nhau |
| Team maturity | Team mới có thể chưa có golden path owner |
| Team/platform ownership | Tìm stage owner và dependency |
| Service class | API, worker, batch, stateful có scaffold khác nhau |
| Template/version | Phát hiện template gây rework |
| Region/tenant | Identity/provider latency khác nhau |
| Platform version | Đánh giá cải tiến release |
| Access path | Standard role, elevated/JIT, contractor |
| Assisted/self-service | Đo independence |
| Environment | Development/staging/production |
| Journey outcome | Completed, blocked, failed, pending, unknown |

### 12.1. Không xếp hạng cá nhân

Mục tiêu là cải thiện quy trình onboarding và platform, không chấm điểm tốc độ của từng developer. Dashboard mặc định aggregate theo cohort/team đủ lớn.

### 12.2. Team size và sample size

Team nhỏ có thể có p90 biến động lớn. Hiển thị volume và khoảng tin cậy/uncertainty; tránh kết luận từ một vài trường hợp.

### 12.3. Workload mix

Một tháng có nhiều service API đơn giản có thể làm TTFS giảm dù template stateful không cải thiện. Phân tầng theo service class và complexity.

## 13. Pending, blocked, failed và censored onboarding

Không phải mọi hành trình chưa hoàn tất đều là failure.

| State | Ví dụ | Cách đo |
| --- | --- | --- |
| Pending | Chờ group sync hoặc CI bootstrap | Pending age |
| Blocked | Thiếu approval hoặc permission | Blocked duration/reason |
| Failed | Repo creation/CI job terminal failure | Time-to-failure và retry |
| Cancelled | User không còn nhu cầu | Cancellation reason |
| Abandoned | Không có tiến triển sau timeout và reconciliation | Abandonment rate |
| Unknown | Event/source không xác định | Reconcile, không gán success/fail |
| NotApplicable | Bước không cần cho role/service | Không tính fail |
| Completed | Contract đạt | Duration hoàn chỉnh |
| Right-censored | Chưa kết thúc tại thời điểm snapshot | Giữ elapsed age, không bỏ mẫu |

### 13.1. Censoring

Một member onboard hôm qua và chưa tạo service chưa thể bị kết luận không activation nếu window là 30 ngày. Họ là cohort chưa đủ observation. Báo tỷ lệ matured cohort riêng.

### 13.2. Pending không được biến mất

Một developer chờ quyền ba ngày vẫn là một journey đang mở. Dashboard cần pending count/age và stage owner.

### 13.3. Abandonment cần bằng chứng

Không có event mới có thể do telemetry mất. Chỉ đánh abandoned sau timeout đã công bố và reconciliation từ nguồn domain.

### 13.4. Blocked không luôn là platform defect

Production permission bị từ chối có thể đúng policy. Nhưng nếu developer đang tạo service development mà group mapping sai, đó là access/onboarding friction. Reason code phải phân biệt.

## 14. Time-to-first-service và first usable service

Hai metric thường được dùng:

\[
TTFS_{\text{created}} =
t_{\text{first service created}} - t_{\text{first valid create request}}
\]

\[
TTFS_{\text{usable}} =
t_{\text{first service usable}} - t_{\text{first valid create request}}
\]

Có thể bổ sung:
\[
T_{\text{membership-to-first-service}} =
t_{\text{first service created}} - t_{\text{membership effective}}
\]

### 14.1. Ví dụ

Một member được thêm vào team lúc 09:00 ngày thứ Hai:
- Identity/group ready: thứ Hai 10:00.
- Portal access verified: thứ Hai 10:30.
- Onboarding-ready: thứ Hai 11:00.
- First valid service request: thứ Ba 09:00.
- Repository/catalog/CI ready: thứ Ba 09:08.
- First dev deploy healthy: thứ Ba 09:25.

Kết quả:
- Membership-to-access-ready: 90 phút.
- Membership-to-onboarding-ready: 120 phút.
- First-service creation: 8 phút.
- First usable service: 25 phút từ request.
- Membership-to-first usable service: 24 giờ 25 phút.

Không thể nói platform mất 8 phút hoặc 24 giờ mà không ghi rõ metric nào.

### 14.2. Tách time-to-request khỏi request-to-created

Nếu developer mất một ngày tìm template, đó là discovery/decision delay. Nếu repository tạo trong 8 phút, đó là execution duration. Cả hai đều quan trọng.

### 14.3. First service phải thực sự là first

Dùng canonical member/service ownership và event history để tránh tính một service đã được platform engineer tạo hộ trước khi member gia nhập. Có thể phân biệt first service for member, first service for team và first service through IDP.

### 14.4. Reuse service có thể là outcome hợp lệ

Một developer mới có thể tham gia team và tiếp tục một service hiện có thay vì tạo service mới. Với họ, first-service creation không phải activation phù hợp. Chọn first-value task theo persona và nhiệm vụ thực tế.

## 15. Event taxonomy cho onboarding và first service

Event nên phản ánh lifecycle:

| Domain | Event examples |
| --- | --- |
| Membership | team.membership.effective, team.membership.ended |
| Identity | identity.provision.requested, identity.provision.ready |
| Access | access.grant.requested, access.grant.effective, portal.access.verified |
| Onboarding | onboarding.started, onboarding.milestone.completed, onboarding.ready |
| Discovery | catalog.discovered, template.viewed, template.selected |
| Service creation | service.create.requested, service.repository.created, service.catalog.registered, service.create.completed |
| CI/bootstrap | ci.bootstrap.started, ci.bootstrap.ready, ci.bootstrap.failed |
| Provisioning | resource.provision.started, resource.provision.ready, resource.access.verified |
| Delivery | deployment.requested, deployment.rollout.ready, service.smoke.verified |
| Support | onboarding.support.requested, manual.assistance.started, manual.assistance.completed |

### 15.1. Domain event và UI event

<code>template.card.clicked</code> là interaction; <code>template.selected</code> là domain intent; <code>service.create.completed</code> là kết quả. Dùng UI events để tìm discovery friction, domain events để tính milestone/completion.

### 15.2. Source có thẩm quyền

- Membership: team directory/identity authority.
- Access: authorization/IAM service.
- Repository: source control provider.
- Catalog: catalog service.
- CI: pipeline engine.
- Provisioning: resource controller/provider.
- Deployment/health: CD/runtime/verification.
- Support: ticket/workflow system.

Không để browser tự phát <code>onboarding.ready</code> nếu backend chưa xác minh các điều kiện.

### 15.3. Event naming ổn định

Chọn convention như <code>domain.object.action</code>, version schema và giữ meaning ổn định. Đổi label UI không được đổi nghĩa event.

## 16. Event schema và correlation

Một event envelope minh họa:

~~~json
{
  "eventId": "evt-onboarding-00042",
  "eventName": "service.create.completed",
  "schemaVersion": 1,
  "occurredAt": "2026-12-01T09:08:00Z",
  "ingestedAt": "2026-12-01T09:08:02Z",
  "source": "idp-service-orchestrator",
  "actor": {
    "principalType": "human",
    "pseudonymousId": "usr_8f12"
  },
  "beneficiary": {
    "teamId": "team-rentals"
  },
  "context": {
    "onboardingJourneyId": "onb-42",
    "serviceJourneyId": "svcj-42",
    "componentId": "cmp-booking-api",
    "templateVersion": "api-template-v4",
    "platformVersion": "2026.12",
    "persona": "application-developer"
  },
  "outcome": {
    "status": "completed",
    "reasonCode": null
  }
}
~~~

### 16.1. Correlation IDs

Dùng:
- <code>memberJourneyId</code> cho onboarding tổng.
- <code>accessRequestId</code> cho quyền truy cập.
- <code>serviceJourneyId</code> cho lần tạo service.
- <code>operationId</code> cho từng backend operation.
- <code>componentId</code> cho service đã tạo.
- <code>traceId</code> cho distributed trace.

Một member journey có thể có nhiều service journeys. Không gộp chúng thành một request.

### 16.2. Actor, beneficiary và executor

Người gửi request, người được onboard, team nhận service và machine executor có thể khác nhau. Ghi rõ để phân biệt self-service với thao tác hộ.

### 16.3. Timestamp semantics

Giữ <code>occurredAt</code>, <code>recordedAt</code>, <code>ingestedAt</code> và effective date khi cần. Dùng UTC, đồng bộ clock và không thay occurrence time bằng ingestion time.

### 16.4. Deduplication

Dùng event ID và idempotency/canonical journey key. Retry webhook không được tạo thêm một first service hoặc làm activation tăng gấp đôi.

## 17. Data model cho onboarding journey

Một fact record theo member journey có thể là:

~~~yaml
apiVersion: analytics.idp.example/v1
kind: MemberOnboardingFact
metadata:
  id: onb-42
spec:
  memberRef: member:pseudonymous/usr_8f12
  teamRef: team:org-rental/team-rentals
  persona: application-developer
  cohort: 2026-12
  timestamps:
    membershipEffectiveAt: "2026-12-01T09:00:00Z"
    identityReadyAt: "2026-12-01T10:00:00Z"
    portalAccessReadyAt: "2026-12-01T10:30:00Z"
    onboardingReadyAt: "2026-12-01T11:00:00Z"
    firstServiceRequestedAt: "2026-12-02T09:00:00Z"
    firstServiceCreatedAt: "2026-12-02T09:08:00Z"
    firstServiceUsableAt: "2026-12-02T09:25:00Z"
  status:
    onboarding: ready
    firstService: usable
  contractVersions:
    onboarding: developer-onboarding-v2
    serviceCreation: service-created-v3
    usableService: dev-service-usable-v1
~~~

Dữ liệu minh họa. Analytics store có thể dùng pseudonymous member key; mapping về identity thật nằm trong hệ thống có quyền riêng.

### 17.1. Một row cho một member journey

Member fact có grain một onboarding journey. Service journey fact có grain một lần tạo service. Stage fact có nhiều records cho từng bước/attempt. Không join trực tiếp raw event stream mà không deduplicate.

### 17.2. Effective-dated dimensions

Team, persona, role, eligibility và ownership có thể thay đổi. Lưu snapshot/effective dates để phân tích lịch sử đúng bối cảnh.

### 17.3. Một member có thể tạo nhiều service

Chỉ service đầu tiên được tính first-service activation; những service tiếp theo là repeat-use hoặc team adoption. Không cộng mọi service creation vào first-service count.

## 18. Tính thời gian và percentile

Ví dụ pseudo SQL:

~~~sql
SELECT
  persona,
  team_maturity,
  PERCENTILE_CONT(0.50) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (onboarding_ready_at - membership_effective_at))
  ) AS p50_seconds,
  PERCENTILE_CONT(0.90) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (onboarding_ready_at - membership_effective_at))
  ) AS p90_seconds,
  COUNT(*) AS completed_members
FROM member_onboarding_fact
WHERE onboarding_status = 'ready'
  AND membership_effective_at >= :cohort_start
  AND membership_effective_at < :cohort_end
  AND onboarding_contract_version = 'developer-onboarding-v2'
GROUP BY persona, team_maturity;
~~~

Cú pháp percentile khác nhau giữa warehouse engines; đây là SQL minh họa.

### 18.1. Chọn cohort theo start time

Nếu câu hỏi là “những người gia nhập team trong tháng này mất bao lâu”, lọc theo membershipEffectiveAt. Nếu lọc theo onboardingReadyAt, các member bắt đầu từ kỳ trước có thể làm lệch cohort.

### 18.2. Completed-only bias

p90 trên những người đã onboarding-ready không phản ánh những người vẫn pending lâu. Luôn báo pending age/count, failure, blocked và incomplete cohort.

### 18.3. Percentile cần volume

p95 của 8 người mới không ổn định. Hiển thị sample size, dùng cửa sổ dài hơn hoặc báo distribution thô khi cohort nhỏ.

### 18.4. Không average percentile

Không average p90 từng team để tạo p90 organization. Tính trên raw duration population hoặc phương pháp phân phối phù hợp.

## 19. Stage timing và bottleneck analysis

Khi onboarding hoặc first-service time tăng, kiểm tra theo thứ tự:

1. Membership event được phát đúng thời điểm?
2. Identity/group provisioning có chậm?
3. Role mapping/tenant scope có sai?
4. Portal/catalog access có được xác minh?
5. Developer có tìm được template phù hợp?
6. Form/schema validation có gây rework?
7. Repository/SCM API có queue hoặc rate limit?
8. Catalog ownership/metadata có chờ owner?
9. CI bootstrap có thiếu runner/secret/config?
10. Provisioning/resource dependencies có chậm?
11. First deployment/health verification có fail?
12. Notification/handoff có khiến developer không biết bước tiếp theo?

### 19.1. Pareto theo delay contribution

Xếp hạng stage theo:
- Tổng wall-clock delay.
- p90 duration.
- Số member/journey bị ảnh hưởng.
- Retry/rework.
- Manual intervention.
- Owner và remediation path.

Một stage có p90 cao nhưng chỉ ảnh hưởng một loại service hiếm có thể ưu tiên khác với một bước access gây chậm cho mọi member.

### 19.2. Queue vs processing

Nếu repo create worker xử lý 15 giây nhưng queue 20 phút, tăng tốc API không giải quyết vấn đề. Nếu CI bootstrap mất 18 phút do runner capacity, cần xem scheduler/runner utilization và cache.

### 19.3. Discovery friction

Nếu thời gian từ onboarding-ready tới first valid service request dài, nguyên nhân có thể là:
- Không biết bắt đầu ở đâu.
- Template không khớp use case.
- Docs thiếu ví dụ.
- Catalog search khó hiểu.
- Ownership/support route không rõ.
- Developer chưa có task thực tế.

Không mặc định user chậm; xem interview và task context.

### 19.4. Manual assistance

Ghi khi platform operator hoặc teammate làm thay một phần. Nếu assisted journey nhanh hơn self-service, cần tìm phần platform chưa thực sự tự phục vụ được.

## 20. SLO và target cho onboarding/first service

SLO có thể định nghĩa tỷ lệ member/journey đạt milestone trong thời gian mục tiêu:

\[
\text{Onboarding SLO compliance} =
\frac{\text{Eligible members onboarding-ready within target}}
{\text{Eligible members in matured cohort}}
\times 100\%
\]

\[
\text{First-service SLO compliance} =
\frac{\text{Eligible first-service journeys completed within target}}
{\text{Eligible first-service journeys started}}
\times 100\%
\]

Ví dụ mục tiêu minh họa:
- 90% member có portal/catalog access trong 4 giờ làm việc sau khi membership có hiệu lực.
- 90% developer hoàn tất onboarding-ready trong một ngày làm việc.
- 90% standard API service scaffolds hợp lệ trong 10 phút từ valid request.
- 85% first development service deployments usable trong 60 phút từ valid service request.

Đây không phải benchmark chung. Target cần dựa baseline, role, dependency, service class và kỳ vọng nội bộ.

### 20.1. SLO cần population và clock rõ

Ghi:
- Persona/capability.
- Start/end contract.
- Eligible cohort.
- Business hours hay wall-clock.
- Observation window.
- Treatment của transfer, pending, denied, cancelled và unknown.
- Contract version.

### 20.2. Không loại người pending để làm đẹp

Matured cohort giúp xử lý censoring, nhưng pending vẫn cần dashboard age và count. Đừng loại những member chậm nhất khỏi báo cáo mà không công bố.

### 20.3. Guardrails

Cải thiện onboarding không được:
- Cấp quyền rộng quá mức.
- Bỏ MFA/approval/security checks.
- Tạo service thiếu owner hoặc policy metadata.
- Bỏ qua CI/security checks.
- Đánh dấu usable khi verification chưa đạt.
- Dùng machine identity để giả self-service.

Theo dõi unauthorized access, policy bypass, bootstrap failure, false Ready và security findings.

## 21. Dashboard cho onboarding và first service

### 21.1. Member onboarding overview

- Eligible new members.
- Membership-to-access-ready p50/p90.
- Onboarding-ready p50/p90.
- % đạt access/onboarding target.
- Pending/blocked age.
- Access denial reasons.
- Manual assistance rate.

### 21.2. First-service overview

- First valid service requests.
- First-service-created p50/p90.
- First-usable-service p50/p90.
- Completion rate.
- First-deploy success.
- Template/version adoption.
- Assisted vs self-service.
- CI/bootstrap failure rate.

### 21.3. Funnel and stage breakdown

- Membership → identity → portal → onboarding ready.
- Discovery → template → request → repo → catalog → CI → usable.
- Stage duration, queue time, retry và owner.
- Top blocked/failure reasons.
- Cohort maturity and sample size.

### 21.4. Segmentation

- Persona, team maturity, service class.
- New hire/transfer/rehire.
- Template/platform version.
- Region/tenant.
- Self-service/assisted.
- Environment/risk class.

### 21.5. Ví dụ dashboard summary

| Metric | Kỳ này | Kỳ trước | Diễn giải |
| --- | ---: | ---: | --- |
| New eligible members | 32 | 28 | Cohort tăng |
| Membership-to-access-ready p90 | 5,2 giờ | 7,1 giờ | Access provisioning cải thiện |
| Onboarding-ready p90 | 1,4 ngày | 1,8 ngày | Giảm thời gian tổng |
| First-service-created p50 | 9 phút | 11 phút | Scaffold nhanh hơn |
| First-service-created p90 | 48 phút | 42 phút | Tail xấu đi |
| First usable service within 1 day | 72% | 75% | Giảm nhẹ |
| CI bootstrap failure rate | 6% | 4% | Cần điều tra |
| Manual assistance rate | 18% | 23% | Giảm thao tác hộ |
| Pending access over 4 hours | 7 | 3 | IAM backlog tăng |
| Unknown/incomplete journeys | 2,1% | 1,5% | Data quality concern |

Số liệu minh họa. p50 cải thiện nhưng p90 xấu đi có thể cho thấy phần lớn journey nhanh hơn trong khi tail còn bottleneck.

## 22. Privacy và responsible onboarding analytics

Dữ liệu onboarding liên quan thời điểm gia nhập team, quyền truy cập và hành vi công việc. Cần tránh biến metric sản phẩm thành công cụ giám sát cá nhân.

### 22.1. Data minimization

Analytics thường chỉ cần:
- Pseudonymous member ID.
- Team/persona/capability.
- Effective/recorded timestamps.
- Milestone/status/reason code.
- Template/platform version.
- Journey/operation IDs.

Không thu thập:
- Nội dung source code.
- Secret/token.
- Customer payload.
- Keystrokes/screen recordings.
- Personal location.
- Nội dung chat/terminal không cần thiết.
- Thông tin nhân sự nhạy cảm không phục vụ phân tích.

### 22.2. Purpose limitation

Nêu rõ mục tiêu là cải thiện quy trình onboarding, self-service và platform reliability. Không dùng time-to-first-service để xếp hạng năng suất từng nhân viên.

### 22.3. Aggregate by default

Dashboard mặc định ở cấp cohort/team/capability với minimum group size. Tránh hiển thị chi tiết cá nhân cho quản lý không có purpose/authority phù hợp.

### 22.4. Access và retention

Raw events, identity mapping, team membership history và security audit có quyền/retention khác nhau. Pseudonymous mapping nên được giữ trong hệ thống identity riêng; raw analytics chỉ giữ đủ thời gian cần thiết.

## 23. Data quality và metric governance

Các kiểm tra cần có:
- Membership effective date và recorded date hợp lệ.
- Canonical member/team IDs.
- Principal type (human/bot/service account).
- Unique journey IDs và deduplication.
- Event schema/version.
- Timestamp ordering và clock skew.
- Start/end event source có thẩm quyền.
- State transition hợp lệ.
- Team/persona eligibility snapshots.
- Contract version.
- Reconciliation với identity, SCM, catalog, CI và deployment sources.
- Dashboard freshness/completeness.

### 23.1. Late/out-of-order events

Membership event có thể đến sau access event do đồng bộ chậm. Dùng effective time và authoritative source để tái dựng timeline; không kết luận event ordering sai chỉ theo ingestion order.

### 23.2. Missing end event

Nếu repository đã tạo nhưng service.create.completed bị mất, reconcile với SCM/catalog/CI source. Không lấy event browser toast làm bằng chứng thay thế.

### 23.3. Metric versioning

Nếu onboarding-ready chuyển từ “portal access” sang “portal + catalog + template + support route”, metric series thay đổi semantics. Version contract/metric và ghi break in series hoặc backfill có kiểm soát.

### 23.4. Ownership

Product/platform team sở hữu định nghĩa và hành động; identity, SCM, CI và catalog owners xác nhận event/source; analytics team quản lý model/quality. Mỗi stage cần owner và escalation route.

## 24. Experimentation: cải thiện first-service journey

Ví dụ hypothesis:

“Hiển thị template được đề xuất theo service class, kèm owner/support route và ví dụ generated output, sẽ giảm thời gian onboarding-ready-to-first-request và tăng first-service completion, không làm tăng template mismatch hoặc policy violations.”

### 24.1. Các thay đổi có thể thử

- Role-based onboarding checklist.
- Catalog landing page theo team/service class.
- Template chooser có comparison và preview.
- Pre-filled metadata từ catalog/identity.
- Validation sớm trước submit.
- Progress timeline theo stage.
- Hướng dẫn lỗi có owner/next action.
- CI bootstrap diagnostics.
- First deploy smoke test tự động.

### 24.2. Primary metrics

- Onboarding-ready-to-first-valid-request.
- First-service completion rate.
- First-service-created p90.
- First-usable-service within target.
- Manual assistance rate.

### 24.3. Guardrails

- Wrong owner/template rate.
- Missing policy/security metadata.
- CI bootstrap failure.
- Unauthorized access.
- Production policy bypass.
- False usable/health.
- Developer confusion feedback.

### 24.4. Experiment unit

Team thường chia sẻ template và docs; randomize theo team/cohort hoặc staged rollout để giảm contamination. Với thay đổi nhỏ ở nội dung help, usability testing có thể phù hợp hơn A/B test.

### 24.5. Attribution

Onboarding time có thể thay đổi do HR/team-directory sync, IAM provider, laptop readiness hoặc team workload. Ghi những yếu tố này để không gán toàn bộ cải thiện cho IDP.

## 25. Runbooks khi onboarding hoặc first service chậm

### 25.1. Membership đã effective nhưng portal chưa truy cập được

1. Kiểm tra identity principal active.
2. Kiểm tra team/group sync và effective time.
3. Xác minh role binding/tenant scope.
4. Kiểm tra SSO/session và API authorization.
5. Xác định owner của identity/IDP adapter.
6. Ghi blocked reason và access-ready time sau khi xác minh.

### 25.2. Portal truy cập được nhưng không thấy template

1. Resolve team/component ownership.
2. Kiểm tra catalog visibility/eligibility.
3. Kiểm tra persona/role filters.
4. Kiểm tra template lifecycle/version.
5. Xác minh permission và region/tenant scope.
6. Cung cấp next action/owner.

### 25.3. Repository tạo nhưng CI bootstrap lỗi

1. Xác nhận repo và permission.
2. Kiểm tra workflow files/template version.
3. Kiểm tra runner availability/quota.
4. Kiểm tra secret references và workload identity, không in plaintext.
5. Xem policy check và build logs đã redacted.
6. Retry idempotently hoặc tạo remediation action.
7. Chỉ đánh first-service-created khi contract đã đạt.

### 25.4. First deployment không usable

1. Kiểm tra artifact/build provenance.
2. Kiểm tra target/environment/config.
3. Kiểm tra provisioning/identity/network bindings.
4. Xem sync/rollout/health.
5. Chạy smoke test từ consumer context.
6. Ghi rõ technical status và user handoff status.

### 25.5. p50 giảm nhưng p90 tăng

1. Phân nhóm theo persona/team/template/service class.
2. Kiểm tra pending/blocked tail.
3. Xem stage queue, IAM và CI bootstrap.
4. So sánh assisted/self-service.
5. Kiểm tra cohort mới có workload phức tạp hơn.
6. Ưu tiên bottleneck ảnh hưởng nhiều member và tail.

## 26. Anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Bắt đầu đồng hồ từ first login | Bỏ qua chờ cấp quyền | Membership-to-access-ready |
| Kết thúc ở account active | Onboarding-ready giả | Role-specific readiness contract |
| Kết thúc first service ở repo created | Thiếu catalog/CI/ownership | Service-created contract |
| Gộp created và usable | Không thấy bottleneck deploy/resource | Hai metric riêng |
| Tính production access cho mọi developer | Mẫu số sai và cấp quyền thừa | Eligibility theo role/capability |
| Chỉ đo completed members | Người pending lâu biến mất | Pending age/censoring |
| Coi transfer như new hire | Cohort không đồng nhất | Segment member type |
| Đếm operator-created như self-service | Adoption giả | Actor/beneficiary/executor |
| Retry reset timer | TTFS thấp giả | Giữ original journey start |
| Không lưu template version | Không tìm được regression | Versioned attribution |
| Team mapping theo profile hiện tại | Lịch sử sai | Effective-dated dimensions |
| Gộp các role khác nhau | Readiness criteria sai | Persona-specific contract |
| Dùng docs viewed làm onboarding ready | Không chứng minh capability | Task/access verification |
| Bỏ security checks để nhanh hơn | Rủi ro tăng | Tối ưu orchestration, giữ guardrails |
| Không có owner cho stage | Bottleneck không được xử lý | Stage ownership |
| Không đo manual assistance | Self-service giả | Assisted journey event |
| Chỉ xem median | Tail onboarding vẫn rất chậm | p90/pending age |
| Event frontend xác nhận completion | False success | Authoritative domain events |
| Không dedupe | First service đếm trùng | Canonical journey/event IDs |
| Đánh abandoned khi event im lặng | False churn/failure | Timeout + reconciliation |
| Xếp hạng developer theo TTFS | Tạo động cơ và privacy harm | Aggregate product analytics |
| Đổi end condition âm thầm | Mất comparability | Contract/metric versioning |
| Không ghi no-opportunity | Retention/activation sai | Opportunity-aware cohort |

## 27. Bài thực hành: đo onboarding và first service cho Rental App

**Bối cảnh:** Rental App có IDP phục vụ 40 team. Trong một tháng có 30 developer mới đủ điều kiện onboarding:
- 24 người có portal access trong 4 giờ.
- 21 người đạt onboarding-ready trong một ngày làm việc.
- 18 người gửi first valid service request.
- 16 service được tạo với repo/catalog/owner/CI bootstrap hợp lệ.
- 12 service có first development deployment và smoke test pass.
- 5 journey cần platform operator hỗ trợ.
- 3 member vẫn pending access tại thời điểm báo cáo.
- 2 member chuyển team trước khi có nhu cầu tạo service.

### 27.1. Nhiệm vụ A — Định nghĩa population và clocks

1. Xác định eligible member cohort.
2. Định nghĩa membership-to-access-ready.
3. Định nghĩa onboarding-ready theo persona.
4. Định nghĩa first-service-created và first-usable-service.
5. Phân loại 2 member chuyển team và 3 member pending.
6. Chọn observation window.

### 27.2. Nhiệm vụ B — Tính metric

1. Tính access-ready within target trên 30 member nếu 30 người đều mature cohort.
2. Tính onboarding-ready rate.
3. Tính first-service request rate.
4. Tính first-service completion trên 18 requests.
5. Tính first usable service trên 18 requests.
6. Tính manual assistance rate nếu 5 journey là unique.
7. Giải thích vì sao không nên gọi 12/30 là toàn bộ activation nếu một số role không cần tạo service.

### 27.3. Nhiệm vụ C — Bottleneck và segmentation

1. Phân rã identity/access/discovery/template/repo/CI/deploy.
2. Đề xuất cohort riêng cho new hire và transfer.
3. Xác định metric nào cần p50/p90.
4. Thiết kế pending age và unknown reconciliation.
5. Chọn 3 cải tiến first-service journey.
6. Xác định guardrails cần giữ.

### 27.4. Nhiệm vụ D — Instrumentation

1. Thiết kế event schema với memberJourneyId/serviceJourneyId.
2. Nêu source authority cho membership, access, repo, catalog, CI và runtime.
3. Thiết kế member/service fact tables.
4. Xử lý duplicate/late events và effective dates.
5. Chọn privacy controls.
6. Đề xuất dashboard cho platform product owner.

### 27.5. Đáp án định hướng

- Access-ready within target = 24/30 = **80%**, với giả định 30 người đều eligible và đủ observation window.
- Onboarding-ready = 21/30 = **70%**.
- First-service request rate = 18/30 = **60%**; đây là tỷ lệ bắt đầu journey, không phải completion.
- First-service-created completion = 16/18 = **88,9%**.
- First usable service = 12/18 = **66,7%** theo mẫu số request; nếu đo trên member cohort thì là 12/30 = 40%, một câu hỏi khác.
- Manual assistance rate = 5/18 = **27,8%** nếu năm journey không overlap.
- 3 pending cần báo riêng; 2 transfer cần segment theo eligibility/opportunity và không tự động tính churn.
- Nếu có role không cần tạo service, first-service activation phải dùng đúng eligible developer population hoặc persona-specific first-value event.

## 28. Câu hỏi tự kiểm tra

**Câu 1.** Tài khoản active có nghĩa onboarding hoàn tất?  
**Đáp án:** Không. Cần access/readiness contract theo role.

**Câu 2.** Có nên bắt đầu onboarding clock từ first login?  
**Đáp án:** Không nếu muốn đo cả thời gian chờ cấp quyền; dùng membership/access start phù hợp.

**Câu 3.** Repository created có đồng nghĩa first service usable?  
**Đáp án:** Không. Còn catalog, ownership, CI, resources và verification.

**Câu 4.** First-service-created và first-usable-service có nên là hai metric?  
**Đáp án:** Có, vì chúng phản ánh hai milestone khác nhau.

**Câu 5.** Mọi developer có cần production access để onboarding-ready?  
**Đáp án:** Không. Readiness theo role và capability.

**Câu 6.** Một platform engineer tạo service hộ có phải self-service?  
**Đáp án:** Không. Cần phân biệt actor và beneficiary.

**Câu 7.** Người chuyển team có nên trộn với new hire?  
**Đáp án:** Không nếu access/account baseline khác; segment riêng.

**Câu 8.** Member pending hôm qua có phải onboarding failure?  
**Đáp án:** Chưa thể kết luận; có thể là censored/pending.

**Câu 9.** Retry có reset TTFS không?  
**Đáp án:** Không nếu cùng journey; giữ original start và attempts.

**Câu 10.** Có thể cộng duration các stage chạy song song?  
**Đáp án:** Không để suy ra wall-clock; cần critical path.

**Câu 11.** Event frontend có đủ xác nhận repo/CI ready?  
**Đáp án:** Không. Cần SCM/CI/catalog source có thẩm quyền.

**Câu 12.** Vì sao cần template version?  
**Đáp án:** Để xác định template change có ảnh hưởng first-service time/failure hay không.

**Câu 13.** First-service request rate có phải completion rate?  
**Đáp án:** Không. Nó đo tỷ lệ bắt đầu journey.

**Câu 14.** Có nên tính người không có use case tạo service vào first-service denominator?  
**Đáp án:** Không nếu metric định nghĩa cho eligible service creators; cần công bố eligibility.

**Câu 15.** Vì sao đo manual assistance?  
**Đáp án:** Để không nhầm platform operator làm hộ với self-service.

**Câu 16.** p50 giảm nhưng p90 tăng nghĩa là gì?  
**Đáp án:** Phần lớn nhanh hơn nhưng tail có thể đang tệ; cần segment và stage analysis.

**Câu 17.** Có nên xếp hạng developer theo thời gian tạo service?  
**Đáp án:** Không. Dùng aggregate để cải thiện sản phẩm.

**Câu 18.** Có thể bỏ CI/security checks để đạt onboarding target?  
**Đáp án:** Không. Cần giảm rework/queue và giữ guardrails.

**Câu 19.** Metric có cần contract version?  
**Đáp án:** Có. Thay end condition làm thay đổi ý nghĩa time series.

**Câu 20.** First usable service có nhất thiết phải production deployment?  
**Đáp án:** Không. Development/staging có thể đủ nếu đúng mục tiêu và contract.

## 29. Checklist đo onboarding và first service

- [ ] Tách membership-to-access-ready, onboarding-ready, first-service-created và first-service-usable.
- [ ] Start/end events có semantics, owner và authoritative source.
- [ ] Membership effective date và recorded/ingested timestamps được phân biệt.
- [ ] Persona/role có readiness contract riêng.
- [ ] Production access không phải prerequisite mặc định của onboarding.
- [ ] Eligible population, exclusions và observation window được công bố.
- [ ] New hire, transfer, rehire và existing-account first-time users được segment.
- [ ] First-service journey có template, repo, catalog, owner, CI và access milestones.
- [ ] First-usable contract có resource/deploy/verification nếu phù hợp.
- [ ] Actor, requester, beneficiary và executor được phân biệt.
- [ ] Assisted journey không bị tính nhầm thành self-service.
- [ ] Funnel có optional branches và role-specific steps.
- [ ] Pending/blocked/failed/cancelled/abandoned/unknown/censored được tách.
- [ ] Retry không reset original journey clock.
- [ ] Stage timing tách queue, processing, approval, dependency và user wait.
- [ ] Parallel stages được phân tích theo critical path.
- [ ] Percentiles đi kèm sample size, cohort maturity và pending age.
- [ ] Event schema có memberJourneyId/serviceJourneyId/operationId.
- [ ] Identity, SCM, catalog, CI, provisioning và runtime events được reconcile.
- [ ] Team/persona/template/platform dimensions có effective dates/version.
- [ ] Privacy purpose, minimization, aggregation, access và retention được định nghĩa.
- [ ] Dashboard có access, onboarding, first-service, first-usable và guardrails.
- [ ] SLO targets dựa baseline và không khuyến khích bỏ security controls.
- [ ] Metric contract/version và owner được quản trị.
- [ ] Improvement experiments có primary metric và guardrail metrics.
- [ ] Runbooks có owner/next action cho mỗi blocked stage.
- [ ] STEP 4/readback không đồng nghĩa onboarding analytics đã triển khai hoặc QA học thuật.

## 30. Tổng kết

**Đo thời gian tiếp nhận thành viên mới và tạo dịch vụ đầu tiên** cần nhiều đồng hồ có ý nghĩa riêng. Membership-to-access-ready đo thời gian có quyền cần thiết; onboarding-ready đo khả năng bắt đầu công việc theo role; first-service-created đo thời gian tạo scaffold và metadata hợp lệ; first-usable-service đo tới khi developer có thể chạy/deploy và xác minh kết quả. Gộp các mốc này sẽ che mất nơi developer thực sự phải chờ.

Một metric đáng tin cần eligible cohort, effective start time, end contract, journey IDs, event source có thẩm quyền và cách xử lý pending/blocked/failed/unknown. Phân rã identity, access, discovery, template, repository, catalog, CI, resource provisioning và verification. Đọc p50 cùng p90, pending age và manual assistance để thấy cả trải nghiệm phổ biến lẫn tail.

Mục tiêu không phải làm developer “điền onboarding nhanh” hoặc tạo repository trong vài giây bằng cách bỏ qua ownership, policy và CI checks. Mục tiêu là giúp thành viên mới tìm được golden path, có đúng quyền, tạo service đúng chuẩn và đạt first value với ít chờ đợi, ít thao tác hộ và ít rework hơn.

Khi service catalog xác định ownership, template tạo scaffold có chuẩn, self-service API kết nối identity/SCM/CI/provisioning, event contracts ghi lại milestone, analytics bảo vệ privacy và dashboard chỉ ra bottleneck có owner, **Internal Developer Platform trở thành sản phẩm nội bộ giúp developer mới đi từ thành viên của team tới service đầu tiên có thể sử dụng một cách rõ ràng, an toàn và đo lường được**.

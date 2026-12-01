# Quản lý thời gian cùng tồn tại giữa quy trình cũ và quy trình nền tảng

Khi một tổ chức đưa Internal Developer Platform (IDP) vào sử dụng, các nhóm phát triển hiếm khi chuyển toàn bộ quy trình sang nền tảng mới trong cùng một ngày. Một số service mới có thể được tạo bằng golden path, trong khi service lâu năm vẫn dùng script riêng, pipeline cũ, ticket cấp tài nguyên hoặc thao tác thủ công. Có team đã dùng catalog nhưng vẫn deploy bằng pipeline cũ; team khác đã chuyển provisioning nhưng còn giữ cách quản lý secret trước đây. Giai đoạn hai mô hình cùng hoạt động là điều thường gặp và cần được quản lý có chủ đích.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Quản lý thời gian cùng tồn tại giữa quy trình cũ và quy trình nền tảng giúp tổ chức duy trì hoạt động, kiểm soát rủi ro và chuyển đổi theo từng nhóm mà không tạo ra hai hệ thống vận hành không có ranh giới. Bài viết trình bày cách lập bản đồ quy trình cũ, chọn mô hình coexistence, xác định nguồn dữ liệu có thẩm quyền, điều phối ownership, đồng bộ thay đổi, đặt guardrail, hỗ trợ người dùng, đo tiến độ và kết thúc quy trình cũ an toàn.

## 1. Vì sao cần giai đoạn cùng tồn tại?

IDP thường được triển khai theo từng capability hoặc nhóm service. Trong khi đó, hệ thống hiện hữu có thể gồm nhiều thế hệ công cụ và quy trình: ticket cấp VM, script Terraform riêng, Jenkins job, pipeline do từng team duy trì, repository template nội bộ, spreadsheet theo dõi owner hoặc quy trình approval qua email.

Chuyển đổi ngay lập tức có thể làm gián đoạn release, mất lịch sử vận hành hoặc buộc team thay đổi quá nhiều thành phần cùng lúc. Giữ quy trình cũ vô thời hạn lại tạo chi phí kép, phân tán ownership và khiến developer không biết nên dùng đường nào.

### 1.1. Các lý do chính đáng để coexist

- Service hiện hữu có dependency hoặc cấu hình chưa được golden path hỗ trợ.
- Team cần thời gian đánh giá IDP, đào tạo và chuyển giao trách nhiệm.
- Quy trình cũ đang phục vụ production và cần migration được kiểm chứng.
- Một số provider, region hoặc environment chưa có integration tương đương.
- Regulatory, security hoặc change window yêu cầu chuyển đổi theo đợt.
- Nền tảng mới cần chạy shadow mode để so sánh kết quả trước khi nhận quyền thực thi.

### 1.2. Coexistence là trạng thái có thời hạn

Mỗi luồng cũ được giữ lại cần có lý do, phạm vi, owner, guardrail và điều kiện kết thúc. Nếu không có các yếu tố này, coexistence dễ trở thành trạng thái mặc định kéo dài: team vừa duy trì script cũ vừa vận hành IDP, dữ liệu bị lệch và không ai chịu trách nhiệm loại bỏ phần trùng lặp.

### 1.3. Mục tiêu của giai đoạn chuyển tiếp

1. Giữ service hiện hữu hoạt động ổn định.
2. Cho phép service mới đi theo quy trình chuẩn khi đủ điều kiện.
3. Tránh hai hệ thống cùng ghi hoặc cùng điều khiển một resource ngoài ý muốn.
4. Bảo đảm dữ liệu ownership, policy, deployment và resource mapping nhất quán.
5. Cung cấp đường migration có thể kiểm chứng và rollback.
6. Đưa từng nhóm đến trạng thái vận hành đích với chi phí kép giảm dần.

## 2. Xác định phạm vi quy trình cũ và quy trình nền tảng

Trước khi chọn chiến lược migration, cần biết hiện có những luồng nào, chúng làm việc gì và ai sở hữu. Không nên coi một pipeline cũ là một đơn vị duy nhất nếu nó bao gồm build, deploy, secret rotation, approval và cleanup do các nhóm khác nhau quản lý.

### 2.1. Lập inventory theo capability

| Capability | Quy trình cũ thường gặp | Quy trình IDP mục tiêu |
|---|---|---|
| Tạo service | Ticket, copy repository, script thủ công | Service catalog và project template |
| Cấp compute/database | Ticket hạ tầng, Terraform riêng | Self-service API và resource profile |
| Cấu hình identity | Tạo user/token thủ công | Workload identity và policy chuẩn |
| Quản lý secret | File cấu hình, vault path do team tự đặt | Secret reference và integration chuẩn |
| Build/test | CI pipeline riêng theo repository | Pipeline template hoặc reusable workflow |
| Deploy | Jenkins job, script hoặc thao tác trực tiếp | Golden path deployment và promotion gate |
| Observability | Dashboard/alert tự tạo | Baseline dashboard, alert và service metadata |
| Ownership | Wiki, spreadsheet hoặc metadata rời rạc | Service catalog có owner và lifecycle |
| Decommission | Ticket và script riêng | Workflow cleanup/retirement có audit |

### 2.2. Ghi nhận trạng thái thực tế, không chỉ tài liệu

Quy trình được mô tả trong wiki có thể khác cách team thực sự vận hành. Hãy kiểm tra pipeline, repository, script, cloud resource tags, ticket history và phỏng vấn người trực tiếp làm việc. Tìm cả workaround không được ghi lại, chẳng hạn lệnh chạy từ laptop hoặc credential dùng chung.

### 2.3. Phân loại service theo mức sẵn sàng chuyển đổi

- **Greenfield:** service mới, ít dependency lịch sử và có thể bắt đầu bằng IDP.
- **Standard existing:** service hiện hữu có kiến trúc tương thích với golden path.
- **Customized:** service có pipeline, runtime hoặc policy riêng cần mapping.
- **Legacy/critical:** service có dependency khó thay đổi, yêu cầu availability hoặc compliance cao.
- **Unsupported:** service dùng công nghệ hoặc provider chưa được IDP hỗ trợ.

Phân loại giúp chọn wave và migration path. Không nên ép service critical hoặc unsupported vào một template chỉ để tăng adoption count.

### 2.4. Lập bản đồ dependency và ownership

Với mỗi capability, ghi hệ thống nguồn, hệ thống đích, dữ liệu được đọc/ghi, service owner, platform owner, approval owner và support route. Đặc biệt đánh dấu resource nào đang được quản lý bởi IaC, controller, pipeline hay thao tác thủ công.

## 3. Chọn mô hình coexistence phù hợp

Không có một cách cùng tồn tại áp dụng cho mọi capability. Có thể chọn mô hình theo mức rủi ro, khả năng tương thích và khả năng xác định nguồn có thẩm quyền.

### 3.1. Parallel operation có ranh giới

Quy trình cũ và IDP cùng hoạt động nhưng phục vụ các tập service hoặc environment khác nhau. Ví dụ service mới dùng IDP, service legacy tiếp tục dùng pipeline cũ. Mỗi service chỉ có một luồng điều khiển được chỉ định.

### 3.2. Shadow mode

IDP nhận cùng input hoặc đọc trạng thái hiện hữu để tính ra hành động dự kiến, nhưng không thực thi side effect. Kết quả được so sánh với quy trình cũ để đánh giá mapping, policy và output. Shadow mode phù hợp với provisioning plan, policy evaluation hoặc deployment diff.

### 3.3. Assisted migration

IDP tạo plan hoặc scaffold; operator/team owner xem xét và xác nhận trước khi áp dụng. Cách này hữu ích khi migration cần quyết định thủ công hoặc có rủi ro cao.

### 3.4. Strangler migration

Từng capability được chuyển dần sang IDP. Ví dụ đầu tiên chuyển catalog/ownership, tiếp theo chuyển provisioning, sau đó chuyển secret integration và deployment. Một facade hoặc routing layer giúp consumer gọi một entry point ổn định trong lúc backend được thay thế.

### 3.5. Cutover theo wave

Chọn một nhóm service hoặc team đủ đại diện, chuyển toàn bộ luồng đã xác định trong một cửa sổ, xác minh và mở rộng sang wave kế tiếp. Mô hình này phù hợp khi một service cần các capability chuyển cùng nhau để tránh trạng thái nửa cũ nửa mới.

### 3.6. Khi nào không nên coexist lâu dài?

Nếu hai pipeline cùng deploy một workload, hai controller cùng quản lý một resource hoặc hai hệ thống cùng sửa một catalog field, coexistence có thể tạo race condition. Cần chọn một owner duy nhất cho mỗi loại side effect hoặc thiết kế cơ chế handoff rõ ràng.

## 4. Xác định source of truth và quyền ghi

Đây là nguyên tắc quan trọng nhất trong giai đoạn hai mô hình cùng hoạt động. Mỗi loại dữ liệu hoặc resource cần có nguồn có thẩm quyền và writer được chỉ định.

### 4.1. Source of truth theo domain

Không nhất thiết một hệ thống là nguồn có thẩm quyền cho mọi dữ liệu. Ví dụ:

| Domain | Source of truth có thể chọn | Hệ thống còn lại |
|---|---|---|
| Service ownership | IDP service catalog | Hệ thống cũ đọc qua sync/API |
| Infrastructure desired state | Git/IaC repository được chỉ định | IDP hiển thị và điều phối |
| Cloud actual resource state | Cloud provider API | Catalog lưu reference/projection |
| Deployment intent | GitOps repository hoặc release system | Portal hiển thị trạng thái |
| Identity/policy | Identity provider và policy service | Pipeline/IDP tiêu thụ decision |
| Secret value | Secrets manager | IDP chỉ lưu reference/version metadata |
| Legacy operational history | Hệ thống cũ trong giai đoạn migration | IDP liên kết hoặc import history |

### 4.2. Một writer cho mỗi side effect

Nếu pipeline cũ và IDP đều có thể tạo database, cần xác định service thuộc controller nào tại mỗi thời điểm. Có thể dùng ownership marker, lock/lease, namespace boundary hoặc explicit mode. Không dựa vào quy ước miệng.

### 4.3. Read-only integration trong giai đoạn đầu

IDP có thể đọc metadata từ hệ thống cũ để hiển thị catalog mà chưa ghi ngược. Đây là bước giảm rủi ro tốt: trước tiên xây dựng visibility và mapping, sau đó mới cấp quyền mutation khi contract đã được kiểm chứng.

### 4.4. Đồng bộ hai chiều cần quy tắc conflict

Nếu thật sự cần sync hai chiều, định nghĩa field ownership, version, conflict resolution, ordering và audit. Không dùng “last write wins” một cách mù quáng cho owner, policy, resource state hoặc deployment intent.

### 4.5. Ghi nhận provenance của dữ liệu

Catalog nên biết record đến từ IDP, import từ hệ thống cũ hay sync từ provider; thời điểm đồng bộ và nguồn tham chiếu. Điều này giúp phân biệt dữ liệu đã xác minh với dữ liệu legacy chưa được đối chiếu.

## 5. Phân chia phạm vi theo service, environment và capability

Coexistence cần có boundary mà hệ thống có thể thực thi. Các boundary phổ biến là service, namespace, account, environment, repository hoặc capability.

### 5.1. Boundary theo service

Service A được quản lý bởi IDP; service B tiếp tục dùng pipeline cũ. Catalog lưu `managementMode` và owner để routing đúng. Cách này dễ hiểu nhưng cần quản lý migration khi service chuyển owner.

### 5.2. Boundary theo environment

Một service có thể dùng IDP ở development/staging nhưng production vẫn qua change process cũ. Cách này hỗ trợ thử nghiệm nhưng dễ tạo khác biệt cấu hình giữa môi trường. Cần kiểm tra promotion parity và ghi rõ ai có quyền thay đổi production.

### 5.3. Boundary theo capability

IDP có thể sở hữu service catalog và provisioning trong khi legacy pipeline tiếp tục deploy. Đây là mô hình strangler theo chức năng. Cần xác định contract giữa các phần và tránh metadata drift.

### 5.4. Boundary theo account/namespace

Có thể dành project/account/namespace riêng cho workload đã chuyển sang IDP. Isolation rõ nhưng có thể tăng chi phí và phức tạp network, identity hoặc billing. Chỉ chọn khi boundary kỹ thuật thực sự giúp giảm rủi ro.

### 5.5. Tránh boundary mơ hồ

Không để một resource “có thể do cả hai bên quản lý tùy tình huống”. Catalog hoặc control plane cần hiển thị mode, owner và quyền mutation hiện tại. Khi handoff, cập nhật ownership một cách nguyên tử hoặc theo quy trình có xác nhận.

## 6. Xây dựng migration inventory và readiness assessment

Trước khi chuyển một service, cần biết service đó có đủ điều kiện, phụ thuộc nào chưa sẵn sàng và công việc nào cần hoàn thành.

### 6.1. Các chiều đánh giá

- Runtime, language và deployment model có được hỗ trợ không?
- Resource có được quản lý bằng IaC hoặc provider API ổn định không?
- Ownership và dependency metadata có đầy đủ không?
- Secrets/certificates có thể chuyển sang workload identity/reference không?
- Pipeline có thể map sang reusable workflow/golden path không?
- Policy, approval và audit requirements có được đáp ứng không?
- Observability và rollback có đủ bằng chứng không?
- Có data migration hoặc schema change không?
- Team có thời gian, người phụ trách và change window không?
- Support model sau cutover đã sẵn sàng chưa?

### 6.2. Readiness classification

| Mức | Điều kiện | Hành động |
|---|---|---|
| Ready | Contract, ownership, test và rollback đã rõ | Có thể đưa vào pilot/cutover |
| Ready with actions | Còn một số việc nhỏ có owner/deadline | Hoàn tất trước cutover gate |
| Conditional | Có dependency hoặc risk cần approval | Shadow/assisted migration, giới hạn scope |
| Not ready | Thiếu owner, không rõ source of truth hoặc rollback không an toàn | Giữ legacy và xử lý blocker trước |

### 6.3. Migration record

Mỗi service nên có record gồm service ID, team owner, current mode, target mode, legacy systems, resource inventory, dependency, migration wave, readiness status, risks, approvers, rollback plan và target date. Record cần được cập nhật khi scope thay đổi.

### 6.4. Ước lượng effort theo dependency

Không chỉ tính thời gian đổi pipeline. Migration có thể cần chuyển secret, rotate credential, import history, sửa network policy, tạo dashboard, cập nhật alert, đào tạo team và chạy validation. Hãy tách effort platform, consumer và dependency teams.

## 7. Lộ trình chuyển đổi theo giai đoạn

Một lộ trình thực tế thường bắt đầu bằng visibility, sau đó shadow/assisted mode, pilot, cutover và cuối cùng retirement.

### 7.1. Phase 0 — Discover và baseline

- Inventory service, workflow, tool và owner.
- Đo baseline time-to-usable, failure, manual steps và support load.
- Phân loại service theo readiness và criticality.
- Xác định source of truth và boundary.
- Chọn pilot cohort và success criteria.

### 7.2. Phase 1 — Visibility/read-only

IDP đọc metadata từ hệ thống hiện hữu, hiển thị service catalog và trạng thái. Không thay đổi resource. Xác minh mapping owner, provider ID, repository và deployment reference.

### 7.3. Phase 2 — Shadow/assisted mode

IDP tính desired plan hoặc đề xuất action, so sánh với kết quả của quy trình cũ. Với assisted mode, người có thẩm quyền xác nhận trước khi thực thi. Đo mismatch, false positive và thao tác cần can thiệp.

### 7.4. Phase 3 — Pilot cutover

Chọn một số service/team có độ phức tạp đại diện nhưng blast radius có thể kiểm soát. Chuyển ownership cho capability đã sẵn sàng, chạy E2E, xác minh readiness và giữ rollback window.

### 7.5. Phase 4 — Expand by wave

Mở rộng theo cohort dựa trên readiness, không chỉ theo số lượng. Mỗi wave có entry criteria, owner, migration window, support coverage và exit criteria.

### 7.6. Phase 5 — Legacy retirement

Chặn onboarding mới qua đường cũ, chuyển consumer còn lại, archive history, revoke credential và tắt automation sau khi xác nhận không còn dependency. Giữ đường khôi phục phù hợp trong thời hạn đã định.

### 7.7. Sơ đồ chuyển đổi

```mermaid
flowchart TD
    A[Inventory legacy workflows] --> B[Baseline and readiness assessment]
    B --> C[IDP read-only visibility]
    C --> D[Shadow or assisted mode]
    D --> E{Parity and safety gates pass?}
    E -->|No| F[Fix mapping, policy or integration]
    F --> D
    E -->|Yes| G[Pilot cutover]
    G --> H{Pilot success and rollback window clear?}
    H -->|No| I[Rollback or hold wave]
    I --> F
    H -->|Yes| J[Expand by migration waves]
    J --> K[Legacy freeze and consumer migration]
    K --> L[Retire legacy workflow]
```

## 8. Thiết kế integration bridge giữa cũ và mới

Trong thời gian chuyển đổi, IDP có thể cần kết nối với hệ thống cũ để đọc state, khởi chạy workflow hoặc hiển thị kết quả. Bridge cần có contract rõ và không trở thành một hệ thống thứ ba khó quản lý.

### 8.1. Adapter cho legacy API

Adapter chuyển request từ contract IDP sang API/script cũ. Nó cần chuẩn hóa error, timeout, retry, idempotency và audit. Không expose trực tiếp mọi chi tiết legacy vào public self-service API.

### 8.2. Event bridge

Event bridge có thể chuyển deployment status, resource change hoặc ownership update từ hệ thống cũ sang IDP. Cần event ID, schema version, source, occurred time và deduplication.

### 8.3. Read model/projection

IDP có thể xây read model từ legacy inventory để catalog hiển thị thống nhất. Cần freshness timestamp và provenance. Projection bị stale không được dùng để ra quyết định destructive hoặc quyền truy cập nhạy cảm.

### 8.4. Compatibility facade

Facade giữ contract ổn định cho consumer trong lúc backend chuyển dần từ legacy sang IDP. Facade nên có sunset plan; nếu tồn tại mãi, nó có thể giữ lại coupling với legacy và làm chậm việc retirement.

### 8.5. Bridge có owner và lifecycle

Mỗi adapter/bridge cần owner, dashboard, runbook, supported versions, permission scope và điều kiện xóa. Tạo bridge để giảm rủi ro chuyển đổi nhưng phải tính cả chi phí duy trì nó.

## 9. Di chuyển dữ liệu và resource ownership

Migration không chỉ chuyển lệnh tạo resource. Nó có thể phải chuyển metadata, state, ownership và lịch sử để IDP hiểu đúng tài nguyên đang tồn tại.

### 9.1. Phân loại dữ liệu cần chuyển

- Service metadata và owner/team mapping.
- Repository, pipeline và deployment references.
- Cloud resource IDs, tags, region và account/project.
- IaC state hoặc controller ownership metadata.
- Secret/certificate references và identity bindings.
- Policy assignments, approval history và exception records.
- Operational links: dashboard, alert, runbook và support route.
- Audit/history cần giữ theo retention policy.

### 9.2. Import trước, adopt sau

Với resource hiện hữu, có thể import metadata vào catalog trước. Sau khi mapping và owner được xác minh, mới cho IDP adopt resource vào desired-state management. Import một record không đồng nghĩa IDP đã có quyền thay đổi hoặc xóa resource đó.

### 9.3. IaC state handoff

Nếu legacy pipeline dùng Terraform hoặc công cụ IaC khác, cần xác định state backend, lock, workspace, module version và resource address. Chỉ một state owner được phép mutate resource tại một thời điểm. Handoff phải có backup state, lock và validation plan.

### 9.4. Secret migration

Không copy secret value vào catalog hoặc migration ticket. Tạo secret reference mới, kiểm tra workload identity, rotate credential và xác minh consumer đã dùng credential mới trước khi revoke credential cũ. Giữ rollback plan có thời hạn và audit.

### 9.5. Ownership transfer

Ownership gồm quyền quản lý desired state, quyền thực hiện operation và trách nhiệm support. Handoff cần xác nhận cả ba. Nếu chỉ chuyển metadata owner mà legacy automation vẫn giữ quyền deploy, quyền điều khiển thực tế chưa được chuyển.

### 9.6. Reconciliation sau import

Đối chiếu catalog với provider actual state, IaC state và deployment system. Record không khớp cần được đưa vào reconciliation queue, có owner và quyết định xử lý. Không tự động xóa resource chỉ vì import không tìm thấy một mapping.

## 10. Đồng bộ thay đổi trong giai đoạn coexistence

Khi hai hệ thống cùng đọc dữ liệu, cần đảm bảo update không bị mất hoặc ghi đè lẫn nhau.

### 10.1. Field ownership

Chỉ định hệ thống được phép ghi từng field. Ví dụ IDP quản lý service owner và lifecycle; legacy pipeline chỉ đọc các giá trị đó. Deployment status có thể do CI/CD phát ra và IDP consume thành projection.

### 10.2. Version và optimistic concurrency

Dùng version/ETag/resource revision để phát hiện update dựa trên dữ liệu cũ. Nếu version thay đổi, client phải đọc lại và xử lý conflict thay vì ghi đè im lặng.

### 10.3. Eventual consistency

Catalog projection có thể cập nhật sau event từ legacy. Hiển thị `lastSyncedAt`, nguồn dữ liệu và trạng thái sync. Với action cần consistency mạnh, đọc nguồn authoritative hoặc chờ sync xác nhận.

### 10.4. Reconciliation loop

Job định kỳ so sánh source of truth với các projection/hệ thống liên quan. Reconcile phải idempotent, có rate limit và không tự ý sửa dữ liệu ngoài quyền owner. Drift được phân loại thành expected, transient hoặc actionable.

### 10.5. Tránh dual-write không có transaction

Nếu một request phải ghi vào IDP database và legacy system, lỗi giữa hai lần ghi có thể tạo trạng thái lệch. Dùng outbox/workflow state, retry có idempotency và reconciliation; không giả định hai hệ thống có chung transaction.

## 11. Guardrails để coexistence không tạo rủi ro

Giai đoạn hai quy trình cần kiểm soát chặt quyền, side effect và trạng thái. Những guardrail sau nên được thiết kế trước pilot.

### 11.1. Single-writer guard

Mỗi resource hoặc capability có controller owner rõ. Có thể dùng ownership annotation, lease, lock hoặc policy gate để ngăn pipeline cũ và IDP cùng thực thi mutation.

### 11.2. Freeze window và change control

Trước cutover, xác định khoảng thời gian không thay đổi resource hoặc chỉ cho phép thay đổi qua coordinator. Freeze không nên kéo dài không cần thiết; cần communication và exception path.

### 11.3. Permission separation

Credential legacy và IDP nên có scope riêng. Khi cutover, chuyển quyền theo thứ tự: cấp quyền mới, xác minh hoạt động, chuyển owner, sau đó revoke quyền cũ. Không giữ hai credential admin cùng hoạt động vô thời hạn.

### 11.4. Policy parity

So sánh security, network, backup, encryption, approval và audit behavior giữa hai quy trình. Nếu policy mới nghiêm ngặt hơn, đánh giá tác động và chuẩn bị migration. Không duy trì ngoại lệ vô thời hạn chỉ để tránh sửa legacy service.

### 11.5. Blast radius và rollback boundary

Pilot giới hạn theo team/service/namespace. Xác định rõ phần nào có thể rollback tự động, phần nào cần restore hoặc compensation. Với resource có data mutation, rollback code không đồng nghĩa rollback dữ liệu.

### 11.6. Audit và traceability

Ghi actor, operation ID, management mode, source system, target resource, approval và result. Nếu có hai pipeline, log phải cho biết pipeline nào thực hiện side effect.

## 12. Quản lý trải nghiệm developer trong giai đoạn hai quy trình

Coexistence dễ gây nhầm lẫn nếu developer không biết service của mình đang thuộc luồng nào hoặc cần yêu cầu thay đổi ở đâu.

### 12.1. Hiển thị management mode trong catalog

Service detail nên thể hiện:

- `legacy-managed`, `idp-managed`, `hybrid` hoặc `migration-in-progress`.
- Capability nào do IDP quản lý và capability nào còn ở legacy.
- Owner và support route.
- Hành động được phép trong mode hiện tại.
- Migration status, blocker và target wave nếu phù hợp.

### 12.2. Hướng dẫn theo trạng thái service

Portal nên đưa ra hướng dẫn khác nhau cho service legacy và IDP-managed. Không hiển thị nút self-service có thể tạo duplicate resource nếu service vẫn do legacy pipeline quản lý.

### 12.3. Một điểm hỗ trợ

Developer nên có một điểm bắt đầu để báo vấn đề. Intake routing có thể chuyển tới platform, legacy owner hoặc dependency team nhưng vẫn giữ một ticket/coordinator và correlation context.

### 12.4. Training theo công việc thực tế

Hướng dẫn nên dùng task cụ thể: tạo service mới, chuyển service hiện hữu, rollback deployment hoặc rotate secret. Tài liệu cần nói rõ phần nào còn dùng legacy và khi nào cần liên hệ owner.

### 12.5. Không tạo hai chuẩn không giải thích được

Nếu development dùng IDP nhưng production dùng quy trình cũ, giải thích lý do, khác biệt và bước promotion. Tránh để developer phát hiện sự khác nhau chỉ khi release bị chặn.

## 13. Quản lý thay đổi tổ chức và hỗ trợ migration

Migration là thay đổi về quyền, trách nhiệm và cách làm việc, không chỉ thay công cụ. Cần phối hợp platform team, consumer team, SRE, security và các owner của hệ thống cũ.

### 13.1. Stakeholder map

- Executive/product sponsor: mục tiêu, phạm vi và quyết định trade-off.
- Platform product owner: roadmap, migration wave và developer experience.
- Platform engineering: integration, tooling, automation và reliability.
- Legacy owner: kiến thức hệ thống, handoff và retirement.
- Consumer/service owner: xác nhận readiness, test và acceptance.
- Security/compliance: policy parity, identity và audit.
- SRE/operations: runbook, SLO, on-call và incident transition.
- Finance/FinOps: cost allocation và budget impact nếu có.

### 13.2. Migration champion

Mỗi wave có thể có champion từ consumer team để hỗ trợ đồng nghiệp, thu thập friction và xác nhận tài liệu. Champion không thay thế service owner hoặc support team.

### 13.3. Migration office hours

Office hours giúp giải đáp mapping, pipeline, secret và policy. Các quyết định quan trọng cần ghi vào migration record hoặc RFC, tránh chỉ lưu trong chat.

### 13.4. Communication plan

Thông báo trước capability nào thay đổi, service nào nằm trong wave, deadline, action cần làm, support channel và rollback path. Gửi reminder theo mốc và thông báo kết quả sau cutover.

### 13.5. Đào tạo theo persona

Developer cần biết cách tạo/deploy service; service owner cần biết ownership và lifecycle; platform operator cần biết reconcile/rollback; security reviewer cần hiểu policy evidence. Không dùng một tài liệu chung cho mọi vai trò.

## 14. Cutover, validation và rollback

Cutover là thời điểm chuyển quyền điều khiển từ legacy sang IDP cho một scope cụ thể. Cần có checklist, coordinator và tiêu chí go/no-go.

### 14.1. Trước cutover

- Inventory và migration record đã được xác nhận.
- Source of truth và writer ownership rõ.
- Data/resource import đã đối chiếu.
- Credential/permission mới đã được kiểm tra.
- E2E test và policy parity đạt.
- Backup/export/restore plan sẵn sàng.
- Consumer owner và approver xác nhận.
- Change window, communication và support coverage đã đặt.
- Rollback trigger và người có quyền quyết định được công bố.

### 14.2. Trong cutover

1. Thông báo bắt đầu change window.
2. Freeze mutation từ legacy trong scope.
3. Xác minh operation đang chạy đã hoàn tất hoặc được xử lý.
4. Đồng bộ/import final state.
5. Chuyển ownership/management mode.
6. Enable IDP write path và chạy smoke/E2E tests.
7. Xác minh catalog, provider state, deployment và observability.
8. Theo dõi trong rollback window.

### 14.3. Go/no-go criteria

Go khi resource mapping đúng, không có dual writer, authorization/policy đạt, operation test thành công, monitoring có tín hiệu và consumer owner chấp nhận. No-go khi source of truth không rõ, drift không giải thích được, permission quá rộng hoặc rollback không khả thi.

### 14.4. Rollback

Rollback có thể chuyển management mode về legacy, restore config hoặc chuyển lại credential/ownership. Trước đó phải xác định IDP đã tạo side effect nào. Không để legacy pipeline chạy lại ngay nếu IDP đã tạo resource hoặc thay đổi state mà legacy không hiểu.

### 14.5. Roll forward thay vì rollback

Với schema/data migration hoặc resource mutation khó đảo ngược, roll-forward fix có thể an toàn hơn. Quyết định cần dựa trên data integrity và side effect, không chỉ thời gian khôi phục UI.

### 14.6. Sau cutover

Ghi kết quả, lỗi, thời gian, exception và follow-up. Cập nhật catalog, runbook, support owner và migration status. Chỉ đóng wave khi các issue critical đã xử lý hoặc có owner/plan được chấp thuận.

## 15. Điều kiện đóng băng và retirement quy trình cũ

Không nên tắt legacy workflow chỉ vì một số service đã chuyển. Cần bằng chứng rằng consumer, dependency và automation không còn dựa vào nó.

### 15.1. Freeze legacy onboarding

Khi IDP đã hỗ trợ use case chính, có thể ngừng nhận service mới qua legacy path. Ngoại lệ cần owner, lý do, expiry và migration plan. Điều này ngăn số consumer legacy tiếp tục tăng.

### 15.2. Inventory consumer còn lại

Tìm repository, pipeline, scheduled job, credential, webhook, DNS, cloud resource, ticket automation và tài liệu còn gọi legacy endpoint. Kiểm tra cả account/service không có traffic gần đây.

### 15.3. Retirement criteria

- Không còn consumer active hoặc exception đã có kế hoạch.
- Tất cả resource ownership đã chuyển hoặc có owner mới.
- State/history cần thiết đã archive và có thể tra cứu.
- Credential/token cũ đã revoke.
- Webhook, scheduled jobs và integration bridge đã tắt.
- Monitoring không còn ghi nhận request hợp lệ vào legacy.
- Support/on-call và runbook đã cập nhật.
- Chi phí, license và infrastructure dư thừa đã được xử lý.
- Có thông báo retirement và đường hỗ trợ nếu phát hiện dependency sót.

### 15.4. Archive trước khi xóa

Giữ release history, audit, migration record và tài liệu theo retention policy. Archive cần có owner và khả năng truy xuất. Xóa code hoặc database legacy trước khi xác nhận retention có thể làm mất bằng chứng vận hành.

### 15.5. Theo dõi sau retirement

Trong một khoảng thời gian đã định, theo dõi traffic đến endpoint cũ, job fail, ticket và resource orphan. Có thể giữ một response/redirect thông báo legacy đã nghỉ và chỉ dẫn sang IDP, nhưng không giữ mutation path mở.

## 16. Đo lường tiến độ và chất lượng coexistence

Adoption không chỉ là số service được gắn nhãn IDP. Cần đo migration progress, chất lượng vận hành và chi phí duy trì hai mô hình.

| Mục tiêu | Chỉ số gợi ý | Cách diễn giải |
|---|---|---|
| Coverage | Tỷ lệ service/capability đã inventory và có owner | Đánh giá độ đầy đủ của bản đồ |
| Migration progress | Số service theo legacy/hybrid/IDP-managed và wave | Đo tiến độ theo scope |
| Cutover quality | Success rate, rollback rate, post-cutover incidents | Đo độ an toàn |
| Dual-control risk | Số resource có nhiều writer hoặc ownership conflict | Phát hiện rủi ro chính |
| Data consistency | Catalog/provider/IaC drift và unresolved mapping | Đánh giá integrity |
| Developer experience | Time-to-usable, manual steps, support tickets, feedback | Đánh giá tác động lên consumer |
| Reliability | SLO, deployment failure, recovery time | Đảm bảo không suy giảm vận hành |
| Cost of coexistence | Chi phí license, worker, bridge, support và maintenance kép | Đo chi phí chuyển tiếp |
| Retirement | Legacy traffic, credential còn sống, automation còn active | Xác nhận khả năng đóng hệ thống cũ |

### 16.1. Theo dõi trạng thái theo service

Dashboard nên cho biết service nào legacy, hybrid, migration-in-progress hoặc IDP-managed; owner; wave; blocker; exception expiry và last validation. Không chỉ hiển thị phần trăm tổng hợp.

### 16.2. Đo chi phí kép

Chi phí coexistence gồm duy trì pipeline cũ, IDP, bridge, support hai cách làm, license và cognitive load của developer. Có thể theo dõi theo wave để thấy chi phí giảm khi legacy được retire.

### 16.3. Đo outcome thay vì ép adoption

Một service được chuyển sang IDP nhưng developer phải làm nhiều bước thủ công hơn chưa phải migration thành công. Kết hợp adoption với time-to-usable, failure rate, support effort và developer feedback.

### 16.4. Đặt guardrail cho mỗi wave

Ví dụ không mở rộng wave nếu rollback rate vượt ngưỡng, dual-writer conflict xuất hiện, security baseline chưa đạt hoặc support load vượt năng lực. Guardrail cần được xác định trước khi xem kết quả.

## 17. Ví dụ end-to-end: chuyển service từ pipeline cũ sang IDP

Giả sử `orders-api` đang dùng Jenkins pipeline và Terraform script do team sở hữu. IDP đã có golden path cho repository, database, Kubernetes deployment, workload identity và catalog.

### 17.1. Discover và inventory

Team lập danh sách repository, pipeline jobs, cloud resources, Terraform state, secrets, DNS, deployment environment, alerts và runbook. Platform team phỏng vấn service owner và người trực để tìm các bước không được ghi trong tài liệu.

### 17.2. Import read-only

IDP import service metadata và resource references vào catalog. Catalog đánh dấu `legacy-managed`, ghi nguồn dữ liệu và `lastSyncedAt`. IDP chỉ đọc provider state, chưa có quyền mutate.

### 17.3. Shadow mode

IDP tạo provisioning/deployment plan từ metadata hiện tại. Team so sánh plan với Terraform/Jenkins behavior. Các khác biệt về network, replicas, secret reference, deployment order và policy được xử lý trước khi cutover.

### 17.4. Chuẩn bị handoff

Team backup Terraform state, xác nhận resource address và lock. Workload identity được tạo và thử kết nối; secret reference mới được kiểm tra. Security reviewer xác nhận policy parity. Support team cập nhật runbook và dashboard.

### 17.5. Cutover

Trong change window, team freeze Jenkins/Terraform mutation, kiểm tra không còn operation chạy dở, import final state và chuyển management mode sang `idp-managed`. Legacy credentials được thu hồi sau khi smoke test và deployment test đạt.

### 17.6. Validation

Developer tạo một release qua IDP. Test xác minh artifact digest, deployment rollout, endpoint readiness, catalog state, secret access, alert và rollback. Service owner xác nhận workflow đáp ứng nhu cầu.

### 17.7. Rollback nếu cần

Nếu IDP không thể deploy do mapping sai, coordinator dừng write path, đánh giá side effect và chỉ mở lại Jenkins sau khi xác nhận state tương thích. Nếu IDP đã thay đổi resource schema không thể đảo ngược, thực hiện roll-forward hoặc migration fix.

### 17.8. Retire pipeline cũ

Sau rollback window và thời gian theo dõi, archive Jenkins job history, xóa scheduled triggers, revoke credential, đóng Terraform automation cũ và cập nhật tài liệu. Giữ audit/history theo retention policy.

## 18. Những sai lầm thường gặp

- **Chạy hai pipeline cùng deploy một service:** tạo race và trạng thái khó dự đoán. Chỉ định writer và management mode.
- **Import catalog rồi cho rằng đã chuyển ownership:** metadata có thể đúng nhưng legacy vẫn có quyền mutation. Handoff quyền thực thi riêng.
- **Đồng bộ hai chiều không có field ownership:** update ghi đè lẫn nhau. Chỉ định source of truth và conflict rules.
- **Cutover không có backup state:** rollback có thể không khôi phục được IaC ownership. Export/backup và kiểm tra restore trước.
- **Chuyển production trước khi shadow test:** lỗi mapping xuất hiện trong giờ release. So sánh plan và policy trước cutover.
- **Giữ credential admin cũ và mới vô thời hạn:** tăng blast radius. Chuyển quyền theo thứ tự và revoke credential cũ.
- **Ép mọi service vào một wave:** bỏ qua criticality và dependency. Chọn cohort theo readiness.
- **Không có migration owner phía consumer:** platform team không biết ai xác nhận kết quả. Gán consumer owner cho từng service.
- **Không hiển thị management mode:** developer gọi nhầm API hoặc tạo resource trùng. Hiển thị mode và action được phép trong catalog.
- **Không tính bridge maintenance:** adapter chuyển tiếp trở thành dependency lâu dài. Gắn owner và retirement condition.
- **Đóng legacy path trước khi inventory đủ:** scheduled job hoặc integration ẩn bị gãy. Quét consumer và theo dõi traffic.
- **Rollback tự động mọi thay đổi:** có thể xóa dữ liệu hoặc resource đã được sử dụng. Đánh giá side effect và chọn roll-forward khi phù hợp.
- **Đo adoption bằng số service chuyển nhãn:** bỏ qua trải nghiệm và chất lượng. Theo dõi time-to-usable, support, reliability và drift.
- **Không thông báo exception expiry:** service legacy tồn tại vô thời hạn. Mỗi exception cần owner, lý do và ngày xem xét.

## 19. Checklist quản lý thời gian cùng tồn tại

Trước khi bắt đầu một migration wave, hãy xác nhận:

- [ ] Đã inventory quy trình, tool, script, resource, dependency và owner hiện hữu.
- [ ] Đã phân loại service theo greenfield, standard, customized, legacy/critical hoặc unsupported.
- [ ] Có baseline về time-to-usable, failure, manual work và support load.
- [ ] Mô hình coexistence được chọn rõ: parallel, shadow, assisted, strangler hoặc wave cutover.
- [ ] Source of truth được chỉ định theo domain và field.
- [ ] Mỗi resource/capability có một writer được phép thực hiện side effect tại một thời điểm.
- [ ] Management mode hiển thị trong catalog và được enforce ở API/control plane.
- [ ] Migration inventory có owner, readiness, dependency, risk, wave và rollback plan.
- [ ] Data/resource import được đối chiếu với provider và IaC state.
- [ ] Secret/identity handoff có rotation, validation và revoke plan.
- [ ] Integration bridge có contract, owner, observability và lifecycle.
- [ ] Policy/security/backup/observability parity được kiểm tra.
- [ ] Consumer team có migration champion, support route và change window.
- [ ] Cutover có freeze, go/no-go criteria, coordinator và rollback/roll-forward decision path.
- [ ] E2E tests xác minh provisioning, deployment, readiness và catalog consistency.
- [ ] Có guardrail cho dual-writer conflict, drift, rollback rate và post-cutover incident.
- [ ] Legacy onboarding được freeze khi IDP đủ khả năng hỗ trợ use case.
- [ ] Retirement inventory gồm credential, jobs, webhook, integration, license và documentation.
- [ ] Audit/history được archive theo retention policy trước khi xóa hệ thống cũ.
- [ ] Metrics theo dõi migration progress, developer outcome và cost of coexistence.
- [ ] Exception legacy có owner, rationale, expiry và review cadence.

Quản lý thời gian cùng tồn tại giữa quy trình cũ và quy trình nền tảng giúp tổ chức chuyển đổi có kiểm soát mà vẫn duy trì hoạt động của service hiện hữu. Điều kiện quan trọng là xác định rõ phạm vi, source of truth, writer ownership và management mode cho từng capability; sau đó chuyển từ visibility/read-only sang shadow, pilot, mở rộng theo wave và retirement. Khi migration có readiness assessment, guardrail, rollback, support và metrics theo outcome, IDP có thể tiếp nhận dần quyền điều phối mà không tạo hai hệ thống cùng điều khiển một tài nguyên hoặc để quy trình cũ tồn tại vô thời hạn.

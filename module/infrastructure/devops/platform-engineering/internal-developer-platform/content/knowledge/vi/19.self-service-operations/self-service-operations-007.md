# Phối hợp thao tác khẩn cấp với nguồn khai báo để tránh bị ghi đè

## Mục tiêu và bối cảnh

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) là một **sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên, triển khai qua golden paths và vận hành bằng service catalog, template, self-service API cùng các chính sách bảo vệ. Phần lớn hệ thống hiện đại được quản lý bằng **nguồn khai báo** (*declarative source of truth*): Git repositories, Helm/Kustomize manifests, Terraform, configuration management, policy bundles hoặc custom resources. Các controller liên tục so sánh trạng thái thực tế với trạng thái mong muốn rồi đưa hệ thống về cấu hình đã khai báo.

Trong incident, on-call đôi khi phải thay đổi trực tiếp trạng thái đang chạy để giảm tác động ngay: rollback deployment, scale workload, chặn traffic, thay config, rotate credential, disable integration hoặc điều chỉnh quota. Nếu thay đổi đó không được phối hợp với nguồn khai báo, **reconciliation có thể tự động ghi đè nó** chỉ vài giây hoặc vài phút sau. Ngược lại, nếu vội vàng đưa trạng thái khẩn cấp vào Git mà không kiểm tra owner/controller, một lần sync có thể áp lại cấu hình nguy hiểm hoặc tạo xung đột với autoscaler/operator.

Chủ đề **“Phối hợp thao tác khẩn cấp với nguồn khai báo để tránh bị ghi đè”** thuộc chương **Vận hành tự phục vụ**. Mục tiêu là xây quy trình giúp developer/on-call xử lý incident nhanh nhưng vẫn giữ được tính nhất quán giữa runtime, desired state, controller và lịch sử thay đổi.

Sau bài học, bạn có thể:

1. Phân biệt **desired state**, **observed/live state**, **last-applied state** và trạng thái do controller trung gian quản lý.
2. Nhận diện nguồn khai báo có thẩm quyền cho từng resource/field và xác định controller đang reconcile.
3. Đánh giá khi nào nên sửa nguồn khai báo trước, khi nào cần emergency live change có kiểm soát.
4. Thiết kế quy trình **snapshot → authorize → coordinate → execute → backport → reconcile → verify**.
5. Tạm dừng hoặc giới hạn reconciliation có phạm vi và thời hạn khi thực sự cần, tránh dừng controller diện rộng.
6. Xử lý xung đột giữa GitOps, Terraform, HPA/KEDA, operator, admission policy và field ownership.
7. Bảo đảm emergency change được ghi nhận, review, đưa về source of truth và có người chịu trách nhiệm.
8. Kiểm thử race conditions, sync loops, stale plans, controller restarts và rollback.
9. Đo thời gian phục hồi, số lần bị overwrite, drift duration và tỷ lệ emergency change được backport đúng hạn.

**Tình huống xuyên suốt:** inventory-api production bị lỗi sau một release. On-call cần rollback ngay về artifact trước đó, nhưng GitOps repository vẫn khai báo version lỗi. Một controller có thể tự đưa version lỗi trở lại. Tình huống thứ hai: notification-worker cần giảm tải khẩn cấp trong khi HPA/KEDA hoặc GitOps đang quản lý replicas. Một lệnh scale trực tiếp có thể bị controller khác ghi đè hoặc gây queue backlog ngoài dự kiến.

Tên service, action ID, lệnh, cấu hình và timestamp trong bài là **ví dụ thiết kế**, cần điều chỉnh theo controller/runtime thực tế của tổ chức.

## 1. Desired state và observed state là hai khái niệm khác nhau

### 1.1. Bốn trạng thái cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Desired state** | Trạng thái được nguồn khai báo yêu cầu | Git khai báo image inventory-api:v42 |
| **Observed/live state** | Trạng thái đang tồn tại trong runtime | Deployment đang chạy image v41 |
| **Last-applied/reconciled state** | Bản cấu hình gần nhất controller đã áp dụng/ghi nhận | GitOps controller sync revision abc123 |
| **Controller-owned state** | Trường hoặc tài nguyên được controller khác liên tục điều chỉnh | HPA điều chỉnh spec.replicas |

Một hệ thống có thể có nhiều desired state ở các tầng khác nhau: Git khai báo Helm values; Helm render Kubernetes manifests; admission mutates object; operator tạo child resources; HPA thay replicas; cloud provider có trạng thái thực. Vì vậy câu hỏi **“nguồn sự thật là file nào?”** thường chưa đủ. Phải biết **ai sở hữu resource và ai sở hữu từng field**.

### 1.2. Reconciliation loop

~~~mermaid
flowchart LR
    Source["Declarative source"] --> Controller["Reconciliation controller"]
    Controller --> Desired["Desired object/config"]
    Desired --> Runtime["Live runtime"]
    Runtime --> Observe["Observed state"]
    Observe --> Diff["Compare desired vs observed"]
    Diff --> Controller
    Runtime --> Metrics["Health / SLI / events"]
    Metrics --> Operator["Human incident operator"]
    Operator --> Emergency["Emergency live change"]
    Emergency --> Runtime
~~~

Controller có thể tiếp tục reconcile sau emergency live change. Nếu source vẫn khai báo giá trị cũ, live change chỉ là **drift tạm thời** và có thể bị đưa ngược lại.

Reconciliation không phải lỗi; đó là cách hệ thống bảo đảm trạng thái hội tụ. Lỗi nằm ở việc thực hiện thay đổi khẩn cấp mà **không điều phối với cơ chế đang quản lý trạng thái đó**.

### 1.3. Ví dụ version bị ghi đè

| Thời điểm | Git desired state | Live state | Sự kiện |
|---|---|---|---|
| T0 | v42 | v42 | Hệ thống bình thường |
| T1 | v42 | v42 | Release v42 gây lỗi |
| T2 | v42 | v41 | On-call rollback live về v41 |
| T3 | v42 | v41 | Service tạm ổn |
| T4 | v42 | v42 | GitOps sync áp lại desired version lỗi |
| T5 | v42 | v42 | Incident tái diễn |

Rollback live đã giúp trong ngắn hạn nhưng **không thay đổi desired state**. Nếu không cập nhật nguồn khai báo hoặc điều phối controller, hệ thống có thể quay lại lỗi.

### 1.4. Declarative source không nhất thiết chỉ là Git

Các nguồn thường gặp:

- Git repository với manifests/Helm/Kustomize values.
- Terraform/OpenTofu configuration và state.
- Configuration management như Ansible hoặc hệ thống quản lý OS.
- Platform API/portal lưu resource spec.
- Custom Resource và operator.
- Policy engine/admission controller.
- HPA/KEDA/autoscaler dựa vào metrics.
- Secret manager hoặc certificate controller.
- Cloud control plane có resource policy riêng.

Một tài nguyên có thể được quản lý bởi nhiều lớp; cần tìm **nguồn có thẩm quyền và ranh giới field ownership** trước khi sửa.

## 2. Xác định source of truth và controller đang sở hữu

### 2.1. Service catalog là điểm bắt đầu, không phải bằng chứng cuối cùng

Catalog nên cho biết:

- Service owner/team, environment, criticality và runtime.
- Repository/config path hoặc resource reference đã đăng ký.
- Deployment/GitOps application/Helm release/Terraform workspace liên quan.
- Controller/operator chịu trách nhiệm reconcile.
- On-call, escalation và runbook.
- Những field do autoscaler, operator hoặc runtime control quản lý.
- Quy trình emergency change và yêu cầu backport.

Catalog có thể stale. Trước incident action, resolver phải kiểm tra resource thực và controller đang gắn với nó; không tin repository URL hoặc label được nhập thủ công.

### 2.2. Ownership theo resource và theo field

Một resource không nhất thiết có một controller duy nhất. Ví dụ Kubernetes Deployment:

| Field/resource | Chủ sở hữu có thể là | Điều cần kiểm tra |
|---|---|---|
| spec.template.spec.containers[].image | GitOps/Helm | Repository revision và sync policy |
| spec.replicas | HPA/KEDA hoặc GitOps nếu không có autoscaler | Controller đang ghi field này? |
| status.* | Kubernetes controller | Không chỉnh trực tiếp như desired config |
| ConfigMap data | GitOps, config operator hoặc application workflow | Nguồn khai báo và rollout dependency |
| Secret data | External secret manager/controller | Nguồn secret, rotation và sync interval |
| Service/Ingress routing | GitOps, service mesh, traffic controller | Có nhiều controller cùng quản lý không? |
| Pod child resources | Deployment/StatefulSet/Job controller | Thay Pod trực tiếp thường không bền |

Bảng chỉ minh họa. Field manager, server-side apply và ownership thực tế phụ thuộc manifest, API operation và controller. **Không tự kết luận ownership chỉ từ file YAML hoặc tên app**.

### 2.3. Một resource có nhiều vòng reconcile

Ví dụ notification-worker:

~~~mermaid
flowchart TD
    Git["Git: Helm values / worker config"] --> GitOps["GitOps controller"]
    GitOps --> Deploy["Deployment / ScaledObject"]
    KEDA["KEDA ScaledObject"] --> HPA["Generated HPA"]
    HPA --> Replicas["Deployment replicas"]
    Operator["Platform operator"] --> Deploy
    Deploy --> Pods["Worker Pods"]
    Queue["Queue lag / metrics"] --> KEDA
    Pods --> Queue
~~~

GitOps có thể quản lý Deployment template; KEDA tạo hoặc quản lý HPA; HPA điều chỉnh replicas. Một lệnh scale trực tiếp có thể bị HPA điều chỉnh ngay sau đó. Sửa Git values không đúng nơi có thể khiến operator render lại giá trị khác. Trước thao tác, phải tìm **writer thực tế của field đang thay đổi**.

### 2.4. Nguồn khai báo có thể phân cấp

Một chuỗi cấu hình có thể là:

**Portal request → platform API → Git commit → Helm values → rendered manifest → Kubernetes object → operator-generated child → runtime state**

Cần phân biệt:
- **User intent:** yêu cầu người dùng.
- **Platform desired spec:** cấu hình platform lưu/ủy quyền.
- **Repository desired state:** nội dung Git được controller theo dõi.
- **Rendered/effective manifest:** kết quả template/overlay.
- **Live object:** trạng thái API server.
- **Runtime behavior:** process/traffic thực tế.

Nếu platform API là nguồn khai báo chính, việc commit vào repo khác có thể tạo một nguồn thứ hai gây xung đột. IDP phải công bố **đường đi thay đổi chính thức** và chỉ rõ source authoritative cho từng resource.

## 3. Vì sao emergency change thường bị ghi đè?

### 3.1. Những kiểu conflict thường gặp

| Emergency change | Nguồn khai báo/controller còn giữ giá trị cũ | Hậu quả |
|---|---|---|
| Rollback image trực tiếp | GitOps vẫn khai báo image mới lỗi | Version lỗi được áp lại |
| Scale replicas xuống | GitOps/HPA/KEDA giữ desired capacity khác | Replicas tăng lại hoặc dao động |
| Sửa ConfigMap live | Helm/GitOps còn config cũ | Config cũ được sync lại |
| Chặn traffic bằng live rule | Ingress/mesh policy controller reconcile | Traffic mở lại ngoài dự kiến |
| Thay Secret trực tiếp | External Secrets controller | Secret cũ được đồng bộ trở lại |
| Thay cloud firewall rule | Terraform/IaC vẫn khai báo rule cũ | Rule nguy hiểm xuất hiện lại |
| Sửa database parameter trực tiếp | Managed DB config workflow | Parameter bị reset hoặc restart |
| Patch operator-managed CR | Operator reconcile theo spec cũ | Child resource trở lại trạng thái trước |
| Tắt scheduled job live | Scheduler definition trong Git vẫn enabled | Job chạy lại |
| Tạm tắt policy | Policy bundle vẫn khai báo enforce | Policy được bật lại hoặc drift bị báo |

### 3.2. Hai hướng rủi ro ngược nhau

1. **Emergency change bị overwrite:** live state được thay nhanh, nhưng controller tiếp tục áp source cũ.
2. **Source update áp lại state nguy hiểm:** người xử lý vội vàng commit giá trị sai hoặc chưa xác minh, controller tự phân phối tới nhiều resource.

Cả hai đều là vấn đề **coordination**, không đơn giản là “GitOps đang làm phiền”. Nguồn khai báo có thể đang bảo vệ hệ thống khỏi một live patch thiếu review; ngược lại, desired state có thể lỗi thời so với tình huống incident.

### 3.3. Drift không phải lúc nào cũng là lỗi

Một số drift có chủ đích và được chấp nhận tạm thời trong incident. Nhưng cần phân loại:

- **Expected emergency drift:** thay đổi đã được authorize, có TTL/owner và backport deadline.
- **Unintentional drift:** thay đổi ngoài quy trình hoặc controller/provider tự tạo khác biệt.
- **Controller-owned dynamic state:** replicas do HPA, status do operator; không nên ép source tĩnh ghi đè.
- **Unknown drift:** chưa xác định nguồn/actor, cần điều tra trước khi reconcile.

Không tự động “sửa drift” khi chưa biết nguồn thay đổi. Một sync có thể phá recovery đang diễn ra.

## 4. Chọn chiến lược: source-first hay emergency live-first?

### 4.1. Source-first — thay nguồn khai báo trước

Ưu tiên khi:

- Incident cho phép đủ thời gian qua review/commit/deploy.
- Source pipeline hoạt động và có thể đưa thay đổi tới runtime đủ nhanh.
- Không cần vượt controller đang lỗi hoặc pipeline không khả dụng.
- Thay đổi có phạm vi nhiều resource và cần audit/review.
- Action là config, capacity hoặc routing có thể biểu diễn rõ trong desired state.

Ưu điểm: source và runtime có cùng ý định, không tạo drift kéo dài. Hạn chế: pipeline, approvals, sync interval hoặc controller có thể quá chậm trong incident nghiêm trọng.

### 4.2. Emergency live-first — thay runtime trước, nhưng phải điều phối

Có thể cần khi:
- Cần giảm tác động ngay trước khi source pipeline kịp chạy.
- GitOps/controller đang lỗi hoặc không thể sync an toàn.
- Action khẩn cấp có contract cho live execution.
- Incident commander/on-call được ủy quyền và policy cho phép.
- Có cách ghi nhận, kiểm soát drift, cập nhật source và xác minh sau đó.

Live-first không phải bypass không giới hạn. Cần **pre-authorized action, target scope, TTL/owner, evidence và backport deadline**.

### 4.3. Decision matrix

| Điều kiện | Hướng xử lý |
|---|---|
| Pipeline source khỏe, action không quá gấp | Source-first, theo dõi reconciliation |
| Pipeline chậm nhưng incident cần giảm impact ngay | Emergency live-first có lease, owner và backport |
| Controller đang áp cấu hình gây hại lặp lại | Điều phối pause/suspend hẹp hoặc sửa source nhanh; tránh sync loop |
| Không xác định controller/owner | Dừng thao tác tự phục vụ, escalate platform owner |
| Thay đổi dữ liệu không thể đảo | Workflow data recovery riêng, approvals và snapshot |
| Live patch có thể bị overwrite trước khi source cập nhật | Phải phối hợp controller trước hoặc dùng adapter hỗ trợ atomic workflow |
| Nhiều source khai báo xung đột | Giải quyết ownership trước khi apply |

### 4.4. Không chọn live-first chỉ vì nhanh hơn một vài thao tác

Một lần patch nhanh nhưng sau đó controller ghi đè có thể tạo incident thứ hai. Cần tính **thời gian tới trạng thái ổn định**, gồm backport, reconcile và verification, chứ không chỉ thời gian tới lệnh đầu tiên.

## 5. Quy trình incident có phối hợp với nguồn khai báo

### 5.1. Chuỗi thao tác chuẩn

~~~mermaid
flowchart TD
    Start["Incident / urgent need"] --> Scope["Xác định target, owner, action"]
    Scope --> Source["Tìm source of truth và controllers"]
    Source --> Snapshot["Snapshot desired/live/revision/field ownership"]
    Snapshot --> Plan["Chọn source-first hoặc emergency live-first"]
    Plan --> Auth["Incident authorization + change scope"]
    Auth --> Coordinate["Phối hợp sync/reconcile/autoscaler"]
    Coordinate --> Apply["Apply bounded emergency action"]
    Apply --> Observe["Verify runtime and customer impact"]
    Observe --> Backport["Đưa thay đổi vào authoritative source"]
    Backport --> Reconcile["Resume/trigger reconciliation có kiểm soát"]
    Reconcile --> Verify["Verify desired = effective where expected"]
    Verify --> Close["Audit, close exception, aftercare"]
~~~

Các bước có thể chạy song song khi không xung đột, nhưng **ownership, snapshot và authorization phải có trước thao tác có side effect**. Không để backport thành việc “sẽ làm sau” không có owner/deadline.

### 5.2. Trước khi thay đổi live state

Ghi lại:

- Incident/change ID, severity, incident commander và người thực hiện.
- Resource identity/UID, environment, cluster/region và owner.
- Current desired revision, live revision và observed values.
- Source repository/path/workspace/platform object.
- Controller(s), sync policy, interval, last reconcile và pending operation.
- Field ownership hoặc managed fields nếu có.
- Action, parameters, scope, expected duration và rollback.
- Những consumer/dependency có thể bị ảnh hưởng.
- Backport owner, deadline và điều kiện resume reconcile.

Nếu không biết controller nào sẽ ghi field, **không patch live như một thao tác self-service thường**. Cần escalation để xác minh trước.

### 5.3. Xác định và điều phối controller

Có thể cần:
- Chặn sync của đúng application/resource trong một khoảng ngắn.
- Dùng action/annotation/maintenance mechanism được controller hỗ trợ.
- Sửa source trước rồi trigger sync có kiểm soát.
- Thay đổi cấu hình autoscaler/operator thông qua nguồn sở hữu chúng.
- Giữ controller hoạt động nhưng exclude đúng field/resource theo supported contract.
- Nếu không thể cô lập, không tự ý suspend controller diện rộng; dùng incident commander/platform owner.

Không có một lệnh pause chung cho mọi GitOps/IaC controller. Cơ chế pause/suspend và phạm vi ảnh hưởng phụ thuộc công cụ, phiên bản, CRD và tổ chức. Bài học quan trọng là **đọc trạng thái và xác minh phạm vi trước khi pause**, đồng thời đặt thời hạn tự resume/owner.

### 5.4. Chỉ pause khi thật sự cần và có guardrails

Nếu controller đang liên tục áp lại cấu hình gây hại, pause hẹp có thể ngăn sync loop trong lúc sửa source. Nhưng trước đó phải:

1. Xác định chính xác application/resource/field cần tạm ngưng.
2. Xác nhận không có child resources hoặc shared services cần controller đó.
3. Ghi state và revision hiện tại.
4. Chỉ định người chịu trách nhiệm và expiry/timebox.
5. Duy trì monitor drift và những thay đổi khác bị ngừng reconcile.
6. Có điều kiện resume và rollback.
7. Ghi audit event cho pause, resume và kết quả.

Pause một controller toàn cluster có thể làm hàng loạt workload ngừng nhận thay đổi bảo mật hoặc recovery. **Không coi pause là một cách khóa an toàn nếu blast radius của chính pause chưa được đánh giá.**

### 5.5. Emergency change phải có scope và thời hạn

Một exception record có thể bao gồm:
- incidentId, changeId, actor, approver.
- sourceRef, resourceUid, controllerRef, fieldScope.
- livePatchRef, before/after diff và lý do.
- startedAt, expiresAt, backport deadline.
- expectedReconcileBehavior, pause state và resume owner.
- verificationPlan, rollbackPlan, residual risks.

Khi expiry tới, hệ thống không nên tự động revert một thay đổi có thể gây hại. Nó nên **báo quá hạn, chặn mở rộng exception và yêu cầu owner quyết định backport/resume/revert** theo policy. Automatic rollback chỉ phù hợp khi action có compensation được chứng minh an toàn.

## 6. Phối hợp với GitOps controller

### 6.1. GitOps liên tục so sánh source với cluster

GitOps controller thường theo dõi repository revision, render manifests và reconcile tài nguyên trên cluster. Một số hệ thống hỗ trợ automated sync, self-heal, prune hoặc health assessment. Khi emergency live patch xảy ra, controller có thể:

- Phát hiện drift và tự đưa field về giá trị trong Git.
- Áp lại một manifest hoàn chỉnh, ảnh hưởng field không liên quan nếu ownership chưa rõ.
- Prune resource không còn trong source.
- Tiếp tục retry sync sau khi lần áp trước thất bại.
- Báo OutOfSync/Drift nhưng chưa tự sửa, tùy cấu hình.

Không suy behavior chỉ từ tên sản phẩm. Hãy kiểm tra **sync policy, self-heal, prune, retry, ignore-diff rules, health status và controller version** của application cụ thể.

### 6.2. Source-first cho rollback release

Nếu source pipeline hoạt động và có thể phục hồi đủ nhanh, thay artifact/config trong repository authoritative, review theo emergency change policy rồi trigger sync. Trước khi merge:

1. Xác minh revision/artifact trước đó còn hợp lệ.
2. Kiểm tra compatibility với schema/config đã triển khai.
3. Render manifests/Helm output và inspect diff.
4. Xác định resources bị thay, không chỉ image field.
5. Gắn incident/change reference và approver.
6. Theo dõi controller sync và runtime rollout.
7. Kiểm tra SLI/business outcome sau apply.

Source-first tránh tạo một live drift không cần thiết. Tuy nhiên, một commit đúng cú pháp vẫn có thể làm hỏng production; cần review **effective rendered change**.

### 6.3. Emergency live-first khi GitOps đang ghi đè

Nếu incident yêu cầu rollback trước khi pipeline hoàn tất, có thể cần điều phối:

1. Ghi source revision và live revision.
2. Xác định application/resource chính xác đang reconcile.
3. Kiểm tra controller có self-heal/retry hay không.
4. Nếu cần, pause/suspend **phạm vi nhỏ nhất được công cụ hỗ trợ**.
5. Áp live change có giới hạn và xác minh ngay.
6. Cập nhật source authoritative để biểu diễn trạng thái mong muốn mới.
7. Kiểm tra rendered diff và ownership.
8. Resume/trigger reconcile có kiểm soát.
9. Xác minh controller hội tụ về version đúng, không tái áp version lỗi.
10. Đóng exception và giữ evidence.

Pause/suspend không phải bắt buộc trong mọi emergency change. Nếu source có thể được sửa nhanh hơn hoặc controller không tự heal field đó, pause có thể không cần thiết.

### 6.4. Pause/suspend có blast radius riêng

Khi tạm dừng một GitOps reconciliation, có thể các thay đổi bảo mật, certificate, policy hoặc recovery khác cũng bị chậm. Cần kiểm tra:

- Pause ở application, kustomization, helm release hay controller cấp cluster?
- Child resources và dependencies có tiếp tục được quản lý?
- Có prune/sync operation nào đang chạy dở?
- Controller có tiếp tục xử lý source revision mới không?
- Khi resume, có một đợt sync lớn áp nhiều thay đổi cùng lúc không?
- Có auto-resume/expiry và alert khi pause quá hạn?
- Ai được phép pause và ai phải approve?

Chỉ sử dụng cơ chế pause được controller hỗ trợ và đã kiểm thử. Không tự xóa finalizer, scale controller về zero hoặc thay controller deployment để chặn sync nếu chưa có quy trình platform được duyệt.

### 6.5. Ignore differences có thể che drift thật

Một số GitOps controller hỗ trợ bỏ qua diff cho field được controller khác quản lý, ví dụ replicas do HPA. Đây là cấu hình cần **scope chính xác**. Ignore-diff rộng có thể che drift nguy hiểm hoặc thay đổi ngoài ý muốn. Ghi rõ:

- Resource group/kind/name và field path.
- Controller sở hữu field đó.
- Lý do và thời hạn/điều kiện review.
- Cách chứng minh controller thực sự quản lý field.
- Những field khác vẫn phải được reconcile.
- Test đảm bảo không bỏ qua cả resource hoặc spec rộng hơn dự kiến.

Ignore diff không phải giải pháp chung để giữ emergency patch mãi mãi.

## 7. Kubernetes: field ownership, HPA và operator

### 7.1. Xác định ai ghi field

Trong Kubernetes, nhiều controller cùng tác động một resource. Ví dụ replicas có thể do Deployment manifest, HPA hoặc KEDA-managed HPA điều chỉnh; status do controller cập nhật; admission webhook có thể mutate Pod spec. Cần kiểm tra:

- Owner references và controller chain.
- Managed fields/field manager nếu dùng server-side apply.
- HPA/KEDA target và metrics.
- GitOps sync settings.
- Operator custom resource và generated children.
- Admission mutation/defaulting và policy.
- Runtime rollout status và actual Pods.

ManagedFields giúp hiểu field manager nhưng **không phải ranh giới bảo mật hoặc bằng chứng duy nhất**. Controller có thể dùng client-side apply, patch hoặc update khiến ownership thể hiện khác nhau.

### 7.2. Không scale Deployment trực tiếp nếu autoscaler sở hữu replicas

Giả sử HPA đang điều khiển replicas. Một lệnh scale trực tiếp có thể chỉ tạm thay số replicas; HPA sẽ tính lại theo metrics và ghi giá trị khác. Cách phối hợp đúng phụ thuộc mục tiêu:

- Nếu cần **giảm tải tạm thời**, xem có thể điều chỉnh HPA min/max hoặc scaling behavior qua nguồn khai báo/adapter được hỗ trợ không.
- Nếu KEDA đang quản lý scale từ queue, kiểm tra ScaledObject, activation threshold, cooldown và fallback behavior.
- Nếu cần ngừng consumer để bảo vệ downstream, có thể cần graceful drain/maintenance mode riêng thay vì chỉ giảm replicas.
- Nếu autoscaler không thể giữ desired override có thời hạn, đừng patch replicas rồi hy vọng nó tồn tại.

Ví dụ minh họa về ownership:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: notification-worker
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: notification-worker
  minReplicas: 4
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
~~~

Đây chỉ là ví dụ HPA. Nếu cần temporary capacity cap, thay đổi **HPA source/managed resource** qua workflow được hỗ trợ, gắn incident, expiry và backport. Khi restore min/max cũ, đánh giá queue lag và capacity trước khi tăng lại.

### 7.3. HPA không phải controller duy nhất có thể ghi đè

KEDA có thể tạo HPA từ ScaledObject; operator có thể render Deployment; platform operator có thể tạo child resources; admission policy có thể thay giá trị lúc create/update. Thay đổi sai lớp có thể bị ghi đè hoặc tạo hai controller tranh nhau.

Một nguyên tắc: **thay nguồn của controller đang sở hữu field**, không thay output của nó, trừ khi action adapter có cơ chế override được hỗ trợ và có TTL.

### 7.4. Server-side apply và field conflicts

Server-side apply quản lý ownership theo field manager. Nếu hai manager cùng áp một field, API server có thể báo conflict. Cần:

- Đọc managedFields và xác định manager hiện tại.
- Xác định nguồn authoritative và quy trình handoff.
- Không dùng force-conflicts như nút “cứ ghi đè”.
- Nếu chuyển ownership, cập nhật controller/source để tránh manager cũ lấy lại field.
- Kiểm tra các lần reconcile tiếp theo.
- Ghi field ownership transition trong audit.

Force apply có thể giải quyết conflict ở API server nhưng **không thay đổi logic của controller cũ**. Manager cũ có thể ghi field lại trong vòng reconcile tiếp theo.

### 7.5. Patch Pod/child resource thường không phải giải pháp bền

Pod do Deployment/StatefulSet/Job quản lý có thể bị recreate từ template. Patch trực tiếp một Pod có thể biến mất khi reschedule/restart; controller tiếp tục tạo Pod theo template cũ. Nếu emergency change liên quan image, env, volume, security context hoặc resource limits, xác định template/source owner thay vì sửa một instance rồi tưởng toàn workload đã được xử lý.

### 7.6. Status, spec và runtime state

Không sửa status fields như thể đó là desired state. Controller cập nhật status để phản ánh observed conditions. Khi cần khôi phục, thay spec/managed configuration qua nguồn có thẩm quyền và quan sát status hội tụ. Nếu custom resource/operator có semantics riêng, dùng action/API chính thức của operator và runbook của platform owner.

## 8. Terraform/IaC và drift ở cloud resources

### 8.1. Live change trên cloud console có thể bị IaC ghi đè

Một on-call có thể đổi firewall rule, database parameter, instance size, route hoặc autoscaling limit trực tiếp trong cloud console. Terraform/OpenTofu configuration vẫn giữ giá trị cũ. Lần plan/apply sau có thể:

- Đưa cấu hình cũ trở lại.
- Thay hoặc recreate resource tùy provider/schema.
- Phát hiện drift nhưng đề xuất thay đổi khác với ý định emergency.
- Thay resource phụ thuộc vì dependency graph hoặc state đã đổi.

Không dùng console change như một cách “sửa nhanh rồi quên”. Ghi provider resource ID, workspace, state lineage/serial, configuration revision và người sở hữu.

### 8.2. Quy trình an toàn với Terraform/OpenTofu

1. Xác định workspace, backend, state lock và module/source owner.
2. Lưu change/incident ID, provider resource ID và trạng thái trước thay đổi.
3. Đánh giá live state và cấu hình hiện tại bằng quy trình plan/refresh đã được tổ chức chuẩn hóa.
4. Xác định proposed diff, replacement/destruction và dependency effects.
5. Nếu emergency live change đã diễn ra, reconcile configuration để phản ánh desired state được duyệt.
6. Tạo plan mới và review đầy đủ trước apply.
7. Không sửa state file bằng tay để “xóa drift”.
8. Sau apply, xác minh provider state và các resource phụ thuộc.
9. Lưu plan reference, commit, apply identity và provider operation evidence.

State refresh, plan và apply có semantics khác nhau giữa phiên bản/provider. Không áp một lệnh tổng quát trong incident mà chưa biết backend lock, provider behavior và quy trình nội bộ.

### 8.3. State không phải desired configuration

Terraform state ánh xạ resource addresses với remote objects và attributes đã biết; configuration mô tả desired resources. Sửa state không đồng nghĩa sửa configuration. Import/move/refresh-only workflows có thể cần thiết khi resource được tạo ngoài Terraform, nhưng phải có review và kế hoạch tránh destroy/recreate.

Không tự xóa state entry để làm plan “sạch”. Điều đó có thể khiến lần apply tiếp theo coi resource hiện hữu là chưa được quản lý và tạo hành động nguy hiểm.

### 8.4. Emergency exception với IaC

Một exception record nên gắn:
- Workspace/backend và module source revision.
- Resource address và provider resource ID.
- Live change diff và provider operation reference.
- Configuration source cần backport.
- State version/lock context nếu liên quan.
- Người review, người apply và backport deadline.
- Plan artifact/hash và kết quả apply/verification.

Nếu resource bị thay đổi ngoài IaC, **đối chiếu remote state và configuration** trước khi apply. Không để một plan stale được duyệt trước incident áp sau emergency change.

## 9. Secret, certificate và policy controller

### 9.1. Secret live patch có thể bị external controller đồng bộ lại

Một secret có thể được tạo từ Vault/secret manager, External Secrets operator, cloud secret store hoặc sealed/encrypted Git source. Nếu sửa Kubernetes Secret trực tiếp trong incident nhưng source bên ngoài vẫn giữ secret cũ, controller có thể đồng bộ lại. Điều này có thể làm credential vừa rotate bị thay ngược và service mất kết nối.

Phải xác định:
- Secret source và owner.
- Refresh/reconcile interval và event trigger.
- Consumer reload behavior.
- Có dual credential/overlap window không.
- Cách revoke bản cũ và xác minh consumer chuyển sang bản mới.
- Audit evidence không chứa plaintext secret.

### 9.2. Credential compromise cần xử lý security và availability cùng lúc

Khi secret bị lộ, mục tiêu bảo mật có thể yêu cầu revoke ngay cả khi consumer chưa migrate. Đây là incident đặc biệt: **không trì hoãn revoke chỉ để tránh drift**, nhưng phải phối hợp source và consumers để không vô tình đồng bộ lại secret đã lộ.

Một quy trình có thể:
1. Incident commander/security xác nhận phạm vi credential.
2. Revoke hoặc disable credential cũ theo emergency policy.
3. Tạo credential mới tại secret manager authoritative.
4. Cập nhật consumer references/rollout.
5. Xác minh consumers dùng credential mới.
6. Cập nhật Git/platform desired references, không commit secret plaintext.
7. Kiểm tra external secret controller không sync lại giá trị cũ.
8. Lưu provider audit refs và kiểm tra evidence redaction.

### 9.3. Policy bundles và admission controls

Một incident operator có thể muốn tắt policy để cho phép recovery. Nhưng policy controller có thể reconcile lại; hoặc một policy exception quá rộng mở lỗ hổng cho resource khác. Nên ưu tiên **exception có scope, thời hạn, approver và target cụ thể**, nếu policy engine hỗ trợ. Ghi lý do, policy version, exception ID, expiry và người chịu trách nhiệm xóa/revert exception.

Không xóa policy toàn cluster hoặc tắt admission webhook để sửa một workload riêng nếu chưa có emergency procedure được duyệt.

## 10. Backport emergency change về nguồn khai báo

### 10.1. Backport là bước bắt buộc của live-first

Emergency live change chỉ là một ngoại lệ có thời hạn nếu source vẫn chưa phản ánh ý định mới. Backport cần diễn ra **trong cùng incident workflow**, có owner và deadline, không phải task tùy chọn sau khi incident đóng.

Các bước:

1. Xác định source authoritative đúng resource/field.
2. Chuyển live diff thành thay đổi khai báo tương đương.
3. Render/validate cấu hình và kiểm tra policy.
4. Gắn incident/change reference và bằng chứng trước/sau.
5. Review/approve theo emergency change process.
6. Merge/commit vào branch/revision mà controller theo dõi.
7. Xác minh controller đã nhận đúng revision.
8. Reconcile có kiểm soát và kiểm tra không có rollback ngoài ý muốn.
9. Đóng drift exception và ghi commit/provider references.

### 10.2. Không backport mọi trạng thái live một cách mù quáng

Live state có thể chứa giá trị do autoscaler, operator, scheduler hoặc admission mutation tạo ra. Không đưa toàn bộ snapshot live vào Git. Chỉ backport **ý định thuộc field/source ownership của team**. Ví dụ replicas hiện tại do HPA quyết định không nên được ghi thành số tĩnh vào Deployment nếu autoscaler vẫn là owner.

### 10.3. Emergency commit cần review phù hợp

Review có thể rút gọn theo incident policy nhưng vẫn cần:
- Người thực hiện và người review/approver phù hợp.
- Scope/diff rõ, không kèm thay đổi ngoài incident.
- Validation/rendered manifest hoặc plan.
- Rollback/recovery plan.
- Liên kết incident, evidence và owner.
- Thời điểm commit và controller sync.

Không dùng shared Git credential vô danh nếu cần truy trách nhiệm. Commit author, committer, CI identity và provider identity có thể khác nhau; audit cần liên kết chúng.

### 10.4. Khi chưa thể backport ngay

Có thể còn blocker như Git provider outage, branch protection, conflict hoặc source owner chưa sẵn sàng. Khi đó:

- Ghi exception với explicit expiry, owner và deadline.
- Giữ drift monitor và cảnh báo overwrite risk.
- Xác định controller có tiếp tục reconcile hay cần pause hẹp.
- Duy trì bản diff đã kiểm chứng và bằng chứng.
- Thông báo người trực kế tiếp/incident commander.
- Escalate nếu quá hạn; không để exception tự biến thành cấu hình thường trực.

**Không resume reconcile mù** nếu source cũ sẽ tái áp lỗi. Cũng không giữ controller paused vô hạn để né backport.

## 11. API và state machine cho emergency change

### 11.1. Emergency operation record

~~~yaml
# Schema minh họa do IDP thiết kế.
emergencyChange:
  changeId: EMG-580
  incidentId: INC-321
  actor: user:oncall-42
  approver: user:incident-commander
  target:
    serviceId: inventory-api
    environment: production
    resourceUid: deployment-uid-502
  declarativeOwner:
    system: gitops
    sourceRef: repo/platform-services/inventory-api
    revision: abc123
    controllerRef: gitops-app/inventory-production
    fieldScope:
      - spec.template.spec.containers[0].image
  liveChange:
    action: rollback-release
    before: image-v42
    after: image-v41
    providerOperationRef: rollout-ops-91
  coordination:
    reconciliationPaused: false
    pauseExpiresAt: null
    backportOwner: team-inventory
    backportDeadline: "2027-02-01T10:00:00Z"
  verification:
    runtimeHealthy: PENDING
    sourceUpdated: PENDING
    reconcileVerified: PENDING
  state: AUTHORIZED
~~~

Các field chỉ minh họa. Không lưu credential hoặc secret value trong record. SourceRef và resource IDs phải được phân quyền khi hiển thị.

### 11.2. State machine

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> AUTHORIZED: incident policy and approval
    REQUESTED --> DENIED: out of scope
    AUTHORIZED --> SNAPSHOTTED: source/live/controller captured
    SNAPSHOTTED --> COORDINATED: reconcile plan decided
    COORDINATED --> APPLIED: bounded live/source action
    APPLIED --> VERIFIED: runtime effect checked
    VERIFIED --> BACKPORTED: authoritative source updated
    BACKPORTED --> RECONCILING: controller resumed/triggered
    RECONCILING --> CLOSED: desired/effective verified
    APPLIED --> REMEDIATION_REQUIRED: partial/failure
    VERIFIED --> BACKPORT_PENDING: source unavailable
    BACKPORT_PENDING --> BACKPORTED: owner completes update
    BACKPORT_PENDING --> ESCALATED: deadline exceeded
    RECONCILING --> REMEDIATION_REQUIRED: overwrite/conflict
    REMEDIATION_REQUIRED --> RECONCILING: recovery and retry
    DENIED --> [*]
    CLOSED --> [*]
    ESCALATED --> [*]
~~~

State **CLOSED** chỉ khi desired state và effective state khớp theo ownership contract, hoặc exception được đóng theo quy trình có lý do và owner. Nếu source không khả dụng, giữ BACKPORT_PENDING/ESCALATED, không giả vờ hoàn tất.

### 11.3. API tạo emergency change

~~~http
POST /platform/v1/emergency-changes
Content-Type: application/json

{
  "incidentId": "INC-321",
  "serviceId": "inventory-api",
  "environment": "production",
  "resourceRef": "deployment/dep-502",
  "actionId": "deployment.rollback",
  "parameters": {
    "targetRevision": "release-v41"
  },
  "reason": "v42 causes elevated 5xx",
  "sourceRef": "repo/platform-services/inventory-api",
  "backportDeadline": "2027-02-01T10:00:00Z"
}

HTTP/1.1 202 Accepted
Location: /platform/v1/emergency-changes/EMG-580
~~~

Endpoint là API giả định của IDP. Backend phải xác minh resource ownership, incident, actor/approver, sourceRef/controller mapping và action policy. Client không được tự khai sourceRef để ghi vào repo tùy ý.

### 11.4. Không cho client điều khiển tùy tiện việc pause controller

Một endpoint riêng nếu có nên nhận **controller reference đã resolve**, phạm vi pause được hỗ trợ, reason, expiry và approver. Backend kiểm tra blast radius của pause và chỉ gọi adapter được phép. Không cung cấp một boolean kiểu disableReconcile cho mọi resource.

## 12. Xác minh sau thay đổi và đóng drift exception

### 12.1. Bốn lớp xác minh

1. **Live/runtime:** đúng image/config/capacity đang chạy; Pods/instances ready; không còn rollout pending.
2. **Source:** repository/platform spec đã phản ánh intended change; commit/revision có thể truy xuất.
3. **Controller:** controller đã reconcile đúng revision; không còn sync loop hoặc pending conflict.
4. **Business/reliability:** SLI, queue lag, error rate, transaction behavior và dependency health đã ổn định.

Không đánh đồng source commit với controller sync; cũng không đánh đồng controller sync với business recovery.

### 12.2. Kiểm tra drift sau reconcile

Một drift check hữu ích phải phân biệt:
- Drift được phép do autoscaler/runtime-owned fields.
- Drift khẩn cấp đang chờ backport.
- Drift không rõ nguồn/owner.
- Drift policy violation.
- Difference do defaulting/admission mutation.
- Resource không còn trong source và có thể bị prune.

Không bắt buộc byte-for-byte equality giữa Git và live object. Cần so sánh **effective desired fields theo ownership contract**, bỏ qua status/dynamic fields hợp lệ và ghi rõ những gì không so sánh.

### 12.3. Resume reconciliation an toàn

Trước khi resume/trigger sync:
1. Kiểm tra source revision đã được review/merge.
2. Render output và inspect full diff.
3. Xác nhận controller target và scope.
4. Kiểm tra child resources/operator/autoscaler interactions.
5. Đánh giá resource health và incident state.
6. Chạy preflight/policy lại.
7. Resume/trigger theo cách được hỗ trợ.
8. Quan sát sync, health, drift và SLI.
9. Nếu controller áp lại state sai, pause escalation theo runbook và chuyển REMEDIATION_REQUIRED.

### 12.4. Đóng exception có bằng chứng

Để đóng emergency change, lưu:
- Incident/change ID và người quyết định.
- Snapshot desired/live trước/sau.
- Diff live patch và source commit.
- Controller pause/resume events nếu có.
- Provider operation ID và runtime verification.
- Drift result theo field ownership.
- Backport/review references.
- SLI/business outcome và residual risk.
- Exception expiry closure và owner sign-off.

Nếu có field không thể đưa về source ngay (ví dụ dynamic autoscaler output), ghi rõ controller owner và expected state semantics; không tạo một exception vô hạn.

## 13. Case study A — Rollback inventory-api mà GitOps không ghi đè

### 13.1. Tình huống

Release v42 của inventory-api làm error rate tăng mạnh. On-call xác định v41 là artifact gần nhất tương thích. Live Deployment hiện đang v42; GitOps application vẫn theo dõi revision có image v42 và automated self-heal.

Nếu on-call chỉ chạy live rollback, controller có thể đưa v42 trở lại. Nếu họ chỉ pause GitOps nhưng không update source, hệ thống vẫn drift và người trực sau không biết trạng thái mong muốn nào đúng.

### 13.2. Quy trình phối hợp

1. Mở incident, xác minh incident commander/on-call có quyền rollback.
2. Resolve Deployment UID, GitOps application, repository path và revision.
3. Lưu desired v42, live v42, rollout status, source revision và policy.
4. Xác minh v41 artifact còn trong registry, signature/trust và schema compatibility.
5. Chọn source-first nếu pipeline có thể hoàn tất đủ nhanh; nếu incident khẩn cấp, dùng emergency live-first.
6. Nếu controller đang self-heal liên tục, pause đúng application/resource theo cơ chế hỗ trợ và timebox.
7. Rollback live về v41 hoặc áp source change qua pipeline; ghi provider operation.
8. Theo dõi rollout, readiness, DB compatibility và error rate.
9. Backport v41 thành desired state trong repository authoritative, review theo emergency policy.
10. Render diff, xác nhận image/config đúng.
11. Resume/trigger GitOps sync có kiểm soát.
12. Xác minh controller đã sync revision mới, live vẫn v41 và không có reapply v42.
13. Đóng exception, resume normal reconciliation và lưu evidence.

### 13.3. Những điều cần tránh

- Không pause toàn bộ GitOps controller chỉ để xử lý một service.
- Không commit v41 vào một repo không phải source authoritative.
- Không đổi live image nhưng quên config/schema compatibility.
- Không đánh dấu incident resolved ngay sau khi rollout complete.
- Không xóa lịch sử release v42 hoặc audit evidence.
- Không để emergency exception thiếu backport owner/deadline.

### 13.4. Definition of Done

- Runtime chạy release được duyệt và healthy.
- Source authoritative phản ánh v41 (hoặc trạng thái desired mới được duyệt).
- Controller đã reconcile revision đó.
- Không còn sync loop/overwrite.
- Business SLI và dependency health đạt theo cửa sổ quan sát.
- Emergency pause/exception được đóng, evidence có thể truy xuất.

## 14. Case study B — Scale notification-worker khi HPA/KEDA sở hữu replicas

### 14.1. Tình huống

Notification-worker đang có 8 consumers. Downstream provider rate-limit và queue backlog tăng. On-call muốn giảm concurrency tạm thời để bảo vệ downstream. Deployment được GitOps quản lý; KEDA ScaledObject dựa vào queue metrics và tạo HPA điều khiển replicas.

Một lệnh scale Deployment xuống 2 có thể bị HPA/KEDA đưa lên lại. Nếu sửa replicas trong Git nhưng KEDA vẫn đặt min/max cao, controller autoscaler vẫn có thể điều chỉnh.

### 14.2. Xác định field ownership

- GitOps quản lý Deployment template và ScaledObject spec.
- KEDA theo dõi queue metrics và tạo/điều khiển HPA.
- HPA cập nhật replicas theo scaling policy.
- Worker xử lý message và có semantics ack/lease.
- Downstream provider có quota/rate limits riêng.

Cần xác định ai sở hữu **capacity policy**, không chỉ ai sở hữu Deployment manifest.

### 14.3. Chiến lược an toàn

Có thể:
- Dùng platform action có contract để điều chỉnh ScaledObject/HPA bounds trong giới hạn đã duyệt.
- Thay source khai báo trước nếu pipeline kịp thời.
- Nếu emergency live-first, pause hẹp controller có thể ghi đè (chỉ khi cơ chế được hỗ trợ), áp cap tạm và đặt expiry.
- Dùng graceful drain/worker concurrency controls nếu chúng là capability được hỗ trợ.
- Theo dõi queue lag, in-flight, DLQ, processing rate và downstream throttling.
- Backport capacity policy vào source authoritative trước khi resume reconcile.
- Reconcile và verify không có autoscaler bounce.

Không giảm replicas xuống mức khiến backlog/freshness SLO vi phạm. Một capacity cap không giải quyết nguyên nhân rate-limit nếu retry policy vẫn khuếch đại tải.

### 14.4. Hậu kiểm

Ghi actual capacity theo thời gian, queue backlog, provider rate-limit, message retry/DLQ, thời gian cap có hiệu lực, nguồn khai báo đã cập nhật và controller đã resume. Đánh giá có nên cải tiến golden path bằng adaptive concurrency/backoff thay vì phải patch production trong incident tương lai.

## 15. Failure modes và cách phục hồi

### 15.1. Bảng tình huống

| Failure | Hậu quả | Phản ứng |
|---|---|---|
| Controller overwrite live patch | Incident tái diễn | Pause/reconcile hẹp theo policy, cập nhật source |
| Git commit nhưng controller không sync | Source/live drift kéo dài | Kiểm tra auth, health, revision và sync status |
| Pause quá hạn hoặc quên resume | Security/config changes khác bị treo | Alert, owner escalation và controlled resume |
| Hai controllers tranh cùng field | Oscillation/drift | Xác định field owner, chuyển ownership |
| IaC plan stale | Áp thay đổi không còn phù hợp | Refresh/replan/review trước apply |
| Emergency patch nhầm resource | Blast radius ngoài ý muốn | Stop, restore theo runbook, incident escalation |
| Backport conflict | Source không cập nhật được | Resolve conflict với owner, giữ exception có deadline |
| Source update không tương thích runtime | Rollout lỗi | Pause expansion, rollback/recovery có kiểm chứng |
| Provider timeout sau apply | Không rõ side effect đã xảy ra | Reconcile actual state, không retry mù |
| Controller restart khi pause | Pause state thay đổi tùy implementation | Kiểm tra trạng thái controller và audit |
| Autoscaler bounce | Capacity thay đổi liên tục | Điều chỉnh source/controller policy đúng owner |
| Secret controller sync secret cũ | Credential mới bị ghi đè | Sửa authoritative secret source, rotate/revoke đúng quy trình |
| Drift monitor mất tín hiệu | Không phát hiện overwrite | Cảnh báo telemetry gap, reconcile state thủ công |
| Backport deadline quá hạn | Exception trở thành cấu hình thường trực | Escalate, hạn chế action mới, yêu cầu quyết định owner |

### 15.2. Partial failure phải được biểu diễn rõ

Một emergency workflow có thể ở các trạng thái:
- **LIVE_APPLIED_SOURCE_PENDING:** runtime đã đổi, source chưa backport.
- **SOURCE_UPDATED_RECONCILE_PENDING:** source đã đổi, controller chưa hội tụ.
- **RECONCILE_CONFLICT:** controller không thể áp vì field ownership/conflict.
- **OVERWRITE_DETECTED:** runtime quay về giá trị không mong muốn.
- **PAUSE_EXPIRING:** thời hạn tạm dừng sắp hết.
- **RECOVERY_REQUIRED:** trạng thái thực khác expected và cần người chịu trách nhiệm.

Không hiển thị “Completed” chỉ vì API patch trả thành công. State machine phải giúp on-call biết **ai đang sở hữu bước tiếp theo**.

### 15.3. Không tự động resume hoặc revert khi thiếu ngữ cảnh

Khi exception hết hạn, có thể:
- Backport đã xong: resume/reconcile và verify.
- Source vẫn cũ, live change đang bảo vệ production: không tự resume gây tái incident; escalate owner/commander.
- Live change không còn cần: revert qua workflow có evidence và verify.
- Owner/controller chưa rõ: giữ trạng thái cần review theo policy, cảnh báo và giới hạn quyền mở rộng.

Automatic resume chỉ an toàn khi preconditions được đánh giá và desired state đã phù hợp.

## 16. Kiểm thử coordination giữa live state và declarative source

### 16.1. Ma trận kiểm thử

| Lớp | Positive test | Negative/failure test |
|---|---|---|
| Catalog/source mapping | Đúng repo/workspace/controller | Stale path, wrong owner |
| Resource identity | UID/revision chính xác | Name collision, recreated resource |
| Field ownership | Đúng manager/controller | HPA/operator/GitOps cùng ghi field |
| Emergency authorization | Incident/role/approver đúng | Self-approval, wrong scope |
| Snapshot | Desired/live/controller revision lưu đủ | Snapshot stale/missing |
| Live action | Action bounded và verify | Provider timeout, wrong target |
| Reconciliation coordination | Pause narrow/timeboxed nếu cần | Pause broad hoặc quên resume |
| Backport | Source diff đúng field/intent | Commit vào repo sai hoặc đưa dynamic fields vào Git |
| Resume | Controller hội tụ desired mới | Reapply old harmful revision |
| IaC | Plan mới được review | Apply stale plan hoặc state edit thủ công |
| Secret/policy | Authoritative source cập nhật | External controller sync old value |
| Audit | Actor, source, controller, diff và evidence | Thiếu provider ref/backport owner |
| Recovery | Partial failure có owner | Auto-resume/revert không kiểm tra |

### 16.2. Negative tests quan trọng

1. Rollback live image trong khi GitOps desired vẫn giữ version lỗi → hệ thống cảnh báo overwrite risk.
2. Source repository path do client tự nhập nhưng không thuộc service owner → DENIED.
3. HPA sở hữu replicas nhưng user gửi direct scale → action adapter yêu cầu thay autoscaler policy hoặc từ chối.
4. Operator-managed resource bị patch child object → cảnh báo child sẽ được recreate; chuyển sang CR/source owner.
5. Emergency pause không có expiry/owner → không cho tạo exception.
6. User pause toàn cluster khi chỉ được phép một application → policy từ chối.
7. Backport commit thay thêm resource ngoài scope → review fail.
8. Reconcile resume khi source vẫn khai báo giá trị gây incident → preflight chặn.
9. Controller restart khi pause → workflow xác minh pause state thực.
10. Terraform plan được tạo trước emergency console change → bắt buộc refresh/replan/review.
11. External Secrets sync lại secret cũ → phát hiện version mismatch, không báo rotation complete.
12. Two controllers tranh cùng field → test phát hiện oscillation và yêu cầu ownership resolution.
13. Git provider outage làm backport pending → exception owner/deadline và drift alert tồn tại.
14. Provider API timeout sau live patch → reconcile trước khi retry.
15. Backport thành công nhưng controller chưa sync → state SOURCE_UPDATED_RECONCILE_PENDING.
16. Runtime vẫn khỏe nhưng source update không tương thích → không đóng exception.
17. Exception deadline qua nhưng source chưa cập nhật → escalation, không auto resume mù.
18. Desired/effective state khớp nhưng business SLI còn lỗi → technical close khác incident close.

### 16.3. Fault injection

Trong sandbox có ủy quyền, thử:
- Dừng GitOps reconciliation worker sau khi live patch.
- Tạo commit mới trong lúc emergency workflow đang review.
- Thay resource UID giữa snapshot và apply.
- Làm provider timeout sau khi đã áp thay đổi.
- Restart controller khi pause flag tồn tại.
- Gây conflict field manager.
- Mất drift telemetry trong một khoảng.
- Làm backport pipeline fail sau khi runtime đã được phục hồi.

Kết quả mong đợi: không retry side effects mù, không tự resume nguy hiểm, state/audit bền vững, exception có owner và thời hạn, reconciliation chỉ chạy lại khi desired state phù hợp.

## 17. Đo lường hiệu quả phối hợp

### 17.1. KPI không chỉ là thời gian chạy lệnh

| Metric | Ý nghĩa |
|---|---|
| **Time to stable recovery** | Từ incident action tới runtime/source/controller/business ổn định |
| **Emergency overwrite rate** | Tỷ lệ emergency live changes bị controller ghi đè |
| **Backport completion rate** | Exception được đưa về source đúng hạn |
| **Drift duration** | Thời gian live/source khác nhau ngoài ownership contract |
| **Pause duration** | Thời gian controller/resource ở trạng thái tạm dừng |
| **Pause expiry breaches** | Exception pause quá hạn chưa được giải quyết |
| **Reconcile conflict rate** | Số lần conflict/oscillation giữa controllers |
| **Reapply incident rate** | Incident tái diễn do source cũ được áp lại |
| **Evidence completeness** | Có snapshot, owner, diff, provider ref, backport và verification |
| **Unowned change rate** | Emergency changes không có backport owner |
| **IaC plan rework** | Số plan phải tạo lại do stale state/console changes |
| **Recovery verification rate** | Runtime và source được xác minh riêng |

### 17.2. Định nghĩa mẫu số

~~~text
emergency_overwrite_rate =
  emergency_live_changes_overwritten_by_controller
  / emergency_live_changes_exposed_to_reconciliation

backport_on_time_rate =
  emergency_changes_backported_before_deadline
  / emergency_changes_requiring_backport

drift_duration =
  time_source_and_live_state_return_to_expected_consistency
  - time_emergency_drift_started

verified_coordination_rate =
  emergency_changes_with_source_owner_controller_and_runtime_verified
  / completed_emergency_changes
~~~

Phải định nghĩa thế nào là expected drift do autoscaler/controller dynamic fields. Nếu tính mọi replica fluctuation là drift thì metric vô nghĩa. Phân nhóm theo controller, resource type, action và severity.

### 17.3. Ví dụ scorecard giả định

Trong 40 emergency live changes cần backport:
- 34 được đưa về source trước deadline.
- 4 quá hạn nhưng có exception owner và escalation.
- 2 bị controller overwrite trước khi source được cập nhật.
- 1 lần overwrite gây incident tái diễn.
- 3 exception pause vượt timebox.

Không gộp các con số này thành một tỷ lệ duy nhất. Cần xử lý 2 overwrite bằng cách tìm sync policy/ownership/backport latency; 3 pause breach bằng cách cải thiện expiry alert/reconciler. Mục tiêu không phải giảm pause count bằng cách bỏ emergency control, mà là **giảm thời gian drift và ngăn controller tái áp cấu hình nguy hiểm**.

## 18. Anti-pattern và nguyên tắc thiết kế

| Anti-pattern | Rủi ro | Cách tốt hơn |
|---|---|---|
| Patch live nhưng không tìm source owner | Controller overwrite | Resolve source/controller trước |
| Chỉ sửa Git khi cần rollback ngay lập tức | Pipeline chậm, incident tiếp tục | Chọn source-first/live-first theo urgency |
| Live-first không có backport deadline | Drift thành vĩnh viễn | Exception record, owner và alert |
| Pause controller toàn cluster | Các service khác mất reconciliation | Pause scope nhỏ nhất được hỗ trợ |
| Pause không TTL/owner | Quên resume | Timebox, expiry alert và runbook |
| Sửa replicas khi HPA sở hữu | Autoscaler bounce | Thay HPA/KEDA policy ở đúng source |
| Patch Pod do Deployment quản lý | Pod bị recreate | Sửa Deployment template/source |
| Sửa child resource do operator tạo | Operator reconcile lại | Thay custom resource/owner source |
| Ignore diff rộng | Che drift nguy hiểm | Field-level exception có review |
| Force field conflict không review | Mất ownership và controller tranh nhau | Handoff rõ, source update và verify |
| Console change không lưu provider ref | Không truy được ai/đã đổi gì | Audit provider + change record |
| Terraform apply stale plan | Recreate/overwrite resource | Refresh/replan/review sau emergency change |
| Sửa IaC state bằng tay | Mất mapping và gây destroy/create | Dùng workflow state/import chính thức |
| Backport toàn bộ live snapshot | Đưa dynamic state vào source | Backport intent thuộc field ownership |
| Resume trước khi source cập nhật | Incident tái diễn | Gate resume theo desired state |
| Auto revert khi exception hết hạn | Có thể khôi phục cấu hình gây hại | Expiry tạo escalation, không auto revert mù |
| Đóng incident khi controller chưa sync | Drift còn và nguy cơ tái phát | Verify runtime, source, controller và SLI |
| Shared Git/provider credentials | Không truy actor | Identity cá nhân + execution principal |
| Audit chỉ lưu “patch succeeded” | Không chứng minh hội tụ | Snapshot, diff, controller/provider events |
| Không đo overwrite/backport | Lặp lại cùng lỗi | Drift/overwrite metrics và postmortem |

Nguyên tắc trung tâm: **mỗi emergency live change phải có một con đường trở về nguồn khai báo hoặc một lý do rõ ràng vì sao field đó do controller khác sở hữu**.

### 18.1. Guardrails không thay trách nhiệm vận hành

Một nút emergency action có thể làm thao tác dễ hơn, nhưng không làm mất nhu cầu hiểu semantics của controller. Người dùng cần biết:
- Desired state sẽ thay đổi ở đâu.
- Runtime có thể bị controller ghi đè khi nào.
- Pause/suspend ảnh hưởng resource nào khác.
- Backport ai chịu trách nhiệm và đến hạn khi nào.
- Nếu controller không hội tụ thì escalation ở đâu.

Không dùng checkbox “Tôi chịu trách nhiệm” để hợp thức hóa thao tác ngoài quyền hoặc không có source owner.

## 19. Lộ trình triển khai trong IDP

### Giai đoạn 1 — Inventory và ownership

1. Rà service catalog, repo/workspace, GitOps app, Helm release, operator và IaC ownership.
2. Liệt kê disruptive/emergency actions hiện có.
3. Xác định field ownership cho các resource quan trọng.
4. Inventory controller sync policy, autoscaler, external secret và admission controls.
5. Chọn use case pilot như rollback deployment.
6. Ghi support owner, incident path và non-goals.

**Đầu ra:** source/controller map có thể truy xuất cho một tập service pilot.

### Giai đoạn 2 — Thiết kế emergency contract

1. Định nghĩa action IDs, parameters, scope và supported runtime.
2. Thiết kế emergency change record, source reference và field scope.
3. Quy định source-first/live-first criteria.
4. Thiết kế pause/suspend adapter có giới hạn và expiry nếu cần.
5. Định nghĩa backport owner/deadline và approval.
6. Thiết kế state machine, API, idempotency và conflict handling.
7. Xác định evidence và recovery verification.

**Đầu ra:** workflow có thể kiểm thử, không cần bypass controller tùy tiện.

### Giai đoạn 3 — Tích hợp GitOps/IaC/runtime

1. Kết nối catalog/resource resolver với repository/workspace/controller refs.
2. Đọc desired/live/revision/managed fields và controller state.
3. Xây adapter cho source update, live action và reconcile status.
4. Tích hợp HPA/KEDA/operator ownership khi phù hợp.
5. Xây drift detection và alert overwrite/pause expiry.
6. Ghi provider-native audit references và diff.
7. Chạy negative/fault tests trên sandbox.

**Đầu ra:** một emergency action có thể phối hợp end-to-end.

### Giai đoạn 4 — Pilot incident có kiểm soát

1. Chọn service owner/on-call cohort, có runbook.
2. Chạy diễn tập rollback live-first và source-first.
3. Mô phỏng controller overwrite, pipeline outage và backport conflict.
4. Đo time to stable recovery, drift duration và evidence completeness.
5. Rà các trường hợp HPA/operator/IaC ownership chưa rõ.
6. Cập nhật policy và UX dựa trên post-incident review.

**Đầu ra:** support decision theo action/runtime, không mặc định mở toàn bộ production.

### Giai đoạn 5 — Chuẩn hóa và vận hành liên tục

1. Mở rộng source/controller mapping cho các golden paths.
2. Bắt buộc owner/deadline cho emergency drift.
3. Theo dõi exception pause và backport overdue.
4. Rà source-of-truth conflicts và loại bỏ dual writers.
5. Version adapter/API và migration contracts.
6. Review audit, security policy và controller changes định kỳ.
7. Đưa lessons learned vào template/service onboarding.

**Đầu ra:** incident changes có đường trở về desired state rõ, ít overwrite và ít drift kéo dài.

### 19.1. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| Incident commander | Quyết định urgency, scope và incident authorization |
| On-call/service owner | Xác minh service behavior, execute/recovery và backport |
| Platform/GitOps owner | Controller behavior, pause/resume, source mapping |
| IaC/cloud owner | Workspace/state/provider plan và resource ownership |
| Security/IAM owner | Quyền, break-glass, policy exception |
| Dependency owner | Đánh giá tác động lên shared services/data |
| Reviewer/approver | Review diff, source change và exception theo policy |
| IDP product owner | Workflow UX, API contract, metrics và support matrix |

Một người có thể kiêm nhiều vai, nhưng **người thực hiện, người duyệt, source owner và controller owner phải được nhận diện rõ**.

## 20. Checklist và bài tập thực hành

### 20.1. Checklist trước emergency live change

**Source và ownership**
- [ ] Xác định service owner, environment, resource UID và controller.
- [ ] Xác định authoritative source/repository/workspace/platform API.
- [ ] Xác định field owner, HPA/KEDA/operator/secret controller/admission.
- [ ] Lưu desired revision, live revision và observed state trước thay đổi.
- [ ] Xác minh không có source/controller khác cùng ghi field ngoài dự kiến.

**Authorization và coordination**
- [ ] Incident/change ID, actor, approver và urgency được ghi.
- [ ] Action/parameters/target có scope và policy rõ.
- [ ] Chọn source-first hoặc live-first với lý do.
- [ ] Nếu pause controller, scope nhỏ nhất, expiry, owner và resume plan có đủ.
- [ ] Có backport owner/deadline và escalation khi quá hạn.
- [ ] Không pause controller diện rộng nếu chưa đánh giá blast radius.

**Execution và recovery**
- [ ] Snapshot/diff và provider references được lưu.
- [ ] Action có idempotency/timeout/verification phù hợp.
- [ ] Kiểm tra live effect, dependency và SLI.
- [ ] Backport chỉ phần intent thuộc source ownership.
- [ ] Render/plan diff được review trước reconcile.
- [ ] Resume/trigger reconcile có kiểm soát.
- [ ] Verify source, controller, runtime và business outcome.
- [ ] Exception được đóng hoặc escalated, không tự động revert/resume mù.

**Evidence và aftercare**
- [ ] Ghi actor, approver, executor, source revision, controller và resource IDs.
- [ ] Ghi before/after diff, pause/resume, provider operation và verification.
- [ ] Theo dõi drift/overwrite và pause expiry.
- [ ] Lưu incident/postmortem link, residual risk và owner.
- [ ] Cập nhật runbook/golden path để giảm thao tác thủ công lặp lại.

### 20.2. Bài tập A — Rollback live-first và GitOps

Inventory-api production chạy image v42, release này làm 5xx tăng. GitOps auto-sync/self-heal vẫn bật và source khai báo v42. On-call muốn rollback live về v41 ngay.

Hãy:
1. Xác định desired/live/controller states.
2. Liệt kê nguồn và bằng chứng cần kiểm tra.
3. Quyết định source-first hay live-first dựa trên urgency.
4. Thiết kế scope pause nếu cần và vì sao không pause cluster-wide.
5. Mô tả live rollback, verification và backport v41.
6. Định nghĩa điều kiện resume sync và Definition of Done.
7. Nêu ba failure modes nếu source chưa cập nhật.

**Tiêu chí đạt:** controller không thể vô tình đưa v42 trở lại mà exception không bị phát hiện.

### 20.3. Bài tập B — HPA/KEDA sở hữu replicas

Notification-worker có Deployment do GitOps quản lý, KEDA ScaledObject dựa trên queue lag và HPA điều khiển replicas. On-call chạy scale xuống 2 nhưng HPA tăng lên 10.

Hãy:
- Xác định field/resource owner ở từng tầng.
- Giải thích tại sao patch Deployment không phải giải pháp bền.
- Đề xuất một temporary capacity action đúng nguồn sở hữu.
- Thiết kế expiry/backport/restore policy.
- Chọn metrics để kiểm tra queue lag, in-flight, downstream rate-limit.
- Đưa ra test chứng minh không có autoscaler bounce.

### 20.4. Bài tập C — Terraform drift sau console change

Trong incident, on-call đổi firewall rule trên cloud console để chặn traffic nguy hiểm. Terraform configuration/state vẫn giữ rule cũ; plan tiếp theo đề xuất mở rule lại.

Hãy:
1. Lưu resource ID, workspace, state version và provider operation reference.
2. Xác định khi nào cần refresh/replan.
3. Cập nhật source authoritative và review plan.
4. Tránh sửa state file thủ công.
5. Đánh giá dependency/route và verification trước apply.
6. Định nghĩa emergency exception nếu Git/provider outage kéo dài.
7. Xác định điều kiện đóng drift.

### 20.5. Bài tập D — Secret controller ghi đè credential mới

Secret bị lộ; on-call revoke credential cũ và cập nhật Secret live. External secret controller vẫn sync giá trị cũ từ secret manager.

Hãy thiết kế:
- Security response và rotation sequence.
- Nguồn secret authoritative cần cập nhật.
- Consumer migration/overlap hoặc emergency revoke policy.
- Cách xác minh controller không sync lại secret cũ.
- Audit evidence không chứa plaintext secret.
- Recovery và hậu kiểm.

### 20.6. Bài tập E — Incident workflow và metrics

Trong 30 emergency live changes:
- 24 được backport trước deadline.
- 3 quá hạn nhưng có owner/escalation.
- 3 bị controller overwrite; 1 gây incident tái diễn.
- 2 controller pause vượt timebox.

Hãy:
1. Tính backport-on-time rate và overwrite rate trên các live changes exposed to reconciliation (giả định cả 30 đều exposed).
2. Đề xuất hai alert cho pause expiry/backport deadline.
3. Phân tích nguyên nhân overwrite có thể do source owner, sync policy hay backport latency.
4. Đề xuất một thay đổi product workflow có thể kiểm chứng.
5. Nêu lý do không nên tối ưu KPI bằng cách bỏ pause hoặc bỏ approval.

### Câu hỏi tự kiểm tra

1. Desired state, live state và last-applied state khác nhau thế nào?
2. Vì sao một resource có thể có nhiều controller?
3. Tại sao phải biết field ownership trước emergency patch?
4. Source-first phù hợp trong trường hợp nào?
5. Khi nào live-first có thể cần thiết?
6. Vì sao live-first cần backport owner và deadline?
7. Pause reconciliation có thể ảnh hưởng những workload nào?
8. Vì sao pause toàn cluster là một rủi ro riêng?
9. HPA/KEDA và GitOps có thể tranh nhau field nào?
10. Server-side apply conflict có được giải quyết bằng force apply một cách tùy tiện không?
11. Vì sao patch Pod thường không bền?
12. Terraform state khác Terraform configuration thế nào?
13. Tại sao không sửa state file bằng tay để xóa drift?
14. Secret controller có thể ghi đè rotation như thế nào?
15. Khi nào ignore-diff hữu ích và khi nào nguy hiểm?
16. Backport toàn bộ live snapshot có thể gây vấn đề gì?
17. Điều kiện nào cho phép resume reconciliation?
18. Runtime healthy nhưng source chưa cập nhật thì exception đã đóng chưa?
19. Làm sao đo emergency overwrite rate và drift duration?
20. Vì sao một thao tác có HTTP 200 chưa chứng minh source/runtime/controller nhất quán?

**Tiêu chí hoàn thành:** giải thích được chuỗi **incident intent → source/controller ownership → desired/live snapshot → authorization → coordination → bounded emergency action → verification → backport → controlled reconciliation → audit/closure**.

## Kết luận

**Phối hợp thao tác khẩn cấp với nguồn khai báo để tránh bị ghi đè** là một năng lực vận hành quan trọng của IDP. Reconciliation giúp hệ thống hội tụ về desired state, nhưng nếu on-call thay live state trong khi nguồn khai báo vẫn giữ cấu hình cũ, controller có thể đưa lỗi quay lại. Ngược lại, một source update vội vàng có thể phân phối cấu hình chưa được kiểm chứng tới nhiều resource.

Một quy trình tốt bắt đầu bằng việc xác định **source of truth, controller và field ownership**, lưu snapshot desired/live state, rồi chọn source-first hoặc emergency live-first theo mức độ khẩn cấp. Nếu cần pause reconciliation, chỉ dùng cơ chế được hỗ trợ với scope nhỏ, timebox, owner và kế hoạch resume. Emergency live change phải có evidence, verification và **backport về đúng nguồn khai báo**; sau đó mới reconcile có kiểm soát và xác minh runtime, controller cùng business outcome.

Giá trị cuối cùng không phải là ngăn mọi drift bằng mọi giá, mà là **quản lý ngoại lệ có chủ đích, không để controller ghi đè recovery, không để live patch trở thành cấu hình vô chủ và đưa hệ thống trở lại trạng thái khai báo nhất quán có thể kiểm chứng**.

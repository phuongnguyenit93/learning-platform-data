# Lưu dấu vết người phê duyệt, thao tác thực thi và thay đổi khẩn cấp

## 1. Vì sao cần một chuỗi bằng chứng cho mỗi lần triển khai?

Một lần triển khai production có nhiều hành động nối tiếp nhau: người đề xuất thay đổi, người review code, người phê duyệt release, pipeline build artifact, deployment controller gọi API cloud hoặc Kubernetes, load balancer chuyển traffic và service bắt đầu xử lý request. Khi có incident, chỉ biết rằng deployment đã thất bại là chưa đủ. Đội vận hành cần trả lời:

- Ai yêu cầu thay đổi và vì sao?
- Ai review nội dung, ai phê duyệt môi trường production?
- Người phê duyệt đã xem đúng commit, artifact và phạm vi triển khai nào?
- Danh tính nào thực sự gọi lệnh hoặc API để thay đổi hệ thống?
- Hệ thống đã nhận yêu cầu gì, vào lúc nào và kết quả ra sao?
- Trạng thái runtime có khớp với thay đổi đã được duyệt không?
- Nếu là emergency change, ai kích hoạt quyền khẩn cấp, quyền đó tồn tại bao lâu và đã được hậu kiểm chưa?

Một quy trình kiểm soát tốt nối được ba lớp bằng chứng:

1. **Approval evidence:** bằng chứng một người có thẩm quyền đã cho phép thay đổi cụ thể.
2. **Execution evidence:** bằng chứng người hoặc workload identity nào đã thực hiện hành động cụ thể.
3. **Outcome evidence:** bằng chứng hệ thống thực tế đã thay đổi và kết quả sau thay đổi.

Pull request được approve chỉ chứng minh code đã được review theo quy trình. Nó không tự chứng minh artifact nào đã được deploy, ai đã kích hoạt production deployment hay cluster đã nhận đúng manifest. Tương tự, log lệnh deploy thành công không chứng minh người chạy có quyền phê duyệt.

Mục tiêu là tạo được một chuỗi truy vết liên tục từ yêu cầu thay đổi đến trạng thái runtime, kể cả trong tình huống triển khai bình thường, rollback hoặc xử lý khẩn cấp.

## 2. Mô hình chuỗi bằng chứng

Một change record nên có một định danh duy nhất, ví dụ CHG-2026-00421. Định danh này được truyền qua pull request, CI build, approval request, deployment job, cloud/Kubernetes audit event và incident record.

~~~mermaid
flowchart TD
    R[Change request and reason] --> P[Pull request / change review]
    P --> B[Build, tests and artifact provenance]
    B --> A[Environment approval]
    A --> E[Deployment execution]
    E --> C[Cloud / Kubernetes control-plane audit]
    E --> O[Runtime and application outcome]
    C --> L[Central audit evidence store]
    O --> L
    P --> L
    A --> L
    L --> I[Incident investigation and compliance review]
~~~

Mỗi mắt xích cần ghi reference tới mắt xích trước:

| Mắt xích | Bằng chứng cần lưu | Liên kết |
| --- | --- | --- |
| Change request | Change ID, lý do, owner, risk, ticket | Change ID |
| Code review | PR ID, commit SHA, reviewer, review decision | Change ID + commit SHA |
| Build | Build ID, source SHA, artifact digest, test result | Change ID + commit SHA + digest |
| Approval | Approver identity, scope, environment, expiry, decision | Change ID + digest |
| Execution | Actor identity, workload identity, command/action, target, timestamps | Change ID + deployment ID |
| Runtime audit | Cloud/Kubernetes request, resource, result, actor | Deployment ID + resource ID |
| Outcome | Health, traffic, error, rollout status, rollback result | Deployment ID + release ID |

Không nên dùng tên release hoặc tag có thể thay đổi làm khóa truy vết duy nhất. Commit SHA, artifact digest, deployment ID và resource identity giúp phân biệt chính xác lần triển khai.

## 3. Phân biệt người yêu cầu, người phê duyệt và người thực thi

Một thay đổi có thể liên quan tới nhiều danh tính:

| Danh tính | Vai trò | Ví dụ bằng chứng |
| --- | --- | --- |
| Requester | Đề xuất thay đổi và cung cấp lý do | Change ticket, PR author |
| Reviewer | Đánh giá code, cấu hình, test và rủi ro | Review decision, comments |
| Approver | Cho phép triển khai vào môi trường hoặc phạm vi cụ thể | Environment approval |
| Executor | Kích hoạt hoặc thực hiện thao tác | User/session/API identity |
| Workload identity | Pipeline/controller thực hiện hành động tự động | OIDC subject, service account |
| Observer | Theo dõi và xác nhận kết quả | Release verification record |

Một người có thể giữ nhiều vai trò trong hệ thống nhỏ, nhưng chính sách cần xác định trường hợp nào phải tách biệt. Với production hoặc thay đổi rủi ro cao, nên yêu cầu approver độc lập với người tạo thay đổi và người có quyền sửa artifact.

Không ghi mọi hành động dưới một tài khoản dùng chung như deploy-admin. Nếu pipeline dùng workload identity, log cần lưu cả identity của workload lẫn người đã khởi chạy pipeline hoặc phê duyệt deployment.

## 4. Xác thực danh tính và phiên làm việc

### 4.1. Human identity

Danh tính con người cần được liên kết với identity provider tập trung, tài khoản cá nhân và MFA. Không dùng tài khoản dùng chung cho phê duyệt production hoặc break-glass.

Bằng chứng xác thực có thể gồm:

- User ID ổn định từ identity provider.
- Authentication method và MFA status.
- Session ID hoặc sign-in correlation ID.
- Thời điểm đăng nhập, thời điểm hết hạn.
- Thiết bị hoặc network context theo chính sách riêng tư.
- Impersonation/delegation nếu có.

Chỉ lưu các thuộc tính cần thiết cho audit. Không ghi mật khẩu, MFA code, access token, refresh token hoặc private key.

### 4.2. Workload identity

CI/CD runner, deployment controller và automation nên dùng workload identity riêng, có quyền tối thiểu và thời hạn ngắn. Ví dụ:

- OIDC federation từ CI runner tới cloud role.
- Kubernetes service account gắn với workload cụ thể.
- Managed identity của cloud service.
- Short-lived credential do secrets broker cấp.

Không dùng access key dài hạn được copy giữa nhiều pipeline. Nếu credential bị lộ, rất khó xác định pipeline hoặc lần chạy nào đã dùng nó.

### 4.3. Ghi nhận impersonation và delegated action

Nếu operator impersonate user, assume role hoặc dùng delegated credential, audit event phải giữ cả principal ban đầu và principal hiệu lực. Cần biết ai bắt đầu phiên, ai được đại diện và quyền nào đã được sử dụng.

## 5. Approval phải gắn với đúng artifact và phạm vi triển khai

Approval chỉ có ý nghĩa khi biết approver đã duyệt chính xác điều gì. Một approval record nên ràng buộc:

- Change ID và PR/commit SHA.
- Artifact digest hoặc immutable image digest.
- Service, environment, cluster/account/project và region.
- Deployment strategy và traffic scope.
- Database migration hoặc config revision liên quan.
- Test, security scan và policy result.
- Risk classification và rollback plan.
- Approver identity, decision, timestamp và expiry.

Ví dụ: approver duyệt artifact orders-api với digest sha256:abc... vào production cluster A. Nếu pipeline build lại artifact khác digest hoặc thay target sang cluster B, approval cũ không còn đủ cơ sở để áp dụng.

### 5.1. Approval envelope

~~~yaml
changeId: CHG-2026-00421
service: orders-api
environment: production
target:
  cloudAccount: prod-account
  region: ap-southeast-1
  cluster: orders-prod
source:
  repository: platform/orders-api
  commitSha: 8a1c9e0d
artifact:
  image: registry.example.internal/orders-api
  digest: sha256:abc123...
deployment:
  strategy: canary
  initialTrafficPercent: 5
  rollbackTarget: orders-api-v2.7.4
risk:
  level: high
  reasons:
    - database schema change
    - payment dependency update
approval:
  decision: approved
  approverId: user-1842
  approvedAt: 2026-11-30T14:20:00Z
  expiresAt: 2026-11-30T18:20:00Z
~~~

Đây là ví dụ dữ liệu minh họa, không phải schema chuẩn của một CI provider. Trong hệ thống thật, approval phải được ký hoặc lưu trong kho có kiểm soát và tham chiếu tới artifact digest thực tế.

### 5.2. Approval hết hạn hoặc bị vô hiệu

Approval nên có expiry và điều kiện vô hiệu:

- Artifact digest thay đổi.
- Commit SHA thay đổi sau review.
- Target environment hoặc region thay đổi.
- Deployment scope vượt quá traffic/risk đã duyệt.
- Security scan hoặc policy result hết hạn.
- Change window đóng hoặc có incident/freeze mới.

Không tái sử dụng approval cũ cho một artifact mới chỉ vì tên version giống nhau.

## 6. Separation of duties và cấp phê duyệt theo rủi ro

Không phải mọi thay đổi đều cần cùng số người phê duyệt. Phân loại dựa trên phạm vi tác động, dữ liệu, khả năng rollback và ảnh hưởng tới người dùng.

| Mức rủi ro | Ví dụ | Kiểm soát phê duyệt gợi ý |
| --- | --- | --- |
| Thấp | Thay đổi tài liệu hoặc cấu hình không ảnh hưởng runtime | Peer review hoặc owner approval |
| Trung bình | Deploy service không đổi schema hoặc quyền truy cập | Reviewer độc lập và deployment policy |
| Cao | Thay đổi database, auth, network hoặc payment flow | Service owner + approver độc lập; kiểm tra rollback |
| Rất cao | Thay đổi production-wide, dữ liệu nhạy cảm hoặc security boundary | Hai người phê duyệt độc lập, change window và giám sát trực tiếp |

Các nguyên tắc:

- Người tạo PR không tự approve PR của chính mình khi policy yêu cầu independent review.
- Người có quyền thay đổi artifact không được tự sửa kết quả approval.
- Approver không được phê duyệt một phạm vi rộng hơn nội dung đã review.
- Quyền production admin không đồng nghĩa quyền approve mọi change.
- Emergency path phải có chính sách riêng, thời hạn và hậu kiểm.

Tách quyền không có nghĩa mọi thao tác đều cần nhiều người bấm nút. Có thể tự động hóa kiểm tra và chỉ yêu cầu con người phê duyệt các quyết định có rủi ro hoặc phạm vi phù hợp.

## 7. Vòng đời một change và trạng thái approval

Một change có thể đi qua các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> InReview
    InReview --> ChangesRequested
    ChangesRequested --> InReview
    InReview --> Approved
    Approved --> Scheduled
    Scheduled --> Executing
    Executing --> Verifying
    Verifying --> Completed
    Verifying --> Failed
    Failed --> Rollback
    Rollback --> Verified
    Completed --> [*]
    Verified --> [*]
    InReview --> Rejected
    Rejected --> [*]
~~~

Mỗi lần chuyển trạng thái cần actor, timestamp, lý do và reference tới bằng chứng. Không sửa đè lịch sử approval; nếu approver thu hồi quyết định, tạo event mới ghi rõ revoke và lý do.

Một deployment bị hủy hoặc thất bại vẫn cần giữ record. Nếu chỉ lưu các lần deploy thành công, audit không thể giải thích các thao tác đã xảy ra trước khi thất bại.

## 8. Review code và approval triển khai là hai quyết định khác nhau

Code review trả lời: thay đổi trong repository có hợp lý, dễ hiểu và đạt tiêu chuẩn kỹ thuật không?

Deployment approval trả lời: artifact cụ thể này có được phép chạy ở environment và phạm vi cụ thể vào thời điểm này không?

Một PR có thể được merge nhưng deployment vẫn chờ change window, security scan, database approval hoặc production approver. Ngược lại, emergency rollback có thể được kích hoạt theo runbook đã phê duyệt trước, nhưng vẫn cần ghi lại ai đã kích hoạt và điều kiện nào được thỏa mãn.

Nên giữ riêng các record:

- PR review approvals và branch protection result.
- Build/test/security scan attestation.
- Environment approval.
- Deployment execution.
- Runtime audit và post-deployment verification.

## 9. Bằng chứng từ CI/CD pipeline

CI/CD pipeline cần lưu:

- Pipeline ID, job ID và runner identity.
- Repository, branch, commit SHA và PR ID.
- Build artifact digest và provenance.
- Test suite, result, report reference và timestamp.
- Security scan/SBOM/signature/policy result.
- Approval request ID và approver decision.
- Deployment target, strategy, parameters và rollout step.
- Start/end time, exit status và output reference.

### 9.1. Artifact provenance

Artifact nên có provenance cho biết được build từ source nào, bởi pipeline nào và với dependency/toolchain nào. Digest giúp xác định chính xác nội dung được triển khai.

Nếu pipeline build lại cùng source nhưng dependency hoặc build environment thay đổi, digest có thể khác. Approval gắn với digest giúp tránh việc một artifact khác được deploy dưới approval cũ.

### 9.2. Log pipeline không thay thế audit control plane

Pipeline log ghi lại điều pipeline dự định thực hiện và kết quả command. Cloud provider hoặc Kubernetes API audit ghi lại request thực tế tới control plane. Hai nguồn cần được liên kết bằng deployment ID, identity, timestamp và resource ID.

Nếu pipeline nói đã scale deployment lên 10 replicas nhưng Kubernetes audit chỉ cho thấy request bị từ chối, outcome phải ghi là thất bại. Nếu operator thay đổi trực tiếp sau pipeline, control-plane audit phải làm lộ ra hành động ngoài pipeline.

## 10. Bằng chứng thực thi và audit event

Một execution event nên ghi:

| Field | Mục đích |
| --- | --- |
| eventId | ID duy nhất của audit event |
| changeId | Liên kết change request |
| deploymentId | Liên kết một lần thực thi |
| actor | User hoặc workload identity khởi chạy |
| effectivePrincipal | Principal thực sự có quyền tại thời điểm gọi |
| action | Hành động như apply, update, scale, route, rollback |
| target | Account, cluster, namespace, service, resource |
| artifactDigest | Artifact được triển khai |
| before/after reference | Snapshot hoặc diff trước/sau |
| requestedAt/startedAt/completedAt | Timeline |
| result | Accepted, denied, succeeded, failed hoặc partial |
| reason/ticket | Lý do và change reference |
| correlationId | Liên kết log, trace và incident |

Ví dụ audit event:

~~~json
{
  "eventId": "audit-01JCHANGE421-007",
  "changeId": "CHG-2026-00421",
  "deploymentId": "DEP-2026-00881",
  "actor": {
    "type": "workload",
    "id": "ci-prod-deployer"
  },
  "initiatedBy": {
    "type": "user",
    "id": "user-1842"
  },
  "action": "update-deployment-image",
  "target": {
    "cluster": "orders-prod",
    "namespace": "production",
    "resource": "deployment/orders-api"
  },
  "artifactDigest": "sha256:abc123...",
  "result": "succeeded",
  "reason": "approved production release",
  "correlationId": "release-2026-11-30-42",
  "timestamp": "2026-11-30T14:35:12Z"
}
~~~

Không đưa access token, secret, private key hoặc toàn bộ payload nhạy cảm vào audit event. Dùng reference tới kho bằng chứng được bảo vệ nếu cần lưu diff hoặc output chi tiết.

### 10.1. Ghi cả hành động bị từ chối

Denied action là tín hiệu quan trọng: có thể là lỗi quyền, thao tác nhầm hoặc hành vi dò tìm. Ghi actor, target, action, policy decision và lý do từ chối. Không chỉ thu thập hành động thành công.

### 10.2. Phân biệt request, acceptance và outcome

API trả HTTP 200 hoặc command exit code 0 có thể chỉ có nghĩa control plane đã nhận yêu cầu. Ví dụ rollout controller vẫn cần thời gian để tạo Pod, health check và cập nhật endpoint. Ghi riêng:

- Request accepted.
- Reconciliation/operation started.
- Resource state changed.
- Workload ready.
- Traffic shifted.
- Business verification passed.

## 11. Cloud control-plane audit

Cloud provider có audit log cho các hành động quản trị như tạo, sửa hoặc xóa resource, thay IAM policy, security group, load balancer, database configuration và secret reference.

Các nguồn thường gặp:

| Nền tảng | Nguồn audit control plane | Ví dụ cần truy vết |
| --- | --- | --- |
| AWS | CloudTrail management events | IAM, Auto Scaling, load balancer, deployment resource |
| Azure | Activity Log và resource-specific diagnostic logs | Role assignment, VM/VMSS, network, deployment operation |
| Google Cloud | Cloud Audit Logs | IAM, instance group, backend service, project/resource update |
| Private cloud | API gateway, virtualization manager và platform audit | VM lifecycle, network policy, image/template changes |

Phân biệt control-plane audit với data-plane access log. CloudTrail management event cho biết ai thay đổi bucket policy; S3 data event có thể cho biết ai đọc/ghi object. Azure Activity Log không thay thế log truy cập ứng dụng; GCP Admin Activity không thay thế Data Access logs.

### 11.1. Những trường cần liên kết

- Principal/user/service account.
- API action/method và resource name.
- Source IP hoặc caller context theo chính sách.
- Request ID và provider event ID.
- Result/status/error code.
- Timestamp và region/project/account.
- Delegated/assumed role hoặc impersonated principal.

### 11.2. Kiểm tra thay đổi ngoài pipeline

Định kỳ đối chiếu cloud audit events với deployment registry. Nếu có resource change không có deployment ID/change ID hợp lệ, tạo drift/security alert. Có thể là thao tác console khẩn cấp, automation khác hoặc hành động trái phép; cần điều tra thay vì tự động gán nhãn là incident.

## 12. Kubernetes audit và runtime evidence

Kubernetes API server audit ghi nhận các request tới control plane. Các trường quan trọng gồm user, verb, resource, namespace, object reference, request URI, source IP, user agent, response status và audit stage.

### 12.1. Audit stages

Audit event có thể xuất hiện ở các stage như RequestReceived, ResponseStarted, ResponseComplete và Panic. Tùy audit backend, một request có thể có nhiều record theo stage. Dùng request audit ID để nhóm các record thuộc cùng thao tác.

### 12.2. Audit level

| Level | Nội dung chính | Khi dùng |
| --- | --- | --- |
| None | Không ghi event phù hợp rule | Chỉ dùng cho loại request đã đánh giá rõ |
| Metadata | Ghi metadata request, không ghi request/response body | Secret hoặc resource có dữ liệu nhạy cảm |
| Request | Ghi metadata và request body | Chỉ dùng khi body không chứa dữ liệu nhạy cảm |
| RequestResponse | Ghi cả request và response body | Debug có kiểm soát, phạm vi hẹp và retention ngắn |

Không bật RequestResponse rộng cho Secrets, ConfigMaps hoặc resource có thể chứa credential. Audit policy cần được thiết kế theo data classification và dung lượng log.

### 12.3. Ví dụ audit policy tối giản

~~~yaml
apiVersion: audit.k8s.io/v1
kind: Policy
rules:
  - level: Metadata
    resources:
      - group: ""
        resources: ["secrets", "configmaps"]
  - level: Metadata
    resources:
      - group: ""
        resources: ["pods", "pods/exec", "pods/attach"]
      - group: "apps"
        resources: ["deployments", "statefulsets", "daemonsets"]
  - level: Metadata
~~~

Đây là ví dụ khởi điểm. Cấu hình thực tế cần bổ sung rule theo user, namespace, resource, verb và stage; thứ tự rule rất quan trọng vì Kubernetes áp dụng rule phù hợp đầu tiên. Không coi policy mẫu này là cấu hình production đầy đủ.

### 12.4. Kubernetes audit không phải application audit

Kubernetes audit ghi ai gọi API server để sửa Deployment hoặc mở pods/exec. Nó không tự ghi mọi thao tác bên trong process, câu lệnh SQL do ứng dụng chạy hoặc user cuối cùng thay đổi đơn hàng.

Để có đầy đủ bằng chứng, kết hợp:

- Kubernetes API audit.
- Cloud control-plane audit.
- CI/CD deployment logs.
- Container/runtime security events.
- Application audit events.
- Database audit và access logs.
- Ingress/service mesh access logs.

### 12.5. Liên kết desired state và live state

Với GitOps, lưu commit SHA của manifest/Helm values, controller reconciliation ID và live resource UID/generation. Nếu live state khác Git, tạo drift event có diff reference, actor và thời điểm.

Không ghi đè audit log bằng trạng thái hiện tại. Cần giữ lịch sử để biết resource đã chuyển qua những trạng thái nào.

## 13. GitOps và kiểm soát thay đổi ngoài luồng

GitOps cung cấp lịch sử desired state, review và reconciliation. Nhưng Git history một mình không chứng minh mọi thay đổi runtime đều đến từ Git.

Một chuỗi bằng chứng GitOps nên có:

1. Commit/PR thay đổi manifest hoặc chart.
2. Reviewer và merge decision.
3. CI validation, policy result và artifact digest.
4. GitOps controller nhận revision nào.
5. Reconciliation operation và kết quả.
6. Live resource generation/UID sau reconcile.
7. Alert nếu có manual drift hoặc reconciliation failure.

### 13.1. Manual change trên cluster

Nếu operator sửa Deployment trực tiếp, Kubernetes audit ghi actor và request. GitOps controller có thể revert thay đổi theo policy. Nếu thay đổi khẩn cấp cần giữ lại, operator phải capture diff, lý do, ticket và thời gian; sau đó đưa thay đổi vào Git qua PR/hotfix để desired state phản ánh runtime.

Không tắt reconciliation lâu hơn mức cần thiết. Nếu buộc phải suspend controller, ghi rõ resource/scope, người phê duyệt, thời hạn, điều kiện resume và ai xác nhận sau đó.

### 13.2. Drift reconciliation

Sau khi emergency change được codify:

- So sánh live state với manifest đã merge.
- Xác minh controller reconcile đúng commit.
- Kiểm tra không còn manual field hoặc annotation ngoài ý muốn.
- Đảm bảo rollback source và release metadata được cập nhật.
- Đóng emergency exception khi drift bằng 0 hoặc có ngoại lệ được chấp thuận.

## 14. Emergency change và break-glass access

Emergency change được dùng khi cần giảm thiểu tác động đang diễn ra hoặc ngăn một rủi ro nghiêm trọng. Tính khẩn cấp có thể rút ngắn approval path, nhưng không xóa yêu cầu truy vết.

### 14.1. Khi nào được kích hoạt?

Ví dụ:

- Production outage ảnh hưởng lớn tới người dùng.
- Security incident yêu cầu thu hồi credential hoặc chặn network path.
- Data corruption đang tiếp diễn.
- Deployment mới gây lỗi nghiêm trọng và cần rollback.
- Dependency hoặc cloud resource sắp hết capacity, đe dọa availability.

Không dùng emergency path để né code review, change window hoặc kiểm soát thường lệ vì tiện lợi.

### 14.2. Break-glass identity

Break-glass account/role cần:

- Danh tính cá nhân, không phải tài khoản dùng chung.
- MFA mạnh và xác thực bổ sung theo chính sách.
- Quyền giới hạn theo account/project/cluster và resource.
- Credential/session thời hạn ngắn.
- Justification bắt buộc gắn incident/change ID.
- Alert ngay khi được kích hoạt.
- Session/command recording nếu công cụ hỗ trợ.
- Tự động revoke hoặc hết hạn.
- Audit event gửi tới kho log độc lập với môi trường bị quản trị.

Không lưu credential khẩn cấp trong ticket, chat hoặc script. Cần kiểm thử quy trình break-glass định kỳ để chắc chắn có thể dùng khi identity provider chính gặp sự cố.

### 14.3. Emergency approval

Nếu tình huống cho phép, cần ít nhất một incident commander hoặc approver có thẩm quyền xác nhận:

- Lý do và tác động hiện tại.
- Target và phạm vi thay đổi.
- Hành động dự kiến và rollback/containment plan.
- Người thực thi và người giám sát.
- Thời điểm hết hiệu lực của quyền khẩn cấp.

Trong sự cố cần phản ứng tức thời, runbook có thể cho phép một số hành động containment đã định nghĩa trước. Khi đó phải ghi điều kiện kích hoạt, actor, action và yêu cầu hậu kiểm sau sự cố.

## 15. Ghi lại thao tác emergency change

Trong quá trình xử lý, ghi lại:

- Incident ID và severity.
- Người kích hoạt break-glass, MFA/session ID và approver.
- Quyền được cấp, thời điểm cấp và revoke.
- Resource/cluster/account/region bị tác động.
- Lệnh/API/action thực hiện, tham số không nhạy cảm.
- Before/after diff hoặc snapshot reference.
- Thời điểm bắt đầu/kết thúc và kết quả từng bước.
- Người xác minh health/business outcome.
- Hành động bị từ chối hoặc thất bại.

Không chỉ chụp màn hình terminal. Screenshot có thể hữu ích nhưng khó tìm kiếm, xác minh tính toàn vẹn và liên kết với resource. Ưu tiên structured audit event, command transcript và provider audit logs; screenshot là bằng chứng bổ sung.

### 15.1. Ví dụ emergency action record

~~~json
{
  "incidentId": "INC-2026-0918",
  "changeId": "EMG-2026-0017",
  "severity": "SEV-1",
  "activatedBy": "user-1842",
  "approvedBy": "user-2201",
  "breakGlassRole": "prod-containment-operator",
  "scope": {
    "environment": "production",
    "service": "orders-api",
    "cluster": "orders-prod"
  },
  "action": "rollback-deployment",
  "reason": "candidate release caused elevated 5xx",
  "before": {
    "release": "orders-api-v2.8.0",
    "trafficPercent": 100
  },
  "after": {
    "release": "orders-api-v2.7.4",
    "trafficPercent": 100
  },
  "startedAt": "2026-11-30T15:02:00Z",
  "completedAt": "2026-11-30T15:04:18Z",
  "verification": "pending"
}
~~~

Ví dụ chỉ mô tả record. Giá trị before/after phải lấy từ bằng chứng runtime, không điền theo kế hoạch dự kiến.

## 16. Đưa emergency change trở lại nguồn cấu hình chuẩn

Nếu thao tác khẩn cấp làm thay đổi runtime ngoài Git, cần codify thay đổi sau khi ổn định:

1. Export hoặc capture diff trước/sau.
2. Loại bỏ runtime noise, generated fields và secret values.
3. Xác định nguồn sở hữu cấu hình: Git manifest, Helm chart, Terraform, policy hoặc secret manager.
4. Tạo branch/hotfix với change ID và incident ID.
5. Review diff, chạy validation và policy checks.
6. Merge theo emergency review policy.
7. Chờ GitOps/controller reconcile desired state.
8. So sánh live state với source sau reconcile.
9. Revoke break-glass role/session và đóng exception.
10. Liên kết PR, commit, deployment và incident record.

Không commit plaintext secret hoặc dữ liệu nhạy cảm vào Git. Nếu emergency action xoay vòng secret, chỉ commit secret reference/version và cập nhật secret manager theo quy trình riêng.

### 16.1. Nếu không thể codify ngay

Có thể cần giữ exception tạm thời khi source chưa hỗ trợ trạng thái mới hoặc thay đổi phụ thuộc quyết định incident. Khi đó phải có owner, lý do, scope, expiry, compensating control và lịch review. Exception không có thời hạn trở thành cấu hình ngoài luồng không kiểm soát.

## 17. Rollback cũng cần audit trail

Rollback là một hành động thay đổi production và cần có bằng chứng tương đương deployment:

- Change/deployment ID liên kết release gây lỗi.
- Người hoặc workload identity kích hoạt rollback.
- Approval hoặc runbook condition cho phép rollback.
- Target version/artifact digest.
- Traffic weight hoặc resource revision trước/sau.
- Database/schema compatibility check.
- Thời điểm thực thi và kết quả health/business verification.
- Side effect hoặc data reconciliation còn tồn tại.

Có thể pre-authorize rollback theo guardrail, ví dụ error rate vượt ngưỡng trong thời gian xác định. Nhưng phải ghi rõ guardrail, metric source, decision event và controller thực thi. Tự động rollback không có nghĩa là không cần audit.

Không xóa record deployment thất bại sau khi rollback. Giữ cả hai để tái dựng trình tự và hiểu nguyên nhân.

## 18. Bảo vệ tính toàn vẹn của audit evidence

Audit log có giá trị khi có thể chứng minh log không bị sửa hoặc xóa trái phép. Không có một cơ chế đơn lẻ nào đảm bảo tuyệt đối, nên kết hợp nhiều lớp:

- Gửi log tới central account/project hoặc hệ thống độc lập với workload.
- Append-only hoặc immutable storage/WORM theo retention policy.
- Tách quyền ghi log khỏi quyền xóa/đổi retention.
- Bật audit cho chính hành động truy cập, export và thay đổi cấu hình log.
- Hash hoặc ký batch/event nếu cần phát hiện sửa đổi.
- Đồng bộ thời gian bằng nguồn tin cậy và lưu timestamp UTC.
- Giữ raw event cùng normalized event để điều tra.
- Sao lưu và kiểm thử khả năng khôi phục audit store.

### 18.1. Hash chain

Một cách phát hiện thay đổi thứ tự hoặc nội dung là liên kết hash:

~~~text
eventHash[n] = SHA256(canonicalEvent[n] + eventHash[n-1])
~~~

Nếu một event bị sửa hoặc xóa ở giữa chuỗi, hash các event sau sẽ không còn khớp. Cần bảo vệ anchor/checkpoint và signing key độc lập; nếu attacker có thể sửa cả log lẫn key thì hash chain đơn lẻ không đủ.

### 18.2. Time synchronization

Đồng bộ thời gian trên runner, cluster nodes, cloud workloads và audit collector. Lưu timestamp UTC cùng source timestamp và ingestion timestamp nếu có. Clock skew có thể làm sai thứ tự giữa approval, execution và runtime event.

### 18.3. Không chỉ lưu bản tóm tắt

Normalized audit event thuận tiện cho truy vấn, nhưng giữ raw provider event và reference tới nguồn gốc. Khi schema parser thay đổi, có thể tái xử lý raw event để kiểm tra kết luận.

## 19. Quyền truy cập, dữ liệu nhạy cảm và retention

Audit logs có thể chứa username, IP, resource name, command argument và metadata nội bộ. Một số request body còn có thể chứa token hoặc dữ liệu khách hàng.

Nguyên tắc:

- Không log secret, password, token, private key hoặc MFA code.
- Redact payload nhạy cảm trước khi gửi tới SIEM.
- Phân quyền đọc audit theo vai trò điều tra/compliance.
- Ghi lại ai đọc, export hoặc thay đổi retention của audit store.
- Dùng encryption at rest và in transit.
- Xác định retention theo yêu cầu pháp lý, hợp đồng, bảo mật và điều tra.
- Có legal hold khi incident hoặc investigation yêu cầu.
- Xóa dữ liệu hết hạn theo chính sách và ghi lại việc xóa.

Không đặt một thời hạn retention chung cho mọi log. Control-plane audit, application business audit, debug log và security event có mục đích, chi phí và yêu cầu lưu trữ khác nhau.

## 20. Correlation, monitoring và phát hiện thay đổi ngoài quy trình

Một audit trail cần truy vấn được bằng:

- Change ID / Incident ID.
- PR ID / commit SHA.
- Build ID / artifact digest.
- Approval ID / approver identity.
- Deployment ID / release ID.
- Cloud request ID / Kubernetes audit ID.
- Resource UID/generation.
- Correlation ID / trace ID.

### 20.1. Các cảnh báo nên có

- Production deployment không có approval hợp lệ.
- Artifact digest khác digest được duyệt.
- Thay đổi production ngoài deployment pipeline.
- Break-glass role được kích hoạt hoặc không được revoke đúng hạn.
- Role/IAM/security policy bị thay đổi ngoài change window.
- Audit logging bị tắt, đổi policy hoặc đổi retention.
- GitOps drift kéo dài quá thời hạn cho phép.
- Deployment thất bại nhưng vẫn tiếp tục nhận traffic.
- Rollback không có outcome verification.

### 20.2. SIEM và alert routing

Đưa audit events vào SIEM hoặc hệ thống phân tích tập trung. Alert cần có resource, actor, action, change ID và link tới raw evidence. Tránh alert chỉ ghi “unauthorized change” mà không chỉ ra resource hoặc principal liên quan.

## 21. Runbook điều tra một thay đổi production

Khi phát hiện thay đổi không mong muốn hoặc incident sau deployment:

1. Ghi incident ID, service, environment, resource và khoảng thời gian UTC.
2. Tìm control-plane audit event theo resource ID, request ID và actor.
3. Tìm deployment/pipeline record có cùng change ID hoặc deployment ID.
4. Xác minh artifact digest có khớp approval envelope không.
5. Kiểm tra PR, reviewer, approver, expiry và risk decision.
6. So sánh before/after state hoặc manifest diff.
7. Kiểm tra workload identity, assumed role và impersonation chain.
8. Đối chiếu application, database, ingress và runtime logs.
9. Xác định thao tác ngoài pipeline hoặc break-glass session.
10. Thu thập evidence theo chain of custody và hạn chế sửa nguồn gốc.
11. Chọn containment/rollback theo runbook và compatibility.
12. Sau khắc phục, codify emergency change và đóng quyền tạm thời.

Nếu không tìm thấy approval record, không kết luận ngay là hành động trái phép. Có thể hệ thống chưa liên kết đúng ID hoặc nguồn log bị thiếu. Ghi rõ khoảng trống bằng chứng và điều tra nguồn còn lại.

## 22. Bài thực hành: truy vết một emergency rollback

**Bối cảnh:** orders-api v2.8.0 được deploy vào production qua Canary rồi tăng lên 100%. Sau đó tỷ lệ 5xx tăng. On-call dùng break-glass role để rollback về v2.7.4. GitOps controller đang quản lý Deployment.

### Phần A – Xác minh approval

1. Tìm change ID, PR, commit SHA và artifact digest.
2. Xác minh approver, thời gian duyệt, environment và scope.
3. Kiểm tra digest thực tế có khớp approval envelope.
4. Xác định deployment strategy và rollback target đã được duyệt.

**Kết quả cần ghi:** approval evidence table.

### Phần B – Truy vết execution

1. Tìm pipeline ID, runner identity và deployment ID.
2. Tìm cloud/Kubernetes audit event cho lần deploy.
3. Ghi actor, effective principal, resource, action và result.
4. Xác định thời điểm traffic chuyển 5%, 50% và 100%.
5. Liên kết metric 5xx với release ID.

**Kết quả cần ghi:** timeline từ approval đến runtime.

### Phần C – Truy vết emergency rollback

1. Xác định ai kích hoạt break-glass và ai phê duyệt.
2. Ghi session ID, role, scope và expiry.
3. Tìm command/API action và before/after Deployment image.
4. Xác minh workload identity và Kubernetes audit actor.
5. Kiểm tra health, traffic và business outcome sau rollback.

**Kết quả cần ghi:** emergency action record và rollback verification.

### Phần D – Codify và đóng incident

1. Capture live diff và loại runtime-generated fields.
2. Tạo hotfix PR gắn incident/change ID.
3. Review, validate và merge source of truth.
4. Xác minh GitOps reconcile đúng revision.
5. Revoke break-glass access và đóng exception.
6. Viết timeline, evidence links, root cause và follow-up actions.

**Tiêu chí hoàn thành:** người học chứng minh được ai duyệt artifact nào, ai thực thi deployment/rollback, resource runtime đã đổi ra sao, kết quả được xác minh thế nào và emergency change đã trở lại nguồn cấu hình chuẩn.

## 23. Checklist lưu dấu vết approval, execution và emergency change

### Approval

- [ ] Change ID liên kết PR, commit và incident/ticket.
- [ ] Approver là danh tính cá nhân đã xác thực.
- [ ] Approval ghi rõ service, environment, target và scope.
- [ ] Approval gắn với artifact digest bất biến.
- [ ] Có risk classification, test evidence và rollback plan.
- [ ] Approval có expiry và bị vô hiệu khi artifact/scope thay đổi.
- [ ] Separation of duties phù hợp mức rủi ro.

### Execution

- [ ] Pipeline ID, job ID và workload identity được lưu.
- [ ] Human initiator và effective principal được phân biệt.
- [ ] Action, target, timestamps, result và correlation ID được ghi.
- [ ] Cloud/Kubernetes audit được bật và gửi về central store.
- [ ] Có before/after diff hoặc resource reference.
- [ ] Hành động denied/failed cũng được ghi nhận.
- [ ] Runtime outcome được xác minh, không chỉ dựa vào command exit code.

### Emergency change

- [ ] Break-glass có MFA, scope hẹp và thời hạn ngắn.
- [ ] Có incident ID, justification và approver/runbook condition.
- [ ] Session/command/API actions được ghi lại.
- [ ] Có alert khi quyền khẩn cấp được kích hoạt.
- [ ] Có người xác minh outcome.
- [ ] Live diff được capture và đưa về Git/source of truth.
- [ ] Quyền tạm thời được revoke và exception được đóng.
- [ ] Hậu kiểm có timeline, evidence và corrective actions.

### Evidence protection

- [ ] Audit logs được tập trung ngoài workload/account bị quản trị.
- [ ] Có append-only/WORM hoặc cơ chế phát hiện sửa đổi.
- [ ] Clock được đồng bộ và timestamp dùng UTC.
- [ ] Secret/PII được redacted và access được phân quyền.
- [ ] Retention, legal hold, backup và deletion policy được xác định.
- [ ] Có cảnh báo khi audit logging hoặc retention bị thay đổi.

**Ghi nhớ:** approval chứng minh ai cho phép thay đổi; execution audit chứng minh ai hoặc workload identity nào thực hiện; runtime evidence chứng minh hệ thống đã thay đổi ra sao. Ba lớp phải liên kết bằng change ID, deployment ID, artifact digest và resource identity. Emergency change cần break-glass có giới hạn, lưu thao tác, hậu kiểm và đưa cấu hình trở lại source of truth.

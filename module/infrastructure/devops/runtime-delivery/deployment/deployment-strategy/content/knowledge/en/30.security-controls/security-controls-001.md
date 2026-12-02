# Phân quyền tối thiểu cho thao tác triển khai, chuyển lưu lượng và đổi cờ

> **Chương: Bảo mật và kiểm soát.** Trong module DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này thiết kế quyền tối thiểu cho ba nhóm thao tác có ảnh hưởng trực tiếp tới production: thay đổi workload, điều chỉnh traffic và bật/tắt feature flag.

## 1. Vì sao phải giới hạn quyền triển khai?

Một pipeline có thể triển khai code đúng nhưng vẫn gây sự cố nếu identity của nó có quyền quá rộng. Ví dụ, một deploy token có quyền quản trị cluster có thể vô tình xóa namespace, đọc Secret của dịch vụ khác, sửa RBAC hoặc mở traffic tới backend chưa được kiểm thử.

Ba nhóm thao tác cần kiểm soát riêng:

- **Deploy workload:** thay image, Pod template, replica, config reference hoặc rollout strategy.
- **Traffic routing:** chuyển backend stable/candidate, thay tỷ lệ Canary, sửa route hoặc load balancer target.
- **Feature flag:** bật/tắt tính năng, thay cohort, percentage rollout hoặc policy theo tenant/region.

Các thao tác này có thể cùng nằm trong một release nhưng không nhất thiết cần cùng một quyền. Một người hoặc một automation có thể được phép triển khai image đã duyệt nhưng không được phép tăng Canary lên 100%; có thể chuyển traffic giữa hai backend được allowlist nhưng không được sửa hostname hoặc tạo route mới; có thể đọc trạng thái flag nhưng không được bật flag thanh toán trên production.

**Least privilege** nghĩa là mỗi identity chỉ nhận đúng action, resource, environment và thời hạn cần thiết để hoàn thành nhiệm vụ. Quyền cần được giới hạn theo mục tiêu cụ thể, kiểm tra lại ở thời điểm thực thi và có audit.

## 2. Mô hình rủi ro và ranh giới tin cậy

Trước khi cấp quyền, xác định những gì có thể bị lạm dụng:

| Nguồn rủi ro | Ví dụ | Hậu quả |
| --- | --- | --- |
| Pull request không tin cậy | Workflow từ fork chạy script tùy ý | Lộ deploy credential hoặc lấy quyền production |
| Build runner bị xâm nhập | Dependency/build script độc hại | Thay artifact hoặc đánh cắp token |
| Deploy token quá rộng | Có cluster-admin hoặc quyền đọc mọi Secret | Leo thang quyền và truy cập dữ liệu ngoài phạm vi |
| Route mutation không giới hạn | Có thể sửa hostname/backend bất kỳ | Chuyển traffic sang backend sai hoặc không an toàn |
| Flag admin quá rộng | Có thể bật mọi flag ở mọi môi trường | Kích hoạt tính năng chưa sẵn sàng hoặc thay đổi nghiệp vụ |
| Approval không gắn release | Duyệt digest A nhưng triển khai digest B | Triển khai nội dung chưa được xem xét |
| Audit không độc lập | Runner có quyền xóa log | Không thể truy vết sự cố |

Các ranh giới nên tách:

1. **Source/build trust:** mã nguồn, dependency, build runner và artifact registry.
2. **Release approval:** người review và người phê duyệt release.
3. **Deployment control plane:** controller có quyền thay đổi workload.
4. **Traffic control plane:** controller hoặc API chuyên trách thay đổi route/weight.
5. **Feature flag control plane:** dịch vụ quản lý flag và policy.
6. **Runtime identity:** ứng dụng đọc config/secret và gọi dependency khi chạy.

Không dùng một credential chung cho tất cả các ranh giới này. Nếu một runner bị xâm nhập, phạm vi ảnh hưởng cần bị giới hạn trong đúng nhiệm vụ của runner.

## 3. Phân biệt người dùng, pipeline và runtime identity

Mỗi danh tính có mục đích khác nhau:

| Identity | Nhiệm vụ | Quyền nên có |
| --- | --- | --- |
| Developer | Tạo thay đổi source/manifests | Push branch, mở pull request |
| Reviewer | Đánh giá code và cấu hình | Review/approve theo policy |
| Release approver | Cho phép release tới môi trường cụ thể | Approve release manifest có digest |
| Build runner | Build, test, scan và publish artifact | Đọc source, ghi đúng registry/project |
| Release orchestrator | Kiểm tra approval và điều phối bước phát hành | Đọc metadata, gọi action đã allowlist |
| Deploy controller | Cập nhật workload được quản lý | Patch đúng workload trong namespace được cấp |
| Traffic controller | Thay đổi route/weight được duyệt | Sửa đúng route hoặc custom resource được quản lý |
| Flag administrator | Thay đổi flag/policy trong phạm vi | Write đúng project, environment và flag |
| Runtime service account | Chạy ứng dụng và gọi dependency | Chỉ đọc secret/cấu hình và gọi API cần thiết |
| Auditor | Xem lịch sử thay đổi | Read-only audit, không có quyền sửa |

Build runner không cần quyền deploy production. Runtime service account không cần quyền patch Deployment. Traffic controller không cần quyền đọc database password. Flag SDK trong ứng dụng thường chỉ cần đọc flag evaluation result; nó không cần quyền quản trị flag.

### 3.1. Tách người tạo thay đổi và người phê duyệt

Với production, áp dụng separation of duties theo mức rủi ro:

- Người tạo pull request không tự phê duyệt cuối nếu policy yêu cầu reviewer độc lập.
- Người thay đổi RBAC không tự cấp và tự phê duyệt quyền vừa tạo.
- Người phê duyệt xác nhận đúng release ID, artifact digest, environment và phạm vi traffic.
- Automation chỉ thực thi khi approval còn hiệu lực và input không thay đổi.

Approval là một điều kiện của release gate; nó không tự cấp quyền API. Một action chỉ được thực hiện khi cả approval hợp lệ và identity thực thi có authorization tương ứng.

## 4. Mô hình quyền theo action, resource, environment và thời gian

Một permission nên được mô tả bằng nhiều chiều thay vì chỉ nói “được deploy”:

| Chiều | Câu hỏi cần giới hạn | Ví dụ |
| --- | --- | --- |
| Action | Được làm gì? | Deploy digest, pause rollout, set traffic weight, update flag |
| Resource | Được thay đổi đối tượng nào? | Deployment orders-api, HTTPRoute orders-api, flag checkout-v2 |
| Environment | Ở đâu? | Development, staging, production |
| Target | Được chuyển tới đâu? | Backend stable/candidate đã allowlist |
| Range | Được thay đổi trong giới hạn nào? | Canary tối đa 25%, replicas 3–12 |
| Condition | Khi nào được phép? | Approval hợp lệ, scan pass, health gate pass |
| Time | Quyền tồn tại bao lâu? | Token chỉ có hiệu lực trong thời gian job |
| Identity | Ai thực hiện? | OIDC subject của workflow production đã bảo vệ |

Ví dụ một quyền đủ cụ thể:

> Release orchestrator được phép yêu cầu deploy image digest đã duyệt cho Deployment orders-api trong namespace production; traffic controller được phép tăng route orders-api theo các mức 5%, 10%, 25% khi release gate đạt; flag administrator được phép bật checkout-v2 cho cohort đã duyệt trong production. Các quyền hết hạn theo release và không bao gồm quyền đọc Secret hoặc sửa RBAC.

## 5. Quyền triển khai workload

Thay đổi Pod template có thể làm thay đổi nhiều thứ hơn image:

- Container image, command và arguments.
- Environment variables, ConfigMap/Secret references.
- ServiceAccount và quyền runtime.
- Security context, capabilities và volume mounts.
- Network behavior, ports và probes.
- Replica count, resources và scheduling constraints.

Vì vậy, quyền patch Deployment là quyền mạnh. Một actor có thể patch Pod template để gắn ServiceAccount có quyền cao hoặc mount dữ liệu mà nó không được phép đọc nếu không có policy bổ sung.

### 5.1. Phân chia quyền deploy

Một mô hình an toàn hơn:

1. CI build và publish artifact bất biến.
2. Release orchestrator xác minh digest, provenance, scan và approval.
3. Orchestrator gửi một yêu cầu deploy có schema rõ ràng tới deployment controller.
4. Controller xác thực release manifest, target và policy.
5. Controller chỉ thay đổi workload được quản lý.
6. Health gate và business gate xác minh kết quả.

CI runner không nhận quyền cluster-admin. Nó không gửi shell command tùy ý hoặc manifest tùy ý lên production.

### 5.2. Kubernetes RBAC: giới hạn theo namespace và resource name

Ví dụ Role cho một controller chuyên triển khai orders-api:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-deployment-controller
  namespace: production
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    resourceNames: ["orders-api"]
    verbs: ["get", "patch", "update"]
  - apiGroups: ["apps"]
    resources: ["replicasets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["events"]
    verbs: ["get", "list", "watch"]
~~~

RoleBinding gắn quyền với một service account chuyên dụng:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-deployment-controller
  namespace: production
subjects:
  - kind: ServiceAccount
    name: orders-deployment-controller
    namespace: production
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-deployment-controller
~~~

Ví dụ này giới hạn API resource và namespace. resourceNames giúp giới hạn các thao tác được hỗ trợ tới object có tên cụ thể; các verb như list/watch có quy tắc lọc theo field selector và không phải mọi request đều được giới hạn theo cùng cách. Kiểm tra hành vi thực tế bằng authorization test của cluster.

**Giới hạn quan trọng:** Kubernetes RBAC không giới hạn field-level. Quyền patch Deployment orders-api vẫn có thể cho phép sửa các trường khác trong object đó, bao gồm Pod template. RBAC cũng không tự xác minh image digest đã được phê duyệt hoặc cấm thay serviceAccountName.

Vì vậy, Role trên nên thuộc về controller đáng tin cậy, không cấp trực tiếp cho mọi CI job. Kết hợp admission policy hoặc controller validation để giới hạn:

- Image registry và digest được phép.
- ServiceAccount runtime được phép gắn.
- Security context và volume mount.
- Config/Secret reference nằm trong allowlist.
- Replica min/max và resource requests/limits.
- Release ID/approval metadata.

### 5.3. ServiceAccount riêng và token ngắn hạn

Tạo service account riêng cho từng controller. Không dùng default service account cho pipeline.

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-deployment-controller
  namespace: production
automountServiceAccountToken: false
~~~

Nếu controller cần gọi Kubernetes API, cấp token theo cơ chế workload identity/token projection mà nền tảng hỗ trợ và mount đúng vào controller. Không tự động mount token vào mọi Pod chỉ vì namespace có service account.

Không dùng token dài hạn nhúng trong CI secret. Với cloud IAM, ưu tiên OIDC federation hoặc workload identity có thời hạn ngắn và trust condition giới hạn.

## 6. Kiểm soát quyền chuyển traffic

Chuyển traffic có thể ảnh hưởng toàn bộ người dùng dù code không đổi. Một quyền “sửa Ingress” hoặc “patch HTTPRoute” quá rộng có thể cho phép:

- Đổi hostname hoặc path.
- Chuyển backend sang service không được duyệt.
- Bỏ TLS hoặc thay parent Gateway.
- Đưa traffic sang namespace khác.
- Tăng Canary từ 5% lên 100%.
- Xóa route hoặc tạo đường truy cập ngoài dự kiến.

Tách quyền traffic khỏi quyền deploy. Deployment controller có thể triển khai candidate; traffic controller mới có quyền chuyển route sau khi gate đạt.

### 6.1. Mô tả action routing rõ ràng

Thay vì cấp quyền sửa route tổng quát, expose các action giới hạn:

| Action | Input được phép | Giới hạn |
| --- | --- | --- |
| Preview candidate | Release ID và backend candidate | Chỉ nội bộ, không mở public route |
| Set Canary weight | 5, 10 hoặc 25 | Không vượt maximum weight đã duyệt |
| Promote stable | Candidate đã đạt gate | Chỉ service và route được chỉ định |
| Pause rollout | Release ID | Giữ nguyên route hiện tại |
| Route back | Stable backend đã xác minh | Chỉ khi compatibility gate cho phép |
| End rollback window | Release ID và approval | Không xóa pool cũ trước điều kiện cleanup |

Controller phải kiểm tra backend name, namespace, port, hostname, weight range và approval scope trước khi sửa route.

### 6.2. Ví dụ Role giới hạn HTTPRoute

Ví dụ sau chỉ cho traffic controller đọc và patch một HTTPRoute:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-traffic-controller
  namespace: production
rules:
  - apiGroups: ["gateway.networking.k8s.io"]
    resources: ["httproutes"]
    resourceNames: ["orders-api"]
    verbs: ["get", "patch", "update"]
~~~

RoleBinding phải gắn với service account riêng của traffic controller. Không cấp quyền sửa Gateway, GatewayClass, ReferenceGrant hoặc mọi HTTPRoute nếu workflow chỉ cần đổi weight của route orders-api.

Tuy vậy, patch một HTTPRoute vẫn có thể thay nhiều field của route. Cần admission policy hoặc controller chuyên trách để enforce:

- Hostname và parentRefs không thay đổi ngoài allowlist.
- Backend chỉ là Service stable/candidate được đăng ký.
- Port và namespace đúng.
- Tổng weight hợp lệ.
- Maximum candidate weight không vượt release approval.
- Không cho thêm backend tùy ý hoặc redirect ra ngoài.

### 6.3. Kiểm soát tỷ lệ Canary

Giả sử release được duyệt với maximum weight 25%. Traffic controller không được phép tăng lên 50% chỉ vì operator gửi request hợp lệ về mặt API.

Policy cần xác minh:

1. Release ID đúng với route.
2. Artifact digest candidate khớp release manifest.
3. Approval chưa hết hạn.
4. Weight nằm trong danh sách được duyệt.
5. Technical/business gate của bước trước đã pass.
6. Stable backend vẫn healthy.
7. Không có hard guardrail hoặc incident đang mở.

Nếu metric thiếu hoặc stale, pause promotion. Không diễn giải “không có alert” thành “gate đã đạt”.

## 7. Kiểm soát quyền đổi feature flag

Feature flag là một control plane có thể thay đổi hành vi ứng dụng mà không cần deploy code. Vì vậy, quyền ghi flag có thể tương đương quyền thay đổi logic production.

Ví dụ flag có thể:

- Bật checkout v2.
- Thay payment provider.
- Bật migration đọc/ghi song song.
- Cho phép một nhóm tenant dùng API mới.
- Tắt kill switch của một dependency.
- Thay đổi giới hạn hoặc policy nghiệp vụ.

Một lỗi phân quyền có thể làm tính năng chưa sẵn sàng được bật cho toàn bộ người dùng, hoặc mở một luồng thanh toán/giao dịch ngoài kế hoạch.

### 7.1. Tách quyền đọc và quyền ghi

| Actor | Quyền phù hợp |
| --- | --- |
| Runtime SDK | Đọc/evaluate flag theo environment và context |
| Developer | Tạo đề xuất thay đổi flag qua pull request hoặc change request |
| Flag operator | Thay đổi flag cụ thể trong môi trường được cấp |
| Release approver | Duyệt flag, cohort, percentage và thời hạn |
| Auditor | Xem lịch sử, targeting và người thay đổi |

Không nhúng admin API key của flag service vào ứng dụng. SDK runtime thường chỉ cần client key hoặc credential read-only theo cơ chế của nhà cung cấp. Quyền admin chỉ dùng ở control plane.

### 7.2. Scope flag permission

Giới hạn quyền theo:

- Project hoặc workspace.
- Environment (development, staging, production).
- Flag key cụ thể.
- Action (read, update value, change targeting, archive).
- Cohort/tenant/region allowlist.
- Maximum rollout percentage.
- Approval và change window.

Một operator có thể được phép đổi flag checkout-v2 ở staging nhưng không có quyền thay payment-live-mode ở production.

### 7.3. Không coi feature flag là authorization

Feature flag điều khiển khả năng hiển thị hoặc hành vi tính năng; nó không thay thế kiểm tra quyền truy cập. API vẫn phải kiểm tra authorization phía server cho từng request. Không dùng flag để cấp quyền admin hoặc bỏ qua tenant isolation.

### 7.4. Flag có thể tạo side effect không thể rollback

Tắt flag không xóa dữ liệu đã được ghi, không đảo payment, không thu hồi email đã gửi và không khôi phục schema. Trước khi bật flag:

- Xác định hành vi và side effect.
- Xác định dữ liệu có tương thích với code cũ không.
- Có kill switch và owner.
- Đặt cohort/percentage/expiry.
- Xác minh metric và audit.
- Chuẩn bị data repair hoặc roll-forward nếu flag đã tạo state mới.

## 8. OIDC và credential ngắn hạn cho CI/CD

CI runner có thể dùng OIDC federation để nhận credential tạm thời từ cloud IAM thay vì lưu access key dài hạn trong repository secret.

Luồng tổng quát:

1. Workflow đã được tin cậy yêu cầu OIDC token.
2. IAM kiểm tra issuer, audience, subject và claims.
3. Trust policy chỉ cho phép repository, protected branch, workflow và environment được chỉ định.
4. IAM cấp credential ngắn hạn gắn với role hẹp.
5. Job thực hiện action được duyệt.
6. Credential hết hạn sau thời gian ngắn.

Claims nên giới hạn:

- Repository/project cụ thể.
- Protected branch hoặc protected environment.
- Workflow/job cụ thể nếu nền tảng hỗ trợ.
- Audience đúng với cloud provider.
- Cloud account/project và environment đích.

Không cấp production role cho mọi branch hoặc pull request từ fork. Workflow không tin cậy không được phép đổi token thành deploy credential.

### 8.1. Tách role theo chức năng

Có thể tạo các role riêng:

- Artifact publisher: ghi đúng repository trong registry.
- Deployment role: yêu cầu deploy cho một service/namespace.
- Traffic role: thay weight cho một route được chỉ định.
- Flag role: thay đổi một nhóm flag trong một environment.
- Audit role: đọc release/audit record.

Không tạo một role release-admin có toàn bộ quyền trên chỉ để giảm cấu hình. Nếu orchestrator cần gọi nhiều controller, hãy dùng API trung gian và xác thực từng action.

## 9. Secret và runtime permission không thuộc quyền deploy

Quyền triển khai không nên tự động bao gồm quyền đọc secret value. Người deploy thường chỉ cần biết Secret reference hoặc secret version metadata.

Tách:

- CI/deploy identity: cập nhật workload template với reference đã được duyệt.
- Runtime identity: đọc credential cần cho ứng dụng.
- Secret manager admin: tạo, rotate, revoke và phân quyền secret.

Không cấp quyền đọc tất cả Kubernetes Secrets cho deployer. Tránh đưa password/token vào manifest, annotation, release record hoặc log. Nếu deploy controller cần kiểm tra secret reference, chỉ cung cấp metadata trạng thái/version từ một API an toàn.

Tương tự, traffic controller không cần quyền đọc database password; feature flag controller không cần quyền patch Deployment. Quyền nên theo nhiệm vụ, không theo sự tiện lợi.

## 10. Admission policy và policy-as-code

RBAC quyết định identity có thể gọi API action nào trên resource. Nó không luôn kiểm soát được nội dung field-level của object. Admission policy hoặc controller validation có thể kiểm tra nội dung trước khi chấp nhận thay đổi.

### Deployment policy

- Chỉ image từ registry allowlist và pin digest.
- Chỉ service account runtime đã duyệt.
- Cấm privileged container và hostPath ngoài policy.
- Giới hạn replica/resources.
- Chỉ dùng ConfigMap/Secret reference đã allowlist.
- Yêu cầu release ID, config revision và artifact metadata.

### Traffic policy

- Chỉ sửa route có owner và release ID hợp lệ.
- Chỉ chọn backend stable/candidate đã đăng ký.
- Không thay hostname, TLS hoặc parent Gateway ngoài quyền.
- Candidate weight không vượt mức đã duyệt.
- Không cho route tới namespace hoặc service ngoài allowlist.

### Feature flag policy

- Flag nhạy cảm cần approval độc lập.
- Production percentage có giới hạn.
- Cohort/tenant phải nằm trong allowlist.
- Flag có owner và expiry/cleanup date.
- Thay đổi flag được ghi audit.
- Không cho flag bypass authorization hoặc security control.

Policy-as-code phải được enforce ở control plane. Một file YAML mô tả policy nhưng không có admission/controller thực thi thì chưa tạo ra ranh giới bảo vệ.

## 11. Approval scope phải khớp với action

Approval không nên chỉ ghi “đã duyệt release”. Nó cần xác định:

- Release ID và artifact digest.
- Service, environment, cluster và namespace.
- Config revision/secret reference metadata.
- Traffic route và maximum weight.
- Feature flag key, cohort và percentage.
- Thời gian hiệu lực.
- Health/business gate bắt buộc.
- Rollback target và data compatibility.

Nếu approver duyệt Canary 10% nhưng controller được phép tăng 100%, approval scope và execution permission không khớp. Cần giới hạn cả hai phía: approval không cấp vượt quyền, và controller không thể thực hiện vượt phạm vi approval.

### 11.1. Chống thay đổi sau approval

Trước khi thực thi:

1. Đọc release manifest bất biến.
2. Xác minh artifact digest và config revision.
3. Xác minh approval còn hiệu lực.
4. Xác minh target environment và resource scope.
5. Kiểm tra policy version và guardrail hiện tại.
6. Thực thi đúng action đã được duyệt.
7. Ghi actual state và kết quả.

Nếu digest, target, route, flag percentage hoặc policy thay đổi, yêu cầu revalidation hoặc approval mới theo policy.

## 12. Break-glass và quyền khẩn cấp

Break-glass dành cho incident khi quy trình bình thường không đáp ứng thời gian xử lý. Không dùng nó như một tài khoản admin dự phòng thường trực.

Một quy trình break-glass cần:

- Identity cá nhân có thể truy vết.
- MFA/strong authentication.
- Incident ID và lý do.
- Scope/resource/action cụ thể.
- Thời hạn ngắn, tự hết hạn.
- Audit log được lưu ngoài phạm vi quyền của người thao tác.
- Thông báo cho incident commander/security owner.
- Hậu kiểm độc lập.
- Thu hồi credential/quyền ngay sau incident.

Ví dụ, operator có thể cần route traffic về stable trong một incident. Cấp quyền route-back tới backend đã biết, không cấp quyền sửa mọi route, IAM hoặc feature flag toàn tổ chức.

## 13. Audit trail và quan sát quyền

Mỗi action quan trọng cần ghi:

- Actor (user hoặc workload identity).
- Action và resource.
- Environment, cluster, namespace/project.
- Release ID và artifact digest.
- Config revision, route weight hoặc flag revision.
- Approval ID, approver và expiry.
- Policy version và kết quả authorization.
- Timestamp, request ID và execution result.
- Lý do pause, abort, override hoặc break-glass.

Không ghi secret value, token hoặc payload nhạy cảm. Audit log nên append-only hoặc được lưu ở hệ thống mà deploy identity không có quyền sửa/xóa.

### 13.1. Alert về quyền bất thường

Thiết lập cảnh báo cho:

- Role/RoleBinding/ClusterRoleBinding mới hoặc thay đổi.
- Service account được cấp quyền rộng bất thường.
- Deployment đổi serviceAccountName hoặc security context.
- Image ngoài registry allowlist.
- HTTPRoute đổi hostname/backend/parentRef ngoài kế hoạch.
- Canary weight vượt maximum.
- Flag production nhạy cảm bật ngoài change window.
- OIDC token từ branch/workflow không tin cậy.
- Thao tác break-glass hoặc audit logging bị gián đoạn.

## 14. Kiểm tra quyền trước và sau khi triển khai

### 14.1. Kubernetes authorization test

Có thể dùng kubectl auth can-i để xác minh một identity được phép thực hiện action:

~~~bash
kubectl auth can-i patch deployments/orders-api \
  --namespace production \
  --as system:serviceaccount:production:orders-deployment-controller

kubectl auth can-i get secrets \
  --namespace production \
  --as system:serviceaccount:production:orders-deployment-controller

kubectl auth can-i patch httproutes.gateway.networking.k8s.io/orders-api \
  --namespace production \
  --as system:serviceaccount:production:orders-traffic-controller
~~~

Kết quả mong muốn theo thiết kế:

- Deployment controller có thể patch đúng Deployment được giao.
- Deployment controller không đọc Secret nếu không có nhu cầu.
- Traffic controller có thể patch đúng HTTPRoute được giao.
- Cả hai identity không có quyền quản trị cluster hoặc sửa RBAC.

Lưu ý: lệnh can-i kiểm tra authorization ở lớp RBAC/authorizer; nó không chứng minh admission policy sẽ chấp nhận object, không kiểm tra field-level business rule và không xác nhận release approval. Cần test cả positive và negative path ở môi trường staging.

### 14.2. Negative test quan trọng

- Thử patch Deployment service khác.
- Thử đổi image sang registry ngoài allowlist.
- Thử gắn ServiceAccount quyền cao.
- Thử đọc Secret không thuộc service.
- Thử đổi hostname/parent Gateway của HTTPRoute.
- Thử tăng Canary weight vượt maximum.
- Thử bật flag nhạy cảm không có approval.
- Thử dùng token hết hạn hoặc từ workflow fork.
- Thử thực thi khi approval đã hết hạn.

Một policy tốt phải từ chối rõ ràng các thao tác vượt phạm vi, đồng thời ghi lại lý do từ chối.

## 15. Áp dụng quyền tối thiểu theo deployment strategy

| Chiến lược | Quyền deploy | Quyền traffic | Quyền feature flag | Gate cần có |
| --- | --- | --- | --- | --- |
| Recreate | Thay workload đúng service; quyền dừng/khởi động theo scope | Có thể cần drain/enable endpoint | Chỉ flag nằm trong release plan | Maintenance window, readiness và recovery |
| Rolling Update | Patch đúng Deployment và theo dõi rollout | Giữ route stable; chỉ controller được phép thay endpoint nếu cần | Giữ flag tương thích giữa Pod cũ/mới | maxSurge/maxUnavailable, health và compatibility |
| Blue-Green | Tạo/cập nhật pool candidate đã allowlist | Preview nội bộ, sau đó cutover stable route | Có thể giới hạn flag cho Green/candidate cohort | Candidate health, data compatibility, cutover approval |
| Canary | Deploy candidate và scale trong range | Tăng weight theo mức đã duyệt | Bật flag theo cohort/percentage đã duyệt | Min sample, observation window và hard guardrail |

### 15.1. Recreate

Quyền dừng và khởi động workload có thể gây downtime. Hạn chế action theo service và maintenance window. Không để pipeline tự thay network policy hoặc database migration ngoài release scope.

### 15.2. Rolling Update

Controller có thể patch Pod template và quan sát rollout. Giới hạn maxSurge/maxUnavailable bằng policy hoặc controller validation; không cho một job tăng đồng thời nhiều workload ngoài kế hoạch.

### 15.3. Blue-Green

Deploy controller quản lý pool candidate; traffic controller chỉ được preview và cutover giữa hai backend đã đăng ký. Không cấp quyền xóa Blue ngay sau cutover nếu rollback window chưa kết thúc.

### 15.4. Canary

Tách quyền deploy candidate, set route weight và đổi feature flag. Một release có thể được phép deploy candidate nhưng chỉ được route tối đa 10%; muốn tăng thêm cần gate/approval tương ứng. Không dùng flag để mở rộng quyền truy cập dữ liệu hoặc bỏ qua server-side authorization.

## 16. Bài thực hành: phân quyền cho một release Canary

### Bối cảnh

Nhóm phát hành orders-api v3.2.0 lên production:

- Candidate được triển khai trong namespace production.
- Canary bắt đầu ở 5%, tối đa 25%.
- Release có flag checkout-v2, chỉ bật cho một cohort test đã duyệt.
- CI chạy từ fork được phép chạy unit test.
- GitOps controller đồng bộ desired state.
- Traffic controller quản lý HTTPRoute orders-api.

### Nhiệm vụ

1. Chọn identity cho build, deploy, traffic và flag.
2. Xác định quyền mỗi identity cần và không cần.
3. Thiết kế approval scope cho image digest, route weight và flag cohort.
4. Xác định policy chặn route tới backend không được duyệt.
5. Xác định vì sao CI từ fork không được nhận production credential.
6. Viết negative test cho quyền đọc Secret và tăng weight vượt 25%.

### Gợi ý lời giải

Build runner chỉ đọc source, chạy test và publish artifact vào repository được phép. Release orchestrator xác minh digest và approval. Deployment controller patch đúng Deployment orders-api và không đọc Secret. Traffic controller chỉ patch HTTPRoute orders-api, chỉ chọn stable/candidate Service đã allowlist và không vượt weight 25%. Flag administrator chỉ được thay checkout-v2 trong production và cohort đã duyệt; runtime SDK chỉ đọc/evaluate flag.

Approval gắn với release ID, digest, namespace, route, maximum weight 25%, flag key, cohort và thời hạn. Admission/controller validation từ chối backend ngoài allowlist, weight 50%, hostname mới hoặc flag nhạy cảm không có approval. Workflow từ fork không thỏa OIDC trust condition nên không nhận production role. Negative test xác minh deployer không đọc Secret và traffic controller không thể vượt maximum weight.

## 17. Checklist least privilege cho release

### Identity và approval

- [ ] Build, deploy, traffic, flag và runtime identity được tách.
- [ ] Người tạo, reviewer và approver có trách nhiệm rõ.
- [ ] Approval gắn release ID, digest, environment và action scope.
- [ ] Approval có expiry và bị vô hiệu khi target/digest thay đổi.
- [ ] Workflow từ fork/branch không tin cậy không nhận production credential.

### Workload deployment

- [ ] Deployer chỉ thao tác đúng namespace và resource.
- [ ] Không cấp cluster-admin hoặc wildcard.
- [ ] Image registry/digest và runtime ServiceAccount được allowlist.
- [ ] Admission/controller validation giới hạn field nhạy cảm.
- [ ] Deployer không đọc Secret nếu chỉ cần tham chiếu.
- [ ] Token/credential ngắn hạn và được audit.

### Traffic routing

- [ ] Traffic controller tách khỏi deploy controller.
- [ ] Chỉ route được quản lý mới có thể thay đổi.
- [ ] Backend, hostname, port và namespace được allowlist.
- [ ] Canary maximum weight được enforce.
- [ ] Pause/abort/route-back có điều kiện và audit.
- [ ] Không xóa stable pool trước khi hết rollback window.

### Feature flag

- [ ] Runtime SDK chỉ có quyền đọc/evaluate.
- [ ] Admin write được giới hạn theo project/environment/flag.
- [ ] Flag nhạy cảm cần approval độc lập.
- [ ] Cohort/percentage/expiry được xác định.
- [ ] Flag không thay thế authorization.
- [ ] Có owner, audit và kế hoạch dọn flag.

### Kiểm tra và audit

- [ ] Có positive và negative authorization test.
- [ ] RBAC, admission policy và controller validation được kiểm thử.
- [ ] Audit log nằm ngoài quyền sửa/xóa của deploy identity.
- [ ] Alert cho quyền bất thường và break-glass.
- [ ] Đã diễn tập permission denied, approval expiry và route-back.

## Ghi nhớ

Triển khai workload, chuyển traffic và đổi feature flag là ba quyền độc lập. Tách identity cho build, deploy, traffic, flag và runtime; giới hạn theo action, resource, environment, target, range, approval và thời hạn. CI runner không cần cluster-admin, deployer không cần đọc mọi Secret, traffic controller không cần sửa RBAC và runtime SDK không cần quyền ghi flag.

Kubernetes RBAC giới hạn API resource và namespace nhưng không tự giới hạn field-level; kết hợp admission policy hoặc controller validation để chặn image, ServiceAccount, backend, hostname và traffic weight ngoài allowlist. Feature flag admin cần scope theo project/environment/key/cohort; flag không thay authorization. Dùng OIDC/credential ngắn hạn, approval gắn release digest, negative tests và audit độc lập. Chỉ cho phép automation thực hiện đúng action đã duyệt và dừng khi policy hoặc health gate không đạt.

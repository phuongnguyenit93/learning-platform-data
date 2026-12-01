# Phối hợp phê duyệt thủ công với thao tác tự động có giới hạn quyền

> **Chương: CI/CD và GitOps.** Trong module DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này giải thích cách kết hợp quyết định phê duyệt của con người với pipeline và GitOps controller, đồng thời giới hạn chính xác những hành động tự động được phép thực hiện.

## 1. Vì sao cần cả phê duyệt thủ công và tự động hóa?

CI/CD giúp build, kiểm thử, đóng gói, phát hành và quan sát phần mềm theo quy trình lặp lại. GitOps giúp mô tả trạng thái mong muốn bằng Git và để controller đồng bộ trạng thái đó vào môi trường. Tuy nhiên, tự động hóa toàn bộ mọi quyết định có thể tạo ra rủi ro nếu hệ thống tự triển khai thay đổi có tác động lớn mà không có người chịu trách nhiệm xem xét.

Ngược lại, nếu mọi thao tác đều phải có người đăng nhập, chạy lệnh và sửa tài nguyên trực tiếp, quy trình dễ chậm, thiếu nhất quán và khó kiểm toán.

Một mô hình phù hợp kết hợp hai phần:

- **Con người phê duyệt quyết định có ý nghĩa:** xác nhận đúng artifact, đúng môi trường, đúng phạm vi, bằng chứng kiểm thử và kế hoạch phục hồi.
- **Máy thực hiện thao tác đã được giới hạn:** triển khai đúng artifact đã duyệt, đúng namespace/cluster, đúng chiến lược, đúng tỷ lệ traffic và đúng thời hạn quyền.

Phê duyệt không nên là một nút “đồng ý mọi thứ”. Nó phải gắn với một release cụ thể và một tập hành động cụ thể. Sau khi phê duyệt, pipeline chỉ được làm những gì đã được xác định trước.

## 2. Phân biệt phê duyệt, thực thi và xác minh

Ba hoạt động này có mục tiêu và quyền hạn khác nhau:

| Hoạt động | Câu hỏi | Người/máy thực hiện | Bằng chứng |
| --- | --- | --- | --- |
| Review | Thay đổi này có đúng, an toàn và phù hợp không? | Reviewer, owner, security/release approver | Pull request, policy result, test report |
| Approval | Có cho phép release cụ thể tiến tới bước tiếp theo không? | Người có thẩm quyền theo môi trường/phạm vi | Approval record, actor, timestamp, release digest |
| Execution | Thực hiện deploy/traffic change/rollback đã được cho phép | CI/CD runner hoặc GitOps controller | Deployment event, controller reconciliation, command/action log |
| Verification | Kết quả sau thao tác có đạt điều kiện không? | Automated checks và người vận hành khi cần | Health, SLI, business metric, data checks |

Một người có thể review thay đổi nhưng không nhất thiết có quyền deploy production. Người phê duyệt không nên có quyền sửa artifact sau khi duyệt. Runner có thể có quyền cập nhật đúng một workload nhưng không có quyền cấp thêm quyền cho chính nó.

Tách các vai trò này giúp giảm nguy cơ một credential hoặc một tài khoản có thể vừa tạo thay đổi, tự phê duyệt, tự mở rộng quyền và xóa dấu vết.

## 3. Phê duyệt phải gắn với release bất biến

Một approval chỉ có ý nghĩa nếu đối tượng được duyệt không thay đổi sau đó. Nếu người duyệt xác nhận image tag latest, nhưng tag bị đẩy sang image khác trước khi deploy, pipeline có thể triển khai artifact chưa được xem xét.

Release cần được nhận dạng bằng một manifest hoặc release record có ít nhất:

- Source commit và repository.
- Artifact/image digest bất biến.
- Build ID và kết quả kiểm thử.
- SBOM/attestation hoặc chữ ký nếu quy trình yêu cầu.
- Config revision và secret references (không chứa secret value).
- Database/schema compatibility.
- Môi trường và phạm vi triển khai.
- Chiến lược rollout, tỷ lệ traffic/wave.
- Health gate, business gate và rollback target.

Ví dụ release record:

~~~yaml
release:
  id: orders-api-2026-11-30.42
  service: orders-api
  source:
    commit: "7f3a91c"
    repository: platform/orders-api
  artifact:
    image: registry.example.com/team/orders-api
    digest: "sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
  configuration:
    revision: orders-prod-config-44
  target:
    environment: production
    cluster: prod-ap-southeast
    namespace: orders
  rollout:
    strategy: canary
    initialWeight: 5
    maximumWeight: 25
  evidence:
    tests: passed
    securityScan: passed
    compatibility: passed
~~~

Đây là ví dụ metadata, không phải schema chuẩn của một CI/CD vendor. Không ghi password, token, private key hoặc secret value vào release record.

Approval phải tham chiếu đúng release ID và digest. Nếu artifact, config revision, target environment hoặc rollout plan thay đổi sau approval, approval cũ phải hết hiệu lực hoặc cần được đánh giá lại theo policy.

## 4. Separation of duties và quyền phê duyệt

Separation of duties (SoD) là nguyên tắc chia trách nhiệm để một cá nhân hoặc một credential không thể tự thực hiện toàn bộ chuỗi thay đổi có rủi ro cao.

Ví dụ vai trò:

| Vai trò | Trách nhiệm | Quyền phù hợp |
| --- | --- | --- |
| Developer | Tạo code và đề xuất thay đổi | Push branch, mở pull request |
| Reviewer | Kiểm tra code, test, compatibility | Review/approve code theo policy |
| Release approver | Cho phép phát hành tới môi trường được quản lý | Approve release manifest cụ thể |
| Security approver | Xem xét thay đổi nhạy cảm, quyền và supply chain | Approve security gate hoặc exception |
| CI runner | Build/test/đưa artifact tới registry | Quyền build và publish artifact trong phạm vi |
| Deploy controller | Đồng bộ workload đã được duyệt | Quyền triển khai giới hạn theo cluster/namespace/resource |
| Operator/on-call | Xử lý incident và recovery | Quyền vận hành có audit, có thể tách break-glass |

Không phải release nào cũng cần nhiều approver. Mức phê duyệt nên tương xứng với rủi ro:

- Development: thường tự động sau khi test đạt.
- Staging: có thể yêu cầu owner hoặc test gate tùy dữ liệu.
- Production thông thường: approval của release owner hoặc nhóm trực theo policy.
- Production thay đổi quyền, network, schema phá hủy hoặc payment: có thể cần reviewer/approver độc lập bổ sung.

### 4.1. Không dùng approval để thay thế review

Approval là quyết định cho phép phát hành; review là đánh giá nội dung thay đổi. Một người nhấn Approve mà không có diff, test report, artifact digest, risk summary và rollback plan thì approval không có đủ thông tin.

### 4.2. Không tự phê duyệt thay đổi của chính mình

Với môi trường production có SoD, policy có thể yêu cầu:

- Người tạo pull request không phải người phê duyệt cuối.
- Người thay đổi policy/permission không tự phê duyệt quyền vừa cấp.
- Người phát hành không thể sửa audit record của chính lần phát hành đó.
- Thay đổi emergency vẫn phải được ghi nhận và review sau sự kiện.

Một hệ thống có thể cho phép ngoại lệ break-glass trong sự cố, nhưng ngoại lệ phải có lý do, thời hạn, phạm vi và hậu kiểm.

## 5. Giới hạn quyền tự động theo nguyên tắc least privilege

Pipeline runner và GitOps controller là workload identity có quyền thực thi. Chúng cần quyền đủ để hoàn thành một mục tiêu cụ thể, không cần quyền quản trị toàn bộ cloud/cluster.

Các chiều cần giới hạn:

- **Resource scope:** cluster, namespace, repository, environment, service hoặc một nhóm tài nguyên cụ thể.
- **Verb/action:** get/list/watch/apply/patch/scale/rollback; chỉ cấp những thao tác thực sự cần.
- **Target:** workload label, resource name, image repository hoặc deployment environment.
- **Time:** credential ngắn hạn, quyền chỉ tồn tại trong job/deployment window.
- **Identity:** service account/workload identity riêng cho từng pipeline hoặc controller.
- **Approval state:** chỉ được thực thi khi release record có approval hợp lệ.
- **Input:** chỉ nhận digest/config/target đã được xác thực, không nhận shell command tùy ý từ PR.

Ví dụ, một deployer chỉ cần cập nhật Deployment và ConfigMap của service trong namespace orders. Nó không nên có quyền tạo ClusterRoleBinding, đọc mọi Secret trong cluster hoặc sửa policy của chính nó.

## 6. Tách quyền build và quyền deploy

Build pipeline và deploy pipeline có thể dùng hai identity khác nhau:

| Identity | Nhiệm vụ | Quyền nên có |
| --- | --- | --- |
| Build runner | Checkout source, build, test, scan và publish artifact | Đọc source, ghi registry/project artifact |
| Attestation signer | Ký provenance hoặc phát hành attestation | Ký đúng loại statement theo policy |
| Release orchestrator | Tạo release record, kiểm tra approval và gate | Đọc artifact metadata, approval, policy |
| Deploy controller | Áp dụng desired state tới workload | Quyền tối thiểu trên tài nguyên đích |
| Runtime service account | Cho ứng dụng truy cập dependency | Chỉ đọc secret và gọi API cần thiết |

Build runner từ branch không tin cậy không được giữ production deploy credential. Nếu một pull request chạy script tùy ý, script đó có thể đọc biến môi trường hoặc đánh cắp token mà job được cấp.

### 6.1. Không chuyển tiếp credential production qua artifact

Không nhúng token deploy vào image, build output, cache, log hoặc artifact. Artifact chỉ chứa ứng dụng và metadata không nhạy cảm. Deploy identity lấy credential ngắn hạn từ workload identity/OIDC hoặc secret manager tại thời điểm cần.

### 6.2. Xác minh artifact trước khi deploy

Trước khi cấp quyền deploy, kiểm tra:

- Digest đúng với release record đã duyệt.
- Artifact đến từ repository/branch/workflow được tin cậy.
- Build provenance và test/scan result đạt policy.
- Chữ ký/attestation hợp lệ nếu yêu cầu.
- Artifact không bị thay thế sau khi approval.
- Image registry và source repository nằm trong allowlist.

Không chỉ kiểm tra tag hoặc tên file.

## 7. Approval gate trong CI/CD

Một pipeline có thể chia thành các giai đoạn:

~~~text
Commit / Pull Request
        |
        v
Build + Unit/Integration Tests
        |
        v
Security / Policy / Artifact Attestation
        |
        v
Deploy to Development / Staging
        |
        v
Smoke + Contract + Business Checks
        |
        v
Create immutable Release Record
        |
        v
Manual Production Approval
        |
        v
Scoped Deploy Job / GitOps Promotion
        |
        v
Automated Health + Business Gates
        |
        +---- pass ----> Next wave / Complete
        |
        +---- pause ---> Hold for investigation
        |
        +---- abort ---> Stop promotion / approved recovery action
~~~

Manual approval nằm giữa bằng chứng đã thu thập và hành động production. Pipeline phải hiển thị những thông tin cần để quyết định:

Release gate là tập điều kiện bắt buộc trước khi chuyển sang bước tiếp theo; approval của con người là một điều kiện trong gate đó, không thay thế các kiểm tra tự động về artifact, security, compatibility, health và business outcome.

- Release/version/digest.
- Diff giữa trạng thái hiện tại và trạng thái đề xuất.
- Test, scan, policy và compatibility results.
- Môi trường, region, namespace và resource scope.
- Rollout strategy, traffic weight và capacity.
- Business impact và known risks.
- Rollback target và data compatibility.
- Approval expiry và ai đã phê duyệt.

### 7.1. Approval có thời hạn

Approval có thể hết hạn sau một khoảng thời gian. Nếu chờ quá lâu:

- Artifact có thể bị thu hồi hoặc thay đổi trạng thái security.
- Config/secret reference có thể đã rotate.
- Schema hoặc trạng thái production có thể đã thay đổi.
- Capacity và incident context có thể khác lúc phê duyệt.

Khi approval hết hạn, pipeline cần đánh giá lại gate và yêu cầu phê duyệt mới khi cần. Không dùng approval cũ vô thời hạn.

### 7.2. Approval một lần, thực thi một phạm vi

Approval cho 5% Canary ở region A không tự động cho phép:

- Tăng lên 100%.
- Mở region B.
- Chạy migration phá hủy.
- Thay đổi IAM/RBAC.
- Deploy service khác.
- Chạy lệnh shell tùy ý.

Promotion sang wave tiếp theo cần gate và quyền tương ứng. Có thể phê duyệt trước một kế hoạch nhiều wave, nhưng mỗi wave vẫn phải đạt automated gate và nằm trong giới hạn được duyệt.

## 8. GitOps: con người phê duyệt desired state, controller thực hiện

Trong GitOps, Git là nơi lưu desired state; controller quan sát repository và reconcile cluster về trạng thái đã khai báo.

Một quy trình:

1. CI build artifact và publish digest.
2. Pipeline tạo pull request cập nhật manifest/Helm values/Kustomize image digest.
3. Reviewer xem diff và bằng chứng.
4. Release approver duyệt pull request hoặc promotion request theo policy.
5. Merge vào protected branch.
6. GitOps controller phát hiện revision mới và reconcile.
7. Health/business gate đánh giá kết quả.
8. Nếu fail, pipeline tạo đề xuất revert hoặc controller giữ trạng thái paused theo thiết kế.

Điểm quan trọng: merge vào Git là một thay đổi có thể kích hoạt deploy. Quyền merge protected branch vì vậy phải được kiểm soát tương đương quyền phát hành.

### 8.1. Không để controller tự cấp thêm quyền

GitOps controller thường cần quyền đọc repository và ghi tài nguyên cluster. Nó không nên có quyền tự sửa ClusterRole/RBAC để mở rộng phạm vi, trừ khi quản lý nền tảng đã thiết kế riêng và có approval policy.

Tách repository hoặc folder theo trust boundary:

- Application workload manifests.
- Platform/cluster administration.
- Security policies/RBAC.
- Secret references/ExternalSecret definitions.

Không để một pull request ứng dụng bình thường có thể thay đổi quyền cluster-wide.

### 8.2. Reconcile và manual approval

Manual approval có thể diễn ra trước khi merge desired state production. Sau khi merge, controller tự reconcile theo trạng thái đã được duyệt. Nếu cần pause trước khi controller apply, có thể dùng environment gate, promotion branch hoặc cơ chế approval trong deployment controller.

Tránh thay đổi trực tiếp cluster để “vượt qua” GitOps. Drift do sửa tay có thể bị controller ghi đè, và trạng thái thực tế không còn khớp lịch sử phê duyệt.

## 9. Quyền tự động có giới hạn trong Kubernetes

Ví dụ Role giới hạn deployer vào một namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-deployer
  namespace: orders
rules:
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "patch"]
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch", "patch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
~~~

RoleBinding gắn Role với một service account:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-deployer-binding
  namespace: orders
subjects:
  - kind: ServiceAccount
    name: orders-deployer
    namespace: orders
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-deployer
~~~

Đây là ví dụ tối giản. Controller thực tế có thể cần đọc ReplicaSets, Events, Services hoặc patch resource khác; hãy cấp đúng quyền cần thiết sau khi quan sát workflow. Không cấp wildcard * chỉ để làm pipeline chạy được. Nếu pipeline cần scale, rollout undo hoặc sửa Ingress/HTTPRoute, cấp quyền riêng cho đúng resource và namespace.

### 9.1. Không cấp quyền đọc mọi Secret

Một deployer thường chỉ cần tham chiếu Secret name trong Pod template; nó không cần đọc secret value. Tránh cấp get/list/watch secrets cho pipeline nếu không cần. Workload runtime service account mới là identity đọc credential cần thiết từ secret manager.

### 9.2. RBAC không thay thế policy admission

RBAC kiểm soát ai được gọi API verb trên resource. Admission policy có thể kiểm tra nội dung resource:

- Image phải dùng digest hoặc registry allowlist.
- Không cho privileged container ngoài policy.
- Không cho hostPath/hostNetwork tùy tiện.
- Không cho workload tự gắn service account có quyền cao.
- Không cho sửa namespace/cluster scope vượt quyền.
- Yêu cầu labels/annotations chứa release identity.

Kết hợp RBAC, admission policy và supply-chain verification tạo nhiều lớp kiểm soát.

## 10. Dùng OIDC và credential ngắn hạn

CI runner có thể dùng OIDC federation để đổi identity token ngắn hạn lấy credential cloud thay vì lưu access key dài hạn trong repository secret.

Quy trình tổng quát:

1. Runner nhận OIDC token từ nền tảng CI.
2. Cloud IAM kiểm tra issuer, audience, subject và claims.
3. Policy chỉ tin workflow/repository/branch/environment đã cho phép.
4. IAM cấp credential tạm thời với role giới hạn.
5. Job dùng credential trong thời hạn cần thiết.
6. Credential hết hạn; job không giữ quyền vô thời hạn.

Claims cần giới hạn chặt:

- Repository/project cụ thể.
- Protected branch hoặc protected environment.
- Workflow/job cụ thể nếu nền tảng hỗ trợ.
- Audience đúng với cloud provider.
- Environment/tenant/account cụ thể.

Không chỉ tin repository nếu mọi branch và pull request đều có thể nhận cùng role production. Một workflow từ fork hoặc branch không tin cậy không được đổi token thành production credential.

### 10.1. Phân biệt identity của runner và identity của ứng dụng

Runner cần quyền deploy trong thời gian job; ứng dụng cần quyền runtime truy cập database/broker/storage. Hai identity này không nên dùng chung.

Nếu application Pod có quyền deploy cluster, một lỗ hổng runtime có thể leo thang thành quyền kiểm soát cluster. Nếu CI runner dùng credential database của ứng dụng, việc lộ runner có thể dẫn tới truy cập dữ liệu không cần thiết.

## 11. Giới hạn thao tác tự động bằng allowlist

Thay vì cho pipeline chạy shell command bất kỳ, hãy mô tả các action được phép:

| Action | Input được phép | Ràng buộc |
| --- | --- | --- |
| Deploy image | Digest đã được ký/duyệt | Chỉ service và namespace cụ thể |
| Change config | Config revision đã validate | Không nhận secret value từ PR |
| Set Canary weight | Giá trị trong range được duyệt | Không vượt maximum weight |
| Promote wave | Target region/ring trong release plan | Gate trước phải pass |
| Pause rollout | Release ID cụ thể | Không pause service khác |
| Route back | Stable target đã kiểm tra | Kiểm tra data/schema compatibility |
| Rollback artifact | Digest target trong release record | Không thay đổi secret lifecycle |
| Scale workload | Min/max replicas trong policy | Không vượt capacity/quota |

Input nên được kiểm tra schema, type, enum và range. Không nối input người dùng vào shell command hoặc template chưa escape. Một release approver phê duyệt action cụ thể; không cấp một token có quyền chạy mọi lệnh trên cluster.

### 11.1. Ví dụ policy giới hạn Canary

~~~yaml
automationPolicy:
  service: orders-api
  namespace: orders
  allowedActions:
    - deploy_digest
    - set_canary_weight
    - pause_release
    - route_to_stable
  canary:
    allowedWeights: [5, 10, 25]
    maximumWeight: 25
  replicas:
    minimum: 3
    maximum: 12
  targets:
    - prod-ap-southeast
  requires:
    approvalForProduction: true
    artifactDigestVerified: true
    compatibilityGatePassed: true
    businessGatePassedBeforePromotion: true
~~~

Đây là policy minh họa. Hệ thống thực tế cần enforce ở controller/admission/pipeline, không chỉ lưu YAML mà không có enforcement. Nếu muốn tăng Canary lên 50% hoặc thêm region khác, phải cập nhật policy qua quy trình phê duyệt riêng.

## 12. Manual approval cho từng deployment strategy

### 12.1. Recreate

Approval cần hiển thị:

- Downtime dự kiến và maintenance window.
- Số replica và capacity dự phòng.
- Startup/health gate.
- Database/schema compatibility.
- Phương án phục hồi nếu bản mới không Ready.

Sau approval, automation chỉ dừng và khởi chạy đúng workload đã duyệt. Không tự chạy migration phá hủy nếu migration đó chưa nằm trong release plan và chưa có quyền/phê duyệt tương ứng.

### 12.2. Rolling Update

Approval gắn với:

- Image digest và config revision.
- maxSurge/maxUnavailable.
- Số replica và capacity.
- Readiness/startup probe.
- PodDisruptionBudget và giới hạn cluster.
- Rollback target và mixed-version compatibility.

Controller có thể thay Pod từng bước và tự dừng khi rollout không tiến triển. Quyền patch Deployment không nên đồng nghĩa quyền sửa mọi resource trong namespace.

### 12.3. Blue-Green

Approval phải xác định:

- Blue/Green target và image digest.
- Green test/synthetic result.
- Traffic switch scope.
- State/database compatibility.
- Thời gian giữ Blue.
- Điều kiện route-back.

Automation được phép chuyển traffic theo route đã định. Nó không nên tự xóa Blue ngay sau cutover nếu rollback window chưa kết thúc hoặc data compatibility chưa được xác minh.

### 12.4. Canary

Approval cần xác định:

- Cohort/region/user segment.
- Initial và maximum traffic weight.
- Observation window và minimum sample.
- Business/technical guardrails.
- Pause/abort behavior.
- Promotion step và quyền tăng traffic.

Automation có thể tăng weight theo các mức đã duyệt khi gate đạt. Nếu metric thiếu hoặc bất thường, pause; nếu hard guardrail vi phạm, abort theo policy. Không tự nâng lên 100% chỉ vì một cửa sổ ngắn không có alert.

## 13. Approval gắn với điều kiện và thời điểm

Approval không nên tồn tại vô hạn. Nó có thể ràng buộc:

- Release digest.
- Config revision.
- Secret reference generation (không phải secret value).
- Environment/cluster/region.
- Rollout strategy và maximum exposure.
- Database schema compatibility.
- Thời điểm hết hạn.
- Người phê duyệt và lý do.

Nếu một trong các điều kiện thay đổi, pipeline phải yêu cầu đánh giá lại. Ví dụ approver đã duyệt digest A, nhưng runner chuẩn bị deploy digest B; approval cho A không được dùng cho B.

### 13.1. Chống time-of-check/time-of-use

TOCTOU xảy ra khi đối tượng được kiểm tra khác với đối tượng thực sự được dùng. Để giảm rủi ro:

1. Tạo release manifest bất biến.
2. Kiểm tra digest và policy.
3. Lưu approval gắn với manifest digest.
4. Ngay trước execution, kiểm tra lại digest, target và approval expiry.
5. Deploy đúng digest đã duyệt, không resolve lại mutable tag.
6. Ghi kết quả thực tế và controller revision.

Nếu target cluster hoặc config đã đổi kể từ lúc duyệt, revalidate trước khi thực thi.

## 14. Break-glass: xử lý khẩn cấp có kiểm soát

Break-glass là cơ chế truy cập khẩn cấp khi quy trình bình thường không đáp ứng thời gian xử lý incident. Nó không phải đường tắt thường ngày.

Một cơ chế break-glass nên có:

- Lý do incident và ticket/incident ID.
- Identity cá nhân hoặc nhóm có thể xác định.
- MFA/strong authentication.
- Quyền tối thiểu và phạm vi hẹp.
- Thời hạn ngắn, tự hết hạn.
- Ghi log mọi thao tác và giữ audit ngoài hệ thống bị tác động.
- Thông báo cho incident commander/security owner.
- Hậu kiểm độc lập sau khi sự cố kết thúc.
- Thu hồi quyền và credential ngay sau khi đóng incident.

Không dùng một shared admin password lưu trong CI variable làm break-glass. Không cho break-glass tự tắt audit, xóa log hoặc sửa policy để che hành động.

### 14.1. Emergency change không bỏ qua bằng chứng

Trong sự cố nghiêm trọng, có thể rút gọn approval path theo emergency policy, nhưng vẫn cần:

- Ghi người yêu cầu và người cho phép.
- Xác định action và target cụ thể.
- Lưu artifact/config revision.
- Ghi lý do không thể chờ quy trình chuẩn.
- Theo dõi kết quả và hậu kiểm.

## 15. Audit trail và khả năng truy vết

Mỗi lần approval/execution nên ghi:

- Release ID, source commit và artifact digest.
- Config revision và secret references/version metadata.
- Environment, cluster, namespace và resource.
- Người tạo, reviewer, approver và workload identity thực thi.
- Thời điểm yêu cầu, phê duyệt, bắt đầu và kết thúc.
- Nội dung diff và policy version.
- Automated test/scan/health/business gate result.
- Action đã chạy và kết quả.
- Pause/abort/rollback reason.
- Link tới incident, change request hoặc pull request.

Audit log nên append-only hoặc được bảo vệ khỏi identity triển khai. Runner không được có quyền xóa log của chính nó. Không ghi secret value, token, raw credential hoặc dữ liệu người dùng không cần thiết.

## 16. Kiểm soát drift giữa Git và cluster

Trong GitOps, desired state ở Git và actual state trong cluster có thể lệch nhau:

- Operator sửa trực tiếp Deployment.
- Controller bị tắt hoặc mất quyền.
- Một resource bị xóa ngoài quy trình.
- Emergency change chưa được ghi lại trong Git.
- Một pipeline khác deploy cùng workload.

Policy nên xác định:

- Có cho phép manual mutation không?
- Khi nào controller được reconcile lại?
- Emergency change phải được đưa ngược vào Git khi nào?
- Ai được approve thay đổi drift?
- Làm sao phát hiện resource không có owner/release ID?

Không để hai controller cùng quản lý một resource mà không có ownership rõ. Khi có drift, xác minh nguồn thay đổi trước khi tự động ghi đè, nhất là với resource stateful hoặc security-sensitive.

## 17. Bài thực hành: duyệt Canary nhưng chỉ cấp quyền deploy giới hạn

### Bối cảnh

Nhóm phát hành orders-api v3.2.0 tới production:

- Artifact đã build và scan; digest cố định.
- Pull request GitOps cập nhật image digest và config revision.
- Canary bắt đầu ở 5%, tối đa 25%.
- Release approver phải xác nhận business/technical gate.
- Deploy controller chỉ được phép thao tác trong namespace orders.
- Một workflow PR từ fork có thể chạy unit test nhưng không được đọc production secret hoặc deploy.

### Nhiệm vụ

1. Xác định ai review code, ai approve release và identity nào deploy.
2. Chỉ ra thông tin approver cần xem trước khi duyệt.
3. Thiết kế điều kiện để approval hết hạn khi digest thay đổi.
4. Giới hạn action của deploy controller và maximum Canary weight.
5. Giải thích tại sao runner từ fork không được nhận production credential.
6. Định nghĩa hành vi khi business metric thiếu dữ liệu hoặc hard guardrail fail.
7. Xây dựng audit record cho một lần promotion.

### Gợi ý lời giải

Developer tạo pull request; reviewer độc lập đánh giá code và test; release approver xác nhận release manifest production; GitOps controller thực thi sau khi manifest đã được merge vào protected branch. Build runner từ fork chỉ có quyền đọc source và chạy test, không có OIDC trust condition cho production role.

Approval gắn với release ID, image digest, config revision, namespace, strategy và maximum weight 25%. Trước deploy, controller xác minh digest và approval còn hiệu lực. Controller chỉ patch workload/route đã allowlist trong namespace orders; không có quyền đọc mọi Secret hoặc sửa ClusterRole. Nếu business metric thiếu dữ liệu, freeze promotion; nếu data integrity hard guardrail fail, abort và thực hiện recovery action đã kiểm thử. Mọi action ghi actor, identity, digest, target, gate result và timestamp.

## 18. Checklist phối hợp phê duyệt và tự động hóa

### Approval

- [ ] Approval gắn với release manifest/digest bất biến.
- [ ] Reviewer, approver và executor có trách nhiệm rõ.
- [ ] Protected branch/environment và SoD được cấu hình.
- [ ] Approver thấy diff, test, scan, compatibility, impact và rollback plan.
- [ ] Approval có scope, expiry và điều kiện invalidation.
- [ ] Thay đổi digest/target/config quan trọng yêu cầu revalidation.

### Automation permission

- [ ] Build runner tách khỏi deploy identity.
- [ ] CI dùng OIDC/workload identity và credential ngắn hạn khi hỗ trợ.
- [ ] Quyền giới hạn theo resource, action, target, time và environment.
- [ ] Không cấp wildcard/admin quyền chỉ để pipeline tiện hơn.
- [ ] Deployer không đọc Secret value nếu chỉ cần tham chiếu.
- [ ] Action/input có schema, allowlist và range.
- [ ] Automation không tự cấp thêm quyền cho chính nó.

### GitOps và rollout

- [ ] Git là nguồn desired state được bảo vệ.
- [ ] Controller có ownership rõ và quyền tối thiểu.
- [ ] Drift và emergency mutation có quy trình reconcile.
- [ ] Recreate/Rolling/Blue-Green/Canary có approval scope phù hợp.
- [ ] Canary maximum weight và promotion gate được enforce.
- [ ] Rollback target tương thích với schema/state hiện tại.

### Audit và recovery

- [ ] Ghi release ID, digest, config/secret references và actor.
- [ ] Audit log được bảo vệ khỏi deploy identity.
- [ ] Pause/abort/rollback có lý do và bằng chứng.
- [ ] Break-glass có MFA, expiry, scope và hậu kiểm.
- [ ] Secret value không xuất hiện trong log/release record.
- [ ] Đã diễn tập approval hết hạn, digest thay đổi, permission denied và rollback.

## Ghi nhớ

Phê duyệt thủ công xác nhận một quyết định phát hành cụ thể; tự động hóa thực hiện đúng hành động nằm trong phạm vi đã được duyệt. Approval cần gắn với artifact digest, config revision, môi trường, chiến lược rollout và thời hạn. Build, review, approval, deploy và verification nên có trách nhiệm và identity tách bạch.

GitOps controller và CI runner cần quyền tối thiểu theo resource, action, target và thời gian. Dùng artifact bất biến, workload identity/credential ngắn hạn, policy-as-code và allowlist; không cấp quyền cluster-admin hoặc shell tùy ý chỉ để giảm thao tác. Khi thay đổi vượt phạm vi approval, dữ liệu thiếu hoặc điều kiện không còn đúng, phải pause và đánh giá lại. Break-glass chỉ dùng cho incident, có audit và hậu kiểm. Mục tiêu là để con người kiểm soát quyết định rủi ro, còn máy thực hiện các bước lặp lại một cách giới hạn, có thể truy vết.

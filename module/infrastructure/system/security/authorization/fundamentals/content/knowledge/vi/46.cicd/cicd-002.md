# Deployment authorization — phân quyền triển khai trong CI/CD

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **deployment authorization** và phân biệt quyền **viết mã, chạy pipeline, phê duyệt, phát hành, rollback** với quyền **truy cập hệ thống khi ứng dụng đã chạy**.
- Mô hình hóa yêu cầu triển khai bằng **subject – action – resource – context**, kết hợp RBAC, ABAC, phạm vi môi trường, dịch vụ, tenant và phiên bản artifact.
- Thiết kế các lớp kiểm soát ở **source control, CI, CD, bộ cấp credential và đích triển khai** theo nguyên tắc *least privilege* và *deny by default*.
- Sử dụng approval, separation of duties, danh tính workload và credential ngắn hạn để tránh việc một người hoặc một job có thể tự ý triển khai production.
- Kiểm thử các đường bypass: workflow sửa từ pull request, sử dụng secret sai scope, artifact bị tráo, token cũ, release sai môi trường và job chạy lại sau khi quyền bị thu hồi.

## 1. Deployment authorization là gì?

**Deployment authorization** là quyết định **ai hoặc workload nào được thực hiện thao tác triển khai cụ thể, với phiên bản nào, lên môi trường/đích nào và dưới điều kiện nào**.

Ví dụ:

> Một developer được tạo pull request và chạy test, nhưng chỉ release pipeline đã được phê duyệt, dùng artifact có digest được xác minh, mới có thể triển khai service `payment-api` lên môi trường `production`.

Hệ thống có thể biểu diễn quyết định:

~~~text
authorize(
  subject,    // người yêu cầu hoặc workload được xác thực
  action,     // deploy, promote, rollback, approve, edit-policy...
  resource,   // service, environment, cluster, tenant, artifact
  context     // ref, digest, approval, thời gian, change ticket...
) -> ALLOW | DENY
~~~

**Authentication** xác thực danh tính của người hoặc pipeline. **Authorization** xác định danh tính ấy có quyền thực hiện *đúng hành động trên đúng đích* không. Việc job có token hợp lệ, chạy từ repository của công ty hoặc có quyền truy cập runner **không tự chứng minh** job được phép triển khai production.

### Phân biệt các loại quyền

| Quyền | Ý nghĩa | Không mặc nhiên kéo theo |
| --- | --- | --- |
| `source:push` | Đẩy thay đổi vào một nhánh được phép | Quyền deploy production |
| `pipeline:run` | Khởi chạy job CI | Quyền đọc secret production |
| `build:create` | Tạo artifact ứng dụng | Quyền lựa chọn artifact để phát hành |
| `release:approve` | Phê duyệt một đề nghị triển khai cụ thể | Quyền tự thực thi triển khai |
| `deploy:staging` | Triển khai staging đúng service/scope | Quyền deploy production |
| `deploy:production` | Kích hoạt phát hành ở môi trường production đã định | Quyền sửa chính sách, cấp role hoặc rollback mọi hệ thống |
| `deploy:rollback` | Khôi phục bản phát hành trong phạm vi được cấp | Quyền bỏ qua kiểm tra bảo mật cần thiết |
| `iam:grant` / `policy:update` | Thay quyền hoặc chính sách của hệ thống | Không nên gộp với quyền deploy thông thường |

Một người có thể là chủ sở hữu repository nhưng không có quyền phát hành. Một service account có thể ghi vào cluster staging nhưng không được ghi cluster production. **Tên role như `admin` hay `maintainer` không đủ để kết luận phạm vi thực tế.**

## 2. Bề mặt tấn công và chuỗi tin cậy

CI/CD có nhiều thành phần được điều khiển bởi những danh tính khác nhau:

~~~mermaid
flowchart TD
    U["Developer / release manager"] --> S["Source control + branch rules"]
    S --> C["CI: test, scan, build"]
    C --> A["Artifact registry + digest/provenance"]
    U --> P["Deployment request + approval"]
    A --> D["CD deploy controller"]
    P --> D
    D --> I["Federated identity / credential broker"]
    I --> E["Target API: cluster, cloud, environment"]
    E --> L["Audit + deployment state"]
    D --> L
~~~

Cần phân biệt ít nhất ba loại danh tính:

1. **Human identity:** developer, reviewer, release manager, operator; được xác thực qua IdP/SSO.
2. **Pipeline/workload identity:** danh tính job CI/CD, runner, workflow hoặc deployment controller; được xác minh bằng bằng chứng do nền tảng tin cậy phát hành.
3. **Target execution identity:** role/permission mà đích triển khai (cloud IAM, Kubernetes, hệ thống phát hành) trao cho workload để thực hiện thay đổi.

Một quyết định triển khai an toàn thường cần **cả quyền của người yêu cầu lẫn quyền của workload**, cộng với tính hợp lệ của artifact và phê duyệt. Chỉ kiểm tra một trong các danh tính này dễ tạo đường đi vượt quyền.

### Ví dụ ranh giới quan trọng

Alice có role `developer`, được tạo pull request và chạy test. Một nhánh thử nghiệm không được phép làm giả workflow thành “release job” để đổi lấy credential production. Phía cloud/cluster phải kiểm chứng **claim do issuer đáng tin cậy phát hành**, ràng buộc với repository, workflow/ref/environment theo thiết kế, thay vì tin các biến do script trong job tự đặt.

## 3. Mô hình RBAC kết hợp ABAC cho quyền deploy

RBAC thuận tiện để mô tả nhóm trách nhiệm. ABAC bổ sung điều kiện dựa trên môi trường, artifact, thay đổi hoặc trạng thái triển khai.

### 3.1. Ví dụ role và scope

| Role | Development | Staging | Production |
| --- | --- | --- | --- |
| **developer** | Build, test, deploy sandbox của mình | Có thể đề nghị phát hành | Không được tự deploy |
| **release-operator** | Theo nhiệm vụ | Deploy service được quản lý | Chỉ kích hoạt bản đã phê duyệt đúng scope |
| **release-approver** | Xem thông tin thay đổi | Phê duyệt theo nhiệm vụ | Phê duyệt request cụ thể; không mặc nhiên được deploy |
| **security-reviewer** | Review policy/test security | Đánh giá rule và artifact | Phê duyệt điều kiện bảo mật khi cần |
| **deployment-workload** | Credential theo job | Chỉ môi trường được cấp | Chỉ cluster/namespace/service được chỉ định và trong thời hạn |

Đây là ma trận minh họa, không phải quy tắc phải áp dụng giống nhau cho mọi tổ chức. Một pipeline staging có thể hoàn toàn tự động, còn production yêu cầu người phê duyệt và chính sách phát hành chặt hơn.

### 3.2. Các thuộc tính cần đưa vào quyết định

| Thành phần | Thuộc tính ví dụ | Nguồn tin cậy |
| --- | --- | --- |
| **Subject — human** | ID, role, nhóm, trạng thái tài khoản, MFA | IdP/authorization store của tổ chức |
| **Subject — workload** | Issuer, audience, repository, workflow, ref, environment, run ID | Token/chứng thực từ nền tảng CI/CD đã xác minh |
| **Action** | `deploy:create`, `deploy:execute`, `deploy:rollback`, `release:approve` | Action được cố định bởi endpoint phía server |
| **Resource** | Service, environment, cluster, namespace, tenant/project | Registry cấu hình triển khai và nguồn đích được phép |
| **Artifact** | Digest bất biến, provenance, trạng thái scan/test, nguồn build | Registry và kết quả kiểm chứng bằng cơ chế tin cậy |
| **Context** | Change request, approver, thời điểm, freeze window, risk tier, revision | Hệ thống approval/change management và thời gian phía server |

Chính sách minh họa cho việc deploy production:

~~~text
ALLOW deploy:execute WHEN
  requester.active
  AND requester may release target.service to target.environment
  AND workload.identity is verified
  AND workload is approved for target service/environment
  AND artifact.digest = approvedRequest.artifactDigest
  AND artifact.provenance is verified
  AND approval is valid for this exact request/digest/environment
  AND required separation-of-duties is satisfied
  AND deployment window/change policy is satisfied
  AND target IAM scope matches authorized destination

DEFAULT: DENY
~~~

Nếu đánh giá bị lỗi do mất kết nối với hệ thống role, policy hoặc approval, pipeline không được tự chuyển thành `ALLOW`. Với yêu cầu quan trọng, có thể tạm dừng và báo lỗi phù hợp thay vì cố gắng triển khai mà không đủ bằng chứng.

### 3.3. Phạm vi tenant và project

Trong hệ thống SaaS, người vận hành `tenant-admin` của `org-a` có thể được phép triển khai cấu hình hoặc extension thuộc tenant `org-a`, nhưng không được thực hiện thay đổi cho `org-b` hoặc toàn bộ cluster. Cần:

- Ràng buộc role theo tenant/project và xác minh tài nguyên đích thực tế.
- Phân biệt deploy logic cấu hình theo tenant với deploy phần mềm dùng chung toàn nền tảng.
- Kiểm tra namespace, account, cluster và region cụ thể; không để input từ client tự chọn ngoài scope.
- Không cho phép role quản trị tenant tự cấp credential cloud toàn cục.

## 4. Một pipeline có thể chạy nhưng không nhất thiết được deploy

Hãy tách **CI** (build/test) và **CD** (điều phối phát hành) theo ranh giới tin cậy.

~~~text
Source PR (chưa tin cậy)
  → lint / test / scan / build thử
  → KHÔNG có credential production

Merged commit thuộc ref được bảo vệ
  → build có kiểm chứng
  → artifact được ghi với digest bất biến
  → tạo deployment request chỉ rõ artifact + target
  → kiểm tra điều kiện và approval
  → cấp credential ngắn hạn cho CD workload đáng tin cậy
  → deploy bằng digest được phê duyệt
  → xác minh / ghi audit
~~~

Không nên chỉ dựa vào tên nhánh “main”, một tag dễ thay đổi hoặc cờ environment trong file script. Một người có quyền sửa workflow cũng có thể sửa cách xin credential; vì vậy phải có rào chắn bên ngoài workflow — ví dụ branch/repository protection, policy của credential broker và quyền IAM ở đích.

### 4.1. Pull request và mã nguồn chưa tin cậy

Code từ một PR chưa được duyệt hoặc từ fork thường phải được xử lý như **đầu vào không tin cậy**:

- Test/build có thể thực thi mã do người gửi PR kiểm soát.
- Job ấy không được đọc secret hoặc lấy credential dành cho production.
- Không dùng workflow quyền cao để chạy trực tiếp mã PR rồi cho phép mã ấy thao tác với secret.
- Không tin artifact do job chưa tin cậy tạo ra để deploy production nếu không có chuỗi build, xác thực và phê duyệt thích hợp.

Ngay cả khi nhà cung cấp CI có cơ chế hạn chế secret cho fork, pipeline vẫn cần cấu hình quyền rõ ràng. Không giả định mọi loại trigger, reusable workflow hoặc runner đều có cùng ranh giới bảo mật.

### 4.2. Bảo vệ nguồn và cấu hình pipeline

Các thay đổi có thể làm tăng quyền gồm sửa workflow, policy-as-code, deployment manifest, action dependency hoặc cấu hình IAM. Quy trình review cần:

1. Xác định ai được sửa branch/ref và file ảnh hưởng đến phát hành.
2. Yêu cầu review có thẩm quyền cho thay đổi workflow, policy và quyền cloud.
3. Ngăn merge tự động dựa trên kết quả test có thể bị chính tác giả thay thế.
4. Bảo vệ environment production bằng cơ chế bên ngoài job nếu có.
5. Xác minh các thành phần CI được gọi qua version hoặc digest đáng tin cậy theo chính sách chuỗi cung ứng.

**Approval trong UI chỉ là một lớp kiểm soát.** Nếu target IAM vẫn cho phép developer tạo credential production từ nhánh tùy ý, approval UI có thể bị bỏ qua.

## 5. Danh tính workload và credential ngắn hạn

### 5.1. Vì sao token tĩnh có quyền rộng nguy hiểm?

Một secret dạng “production deploy token” lưu trong repository có thể bị lộ qua:

- Workflow bị sửa hoặc script phụ thuộc độc hại.
- Job chạy mã từ PR không tin cậy.
- Log, artifact, cache hoặc biến môi trường bị xuất nhầm.
- Runner tự quản lý chưa cô lập tốt giữa các job.

Nếu token ấy có quyền deploy mọi service, mọi region, mọi tenant và không hết hạn nhanh, hậu quả sẽ lớn hơn nhu cầu thực tế của một job.

### 5.2. Liên kết danh tính bằng OIDC/workload federation

Một mô hình an toàn hơn:

1. Nền tảng CI/CD xác thực job và phát hành **bằng chứng danh tính ngắn hạn** (ví dụ OIDC token).
2. Credential broker hoặc cloud IAM kiểm tra issuer, audience, chữ ký, hạn, repository/workflow/ref/environment theo policy.
3. Nếu điều kiện đúng, broker cấp credential **ngắn hạn** chỉ cho đích và action được phép.
4. Job dùng credential để deploy; target API vẫn kiểm tra quyền.
5. Sau khi hết hạn/thu hồi, job không tiếp tục dùng credential cũ; không lưu lại credential vào log hoặc artifact.

~~~mermaid
sequenceDiagram
    participant H as Human / Release request
    participant C as CD workflow
    participant A as Authorization control
    participant I as Identity / Credential broker
    participant T as Deployment target
    H->>A: Yêu cầu deploy service + environment + digest
    A->>A: Kiểm tra RBAC/ABAC, approval, SoD
    A-->>C: Cho phép chạy release đã ràng buộc scope
    C->>I: Trình OIDC workload identity
    I->>I: Xác minh issuer/audience/ref/workflow/environment
    I-->>C: Credential ngắn hạn đúng scope
    C->>T: Deploy artifact theo digest
    T->>T: Kiểm tra IAM + target scope
    T-->>A: Deployment status và audit
~~~

**OIDC chứng minh danh tính workload**, không thay thế việc kiểm tra người yêu cầu, phê duyệt, artifact hay quyền ở đích. Phải thiết kế trust policy theo claim **thực sự được issuer ký và broker kiểm tra**, không tin biến môi trường dễ bị script thay đổi.

### 5.3. Phạm vi credential theo nhiệm vụ

Credential dành cho một release cụ thể nên bị giới hạn theo các chiều phù hợp:

~~~text
allowed:
  action: deploy rollout + read deployment status
  service: payment-api
  environment: production
  cluster: prod-cluster-1
  namespace: payments
  expiry: rất ngắn, đủ cho job

not allowed:
  iam:grant
  policy:update
  cluster-admin
  delete unrelated resources
  deploy unrelated tenant/service
~~~

Chi tiết IAM tùy đích cloud/Kubernetes, nhưng nguyên tắc là **quyền deploy một service không đồng nghĩa quyền quản trị toàn hạ tầng**. Khi cần thao tác đặc quyền hơn (ví dụ database migration nguy hiểm), tạo permission và approval riêng, không mặc định tăng quyền của mọi pipeline.

## 6. Phê duyệt và separation of duties (SoD)

Approval có ý nghĩa khi nó gắn với **đúng release**:

- **Ai** đề nghị: danh tính đã xác thực.
- **Cái gì** được triển khai: service và artifact digest bất biến.
- **Ở đâu**: environment, account/cluster, namespace, tenant/region.
- **Khi nào**: thời hạn approval, maintenance/freeze window, thời điểm chạy.
- **Ai duyệt**: người có quyền approval thích hợp, không vi phạm SoD.
- **Kết quả kiểm tra**: test, scan, provenance và các điều kiện chính sách bắt buộc.

### Ví dụ tự duyệt trái phép

Developer tạo PR làm thay đổi logic thanh toán, đồng thời có thể tự phê duyệt PR, tự sửa workflow, tự deploy production và tự sửa audit. Đây là chuỗi quyền quá rộng.

Một chính sách SoD thường yêu cầu người duyệt độc lập với người đề nghị hoặc tác giả thay đổi đối với release rủi ro cao. Tuy nhiên, chi tiết SoD là yêu cầu của tổ chức: có thể cần hai người duyệt, security review, change ticket hoặc phê duyệt khẩn cấp được kiểm soát.

### Phê duyệt phải chống tráo artifact

Nếu approval cho “tag `latest`”, một người có thể thay nội dung tag sau lúc duyệt. Nên ràng buộc approval với **digest bất biến**, target và policy revision; nếu artifact/target thay đổi, approval cũ không còn đủ.

~~~text
approval:
  requestId: release-481
  service: payment-api
  environment: production
  artifactDigest: sha256:<verified-digest>
  requestedBy: developer-42
  approvedBy: release-approver-7
  expiresAt: 2026-12-01T12:00:00Z

Không hợp lệ nếu:
  artifactDigest thay đổi
  môi trường đổi production -> tài khoản khác
  approver bị thu hồi quyền theo chính sách
  approval đã hết hạn hoặc bị hủy
~~~

Chuỗi `<verified-digest>` là placeholder mô tả dữ liệu, không phải hash hợp lệ có thể triển khai.

### Revalidate ngay trước side effect

Approval tại thời điểm T0 không có nghĩa luôn còn hợp lệ ở T1. Trước khi bắt đầu rollout, kiểm tra lại:

- Quyền của người yêu cầu và người duyệt theo chính sách yêu cầu.
- Trạng thái approval chưa bị hủy/hết hạn.
- Artifact digest không thay đổi và vẫn đạt điều kiện.
- Target environment/namespace còn đúng scope.
- Freeze window, chính sách sự cố hoặc trạng thái bảo vệ release hiện hành.

Nếu release đang chạy lâu, cơ chế thực thi phải có ràng buộc chống TOCTOU: quyết định tại lúc xếp hàng không được dùng vô thời hạn khi quyền hoặc target thay đổi.

## 7. Phối hợp nhiều lớp enforcement

| Lớp | Kiểm tra chính | Không thay thế được |
| --- | --- | --- |
| **Source control** | Quyền commit/merge, branch protection, review | Quyền target API |
| **CI** | Build/test/scan và giới hạn secret của job | Phê duyệt production |
| **CD control plane** | User/workload, approval, action, target, artifact, thời điểm | IAM ở cloud/cluster |
| **Credential broker / IAM** | Issuer, audience, workload claims, duration, resource scope | Kiểm tra artifact/approval nghiệp vụ nếu không được tích hợp |
| **Deployment target** | Role và quyền trên cluster/account/namespace | Quyền người đề nghị khi chỉ biết workload |
| **Admission / deploy policy** | Chỉ image digest hợp lệ, namespace/metadata, rule deployment | Quyền tạo release và SoD |
| **Audit/monitoring** | Bằng chứng thao tác, phát hiện bất thường | Kiểm tra trước khi thực thi |

**Không lớp nào nên là nguồn cấp quyền tùy tiện cho các lớp khác.** Ví dụ cloud IAM chỉ thấy service account và có thể không biết ai đã phê duyệt release; CD control plane phải kiểm tra approval, trong khi target IAM giữ scope chặt để hạn chế tác động nếu CD bị lỗi.

### Deploy và quyền runtime là hai miền khác nhau

Một pipeline được phép cập nhật image của `payment-api` không nên tự động được:

- Đọc secret của mọi namespace.
- Đổi service account của ứng dụng sang quyền cao hơn.
- Tạo cluster role binding mới.
- Sửa admission policy để bỏ kiểm tra.
- Truy cập dữ liệu của tenant khác.

Điều này cũng đòi hỏi kiểm tra quyền trong deployment manifest/IaC. Nếu một người có quyền deploy có thể thay manifest để mở rộng IAM/runtime privilege, thì **quyền deploy đã gián tiếp trở thành quyền cấp đặc quyền**. Phải hạn chế quyền target, review manifest và có policy kiểm soát thay đổi đặc quyền.

## 8. Ví dụ policy-as-code cho quyền triển khai

Ví dụ YAML dưới đây là **đặc tả khái niệm**, không phải cấu hình của một engine cụ thể:

~~~yaml
policyId: deployment-production-v1
defaultDecision: DENY
action: deploy:execute
resource:
  service: payment-api
  environment: production
conditions:
  - requester.active == true
  - requester.hasPermission("deploy:production", "payment-api")
  - workload.identityVerified == true
  - workload.isTrustedReleaseWorkflow == true
  - artifact.digest == approval.artifactDigest
  - artifact.provenanceVerified == true
  - approval.status == "approved"
  - approval.scopeMatchesRequest == true
  - approval.separationOfDutiesSatisfied == true
  - approval.notExpired == true
  - target.matchesApprovedScope == true
effect: PERMIT
~~~

Chính sách cần được kiểm tra bằng test tự động; thay đổi policy là một **thay đổi bảo mật**. Không để người có quyền deploy tự sửa policy theo hướng bỏ ràng buộc approval hoặc mở rộng credential.

## 9. Ví dụ TypeScript: kiểm tra quyền ngay ở deployment controller

Ví dụ sau mô tả service thực hiện triển khai. Các giao diện `identities`, `registries`, `approvals`, `policies` và `deployments` là giả định; phần kiểm chứng token và transaction phải dùng cơ chế được hỗ trợ của nền tảng thực tế.

~~~ts
type Actor = { id: string }; // Lấy từ IdP/session đã xác thực ở server
type WorkloadIdentity = {
  issuer: string;
  audience: string;
  repository: string;
  workflow: string;
  ref: string;
  environment: string;
  runId: string;
};

type DeploymentRequest = {
  requestId: string;
  serviceId: string;
  environment: "staging" | "production";
  targetCluster: string;
  targetNamespace: string;
  artifactDigest: string;
};

async function authorizeAndStartDeployment(
  actor: Actor,
  workloadToken: string,
  input: DeploymentRequest
) {
  // Identity được xác minh bằng chữ ký/issuer/audience/hạn dùng
  // và các claim ràng buộc với nguồn tin cậy của nền tảng CI/CD.
  const workload: WorkloadIdentity =
    await identities.verifyWorkloadToken(workloadToken);

  const [artifact, target, request, requester] = await Promise.all([
    registries.getVerifiedArtifact(input.artifactDigest),
    deployments.getTrustedTarget(input.serviceId, input.environment),
    approvals.getDeploymentRequest(input.requestId),
    identities.getCurrentActor(actor.id)
  ]);

  // Không tin cluster/namespace chỉ vì client/job đã truyền vào.
  if (target.cluster !== input.targetCluster ||
      target.namespace !== input.targetNamespace) {
    throw new ForbiddenError("TARGET_SCOPE_MISMATCH");
  }
  if (!artifact || !artifact.provenanceVerified) {
    throw new ForbiddenError("UNVERIFIED_ARTIFACT");
  }
  if (request.serviceId !== input.serviceId ||
      request.environment !== input.environment ||
      request.artifactDigest !== artifact.digest ||
      request.requestedBy !== actor.id) {
    throw new ForbiddenError("APPROVAL_SCOPE_MISMATCH");
  }

  // Policy kiểm tra role, approval, SoD, expiry, workflow/ref,
  // target, change window và các điều kiện hiện hành khác.
  const decision = await policies.evaluate({
    subject: requester,
    workload,
    action: "deploy:execute", // Cố định bởi endpoint server
    resource: { target, artifact },
    context: { request }
  });
  if (decision !== "PERMIT") throw new ForbiddenError();

  // Trong triển khai thật, cần transaction/CAS/khóa để chống
  // approval bị hủy, quyền bị thu hồi hoặc request bị replay
  // giữa lúc kiểm tra và lúc ghi trạng thái phát hành.
  const release = await deployments.startOnce({
    requestId: input.requestId,
    actorId: actor.id,
    workloadRunId: workload.runId,
    target,
    artifactDigest: artifact.digest
  });
  return { releaseId: release.id };
}
~~~

**Giới hạn của ví dụ:** `verifyWorkloadToken` phải áp dụng kiểm tra chữ ký, issuer, audience, expiry và claim đã ký, **không parse JWT rồi tin nội dung**. `getVerifiedArtifact` phải so sánh digest và bằng chứng provenance từ nguồn đáng tin cậy. `startOnce` được mô tả là chống replay, nhưng hệ thống thật phải thiết kế tính nguyên tử với approval, policy và trạng thái release theo độ nhất quán cần thiết; không được dựa vào kiểm tra trước đó nếu trạng thái có thể đổi giữa chừng.

### Điều gì nếu có nhiều người cùng deploy?

Cần quy định rõ:

- Hai yêu cầu deploy cùng service/environment có được thực hiện song song không?
- Nếu không, dùng concurrency control, lock hoặc compare-and-swap dựa trên release generation.
- Nếu artifact hay approval đổi khi job đang chạy, có phải dừng và yêu cầu phê duyệt lại không?
- Ai được quyền hủy release và ai được quyền khởi động lại sau khi thất bại?
- Rollback có phải được thực thi theo cùng chuẩn authorization và audit không?

Tránh tình trạng **release A** được duyệt cho digest A nhưng chạy job sau với digest B chỉ vì biến tag thay đổi.

## 10. CI/CD workflow minh họa: quyền tối thiểu và cổng môi trường

Ví dụ YAML sau minh họa **ý tưởng** một workflow GitHub Actions; không thể dùng nguyên bản nếu chưa cấu hình bảo vệ branch/environment, trust policy, action và lệnh triển khai của tổ chức:

~~~yaml
name: release-production
on:
  workflow_dispatch:
    inputs:
      artifact_digest:
        required: true
        type: string
permissions:
  contents: read

jobs:
  deploy:
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Verify approved release and artifact
        run: |
          # Pseudocode: read deployment request from protected store,
          # verify approved service/environment/digest and provenance.
          # Abort if anything is missing, changed or expired.
          echo "Run trusted release verification here"
      - name: Exchange OIDC for scoped credential
        run: |
          # Pseudocode: trusted credential broker checks OIDC claims
          # and grants only production service/namespace permissions.
          echo "Run credential exchange here"
      - name: Deploy approved digest
        run: |
          # Pseudocode: deploy immutable digest, not a mutable tag.
          echo "Run protected deployment controller here"
~~~

Các lệnh `echo` chỉ là **placeholder**, không triển khai hoặc xác minh bảo mật. Cấu hình `environment: production` chỉ có tác dụng như cổng phê duyệt khi tổ chức thật sự cấu hình environment protection đúng, còn ràng buộc OIDC và quyền đích phải được thực thi ở bên ngoài các script dễ sửa.

Đặc biệt:

- Không đặt secret production trong job build từ PR chưa tin cậy.
- Chỉ cấp `id-token: write` cho job thực sự cần federation; quyền đó chỉ cho phép xin token OIDC, **không** tự cấp quyền cloud.
- Credential broker phải giới hạn theo workflow/ref/environment đủ tin cậy và target IAM phù hợp.
- Nếu workflow/script có thể bị sửa bởi người thiếu quyền deploy, **chỉ dựa vào lệnh kiểm tra nằm trong script đó là không đủ**.
- Nếu cấu hình cho phép chạy thủ công từ ref bất kỳ, phải kiểm tra ref/commit theo chính sách release trước khi cấp credential và triển khai.

## 11. Rollback, break-glass và thay đổi quyền trong lúc chạy

### 11.1. Rollback vẫn là một hành động đặc quyền

Rollback có thể:

- Khôi phục binary cũ chứa lỗ hổng đã vá.
- Thay đổi cấu trúc DB không còn tương thích.
- Bỏ quy tắc admission hoặc policy mới.
- Triển khai sai tenant/cluster nếu dựa trên cấu hình cũ.

Vì vậy, `deploy:rollback` cần phạm vi và quy trình kiểm tra riêng. Rollback nên nhắm tới **digest đã được kiểm chứng**, không phải “bất cứ tag cũ nào”. Khi rollback có nguy cơ bảo mật cao, dùng hotfix được kiểm chứng hoặc tạm chặn chức năng rủi ro.

### 11.2. Emergency change / break-glass

Sự cố nghiêm trọng có thể cần người trực ca triển khai ngay. Quy trình break-glass nên:

1. Chỉ cấp cho nhóm đủ thẩm quyền và chỉ khi đáp ứng điều kiện sự cố cụ thể.
2. Dùng quyền hẹp, thời hạn ngắn, xác thực mạnh và phạm vi hành động rõ ràng.
3. Ghi lý do, sự cố liên quan, ai kích hoạt, artifact và target; có cảnh báo tức thời.
4. Không âm thầm bỏ kiểm tra tính hợp lệ artifact hoặc cấp credential không giới hạn.
5. Yêu cầu hậu kiểm, thu hồi quyền khẩn cấp và rà soát log sau khi xử lý.

Break-glass **không phải** một role `super-admin` vĩnh viễn để mọi pipeline dùng khi bước approval gặp lỗi.

### 11.3. Thu hồi quyền và job đang chờ

Giả sử một operator được quyền phát hành lúc 09:00 nhưng bị thu hồi quyền lúc 09:03; job vẫn đang chờ runner và đến 09:10 mới bắt đầu.

Kiểm thử phải trả lời: **tại thời điểm thực thi**, job có còn được phép không? Nếu policy yêu cầu quyền người đề nghị vẫn còn hiệu lực, CD controller phải đánh giá lại. Nếu dùng delegation được cấp riêng cho một release đã phê duyệt, phải xác định rõ phạm vi, thời hạn và quy tắc thu hồi của delegation.

Không dùng một quyết định `ALLOW` từ lúc tạo queue như giấy phép vô thời hạn; không lưu credential production tồn tại lâu trong queue hoặc artifact.

## 12. Audit và khả năng truy vết một lần deploy

Tối thiểu, sự kiện phát hành cần có:

| Trường | Mục đích |
| --- | --- |
| `requestId`, `releaseId`, `runId` | Nối request, approval, job và deployment |
| Human actor và workload identity | Phân biệt ai đề nghị/duyệt với job nào thực thi |
| Action | `deploy:execute`, `deploy:rollback`, `release:approve`, `release:cancel` |
| Service, môi trường, target | Biết chính xác đích bị thay đổi |
| Artifact digest/provenance result | Biết phiên bản bất biến được dùng |
| Policy revision và decision | Giải thích tại sao được phép hoặc bị chặn |
| Approval/change reference | Kiểm chứng SoD, thời hạn và phạm vi |
| Thời điểm trước/sau và kết quả | Điều tra rollout, rollback, lỗi một phần |
| Correlation/trace ID | Kết nối audit giữa CI, CD, broker và đích |

Log không nên ghi bearer token, OIDC token, secret, private key hoặc toàn bộ dữ liệu nhạy cảm của người dùng. Bảo vệ audit trước việc sửa/xóa tùy tiện, giới hạn quyền truy cập và lưu giữ theo yêu cầu tổ chức.

Một response “deploy thành công” chỉ phản ánh **trạng thái kỹ thuật**; cần đối chiếu với việc policy đã thực sự cho phép và target đã áp dụng đúng digest.

## 13. Kiểm thử deployment authorization

### 13.1. Ma trận các trường hợp bắt buộc

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Developer chạy build/test ở PR | Được phép trong phạm vi CI, **không nhận** credential production |
| T02 | Developer không có quyền gọi production deployment controller | `DENY`; không có release hoặc thay đổi cluster |
| T03 | Release operator được cấp quyền deploy staging | `ALLOW` với target staging đã xác minh |
| T04 | Credential staging được dùng với production | `DENY` tại broker/target |
| T05 | Release operator có approval hợp lệ, digest đúng và ref tin cậy | `ALLOW` khi mọi điều kiện khác thỏa |
| T06 | Approval của artifact A bị dùng cho artifact B | `DENY`; không phát hành |
| T07 | Approval hết hạn hoặc bị hủy | `DENY` |
| T08 | Người tự đề nghị đồng thời tự duyệt khi SoD cấm | `DENY` |
| T09 | Workload OIDC hợp lệ nhưng từ repo/workflow/ref không được phép | Broker không cấp credential production |
| T10 | Token bị sửa chữ ký, sai audience hoặc hết hạn | Không chấp nhận danh tính workload |
| T11 | User có quyền deploy service A nhưng yêu cầu service B | `DENY` theo resource scope |
| T12 | User là tenant-admin `org-a` nhưng triển khai tenant `org-b` | `DENY`; không thay đổi tenant B |
| T13 | Registry/policy/approval store không khả dụng | Không fail open; không có side effect |
| T14 | Quyền người yêu cầu bị thu hồi khi job chờ | Thực thi theo quy tắc revocation hiện hành; không tái dùng grant cũ trái policy |
| T15 | Thử thay manifest để cấp `cluster-admin` cho workload | Bị chặn bởi review, policy hoặc target IAM/admission phù hợp |
| T16 | Chạy lại release ID hoặc gửi đồng thời hai request | Không tạo nhiều rollout ngoài ý muốn; tôn trọng idempotency/concurrency |
| T17 | Rollback về bản không còn đáp ứng tiêu chí an toàn | Bị chặn hoặc yêu cầu phương án khắc phục được duyệt |
| T18 | Kích hoạt break-glass đúng quy trình | Có giới hạn, cảnh báo và audit; không tự mở quyền vĩnh viễn |

### 13.2. Ví dụ Vitest kiểm tra controller

Ví dụ TypeScript sau dùng helper giả định `createDeployFixture` và cú pháp `Vitest`. Dự án thật cần hiện thực mock/fixture cho IdP, workload issuer, registry, approval, policy và target API.

~~~ts
import { describe, expect, it } from "vitest";

describe("deployment authorization regression", () => {
  it("rejects a developer who lacks production deploy permission", async () => {
    const f = await createDeployFixture();
    const before = await f.deployments.list("production");

    const response = await f.api.as("developer").post(
      "/release/production/deploy",
      f.requests.approvedProductionRelease
    );

    expect(response.status).toBe(403);
    expect(await f.deployments.list("production")).toEqual(before);
    expect(await f.target.getActiveDigest("payment-api", "production"))
      .toBe(f.baselineProductionDigest);
  });

  it("rejects using approval for a different artifact digest", async () => {
    const f = await createDeployFixture();
    const req = {
      ...f.requests.approvedProductionRelease,
      artifactDigest: f.artifacts.otherDigest
    };

    const response = await f.api.as("release-operator").post(
      "/release/production/deploy", req
    );

    expect(response.status).toBe(403);
    expect(await f.target.getActiveDigest("payment-api", "production"))
      .toBe(f.baselineProductionDigest);
  });

  it("refuses production credential for a staging workload", async () => {
    const f = await createDeployFixture();
    const token = await f.workloadIssuer.issueTestToken({
      workflow: "staging-deploy",
      environment: "staging",
      ref: "refs/heads/main"
    });

    const result = await f.credentialBroker.tryExchange({
      token,
      target: "production/payment-api"
    });

    expect(result.kind).toBe("DENIED");
  });

  it("does not deploy if the approval store becomes unavailable", async () => {
    const f = await createDeployFixture();
    const before = await f.target.getActiveDigest(
      "payment-api", "production"
    );

    try {
      await f.faults.disconnectApprovalStore();
      const response = await f.api.as("release-operator").post(
        "/release/production/deploy",
        f.requests.approvedProductionRelease
      );

      expect([503, 403]).toContain(response.status); // Theo API contract.
      expect(await f.target.getActiveDigest("payment-api", "production"))
        .toBe(before);
    } finally {
      await f.faults.restoreAll();
    }
  });
});
~~~

**Giới hạn quan trọng của test:** `as("release-operator")` mô phỏng identity của người gọi, còn hệ thống thực cũng phải kiểm tra **workload identity**, approval và credential của job. Nếu API triển khai chạy bất đồng bộ, cần chờ tới mốc ổn định hoặc kiểm tra queue/outbox **và** target; response `202` không đồng nghĩa rollout đã được thực thi. Mã `403`/`503` là ví dụ, cần khớp hợp đồng API thật.

### 13.3. Không chỉ assert mã HTTP

Với request `DENY`, hãy xác minh:

- Không có release/job mới trái phép, không có secret/credential production được cấp.
- Digest active của target không đổi.
- IAM, namespace, workload identity và policy không bị mở rộng ngoài dự kiến.
- Không có audit giả tạo “đã triển khai thành công” trong khi thao tác bị chặn; có log từ chối theo mức cần thiết.
- Nếu request bị replay sau khi đã được xử lý, không tạo rollout trùng lặp hoặc dùng approval hết hạn.

Tương tự, với case `ALLOW` hợp lệ cần xác minh **đúng service, target, artifact digest và thời điểm** được phép. Không nên dùng test chỉ toàn `DENY` vì một hệ thống khóa hết mọi release vẫn sẽ vượt qua các test âm tính.

## 14. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| “Ai chạy được pipeline cũng deploy được” | Quyền CI bị coi là quyền CD | Tách `pipeline:run` và `deploy:execute` |
| Secret production tồn tại lâu, dùng chung mọi job | Lộ một secret ảnh hưởng nhiều hệ thống | Credential ngắn hạn, federated identity, scope hẹp |
| Chỉ bảo vệ nút deploy trong UI | API/runner có thể gọi target trực tiếp | Enforce tại CD controller, broker và target |
| Tin tên workflow hoặc env var do job tự khai | Job giả danh release có thể xin quyền | Xác minh token claim từ issuer đáng tin cậy |
| Approval gắn với tag `latest` | Tráo nội dung sau phê duyệt | Bind approval với digest bất biến |
| Developer tự review, tự approve, tự deploy production | Bỏ qua separation of duties | Phân vai và bảo vệ nhánh/môi trường theo rủi ro |
| Credential có `cluster-admin` vì triển khai tiện | Có thể sửa IAM và mọi namespace | Cấp đúng action/resource ở target |
| Cho phép artifact của PR chưa tin cậy lên production | Code chưa kiểm soát trở thành bản phát hành | Build/release trusted path, verify provenance |
| Không đánh giá lại trước khi chạy job chờ | Dùng approval/quyền đã bị thu hồi | Revalidate theo mốc thực thi và expiry |
| Rollback mặc định được bỏ mọi policy | Khôi phục bản có lỗ hổng | Kiểm chứng artifact, quyền rollback và tiêu chí bảo mật |
| Policy service lỗi thì “tiếp tục cho kịp deploy” | Sự cố hạ tầng thành bypass quyền | Fail closed, tạm dừng release |
| Chỉ kiểm tra log runner | Không biết target thực sự bị đổi ra sao | Audit xuyên CI/CD/broker/target theo correlation ID |

## 15. Bài tập tình huống

Một công ty vận hành SaaS với ba môi trường `development`, `staging` và `production`. Hệ thống có dịch vụ `billing-api` phục vụ nhiều tenant và một pipeline CI/CD chung.

Hiện trạng:

- Mọi developer đều có quyền chạy workflow thủ công.
- Một secret `PROD_DEPLOY_TOKEN` được lưu trong cấu hình repository, có quyền sửa nhiều namespace production.
- Job có thể chọn `environment` và `imageTag` bằng tham số đầu vào.
- Một release manager phê duyệt triển khai qua chat nhưng không ràng buộc với digest.
- Các workflow từ nhánh thử nghiệm có thể chạy cùng code path với release production.
- Khi hệ thống approval không phản hồi, script bỏ qua kiểm tra và tiếp tục triển khai.

Hãy thiết kế phương án sửa:

1. Phân biệt `build:create`, `release:approve`, `deploy:staging`, `deploy:production` và `deploy:rollback`; xây ma trận role người dùng và workload.
2. Đề xuất cách ràng buộc danh tính workload với repository, ref, workflow và environment bằng cơ chế xác minh đáng tin cậy.
3. Thay credential tĩnh bằng credential ngắn hạn có quyền cho **đúng namespace của `billing-api`**.
4. Thiết kế approval chứa digest, target, thời hạn, người đề nghị/người duyệt và quy tắc SoD.
5. Mô tả cách xử lý an toàn nếu policy store, approval store hoặc credential broker mất kết nối.
6. Viết ít nhất sáu test âm tính cho việc chạy từ branch không tin cậy, đổi digest, cross-environment, self-approval, hết hạn và truy cập tenant sai.
7. Với job phát hành đang chờ khi người đề nghị bị thu hồi quyền, hệ thống nên kiểm tra lại điều gì?
8. Đề xuất log/audit và cách xác minh sau phát hành rằng đúng digest đã được triển khai.

**Gợi ý đối chiếu:** chỉ ẩn nút deploy không giải quyết được đường truy cập trực tiếp. Cần tách CI khỏi CD, xác minh nguồn artifact và workload identity, gắn approval với immutable digest/target, cấp credential ngắn hạn có scope nhỏ, thực thi IAM tại đích, kiểm tra lại khi job bắt đầu và từ chối an toàn khi không xác minh được điều kiện. Kết quả test phải chứng minh không có thay đổi target hoặc credential trái phép.

## 16. Ghi nhớ

**Deployment authorization là kiểm soát việc thay đổi môi trường chạy, không chỉ là kiểm soát ai có thể bấm nút “Deploy”.** Một quyết định triển khai an toàn phải kết hợp danh tính người, danh tính workload, artifact bất biến, target đã xác minh, chính sách RBAC/ABAC, approval và ngữ cảnh thực thi.

Hãy tách quyền build khỏi quyền deploy, giữ credential ngắn hạn và giới hạn scope, ngăn pipeline chưa tin cậy xin quyền production, thực thi kiểm tra ở cả CD controller và target, áp dụng SoD và **fail closed**. Kiểm thử cả các đường `DENY` lẫn `ALLOW` hợp lệ và kiểm tra **hiệu ứng thật** tại môi trường đích, không chỉ trạng thái của job.

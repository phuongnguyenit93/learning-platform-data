# Không dùng admin token chung trong CI/CD

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao **dùng chung một admin token cho nhiều pipeline, người dùng, dịch vụ hoặc môi trường** trái với nguyên tắc đặc quyền tối thiểu và gây khó khăn cho kiểm toán.
- Phân biệt **danh tính con người khởi tạo thay đổi**, **danh tính workload thực thi job**, **quyền của credential** và **quyết định cấp quyền trên tài nguyên đích**.
- Thiết kế quyền theo **subject – action – resource – context**, có giới hạn repository, workflow, ref, môi trường, tenant, dịch vụ và thời hạn.
- Áp dụng danh tính workload được xác minh, credential ngắn hạn, cơ chế federation/OIDC khi phù hợp và phân tách quyền CI với quyền CD.
- Lập kế hoạch loại bỏ shared admin token, xử lý secret đã lộ, thu hồi credential, giám sát, audit và kiểm thử các đường leo thang đặc quyền.

## 1. Vấn đề: một token dùng để làm tất cả

Trong một hệ thống CI/CD, **token** là thông tin xác thực mà một chương trình dùng để chứng minh danh tính khi gọi API, cloud, registry hoặc Kubernetes. Token có thể mang hoặc dẫn tới các quyền được gán cho principal sở hữu nó.

Một thiết kế nguy hiểm là lưu một giá trị `ADMIN_TOKEN` trong kho secret rồi cho nhiều pipeline cùng sử dụng:

~~~text
ADMIN_TOKEN
  ├─ pipeline build của service A
  ├─ pipeline staging của service A
  ├─ pipeline production của service A
  ├─ pipeline của service B
  └─ script quản trị thủ công

Quyền thực tế của token:
  deploy mọi service
  quản lý secret mọi môi trường
  sửa IAM / role
  xóa tài nguyên
  quản trị nhiều tenant
~~~

Một job chỉ cần cập nhật image của service A ở staging nhưng đang sở hữu credential có quyền sửa IAM và triển khai production. Nếu job bị chiếm quyền, tác động có thể lan ra toàn bộ hệ thống.

**Shared admin token là một thiết kế rủi ro ngay cả khi giá trị token chưa từng bị lộ.** Nó phá vỡ ranh giới trách nhiệm và làm cho các hành động không liên quan chia sẻ cùng một đặc quyền rất lớn. Việc cất token trong secret manager thay vì file văn bản chỉ giảm một số đường lộ bí mật; **không làm thu hẹp quyền của token**.

### Xác thực khác phân quyền

Một token hợp lệ có thể trả lời: “request này đang đại diện cho principal `ci-admin`”. Nhưng vẫn cần trả lời:

~~~text
authorize(
  subject = workload release-job-184,
  action = deploy:update,
  resource = payment-api / production / namespace payments,
  context = approved digest, trusted workflow, release request
) -> ALLOW | DENY
~~~

Một token có role admin toàn cục khiến bước phân quyền trở nên quá rộng. Token hợp lệ cũng không chứng minh job có approval hoặc artifact được phép phát hành.

## 2. Rủi ro cụ thể của admin token dùng chung

| Rủi ro | Kịch bản | Hậu quả |
| --- | --- | --- |
| **Blast radius lớn** | Một pipeline staging bị xâm phạm nhưng dùng token admin production | Một sự cố staging trở thành sự cố production |
| **Không gắn được trách nhiệm** | Nhiều job cùng đăng nhập bằng principal `ci-admin` | Log chỉ thấy một danh tính, khó biết job hoặc người nào gây thay đổi |
| **Khó thu hồi riêng lẻ** | Token dùng chung bị nghi lộ trong một job | Thu hồi token có thể làm ngừng tất cả pipeline |
| **Privilege escalation** | Pipeline build có quyền `iam:grant` dù chỉ cần đọc dependency | Job có thể tạo quyền cao hơn nhiệm vụ |
| **Cross-service / cross-tenant** | Token có thể sửa mọi namespace và tenant | Pipeline A tác động đến tài nguyên B |
| **Secret sprawl** | Token được sao chép vào runner, script và biến môi trường | Khó xác định tất cả nơi lưu trữ và điểm truy cập |
| **Khó kiểm soát hết hạn** | Token sống nhiều tháng, không gắn release | Quyền còn hiệu lực sau khi người vận hành chuyển vai trò |
| **Bypass phê duyệt** | Ai chạy được script chứa token đều có quyền deploy | Approval UI có thể bị đi vòng bằng lời gọi API trực tiếp |
| **Thử nghiệm không an toàn** | PR chưa tin cậy chạy job có secret chung | Mã chưa review có cơ hội tiếp xúc credential đặc quyền |

Đây là những **khả năng rủi ro**, không phải khẳng định rằng tất cả pipeline có shared token đều đã bị xâm nhập. Mục tiêu kiến trúc là loại bỏ các quyền và đường phụ thuộc không cần thiết trước khi xảy ra sự cố.

### Ví dụ: thay đổi tưởng chỉ liên quan staging

Một công ty có hai sản phẩm `shop-api` và `billing-api`, mỗi sản phẩm có môi trường staging và production. Nhóm build sử dụng `ADMIN_TOKEN` để tải artifact và triển khai staging. Chính token đó cũng có thể đổi secret production của `billing-api`.

Một developer được phép sửa workflow build của `shop-api`. Nếu workflow có thể sử dụng `ADMIN_TOKEN`, quyền sửa một pipeline ít rủi ro đã gián tiếp thành **quyền quản trị hệ thống production**. Kiểm tra quyền của người dùng trên trang Deploy không giúp gì nếu cloud API chấp nhận token trực tiếp.

## 3. Ba danh tính cần tách biệt

Trong một lần phát hành, thường tồn tại ít nhất ba chủ thể:

1. **Human actor:** người đề nghị thay đổi hoặc phê duyệt; quyền dựa trên IdP, vai trò và quy tắc separation of duties.
2. **Workload identity:** job/workflow thực thi; được xác thực bằng chứng cứ của nền tảng CI/CD như issuer, audience, repository, workflow, ref, environment và run ID.
3. **Target identity:** credential thực sự được cloud/cluster/registry chấp nhận; có quyền kỹ thuật với API và tài nguyên đích.

~~~mermaid
flowchart TD
    H["Người tạo release"] --> R["Release request + artifact digest"]
    A["Người phê duyệt độc lập"] --> R
    R --> C["Deployment controller / policy check"]
    W["CI/CD workload identity"] --> C
    C --> B["Credential broker / IAM"]
    B --> T["Credential ngắn hạn, scope hẹp"]
    T --> D["Target cloud / cluster / namespace"]
    C --> L["Audit: actor + workflow + target + decision"]
    D --> L
~~~

Hai lớp phân quyền không được bỏ:

- **Ở control plane:** người tạo và job có được đề nghị/thực hiện release này không? Artifact, target, approval và policy có hợp lệ không?
- **Ở target:** credential của workload có đúng quyền `deploy:update` trên service/namespace được duyệt không? Có được sửa IAM, secret hoặc tenant khác không?

Nếu chỉ kiểm tra quyền người ở UI mà target vẫn chấp nhận shared admin token thì đường bypass vẫn tồn tại. Nếu chỉ giới hạn IAM của job nhưng không kiểm tra approval, một workflow đáng tin cậy vẫn có thể deploy ngoài quy trình.

## 4. Nguyên tắc thay thế: một workload, một phạm vi quyền

Không nhất thiết tạo một tài khoản tĩnh riêng cho mỗi lần chạy; có thể dùng **một workload identity có thể phân biệt theo job/run**, được xác minh rồi cấp credential ngắn hạn cho đúng scope. Điều cốt lõi là các tác vụ không phải chia sẻ **một bí mật admin toàn cục**.

| Thuộc tính | Thiết kế shared admin token | Thiết kế nên hướng đến |
| --- | --- | --- |
| Danh tính | Một principal chung, khó phân biệt job | Workload identity với workflow/run được xác minh |
| Thời hạn | Secret tồn tại lâu | Credential ngắn hạn, có hạn và thu hồi phù hợp |
| Quyền | `admin`, `*:*`, mọi môi trường | Chỉ action và tài nguyên cần thiết |
| Phạm vi | Nhiều repository/service/tenant | Repository, workflow, service, environment, tenant cụ thể |
| Phê duyệt | Token dùng được ngay cả khi approval chưa có | Credential chỉ cấp sau khi đủ điều kiện release |
| Audit | Mọi thao tác có actor `ci-admin` | Liên kết human actor, workload/run và target |
| Thu hồi | Thu hồi một token làm ảnh hưởng nhiều job | Thu hồi identity/policy/scope theo mục tiêu |
| Phục hồi sự cố | Thường phải giữ token cũ để pipeline chạy | Quy trình khẩn cấp riêng, giới hạn và có hậu kiểm |

**Giới hạn quan trọng:** credential ngắn hạn vẫn có thể bị lạm dụng **trong lúc còn hiệu lực** nếu quyền của nó quá rộng. Phải kết hợp thời hạn ngắn với scope chặt, kiểm chứng nguồn nhận và bảo vệ target.

## 5. Xây ma trận quyền theo action, resource và environment

Hãy thay role `ci-admin` chung bằng những nhiệm vụ cụ thể:

| Workload | Action cho phép | Resource scope | Bị cấm |
| --- | --- | --- | --- |
| `pull-request-test` | Đọc mã được phép, test, scan, build thử | Sandbox/build context không có production secret | Deploy, chỉnh IAM, đọc production secret |
| `artifact-publisher` | Push artifact đã build và xác minh | Registry/repository artifact đã chỉ định | Đẩy image sang repo khác, sửa registry IAM |
| `staging-deployer` | Cập nhật workload staging và xem rollout | Service A / staging namespace A | Production và service B |
| `production-deployer` | Deploy release đã duyệt | Service A / production namespace A | IAM admin, cluster admin, secret toàn hệ thống |
| `rollback-operator` | Rollback đúng release đã chỉ định | Service và môi trường được phê duyệt | Rollback tùy ý sang binary không hợp lệ |
| `policy-maintainer` | Đề nghị/cập nhật policy theo quy trình riêng | Policy scope được quản lý | Tự cấp role admin rồi tự phê duyệt |

Trong RBAC, tên role mô tả nhóm nhiệm vụ; trong ABAC, điều kiện như artifact digest, ref, environment, trạng thái approval, change window và giới hạn tenant thu hẹp quyền tại thời điểm sử dụng.

Ví dụ quyết định:

~~~text
PERMIT deploy:execute WHEN
  workload.issuer is trusted
  AND workload.repository = approvedRelease.repository
  AND workload.workflow is an allowed release workflow
  AND workload.environment = approvedRelease.environment
  AND workload.ref is trusted for that environment
  AND approvedRelease.artifactDigest = requestedArtifact.digest
  AND approvedRelease.status = approved
  AND required separationOfDuties holds
  AND target.service / namespace / tenant are within authorized scope
  AND target operation needs no forbidden privilege escalation

DEFAULT DENY
~~~

Role của một người trong tenant `org-a` không tự động có hiệu lực ở `org-b`. Tương tự, `deploy:staging` không ngầm tạo ra `deploy:production` và `registry:push` không ngầm tạo ra `iam:grant`.

## 6. Workload federation và credential ngắn hạn

### 6.1. Mô hình với OIDC

Một cách phổ biến để loại bỏ secret tĩnh là **workload identity federation**. Ví dụ nền tảng CI/CD phát hành token OIDC ngắn hạn, bên nhận (credential broker/cloud IAM) kiểm tra claim và chỉ trao quyền phù hợp khi policy cho phép.

~~~mermaid
sequenceDiagram
    participant P as Deployment job
    participant O as Trusted CI issuer
    participant B as Credential broker / IAM
    participant D as Deployment target
    P->>O: Yêu cầu workload identity
    O-->>P: Token ngắn hạn được ký
    P->>B: Trình token + yêu cầu scope
    B->>B: Verify issuer, signature, audience, expiry, claims
    B->>B: Enforce repository/workflow/ref/environment + release approval
    B-->>P: Scoped short-lived credential hoặc DENY
    P->>D: Deploy bằng credential được cấp
    D->>D: Enforce target permission và resource boundaries
    D-->>P: Kết quả + audit
~~~

Đầu mối tin cậy phải xác minh đầy đủ **issuer, chữ ký, audience, thời hạn và các claim do issuer phát hành**. Đọc nội dung JWT mà không kiểm chứng chữ ký **không phải** xác thực. Không tin biến môi trường `WORKFLOW_NAME`, `TARGET_ENV` hoặc `ACTOR_ROLE` do chính script gửi như bằng chứng phân quyền.

### 6.2. Token OIDC không đồng nghĩa quyền cloud

Token OIDC mô tả danh tính workload theo khả năng của issuer. Cloud/IAM chỉ cấp quyền khi **trust policy của bên nhận** chấp nhận danh tính đó và ánh xạ sang một role/credential có phạm vi rõ ràng.

Ví dụ hai job đều xin được token OIDC:

- `test-on-pr` chạy từ mã chưa review: **không** được trao credential production.
- `release-production` chạy trong workflow/ref/environment được bảo vệ, có release đã duyệt: **có thể** được cấp credential ngắn hạn cho đúng service.

Một claim `environment=production` chỉ đáng tin nếu môi trường đã được cấu hình cơ chế bảo vệ và job không thể tùy tiện tự chọn claim để tạo quyền. Trust policy phải thiết kế theo **bảo đảm thực tế của nền tảng**, không dựa vào tên gọi thân thiện của workflow.

### 6.3. Phân quyền tại target vẫn bắt buộc

Broker từ chối credential sai là một lớp, nhưng target IAM phải giới hạn action thực tế. Một credential `deployment-worker` chỉ cần cập nhật một workload không nên được:

- Cấp role cho principal khác.
- Đổi admission policy hoặc tạo cluster-wide role binding.
- Đọc secret của namespace không liên quan.
- Triển khai sang môi trường khác.
- Tạo hoặc sửa service account với quyền cao hơn phạm vi đã duyệt.

Ngay cả quyền sửa Deployment manifest cũng có thể có hậu quả gián tiếp: nếu được phép thay service account hoặc mount secret đặc quyền, pipeline có thể đạt quyền rộng hơn dự kiến. Cần phối hợp RBAC tại target với admission policy, kiểm tra manifest và ranh giới của runtime identity.

## 7. CI khác CD: không đặt credential deploy trong job build

Pipeline build/test thường thực thi mã đến từ repository và dependency. Đặc biệt, thay đổi từ pull request hoặc fork có thể chứa code chưa được review. Vì vậy:

1. **CI không tin cậy:** chạy lint, unit test, scan và build thử trong sandbox; không có secret/credential production.
2. **Build trusted:** tạo artifact từ ref được bảo vệ theo quy trình, ghi digest bất biến và bằng chứng provenance phù hợp.
3. **CD:** xác nhận release request, approval, workload identity, artifact digest và target.
4. **Credential broker:** phát credential **chỉ** cho workload CD được phép và target đã xác minh.
5. **Target API:** kiểm tra permission và các ràng buộc cần thiết trước khi thay đổi dữ liệu/cluster.

~~~text
PR/fork ─── CI sandbox ─── test ─── build thử
               |
               X không nhận production credential

Protected ref ─── trusted build ─── immutable digest
                                          |
Approved release ─── CD controller ─── scope validation
                                          |
                          short-lived target credential
                                          |
                                 deploy đúng target
~~~

Không sử dụng cùng một self-hosted runner chưa cách ly cho code chưa tin cậy và release quyền cao nếu ranh giới runner cho phép giữ lại credential hoặc dữ liệu giữa các job. Quản lý quyền của runner, cache, log và artifact là một phần của threat model.

### Workflow minh họa (GitHub Actions)

Đây là **ví dụ cấu trúc**, không phải workflow production có thể chạy ngay: các bước broker, kiểm chứng artifact và deploy cần được hiện thực bằng thành phần đáng tin cậy.

~~~yaml
name: production-release
on:
  workflow_dispatch:
    inputs:
      release_id:
        description: "ID của release đã được phê duyệt"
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
      - name: Verify immutable release request
        run: |
          # Pseudocode: trusted controller loads release_id,
          # validates artifact digest, target, approval and SoD.
          echo "Verify release through trusted controller"

      - name: Exchange workload identity for scoped access
        run: |
          # Pseudocode: broker validates signed workload claims.
          # Grant short-lived permission only to approved target.
          echo "Exchange OIDC using trusted broker"

      - name: Deploy approved artifact digest
        run: |
          # Pseudocode: target IAM/admission enforces boundaries.
          echo "Deploy immutable artifact with scoped credential"
~~~

Ở cấu hình thực tế, cần bật bảo vệ branch và environment production theo chính sách tổ chức. `id-token: write` chỉ cho job **yêu cầu token OIDC**, không tự cấp quyền cloud. Không cho rằng mọi lần kích hoạt `workflow_dispatch` đều an toàn: cần kiểm tra source ref, commit, workflow và release ID tại broker/controller, nhất là nếu người dùng có thể chọn ref.

## 8. Ví dụ TypeScript: broker không chấp nhận quyền do job tự khai

Mẫu sau minh họa **điểm cấp quyền phía server**. Các hàm `verifier`, `releases`, `policies` và `iam` là interface giả định. Đoạn mã không thay cho thư viện xác minh chữ ký/issuer phù hợp với nền tảng thực tế.

~~~ts
type VerifiedWorkload = {
  issuer: string;
  subject: string;
  audience: string;
  repository: string;
  workflow: string;
  ref: string;
  environment: string;
  runId: string;
};

type ExchangeRequest = {
  releaseId: string;
};

async function exchangeForDeploymentCredential(
  signedWorkloadToken: string,
  input: ExchangeRequest
) {
  // Verify signature, issuer, audience, expiry and replay policy.
  // Không dùng JWT decode hoặc claims do client tự nhập.
  const workload: VerifiedWorkload = await verifier.verifyWorkload(
    signedWorkloadToken,
    { expectedAudience: "deployment-broker" }
  );

  // Release request và target do hệ thống tin cậy lưu, không
  // lấy role/cluster/namespace tùy ý từ body request.
  const release = await releases.getCurrentApproved(input.releaseId);
  if (!release) throw new ForbiddenError("RELEASE_NOT_APPROVED");

  const target = await deploymentTargets.getTrustedTarget(
    release.serviceId, release.environment
  );
  const artifact = await artifacts.getVerifiedByDigest(
    release.artifactDigest
  );
  if (!target || !artifact) throw new ForbiddenError("INVALID_RELEASE");

  const decision = await policies.authorize({
    subject: workload,                 // Danh tính đã xác thực
    action: "credential:issue_deploy", // Cố định bởi endpoint
    resource: {
      serviceId: release.serviceId,
      environment: release.environment,
      target,
      artifactDigest: artifact.digest
    },
    context: {
      releaseId: release.id,
      requesterId: release.requestedBy,
      approvedBy: release.approvedBy,
      approvalVersion: release.approvalVersion,
      expiresAt: release.expiresAt
    }
  });

  // Bất kỳ lỗi đánh giá hoặc thiếu thuộc tính đều không cấp quyền.
  if (decision !== "PERMIT") throw new ForbiddenError("NOT_AUTHORIZED");

  // Cấp scope được dẫn xuất từ bản ghi trusted target.
  // IAM target phải tự enforce quyền tương ứng.
  return iam.issueShortLivedCredential({
    workloadRunId: workload.runId,
    purpose: "deploy",
    serviceId: release.serviceId,
    environment: release.environment,
    clusterId: target.clusterId,
    namespace: target.namespace,
    allowedActions: ["deployment:update", "deployment:read_status"],
    maxTtlSeconds: 600
  });
}
~~~

**Giả định cần hiện thực ở production:** `policies.authorize` phải kiểm tra claim repository/workflow/ref/environment và approval đúng digest, người đề nghị/người duyệt, SoD, thời hạn, risk policy. `iam.issueShortLivedCredential` cần ràng buộc thời hạn/thẩm quyền tại bên nhận, có thể cần transaction/CAS hoặc single-use release authorization để chống race và replay. Nếu approval bị hủy ngay khi phát credential, cần cơ chế thu hồi hoặc giới hạn rủi ro phù hợp; TTL ngắn không tự giải quyết tất cả TOCTOU.

Đặc biệt, hàm cấp credential **không nhận** `requestedRole="admin"`, `targetNamespace` hay danh sách `allowedActions` do client tự gửi. Nếu request body có các trường đó, broker phải từ chối hoặc bỏ qua và sử dụng scope đã được duyệt từ nguồn tin cậy.

## 9. Phân biệt quyền runtime với quyền deploy

Một token có thể được dùng cho ba thao tác rất khác nhau:

| Hoạt động | Chủ thể | Quyền tối thiểu minh họa |
| --- | --- | --- |
| Build image | CI builder | Đọc source/dependency và ghi artifact build |
| Deploy image | CD deployer | Update workload đúng namespace và xem trạng thái rollout |
| Chạy ứng dụng | Application runtime identity | Truy cập đúng DB/queue/secrets mà ứng dụng cần |

Nếu CD deployer có quyền tự chọn runtime service account có đặc quyền cao hoặc mount secret của mọi tenant, quyền deploy có thể trở thành **quyền gián tiếp đọc dữ liệu**. Vì vậy:

- Cố định hoặc kiểm soát service account được phép sử dụng trong manifest.
- Chặn manifest làm mở rộng privilege tùy ý bằng validation/admission.
- Tách IAM dành cho runtime, CI và CD.
- Không sử dụng token admin của cluster làm secret của ứng dụng.
- Kiểm tra quyền trên tài nguyên và tenant ở service runtime; triển khai thành công không bỏ qua authorization của ứng dụng.

**Nguyên tắc:** việc thay đổi cách chạy ứng dụng và việc truy cập dữ liệu khi ứng dụng chạy là hai miền quyền khác nhau, nhưng cần đánh giá các đường leo thang giữa chúng.

## 10. Khi chưa thể bỏ shared token ngay

Một hệ thống cũ có thể đang dựa vào token dùng chung. Việc thay thế cần có kế hoạch và tiêu chí dừng rõ ràng.

### Giai đoạn 1 — Kiểm kê và cô lập

- Xác định token nào đang dùng, principal của chúng, quyền IAM hiệu lực, service/environment/tenant có thể truy cập.
- Tìm những workflow, script, runner và secret store đang phụ thuộc token; kiểm tra phạm vi hiển thị trong job PR và build.
- Dùng secret scanning và log **không chứa giá trị bí mật** để nhận diện bản sao hoặc nơi lưu trữ không mong muốn.
- Đóng các đường truy cập production không cần thiết từ job chưa tin cậy; giảm phạm vi quyền token nếu hệ thống hỗ trợ.
- Ghi chủ sở hữu kỹ thuật và kế hoạch thay thế. Không sao chép token cũ thêm vào nơi mới để “đỡ gián đoạn”.

### Giai đoạn 2 — Tạo identity riêng và policy mục tiêu

Tách workload theo nhóm nhiệm vụ (build, publish, staging, production, rollback), mapping repository/workflow/ref/environment và quyền ở target.

Định nghĩa một số bất biến:

~~~text
I1. Job pull request không được nhận production credential.
I2. Staging identity không thể deploy production.
I3. Service A không thể đổi IAM hoặc workload của service B.
I4. Một release chỉ deploy đúng artifact digest và target đã phê duyệt.
I5. Không có release hợp lệ => không cấp credential.
I6. Mỗi hành động đặc quyền truy vết được người đề nghị,
    workload/run và target.
I7. Lỗi broker/policy/approval store không được làm fail open.
~~~

### Giai đoạn 3 — Chạy thử và chuyển đổi

1. Dùng federation hoặc identity riêng có secret ngắn hạn theo khả năng nền tảng.
2. Thử ở môi trường ít rủi ro với các ca `ALLOW` và `DENY` đã định.
3. Đo policy decision và audit của broker/target; so sánh quyền được cấp với nhu cầu thực tế.
4. Chuyển từng workflow sang identity mới, đảm bảo job không còn phụ thuộc admin token.
5. Giới hạn giai đoạn chạy song song; **không để credential cũ thành đường bypass vô thời hạn**.
6. Thu hồi/rotate token cũ, vô hiệu hóa các bản sao theo khả năng; xác minh job không còn dùng được.
7. Kiểm tra toàn bộ pipeline, môi trường, queue và runner sau cutover; cập nhật runbook.

Nếu token từng xuất hiện trong log hoặc nguồn công khai, coi đó là **sự cố lộ credential cần đánh giá**; chỉ xóa chuỗi khỏi file không vô hiệu hóa bản token đã bị sao chép. Cần thu hồi/rotate, kiểm tra hoạt động bất thường và điều tra theo quy trình ứng phó sự cố của tổ chức.

### Giai đoạn 4 — Giám sát và rà soát định kỳ

Kiểm tra role wildcard, credential có TTL dài, pipeline không dùng identity của mình, token sắp hết hạn và những workflow được thêm mới. Review lại trust policy khi đổi tên repository, reusable workflow, cấu trúc branch hoặc môi trường.

Việc **giảm số secret tĩnh** chỉ là một chỉ số; mục tiêu thực là giảm khả năng cấp quyền ngoài phạm vi và nâng cao trách nhiệm truy vết.

## 11. Thu hồi, fail-closed và tình huống khẩn cấp

### 11.1. Thu hồi credential và quyền của workload

Khi một repository/workflow bị xâm phạm, nên có khả năng:

- Ngừng cấp credential mới cho workload identity tương ứng.
- Thu hồi hoặc hạn chế credential đã phát hành nếu bên nhận hỗ trợ, hoặc chặn thao tác tại target theo cơ chế phù hợp.
- Vô hiệu quyền của workflow hoặc environment, không nhất thiết làm ngừng toàn bộ pipeline độc lập.
- Xác định các release/job/runner đã sử dụng identity bị ảnh hưởng từ audit.
- Kiểm tra credential cache và tác vụ chờ; không dùng lại quyết định `PERMIT` cũ trái với policy hiện hành.

Nếu hệ thống không thể thu hồi token đã phát hành ngay lập tức, phải hiểu **khoảng rủi ro đến khi hết hạn** và giới hạn scope. Không hứa rằng OIDC hoặc TTL ngắn tự đảm bảo thu hồi tức thời.

### 11.2. Lỗi dịch vụ phân quyền

Nếu broker, policy engine, approval store hoặc nguồn identity không khả dụng:

~~~text
Không xác thực được workload      -> DENY / lỗi dịch vụ
Không lấy được approval tin cậy    -> DENY / tạm dừng deploy
Không xác minh được artifact       -> DENY
Token sai audience/hết hạn         -> DENY
Không khớp target được duyệt       -> DENY
Policy trả INDETERMINATE           -> không cấp credential
~~~

Status HTTP có thể là `403`/`401`/`503` tùy hợp đồng, nhưng **không được phát credential đặc quyền hoặc gây side effect khi chưa có `PERMIT` hợp lệ**.

### 11.3. Break-glass không phải dùng lại admin token chung

Trong tình huống sự cố nghiêm trọng, có thể cần quy trình break-glass:

- Danh tính khẩn cấp độc lập, chỉ cho người trực được phép, xác thực mạnh.
- Quyền có scope, thời gian ngắn, lý do sự cố cụ thể.
- Cảnh báo tức thời, audit không dễ sửa và hậu kiểm.
- Thu hồi ngay sau khi xử lý; không dùng chung thông tin bí mật giữa toàn bộ đội vận hành.

Một token admin vĩnh viễn trong secret manager và được mọi workflow sử dụng **không phải** cơ chế break-glass an toàn.

## 12. Kiểm thử loại bỏ admin token chung

### 12.1. Ma trận kiểm thử

| ID | Trường hợp | Kỳ vọng |
| --- | --- | --- |
| T01 | Job PR/fork xin credential production | `DENY` tại broker, không có credential |
| T02 | Staging workflow xin deploy production | `DENY` |
| T03 | Job service A xin sửa namespace/service B | `DENY` |
| T04 | Workload token sai issuer/audience, chữ ký không hợp lệ hoặc hết hạn | Không xác thực, không cấp credential |
| T05 | Workflow/ref không được phê duyệt nhưng repo hợp lệ | `DENY` |
| T06 | Có OIDC token hợp lệ nhưng release không có approval | `DENY` |
| T07 | Approval cho digest A, job xin deploy digest B | `DENY` |
| T08 | Người tạo tự duyệt khi chính sách yêu cầu SoD | `DENY` |
| T09 | Workload yêu cầu role `cluster-admin` thay vì scoped deploy | Không cấp role đó, kể cả khi job tự khai |
| T10 | Token release đã hết hạn hoặc run ID không khớp | `DENY` hoặc từ chối theo policy |
| T11 | Broker/policy/approval store lỗi | Fail closed, không có credential hoặc rollout |
| T12 | Identity staging được thu hồi trong lúc job chờ | Không sử dụng grant cũ trái chính sách |
| T13 | Shared admin token cũ được dùng sau cutover | Bị từ chối, không thực thi thao tác |
| T14 | Release hợp lệ từ workflow được bảo vệ, digest và target đúng | `ALLOW` với scope tối thiểu |
| T15 | Manifest tìm cách nâng quyền runtime/đổi IAM | Admission/target policy chặn |
| T16 | Nhiều job chạy đồng thời cùng release ID | Không nhân đôi rollout hoặc cấp credential ngoài giới hạn |
| T17 | Token hoặc credential vô tình xuất hiện trong log | Kiểm tra redaction và xử lý sự cố phù hợp |
| T18 | Workload hợp lệ xin credential sai tenant | `DENY` theo tenant/resource scope |

Với mọi ca bị từ chối, cần kiểm tra **không có side effect**: không cấp credential, không phát hành job, không thay IAM, không thay Deployment, không lộ secret và không ghi nhầm audit “thành công”.

### 12.2. Ví dụ Vitest kiểm thử credential broker

Mẫu dưới đây dùng các helper **giả định** `createFixture`, `broker`, `issuer`, `target` và `audit`. Không thể chạy trực tiếp nếu chưa xây fixture phù hợp.

~~~ts
import { describe, it, expect } from "vitest";

describe("no shared admin token in deployment CI/CD", () => {
  it("refuses credentials for an untrusted pull-request job", async () => {
    const f = await createFixture();
    const issuedBefore = await f.broker.listIssuedCredentials();
    const prToken = await f.issuer.issueTestIdentity({
      repository: "org/shop-api",
      workflow: "pull-request-test",
      ref: "refs/pull/123/merge",
      environment: "test"
    });

    const response = await f.broker.tryExchange(prToken, {
      releaseId: "release-prod-001"
    });

    expect(response.kind).toBe("DENIED");
    expect(await f.broker.listIssuedCredentials()).toEqual(issuedBefore);
  });

  it("does not allow staging identity to deploy production", async () => {
    const f = await createFixture();
    const stagingToken = await f.issuer.issueTestIdentity({
      repository: "org/shop-api",
      workflow: "staging-deploy",
      ref: "refs/heads/main",
      environment: "staging"
    });

    const response = await f.broker.tryExchange(stagingToken, {
      releaseId: "release-prod-001"
    });
    expect(response.kind).toBe("DENIED");
  });

  it("never accepts an admin scope supplied by the requesting job", async () => {
    const f = await createFixture();
    const token = await f.issuer.issueTrustedProductionIdentity();

    const response = await f.broker.tryExchange(token, {
      releaseId: "release-prod-001",
      requestedRole: "cluster-admin" // Input trái contract có chủ đích.
    } as unknown as { releaseId: string });

    if (response.kind === "ISSUED") {
      expect(response.credential.scope).not.toContain("cluster-admin");
      expect(response.credential.scope).toEqual(
        f.expectedMinimalDeployScope
      );
    } else {
      expect(response.kind).toBe("DENIED");
    }
  });

  it("rejects use of the retired shared admin token", async () => {
    const f = await createFixture();
    const before = await f.target.getDeployment("shop-api", "production");

    const result = await f.target.tryDeployWithRetiredToken({
      tokenAlias: "retired-admin-token-fixture",
      artifactDigest: f.artifacts.approvedDigest
    });

    expect(result.kind).toBe("DENIED");
    expect(await f.target.getDeployment("shop-api", "production"))
      .toEqual(before);
  });
});
~~~

Trong test thứ ba, ép kiểu chỉ có mục đích **mô phỏng input ngoài hợp đồng ở runtime**; server phải validate body trước khi xử lý và không sử dụng scope do job tự khai. Trong hệ thống thật, đo kết quả tại **broker và target**, không chỉ so sánh response của controller. Test thứ tư cần chạy với credential thử nghiệm được thu hồi trong môi trường được phép, không đặt token production thật vào fixture hoặc log.

### 12.3. Kiểm thử bất biến và hồi quy

Một bộ kiểm thử tốt cần duy trì các **security invariants**:

~~~text
NoUntrustedPRProductionCredential
NoCrossEnvironmentCredential
NoCrossTenantOrServiceAccess
NoMutableArtifactApprovalReuse
NoRoleEscalationFromDeploy
NoCredentialOnEvaluationError
NoUseOfRetiredSharedToken
EveryPrivilegedActionIsAttributable
~~~

Kiểm tra cả quyền danh nghĩa trong IAM lẫn **quyền hiệu lực**, gồm role inheritance, nhóm quyền, wildcard, khả năng đổi runtime service account, secret và tài nguyên được quản lý thông qua IaC. Bật lại `ADMIN_TOKEN` cũ trong một script phụ để “sửa pipeline cho nhanh” phải bị coi là regression.

## 13. Audit, quan sát và chỉ số vận hành

Để biết một lần deploy thật sự do ai, job nào và quyền nào thực hiện, nên liên kết:

| Trường audit | Mục đích |
| --- | --- |
| `releaseId` / `requestId` | Gắn lần cấp credential với một release cụ thể |
| Human requester / approver | Truy vết trách nhiệm con người và SoD |
| Workload issuer / repository / workflow / ref / run ID | Biết job đã được xác thực nào yêu cầu quyền |
| Subject và credential ID không nhạy cảm | Phân biệt credential phát hành mà không log giá trị token |
| Action, target service, environment, tenant, namespace | Xác nhận phạm vi được cấp và đã sử dụng |
| Artifact digest | Xác minh phiên bản đã deploy |
| Policy revision, decision, reason code | Đối chiếu điều kiện cho phép/từ chối |
| Thời điểm cấp/hết hạn/thu hồi | Điều tra credential còn hiệu lực |
| Kết quả ở target và correlation ID | Liên kết broker, CD và cloud/cluster |

**Không ghi access token, OIDC token, refresh token, secret key hoặc cookie vào audit.** Có thể ghi dấu định danh credential an toàn, run ID và những thuộc tính đã kiểm chứng đủ phục vụ điều tra.

Một số chỉ số quan sát hữu ích: số credential dài hạn còn tồn tại, số identity có quyền wildcard, số lần token chung bị từ chối sau cutover, tỷ lệ credential được cấp đúng scope, số trường hợp credential quá hạn được yêu cầu sử dụng, thời gian thu hồi, deployment trái policy bị chặn và số release thiếu correlation ID.

Không dùng chỉ số “số secret đã xóa” như thước đo duy nhất. Chỉ một workload identity còn quyền `cluster-admin` trên mọi namespace vẫn có thể tạo rủi ro rất lớn.

## 14. Bài tập tình huống

Một nền tảng thương mại điện tử có ba service: `checkout`, `catalog` và `billing`. Hiện mọi pipeline cùng sử dụng secret `ADMIN_TOKEN` trong repository để chạy lệnh cloud/Kubernetes:

- Token có quyền sửa tất cả service ở staging và production.
- Workflow từ nhiều branch đều có thể xin chạy thủ công.
- Build job và deploy job dùng cùng self-hosted runner.
- Một người có quyền merge vào branch phát triển có thể sửa file workflow.
- Đội vận hành lưu approval trong chat, chỉ nhắc tên tag `latest`.
- Khi một lần deploy gặp lỗi quyền, nhóm thường sao chép token vào script mới để khắc phục.

**Yêu cầu thực hành:**

1. Phân tích ít nhất năm hậu quả của shared admin token theo **blast radius, tenant/environment, secret sprawl, audit và revocation**.
2. Lập ma trận identity/permission riêng cho build, artifact publish, staging deploy, production deploy và rollback.
3. Thiết kế trust policy cho workload production: cần xác minh claim và ngữ cảnh nào? Claim nào không được lấy từ biến môi trường tự khai?
4. Tạo cấu trúc approval gắn với service, target, digest, requester, approver, thời hạn và quy tắc SoD.
5. Đề xuất cách giới hạn quyền IAM/Kubernetes ở target để workload `checkout` không sửa `billing` hoặc tạo role admin.
6. Mô tả cách xử lý job đang chờ khi quyền operator hoặc approval bị thu hồi.
7. Lên kế hoạch chuyển đổi, thu hồi token cũ, xác minh không còn workflow phụ thuộc và cách xử lý nếu phát hiện token từng xuất hiện trong log.
8. Viết ít nhất tám test, trong đó có ca `ALLOW` hợp lệ và các ca `DENY` cho PR, sai môi trường, sai service, sai digest, tự duyệt, lỗi broker và dùng lại token cũ.

**Gợi ý đối chiếu:** phân tách CI/CD, dùng identity riêng cho từng loại workload, broker xác minh OIDC claims đã ký và release approval, cấp credential ngắn hạn theo đúng service/namespace, bảo vệ environment và ref, deploy bằng digest bất biến. Thu hồi token chung sau cutover; kiểm thử từ cả phía broker lẫn cloud/cluster và đối chiếu audit với hành động thực tế.

## 15. Ghi nhớ

**Không dùng admin token chung** là yêu cầu thiết kế phân quyền, không chỉ là mẹo quản lý secret. Một credential dùng cho nhiều pipeline và nhiều môi trường làm mất ranh giới nhiệm vụ, tăng phạm vi ảnh hưởng của sự cố và khiến việc thu hồi, kiểm toán trở nên khó khăn.

Hãy sử dụng **danh tính workload được xác minh**, **credential ngắn hạn và có scope nhỏ**, tách quyền CI với CD, bảo vệ approval/artifact/target và thực thi quyền tại cả broker lẫn đích triển khai. Luôn đánh giá **subject – action – resource – context** ở server, không cấp quyền khi không đủ bằng chứng và kiểm thử rằng token cũ hay job sai phạm vi **không thể tạo ra tác dụng phụ trái phép**.

# Secret access policy: chính sách truy cập bí mật trong CI/CD

## 1. Vì sao CI/CD cần chính sách truy cập secret riêng?

Một pipeline CI/CD cần làm nhiều việc: tải dependency, chạy test, build image, ký artifact, triển khai lên staging/production và đôi khi thực hiện database migration. Một số bước cần **secret** như credential để truy cập container registry, token của hệ thống ký, khóa mã hóa, tài khoản dịch vụ hoặc thông tin kết nối database. Nếu mọi workflow đều có thể đọc mọi secret, chỉ một pull request độc hại hoặc runner bị xâm nhập cũng có thể làm lộ credential có quyền trên production.

**Secret access policy** là tập quy tắc quy định **chủ thể nào được lấy hoặc sử dụng bí mật nào, để thực hiện hành động gì, trong môi trường/ngữ cảnh nào và trong bao lâu**. Đối với CI/CD, chủ thể không chỉ là một developer: còn có workflow run, job, runner, workload identity, deployment service account và các bên gọi secret manager.

Ví dụ: `test-pr` chạy mã của pull request từ fork **không được** đọc `production/db-password`. Ngược lại, workflow `deploy-prod` từ nhánh đã bảo vệ, sau approval production và qua workload identity được xác minh, có thể đọc một secret triển khai cụ thể. Quyền đó không tự mở rộng sang secret của tenant khác, sang hành động thay đổi IAM hay sang tài khoản khác.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, mọi quyết định phân quyền xét **subject (chủ thể), action (hành động), resource (tài nguyên), context (ngữ cảnh)**. Chúng ta dùng RBAC để giới hạn role của người quản lý pipeline, ABAC để xét branch, environment, workflow, approval và trạng thái run, kiểm tra quyền theo từng secret/tenant, thực thi ở server, audit và kiểm thử các đường vượt quyền.

**Xác thực (authentication) khác cấp quyền (authorization):** OIDC token hợp lệ chứng minh identity của workload theo issuer; nó **không tự chứng minh** workload được đọc `production/payment-signing-key`. Secret manager hoặc secret broker vẫn phải đánh giá policy cho hành động `secret:read` trên bí mật đích.

## 2. Threat model: tài sản, actor và ranh giới tin cậy

Tài sản cần bảo vệ gồm **giá trị secret**, quyền mà secret mang lại, metadata nhạy cảm, log truy cập, credential của secret broker và hệ thống phát hành artifact. Có nhiều điểm vào: pull request, workflow dispatch, runner, plugin/action, build script, deployment API, secret manager và ứng dụng runtime.

```mermaid
flowchart LR
    A[Developer / PR contributor] -->|Commit / workflow trigger| B[Source control + CI control plane]
    B -->|Signed run identity / OIDC| C[CI job / isolated runner]
    C -->|Identity assertion, secret reference| D[Secret broker / vault PEP]
    D --> E[PDP: subject/action/resource/context]
    E -->|ALLOW / DENY / ERROR| D
    D -->|Secret chỉ khi ALLOW| C
    C -->|Deploy credential ngắn hạn| F[Deployment target / cloud API]
    C -->|Build output| G[Artifact registry]
    H[Policy registry / approvals] --> E
    I[(Secret store)] --> D
```

Ranh giới quan trọng:

| Ranh giới | Giả định sai | Yêu cầu bảo vệ |
|---|---|---|
| Người góp mã → repository/workflow | “Đã có commit trong repo thì đáng tin.” | Branch protection, review, workflow permission, không đưa production secrets vào PR không tin cậy. |
| CI control plane → runner | “Job có tên `deploy-prod` nghĩa là workflow production thật.” | Xác minh claim từ issuer đáng tin: repo, ref, workflow, environment, run và audience. |
| Runner → secret manager | “Có network access hoặc token là được đọc mọi secret.” | Authentication **và** authorization theo identity, action, secret ID, environment/tenant. |
| Runner → action/dependency | “Third-party action chỉ chạy công việc được khai báo.” | Pin/review dependency, hạn chế token và environment exposure, cô lập runner. |
| Secret manager → application/deploy | “Đã lấy được secret thì có thể dùng mãi.” | Credential ngắn hạn, phạm vi thấp, thời hạn và rotation/revocation. |
| Build → artifact/log/cache | “Build output không chứa secret.” | Ngăn ghi bí mật vào image layer, log, artifact, cache, test report và provenance. |

**Kẻ tấn công giả định:** có thể tạo pull request, chỉnh một file build, sửa input workflow, đọc output public và tìm cách kích hoạt job có secret. Một người khác có thể chiếm runner hoặc sửa action bên thứ ba. Khi mô hình hóa phải phân biệt rõ những thứ attacker có thể điều khiển với những claim chỉ CI issuer/secret manager được phép xác nhận.

## 3. Phân loại secret và xác định vòng đời

Không phải credential nào cũng phải được lưu như một secret lâu dài. Thường nên ưu tiên **token hoặc credential phát hành ngắn hạn theo workload identity**; với các secret không thể thay thế bằng identity federation, dùng secret manager có version, rotation và audit.

| Loại | Ví dụ | Cách quản lý ưu tiên |
|---|---|---|
| Credential triển khai cloud | Token gọi API deploy, AssumeRole credentials | OIDC federation / short-lived credentials, scope theo account/role/environment. |
| Database credential | Password migration hoặc credential test DB | Dynamic credential ngắn hạn hoặc secret manager; role tối thiểu, tách staging/prod. |
| Signing key | Khóa ký release/artifact | KMS/HSM hoặc signing service hạn chế quyền sử dụng; tránh đưa private key raw xuống runner. |
| Token registry | Push/pull image hoặc package | Quyền push/pull riêng, scope repo cụ thể, token ngắn hạn khi hỗ trợ. |
| SaaS/API key | Token gọi dịch vụ ngoài | Secret manager, giới hạn endpoint/scope, rotation và egress control. |
| Webhook secret | Chứng thực callback/event | Lưu riêng theo environment, verify MAC và hỗ trợ xoay khóa. |
| Test fixture | Dữ liệu demo không nhạy cảm | Không dùng credential production; dữ liệu giả không nhất thiết phải thành secret. |

Một **secret reference** như `prod/reporting/db-migrator` là định danh tài nguyên để đánh giá quyền, không phải giá trị secret. Giá trị secret không nên xuất hiện trong Git, IaC state, file cấu hình build, PR comment hoặc thông báo lỗi. Dù secret có được mã hóa trong repository, cần xem ai có quyền giải mã và khi nào bản rõ được đưa vào runner; mã hóa ở trạng thái nghỉ không loại bỏ rủi ro trong quá trình dùng.

## 4. Mô hình quyền: subject, action, resource, context

Một policy tốt xét đồng thời bốn phần:

| Thành phần | Ví dụ trong CI/CD | Tại sao cần? |
|---|---|---|
| **Subject** | `repo=company/payment-api`, `workflow=deploy.yml`, `run_id=852`, `workload_identity=deploy-prod` | Không cấp quyền cho mọi workflow hay mọi tài khoản cùng repo. |
| **Action** | `secret:read`, `secret:rotate`, `secret:write`, `secret:delete`, `secret:grant`, `key:sign` | Đọc secret không mặc nhiên được sửa/xóa hoặc đổi policy truy cập. |
| **Resource** | `prod/payment-api/deploy-token`, tenant/project/service cụ thể | Tránh wildcard `prod/*` và quyền xuyên tenant ngoài nhu cầu. |
| **Context** | Branch, commit/ref, protected environment, approval, token audience, TTL, run status | Bảo đảm secret chỉ được dùng trong luồng phát hành đã phê duyệt. |

### RBAC cho con người, ABAC cho workflow

RBAC có thể cho phép `release-manager` **duyệt deployment**, `security-admin` **sửa policy secret**, và `auditor` **xem metadata/log truy cập**. Người được duyệt deploy không tự có quyền đọc giá trị secret trên máy cá nhân.

ABAC giúp mô tả một job được đọc secret khi đồng thời thỏa: **repo đúng**, **workflow đúng**, **ref đã bảo vệ**, **environment production có approval hợp lệ**, **identity assertion còn hạn**, **secret thuộc đúng service/tenant** và **action=secret:read**. Các điều kiện này phải được lấy từ claim/nguồn quản trị tin cậy; body hoặc environment variable do pipeline tự đặt như `IS_PRODUCTION_APPROVED=true` **không phải bằng chứng**.

### Quyền object và tenant

Kể cả hai secret cùng thuộc `production`, job `billing-api` không được đọc secret của `identity-api` nếu không có ủy quyền cụ thể. Với SaaS nhiều tenant, một runner hoặc deployment service có thể thao tác nhiều tenant về kỹ thuật nhưng policy phải ràng buộc `authorized_tenant_id` với `secret.tenant_id` và tenant mà job được giao. Tenant ID do người gửi input workflow chọn không được tự trở thành quyền.

## 5. Chính sách mẫu: chỉ workflow production được đọc secret hẹp

Ví dụ dưới đây là **DSL minh họa để giải thích thiết kế**, không phải cấu hình chạy trực tiếp của GitHub Actions, Vault, AWS IAM, Google Cloud IAM, Azure hoặc OPA. Hệ thống thật cần ánh xạ những điều kiện này vào cơ chế policy hỗ trợ của secret manager/identity provider.

```yaml
policy_id: cicd.secret.read
policy_version: v4
effect: allow
subject_match:
  workload_issuer: https://ci.example.test/oidc
  repository: company/payment-api
  workflow: .ci/deploy-production.yml
action_match:
  exact: secret:read
resource_match:
  secret_path: production/payment-api/deploy-credential
  environment: production
conditions:
  all_of:
    - oidc_audience_equals: secrets-broker
    - ref_equals: refs/heads/main
    - protected_environment_approved: true
    - run_status_equals: ACTIVE
    - credential_expires_before_seconds: 900
    - subject_and_secret_tenant_match: true
default_effect: deny
```

`credential_expires_before_seconds: 900` ở đây là giới hạn **TTL được phép phát hành** cho một credential mới (15 phút), **không phải** chỉ cần nhìn token `exp` để biết đã an toàn. Nếu workflow chạy lâu, hệ thống cần cơ chế renew hợp lệ, thu hồi và ràng buộc session; không cấp secret vĩnh viễn để tránh refresh.

**Phải xác minh đầy đủ claim và ngữ nghĩa:** `repository`, `workflow`, `ref`, `environment`, `aud`, `run_status` chỉ đáng tin nếu được secret broker/IdP xác minh từ CI issuer và control plane. Kể cả chuỗi claim đúng, môi trường có thể bị lạm dụng nếu người dùng được phép sửa workflow được tin cậy hoặc tự duyệt production mà không có kiểm soát. Policy phải tính cả quyền **sửa workflow, branch, environment rule và approval**.

### Đường yêu cầu đọc secret

```text
1. CI run được tạo từ ref/workflow đã được kiểm soát.
2. Runner nhận OIDC assertion dành đúng secret broker.
3. Broker verify issuer, chữ ký, audience, thời hạn, replay/session claims.
4. Broker giải quyết identity và secret metadata từ nguồn đáng tin.
5. PDP kiểm tra subject/action/resource/context + tenant + policy version.
6. PEP chặn DENY/ERROR; nếu ALLOW, trả credential đúng phạm vi/TTL.
7. Ghi audit sự kiện đọc/credential issue, không ghi giá trị secret.
8. Credential hết hạn hoặc bị thu hồi, runner dọn dẹp môi trường.
```

## 6. OIDC federation và phân quyền cho CI runner

Thay vì lưu một cloud access key dài hạn làm `CLOUD_ACCESS_KEY` trong CI, có thể dùng **OIDC workload identity federation**: CI cấp assertion ngắn hạn cho job, cloud/secret broker xác minh identity đó rồi cấp **credential tạm thời có scope**. Đây là một mô hình phổ biến nhưng chỉ an toàn khi trust relationship được cấu hình chặt.

Các claim/giới hạn thường quan trọng:

- **Issuer (`iss`) và audience (`aud`):** chỉ nhận token từ CI issuer tin cậy và dành cho đúng resource server. Token dùng cho API A không được chấp nhận bừa ở secret broker B.
- **Subject/job context:** ràng buộc repository, branch/ref hoặc protected environment, workflow/job identity khi issuer và provider hỗ trợ. Không dựa vào display name do người dùng sửa được.
- **Thời hạn và token type:** kiểm tra `exp`, `nbf`, `iat` nếu có, loại token và các ràng buộc phù hợp. Có phương án ngăn replay hoặc giới hạn cửa sổ sử dụng.
- **Quyền cloud role:** federation chứng minh workload là ai, nhưng role cloud chỉ được có permission tối thiểu với secret/resource liên quan.
- **Approval và provenance:** điều kiện chỉ đúng nếu branch/environment protection thực sự giới hạn ai có thể kích hoạt, sửa workflow hoặc duyệt deployment.

**Lưu ý:** quyền xin OIDC assertion **không tự tạo quyền cloud**. Bên nhận phải kiểm tra trust condition và IAM policy. Ngược lại, một cloud role trust quá rộng như “mọi run của mọi repository trong tổ chức” có thể làm lộ production secret dù CI đã dùng OIDC.

### Workflow minh họa: tách PR test khỏi production deploy

Pseudocode pipeline gần với YAML CI thông dụng (cần điều chỉnh theo nền tảng):

```yaml
workflows:
  pull_request_checks:
    source: pull_request
    environment: untrusted
    permissions: [source:read]
    secrets: []
    steps:
      - test_without_production_credentials
      - static_analysis

  production_deploy:
    source: protected_main_branch
    environment: production
    required_approval: true
    permissions: [source:read, oidc:request]
    steps:
      - verify_artifact_provenance
      - exchange_oidc_for_short_lived_cloud_role
      - fetch_only_required_deploy_secret
      - deploy_prebuilt_immutable_artifact
      - revoke_or_allow_short_credential_to_expire
```

**Đây là workflow khái niệm, không phải schema hợp lệ của một CI cụ thể.** Với GitHub Actions, chẳng hạn, quyền `id-token: write` cho phép job yêu cầu OIDC token; nó **không phải** quyền mặc định truy cập secret và không thay thế trust policy của cloud. Protected environments và branch protections phải được thiết lập trong control plane, không chỉ ghi một trường `required_approval: true` trong file có thể bị sửa.

Các PR từ fork, dependency không tin cậy hoặc script chạy trên PR phải dùng identity **không có quyền lấy production secret**. Không chạy mã chưa được review trong một job đã được đưa secret vào environment. Quy trình build và deployment có thể tách: build artifact không có credential production, sau khi review mới dùng identity deploy cho artifact bất biến đã được xác minh.

## 7. Thực thi PEP/PDP tại secret broker: ví dụ TypeScript

Đoạn mã sau minh họa **bên server nhận yêu cầu đọc secret**, không phải cách client tự quyết định mình có quyền. Các adapter là giả định, không phải một ứng dụng TypeScript hoàn chỉnh.

```ts
type VerifiedWorkload = {
  issuer: string;
  repository: string;
  workflow: string;
  ref: string;
  runId: string;
  environment: string;
  tenantId: string;
};

type SecretMetadata = {
  id: string;
  tenantId: string;
  environment: string;
  owningService: string;
  enabled: boolean;
};

type Decision = {
  effect: "ALLOW" | "DENY" | "ERROR";
  reasonCode: string;
  policyVersion: string;
};

async function obtainScopedSecret(
  oidcAssertion: string,
  requestedSecretId: string,
  requestId: string
) {
  // Authentication: verifier kiểm tra issuer, audience, chữ ký, expiry,
  // token profile và nguồn claim; không tin các header run/repo tự khai.
  const workload: VerifiedWorkload = await workloadIdentity.verifyOidc(
    oidcAssertion, { expectedAudience: "secrets-broker" }
  );

  // Resource ID trong request là đầu vào chưa tin cậy.
  // Metadata và tenant thực của secret từ catalog do server quản lý.
  const secret: SecretMetadata | null =
    await secretCatalog.getTrustedMetadata(requestedSecretId);
  if (!secret) throw new NotFoundError();

  let decision: Decision;
  try {
    decision = await policyEngine.evaluate({
      subject: workload,
      action: "secret:read", // do broker gán theo endpoint
      resource: secret,
      context: await deploymentControlPlane.getVerifiedRunContext({
        issuer: workload.issuer,
        runId: workload.runId
      })
    });
  } catch {
    decision = {
      effect: "ERROR", reasonCode: "POLICY_UNAVAILABLE",
      policyVersion: "unknown"
    };
  }

  // Chặn tenant/env mismatch độc lập với grant của role hạ tầng.
  if (workload.tenantId !== secret.tenantId ||
      workload.environment !== secret.environment || !secret.enabled) {
    decision = {
      effect: "DENY", reasonCode: "SECRET_SCOPE_MISMATCH",
      policyVersion: decision.policyVersion
    };
  }

  await authorizationAudit.record({
    requestId,
    runId: workload.runId,
    repository: workload.repository,
    action: "secret:read",
    secretId: secret.id,
    tenantId: secret.tenantId,
    effect: decision.effect,
    reasonCode: decision.reasonCode,
    policyVersion: decision.policyVersion
  });

  if (decision.effect === "ERROR") throw new ServiceUnavailableError();
  if (decision.effect !== "ALLOW") throw new ForbiddenError();

  // Vault cũng phải ràng buộc broker identity và resource scope, tránh
  // confused deputy nếu broker có credential hạ tầng quá rộng.
  return secretVault.issueScopedCredential({
    brokerIdentity: await workloadIdentity.currentBrokerIdentity(),
    workload,
    secretId: secret.id,
    tenantId: secret.tenantId,
    maxTtlSeconds: 900
  });
}
```

Một số điểm bắt buộc khi triển khai thực tế:

- `getVerifiedRunContext` phải nhận trạng thái run, approval và môi trường từ **control plane đáng tin cậy**; không dựa trên JSON do runner gửi.
- PDP phải thực sự kiểm tra repository/workflow/ref, hành động, secret, tenant, môi trường, approval và thời hạn. TypeScript interface **không tự xác thực** dữ liệu runtime.
- `issueScopedCredential` chỉ mang tính minh họa: nếu backend secret manager không phát hành dynamic credential, cần dùng đường read có chính sách kiểm soát và không trả secret không cần thiết. Thư viện phải tránh log/cache giá trị và bảo vệ channel trong lúc truyền.
- Quyền broker truy cập vault phải được giới hạn theo khả năng quản trị, audit và điều kiện sử dụng; tránh để một bug ở broker cho phép đọc mọi secret bằng credential toàn năng.
- Nếu entitlement/secret metadata/approval thay đổi giữa PDP và vault, cần **kiểm tra quyền ở điểm sử dụng hoặc dùng transaction/version binding** phù hợp để giảm TOCTOU.

Không coi `ALLOW` đã được tính trong runner hoặc workflow YAML là chứng cứ đủ để secret manager cấp secret. **PEP thực sự phải nằm ở phía server**, trước khi đưa giá trị secret hoặc credential vào môi trường không tin cậy.

## 8. Ví dụ IAM policy cho truy cập secret có phạm vi hẹp

Một workload có thể được cấp quyền hạ tầng chỉ để lấy một secret cụ thể. Ví dụ AWS IAM identity policy mang tính minh họa:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadDeploySecretOnly",
      "Effect": "Allow",
      "Action": ["secretsmanager:GetSecretValue"],
      "Resource": [
        "arn:aws:secretsmanager:ap-southeast-1:111122223333:secret:prod/payment-api/deploy-credential-ABC123"
      ]
    }
  ]
}
```

ARN và account trên là **ví dụ hư cấu**; thay bằng tài nguyên thật đã được kiểm duyệt. Quyền hiệu lực trong AWS còn phụ thuộc identity/resource policy, permissions boundary, SCP/RCP, session policy và explicit deny theo mô hình áp dụng. Nếu secret dùng customer-managed KMS key, có thể cần quyền KMS phù hợp với key policy/conditions; không cấp `kms:*` chỉ vì gặp lỗi đọc secret.

**Secret access policy không chỉ là IAM statement:** role trust phải ràng buộc đúng workload OIDC/CI identity; secret resource phải được quản lý theo service, environment và tenant; các action `PutSecretValue`, `UpdateSecret`, `DeleteSecret`, `PutResourcePolicy` không nên tự đi kèm `GetSecretValue`. Tổ chức cần kiểm tra đường leo thang qua việc tạo role mới, đổi policy, sửa tag hoặc thay trust relationship.

## 9. Ngăn secret bị lộ trong runner, log, artifact và cache

**Cấp quyền tối thiểu chưa đủ** nếu đã cấp secret cho job chứa mã không tin cậy. Khi một bước có secret trong environment, script ở cùng bước/job, dependency hoặc action bị xâm nhập có thể đọc nó. Cần tách quyền và vòng đời thực thi:

| Kênh rò rỉ | Ví dụ | Kiểm soát |
|---|---|---|
| Log stdout/stderr | `set -x`, in env, exception chứa URL với password | Tắt verbose tracing ở bước nhạy cảm; redaction, không đưa secret vào command arguments. |
| Build artifact/image | Secret được `COPY` vào image hoặc xuất vào metadata | Không nhúng secret vào image layer; inject tại runtime qua identity/secret store. |
| CI cache | Cache thư mục home chứa credential hoặc cloud config | Không cache credential/token; giới hạn cache scope và xem xét cache poisoning. |
| Test report/screenshot | Snapshot chụp màn hình có secret | Dùng fixture giả, loại bỏ dữ liệu nhạy cảm khỏi test artifact. |
| Runner filesystem | File key để lại trong workspace/shared runner | Ephemeral runner, cleanup, permission file và isolation; tránh dùng runner tái sử dụng giữa trust levels. |
| PR/review output | Bot comment plan chứa secret hoặc token | Không public plan/config chứa secret; lọc report và kiểm soát artifact access. |
| Dependency/action bên thứ ba | Script build gửi secret ra ngoài | Pin/review dependency, network egress restriction, tách build untrusted và deploy trusted. |
| IaC state | State chứa secret dù field đánh dấu `sensitive` | Backend mã hóa, RBAC, locking, retention, hạn chế state read; tránh secret raw khi có thể. |

Không dựa duy nhất vào **secret masking của CI**: masking thường dựa trên những giá trị được biết và có thể bỏ sót giá trị đã biến đổi, encode, tách chuỗi hoặc ghi vào file. Đặt secret trong biến môi trường cũng không tự bảo vệ khỏi process có quyền đọc môi trường hoặc từ mã cùng job. **Không cung cấp secret cho mã không tin cậy** mới là ranh giới hiệu quả hơn.

### Build-time và runtime: nên đặt secret ở đâu?

- **Build-time:** thường chỉ cần credential ngắn hạn để tải dependency private hoặc ký artifact. Tránh đưa secret vào build arg/layer/cache; cơ chế secret mount riêng của build system cần được cấu hình đúng để không lưu secret vào artifact.
- **Deploy-time:** dùng workload identity được giới hạn cho việc triển khai một môi trường, không dùng token admin dùng chung cho mọi repo.
- **Runtime:** ứng dụng lấy secret qua workload identity của chính mình khi chạy, thay vì nhúng password production trong container image. Quyền workload theo service/tenant vẫn cần được kiểm tra riêng.

Trong hệ thống multi-tenant, một secret dùng chung cho mọi tenant làm tăng blast radius. Khi phù hợp, chia secret và quyền theo tenant/service, đặt namespace/ownership rõ ràng và hạn chế đường phát hành credential hàng loạt.

## 10. Rotation, thu hồi và sự cố rò rỉ secret

Secret cần có **vòng đời có thể vận hành** từ tạo, cấp quyền, sử dụng, xoay, thu hồi đến xóa. Với credential động, ưu tiên TTL ngắn và cơ chế cấp mới theo workload identity; với key/password lâu dài, cần lịch rotation cùng khả năng chuyển đổi không gây gián đoạn.

Một quy trình rotation điển hình:

1. Xác định secret, owner, service phụ thuộc, môi trường và thời hạn thu hồi bắt buộc.
2. Phát hành credential/key version mới trong secret manager, không ghi bản rõ vào repo hoặc log.
3. Phân phối bằng identity và policy đã kiểm tra; có thể cho các consumer chuyển dần nếu backend hỗ trợ giai đoạn chồng lấn.
4. Xác nhận ứng dụng/job dùng credential mới, theo dõi lỗi authentication và những consumer chưa chuyển.
5. Thu hồi hoặc vô hiệu hóa version cũ theo deadline đã cam kết; giảm tối đa thời gian chồng lấn.
6. Audit thay đổi policy, người yêu cầu/duyệt và kết quả; kiểm tra không còn credential cũ trong runner/cache/artifact.

**Khi nghi lộ secret**, chỉ xóa giá trị khỏi Git hoặc sửa CI variable **không đủ**. Cần thu hồi/rotate tại nhà phát hành, đánh giá quyền đã có thể bị lạm dụng, rà log/audit, loại bỏ credential ở artifact/cache và kiểm soát reissue. Bản commit đã xóa vẫn có thể còn trong lịch sử repository và cache. Đối với signing key, kế hoạch khắc phục còn phải xét tính tin cậy của artifact đã ký trước đó.

### Credential tạm thời không tự giải quyết mọi vấn đề

Một token 15 phút có thể bị dùng ngay khi bị lộ. Do đó phải giới hạn scope, audience, target resource, nguồn xin token và egress, theo dõi hành vi bất thường; với quyền nhạy cảm cần cơ chế thu hồi/session invalidation hoặc giới hạn thời điểm sử dụng. Không nâng TTL lên nhiều giờ chỉ vì pipeline dài; tách job, gia hạn có kiểm soát hoặc xin credential theo đúng bước cần thiết.

## 11. CI/CD supply chain và confused deputy

Một workflow production có quyền lấy secret có thể trở thành **confused deputy** nếu người ít quyền điều khiển được input khiến nó dùng credential mạnh thay họ. Ví dụ:

```text
User có quyền tạo PR nhưng không có quyền deploy production.
  -> Sửa build script trong PR để đọc biến môi trường secret.
  -> Workflow được cấu hình sai và chạy PR bằng deployment identity.
  -> Script gửi secret ra endpoint ngoài qua network.
```

Hoặc user gọi `workflow_dispatch` với input `target_environment=production`, rồi pipeline chọn secret theo input đó mà không kiểm tra quyền deploy environment. Bài toán không nằm ở việc cú pháp YAML có hợp lệ hay không, mà ở **ranh giới ủy quyền** từ người trigger đến job được quyền truy cập secret.

Các guardrail quan trọng:

- Không chạy mã PR/fork chưa được review trong job giữ production credential. Không để workflow có đặc quyền checkout và thực thi mã PR tùy ý.
- Bảo vệ file workflow, branch, environment và rule phê duyệt; giới hạn ai có thể đổi chúng.
- Tách bước build/test của mã chưa tin cậy khỏi bước deploy artifact bất biến sau review; tránh tải lại source từ branch động khi đã duyệt artifact khác.
- Pin và kiểm duyệt action, plugin, image và dependency; kiểm tra provenance trước khi deploy.
- Giới hạn network egress của runner có secret và quyền của runner/cloud role; không xem isolation của runner là bảo đảm duy nhất.
- Secret broker kiểm tra quyền ở mỗi yêu cầu: identity được xác thực **cộng** policy resource/action/tenant/context.

Kể cả khi có policy chuẩn, một actor được phép **sửa chính sách phân quyền secret** cũng có thể mở rộng quyền cho mình. Vì thế cần separation of duties: người sửa policy/role, người approve production và workload có quyền đọc secret không nên mặc định là cùng một quyền.

## 12. Audit, giám sát và kiểm soát chính sách

Audit tốt phải trả lời: **ai hoặc workload nào đã xin dùng secret nào, vì mục đích gì, kết quả gì, từ workflow/run nào và theo policy phiên bản nào?** Không cần (và không nên) ghi lại giá trị secret.

```json
{
  "event_type": "SECRET_ACCESS_DECISION",
  "occurred_at": "2026-11-28T09:15:00Z",
  "request_id": "req-908",
  "subject_type": "ci_workload",
  "repository": "company/payment-api",
  "workflow": ".ci/deploy-production.yml",
  "run_id": "run-852",
  "environment": "production",
  "tenant_id": "tenant-A",
  "action": "secret:read",
  "secret_id": "production/payment-api/deploy-credential",
  "decision": "DENY",
  "reason_code": "WORKFLOW_NOT_APPROVED",
  "policy_id": "cicd.secret.read",
  "policy_version": "v4",
  "enforcement_point": "secrets-broker",
  "enforcement_result": "BLOCKED"
}
```

Phân biệt **authorization decision log** với **secret issuance/use log**: PDP có thể trả `ALLOW` nhưng downstream secret manager lỗi; hoặc credential đã được cấp rồi mới bị dùng sai mục đích. Cần nối sự kiện bằng request/run/credential ID không nhạy cảm, nhưng **không log token/secret**. Bản thân quyền xem audit log, thay secret policy, xuất log và liệt kê metadata secret cũng phải có RBAC/tenant scope.

Tín hiệu nên theo dõi: số lần `DENY` cho secret production từ PR runner, issuer/audience mismatch, secret bị đọc ngoài deployment window, workflow lạ đọc nhiều secret, role bị cấp rộng, failure của policy evaluator, credential được cấp nhưng không tương ứng release được duyệt và rotation chậm. Cảnh báo cần cân nhắc tần suất bình thường để tránh báo động sai; `DENY` đơn lẻ không mặc nhiên là tấn công.

## 13. Kiểm thử chính sách truy cập secret

Kiểm thử cả **unit policy**, **tích hợp với identity/secret manager** và **pipeline end-to-end**. Một unit test PDP trả `DENY` chính xác không đủ nếu runner vẫn có secret trong environment từ trước, hoặc workflow chạy bằng token đặc quyền qua đường khác.

| Kịch bản | Kết quả phải kiểm chứng |
|---|---|
| Deploy đúng repo/ref/workflow, production approval hợp lệ | Chỉ được đọc secret đã cho phép; scope/TTL đúng. |
| PR từ fork yêu cầu production secret | `DENY`, không có credential trong environment, log, artifact hoặc cache. |
| Token OIDC hợp lệ nhưng sai audience | Secret broker từ chối, không phát credential. |
| Đổi repository, workflow, branch/ref hoặc environment claim | Không đọc được secret ngoài scope; kiểm tra claim được xác minh. |
| Thêm input `target_environment=production` từ user không đủ quyền | Không chọn được production identity/secret chỉ bằng input. |
| User sửa file workflow hoặc environment rule trái thẩm quyền | SCM/CI control plane chặn hoặc yêu cầu approval đúng vai trò. |
| Workflow tenant A yêu cầu secret tenant B | `DENY` dù runner có network access tới secret manager. |
| Job chỉ có quyền đọc nhưng thử rotate/delete/grant | `DENY`, secret metadata/giá trị không thay đổi. |
| Runner nhận role cloud với permission rộng hơn policy | Integration test chứng minh IAM boundary chặn; kiểm tra risk của secret broker. |
| Approval bị thu hồi, run bị hủy hoặc token hết hạn | Không cấp credential mới; session đang có tuân thủ revocation contract. |
| Secret manager/PDP/entitlement resolver lỗi | Fail closed, không fallback sang default allow hoặc secret cũ không kiểm chứng. |
| Thay policy version thu hồi quyền đọc | Cache/lease không tái sử dụng `ALLOW` ngoài hợp đồng; có audit version. |
| Bước build ghi secret vào log, image hoặc cache | DLP/secret scanning hoặc kiểm tra artifact phát hiện và pipeline fail; phải thu hồi credential đã lộ. |
| Mã build chứa dependency/action độc hại | Job không có production secret; network và identity scope hạn chế blast radius. |
| Rotation secret khi deployment đang chạy | Consumer chuyển version mới đúng, credential cũ bị vô hiệu theo thời hạn. |
| Người quản lý secret tự gán quyền đọc secret nhạy cảm | Kiểm tra separation of duties, policy review và audit. |

### Ví dụ unit test policy dạng bảng

Đoạn sau mô tả kỳ vọng đối với hàm đánh giá đã được hệ thống triển khai; không phải thư viện hoàn chỉnh:

```ts
import { describe, it, expect } from "vitest";
import { evaluateSecretAccess } from "./secret-access-policy";

const base = () => ({
  subject: {
    issuer: "https://ci.example.test/oidc",
    repository: "company/payment-api",
    workflow: ".ci/deploy-production.yml",
    ref: "refs/heads/main",
    tenantId: "tenant-A"
  },
  action: "secret:read",
  resource: {
    id: "production/payment-api/deploy-credential",
    environment: "production",
    tenantId: "tenant-A"
  },
  context: { audience: "secrets-broker", approved: true, runActive: true }
});

describe("cicd.secret.read@v4", () => {
  it("ALLOW với workflow prod đúng và đã duyệt", () => {
    expect(evaluateSecretAccess(base()).effect).toBe("ALLOW");
  });

  it.each([
    ["repository", "untrusted/repo"],
    ["workflow", ".ci/test-pr.yml"],
    ["ref", "refs/heads/unreviewed"]
  ] as const)("DENY khi subject.%s thay đổi", (field, value) => {
    const request = base();
    request.subject[field] = value;
    expect(evaluateSecretAccess(request).effect).toBe("DENY");
  });

  it("DENY khi sai tenant", () => {
    const request = base();
    request.resource.tenantId = "tenant-B";
    expect(evaluateSecretAccess(request).effect).toBe("DENY");
  });

  it("DENY khi chưa có approval production", () => {
    const request = base();
    request.context.approved = false;
    expect(evaluateSecretAccess(request).effect).toBe("DENY");
  });

  it("DENY nếu action là secret:delete", () => {
    const request = base();
    request.action = "secret:delete";
    expect(evaluateSecretAccess(request).effect).toBe("DENY");
  });
});
```

**Lưu ý với mẫu test:** các fixture này đã được giả định là **claim và context đáng tin sau xác minh**. Integration test còn phải bảo đảm người gọi không thể tự đặt `approved=true`, `repository=company/payment-api` hoặc dùng `aud` sai rồi được broker tin. Trong policy thật, lỗi xác minh hoặc dữ liệu `unknown` có thể trả `ERROR`/`INDETERMINATE` thay vì `DENY`; PEP phải chặn cả hai.

### Tránh “test xanh nhưng production vẫn lộ secret”

Ngoài `expect(effect)`, kiểm tra **tác động cuối**: credential thực sự không được cấp, secret không có trong environment process không đáng tin, không có event `GetSecretValue` thành công, file artifact/cache không chứa secret và role cloud không thể tự đọc resource khi bỏ qua broker. Các negative tests này quan trọng đối với cả **BFLA** (chức năng quản lý/xoay secret trái quyền) và **BOLA/IDOR** (đổi secret ID để đọc đối tượng khác).

## 14. Bài thực hành: một PR có thể đọc secret production?

Một dự án có ba job:

```text
job: test-pr
  trigger: pull_request (bao gồm fork)
  steps: checkout PR code, npm test

job: build-release
  trigger: push to main
  steps: checkout source, build and publish artifact

job: deploy-prod
  trigger: manual workflow dispatch
  input: target_environment
  steps: checkout source, get cloud credential, read db-migrator password,
         migrate database, deploy image
```

Hiện tại cả ba job dùng chung một `CI_ADMIN_TOKEN` có quyền đọc toàn bộ secret ở cả staging và production. `deploy-prod` lấy environment từ input của caller và không yêu cầu reviewer.

**Câu hỏi:** xác định ít nhất sáu lỗi/rủi ro và đề xuất thiết kế quyền an toàn hơn. Cần những ca kiểm thử nào trước khi bật pipeline mới?

**Gợi ý lời giải:** (1) `test-pr` chạy mã chưa tin cậy mà có token quản trị; (2) một token dùng chung làm tăng blast radius; (3) secret không tách environment/tenant; (4) quyền token rộng hơn job cần; (5) input chọn production không chứng minh người gọi được deploy; (6) không có branch/environment approval; (7) secret DB được đưa vào runner thay vì dùng credential ngắn hạn/identity phù hợp; (8) khó audit workload nào đã sử dụng token. Khắc phục bằng job PR **không secret production**, build artifact bất biến không kèm credential production, deploy production qua protected environment + approval + OIDC trust chặt, IAM/vault policy theo action/resource/tenant, credential TTL ngắn và audit. Thử PR fork, workflow/ref lạ, caller thiếu quyền, token sai audience, cross-tenant secret, hủy run, policy lỗi, role thu hồi và quét log/artifact/cache để chắc chắn không rò rỉ.

## 15. Checklist trước khi cấp secret cho pipeline

1. **Định danh workload đáng tin:** CI issuer, repository, workflow, protected ref/environment, run context và audience được server xác minh.
2. **Least privilege:** action đọc/sử dụng/rotate/quản lý tách riêng; resource tới đúng secret, service, tenant và environment; default deny.
3. **Phân tách trust levels:** PR, fork và mã chưa review không có production secret; deployment chạy bằng identity và approval riêng.
4. **Ưu tiên credential ngắn hạn:** OIDC federation và secret manager, hạn chế access key dài hạn; không đưa signing private key raw vào runner nếu dùng KMS/HSM được.
5. **Chống bypass:** PEP ở secret broker/cloud API, không tin input workflow/runner; IAM trust, policy và quyền sửa workflow đều được kiểm soát.
6. **Không rò rỉ qua phụ trợ:** không in secret vào log, không lưu trong image, cache, artifact, test report, Terraform state hoặc workflow output.
7. **Có lifecycle rõ:** owner, version, rotation, revocation, expiry, credential reuse, incident response và cleanup sau run.
8. **Audit chính xác:** ghi workload/run, action, secret ID, scope, decision, reason, policy version; không ghi giá trị secret.
9. **Thử thất bại và trái quyền:** token sai audience, PR untrusted, tenant khác, secret khác, revoked grant, PDP timeout, role đặc quyền và sửa pipeline trái phép.

**Secret access policy** biến việc dùng credential trong CI/CD từ thao tác “có biến môi trường là đọc được” thành **quyết định phân quyền có chủ thể, hành động, tài nguyên và ngữ cảnh rõ ràng**. Chỉ khi identity của workflow đáng tin, policy giới hạn chính xác secret được dùng, PEP thực thi tại server và mọi đường log/artifact/runner được kiểm soát, pipeline mới có thể triển khai phần mềm mà không biến credential production thành đường vượt quyền.

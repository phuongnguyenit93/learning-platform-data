# Tài khoản tự động, token ngắn hạn và vòng đời thông tin xác thực

> **Chương:** Bảo vệ registry  
> **Mô-đun:** DEVSECOPS_CONTAINER_SECURITY  
> **Trọng tâm:** Thiết kế danh tính máy cho CI/CD, builder, cluster và workload; cấp quyền truy cập registry theo nguyên tắc tối thiểu; ưu tiên workload identity/OIDC và token có thời hạn; quản lý an toàn việc lưu, phân phối, xoay vòng, thu hồi và kiểm toán credential.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt danh tính con người, service account, robot account, deploy token, workload identity và registry access token.
2. Thiết kế danh tính riêng cho từng pipeline, repository, môi trường và hành động pull, push, delete, admin.
3. Giải thích cách OIDC/workload federation đổi identity token lấy credential registry có scope và TTL giới hạn.
4. Dùng token ngắn hạn và credential helper an toàn; tránh hard-code token trong Dockerfile, source, shell history, CI logs hoặc image layers.
5. Cấu hình cơ chế Kubernetes imagePullSecrets/ServiceAccount đúng namespace, đồng thời phân biệt credential pull image với secret runtime của ứng dụng.
6. Lập quy trình tạo, phân phối, kiểm kê, rotate, revoke và expire credential; biết cách xoay vòng không làm gián đoạn workload.
7. Phản ứng khi token bị lộ, xác định blast radius và kiểm chứng token cũ đã mất hiệu lực.
8. Thiết lập audit, alert và CI/CD gates cho machine identities, token lifetime, permission drift và các hoạt động registry nhạy cảm.
9. Thực hành lab an toàn với dữ liệu giả định, không dùng credential thật hoặc thao tác phá hủy trên registry production.

## 1. Vì sao registry cần danh tính máy riêng?

Container registry lưu trữ và phân phối image, manifest, layer, artifact, SBOM và đôi khi cả build cache. Một credential registry có thể cho phép tải image, đẩy image mới, xóa tag, thay đổi quyền hoặc truy cập nhiều repository. Nếu pipeline dùng một tài khoản cá nhân hoặc một token admin chung, việc lộ credential của một job có thể ảnh hưởng toàn bộ supply chain.

Trong một luồng DevSecOps container điển hình có nhiều máy/tiến trình cần truy cập registry:

- CI runner cần pull base image và push candidate image.
- Release job cần pull artifact đã build, push image đã ký hoặc promote digest.
- Kubernetes node/kubelet cần pull image để tạo container.
- Scanner cần pull image hoặc đọc manifest/layers.
- Build worker cần truy cập cache hoặc repository riêng.
- Automation dọn artifact có thể cần quyền xóa tag theo retention policy.

Các hành động trên có mục đích, thời gian và phạm vi khác nhau. Dùng một credential duy nhất cho tất cả làm mất khả năng phân biệt actor, giới hạn thiệt hại và thu hồi đúng một luồng.

### 1.1. Các nguyên tắc thiết kế

1. **Một workload, một identity:** Mỗi pipeline/runner/service có danh tính máy riêng, dễ truy vết và thu hồi.
2. **Quyền tối thiểu:** Chỉ cấp repository, namespace, action và môi trường cần thiết.
3. **Credential ngắn hạn:** Ưu tiên OIDC/workload federation và token có TTL ngắn; tránh secret tĩnh tồn tại vô thời hạn.
4. **Không tái sử dụng chéo trust domain:** Token của PR không tin cậy không được phép ghi registry release/production.
5. **Không để secret thành artifact:** Credential không nằm trong Git, Dockerfile, build args, image layers, SBOM, logs hoặc cache.
6. **Có thể thu hồi:** Mỗi credential phải có owner, nguồn cấp, scope, expiry, quy trình revoke và bằng chứng đã vô hiệu hóa.
7. **Kiểm toán được:** Log phải chỉ ra identity, repository, action, thời gian, source workload và kết quả.
8. **Tự động hóa vòng đời:** Provisioning, rotation, expiry và cleanup cần được thực hiện qua hệ thống identity/secret manager có kiểm soát.

### 1.2. Mô hình truy cập registry

```mermaid
flowchart LR
  CI["CI runner / build job"]
  IDP["OIDC Identity Provider"]
  STS["Token exchange / registry auth"]
  REG["Container registry"]
  KUBE["Kubernetes node / kubelet"]
  SECRET["Secret manager / workload identity"]
  AUDIT["Registry audit + SIEM"]
  CI -->|"OIDC assertion"| IDP
  IDP -->|"signed identity token"| STS
  STS -->|"scoped short-lived token"| REG
  KUBE -->|"pull identity / image credential"| SECRET
  SECRET -->|"short-lived or rotated credential"| REG
  CI -->|"push/pull request"| REG
  KUBE -->|"pull request"| REG
  REG -->|"actor/action/result"| AUDIT
```

Đây là mô hình khái niệm. Từng registry có thể hỗ trợ OIDC exchange, token service, robot account, cloud IAM integration hoặc credential helper theo cách khác nhau. Phải dùng flow và scope mà nhà cung cấp hỗ trợ; không giả định mọi registry nhận trực tiếp OIDC token.

## 2. Phân biệt các loại danh tính và credential

### 2.1. Danh tính con người và danh tính máy

| Loại | Chủ thể | Ví dụ | Cách quản lý |
|---|---|---|---|
| Human user | Một cá nhân | Developer đăng nhập UI registry | SSO/MFA, user lifecycle, không dùng cho CI |
| Service account | Một workload/automation | Scanner service đọc image | Identity riêng, scope hẹp, owner rõ |
| Robot account | Tài khoản máy do registry quản lý | robot-ci-api | Repository permissions, expiry/rotation |
| Deploy token | Token được cấp cho một mục đích deploy | Token chỉ pull một project | Scope, TTL, revocation theo project |
| Workload identity | Danh tính từ môi trường chạy | CI OIDC subject, Kubernetes/cloud identity | Federation, trust conditions, short-lived |
| Access token | Credential bearer để gọi registry/API | Registry token | TTL, audience, scope và revocation |
| Refresh token | Credential dùng đổi access token mới | OAuth/OIDC provider token | Bảo vệ nghiêm ngặt, rotation/reuse detection |

Tên gọi của nhà cung cấp có thể khác nhau. Điều quan trọng là xác định **identity gốc**, **credential được phát hành**, **quyền thực tế** và **thời hạn**. Một robot account có thể có password tĩnh hoặc có thể đổi lấy token ngắn hạn; tên tài khoản không tự đảm bảo bảo mật.

### 2.2. Access token không đồng nghĩa identity

Một access token là bằng chứng bearer hoặc proof theo cơ chế xác thực mà registry chấp nhận. Nếu ai đó lấy được bearer token còn hiệu lực, họ có thể sử dụng quyền được gắn với token đó trong giới hạn audience/scope/TTL.

Vì vậy:

- Không ghi access token vào ticket, chat, source code hoặc logs.
- Không đưa token vào ARG, ENV, LABEL, Dockerfile COPY hoặc build context.
- Không giả định docker logout sẽ revoke token ở server.
- Không dùng một token làm danh tính lâu dài cho nhiều job/cluster.
- Không coi token có tên “read-only” là an toàn nếu nó đọc được repository nhạy cảm.

### 2.3. Tách các hành động registry

| Hành động | Mục đích | Identity thường cần |
|---|---|---|
| pull | Tải image/base image/manifest | Runtime node, scanner, build job |
| push | Đẩy manifest/layers mới | CI build hoặc release publisher |
| list/read metadata | Xem tags, digest, manifest | Inventory/scanner |
| delete | Xóa tag/artifact theo retention | Cleanup automation riêng |
| admin | Quản lý repository/user/permission | Human admin qua SSO/MFA, break-glass có audit |
| sign/attest | Ký hoặc đính kèm provenance | Signing identity riêng, tốt nhất qua KMS/service |

Nhiều registry gộp action vào role như read, write, maintain, admin; phải kiểm tra mapping thực tế. Quyền write có thể bao gồm overwrite tag hoặc xóa artifact tùy nhà cung cấp. Hãy kiểm tra bằng test trên repository lab và audit logs, không suy đoán chỉ từ tên role.

### 2.4. Không dùng personal access token cho CI lâu dài

Personal access token gắn với con người:

- Có thể mất hiệu lực khi nhân viên đổi vai trò hoặc rời tổ chức.
- Có thể mang quyền rộng hơn nhu cầu pipeline.
- Khó xác định job cụ thể đã thực hiện thao tác nào.
- Có thể bị lưu trong biến CI lâu dài và không được rotate khi owner thay đổi.

Nếu registry chưa hỗ trợ workload identity, dùng robot/service account riêng với scope tối thiểu và expiry được quản lý. Ghi rõ đây là **biện pháp tương thích tạm thời**, có owner và kế hoạch chuyển sang federation khi khả thi.

## 3. Thiết kế quyền tối thiểu cho từng luồng

### 3.1. Phân tách theo repository và môi trường

Ví dụ tổ chức có:

- team/api: image của API.
- team/worker: image của worker.
- base/runtime: base images được kiểm duyệt.
- release/prod: repository hoặc namespace dành cho artifact release.

Ma trận quyền tham chiếu:

| Identity | Base image | team/api | team/worker | release/prod |
|---|---|---|---|---|
| PR build API | Pull | Pull | Không | Không |
| Trusted API build | Pull | Push candidate | Không | Không |
| Trusted worker build | Pull | Không | Push candidate | Không |
| Release promoter | Pull | Read | Read | Push approved digest |
| Runtime API node | Không cần | Pull approved tags/digests | Không | Pull nếu image ở đây |
| Scanner | Read | Read | Read | Read |
| Cleanup bot | Không | Scoped delete | Scoped delete | Không hoặc riêng approval |

Đây là ví dụ, không phải policy mặc định cho mọi registry. Nên tách repository candidate/release nếu quy trình yêu cầu kiểm soát promotion; không cho PR fork push vào cùng namespace với artifact production.

### 3.2. Tách quyền push khỏi quyền deploy

Một pipeline build có thể tạo candidate image, nhưng không nên tự có quyền sửa deployment production chỉ vì nó có quyền push. Tách:

1. Build identity: push candidate vào repository/namespace riêng.
2. Verification identity: đọc candidate, chạy tests, SBOM, scan và policy.
3. Signing/promote identity: chỉ phát hành digest đã qua gate.
4. Deployment identity: cập nhật workload theo approval/GitOps.
5. Runtime pull identity: chỉ đọc image cần chạy.

Điều này giảm khả năng một job build bị chiếm quyền vừa tạo image vừa tự triển khai nó lên production.

### 3.3. Tách theo trust domain

| Trust domain | Có thể đọc | Có thể ghi | Không được làm |
|---|---|---|---|
| Fork/untrusted PR | Public/approved base và dependency | Cache riêng nếu được phép | Push release, sign, truy cập prod secret |
| Trusted branch | Base và repository thuộc team | Candidate namespace của team | Admin registry hoặc dùng signing key không cần thiết |
| Release | Candidate đã review | Approved release repository | Build source PR tùy ý với quyền ký |
| Production runtime | Image được deploy | Không | Push, delete, thay policy |
| Cleanup | Metadata cần dọn | Delete trong namespace/time window cụ thể | Xóa repository hoặc tag release không qua approval |

### 3.4. Scope phải cụ thể và có thể kiểm tra

Khi cấp một credential, ghi:

- Registry hostname/tenant/project/repository.
- Actions: pull, push, metadata read, delete hay admin.
- Environment: dev, staging, production.
- Audience/resource mà token được phát hành cho.
- Subject/workload được phép xin token.
- TTL, thời điểm cấp và expiry.
- Owner, approver, ticket/change reference.
- Cách revoke và cách kiểm tra revoke thành công.

Tránh mô tả quyền kiểu “registry access” hoặc “CI token” mà không ghi repository/action. Nếu provider chỉ có role rộng, cân nhắc tách project/registry instance để giảm blast radius.

## 4. Token ngắn hạn và workload identity/OIDC

### 4.1. Mô hình đổi identity token lấy registry token

OIDC/workload federation thường có các bước:

1. CI runner hoặc workload được một Identity Provider cấp identity assertion/token đã ký.
2. Token thể hiện issuer (iss), subject (sub), audience (aud), thời hạn và có thể có claims về repository, branch, environment hoặc service account.
3. Registry hoặc một Security Token Service xác minh chữ ký, issuer, audience, thời hạn và trust conditions.
4. Hệ thống đổi identity assertion lấy registry access token có scope và TTL phù hợp.
5. Job dùng access token để pull/push trong thời hạn được cấp.
6. Token hết hạn; job xin token mới qua federation nếu workload vẫn được phép.

**Identity token và registry access token có mục đích khác nhau.** Không gửi OIDC assertion tới registry như password trừ khi nhà cung cấp công bố flow đó. Thường cần một bước token exchange hoặc helper/plugin tích hợp.

### 4.2. Trust policy phải ràng buộc subject

Một policy federation nên giới hạn:

- Issuer đúng của CI/cloud identity provider.
- Audience dành riêng cho registry/token exchange.
- Subject là repository/project và workflow/service account được phép.
- Branch/tag/environment cụ thể, không cho mọi branch/fork.
- Event/workflow identity phù hợp; không chỉ tin repository name.
- Thời hạn token ngắn và clock skew hợp lý.
- Permission trong registry tương ứng với job đó.

Không dùng wildcard subject rộng như “mọi repository trong tổ chức” nếu chỉ một project cần quyền. Với GitHub Actions hoặc CI tương tự, claims có thể khác nhau theo event, reusable workflow và environment; phải xem token claims thực tế từ tài liệu provider và cấu hình trust.

### 4.3. Ví dụ policy khái niệm

```yaml
# PSEUDOCONFIG: không phải syntax của cloud/registry provider.
federation:
  issuer: "https://identity.example.invalid"
  audience: "registry-token-exchange"
  subject:
    repository: "org/api-service"
    branch: "main"
    workflow: "release.yml"
    environment: "production"
registry_permission:
  repository: "team/api"
  actions: ["pull", "push"]
token:
  ttl: "10m"
  refresh: "new_federated_exchange"
```

Tên issuer, subject, workflow và TTL chỉ minh họa. Trong production, dùng claims thật, exact issuer URL, audience do provider yêu cầu và role mapping được kiểm thử. Nếu branch protection/environment approval là điều kiện, cần ràng buộc chúng vào identity/trust flow, không chỉ ghi trong tài liệu.

### 4.4. Lợi ích và giới hạn của short-lived token

**Lợi ích:**

- Giảm khoảng thời gian token bị đánh cắp còn dùng được.
- Giảm nhu cầu lưu static secret trong CI settings.
- Có thể phát hành token riêng cho mỗi job/run.
- Dễ liên kết registry action với workload identity.
- Có thể giới hạn scope, audience và expiry.

**Giới hạn:**

- Token vẫn có thể bị đánh cắp và lạm dụng trong TTL còn hiệu lực.
- Nếu trust policy quá rộng, attacker có thể chạy workflow trái phép để xin token mới.
- Token exchange service/IdP bị compromise có thể tạo credential mới.
- Không phải registry nào cũng hỗ trợ federation trực tiếp.
- Token ngắn hạn vẫn cần log, revoke và kiểm soát quyền; TTL không thay thế least privilege.

### 4.5. Chọn TTL theo tác vụ

TTL nên ngắn nhất nhưng đủ cho hoạt động hợp lệ, dựa trên thời gian build/push, retry và token refresh behavior của provider.

| Tác vụ | Thiết kế |
|---|---|
| CI pull base image | Token read-only, cấp theo job, hết hạn sau build |
| CI push candidate | Token push chỉ cho repository candidate, cấp khi bước publish chạy |
| Release promotion | Token riêng, chỉ cấp sau policy/approval |
| Kubernetes image pull | Dùng integration/workload identity nếu registry và cluster hỗ trợ; nếu không, dùng credential scoped và rotation |
| Scanner pull | Read-only token riêng, chỉ repository cần scan |
| Cleanup | Token delete riêng, TTL ngắn, chạy theo allowlist/retention approval |

Không đặt một TTL “10 phút” cho mọi job mà chưa kiểm tra khả năng refresh và thao tác upload layer dài. Nếu push kéo dài hơn token TTL, dùng flow refresh được provider hỗ trợ hoặc chia nhỏ tác vụ; không kéo dài token vô hạn để né lỗi.

### 4.6. Không log identity token/access token

Trong CI:

- Tắt shell tracing (set -x) ở vùng xử lý secret.
- Không echo, cat, dump env hoặc in HTTP Authorization header.
- Không đưa token vào command-line argument nếu runner/process monitor có thể đọc arguments.
- Dùng masked secret và ephemeral environment; masking không phải bảo vệ duy nhất.
- Không upload workspace chứa credential file thành artifact.
- Xóa session/config cục bộ sau job theo cách phù hợp; revoke ở server khi cần.

## 5. Khi chưa có federation: quản lý static robot token có kiểm soát

### 5.1. Static token chỉ là phương án có ràng buộc

Một số registry on-premise hoặc cluster cũ chưa hỗ trợ OIDC exchange. Khi buộc phải dùng token tĩnh:

1. Tạo **robot/service account riêng** cho một pipeline hoặc một cluster/namespace.
2. Chỉ cấp repository và action tối thiểu.
3. Đặt expiry bắt buộc; không dùng token không hết hạn.
4. Lưu trong secret manager hoặc CI secret store có RBAC/audit.
5. Không copy token vào Git, Dockerfile, image, cache hoặc log.
6. Xoay vòng theo lịch và khi có thay đổi nhân sự/hạ tầng/sự cố.
7. Kiểm thử revoke trước khi phụ thuộc vào quy trình trong incident.
8. Đặt owner và ngày loại bỏ static token khi chuyển được sang federation.

### 5.2. Một identity cho mỗi mục đích

Ví dụ:

| Tài khoản máy | Dùng cho | Scope |
|---|---|---|
| robot-api-ci | Push candidate API | Write team/api-candidate |
| robot-api-pull | Node kéo API trong cluster lab | Read team/api-release |
| robot-scan | Scanner đọc image | Read approved repositories |
| robot-cleanup-api | Xóa tag candidate hết hạn | Delete team/api-candidate theo policy |

Tên tài khoản chỉ giúp nhận biết. Permission phải được kiểm tra ở registry. Không cấp admin cho robot để “dễ cấu hình”.

### 5.3. Dùng Docker CLI với --password-stdin

Khi token được cấp qua secret manager/CI variable đã bảo vệ:

```bash
# REGISTRY_HOST, REGISTRY_USER và REGISTRY_TOKEN
# được inject từ identity/secret integration đã được phê duyệt.
# Không in giá trị biến và không bật set -x ở vùng này.
printf '%s' "$REGISTRY_TOKEN" \
  | docker login "$REGISTRY_HOST" \
      --username "$REGISTRY_USER" \
      --password-stdin
```

--password-stdin tránh đặt password trực tiếp trong command argument và giảm nguy cơ lộ qua shell history. Nó **không** tự bảo vệ biến môi trường, CI logs, process environment, Docker config hoặc host runner. Ưu tiên credential helper hoặc cơ chế OIDC plugin nếu có.

Sau khi hoàn thành, có thể xóa credential khỏi client config bằng docker logout theo hướng dẫn môi trường. Lệnh logout xóa credential client-side trong cấu hình tương ứng; nó **không thay thế revoke token phía registry** nếu token đã lộ.

### 5.4. Không đặt token trong Dockerfile

```dockerfile
# SAI: credential có thể bị lưu trong metadata/layer/history/cache.
ARG REGISTRY_TOKEN
ENV REGISTRY_TOKEN=example-secret
RUN docker login registry.example.invalid -u robot -p "$REGISTRY_TOKEN"
```

Dockerfile build image ứng dụng không nên đăng nhập registry bằng secret nhúng. Hãy xác thực **ở build client/runner** trước khi pull base image hoặc push output, qua credential helper hoặc federation. BuildKit secret mount chỉ dùng khi một bước build thật sự cần credential để truy cập dependency; không phải lý do để nhúng registry admin token vào image.

### 5.5. Phân biệt Docker config với secret store

Docker CLI có thể lưu credential trong:

- Credential store/OS keychain qua credsStore.
- Credential helper riêng theo registry qua credHelpers.
- config.json nếu không có helper; tùy cơ chế, auth có thể chỉ được encode Base64 chứ **không được mã hóa an toàn**.

Base64 là encoding, không phải encryption. Bảo vệ file config bằng quyền filesystem, ephemeral runner, home directory riêng và không upload vào artifact/cache. Trên runner dùng chung, credential helper phải được cấu hình và kiểm tra để không dùng chung credential giữa jobs/tenants.

### 5.6. Ví dụ cấu hình helper không chứa secret

```json
{
  "credsStore": "osxkeychain",
  "credHelpers": {
    "registry.example.invalid": "secretservice"
  }
}
```

Đây là **ví dụ minh họa**. Helper khả dụng tùy OS và cách cài Docker; osxkeychain/secretservice không phải lựa chọn phù hợp cho mọi Windows/Linux runner. Không copy nguyên config vào môi trường khác. Kiểm tra helper binary, OS keychain, quyền truy cập và behavior của docker login/logout theo nền tảng thực tế.

## 6. Kubernetes: credential để kéo image và ranh giới secret

### 6.1. Ai xác thực với registry?

Khi Pod được tạo, kubelet/container runtime trên node cần xác thực để tải image private. Tùy cluster và registry, credential có thể đến từ:

- Cơ chế tích hợp cloud IAM/workload identity của node hoặc cluster.
- Credential provider plugin của kubelet.
- Kubernetes Secret loại dockerconfigjson được Pod tham chiếu qua imagePullSecrets.
- ServiceAccount gắn imagePullSecrets để Pod sử dụng mặc định trong namespace.

Không phải mọi cloud/registry hỗ trợ cùng cơ chế. Ưu tiên identity integration được nền tảng quản lý nếu có; nếu dùng Secret, giới hạn namespace, RBAC và vòng đời credential.

### 6.2. imagePullSecrets là credential pull, không phải secret của ứng dụng

Phân biệt:

| Secret | Ai dùng? | Mục đích | Có nên mount vào container app? |
|---|---|---|---|
| Registry pull credential | Kubelet/runtime | Xác thực trước khi tải image | Không cần |
| Database/API runtime secret | Process trong container | Ứng dụng kết nối dịch vụ | Chỉ mount/env theo nhu cầu app |
| CI push credential | Build/release runner | Push/promote image | Không |
| Signing key | Signing service | Ký artifact | Không đưa vào Pod app |

Kubelet dùng image pull credential để lấy image. Container application không cần biết password registry. Không mount file docker config vào filesystem app chỉ để “cho chắc”.

### 6.3. Secret loại kubernetes.io/dockerconfigjson

Secret thường có type:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: registry-pull
  namespace: app-team
type: kubernetes.io/dockerconfigjson
data:
  .dockerconfigjson: <BASE64_ENCODED_DOCKER_CONFIG>
```

Đây là **skeleton**; giá trị placeholder không dùng để deploy. Trường data được Base64 encode, không phải mã hóa. Kubernetes cần một JSON Docker config hợp lệ trong key .dockerconfigjson.

Quy tắc:

- Không commit Secret có credential thật vào Git, kể cả khi chỉ thấy Base64.
- Không dán token vào terminal command hoặc manifest trong ticket/chat.
- Bật encryption at rest cho Kubernetes Secrets theo policy cluster; giới hạn quyền get/list/watch bằng RBAC.
- Cân nhắc secret manager/external secret controller hoặc CSI integration được phê duyệt để lấy credential.
- Hạn chế ai có quyền tạo Pod/Deployment có thể sử dụng Secret trong namespace.
- Không dùng cùng một pull secret cho mọi namespace/cluster nếu không cần.

### 6.4. Tham chiếu imagePullSecrets trong Pod

Ví dụ fragment:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-example
  namespace: app-team
spec:
  imagePullSecrets:
    - name: registry-pull
  containers:
    - name: api
      image: registry.example.invalid/team/api@sha256:REPLACE_WITH_REAL_DIGEST
```

Fragment dùng để giải thích vị trí trường; digest placeholder phải được thay bằng digest hợp lệ. Secret registry-pull phải tồn tại **trong cùng namespace app-team** và có type/format hợp lệ. Với Deployment, đặt imagePullSecrets trong Pod template spec.

### 6.5. Gắn imagePullSecrets vào ServiceAccount

Nếu mọi Pod dùng một ServiceAccount trong namespace cần cùng registry credential, có thể gắn tham chiếu vào ServiceAccount:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: api-runtime
  namespace: app-team
imagePullSecrets:
  - name: registry-pull
```

Sau đó Pod tham chiếu ServiceAccount đó. Phải kiểm tra cơ chế admission/defaulting và quyền trong cluster. Việc admission controller thêm imagePullSecrets từ ServiceAccount thường diễn ra khi Pod được tạo; thay đổi ServiceAccount không tự sửa Pod đã tồn tại. ServiceAccount imagePullSecrets giúp tránh lặp khai báo, nhưng **không** làm Secret có scope theo container; mọi Pod được phép dùng ServiceAccount có thể hưởng cơ chế pull tương ứng.

### 6.6. Namespace là ranh giới quan trọng

Kubernetes Secret có phạm vi namespace. Một Pod ở namespace khác không thể tham chiếu trực tiếp Secret của namespace app-team. Nếu nhiều namespace cần pull:

1. Tạo identity/token riêng theo namespace hoặc nhóm workload.
2. Phân phối qua secret manager/controller theo policy.
3. Kiểm tra RBAC ai có thể đọc Secret và ai có thể tạo Pod sử dụng ServiceAccount.
4. Xác minh token chỉ pull đúng repositories cần thiết.
5. Có quy trình revoke/rotation và xác minh rollout/refresh.

Không sao chép một admin token toàn cluster sang tất cả namespaces để tránh lỗi ImagePullBackOff.

### 6.7. Kubelet credential provider

Credential provider plugin có thể cho kubelet lấy credential động theo image registry/repository thay vì lưu một token tĩnh trong mỗi namespace. Ưu điểm là có thể tích hợp cloud identity và refresh credential theo yêu cầu. Tuy nhiên:

- Cấu hình plugin và version Kubernetes phải tương thích.
- Node identity phải giới hạn repository/action.
- Cache credential của plugin có TTL riêng cần cấu hình và kiểm soát.
- Plugin binary/config là thành phần nhạy cảm của node; cần quản trị thay đổi và cập nhật.
- Audit cần liên kết node identity với repository/image pull.

Không cài plugin không rõ nguồn hoặc cấp node identity quyền registry admin.

### 6.8. Secret Base64 không phải secret đã mã hóa

Base64 chỉ biến đổi cách biểu diễn. Người có quyền đọc Secret có thể decode credential. Bảo vệ bằng:

- Encryption at rest cho dữ liệu etcd/Secrets theo hướng dẫn Kubernetes distribution.
- RBAC least privilege; tránh quyền cluster-wide list/watch Secrets.
- Audit log cho truy cập và thay đổi Secret.
- Không xuất Secret qua lệnh kubectl get secret -o yaml vào log/CI artifact.
- Hạn chế quyền exec/debug vào Pod có thể truy cập file credential nếu Secret bị mount.
- Rotation/revocation theo lịch và khi có incident.

### 6.9. Thay đổi Secret có thể không cập nhật credential đã cache

Credential provider plugin hoặc một số integration có thể cache image pull credentials; container runtime cũng có cache image contents riêng. Không giả định thay Secret sẽ xóa credential đã cache hoặc buộc runtime pull lại image. Khi rotate:

- Cập nhật nguồn Secret/identity theo quy trình.
- Kiểm tra cache/refresh semantics của Kubernetes version và plugin.
- Thử pull một image mới trong namespace lab để xác minh credential mới.
- Xác minh credential cũ bị revoke phía registry, không chỉ bị thay trong Secret.
- Không xóa Pod production hàng loạt nếu chưa hiểu tác động; lập rollout/restart theo policy.

Image đã được tải trên node có thể vẫn chạy dù token pull hết hạn; token hết hạn không tự dừng container đang chạy. Tuy nhiên node cần credential hợp lệ khi pull image mới, reschedule hoặc restart tùy cache state.

## 7. Vòng đời credential: từ yêu cầu đến thu hồi

### 7.1. Các trạng thái cần quản lý

```mermaid
stateDiagram-v2
  [*] --> Requested
  Requested --> Approved
  Approved --> Provisioned
  Provisioned --> Active
  Active --> Rotating
  Rotating --> Active
  Active --> Expiring
  Expiring --> Revoked
  Active --> Revoked
  Rotating --> Revoked
  Revoked --> Archived
  Archived --> [*]
```

Trạng thái có thể khác nhau giữa secret manager, IdP và registry. Điều quan trọng là có sự kiện và owner rõ ràng; credential bị xóa khỏi CI variable nhưng chưa revoke ở registry vẫn có thể còn hiệu lực.

### 7.2. Request và approval

Một yêu cầu cấp credential nên ghi:

| Trường | Câu hỏi |
|---|---|
| Requester/workload | Job, cluster, namespace hoặc service nào cần quyền? |
| Business/technical owner | Ai chịu trách nhiệm khi credential bị lạm dụng? |
| Registry target | Host, tenant, project, repository cụ thể? |
| Actions | Pull, push, metadata read, delete? |
| Environment | Dev, staging, production? |
| Identity source | OIDC issuer/subject, node identity hay robot account? |
| TTL/expiry | Credential cần sống bao lâu? |
| Secret destination | Secret manager, CI store hay Kubernetes controller? |
| Rotation/revoke | Ai làm, công cụ nào, xác minh ra sao? |
| Approval | Ai có quyền phê duyệt scope nhạy cảm? |

Không cấp token trước rồi mới tìm owner. Nếu không xác định được workload/owner, yêu cầu chưa đủ điều kiện provision.

### 7.3. Provisioning an toàn

1. Tạo identity ở IdP/registry qua API/IaC có audit.
2. Áp repository/action scope tối thiểu.
3. Đặt TTL/expiry và audience/subject nếu federation.
4. Lưu credential vào secret manager/CI store bằng kênh bảo mật.
5. Chỉ cho workload đã xác thực đọc/đổi credential.
6. Kiểm tra quyền thực tế bằng thao tác read-only trước; chỉ thử push/delete trên repository lab.
7. Ghi metadata (không ghi secret value): identity ID, owner, scope, issue time, expiry, secret reference, rotation method.

### 7.4. Inventory credential

Registry và secret manager nên có inventory để trả lời:

- Có bao nhiêu robot accounts/service identities?
- Credential nào không có owner hoặc đã quá hạn?
- Token nào có quyền admin/delete/push ngoài nhu cầu?
- Token nào không được dùng trong khoảng thời gian policy quy định?
- Credential nào còn được dùng bởi cluster/job đã decommission?
- Token nào sắp hết hạn hoặc có nguồn cấp không còn được hỗ trợ?
- Có token trùng nhau được lưu ở nhiều CI projects/namespaces không?

Không đưa secret value vào inventory. Lưu ID/reference, hash/fingerprint an toàn nếu được policy cho phép, metadata scope và lifecycle events.

### 7.5. Expiry và decommission

Khi workload bị xóa hoặc chuyển nền tảng:

1. Xác định tất cả nơi credential được tham chiếu.
2. Chuyển consumer sang identity mới nếu còn nhu cầu.
3. Thu hồi credential cũ phía issuer/registry.
4. Xóa reference ở CI store/Kubernetes/secret manager theo retention.
5. Kiểm tra không còn pull/push event bằng identity cũ.
6. Ghi nhận thời điểm và người xác minh.

Đừng chỉ xóa secret file khỏi repo hoặc biến CI. Token đã phát hành có thể còn hiệu lực cho tới khi expiry/revocation.

## 8. Rotation: thay credential mà không gián đoạn

### 8.1. Rotation và revocation là hai thao tác khác nhau

- **Rotation:** cấp credential mới, chuyển consumer sang credential mới, xác minh hoạt động rồi thu hồi credential cũ.
- **Revocation:** vô hiệu hóa credential hiện tại, thường dùng khi nghi lộ hoặc owner không còn hợp lệ.
- **Expiry:** credential tự hết hiệu lực theo thời hạn.
- **Deletion:** xóa bản lưu/reference ở một hệ thống; không nhất thiết làm credential phía server mất hiệu lực.

Rotation có thể làm theo kế hoạch; khi bị compromise, cần ưu tiên revoke/containment nhanh hơn và chấp nhận triển khai emergency credential mới theo quy trình.

### 8.2. Mô hình overlap hai credential

Nếu registry cho phép hai credential hoạt động đồng thời:

1. Tạo credential mới với scope/TTL đúng.
2. Cập nhật secret manager/CI/Kubernetes reference.
3. Chạy pull/push test trên repository lab hoặc canary.
4. Theo dõi audit logs để xác nhận workload đã dùng identity mới.
5. Revoke credential cũ.
6. Xác minh credential cũ bị từ chối và credential mới tiếp tục hoạt động.

Nếu provider chỉ cho một token hoặc một password tại một thời điểm, cần dùng cơ chế staged rotation/second robot account hoặc maintenance window phù hợp. Không giả định mọi registry hỗ trợ overlap.

### 8.3. Ví dụ timeline rotation

| Thời điểm | Hành động | Bằng chứng |
|---|---|---|
| T-7 ngày | Tạo credential B và ghi metadata | Identity B, scope, expiry, owner |
| T-1 ngày | Cập nhật secret reference ở CI/cluster lab | Pull/push test thành công |
| T0 | Chuyển workload/runner production sang B | Audit event dùng B |
| T+1 giờ | Kiểm tra các consumer cũ đã chuyển | Không còn usage hợp lệ của A |
| T+1 ngày | Revoke credential A | Registry từ chối A |
| T+2 ngày | Đóng rotation record | Evidence, timestamps, approver |

Các mốc chỉ là ví dụ. Thời gian thực tế phụ thuộc TTL, số consumers, rollout, cache và yêu cầu availability.

### 8.4. Rotation cho CI

- Với OIDC federation, thường không cần rotate static registry secret; cần quản lý trust policy, issuer keys, audience và permission mapping.
- Nếu CI secret store giữ static robot token, cập nhật secret reference sau khi credential mới đã được cấp.
- Chỉ cấp token ở job cần truy cập registry; không export token ra toàn bộ workflow.
- Giới hạn quyền token theo repository/environment và job context.
- Tắt log tracing và không upload file auth.
- Revoke token cũ phía registry/IdP sau khi chứng minh consumer mới hoạt động.

### 8.5. Rotation cho Kubernetes

Một trình tự tham chiếu:

1. Cấp credential mới cho namespace/ServiceAccount/credential provider.
2. Cập nhật Secret hoặc external secret reference qua controller được duyệt.
3. Xác minh Pod mới có thể pull image từ repository lab hoặc một canary artifact.
4. Kiểm tra node/credential provider cache và refresh semantics.
5. Thu hồi credential cũ ở registry.
6. Theo dõi ImagePullBackOff và audit event sau rotation.

Không mount pull credential vào container application và không restart toàn bộ workload nếu không cần. Pull credential được dùng ở giai đoạn kubelet/container runtime lấy image; việc đổi credential không yêu cầu app đọc lại password.

### 8.6. Nếu rotation thất bại

- Giữ lại credential cũ chỉ trong thời gian ngắn nếu chưa có dấu hiệu compromise và policy cho phép.
- Không kéo dài expiry vô thời hạn vì lỗi automation.
- Kiểm tra secret reference, registry hostname, permission, token audience, clock skew, helper và cache.
- Dừng revoke cũ cho tới khi xác minh có credential mới hoạt động, trừ incident yêu cầu revoke ngay.
- Nếu có dấu hiệu lộ, revoke ngay theo incident plan và dùng emergency path được kiểm soát.
- Ghi rõ consumer nào chưa chuyển và thời hạn xử lý.

## 9. Revocation và xử lý khi credential bị lộ

### 9.1. Dấu hiệu compromise

- Token xuất hiện trong public repository, ticket, chat, logs hoặc build artifact.
- Registry có push/delete từ IP, runner hoặc thời gian bất thường.
- Robot account truy cập repository ngoài scope dự kiến.
- Token được dùng sau khi job/workload đã kết thúc hoặc từ identity lạ.
- Secret manager audit cho thấy truy cập trái phép.
- CI workflow bị sửa để chạy từ fork/untrusted branch với quyền release.
- Docker config hoặc Kubernetes Secret bị đọc bởi principal không được phép.

### 9.2. Runbook phản ứng

1. **Xác định token/identity:** ID, issuer, scope, audience, TTL, owner, consumer và thời gian nghi lộ. Không copy giá trị token vào incident ticket.
2. **Contain:** Disable/revoke token hoặc trust relationship bị ảnh hưởng theo mức độ; dừng job/runner compromise.
3. **Bảo vệ registry:** Chặn push/delete không hợp lệ, khóa tag/repository theo quy trình, bảo vệ digest đã biết tốt.
4. **Kiểm tra audit:** Liệt kê pull/push/delete, repo, tag, digest, actor, IP, timestamp và request result.
5. **Đánh giá artifact:** So sánh manifest/digest/signature/provenance; xác định image/tag bị ghi đè hoặc thêm vào.
6. **Kiểm tra consumers:** Xác định cluster, CI job, scanner, mirror và user nào dùng token.
7. **Cấp lại identity:** Tạo credential mới hoặc khôi phục federation trust sau khi loại nguyên nhân.
8. **Xác minh:** Token cũ bị từ chối, token mới có scope đúng, image đã deploy không bị thay đổi ngoài kế hoạch.
9. **Lưu evidence:** Giữ audit logs và incident timeline theo retention; không đưa secret value vào báo cáo.
10. **Khắc phục nguyên nhân:** Secret scanning, permission cleanup, CI isolation, OIDC claim restrictions và rotation automation.

### 9.3. Token bị lộ không chỉ là vấn đề registry

Nếu token có quyền push:

- Xác định attacker có thể push image/layer hoặc thay đổi tag nào.
- Kiểm tra image digests, manifest, signature, attestations và deployment history.
- Không tin tag name; xác minh digest đã được ký và provenance hợp lệ.
- Nếu nghi artifact bị thay đổi, chặn promote/deploy, cô lập digest và rebuild từ source đáng tin.

Nếu token chỉ có pull:

- Đánh giá repository có chứa proprietary code, customer data hoặc artifact nội bộ không.
- Xem token có thể đọc SBOM/build cache/metadata ngoài image không.
- Xác định dữ liệu đã bị tải và nghĩa vụ thông báo theo policy.

### 9.4. Revoke có thể không xóa được credential đã bị sao chép

Revoke ngăn token cũ được chấp nhận trong các hệ thống áp dụng revocation. Nhưng:

- Không xóa bản sao token khỏi logs, shell history, backups hoặc attacker storage.
- Không xóa image/layer đã tải về.
- Không tự thay đổi credential đã được cache ở mọi client.
- Không bảo đảm mọi replica registry/authorization cache cập nhật tức thời nếu provider có propagation delay.

Do đó cần revoke, audit, xử lý artifact/dữ liệu và theo dõi mọi lần thử dùng token cũ sau đó.

## 10. Audit, giám sát và phát hiện sử dụng credential bất thường

### 10.1. Những sự kiện registry cần thu thập

| Nhóm sự kiện | Trường cần có | Câu hỏi điều tra |
|---|---|---|
| Authentication | Identity ID, auth method, issuer, result, timestamp | Ai đã đăng nhập? Có nhiều lần fail bất thường? |
| Token exchange | Subject, audience, issuer, scope, TTL, result | Workload nào xin token và có đúng trust policy? |
| Pull | Repository, digest/tag, actor, source IP/node, timestamp | Identity có đọc repository đúng nhu cầu? |
| Push | Repository, tag/digest, actor, CI run/commit nếu có | Ai phát hành image và artifact có provenance? |
| Delete/retention | Artifact/tag, actor, policy/job, approval | Có xóa nhầm hoặc xóa trái phép không? |
| Permission change | Principal, role, repository, before/after | Quyền có bị mở rộng ngoài change đã duyệt? |
| Identity lifecycle | Create/rotate/revoke/expire, owner, approver | Token cũ đã bị revoke thật chưa? |
| Registry admin | User/robot/service account, action, result | Có thay đổi cấu hình hoặc user bất thường? |

Không ghi raw bearer token, refresh token, password, Authorization header hoặc Docker config vào audit logs. Ghi identity ID, token ID/fingerprint an toàn nếu provider hỗ trợ và metadata scope/expiry.

### 10.2. Dấu hiệu bất thường nên cảnh báo

- Robot account có quyền push bắt đầu thực hiện delete/admin.
- Pull từ quốc gia/IP/runner/node chưa từng dùng, ngoài lịch triển khai.
- Một token truy cập nhiều repository hơn scope khai báo.
- Push xảy ra từ fork PR, branch không protected hoặc job không có approval.
- Push tag release không kèm provenance/signature hoặc digest không khớp release record.
- Token tiếp tục được sử dụng sau khi job/identity đã revoke hoặc decommission.
- Tần suất token exchange tăng đột biến hoặc subject/audience lạ.
- Credential sắp hết hạn nhưng không có rotation request/owner.
- Một human PAT được dùng thường xuyên từ CI runner.
- Secret được đọc từ namespace/cluster ngoài consumer đã đăng ký.

Một cảnh báo cần có ngữ cảnh. Ví dụ một node mới có thể pull nhiều image sau khi autoscale; so sánh với deployment events và node identity trước khi gọi đó là compromise.

### 10.3. Metrics quản trị

| Metric | Ý nghĩa | Cách dùng |
|---|---|---|
| Active machine identities | Số danh tính máy còn hoạt động | Theo dõi inventory và phân tách theo owner |
| Static credential ratio | Tỷ lệ workload còn dùng token tĩnh | Lập lộ trình sang federation |
| Expired credential usage | Lần thử dùng token hết hạn/đã revoke | Phát hiện consumer chưa được chuyển |
| Over-scoped identities | Identity có quyền rộng hơn nhu cầu | Ưu tiên least-privilege review |
| Rotation success rate | Credential mới đã được consumer dùng thành công | Theo dõi chất lượng automation |
| Orphaned identities | Identity không owner/consumer/last-used hợp lệ | Decommission có kiểm soát |
| OIDC exchange failures | Tỷ lệ exchange lỗi theo issuer/subject/audience | Phát hiện trust policy drift |
| Registry push provenance coverage | Tỷ lệ push có commit/build identity/evidence | Kiểm soát supply chain |
| Unusual pull/push/delete | Hành động ngoài baseline | Phát hiện lạm dụng token |

Không đo chất lượng chỉ bằng số lượng token đã rotate. Rotation sai scope có thể tạo outage; cần đo cả consumer validation, revoke verification và số credential không còn được dùng.

### 10.4. Audit trail phải liên kết với build và deployment

Một push event có thể liên kết:

- Identity/workflow run ID.
- Source repository, commit, branch, environment.
- Build provenance và builder identity.
- Image digest/platform và SBOM reference.
- Scan/policy decision và approver.
- Registry push/promotion event.
- Deployment change và runtime imageID.

Nếu registry chỉ ghi “robot-ci pushed tag stable”, cần bổ sung build provenance ở pipeline/release system. Không nên dựa vào tag để chứng minh ai phát hành artifact.

### 10.5. Alert không nên chứa secret

Thông báo SIEM/ticket chỉ nên chứa:

- Identity name/ID, repo, action, time, source IP/workload.
- Token ID hoặc fingerprint an toàn nếu provider có hỗ trợ.
- Scope, TTL, auth method, error code.
- Link tới audit event có kiểm soát quyền.

Không gửi token value, secret payload, config JSON có auth, hoặc HTTP header vào Slack/email/ticket. Redaction phải diễn ra trước khi log rời khỏi process.

## 11. Tích hợp CI/CD: xin token đúng lúc, đúng job

### 11.1. Pipeline tham chiếu

```mermaid
flowchart TD
  PR["PR / source review"]
  BUILD["Build candidate"]
  OIDC["Request workload identity"]
  EX["Exchange for scoped registry token"]
  PUSH["Push candidate repo"]
  VERIFY["SBOM + scan + tests + policy"]
  PROMOTE["Release identity / approval"]
  PROD["Promote digest to release repo"]
  DEPLOY["GitOps / deployment identity"]
  PULL["Runtime node pull identity"]
  PR --> BUILD --> OIDC --> EX --> PUSH --> VERIFY
  VERIFY -->|"pass"| PROMOTE --> PROD --> DEPLOY --> PULL
  VERIFY -->|"fail"| PR
```

Sơ đồ chỉ ra **các identity tách biệt**. PR từ fork không được nhận release/promotion token; build candidate không tự động đồng nghĩa có quyền deploy production.

### 11.2. Cấp quyền OIDC theo job

Ví dụ policy pipeline ở mức khái niệm:

```yaml
# PSEUDOCONFIG, cần ánh xạ sang cú pháp CI provider thực tế.
jobs:
  build_candidate:
    permissions:
      source_read: true
      oidc_token: true
    identity:
      subject: "org/api-service:branch:main:workflow:build"
      audience: "registry-token-exchange"
    registry:
      repository: "team/api-candidate"
      actions: ["pull", "push"]
      ttl: "job-scoped"
  verify_candidate:
    permissions:
      registry_read: ["team/api-candidate"]
  release:
    requires:
      - verify_candidate
      - approved_environment
    identity:
      subject: "org/api-service:environment:production:workflow:release"
    registry:
      repository: "team/api-release"
      actions: ["pull", "push"]
      ttl: "job-scoped"
```

Đây không phải GitHub Actions/GitLab/Azure/GCP/AWS syntax. Các CI platform dùng permission names và claims khác nhau. Hãy đọc tài liệu provider, inspect token claims trong môi trường lab (không in token đầy đủ) và kiểm tra exact subject/audience/branch/environment.

### 11.3. Chỉ xin token ở bước cần registry

Thiết kế job:

1. Checkout source bằng permission cần thiết.
2. Build/test không có registry push token.
3. Khi cần push, xin workload identity hoặc token scoped.
4. Dùng token qua helper/login mechanism được provider hỗ trợ.
5. Push đúng repository candidate.
6. Xóa client session theo policy; để token expire hoặc revoke theo flow.
7. Release job độc lập chỉ nhận promotion permission sau approval.

Nếu job build thực thi scripts từ dependency không tin cậy, tránh cấp token trước khi chạy scripts. Token có thể bị code trong job đọc được ngay cả khi không ghi vào file.

### 11.4. GitHub Actions: ví dụ permission tối thiểu ở mức workflow

Với GitHub Actions, một workflow dùng OIDC thường cần quyền id-token để xin OIDC token. Ví dụ tối giản:

```yaml
permissions:
  contents: read
  id-token: write
```

Đoạn trên chỉ là phần permission, không hoàn thành registry login. Cần action/CLI chính thức hoặc integration được nhà cung cấp registry hỗ trợ để exchange token. Giới hạn trust policy ở phía registry/cloud theo repository, ref, environment, workflow và audience; không cấp role rộng cho mọi workflow chỉ vì permission id-token: write xuất hiện.

### 11.5. Tránh truyền token qua outputs

- Không đặt token vào CI job output, artifact, cache key, matrix value hoặc reusable workflow output.
- Không lưu token vào dotenv artifact hoặc generated config có retention dài.
- Không echo token trong debug step hoặc failure handler.
- Nếu helper cần credential file, dùng ephemeral path với permission hẹp và xóa sau job.
- Không chia sẻ home directory của Docker CLI giữa jobs có trust level khác nhau.

### 11.6. Runner và Docker daemon

Credential client-side không phải lúc nào cũng chỉ tồn tại trong tiến trình CLI:

- Docker config có thể nằm trong home directory của runner.
- Docker daemon/buildkitd có thể có cache/layer metadata và remote registry auth session.
- Runner dùng chung có thể để lại workspace, process environment hoặc temp files.
- Self-hosted runner lâu dài có thể bị tái sử dụng sau job không tin cậy.

Ưu tiên ephemeral runner hoặc worker được tái tạo sau job; cô lập daemon/buildkitd theo trust domain; cleanup credentials/workspace và kiểm tra audit. Không cho untrusted PR chạy trên runner giữ quyền release.

### 11.7. Registry mirror và pull-through cache

Nếu dùng mirror:

- Node có thể chỉ xác thực với mirror, trong khi mirror giữ credential upstream riêng.
- Tách credential cho mirror pull khỏi quyền push upstream.
- Hạn chế mirror có thể truy cập repository nào và cache artifact bao lâu.
- Ghi audit cho pull của client và pull của mirror tới upstream nếu có.
- Kiểm tra cache poisoning, stale tags và digest integrity.
- Không đặt upstream admin token vào mọi node chỉ để mirror hoạt động.

## 12. Lab: lập inventory và mô phỏng rotation bằng dữ liệu giả định

### 12.1. Mục tiêu và điều kiện

Lab dùng metadata credential **giả định**, không chứa token/password thật và không đăng nhập registry thật. Người học sẽ kiểm tra owner, scope, expiry, static-token usage và rotation readiness. Có thể chạy script Python 3 standard library trong thư mục lab cá nhân hoặc thực hiện bằng bảng tính.

Không tạo service account trên registry production, không đổi Kubernetes Secret thật, không revoke token đang được sử dụng và không dán credential thật vào ví dụ.

### 12.2. Fixture inventory

```csv
identity,kind,owner,registry,repository,actions,auth_method,expires,consumer,environment
robot-api-ci,robot,team-api,registry.example.invalid,team/api-candidate,pull|push,static-token,2027-01-15,ci-api,staging
robot-api-pull,robot,platform-team,registry.example.invalid,team/api-release,pull,static-token,2026-12-20,k8s-app-team,production
ci-release,workload,release-team,registry.example.invalid,team/api-release,pull|push,oidc,job-scoped,release-workflow,production
robot-old,robot,,registry.example.invalid,*,pull|push|delete,static-token,2026-10-01,unknown,production
scanner-read,service,security-team,registry.example.invalid,approved/*,pull,oidc,job-scoped,scanner,shared
```

Các giá trị ngày/identity/repository đều là fixture. Ký hiệu * thể hiện wildcard quyền trong ví dụ, không phải khuyến nghị cấp quyền. Hàng robot-old cố ý thiếu owner, dùng repository wildcard và đã hết hạn để người học phát hiện.

### 12.3. Bài kiểm tra inventory

Hãy lập báo cáo:

| Identity | Vấn đề | Hành động đề xuất |
|---|---|---|
| robot-api-ci | Static token; cần kiểm tra expiry/rotation | Đánh giá federation, scope candidate, owner và last-used |
| robot-api-pull | Token hết hạn theo ngày hiện tại của lab | Xác minh consumer, provision credential mới và rollout có kiểm soát |
| ci-release | OIDC, scope release | Kiểm tra trust subject/audience/approval và audit |
| robot-old | Không owner, wildcard, delete, hết hạn, consumer unknown | Cô lập/điều tra rồi revoke; không chỉ xóa inventory row |
| scanner-read | OIDC, read-only | Xác minh approved repositories là allowlist thật, không mở rộng ngoài scanner |

### 12.4. Script kiểm tra metadata (không đọc secret)

Người học có thể lưu đoạn sau thành registry_inventory_lab.py trong thư mục thực hành riêng. Script chỉ đọc metadata hard-coded bên dưới, không kết nối registry, secret manager hoặc Kubernetes:

```python
from datetime import date

TODAY = date(2026, 12, 14)  # Ngày fixture để lab tái lập.

INVENTORY = [
    {
        "identity": "robot-api-ci",
        "owner": "team-api",
        "repository": "team/api-candidate",
        "actions": {"pull", "push"},
        "method": "static-token",
        "expires": "2027-01-15",
        "consumer": "ci-api",
    },
    {
        "identity": "robot-api-pull",
        "owner": "platform-team",
        "repository": "team/api-release",
        "actions": {"pull"},
        "method": "static-token",
        "expires": "2026-12-20",
        "consumer": "k8s-app-team",
    },
    {
        "identity": "ci-release",
        "owner": "release-team",
        "repository": "team/api-release",
        "actions": {"pull", "push"},
        "method": "oidc",
        "expires": None,
        "consumer": "release-workflow",
    },
    {
        "identity": "robot-old",
        "owner": "",
        "repository": "*",
        "actions": {"pull", "push", "delete"},
        "method": "static-token",
        "expires": "2026-10-01",
        "consumer": "unknown",
    },
    {
        "identity": "scanner-read",
        "owner": "security-team",
        "repository": "approved/*",
        "actions": {"pull"},
        "method": "oidc",
        "expires": None,
        "consumer": "scanner",
    },
]

def audit(item):
    issues = []
    if not item["owner"]:
        issues.append("MISSING_OWNER")
    if item["repository"] == "*":
        issues.append("WILDCARD_REPOSITORY")
    if "delete" in item["actions"]:
        issues.append("DELETE_PERMISSION_REVIEW")
    if item["consumer"] == "unknown":
        issues.append("UNKNOWN_CONSUMER")
    if item["method"] == "static-token":
        issues.append("STATIC_CREDENTIAL")
    if item["expires"]:
        expiry = date.fromisoformat(item["expires"])
        days = (expiry - TODAY).days
        if days < 0:
            issues.append("EXPIRED")
        elif days <= 14:
            issues.append("EXPIRING_SOON")
    return issues

for item in INVENTORY:
    findings = audit(item)
    print(item["identity"], "=>", ",".join(findings) or "REVIEWED")

assert "MISSING_OWNER" in audit(INVENTORY[3])
assert "WILDCARD_REPOSITORY" in audit(INVENTORY[3])
assert "EXPIRED" in audit(INVENTORY[3])
assert "EXPIRING_SOON" in audit(INVENTORY[1])
assert "STATIC_CREDENTIAL" in audit(INVENTORY[0])
print("LAB PASS")
```

### 12.5. Kết quả kỳ vọng

- robot-old phải có các cảnh báo MISSING_OWNER, WILDCARD_REPOSITORY, DELETE_PERMISSION_REVIEW, UNKNOWN_CONSUMER, STATIC_CREDENTIAL và EXPIRED.
- robot-api-pull được đánh dấu EXPIRING_SOON trong fixture ngày 14/12/2026.
- robot-api-ci được đánh dấu STATIC_CREDENTIAL để đưa vào lộ trình federation.
- ci-release và scanner-read không có static token; vẫn cần review trust policy, audience, scope và consumer.
- Script kết thúc bằng LAB PASS nếu fixture không bị thay đổi.

Kết quả này là **metadata review**, không chứng minh credential thật tồn tại hoặc đã bị revoke. Một inventory row không thay thế kiểm tra trạng thái server-side.

### 12.6. Mô phỏng rotation cho robot-api-pull

Viết kế hoạch không chứa secret:

1. Xác định các Deployment/Pod/namespace dùng robot-api-pull.
2. Tạo identity B có pull-only scope vào team/api-release.
3. Đưa credential B vào secret manager/ExternalSecret hoặc cơ chế provider được duyệt.
4. Cập nhật image pull configuration trong namespace lab.
5. Tạo Pod canary dùng digest hợp lệ và xác minh pull thành công.
6. Kiểm tra registry audit ghi identity B.
7. Revoke identity A sau khi xác nhận consumer đã chuyển.
8. Thử xác thực A trong môi trường test để xác minh bị từ chối; không dùng token thật trong lab này.
9. Kiểm tra không còn consumer dùng A và đóng rotation record.

### 12.7. Câu hỏi thảo luận

1. Vì sao robot-old không nên chỉ được xóa khỏi spreadsheet?
2. Có thể dùng một token pull-only cho tất cả namespaces không? Điều gì quyết định?
3. Vì sao thay Kubernetes Secret chưa chắc revoke token cũ?
4. OIDC workload identity giảm static secret nhưng trust policy nào vẫn có thể bị khai thác?
5. Token hết hạn có làm container đang chạy tự dừng không? Kubelet cần token khi nào?
6. Cần lưu audit fields nào để chứng minh credential B đã được sử dụng?

## 13. Troubleshooting: xác thực registry và vòng đời token

### 13.1. Ma trận lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
|---|---|---|
| Docker login trả unauthorized | Username/token sai, hết hạn hoặc registry host không đúng | Xác minh hostname, issuer, expiry, token audience và auth method |
| Login thành công nhưng push bị denied | Token chỉ có pull hoặc repository scope không khớp | Kiểm tra role/action và path chính xác |
| Token exchange trả invalid audience | OIDC token aud không khớp trust policy | Kiểm tra audience được yêu cầu và cấu hình IdP/registry |
| Federation từ main thành công, từ PR thất bại | Subject/ref/environment condition khác | Đọc claims an toàn, kiểm tra event/ref và branch protection |
| Pipeline dùng PAT cá nhân | Chưa cấu hình machine identity hoặc runner integration | Tạo service/robot identity hoặc federation; lập kế hoạch migration |
| Docker login lộ auth trong log | Shell tracing/debug hoặc command line chứa password | Tắt tracing, dùng password-stdin/helper, rotate token nếu đã lộ |
| CI job sau dùng được token của job trước | Runner/home/daemon được dùng chung hoặc cleanup thiếu | Cô lập runner, Docker config và BuildKit session/cache |
| Kubelet ImagePullBackOff | Secret sai namespace/type/registry host hoặc token hết hạn | Kiểm tra Pod events, imagePullSecrets reference và auth audit |
| Secret được cập nhật nhưng Pod vẫn pull lỗi | Controller chưa sync, provider cache hoặc token cũ đã revoke trước khi consumer chuyển | Kiểm tra secret sync, credential provider TTL và test canary |
| Pod mới pull được, Pod cũ vẫn chạy | Image đã có trên node; token chỉ cần khi pull | Đối chiếu runtime imageID; không coi Pod đang chạy là đã dùng credential mới |
| ServiceAccount có imagePullSecrets nhưng Pod không dùng | Pod dùng ServiceAccount khác hoặc admission đã tạo Pod trước khi cập nhật SA | Kiểm tra spec.serviceAccountName và Pod template; tạo Pod mới theo rollout |
| Scanner không pull private image | Read credential thiếu repo scope hoặc scanner chưa nhận auth | Kiểm tra registry read permission và integration |
| Credential helper not found | Helper binary chưa cài hoặc config helper name sai | Kiểm tra OS, PATH, binary và config Docker |
| docker logout xong token vẫn dùng được | Logout chỉ xóa client config | Revoke token server-side và thử lại trong môi trường lab |
| Token bị revoke nhưng pull vẫn thành công | Pull cache, replica propagation hoặc credential khác được dùng | Kiểm tra digest local, identity audit, token ID và cache semantics |
| Robot account có nhiều quyền hơn dự kiến | Role mapping ở registry rộng hơn tên role | Kiểm thử permission trên repository lab và review effective permissions |
| Push event không có owner | Shared token hoặc audit không ghi workload context | Tách identity, gắn run ID/provenance và cập nhật audit integration |
| Token hết hạn trong lúc upload layer | TTL ngắn hơn push duration hoặc refresh không hỗ trợ | Dùng flow refresh chính thức, chia bước phù hợp, cấp token theo thời lượng cần |
| Token rotation làm outage | Revoke credential cũ trước khi mọi consumer chuyển | Khôi phục credential hợp lệ theo incident/change plan, làm rotation staged |
| Token cũ xuất hiện sau decommission | Consumer/runner/secret reference chưa được tìm hết | Inventory references, audit last-used và revoke ở issuer/registry |

### 13.2. Quy trình chẩn đoán theo lớp

```mermaid
flowchart TD
  A["Registry auth/pull/push failure"]
  B{"Authentication thành công?"}
  C["Kiểm tra identity, token, issuer, audience, expiry"]
  D{"Authorization đủ scope?"}
  E["Kiểm tra repository/action/role mapping"]
  F{"Consumer nhận credential mới?"}
  G["Kiểm tra secret reference, helper, cache, namespace"]
  H["Kiểm tra registry/network/TLS/clock/audit"]
  A --> B
  B -->|"Không"| C
  B -->|"Có"| D
  D -->|"Không"| E
  D -->|"Có"| F
  F -->|"Không"| G
  F -->|"Có"| H
```

Phân biệt **authentication** (chủ thể được xác thực) với **authorization** (chủ thể được phép làm gì). Một token hợp lệ vẫn có thể bị từ chối vì repository/action không đúng.

### 13.3. Bằng chứng nên thu thập

| Bằng chứng | Nội dung |
|---|---|
| Identity | ID/name, owner, issuer, subject, auth method |
| Token metadata | Token ID/fingerprint an toàn, audience, scope, issue/expiry; không lưu token value |
| Registry | Host, repository, action, tag/digest, status code |
| Consumer | CI run/runner, node, namespace, ServiceAccount, workload |
| Time | Timestamp UTC, clock skew, job start/end, rotation time |
| Policy | Effective role, trust condition, permission change history |
| Client | Docker version/helper, kubelet/plugin version, credential cache TTL |
| Audit | Auth, exchange, pull/push/delete, revoke event |

Không thu thập raw Authorization header hoặc Secret YAML để “debug”. Nếu cần evidence nhạy cảm, dùng kênh incident có kiểm soát và redaction.

## 14. Tình huống thực tế và cách xử lý

### Tình huống A — CI dùng token cá nhân của developer

Pipeline push image bằng PAT của một developer. Developer rời công ty, token bị revoke và release build thất bại.

**Nguyên nhân:** Danh tính con người bị dùng làm machine identity; ownership và lifecycle gắn với nhân viên.

**Khắc phục:** Tạo service/robot identity riêng hoặc OIDC federation; scope push đúng repository candidate, owner là team, expiry/rotation rõ. Không dùng PAT của người khác thay thế.

### Tình huống B — Token push được cấp quyền admin

Một pipeline chỉ cần push vào team/api-candidate nhưng robot account có admin toàn registry.

**Rủi ro:** Token bị lộ có thể xóa repository, thay permission hoặc đọc/push image ngoài scope.

**Khắc phục:** Kiểm tra effective permissions, giảm về repository-scoped push/pull, tách release promotion và delete/admin. Test lại action được phép và bị từ chối.

### Tình huống C — Token của PR fork được dùng để push release

Workflow dùng cùng secret cho PR và main. Một PR không tin cậy có thể chạy script trước bước publish.

**Nguyên nhân:** Trust domain và job permission không tách; secret có thể đọc được bởi code untrusted.

**Khắc phục:** Không cấp release credential cho fork PR; dùng OIDC subject/ref/environment ràng buộc; tách candidate/release job và require approval cho promotion.

### Tình huống D — OIDC token hợp lệ nhưng registry từ chối

CI xin OIDC assertion thành công, token exchange báo audience mismatch.

**Nguyên nhân:** CI cấp token cho một audience, trust policy của registry đòi audience khác hoặc workflow đang dùng issuer/subject không đúng.

**Khắc phục:** Kiểm tra claims đã redacted, issuer/audience/subject và policy mapping; cập nhật trust condition qua change review. Không mở wildcard audience/subject để “fix nhanh”.

### Tình huống E — Một robot account dùng chung cho mọi namespace

Nhiều namespace cùng dùng pull secret có quyền đọc tất cả repositories.

**Rủi ro:** Một namespace bị compromise có thể dùng credential để đọc image nội bộ khác; khó xác định workload nào tạo pull.

**Khắc phục:** Tách identity/secret theo namespace hoặc nhóm workload, giới hạn repository, audit consumer. Nếu dùng node-level identity, scope theo node/cluster và repository cần thiết.

### Tình huống F — Secret đã đổi nhưng Pod mới không pull được

External secret controller đã cập nhật Secret; Pod vẫn nhận unauthorized.

**Nguyên nhân khả dĩ:** Secret sync sai namespace, Docker config host không khớp, token mới thiếu pull scope, provider cache, Secret type/key sai hoặc token đã bị revoke trước khi rollout.

**Khắc phục:** Kiểm tra events, controller sync status và metadata (không in giá trị); thử pull image lab bằng credential mới, xác minh audit event và cache behavior. Chỉ sau đó mới rollout.

### Tình huống G — docker logout nhưng token bị lộ vẫn hoạt động

Developer logout trên máy, nhưng token đã từng bị copy vào shell log.

**Nguyên nhân:** Logout xóa local config, không revoke token trên registry.

**Khắc phục:** Revoke token phía registry/issuer, kiểm tra usage audit, rotate consumers, xử lý logs/backups và theo dõi lần sử dụng token cũ.

### Tình huống H — Token hết hạn khi push image lớn

CI push nhiều layers và nhận unauthorized ở bước cuối do access token ngắn hơn thời gian upload.

**Nguyên nhân:** TTL không phù hợp với thời gian tác vụ/retry hoặc client không refresh token.

**Khắc phục:** Dùng token exchange/credential helper hỗ trợ refresh theo tài liệu provider, cấp token đúng thời điểm hoặc chia bước push nếu cơ chế hỗ trợ. Không cấp token vô thời hạn.

### Tình huống I — Kubelet pull thành công dù token vừa hết hạn

Pod chạy lại trên node đã có image local; team cho rằng rotation chưa hoạt động.

**Nguyên nhân:** Runtime có image cache; token chỉ được cần khi xác thực pull. Container đang chạy không tự gọi registry để kiểm tra token.

**Khắc phục:** Test pull một digest mới trong namespace lab hoặc node chưa cache; kiểm tra credential provider/audit và revoke token cũ server-side. Không xóa cache production chỉ để chứng minh.

### Tình huống J — Robot account bị dùng sau khi decommission

Một cluster đã xóa nhưng registry audit vẫn thấy pull bằng robot cũ.

**Nguyên nhân:** Token còn được lưu trong node imagePullSecret, runner, mirror hoặc backup/automation khác.

**Khắc phục:** Tìm tất cả consumers theo inventory/audit, revoke identity, kiểm tra source IP và actor, dọn references có kiểm soát. Không chỉ xóa một Secret đã biết.

### Tình huống K — Push image hợp lệ nhưng không có provenance

Robot account có thể push tag release, nhưng audit chỉ ghi tên robot; không biết commit/workflow nào tạo image.

**Nguyên nhân:** Registry identity không được liên kết với CI run/provenance; token dùng chung nhiều jobs.

**Khắc phục:** Identity theo workflow/release, build provenance và signature gắn với digest, audit run ID/source commit. Admission chỉ chấp nhận artifact theo policy.

### Tình huống L — Rotation làm gián đoạn production pull

Team revoke robot token cũ ngay sau khi cập nhật Secret, nhưng controller chưa sync một namespace khác.

**Nguyên nhân:** Không inventory hết consumers và không có staged rotation/validation.

**Khắc phục:** Nếu không phải incident, khôi phục auth theo emergency change, inventory tất cả namespaces, cấp credential mới scoped, rollout canary, kiểm tra audit rồi revoke. Nếu token bị compromise, ưu tiên containment và chấp nhận downtime theo incident policy.

## 15. Bài tập và tự đánh giá

### Bài tập 1 — Vẽ danh tính cho một pipeline

Một nhóm có PR build, trusted main build, release promoter, scanner và Kubernetes production. Vẽ luồng identity/token và nêu:

- Identity nào cần pull, push, delete hoặc sign?
- Identity nào không được truy cập production?
- Token được cấp lúc nào và TTL bao lâu?
- Audit event nào liên kết source commit với digest?
- Cách revoke một identity mà không ảnh hưởng identities khác?

### Bài tập 2 — Thiết kế least-privilege matrix

Cho các repository base/runtime, team/api-candidate, team/api-release, team/worker-candidate. Điền ma trận cho PR, trusted CI, release, scanner, production node và cleanup bot. Chỉ rõ role mapping thực tế phải được xác minh ở registry.

### Bài tập 3 — Phân tích OIDC claims

Một token có issuer đúng nhưng subject chỉ ghi repository name; mọi branch/fork đều có thể xin token. Hãy đề xuất các trust conditions cần bổ sung cho branch main, workflow release, protected environment, audience và permission.

**Gợi ý:** Không đưa token nguyên vẹn vào báo cáo; chỉ ghi claim đã redacted và không tiết lộ secret.

### Bài tập 4 — Rotation hai credential

Một Kubernetes namespace dùng robot token A. Hãy viết kế hoạch tạo token B, cập nhật secret, test pull, xác minh audit, revoke A và chứng minh token A bị từ chối. Nêu cách làm khi registry không hỗ trợ overlap.

### Bài tập 5 — Incident token bị lộ

Một CI log vô tình chứa token có quyền push team/api-release. Hãy lập timeline containment, revoke, audit digest/tag, xác định consumers, rebuild artifact nếu cần và kiểm chứng token cũ không còn hoạt động.

### Bài tập 6 — Review Docker config

Một runner dùng Docker config có auth Base64 trong workspace và upload workspace thành artifact để debug. Hãy mô tả rủi ro, nơi credential có thể tồn tại, biện pháp helper/ephemeral runner và bước xử lý nếu artifact đã được chia sẻ.

### Bài tập 7 — Kubernetes Secret scope

Pod ở namespace team-a tham chiếu imagePullSecret của team-b. Giải thích vì sao cấu hình không hợp lệ, cách tạo credential riêng và cách gắn ServiceAccount. Nêu quyền RBAC cần hạn chế.

### Bài tập 8 — Audit bất thường

Một robot account chỉ cần pull nhưng registry log có push/delete từ IP không quen. Xác định bằng chứng, containment và cách phân biệt credential compromise với role mapping cấu hình sai.

### Bài tập 9 — Lab inventory

Chạy script ở mục 12 trong môi trường lab hoặc thực hiện bằng tay. Ghi tất cả flags của robot-old, giải thích robot-api-pull sắp hết hạn theo ngày fixture và đề xuất thứ tự remediation.

### Bài tập 10 — Tách candidate khỏi release

Một CI job build, scan, ký và deploy bằng một token duy nhất. Thiết kế lại thành build identity, verification identity, release/signing identity, deployment identity và runtime pull identity. Mỗi identity có scope nào?

### Bài tập 11 — Static token migration

Một registry on-premise chưa hỗ trợ OIDC. Lập kế hoạch quản lý robot token trong 90 ngày: owner, expiry, secret store, rotation, audit, review quyền và điều kiện chuyển federation. Không đưa giá trị token vào tài liệu.

### Bài tập 12 — Token TTL và upload dài

Push image lớn kéo dài hơn TTL. Đề xuất cách dùng token exchange/refresh, chia job và xử lý retry. Giải thích vì sao tăng TTL vô hạn không phải giải pháp mặc định.

### Bài tập 13 — Credential provider ở node

Thiết kế mô hình kubelet credential provider cho nhiều registry. Nêu cách giới hạn node identity, repository matching, cache TTL, audit, version compatibility và quy trình cập nhật plugin.

### Bài tập 14 — Kiểm tra sau rotation

Đề xuất metrics và audit evidence để chứng minh:

- Consumer mới dùng credential mới.
- Credential cũ đã bị revoke.
- Không còn workload/runner sử dụng identity cũ.
- Không có outage pull/push.
- Không có quyền vượt scope sau rotation.

### Bài tập 15 — Tabletop registry compromise

Một token robot admin bị phát hiện trong public repository và có push tag lạ. Hãy điều phối incident response: revoke, bảo vệ registry, audit, xác định digest, kiểm tra signature/provenance, rà soát deployments, cấp lại identity và báo cáo.

## 16. Checklist review machine identity và token

### 16.1. Danh tính và scope

- [ ] Mỗi pipeline/cluster/scanner/automation có identity riêng.
- [ ] Không dùng personal access token làm CI credential dài hạn.
- [ ] Repository, action, environment và audience được ghi rõ.
- [ ] Pull, push, delete, admin, sign và deploy được tách khi có thể.
- [ ] PR untrusted không có release/promotion/signing credential.
- [ ] Robot/service account có owner và consumer cụ thể.
- [ ] Effective permissions đã được kiểm thử trên repository lab.
- [ ] Không có wildcard repository/admin scope không có lý do và approval.

### 16.2. Token và federation

- [ ] Ưu tiên OIDC/workload identity khi registry/platform hỗ trợ.
- [ ] Issuer, subject, audience, branch/workflow/environment conditions được ràng buộc.
- [ ] Access token có TTL phù hợp và scope tối thiểu.
- [ ] Refresh flow được provider hỗ trợ và kiểm thử.
- [ ] Không log token, Authorization header, refresh token hoặc Docker auth config.
- [ ] Không truyền token qua CI outputs/artifacts/cache.
- [ ] Static token có expiry, rotation owner và migration plan.

### 16.3. Lưu trữ và client

- [ ] Dùng credential helper/OS keychain hoặc secret manager khi phù hợp.
- [ ] Docker config không chứa Base64 auth bị upload hoặc chia sẻ.
- [ ] Runner/daemon/buildkitd được cô lập theo trust domain.
- [ ] Ephemeral runner được ưu tiên cho untrusted jobs.
- [ ] Secret file có permission hẹp và cleanup theo policy.
- [ ] Logout client không bị hiểu nhầm là server-side revoke.

### 16.4. Kubernetes

- [ ] imagePullSecrets có type/format đúng và cùng namespace với Pod.
- [ ] Pull credential không được mount vào container app.
- [ ] ServiceAccount chỉ gắn Secret cần thiết.
- [ ] RBAC giới hạn quyền đọc/list/watch Secrets và tạo Pod sử dụng ServiceAccount.
- [ ] Secrets encryption at rest và audit được bật theo policy.
- [ ] External secret/credential provider có owner, version và cache TTL rõ.
- [ ] Rotation được kiểm tra bằng canary pull, không chỉ nhìn Secret update.
- [ ] Pod/Deployment dùng digest và có rollout verification.

### 16.5. Lifecycle, audit và incident

- [ ] Inventory có identity ID, owner, scope, expiry, consumer và last-used.
- [ ] Rotation có overlap/staged plan khi provider hỗ trợ.
- [ ] Revoke server-side và verify token cũ bị từ chối.
- [ ] Decommission tìm tất cả consumers và references.
- [ ] Audit pull/push/delete/permission/token exchange được gửi tới hệ thống giám sát.
- [ ] Alert phát hiện usage bất thường, over-scoped token và expiry sắp đến.
- [ ] Incident runbook có bước containment, audit artifact/digest và cấp lại identity.
- [ ] Không có secret value trong logs, tickets, inventory hoặc evidence.

## 17. Câu hỏi thường gặp

**1. Robot account và service account có khác nhau không?**

Tên gọi tùy nhà cung cấp. Robot account thường là tài khoản máy do registry quản lý; service account là khái niệm rộng hơn cho workload. Cả hai đều cần owner, scope, TTL và lifecycle.

**2. OIDC token có thể dùng trực tiếp làm Docker password không?**

Chỉ khi registry/provider công bố hỗ trợ đúng flow đó. Thông thường OIDC assertion được đổi qua token exchange hoặc credential helper thành registry access token.

**3. Token ngắn hạn có loại bỏ nguy cơ bị đánh cắp không?**

Không. Nó giới hạn thời gian lạm dụng nhưng token vẫn dùng được trong TTL và scope còn hiệu lực. Least privilege, runner isolation, audit và revoke vẫn cần thiết.

**4. Có thể dùng một token pull-only cho mọi namespace?**

Có thể hoạt động nhưng làm tăng blast radius và giảm khả năng truy vết. Tách theo namespace/team/cluster nếu registry và quy trình hỗ trợ; nếu dùng node identity, scope repository và node trust rõ ràng.

**5. Base64 trong Kubernetes Secret có an toàn không?**

Base64 chỉ encode. Cần encryption at rest, RBAC, audit, secret manager và hạn chế quyền tạo Pod/đọc Secret.

**6. Thay imagePullSecret có làm container đang chạy tải lại image không?**

Không. Credential pull được dùng khi kubelet/runtime cần tải image. Container đã chạy không tự pull lại chỉ vì Secret đổi. Pod mới/reschedule hoặc image chưa cache mới cần xác thực.

**7. docker logout có revoke token không?**

Không. Nó xóa credential khỏi Docker client config tương ứng. Revoke phải thực hiện ở registry/issuer/identity provider.

**8. Token hết hạn có làm Pod đang chạy dừng không?**

Thông thường không; token được dùng cho pull. Nhưng node cần credential hợp lệ khi phải pull image khác hoặc pull lại theo tình huống runtime.

**9. Khi rotate có nên revoke token cũ ngay không?**

Trong rotation định kỳ, thường cần xác minh credential mới hoạt động và consumers đã chuyển trước khi revoke credential cũ, nếu provider cho phép overlap. Khi nghi compromise, ưu tiên revoke/containment theo incident plan.

**10. Registry chỉ hỗ trợ static token thì sao?**

Dùng robot/service identity riêng, scope tối thiểu, expiry, secret manager, rotation, audit và kế hoạch migration. Không dùng PAT cá nhân hoặc token admin chung.

**11. Vì sao push token và deploy token nên tách?**

Một build job bị compromise không nên vừa có quyền tạo artifact vừa thay đổi production deployment. Tách identity giảm blast radius và tăng kiểm soát approval.

**12. Có cần token riêng cho scanner không?**

Có. Scanner thường chỉ cần read; token riêng giúp giới hạn repository, truy vết và revoke mà không ảnh hưởng build/release.

**13. Kubelet credential provider có phải lựa chọn tốt hơn imagePullSecrets?**

Có thể, nếu cluster/registry hỗ trợ và plugin được quản lý đúng. Nó giúp lấy credential động, nhưng node identity, plugin config, cache TTL và audit vẫn cần kiểm soát.

**14. Token có scope read-only thì có thể chia sẻ rộng?**

Không. Read có thể tiết lộ proprietary images, source, metadata hoặc artifacts nội bộ. Scope phải theo nhu cầu và trust boundary.

**15. Token rotation thành công được chứng minh bằng gì?**

Có audit event cho credential mới, consumer pull/push thành công, credential cũ bị server từ chối, inventory không còn consumer cũ và không có outage ngoài dự kiến.

## 18. Tài liệu tham khảo

Các tài liệu sau giúp đối chiếu giao thức và hành vi theo phiên bản. Registry, cloud IAM, CI provider và Kubernetes distribution có thể khác nhau; luôn dùng tài liệu của nhà cung cấp đang triển khai.

### 18.1. Container registry và Docker credential

- [Docker CLI — docker login](https://docs.docker.com/reference/cli/docker/login/): xác thực registry, password-stdin và credential stores.
- [Docker — Credential helpers](https://docs.docker.com/reference/cli/docker/login/#credential-stores): cách lưu credential qua helper/store.
- [Docker — Configure Docker CLI](https://docs.docker.com/reference/cli/docker/): cấu hình client và Docker config.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): giao thức phân phối artifact/container images.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): manifest, digest và image artifacts.

### 18.2. OIDC, OAuth và workload identity

- [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html): claims, issuer, subject và identity layer.
- [OAuth 2.0 Token Exchange — RFC 8693](https://www.rfc-editor.org/rfc/rfc8693): mô hình đổi subject token/actor token.
- [OAuth 2.0 Bearer Token Usage — RFC 6750](https://www.rfc-editor.org/rfc/rfc6750): cách sử dụng và bảo vệ bearer token.
- [OAuth 2.0 Security Best Current Practice — RFC 9700](https://www.rfc-editor.org/rfc/rfc9700): hướng dẫn bảo mật OAuth hiện hành.
- [GitHub Actions — OpenID Connect](https://docs.github.com/en/actions/security-for-github-actions/security-hardening-your-deployments/about-security-hardening-with-openid-connect): dùng OIDC thay long-lived secrets.
- [GitLab — OIDC identity federation](https://docs.gitlab.com/ci/secrets/id_token_authentication/): ID tokens và xác thực với cloud/service bên ngoài.

### 18.3. Kubernetes image pull và Secret

- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image references, pull policy và private registry credentials.
- [Kubernetes — Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/): imagePullSecrets và dockerconfigjson.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): ServiceAccount identity và cấu hình Pod.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret objects, bảo vệ và encryption at rest.
- [Kubernetes — Kubelet Credential Provider](https://kubernetes.io/docs/tasks/administer-cluster/kubelet-credential-provider/): credential provider plugins.
- [Kubernetes — Encrypting Confidential Data at Rest](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/): mã hóa dữ liệu nhạy cảm trong etcd.
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): kiểm soát quyền đọc và quản lý Secret.

### 18.4. Quản lý secret và supply chain

- [NIST SP 800-57 Part 1](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): quản lý vòng đời khóa và thông tin xác thực.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): bảo vệ registry, image, runtime và host.
- [SLSA](https://slsa.dev/): provenance và mức độ bảo vệ build supply chain.
- [Sigstore](https://docs.sigstore.dev/): ký artifact và identity-based signing.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): lưu trữ, rotation, access và incident handling.
- [OWASP CI/CD Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/CI_CD_Security_Cheat_Sheet.html): bảo vệ pipeline, runners và credentials.

Các ví dụ trong bài có hostname .invalid, identity và token giả định. Chúng không phải cấu hình production hoặc lời khuyên dùng một provider cụ thể. Trước khi áp dụng, xác minh registry API, token scope, federation claims, TTL, revocation behavior và Kubernetes version trong môi trường được phép.

## Tổng kết

Tài khoản tự động và token registry là một phần của **supply-chain identity**, không chỉ là username/password để Docker login. Mỗi pipeline, scanner, node và automation cần identity có owner, scope, audience, TTL và audit riêng. Ưu tiên OIDC/workload federation để cấp token theo job/workload; nếu còn phải dùng static robot token, quản lý bằng secret store, expiry, rotation và kế hoạch loại bỏ.

**Rotation không chỉ là thay một chuỗi secret.** Cần provision credential mới, chuyển mọi consumer, kiểm tra pull/push và audit, revoke credential cũ phía server rồi xác minh nó bị từ chối. Khi compromise, phải containment, kiểm tra digest/tag/artifact và consumer, cấp lại identity và xử lý bản sao credential đã lộ.

Cuối cùng, registry pull credential, CI push credential, signing identity và runtime secret có mục đích khác nhau. Tách chúng, giới hạn quyền, bảo vệ Docker/Kubernetes config, giám sát hành vi và liên kết registry audit với provenance/deployment sẽ giúp kiểm soát ai có thể đọc, phát hành và triển khai container image.


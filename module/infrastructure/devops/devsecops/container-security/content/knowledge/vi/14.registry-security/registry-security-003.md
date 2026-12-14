# Phân quyền repository theo nguyên tắc tối thiểu

> **Bối cảnh:** Bài thuộc chương **Bảo vệ registry** của mô-đun **DEVSECOPS_CONTAINER_SECURITY**. Mô-đun xây dựng tư duy bảo mật container xuyên suốt thiết kế image, build, quét lỗ hổng, SBOM, phân phối qua registry, đến giới hạn đặc quyền Linux, quản lý secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. Bài này tập trung vào **ủy quyền truy cập từng repository trong registry theo đúng người, workload, thao tác và thời hạn cần thiết**.

**Thông điệp chính:** Có thể đăng nhập registry thành công nhưng **không nên có quyền đọc hoặc ghi mọi image**. Registry là nơi phân phối artifact chạy ở production; quyền `push` sai phạm vi có thể đưa image chưa được duyệt vào đường deploy, còn quyền `delete` hoặc quản trị quá rộng có thể gây mất artifact và làm gián đoạn rollback. Phân quyền tối thiểu phải bao gồm **identity + repository scope + action + environment + thời hạn + bằng chứng kiểm chứng**.

> **Phạm vi lab:** Toàn bộ hostnames như `registry.example.invalid`, token, repository, image digest và tài khoản trong ví dụ đều giả. Chỉ thử truy cập bị từ chối trên sandbox được cấp phép. Không tạo/chỉnh quyền, push, xóa hoặc thay tag image production để thử nghiệm.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **authentication (xác thực)** khác **authorization (ủy quyền)** và vì sao đăng nhập thành công không đồng nghĩa có quyền với mọi repository.
2. Đọc luồng Docker Registry HTTP API v2/Bearer token, các khái niệm `realm`, `service` và `scope=repository:<name>:pull,push`.
3. Xây dựng ma trận quyền **read/pull, write/push, retag/promote, delete, policy/admin** cho developer, CI, signer, scanner, deployer và người quản trị.
4. Thiết kế ranh giới **dev/staging/prod, team/project, registry/repository**, không dùng wildcard hoặc shared credentials quá rộng.
5. Sử dụng robot/service identities, credential ngắn hạn, workload/OIDC identity federation khi phù hợp, tách CI build khỏi promotion.
6. Phân biệt Kubernetes RBAC, ServiceAccount, `imagePullSecrets` và quyền registry; kiểm thử pull trên node chưa cache.
7. Giải thích tác động quyền `push` đến tag overwrite, image signature/SBOM OCI artifacts, cross-repository blob mount và supply-chain trust.
8. Đánh giá quyền theo chính sách, ghi audit, rotation/revocation, xử lý sự cố lộ token và kiểm thử **cả hành động được phép lẫn hành động phải bị từ chối**.
9. Thiết kế runbook phân quyền, review định kỳ, ngoại lệ có hạn và CI/promotion verification.

## 2. Tình huống thực tế: một token CI có thể ghi vào production

Đội phát triển `orders-api` có hai repository:

~~~text
registry.example.invalid/dev/orders-api
registry.example.invalid/prod/orders-api
~~~

Workflow CI của mọi pull request sử dụng chung một robot token tên `ci-global` có quyền `pull,push,delete` trên cả hai repository. Khi một nhánh không tin cậy chạy build script độc hại, script có thể dùng token để đẩy một manifest mới lên tag `prod/orders-api:stable` (nếu registry cho phép overwrite).

**Sai sót là gì?**

- Quyền tạo artifact dev đã bị **nối với quyền phát hành production**.
- Credential dùng chung làm khó truy nguyên workflow/commit đã thực hiện thao tác.
- Token lâu hạn với quyền `delete` mở rộng tác động khi bị lộ.
- Dùng mutable tag `stable` không có tag immutability hoặc admission verify làm tăng nguy cơ.
- CI branch không tin cậy được truy cập principal có quyền thay content cấp production.

**Thiết kế mong muốn:**

~~~text
Developer read-only    --> dev/orders-api:pull
CI build trusted       --> dev/orders-api:pull,push
Security scanner       --> dev/*, prod/*:pull (có giới hạn)
Release promotion bot  --> dev/orders-api:pull + prod/orders-api:push
Production runtime     --> prod/orders-api:pull
Registry admin         --> quản lý policy theo quy trình tách biệt
~~~

Ma trận này chỉ minh họa. Từng registry có thể áp quyền theo project/repository/path/IAM role khác nhau; cần kiểm tra semantics cụ thể, đặc biệt việc `push` có bao hàm `pull`, khả năng overwrite tag và quyền quản trị.

## 3. Threat model cho quyền repository

### 3.1. Tài sản phải bảo vệ

| Tài sản | Rủi ro nếu phân quyền sai |
|---|---|
| Image manifests/index, tags, digests | Đưa artifact giả, đổi tag trỏ digest khác |
| OCI layer blobs và configuration | Rò rỉ mã nội bộ, binary, metadata hoặc thông tin nhạy cảm đã lỡ đóng gói |
| SBOM, provenance, signatures, attestations | Sửa/xóa/tạo metadata giả hoặc che dấu thiếu evidence |
| Private repositories | Truy cập nguồn phân phối và package versions chưa công khai |
| Registry tokens/robot secrets | Lateral movement, push/pull thay danh tính hợp lệ |
| Registry policy và project membership | Mở rộng quyền cho attacker hay group ngoài phạm vi |
| Retention/GC/quarantine | Xóa mất bản rollback, bằng chứng điều tra |
| Audit logs | Khó chứng minh ai đã push/pull/delete hoặc thay quyền |

### 3.2. Những tác nhân cần xét

- Developer chỉ cần pull image để debug nhưng được cấp quyền push lên production.
- CI runner chạy untrusted pull request nhưng được inject credential phát hành.
- Workflow release bị compromise và lạm dụng credential promotion.
- Kubernetes ServiceAccount hoặc node credential bị chiếm, cho phép pull image private ngoài nhu cầu.
- Scanner có pull access toàn registry, lộ inventory bí mật qua log/report.
- Người quản trị có thể thay role binding, xóa repository hoặc vô hiệu hóa immutable tag policy.
- Registry token bị lộ trong `~/.docker/config.json`, CI logs, artifacts hoặc chat.
- Credential còn hiệu lực sau khi nhân sự nghỉ, pipeline bị hủy hoặc dự án retire.

### 3.3. Trust boundary quan trọng

~~~mermaid
flowchart LR
    D["Developer workstation"] --> R["Dev repository"]
    C["Trusted CI build"] --> R
    S["Security scanner read-only"] -. "Pull/read" .-> R
    S -. "Pull/read" .-> P["Prod repository"]
    R --> M["Promotion actor, verified artifact"]
    M --> P
    K["Production kubelet / credential provider"] -. "Pull only" .-> P
    A["Registry policy administrator"] -. "Policy changes only when approved" .-> P
~~~

Một principal có thể bị chiếm quyền ở từng boundary. Nếu cùng một token có quyền ở cả dev và prod, boundary đó không có hiệu lực khi token bị lộ.

## 4. Authentication khác authorization

**Authentication:** Xác minh client là ai, ví dụ developer SSO principal, robot account, workload identity hoặc token service.

**Authorization:** Kiểm tra principal được thực hiện **hành động nào trên tài nguyên nào**. Một client đăng nhập thành công có thể nhận `403 Forbidden` khi cố push vào repository không được cấp.

**Audit/accountability:** Ghi identity, request/action, resource, timestamp và outcome để điều tra, không chỉ lưu “đã đăng nhập”.

| Câu hỏi | Lớp kiểm soát |
|---|---|
| Client này là ai? | SSO/OIDC, service principal, robot credential, IAM |
| Client này được pull repository nào? | Repo/project policy hoặc registry token scope |
| Client được ghi tag mới không? | Push permission, tag policy và release workflow |
| Client được delete manifest không? | Delete/admin policy riêng theo sản phẩm |
| Credential có sống quá lâu không? | Token TTL, rotation, revocation, JIT issuance |
| Ai đã thay policy hoặc push manifest? | Audit logs, event correlation, approvals |
| Image pull được có an toàn không? | Signature/provenance verify, SBOM/vulnerability gate, admission; **khác** repo RBAC |

### 4.1. Đăng nhập registry không chứng minh artifact đáng tin

Ngay cả khi một caller có quyền `pull` hợp lệ, image có thể vulnerable, bị push sai quy trình hoặc chưa ký. Registry authentication/authorization chỉ bảo vệ **ai được lấy hoặc ghi**; supply-chain controls như digest pinning, signature verification, provenance, SBOM, policy/admission vẫn cần thiết.

### 4.2. HTTPS/mTLS không thay repository RBAC

TLS mã hóa kênh; mTLS có thể chứng minh client identity ở một số deployment. Tuy nhiên **phải có policy ánh xạ identity thành quyền repository/action**. Không được cho mọi client có certificate trong CA chung tự động push toàn registry.

## 5. Luồng Bearer token của Docker Registry API v2

Registry HTTP API v2 thường sử dụng **Bearer token authentication** với authorization service. Mô hình điển hình:

~~~mermaid
sequenceDiagram
    participant C as Docker/OCI client
    participant R as Registry
    participant T as Token service
    C->>R: GET /v2/team/orders-api/manifests/stable
    R-->>C: 401 + WWW-Authenticate: Bearer realm/service/scope
    C->>T: Request token + identity + requested scope
    T-->>C: Signed token with granted actions and expiry
    C->>R: Retry GET + Authorization: Bearer token
    R->>R: Verify signature/audience/expiry/scope
    R-->>C: 200 manifest OR deny
~~~

**Lưu ý:** 401 ở lần yêu cầu đầu để phát challenge có thể là **bình thường**, không phải sự cố khi Docker client tiếp tục token exchange thành công.

### 5.1. Ví dụ challenge đã lược bỏ thông tin nhạy cảm

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="https://auth.example.invalid/token",service="registry.example.invalid",scope="repository:team/orders-api:pull"
~~~

Registry chỉ định token service `realm`, audience/service và scope mà operation này cần. Token service xác minh identity và chính sách rồi có thể cấp tập quyền **ít hơn** tập client xin. Registry phải enforce các quyền đã thực sự cấp.

### 5.2. Đọc scope repository

~~~text
repository:team/orders-api:pull
repository:team/orders-api:pull,push
repository:prod/orders-api:pull
~~~

- `repository`: loại tài nguyên trong token scope.
- `team/orders-api`: repository name/path theo quy tắc registry.
- `pull`: quyền đọc manifest/layers trong phạm vi.
- `push`: quyền upload/ghi manifests/blobs theo phạm vi.

**Không suy diễn `repository:...:pull,push` là cú pháp role native của mọi cloud IAM**. Đây là biểu thức scope thường thấy trong Docker Distribution token auth; backend authorization và tên action có thể khác theo registry/vendor.

### 5.3. Token claim quan trọng

Một token registry có thể mang issuer (`iss`), audience (`aud`), expiry (`exp`), subject (`sub`), quyền/access list và chữ ký; **claim cụ thể phụ thuộc token service**. Bên nhận cần xác minh chữ ký, audience, thời hạn, resource/action và issuer tin cậy.

Không tự tin tưởng header/claim chỉ vì Base64 decode xem được. Không bỏ signature verification để sửa lỗi `401`.

### 5.4. Token service cấp “tối đa theo policy”, không theo ý muốn client

Ví dụ client xin:

~~~text
scope=repository:prod/orders-api:pull,push
~~~

nhưng principal chỉ có `pull`. Token service có thể cấp token chỉ có `pull` và request push vẫn bị từ chối. Client **không thể tự lấy quyền** bằng cách sửa tham số `scope` nếu registry/token service thực thi authorization đúng.

### 5.5. Authentication đến token service và authorization tại registry

Các điểm kiểm tra độc lập:

1. Client có credentials hợp lệ để yêu cầu token.
2. Token service map principal và policy sang action được cấp.
3. Registry xác nhận token đúng issuer/audience/scope/expiry.
4. Từng request tới API repository được kiểm tra action.
5. Log/audit có thể liên kết principal, repository, operation và result.

Hệ thống không phải lúc nào có token service riêng; cloud/private registries có thể thực hiện tương đương bằng IAM/API riêng. **Giữ nguyên nguyên tắc, kiểm chứng vendor-specific enforcement.**

## 6. Bảng quyền theo nguyên tắc tối thiểu

### 6.1. Tách permission theo hành động

| Quyền | Thao tác phổ biến | Ai nên có |
|---|---|---|
| **Pull/read** | Đọc manifest, index, config, blobs/SBOM nếu repo cho phép | Runtime, developer có nhu cầu, scanner |
| **Push/write** | Upload blobs, ghi manifest/tag hoặc OCI artifacts | Trusted CI, promotion/signing workflow được giới hạn |
| **Tag overwrite/retag** | Chuyển tag hiện có sang digest khác | Release automation được duyệt, nếu registry cho phép |
| **Delete** | Xóa manifest/tag/artifact theo semantics registry | Retention operator được phê duyệt, không phải mọi CI |
| **Policy/membership admin** | Cấp/revoke role, thay public visibility, retention | Registry administrators qua change control |
| **Registry/global admin** | Cấu hình toàn hệ thống, identity/token service, GC | Nhóm platform rất hạn chế, dùng tài khoản đặc quyền riêng |

**Quan trọng:** `pull` và `push` là action thường gặp trong token model; `delete`, `retag`, `admin` không phải action scope phổ quát mà mọi registry hỗ trợ y hệt. Một số registry cho phép người có `push` ghi đè tag trừ khi bật immutability; một số có action dành cho artifact signing, scan, replication hoặc project administration. Phải xây ma trận **trên capability/permission thật của sản phẩm đang dùng**.

### 6.2. Ma trận RBAC tham khảo

| Principal | Dev/orders-api | Staging/orders-api | Prod/orders-api | Registry policy |
|---|---|---|---|---|
| Developer project | Pull | Pull nếu được phân công | Pull nếu có nhu cầu hỗ trợ | Không |
| PR workflow không tin cậy | Không dùng production secret; output vào sandbox | Không | Không | Không |
| Trusted build CI | Pull/Push | Không theo mặc định | Không | Không |
| Test/evaluation CI | Pull | Pull vào candidate đã được duyệt | Không | Không |
| Promotion bot | Pull | Pull/Push theo quy trình | Push theo allowlist | Không |
| Production runtime | Không | Không | Pull | Không |
| Security scanner | Pull các repo cần đánh giá | Pull | Pull | Không |
| Artifact signer/SBOM publisher | Read/Write attachment theo chính sách | Theo scope | Ghi OCI artifacts khi được cho phép | Không |
| Retention operator | Chỉ xóa theo phạm vi/chấp thuận | Tương tự | Tách approval đặc biệt | Không hoặc phạm vi hẹp |
| Registry policy admin | Theo nhu cầu hỗ trợ đã audit | Theo nhu cầu | Theo nhu cầu | Có, identity riêng |

Bảng là **policy ví dụ**, không phải grant tự động. Nếu registry không hỗ trợ riêng quyền phát hành OCI referrer và tag, cần giảm độ tin cậy vào chung `push` bằng workflow isolation, immutability, signing trust và audit.

### 6.3. Áp dụng need-to-know cho quyền đọc

Nhiều nhóm chỉ tập trung chống push trái phép, nhưng **pull** cũng nhạy cảm:

- Private image có thể chứa mã nguồn compiled, proprietary binaries, dependency versions và metadata.
- Nếu trước đó lỡ đóng gói credential vào layer, pull có thể cho phép trích xuất — cần rotate secret và rebuild, không chỉ sửa RBAC.
- Scanner cần pull những repository thuộc phạm vi bảo mật được giao; không nhất thiết mọi nhân viên cần pull mọi artifact.
- Runtime chỉ cần những image thực tế được deploy, không cần toàn registry.

## 7. Thiết kế ranh giới repository, project và môi trường

### 7.1. Hai kiểu tổ chức phổ biến

~~~text
# Tổ chức theo project/environment path.
registry.example.invalid/team-a/dev/orders-api
registry.example.invalid/team-a/prod/orders-api
registry.example.invalid/team-b/prod/billing-api

# Hoặc tách registry/account/project theo trust tier.
dev-registry.example.invalid/team-a/orders-api
prod-registry.example.invalid/team-a/orders-api
~~~

Không có một naming convention áp dụng cho tất cả: cloud registry có thể dùng registry repository/resource cấp IAM riêng, trong khi Harbor/Artifactory/Distribution có model project/namespace khác. Điều quan trọng là **policy thực sự chặn cross-team và cross-environment**, không chỉ tên chứa `prod`.

### 7.2. Đừng xem prefix là ranh giới bảo mật nếu policy wildcard rộng

Một role cho `team-a/*` có thể bao gồm cả `team-a/prod/*`. Nếu role “CI builder” được push trên toàn prefix này, việc đặt tên prod ở thư mục con **không tạo bảo vệ**. Hãy thử quyền push bị từ chối ở prod bằng principal CI trong sandbox.

### 7.3. Cân nhắc tách registry/account cho production

Tách project/repository đủ khi backend IAM và operational governance thực sự hỗ trợ least privilege. Với nhóm có yêu cầu tuân thủ, môi trường multi-tenant hoặc rủi ro supply chain cao, có thể cần account/registry riêng cho production để giảm tác động của admin/token ở dev.

**Nhưng:** Dù tách registry, nếu cùng identity có quyền admin trên cả hai, trust boundary vẫn yếu. Cần tách credential, policy, release approval và audit.

### 7.4. Đặt ownership rõ

Mỗi repository cần metadata:

~~~yaml
# Catalog ví dụ, không phải API cấu hình của một registry cụ thể.
repository: registry.example.invalid/team-a/prod/orders-api
ownerTeam: orders-platform
environment: production
intendedUse: runtime
allowedPushPrincipals:
  - release-promoter-orders
allowedPullPrincipals:
  - runtime-orders-prod
  - scanner-prod-approved
tagImmutabilityRequired: true
deleteRequiresApproval: true
accessReviewCadence: quarterly
~~~

`allowedPushPrincipals` là **ý định policy**; phải map sang permission thực sự và kiểm thử, không coi catalog YAML tự enforce.

## 8. Nguyên tắc cấp quyền và thời hạn

### 8.1. Công thức tư duy

~~~text
Allowed = identity
          AND repository/resource
          AND action
          AND environment/workload context
          AND valid time/credential
          AND approved policy conditions
~~~

Một số registry chỉ enforce identity/repository/action, không có conditions theo branch, commit hoặc environment. Trong trường hợp đó phải dùng CI OIDC trust, job isolation, release approval và admission/signature verification bổ sung; **đừng ghi một điều kiện vào tài liệu policy rồi giả vờ registry kiểm tra**.

### 8.2. Không dùng một credential cho nhiều mục đích

| Principal | Scope đề xuất | Hạn dùng | Điểm cần kiểm thử |
|---|---|---|---|
| Developer cá nhân | Pull các repo được giao | Theo phiên đăng nhập/SSO | Không push/delete prod |
| CI build bot | Pull/Push đúng repo dev theo trusted workflow | Job-scoped/short-lived khi có thể | Không pull/push repo team khác |
| PR untrusted | Không nhận production credential | Chỉ sandbox job | Fork PR không thừa kế secret |
| Release bot | Pull source, push destination production allowlist | Approval-scoped, ngắn hạn | Không admin/delete |
| Runtime credential | Pull đúng repo image được deploy | Rotating/federated khi hỗ trợ | Không push/delete |
| Scanner | Pull repository trong scan scope | Ngắn hạn, giới hạn quota | Không ghi manifest hoặc sửa policy |
| Emergency operator | Quyền cần thiết cho recovery | Just-in-time + expiry | Audit, review, revoke sau xử lý |

**Cần thận trọng:** Một số lệnh push/copy cần cả quyền đọc nguồn và ghi đích. Không tự cấp `push` trên toàn registry để “lệnh chạy được”; xác định đúng API operations trước.

## 9. Phân tách CI build, ký và phát hành production

### 9.1. Vì sao developer/CI không nên push thẳng production?

CI build thực hiện package installation, code generation, test scripts và những thao tác phụ thuộc source repository. Trên pull request từ nguồn không tin cậy, các bước này có thể thực thi mã do contributor cung cấp. Nếu runner chứa `prod-push-token`, mã đó có thể đánh cắp token hoặc trực tiếp gọi registry API.

**Thiết kế an toàn hơn:** CI build chỉ ghi image vào repository **staging/dev có scope hạn chế**. Workflow promotion độc lập chạy sau khi scan, test, SBOM/provenance/signature và approval policy đạt; chỉ workflow promotion có quyền **ghi repository production**.

~~~mermaid
flowchart TD
    A["Source PR + checks"] --> B["Isolated build CI: push dev only"]
    B --> C["Digest A + SBOM + scan + provenance"]
    C --> G{"Release policy và approval"}
    G -->|"Reject"| X["No prod push"]
    G -->|"Approve"| P["Trusted promotion principal"]
    P --> Q["Read dev digest A"]
    Q --> R["Copy/promote to prod by digest"]
    R --> V["Verify destination digest, attachments, signature"]
    V --> D["Deployment pipeline: pull-only identity"]
~~~

### 9.2. Quyền cho từng workflow

| Workflow | Source repository | Destination repository | Scope cần |
|---|---|---|---|
| Untrusted PR test | Không cần private release artifacts trừ khi được sandbox | Ephemeral sandbox nếu có | Không nhận credential prod |
| Trusted main build | `dev/orders-api` | `dev/orders-api` | Read base/source cần thiết, push artifact dev |
| Container vulnerability scan | `dev/orders-api` và những repo in-scope | Không | Pull/read |
| SBOM/provenance generation | Artifact đang build | Artifact store/OCI attachment được phê duyệt | Read + write metadata theo khả năng registry |
| Promotion | `dev/orders-api` | `prod/orders-api` | Pull source, push dest; không delete/policy admin |
| Kubernetes production deploy | `prod/orders-api` | Không | Pull-only thông qua runtime/node identity |

### 9.3. Một workflow “có approval” nhưng dùng chung credential vẫn có rủi ro

Nếu build và promotion chạy trên cùng host/runner workspace có persistent credentials, approval step nằm cuối pipeline **không nhất thiết bảo vệ secret** khỏi script trong các bước trước. Cần tách execution identity, runner trust domain, network và thời điểm phát hành token:

1. Build không được cấp production token.
2. Xóa/mất hiệu lực quyền của job build khi build hoàn tất.
3. Tạo release job mới từ immutable artifact digest được phê duyệt.
4. Chỉ release job này lấy credential ngắn hạn có scope production.
5. Promotion verify digest/attestation và ghi audit.

## 10. Robot accounts, service principals và token ngắn hạn

### 10.1. Định danh riêng cho từng workload

Tránh dùng `root-registry` hoặc một tài khoản nhân sự làm CI bot. Đặt identity phản ánh chức năng:

~~~text
robot-orders-build-dev
robot-orders-promote-prod
robot-orders-prod-pull
robot-security-scanner-prod
robot-registry-retention
~~~

**Tên không tạo bảo mật**: phải gán role/policy thực, tách secret và xác minh phạm vi. Một robot account cấp quyền toàn organization vì tiện vẫn là quá quyền dù tên có `-dev`.

### 10.2. Ưu tiên token ngắn hạn và workload federation khi có

Một luồng được ưu tiên khi nền tảng hỗ trợ:

~~~mermaid
sequenceDiagram
    participant CI as Trusted release job
    participant ID as Identity provider
    participant EX as Registry/cloud token exchange
    participant REG as Production registry
    CI->>ID: Obtain job-bound OIDC identity token
    CI->>EX: Exchange identity token
    EX->>EX: Validate issuer, audience, subject, ref/environment
    EX-->>CI: Short-lived registry credential
    CI->>REG: Push allowlisted repo digest
    REG-->>CI: Authorized result + audit
~~~

**Điều kiện quan trọng:** Token exchange service phải xác minh `issuer`, `audience`, repository/workflow identity, trusted ref/environment và các claims cần thiết; không chấp nhận “bất kỳ OIDC token nào từ CI provider”. Registry có thể không hỗ trợ OIDC trực tiếp, cần IAM/service broker hoặc cloud integration.

### 10.3. Nếu bắt buộc dùng long-lived robot token

- Giới hạn đúng repository/actions và TTL ngắn nhất được hệ thống cho phép.
- Lưu trong secret manager/CI protected secret store, chỉ inject ở trusted job.
- Không dùng token chung cho build, scanner, release và production pull.
- Có owner, expiry/rotation schedule, last used audit và emergency revoke.
- Khi credential rotate, xác nhận mọi consumer đã đổi rồi thu hồi bản cũ.
- Không đưa credential vào build args, Dockerfile `ENV`, image layer hoặc artifact.

### 10.4. Rủi ro của token có quyền quá rộng

Một token `read/write/delete` mọi repo có thể:

- Exfiltrate proprietary images.
- Ghi đè mutable tags (nếu cho phép).
- Đẩy artifact độc hại, chèn vào deployment nếu policy yếu.
- Xóa manifest gây outage và làm mất rollback.
- Che giấu hành động vì audit chỉ thấy một bot chung.

Việc gắn “role admin cho dễ chạy” phải được xem như thay đổi risk posture nghiêm trọng, không phải sửa lỗi kỹ thuật nhỏ.

## 11. Docker CLI credentials và bảo vệ máy chạy

### 11.1. Đăng nhập bằng input an toàn hơn

Ví dụ trên runner Linux sandbox đã có token trong file secret **do CI cấp lúc chạy**, không echo ra log:

~~~bash
# Chỉ thực hiện trong CI/lab được cấp quyền.
# File token chỉ đọc và không được commit vào repository.
docker login registry.example.invalid \
  --username robot-orders-build-dev \
  --password-stdin < /run/secrets/registry-write-token
~~~

`--password-stdin` tránh truyền password trên command-line argument, nhưng **không tự đảm bảo token không bị lộ** qua nguồn file, runner, credential store hay CI logs. Cần runner isolation và credential cleanup.

### 11.2. Docker client credential store

Docker CLI sử dụng Docker configuration directory (thường `~/.docker` hoặc `DOCKER_CONFIG`). Tùy cấu hình, `config.json` có thể chứa `auth` dưới dạng Base64 — **Base64 không phải encryption**. Dùng credential helper/store được hệ điều hành và tổ chức hỗ trợ; không đưa `config.json` vào artifact, cache hoặc repository.

**Khuyến nghị vận hành:**

- Cô lập `DOCKER_CONFIG` theo job/identity, không dùng home directory CI dùng chung.
- Runner/container environment không được chia sẻ file credential giữa PR và release job.
- Token short-lived hạn chế thiệt hại nếu bị lấy cắp.
- Xóa/thu hồi credentials sau job; `docker logout` chỉ xóa credential ở client, không nhất thiết revoke token tại issuer.
- Giới hạn quyền filesystem và debug/exec vào runner.

### 11.3. Vì sao Docker socket cũng nguy hiểm?

Một CI job được quyền điều khiển Docker daemon qua socket host có thể có ảnh hưởng rất lớn tới host/runner; phân quyền registry đúng chưa đủ để bảo vệ khỏi việc job đọc file secrets trên runner hoặc lạm dụng các mount. Ưu tiên builder isolation, rootless/sandbox phù hợp và giới hạn socket access theo trust level.

### 11.4. Không log các header/credentials

Khi debug lỗi auth:

- Không in `Authorization: Bearer <token>` hoặc Basic credentials.
- Redact registry auth responses nếu chứa sensitive data.
- Không bật trace HTTP thô trong CI public logs.
- Không copy `docker login` output/config sang ticket.
- Thay bằng request ID, principal ID, repo name, action, status và thời điểm.

## 12. Kubernetes: imagePullSecrets và registry authorization

### 12.1. ServiceAccount và RBAC không tự cấp quyền registry

Kubernetes RBAC điều khiển **quyền truy cập Kubernetes API**. Registry pull permission là một hệ quyền **khác**. Khi Pod cần image private, kubelet/container runtime dùng thông tin xác thực phù hợp, có thể từ:

- `imagePullSecrets` trong Pod spec.
- `imagePullSecrets` gắn ServiceAccount được dùng bởi Pod.
- Kubelet credential provider hoặc tích hợp cloud/workload/node identity tùy platform.
- Cấu hình runtime/node được quản lý (cần đánh giá quyền và trust boundary).

Một Kubernetes ServiceAccount có quyền `get Pods` **không tự** được `pull` mọi repository private. Ngược lại, Pod có credential registry pull-only **không tự** có quyền gọi Kubernetes API.

### 12.2. Manifest Pod tham khảo (không chứa secret thật)

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api-lab
  namespace: demo
spec:
  serviceAccountName: orders-runtime
  imagePullSecrets:
    - name: orders-prod-registry-pull
  automountServiceAccountToken: false
  containers:
    - name: app
      image: registry.example.invalid/prod/orders-api@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
        readOnlyRootFilesystem: true
~~~

Manifest **chưa deploy được nguyên văn**: digest placeholder không hợp lệ, image/application configuration có thể thiếu. Secret `orders-prod-registry-pull` (thường type `kubernetes.io/dockerconfigjson` nếu dùng cơ chế này) phải được provision **trong cùng namespace** theo quyền đã duyệt. Không commit raw `.dockerconfigjson` credentials vào Git.

### 12.3. Namespace của pull secret

Pod chỉ tham chiếu `imagePullSecrets` từ namespace của nó theo cơ chế Kubernetes. Copy cùng một global admin pull secret vào mọi namespace làm tăng blast radius và khó rotation. Cần credential chỉ đọc **repository in-scope** theo workload/team và phân quyền namespace phù hợp.

### 12.4. Pull-only identity không nên push

Một kubelet chỉ cần lấy image production. Trong kiểm thử sandbox:

| Tình huống | Kỳ vọng |
|---|---|
| Kubelet/runtime pull `prod/orders-api` đã duyệt | Thành công |
| Cùng credential pull `prod/billing-api` ngoài scope | Bị từ chối (trừ khi policy thiết kế cho nhiều repo) |
| Cùng credential push `prod/orders-api` | Bị từ chối |
| Cùng credential delete image | Bị từ chối |
| Credential hết hạn hoặc bị revoke | Lần cần auth mới bị từ chối theo runtime/cache behavior |

**Không thử push/delete thật trong production**; dùng API permission inspector, token scope inspection hoặc repository giả sandbox dành riêng cho negative tests.

### 12.5. Lưu ý khi image đã có trong node cache

Pod có thể khởi động bằng image đã tồn tại trên node, tùy `imagePullPolicy` và runtime. Vì vậy một pull secret bị thu hồi **không chắc làm Pod đang chạy dừng ngay** và cũng không chắc một thử nghiệm trên node đã cache sẽ phản ánh pull authorization mới. Khi kiểm thử quyền pull:

1. Dùng image digest/test tag riêng và node/runner không cache trong sandbox.
2. Phân biệt hành vi `IfNotPresent`, `Always` và chính sách runtime/kubelet.
3. Kiểm tra kubelet events, registry access logs và identity thực sự được sử dụng.
4. Không xóa image cache của production nodes chỉ để chứng minh lỗi auth.

## 13. Chữ ký image, SBOM và OCI artifacts cũng cần quyền ghi phù hợp

### 13.1. Metadata bảo mật không xuất hiện miễn phí

Một release an toàn có thể gắn với image digest:

~~~text
prod/orders-api@sha256:<digest>
  ├── image manifest/index/layers
  ├── SBOM (SPDX/CycloneDX)
  ├── provenance attestation
  ├── signature
  └── vulnerability assessment reference
~~~

Khi lưu chữ ký, SBOM hoặc attestation như OCI artifact/referrer, publisher có thể cần quyền **ghi artifact** vào repository hoặc namespace liên quan. Một số registry không phân biệt “ghi referrer” với “ghi image manifest/tag” ở mức permission; signer cần `push` rộng hơn kỳ vọng nếu kiến trúc không tách.

### 13.2. Nếu registry không hỗ trợ quyền riêng cho referrers

Giải pháp giảm rủi ro:

- Tách signer khỏi CI build và chỉ chạy sau policy approval.
- Dùng token ngắn hạn, chỉ một repository release.
- Dùng tag immutability/retention hoặc cơ chế bảo vệ manifest nếu sản phẩm hỗ trợ.
- Lưu audit và verify subject digest/attachment.
- Đặt image policy/admission chỉ tin signer identity được duyệt.
- Nếu khả thi, tách artifact/signature storage theo cơ chế registry có hỗ trợ.

**Không khẳng định mọi registry đều có một quyền `push-sbom-only`.** Đây là chức năng tùy vendor.

### 13.3. Chữ ký không thay thế quyền repository

Một image được ký đúng vẫn có thể chứa CVE hoặc được ký bởi identity sai do trust policy rộng. Ngược lại, một người có quyền push không tự được tin để tạo release. Kết hợp:

1. Least-privilege registry write identity.
2. Builder provenance và SBOM/scan.
3. Signer identity được policy tin, chữ ký trên đúng subject digest.
4. Admission verification khi deploy.
5. Runtime inventory và monitoring sau phát hành.

## 14. Cross-repository blob mount, image copy và promotion

### 14.1. Vì sao copy image có thể yêu cầu hai scope?

Registry API có khả năng **cross-repository blob mount** ở một số triển khai để dùng lại layer blob thay vì upload trùng. Một operation kiểu này có thể cần **pull trên source repository và push trên destination repository**. Nếu không đủ quyền hoặc registry không hỗ trợ mount, client có thể fallback sang upload lại blobs khi có dữ liệu và quyền hợp lệ.

**Không giải quyết lỗi bằng `registry:*:pull,push`.** Xác định source/destination và action cần thiết, rồi cấp quyền có giới hạn cho promotion principal.

### 14.2. Promotion actor theo digest

~~~text
Source:      dev/orders-api@sha256:<digest-A>
Destination: prod/orders-api:<approved-release-tag>
Principal:   robot-orders-promote-prod
Allow:       dev/orders-api:pull
             prod/orders-api:push (và pull nếu công cụ cần)
Deny:        prod/billing-api:push
             prod/orders-api:delete/admin
Evidence:    approval, source digest, target digest, signatures, logs
~~~

Sử dụng công cụ OCI copy/promotion được phê duyệt, kiểm tra digest đích và mọi attestation/signature cần thiết đã tồn tại hoặc được tái phát hành đúng subject. Khi media type/compression/manifest thay đổi làm digest đích khác, **không tự sao chép kết luận signature cũ sang digest mới**.

### 14.3. Quyền push có thể gián tiếp cho phép overwrite tag

Trên nhiều registry, nếu một principal có quyền ghi manifest theo tag và không bật immutability, nó có thể thay nội dung mà tag `stable` trỏ tới. Vì thế tách dev/prod chỉ là một lớp; tại prod cần:

- Immutable/release tags hoặc bảo vệ overwrite theo sản phẩm.
- Digest pinning cho workloads.
- Signatures/provenance và admission trust policy.
- Audit mọi push/tag mutation.
- Promotion actor và approval độc lập.

Không nên coi một tag là bằng chứng bất biến rằng image chưa đổi.

## 15. Provider-specific RBAC và IAM: tránh sao chép chính sách sai mô hình

| Nền tảng/mẫu | Đơn vị phân quyền thường gặp | Điều cần kiểm tra |
|---|---|---|
| Docker Distribution token auth | Resource scope và actions `repository:name:pull,push` | Token issuer, realm, policy backend, read/write scopes |
| Harbor | Project/role, robot account permissions | Private project, repository scope, push/pull, tag immutability và delete privilege |
| Amazon ECR | IAM/resource policies và ECR actions | Repo ARN, auth token flow, permissions cho pull/push, cross-account |
| Google Artifact Registry | IAM roles trên repository/project | Repository-level reader/writer/owner và service identity |
| Azure Container Registry | Registry roles và repo-scope/ABAC theo mode | Role assignment scope, repository conditions, token scope maps nếu dùng |
| GitHub Container Registry | Package/repository/org visibility và permissions | Package read/write/delete, inheritance, workflow token scopes |
| Artifactory/Nexus/khác | Repository/project permission targets/roles | Pull/deploy/write/delete/overwrite và virtual/remote repositories |

**Đây là bảng định hướng, không phải tài liệu cấu hình hiện hành cho từng vendor.** Permission names, default role inheritance, hỗ trợ fine-grained scopes và API có thể đổi. Trước khi cấp quyền phải kiểm tra phiên bản, tài liệu chính thức và thử negative tests trên sản phẩm đang vận hành.

### 15.1. Trường hợp ECR cần hiểu hai tầng

Trong Amazon ECR Private, operation lấy registry authorization token (`ecr:GetAuthorizationToken`) có đặc điểm IAM riêng so với các API pull/push trên repository; không thể dùng mỗi việc “đã lấy được auth token” để kết luận principal có quyền push mọi repository. Các hành động với image/repository vẫn được IAM/resource policies kiểm tra.

Vì vậy khi debug:

1. Xác minh principal/token issuance.
2. Xác minh action cần cho pull/push cụ thể.
3. Kiểm tra repository ARN, account, region và cross-account policies.
4. Không cấp `ecr:*` trên `*` để khắc phục một lỗi pull đơn lẻ.

### 15.2. Harbor project membership và robot identities

Một project có thể chứa nhiều repository; gán robot quyền trên toàn project có thể rộng hơn nhu cầu một ứng dụng. Xem xét quyền ở cấp project/repository có được version Harbor triển khai hỗ trợ không; nếu không, tách project hoặc dùng workflow bảo vệ phù hợp. Khi tag immutability policy được bật, thử cả push tag mới và overwrite tag cũ trên sandbox.

### 15.3. Cloud IAM admin không phải runtime identity

Một platform operator có IAM role quản trị project/account không nên dùng chính role đó làm kubelet image pull hoặc CI build credential. Thực hành least privilege yêu cầu identity riêng cho machine consumers và quyền quản trị không xuất hiện trong application pipeline.

## 16. Quyền delete, retention, immutability và recovery

### 16.1. Delete là quyền có tác động lớn

Xóa tag, manifest hoặc OCI artifact có thể làm image không pull được, khiến rollback fail và mất forensic evidence. Ngữ nghĩa xóa khác nhau theo registry: có sản phẩm đánh dấu artifact, có GC thu hồi blobs sau đó, có retention/immutability protection.

**Nguyên tắc:** Developer và CI bình thường không cần delete production. Đặt retention operation dưới identity riêng, scoped theo repository, có approval và dry-run/report khi nền tảng hỗ trợ.

### 16.2. Tag immutability và content-addressing

OCI digest đại diện bytes của artifact; thay tag reference có thể đổi digest mà không thay tên tag. Tag immutability giảm nguy cơ ghi đè reference đã được duyệt. Tuy nhiên nó không tự:

- Ngăn xóa manifest nếu delete permission/policy vẫn cho phép.
- Chứng minh image không có lỗ hổng.
- Bảo vệ quyền đọc registry.
- Bảo đảm mọi workload đã pin digest.

### 16.3. Quarantine thay vì xóa ngay

Khi image bị nghi ngờ độc hại:

1. Chặn **new promotions/deployments** theo policy.
2. Gắn trạng thái quarantined và thông báo owner.
3. Lập danh sách workload đang chạy.
4. Bảo toàn manifest, digest, logs, signatures/SBOM/provenance theo incident policy.
5. Quyết định xóa/retire sau khi đã giảm tác động và có bằng chứng.

Không dùng quyền registry delete để tự động “chữa” tất cả CVE; đó không phải cách cập nhật các workload đang chạy và có thể phá rollback/forensics.

## 17. Audit và rà soát quyền repository

### 17.1. Những sự kiện cần ghi

Một registry có quản trị tốt cần audit các operation quan trọng:

| Event | Nên ghi | Câu hỏi điều tra |
|---|---|---|
| Login/token issuance | Principal, audience, thời điểm, TTL, result | Identity nào đã được cấp token? |
| Pull manifest/layers | Repository, tag/digest, principal, source context | Ai lấy private image và lúc nào? |
| Push manifest/layers | Repository, target tag/digest, actor, workflow/build ID | Artifact xuất phát từ workflow nào? |
| Tag overwrite | Tag, digest trước/sau, principal, approval | Ai chuyển tag production sang bytes khác? |
| Delete/retention/GC | Repository, artifact ID, operator, policy, approval | Có mất rollback/forensics không? |
| Role binding/membership | Principal, role cũ/mới, scope, approver | Ai mở rộng quyền, vì sao? |
| Robot create/revoke/rotate | Owner, scope, expiry, rotation event | Token cũ còn khả dụng không? |
| Registry visibility change | Private/public trước/sau | Repository có bị công khai trái phép? |
| Signature/SBOM push | Subject digest, signer/publisher identity, artifact | Ai phát metadata bảo mật? |
| Authentication failures | Principal khi biết, repo, action, status, request ID | Có quét dò quyền hoặc token bị lộ? |

**Không ghi** raw bearer tokens, client secrets, registry password hoặc full Docker config. Trong log có thể lưu token identifier/hash một chiều được thiết kế an toàn (không hash token yếu/entropy thấp), chứ không lưu nội dung credential.

### 17.2. Gắn hoạt động máy với workflow/source

Một robot principal `release-prod` chung cho toàn doanh nghiệp khó phân biệt ai đã push. Khi cần audit:

~~~text
principal       = robot-orders-promote-prod
repository      = prod/orders-api
operation       = manifest-push
target_tag      = 2.4.1
target_digest   = sha256:<target-digest>
ci_workflow     = release-approved
ci_run_id       = <run-id>
source_commit   = <commit-sha>
approval_id     = <change-ticket>
timestamp       = <RFC3339>
request_id      = <registry-request-id>
~~~

Đây là **schema audit nội bộ**, không phải output mặc định của mọi registry. Nếu registry chỉ ghi principal, liên kết với CI/CD run log/provenance và token issuance audit đã xác thực.

### 17.3. Rà soát quyền có lịch và theo sự kiện

Rà soát khi:

1. Có người rời nhóm, chuyển vai trò hoặc bị thu hồi SSO access.
2. Một repository chuyển từ dev sang production.
3. Workflow/robot token được tạo mới hoặc đổi phạm vi.
4. Project bị archive/retire.
5. CI/provider đổi cấu trúc OIDC subject/environment conditions.
6. Có cảnh báo push/delete/tag mutation ngoài giờ hoặc ngoài workflow.
7. Đến chu kỳ access review đã duyệt (ví dụ hàng quý).

Đầu ra access review nên có `principal, resource, actions, owner, business justification, last use, TTL, reviewer, decision`. Quyền không còn dùng thì revoke, không giữ “để phòng khi cần”.

### 17.4. Phát hiện policy drift

Trạng thái thực trong registry có thể khác desired policy ở catalog/IaC do thay đổi thủ công. Một job chỉ đọc nên so:

~~~text
Desired: robot-orders-build-dev -> dev/orders-api:push
Actual:  robot-orders-build-dev -> dev/*:push AND prod/*:pull
Drift:   extra write scope on dev/*; unexpected prod read
Action:  alert, owner review, least-privilege correction
~~~

Trước khi tự động thu hồi, cần đánh giá tác động tới workload hiện hữu và quy trình rollback, đặc biệt với managed registry có inheritance phức tạp.

## 18. Policy as Code: thể hiện ý định rõ nhưng phải kiểm thử enforcement

### 18.1. Ví dụ policy biểu diễn bằng YAML

~~~yaml
# Mô hình chính sách minh họa. KHÔNG phải manifest của AWS/Harbor/ACR/Kubernetes.
policies:
  - principal: robot-orders-build-dev
    resources:
      - repository: team-a/dev/orders-api
        actions: [pull, push]
    denied:
      - repository: team-a/prod/orders-api
        actions: [push, delete, admin]
  - principal: robot-orders-promote-prod
    resources:
      - repository: team-a/dev/orders-api
        actions: [pull]
      - repository: team-a/prod/orders-api
        actions: [pull, push]
    conditions:
      workflow: approved-release
      shortLivedCredential: true
  - principal: orders-prod-runtime
    resources:
      - repository: team-a/prod/orders-api
        actions: [pull]
    denied:
      - repository: team-a/prod/orders-api
        actions: [push, delete, admin]
~~~

`denied` và `conditions` trong ví dụ là **ý định**, không tự trở thành rules enforce được. Một số registry hỗ trợ deny policy, một số không; có thể phải cấu hình grant tối thiểu, chia registry/project hoặc sử dụng identity broker để thực hiện điều kiện workflow.

### 18.2. Default deny và explicit grants

Một mô hình access hữu ích:

1. **Không có grant** → mặc định không thể đọc/ghi private repository.
2. Grant theo **named principal/group** rõ ràng, không dùng org-wide anonymous write.
3. Scope nhỏ nhất mà registry thực sự hỗ trợ.
4. Không dùng wildcard khi chỉ cần một repo.
5. TTL/expiry và owner cho machine credentials.
6. Thử deny trước khi coi config đúng.

**Không hiểu sai default deny:** Một số hệ thống có implicit inheritance như project member, registry-wide role hoặc org permission. Nếu grant ở cấp cao override ý định cấp thấp, rule per-repo nhìn có vẻ chặt nhưng không hiệu lực.

### 18.3. Soạn policy theo capabilities thật

Ví dụ nếu một registry không hỗ trợ role riêng `push_new_tag_only` và `overwrite_existing_tag`, hãy kết hợp:

- Scope push chỉ repo cần thiết.
- Immutable release tags.
- Signer/admission trust policy.
- Promotion approval và job isolation.
- Audit & alert overwrite attempts.

**Đừng hứa** một deny action mà backend không kiểm tra.

### 18.4. Đánh giá hiệu lực trước khi áp production

Chạy trên environment thử nghiệm:

~~~text
Principal P, Repo R, Action A, Expected Allow/Deny, Observed, Evidence
robot-build-dev, dev/orders-api, pull,  Allow, <result>, <request-id>
robot-build-dev, dev/orders-api, push,  Allow, <result>, <request-id>
robot-build-dev, prod/orders-api, push, Deny,  <result>, <request-id>
runtime-prod,   prod/orders-api, pull, Allow, <result>, <request-id>
runtime-prod,   prod/orders-api, push, Deny,  <result>, <request-id>
scanner-prod,   prod/orders-api, pull, Allow, <result>, <request-id>
scanner-prod,   prod/orders-api, delete,Deny,  <result>, <request-id>
~~~

Không chỉ kiểm thử “được phép”; ít nhất một test bị từ chối trên **repository khác team/môi trường** mới chứng minh không bị overgrant.

## 19. Diễn giải lỗi 401, 403, 404 và 429

### 19.1. Cách đọc trong luồng registry

| HTTP status/triệu chứng | Khả năng | Kiểm tra phù hợp |
|---|---|---|
| `401 Unauthorized` lần đầu kèm Bearer challenge | Bắt đầu auth token flow bình thường | Client có lấy token đúng realm/service/scope? |
| `401 Unauthorized` sau đã gửi token | Credential/token không hợp lệ, hết hạn, sai audience/issuer hoặc challenge mismatch | Token issuance, clock, key rotation, TLS, client config |
| `403 Forbidden` | Principal xác thực nhưng không đủ quyền cho action/repository | Effective grants, resource path, inherited roles |
| `404 Not Found` | Repo/tag/digest không tồn tại **hoặc** server che thông tin resource | Xác minh name/digest bằng account được ủy quyền; tránh đoán |
| `429 Too Many Requests` | Registry/proxy rate limit | Backoff, quotas, client concurrency, không coi là auth deny |
| `5xx/timeout` | Registry, token service, proxy, storage hoặc mạng | Service health, request ID, retry có giới hạn |
| `ImagePullBackOff` | Kubelet pull thất bại nhiều lần; nguyên nhân có thể do auth, DNS, registry, tag, rate limit | Pod events, image ref, Secret/credential provider, registry logs |

### 19.2. Đăng nhập được nhưng push lỗi

Quy trình debug:

1. Xác minh chính xác registry hostname và repository name.
2. Ghi principal/robot identity đang dùng, tránh account cá nhân trên máy.
3. Đọc effective grants cho repo **đích**.
4. Kiểm tra token `service/audience/scope` và expiry.
5. Xem tag immutability hoặc protected tag policy.
6. Nếu image copy, kiểm tra pull source và push destination.
7. Xem request ID/audit event để biết action bị từ chối.
8. Chỉ cấp permission cần thiết, sau đó kiểm thử negative operations vẫn bị từ chối.

**Anti-pattern:** Thấy `403` thì cho `admin` toàn registry “để kiểm tra nhanh”. Nếu dùng break-glass, phải có identity riêng, approval, TTL, audit và revoke.

### 19.3. Debug mà không leak token

Một thử nghiệm chỉ đọc:

~~~bash
# Endpoint /v2/ có thể trả 401 kèm auth challenge — không kết luận ngay là lỗi.
# Không gắn Authorization header thủ công trong shared shell history/log.
curl -sSI https://registry.example.invalid/v2/
~~~

**Lưu ý:** Lệnh `curl` không thay `docker login` và không chứng minh quyền pull một private repo. Trong lab, hãy đọc `WWW-Authenticate`, sau đó dùng client đã đăng nhập bằng tài khoản thử để chạy một pull cụ thể với token scope giới hạn.

### 19.4. Tag immutability có thể gây lỗi riêng

Principal có push permission nhưng bị từ chối ghi đè tag đã tồn tại theo immutability policy. Đây **có thể là bảo vệ đúng**, không phải lỗi RBAC. Cần dùng release tag mới/digest mới theo quy trình thay vì tắt policy production.

## 20. Mối quan hệ với NetworkPolicy, TLS và registry replication

### 20.1. Network reachability không đồng nghĩa authorization

Một Kubernetes NetworkPolicy hoặc firewall cho Pod tới `registry.example.invalid:443` chỉ kiểm soát **đường mạng**. Nó không cấp `pull`. Ngược lại, token `pull` hợp lệ cũng không vượt qua network deny. Cả hai phải hoạt động đồng thời.

### 20.2. TLS chuẩn là điều kiện cơ bản

- Dùng HTTPS với xác thực certificate/hostname đáng tin.
- Quản lý CA roots và certificate rotation an toàn.
- Không đặt permanent `insecure-registry`/`--insecure` để che lỗi TLS.
- Token service và registry endpoint có thể khác hostname; kiểm tra cả hai.
- Nếu có proxy TLS termination, bảo vệ mạng downstream, không làm rò Authorization header.

### 20.3. Replication credential thường bị cấp quá rộng

Registry-to-registry replication đôi khi được cấu hình bằng global admin account vì phải copy nhiều image. Hãy:

1. Chỉ định source/destination repo allowlist.
2. Dùng source `pull` và destination `push` theo policy.
3. Ghi artifact digest mapping và content/metadata verification.
4. Bảo vệ replication token riêng, giới hạn TTL/region nếu hỗ trợ.
5. Kiểm tra tag immutability, retry và deletion semantics.

Quyền replication không nên tự kéo theo quyền thay registry membership, delete toàn project hoặc public visibility.

### 20.4. Caching/proxies có thể che thay đổi quyền

Image đã được pull/cached vẫn có thể tồn tại ở node hoặc proxy sau khi credential bị revoke. Việc revoke không tự thu hồi bytes đã được copy. Cần phân biệt **cắt quyền truy cập cho lần pull mới** với **thu hồi image đã phân phối và workloads đang chạy**.

## 21. Runbook cấp quyền, chỉnh quyền và thu hồi

### 21.1. Yêu cầu quyền phải đủ dữ kiện

~~~text
Requester/team:       <owner>
Principal type:       human | robot | CI workload | runtime
Identity:             <exact principal>
Registry/resource:    <registry/project/repository>
Actions:              pull | push | delete | policy-admin
Environment:          dev | staging | prod
Business purpose:     <why needed>
Credential TTL:       <expiry>
Trust conditions:     <approved workflow/subject/ref if supported>
Approver:             <owner + security/release as required>
Test plan:            <allowed and denied cases>
Review date:          <date>
~~~

Đây là request template; không nhúng password/token vào hồ sơ.

### 21.2. Quy trình cấp mới

1. Xác định owner repository và phạm vi hành động tối thiểu.
2. Xem có identity đã tồn tại phù hợp không; tránh tạo bot thừa.
3. Ưu tiên SSO/OIDC short-lived credentials; nếu token tĩnh, cấp TTL và lưu bí mật.
4. Áp policy trong registry/IAM theo approval.
5. Kiểm thử **allow** trên repo được phép và **deny** trên repo khác/quyền nhạy cảm.
6. Ghi result và request IDs, principal, approver, expiry vào catalog.
7. Bật audit/alerts và lịch access review.

### 21.3. Quy trình mở rộng scope

Nếu CI cần đọc thêm base image, cấp `pull` repo base, **không tự nâng principal lên push toàn project**. Khi cần phát hành production, tách promotion actor thay vì mở rộng build credential. Mọi thay đổi scope phải được review như một security change và thử negative cases lại.

### 21.4. Quy trình revoke/rotate

1. Xác định các consumer đang dùng credential.
2. Tạo credential mới cùng phạm vi (hoặc phạm vi hẹp hơn) nếu rotation thường kỳ.
3. Cập nhật consumers theo lifecycle có kiểm soát.
4. Kiểm tra pull/push được phép với credential mới.
5. Thu hồi credential cũ tại issuer/registry, không chỉ `docker logout`.
6. Xác minh token cũ **không thể tạo phiên truy cập mới** sau thời điểm revoke theo semantics hệ thống.
7. Giám sát lỗi auth, thất bại pull ở node mới và audit sau rotation.

**Cần phân biệt:** Một Bearer token đã phát hành có thể còn hiệu lực đến `exp` nếu verifier chấp nhận token offline và không có cơ chế revocation. Khi cần thu hồi khẩn cấp, đánh giá TTL, rotating signing keys, registry/token service policy và tác động tới toàn khách hàng; không hứa revoke instant nếu sản phẩm không hỗ trợ.

## 22. Ứng phó khi registry credential hoặc quyền bị lạm dụng

### 22.1. Tình huống giả định

Security phát hiện token `robot-orders-build-dev` đã bị in vào CI log công khai trong khi account có quyền `push` cả `dev/orders-api` và `prod/orders-api`. Audit thấy một manifest push vào tag `prod/orders-api:stable` ngoài cửa sổ release.

**Kế hoạch incident:**

1. **Xác định scope:** Token/identity, repositories, actions, TTL, người có thể xem logs, thời gian lộ.
2. **Contain:** Thu hồi/disable credential và đóng đường CI tiết lộ; không xóa bằng chứng audit.
3. **Integrity investigation:** So manifest/index/tag digest trước/sau, signatures, provenance, registry push events và release approvals.
4. **Blast radius:** Tìm digests đã pull/deploy, Pod imageIDs, clusters, rollback artifacts và OCI referrers.
5. **Mitigation:** Chặn further promotion, quarantine artifact nghi vấn, canary/rollback image đã xác minh theo phê duyệt.
6. **Restore:** Phát hành digest được tin, verify signatures/SBOM/scan, rollout và kiểm tra workloads thực.
7. **Rotate/reduce:** Tạo robot mới chỉ `dev/orders-api:pull,push`; promotion actor độc lập.
8. **Audit & postmortem:** Tìm mọi bản sao token, kiểm tra log/report access, cập nhật policy/tags, test negative permission.

### 22.2. Thu hồi token không đủ để sửa image đã bị thay

Ngay cả khi credential không còn dùng được, một manifest/tag giả đã push vẫn có thể tồn tại và có workloads đang chạy bytes ấy. Phải đối chiếu **artifact integrity** bằng digests/signatures/provenance, xử lý image độc hại và cập nhật deployment. **Không xóa toàn bộ repository** nếu điều đó phá forensic evidence hoặc làm downtime ngoài dự kiến.

### 22.3. Thu thập bằng chứng an toàn

Lưu request IDs, registry audit, token issuance ID, CI run/commit, digest trước/sau, manifests/attestations, Pod imageID và timeline. Không dán raw token, `config.json`, cloud key hay private signing key trong ticket. Nếu cần giữ credential làm chứng cứ, dùng kho pháp chứng được phân quyền và playbook phê duyệt.

## 23. Tình huống ra quyết định: least privilege có đánh đổi

### 23.1. Scanner cần pull nhiều repo

Security scanner có thể cần đọc rộng để thực hiện vulnerability/SBOM assessment. Thay vì cấp một token `admin`:

- Chia scan identities theo environment/tenant nếu có thể.
- Chỉ cấp read/pull, không push/delete/policy changes.
- Đặt access thông qua repository allowlist hoặc project-level scopes được duyệt.
- Giới hạn rate/retention của scanner results và quyền xem SBOM nhạy cảm.
- Lưu owner và audit pull behavior.

**Pull rộng có rủi ro exfiltration**, nhưng không đồng nghĩa scanner cần push để tạo report. Có thể đẩy report vào artifact store riêng với write permission không thuộc registry được quét.

### 23.2. App cần nhiều image từ nhiều repository

Một Pod có app, init container và sidecar. Từng image có repository identity khác nhau. Nếu một credential có `pull` quá rộng thì dễ triển khai nhưng làm tăng blast radius. Các phương án:

- Phát hành image có liên quan vào những repository allowlisted mà cùng workload identity được phép pull.
- Dùng nhiều imagePullSecrets nếu cần và quản lý scope/rotation.
- Dùng kubelet credential provider theo cơ chế cloud phù hợp, mỗi identity có giới hạn.
- Không cấp `push` chỉ vì Pod có nhiều containers.

**Lưu ý:** Trong Pod, `imagePullSecrets` nằm ở Pod scope, không phải gán độc lập cho từng container; cần đánh giá ai có thể sửa Pod và lợi dụng pull credentials, thiết kế namespace/workload isolation.

### 23.3. Hai repo cần chia sẻ layer

CI copy image từ dev sang prod. Client báo lỗi cross-repository blob mount. Điều tra:

1. Token có pull source không?
2. Token có push destination không?
3. Registry có hỗ trợ cross-repo mount và quy tắc từ chối/fallback không?
4. Có policy bất biến/tag protection chặn ghi target?
5. Tại sao client cần operation đó? Có thể copy bằng cơ chế được hỗ trợ với digest verification không?

Không giải bằng quyền `delete`, `admin` hoặc wildcard trên toàn registry.

### 23.4. Hệ thống không hỗ trợ per-repository granularity

Nếu registry chỉ hỗ trợ role cấp project/account quá rộng, **đừng ghi nhận trạng thái giả là per-repository least privilege**. Cân nhắc:

- Tách project/registry/account theo trust domain.
- Dùng token broker có cấp scope được backend enforce.
- Dùng promotion gateway có allowlist và signature verification.
- Hạn chế caller identities, TTL, network và approval.
- Ghi residual risk và roadmap đổi nền tảng khi cần.

Một biện pháp ở tầng application/pipeline không thay thế hoàn toàn authorization của registry; phải có threat model rõ.

## 24. Thiết kế kiểm thử phân quyền có bằng chứng

### 24.1. Kết hợp positive và negative tests

Một bộ kiểm thử tối thiểu:

~~~text
Given principal = ci-orders-dev
  When pull dev/orders-api          Then ALLOW
  When push dev/orders-api          Then ALLOW
  When pull prod/orders-api         Then DENY (nếu không cần)
  When push prod/orders-api         Then DENY
  When delete dev/orders-api        Then DENY
  When change repository policy     Then DENY

Given principal = runtime-orders-prod
  When pull prod/orders-api         Then ALLOW
  When push prod/orders-api         Then DENY
  When read team-b/billing-api      Then DENY
  When delete prod/orders-api       Then DENY
~~~

**Chỉ chạy against sandbox test repository** và có principal thử nghiệm. Đối với `delete`, nếu không có API dry-run/analyzer đáng tin, dùng policy inspection hoặc test artifact disposable do lab tạo; tuyệt đối không xóa production artifact.

### 24.2. Cần thử những ranh giới nào?

| Trục | Allowed case | Denied case |
|---|---|---|
| Repo | `team-a/dev/orders-api` | `team-b/prod/billing-api` |
| Environment | CI dev repo push | CI prod repo push |
| Action | Runtime pull | Runtime push/delete |
| Time | Credential trước expiry | Token hết hạn |
| Workflow | Approved release | Untrusted PR job |
| Tag policy | Push release tag mới | Overwrite immutable tag |
| Registry instance | Authorized target registry | Other tenant/account registry |
| Admin | Read metadata khi được phép | Modify project roles/visibility |

### 24.3. Test quyền pull trên môi trường có cache

Không kết luận một credential pull hợp lệ chỉ vì Pod đã start với `imagePullPolicy: IfNotPresent` và image có trên node. Dùng sandbox node/runner không cache, một image test digest mới và registry audit để thấy pull request thực sự qua auth. Không xóa node cache ở production.

### 24.4. Bằng chứng kiểm thử

~~~yaml
# Test report schema minh họa, không dùng để apply.
testId: registry-rbac-2026-12-lab
principal: ci-orders-dev
resource: registry.example.invalid/team-a/prod/orders-api
action: push
expected: DENY
observed: DENY
httpStatus: 403
requestId: "<sanitized-registry-request-id>"
policyVersion: "<policy-revision>"
testEnvironment: sandbox
evidenceUri: "<access-controlled-evidence>"
~~~

`httpStatus: 403` là ví dụ: server có thể trả `401`, `403` hoặc `404` tùy implement; kiểm thử phải xác nhận **hành động không thành công** và policy enforcement, không chỉ so status cố định. Ghi scope, thời điểm và policy version để có thể kiểm toán.

## 25. Bài thực hành có hướng dẫn

**Quy tắc an toàn chung:** Dùng tên/credential giả hoặc sandbox registry với repository disposable. Không thử push, retag, delete, thay project visibility hay role grants của production. Không in bearer token, `config.json`, cloud IAM credentials, Kubernetes `.dockerconfigjson` vào terminal/chat/ticket. Khi không có lab, thực hiện bằng bảng quyết định, sơ đồ hoặc policy pseudocode.

### Lab A — Xây ma trận least privilege cho ba môi trường

Đội có repositories:

~~~text
team-a/dev/orders-api
team-a/staging/orders-api
team-a/prod/orders-api
team-b/prod/billing-api
~~~

Principals: `developer-orders`, `ci-orders-dev`, `release-orders-prod`, `runtime-orders-prod`, `scanner-prod`.

**Nhiệm vụ:**

1. Xác định mỗi principal cần quyền pull/push/delete/admin ở repo nào.
2. Viết **ít nhất hai denial tests** cho từng machine identity.
3. Nếu `release-orders-prod` cần copy từ dev sang prod, thêm quyền nguồn/đích nào?
4. Phân tích vì sao không nên cấp `team-a/*:pull,push` cho mọi principal của team.

**Đáp án định hướng:**

| Principal | Quyền được cấp trong lab | Một quyền phải bị từ chối |
|---|---|---|
| `developer-orders` | Pull dev; pull staging nếu có nhu cầu | Push prod |
| `ci-orders-dev` | Pull/Push dev orders-api | Push staging/prod |
| `release-orders-prod` | Pull dev và Push prod orders-api, pull prod nếu công cụ cần | Delete prod, Push billing-api |
| `runtime-orders-prod` | Pull prod orders-api | Push/delete prod |
| `scanner-prod` | Pull những repo production trong scan scope | Push/delete bất kỳ repo |

CI build, release và runtime không dùng chung credential. Cụ thể một role project-level quá rộng phải được thay bằng repo scope hoặc tách project.

### Lab B — Đọc Bearer challenge và phân biệt 401/403

Cho response giả:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="https://auth.example.invalid/token",service="registry.example.invalid",scope="repository:team-a/prod/orders-api:pull"
~~~

**Câu hỏi:**

1. Lần `401` này có chắc là credential sai không?
2. `realm`, `service`, `scope` nói gì?
3. Nếu principal chỉ được pull, đổi request scope thành `pull,push` có làm được push không?
4. Tại sao token phải được xác minh signature, audience và expiry?
5. Nếu request push sau token exchange bị từ chối, nên điều tra thông tin gì?

**Đáp án:** 401 có thể là Bearer challenge bình thường. `realm` là token endpoint, `service` chỉ audience/registry, `scope` là repository/action cần. Client không tự nâng quyền bằng cách xin scope; server chỉ cấp scope được phép và registry enforce. Phải kiểm tra effective grants, token/service, tag immutability, request ID mà không log raw token.

### Lab C — Test allowed và denied bằng ma trận

Một QA sandbox có hai repo `lab/orders-api` và `lab/billing-api`. Robot `lab-orders-pull` chỉ có pull `lab/orders-api`.

**Nhiệm vụ:** Thiết kế test plan với kết quả:

~~~text
pull lab/orders-api     -> ALLOW
pull lab/billing-api    -> DENY
push lab/orders-api     -> DENY
delete lab/orders-api   -> DENY
change lab project role -> DENY
~~~

Không phải mọi phép thử nên chạy destructive: đọc policy hoặc kiểm tra permission inspector cho delete/admin nếu không có sandbox artifact có thể xóa. Với pull, dùng image test chưa cache để chắc request thật đến registry.

**Đáp án định hướng:** Đăng nhập thành công không đủ. Test phải giữ principal/repo/action chính xác, ghi request ID/identity/expected/observed và điều tra bất kỳ quyền dư nào.

### Lab D — Tách CI build khỏi production promotion

Pipeline cũ:

~~~text
PR push -> CI runner có TOKEN_REGISTRY_ADMIN -> build -> test -> push :stable vào prod
~~~

**Nhiệm vụ:**

1. Chỉ ra ít nhất bốn rủi ro.
2. Vẽ pipeline mới dùng dev-only build robot và approval-scoped promotion.
3. Đặt bước SBOM, vulnerability scan, signing/provenance ở đâu?
4. Nếu build và release chạy chung runner có cache token prod, còn rủi ro gì?

**Gợi ý:** PR scripts độc hại có thể exfiltrate token, tag mutable có thể bị thay, admin quyền quá rộng, audit bot chung khó truy vết. Pipeline mới dùng trusted artifact digest, identity isolation, release approval, short-lived prod push grant và verification sau copy. **Không inject prod secrets vào untrusted PR job.**

### Lab E — Kubernetes imagePullSecrets và cache

Pod trong namespace `demo`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-lab
  namespace: demo
spec:
  serviceAccountName: orders-runtime
  imagePullSecrets:
    - name: orders-prod-registry-pull
  containers:
    - name: app
      image: registry.example.invalid/prod/orders-api@sha256:REPLACE_WITH_REAL_DIGEST
~~~

**Câu hỏi:**

1. `orders-prod-registry-pull` phải thuộc namespace nào?
2. Ai dùng credential để pull image?
3. Kubernetes RBAC grant `get Pods` có tự cho phép pull repository không?
4. Vì sao Pod start thành công trên node đã cache chưa đủ chứng minh pull auth?
5. Pull secret có cần push/delete không?

**Đáp án:** Secret thuộc `demo`, kubelet/container runtime sử dụng auth phù hợp; Kubernetes API RBAC và registry auth độc lập. Kiểm thử trên sandbox node không cache hoặc artifact mới, kiểm tra registry audit; principal chỉ cần pull repository được cấp.

### Lab F — Tag immutability và chữ ký

Release `prod/orders-api:2.4.0` đã trỏ digest A và có chữ ký được duyệt. Một CI actor có `push` repo nhưng không thuộc nhóm release cố overwrite tag bằng digest B.

**Nhiệm vụ:**

1. Giải thích rủi ro nếu không bật tag immutability.
2. Liệt kê các lớp kiểm soát ngoài RBAC để chặn artifact không được phê duyệt.
3. Nếu signer muốn push OCI referrer, quyền nào có thể cần?
4. Vì sao “image được ký” vẫn không chứng minh image không có CVE?

**Gợi ý:** Dùng protected/immutable tags, digest pinning, signature/provenance verification, admission policy, release workflow/approval. Attestation publisher có thể cần repo write/push; không mặc định registry có role chỉ ghi metadata. Chữ ký xác minh danh tính/tính toàn vẹn, không tự đánh giá lỗ hổng.

### Lab G — Copy image từ dev sang prod

~~~text
Source:      registry.example.invalid/dev/orders-api@sha256:<A>
Destination: registry.example.invalid/prod/orders-api:2.4.1
Principal:   release-orders-prod
Observed:    Copy tool bị 403 khi cross-repository blob mount.
~~~

**Câu hỏi:**

1. Source và destination có cùng quyền không?
2. Cross-repo mount thường đòi quyền gì ở hai phía?
3. Nếu registry không hỗ trợ mount, fallback an toàn là gì?
4. Tại sao phải verify destination digest và signatures/attestations?

**Đáp án:** Cần pull source và push destination theo registry semantics; có thể fallback đọc/download và upload lại bằng client được duyệt, không cấp admin. Copy có thể thay manifest/media type hoặc artifact binding, nên cần verify digest và tái liên kết attestation đúng subject khi cần.

### Lab H — Secret trong Docker config

Một CI runner dùng shared home directory; sau `docker login`, file `~/.docker/config.json` được upload cùng build artifacts. Robot token có TTL 30 ngày và quyền push production.

**Nhiệm vụ:**

1. Vì sao Base64 của `auth` không phải encryption?
2. Tác động của artifact leak tới repo và tag.
3. Đề xuất `DOCKER_CONFIG` riêng từng job, credential helper/ephemeral credentials và artifact exclusion.
4. Xây quy trình thu hồi/rotation và kiểm tra đã không còn push trái phép.

**Gợi ý:** Contain artifact/log access, revoke token từ issuer, điều tra registry audit/digests, thay bằng short-lived scoped identity, làm sạch runner secrets, không chia credentials giữa PR và release. `docker logout` chỉ xóa credential ở client, không chắc thu hồi token đã cấp.

### Lab I — So sánh IAM và repository roles giữa nhà cung cấp

Đội chuyển registry từ một môi trường on-prem có project roles sang một cloud registry có IAM policies.

**Yêu cầu:** Không sao chép nguyên role name. Hãy xây bảng:

| Trường | Cần xác minh |
|---|---|
| Scope nhỏ nhất được hỗ trợ | Registry, project, repository hay tag? |
| Pull actions | API/layer/manifest nào? |
| Push actions | Upload blobs, manifest/tag, overwrite? |
| Delete | Xóa tag, manifest hoặc GC? |
| Token issuance | IAM action, token service và TTL? |
| Conditions | OIDC subject, region, account, workflow? |
| Inheritance | Org/project role có override repo rule? |
| Audit | Principal/request ID, tag digest mutation? |

**Đáp án định hướng:** Dựa trên tài liệu/version thực của provider và negative tests. Với ECR, việc lấy authorization token và quyền thao tác repository không thể coi là một scope duy nhất. Với các registry khác, xác định repository/project granularity theo sản phẩm.

### Lab J — Audit tìm quyền dư

Một inventory giả:

~~~text
robot-orders-build-dev:
  desired: dev/orders-api:pull,push
  actual:  team-a/*:pull,push

robot-orders-prod-pull:
  desired: prod/orders-api:pull
  actual:  prod/*:pull,push
~~~

**Nhiệm vụ:** Liệt kê quyền dư, ưu tiên chỉnh sửa, kiểm tra người/CI nào còn phụ thuộc và các test sau thay đổi.

**Đáp án:** Robot build có khả năng ghi ngoài dev/orders-api, kể cả prod nếu prefix match; runtime có cả push và đọc rộng. Phải rà soát activity/owner, chuyển sang repo-specific grant, test pull/push allowed/denied, giám sát errors sau thay và tránh phá workload hợp lệ.

### Lab K — Tabletop lộ production push token

Timeline giả:

~~~text
09:00 Log CI lộ credential của robot có prod push.
09:15 Registry audit có push tag stable không đúng release window.
09:25 Production cluster có một Pod mới pull stable.
09:30 Security xác định image digest khác với approved release.
~~~

**Nhiệm vụ:** Đề xuất 10 hành động theo thứ tự và phân vai Security, Registry admin, SRE, Release manager, Application owner.

**Đáp án định hướng:**

1. Thu thập scope/token/owners và timestamps.
2. Ngăn phát tán thêm credential, revoke/disable đúng identity.
3. Bảo toàn audit, tag/manifest digest lịch sử và run logs.
4. Kiểm tra mọi push/delete/role mutation của token.
5. Tìm imageID/Pod sử dụng digest bất thường và đánh giá exposure.
6. Quarantine/chặn deploy mới theo phê duyệt; tránh xóa evidence.
7. Khôi phục trusted image digest có signature/provenance.
8. Rollout/verify mọi workload liên quan.
9. Rotate scoped tokens, tách build/promotion, bật immutability.
10. Postmortem, kiểm tra access review và negative tests.

**Câu hỏi trọng tâm:** Vì sao revoke credential không tự sửa Pods đã pull image bị thay? Vì bytes/image digest đã phân phối có thể vẫn đang chạy.

### Lab L — Quyền khẩn cấp có hạn (break-glass)

Trong một sự cố registry replication, operator cần thao tác thay tag và khôi phục một manifest trong repository production; policy mặc định chỉ cho release bot push, không có delete.

**Nhiệm vụ:**

1. Xác định action thật sự cần thiết; tránh cấp delete nếu không cần.
2. Thiết kế principal emergency riêng, TTL, approval và logging.
3. Đặt precondition/expected postcondition cho khôi phục.
4. Viết kế hoạch rollback nếu thao tác thất bại.
5. Chứng minh quyền khẩn đã được thu hồi đúng lúc.

**Gợi ý:** JIT grant chỉ trên repository bị ảnh hưởng, không global admin; kiểm tra protected tag policy và artifact signatures, dùng backup/manifests đã verify, lưu change ticket và request IDs. Khi kết thúc, revoke tại issuer và xác minh không còn quyền thao tác mới; chú ý Bearer tokens đã cấp có thể còn hiệu lực đến expiry nếu không có revocation.

## 26. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “Đăng nhập Docker registry được là pull/push mọi repository.” | Authentication chỉ xác minh identity; authorization theo repository/action riêng. |
| “Có username/password đúng nghĩa được push prod.” | Token có thể chỉ có `pull` hoặc không có scope prod. |
| “Đổi URL `scope` thành `pull,push` sẽ nâng quyền.” | Token service/registry phải enforce grants, không tin yêu cầu client. |
| “401 đầu tiên là auth lỗi.” | Bearer challenge `401` ban đầu có thể là bước bình thường. |
| “404 chắc chắn repository không tồn tại.” | Có registry che resource khi caller không có quyền. |
| “429 nghĩa token bị khóa.” | Thường là rate limit; cần phân biệt với authz. |
| “Kubernetes RBAC get Pods cho phép pull mọi image.” | Kubernetes API RBAC không phải registry authorization. |
| “Pod chạy được nghĩa pull token vẫn hợp lệ.” | Image có thể đã được cache trên node. |
| “`imagePullSecrets` tự động có ở mọi namespace.” | Secret tham chiếu cho Pod phải thuộc namespace phù hợp. |
| “Tắt automount ServiceAccount token làm Pod không pull private image.” | API token auto mount và image pull credentials là hai cơ chế khác. |
| “Pull-only an toàn tuyệt đối, không cần giới hạn scope.” | Private image có thể tiết lộ proprietary code và attack surface. |
| “Push và delete là cùng một quyền trên mọi registry.” | Permission model/delete semantics khác theo provider. |
| “`push` không thể thay tag hiện có.” | Nhiều registry cho overwrite nếu không có tag protection. |
| “Đặt tên thư mục `prod` tự bảo vệ production.” | Nếu role wildcard có quyền, prefix không tạo boundary. |
| “Mọi robot có chữ `dev` trong tên chỉ chạy dev.” | Scope thực trong registry mới quyết định. |
| “Một token CI chung cho nhiều project giúp dễ audit.” | Tăng blast radius và làm giảm attribution. |
| “Approval cuối job đủ nếu prod token có sẵn từ đầu.” | Untrusted build steps có thể lấy credential trước approval. |
| “Docker `--password-stdin` giải quyết mọi vấn đề secret.” | Vẫn cần nguồn token, runner isolation, credential store và TTL. |
| “Base64 trong Docker config là encryption.” | Base64 chỉ encoding. |
| “`docker logout` thu hồi token trên server.” | Thường chỉ xóa client-stored credential; revoke tại issuer riêng. |
| “OIDC federation mặc nhiên an toàn vì token ngắn hạn.” | Phải validate issuer/audience/subject/ref/environment đúng trust policy. |
| “Cross-repo blob mount cần admin toàn registry.” | Thường liên quan quyền đọc nguồn và ghi đích, tùy implementation. |
| “Signer chỉ cần quyền `sign` giống nhau trên mọi registry.” | OCI artifact publisher có thể cần repo push; granularity tùy provider. |
| “Chữ ký image thay thế registry RBAC.” | Chữ ký/trust và quyền đọc/ghi là các lớp bổ sung. |
| “Tag immutability đảm bảo không ai xóa manifest.” | Cần xem delete/retention/GC policies riêng. |
| “Có quyền push nghĩa có quyền policy admin.” | Không mặc định; phải tách role. |
| “Scanner muốn scan thì phải cấp admin.” | Thường chỉ cần pull/read image và metadata theo scope. |
| “Tách hai registry là an toàn dù dùng chung global admin account.” | Identity chung vẫn phá trust boundary. |
| “Docker daemon socket access không liên quan registry secrets.” | CI job kiểm soát daemon/host có thể lấy secret và mở rộng tấn công. |
| “Revoke registry token làm workload đã pull bị dừng.” | Cache và running images có thể vẫn tồn tại; cần lifecycle/incident xử lý riêng. |
| “Gỡ tag độc hại đủ kết thúc sự cố.” | Cần xác minh digests đã được pull/deploy, signatures và runtime imageIDs. |
| “Chỉ test successful pull là đủ.” | Cần test deny trên action/repo khác để bắt overgrant. |

## 27. Checklist nghiệm thu phân quyền repository

### 27.1. Identity và phạm vi

- [ ] Có owner/service catalog cho mọi private repository và intended use rõ.
- [ ] Các repo dev, staging, prod/tenant được cách ly bằng policy thực, không chỉ naming.
- [ ] Principal người dùng qua SSO/group được quản lý; machine identities tách biệt theo chức năng.
- [ ] Không dùng shared root/admin credential làm CI build hoặc runtime pull.
- [ ] Pull access chỉ cấp repo/nhóm repo cần thiết; private image được coi là dữ liệu cần bảo vệ.
- [ ] Push access chỉ cấp trusted build/promotion principals ở destination allowlist.
- [ ] Delete, retention, policy/membership admin được tách khỏi quyền push thường ngày.
- [ ] Không có wildcard hoặc inherited role làm mở rộng ngoài mục đích đã duyệt.
- [ ] Nếu registry không hỗ trợ repo-level granularity, đã có tách project/account/registry hoặc ghi residual risk.

### 27.2. CI, promotion và software supply chain

- [ ] Untrusted PR jobs không nhận production registry credential.
- [ ] CI build chỉ push artifact vào repo dev/staging theo scope.
- [ ] Release promotion chạy ở job/identity riêng, có approval và artifact digest bất biến.
- [ ] Token promotion short-lived/JIT khi hỗ trợ; audience/workflow/ref conditions được verify.
- [ ] Promotion copy cần pull source/push dest theo nghĩa thực, không admin wildcard.
- [ ] Tag immutability/protected tags ở prod đã được bật và thử theo khả năng registry.
- [ ] Image signature, provenance, SBOM, vulnerability scan và policy gate được verify đúng digest/platform.
- [ ] Quyền signer/SBOM publisher trên OCI referrers được giới hạn trong khả năng vendor.
- [ ] Đã kiểm tra image copy/mirror có thay digest hoặc mất OCI referrers không.
- [ ] Admission/deploy không chỉ dựa vào việc caller pull được image.

### 27.3. Secrets, Kubernetes và host

- [ ] Registry tokens lưu trong secret manager/credential helper được duyệt, không commit vào Git.
- [ ] `docker login` dùng secret input phù hợp; không in password trên command line hoặc logs.
- [ ] `DOCKER_CONFIG`/credential cache được cô lập theo CI job và không xuất thành artifact.
- [ ] Runner/socket/host access được giới hạn theo trust level.
- [ ] Tokens có TTL/rotation/owner và có cơ chế revoke tại issuer.
- [ ] Kubernetes imagePullSecrets/credential provider cấp pull-only và đúng repo theo workload.
- [ ] Pull secrets không được nhân bản vô hạn sang mọi namespace.
- [ ] Có thử nghiệm pull thực từ sandbox node chưa cache, phân biệt `imagePullPolicy`.
- [ ] TLS/certificate verification hoạt động; không dùng insecure registry lâu dài.

### 27.4. Audit, test và incident response

- [ ] Có audit log login/token issuance, pull, push, delete, tag mutation và policy changes.
- [ ] Log ghi principal, repo/action, digest, timestamp, request ID và CI run/approval khi phù hợp.
- [ ] Log/ticket/report không chứa raw bearer tokens, Docker configs, private keys hoặc CI secrets.
- [ ] Access review định kỳ và theo event, có last-use/owner/justification/expiry.
- [ ] Policy drift detection so desired grants với effective permissions thực tế.
- [ ] Positive test chứng minh principal thao tác được repo cần thiết.
- [ ] Negative test chứng minh push/delete/admin/cross-tenant bị từ chối.
- [ ] Test tag immutability và deny trên repo khác team/môi trường.
- [ ] Có runbook lỗi `401/403/404/429` phân biệt auth, authz, not-found và rate limit.
- [ ] Có kế hoạch emergency rotate/revoke credentials, kiểm tra lingering token TTL.
- [ ] Có playbook containment, audit, digest integrity, quarantine và runtime imageID verification khi token bị lộ.
- [ ] Có quy trình break-glass JIT với approval, expiry, audit và hậu kiểm.

## 28. Tổng kết

**Phân quyền repository theo nguyên tắc tối thiểu** bảo vệ một trong những ranh giới quan trọng nhất của chuỗi cung ứng container: *ai được lấy, ghi, phát hành hoặc xóa artifact có thể được chạy trên hệ thống*. Một mô hình đúng không dừng ở `docker login` thành công, mà phải chứng minh đúng **identity, repository, action, environment, TTL và chính sách**.

Trong thực hành:

1. **Tách chức năng:** Developer/runner cần pull hoặc push dev; trusted promotion mới được push prod; runtime chỉ pull.
2. **Scope theo resource/action:** Tránh wildcard, global admin và quyền delete cho các principal không cần.
3. **Bảo vệ credential:** Token ngắn hạn/OIDC federation khi có, secret manager, CI isolation, không lộ Docker config.
4. **Không đánh đồng Kubernetes RBAC với registry IAM:** ServiceAccount/imagePullSecrets/kubelet credential provider là cơ chế kết nối nhưng quyền pull thuộc registry.
5. **Bảo vệ artifact integrity:** Digest pinning, protected/immutable tags, signatures, SBOM, provenance và admission verification bổ sung cho RBAC.
6. **Chứng minh bằng negative tests:** Một principal đúng phải làm được việc cần thiết **và bị chặn ở các repo/action không cần**.
7. **Vận hành liên tục:** Audit, access review, drift detection, token rotation và ứng phó sự cố có khả năng truy vết tới image digest/workload.

Trong **DEVSECOPS_CONTAINER_SECURITY**, câu hỏi cần trả lời cho mỗi token không phải chỉ là “Token này dùng để đăng nhập registry nào?”, mà là: **“Nó có thể pull/push/delete repository nào, vì sao cần, được ai duyệt, hết hạn khi nào, có thể làm thay đổi production không và ta đã kiểm thử điều nó không được phép làm chưa?”**

## Tài liệu tham khảo chính thức

1. [Docker Distribution — Registry Token Authentication](https://distribution.github.io/distribution/spec/auth/token/): Bearer challenge, `realm`, `service` và repository access scopes.
2. [Docker Distribution — Registry HTTP API V2](https://distribution.github.io/distribution/spec/api/): manifests, blobs, push/pull và cross-repository blob mount.
3. [Docker CLI — docker login](https://docs.docker.com/reference/cli/docker/login/): `--password-stdin`, credential stores/helpers và client configuration.
4. [Docker CLI — docker logout](https://docs.docker.com/reference/cli/docker/logout/): logout tại client và cách xử lý credentials.
5. [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): distribution protocols, repository actions và content-addressable artifacts.
6. [OCI Image Specification](https://github.com/opencontainers/image-spec): index, manifests, image configuration và digests.
7. [Kubernetes — Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/): imagePullSecrets và namespace.
8. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): image references, digest pinning, pull policy và credential providers.
9. [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): identity của workload và cơ chế ServiceAccount.
10. [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Kubernetes API permissions, không thay registry IAM.
11. [Harbor Documentation](https://goharbor.io/docs/): project roles, robot accounts, tag immutability và registry administration theo version.
12. [AWS — Amazon ECR IAM](https://docs.aws.amazon.com/AmazonECR/latest/userguide/security_iam_service-with-iam.html): ECR IAM actions và access control.
13. [AWS — ECR Repository Policy Examples](https://docs.aws.amazon.com/AmazonECR/latest/userguide/repository-policy-examples.html): quyền repository và cross-account.
14. [Google Cloud — Artifact Registry Access Control](https://cloud.google.com/artifact-registry/docs/access-control): repository/project IAM roles.
15. [Microsoft Learn — Azure Container Registry Roles](https://learn.microsoft.com/en-us/azure/container-registry/container-registry-rbac-built-in-roles-directory-reference): built-in roles và registry/repository permissions theo mode.
16. [GitHub Docs — About Permissions for GitHub Packages](https://docs.github.com/en/packages/learn-github-packages/about-permissions-for-github-packages): package read/write/admin permissions và inheritance.
17. [Sigstore Documentation](https://docs.sigstore.dev/): artifact signing/verification và identity-based trust.
18. [SLSA](https://slsa.dev/): build provenance và software supply-chain trust.
19. [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): image/registry/runtime security.

> **Giới hạn áp dụng:** Registry token service, IAM roles, OIDC federation, tag immutability, OCI referrers, `imagePullSecrets` và authorization error statuses khác nhau theo vendor/version. Các ví dụ policy YAML, HTTP headers, hostnames và identities trong bài là **mẫu học tập**, không phải cấu hình có thể áp dụng trực tiếp. Trước khi dùng production, cần đối chiếu tài liệu sản phẩm đang chạy, kiểm tra quyền trên sandbox, ghi owner/TTL/approval và xác nhận bằng bằng chứng effective access cùng kiểm thử từ chối.

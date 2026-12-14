# Cấu hình registry riêng với phân quyền tối thiểu

> **Chương:** Thực hành tổng hợp  
> **Mô-đun:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chủ đề:** Thiết kế, cấu hình và vận hành private OCI container registry với nguyên tắc least privilege; tách quyền quản trị, push, pull, scan, sign, promote và deploy; bảo vệ TLS, credentials, artifacts, audit và kết nối Kubernetes/CI/CD.

Private registry là điểm kiểm soát quan trọng trong chuỗi cung ứng container. Registry lưu trữ image manifests, layers và artifacts; xác thực principal, quyết định quyền truy cập repository, phát hành hoặc phục vụ token, ghi audit, hỗ trợ retention/replication và có thể tích hợp vulnerability scanning, SBOM, signatures hoặc policy enforcement. Nếu registry dùng một tài khoản admin chung cho developer, CI và mọi cluster, thì một credential bị lộ có thể cho phép ghi đè image, đọc image nội bộ, xóa artifact hoặc làm sai lệch quá trình phát hành.

**Mục tiêu của bài học không chỉ là “đăng nhập được vào registry”.** Một cấu hình tốt phải chứng minh rằng:

- Người quản trị có quyền cấu hình registry nhưng không dùng credential đó trong pipeline hay workload.
- CI build có thể push vào repository được giao; không thể quản lý project, tạo user, xóa repository hoặc đọc dữ liệu không liên quan.
- Scanner/SBOM/signing/promotion dùng identity riêng với quyền đúng mục đích.
- Kubernetes workload chỉ có quyền pull image cần thiết; Pod không nhận push token hoặc registry-admin credential.
- TLS xác thực đúng endpoint; secrets không nằm trong Git, image layers, logs hay command history.
- Image được định danh bằng digest; tags và promotion rules có tính bất biến/audit.
- Audit, retention, backup, replication, quota và incident response có thể kiểm chứng.
- Mỗi bước có evidence, chủ sở hữu, policy version và negative tests; thiếu dữ liệu được ghi rõ thay vì tự kết luận PASS.

Private registry không tự bảo đảm image an toàn. Một image đã được push thành công vẫn có thể chứa CVE, secrets, malware hoặc provenance không đáng tin. Ngược lại, scanner báo image sạch cũng không chứng minh principal đã được phân quyền đúng. Bài học kết nối **registry access control** với image design, SBOM, signing, vulnerability remediation, Kubernetes runtime và ứng phó sự cố trong toàn bộ mô-đun DEVSECOPS_CONTAINER_SECURITY.

**Phạm vi thực hành an toàn:** Ví dụ dùng registry sandbox và dữ liệu giả; các token/URL/password trong code đều là placeholder. Không dùng registry production, không thử đoán mật khẩu, không upload image thật chứa dữ liệu nhạy cảm, không expose registry ra Internet để làm lab, không bật HTTP không mã hóa trên mạng thật. Không đưa token vào Git, command-line arguments, screenshots hoặc chat.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích OCI registry, repository, manifest, layer, tag, digest, artifact và token authentication.
2. Phân biệt authentication (ai là principal) với authorization (principal được làm gì trên project/repository).
3. Thiết kế project/repository boundaries theo application, team, environment và data classification.
4. Tách human admin, platform operator, CI push, scanner, signer, promotion bot và Kubernetes pull identities.
5. Cấu hình quyền tối thiểu cho push/pull/list/scan/sign/delete/retention theo khả năng registry cụ thể.
6. Phân biệt quyền registry với Kubernetes RBAC, ServiceAccount và cloud IAM/workload identity.
7. Thiết lập TLS certificate trust, private CA, DNS, reverse proxy và credential rotation.
8. Lưu registry credentials bằng secret manager/credential helper/Kubernetes Secret phù hợp, tránh plaintext.
9. Tạo robot/service accounts riêng theo project/repository, expiry và lifecycle.
10. Áp dụng immutable tags, digest pinning, retention/quarantine và promotion giữa môi trường.
11. Tích hợp image scanning, SBOM, signature, provenance và policy gates.
12. Cấu hình Kubernetes image pulls chỉ với pull-only credentials theo namespace/workload.
13. Thiết kế audit logging, monitoring, quota, backup, replication và recovery.
14. Viết CI workflow có quyền push giới hạn, không cấp admin hoặc shared token.
15. Thực hiện positive/negative authorization tests bằng sandbox.
16. Nhận diện lỗi phổ biến: unauthorized, denied, TLS trust, scope, tag overwrite, token expiry, pull secret mismatch.
17. Xây dựng quy trình ứng phó khi robot token/signing key/registry project bị lộ.
18. Tạo evidence report có expected/observed/verdict/owner và phân biệt PASS_CONFIG, PASS_AUTHZ, PASS_ARTIFACT và PASS_RUNTIME.

## 1. OCI registry và ranh giới tin cậy

### 1.1. Registry lưu gì?

OCI Distribution Specification mô tả giao thức phân phối artifacts qua registry. Với container image, registry thường lưu:

- **Repository:** Không gian đặt image theo tên, ví dụ `team-a/orders-api`.
- **Manifest:** Mô tả config và layers của image; có thể là image manifest hoặc index/manifest list đa kiến trúc.
- **Config blob:** Metadata như OS, architecture, entrypoint, environment và image user.
- **Layer blobs:** Nội dung filesystem của image.
- **Tag:** Tên tham chiếu có thể thay đổi, ví dụ `1.4.2`, `stable`, `latest`.
- **Digest:** Hash định danh content, thường hiển thị `sha256:...`; phù hợp để pin chính xác artifact.
- **Artifacts liên quan:** SBOM, signature, provenance/attestation hoặc scan reports theo hệ sinh thái registry/tool.

Registry có thể lưu artifact OCI ngoài container image; không nên mặc định mọi artifact đều có cùng authorization hoặc retention behavior giữa các sản phẩm.

### 1.2. Các thành phần trong luồng xác thực

```mermaid
flowchart LR
  C["Client: CI / Docker / containerd / kubelet"]
  R["Private Registry"]
  A["Authentication / Token Service"]
  Z["Authorization Policy"]
  S["Storage: manifests + blobs"]
  L["Audit / Metrics"]
  C -->|"TLS request"| R
  R -->|"challenge / token request"| A
  A -->|"principal + scope"| Z
  Z -->|"allow / deny"| R
  R -->|"authorized blob/manifest"| S
  R --> L
  A --> L
```

Mô hình này là khái niệm tổng quát. Một sản phẩm có thể tích hợp identity provider, token service, database, object storage, reverse proxy hoặc policy engine theo kiến trúc riêng. Không tự suy rằng một registry cụ thể có token service độc lập.

### 1.3. Authentication khác authorization

**Authentication** trả lời: principal nào đang gọi? Ví dụ human SSO user, robot account, CI workload identity, Kubernetes node/pull identity.

**Authorization** trả lời: principal đó có quyền gì trên resource nào? Ví dụ:

- Pull manifest và blobs của `team-a/orders-api`.
- Push image mới vào `team-a/orders-api`.
- List repositories trong project.
- Xóa tag hoặc artifact.
- Quản lý users, robot accounts, webhooks, retention hoặc project policy.
- Đọc scan reports/SBOM/signature metadata.

Một token hợp lệ không đồng nghĩa mọi request đều được phép. `unauthorized` thường liên quan xác thực/challenge/token; `denied` thường chỉ request không được policy cho phép, nhưng thông điệp thực tế phụ thuộc implementation. Luôn kiểm tra HTTP status, registry response, requested action/scope và audit event thay vì chỉ dựa vào một thông báo.

### 1.4. Ranh giới tin cậy cần tách

| Ranh giới | Tài sản | Kiểm soát |
|---|---|---|
| Human → Registry | Project/image nội bộ | SSO/MFA, named accounts, role scopes |
| CI → Registry | Build outputs | Robot/workload identity push-only, short-lived credentials |
| Scanner → Registry | Image manifests/layers | Pull/read scope, no delete/push |
| Signer → Artifact | Signing key/identity | Key isolation, workload identity, signing authorization |
| Promotion bot → Registry | Approved digest/tag movement | Scoped promote/write rights, immutable evidence |
| Kubernetes node → Registry | Runtime image pulls | Pull-only identity, namespace/cluster separation |
| Registry → Storage | Image blobs/metadata | Service identity, encryption, backup and access control |
| Registry admin → Platform | Users/policies/secrets/config | Separate admin identity, audit and break-glass |

### 1.5. Threat model cơ bản

Các kịch bản cần phòng:

- CI token bị lộ, attacker push image thay thế vào repository tin cậy.
- Pull credential quá rộng bị lấy từ Pod, node hoặc `imagePullSecrets`, sau đó đọc image thuộc team khác.
- Developer có quyền delete/overwrite tags quan trọng hoặc thay retention policy.
- Registry dùng certificate sai/không được client tin cậy, dẫn đến client tắt TLS verification.
- Robot token không hết hạn và dùng chung giữa nhiều pipelines/clusters, gây khó thu hồi chính xác.
- Registry audit không được giữ hoặc actor có quyền xóa log.
- Image tag mutable khiến deployment kéo bytes khác với image đã scan/sign.
- Pull secret đặt trong Git hoặc in ra CI logs, dẫn đến credential exposure.
- Promotion giữa staging/production không giữ nguyên digest hoặc bỏ qua signature/provenance verification.
- Storage/backup/replication bị cấu hình rộng, làm dữ liệu image hoặc metadata vượt tenant boundary.

### 1.6. Những điều registry không thay thế

Registry không thay vulnerability remediation, secure Dockerfile, runtime privilege restrictions, Pod Security Admission, network policy, secret management hoặc incident response. Registry có thể kiểm tra/sign artifacts nhưng không thể tự xác nhận app không có RCE hoặc process không được cấp quyền quá mức.

## 2. Thiết kế private registry theo workload và môi trường

### 2.1. Chọn mô hình triển khai

| Mô hình | Ưu điểm | Rủi ro/công việc vận hành |
|---|---|---|
| Managed cloud registry | Identity/IAM, TLS, HA/replication thường tích hợp | Phụ thuộc provider, region, quotas, private networking |
| Self-hosted registry (ví dụ Harbor) | Kiểm soát project/robot/policy và tích hợp nội bộ | Cần quản lý DB, storage, upgrades, TLS, backup, availability |
| Distribution registry đơn giản | OCI distribution cơ bản, footprint nhỏ | Authorization/robot/scan/sign features thường cần bổ sung |
| Air-gapped registry | Hạn chế egress, phục vụ môi trường biệt lập | Đồng bộ artifacts, trust roots, patches và incident updates khó hơn |
| Pull-through cache | Giảm tải upstream và kiểm soát nguồn kéo | Cache poisoning/staleness, upstream trust, token scopes |

Không có một lựa chọn phù hợp mọi tổ chức. Hãy chọn theo data residency, availability, isolation, identity provider, network reachability, audit/retention, compliance và khả năng vận hành. Bài học dùng **Harbor làm ví dụ triển khai cụ thể** cho project/robot accounts, đồng thời giữ mô hình quyền tổng quát để áp dụng cho dịch vụ OCI khác.

### 2.2. Project/repository boundaries

Có thể tổ chức theo:

- **Team/project:** `orders`, `payments`, `platform`, `data`.
- **Environment:** phân project riêng `orders-dev`, `orders-staging`, `orders-prod` nếu cần quyền và lifecycle khác nhau.
- **Sensitivity:** public/internal/confidential/regulated artifacts.
- **Artifact purpose:** application images, base images, build tools, signed release artifacts.

Không nên gom mọi image vào một project duy nhất rồi dùng một robot account có push/pull/delete toàn bộ. Ngược lại, chia project quá nhỏ cũng làm policy/secret/audit khó quản lý. Tối ưu theo trust boundary, ownership và quyền khác nhau.

### 2.3. Ví dụ layout

```text
registry.corp.example/
  platform-base/
    python-runtime
    node-runtime
  orders-dev/
    orders-api
    orders-worker
  orders-prod/
    orders-api
    orders-worker
  payments-prod/
    payment-api
  security-tools/
    scanner
    policy-agent
```

Tên `registry.corp.example` là placeholder. Trong thực tế dùng DNS nội bộ, TLS certificate phù hợp, network path được giới hạn và project naming có owner.

### 2.4. Tách registry endpoint và environment

Có thể dùng một registry với project separation hoặc nhiều registry instances/regions. Tách riêng production registry hữu ích khi:

- Production có admin group/approval khác staging.
- CI build untrusted pull requests không được push trực tiếp production.
- Production registry nằm trong private network/region khác.
- Retention/replication/data classification khác nhau.
- Cần trust boundary giữa development và deployment.

Tách endpoint không tự tạo isolation nếu credentials, admin, storage hoặc signing keys vẫn dùng chung.

### 2.5. Quản lý project ownership

Mỗi project cần:

- Owner team và service owner.
- Data classification và intended consumers.
- Danh sách robot/human principals.
- Push/pull/delete/scan/sign permissions.
- Retention, immutability và quarantine rules.
- Audit/alert routing và incident contacts.
- Expiry/review cho exception và unused identities.

Project không có owner hoặc không biết ai đang pull images là một governance gap.

### 2.6. Availability và storage

Registry phục vụ deployment nên cần capacity, object storage, DB consistency, HA, health checks, backup/restore, replication và recovery objectives. Phân biệt:

- **Registry metadata:** Projects, repositories, tags, permissions, scan/sign references, configuration.
- **Image content:** Manifests, configs, layers/blobs và OCI artifacts.
- **Secrets/keys:** TLS private keys, robot credentials, signing material, DB credentials.
- **Audit/telemetry:** Authentication, authorization, push/pull/delete, admin changes.

Backup cả database lẫn object storage theo quy trình nhất quán. Chỉ backup blobs mà mất metadata hoặc chỉ backup DB mà thiếu layers đều có thể làm artifact không phục hồi được. Encrypt backups và kiểm tra restore trong sandbox.

### 2.7. Network exposure

Private registry không có nghĩa registry chỉ private vì hostname chứa `internal`. Cần kiểm tra DNS, routing, firewall/security groups, ingress/reverse proxy, load balancer, VPN/private endpoints, admin UI, API endpoints, storage endpoints và node egress. Tách access path cho admin, CI, scanner và runtime pulls nếu threat model yêu cầu.

Không mở public ingress chỉ để thử pull. Dùng sandbox/private network và synthetic image.

## 3. Phân quyền tối thiểu: bắt đầu từ ma trận principal × action × resource

### 3.1. Tách principal theo nhiệm vụ

| Principal | Nhiệm vụ | Quyền registry tối thiểu đề xuất | Không cấp mặc định |
|---|---|---|---|
| Registry platform admin | Cấu hình hệ thống, SSO, storage, certificates | System/project administration trong phạm vi vai trò | Dùng credential này trong CI/Pod |
| Project owner | Quản lý project được giao | Project configuration và member management nếu cần | System admin, project khác |
| Developer | Pull image, xem metadata/scan report | Pull/read, có thể list repo trong project | Push/delete nếu không phải publisher |
| CI builder | Push build output | Push/pull đúng repository; quyền đọc base images cần thiết | Project admin, delete, retention, user management |
| Scanner | Đọc image và ghi scan result nếu tích hợp yêu cầu | Pull/read và write scan metadata theo API riêng | Push image, delete, project admin |
| SBOM generator | Đọc image/build output, publish SBOM | Pull/read; publish OCI artifact hoặc report trong scope cụ thể | Image overwrite/delete |
| Signer | Ký digest/attestation | Signing identity/key access, publish signature artifact | Registry admin, generic push vào mọi repo |
| Promotion bot | Promote digest qua môi trường | Read source + write/promote destination cụ thể | Delete, arbitrary tag overwrite ngoài release flow |
| Kubernetes pull identity | Pull image khi node tạo Pod | Pull/read repository cần chạy | Push, scan config, delete |
| Auditor | Xem audit/report/config cần thiết | Read-only reporting | Push/pull data nếu không cần, admin |

Tên role và mức quyền khác nhau giữa registry products. Nếu sản phẩm chỉ có project-level role (ví dụ Guest/Developer/Maintainer/Project Admin), cần kết hợp robot account scopes, project boundaries và external controls để tách push/pull/delete. Không giả định một role tên `Developer` luôn chỉ có quyền push/pull; phải đọc permission matrix/version của sản phẩm.

### 3.2. Mô hình quyền dạng bảng

| Action | Admin | Developer | CI push | Scanner | K8s pull |
|---|---:|---:|---:|---:|---:|
| Pull approved repo | Có | Có theo project | Có khi cần base | Có | Có |
| Push build repo | Khi quản trị | Theo policy | Có, scoped | Không | Không |
| Overwrite release tag | Có theo approval | Không mặc định | Chỉ release workflow | Không | Không |
| Delete artifact/repo | Có theo change control | Không mặc định | Không | Không | Không |
| Create project/robot | Có | Không mặc định | Không | Không | Không |
| Change retention/immutability | Có theo approval | Không | Không | Không | Không |
| Read scan report | Có | Theo project | Theo pipeline need | Có | Không mặc định |
| Publish SBOM/signature | Theo role riêng | Không mặc định | Tách identity | Theo API riêng | Không |
| Read system audit | Theo role | Không | Không | Không | Không |

### 3.3. Push và pull phải tách

CI build là publisher; cluster runtime là consumer. Nếu dùng chung token push/pull, một Pod bị compromise có thể ghi image thay thế vào registry nếu token có quyền write. Cấu hình chuẩn:

1. Robot/identity A cho CI push vào `orders-dev/orders-api`.
2. Promotion identity B đọc digest đã kiểm tra ở dev/staging và ghi vào production theo approval.
3. Pull identity C chỉ đọc `orders-prod/orders-api`.
4. Signer identity D ký digest và publish attestation; private key nằm trong KMS/HSM/isolated signing service khi khả thi.
5. Scanner identity E chỉ đọc layers và cập nhật kết quả scan theo integration.

Không cần mỗi container runtime có quyền push chỉ vì image được build bởi CI.

### 3.4. Không dùng tài khoản chung cho nhiều pipeline

Một token chung `ci-registry` được dùng bởi 30 repos làm khó:

- Attribution: không biết pipeline nào đã push.
- Containment: rotate token ảnh hưởng tất cả pipelines.
- Least privilege: một pipeline có thể push sang project khác.
- Expiry: khó rotate theo workload lifecycle.
- Incident response: không xác định được scope từ credential.

Tạo principal riêng theo pipeline hoặc trust boundary có ý nghĩa, nhưng tránh tạo hàng nghìn account không quản lý. Chọn granularity theo project, release environment, workload identity và khả năng rotation.

### 3.5. Scope nên giới hạn tới repository/project

Ví dụ policy mong muốn:

```text
principal: ci-orders-build
allow:
  - pull: platform-base/python-runtime
  - push: orders-dev/orders-api
deny:
  - push: orders-prod/**
  - delete: **
  - manage_project: **
  - manage_users: **
  - manage_robot_accounts: **
  - change_retention: **
```

Đây là policy minh họa, không phải cú pháp của một registry cụ thể. Nếu registry không thể biểu diễn deny hoặc repo-level scope, thiết kế project boundary/robot account và pipeline separation để đạt cùng mục tiêu.

### 3.6. Quyền đọc metadata và quyền đọc image

Một principal chỉ cần xem scan report có thể không cần pull toàn bộ image layers; ngược lại scanner cần pull layers nhưng không cần push. Một số registry gộp quyền list/read/artifact access. Hãy test từng API operation, kiểm tra permission model thực và ghi giới hạn nếu không thể tách chi tiết.

### 3.7. Quyền delete và retention là đặc quyền riêng

Delete image/tag/repository có thể làm gián đoạn rollback, điều tra và phục hồi. Quyền xóa cần giới hạn cho platform/project owners, change approval, retention locks/immutability nếu sản phẩm hỗ trợ, và audit. Không cấp delete cho CI push identity chỉ để pipeline “cleanup” được.

## 4. Harbor và robot accounts: ví dụ triển khai theo project

### 4.1. Harbor project roles

Harbor tổ chức image repositories theo **project** và cung cấp project members/roles cùng robot accounts. Các role names/permission sets phụ thuộc Harbor release; thường có Guest, Developer, Maintainer và Project Admin, nhưng phải xem matrix đúng version. Robot accounts có thể được giới hạn trong project và permission set, với expiration theo cấu hình.

Một thiết kế tham khảo:

```text
Project: orders-dev
  Human group: orders-developers -> pull/read, limited project actions
  Robot: robot$orders-ci -> push/pull for build and cache requirements
  Robot: robot$orders-scan -> pull/read, scan integration permissions only

Project: orders-prod
  Human group: release-operators -> read + approved release actions
  Robot: robot$orders-promote -> source/destination promotion scope
  Robot: robot$orders-k8s-pull -> pull only

System:
  harbor-admins -> named accounts + MFA/SSO + break-glass
```

Đây là **mẫu phân vai**, không bảo đảm mọi action có thể cấp riêng bằng robot permissions trong mọi phiên bản. Nếu scan/sign/promote action không được registry hỗ trợ độc lập, dùng service integration/permission boundary bên ngoài và kiểm thử API scopes.

### 4.2. Robot account lifecycle

Mỗi robot account cần:

- Tên thể hiện owner và mục đích, không dùng `robot$admin` chung.
- Project/repository scope được giới hạn.
- Permission set đúng nhiệm vụ.
- Expiration/rotation schedule; không để credential vô thời hạn nếu không có lý do.
- Secret chỉ được hiển thị/thu một lần theo behavior sản phẩm, được lưu vào secret manager.
- Audit last-used/last-rotation và owner.
- Revocation procedure, replacement overlap window và test.

### 4.3. Tách robot push và pull

Trong Harbor, robot account permission có thể chọn repository actions tùy release/product. Với CI builder, cấp quyền push vào project/repository được giao và pull chỉ cho base image/cache cần thiết. Với Kubernetes pull, tạo robot riêng chỉ có pull/read. Nếu Harbor role mapping không hỗ trợ đúng granularity cần thiết, tạo project boundaries riêng hoặc dùng credential provider/IAM integration.

### 4.4. Không đưa robot secret vào source

Không commit file chứa robot secret vào:

- Git repository, kể cả private repo.
- Dockerfile `ARG`/`ENV`, build context hoặc image layer.
- Helm values, Kustomize overlays, ConfigMaps.
- CI command echo/debug output.
- Issue tracker, screenshots, chat hoặc artifact công khai.

Sử dụng secret store/CI masked variables hoặc workload identity, truyền qua secure channel và rotate nếu có khả năng bị log. Masking trong CI chỉ là một lớp bảo vệ, không thay quyền tối thiểu và không ngăn mọi dạng encoding/substring leak.

### 4.5. Harbor robot naming và project design

Ví dụ:

| Robot | Project | Intended actions |
|---|---|---|
| `robot$orders-ci-dev` | `orders-dev` | Push app build, pull approved base |
| `robot$orders-scan` | `orders-dev` | Pull image, publish scan metadata nếu supported |
| `robot$orders-promote` | `orders-dev` + `orders-prod` | Read source digest, write destination release |
| `robot$orders-k8s-pull` | `orders-prod` | Pull only |

Tên là minh họa; prefix `$` trong Harbor robot naming không phải syntax áp dụng cho mọi registry. Không paste actual secret values vào bài tập.

### 4.6. Quản trị project membership

Human access nên qua SSO/IdP groups nếu registry hỗ trợ, với MFA và deprovisioning khi nhân viên đổi vai trò. Tránh account dùng chung. Project Admin không nên tự động là System Admin. Audit:

- Ai thêm member/robot account?
- Ai thay role hoặc permissions?
- Ai bật public visibility?
- Ai đổi retention/immutability?
- Ai push/delete image?
- Ai thay replication/webhook/scan policy?

### 4.7. Kiểm tra Harbor theo phiên bản

Trước triển khai, xác minh documentation chính thức của Harbor version:

1. Robot account permission scopes/actions.
2. Expiration, rotation và disable/revoke behavior.
3. Project roles và repository-level authorization.
4. Tag immutability rules và retention policy precedence.
5. Scanner integration và scan report permissions.
6. Replication filters, destination credentials và audit coverage.
7. OIDC/LDAP/SSO, TLS termination và trusted proxy settings.

Không dựa vào screenshot/menu của phiên bản khác để khẳng định quyền đã được cấu hình đúng.

## 5. Authentication: SSO, robot accounts, tokens và workload identity

### 5.1. Các cách xác thực phổ biến

| Cơ chế | Use case | Lưu ý |
|---|---|---|
| Human SSO/OIDC/SAML | Admin/developer/operator | MFA, group mapping, session lifecycle |
| Robot/service account | CI/scanner/promotion | Scoped permissions, rotation, expiry |
| Short-lived token | Automation/runtime pull | TTL, audience, issuer/trust policy |
| Cloud workload identity | CI/cluster on cloud | OIDC federation, IAM role scoping |
| Kubernetes imagePullSecret | Kubelet/container runtime pull | Namespace-scoped Secret, credential lifecycle |
| Client certificate/mTLS | Service-to-service hoặc registry access nếu supported | Cert issuance, trust, rotation, identity mapping |
| Basic auth | Simple sandbox/compatibility | Không tự tạo RBAC; bảo vệ password/TLS và scope |

### 5.2. OIDC/workload identity cho CI

Nếu CI platform và registry/cloud provider hỗ trợ federation, pipeline có thể nhận short-lived identity token thay cho long-lived password. Trust policy cần ràng buộc:

- Issuer chính xác.
- Audience dành cho registry/service cụ thể.
- Repository/project/branch/tag/environment hoặc workflow identity claims.
- Approved protected branches/environments.
- TTL ngắn và không chấp nhận token từ fork/untrusted pull request.
- Role scope chỉ push vào project/repository tương ứng.

Không tin claim `branch=main` nếu attacker có thể tự tạo workflow identity giả hoặc thay trust policy. Review workflow permissions và CI runner isolation cùng identity federation.

### 5.3. Robot account khi không có federation

Nếu phải dùng robot credential:

1. Tạo riêng cho một pipeline/trust boundary.
2. Giới hạn project/repository/actions.
3. Đặt expiration phù hợp với rotation process.
4. Lưu trong secret manager/CI secret vault.
5. Mask output và không echo/trace shell.
6. Rotate/revoke theo lịch và khi có suspicion.
7. Theo dõi last-used, push/pull anomalies và expiry.

### 5.4. Token scopes

OCI Registry token authentication có thể sử dụng challenge với scope gồm registry resource, repository và actions như `pull`/`push` theo Distribution API semantics. Một client request có thể nhận token chỉ có quyền được authorization service cấp. Tuy nhiên, từng registry/token service có cách thể hiện scope/permissions khác nhau; không tự tạo JWT giả hoặc chỉnh token để thử bypass.

### 5.5. Token audience và issuer

Token được phát cho một audience/service không nên được chấp nhận ở một registry khác. Federation trust cần verify issuer signature, audience, subject/claims và expiry. Nếu token có thể được dùng ở nhiều service hoặc repo ngoài dự kiến, scope bị rộng. Ghi issuer/audience/subject metadata, không log raw token.

### 5.6. Tài khoản admin và break-glass

Admin credential:

- Named identity, MFA, SSO và privileged access management nếu có.
- Không dùng cho CI, scanner hoặc Kubernetes nodes.
- Break-glass account được giữ an toàn, kiểm kê, alert mỗi lần sử dụng.
- Thay đổi permissions, project visibility, TLS, storage và retention có approval/audit.
- Có quy trình thu hồi khi admin rời tổ chức hoặc nghi bị compromise.

### 5.7. Authentication không đồng nghĩa quyền pull/push

Một principal đăng nhập thành công có thể bị `denied` khi truy cập repository không được cấp. Positive test và negative test phải dùng **principal thật trong sandbox** và ghi operation/scope. Không kết luận authorization đúng chỉ vì `/v2/` trả về response mong đợi; endpoint/version có thể cho phép anonymous ping mà không cho pull private image.

## 6. TLS, DNS, CA và endpoint trust

### 6.1. HTTPS là baseline

Registry credentials và image content phải được truyền qua TLS. TLS cung cấp confidentiality/integrity của channel và xác thực server theo certificate chain/hostname khi client kiểm tra đúng. Nếu client dùng `--insecure`, tắt certificate verification hoặc cấu hình registry thành insecure endpoint, attacker trên đường truyền có thể giả registry hoặc quan sát/đánh cắp credentials.

Không hướng dẫn cấu hình HTTP không mã hóa cho môi trường dùng thật. Nếu một sandbox cô lập cần minh họa HTTP để học protocol, chỉ dùng dữ liệu giả, không có credential thật, không routable ra mạng ngoài và phải tắt sau lab.

### 6.2. Certificate và hostname

Kiểm tra:

- Registry hostname trong image reference khớp SAN của server certificate.
- Certificate còn hiệu lực, chain đến trusted root/intermediate CA.
- Client/node trust store có đúng private CA nếu registry dùng internal PKI.
- Reverse proxy/load balancer không làm mất TLS identity hoặc chuyển sai host.
- Certificate rotation có overlap/rollout plan; không để node cũ tiếp tục tin CA đã bị compromise.
- DNS records/private endpoint trỏ đúng registry và không bị tenant tùy ý sửa.

Một certificate được ký bởi CA nội bộ vẫn có thể không đúng hostname hoặc đã hết hạn. Không chỉ kiểm tra `issuer` rồi kết luận hợp lệ.

### 6.3. Private CA trên client và Kubernetes nodes

Với Docker Engine, trust store cho registry CA có thể được cấu hình theo hướng dẫn Docker host. Với containerd/CRI-O, registry host configuration và CA trust có cơ chế riêng tùy distro/version. Kubernetes Pod pull diễn ra qua kubelet/container runtime trên node; thêm CA vào container image của ứng dụng **không tự làm node tin registry**.

Một số cloud managed node pools dùng node image/credential provider được quản lý bởi provider. Hãy dùng quy trình platform owner để cài CA hoặc cấu hình credential provider; không SSH và sửa từng node production theo bài lab.

### 6.4. Reverse proxy và forwarded headers

Nếu registry ở sau ingress/reverse proxy:

- Chỉ chấp nhận forwarded headers từ trusted proxy.
- Đồng bộ external URL/hostname và token service realm.
- Bảo vệ registry API và token service cùng mức TLS.
- Tránh proxy rewrite path/scope hoặc cache authenticated responses sai cách.
- Đặt body-size/timeouts phù hợp upload layers; theo dõi partial uploads.
- Không để admin console hoặc metrics endpoint public ngoài policy.

Lỗi proxy có thể gây `401`, redirect loop, token realm sai, blob upload failures hoặc client gọi nhầm endpoint. Không giải quyết bằng tắt TLS verification.

### 6.5. Certificate rotation

Một kế hoạch thay CA/certificate:

1. Xác định registry endpoints, proxies, clusters, CI runners và scanner clients.
2. Phân phối CA mới song song với CA cũ theo overlap window.
3. Cài leaf certificate mới có SAN đúng và chain hợp lệ.
4. Kiểm tra client trust từ tất cả node pools/runner classes.
5. Thu hồi certificate/CA cũ theo lịch.
6. Audit handshake failures và client versions; không giữ CA cũ vô thời hạn.

Private key của TLS server cần hạn chế người đọc, lưu trong secret manager/HSM nếu có, backup an toàn và rotation khi compromise.

### 6.6. TLS không thay authorization

TLS xác thực endpoint và bảo vệ channel, không chứng minh user được phép push image. Một attacker có token hợp lệ vẫn có thể push nếu registry authorization cấp quyền quá rộng. Cần kiểm tra TLS và RBAC bằng hai bộ controls riêng.

## 7. Quản lý credentials và secrets cho registry

### 7.1. Secret lifecycle

```mermaid
flowchart LR
  I["Identity/robot provisioned"]
  G["Scoped permissions + expiry"]
  S["Secret manager / federation"]
  U["CI or node consumes credential"]
  A["Audit usage + alerts"]
  R["Rotate / revoke"]
  I --> G --> S --> U --> A --> R
  R --> G
```

Một secret cần owner, purpose, scope, issuer, creation time, expiry, last-used, storage location, consumers, rotation procedure và revoke procedure. Nếu không biết một token đang được workload nào dùng, việc thu hồi có thể làm gián đoạn toàn bộ deployments.

### 7.2. Nơi lưu an toàn

Ưu tiên:

1. Federated short-lived identity nếu platform hỗ trợ.
2. CI secret store/enterprise secret manager với access policy theo pipeline.
3. KMS/HSM-backed secret or signing service cho keys cần bảo vệ cao.
4. Kubernetes Secret được cấp qua controlled deployment/external secret integration nếu cần cho image pull.
5. Local credential helper trong developer workstation thay vì lưu plaintext khi có thể.

Không commit credentials vào Git, Helm values, ConfigMap, Dockerfile, build args hoặc `.env` trong image context. Không gửi secret vào shell history hoặc command argument. `--password-stdin` có thể tránh password xuất hiện trực tiếp trong command line, nhưng **không** tự bảo vệ file credential store, CI logs, environment hoặc process memory.

### 7.3. Docker login và credential store

Ví dụ trong một developer sandbox đã được cấp:

```bash
# Password/token phải được lấy từ secret manager và đưa qua stdin an toàn.
# Không thay PLACEHOLDER bằng token trong tài liệu hoặc Git.
read -s REGISTRY_TOKEN
printf '%s' "$REGISTRY_TOKEN" | docker login registry.corp.example \
  --username "$REGISTRY_USER" --password-stdin
unset REGISTRY_TOKEN
```

Đây là minh họa thao tác. Shell/process environment và credential storage behavior tùy platform. Docker có thể lưu credentials trong config hoặc credential helper; cần kiểm tra helper được cấu hình và file permissions. Không dùng tài khoản admin.

### 7.4. CI secret masking không phải secret manager

Masked variables hữu ích nhưng có thể lộ qua:

- `set -x`, verbose/debug logs, command echo.
- Encoding/substrings/JSON serialization.
- Build args/ENV/layers hoặc artifact caches.
- Job artifacts, test reports, crash dumps.
- Forked/untrusted workflows và compromised runners.

Tắt shell tracing cho bước secret, scope secret theo protected environment, isolate runner, giới hạn workflow permissions, không chạy untrusted PR với production credentials.

### 7.5. Kubernetes Secret cho image pull

Nếu cluster không có node credential provider/workload identity tích hợp, `kubernetes.io/dockerconfigjson` Secret có thể được dùng làm `imagePullSecret`. Secret:

- Phải nằm **cùng namespace** với Pod tham chiếu nó.
- Chỉ chứa credential pull-only.
- Chỉ cấp cho workload/ServiceAccount cần thiết.
- Được tạo/rotate qua secure deployment/secret manager.
- Có encryption at rest trong Kubernetes control plane và RBAC tối thiểu.
- Không được in ra bằng `kubectl get secret -o yaml` trong logs/lab.

Base64 encoding trong Kubernetes Secret không phải encryption. Cần encryption at rest, KMS integration nếu có, RBAC, audit, backup protection và rotation.

### 7.6. Image pull Secret không phải application Secret

Image pull credential được kubelet/container runtime dùng để lấy image; nó không nên được mount vào app container. App không cần biết password registry để chạy. Tách `imagePullSecrets` trong Pod spec/ServiceAccount khỏi `volumes`/`env` của ứng dụng.

### 7.7. Credential providers và managed identity

Một số Kubernetes/cloud platforms hỗ trợ kubelet credential provider plugin hoặc cloud workload identity để cấp credentials theo image/registry/node/workload. Cơ chế này có thể tránh lưu long-lived pull secrets trong namespace, nhưng trust policy/node permissions phải được kiểm tra. Không giả định mọi cluster hỗ trợ plugin hoặc OIDC federation giống nhau.

### 7.8. Rotation có kiểm soát

Rotation thực hiện theo trình tự:

1. Tạo identity/token mới với cùng hoặc hẹp hơn scope.
2. Cập nhật secret manager/CI/Kubernetes references.
3. Xác minh push/pull của đúng consumer.
4. Thu hồi credential cũ.
5. Kiểm tra audit để xác nhận token cũ không còn hoạt động.
6. Cập nhật inventory, expiry và incident playbook.

Nếu credential bị compromise, ưu tiên revoke theo incident severity; có thể cần containment khẩn cấp trước khi replacement hoàn tất. Không giữ token cũ hoạt động vô hạn chỉ để tránh downtime.

### 7.9. Secrets trong build process

Không dùng Dockerfile `ARG REGISTRY_PASSWORD` hay `ENV REGISTRY_TOKEN=...` để truyền secret. BuildKit secret mounts hoặc CI-native secret integration có thể cấp secret trong một build step mà không lưu nó vào image layer theo intended behavior; tuy vậy script/build process vẫn có thể log hoặc copy secret ra output. Chỉ cấp đúng secret, đúng step, đúng thời gian và audit build runner.

### 7.10. Kiểm tra lộ lọt credential

Kiểm tra secret leakage trên Git history, build logs, artifacts, image layers, cache, Helm release metadata và Kubernetes audit theo quyền được cấp. Nếu tìm thấy token, coi như compromised: revoke/rotate, đánh giá last-used/scope, xem push/pull/delete activity và downstream images. Xóa file khỏi commit mới không tự thu hồi credential đã bị lộ trong history/caches.

## 8. Cấu hình quyền registry: một quy trình có thể audit

### 8.1. Chuẩn bị trước khi tạo robot

- Chọn project/repository và owner.
- Liệt kê consumers/producers và image lifecycle.
- Xác định push/pull/list/delete/scan/sign/promote operations.
- Xác định có cần pull base images từ project khác không.
- Kiểm tra permission granularity của registry version.
- Chọn human SSO groups và robot/workload identities.
- Ghi expiration, rotation, audit và incident owner.

### 8.2. Quy trình tham khảo cho Harbor

1. Platform admin tạo project private cho team/environment.
2. Gán owner group và human members theo role phù hợp.
3. Tạo robot account trong đúng project với actions tối thiểu cho CI.
4. Tạo robot riêng pull-only cho production cluster/workload.
5. Nếu scanner/SBOM/signing cần identity riêng, cấu hình tích hợp theo permission matrix đúng version; không reuse CI push token.
6. Đặt expiration và lấy secret một lần theo UI/API behavior.
7. Lưu secret vào vault/CI secret store.
8. Kiểm tra positive/negative requests bằng sandbox.
9. Bật audit/alerts và review last-used.
10. Ghi exception/owner và schedule rotation.

Tên menu/API thay đổi giữa Harbor versions. Không chạy lệnh quản trị hoặc API mutating trên production chỉ dựa vào các bước mô tả này; dùng change management của platform.

### 8.3. Registry Distribution đơn giản

Docker Distribution Registry có thể triển khai với TLS và cơ chế authentication/token service; bản thân registry cơ bản không có đầy đủ project/robot/RBAC features như một sản phẩm quản trị registry chuyên dụng. Nếu dùng htpasswd/basic auth, cần hiểu scope của auth layer và không nhầm một danh sách user/password với authorization granular. Để đạt least privilege có thể cần external token authorization service hoặc gateway/policy layer có kiểm chứng.

Không bật public read/write hoặc dùng một credential chung làm giải pháp tạm thời. Nếu registry không hỗ trợ granular permissions, hãy cân nhắc product/architecture khác thay vì tuyên bố đạt least privilege bằng cấu hình không có khả năng biểu diễn nó.

### 8.4. Test access matrix

| Principal | Target | Operation | Expected |
|---|---|---|---|
| `ci-orders-build` | `orders-dev/orders-api` | Push unique test tag | ALLOW |
| `ci-orders-build` | `orders-prod/orders-api` | Push | DENY |
| `ci-orders-build` | `payments-prod/payment-api` | Push | DENY |
| `ci-orders-build` | `orders-dev/orders-api` | Delete repository | DENY |
| `orders-k8s-pull` | `orders-prod/orders-api` | Pull known digest | ALLOW |
| `orders-k8s-pull` | `orders-prod/orders-api` | Push | DENY |
| `orders-k8s-pull` | `payments-prod/payment-api` | Pull | DENY |
| `orders-scan` | `orders-dev/orders-api` | Pull/read layers | ALLOW |
| `orders-scan` | `orders-dev/orders-api` | Push image | DENY |
| `orders-developer` | Project settings/users | Admin change | DENY unless owner role |

Các test deny phải được thực hiện trong sandbox với data giả. Không thử operation destructive trên registry production để xác minh rằng quyền bị chặn.

### 8.5. Một số lưu ý về Harbor roles

Nếu role Developer có thể push và pull nhưng không thể delete, điều đó có thể đủ cho CI builder nhưng không đủ cho scanner read-only. Nếu role không phân tách push/pull, tạo robot scopes/project boundary hoặc dùng token service policy. Không cấp Project Admin cho CI chỉ để giải quyết một lỗi permission.

### 8.6. Tách admin plane và data plane

Admin UI/API nên được giới hạn network/user groups riêng với registry data plane nếu sản phẩm hỗ trợ. Một client cần pull blobs không cần truy cập cấu hình system settings. Metrics, database console, storage console và backup endpoints cũng là các bề mặt quản trị nhạy cảm.

### 8.7. Quy tắc naming và ownership

Tên principal nên biểu đạt mục đích, ví dụ `robot-orders-ci-dev`, `robot-orders-prod-pull`, `robot-orders-scan`. Tên không thay permission scope; mỗi identity vẫn phải có owner, expiry, consumer inventory và audit trail.

## 9. CI build và push image: producer identity đúng phạm vi

### 9.1. Luồng build tham khảo

```mermaid
flowchart TD
  SRC["Trusted source commit"]
  CI["Isolated CI runner"]
  BUILD["Build image"]
  TEST["Unit / config / secret checks"]
  SCAN["Scan image + generate SBOM"]
  SIGN["Sign digest / provenance"]
  PUSH["Push to dev registry project"]
  GATE{"Policy and approval"}
  PROMOTE["Promote same digest"]
  PROD["Production registry project"]
  SRC --> CI --> BUILD --> TEST --> SCAN --> SIGN --> PUSH --> GATE
  GATE -->|"Approved"| PROMOTE --> PROD
  GATE -->|"Rejected"| HOLD["Quarantine / remediation"]
```

Thứ tự scan/sign/push có thể thay đổi theo toolchain. Một số hệ thống cần push để scanner/attestor đọc artifact; khi đó registry project ban đầu nên là quarantine/staging và quyền promote được tách. Điều quan trọng là artifact identity (digest) và evidence phải được nối xuyên suốt.

### 9.2. CI identity

CI runner chỉ nhận identity khi workflow được tin cậy:

- Protected branch/tag/environment và reviewer approvals.
- Job permissions giới hạn, untrusted pull requests không nhận production secrets.
- Runner ephemeral/isolated, workspace cleanup và network egress policy.
- Robot/workload identity chỉ push vào build project.
- Pull base image chỉ từ allowlisted repositories.
- Không có registry admin, delete, retention hoặc project management permissions.

Nếu CI build một project có quyền pull base images ở `platform-base`, hãy cấp pull riêng ở project đó. Không cấp quyền push vào base-image project chỉ để build app.

### 9.3. Ví dụ pipeline pseudo-YAML

```yaml
# PSEUDOCODE — syntax phải điều chỉnh theo CI platform.
jobs:
  build:
    permissions:
      source_read: true
      registry_push: "orders-dev/orders-api"
    secrets:
      registry_credential: "injected-at-runtime-from-secret-store"
    steps:
      - checkout_protected_commit
      - validate_dockerfile_and_manifests
      - build_image_without_embedding_secrets
      - scan_image_and_generate_sbom
      - push_unique_build_reference
      - record_digest_and_build_provenance
      - request_signing_attestation
      - publish_release_evidence
```

Đây là workflow logic, không phải file có thể chạy ngay. Không khai báo literal secret value. CI syntax và permission model khác nhau giữa GitHub Actions/GitLab/Jenkins/Buildkite/cloud pipelines.

### 9.4. Push tag duy nhất

Build output nên dùng tag không đụng nhau, ví dụ commit SHA/build ID, nhưng tag vẫn mutable trừ khi registry enforce immutability. Ghi digest trả về từ push và dùng digest đó làm artifact identity cho scan/sign/promotion.

Không dùng `latest` làm định danh release. Tag có thể hữu ích cho human navigation, còn digest xác định bytes chính xác.

### 9.5. Không push thẳng production từ untrusted build

Pull request từ fork/untrusted branch có thể chạy build/test nhưng không nhận production push/signing credentials. Build artifact có thể được giữ trong ephemeral/quarantine project hoặc không push. Protected release workflow nhận digest đã review, kiểm tra evidence và promote bằng identity riêng.

### 9.6. Push và delete

CI cần push image layers/manifests, không cần xóa repository. Cleanup nên là lifecycle job riêng có policy retention, owner và audit. Nếu registry API/role gộp push và delete, dùng scope/project boundary hoặc external authorization; nếu không tách được, ghi limitation và không tuyên bố delete permission đã bị loại.

### 9.7. Multi-architecture images

Một tag có thể trỏ tới OCI index/manifest list chứa nhiều architecture manifests. Scan/sign/promotion cần xử lý index và platform-specific child manifests theo toolchain. Ghi digest của index và digest children khi cần; không giả định scanner một platform đã scan tất cả variants.

### 9.8. Build cache

Build cache có thể chứa source-derived artifacts và metadata nhạy cảm. Tách cache theo trust boundary; untrusted PR không ghi vào cache được dùng bởi protected release nếu không có integrity controls. Cache push/pull rights không nhất thiết trùng image repository rights; kiểm tra storage backend và CI cache access riêng.

## 10. Kubernetes pull-only: cấp credential đúng namespace

### 10.1. Nguyên tắc

Kubernetes cần registry credentials để node/container runtime pull image private. **Application container không cần registry password.** Credentials được dùng trong image pull flow; Pod không nên mount chúng thành env/file.

Ưu tiên:

1. Node/cloud workload credential provider nếu supported và scope tốt.
2. Kubelet credential provider plugin/managed identity theo platform.
3. `imagePullSecrets` pull-only với Secret cùng namespace.

Chọn theo cluster support và security model; không giả định `imagePullSecrets` là cơ chế duy nhất.

### 10.2. Ví dụ Pod tham chiếu pull secret

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: private-image-example
  namespace: orders-prod
spec:
  imagePullSecrets:
    - name: orders-registry-pull
  containers:
    - name: api
      image: registry.corp.example/orders-prod/orders-api@sha256:REPLACE_WITH_APPROVED_DIGEST
      imagePullPolicy: IfNotPresent
```

Manifest này chỉ tham chiếu Secret có sẵn trong cùng namespace; không chứa credentials. Digest placeholder phải được thay bởi digest đã xác minh trong một môi trường được phê duyệt trước khi triển khai.

### 10.3. Tạo Secret: không đưa token vào command line

Trong lab, nên tạo pull secret bằng UI/secret manager/secure deployment workflow được platform cấp. Tránh đưa password trực tiếp vào:

- `kubectl create secret docker-registry ... --docker-password=...`
- shell history hoặc process arguments.
- YAML manifest commit vào Git.
- CI logs hoặc terminal recording.

Nếu buộc phải dùng CLI, dùng quy trình đã được tổ chức phê duyệt để truyền credential an toàn qua stdin/secret store, kiểm soát file/terminal/logging và không lưu command có giá trị secret vào history. Không in lại Secret sau khi tạo.

### 10.4. Gắn pull secret vào ServiceAccount

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-runtime
  namespace: orders-prod
imagePullSecrets:
  - name: orders-registry-pull
```

Pod dùng ServiceAccount này có thể kế thừa imagePullSecrets theo Kubernetes semantics nếu Pod không khai báo riêng. Kiểm tra persisted Pod và service account sau admission. Không gắn credential pull vào `default` ServiceAccount toàn namespace nếu không phải mọi workload đều cần quyền đó.

### 10.5. Scope của Secret

Kubernetes Secret có namespace scope; Pod chỉ tham chiếu Secret trong namespace của nó. Nhưng principal có quyền đọc Secrets qua Kubernetes API hoặc node compromise có thể mở rộng exposure. RBAC cần giới hạn `get/list/watch secrets`, encryption at rest, audit và access policy. Secret type `kubernetes.io/dockerconfigjson` xác nhận format, không chứng minh credential chỉ pull-only; quyền thật do registry quyết định.

### 10.6. Một Secret có thể chứa nhiều registry auth entries

Docker config JSON có thể chứa nhiều auth entries/credential helpers; tránh gộp nhiều registry/project vào một Secret nếu workloads không cần tất cả. Càng nhiều credentials trong cùng object, blast radius khi Secret bị lộ càng rộng. Thiết kế Secret per trust boundary và review consumers.

### 10.7. Image pull policy

`IfNotPresent`, `Always` và `Never` ảnh hưởng cách kubelet kiểm tra/kéo image; không thay digest pinning, signature verification hoặc registry auth. Với digest-pinned images, content identity rõ ràng hơn. Tag mutable kết hợp cache có thể làm behavior khó dự đoán; cần rollout/pull policy theo release strategy.

### 10.8. Debug image pull errors

Phân loại:

| Lỗi | Kiểm tra |
|---|---|
| `ImagePullBackOff` | Event trước đó, auth/TLS/network/name/tag/digest |
| `unauthorized` | Credential source, token expiry, issuer/audience, registry endpoint |
| `denied` | Project/repository/action scope, pull permission |
| `x509: certificate signed by unknown authority` | Node runtime trust store/private CA |
| `certificate is valid for ...` | Hostname/SAN/DNS/proxy |
| `manifest unknown` | Repository/tag/digest/replication status |
| `no matching manifest` | OS/architecture and OCI index variants |
| timeout/DNS failure | Node egress, private DNS, firewall, endpoint health |

Không chữa lỗi TLS bằng `insecureSkipVerify`; không cấp admin để chữa `denied`; không paste credentials vào issue.

### 10.9. Node pull identity và workload identity khác nhau

Trong một số cluster, kubelet/container runtime dùng node identity hoặc credential provider; trong các cluster khác, Pod `imagePullSecrets` cung cấp auth. Cloud workload identity cho **app process sau khi container chạy** không nhất thiết tự được dùng cho image pull trước khi Pod start. Phải xác định chính xác ai thực hiện pull trong kiến trúc.

### 10.10. Pull-only negative tests

Trong sandbox, xác minh:

- Pull approved image/digest thành công.
- Push tới cùng repository bị từ chối.
- Pull repository khác team bị từ chối.
- Token hết hạn bị từ chối sau expiry.
- Secret không xuất hiện trong app environment/volume.
- Pod trong namespace khác không tham chiếu được Secret của namespace hiện tại.

Không thực hiện test push/delete trên production; dùng repository/tag fixture và principal riêng.

## 11. Vulnerability scanning, SBOM và policy gates

### 11.1. Scanner identity

Scanner cần đọc image manifest/layers, có thể cần ghi scan report vào registry hoặc external vulnerability platform. Hãy xác định:

- Có cần quyền pull/read layer không?
- Scan report lưu ở registry, database scanner hay CI artifact?
- Scanner có cần quyền push artifact SBOM không?
- Scanner có thể xóa/tag/overwrite image không?
- Credential được dùng bởi service account nào và có scope project nào?
- Scanner database/feed được cập nhật và scan results được gắn digest thế nào?

Scanner thông thường không cần image push hoặc registry admin. Nếu integration bắt buộc một quyền rộng hơn, ghi rõ limitation và tách service/project.

### 11.2. Scan theo digest, không chỉ tag

Một tag có thể thay đổi giữa lúc scan và deploy. Kết quả scan phải gắn image digest, scanner/version, vulnerability database timestamp, platform/architecture và policy threshold. Nếu cùng tag trỏ digest khác, scan result cũ không còn chứng minh image mới.

### 11.3. SBOM là artifact cần quản lý

SBOM mô tả components/dependencies của artifact theo format như SPDX hoặc CycloneDX. Để dùng có hiệu quả:

- Gắn SBOM với image digest chính xác.
- Ghi tool/version, build source/commit và timestamp.
- Lưu cùng registry/project hoặc evidence store được bảo vệ.
- Kiểm tra completeness (OS packages, language deps, vendored components, multi-arch).
- Không đưa proprietary source paths/secrets vào metadata không cần thiết.
- Cho scanner/security team read access; không cấp quyền xóa cho mọi consumer.

SBOM không tự chứng minh artifact an toàn hoặc không có dependency bị khai thác. Nó giúp inventory và triage khi vulnerability xuất hiện.

### 11.4. Policy gate ví dụ

```yaml
# Policy intent only; actual schema depends on scanner/CI platform.
image_policy:
  subject: "sha256:APPROVED_DIGEST_PLACEHOLDER"
  require:
    - vulnerability_scan_complete
    - sbom_attached
    - source_provenance_present
    - signature_verified
  block_if:
    critical_vulnerabilities_unmitigated: true
    high_vulnerability_overdue: true
    unknown_source: true
    unsigned_artifact: true
  exceptions:
    owner_required: true
    reason_required: true
    expires_at_required: true
```

Threshold phải theo risk appetite, exploitability, exposure, compensating controls và remediation SLA. Không tạo một ngưỡng CVE cố định cho mọi base image/workload mà không xét context.

### 11.5. Quét nhiều thời điểm

Một image được scan sạch tại build time có thể có CVE mới sau vài tuần. Lịch scan cần:

- Scan tại build/push hoặc trước promotion.
- Re-scan định kỳ theo registry inventory/digest.
- Trigger scan khi vulnerability feed/database cập nhật.
- Re-scan khi image base/dependency changes.
- Theo dõi exception expiry/remediation SLA.

Không coi kết quả scan cũ là vĩnh viễn.

### 11.6. Registry scan result và external reports

Một số registry như Harbor có scanner integration; khả năng auto-scan, report access và policy gates tùy release/configuration. Có thể dùng scanner ngoài registry (Trivy/Grype/Clair hoặc service khác) nhưng cần gắn report với digest, protect result store và tách scanner credentials khỏi push identity. Không giả định registry có thể tự enforce mọi scan threshold.

### 11.7. Quarantine

Artifacts chưa scan, unsigned hoặc có policy violations có thể ở project quarantine/staging, không được promote. Quarantine cần:

- Read/write identities riêng.
- Không có automatic production replication.
- Retention/cleanup có approval.
- Audit mọi move/tag changes.
- Quy trình release sau remediation/re-scan.

Không xóa artifact ngay nếu cần điều tra hoặc chứng minh build provenance.

## 12. Signing, provenance và xác minh artifact

### 12.1. Signature gắn với digest

Image signature xác thực artifact digest theo trust model/signing system. Khi tag thay đổi nhưng digest không đổi, signature cho digest vẫn gắn đúng bytes; khi tag trỏ digest mới, signature cũ không chứng minh image mới. Luôn xác minh signature đối với digest thực được deploy.

### 12.2. Tách signing identity

Signing key/identity có giá trị cao hơn một robot push token. Nên:

- Dùng key trong KMS/HSM hoặc signing service khi phù hợp.
- Hạn chế ai/CI workflow được yêu cầu ký.
- Gắn claims/provenance với source repo, commit, builder identity và workflow.
- Có transparency/audit logs nếu hệ sinh thái hỗ trợ.
- Rotate/revoke trust roots theo incident procedure.
- Không đặt private signing key trong Docker image, source repo hoặc shared CI runner.

Một signer không cần quyền admin registry; nó cần quyền ký/attest và publish signature artifact theo cơ chế cụ thể.

### 12.3. Provenance

Build provenance mô tả nguồn, builder, invocation, materials/dependencies và cách tạo artifact. Kiểm tra:

- Source repository/commit được tin cậy.
- Builder identity đúng protected workflow.
- Materials/base image digests pin chính xác.
- Build parameters và external inputs được ghi.
- Provenance gắn với digest đã push.
- Verifier policy tin đúng issuer/subject/workflow.

Provenance có thể được tạo bởi builder hoặc attestor; không tin metadata do untrusted actor tự khai nếu không có chữ ký/trust chain.

### 12.4. Verify trước promotion và admission

Policy có thể yêu cầu signature/provenance/SBOM trước khi:

1. Promote artifact vào production project.
2. Cập nhật GitOps release manifest.
3. Admission cho Pod tạo mới hoặc update image.

Admission verifier cần kiểm tra digest thực, issuer/identity/claims, trust root, signature, policy version và failure behavior. Nếu verifier không khả dụng, fail-open hay fail-closed phải được quyết định trước, test và audit; không âm thầm bỏ kiểm tra.

### 12.5. SBOM, signature và scan là ba evidence khác nhau

| Evidence | Trả lời | Không chứng minh |
|---|---|---|
| SBOM | Thành phần nào được liệt kê? | Không có lỗ hổng hoặc inventory đầy đủ |
| Vulnerability scan | Finding nào theo database/tool/version? | Không có exploit/runtime compromise |
| Signature | Digest được ký bởi trusted identity? | Source/build hoàn toàn an toàn |
| Provenance | Artifact được tạo từ đâu/bằng builder nào? | Builder/inputs không bị compromise |
| Registry audit | Ai push/pull/delete/admin? | Mọi activity đều được log nếu audit coverage thiếu |

Kết hợp nhiều bằng chứng và ghi limitations.

## 13. Tag immutability, digest pinning và promotion giữa môi trường

### 13.1. Tag mutable là vấn đề bảo mật

Tag như `latest`, `stable` hoặc `release-1` có thể bị di chuyển tới digest khác nếu registry cho phép. Một deployment manifest tham chiếu tag không cho biết bytes nào đã chạy trong mọi thời điểm. Attacker có push permission có thể ghi đè tag theo khả năng registry và policy.

### 13.2. Pin digest

```yaml
containers:
  - name: api
    image: registry.corp.example/orders-prod/orders-api@sha256:APPROVED_DIGEST_PLACEHOLDER
```

Digest placeholder phải thay bằng digest đã kiểm chứng. Pin digest giúp tham chiếu chính xác content, nhưng không tự xác minh signature hoặc security scan.

### 13.3. Immutable tags

Nếu registry hỗ trợ tag immutability, thiết lập pattern cho release tags, ví dụ version semver/release IDs; hạn chế delete/overwrite. Tuy nhiên:

- Cần xác định ai có thể thay policy immutability.
- Mutable development tags có thể vẫn được phép.
- Tag immutability không ngăn push tag mới hoặc xóa artifact nếu actor có quyền delete.
- Một số sản phẩm có precedence giữa retention/immutability rules; phải test.
- Digest vẫn là identity mạnh hơn tag.

### 13.4. Promote cùng digest

Quy trình tốt:

1. CI push image vào dev/quarantine project.
2. Lưu digest, SBOM, scan result, provenance, signature.
3. Reviewer/automated policy xác minh release criteria.
4. Promotion bot copy/promote **cùng digest** vào staging/production project theo registry feature.
5. Verify destination digest sau promotion.
6. Update GitOps manifest bằng digest đã approved.
7. Admission kiểm tra signature/trust policy nếu được cấu hình.

Không rebuild lại image khi promote nếu mục tiêu là giữ artifact bytes đã kiểm chứng. Nếu phải rebuild, đó là artifact mới và cần scan/sign/provenance lại.

### 13.5. Replication khác promotion

Replication đồng bộ image/artifact giữa registries/regions theo rule; promotion là quyết định đưa artifact qua trust environment. Replication không tự chứng minh artifact đã được approve. Destination registry credentials và replication filters phải được scope/monitor.

### 13.6. Pull-through cache

Cache giúp giảm tải upstream nhưng có rủi ro:

- Upstream tag mutable và cache freshness.
- Cache credentials có quyền pull upstream.
- Namespace/project collisions.
- Artifact nguồn chưa được scan/sign.
- Cache data retention và deletion semantics.

Chỉ cache allowlisted upstreams, verify digest/signature và không cho untrusted workloads ghi cache tin cậy.

### 13.7. Rollback

Rollback cần một digest trước đó đã được lưu/giữ bởi retention policy. Nếu cleanup xóa image cũ, rollback có thể không thực hiện được. Retention phải cân bằng storage cost với recovery/forensics; image production đã deploy thường cần thời gian giữ tối thiểu được định nghĩa.

## 14. Audit, monitoring và phát hiện hành vi bất thường

### 14.1. Những sự kiện cần log

- Authentication success/failure, token issue/expiry/revocation.
- Authorization allow/deny theo principal/resource/action.
- Push/pull manifest/blob và digest/tag.
- Tag overwrite/delete, artifact/repository/project deletion.
- Robot account creation/rotation/revocation.
- Human group/role/SSO mapping changes.
- Project visibility, retention/immutability/replication/webhook policy changes.
- TLS certificate/CA/proxy configuration changes.
- Scan/SBOM/signature/provenance publish/verify outcomes.
- Admin console/API access và break-glass usage.

Log cần principal, source, timestamp, project/repository, action, digest/tag và result; không log token/password/secret payload.

### 14.2. Alert examples

| Tín hiệu | Mức độ | Phản ứng |
|---|---|---|
| CI push ngoài protected branch | High | Verify workflow/actor/digest |
| Pull từ principal chưa inventory | Medium/High | Verify owner/source/scope |
| Pull nhiều project khác thường | High | Review token scope/possible exfiltration |
| Production tag overwrite | Critical | Quarantine digest, verify consumers |
| Robot secret rotated/revoked unexpectedly | High | Check admin audit/change approval |
| Admin login/break-glass unusual | High | Verify MFA/session/source |
| Failed auth spike | Medium | Check token expiry/misconfiguration/abuse |
| Retention/immutability disabled | Critical | Restore policy and audit actor |
| Certificate nearing expiry | Operational | Rotate before outage |
| Registry storage/replication failures | Operational/Security | Validate integrity and availability |

Alert thresholds phải được tune theo workload, time zone, normal CI patterns và incident severity; không gửi raw credentials trong alert.

### 14.3. Audit retention và tamper resistance

Đẩy audit tới centralized log platform có access controls, retention, integrity protections và alert khi collector dừng. Registry admin không nên có thể âm thầm xóa toàn bộ independent audit history. Ghi source health, dropped events và clock synchronization.

### 14.4. Registry metrics

Theo dõi:

- Request rates, latency, error codes.
- Storage capacity, blob growth, garbage collection health.
- Upload/download bandwidth, partial uploads.
- Token/authentication service availability.
- Replication lag/failures.
- Scanner queue and database/feed freshness.
- Certificate expiry và TLS handshake errors.
- Robot accounts không hoạt động, credential age/expiry.

Không expose metrics endpoint public nếu không có lý do và controls.

### 14.5. Pull anomaly không tự chứng minh data theft

Pull image là hành vi hợp lệ của nodes/scanners/CI. Một burst pull có thể do scale-out, cache miss hoặc deployment rollout. Điều tra phải nối principal, source IP/node/runner, repository/digest, volume/time, change event và business context. Không kết luận exfiltration chỉ từ số bytes.

### 14.6. Audit và privacy

Image names, project names, build metadata, internal hostnames và user IDs có thể nhạy cảm. Giới hạn người xem logs, retention và export; report cho developer chỉ cần findings liên quan project, không expose credentials hoặc audit của team khác.

## 15. Retention, garbage collection, backup và recovery

### 15.1. Retention policy

Retention có thể xóa untagged images, stale tags hoặc artifacts cũ theo rule. Thiết kế policy cần xem:

- Production images còn được workloads tham chiếu.
- Digest phục vụ rollback và disaster recovery.
- SBOM/signature/provenance evidence.
- Quarantine/forensic artifacts.
- Compliance retention và data residency.
- Multi-arch manifest/index relationships.
- Replication destinations và retention differences.

Không chạy garbage collection hoặc cleanup destructive như lab. Thử retention rule trên sandbox với dữ liệu giả, có dry-run/preview nếu sản phẩm hỗ trợ.

### 15.2. Garbage collection

Garbage collection có thể dọn blobs không còn được manifest/tag tham chiếu; implementation và online/offline constraints khác nhau. Nếu chạy sai trình tự hoặc trong lúc upload/pull, có thể làm gián đoạn registry. Tuân thủ runbook/version docs của registry và backup trước maintenance lớn.

### 15.3. Backup

Backup plan gồm:

- Database/metadata và configuration.
- Object storage/blobs/manifests/artifacts.
- TLS certificate references/CA config (private keys bảo vệ riêng).
- Robot/identity mapping và project policies (secrets không đưa vào bản backup không mã hóa).
- Audit logs/scan results nếu cần phục hồi.
- Signing trust roots/public keys; private signing keys theo KMS/HSM policy.

Mã hóa backup, phân quyền restore, test restore và ghi RPO/RTO. Một backup có dữ liệu nhưng không có keys/metadata cần thiết có thể không phục hồi được registry.

### 15.4. Replication và disaster recovery

Replication có thể đồng bộ content nhưng không tự đồng bộ mọi project policy/users/robot secrets/retention settings. Kiểm tra destination authorization, digest equality, signature/SBOM presence, policy configuration và network isolation. Sau failover, client endpoint/certificate/DNS/credential trust phải được verify.

### 15.5. Quota và abuse resistance

Project quotas, upload size limits, rate limits, request timeouts và resource limits giúp tránh một team/attacker làm đầy storage hoặc làm registry quá tải. Các limits không nên phá release hợp lệ; test trong staging và monitor rejection metrics.

### 15.6. Restore phải kiểm chứng integrity

Sau restore:

1. Verify registry health/DB consistency.
2. Check manifest/blob availability cho known digests.
3. Compare digest với backup inventory.
4. Verify signature/SBOM/provenance references.
5. Check project roles/robot scopes/expiry.
6. Verify TLS and private CA trust from representative clients.
7. Test pull-only and push-only identities.
8. Confirm audit collector and retention policy.

Không kết luận DR pass chỉ vì web UI mở được.

## 16. Tích hợp registry vào toàn bộ chuỗi DevSecOps

### 16.1. End-to-end lifecycle

```mermaid
flowchart TD
  A["Source commit + review"]
  B["Isolated build + base-image pull"]
  C["Image config / Dockerfile / secret scan"]
  D["Push to quarantine project"]
  E["Scan digest + SBOM"]
  F["Provenance + signature verification"]
  G{"Release policy"}
  H["Remediate / hold"]
  I["Promote same digest"]
  J["Deploy by digest to Kubernetes"]
  K["Pull-only node identity"]
  L["Runtime security / monitoring"]
  M["Drift, audit and incident response"]
  A --> B --> C --> D --> E --> F --> G
  G -->|"Reject"| H
  G -->|"Approve"| I --> J --> K --> L --> M
```

### 16.2. Build stage

- CI identity được giới hạn push vào build/quarantine project.
- Base images được pull từ allowlisted project/upstream.
- Build secrets dùng secret mounts/CI secret store, không embedded vào layers.
- Image config/user/capabilities và Dockerfile được scan.
- Build provenance gắn source commit, builder identity và materials.
- Artifact digest được ghi lại.

### 16.3. Validate stage

- Vulnerability scan và policy threshold theo risk.
- SBOM theo digest/architecture.
- License/policy checks nếu tổ chức yêu cầu.
- Signature/provenance verification.
- Registry tag/immutability/quarantine policy.
- Exception owner/expiry nếu chấp nhận risk.

### 16.4. Promotion stage

- Promotion identity tách CI builder.
- Approval trước khi ghi vào production project.
- Giữ nguyên digest qua môi trường.
- Verify destination digest, signature và attached artifacts.
- Không copy/paste robot credentials giữa environments.

### 16.5. Deployment stage

- GitOps manifest pin digest.
- Kubernetes pull identity chỉ có read/pull.
- Secret cùng namespace hoặc credential provider scope đúng.
- TLS CA trust trên node/runtime.
- Admission verify signatures/policy nếu được cấu hình.
- Pod security controls và runtime monitoring vẫn cần riêng.

### 16.6. Operate stage

- Audit push/pull/delete/admin/identity events.
- Monitor registry availability/storage/quota/certificate.
- Re-scan images khi vulnerability feeds thay đổi.
- Theo dõi tag immutability và image digest drift.
- Rotate/revoke unused or expired credentials.
- Backup/restore/replication tests.
- Incident response cho token/key compromise và artifact tampering.

### 16.7. Vì sao push/pull cùng một registry không cần cùng credential?

Registry là shared distribution service; các clients khác nhau thực hiện actions khác nhau. CI là producer, Kubernetes node là consumer, scanner là reader, signer là trust service. Least privilege đòi credential theo action, không phải theo hostname. Cùng một registry endpoint không có nghĩa cùng một identity.

## 17. Lab A — Thiết kế registry, project và permission matrix

### 17.1. Mục tiêu

Lab A làm offline. Người học thiết kế private registry cho ba teams `orders`, `payments`, `platform` và môi trường dev/staging/prod; không cần registry server.

### 17.2. Dữ liệu giả

```text
Registry endpoint: registry.lab.example.invalid
Teams: orders, payments, platform
Environments: dev, staging, prod
Workloads:
  orders-api
  orders-worker
  payments-api
Base images:
  python-runtime
  distroless-runtime
Security services:
  scanner
  sbom-publisher
  signer
  promotion-bot
Clusters:
  orders-dev
  orders-prod
  payments-prod
```

### 17.3. Bước A1 — Vẽ project layout

Thiết kế project names và repository placement, ví dụ:

```text
platform-base/python-runtime
platform-base/distroless-runtime
orders-dev/orders-api
orders-dev/orders-worker
orders-staging/orders-api
orders-prod/orders-api
orders-prod/orders-worker
payments-prod/payments-api
security-tools/scanner
security-tools/policy-agent
```

Nếu chọn một project duy nhất, phải chứng minh có thể phân tách project/repository permission tương đương. Nếu chọn registry instance riêng cho prod, nêu network/admin/storage/trust boundaries.

### 17.4. Bước A2 — Xác định principal

Tạo danh sách:

- Human groups: registry-admins, orders-developers, release-operators.
- CI robots: orders-ci-dev, payments-ci.
- Scanner: orders-scan, payments-scan.
- Signer: release-signer.
- Promotion: orders-promote.
- Pull: orders-prod-pull, payments-prod-pull.
- Auditor: registry-audit-reader.

Mỗi principal cần owner, purpose, resource scope, actions, expiry và storage location.

### 17.5. Bước A3 — Viết quyền allow/deny

Ví dụ:

| Principal | Allow | Deny |
|---|---|---|
| orders-ci-dev | Pull platform-base, push orders-dev | Push payments/prod, delete, admin |
| orders-scan | Pull orders-dev | Push/delete/project admin |
| orders-promote | Read orders-staging, promote to orders-prod | Change global settings, manage users |
| orders-prod-pull | Pull orders-prod | Push, delete, scan policy changes |
| registry-audit-reader | Read audit/config metadata | Push/pull image content/admin |

### 17.6. Bước A4 — Threat review

Trả lời:

1. Nếu orders-ci-dev bị lộ, images nào có thể bị thay?
2. Nếu orders-prod-pull bị lộ, data nào có thể bị đọc?
3. Nếu registry-admins account bị compromise, các trust boundaries nào mất?
4. Nếu signer bị compromise nhưng push token không bị lộ, attacker có thể làm gì?
5. Nếu promotion bot có quyền delete, vì sao blast radius lớn hơn?
6. Có thể revoke một principal mà không dừng mọi teams không?

### 17.7. Deliverables

- Project/repository diagram.
- Principal × action × resource matrix.
- Exception list có owner/expiry.
- Positive/negative test cases.
- Credential lifecycle table.
- Assumptions về registry feature limitations.

### 17.8. Tiêu chí đạt

Không có shared admin token, CI và pull identity được tách, production không nhận push từ untrusted build, quyền delete hạn chế, mọi principal có owner và test deny không truy cập dữ liệu thật.

## 18. Lab B — Access-control tests trên registry sandbox

### 18.1. Điều kiện

Lab B chỉ làm trên registry sandbox do platform cấp, project/repositories chứa image synthetic. Nếu không có registry lab, dùng bảng kết quả giả ở mục 18.6. Không test destructive action hoặc đoán credentials.

### 18.2. Chuẩn bị

Platform owner tạo:

- `orders-dev` và `orders-prod` projects private.
- Robot `orders-ci-lab` có push vào orders-dev.
- Robot `orders-pull-lab` pull-only vào orders-prod.
- Repository `orders-api` với synthetic image.
- TLS certificate hợp lệ và CA trust cho client lab.
- Audit logging bật và test window được ghi.

Credentials được chuyển qua secret manager/secure channel; không paste vào file lab.

### 18.3. Positive tests

Với CI robot trong sandbox:

1. Pull approved base image từ project allowlisted nếu cần.
2. Push một unique test tag vào orders-dev.
3. Đọc manifest/digest của image vừa push.
4. Xác nhận registry audit ghi đúng principal, repository, action và result.

Với pull robot:

1. Pull known digest từ orders-prod.
2. Xác nhận token chỉ được dùng để read.
3. Xác nhận audit event có principal và source lab client.

### 18.4. Negative tests

Với CI robot:

- Push vào orders-prod phải bị deny.
- Push vào payments-prod phải bị deny.
- Delete repository/tag phải bị deny nếu không thuộc scope.
- Tạo project/robot account phải bị deny.

Với pull robot:

- Push image phải bị deny.
- Pull payments-prod phải bị deny.
- Thay retention/immutability phải bị deny.
- Truy cập admin UI/API phải bị deny.

Test deny trên repository fixture; không xóa image thật hoặc thay tag release.

### 18.5. TLS tests

Chỉ trong client sandbox, kiểm tra:

- Certificate chain và hostname đúng.
- CA không tin cậy tạo handshake failure.
- Certificate hết hạn/sai SAN được phát hiện qua kiểm tra chứng thư giả lập/endpoint test.
- Không cần tắt verification để pull.
- Registry/token realm URL dùng hostname đúng.

Không thay certificate production hoặc tạo man-in-the-middle attack để làm bài.

### 18.6. Expected result fixture

```text
Principal: orders-ci-lab
  push orders-dev/orders-api: ALLOW
  pull platform-base/python-runtime: ALLOW
  push orders-prod/orders-api: DENY
  push payments-prod/payments-api: DENY
  delete orders-dev/orders-api: DENY
  create project: DENY

Principal: orders-pull-lab
  pull orders-prod/orders-api@sha256:...: ALLOW
  push orders-prod/orders-api: DENY
  pull payments-prod/payments-api: DENY
  edit retention policy: DENY

TLS:
  trusted CA + correct SAN: PASS
  untrusted CA: REJECTED
  wrong hostname: REJECTED
```

Đây là **expected fixture**, không phải output của registry thật. Nếu thực tế registry không thể tách một action, ghi `NOT_SUPPORTED_BY_PRODUCT` và đề xuất architecture/policy boundary khác.

### 18.7. Evidence cần lưu

- Registry product/version/config reference.
- Principal ID (không phải secret), scope và permission snapshot.
- Test timestamp/client source.
- Operation/repository/digest và HTTP/registry result.
- Audit event ID.
- TLS certificate fingerprint/hostname/expiry (không lưu private key).
- Policy version và test owner.

### 18.8. Điều kiện đạt

Positive tests chỉ thành công ở đúng project, negative tests bị từ chối, TLS lỗi bị phát hiện, audit principal/action có thể correlate, credentials không lộ và không có destructive test ngoài sandbox.

## 19. Lab C — Kubernetes pull-only identity và namespace boundary

### 19.1. Mục tiêu

Lab C chứng minh Kubernetes pull credentials có scope hẹp, được sử dụng bởi kubelet/container runtime và không bị mount vào app. Chỉ thực hiện trong namespace sandbox do platform owner cấp. Nếu không có cluster, dùng fixtures và bảng kết quả mong đợi.

### 19.2. Chuẩn bị giả định

```text
Registry: registry.lab.example.invalid
Project: orders-lab
Repository: orders-api
Robot: orders-pull-lab (pull/read only)
Kubernetes namespace: orders-lab
Secret name: orders-registry-pull
ServiceAccount: orders-runtime
Image: orders-api@sha256:SYNTHETIC_DIGEST
```

Robot secret phải được tạo và chuyển qua secret manager/secure channel của lab. Tài liệu không cung cấp giá trị token hoặc lệnh có password literal.

### 19.3. Bước C1 — Kiểm tra namespace và quyền đọc

Với kubeconfig được cấp, người học chỉ hỏi quyền cần thiết:

```bash
kubectl auth can-i get pods -n orders-lab
kubectl auth can-i get serviceaccounts -n orders-lab
kubectl auth can-i get secrets -n orders-lab
```

Nếu không có quyền, dừng truy vấn; không dùng cluster-admin hoặc mượn kubeconfig. `get secrets` không cần thiết chỉ để xác nhận tên `imagePullSecret`; platform owner có thể cung cấp sanitized metadata.

### 19.4. Bước C2 — Secret reference

Manifest chỉ tham chiếu Secret, không chứa credential:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-private-image
  namespace: orders-lab
spec:
  serviceAccountName: orders-runtime
  imagePullSecrets:
    - name: orders-registry-pull
  containers:
    - name: app
      image: registry.lab.example.invalid/orders-lab/orders-api@sha256:SYNTHETIC_DIGEST
```

Đây là fixture, không deploy. Secret và Pod phải cùng namespace. Robot credential chỉ pull/read trong project orders-lab.

### 19.5. Bước C3 — Kiểm tra ServiceAccount

ServiceAccount có thể chứa `imagePullSecrets` references theo Kubernetes semantics. Xác minh Pod đã persist và ServiceAccount đúng. Không dump Secret object; xem metadata tên/type/namespace theo quyền, hoặc yêu cầu owner báo kết quả.

### 19.6. Bước C4 — Positive/negative tests

| Test | Expected |
|---|---|
| Pod sandbox pull approved digest | ALLOW |
| Pull image từ payments project | DENY |
| Dùng cùng identity push vào orders-lab | DENY |
| Đọc registry admin settings | DENY |
| Pod ở namespace khác tham chiếu Secret orders-lab | API validation/namespace reference không hợp lệ |
| App container đọc registry token qua env/volume | Không có mount; FAIL nếu xuất hiện |

Không tạo workload có image thật nếu chưa được cấp sandbox và approval.

### 19.7. Bước C5 — Kiểm tra secret handling

Evidence an toàn:

- Secret name/namespace/type, không có `data` values.
- Pod `imagePullSecrets` reference.
- ServiceAccount reference nếu dùng.
- Registry robot permission snapshot.
- Audit pull event và principal mapping.
- Evidence app container không có registry token env/volume.
- Encryption-at-rest/RBAC/audit control reference.

### 19.8. Bước C6 — Lỗi thường gặp

- Secret ở namespace khác.
- Registry hostname trong `.dockerconfigjson` không khớp image reference.
- Token hết hạn hoặc bị revoke.
- Robot thiếu pull/read action.
- Node chưa trust private CA.
- Image digest không tồn tại/replication chưa hoàn tất.
- Pull secret được gắn vào app volume thay vì imagePullSecrets.
- Kubelet credential provider và imagePullSecret precedence không được hiểu đúng.

### 19.9. Điều kiện đạt

Pull thành công trong project được cấp, push/cross-project/admin bị từ chối, Secret không lộ cho application process, TLS hợp lệ và evidence không chứa credential material.

## 20. Lab D — Tích hợp scan, SBOM, signing và promotion

### 20.1. Mục tiêu

Lab D nối registry permission với artifact trust. Người học dùng một digest synthetic, tạo scan/SBOM/signature evidence fixture, rồi thiết kế promotion từ dev sang prod. Không cần build/push image production.

### 20.2. Kịch bản

```text
Source: orders-api, protected commit 9f00... (fixture)
Build identity: orders-ci-dev
Build project: orders-dev
Image digest: sha256:IMAGE_DIGEST_FIXTURE
Scanner identity: orders-scan
Signer identity: release-signer
Promotion identity: orders-promote
Destination: orders-prod
Pull identity: orders-prod-pull
```

### 20.3. Bước D1 — Kiểm tra producer permissions

CI build principal:

- Có push vào `orders-dev/orders-api`.
- Có pull base image từ `platform-base` nếu cần.
- Không push `orders-prod`.
- Không delete repositories/tags.
- Không thay project/robot/retention policy.

Scanner chỉ đọc image và publish scan result nếu cần. Signer không được dùng chung private key với build runner.

### 20.4. Bước D2 — Scan và SBOM

Một report fixture:

```yaml
image:
  digest: "sha256:IMAGE_DIGEST_FIXTURE"
scan:
  scanner: "scanner-v1"
  database_updated_at: "2026-12-14T08:00:00Z"
  critical: 0
  high: 1
  policy: "high-remediation-sla"
  verdict: NEEDS_REVIEW
sbom:
  format: SPDX
  digest: "sha256:SBOM_DIGEST_FIXTURE"
  subject_digest: "sha256:IMAGE_DIGEST_FIXTURE"
  completeness: NEEDS_REVIEW
```

Số finding/metadata chỉ là giả lập. `NEEDS_REVIEW` vì một High finding chưa có remediation/exception evidence; không tự promote chỉ vì critical bằng 0.

### 20.5. Bước D3 — Provenance và signature

Fixture:

```yaml
subject: "sha256:IMAGE_DIGEST_FIXTURE"
provenance:
  source: "git.example.invalid/orders/orders-api"
  commit: "9f00...FIXTURE"
  builder: "trusted-ci-orders"
  protected_workflow: true
signature:
  signer_identity: "release-signer"
  verification: PASS
trust_policy: "approved-builders-v1"
```

Verification phải kiểm tra signer identity, issuer/claims, digest và trust policy thực. Một field `verification: PASS` trong fixture không phải chữ ký thực.

### 20.6. Bước D4 — Promotion decision

Chỉ promote nếu:

- Scan policy đạt hoặc exception approved còn hiệu lực.
- SBOM gắn đúng digest.
- Provenance từ trusted workflow.
- Signature verified với trust root được phê duyệt.
- Destination permission chỉ thuộc promotion bot.
- Digest sau promotion trùng digest nguồn.

Nếu có thay đổi bytes/rebuild, tạo digest mới và scan/sign lại.

### 20.7. Bước D5 — Negative tests

- CI identity không thể ghi production.
- Scanner không thể push image.
- Signer không thể thay đổi project settings.
- Promotion bot không thể delete source artifact.
- Pull identity không thể promote/push.
- Artifact unsigned hoặc wrong-signer không được promote.
- SBOM subject digest khác image digest phải FAIL.
- Scan database quá cũ phải NEEDS_REVIEW/FAIL theo policy.

### 20.8. Deliverables

- Access matrix.
- Scan/SBOM/provenance/signature evidence records.
- Decision `APPROVE`, `HOLD` hoặc `REJECT` với reason.
- Destination digest verification plan.
- Exception record nếu High finding được chấp nhận có thời hạn.

### 20.9. Điều kiện đạt

Artifact được định danh bằng digest; scanner/signer/promotion identities tách biệt; mọi evidence gắn đúng subject; negative tests được xác định; không promote chỉ dựa vào tag hoặc scan report cũ.

## 21. Lab E — Tabletop khi robot token hoặc registry bị compromise

### 21.1. Kịch bản

```text
08:00  CI robot orders-ci-dev pushes digest A to orders-dev.
08:10  Security alert: same robot pushes an unexpected tag from unknown runner.
08:12  Registry audit shows denied push to orders-prod.
08:15  A new digest B appears in orders-dev under a mutable tag.
08:20  One staging deployment references the mutable tag.
08:25  Production uses a separate pull-only identity and digest pinning.
08:30  Registry admin sees a new robot account created without a change ticket.
```

Đây là tabletop giả lập. Không có registry thật hoặc credential thật.

### 21.2. Câu hỏi điều tra

1. Robot token nào có khả năng bị compromise?
2. Digest A/B nào được push, ai là actor, từ runner/source nào?
3. Quyền deny vào production có hoạt động đúng không?
4. Mutable tag đã được staging pull ở thời điểm nào, digest nào thực sự chạy?
5. New robot account được tạo bởi ai, bằng admin identity nào?
6. Có thể revoke một token mà không ảnh hưởng pull-only cluster identity không?
7. Có signature/provenance cho digest B không?
8. Registry audit có được lưu ở independent collector không?
9. Cần quarantine tag/digest nào và giữ evidence gì?
10. Cần rotate CI, signer, admin hoặc pull credentials nào?

### 21.3. Containment plan

- Suspend/disable suspect CI robot identity theo incident authority.
- Giữ registry audit, token issue/use metadata và push/pull digest history.
- Quarantine suspect digest/tag theo policy, không xóa forensic evidence.
- Tạm dừng promotion và release workflow liên quan.
- Xác minh staging/production runtime image IDs/digests.
- Review unauthorized robot account creation và admin session.
- Rotate/reissue credentials theo scope; giữ pull identity tách nếu không bị ảnh hưởng.
- Rebuild/sign artifact từ trusted source nếu cần.
- Admission/deployment chỉ cho digest/signature đã verified.

Không tự xóa toàn bộ repository, không revoke mọi cluster credential một cách mù quáng, không force rollout khi chưa xác định digest thực đang chạy.

### 21.4. Recovery

1. Xác minh runner isolation và protected workflow.
2. Thu hồi/rotate token và xóa robot account trái phép theo approval.
3. So registry digest history với signed release inventory.
4. Verify signature/provenance/SBOM của replacement artifact.
5. Promote digest đã duyệt.
6. Rollout theo canary/availability controls.
7. Confirm pull-only identities không có push rights.
8. Kiểm tra audit/alerts, secret leak sources và credential expiry.

### 21.5. Mẫu incident record

```yaml
incident_id: REGISTRY-LAB-005
status: INVESTIGATING
suspect_identity: orders-ci-dev
confirmed_actions:
  - unexpected_push_to_orders-dev
  - denied_push_to_orders-prod
unknowns:
  - whether_staging_pulled_digest_b
  - whether_digest_b_was_signed
  - scope_of_new_robot_account
containment:
  - suspend_suspect_robot
  - freeze_promotion
  - preserve_registry_audit
  - verify_runtime_digests
evidence_owner: registry-security
approval: incident-commander
```

### 21.6. Điều kiện đạt

Phân biệt confirmed và unknown, giữ evidence, containment đúng token/repository scope, không xóa artifact trước khi bảo toàn, kiểm tra digest đang chạy và phục hồi bằng signed artifact.

## 22. Mười bốn tình huống vận hành thực tế

### Tình huống A — CI push được image nhưng không push được production

**Hiện tượng:** CI robot push thành công vào `orders-dev`, nhưng bị `denied` khi push `orders-prod`.

**Phân tích:** Đây là kết quả đúng nếu identity chỉ được cấp push vào dev. Không mở rộng thành Project Admin để bỏ lỗi.

**Xử lý:** Xác minh principal, requested repository/action, audit event và promotion flow. Nếu cần release, dùng promotion identity có approval.

### Tình huống B — Kubernetes pull thất bại với `unauthorized`

**Hiện tượng:** Pod có `ImagePullBackOff`; registry báo `unauthorized`.

**Phân tích:** Có thể token sai/hết hạn, secret sai hostname, credential provider không chạy, auth challenge/realm sai hoặc TLS/proxy issue. `unauthorized` không tự nói role nào thiếu.

**Xử lý:** Xem Pod events và source auth, namespace của Secret, expiry/issuer/audience, node trust CA và registry audit. Không dump Secret data hay cấp admin.

### Tình huống C — Registry báo `denied` dù Docker login thành công

**Hiện tượng:** Login thành công, nhưng pull `payments-prod/payment-api` bị deny.

**Phân tích:** Authentication đã thành công nhưng authorization không cấp repository action. Đây có thể là expected least-privilege result.

**Xử lý:** Xem project/repository scope và permission matrix. Chỉ xin thêm quyền khi business need/owner phê duyệt; không đổi sang admin.

### Tình huống D — Robot token dùng chung bị lộ

**Hiện tượng:** Một token CI được 20 repositories dùng; xuất hiện trong job artifact.

**Phân tích:** Attribution và containment scope kém; có thể đã bị đọc bởi nhiều actors.

**Xử lý:** Revoke/rotate token theo incident plan, kiểm audit từ thời điểm exposure, xác định images/tags/digests đã push, tạo identity riêng cho từng trust boundary và xóa secret khỏi sources sau khi rotate.

### Tình huống E — Pull-only token có thể push

**Hiện tượng:** Access test cho thấy Kubernetes pull robot push được image.

**Phân tích:** Least-privilege requirement FAIL. Có thể robot permission quá rộng hoặc registry role gộp actions.

**Xử lý:** Hạn chế permission/project scope, thay credential và chạy negative tests lại. Nếu product không tách được, dùng project/registry boundary hoặc credential broker.

### Tình huống F — Certificate private CA không được node tin cậy

**Hiện tượng:** CI runner pull được nhưng Kubernetes node báo certificate unknown authority.

**Phân tích:** CI trust store và node runtime trust store khác nhau; CA trong app image không giúp kubelet pull.

**Xử lý:** Platform owner cập nhật CA theo node/runtime support, canary test và xác minh hostname/SAN. Không bật insecure registry.

### Tình huống G — Secret nằm trong Docker image layer

**Hiện tượng:** Scan secret phát hiện credential trong layer cũ dù Dockerfile đã xóa file ở layer sau.

**Phân tích:** Xóa file ở layer mới không xóa bytes khỏi layer trước trong image history.

**Xử lý:** Coi credential compromised, revoke/rotate, rebuild image từ clean layers, quarantine digest cũ và xem pull audit. Không chỉ xóa tag rồi tuyên bố secret đã thu hồi.

### Tình huống H — Mutable tag bị ghi đè

**Hiện tượng:** `release-1.2` trước trỏ digest A, nay trỏ digest B.

**Phân tích:** Tag mutable hoặc immutability policy không áp dụng đúng. Deployment theo tag có thể pull bytes khác.

**Xử lý:** So registry audit, digest history, runtime image IDs và GitOps revisions; quarantine B nếu không approved; pin digest và enforce immutability cho release tags.

### Tình huống I — Scanner dùng push token của CI

**Hiện tượng:** Scanner integration không chạy được nên team chia sẻ CI robot credential.

**Phân tích:** Scanner chỉ cần pull/read và có thể write scan metadata; push image là quyền thừa.

**Xử lý:** Xác định exact API actions, tạo scanner identity riêng hoặc dùng report store ngoài; không reuse push token.

### Tình huống J — SBOM subject digest không khớp image

**Hiện tượng:** SBOM được attach nhưng `subject_digest` khác image digest đang promote.

**Phân tích:** SBOM không chứng minh thành phần của image hiện tại.

**Xử lý:** Chặn promotion, regenerate SBOM cho đúng digest, kiểm tra index/child manifest và artifact association.

### Tình huống K — Signer identity bị nghi compromise

**Hiện tượng:** Một image digest không được release workflow tạo nhưng có signature từ signer identity tin cậy.

**Phân tích:** Trust anchor/attestation path có thể bị lạm dụng; signature cryptographically valid không đồng nghĩa authorized build.

**Xử lý:** Suspend signer/identity theo incident authority, giữ transparency/audit records, xem issuer/subject/claims, rotate trust policy nếu cần và verify toàn bộ artifacts đã ký trong cửa sổ ảnh hưởng.

### Tình huống L — Registry retention xóa image đang cần rollback

**Hiện tượng:** Tag production cũ không còn pull được do retention/GC.

**Phân tích:** Retention policy không tính deployed digests/rollback windows hoặc replication/backup thiếu.

**Xử lý:** Restore artifact từ backup/replica đã verify, điều chỉnh keep rules cho deployed releases và test recovery. Không tắt toàn bộ GC vĩnh viễn.

### Tình huống M — Registry replication thành công nhưng project policy thiếu

**Hiện tượng:** Image digest có ở DR registry, nhưng pull robot bị deny hoặc artifact signature metadata thiếu.

**Phân tích:** Content replication không tự đồng bộ users/robot credentials/policies/metadata.

**Xử lý:** Review destination identity/permission, signatures/SBOM, policy sync và TLS; thực hiện DR test đầy đủ, không chỉ check blob presence.

### Tình huống N — Registry audit ghi pull burst

**Hiện tượng:** Một pull-only principal tải hàng trăm image trong thời gian ngắn.

**Phân tích:** Có thể scale-out/scanner/cache warmup hoặc credential misuse; bytes không tự chứng minh data theft.

**Xử lý:** Correlate source node/runner, rollout/scale events, repository/digest, owner và business purpose; nếu bất thường, scope token, preserve audit, restrict/rotate theo incident plan.

### 22.1. Bài học từ tình huống

Không nâng quyền để giải quyết mọi lỗi. Trước tiên phân biệt authentication, authorization, TLS, artifact integrity, runtime pull và storage/retention. Một negative test đúng là bằng chứng policy đang hoạt động, không phải lỗi cần bypass.

## 23. Mười lăm bài tập tự đánh giá

### Bài tập 1 — Vẽ trust boundary

Thiết kế private registry cho `orders`, `payments`, `platform` với dev/staging/prod. Vẽ human, CI, scanner, signer, promotion và Kubernetes pull identities; đánh dấu network, storage, admin plane và audit boundaries.

### Bài tập 2 — Permission matrix

Tạo ma trận principal × repository × action. Nêu ít nhất 8 negative tests và 5 positive tests. Đảm bảo CI push không thể delete hoặc thay đổi production policy; pull identity không thể push.

### Bài tập 3 — Harbor robot account

Thiết kế robot account cho CI, scanner và Kubernetes pull. Ghi project scope, permission actions, expiry, secret store, last-used, rotation và revoke plan. Xác minh mọi role theo Harbor version thay vì đoán từ tên role.

### Bài tập 4 — Registry không có granular RBAC

Một registry Distribution cơ bản chỉ có authentication đơn giản. Phân tích vì sao username/password không đủ biểu diễn least privilege. Đề xuất external token authorization service, gateway hoặc thay registry product; nêu evidence cần để chứng minh scope.

### Bài tập 5 — OIDC trust policy

Thiết kế trust policy cho CI protected workflow: issuer, audience, subject, repo, branch/environment, TTL và role. Xác định cách ngăn untrusted fork PR nhận production push/signing identity.

### Bài tập 6 — TLS và private CA

Một runner trust registry CA nhưng Kubernetes nodes không. Vẽ certificate chain, SAN, DNS, proxy và node trust store. Viết rollout/rotation plan, negative test cho wrong hostname và untrusted CA; không bật insecure mode.

### Bài tập 7 — Secrets lifecycle

Một robot token xuất hiện trong CI logs và Git history. Lập revoke/rotate plan, xác định consumers, audit scope, downstream images và cách loại secret khỏi build/cache; giải thích vì sao xóa commit mới không đủ.

### Bài tập 8 — Kubernetes pull-only

Thiết kế `imagePullSecrets`/ServiceAccount hoặc credential provider cho namespace `orders-prod`. Nêu Secret namespace scope, RBAC, encryption at rest, node CA trust và test rằng app không đọc registry credential.

### Bài tập 9 — Digest và immutable tags

Một release tag trỏ từ digest A sang B. Xác định Pods nào có thể chạy mỗi digest, audit evidence cần thu, cách pin digest, immutability pattern và rollback retention.

### Bài tập 10 — Scan/SBOM

Scanner báo 1 High, 0 Critical; SBOM subject digest khác image. Quyết định APPROVE/HOLD/REJECT, ghi remediation SLA, exception owner/expiry và evidence để scan lại.

### Bài tập 11 — Signing/provenance

Một digest có signature valid nhưng provenance từ workflow untrusted. Nêu tại sao signature alone không đủ, trust policy claims cần kiểm và cách tách signer identity khỏi CI push robot.

### Bài tập 12 — Promotion/replication

Thiết kế promote cùng digest từ dev → staging → prod, kèm verification sau copy, permissions và approval. Phân biệt replication đồng bộ content với release approval.

### Bài tập 13 — Audit/monitoring

Viết 10 audit events cần thu, 5 alerts và 5 metrics. Nêu cách bảo vệ audit khỏi admin tampering và privacy controls để không log tokens/passwords.

### Bài tập 14 — Backup/DR

Một registry mất database nhưng object storage còn; một trường hợp khác mất object storage nhưng DB còn. Phân tích vì sao mỗi trường hợp chưa đủ phục hồi, xác định backup sets, RPO/RTO và restore verification.

### Bài tập 15 — Integrated exercise

Một công ty SaaS có 3 clusters, 2 registry regions, 20 CI pipelines, Harbor, scanner, signer, GitOps và workloads pull image theo digest. Hãy:

1. Xác định project/repository layout.
2. Xây principal inventory và role scopes.
3. Thiết kế TLS/CA/DNS/private endpoints.
4. Tách robot push, scan, sign, promote và pull.
5. Tích hợp CI secret management/workload identity.
6. Pin digest, enforce tag immutability và retention.
7. Attach scan, SBOM, provenance và signature.
8. Thiết kế Kubernetes pull-only identity cho từng namespace/cluster.
9. Viết positive/negative tests cho mọi principal.
10. Xây audit, alerts, quota, replication và backup.
11. Diễn tập robot token compromise và tag overwrite.
12. Đề xuất incident containment/recovery.
13. Viết evidence report với PASS/FAIL/NEEDS_REVIEW/NOT_TESTED.
14. Xác định product limitations/compensating controls.
15. Trình bày risk acceptance và owner signoff.

**Tiêu chí đạt:** Thiết kế có thể audit; quyền admin/push/pull tách; secrets không lộ; digest và trust evidence nối xuyên suốt; negative tests được kiểm chứng; recovery/rotation có owner. Không dùng registry/cluster production trong bài.

## 24. Checklist nghiệm thu private registry least privilege

### 24.1. Ownership và architecture

- [ ] Registry product/version/endpoint/region/owner được inventory.
- [ ] Project/repository layout phản ánh team, environment, sensitivity và trust boundary.
- [ ] Production trust boundary được tách khỏi untrusted builds.
- [ ] Admin plane, data plane, storage, token service và metrics endpoint được review.
- [ ] Network ingress/egress/private DNS/firewall và client access paths được kiểm tra.
- [ ] Registry HA, capacity, quota, RPO/RTO và support model có owner.
- [ ] Project có owner, consumer list, data classification và incident contacts.

### 24.2. Identity và authorization

- [ ] Human accounts dùng named SSO/MFA khi platform hỗ trợ.
- [ ] Không có shared admin credential trong CI/Pods.
- [ ] CI push identity riêng theo trust boundary.
- [ ] Scanner identity pull/read, không có image push/delete nếu không cần.
- [ ] Signer identity/key được tách khỏi builder và registry admin.
- [ ] Promotion bot chỉ có source-read/destination-promote scope cần thiết.
- [ ] Kubernetes pull identity chỉ pull/read repository cần chạy.
- [ ] Auditor chỉ đọc metadata/audit cần thiết.
- [ ] Robot/service identities có owner, purpose, scope, expiry và last-used.
- [ ] Project/repository scope và action granularity đã được kiểm thử thực tế.
- [ ] Delete/retention/project/user-management permissions được hạn chế.
- [ ] RBAC/robot permissions được review định kỳ và khi team thay đổi.

### 24.3. TLS và network

- [ ] Registry endpoint dùng HTTPS/TLS với hostname/SAN đúng.
- [ ] Client/node trust private CA theo runtime/platform.
- [ ] Không tắt certificate verification/insecure mode trong production.
- [ ] Reverse proxy/token realm/forwarded headers được giới hạn trust.
- [ ] TLS private key được bảo vệ và có rotation plan.
- [ ] Admin UI/API/metrics/storage endpoints không public ngoài policy.
- [ ] CI, scanner và Kubernetes nodes có network route cần thiết, không mở rộng vô cớ.
- [ ] DNS/private endpoint ownership được kiểm soát.

### 24.4. Secrets và credentials

- [ ] Robot tokens không nằm trong Git/history, Dockerfile, image layers, Helm values hoặc logs.
- [ ] CI secret store/workload identity được dùng theo trust boundary.
- [ ] Credential helper hoặc approved secret store bảo vệ developer login.
- [ ] Kubernetes pull credential không được mount vào app container.
- [ ] Pull Secret cùng namespace với Pod và chỉ có pull rights.
- [ ] Kubernetes Secrets có encryption at rest/RBAC/audit theo platform.
- [ ] Không có token trong command history/arguments/debug traces.
- [ ] Expiry/rotation/revocation được test và inventory.
- [ ] Credential consumers và blast radius khi revoke đã được biết.
- [ ] Secrets trong build/cache/artifacts được scan và xử lý khi phát hiện.

### 24.5. Artifact trust

- [ ] Image được định danh bằng digest; tag mutable không là release identity duy nhất.
- [ ] Release tags immutability được cấu hình/test nếu registry hỗ trợ.
- [ ] Scan result gắn digest, scanner version và database timestamp.
- [ ] SBOM subject digest trùng image digest.
- [ ] Provenance source/builder/workflow claims được verify.
- [ ] Signature issuer/identity/trust root được verify trước promotion/deploy.
- [ ] Multi-arch index/child manifests được scan/verify phù hợp.
- [ ] Quarantine projects ngăn artifact chưa duyệt vào production.
- [ ] Promotion giữ nguyên digest hoặc scan/sign lại nếu rebuild.
- [ ] Retention giữ deployed/rollback/forensic artifacts theo policy.

### 24.6. Kubernetes deployment

- [ ] Pod image references pin approved digest.
- [ ] Node/runtime TLS trust được xác minh.
- [ ] Pull identity không có push/delete/admin rights.
- [ ] ImagePullSecrets/credential provider được scope theo namespace/cluster.
- [ ] Pod ServiceAccount và registry pull identity được phân biệt.
- [ ] Admission signature/policy verification có positive/negative tests nếu áp dụng.
- [ ] Registry credentials không được mount vào application process.
- [ ] Pull errors được phân loại theo auth, authz, TLS, DNS, digest và architecture.

### 24.7. Audit, monitoring và recovery

- [ ] Push/pull/delete/tag overwrite/project/robot/admin changes được audit.
- [ ] Audit không log passwords, raw tokens hoặc private keys.
- [ ] Audit collector độc lập, retention và integrity controls phù hợp.
- [ ] Alerts cho unexpected push, token use, admin change và policy disable.
- [ ] Metrics storage/latency/quota/replication/scanner/certificate/expiry được theo dõi.
- [ ] Backup gồm metadata, blobs, policies, evidence và secrets được bảo vệ riêng.
- [ ] Restore test xác minh digest, signatures, roles, TLS và pull/push matrix.
- [ ] Incident runbook có revoke, quarantine, preserve audit, digest inventory và recovery.

### 24.8. Test evidence và release gate

- [ ] Positive tests cho principal đúng operation/resource.
- [ ] Negative tests cho cross-project push/pull, delete, admin và retention.
- [ ] TLS tests có trusted CA, wrong hostname và untrusted CA fixtures.
- [ ] Token expiry/revocation được kiểm tra.
- [ ] Secret leakage tests có phạm vi rõ và không log secret value.
- [ ] Policy exceptions có owner/reason/expiry/compensating controls.
- [ ] Mỗi finding có principal/resource/action/result/time/policy version.
- [ ] Không đánh dấu PASS nếu registry feature không thể chứng minh quyền tách.
- [ ] `NOT_TESTED`/`NEEDS_REVIEW` có next owner và deadline.

### 24.9. Quyết định cuối

| Verdict | Điều kiện |
|---|---|
| **BLOCK** | CI/admin shared token, production push từ untrusted build, TLS verification disabled, pull identity có write, unsigned/unapproved digest |
| **NEEDS_REVIEW** | Registry không tách được actions, owner/expiry thiếu, audit gap, scan/SBOM/provenance mismatch, DR chưa test |
| **CONDITIONAL_APPROVAL** | Exception có owner/expiry, controls bù trừ và risk được phê duyệt |
| **PASS_CONFIG** | Project/role/TLS/retention policy được cấu hình đúng theo scope |
| **PASS_AUTHZ** | Positive/negative access tests chứng minh action scope |
| **PASS_ARTIFACT** | Digest/scan/SBOM/signature/provenance/promotion được xác minh |
| **PASS_RUNTIME** | Kubernetes node/Pod pull identity, TLS trust và deployed digest được xác minh |
| **PASS_OPERATIONAL** | Audit/monitoring/rotation/backup/restore/incident process hoạt động |

Không gộp `PASS_CONFIG` thành `PASS_AUTHZ` nếu chưa thử access matrix. Không gộp `PASS_AUTHZ` thành `PASS_ARTIFACT` nếu chưa kiểm digest và trust evidence. Một release có thể giữ `NEEDS_REVIEW` khi một critical control chưa được quan sát dù những phần còn lại đã đạt.

## 25. Câu hỏi thường gặp

**1. Private registry có tự bảo đảm image an toàn không?**

Không. Registry quản lý phân phối và quyền truy cập; image vẫn cần scan, SBOM, signing, provenance, secure build và runtime controls.

**2. Authentication và authorization khác nhau thế nào?**

Authentication xác định principal; authorization quyết định principal được thực hiện action nào trên repository/project cụ thể.

**3. Login thành công nhưng pull bị denied có nghĩa gì?**

Principal đã được xác thực nhưng có thể thiếu pull/read scope cho repository; kiểm tra policy và audit thay vì cấp admin.

**4. Vì sao CI và Kubernetes không nên dùng cùng token?**

CI cần push; runtime chỉ cần pull. Tách token giảm khả năng Pod bị compromise rồi ghi image giả.

**5. CI có cần quyền delete không?**

Không mặc định. Cleanup/retention nên là lifecycle job riêng có approval và audit.

**6. Robot account nên scope ở đâu?**

Project/repository và action nhỏ nhất có thể, gắn owner, expiry, consumer và rotation. Granularity tùy registry product/version.

**7. Harbor Guest/Developer/Maintainer có giống nhau ở mọi phiên bản không?**

Không nên giả định. Kiểm tra permission matrix của Harbor release và test actions thực tế.

**8. Harbor robot account có thể là pull-only không?**

Tùy permission capabilities/version; cấu hình pull/read actions riêng nếu supported, rồi xác minh negative push test.

**9. Docker Distribution có built-in project RBAC giống Harbor không?**

Không mặc định. Registry cơ bản thường cần token authorization service/gateway hoặc một sản phẩm quản trị bổ sung để có granular authorization.

**10. Một password trong htpasswd có phải least privilege không?**

Không tự động. Nó xác thực user; authorization scope phụ thuộc auth/token service hoặc gateway.

**11. Có nên dùng admin credential trong CI để tránh lỗi denied?**

Không. Tìm action/repository cụ thể bị thiếu và cấp quyền hẹp, hoặc sửa project boundaries.

**12. Robot token nên có expiry không?**

Có nếu product hỗ trợ; expiry/rotation cần phù hợp automation và incident response, không để long-lived không owner.

**13. OIDC/workload identity có luôn thay được robot account không?**

Không. Registry/CI/cloud platform phải hỗ trợ federation và trust policy; nếu không thì dùng robot credential được quản lý chặt.

**14. Vì sao cần audience và issuer trong OIDC trust?**

Chúng ràng buộc token tới issuer/service cụ thể; kiểm tra subject/claims/expiry để ngăn token từ workflow không tin cậy.

**15. Có thể để token trong Dockerfile ARG không?**

Không. Build args có thể xuất hiện trong build metadata/cache/layers/logs tùy builder; dùng secret mounts/secret store.

**16. `--password-stdin` có làm token an toàn tuyệt đối không?**

Không. Nó giảm lộ qua command line, nhưng credential store, shell/process memory, CI logs và runner compromise vẫn là rủi ro.

**17. TLS certificate hợp lệ có chứng minh user được phép push không?**

Không. TLS xác thực server và bảo vệ channel; authorization là một control khác.

**18. Thêm private CA vào application image có giúp Kubernetes pull không?**

Không. Kubelet/container runtime trên node thực hiện pull; node trust store/runtime config cần được cập nhật.

**19. Có thể tắt TLS verification để giải quyết x509 error không?**

Không trong production. Kiểm tra SAN, chain, expiry, private CA trust và proxy/DNS.

**20. Kubernetes imagePullSecret phải ở namespace nào?**

Cùng namespace với Pod tham chiếu nó; Secret scope không tự cấp quyền cross-namespace.

**21. Image pull Secret có cần mount vào app container không?**

Không. Kubelet/container runtime dùng credential trong image pull flow; app không cần registry password.

**22. Secret type dockerconfigjson có đảm bảo pull-only không?**

Không. Nó chỉ mô tả format; registry-side permission của credential quyết định push/pull actions.

**23. Kubernetes Secret Base64 có phải encryption không?**

Không. Cần encryption at rest, KMS integration nếu có, RBAC, audit và secure backup.

**24. Node workload identity có tự dùng cho image pull không?**

Không nhất thiết. Xác định credential provider/runtime flow cụ thể; app identity sau khi start khác kubelet pull identity.

**25. Tag `latest` có an toàn cho production không?**

Không nên dùng làm artifact identity. Pin digest; tag có thể di chuyển theo thời gian.

**26. Digest có tự chứng minh image đã được ký không?**

Không. Digest định danh content; signature verification cần trust root, signer identity và policy.

**27. Image signature có bảo đảm source code an toàn không?**

Không. Signature chứng minh digest được ký bởi identity theo trust model; provenance, source review và security scanning vẫn cần.

**28. SBOM có chứng minh không có CVE không?**

Không. SBOM là inventory thành phần; scanner/database và remediation process mới đánh giá vulnerability.

**29. Scan result có thể gắn với tag không?**

Có thể lưu theo tag, nhưng nên gắn digest cụ thể để tránh tag mutable làm result cũ áp nhầm image mới.

**30. Scanner có cần push permission không?**

Thường không. Scanner cần pull/read; chỉ cấp quyền publish report/artifact riêng nếu integration thực sự yêu cầu.

**31. Promotion có nên rebuild image không?**

Nếu muốn giữ artifact đã scan/sign thì promote cùng digest. Rebuild tạo digest mới và cần scan/sign/provenance lại.

**32. Replication có giống promotion không?**

Không. Replication đồng bộ content; promotion là quyết định release có policy/approval.

**33. Tag immutability có ngăn xóa image không?**

Không nhất thiết. Cần kiểm delete permissions, retention policy và admin control riêng.

**34. Retention có thể xóa image đang chạy không?**

Tùy policy/implementation. Cần giữ deployed digests/rollback window và test retention trên sandbox.

**35. Garbage collection có nên chạy thủ công trong lab không?**

Không. Đây là thao tác vận hành có thể ảnh hưởng artifact availability; chỉ kiểm tra dry-run/preview hoặc runbook trong sandbox.

**36. Registry audit cần log gì?**

Principal, source, time, project/repository, action, digest/tag, result, identity changes và admin policy changes; không log token/password.

**37. Pull burst có chứng minh image exfiltration không?**

Không. Correlate rollout, scaling, scanner, source node/runner, repository/digest và business context.

**38. Nếu token bị lộ thì chỉ cần xóa robot account không?**

Không. Revoke/rotate token, audit past use, xác định pushed/pulled/deleted artifacts, verify deployed digests và xử lý downstream impacts.

**39. Backup registry chỉ cần object storage không?**

Không. Cần metadata/database/configuration và blobs nhất quán, cùng policies/evidence cần thiết; secrets/keys được bảo vệ riêng.

**40. Khi nào có thể kết luận registry least privilege đã đạt?**

Khi identity/action/resource matrix được test positive/negative, TLS và secret lifecycle đạt, artifacts được kiểm chứng, Kubernetes chỉ pull, audit/retention/recovery có evidence và exceptions được phê duyệt.

## 26. Tài liệu tham khảo, thuật ngữ và mẫu quyết định

Các tài liệu dưới đây giúp đối chiếu API/permission model và semantics. Hãy chọn đúng version registry, Kubernetes, Docker/containerd, Harbor và CI platform của môi trường. Tên role, robot permissions, token scopes, retention/immutability, credential provider và signature integrations có thể khác theo release/configuration.

### 26.1. OCI registry và image artifacts

- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): Registry HTTP API, manifests, blobs, auth challenge và distribution behavior.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): Image manifests, config, layers, index và content digests.
- [OCI Artifact Guidance](https://github.com/opencontainers/image-spec/blob/main/manifest.md): Artifact manifests/media types và cách biểu diễn OCI content.
- [Docker Registry documentation](https://docs.docker.com/registry/): Self-hosted registry, TLS, authentication và operational considerations.
- [Docker Registry token authentication](https://distribution.github.io/distribution/spec/auth/token/): Bearer token challenge, scopes và authorization service model.
- [Docker Registry configuration](https://distribution.github.io/distribution/about/configuration/): Distribution registry configuration reference; kiểm đúng release trước khi áp dụng.

### 26.2. Harbor và managed registries

- [Harbor documentation](https://goharbor.io/docs/): Projects, members, robot accounts, scanning, replication, retention, tag immutability và operations.
- [Harbor GitHub repository](https://github.com/goharbor/harbor): Release notes, API/version changes và implementation references.
- [Amazon Elastic Container Registry](https://docs.aws.amazon.com/AmazonECR/latest/userguide/what-is-ecr.html): Repository policies, IAM authorization, image scanning và replication.
- [Azure Container Registry](https://learn.microsoft.com/azure/container-registry/): Registry roles, tokens, scope maps, network and private endpoints.
- [Google Artifact Registry](https://cloud.google.com/artifact-registry/docs): Repository IAM, authentication, image storage và regional controls.

Các managed registries có role/IAM semantics khác nhau. Dùng permission reference chính thức của provider thay vì chuyển nguyên tên role của Harbor sang cloud registry.

### 26.3. Kubernetes pull credentials và security

- [Kubernetes — Pull an Image from a Private Registry](https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/): `imagePullSecrets`, Secret type và namespace.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): ServiceAccount, token projection và workload identity.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): Pod/container identity và runtime security settings.
- [Kubernetes — RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): Role/ClusterRole/Bindings và authorization scope.
- [Kubernetes — Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): API audit policy/stages và evidence.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): Network isolation và CNI enforcement.
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): Secret objects, encryption at rest và access protection.
- [Kubernetes — Kubelet Credential Provider](https://kubernetes.io/docs/tasks/administer-cluster/kubelet-credential-provider/): Dynamic registry credential provider configuration, version/support requirements.

### 26.4. Image scanning, SBOM, signing và provenance

- [SPDX](https://spdx.dev/): SBOM specification and ecosystem.
- [CycloneDX](https://cyclonedx.org/): SBOM and software supply-chain component inventory.
- [Sigstore documentation](https://docs.sigstore.dev/): Signing, verification, identities and transparency.
- [Cosign documentation](https://docs.sigstore.dev/cosign/): Container image signatures and OCI artifact workflows.
- [SLSA](https://slsa.dev/): Build provenance and supply-chain assurance levels.
- [in-toto](https://in-toto.io/): Supply-chain layout, attestations and step verification.
- [Trivy](https://trivy.dev/latest/docs/): Image vulnerability, misconfiguration and SBOM scanning.
- [Grype](https://github.com/anchore/grype): Vulnerability scanning for container images and filesystems.
- [Clair](https://github.com/quay/clair): Container vulnerability analysis service.

Scanner output, SBOM and signatures cần gắn với đúng digest và trust identity. Tool version/feed timestamp là một phần evidence.

### 26.5. CI/CD, secrets và incident response

- [Docker Build secrets](https://docs.docker.com/build/building/secrets/): BuildKit secret mounts and avoiding secrets in image layers.
- [Docker credential stores](https://docs.docker.com/reference/cli/docker/login/#credential-stores): Credential helpers and storage behavior.
- [GitHub Actions — OpenID Connect](https://docs.github.com/actions/security-for-github-actions/security-hardening-your-deployments/about-security-hardening-with-openid-connect): Workload identity federation concepts for CI.
- [GitLab — OIDC authentication](https://docs.gitlab.com/ci/secrets/id_token_authentication/): ID tokens for external services and trust policy.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final): Application container security guidance.
- [NIST SP 800-61](https://csrc.nist.gov/pubs/sp/800/61/): Incident handling guidance.
- [OWASP Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html): Docker daemon, image and runtime hardening.
- [OWASP Kubernetes Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Kubernetes_Security_Cheat_Sheet.html): Kubernetes security controls and operational practices.

### 26.6. Thuật ngữ

| Thuật ngữ | Ý nghĩa |
|---|---|
| **OCI** | Open Container Initiative; chuẩn image/runtime/distribution |
| **Registry** | Dịch vụ lưu trữ và phân phối OCI artifacts |
| **Project** | Nhóm repositories/permissions/ownership trong một số registry products |
| **Repository** | Namespace logic lưu image/artifacts theo tên |
| **Manifest** | Metadata liên kết config/layers hoặc child manifests |
| **Layer/blob** | Content được lưu theo digest trong registry |
| **Tag** | Tên tham chiếu có thể thay đổi |
| **Digest** | Content hash xác định chính xác artifact bytes |
| **Authentication** | Xác định principal |
| **Authorization** | Quyết định action principal được phép trên resource |
| **Robot account** | Machine/service identity có credentials và permissions được giới hạn |
| **Scope** | Resource/action boundary của token hoặc principal |
| **Pull-only** | Identity chỉ có quyền đọc/pull artifacts cần thiết |
| **Push** | Upload manifests/blobs hoặc publish image/artifact |
| **Promotion** | Quyết định đưa artifact đã duyệt sang environment/project tiếp theo |
| **Replication** | Đồng bộ artifacts giữa registry instances/regions |
| **Pull-through cache** | Registry/cache proxy lấy artifacts từ upstream |
| **ImagePullSecret** | Kubernetes Secret tham chiếu bởi Pod để kubelet pull private image |
| **Credential provider** | Thành phần cấp registry credentials động cho kubelet/runtime |
| **OIDC federation** | Trust identity token giữa issuer và service/provider |
| **SBOM** | Software Bill of Materials, inventory components/dependencies |
| **Provenance** | Evidence về source, builder và cách artifact được tạo |
| **Signature** | Chữ ký gắn với artifact digest theo trust model |
| **Immutable tag** | Tag được policy ngăn overwrite theo khả năng registry |
| **Quarantine** | Khu vực giữ artifacts chưa đạt policy hoặc cần điều tra |
| **Retention** | Policy giữ/xóa tags/artifacts theo thời gian/criteria |
| **Garbage collection** | Thu hồi blobs không còn được tham chiếu theo registry semantics |
| **RPO/RTO** | Mục tiêu mất dữ liệu/thời gian phục hồi |
| **PASS_CONFIG** | Cấu hình đã được xác minh theo policy |
| **PASS_AUTHZ** | Positive/negative authorization tests đạt |
| **PASS_ARTIFACT** | Digest/scan/SBOM/signature/provenance được xác minh |
| **PASS_RUNTIME** | Runtime pull/deployed digest/identity được xác minh |
| **NEEDS_REVIEW** | Thiếu evidence hoặc product capability chưa rõ |

### 26.7. Mẫu quyết định release

```yaml
# DOCUMENTATION FIXTURE — không phải output của registry thật.
release_id: ORDERS-RELEASE-LAB-005
registry: registry.lab.example.invalid
source_project: orders-dev
destination_project: orders-prod
image:
  repository: orders-api
  digest: "sha256:APPROVED_DIGEST_PLACEHOLDER"
identities:
  builder: orders-ci-dev
  scanner: orders-scan
  signer: release-signer
  promoter: orders-promote
  runtime_pull: orders-prod-pull
authorization:
  ci_push_scope: PASS_AUTHZ
  ci_cannot_push_prod: PASS_AUTHZ
  pull_identity_cannot_push: PASS_AUTHZ
  scanner_cannot_push_image: PASS_AUTHZ
artifact:
  vulnerability_scan: NEEDS_REVIEW
  sbom_subject_matches_digest: PASS_ARTIFACT
  provenance: PASS_ARTIFACT
  signature: PASS_ARTIFACT
promotion:
  same_digest_verified: NOT_TESTED
deployment:
  kubernetes_pull_only: NOT_TESTED
decision: HOLD_PENDING_SCAN_AND_RUNTIME_EVIDENCE
owner: orders-release
```

Các giá trị là fixture minh họa. `PASS_AUTHZ` không tự tạo quyền thật; `NOT_TESTED` phải được xử lý trước khi release nếu policy yêu cầu.

## Tổng kết

**Cấu hình registry riêng với phân quyền tối thiểu là thiết kế một chuỗi identity và quyền có ranh giới rõ.** Admin quản trị registry; CI push vào project build; scanner đọc image; signer ký digest; promotion bot đưa artifact đã duyệt sang production; Kubernetes node dùng pull-only identity. Không một principal nào cần có toàn bộ quyền chỉ vì mọi thành phần dùng chung một hostname registry.

Một quy trình DevSecOps đáng tin đi từ **thiết kế project/repository → xác định principal/action/resource → cấu hình SSO/robot/workload identity → TLS/private CA → secret lifecycle → push/pull separation → scan/SBOM/signature/provenance → digest pinning/immutability → promotion → Kubernetes pull-only → audit/retention/backup/incident response**. Mỗi bước phải có positive/negative tests và evidence gắn với digest/principal/version.

Kết quả đạt không phải “Docker login thành công” hoặc “Pod pull được image”. Kết quả đạt là một CI token không thể push production; một pull token không thể push hoặc đọc project khác; scanner không có quyền ghi image; secret không lộ vào app; TLS được xác minh; image deployed đúng digest đã scan/ký; audit có thể truy nguyên; credential có thể rotate/revoke; registry có thể phục hồi từ backup. Khi registry product không biểu diễn được một ranh giới, phải ghi limitation và thiết kế project/network/authorization layer bù trừ, thay vì tuyên bố least privilege khi chưa có bằng chứng.

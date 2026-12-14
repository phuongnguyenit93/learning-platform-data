# Xác minh danh tính bên ký và nhà cung cấp danh tính

> **Module:** `DEVSECOPS_CONTAINER_SECURITY`  
> **Chương:** Xác thực image  
> **Trọng tâm:** Không dừng ở việc chữ ký số hợp lệ; xác định **ai đã ký image**, **danh tính đó do nhà cung cấp danh tính nào chứng thực**, **đối tượng nào đã được ký**, và **danh tính ấy có được phép phát hành image cho môi trường đích hay không**.

## 1. Mục tiêu học tập và tình huống mở đầu

Sau bài học, người học có thể:

1. Phân biệt **kiểm tra chữ ký bằng mật mã**, **xác thực danh tính bên ký**, **nhà cung cấp danh tính (Identity Provider — IdP)** và **quyết định ủy quyền của chính sách phát hành**.
2. Giải thích mối liên hệ giữa image digest, chữ ký OCI, khóa công khai, chứng thư X.509, OIDC issuer, certificate identity và thời điểm ký.
3. Đọc được yêu cầu xác minh key-based và keyless bằng Sigstore/Cosign mà không nhầm “chữ ký đúng” với “image được tin cậy”.
4. Đặt ràng buộc cụ thể cho workflow CI/CD, repository, nhánh/tag, signer và issuer; nhận diện các điều kiện khớp quá rộng.
5. Xử lý các tình huống giả mạo danh tính, khóa bị lộ, workflow không được phê duyệt, tag đổi digest, cert hết hạn và thiếu bằng chứng thời điểm ký.
6. Thực hành kiểm tra chính sách trên dữ liệu giả, ký/xác minh bằng khóa trong lab, chuẩn bị lệnh kiểm tra keyless image và diễn tập quyết định cho Kubernetes.

**Tình huống:** Registry chứa `registry.example.invalid/payments/api:stable` và một công cụ cho biết “signature verified”. Nhóm phát hiện image đã được ký từ một workflow thử nghiệm trong repository khác với dự án phát hành, dù chữ ký hợp lệ và chứng thư được cấp bởi một CA kỹ thuật số có thể xác minh. Nếu chỉ kiểm tra chữ ký mà không giới hạn **certificate identity** và **OIDC issuer**, tổ chức có thể chấp nhận image do **một chủ thể không có quyền phát hành production** ký.

Trong module DEVSECOPS_CONTAINER_SECURITY, việc xác minh image bổ sung cho build an toàn, quét CVE, SBOM, bảo vệ registry, secrets và admission policy trong Kubernetes. Mục tiêu cuối cùng là chỉ triển khai artifact **đúng digest, có bằng chứng xuất xứ và được ký bởi danh tính đáp ứng chính sách của workload**.

## 2. Bốn câu hỏi cần trả lời trước khi tin image

Khi một image có chữ ký, hãy tách bốn câu hỏi:

| Câu hỏi | Cơ chế kiểm tra | Không thể kết luận chỉ từ kiểm tra đó |
|---|---|---|
| **Nội dung nào được ký?** | Image manifest/index digest, payload và subject binding | Tag hiện tại vẫn trỏ cùng nội dung sau khi ký |
| **Chữ ký có hợp lệ về mật mã?** | Public key/chứng thư và thuật toán xác minh | Người giữ khóa có quyền phát hành production |
| **Ai là bên ký và IdP nào đã xác thực họ?** | Chứng thư, subject/SAN, issuer OIDC, chuỗi tin cậy, attestation | Workflow đã qua review, code không độc hại hoặc runner không bị xâm nhập |
| **Bên ký có được phép ký artifact này?** | Policy theo repo/workflow/ref, môi trường, vai trò, digest, provenance, approval | Image không có CVE, secret hoặc vấn đề runtime |

**Ví dụ đối chiếu:**

- Image A được ký đúng bằng khóa công khai của một nhóm phát triển, nhưng khóa đó không nằm trong danh sách publisher production: **không đạt**.
- Image B có chứng thư keyless hợp lệ và OIDC issuer đáng tin, nhưng identity thuộc repository công khai do người khác quản lý: **không đạt**.
- Image C được ký bằng đúng danh tính workflow release, nhưng tag `stable` đã được trỏ sang digest D chưa được ký: **không đạt cho digest D**.
- Image E có chữ ký và identity phù hợp, nhưng phát sinh từ PR không tin cậy hoặc release thiếu approval: **cần kiểm tra các điều kiện nguồn gốc khác**, không tự động chấp nhận.

Một image chỉ được chấp nhận khi **các điều kiện cần thiết cùng đạt**, không phải khi tìm được một thuộc tính “xanh” riêng lẻ.

## 3. Thuật ngữ: signer, IdP, certificate authority và registry

| Thuật ngữ | Vai trò | Ví dụ |
|---|---|---|
| **Signer/bên ký** | Chủ thể thực hiện thao tác ký và kiểm soát private key hoặc nhận khả năng ký tạm thời | Release workflow, signer service, robot account được ủy quyền |
| **Public key** | Khóa dùng kiểm tra chữ ký do private key tương ứng tạo | Khóa xác minh đã ghim trong policy |
| **X.509 certificate** | Gắn public key với danh tính/thuộc tính và chuỗi cấp chứng thư | Chứng thư ký ngắn hạn do Fulcio cấp |
| **Certificate Authority (CA)** | Bên phát hành/chứng thực chứng thư | Fulcio trong mô hình Sigstore |
| **Identity Provider (IdP)** | Xác thực danh tính và phát hành assertion/token cho chủ thể | OIDC của GitHub Actions, GitLab CI hoặc IdP được cấu hình |
| **OIDC issuer** | Định danh bên phát hành OIDC token; thường xuất hiện ở claim `iss` | `https://token.actions.githubusercontent.com` |
| **OIDC subject** | Định danh chủ thể trong claim `sub`, phụ thuộc provider và cấu hình | Repository/ref/environment/workload identity |
| **Certificate identity** | Danh tính lấy từ chứng thư ký, thường là SAN URI/email ở keyless | URI của workflow phát hành |
| **Registry** | Lưu và phân phối OCI manifests, blobs và chữ ký/attestation | Registry nội bộ hoặc managed registry |
| **Verifier/policy engine** | Kiểm tra bằng chứng rồi ra quyết định cho artifact | Cosign trong CI, admission controller ở Kubernetes |

**Hai khái niệm có tên “issuer” không được nhập làm một.** Chứng thư X.509 có **certificate issuer** (CA đã cấp chứng thư); OIDC token có **OIDC issuer** (IdP đã phát hành token). Trong mô hình keyless Sigstore, phải đánh giá **cả chuỗi CA đáng tin và OIDC issuer được phép**, cộng với danh tính cụ thể ghi trong chứng thư.

### 3.1. Ví dụ danh tính được tin trong pipeline

Giả sử công ty quy định image production chỉ được ký bởi workflow release trong repository chính thức:

```text
Registry repository:
  registry.example.invalid/payments/api

Trusted OIDC issuer:
  https://token.actions.githubusercontent.com

Expected certificate identity (illustrative GitHub Actions URI):
  https://github.com/acme-secure/payments/.github/workflows/release.yml@refs/tags/v2.4.0

Expected subject:
  registry.example.invalid/payments/api@sha256:<approved-digest>

Additional policy:
  workflow is protected, tag approval completed,
  attested source revision equals the approved release commit
```

Tên tổ chức, workflow và digest là giả định. Identity thực tế phải được lấy từ chứng thư do đúng CI provider phát hành và đối chiếu với cách provider biểu diễn workflow identity; không được tự tưởng tượng identity URI rồi dùng trên production.

## 4. Hai mô hình ký phổ biến: key-based và keyless

### 4.1. Ký bằng khóa dài hạn/khóa tổ chức (key-based)

Đội release tạo/cấp một cặp khóa. Private key được lưu trong KMS/HSM hoặc kho bảo vệ thích hợp; public key được phân phối cho verifier. Image được ký bằng private key, verifier sử dụng public key và policy.

```mermaid
flowchart LR
  A["CI release job"] --> B["Signing service / KMS private key"]
  B --> C["Signature gắn image digest"]
  C --> D["Registry"]
  E["Verifier: trusted public key"] --> F{"Signature valid?"}
  D --> F
  F --> G{"Key được phép ký repo/env này?"}
  G --> H["Allow hoặc deny"]
```

**Ưu điểm:** dễ mô hình hóa một tập khóa tin cậy cho doanh nghiệp, có thể ký trong hệ offline hoặc mạng riêng; phù hợp KMS/HSM. **Giới hạn:** chữ ký bằng một khóa chỉ chứng minh người ký có quyền sử dụng private key tương ứng, **không tự tiết lộ người hay workflow cụ thể**. Nếu nhiều pipeline dùng chung một khóa, việc quy trách nhiệm sẽ khó hơn.

Cần chính sách riêng cho owner, cấp phát, hạn mức, vòng đời, rotation, revoke, tách quyền ký và audit của khóa. Pin public key trong policy **không đủ** nếu bất cứ pipeline nào cũng có thể gọi signing service.

### 4.2. Ký keyless với OIDC và chứng thư ngắn hạn

Trong một mô hình Sigstore/Cosign thường gặp:

1. CI job được IdP xác thực và nhận **OIDC token** có subject/issuer/audience và thời hạn ngắn.
2. Fulcio xác thực assertion phù hợp với cấu hình tin cậy, cấp chứng thư X.509 ngắn hạn ràng buộc public key với danh tính.
3. Job dùng private key tạm thời tương ứng để ký digest; chữ ký và chứng cứ được xuất bản/phân phối.
4. Verifier kiểm tra chữ ký, chuỗi chứng thư, danh tính trong chứng thư, **OIDC issuer** và bằng chứng thời gian/transparency theo chính sách.
5. Policy quyết định identity đó có quyền phát hành artifact này hay không.

```mermaid
sequenceDiagram
  participant CI as CI release workflow
  participant IDP as OIDC Identity Provider
  participant CA as Fulcio CA
  participant REG as OCI Registry
  participant LOG as Transparency log / Bundle
  participant VER as Verifier / Admission

  CI->>IDP: Xin OIDC assertion cho workload được phép
  IDP-->>CI: Short-lived token với iss, sub, aud
  CI->>CA: Yêu cầu chứng thư cho ephemeral public key
  CA-->>CI: Short-lived signing certificate
  CI->>REG: Publish signature gắn image digest
  CI->>LOG: Ghi / nhận bằng chứng transparency nếu cấu hình
  VER->>REG: Đọc image digest, chữ ký và chứng thư
  VER->>LOG: Kiểm tra bundle/inclusion/time theo policy
  VER->>VER: Xác minh chữ ký, issuer, certificate identity, subject
  VER-->>CI: Allow/deny qua release/admission policy
```

**Không hiểu nhầm “keyless” là “không có private key”.** Keyless vẫn dùng cặp khóa để ký, nhưng private key thường là **tạm thời**, còn danh tính được chứng thực qua OIDC và chứng thư ngắn hạn thay vì một khóa private dài hạn phải phân phối cho mọi CI job.

**Lưu ý triển khai:** hỗ trợ transparency log, timestamp/bundle, root of trust và chế độ kiểm tra offline thay đổi theo phiên bản và sản phẩm Sigstore/Cosign. Trong production phải cấu hình trust root và yêu cầu bằng chứng thời điểm ký đúng theo policy, không bỏ các bước kiểm tra chỉ để lệnh thành công.

### 4.3. So sánh tập bằng chứng

| Tiêu chí | Key-based | Keyless OIDC/certificate |
|---|---|---|
| Định danh ban đầu | Public key/key ID được tin | Danh tính được IdP xác thực |
| Bằng chứng identity | Quy trình quản lý khóa, audit KMS, mapping owner | Certificate identity/SAN và OIDC issuer |
| Chống dùng lại private key | Rotation, KMS policy, HSM | Khóa ký ngắn hạn nhưng vẫn cần bảo vệ runner/IdP |
| Quy trách nhiệm workflow | Phụ thuộc log và quyền gọi signer | Có thể gắn workflow identity cụ thể trong chứng thư |
| Rủi ro điển hình | Lộ private key, chia sẻ khóa quá rộng | Tin issuer/subject quá rộng, runner/OIDC token bị lạm dụng |
| Chính sách cần kiểm | Key nào ký repo/môi trường nào? | Issuer nào và identity/workflow/ref nào được ký? |
| Xác thực thời gian | Dùng signing timestamp/bằng chứng theo mô hình | Đặc biệt quan trọng khi chứng thư có thời hạn ngắn |

Trong cả hai mô hình, **trust policy** mới là phần quyết định chấp nhận người ký; kết quả kiểm tra chữ ký thuần túy chỉ là điều kiện nền tảng.

## 5. Danh tính OIDC: issuer, subject, audience và claims

### 5.1. Các claim dễ bị nhầm

Một OIDC token (JWT) có thể mang những claim như:

| Claim | Ý nghĩa | Dùng thế nào? |
|---|---|---|
| `iss` | URL/định danh nhà phát hành token | Chỉ chấp nhận IdP được phép |
| `sub` | Chủ thể được xác thực, định dạng phụ thuộc IdP | Giới hạn workflow/repository/ref hoặc workload |
| `aud` | Đối tượng nhận token dự kiến | Không chấp nhận token cấp cho ứng dụng khác |
| `exp`, `iat` | Hết hạn và thời điểm phát hành | Kiểm tra cửa sổ thời gian, chống token cũ |
| `jti` | Định danh token nếu IdP cung cấp | Hỗ trợ audit/replay defense tùy dịch vụ |
| Custom claims | Repo ID, workflow ref, environment, actor, commit | Chính sách bổ sung nếu đáng tin và có mặt |

Không phải mọi provider đều phát hành cùng claims hoặc sử dụng cùng cấu trúc `sub`. Ví dụ GitHub Actions có thể dùng subject gắn repository/event/environment, còn GitLab CI có các định danh pipeline/project/ref khác. Phải căn cứ **tài liệu provider và chứng thư thực được phát hành**, không suy đoán từ tên trường.

**Quan trọng:** chỉ decode payload JWT bằng Base64URL **không chứng minh token hợp lệ**. Hệ thống tin IdP phải kiểm tra chữ ký token theo JWKS/khóa được tin, `iss`, `aud`, `exp` và ràng buộc client/context. Khi xác minh chữ ký image, không nên tự chấp nhận một file JSON claim do bên ký gửi; nên dùng chứng thư và bằng chứng đã được xác thực bởi trust root phù hợp.

### 5.2. Issuer phải chính xác, identity phải được phép

Ví dụ chính sách khái niệm:

```yaml
# PSEUDOCODE CHÍNH SÁCH: không phải Kyverno/Gatekeeper policy sẵn chạy.
artifactPolicy:
  repository: registry.example.invalid/payments/api
  environment: production
  digestRequired: true
  allowedKeyless:
    oidcIssuer: https://token.actions.githubusercontent.com
    certificateIdentity:
      exact: https://github.com/acme-secure/payments/.github/workflows/release.yml@refs/tags/v2.4.0
  require:
    - trustedCertificateChain
    - validImageDigestSignature
    - validSigningTimeEvidence
    - approvedSourceRevision
    - provenanceMatchesBuild
  decision: deny-by-default
```

Đây là ví dụ cố tình ràng buộc **một bản release**. Khi vận hành nhiều phiên bản, có thể dùng policy có điều kiện rõ ràng, chẳng hạn tag được bảo vệ, project ID bất biến, workflow allowlist và phê duyệt release độc lập. Nếu dùng regex identity phải **neo đầu/cuối** và escape các ký tự đặc biệt đúng cách, tránh `.*` quá rộng.

### 5.3. Không chỉ xét tên repository hoặc email

- Danh tính email có thể hợp lệ nhưng không phù hợp quyền ký production; email có thể thay chủ hoặc phạm vi.
- Repository cùng tên ở tổ chức khác không phải nguồn được tin.
- Workflow `build.yml` cho PR không mặc nhiên được ký release; environment/branch/tag phải được xem xét.
- OIDC issuer đáng tin có thể cấp token cho **rất nhiều** repository/workload khác; tin mọi subject của issuer là cấp quyền quá rộng.
- Nếu tổ chức chuyển quyền sở hữu repo hoặc thay cấu hình workflow, policy phải được rà lại.
- Với môi trường yêu cầu ràng buộc commit hoặc runner, cần xác thực provenance/attestation riêng; chỉ certificate identity có thể chưa đủ.

### 5.4. Danh tính tại thời điểm ký và danh tính hiện nay

Chữ ký có thể được tạo trước khi repository đổi chủ, workflow bị xóa hoặc role bị thu hồi. Khi hậu kiểm:

1. Xác minh chứng thư/identity và bằng chứng thời gian ký.
2. Kiểm tra trust policy áp dụng cho **thời điểm ký** hoặc policy hiện tại tùy mục tiêu kiểm soát.
3. Kiểm tra issuer/signing infrastructure có bị lộ trong khoảng thời gian liên quan không.
4. Đánh giá trạng thái thu hồi hoặc denylist của signer theo quy trình tổ chức.
5. Kiểm tra provenance để xác định commit, workflow, approval và build run.

Một chứng thư X.509 keyless đã hết hạn **không đồng nghĩa chữ ký trước đó vô hiệu** nếu có bằng chứng đáng tin chứng minh chữ ký được tạo khi chứng thư còn hiệu lực và policy chấp nhận. Ngược lại, không thể bỏ kiểm tra thời gian và mặc nhiên tin mọi chữ ký dùng chứng thư đã hết hạn.

## 6. Xác minh bằng Sigstore/Cosign: kiểm tra nào là tối thiểu?

### 6.1. Dùng digest thay vì tag có thể thay đổi

Tham chiếu theo digest:

```text
registry.example.invalid/payments/api@sha256:<digest-da-xac-minh>
```

Tag `:stable` là alias có thể đổi. Chữ ký phải được xác minh cho **artifact cụ thể** mà ứng dụng thực sự tải. Với image đa kiến trúc, cần biết verifier đang kiểm tra **image index digest** hay **manifest của platform**; thiết kế policy/phân phối chữ ký nhất quán với cấp subject đã ký.

### 6.2. Ví dụ keyless verification với identity và issuer tường minh

Giả định registry đã có image được ký keyless bằng Sigstore/Cosign, máy chạy Cosign được cấu hình trust root và có quyền đọc chữ ký/chứng cứ.

```bash
# Chỉ là mẫu; phải thay toàn bộ biến bằng giá trị đã xác minh.
IMAGE='registry.example.invalid/payments/api@sha256:<real-approved-digest>'
EXPECTED_ISSUER='https://token.actions.githubusercontent.com'
EXPECTED_IDENTITY='https://github.com/acme-secure/payments/.github/workflows/release.yml@refs/tags/v2.4.0'

cosign verify \
  --certificate-oidc-issuer "$EXPECTED_ISSUER" \
  --certificate-identity "$EXPECTED_IDENTITY" \
  "$IMAGE"
```

**Không chạy nguyên lệnh với placeholder.** Khi áp dụng thật:

- Xác nhận image digest bằng registry release metadata đã được tin.
- Đọc danh tính chính xác từ chứng thư ký hoặc chính sách định danh đã kiểm chứng.
- Không bỏ `--certificate-identity` hay `--certificate-oidc-issuer` để kiểm tra “cho dễ”.
- Xem phiên bản `cosign version` và tài liệu cùng phiên bản để xác định cách tải/chứng thực bundle, transparency, trust root và thời điểm ký.
- Lưu kết quả verification có timestamp, tên policy và digest, **không lưu token truy cập registry**.

Nếu lệnh không đạt vì không tìm thấy chữ ký, issuer khác, identity khác, chứng thư/chuỗi CA không đáng tin, bằng chứng thời gian không đủ hoặc lỗi mạng, phải phân loại nguyên nhân. Không tự động biến failure thành PASS.

### 6.3. Ví dụ xác minh bằng khóa công khai đã ghim

Nếu tổ chức dùng key-based:

```bash
IMAGE='registry.example.invalid/payments/api@sha256:<real-approved-digest>'
cosign verify \
  --key ./trusted-release.pub \
  "$IMAGE"
```

Với lệnh trên, phải **có phương pháp tin khóa `trusted-release.pub`** (được quản lý bằng code review, policy, KMS mapping hoặc kênh phân phối đã xác thực). Tải public key từ cùng kho image chưa được tin rồi xác minh chữ ký bằng khóa đó có thể tạo “vòng tròn tự tin” vô nghĩa.

**Kết quả key-based chỉ nói chữ ký tương ứng với private key của public key được chọn.** Muốn chứng minh workflow/người ký, cần liên kết key ID tới quyền sử dụng khóa, log signing service, phê duyệt CI và provenance.

### 6.4. Ma trận điều kiện bắt buộc

| Kiểm tra | Nếu không đạt | Rủi ro nếu bỏ |
|---|---|---|
| Image digest đúng subject | Deny | Thay tag hoặc chuyển chữ ký sang artifact khác |
| Chữ ký mật mã hợp lệ | Deny | Image bị sửa/giả chữ ký |
| Trusted root/certificate chain hoặc pinned key | Deny | Attacker tự cấp cert/key để “tự ký tự kiểm” |
| OIDC issuer đúng allowlist (keyless) | Deny | Token từ IdP khác, không tin cậy |
| Certificate identity đúng policy (keyless) | Deny | Workflow/repo khác vẫn được chấp nhận |
| Chứng cứ thời gian/chứng thư theo policy | Deny hoặc điều tra | Chấp nhận chữ ký ngoài thời gian tin cậy |
| Repo/workflow/ref/environment được cấp quyền | Deny | Danh tính có thật nhưng không được phát hành |
| Provenance, build/commit, approval nếu bắt buộc | Deny | Chữ ký hợp lệ cho build không được duyệt |
| Vulnerability/SBOM policy | Quyết định theo release gate | Image ký đúng nhưng có rủi ro component |
| Audit/record decision | Không đóng quy trình | Không truy vết được lý do cho phép/đình chỉ |

Lệnh `cosign verify` không tự thay thế tất cả yêu cầu trong bảng. Những điều kiện như “source revision đã được phê duyệt” cần thêm dữ liệu tin cậy và policy engine, ví dụ xác minh attestation/provenance hoặc đối chiếu CI release record.

## 7. Cảnh báo về transparency log, bundle và chứng thư ngắn hạn

**Transparency log** như Rekor hỗ trợ phát hiện và truy vết hiện vật/chứng cứ ký đã công bố bằng cơ chế ghi nhận có thể kiểm tra. Tuy nhiên:

- Có bản ghi trong log không chứng minh workflow đã được phê duyệt hay image không độc hại.
- Để tin bản ghi cần kiểm tra inclusion/integrity theo trust root và chính sách, không chỉ nhìn URL hoặc entry ID.
- Không phải mọi kiểu ký và phiên bản Cosign dùng cùng cách truy xuất/kiểm tra log; triển khai offline cần bundle/bằng chứng phù hợp.
- Chứng thư ngắn hạn yêu cầu xác minh chữ ký được tạo **trong khoảng thời gian chứng thư hợp lệ** bằng bằng chứng thời gian đáng tin theo cơ chế hỗ trợ.
- Khi vận hành hệ thống riêng, không mặc nhiên tin public Sigstore instance hoặc root khác với môi trường đã phê duyệt.

Nếu ký trong private Sigstore hoặc tổ chức quản lý CA riêng, verifier phải chọn **đúng trust root và issuer** của hệ đó. Nếu có nhiều trust root, cần policy nêu cụ thể root nào được chấp nhận cho repository/môi trường nào; không mở rộng allowlist vô hạn chỉ để kiểm tra thành công.

## 8. Threat modeling cho danh tính bên ký

### 8.1. Các kịch bản và biện pháp phòng vệ

| Kịch bản | Cách gây rủi ro | Kiểm soát phù hợp |
|---|---|---|
| **Kẻ lạ dùng cùng IdP** | OIDC issuer hợp lệ, nhưng signer thuộc repo khác | Exact certificate identity, project/repo ID, workflow/ref allowlist |
| **CI PR từ fork xin ký** | Mã chưa được duyệt chạy job có thể lấy quyền ký | Tách job PR và release, không cấp OIDC/sign permission cho mã chưa tin |
| **Tag bị thay** | Tag mới trỏ digest không được ký | Kiểm tra/deploy theo digest, immutable release tag |
| **Token OIDC bị lộ** | Assertion bị dùng trong cửa sổ hiệu lực | Short TTL, đúng audience, giới hạn job, bảo vệ runner và log |
| **Khóa private bị lộ** | Attacker ký image độc hại bằng key-based | KMS/HSM, phân quyền, audit, revoke/rotation và re-evaluate artifact |
| **Signer service bị xâm nhập** | Chữ ký hợp lệ nhưng không phải release được duyệt | Provenance, approval, separation of duties, monitor signer |
| **CA/trust root bị lộ** | Cấp chứng thư gian lận | Root rotation, denylist, đánh giá lại signatures theo thời gian |
| **Attestation không khớp image** | Chứng cứ build của artifact khác | Kiểm tra subject digest, provenance và release record |
| **Regex identity quá rộng** | Chấp nhận workflow không mong muốn | Exact match hoặc regex anchored được review/test |
| **Chỉ kiểm tra trong CI, bỏ admission** | Artifact bị thay sau verification | Kiểm tra ở release và admission/runtime, theo digest |

### 8.2. Ví dụ chính sách sai và cách sửa

**Sai:** `OIDC issuer == GitHub Actions` và `certificate identity contains "/payments"`. Điều này có thể chấp nhận repo/path gần giống, workflow không được phép hoặc chủ thể khác có chứa chuỗi đó.

**Đúng hơn:** exact issuer, exact identity của workflow release đã kiểm chứng, ràng buộc repository đã được phê duyệt, nhánh/tag bảo vệ, digest cụ thể và attestation theo policy. Nếu dùng pattern phiên bản, tránh match substring không kiểm soát; cần test cả positive/negative.

**Sai:** xác minh bằng public key lấy từ metadata trong image chưa được tin.

**Đúng hơn:** khóa công khai phải được ghim/phân phối từ trust store được bảo vệ; ký bằng khóa đó chỉ được chấp nhận nếu key mapping và quyền phát hành đáp ứng policy.

**Sai:** tin mọi chữ ký vì “certificate chain valid”.

**Đúng hơn:** certificate chain được xác minh **và** certificate identity/OIDC issuer/authorization policy đều khớp, có chứng cứ thời điểm cần thiết.

## 9. Thiết kế chính sách cho CI/CD và môi trường Kubernetes

### 9.1. Policy theo các cấp quyền

| Artifact/môi trường | Danh tính được phép ký | Điều kiện bổ sung |
|---|---|---|
| **PR test image** | Workflow CI thử nghiệm của project | Không được deploy production; không cấp credential release |
| **Development** | Workflow build ở nhánh dev được phê duyệt | Namespace dev; digest và provenance đủ mức yêu cầu |
| **Staging** | Workflow release candidate từ ref bảo vệ | Quét image, SBOM, kiểm thử tích hợp |
| **Production** | Workflow release chính thức/key được cấp cho production | Approved commit/tag, signer identity chính xác, policy được kiểm chứng |
| **Critical/base image** | Signing service riêng và publisher được phê duyệt | Policy nghiêm ngặt hơn; ràng buộc supply-chain provenance |

Không dùng cùng một quy tắc identity quá rộng cho tất cả môi trường. Danh tính có thể được tin ở staging nhưng **không đủ điều kiện** ký production.

### 9.2. Điểm xác minh trong vòng đời artifact

```mermaid
flowchart TD
  A["Source code + review + protected ref"] --> B["CI build image"]
  B --> C["Resolve immutable image digest"]
  C --> D["Generate SBOM / scan / provenance"]
  D --> E["Signer được IdP xác thực hoặc KMS ủy quyền"]
  E --> F["Sign/attest digest"]
  F --> G["Publish registry + signature/referrers"]
  G --> H["Release verification: identity, issuer, digest, provenance"]
  H --> I{"Policy pass?"}
  I -- "Không" --> J["Block release + alert"]
  I -- "Có" --> K["Pin approved digest trong GitOps"]
  K --> L["Kubernetes admission verifyImages"]
  L --> M{"Runtime policy pass?"}
  M -- "Không" --> N["Reject Pod / investigate"]
  M -- "Có" --> O["Run workload + monitor imageID"]
```

**Admission policy** có thể dùng Kyverno, Sigstore policy controller hoặc giải pháp tổ chức, nhưng cú pháp và khả năng verify keyless thay đổi theo phiên bản. Bài học dùng logic và ví dụ CLI; triển khai production phải dựa trên schema của controller đã chọn, test ở cluster lab và kiểm tra fail-closed.

### 9.3. Điểm cần kiểm tra khi dùng admission controller

- Policy thực thi với **Pod trực tiếp**, Deployment/Job/CronJob và init/ephemeral containers nếu controller hỗ trợ theo cấu hình.
- Pod không thể bỏ qua policy qua namespace exception hoặc service account quyền cao không được kiểm soát.
- Verifier dùng trust root, issuer và identity được cấu hình **đúng bản đang triển khai**.
- Nếu image multi-arch, subject digest được kiểm tra tương ứng thực tế.
- Lỗi mất mạng, registry không có referrer, signature lookup lỗi hay thiếu trust bundle phải có hành vi rõ ràng (fail-closed cho production theo mức yêu cầu).
- Có audit log quyết định allow/deny, rule ID, image digest và bằng chứng; không ghi credential.
- Sau admission, vẫn phải giám sát imageID runtime và thay đổi policy; admission không chứng minh container sẽ không bị xâm nhập về sau.

## 10. Thực hành A — Kiểm tra chính sách identity bằng dữ liệu giả (không truy cập registry)

**Mục tiêu:** luyện ra quyết định theo issuer, identity và trạng thái chứng cứ; không xem file JSON mô phỏng là một chứng thư được xác thực.

**Điều kiện:** Bash và `jq`; không cần tài khoản GitHub, token, kết nối mạng hay private key thật. Chỉ tạo file trong thư mục lab tạm.

### 10.1. Chuẩn bị ba sự kiện giả

```bash
set -euo pipefail
umask 077
lab_dir="$(mktemp -d)"

cat > "$lab_dir/candidates.jsonl" <<'EOF'
{"id":"A","imageDigest":"sha256:IMAGE_A_FAKE","signatureValid":true,"chainTrusted":true,"oidcIssuer":"https://token.actions.githubusercontent.com","certificateIdentity":"https://github.com/acme-secure/payments/.github/workflows/release.yml@refs/tags/v2.4.0","approved":true}
{"id":"B","imageDigest":"sha256:IMAGE_B_FAKE","signatureValid":true,"chainTrusted":true,"oidcIssuer":"https://token.actions.githubusercontent.com","certificateIdentity":"https://github.com/untrusted/payments/.github/workflows/release.yml@refs/tags/v2.4.0","approved":true}
{"id":"C","imageDigest":"sha256:IMAGE_C_FAKE","signatureValid":true,"chainTrusted":true,"oidcIssuer":"https://untrusted.example.invalid","certificateIdentity":"https://github.com/acme-secure/payments/.github/workflows/release.yml@refs/tags/v2.4.0","approved":true}
{"id":"D","imageDigest":"sha256:IMAGE_D_FAKE","signatureValid":false,"chainTrusted":true,"oidcIssuer":"https://token.actions.githubusercontent.com","certificateIdentity":"https://github.com/acme-secure/payments/.github/workflows/release.yml@refs/tags/v2.4.0","approved":true}
{"id":"E","imageDigest":"sha256:IMAGE_E_FAKE","signatureValid":true,"chainTrusted":true,"oidcIssuer":"https://token.actions.githubusercontent.com","certificateIdentity":"https://github.com/acme-secure/payments/.github/workflows/release.yml@refs/tags/v2.4.0","approved":false}
EOF
```

Các `sha256:IMAGE_..._FAKE` là marker, **không phải SHA-256 hợp lệ**. Giá trị `signatureValid` và `chainTrusted` ở đây do người viết dữ liệu giả cung cấp để học logic; **không có thao tác mật mã nào được thực hiện trong lab A**.

### 10.2. Chạy bộ lọc chính sách mock

```bash
EXPECTED_ISSUER='https://token.actions.githubusercontent.com'
EXPECTED_IDENTITY='https://github.com/acme-secure/payments/.github/workflows/release.yml@refs/tags/v2.4.0'

jq -r \
  --arg issuer "$EXPECTED_ISSUER" \
  --arg identity "$EXPECTED_IDENTITY" \
  '
  . as $record
  | (
      .signatureValid == true
      and .chainTrusted == true
      and .oidcIssuer == $issuer
      and .certificateIdentity == $identity
      and .approved == true
    ) as $allow
  | [ .id, (if $allow then "ALLOW" else "DENY" end) ]
  | @tsv
  ' "$lab_dir/candidates.jsonl"
```

**Kỳ vọng:**

```text
A    ALLOW
B    DENY
C    DENY
D    DENY
E    DENY
```

A thỏa mọi điều kiện **trong dữ liệu giả**; B sai repository, C sai issuer, D không có chữ ký hợp lệ, E thiếu approval. Điều này cho thấy **chỉ đúng issuer hoặc chỉ đúng chữ ký là chưa đủ**.

### 10.3. Thử chính sách lỏng lẻo

Thay điều kiện equality cho identity thành `contains("/payments")` hoặc chỉ kiểm tra issuer. Quan sát B có thể bị cho phép, dù thuộc tổ chức không được tin. Sau đó khôi phục phép so sánh exact.

**Câu hỏi:** Nếu thay `approved=false` bằng `true` trong JSON và kết quả chuyển thành ALLOW, hệ thống thật có nên tin trường đó không? **Không.** Trong production, approval phải được lấy từ nguồn chứng cứ đáng tin (release system/attestation được xác minh), không phải metadata do đối tượng kiểm tra tự kê khai.

### 10.4. Dọn lab

```bash
test -n "$lab_dir" && test -d "$lab_dir"
rm -r -- "$lab_dir"
```

## 11. Thực hành B — Ký và xác minh dữ liệu bằng khóa lab

**Mục tiêu:** chứng minh “đúng chữ ký theo một public key” khác “người ký được ủy quyền”. Dùng OpenSSL để minh họa mật mã; **đây không phải chữ ký OCI/Cosign**, nhưng tạo nền tảng cho bài thực hành image verification.

**Điều kiện:** OpenSSL, Bash trong môi trường lab được cấp phép. **Không dùng khóa cá nhân hay private key production.** Tất cả khóa được sinh mới và xóa sau lab.

### 11.1. Sinh cặp khóa và ký file mô phỏng digest

```bash
set -euo pipefail
umask 077
lab_dir="$(mktemp -d)"

openssl genpkey -algorithm RSA \
  -pkeyopt rsa_keygen_bits:3072 \
  -out "$lab_dir/lab-private.pem"

openssl pkey -in "$lab_dir/lab-private.pem" \
  -pubout -out "$lab_dir/lab-public.pem"

printf '%s\n' 'image=sha256:FAKE_APPROVED_DIGEST;env=lab' \
  > "$lab_dir/payload.txt"

openssl dgst -sha256 \
  -sign "$lab_dir/lab-private.pem" \
  -out "$lab_dir/payload.sig" \
  "$lab_dir/payload.txt"
```

Payload trong lab là chuỗi giả, không phải manifest/payload Cosign thật. Nó chỉ giúp hiểu nguyên tắc chữ ký.

### 11.2. Kiểm chứng chữ ký

```bash
openssl dgst -sha256 \
  -verify "$lab_dir/lab-public.pem" \
  -signature "$lab_dir/payload.sig" \
  "$lab_dir/payload.txt"
```

Kỳ vọng `Verified OK`. Điều này chứng minh chữ ký phù hợp với public key, **không chứng minh ai sở hữu khóa đó hoặc quyền ký production**.

### 11.3. Sửa payload và thử xác minh lại

```bash
printf '%s\n' 'image=sha256:FAKE_ATTACKER_DIGEST;env=lab' \
  > "$lab_dir/tampered.txt"

if openssl dgst -sha256 \
     -verify "$lab_dir/lab-public.pem" \
     -signature "$lab_dir/payload.sig" \
     "$lab_dir/tampered.txt"; then
  echo "FAIL: tampered payload unexpectedly verified"
else
  echo "PASS: tampering detected"
fi
```

Kỳ vọng `PASS: tampering detected`. Nếu kẻ tấn công tự tạo khóa mới, ký payload giả và đưa luôn public key mới, kiểm tra chữ ký **vẫn có thể thành công** nếu verifier chấp nhận public key đó. Đó là lý do public key phải đến từ trust store đáng tin.

### 11.4. Đối chiếu dấu vân tay public key

```bash
openssl pkey -pubin \
  -in "$lab_dir/lab-public.pem" \
  -outform DER |
  openssl dgst -sha256
```

Dấu vân tay giúp nhận diện khóa trong hồ sơ governance. Nó **không tự cấp quyền tin cậy** nếu nguồn public key chưa được xác minh.

### 11.5. Dọn lab

```bash
test -n "$lab_dir" && test -d "$lab_dir"
rm -r -- "$lab_dir"
```

Với production, private key phải được bảo vệ bằng KMS/HSM hoặc secret manager phù hợp, có rotation, audit và phân quyền; không áp dụng nguyên xi cách lưu private key file trong lab.

## 12. Thực hành C — Xác minh Cosign keyless cho image thử nghiệm

**Mục tiêu:** chuyển từ logic giả sang kiểm tra image thực. Bài này là **quy trình thực hành có điều kiện**, không thể chạy nguyên mẫu nếu không có registry và image đã được ký bởi workflow đáng tin.

**Điều kiện:** tài khoản chỉ đọc trên registry lab có OCI signatures, Cosign phiên bản được hỗ trợ, trust root được cấu hình, một digest đã biết và identity/issuer được kiểm chứng từ pipeline ký. Không sử dụng credential production; không cần push/xóa registry ở bài này.

### 12.1. Chuẩn bị bộ biến từ release record

```bash
cosign version

IMAGE='registry.example.invalid/payments/api@sha256:<digest-from-lab-release-record>'
OIDC_ISSUER='https://token.actions.githubusercontent.com'
CERT_IDENTITY='https://github.com/acme-secure/payments/.github/workflows/release.yml@refs/tags/v2.4.0'
```

**Thay placeholder bằng dữ liệu thật từ môi trường lab.** Với ảnh keyless ở GitLab, IdP khác hoặc Fulcio riêng, dùng issuer/identity của **chính hệ đó**, không lấy ví dụ GitHub áp vào mọi image.

### 12.2. Positive test

```bash
cosign verify \
  --certificate-oidc-issuer "$OIDC_ISSUER" \
  --certificate-identity "$CERT_IDENTITY" \
  "$IMAGE"
```

Khi lệnh PASS, ghi lại image digest, identity, issuer, phiên bản Cosign, kết quả kiểm tra chứng cứ và policy ID. **Không** đồng nghĩa mọi release approval/SBOM/vulnerability gate đều đã đạt, trừ khi những chính sách đó được xác minh bổ sung.

### 12.3. Negative test — thay identity bằng bên không được phép

```bash
BAD_IDENTITY='https://github.com/untrusted/payments/.github/workflows/release.yml@refs/tags/v2.4.0'

if cosign verify \
     --certificate-oidc-issuer "$OIDC_ISSUER" \
     --certificate-identity "$BAD_IDENTITY" \
     "$IMAGE"; then
  echo "FAIL: verification unexpectedly matched an untrusted signer"
else
  echo "PASS: wrong certificate identity rejected"
fi
```

Expected result là `PASS` **nếu signature thực sự có identity khác** và mọi tiền đề lab được thiết lập đúng. Nếu không có image/chữ ký, cả test đúng và sai đều có thể fail; điều đó **không được coi là đã chứng minh policy an toàn**.

### 12.4. Negative test — thay OIDC issuer

```bash
BAD_ISSUER='https://untrusted.example.invalid'

if cosign verify \
     --certificate-oidc-issuer "$BAD_ISSUER" \
     --certificate-identity "$CERT_IDENTITY" \
     "$IMAGE"; then
  echo "FAIL: verification accepted an untrusted issuer"
else
  echo "PASS: wrong OIDC issuer rejected"
fi
```

Cần xem lỗi cụ thể. Một thất bại do mạng, không có permission pull, missing signature hoặc trust bundle hỏng **không phải bằng chứng độc lập rằng issuer restriction được thực thi**. Kiểm tra precondition bằng positive test thành công trước khi diễn giải negative test.

### 12.5. Đối chiếu Kubernetes runtime

Trên cluster lab đã có deployment với image được kiểm chứng:

```bash
namespace='payments'
deployment='api'

kubectl -n "$namespace" get deployment "$deployment" \
  -o jsonpath='{.spec.template.spec.containers[*].image}{"\n"}'

kubectl -n "$namespace" get pods \
  -l app=api \
  -o custom-columns='POD:.metadata.name,IMAGE:.spec.containers[*].image,IMAGE_ID:.status.containerStatuses[*].imageID'
```

Đối chiếu IMAGE_ID runtime với manifest/index và platform đã được xác minh; không giả định IMAGE_ID luôn có định dạng giống image index digest. Đối với multi-arch, runtime có thể báo manifest digest của platform; cần phân giải index và kiểm tra chính xác subject đã ký.

**Điểm kết thúc:** một báo cáo hoàn chỉnh bao gồm kết quả kiểm tra chữ ký, identity, issuer, manifest/digest, trust root và Pod imageID. Lệnh chỉ đọc Kubernetes không tự chứng minh admission policy đã thực thi; kiểm tra thêm policy events/audit khi cần.

## 13. Diễn tập D — Khi IdP hoặc signer bị xâm nhập

**Tình huống:** lúc 09:00 một workflow release hợp lệ ký digest A. Lúc 11:00 phát hiện một token OIDC bị rò trong log của runner; cùng thời gian xuất hiện digest B có chữ ký hợp lệ và certificate identity tương tự workflow chính thức. Trong registry, tag `stable` đã bị chuyển sang B; một Pod chạy B.

### 13.1. Câu hỏi cần giải

1. Có thể chấp nhận B chỉ vì lệnh `cosign verify` trả PASS không?
2. Có cần hủy niềm tin với mọi chữ ký trước 11:00 không?
3. Nếu certificate identity chính xác nhưng workflow bị thực thi trên source revision khác, cần bằng chứng gì?
4. Có thể khôi phục chỉ bằng cách gắn lại tag `stable` trỏ A không?
5. Các hệ thống nào phải kiểm tra ngoài registry?

### 13.2. Hướng xử lý

| Giai đoạn | Hành động | Điều kiện hoàn thành |
|---|---|---|
| Phát hiện | Lập timeline, xác định thời điểm token/runner có thể bị lộ | Incident ID, audit CI/IdP/registry |
| Cô lập | Thu hồi credential/phiên có thể thu hồi, khóa workflow nguy cơ, chặn digest B | Principal/runner không còn đường ký trái phép |
| Phân loại | Đối chiếu chứng thư, issuer, signing time, subject, provenance, commit và approval | Kết luận trạng thái A/B theo bằng chứng |
| Khôi phục | Chọn digest A đã xác nhận còn tin cậy hoặc rebuild C từ nguồn sạch | Chữ ký/provenance/policy của image đích đạt |
| Rollout | Update GitOps/deployment theo digest, kiểm tra Pod imageID | Không còn Pod chạy B ngoài xử lý được phê duyệt |
| Hậu kiểm | Rà logs pull/push, mirror, token phụ, IdP config, trust root | Có kết luận rủi ro tồn dư và kế hoạch phòng ngừa |

**Không nên đưa ra kết luận “mọi chữ ký trước 11:00 đều an toàn” hoặc “tất cả đều xấu” khi chưa biết cửa sổ compromise.** Cần xác định phạm vi danh tính/khóa, thời gian và chính sách thu hồi niềm tin. Đánh giá lại image đã ký trong cửa sổ đó, kể cả khi chữ ký mật mã còn hợp lệ.

**Vấn đề quan trọng:** một token OIDC có thời hạn ngắn nhưng nếu runner đã bị chiếm quyền, attacker có thể có khả năng liên tục xin token mới hoặc sửa workflow. Phải xử lý **nguyên nhân quyền thực thi và cấu hình CI**, không chỉ chờ token hết hạn.

## 14. Ghi nhận bằng chứng và quản trị chính sách

### 14.1. Biên bản xác minh mẫu

```text
Release ID: PAYMENTS-2.4.0
Image repository: registry.example.invalid/payments/api
Resolved immutable digest: sha256:<full-digest>
Platform/index scope: <linux/amd64 | OCI index>
Signature verification tool/version: <cosign version>
Signature type: <keyless OIDC | pinned-key | KMS>
Signature result: <PASS/FAIL>
Signing certificate identity (SAN): <exact identity if keyless>
Trusted OIDC issuer: <exact issuer if keyless>
Trusted CA/root or public key ID: <reference>
Certificate time / trusted timestamp evidence: <reference/result>
Transparency/bundle result: <required/pass/not-applicable/fail>
Provenance builder/source revision: <verified value>
Protected ref/environment/release approval: <verified result>
SBOM and vulnerability gate: <pass/fail and evidence>
Admission policy ID/version: <policy reference>
Kubernetes running imageID: <verified artifact>
Reviewer / verified at: <actor + UTC timestamp>
Decision and reason: <ALLOW/DENY/EXCEPTION with expiry>
```

Không đưa private key, OIDC token hay registry credential vào biên bản. Evidence có thể chứa metadata nội bộ, nên lưu với quyền hẹp, thời gian giữ và kiểm toán phù hợp.

### 14.2. Quy tắc quản lý thay đổi

- Review hai người hoặc phân tách nhiệm vụ cho thay đổi trust roots, allowed issuer/identity và rule cho production.
- Định nghĩa vòng đời signer: tạo, phê duyệt, xoay vòng, thay quyền, thu hồi và nghỉ hưu.
- Có test **positive và negative** khi sửa policy: đúng workflow được phép, workflow khác/repo khác/issuer khác bị chặn.
- Theo dõi các identity vừa phát sinh và key/signing failures; alert nếu policy bị tắt hoặc mở quá rộng.
- Lưu chính sách dưới dạng mã (policy-as-code), ràng buộc với release của cluster/CI, có code review và rollback được kiểm soát.
- Đối với exception, nêu lý do, image digest, environment, owner, thời hạn và biện pháp bù trừ; không cho phép một ngoại lệ vô thời hạn với mọi image.

## 15. Những lỗi thường gặp và cách khắc phục

| Nhầm lẫn | Vì sao sai? | Cách sửa |
|---|---|---|
| “Chữ ký hợp lệ tức là production an toàn.” | Kiểm tra mật mã không tự quyết định quyền ký và lỗ hổng | Ràng buộc identity/issuer, provenance, SBOM/security gate |
| “Tin một OIDC issuer là tin mọi chủ thể.” | IdP có thể xác thực hàng nghìn workflow khác nhau | Exact identity, repository/ref/workflow constraints |
| “Keyless không có khóa nên không cần bảo vệ CI.” | Vẫn có private key tạm thời và OIDC token/job identity | Runner isolation, TTL, audience, hạn quyền workflow |
| “Chứng thư được Fulcio cấp đủ để chấp nhận.” | CA tin cậy không có nghĩa subject được phép ký cho project | Kiểm tra certificate identity và policy |
| “Chứng thư hết hạn thì mọi chữ ký cũ đều sai.” | Có thể có bằng chứng ký trong thời gian cert hợp lệ | Kiểm tra trusted time, policy và status compromise |
| “Tag stable đã được ký tuần trước.” | Tag có thể trỏ sang digest khác | Resolve và verify đúng digest hiện tại |
| “Signer email khớp nhóm là đủ.” | Email không luôn là quyền phát hành | Gắn identity với release workflow/approval |
| “Lấy public key cạnh image rồi verify là đủ.” | Có thể nhận public key của attacker | Ghim khóa từ trust store đã được bảo vệ |
| “Verify bằng CLI xong thì K8s tự chặn image lạ.” | CI verifier và admission là hai điểm kiểm soát khác | Cài/test policy controller và theo dõi runtime |
| “Có bản ghi transparency là đã được phê duyệt.” | Log ghi nhận sự kiện, không đánh giá quyền release | Kết hợp trusted bundle, signer policy, provenance |
| “Claim JSON in ra đúng issuer là token hợp lệ.” | Decode JWT không xác minh chữ ký/exp/aud | Dùng thư viện/verifier tin cậy và certificate chain |

## 16. Checklist phát hành và kiểm tra Kubernetes

- [ ] Image phát hành được nhận diện bằng **digest**, không chỉ tag.
- [ ] Xác định image index và từng platform có liên quan khi image đa kiến trúc.
- [ ] Chữ ký xác minh được bằng Cosign hoặc verifier có trust root/pinned public key được phê duyệt.
- [ ] Với keyless: kiểm tra certificate identity cụ thể, OIDC issuer, chain, thời điểm ký và bundle/transparency theo policy.
- [ ] Với key-based: có public key/key ID được tin và bằng chứng người/workflow có quyền sử dụng signer.
- [ ] Identity thuộc đúng organization/project/workflow/ref/environment; không dùng wildcard quá rộng.
- [ ] Approval của release, commit, build provenance và attestation khớp digest được triển khai.
- [ ] CI job PR không tin cậy không được quyền ký hoặc phát hành production.
- [ ] Token OIDC dùng đúng audience, TTL ngắn, tránh log và hạn chế quyền của runner.
- [ ] Chữ ký/SBOM/attestation có sẵn cho registry mirror hoặc nơi verifier cần truy xuất.
- [ ] Có kế hoạch xử lý khi trust root, signer key, OIDC IdP hoặc runner bị lộ.
- [ ] Chính sách admission kiểm tra image theo digest và từ chối artifact không đạt, có audit log.
- [ ] Kubernetes Pod imageID được đối chiếu với digest/manifest đã xác minh.
- [ ] Negative tests chứng minh issuer sai, identity sai, signature sai và source approval sai đều bị từ chối.
- [ ] Có biên bản quyết định, policy version, thời gian kiểm tra, chủ thể phụ trách và xử lý ngoại lệ.

## 17. Bộ câu hỏi tự kiểm tra

1. “Signature valid” chứng minh điều gì, và chưa chứng minh điều gì?
2. Khác biệt giữa certificate issuer (CA) và OIDC issuer là gì?
3. Vì sao chỉ allowlist `https://token.actions.githubusercontent.com` là chưa đủ?
4. Chứng thư ký keyless ràng buộc identity với public key như thế nào?
5. Khi tag `stable` chuyển từ digest A sang B, phải xác minh lại điều gì?
6. Vì sao một workflow PR không được cấp quyền signing production?
7. Khi certificate hết hạn, điều kiện nào giúp đánh giá một chữ ký đã có từ trước?
8. Vì sao public key dùng verify phải được lấy từ nguồn đáng tin độc lập với image?
9. Negative test identity sai phải được diễn giải ra sao nếu positive test cũng fail?
10. Một image có chữ ký hợp lệ nhưng provenance của source commit sai thì xử lý thế nào?
11. Cần kiểm tra gì thêm trên Kubernetes sau khi CI đã verify image?
12. Chứng cứ trong transparency log có thay release approval không?

**Gợi ý đáp án:** (1) Chữ ký khớp vật liệu xác minh và payload; chưa khẳng định quyền, nguồn gốc hợp lệ hay an toàn; (2) CA cấp cert còn IdP phát hành assertion/token danh tính; (3) IdP có nhiều chủ thể; (4) CA cấp chứng thư gắn khóa với danh tính đã xác thực theo quy trình; (5) digest B và chữ ký/identity/provenance của B; (6) mã PR chưa được duyệt có thể lạm dụng signer; (7) bằng chứng thời điểm ký đáng tin, chain và policy; (8) nếu không attacker có thể tự ký/tự đưa khóa; (9) chưa chứng minh quy tắc identity được thực thi, phải sửa tiền đề; (10) deny và điều tra; (11) admission, imageID runtime và manifest/platform; (12) không.

## 18. Tài liệu tham khảo

- [Sigstore — Overview](https://docs.sigstore.dev/) — Mô hình trust, signer identity và thành phần Sigstore.
- [Sigstore — Cosign](https://docs.sigstore.dev/cosign/overview/) — Ký/xác minh image và các chế độ khóa.
- [Sigstore — Keyless signing](https://docs.sigstore.dev/cosign/signing/signing_with_containers/) — Ký image và các lưu ý về chứng thư.
- [Sigstore — Fulcio](https://docs.sigstore.dev/fulcio/overview/) — CA ngắn hạn kết nối identity từ OIDC.
- [Sigstore — Rekor](https://docs.sigstore.dev/logging/overview/) — Transparency log và bằng chứng ghi nhận.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html) — Identity token, issuer, subject, audience.
- [GitHub Actions — OIDC in cloud providers](https://docs.github.com/en/actions/concepts/security/openid-connect) — Cách GitHub Actions xác thực workload và OIDC claims.
- [OCI Image Specification](https://github.com/opencontainers/image-spec) — Image manifest, index, digest.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — Phân phối image và artifact.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — Tag, digest và behavior khi pull image.
- [SLSA Framework](https://slsa.dev/spec/) — Provenance và bảo đảm chuỗi cung ứng phần mềm.

**Ghi nhớ:** Câu hỏi không phải chỉ là **“Có chữ ký không?”** mà là **“Chữ ký ràng buộc đúng digest nào, được xác minh dưới trust root nào, danh tính bên ký đến từ IdP nào, danh tính ấy có quyền phát hành workload này không, và các bằng chứng nguồn gốc/approval có khớp không?”**. Chỉ khi trả lời đầy đủ, cơ chế xác minh image mới thực sự giúp ngăn artifact không được ủy quyền đi vào registry và Kubernetes.

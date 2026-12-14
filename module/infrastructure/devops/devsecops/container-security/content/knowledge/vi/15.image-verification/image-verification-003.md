# Quản lý khóa ký, quyền sử dụng và bảo vệ khóa

> **Chương:** Xác thực image  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Bối cảnh:** Trong quy trình bảo mật container từ build, quét lỗ hổng, tạo SBOM, phân phối qua registry đến Kubernetes và giám sát runtime, **chữ ký image** giúp xác thực một tuyên bố về artifact cụ thể. Giá trị của chữ ký phụ thuộc trực tiếp vào việc khóa ký, danh tính được phép ký và các gốc tin cậy khi xác minh có được bảo vệ hay không.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **khóa bí mật để ký**, **khóa công khai để xác minh**, **digest image**, **chứng thư/danh tính signer** và **trust policy**; giải thích vì sao “chữ ký đúng về toán học” chưa chắc đã là “image được phép chạy”.
2. Thiết kế toàn bộ vòng đời khóa: yêu cầu cấp mới, sinh khóa, lưu giữ, phân quyền, sử dụng, giám sát, luân chuyển, thu hồi và tiêu hủy; tách biệt nhiệm vụ của developer, CI, release bot, security và registry admin.
3. Lựa chọn hợp lý giữa **khóa lưu trong KMS/HSM**, **khóa do Cosign quản lý**, **signing keyless bằng OIDC** và trường hợp dùng khóa phần cứng; mô tả mối đe dọa riêng của từng cách.
4. Khóa quyền ký vào **danh tính workload, nhánh/đường workflow được bảo vệ, môi trường phát hành, image digest** và cổng scan/approval; không cấp quyền cho code PR không tin cậy.
5. Thực hành ký và xác minh thông điệp giả bằng cặp khóa tạm thời, chứng minh sai nội dung hoặc sai khóa làm verify thất bại; từ đó liên hệ đến kiểm tra chữ ký container image theo digest bằng Cosign.
6. Soạn chính sách verification fail-closed, xây runbook rotation/compromise và lập checklist bằng chứng trước khi cho phép một image vào production.

> **An toàn lab:** Chỉ tạo khóa **giả dùng một lần** trong thư mục lab tách biệt, không đưa private key, token OIDC, kubeconfig, credential registry hoặc dữ liệu thật vào repository, Dockerfile, image, log hay báo cáo. Các ví dụ đăng ký/quản lý khóa trên cloud đều để minh họa; không chạy trên tài khoản sản xuất khi chưa được duyệt.

## 1. Vì sao bảo mật khóa ký là trung tâm của xác thực image?

Một pipeline release có thể làm đúng các bước: build image, quét CVE và secrets, tạo SBOM, ghi provenance và ký manifest digest. Nhưng nếu khóa ký bị đánh cắp, kẻ tấn công có thể ký một image khác bằng **cùng khóa tin cậy**. Nếu quyền ký quá rộng, một job chưa qua review có thể tạo chữ ký hợp lệ. Nếu nơi xác minh tin tất cả khóa trong kho, hệ thống vẫn cho chạy artifact không được phép.

Ba câu hỏi cần trả lời độc lập:

- **Tính toàn vẹn:** Bytes image có khớp với digest/chữ ký đang kiểm tra không?
- **Tính xác thực:** Chữ ký do khóa/danh tính nào tạo, và khóa/danh tính đó có được chúng ta tin cậy không?
- **Quyền phát hành:** Chủ thể vừa ký có **được phép ký image này cho môi trường này, tại thời điểm này**, sau khi hoàn tất các cổng kiểm soát cần thiết không?

~~~mermaid
flowchart LR
  A["Commit được review"] --> B["Build & push image<br/>repo@sha256:D"]
  B --> C["Scan secrets/CVE<br/>SBOM & provenance"]
  C --> G{"Release policy<br/>đã PASS?"}
  G -->|Không| STOP["Không ký, không deploy"]
  G -->|Có| S["Signing service<br/>KMS/HSM hoặc keyless OIDC"]
  S --> SIG["Chữ ký/attestation<br/>subject = digest D"]
  SIG --> V["Verifier độc lập<br/>trust root + signer scope"]
  B --> V
  V -->|PASS| K["Admission/deploy<br/>đúng digest D"]
  V -->|FAIL| DENY["Từ chối workload"]
~~~

**Nguyên tắc cốt lõi:** Không lấy một chữ ký bất kỳ làm bằng chứng release an toàn. Phải kiểm tra **đúng digest**, **đúng danh tính ký**, **đúng phạm vi quyền** và **đúng chính sách**.

## 2. Cấu trúc mật mã: biết mình đang bảo vệ điều gì

### 2.1. Các đối tượng chính

| Đối tượng | Vai trò | Quyền / mức bảo vệ |
| --- | --- | --- |
| **Private signing key** | Tạo chữ ký trên payload | Tuyệt đối hạn chế quyền; ưu tiên không thể export khỏi KMS/HSM |
| **Public verification key** | Xác minh chữ ký được tạo bằng private key tương ứng | Có thể phân phối, nhưng **danh sách khóa được tin** phải được quản lý toàn vẹn |
| **Image manifest/index digest** | Xác định chính xác artifact trong OCI registry | Pin dạng `repo@sha256:<digest>`; khác config digest và hash SBOM |
| **Signature payload / statement** | Ràng buộc subject digest với tuyên bố đã ký | Phải validate đúng schema, subject, thuật toán và các trường bắt buộc |
| **Certificate / OIDC identity** | Gắn khóa ký ngắn hạn với danh tính đã xác thực | Kiểm tra issuer, subject identity, thời gian, chain và trusted root |
| **Trust policy** | Quy định ai được ký artifact nào cho môi trường nào | Thay đổi phải có review/approval, kiểm toán và phân quyền tách biệt |
| **Transparency log / timestamp** | Hỗ trợ phát hiện và chứng minh thời điểm ký theo kiến trúc Sigstore | Không tự làm signer đáng tin; verify chứng cứ, không chỉ thấy log entry |

**Khóa công khai không cần giữ bí mật**, nhưng **cần giữ tính đúng đắn**. Nếu kẻ tấn công thay file `trusted-signers.pub` hoặc cập nhật policy chấp nhận khóa của họ, hệ thống có thể cho image giả qua cổng dù private key phát hành thật vẫn an toàn.

### 2.2. Chữ ký gắn với digest, không gắn với tên tag trôi

Ví dụ:

~~~text
registry.example.invalid/team/api:2.7.0
          │
          └──> sha256:ROOT_INDEX_DIGEST
                    ├── linux/amd64 sha256:AMD64_MANIFEST
                    └── linux/arm64 sha256:ARM64_MANIFEST

Signature / attestation: subject = sha256:ROOT_INDEX_DIGEST
SBOM theo platform: subject = manifest digest tương ứng
~~~

Tag có thể chuyển sang digest khác nếu registry cho phép overwrite. Một chữ ký đã xác minh trên **digest A** không chứng minh image **digest B** cũng được phê duyệt, dù hai image có cùng tag. Với image đa kiến trúc, chính sách phải ghi rõ việc ký **index root**, **leaf manifest** hay cả hai; việc scan theo từng platform không thể thay bằng một chữ ký duy nhất thiếu bằng chứng coverage.

### 2.3. Chữ ký không chứng minh chất lượng nội dung

Kẻ ký đúng quyền vẫn có thể phát hành image có CVE, secrets hoặc package sai do lỗi quy trình. Vì vậy xác thực chữ ký phải đi cùng policy: scan image đúng digest, SBOM/provenance, phép kiểm secrets, review nguồn và kiểm soát Kubernetes. Chữ ký là **bằng chứng về nguồn và tính toàn vẹn của tuyên bố**, không phải phép quét bảo mật thay thế.

## 3. Threat model: những cách khóa ký hoặc quyền ký bị lạm dụng

| Tình huống | Đường tấn công | Hậu quả | Kiểm soát khuyến nghị |
| --- | --- | --- | --- |
| Private key trong Git hoặc Docker image | File `cosign.key` bị commit, `COPY . .`, artifact/log CI | Ai có khóa có thể ký giả | KMS/HSM, secret scanner, context allowlist, không xuất private key |
| Khóa trong biến môi trường job | Job in env, debug `set -x`, plugin không tin cậy đọc env | Lộ khóa/passphrase | KMS signing API hoặc OIDC ngắn hạn; giới hạn secrets và log |
| PR chưa review chạy bước signing | Workflow từ fork gọi job có quyền ký | Ký image của người không được phép | Không cấp signing identity/permission cho untrusted PR; protected workflow/environment |
| Một khóa dùng cho mọi môi trường | Khóa dev có quyền ký production | Phá vỡ ranh giới môi trường | Tách signer identity/key và trust policy dev/staging/prod |
| Bot ký có quyền sửa IAM/policy | Bot tự cấp quyền hoặc thêm signer mới | Bypass phân tách nhiệm vụ | Signing bot chỉ có Sign; admin/key manager riêng |
| Trust store có thể sửa từ app repo | PR thêm public key tấn công vào policy | Image giả vẫn verify PASS | Policy nằm trong repo được bảo vệ, review riêng, admission trust anchor độc lập |
| Chỉ kiểm chữ ký toán học | Kẻ tấn công ký bằng khóa riêng hợp lệ của mình | False sense of trust | Allowlist signer identity, issuer, repo/workflow/environment và digest |
| Keyless OIDC bị lấy nhầm subject | CI dùng branch/pull_request identity hoặc regex quá rộng | Ký bởi workflow không đúng | Exact issuer/identity theo policy, token audience, ref/environment, branch protection |
| Key rotation không cập nhật verifier | Signing key mới được triển khai trước trust policy | Release mới bị chặn hoặc team bỏ qua verification | Rotation có giai đoạn overlap và test allow/deny |
| Khóa bị lộ nhưng chưa thu hồi trust | Artifact giả vẫn được xác minh | Supply-chain incident kéo dài | Freeze signing, revoke/deny key, kiểm tra provenance và audit, phát hành lại |

**Không có “cất khóa an toàn” nếu quyền dùng khóa bị cấp sai.** Một KMS giữ private key không export được vẫn có thể ký payload của kẻ tấn công nếu IAM cho người đó quyền `Sign`.

## 4. Mô hình sử dụng khóa: nên chọn phương án nào?

### 4.1. Khóa file do Cosign tạo: phù hợp lab, có hạn chế trong production

Cosign có thể tạo cặp `cosign.key` và `cosign.pub`. File private key được mã hóa bằng passphrase nhưng vẫn là **file có thể sao chép**. Nếu cả khóa và passphrase bị lộ, đối tượng khác có thể ký.

Phù hợp với lab offline, môi trường ít rủi ro hoặc quá trình chuyển tiếp đã được kiểm soát. Đối với production, cần kiểm cách lưu file, password, backup, rotation, phân quyền trên runner và việc khóa có thể export. **Không** lưu khóa/password cùng một Secret hoặc trong cùng repository chỉ vì tiện quản lý.

### 4.2. KMS/HSM: ranh giới quyền ký

Cloud KMS, HSM hoặc dịch vụ bảo mật tương ứng có thể tạo và giữ private key trong vùng quản lý riêng; client gửi yêu cầu ký dữ liệu/băm theo API và nhận chữ ký, **không nhận private key thô**. Tính năng, thuật toán và khả năng export phụ thuộc dịch vụ/key type.

~~~mermaid
flowchart LR
  CI["CI release identity<br/>OIDC/workload identity"] --> IAM["IAM policy<br/>Sign: key release"]
  IAM --> KMS["KMS/HSM<br/>private key không xuất"]
  KMS --> SIGN["Chữ ký trên<br/>digest/payload"]
  PUB["Public key/Trust policy<br/>được review riêng"] --> VERIFY["Verifier độc lập"]
  SIGN --> VERIFY
  IMAGE["repo@sha256:D"] --> VERIFY
~~~

**Ưu điểm:** Phân quyền tập trung, audit từng thao tác, khả năng khóa/disable/rotate và không cần đưa private key vào container hoặc disk CI.

**Giới hạn:** IAM sai vẫn dẫn đến ký sai; KMS không tự kiểm release gate đã PASS hay chưa. Nếu API `Sign` nhận dữ liệu tự do, pipeline phải bảo vệ điều kiện được gửi tới KMS và policy xác minh phải đủ hẹp.

### 4.3. Keyless Sigstore: không có private key dài hạn trong CI

Trong mô hình keyless của Sigstore, công cụ tạo khóa ký **ngắn hạn**, lấy chứng thư từ Fulcio gắn public key với danh tính OIDC đã xác thực và lưu chứng cứ ký trong bundle/registry; thông tin transparency log (Rekor) hỗ trợ xác minh.

Ưu điểm: không phải phân phối/backup private key dài hạn cho từng release bot. **Nhưng** OIDC token, workflow chạy với quyền ký, cấu hình issuer, trust root và tính toàn vẹn của bản release vẫn là tài sản cần bảo vệ.

Ví dụ **identity được kỳ vọng** của một GitHub Actions workflow phát hành:

~~~text
OIDC issuer:
  https://token.actions.githubusercontent.com

Expected signer identity (illustrative):
  https://github.com/ORG/REPO/.github/workflows/release.yml@refs/heads/main

Allowed repository/workflow:
  ORG/REPO + release.yml (protected) + main
~~~

Đây chỉ là **mẫu hình**: identity thực tế phụ thuộc môi trường và tool. Policy phải đối chiếu chính xác giá trị certificate chứa, không tự gán danh tính theo tên file trong repo. Nhánh `main` cũng phải được bảo vệ; nếu bất kỳ ai sửa được workflow trên main, “exact identity” chưa đủ.

### 4.4. So sánh các lựa chọn

| Tiêu chí | Local key file | KMS/HSM | Keyless OIDC |
| --- | --- | --- | --- |
| Private key dài hạn | Có | Có thể do KMS giữ, thường không export | Không yêu cầu phân phối private key dài hạn |
| Điểm cần bảo vệ | File key và passphrase | IAM, key policy, token CI và quyền Sign | OIDC issuer/subject, workflow, token, Fulcio/trust root |
| Audit | Tự thu thập từ runner | API audit thường tập trung | CI logs, transparency log, attestation bundle |
| Rotation | Phân phối public key mới, cập nhật signer | Version/key mới và verifier/allowlist | Rotate trust root và thay đổi identity policy khi cần; ephemeral cert tự hết hạn |
| Mức độ phù hợp | Lab/dev, quy trình nhỏ đã kiểm soát | Ký phát hành tổ chức cần kiểm soát quyền mạnh | CI/CD hiện đại có OIDC đáng tin và policy issuer/subject chặt |

Không có mô hình duy nhất đúng cho mọi tổ chức. Chọn theo quản trị khóa, hạ tầng đang dùng, yêu cầu offline, chính sách chứng thực và khả năng xác minh của Kubernetes/registry.

## 5. Vòng đời khóa ký: từ tạo mới đến hủy bỏ

### Giai đoạn 1 — Đề nghị và phê duyệt

Ghi rõ:

- **Mục đích:** ký image release, ký SBOM/provenance, ký môi trường staging hay production?
- **Scope:** repository/namespace, môi trường, workflow, branch, CI job, owner, reviewer.
- **Thuật toán/chuẩn:** dùng loại khóa và cách ký tương thích với Cosign, KMS và policy; tránh tự xây định dạng chữ ký.
- **Thời gian sống:** ngày kích hoạt, chu kỳ rotation, quy tắc vô hiệu hóa và kế hoạch thay thế.
- **Phân tách nhiệm vụ:** người quản trị KMS không đồng thời là người tự quyết định toàn bộ nội dung release.

### Giai đoạn 2 — Sinh khóa và ghi nhận danh tính

Ưu tiên sinh khóa **bên trong KMS/HSM** nếu giải pháp hỗ trợ và chính sách yêu cầu không export. Tạo metadata key ID/version/ARN, thuật toán, trạng thái, owner, environment và public key. Đối với file key, dùng nguồn entropy đáng tin, passphrase mạnh và phân quyền file.

**Không** sinh private key trực tiếp bằng lệnh in ra stdout, chụp màn hình hoặc lưu vào artifact store có quyền đọc rộng. Không bao giờ dùng chung khóa thử nghiệm cho production.

### Giai đoạn 3 — Cấp quyền và vận hành ký

- Token/identity của release job chỉ có quyền **Sign** trên key đã định, không có quyền create/update key policy, disable audit, schedule deletion hay cấp Sign cho người khác.
- Kiểm tra điều kiện phát hành trước khi cho gọi ký: mã nguồn đã review, builder phù hợp, scan CVE/secrets, SBOM, provenance và image digest đã pin.
- Ghi audit request: **ai, khi nào, key ID/version, digest subject, workflow, release ID, kết quả**. Không ghi private key, OIDC token hoặc sensitive signing request payload vào log công khai.
- Chặn retry vô hạn hoặc sử dụng Signing API ngoài release job; giám sát lưu lượng bất thường, đặc biệt ngoài giờ hoặc từ danh tính/đường mạng lạ.

### Giai đoạn 4 — Phân phối public key/trust policy

Public key có thể công khai nhưng **policy tin cậy** phải được bảo vệ bằng review và quyền chỉnh sửa riêng. Thay khóa/signing identity phải kéo theo thay đổi được phê duyệt trong verifier (admission controller, CI release gate, registry policy), có test âm tính với signer không được phép.

### Giai đoạn 5 — Rotate, retire và khôi phục

Luân chuyển có kế hoạch bằng cách bổ sung signer mới, xác minh cả artifact mới và cũ trong giai đoạn chuyển tiếp, sau đó dừng ký bằng key cũ. Chính sách verify phải phân biệt **artifact lịch sử hợp lệ** với **chữ ký mới không được chấp nhận từ key đã retire**, nếu hệ thống yêu cầu kiểm soát theo thời gian. Không giữ mọi key cũ trong trust store vô thời hạn một cách mặc định.

### Giai đoạn 6 — Thu hồi khi nghi lộ

**Suspected compromise** khác rotation bình thường. Khóa/danh tính bị nghi bị lộ cần bị disable/revoke/freeze theo playbook, rà soát artifact đã ký trong cửa sổ ảnh hưởng, cập nhật trust policy để từ chối chữ ký không đủ tin cậy và theo dõi hậu sự cố. Hành động phải lưu lại bằng chứng, không chỉ xóa file key.

## 6. Phân quyền theo vai trò và nguyên tắc “không ai có mọi quyền”

| Vai trò | Nên được phép | Không nên được phép |
| --- | --- | --- |
| Developer | Commit code, mở PR, chạy kiểm tra không cần signing quyền cao | Đọc production private key hoặc sửa trust roots |
| CI builder | Build candidate và push đến quarantine; tạo SBOM/scan | Dùng production key để ký PR chưa review |
| Security gate | Đánh giá scan/attestation, phê duyệt chính sách | Sửa image sau khi phê duyệt mà giữ nguyên digest/record |
| Release signer | Gửi request `Sign` cho đúng key của release khi gate PASS | `CreateKey`, `PutKeyPolicy`, disable audit, ký artifact ngoài scope |
| KMS admin | Quản trị lifecycle và IAM theo approval | Tự duyệt một image rồi ký thay release job mà không có kiểm soát |
| Registry admin | Quản lý quyền push/delete/retention | Dùng quyền registry để thêm một signer vào trust policy |
| Verifier/admission | Đọc public key/trust roots, kiểm chữ ký và subject | Sign, thay trust roots, tắt validation |
| Incident responder | Thu thập audit, khóa identity theo quy trình, điều phối khôi phục | Im lặng thêm khóa tạm vào production allowlist |

**Chính sách quan trọng:** Một agent có quyền ký nhưng không có quyền đưa image lên release registry sẽ khó che giấu thay thế hơn; một agent được push nhưng không có quyền ký cũng không tự tạo được artifact được verifier chấp nhận. Dĩ nhiên vẫn phải bảo vệ riêng **quyền sửa verifier policy**.

### Những điều kiện cần áp vào identity

Một signing request từ CI nên có các điều kiện có thể kiểm tra và audit, ví dụ:

~~~text
environment      = production
repository       = ORG/REPO
workflow         = .github/workflows/release.yml
git_ref          = refs/heads/main (protected)
approval         = release-environment approved
artifact_subject = registry.example.invalid/team/api@sha256:<DIGEST>
policy_result    = PASS for this exact digest
signing_identity = approved CI workload
~~~

Các trường trên mô tả **policy mong muốn**, không phải một schema IAM/YAML sẵn có. Điều kiện có thể được enforce qua workload identity, CI environment protection, release service và admission policy. Nếu phần nào chỉ là metadata tự khai báo không được ký/kiểm chứng, kẻ tấn công có thể giả mạo.

## 7. Kiểm chứng phải gắn với danh tính và quyền, không chỉ khóa hợp lệ

### 7.1. Với public key cụ thể

Ví dụ minh họa trong registry sandbox đã cấu hình:

~~~bash
# Đây là reference ảnh đã push, thay digest chính xác từ registry.
IMAGE="registry.example.invalid/team/api@sha256:<64_HEX_DIGEST>"

# Người ký (chỉ trong môi trường được cấp quyền):
# cosign sign --key cosign.key "$IMAGE"

# Người xác minh dùng public key được tin cậy từ kênh riêng:
cosign verify --key release-trusted.pub "$IMAGE"
~~~

Lệnh `cosign verify --key` kiểm tra chữ ký của đúng image được tham chiếu và public key đã cung cấp. **Nhưng** nếu bạn lấy `release-trusted.pub` từ chính image chưa đáng tin hoặc từ URL người phát hành tự khai báo, kiểm tra không có giá trị xác thực độc lập. Public key phải đến từ một trust store được quản trị.

### 7.2. Với keyless identity

~~~bash
# Tham chiếu digest và danh tính giả được phê duyệt trong policy.
IMAGE="registry.example.invalid/team/api@sha256:<64_HEX_DIGEST>"
EXPECTED_IDENTITY="https://github.com/ORG/REPO/.github/workflows/release.yml@refs/heads/main"
EXPECTED_ISSUER="https://token.actions.githubusercontent.com"

cosign verify "$IMAGE" \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER"
~~~

**Lưu ý:** Những chuỗi `ORG/REPO` và digest là placeholder; không phải danh tính được tất cả provider dùng. Bộ xác minh cần đúng trusted root và kiểm chứng chứng thư/timestamp/transparency theo khả năng của phiên bản Cosign, cùng chính sách identity đã được review. Sử dụng regex `.*` hoặc kiểm issuer mà không kiểm subject có thể làm mất tính chọn lọc.

### 7.3. Với KMS URI

Cosign hỗ trợ tham chiếu khóa KMS bằng URI phụ thuộc provider như `awskms://`, `gcpkms://`, `azurekms://`. Ví dụ **cấu trúc lệnh, không chạy với khóa thật**:

~~~bash
IMAGE="registry.example.invalid/team/api@sha256:<64_HEX_DIGEST>"
KEY_URI="awskms:///arn:aws:kms:REGION:ACCOUNT_ID:key/KEY_ID"

# Chỉ job release có identity được cấp quyền Sign mới được chạy:
# cosign sign --key "$KEY_URI" "$IMAGE"

# Lấy public key qua kênh có xác minh quyền và quản trị tin cậy:
# cosign public-key --key "$KEY_URI" > release.pub
# cosign verify --key release.pub "$IMAGE"
~~~

Người xác minh có thể dùng **public key đã được phê duyệt**, không cần có quyền `Sign`. Cần chú ý cấu trúc URI/thuật toán/permission theo provider, tài liệu Cosign và bản CLI của tổ chức.

## 8. Lab A — ký một thông điệp giả và kiểm tra chữ ký sai nội dung

**Mục tiêu:** Hiểu bản chất bảo vệ private key và phân biệt tính toàn vẹn với quyền phát hành. Lab dùng **OpenSSL 3.x** với Ed25519 trên Linux/macOS/WSL/Git Bash; không cần registry, cloud hay token thật.

**Giới hạn:** Đây là **lab mật mã cục bộ**, không phải chữ ký OCI/Cosign. Khóa PEM ở lab được sinh cho mục đích thử nghiệm và **không dùng cho production**. Các lệnh tạo ra file trong một thư mục bài tập mới, không ghi vào source repo đang làm việc.

### Bước 1. Tạo workspace và cặp khóa tạm

~~~bash
# Tạo thư mục mới ở HOME; chọn tên khác nếu đã tồn tại.
mkdir -m 700 "$HOME/signing-key-lab"
cd "$HOME/signing-key-lab"
umask 077

openssl version
openssl genpkey -algorithm ed25519 -out lab-private.pem
openssl pkey -in lab-private.pem -pubout -out lab-public.pem

# Chỉ in quyền/metadata, KHÔNG in nội dung private key.
ls -l lab-private.pem lab-public.pem

# Artifact giả tượng trưng cho một statement được gắn digest.
printf '%s\n' 'release=example; subject=sha256:AAA; status=approved' \
  > approval.txt
~~~

**Kết quả mong đợi:** `lab-private.pem` và `lab-public.pem` tồn tại. Private key chỉ đọc/ghi bởi user chủ sở hữu theo `umask` (tùy filesystem), public key dùng để verify. **Không** làm các bước này trong thư mục Git, không đưa `lab-private.pem` lên storage hoặc chat.

### Bước 2. Ký và verify

~~~bash
# Ed25519 ký message gốc (rawin); chữ ký là file nhị phân.
openssl pkeyutl -sign -rawin \
  -inkey lab-private.pem \
  -in approval.txt \
  -out approval.sig

# Verify bằng public key tương ứng.
openssl pkeyutl -verify -rawin -pubin \
  -inkey lab-public.pem \
  -in approval.txt \
  -sigfile approval.sig
~~~

**Kết quả mong đợi:** `Signature Verified Successfully`, exit code `0`. Chữ ký bảo vệ **bytes của `approval.txt`**, không tự chứng minh statement này được release manager phê duyệt. Người kiểm tra vẫn phải biết public key đến từ tổ chức nào.

### Bước 3. Một byte thay đổi, verify phải thất bại

~~~bash
printf '%s\n' 'release=example; subject=sha256:BBB; status=approved' \
  > tampered.txt

if openssl pkeyutl -verify -rawin -pubin \
  -inkey lab-public.pem \
  -in tampered.txt \
  -sigfile approval.sig >/dev/null 2>&1; then
  echo "FAIL: altered message was accepted" >&2
  exit 1
else
  echo "PASS: altered message rejected"
fi
~~~

**Kỳ vọng:** `PASS: altered message rejected`. Đây là phép thử âm tính quan trọng: kiểm thử chỉ có trường hợp “đúng chữ ký” không bắt được hệ thống bỏ qua signature check.

### Bước 4. Chữ ký hợp lệ nhưng sai trust root

~~~bash
# Sinh cặp khóa tấn công giả độc lập, chỉ trong lab.
openssl genpkey -algorithm ed25519 -out lab-unknown-private.pem
openssl pkey -in lab-unknown-private.pem \
  -pubout -out lab-unknown-public.pem

# Unknown signer có thể ký đúng cùng nội dung bằng khóa của họ.
openssl pkeyutl -sign -rawin \
  -inkey lab-unknown-private.pem \
  -in approval.txt -out approval-unknown.sig

# Từ chối nếu cố verify chữ ký mới bằng public key được tin cậy ban đầu.
if openssl pkeyutl -verify -rawin -pubin \
  -inkey lab-public.pem \
  -in approval.txt \
  -sigfile approval-unknown.sig >/dev/null 2>&1; then
  echo "FAIL: untrusted signer accepted" >&2
  exit 1
else
  echo "PASS: untrusted signer rejected by lab trust root"
fi

# Unknown signer có thể tự verify bằng key của chính họ,
# nhưng điều đó KHÔNG làm họ thành signer được production tin cậy.
openssl pkeyutl -verify -rawin -pubin \
  -inkey lab-unknown-public.pem \
  -in approval.txt -sigfile approval-unknown.sig
~~~

**Kỳ vọng:** Chữ ký của khóa lạ hợp lệ với `lab-unknown-public.pem` nhưng **bị từ chối** khi trust store chỉ chứa `lab-public.pem`. Điều này mô phỏng đúng vấn đề: *mật mã đúng + signer sai policy = phải FAIL*.

### Bước 5. Đóng lab và dọn khóa an toàn

Khi kết thúc, xác minh bạn đang ở đúng `$HOME/signing-key-lab` và không sử dụng khóa ở nơi khác. Có thể dọn thư mục thử nghiệm do chính bạn tạo theo quy định hệ thống. Việc xóa file không đảm bảo xóa an toàn khỏi SSD, snapshot/backup; vì thế **không bao giờ thử với private key thật** trong lab.

**Câu hỏi kiểm tra:** Nếu một người sao chép `lab-private.pem` trước khi bị xóa, chữ ký mới do người đó tạo có thể vẫn được verify bằng `lab-public.pem` không? **Có** — nếu trust store còn chấp nhận public key cũ; đó là lý do việc xóa/rotate private key không đủ khi nghi lộ.

## 9. Lab B — Cosign xác minh image đã pin digest

**Mục tiêu:** Đưa nguyên lý ở Lab A sang container image. Lab B gồm thao tác **chỉ đọc** để verify (nếu có image đã ký trong registry sandbox), cùng một luồng phát hành minh họa cho người được cấp quyền signing. Không tự ký image production.

**Điều kiện:** Cài Cosign và kiểm tra bản CLI `cosign version`; được cấp đúng image digest, trusted public key **từ kênh quản trị tin cậy**, hoặc identity/issuer keyless. Registry phải hỗ trợ truy vấn artifact/chữ ký.

### Bước 1. Chốt image theo digest trước khi verify

~~~bash
cosign version

# Người quản trị cung cấp digest thật của manifest/index đã phát hành.
IMAGE="registry.example.invalid/team/api@sha256:<64_HEX_DIGEST>"

# Nếu image chưa được ký/không truy xuất được, EXPECT FAIL, không bỏ qua.
cosign verify --key ./approved-release.pub "$IMAGE"
~~~

**Điều kiện PASS:** (1) công cụ trả exit 0; (2) public key đã được quản trị và đúng phạm vi; (3) subject digest trong payload khớp image; (4) repository/workflow/environment tương ứng với policy; (5) nếu policy yêu cầu attestation hoặc platform coverage thì đã kiểm riêng.

**Cảnh báo:** `cosign verify` nhận `--key` là file khóa công khai. Nếu công cụ báo “no signatures found”, “signature invalid” hoặc registry không cho pull, đó là lỗi cần phân loại; không tự chuyển sang `--insecure-ignore-*` hoặc bỏ verify để hoàn thành job.

### Bước 2. Keyless: verify đúng OIDC identity

~~~bash
IMAGE="registry.example.invalid/team/api@sha256:<64_HEX_DIGEST>"

cosign verify "$IMAGE" \
  --certificate-identity \
    "https://github.com/ORG/REPO/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer \
    "https://token.actions.githubusercontent.com"
~~~

**Kỳ vọng:** Chỉ PASS khi artifact có signature/cert phù hợp chính sách và trusted root. Nếu certificate identity thực của tổ chức khác mẫu, hãy dùng giá trị đã kiểm từ nguồn chính thức. Một issuer hợp lệ nhưng identity của fork/branch khác **phải FAIL** khi không thuộc allowlist.

### Bước 3. Minh họa cách ký trong registry sandbox (tùy chọn)

Nếu đã có **sandbox registry**, token push hợp lệ và **khóa thử nghiệm riêng của nhóm**, người có quyền có thể làm:

~~~bash
# Sử dụng image tham chiếu theo digest CHÍNH XÁC đã được scan/approve.
# IMAGE="sandbox-registry.example.invalid/team/demo@sha256:<digest>"

# Sinh cặp khóa thử nghiệm trong môi trường sandbox an toàn,
# Cosign yêu cầu passphrase cho private key:
# cosign generate-key-pair

# Chỉ release job được cấp quyền push chữ ký mới được ký:
# cosign sign --key cosign.key "$IMAGE"

# Người xác minh từ job khác nhận public key qua trust store đã duyệt:
# cosign verify --key cosign.pub "$IMAGE"
~~~

**Không bỏ dấu comment để chạy trong production.** Với Cosign key-based, `cosign.key` là private key mã hóa nhưng sao chép được. Thử nghiệm này cần kiểm soát file, passphrase, quyền push, việc đăng log và việc lưu signature trong registry. Ký image từ tag chưa pin digest là lỗi thường gặp; luôn pin chính digest trước lệnh ký.

## 10. Lab C — lập ma trận quyền ký và kiểm tra âm tính

**Mục tiêu:** Biến yêu cầu least privilege thành phép thử có kết quả quan sát được. Dùng dữ liệu **giả**; không thay đổi IAM thật.

### Bước 1. Lập bảng chính sách

| Principal | Dev key | Staging key | Prod key | Sửa trust policy | Kết luận |
| --- | --- | --- | --- | --- | --- |
| Developer cá nhân | Không (hoặc sandbox key riêng) | Không | Không | Không | PR không được ký release |
| CI build job | Có thể ký candidate bằng key riêng | Không | Không | Không | Chỉ xây/scan, không tự phát hành |
| CI staging release | Không | **Sign** | Không | Không | Tách biệt môi trường |
| CI production release | Không | Không | **Sign** khi gate PASS | Không | Quyền ký giới hạn theo identity |
| KMS admin | Manage key theo approval | Manage | Manage | Không mặc định | Không tự quyết định release |
| Policy admin/security | Không có quyền Sign | Không | Không | **Theo review** | Trust root độc lập |
| Admission verifier | Public verify | Public verify | Public verify | Không | Chỉ đọc/verify |

### Bước 2. Kiểm tra những yêu cầu bị từ chối

~~~text
TEST-01: Untrusted PR tries to use prod key
  expected: DENY
  evidence: IAM/workflow condition fails; no successful KMS Sign event

TEST-02: Staging release identity tries to sign prod image
  expected: DENY
  evidence: wrong environment/key scope

TEST-03: Prod release tries to sign digest never passed scan gate
  expected: DENY
  evidence: approval record absent or subject mismatch

TEST-04: Correct signature, wrong OIDC workflow/branch
  expected: DENY
  evidence: certificate identity fails allowlist

TEST-05: Signature valid for digest A, deploy digest B
  expected: DENY
  evidence: subject digest differs

TEST-06: KMS key disabled after compromise
  expected: DENY new signing; verification of old signatures follows
            an explicitly reviewed historic trust/revocation policy

TEST-07: Identity has Sign but also policy-admin permissions
  expected: POLICY FAIL
  evidence: separation-of-duties check
~~~

**Điều cần phân biệt:** Deny ở KMS vì IAM không cho ký là một lớp; deny ở admission vì signer/subject không thuộc trust policy là lớp khác. Cả hai cần phép thử âm tính. Một workflow giả lập chỉ pass trên dữ liệu text **không thay thế** phép thử với principal thực trên sandbox.

### Bước 3. Hạng mục audit định kỳ

- So sánh danh sách principal có quyền Sign ở thực tế với danh sách được phê duyệt.
- Kiểm tra người được sửa key policy, disable logging, schedule deletion và chỉnh verifier configuration.
- Tìm API `Sign` ngoài lịch phát hành, ngoài runner/network kỳ vọng hoặc vượt ngưỡng tần suất.
- Liệt kê tất cả image digest đã ký bằng key/identity bị thay đổi, bao gồm release index và leaf manifests.
- Xác nhận job PR từ fork không được nhận OIDC/token có quyền ký production.
- Kiểm thử keyless signer từ workflow/branch không được phép **phải bị từ chối**.

## 11. Rotation an toàn: không chặn production, không mở trust vô hạn

### 11.1. Quy trình bình thường

~~~mermaid
flowchart TB
    K1["Key V1 đang ký<br/>Verifier tin V1"] --> NEW["Tạo key V2<br/>tại KMS/HSM"]
    NEW --> RV["Review public key V2<br/>và signer policy"]
    RV --> BOTH["Verifier cho phép V1/V2<br/>trong cửa sổ chuyển tiếp"]
    BOTH --> SWITCH["Release bot chỉ ký mới<br/>bằng V2"]
    SWITCH --> TEST["Test image mới PASS<br/>image sai signer FAIL"]
    TEST --> RETIRE["Dừng Sign bằng V1"]
    RETIRE --> ARCHIVE["Lưu chứng cứ lịch sử,<br/>đặt expiry/retirement policy"]
~~~

Các bước phải có **rollback plan**, nhưng rollback không được tự động cho phép key bị lộ. Với rotation dự kiến, có thể cần giữ verify cho artifact lịch sử ký bằng V1 trong phạm vi thời gian có hiệu lực. Với **compromise**, phải đánh giá nghiêm ngặt thời điểm phát hành, nguồn signer, các bản đã được ký trong giai đoạn nghi ngờ và chính sách thu hồi/loại bỏ trust.

### 11.2. Những lỗi thường gặp

- Đổi signing key trước khi cập nhật verifier: release mới bị chặn, dẫn tới xu hướng tắt verify “tạm thời”.
- Thêm key mới vào production trust store nhưng không ràng buộc repository/CI identity/environment.
- Giữ tất cả key cũ mãi mãi: bất kỳ private key cũ bị lộ nào cũng có thể tiếp tục ký được chấp nhận.
- Chỉ rotate file private key nhưng không kiểm tra backup, CI artifacts, logs và token đã bị lộ.
- Dùng key alias mà không ghi cụ thể key ID/version ở thời điểm ký: kiểm toán khó xác định bản nào được sử dụng.
- Giả định keyless không cần rotation: trust root, identity, workflow, OIDC policies và chứng thư cũng có lifecycle.

### 11.3. Trường hợp signer bị vô hiệu hóa

Khi một KMS key bị disabled, **không thể thực hiện ký mới** bằng key đó theo API chính sách. Tuy vậy, chữ ký đã tạo trước đó vẫn có thể được verify bằng public key tương ứng về mặt toán học. **Quyết định tiếp tục tin chữ ký cũ hay không là chức năng của trust/revocation policy**, không phải hệ quả tự động của disable key.

## 12. Playbook khi nghi private signing key hoặc OIDC signing identity bị lộ

**Dấu hiệu:** chữ ký image từ workflow lạ, số lượng API Sign bất thường, commit dùng signing credentials không có phê duyệt, public image chứa file `cosign.key`, đổi trust policy bất thường, hoặc bot release chạy trên nhánh PR không tin cậy.

1. **Kích hoạt incident response:** lập incident ID, thông báo người chịu trách nhiệm, lưu audit và artifact có quyền hạn; không đẩy private key hoặc mẫu nhạy cảm vào chat công khai.
2. **Ngăn ký thêm:** disable/revoke key hoặc identity/token bị nghi theo khả năng của provider; đóng băng release không đủ xác minh. Không chỉ xóa khóa khỏi máy một developer.
3. **Khoanh vùng:** ghi key ID/version, OIDC subject/issuer, thời gian nghi lộ, CI runs, registry repos, digests và chữ ký/attestation được tạo trong khoảng đó.
4. **Xác định artifact có thể bị ảnh hưởng:** liệt kê các digest đã ký, đối chiếu release approvals, SBOM/CVE scan, provenance, trust root và bản đã deploy; xem xét image multi-platform và bản sao cache.
5. **Bảo vệ verifier:** cập nhật allowlist/denylist key hoặc identity bị nghi, làm cứng policy và kiểm tra có actor nào sửa public key/trust roots hay không. Đảm bảo các job từ chối artifact không đáp ứng rule.
6. **Thay danh tính ký:** tạo key/identity mới dưới quyền chặt hơn, review trust policy, kiểm thử negative cases và ký/phát hành lại image đã được xác minh, pin digest mới nếu rebuild.
7. **Giám sát hậu sự cố:** xem container runtime logs, registry pull audit, dấu hiệu khai thác, thay đổi Pod image, quyền IAM và secrets có thể bị lộ. Rotate credential khác nếu có bằng chứng.
8. **Khép sự cố có kiểm chứng:** lưu nguyên nhân gốc, quyết định xử lý chữ ký lịch sử, mốc key rotation, người phê duyệt và kết quả thử deny signer cũ.

### Mẫu bản ghi phục vụ kiểm toán (không chứa bí mật)

~~~yaml
incident: "SEC-SIGN-EXAMPLE"
environment: "production"
signing_model: "kms"
key_id: "REDACTED-APPROVED-ID"
key_version: "v1"
suspected_window: "YYYY-MM-DDTHH:MM:SSZ .. YYYY-MM-DDTHH:MM:SSZ"
affected_subjects:
  - "registry.example.invalid/team/api@sha256:<DIGEST>"
observed_identity: "approved-ci-release-principal"
evidence:
  - "restricted-audit-event-id"
  - "release-approval-id"
actions:
  - "disabled affected signing authority"
  - "updated verifier trust policy"
  - "reviewed signed image digest inventory"
  - "rotated and validated replacement authority"
owner: "security-incident-commander"
status: "under-investigation"
~~~

## 13. Triển khai kiểm tra chữ ký ở admission và runtime

### 13.1. Những trường policy phải chặn

Admission policy khi tạo Pod có thể yêu cầu:

1. Tham chiếu image **theo digest**, không chỉ tag `latest` hoặc tag bất kỳ có thể đổi.
2. Registry/repository thuộc danh sách được phép.
3. Chữ ký hợp lệ trên **đúng subject digest** và dạng artifact được tổ chức sử dụng.
4. Signer identity/key ID/trusted root thuộc danh sách production; đúng OIDC issuer/workflow/ref/environment nếu là keyless.
5. Attestation/SBOM/provenance và điều kiện khác đạt policy (ví dụ signed SBOM đúng digest/architecture và scan không vượt ngưỡng).
6. Khi registry, verifier hoặc trusted root không truy xuất được: **fail closed** theo chính sách môi trường, tránh âm thầm bỏ bước verify.

**Không** đặt private key trong Pod chỉ để verifier hoạt động. Admission cần public trust root hoặc phương thức verify phù hợp, và phải có quyền đọc OCI signatures/referrers. Private key thuộc phía signing service/CI đã cách ly.

### 13.2. Phân biệt admission và runtime

Admission thường kiểm tra khi tạo/cập nhật object theo các điều kiện của policy, nhưng không tự kiểm lại mọi container đang chạy mỗi khi key bị thu hồi hoặc tag đổi. Tổ chức cần cơ chế **continuous audit**: rà soát Pod đang chạy theo digest/platform, so chữ ký/trust policy mới, đưa ra yêu cầu rollout/eviction hoặc incident nếu cần.

Một image dùng tag mutable có thể đổi digest giữa các lần pull; ngay cả khi admission thấy tag hợp lệ, nội dung có thể đổi sau đó. Kết hợp **tag immutable** ở registry với **pin digest** và verify subject cụ thể, ngoài kiểm tra runtime trên node.

### 13.3. Tránh các “lối tắt” khiến kiểm tra trở thành hình thức

- `cosign verify ...` nhưng public key lấy trực tiếp từ registry/image chưa được tin: attacker có thể cấp key của chính họ.
- `cosign verify --check-claims=false` hoặc vô hiệu hóa một bước xác thực chỉ để qua lỗi: có thể bỏ qua ràng buộc subject/payload.
- Chỉ kiểm certificate issuer mà bỏ qua signer identity.
- Chấp nhận mọi workflow của một tổ chức mà không giới hạn repository/branch/release environment.
- Bật admission policy ở chế độ audit mà báo cáo là “enforced”; cần kiểm tra mode thực tế.
- Bỏ verify khi gặp mạng chậm hoặc lỗi truy xuất chữ ký.
- Cho admin CI hoặc release bot tự sửa policy allowlist signing identity.

## 14. Checklist bảo vệ khóa ký trước khi release

| Nhóm kiểm tra | Câu hỏi bắt buộc | Bằng chứng PASS |
| --- | --- | --- |
| Tạo và sở hữu | Key được sinh ở đâu, owner/backup và thuật toán là gì? | Inventory, key ID/version, approval |
| Tách môi trường | Production và staging có authority khác nhau? | KMS/IAM/trust policy |
| Chống xuất khóa | Private key có nằm trong image/Git/CI artifact/log? | Secret scan, KMS key policy và review |
| Quyền sử dụng | Principal nào có Sign? Có tách policy admin không? | IAM diff, role matrix, denial tests |
| CI identity | PR chưa review hoặc workflow lạ có được quyền ký? | Branch/environment protection, test untrusted PR |
| Gate phát hành | Ký chỉ sau scan/SBOM/review cho **đúng digest**? | Release record & attestation subject |
| Trust roots | Public key/issuer có đến từ nguồn tin cậy độc lập? | Policy review, protected config |
| Keyless | Issuer, subject, timestamp và bằng chứng log được verify đúng? | Verification logs đã che dữ liệu |
| Registry | Chữ ký/attestation theo digest có truy xuất và được giữ lại? | OCI artifact/referrers check, retention |
| Multi-platform | Root/leaf manifests phù hợp chữ ký và SBOM? | OCI index mapping, coverage report |
| Rotation | Có overlap có hạn, thử cả new/old signer, hạn retire không? | Runbook, tests, time-boxed records |
| Compromise | Có disable/deny signer, liệt kê affected digests và playbook không? | Incident exercise, audit evidence |
| Runtime | Pod/Deployment chạy digest đã ký và đúng trust policy? | Admission logs, workload inventory |

**Tiêu chí hoàn thành ba lab:** Lab A có verify đúng, verify thất bại với nội dung bị sửa và signer lạ; Lab B phân biệt image digest/subject và chính sách signer, không tự hạ cấp security flags; Lab C viết được danh sách quyền ký/deny cases có owner, bằng chứng và lịch đánh giá.

## 15. Tình huống thảo luận

### Tình huống A — private key được mã hóa nhưng có trong repository

Một nhóm commit `cosign.key` đã được mã hóa với passphrase vào Git vì nghĩ nó không phải secret. Pipeline giữ passphrase trong secret store và tự động sign mọi nhánh. Rủi ro: bản sao private key đã phân tán; một lỗ hổng ở runner hoặc log có thể làm lộ passphrase; quyền ký không phân tách theo nhánh, và có thể ký image chưa được duyệt. Phương án: thu hồi/rotate authority, chuyển sang KMS hoặc keyless, hạn Sign theo release workflow, review/scan history và đánh giá các chữ ký đã tạo.

### Tình huống B — signed image nhưng public key bị đổi

Verifier lấy `cosign.pub` từ repository do nhóm application tự quản, không có review bảo mật riêng. Kẻ tấn công gửi PR thay public key và ký image bằng private key của họ. Nếu PR được merge, image giả có thể PASS. Giải pháp là bảo vệ trust root riêng khỏi pipeline phát hành, yêu cầu review tách biệt và kiểm tra negative signer.

### Tình huống C — keyless được cấp cho job PR

Workflow có permission lấy OIDC token ngay cả khi chạy từ code không đáng tin cậy; job phát hành có thể bị điều khiển ký artifact từ fork. Không nhất thiết phải có private key dài hạn mới bị rủi ro. Khắc phục: hạn identity theo repository/workflow/ref, protected environments/approvals, tách CI cho PR và release, verify exact identity/issuer và rà soát các chữ ký đã được tạo.

### Tình huống D — khóa bị lộ rồi disable trên KMS

Nhóm tin rằng `DisableKey` đã khiến mọi chữ ký cũ vô hiệu. Đây là hiểu nhầm: public key có thể vẫn xác minh chữ ký lịch sử. Bên xác minh phải có chính sách revoke/allow theo cửa sổ thời gian và bằng chứng release; nếu cần, chặn toàn bộ artifact bị ảnh hưởng và rebuild/re-sign, không chỉ dừng ký mới.

### Tình huống E — thêm key mới làm admission chặn mọi Pod

Release bot chuyển sang key V2 trước khi production verifier được cập nhật. Image mới bị từ chối; đội ops tắt policy để unblock. Thay vào đó, rotation phải có trình tự: review V2 → cập nhật trust đúng scope → kiểm thử deny signer lạ → đổi signer → quan sát → retire V1, kèm rollback đã phê duyệt.

## 16. Câu hỏi tự đánh giá và đáp án

**Câu 1.** Vì sao private key không export được khỏi KMS vẫn chưa đủ để bảo đảm image phát hành hợp lệ?

**Câu 2.** Một chữ ký được verify bằng public key X. Có thể coi artifact được production phê duyệt chỉ vì lệnh trả exit 0 không?

**Câu 3.** Khi nào `cosign verify --key` với một khóa do image tự tải xuống là không an toàn?

**Câu 4.** Đối với keyless Sigstore, cần bảo vệ những gì nếu CI không lưu private key dài hạn?

**Câu 5.** Một key bị disable trên KMS có khiến mọi chữ ký trước đó không xác minh được về toán học không?

**Câu 6.** PR từ fork có được phép sử dụng authority ký production chỉ vì build thành công không?

**Câu 7.** Khi image index có AMD64 và ARM64, việc ký leaf AMD64 có tự chứng minh toàn bộ release đã được duyệt không?

**Câu 8.** Tại sao phải tách quyền `Sign` và quyền sửa trust policy?

**Câu 9.** Nếu lệnh verify thất bại do registry không truy xuất được chữ ký, có nên tự cho Pod chạy để bảo đảm availability?

**Câu 10.** Khi đổi khóa bình thường từ V1 sang V2, bước nào phải diễn ra trước để release mới không bị chặn?

### Đáp án gợi ý

1. Vì principal có quyền Sign vẫn có thể ký artifact sai hoặc bị điều khiển ký trước khi qua gate. Phải bảo vệ IAM, workflow và subject policy.
2. **Không.** Cần chứng minh X thuộc trust roots được quản trị, signer có đúng quyền cho repository/environment và image digest đúng bản đã duyệt.
3. Khi public key chưa được xác thực độc lập: attacker có thể thay cả image và khóa công khai để chữ ký của họ luôn verify được.
4. OIDC token, issuer/subject, workflow/branch/environment, trust roots, CA/log proofs và xác thực release gate.
5. **Không.** Disable ngăn ký mới theo quyền nhưng chữ ký đã có vẫn có thể hợp lệ về toán học; chính sách revoke quyết định mức tin cậy.
6. **Không.** PR không tin cậy phải bị tách khỏi authority ký production; build thành công không đồng nghĩa quyền phát hành.
7. **Không.** Phải có chính sách rõ về root index và mọi leaf platform cần chạy, gồm SBOM/attestation phù hợp.
8. Để một tài khoản không thể vừa tự tạo chữ ký vừa tự đưa khóa của mình vào allowlist, vượt qua kiểm soát độc lập.
9. Mặc định phải **fail closed** theo policy bảo mật; phương án availability đặc biệt chỉ được điều phối và phê duyệt theo playbook có bằng chứng và hạn.
10. Review, phân phối và thử nghiệm trust V2 ở verifier trước khi switch signing authority; sau đó retire V1 có kiểm soát.

## 17. Tài liệu tham khảo

- [Sigstore — Cosign key management overview](https://docs.sigstore.dev/cosign/key_management/overview/): khóa KMS, cách dùng `--key`, public key và provider URI.
- [Sigstore — Cosign verify](https://docs.sigstore.dev/cosign/verifying/verify/): verify container, ký bằng khóa hay keyless, signer identity và issuer.
- [Sigstore — Signing containers](https://docs.sigstore.dev/cosign/signing/signing_with_containers/): ký image và lưu signature trên registry.
- [Sigstore — Signing blobs](https://docs.sigstore.dev/cosign/signing/signing_with_blobs/): keyless, bundle và chứng cứ xác minh.
- [Sigstore — Cosign quickstart](https://docs.sigstore.dev/quickstart/quickstart-cosign/): luồng sign/verify, Fulcio, Rekor, OIDC.
- [Sigstore — Hardware tokens](https://docs.sigstore.dev/cosign/key_management/hardware-based-tokens/): khả năng dùng hardware signing token.
- [OCI Image Specification — Image Index](https://github.com/opencontainers/image-spec/blob/main/image-index.md): root index, leaf manifests và platform.
- [SLSA Framework](https://slsa.dev/spec/v1.0/): provenance và yêu cầu về nguồn gốc phần mềm.
- [OpenSSL — pkeyutl](https://docs.openssl.org/3.0/man1/openssl-pkeyutl/): sign/verify bằng Ed25519 và `-rawin`.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/): tham chiếu image theo digest trong workload.

**Điều cần nhớ:** Chữ ký image chỉ đáng tin khi **khóa bí mật không bị lộ, quyền sử dụng khóa đúng phạm vi, danh tính signer được kiểm soát, trust root không bị sửa trái phép và chữ ký ràng buộc với đúng image digest**. Trong container supply chain, hãy coi khóa ký và quyền `Sign` là tài sản production cấp cao: thiết kế least privilege, theo dõi audit, luân chuyển có kế hoạch, diễn tập xử lý compromise và kiểm tra chữ ký theo policy độc lập trước khi workload được chạy.

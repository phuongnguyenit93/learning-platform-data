# Ký image bằng Cosign và liên kết chữ ký với digest

> **Học phần:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Xác thực image  
> **Chủ đề:** Ký image bằng Cosign và liên kết chữ ký với digest
>
> **Bài toán trọng tâm:** Một nhóm build image `registry.example.invalid/team/payments:release`, scanner báo đạt và CI gọi `cosign sign`. Hôm sau, Kubernetes pull một image khác vì tag `release` đã được trỏ sang manifest mới. Người triển khai vẫn thấy repository và tag hợp lệ. Phải ký và xác minh **đối tượng OCI nào**, bằng **định danh bên ký nào**, để chống thay image giữa build–scan–sign–deploy?

## 1. Mục tiêu học tập và giới hạn bài

Ký container image bằng **Cosign** là một cách tạo bằng chứng mật mã gắn với **nội dung có digest xác định** của artifact trong container registry. Kiểm tra đúng chữ ký giúp người nhận xác thực rằng một khóa hoặc danh tính được tin đã ký **đúng image subject** được yêu cầu, từ đó hỗ trợ chính sách phân phối và triển khai workload.

Sau bài học, người học có thể:

1. Phân biệt **image tag**, **OCI image/index manifest digest**, **child manifest digest**, **config digest/image ID**, **layer digest** và file hash.
2. Giải thích vì sao `repo:tag` là tên có thể thay đổi, còn `repo@sha256:<digest>` tham chiếu nội dung manifest bất biến trong repository/context phù hợp.
3. Mô tả cách Cosign ký **OCI subject** bằng private key/KMS hoặc keyless OIDC, và vì sao verification cần cả **digest + signer trust policy**.
4. Dùng `cosign sign --key ... IMAGE@sha256:...` và `cosign verify --key ... IMAGE@sha256:...` đúng phạm vi trong registry **lab được phép ghi**.
5. Hiểu cơ chế **keyless** với OIDC identity, chứng chỉ ngắn hạn từ Fulcio, transparency log Rekor và cách kiểm certificate identity/issuer chặt chẽ.
6. Mô tả nơi Cosign lưu signature artifacts qua **OCI 1.1 referrers** trong các phiên bản/tổ hợp registry hiện hành, đồng thời biết sự khác biệt với legacy digest-derived tags.
7. Phân biệt ký **multi-platform image index** với ký từng runnable child manifest và xác minh tương ứng với policy.
8. Chống **TOCTOU/tag race** bằng việc capture digest ngay sau push, quét/đánh giá đúng digest, ký đúng digest và deploy đúng digest.
9. Kết hợp chữ ký với **SBOM, vulnerability scan, provenance/SLSA attestations, secrets management, registry security và Kubernetes admission policy** mà không đánh đồng các bằng chứng.
10. Thiết kế negative tests cho unsigned images, untrusted keys, wrong OIDC issuer, wrong digest, wrong platform, revoked signer, missing signature và registry artifact copy.
11. Xử lý các sự cố thường gặp: signature không tìm thấy, registry không hỗ trợ, signer bị thay, tag drift, index/child mismatch, thiếu quyền đọc registry hoặc token OIDC hết hạn.
12. Thực hiện 8 bài lab an toàn dựa trên **artifact lab/số liệu giả**, không ghi lên registry ngoài phạm vi được cấp quyền, không tạo/chạy workload production và không tiết lộ private keys.

Bài thuộc module **DEVSECOPS_CONTAINER_SECURITY**, xây dựng bảo mật container từ build đến phân phối và runtime. Chữ ký Cosign là một lớp assurance cho supply chain; muốn bảo vệ ứng dụng thực tế còn phải quét lỗ hổng, tạo SBOM, bảo vệ registry, giới hạn Linux privileges/secrets, triển khai chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố.

**Lưu ý:** Syntax và phương thức lưu chữ ký có thể thay đổi giữa Cosign v2/v3, OCI registries và chính sách nội bộ. Các ví dụ được tham chiếu tới hướng dẫn Sigstore/Cosign cập nhật; khi chạy thật cần ghi `cosign version`, kiểm `--help`, cấu hình trusted roots, issuer và registry capabilities. Các giá trị `<...>` là placeholders, **không phải digest/keys dùng được ngay**.

## 2. Chuỗi cung ứng cần xác minh cái gì?

### 2.1. Mô hình đối thủ

Kẻ tấn công có thể:

- Được quyền cập nhật tag `:prod` nhưng không sở hữu private signing key.
- Chiếm quyền build job hoặc registry token có quyền push.
- Thay image tag sau khi CI đã quét nhưng trước khi production pull.
- Tạo image độc hại rồi tự ký bằng một khóa **không được tin**.
- Đánh cắp signing key và ký artifact bất kỳ.
- Lạm dụng GitHub/GitLab workflow có OIDC credentials để phát hành signature mang **identity ngoài policy**.
- Di chuyển signatures, xóa referrers hoặc làm mirror thiếu metadata.
- Dùng một signature cho top-level index để đánh tráo kỳ vọng rằng mọi child đã được review.
- Push plugin/native binaries ngoài image và lợi dụng việc hệ thống chỉ verify app image.
- Hạ cấp verification policy bằng cấu hình fail-open hoặc bypass admission.

**Cosign có thể giúp phát hiện việc digest bị thay khi chữ ký được xác minh**, nhưng không tự xử lý tất cả các trường hợp trên.

### 2.2. Các loại assurance khác nhau

| Kiểm soát | Khẳng định hợp lý | Không tự bảo đảm |
|---|---|---|
| Digest pinning | Tham chiếu đúng bytes manifest theo digest | Bytes đó được xây dựng an toàn |
| Cosign signature verification | Một trusted key/identity đã ký subject/payload hợp lệ | Source code không có malware hoặc CVE |
| Fulcio certificate + issuer/identity policy | Ephemeral key gắn với OIDC identity được kiểm | Workflow không bị compromise |
| Rekor/log evidence | Sự kiện ký được ghi/bao gồm trong log theo verification model | Mọi sự kiện ký đều thiện chí |
| Signed provenance | Build step/inputs/output được chứng thực bởi issuer | Nội dung attestations tự động trung thực |
| SBOM | Components được inventory theo tool/scope | Không có packaged/static/dynamic code bị bỏ sót |
| Vulnerability scan/VEX | Finding và impact analysis theo nguồn | Tất cả rủi ro đã khắc phục |
| Kubernetes admission | Deployment bị ràng buộc chính sách trước khi nhận | Process không thể bị tấn công sau start |
| Runtime monitoring | Có visibility đối với hành vi đã quan sát | Bao phủ mọi hành vi/không có blind spot |

### 2.3. Câu hỏi khi một verify thành công

Thay vì nói “image an toàn vì đã ký”, hãy hỏi:

1. **Artifact nào?** Digest cụ thể là gì, index hay child?
2. **Ai ký?** Public key nào hoặc certificate identity/issuer nào?
3. **Người ký được phép ký cái gì?** Repository, workflow, environment, branch/tag?
4. **Khi nào?** Có proof/log/timestamp hợp lệ theo verification policy không?
5. **Từ đâu?** Builder provenance và source commit có được xác minh riêng không?
6. **Đã triển khai đúng artifact chưa?** Pod/imageID/runtime refs có khớp policy không?
7. **Có thể bị bypass không?** Các paths qua init container, sidecar, mirror, ephemeral workloads, plugin?
8. **Trust còn hiệu lực không?** Key/issuer/workflow có bị revoke/compromise?

## 3. OCI image gồm những đối tượng có digest khác nhau

### 3.1. Image manifest

Một OCI image manifest chứa references tới **config** và **layers**, kèm media types/annotations tùy định dạng. Digest thường là SHA-256 trên **bytes chính xác của manifest JSON**, không phải hash trực tiếp của tất cả các file theo cách đơn giản.

```text
OCI image manifest (digest M)
    ├── config descriptor (digest C)
    ├── layer 0 descriptor (digest L0)
    ├── layer 1 descriptor (digest L1)
    └── ...
```

Thay config/layer descriptor, media type hoặc bytes manifest có thể khiến M thay. Không cho rằng hash tính trên filesystem sau unpack sẽ bằng manifest digest.

### 3.2. Image index / Docker manifest list

Một image nhiều kiến trúc thường dùng OCI **index** hoặc Docker manifest list:

```mermaid
flowchart TD
    TAG["registry.example.invalid/app:v1\nmutable tag"] --> I["OCI index\nsha256:I"]
    I --> A["linux/amd64 manifest\nsha256:M1"]
    I --> B["linux/arm64 manifest\nsha256:M2"]
    I --> META["Optional attestation descriptors"]
    A --> C1["config sha256:C1"]
    A --> L1["layers"]
    B --> C2["config sha256:C2"]
    B --> L2["layers"]
```

Cùng tag có thể trỏ index I hôm nay và I2 ngày mai. Index I giữ references tới M1/M2; **M1 và M2 thường khác nhau** vì native libraries, base image, CPU architecture hoặc compiled binaries khác.

### 3.3. Bốn digest dễ nhầm

| Tham chiếu | Nói về gì? | Thao tác chính |
|---|---|---|
| `image@sha256:I` | OCI index / manifest list | Ký và verify **index subject** |
| `image@sha256:M1` | Child manifest linux/amd64 | Ký và verify **child subject** |
| `sha256:C1` | Config object; Docker local image ID thường hiển thị giá trị này | Không tự là index/manifest digest |
| `sha256:L1` | Compressed layer blob | Không tự là image manifest digest |

Một `docker image inspect .Id` hoặc một CRI `imageID` **không luôn bằng digest của index**; cần biết công cụ đang hiển thị object nào.

### 3.4. Digest là định danh nội dung, không phải chứng chỉ đạo đức

Digest giúp bảo đảm content addressing/integrity khi bytes thực được lấy và kiểm hash. Nhưng một malicious image cũng có digest hợp lệ. **Digest không chứng minh nguồn gốc**; chữ ký bởi trusted identity cộng policy giúp tạo bảo đảm về *ai đã chấp thuận/ký subject*.

### 3.5. Manifest media-type và bytes vẫn quan trọng

Khi registry mirror hoặc copy tool chuyển OCI manifest sang Docker schema hoặc reserialize JSON, manifest digest có thể thay dù layers tương tự. Bằng chứng ký digest cũ **không tự** áp cho digest mới, cần verify mapping/retag/copy bằng công cụ phù hợp.

## 4. Tag mutable, digest immutable và race giữa các bước

### 4.1. Ví dụ thay tag

```text
10:00 Build v1 -> manifest digest D1
10:03 Scan registry/team/app:release (đang trỏ D1) -> PASS
10:04 Một job khác push D2 rồi cập nhật :release -> D2
10:05 CI gọi cosign sign registry/team/app:release -> ký D2
10:07 Pod pull registry/team/app:release -> nhận D2
```

Scanner đã đánh giá D1 nhưng signature lại được gắn D2. **Cả hai thao tác có thể thành công** và dashboard vẫn nói “scan PASS, signed”, nhưng chúng không xác nhận cùng artifact.

### 4.2. Chuỗi đúng: pin digest

```text
Build + push -> RESOLVE D1 ONCE
    -> SBOM(subject D1)
    -> Vulnerability scan(target D1)
    -> Signature(subject D1, trusted signer)
    -> Provenance(output D1)
    -> Registry promotion/D1 retention
    -> Deploy image@sha256:D1
    -> Verify running artifact + admission policy
```

Nếu có multi-platform, capture index I và **danh sách child M1/M2** tại thời điểm phát hành, kiểm scope từng bước.

### 4.3. “Sign tag” và “verify tag” không tự sai syntax, nhưng sai workflow

Cosign có thể nhận tag và resolve về digest tại thời điểm lệnh chạy. Nguy cơ nằm ở **thời điểm resolution**. Nếu CI quét tag và ký tag ở hai thời điểm khác nhau, không có invariant bắt buộc cùng subject.

Vì vậy thực hành ưu tiên **`IMAGE@sha256:<DIGEST>` cho sign/verify/deploy**; tag chỉ dùng cho discovery hoặc human-readable release label.

### 4.4. Tag đã ký không làm tag bất biến

Ký D1 không khóa ai được move `:prod` sang D2. Phải kết hợp:

- Registry permission tách push/tag/sign/promote.
- Immutable tag policy nếu registry hỗ trợ (chỉ là bổ sung).
- Digest-only deployment/allowlist.
- Continuous observation của deployed digest.
- Admission kiểm đúng signer/subject và registry namespace.
- Artifact retention và rollback theo digest.

## 5. Chữ ký mật mã được ràng buộc với digest thế nào?

### 5.1. Tư duy tối giản

Ký số không “đóng dấu một chuỗi tag”; nó ký payload/statement **bao gồm định danh content digest** theo định dạng Cosign được sử dụng. Khi verify, công cụ:

1. Lấy subject từ reference cần xác minh.
2. Tìm chữ ký/bundle thích hợp trong registry hoặc nguồn được cung cấp.
3. Verify signature với public key/certificate chain và trust roots.
4. Verify **claims/subject digest binding** với manifest được yêu cầu.
5. Với keyless, kiểm certificate identity, OIDC issuer và transparency/inclusion/timestamp theo policy.
6. Chỉ trả pass nếu có chữ ký đáp ứng các điều kiện được yêu cầu.

**Ví dụ quan trọng:** một chữ ký đúng cho D1 **không xác thực D2**. Tương tự, chữ ký bởi public key P-unknown có thể hợp mật mã nhưng bị **policy từ chối** vì key không được phép ký sản phẩm này.

### 5.2. Không giả định mọi Cosign version có cùng payload shape

Trong các định dạng Cosign lịch sử, output có thể chứa claim `critical.image.docker-manifest-digest`; các triển khai mới có thể dùng **Sigstore bundle/in-toto statement** và OCI referrers. **Không hardcode một đường JSON duy nhất** như điều kiện bắt buộc trên mọi Cosign v2/v3.

Điều phải không đổi là **signature subject được liên kết với đúng digest và trusted signer**. Để kiểm chi tiết, dùng verifier/cosign version có hỗ trợ payload và output format thực tế.

### 5.3. Một sơ đồ tính đúng phạm vi

```mermaid
flowchart LR
    I["OCI manifest bytes"] --> HASH["sha256 digest D1"]
    HASH --> PAYLOAD["Signature payload/subject D1"]
    K["Private key hoặc ephemeral OIDC signing key"] --> SIGN["Digital signature"]
    PAYLOAD --> SIGN
    SIGN --> REG["Registry: signature artifact/referrer"]
    PAYLOAD --> REG
    REG --> VERIFY["Cosign verifier"]
    EXPECT["Expected image@sha256:D1"] --> VERIFY
    TRUST["Trusted public key hoặc cert identity + issuer"] --> VERIFY
    VERIFY --> RESULT{"Cryptographic + subject + trust checks"}
    RESULT -->|"Đạt"| ALLOW["Eligible for policy evaluation"]
    RESULT -->|"Không"| DENY["Deny or manual review"]
```

**Eligible for policy evaluation** không đồng nghĩa vulnerability scan, SBOM, business release approval đã đạt.

## 6. Cosign và hệ sinh thái Sigstore

### 6.1. Thành phần chính

- **Cosign:** CLI/library để ký, xác minh container artifacts/blobs/attestations.
- **Fulcio:** Certificate Authority cấp chứng chỉ ký ngắn hạn cho identity đã xác thực qua OIDC trong keyless workflows.
- **Rekor:** Transparency log giúp kiểm chứng sự kiện ký và chứng cứ inclusion/timing theo trust model.
- **OIDC identity provider:** Google/GitHub Actions/GitLab/... cung cấp danh tính xác thực phù hợp signing flow.
- **Sigstore trust roots/TUF:** phân phối/trust các khóa/chứng chỉ nền tảng theo cách tổ chức sử dụng.
- **OCI registry:** lưu image manifests/layers và chữ ký như OCI artifacts/referrers.
- **Policy engine/admission controller:** áp điều kiện **ai được ký gì**, chặn unsigned/untrusted images khi triển khai.

Cosign **không phải registry**, không thay Docker Buildx, Trivy/Grype hay Kubernetes control plane.

### 6.2. Key-based và keyless: cùng mục đích, khác root of trust

| Thuộc tính | Key-based | Keyless |
|---|---|---|
| Private signing key | Team/KMS sở hữu | Ephemeral key trong phiên ký |
| Xác minh signer | Trusted public key/KMS key identity | Fulcio cert subject + OIDC issuer/identity |
| Vòng đời key | Phải bảo vệ, rotate/revoke | OIDC credentials/workflow identities và cert trust |
| Rủi ro chính | Key theft, key leakage, signer overprivilege | OIDC/workflow compromise, quá rộng identity matching |
| Phù hợp | Enterprise PKI/KMS, offline/air-gapped workflows | CI có workload identity, developer interactive ký theo OIDC |
| Bằng chứng thời gian | Tùy cấu hình signatures/log/timestamp | Certificate ngắn hạn và transparency/timestamp evidence theo policy |

Keyless **không nghĩa “không có khóa”**: vẫn dùng ephemeral signing key; khác ở việc không cần quản lý long-lived private key file để xác định identity.

### 6.3. Fulcio và Rekor làm được gì?

Fulcio cấp cert gắn public key ngắn hạn với OIDC identity. Rekor hỗ trợ transparency/inclusion evidence giúp kiểm tra một sự kiện ký có thể được ghi nhận theo protocol. Tuy nhiên:

- Identity được xác thực **không tự chứng minh build đúng**.
- “Có trong Rekor” **không chứng minh image không chứa malware**.
- Bằng chứng timestamp/log phải được verify, không chỉ nhìn một URL log.
- Consumer vẫn phải cấu hình **issuer + identity + product scope** hợp lệ.

### 6.4. Sai lầm về keyless verification

Một số demo dùng `--certificate-identity-regexp=.*` và `--certificate-oidc-issuer-regexp=.*` cho tính tiện lợi. **Không dùng biểu thức chấp nhận mọi identity trong production.** Đó là điều kiện gần như “ai có cert hợp lệ cũng có thể ký”, không xác nhận đúng team/release workflow.

## 7. Chọn đơn vị ký: image index hay từng child manifest?

### 7.1. Ký một index digest

Nếu bạn ký `repo@sha256:I`, chữ ký chứng minh trusted signer đã ký **index I**, mà index đó trỏ các child manifests M1/M2. Điều này có ích khi chính sách chấp thuận **toàn release multi-platform**.

Nhưng một policy chỉ verify child M1 **không tự** tìm được signature trên I nếu không có cơ chế resolve child→index và kiểm cả cấu trúc index một cách đáng tin. Ngược lại, ký M1 riêng không chứng minh M2 được phê duyệt.

### 7.2. Ký đệ quy khi policy yêu cầu

Các phiên bản Cosign có `--recursive` cho multi-architecture image:

```bash
# Chỉ chạy trên image multi-platform ở registry LAB được cấp quyền.
cosign sign --key cosign.key --recursive \
  registry.example.invalid/lab/multi@sha256:<INDEX_DIGEST>
```

Lệnh này, theo hướng dẫn Cosign, có thể ký index và các referenced discrete images. **Không cho rằng mọi descriptor `unknown/unknown` là runtime child**; xem đúng media type và options, kiểm thực tế artifacts được ký bằng `cosign tree`/per-child verification.

### 7.3. Bảng quyết định

| Nhu cầu triển khai | Ký gì? | Verify gì? |
|---|---|---|
| Approve cả release index | Index I | Signature index I + policy |
| Allow admission theo child image | Children M1/M2 theo từng nền tảng | Signature đúng child đang chạy |
| Both release approval và child enforcement | I và M1/M2 (hoặc proof chain được policy hỗ trợ) | Đúng index, đúng child và links |
| Chỉ build linux/amd64 | Manifest M1 | M1, không giả có ARM64 approval |
| SBOM/CVE cho multi-arch | Mỗi runnable child + index mapping | SBOM/scan đúng subject rồi mới ký |
| Non-runtime attestations trong index | Attestation descriptors riêng | Verify theo attestation subject/trust |

### 7.4. Cẩn trọng “một tag, hai manifests”

Cùng `:v1` có thể được build lại và đổi index I→I2. Dù M1 và M2 được ký, **không giả định I2 đã được chấp thuận**; index contents hoặc platform mapping có thể thay. Tái kiểm release subject.

## 8. Quy trình end-to-end: build, push, lấy digest, ký và xác minh

### 8.1. Phân quyền các bước

Một chuỗi phát hành được phép:

1. **Build** image từ source commit/lockfile đã review.
2. **Push** lên registry lab hoặc release repo cho phép CI ghi.
3. **Capture digest** ngay sau push; hiểu index/child semantics.
4. **Scan + SBOM** đúng artifact digest, không re-resolve mutable tag ở mỗi bước.
5. **Approve** theo policy gồm CVE, VEX, provenance và tests.
6. **Sign** chính digest được duyệt bằng trusted identity/key.
7. **Verify** bằng public key hoặc certificate identity/issuer, kiểm subject digest.
8. **Promote** immutable reference sang môi trường tiếp theo; không làm mất referrer/signature.
9. **Deploy** theo digest và kiểm admission/pod runtime.
10. **Monitor** tag drift, new CVEs, signature revocation/trust changes và runtime component drift.

### 8.2. Lệnh xác định digest trước khi ký

Trên môi trường lab có Docker Buildx và quyền **đọc** registry:

```bash
# Tag này chỉ để tìm artifact; không dùng làm subject ký cuối cùng.
docker buildx imagetools inspect \
  registry.example.invalid/lab/payments:release-candidate
```

Đọc:

```text
Name: registry.example.invalid/lab/payments:release-candidate
MediaType: application/vnd.oci.image.index.v1+json
Digest: sha256:<ACTUAL_INDEX_DIGEST>
Manifests:
  Name: ...@sha256:<ACTUAL_AMD64_DIGEST>
  Platform: linux/amd64
  Name: ...@sha256:<ACTUAL_ARM64_DIGEST>
  Platform: linux/arm64
```

Đây là **output minh họa**, không phải kết quả của một lần chạy thực. Nếu registry trả manifest đơn thay vì index, đối tượng ký là digest của **manifest đơn** đó.

### 8.3. Không chạy `docker pull` chỉ để lấy tag cho signing nếu không cần

Cosign có thể làm việc trực tiếp với OCI registry. Với workflow remote, sử dụng registry digest resolution qua Buildx, Crane, registry API hoặc output của build-push step. Không cần khởi chạy container chưa tin cậy để ký nó.

### 8.4. Sơ đồ kiểm TOCTOU

```mermaid
sequenceDiagram
    participant CI as Trusted CI
    participant REG as Container registry
    participant SEC as SBOM/Scanner
    participant SIGN as Cosign signer
    participant DEP as Deployer
    CI->>REG: Push image release
    REG-->>CI: Immutable digest D1
    CI->>SEC: Evaluate image@D1
    SEC-->>CI: Report subject D1
    CI->>SIGN: Sign image@D1
    SIGN->>REG: Store signature for D1
    CI->>SIGN: Verify image@D1 with trust policy
    SIGN-->>CI: Valid signature/subject D1
    CI->>DEP: Deploy image@D1
    DEP->>DEP: Admission verifies actual image subject
```

Nếu bước scanner trả report cho D2, pipeline phải **fail** chứ không copy status `PASS` của D2 sang D1.

## 9. Ký image bằng cặp khóa bất đối xứng

### 9.1. Cách hoạt động

**Private key** ký payload; **public key** verify. Người có public key **không thể** dùng nó để tạo chữ ký. Khi dùng key-based signing, người tiêu thụ phải có **kênh tin cậy phân phối public key** hoặc key identity. Public key bị attacker thay bằng khóa của họ sẽ phá trust model dù verify trả “valid” với khóa mới.

### 9.2. Tạo cặp khóa trong lab

**Chỉ trên máy lab của người học**, trong thư mục riêng đã cấp phép, không chạy trên workspace sản xuất:

```bash
# Tạo cosign.key (PRIVATE) và cosign.pub (PUBLIC).
cosign generate-key-pair
```

Cosign yêu cầu/cho phép đặt passphrase cho private key theo phiên bản. Không dùng passphrase rỗng cho production. Kết quả là file **cosign.key** và **cosign.pub** trong thư mục hiện tại.

Đảm bảo:

- Không commit `cosign.key` vào Git.
- Không đưa `cosign.key` vào container image layer, build context hoặc registry.
- Không in private key vào logs, ticket, chat, artifact download.
- Hạn chế ACL/permissions và quản lý backup/rotation.
- Đối với CI production ưu tiên KMS/HSM/workload identity.
- Nếu key lab tạo ra không cần nữa, loại bỏ theo quy trình lưu trữ an toàn.

### 9.3. Ký đúng digest trên registry lab

```bash
# Thay bằng repository/digest thật của image do bạn sở hữu.
cosign sign --key cosign.key \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>
```

Lệnh **ghi signature artifact vào registry**, yêu cầu quyền push/sign phù hợp và môi trường sẵn có image subject. Không chạy với `example.invalid`/placeholder; **không ký lên production repository chỉ để học**.

### 9.4. Xác minh với public key đã được tin cậy

```bash
cosign verify --key cosign.pub \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>
```

Khi thành công, nó chứng minh có ít nhất một chữ ký phù hợp với input và policy verify đang dùng. **Không chứng minh mọi chữ ký trong registry đều hợp lệ**, không chứng minh đúng source commit trừ khi provenance được kiểm riêng.

### 9.5. Một digest khác phải thất bại nếu không có signature hợp lệ

```text
Image D1: signed with trusted key K.
Image D2: distinct digest; no trusted signature.

verify(D1, K-public): PASS
verify(D2, K-public): FAIL
```

Nếu D2 có chữ ký độc lập hợp lệ từ key K, verify D2 cũng có thể PASS; đó là **chữ ký khác cho content khác**, không phải chữ ký D1 tự dùng được cho D2.

### 9.6. Cần public key pinning, không phải “bất kỳ file .pub nào”

Một attacker có thể tự tạo `malicious.key/pub`, ký D2 rồi gửi bạn file `malicious.pub`. Cryptographic verification thành công với public key attacker; **authorization policy** phải xác minh public key đó thuộc allowlist trusted signing authorities.

## 10. Ký image bằng keyless OIDC

### 10.1. Flow keyless

1. Cosign lấy/được cấp OIDC token trong môi trường hợp lệ.
2. Sigstore Fulcio xác minh identity và cấp certificate ngắn hạn gắn ephemeral public key.
3. Cosign tạo digital signature cho digest subject.
4. Signer/upload flow lưu signature/certificate/log evidence/bundle theo Cosign version.
5. Consumer verify Fulcio trust chain, **chính xác certificate identity và OIDC issuer**, signature/subject digest và transparency/timestamp evidence theo policy.

```mermaid
flowchart TD
    WF["CI workflow / developer identity"] --> OIDC["OIDC provider"]
    OIDC --> FULCIO["Fulcio short-lived cert"]
    WF --> COSIGN["Cosign ephemeral signing key"]
    FULCIO --> COSIGN
    COSIGN --> SIGN["Signature bound to image digest D1"]
    SIGN --> REKOR["Rekor transparency evidence"]
    SIGN --> REG["OCI registry signature/referrer"]
    REKOR --> VER["Verifier"]
    REG --> VER
    TRUST["Trusted Fulcio root + exact identity/issuer"] --> VER
    SUB["Expected image@sha256:D1"] --> VER
```

### 10.2. Lệnh ký keyless

Trong môi trường được cấp phép (interactive OIDC hoặc CI có workload identity hợp lệ):

```bash
cosign sign \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>
```

Không có `--key` nghĩa Cosign thử keyless/identity flow theo version và môi trường. Lệnh có thể yêu cầu browser login, OIDC token hoặc cấu hình Sigstore services; **không giả định** môi trường air-gapped sẽ tự ký keyless thành công.

### 10.3. Lệnh verify bắt buộc kiểm identity và issuer

```bash
cosign verify \
  --certificate-identity="https://github.com/acme/release-repo/.github/workflows/publish.yml@refs/heads/main" \
  --certificate-oidc-issuer="https://token.actions.githubusercontent.com" \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>
```

Identity là **ví dụ về GitHub Actions identity**, không phải domain hoặc workflow thật được ủy quyền. Trong production:

- Thay bằng subject được xác nhận từ certificate của release job đã tin.
- Kiểm đúng issuer OIDC; identity chỉ trùng tên chưa đủ.
- Kiểm branch/workflow/ref/environment trust theo chính sách CI thực.
- Không ghép wildcard `.*` bao trùm bất kỳ user/repository.
- Đảm bảo authorization chỉ cho các jobs/releases cụ thể ký repo đã chọn.

### 10.4. Chữ ký keyless không phải “ẩn danh”

Ngược lại, identity của signer là phần cốt lõi của trust model. Fulcio certificate gắn identity với ephemeral key. Consumer phải hỏi: **“Ai có quyền thực thi workflow/identity này và publish artifact này?”**

Một attacker compromise CI workflow được tin vẫn có thể tạo chữ ký có cryptographic validity. Do đó cần bảo vệ branches/environments, workflow permissions, dependencies/actions và release approvals.

### 10.5. OIDC token không phải private key nên vẫn rất nhạy cảm

OIDC bearer token có thể được dùng để yêu cầu ký trong thời gian hợp lệ; không in token ra logs. Quyền `id-token: write` trong GitHub Actions nên chỉ cấp signing job cần thiết, không cho untrusted PR steps hoặc các jobs tùy ý.

## 11. Khóa được quản lý bởi KMS/HSM và quản trị vòng đời

### 11.1. Vì sao KMS?

Trong production, có thể dùng managed KMS hoặc HSM để private key không xuất thành file dễ sao chép. Cosign hỗ trợ provider-specific key URIs, ví dụ:

```bash
# Minh họa cú pháp; cần key URI và IAM đã cấp quyền thật.
cosign sign \
  --key "gcpkms://projects/<PROJECT>/locations/global/keyRings/<RING>/cryptoKeys/<KEY>/versions/<KEY_VERSION>" \
  registry.example.invalid/team/payments@sha256:<ACTUAL_DIGEST>
```

Các provider URIs (`awskms://`, `azurekms://`, `gcpkms://`, `hashivault://`,...) có quy tắc khác nhau theo phiên bản Cosign và hệ thống KMS. Không copy ví dụ provider này sang provider khác.

### 11.2. Tách quyền IAM

| Vai trò | Quyền nên có | Không nên có |
|---|---|---|
| Build job | Push artifact vào staging repo; lấy digest | Tự thay production policy |
| Signer job | KMS sign action cho key/repository được ủy quyền | Export private key, admin KMS |
| Verifier/admission | Read public key/trusted root; read registry | KMS sign/push image |
| Registry promoter | Promote/copy artifact có trace | Bỏ kiểm attestation/signature |
| Security admin | Cấu hình trust roots/policy có review | Tự chấp thuận mọi bản không audit |

### 11.3. Public key retrieval không phải lúc nào cũng đủ

Có thể verify với public key đã xuất qua một trust channel hoặc với URI KMS khi verifier có quyền tương ứng. Khi xuất public key từ KMS, phải bảo vệ **tính xác thực của file public key**, không chỉ phân phối nó ở đâu cũng được.

### 11.4. Rotate/revoke và key compromise

Khi key ký bị lộ:

1. Tạm ngừng sử dụng key và signing workflows liên quan.
2. Revoke/disable key trong KMS/trust policy khi khả thi.
3. Xác định chữ ký/images đã ký trong khoảng bị compromise.
4. Không mặc định “signature valid == trusted” sau khi compromise.
5. Tạo key/identity mới, re-attest/re-approve artifacts theo chính sách.
6. Cập nhật verifier/admission trust roots/allowlists và event monitoring.
7. Giữ audit history; không xóa bằng chứng để che sự cố.

**Một signature đã ký bằng compromised key có thể vẫn hợp cryptographic**, vì vậy chính sách revoke/allowlist và thời điểm là quan trọng.

## 12. Lưu chữ ký trong OCI registry

### 12.1. OCI 1.1 referrers và lịch sử

Hướng dẫn Sigstore hiện hành mô tả Cosign signatures như OCI 1.1 **referrer artifacts** liên kết subject digest. Một số deployment/Cosign versions cũ dùng **digest-derived tags** như `sha256-<DIGEST>.sig` hoặc `.cosign`; công cụ và registry có thể có compatibility/fallback behavior khác nhau.

**Đừng hardcode** rằng mọi registry đều có một tag `sha256-D.cosign` hoặc mọi version dùng OCI referrers. Khi kiểm tra thật:

- `cosign version` và `cosign sign --help`.
- Registry OCI artifact/referrers support.
- Signature storage location (same repository hay `COSIGN_REPOSITORY` được cấu hình).
- Sign/verify output và `cosign tree`.
- Authentication/authorization cho referrers.

### 12.2. Xem signature artifacts bằng Cosign

```bash
# Chỉ đọc registry lab có chữ ký.
cosign tree \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>
```

Output phụ thuộc registry/cosign version. `cosign tree` hữu ích để thấy signatures/attestations liên kết, nhưng **không phải phép verification mật mã**: muốn quyết định trust phải chạy `cosign verify` và policy checks.

### 12.3. Signature nằm “cùng registry” không có nghĩa an toàn

Registry có thể cho phép nhiều người upload signatures. Một attacker có thể gắn chữ ký bằng khóa của chính mình. Cần verify **trusted key/identity**, không chỉ existence.

Ngoài ra, registry có thể có TTL/GC policies khiến signature artifacts bị xóa/thiếu sau một lần copy. Cần định nghĩa retention và copy strategy cho subject **cùng linked signatures/attestations**.

### 12.4. Registry compatibility

Một số registry thiếu/referrers behavior không đồng nhất; các lỗi thường xuất hiện:

- HTTP 404/405/415 hoặc manifests/media types không được hỗ trợ.
- Cross-repository permission denied.
- Artifact uploaded nhưng verify không tìm thấy.
- Mirror chỉ copy image manifests/layers, bỏ referrers.
- Registry retention xoá orphaned signatures.
- Legacy Cosign v2 và Cosign v3 tìm khác vị trí.
- Network proxy hoặc custom CA cản TLS.

Không khắc phục vội bằng `--allow-insecure-registry`/HTTP trên production. Phải kiểm trust của registry, phiên bản, credentials và OCI referrers compatibility.

### 12.5. Signature storage và source registry policy

Mặc định Cosign có thể lưu signature ở cùng repo với image. Với `COSIGN_REPOSITORY`, signature storage có thể được chuyển sang repository khác tùy cấu hình; điều này ảnh hưởng quyền, discovery và deletion.

Cần document **subject repo → signature repo mapping**; verifier phải truy cập đúng location, và release gates phải không bị lạm dụng cross-tenant signatures.

## 13. Xác minh không chỉ là “có một signature”

### 13.1. Bốn điều kiện cần

Một production verifier nên xác minh:

1. **Đúng bytes:** digest được yêu cầu khớp subject đã ký.
2. **Đúng signer:** public key hoặc OIDC certificate identity+issuer được tin.
3. **Đúng authority:** signer được ủy quyền cho repository/product/release branch này.
4. **Đúng trạng thái tin cậy:** key/issuer không revoked, evidence không stale theo policy.

Các điều kiện bổ sung có thể gồm provenance, SBOM/scan, release approval, minimal SLSA level, current CVE/VEX và workload configuration.

### 13.2. Signature presence vs verified signature

```text
Registry shows:
  image D1
  attached signature S1, issuer unknown
  attached signature S2, approved CI workflow

Policy:
  accept trusted CI issuer with exact workflow identity

Outcome:
  S1 cryptographically valid but not authorized
  S2 valid and authorized
  Image D1 may pass signature gate
```

Không yêu cầu mọi signatures đều trusted nếu policy định nghĩa **ít nhất một chữ ký được ủy quyền** là đủ; nếu policy cần quorum/multiple signers, phải kiểm **đúng số danh tính riêng** và scope. Tài liệu Cosign thông thường verify pass khi có **ít nhất một chữ ký** khớp điều kiện, không phải mặc định quorum.

### 13.3. Đừng tắt subject claim checks

Một số versions hỗ trợ options như `--check-claims=false` cho trường hợp legacy/custom payload. **Không dùng cách bỏ claim verification để làm signature mismatch trở thành PASS** trong pipeline production. Subject digest binding là mục tiêu cốt lõi của bài này.

### 13.4. Cẩn trọng với `--insecure-ignore-tlog` hoặc skip-signature semantics

Các flags bỏ qua transparency log hoặc signature verification (nếu tool/phiên bản có) chỉ phù hợp use case đặc biệt được thiết kế kỹ, ví dụ offline enterprise trust với cơ chế chứng minh tương đương. Không copy các flags này từ blog vào release gate để né lỗi Rekor. Khi verify fail, phân loại nguyên nhân và sửa trust/config hơn là nới policy ngầm.

## 14. Giới hạn của signature: “ký rồi” không đồng nghĩa build đáng tin

### 14.1. Hai image đều được ký nhưng khác mức tin cậy

Giả sử:

- D1 được build bởi official protected release workflow từ reviewed commit C1.
- D2 được build từ compromised CI action nhưng job vẫn có OIDC identity release signer.
- Cả D1/D2 được keyless signed thành công.

Signature verification có thể PASS với cả hai nếu signer identity được tin. Chỉ **signed build provenance, isolation, pinned dependencies và workflow hardening** mới bổ sung khả năng xác minh D2 thật sự từ source/inputs được chấp thuận.

### 14.2. Build provenance và attestation

**Attestation** là một phát biểu có cấu trúc về artifact, được ký để bên nhận có thể verify issuer và statement subject. Ví dụ in-toto/SLSA provenance có thể ghi source repository, commit, builder, build type và input/output digests.

Cosign có lệnh `cosign attest` và `cosign verify-attestation`. Một attestation hợp lệ vẫn cần:

- Subject digest đúng.
- Predicate type/schema được policy chấp thuận.
- Attestor identity được ủy quyền.
- Nội dung assertions phù hợp trusted build platform.
- Scan/SBOM/provenance trong cùng release chain.
- Timestamps và policy freshness.

### 14.3. Signature, SBOM, VEX là các bằng chứng độc lập

Một SBOM có thể sai hoặc thiếu components; một VEX có thể khẳng định `not_affected` sai do reachability assumptions. Ký các tài liệu đó chỉ tạo **integrity/issuer evidence**, không tự nâng chất lượng nội dung.

Không để CI coi một signed SBOM rỗng là chứng minh image không có dependencies hoặc một signed VEX `not_affected` là ticket remediation đã hoàn tất.

### 14.4. Xếp lớp bảo vệ

```mermaid
flowchart TD
    CODE["Reviewed source + dependency locks"] --> CI["Isolated trusted build"]
    CI --> D["OCI digest D"]
    D --> SIG["Cosign signed digest"]
    D --> SB["SBOM + vulnerability scan"]
    CI --> PROV["Signed provenance attestation"]
    SB --> VEX["CVE/VEX triage"]
    SIG --> GATE["Release trust policy"]
    PROV --> GATE
    VEX --> GATE
    GATE --> DEP["Digest-pinned Kubernetes deploy"]
    DEP --> OBS["Runtime drift + incident monitoring"]
```

## 15. Ký blob khác ký image registry

### 15.1. Hai loại subject

| Lệnh | Subject | Nguồn chữ ký |
|---|---|---|
| `cosign sign` | Image/OCI artifact digest trong registry | Registry referrer/signature artifact hoặc bundle theo flow |
| `cosign verify` | Image/OCI artifact reference | Registry/bundle và trust policy |
| `cosign sign-blob` | Bytes của một file blob | Signature/bundle file output |
| `cosign verify-blob` | Blob bytes + signature/bundle | Local/remote bundle + key/identity |

Không dùng `cosign sign-blob Dockerfile` để kết luận **final OCI image** đã ký. Ngược lại, signature của image không tự ký source tarball, binary plugin ngoài image hoặc SBOM file độc lập.

### 15.2. Keyless blob bundle

Sigstore docs minh họa `cosign sign-blob --bundle ...` và `cosign verify-blob --bundle ...`, với certificate identity+issuer. Trong Cosign v3, bundle formats trở nên phổ biến; ghi phiên bản công cụ và metadata của **blob** riêng.

### 15.3. Plugin runtime tải ngoài image

Nếu Pod tải plugin `/plugins/foo.so` sau khi đã pull image D1, chữ ký D1 **không bao phủ bytes tương lai**. Cần kiểm exact plugin digest/signature ở plugin registry/loader, và liên kết deployment/runtime inventory với image D1.

## 16. Registry, network và thông tin đăng nhập khi verify

### 16.1. Những quyền cần dùng

- Sign: cần đọc image subject và ghi signature artifact vào nơi lưu được cấu hình.
- Verify: cần đọc subject và signature/referrers (trừ offline bundle flow phù hợp).
- Build/push: cần quyền write artifact, không mặc nhiên được signer KMS.
- Kubernetes admission: cần đọc registry metadata, trust roots/policies và đôi khi external verification service.

Nên dùng **least-privilege tokens** ngắn hạn, registry scoped robot accounts, không nhét Docker registry password vào shell history hoặc logs.

### 16.2. TLS và CA nội bộ

Registry private dùng custom CA phải được cấu hình trusted CA đúng đường dẫn/system trust. Một lỗi x509 unknown authority không nên giải quyết bằng tắt TLS verify cho production. Kiểm:

1. CA chain/certificate SAN/hostname.
2. DNS, proxy, registry ingress và thời gian hệ thống.
3. Cosign registry options và OS trust store.
4. Exact registry hostname trong image reference.
5. Auth scopes cho blobs/manifests/referrers.

### 16.3. Authentication có thể bị nhầm với integrity

Lệnh `docker login` thành công chỉ chứng minh tài khoản có quyền với registry; không xác minh image signer. Registry TLS bảo vệ transport và server identity, nhưng không chứng minh image do trusted release workflow xây dựng.

### 16.4. Không đưa secrets vào annotations

Cosign signatures có thể lưu metadata/annotations. Đừng gắn API tokens, private source links, personal information hoặc secrets vào annotations: chúng có thể xuất hiện trong registry, transparency evidence và consumer logs. Metadata như release ID/commit thường nên nằm trong signed provenance hoặc non-sensitive annotations có validation.

## 17. CI/CD: ràng buộc mọi bằng chứng vào cùng digest

### 17.1. Một pipeline mẫu

Giả sử release `payments 1.4.0`, từ commit C. CI phải duy trì invariant:

```text
source C
  → build job J
    → OCI index digest I
      → child manifests M1 (amd64), M2 (arm64)
        → SBOM(M1), SBOM(M2)
        → scan(M1), scan(M2)
      → trusted sign(I[, M1, M2])
      → signed provenance(subject I + output details)
      → release approval(I)
      → deploy(I)
```

**Không có bước nào được tự lấy lại `:latest` để thay I.** Nếu một bước cần tag cho UI, nó vẫn phải kiểm digest được resolve khớp I.

### 17.2. Pseudocode fail-closed

```text
release_index = push_image_and_get_digest()
assert release_index is an OCI index or expected single manifest

children = resolve_runnable_children(release_index)
assert children match expected_platform_matrix

for each child in children:
    sbom = generate_sbom(child.digest)
    scan = vulnerability_scan(child.digest)
    assert sbom.subject_digest == child.digest
    assert scan.target_digest == child.digest
    assert scan_meets_policy(scan)

assert build_provenance.output_subject == release_index.digest
assert build_provenance.builder_is_trusted
assert human_release_approval_subject == release_index.digest

sign_with_trusted_identity(release_index.digest)
if policy requires per_child_signatures:
    sign_each_child(children)

assert verify_signature(
  subject=release_index.digest,
  trusted_signer=release_signer_policy
)

promote_by_digest(release_index.digest)
deploy_by_digest(release_index.digest)
record_actual_runtime_digests()
```

Đây là **pseudocode**, không phải chương trình có API thật. Quan trọng nhất là phép so sánh **equality của exact digests** giữa các báo cáo; không “join by tag” rồi nghĩ các bước đã cùng chủ thể.

### 17.3. Cấu trúc release record

```yaml
release_record:
  service: payments
  source_commit: "<COMMIT_SHA>"
  build_job: "<CI_JOB_ID>"
  image_repository: "registry.example.invalid/team/payments"
  image_index_digest: "sha256:<INDEX_DIGEST>"
  children:
    linux/amd64: "sha256:<AMD64_MANIFEST_DIGEST>"
    linux/arm64: "sha256:<ARM64_MANIFEST_DIGEST>"
  sbom_subjects:
    - "sha256:<AMD64_MANIFEST_DIGEST>"
    - "sha256:<ARM64_MANIFEST_DIGEST>"
  scanner_report_subjects:
    - "sha256:<AMD64_MANIFEST_DIGEST>"
    - "sha256:<ARM64_MANIFEST_DIGEST>"
  signature:
    signer_identity: "<APPROVED_SIGNER_IDENTITY>"
    issuer: "<EXPECTED_OIDC_ISSUER>"
    verified_index_subject: "sha256:<INDEX_DIGEST>"
  deployment:
    image_reference: "registry.example.invalid/team/payments@sha256:<INDEX_DIGEST>"
  exceptions: []
```

Đây là **schema nội bộ minh họa**, không phải field set bắt buộc của OCI/Sigstore. Không ghi raw credentials hoặc OIDC token.

### 17.4. Khi build output là single platform

Không tạo index M1/M2 giả. Một standalone OCI manifest digest M có thể là subject đủ. Cần phân biệt artifact type do registry trả về qua `docker buildx imagetools inspect`.

## 18. Keyless trong CI: danh tính workflow là ranh giới tin cậy

### 18.1. Ví dụ GitHub Actions ở mức kiến trúc

Một release job được bảo vệ có thể cần các quyền:

```yaml
# PSEUDO WORKFLOW — không deploy nguyên văn.
name: signed-release
on:
  push:
    tags:
      - "v*"
permissions:
  contents: read
  id-token: write
  packages: write

jobs:
  release:
    # Environment release phải được bảo vệ bằng approvers/policy.
    runs-on: ubuntu-latest
    steps:
      - name: Build and push approved artifact
        run: |
          # Production: dùng pinned build tooling/actions và registry tokens scope thấp.
          # Lấy IMAGE_DIGEST từ output của build/push, không từ mutable tag.
          echo "pseudocode: push image and capture digest"

      - name: Sign exact digest
        run: |
          cosign sign "$IMAGE_DIGEST"

      - name: Verify exact digest and signer
        run: |
          cosign verify \
            --certificate-identity="$APPROVED_WORKFLOW_IDENTITY" \
            --certificate-oidc-issuer="$APPROVED_OIDC_ISSUER" \
            "$IMAGE_DIGEST"
```

Mẫu là **khung kiến trúc**, cố ý không có build/push steps thực hoặc secret wiring và chưa phải GitHub Action hợp lệ sẵn dùng. Người triển khai phải tự cung cấp job outputs/permissions/signer trust/release approval. Biến `$IMAGE_DIGEST` phải chứa **full repo@sha256:...** chứ không phải tag.

### 18.2. Bảo vệ issuer/identity

Trust policy nên ràng buộc:

- GitHub organization/repository được phép.
- Workflow file path và protected branch/tag/ref.
- Environment/release approval requirements.
- OIDC issuer chính xác.
- Job/workflow identity không xuất phát từ untrusted fork PR.
- Branch protection và quyền sửa workflow.
- Allowed image repository namespace tương ứng.
- Hệ thống trust Fulcio/Rekor/trusted roots.

Nếu trust policy chấp nhận mọi identity do GitHub phát hành, một repository không liên quan cũng có thể ký image riêng và làm verifier “xanh” nếu không có kiểm subject/repository scope.

### 18.3. Không đưa ID token ra stderr/logs

OIDC tokens mang quyền ngắn hạn; CI không nên echo token hay gửi cho arbitrary third-party steps. Dùng ambient identity integration của Cosign khi được hỗ trợ, và giảm permissions ở các jobs không ký.

### 18.4. Chặn build từ pull request không tin cậy ký production

Một policy phổ biến:

```text
pull_request from forks:
  build/test only
  no production registry write
  no signing identity for production

protected release tag:
  reviewed build
  image push and digest capture
  vulnerability/provenance gates
  keyless signing by protected workflow
  verify exact expected CI identity
  promote/deploy by digest
```

Nếu repo/workflow token bị lộ hoặc branch protection bypass, chữ ký vẫn có thể mang identity “đúng”, do đó quy trình incident/monitoring signer activities quan trọng.

## 19. Kubernetes admission: tự động kiểm chữ ký trước khi tạo workload

### 19.1. Tại sao CI verify chưa đủ?

CI có thể ký D1, nhưng một operator/deployment controller sau đó deploy D2 chưa được chấp thuận. Kubernetes không mặc định verify Cosign signatures cho mọi image. Cần **admission policy** hoặc runtime verification control được thiết kế rõ.

Một policy engine có thể là Sigstore Policy Controller, Kyverno, Ratify/Gatekeeper hoặc sản phẩm tương đương, phụ thuộc môi trường và version. **Không có một manifest CRD chung** áp dụng cho tất cả công cụ.

### 19.2. Policy logic minh họa

```text
on Pod create/update:
    for each image in:
        initContainers
        containers
        ephemeralContainers (where applicable)

        resolve image reference to immutable digest
        verify signature for the exact relevant subject
        require signer identity/issuer or approved public key
        enforce permitted repository/namespace
        verify image provenance and release policy if configured
        deny if missing, untrusted, wrong digest or policy error

    separately validate:
        privileged/capabilities/seccomp/non-root
        secrets/ServiceAccount exposure
        imagePullSecrets and allowed registries
        workload egress and runtime plugin restrictions
```

Những bước này cần triển khai/kiểm thử theo engine thực, không coi là code admission webhook chạy được.

### 19.3. Không bỏ quên init container và sidecar

Một Pod có app image D1 đã ký nhưng init container tải code từ unsigned image D2 vẫn có thể trở thành đường tấn công. Phải kiểm **tất cả image references phù hợp**, kể cả injected sidecars; đồng thời có policy cho plugin/volume code ngoài image.

### 19.4. Fail-open hay fail-closed?

| Điều kiện | Gợi ý production security gate |
|---|---|
| Chữ ký thiếu | DENY hoặc policy exception được quản lý |
| Untrusted signer | DENY |
| Digest mismatch | DENY |
| Registry temporary outage | Fail-closed theo risk policy hoặc controlled emergency workflow |
| Trusted root unavailable | Không bỏ verify mặc định |
| Image đã approve nhưng tag move | Dùng approved digest, không tag |
| Developer namespace lab | Có thể dùng policy thử nghiệm riêng, không ghi đè prod |
| Break-glass deployment | Có approval, TTL, audit, explicit compensating controls |

Một exemption không kiểm soát có thể biến “production signed-only” thành khẩu hiệu chứ không có enforcement thực.

### 19.5. Admission chỉ kiểm lúc admission, runtime có thể thay đổi

Ngay cả khi Pod được admission vì D1 signed, một volume mount/sidecar/plugin có thể thay runtime code. Cần runtime monitoring, mutable tag drift checks, privileged access controls và re-evaluation của deployments khi chính sách hoặc trust roots đổi.

### 19.6. Pod YAML chỉ để review

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-demo
  namespace: lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: payments-demo
  template:
    metadata:
      labels:
        app: payments-demo
    spec:
      containers:
        - name: app
          image: registry.example.invalid/lab/payments@sha256:<VERIFIED_INDEX_DIGEST>
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
            readOnlyRootFilesystem: true
            seccompProfile:
              type: RuntimeDefault
```

Đây là **minh họa**, thiếu resource limits/probes/UID configuration/ServiceAccount và network policy phù hợp ứng dụng; không deploy nguyên văn. Digest placeholder phải được thay bằng digest đã verify, và admission controller mới là nơi **enforce signer trust**, không phải chỉ YAML có digest.

## 20. Ký và xác minh multi-architecture đúng phạm vi

### 20.1. Một index chứa nhiều child manifests

```text
release index I
  linux/amd64 -> manifest A -> layers/code/build flags A
  linux/arm64 -> manifest B -> layers/code/build flags B
```

Ký I bảo đảm **index I** được chấp thuận. Nếu node runtime thực chạy child A/B, policy phải hiểu **mối liên hệ I→A/B**, không so một cách mù rằng imageID trên node phải bằng I.

### 20.2. Đối với kiểm tra chữ ký của từng child

```bash
# Đối tượng A và B chỉ là placeholder digest đã đọc từ index.
cosign verify --key cosign.pub \
  registry.example.invalid/lab/multi@sha256:<AMD64_CHILD_DIGEST>

cosign verify --key cosign.pub \
  registry.example.invalid/lab/multi@sha256:<ARM64_CHILD_DIGEST>
```

Nếu chỉ index đã ký và chưa ký children, các lệnh verify child có thể báo không có signature. **Đó không chứng minh index signature sai**; nó cho thấy policy verify child cần được align với signing strategy.

### 20.3. Khi dùng `--recursive`

```bash
cosign sign --key cosign.key --recursive \
  registry.example.invalid/lab/multi@sha256:<INDEX_DIGEST>
```

Đọc kết quả `cosign tree` và verify index + từng child cần thiết. Không giả định lệnh đã ký mọi descriptor trong index theo cùng logic admission hoặc đã scan mọi platform. **Signing ≠ scanning.**

### 20.4. Multi-arch gate phải đối chiếu SBOM/CVE riêng

Một binary ARM64 có native dependency bị lỗ hổng nhưng AMD64 đã vá. Ký index I mà scanner mới chạy AMD64 là thiếu kiểm soát. Policy cần:

- Target platform list từ release spec.
- Actual child digest map.
- Vulnerability/SBOM evidence cho từng runnable child.
- Test native/ABI quan trọng theo platform.
- Trusted signing approval sau khi tất cả children đạt.

### 20.5. Index metadata/attestation descriptors

Buildx có thể chèn metadata hoặc attestation descriptors với platform như `unknown/unknown`. Chúng không nhất thiết là runnable images. Dùng media types/annotations để phân biệt, và kiểm attestation subjects riêng, tránh giả rằng mọi descriptor là CPU platform phải khởi chạy.

## 21. Tương tác với mirrors, replication và promotion

### 21.1. Artifact copy không có nghĩa signature copy

```text
Source registry:
  image I
  signature SI attached to I
  provenance PI

Mirror registry:
  image I copied
  SI not copied due to tool/registry settings
  PI missing

Result:
  image digest may match
  signature discovery fails in mirror
```

Một số registry/tool phiên bản mới hỗ trợ copy referrers, nhưng không nên giả định mọi copy/mirror đều preserve đầy đủ signatures và attestations.

### 21.2. Ba câu hỏi sau khi copy

1. **Digest ở đích còn đúng không?** Media-type normalization/rewrites có thể đổi manifest bytes.
2. **Chữ ký có được copy và liên kết đúng subject không?** Kiểm `cosign tree`/referrers.
3. **Verifier ở đích có trust đúng key/identity và registry location không?** Không nhầm thiếu discovery với signature bị phá.

### 21.3. Nếu digest đổi sau chuyển đổi manifest

Một signature cho I không thể tự verify subject I2 nếu mirror reserialized manifest. Cần quyết định:

- Tránh chuyển đổi bằng content-preserving copy khi khả thi.
- Nếu transformation bắt buộc, coi I2 là artifact mới, kiểm provenance/transformation record.
- Re-scan/re-approve/re-sign I2 bởi trusted publisher theo policy.
- Giữ traceability từ I→I2.

### 21.4. Promotion bằng digest và signed approval

Thay vì pull/tag/push thủ công làm thay artifact không kiểm soát, một release service có thể copy digest-pinned OCI artifacts và signatures. Ghi job ID, source/destination refs, exact digests, trust checks và thời gian.

### 21.5. Garbage collection và retention

Một registry có thể garbage-collect signature artifacts nếu nó coi chúng là unreferenced hoặc có retention policy khác image blobs. Cần đo chứng cứ thực và retention để rollback/incident; không coi một lần verify PASS hôm trước là guarantee signature còn tồn tại hôm nay.

## 22. Những lỗi Cosign thường gặp và cách chẩn đoán

### 22.1. Nhóm lỗi

| Triệu chứng | Nguyên nhân khả dĩ | Cách xử lý an toàn |
|---|---|---|
| `no signatures found` | Chưa ký subject, wrong digest, mirror thiếu referrers, phiên bản tool không tương thích | Kiểm digest/source repo, `cosign tree`, registry capabilities |
| `signature verification failed` | Sai public key, ký bằng key khác, payload mismatch | Verify trusted key fingerprint/signer, không đổi key tùy tiện |
| `certificate identity mismatch` | Workflow/ref/email khác expected | Kiểm actual signer identity; không dùng regex `.*` để bypass |
| `issuer mismatch` | OIDC provider khác, trust root sai | Đối chiếu approved issuer, cert chain |
| `unauthorized`/`denied` | Token thiếu permission read/write repo/referrer | Dùng scoped credentials đúng repo; không cấp admin bừa |
| `404/405/415` với referrers | Registry không hỗ trợ media type/API hoặc proxy chặn | Kiểm registry version, OCI 1.1 support, compatibility mode |
| `x509 unknown authority` | Private CA/cert chain không được tin | Cài CA đúng; không disable TLS verify ở prod |
| Tlog/timestamp verification failure | Cosign/bundle version, Rekor outage, trust root/clock | Update compatible tool, kiểm proof/trust; không bỏ checks mặc định |
| Signature có nhưng Pod bị chặn | Admission policy yêu cầu signer/subject/attestation khác | Xem explicit deny reason, inspect policy |
| Sign success nhưng verify fail sau mirror | Signature bị bỏ/subject digest đổi | Kiểm referrers/copy behavior, digest transform |
| M1 verify PASS, M2 fail | Chỉ ký M1 hoặc policy khác | Kiểm index/child signing strategy |
| Image pulled nhưng digest khác dự kiến | Tag drift, platform resolution hoặc mirror | Inspect exact manifest/index/child & runtime imageID |

### 22.2. Quy trình gỡ lỗi không làm yếu chính sách

```text
1. Record cosign version and registry host/repo
2. Record exact repo@sha256:D subject
3. Inspect image index/manifest type and child digests
4. Locate signature artifacts (cosign tree/referrers)
5. Confirm verifier expected public key OR exact certificate identity+issuer
6. Validate registry auth/TLS and trust roots
7. Check signature/payload subject binding
8. Check transparency/timestamp evidence as policy requires
9. Re-run verification on same D (not a tag alias)
10. Only then investigate CI/admission policy differences
```

Không bao giờ sửa “cho xanh” bằng cách lấy bất kỳ key trong registry làm trusted key, tắt claim checking hoặc chấp nhận identity bất kỳ.

### 22.3. Hạn chế của output CLI khi tự động hóa

Cosign output JSON/text thay theo version. Không tự grep chuỗi “Verified” rồi cho release PASS. Dùng **process exit status**, verified structured result/subject và policy engine thích hợp, kiểm có ít nhất một signer authorized theo quy tắc.

### 22.4. Không nhầm timeout với unsigned

Registry/CA/Rekor outage có thể khiến verify không hoàn tất. Đây là **verification unavailable**, không phải chứng minh artifact unsigned; policy fail-closed thì vẫn block, nhưng alert phân loại khác “untrusted signature”.

## 23. Chính sách tin cậy theo tổ chức

### 23.1. Một signer có thể được phép theo ngữ cảnh

Ví dụ:

| Artifact/repository | Trusted signer | Điều kiện |
|---|---|---|
| `team/api:dev` | Dev CI identity | Chỉ môi trường development |
| `team/api:production` | Protected release workflow identity | Chỉ approved tag/ref và release record |
| `thirdparty/base` | Vendor public key/identity | Vendor advisory/source trust, có review |
| `team/security-agent` | Security platform KMS key | Signer restricted namespace |
| `team/experimental` | Lab test key | Không được whitelist ở production |

“Trusted” cần thuộc **namespace/product/release environment**. Không cấp một public key test quyền phê duyệt tất cả images.

### 23.2. Một chính sách tối thiểu

```yaml
# Policy nội bộ minh họa, KHÔNG phải CRD valid.
subject:
  registry: registry.example.invalid
  repository_prefix: team/payments
  digest_required: true
signatures:
  min_authorized_signers: 1
  keyless:
    oidc_issuer: "https://token.actions.githubusercontent.com"
    identities:
      - "https://github.com/acme/release-repo/.github/workflows/publish.yml@refs/heads/main"
  local_dev_public_keys: []
provenance:
  builder_must_be_approved: true
  subject_digest_must_match: true
vulnerability_policy:
  sbom_for_each_runtime_platform: true
runtime:
  reject_unapproved_init_or_sidecar_images: true
failure_mode: deny
```

Không triển khai YAML này bằng `kubectl apply`: đó là schema logic nội bộ. Dịch sang Policy Controller/Kyverno/Ratify/Gatekeeper theo version và constraints của từng engine.

### 23.3. Định nghĩa “một signer” cẩn thận

Một image có thể có nhiều signatures từ **cùng một key**; policy quorum yêu cầu hai team/security identities riêng không thể đếm hai signatures như hai independent approvals. Tương tự, một identity bị xâm nhập có thể ký nhiều lần.

### 23.4. Trust root pinning và cập nhật

Khi Sigstore trusted roots/key material đổi hoặc KMS rotate, verifier cần cập nhật có kiểm soát. Nếu thay trust root mà không audit, bạn có thể vô tình chấp nhận signer ngoài policy hoặc từ chối mọi release. Có canary verification, staged rollout và rollback plan.

## 24. Quan sát và đo lường kiểm soát chữ ký

### 24.1. Số liệu hữu ích

- % image digests trong registry production có authorized signature.
- % deployments được pin digest (không chỉ tag).
- % Pod containers/init/sidecars được kiểm signature.
- Số failed verifications theo loại: missing, untrusted, digest mismatch, registry outage.
- Số multi-platform releases có đủ SBOM/scan/sig cho children.
- Median/max thời gian từ push tới signed release, khi có SLA.
- Số revoked keys/workflow identities còn trong allowlist.
- Số mirror/promotions làm mất referrers/attestations.
- Số exceptions/break-glass và ngày hết hạn.
- Thời gian response khi phát hiện tag/digest drift hoặc signing key incident.

### 24.2. Không dùng số chữ ký làm KPI duy nhất

Một image được ký 20 lần bởi cùng compromised key không an toàn hơn một image được ký đúng bằng authorized identity trong pipeline được bảo vệ. Metrics phải đo **authorization, subject mapping, coverage và enforcement**, không chỉ counts.

### 24.3. Telemetry giúp phát hiện bypass

Nếu workload chạy digest D không thuộc allowed release record, đó là signal quan trọng dù `cosign verify` cho một digest khác từng PASS. Giám sát cả admission decisions, resolved image IDs, registry writes/tag movements, OIDC signing events và unexpected runtime downloads.

## 25. Khi signer hoặc registry bị compromise: ứng phó sự cố

### 25.1. Kịch bản

Một attacker lấy được quyền `packages: write` của một CI job và push image D2 vào tag `release`. D2 có thể không có signature hợp lệ; hoặc attacker compromise release OIDC workflow và ký được D2 bằng trusted identity.

Cách phản ứng **khác nhau**:

- Nếu D2 chưa được trusted signer ký, admission signature gate sẽ chặn nếu enforce đúng.
- Nếu D2 đã được ký bằng một **identity có vẻ hợp lệ nhưng job bị chiếm**, signature pass **không chứng minh provenance đáng tin**. Cần revoke issuer/workflow permissions, audit build inputs và triage D2.

### 25.2. Runbook

```mermaid
flowchart TD
    ALERT["Unexpected digest D2 / suspicious signing event"] --> FREEZE["Freeze promotion and protected tags"]
    FREEZE --> EVID["Preserve registry logs, images, signatures, CI OIDC events"]
    EVID --> WHO{"Trusted signer/key compromised?"}
    WHO -->|"Có"| REVOKE["Disable key/workflow; update verifier trust policy"]
    WHO -->|"Chưa rõ"| REVIEW["Review signatures, source/build provenance and approvals"]
    REVOKE --> SCOPE["Identify all images signed under compromised authority"]
    REVIEW --> SCOPE
    SCOPE --> CONTAIN["Block suspicious digests, isolate affected workloads"]
    CONTAIN --> REBUILD["Rebuild from trusted inputs, re-scan, re-sign"]
    REBUILD --> DEPLOY["Deploy approved digest with admission checks"]
    DEPLOY --> MON["Monitor, notify consumers, retain audit evidence"]
```

### 25.3. Bằng chứng cần giữ

- OCI index/child manifest digests, registry repo/tag history.
- Signature artifacts/digests và Cosign version.
- Signing key ID hoặc keyless certificate identity/issuer.
- Fulcio/Rekor/timestamp evidence nếu có.
- CI job/workflow ID, run URL, source commit và build inputs.
- SBOM, scan, provenance và approval records.
- Registry access tokens **metadata/actors**, không copy raw token.
- Pod UID/namespace/node, running imageID, deployment specs.
- Runtime telemetry: plugins, egress, secrets access, suspicious processes.
- Timeline UTC của tag movements, image pulls và signer activity.

### 25.4. Chặn digest bất hợp lệ, không chỉ xóa tag

Xóa `:release` khỏi D2 không chứng minh D2 không còn chạy. Pod có thể đã pull D2 hoặc giữ cache; cần kiểm actual running workloads và policy. Cân nhắc revoke access, deny subject digest, rollout D1 trusted, rotate exposed credentials nếu IR xác nhận compromise.

### 25.5. Trust revocation không sửa các workload đã chạy

Admission deny chỉ ảnh hưởng requests mới/update tùy engine. Pod hiện chạy D2 có thể vẫn sống, và chữ ký trusted trước đó có thể vẫn được log. Cần lifecycle/runtime enforcement phù hợp, không chỉ cập nhật verifier trust roots rồi coi sự cố đã kết thúc.

## 26. Phối hợp với chính sách container runtime và registry

### 26.1. Chữ ký là một lớp trong defense-in-depth

| Giai đoạn | Kiểm soát liên quan |
|---|---|
| Source | Protected branches, code review, dependency lockfiles |
| Build | Trusted isolated builders, minimal toolchain, SLSA provenance |
| Image | Multi-stage Dockerfile, non-root runtime, no secrets in layers |
| Scan | SBOM/CVE/license triage, image digest correlation |
| Sign | Cosign trusted key/keyless, exact digest binding |
| Registry | RBAC, immutable tags/retention, signed artifact discovery |
| Deploy | Digest pinning, admission signature verification, Pod Security |
| Runtime | Seccomp, capabilities, LSMs, read-only rootfs, egress policies |
| Incident | Detect tag drift, compromised signing identity, revoke/rollback |

### 26.2. Chữ ký không hạn chế đặc quyền Linux

Một image đã ký có thể chạy `privileged: true`, mount Docker socket hoặc dùng `CAP_SYS_ADMIN`. Điều đó có thể khiến khai thác hậu quả nghiêm trọng. Cần Pod Security Standards, SecurityContext và admission policies độc lập với chữ ký.

### 26.3. Chữ ký không bảo vệ secrets tự động

Private key/registry token/OIDC token có thể bị lộ qua logs, environment variables hoặc image layers. Dùng KMS/secret manager và least privilege. Một image signed mà chứa credential thật **vẫn là incident**.

### 26.4. Signed-only không loại bỏ CVE triage

Một attacker có thể khai thác vulnerability trong signed base image. Cần quét, theo dõi advisory mới, đánh giá VEX có evidence và rebuild/patch theo digest mới.

## 27. Bài thực hành 1 — Nhận diện digest cần ký

### 27.1. Mục tiêu và điều kiện

Học viên phân biệt `tag`, index digest, child manifest digest, config digest và layer digest. Chỉ cần **quyền đọc registry lab**, không pull hoặc chạy image không rõ nguồn. Khi không có registry, dùng output giả do giảng viên cung cấp.

### 27.2. Quan sát một index

```bash
docker buildx version

# Thay bằng image lab thật có quyền đọc.
docker buildx imagetools inspect \
  registry.example.invalid/lab/payments:demo
```

Output mô phỏng:

```text
Name: registry.example.invalid/lab/payments:demo
MediaType: application/vnd.oci.image.index.v1+json
Digest: sha256:<INDEX_HASH>
Manifests:
  linux/amd64 -> sha256:<AMD64_HASH>
  linux/arm64 -> sha256:<ARM64_HASH>
```

Placeholder không phải SHA-256 thực; khi làm thật dùng **64 ký tự hex chính xác** sau `sha256:`.

### 27.3. Nhiệm vụ

1. Ghi registry hostname và repository path.
2. Ghi tag discovery `:demo`, nêu vì sao tag có thể bị thay.
3. Ghi top-level index digest I và manifest media type.
4. Ghi child manifests M1/M2 và architectures.
5. Chọn subject cho một policy “approve toàn release” và lý do.
6. Chọn subject cho policy “approve chỉ ARM64 child” và lý do.
7. Giải thích tại sao `docker image inspect .Id` không được tự coi là OCI index digest.
8. Nếu `imagetools inspect` trả single manifest, xác định không có children.

### 27.4. Đầu ra

```text
Repository:
Discovery tag:
Top-level OCI object type:
Top-level digest:
Children:
  amd64:
  arm64:
Intended signing policy:
Exact signing subject(s):
Risk if tag moves:
```

**Tiêu chí đạt:** phân biệt index, manifest, config và layer digests trước khi dùng Cosign.

## 28. Bài thực hành 2 — Ký/verify bằng key pair trên registry lab

### 28.1. Điều kiện bắt buộc

Chỉ chạy khi có **registry thử nghiệm được phép ghi**, image test đã push hợp lệ và thư mục lab riêng. Không sinh khóa trong project production, không đẩy signatures vào registry công ty không được cấp quyền và không chạy sample commands trên máy production.

### 28.2. Kiểm phiên bản và chuẩn bị khóa

```bash
cosign version
cosign sign --help
cosign verify --help

# Chỉ trong directory lab có quyền ghi và ACL phù hợp.
cosign generate-key-pair
```

Lệnh cuối tạo `cosign.key` (private) và `cosign.pub` (public). Dùng passphrase thích hợp; không commit private key, không đưa vào container build context hoặc CI logs.

### 28.3. Ký digest và xác minh

```bash
# SIGN: ghi vào registry lab có quyền ghi.
cosign sign --key cosign.key \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>

# VERIFY: đọc và kiểm signature với khóa đã biết.
cosign verify --key cosign.pub \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>
```

Ghi Cosign version, actual repo@digest, signer public key identity đã được phê duyệt và exit status. Không copy private key hoặc passphrase vào report.

### 28.4. Negative tests

| Test | Expected | Vì sao |
|---|---|---|
| D1 đúng digest, đúng public key K | PASS | Signature gắn D1 |
| D1, public key K2 không liên quan | FAIL | Untrusted signer |
| D2 khác digest và chưa ký bằng K | FAIL | D1 signature không áp D2 |
| U chưa ký | FAIL | Missing signature |
| Tag di chuyển D1→D2, verify D1@digest | Vẫn verify D1 | Chống tag race |
| D1 có signature khác từ key không trusted | Không coi signature đó làm authorized | Registry presence không đủ |

Nếu D2 cũng được K ký riêng, verify D2 có thể PASS, **không phải do D1 signature được tái sử dụng**.

### 28.5. Kết quả mong đợi

Một bảng có `test input / actual exit status / trusted signer / subject digest / pass-fail rationale`. Nếu registry trả `denied` hoặc referrer unsupported, ghi **NOT_RUN/ENVIRONMENT_BLOCKED** và chẩn đoán, không bỏ TLS/claim checks để lấy PASS.

**Tiêu chí đạt:** chứng minh phải kiểm cả **digest chính xác lẫn trusted public key**.

## 29. Bài thực hành 3 — Keyless OIDC và certificate identity

### 29.1. Điều kiện

Registry lab được phép ghi, Cosign/Sigstore services khả dụng và identity OIDC của chính người học hoặc protected CI job. Không in OIDC bearer token; không sign từ untrusted fork PR.

### 29.2. Ký keyless

```bash
# Có tác dụng ghi registry lab, cần OIDC authentication hợp lệ.
cosign sign \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>
```

Cosign có thể mở interactive login hoặc dùng ambient CI identity. Ghi actual certificate identity/issuer từ kết quả được phép kiểm; không đoán identity từ tên repository.

### 29.3. Verify chặt chẽ

```bash
cosign verify \
  --certificate-identity="<EXACT_APPROVED_CERT_SUBJECT>" \
  --certificate-oidc-issuer="<EXACT_APPROVED_OIDC_ISSUER>" \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>
```

Ví dụ identity dành cho GitHub Actions protected workflow:

```text
Identity:
https://github.com/acme/release-repo/.github/workflows/publish.yml@refs/heads/main

OIDC issuer:
https://token.actions.githubusercontent.com
```

Đây chỉ là **identity minh họa**. Identity thực phụ thuộc certificate/workflow/OIDC flow; xác minh theo Sigstore docs và policy tổ chức.

### 29.4. Negative tests

1. Correct signer/issuer/digest → PASS khi đủ trust evidence.
2. Đổi `--certificate-identity` thành workflow khác → FAIL.
3. Đổi OIDC issuer từ GitHub sang Google → FAIL.
4. Verify một digest D2 chưa được authorized signer ký → FAIL.
5. Dùng regex `.*` cho cả identity và issuer → **POLICY FAIL** (dù CLI có thể tìm signature hợp lệ).
6. OIDC token bị lộ/CI workflow bị chiếm → mở incident review, không coi chữ ký đủ phê duyệt.

### 29.5. Phần giải thích phải có

Trả lời: “Keyless có phải không dùng private key?” → **Không**: ký vẫn dùng ephemeral key, chỉ không phải quản lý long-lived private key của đội. Chứng chỉ Fulcio và identity/issuer policy ràng buộc ephemeral key với danh tính được xác thực.

**Tiêu chí đạt:** không chỉ có cryptographic pass mà còn có exact **issuer/identity authorization**.

## 30. Bài thực hành 4 — OCI referrers và trường hợp mirror bỏ chữ ký

### 30.1. Bối cảnh

Registry lab có image D1 đã được ký bằng key K hoặc keyless identity; người học chỉ cần quyền **đọc** để quan sát.

### 30.2. Quan sát và verify

```bash
cosign tree \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>

cosign verify --key cosign.pub \
  registry.example.invalid/lab/payments@sha256:<ACTUAL_DIGEST>
```

`cosign tree` cho biết artifacts liên kết theo công cụ/registry, **không thay verify**. Nếu signature dùng keyless, thay `--key` bằng exact `--certificate-identity` và `--certificate-oidc-issuer`.

### 30.3. Mirror scenario

```text
Source registry:
  image D1
  signed referrer S1
  SBOM/provenance attestation A1

Destination mirror:
  image D1 copied
  S1 missing
  A1 missing
```

D1 có thể được mirror đúng bytes, nhưng verify ở destination không tìm được S1. Cần kiểm tool copy referrers/attestations, registry support và signature repository mapping.

### 30.4. Ma trận chẩn đoán

| Hiện tượng | Kết luận |
|---|---|
| Image tồn tại nhưng `cosign tree` không thấy signature | Chưa đủ evidence rằng signed release được copy |
| Signature tồn tại từ key lạ | Không tự trusted |
| Signature có nhưng payload subject D2 khác image D1 | Digest mismatch, DENY |
| Registry trả 404/405 với referrers | Có thể do version/compatibility |
| Cert issuer không khớp approved | DENY |
| Image D1 copied nhưng manifest reserialized thành D2 | Coi D2 là artifact khác |
| Mirror giữ D1/S1 và verifier match trusted K | Có thể PASS signature gate |

### 30.5. Câu hỏi

Có nên gắn lại chữ ký D1 lên D2 bằng cách copy bytes chữ ký không? **Không**: signature subject mismatch. Nếu transformation thay digest, phải **re-approve/re-sign đúng D2** theo release policy.

**Tiêu chí đạt:** hiểu chữ ký là **artifact có vòng đời riêng**, cần preserve khi replication; discovery không phải cryptographic verification.

## 31. Bài thực hành 5 — Multi-platform index và child signatures

### 31.1. Tình huống

Một image `registry.example.invalid/lab/multi` có:

```text
Index digest: I
  linux/amd64 -> child M1
  linux/arm64 -> child M2

Policy:
  - ký index I
  - ký từng runnable child M1/M2
  - có SBOM/scan đúng M1 và M2
```

Một release signer chỉ chạy `cosign sign IMAGE@I` và báo “đã ký đủ hai kiến trúc”.

### 31.2. Phân tích

- Ký I tạo signature cho **index subject** I.
- Nếu policy yêu cầu signatures cho M1/M2, không thể tự suy đã có từ chữ ký I.
- Cosign hỗ trợ `--recursive` để ký multi-arch index và referenced discrete images trong các versions thích hợp.
- Dù ký recursive, kiểm SBOM/scan từng child **vẫn là bước riêng**.

### 31.3. Lệnh minh họa trong registry lab có quyền ghi

```bash
cosign sign --key cosign.key --recursive \
  registry.example.invalid/lab/multi@sha256:<ACTUAL_INDEX_DIGEST>
```

Kiểm lại bằng các lệnh **đọc**:

```bash
cosign tree \
  registry.example.invalid/lab/multi@sha256:<ACTUAL_INDEX_DIGEST>

cosign verify --key cosign.pub \
  registry.example.invalid/lab/multi@sha256:<ACTUAL_INDEX_DIGEST>

cosign verify --key cosign.pub \
  registry.example.invalid/lab/multi@sha256:<ACTUAL_AMD64_DIGEST>

cosign verify --key cosign.pub \
  registry.example.invalid/lab/multi@sha256:<ACTUAL_ARM64_DIGEST>
```

Không dùng placeholders làm lệnh chạy thật. Kiểm version Cosign và kết quả per-child/OCI referrer thực tế.

### 31.4. Bảng cần hoàn thành

| Subject | Signed đúng trusted key? | SBOM đúng digest? | Scanner đúng digest? | Gate |
|---|---|---|---|---|
| Index I | Xác minh | Index/children mapping | Xác định policy | PASS/HOLD |
| M1 amd64 | Xác minh | M1 | M1 | PASS/HOLD |
| M2 arm64 | Xác minh | M2 | M2 | PASS/HOLD |
| Attestation descriptor không runnable | Kiểm riêng | Không giả là child CPU | Không chạy như image | N/A |

### 31.5. Negative tests

- M1 PASS, M2 thiếu trusted signature → **BLOCK** nếu per-child required.
- I có trusted signature nhưng M2 có unpatched native library → **vulnerability gate vẫn FAIL**.
- Sign M1 và M2 nhưng index I mới chưa approved → **index approval chưa có**.
- Metadata descriptor `unknown/unknown` không phải runtime child → không coi là “kiến trúc thứ ba”.

**Tiêu chí đạt:** giải thích được index signing, child signing và security assessment theo platform có cùng liên hệ nhưng không thay nhau.

## 32. Bài thực hành 6 — Tag race và invariant xuyên pipeline

### 32.1. Bài toán tabletop

```text
10:00 Build đẩy :candidate → D1
10:03 Scanner scan :candidate → target D1, báo PASS
10:04 Pipeline khác đổi :candidate → D2
10:05 Signer ký :candidate → subject D2
10:06 Deployer pull :candidate → chạy D2
```

### 32.2. Người học trả lời

1. Scanner thực đã đánh giá gì? **D1**.
2. Cosign ký gì tại 10:05? **D2** nếu tag resolve D2 lúc ký.
3. Signature D2 có thể valid không? **Có**.
4. Release đã bảo đảm scan D2 chưa? **Chưa**.
5. Chỉ thêm `cosign verify :candidate` ở 10:07 có vá được gap không? **Không**, có thể verify D2 nhưng scan D1.
6. Phải thay đổi thứ tự và tham chiếu nào? **Capture D1 sau push; mọi bước dùng full repo@sha256:D1, kiểm equality**.

### 32.3. Pseudocode invariant

```text
assert sbom.subject == release.digest
assert vulnerability_scan.target == release.digest
assert signature.subject == release.digest
assert provenance.output_digest == release.digest
assert release_approval.subject == release.digest
assert deployment.resolved_reference == release.digest

for platform in allowed_platforms:
    child = release.index.child_for(platform)
    assert sbom[platform].subject == child.digest
    assert scan[platform].target == child.digest
```

Pseudocode để review policy, không phải chương trình production.

### 32.4. Bộ negative tests

| Case | Kỳ vọng |
|---|---|
| Scan D1, sign D2 | FAIL |
| Scan D1, sign D1, deploy D2 | FAIL |
| Sign D1, deploy `:candidate` mutable | FAIL theo digest-pin policy |
| Sign I, scan M1, claim M2 covered | FAIL |
| Trusted signature D1 nhưng approval ghi D2 | FAIL |
| Signature của tag cũ D0 tồn tại; current tag trỏ D1 | Không áp chữ ký D0 |
| Image mirror reserialized từ D1→D2 | Re-review/re-sign nếu required |
| Registry auth success, signature missing | FAIL, auth không thay signature |

### 32.5. Kết quả nộp

Một timeline có các digests, một release record được sửa theo invariant và một giải thích về cách admission controller từ chối digest không được approve.

**Tiêu chí đạt:** không dùng mutable tag làm correlation key giữa build, scan, sign và deploy.

## 33. Bài thực hành 7 — Xây policy kiểm chữ ký trước Kubernetes admission

### 33.1. Đề bài

Namespace `payments-prod` chỉ được deploy images từ `registry.example.invalid/team/payments` và các sidecar repos approved, signed bởi protected CI keyless identity hoặc KMS key. Mọi image phải pin digest, có provenance trusted và được đối chiếu release record.

### 33.2. Policy pseudocode

```text
for every image in:
    pod.spec.containers
    pod.spec.initContainers
    pod.spec.ephemeralContainers (if admitted/used):

    assert image is from approved registry/repo
    assert image reference is digest-pinned

    subject = resolve_expected_OCI_subject(image)
    signatures = discover(subject)

    assert exists approved_signature:
        verify_cryptographic_signature(approved_signature, subject)
        AND verify_signer_identity_or_approved_public_key()
        AND verify_oidc_issuer_and_workflow_scope_if_keyless()
        AND signer_not_revoked()
        AND allowed_product_repository()

    assert trusted_provenance_subject == subject
    assert release_record_subject == subject
    assert sbom_and_vulnerability_gates_met(subject)

assert pod_security_policy_is_satisfied(pod)
return ALLOW
```

Lược đồ **không phải manifest Kubernetes Policy Controller/Kyverno hợp lệ**; chuyển thành CRD/policy đúng version trước khi dùng. Cần xử lý index→child mapping theo admission engine thực tế.

### 33.3. Kiểm thử các trường hợp bị chặn

| Tình huống | Expected |
|---|---|
| D1 signed bởi protected release workflow, đúng repo | ALLOW nếu gates khác đạt |
| D2 unsigned | DENY |
| D2 signed bởi public key lab không thuộc trust store | DENY |
| Keyless signature từ workflow repo khác | DENY |
| Identity trùng nhưng issuer khác | DENY |
| Signature D1 nhưng request D2 | DENY |
| Mutable `:latest` không pin digest | DENY |
| App signed, init container unsigned | DENY |
| Sidecar injected từ registry ngoài allowlist | DENY |
| Registry verify timeout/TLS error | DENY theo fail-closed policy |
| Signed image nhưng Pod `privileged: true` | DENY theo Pod Security |
| Image signed nhưng thiếu required provenance | DENY |
| Break-glass với approval/expiry/audit | Chỉ ALLOW trong exceptional path được định nghĩa |

### 33.4. Bằng chứng thực tế cần có

- Admission logs ghi **subject digest và signer identity** mà không để lộ OIDC tokens.
- Deny reason đủ rõ để troubleshooting nhưng không tiết lộ private keys.
- Audit of policy exceptions và service accounts.
- Negative test cho tag-only refs và trust mismatch.
- Runtime observation để phát hiện Pod được tạo trước khi policy bật hoặc code tải qua volume.

### 33.5. Câu hỏi phản biện

“Chỉ cần gọi `cosign verify` rồi trả ALLOW khi exit code 0?” **Chưa đủ**. Một verifier có thể thấy chữ ký cryptographically valid của một key được cung cấp nhưng policy không kiểm signer có quyền phát hành cho repository, hoặc bỏ qua provenance/vulnerability gates/Pod privileges.

**Tiêu chí đạt:** có policy theo **trusted signer + exact digest + repository + release evidence**, kiểm mọi image và fail-closed khi điều kiện mandatory không đạt.

## 34. Bài thực hành 8 — Ứng phó khi CI signer bị compromise

### 34.1. Tình huống giả định

```text
09:00 D1 built, scanned, approved và signed bởi workflow W.
09:10 Kubernetes production deploy D1 bằng digest.
10:00 Attacker chiếm quyền chỉnh protected workflow W.
10:10 Workflow W ký image độc hại D2 bằng OIDC identity có vẻ hợp lệ.
10:20 Tag :prod bị chuyển D1→D2.
10:25 Namespace lab/policy yếu pull D2 theo tag.
10:30 Security nhận thấy thời điểm ký bất thường.
```

Đây là tabletop, **không có tấn công thực hoặc lệnh khai thác**.

### 34.2. Câu hỏi điều tra

1. Signature D2 có thể verify thành công với W identity không? **Có**, dù build bị compromise.
2. D1 pinned Pods có tự chạy D2 vì tag movement không? **Không**, khi đã resolve/dùng đúng D1 reference.
3. Có đủ để chỉ xoá tag `:prod` không? **Không**, Pod có thể đã pull/chạy D2.
4. Cần revoke gì? **Signer workflow permission/trust, keys/tokens liên quan và digests được chấp nhận** theo IR scope.
5. Có thể rollback bằng tag không? **Không nên**; dùng known-good digest D1 sau verify.
6. Có nên tiếp tục trusted W signer nếu W đã compromise? **Không**, phải khôi phục workflow/trust trước khi phê duyệt release.
7. Có cần SBOM/CVE/provenance để điều tra D2 không? **Có**, signing identity một mình không chứng minh origin.
8. Chữ ký của D2 có được xóa để che dấu không? **Không**, giữ evidence theo chain of custody.

### 34.3. Runbook

```mermaid
flowchart TD
    ALERT["Unusual signer event + digest D2"] --> STOP["Freeze promotion and disable compromised workflow"]
    STOP --> PRESERVE["Preserve registry, signatures, CI OIDC and Rekor evidence"]
    PRESERVE --> SCOPE["Enumerate suspect image digests, Pods, node pools"]
    SCOPE --> CONTAIN["Block D2 + contain exposed workloads"]
    CONTAIN --> TRUST["Update signer trust/revoke permissions"]
    TRUST --> RESTORE["Rebuild trusted image D3 or rollback verified D1"]
    RESTORE --> VERIFY["Verify scan/SBOM, provenance, signature, digest"]
    VERIFY --> DEPLOY["Deploy pinned digest and observe actual runtime"]
    DEPLOY --> LESSON["Audit, notify consumers, fix root causes"]
```

### 34.4. Bằng chứng cần giữ

- Exact top-level/child digests của D1/D2, manifests, layers, timestamps.
- Signature artifacts, key IDs, certificates, issuers và log inclusion evidence.
- CI workflow source history, runner logs, build materials, approvals.
- Registry access actors, tag movements, immutable artifact references.
- Pods đang chạy, namespaces, nodes và resolved image IDs.
- Suspicious workloads/egress/plugins và account/secret exposure.
- New trusted release digest, patch/test evidence và notifications.
- Revocation/key rotation decisions, rollback timeline và root-cause report.

Không chép raw registry passwords/OIDC tokens hoặc private keys vào incident ticket.

### 34.5. Báo cáo nộp

```text
Incident timeline (UTC):
Signed subjects and registry locations:
Expected signer(s):
Suspected compromised identity:
Known-good digest:
Untrusted digest(s):
Actual affected workloads:
Evidence references:
Containment and IAM revocation:
Signature/provenance checks for rollback:
Remediation actions and owner:
Remaining risks and follow-up date:
```

**Tiêu chí đạt:** không đánh đồng “được trusted workflow ký” với “artifact được xây dựng từ nguồn đáng tin”; có quy trình revoke, bảo toàn evidence và rollback **bằng digest**.

## 35. Checklist kỹ thuật trước khi phát hành image đã ký

### 35.1. Chuẩn bị artifact và digest

- [ ] Repository/registry hostname nằm trong allowlist.
- [ ] Image đã được build từ source commit được phê duyệt.
- [ ] Builder CI identity, build job và base image digest có trace.
- [ ] Output final image đã được push thành công.
- [ ] Đã capture **exact OCI digest**, không lấy mutable tag làm release identity.
- [ ] Đã ghi top-level index digest và runnable child digests nếu multi-platform.
- [ ] Đã phân biệt index digest với config digest/local image ID.
- [ ] Đã kiểm artifact media type và platform selection.
- [ ] Mọi SBOM/scan reports gắn đúng subject digest.
- [ ] Đã xét OS/native dependencies khác giữa AMD64/ARM64.
- [ ] Đã giữ provenance/attestation liên kết output binary/source/builder.
- [ ] Không có secrets trong image layers/build artifacts/annotations.

### 35.2. Signer và Cosign

- [ ] Cosign version được ghi, phù hợp production support policy.
- [ ] Registry support OCI artifacts/referrers/compatibility đã được kiểm.
- [ ] Đã chọn **key-based, KMS hoặc keyless** theo threat model.
- [ ] Key-based: private key không nằm trong repo/container/logs.
- [ ] Key-based: public key đến từ trusted distribution channel.
- [ ] KMS: signer permission chỉ cho key/repository đã duyệt.
- [ ] Keyless: exact certificate identity và OIDC issuer đã được duyệt.
- [ ] Keyless: workflow/ref/branch/tag/environment được bảo vệ.
- [ ] Không dùng identity/issuer wildcard `.*` trong production policy.
- [ ] Không in OIDC tokens hoặc registry passwords.
- [ ] Chữ ký được tạo **cho repo@sha256:D**, không lấy lại tag mutable.
- [ ] Nếu signing index, policy hiểu index/child mapping.
- [ ] Nếu per-child required, đã ký/verify mỗi runnable child.
- [ ] `cosign verify` kiểm cryptographic, trusted signer và claims/subject.
- [ ] Không dùng `--check-claims=false` để né digest mismatch.
- [ ] Transparency/timestamp/trusted roots được kiểm theo flow.
- [ ] Không lấy `cosign tree` làm bằng chứng verify đủ.

### 35.3. Registry, replication và retention

- [ ] Signer có đúng quyền read subject/write signature; verifier chỉ read.
- [ ] Registry TLS/CA chains được xác minh.
- [ ] Không bật HTTP/insecure-registry options trong production.
- [ ] Signature artifact location được ghi: same repo hoặc mapping.
- [ ] OCI 1.1 referrers hoặc compatibility mode phù hợp tool.
- [ ] Mirror/copy pipeline giữ index/manifest bytes và signatures.
- [ ] Nếu manifest digest đổi sau mirror, thực hiện re-approval/re-sign.
- [ ] Đã test verify trên **destination registry** sau promotion.
- [ ] Artifact retention/GC không làm mất signatures/attestations cần rollback.
- [ ] Tránh cấp cho mọi push actor quyền thay protected release tags/policies.
- [ ] Cảnh báo tag movement và unexpected signature uploads được cấu hình.

### 35.4. CI/admission và vận hành

- [ ] Scanner, SBOM, provenance, signature và approval dùng cùng release digest.
- [ ] Deploy dùng full digest-pinned reference.
- [ ] Admission kiểm **containers, initContainers, injected sidecars**.
- [ ] Signature trust policy giới hạn repository/product/signer identity.
- [ ] Unsigned/untrusted/digest-mismatch/wrong-issuer cases bị chặn.
- [ ] Registry outage có fail-closed hoặc documented emergency workflow.
- [ ] Không dựa vào Pod annotation `signed=true` làm bằng chứng.
- [ ] Pod Security/privilege/secrets/egress controls vẫn được áp dụng riêng.
- [ ] Runtime deployment imageID/digest được đối chiếu release record.
- [ ] Có policy cho plugins/binaries tải ngoài image sau startup.
- [ ] Key/OIDC identity compromise và revocation có runbook.
- [ ] Có retention audit của VEX/SBOM/provenance/signing decisions.
- [ ] Có negative tests trước khi policy lên production.
- [ ] Exceptions có owner, approval, TTL, audit và review.
- [ ] Vulnerability rescanning/risk drift monitoring tiếp tục sau sign.

## 36. Các ngộ nhận phổ biến và cách sửa

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| “Image tag là content identity.” | Tag mutable, digest định danh manifest/index content. |
| “Đã ký tag `prod` thì tag không thể đổi.” | Cosign ký subject digest được resolve; tag vẫn có thể di chuyển. |
| “Ký sau scan tag nghĩa đã ký đúng bản scan.” | Hai lần resolve tag có thể trỏ hai digest khác nhau. |
| “Image digest là hash của tất cả file trong container.” | OCI manifest digest hash exact manifest bytes, tham chiếu config/layers. |
| “Docker image ID luôn bằng registry digest.” | Local image ID thường config digest, không mặc định index/manifest digest. |
| “Index digest và child digest là một.” | Index trỏ child manifests có digests riêng. |
| “Một chữ ký index tự hiện như child signature.” | Subject khác nhau; cần policy/verification theo đúng scope. |
| “`--recursive` thay luôn quét CVE các platform.” | Signing và SBOM/CVE assessment là các bước riêng. |
| “Chỉ có AMD64 là có native CVE.” | ARM64 có thể có binaries/packages khác. |
| “Mọi `unknown/unknown` descriptor là runnable CPU.” | Có thể là attestation/metadata, cần xem media type. |
| “Biết digest nghĩa image đã được authorized.” | Digest chỉ là identity/integrity, không nói ai chấp thuận. |
| “Ai có private key bất kỳ ký cũng đáng tin.” | Chỉ authorized key/identity theo product policy mới được tin. |
| “Chạy `cosign verify --key attacker.pub` PASS là image an toàn.” | Attacker tự ký có thể valid crypto nhưng không được ủy quyền. |
| “Một valid signature chứng minh không có CVE.” | Chữ ký không kiểm code vulnerability. |
| “Một signed SBOM luôn đầy đủ.” | Schema/signature không loại bỏ cataloger blind spots. |
| “Một signed VEX `not_affected` luôn đúng.” | VEX cần evidence/scope và re-evaluation. |
| “Keyless nghĩa không tạo private key.” | Vẫn có ephemeral private key, gắn OIDC cert. |
| “Keyless cert có issuer bất kỳ cũng được.” | Identity và issuer phải đúng trusted policy. |
| “Một regex `.*` là cách verify an toàn.” | Regex quá rộng có thể nhận mọi signer. |
| “Fulcio/Rekor chứng minh source code không bị sửa.” | Fulcio/Rekor cung cấp identity/log evidence; build provenance là kiểm soát khác. |
| “Có record trên Rekor nghĩa benign.” | Transparency không tự đánh giá nội dung an toàn. |
| “Certificate hết hạn nghĩa signature lịch sử mặc định invalid.” | Verification dùng timestamp/log evidence và quy tắc tin cậy tương ứng; cần kiểm đúng flow. |
| “Signature tồn tại trong registry tức cryptographically valid.” | Registry có thể chứa signature của bất kỳ actor nào. |
| “`cosign tree` thành công nghĩa verify pass.” | Tree phục vụ discovery, verify mới kiểm mật mã/trust/subject. |
| “Mọi Cosign version dùng `sha256-...cosign` tags.” | Storage format/OCI 1.1 referrers khác theo version. |
| “Mirror tự mang theo signature.” | Công cụ/registry có thể bỏ referrers. |
| “Copy manifest bytes bằng tool khác luôn giữ digest.” | Reserialization/media type conversion có thể đổi digest. |
| “Cùng layers nghĩa same OCI manifest digest.” | Config/media types/manifest bytes có thể khác. |
| “Muốn vượt lỗi registry, bật `--allow-insecure-registry`.” | Sửa CA/TLS/compatibility, không tắt bảo vệ prod. |
| “Đăng nhập registry thành công chứng minh image signed.” | Authentication transport khác code signing. |
| “Một public key file lấy từ mạng nào cũng tin được.” | Phải authenticate public key distribution/trust. |
| “KMS key không bao giờ bị lạm dụng.” | IAM/signing workflow có thể bị compromise, cần audit/rotation. |
| “Private key có passphrase là có thể commit lên repo.” | Không; key vẫn là secret cần bảo vệ. |
| “Không cần kiểm source build vì image đã ký.” | Trusted signer có thể bị compromise; provenance cần riêng. |
| “`cosign sign-blob Dockerfile` đồng nghĩa ký final image.” | Blob bytes khác OCI image subject. |
| “Ký image bảo vệ mọi plugin runtime.” | Plugin ngoài image phải có lifecycle/verification riêng. |
| “Chỉ cần verify một container chính.” | Init/sidecar images và injected agents có risk riêng. |
| “Admission mặc định kiểm Cosign.” | Kubernetes cần policy controller/external integration phù hợp. |
| “Admission PASS ngăn mọi runtime compromise.” | Admission là một điểm kiểm, runtime còn attack paths. |
| “Signed-only đủ để bỏ seccomp/Pod Security.” | Chữ ký không áp quyền Linux. |
| “Số chữ ký càng nhiều càng an toàn.” | Same compromised signer ký nhiều lần không tăng trust độc lập. |
| “Không có signature = attacker chắc đã xóa.” | Có thể image chưa ký, mirror thiếu referrer, auth/network lỗi. |
| “Verify timeout = signature sai.” | Verification unavailable khác cryptographic invalid; fail-closed có thể vẫn block. |
| “Có D2 valid signature thì D1 production đã được cập nhật.” | Cần thực deploy/verify running digests. |
| “Xóa tag độc hại là dừng image đang chạy.” | Pods/cache có thể đã dùng digest đó; cần containment. |
| “Signer bị compromise nhưng chữ ký cũ valid thì không cần điều tra.” | Trust authority đã bị xâm phạm cần scope review/revocation. |
| “Muốn debug nên tắt claim validation.” | Phải giữ subject digest binding, phân loại lỗi thay vì bypass. |
| “Signed image có thể đẩy qua public registry và vẫn giữ private data an toàn.” | Signing không mã hóa image hoặc ngăn registry unauthorized reads. |

## 37. Câu hỏi ôn tập và đáp án định hướng

1. **Cosign dùng để làm gì trong container supply chain?** Ký/xác minh OCI artifacts bằng key hoặc keyless identity.
2. **Tag và digest khác nhau?** Tag mutable, digest content-addressed immutable reference.
3. **OCI image manifest digest băm cái gì?** Exact manifest bytes.
4. **Image index dùng làm gì?** Tham chiếu nhiều child manifests/platforms.
5. **Config digest có phải index digest không?** Không.
6. **Docker local image ID thường là gì?** Config digest.
7. **Tại sao scan tag rồi sign tag có race?** Tag có thể move giữa hai lần resolution.
8. **Cách chống tag race quan trọng nhất?** Capture digest một lần và dùng full repo@sha256 ở mọi bước.
9. **Signature chủ yếu chứng minh gì?** Trusted signer đã ký đúng subject theo policy.
10. **Signature có bảo đảm image không chứa malware/CVE không?** Không.
11. **`cosign sign --key` dùng gì để ký?** Private key hoặc KMS key reference.
12. **`cosign verify --key` dùng gì?** Trusted public key hoặc provider key reference.
13. **Private key file có được commit Git không?** Không.
14. **Ai xác định public key đáng tin?** Organization trust policy qua kênh xác thực.
15. **Keyless có nghĩa không dùng key?** Không; dùng ephemeral key với OIDC certificate.
16. **Fulcio làm gì?** Cấp short-lived signing certificate cho identity OIDC.
17. **Rekor làm gì?** Transparency log/evidence hỗ trợ audit/inclusion.
18. **OIDC issuer có cần khớp không?** Có, cùng certificate identity.
19. **Chỉ set `--certificate-identity-regexp=.*` có an toàn không?** Không cho production.
20. **Một keyless signature từ repo lạ có được approve?** Không nếu ngoài trust policy.
21. **`cosign tree` khác verify?** Tree xem associated artifacts, verify kiểm signature/trust/subject.
22. **Cosign signatures lưu ở đâu?** OCI registry artifacts/referrers hoặc bundle theo flow/version.
23. **Mọi phiên bản đều dùng legacy signature tags không?** Không.
24. **Vì sao không giả định mirror giữ signatures?** Copy tool/registry support có thể khác.
25. **Nếu manifest chuyển định dạng và digest đổi?** New artifact subject, cần re-verify/re-sign theo policy.
26. **Ký index I có tự ký child M1 không?** Không mặc định.
27. **`--recursive` có ích khi nào?** Ký multi-platform index và referenced discrete images theo Cosign support.
28. **Ký tất cả children có thay kiểm SBOM không?** Không.
29. **Ký AMD64 có chấp thuận ARM64 không?** Không.
30. **Tại sao image digest không chứng minh source commit?** Digest là content identity, cần provenance.
31. **Attestation khác signature thuần?** Attestation chứa statement/predicate về artifact với issuer verification.
32. **Signed provenance tự chứng minh facts đúng không?** Không; phải trust builder và kiểm contents.
33. **CI nào cần token OIDC?** Signing job sử dụng identity-based flow, chỉ cấp quyền cần thiết.
34. **Untrusted PR có nên được quyền ký production?** Không.
35. **CI nên lấy image digest ở đâu?** Trusted push/build output hoặc registry digest inspection.
36. **Scan report subject phải khớp gì?** Release/child digest được ký và deploy.
37. **Vì sao pin `image@sha256:D` khi deploy?** Ngăn tag drift thay artifact.
38. **Kubernetes mặc định từ chối unsigned images không?** Không; cần admission verification control.
39. **Một Pod có init image unsigned nên làm gì?** Deny nếu policy yêu cầu mọi image signed.
40. **Signature valid nhưng signer key bị revoke thì sao?** Trust policy phải áp revocation/risk decision.
41. **Signature valid nhưng workflow compromised thì sao?** Incident; kiểm provenance/source/build.
42. **Có nên bỏ `--check-claims` để verify pass?** Không, subject binding quan trọng.
43. **Registry TLS error giải quyết thế nào?** Sửa CA/chain/network, không tắt TLS verify production.
44. **Authentication registry có tương đương signing không?** Không.
45. **Vì sao không đưa secret vào signature annotation?** Registry/transparency/logs có thể lộ metadata.
46. **Một signed image có chạy privileged được không?** Có nếu runtime cho; cần Pod Security riêng.
47. **Chỉ một signer có thể ký nhiều times, có là quorum không?** Không.
48. **Một unsigned image còn được pull nếu admission fail-open không?** Có thể; cần policy fail-closed.
49. **Khi key/KMS bị compromise cần làm gì?** Disable/revoke signer, trace signed artifacts, update trust, rebuild/reapprove.
50. **Xóa tag D2 có xóa các Pods đang chạy D2 không?** Không.
51. **Image digest D1 khác D2 dù layers giống nhau có thể không?** Có nếu manifest/config/media type bytes khác.
52. **Khi runtime tải plugin từ URL, image signature có cover plugin không?** Không.
53. **Một signed SBOM có thể thiếu bundled libraries không?** Có.
54. **Để verify offline cần gì?** Trusted roots/key, bundle/signature/cert/timestamp evidence tương thích flow/version và đúng subject.
55. **Đo chỉ số nào tốt hơn “% artifacts có signature”?** % deployments có signature **đúng issuer/subject** và admission thực enforce.
56. **Một signature trong registry nhưng verifier không tìm thấy có thể do gì?** Referrers/registry copy/auth/version mismatch.
57. **Nếu signer keyless issuer thay có thể chấp thuận tự động không?** Không, cần review trusted issuer.
58. **Làm sao áp policy cho mirror?** Verify destination subject digest và associated trusted signatures/attestations.
59. **Nguồn trọng tâm khi học commands là gì?** Official Cosign sign/verify docs và `--help` đúng version.
60. **Một câu nhớ lâu nhất?** **Ký và xác minh một digest cụ thể bằng một signer được ủy quyền, rồi deploy đúng digest đó.**

## 38. Tham khảo chính thức và liên kết thực hành

Danh sách dưới đây dùng để đối chiếu **phiên bản đang triển khai**; CLI và registry behavior có thể đổi. Một tài liệu ghi syntax v2 không nên được sao chép trực tiếp sang v3 mà không kiểm `cosign version`/`--help`:

### 38.1. Sigstore/Cosign

- [Sigstore — Cosign Signing Containers](https://docs.sigstore.dev/cosign/signing/signing_with_containers/) — lệnh `cosign sign`, key/keyless, attestations, recursive signing và lưu chữ ký.
- [Sigstore — Cosign Verifying Signatures](https://docs.sigstore.dev/cosign/verifying/verify/) — lệnh `cosign verify`, public key, certificate identity/issuer và digest claim.
- [Sigstore — Key Management](https://docs.sigstore.dev/cosign/key_management/overview/) — keys/KMS, signing và verification.
- [Sigstore — Registry Support](https://docs.sigstore.dev/cosign/system_config/registry_support/) — OCI registry compatibility, referrers và signature repositories.
- [Sigstore — Quickstart with Cosign](https://docs.sigstore.dev/quickstart/quickstart-cosign/) — Fulcio, Rekor, OIDC, container signing.
- [Sigstore — Cosign Installation and verification](https://docs.sigstore.dev/cosign/system_config/installation/) — binary verification, version differences.
- [Sigstore — Custom Components](https://docs.sigstore.dev/cosign/system_config/custom_components/) — custom Fulcio/Rekor/signing config/trusted roots cho môi trường riêng.
- [Cosign CLI — cosign sign reference](https://github.com/sigstore/cosign/blob/main/doc/cosign_sign.md) — digest first, recursive options và CLI flags.
- [Cosign CLI — cosign verify reference](https://github.com/sigstore/cosign/blob/main/doc/cosign_verify.md) — image verification options.
- [Sigstore Cosign repository](https://github.com/sigstore/cosign) — releases, compatibility notes và source.
- [Sigstore Policy Controller](https://docs.sigstore.dev/policy-controller/overview/) — Kubernetes admission control cho image signature/attestation policies.

### 38.2. OCI, Docker và Kubernetes

- [OCI Image Specification](https://github.com/opencontainers/image-spec) — index, manifest, config, descriptors và digest.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — registry distribution APIs và content addressability.
- [OCI Artifacts](https://github.com/opencontainers/artifacts) — artifact/referrer ecosystem specifications.
- [Docker — Image digests](https://docs.docker.com/dhi/explore/security-concepts/digests) — tag/digest và multi-platform manifests.
- [Docker — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/) — image indices và platform-specific children.
- [Docker — Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/) — đọc index/manifest digests.
- [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/) — provenance/SBOM attachments.
- [Docker — Validating image inputs](https://docs.docker.com/build/policies/validate-images/) — digest pinning policy patterns.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image references, digest-based pulls và runtime behavior.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/) — container privileges và admission hardening.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/) — non-root, caps, seccomp, read-only rootfs.

### 38.3. Supply-chain assurance và vulnerability management

- [SLSA Framework](https://slsa.dev/) — trustworthy build provenance và software supply-chain levels.
- [in-toto](https://in-toto.io/) — signed attestations và software supply-chain metadata.
- [Syft](https://github.com/anchore/syft) — inventory và SBOM.
- [Grype](https://github.com/anchore/grype) — vulnerability scans dựa trên image/SBOM.
- [Trivy](https://trivy.dev/latest/docs/) — image/security scanning.
- [CycloneDX](https://cyclonedx.org/) — BOM và vulnerability analysis.
- [OpenVEX](https://github.com/openvex/spec) — impact statements theo product/version.
- [NIST SP 800-190](https://csrc.nist.gov/pubs/sp/800/190/final) — ứng dụng container security throughout lifecycle.

## 39. Tổng kết và mô hình quyết định

### 39.1. Một sơ đồ toàn trình

```mermaid
flowchart TD
    SRC["Approved source + protected CI"] --> BUILD["Build/push artifact"]
    BUILD --> DIGEST["Capture exact OCI index/manifest digest D"]
    DIGEST --> SBOM["SBOM/scan with matching subjects"]
    DIGEST --> PROV["Trusted build provenance subject D"]
    DIGEST --> SIGN["Cosign sign subject D"]
    KEY["Approved KMS key OR exact OIDC signer"] --> SIGN
    SIGN --> REG["OCI registry referrer / signature"]
    REG --> VERIFY["cosign verify subject D + trusted signer"]
    SBOM --> GATE["Release policy"]
    PROV --> GATE
    VERIFY --> GATE
    GATE -->|"Pass"| DEPLOY["Deploy repo@sha256:D"]
    GATE -->|"Missing/mismatch"| DENY["Block / reviewed exception"]
    DEPLOY --> ADM["Kubernetes admission verifies actual subject"]
    ADM --> RUN["Runtime image digest + security monitoring"]
```

### 39.2. Bốn câu chốt

**Một — Ký digest, không dựa vào tên tag.** Tag có thể thay đổi bất kỳ lúc nào; digest khóa nội dung manifest/index cụ thể. Build, SBOM, scan, sign, approval và deploy phải có liên kết **bằng exact digest**.

**Hai — Xác minh signer, không chỉ xác minh chữ ký tồn tại.** Signature từ bất kỳ key nào cũng có thể hợp mật mã. Phải check trusted public key hoặc exact keyless certificate identity và OIDC issuer, cùng quyền ký cho đúng repository/release.

**Ba — Phân biệt index và child images.** Signature của OCI index không tự là signature của từng child manifest. Khi policy cần per-platform approval, phải ký/verify và scan đúng các children, không gộp vào một cột “signed=true”.

**Bốn — Signature là điều kiện đầu vào, không phải điểm kết thúc của DevSecOps.** Signing không thay code review, provenance, SBOM/CVE, registry RBAC, secrets, Linux privileges, Pod security, network controls, runtime monitoring và incident response.

**Kết luận:** **Cosign giúp gắn bằng chứng mật mã với một OCI artifact có digest xác định, nhưng tính đáng tin của release chỉ hình thành khi bên xác minh hiểu chính xác subject, signer authority và policy.** Mẫu tư duy cần nhớ là: **build → push → capture digest → scan/SBOM đúng digest → sign bằng identity được duyệt → verify signer + digest → deploy chính digest đó → admission/runtime kiểm liên tục**. Nếu bất kỳ mắt xích nào dùng tag mutable, bỏ qua index/child mapping hoặc chấp nhận signer không đáng tin, chữ ký có thể “xanh” nhưng bảo đảm an toàn của supply chain vẫn bị phá vỡ.










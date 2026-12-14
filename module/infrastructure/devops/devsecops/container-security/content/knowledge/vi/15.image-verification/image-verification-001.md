# Phân biệt digest, chữ ký số và sự tin cậy của bên phát hành

## Mục tiêu bài học và bối cảnh

Trong chương **Xác thực image** của module `DEVSECOPS_CONTAINER_SECURITY`, bài học này làm rõ ba khái niệm dễ bị nhầm trong chuỗi cung ứng container:

1. **Digest:** định danh nội dung bằng hàm băm, dùng để xác nhận bytes của **một đối tượng cụ thể** không đổi so với digest đã biết.
2. **Chữ ký số (*digital signature*):** bằng chứng mật mã rằng người nắm khóa ký đã ký dữ liệu/subject tương ứng; bên kiểm tra dùng khóa công khai hoặc chứng chỉ, kiểm tra thuật toán và dữ liệu được ký.
3. **Sự tin cậy của bên phát hành (*publisher trust*):** quyết định theo **trust policy** rằng chính identity/khóa/cert được kiểm chứng là bên có thẩm quyền phát hành **image đó**, trong **repository, môi trường và thời điểm** được phép.

Một image có digest hợp lệ chưa chắc có nguồn phát hành đáng tin; chữ ký kiểm tra mật mã thành công chưa chắc người ký được tổ chức chấp nhận; một image được ký bởi nhà phát hành đúng vẫn có thể chứa **CVE, secret bị bake vào layer, cấu hình chạy privileged hoặc mã độc do CI đã bị chiếm trước lúc ký**. Xác thực image là **cửa kiểm soát tính toàn vẹn và nguồn gốc**, không phải một bài scan thay thế mọi lớp an ninh khác.

Theo mô tả của `DEVSECOPS_CONTAINER_SECURITY`, bài học liên kết **thiết kế Dockerfile/build → quét lỗ hổng/SBOM → image registry → xác minh image trước khi triển khai → Linux privileges, secrets, Pod/Kubernetes admission → runtime giám sát và ứng phó sự cố**. Khi học xong, bạn có thể:

- Phân biệt **tag, OCI index digest, manifest digest, config digest, layer digest, layer DiffID và checksum file**, kể cả image đa kiến trúc.
- Giải thích hash, nội dung được ký, public/private key, certificate chain, identity, transparency log và gốc tin cậy; tránh nhầm “hash đúng” với “đúng tác giả”.
- Thiết kế **trust policy** giới hạn repository, signer, OIDC issuer, CI workflow/ref, key/certificate validity, environment và OCI subject digest.
- Sử dụng **Cosign/Sigstore** hoặc **Notation/Notary Project** trong phòng lab được phép để kiểm tra signature, hiểu lỗi kiểm chứng và đặc điểm lưu chữ ký tại registry.
- Nối **image digest ↔ SBOM/provenance attestation ↔ CI build ↔ Deployment/Pod imageID**, không áp bằng chứng image amd64 cho arm64 một cách vô điều kiện.
- Xây pipeline release/admission theo nguyên tắc **fail closed** khi không xác minh được subject/identity/trust root và tách riêng kiểm tra chữ ký với policy chất lượng image.
- Làm các bài thực hành **positive/negative**, bao gồm sai digest, thiếu chữ ký, đúng chữ ký nhưng sai identity, không tương thích platform và registry mất signature sau copy.
- Lập runbook cho **key compromise, compromised CI, unauthorized signing, trust-root rotation và image đã triển khai**.

> **Nguyên tắc trung tâm:** *Digest trả lời “Đúng các bytes nào?”, chữ ký số trả lời “Khóa nào đã ký các bytes/subject này?”, còn chính sách tin cậy trả lời “Có được phép tin người ký đó cho artefact và ngữ cảnh này không?”* Không được coi ba câu trả lời là một.

## 1. Vì sao xác thực image là một quyết định chuỗi cung ứng?

### 1.1. Image đi qua nhiều ranh giới tin cậy

Một release container đi qua source repository, dependency manager, runner CI, build daemon, registry và cluster. Ở mỗi bước có thể có **content mutation, identity substitution, retagging hoặc quyền vượt mức cần thiết**. Registry có thể lưu cả image do CI hợp pháp và image do một tài khoản publisher khác đẩy lên; tag `stable` có thể chuyển giữa các digest; Kubernetes worker chỉ thấy manifest/layers nó pull được. Không có **verify policy** tại điểm quyết định deploy, cluster có thể chạy thứ **hợp cú pháp OCI** nhưng không thuộc release được cho phép.

```mermaid
flowchart LR
    SRC[Source + lockfiles] --> BUILD[CI builder]
    BASE[Base image digest] --> BUILD
    BUILD --> IMG[OCI image digest]
    IMG --> SIGN[Sign image / create attestation]
    SIGN --> REG[Registry + signatures + SBOM]
    REG --> VERIFY[Verify cryptography + signer policy + subject]
    VERIFY --> ADMISSION[Admission / deployment approval]
    ADMISSION --> POD[Kubernetes Pods: resolved imageIDs]
    POD --> MON[Runtime inventory and monitoring]
    POLICY[Trusted root + allowed identities + risk gates] --> VERIFY
    SCA[SBOM + vulnerability and config scans] --> POLICY
```

Quan trọng: **signature có thể được tạo bởi một pipeline đã bị tấn công**. Vì vậy cần thêm kiểm soát nguồn build, CI isolation, protected release refs, minimum permissions, SBOM/vulnerability gating, provenance và runtime least privilege; chữ ký chỉ có giá trị trong **mô hình tin cậy xác định**.

### 1.2. Ba tầng bằng chứng không thay thế nhau

| Bằng chứng | Câu hỏi được trả lời | Đặc điểm | Chưa được chứng minh |
| --- | --- | --- | --- |
| **Digest SHA-256 của OCI object** | Nội dung object có khớp digest nhận được không? | Content-addressed, tính từ bytes object cụ thể | Ai đã tạo, có được phê duyệt, có CVE hay không |
| **Digital signature hợp lệ** | Một private key tương ứng public key/cert đã ký đúng payload/subject chưa? | Xác thực mật mã và tính toàn vẹn theo scheme | Key owner có đáng tin và được phép phát hành image này không |
| **Certificate/OIDC identity** | Identity nào được CA/IdP xác nhận theo nội dung cert và chain? | Gắn danh tính với public key, tùy thời gian/issuer | Identity được **tổ chức mình** tin trong repository/branch này |
| **Trust policy quyết định ALLOW** | Có chấp nhận signer/issuer/key/root và subject cho môi trường này? | Scope repo, workflow/ref, key policy, thời điểm, evidence | Code không có bug/CVE, secrets hoặc hành vi runtime xấu |
| **SBOM, scan, provenance** | Thành phần nào, findings nào, builder/source nào theo evidence? | Cung cấp nghĩa vụ supply-chain và release | Chính signer/subject được chấp nhận nếu không verify riêng |
| **Runtime imageID/Pod inventory** | Workload thực sự đang dùng image nào? | Nối thực thi với artefact | Tự xác minh publisher hoặc không có lỗ hổng |

### 1.3. Tình huống minh họa: ba image cùng tên hiển thị

Giả sử registry có `registry.example.com/finance/invoice-api:1.4.2`. Team giữ digest manifest `D1` từ trusted release. Sau đó một tài khoản khác có quyền push đặt lại tag lên `D2`. Pull bằng tag có thể lấy `D2`, còn pull bằng `@sha256:D1` (nếu D1 vẫn còn) sẽ yêu cầu đúng object D1.

- **Nếu chỉ kiểm tag:** không phát hiện tag đã thay đổi.
- **Nếu pin và kiểm D1:** tránh pull nhầm D2 **nhưng** vẫn chưa biết ai build D1.
- **Nếu D1 có chữ ký từ khóa bất kỳ:** có integrity + cryptographic signer proof, **không** tự là publisher được phép.
- **Nếu policy yêu cầu release CI identity chính xác và D1 khớp:** nhận bằng chứng được ký bởi identity đúng, nhưng vẫn cần scan/provenance/release approvals.
- **Nếu cluster vẫn chạy D2 do deployment trước đó:** verify D1 ở CI chưa đủ; phải xác nhận **resolved imageID của Pods**.

Đây là ví dụ giả định; `D1`/`D2` không phải digest thực và không dùng trong lệnh. Trong vận hành, cần ghi **repository, tag tại thời điểm resolve, digest, platform, CI run, signer identity, verification results và deploy mapping**.

## 2. Digest là gì? Hash, content addressing và đối tượng được băm

### 2.1. SHA-256 nhận bytes, không nhận tên sản phẩm

Một hàm hash mật mã như SHA-256 ánh xạ một byte stream sang giá trị 256 bit thường biểu diễn bằng **64 ký tự hexadecimal**. Trong OCI, chuỗi `sha256:<hex-64>` là digest của một blob/manifest/index cụ thể. Nếu bất kỳ byte nào trong object thay đổi, hash **thường** thay đổi (với giả định tính chống va chạm của thuật toán). Nhưng **hash không chứng minh ai đã đưa object lên registry**: bất kỳ ai có bytes đều tự tính được hash.

```text
bytes của object OCI cụ thể --SHA-256--> 256-bit value
                                         |
                                         +--> sha256:... (content identifier)

Không có private key nào cần thiết để SHA-256 một file.
Không có certificate/issuer identity trong phép hash thuần túy.
```

Nếu attacker thay cả image **và** giá trị digest được cấp cho consumer (ví dụ qua một tag hoặc CI config bị chiếm), consumer có thể vẫn kiểm hash khớp bytes mới. Vì vậy digest chỉ là bằng chứng mạnh khi **giá trị digest mong đợi đến từ kênh/metadata đáng tin** và được liên kết với release approval hoặc chữ ký đã được verify.

### 2.2. Cấu trúc OCI không chỉ có một hash

```mermaid
flowchart TD
    TAG[Mutable tag: invoice-api:1.4.2] --> IDX[OCI image index digest, nếu multi-platform]
    IDX --> AMD[linux/amd64 manifest digest]
    IDX --> ARM[linux/arm64 manifest digest]
    AMD --> CA[Config blob digest: amd64]
    AMD --> LA[Compressed layer blob digest 1]
    AMD --> LB[Compressed layer blob digest 2]
    ARM --> CB[Config blob digest: arm64]
    ARM --> LC[Compressed layer blob digest 1]
    CA --> DIFF[Uncompressed layer DiffIDs trong config]
```

Theo OCI Image Specification, image manifest là JSON object chứa các descriptor tới **config** và **layers**. Descriptor thường gồm `mediaType`, `digest` và `size`. Image index (manifest list theo thuật ngữ thường gặp) trỏ đến các manifests của những platform; `linux/amd64` và `linux/arm64` có thể dùng filesystem layers/compiled binaries khác nhau. Tag ở registry chỉ là **tham chiếu có thể đổi**, không phải một hàm hash của contents.

| Giá trị | Bytes/đối tượng được định danh | Không được đánh đồng với |
| --- | --- | --- |
| `repo:tag` | Con trỏ tên tới manifest hoặc index | Bản release bất biến, signer trust |
| **OCI index digest** | Bytes của index JSON chứa danh sách manifests/platforms | Digest của một platform image duy nhất |
| **OCI manifest digest** | Bytes của manifest JSON mô tả config và layer descriptors | Config digest, tag hoặc SBOM digest |
| **Image config digest** | Bytes JSON config/image metadata (history, env, rootfs DiffIDs...) | Registry manifest digest; local Docker image ID có thể là config digest |
| **Layer blob digest** | Bytes của layer blob (thường tar đã nén) được manifest tham chiếu | Layer DiffID của uncompressed tar |
| **Layer DiffID** | Hash của bytes tar layer **chưa nén**, được liệt kê trong config | Hash blob nén tải từ registry |
| **File/package checksum** | Bytes của một file/artefact package cụ thể | Manifest digest, image trust hoặc signer ID |
| **SBOM/attestation digest** | Bytes của tài liệu/artifact evidence riêng | Digest của image mà nó mô tả |

**Cảnh báo quan trọng:** `docker image inspect` trường `.Id` thường biểu diễn **image ID/config digest ở daemon local**, không tự là **OCI registry manifest digest**. Cần dùng thông tin **registry/OCI manifest** (ví dụ `docker buildx imagetools inspect`, `crane digest`, `skopeo inspect --raw` hoặc Registry API) và ghi đúng object digest. Với multi-platform, một lệnh lấy index digest rồi một scanner tự chọn platform theo máy host có thể khiến kết quả khác.

### 2.3. Manifest digest phụ thuộc bytes JSON chính xác

Hai JSON manifests có cùng layer descriptors về mặt ý nghĩa nhưng khác cách serialize/thứ tự/whitespace **có thể có digest khác** vì bytes được hash khác. Tương tự, nén lại một tar layer có thể đổi layer **compressed digest** dù nội dung file sau giải nén tương đương; **DiffID** không thay theo cùng cách nếu uncompressed tar bytes không đổi. Không so hash của `docker save` tar với OCI manifest digest: đây là **những byte streams khác nhau**.

Khi copy image giữa registry, một công cụ có thể giữ nguyên blobs/manifests (digest giữ) hoặc **chuyển đổi mediaType/compression/format**, tạo manifest digest khác. Một signature gắn với digest cũ **không mặc định áp dụng** cho object digest mới, dù ứng dụng sau khi chạy có vẻ giống nhau. Phải **re-verify, ký theo policy và lưu provenance chuyển đổi** nếu cần.

### 2.4. SHA-256 trong shell: minh họa không phải OCI manifest

Trong **lab riêng**, có thể thử với một file văn bản vô hại:

```bash
# Demo POSIX shell: tạo file KHÔNG chứa secrets, trên máy lab được phép.
printf 'invoice-api lab release\n' > artifact.txt
sha256sum artifact.txt

# Thêm một byte khác: hash dự kiến khác.
printf 'invoice-api lab release!\n' > artifact.txt
sha256sum artifact.txt
```

Đây là hash **file `artifact.txt`**, không phải digest OCI image. Không sử dụng `sha256sum` trên một tar export rồi gắn nó như `image@sha256:...`. Muốn verify OCI object, client phải lấy **đúng bytes của manifest/index/blob** theo protocol và đối chiếu descriptor digest/size.

### 2.5. Content-addressed không chứng minh content an toàn

Một image có hardcoded secret, backdoor hoặc package CVE vẫn có digest SHA-256 hoàn toàn hợp lệ. Digest giúp phát hiện **thay đổi bytes so với giá trị đã tin**, không chặn malicious bytes được chọn/ký từ ban đầu. Tương tự, registry có thể giữ nguyên digest của image bị ảnh hưởng nhiều tháng; vulnerability intelligence mới có thể làm tăng số CVE mà **digest không hề đổi**.

## 3. Chữ ký số: xác minh bằng khóa, nhưng khóa của ai?

### 3.1. Từ digest đến chữ ký: cần thêm cặp khóa và một payload cụ thể

Khác hash, **chữ ký số bất đối xứng** dùng **private key** để ký thông điệp, và **public key** tương ứng để verify. Việc ký có thể áp dụng cho bytes của một manifest, một thông điệp chứa digest/subject/metadata hoặc một *statement* DSSE/in-toto; **không tự mặc định** mọi implementation chỉ ký thẳng 64 ký tự hex của SHA-256. Scheme phải xác định **đúng payload/canonicalization/hash thuật toán** để bên kiểm chứng dùng cùng dữ liệu.

```mermaid
sequenceDiagram
    participant B as Trusted CI builder
    participant S as Signer (protected private key or keyless identity)
    participant R as OCI Registry
    participant V as Verifier / admission
    B->>R: Push image; receive digest D
    B->>S: Request sign statement referring to subject D
    S-->>R: Signature + public-key reference/cert + metadata
    V->>R: Fetch image manifest by D
    V->>R: Discover signature/attestation for D
    V->>V: Verify payload, signature, certificate/keys, trusted root
    V->>V: Match signer identity, repository/ref and release policy
    V-->>V: ALLOW or DENY (with evidence)
```

**Một chữ ký hợp lệ về mật mã** cho thông điệp P chỉ chứng minh private key tương ứng đã ký P (trong điều kiện thuật toán/hệ khóa được tin). Nó **không tự xác định danh tính ngoài đời** của người giữ key: cần **trusted key distribution, certificate chain, OIDC identity hoặc một cơ chế ownership đáng tin**. Nếu attacker tự sinh cặp khóa và ký image độc hại, lệnh verify với **public key attacker cung cấp** vẫn có thể trả thành công; đó không phải lý do để production chấp nhận.

### 3.2. Các phép kiểm phải thực hiện theo thứ tự logic

| Bước | Câu hỏi xác minh | Nếu bỏ qua |
| --- | --- | --- |
| **1. Subject binding** | Payload được ký mô tả **đúng image manifest/index digest D** và repository/artefact được yêu cầu không? | Signature D1 có thể bị gán nhầm D2; replay/misbinding |
| **2. Signature cryptography** | Signature hợp lệ với **đúng payload bytes**, algorithm và public key? | Cho phép tài liệu/signature đã bị sửa |
| **3. Key/certificate trust** | Public key có xuất phát từ trust store/CA/root được tổ chức thiết lập độc lập? | Attacker cung cấp key tự ký và tự verify |
| **4. Signer identity** | Cert/OIDC issuer + subject/workflow/key ID có khớp identity **được phép**? | Đúng một identity hợp lệ bất kỳ nhưng sai publisher |
| **5. Context policy** | Repo, branch/tag protection, environment, workload, thời gian, release channel khớp? | CI development PR có thể ký image production |
| **6. Temporal/audit evidence** | Thời điểm ký, cert validity, log evidence/rotation, revocation theo trust model hợp lệ? | Chấp nhận cert/key hết hạn/thu hồi hoặc signing event bất thường |
| **7. Release quality** | SBOM/vulnerability scan/provenance/approval tương ứng D đạt yêu cầu? | Image có ký nhưng chứa bug/backdoor/secret |
| **8. Runtime binding** | Cluster Pod `imageID` thực tế có tương ứng D/platform đã approve? | CI verify D nhưng workload chạy E |

Một verifier có thể thực hiện nhiều phép kiểm cùng lúc. Tuy nhiên **CLI exit code 0** chỉ chứng minh những phép kiểm **thực sự được bật** với tham số đó, không mặc nhiên kiểm release approvals, branch protection hay CVEs. Đọc output, flags, trusted root config và version.

### 3.3. Chữ ký không phải mã hóa, không phải HMAC và không phải TLS

- **Digest/hash:** ai cũng có thể tính lại từ bytes; không cần secret.
- **Digital signature:** signer dùng private key, verifier dùng public key/cert; hỗ trợ phân phối kiểm chứng rộng mà không chia private key.
- **HMAC:** dùng shared secret, giúp kiểm chứng message integrity/authentication giữa bên biết secret; **không có bằng chứng public-key publisher** theo cách chữ ký bất đối xứng.
- **TLS:** xác thực/mã hóa đường truyền và bên giao tiếp theo certificate policy; có TLS tới registry **không chứng minh image đó do release CI đã ký**.
- **Encryption at rest:** bảo vệ dữ liệu lưu trữ khỏi một số truy cập không được phép, **không chứng minh** content được publish bởi trusted signer.

### 3.4. Khóa ký bị lộ hoặc pipeline bị chiếm vẫn tạo signature hợp lệ

Một private key bị sao chép vẫn ký ra chữ ký crypto-valid; một CI account bị compromise có thể ký bằng OIDC **đúng workflow identity**. Nên phân biệt:

1. **Key compromise:** attacker có thể ký ngoài pipeline; cần revoke, rotate trusted keys, review tất cả signatures từ thời điểm nghi ngờ.
2. **Authorized pipeline compromise:** build chạy bởi trusted workflow nhưng source/build inputs độc hại; cần provenance/approvals, protected branches, isolated builders, dependency verification.
3. **Registry write compromise:** attacker đổi tag/push image hoặc xóa signatures; digest-pinning và verify signer policy giúp giảm rủi ro, nhưng phải kiểm registry availability/retention.
4. **Verifier policy compromise:** attacker sửa trusted key list, issuer subject regex hoặc admission webhook; có thể chấp nhận signer sai dù chữ ký vẫn được kiểm.

Chính vì thế trust policy và cơ chế quản lý **khóa/CA/CI identity/cluster admission** quan trọng không kém lựa chọn hash hay thuật toán signature.

### 3.5. Tại sao không được tự tin vào public key tải từ cùng nơi với image?

Giả sử một registry bị actor kiểm soát và nó cung cấp cả image, chữ ký **và public key tự tạo**. Verification sẽ thành công với bộ ba do actor dựng. Để có provenance đáng tin, **public key hoặc trust root phải được nhận qua kênh được thiết lập trước**: ví dụ trust store nội bộ đã kiểm out-of-band, CA/TUF trusted root với chính sách phù hợp, KMS key identity được khóa trong CI policy, hoặc certificate chain + expected OIDC issuer/identity đã được quản trị. Không gọi `cosign verify --key <key downloaded from same untrusted release note>` rồi gắn nhãn trusted publisher.

### 3.6. Signature hợp lệ không đồng nghĩa được ký ở thời điểm hiện tại

Key/certificate có thể có ngày hết hạn hoặc bị revoke; chữ ký tạo lúc cert hợp lệ có thể có bằng chứng **trusted timestamp hoặc transparency-log inclusion** cho phép xác minh lịch sử theo cơ chế tiêu chuẩn. Cần hiểu model cụ thể: **chữ ký cũ không tự mất hiệu lực chỉ vì wall-clock hiện tại vượt cert expiry**, nếu chính sách cho phép lịch sử hợp lệ và timestamp được chứng thực; ngược lại, một chữ ký được tạo sau khi key bị thu hồi có thể phải bị từ chối dù crypto vẫn hợp lệ. Không tự bỏ qua certificate validity, revocation/trust-root updates chỉ vì `openssl verify` về mặt toán học thành công.

## 4. Sự tin cậy của bên phát hành: định danh, quyền hạn và phạm vi

### 4.1. “Signed by someone” khác “published by authorized release identity”

**Publisher trust** là quyết định tổ chức dựa vào danh tính và thẩm quyền: image của `finance/invoice-api` được build và ký bởi **release workflow được bảo vệ**, không phải bất kỳ developer fork, bot build thử nghiệm hay người dùng OIDC công khai. Một certificate có subject hợp lệ như email/workflow identity xác nhận điều **CA/IdP** đã phát hành; người dùng **phải tự cấu hình** xem subject đó có được phép ký artefact nào hay không.

Ví dụ trong mô hình GitHub Actions keyless, expected identity có thể có dạng:

```text
Issuer: https://token.actions.githubusercontent.com
Subject/CI workflow identity:
  https://github.com/acme-lab/invoice-api/.github/workflows/release.yml@refs/heads/main

Scope được tổ chức duyệt:
  registry.example.com/finance/invoice-api
  production releases only, approved protected branch/ref
```

`acme-lab`, repo và registry là **giả định**. Workflow identity phải lấy từ certificate thực của **toolchain đang dùng** và so với policy allowlist có quản trị. `main` không tự là protected branch nếu repository settings/approval process không bảo vệ; một attacker có thể thay workflow/source nếu CI permissions quá rộng.

### 4.2. Một policy phải ràng buộc những chiều nào?

| Chiều policy | Cần ràng buộc | Ví dụ lỗ hổng khi bỏ qua |
| --- | --- | --- |
| **Repository/registry path** | Allowed `registry.example.com/finance/invoice-api` | Signature hợp lệ cho app A bị áp cho B |
| **Subject digest/media type** | Manifest/index D, platform khi cần | Image arm64 không đúng bản được duyệt |
| **Signer identity** | CI workflow certificate identity hoặc key ID cụ thể | Developer cá nhân ký production image |
| **OIDC issuer / CA root** | Trusted issuer/CA theo môi trường | Self-signed cert hoặc attacker issuer tự nhận hợp lệ |
| **Source/ref** | Protected branch/tag, repository, workflow, commit/provenance | Fork/PR chưa review ký release production |
| **Environment** | Dev/staging/prod, namespace/service risk tier | Staging image ký hợp lệ nhưng deploy lên prod |
| **Temporal/revocation** | Certificate validity, proof timestamp, key rotation | Ký trái phép bằng key đã bị thu hồi |
| **Required evidence** | Signature + SBOM/provenance + scan/approval theo policy | Trust signer nhưng không biết build chứa gì |
| **Failure behavior** | DENY/ALERT khi thiếu signature, registry/log unavailable | Admission allow-by-default lúc mạng lỗi |

Không nhất thiết mọi công cụ verify chữ ký trực tiếp kiểm tất cả chiều trên. Ví dụ Cosign xác nhận signature và cert identity, trong khi policy engine/admission phải kiểm **repo, ref approvals, vulnerability gates, environment** theo nguồn chứng cứ. Thiết kế **composable policy** và kiểm sự nhất quán subject giữa các artefact.

### 4.3. Rủi ro của `.*` và regex quá rộng

Một verifier dùng `--certificate-identity-regexp=.*` hoặc `--certificate-oidc-issuer-regexp=.*` có thể **chấp nhận gần như bất kỳ identity** trong gốc tin cậy, nếu không có ràng buộc bổ sung. Tùy trường hợp nó vẫn xác minh chữ ký số và certificate chain, nhưng không kiểm signer được phép của **release**. Đây là ví dụ minh họa lệnh **không phù hợp production**:

```bash
# ANTI-PATTERN — KHÔNG dùng làm release gate production.
# Một số bài quickstart dùng wildcard CHỈ để minh họa keyless.
cosign verify "$IMAGE_REF" \
  --certificate-identity-regexp='.*' \
  --certificate-oidc-issuer-regexp='.*'
```

Thay bằng **exact expected identity/issuer** cho tool version và ràng buộc scope repository/digest độc lập. Nếu phải dùng regex theo một nhóm workflow đã biết, hãy **anchor `^...$`**, escape dấu chấm, giới hạn organization/repository/ref và **test negative cases** (fork, PR workflow, repo khác, branch khác). Không coi organization chung là đủ khi attacker có thể tạo repo/workflow mới trong organization hoặc bật release job trái phép.

### 4.4. Trust root phải được cài/luân chuyển bằng kênh đáng tin

Key-based signing cần quản lý public keys/certificates hoặc KMS key IDs; keyless Sigstore cần trusted Fulcio roots, transparency log keys/material và OIDC identity rules. TUF có thể giúp phân phối/rotate root metadata một cách được xác thực. Nếu cập nhật trust root lấy từ một URL và **bỏ bước kiểm chứng root trước đó**, actor có thể tráo nguồn tin cậy. Quản trị:

- Ownership/phê duyệt thay trust store, không cho untrusted PR sửa policy/keys.
- Root/issuer allowlist phân biệt staging vs production Sigstore/private deployment.
- Key/CA certificate rotation, expiry, revocation/compromise response và backfill historical validation.
- Policy version/digest, scope, audit logs cho mọi lần verify và thay đổi.
- Không lưu **private signing key** trong container image, Dockerfile `ARG/ENV`, plaintext CI logs hoặc Pod có untrusted workloads.

### 4.5. Publisher trust có thể thay đổi sau khi chữ ký đã tạo

Một workflow từng được phép có thể bị thu hồi vì key compromise hoặc tổ chức đổi ownership. Cryptographic signature trên digest cũ **vẫn có thể hợp lệ về toán học**, nhưng policy quyết định **DENY/QUARANTINE/REVIEW** vì signer không còn được chấp nhận. Cần giữ **timestamp and trust-policy revision** cho các release lịch sử và đưa ra quyết định riêng khi image đã chạy trong cluster. Không xóa hết lịch sử verification vì trust root đổi; lưu để điều tra nguồn gốc phát hành.

### 4.6. Không “tin vào mọi thứ do chính mình vừa build” một cách mù quáng

Một runner có thể tạo image, lấy digest rồi ký ngay; đây là bằng chứng **runner đang nắm signing authority**, không chứng minh source repo sạch. Tăng độ tin cậy bằng protected release branch/tag, approvals, signed commits nếu policy, isolated builders, immutable build inputs, dependency pinning, least-privilege CI token và build provenance. Chính sách có thể yêu cầu **independent verification** từ một hệ thống không dùng cùng credential với release job.

## 5. Cosign và Sigstore: ký bằng key hoặc identity ngắn hạn

### 5.1. Thành phần trong mô hình Sigstore

Trong thiết kế **Sigstore keyless**, một CI job hay người dùng có thể chứng minh danh tính với **OpenID Connect (OIDC)**, nhận **code-signing certificate ngắn hạn** từ **Fulcio**, sử dụng một keypair tạm thời để ký và tạo bằng chứng transparency log qua **Rekor** theo mô hình triển khai. Gốc tin cậy cho chứng chỉ, log keys và metadata được quản trị/phân phối (ví dụ qua **TUF** trong public Sigstore). Khi verify, phải kiểm **chữ ký, cert chain, identity/issuer mong đợi, time/log evidence và subject** theo đúng cấu hình; keyless **không có nghĩa mọi thứ không cần trust root**.

```mermaid
flowchart TD
    CI[Protected CI release workflow] --> IDP[OIDC issuer: short-lived token]
    IDP --> CA[Fulcio: short-lived signing certificate]
    CI --> KEY[Ephemeral keypair]
    CA --> CERT[Cert binds OIDC identity to public key]
    KEY --> SIGN[Cosign signature over image subject]
    CERT --> SIGN
    SIGN --> LOG[Rekor transparency evidence]
    LOG --> REG[OCI registry / signature bundle]
    SIGN --> REG
    TRUST[Sigstore trusted roots via authenticated distribution] --> VERIFIER[Cosign verifier]
    REG --> VERIFIER
    POLICY[Expected issuer + exact workflow identity + repo] --> VERIFIER
```

**Rekor không phải cơ quan cấp phép publisher.** Log giúp kiểm soát lịch sử và phát hiện signing events không mong đợi, nhưng một chữ ký được ghi trong log vẫn có thể đến từ identity **không được công ty chấp thuận**. Fulcio xác thực theo OIDC, không tự biết repo nào là sản phẩm tài chính của doanh nghiệp. Trust policy của **consumer** phải đưa ra kết luận cho đúng app, ref và môi trường.

### 5.2. Key-based signing dùng public key đã được phân phối tin cậy

Nếu team có keypair **lab**, có thể ký/verify image bằng Cosign theo syntax được tài liệu Sigstore hỗ trợ:

```bash
# CHỈ TRÊN LAB đã được cấp quyền và có IMAGE_REF là image digest THẬT.
# Tạo keypair lab yêu cầu bảo vệ private key và passphrase.
cosign generate-key-pair

# Sign/push signature to a registry controlled by the lab team.
cosign sign --key cosign.key "$IMAGE_REF"

# Verify with a public key whose provenance was trusted OUT OF BAND.
cosign verify --key cosign.pub "$IMAGE_REF"
```

**Thận trọng:**

- `cosign generate-key-pair` tạo **files chứa khóa trên máy lab**, không được thực hiện trong môi trường khác ngoài quyền được cấp; **không commit, upload/log hoặc gửi `cosign.key` vào tài liệu học**. Bản production nên dùng KMS/HSM hoặc identity-based release signing theo chính sách.
- Sign lên registry cần quyền ghi signature artefact và thường cần image đã được push. **Không ký production image bằng khóa thử nghiệm** chỉ để hoàn thành lab.
- Lệnh `cosign verify --key cosign.pub` chỉ chứng minh signature khớp với **public key được truyền vào**; nếu public key lấy từ nguồn không đáng tin thì không giải quyết publisher trust. Tổ chức cần xác định key fingerprint/trust store/độ phủ repository rõ.
- Nếu `IMAGE_REF` trỏ tag, tool có thể resolve tại lúc ký; signing subject phải là **digest thực** và kiểm rằng lần verify dùng cùng digest. Image tag có thể repoint sau đó.
- Phiên bản Cosign ảnh hưởng cơ chế lưu signature (OCI referrers/bundles/legacy tags), transparency evidence và syntax phụ trợ; **pin phiên bản** và kiểm `cosign sign --help` / `cosign verify --help` ở toolchain thực.

### 5.3. Keyless signing: identity của CI không phải một file key trong repo

Trong trusted CI hỗ trợ OIDC, có thể ký image digest bằng identity tạm thời:

```bash
# Chỉ dùng trong release job được duyệt có OIDC và registry write scope.
# Không cung cấp OIDC token qua command line hoặc logs.
cosign sign "$IMAGE_REF"

# Verifier yêu cầu khớp EXACT workflow identity và issuer được tổ chức cho phép.
cosign verify "$IMAGE_REF" \
  --certificate-identity='https://github.com/acme-lab/invoice-api/.github/workflows/release.yml@refs/heads/main' \
  --certificate-oidc-issuer='https://token.actions.githubusercontent.com'
```

Đây là **ví dụ định dạng identity** cho GitHub Actions theo tài liệu Sigstore; domain `acme-lab` là giả. Production phải lấy **identity thực từ certificate đã xác minh** và ràng buộc commit/ref/provenance/branch protections theo security policy. Một workflow gọi cùng path ở ref/tag khác có thể là publisher **không được phép**. Nếu ký thủ công từ OIDC provider khác, issuer và certificate identity khác; không lấy mẫu GitHub dùng cho mọi nền tảng.

**Không dùng `--certificate-identity-regexp=.* --certificate-oidc-issuer-regexp=.*` làm verification gate.** Một ví dụ docs có wildcard để minh họa syntax, nhưng production cần expected identity cụ thể. Khi chưa biết issuer/identity chính xác, đánh dấu **`INCONCLUSIVE` hoặc `DENY`**, không nới regex để lệnh thành công.

### 5.4. Keyless không đồng nghĩa không có nguy cơ lộ khóa hoặc chiếm identity

Keyless tránh việc giữ **long-lived private signing key** trong CI secrets, nhưng signer vẫn cần quyền cấp OIDC token và có thể có một **ephemeral private key trong job**. Nếu untrusted PR chạy trong context có quyền `id-token: write` và registry push/sign, attacker có thể đưa artefact độc hại vào quá trình ký. Cần phân tách **untrusted build** khỏi **trusted promotion/signing**: chỉ trusted workflow với protected branches/environments mới được ký release; OIDC audience và issuer phải đúng, token TTL ngắn, registry push permission scoped và các bước source/scan/provenance được kiểm soát.

### 5.5. Transparency log: nhìn thấy signing event chưa đủ để được tin

Trong mô hình Sigstore công khai, Rekor cho phép kiểm bằng chứng inclusion và hỗ trợ giám sát các signing events bất thường. Một consumer phải kiểm theo chính sách và trust roots đã thiết lập. Không tự kết luận `signature in Rekor` nghĩa **trusted release**; attacker có OIDC hợp lệ cho **repo của chính attacker** cũng có thể tạo log entry hợp lệ.

| Trường hợp | Cryptographic result | Trust policy result |
| --- | --- | --- |
| Đúng keyless cert, đúng release workflow, đúng D, proof hợp lệ | PASS | **Có thể ALLOW** nếu release quality/subject/scope đáp ứng |
| Cert hợp lệ của repo fork hoặc workflow debug | PASS | **DENY** nếu không thuộc publisher allowlist |
| Chữ ký do test key mới tự sinh | PASS với test public key | **DENY** production nếu key không có trong trust store |
| OIDC subject quá rộng `.*`, issuer match mọi bên | Có thể PASS | **Không đủ policy**, phải review/fail theo risk gate |
| Cert hết hạn nhưng historical timestamp proof hợp lệ | Phụ thuộc verification scheme/evidence | Chính sách historical validity và revocation quyết định |
| Không có log evidence trong mô hình yêu cầu transparency | Có thể chỉ verify phần signature | **DENY** khi policy yêu cầu log/verified timestamp |

### 5.6. Signed image khác signed attestation

Một **image signature** bảo vệ sự liên kết giữa signer và OCI subject digest. Một **in-toto/DSSE attestation** chứa statement về subject và predicate (ví dụ SLSA provenance hoặc SBOM). Chữ ký hợp lệ trên attestation **không tự chứng minh** predicate đúng/đầy đủ; verifier phải kiểm:

- Subject digest trong statement có khớp **image được deploy** không?
- Predicate type/schema đúng thứ consumer mong đợi không?
- Builder/source/commit/materials/release path có phù hợp policy không?
- Signer/issuer và ký/timestamp evidence có đáng tin không?
- SBOM/vulnerability results có **coverage và freshness** phù hợp không?

Không gắn nhãn image **“đã kiểm CVE”** chỉ vì tồn tại một DSSE attestation bất kỳ: một predicate thử nghiệm, thiếu dữ liệu hoặc có subject khác không chứng minh release gate pass.

### 5.7. Cosign version và các chi tiết phải xác minh ở deployment

Tài liệu hiện hành mô tả cả các chế độ signature OCI referrer, legacy storage và bundle tùy Cosign version/registry. Với Cosign 3.x, signing blobs và một số integration dùng **Sigstore bundles**; không trộn cơ chế verification của blobs (`cosign verify-blob` với bundle/file bytes) và OCI images (`cosign verify` với image digest và signature discovery). Luôn đọc đúng `cosign version`, `cosign tree`, output verification, `--help` và registry support; lệnh demo không đảm bảo copy-paste chạy được trong mọi tổ hợp storage/version.

## 6. Notation / Notary Project: chữ ký OCI với X.509 và trust policy

### 6.1. Mô hình kiểm chứng của Notation

**Notation** là CLI của **Notary Project** dùng để ký và xác minh OCI artifacts. Nó dùng chữ ký dựa trên X.509 theo trust model của Notary Project, với các thành phần **trust store** (root CA/signing authority certificates), **trust policy** (registry scopes, trusted identities, verification level) và các signature artifacts được discover từ registry. Đây là **một hệ signature/trust policy khác Cosign**, không phải lệnh `cosign verify` có thể đọc mọi signature Notation và ngược lại.

```mermaid
flowchart LR
    OCI[Image repo@sha256:D] --> REG[OCI Registry]
    KEY[Trusted publisher cert + protected signing key] --> SIGN[notation sign D]
    SIGN --> REG
    REG --> DISC[notation ls / fetch signature referrers]
    DISC --> VERIFY[notation verify D]
    STORE[Trust store: CA roots] --> VERIFY
    POLICY[Trust policy: repo + X.509 subject + strict] --> VERIFY
    VERIFY --> RESULT[PASS / DENY + evidence]
```

**Key distinction:** một X.509 certificate được CA ký không tự cho mọi repo/môi trường phát hành. Cần xác minh **subject fields và trusted identity**, registry scope, chain, timestamps/revocation theo verification level. Các mức `strict`, `permissive`, `audit`, `skip` không tương đương; production nên có **policy rõ và fail behavior** theo threat model, tránh dùng `skip` hoặc `audit` rồi gọi là enforce.

### 6.2. Lab Notation với khóa/chứng chỉ thử nghiệm

Notary Project cung cấp quickstart với **registry của lab** và lệnh tạo test cert:

```bash
# Trong lab có Notation CLI, registry riêng và IMG_REF là digest thật.
notation version

# Tạo test key/cert CHỈ trên máy lab cách ly, KHÔNG dùng production trust.
notation cert generate-test --default 'lab-image-publisher'

# Xem signing key và các trusted certificate stores của môi trường lab.
notation key ls
notation cert ls

# Sign image có sẵn trong registry của lab.
notation sign "$IMAGE_REF"

# Chỉ LIỆT KÊ các chữ ký: chưa verify publisher trust.
notation ls "$IMAGE_REF"
```

`notation cert generate-test` có thể tạo certificate **self-signed** được thêm vào trust store của local CLI, **chỉ dùng cho học tập**. Không đưa cert test vào trust store production. Dùng `notation ls` để thấy signature reference, **không coi listing có chữ ký là verification pass**. Bản thực tế nên dùng CA/KMS/signing authority được tổ chức duyệt; key private nằm ngoài repository/PR runner.

### 6.3. Trust policy JSON với registry scope và X.509 subject

Ví dụ **policy học tập** có scope giới hạn một repo và expected X.509 subject giả; cần sửa cho khớp **certificate thật** trong lab nếu muốn chạy `notation verify`:

```json
{
  "version": "1.0",
  "trustPolicies": [
    {
      "name": "invoice-api-lab-publisher",
      "registryScopes": [
        "registry.example.com/security-lab/invoice-api"
      ],
      "signatureVerification": {
        "level": "strict"
      },
      "trustStores": [
        "ca:lab-image-publisher"
      ],
      "trustedIdentities": [
        "x509.subject: C=US, O=Example-Lab, OU=Release, CN=InvoiceBuilder"
      ]
    }
  ]
}
```

`registry.example.com` và X.509 subject chỉ là **placeholder chính sách**, còn test cert tạo tự động có thể không có `O/OU/CN` khớp ở trên. Để lab verify thành công, phải **xem cert test identity**, rồi điều chỉnh `trustedIdentities` theo chính sách được phép; không vội dùng wildcard `"*"` để “sửa lỗi”. Format identity `x509.subject: ...` và trust store type `ca:<name>` được mô tả trong **Notary Project Trust Store/Trust Policy Specification**. Notation trust policy chỉ có hiệu lực ở verifier đã import/đọc nó; **đặt JSON cạnh image trong source repository không tự cấu hình verifier production**.

### 6.4. Import, kiểm tra policy và verify

```bash
# Chỉ trên máy/runner LAB có policy file được phê duyệt.
# Lưu JSON ở file riêng trong phần bài thực hành nếu muốn chạy.
notation policy import ./trustpolicy.json
notation policy show

# Verify image digest bằng policy + root store đã cấu hình.
notation verify "$IMAGE_REF"
```

Nếu verification **thất bại** do trusted identity mismatch, đây là tín hiệu đúng của security policy; **không sửa sang `registryScopes: ["*"]`, `trustedIdentities: ["*"]` hay `signatureVerification.level: "skip"` để ép qua**. Trong tài liệu quickstart chính thức có policy wildcard vì mục đích hướng dẫn; điều đó **không được mang sang production**. Phải quyết định trust store/identity từ **ngoài artefact không tin**, có record của publisher owner và certificate chain.

### 6.5. Notation và Cosign không có một trust policy chung mặc định

| Trục | Cosign/Sigstore | Notation/Notary Project |
| --- | --- | --- |
| **Chữ ký** | Có thể dùng key-based hoặc keyless OIDC cert, có format/storage riêng | X.509-based signing với signature formats/protocol Notary Project |
| **Trust roots** | Public key/KMS hoặc Fulcio/Rekor/TUF trusted material | Named trust stores cho CA/signing authority và policy |
| **Identity** | Public key hoặc OIDC issuer + certificate identity | X.509 signing certificate subject theo `trustedIdentities` |
| **Policy kiểm tra** | `cosign verify` flags và policy engine/admission | Notation trustpolicy JSON (`registryScopes`, `strict`, `trustStores`, `trustedIdentities`) |
| **Discovery** | OCI referrers/bundles/legacy modes tùy Cosign và registry | OCI signature artefacts/referrers theo Notary Project |
| **Không tự chứng minh** | SCA/CI source/security review và publisher authorization bên ngoài keyless identity | SCA/provenance/release approvals bên ngoài X.509 signature |

**Không viết công cụ policy giả định** rằng `notation verify` thành công là Cosign trust pass, hoặc có một Cosign signature thì Notation sẽ tự chấp nhận. Khi tổ chức hỗ trợ cả hai, phải có **policy mapping/validation riêng** và trả lời cụ thể “chấp nhận những signer types/roots nào cho môi trường nào”.

## 7. Registry không chỉ lưu image: signature, referrer và trust boundary

### 7.1. OCI referrers là cách *liên kết* artefact, không phải bằng chứng tin cậy

Theo OCI Image/Distribution specifications, một **artefact manifest** có thể chứa descriptor `subject` trỏ tới digest của một manifest khác; registry có thể hỗ trợ **Referrers API** để liệt kê những artefacts có subject đó. Những artefacts này có thể là **signatures, SBOM, attestations, vulnerability reports hoặc metadata** tùy media type, format và toolchain. Sự hiện diện của một referrer **chỉ là metadata liên kết**, không nói signer được phép hay nội dung đáng tin.

```mermaid
flowchart TD
    IDX[OCI index digest nếu multi-platform] --> M1[amd64 manifest digest]
    IDX --> M2[arm64 manifest digest]
    M1 --> L[Layers + config descriptors]
    S1[Cosign signature artefact] -. subject association .-> M1
    S2[Notation signature artefact] -. subject association .-> M1
    SBOM[SPDX/CycloneDX SBOM artefact] -. subject association .-> M1
    PROV[in-toto provenance attestation] -. subject association .-> M1
    V[Verifier] --> S1
    V --> S2
    V --> SBOM
    V --> PROV
    TRUST[Trust policy + roots] --> V
```

**Đường đứt là subject association, không phải quan hệ được xác thực tự động.** Registry có thể cho một tài khoản có quyền push gắn **SBOM sai hoặc signature của key không đáng tin** vào subject D. Consumer phải verify **cryptographic binding + identity + predicate/schema**. OCI `subject` descriptor thường được mô tả là liên kết yếu (*weak association*); không biến một `subject` JSON field thành proof về publisher.

### 7.2. Image tags không đổi nhưng signatures có thể xuất hiện/mất đi

Một image object có digest D có thể giữ nguyên trong registry, trong khi signature được upload **sau** khi image push hoặc signature được xóa/GC theo quyền registry. Điều đó không thay digest D của image: image bytes không đổi, **bộ chứng cứ phát hành đã thay đổi**. Vì vậy quy trình verify cần **fetch required artefacts và áp policy tại thời điểm quyết định**; không suy “image đã từng có signature tuần trước” nghĩa luôn verify pass hôm nay.

Ví dụ:

```text
T0: push image D, chưa có signature              -> digest D tồn tại
T1: CI được phép ký D và upload signature S1    -> digest D vẫn như cũ
T2: attacker/GC làm mất S1                      -> digest D vẫn như cũ

Kết luận:
  digest D chỉ chứng minh content identity.
  verification at T2 có thể DENY vì không tìm thấy S1.
  không tự suy D đã bị sửa hoặc mã độc chỉ vì signature vắng mặt.
```

### 7.3. Lưu chữ ký có khác biệt theo tool/registry/version

| Mô hình lưu | Cách dùng thường gặp | Rủi ro cần kiểm |
| --- | --- | --- |
| **OCI 1.1 referrers/artefacts** | Discover signatures/attestations gắn với digest | Registry/CLI hỗ trợ listing, auth, GC retention và media types |
| **Legacy tag-based signature discovery** | Một số tool hoặc registry dùng tag phụ thuộc digest | Copy/mirror không giữ auxiliary tag, tag mutability, incompatible verifier |
| **Sigstore bundle bên ngoài** | Bundle chứa signature, certificate và verification material cho artefact | Bundle bị tách hoặc gắn sai subject; offline trust roots/freshness |
| **External evidence repository** | SBOM/provenance lưu artifact store, DB mapping subject digest | Link/table mapping có thể bị sửa; cần signature/attestation kiểm chứng |

Không dùng `docker pull image` như phép thử đủ để kết luận signatures, SBOM và attestations **đều đã được tải/verify**. Nhiều runtime pull image layers theo OCI manifest, trong khi signature discovery/verification là bước riêng của policy controller hoặc CI tooling. Phải kiểm **explicit verification result**.

### 7.4. Cơ chế copy/mirror ảnh hưởng verification

Giả sử doanh nghiệp mirror image từ `upstream.registry/repo@sha256:D` sang `internal.registry/cache/repo@sha256:D`:

1. **Nếu bytes manifest giữ nguyên**, digest D có thể giữ nguyên; nhưng **signature discovery** ở registry mới có thể không có S1 vì chưa copy referrer/auxiliary tags.
2. **Nếu metadata/media type/layers được chuyển đổi**, manifest digest có thể đổi thành D2; signature cho D **không tự chứng minh** D2.
3. **Nếu signature payload có ràng buộc repository name**, đổi repository có thể làm signature verification/policy không khớp dù digest không đổi, tùy format/implementation.
4. **Nếu tổ chức re-sign tại mirror**, phải bảo đảm identity của mirror release pipeline có thẩm quyền, và provenance nối D nguồn/D2 đích có thể kiểm chứng.
5. Không sửa trust policy bằng cách **tắt subject/repository checks** chỉ để mirror pass; thay vào đó thiết kế trusted promotion/attestation và kiểm thể hiện chính xác sự biến đổi.

Kiểm tra `oras discover`, `notation ls`, `cosign tree` hoặc OCI registry API tùy toolchain; lệnh/format và mức hỗ trợ cần **pin version**. Có signature referrer chưa đồng nghĩa chữ ký đã được verified; hãy luôn thực hiện verify với trust policy.

### 7.5. TLS và registry login không chứng minh bên phát hành

TLS giúp client nói chuyện với registry endpoint được xác thực theo certificate/CA được cấu hình, và login xác định người có quyền pull/push. Nhưng **registry operator có thể giữ nhiều artefacts từ nhiều publisher**, và chính tài khoản push có thể bị chiếm. TLS tới `registry.example.com` không chứng minh image digest được build bởi release workflow `finance/invoice-api`. Mặt khác signature đáng tin không thay yêu cầu TLS/registry ACL để tránh **DoS, metadata leak, tampering của tags/links**. Hai lớp bổ sung cho nhau.

### 7.6. Repository permissions và garbage collection cũng là security controls

Signer CI có thể cần quyền `push` image và upload signature/referrer; verifier chỉ cần **read**. Phân tách release publisher, signing service, registry operator và consumer; hạn mutable tag updates, xóa artifacts, retention/GC, lifecycle và audit. Xóa signature có thể biến release đã từng PASS thành **không thể kiểm**; cần backup/retention và incident trigger. Không để untrusted PR có registry write credentials hoặc quyền xóa referrers của image production.

### 7.7. Kubernetes có thể cần verify lại khi cache/policy thay đổi

Cluster admission có thể verify **trước khi Pod được tạo**, trong khi một Pod đang chạy từ trước policy rollout không tự được re-admit. Đồng thời một image có thể được cache tại node; admission/policy cần xác định **digest thực được phép**. Nếu signer bị revoke hôm nay, Pods cũ không tự biến mất và image content không đổi; cần **runtime inventory, quarantine/rollout plan và risk-based re-evaluation**, tránh coi admission result là kiểm soát liên tục tuyệt đối.

## 8. Từ chữ ký image tới provenance: tin ai đã build, từ nguồn nào?

### 8.1. Release không chỉ là một SHA-256 và một certificate

Ký image digest khẳng định một signer đã ký một chủ thể. Để tăng niềm tin vào **nguồn phát hành**, team còn muốn biết **source commit, branch/tag, builder, build definition, base image digest, dependency inputs, scan/SBOM, test results, approval và release environment**. Đây là phạm vi của **provenance attestations** và hệ thống CI supply-chain security, không thể được suy từ một chữ ký trống metadata.

```mermaid
flowchart LR
    REPO[Protected source ref and commit] --> CI[Trusted release workflow]
    INPUT[Base image + deps pinned to digests] --> CI
    CI --> ART[Final image digest D]
    CI --> PROV[Build provenance attestation with subject D]
    ART --> SIG[Signature of subject D]
    ART --> SBOM[SBOM bound to D]
    ART --> SCAN[Vulnerability/config scan result for D]
    SIG --> GATE[Independent policy verifier]
    PROV --> GATE
    SBOM --> GATE
    SCAN --> GATE
    GATE --> ADMISSION[Approve deployment of D]
```

### 8.2. Provenance trong in-toto/SLSA nên được đọc như evidence có điều kiện

**SLSA provenance** thường dùng cấu trúc predicate để mô tả builder/build definition/materials và **subject digest** trong một statement; các schema/versions có khác nhau. Bên nhận phải **verify attestation cryptography, signer identity và subject** trước, rồi mới áp policy semantic. Một predicate có `builder.id` bằng một chuỗi “trusted” nhưng được ký bởi attacker **không tự đáng tin**. Một attestation do đúng CI phát hành vẫn có thể có lỗi nếu runner/source bị compromise, vì thế cần **CI hardening và threat model của builder**.

| Thuộc tính | Ví dụ yêu cầu cho `invoice-api` | Điều không tự có |
| --- | --- | --- |
| Subject | Image digest D + platform/repository mapping | Không dựa vào tag đơn thuần |
| Source | Exact repository/commit, protected ref đã approve | Không chỉ tên org hay branch text chưa được bảo vệ |
| Builder | Allowed CI/build service identity | Không chấp nhận mọi runner bất kỳ trong org |
| Materials | Base image digest, lockfile/deps, toolchain khi được ghi | Không coi materials đầy đủ nếu schema/predicate thiếu |
| Invocation/workflow | Release workflow và environment đã kiểm soát | PR preview build không thể tự phát hành prod |
| Signed evidence | Chữ ký/issuer/subject, transparency/roots theo policy | Không tin một JSON `verified=true` tự khai |
| Quality gates | Scan/SBOM, secrets and policy checks for D | Chữ ký không tự sinh CVE-free claim |

### 8.3. SBOM đã ký chưa chắc đúng hoặc đầy đủ

SPDX/CycloneDX BOM có thể chứa package names, versions, PURLs và dependency graph. Nếu được ký, signature chứng minh **tài liệu BOM chưa bị sửa sau khi ký** theo scheme, nhưng không chứng minh scanner phát hiện mọi vendored/native component. Nếu BOM thuộc image digest D1 mà triển khai D2, nó **không tự áp vào D2**. Khi tính risk, cần gắn **SBOM subject + scan engine/DB timestamp + advisory state** tới cùng digest.

Một vulnerability scan cho D có thể báo 0 CVEs vì advisory DB lúc đó chưa biết lỗi, trong khi ngày sau có advisory mới. Signature/provenance vẫn có thể crypto-valid, nhưng release risk assessment phải **re-evaluate** theo threat intelligence mới. Không dùng chữ ký như lý do bỏ qua patch/rollback/IR.

### 8.4. Signing authority phải nằm sau release validation theo threat model

Một pipeline không nên ký production image trong PR job trước khi chạy policy checks. Chuỗi đề xuất:

1. **Untrusted build/test:** không có production registry signing credentials, không được cấp protected release OIDC identity.
2. **Review/approval:** protected branch/tag, codeowner/security review khi cần, dependency/source policy.
3. **Build final artefact:** pinned base/dependencies, isolated runner, immutable output digest, generated SBOM/provenance.
4. **Scan/tests:** vulnerability policies, secret scanning, licensing, image config checks, functional/integration tests.
5. **Release signing:** job identity được quyền ký **đúng D**, chữ ký/attestation gắn cùng subject.
6. **Independent verification:** consumer đọc roots/policy đã biết và verify signature, provenance, quality gates không phụ thuộc một `success` flag do producer gửi.
7. **Deployment admission/runtime verification:** cho phép image D, kiểm Pod imageIDs/nodes/platforms; theo dõi advisory/compromise về sau.

Thực tế một số hệ thống ký **trước** hoặc **song song** với scan để tạo audit chain; điều quan trọng là **release promotion** không được coi chữ ký là approval khi quality gates chưa đạt. Có thể có chữ ký mang ý nghĩa “được build bởi CI” nhưng khác chữ ký/attestation “được chấp thuận để release” — phải phân biệt predicate/identity và tránh consumer tin sai mục đích.

### 8.5. Registry signing không chứng minh source branch là sạch

Ngay cả khi `--certificate-identity` khớp `release.yml@refs/heads/main`, workflow có thể vừa build **commit chưa được review** nếu branch protection bị vô hiệu, credentials quá rộng hoặc runner bị compromise. Verification giải quyết **identity/cryptographic binding**, còn source integrity cần kiểm CI config, SCM audit, protected refs, approvals và provenance. Một tổ chức có thể yêu cầu **hai bên độc lập**: publisher sign build và independent policy verifier sign release approval, nhưng phải tách keys/permissions thực sự.

### 8.6. Định nghĩa trạng thái kiểm chứng không nhập nhằng

| Trạng thái | Ý nghĩa | Hành động release |
| --- | --- | --- |
| `DIGEST_RESOLVED` | Biết manifest/index digest của image | Chưa đủ để deploy trusted image |
| `SIGNATURE_CRYPTO_VALID` | Signature đúng với một key/cert đang được kiểm | Chưa đủ nếu key/identity không trong allowlist |
| `PUBLISHER_TRUST_VERIFIED` | Signer được policy cho phép cho đúng subject/repo | Cần kiểm provenance/quality gates riêng |
| `PROVENANCE_VERIFIED` | Build evidence có signer/subject/schema hợp lệ, nguồn phù hợp | Cần scan/SBOM/approval nếu policy yêu cầu |
| `RELEASE_APPROVED` | Tất cả required checks đạt với cùng D | Có thể promote/deploy theo approval |
| `DEPLOYED_DIGEST_VERIFIED` | Pod runtime thực sự dùng approved D/platform | Theo dõi drift/advisories, không coi trust vĩnh viễn |
| `VERIFICATION_INCONCLUSIVE` | Thiếu registry signature, root, timestamp, network hoặc verifier lỗi | Fail closed/hold review theo policy, không ghi PASS |
| `DENIED` | Subject mismatch, unauthorized signer, revoked key, wrong policy/critical gate fail | Chặn và điều tra, không tự vô hiệu controls |

## 9. Threat modeling: hệ thống xác thực image có thể bị vượt qua thế nào?

### 9.1. Tấn công có thể nhắm cả signer, verifier và kênh phân phối trust

Xác thực image thường được nhìn là bước `cosign verify image` trước deploy. Nhưng attack surface gồm **key lifecycle, OIDC issuer, SCM refs, CI permissions, registry metadata, signer availability, verifier policy, admission controller và node/kubelet execution path**. Một actor có thể tấn công **quyết định được phép** mà không cần phá SHA-256 hoặc thuật toán signature.

| ID | Actor/T0 giả định | Đường tác động | Hậu quả có thể | Kiểm soát ưu tiên |
| --- | --- | --- | --- | --- |
| `T-IMG-01` | Actor có registry tag write | Repoint `stable` từ D1 sang D2 | Pod pull image khác so với bản được kiểm | Digest pin + verify signer/subject, registry audit |
| `T-IMG-02` | Actor có registry referrer write/delete | Gắn signature giả, xóa chữ ký thật hoặc thay SBOM link | Verify sai nếu trust rộng; verification unavailable | Verify signatures/identity, artifact ACLs, retention |
| `T-IMG-03` | Attacker có private signing key | Ký image độc hại với key bị lấy | Chữ ký crypto-valid nhưng unauthorized activity | HSM/KMS, least privilege, rotation/revocation, log monitor |
| `T-IMG-04` | Contributor được chạy untrusted PR job | PR workflow lấy release OIDC token hoặc write registry | Artefact PR được ký như production | Isolate untrusted jobs, protected env/ref, OIDC scopes |
| `T-IMG-05` | Attacker kiểm CI/source build | Build malicious image rồi ký bằng trusted workflow | Signature và issuer đều đúng nhưng content độc hại | Provenance, source approvals, runner isolation, SCA/secret gates |
| `T-IMG-06` | Config editor có quyền sửa policy | Đổi `identity-regexp=.*` hoặc Notation `skip`/wildcard | Bất kỳ trusted-CA signer hoặc signer giả được chấp nhận | Protected policy repo, codeowners, unit tests, policy attestations |
| `T-IMG-07` | Attacker có khả năng tráo trusted root files | Thay cert/public key trong verifier | Verify image do key attacker ký | Authenticated root distribution, pin/rotation review |
| `T-IMG-08` | Registry mirror/operator | Chuyển manifest D thành D2 nhưng giữ trust result của D | Subject mismatch/replay, package differences | Verify destination digest, provenance mapping, re-sign if needed |
| `T-IMG-09` | Release approver nhầm platform | Ký index nhưng consumer chỉ kiểm leaf/hoặc ngược lại | arm64 image chưa scan được chạy | Platform-aware signing/scan/policy and Pod mapping |
| `T-IMG-10` | Attacker thay deploy manifest | Bỏ digest, dùng tag mutable hoặc image mirror khác | Unapproved artifact được chạy | Admission/policy deny tags và verify resolved image |
| `T-IMG-11` | Registry/log service unavailable | Verifier timeout, pipeline `|| true` | Fail-open, chạy image không xác thực | Fail closed, retry/backoff, cached trusted evidence có expiry |
| `T-IMG-12` | Keyless issuer/SCM ownership bị chuyển | Repo/workflow identity chuyển chủ | Cert vẫn có dạng identity cũ nhưng không còn authorized | Ownership governance, trusted identities review, expiration |
| `T-IMG-13` | Third-party có công cụ verify key khác | Cấp một public key tự tạo và signature hợp lệ | “Green verified” nhưng publisher không được phê duyệt | Independent trust store/identity rules |
| `T-IMG-14` | Actor có quyền sửa artefact policy outcome | Đưa JSON `verified=true` mà không verify thật | Admission tin một claim do producer tự khai | Independent verifier, cryptographic policy result + audit |
| `T-IMG-15` | Người vận hành tin signature là code quality | Bỏ scan/SBOM/secret check và ký mọi build | Signed vulnerable/secret-containing image | Separate quality gates tied to same subject D |

**Không tự suy rằng những kịch bản này đã xảy ra.** Một signature missing có thể do registry GC hoặc client version, không phải tampering; một image với SHA-256 khác có thể do rebuild hợp pháp. Cần ghi **điều kiện, bằng chứng và owner** trước khi kết luận security incident.

### 9.2. Rủi ro theo tài sản và quyền ban đầu

| Tài sản | Principal nào thường có thể tác động? | Hậu quả nếu bị chiếm |
| --- | --- | --- |
| Private signing key/KMS signing permission | Release job, signing service, HSM/KMS admins | Ký image không được phép, khó phân biệt với signer hợp lệ |
| OIDC token minting privilege | CI job/protected workflow identity | Đánh cắp/đại diện release identity trong TTL token |
| OCI registry repository | Push/pull/delete/retag roles | Mutable tags, signature/SBOM removal, pull availability |
| Trust roots/public key store | Security/platform policy admins | Thay nguồn tin cậy, cho phép key/cert không hợp lệ |
| Signer identity policy | Release/security governance | Mở rộng người được ký hoặc scope branch/repo |
| CI source/workflow definitions | Repo maintainers, compromised accounts | Build và sign artefacts từ nguồn độc hại |
| Admission controller/config | Cluster administrators, policy service | Fail-open hoặc không verify new Pods |
| Kubernetes deployment | Release bot, app team với quyền patch | Pod dùng image digest khác đã approve |
| Image SBOM/provenance/scan results | Scanner/artefact publisher | Khai sai quality status dù signature hợp lệ |

### 9.3. Hai attack chains thường bị đánh giá thấp

**Chain A — signed but not authorized:** attacker tạo image, tự ký, đẩy lên registry mà tổ chức có thể pull. Verifier dùng **bất kỳ certificate chain hợp lệ từ public CA/OIDC issuer** và wildcard identity → signature PASS. Consumer không kiểm allowed workflow/repository → unapproved image có thể được deploy. **Nguyên nhân** không phải SHA-256 yếu, mà trust policy quá rộng.

**Chain B — authorized signer, malicious build:** một tài khoản có quyền sửa protected workflow/source bị compromise, chạy trusted release CI, lấy certificate đúng expected identity và sign malicious D. Verifier PASS cả chữ ký lẫn signer allowlist. Nếu policy không yêu cầu source approval/provenance/scan, image độc hại được triển khai. **Khắc phục** cần CI/SCM governance và independent release gates, không chỉ thêm một chữ ký nữa dùng cùng principal.

### 9.4. Đánh giá residual risk sau các controls

Đối với mỗi kịch bản, ghi **likelihood/impact hoặc risk tier theo policy tổ chức**, conditions, kiểm soát đã enforce, test evidence, residual risk/confidence và action owner. Ví dụ keyless ký qua protected branch giảm nguy cơ **private key lưu lâu dài** nhưng không loại nguy cơ **OIDC identity misuse**; registry ACL giúp hạn tampering nhưng không ngăn image trusted CI tự build chứa CVE. Không cho `LOW` chỉ vì có chữ “signed”.

### 9.5. Không coi supply-chain trust là bảo đảm runtime

Image đã ký, đúng digest, đúng publisher và SBOM scan PASS vẫn có thể chạy Pod với `privileged: true`, `hostPath: /`, secret quá quyền, `hostNetwork`, không có seccomp hoặc network policy. Ngược lại hardening Kubernetes rất tốt **không thay** image publisher verification: attacker có thể đưa code RCE chạy trong quyền app. Các lớp cần được quản trị độc lập và gắn lại bằng **actual imageID** của workload.

## 10. Lab A — phân biệt hash file, image config ID và OCI digest

### 10.1. Phạm vi lab và đầu ra mong đợi

Lab này dùng **một image public/lab được phép pull**, Docker và công cụ đọc registry (`docker buildx imagetools`, `crane` hoặc `skopeo` nếu đã cài). **Không cần quyền push, không tạo signature hoặc root credentials**. Dùng `alpine:3.21` chỉ để luyện cú pháp và **không hứa tag sẽ luôn trỏ cùng digest**. Nếu release policy yêu cầu immutable target, trước tiên resolve tag trong controlled environment rồi ghi digest/architecture.

**Học viên cần trả lời:**

- `docker image inspect .Id` trả loại digest nào?
- `docker buildx imagetools inspect` trả index digest hay manifest digest? Nếu index có những platform nào?
- Tại sao digest có thể khác sau khi copy/chuyển format nhưng nội dung chạy tưởng tương tự?
- Nếu checksum file `artifact.txt` đổi, điều đó có chứng minh image OCI đổi không?

### 10.2. Kiểm tra tag và image ID tại local Docker

```bash
# READ/LOCAL LAB; không chạy vào Docker daemon production nếu chưa được phép.
IMAGE_TAG='docker.io/library/alpine:3.21'
docker pull "$IMAGE_TAG"

docker image inspect "$IMAGE_TAG" \
  --format 'LocalImageID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}'

# RepoDigests nếu engine có ghi nhận; đừng chọn index [0] mù quáng.
docker image inspect "$IMAGE_TAG" \
  --format '{{json .RepoDigests}}'
```

`.Id` thường là **image config digest**, còn `.RepoDigests` có thể chứa một hoặc nhiều registry references dạng `repo@sha256:...` tùy engine/tag/manifest resolution. **Đừng suy `.RepoDigests[0]` chắc là leaf manifest của đúng platform** khi có multiarch; kiểm media type và manifest records qua registry tool. Lệnh trên có thể cần Docker socket quyền cao; CI nên ưu tiên `crane`/OCI registry APIs khi chỉ cần read, tránh cấp rootful Docker daemon cho PR jobs.

### 10.3. Xem OCI index/platform descriptors bằng registry tool

```bash
# Chỉ cần READ registry; docker buildx plugin phải có sẵn.
docker buildx imagetools inspect "$IMAGE_TAG"

# In JSON thô để xem mediaType và manifests[].platform khi có index.
docker buildx imagetools inspect --raw "$IMAGE_TAG" \
  | jq '{mediaType, schemaVersion, manifests:
         [(.manifests // [])[] | {digest, mediaType, platform}]}'
```

Nếu root JSON là một **single image manifest**, nó có `config` và `layers` thay vì `manifests`; biểu thức trên sẽ tạo mảng manifests rỗng **không có nghĩa image không có layers**. Chọn parser theo `mediaType` và `schemaVersion`. Một multiarch index còn có thể chứa **non-platform descriptors** như attestations hoặc unknown/unknown entries tùy builder; không coi mọi descriptor trong index là một runnable `linux/amd64` image.

### 10.4. So config và layers của manifest cụ thể

Với `crane` đã được cài và **một leaf manifest digest thực**, có thể đọc registry manifest JSON:

```bash
# LEAF_REF phải do bước inspect xác minh, ví dụ repo@sha256:<leaf-digest>.
crane manifest "$LEAF_REF" \
  | jq '{mediaType, config: {mediaType: .config.mediaType,
                            digest: .config.digest, size: .config.size},
         layers: [(.layers // [])[] | {digest, mediaType, size}]}'
```

`crane manifest` trả **bytes JSON** của leaf manifest để inspect; digest SHA-256 của chính manifest bytes có thể được tính từ nguồn **không làm biến đổi serialization**, trong khi `jq` render lại JSON có thể làm bytes thay đổi. **Không tính digest của output đã pretty-print bằng `jq` rồi so với registry manifest digest**. Muốn đối chiếu hash thực, lấy manifest raw bytes không biến đổi, xác nhận content-type/media type và dùng `sha256sum` trên **đúng bytes**; registry client có thể cung cấp digest từ header hoặc descriptor. Dữ liệu `layers[].digest` thường là compressed blob digest, khác config `rootfs.diff_ids` của uncompressed layers.

### 10.5. Test âm với mutable tag

Trong **registry test do team sở hữu**, có thể tạo hai image D1/D2 bằng các build hợp lệ và cho cùng tag `:candidate` lần lượt trỏ đến chúng. Không làm trên public/prod registry. Ghi:

| Bước | Thao tác lab | Expected |
| --- | --- | --- |
| `A1` | Resolve `:candidate` ban đầu → D1 | Có một digest D1 và media type/platform |
| `A2` | Rebuild và retag `:candidate` tới D2 | Tag nay trỏ D2, D1 không tự bị sửa |
| `A3` | Pull by `@sha256:D1` | Khớp D1 hoặc lỗi nếu registry không còn D1, **không tự lấy D2** |
| `A4` | Pull by `:candidate` sau retag | Có thể lấy D2, dù tên tag không đổi |
| `A5` | Verify signature D1 nếu có | Không tự áp chữ ký D1 cho D2 |

Đánh giá: **tag mang ý nghĩa quy ước release nhưng không phải content identity**. Registry có thể cấu hình tag immutability để giảm nguy cơ repoint, nhưng vẫn cần **digest pin + signer verification** vì một tag “immutable” cũng chưa xác định đúng publisher khi lần đầu được tạo.

### 10.6. Worksheet kết quả Lab A

```yaml
# LAB WORKSHEET, không phải JSON/OCI schema.
image_tag: docker.io/library/alpine:3.21
observed_at: NOT_RUN
registry_media_type: NOT_VERIFIED
index_digest: NOT_VERIFIED
platforms: []
chosen_platform: linux/amd64
platform_manifest_digest: NOT_VERIFIED
local_image_id: NOT_VERIFIED
config_digest: NOT_VERIFIED
layer_digest_sample: NOT_VERIFIED
layer_diffid_sample: NOT_VERIFIED
tag_mutability_test: NOT_RUN
expected_vs_observed_digests: NOT_CHECKED
conclusion: INCONCLUSIVE
```

Tất cả `NOT_VERIFIED` phải được điền bằng **output thật từ tool/version**. Nếu không có registry access hoặc image đã bị xóa, không tạo giá trị `sha256:000...` để “đủ form”; ghi rõ blocker của lab.

## 11. Lab B — chữ ký số khác checksum ngay cả khi cùng một file

### 11.1. Mục tiêu, giả định và vùng an toàn

Thực hành dưới đây **không cần registry**, chỉ dùng OpenSSL và file văn bản giả, nhằm chứng minh ba kết quả khác nhau:

1. Hash thay đổi khi bytes của file thay đổi.
2. Signature bị từ chối nếu payload bị sửa hoặc public key không tương ứng.
3. Signature hợp lệ với test key **không chứng minh** test key là production publisher.

Mọi file/khóa sinh trong **thư mục lab riêng** chỉ là ví dụ giáo dục; **không thực hiện trong source repo sản phẩm, không chia sẻ private key, không áp dụng key này cho image release**. Các command dùng Bash/Linux và OpenSSL có hỗ trợ thuật toán RSA. Người học phải quản lý cleanup tại lab theo quy định; tài liệu không tự chạy lệnh.

### 11.2. Sinh ephemeral keypair và ký dữ liệu thử

```bash
# CHỈ CHẠY TRONG MỘT THƯ MỤC LAB MỚI, KHÔNG CÓ SECRETS.
# Chế độ này hạn quyền các file được tạo bởi shell.
umask 077

printf 'invoice-api release candidate, benign lab only\n' > lab-payload.txt

# RSA key test (private key KHÔNG mã hóa để đơn giản hóa demo).
# Bảo vệ local private key; KHÔNG dùng sản xuất.
openssl genpkey -algorithm RSA \
  -pkeyopt rsa_keygen_bits:3072 \
  -out lab-private.pem

openssl pkey -in lab-private.pem -pubout -out lab-public.pem

# Hash tính từ payload bytes; không cần biết bất kỳ key nào.
sha256sum lab-payload.txt

# Chữ ký cần private key. Mẫu dùng RSA với SHA-256.
openssl dgst -sha256 -sign lab-private.pem \
  -out lab-payload.sig lab-payload.txt

# Verify bằng public key tương ứng.
openssl dgst -sha256 -verify lab-public.pem \
  -signature lab-payload.sig lab-payload.txt
```

Kỳ vọng `Verified OK` với payload và public key đúng. Nhưng **bất kỳ ai** cũng có thể tạo cặp key khác và tạo chữ ký của chính họ; verification với public key đó cũng PASS. Nếu production trust store **không chứa/lập policy cho key lab này**, chữ ký lab phải bị **DENY** khi đánh giá publisher authority.

### 11.3. Test âm: thay đổi file sau ký

```bash
# Chỉ làm trên lab-payload.txt; backup sample trước nếu cần.
printf 'invoice-api release candidate, now changed\n' > lab-payload.txt

# Chữ ký cũ phải thất bại vì bytes thông điệp đã thay.
openssl dgst -sha256 -verify lab-public.pem \
  -signature lab-payload.sig lab-payload.txt
```

Kỳ vọng `Verification failure`/exit code khác 0. Nếu tool vẫn PASS, phải xem **file và key paths** có thực sự là những object đang được verify không, có cache/mock output nào không. **Chữ ký chỉ bảo vệ payload nó ký**; nếu bạn vô tình ký một file khác với file đang phát hành, crypto vẫn đúng nhưng subject selection sai.

### 11.4. Test âm: public key của signer khác

```bash
# Vẫn chỉ trong lab: sinh một keypair ĐỘC LẬP.
openssl genpkey -algorithm RSA \
  -pkeyopt rsa_keygen_bits:3072 \
  -out other-private.pem
openssl pkey -in other-private.pem -pubout -out other-public.pem

# Với bản payload gốc đã khôi phục, kiểm bằng key khác phải FAIL.
# Nếu payload chưa khôi phục, cũng FAIL nhưng không phân lập được nguyên nhân.
openssl dgst -sha256 -verify other-public.pem \
  -signature lab-payload.sig lab-payload.txt
```

Muốn phân biệt **wrong key** với **modified payload**, khôi phục đúng bytes gốc ở bước trước (ví dụ `printf 'invoice-api release candidate, benign lab only\n' > lab-payload.txt`); test lại bằng `lab-public.pem` phải PASS rồi bằng `other-public.pem` FAIL. **Đây là negative test về mật mã**, chưa có PKI/CA/trust-policy. Đừng nhầm `other-public.pem` với một production trust root có authority thực.

### 11.5. Bài học từ test: “đúng khóa” vẫn chưa đủ

Giả sử một pipeline ký bằng `lab-private.pem`, sau đó **tự gửi kèm** `lab-public.pem` từ cùng untrusted CI job cho verifier. Verifier có thể báo `Verified OK` nhưng attacker có thể làm y hệt. Để ra quyết định **publisher trusted**, cần đảm bảo **public key fingerprint/CA root** đã được cài từ kênh tin cậy trước, signer được phép cho repository/subject và release process không bị chiếm. Signature/key verification trong lab chỉ dạy cơ chế, không tạo quyền phát hành tự động.

### 11.6. Worksheet Lab B

| Test | Expected | Observed |
| --- | --- | --- |
| Hash payload gốc | Giá trị SHA-256 hợp cú pháp | `NOT_RUN` |
| Signature gốc + correct public key | `PASS` | `NOT_RUN` |
| Signature gốc + modified payload | `FAIL` | `NOT_RUN` |
| Signature gốc + unrelated public key | `FAIL` | `NOT_RUN` |
| Key test có trong production trust store? | **NO**, không có authority | `NOT_VERIFIED` |
| Release được phép tin key test? | **DENY** trừ lab policy tự thiết lập | `NOT_EVALUATED` |

## 12. Lab C — xác minh image Cosign bằng exact issuer và identity

### 12.1. Điều kiện để bài lab có kết quả thật

Lab cần **một image trong registry do nhóm sở hữu/được phép sign**, một digest có thật, công cụ Cosign pin version, nguồn signing key/certificate hoặc OIDC identity **được phê duyệt**, và quyền **read OCI referrers** ở phía verifier. Có thể làm hai biến thể:

- **Keypair lab:** `cosign generate-key-pair`, sign image lab bằng `cosign.key`, verifier trust **public key fingerprint được trao out-of-band**.
- **Keyless trusted CI:** sign image từ một release workflow được phép dùng OIDC và registry write, verify exact certificate identity/issuer. **Không kích hoạt signing trên production registry như bài tập cá nhân.**

Nếu không có OIDC hoặc quyền ghi signature, thực hành **verification-only** với một image đã ký hợp pháp và expected identity được publisher công bố/trust policy được cấp; không tự gắn false signature. Các giá trị `registry.example.com` và `sha256:REPLACE...` dưới đây là **placeholders**, không phải target có thể chạy trực tiếp.

### 12.2. Preflight bằng digest và toolchain version

```bash
# Chỉ là scaffold, phải thay biến bằng OCI digest THẬT từ CI/registry.
cosign version

# Prefer read-only OCI registry inspect trước sign/verify.
docker buildx imagetools inspect "$IMAGE_REF"

# Truy vấn signatures/attestations liên quan D theo khả năng Cosign/registry.
cosign tree "$IMAGE_REF"
```

`cosign tree` **liệt kê**, không thay `cosign verify`. Nếu Cosign không thấy chữ ký, có thể do image chưa ký, registry/referrers thiếu hoặc auth/CLI compatibility; không lập tức quy cho tampering. Kiểm `cosign version`, registry support/permissions và kiểu signature được sản xuất. Nếu digest resolve sai media type hoặc platform, quay lại Lab A.

### 12.3. Ký bằng test key và kiểm bằng public key đã trusted

Trong registry lab có signing write permission:

```bash
# Chỉ trong lab có TEST private key và IMAGE_REF đúng image digest.
cosign sign --key cosign.key "$IMAGE_REF"

# Verifier nhận cosign.pub từ kênh được phê duyệt, KHÔNG từ actor lạ.
cosign verify --key cosign.pub "$IMAGE_REF"
```

Với image D2 khác D1, **signature D1 không mặc nhiên verify D2**; kiểm subject digest trong output khi có. Một chữ ký từ key lab được verify với `cosign.pub` **có thể hợp lệ** nhưng production policy vẫn **DENY** nếu key đó không được ghi vào trusted publisher allowlist. **Không tải/ghi private key production vào repo hoặc CI logs**.

### 12.4. Kiểm keyless identity từ release workflow

Đối với image do trusted CI keyless sign, verify với chính xác issuer và subject:

```bash
# Chỉ check identity giả định đã được policy cho phép.
cosign verify "$IMAGE_REF" \
  --certificate-identity='https://github.com/acme-lab/invoice-api/.github/workflows/release.yml@refs/heads/main' \
  --certificate-oidc-issuer='https://token.actions.githubusercontent.com'
```

Nếu lệnh này trả lỗi, có thể là **không có keyless signature, sai signer identity, issuer, trust root/log proof, network, registry support hoặc subject digest**. Không tự gỡ các flags identity để ép lệnh PASS; thay vào đó tìm evidence từ release CI/issuer và verifier logs. Với source branch policy, cần bổ sung kiểm provenance/approvals, không chỉ certificate subject string.

### 12.5. Test âm: issuer hoặc workflow khác

```bash
# Kỳ vọng DENY khi signer identity thực tế chỉ có release.yml@main.
cosign verify "$IMAGE_REF" \
  --certificate-identity='https://github.com/acme-lab/invoice-api/.github/workflows/debug.yml@refs/heads/feature' \
  --certificate-oidc-issuer='https://token.actions.githubusercontent.com'

# Kỳ vọng DENY khi issuer khác expected.
cosign verify "$IMAGE_REF" \
  --certificate-identity='https://github.com/acme-lab/invoice-api/.github/workflows/release.yml@refs/heads/main' \
  --certificate-oidc-issuer='https://issuer.example.invalid'
```

**Điều kiện thực nghiệm:** Nếu image cũng có chữ ký từ identity `debug.yml` (được chủ động ký trong lab) thì verify có thể PASS với identity đó. Điều đó không làm security policy sai — **policy phải loại identity debug** cho production; test phải dùng **known fixture/known signing identities**. Chỉ đánh dấu negative test `PASS` khi đã chứng minh expected signer set và verifier thực sự kiểm issuer/subject.

### 12.6. Test âm: image digest khác và repo scope khác

Trong **registry lab**, build D1 và D2 với bytes khác, chỉ ký D1. Verify D2 bằng cùng public key/identity phải bị từ chối nếu không có chữ ký hợp lệ khác cho D2. Với cùng bytes D nhưng được mirror sang repo mới, digest có thể còn giữ D; **publisher policy về repository path** có thể từ chối repo đích cho dù cryptographic verification vẫn pass tùy signature format. Cần phân tách:

```text
Case 1: D1 signed, D2 unsigned  -> cryptographic/subject mismatch -> DENY
Case 2: D signed in repo A; copied to repo B -> check signature discoverability
        + repository identity policy + signed payload claims
Case 3: D signed by authorized key but repo outside allowed scope
        -> signature may be valid; publisher policy must DENY
```

**Không biến test mismatch thành ký cả D1 và D2 rồi mong D2 fail.** Nếu D2 cũng có chữ ký hợp lệ từ expected signer, verifier **đúng là có thể PASS**, và trust policy/quality gates cần đánh giá riêng. Ràng buộc repository/environment đôi khi nằm ở policy engine chứ không được Cosign `--key` tự kiểm ở mọi phiên bản/format.

### 12.7. Kết quả lab phải lưu evidence đủ phân biệt lỗi

| Test ID | Expected | Bằng chứng bắt buộc |
| --- | --- | --- |
| `COS-01` | Signed D + expected signer/key → PASS | Image digest, Cosign version, verified subject/issuer/key fingerprint |
| `COS-02` | Unsigned D2 → DENY | D2 manifest, no valid signature, verifier exit/log |
| `COS-03` | Wrong expected OIDC identity → DENY | Certificate identity thật, policy identity giả, verifier reason |
| `COS-04` | Wrong issuer → DENY | Issuer thật, issuer giả, trusted root và log material |
| `COS-05` | Valid signature but unauthorized repo → policy DENY | Independent repo-scope policy evaluation |
| `COS-06` | Missing registry/signature → INCONCLUSIVE/DENY | Registry status, retry/timeout, no fail-open |
| `COS-07` | Signed D nhưng SBOM/provenance của E → quality gate DENY | Attestation subject mismatch và release gate evidence |

Không đặt `PASS` chỉ vì command exit 0 nếu target image/tag chưa pin digest, identity regex đang wildcard hoặc job vẫn cho deploy khi check fail. Mỗi test cần **expected, observed, exact D, signer/issuer, verifier version, trust-policy revision, timestamp và owner**.

## 13. Lab D — Notation: khác nhau giữa `ls`, chữ ký hợp lệ và trust policy

### 13.1. Điều kiện, mục tiêu và quy tắc tránh tác động production

Lab này dành cho **registry/namespace kiểm thử** do team sở hữu, đã cài Notation và có image digest có thật. Dùng X.509 certificate **test** để học trust store, không import test CA vào hệ production. Mục tiêu: **cùng một image, `notation ls` có thể thấy signature nhưng `notation verify` phải từ chối nếu policy không cho signer/trust root/identity**.

Trước khi làm, người học phải biết:

- `IMAGE_REF=registry.example.com/security-lab/invoice-api@sha256:<real-digest>` là **image được push lên registry lab**, không phải placeholder.
- Notation có signing key test hoặc KMS plugin được lab cho phép; **không mượn production KMS signing permission**.
- Trust store và trust policy của verifier lab **được cấu hình riêng**, không ghi đè config production.
- Chữ ký Notation dùng **scheme riêng**, không phải một Cosign signature tự động được `notation verify` hiểu.

### 13.2. Sign/ls và giới hạn của lệnh liệt kê

```bash
# CHỈ DÀNH CHO REGISTRY LAB với test image đã được push.
notation version
notation cert generate-test --default 'lab-image-publisher'
notation key ls
notation cert ls

# Sign với lab key; lệnh có thao tác ghi signature vào registry LAB.
notation sign "$IMAGE_REF"

# Liệt kê artefacts chữ ký cho subject digest.
notation ls "$IMAGE_REF"
```

`notation ls` trả về chữ ký/OCI referrer **nếu có**, không kiểm root CA hoặc trusted identity theo policy. Nếu không thấy signature, có thể là chưa sign, sai subject digest, registry không hỗ trợ referrers, thiếu quyền đọc hoặc client version không tương thích; **không tự suy** image đã bị sửa. Nếu thấy nhiều signatures, consumer nên xác định policy yêu cầu **ít nhất một signer tin cậy** hay **tập signer/threshold** nào, theo khả năng tool/policy engine; đừng chấp nhận “có bất kỳ chữ ký nào” mà không xem signer.

### 13.3. Policy với registry scope hẹp và signer identity xác định

Notary Project Trust Policy có các trường `version`, `trustPolicies`, `registryScopes`, `signatureVerification.level`, `trustStores`, `trustedIdentities`. Ví dụ **schema JSON** để đặt trong file `trustpolicy.json` của **lab**:

```json
{
  "version": "1.0",
  "trustPolicies": [
    {
      "name": "invoice-parser-lab",
      "registryScopes": [
        "registry.example.com/security-lab/invoice-api"
      ],
      "signatureVerification": {
        "level": "strict"
      },
      "trustStores": [
        "ca:lab-image-publisher"
      ],
      "trustedIdentities": [
        "x509.subject: C=US, O=Example-Lab, OU=Release, CN=InvoiceBuilder"
      ]
    }
  ]
}
```

**Chú thích:** Đây là **fixture**; certificate từ `notation cert generate-test` sẽ có X.509 subject khác nếu không được cấu hình để khớp. Để positive test, lab phải **xác định signer identity thực tế** rồi cài trusted policy tương ứng. **Không sửa về wildcard `"*"` chỉ để PASS**; nếu dùng wildcard trong quickstart thì chỉ dùng trong môi trường cách ly và ghi clearly it is an intentionally weak policy. Production dùng root store từ kênh được duyệt và identities trong allowlist có review.

### 13.4. Verify theo policy đã import

```bash
# Thao tác policy local chỉ trong lab, trước khi verify.
notation policy import ./trustpolicy.json
notation policy show

# Crypto + chain + trusted identity theo policy đã cấu hình.
notation verify "$IMAGE_REF"
```

Nếu `notation verify` báo **no applicable trust policy** hoặc identity mismatch, **đó là DENY mong đợi** khi repository/subject/signer không thuộc rule. Nhiệm vụ của học viên là giải thích **tại sao** và xin trusted policy phù hợp, không chuyển `signatureVerification.level` từ `strict` sang `skip` hoặc mở `registryScopes` ra toàn registry. Cách xử lý lỗi cần dựa trên `notation version`, policy import, root certificate, signer certificate và image digest.

### 13.5. Negative tests không tạo lỗ hổng thật

| Test ID | Điều kiện chuẩn bị ở lab | Expected | Nếu PASS trái kỳ vọng |
| --- | --- | --- | --- |
| `NOT-01` | Sign image D bằng test key, trust policy đúng cert subject | `notation verify D` PASS | N/A; lưu evidence rõ |
| `NOT-02` | Signature D tồn tại nhưng policy chỉ tin subject khác | Verify DENY | Trust policy wildcard/rules chưa áp đúng |
| `NOT-03` | Signature D tồn tại nhưng trust store không chứa root issuer | Verify DENY | Tool có trust root khác theo policy hoặc test chọn sai profile |
| `NOT-04` | Repo E không nằm trong `registryScopes` | Policy DENY/no applicable trust policy | Fallback policy khác đang cho phép rộng |
| `NOT-05` | Image D2 chưa ký nhưng D1 đã ký | Verify D2 DENY | D2 cũng có signer hợp lệ hoặc mapping target nhầm |
| `NOT-06` | `notation ls` nhìn thấy signature từ untrusted key | Listing có thể PASS; verify DENY | Đã nhầm listing/discovery với verification |
| `NOT-07` | Trust policy `skip`/audit (negative fixture) | Security policy review **DENY config** | Chấp nhận tool chạy nhưng chưa enforce |
| `NOT-08` | Registry referrers không được mirror | Signature discovery fail hoặc verify DENY/INCONCLUSIVE | Không gọi đây là image content tampered nếu digest vẫn D |

Không cần cố cài một CA giả vào production để kiểm âm. Hãy dùng **isolated verifier config và registry lab**, hai test issuers/keys khác nhau và chứng cứ rõ cho subject D. Nếu test thực tế không được chạy, báo `NOT_RUN`; không tạo output/ảnh minh họa giả làm bằng chứng.

### 13.6. `strict`, `permissive`, `audit`, `skip` là quyết định bảo mật

Trust policy Notation có nhiều verification levels phục vụ use cases khác nhau. Một môi trường học tập có thể thử `audit` để quan sát issues; **không xem audit-only như enforcement**. `skip` có ý nghĩa **không bắt kiểm tra như strict** cho scope tương ứng và thường nguy hiểm nếu áp rộng vào production. Nếu cần exception cho một repo/artifact legacy, phải có **approver, scope rất hẹp, ngày hết hạn, loại dữ liệu được chấp nhận và compensating controls**; không dùng global `*` và `skip` vô thời hạn.

### 13.7. Worksheet Lab D

```yaml
# Lab worksheet, not a Notation trustpolicy.
tool: notation
tool_version: NOT_VERIFIED
registry: registry.example.com
repository: security-lab/invoice-api
image_manifest_digest: NOT_VERIFIED
platform: linux/amd64
signed_by: LAB_TEST_CERT_ONLY
test_trust_store_name: lab-image-publisher
observed_certificate_subject: NOT_VERIFIED
registry_scope_match: NOT_TESTED
trust_policy_level: strict
signature_discovered: NOT_TESTED
signature_cryptographically_valid: NOT_TESTED
publisher_identity_allowed: NOT_TESTED
negative_subject_mismatch: NOT_RUN
negative_root_mismatch: NOT_RUN
negative_repo_scope: NOT_RUN
decision: INCONCLUSIVE
```

Không dùng bản worksheet này như production evidence; key/certificate self-signed trong lab **không được tự động tin cậy ngoài lab**. Một kết quả `notation verify PASS` chỉ có giá trị khi policy đúng và quá trình verify thực sự chạy trên artefact D có thật.

## 14. CI/CD release gate: bắt buộc kiểm **identity + subject + policy**

### 14.1. Tách producer signing khỏi consumer verification

Một pipeline release có thể có các bước build, sign và push. Nhưng **quyết định cho deploy** cần một **verifier độc lập** đọc chữ ký/attestation và **policy từ nguồn được quản trị**, không đơn giản tin status `SIGNED=true` do release job tự gửi. Nguyên tắc **separation of duties** giảm nguy cơ một job bị chiếm vừa tạo artefact, vừa cấp phép artefact.

```mermaid
sequenceDiagram
    participant SRC as Protected repo/ref
    participant CI as Trusted builder/signing job
    participant REG as Registry
    participant PV as Independent policy verifier
    participant K8S as Cluster admission
    SRC->>CI: Approved commit/ref
    CI->>CI: Build, scan, SBOM and tests
    CI->>REG: Push image D
    CI->>REG: Sign/attest D with authorized identity
    PV->>REG: Resolve and fetch D + signatures/evidence
    PV->>PV: Check crypto, issuer/key, repo, source, scan, policy
    PV-->>K8S: Auditable ALLOW(D) or DENY(D)
    K8S->>K8S: Deploy only approved digest/platform
```

### 14.2. Policy contract dạng máy đọc được (không thuộc một vendor cụ thể)

```yaml
# Ví dụ thiết kế, KHÔNG phải policy YAML của Kyverno/Gatekeeper/OPA.
policy_id: image-publisher-prod-v1
subject:
  repository: registry.example.com/finance/invoice-api
  require_digest_pin: true
  allow_mutable_tag_without_digest: false
  require_manifest_platform_mapping: true
signature:
  required: true
  accepted_schemes:
    - cosign-keyless
  trust_root: COMPANY_APPROVED_SIGSTORE_ROOT_SET
  expected_oidc_issuer: https://token.actions.githubusercontent.com
  expected_certificate_identity: https://github.com/acme-lab/invoice-api/.github/workflows/release.yml@refs/heads/main
  require_transparency_evidence: true
provenance:
  required: true
  allowed_builder_identity: APPROVED_RELEASE_BUILDER
  source_repository: https://github.com/acme-lab/invoice-api
  protected_ref: refs/heads/main
quality:
  require_sbom_same_subject: true
  require_scan_result_same_subject: true
  scanner_db_freshness_policy: ORG_DEFINED
failure_behavior:
  signature_missing: DENY
  untrusted_signer: DENY
  subject_mismatch: DENY
  registry_timeout: INCONCLUSIVE_DENY
  provenance_incomplete: DENY_OR_MANUAL_REVIEW
  policy_invalid: DENY
```

Hồ sơ này diễn đạt **yêu cầu nghiệp vụ**, không được apply thẳng bằng `kubectl` hoặc nói là Kyverno/OPA schema. Một policy engine thực tế có cấu trúc CRD/expressions khác nhau; dùng docs/tool version của hạ tầng để triển khai. `ORG_DEFINED` không thể mặc nhiên coi PASS; phải thay bằng ngưỡng được duyệt, nguồn DB và owner.

### 14.3. Ngưỡng fail-closed và phân loại lỗi rõ ràng

| Kết quả verify | Mức độ | CI/admission action |
| --- | --- | --- |
| Không tìm thấy signature được policy yêu cầu | `UNSIGNED_OR_MISSING_EVIDENCE` | **DENY**/chặn promotion, điều tra discovery |
| Signature bytes/signed payload không hợp lệ | `CRYPTO_INVALID` | **DENY** và điều tra tampering/incompatible scheme |
| Crypto PASS nhưng public key/cert không thuộc trust root | `UNTRUSTED_ROOT` | **DENY**, không tự import key từ image publisher |
| Root PASS nhưng OIDC subject/issuer sai | `UNAUTHORIZED_SIGNER` | **DENY**, audit workflow/release actors |
| Signer đúng nhưng image digest không khớp payload/subject | `SUBJECT_MISMATCH` | **DENY**, không gán signature từ D1 sang D2 |
| Signer và subject đúng nhưng provenance/scan không có | `QUALITY_EVIDENCE_MISSING` | **DENY/HOLD** theo release policy, không lấy signer làm bằng chứng chất lượng |
| Network/registry/log/root fetch unavailable | `VERIFICATION_INCONCLUSIVE` | **Fail closed** theo security-tier; retry có giới hạn và telemetry |
| Tất cả required checks đúng D/platform | `APPROVED_FOR_DEPLOY` | Deploy/truy xuất theo approved digest, monitor runtime |

Một exception cho dịch vụ khẩn cấp có thể cho phép bypass một số gate **chỉ theo quy trình có risk approver và expiry**, nhưng phải **được ghi nhận và giới hạn scope**. Không ghi `|| true` cho `cosign verify` hoặc `notation verify` trong release CI chỉ để tránh red build. CI cần lưu **verification stdout/stderr/exit, root/policy version, image digest và timestamp** trong artifact store có quyền hạn.

### 14.4. Pseudocode cho independent policy gate

```text
function decide(image_input, intended_environment, policy):
    target = resolve_to_oci_digest(image_input)
    if target.failed: return DENY("unresolvable target")
    if not expected_repo_and_platform(target, policy):
        return DENY("unexpected image/repository/platform")

    evidence = fetch_signatures_and_attestations(target.digest)
    if evidence.unavailable: return DENY("missing/unavailable evidence")

    trusted_signature = verify_signature_and_subject(
        target.digest, evidence, policy.trusted_roots,
        policy.signer_allowlist, policy.time_revocation_requirements)
    if not trusted_signature: return DENY("untrusted publisher")

    if not verify_provenance_subject_and_source(evidence, target, policy):
        return DENY("build provenance policy failed")
    if not verify_sbom_scan_approval_for_same_digest(evidence, target, policy):
        return DENY("quality evidence incomplete")

    record_decision_with_digest_policy_revision_and_signer()
    return APPROVE_EXACT_DIGEST(target.digest)
```

**Đây không phải code đã chạy hoặc implementation của một plugin**. Bản thực tế phải dùng **typed schema/versioned policy**, không parse JSON thiếu trường thành success; đồng thời phân biệt index digest/leaf digest, registry repository rename/mirror, signature formats và anti-replay theo scheme. Nên unit test với input đã biết signer/subject/branch và output rõ.

### 14.5. Tránh ký bằng OIDC của PR untrusted

Trong GitHub Actions, một job yêu cầu OIDC token thường dùng permission `id-token: write`. Không đặt permission này **và registry signing/push authority production** vào untrusted fork PR jobs; GitHub/CI permission semantics và protected environments phải được đánh giá cụ thể. Chỉ trusted release job theo protected ref mới ký artefact D sau khi passing gates, và **verify expected certificate identity** trong consumer. Một PR sửa được `release.yml` hoặc các reusable workflows có thể ảnh hưởng signer identity/inputs; protected branch/approval bắt buộc phải có hiệu lực thực sự.

### 14.6. Registry/verification cache không được che signer revocation

Để giảm latency, policy engine có thể cache verification result theo **digest + policy revision + trust root version + evidence timestamp/validity**. Cache theo **tag đơn lẻ** hoặc không invalidate khi signer bị revoke có thể giữ `ALLOW` quá lâu. Xây thời hạn cache, change-event invalidation và offline mode có expiry; nếu không thể xác minh root/revocation/fresh evidence trong ngữ cảnh risk cao, **chặn hoặc escalations rõ** thay vì âm thầm dùng cached PASS vô hạn.

### 14.7. Không thay đổi signed subject qua bước promotion mà không xử lý binding

Nếu release CI ký D ở registry A, rồi promotion sang registry B thay đổi manifest bytes (D2) hoặc rebuild image, **D2 là artefact mới**, phải verify/sign với chain được duyệt. Đừng lưu decision `D_APPROVED` cho mọi tag `:prod`. Nếu digest không đổi nhưng repo scope thay, **trust policy repo allowance** vẫn cần được áp lại. Không tạo `PROD_APPROVED=true` metadata tự khai từ chính job vừa có quyền sửa image và policy.

## 15. Kubernetes: từ kết quả verify tới image đang chạy

### 15.1. Kubernetes không tự verify mọi signature OCI theo mặc định

Kubernetes dùng image references trong PodSpec và container runtime/CRI để resolve/pull image. **Kubelet/content-addressed OCI verification không đồng nghĩa trust policy của publisher**. Các khả năng kiểm image signature thường đến từ **admission webhook/policy controller**, registry proxy/cluster security layer hoặc hệ thống release gate tích hợp (ví dụ Sigstore Policy Controller hoặc Kyverno verifyImages tùy version/cấu hình). **Pod Security Admission/PSS** quản lý một số cấu hình bảo mật Pod, **không tự đọc Cosign/Notation signatures** và không đảm bảo ký đúng workflow.

Một cluster có thể bật multiple admission controllers; phải biết **controller nào đang enforce chữ ký**, policy version, trusted roots, namespace opt-in/out, webhook failurePolicy và cách controller resolve image digests. Không thấy một Pod bị từ chối không chứng minh policy hoạt động: có thể test image nằm ngoài scope hoặc webhook bị cấu hình **audit-only/fail-open**.

### 15.2. Mẫu Deployment chỉ ra phạm vi cần pin/verify

```yaml
# Ví dụ cấu hình tham khảo, KHÔNG APPLY vì digest chưa được thay.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: invoice-api
  namespace: security-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: invoice-api
  template:
    metadata:
      labels:
        app: invoice-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/finance/invoice-api@sha256:REPLACE_WITH_VALID_64_HEX_MANIFEST_DIGEST
          imagePullPolicy: Always
          securityContext:
            allowPrivilegeEscalation: false
            privileged: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
```

**Cần chú ý:**

- Digest placeholder **không hợp cú pháp thực**; dùng digest do registry/CI trả và verifier phê duyệt. Multiarch index digest được runtime chọn platform; policy phải đảm bảo manifest/platform leaf được build/scanned/allowed theo mô hình dự kiến.
- `imagePullPolicy: Always` **không xác thực chữ ký hay expected OIDC issuer**. Nó chỉ ảnh hưởng cách kubelet kiểm/pull image; Pods đang chạy không tự đổi khi tag thay.
- Các fields non-root/seccomp/caps/read-only filesystem là **defense in depth**, không chứng minh image publisher hay không có CVE.
- `readOnlyRootFilesystem` đòi app có volume cho write paths cần thiết; manifest này không mô tả Service, readiness probes, app file permission hoặc writable volume. **Đừng apply nguyên trạng vào production.**
- Một annotation tự đặt `cosignVerified: "true"` trong PodSpec **không phải bằng chứng**, vì principal có quyền patch Deployment có thể tự khai. Verification decision phải do **policy service được tin** tạo và lưu audit.

### 15.3. Đọc spec image và actual imageID không đụng Secrets

Trên **namespace lab được cấp quyền**, dùng metadata read-only:

```bash
# Đọc image reference trong Deployment template (ý định deploy).
kubectl -n security-lab get deployment invoice-api \
  -o jsonpath='{range .spec.template.spec.containers[*]}{.name}{" "}{.image}{"\n"}{end}'

# Đọc Pod runtime status: imageID do CRI/runtime báo, không phải tag.
kubectl -n security-lab get pods -l app=invoice-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'

# Nếu có init containers, kiểm imageIDs của chúng riêng.
kubectl -n security-lab get pods -l app=invoice-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.initContainerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'
```

`status.containerStatuses[].imageID` có thể có prefix/format khác nhau tùy CRI/container runtime và không bắt buộc là manifest digest dưới cùng biểu diễn mà registry trả; cần **normalize/đối chiếu registry evidence** trước khi so. Pod chưa start có thể chưa có imageID, nghĩa **không đủ bằng chứng** chứ không phải trusted. Kiểm cả **main containers, init containers, sidecars và ephemeral containers** khi có/được policy yêu cầu, vì một Pod an toàn theo app image có thể chứa sidecar không được verify.

### 15.4. Hai kiểm soát độc lập: xác thực publisher và hạn đặc quyền runtime

| Kiểm soát | Phát hiện/giảm rủi ro | Không đủ để |
| --- | --- | --- |
| **Signer/issuer trust policy** | Image D đến từ release identity được phép | Chặn một runtime RCE trong code đã ký |
| **Digest pinning** | Không bị mutable tag chọn bytes khác một cách lặng lẽ | Chứng minh ai ký hoặc code sạch |
| **Pod Security Restricted/privilege constraints** | Giảm quyền/host exposure | Chứng minh image do release CI ký |
| **NetworkPolicy/RBAC** | Giảm lateral movement/API misuse sau compromise | Xóa CVE và xác thực supply chain |
| **SBOM/Trivy/Grype** | Hiểu packages và advisories | Xác nhận OIDC signer/cert chain nếu chưa verify |
| **Runtime monitor/audit** | Detect behavior/drift và điều tra | Bảo đảm không có sự cố hoặc mọi image đã verify |

### 15.5. Admission có thể không bảo vệ Pods đã tồn tại

Giả sử trust policy mới được bật hôm nay để **DENY key bị lộ**. Các Pods đã được tạo trước khi policy được enforce có thể **vẫn chạy image đã từng được cho phép**; admission là control ở những request đi qua admission path, không phải công cụ runtime re-verify/restart toàn bộ Pods. Cần **quét inventory imageIDs**, so với policy mới, xác định Pods ảnh hưởng, rồi rollback/rollout/isolate có kiểm soát. Không xóa hàng loạt stateful Pods khi chưa đánh giá consistency và availability.

### 15.6. Failure policy và availability của verifier

Nếu admission webhook không thể truy registry/referrers, CA root, transparency evidence hoặc backend policy, lựa chọn **fail-open** có thể cho Pod untrusted chạy, nhưng fail-closed có thể ảnh hưởng availability khi outage. Thiết kế cần **SLO của verifier, registry/mirror, trusted offline bundles/cache có TTL và key revocation awareness, rollback runbook**. Với production/critical services, phải có risk owner duyệt failure mode: **không âm thầm chuyển mọi lỗi mạng thành `PASS`**.

### 15.7. Test admission với image đã được chuẩn bị, không dùng registry lạ

Trong cluster lab, chuẩn bị ít nhất **D1 signed by trusted publisher, D2 unsigned, D3 signed by unauthorized publisher**. Dùng deployment/Pod với các digest khác nhau **trong namespace có policy enforce**. Kỳ vọng D1 được admission cho phép, D2/D3 bị từ chối (trừ các ngoại lệ documented); kiểm **admission events/audit và Pod status**. Không tạo Pod thực hiện payload CVE hoặc yêu cầu privileged/host mounts để “chứng minh image không đáng tin”; chỉ cần image benign và signatures/trust policies khác nhau.

## 16. Multi-platform image, mirror, scan và signer policy: bài kiểm thử nối lớp

### 16.1. Index digest, leaf manifests và chính sách ký đều quan trọng

Trong image đa kiến trúc, một index digest `IDX` trỏ tới `MAN_AMD64` và `MAN_ARM64`. **Signature subject có thể là IDX hoặc từng leaf manifest** tùy producer/policy. Nếu ký IDX, thay đổi bất kỳ descriptor leaf nào làm index bytes/digest đổi, nhưng consumer vẫn phải xem **leaf content và platform-specific scan coverage**. Nếu ký mỗi leaf, cần ràng buộc việc cluster chọn leaf từ index và có đầy đủ evidence cho mọi platform mục tiêu.

```text
repo@sha256:INDEX_DIGEST
  linux/amd64 -> sha256:AMD64_LEAF_DIGEST -> SBOM and scan amd64
  linux/arm64 -> sha256:ARM64_LEAF_DIGEST -> SBOM and scan arm64

Signing mode A: sign INDEX_DIGEST (and link platform inventory/scans)
Signing mode B: sign each LEAF_DIGEST (and verify selection policy)

No assumption that sign(A) automatically signs every unrelated leaf image
or that amd64 vulnerabilities prove arm64 vulnerabilities are absent.
```

Đây là **các nhãn placeholder**. Một index JSON có thể chứa artifact descriptors không tương ứng runnable platform (ví dụ builder attestations), nên không parse mọi entry là platform leaf. Kiểm `mediaType`, `platform.os`, `architecture`, variant và `digest` trước khi đánh giá.

### 16.2. Quy trình test đề xuất cho hai kiến trúc

| Bước | Đầu vào | Kiểm chứng cần đạt |
| --- | --- | --- |
| `PLAT-01` | OCI index digest IDX | Registry trả index/mediaType và platform descriptors đúng |
| `PLAT-02` | amd64 manifest digest A | Signature subject/publisher policy áp A hoặc policy index liên kết A |
| `PLAT-03` | arm64 manifest digest B | Chữ ký và scan evidence tương ứng B, không dùng A thay thế |
| `PLAT-04` | SBOM cho A/B | Package native/distro differences được ghi, không gộp mù quáng |
| `PLAT-05` | Kubernetes nodes amd64/arm64 | Pod imageIDs được map đúng manifest D/platform |
| `PLAT-06` | Retag index IDX hoặc rebuild B thành B2 | Policy không chấp nhận image/payload cũ dưới tag mới nếu digest đổi |
| `PLAT-07` | Mirror registry khác | Signature/SBOM referrer discover và re-verify subject/repo scope |

### 16.3. Vì sao scanner báo PASS không thể thay signature verification?

Một image D có thể được Trivy/Grype quét và không thấy vulnerability trong DB tại thời điểm đó, nhưng attacker ký/publish D bằng identity không được phép. Ngược lại image được trusted CI ký có thể chứa một CVE HIGH mới có advisory phát hành sau khi ký. Bởi vậy **security gate** phải có hai điều kiện tách biệt:

```text
Publisher condition:
  Signature valid AND trusted signer/issuer AND exact subject/repository scope

Quality condition:
  SBOM/provenance/scan results for same subject D satisfy current policy

Deployment condition:
  Actual Pod platform/manifest corresponds to approved subject D
```

**Không dùng `APPROVED=true` trong một JSON chưa ký** để làm bằng chứng quality gate pass. Policy engine phải nhận artefacts từ nguồn tin cậy, parse schema/version và xác minh exact subject; nếu scan mất DB, kết luận `INCONCLUSIVE`, không coi là zero findings.

### 16.4. Audit rủi ro khi mirror/copy OCI

Một quy trình promote có thể **pull/save/load/push** hoặc `skopeo copy`/`crane copy`/`oras copy`. Tool/version/flags có thể đổi media types, compression, manifest bytes hoặc không mang signatures/referrers; cần **diff evidence** chứ không chỉ chạy copy exit 0. Checklist:

- Digest nguồn/đích là **đối tượng nào** (index, platform manifest, config)?
- Tool giữ nguyên media type/layer compressed bytes/manifest serialization không?
- Các referrers Cosign/Notation và SBOM/provenance đã được migrate/discover không?
- Signature kiểm đúng repository claims/trust scopes ở đích chưa?
- Nếu D2 khác D1, có **approved transformation provenance** và authorized re-sign chưa?
- Consumer/kubelet đã resolve destination D2 và quality scan target đúng D2 chưa?
- Registry source/destination có audit permissions/garbage collection/revocation policy phù hợp không?

### 16.5. Kiểm registry-referrer không đồng nghĩa chạy production scan

Trong môi trường được phép, `cosign tree "$IMAGE_REF"` hoặc `notation ls "$IMAGE_REF"` chỉ là **read-only metadata discovery**. Người học không cần push/sign production artefacts hoặc dùng credentials cao để học verification; có thể dùng registry test. Không bật wildcard signer trust để sửa lỗi mirror thiếu referrer. Nếu registry không hỗ trợ feature mà policy yêu cầu, quyết định là **HOLD/INCONCLUSIVE**, không “bỏ verify” và tiếp tục production rollout.

### 16.6. Ghi bằng chứng đủ cho rollback và forensic

Lưu cả **source/target registry, index/leaf digests, tool versions, signer identities, certificate chains/roots references, source commit, build CI run, SBOM/scan subject, policy revision và deployment intervals**. Nếu image đã bị xoá khỏi registry, digest string đơn lẻ không đủ phục hồi bytes; cần **retention/backup** theo nhu cầu pháp lý và sự cố. Một release signed đã cũ vẫn phải được re-evaluate vulnerabilities theo advisories mới.

## 17. Ứng phó sự cố: image được ký trái phép hoặc mất trust root

### 17.1. Vì sao “signature hợp lệ” cũng có thể trở thành chỉ dấu sự cố?

Hệ thống có thể phát hiện một image mới được ký bởi **đúng key/identity release**, nhưng **không có CI run/approval tương ứng**, được phát hành ngoài maintenance window hoặc signing event từ một ref lạ. Đây có thể là dấu hiệu **key compromise, CI account misuse, credential leak hoặc policy error**, dù verifier cryptographic PASS. Cần **xác minh nguồn signing event**, không tự dismiss chỉ vì key/certificate đúng.

| Dấu hiệu | Giả thuyết cần kiểm tra | Điều KHÔNG được suy ngay |
| --- | --- | --- |
| Chữ ký mới từ release identity không có approved CI run | CI bypass, key misuse, audit visibility gap | Cứ crypto-valid là release đúng |
| Image D1 bị thay tag sang D2 | Registry retag/promotion hoặc actor trái phép | D1 đã bị sửa bytes |
| Signature không discover được | Registry GC, auth/read failure, CLI version hoặc tampering | Image chắc chắn có mã độc |
| Key được báo compromise | Unauthorized signatures có thể tồn tại từ key đó | Tất cả image cũ chắc chắn đã bị khai thác |
| OIDC workflow identity khác sau CI refactor | CI change hợp lệ hoặc signer impersonation | Chỉ cần wildcard regex cho lệnh PASS |
| Trust root rotation không được client cập nhật | Client stale/distribution failure hoặc attack | Tắt cert chain verification để khắc phục |
| Pod vẫn chạy old imageID sau key revoke | Admission không re-evaluate Pods cũ | Policy mới đã tự cô lập workload |

### 17.2. Playbook theo giai đoạn

| Pha | Hành động | Evidence cần có |
| --- | --- | --- |
| **1. Phát hiện** | Nhận cảnh báo từ signing transparency log, registry audit, CI/SCM audit, verify policy failure | Timestamp, image digests, signer cert/key ID, event references |
| **2. Khoanh vùng** | Xác định image/index/platforms, repositories, deployments và workloads đã dùng artefact | Registry manifest + signatures, SBOM/provenance, Pod imageIDs |
| **3. Giữ chứng cứ** | Lưu có kiểm soát image/manifest/signatures/bundles, CI logs, OIDC issuer/cert details, policy versions | Tamper-evident evidence store và access logs |
| **4. Containment** | Giới hạn signing/push/retag privileges, revoke compromised identities/keys, chặn suspect image digests qua admission | KMS/IAM/registry audit, updated trust/policy revision |
| **5. Phân biệt nguyên nhân** | Key compromise vs CI source compromise vs policy bypass vs benign registry mirror issue | SCM approvals, CI run inputs, root distribution, repo owner |
| **6. Khắc phục** | Rotate signing keys/trusted roots, rebuild/re-sign từ trusted pipeline, verify independent gate | New signer identity, provenance, scan/SBOM, approved digest |
| **7. Runtime recovery** | Lập kế hoạch rollout/isolate affected Pods, kiểm stateful services và secrets | Actual imageID, health/readiness, availability/IR decision |
| **8. Hậu kiểm** | Giám sát unauthorized signing events, cập nhật CI permissions/branch protection/fail-closed policy | Control owners, tests, remediation deadlines |

**Không xóa chứng cứ trước khi thu thập** bằng cách `cosign clean`/GC mọi signatures nghi vấn; việc điều tra cần biết ai đã ký subject nào, lúc nào và trong policy state nào. Tuy nhiên nếu actor đang dùng key trái phép để phát hành tiếp, containment/revocation có thể phải chạy ngay, song song với forensic collection theo IR approval.

### 17.3. Key compromise: revoke/rotate và đánh giá tất cả signatures liên quan

Khi private signing key dài hạn bị lộ:

1. **Ngăn sử dụng tiếp:** revoke/disable KMS key grants, thay CI permissions, hạn registry push/sign operations.
2. **Xác định từ thời điểm nghi ngờ** và thu signing events/digests do key tạo, so CI run/approval records.
3. **Quản lý trust root:** nếu policy tin key bị lộ, phân phối **new trusted key/CA** bằng kênh được xác thực, thu hồi old key theo policy; hỗ trợ lịch sử chữ ký hợp lệ khi có timestamp evidence và exception quản trị rõ.
4. **Rebuild/re-sign** impacted images từ trusted source/builder nếu không còn tin nội dung; không chỉ thêm chữ ký mới cho digest suspect mà không điều tra.
5. **Kubernetes:** xác định Pods dùng các digests bị ảnh hưởng, cân nhắc isolate/rollout theo business impact; verify imageID và registry policy sau chuyển đổi.

Một historical signature tạo trước compromise có thể vẫn crypto-valid, nhưng quyết định có tiếp tục chạy image phải dựa trên **timeline/evidence, business risk và revocation policy**. Không xóa toàn bộ fleet chỉ vì một key từng được tin bị revoke nếu chưa xem ảnh hưởng availability, nhưng cũng không coi historical validity là lý do bỏ qua investigation.

### 17.4. Keyless CI compromise: rotate key không đủ

Với keyless, private key có thể ephemeral; vấn đề chính có thể là **workflow/SCM account có quyền mint OIDC tokens và publish signature**. Cần:

- Disable/suspend compromised workflow or credentials; revoke repo/registry permissions, kiểm branch protection/approvals.
- Điều tra source commit, workflow definitions, reusable actions, runner integrity, dependency sources và CI logs.
- Kiểm certificates/OIDC identities/timestamps của signatures nghi vấn, monitoring events bất thường.
- Làm lại build trên **trusted runner** từ source đã được review, lockfile và base digests được pin, quét và ký bằng authorized release identity.
- Rà soát trusted publisher policy để không cho PR/fork/debug workflows ký production; tránh dùng identity regex wildcard.

**Đổi một cặp key trong kho local không xử lý** việc một compromised CI workflow vẫn có thể nhận short-lived certificate mới. Phải sửa **đường cấp danh tính và quyền phát hành**.

### 17.5. Trust-root compromise hoặc distribution lỗi

Nếu certificate authority root/trusted key distribution bị nghi ngờ, phạm vi có thể rộng hơn một repository. Cần xác định **roots đã được cài trong những verifiers nào**, policy versions, certificates/signatures được xác nhận bằng root đó, cách client update trust metadata (ví dụ TUF), và các cơ chế rollback/freeze prevention. Không lấy root mới từ một file **do bên đang bị nghi compromised cung cấp** mà bỏ validation of root rotation. Có thể cần tạm **hold deployments** hoặc dùng trusted offline evidence được tổ chức phê duyệt với hạn kiểm tra, không chuyển toàn hệ thống sang verify-skip.

### 17.6. Registry compromise: digest giữ nguyên chưa chắc dữ liệu release đủ

Một registry actor có thể retag, xóa/refuse signature referrers, thay repository ACLs hoặc làm pull/signature discovery thất bại. Nếu consumer **pin D và verify bytes**, bytes không bị thay trong cùng digest (theo hash assumptions), nhưng deployment có thể bị **DoS** và verification evidence có thể mất. Nếu registry đưa D2 cùng tag, digest pinning giúp detect/dừng mismatch; phải điều tra **nguồn D2** và quyền retag. Nếu source image D chưa từng trusted, việc giữ digest không làm nó an toàn.

### 17.7. Mẫu incident record không chứa signing secrets

```yaml
# INCIDENT WORKSHEET, không phải Sigstore/Notation schema.
incident_id: IMAGE-TRUST-DEMO-001
trigger: UNEXPECTED_SIGNATURE_EVENT
image_repository: registry.example.com/finance/invoice-api
image_subject_digest: NOT_VERIFIED
platforms: []
signature_scheme: NOT_VERIFIED
signer_identity: NOT_VERIFIED
oidc_issuer_or_key_id: NOT_VERIFIED
trust_policy_revision: NOT_VERIFIED
signature_crypto_valid: NOT_TESTED
publisher_authorized_at_signing_time: UNKNOWN
release_ci_run: NOT_CORRELATED
provenance_subject_match: NOT_VERIFIED
registry_mutations: NOT_REVIEWED
pod_imageids: NOT_COLLECTED
signing_key_or_oidc_status: UNDER_INVESTIGATION
containment: NOT_DECIDED
data_or_secret_exposure: UNKNOWN
incident_commander: NOT_ASSIGNED
evidence_reference: REPLACE_WITH_RESTRICTED_CASE
decision: INCONCLUSIVE
```

Không ghi raw private keys, OIDC tokens, registry passwords, full Kubernetes Secrets hoặc customer data trong ticket. Các trạng thái `UNKNOWN` khác với `NO_INCIDENT_CONFIRMED`. Khi security team kết luận một signature hợp lệ là **unauthorized publication**, cần liên kết với **release decision và runtime workload** đã sử dụng image đó, không chỉ xóa dòng log.

### 17.8. Sau sự cố vẫn phải xét code và infrastructure security

Một image signed trái phép có thể chứa hardcoded secrets hoặc malware, nên cần SCA/SBOM/binary analysis, source review, runtime telemetry và data integrity checks. Nếu account publishing bị chiếm, actor có thể đã có quyền registry và CI/SCM riêng; **rotation signing key một mình** không thu hồi các credentials khác. Hãy đánh giá blast radius sang build runners, cloud IAM, package registry, Kubernetes service accounts, logs và artifact storage.

## 18. Bài thực hành tổng hợp: chấp nhận hay từ chối image `invoice-api`?

### 18.1. Kịch bản giả định của một nhóm platform

Một nhóm phát hành image `registry.example.com/finance/invoice-api:1.4.2`. CI đã build một image đa kiến trúc, chạy quét Trivy/Grype, tạo SBOM rồi dùng Cosign keyless của release workflow để ký. Trước khi deploy trên Kubernetes, security team phát hiện một số trường hợp **không khớp image, chữ ký hoặc signer**. Tất cả digests, tên và findings trong bảng dưới đây là **giả lập**, không phải kết quả quét/kiểm thử thực tế.

| ID | Sự kiện giả định | Câu hỏi phải trả lời |
| --- | --- | --- |
| `CASE-1` | `:1.4.2` từng trỏ D1, sau đó trỏ D2 | Có đang deploy đúng immutable release digest hay không? |
| `CASE-2` | D1 được ký bằng key lab tự sinh | Key lab có được policy cấp authority production không? |
| `CASE-3` | D1 có cert từ repo `acme-lab/invoice-api`, nhưng workflow là `preview.yml` | OIDC issuer và workflow identity có nằm allowlist không? |
| `CASE-4` | D1 có signature đúng từ `release.yml@main` | Có source/provenance/scan/approval cùng subject D1 không? |
| `CASE-5` | Index D_IDX signed, SBOM chỉ quét amd64 | arm64 đã được đánh giá đúng packages/platform chưa? |
| `CASE-6` | Registry mirror giữ manifest digest nhưng mất referrers | Verification ở registry đích có lấy được signature/evidence không? |
| `CASE-7` | D1 signed/approved nhưng Pod status vẫn imageID D0 | Workload đã thực sự chạy approved image chưa? |
| `CASE-8` | Key signing production nghi bị lộ sau release | Key/cert trust vẫn được tổ chức chấp nhận cho runtime mới/cũ không? |
| `CASE-9` | Trivy báo CVE mới sau khi D1 được ký | Signature có làm finding mới không còn relevant không? |
| `CASE-10` | Policy controller mất registry access | Admission có fail closed hoặc chuyển `ALLOW` giả do timeout? |

**Mục tiêu học viên:** đưa quyết định `ALLOW`, `DENY` hoặc `INCONCLUSIVE` cho từng trường hợp với **cryptographic evidence + publisher identity + subject digest + release context**, không chỉ dựa vào có hay không có một signature.

### 18.2. Thiết lập verification contract cho case study

```yaml
# Hợp đồng mẫu của bài học, không phải CRD/admission policy chạy được.
case_id: IMAGE-TRUST-INVOICE-001
service: invoice-api
repository: registry.example.com/finance/invoice-api
source_repo: https://github.com/acme-lab/invoice-api
allowed_release_ref: refs/heads/main
allowed_workflow_identity: https://github.com/acme-lab/invoice-api/.github/workflows/release.yml@refs/heads/main
allowed_oidc_issuer: https://token.actions.githubusercontent.com
allowed_image_subject: REPLACE_WITH_ACTUAL_OCI_DIGEST
multi_platform:
  - linux/amd64
  - linux/arm64
require:
  - immutable_digest
  - valid_signature_and_subject
  - trusted_fulcio_rekor_root_material_according_to_scheme
  - exact_publisher_identity
  - signed_provenance_for_same_subject
  - sbom_and_vulnerability_gates_for_required_platforms
  - signed_release_approval_if_policy_requires
  - runtime_pod_digest_mapping
error_behavior: DENY_OR_MANUAL_REVIEW_IF_INCONCLUSIVE
evidence: NOT_COLLECTED
```

Những chuỗi `REPLACE_WITH...` và names là placeholders; nếu dùng repo/issuer thực cần chủ sở hữu policy duyệt chính xác. Mỗi release có thể có **một hoặc nhiều allowed signers** nhưng phải ràng buộc riêng cho environment; một wildcard issuer hay policy `accept any signature` không đủ.

### 18.3. Bước 1 — thu OCI identity từ registry trước

Đối với image **lab đã được cấp quyền**:

```bash
# IMAGE_TAG được team cung cấp; không lấy private login token từ argv.
docker buildx imagetools inspect "$IMAGE_TAG"

# Nếu image là index, xem danh sách platform leaves.
docker buildx imagetools inspect --raw "$IMAGE_TAG" \
  | jq '{mediaType, manifests:
       [(.manifests // [])[] | {digest, platform, mediaType}]}'
```

Yêu cầu evidence: root media type, resolved digest D/index, platform descriptors, registry repository. Nếu `IMAGE_TAG` không tồn tại hoặc không được cấp quyền, báo `INCONCLUSIVE`, không điền một digest do người học bịa. **Giữ snapshot của tag resolution tại lúc kiểm**, vì tag có thể đổi sau đó.

### 18.4. Bước 2 — kiểm chữ ký và issuer/identity

```bash
# Dùng EXACT expected identity và OIDC issuer cho image lab có ký.
cosign verify "$IMAGE_REF" \
  --certificate-identity='https://github.com/acme-lab/invoice-api/.github/workflows/release.yml@refs/heads/main' \
  --certificate-oidc-issuer='https://token.actions.githubusercontent.com'

# Discovery để đối chiếu có các artefact nào; KHÔNG thay verify.
cosign tree "$IMAGE_REF"
```

Nếu repo dùng Notation thay vì Cosign, kiểm Notation bằng trust store/cert identity + `notation verify "$IMAGE_REF"`; **không dùng output của lệnh này thay thế Cosign policy tùy tiện**. Nếu tool không tìm thấy signature referrer sau mirror, phải điều tra discovery/mirror/protocol và chặn promotion nếu policy yêu cầu.

### 18.5. Bước 3 — kiểm provenance/scan/SBOM đúng subject

Ngay cả khi `cosign verify` PASS, kiểm thêm **attestation/trusted build source/scan**:

- Attestation về **build provenance** có predicate type/schema được duyệt, builder/source/ref đúng, subject digest tương ứng D/index/leaf scope.
- **SBOM** mô tả đúng final image và từng platform cần dùng; PURL/CPE/distro origins và package coverage có thể được kiểm tra.
- Vulnerability reports có scanner/DB timestamp và đúng D/platform, không dùng source-code scan như final-image scan.
- Release approval có actor/workflow được phép, **không chỉ annotation** do người push tự khai.
- Nếu có signed attestation cho **D0 khác D1**, policy phải DENY hoặc yêu cầu reissue cho D1; không sửa JSON subject bằng tay rồi ký thử từ untrusted job.

Một lệnh `cosign verify-attestation` có syntax và predicate type flags tùy Cosign version; khi làm thật, tham khảo **`cosign verify-attestation --help` cho version được pin** và kiểm cấu trúc policy tương ứng, không dựa vào một `curl` hay output `jq` chưa có signature verification.

### 18.6. Bước 4 — đối chiếu Kubernetes Pod đang chạy

```bash
# Chỉ đọc status trong security-lab, không dump ServiceAccount tokens.
kubectl -n security-lab get pods -l app=invoice-api \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.containerStatuses[*]}{.name}{"="}{.imageID}{" "}{end}{"\n"}{end}'
```

Đối chiếu imageID sau normalize với registry manifest/platform đã được approve. Nếu Pod vẫn dùng **D0** trong khi CI approve **D1**, kết luận **`RELEASE_APPROVED_BUT_NOT_DEPLOYED`**, không ghi deployment compliant. Nếu node platform arm64 nhưng chỉ có amd64 scan, ghi **coverage gap** và yêu cầu bổ sung before production rollout.

### 18.7. Bước 5 — ra quyết định với bằng chứng và rủi ro còn lại

| Case | Quyết định mẫu | Lý do |
| --- | --- | --- |
| Tag D2 khác digest D1 đã approve | **DENY D2** trừ khi D2 được phê duyệt lại | Tag có thể chuyển; pin exact subject |
| D1 signed by lab test key | **DENY production** | Crypto-valid không đồng nghĩa key được tin |
| CI preview signer đúng issuer nhưng sai workflow | **DENY production** | Signer identity ngoài allowlist |
| Release identity D1 đúng nhưng provenance/scan chưa kiểm | **INCONCLUSIVE/HOLD** | Publisher trust chưa chứng minh release quality |
| Signed index, arm64 chưa có scan evidence | **HOLD arm64** hoặc deny theo policy | Platform-specific coverage thiếu |
| Mirror không còn signature referrer | **DENY/INCONCLUSIVE** | Không verify được source trust ở điểm nhận |
| D1 approve nhưng Pods vẫn D0 | **NOT DEPLOYED VERIFIED** | Actual runtime content khác |
| Key compromise nghiêm trọng | **IR/REVIEW** và possibly quarantine | Verification history/trust policy phải đánh giá lại |
| New CVE on already-signed D1 | **Re-triage/patch policy**, signature vẫn có thể valid | Signature không làm CVE biến mất |
| Verifier timeout | **Fail closed** theo policy, retry/audit | Không tự coi timeout là PASS |

### 18.8. Gherkin: các acceptance tests của case study

```gherkin
Feature: Trustworthy OCI image verification before deployment

Scenario: Exact image and publisher identity are approved
  Given an immutable OCI image digest D built by an approved release workflow
  And the signature for D is cryptographically valid
  And the certificate issuer and workflow identity match trusted policy
  And provenance and required quality evidence refer to D
  When the independent verifier evaluates D for production
  Then the approved artifact is exactly D
  And the decision records signer, policy revision and subject digest

Scenario: Valid signature by an unauthorized publisher is denied
  Given an OCI image signed by a valid but unapproved CI identity
  And the signature is valid for the image digest
  When production publisher policy evaluates the image
  Then the image is denied despite valid cryptography

Scenario: Digest mismatch cannot reuse another image signature
  Given image digest D1 is signed by the approved publisher
  And image digest D2 has no matching approved signature
  When the verifier evaluates D2
  Then the D1 signature cannot satisfy verification of D2

Scenario: Registry timeout does not become an implicit approval
  Given signature or trust-root evidence is temporarily unavailable
  When admission policy cannot complete verification
  Then the decision is deny or inconclusive by documented fail-closed policy
  And a retry or escalation is recorded

Scenario: Cluster runtime state is checked after verification
  Given image digest D1 passed release verification
  And a Kubernetes Pod still runs old digest D0
  When the deployment verification checks resolved image IDs
  Then deployment is not marked fully updated
  And the remediation workflow remains open until D1 is actually running
```

Đây là **đặc tả kỳ vọng**, không phải kết quả đã chạy. Test harness phải có signed/unsigned/wrong-signer OCI fixtures trong registry lab, exact policy inputs, outcomes và proof; không khai thác CVE hoặc upload malicious images ra production để kiểm thử.

### 18.9. Mẫu kết quả bài thực hành

```yaml
# Worksheet đánh giá, không phải cosign/notation output.
exercise_id: IMAGE-TRUST-INVOICE-001
repository: registry.example.com/finance/invoice-api
image_manifest_digest: NOT_VERIFIED
index_digest_if_any: NOT_VERIFIED
platforms_covered: []
signer_scheme: NOT_VERIFIED
trust_root_version: NOT_VERIFIED
signature_verification: NOT_RUN
signer_identity_verification: NOT_RUN
repository_scope_verification: NOT_RUN
source_provenance_subject_match: NOT_RUN
sbom_subject_match: NOT_RUN
vulnerability_gate: NOT_RUN
kubernetes_imageids: NOT_COLLECTED
wrong_issuer_negative_test: NOT_RUN
wrong_digest_negative_test: NOT_RUN
wrong_repo_policy_negative_test: NOT_RUN
verification_outage_test: NOT_RUN
decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_RESTRICTED_CI_REPORT
owner: platform-supply-chain
```

Chỉ ghi `VERIFIED/ALLOW` sau khi đã chạy đủ các phép kiểm cần thiết **trên đúng digest**. `image_manifest_digest=NOT_VERIFIED` không thể đổi thành “cùng tên tag nên chắc đúng”. Không lưu OIDC tokens/private signing keys, registry passwords hoặc secret env trong chứng cứ.

## 19. Những nhầm lẫn thường gặp: khi “đúng hash” bị hiểu thành “trusted publisher”

| Phát biểu chưa đúng | Vì sao sai hoặc chưa đủ | Kiểm chứng/phương án đúng |
| --- | --- | --- |
| “Image có SHA-256 nên được nhà phát hành đáng tin ký.” | Hash không cần private key và không chứa identity | Verify signature + trusted root + signer allowlist |
| “Digest không đổi nghĩa software an toàn.” | Bytes có thể chứa mã độc, secrets, CVEs và cấu hình xấu từ đầu | SBOM, vulnerability/secret scan, provenance, policy gates |
| “`repo:latest` có hash đi kèm nên là immutable.” | Tag được resolve ở mỗi thời điểm, có thể đổi target | Pin exact `repo@sha256:D` và kiểm media type |
| “`docker image inspect .Id` chắc là registry manifest digest.” | Local image ID thường là **config digest** | Registry manifest/index inspect và platform descriptors |
| “Layer compressed digest và uncompressed DiffID giống nhau.” | Hash trên bytes **khác nhau** | So manifest `layers` và config `rootfs.diff_ids` riêng |
| “Image index digest = digest image amd64.” | Index trỏ tới một hoặc nhiều leaf manifests | Chọn đúng platform và ghi parent/child digests |
| “Image Linux AMD64 signed nghĩa image ARM64 bất kỳ được tin.” | Subject/scope/platform policies và scan coverage khác | Map signed index/leaf D, verify platform artifacts |
| “Image có signature artefact là signature được chấp nhận.” | Discovery không kiểm cryptography hoặc publisher identity | `cosign verify`/`notation verify` với trusted roots/policy |
| “`cosign tree`/`notation ls` báo có chữ ký là PASS.” | Chỉ liệt kê associated signature metadata | Thực thi verify và đọc kết quả subject/identity |
| “Verify bằng public key tự tải từ cùng untrusted image là đủ.” | Attacker có thể tự cấp cặp key và tự ký | Phân phối trusted key/root độc lập, fingerprint/identity policy |
| “Chữ ký hợp lệ chứng minh đúng tác giả ngoài đời.” | Crypto chứng minh keyholder; key ownership cần trust binding | Cert chain, OIDC identity, CA/root and governance |
| “Một OIDC issuer đáng tin cho phép mọi user/repo thuộc issuer phát hành.” | IdP xác thực nhiều identities không thuộc nhà phát hành | Exact expected identity, repo, workflow/ref, environment |
| “Identity regex `.*` cũng an toàn vì Fulcio certificate hợp lệ.” | Có thể chấp nhận bất kỳ identity hợp lệ trong trust root | Narrow/anchored allowlist và negative tests |
| “GitHub workflow có `main` trong subject nghĩa main đã được bảo vệ.” | Branch protection và CI permissions là cấu hình độc lập | SCM audit/protected ref/source approvals/provenance |
| “Keyless nghĩa không có khóa riêng để bị lộ.” | Vẫn có ephemeral signing key và quyền mint OIDC token | CI isolation, short TTL, id-token scope, monitoring |
| “Rekor có log entry nghĩa image đáng tin.” | Log ghi signing event, không cấp quyền phát hành | Verify cert/root/log + exact publisher policy |
| “Certificate mới hết hạn nghĩa mọi chữ ký lịch sử đều vô hiệu.” | Có thể có trusted timestamp/log proof chứng minh thời điểm ký hợp lệ | Kiểm thời gian/revocation theo scheme và policy |
| “Certificate có hiệu lực hôm nay nghĩa mọi chữ ký không thể bị giả.” | Private key/CI identity có thể bị chiếm | Key/CI audit, revocation, source/provenance controls |
| “Notation và Cosign chữ ký nào cũng verify được chéo.” | Signature formats, discovery và trust policies khác | Dùng verifier đúng scheme, kiểm riêng policy |
| “Notation `trustStores` đã cài cert thì tự tin mọi signer thuộc CA.” | `trustedIdentities` và repository scope vẫn quan trọng | Trust policy strict và subject allowlist |
| “Notation `audit` hoặc `skip` là enforce an toàn như `strict`.” | Những modes này có behavior ít chặt hơn theo policy | Dùng strict cho production hoặc exception được quản trị |
| “Một OCI referrer gắn `subject=D` chứng minh artefact đáng tin.” | `subject` là metadata association, có thể do actor khác upload | Verify cryptographic payload, signer, schema, subject binding |
| “Khi `docker pull`, mọi signatures và SBOM tự được kiểm tra.” | Runtime thường pull image content; verify là bước/driver/policy riêng | Tích hợp verifier CI/admission và log outcome |
| “Registry TLS chứng minh image là của release CI.” | TLS xác thực kết nối/registry, không riêng identity publisher | Image signature + publisher policy + registry controls |
| “Registry private là nơi image luôn trusted.” | Nhiều push identities, operator/CI accounts có thể bị chiếm | Scoped ACL, approved signers, digest pin, audit |
| “Copy image sang registry khác giữ nguyên signature/trust.” | Referrers có thể mất, manifest có thể chuyển đổi và repo scope đổi | Verify destination D/referrers, re-sign/attest có kiểm soát |
| “Signed SBOM chứng minh tất cả dependencies đã được liệt kê.” | Chữ ký bảo vệ SBOM bytes, không xác nhận coverage | Package detectors/evidence, completeness checks |
| “Image signed nghĩa không có CVE.” | Signature không gắn với advisory DB, vulnerability lifecycle | Re-scan/re-evaluate theo dữ liệu mới |
| “Signed provenance JSON có `builder=trusted` nên chắc trusted.” | Producer tự khai có thể làm giả predicate nếu không verify | Verify attestation signature/subject/signer và source constraints |
| “Chỉ cần có `id-token: write` trong CI là release identity được bảo vệ.” | PR/untrusted workflow có thể nhận quyền quá rộng tùy cấu hình | Protected env, trusted refs, separate publisher job |
| “Có một chữ ký bất kỳ là đủ, không cần quyền release approval.” | Signer có thể là tester, fork author hoặc debug CI | Authorized publisher identity + release approval policy |
| “Một annotation `verified=true` trong Pod chứng minh image an toàn.” | Deployment actor có thể tự đặt annotation | Trusted admission decision và signed evidence độc lập |
| “Pod Security Admission Restricted tự kiểm Cosign/Notation.” | PSS/PSA là securityContext policy, không mặc định verify signatures | Cài/config signature-aware admission/CI verifier đúng version |
| “`imagePullPolicy: Always` bảo đảm image đã được ký.” | Pull policy không thực hiện signer trust check | Verify at admission/release, pin digest |
| “Có approved digest D trong CI nghĩa Pod đang chạy D.” | Pods có thể còn D0 hoặc runtime resolve platform khác | Check actual containerStatuses.imageID và registry mapping |
| “Admission pass hôm qua nghĩa Pod luôn trusted sau key revoke.” | Existing Pods/cache có thể không re-evaluate | Runtime inventory, trust change trigger, controlled rollout/isolation |
| “Registry outage thì skip verification để tránh downtime.” | Có thể tạo fail-open attack path | Retry, cached trusted evidence có hạn, fail-closed governance |
| “Signature missing chứng minh ngay image đã bị tamper.” | Có thể do GC, mirror, registry auth/client compatibility | Điều tra discovery/retention, giữ `INCONCLUSIVE`, không suy tội |
| “Key bị thu hồi nghĩa tất cả releases cũ bị compromise.” | Revocation yêu cầu timeline/evidence; crypto/history riêng | Risk triage theo signer/CI event timing, affected digest map |
| “Thay signing key là đủ sau khi CI workflow bị chiếm.” | Actor có thể mint OIDC cert mới từ CI đang bị chiếm | Fix SCM permissions/runner/source workflow trust và rebuild |
| “Một policy glob/regex rộng giúp nâng tính tương thích.” | Mở rộng signer/repo/environment trust ngoài ý định | Scoped/anchored allowlists và policy regression tests |

### 19.1. Các phép thử tối thiểu bắt buộc với một policy signer mới

Trước khi bật verifier trong production, kiểm ít nhất các trường hợp **đúng trusted publisher đúng D** (expected ALLOW), **key khác** (DENY), **OIDC issuer khác** (DENY), **workflow/ref khác** (DENY), **repo khác** (DENY), **manifest D khác** (DENY nếu unsigned/unapproved), **signature missing** (DENY), **registry timeout** (fail closed theo rule), **old key revoked** (policy decision tương ứng), **signed image nhưng scan/provenance missing** (HOLD/DENY). Nếu các test âm PASS ngoài ý định, **không rollout policy đó**; tìm wildcard/fallback/verification disable thay vì tự hạ yêu cầu.

### 19.2. “Crypto pass nhưng policy deny” là một kết quả an toàn

Một certificate valid của `preview.yml` hoặc key test có thể verify chữ ký đúng — nhưng **release production phải từ chối**. Đó không phải bug của cryptographic library hay lỗi vì strict policy quá khó; chính policy đang hoàn thành nhiệm vụ **phân biệt authority**. Khi cần onboard signer mới, làm quy trình **thêm identity/kho khóa có review, xác minh ownership/provenance, thử deny/allow, rotation plan**, không tạo ngoại lệ regex `.*` cho mọi trường hợp.

### 19.3. Mọi bảo đảm cần đi kèm đối tượng và mốc thời gian

Lời khẳng định **“đã verify image”** phải kèm ít nhất **digest/media type/platform, repository, signer identity/key/cert issuer, verifier version, trusted root/policy revision, timestamp và outcome**. Với SBOM/provenance, kèm predicate type/schema/subject; với Kubernetes, kèm Pod imageID/runtime timestamp. Không thể kết luận “còn nguyên vẹn” nếu không biết **nguyên vẹn so với digest mong đợi nào**; không thể kết luận “publisher đáng tin” nếu không biết **được tin theo chính sách nào**.

## 20. Checklist xác thực image trước release và sau triển khai

### 20.1. OCI content identity và platform

- [ ] Đã phân biệt **mutable tag**, OCI index digest, platform manifest digest, image config ID, compressed layer digests, DiffIDs và file checksums.
- [ ] Registry/image source được xác định đúng, và **digest nhận từ trusted release record** chứ không chỉ một tag vừa được resolve tùy ý.
- [ ] Đã xác nhận **mediaType** của root object; nếu là index, có platform list/leaf descriptors và không coi mọi entry là runnable image.
- [ ] Đã kiểm SHA-256 **của đúng bytes** của OCI object; không dùng hash tar export/prettified JSON thay manifest digest.
- [ ] Các image `linux/amd64`, `linux/arm64` và variants được map với scan/provenance subject phù hợp, không áp một SBOM leaf cho mọi leaf.
- [ ] Nếu image được mirror/copy hoặc chuyển media type/compression, source/destination manifest digests được ghi và xác minh lại.
- [ ] Registry URL/tags/OCI digests không bị gắn với **credential trong query string, lệnh shell hoặc logs**.

### 20.2. Signature verification, khóa và trust root

- [ ] Đã biết **signature scheme/version** (Cosign key-based/keyless, Notation, hoặc loại khác), không dùng verifier khác format để đoán kết quả.
- [ ] `cosign verify` hoặc `notation verify` được chạy thật, không chỉ dùng `cosign tree`, `notation ls` hay registry listing.
- [ ] Payload/subject của signature tương ứng **exact OCI digest D** và repository context theo scheme/policy.
- [ ] Cryptographic signature/algorithm và certificate/public key được verify, không chỉ đọc field `signed=true` trong JSON.
- [ ] Public key, CA roots hoặc TUF trust material được phân phối **độc lập và đáng tin**, không nhận tự động từ untrusted publisher.
- [ ] Signer identity/certificate subject/OIDC issuer được so với **allowlist chính xác** được security owner duyệt.
- [ ] Production không chấp nhận `--certificate-identity-regexp=.*`, issuer wildcard, Notation `trustedIdentities:["*"]` hoặc `registryScopes:["*"]` mà không có lý do/policy scope phù hợp.
- [ ] Đã kiểm certificate validity/trusted timestamp/log proof/revocation theo verification scheme, không tắt kiểm TLS/root chỉ để command PASS.
- [ ] Signer key/KMS permission hoặc CI OIDC identity có owner, cách rotate, revoke và incident response rõ.
- [ ] Keypair tự tạo từ lab không được import vào production trust store hay ký production artefact.

### 20.3. Publisher authority và CI supply-chain

- [ ] Expected publisher có scope **repository, workflow identity, source/ref, release channel và environment** rõ ràng.
- [ ] Untrusted PR/fork workflows không có quyền phát hành OCI image production, mint release OIDC tokens hoặc dùng signing keys.
- [ ] Source repo/branch/tag protections và approvals được xác minh **trong SCM config thực tế**, không suy từ tên `main`.
- [ ] Builder/runner được tin, isolated và dùng pinned base/dependencies theo supply-chain policy; CI identities có quyền tối thiểu.
- [ ] Build provenance được ký/verify riêng với **đúng subject D**, predicate/schema hợp lệ và source/build materials có evidence.
- [ ] SBOM SPDX/CycloneDX, vulnerability/secret/config scans dùng **đúng final image D/platform** và DB/tool versions được ghi.
- [ ] Một image được ký nhưng không có scan/provenance/approval required không được tự đánh dấu `RELEASE_APPROVED`.
- [ ] Nếu nhiều signers/approvers được yêu cầu, threshold và independence/roles được thực thi đúng, không giả định một chữ ký bất kỳ là đủ.
- [ ] CI release job không thể tự đổi policy trust root hoặc suppress scan mà không qua review; policy/roots có version và audit.
- [ ] Có test âm cho correct crypto nhưng **unapproved issuer, workflow, repository hoặc source ref**.

### 20.4. Registry, referrers và promotion

- [ ] Registry có quyền pull/push/delete/retag/attach referrers phân tách theo vai trò; production signer không dùng credential rootful toàn registry.
- [ ] Có cơ chế retention/GC/backup cho signatures, SBOM, provenance và image manifests theo risk/IR requirements.
- [ ] Registry/CLI support OCI referrers hoặc signature storage mode thực tế được xác minh trên phiên bản đang dùng.
- [ ] Sau copy/mirror, signer/subject/referrer/SBOM/provenance discover và verify lại ở **destination repository**; không chỉ kiểm image pull exit 0.
- [ ] Nếu manifest digest đổi thành D2, policy yêu cầu approved transformation provenance và re-sign/verify D2 khi cần.
- [ ] Có monitoring registry tag mutation, new unexpected signatures và unauthorized deletion/retention changes.
- [ ] Không dùng TLS/private registry credentials làm bằng chứng thay thế publisher signature.

### 20.5. CI fail behavior, admission và Kubernetes

- [ ] Quality gate phân biệt `DIGEST_RESOLVED`, `SIGNATURE_CRYPTO_VALID`, `PUBLISHER_TRUST_VERIFIED`, `RELEASE_APPROVED`, `DEPLOYED_DIGEST_VERIFIED`.
- [ ] Missing signature, signer mismatch, revoked key, digest mismatch và root/registry unavailable không bị đổi ngầm thành PASS; retry có hạn và **fail-closed policy** đã phê duyệt.
- [ ] Verification decision ghi exact digest, media type/platform, repository, signer/key/issuer, trust policy revision, timestamp và evidence links.
- [ ] Kubernetes admission controller thực sự có **image signature verification**, khác với Pod Security Admission hoặc một annotation tự khai.
- [ ] Policy mode `enforce`/`audit`, namespace coverage, webhook failurePolicy, root/cache validity và log/audit đều đã được kiểm thử.
- [ ] Main/init/sidecar/ephemeral containers nằm trong scope verification phù hợp; **không chỉ xét container đầu tiên**.
- [ ] Kubernetes deployment khai image digest được phê duyệt; `imagePullPolicy: Always` không bị hiểu sai là chữ ký đã verify.
- [ ] Đã đọc **actual Pod imageID** và đối chiếu registry manifest/platform, không chỉ dựa PodSpec tag hoặc CI deployment success.
- [ ] Trust policy/key revoke có runbook **re-evaluate running Pods**, vì existing workloads không tự re-admit khi policy thay.
- [ ] Runtime hardening/least privilege/secrets/network/monitoring được kiểm riêng, không coi image signed là runtime-safe.

### 20.6. Validation, negative tests và sự cố

- [ ] Lab xác nhận **hash file đúng/sai** và biết hash file không phải manifest digest.
- [ ] Lab có **signature valid với correct key**, FAIL khi payload bytes đổi hoặc unrelated public key được dùng.
- [ ] Lab có crypto-valid signer **không thuộc publisher allowlist** và production policy DENY đúng.
- [ ] Lab có wrong OIDC identity/issuer, wrong repository, wrong digest D2, missing signature và verification unavailable với expected outcomes.
- [ ] Test Notation `ls`/`verify` phân biệt signature discovered và trust-policy accepted, không dùng `skip`/wildcard để làm PASS.
- [ ] Multiarch test có index/leaf identities, scan/SBOM per platform và actual Kubernetes node/Pod mapping.
- [ ] Regression tests sau registry mirror, key/cert/root rotation, CI workflow refactor, admission policy update và CNI/Kubernetes/runtime upgrade.
- [ ] Incident playbook cho signing key compromise, OIDC workflow misuse, registry mutation, root distribution compromise và unauthorised image deployment.
- [ ] Nếu policy DENY một image, có owner/evidence và đường khắc phục cụ thể; **không xóa logs/signatures forensic trước khi thu thập**.
- [ ] Chữ ký/bằng chứng đã verify không biến thành quyền chấp nhận CVE/secret/config risk: duy trì triage và remediation riêng.
- [ ] Các kết quả `NOT_RUN`, `UNKNOWN`, `UNTRUSTED`, `INCONCLUSIVE` không tự được làm xanh trong dashboards hoặc CI status.

## Tài liệu kỹ thuật tham khảo

Các tài liệu chính thức sau giúp đối chiếu **specification, command syntax và trust model** theo phiên bản triển khai. Những ví dụ trong bài có **domain, repository, digest, certificate subject và CI workflow giả định**; khi dùng thật, thay bằng dữ liệu có thẩm quyền của tổ chức và **không tự đặt trusted roots/identities tùy tiện**:

1. [OCI Image Specification — mô hình image/index/config/layers](https://github.com/opencontainers/image-spec/blob/main/spec.md).
2. [OCI Image Manifest — config/layer/subject descriptors](https://github.com/opencontainers/image-spec/blob/main/manifest.md).
3. [OCI Image Index — platform manifests](https://github.com/opencontainers/image-spec/blob/main/image-index.md).
4. [OCI Content Descriptors — digest/mediaType/size](https://github.com/opencontainers/image-spec/blob/main/descriptor.md).
5. [OCI Image Config — rootfs DiffIDs/image configuration](https://github.com/opencontainers/image-spec/blob/main/config.md).
6. [OCI Distribution Specification — tags, referrers, registry API](https://github.com/opencontainers/distribution-spec/blob/main/spec.md).
7. [Sigstore — Cosign: Verifying Signatures](https://docs.sigstore.dev/cosign/verifying/verify/).
8. [Sigstore — Cosign: Signing Containers](https://docs.sigstore.dev/cosign/signing/signing_with_containers/).
9. [Sigstore — Cosign: Key Management](https://docs.sigstore.dev/cosign/key_management/overview/).
10. [Sigstore — Identity-based Signing, Fulcio and OIDC](https://docs.sigstore.dev/cosign/signing/overview/).
11. [Sigstore — Security Model and Trust Roots](https://docs.sigstore.dev/about/security/).
12. [Sigstore — Rekor transparency log](https://docs.sigstore.dev/logging/overview/).
13. [Sigstore — CI signing and verification quickstart](https://docs.sigstore.dev/quickstart/quickstart-ci/).
14. [Notary Project — Notation quickstart: sign/verify OCI image](https://github.com/notaryproject/notaryproject.dev/blob/main/content/en/docs/quickstart-guides/quickstart-sign-image-artifact.md).
15. [Notary Project — Trust Store and Trust Policy Specification](https://github.com/notaryproject/specifications/blob/main/specs/trust-store-trust-policy.md).
16. [Kubernetes — Images and image references](https://kubernetes.io/docs/concepts/containers/images/).
17. [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/).
18. [Sigstore — Policy Controller overview](https://docs.sigstore.dev/policy-controller/overview/).

## Kết luận

**Digest, chữ ký số và sự tin cậy của bên phát hành là ba tầng khác nhau của image verification.** Digest SHA-256 xác nhận **bytes của một OCI object** (và phải biết đó là index, manifest, config hay layer); chữ ký số chứng minh **một khóa đã ký đúng payload/subject**; nhưng chỉ trust policy có gốc tin cậy, **đúng signer identity/issuer, repository, source workflow/ref, environment, thời gian và điều kiện release** mới quyết định image được phép triển khai. Một chữ ký do bất kỳ key tự tạo hoặc workflow không được phê duyệt đều có thể hợp lệ về mật mã mà **không được phép trở thành trusted publisher**.

Trong `DEVSECOPS_CONTAINER_SECURITY`, quy trình hoàn chỉnh là **pin image digest/platform → ký và xác minh signatures/attestations → kiểm root/cert/issuer/identity/policy → kiểm provenance, SBOM, vulnerability và secret gates cùng subject → cho phép deploy bằng digest → đối chiếu Pod imageIDs và theo dõi trust/advisory changes**. Registry referrers và tag names chỉ là phương tiện phân phối/khám phá, không phải bằng chứng nguồn tin cậy; admission và signature checks cũng không thay Linux privilege limits, secrets management hoặc runtime monitoring. **Mục tiêu không phải chạy `cosign verify` hay `notation verify` cho ra chữ PASS, mà là có bằng chứng rằng đúng artefact đã được ký bởi đúng bên có thẩm quyền, được phê duyệt theo đúng chính sách và đang thật sự chạy tại nơi tổ chức dự định.**

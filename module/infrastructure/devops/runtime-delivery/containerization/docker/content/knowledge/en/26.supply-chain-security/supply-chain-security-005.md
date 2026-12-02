# Chữ ký và thông tin xác nhận quá trình dựng image

Khi triển khai một Docker image, biết rằng `docker pull` thành công hoặc container khởi động được **chưa chứng minh image đó được tạo từ mã nguồn đã duyệt và qua một quy trình build đáng tin cậy**. Một tag như `team/web:1.4` có thể bị đẩy lại. Tài khoản registry bị chiếm có thể thay image. Một workflow CI bị chỉnh sửa có thể tạo artifact không mong muốn dù tên repository không đổi.

Bảo mật chuỗi cung ứng container cần trả lời ít nhất **ba câu hỏi khác nhau**:

1. **Đang triển khai chính xác artifact nào?** → Dùng **content digest** `sha256:...` của OCI image/index thay vì chỉ dựa vào tag.
2. **Ai hoặc hệ thống nào đã chấp nhận/ký artifact đó?** → Dùng **chữ ký số** với public key hoặc danh tính CI/OIDC có thể xác minh.
3. **Artifact được tạo như thế nào, từ nguồn và vật liệu nào?** → Dùng **build provenance attestation**, thường theo cấu trúc in-toto/SLSA, cộng với **SBOM** cho thành phần phần mềm.

Ba câu hỏi không thể thay thế nhau. Một image được ký có thể vẫn chứa lỗ hổng; một attestation ghi “build từ commit X” có thể không đáng tin nếu bất kỳ ai cũng tự khai báo mà không có danh tính/policy kiểm chứng; một digest nguyên vẹn chỉ chứng minh nội dung không đổi, không chứng minh **ai đã tạo nội dung ấy**.

Bài thuộc chương **An toàn chuỗi cung ứng** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nội dung nối Dockerfile, BuildKit, Buildx, OCI registry, multi-platform images và CI/CD để hình thành chuỗi kiểm chứng: **nguồn mã → bản dựng có provenance/SBOM → digest → chữ ký → xác minh độc lập → triển khai có kiểm soát**.

## 1. Mục tiêu và mô hình mối đe dọa

Sau bài học, người học có thể:

- Phân biệt `tag`, `image ID`, **manifest digest**, **image index digest** và chữ ký.
- Giải thích chữ ký số xác thực **ràng buộc giữa artifact và danh tính/khóa ký**, không bảo đảm mã nguồn “sạch”.
- Đọc được một in-toto attestation: `subject`, `predicateType` và `predicate`.
- Hiểu **SLSA provenance** ghi điều gì và sự khác nhau giữa `mode=min` với `mode=max` của BuildKit.
- Tạo SBOM/provenance bằng `docker buildx build --sbom --provenance --push`.
- Quan sát attestation của image trong registry bằng `docker buildx imagetools inspect`.
- Ký **đúng image digest** bằng Cosign với khóa được quản lý hoặc danh tính keyless OIDC.
- Xác minh chữ ký bằng **đúng issuer và certificate identity**, không chỉ kiểm tra “có bất kỳ chữ ký nào”.
- Phân biệt **BuildKit attestation được gắn vào image index** và **in-toto attestation được ký riêng**.
- Thiết kế release gate từ kiểm tra vulnerability/license/policy đến verify-before-deploy và rollback bằng digest.
- Nhận biết giới hạn của local image store, registry, multi-platform artifact và nguy cơ lộ build arguments trong provenance.

### 1.1. Các cuộc tấn công hoặc sai sót thường gặp

| Tình huống | Hậu quả | Kiểm soát phù hợp |
| --- | --- | --- |
| Tag `:stable` bị thay sang manifest khác | Deploy nhận image khác bản đã duyệt | Pin digest, kiểm tra release metadata |
| Tài khoản registry có quyền push bị chiếm | Artifact giả xuất hiện dưới tên repository hợp lệ | Signature verification và CI identity policy |
| Workflow CI từ branch không tin cậy tạo chữ ký | Image “có chữ ký” nhưng không từ release pipeline | Kiểm tra issuer + workflow identity/ref cụ thể |
| Build lấy dependency/base tag mutable | Build không tái lập hoặc đưa package chưa được duyệt | Pin base digest, lockfiles, provenance materials |
| Dependency có CVE mới | Image vẫn được ký nhưng không còn đạt yêu cầu rủi ro | SBOM, scanning liên tục, policy gate |
| Credential được truyền qua build argument | Có thể lộ qua image history hoặc provenance `mode=max` | BuildKit secret mounts, loại bỏ secret khỏi ARG/ENV |
| Metadata bị tự khai báo sai hoặc giả mạo | Người dùng tin vào “provenance” không có nguồn đáng tin | Ký và ràng buộc builder identity, kiểm tra provenance predicate |
| Image được verify nhưng deploy bằng một tag khác | TOCTOU: kiểm tra A, chạy B | Verify và deploy **cùng một digest** |
| Registry/copy tool làm rơi attestation hoặc signature | Verification ở nơi triển khai thất bại | Kiểm tra OCI metadata sau promotion/mirror |
| Một multi-platform image có biến thể arm64 chưa kiểm thử | Chạy sai image theo CPU của host | Kiểm tra index, từng manifest/platform, provenance/SBOM tương ứng |

**Mục tiêu là xác minh artifact trước khi cho chạy**, không chỉ lưu thêm metadata vì mục đích báo cáo.

## 2. Hình dung đường đi của bằng chứng

~~~mermaid
flowchart LR
    SRC["Source commit + Dockerfile<br/>Dependencies / base images"] --> BUILDER["BuildKit / CI builder"]
    BUILDER --> IMG["Image / OCI index<br/>sha256 digest"]
    BUILDER --> PROV["SLSA provenance<br/>in-toto statement"]
    BUILDER --> SBOM["SBOM / SPDX"]
    PROV --> IMG
    SBOM --> IMG
    IMG --> SCAN["Policy + scan gate"]
    SCAN --> SIGN["Cosign ký đúng digest<br/>CI OIDC hoặc managed key"]
    SIGN --> REG["OCI registry<br/>artifact + signature"]
    REG --> VERIFY["Verify digest, signer identity,<br/>provenance, SBOM, policy"]
    VERIFY --> DEPLOY["Deploy image@sha256:..."]
~~~

**Sơ đồ là kiến trúc đích, không có nghĩa Docker tự làm toàn bộ các bước.** BuildKit có thể tạo SBOM/provenance; Cosign ký; CI policy gate quyết định phát hành; registry lưu artifacts; người triển khai hoặc admission controller phải **thực thi quy tắc xác minh**. `docker run` và `docker compose up` đơn lẻ không mặc định kiểm tra chữ ký Cosign của mọi image.

### 2.1. Bốn loại bằng chứng cần giữ riêng

| Loại | Câu hỏi | Giá trị chứng minh | Giới hạn |
| --- | --- | --- | --- |
| **Digest** | “Byte-level artifact nào?” | Nội dung tham chiếu bởi digest là content-addressed | Không chứng minh nguồn gốc đáng tin |
| **Signature** | “Khóa/danh tính nào ký digest?” | Liên kết artifact với signer sau khi verify cryptography và trust | Signer có thể bị xâm nhập hoặc ký artifact xấu |
| **Provenance attestation** | “Ai build, từ đâu, dùng quy trình nào?” | Dữ kiện về build process, nếu nguồn attestation đáng tin | Có thể không đầy đủ hoặc bị giả nếu không bảo vệ nguồn |
| **SBOM attestation** | “Image chứa package/đối tượng nào?” | Inventory phần mềm theo phạm vi scanner | Không tự chứng minh không có CVE hoặc không bỏ sót package |

**Provenance/SBOM là lời xác nhận có cấu trúc**; chữ ký là cơ chế giúp người nhận kiểm tra rằng bằng chứng/artifact gắn với **đúng chủ thể tin cậy** và không bị đổi theo phạm vi đã ký.

## 3. Tag, digest và những mã định danh thường bị nhầm

Ví dụ:

~~~text
registry.example.com/team/web:1.4.2
registry.example.com/team/web@sha256:<64-hex-digest>
~~~

Hai dòng là **minh họa**, thay registry và digest thực khi chạy. Chúng không tương đương:

- `team/web:1.4.2` là **tag**: một tên con trỏ có thể được gán lại tới artifact khác, trừ khi registry bật immutable tags/policy.
- `team/web@sha256:...` là **digest reference**: trỏ tới nội dung manifest hoặc index được xác định bằng hash.
- `docker image inspect .Id` thường là **image configuration digest/ID** ở local image store, **không mặc nhiên là registry manifest digest**.
- `RepoDigests` cho biết một số registry digest references được local image metadata biết đến, nhưng không thay thế xác minh registry artifact hiện tại hoặc chữ ký.

### 3.1. Image index và platform manifests

Một image đa nền tảng có thể được biểu diễn như:

~~~mermaid
flowchart TD
    TAG["team/web:1.4.2"] --> IDX["OCI image index<br/>sha256:INDEX"]
    IDX --> AMD["linux/amd64 manifest<br/>sha256:AMD"]
    IDX --> ARM["linux/arm64 manifest<br/>sha256:ARM"]
    IDX --> ATT["BuildKit attestation manifests<br/>SBOM / provenance"]
    AMD --> ACFG["Config + layers amd64"]
    ARM --> RCFG["Config + layers arm64"]
~~~

Vì vậy:

- **Index digest** xác định danh sách platform manifests và những descriptors đi kèm trong index.
- **Platform manifest digest** xác định artifact cho một nền tảng cụ thể.
- **Image config digest** là một đối tượng khác bên trong manifest.
- Khi ký index digest, chữ ký ràng buộc **đúng index**; nếu index thay đổi do thêm/bớt manifest, annotations hoặc BuildKit attestation manifests, digest thường đổi.
- Một hệ thống chỉ kiểm tra platform manifest mà bỏ qua index signature cần được cấu hình policy rõ ràng; không tự giả định chữ ký index và chữ ký từng platform manifest là một.

### 3.2. Dùng digest để tránh nhầm giữa kiểm tra và triển khai

~~~bash
# Ví dụ logic cho một digest đã tồn tại, được cấp từ release metadata
IMAGE="registry.example.com/team/web"
DIGEST="sha256:REPLACE_WITH_REAL_64_HEX_DIGEST"
REF="$IMAGE@$DIGEST"

# Khi đã xác thực và có quyền pull:
docker pull "$REF"
~~~

Các giá trị trên là placeholder, **không chạy trước khi thay digest thật**. Muốn bảo đảm image được deploy đúng bản vừa kiểm tra, cần dùng `$REF` từ lúc verify tới lúc `pull`/`run`/`compose`, không chuyển lại sang `:stable`.

### 3.3. Hash không tự là chữ ký

Nếu một kẻ tấn công kiểm soát registry, họ có thể **đăng một artifact khác cùng tag** và cung cấp digest mới hoàn toàn hợp lệ. Bản thân SHA-256 không nói artifact ấy do pipeline được tin cậy tạo ra.

**Một chữ ký đáng tin phải gắn với digest đã chọn** và được xác minh bằng khóa/danh tính mà **bên tiêu thụ tự tin cậy**, không tin một public key bất kỳ được gửi cùng artifact mà không qua trust policy.

## 4. Chữ ký số image: ký điều gì?

Ý tưởng cryptography ở mức khái niệm:

~~~text
Image digest ──> Sign(private key / ephemeral CI key)
                    │
                    ▼
               Signature + identity metadata
                    │
                    ▼
Verify(public key / certificate chain / OIDC identity)
                    │
                    ├── Digest có khớp artifact?
                    ├── Signature có hợp lệ?
                    ├── Signer key/identity có được tin?
                    └── Trust/policy có cho phép release này?
~~~

Chữ ký không “mã hóa Docker image” và không làm image bí mật. Chữ ký cho phép phát hiện artifact bị thay và liên kết hành động ký với một danh tính/khóa theo policy.

### 4.1. Ký bằng khóa được quản lý

Mô hình **key-based**:

- Tổ chức sở hữu private signing key, lý tưởng được bảo vệ trong KMS/HSM hoặc hệ thống quản trị khóa.
- CI được cấp quyền **ký những artifact đã qua policy gate**.
- Consumer giữ public key/trust anchor tương ứng để kiểm tra chữ ký.
- Quy trình phải có key rotation, revocation/incident response và audit.

Ví dụ **chỉ khi đã có khóa và image digest được cấp phép**:

~~~bash
cosign sign --key /secure/path/cosign.key \
  registry.example.com/team/web@sha256:REAL_DIGEST

cosign verify --key /secure/path/cosign.pub \
  registry.example.com/team/web@sha256:REAL_DIGEST
~~~

`REAL_DIGEST` chưa phải giá trị SHA-256 hợp lệ; đây là cú pháp hướng dẫn. **Không tạo private key production trên laptop dùng chung và không commit private key vào Git**. Nếu có private key file, phải bảo vệ bằng cơ chế quản lý khóa của tổ chức; `--key` còn hỗ trợ một số KMS URIs tùy Cosign version/provider.

### 4.2. Keyless signing với OIDC

Trong mô hình **keyless Cosign/Sigstore** điển hình:

1. CI job được nền tảng cấp **OIDC identity token** theo workflow, repository, ref và quyền đã định.
2. Cosign tạo một **khóa ký ngắn hạn** cho phiên ký.
3. Sigstore Fulcio xác minh OIDC identity và cấp **certificate ngắn hạn** gắn public key với signer identity.
4. Cosign ký image digest, đẩy signature/metadata tới registry và có thể tạo bằng chứng trong transparency log Rekor.
5. Bên nhận xác minh signature, certificate chain, issuer, **expected identity** và bằng chứng transparency/timestamp theo phiên bản và trust policy.

Không phải tự tạo và lưu long-lived private signing key trong GitHub Actions secrets. Nhưng **keyless không đồng nghĩa “không có khóa”**; nó sử dụng khóa ngắn hạn và trust infrastructure của CA/OIDC/transparency log.

### 4.3. Keyless không được verify bằng “bất kỳ danh tính nào”

Với GitHub Actions, một release workflow ở đường dẫn minh họa:

~~~text
https://github.com/example-org/example-app/.github/workflows/release.yml@refs/heads/main
~~~

thường có issuer:

~~~text
https://token.actions.githubusercontent.com
~~~

Kiểm tra keyless signature bằng exact identity + issuer:

~~~bash
cosign verify \
  --certificate-identity \
    "https://github.com/example-org/example-app/.github/workflows/release.yml@refs/heads/main" \
  --certificate-oidc-issuer \
    "https://token.actions.githubusercontent.com" \
  "ghcr.io/example-org/example-app@sha256:REAL_DIGEST"
~~~

**Đây chỉ là mẫu**: cần image đã được ký, digest hợp lệ, Cosign được cài và network/registry credentials phù hợp. Identity thật có thể khác nếu dùng release từ tag, reusable workflow, CI provider khác hoặc cấu hình signer khác.

Một signature hợp lệ của `feature-branch` hoặc fork **không** đạt policy “chỉ release workflow của repo gốc trên `main`”, ngay cả khi dùng cùng hệ thống Sigstore.

### 4.4. Vai trò của Fulcio, Rekor và trust root

| Thành phần | Vai trò | Phải kiểm tra |
| --- | --- | --- |
| **OIDC provider** | Xác nhận danh tính workload của CI/job | Issuer và claims phù hợp |
| **Fulcio / certificate authority** | Cấp certificate ký ngắn hạn cho identity | Certificate chain tới trust root đáng tin |
| **Rekor / transparency log** | Ghi và hỗ trợ kiểm tra bằng chứng hoạt động ký | Bằng chứng inclusion/timestamp theo Cosign version |
| **Registry** | Lưu image và artifacts liên quan chữ ký | Có lưu/pull signature/referrers đúng không |
| **Cosign verifier** | Kiểm tra cryptography, trust, signer claims | Exact identity/issuer hoặc public key đã duyệt |
| **Deploy policy** | Chấp nhận/từ chối image theo điều kiện tổ chức | Không chỉ “có signature bất kỳ” |

Việc một signature được ghi trong transparency log giúp tăng **khả năng kiểm toán và phát hiện** hoạt động ký, **không tự chứng minh** source code hay build environment không bị tấn công.

### 4.5. Registry lưu chữ ký thế nào?

Cosign có thể sử dụng OCI artifacts/referrers hoặc các cơ chế tương thích registry/tool version để lưu chữ ký **bên cạnh image**. Không được mặc định chữ ký nằm trong filesystem layers của image.

Một tool mirror/promotion thiếu hỗ trợ OCI referrers hoặc legacy signature tags có thể copy image nhưng **không copy đầy đủ metadata ký**. Sau mỗi lần promote hoặc mirror, cần chạy lại `cosign verify` trên **đích mới**, không chỉ so tag.

## 5. Provenance attestation: xác nhận quá trình build

**Build provenance** là bằng chứng mô tả **quá trình tạo ra artifact**, thường theo SLSA provenance specification. Những thông tin có thể gồm:

- Nguồn mã/repository và Git commit revision.
- Dockerfile/build frontend hoặc định nghĩa build.
- Builder identity, nền tảng thực thi và thời điểm build.
- Build parameters và environment theo mức độ ghi nhận.
- Materials đầu vào như base images, source hoặc dependencies với các định danh tương ứng.
- Subject: artifact digest mà lời xác nhận đang nói tới.

**Không phải mọi provenance được tạo ra đều đầy đủ các trường trên**. Mức độ phụ thuộc BuildKit version, source context, flags, SLSA schema version và loại dữ liệu BuildKit quan sát được.

### 5.1. Cấu trúc in-toto statement

Một provenance attestation thường được biểu diễn bằng **in-toto Statement**, có các trường:

~~~json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.com/team/web",
      "digest": {
        "sha256": "PLACEHOLDER_REAL_DIGEST_VALUE"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.invalid/build-type",
      "externalParameters": {},
      "resolvedDependencies": []
    },
    "runDetails": {
      "builder": {
        "id": "https://example.invalid/ci-builder"
      }
    }
  }
}
~~~

**Mẫu cấu trúc minh họa** theo ý tưởng in-toto/SLSA v1, không phải output BuildKit thực hoặc attestation đã được ký. Giá trị `PLACEHOLDER...` không phải digest hợp lệ, các URLs `example.invalid` cố ý không tồn tại.

| Trường | Ý nghĩa |
| --- | --- |
| `_type` | Schema của in-toto Statement |
| `subject` | Artifact được xác nhận, gồm digest |
| `predicateType` | Loại assertion, ví dụ SLSA provenance |
| `predicate` | Nội dung đặc thù của loại assertion |
| `buildDefinition` | Mô tả những đầu vào/yêu cầu build theo schema |
| `runDetails` | Mô tả thực thi và builder identity theo schema |

SLSA provenance v0.2 và v1 có **khác biệt cấu trúc đáng kể**. Không viết parser kiểm tra các trường v1 rồi áp máy móc vào mọi attestation v0.2.

### 5.2. Subject không được chỉ giống tên image

Nếu provenance nói về một digest khác với image đang triển khai, không được chấp nhận. Policy phải đối chiếu **artifact subject digest** với image/index digest thực tế.

Cũng cần đối chiếu **builder identity, source repository, commit/ref và build parameters** với kỳ vọng, không chỉ nhìn thấy chữ `predicateType: slsa...`.

### 5.3. “Có provenance” chưa chứng minh quy trình build đáng tin

Một kẻ tấn công có thể tự viết JSON “source từ main”, rồi đính kèm nó vào một artifact. Nếu không kiểm tra **attestation được tạo bởi builder đáng tin, integrity và identity**, nội dung đó chỉ là lời tự khai.

Để khẳng định nguồn gốc, cần:

- Builder hoặc pipeline có phân quyền/khả năng cô lập theo threat model.
- Input source/ref đã được bảo vệ (branch protection, review).
- Attestation được tạo trong hoặc từ build process đã kiểm soát.
- Bằng chứng được cryptographically bound tới artifact theo sơ đồ kiểm chứng được chọn.
- Consumer kiểm tra chính sách, không chỉ đọc metadata.

### 5.4. SLSA không phải nhãn “đã an toàn tuyệt đối”

SLSA là bộ yêu cầu/thực hành theo cấp độ cho supply-chain integrity. Việc một tool phát ra `SLSA provenance` **không tự có nghĩa** toàn bộ hệ thống đạt một SLSA build level nhất định.

Mức độ bảo đảm còn phụ thuộc tính toàn vẹn của builder, cách cô lập CI jobs, kiểm soát source, tính chống sửa của attestation, trust verification và chính sách triển khai thực tế.

## 6. BuildKit provenance: mode=min, mode=max và schema version

Docker BuildKit/Buildx hỗ trợ tạo provenance bằng tùy chọn `--provenance` hoặc `--attest=type=provenance,...`.

~~~bash
# Explicit minimal provenance
docker buildx build --provenance=mode=min .

# Ghi nhiều build metadata hơn
docker buildx build --provenance=mode=max .

# Chọn schema SLSA provenance v1 khi Buildx/BuildKit hỗ trợ
docker buildx build --provenance=mode=max,version=v1 .
~~~

Những lệnh trên chỉ minh họa flags; muốn attestation **được lưu bền vững cùng artifact**, cần chọn exporter có hỗ trợ (đặc biệt **`--push` tới registry** hoặc containerd image store phù hợp). Đừng kết luận attestation đã được lưu chỉ vì dòng build command có flag.

### 6.1. So sánh min và max

| Thuộc tính | `mode=min` | `mode=max` |
| --- | --- | --- |
| Mức thông tin | Ít hơn, tập trung thông tin nền tảng | Nhiều chi tiết build, thuận lợi audit |
| Source/materials | Có thể có repository/revision, build materials theo điều kiện | Thêm chi tiết build/LLB và source mappings |
| Dockerfile details | Không chứa mọi chi tiết như max | Có thể ghi đầy đủ Dockerfile dưới dạng base64 |
| Build arg values | Không đưa đầy đủ giá trị build args | **Có thể ghi rõ các giá trị build arguments** |
| Nguy cơ metadata disclosure | Thấp hơn | **Cần review dữ liệu nhạy cảm và tính công khai registry** |
| Phù hợp | Khởi đầu an toàn cho nhiều hệ thống | Khi cần trace/audit sâu và đã loại bỏ secret misuse |

BuildKit thường tạo **minimal provenance mặc định** cho bản dựng phù hợp, nhưng attestation có thể không được bảo toàn trong local image store cũ hoặc với exporter không hỗ trợ cùng cách.

### 6.2. Cảnh báo lớn: build arguments không phải secrets

Không làm:

~~~dockerfile
ARG API_TOKEN
RUN echo "Using token"
~~~

và truyền secret qua:

~~~bash
# Ví dụ cần TRÁNH: secret có thể lộ qua build metadata/provenance
docker buildx build --build-arg API_TOKEN=REAL_SECRET_VALUE .
~~~

Ngay cả khi câu lệnh `RUN` không in token, **provenance mode=max có thể ghi giá trị build argument**; thêm vào đó, image history/build logs/cache cũng có thể chứa dữ liệu tùy Dockerfile.

Thay vào đó, dùng **BuildKit secret mount** cho một bước cần credential:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

RUN --mount=type=secret,id=build_token,required=true \
    test -s /run/secrets/build_token
~~~

Build có thể nhận secret từ nguồn được quản trị:

~~~bash
# Mẫu: biến môi trường BUILD_TOKEN phải được cấp qua secret manager,
# không in ra log, không hard-code trong command.
docker buildx build \
  --secret id=build_token,env=BUILD_TOKEN \
  --provenance=mode=max \
  .
~~~

Với ví dụ trên, `RUN` chỉ kiểm tra file có nội dung và không cố đưa secret vào image. **Secret mount bảo vệ secret tốt hơn ARG**, nhưng ứng dụng/build script vẫn có thể tự làm lộ secret nếu `cat`, copy, ghi log hoặc nhúng nó vào output. Không có flag nào sửa được việc script cố ý công khai secret.

### 6.3. Khi nào cần version v1?

Buildx/BuildKit hiện hỗ trợ tham số `version=v1` ở provenance attestation theo phiên bản phù hợp. Nếu verifier/policy cần SLSA v1, phải chỉ định và kiểm tra output:

~~~bash
docker buildx build \
  --provenance=mode=max,version=v1 \
  --sbom=true \
  --push \
  -t registry.example.com/team/web:release-candidate \
  .
~~~

**Không chạy lệnh này khi chưa có registry repository và quyền push**, và chưa kiểm tra Dockerfile không lộ dữ liệu qua provenance mode=max. Nếu verifier chỉ hiểu SLSA v0.2, chọn schema tương thích hoặc cập nhật policy/parser.

## 7. SBOM: biết image chứa gì, không phải chứng thư sạch CVE

**Software Bill of Materials (SBOM)** là bảng kê thành phần phần mềm, có thể gồm tên gói, phiên bản, nguồn, license, các quan hệ dependency, package identifiers hoặc file inventory.

Docker Buildx có thể tạo **SBOM attestation**:

~~~bash
docker buildx build --sbom=true .
~~~

Cú pháp tương đương về mục đích:

~~~bash
docker buildx build --attest=type=sbom .
~~~

BuildKit tạo SBOM dưới dạng metadata; format thường gặp là **SPDX JSON** theo in-toto SBOM predicate. Nội dung thực phụ thuộc scanner và scope quét.

### 7.1. SBOM phục vụ những quyết định gì?

| Nhu cầu | SBOM hỗ trợ | Việc cần làm thêm |
| --- | --- | --- |
| Tra xem phiên bản library | Có thể liệt kê package/version | Xác minh inventory đầy đủ theo nền tảng |
| Đánh giá CVE | Là input cho vulnerability matching | Scanner, advisory feed, policy, triage |
| License compliance | Có license metadata theo khả năng scanner | Review giấy phép và nghĩa vụ pháp lý |
| Incident một dependency | Tìm image bị ảnh hưởng theo package | Tracking deployment, nguồn dữ liệu tin cậy |
| So sánh hai lần build | Diff package inventory | Xác định lý do thay đổi và kiểm tra provenance |

**Một SBOM không phải kết quả scan CVE**. Một scan không thấy CVE không chứng minh image an toàn vĩnh viễn: CVE mới có thể được công bố sau ngày phát hành.

### 7.2. Multi-stage build có thể tạo khoảng mù trong SBOM

Ví dụ Dockerfile có build stage chứa compiler nhưng final stage chỉ có binary. SBOM quét final image mặc định có thể **không liệt kê toolchain/build dependencies** ở các stages trước đó.

BuildKit hỗ trợ cấu hình phạm vi SBOM scan bằng `BUILDKIT_SBOM_SCAN_STAGE` và `BUILDKIT_SBOM_SCAN_CONTEXT` theo Dockerfile syntax:

~~~dockerfile
# syntax=docker/dockerfile:1
ARG BUILDKIT_SBOM_SCAN_CONTEXT=true

FROM alpine:3.21 AS build
ARG BUILDKIT_SBOM_SCAN_STAGE=true
RUN apk add --no-cache ca-certificates

FROM alpine:3.21
COPY --from=build /etc/ssl/certs/ca-certificates.crt \
  /etc/ssl/certs/ca-certificates.crt
CMD ["sh", "-c", "echo ready"]
~~~

Ví dụ chỉ để minh họa scope và không khẳng định mọi package từ build stage phải có trong runtime SBOM. Docker Docs lưu ý những ARG đặc biệt này phải được **khai báo trong Dockerfile**; chỉ truyền `--build-arg BUILDKIT_SBOM_SCAN_STAGE=...` khi Dockerfile không khai báo `ARG` tương ứng có thể không có tác dụng.

Lựa chọn scan stages/context tăng độ nhìn thấy của build materials nhưng có thể tăng kích thước metadata và yêu cầu đánh giá **những file nhạy cảm có thể xuất hiện trong inventory**.

## 8. Buildx exporters và nơi attestation tồn tại

Không phải mọi cách export image đều giữ attestation như nhau.

| Đầu ra | Dạng ví dụ | Hành vi attestation cần nhớ |
| --- | --- | --- |
| Registry | `--push` hoặc `--output=type=registry` | Attestations gắn với OCI image/index và được lưu trong registry khi hỗ trợ |
| Containerd image store | Buildx/Engine có containerd store | Có thể lưu OCI index/attestations theo cấu hình và driver |
| Classic Docker image store | `--load` hoặc docker driver với classic store | Không hỗ trợ image indices/attestations theo cách hiện đại; có thể mất metadata hoặc báo lỗi |
| Local exporter | `--output=type=local,dest=...` | Xuất filesystem và một số attestation JSON file, **không phải registry image** |
| Tar exporter | `--output=type=tar,...` | Có thể xuất attestation file riêng; không tương đương với OCI index có signature |
| Plain `docker save` / image tar | Lưu dữ liệu image theo cách tool hỗ trợ | Không giả định Cosign signatures/OCI referrers được lưu đầy đủ |

Docker Docs nhấn mạnh: **classic image store không chứa được image index có attestations**. Để lưu và kiểm tra metadata cùng image, nên **push trực tiếp tới registry** hoặc dùng containerd image store và builder/driver tương thích.

### 8.1. Kiểm tra builder trước khi kết luận

~~~bash
docker version
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
~~~

Các lệnh này quan sát builders và capabilities, **không tự bật containerd image store**. Nếu `docker` driver trên Engine classic store báo lỗi attestation không được hỗ trợ, xem cấu hình Docker Engine/Desktop và lựa chọn `docker-container` driver hoặc containerd store theo hướng dẫn chính thức.

Không chỉ tắt provenance/SBOM để tránh lỗi mà vẫn khẳng định pipeline đã giữ đầy đủ supply-chain evidence.

### 8.2. Vì sao local --load có thể đánh lừa?

Một workflow thử:

~~~bash
docker buildx build \
  -t example/web:local \
  --provenance=mode=max \
  --sbom=true \
  --load \
  .
~~~

Có thể không lưu được attestation trong classic image store hoặc không tạo output như mong muốn. Khi sau đó `docker image inspect example/web:local` không thấy provenance, chưa thể kết luận BuildKit không tạo metadata; **exporter/store có thể không hỗ trợ lưu nó**.

Ngược lại, build rồi `--push` có thể giữ attestations ở registry, nơi dùng `imagetools inspect` để xác minh.

## 9. Thực hành A: tạo và xem build metadata không cần ký

Bước đầu chỉ dùng Docker và Buildx trên môi trường học. **Không cần registry login hoặc signing identity**, và chưa thực hiện ký. Người học tạo một project ví dụ riêng:

~~~text
image-evidence-lab/
├── Dockerfile
├── app.py
└── .dockerignore
~~~

### 9.1. Tạo app.py tối giản

~~~python
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"image-evidence-lab\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
~~~

Ứng dụng chỉ dùng standard library và không chứa secret. `HTTPServer` là ví dụ học tập, không phải WSGI/ASGI production server.

### 9.2. Dockerfile và .dockerignore

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine
WORKDIR /app
COPY --chown=10001:10001 app.py ./app.py
USER 10001:10001
EXPOSE 8080
CMD ["python", "app.py"]
~~~

~~~dockerignore
.git
.env
.env.*
*.pem
*.key
secrets/
__pycache__/
*.pyc
.venv/
~~~

Trong production, base image tag nên được pin theo digest và dependencies được khóa bằng lockfile khi có. Ở lab, tag đơn giản giúp tập trung vào attestations.

### 9.3. Kiểm tra bản dựng local

~~~bash
docker buildx ls
docker buildx build \
  --platform linux/amd64 \
  --provenance=mode=min \
  --sbom=true \
  --output type=local,dest=./build-export \
  .
~~~

Local exporter không tạo image registry; nó xuất filesystem và các tệp metadata phù hợp vào thư mục `build-export`. Trên phiên bản Buildx hỗ trợ, có thể thấy các tệp JSON attestation trong root thư mục export, ví dụ `sbom.spdx.json`.

Xem:

~~~bash
ls -la ./build-export
find ./build-export -maxdepth 1 -type f -name '*.json' -print
~~~

Không khẳng định tất cả Buildx versions dùng cùng tên file metadata; xem output thực tế. **Đây chưa phải “image được ký”**, và chưa có cơ chế chứng minh độc lập rằng metadata do một builder đáng tin tạo.

### 9.4. Vì sao không ký output local này bằng cách giả lập digest?

Local export không phải image index đẩy tới registry. Không dùng hash của `app.py`, một file tar hoặc `docker image inspect .Id` thay thế bừa bãi cho **registry image/index digest** rồi gọi đó là image signature.

Phần tiếp theo thực hiện **registry workflow có điều kiện** để nhìn thấy một digest chính xác.

## 10. Thực hành B: Buildx push image kèm provenance và SBOM

Điều kiện bổ sung:

- Có OCI registry repository **do bạn sở hữu hoặc được cấp quyền ghi**.
- Đã xác thực bằng `docker login` qua cơ chế của registry; không đặt token trong câu lệnh, Dockerfile hay source.
- Registry hỗ trợ OCI image indices và metadata cần thiết.
- Docker Buildx/BuildKit tương thích với attestation flags.
- Không dùng registry production/release tag cố định cho thử nghiệm.

### 10.1. Đặt image reference thuộc quyền quản lý

~~~bash
# Thay bằng registry namespace được phép ghi
IMAGE="registry.example.com/team/image-evidence-lab"
TAG="lab-candidate-004"
~~~

`registry.example.com` là placeholder. **Đừng push lệnh mẫu trước khi thay bằng repository thực và đã xác minh quyền**.

### 10.2. Build và push với attestations

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --provenance=mode=min \
  --sbom=true \
  --metadata-file build-metadata.json \
  --tag "$IMAGE:$TAG" \
  --push \
  .
~~~

Trong ví dụ:

- `--platform linux/amd64`: tạo một bản ứng dụng cho amd64; thay platform nếu host/registry dùng kiến trúc khác.
- `--provenance=mode=min`: yêu cầu provenance có phạm vi tối thiểu.
- `--sbom=true`: yêu cầu SBOM attestation.
- `--metadata-file`: ghi metadata build để đọc **digest vừa push**.
- `--tag`: gán một candidate tag; tag này **không phải trust anchor**.
- `--push`: lưu image/index và metadata vào registry nếu exporter/registry hỗ trợ.

Nếu buildx báo không có builder phù hợp, kiểm tra `docker buildx ls`/driver và cấu hình store; không tự tắt attestations để bỏ qua yêu cầu của bài.

### 10.3. Lấy digest thật sau push

~~~bash
# Cần có jq để trích xuất trường JSON
jq -r '."containerimage.digest"' build-metadata.json
~~~

Kết quả thường có dạng:

~~~text
sha256:<64-hex-characters>
~~~

Đây là **mẫu định dạng**, không phải giá trị digest thực. Có thể đọc digest trên `docker buildx imagetools inspect` hoặc từ output của build action/registry.

Trong Bash khi đã có `jq`:

~~~bash
DIGEST="$(jq -r '."containerimage.digest"' build-metadata.json)"
test -n "$DIGEST"
test "$DIGEST" != "null"
REF="$IMAGE@$DIGEST"
printf 'Published reference: %s\n' "$REF"
~~~

**Không tiếp tục ký nếu `DIGEST` rỗng, null hoặc sai định dạng**. Với production script, kiểm tra cả regex `^sha256:[0-9a-f]{64}$` và abort khi không khớp.

### 10.4. Xác minh OCI index trên registry

~~~bash
docker buildx imagetools inspect "$REF"
~~~

Output có thể cho thấy:

~~~text
Name:      registry.example.com/team/image-evidence-lab@sha256:...
MediaType: application/vnd.oci.image.index.v1+json
Digest:    sha256:...
Manifests:
  ... linux/amd64
  ... unknown/unknown (attestation-manifest)
~~~

Khối trên là output minh họa; một vài platform/registry/BuildKit versions có thể dùng format/annotation khác. Entry `unknown/unknown` có annotation `vnd.docker.reference.type: attestation-manifest` **không phải image container chạy được**, mà là descriptor metadata liên quan tới platform image.

### 10.5. Đọc provenance và SBOM

~~~bash
docker buildx imagetools inspect "$REF" \
  --format '{{ json .Provenance.SLSA }}'

docker buildx imagetools inspect "$REF" \
  --format '{{ json .SBOM.SPDX }}'
~~~

Các biểu thức là Go templates được Docker Buildx hỗ trợ theo metadata có sẵn. Nếu image đa nền tảng, có thể cần chọn platform-specific entry bằng expression phù hợp, ví dụ:

~~~bash
docker buildx imagetools inspect "$REF" \
  --format '{{ json (index .SBOM "linux/amd64").SPDX }}'
~~~

Chỉ xem kết quả **không tương đương cryptographic verification**. Nó cho phép kiểm tra dữ kiện build/SBOM mà registry trả về; bước ký và verify sẽ thêm ràng buộc danh tính với digest.

### 10.6. Kiểm tra thông tin nguồn và vật liệu có đủ không

Hãy thử đối chiếu:

- `subject` có trỏ tới đúng artifact?
- `source`/revision có tồn tại và đúng commit đã duyệt không?
- Base image materials có digest hoặc identifier thích hợp không?
- Builder identity đã được thiết lập theo quy trình không?
- `predicateType` và SLSA schema có tương thích policy parser không?
- SBOM có liệt kê những packages runtime thật sự có trong image không?
- Có thông tin nào không nên công khai xuất hiện trong metadata không?

Nếu source là thư mục local **không gắn Git metadata** hoặc Git context thiếu điều kiện, provenance có thể không chứa repository/commit như mong đợi. Đừng tự bịa revision khi metadata không đủ: hãy sửa quy trình build để có nguồn truy xuất được.

## 11. Thực hành C: ký image digest bằng Cosign

Đây là **bước tạo hoặc đẩy metadata chữ ký tới registry**; chỉ thực hiện khi có quyền với image repository và danh tính signing được tổ chức cho phép.

### 11.1. Cách A: keyless signing trong CI

Ở CI platform có OIDC được thiết lập phù hợp (ví dụ GitHub Actions với quyền `id-token: write`), sau khi image candidate đã push và qua release gates:

~~~bash
# REF phải là registry/image@sha256:REAL_DIGEST,
# không phải một tag mutable.
cosign sign --yes "$REF"
~~~

Theo mô hình Sigstore keyless được hỗ trợ, Cosign nhận OIDC identity, ký digest và lưu signature/verification evidence. `--yes` dành cho môi trường tự động chấp nhận bước xác nhận của Cosign, **không phải flag bỏ qua bước verify**.

Lệnh có thể yêu cầu tương tác/đăng nhập khi chạy trên máy người dùng, và có thể thất bại nếu OIDC, Fulcio/Rekor hoặc registry chưa được cấu hình. **Không ngụ ý keyless signing chạy được trên mọi máy offline**.

### 11.2. Cách B: khóa được quản lý

Nếu tổ chức dùng KMS/HSM hoặc public/private key đã tạo:

~~~bash
cosign sign \
  --key /secure/path/cosign.key \
  "$REF"

cosign verify \
  --key /secure/path/cosign.pub \
  "$REF"
~~~

Ở ví dụ này `/secure/path/cosign.key` phải là **khóa được quản trị thật**, không được tạo tùy tiện trên máy chủ chung. Khi dùng KMS, thay `--key` bằng URI của nhà cung cấp tương thích và kiểm soát IAM theo policy.

### 11.3. Vì sao sign phải diễn ra sau push?

Cosign ký **image digest tồn tại trong registry**. Tại thời điểm đó registry đã có artifact/index để tham chiếu. Một local image `:latest` trước push chưa chắc có **cùng manifest/index digest cuối cùng** sau export.

Dòng thời gian đúng:

~~~text
Build → attach provenance/SBOM → push → nhận index digest
  → scan/policy pass → cosign sign image@sha256:...
  → verify → phát hành/cho deploy
~~~

Nếu **xây lại image** rồi gán tag release, digest có thể thay; chữ ký của image cũ không tự áp lên image mới. Muốn retag cùng artifact, dùng công cụ copy/promote giữ nguyên digest và kiểm tra sau đó.

### 11.4. Chữ ký và nội dung image không có nghĩa “đã sạch”

Một người có quyền ký vẫn có thể cố tình ký image chứa malware, CVE hoặc backdoor. Chữ ký xác thực **ai ký image nào**, không kiểm định mọi quyết định kỹ thuật/đạo đức của signer.

Vì thế cần **release gate trước sign**: kiểm tra code review, dependency policy, scanning, tests, provenance requirements, source identity và các approvals bắt buộc.

## 12. Verify keyless signature và các điều kiện không thể bỏ

Sau khi CI ký `$REF` bằng GitHub Actions workflow `release.yml` trong repository mẫu:

~~~bash
EXPECTED_IDENTITY="https://github.com/example-org/example-app/.github/workflows/release.yml@refs/heads/main"
EXPECTED_ISSUER="https://token.actions.githubusercontent.com"

cosign verify "$REF" \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER"
~~~

Kết quả verify thành công mới chứng minh **theo trust model của Cosign** rằng signature hợp lệ, phù hợp certificate issuer và workflow identity được yêu cầu. Nếu image chưa từng được ký bằng workflow đó, lệnh phải thất bại.

### 12.1. Những điều verifier phải kiểm tra

1. **Đúng digest**, không chỉ tag.
2. Chữ ký cryptographically hợp lệ cho digest ấy.
3. Public key hoặc certificate chain đến **trust root** đã được chấp nhận.
4. Certificate identity và OIDC issuer **phù hợp danh tính release được duyệt**.
5. Transparency log/inclusion/timestamp evidence theo phiên bản Cosign và policy.
6. Artifact, source commit/ref, builder identity và release gate đáp ứng chính sách bổ sung khi có.
7. Nếu có riêng attestation được ký, verify signed attestation và predicate.
8. Chỉ cho deploy **chính xác digest đã xác minh**.

**Không dùng wildcard regex rộng kiểu `.*` làm signer policy production**. Nó dễ biến yêu cầu “đúng workflow release” thành “bất kỳ người nào có chứng thư hợp lệ”.

### 12.2. Những trường hợp verify phải fail

| Kịch bản | Kết quả mong muốn |
| --- | --- |
| Tag bị chuyển tới digest chưa được ký | Không chấp nhận digest mới |
| Signature hợp lệ nhưng từ workflow branch `dev` | Không chấp nhận nếu policy yêu cầu `main` |
| Chữ ký từ repository fork | Không chấp nhận identity khác |
| Certificate issuer không đúng provider | Không chấp nhận |
| Chỉ có provenance JSON nhưng không có chữ ký cần thiết | Không chấp nhận nếu policy yêu cầu signed artifact |
| Chữ ký hợp lệ nhưng CVE policy fail | Không release/deploy |
| Đúng signature nhưng `subject` của attestation là artifact khác | Không chấp nhận attestation cho image hiện tại |
| Không thể kiểm tra trust roots/signature vì lỗi dịch vụ | Fail closed theo security policy; không lặng lẽ bỏ verify |

### 12.3. Khi workflow name hoặc ref đổi

Keyless identity có thể đổi khi:

- Rename/move `.github/workflows/release.yml`.
- Thay branch `main` thành `release`.
- Release từ Git tag thay vì branch.
- Thay tổ chức/repository.
- Chuyển sang reusable workflow.
- Di chuyển sang CI provider khác.

**Phải cập nhật verification policy có review**, không tạm chuyển sang `--certificate-identity-regexp=.*` để vượt lỗi.

## 13. BuildKit attestation được gắn vào index khác signed attestation

Đây là **phân biệt kỹ thuật quan trọng nhất** của bài:

- **BuildKit provenance/SBOM attestation:** dữ liệu in-toto có cấu trúc do builder tạo và lưu dưới dạng OCI metadata của image/index.
- **Cosign image signature:** chữ ký cho digest của image/index, gắn với identity/key có thể xác minh.
- **Cosign signed in-toto attestation:** một predicate được đóng gói thành in-toto statement, **ký riêng** (thường theo DSSE) và liên kết với artifact subject.

### 13.1. BuildKit attestation có được bảo vệ bởi image signature không?

Khi BuildKit lưu provenance/SBOM **trong index** và Cosign ký **đúng index digest cuối cùng**, chữ ký ràng buộc nội dung index, gồm các descriptors tới attestation manifests trong index. Nếu index bị đổi, digest cũng đổi và chữ ký cũ không hợp lệ cho digest mới.

Nhưng:

- Provenance blob do BuildKit tạo **không nhất thiết có chữ ký DSSE độc lập**.
- Một policy engine cụ thể có thể yêu cầu **signed in-toto attestations riêng**, không chỉ image index signature.
- Registry/copy tool cần giữ format/objects mà verifier dùng.
- Một attestation độc lập được thêm sau khi ký có thể không nằm trong index digest ban đầu; phải xác định rõ **đối tượng nào được ký và xác minh**.

**Đừng đồng nhất “image chứa attestation” với “attestation đã được ký bởi trusted builder”.**

### 13.2. Tạo signed SBOM attestation riêng khi policy cần

Nếu BuildKit SBOM đã có trong registry, một quy trình CI có thể trích nó ra:

~~~bash
docker buildx imagetools inspect "$REF" \
  --format '{{ json .SBOM.SPDX }}' > sbom.spdx.json
~~~

Sau khi kiểm tra file không rỗng, đúng schema/phạm vi và không chứa dữ liệu không được phép công khai:

~~~bash
cosign attest --yes \
  --type spdxjson \
  --predicate sbom.spdx.json \
  "$REF"
~~~

Lệnh `cosign attest` cần **OIDC keyless phù hợp hoặc signing key**, registry write permission và phiên bản Cosign tương thích. Nó tạo **một attestation được ký riêng**; không có nghĩa toàn bộ provenance do BuildKit đã được ký riêng theo cùng cách.

### 13.3. Xác minh signed attestation riêng

Một ví dụ khi Cosign và registry/policy hỗ trợ:

~~~bash
cosign verify-attestation \
  --type spdxjson \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER" \
  "$REF"
~~~

Không chỉ kiểm tra lệnh exit code: cần đánh giá **predicate content**, subject digest, format và policy. Một SBOM được ký bởi release workflow vẫn có thể **thiếu package** hoặc dùng scanner đã lỗi thời.

**Chú ý:** CLI `verify-attestation` xác minh một Cosign-signed attestation theo cơ chế Cosign; nó không mặc nhiên xác minh mọi BuildKit attestation nằm trong image index như một chữ ký DSSE độc lập.

## 14. Ví dụ GitHub Actions: build, attest, sign, verify

Đoạn workflow dưới đây minh họa **đúng trình tự và ranh giới trust**, không phải template production có thể copy không cần xem xét. Thay `example-org/example-app` bằng repository và GHCR package thật. Cần permissions hợp lệ, policy gate của tổ chức, bảo vệ nhánh `main`, scanning, tests và secrets management.

Đặt tại `.github/workflows/release.yml` trong repository ứng dụng:

~~~yaml
name: build-sign-verify

on:
  push:
    branches: [main]

permissions:
  contents: read
  packages: write
  id-token: write

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Setup Buildx
        uses: docker/setup-buildx-action@v3

      - name: Login to GHCR
        uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build and push candidate with evidence
        id: build
        uses: docker/build-push-action@v6
        with:
          context: .
          push: true
          tags: ghcr.io/example-org/example-app:sha-${{ github.sha }}
          provenance: mode=max
          sbom: true

      # IMPORTANT: Đặt tests, vulnerability/license/policy gates
      # ở đây, fail job nếu artifact không đạt. Ví dụ bỏ qua
      # gate thực nên CHƯA đủ điều kiện coi là release production.

      - name: Install Cosign
        uses: sigstore/cosign-installer@v4

      - name: Sign the exact digest
        env:
          IMAGE: ghcr.io/example-org/example-app
          DIGEST: ${{ steps.build.outputs.digest }}
        run: |
          cosign sign --yes "$IMAGE@$DIGEST"

      - name: Verify signer identity and digest
        env:
          IMAGE: ghcr.io/example-org/example-app
          DIGEST: ${{ steps.build.outputs.digest }}
          SIGNER: https://github.com/example-org/example-app/.github/workflows/release.yml@refs/heads/main
          ISSUER: https://token.actions.githubusercontent.com
        run: |
          cosign verify "$IMAGE@$DIGEST" \
            --certificate-identity "$SIGNER" \
            --certificate-oidc-issuer "$ISSUER"
~~~

### 14.1. Vì sao giữ build output digest?

`steps.build.outputs.digest` là artifact digest mà `docker/build-push-action` trả sau push. CI dùng **cùng digest** cho sign và verify; không resolve tag lại ở các bước sau và hy vọng tag chưa bị thay.

### 14.2. Vì sao id-token: write quan trọng?

GitHub Actions cần quyền `id-token: write` để cung cấp OIDC token cho keyless signing. Permission này không phải access token registry; GHCR push sử dụng `packages: write` và quyền repository/package thích hợp.

Giảm quyền job ở mức thấp nhất. Không đưa long-lived Docker registry credentials hoặc signing key vào workflow nếu dùng OIDC/GITHUB_TOKEN đủ nhu cầu.

### 14.3. Tại sao chưa coi mẫu là production-ready?

- **Chưa có tests/scanner/policy gate thực**: comment không thay kiểm thử.
- Actions refs `@v4`, `@v3`, `@v6` là version tags; production nên **pin full commit SHA đã kiểm tra**.
- `provenance: mode=max` yêu cầu kiểm tra không có secret được truyền qua build args và không lộ Dockerfile/metadata.
- Phải cân nhắc bảo vệ `main`, approvals, provenance builder trust, artifact retention và secret exposure trong logs.
- Nếu release workflow nằm ở tag/reusable workflow, identity cần thay cho đúng certificate.
- Cần verify trước deploy, không chỉ verify ở CI rồi để một hệ thống khác tự pull theo `:latest`.
- Hệ thống production có thể cần unsigned-candidate quarantine, SBOM attestation được ký riêng, continuous scanning và retention policy.

### 14.4. Vì sao không ký trước policy gate?

Nếu CI ký mọi image ngay sau build rồi mới chạy scan, một image có lỗ hổng có thể nhận **signature của release workflow** trước khi bị từ chối. Nếu deploy policy chỉ kiểm tra signature mà không hiểu trạng thái gate, nó vẫn có thể được chấp nhận.

Mô hình tốt: **build → collect evidence → evaluate policy → sign → publish release pointer**. Một candidate đã push nhưng chưa ký cần có rule ngăn deploy; chỉ image được ký theo identity đáng tin và đáp ứng policy mới có đường phát hành.

## 15. Verify-before-deploy với Docker Compose

Ví dụ Compose chỉ định image bằng digest:

~~~yaml
services:
  web:
    image: ghcr.io/example-org/example-app@sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST
    ports:
      - "127.0.0.1:18097:8080"
~~~

Đây **chưa phải file chạy được** cho đến khi thay digest bằng giá trị thật và image có app lắng nghe port 8080.

Một quy trình triển khai có thể gồm:

~~~bash
set -euo pipefail

IMAGE="ghcr.io/example-org/example-app"
DIGEST="sha256:REPLACE_WITH_VERIFIED_64_HEX_DIGEST"
REF="$IMAGE@$DIGEST"

EXPECTED_IDENTITY="https://github.com/example-org/example-app/.github/workflows/release.yml@refs/heads/main"
EXPECTED_ISSUER="https://token.actions.githubusercontent.com"

# Fail closed nếu Cosign không verify được
cosign verify "$REF" \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER" \
  >/dev/null

# Chỉ pull đúng digest đã verify
docker pull "$REF"
~~~

**Lệnh chỉ minh họa trong lab chưa có digest thật**. Production có thể dùng policy engine/admission control để từ chối artifact unsigned hoặc identity sai. Với Docker Compose standalone, **việc chạy `cosign verify` trong một script trước `docker compose up` là cơ chế bên ngoài**; bản thân Compose không mặc định thực hiện bước verify ấy.

### 15.1. Tránh kiểm tra A rồi chạy B

Cách **không nên làm**:

~~~bash
cosign verify ghcr.io/example-org/example-app:stable \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER"

# Sau đó pull lại theo tag có thể đã bị thay!
docker compose up -d
~~~

Nếu `compose.yaml` vẫn dùng `:stable`, registry tag có thể chuyển tới digest khác giữa verify và deploy. Để tránh **time-of-check/time-of-use (TOCTOU)**, resolve digest, verify digest và đưa **cùng digest reference** vào artifact deploy.

### 15.2. Digest pinning không phải supply-chain policy đầy đủ

Một file Compose pin digest nhưng **không verify signer** vẫn có thể pin một image do kẻ tấn công tạo ra. Ngược lại, verify signature nhưng deploy bằng tag mutable vẫn có nguy cơ kéo sai bản.

Cần **cả hai**: immutable artifact reference **và** trust/policy verification, cộng với controls cho source/CI.

## 16. Multi-platform builds và chữ ký

Nếu build image cho nhiều kiến trúc:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --provenance=mode=min \
  --sbom=true \
  --tag "$IMAGE:$TAG" \
  --push \
  .
~~~

Registry có thể giữ một **OCI index** gồm:

- Platform image manifest cho `linux/amd64`.
- Platform image manifest cho `linux/arm64`.
- Những BuildKit attestation manifests cho các variants.

Khi người dùng pull `image@sha256:INDEX_DIGEST`, runtime chọn platform manifest thích hợp theo host/runtime. Cần:

1. Kiểm tra đúng **index digest** trước khi ký.
2. Xác định policy verify áp cho **index hay từng platform manifest**.
3. Bảo đảm provenance/SBOM đã được tạo và được kiểm tra cho mọi platform mục tiêu.
4. Chạy smoke tests theo nền tảng; ký index không chứng minh `arm64` đã được thử thật.
5. Không nghĩ `unknown/unknown` attestation manifest là một platform có thể chạy.

Một số hệ thống ký chỉ index; nơi khác có thể cần ký đệ quy hoặc xác minh từng platform manifest. Cosign hỗ trợ cách ký recursive theo phiên bản phù hợp, nhưng **không bật nó tùy tiện** khi policy chỉ yêu cầu root index hoặc registry xử lý signatures khác.

### 16.1. Base image digest và provenance materials

Multi-platform base image thường cũng có một index và các platform-specific manifests. Khi ghi nhận materials/provenance, phải hiểu đang tham chiếu **base index digest hay base platform manifest digest**. Đó là lý do chỉ log `FROM python:3.13-alpine` không đủ chứng minh mọi platform dùng byte-identical dependencies.

## 17. Chính sách tin cậy: cái gì phải được kiểm tra trước release?

Một release gate có thể gồm:

| Nhóm chính sách | Điều kiện mẫu | Công cụ/nguồn bằng chứng |
| --- | --- | --- |
| Artifact identity | Deploy bằng OCI digest đã duyệt | Registry digest, release metadata |
| Image signature | Có signature hợp lệ từ trust root | Cosign verify |
| CI signer identity | Chính xác repository/workflow/ref hoặc key đã duyệt | Fulcio/OIDC certificate claims, key policy |
| Provenance | Đúng build source, revision, builder ID | SLSA/in-toto attestation đã được ràng buộc bảo mật |
| Dependencies | SBOM có inventory đủ phạm vi | SPDX/CycloneDX và scanner phù hợp |
| Vulnerabilities | Không vượt ngưỡng CVE severity/exploitability đã duyệt | Scan engine + advisories + policy |
| License/policy | Thành phần tuân thủ yêu cầu tổ chức | SBOM và compliance rules |
| Build reproducibility | Có khả năng tái lập khi yêu cầu | Source pinning, lockfiles, hermetic builder checks |
| Runtime | Image được phép chạy non-root, ports/mounts đúng | Docker/Compose config, runtime validation |
| Promotion/rollback | Mirror giữ signatures/attestations và digest | Registry verification sau copy |

**Bản thân chữ ký chỉ là một predicate của chính sách**. Một policy mạnh trả lời rõ: *được ký bởi ai, được build ở đâu, từ source nào, sau bước kiểm tra nào, cho release environment nào*.

### 17.1. SLSA provenance không thay source review

Ngay cả khi image được ký bằng release workflow trên `main`, một người được phép merge mã độc lên `main` có thể tạo image “đúng quy trình” nhưng vẫn nguy hiểm. Bảo vệ Git branch, code review, CI permissions, dependency pinning và build isolation vẫn cần thiết.

### 17.2. Minh bạch không thay sự riêng tư

Public Sigstore transparency log có thể làm lộ những metadata như repository name, workflow path, commit SHA hoặc identity của signer. Đối với private repositories, cần đánh giá threat model và chọn private Sigstore/key-based signing hoặc infrastructure phù hợp nếu không thể công khai metadata đó.

### 17.3. Sau ký vẫn phải theo dõi

Ký image không làm CVE mới biến mất và cũng không tự sửa runtime vulnerabilities. Cần tái scan image đang triển khai khi advisory mới xuất hiện, có SBOM tracking, cảnh báo, image rebuild và rollout/rollback có kiểm soát.

## 18. Những ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
| --- | --- |
| “Tag `:v1` là bất biến” | Tag có thể chuyển trỏ nếu registry/policy cho phép |
| “Digest là chữ ký” | Digest chỉ content-addressing; cần trust/signer |
| “Image được ký = image an toàn” | Signature không tự kiểm tra CVE/malware/code |
| “Docker buildx tạo provenance tức đã được Cosign ký” | BuildKit attestation không nhất thiết là signed DSSE attestation |
| “SBOM = đã scan không có CVE” | SBOM là inventory, scan/policy là bước khác |
| “Một lần `docker image inspect` cho mọi registry attestation” | Classic image store và registry metadata khác nhau |
| “`--load` và `--push` giữ evidence như nhau” | Attestation support phụ thuộc exporter/image store |
| “`mode=max` luôn tốt và không rủi ro” | Có thể lộ build-arg values/Dockerfile |
| “Đưa token qua `ARG` là an toàn nếu không echo” | ARG có thể hiện trong provenance/history và nơi khác |
| “Cosign verify không cần xác định signer” | Keyless identity/issuer cụ thể là phần quan trọng của policy |
| “Một ký tự trong image ref giống là đủ” | Phải verify exact digest, không chỉ tên |
| “Verify trước rồi deploy tag cũng được” | TOCTOU nếu tag mutable |
| “Copy image sang registry khác giữ signature” | Phải kiểm tra referrers/signatures ở đích |
| “Có SLSA JSON là đạt một SLSA level” | Còn phụ thuộc builder trust và yêu cầu toàn hệ thống |
| “Ký index có nghĩa mọi platform đã được test” | Multi-platform tests/metadata vẫn phải kiểm tra |

## 19. Troubleshooting build attestations và signatures

| Triệu chứng | Khả năng liên quan | Cách kiểm tra |
| --- | --- | --- |
| `Attestation is not supported for the docker driver` | Classic Docker image store | Docker Engine/containerd store, Buildx driver, `--push` |
| Build xong `docker image inspect` không thấy provenance | Dùng `--load` với store không hỗ trợ | Inspect image trên registry, kiểm tra exporter |
| `imagetools inspect` không hiện attestation manifest | Build flags, exporter, registry không giữ metadata | Buildx version, `--push`, registry index/referrers |
| Provenance không có Git commit | Build context không có VCS metadata, source khác | Source context/revision, BuildKit settings |
| SBOM rỗng hoặc thiếu build dependencies | Scanner scope mặc định final stage | Scan stage/context và scanner capability |
| `mode=max` làm lộ giá trị build arg | Credential được dùng sai kênh | Ngừng publish, rotate secret, chuyển secret mount |
| Cosign báo `no signatures found` | Image chưa ký, sai digest, registry không giữ signature | Kiểm tra sign/push và exact registry/ref |
| Verify thất bại identity | Workflow path/branch/fork khác expected | Xem certificate claims, chỉnh policy có review |
| Verify thất bại issuer | OIDC provider khác | Kiểm tra issuer thật và trust policy |
| Certificate không hợp lệ theo thời gian | Cosign/CA/timestamp/log evidence hoặc clock | Xem phiên bản và trusted timestamps |
| Verify thất bại sau mirror | Metadata/referrers không được copy | Kiểm tra tooling mirror và re-verify đích |
| Image `:stable` verify trước, deploy vẫn sai | Tag bị cập nhật giữa hai bước | Resolve/pin exact digest trong deploy |
| `cosign verify-attestation` không thấy statement | Chỉ có BuildKit attestation chưa ký DSSE riêng | Kiểm tra loại attestation và policy |
| Dockerfile/base image đã đổi nhưng tag vẫn giống | Tag mutable hoặc build cache/pull behavior | Digest, build logs, provenance materials |
| Multi-platform image chỉ có một SBOM | Exporter/inspector chỉ lấy một platform | Inspect từng platform, Buildx attestation settings |
| Registry từ chối `push` hoặc `sign` | Thiếu quyền repository/OCI referrers | IAM/token scopes, registry compatibility |
| `id-token` không có | CI permissions/workload OIDC chưa cấp | `id-token: write`, OIDC workflow setup |
| Artifact có chữ ký nhưng policy fail | CVE/identity/source không đáp ứng | Đọc từng gate; không tắt policy để deploy |
| Build reproducibility không đạt | Base tag, lockfile, timestamp, toolchain không khóa | Pin inputs, ghi materials, kiểm tra hai builds |

### 19.1. Bộ lệnh chẩn đoán có kiểm soát

~~~bash
# Versions và builder
docker context show
docker version
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap

# Artifact đã push tới registry
docker buildx imagetools inspect "$REF"

# Provenance/SBOM ở registry
docker buildx imagetools inspect "$REF" \
  --format '{{ json .Provenance.SLSA }}'

docker buildx imagetools inspect "$REF" \
  --format '{{ json .SBOM.SPDX }}'

# Chỉ xác minh signature khi đã đặt EXPECTED_IDENTITY / ISSUER
cosign verify "$REF" \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER"
~~~

`REF`, `EXPECTED_IDENTITY` và `EXPECTED_ISSUER` phải có **giá trị thật** từ release metadata/policy; không chạy ví dụ với placeholders rồi giải thích kết quả như bằng chứng production.

### 19.2. Quy trình chẩn đoán theo thứ tự

~~~mermaid
flowchart TD
    START["Không verify được image release"] --> D{"Digest đúng với build/push output?"}
    D -->|Không| REF["Đọc release metadata, tag và OCI index digest"]
    D -->|Có| A{"Registry giữ attestation/SBOM?"}
    A -->|Không| STORE["Kiểm tra exporter, builder, image store,<br/>registry OCI support"]
    A -->|Có| S{"Có signature phù hợp digest?"}
    S -->|Không| SIGN["CI signing step, key/OIDC permissions,<br/>Cosign, registry referrers"]
    S -->|Có| I{"Identity/issuer/trust đúng?"}
    I -->|Không| ID["Kiểm tra workflow ref, certificate,<br/>trust roots và chính sách"]
    I -->|Có| P{"Provenance/SBOM/policy đạt?"}
    P -->|Không| POLICY["Builder/source, schema, inventory,<br/>scan, license, CVE gates"]
    P -->|Có| PASS["Cho deploy đúng digest đã verify"]
~~~

Không chuyển qua `--insecure-ignore-tlog`, wildcard identity, bỏ kiểm tra chữ ký hoặc tắt scanning chỉ để vượt lỗi mà chưa có ngoại lệ được phê duyệt. “Làm pipeline xanh” không được ưu tiên hơn bảo toàn trust model.

## 20. Bài tập tư duy và câu hỏi tự kiểm tra

### 20.1. Bài tập đọc tình huống

**Tình huống A:** CI build image `api:latest` và quét CVE, nhưng production pull `api:latest` vài giờ sau.

- Vấn đề: tag mutable, không đảm bảo cùng artifact.
- Đề xuất: ghi digest build output, verify signer/attestation và deploy exact digest.

**Tình huống B:** Image có provenance JSON “source repo trên main” nhưng không có trust proof.

- Vấn đề: metadata tự khai báo có thể giả; chưa xác minh builder/source.
- Đề xuất: policy về trusted builder identity và cryptographic binding của evidence, không chỉ đọc JSON.

**Tình huống C:** BuildKit `--provenance=mode=max` công khai một build argument chứa access token.

- Vấn đề: secret exposure dù build không echo.
- Đề xuất: revoke/rotate token, loại khỏi ARG/ENV, dùng BuildKit secret mount, rà soát registry/CI logs.

**Tình huống D:** Image index có provenance/SBOM và đã được Cosign ký index; admission policy yêu cầu một **signed SPDX attestation riêng**.

- Vấn đề: BuildKit attestation không nhất thiết thỏa yêu cầu signed in-toto DSSE độc lập.
- Đề xuất: xác nhận loại bằng chứng mà admission policy yêu cầu, thêm `cosign attest --type spdxjson` khi cần, rồi verify.

**Tình huống E:** Multi-platform index được ký nhưng linux/arm64 chưa qua integration tests.

- Vấn đề: signature không thay platform-specific testing.
- Đề xuất: kiểm tra per-platform SBOM/provenance, build/test matrix và policy trước khi release.

### 20.2. Câu hỏi tự kiểm tra

1. **Tag và digest khác nhau thế nào?** Tag là tên có thể chuyển trỏ; digest xác định content-addressed artifact.
2. **SHA-256 digest tự chứng minh ai build image không?** Không.
3. **Cosign image signature ký cái gì?** Ràng buộc chữ ký với digest của artifact đã chọn.
4. **Image được ký có chắc không có CVE không?** Không.
5. **Provenance mô tả điều gì?** Nguồn, vật liệu, builder và quá trình tạo artifact theo schema/phạm vi.
6. **SBOM mô tả điều gì?** Thành phần phần mềm/image theo phạm vi scanner.
7. **SBOM có đồng nghĩa vulnerability scan pass không?** Không.
8. **in-toto statement có ba thành phần thông tin nổi bật nào?** Subject, predicate type và predicate.
9. **Subject digest phải so với gì?** Artifact digest thực tế đang verify/deploy.
10. **BuildKit mặc định thường tạo provenance mức nào?** Minimal provenance cho bản dựng phù hợp.
11. **`mode=max` thêm những thông tin gì?** Build details, Dockerfile/LLB/source maps và có thể build argument values.
12. **Vì sao không dùng `ARG PASSWORD` để truyền secret?** Có thể lộ qua provenance/history/log/cache.
13. **Cách cấp secret đúng khi RUN build cần token?** BuildKit `RUN --mount=type=secret`.
14. **`--sbom=true` và `--provenance=...` có tự ký image bằng Cosign không?** Không.
15. **Vì sao cần `--push` khi muốn lưu registry attestations?** Registry exporter giữ metadata với OCI artifact/index.
16. **`--load` vào classic store có bảo toàn attestations không?** Không theo cách hỗ trợ image indices hiện đại.
17. **Vì sao phải phân biệt image ID và manifest/index digest?** Chúng tham chiếu các đối tượng khác nhau.
18. **Keyless signing có còn dùng khóa không?** Có; dùng khóa ngắn hạn và certificate gắn OIDC identity.
19. **Fulcio dùng để làm gì?** Cấp certificate gắn signing key với danh tính được xác thực.
20. **Rekor dùng để làm gì?** Transparency log cho hoạt động ký và bằng chứng kiểm chứng.
21. **`cosign verify` keyless cần quy tắc gì?** Exact signer identity và issuer tin cậy, cùng artifact digest.
22. **Chữ ký từ một GitHub workflow khác có được nhận tự động không?** Không nếu policy giới hạn workflow/ref.
23. **Signed image index có nhất thiết là signed in-toto attestation riêng không?** Không.
24. **Khi nào dùng `cosign attest`?** Khi cần predicate được đóng gói và ký riêng cho artifact.
25. **Vì sao deploy phải dùng cùng digest với verify?** Tránh TOCTOU và tag bị đổi.
26. **Signature có bảo đảm Docker Compose tự enforce trust không?** Không; cần verify gate/admission policy riêng.
27. **Vì sao multi-platform cần kiểm tra từng platform?** Các manifests và dependencies khác nhau.
28. **Copy image qua registry khác cần làm gì?** Xác minh cả digest, attestations và signatures ở đích.
29. **SLSA JSON tự chứng minh đạt một SLSA level không?** Không; builder trust và toàn bộ requirements còn phải đánh giá.
30. **Pipeline đã ký có cần rescanning khi CVE mới xuất hiện không?** Có.
31. **Tại sao nên bảo vệ release branch và CI actions?** Người có quyền sửa workflow/source có thể thay artifact được ký.
32. **Một GitHub Actions job cần quyền gì cho OIDC?** `id-token: write` khi dùng identity token.
33. **Tại sao không dùng wildcard identity verification?** Có thể chấp nhận signer khác policy.
34. **Phần nào của BuildKit attestation cần đối chiếu với artifact?** Subject/platform/materials theo schema và policy.
35. **Tiêu chí hoàn thành release có kiểm chứng là gì?** Digest bất biến, signature/identity đúng, provenance/SBOM phù hợp, policy gates pass, deployment và artifact thực tế khớp.

## 21. Nguồn tham khảo chính thức

- [Docker Docs – Build attestations](https://docs.docker.com/build/metadata/attestations/): vai trò, storage format, drivers/exporters và default attestations.
- [Docker Docs – Provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): `mode=min`/`max`, SLSA versions, metadata disclosure, `imagetools inspect`.
- [Docker Docs – SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/): SPDX SBOM và scan stages/context.
- [Docker Docs – Image attestation storage](https://docs.docker.com/build/metadata/attestations/attestation-storage/): OCI index, attestation manifests, OCI artifact format.
- [Docker Docs – docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--sbom`, `--provenance`, `--attest`, `--push`, `--metadata-file`.
- [Docker Docs – docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): OCI index/manifest inspection.
- [Docker Docs – Build variables](https://docs.docker.com/build/building/variables/): build args, environment và provenance-related settings.
- [Docker Docs – Build secrets](https://docs.docker.com/build/building/secrets/): cách dùng secret mounts đúng giai đoạn build.
- [Docker Learn – Build a trusted container delivery pipeline](https://docs.docker.com/learn/content/build-a-trusted-delivery-pipeline/): ví dụ OIDC keyless, CI gates, ký và verify digest.
- [Docker Learn – Only run trusted images in production](https://docs.docker.com/learn/content/only-run-trusted-images-in-production/): admission policy và signed SBOM attestations.
- [Sigstore – Cosign quickstart](https://docs.sigstore.dev/quickstart/quickstart-cosign/): sign/verify images và keyless flow.
- [Sigstore – Verifying signatures](https://docs.sigstore.dev/cosign/verifying/verify/): certificate identities, OIDC issuers và public-key verification.
- [Sigstore – In-toto attestations](https://docs.sigstore.dev/cosign/verifying/attestation/): signed in-toto predicate và policy verification.
- [SLSA – Provenance](https://slsa.dev/spec/v1.0/provenance): các trường và ý nghĩa nguồn gốc bản dựng.
- [in-toto – Attestation framework](https://github.com/in-toto/attestation): mô hình `subject` và `predicate`.
- [OCI – Image specification](https://github.com/opencontainers/image-spec): manifest/index và digest.
- [OCI – Distribution specification](https://github.com/opencontainers/distribution-spec): registry API và OCI artifacts/referrers.

**Mô hình ghi nhớ:** **Digest trả lời “chính xác artifact nào”**; **signature trả lời “ai/khóa nào đã ký artifact đó”**; **provenance trả lời “artifact được build như thế nào/từ nguồn gì”**; **SBOM trả lời “artifact chứa thành phần nào”**. BuildKit có thể tạo provenance/SBOM và gắn vào OCI index, **nhưng chưa đồng nghĩa có Cosign-signed attestation**. Hãy **build → scan/duyệt policy → ký đúng digest → verify đúng signer identity/issuer → deploy cùng digest**. Không tin tag mutable, không đưa secret vào build args, không nhầm attestation với chữ ký và không coi một image được ký là đã hết mọi rủi ro bảo mật.

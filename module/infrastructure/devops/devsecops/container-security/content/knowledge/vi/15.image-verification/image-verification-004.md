# Ký không quản lý khóa dài hạn với Sigstore

## 1. Vì sao cần ký image mà không giữ khóa ký lâu dài?

Trong một pipeline container, một image có thể được build, push vào registry, sao chép sang registry khác rồi triển khai lên Kubernetes. Nếu chỉ kiểm tra tên **ghcr.io/team/api:release** hoặc tin rằng image có mặt trong registry nội bộ thì chưa biết **ai** đã tạo bản phát hành và **đúng những byte nào** được phê duyệt. Tag có thể được gán lại; tài khoản có quyền push có thể bị lạm dụng; một image chứa lỗ hổng vẫn có thể được tải thành công.

Ký image bổ sung bằng chứng mật mã gắn với nội dung image. Cách ký truyền thống dùng một private key tồn tại lâu dài trong CI secret, KMS hoặc HSM. Cách đó vẫn có ứng dụng thực tế nhưng đặt thêm gánh nặng quản lý: tạo và lưu khóa, hạn chế quyền, cấp quyền cho pipeline, xoay vòng, xử lý khóa lộ và xác định khóa nào thuộc bên phát hành nào.

**Sigstore keyless signing** giải quyết bài toán theo cách khác: tiến trình ký dùng **khóa tạm thời** và chứng thư ngắn hạn gắn khóa công khai với một **danh tính xác thực bằng OpenID Connect (OIDC)**. Người vận hành không phải tạo, phân phối và giữ một private key ký có vòng đời dài cho mỗi pipeline. Người xác minh tin một **gốc tin cậy** của Sigstore và kiểm tra danh tính/issuer cụ thể mà tổ chức cho phép ký.

Bài này thuộc chương **Xác thực image** của module **DEVSECOPS_CONTAINER_SECURITY**. Trong chuỗi bảo mật container từ build đến registry và runtime, ký image tạo ra bằng chứng nguồn gốc để CI/CD, registry và admission policy có thể kiểm tra trước khi chạy workload. Chữ ký **không thay thế** quét CVE, kiểm tra SBOM, quản lý secrets, giới hạn Linux capabilities, chính sách Pod hay giám sát runtime.

**Mục tiêu học tập:**

1. Giải thích sự phối hợp giữa Cosign, OIDC, Fulcio, Rekor và trust root trong ký keyless.
2. Phân biệt danh tính ký, OIDC issuer, khóa tạm, chứng thư ngắn hạn, chữ ký và bằng chứng transparency log.
3. Ký một OCI container image **theo digest**, sau đó xác minh với danh tính và issuer mong đợi.
4. Tích hợp ký vào GitHub Actions mà không đặt private signing key vào repository secret.
5. Xây dựng kiểm thử âm: sai digest, sai identity, sai issuer, artifact chưa được ký và workflow không đáng tin.
6. Đề xuất policy fail-closed ở CI/Kubernetes, quy trình điều tra và giới hạn còn lại của mô hình keyless.

## 2. Chữ ký cần trả lời những câu hỏi nào?

Khi tiêu thụ một image, nhóm bảo mật cần tách ít nhất bốn câu hỏi:

| Câu hỏi | Bằng chứng/công cụ phù hợp | Keyless signature có đủ không? |
| --- | --- | --- |
| **Nội dung có đúng image được ký?** | Digest image và xác minh chữ ký trên digest | Có, khi xác minh mật mã và đúng artifact |
| **Ai hoặc workload nào đã ký?** | Certificate identity, OIDC issuer, root CA/trust policy | Có thể xác nhận danh tính được chứng thực; phải cấu hình policy |
| **Image được build từ source/runner nào và theo quy trình gì?** | Provenance/in-toto attestation, CI metadata, workflow policy | Chữ ký đơn lẻ chưa chứng minh toàn bộ quy trình build |
| **Image có an toàn để chạy?** | SBOM, quét lỗ hổng, kiểm tra cấu hình và chính sách runtime | Không; chữ ký không phát hiện malware/CVE |

**Ví dụ:** Image chứa một gói có CVE nghiêm trọng vẫn có thể được ký hợp lệ bởi CI của công ty. Kiểm tra chữ ký thành công cho biết artifact được ký bởi danh tính đủ điều kiện, **không kết luận image không có lỗ hổng**.

Một bước kiểm soát thường dùng là **build → scan + policy → sign → verify → promote → deploy**, tất cả gắn cùng image digest. Khi thay digest, phải tái đánh giá policy tương ứng.

## 3. Kiến trúc Sigstore keyless signing

### 3.1. Các thành phần

| Thành phần | Vai trò |
| --- | --- |
| **Cosign** | CLI để ký và xác minh image/OCI artifact, hỗ trợ keyless |
| **OIDC identity provider (IdP)** | Xác thực người dùng hoặc workload CI, phát hành token chứa issuer và claims |
| **Fulcio** | Certificate Authority (CA) xác minh OIDC token rồi phát chứng thư ký mã ngắn hạn gắn danh tính với public key tạm |
| **Rekor** | Transparency log để công bố, kiểm toán bằng chứng sự kiện ký và thời gian; hỗ trợ phát hiện hành vi bất thường |
| **Registry OCI** | Chứa image cùng signature/certificate hoặc artifact/bundle liên quan theo cơ chế Cosign/OCI |
| **Sigstore trust root** | Các khóa/certificate root đáng tin dùng để xác minh Fulcio, Rekor và bằng chứng thời gian; Sigstore phân phối metadata gốc bằng TUF |

**Không quản lý khóa dài hạn** ở đây có nghĩa người dùng/CI không phải giữ **private signing key** cố định. Đây **không phải ký mà không có khóa**: Cosign vẫn tạo khóa tạm và dùng private key để ký. Private key chỉ tồn tại trong vòng đời thao tác, còn certificate gắn public key với danh tính.

### 3.2. Luồng ký

~~~mermaid
sequenceDiagram
    participant CI as CI job / Người ký
    participant IDP as OIDC Provider
    participant F as Fulcio CA
    participant R as Rekor log
    participant REG as OCI Registry
    participant V as Verifier
    CI->>REG: Build và push image theo digest
    CI->>CI: Tạo cặp khóa tạm
    CI->>IDP: Xác thực người dùng/workload
    IDP-->>CI: OIDC token có issuer và claims
    CI->>F: CSR/public key và OIDC token
    F->>IDP: Xác minh thông tin token
    F-->>CI: Chứng thư ngắn hạn gắn identity + public key
    CI->>CI: Ký digest image bằng private key tạm
    CI->>R: Ghi bằng chứng ký/transparency
    R-->>CI: Thông tin thời gian và inclusion proof
    CI->>REG: Publish chữ ký/chứng thư/bằng chứng
    CI->>CI: Kết thúc, bỏ private key tạm
    V->>REG: Lấy image digest và bằng chứng chữ ký
    V->>V: Kiểm tra trust root, chữ ký, log, issuer, identity
~~~

Chi tiết triển khai có thể khác giữa phiên bản Cosign và định dạng signature/bundle; sơ đồ thể hiện các ranh giới tin cậy quan trọng. Với Sigstore public instance, identity và thông tin ký có thể được công khai trong transparency log. **Không dùng keyless public logging cho dữ liệu nhận diện hoặc metadata nội bộ nhạy cảm khi chưa đánh giá yêu cầu riêng tư.**

### 3.3. Chứng thư ngắn hạn nhưng chữ ký dùng được về sau

Chứng thư Fulcio có thời hạn ngắn. Điều đó **không** có nghĩa image ký hôm qua sẽ tự mất tính hợp lệ khi certificate hết hạn: verifier đánh giá bằng chứng thời gian ký đáng tin, sự kiện ký nằm trong thời hạn certificate, chuỗi CA, chữ ký, log/bundle và policy. Ngược lại, chỉ kiểm tra một certificate từng hợp lệ cũng không đủ để chấp nhận image.

### 3.4. Điều cần tin trong mô hình keyless

Người xác minh phải tin đúng **Fulcio CA**, **Rekor/TSA public key** và cấu hình trust root. Đồng thời, policy phải chỉ rõ **OIDC issuer** và **certificate identity** được cho phép. Nếu đơn thuần chấp nhận “bất kỳ chứng thư Sigstore hợp lệ nào” thì một người khác cũng có thể ký một image và vượt qua điều kiện quá rộng.

~~~text
Trust root (Fulcio/Rekor/TUF)
        ↓
Fulcio certificate + log evidence
        ↓
Certificate identity + OIDC issuer chính xác
        ↓
Chữ ký trên OCI image digest chính xác
        ↓
Quyết định policy: allow hoặc deny
~~~

## 4. Phân biệt keyless, khóa cố định và ký có KMS

| Tiêu chí | Private key trong CI secret | KMS/HSM | Sigstore keyless |
| --- | --- | --- | --- |
| Người vận hành giữ private key | Có, phải bảo vệ file/secret | Khóa nằm trong KMS/HSM, phải quản lý quyền sử dụng | Không cần giữ private signing key dài hạn |
| Danh tính người ký | Suy từ quyền truy cập key và metadata do tổ chức thiết lập | IAM principal + cấu hình KMS/attestation | Danh tính OIDC được gắn vào chứng thư ngắn hạn |
| Vòng đời khóa | Tự tạo/rotate/revoke | Quản lý vòng đời KMS và IAM | Khóa ký tạm; quản lý danh tính, CI và trust root |
| Nếu CI bị chiếm quyền | Kẻ tấn công có thể lấy key và ký về sau | Có thể lợi dụng quyền KMS khi còn phiên | Có thể xin OIDC token và ký khi quyền CI còn hiệu lực |
| Xác minh | Public key được pin/cho phép | Public key/KMS trust policy | Fulcio/Rekor trust root + identity + issuer policy |
| Bằng chứng audit | Phụ thuộc hệ thống | KMS audit và pipeline log | Transparency log cùng CI/registry audit |

Keyless giảm rủi ro **private key bị sao chép và dùng lại lâu dài**, nhưng không làm mất nguy cơ **CI job hoặc OIDC identity bị chiếm quyền**. Một workflow có quyền **id-token: write** và **packages: write** cần được bảo vệ ngang mức một signer production.

## 5. Chuẩn bị môi trường và quy ước lab

Ví dụ sau minh họa **Cosign 3.x** và registry tương thích OCI; một số flag, định dạng bundle và cơ chế lưu signature thay đổi giữa Cosign 2.x/3.x. Với môi trường thật, dùng bản Cosign đã được tổ chức phê duyệt và cập nhật bản vá bảo mật. Xem tài liệu phiên bản đang dùng và lệnh **cosign version** trước khi sao chép ví dụ.

**Điều kiện:**

- Có Docker/Buildx và quyền push vào một repository registry test của chính bạn (ví dụ **ghcr.io/OWNER/keyless-lab**).
- Có Cosign đã cài đặt và có khả năng chạy lệnh **cosign version**.
- Có công cụ xác thực registry (Docker login hoặc credential helper) và quyền đọc signature/artifact được publish.
- Môi trường có thể truy cập OIDC issuer, Fulcio, Rekor và registry Sigstore public nếu dùng public instance.
- Có tài khoản OIDC tương thích cho bài ký tương tác, hoặc GitHub Actions workflow cho bài ký tự động.

**Kiểm tra công cụ:**

~~~bash
docker buildx version
docker login ghcr.io
cosign version
~~~

**Không nhập thông tin thật vào tài liệu hoặc terminal được chia sẻ.** Khi dùng GHCR, nên dùng **docker login --password-stdin** cùng token quyền tối thiểu hoặc credential helper. Thực hành trên repository image dùng một lần, có thể xóa sau lab.

**Cảnh báo về quyền riêng tư:** Chữ ký keyless dùng Sigstore public có thể công bố certificate identity/metadata trong Rekor. Không thử trên email hoặc repo nhạy cảm nếu chính sách tổ chức chưa cho phép.

## 6. Lab A — ký một container image theo digest

### 6.1. Tạo image mẫu an toàn

Tại một thư mục lab độc lập, tạo file **Dockerfile**:

~~~dockerfile
FROM alpine:3.21
LABEL org.opencontainers.image.title="sigstore-keyless-lab"
USER 65532:65532
CMD ["/bin/sh", "-c", "printf '%s\n' 'keyless-lab-ok'"]
~~~

Không dùng tài liệu bí mật hoặc mã nguồn nội bộ cho lab này. Tùy máy, **linux/amd64** có thể cần platform khác; bài dùng một platform để đơn giản hóa việc kiểm chứng digest.

### 6.2. Build và push image

~~~bash
# Đổi OWNER thành namespace của bạn trên ghcr.io.
IMAGE_REPO="ghcr.io/OWNER/keyless-lab"
TAG="lesson-004"

docker buildx build \
  --platform linux/amd64 \
  --tag "$IMAGE_REPO:$TAG" \
  --push \
  .
~~~

**Phải có image trên registry:** **cosign sign** đối với container image làm việc với registry/referrers, không đơn thuần ký một image chỉ có trong Docker Engine local.

Lấy digest trả về từ build hoặc inspect:

~~~bash
docker buildx imagetools inspect "$IMAGE_REPO:$TAG"
~~~

Lệnh hiển thị **Digest: sha256:...** của artifact. Sao chép digest có thật từ kết quả kiểm tra; ví dụ cấu trúc biến sau có placeholder cần thay:

~~~bash
# THAY giá trị SHA256_64_HEX bằng chuỗi 64 ký tự hexa thật.
DIGEST="sha256:SHA256_64_HEX"
IMAGE_REF="$IMAGE_REPO@$DIGEST"

# Đảm bảo chưa dùng placeholder.
case "$IMAGE_REF" in
  *SHA256_64_HEX*) echo "Chưa thay image digest thật" >&2; exit 1;;
esac

docker buildx imagetools inspect "$IMAGE_REF"
~~~

Dùng **IMAGE_REF có @sha256** thay vì chỉ tag giúp chữ ký và kết quả kiểm tra gắn vào đúng manifest/index đã được xác định. Nếu image đa kiến trúc, xác định digest index và từng platform; không nhầm digest index với digest của từng manifest kiến trúc.

### 6.3. Ký keyless

~~~bash
cosign sign --yes "$IMAGE_REF"
~~~

Trong shell tương tác, Cosign có thể mở trình duyệt/yêu cầu hoàn thành đăng nhập OIDC để lấy certificate qua Fulcio. Trong GitHub Actions, Cosign có thể dùng OIDC token của job đã được cho quyền phù hợp. **--yes** xác nhận bước tương tác/điều khoản Sigstore theo CLI; nó không bỏ qua xác minh danh tính hay làm artifact đáng tin tự động.

Đầu ra thường chứa thông tin certificate/identity, thao tác log transparency và việc đẩy chữ ký lên registry. **Không ghi một private signing key cố định vào secret manager**; khóa ký tạm tồn tại trong phiên ký.

Cần xác nhận registry cho phép publish artifact signature theo cơ chế Cosign/OCI. Bản Cosign 3.x sử dụng OCI 1.1 referrers cho signature trong registry hỗ trợ tương thích. Với registry hạn chế referrers, tham khảo hướng dẫn tương thích/migration của sản phẩm thay vì tự đoán chữ ký đã được lưu thành công.

### 6.4. Xác minh với danh tính cụ thể

**Người xác minh phải biết trước ai được phép ký.** Xác định danh tính dự kiến từ danh mục signer được phê duyệt (email OIDC, hoặc workflow CI cụ thể), và issuer được tin từ cấu hình IdP/Sigstore. Không chỉ sao chép mọi giá trị có trong một chữ ký bất kỳ rồi tin là đủ.

Ví dụ khi signer dùng **Google OIDC trực tiếp** và chứng thư có issuer **https://accounts.google.com**:

~~~bash
EXPECTED_IDENTITY="signer@example.com"
EXPECTED_ISSUER="https://accounts.google.com"

cosign verify \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER" \
  "$IMAGE_REF"
~~~

Thay **signer@example.com** bằng identity thực đã được tổ chức chấp nhận; **issuer trong ví dụ chỉ đúng nếu luồng đăng nhập cấp chứng thư thật sự là Google trực tiếp**. Một số luồng interactive dùng broker Dex/Sigstore OIDC có issuer khác. Nếu issuer không khớp, tra cứu phương thức ký và certificate rồi cập nhật policy dựa trên IdP đáng tin, không mở rộng bừa sang wildcard.

**Tiêu chí PASS:**

- Cosign trả exit code **0**.
- Chữ ký gắn với chính digest được yêu cầu.
- Certificate chain có root được tin.
- OIDC identity **và** issuer đúng allowlist.
- Bằng chứng thời gian/transparency hợp lệ theo phương thức verification hiện hành.

**Lưu ý:** Mã thoát 0 chỉ chứng minh các điều kiện mà lệnh và trust policy thực sự kiểm tra. Nếu identity policy quá rộng, kết quả có thể hợp lệ về mật mã nhưng không đủ để cho phép deploy.

## 7. Lab B — kiểm thử âm: xác minh phải thất bại khi nào?

Các phép thử âm quan trọng để chứng minh policy đang chặn sai người ký, sai nguồn cấp identity và artifact không được ký. Dùng **IMAGE_REF đã được ký trong Lab A** và chỉ thay tham số xác minh; không sửa hay xóa artifact production.

### 7.1. Sai identity

~~~bash
cosign verify \
  --certificate-identity "attacker@example.invalid" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER" \
  "$IMAGE_REF"
~~~

**Kỳ vọng:** Exit code khác **0**, dù chữ ký image vẫn còn. Nếu thành công, cần xem lại cách signer/identity được thiết lập và công cụ đang dùng; test chưa có tính phân biệt.

### 7.2. Sai OIDC issuer

~~~bash
cosign verify \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "https://issuer.example.invalid" \
  "$IMAGE_REF"
~~~

**Kỳ vọng:** Thất bại. Việc certificate identity trùng nhau **không đủ** nếu OIDC issuer khác.

### 7.3. Digest khác

Một tag có thể được ghi đè bằng digest mới, và không có chữ ký hợp lệ cho digest mới. Để kiểm tra an toàn, **tạo thêm image test khác** trong cùng registry có nội dung khác, push và cố verify nó bằng đúng policy trước khi ký:

~~~bash
# Chỉ minh họa: sao chép digest THẬT của image test chưa ký.
UNSIGNED_REF="ghcr.io/OWNER/keyless-lab@sha256:REPLACE_WITH_UNSIGNED_DIGEST"

cosign verify \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER" \
  "$UNSIGNED_REF"
~~~

**Kỳ vọng:** Thất bại vì không có chữ ký/bằng chứng tương ứng cho digest test. Cần bảo đảm image test thật sự chưa được ký. Không giả định một chữ ký cho **tag A** sẽ chuyển sang image mới khi cùng tag được gán lại.

### 7.4. Đọc kết quả kiểm thử

| Kiểm thử | Kết quả mong đợi | Ý nghĩa |
| --- | --- | --- |
| Digest đúng, identity đúng, issuer đúng | PASS | Ký và verification policy khớp |
| Identity không thuộc allowlist | FAIL | Policy gắn người ký đúng chứ không chỉ tin mọi CA |
| OIDC issuer khác | FAIL | Phân biệt nguồn phát hành token |
| Digest chưa ký | FAIL | Không chấp nhận artifact chỉ vì có trong registry |
| Chữ ký bị thay đổi/không hợp lệ | FAIL | Không chấp nhận bằng chứng mật mã sai |
| Network/log/trust root không kiểm chứng được | FAIL hoặc theo chế độ offline đáng tin đã thiết kế | Không âm thầm tắt kiểm tra để “sửa” sự cố |

**Không dùng** **--certificate-identity-regexp='.*'** và **--certificate-oidc-issuer-regexp='.*'** trong policy production: chúng có thể được dùng để thăm dò khi học, nhưng không chứng minh artifact do đúng workflow được phép ký.

## 8. Ký tự động trong GitHub Actions không dùng private signing key

GitHub Actions hỗ trợ OIDC token cho workflow. Khi job có **id-token: write**, Cosign có thể yêu cầu chứng thư Fulcio cho danh tính workflow. Giá trị identity thường gắn với đường dẫn workflow và ref nhánh; issuer của GitHub Actions là **https://token.actions.githubusercontent.com**.

### 8.1. Workflow minh họa

Ví dụ file **.github/workflows/sign-image.yml** trong repository **OWNER/REPO**. Thay **OWNER/REPO**, **OWNER/IMAGE**, chính sách GHCR và điều kiện scan theo tổ chức. Các action version là ví dụ; production nên pin bằng commit SHA được phê duyệt và rà soát cập nhật dependencies của workflow.

~~~yaml
name: Build and sign container
on:
  push:
    branches: [main]

permissions:
  contents: read
  packages: write
  id-token: write

jobs:
  build-sign-verify:
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest

    steps:
      - name: Checkout trusted commit
        uses: actions/checkout@v4

      - name: Enable Buildx
        uses: docker/setup-buildx-action@v3

      - name: Log in to GHCR
        uses: docker/login-action@v3
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Install Cosign
        uses: sigstore/cosign-installer@v4

      - name: Build and push
        id: build
        uses: docker/build-push-action@v6
        with:
          context: .
          push: true
          tags: ghcr.io/OWNER/IMAGE:${{ github.sha }}

      # Chèn scan/SBOM/policy gate thực tế ở đây.
      # Job PHẢI dừng nếu policy không đạt, trước khi ký.

      - name: Sign exact pushed digest
        env:
          IMAGE: ghcr.io/OWNER/IMAGE
          DIGEST: ${{ steps.build.outputs.digest }}
        run: |
          cosign sign --yes "$IMAGE@$DIGEST"

      - name: Verify release identity and digest
        env:
          IMAGE: ghcr.io/OWNER/IMAGE
          DIGEST: ${{ steps.build.outputs.digest }}
        run: |
          cosign verify \
            --certificate-identity \
              "https://github.com/OWNER/REPO/.github/workflows/sign-image.yml@refs/heads/main" \
            --certificate-oidc-issuer \
              "https://token.actions.githubusercontent.com" \
            "$IMAGE@$DIGEST"
~~~

**Giải thích quan trọng:**

- **id-token: write** cho job yêu cầu OIDC token, không cấp private signing key. **packages: write** là quyền push image/signature tới GHCR theo repo/namespace cho phép.
- Workflow chỉ chạy từ **main** trong ví dụ. Bảo vệ nhánh, quyền sửa workflow, review và kiểm soát runner là phần của trust model.
- **docker/build-push-action** trả về digest của image vừa push, giúp Cosign ký **$IMAGE@$DIGEST** thay vì tag có thể bị đổi.
- **cosign verify** xác minh với **đường dẫn workflow chính xác** và issuer GitHub Actions, không dùng wildcard.
- Ví dụ có chỗ đánh dấu policy gate. Trong production cần triển khai scanner, SBOM, provenance và ngưỡng chặn rõ ràng; comment placeholder không phải một kiểm soát bảo mật đã chạy.
- Nếu dùng reusable workflow, runner tự host, trigger khác hoặc nhánh phát hành khác, identity/claims có thể thay đổi; phải kiểm chứng danh tính thực tế và cập nhật policy có chủ đích.
- Nếu image nằm trong registry riêng, cần xác minh registry có hỗ trợ OCI signature/referrers và job có quyền push signature.

### 8.2. Chặn ký từ nguồn không tin cậy

Không cấp **id-token: write** và quyền push production cho job chạy code pull request từ fork chưa được review. Kẻ tấn công có thể sửa script được CI thực thi, lấy OIDC token trong thời gian job chạy hoặc yêu cầu Cosign ký một digest tùy ý nếu workflow cấp quyền quá rộng.

Một số kiểm soát thiết thực:

1. Hạn chế signing job ở nhánh release/main đã có branch protection và review CODEOWNERS cho workflow.
2. Chỉ ký artifact của commit đã build/test; so khớp digest trong output build, scan và bước ký.
3. Tách job build code không tin cậy với job ký và release có quyền cao; chỉ truyền artifact/digest qua kênh đã được kiểm tra.
4. Pin action theo commit SHA đã review, hạn quyền GITHUB_TOKEN và hạn cho phép tái chạy từ nguồn không tin cậy.
5. Ghi lại repository, workflow ref, commit SHA, build ID, image digest, kết quả scan và identity dùng ký.
6. Không chuyển OIDC token thành long-lived secret hoặc in token/certificate nội bộ nhạy cảm vào log.

**Ký đúng identity workflow** chứng minh danh tính được cấp quyền ký tại thời điểm đó, không chứng minh rằng workflow không bị chỉnh sửa trái phép. Cần bảo vệ quy trình phát hành ở Git và runner.

## 9. Từ chữ ký sang chính sách image ở Kubernetes

### 9.1. Điểm thực thi cần tách biệt

Có ba nơi thường đặt verification:

- **CI trước promote:** Verify chữ ký và provenance trước khi chuyển image đến registry release.
- **Admission khi tạo Pod:** Kiểm tra image có chữ ký hợp lệ, issuer/identity được phép, digest thuộc policy và các quy tắc khác.
- **Kiểm tra định kỳ:** Khi image đã chạy, kiểm tra lại theo chính sách cập nhật CVE/trust và thay workload nếu digest không còn được cho phép.

Kubernetes mặc định **không tự động xác minh Cosign keyless signature** chỉ vì manifest có image digest. Cần admission policy/controller hoặc bộ thực thi được tích hợp và cấu hình rõ ràng (ví dụ Sigstore Policy Controller, Kyverno với tính năng verifyImages tương thích phiên bản).

### 9.2. Policy theo digest và identity

Một policy tối thiểu nên yêu cầu:

~~~yaml
# Ví dụ các điều kiện logic; KHÔNG phải manifest Kyverno/Gatekeeper chạy trực tiếp.
allowedImage:
  registry: ghcr.io
  repository: OWNER/IMAGE
  requireDigest: true
  signature:
    provider: sigstore-keyless
    certificateOIDCIssuer: https://token.actions.githubusercontent.com
    certificateIdentity: https://github.com/OWNER/REPO/.github/workflows/sign-image.yml@refs/heads/main
    requireValidFulcioChain: true
    requireTrustedTransparencyEvidence: true
  release:
    requirePassedVulnerabilityPolicy: true
    requireSBOM: true
~~~

Đây là thiết kế logic để học; schema và cú pháp thực thi phụ thuộc policy engine, version và cơ chế truy xuất chữ ký từ registry. Một câu lệnh **cosign verify** chạy trong CI cũng không tự bảo vệ Kubernetes nếu Pod triển khai image khác digest đã xác minh.

**Dùng digest trong manifest triển khai:**

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: keyless-demo
spec:
  replicas: 1
  selector:
    matchLabels:
      app: keyless-demo
  template:
    metadata:
      labels:
        app: keyless-demo
    spec:
      containers:
        - name: demo
          image: ghcr.io/OWNER/IMAGE@sha256:REPLACE_WITH_VERIFIED_DIGEST
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
            capabilities:
              drop: ["ALL"]
~~~

Manifest có placeholder phải thay digest thật trước khi áp dụng. Image sử dụng trong lab cần đáp ứng securityContext; cụ thể image test có **USER 65532:65532**. Tùy runtime, để chạy ứng dụng vẫn phải cấu hình seccomp, read-only root filesystem, NetworkPolicy, Pod Security, secrets và resource limits phù hợp.

**Không chỉ dựa vào imagePullPolicy:** **imagePullPolicy: Always** có thể bắt runtime hỏi registry nhưng không thay thế kiểm tra chữ ký hoặc issuer/identity.

### 9.3. Fail-closed và ngoại lệ

Khi policy yêu cầu chữ ký hợp lệ, trường hợp không truy cập được signature, trust root quá cũ, issuer không khớp hoặc log evidence không hợp lệ nên chặn image theo thiết kế fail-closed. Nếu tổ chức cần quy trình break-glass để khôi phục dịch vụ, phải có phê duyệt, giới hạn thời gian, audit và hậu kiểm; tránh thêm rule **allow unsigned** vĩnh viễn.

## 10. Chứng cứ thời gian, transparency log và offline verification

### 10.1. Rekor có vai trò gì?

Rekor cung cấp nhật ký minh bạch giúp xác định và kiểm toán các sự kiện ký. Transparency log giúp phát hiện chữ ký bất thường và hỗ trợ bằng chứng thời điểm ký, nhưng:

- **Một entry xuất hiện trên Rekor không có nghĩa artifact đã được phê duyệt.**
- Việc ký bằng identity bị chiếm quyền vẫn có thể được ghi hợp lệ.
- Log minh bạch không thay thế quy trình giám sát và phản ứng trước một signer sai phạm.
- Xóa image/tag khỏi registry không nhất thiết xóa bằng chứng đã công bố trong log.

Tổ chức nên giám sát các identity/repository được phép ký và điều tra nếu xuất hiện artifact không nằm trong pipeline release dự kiến.

### 10.2. Trust root và phiên bản verifier

Cosign cần trust root đáng tin cho Fulcio và Rekor, được Sigstore phân phối bằng cơ chế TUF/trusted root. **Không vô hiệu hóa kiểm tra log hay thay trust root bằng khóa lấy từ artifact chưa tin cậy chỉ để verification thành công.**

Một số bản Cosign 3.x ưu tiên định dạng **bundle**; chữ ký image có thể được lưu dưới dạng OCI 1.1 referrers trong registry. Với blob/file, có thể dùng **cosign sign-blob --bundle ...** rồi **cosign verify-blob --bundle ...** để mang chữ ký/chứng thư/bằng chứng đi cùng file. Đây là luồng khác với ký OCI image; không được giả định cú pháp blob áp dụng nguyên xi cho image.

~~~bash
# Chỉ là ví dụ ký file test riêng, không phải lệnh ký container image.
printf 'test artifact\n' > artifact.txt

cosign sign-blob --yes \
  --bundle artifact.sigstore.json \
  artifact.txt

cosign verify-blob artifact.txt \
  --bundle artifact.sigstore.json \
  --certificate-identity "$EXPECTED_IDENTITY" \
  --certificate-oidc-issuer "$EXPECTED_ISSUER"
~~~

Khi xây dựng môi trường **air-gapped**, cần chuẩn bị đủ signature/bundle, chứng thư và chứng cứ thời gian, root metadata tin cậy và cơ chế verify offline được phiên bản verifier hỗ trợ. **Không coi việc có một file .sig đơn lẻ là đủ**. Nếu không xác minh được log/trust evidence theo policy, phải báo lỗi hoặc sử dụng quy trình ngoại lệ được ghi nhận.

### 10.3. Khóa thời điểm và theo dõi chính sách

Một certificate ngắn hạn từng ký hợp lệ không đủ để đảm bảo signer còn được phép ký image release ở hiện tại. Khi identity/workflow bị thu hồi quyền, tổ chức cần cập nhật allowlist/policy và có quyết định rõ đối với artifact đã phát hành trước đó; bản ghi transparency không tự động revoke mọi chữ ký.

## 11. Những giới hạn và rủi ro phải nhận thức

| Rủi ro | Vì sao keyless chưa giải quyết hết? | Kiểm soát bù |
| --- | --- | --- |
| Tài khoản hoặc CI workflow bị chiếm | Kẻ tấn công có thể xin OIDC token và ký trong lúc có quyền | Branch protection, OIDC audience, runner isolation, least privilege |
| Workflow build sai hoặc bị cài mã độc | Signer vẫn là identity hợp lệ | Review source, pin dependencies/actions, attestations và policy gate |
| Image có CVE/malware | Signature chứng minh nguồn/kết nối mật mã, không chứng minh tính an toàn | SBOM, scanner, threat intel, runtime controls |
| Tag bị thay đổi | Tag chỉ là tên có thể trỏ digest khác | Sign/verify/deploy theo digest |
| Registry thiếu hỗ trợ signature/referrer | Không lưu/tìm được bằng chứng chữ ký | Kiểm tra compatibility, retention và repo chứa signature |
| Trust policy quá rộng | Kẻ ký bất kỳ qua Sigstore được chấp nhận | Exact identity và exact issuer, deny wildcard |
| OIDC issuer/CA/log bị sự cố | Mô hình keyless dựa vào các bên cấp/kiểm tra trust | Cập nhật trust root, giám sát advisories, fail-closed có kế hoạch |
| Ký làm lộ thông tin nhận diện | Fulcio/Rekor công bố metadata/certificate identity | Đánh giá privacy, dùng danh tính workload được phép, private Sigstore nếu cần |
| Ký đúng image nhưng deploy image khác | Digest bị đổi giữa kiểm tra và rollout | Truyền digest bất biến, admission verification và audit |
| Signer đã bị thu hồi nhưng chữ ký cũ vẫn tồn tại | Transparency log có tính lưu vết dài hạn | Trust/revocation policy, theo dõi release và thay workload |

**Không nên viết policy “có một chữ ký là được”.** Điều kiện an toàn tối thiểu là chữ ký hợp lệ trên đúng digest **và** identity/issuer được phép. Chính sách tổ chức còn phải kết hợp CVE, SBOM, provenance, platform và registry.

## 12. Khắc phục sự cố

| Triệu chứng | Nguyên nhân thường gặp | Cách điều tra |
| --- | --- | --- |
| **No matching signatures** | Image chưa ký, sai digest hoặc signature lưu ở registry khác | Kiểm tra digest thật, repo signature/referrers và quyền đọc |
| **certificate identity mismatch** | Dùng email/workflow không đúng, nhánh khác, reusable workflow khác | Đối chiếu policy với identity được Fulcio cấp và workflow đáng tin |
| **OIDC issuer mismatch** | Nhầm issuer interactive với GitHub Actions hoặc Dex broker | Dùng issuer đúng của signer đã được tổ chức tin |
| Không thể lấy OIDC token trong CI | Thiếu **id-token: write**, job không đủ quyền hoặc issuer sai | Kiểm tra permissions/event/runner và hạn quyền |
| Ký không thể push signature | Registry/repository không cho ghi artifact, credential thiếu | Kiểm tra quyền push, token, OCI referrer compatibility |
| Verify thất bại vì Fulcio/Rekor/TUF | Kết nối mạng, trust root lỗi/cũ hoặc bằng chứng không đủ | Kiểm tra trust configuration, kết nối và phiên bản Cosign; không tắt verify |
| Blob ký có bundle nhưng image verify không thấy | Nhầm giữa luồng sign-blob và ký OCI image | Kiểm tra artifact type và command tương ứng |
| Verify PASS trên CI nhưng Pod khác image | Deploy tag mutable hoặc pipeline dùng digest khác | So sánh image digest trong CI, registry và Pod imageID |
| Chữ ký có identity đúng nhưng nguồn build đáng ngờ | CI bị sửa/tấn công, policy gate thiếu | Audit workflow SHA, branch protection, provenance và log |

**Lưu ý:** Log debug có thể chứa metadata OIDC và registry. Hạn quyền truy cập log, không in raw token, không chạy **set -x** ở bước xử lý credential.

## 13. Xử lý sự cố khi signer bị lợi dụng

Giả sử một nhánh release hoặc GitHub workflow bị chỉnh sửa trái phép, kẻ tấn công sử dụng danh tính hợp lệ của workflow để ký một digest độc hại.

1. **Khoanh vùng:** Xác định digest bị ký, certificate identity, issuer, build ID, commit SHA, workflow ref, thời gian ghi Rekor và registry chứa artifact.
2. **Cắt quyền:** Vô hiệu hóa job ký hoặc giới hạn OIDC/package permissions; khóa branch/repository/runner liên quan và cách ly digest trong registry nếu có thể.
3. **Đổi policy:** Đưa digest và/hoặc identity bị ảnh hưởng vào deny policy; không để một chữ ký hợp lệ của workflow bị chiếm quyền tiếp tục được chấp nhận.
4. **Tìm workload:** Tìm imageID/digest trong cluster đang chạy; cách ly hoặc rollout về image đã xác minh.
5. **Điều tra:** Đối chiếu workflow definition, commit, quyền GITHUB_TOKEN, OIDC claims, artifact digest, SBOM, provenance và runtime events.
6. **Khắc phục:** Sửa workflow/runner, cập nhật phụ thuộc, build/scan lại từ nguồn tin cậy rồi ký và promote digest mới.
7. **Lưu bằng chứng:** Giữ record transparency, audit log và chuỗi quyết định. Bản ghi Rekor không thể được xem như cơ chế thu hồi tức thời; enforce deny ở policy và hệ thống phát hành.

**Điểm học thuật:** Keyless làm giảm nhu cầu rotate một private signing key lâu dài; khi signer workload bị lộ, vẫn cần **thu hồi quyền identity, sửa CI, chặn digest và đánh giá tất cả artifact đã ký**.

## 14. Bài thực hành tổng hợp có tiêu chí nghiệm thu

**Bối cảnh:** Team có ứng dụng API xây dựng trong GitHub Actions, image được push lên GHCR rồi chạy trên Kubernetes. Hiện chỉ kiểm tra image tag và vulnerability scan; chưa có bằng chứng về danh tính workflow ký.

**Nhiệm vụ:**

1. Tạo một image lab không chứa secret, build và push tới repository test.
2. Xác định digest thật bằng **docker buildx imagetools inspect**; ghi record mapping tag ↔ digest.
3. Ký keyless bằng Cosign với tài khoản OIDC cho phép (hoặc GitHub Actions).
4. Verify với **exact certificate identity**, **exact certificate OIDC issuer**, và image reference có **@sha256:**.
5. Chạy ít nhất ba negative tests: sai identity, sai issuer và digest chưa ký.
6. Viết pipeline GitHub Actions chỉ cấp OIDC và package push permission cho job ký trusted branch, ký đúng digest từ kết quả build.
7. Thiết kế admission policy deny unsigned/untrusted identity, không tin wildcard.
8. Nêu cách quét image và đánh giá SBOM/provenance trước khi ký, cùng kế hoạch xử lý khi signer bị chiếm quyền.

### Checklist nghiệm thu

| Điều kiện | Bằng chứng |
| --- | --- |
| Cosign cài đúng phiên bản được duyệt | **cosign version** và nguồn cài đặt đã kiểm tra |
| Image tồn tại trên registry | Image reference và digest thực tế |
| Sign keyless thành công | Lệnh ký exit code 0; signature/certificate được publish |
| Verify với đúng signer | Lệnh verify exit code 0 cùng identity + issuer trong policy |
| Sai signer bị chặn | Negative test identity và issuer trả code khác 0 |
| Artifact chưa ký bị chặn | Negative test digest khác/chưa ký thất bại |
| CI không giữ long-lived signing key | Workflow OIDC permission, không có private signing key secret |
| Runtime không bypass | Manifest dùng digest, admission/policy và kết quả test staging |
| Không nhầm signature với safety | Có scan/SBOM/provenance và kết quả policy gate |
| Có phương án incident | Runbook revoke signer privilege, deny digest và rollout |

### Câu hỏi tự kiểm tra

1. “Keyless” nghĩa là không có thao tác mật mã khóa bất đối xứng, hay không cần quản lý khóa ký dài hạn?
2. Vì sao một certificate Fulcio ngắn hạn vẫn có thể được dùng để xác minh chữ ký được tạo từ trước?
3. Nếu lệnh **cosign verify** chỉ kiểm tra chữ ký hợp lệ mà không khóa issuer/identity, rủi ro nào còn tồn tại?
4. Tại sao nên ký image theo digest thay vì chỉ ký tag?
5. **id-token: write** trong GitHub Actions cấp khả năng gì và cần giới hạn ở loại workflow nào?
6. Vì sao transparency log không thể thay scanner và không phải danh sách image được phép?
7. Nếu signer đáng tin bị chiếm quyền nhưng vẫn ký được một image độc hại, phải thay đổi policy và workload ra sao?
8. Tại sao cần phân biệt digest của image index với manifest theo kiến trúc máy?

## 15. Checklist vận hành cho doanh nghiệp

### Trước khi ký

- [ ] Cấu hình Sigstore trust root/Cosign phiên bản đã cập nhật và được phê duyệt.
- [ ] Mọi image được tham chiếu theo **digest**; xác định rõ platform hoặc index đa kiến trúc.
- [ ] Signer OIDC được hạn chế theo repo, workflow, branch, event và quyền registry.
- [ ] Pipeline chỉ ký sau build/test và policy gate (scan, SBOM, provenance khi bắt buộc).
- [ ] Registry được kiểm tra hỗ trợ chữ ký và lưu artifact tương ứng.

### Khi ký và xác minh

- [ ] Ký với **cosign sign** keyless, không đưa private signing key dài hạn vào secret.
- [ ] Lưu audit identity, issuer, commit, workflow ref, image digest và kết quả ký.
- [ ] Verify đúng digest, **exact certificate identity** và **exact OIDC issuer**.
- [ ] Không sử dụng regex **.* ** hoặc bỏ kiểm tra log/trust root để vượt lỗi.
- [ ] Kiểm thử tình huống sai identity, sai issuer, unsigned digest và signature bị lỗi.

### Khi triển khai và ứng phó

- [ ] Có admission/policy controller thực thi deny unsigned/untrusted image.
- [ ] Pod image reference trỏ đúng digest đã verify; kiểm soát registry được phép.
- [ ] Image scan, SBOM và policy runtime vẫn được thực hiện.
- [ ] Có giám sát log minh bạch và dấu hiệu ký ngoài thời gian/quy trình dự kiến.
- [ ] Có thủ tục thu hồi quyền signer, chặn digest, điều tra provenance và rollout image đã vá.
- [ ] Đã đánh giá privacy của certificate identity và yêu cầu offline verification nếu hệ thống air-gapped.

## 16. Tài liệu đối chiếu và ghi nhớ

**Nguồn kỹ thuật chính thức để tự kiểm tra cú pháp theo phiên bản:**

- Sigstore — Keyless signing overview: https://docs.sigstore.dev/cosign/signing/overview/
- Sigstore — Signing containers: https://docs.sigstore.dev/cosign/signing/signing_with_containers/
- Sigstore — Verifying signatures: https://docs.sigstore.dev/cosign/verifying/verify/
- Sigstore — OIDC usage in Fulcio: https://docs.sigstore.dev/certificate_authority/oidc-in-fulcio/
- Sigstore — Registry support: https://docs.sigstore.dev/cosign/system_config/registry_support/
- Sigstore — Cosign releases: https://github.com/sigstore/cosign/releases

**Ghi nhớ:**

- **Keyless** không có nghĩa không dùng private key; Cosign dùng khóa tạm và Fulcio xác thực danh tính OIDC.
- **Rekor** cung cấp bằng chứng minh bạch; **Fulcio** cấp certificate ngắn hạn; **trust root** tạo nền tảng xác minh.
- **Chữ ký phải được kiểm tra trên digest, identity và issuer chính xác**, không chỉ xác nhận “đã ký”.
- Chữ ký chứng minh quan hệ giữa signer và artifact, không chứng minh image không có CVE hoặc đã qua policy build.
- Bảo vệ OIDC workflow, registry, SBOM, scanner, admission policy và runtime để hoàn thiện chuỗi bảo mật container.

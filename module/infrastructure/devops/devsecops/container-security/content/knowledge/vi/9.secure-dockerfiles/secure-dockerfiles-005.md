# Kiểm chứng gói hoặc tệp tải về trong quá trình build

> **Học phần:** `DEVSECOPS_CONTAINER_SECURITY` — Xây dựng tư duy bảo mật container xuyên suốt build, phân phối và chạy workload: thiết kế image, quét lỗ hổng, SBOM, bảo vệ registry, đặc quyền Linux, secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố.  
> **Chương:** Dockerfile an toàn.  
> **Chủ đề:** Bảo vệ chuỗi cung ứng phần mềm tại thời điểm **lấy package, binary, archive, dependency hoặc source code về để build image**.  
> **Nguyên tắc:** Không coi “tải được qua HTTPS” hoặc “build thành công” là bằng chứng nội dung đã được kiểm chứng.

## 1. Tình huống: một lệnh tải file có thể thay đổi toàn bộ image

Một nhóm xây dựng image cho `billing-api`. Trong Dockerfile có đoạn:

```dockerfile
FROM debian:bookworm-slim AS builder

RUN apt-get update \
    && apt-get install -y ca-certificates curl

RUN curl -fsSL https://downloads.example.invalid/vendor/tool/latest/tool.tar.gz \
    -o /tmp/tool.tar.gz \
    && tar -xzf /tmp/tool.tar.gz -C /opt/vendor
```

Mọi lần chạy CI đều báo **build successful**. Tuy nhiên, không ai biết file `tool.tar.gz` của lần build hôm nay có giống file của tuần trước không; image có thể được dựng từ nội dung đã thay đổi trên server. Đội bảo mật cũng chưa biết nguồn checksum, chữ ký, các file bên trong archive hoặc quyền thực thi sau giải nén.

Vấn đề không phải công cụ `curl` hay HTTPS mặc nhiên không an toàn. Vấn đề là **đầu vào được đưa vào image chưa có danh tính nội dung và bằng chứng tin cậy rõ ràng**.

Từ tình huống này, cần phân biệt năm câu hỏi:

1. **Integrity — tính toàn vẹn:** Những byte tải về có khớp giá trị đã phê duyệt không?
2. **Authenticity — tính xác thực:** Ai phát hành hoặc ký những byte đó và khóa tin cậy được xác minh thế nào?
3. **Version identity — danh tính phiên bản:** Build đã lấy đúng release, package version, commit hoặc digest nào?
4. **Provenance — nguồn gốc/quá trình:** Artifact được tạo từ source, builder và quy trình nào?
5. **Safety/fitness — phù hợp và an toàn:** Artifact có malware, CVE, license, logic hoặc file permission ngoài yêu cầu không?

**Checksum không thay chữ ký, chữ ký không thay vulnerability scan, còn scan không thay kiểm thử chức năng.** Bài học tập trung vào cách kết hợp các bằng chứng thay vì tin một chỉ báo đơn lẻ.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Phân loại các nguồn tải vào Docker build: OS package repository, language package registry, HTTP archive, Git và external image.
- Phân biệt HTTPS, SHA-256, chữ ký số, trusted repository metadata và build provenance.
- Giải thích các rủi ro mutable URL, mutable tag, dependency confusion, compromised publisher/key, build cache và time-of-check/time-of-use.
- Áp dụng `sha256sum -c` hoặc `ADD --checksum` đúng phạm vi và đọc được lỗi checksum mismatch.
- Hiểu cơ chế tin cậy của APT, RPM/DNF, APK; tránh vô hiệu hóa package signature verification.
- Sử dụng lockfiles và hash verification của npm, pip và Go phù hợp cơ chế mỗi hệ sinh thái.
- Giới hạn credential khi tải private artifacts bằng BuildKit secret mounts và quyền runner.
- Tổ chức multi-stage build để công cụ tải/verify không còn trong final runtime image.
- Thiết kế workflow CI có fetch, verification, scan, SBOM, attestation, signing và deploy bằng digest.
- Điều tra khi artifact bị thay thế hoặc checksum/signature mismatch, không “sửa lỗi” bằng cách chấp nhận hash mới vô điều kiện.

## 2. Kiểm chứng cái gì, ở đâu và trước khi làm gì?

Một image thường nhận dữ liệu từ nhiều nguồn:

```mermaid
flowchart TB
    SOURCE["Source repo / Dockerfile"]
    BASE["Base image theo tag hoặc digest"]
    OS["OS package repositories"]
    LANG["npm, PyPI, Go modules..."]
    FILE["HTTP(S) binary / tar archive"]
    GIT["Git repository / submodule"]
    BUILD["Container builder / CI job"]
    VERIFY["Kiểm tra integrity + authenticity + policy"]
    FINAL["Final runtime image"]
    CHECK["SBOM + vulnerability scan + functional tests"]
    REG["Registry + provenance/signature + deploy"]
    SOURCE --> BUILD
    BASE --> BUILD
    OS --> VERIFY
    LANG --> VERIFY
    FILE --> VERIFY
    GIT --> VERIFY
    VERIFY --> BUILD
    BUILD --> FINAL --> CHECK --> REG
```

Sơ đồ biểu thị **các ranh giới tin cậy cần đánh giá**, không khẳng định mọi công cụ đều xác minh đúng lúc theo trình tự này. Chẳng hạn APT xác minh repository metadata và package trong quá trình cài, còn checksum file qua `sha256sum` thường là bước riêng trong Dockerfile.

### 2.1. Điểm kiểm soát tối thiểu

| Nguồn | Đối tượng cần xác định | Bằng chứng phù hợp |
|---|---|---|
| Base image | Image đã chọn là artifact nào? | Registry/repository được duyệt, image digest, signature/provenance khi yêu cầu |
| OS package | Gói đến từ repo và phiên bản nào? | Signed repository metadata/package signature theo ecosystem, keyring trust, version/snapshot |
| HTTP(S) archive/binary | Bytes có khớp release đã duyệt? | SHA-256 đã pin, detached signature và publisher trust khi có |
| Git source | Commit/tag/repository nào? | Full commit ID, signed commit/tag theo policy, repository provenance |
| npm dependency | Tarball nào, từ registry nào? | Lockfile/integrity, registry policy, lifecycle script review |
| Python wheel/sdist | File distribution nào? | Exact version + hash trong lockfile/requirements, trusted index |
| Go module | Module version và nội dung nào? | `go.sum`, Go checksum database khi áp dụng, private module controls |
| External image/stage | Binary copy từ image nào? | Pinned digest, SBOM, signature/provenance và image scan |

### 2.2. Chỉ build từ đầu vào có chủ sở hữu

Một danh mục kiểm soát nên ghi: upstream/publisher, version, expected hash hoặc commit, URL/mirror, owner, ngày phê duyệt, điều kiện cập nhật, license, CVE handling, và cách rollback. Nếu không xác định được owner của một dependency, cần điều tra trước khi biến nó thành thành phần production.

## 3. Bốn thuật ngữ dễ bị đánh đồng

### 3.1. HTTPS/TLS: bảo vệ kênh truyền

HTTPS giúp client xác thực endpoint theo hệ thống CA/trust store và mã hóa dữ liệu trên đường truyền. Đây là điều kiện quan trọng, nhưng **không chứng minh server đang phân phối đúng artifact đã được nhóm phát triển phê duyệt**.

Nếu một repository hoặc tài khoản publisher bị chiếm, HTTPS có thể chuyển một file độc hại một cách hoàn toàn hợp lệ về mặt TLS.

### 3.2. Hash: xác định bytes

SHA-256 tạo một digest từ nội dung. Nếu team đã lưu một digest đáng tin và kiểm tra bytes tải về khớp, khả năng phát hiện **sự thay đổi nội dung** rất cao.

Nhưng SHA-256 không trả lời “ai tạo ra file này?”. Nếu đối phương sửa được cả file **và** checksum mà bạn chấp nhận cùng một nguồn không kiểm chứng, phép so khớp có thể vẫn PASS.

### 3.3. Chữ ký số: xác minh người ký theo trust policy

Chữ ký số ràng buộc nội dung với khóa ký. Verification có ý nghĩa khi:

- Khóa công khai/certificate được xác minh nguồn gốc.
- Fingerprint, identity hoặc chính sách publisher được phê duyệt.
- Nội dung ký khớp dữ liệu đang sử dụng.
- Thuật toán, expiry/revocation, key rotation và timestamp/transparency nếu hệ thống cần được đánh giá.

Chữ ký hợp lệ có thể chứng minh artifact được ký bởi khóa tin cậy, **không chứng minh chương trình không có lỗi bảo mật**.

### 3.4. Provenance/attestation: ai build, từ đâu, bằng gì?

Build provenance có thể mô tả builder, source revision, build parameters, dependencies và artifact digest. Một attestation được ký giúp kiểm tra các tuyên bố theo trust policy. Nó không tự bảo đảm source sạch hoặc build không bị lạm dụng nếu builder/identity thực tế đã bị xâm nhập.

| Kiểm soát | Câu hỏi trả lời được | Không tự chứng minh |
|---|---|---|
| HTTPS | Kênh tới endpoint được xác thực/mã hóa? | Nội dung không bị publisher thay |
| SHA-256 pinned | Bytes tải về khớp hash đã phê duyệt? | Danh tính tác giả, không có CVE |
| Signature | Dữ liệu được ký bằng khóa/identity tin cậy? | Mã không độc hại, logic đúng |
| SBOM | Công cụ phát hiện thành phần nào? | Không sót mọi binary, không có vulnerability |
| Vulnerability scan | Có findings đã biết theo dữ liệu scanner? | An toàn tuyệt đối hoặc exploitability |
| Provenance | Artifact được tạo theo workflow được chứng thực? | Không có malicious input, builder luôn an toàn |
| Functional/security tests | Ứng dụng đáp ứng những trường hợp đã thử? | Không còn mọi hành vi nguy hiểm |

**Kết luận thực hành:** mỗi bằng chứng chỉ được dùng đúng phạm vi mà nó thực sự chứng minh.

## 4. Chuỗi tin cậy: tránh xác minh checksum bằng chính nguồn bị chiếm

Giả sử CI làm hai thao tác:

```bash
curl -fsSLo tool.tar.gz https://downloads.example.invalid/release/tool.tar.gz
curl -fsSLo SHA256SUMS https://downloads.example.invalid/release/SHA256SUMS
sha256sum -c SHA256SUMS
```

Điều này chỉ có giá trị khi bản checksum được **tin cậy theo quy trình riêng**. Nếu upstream hoặc CDN có thể bị thay đổi cả hai file, đối phương có thể thay binary và cập nhật hash tương ứng.

### 4.1. Mô hình threat đơn giản

```mermaid
flowchart TD
    PUB["Publisher / build artifact"]
    FILE["Binary / archive"]
    HASH["Expected hash / signature"]
    TRUST["Trust root đã phê duyệt<br/>key, policy, lockfile review"]
    CI["CI build"]
    VERIFY{"Verification PASS?"}
    USE["Cho phép đưa vào image"]
    BLOCK["Dừng build + điều tra"]
    PUB --> FILE --> CI
    HASH --> VERIFY
    TRUST --> VERIFY
    CI --> VERIFY
    VERIFY -->|"Có"| USE
    VERIFY -->|"Không"| BLOCK
```

Nếu `HASH` được lấy từ cùng nguồn chưa tin cậy rồi tự động chấp nhận, nhánh `TRUST` đã bị bỏ qua.

### 4.2. Nguồn giá trị kỳ vọng tốt hơn

- Digest được ghi trong dependency manifest/lockfile dưới review và kiểm soát thay đổi.
- Checksums đã xác minh qua chữ ký release của publisher.
- Public key hoặc certificate identity được đối chiếu với quy trình onboarding nhà cung cấp.
- Bản artifact/digest được lưu trong kho nội bộ bất biến hoặc có audit.
- Danh sách allowlist đã được security/platform phê duyệt.
- Release metadata có provenance và chữ ký được verify.

### 4.3. TOFU và key rotation

**Trust on first use (TOFU)** là chọn tin một khóa/hash ở lần đầu rồi phát hiện thay đổi về sau. Nó có thể là một bước tiện dụng trong vài workflow, nhưng không đủ mạnh khi lần đầu có nguy cơ bị tấn công.

Khi vendor rotate key, phải xác minh thông báo/khóa mới qua kênh có thể tin cậy. Không tự cập nhật fingerprint mới chỉ vì lệnh verification báo `NO_PUBKEY` hoặc tương đương.

## 5. Cùng một tên phiên bản chưa chắc cùng một nội dung

Ba ví dụ dễ trôi:

- `https://vendor.example.invalid/releases/latest/tool.tar.gz`: URL có thể trả file mới.
- Git branch `main` hoặc tag `v2.4.0`: ref có thể thay đổi nếu không có chính sách bất biến và quyền kiểm soát.
- Docker image tag `team/api:stable`: registry tag có thể được cập nhật để trỏ tới digest khác.

Cần phân biệt:

| Định danh | Thế mạnh | Giới hạn |
|---|---|---|
| Human-readable version `2.4.0` | Dễ thảo luận/release notes | Không bắt buộc ràng buộc bytes |
| SHA-256 của archive | Ràng buộc đúng bytes archive | Không chứng minh tác giả một mình |
| Git commit ID | Xác định đối tượng commit | Trust phụ thuộc repository/signature/quy trình |
| Image digest | Xác định image artifact | Không tự xác thực publisher hoặc patch |
| Chữ ký/attestation | Liên kết bytes/digest với trust identity | Trust root có thể bị compromise |

**Công thức hữu ích:** *phiên bản + digest/commit + publisher trust + bằng chứng kiểm thử*, không chỉ một tag đẹp mắt.

## 6. Kỹ thuật nền tảng: dùng `sha256sum -c` đúng cách

Với Linux builder có GNU coreutils hoặc công cụ tương đương:

```bash
# Trong CI/staging, giả sử file tool.tar.gz đã được tải.
sha256sum tool.tar.gz
```

Lệnh trên **tính digest quan sát được**, chưa chứng minh nó khớp kỳ vọng. Để kiểm chứng, so với expected hash đã được phê duyệt.

Một checksum manifest dạng phổ biến:

```text
<64-hex-sha256-tu-nguon-da-phe-duyet>  tool.tar.gz
```

Hai khoảng trắng là một dạng định dạng đầu vào được `sha256sum -c` hỗ trợ cho file binary/text theo công cụ. Phần `<...>` là placeholder, **không phải checksum hợp lệ**.

```bash
# File vendor-tool.sha256 chứa đúng hash và filename đã được review.
sha256sum -c vendor-tool.sha256
```

Kết quả thành công thường có dạng:

```text
tool.tar.gz: OK
```

Nếu không khớp, lệnh trả non-zero và có thông báo kiểm tra thất bại. Trong Dockerfile với `RUN`, phải bảo đảm non-zero **làm build fail**; không che lỗi bằng `|| true`, `; exit 0` hoặc một wrapper không kiểm soát mã trả về.

### 6.1. Một workflow nhận digest từ release nhưng chưa kiểm chứng

```bash
# Ví dụ KHÔNG ĐỦ ĐỂ XÁC THỰC PUBLISHER:
curl -fsSLo tool.tar.gz https://downloads.example.invalid/tool.tar.gz
sha256sum tool.tar.gz
```

Việc log ra digest sau khi tải chỉ giúp biết file nhận được, không thể kết luận nội dung đó được tổ chức cho phép. Nếu hash đầu tiên đã bị thay, bản ghi vẫn có thể trông “ổn”.

### 6.2. Khi mã hash khác kỳ vọng

Không nên tự cập nhật manifest ngay. Hãy ghi lại expected/observed hash, URL, thời điểm, response metadata, provenance và release record; ngưng publish cho tới khi xác minh được nguyên nhân.

## 7. Ví dụ Dockerfile: tải archive có hash được review

Một cách rõ ràng là **commit checksum đã được phê duyệt vào source**; builder chỉ dùng nó để kiểm tra file tải về.

Giả sử repository có:

```text
Dockerfile
checksums/
  vendor-tool-linux-amd64.sha256
```

Nội dung file `checksums/vendor-tool-linux-amd64.sha256` phải đúng định dạng:

```text
<approved-64-character-sha256-hex>  tool.tar.gz
```

Dockerfile minh họa:

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim AS fetch

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /tmp
COPY checksums/vendor-tool-linux-amd64.sha256 ./vendor-tool.sha256

RUN set -eu; \
    curl --fail --show-error --silent --location \
      --proto '=https' --proto-redir '=https' \
      https://downloads.example.invalid/releases/2.4.0/tool.tar.gz \
      --output tool.tar.gz; \
    sha256sum -c vendor-tool.sha256
```

**Không chạy nguyên xi:** URL `example.invalid` và checksum placeholder không phải artifact thật. Đây là mô hình kiểm chứng, không phải chỉ dẫn tải binary thực tế.

### 7.1. Phân tích từng điểm an toàn

1. `curl --fail` khiến HTTP lỗi thường dẫn tới exit non-zero; `--show-error`/`--silent` giúp có thông tin lỗi mà không in progress bar.
2. `--proto '=https'` và `--proto-redir '=https'` hạn giao thức nguồn/chuyển hướng theo hỗ trợ của curl.
3. Phiên bản `2.4.0` có ý nghĩa con người, còn checksum cố định ràng buộc bytes.
4. Checksum manifest được review cùng source; thay đổi checksum tạo diff có thể phê duyệt.
5. `set -eu` giúp dừng khi lệnh thất bại/biến chưa khai báo theo ngữ cảnh shell hỗ trợ.
6. `sha256sum -c` trả thất bại nếu nội dung sai; không có lệnh nào che exit code.

### 7.2. Vẫn còn việc phải làm

Đoạn trên **chỉ kiểm tra hash**. Trước khi giải nén/thi hành, pipeline vẫn cần:

- Xác minh nguồn checksum/publisher và trust chain.
- Kiểm tra nội dung archive, symlink/path/file modes.
- Xác minh license, SBOM, CVE và yêu cầu runtime.
- Không đưa `curl`, CA package manager, archive và compiler dư vào final stage.
- Test tool trong sandbox phù hợp rồi copy đúng artifact.

### 7.3. Không đặt expected hash vào `ARG` vô điều kiện

`ARG EXPECTED_SHA256` có thể dùng cho cấu hình, nhưng nếu bất kỳ caller nào cũng có thể thay hash tùy ý để “build xanh”, sự bảo đảm của phép pin trở nên yếu. Tốt hơn là manifest/lockfile đã review hoặc CI policy bắt buộc hash thuộc allowlist được duyệt.

## 8. `ADD --checksum`: cách khác cho HTTP(S) source

Với Dockerfile frontend/BuildKit hỗ trợ, `ADD` có thể kiểm tra checksum của remote HTTP(S) source:

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim AS fetch

# Placeholder: thay bằng SHA-256 64 chữ số hex đã được kiểm chứng.
ADD --checksum=sha256:<approved-64-hex> \
    https://downloads.example.invalid/releases/2.4.0/tool.tar.gz \
    /tmp/tool.tar.gz
```

Điểm mạnh: thao tác tải file và kiểm tra digest được thể hiện tại một instruction, không cần tự cài `curl` cho riêng bước download.

### 8.1. Những giới hạn vẫn tồn tại

- Checksum phải đến từ nguồn đã được phê duyệt.
- SHA-256 không chứng minh publisher nếu không có trust root độc lập.
- HTTP URL archive được đặt là **file tải về**, không mặc định giải nén theo cách `ADD` xử lý local tar.
- Nội dung tar hoặc binary vẫn phải được đánh giá trước khi đưa vào runtime.
- Builder/frontend cần hỗ trợ cú pháp tương ứng; không suy mọi phiên bản BuildKit giống nhau.
- File tải từ URL bằng `ADD` có mode mặc định theo semantics Dockerfile; khi dùng trong image non-root cần kiểm tra quyền/owner cụ thể, không giả định file tự executable.

### 8.2. Khi nào dùng `ADD`, khi nào dùng fetch stage?

| Tình huống | Hướng phù hợp |
|---|---|
| Public artifact có digest SHA-256 đã được kiểm chứng | `ADD --checksum` có thể rõ ràng |
| Artifact cần detached signature hoặc nội dung phải phân tích sâu | CI fetch/verify hoặc fetch stage có công cụ tương ứng |
| Private artifact cần credential | BuildKit secret/SSH mounts hoặc CI identity, không ghi token vào Dockerfile |
| Cần kiểm tra license/SBOM/virus policy trước build | CI fetch/verify, xuất artifact đã được phê duyệt |
| Cần offline/hermetic runtime build | Tạo kho artifact đã pin, cung cấp input qua context/mirror nội bộ |

Đừng chọn công cụ chỉ bằng tên `COPY`/`ADD`/`curl`. Mức độ tin cậy đến từ **input, hash, publisher và kiểm chứng**, không tự đến từ instruction.

## 9. Chữ ký số: khác gì việc so SHA-256?

Giả sử vendor phát hành:

```text
tool.tar.gz
tool.tar.gz.asc
```

`tool.tar.gz.asc` có thể là detached OpenPGP signature. Nếu tổ chức đã xác minh khóa public của vendor và lưu ở keyring đáng tin, có thể kiểm chứng bằng `gpgv`:

```bash
# Trên môi trường kiểm thử với keyring vendor đã được phê duyệt:
gpgv --keyring /usr/local/share/keyrings/vendor-approved.gpg \
  tool.tar.gz.asc tool.tar.gz
```

Nếu verification PASS, bằng chứng chứng minh signature hợp lệ với một khóa được tin theo keyring. Nhưng cần giải đáp **khóa trong keyring đã được xác minh bằng cách nào?**

### 9.1. Root of trust nằm ngoài file tải về

Không nên:

1. Tải binary từ nguồn chưa tin.
2. Tải public key từ cùng trang chưa tin.
3. Dùng key mới tải để verify.
4. Kết luận tác giả đã được xác thực độc lập.

Phải xác nhận fingerprint/publisher qua quy trình onboarding, thông báo nhà cung cấp đáng tin, PKI, key transparency hoặc cơ chế tổ chức phê duyệt.

### 9.2. Sửa lỗi `NO_PUBKEY` thế nào?

Nếu thiếu khóa, **không tải khóa đầu tiên tìm thấy rồi chấp nhận**. Xác minh fingerprint, owner, thời hạn, quy trình rotate và repository association trước khi cập nhật keyring.

Nếu chữ ký không hợp lệ, dừng sử dụng artifact và điều tra: file bị thay, signature không tương ứng, key rotate hợp lệ hay incident.

### 9.3. Chữ ký có thể hợp lệ nhưng mã vẫn có vấn đề

Publisher có thể vô tình phát hành bản có CVE hoặc bị tấn công hệ thống build. Cần thêm scan, provenance, kiểm thử và chính sách cập nhật. **Authentication không tương đương safety.**

## 10. APT: package manager đã có mô hình xác minh riêng

Với Debian/Ubuntu, APT thường sử dụng **signed repository metadata**, chẳng hạn `InRelease` hoặc `Release` cùng chữ ký, và các hashes trong metadata để kiểm tra package files.

Đây là chuỗi tin cậy:

```mermaid
flowchart TB
    KEY["Repository signing key đã được tin"]
    RELEASE["Signed InRelease / Release metadata"]
    INDEX["Package indexes có hash liên kết"]
    DEB[".deb package bytes"]
    APT["APT update/install"]
    KEY -->|"Xác minh chữ ký"| RELEASE
    RELEASE --> INDEX --> DEB
    APT --> RELEASE
    APT --> DEB
```

**Lưu ý quan trọng:** Trong mô hình phổ biến, APT xác minh **chữ ký metadata repository**, không yêu cầu mọi `.deb` phải có chữ ký riêng theo cách trực tiếp giống RPM. Các hashes trong metadata liên kết tới bytes package.

### 10.1. Dockerfile mẫu tối thiểu

```dockerfile
FROM debian:bookworm-slim

RUN set -eu; \
    apt-get update; \
    apt-get install -y --no-install-recommends ca-certificates; \
    rm -rf /var/lib/apt/lists/*
```

Ưu điểm:

- Dùng trình quản lý gói của distro và cơ chế xác minh repository.
- `apt-get update` cùng `install` trong một `RUN` giúp tránh trường hợp cache index không phù hợp bước cài.
- `--no-install-recommends` hạn packages phụ không bắt buộc.
- Dọn danh sách tải về trong cùng layer.

Ví dụ **chưa phải image hoàn chỉnh** và không khẳng định tag `bookworm-slim` là bản mới nhất tại thời điểm áp dụng. Production phải pin base digest, kiểm tra lịch bảo trì và cập nhật định kỳ.

### 10.2. Tuyệt đối tránh tắt authentication để “fix build”

Những dấu hiệu cần review:

- `--allow-unauthenticated`.
- Cấu hình APT cho phép repository không có chữ ký.
- Bỏ qua cảnh báo chữ ký sai.
- Nhập khóa GPG tùy ý mà không kiểm tra fingerprint.
- Cho mọi repository tin cùng một khóa có phạm vi quá rộng.

Nếu vendor key hết hạn hoặc repo metadata hỏng, hướng đúng là xác minh thông báo/key rotation, kiểm tra thời gian hệ thống, mạng/proxy và chính sách repository, không tắt verification.

### 10.3. Repository `signed-by` giới hạn phạm vi khóa

Với third-party APT repository, có thể dùng file Deb822 `.sources` và tham chiếu keyring riêng:

```text
Types: deb
URIs: https://packages.vendor.example.invalid/debian
Suites: stable
Components: main
Signed-By: /usr/share/keyrings/vendor-approved.gpg
```

Cấu hình chỉ minh họa. File keyring phải chứa key đúng, **được kiểm chứng fingerprint trước khi cài**. `Signed-By` giúp ràng buộc nguồn repository với khóa thích hợp, tránh đặt key vendor vào nhóm tin toàn cục nếu không cần.

Không sao chép cách làm cũ `curl ... | apt-key add -` hoặc sử dụng `trusted=yes` chỉ để hết cảnh báo.

### 10.4. Ghim package version chưa chắc tái lập được lâu dài

Ví dụ `apt-get install package=1.2.3-1` xác định version mong muốn, nhưng package có thể bị xóa khỏi repository hoặc repository metadata đổi theo thời gian. Để tái lập có thể cần:

- Repository snapshot/mirror nội bộ đã xác minh.
- Base digest cố định.
- Package version và architecture.
- Signed metadata/keys còn hợp lệ.
- Release manifest ghi chính xác input.

Không nhầm version pinning với bảo đảm byte-for-byte reproducibility cho toàn Docker build.

## 11. RPM/DNF và APK: đúng mô hình tin cậy của từng hệ

Không dùng một lệnh kiểm tra hash tự chế để thay cơ chế package manager mà không hiểu hệ sinh thái.

### 11.1. RPM/DNF

Với distro RPM-family, repository/package policy thường dùng GPG signatures và các tùy chọn như `gpgcheck=1`; việc xác minh repository metadata phụ thuộc khả năng và cấu hình tương ứng, ví dụ `repo_gpgcheck=1` ở repo hỗ trợ.

```text
# Ví dụ thuộc tính repo cần xác minh trên hệ thống RPM-family.
gpgcheck=1
repo_gpgcheck=1
gpgkey=https://packages.vendor.example.invalid/keys/repo-signing-key
```

**Không dùng nguyên xi:** URL là ví dụ. Ngay cả khi `gpgkey` dùng HTTPS, key vẫn phải được xác minh fingerprint và gắn đúng repository.

Lệnh `rpm --checksig` có thể kiểm tra package signature/digest trong môi trường tương ứng, nhưng cách diễn giải `NOKEY`, signature hợp lệ hoặc chỉ hash tùy phiên bản và trust database. Không coi “digest OK, signature NOKEY” là đã xác thực publisher.

### 11.2. Alpine APK

APK dựa vào repository metadata và cơ chế xác minh chữ ký với trusted keys theo phiên bản Alpine/tooling. Cần:

- Chỉ dùng repository được phê duyệt.
- Xác minh khóa tin cậy và nguồn cấu hình.
- Không tắt verification hoặc dùng mirror tùy ý.
- Có kiểm soát phiên bản và lịch cập nhật.
- Quét final image và kiểm tra thư viện/runtime tương thích.

Ví dụ cài một package:

```dockerfile
FROM alpine:3.21
RUN apk add --no-cache ca-certificates
```

Đây là mẫu syntax, không khẳng định version `3.21` luôn còn được hỗ trợ tại thời điểm chạy. Không chọn Alpine chỉ vì image nhỏ nếu ứng dụng cần glibc/native addons không tương thích musl.

### 11.3. Nguyên tắc chung của package managers

| Phương diện | Điều cần kiểm tra |
|---|---|
| Repository | URL/mirror và publisher được phê duyệt |
| Trust root | Keyring/fingerprint, quyền cập nhật key |
| Metadata | Chữ ký/hashes được package manager kiểm tra |
| Package | Version, architecture, digest/signature theo ecosystem |
| Pinning | Version/snapshot/lock hoặc release manifest |
| Builder | Không disable signature verification |
| Runtime | Không để package manager trong final image nếu không cần |
| Inventory | SBOM, scan và nguồn cập nhật/rollback |

## 12. npm: lockfile và `integrity` là những gì?

Với npm, `package-lock.json` ghi các phiên bản/phụ thuộc cụ thể và có thể ghi trường `integrity` (Subresource Integrity hash) cho package tarballs.

Ví dụ CI/build:

```dockerfile
FROM node:22-bookworm-slim AS deps
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev
```

`npm ci` thường yêu cầu lockfile nhất quán với `package.json` và không viết lại lockfile theo cùng cách `npm install` khi cập nhật dependencies. Nó hỗ trợ build tái lập hơn, nhưng **không tự chứng minh package publisher đáng tin**.

### 12.1. Những gì lockfile hỗ trợ

- Liệt kê dependency tree cụ thể.
- Ràng buộc package tarball với integrity value khi có.
- Giảm dependency drift từ version ranges.
- Tạo diff review khi người phát triển cập nhật packages.

### 12.2. Những gì lockfile chưa đủ

- Package đã được đăng ký bởi đúng chủ sở hữu dự kiến hay chưa.
- Maintainer account/registry có bị chiếm không.
- Lifecycle scripts có thực thi mã tùy ý trong build không.
- Package có CVE/behavior ngoài yêu cầu không.
- Thư viện có lấy thêm nội dung từ xa trong install scripts không.

### 12.3. Lifecycle scripts và dependency confusion

Một package npm có thể chạy scripts trong quá trình install theo cơ chế được npm hỗ trợ. Với nguồn ít tin cậy, đây là nguy cơ thực thi mã **ngay trong builder**, nơi có thể có network, cache hoặc secrets.

Có thể đánh giá `npm ci --ignore-scripts` khi ứng dụng và package tương thích. Nhưng **không bật mù** vì native addons hoặc các package cần bước build script hợp lệ có thể bị lỗi; phải test và chỉ cấp quyền/network cần thiết cho install stage.

Cần kiểm tra cả tên package nội bộ, scope và registry mapping để giảm nguy cơ **dependency confusion** khi public package trùng tên private package.

## 13. Python pip: yêu cầu hash cho từng distribution

Với pip, chế độ `--require-hashes` giúp buộc dependency được cài phải tương ứng với hash đã ghi.

Một file requirements minh họa:

```text
# Chỉ là mẫu cấu trúc, cần thay version và hash có thật.
example-lib==1.2.3 \
    --hash=sha256:<approved-wheel-sha256>
```

Lệnh:

```bash
python -m pip install --require-hashes -r requirements.txt
```

### 13.1. Điều kiện để chế độ hash có ý nghĩa

- Các packages cần được pin phiên bản chính xác.
- **Mọi package được yêu cầu trong dependency graph** (kể cả transitive dependencies được giải quyết) phải có hashes hợp lệ theo quy tắc pip.
- Có thể cần nhiều hashes cho các wheel/sdist khác nhau theo platform/architecture.
- Source của requirements/lockfile phải được review.
- Repository/index và credentials cần chính sách tin cậy riêng.

Đừng lấy ví dụ một dependency có hash rồi suy toàn bộ cây phụ thuộc đã được khóa.

### 13.2. Wheel hay source distribution?

Nếu pip cài `sdist`, build backend có thể thực thi code khi tạo wheel, ảnh hưởng supply-chain risk của builder. Có thể dùng `--only-binary=:all:` khi **tất cả dependencies có wheel phù hợp**, nhưng không mặc định mọi project đáp ứng.

Ví dụ điều kiện cụ thể:

```bash
python -m pip install --require-hashes --only-binary=:all: \
  -r requirements.txt
```

Phải test trên đúng kiến trúc và phiên bản Python. Nếu không có wheel hợp lệ, không nên chuyển sang repository/URL không kiểm chứng để “làm build qua”.

### 13.3. Private index và dependency confusion

Nếu dùng `--extra-index-url` hoặc nhiều index, cần hiểu cách pip chọn candidates và rủi ro package public trùng tên nội bộ. Ưu tiên repository proxy/mirror nội bộ hoặc index policy phân tách đúng phạm vi, không để một package nội bộ được giải quyết ngẫu nhiên từ public index.

## 14. Go modules: `go.sum` và checksum database

Go modules sử dụng `go.mod` và `go.sum` để ghi phiên bản và checksums của module content. Theo cấu hình mặc định, Go có thể dùng checksum database công khai để xác minh module downloads với một hệ sinh thái có khả năng kiểm tra công khai.

```bash
# Trong builder Go, với source và go.mod/go.sum đã được review:
go mod download
go mod verify
```

`go mod verify` giúp kiểm tra modules đã tải trong module cache có khớp checksums được ghi nhận, theo công cụ. Nhưng không tự chứng minh source package không có code độc hại hoặc upstream maintainer không bị chiếm.

### 14.1. Private modules

Các biến như `GOPRIVATE`, `GONOSUMDB` và `GONOPROXY` điều chỉnh hành vi với modules nội bộ. Khi bỏ qua public checksum database cho module private, tổ chức cần cơ chế tin cậy khác: Git commit/provenance, repository ACL, internal proxy/cache và dependency review.

Không đặt `GOSUMDB=off` cho mọi module chỉ để xử lý lỗi signature/checksum; việc đó làm mất một lớp xác minh quan trọng và cần review exception thật.

### 14.2. Tại sao `go.sum` vẫn cần review?

- Developer có thể cập nhật module version/hash.
- Dependency có thể được thêm gián tiếp.
- Repository module hoặc release process có thể bị chiếm.
- Code generator hoặc toolchain có thể đưa nguồn build mới vào.

Hash mismatch phải dẫn tới điều tra, không phải tự xóa `go.sum` rồi tái tải để lấy hash mới.

## 15. Git: commit pinning khác xác minh người ký

Một bước build lấy source trực tiếp:

```dockerfile
# Mẫu không pin: repository có thể thay default branch.
ADD https://git.example.invalid/team/crypto-helper.git /src/crypto-helper/
```

Rủi ro: default branch có thể dịch chuyển, nên Dockerfile không đổi nhưng source thay đổi.

### 15.1. Full commit và signed release

Một lựa chọn tốt là pin Git commit ID đã được review, và nếu quy trình phát hành yêu cầu, xác minh signed commit hoặc signed tag với key/identity đã được phê duyệt.

- **Commit ID:** xác định nội dung và lịch sử commit trong Git object model.
- **Signed commit/tag:** có thể xác thực người ký theo trust root, cần xác minh signing key/cert.
- **Repository access:** giúp kiểm soát ai có thể thay đổi refs, nhưng không thay signature.
- **Dependency review:** vẫn cần scan và test source.

### 15.2. `ADD --checksum` với Git

Dockerfile frontend hỗ trợ cách dùng `ADD --checksum` với Git source để ràng buộc commit (khác dạng `sha256:...` cho HTTP). Hãy kiểm tra cú pháp/phiên bản frontend đang chạy. Dùng **full commit ID** và policy về nguồn Git, không dựa vào default branch hay một tag tùy ý.

Ví dụ minh họa cấu trúc:

```dockerfile
# Chỉ là mẫu; phải thay commit ID thật, kiểm tra frontend và policy.
ADD --checksum=<approved-full-git-commit> \
    https://git.example.invalid/team/crypto-helper.git#v2.4.0 \
    /src/crypto-helper/
```

Nếu muốn kiểm tra signatures hoặc có private repo phức tạp, CI checkout/verify ngoài Dockerfile rồi `COPY` source đã duyệt vào builder có thể dễ kiểm toán hơn.

### 15.3. Không giữ `.git` trong runtime chỉ để biết version

Image runtime nên chỉ chứa artifact và metadata phát hành cần thiết. Lưu commit SHA trong provenance/OCI labels thay vì copy toàn bộ Git history và private remotes, trừ khi chức năng thực tế bắt buộc.

## 16. Dependency confusion và typosquatting: checksum không giải quyết hết

Nếu một package nội bộ tên `payment-utils` được import nhưng package manager chọn nhầm một package công khai trùng tên, bạn có thể **pin rất chính xác hash của package sai**.

Biện pháp:

- Namespace/scope cho packages nội bộ.
- Registry/index routing được cấu hình rõ.
- Private mirror/proxy với allowlist.
- Kiểm tra publisher và package ownership.
- Lockfiles được review cùng manifest.
- Chặn install scripts có rủi ro theo chính sách.
- Ghi registry source và resolved URL vào bằng chứng khi công cụ hỗ trợ.

### 16.1. Typosquatting

Một tên gần giống package phổ biến có thể là package khác do publisher khác quản lý. Hash cho biết nội dung chính xác của package sai đó, không chứng minh lựa chọn package đúng.

Cần review tên, repository, maintainer/publisher và dependency changes; không chỉ kiểm số CVE.

## 17. Build cache: có thể dùng bytes cũ hoặc làm khó tái hiện

BuildKit và các builder có cơ chế cache theo instruction và inputs. Một nguồn remote có thể thay đổi trong khi Dockerfile không đổi; hành vi tái sử dụng cache phụ thuộc builder/source và cấu hình.

**Không nên giả định:**

- Mỗi lần `RUN curl ...` đều tải lại file mới.
- Mỗi lần dùng `ADD URL` đều nhận ngay phiên bản mới nhất.
- Build không cache đồng nghĩa tải nội dung an toàn.
- Cache hit đồng nghĩa artifact đã từng được verify theo trust policy hiện hành.

### 17.1. Vì sao `--no-cache` không sửa supply chain?

Tắt cache có thể làm builder tải lại bytes mới, nhưng nếu không pin hash, bạn có thể nhận artifact **khác** mà không phát hiện. Cách đúng là pin checksum/commit, kiểm tra trust và scan/test final digest.

### 17.2. Cache chung và builder bị xâm nhập

Cache được chia sẻ giữa project/runner có thể tạo phạm vi tin cậy mới. Cần:

- Phân vùng cache theo trust level.
- Không ghi secret vào cache layers.
- Quản lý quyền push/pull cache.
- Review remote cache imports.
- Chạy build trên runner có chính sách isolation.
- Không coi cache không rõ nguồn là artifact đã được tổ chức phê duyệt.

### 17.3. Hai kiểu tái lập

- **Input determinism:** mọi package/archive/commit/base digest được xác định.
- **Byte-for-byte reproducibility:** cùng inputs và môi trường cho output bytes giống hệt.

Input determinism là nền tảng; byte-for-byte reproducibility có thể cần kiểm soát compiler, timestamps, environment, filesystem ordering và nguồn package snapshot.

## 18. Multi-stage: tách công cụ tải/verify khỏi image runtime

Một pattern hữu ích:

```mermaid
flowchart LR
    PIN["Lockfile/checksum/release manifest"]
    FETCH["Fetch stage: curl / package manager"]
    VALID["Verify: checksum/signature, archive inventory"]
    BUILD["Build/test stage"]
    FINAL["Final runtime image: chỉ binary/deps"]
    SCAN["SBOM + scan + test final digest"]
    PIN --> FETCH --> VALID --> BUILD --> FINAL --> SCAN
```

Ví dụ Dockerfile học tập:

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim AS fetch

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates curl tar \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /tmp
COPY checksums/vendor-tool.sha256 ./tool.sha256
RUN set -eu; \
    curl -fsSL --proto '=https' --proto-redir '=https' \
      https://downloads.example.invalid/releases/2.4.0/tool.tar.gz \
      -o tool.tar.gz; \
    sha256sum -c tool.sha256; \
    mkdir -p /opt/vendor; \
    tar -xzf tool.tar.gz -C /opt/vendor

FROM gcr.io/distroless/static-debian12:nonroot AS runtime

# Giả định archive đã được kiểm tra và chứa đường dẫn /opt/vendor/bin/tool.
COPY --from=fetch --chown=65532:65532 \
     /opt/vendor/bin/tool /usr/local/bin/tool

USER 65532:65532
ENTRYPOINT ["/usr/local/bin/tool"]
```

**Không chạy nguyên xi:** URL và checksum là placeholder, archive giả định cấu trúc `bin/tool`; cần xác minh đường dẫn, architecture, dynamic libraries, mode executable và tính an toàn của quá trình unpack.

### 18.1. Ưu điểm

- `curl`, `apt`, `tar` và package metadata của stage tải không cần có mặt trong final.
- Chỉ executable thật sự cần được copy sang runtime.
- Hash được kiểm tra trước khi unpack/copy vào final.
- Runtime có thể dùng user non-root và base tối giản.

### 18.2. Giới hạn

- Multi-stage không xác thực publisher thay checksum.
- Archive dù có hash đúng vẫn có thể chứa nội dung nguy hiểm nếu digest được phê duyệt sai hoặc publisher bị chiếm.
- Binary có thể có runtime shared libraries cần copy hoặc chọn base tương thích.
- Nếu tar có đường dẫn/symlink không mong muốn, việc unpack cũng phải được bảo vệ; không coi `sha256sum` là kiểm tra an toàn đường dẫn.
- Các công cụ fetch có thể vẫn xuất hiện trong builder cache/intermediate stage; cần bảo vệ builder và retention.

## 19. Archive verification: checksum PASS chưa có nghĩa unpack an toàn

Một tar/zip chứa file nội bộ. Các rủi ro bao gồm:

- Entry path không mong muốn, `..`, absolute path hoặc symlink.
- File thực thi không thuộc chức năng.
- File mode/owner không thích hợp.
- File ẩn, credential hoặc configuration nhạy cảm.
- Archive bomb hoặc dữ liệu nén có kích thước giải nén lớn bất thường.
- Dependency/embedded binaries có CVE.

### 19.1. Kiểm kê archive trước khi giải nén

Trên môi trường lab, với archive đã được xác minh integrity:

```bash
tar -tf tool.tar.gz
```

Dùng danh sách entries để review file type/path. Nếu cần xem metadata:

```bash
tar -tvf tool.tar.gz
```

**Không chạy giải nén archive không tin cậy như root trong môi trường production.** Dùng sandbox hạn quyền, quota filesystem và kiểm tra path/symlinks trước. Các loại extractor có cơ chế bảo vệ khác nhau; không giả định mọi archive đều an toàn chỉ vì tên file `.tar.gz`.

### 19.2. TOCTOU: verify rồi tải lại là sai

Một pipeline kiểm tra `tool.tar.gz`, sau đó xóa nó và tải lại cùng URL để giải nén **không còn sử dụng đúng bytes vừa xác minh** nếu URL mutable.

Phải **verify đúng file sẽ sử dụng**. Nếu giải nén/copy theo một bước khác, bảo đảm không có bước thay đổi hoặc tải lại artifact ở giữa.

### 19.3. File permissions

Sau unpack, kiểm tra executable bits và quyền ghi. Chạy binary với UID không phải root nếu hợp lệ; không dùng `chmod -R 777` để chữa lỗi permission.

## 20. BuildKit secrets: xác thực nguồn private mà không nhúng token vào image

Private package repositories cần credentials. Các cách nguy hiểm:

```dockerfile
# KHÔNG DÙNG: token có thể lộ trong image/build metadata hoặc logs.
ARG PRIVATE_TOKEN
RUN curl "https://user:$PRIVATE_TOKEN@packages.example.invalid/tool" \
    -o /tmp/tool
```

Rủi ro: credential có thể xuất hiện trong command-line, logs, history, cache hoặc artifact tùy hành vi builder/script.

### 20.1. Secret mount

BuildKit hỗ trợ `RUN --mount=type=secret`:

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim AS fetch

# Công cụ fetch-private-artifact là placeholder do tổ chức kiểm tra.
RUN --mount=type=secret,id=repo_token,required=true \
    /usr/local/bin/fetch-private-artifact
```

Secret có thể được cung cấp từ CI/CLI theo cơ chế được hỗ trợ và chỉ có trong step cần thiết. Phải test script:

- Không in token vào stdout/stderr.
- Không ghi token vào output file/layer.
- Không chuyển secret sang final stage.
- Không cấp token quyền push/admin nếu chỉ cần download.
- Không để token có thời hạn quá dài.
- Sau fetch vẫn phải verify digest/signature của artifact.

### 20.2. SSH mount cho Git riêng

BuildKit có cơ chế SSH mount cho một số workflow cần SSH agent. Nó giúp hạn việc copy private SSH key vào image, nhưng phải kiểm tra host key/trust, quyền repository, agent forwarding và code được lấy về. Authentication với Git server không thay được commit pinning.

### 20.3. Khi secrets đã bị lộ trong layer

Xóa ở layer sau không xóa bytes khỏi layer cũ. Cần xác định registry/cache/log exposure, thu hồi/rotate credential, rebuild sạch từ đầu vào tin cậy và kiểm tra artifact mới.

## 21. Không chạy script từ Internet ngay sau tải

Một pattern đáng lo:

```dockerfile
# KHÔNG KHUYẾN NGHỊ: tải và thực thi script chưa được review.
RUN curl -fsSL https://install.example.invalid/setup.sh | sh
```

Vấn đề:

- Không có version/digest.
- Script có thể đổi theo thời gian.
- Nội dung được thực thi ngay với quyền của build step, thường là root trong builder.
- Script có thể chạy lệnh phụ, thêm repository key, tải thêm artifact hoặc dùng secrets.
- Nếu stream/download lỗi, pipe handling có thể khiến người viết bỏ sót failure mode tùy shell.
- Kết quả khó tái lập và khó kiểm toán.

### 21.1. Hướng thay thế

- Dùng package manager có signed metadata của repository được phê duyệt.
- Tải **file script** tới vị trí tạm, xác minh hash/signature/publisher và review nội dung trước khi thực thi.
- Pin script version và mọi dependency thứ cấp.
- Thực thi trong builder cô lập, chỉ cấp network/credentials cần.
- Copy artifact đầu ra có kiểm chứng sang final stage.

Tuyệt đối không thêm `curl -k`, `wget --no-check-certificate`, `GIT_SSL_NO_VERIFY=1` hoặc một bước tương đương để vượt lỗi TLS xác thực mà chưa điều tra trust chain.

## 22. Cô lập network build và nguồn dữ liệu

Docker build có thể truy cập network khác với network của container production. **Kubernetes NetworkPolicy của Pod runtime không tự áp lên CI runner/build container.**

Các biện pháp:

- Cho builder egress tới registry/mirror đã phê duyệt.
- Không cấp network toàn Internet cho dependency install nếu không cần.
- Tách runner cho code không tin cậy và code production.
- Dùng private mirror hoặc artifact repository với audit.
- Tách credentials theo stage/project/environment.
- Không mount Docker socket host vào untrusted build job tùy tiện.
- Dùng offline/no-network phases để test build không tải thêm ngoài inputs được duyệt khi khả thi.

### 22.1. `RUN --network=none` dùng khi nào?

BuildKit hỗ trợ cấu hình network cho một số `RUN` steps. Sau khi inputs đã được fetch/verify, có thể chạy bước kiểm tra hoặc compile không cần network:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS verify
COPY checksums/tool.sha256 /tmp/tool.sha256
COPY vendor/tool.tar.gz /tmp/tool.tar.gz

RUN --network=none cd /tmp && sha256sum -c tool.sha256
```

Đoạn chỉ minh họa, yêu cầu file có thật và checksum hợp lệ trong build context. `--network=none` của một step **không chứng minh toàn bộ pipeline hermetic**; các bước trước/đầu vào khác vẫn cần kiểm soát.

### 22.2. Quyền build runner

Chạy `RUN` thường với quyền của user trong build container, nhưng builder daemon, cache, network, mounts và credentials có quyền riêng. Untrusted Dockerfile có thể là **mã được thực thi** trong builder, nên isolation của runner là một phần của threat model.

## 23. Package signing key bị thay: xử lý như một sự kiện an ninh

Ví dụ APT báo chữ ký repository không xác minh được hoặc RPM báo signature key không khớp.

Không nên:

- Tắt `gpgcheck` hoặc APT authentication.
- Chấp nhận khóa mới không có fingerprint/owner.
- Bỏ qua lỗi vì “repo dùng HTTPS”.
- Thay repository bằng mirror công khai không được phê duyệt.
- Tự thêm `--allow-unauthenticated` để CI xanh.

Cần:

1. Ghi URL/repository, key ID/fingerprint đang tin, thời điểm và thông báo lỗi.
2. Kiểm tra clock/time của builder.
3. Xác minh release/key rotation announcement qua nguồn chính thức.
4. Đối chiếu fingerprint qua kênh tin cậy.
5. Review thay đổi repo/key trong source/CI, có approver.
6. Cập nhật keyring có phạm vi phù hợp và rebuild.
7. Scan/test final image, giữ chứng cứ incident nếu có dấu hiệu compromise.

Mất khả năng verify có thể do lỗi cấu hình hợp lệ; **không tự kết luận đã bị tấn công**, nhưng cũng không được coi là lỗi phiền toái có thể bỏ qua.

## 24. Khi phát hiện checksum mismatch: runbook điều tra

```mermaid
flowchart TD
    START["CI verification mismatch"]
    FREEZE["Dừng publish, giữ evidence"]
    INPUT["Ghi URL, expected/observed hash, artifact, thời điểm"]
    CHECK{"Có release/change hợp lệ?"}
    VERIFY["Verify publisher, signature, provenance và release mới"]
    INCIDENT["Điều tra upstream/mirror/CI compromise"]
    UPDATE["Review cập nhật manifest/hash"]
    REBUILD["Rebuild từ input được duyệt"]
    QA["SBOM + CVE scan + tests + deploy digest"]
    START --> FREEZE --> INPUT --> CHECK
    CHECK -->|"Có bằng chứng"| VERIFY --> UPDATE --> REBUILD --> QA
    CHECK -->|"Chưa rõ / không"| INCIDENT
    INCIDENT -->|"Xác minh nguồn mới"| VERIFY
```

### 24.1. Dữ liệu cần ghi

| Thuộc tính | Lý do |
|---|---|
| URL, repository, registry và redirects | Xác định nguồn thực tế |
| Expected hash và observed hash | Nhận diện bytes nào bị thay |
| Version/tag/commit | Đối chiếu release |
| Builder ID, image/base digest, time | Tái hiện môi trường |
| CI job ID, source commit, approver | Gắn sự kiện với thay đổi |
| Signature/publisher trust result | Phân biệt integrity và authenticity |
| Cache/mirror configuration | Tìm nơi bytes khác xuất hiện |
| Image digests đã phát hành | Đánh giá phạm vi ảnh hưởng |
| Credentials sử dụng | Xác định rủi ro lộ hoặc lạm dụng |
| Quyết định và owner | Đóng vòng kiểm soát thay đổi |

### 24.2. Không xóa bằng chứng trước khi hiểu vấn đề

Nếu CI tự xóa cache, thay hash và tiếp tục build, đội an ninh có thể mất khả năng xác định artifact nào đã được dùng. Theo playbook, lưu bản sao hash/logs/provenance đã redaction và cách ly file nghi vấn khi được phép, tránh thực thi file đó trong môi trường production.

### 24.3. Nếu artifact xấu đã được deploy

- Xác định final image digest và Pod/Deployment sử dụng.
- Dừng rollout, xem xét rollback theo mức rủi ro.
- Thu registry/build/signature audit, runtime logs và network telemetry.
- Đánh giá việc lộ secrets/credential của builder và workload.
- Rotate credential liên quan nếu có bằng chứng hoặc rủi ro hợp lý.
- Rebuild từ nguồn tin cậy và triển khai theo digest.
- Cập nhật dependency approval policy, CI isolation và alert.

**Đổi image tag** không tự thay các Pod đang chạy nếu chưa có rollout phù hợp; phải xác minh runtime image IDs và deployment state.

## 25. Thiết kế CI: kiểm chứng trước khi đưa artifact vào final image

Một pipeline khuyến nghị:

1. **Source review:** kiểm tra Dockerfile, dependency manifest, lockfiles và thay đổi checksums.
2. **Resolve inputs:** xác định base digest, package versions, external URL/Git commit.
3. **Fetch với hạn quyền:** egress theo allowlist, không dùng root credentials dài hạn.
4. **Verify:** package-manager signature, checksum, detached signature/provenance tùy nguồn.
5. **Inspect:** kiểm tra archive paths, binary type, package publisher, license.
6. **Build:** multi-stage và đảm bảo final chỉ có runtime artifacts cần.
7. **SBOM:** lập danh mục thành phần trên final image digest.
8. **Scan:** vulnerability, secret/config policy và các phát hiện liên quan.
9. **Test:** startup, DNS/TLS, dependency/native libs, UID/GID, volume, probes.
10. **Sign/attest/publish:** ký và gắn provenance theo trust policy; hạn quyền registry.
11. **Deploy:** sử dụng digest/verified artifact, kiểm tra admission/runtime policy.
12. **Monitor/rebuild:** theo dõi CVE, upstream release và cập nhật định kỳ.

### 25.1. Mẫu input manifest có thể review

```yaml
# Mẫu khai báo đầu vào; không phải schema của công cụ CI cụ thể.
artifact:
  name: vendor-tool
  owner: platform-security
  source: https://downloads.example.invalid/releases/2.4.0/tool.tar.gz
  version: "2.4.0"
  sha256: "<approved-64-hex>"
  publisher_identity: "vendor-release-key-approved"
  architecture: linux-amd64
  usage: build-tool-only
  destination_stage: builder
  verification:
    checksum: required
    signature: required-if-available
    archive_review: required
  review:
    approver: "release-owner"
    ticket: "CHANGE-EXAMPLE"
```

Giá trị trên là **minh họa**, không cấu hình có thể import vào CI. Policy thực tế nên định nghĩa schema, cách xác minh chữ ký, phạm vi ngoại lệ và giữ bằng chứng có hiệu lực.

### 25.2. Điều kiện dừng pipeline

Nên fail build/publish khi:

- Checksum hoặc signature không khớp.
- Trust key mới chưa được phê duyệt.
- Source không thuộc allowlist khi policy yêu cầu.
- Artifact được tải nhưng không có phiên bản/digest cho dependency quan trọng.
- Archive có path/metadata bị cấm.
- Secrets bị phát hiện trong image/layer theo policy.
- SBOM/scan/test critical gate không đạt.
- Provenance/signature bắt buộc không được tạo hoặc không verify.

Không dùng biến `SKIP_VERIFY=true` không có owner/expiry để đưa production qua cổng kiểm soát.

## 26. SBOM và vulnerability scan sau verification

Verification có thể chứng minh **đúng bytes dự kiến**, nhưng bytes đó vẫn có thể chứa vulnerability.

### 26.1. Scan final image, không chỉ file download

Một vendor archive chứa nhiều binary và thư viện; Docker build có thể chỉ copy một phần. SBOM/scan trên archive đầu vào và final image có mục tiêu bổ sung nhau:

- **Input scan:** phát hiện rủi ro của artifact trước khi sử dụng.
- **Final scan:** xác định thực tế những file/package có mặt trong runtime artifact.
- **Runtime telemetry:** xác định thành phần nào chạy/gọi network/file APIs.

### 26.2. Gắn bằng chứng vào digest

Một scan report cho `billing-api:latest` không đáng tin bằng report gắn `sha256:...` của image đã được phát hành. Tag có thể thay đổi theo thời gian.

| Bằng chứng | Nên gắn với |
|---|---|
| Checksum vendor archive | File bytes/version |
| Git signed commit | Commit ID + key/identity |
| OS packages | Repo metadata, version, image digest |
| SBOM | Final image digest |
| Vulnerability report | Final digest + scanner/database timestamp |
| Signature/provenance | Artifact digest, builder/source identity |
| Kubernetes deployment | Image ID/digest chạy thật và Pod UID |

### 26.3. Không đánh đồng “không phát hiện” với “không có”

SBOM/scanner có thể không nhận diện binary statically linked, file copy thủ công hoặc một hệ sinh thái chưa được hỗ trợ. Kết hợp filesystem/layer inventory, dependency manifests, scan và tests.

## 27. Base image và registry cũng cần xác minh

Bài này nói về gói/file tải **trong quá trình build**, nhưng `FROM` cũng kéo một image từ registry:

```dockerfile
# Tag có thể thay đổi nếu registry cho phép.
FROM debian:bookworm-slim
```

Đối với môi trường yêu cầu pin chặt, dùng base digest từ registry/nguồn đã được duyệt, kèm cập nhật có kiểm soát.

### 27.1. Pin digest không tự vá lỗ hổng

Digest giúp cố định content. Nếu upstream vá base, digest cũ vẫn trỏ tới bytes cũ. Cần lịch rebuild, dependency update, scanner/alert và change approval.

### 27.2. Signature và provenance của image

Registry có thể hỗ trợ chữ ký/attestation qua công cụ/chính sách như Sigstore/Cosign. Cấu hình xác minh cần chỉ định publisher identity, trust root và artifact digest. Chỉ kiểm tra “có một chữ ký” mà không xác minh **ai ký và quy trình có được phép không** là chưa đủ.

### 27.3. `COPY --from` external image

Một lệnh `COPY --from=external-image` đưa một binary từ image khác vào stage. Nguồn đó phải được pin digest/kiểm chứng tương tự dependency khác, ngay cả khi lệnh không có `curl`/`ADD` rõ ràng.

## 28. Supply-chain attack paths cần biết

### 28.1. Upstream package maintainer compromise

Đối phương có quyền publish một version mới dưới cùng package name. Package manager có thể kiểm tra checksum hoàn toàn chính xác **cho package độc hại đó**. Cần publisher identity, release review, dependency approval và scan/tests.

### 28.2. Repository signing key bị lộ

Một attacker có khóa ký được tin có thể tạo metadata/chữ ký hợp lệ theo policy hiện tại. Biện pháp: bảo vệ/rotate key, thu hẹp trust scope, phát hiện bất thường, transparency/provenance khi phù hợp và review release.

### 28.3. Dependency confusion

Build dùng public package thay private package cùng tên. Lockfile ban đầu hoặc package registry mapping yếu có thể dẫn tới tải mã sai nguồn. Cần routing/index policy và kiểm tra ownership/source.

### 28.4. Mutable Git tag hoặc tar URL

Build hôm nay và ngày mai dùng cùng ref/URL nhưng bytes khác. Digest/commit pinning và artifact retention giúp phát hiện và rollback.

### 28.5. Compromised CI runner/cache

Một runner có thể sửa input, làm giả báo cáo hoặc đánh cắp build secrets. Cần runner isolation, audit và xác minh provenance từ builder được tin, không chỉ kiểm hash tại một môi trường bị chiếm.

### 28.6. Package install scripts thực thi tùy ý

Ngay trong `npm ci` hoặc `pip install` từ sdist, code build/install có thể chạy trong builder. Hạn network, credentials, package sources và review lifecycle/build scripts. Không để untrusted PR build với cùng đặc quyền và secrets như protected release pipeline.

## 29. Thực hành A — Từ checksum quan sát được sang checksum được phê duyệt

> **Môi trường:** staging/lab, chỉ dùng file vô hại do người học được phép tạo. Không tải/thi hành binary không rõ nguồn trên máy sản xuất.

Giả sử bạn có `tool.tar.gz` và release manifest đã được bảo vệ bằng review. Thực hiện:

```bash
sha256sum tool.tar.gz
sha256sum -c vendor-tool.sha256
```

Điền bảng:

| Câu hỏi | Bằng chứng |
|---|---|
| File thực tế tên gì, size bao nhiêu? | Metadata file |
| Observed SHA-256 là gì? | `sha256sum tool.tar.gz` |
| Expected SHA-256 đến từ đâu? | Manifest/approval/signature |
| Hai giá trị có khớp? | Exit status `sha256sum -c` |
| Ai phê duyệt hash? | Change/ticket/release owner |
| Artifact đã được scan/test? | SBOM, vulnerability và functional evidence |

**Đáp án định hướng:** Hash PASS chỉ chứng minh bytes khớp manifest. Chưa đủ nếu không biết manifest có được phê duyệt/trust đúng không.

## 30. Thực hành B — Review Dockerfile tải file không pin

Đoạn cần review:

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y curl
RUN curl -fsSL https://downloads.example.invalid/tool/latest/tool \
    -o /usr/local/bin/tool \
    && chmod +x /usr/local/bin/tool
ENTRYPOINT ["/usr/local/bin/tool"]
```

### 30.1. Liệt kê vấn đề

- Base không pin digest theo yêu cầu môi trường nghiêm ngặt.
- Tool remote dùng `latest`.
- Không checksum/signature/publisher validation.
- `curl` được giữ trong runtime image.
- Không có owner/UID non-root.
- Không có scan/provenance/test.
- Thiếu kiểm tra dynamic dependencies, command behavior và license.
- Không biết file do vendor phát hành hay có nội dung bất ngờ.

### 30.2. Hướng sửa

Dùng checksum đã phê duyệt, fetch/verify ở stage riêng, kiểm tra archive/binary, copy executable vào runtime base, chạy non-root và test. Với chương trình phụ thuộc dynamic libs phải chọn base phù hợp. Không “sửa” bằng cách chỉ thêm `--insecure` hay tắt signature verification.

## 31. Thực hành C — Lỗi chữ ký repository

Khi CI chạy `apt-get update` và nhận cảnh báo signature/key:

**Các giả thuyết:**

1. Key đã hết hạn/rotate đúng quy trình.
2. Builder sai thời gian hệ thống.
3. Repo metadata/chữ ký không tương ứng hoặc proxy/cache lỗi.
4. Mirror hoặc nguồn artifact bị thay ngoài dự kiến.
5. Trust key bị cấu hình sai hoặc không đúng repository.
6. Có dấu hiệu repository/CI compromise.

**Quy trình:** giữ log và nguồn, xác minh thông báo publisher/key fingerprint, kiểm tra builder clock/mirror và review cập nhật keyring. Không bật repository unsigned hoặc bỏ qua signature.

**Kết quả đạt:** build chỉ tiếp tục sau khi trust root mới hoặc source đúng đã được xác minh, có review và test.

## 32. Thực hành D — Lockfile đổi sau dependency update

Một PR thay `package-lock.json` hoặc `go.sum` trong khi code không thay đáng kể.

**Câu hỏi điều tra:**

- Package/module nào đổi phiên bản hoặc integrity checksum?
- Registry/repository/publisher có thay không?
- Có install scripts/build hooks mới không?
- Có dependency transitive mới không?
- Có release/vulnerability advisory tương ứng?
- Có lý do nghiệp vụ và owner của thay đổi?
- Build có dùng mirror/checksum database đúng policy không?
- Hash mới có được chấp nhận do review hay tool tự ghi lại?

**Bài học:** Lockfile diff là một **đầu vào review bảo mật**, không phải noise chỉ nên auto-accept.

## 33. Thực hành E — Kiểm tra một file từ remote trong multi-stage

Yêu cầu thiết kế:

1. Chọn một URL giả lập ổn định, không dùng `latest`.
2. Lưu expected digest dưới source review.
3. Dùng fetch stage với TLS verification.
4. Fail build khi `sha256sum -c` trả lỗi.
5. Kiểm tra nội dung archive trong môi trường được phép.
6. Chỉ copy executable hoặc runtime data cần sang final.
7. Xác minh final image không chứa curl/compiler/secret file dư.
8. Tạo SBOM, scan và test final digest.
9. Ghi provenance và rollback digest.

Không cần chạy một URL thật để đạt mục tiêu bài học; có thể tạo artifact giả trong lab và kiểm tra các bước kiểm chứng.

## 34. Checklist kiểm tra trước khi phát hành

### Nguồn gốc và phiên bản

- [ ] Mọi gói/file/Git input quan trọng đều có nguồn và owner.
- [ ] Remote file có SHA-256 được phê duyệt hoặc cơ chế xác minh tương đương.
- [ ] Chữ ký số (nếu có/yêu cầu) được kiểm chứng với khóa/identity đã được phê duyệt.
- [ ] Git sources được pin commit khi cần tính tái lập; không dựa mù vào branch/tag mutable.
- [ ] Base/external images có digest và registry trust đúng policy.
- [ ] Checksums, lockfiles và repository configs được review.
- [ ] Không tự cập nhật hash khi mismatch mà chưa xác minh upstream.

### Package managers và môi trường build

- [ ] APT/RPM/APK repository signing/trust policies không bị vô hiệu hóa.
- [ ] Third-party repository keys có fingerprint và phạm vi tin cậy rõ.
- [ ] Package versions và repository snapshots được quản lý phù hợp.
- [ ] npm/pip/Go lockfile/hash verification được bật theo ecosystem và được review.
- [ ] Không dùng insecure TLS flags để bypass lỗi.
- [ ] Install/build scripts và dependencies thứ cấp được đánh giá.
- [ ] Builder runner/caches/egress được cô lập và phân quyền.
- [ ] Không để secrets trong Dockerfile args, logs, layers hoặc cache.

### Artifact và phát hành

- [ ] Archive được kiểm tra path, symlink, modes và nội dung trước unpack.
- [ ] Bước sử dụng dùng **cùng file bytes đã verify**, không tải lại URL mutable.
- [ ] Multi-stage không mang fetch tools/source/secrets dư sang final.
- [ ] Final image có SBOM và vulnerability scan gắn với digest cụ thể.
- [ ] Functional tests, TLS, DNS, runtime UID/GID, file permissions và probes PASS.
- [ ] Có provenance/signature và registry permissions theo policy.
- [ ] Deploy pin digest; có khả năng rollback.
- [ ] Khi verification fail, pipeline dừng publish và tạo incident/change evidence.
- [ ] Có kế hoạch cập nhật dependency/key/trust root và xử lý CVE dài hạn.

## 35. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “HTTPS đủ chứng minh file sạch.” | HTTPS bảo vệ transport, không thay publisher integrity/provenance. |
| “Đã tính SHA-256 thì file được xác thực.” | Phải so với expected hash đáng tin, không chỉ in observed hash. |
| “Hash lấy từ cùng server là bằng chứng độc lập.” | Server bị chiếm có thể phát hành cả file và hash mới. |
| “Chữ ký hợp lệ nghĩa là không CVE.” | Signature và vulnerability/functional testing khác nhau. |
| “Package manager đã tải thì không cần kiểm tra repository.” | Package-manager trust phụ thuộc key/repo configuration. |
| “Apt là kiểm chữ ký từng .deb giống RPM.” | APT thường xác minh signed repository metadata và package hashes qua metadata. |
| “Pin version là đủ tái lập mãi mãi.” | Repository/mirror/tag có thể thay; cần digest/snapshot/retention. |
| “npm ci đảm bảo package có publisher tin cậy.” | Lockfile/integrity ràng buộc bytes, không chứng minh chủ sở hữu package. |
| “Bỏ go.sum giúp sửa lỗi download.” | Có thể xóa bằng chứng integrity; phải điều tra mismatch. |
| “RUN curl an toàn hơn ADD URL.” | Cả hai phải xác minh source và bytes. |
| “--no-cache chắc chắn an toàn.” | Có thể kéo bytes mới chưa được phê duyệt. |
| “BuildKit secret mount bảo vệ hoàn toàn.” | Script vẫn có thể ghi token vào output/log. |
| “Không có CVE finding nghĩa artifact sạch.” | Scanner có giới hạn coverage và thông tin CVE. |
| “Multi-stage tự xác thực binary.” | Multi-stage tách tools, không xác minh publisher. |
| “Checksum mismatch chỉ là lỗi CI vặt.” | Có thể là thay đổi hợp lệ hoặc supply-chain incident, cần xác minh. |

## 36. Mẫu báo cáo nguồn tải trong Docker build

```text
DEPENDENCY-REVIEW-ID:
Workload/service:
Dockerfile path / stage / instruction:
Artifact name / purpose:
Source type: APT / RPM / APK / npm / pip / Go / Git / HTTP(S) / image
Publisher/maintainer:
Repository/index/URL/registry:
Version/ref/tag:
Pinned identity: hash / Git full commit / image digest:
Where expected identity was obtained:
Publisher trust root / key fingerprint:
Signature/provenance verification:
CI runner and network boundary:
Build secret delivery:
Observed hash and verification exit status:
Install/build scripts run:
Archive/binary inspection:
Runtime file paths / owner / mode:
SBOM/scan reference:
Final image digest:
Functional/security tests:
Update approver and expiration:
Rollback:
Disposition: APPROVED / REJECTED / INVESTIGATE
```

**Không đưa private key, access token, mật khẩu, MFA secret hoặc dữ liệu khách hàng** vào báo cáo. Nếu cần lưu raw evidence, dùng kho chứng cứ có ACL/retention theo quy trình.

## 37. Thuật ngữ cần nhớ

- **Integrity:** nội dung không bị thay đổi so với giá trị đã kỳ vọng.
- **Authenticity:** xác minh nguồn hoặc chủ thể phát hành dựa trên khóa/danh tính được tin.
- **SHA-256 digest:** giá trị hash đại diện cho bytes cụ thể.
- **Expected hash:** digest được phê duyệt dùng để so khớp, không phải hash vừa tính sau tải.
- **Detached signature:** chữ ký lưu riêng khỏi nội dung được ký.
- **Trust root:** key/certificate/identity anchor dùng để quyết định chữ ký nào được tin.
- **Repository signing:** cơ chế dùng chữ ký để xác minh metadata/package theo ecosystem.
- **Lockfile:** tập versions và metadata ràng buộc dependency resolution.
- **Mutable reference:** URL/tag/branch có thể thay nội dung dù tên giữ nguyên.
- **Git commit ID:** định danh commit trong Git object model.
- **Image digest:** định danh nội dung image artifact.
- **Build provenance:** thông tin được chứng thực về nguồn/qui trình tạo artifact.
- **SBOM:** danh mục phần mềm trong artifact theo khả năng công cụ.
- **Vulnerability scan:** phân tích lỗ hổng đã công bố trên các thành phần nhận diện.
- **Dependency confusion:** nhầm nguồn package nội bộ với package ở registry khác.
- **Typosquatting:** package tên gần giống để gây nhầm lẫn.
- **TOFU:** thiết lập tin cậy từ lần quan sát đầu tiên.
- **TOCTOU:** nguy cơ dữ liệu thay đổi giữa lúc kiểm tra và lúc sử dụng.
- **BuildKit secret mount:** cơ chế cấp secret tạm cho build step mà không nhúng cố định theo cách truyền thống.
- **Multi-stage build:** tách builder/fetcher với final runtime image.
- **Hermetic build:** build hướng tới hạn phụ thuộc đầu vào không được khai báo và network ngoài kiểm soát.
- **Fail closed:** khi kiểm tra không đạt thì dừng thay vì âm thầm tiếp tục.
- **Defense in depth:** kết hợp nhiều lớp bảo vệ, không dựa một bằng chứng duy nhất.

## 38. Tổng kết: đúng bytes, đúng nguồn, đúng quy trình, đúng artifact cuối

Trong DevSecOps Container Security, **một package tải về là một dependency và một ranh giới tin cậy**. Không có bước download nào nên được coi “an toàn” chỉ vì đi qua HTTPS, có version string hoặc đã chạy thành công.

Sáu nguyên tắc cốt lõi:

1. **Xác định nguồn và owner:** biết package, archive, Git commit hoặc image nào sẽ vào build.
2. **Pin nội dung:** dùng checksum, commit ID hoặc digest được phê duyệt; không tự tin vào `latest` hoặc tag có thể thay.
3. **Xác thực publisher:** xác minh signatures/repository metadata với key/trust root được quản trị đúng.
4. **Giới hạn builder:** dùng package managers có verification, runners cô lập, network policy, secrets ngắn hạn và multi-stage.
5. **Kiểm tra artifact thực sự dùng:** verify trước unpack/execution, không tải lại mutable URL sau verification; tạo SBOM/scan/test final digest.
6. **Fail closed và giữ bằng chứng:** mismatch phải dừng publish, được điều tra và chỉ cập nhật manifest/hash qua review.

**Thông điệp cốt lõi:** Build chỉ đáng tin khi có câu trả lời kiểm chứng được cho ba câu hỏi: **“Ta đã tải chính xác những byte nào?”, “Vì sao ta tin đây là byte được phép phát hành?” và “Artifact cuối đã được kiểm thử, quét và phân phối đúng digest chưa?”** Kết hợp những điều đó với non-root, seccomp, secrets, registry policy và runtime monitoring giúp giảm rủi ro chuỗi cung ứng từ Dockerfile đến container đang chạy.


# Tải xuống bằng định danh chính xác và xác minh checksum

## 1. Mục tiêu và nguyên tắc

Trong chuỗi build/phát hành, một lệnh tải artifact thành công chỉ cho biết client đã nhận được dữ liệu từ endpoint. Nó chưa chứng minh artifact đó đúng sản phẩm, đúng phiên bản, đúng biến thể hoặc đúng nội dung đã được phê duyệt.

Workflow đáng tin cậy cần hai bước độc lập:

1. **Chọn đúng artifact bằng định danh chính xác:** package coordinates, package ID/version, image digest hoặc đường dẫn versioned đã xác định.
2. **Xác minh nội dung sau khi tải:** tính checksum của byte nhận được rồi so với giá trị kỳ vọng lấy từ một nguồn tin cậy độc lập.

Bài này hướng dẫn tải từ Sonatype Nexus Repository bằng client hoặc HTTP/API phù hợp, xác định asset không mơ hồ, xác minh checksum và đưa quy trình vào CI/CD. Nội dung bao phủ Maven, npm, NuGet, Docker/OCI và Raw repository.

Nexus là nơi lưu trữ/phân phối artifact. Package manager hoặc HTTP client thực hiện download; checksum tool tính hash; pipeline quyết định có chấp nhận artifact hay dừng. Không giả định Nexus tự kiểm chứng mọi file tải về hoặc mọi repository format cung cấp cùng một API.

**Phạm vi:** Ví dụ dùng Nexus Repository 3 và client phổ biến. Endpoint, REST API, metadata và checksum behavior tùy version/edition/format. URL và version minh họa là giả định; thay bằng repository endpoint và phiên bản đã được tổ chức phê duyệt.

## 2. Vì sao phải dùng định danh chính xác?

Tên ngắn như latest, stable hoặc package name chưa đủ xác định duy nhất byte cần tải. Cùng một tên có thể có nhiều version, classifier, platform, architecture hoặc asset.

| Định dạng | Định danh cần xác định | Rủi ro nếu thiếu thành phần |
| --- | --- | --- |
| Maven | groupId, artifactId, version, classifier, extension, repository | Tải nhầm version hoặc JAR/POM/source/Javadoc |
| npm | package name, exact version, registry | Version range hoặc tag chọn bản khác |
| NuGet | Package ID, exact version, feed/source | Version floating hoặc nguồn ngoài dự kiến |
| Docker/OCI | Registry, repository, manifest digest | Tag mutable hoặc platform manifest khác |
| Raw | Repository và full versioned path | Path alias bị ghi đè hoặc nhầm platform |
| REST asset search | Repository, format, path/name và asset identity | Search trả nhiều kết quả hoặc trang đầu chưa đầy đủ |

### 2.1. Version range và alias

Các dạng latest, stable, 2.x hoặc version range hữu ích cho phát triển nhưng có thể resolve thành version khác ở các thời điểm khác nhau. Release pipeline nên pin version cụ thể và ghi lại version đã resolve.

```text
Maven: com.acme.payments:payment-api:2.7.1:jar
npm:   @acme/payments-client@4.3.2
NuGet: Acme.Payments.Client 4.3.2
OCI:   registry.example.org/team/payments-api@sha256:...
Raw:   raw-releases/payments-api/2.7.1/linux-amd64/payments-api.tar.gz
```

Với Maven cần classifier nếu có nhiều biến thể cùng version; OCI cần digest thay tag nếu muốn định danh bất biến. Raw cần path đầy đủ, gồm version và platform khi có nhiều bản build.

## 3. Xác định đúng repository endpoint trong Nexus

Trước khi download, xác nhận repository name/format, endpoint public, loại hosted/proxy/group, môi trường dev/release/approved, read permission, TLS trust và redirect hostname.

Endpoint giả định:

```text
https://nexus.example.org/repository/maven-releases/
https://nexus.example.org/repository/npm-all/
https://nexus.example.org/repository/nuget-all/v3/index.json
https://nexus.example.org/repository/raw-releases/
https://registry.example.org/
```

Docker connector có thể dùng hostname/port riêng; không mặc định dùng URL /repository/name như Maven hoặc Raw. Lấy endpoint từ cấu hình Nexus và tài liệu đúng version.

Nếu policy yêu cầu mọi dependency qua Nexus, cấu hình client dùng endpoint được duyệt và kiểm tra không có nguồn ngoài. Download thành công từ laptop có thể đến từ local cache, public registry hoặc mirror khác.

## 4. Định danh và tải Maven artifact

Maven artifact được định danh bằng:

```text
groupId:artifactId:version:packaging:classifier
```

Ví dụ:

```text
com.acme.payments:payment-api:2.7.1:jar
com.acme.payments:payment-api:2.7.1:pom
com.acme.payments:payment-api:2.7.1:jar:sources
```

Maven repository path chuyển groupId thành thư mục:

```text
com/acme/payments/payment-api/2.7.1/payment-api-2.7.1.jar
com/acme/payments/payment-api/2.7.1/payment-api-2.7.1.pom
```

Tên file thay đổi theo classifier/extension. Khi tải trực tiếp, phải xác định đúng path.

### 4.1. Dùng Maven dependency:get

```bash
mvn org.apache.maven.plugins:maven-dependency-plugin:3.8.1:get \
  -Dartifact=com.acme.payments:payment-api:2.7.1:jar \
  -DremoteRepositories=nexus::default::https://nexus.example.org/repository/maven-releases/
```

Pin plugin version theo toolchain. Nếu dependency đã có trong local repository, Maven có thể không request download mới; dùng local repository riêng khi cần test Nexus từ đầu.

### 4.2. Tải trực tiếp bằng HTTP

```bash
curl --fail --show-error --location \
  --output payment-api-2.7.1.jar \
  "https://nexus.example.org/repository/maven-releases/com/acme/payments/payment-api/2.7.1/payment-api-2.7.1.jar"
```

Validate groupId/artifactId/version/classifier trước khi ghép URL và encode path khi cần. Tải POM riêng nếu pipeline cần kiểm metadata; POM không thay thế nội dung JAR.

### 4.3. Snapshot và metadata

Maven SNAPSHOT có thể được ánh xạ thành timestamped snapshot qua metadata. Tọa độ 1.0-SNAPSHOT không nhất thiết trỏ cùng byte ở hai lần tải. Với release reproducible, ưu tiên release version bất biến; nếu bắt buộc dùng snapshot, ghi resolved timestamped version và checksum.

## 5. Định danh và tải npm package

npm package cần package name, exact version và registry. Với scoped package, scope là một phần định danh:

```text
@acme/payments-client@4.3.2
```

Không dùng range hoặc tag mutable trong bước release khi yêu cầu là lấy đúng byte đã duyệt.

### 5.1. Xác nhận registry và metadata

```bash
npm config get registry
npm view @acme/payments-client@4.3.2 version dist.tarball dist.integrity \
  --registry=https://nexus.example.org/repository/npm-all/
```

Lệnh view trả metadata của version cụ thể, gồm tarball URL và integrity nếu registry cung cấp. Kiểm tra tarball URL thuộc host/path được duyệt.

### 5.2. Tải tarball

```bash
npm pack @acme/payments-client@4.3.2 \
  --registry=https://nexus.example.org/repository/npm-all/
```

npm pack tạo tarball ở working directory. Ghi filename thực tế được tạo; không suy đoán tên khi package có scope.

### 5.3. dist.integrity và lockfile

Metadata npm thường dùng Subresource Integrity (SRI), phổ biến là SHA-512, trong trường dist.integrity. Giá trị có dạng:

```text
sha512-BASE64_ENCODED_DIGEST
```

Trong kiểm tra độc lập, tính SHA-512 trên byte tarball rồi Base64-encode digest và so sánh đúng định dạng. Không so chuỗi hex với SRI Base64.

Lockfile npm có thể ghi resolved URL và integrity. Dùng lockfile đã review và npm ci; vẫn kiểm URL và registry được phép.

## 6. Định danh và tải NuGet package

NuGet package được định danh bằng Package ID và exact version:

```text
Acme.Payments.Client 4.3.2
```

Ví dụ thêm package vào project:

```bash
dotnet add package Acme.Payments.Client \
  --version 4.3.2 \
  --source https://nexus.example.org/repository/nuget-all/v3/index.json
```

Đây là ví dụ PackageReference, không phải cách phù hợp cho mọi download độc lập. Với project hiện có, dùng NuGet.Config, lock file và dotnet restore theo toolchain.

### 6.1. Tải nupkg cụ thể

Có thể dùng NuGet CLI hoặc feed resource được service index công bố. Không tự đoán flat-container URL nếu Nexus endpoint/feed version không cung cấp resource tương ứng. Kiểm service index, resource URL, Package ID/version và source.

### 6.2. Package hash

NuGet có metadata/content hash trong lock file và package cache ở một số workflow. Dùng locked restore khi repository có packages.lock.json phù hợp. Hash phải so với giá trị tin cậy trong lock/release record hoặc metadata feed được xác thực; không lấy hash từ file vừa tải rồi dùng chính nó làm expected value.

## 7. Định danh Docker/OCI bằng digest

Tag Docker như 2.7.1, stable hoặc latest là nhãn có thể thay đổi. Định danh mạnh hơn cho image content là manifest hoặc image index digest.

```text
registry.example.org/team/payments-api@sha256:0123456789abcdef...
```

Tải image theo digest:

```bash
docker pull registry.example.org/team/payments-api@sha256:REPLACE_WITH_APPROVED_DIGEST
```

Thay placeholder bằng digest đầy đủ đã được release record xác nhận. Không dùng digest rút gọn hoặc tag làm expected digest.

### 7.1. Manifest digest và platform

Multi-platform image có thể gồm image index trỏ tới nhiều manifest theo OS/architecture. Digest của index có thể khác digest của manifest linux/amd64 hoặc linux/arm64. Ghi rõ loại digest được phê duyệt và platform được deploy.

Dùng công cụ registry/image inspection đã duyệt để đọc manifest digest. Không coi image ID nội bộ hoặc config digest là manifest digest.

### 7.2. Tag để tìm, digest để pin

Tag versioned hữu ích cho tra cứu; deployment reproducible nên lưu digest. Nếu tag bị retag sau release, digest đã lưu vẫn chỉ nội dung ban đầu.

## 8. Định danh Raw artifact bằng full path

Raw repository không có package resolver riêng. Định danh là repository và path đầy đủ:

```text
raw-releases/
  payments-api/
    2.7.1/
      linux-amd64/
        payments-api.tar.gz
        SHA256SUMS
```

Tải từ URL versioned:

```bash
curl --fail --show-error --location \
  --output payments-api.tar.gz \
  "https://nexus.example.org/repository/raw-releases/payments-api/2.7.1/linux-amd64/payments-api.tar.gz"
```

Không dùng latest/ hoặc stable/ cho consumer cần tái lập, trừ khi alias được promotion có audit và manifest ghi URL/version bất biến.

## 9. Xác minh checksum đúng cách

Checksum là hash tính trên byte artifact. Quy trình cần có **expected checksum đáng tin cậy** trước khi chấp nhận file.

Expected value có thể đến từ release manifest đã ký, lockfile được review, metadata integrity từ registry/feed được xác thực, release record của build có kiểm soát hoặc chữ ký/attestation đã verify.

Không dùng hash vừa tính từ file download làm expected value. Cũng không coi checksum sidecar tải cùng artifact là độc lập nếu cả hai đến từ cùng nguồn không tin cậy.

### 9.1. SHA-256 trên Linux

```bash
sha256sum payments-api.tar.gz
```

So sánh tự động:

```bash
EXPECTED_SHA256="REPLACE_WITH_APPROVED_SHA256"
ACTUAL_SHA256="$(sha256sum payments-api.tar.gz | awk '{print $1}')"
test "$ACTUAL_SHA256" = "$EXPECTED_SHA256"
```

Nếu test thất bại, job phải kết thúc với lỗi. Script thực tế cần kiểm expected value không rỗng và có đúng 64 ký tự hex.

### 9.2. SHA-256 trên PowerShell

```powershell
$Expected = "REPLACE_WITH_APPROVED_SHA256"
$Actual = (Get-FileHash .\payments-api.tar.gz -Algorithm SHA256).Hash
if ($Actual -ne $Expected) {
    throw "SHA-256 mismatch"
}
```

Expected phải lấy từ release record/lockfile đã xác thực, không chép hash từ output lần tải hiện tại.

### 9.3. SHA-512 và SRI cho npm

SRI sha512 chứa digest Base64. PowerShell/.NET runtime tương thích có thể tính:

```powershell
$Path = ".\acme-payments-client-4.3.2.tgz"
$Bytes = [System.IO.File]::ReadAllBytes($Path)
$Sha512 = [System.Security.Cryptography.SHA512]::HashData($Bytes)
$Encoded = [Convert]::ToBase64String($Sha512)
$ActualIntegrity = "sha512-" + $Encoded
if ($ActualIntegrity -ne $ExpectedIntegrity) {
    throw "npm integrity mismatch"
}
```

HashData yêu cầu .NET runtime tương thích. Với runner cũ, dùng SHA512 provider và ComputeHash. Expected integrity phải lấy từ lockfile hoặc metadata registry được tin cậy.

### 9.4. Hash không thay chữ ký

SHA-256 phát hiện byte khác expected value, nhưng không chứng minh ai tạo artifact. Kẻ tấn công có thể thay file và checksum nếu kiểm soát cùng nguồn. Khi cần xác thực nguồn phát hành:
- Verify chữ ký bằng public key/certificate được quản lý.
- Verify provenance/attestation và builder identity.
- Kiểm subject digest trong attestation khớp artifact tải về.
- Quản lý trust root và key rotation.
- Lưu kết quả verify vào release/deployment record.

## 10. Tìm asset qua Nexus REST API

Khi chưa biết URL, Nexus REST API có thể giúp tìm component/asset nếu API version hỗ trợ. Sau khi tìm, consumer vẫn cần chọn đúng asset và tải qua URL/content endpoint phù hợp.

### 10.1. Search components/assets

Nexus Repository 3 có REST API search theo version. Search có thể hỗ trợ filter repository, format, group, name, version hoặc checksum tùy API. Ví dụ đường dẫn minh họa:

```text
/service/rest/v1/search/assets?repository=maven-releases&maven.groupId=com.acme.payments&maven.artifactId=payment-api&maven.baseVersion=2.7.1
```

Tham số và filter cần xác minh trong API documentation của instance. Không dùng endpoint/tham số cũ từ blog nếu không có trong version đang chạy.

### 10.2. Pagination và kết quả mơ hồ

Search API có thể trả continuation token. Khi có token, gọi trang kế tiếp cho tới khi hết kết quả. Không giả định response đầu chứa toàn bộ asset.

Nếu nhiều kết quả cùng version, kiểm repository, component coordinates, classifier/extension hoặc path, checksum và platform. Không lấy phần tử đầu JSON một cách mù quáng. Script phải xác nhận đúng một asset match policy; zero hoặc nhiều hơn một kết quả cần dừng hoặc xử lý rõ.

### 10.3. Download URL

API response có thể cung cấp download URL hoặc asset path tùy version/format. Kiểm URL thuộc Nexus public endpoint được duyệt và áp dụng auth/redirect policy. Nếu API chỉ trả metadata, dùng documented format-specific path thay vì nối chuỗi tùy tiện.

## 11. Tự động hóa download fail-closed trong CI

Một job download an toàn nên:
1. Nhận identifier cụ thể từ release manifest/pipeline input đã review.
2. Xác minh identifier không rỗng và đúng format.
3. Chỉ truy cập repository/registry được allowlist.
4. Dùng credential read-only từ secret store.
5. Tải vào file tạm.
6. Kiểm HTTP status và kích thước.
7. Tính checksum và so expected value đã xác thực.
8. Nếu cần, verify signature/attestation.
9. Chỉ sau khi verify pass mới đổi tên/di chuyển vào thư mục sử dụng.
10. Lưu URL, identifier, hash, thời điểm và build ID; không lưu credential.

Ví dụ shell cho Raw/Maven file:

```bash
set -euo pipefail

URL="https://nexus.example.org/repository/raw-releases/payments-api/2.7.1/linux-amd64/payments-api.tar.gz"
EXPECTED_SHA256="REPLACE_WITH_APPROVED_SHA256"
TMP="./downloads/payments-api.tar.gz.part"
FINAL="./downloads/payments-api.tar.gz"

mkdir -p ./downloads
curl --fail --show-error --location --output "$TMP" "$URL"

if [ ! -s "$TMP" ]; then
  echo "Downloaded artifact is empty" >&2
  exit 1
fi

ACTUAL_SHA256="$(sha256sum "$TMP" | awk '{print $1}')"
if [ "$ACTUAL_SHA256" != "$EXPECTED_SHA256" ]; then
  echo "Checksum mismatch" >&2
  rm -f "$TMP"
  exit 1
fi

mv "$TMP" "$FINAL"
```

Trong pipeline thật, expected hash phải đến từ manifest/release record đã xác thực. Nếu mismatch, không promote/execute file; lưu bằng chứng theo incident policy rồi dừng.

### 11.1. Cache không thay thế xác minh

Maven local repository, npm cache, NuGet global packages, Docker image cache hoặc Nexus proxy cache có thể làm request không tải lại byte qua mạng. Khi cần test endpoint, dùng cache directory mới hoặc runner ephemeral. Dù dùng cache hay tải mới, production vẫn cần identifier và integrity policy.

## 12. Authentication, TLS và redirect

- Dùng HTTPS và CA trust hợp lệ từ runner.
- Dùng read-only service account cho download.
- Không nhúng password/token vào URL, source code, process output hoặc build artifact.
- Dùng credential helper/secret injection đúng client.
- Không tắt TLS verify hoặc dùng insecure registry trong production.
- Kiểm tra redirect Location; xác minh hostname đích trước khi gửi credential.
- Nếu proxy/registry token realm khác host Nexus, allowlist/trust realm theo hướng dẫn.
- Redact Authorization, cookie, token và query có secret khỏi log.

HTTP 200 không đủ nếu body là trang đăng nhập/HTML lỗi thay vì archive. Kiểm content type/kích thước phù hợp và checksum; không thực thi file trước khi verify.

## 13. Chẩn đoán sự cố

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
| --- | --- | --- |
| Download 404 | Sai repository/path/version/classifier | Kiểm identifier và asset list |
| Download 401/403 | Credential/read privilege sai | Account, token scope, repository role |
| Tải nhầm version | Dùng range/tag/metadata không pin | Exact version và resolved metadata |
| Maven tải sources thay JAR | Classifier/extension sai | Full coordinates và path |
| npm tải version khác | Tag/range hoặc registry config | Exact version, lockfile, registry |
| NuGet restore khác máy | Source/config/cache khác | NuGet.Config, lock file, SDK |
| Docker image khác dù tag giống | Tag mutable/platform khác | Manifest digest/index/platform |
| Hash mismatch | Artifact bị thay, lỗi truyền hoặc expected sai | Dừng consume, kiểm manifest/source/log |
| Checksum file cũng bị thay | Expected và artifact cùng nguồn không tin cậy | Release record/signature độc lập |
| REST search nhiều kết quả | Thiếu classifier/platform/repository filter | Thêm tiêu chí, fail on ambiguity |
| REST search thiếu kết quả | Pagination/token chưa theo hết hoặc filter sai | Continuation token và API docs |
| Curl 200 nhưng file sai | Body là HTML hoặc redirect sai | Content type, size, final URL, hash |
| Download từ cache cũ | Client/local cache | Runner mới/cache riêng và log |
| TLS/x509 error | CA/hostname/expiry | Trust store và certificate chain |
| Checksum mismatch trên một node | Proxy/CDN/storage inconsistency | Endpoint, request ID, server logs |

### 13.1. Runbook checksum mismatch

1. Dừng pipeline và ngăn artifact được promote/deploy.
2. Giữ identifier, URL, timestamp, request ID và log đã redaction.
3. Không ghi đè expected file hoặc cập nhật checksum chỉ để job xanh.
4. Tính lại hash trên file trong thư mục tạm.
5. Xác minh expected hash từ release record/manifest đã ký hoặc nguồn độc lập.
6. Tìm asset trong repository và kiểm repository/path/version/digest.
7. Kiểm redirect, proxy cache, upload history và publisher identity.
8. So với artifact từ nguồn/build độc lập nếu policy cho phép.
9. Nếu có dấu hiệu tampering, mở security incident và bảo toàn evidence.
10. Chỉ tiếp tục sau khi owner phê duyệt kết luận và artifact hợp lệ.

## 14. Tình huống thực hành

**Tình huống A.** CI tải Maven JAR version 2.7.1 nhưng build cần classifier sources.

**Đáp án:** Identifier chưa đủ classifier/extension. Xác định groupId, artifactId, version, classifier và packaging; chọn đúng asset rồi kiểm hash.

**Tình huống B.** npm dùng tag latest và hôm nay tải package khác hôm qua.

**Đáp án:** Tag là alias mutable. Pin exact version, commit lockfile, dùng npm ci và kiểm resolved URL cùng dist.integrity.

**Tình huống C.** Docker tag 2.7.1 không đổi nhưng image content đổi.

**Đáp án:** Tag có thể retag. Ghi/pull manifest digest và chỉ rõ index hay platform manifest.

**Tình huống D.** Raw artifact và SHA256SUMS cùng tải từ một path nhưng hash khác release record.

**Đáp án:** Dừng sử dụng file. Sidecar checksum cùng nguồn không thay baseline độc lập. Kiểm publisher, overwrite, upload log và manifest đã xác thực.

**Tình huống E.** REST search trả hai JAR cùng version.

**Đáp án:** Có thể khác classifier, repository hoặc asset. Không lấy kết quả đầu tiên; lọc repository, coordinates, classifier/extension và yêu cầu đúng một match.

**Tình huống F.** File HTTP 200 nhưng checksum mismatch sau redirect.

**Đáp án:** Quan sát từng redirect hop và final host. Kiểm response body, host trust, cache và URL download; không bỏ qua TLS hoặc checksum.

**Tình huống G.** Hash hiện tại khác expected trong lockfile.

**Đáp án:** Không tự cập nhật lockfile. Xác minh source, release change, lockfile review và supply-chain event; chỉ thay expected qua change/release approval.

## 15. Checklist nghiệm thu

- [ ] Identifier có đủ repository, format, package/version và biến thể.
- [ ] Không dùng latest/range/floating version cho release cần tái lập.
- [ ] Maven có groupId, artifactId, version, classifier và extension phù hợp.
- [ ] npm dùng exact version, registry được duyệt và integrity/lockfile.
- [ ] NuGet dùng exact Package ID/version và source/lockfile rõ.
- [ ] Docker/OCI pin digest, ghi rõ index hay platform manifest.
- [ ] Raw dùng full versioned path, không phụ thuộc alias mutable.
- [ ] REST search có filter cụ thể, pagination và fail khi ambiguous.
- [ ] Download dùng HTTPS, read-only credential và redirect policy an toàn.
- [ ] Expected checksum lấy từ release record/lockfile/metadata tin cậy.
- [ ] Hash algorithm/encoding được so đúng định dạng (hex hay SRI Base64).
- [ ] Checksum mismatch làm job fail; file không được promote/execute.
- [ ] Có signature/provenance verification nếu policy yêu cầu.
- [ ] Cache behavior được hiểu và không làm sai kết luận nguồn tải.
- [ ] Log ghi identifier, URL, hash, build ID nhưng không lộ secret.
- [ ] Có runbook xử lý hash mismatch và asset ambiguity.

## 16. Kết luận

Tải artifact an toàn cần xác định chính xác repository và nội dung cần lấy, sau đó xác minh byte nhận được với checksum kỳ vọng đáng tin cậy. Maven cần coordinates/classifier/extension đầy đủ; npm và NuGet cần package ID cùng exact version; Docker/OCI nên pin manifest digest; Raw cần repository và path versioned. REST search phải xử lý pagination và dừng khi có nhiều asset chưa phân biệt được.

Checksum không chứng minh nguồn gốc nếu expected value đến từ cùng nguồn không tin cậy. Kết hợp lockfile/release manifest được review, hash độc lập, chữ ký/provenance khi cần, credential read-only và TLS hợp lệ. Chỉ chuyển artifact vào bước sử dụng sau khi identifier, HTTP response, kích thước và integrity đều đạt; cách làm này giúp download trong CI/CD có thể tái lập, kiểm toán và phát hiện sai lệch sớm.


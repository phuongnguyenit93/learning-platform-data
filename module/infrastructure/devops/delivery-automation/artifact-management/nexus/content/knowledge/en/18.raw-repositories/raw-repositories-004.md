# Tải lên và tải xuống tệp bằng HTTP hoặc API được hỗ trợ

## 1. Mục tiêu

Nexus Repository có thể lưu trữ và phân phối tệp tùy ý qua Raw repository. Các ví dụ phổ biến gồm binary, installer, release bundle, tài liệu, checksum và SBOM. Raw phục vụ byte theo path; nó không tự hiểu package theo Maven, npm, NuGet hay Docker.

Bài này hướng dẫn dùng Raw hosted, upload/download qua HTTP, kiểm tra nội dung, dùng API quản lý được hỗ trợ và tự động hóa CI/CD.

**Phạm vi:** Ví dụ dùng Nexus Repository 3. Tên repository và domain là giả định. HTTP behavior, REST API, policy và khả năng repository tùy version/edition; kiểm tra tài liệu đúng bản đang triển khai.

## 2. Mô hình và path

Raw hosted là nơi pipeline hoặc publisher có quyền ghi đưa file vào Nexus. Consumer có quyền read tải file qua URL. Không mặc định Raw hỗ trợ proxy/group giống mọi format khác; xác minh repository type trong version/edition đang dùng.

Ví dụ repository:

```text
raw-releases
```

Ví dụ path:

```text
acme-cli/2.4.1/acme-cli-linux-amd64
```

URL tương ứng:

```text
https://nexus.example.org/repository/raw-releases/acme-cli/2.4.1/acme-cli-linux-amd64
```

Path là một phần của danh tính artifact. Nên dùng quy ước team/product/version/platform/filename. Release khác nhau không nên ghi cùng path nếu cần giữ lịch sử và rollback. Tránh dùng một alias mutable như latest.zip làm nguồn deploy production mà không có promotion/audit.

## 3. Cấu hình Raw hosted

Người quản trị được ủy quyền tạo Raw hosted trong UI Nexus nếu phiên bản hỗ trợ. Cần chọn tên repository, blob store, trạng thái online, deployment policy, quyền read/upload và cleanup/retention.

Deployment policy quyết định khả năng ghi vào path đã tồn tại theo behavior của sản phẩm. Không giả định policy Raw giống Maven Release/Snapshot. Với release chính thức, ưu tiên path versioned và chính sách ngăn ghi đè nếu có. Artifact tạm/dev có thể cần cập nhật nhưng phải giới hạn publisher và retention.

Không dùng Raw làm secret store. Không lưu token, password, private key, kubeconfig hoặc secret runtime trong repository.

## 4. Upload bằng HTTP PUT

Một cách phổ biến để upload vào Raw hosted là HTTP PUT tới URL có repository path. Xác minh method và endpoint theo tài liệu đúng Nexus version.

```bash
curl --fail --show-error \
  --upload-file ./acme-cli-linux-amd64 \
  "https://nexus.example.org/repository/raw-releases/acme-cli/2.4.1/acme-cli-linux-amd64"
```

Curl sử dụng PUT khi truyền file theo cách này. --fail làm request trả lỗi khi HTTP status ở nhóm lỗi; --show-error hiển thị mô tả lỗi. Tài khoản cần privilege upload vào repository.

### 4.1. Credential

Lưu credential trong secret manager hoặc masked CI variables. Tách publisher credential khỏi read-only credential; chỉ cấp quyền ghi vào repository cần thiết. Không commit .env/config có token, không in secret ra log, shell history hoặc Docker build layer. Không truyền token trong URL.

Ví dụ trong môi trường tương tác, curl có thể yêu cầu password; trong CI dùng cơ chế inject secret phù hợp và bảo vệ process/log metadata. Không dùng account admin chung cho pipeline.

### 4.2. Upload nhiều file

Một release bundle có thể gồm binary, checksum và SBOM. Upload từng file:

```bash
set -euo pipefail
BASE_URL="https://nexus.example.org/repository/raw-releases"
VERSION="2.7.1"
curl --fail --show-error --upload-file ./dist/app.tar.gz "$BASE_URL/app/$VERSION/app.tar.gz"
curl --fail --show-error --upload-file ./dist/SHA256SUMS "$BASE_URL/app/$VERSION/SHA256SUMS"
curl --fail --show-error --upload-file ./dist/sbom.spdx.json "$BASE_URL/app/$VERSION/sbom.spdx.json"
```

Raw upload nhiều file không mặc nhiên nguyên tử. Consumer có thể truy cập bundle giữa lúc pipeline chưa upload xong. Hãy upload vào path staging/version chưa công bố, tải lại và kiểm hash tất cả file, rồi mới đánh dấu release hoàn tất qua manifest hoặc promotion process được kiểm soát.

## 5. Download bằng HTTP GET

```bash
curl --fail --show-error --location \
  --output acme-cli-linux-amd64 \
  "https://nexus.example.org/repository/raw-releases/acme-cli/2.4.1/acme-cli-linux-amd64"
```

--output ghi response body ra file. --location theo redirect nếu có. Nếu redirect sang hostname khác, xác minh host đích thuộc hạ tầng tin cậy và không chuyển credential ngoài dự kiến.

HTTP 200 chỉ cho biết endpoint trả response thành công. Sau download cần kiểm file, kích thước và checksum. Có thể dùng HEAD nếu endpoint hỗ trợ metadata response:

```bash
curl --head --fail --show-error \
  "https://nexus.example.org/repository/raw-releases/acme-cli/2.4.1/acme-cli-linux-amd64"
```

HEAD không bảo đảm mọi server trả Content-Length, Last-Modified hoặc ETag. Muốn chứng minh byte, tải file và tính hash.

curl có tùy chọn resume/Range, nhưng chỉ an toàn khi file local là phần đầu của cùng nội dung. Với path mutable, local file có thể thuộc version cũ; pin version và xác minh hash sau khi resume.

## 6. Kiểm tra checksum

Linux:

```bash
sha256sum acme-cli-linux-amd64
sha256sum --check SHA256SUMS
```

Windows PowerShell:

```powershell
Get-FileHash .\acme-cli-linux-amd64 -Algorithm SHA256
```

Checksum phát hiện byte khác baseline. Nhưng nếu binary và checksum cùng lấy từ nguồn bị xâm phạm, cả hai có thể bị thay. Với release quan trọng, lấy checksum từ release record/build system tin cậy hoặc xác minh chữ ký/attestation.

Raw không tự tạo metadata package chuyên biệt. Pipeline có thể lưu manifest sidecar chứa tên, version, source commit, build ID, path và SHA-256. Đây là schema nội bộ; consumer phải tự kiểm tra, Nexus không tự xác thực các trường.

## 7. API quản lý/tra cứu và API truyền file

Nexus cung cấp REST API theo version cho một số tác vụ quản trị và tra cứu. Không giả định mọi API component upload hoạt động giống nhau cho mọi format.

| Nhu cầu | Cơ chế |
| --- | --- |
| Upload/download Raw theo path | HTTP endpoint Raw được tài liệu hướng dẫn |
| Liệt kê/tìm asset/component | REST API công bố nếu endpoint/filter hỗ trợ |
| Tạo/chỉnh repository | REST API quản trị hoặc UI được hỗ trợ |
| Kiểm tra quyền | Roles/privileges và API/UI quản trị |
| Xác minh byte | Download và tính hash độc lập |

Với API assets/components, payload, query và khả năng upload phụ thuộc format/version. Kiểm tra API documentation của instance: HTTP method, path, query, body, response schema, status code và quyền cần thiết. Nếu API list/search dùng continuation token, tiếp tục phân trang theo tài liệu.

Không sao chép payload upload Maven/NuGet sang Raw. Nếu API không hỗ trợ thao tác cần thiết, dùng HTTP Raw endpoint được tài liệu xác nhận. Không gọi endpoint nội bộ chưa công bố chỉ vì thấy UI sử dụng.

## 8. Xác minh upload bằng download

Sau upload, tải lại vào thư mục tạm:

```bash
curl --fail --show-error --location \
  --output ./verify/acme-cli-linux-amd64 \
  "https://nexus.example.org/repository/raw-releases/acme-cli/2.4.1/acme-cli-linux-amd64"
sha256sum ./verify/acme-cli-linux-amd64
```

So sánh với hash file nguồn hoặc manifest release đã duyệt. Lưu hash, size, URL, timestamp và request/build ID. Không dựa riêng vào Last-Modified hoặc ETag như chữ ký.

## 9. CI/CD publish và consume

### Publish

1. Checkout commit/tag được bảo vệ.
2. Build artifact và tạo checksum/manifest.
3. Scan/test và phê duyệt release.
4. Upload vào path versioned của Raw hosted.
5. Download lại từ Nexus.
6. So sánh hash tự động.
7. Chỉ công bố release khi tất cả file hợp lệ.

Pipeline cần kiểm exit code từng request. Retry có giới hạn; khi hash mismatch phải fail, không promote.

### Consume

Dùng URL versioned và hash đã pin. Download vào thư mục tạm, kiểm tra hash, rồi mới di chuyển vào vị trí sử dụng. Dùng credential read-only nếu repository private. Không thực thi file ngay sau download trước khi xác minh.

Ví dụ luồng:

```bash
set -euo pipefail
URL="https://nexus.example.org/repository/raw-releases/acme-cli/2.4.1/acme-cli-linux-amd64"
TMP="./download/acme-cli.tmp"
mkdir -p ./download
curl --fail --show-error --location --output "$TMP" "$URL"
sha256sum "$TMP"
# So sánh với hash từ manifest đã duyệt; mismatch phải dừng pipeline.
```

Lệnh trên minh họa vị trí bước verify; việc chỉ in hash không phải phép kiểm tra tự động. Thêm so sánh với expected hash và chỉ promote khi match.

## 10. Bảo mật HTTP và path

Dùng HTTPS với certificate chain được client tin cậy. Nếu dùng private CA, cài CA vào trust store của runner. Không dùng curl -k hoặc tắt TLS verification trong production.

Khi redirect sang host khác, xác minh host trước khi gửi credential. Tránh cơ chế chuyển credential sang host chưa tin cậy.

Pipeline nên validate path từ input đã kiểm soát, chặn .., slash/backslash bất ngờ, query/fragment và encoding gây sai đường dẫn. Chuẩn hóa product/version theo allowlist. Không cấp upload vào namespace release cho user chỉ cần read.

| Principal | Quyền phù hợp |
| --- | --- |
| Developer/consumer | Read trên repository cần thiết |
| CI publisher | Upload vào Raw hosted/path được giao |
| Release approver | Phê duyệt/promotion theo quy trình |
| Nexus administrator | Quản lý repository, policy, role |
| Anonymous | Chỉ read nếu artifact công khai |

## 11. Xử lý lỗi HTTP

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| 401 | Thiếu/sai credential hoặc token hết hạn | Credential, realm, secret injection |
| 403 | Đã xác thực nhưng thiếu privilege | Repository role, quyền read/upload |
| 404 | Sai repository/path hoặc asset chưa tồn tại | URL, encoding, path case, upload result |
| 405 | Method không được endpoint hỗ trợ | Raw upload method và repository type |
| 400 | Request/path/header không phù hợp | Method, encoding, Content-Type, server log |
| 409 hoặc lỗi overwrite | Path tồn tại hoặc policy chặn | Deployment policy, version/path |
| 413 | Proxy/gateway giới hạn body | Reverse proxy, ingress, upload limit |
| 429 | Rate limit | Backoff, quota, request rate |
| 5xx | Nexus, proxy hoặc storage lỗi | Nexus logs, blob store, gateway, disk |
| TLS/x509 | Certificate/hostname/trust store | CA, SAN, thời hạn cert, máy kết nối |
| File 0 byte/thiếu | Transfer bị ngắt hoặc xử lý response sai | Status, size, timeout, retry, checksum |
| Upload 2xx nhưng GET 404 | Path upload/download không khớp | Repository, path, slash, request log |

### 11.1. Runbook

1. Ghi URL đã redaction, method, status, timestamp và request ID.
2. Xác nhận repository online và đúng loại Raw hosted.
3. Kiểm path, encoding, case và filename.
4. Xác minh identity, role và authentication.
5. Kiểm TLS từ đúng runner/client.
6. Đối chiếu reverse proxy timeout/body-size limit.
7. Xem Nexus request log và storage health.
8. Kiểm bundle có thiếu file hay upload dở không.
9. Tải lại từ client độc lập và kiểm hash.
10. Lưu incident record, điều chỉnh retry/policy có kiểm soát.

Retry phù hợp lỗi transient như timeout/một số 5xx với backoff và giới hạn. Không retry vô hạn 401/403/404 hoặc path sai. PUT có semantics idempotent theo phương thức, nhưng behavior còn phụ thuộc endpoint và policy; sau retry vẫn kiểm response và hash.

## 12. Retention, backup và vòng đời

Raw repository có thể chứa file với vòng đời khác nhau:
- Release chính thức: giữ theo rollback/audit.
- Dev/temporary build: thời hạn ngắn, có owner.
- Tài liệu/SBOM: theo compliance.
- Installer/tooling: giữ version còn được hỗ trợ.
- Artifact staging: cleanup sau kiểm thử.

Không xóa release chỉ dựa trên age nếu nó còn được deployment hoặc khách hàng sử dụng. Ghi path/hash vào deployment record để xác định artifact còn tham chiếu.

Backup cần gồm database/metadata, blob store và cấu hình liên quan theo quy trình nhất quán của Nexus. Sau restore, kiểm path, GET file, checksum, quyền và workflow CI. Không sửa trực tiếp blob/database để di chuyển Raw asset.

## 13. Tình huống thực hành

**Tình huống A.** CI upload trả 2xx nhưng consumer GET nhận 404.

**Đáp án:** So repository, path, encoding, tên file và base URL; kiểm request log, trạng thái upload và quyền read.

**Tình huống B.** Developer tải được file nhưng runner mới nhận 401.

**Đáp án:** Laptop có thể dùng credential helper/user config. CI cần secret injection và role read; không copy password developer vào source.

**Tình huống C.** Download HTTP 200 nhưng checksum khác manifest.

**Đáp án:** Dừng sử dụng artifact. Kiểm path/version mutable, baseline hash, publisher, upload history và redirect. Lưu log/file phục vụ điều tra; không bỏ qua checksum.

**Tình huống D.** Binary upload thành công nhưng SBOM upload lỗi.

**Đáp án:** Chưa đánh dấu release hoàn tất. Retry file lỗi, verify tất cả file bắt buộc và chỉ công bố status khi bundle nhất quán.

**Tình huống E.** Upload file lớn thất bại với 413.

**Đáp án:** Kiểm body-size limit tại reverse proxy/ingress/gateway và cấu hình Nexus liên quan.

**Tình huống F.** Hai pipeline cùng upload path latest/agent.zip.

**Đáp án:** Có race và kết quả phụ thuộc thứ tự ghi/policy. Dùng path versioned/build-specific; alias latest phải cập nhật qua promotion tuần tự có audit.

**Tình huống G.** API upload ví dụ Maven không hoạt động cho Raw.

**Đáp án:** API payload/hỗ trợ phụ thuộc format. Kiểm API documentation đúng version; dùng HTTP Raw endpoint được hỗ trợ hoặc API Raw cụ thể nếu tài liệu xác nhận.

## 14. Checklist nghiệm thu

- [ ] Raw hosted đúng tên, online và có blob store được phê duyệt.
- [ ] Path theo quy ước team/product/version/platform, không va chạm.
- [ ] HTTP upload method/endpoint được xác minh theo Nexus version.
- [ ] Download dùng đúng repository path và HTTPS.
- [ ] Read/publish/admin credential tách biệt và cấp tối thiểu.
- [ ] Không có token/password trong URL, Git, shell history hoặc CI logs.
- [ ] Reverse proxy, TLS, redirect, timeout và upload size đã kiểm tra.
- [ ] Bundle có bước verify trước khi công bố release.
- [ ] Download trên máy sạch và so checksum với baseline tin cậy.
- [ ] REST API đúng endpoint/schema được công bố cho version/format.
- [ ] Phân biệt API quản lý/tra cứu với HTTP endpoint truyền byte.
- [ ] Không giả định Raw có proxy/group hoặc policy như format khác.
- [ ] Retry có giới hạn và phân biệt lỗi transient với 4xx.
- [ ] Retention, backup/restore và audit có owner.
- [ ] Có runbook 401/403/404/405/409/413/5xx, TLS và checksum mismatch.

## 15. Kết luận

Raw repository cung cấp cách lưu và phân phối file theo path. Trong workflow phổ biến, pipeline upload vào **Raw hosted** qua HTTP method được Nexus version hỗ trợ, consumer download qua HTTPS GET, còn REST API dùng cho tác vụ quản lý/tra cứu mà tài liệu xác nhận.

Truyền file thành công chưa đủ chứng minh release đúng. Dùng path versioned, tách quyền read/upload, bảo vệ TLS và credential, kiểm status/size, tải lại và đối chiếu checksum với baseline đáng tin; chỉ công bố bundle khi mọi thành phần đã sẵn sàng. Cách làm này giúp Raw artifact có thể truy vết, tái lập và vận hành an toàn trong CI/CD.


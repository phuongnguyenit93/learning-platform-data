# Tạo Raw hosted, proxy hoặc group theo nhu cầu

> **Chương:** Kho Raw  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS

Bài học hướng dẫn lựa chọn, tạo và vận hành Raw hosted, proxy, group trong Sonatype Nexus Repository; upload/download bằng HTTP, phân phối tài liệu, binary, static site, quyền, cache, Content-Disposition, integrity, CI/CD và xử lý sự cố.

## 1. Raw repository là gì?

Raw là format tổng quát để lưu và phục vụ file qua HTTP(S). Use case gồm PDF, DOCX, ZIP/TAR.GZ, tool, agent, SDK, binary, firmware, installer, script, static website, release notes, checksum, chữ ký và manifest.

| Đặc điểm | Raw | Maven/npm |
|---|---|---|
| Đơn vị quản lý | Từng file riêng | Component/package có metadata |
| Version | Do path/tên file quy ước | Coordinates/name và version |
| Dependency | Không tự hiểu | Format/client có thể hiểu |
| Publish | HTTP PUT hoặc upload file | Giao thức riêng |
| Search | Chủ yếu theo path/tên file | Metadata trích xuất |

Sonatype xác định **mỗi Raw file là một component riêng, không có grouping hoặc metadata association**. Nếu upload release.zip, release.sha256 và release.sig, Nexus xem đó là ba file riêng; pipeline cần liên kết qua path, manifest, checksum và release record. [Component Definitions](https://help.sonatype.com/en/nexus-repository-component-definitions.html)

## 2. Chọn hosted, proxy hoặc group

### Hosted

Dùng Raw hosted cho tài liệu nội bộ, binary/tool, static site, release archive, firmware, checksum, chữ ký và manifest do tổ chức phát hành.

Ví dụ path logic:

```text
raw-releases/
└── billing-agent/
    ├── 1.4.2/
    │   ├── billing-agent-linux-amd64.tar.gz
    │   ├── billing-agent-linux-amd64.tar.gz.sha256
    │   └── billing-agent-linux-amd64.tar.gz.sig
    └── 1.4.1/
```

Đây là quy ước path; Nexus không tạo package/version logic từ thư mục.

### Proxy

Raw proxy phục vụ nội dung tĩnh từ remote HTTP(S), như static website, Maven site trên web server hoặc directory tree chứa archive. Khi client GET một path, Nexus kiểm tra cache; nếu chưa có hoặc cache cần revalidate, Nexus truy xuất remote.

Proxy không sửa HTML và không rewrite URL. Link absolute trong HTML có thể khiến browser gọi host gốc, bypass Nexus. Kiểm tra URL và assets trước khi dùng Raw proxy làm mirror website. [Raw Repositories](https://help.sonatype.com/en/raw-repositories.html)

### Group

Ví dụ:

```text
raw-public (group)
  1. raw-releases (hosted)
  2. raw-docs (hosted)
  3. vendor-downloads (proxy)
```

Group cho consumer một URL. Raw group **không có logic giải quyết conflict theo package/version**: Nexus tìm member theo thứ tự và trả content đầu tiên khớp. Path trùng giữa hosted và proxy có thể khiến đổi member order làm thay đổi bytes consumer nhận. Upload cần target hosted member cụ thể. [Raw Repositories](https://help.sonatype.com/en/raw-repositories.html)

| Nhu cầu | Loại |
|---|---|
| CI upload binary do công ty build | Hosted |
| Publish tài liệu/static docs | Hosted |
| Cache archive từ web server | Proxy |
| Mirror directory tĩnh | Proxy |
| Một URL đọc nhiều kho file | Group |
| Upload file | Hosted |

## 3. Thiết kế repository và path

Tên gợi ý: raw-releases, raw-docs, raw-internal-tools, vendor-downloads-proxy, raw-public. Tránh tên mơ hồ như raw1/files/test trong production.

Raw không hiểu groupId/artifactId/version. Path là hợp đồng tra cứu; nên nhất quán:

```text
/<team>/<project>/<version>/<filename>
/<team>/<project>/<version>/<os>-<arch>/<filename>
/docs/<product>/<release>/<filename>
/tools/<tool>/<version>/<platform>/<filename>
```

Nguyên tắc:
- Version release không tái sử dụng cho nội dung khác.
- Filename ổn định; duy trì lowercase.
- Encode ký tự đặc biệt đúng URL semantics.
- Tách candidate/staging/releases bằng repository hoặc namespace.
- Không đặt secret/token trong tên file hoặc query string.
- Không dùng timestamp làm bằng chứng integrity.

Static site nên giữ relative path để link tương đối hoạt động:

```text
site/
├── index.html
├── getting-started/index.html
├── assets/app.css
├── assets/app.js
└── images/architecture.png
```

Nếu HTML dùng absolute URL tới host public, browser sẽ gọi host đó thay vì Nexus. Dùng relative URL hoặc rewrite base path ở bước build/reverse proxy; kiểm tra trang gốc, trang con, CSS, JS, font và ảnh.

## 4. Tạo Raw hosted qua UI

**Nexus One UI**
1. Đăng nhập bằng tài khoản quản trị repository.
2. Mở **Settings → Repositories**.
3. Chọn **Create Repository**.
4. Chọn Format **raw**, Type **Hosted**.
5. Đặt Name, ví dụ raw-releases.
6. Chọn Blob Store có capacity, backup và lifecycle phù hợp.
7. Kiểm tra Strict Content Type Validation, Deployment Policy và Content-Disposition.
8. Bật Online, tạo repository.
9. Mở lại details và xác minh URL, type, blob store, state.

**Classic UI**
1. Mở **Settings → Repository → Repositories**.
2. Chọn **Create repository**.
3. Chọn recipe **raw (hosted)**.
4. Nhập tên, chọn blob store.
5. Kiểm tra raw content settings, write policy, Content-Disposition.
6. Tạo repository và xác minh.

Quyền quản trị tạo repository thường cần nx-repository-admin-*-*-add và nx-repository-admin-*-*-read. [Creating Repositories](https://help.sonatype.com/en/creating-repositories.html)

| Setting | Ý nghĩa | Khuyến nghị |
|---|---|---|
| Online | Repository phục vụ request | Bật sau cấu hình |
| Blob Store | Nơi lưu bytes | Backend có capacity/backup |
| Strict Content Type Validation | Kiểm tra content type | Chọn theo client và thử file thật |
| Deployment/Write Policy | Kiểm soát ghi đè | Ngăn overwrite release nếu policy hỗ trợ |
| Content-Disposition | Browser hiển thị hay tải file | Chọn theo nội dung |
| Cleanup | Retention/xóa file | Chốt rollback trước khi áp dụng |

Raw không có metadata version package để bảo vệ release. Dùng path versioned và policy hạn chế overwrite.

## 5. Upload file bằng HTTP PUT

URL repository:

```text
https://nexus.example.internal/repository/raw-releases/<path>/<filename>
```

Ví dụ:

```bash
curl --fail --show-error --silent \
  --user "$NEXUS_RAW_USER:$NEXUS_RAW_TOKEN" \
  --upload-file ./operations.pdf \
  "https://nexus.example.internal/repository/raw-docs/operations/2026.11/operations.pdf"
```

HTTP PUT tạo nội dung tại path đích trong hosted Raw. Sonatype minh họa curl upload-file và GET cùng URL sau upload. [Raw Repositories](https://help.sonatype.com/en/raw-repositories.html)

Chỉ dùng HTTPS; inject credential từ secret store; kiểm tra quyền write, HTTP status và response body; dùng unique path/version; không upload vào group/proxy; không ghi file trực tiếp vào filesystem blob store.

### Upload website nhiều file

PUT từng file và giữ relative path. Script upload cần chọn build output đã review, URL encode path, fail pipeline nếu PUT lỗi, tạo manifest/checksum và không xóa version cũ trước khi bản mới được xác minh. Raw không cung cấp transaction atomic cho nhiều HTTP PUT; upload vào path versioned, verify tất cả file rồi chuyển routing/pointer.

### Xác minh readback

```bash
curl --fail --show-error --silent \
  --user "$NEXUS_RAW_READ_USER:$NEXUS_RAW_READ_TOKEN" \
  -o ./operations.downloaded.pdf \
  "https://nexus.example.internal/repository/raw-docs/operations/2026.11/operations.pdf"

sha256sum operations.pdf operations.downloaded.pdf
```

Có thể dùng PowerShell Get-FileHash với SHA256. Hash phải khớp; HTTP status 201/204/200 tùy hành vi không thay thế kiểm tra GET.

## 6. Raw proxy: remote URL và cache

Tạo proxy:
1. Mở Create Repository.
2. Chọn Format raw, Type Proxy.
3. Đặt tên node-dist-proxy.
4. Điền Remote Storage URL, ví dụ https://nodejs.org/dist/.
5. Cấu hình HTTP/network authentication nếu upstream yêu cầu.
6. Chọn blob store, Online và cache fields.
7. Tạo repository, kiểm tra remote status.

Ví dụ tải archive:

```bash
curl --fail --show-error --silent \
  "https://nexus.example.internal/repository/node-dist-proxy/v22.11.0/node-v22.11.0-linux-x64.tar.xz" \
  -o node-v22.11.0-linux-x64.tar.xz
```

Proxy fields có thể gồm:
- **Maximum Component Age:** thời gian file cache được coi là mới trước khi kiểm tra remote.
- **Maximum Metadata Age:** tuổi metadata trước khi kiểm tra lại, nếu recipe có metadata.
- **Negative Cache:** lưu kết quả Not Found trong TTL.

Raw là file-oriented, không có package metadata như Maven. Không gán semantics maven-metadata.xml/npm packument vào Raw. Kiểm tra fields thực tế trên Raw proxy recipe và Nexus version.

Khi proxy trả 404:
1. Xác minh URL/path tồn tại trực tiếp upstream.
2. Kiểm tra Remote Storage URL và path mapping.
3. Kiểm tra Online, DNS, TLS và egress.
4. Kiểm tra Not Found Cache/TTL.
5. Nếu stale, invalidate đúng proxy rồi GET lại.
6. Ghi status và timestamp trước/sau.

Sonatype nêu Repository Firewall coverage cho Raw proxy giới hạn ở open-source components thuộc catalog và registry được hỗ trợ. Raw không phải malware scanner tổng quát cho PDF, firmware, executable hoặc file tùy ý; dùng hệ thống scan riêng. [Raw Repositories](https://help.sonatype.com/en/raw-repositories.html)

## 7. Raw group và Content-Disposition

### Member order

Tạo group bằng Format raw, Type Group; chọn member theo thứ tự rồi xác minh URL/Online. Ví dụ raw-releases có /tools/agent/latest.zip (bản nội bộ), vendor-proxy cũng có cùng path. Nếu hosted đứng trước, group trả nội dung ở hosted; đổi thứ tự có thể đổi bytes mà URL không đổi.

Ưu tiên hosted nội bộ; tránh path trùng; dùng namespace /internal/ và /vendor/; test collision trong lab; audit mọi thay đổi member order. Privilege trên group áp dụng cho transitive members khi request qua group URL; direct member URL cần privilege riêng. [Repository Types](https://help.sonatype.com/en/repository-types.html)

### Inline hay Attachment?

Raw hỗ trợ Content-Disposition để browser hiển thị file inline hoặc tải như attachment.

| Giá trị | Hành vi | Use case |
|---|---|---|
| Attachment | Browser tải file | ZIP, binary, installer, release archive |
| Inline | Browser cố render | HTML, ảnh, PDF viewer, static docs |

Sonatype mặc định **Attachment** cho Raw repository mới; có thể đổi sang **Inline** trong cấu hình Raw. Binary/executable thường nên Attachment; static website cần Inline. Header không bảo đảm MIME/CSP/security. Không render inline nội dung không tin cậy khi chưa đánh giá XSS/content sniffing. [Raw Repositories](https://help.sonatype.com/en/raw-repositories.html)

Kiểm tra header:

```bash
curl -sSI "https://nexus.example.internal/repository/raw-docs/index.html"
```

## 8. Upload UI, HTTP và REST API

Nexus UI upload:
1. Vào Browse/Upload.
2. Chọn Raw hosted.
3. Chọn một hoặc nhiều file.
4. Cung cấp path theo form.
5. Upload và kiểm tra kết quả.

UI upload thường cần nx-component-upload và nx-repository-view-raw-<repository>-edit; để xem kết quả cần browse/read. UI upload chỉ vào hosted; Raw không giới hạn extension. [Uploading Components](https://help.sonatype.com/en/uploading-components.html)

API quản trị Raw repository:

```http
POST /service/rest/v1/repositories/raw/hosted
GET  /service/rest/v1/repositories/raw/hosted/{repositoryName}
PUT  /service/rest/v1/repositories/raw/hosted/{repositoryName}
POST /service/rest/v1/repositories/raw/proxy
GET  /service/rest/v1/repositories/raw/proxy/{repositoryName}
PUT  /service/rest/v1/repositories/raw/proxy/{repositoryName}
POST /service/rest/v1/repositories/raw/group
GET  /service/rest/v1/repositories/raw/group/{repositoryName}
PUT  /service/rest/v1/repositories/raw/group/{repositoryName}
```

Đây là API **quản trị cấu hình repository**, không phải endpoint upload file. Upload content dùng repository URL/HTTP PUT hoặc UI. Schema phụ thuộc version; đọc API Reference/Swagger. [API Reference](https://help.sonatype.com/en/api-reference.html)

## 9. Phân quyền và Content Selectors

| Vai trò | Đích | Quyền |
|---|---|---|
| Publisher CI | Raw hosted cụ thể | add/edit cần thiết |
| Consumer | Raw group/hosted được duyệt | browse/read |
| Proxy reader | Raw proxy qua endpoint chọn | browse/read |
| Repository admin | Repository administration | add/edit/delete repo theo nhiệm vụ |

Privilege thường theo dạng nx-repository-view-raw-<repo>-read, browse, add, edit, delete. Upload Components UI còn cần nx-component-upload; HTTP PUT authorization phụ thuộc quyền ghi và auth realm. Xác nhận trong Security → Roles/Privileges.

Raw hỗ trợ Content Selectors mức **basic**, lọc theo format/path. Ví dụ:

```text
format == "raw" and path =^ "/engineering/"
```

Content Selector gắn vào custom privilege, rồi role/group/user. Raw selector không có metadata package như Maven groupId/version. Test selector với PUT/GET/DELETE trước khi dùng làm ranh giới bảo mật. [Content Selectors](https://help.sonatype.com/en/content-selectors.html)

## 10. CI/CD, integrity và retention

Pipeline:
1. Checkout commit cố định.
2. Build binary/site trong workspace sạch.
3. Chạy unit/integration/security tests.
4. Tạo SHA-256 checksum và signature nếu policy yêu cầu.
5. Upload vào path versioned trên Raw hosted.
6. GET readback bằng consumer credentials hoặc group.
7. So SHA-256 và file list.
8. Tạo release manifest gồm commit, build ID, path, size, hash, approval.
9. Sau approval, cập nhật pointer/alias nếu dùng stable/current; không thay nội dung versioned path.
10. Giữ bản cũ theo rollback policy.

Ví dụ upload:

```bash
set -euo pipefail
FILE="dist/billing-agent-linux-amd64.tar.gz"
BASE_URL="https://nexus.example.internal/repository/raw-releases"
REMOTE_PATH="engineering/billing-agent/1.4.2/linux-amd64"

sha256sum "$FILE" > "$FILE.sha256"

curl --fail --silent --show-error \
  --user "$NEXUS_RAW_USER:$NEXUS_RAW_TOKEN" \
  --upload-file "$FILE" \
  "$BASE_URL/$REMOTE_PATH/billing-agent-linux-amd64.tar.gz"

curl --fail --silent --show-error \
  --user "$NEXUS_RAW_USER:$NEXUS_RAW_TOKEN" \
  --upload-file "$FILE.sha256" \
  "$BASE_URL/$REMOTE_PATH/billing-agent-linux-amd64.tar.gz.sha256"
```

User/token lấy từ secret store, không hardcode. Log URL/path/status, không credential.

Readback:

```bash
curl --fail --silent --show-error \
  --user "$NEXUS_RAW_READ_USER:$NEXUS_RAW_READ_TOKEN" \
  -o downloaded.tar.gz \
  "https://nexus.example.internal/repository/raw-public/engineering/billing-agent/1.4.2/linux-amd64/billing-agent-linux-amd64.tar.gz"

sha256sum "$FILE" downloaded.tar.gz
```

Raw không tự hiểu version/dependency/provenance. Mỗi release nên có path bất biến, checksum, signature nếu cần, manifest liệt kê file/size/hash/source commit/build ID và backup/restore phù hợp. Manifest do pipeline quản lý; Nexus không tự kiểm tra hash mọi file.

Cleanup cần thận trọng: Raw mỗi file là component riêng; xóa một phần release có thể làm manifest trỏ tới file không tồn tại. Preview, kiểm tra path/version và rollback trước cleanup. Dung lượng vật lý có thể chỉ giảm sau compact/GC tùy backend/version.

## 11. Xử lý sự cố

| Triệu chứng | Nguyên nhân | Kiểm tra |
|---|---|---|
| PUT 401 | Credential/token hoặc realm sai | Account, realm, HTTPS |
| PUT 403 | Thiếu write/edit hoặc selector không match | Privilege hosted và path |
| PUT 404 | Sai repo/path hoặc offline | Details và URL |
| PUT ghi đè file | Write policy cho phép redeploy | Versioned path, publisher role |
| GET 404 sau upload | Sai repo/path hoặc group member | GET direct hosted rồi group |
| Group trả file sai | Path trùng/member order | Kiểm tra từng member |
| Proxy 404 | Upstream path sai, file không tồn tại, negative cache | GET upstream, remote URL, TTL |
| Proxy 502/503 | DNS/TLS/network/upstream timeout | Remote status, egress, logs |
| HTML mở nhưng CSS/JS lỗi | Absolute URL bypass hoặc relative path sai | Inspect HTML/network, base path |
| Browser tải thay vì hiển thị | Content-Disposition Attachment | Header và Inline nếu phù hợp |
| File inline không an toàn | Nội dung active/untrusted hoặc MIME sai | Attachment, scan, tách repo |
| Hash readback khác | Upload sai, download lỗi hoặc shadow | Direct hosted, size, hash, order |
| Disk không giảm sau cleanup | Blob soft-delete chưa compact | Task/blob store |
| Site cập nhật nửa cũ nửa mới | Nhiều PUT không atomic/cache | Version path rồi switch routing |

Chẩn đoán theo thứ tự: repository/type → path → account/privilege → direct hosted/proxy → group order → HTTP response/header → hash/log → upstream/cache. Không xóa repository hoặc tắt auth để chữa lỗi path.

## 12. Lab: dựng ba Raw repository

**Hosted binary:** tạo raw-lab-hosted; PUT hello.txt/checksum vào path versioned; GET bằng reader; so hash; thử PUT lại để quan sát write policy.

**Proxy archive:** tạo raw-lab-proxy trỏ directory/archive upstream; GET file, so status/size/hash; GET lần nữa để xem cache; request file không tồn tại; invalidate đúng proxy lab rồi so kết quả.

**Group collision:** tạo hai hosted; upload collision.txt với nội dung A/B; tạo group A trước B; GET qua group; đổi order trong lab và quan sát bytes thay đổi.

**Static site:** upload site giữ relative path; chọn Inline; kiểm tra CSS/ảnh; thử absolute URL; ghi headers và base path.

## 13. Câu hỏi tự kiểm tra

1. Raw repository xem một file là component thế nào?
2. Vì sao Raw không thay Maven/npm cho package cần dependency metadata?
3. Hosted, proxy và group khác nhau ở luồng dữ liệu nào?
4. Raw proxy phù hợp mirror loại nội dung nào?
5. Vì sao Raw proxy không rewrite absolute URL trong HTML?
6. Raw group xử lý path trùng theo quy tắc nào?
7. Vì sao upload vào group không phải workflow publish mặc định?
8. HTTP PUT dùng URL cấu trúc nào?
9. Cần privilege nào cho Upload Components UI và đọc kết quả?
10. Inline khác Attachment ở hành vi browser thế nào?
11. Khi nào tách Raw docs khỏi Raw binary releases?
12. Raw Content Selector hỗ trợ mức metadata nào?
13. Vì sao checksum file riêng không tự được Nexus liên kết với binary?
14. Làm sao deploy static site tránh trạng thái nửa cũ nửa mới?
15. Vì sao versioned path an toàn hơn ghi đè latest.zip?
16. File GET qua group hash khác direct hosted: kiểm tra gì?
17. Cleanup Raw release có thể làm manifest thiếu file thế nào?
18. Release manifest nên lưu trường nào để audit/rollback?

## 14. Tài liệu chính thức

1. [Sonatype — Raw Repositories](https://help.sonatype.com/en/raw-repositories.html) — hosted/proxy/group, proxy không rewrite URL, Content-Disposition và HTTP PUT.
2. [Sonatype — Uploading Components](https://help.sonatype.com/en/uploading-components.html) — nx-component-upload, edit privilege và Raw upload.
3. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html) — hosted/proxy/group, cache, member order và group permissions.
4. [Sonatype — Creating Repositories](https://help.sonatype.com/en/creating-repositories.html) — tạo repository qua Nexus One UI.
5. [Sonatype — Content Selectors](https://help.sonatype.com/en/content-selectors.html) — path selector, Raw basic support và privilege mapping.
6. [Sonatype — API Reference](https://help.sonatype.com/en/api-reference.html) — REST API create/get/update Raw hosted, proxy, group.
7. [Sonatype — Component Definitions](https://help.sonatype.com/en/nexus-repository-component-definitions.html) — mỗi Raw file là một component riêng.

> **Tiêu chí hoàn thành:** chọn đúng Raw hosted/proxy/group; publish/download file qua path có quy ước; xác minh HTTP response và SHA-256; hiểu member order, proxy cache, Content-Disposition và URL semantics; role/selector đúng; CI/CD có versioned path, integrity, retention và rollback.

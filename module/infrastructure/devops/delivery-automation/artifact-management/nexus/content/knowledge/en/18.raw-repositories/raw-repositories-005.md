# Lưu gói ZIP, tài liệu và tệp kiểm chứng đi kèm

## Mục tiêu bài học

Không phải mọi artifact đều thuộc một package format có metadata và quy tắc dependency riêng. Bộ cài offline, gói cấu hình, tài liệu phát hành, SBOM, chữ ký số, checksum hay bản ZIP bàn giao có thể cần được lưu trữ tập trung và tải xuống bằng HTTP. **Raw repository** của Sonatype Nexus Repository phù hợp với những nội dung tĩnh như vậy: Nexus lưu và cung cấp file theo đường dẫn do tổ chức thiết kế.

Bài thuộc chương **Kho Raw** trong module vận hành Nexus Repository để quản lý, phân phối và kiểm soát artifact trong build/release. Mục tiêu là thiết kế kho Raw có cấu trúc, có quyền truy cập và có bằng chứng toàn vẹn.

Sau bài học, bạn có thể:

- Phân biệt Raw hosted, proxy và group; chọn loại phù hợp với từng luồng.
- Thiết kế path lưu ZIP, tài liệu, manifest, checksum, chữ ký và SBOM theo version/build.
- Tạo Raw hosted repository và upload file bằng HTTP PUT theo repository path.
- Phân biệt upload endpoint với URL tải xuống; xử lý xác thực, Content-Type và Content-Disposition.
- Xuất bản website/tài liệu tĩnh bằng nhiều request và xác minh không bỏ sót asset.
- Tải lại bằng tài khoản read-only và kiểm tra SHA-256, manifest, chữ ký.
- Thiết kế immutable release, redeploy policy, retention, cleanup, backup và restore.
- Chẩn đoán 401/403/404/409, path sai, upload dở dang, group conflict và file không hiển thị.
- Đưa publish/read-back và kiểm chứng tính toàn vẹn vào CI/CD.

> **Phạm vi:** Sonatype Nexus Repository 3.x, định dạng Raw. Tên repository, hostname, ZIP và path trong bài là ví dụ. Field giao diện có thể khác theo phiên bản. Raw lưu nội dung tĩnh theo path; nó không cung cấp dependency resolution như Maven/npm và không phải dịch vụ scanning malware tổng quát cho file tùy ý. Hãy kiểm tra quyền, retention, backup và policy tại instance thực tế.

## 1. Raw repository phù hợp với loại nội dung nào?

Raw phù hợp khi file cần được lưu và phân phối nhưng không cần package manager chuyên dụng để giải quyết version/dependency.

| Loại artifact | Ví dụ | Nội dung kiểm chứng đi kèm |
|---|---|---|
| Gói ZIP phát hành | agent-linux-amd64-2.7.1.zip | SHA-256, manifest, signature |
| Bộ cài offline | platform-installer-5.4.0.zip | README, SBOM, checksum |
| Tài liệu | runbook-2026.11.pdf | Version, owner, review date |
| Website tĩnh | HTML, CSS, JS, images | Hash manifest, link checks |
| File cấu hình mẫu | nginx-baseline-1.9.0.tar.gz | Schema, README, approval |
| Bằng chứng phát hành | build-manifest.json, provenance | Commit, build ID |

**Không dùng Raw thay cho package format có hỗ trợ riêng.** Nếu Maven, npm, PyPI, NuGet, Cargo hoặc Docker cần metadata/version/dependency semantics thì dùng repository format tương ứng. Raw dành cho binary/tài liệu tĩnh mà consumer có thể tải bằng URL/HTTP.

### 1.1. Một file ZIP nên đi cùng những gì?

~~~text
releases/
└── billing-agent/
    └── 2.7.1/
        ├── billing-agent-linux-amd64-2.7.1.zip
        ├── SHA256SUMS
        ├── SHA256SUMS.sig
        ├── manifest.json
        ├── sbom.cdx.json
        ├── provenance.intoto.jsonl
        ├── README.md
        └── release-notes.pdf
~~~

- **ZIP**: nội dung cần tải/cài.
- **SHA256SUMS**: phát hiện file thay đổi hoặc tải sai.
- **SHA256SUMS.sig**: xác minh checksum được ký bởi key có owner.
- **manifest.json**: mô tả file, version, platform, commit và build.
- **SBOM/provenance**: mô tả thành phần và liên hệ artifact với source/build.
- **README/release notes**: hướng dẫn và thông tin thay đổi.

Checksum không tự chứng minh nguồn gốc nếu attacker có thể thay cả ZIP lẫn checksum. Với release quan trọng, ký checksum/manifest; bảo vệ private signing key ngoài Nexus; consumer xác minh bằng public key lấy từ trust store độc lập.

## 2. Hosted, proxy và group cho Raw

Nexus Raw hỗ trợ ba mô hình:

| Loại | Vai trò | Ví dụ |
|---|---|---|
| **Hosted** | Lưu file do CI/team upload | Release ZIP, tài liệu đã duyệt, evidence |
| **Proxy** | Proxy nội dung tĩnh từ remote URL | Cache tài liệu/binary từ upstream |
| **Group** | Tổng hợp nhiều Raw member | Một URL đọc chung |

~~~mermaid
flowchart LR
    Producer["Release CI / Docs CI"] -->|"HTTP PUT"| Hosted["raw-releases (hosted)"]
    Hosted --> Group["raw-downloads (group)"]
    Proxy["vendor-docs-proxy (proxy)"] -->|"Remote HTTP"| Vendor["Vendor static files"]
    Proxy --> Group
    Consumer["Developer / deploy job"] -->|"HTTP GET"| Group
~~~

### 2.1. Hosted là đích publish thông thường

Dùng Raw hosted khi tổ chức sở hữu artifact và muốn kiểm soát ai upload/thay thế/xóa file; path chứa sản phẩm, version, platform và build ID; deployment policy; Blob Store; retention và quy trình approval.

Ví dụ: raw-staging cho file build chưa promote, raw-releases cho ZIP qua release gate, raw-docs cho tài liệu nội bộ.

### 2.2. Proxy để đọc nội dung remote

Raw proxy trỏ tới remote repository/static HTTP origin. Nexus có thể cache file theo hành vi proxy. Trước khi dùng cần xác minh remote URL, cấu trúc URL, authentication, TLS, redirect, cache headers, network policy và cách xác minh checksum/signature từ nguồn.

Proxy cache không biến nguồn không tin cậy thành nguồn đã được kiểm duyệt. Không dùng Raw proxy để bỏ qua kiểm soát package/security của format chuyên dụng.

### 2.3. Group có thứ tự member và không giải quyết conflict

Raw group có thể tổng hợp nhiều Raw repositories. Tuy nhiên **Raw format không có logic giải quyết xung đột nội dung giữa member**. Nexus xét member theo thứ tự cấu hình và trả về nội dung đầu tiên khớp request. (Sonatype: https://help.sonatype.com/en/raw-repositories.html)

Nếu hai member cùng có path product/latest/README.pdf nhưng nội dung khác, client không nên dựa vào group để tự chọn “bản mới nhất” hay “bản đúng”; thứ tự member quyết định file được trả.

Tránh collision bằng namespace rõ (internal/, vendor-a/, vendor-b/) hoặc tách group theo mục đích. Không dùng latest.zip thay thế version immutable trong release.

## 3. Tạo Raw hosted repository

### 3.1. Các bước trên Nexus UI

1. Mở **Settings → Repositories**.
2. Chọn **Create Repository**.
3. Chọn recipe **raw (hosted)**.
4. Đặt tên, ví dụ raw-releases.
5. Chọn Blob Store đã được quản trị phê duyệt.
6. Đặt **Deployment Policy** phù hợp.
7. Đặt **Content Disposition** theo nhu cầu hiển thị/tải xuống.
8. Save và kiểm tra repository URL.

Các field/label có thể khác theo Nexus version/UI. Raw hosted không yêu cầu groupId/artifactId/version như Maven; tổ chức tự định nghĩa path. (Sonatype: https://help.sonatype.com/en/raw-repositories.html)

### 3.2. Deployment policy

| Policy | Ý nghĩa vận hành | Dùng khi |
|---|---|---|
| **Disable redeploy** | Không cho upload đè asset đã có theo path | Release bất biến |
| **Allow redeploy** | Cho upload lại cùng path | Staging hoặc nội dung mutable có kiểm soát |
| **Read-only** | Không nhận thay đổi mới, tùy cấu hình/version | Kho đã đóng |

Không dùng Allow redeploy cho mọi release để tiện retry; upload lại có thể làm cùng URL trả nội dung khác và phá tính tái lập.

Mô hình gợi ý: raw-staging có redeploy cho CI, raw-releases disable redeploy, raw-archive read-only theo policy. Nếu PUT timeout và client không biết server đã nhận file hay chưa, kiểm tra path và checksum trên Nexus trước khi retry.

## 4. Thiết kế path cho ZIP, tài liệu và evidence

### 4.1. Path là hợp đồng producer/consumer

~~~text
/repository/raw-releases/
  products/
    billing-agent/
      2.7.1/
        linux-amd64/
          billing-agent.zip
          SHA256SUMS
          manifest.json
        linux-arm64/
          billing-agent.zip
          SHA256SUMS
          manifest.json
  docs/
    platform/
      2026.11/
        operations-runbook.pdf
        site.zip
  evidence/
    billing-agent/
      2.7.1/
        build-manifest.json
        sbom.cdx.json
        test-report.json
~~~

Path nên gồm tên sản phẩm/project, version immutable, platform/architecture và tên file ổn định. Checksum/manifest/chữ ký nên nằm cạnh artifact. Không đặt token trong tên/path/query string.

Tránh dấu cách, segment "."/".." và ký tự khó encode. Nếu path nhận từ user/input CI, validate để ngăn path traversal hoặc ghi đè namespace. Đừng dựa vào thứ tự lexical directory để chọn version mới nhất; dùng manifest/release metadata.

### 4.2. Ví dụ manifest

~~~json
{
  "schemaVersion": 1,
  "name": "billing-agent",
  "version": "2.7.1",
  "platform": "linux-amd64",
  "sourceCommit": "8d2b7e1a",
  "buildId": "release-4821",
  "files": [
    {
      "path": "billing-agent.zip",
      "sha256": "REPLACE_WITH_64_HEX_CHARACTERS"
    },
    {
      "path": "sbom.cdx.json",
      "sha256": "REPLACE_WITH_64_HEX_CHARACTERS"
    }
  ]
}
~~~

Manifest thực tế nên sinh từ build output, validate bằng schema và ký nếu cần provenance. Không copy placeholder vào release thật.

## 5. Upload file bằng HTTP PUT

### 5.1. Repository path

Với Raw hosted tên raw-releases:

~~~bash
NEXUS_BASE="https://nexus.example.org"
REPO="raw-releases"
LOCAL_FILE="./dist/billing-agent-linux-amd64-2.7.1.zip"
REMOTE_PATH="products/billing-agent/2.7.1/linux-amd64/billing-agent.zip"

curl --fail --show-error --silent \
  --user "$NEXUS_RAW_USERNAME:$NEXUS_RAW_PASSWORD" \
  --upload-file "$LOCAL_FILE" \
  "$NEXUS_BASE/repository/$REPO/$REMOTE_PATH"
~~~

curl --upload-file dùng HTTP PUT. URL đích gồm base URL Nexus, /repository/<repository-name>/ và path file mong muốn. Sonatype hỗ trợ HTTP PUT trực tiếp với Raw repository path. (Sonatype Support: https://support.sonatype.com/hc/en-us/articles/115006744008-Repository-How-can-I-programmatically-upload-files-into-Nexus-3)

**Bảo mật credential:** ví dụ shell dùng biến môi trường, nhưng --user với password vẫn có thể lộ qua process inspection hoặc CI diagnostics. Production nên dùng secret masking, protected ephemeral runner và credential phù hợp; không bật shell tracing, không ghi lệnh đã mở rộng vào log, không lưu password trong URL/Git. Cấp user token có write đúng repository thay vì admin password.

### 5.2. Content-Type khi upload

Có thể chỉ định header Content-Type để browser/client hiểu file:

~~~bash
curl --fail --show-error \
  --header "Content-Type: application/zip" \
  --upload-file "./dist/billing-agent.zip" \
  "https://nexus.example.org/repository/raw-releases/products/billing-agent/2.7.1/billing-agent.zip"
~~~

| File | Content-Type gợi ý |
|---|---|
| .zip | application/zip |
| .pdf | application/pdf |
| .json | application/json |
| .txt, .sha256 | text/plain; charset=utf-8 |
| .html | text/html; charset=utf-8 |
| .png | image/png |
| .tar.gz | application/gzip |

Nếu không chỉ định, server/client có thể dùng mặc định hoặc suy luận khác nhau. Kiểm tra response header, nhất là khi file được mở trong browser.

### 5.3. Upload nhiều file/thư mục

Raw không yêu cầu upload một ZIP duy nhất. Website hoặc bundle tài liệu có thể upload từng file giữ nguyên relative path. Một script Bash có thể dùng find để lấy file, tính path tương đối rồi PUT tới path tương ứng. Production cần URL-encode segment có ký tự đặc biệt, validate path, kiểm soát symlink/file lớn, xác minh số lượng file và lưu log.

Không upload từ thư mục chưa lọc; bundle có thể vô tình chứa .env, private key, source dump hoặc log chứa token.

### 5.4. Multi-file upload không atomic

Mỗi HTTP PUT thường là request riêng. Với 100 file, 70 file đầu có thể thành công và request 71 thất bại. Nexus không biến chuỗi PUT thành transaction atomic cho directory.

1. Build và stage toàn bộ file local.
2. Tạo manifest/checksum.
3. Upload vào path staging hoặc version chưa được consumer dùng.
4. GET lại từng file và so hash.
5. Chỉ sau khi đủ bằng chứng mới cập nhật release pointer/metadata.
6. Ghi release record thành công.

Không hướng consumer tới directory release đang upload dở.

## 6. Content-Disposition: hiển thị hay tải xuống?

Raw repository có field **Content Disposition**:

| Giá trị | HTTP behavior | Trải nghiệm |
|---|---|---|
| **Attachment** | Content-Disposition: attachment | Browser thường tải file |
| **Inline** | Content-Disposition: inline | Browser có thể hiển thị nếu MIME hỗ trợ |

Theo tài liệu Sonatype, Raw repository mới mặc định **Attachment**; có thể đổi sang **Inline** nếu muốn phục vụ website tĩnh hoặc hiển thị trên browser. (https://help.sonatype.com/en/raw-repositories.html)

ZIP, installer, binary, checksum thường dùng Attachment. HTML, CSS, ảnh và tài liệu preview có thể dùng Inline. PDF tùy policy.

**Content-Disposition không phải quyền truy cập.** Inline không làm file public; Attachment không bảo vệ file. RBAC/network/reverse proxy quyết định ai truy cập được; header chỉ ảnh hưởng cách client xử lý response.

Nếu repository chứa cả installer và website, một giá trị Content Disposition cấp repository có thể không đáp ứng mọi nhu cầu. Cân nhắc tách repository theo mục đích.

## 7. Đọc lại artifact và xác minh tính toàn vẹn

### 7.1. Kiểm tra HTTP GET

Sau upload, tải lại đúng path:

~~~bash
curl --fail --show-error --silent \
  --output downloaded-billing-agent.zip \
  "https://nexus.example.org/repository/raw-releases/products/billing-agent/2.7.1/linux-amd64/billing-agent.zip"
~~~

Nếu repository private, dùng read-only credential qua cơ chế an toàn. Không lấy kết quả admin làm bằng chứng consumer role có quyền đọc.

### 7.2. SHA-256 trước và sau upload

~~~bash
sha256sum ./dist/billing-agent-linux-amd64-2.7.1.zip
sha256sum ./downloaded-billing-agent.zip
~~~

Trên Windows PowerShell:

~~~powershell
Get-FileHash .\dist\billing-agent-linux-amd64-2.7.1.zip -Algorithm SHA256
Get-FileHash .\downloaded-billing-agent.zip -Algorithm SHA256
~~~

Hai digest phải trùng. Hash chứng minh byte tải về khớp byte đầu vào đã hash; nó không tự chứng minh source code an toàn, người build đáng tin hay artifact đến từ commit mong muốn.

### 7.3. Kiểm chứng ZIP trước khi giải nén

~~~bash
unzip -t downloaded-billing-agent.zip
unzip -l downloaded-billing-agent.zip
~~~

Kiểm tra archive mở được, danh sách file đúng manifest, không có path tuyệt đối hoặc ../ vượt khỏi thư mục đích, file thực thi ngoài dự kiến, secret hoặc kích thước bất thường. Không giải nén archive chưa tin cậy với quyền cao hoặc vào thư mục hệ thống. Kiểm tra Zip Slip, symlink và file bomb theo policy scanner.

### 7.4. Xác minh chữ ký

Nếu release có chữ ký detached cho checksum/manifest:

1. Lấy public key từ trust store/kênh độc lập với cùng Raw repository.
2. Kiểm tra fingerprint/key ID đã được phê duyệt.
3. Xác minh chữ ký.
4. Đối chiếu checksum file.
5. Chỉ sau đó mới giải nén/cài đặt.

Nếu ZIP, checksum và public key đều lấy từ cùng nguồn bị chiếm quyền, attacker có thể thay cả ba. Trust anchor cần kênh phân phối độc lập và quy trình rotation/revocation.

## 8. Cung cấp tài liệu tĩnh hoặc site qua Raw

Raw có thể lưu một site HTML/CSS/JS:

~~~text
site/
├── index.html
├── getting-started/
│   └── index.html
├── assets/
│   ├── app.css
│   ├── app.js
│   └── logo.svg
└── downloads/
    └── toolkit.zip
~~~

Upload từng file giữ relative path, sau đó truy cập:

~~~text
https://nexus.example.org/repository/raw-docs/platform/2026.11/site/index.html
~~~

Để site hoạt động, link HTML phải trỏ đúng relative/absolute path; upload đủ CSS/JS/fonts/images; MIME type và Content-Disposition phù hợp. Browser có thể áp dụng same-origin/CSP/CORS hoặc reverse proxy policy. Không coi Nexus Raw là CDN/static hosting có mọi chức năng web server chuyên dụng; không nhúng token hoặc dữ liệu nội bộ vào JS/HTML.

Nếu group có nhiều site cùng path, member order và first-match behavior có thể khiến browser thấy phiên bản khác. Dùng prefix riêng cho mỗi site/team.

## 9. Quyền truy cập và bảo mật

### 9.1. Tách publisher và consumer

| Nhóm | Quyền tối thiểu cần cân nhắc | Ví dụ |
|---|---|---|
| Release publisher | Add/upload vào raw-releases | CI protected tag |
| Documentation publisher | Upload vào raw-docs | Docs pipeline |
| Consumer | Browse/read hosted/group được duyệt | Developer, deploy job |
| Auditor | Read file/log theo scope | Security/release audit |
| Repository admin | Quản trị repository và quyền | Platform team |

Không cấp nx-all cho pipeline upload. Không dùng shared administrator password; tạo service identity riêng có owner, rotation và expiry phù hợp.

### 9.2. Private và public content

Một group có thể tổng hợp member private và public; cấp read group rộng có thể làm lộ member private theo thiết kế. Vì vậy:

- Tách raw-public-downloads và raw-internal-evidence.
- Cấp read theo role/team.
- Không đưa private file vào public group.
- Kiểm tra anonymous/default roles và reverse proxy access.
- Dùng TLS, giới hạn network access và audit log.
- Không giả định path convention tự tạo quyền truy cập.

### 9.3. Raw không tự scan mọi file

Raw lưu file tĩnh nhưng không cung cấp **general-purpose malware scanning cho arbitrary files** theo tài liệu Sonatype. Trước upload/release ZIP và installer, cần scan ở pipeline/security service phù hợp: antivirus/malware, SBOM/vulnerability/license, secret scanning, archive path/file size, provenance/attestation và chữ ký.

Không suy ra file an toàn chỉ vì upload thành công hoặc có checksum.

## 10. REST API và tự động hóa

### 10.1. HTTP PUT cho Raw path

~~~http
PUT /repository/raw-releases/products/billing-agent/2.7.1/linux-amd64/billing-agent.zip
Content-Type: application/zip
Authorization: <credential managed by client>

<binary request body>
~~~

Đây là HTTP request minh họa; Authorization do client/auth mechanism tạo, không hardcode. Kiểm tra response status theo Nexus version/deployment policy.

### 10.2. API quản lý repository khác API upload path

Nexus REST API có resource quản lý Raw hosted/group/proxy, ví dụ:

~~~text
GET  /service/rest/v1/repositories
POST /service/rest/v1/repositories/raw/hosted
GET  /service/rest/v1/repositories/raw/hosted/{repositoryName}
PUT  /service/rest/v1/repositories/raw/hosted/{repositoryName}
~~~

Đây là API cấu hình repository. Upload Raw asset thường dùng HTTP PUT vào /repository/<repo>/<path>. Phân biệt API tạo repository với API upload file. API schema cần xem Swagger/API tab của đúng instance/version. (Sonatype API Reference: https://help.sonatype.com/en/api-reference.html)

Dùng service account chỉ có quyền upload/read theo nhiệm vụ. Không dùng API admin để bypass deployment policy.

### 10.3. Publish manifest cuối cùng

Pipeline tạo ZIP/tài liệu, tạo SHA256SUMS/manifest, upload file, GET lại từng file, so checksum rồi upload release manifest hoặc cập nhật pointer sau cùng. Consumer chỉ bắt đầu khi marker tồn tại và mọi kiểm chứng pass.

Raw không tự áp đặt transaction/atomic release; marker chỉ hữu ích khi consumer tuân theo.

## 11. Retention, cleanup, redeploy và backup

### 11.1. Retention theo loại nội dung

| Nội dung | Retention theo policy | Lý do |
|---|---|---|
| Staging upload chưa promote | Ngắn, có owner/expiry | Tránh file dở dang tích tụ |
| Release ZIP immutable | Theo vòng đời hỗ trợ/audit | Cần tái dựng deployment |
| Tài liệu vận hành | Giữ bản hiện hành và lịch sử đã duyệt | Truy vết |
| CI logs/test evidence | Theo yêu cầu audit | Dữ liệu tăng nhanh |
| Nightly/preview build | Giới hạn số bản/tuổi | Không cần giữ vô hạn |
| SBOM/provenance/signature | Theo vòng đời release | Bằng chứng nguồn gốc |

Cleanup policy/task phụ thuộc Nexus config và khả năng format. Xác định tiêu chí theo repository/path, ngày tạo hoặc lifecycle được hỗ trợ; test staging trước. Không xóa file đang tham chiếu bởi manifest/release hoặc legal hold.

### 11.2. Immutable path

Nếu redeploy cho phép thay nội dung cùng path, URL giữ nguyên nhưng byte có thể thay đổi; client cache có thể giữ bản cũ; checksum/manifest cũ không khớp; điều tra khó xác định consumer từng tải bản nào.

Với release chính thức, dùng versioned path và disable redeploy. Nếu cần thay đổi, tăng version/build ID. Với tài liệu mutable, tách current/ khỏi snapshot versioned và kiểm soát pointer.

### 11.3. Backup và restore

Raw asset phụ thuộc metadata Nexus và Blob Store. Backup phải theo quy trình Nexus được hỗ trợ, bảo đảm database và blob data nhất quán theo hướng dẫn phiên bản/topology. Không sao chép/xóa blob store đang chạy thủ công rồi coi là backup hợp lệ.

Kế hoạch nên xác định RPO/RTO, backup database/blob store theo hướng dẫn Sonatype, encryption, quyền truy cập backup, thử restore định kỳ, kiểm tra GET/SHA-256/manifest/signature sau phục hồi và ghi nhận file không phục hồi được.

## 12. Tình huống xử lý sự cố

| Tình huống | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| PUT 401 | Credential thiếu/sai/expired | Kiểm tra secret, auth method, username/token |
| PUT 403 | Identity thiếu write privilege | Kiểm tra role trên Raw hosted |
| PUT 404 | Sai repository name/base URL/path | Kiểm tra repository URL và endpoint |
| PUT 400/409 | Request/path không hợp lệ hoặc deployment policy xung đột | Đọc response/log; kiểm tra redeploy |
| Upload pass nhưng GET 404 | Path upload và consumer khác nhau hoặc sai repository | Dùng URL chính xác trong PUT, GET hosted |
| Browser hiển thị text/tải file ngoài ý muốn | Content-Disposition/Content-Type không phù hợp | Kiểm tra response headers |
| Group trả bản cũ | Nhiều member có cùng path | Kiểm tra member order, tách namespace |
| ZIP checksum khác | Upload nhầm, redeploy, transfer/storage issue | Dừng sử dụng, đối chiếu pre-upload hash |
| Site thiếu asset | Multi-file upload dừng giữa chừng | So manifest/file list, upload phần thiếu |
| Consumer 403 nhưng admin tải được | RBAC/read privilege/anonymous policy | Test read-only principal, cấp đúng quyền |
| Proxy không fetch remote | Remote URL/auth/TLS/network/routing | Kiểm tra upstream và outbound log |
| Disk tăng bất thường | Staging/evidence không cleanup, release trùng | Phân loại path, retention và owner |
| Restore xong URL 404 | DB/blob không nhất quán hoặc restore thiếu | Recovery theo hướng dẫn Nexus |

### 12.1. Kiểm tra nhanh

~~~bash
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} content_type=%{content_type}\n' \
  "https://nexus.example.org/repository/raw-releases/products/billing-agent/2.7.1/linux-amd64/billing-agent.zip"

curl --fail --show-error --output downloaded.zip \
  "https://nexus.example.org/repository/raw-releases/products/billing-agent/2.7.1/linux-amd64/billing-agent.zip"

sha256sum downloaded.zip
~~~

Với repository private, cấp auth qua credential store/secret manager. Không đặt password trong URL. Ghi status, path, thời điểm, principal ID (không phải token) và checksum.

## 13. Bài tập thực hành

### Bài 1 — Raw hosted và ZIP release

Tạo Raw hosted raw-training-releases trên Nexus staging với sample-agent-1.0.0.zip, README.md, SHA256SUMS và manifest.json.

1. Chọn Blob Store đã duyệt.
2. Thiết lập redeploy policy cho release immutable.
3. Thiết kế path training/sample-agent/1.0.0/linux-amd64/.
4. Upload từng file bằng HTTP PUT.
5. GET lại bằng consumer read-only.
6. So SHA-256 và chạy unzip -t.

**Kết quả:** file đúng path, consumer đọc được, hash khớp và không dùng credential admin.

### Bài 2 — Upload site tài liệu

Có site chứa HTML, CSS, JS, ảnh và PDF:

1. Upload từng file giữ relative path.
2. Chọn Content Disposition phù hợp.
3. Kiểm tra index.html, asset links và download link.
4. Xem response headers.
5. Xác minh không có secret hoặc dữ liệu ngoài phạm vi.

### Bài 3 — Collision trong Raw group

Hai member có cùng path manuals/current.pdf nhưng nội dung khác. Dự đoán file trả về theo member order. Thiết kế lại path/group để consumer không phụ thuộc vào conflict resolution không tồn tại.

### Bài 4 — Upload timeout

CI PUT ZIP nhận timeout và không biết Nexus đã ghi file chưa:

1. GET path và kiểm tra status.
2. So SHA-256 với local artifact.
3. Nếu file tồn tại/hash đúng, ghi nhận upload thành công.
4. Nếu không có hoặc hash sai, thu log và xử lý theo policy.
5. Không bật Allow redeploy toàn repository chỉ để retry.

### Bài 5 — Backup/restore

Viết runbook cho raw-releases gồm RPO/RTO, database/blob backup, encryption, quyền restore, test tải file, SHA-256/signature và owner xác nhận.

## 14. Checklist nghiệm thu

- [ ] Đã xác định file phù hợp Raw hay cần package format chuyên dụng.
- [ ] Repository hosted/proxy/group đúng mục đích.
- [ ] Hosted có tên, Blob Store, deployment policy và Content Disposition được duyệt.
- [ ] Path có product, version, platform/build và không collision.
- [ ] ZIP đi cùng manifest, SHA-256, signature/SBOM/provenance theo policy.
- [ ] Không có secret, private key hoặc file ngoài ý muốn trong archive.
- [ ] Upload dùng HTTP PUT đúng /repository/<repo>/<path> qua HTTPS.
- [ ] Credential là service identity tối thiểu; không dùng admin password trong script.
- [ ] Multi-file publish có manifest và kiểm tra tính đầy đủ.
- [ ] Consumer tải bằng read-only identity và URL chính xác.
- [ ] SHA-256 trước/sau upload trùng; signature xác minh bằng trust anchor độc lập nếu có.
- [ ] ZIP được test/list và kiểm tra path traversal trước giải nén.
- [ ] Content-Type/Content-Disposition đúng trải nghiệm consumer.
- [ ] Group member order được hiểu rõ; không có path conflict ngoài ý muốn.
- [ ] Raw không bị xem như malware scanner; có pipeline scan phù hợp.
- [ ] Redeploy/retention/cleanup có owner và change policy.
- [ ] Backup/restore đã được thử; database/blob data nhất quán.
- [ ] CI lưu commit, build ID, hash, identity, URL, status và read-back evidence.

## Tài liệu tham khảo chính thức

1. [Sonatype — Raw Repositories](https://help.sonatype.com/en/raw-repositories.html): hosted/proxy/group, static website, Content-Disposition, HTTP PUT và group member resolution.
2. [Sonatype Support — Programmatically upload files into Nexus 3](https://support.sonatype.com/hc/en-us/articles/115006744008-Repository-How-can-I-programmatically-upload-files-into-Nexus-3): HTTP PUT theo repository path và REST components API.
3. [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): REST API hiện hành, Swagger và Raw repository configuration.
4. [Sonatype — Repository Management API](https://help.sonatype.com/en/repositories-api.html): tạo, đọc và cập nhật cấu hình repository.
5. [Sonatype — Repository Types](https://help.sonatype.com/en/repository-types.html): hosted, proxy và group concepts.

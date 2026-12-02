# Xác định trường hợp dùng Raw thay cho định dạng chuyên biệt

## 1. Raw giải quyết nhu cầu nào?

Sonatype Nexus Repository hỗ trợ nhiều định dạng package và registry như Maven, npm, Docker, PyPI, NuGet, Go cùng các hệ sinh thái khác. Những format chuyên biệt hiểu layout, metadata và giao thức của công cụ tương ứng. Nhưng có nhiều quy trình chỉ cần **lưu và phân phối file qua HTTP** mà không cần package manager hiểu cấu trúc package.

Đó là trường hợp phù hợp để xem xét **Raw repository**: file tĩnh, website đã build, tài liệu, installer, archive, checksum, manifest hoặc binary do CI đóng gói. Raw cung cấp cách truy cập theo đường dẫn HTTP-like; nó không biến file thành Maven artifact, npm package hay OCI image.

Bài học thuộc chương **Kho Raw** của module vận hành Sonatype Nexus Repository. Mục tiêu là quyết định có căn cứ giữa Raw và format chuyên biệt, hiểu giới hạn Raw hosted/proxy/group, và thiết kế naming, metadata, integrity, quyền, retention cùng cách upload/download.

Sau bài này, bạn có thể:

1. Nhận diện use case phù hợp với Raw và trường hợp cần format chuyên biệt.
2. Chọn Raw hosted, proxy hoặc group theo luồng dữ liệu.
3. Thiết kế path/layout và quy tắc version hóa file.
4. Upload/download bằng HTTP client, curl và CI pipeline.
5. Kiểm soát Content-Disposition, MIME type và Strict Content Type Validation.
6. Quản lý authentication, RBAC, checksum, manifest, cache và cleanup.
7. Nhận diện giới hạn Raw proxy/group, nhất là URL tuyệt đối và xung đột member.
8. Xây dựng checklist quyết định, thử nghiệm và vận hành production.

> **Nguyên tắc:** Chọn Raw khi nhu cầu thực sự là phân phối file theo đường dẫn HTTP. Chọn format chuyên biệt khi client cần protocol, metadata, version resolution, dependency graph, registry manifest hoặc semantics đặc thù.

## 2. Raw so với format chuyên biệt

| Tiêu chí | Raw | Format chuyên biệt |
|---|---|---|
| Đơn vị quản lý | File và đường dẫn | Component/package/image theo protocol |
| Metadata | Do tổ chức tự định nghĩa hoặc lưu cạnh asset | Theo format, ví dụ POM, package metadata, index, manifest |
| Version resolution | Quy ước path/manifest tự thiết kế | Client hiểu version và metadata |
| Dependency graph | Không tự giải quyết | Có thể được client hỗ trợ |
| Publish | HTTP PUT hoặc upload file phù hợp | Lệnh chuyên biệt như Maven deploy, npm publish, Docker push |
| Download | HTTP GET/HEAD theo URL/path | Package manager/registry client |
| Integrity | Tự tổ chức checksum/signature/manifest | Có thể có checksum/metadata theo format |
| Group | Tổng hợp path; không giải quyết conflict theo semantic | Có quy tắc theo format |
| Security scanning | Không mặc nhiên quét malware mọi file tùy ý | Khả năng policy phụ thuộc format/edition/tích hợp |
| Client | Browser, curl, script, HTTP client | Package manager/registry client |

Raw là **kho file có kiểm soát**, không phải package manager tổng quát.

### 2.1. Khi nào Raw phù hợp?

- Website tĩnh đã build gồm HTML/CSS/JavaScript và ảnh.
- Installer, binary, archive không thuộc package format được hỗ trợ.
- Tài liệu, runbook export, PDF, release notes.
- File cấu hình mẫu, template hoặc bộ dữ liệu triển khai.
- Firmware hoặc package tùy biến cần tải theo URL ổn định.
- Output CI mà consumer chỉ cần tải file theo path và xác minh checksum.
- Mirror static website hoặc thư mục download upstream qua Raw proxy khi policy cho phép.

### 2.2. Khi nào nên dùng format chuyên biệt?

| Nhu cầu | Lựa chọn |
|---|---|
| Maven cần GAV, POM, dependency resolution | Maven2 hosted/proxy/group |
| Node.js cần metadata, semver và tarball | npm hosted/proxy/group |
| Docker/Kubernetes cần manifest, layer và registry API | Docker/OCI |
| Python cần wheel/sdist và simple index | PyPI |
| .NET cần NuGet package metadata | NuGet |
| Go cần module proxy/checksum semantics | Go repository |
| Helm cần chart/OCI flow | Helm/OCI tùy use case |
| File tùy ý chỉ cần HTTP download | Raw hosted |
| Cache static website/file tree | Raw proxy |
| Một URL tập hợp nhiều cây file tĩnh | Raw group nếu chấp nhận member order/conflict behavior |

Nếu consumer cần tìm latest compatible version, resolve dependencies, hiểu signature/index hoặc publish bằng lệnh registry, Raw sẽ buộc đội phát triển tự xây thêm cơ chế đó. Format chuyên biệt thường là lựa chọn tốt hơn.

## 3. Ba loại Raw repository

| Type | Mục tiêu | Nguồn bytes |
|---|---|---|
| **Raw hosted** | Lưu và phân phối file tổ chức publish | CI/operator/upload client |
| **Raw proxy** | Cache website hoặc thư mục file upstream | Remote HTTP server/Nexus khác |
| **Raw group** | Cung cấp một URL cho nhiều Raw member | Hosted/proxy/group theo thứ tự |

### 3.1. Raw hosted

Dùng khi đội ngũ sở hữu file và muốn lưu bản phát hành trong Nexus:

~~~text
raw-releases/
  team-a/agent/2.4.1/
    agent-linux-amd64.tar.gz
    agent-linux-amd64.tar.gz.sha256
    manifest.json
    README.txt
~~~

CI upload file sau build/test; consumer tải từ URL hosted. Đây thường là lựa chọn phù hợp cho file release nội bộ và website tĩnh.

### 3.2. Raw proxy

Dùng khi upstream công bố static files qua HTTP directory structure. Ví dụ upstream có archive theo version hoặc website tĩnh. Nexus proxy cache các request path.

~~~text
raw-downloads-proxy
Remote storage: https://downloads.example.org/releases/
~~~

Tài liệu Sonatype nêu Raw proxy có thể proxy website tĩnh hoặc directory structure để phân phối archive, ví dụ cây tải Node.js. Proxy **không sửa nội dung**. Nếu HTML chứa URL tuyệt đối tới host khác, browser có thể tải tài nguyên trực tiếp từ host đó và bypass Nexus proxy.

Raw proxy không phải backup độc lập của website upstream. Cache phụ thuộc age/policy, và upstream có thể xóa hoặc thay file.

### 3.3. Raw group

~~~text
downloads (group)
  1. internal-releases (hosted)
  2. vendor-mirror (proxy)
  3. archived-files (hosted)
~~~

Raw group không có logic giải quyết xung đột giữa member. Request được kiểm tra theo thứ tự và nội dung khớp đầu tiên được trả về. Vì vậy, tránh cùng path có nội dung khác nhau trong nhiều member; đặt thứ tự có chủ đích; không dùng group để merge hai cây website trùng path; dùng namespace riêng để tránh va chạm; kiểm thử path sau khi đổi member.

## 4. Quyết định Raw hay format chuyên biệt

| Câu hỏi | Hướng quyết định |
|---|---|
| Client cần protocol/package semantics cụ thể? | Ưu tiên format chuyên biệt |
| Cần resolve dependency/version metadata tự động? | Ưu tiên format chuyên biệt |
| Consumer chỉ cần HTTP GET/HEAD file theo path? | Raw là ứng viên tốt |
| Cần publish website tĩnh? | Raw hosted |
| Cần mirror static directory/file tree? | Xem Raw proxy |
| Cần gộp nhiều nguồn file tĩnh? | Raw group, nếu path không xung đột |
| Cần signature/index/security policy của ecosystem? | Format chuyên biệt hoặc quy trình độc lập |
| File cần workflow version/promote phức tạp? | Format chuyên biệt hoặc release catalog ngoài |

Ví dụ installer nội bộ có ba file theo OS/architecture, checksum, manifest và release notes. Người dùng chỉ tải file, không resolve dependency. Raw hosted có thể lưu:

~~~text
raw-releases/product-x/4.2.0/
  product-x-linux-amd64.tar.gz
  product-x-windows-x64.zip
  product-x-macos-arm64.zip
  manifest.json
  SHA256SUMS
  release-notes.md
~~~

Ngược lại, Java library cần groupId/artifactId/version, POM và transitive dependencies nên dùng Maven hosted/proxy/group. Đặt JAR/POM trong Raw không làm Maven tự hiểu đó là Maven artifact.

Website tĩnh đã build gồm index.html, CSS, JS và ảnh có thể dùng Raw hosted. Cần kiểm tra MIME type, relative paths và absolute URLs. Các request tới CDN/host ngoài không tự đi qua Nexus proxy.

## 5. Thiết kế path và naming convention

Raw không ép package layout chung. Tổ chức phải định nghĩa layout ổn định:

~~~text
<repository>/
  <team>/
    <product>/
      <version>/
        <platform-or-variant>/
          <filename>
        manifest.json
        SHA256SUMS
        signature.asc
        release-notes.md
~~~

Quy tắc nên thống nhất:

- Tên path dùng lowercase và ký tự an toàn, tránh khoảng trắng.
- Dùng version rõ ràng; tránh tên mơ hồ như `new`, `final2`, `latest-final`.
- Phân biệt release, nightly/snapshot và candidate bằng path hoặc repository policy.
- Đưa OS/architecture/variant vào path nếu binary khác nhau.
- Không ghi credentials hoặc dữ liệu nhạy cảm vào URL.
- Không thay file release đã phát hành; dùng version/path mới khi sửa binary.
- Có manifest chung và checksum cạnh artifact khi phù hợp.
- Tránh filename phụ thuộc máy build hoặc đường dẫn local không ổn định.

### 5.1. Manifest ví dụ

~~~json
{
  "schemaVersion": 1,
  "product": "agent",
  "version": "2.4.1",
  "source": {
    "repository": "https://git.example.org/platform/agent",
    "commit": "FULL_COMMIT_SHA"
  },
  "build": {
    "system": "ci.example.org",
    "runId": "84271",
    "runAttempt": 1
  },
  "files": [
    {
      "path": "linux-amd64/agent.tar.gz",
      "size": 4812390,
      "sha256": "ACTUAL_SHA256"
    }
  ]
}
~~~

Đây là manifest do tổ chức tự định nghĩa, không phải schema Nexus. Điền size/hash từ file thực sau đóng gói. Nếu cần chống giả mạo, ký manifest hoặc phát hành attestation; checksum cạnh artifact chỉ hữu ích khi nguồn checksum đáng tin.

## 6. Tạo Raw hosted repository

Trong Nexus UI (nhãn menu có thể đổi theo version):

1. Mở **Settings → Repositories → Create Repository**.
2. Chọn format **raw**, type **hosted**.
3. Đặt tên, ví dụ raw-releases.
4. Chọn blob store phù hợp retention, dung lượng và backup.
5. Cấu hình **Deployment Policy** theo yêu cầu ghi/ghi đè.
6. Cấu hình **Content Disposition** là Attachment hoặc Inline.
7. Kiểm tra **Strict Content Type Validation** và MIME type dự kiến.
8. Lưu repository và ghi lại URL.

### 6.1. Deployment Policy

Deployment policy quyết định có cho phép redeploy/ghi đè file theo cách repository hỗ trợ hay không. Với release nên ưu tiên bất biến:

- CI chỉ publish version/path chưa tồn tại.
- Khi sửa binary, phát hành version mới.
- Chỉ cho Allow redeploy khi có use case rõ, write permission chặt và audit.
- Thử upload cùng path hai lần trong lab trước khi quyết định production.

Không mở redeploy chỉ để pipeline rerun tiện hơn. Rerun với bytes khác có thể làm URL cũ trỏ nội dung khác và phá checksum/traceability.

### 6.2. Content Disposition

HTTP Content-Disposition cho biết browser hiển thị nội dung hay tải xuống:

| Giá trị | Hành vi thường thấy | Use case |
|---|---|---|
| **Attachment** | Browser đề xuất tải file | Installer, archive, binary |
| **Inline** | Browser cố hiển thị theo MIME type | Website tĩnh, HTML, PDF/image được duyệt |

Tài liệu Raw ghi repository mới mặc định dùng **Attachment**; có thể đổi sang **Inline** khi cần render website. Không đặt Inline tùy tiện cho nội dung active như HTML/JavaScript. Đánh giá origin, CSP, domain isolation, browser security và quyền đọc trước khi phục vụ web content.

### 6.3. Strict Content Type Validation

Raw có tùy chọn Strict Content Type Validation. Nếu Nexus từ chối file do MIME không khớp hoặc không nhận diện, kiểm tra setting, loại file và Content-Type. Sonatype hướng dẫn có thể tắt strict validation khi gặp vấn đề MIME trong Raw hosted; nhưng cần đánh giá security policy. Không tắt rộng nếu chỉ một file metadata sai. Tốt hơn là chuẩn hóa MIME trong pipeline hoặc giới hạn ngoại lệ cho repository phù hợp.

## 7. Upload file vào Raw hosted

Raw hosted hỗ trợ upload file bằng HTTP PUT tới repository path. Ví dụ:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_RAW_USER:$NEXUS_RAW_PASSWORD" \
  --upload-file ./agent.tar.gz \
  "https://nexus.example.org/repository/raw-releases/platform/agent/2.4.1/linux-amd64/agent.tar.gz"
~~~

Dùng HTTPS và CA hợp lệ; credentials lấy từ secret manager/CI variables; không hardcode hoặc bật shell trace làm lộ biến. URL phải đúng repository name và relative path. Kiểm tra HTTP status/body. Không xem upload 2xx là đủ; tải lại và xác minh checksum.

### 7.1. Publish website tĩnh

Một website nhiều file cần upload từng path tương ứng. Ví dụ Bash/Linux:

~~~bash
set -euo pipefail

ROOT="site"
BASE_URL="https://nexus.example.org/repository/raw-sites/manual/2.4.1"

find "$ROOT" -type f -print0 |
while IFS= read -r -d '' file; do
  relative="$(realpath --relative-to="$ROOT" "$file")"
  target="$BASE_URL/$relative"
  curl --fail --show-error \
    --user "$NEXUS_RAW_USER:$NEXUS_RAW_PASSWORD" \
    --upload-file "$file" "$target"
done
~~~

Mẫu này cần GNU realpath; kiểm tra URL encoding nếu tên file chứa ký tự đặc biệt. Tải index.html cùng CSS/JS/image, mở URL hosted và test relative links/MIME type.

### 7.2. Upload nhiều file không có transaction nguyên tử

HTTP PUT từng file không tạo transaction cho toàn website. Nếu một trong hai mươi file thất bại, một phần site có thể đã xuất hiện. Để tránh consumer thấy bản dang dở:

1. Publish vào version/path mới chưa được consumer tham chiếu.
2. Upload toàn bộ assets, manifest và checksum.
3. Tải/kiểm chứng tất cả file.
4. Chỉ sau verify mới cập nhật pointer/index/release catalog riêng.
5. Nếu pointer nằm trong Raw, quản lý overwrite/atomicity cẩn thận.

## 8. Download và kiểm chứng Raw URL

~~~bash
curl --fail --show-error --location \
  --output agent.tar.gz \
  "https://nexus.example.org/repository/raw-releases/platform/agent/2.4.1/linux-amd64/agent.tar.gz"

sha256sum agent.tar.gz
sha256sum -c SHA256SUMS
~~~

Có thể kiểm tra response headers:

~~~bash
curl --head \
  "https://nexus.example.org/repository/raw-releases/platform/agent/2.4.1/manifest.json"
~~~

HEAD response có thể có Content-Type, Content-Length, Last-Modified, ETag hoặc headers khác tùy server/version. **Không giả định ETag luôn là SHA-256**; digest pipeline lưu trong manifest thường là chuẩn kiểm chứng rõ ràng hơn.

## 9. Raw proxy: mirror static content

Ví dụ:

~~~text
Name: node-downloads
Type: raw proxy
Remote storage: https://nodejs.org/dist/
~~~

Client có thể tải file qua Nexus proxy:

~~~text
https://nexus.example.org/repository/node-downloads/v22.12.0/node-v22.12.0-linux-x64.tar.xz
~~~

Remote URL phải khớp cấu trúc upstream và policy tổ chức. Website có redirect, directory index đặc thù, token hoặc JavaScript-generated routes có thể không hoạt động như kỳ vọng.

Sonatype ghi rõ nội dung qua Raw proxy **không được sửa đổi**. HTML giữ absolute URLs; browser có thể yêu cầu CSS/JS/image từ host gốc và bypass Nexus proxy. Cookie, CORS, CSP, redirect và origin policy vẫn phụ thuộc website nguồn. Raw proxy không rewrite toàn bộ website thành mirror hoàn chỉnh.

Nếu cần mirror website để hoạt động offline/isolated, hãy xác định toàn bộ assets, rewrite link theo policy hoặc build website riêng rồi publish Raw hosted.

### 9.1. Cache và Repository Firewall

Proxy cache theo cơ chế Nexus và upstream headers. Đánh giá cache age, ETag/Last-Modified, negative cache, upstream auth/rate limit, file bị xóa/thay thế và quy trình invalidate cache. Không coi cache là backup authoritative. Nếu cần giữ artifact upstream bất biến lâu dài, tải/verify rồi publish Raw hosted.

Sonatype nêu Raw proxy Firewall coverage giới hạn ở open-source components trong catalog và đến từ supported registries. Raw support **không cung cấp malware scanning tổng quát cho file tùy ý**. Installer/binary nội bộ cần quy trình scan, signature và vulnerability review riêng.

## 10. Raw group: path và xung đột

~~~text
raw-downloads (group)
  1. internal-releases
  2. vendor-proxy
  3. legacy-archive
~~~

Khi có request, Nexus kiểm tra member theo thứ tự và trả **nội dung đầu tiên khớp path**. Raw không merge directory hoặc resolve version semantic.

Giả sử hai member cùng có path:

~~~text
/tools/agent/2.4.1/manifest.json
~~~

Nếu nội dung khác nhau, kết quả phụ thuộc member order. Giải pháp là tránh path trùng, dùng namespace riêng như /internal/ và /vendor-a/, review thứ tự, lưu URL member sở hữu release và kiểm tra digest sau khi thay đổi group.

Nexus group có thể cấp privilege cho transitive members khi request đi qua group nếu cấu hình phù hợp; request trực tiếp member vẫn cần quyền riêng. Test cả group URL và member URL với consumer account.

## 11. RBAC, content exposure và security

| Role | Quyền đề xuất |
|---|---|
| CI publisher | Upload/edit vào Raw hosted được giao |
| Consumer | Browse/read/download file được phép |
| Auditor | Read metadata/log/evidence |
| Repository admin | Create/edit/delete repository và policy |
| Anonymous | Chỉ read nếu nội dung public được duyệt |

Tài liệu Uploading Components nêu privilege upload và repository edit; để xem kết quả cần browse/read. Upload qua HTTP PUT cần xác minh đúng behavior/privilege trên Nexus version thực tế bằng account thử nghiệm.

Nguyên tắc:

- Không mở anonymous read cho file nội bộ.
- Publisher không cần quyền delete toàn repository.
- Dùng content selector/path policy khi được hỗ trợ.
- Không đặt secret, private key hoặc file .env trong website/archive.
- Không phục vụ HTML/JavaScript active từ cùng origin quản trị Nexus nếu chưa đánh giá rủi ro.
- Dùng HTTPS và secret rotation.
- Ghi publish identity và CI run.
- Kiểm soát download bandwidth và public exposure qua reverse proxy.

Raw hosted với Content-Disposition Inline có thể hiển thị HTML trong browser. Nội dung có script không tin cậy có thể tạo rủi ro XSS/origin trust. Cân nhắc subdomain riêng, cookie/auth domain tách biệt, CSP/security headers, review static content và dùng Attachment cho binary.

## 12. Checksum, signature và traceability

Raw không tự cung cấp package identity/semantic version như Maven/npm. Pipeline nên tạo evidence độc lập:

~~~text
release/
  manifest.json
  SHA256SUMS
  SHA256SUMS.sig
  agent-linux-amd64.tar.gz
  agent-windows-x64.zip
~~~

Trình tự an toàn:

1. Checkout commit cố định.
2. Build/test và security checks.
3. Đóng gói file cuối cùng.
4. Tạo SHA-256 và manifest.
5. Ký checksum/manifest nếu policy yêu cầu.
6. Upload vào version path mới trong Raw hosted.
7. Download lại từ Nexus và tính lại digest.
8. So sánh manifest và đánh dấu release verified.
9. Cập nhật release catalog/link consumer sau cùng.

Ví dụ tạo checksum:

~~~bash
set -euo pipefail
OUT="dist"
test -f "$OUT/agent-linux-amd64.tar.gz"
test -f "$OUT/agent-windows-x64.zip"
(
  cd "$OUT"
  sha256sum agent-linux-amd64.tar.gz agent-windows-x64.zip > SHA256SUMS
)
~~~

Manifest ghi source URL, full commit SHA, CI run ID/attempt, toolchain version và digest từng file. Private key được quản lý trong KMS/HSM hoặc secret system, không nằm trong workspace/Raw repository. Checksum cạnh artifact không phải provenance nếu attacker có thể thay cả file và checksum.

## 13. Retention, cleanup, storage và backup

| Nội dung | Chính sách đề xuất |
|---|---|
| Release installer | Giữ theo vòng đời sản phẩm và rollback |
| Nightly/snapshot | TTL ngắn, path/version rõ |
| Static documentation | Giữ phiên bản hiện tại và archive |
| Proxy cache | Theo cache policy, có thể tải lại nếu upstream còn |
| Manifest/checksum/signature | Giữ ít nhất bằng thời hạn artifact tham chiếu |
| Audit/build record | Theo yêu cầu audit/security retention |

Raw không hiểu semantic version do tổ chức tự đặt. Cleanup dựa vào task/path policy được hỗ trợ; không dùng regex xóa rộng nếu chưa mô phỏng danh sách bị xóa.

Ước tính dung lượng:

~~~text
Tổng storage ≈ file sizes của release được giữ
             + website assets
             + proxy cache
             + metadata/overhead
             + safety headroom
~~~

Theo dõi blob store capacity, tốc độ tăng, số file/kích thước upload, cache hit/miss, download latency và lỗi storage. Website nhiều asset nhỏ tạo nhiều request/component; archive lớn gây áp lực bandwidth và timeout.

Backup Nexus phải nhất quán database, blob store và cấu hình theo phương pháp Sonatype hỗ trợ cho version/deployment. Restore drill kiểm tra path, bytes/checksum, Content-Disposition/MIME, permissions, group order, proxy settings và quyền download thực tế.

## 14. API và automation

Raw thường được automation bằng HTTP PUT tới URL:

~~~text
https://<nexus-host>/repository/<raw-hosted-name>/<path>/<filename>
~~~

Ví dụ:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_RAW_USER:$NEXUS_RAW_PASSWORD" \
  --upload-file ./manifest.json \
  "https://nexus.example.org/repository/raw-releases/platform/agent/2.4.1/manifest.json"
~~~

Dùng endpoint Browse hiển thị và API Reference đúng Nexus version. REST API có endpoint quản lý Raw hosted/proxy/group và API Components; endpoint quản trị repository dùng tạo/cập nhật cấu hình, không nhầm với endpoint upload file. HTTP PUT thường thuận tiện cho Raw path linh hoạt theo tài liệu Raw.

Trước automation, dùng role riêng, không gửi admin token, xử lý pagination và không dùng API delete thay cleanup policy khi chưa hiểu ảnh hưởng.

## 15. Troubleshooting

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra |
|---|---|---|
| PUT trả 401 | Credential/auth realm/endpoint sai | Login, token, TLS, request log |
| PUT trả 403 | Thiếu upload/edit privilege hoặc path policy chặn | Role, repository privilege, selector |
| PUT trả 404 | Sai repo/path, offline hoặc route sai | URL Browse, status, reverse proxy |
| PUT trả 405 | Method không được route/endpoint hỗ trợ | Raw hosted endpoint, method allowlist |
| PUT không ghi đè | Deployment policy cấm redeploy | Hosted policy, version path |
| PUT trả 413 | Reverse proxy body limit | Ingress/proxy config |
| Upload dở dang | Network timeout hoặc storage pressure | File size, bytes, blob metrics |
| Browser tải file thay vì render | Content-Disposition Attachment | Inline nếu use case được duyệt |
| HTML không render đúng | MIME hoặc Content-Disposition sai | Content-Type, strict validation |
| Website thiếu CSS/ảnh | Relative path sai, absolute URL bypass proxy | HTML source, asset URLs |
| Raw proxy trả nội dung cũ | Cache age/ETag/negative cache | Cache settings, outbound request |
| Group trả file sai | Path trùng và member order | Group order, member content, digest |
| Consumer 404 nhưng admin thấy file | Browse/read privilege hoặc URL sai | User permission, path |
| Storage tăng nhanh | Release không cleanup, website assets, proxy cache | Storage metrics, retention |
| Hash không khớp | File bị thay, sai path, redeploy hoặc manifest stale | Download lại, hash, audit |

### 15.1. Quy trình xử lý

1. Lưu URL, HTTP method, status, response body, thời gian và file hash.
2. Xác định Raw hosted/proxy/group và endpoint thực tế.
3. Kiểm tra quyền publisher/consumer và deployment policy.
4. Kiểm tra Content-Disposition, MIME và strict validation.
5. Kiểm tra reverse proxy body limit, timeout, method và TLS.
6. Nếu proxy, đối chiếu upstream, cache headers và remote logs.
7. Nếu group, kiểm tra path conflict và member order.
8. Download file từ member/hosted và so checksum.
9. Chỉ sửa policy/cache sau khi giữ evidence trước thay đổi.

## 16. Bài thực hành: chọn Raw hay format chuyên biệt

### Bài A — Installer nội bộ

1. Thiết kế Raw hosted path theo product/version/platform.
2. Tạo manifest có source commit, CI run và SHA-256.
3. Upload file và manifest bằng PUT.
4. Download bằng consumer account.
5. Kiểm tra digest và quyền.
6. Giải thích vì sao đây là use case Raw phù hợp.

### Bài B — Java dependency

1. Thiết kế Maven hosted.
2. So sánh với Raw chứa JAR/POM.
3. Thử Maven resolve.
4. Giải thích metadata/dependency semantics mà Raw không cung cấp.

### Bài C — Website tĩnh

1. Build website vào thư mục site.
2. Upload file vào Raw hosted.
3. Cấu hình Content-Disposition Inline theo policy.
4. Kiểm tra MIME và relative asset paths.
5. Tạo HTML có absolute URL tới host ngoài và quan sát request bypass Raw proxy.
6. Ghi giới hạn khi dùng Raw proxy mirror website.

### Bài D — Raw group conflict

1. Tạo hai Raw member trong lab, mỗi member có cùng path nhưng nội dung khác.
2. Tạo group với thứ tự member xác định.
3. Download path qua group và so checksum.
4. Đổi order trong lab rồi thử lại.
5. Giải thích vì sao Raw group không merge/conflict resolution.

### Tiêu chí PASS

| Tiêu chí | Bằng chứng |
|---|---|
| Decision | Giải thích Raw hay native format theo client/protocol |
| Layout | Path/version/naming convention |
| Publish | Upload vào hosted thành công |
| Consumer | Download đúng file theo quyền |
| Integrity | SHA-256/signature kiểm tra được |
| HTTP behavior | Content-Disposition và MIME đúng |
| Proxy | Hiểu cache và absolute URL không rewrite |
| Group | Hiểu member order và conflict behavior |
| Operations | Retention/backup/monitoring phù hợp |
| Security | Không lộ secret, active content được kiểm soát |

## 17. Câu hỏi tự kiểm tra

1. **Raw có đại diện protocol Maven/npm/Docker không?** Không; nó lưu/phục vụ file theo path HTTP.
2. **Khi nào chọn Raw hosted?** Khi publish file tĩnh/binary/website không cần package semantics.
3. **Raw proxy có rewrite URL trong HTML không?** Không; absolute URL có thể bypass Nexus proxy.
4. **Raw group giải quyết conflict bằng version không?** Không; trả nội dung khớp đầu tiên theo member order.
5. **Content-Disposition Attachment nghĩa gì?** Browser thường tải file xuống.
6. **Inline phù hợp use case nào?** Static site hoặc nội dung được duyệt để hiển thị.
7. **Strict Content Type Validation ảnh hưởng gì?** Có thể từ chối MIME không hợp lệ/không nhận diện.
8. **Upload Raw có thể dùng HTTP PUT không?** Có, tới path trong Raw hosted.
9. **Website nhiều file có transaction nguyên tử không?** Không; từng request file riêng, cần version path và pointer sau verify.
10. **SHA256SUMS chứng minh publisher đáng tin không?** Không; cần nguồn checksum/signature đáng tin.
11. **Raw proxy Firewall quét malware mọi file tùy ý không?** Không; coverage giới hạn theo catalog/registry được hỗ trợ.
12. **Raw có dependency resolution không?** Không tự động.
13. **Cùng path trong hai group member thì sao?** Member khớp đầu tiên theo thứ tự được trả về.
14. **Có nên bật redeploy cho mọi Raw release?** Không; ưu tiên path/version bất biến.
15. **Cần backup những gì?** Database, blob store và cấu hình theo phương pháp hỗ trợ; đồng thời giữ manifest/signature/build record.

## Tài liệu tham khảo chính thức

- [Sonatype – Raw Repositories](https://help.sonatype.com/en/raw-repositories.html): Raw hosted/proxy/group, website tĩnh, Content-Disposition, MIME validation và HTTP PUT.
- [Sonatype – Repository Types](https://help.sonatype.com/en/repository-types.html): hosted/proxy/group, cache age và group order.
- [Sonatype – Uploading Components](https://help.sonatype.com/en/uploading-components.html): privilege upload/read/browse và giới hạn upload vào hosted.
- [Sonatype – Browsing Repositories](https://help.sonatype.com/en/browsing-repositories.html): browse path, repository URL và quyền.
- [Sonatype – API Reference](https://help.sonatype.com/en/api-reference.html): quản trị repository, components và browse API.
- [Sonatype – Repository Management](https://help.sonatype.com/en/repository-management.html): quyền quản trị repository.

*Tên repository, hostname, path, version và checksum trong ví dụ là minh họa. Khả năng API, authentication, MIME validation, storage và retention phải được xác minh trên đúng Nexus version/edition. Raw không thay package registry chuyên biệt và không tự cung cấp semantic versioning, dependency resolution hay malware scanning tổng quát.*

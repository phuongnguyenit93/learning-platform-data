# Kiểm tra kiểu nội dung, checksum và quyền truy cập trong Nexus Raw Repository

## 1. Vì sao Raw repository cần quy tắc rõ ràng?

Một tổ chức dùng **Sonatype Nexus Repository** để phân phối thư viện Maven, npm, Docker và các artifact build. Nhưng không phải file nào cũng có package manager riêng. Pipeline có thể cần lưu file ZIP của ứng dụng, binary installer, firmware, source map, tài liệu phát hành, checksum, chữ ký, bundle cấu hình hoặc bộ dữ liệu kiểm thử.

Các file đó có thể được lưu trong **Raw repository**. Nexus cung cấp endpoint HTTP để upload, tải xuống và quản lý nội dung theo đường dẫn. Raw không tự hiểu cấu trúc nghiệp vụ của ZIP, firmware hay manifest. Người vận hành cần xác định **định dạng nội dung**, **checksum kỳ vọng** và **ai được phép đọc/ghi/xóa**.

Ví dụ, pipeline phát hành file:

~~~text
billing-api/2.4.0/billing-api-2.4.0-linux-amd64.tar.gz
~~~

Consumer tải file từ Nexus. Để tin cậy artifact, consumer cần biết file thuộc release nào, được tạo bởi pipeline nào, SHA-256 đã phê duyệt là gì và endpoint có yêu cầu xác thực hay không. Chỉ thấy HTTP 200 chưa đủ chứng minh byte đúng hoặc nguồn phát hành hợp lệ.

Bài thuộc chương **Kho Raw** trong module vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành. Đề bài trực tiếp là **kiểm tra kiểu nội dung, checksum và quyền truy cập**.

Sau bài này, bạn có thể:

1. Giải thích Raw repository lưu asset theo đường dẫn và khác repository có format package metadata ra sao.
2. Phân biệt Raw hosted, proxy và group, đồng thời chọn đúng endpoint cho upload/download.
3. Kiểm tra content type, filename, kích thước, checksum và metadata của artifact.
4. Tạo checksum SHA-256 độc lập và đối chiếu với checksum trong release manifest.
5. Phân quyền read, add/edit và delete phù hợp cho publisher, consumer và operator.
6. Kiểm tra anonymous access, HTTP authentication và quyền truy cập theo repository.
7. Thiết kế CI/CD upload/download có kiểm chứng, audit trail và xử lý lỗi.
8. Xây dựng quy trình retention, backup và điều tra khi checksum hoặc quyền truy cập không đúng.

> Hostname, repository name, path và file trong bài là ví dụ. Tên privilege, cấu hình HTTP client, giao diện quản trị và hành vi Raw có thể khác theo phiên bản Nexus Repository. Bài phân biệt checksum do Nexus ghi nhận với checksum kỳ vọng do pipeline hoặc hệ thống phát hành quản lý; không xem hai giá trị đó là cùng một bằng chứng.

## 2. Raw repository lưu gì?

### 2.1. Raw là format phân phối file theo path

Raw phù hợp với nội dung không cần package manager chuyên biệt để hiểu metadata. Một asset được đặt dưới một path, ví dụ:

~~~text
/releases/billing-api/2.4.0/linux-amd64/billing-api-2.4.0-linux-amd64.tar.gz
/releases/billing-api/2.4.0/linux-amd64/billing-api-2.4.0-linux-amd64.tar.gz.sha256
/releases/billing-api/2.4.0/release-manifest.json
/tools/agent/5.1.0/agent-windows-x64.zip
/firmware/device-x/rev-12/device-x.bin
~~~

Path là cách tổ chức và truy cập file. Nexus có thể lưu metadata asset như tên, kích thước, checksum và content type theo khả năng format/version. Nhưng Raw không tự hiểu file đầu tiên là release production, file thứ hai là firmware đã ký hay file thứ ba là manifest bắt buộc. Ý nghĩa đó cần được thống nhất bằng naming convention, manifest, pipeline và quyền truy cập.

### 2.2. Raw khác Maven, npm và Docker

| Đặc điểm | Raw | Maven/npm/Docker |
| --- | --- | --- |
| Cấu trúc nội dung | Path và file do publisher định nghĩa | Layout/API theo format |
| Metadata | Chủ yếu gắn với asset và cấu hình repository | Component/package/manifest theo chuẩn hệ sinh thái |
| Client | HTTP client, curl, wget, script | Maven/Gradle, npm, Docker CLI |
| Dependency resolution | Không tự resolve dependency theo package graph | Có metadata và resolver của format |
| Checksum | Có metadata checksum của asset; policy kỳ vọng cần quản lý rõ | Có cơ chế theo format/client, vẫn cần verification phù hợp |
| Group | Có thể cung cấp endpoint đọc tổng hợp Raw members | Tùy format và capability |
| Upload | HTTP request tới path hosted | API/endpoint upload theo format |

Dùng Raw khi nội dung thực sự là file phân phối theo path và consumer đã biết cách xử lý file. Nếu package là Maven artifact, npm package hoặc Docker image, dùng format chuyên biệt để có metadata và hành vi client đúng.

### 2.3. Những trường hợp dùng Raw hợp lý

- Release bundle gồm nhiều file build đã được kiểm thử.
- Binary không có package manager tương ứng.
- Firmware hoặc image thiết bị cần tải theo model/revision.
- Tài liệu phát hành, checksum và chữ ký.
- Tool nội bộ được pipeline phân phối cho runner.

Không nên dùng Raw để tạo package manager tự phát với naming/version/dependency không có quy tắc. Nếu số lượng file, metadata và dependency ngày càng phức tạp, xem xét format chuyên biệt hoặc catalog/artifact service có schema phù hợp.

## 3. Hosted, proxy và group trong Raw

### 3.1. Hosted: nơi publisher ghi artifact

Raw hosted lưu file do tổ chức phát hành. Ví dụ:

~~~text
raw-releases (hosted)
https://nexus.example.internal/repository/raw-releases/
~~~

CI có thể upload path:

~~~text
billing-api/2.4.0/billing-api-2.4.0-linux-amd64.tar.gz
~~~

Hosted là đích ghi phù hợp cho release nội bộ. Cần xác định deployment policy có cho phép ghi đè asset đã tồn tại hay không. Với release bất biến, nên cấu hình chống redeploy theo khả năng Nexus và quản lý quyền write hẹp.

### 3.2. Proxy: cache file từ nguồn HTTP bên ngoài

Raw proxy có thể truy cập nguồn remote HTTP/HTTPS phù hợp với cách nội dung được công bố. Ví dụ:

~~~text
raw-vendor-proxy
Remote storage:
https://downloads.vendor.example/releases/
~~~

Client có thể đọc qua Nexus thay vì gọi trực tiếp host bên ngoài. Khi file chưa cache hoặc cache cần được kiểm tra theo policy, Nexus có thể gọi upstream.

Raw proxy không biến nguồn remote thành một release nội bộ đã phê duyệt. Owner vẫn cần đánh giá vendor, TLS, quyền upstream, checksum/chữ ký và điều khoản phân phối.

### 3.3. Group: một endpoint đọc cho nhiều nguồn Raw

Một group ví dụ:

~~~text
raw-downloads (group)
  - raw-releases
  - raw-vendor-proxy
~~~

Consumer dùng một URL ổn định:

~~~text
https://nexus.example.internal/repository/raw-downloads/
~~~

Group hợp nhất các Raw member phù hợp để đọc. Nó không phải vùng upload tổng quát và không tự giải quyết collision path giữa các member. Nếu cùng path xuất hiện trong hosted và proxy với nội dung khác byte, cần kiểm tra group member, thứ tự và response thực tế của phiên bản Nexus. Không coi group là công cụ tự so hash hay tự chọn bản đã được phê duyệt.

~~~mermaid
flowchart LR
  CI["CI publisher"] -->|"HTTP upload"| H["raw-releases (hosted)"]
  User["Developer / deployment"] -->|"HTTP GET"| G["raw-downloads (group)"]
  G --> H
  G --> P["raw-vendor-proxy"]
  P --> U["Vendor HTTP source"]
~~~

| Nhu cầu | Repository/endpoint |
| --- | --- |
| CI publish release nội bộ | Raw hosted |
| Consumer tải release nội bộ và vendor | Raw group |
| Kiểm tra một nguồn remote | Raw proxy |
| Xác minh file đã publish | Hosted URL hoặc group URL theo mục đích |
| Xóa/cleanup | Quy trình operator có quyền và được phê duyệt |

## 4. Thiết kế path và naming convention

### 4.1. Một path cần trả lời được file thuộc về đâu

Ví dụ:

~~~text
/releases/<product>/<version>/<os>-<arch>/<filename>
~~~

Khi thiết kế path, thống nhất product/project, version release bất biến, operating system và architecture, filename/extension, phân biệt release/snapshot/nightly/beta/candidate, và vị trí manifest/checksum/signature nếu dùng.

Ví dụ đầy đủ:

~~~text
/releases/billing-api/2.4.0/linux-amd64/billing-api-2.4.0-linux-amd64.tar.gz
/releases/billing-api/2.4.0/linux-amd64/SHA256SUMS
/releases/billing-api/2.4.0/release-manifest.json
~~~

Không trộn file tạm của build vào path release chính thức. Dùng path riêng cho CI staging nếu cần, sau đó promote/copy bằng quy trình được duyệt.

### 4.2. Không dùng tên file làm bằng chứng nguồn gốc

Một file tên billing-api-2.4.0-linux-amd64.tar.gz không cho biết ai build, từ commit nào hay có nội dung đúng không. Manifest release nên lưu:

~~~json
{
  "product": "billing-api",
  "version": "2.4.0",
  "commit": "abc123def456",
  "pipelineRun": "release-8421",
  "files": [
    {
      "path": "linux-amd64/billing-api-2.4.0-linux-amd64.tar.gz",
      "size": 48123904,
      "sha256": "replace-with-approved-sha256"
    }
  ]
}
~~~

Các giá trị hash và commit là placeholder. Manifest nên được tạo trong pipeline phát hành và có kiểm soát truy cập/integrity. Nếu manifest nằm cùng nơi với file và cùng quyền ghi, tài khoản bị xâm nhập có thể thay cả hai; với yêu cầu assurance cao, ký manifest hoặc lưu digest ở hệ thống kiểm soát độc lập.

### 4.3. Tránh collision path

Nếu hai team upload cùng path, nội dung có thể cạnh tranh hoặc lần upload sau thất bại do deployment policy. Quy ước cần có owner và namespace, ví dụ:

~~~text
tools/platform/deploy-agent/5.1.0/...
tools/security/scanner/3.8.2/...
~~~

Không dựa vào thứ tự group để giải quyết xung đột path lâu dài. Xác định authoritative source, repository ownership và publisher identity trước khi công bố endpoint group.

## 5. Content type: file bytes và cách client hiểu response

### 5.1. Content-Type là gì?

HTTP Content-Type mô tả kiểu nội dung response:

| File | Content-Type thường gặp |
| --- | --- |
| JSON | application/json |
| ZIP | application/zip |
| TAR.GZ | application/gzip hoặc application/x-gzip tùy server |
| PDF | application/pdf |
| Binary tổng quát | application/octet-stream |
| Text | text/plain |

Giá trị chính xác phụ thuộc MIME mapping của server, tên file và cấu hình. Không suy luận file bytes đúng chỉ vì Content-Type hợp lý. Ngược lại, binary có Content-Type application/octet-stream không đồng nghĩa file bị hỏng.

### 5.2. Kiểm tra response header

Có thể xem headers từ Nexus:

~~~bash
curl --silent --show-error --head \
  https://nexus.example.internal/repository/raw-releases/releases/billing-api/2.4.0/linux-amd64/billing-api-2.4.0-linux-amd64.tar.gz
~~~

Quan sát HTTP status, Content-Type, Content-Length nếu được cung cấp, Last-Modified hoặc ETag nếu có, cache headers và redirect Location.

HEAD chỉ kiểm tra response headers của request HEAD. Một số proxy/upstream hoặc reverse proxy có thể xử lý HEAD khác GET; khi điều tra tải thật, thử GET một file nhỏ hoặc tải file vào thư mục kiểm thử rồi xác minh hash.

### 5.3. Content-Type không phải checksum

Content-Type là mô tả cách xử lý nội dung. Checksum là giá trị tính từ bytes. Hai file có cùng tên và Content-Type vẫn có thể có byte khác nhau.

Không dùng Content-Type làm allowlist bảo mật duy nhất. Nếu pipeline chỉ chấp nhận ZIP/TAR.GZ, hãy kiểm tra cả file format thực tế, checksum, nguồn build và nội dung archive trong môi trường kiểm tra phù hợp.

### 5.4. File extension và MIME mapping

Nếu file được tải với tên hoặc Content-Type sai, kiểm tra asset path/filename khi upload, HTTP response từ Nexus, mapping ở reverse proxy/CDN, client có tự suy luận MIME theo extension hay không, và file có bị trả về trang login/error HTML thay vì binary hay không.

Một lỗi phổ biến là file tải về có kích thước rất nhỏ vì thực chất là trang lỗi; curl vẫn ghi file nếu không dùng tùy chọn fail. Hãy kiểm tra status, kích thước và hash trước khi dùng artifact.

## 6. Checksum: kiểm tra byte có đúng không?

### 6.1. Checksum là gì?

Checksum là giá trị được tính từ nội dung file bằng thuật toán hash. SHA-256 tạo digest 256-bit, thường biểu diễn thành chuỗi hex 64 ký tự.

Nếu hai file có cùng SHA-256, xác suất chúng khác byte nhưng cùng digest là cực nhỏ trong use case thông thường; SHA-256 phù hợp để kiểm tra integrity. Tuy nhiên, checksum tự nó **không xác thực nguồn gốc** nếu người tấn công có thể thay cả file lẫn checksum đi kèm.

### 6.2. Tạo SHA-256 trên Linux

~~~bash
sha256sum billing-api-2.4.0-linux-amd64.tar.gz
~~~

Kết quả minh họa:

~~~text
<sha256-value>  billing-api-2.4.0-linux-amd64.tar.gz
~~~

Giữ lại giá trị thực từ file đã được tạo và kiểm tra trong pipeline. Không chép placeholder vào manifest phát hành.

### 6.3. Tạo SHA-256 trên PowerShell

~~~powershell
Get-FileHash .\billing-api-2.4.0-linux-amd64.tar.gz -Algorithm SHA256
~~~

PowerShell trả Algorithm, Hash và Path. So sánh chuỗi hash sau khi chuẩn hóa chữ hoa/thường và bỏ khoảng trắng không liên quan. Không so sánh chỉ dựa trên tên file.

### 6.4. Tính checksum độc lập ở hai phía

Một quy trình đơn giản:

1. CI build file và tính SHA-256 trước upload.
2. CI lưu hash trong release manifest hoặc metadata được bảo vệ.
3. CI upload file lên Raw hosted.
4. Consumer tải file qua Raw group hoặc hosted.
5. Consumer tính SHA-256 trên file tải về.
6. So hash với giá trị đã phê duyệt từ kênh tin cậy.
7. Nếu khác, dừng triển khai và điều tra.

~~~mermaid
flowchart TD
  A["Build artifact"] --> B["Tính SHA-256 tại CI"]
  B --> C["Lưu release manifest có kiểm soát"]
  C --> D["Upload vào Raw hosted"]
  D --> E["Consumer tải qua Nexus"]
  E --> F["Tính SHA-256 lần hai"]
  F --> G{"Digest có khớp?"}
  G -->|"Có"| H["Cho phép bước deploy tiếp theo"]
  G -->|"Không"| I["Dừng; giữ file/log và điều tra"]
~~~

Tính hash tại client và so với manifest độc lập giúp phát hiện lỗi truyền tải hoặc thay đổi nội dung. Nếu attacker kiểm soát cả file và manifest, phải bổ sung chữ ký số hoặc provenance được bảo vệ riêng.

## 7. Nexus checksum metadata và checksum sidecar khác nhau

### 7.1. Nexus có thể ghi nhận checksum asset

Nexus lưu metadata của asset, trong đó có thể có checksum tính trên nội dung đã lưu, tùy repository format/version và API được dùng. Các thông tin đó hữu ích cho quản trị và kiểm tra dữ liệu trong repository.

Tuy nhiên, không mặc định Nexus sẽ từ chối mọi upload Raw chỉ vì file không khớp SHA-256 do pipeline kỳ vọng. Muốn bảo đảm release đúng, pipeline cần tự tính và so hash, hoặc dùng cơ chế validation/verification được tổ chức triển khai rõ ràng.

### 7.2. Checksum sidecar

Một số hệ thống phát hành phân phối file:

~~~text
billing-api.tar.gz
billing-api.tar.gz.sha256
~~~

Nội dung sidecar có thể là:

~~~text
<sha256-value>  billing-api.tar.gz
~~~

Sidecar là một file bình thường trong Raw repository nếu được upload. Không phải mọi client tự động đọc nó, và Nexus không nhất thiết tự xác minh quan hệ giữa hai file chỉ vì tên sidecar có đuôi .sha256.

Consumer cần tải cả hai file và chạy công cụ kiểm tra. Ví dụ Linux:

~~~bash
sha256sum --check billing-api.tar.gz.sha256
~~~

Nếu sidecar có định dạng khác, dùng cú pháp phù hợp với định dạng thực tế. Không xem kết quả pass là đủ nếu sidecar và binary cùng đến từ một nguồn không tin cậy mà không có chữ ký/provenance.

### 7.3. Checksum khác chữ ký số

| Cơ chế | Chứng minh chính | Giới hạn |
| --- | --- | --- |
| SHA-256 | Byte tải về khớp digest tham chiếu | Không tự xác định ai tạo digest |
| Checksum sidecar | File khớp digest trong sidecar | Sidecar có thể bị thay cùng file |
| Chữ ký số | Digest/manifest được ký bởi private key tương ứng public key tin cậy | Cần quản lý key và trust distribution |
| Provenance/attestation | Liên kết artifact với build process, source và identity | Cần bảo vệ hệ thống phát hành/attestation |

Với release quan trọng, kết hợp checksum với chữ ký hoặc attestation theo chính sách supply chain. Private signing key không nằm trong Raw repository công khai và không nằm trong cùng quyền ghi với publisher thông thường.

## 8. Upload Raw asset bằng HTTP

### 8.1. Upload vào hosted

Raw hosted thường nhận file bằng HTTP PUT tới path asset theo endpoint repository. Ví dụ:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --upload-file billing-api-2.4.0-linux-amd64.tar.gz \
  "https://nexus.example.internal/repository/raw-releases/releases/billing-api/2.4.0/linux-amd64/billing-api-2.4.0-linux-amd64.tar.gz"
~~~

Đây là mẫu minh họa cho HTTP Basic credentials. Không dùng giá trị secret thật trong shell history hoặc log. Trong CI, ưu tiên secret masking và credential injection phù hợp runner; tránh bật shell tracing khi có credential.

Cần xác nhận URL là Raw hosted, path nằm dưới repository path, user có quyền upload, deployment policy cho phép path, file đã được kiểm tra checksum và reverse proxy hỗ trợ request body/kích thước file.

### 8.2. Upload sidecar và manifest

Có thể upload checksum và manifest như asset riêng:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --upload-file billing-api-2.4.0-linux-amd64.tar.gz.sha256 \
  "https://nexus.example.internal/repository/raw-releases/releases/billing-api/2.4.0/linux-amd64/billing-api-2.4.0-linux-amd64.tar.gz.sha256"
~~~

Sau đó upload release manifest vào cùng version path. Nếu manifest chứa checksum, tạo manifest sau khi đã xác định đúng file bytes; bảo vệ hoặc ký manifest nếu cần assurance cao.

### 8.3. Kiểm tra upload

~~~bash
curl --fail --silent --show-error --head \
  "https://nexus.example.internal/repository/raw-releases/releases/billing-api/2.4.0/linux-amd64/billing-api-2.4.0-linux-amd64.tar.gz"
~~~

Tiếp theo tải lại file và so SHA-256. HEAD thành công chỉ cho thấy server trả headers cho asset, chưa chứng minh nội dung download byte-for-byte khớp.

### 8.4. PUT, POST và path semantics

Raw upload thường dùng PUT theo đường dẫn repository, nhưng endpoint và cách xử lý phụ thuộc loại repository/version. Không chuyển hướng tùy tiện sang POST hoặc REST API component upload của Maven khi repository là Raw. Dùng tài liệu Raw format của Nexus và thử endpoint với file lab.

Path trong URL cần encode đúng các ký tự đặc biệt. Không để filename/path chứa slash ngoài ý muốn hoặc ký tự khiến reverse proxy/Nexus chuẩn hóa sang asset khác. Giữ naming convention đơn giản, chuẩn hóa trước upload.

## 9. Download và xác minh asset

### 9.1. Download qua group

~~~bash
curl --fail --location --silent --show-error \
  --output billing-api.tar.gz \
  "https://nexus.example.internal/repository/raw-downloads/releases/billing-api/2.4.0/linux-amd64/billing-api-2.4.0-linux-amd64.tar.gz"
~~~

Tùy repository có yêu cầu authentication hay không, client cần credential read phù hợp. Không dùng --insecure để bỏ qua TLS certificate validation trong production.

### 9.2. Kiểm tra status và file size

~~~bash
test -s billing-api.tar.gz
sha256sum billing-api.tar.gz
file billing-api.tar.gz
tar -tzf billing-api.tar.gz
~~~

test -s kiểm tra file không rỗng; sha256sum tính digest; file nhận diện kiểu nội dung theo magic/heuristic; tar -tzf liệt kê nội dung archive mà không giải nén ra hệ thống.

Các lệnh trên chỉ là bước kiểm tra cơ bản. Archive không tin cậy cần được kiểm tra path traversal, symlink, file size expansion và nội dung trước khi giải nén/chạy. Không chạy installer/binary chỉ vì checksum khớp với sidecar chưa được xác thực nguồn.

### 9.3. Kiểm tra redirect và domain

Raw proxy/upstream hoặc reverse proxy có thể redirect. Khi sử dụng --location, ghi nhận đích cuối cùng và xác minh host. Kiểm tra redirect có sang HTTPS không, host đích có nằm trong trust boundary không, credential có thể bị gửi sang host khác không, Content-Length/Content-Type/hash có phù hợp không và redirect có làm mất path/authorization cần thiết không.

Không đặt credential vào URL để tiện xử lý redirect.

## 10. Quyền truy cập: read, upload và delete

### 10.1. Ba hành động khác nhau

| Hành động | Ý nghĩa | Danh tính phù hợp |
| --- | --- | --- |
| Read/Browse | Tải asset hoặc xem metadata | Consumer/deployment runner |
| Add/Edit/Upload | Tạo asset hoặc thay đổi nội dung theo policy | CI publisher |
| Delete | Xóa asset hoặc component | Operator/retention service được duyệt |

Tên privilege chính xác phụ thuộc Nexus version và repository format. Hãy kiểm tra privilege thực tế trong Security/Privileges và thử bằng account lab. Không chỉ tạo role với tên dễ hiểu rồi giả định role có quyền.

### 10.2. Role theo trách nhiệm

| Role | Raw repository | Quyền gợi ý |
| --- | --- | --- |
| raw-release-reader | raw-downloads group | Read/Browse |
| billing-release-publisher | raw-releases hosted | Upload trong phạm vi được giao theo quyền Nexus |
| vendor-cache-reader | raw-vendor-proxy | Read |
| raw-retention-operator | repository được quản lý | Delete theo quy trình |
| nexus-admin | Nexus system | Chỉ nhóm vận hành được ủy quyền |

Nếu Nexus chỉ cung cấp privilege ở mức repository thay vì path-specific trong cấu hình đang dùng, không giả định có thể giới hạn một publisher vào một thư mục con bằng role. Khi đó, tạo hosted repository riêng theo team/product hoặc bổ sung kiểm soát ở API gateway/pipeline để chia phạm vi.

### 10.3. Anonymous access

Raw repository có thể được công bố cho truy cập ẩn danh nếu chính sách cho phép. Trước khi bật, xác định nội dung có thật sự public không: file có chứa license nội bộ/config/debug symbols/dữ liệu nhạy cảm không; release có embargo hoặc chưa duyệt không; group có member private khác không; anonymous privilege áp dụng phạm vi nào; direct URL hosted/proxy có bị public ngoài ý muốn không.

Thử từ client không có credential hoặc HTTP credential store sạch. Một máy developer tải được file chưa chứng minh file public vì browser/curl có thể đang dùng credential đã lưu.

### 10.4. Test phân quyền âm tính

| Test | Identity | Hành động | Kỳ vọng |
| --- | --- | --- | --- |
| A | Consumer | Download release đã duyệt | Thành công |
| B | Consumer | Upload file mới | Bị từ chối |
| C | Publisher | Upload vào hosted được giao | Thành công |
| D | Publisher | Delete release cũ | Bị từ chối nếu không được giao quyền |
| E | Anonymous | Download file private | Bị từ chối |
| F | Operator | Xóa asset theo change được duyệt | Thành công và có audit evidence |

Các kỳ vọng phải khớp policy thật. Thực hiện negative test trên lab hoặc repository thử nghiệm, không thử xóa asset production.

## 11. Authentication và bí mật trong CI

### 11.1. Client-to-Nexus credentials

Upload/download có thể sử dụng user/password, token hoặc reverse proxy authentication tùy cấu hình. Tách identity: consumer token chỉ đọc; publisher token chỉ upload repository được giao; operator credentials chỉ dùng quản trị/xóa khi cần; upstream credentials chỉ dùng bởi Nexus proxy nếu remote yêu cầu.

Không dùng admin account cho curl trong CI.

### 11.2. Không lộ token trong shell

~~~bash
: "$NEXUS_USER"
: "$NEXUS_TOKEN"
~~~

Đây chỉ kiểm tra biến đã có giá trị, không in secret. Đừng dùng lệnh echo token, bật set -x quanh lệnh có credential hoặc ghi toàn bộ environment vào artifact build.

Trong CI:

1. Lưu secret trong secret manager/credential store.
2. Chỉ inject vào job cần thiết.
3. Mask log và tránh command line exposure khi runner hiển thị process arguments.
4. Thu hồi/rotate token theo chu kỳ và khi nghi lộ.
5. Kiểm tra access log theo identity mà không lưu credential.
6. Không đưa token vào release manifest, checksum file hoặc archive.

### 11.3. Reverse proxy và HTTP authentication

Nếu Nexus nằm sau reverse proxy, xác nhận proxy chuyển tiếp Authorization theo thiết kế, không cache response private thành public và không làm rò credential giữa host. TLS cần được xác minh từ client tới endpoint công khai; nếu có TLS termination và hop nội bộ, bảo vệ cả đoạn theo kiến trúc tổ chức.

Một 401 có thể là client chưa xác thực; 403 là identity không được phép; 404 có thể che tài nguyên không tồn tại hoặc không được phép tùy policy và cấu hình. Đối chiếu Nexus log để biết nguyên nhân.

## 12. Checksum, manifest và chữ ký trong pipeline release

### 12.1. Một release manifest có cấu trúc

~~~json
{
  "schemaVersion": 1,
  "product": "billing-api",
  "version": "2.4.0",
  "source": {
    "commit": "abc123def456",
    "pipeline": "release-8421"
  },
  "artifacts": [
    {
      "path": "linux-amd64/billing-api-2.4.0-linux-amd64.tar.gz",
      "mediaType": "application/gzip",
      "size": 48123904,
      "sha256": "replace-with-real-approved-digest"
    }
  ]
}
~~~

Manifest giúp consumer và hệ thống audit biết file nào thuộc release. Size, media type và path hỗ trợ sanity check. Digest phải được tính từ file thật sau khi hoàn thành build.

### 12.2. Thứ tự tạo và upload

1. Build artifact từ source đã review.
2. Chạy test, scan và tạo SBOM/provenance theo policy.
3. Tính SHA-256 cho từng file.
4. Sinh manifest từ danh sách file và digest.
5. Ký manifest hoặc attestation nếu yêu cầu.
6. Upload artifact, sidecar, manifest và signature vào Raw hosted.
7. Tải lại từng asset qua endpoint consumer.
8. Tính hash phía consumer/runner và so với manifest đã được xác thực.
9. Chỉ promote/deploy khi toàn bộ kiểm tra đạt.
10. Lưu record release gồm version, path, digest, key ID và pipeline run.

### 12.3. Xử lý khi checksum không khớp

Khi hash khác, dừng deploy hoặc publish tiếp; giữ file tải về và file gốc trong vùng điều tra có quyền truy cập hạn chế; ghi endpoint, path, thời điểm, identity, status và response headers; tính lại hash trên file gốc và file tải về; kiểm tra collision path, redeploy, reverse proxy cache, transfer failure và nguồn group member; đối chiếu manifest/chữ ký/provenance từ kênh tin cậy.

Không đơn giản upload lại đè file cùng path. Nếu release đã được tiêu thụ, phát hành version mới hoặc hành động thu hồi theo policy.

## 13. Retention, cleanup và backup

### 13.1. Raw path không tự cho biết file còn được dùng không

Một file cũ trong Raw repository có thể được deployment đang chạy tham chiếu, quy trình rollback sử dụng, bản cài client cũ cần tải lại, audit/điều tra sự cố giữ làm bằng chứng hoặc release branch còn được hỗ trợ.

Không dọn chỉ dựa vào Last-Modified hoặc lượt download thấp. Cần mapping artifact path với owner, consumer và retention period.

### 13.2. Quy tắc retention

| Nội dung | Chính sách gợi ý |
| --- | --- |
| Release production | Giữ theo vòng đời hỗ trợ/rollback/audit |
| Nightly build | TTL ngắn hơn, có owner |
| CI temporary artifacts | Cleanup sau khi hết thời hạn review |
| Vendor binaries | Giữ theo license và quyền phân phối |
| Firmware | Theo thiết bị, phiên bản triển khai và rollback |
| Checksum/manifest/signature | Giữ cùng thời gian với artifact tương ứng |
| Evidence sự cố | Legal/security hold nếu có |

Nếu dùng cleanup policy, kiểm tra policy có tương thích Raw repository và path semantics không. Không giả định cleanup rule của Maven component áp dụng giống hệt Raw. Thử trên repository lab trước khi chạy trên release store.

### 13.3. Backup và khôi phục

Backup Nexus phải xét tính nhất quán của database/metadata, blob store và cấu hình repository theo kiến trúc và phiên bản. Với Raw, tên path giúp tìm file nhưng không thay thế metadata cần để Nexus phục vụ asset đúng.

Sau restore, kiểm tra repository/blob store Online; path asset đại diện có thể đọc; kích thước và SHA-256 khớp manifest backup; role/read/write policy được khôi phục; anonymous access không bị mở rộng; endpoint group/proxy trỏ đúng member/upstream; consumer tải được file qua URL đã công bố.

Không coi backup thành công là bằng chứng restore thành công. Thử khôi phục định kỳ trong môi trường tách biệt.

## 14. Troubleshooting Raw repository

| Triệu chứng | Nguyên nhân cần kiểm tra | Bằng chứng |
| --- | --- | --- |
| Upload trả 401 | Credential không hợp lệ hoặc thiếu authentication | Auth configuration và identity |
| Upload trả 403 | User thiếu add/edit privilege hoặc policy từ chối | Role, privilege và repository |
| Upload trả 404 | Sai tên repository/path hoặc endpoint không phải hosted | URL, repository type và log |
| Upload trả 405 | HTTP method/endpoint không được hỗ trợ như đang gọi | Raw format docs, request method |
| Upload trả 409 hoặc lỗi redeploy | Asset path đã tồn tại/deployment policy | Asset hiện có và policy |
| Upload timeout/413 | Reverse proxy body limit, timeout hoặc file quá lớn | Proxy/Nexus logs và request size |
| Download trả 404 | Sai path, asset chưa upload, group thiếu member | Browse, hosted/proxy/group và URL |
| Download trả HTML thay vì binary | Trang login/error hoặc proxy route sai | Status, Content-Type, file size |
| Content-Type không như mong muốn | MIME mapping hoặc extension/response config | HEAD/GET headers và file signature |
| SHA-256 khác | File thay đổi, sai release, proxy cache hoặc truyền tải | Hash hai phía, manifest và log |
| Checksum sidecar không verify | Sidecar sai format hoặc khác file | Nội dung sidecar và lệnh verify |
| Consumer tải được nhưng không nên được phép | Anonymous role hoặc credential cache rộng | Test không credential, RBAC |
| Hosted đúng nhưng group khác byte | Path collision/member/routing/cache | Download từng member và group |
| Cache hit được, cache miss lỗi | Upstream DNS/TLS/auth/timeout | Proxy config, upstream response |
| Restore trả 404/byte khác | Blob/metadata/config chưa nhất quán | Restore logs, path, checksum và repository state |

### 14.1. Thu thập thông tin mà không lộ bí mật

Ghi Nexus version và repository name/type; path asset đã bỏ dữ liệu nhạy cảm; HTTP method/status; timestamp và request ID nếu có; Content-Type, Content-Length và ETag; identity/service account ID theo policy; SHA-256 ở publisher và consumer; Nexus/reverse proxy logs đã lọc Authorization/cookie; cache hit/miss và upstream nếu là proxy.

Không ghi password, access token, Authorization header đầy đủ hoặc private key. Khi chia sẻ log, loại bỏ userinfo trong URL.

### 14.2. Quy trình khoanh vùng

1. Kiểm tra URL và repository type.
2. Kiểm tra account/role với cùng request.
3. Xác nhận path và asset có trong hosted/proxy.
4. Tải trực tiếp từ repository member nếu có quyền.
5. Tải qua group và so hash.
6. Xem content type, length và redirect.
7. Nếu proxy, thử cache miss trong lab và kiểm tra upstream.
8. Sửa một nguyên nhân đã xác định, sau đó lặp lại cùng test.
9. Ghi root cause và thay đổi cấu hình.

## 15. Bài thực hành: phát hành và xác minh một Raw artifact

### 15.1. Bối cảnh lab

Nexus lab đã có:

~~~text
raw-releases (hosted)
raw-vendor-proxy (proxy)
raw-downloads (group)
~~~

Một CI job tạo file:

~~~text
demo-agent-1.3.0-linux-amd64.tar.gz
~~~

Mục tiêu là upload vào hosted, tải qua group, kiểm tra content type/size/checksum và phân quyền publisher/consumer.

### 15.2. Phần A — Tạo artifact và checksum

Trên Linux lab, tạo archive mẫu từ dữ liệu không nhạy cảm:

~~~bash
mkdir -p demo-agent
printf 'training artifact\n' > demo-agent/README.txt
tar -czf demo-agent-1.3.0-linux-amd64.tar.gz demo-agent
sha256sum demo-agent-1.3.0-linux-amd64.tar.gz
~~~

Ghi lại SHA-256 và kích thước file. Tạo manifest nhỏ chứa product/version/path/hash. Không ghi hash placeholder vào manifest thật.

### 15.3. Phần B — Upload vào Raw hosted

Sử dụng publisher identity được cấp trong lab:

~~~bash
curl --fail --show-error \
  --user "$NEXUS_USER:$NEXUS_TOKEN" \
  --upload-file demo-agent-1.3.0-linux-amd64.tar.gz \
  "https://nexus.example.internal/repository/raw-releases/releases/demo-agent/1.3.0/linux-amd64/demo-agent-1.3.0-linux-amd64.tar.gz"
~~~

Không in token, không bật shell trace. Xác nhận asset xuất hiện trong hosted và request status thành công.

Upload manifest/checksum vào path release tương ứng. Ghi lại người publish và CI run.

### 15.4. Phần C — Download qua group

Với consumer identity:

~~~bash
curl --fail --location --silent --show-error \
  --output downloaded.tar.gz \
  "https://nexus.example.internal/repository/raw-downloads/releases/demo-agent/1.3.0/linux-amd64/demo-agent-1.3.0-linux-amd64.tar.gz"
~~~

Tính lại hash:

~~~bash
sha256sum downloaded.tar.gz
~~~

So với hash tại bước build và manifest đã được phê duyệt. Kiểm tra size, file type và liệt kê archive mà không giải nén.

### 15.5. Phần D — Kiểm tra quyền

Dùng các identity lab:

| Test | Identity | Hành động | Kết quả mong muốn |
| --- | --- | --- | --- |
| A | Consumer | Download qua group | Thành công |
| B | Consumer | Upload vào hosted | Bị từ chối |
| C | Publisher | Upload vào hosted được giao | Thành công |
| D | Publisher | Delete release | Bị từ chối nếu không có quyền |
| E | Anonymous | Download file private | Bị từ chối |
| F | Operator | Kiểm tra metadata/log | Theo quyền được cấp |

Chạy negative test trong lab, không xóa asset production.

### 15.6. Phần E — Tạo lỗi kiểm chứng

Trong môi trường lab, thử download sai path để quan sát 404; dùng account read-only để upload; tải file với checksum tham chiếu cố ý sai để xác nhận pipeline dừng; upload lại path đã tồn tại để quan sát deployment policy; dùng group làm đích upload và ghi nhận hành vi; kiểm tra Content-Type và kích thước khi request thành công và thất bại.

Sau mỗi test, ghi status, timestamp, repository/path và log đã lọc secret.

### 15.7. Mẫu phiếu bằng chứng

~~~text
Nexus version:
Repository name/type:
Public endpoint:
Asset path:
Filename:
Content-Type:
Content-Length:
Publisher identity:
Consumer identity:
HTTP upload status:
HTTP download status:
SHA-256 before upload:
SHA-256 after download:
Manifest verification:
Signature/attestation (nếu có):
Read privilege result:
Upload privilege result:
Delete negative test:
Group member/source:
Root cause (nếu có lỗi):
Corrective action:
Reviewer/owner:
~~~

### 15.8. Checklist nghiệm thu

| Hạng mục | Bằng chứng đạt |
| --- | --- |
| Đúng format | Raw hosted/proxy/group được xác nhận |
| Path rõ ràng | Có product/version/platform/filename |
| Content type được kiểm tra | HEAD/GET headers và file type |
| Kích thước hợp lý | Content-Length và file local được đối chiếu |
| Checksum độc lập | SHA-256 trước và sau tải khớp |
| Sidecar/manifest đúng | Digest được tạo từ artifact thật |
| Nguồn tin cậy | Pipeline/commit/owner được ghi nhận |
| Upload đúng endpoint | Publisher dùng hosted |
| Download đúng endpoint | Consumer dùng group hoặc endpoint đọc đã duyệt |
| RBAC đúng | Read, upload, delete tách theo nhiệm vụ |
| Anonymous policy đúng | Thử từ client không credential |
| Không lộ secret | Log và manifest không chứa token/private key |
| Retention/backup có owner | Có thời hạn, rollback và restore test |
| Troubleshooting có bằng chứng | Status, path, log, hash và root cause |

## 16. Câu hỏi tự đánh giá

1. Raw repository phù hợp loại artifact nào và khi nào nên dùng format chuyên biệt?
2. Hosted, proxy và group có vai trò gì trong luồng Raw?
3. Vì sao group không phải đích upload mặc định?
4. Content-Type có chứng minh bytes của file là đúng không?
5. SHA-256 do Nexus ghi nhận khác checksum kỳ vọng từ pipeline ở điểm nào?
6. Vì sao checksum sidecar không tự xác thực publisher?
7. Khi nào nên ký release manifest thay vì chỉ lưu SHA-256?
8. Tại sao publisher không nên có delete privilege mặc định?
9. Làm thế nào xác định download thành công là từ anonymous access hay credential đã lưu?
10. Nếu cùng path có trong hosted và proxy với hash khác nhau, cần điều tra gì?
11. Vì sao HEAD thành công chưa chứng minh GET tải đúng file?
12. Khi restore Nexus, cần kiểm tra những gì ngoài việc asset xuất hiện trong Browse?

**Tiêu chí hoàn thành:** người học phân biệt được Raw hosted/proxy/group, tổ chức path và content type rõ ràng, tính và đối chiếu SHA-256 độc lập, phân biệt checksum với chữ ký/provenance, cấu hình quyền read/upload/delete tối thiểu, đồng thời chứng minh upload/download qua Nexus bằng HTTP status, metadata, log và hash trong quy trình CI/CD có thể tái lập.

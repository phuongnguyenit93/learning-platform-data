# Tổ chức đường dẫn và quy ước phiên bản cho tệp phân phối

> **Chương:** Kho Raw. **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành, gồm hosted/proxy/group repository, Maven, npm, Docker registry, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## 1. Bài toán và mục tiêu

Một nhóm nền tảng dùng Nexus để phân phối các tệp không tuân theo định dạng package chuyên biệt: CLI binary, bộ cài đặt, tài liệu tĩnh, file cấu hình mẫu, firmware, model, archive dữ liệu và bundle triển khai. Sau vài tháng, kho có các tên khó hiểu như release.zip, release-final.zip, latest.tar.gz và linux.zip. Không ai biết file thuộc ứng dụng nào, phiên bản nào đã phát hành, nền tảng nào tương thích hoặc file nào được phép xóa.

Raw repository lưu trữ và phân phối tệp tùy ý qua HTTP. Nó **không tự áp đặt tọa độ và version** như Maven, NuGet hay npm. Đội ngũ cần tự định nghĩa path, tên file, version, metadata và retention để giữ kho có thể tìm kiếm, kiểm chứng và vận hành lâu dài.

Sau bài này, người học có thể:

1. Phân biệt Raw repository với repository có package coordinates.
2. Thiết kế layout có namespace, sản phẩm, kênh phát hành, version và platform.
3. Đặt tên version cho release, prerelease, nightly và build nội bộ.
4. Phát hành nhiều tệp liên quan cùng manifest, checksum và chữ ký.
5. Upload/download qua HTTP PUT/GET và kiểm tra status/nội dung.
6. Thiết kế quyền theo path, content selector, group member order và retention.
7. Tránh ghi đè release, xử lý rollback và làm sạch artifact theo owner/lifecycle.

Hostname, repository và package trong bài là ví dụ; thay bằng quy ước được tổ chức phê duyệt.

## 2. Raw repository lưu gì và không tự hiểu điều gì?

Raw là format dành cho nội dung tệp tùy ý. Một Raw hosted repository nhận file theo đường dẫn HTTP PUT và cung cấp file qua URL repository. Ví dụ:

```text
https://nexus.example.internal/repository/raw-releases/
```

Nếu upload file tới path tools/agent/2.4.1/linux-amd64/agent.tar.gz, URL tải tương ứng là:

```text
https://nexus.example.internal/repository/raw-releases/tools/agent/2.4.1/linux-amd64/agent.tar.gz
```

Nexus hiểu format raw, content path và asset; nó không tự hiểu tools, agent, 2.4.1 hay linux-amd64 có nghĩa gì trong nghiệp vụ. Đây là quy ước của đội sở hữu kho.

| Khả năng | Raw repository | Maven/NuGet/npm |
| --- | --- | --- |
| Tệp tùy ý | Có | Bị chi phối bởi cấu trúc/metadata format |
| Package coordinates/ID/version | Do tổ chức biểu diễn trong path/tên/manifest | Có mô hình package riêng |
| Tìm kiếm metadata nghiệp vụ | Cần quy ước, naming hoặc catalog ngoài | Có thể dựa vào metadata format |
| Upload HTTP PUT tới path | Có hỗ trợ cho Raw hosted | Không phải cách upload phổ quát cho mọi format |
| Tự resolve dependency | Không | Tùy package manager/format |
| Version immutability | Phải thiết kế bằng policy/quyền/CI | Có cơ chế version riêng, vẫn cần policy |

**Hệ quả:** với Raw, path là một phần của API phân phối. Thay đổi folder hoặc filename có thể phá link được dùng bởi installer, script, tài liệu, CDN hoặc pipeline downstream.

### 2.1. Chọn loại repository

- **Raw hosted:** nơi tổ chức publish file do mình sở hữu; phù hợp release binary và tài liệu đã duyệt.
- **Raw proxy:** proxy static website hoặc directory structure qua HTTP(S), ví dụ archive từ upstream. Nội dung được proxy mà không sửa HTML hay rewrite absolute URL.
- **Raw group:** hợp nhất nhiều Raw repository. Khi client hỏi một path, Nexus kiểm tra member theo thứ tự và trả nội dung khớp đầu tiên; Raw group không tự giải quyết xung đột giữa member.

Raw proxy phù hợp nguồn static file, nhưng không phải scanner tổng quát cho mọi binary tùy ý. Sonatype lưu ý Repository Firewall của Raw proxy chỉ bao phủ open-source component từ registry được hỗ trợ và có trong catalog; không phải dịch vụ malware scanning cho bất kỳ file nào. Xem [Raw Repositories](https://help.sonatype.com/en/raw-repositories.html).

## 3. Thiết kế layout đường dẫn

Một layout tốt phải trả lời từ URL: tệp thuộc team/sản phẩm nào, release channel nào, version/build nào, platform/architecture nào, và file là binary, archive, checksum, signature hay metadata.

### 3.1. Layout đề xuất

```text
<namespace>/<product>/<channel>/<version>/<platform>/<filename>
```

Ví dụ:

```text
acme/desktop-agent/stable/2.4.1/windows-x64/agent-2.4.1-windows-x64.zip
acme/desktop-agent/stable/2.4.1/linux-x64/agent-2.4.1-linux-x64.tar.gz
acme/desktop-agent/stable/2.4.1/linux-arm64/agent-2.4.1-linux-arm64.tar.gz
acme/desktop-agent/beta/2.5.0-rc.2/linux-x64/agent-2.5.0-rc.2-linux-x64.tar.gz
acme/desktop-agent/nightly/2026.11.30.1452/linux-x64/agent-nightly-2026.11.30.1452.tar.gz
```

| Tầng | Ví dụ | Quy tắc |
| --- | --- | --- |
| Namespace/team | acme, payments, research | Tên ổn định; tránh tên cá nhân hoặc sprint |
| Product/project | desktop-agent, payment-connector | Một định danh nhất quán |
| Channel | stable, beta, nightly | Phân biệt độ ổn định và lifecycle |
| Version/build | 2.4.1, 2.5.0-rc.2, 2026.11.30.1452 | Không trộn version sản phẩm với build ID |
| Platform | linux-x64, linux-arm64, windows-x64 | Vocabulary chuẩn; phân biệt OS/CPU/ABI khi cần |
| Filename | agent-2.4.1-linux-x64.tar.gz | Tự mô tả; tránh final/final2/latest làm version |

Nếu file độc lập platform, ví dụ PDF hướng dẫn, có thể dùng all hoặc bỏ tầng platform. Không tạo thư mục không có ý nghĩa chỉ để mọi sản phẩm trông giống nhau.

### 3.2. Quy tắc path an toàn

- Dùng chữ thường thống nhất; quy định cách dùng dấu gạch nối và dấu chấm.
- Tránh khoảng trắng, ký tự điều khiển và ký tự đặc biệt trong URL nếu không có quy tắc encode thống nhất.
- Không dùng .., đường dẫn tuyệt đối hoặc tên file do người dùng nhập trực tiếp mà chưa normalize/validate.
- Không đưa token, email cá nhân, tên máy, IP nội bộ nhạy cảm hoặc bí mật vào URL; URL có thể xuất hiện trong log/proxy history.
- Tránh path quá sâu hoặc filename quá dài gây lỗi trên client, CDN, filesystem hoặc công cụ đóng gói.
- Nếu có Unicode, quy định normalization và encoding giữa producer/consumer; ưu tiên ASCII cho artifact path liên hệ thống.
- Không thay nội dung release đã phát hành ở cùng path; tăng version hoặc build ID để tạo path mới.

**Một path chỉ nên có một ý nghĩa trong suốt vòng đời của nó.**

## 4. Quy ước version cho release và build

Raw không ép buộc SemVer, CalVer hay scheme khác. Chọn cách phù hợp với lifecycle sản phẩm và ghi thành quy ước nhóm.

### 4.1. Release ổn định: Semantic Versioning

Nếu artifact có version tương thích theo API, SemVer thường hữu ích:

```text
MAJOR.MINOR.PATCH
2.4.1
```

- **MAJOR:** thay đổi không tương thích.
- **MINOR:** thêm chức năng tương thích ngược.
- **PATCH:** sửa lỗi tương thích ngược.

Prerelease có thể dùng suffix:

```text
2.5.0-alpha.1
2.5.0-beta.3
2.5.0-rc.2
2.5.0
```

Theo SemVer, bản phát hành không có prerelease identifier có precedence cao hơn prerelease cùng MAJOR.MINOR.PATCH. Build metadata sau dấu cộng không quyết định precedence; nếu cần định danh duy nhất cho pipeline, dùng build ID riêng trong path/filename/manifest. Xem [Semantic Versioning 2.0.0](https://semver.org/).

### 4.2. Build định kỳ: Calendar Versioning hoặc build ID

Với tài liệu, snapshot dữ liệu, firmware hoặc nightly build, version theo lịch có thể phù hợp:

```text
2026.11.30
2026.11.30.1452
2026.11.30+build.1452
```

Quy định timezone và độ chính xác nếu build ID được sinh theo thời gian. Hai runner có thể build trong cùng một giây; thêm sequence, pipeline ID hoặc commit short SHA để bảo đảm duy nhất.

Ví dụ:

```text
acme/data-bundle/nightly/2026.11.30.1452/all/data-bundle-2026.11.30.1452.tar.zst
```

Không dùng timestamp duy nhất làm chứng cứ nguồn gốc. Ghi thêm commit SHA, source revision, builder identity và pipeline URL trong release manifest.

### 4.3. Snapshot, nightly và pointer mutable

Một channel nightly có thể có nhiều build cùng ngày. Không ghi đè nightly/latest.tar.gz nếu consumer cần tái lập. Dùng path duy nhất:

```text
acme/desktop-agent/nightly/2026.11.30.1452/linux-x64/agent-2026.11.30.1452-linux-x64.tar.gz
acme/desktop-agent/nightly/2026.11.30.1810/linux-x64/agent-2026.11.30.1810-linux-x64.tar.gz
```

Có thể tạo pointer riêng cho bản nightly hiện tại:

```text
acme/desktop-agent/channels/nightly/current.json
```

Pointer này là nội dung **mutable** theo thiết kế; nó chứa version/build ID và path bất biến của binary. Tách mutable channel metadata khỏi immutable release payload để cập nhật con trỏ không thay lịch sử build.

### 4.4. Tách version sản phẩm và version định dạng file

```json
{
  "product": "desktop-agent",
  "productVersion": "2.4.1",
  "packageFormatVersion": 3,
  "buildId": "2026.11.30.1452",
  "platform": "linux-x64"
}
```

Không dùng một con số version chung cho API, schema dữ liệu và binary nếu chúng có lifecycle độc lập.

## 5. Filename và bộ artifact có thể kiểm chứng

Tên file nên giúp người tải nhận biết nội dung ngay cả khi file được tải ra máy, đính kèm ticket hoặc copy sang mirror khác.

```text
<product>-<version>-<os>-<arch>.<extension>
```

| Artifact | Filename |
| --- | --- |
| Linux x64 archive | desktop-agent-2.4.1-linux-x64.tar.gz |
| Windows x64 installer | desktop-agent-2.4.1-windows-x64.msi |
| Linux ARM64 | desktop-agent-2.4.1-linux-arm64.tar.gz |
| Checksum manifest | SHA256SUMS |
| Release metadata | release-manifest.json |
| Signature | release-manifest.json.sig |

Tránh latest.zip làm tên duy nhất, release-final-final2.zip không xác định source version hoặc agent-linux.zip khi có nhiều kiến trúc.

Một release thường gồm binary/archive, manifest, checksum, signature, SBOM và tài liệu. Ví dụ:

```text
acme/desktop-agent/stable/2.4.1/
  linux-x64/desktop-agent-2.4.1-linux-x64.tar.gz
  linux-arm64/desktop-agent-2.4.1-linux-arm64.tar.gz
  windows-x64/desktop-agent-2.4.1-windows-x64.msi
  metadata/release-manifest.json
  metadata/SHA256SUMS
  metadata/SHA256SUMS.sig
  metadata/sbom.cdx.json
  metadata/provenance.json
  metadata/release-notes.md
```

### 5.1. Checksum

Checksum giúp phát hiện file lỗi hoặc khác với artifact đã ghi nhận:

```bash
sha256sum desktop-agent-2.4.1-linux-x64.tar.gz > SHA256SUMS
sha256sum -c SHA256SUMS
```

Với nhiều platform, tạo checksum từ staging directory và giữ relative path nhất quán:

```bash
find linux-x64 linux-arm64 windows-x64 -type f -print0 |
  sort -z |
  xargs -0 sha256sum > metadata/SHA256SUMS
```

Đây là lệnh minh họa Linux. Trên Windows có thể dùng Get-FileHash với SHA256; format manifest phải quy định delimiter, filename escaping và encoding nhất quán. Tạo checksum theo trình tự rõ ràng để tránh checksum file tự chứa checksum của chính nó.

Checksum truyền cùng binary giúp phát hiện hỏng dữ liệu, nhưng nếu attacker thay được cả binary lẫn checksum thì checksum không chứng minh publisher đáng tin. Kết hợp chữ ký số và xác minh signer/key từ kênh tin cậy.

### 5.2. Release manifest

Manifest mô tả bộ artifact mà release mong đợi:

```json
{
  "schemaVersion": 1,
  "product": "desktop-agent",
  "version": "2.4.1",
  "channel": "stable",
  "sourceRevision": "7d91b3a",
  "buildId": "2026.11.30.1452",
  "artifacts": [
    {
      "path": "linux-x64/desktop-agent-2.4.1-linux-x64.tar.gz",
      "platform": "linux-x64",
      "sha256": "REPLACE_WITH_64_HEX_DIGEST",
      "sizeBytes": 48219304
    },
    {
      "path": "windows-x64/desktop-agent-2.4.1-windows-x64.msi",
      "platform": "windows-x64",
      "sha256": "REPLACE_WITH_64_HEX_DIGEST",
      "sizeBytes": 50981280
    }
  ]
}
```

Digest và byte size là placeholder minh họa; pipeline phải thay bằng dữ liệu tính từ file thật. Manifest có thể upload sau khi mọi binary/checksum đã được tạo để đại diện cho bộ release đã staging.

### 5.3. Chữ ký và provenance

Với release cần xác thực nguồn gốc:

- Ký manifest/checksum bằng private key được quản lý trong HSM/KMS hoặc signing service.
- Publish public key, certificate chain hoặc trust metadata qua kênh đã xác thực riêng; không tin public key tải cùng file chưa kiểm chứng.
- Ghi commit, builder, pipeline ID, thời điểm và build inputs.
- Xác minh chữ ký trước khi cài đặt hoặc thực thi binary.
- Lưu SBOM/provenance cạnh version path và liên kết digest tới binary.

Raw repository chỉ lưu và phân phối file. Nó không tự tạo signature, attest provenance hoặc kiểm tra consumer đã xác minh chúng.

## 6. Upload vào Raw hosted bằng HTTP PUT

Sonatype hỗ trợ upload file vào Raw hosted bằng HTTP PUT tới repository path:

```text
/repository/<repository-name>/<path-of-file>
```

Ví dụ:

```bash
curl --fail-with-body --show-error --silent \
  --user "$NEXUS_UPLOAD_USER:$NEXUS_UPLOAD_PASSWORD" \
  --upload-file ./desktop-agent-2.4.1-linux-x64.tar.gz \
  "https://nexus.example.internal/repository/raw-releases/acme/desktop-agent/stable/2.4.1/linux-x64/desktop-agent-2.4.1-linux-x64.tar.gz"
```

Lệnh mẫu dùng curl có hỗ trợ fail-with-body; với curl cũ, kiểm tra HTTP status riêng. Credential phải đến từ secret manager/runtime environment, không ghi literal vào script, Git hoặc log. Publisher production chỉ cần quyền add/edit trong namespace được giao.

Tài liệu Sonatype mô tả HTTP PUT bằng curl --upload-file và path dưới /repository/<repo>/<file>. Xem [Raw Repositories](https://help.sonatype.com/en/raw-repositories.html) và [programmatic upload guidance](https://support.sonatype.com/hc/en-us/articles/115006744008-Repository-How-can-I-programmatically-upload-files-into-Nexus-3).

### 6.1. Upload một release nhiều file

1. Build và test trong staging directory.
2. Tạo filename/path theo quy ước.
3. Sinh checksum, manifest, SBOM và signature.
4. Kiểm tra manifest tham chiếu đủ file và hash tồn tại.
5. Upload binary và metadata vào version path mới.
6. GET/HEAD từng URL để xác nhận status, size và digest.
7. Chỉ sau khi mọi file xác minh thành công mới cập nhật pointer mutable như channels/stable/current.json.

Website tĩnh nhiều HTML/CSS/JS/image cũng có thể được đưa lên bằng nhiều HTTP PUT requests. Nếu upload một phần thất bại, không cập nhật pointer release; chạy lại có kiểm soát và xác minh từng asset.

### 6.2. Upload nhiều file bằng script

Ví dụ Bash tối giản:

```bash
set -euo pipefail

test -n "$NEXUS_UPLOAD_USER"
test -n "$NEXUS_UPLOAD_PASSWORD"

BASE_URL="https://nexus.example.internal/repository/raw-releases"
VERSION_PATH="acme/desktop-agent/stable/2.4.1"

while IFS= read -r -d '' file; do
  relative_path=$(printf '%s' "$file" | sed 's#^./staging/##')
  target_url="$BASE_URL/$VERSION_PATH/$relative_path"
  curl --fail-with-body --silent --show-error \
    --user "$NEXUS_UPLOAD_USER:$NEXUS_UPLOAD_PASSWORD" \
    --upload-file "$file" "$target_url"
done < <(find ./staging -type f -print0)
```

Trước khi chạy, bảo đảm staging chỉ chứa file được duyệt, không chứa symlink ngoài phạm vi, tên file đã normalize và version path là release mới. Không chạy bằng credential admin.

### 6.3. Không mặc định PUT cùng path là an toàn

Raw không có package identity như NuGet. Nếu cùng path được PUT lại, nội dung tại URL có thể thay đổi theo cấu hình repository và quyền. Thiết kế release path bất biến:

- Tăng version/build ID khi nội dung thay đổi.
- Chặn quyền edit/delete của consumer.
- Chỉ cấp publish cho release job có kiểm soát.
- Nếu dùng overwrite/mutable pointer, giới hạn vào vùng path riêng và ghi audit log.
- Giữ checksum/signature của release trong release record ngoài repository.

## 7. Download và Content-Disposition

Sau khi upload, file được tải qua URL repository path:

```bash
curl --fail --location --show-error \
  --output desktop-agent-2.4.1-linux-x64.tar.gz \
  "https://nexus.example.internal/repository/raw-releases/acme/desktop-agent/stable/2.4.1/linux-x64/desktop-agent-2.4.1-linux-x64.tar.gz"

sha256sum -c SHA256SUMS
```

Khi download, dùng URL versioned đã được release record phê duyệt; kiểm tra HTTP status, size và hash; xác minh chữ ký nếu release yêu cầu. Không coi HTML lỗi đăng nhập/404 là file hợp lệ và không dùng local cache cũ làm chứng cứ server đang có file.

Raw repository có trường **Content Disposition**. Repository mới mặc định dùng Attachment, khiến browser tải file như attachment; có thể đổi sang Inline nếu muốn browser hiển thị nội dung như trang web. Với static website, Inline có thể phù hợp; với binary/installer, Attachment thường phù hợp hơn. Thay đổi này ảnh hưởng cách browser xử lý response, không đổi path hoặc nội dung. Xem [Raw Repositories](https://help.sonatype.com/en/raw-repositories.html).

Không mặc định Raw repository cung cấp cache-control policy đúng với mọi CDN/browser. Nếu cần cache immutable release lâu dài nhưng không cache pointer mutable, thiết kế reverse proxy/CDN/header policy đã kiểm thử; tránh cache nhầm current.json.

## 8. Raw group và xung đột path

Raw group thường dùng để gom nhiều site hoặc thư mục tĩnh:

```text
raw-group
  ├── raw-product-a
  ├── raw-product-b
  └── raw-docs
```

Nếu nhiều member có cùng path, Nexus Raw group **không merge directory và không giải quyết conflict theo version**. Nó kiểm tra member theo thứ tự cấu hình và trả content khớp đầu tiên. Vì vậy:

- Thứ tự member là một phần của contract phân phối.
- Path trùng có thể làm member phía sau bị che khuất.
- Không dựa vào group để tự hợp nhất index/listing từ nhiều site.
- Trước khi đổi member order, kiểm tra URL trùng và consumer phụ thuộc thứ tự.
- Nếu cần file tổng hợp, tạo index/catalog riêng trong pipeline và publish vào path duy nhất.

Namespace giúp giảm xung đột:

```text
acme/team-a/tool-a/...
acme/team-b/tool-b/...
partner/vendor-x/product-y/...
```

Raw proxy không sửa nội dung website. Absolute URL trong HTML tiếp tục trỏ tới host gốc và có thể bypass proxy. Rà link tuyệt đối trước khi công bố endpoint mới. Xem [Raw Repositories — Proxying and Grouping](https://help.sonatype.com/en/raw-repositories.html).

## 9. Quyền truy cập theo path và trách nhiệm sở hữu

Một Raw repository có thể chứa artifact của nhiều nhóm. Không nhất thiết tất cả developer cần read/write toàn repository.

| Vai trò | Quyền đề xuất | Phạm vi |
| --- | --- | --- |
| Consumer/download | Read/browse | Repository/path cần dùng |
| CI publisher | Add/edit | Namespace sản phẩm pipeline sở hữu |
| Release approver | Approve ngoài repository; publish qua protected job | Stable channel |
| Repository administrator | Quản lý config, task, security | Số người hạn chế |
| Cleanup job | Delete nếu được giao | Path/lifecycle được duyệt |

Raw Content Selector hỗ trợ match cơ bản theo format và path. Path cần bắt đầu bằng dấu /. Ví dụ selector namespace:

```text
format == "raw" and path =^ "/acme/desktop-agent/"
```

Đây là biểu thức prefix path minh họa; xác minh operator/cú pháp theo edition và cấu hình instance. Gắn selector vào Repository Content Selector privilege và cấp privilege đó cho role. Raw thuộc nhóm format hỗ trợ selector cơ bản (format/path). Trong PostgreSQL/HA, Sonatype khuyến nghị tránh regex không cần thiết vì hiệu năng; ưu tiên equality/prefix khi có thể. Xem [Content Selectors](https://help.sonatype.com/en/content-selectors.html).

Với từng path prefix, ghi team owner/contact kỹ thuật, loại dữ liệu, channel, retention, rollback window, ai được publish/delete, nguồn tạo artifact và pipeline ID. Dùng team/service làm owner thay vì tên cá nhân.

## 10. Version retention và dọn dẹp Raw repository

Raw không có version semantics để biết path nào là release cũ, version nào là latest hoặc file nào đang được consumer dùng. Retention cần dựa trên path convention, owner và policy riêng.

| Channel | Ví dụ path | Retention cần quyết định |
| --- | --- | --- |
| Stable release | .../stable/2.4.1/... | Giữ theo vòng đời hỗ trợ và rollback |
| Beta/RC | .../beta/2.5.0-rc.2/... | Giữ trong cửa sổ kiểm thử |
| Nightly | .../nightly/2026.11.30.1452/... | Giữ số ngày/build gần nhất |
| Temporary/staging | .../staging/<pipeline-id>/... | Dọn sau publish/verify hoặc hết TTL |
| Mutable pointer | .../channels/stable/current.json | Chỉ giữ nội dung hiện hành; lịch sử lưu trong release record |

Thời hạn cụ thể phụ thuộc hợp đồng, audit, dung lượng và rollback policy. Không áp một con số retention cho mọi file.

### 10.1. Quy trình cleanup có kiểm soát

1. Liệt kê path candidate theo channel/version/build age.
2. Lấy owner từ catalog/path convention.
3. Loại mọi release còn được deploy, rollback hoặc tham chiếu bởi manifest/pointer.
4. Xuất danh sách dry-run kèm reason, size, owner và thời điểm publish.
5. Yêu cầu approval với stable releases và artifact có compliance requirement.
6. Xóa qua API/UI/HTTP method được hỗ trợ với credential delete tối thiểu.
7. Sau cleanup, kiểm tra URL đã xóa trả status dự kiến và consumer không còn phụ thuộc path đó.
8. Ghi audit record; đo lại storage sau cơ chế soft-delete/compaction nếu áp dụng.

Không xóa trực tiếp file trong blob store filesystem. Không giả định cleanup generic tự hiểu version semantics trong Raw path. Script retention phải parse quy ước path, có dry-run, allowlist/denylist, approval và log.

### 10.2. Mutable pointer

Một path như channels/stable/current.json có thể thay đổi sau mỗi release. Đây là ngoại lệ có chủ đích:

```json
{
  "channel": "stable",
  "version": "2.4.1",
  "manifest": "../../stable/2.4.1/metadata/release-manifest.json"
}
```

Client tải manifest, xác minh chữ ký/checksum rồi mới tải binary versioned. Pointer không chứa binary và không thay thế release manifest bất biến. Nếu pointer bị cache ở CDN/browser, cần cache ngắn hoặc revalidation riêng.

## 11. URL compatibility cho consumer

Một client có thể nhúng URL Raw trong installer, script, tài liệu hoặc pipeline. Cần coi những thành phần sau là public contract:

| Thành phần URL | Có nên đổi? | Quy tắc |
| --- | --- | --- |
| Hostname Nexus | Hạn chế đổi | Dùng DNS alias/gateway ổn định nếu có |
| Repository name | Hạn chế đổi | Cần redirect/migration và thông báo consumer |
| Namespace/product | Không đổi tùy tiện | Định danh dài hạn |
| Channel/version | Thêm path mới được | Không tái sử dụng path cho release khác |
| Platform/filename | Theo schema đã công bố | Giữ tương thích installer/client |
| Checksum/manifest path | Cố định trong version | Consumer cần biết nơi xác minh |

Nếu đổi layout, có thể duy trì path cũ như compatibility alias trong thời gian chuyển tiếp; alias nên trỏ tới nội dung versioned đã xác minh. Tránh duy trì nhiều bản mutable không owner.

## 12. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| PUT trả 401 | Credential thiếu/sai hoặc chưa xác thực | Kiểm tra token/user, realm và request URL |
| PUT trả 403 | Thiếu add/edit hoặc selector không match path | Kiểm tra role, repository privilege và path |
| PUT trả 400/404 | URL/path sai, repository không tồn tại | Xác minh repository name, encoding và target path |
| PUT thành công nhưng GET 404 | Upload vào path/repo khác hoặc URL tải sai | So URL upload response với URL download |
| File tải được nhưng sai nội dung | Path bị ghi đè hoặc pipeline publish nhầm version | So checksum, audit log, owner và build ID |
| Browser hiển thị file thay vì tải | Content Disposition Inline | Kiểm tra repository Content Disposition |
| Browser tải HTML thay vì render site | Content Disposition Attachment | Chọn Inline nếu static site cần hiển thị |
| Raw group trả file từ team khác | Path trùng và member order ưu tiên repo kia | Kiểm tra group order và namespace |
| Website qua proxy vẫn gọi host gốc | HTML chứa absolute URL; Raw proxy không rewrite | Rà HTML/CSS/JS và external origin |
| Một phần website thiếu file | Upload dừng giữa chừng hoặc relative path sai | So manifest với danh sách GET/HEAD |
| Cleanup xóa nhầm release | Thiếu owner/retention inventory hoặc parser sai | Dừng job, kiểm tra backup/audit và allowlist |
| URL lộ secret | Token nhúng vào query/path | Thu hồi secret, chuyển sang auth header/credential phù hợp |

### Quy trình điều tra nhanh

1. Lấy repository, exact path, HTTP method, status code và timestamp.
2. Kiểm tra authentication, role, selector và quyền repository.
3. So path upload với path download, gồm URL encoding và filename.
4. Kiểm tra Content-Disposition/Content-Type nếu browser xử lý sai.
5. Đối chiếu manifest/checksum và build ID nếu nội dung sai.
6. Nếu Raw group, kiểm tra member order và path collision.
7. Nếu Raw proxy, xác minh remote source và absolute links.
8. Kiểm tra cleanup task/audit log trước khi kết luận file biến mất.

Không khắc phục lỗi 403 bằng cách cấp admin cho pipeline hoặc lỗi path collision bằng cách đổi thứ tự group mà không kiểm tra ảnh hưởng consumer.

## 13. Bài thực hành: xuất bản một bộ release Raw có version

**Bối cảnh lab:** Nexus có Raw hosted repository raw-releases, user ci-publisher có quyền add/edit đúng namespace /acme/desktop-agent/, user ci-reader chỉ có read. Bộ release mẫu gồm archive Linux, installer Windows và metadata.

### Thực hiện

1. Chốt layout namespace/product/channel/version/platform/filename cho release 2.4.1.
2. Tạo staging directory cho Linux x64, Windows x64 và metadata; loại file tạm/secret.
3. Tạo release-manifest.json có product/version/build ID, path, platform, size và SHA-256 thực.
4. Sinh SHA256SUMS từ binary và xác minh trước upload.
5. Upload bằng HTTP PUT/curl với credential ci-publisher vào versioned path.
6. GET/HEAD từng URL; kiểm tra status, content length và checksum sau download.
7. Dùng ci-reader thử upload và xác nhận request bị từ chối; không dùng admin token.
8. Thử upload lại cùng path trong lab và ghi nhận policy/behavior; không dùng stable path cho nội dung khác.
9. Nếu dùng channels/stable/current.json, chỉ cập nhật sau khi mọi artifact versioned đã verify.
10. Tạo cleanup dry-run cho nightly/staging cũ dựa trên path và owner; loại stable đang support.
11. Lưu manifest, hash, signer/build ID, URL và approval vào release record.

### Phiếu nghiệm thu

| Mã | Điều kiện PASS | Bằng chứng |
| --- | --- | --- |
| RAW-01 | Layout có namespace/product/channel/version/platform nhất quán | Bảng path đã duyệt |
| RAW-02 | Release version và build ID duy nhất | Release manifest |
| RAW-03 | Filename tự mô tả sản phẩm/version/platform | Inventory file |
| RAW-04 | Checksum khớp file staging | SHA-256 trước upload |
| RAW-05 | HTTP PUT bằng publisher least privilege | Request log/status, user/role |
| RAW-06 | HTTP GET tải lại đúng bytes | Download hash khớp |
| RAW-07 | Manifest mô tả đủ artifact bộ phát hành | Manifest audit |
| RAW-08 | Consumer chỉ đọc không upload được | Permission-denied |
| RAW-09 | Group path collision/member order được hiểu | Test cùng path trên lab group |
| RAW-10 | Cleanup có owner, dry-run và approval | Candidate report |
| RAW-11 | Mutable pointer chỉ cập nhật sau verify | Pointer và release record |

**Câu hỏi tự kiểm tra:** Vì sao Raw repository không tự hiểu SemVer hoặc package coordinates? Tại sao path nên chứa namespace, product, channel, version và platform? Khi nào dùng SemVer, CalVer hoặc build ID? Vì sao release stable không nên upload đè cùng version path? Checksum khác chữ ký số thế nào? Tại sao cần manifest cho bộ release nhiều platform? Raw group xử lý path trùng giữa member như thế nào? Vì sao Raw proxy có thể trả absolute link trỏ upstream? Content selector Raw cần path bắt đầu bằng ký tự nào? Làm sao dọn nightly/staging mà giữ artifact rollback?

Người học đạt yêu cầu khi thiết kế URL Raw ổn định, publish bộ artifact có version/manifest/checksum, xác minh file tải lại, phân quyền theo namespace và giải thích cách giữ/xóa release an toàn.

## 14. Tài liệu tham khảo chính thức

- [Sonatype — Raw Repositories](https://help.sonatype.com/en/raw-repositories.html): Raw hosted/proxy/group, HTTP PUT upload, Content-Disposition và first-match behavior.
- [Sonatype Support — Programmatic upload to Nexus 3](https://support.sonatype.com/hc/en-us/articles/115006744008-Repository-How-can-I-programmatically-upload-files-into-Nexus-3): direct HTTP PUT cho Raw và các format hỗ trợ.
- [Sonatype — Content Selectors](https://help.sonatype.com/en/content-selectors.html): path/format selectors, giới hạn Raw và lưu ý regex trong PostgreSQL/HA.
- [Sonatype — Nexus Repository API Reference](https://help.sonatype.com/en/api-reference.html): REST API cho assets/components và repository operations.
- [Semantic Versioning 2.0.0](https://semver.org/): version MAJOR.MINOR.PATCH và prerelease precedence.

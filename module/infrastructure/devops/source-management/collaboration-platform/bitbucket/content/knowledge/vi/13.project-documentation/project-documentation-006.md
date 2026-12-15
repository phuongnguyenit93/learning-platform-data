# Quản lý tệp phân phối tại khu vực Downloads trên Bitbucket

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích khu vực **Downloads** của Bitbucket Cloud, phân biệt tệp được tải lên với repository source archive, Git LFS, Pipelines artifacts và kho package.
2. Chuẩn bị tệp phân phối có **tên phiên bản**, thông tin nền tảng, **commit SHA**, checksum và tài liệu hướng dẫn để người nhận tải đúng bản.
3. Tìm Downloads trên repository, tải file xuống, xác minh tính toàn vẹn, và chỉ upload hoặc xóa khi có quyền và gói dịch vụ cho phép.
4. Sử dụng **Bitbucket REST API 2.0** để liệt kê, upload multipart, lấy file qua redirect và xóa một artifact cụ thể.
5. Thiết kế Bitbucket Pipelines publish file đã build vào Downloads, phân biệt hành động publish với artifact tạm của build hoặc deployment.
6. Nhận diện rủi ro bảo mật, **ghi đè file trùng tên**, giới hạn gói Free, quota/kích thước và quản trị vòng đời.
7. Lập release record đủ để truy vết **PR → commit → build → file phân phối → lần sử dụng hoặc deployment**.

Bài thuộc chương **Tài liệu dự án**, mô-đun **COLLABORATION_BITBUCKET**. Cộng tác trên Bitbucket không chỉ có mã trong repository Git, branch, pull request và code review: nhóm còn trao bản chạy thử, gói cài đặt, tài liệu phát hành, dữ liệu mẫu cho QA và vận hành. Khi phối hợp với merge checks, Bitbucket Pipelines, webhook, runner và chính sách bảo mật, việc phát hành tệp cần có khả năng kiểm chứng giống như một thay đổi mã.

> **Phạm vi:** Hướng dẫn cho **Bitbucket Cloud**, không mặc định áp dụng y hệt cho Bitbucket Data Center. Đặc biệt, Atlassian đã **hạn chế Downloads trên workspace Free từ ngày 29/05/2025**. Do đó không giả định mọi người đều thấy nút upload hoặc dùng API được. Tên repository, file, SHA, pipeline và kết quả trong bài đều là **ví dụ giả định**; chỉ thao tác trong môi trường được cấp quyền.

## 1. Downloads là gì?

**Downloads** là khu vực của một **repository** có thể cung cấp các tệp phân phối và liên kết tải xuống. Ở workspace và repository được hỗ trợ, người có quyền phù hợp có thể đăng một tệp đã đóng gói, ví dụ:

- `checkout-cli-v1.4.2-linux-amd64.tar.gz`: công cụ CLI cho QA.
- `checkout-cli-v1.4.2-windows-amd64.zip`: bản Windows.
- `api-contract-v2.1.0.zip`: bộ tài liệu API phát hành.
- `sample-fixtures-v1.3.0.zip`: tập dữ liệu **không nhạy cảm** phục vụ kiểm thử.
- `checkout-cli-v1.4.2-linux-amd64.tar.gz.sha256`: checksum để xác minh bản tải về.

Uploads trong Downloads **không phải commit Git**. Chúng không đi theo branch, không hiện như file Source được sửa trong pull request và không có lịch sử chỉnh sửa theo commit như `git log`. Đây là khác biệt quan trọng: tải lên tệp mới **không tự kích hoạt code review**.

### 1.1. Các nơi lưu tệp thường bị nhầm

| Cơ chế | Nhu cầu chính | Có được Git version hóa? | Điểm cần nhớ |
| --- | --- | --- | --- |
| **Source (Git)** | Mã, tài liệu text, file cấu hình | Có, qua commit | Không nên chứa binary phát hành lớn. |
| **Source archive ZIP** | Lấy source tại branch/tag/SHA | Sinh từ snapshot Git | Không phải file upload vào Downloads. |
| **Repository Downloads** | Phát binary, ZIP, hướng dẫn đóng gói | **Không**, đối với file upload | Dùng tên version/checksum và release record riêng. |
| **Git LFS** | File lớn cần theo dõi bằng Git | Git theo dõi pointer | Có storage policy/quota riêng. |
| **Pipelines artifacts** | Output giữa các bước hoặc output run | Không tự là commit | Không tự chuyển thành file trong Downloads. |
| **Package/container registry** | Gói dependency, container images | Quản lý version theo registry | Thường thích hợp hơn cho package/deployment quy mô lớn. |
| **Object storage/artifact repository** | Tệp lớn, phân phối diện rộng và quản trị retention | Tùy nền tảng | Có thể hỗ trợ immutability, signed URL, provenance. |

### 1.2. Phân biệt source archive và uploaded files

Trang Downloads có thể có liên kết tải **ZIP mã nguồn của repository** theo một commit. Tài liệu Atlassian phân biệt rõ: REST endpoint **List download artifacts** chỉ liệt kê **các file được upload**, không liệt kê các link ZIP nguồn được tạo sẵn.

Ví dụ URL giả định:

```text
Source archive theo commit:
https://bitbucket.org/acme-lab/checkout-api/get/<commit-sha>.zip

File do nhóm upload:
https://api.bitbucket.org/2.0/repositories/acme-lab/checkout-api/downloads/checkout-cli-v1.4.2-linux-amd64.tar.gz
```

Nếu API list trả rỗng nhưng trang Downloads vẫn có link tải source ZIP, điều đó **không mâu thuẫn**. Hãy xác định người dùng muốn tải **mã nguồn** hay **gói phân phối đã biên dịch**.

### 1.3. Vị trí của Downloads trong quy trình DevOps

```mermaid
flowchart TD
    A["Developer: source branch"] --> B["Pull request, code review,<br/>merge checks"]
    B --> C["Commit/tag được chốt"]
    C --> D["Pipelines: test, build,<br/>scan, đóng gói"]
    D --> E["Gắn version/SHA,<br/>checksum và manifest"]
    E --> F["Publish vào Downloads<br/>nếu được hỗ trợ"]
    F --> G["Tải lại và đối chiếu SHA-256"]
    G --> H["Chia sẻ link theo quyền<br/>và ghi release record"]
    H --> I["Theo dõi, lưu hoặc xóa<br/>theo chính sách"]
```

Sơ đồ là **một quy trình tổ chức đề xuất**, không phải luồng mà Bitbucket tự hoàn thành chỉ bằng việc upload một file.

## 2. Kiểm tra gói dịch vụ, quyền và giới hạn trước khi bắt đầu

### 2.1. Downloads trên Bitbucket Cloud Free

Atlassian thông báo vào năm 2025 rằng workspace **Free** sẽ không còn dùng Downloads để tải lên và tải các file bổ sung như trước, với thời điểm áp dụng được dời sang **29/05/2025**. Do đó:

1. Vào **Workspace settings → Plan details** hoặc mục xem gói tương ứng.
2. Xác định workspace là **Free**, **Standard** hay **Premium**.
3. Nếu Free, **không giả định Downloads có thể truy cập/ghi**; chọn môi trường trả phí được phép hoặc kho artifact khác theo chính sách nhóm.
4. Không chuyển sang REST API, tài khoản khác hoặc fork để né giới hạn gói.
5. Khi một workspace đã thay đổi gói, kiểm tra lại khả năng xem file cũ và thao tác upload trên môi trường thực tế.

Đây là một ví dụ vì sao tài liệu phát hành nên ghi **phạm vi sản phẩm và điều kiện sử dụng**, không chỉ mô tả vị trí một nút trong UI.

### 2.2. Các giới hạn kích thước khác nhau

Tài liệu Atlassian về giới hạn repository và file ghi nhận:

| Loại giới hạn | Giá trị công bố cần lưu ý | Không được nhầm với |
| --- | --- | --- |
| **Upload một file** | Không lớn hơn **1 GB/file** theo trang giới hạn được tham khảo | Giới hạn archive tải mã nguồn. |
| **Source archive ZIP download** | Ngưỡng **2 GB** cho archive tự tạo | File binary tải lên Downloads. |
| **Kích thước Git repository** | Có chính sách giới hạn Git repo riêng | Dung lượng Downloads hoặc Git LFS. |
| **Git LFS** | Dung lượng/phí theo gói dịch vụ | File đã upload lên Downloads. |

Giới hạn và tình trạng áp dụng có thể thay đổi theo gói. Upload gần ngưỡng có thể thất bại vì timeout. Với nhiều binary lớn hoặc nhiều lượt tải, dùng dịch vụ lưu trữ/phân phối chuyên dụng thay vì coi Downloads là CDN hay kho backup duy nhất.

### 2.3. Phân quyền repository và scope API

| Thao tác | Yêu cầu |
| --- | --- |
| Xem/tải file trong private repository | Được phép đọc repo và có xác thực phù hợp. |
| Upload vào Downloads | Quyền ghi tới repo và token có scope ghi khi dùng API. |
| Xóa file | Quyền ghi và **ủy quyền xóa** theo quy trình lưu trữ. |
| Cấu hình token/CI hoặc cấp quyền | Người có quyền quản trị phù hợp, không phải người đọc tệp bất kỳ. |

REST API Bitbucket Cloud nêu các scope:

- **List/download:** OAuth/Connect `repository`; Atlassian API token `read:repository:bitbucket`.
- **Upload/delete:** OAuth/Connect `repository:write`; Atlassian API token `write:repository:bitbucket`.

Scope ghi không phải lúc nào cũng tự kéo theo scope đọc với API token có phạm vi. Quyền tài khoản, token và giới hạn plan đều phải hợp lệ. Người có link file private **không tự được cấp quyền** xem mã hay tải tệp.

## 3. Thiết kế tên file và release metadata

Tên `release.zip` không cho người dùng biết đó là bản nào. **Đặt tên bất biến theo phiên bản** là nguyên tắc quan trọng vì REST API Downloads ghi rõ: **upload trùng filename sẽ thay thế file đã có**, không tự tạo một revision mới giống Git.

### 3.1. Công thức đặt tên

```text
<product>-<version>-<platform>-<arch>.<extension>
```

Ví dụ:

```text
checkout-cli-v1.4.2-linux-amd64.tar.gz
checkout-cli-v1.4.2-windows-amd64.zip
checkout-cli-v1.4.2-darwin-arm64.tar.gz
checkout-cli-v1.4.2-linux-amd64.tar.gz.sha256
checkout-cli-v1.4.2-manifest.json
checkout-cli-v1.4.2-release-notes.md
```

Atlassian khuyến nghị ký tự tên file an toàn gồm **chữ/số**, dấu `-`, `_` và `.`; một số ký tự đặc biệt có thể bị loại bỏ/chuẩn hóa khi upload. Vì vậy không dùng tên chứa khoảng trắng, dấu `/`, `?`, `#` hoặc ký tự shell khó dự đoán.

Nếu chưa có semantic version chính thức, có thể đặt:

```text
checkout-cli-build-213-a13f4c9-linux-amd64.tar.gz
```

**Không dùng `latest.zip` làm bản gốc duy nhất.** Nếu có alias “latest”, quản lý rõ nó đang trỏ về bản versioned nào; không phá khả năng tái tạo release bằng tên file thay đổi nội dung.

### 3.2. Rủi ro ghi đè cùng tên

```text
T1: upload checkout-cli-v1.4.2-linux-amd64.tar.gz (checksum AAA...)
T2: upload cùng tên nhưng nội dung khác          (checksum BBB...)
```

Sau T2, URL có thể giống trước nhưng byte đã đổi. Việc này không tạo commit Git để có thể đơn giản `git checkout` về bản cũ. Người dùng QA và người vận hành có thể vô tình dùng hai binary khác nhau dưới cùng tên phiên bản.

**Quy tắc khuyến nghị:** Không upload lại tên của một release đã công bố. Nếu phát hiện lỗi, làm bản `v1.4.3` hoặc mã build mới, ghi lý do thay thế và công bố checksum mới.

### 3.3. Manifest và release record

| Trường | Ví dụ giả định | Mục đích |
| --- | --- | --- |
| Product/version | `checkout-cli / v1.4.2` | Bản phát hành logic. |
| Platform/arch | `linux/amd64` | Tính tương thích. |
| Repository | `acme-lab/checkout-api` | Nguồn mã. |
| Commit SHA | SHA đầy đủ đã build | Nhận diện revision. |
| Git tag | `v1.4.2` | Mốc phát hành nếu nhóm dùng tag. |
| Pipeline run | Link/ID run | Xác minh job test/build đã tạo file. |
| Artifact filename | Tên versioned | Liên kết đến Downloads. |
| SHA-256 | Hash 64 ký tự hex | Phát hiện nội dung không khớp. |
| Publisher/owner | Release maintainer hoặc CI identity | Đầu mối chịu trách nhiệm. |
| Published timestamp | UTC | Audit phát hành. |
| Test/scan | Kết quả run cụ thể | Phạm vi kiểm chứng chất lượng. |
| Retention | Chính sách và mốc giữ | Quản lý vòng đời. |

Manifest JSON minh họa:

```json
{
  "product": "checkout-cli",
  "version": "v1.4.2",
  "repository": "acme-lab/checkout-api",
  "commit": "<FULL_SHA_FROM_PIPELINE>",
  "pipeline_run": "<LINK_TO_REAL_RUN>",
  "file": "checkout-cli-v1.4.2-linux-amd64.tar.gz",
  "sha256": "<REAL_SHA256_HASH>",
  "status": "example-only"
}
```

**Không phát hành nguyên placeholder** như dữ liệu thật. Metadata tự ghi **không tương đương chữ ký số**. Với chuỗi cung ứng đòi hỏi mức tin cậy cao hơn, dùng chữ ký/attestation hay kho artifact có provenance theo chính sách tổ chức.

## 4. Chuẩn bị tệp và kiểm tra tính toàn vẹn

### 4.1. Các bước trước upload

1. Xác định source repository, commit/tag và PR đã review.
2. Chỉ dùng artifact từ build được kiểm soát, không lấy binary ngẫu nhiên trên máy cá nhân làm bản phát hành chính thức.
3. Chạy kiểm tra phù hợp: test, scan dependency, secret scan, kiểm tra license.
4. Kiểm tra nội dung archive, loại file `.env`, private key, dữ liệu khách hàng và log nhạy cảm.
5. Đặt tên version/platform rõ ràng; đối chiếu danh sách Downloads để không ghi đè.
6. Tạo checksum và manifest gắn với SHA/build.
7. Ghi cách sử dụng/giải nén, giới hạn hệ điều hành và đầu mối hỗ trợ.
8. Xin phê duyệt phát hành nếu tổ chức yêu cầu.

### 4.2. Tính SHA-256

Trên Linux hoặc Git Bash:

```bash
sha256sum checkout-cli-v1.4.2-linux-amd64.tar.gz \
  > checkout-cli-v1.4.2-linux-amd64.tar.gz.sha256

sha256sum -c checkout-cli-v1.4.2-linux-amd64.tar.gz.sha256
```

Trên macOS có thể dùng `shasum -a 256`; công cụ `sha256sum` không có sẵn trên mọi phiên bản macOS. Trên Windows PowerShell:

```powershell
Get-FileHash -LiteralPath ".\checkout-cli-v1.4.2-windows-amd64.zip" -Algorithm SHA256
```

So hash tệp tải về với hash được công bố qua **kênh đáng tin**. Nếu checksum và binary cùng bị kẻ tấn công thay thì hash vẫn có thể “khớp”; SHA-256 giúp phát hiện sai lệch byte, không tự chứng minh nhà phát hành hay chữ ký.

### 4.3. Mẫu README phân phối

```markdown
# Checkout CLI v1.4.2

- Mục đích: kiểm tra dữ liệu order CSV ở môi trường thử nghiệm.
- Nền tảng: Linux x86-64.
- Repository: acme-lab/checkout-api; commit: [SHA thật].
- File: checkout-cli-v1.4.2-linux-amd64.tar.gz
- Checksum: checkout-cli-v1.4.2-linux-amd64.tar.gz.sha256
- Build: [link pipeline run thật].
- Cách sử dụng: giải nén, chạy --help, dùng dữ liệu mẫu không nhạy cảm.
- Giới hạn: không dùng production nếu chưa được phê duyệt.
- Owner: nhóm Checkout; báo lỗi qua Jira/project support.
```

Đây là mẫu để chỉnh theo release thật, không phải kết quả đã được kiểm nghiệm.

## 5. Quản lý file bằng giao diện Bitbucket Cloud

### 5.1. Tìm và tải file

1. Đăng nhập Bitbucket, mở **workspace và repository** đích.
2. Chọn mục **Downloads** trong điều hướng repository nếu giao diện/gói dịch vụ cho phép.
3. Phân biệt **source ZIP** với **uploaded files**.
4. Kiểm tra tên, version, kích thước và loại file trước khi tải.
5. Tải file về thư mục an toàn; không mở/chạy binary không rõ nguồn.
6. Tải file checksum tương ứng (nếu có) và so SHA-256.
7. Đối chiếu release notes, commit SHA và pipeline run; không chỉ tin vào tên file.

Nếu không thấy mục Downloads, hãy kiểm tra **Free plan và quyền** trước khi hỏi người khác “ai đã xóa file”.

### 5.2. Upload thủ công khi UI có hỗ trợ

Trong sandbox hoặc repository được cho phép:

1. Xác minh quyền **ghi** vào repository và gói dịch vụ hỗ trợ Downloads.
2. Mở Downloads; tìm **Add files/Upload** hay thao tác tương đương.
3. So danh sách hiện có; **không upload trùng filename của bản đã phát hành**.
4. Chọn tệp đã đóng gói và kiểm tra checksum.
5. Xác nhận tải lên theo UI, kiểm tra file xuất hiện đúng tên.
6. Tải về một bản riêng, so hash với file trước upload.
7. Cập nhật release record có version, SHA, publisher và thời điểm.

Tên menu có thể thay đổi theo phiên bản. Không có nút Add files có thể là **thiếu quyền hoặc hạn chế gói**, không có nghĩa Bitbucket tự chặn mọi loại tệp.

### 5.3. Chia sẻ đúng quyền

Ví dụ endpoint tải artifact:

```text
https://api.bitbucket.org/2.0/repositories/acme-lab/checkout-api/downloads/checkout-cli-v1.4.2-linux-amd64.tar.gz
```

Repository private vẫn cần xác thực hợp lệ. Không sao chép URL redirect tạm có thông tin cấp quyền vào ticket công khai, không chia sẻ API token và không đổi cả repository thành public chỉ để phát một binary. Nếu cần phân phối công khai diện rộng, cân nhắc kho artifact hoặc kênh phát hành có phân quyền phù hợp.

## 6. REST API Downloads: liệt kê, upload, lấy file và xóa

Bitbucket Cloud REST API 2.0 cung cấp bốn nhóm thao tác:

| Thao tác | Method | Đường dẫn tương đối | Thành công điển hình |
| --- | --- | --- | --- |
| List uploaded artifacts | `GET` | `/repositories/{workspace}/{repo_slug}/downloads` | `200 OK`, JSON phân trang. |
| Upload artifact | `POST` | `/repositories/{workspace}/{repo_slug}/downloads` | `201 Created`, form `files`. |
| Download một file | `GET` | `/repositories/{workspace}/{repo_slug}/downloads/{filename}` | `302` redirect tới nội dung file. |
| Xóa một file | `DELETE` | `/repositories/{workspace}/{repo_slug}/downloads/{filename}` | `204 No Content`. |

Các ví dụ sau dùng **Bash/Git Bash**, repository `acme-lab/checkout-api` giả định và biến môi trường chứa token **đã được nạp từ nguồn bí mật hợp lệ**. Không chép token thật vào hướng dẫn hoặc lịch sử shell.

### 6.1. Chuẩn bị URL và kiểu xác thực

```bash
export DOWNLOADS_API="https://api.bitbucket.org/2.0/repositories/acme-lab/checkout-api/downloads"
# BITBUCKET_ACCESS_TOKEN phải là access token Bearer phù hợp, đã có scope cần thiết.
```

Với **repository/workspace access token có khả năng dùng Bearer**, yêu cầu có thể dùng header:

```bash
curl -fsSL \
  -H "Authorization: Bearer ${BITBUCKET_ACCESS_TOKEN}" \
  "${DOWNLOADS_API}"
```

Với **Atlassian API token có scopes**, hướng dẫn Atlassian sử dụng **Basic auth email tài khoản + token**; không giả định mọi loại token dùng Bearer. Cách xác thực và scope phải đúng loại token đang được tổ chức cấp. Mọi lệnh `curl` sử dụng token bên dưới chỉ là cú pháp tham khảo, không thực thi trong bài.

### 6.2. Liệt kê file đã upload

```bash
curl -fsSL \
  -H "Authorization: Bearer ${BITBUCKET_ACCESS_TOKEN}" \
  "${DOWNLOADS_API}"
```

Response là JSON **phân trang**. Đọc trường `next` nếu có để lấy tiếp; trang đầu không nhất thiết chứa toàn bộ file. **Source archive ZIP tự sinh không xuất hiện trong danh sách này**.

Nếu có `jq`:

```bash
curl -fsSL \
  -H "Authorization: Bearer ${BITBUCKET_ACCESS_TOKEN}" \
  "${DOWNLOADS_API}" |
  jq '.values[] | {name, size, created_on}'
```

Các trường hiển thị chỉ có khi schema/response của API thực tế trả về; khi viết automation, kiểm tra dữ liệu trước khi cố truy cập trường.

### 6.3. Upload multipart

Khi tên file chưa có và người thực hiện đã được phép:

```bash
test -f "checkout-cli-v1.4.2-linux-amd64.tar.gz"

curl -fsS -X POST \
  -H "Authorization: Bearer ${BITBUCKET_ACCESS_TOKEN}" \
  -F "files=@checkout-cli-v1.4.2-linux-amd64.tar.gz" \
  "${DOWNLOADS_API}"
```

Upload checksum đi kèm:

```bash
curl -fsS -X POST \
  -H "Authorization: Bearer ${BITBUCKET_ACCESS_TOKEN}" \
  -F "files=@checkout-cli-v1.4.2-linux-amd64.tar.gz.sha256" \
  "${DOWNLOADS_API}"
```

API chấp nhận **multipart/form-data** với một hoặc nhiều trường `files`. **Upload trùng tên thay thế file cũ**: không chạy POST “thử lại” vào repository phát hành nếu chưa biết file hiện tồn tại.

### 6.4. Download file và kiểm tra hash

```bash
curl -fSL \
  -H "Authorization: Bearer ${BITBUCKET_ACCESS_TOKEN}" \
  -o "checkout-cli-v1.4.2-linux-amd64.tar.gz" \
  "${DOWNLOADS_API}/checkout-cli-v1.4.2-linux-amd64.tar.gz"

curl -fSL \
  -H "Authorization: Bearer ${BITBUCKET_ACCESS_TOKEN}" \
  -o "checkout-cli-v1.4.2-linux-amd64.tar.gz.sha256" \
  "${DOWNLOADS_API}/checkout-cli-v1.4.2-linux-amd64.tar.gz.sha256"

sha256sum -c "checkout-cli-v1.4.2-linux-amd64.tar.gz.sha256"
```

Tham số `-L` theo HTTP **302 redirect** tới nội dung file; `-f` yêu cầu curl báo lỗi với nhiều HTTP response không thành công thay vì âm thầm lưu trang HTML lỗi thành file binary. Kiểm tra luôn size/hash thực sau tải.

### 6.5. Xóa một artifact đã được duyệt

**DELETE có hậu quả thực tế**: chỉ dùng trên file sandbox hoặc file mà release owner đã duyệt xóa, không chạy trong repository khác.

```bash
# CHỈ MINH HỌA — thay bằng tên file sandbox đã được duyệt xóa.
curl -fsS -X DELETE \
  -H "Authorization: Bearer ${BITBUCKET_ACCESS_TOKEN}" \
  "${DOWNLOADS_API}/checkout-cli-demo-obsolete.zip"
```

Khi thành công, API trả `204 No Content`. Xóa file Downloads **không phải `git rm`**, cũng không thể thu hồi các bản sao người dùng đã tải về trước đó. Không xóa hàng loạt nếu chưa kiểm tra lưu trữ, release note và backup.

### 6.6. PowerShell và vấn đề token

Ở Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`. Dùng `curl.exe` nếu muốn cú pháp curl trong ví dụ; biến môi trường có dạng `$env:BITBUCKET_ACCESS_TOKEN` chứ không phải `${BITBUCKET_ACCESS_TOKEN}`. Không đặt token vào URL hoặc ghi `echo` token ra console.

Để dùng **Atlassian API token** theo cách tài liệu upload Pipelines đưa ra, có thể dùng `--user "${ATLASSIAN_ACCOUNT_EMAIL}:${ATLASSIAN_API_TOKEN}"` trong môi trường CI bảo mật. Lệnh này có thể để lộ dữ liệu trên process list hoặc log nếu debug; ưu tiên cơ chế secrets/pipe của tổ chức, hạn chế log shell và tuyệt đối không bật `set -x`.

## 7. Bảo đảm tệp phân phối được kiểm tra sau thao tác

Sau upload qua UI hoặc API, cần:

1. List đúng workspace/repo và xác nhận tên file có trong Downloads.
2. Kiểm tra filename không bị thay đổi ký tự đặc biệt.
3. Tải một bản mới từ endpoint Downloads thay vì chỉ đọc bản build tại máy tác giả.
4. So SHA-256 giữa file gốc được duyệt và file vừa tải.
5. Thử mở/giải nén trong môi trường an toàn; lưu log không chứa dữ liệu nhạy cảm.
6. Kiểm tra release metadata: commit SHA, pipeline run, owner, timestamp.
7. Cập nhật README/release record để người nhận biết cách lấy phiên bản.

**Một thông báo upload thành công không đồng nghĩa file đã được kiểm thử.** Ngược lại, file có checksum đúng chưa chứng minh pipeline tạo nó đã chạy test phù hợp.

## 8. Tự động publish từ Bitbucket Pipelines

### 8.1. Tại sao cần một bước publish riêng?

Trong Bitbucket Pipelines, cấu hình `artifacts:` thường dùng để đưa output giữa các bước build hoặc giữ output của một lần chạy. **Không có nghĩa những file này tự hiện trong repository Downloads.**

Ví dụ:

```yaml
pipelines:
  default:
    - step:
        name: Build test package
        script:
          - mkdir -p dist
          - echo "demo artifact" > dist/demo.txt
        artifacts:
          - dist/**
```

Ví dụ này tạo **Pipelines artifact**, chưa có thao tác POST Downloads. Muốn đưa `dist/demo.txt` vào khu vực Downloads, cần **upload pipe hoặc lời gọi REST API** riêng, với quyền ghi repository phù hợp.

### 8.2. Thiết lập token và secret variables

Tài liệu Atlassian hướng dẫn tạo **Atlassian API token có scopes** và đưa các biến sau vào **Pipelines repository variables** hoặc phạm vi deployment phù hợp:

```text
ATLASSIAN_ACCOUNT_EMAIL = email của tài khoản được phép xuất bản artifact
ATLASSIAN_API_TOKEN     = token có scope ghi, đặt là secured variable
```

Nguyên tắc:

1. Token có `write:repository:bitbucket` và quyền ghi tại **repo đích**.
2. Không hardcode token trong `bitbucket-pipelines.yml`.
3. Tránh ghi token vào output, PR comment, test report hoặc log debug.
4. Có người chịu trách nhiệm tạo, xoay vòng, thu hồi token và xử lý trường hợp leak.
5. Nếu chạy trên runner tự quản lý, giới hạn network, identity và khả năng truy cập secret.
6. Không cấp credential phát hành cho nhánh không đáng tin hoặc PR từ fork mà chính sách không cho phép.

### 8.3. Atlassian upload pipe

Atlassian cung cấp **`atlassian/bitbucket-upload-file`** cho Pipelines. Ví dụ minh họa sử dụng Go và custom pipeline (được khởi chạy theo quy trình phát hành):

```yaml
image: golang:1.25.0

pipelines:
  custom:
    publish-checkout-cli:
      - step:
          name: Build and publish demo CLI
          script:
            - go test ./...
            - go build -o checkout-cli-v1.4.2-linux-amd64 ./cmd/checkout-cli
            - sha256sum checkout-cli-v1.4.2-linux-amd64 > checkout-cli-v1.4.2-linux-amd64.sha256
            - pipe: atlassian/bitbucket-upload-file:0.7.5
              variables:
                ATLASSIAN_ACCOUNT_EMAIL: $ATLASSIAN_ACCOUNT_EMAIL
                ATLASSIAN_API_TOKEN: $ATLASSIAN_API_TOKEN
                FILENAME: "checkout-cli-v1.4.2-linux-amd64"
            - pipe: atlassian/bitbucket-upload-file:0.7.5
              variables:
                ATLASSIAN_ACCOUNT_EMAIL: $ATLASSIAN_ACCOUNT_EMAIL
                ATLASSIAN_API_TOKEN: $ATLASSIAN_API_TOKEN
                FILENAME: "checkout-cli-v1.4.2-linux-amd64.sha256"
```

**Giả định của mẫu:** Repository có ứng dụng Go tại `./cmd/checkout-cli`, máy build được cấu hình phù hợp, Pipelines được bật và token có quyền đúng. Phiên bản pipe `0.7.5` xuất hiện trong tài liệu được tham khảo; khi triển khai phải kiểm tra version đang được hỗ trợ và chốt version đã qua kiểm thử. File binary được tạo trong môi trường Linux; target OS/CPU và phụ thuộc thực tế cần được QA riêng.

Điểm cần đặc biệt cẩn trọng: **mẫu dùng một version file cố định để dễ học**. Không chạy lại trên Downloads thật với cùng tên release `v1.4.2` nếu file đã tồn tại. Mỗi bản mới phải có version/filename khác và được release owner chấp thuận.

### 8.4. Sử dụng curl từ Pipelines

Nếu đội không dùng pipe, Atlassian cũng mô tả POST multipart trong build script. Ví dụ dành cho step CI có variables bảo mật và curl:

```bash
UPLOAD_URL="https://api.bitbucket.org/2.0/repositories/${BITBUCKET_REPO_OWNER}/${BITBUCKET_REPO_SLUG}/downloads"

curl -fsS -X POST \
  --user "${ATLASSIAN_ACCOUNT_EMAIL}:${ATLASSIAN_API_TOKEN}" \
  --form "files=@checkout-cli-v1.4.2-linux-amd64" \
  "$UPLOAD_URL"
```

Đây là **Basic auth với email + Atlassian API token** theo ví dụ chính thức. Bảo vệ biến bí mật và tránh `set -x`; credential có thể bị lộ trong process arguments của một số môi trường. Nếu cần chuẩn an toàn cao hơn, dùng pipe hoặc cơ chế xác thực do tổ chức kiểm soát.

`BITBUCKET_REPO_OWNER` và `BITBUCKET_REPO_SLUG` là biến do Pipelines cung cấp cho repo chạy build trong những flow được hỗ trợ. Nếu upload sang **repo khác**, cần thay URL bằng workspace/repository đích và cấp quyền cụ thể; không tự cho rằng token nguồn có quyền ghi nơi nhận.

### 8.5. Cổng kiểm soát trước khi publish

| Cổng | Bằng chứng cần xác minh |
| --- | --- |
| **Nguồn** | Commit SHA/tag và branch được phê duyệt, diff PR đã review. |
| **Build** | Toolchain/version, pipeline run, log và test/scan bắt buộc. |
| **Artifact** | Đúng tên version, target architecture, đã đóng gói đúng nội dung. |
| **Secrets** | Không có token/PII trong file; CI variable được bảo vệ. |
| **Chống ghi đè** | Tên file chưa tồn tại trong Downloads; release không chạy trùng. |
| **Checksum** | Hash được tính từ artifact phát hành và có bản công bố đáng tin. |
| **Phê duyệt** | Release owner/chính sách rollout đã cho phép. |
| **Sau upload** | Download lại file và xác minh hash trước khi gửi link. |

Nếu automation chỉ `GET list` rồi `POST`, vẫn có thể có **race condition** khi hai pipeline đồng thời upload cùng filename. Muốn bảo đảm bất biến mạnh phải có cơ chế điều phối/locking hoặc dùng artifact registry hỗ trợ immutability.

### 8.6. Upload không đồng nghĩa deploy

Tệp xuất hiện trong Downloads chỉ có nghĩa nó được đặt ở kênh phân phối. Nó **chưa tự được cài** lên staging, production hay máy khách. Một deployment thực tế cần job, quyền môi trường, artifact cụ thể, kết quả smoke test/health check và release record. Khi dùng webhook để kích hoạt bước sau upload, consumer phải xác minh event, chống xử lý trùng và ràng buộc môi trường triển khai.

## 9. Bảo mật, quyền truy cập và chuỗi cung ứng

### 9.1. Private repository không phải kênh chia sẻ công khai

Với repo private:

- Người nhận cần quyền **Read** hợp lệ; biết URL không tự được quyền tải.
- Không gửi chung token/SSH key/mật khẩu của người khác để “mở link”.
- Không đổi repository thành public chỉ để chia sẻ một binary.
- Không dán redirect URL tạm chứa thông tin xác thực vào ticket công khai.
- Khi cần phát cho đối tác hoặc người ngoài, dùng kho phân phối đã được tổ chức duyệt, với chính sách truy cập phù hợp.

### 9.2. Kiểm tra nội dung archive và binary

Trước upload, rà soát:

1. Có file `.env`, private key, access token, cert chứa private material hay không.
2. Có dump database, log chứa thông tin khách hàng hoặc dữ liệu nội bộ không được chia sẻ hay không.
3. Có dependency/license cấm tái phân phối không.
4. Artifact được build từ đúng commit đã review, có bị chèn file ngoài pipeline không.
5. Có mã độc, lỗ hổng dependency hoặc binary được thay thế sau scan không.
6. Có cần SBOM, chữ ký hoặc provenance để xác minh nhà phát hành không.

Một file ZIP có tên giống tài liệu vẫn có thể chứa secret. **Không chỉ kiểm tra filename hoặc kích thước.**

### 9.3. Quyền ghi có thể thay thế file không cần commit

Vì tệp Downloads ngoài Git history và **upload cùng tên thay thế file**, một tài khoản có quyền ghi Downloads có thể ảnh hưởng bản được phân phối mà không phải tạo PR. Do đó:

- Hạn chế tài khoản/token có quyền publish.
- Có bước phê duyệt/đối soát trước khi upload bản chính thức.
- Lưu release record, checksum và identity của job/người thực hiện.
- Theo dõi việc thay đổi bất thường của file đã phát hành.
- Xử lý ghi đè không được ủy quyền như rủi ro **supply chain**, không chỉ lỗi UI.
- Dùng chữ ký, artifact attestations hoặc kho lưu bất biến khi mục tiêu bảo mật yêu cầu.

### 9.4. Runner và webhook

Nếu sử dụng **self-hosted runner**, kiểm tra quyền mạng, filesystem và credential của runner. Một job build ở runner có quyền production không nên tự sử dụng token phát hành cho mọi PR. Webhook consumer cũng cần xác minh người gửi, xử lý retry/idempotency, không tin một event chỉ vì có version/file name hợp lệ.

## 10. Quản lý vòng đời tệp và lưu giữ

Downloads không phải hệ thống release governance đầy đủ. Nhóm nên có trạng thái tối thiểu:

```mermaid
flowchart LR
    A["Prepared<br/>build + checksum"] --> B["Reviewed<br/>tests + approval"]
    B --> C["Published<br/>Downloads"]
    C --> D["Verified<br/>hash + smoke test"]
    D --> E["Distributed<br/>release record"]
    E --> F{"Còn cần giữ?"}
    F -- "Có" --> G["Retained<br/>theo chính sách"]
    G --> F
    F -- "Không" --> H["Duyệt xóa và sao lưu"]
    H --> I["Delete + ghi audit"]
```

### 10.1. Mẫu retention policy

| Nhóm artifact | Cách quản lý đề xuất |
| --- | --- |
| Build tạm trước review | Dùng Pipeline artifacts, không công bố Downloads chính thức. |
| Release đang hỗ trợ | Giữ link/version/hash, có owner và thông tin người sử dụng. |
| Release đã hết hỗ trợ | Thông báo deprecation, kiểm tra người dùng trước khi xóa. |
| Artifact có lỗi bảo mật | Ngừng phân phối, báo Security, rotate secret nếu lộ, giữ bằng chứng incident. |
| Dữ liệu mẫu QA | Xác minh không có PII/license hạn chế, gắn version và thời hạn phù hợp. |
| Bản phục vụ audit/rollback | Lưu trong kho bảo đảm retention theo chính sách; không chỉ tin một link Downloads. |

**Không mặc định Atlassian lưu tệp vô thời hạn hoặc cung cấp nút phục hồi version cũ.** Thời gian lưu và backup phải dựa trên quy định tổ chức, gói dịch vụ và thông tin thực tế.

### 10.2. Trước khi xóa một file

1. Xác định workspace, repo, filename **và checksum** chính xác.
2. Kiểm tra README, Jira, PR, release notes, hệ thống triển khai hoặc khách hàng có dùng URL đó không.
3. Xác nhận bản thay thế và vị trí sao lưu nếu chính sách yêu cầu.
4. Xin release owner phê duyệt, lưu lý do.
5. Xóa **đúng tên** qua UI/API trong phạm vi cho phép.
6. Xác minh link không còn truy cập được, cập nhật tài liệu phát hành.
7. Thông báo người bị ảnh hưởng và ghi hồ sơ xử lý.

Xóa Downloads không thu hồi những bản đã được tải trước đó, không thay thế thu hồi token hoặc rollback triển khai.

## 11. Case study: phát hành công cụ kiểm thử Checkout

### 11.1. Bối cảnh

Nhóm Checkout quản lý repo private `acme-lab/checkout-api`. QA cần chạy công cụ `checkout-cli` bản `v1.4.2` trên Linux x86-64 để xác minh đơn hàng, không được sử dụng dữ liệu production thật. Dịch vụ được review qua PR và có build Pipelines.

**Yêu cầu phát hành:**

- Tệp rõ version và platform.
- Có SHA-256 và tài liệu cách chạy.
- Có nguồn mã, commit/tag và pipeline run.
- Không chứa secret/dữ liệu cá nhân.
- Không ghi đè `v1.4.1` đang được nhóm khác sử dụng.
- QA xác minh tệp tải về trước khi thực thi.

### 11.2. Bộ file đề xuất

```text
checkout-cli-v1.4.2-linux-amd64.tar.gz
checkout-cli-v1.4.2-linux-amd64.tar.gz.sha256
checkout-cli-v1.4.2-manifest.json
checkout-cli-v1.4.2-release-notes.md
```

### 11.3. Quy trình thực hiện

1. Developer hoàn tất PR sửa công cụ, reviewer kiểm tra diff/test; merge checks được đáp ứng.
2. Release owner chọn SHA/tag chính thức và xác định version `v1.4.2`.
3. Pipeline build, scan và đóng gói, tạo checksum từ file phát hành thực.
4. Kiểm tra tên version chưa được publish và quyền token của step upload.
5. Sau khi có phê duyệt, upload bộ file vào Downloads ở repo đúng.
6. Download lại một bản riêng, so checksum và thử chạy trên sandbox.
7. Cập nhật Jira/release notes với link, SHA, run ID, checksum và QA result.
8. Theo dõi người dùng và vòng đời release.

### 11.4. Sự cố ghi đè bản v1.4.2

Một pipeline khác upload binary thử nghiệm với cùng tên `checkout-cli-v1.4.2-linux-amd64.tar.gz`. URL không đổi nhưng hash khác. Đội cần:

- **Tạm dừng chia sẻ** link, tránh để QA tiếp tục tải bản không rõ nguồn.
- So checksum của bản đã phê duyệt và bản đang tồn tại; tìm run/identity thực hiện POST.
- Kiểm tra liệu file chứa secret hoặc thay đổi không được ủy quyền không.
- Thông báo release owner/Security khi phù hợp; không tự đổi manifest để khớp binary sai.
- Publish **bản mới với tên/version mới** sau test và phê duyệt, không che mất audit.
- Cập nhật quyền token và quy trình chống trùng filename.

**Bài học:** Downloads thuận tiện nhưng không tự bảo vệ tính bất biến. Chuỗi bằng chứng version/SHA/hash/release record quan trọng hơn một URL có vẻ cố định.

## 12. Khắc phục lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Không thấy menu Downloads | Free plan bị hạn chế, giao diện thay đổi hoặc sai repo | Xem Plan details, quyền và tài liệu hiện hành. |
| Không có Add files | Gói hoặc quyền ghi không cho phép | Kiểm tra policy; không bypass qua token khác. |
| API `GET /downloads` trả 403 | Thiếu quyền Read hoặc scope đọc | Xác minh repo và `read:repository:bitbucket`. |
| Upload trả 401 | Token sai/hết hạn, xác thực Basic/Bearer không phù hợp | Kiểm tra loại token, email, expiry, không gửi token cho support. |
| Upload trả 403 | Thiếu quyền Write, scope ghi hoặc gói không hỗ trợ | Xem `write:repository:bitbucket` và giới hạn plan. |
| POST trả 400/406 | Form field, file hoặc request không hợp lệ | Dùng multipart `files=@...`, xem HTTP response đã ẩn secret. |
| API list rỗng nhưng có source ZIP | API chỉ liệt kê file upload | Phân biệt archive link với Downloads artifact. |
| File upload bị đổi tên | Ký tự đặc biệt bị chuẩn hóa | Dùng tên ASCII gồm chữ/số/`-`/`_`/`.` và đối chiếu kết quả. |
| File cũ thay đổi dù URL không đổi | File trùng tên bị thay thế | Dừng dùng, so hash, ghi incident và đổi version. |
| GET trả redirect 302 | API trả URL nội dung tệp | Dùng `curl -L`. |
| Tải về file HTML lỗi | Không kiểm tra HTTP status, auth/redirect lỗi | Dùng `-fL`, kiểm tra content và SHA. |
| GET 404 | Sai workspace/slug/tên hoặc file đã bị xóa | List đúng repo và so filename, xem hồ sơ phát hành. |
| Upload file lớn lỗi | Quá ngưỡng công bố, timeout hoặc mạng | Kiểm tra giới hạn, chia quy trình hoặc dùng kho artifact chuyên dụng. |
| `curl` trên PowerShell khác hướng dẫn | Alias PowerShell | Dùng `curl.exe` hoặc cmdlet tương ứng. |
| Hash tải về không khớp | Sai version, file bị ghi đè hoặc lỗi truyền | Dừng thực thi và điều tra nguồn. |
| File có trong Pipelines artifacts nhưng Downloads không có | Chưa có bước publish | Thêm upload pipe/REST theo chính sách. |
| Pipe báo thiếu file | Đường dẫn sai hoặc artifact không truyền qua steps | Kiểm tra script build và khai báo `artifacts:`. |
| Link private repo không mở cho đối tác | Người nhận thiếu quyền | Dùng kênh phân phối được phê duyệt, không share token. |
| Không biết binary được build từ commit nào | Thiếu metadata/release record | Bổ sung SHA, pipeline run, checksum từ lần sau. |

### 12.1. Thứ tự chẩn đoán nhanh

1. Đúng workspace/repository và tên file?
2. Workspace có hỗ trợ Downloads theo **gói hiện tại** không?
3. Danh tính/token có đúng quyền đọc hoặc ghi không?
4. Artifact là file upload hay ZIP source tự sinh?
5. Pipeline đã chạy bước upload hay mới chỉ lưu `artifacts:`?
6. Form POST dùng đúng `files`, file còn tồn tại ở runtime không?
7. GET có theo redirect; HTTP status và kích thước thực thế nào?
8. Checksum có khớp nguồn được phê duyệt?
9. Nếu vẫn lỗi, gửi lỗi đã **loại secret/PII** cho quản trị viên hoặc Atlassian Support.

Không liên tục POST lại cùng filename khi đang chẩn đoán, vì có thể **thay thế file đang được người khác sử dụng**.

## 13. Bài thực hành: phân phối một gói demo có checksum

**Bối cảnh:** Workspace sandbox `devops-lab` có repository `downloads-practice`. Nếu workspace không được phép dùng Downloads (ví dụ Free), người học vẫn làm phần chuẩn bị, viết lệnh và mô phỏng kết quả, **không thử lách giới hạn**.

### Phần A — Chuẩn bị

1. Tạo một tệp văn bản demo không chứa thông tin nhạy cảm.
2. Đóng gói thành `demo-guide-v0.1.0.zip`.
3. Viết README gồm mục đích, version, cách giải nén, người phụ trách.
4. Tính `demo-guide-v0.1.0.zip.sha256` từ byte của file.
5. Nếu có source repo, ghi commit SHA thật; nếu mô phỏng, ghi **mô phỏng** thay vì bịa SHA.

### Phần B — Quan sát UI

1. Mở đúng repo, kiểm tra gói workspace và mục Downloads.
2. Phân biệt source archive ZIP với file do người dùng upload.
3. Nếu có quyền Write và giảng viên cho phép, upload demo ZIP và checksum; nếu không, ghi rõ hạn chế.
4. Tải về bản mới, tính hash và so với bản trước upload.
5. Ghi tên file và link ổn định vào release record.

### Phần C — REST API

1. Giải thích cần scope nào để list/get và scope nào để POST/delete.
2. Soạn lệnh `GET /downloads`, đọc JSON và cách theo pagination.
3. Soạn `POST` multipart `files=@demo-guide-v0.1.0.zip`.
4. Soạn `GET` theo redirect `-L`, cách phát hiện lỗi HTTP và kiểm tra SHA.
5. Chỉ thực hiện `DELETE` nếu được giảng viên cấp quyền xóa file **do chính lab tạo**.

### Phần D — Phân tích ghi đè

Giả sử một pipeline khác upload file có nội dung khác nhưng vẫn tên `demo-guide-v0.1.0.zip`:

- Điều gì xảy ra với file đang có?
- Vì sao link cũ không còn bảo đảm cùng nội dung?
- Cần thông báo ai và kiểm chứng hash nào?
- Tại sao bản mới nên có version khác?
- Làm sao cải thiện quyền và bước phê duyệt?

Không tạo sự cố ghi đè thật trong repo dùng chung.

### Phần E — Tự động hóa và vận hành

1. Nhận diện bước nào trong mẫu Pipelines tạo file, bước nào upload.
2. Giải thích vì sao `artifacts:` không tự publish sang Downloads.
3. Chỉ ra nơi lưu token và ảnh hưởng khi dùng runner tự quản lý.
4. Ghi cổng kiểm tra cần đạt trước khi phát hành chính thức.
5. Nêu giải pháp thay thế khi Downloads không phù hợp: kho package, object storage hoặc release service được tổ chức duyệt.

### Tiêu chí nghiệm thu

| Tiêu chí | Dấu hiệu đạt |
| --- | --- |
| Phân biệt cơ chế | Biết Source ZIP, Downloads, Git LFS, Pipelines artifacts và registry khác nhau. |
| Đúng gói dịch vụ | Không giả định Free có Downloads, không bypass hạn chế. |
| Quản lý tên | File có version, tránh trùng tên release. |
| Nguồn gốc | Có SHA, pipeline run và owner, hoặc ghi rõ chỉ mô phỏng. |
| Toàn vẹn | Có SHA-256 và kiểm tra file tải về. |
| REST API | Hiểu list/upload/download/delete, scope và redirect. |
| Bảo mật | Không để lộ token, dữ liệu cá nhân hay binary chưa kiểm tra. |
| Vòng đời | Có kế hoạch retention, thu hồi và xử lý bản bị thay thế. |

## 14. Checklist bàn giao cho QA và người nhận

- [ ] Đã xác minh đúng repository và tệp phát hành?
- [ ] Tên có version, nền tảng, kiến trúc và phần mở rộng rõ?
- [ ] Có checksum SHA-256 và kênh kiểm chứng nguồn hash đáng tin?
- [ ] Có hướng dẫn cài/chạy và giới hạn sử dụng?
- [ ] Commit/tag, PR và pipeline run tạo file đã được ghi?
- [ ] CI/test/scan có kết quả thật trên revision phù hợp?
- [ ] File được tải lại từ Downloads và kiểm tra hash khớp?
- [ ] Không chứa secret, PII hoặc nội dung có license không được phân phối?
- [ ] Người nhận có quyền truy cập hợp lệ, không cần chia sẻ credential?
- [ ] Có đầu mối hỗ trợ, cách báo lỗi và quy trình thu hồi bản lỗi?
- [ ] Không ghi đè filename của release đã công bố?

Nếu chưa đạt một tiêu chí quan trọng, không phát hành dựa trên giả định “upload đã thành công nên dùng được”.

## 15. Câu hỏi tự kiểm tra

**1. Downloads khác Source ở điểm nào?**  
Source theo dõi mã/file qua commit Git; file upload vào Downloads nằm ngoài lịch sử Git và cần version/checksum riêng.

**2. Tại sao GET danh sách Downloads không có ZIP repository tự sinh?**  
Vì endpoint chỉ liệt kê file do người dùng upload, không liệt kê link archive nguồn.

**3. Nếu tải lên tệp trùng tên thì sao?**  
Tệp đang có trong Downloads sẽ bị **thay thế**; không được tạo một phiên bản Git mới cho file đó.

**4. Vì sao không nên dùng `latest.zip` là file phát hành duy nhất?**  
Vì tên và URL có thể giữ nguyên trong khi nội dung đổi, làm khó truy vết và tái hiện bản đã được kiểm thử.

**5. Pipelines `artifacts:` có tự xuất file vào Downloads không?**  
Không. Cần một bước publish dùng upload pipe hoặc API.

**6. API upload cần method và field gì?**  
`POST /repositories/{workspace}/{repo_slug}/downloads` với form multipart có field `files=@file`.

**7. Vì sao GET tệp bằng curl cần `-L`?**  
Vì API có thể trả redirect `302` tới nội dung file.

**8. Quyền đọc/ghi API token khác nhau thế nào?**  
Với Atlassian scoped API token, list/get cần `read:repository:bitbucket`, upload/delete cần `write:repository:bitbucket` và quyền repository phù hợp.

**9. Workspace Free có chắc vẫn upload Downloads được không?**  
Không. Atlassian đã hạn chế tính năng từ năm 2025; phải xem plan hiện tại.

**10. SHA-256 có chứng minh tuyệt đối nhà phát hành không?**  
Không. Hash giúp so tính toàn vẹn byte; muốn xác minh nguồn phát hành cần kênh hash đáng tin hoặc chữ ký/attestation phù hợp.

**11. Upload thành công đồng nghĩa production đã cập nhật?**  
Không. Downloads là nơi phân phối tệp; deployment và kiểm chứng runtime có bằng chứng khác.

**12. Khi người ngoài không thể tải file private repo, có nên chuyển repo thành public?**  
Không chỉ vì lỗi tải. Dùng kênh phân phối hoặc cấp quyền hợp lệ.

**13. Xóa file Downloads có xóa mọi bản sao đã tải không?**  
Không. Người dùng có thể vẫn giữ file local, nên cần quy trình thu hồi và thông báo riêng.

**14. Nếu checksum không khớp sau tải, nên làm gì?**  
Ngừng chạy file, so với bản gốc đã phê duyệt, kiểm tra bị ghi đè hoặc lỗi truyền, báo owner/Security khi có dấu hiệu bất thường.

**15. Khi nào nên dùng artifact registry thay Downloads?**  
Khi cần retention rõ, dung lượng/phân phối lớn, kiểm soát quyền chặt, tính bất biến, version và provenance nâng cao.

## Tài liệu tham khảo

1. [Bitbucket Cloud REST API — Downloads](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-downloads/) — List, multipart upload, download redirect, delete, scopes và việc tệp trùng tên bị thay thế.
2. [Deploy build artifacts to Bitbucket Downloads — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/deploy-build-artifacts-to-bitbucket-downloads/) — Scoped API token, Pipeline variables, Atlassian upload pipe, curl.
3. [Download a file from the Downloads section — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/download-a-file-from-the-downloads-section-of-a-repository/) — Tải file được upload qua API.
4. [How to download repositories using the API — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/how-to-download-repositories-using-the-api/) — Phân biệt ZIP source và file upload.
5. [What characters are allowed in filenames in Downloads — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/kb/what-characters-are-allowed-in-the-filename-when-uploading-to-downloads-section/) — Ký tự an toàn trong tên file.
6. [What are the repository and file size limits? — Atlassian Documentation](https://confluence.atlassian.com/bbkb/what-are-the-repository-and-file-size-limits-1167700604.html) — Giới hạn kích thước file/upload/ZIP và repository.
7. [Important changes coming to Bitbucket Cloud's free plan — Atlassian Blog](https://www.atlassian.com/blog/bitbucket/important-changes-coming-to-bitbucket-clouds-free-plan) — Hạn chế Downloads trên workspace Free từ năm 2025.
8. [Storage policy for Git LFS with Bitbucket — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/storage-policy-for-git-lfs-with-bitbucket/) — Chính sách lưu trữ LFS, phân biệt với Downloads.

## Tóm tắt

Downloads trên Bitbucket Cloud có thể dùng để phân phối binary và file đóng gói gắn với một repository, nhưng **file upload không được Git version hóa** và **upload trùng tên thay thế file cũ**. Trước khi sử dụng phải kiểm tra **gói dịch vụ** (đặc biệt hạn chế Free), quyền truy cập và giới hạn kích thước. Một release đáng tin cần tên **versioned**, **commit SHA**, **pipeline run**, **checksum**, tài liệu hướng dẫn, người sở hữu và kế hoạch giữ/xóa. REST API cung cấp các thao tác list, upload, download và delete; Pipelines phải publish riêng vì build artifacts không tự xuất hiện trong Downloads. Khi cần bảo đảm provenance, phân phối lớn hoặc retention/immutability mạnh, hãy cân nhắc kho artifact chuyên dụng. Quản lý đúng vòng đời và chuỗi bằng chứng giúp nhóm sử dụng Bitbucket để cộng tác, kiểm thử và phát hành DevOps an toàn, dễ truy vết.


# Path traversal liên quan: bảo vệ ranh giới đường dẫn tệp trong phòng chống injection

> **Chương:** File và path  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Phạm vi:** Path traversal (directory traversal), các cơ chế liên quan như local file inclusion, unsafe file download/upload, Zip Slip, symlink traversal, URL path decoding và các điểm giao với command injection. Trọng tâm là **không cho dữ liệu không tin cậy quyết định tài nguyên ngoài phạm vi được phép**, thay vì chỉ lọc vài chuỗi nguy hiểm.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **path traversal** và vì sao nó là một lỗi vượt **ranh giới đường dẫn/tài nguyên**, có quan hệ với injection nhưng không đồng nhất với SQL hoặc OS command injection.
2. Phân tích những nguồn input chưa tin cậy đi vào **filesystem sinks** như mở tệp, tải về, ghi tệp, xóa tệp, giải nén archive hoặc tạo báo cáo.
3. Phân biệt `../`, đường dẫn tuyệt đối, các ký tự phân tách trên POSIX/Windows, URL encoding, Unicode, symbolic links và filesystem aliases.
4. Tránh các biện pháp không đủ như `replace("../", "")`, so sánh tiền tố chuỗi, lọc extension hoặc chỉ gọi `normalize`.
5. Xây mô hình **ID → metadata do server quản lý → file được kiểm tra quyền**, hoặc root cố định + allowlist segment, canonical path containment và giới hạn filesystem capabilities.
6. Nhận ra **time-of-check/time-of-use (TOCTOU)** và khi nào cần thao tác qua directory handle/`openat`-style API để chống symlink race.
7. Xử lý riêng các tình huống upload, download, archive extraction, static file hosting và template/resource loading.
8. Viết kiểm thử POSIX/Windows, symlink, archive, permission, URL decoding và concurrency để xác minh không có truy cập ngoài phạm vi cho phép.

## 1. Path traversal là gì?

**Path traversal** (còn gọi là *directory traversal*) xuất hiện khi một ứng dụng cho phép người dùng hoặc nguồn dữ liệu bên ngoài tác động vào đường dẫn tệp, và hệ điều hành/thư viện xử lý đường dẫn đó để truy cập tài nguyên **vượt ra ngoài thư mục hoặc tập tài nguyên được phép**.

Một endpoint ví dụ:

```http
GET /api/files/download?name=report-2026.pdf
```

Backend có ý định chỉ đọc các báo cáo trong:

```text
/srv/app/reports/
    report-2026.pdf
    summary-2026.pdf
```

Nhưng nếu code ghép `name` vào đường dẫn mà không kiểm soát, những thành phần có nghĩa như `..` có thể khiến lookup hướng tới tệp nằm ngoài `/srv/app/reports/`.

Ví dụ để **minh họa cú pháp**:

```text
Tên hợp lệ:                  report-2026.pdf
Đầu vào có traversal:        ../private/demo.txt
Đường dẫn được ghép:         /srv/app/reports/../private/demo.txt
Đường dẫn sau chuẩn hóa:     /srv/app/private/demo.txt
```

`demo.txt` là tên file giả, không phải đề xuất truy cập hệ thống thật. Điểm quan trọng là **thành phần `..` có ngữ nghĩa điều hướng thư mục**, khác với một text thông thường. Khi filesystem API nhận một path, chuỗi đó trở thành **chỉ thị chọn tài nguyên**.

### 1.1. Các hậu quả thường gặp

- **Arbitrary file read:** đọc tài liệu hoặc cấu hình nằm ngoài phạm vi user được phép.
- **Arbitrary file write/overwrite:** thay thế file khác, thay cấu hình hoặc ghi vào nơi ứng dụng không dự kiến.
- **File deletion/rename:** xóa/di chuyển file ngoài phạm vi.
- **Thông tin lộ gián tiếp:** lỗi khác nhau tiết lộ file tồn tại, quyền truy cập hoặc cấu trúc thư mục.
- **Kết hợp lỗi khác:** đọc một file có token/secret rồi dùng vào hành động khác; ghi file vào vị trí có khả năng bị thực thi hoặc được server phục vụ.

Tác động thực tế còn phụ thuộc quyền của process, filesystem layout, container mounts, ACL, symlink, và business authorization. **Không phải chuỗi `../` nào cũng thành công** — lỗ hổng cần một đường đi từ input đến resource operation ngoài chính sách.

### 1.2. Path traversal có phải injection không?

Trong SQL injection, dữ liệu chưa tin cậy bị ghép thành **SQL syntax**. Với command injection, input bị diễn giải như **shell syntax**. Với path traversal, input tác động vào **cú pháp đường dẫn và quá trình resolve tài nguyên**.

Chúng cùng nguyên tắc phòng vệ:

> **Không để dữ liệu ngoài kiểm soát cấu trúc hay quyền hạn mà ứng dụng dùng để thực hiện một hành động.**

Tuy nhiên, path traversal có cơ chế và biện pháp riêng: **chính sách tài nguyên, path component validation, canonicalization, filesystem handles, quyền và authorization**. Escape dấu nháy kiểu SQL hoặc HTML không giải quyết vấn đề đường dẫn.

## 2. Những nơi có thể phát sinh path traversal

Không chỉ download endpoint mới liên quan đến path traversal.

| Tình huống | Dữ liệu có thể điều khiển | Tác động cần xem |
|---|---|---|
| Download file | `name`, `fileId`, `folder` | Đọc ngoài thư mục/ngoài quyền |
| Upload file | `filename`, `relativePath` | Ghi đè file, đặt file vào nơi nguy hiểm |
| Ảnh/avatar | Storage key, thumbnail path | Đọc/chỉnh file người khác |
| Export report | Output filename, directory | Ghi ra đường dẫn tùy ý, lộ artifact |
| Import CSV/XML | Source filename | Mở file nguồn ngoài ý định |
| Archive extraction | Entry name bên trong ZIP/TAR | **Zip Slip** khi extract ra ngoài output root |
| Static file server | URL path được map vào filesystem | Vượt web root, lộ file riêng |
| Localization/template | `locale`/`templateName` | Load template/config tùy ý |
| Plugin/resource loader | Path module, icon, document | Load file hoặc code ngoài allowlist |
| Backup/restore | File destination, archive member | Ghi/restore ngoài phạm vi |
| Log viewer | Log filename/query | Đọc log của tenant hoặc file khác |
| Symlink/hardlink | Target và directory entries | Bypass containment dù input chỉ là tên hợp lệ |

### 2.1. Source có thể đã qua nhiều bước

Nguồn dữ liệu chưa tin cậy gồm:

- HTTP query, route parameters, JSON body, multipart `filename`.
- Message queue hoặc webhook từ đối tác.
- Tên file và entry path bên trong một archive upload.
- Giá trị trong database từng do người dùng nhập.
- Metadata của object storage do client hoặc hệ thống khác cung cấp.
- Tên file do model AI, công cụ OCR hoặc hệ thống tự động gợi ý.

**Stored path traversal** có thể xuất hiện khi giá trị được lưu vào DB hôm trước và worker hôm nay mới dùng giá trị đó để mở file. “Đã lưu trong DB” không tự làm path trở nên đáng tin.

### 2.2. Sink cần kiểm tra

Các thao tác nhạy cảm gồm:

```text
read/open
write/create/truncate
delete/unlink
rename/move/copy
list directory
extract archive
load template/config/resource
invoke external tool with filename
resolve object-storage key
```

Bảo vệ phải áp dụng **ở nơi quyết định tài nguyên cuối cùng**. Nếu một service validate path nhưng sau đó gửi nguyên path sang thư viện khác có quy tắc resolve khác, ranh giới bảo vệ có thể bị vượt qua.

## 3. Vì sao chuỗi đường dẫn không phải dữ liệu “phẳng”?

Một path được giải thích theo quy tắc của filesystem, hệ điều hành, thư viện và đôi khi còn qua các tầng URL/router.

### 3.1. Relative path và thành phần `..`

Trên nhiều hệ thống, `.` chỉ thư mục hiện tại và `..` chỉ thư mục cha. Ví dụ:

```text
base:           /srv/app/reports
user input:     2026/../summary.csv
normalized:     /srv/app/reports/summary.csv
```

Không phải mọi `..` đều dẫn tới escape root, nhưng **cho người dùng kiểm soát arbitrary relative path** làm mô hình quyền khó đảm bảo hơn.

### 3.2. Absolute path

Ngay cả khi không có `..`, người dùng có thể cung cấp **đường dẫn tuyệt đối**. Một số API, ví dụ `path.resolve` của Node.js, có quy tắc ưu tiên thành phần tuyệt đối; không nên mặc định “cứ ghép root vào trước là sẽ nằm dưới root”.

```text
POSIX absolute:  /var/data/demo.txt
Windows drive:   C:\data\demo.txt
Windows UNC:     \\server\share\demo.txt
```

Các ví dụ chỉ minh họa dạng path. Không dùng whitelist string đơn giản như “không có `../`” để xử lý toàn bộ absolute path, drive-relative path, UNC hoặc root của một volume khác.

### 3.3. Separator khác nhau

POSIX thông thường dùng `/`; Windows dùng cả `\` và `/` trong nhiều API. Một hệ thống nhận URL path qua proxy trên Linux nhưng gửi sang worker Windows có thể nhìn cùng string theo **hai bộ quy tắc phân tách khác nhau**.

Ví dụ text `..\demo.txt` có thể không có nghĩa traversal khi parser POSIX coi backslash là ký tự thường, nhưng có thể là **parent traversal** trong một API Windows. Vì vậy kiểm thử phải dùng **đúng nền tảng sẽ resolve path**.

### 3.4. URL percent encoding và nhiều tầng decode

Trong HTTP, các thành phần như `%2e` và `%2f` có thể được decode thành dấu chấm và slash. Một hệ thống gồm CDN → reverse proxy → router → application → filesystem có thể decode ở nhiều điểm.

Ví dụ minh họa:

```text
Raw URL component:        %2e%2e%2fprivate%2fdemo.txt
Sau một lần URL decode:   ../private/demo.txt
```

Nếu tầng kiểm tra và tầng thực thi nhìn **hai biểu diễn khác nhau** (một bên chưa decode, một bên đã decode), filter có thể bị bypass. Ngược lại, **decode lặp lại tùy ý** cũng có thể biến dữ liệu literal thành dấu phân cách mà ứng dụng không dự kiến.

**Quy tắc:** định nghĩa rõ tầng nào decode, **chuẩn hóa đầu vào đúng một cách có chủ đích theo protocol**, rồi validation và sử dụng phải thống nhất trên **cùng representation**. Không xây một vòng “decode cho đến khi không đổi” như sanitizer.

### 3.5. Symlink và filesystem aliases

Một path nhìn như nằm trong root có thể trỏ ra ngoài qua **symbolic link**:

```text
/srv/app/reports/
    report-2026.pdf
    shared -> /srv/app/private/
```

Với `shared/demo.txt`, so sánh lexical path có thể thấy prefix `/srv/app/reports/`; nhưng **filesystem resolution** có thể đi tới `/srv/app/private/demo.txt`. Điều này khác với dấu `..`: không có traversal segment trong input mà vẫn vượt ranh giới.

Ở Windows còn có **reparse points/junctions**; trên Unix còn có hard links và mount points. “Không có symlink” cần được đảm bảo bằng mô hình quyền/FS APIs, không chỉ bằng kiểm tra string.

### 3.6. Những trường hợp đặc thù Windows

Trên Windows có thể có drive letters, drive-relative paths, UNC/network shares, device paths và alternate data streams. Quy tắc normalize, case sensitivity, dấu cách/dấu chấm ở cuối tên, reserved device names có thể khác giữa API và filesystem.

Không nên tự viết một hàm “xóa `..\` và `../`” rồi dùng cross-platform. Nếu sản phẩm triển khai trên Windows, cần **Windows-aware path handling**, allowlist name chặt, API mở file với chính sách tương ứng và kiểm thử reparse points/UNC.

## 4. Những biện pháp không đủ

### 4.1. Chỉ thay thế chuỗi `../`

```python
# KHÔNG AN TOÀN:
filename = user_input.replace("../", "")
path = "/srv/app/reports/" + filename
```

Cách này phụ thuộc vào dạng text, bỏ sót các bộ phân tách hoặc biểu diễn khác và có thể biến đổi một string thành path khác không dự kiến. Đây không phải một policy resource.

### 4.2. Chỉ kiểm tra extension

```python
# KHÔNG ĐỦ:
if user_path.endswith(".pdf"):
    open(base_dir + "/" + user_path, "rb")
```

Extension không chứng minh file thuộc thư mục/tenant được phép. Một relative path ngoài root vẫn có thể kết thúc bằng `.pdf`; symlink cũng có thể dẫn tới file bất kỳ.

### 4.3. Chỉ chuẩn hóa path

```js
// KHÔNG ĐỦ: normalize không chứng minh containment.
const resolved = path.normalize(userPath);
```

Normalization có thể biến `a/../b` thành `b`, nhưng một absolute path hoặc nhiều `..` vẫn có thể đi ra ngoài root. Thêm nữa, lexical normalization thường **không resolve symlink**.

### 4.4. So sánh chuỗi bằng `startsWith(base)`

Giả sử root là `/srv/app/reports`, thì `/srv/app/reports-backup` cũng bắt đầu bằng cùng chuỗi. So sánh **string prefix** không tương đương so sánh **path components**.

```python
# KHÔNG AN TOÀN: trùng tiền tố không có nghĩa là cùng subtree.
if str(candidate).startswith(str(base)):
    return open(candidate, "rb")
```

Cần dùng API so sánh path theo component, trên **path đã resolve phù hợp**, hoặc tốt hơn là **không để người dùng chỉ định path tùy ý**.

### 4.5. Escape HTML/SQL hoặc shell quoting

HTML escaping làm các ký tự HTML có nghĩa thành text trong HTML; SQL parameterization làm data không bị parse thành SQL syntax. Nhưng không có gì trong hai kỹ thuật đó **tự đảm bảo file path nằm dưới một root**.

Nếu path được đưa vào command string còn có **OS command injection**, hãy tách executable + argv và kiểm soát path riêng. Hai ranh giới khác nhau cần hai lớp bảo vệ khác nhau.

## 5. Thiết kế ưu tiên: opaque ID thay vì raw path

Cách đơn giản nhất để giảm bề mặt traversal là **không nhận arbitrary filename/path từ request**.

### 5.1. API theo ID

Thay vì:

```http
GET /api/download?path=2026/customer-42/invoice.pdf
```

Dùng:

```http
GET /api/files/9a89f2c7-98b4-47d3-8b26-4fbaf5a58248/download
```

Backend thực hiện:

1. Xác thực user và xác định tenant.
2. Tìm file record theo ID đã validate.
3. Kiểm tra quyền **đối với chính file record đó**.
4. Lấy storage key **do server cấp** khi upload, không từ raw request.
5. Truy cập storage qua API có phạm vi và quyền tối thiểu.
6. Trả data với headers/MIME/download name đúng chính sách.

### 5.2. Phân tách metadata và storage key

```text
File record:
  id:           9a89f2c7-98b4-47d3-8b26-4fbaf5a58248
  tenant_id:    tenant-42
  owner_id:     user-8
  display_name: invoice.pdf
  storage_key:  9a89f2c798b447d38b264fbaf5a58248.bin
  content_type: application/pdf
  size_bytes:   24819
```

`display_name` là dữ liệu dùng để hiển thị/tải file, **không phải đường dẫn filesystem**. `storage_key` được server sinh và không chứa slash tùy ý; khi đọc phải lấy từ metadata được bảo vệ và kiểm tra integrity/quyền.

**ID có hình dạng UUID không tự chứng minh authorization.** Người dùng có thể biết/đoán ID của người khác; backend phải kiểm tra tenant, owner, role, object permissions và trạng thái file.

### 5.3. Không cho metadata trở thành filesystem policy

Nếu trường `storage_key` trong database từng được import từ một đối tác hoặc có thể bị user sửa trực tiếp, đó vẫn là dữ liệu chưa tin cậy. Phải dùng schema/allowlist key có thể chứng minh không chứa path separators, hoặc migrate keys sang cấu trúc server-owned được kiểm soát.

Lý tưởng là tách hai API:

- **Logical file access:** nhận file ID và xử lý quyền.
- **Storage adapter:** nhận một storage key do server cấp, sử dụng root/bucket cố định; không nhận raw user path.

Đây là mô hình **capability minimization**: một service chỉ có thể thao tác tập tài nguyên mà nó được cấp, thay vì mở mọi path mà process có quyền.


## 6. Khi phải nhận tên file: định nghĩa allowlist đầu vào rõ ràng

Một số API cần nhận một **tên file đơn**, ví dụ người dùng yêu cầu tải `invoice-2026.pdf` trong một thư mục đã cố định. Nếu nghiệp vụ không cần lồng thư mục, hãy **không nhận path**: chỉ nhận một filename theo grammar chặt.

### 6.1. Validate tên, không phải “làm sạch path bất kỳ”

Ví dụ Python:

```python
import re

SAFE_FILE_NAME = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}\.pdf\Z",
    re.ASCII,
)

def validated_pdf_name(raw: object) -> str:
    if not isinstance(raw, str):
        raise ValueError("Expected a file name")
    if not SAFE_FILE_NAME.fullmatch(raw):
        raise ValueError("Invalid file name")
    if raw in {".", ".."}:
        raise ValueError("Invalid file name")
    return raw
```

Đây là một **policy minh họa** dành cho một namespace filename rất hạn chế, không phải regex vạn năng. Nó không chứa slash/backslash/colon, không chấp nhận arbitrary path hoặc Unicode filename, chỉ chấp nhận chữ/số ASCII và một số ký tự định danh.

Một số sản phẩm cần tên Unicode hoặc subdirectory. Khi đó phải **thiết kế schema rõ** cho từng segment và storage key, không nới regex thành `.*`. Quan trọng hơn, **tên hợp lệ vẫn không chứng minh người gọi được phép mở file đó**.

### 6.2. Không cho user đưa extension quyết định loại xử lý

Nếu API chỉ phục vụ PDF, không cần nhận `extension` từ caller rồi ghép vào path. Content type phải dựa trên metadata/kiểm chứng nội dung phù hợp, không chỉ file extension. Với upload, một filename kết thúc bằng `.pdf` không chứng minh file bytes là PDF.

### 6.3. Opaque IDs đơn giản hơn nhiều

Với download/download preview, một file ID do server cấp + metadata được kiểm soát thường an toàn và dễ audit hơn việc cho user chỉ định arbitrary path segment. Nếu cần giữ display filename để tải về, dùng nó riêng cho `Content-Disposition` qua encoder/header API phù hợp, **không dùng làm storage path**.

## 7. Canonicalization và containment: làm đúng nhưng hiểu giới hạn

Khi bắt buộc hỗ trợ một đường dẫn tương đối bên trong thư mục gốc, cần xác định:

1. `base` là thư mục tin cậy và được kiểm soát bởi ứng dụng.
2. Input **phải là relative path** theo grammar được phép.
3. Path được canonicalize bằng API filesystem của platform.
4. Target sau resolution phải nằm trong **subtree của base theo path components**, không chỉ string prefix.
5. Dù containment kiểm tra đúng ở một thời điểm, **symlink race (TOCTOU)** vẫn có thể xuất hiện trước khi file được mở.

### 7.1. Lexical normalize khác realpath

Giả sử:

```text
Root:             /srv/app/reports/
Input:            2026/../summary.pdf
Lexical result:   /srv/app/reports/summary.pdf
```

Lexical normalization có thể loại `2026/..` mà không đụng filesystem. Nhưng để biết `reports/shared` có trỏ tới một directory ngoài root qua symlink hay không, thường cần **filesystem resolution**.

Với file **đã tồn tại**, `realpath`/`Path.resolve(strict=True)` giúp kiểm tra target đích sau khi theo symlink. Với file **chưa tồn tại** được chuẩn bị để ghi, canonicalize parent thật và dùng một cơ chế create an toàn; không giả định target chưa tồn tại có thể được xác minh giống file có thật.

### 7.2. So sánh path components, không dùng string prefix

Điểm khác nhau:

```text
Root:           /srv/app/reports
Allowed child:  /srv/app/reports/summary.pdf
Sibling:        /srv/app/reports-old/private.pdf
```

`Sibling` có cùng **chuỗi tiền tố**, nhưng không nằm trong directory tree. Các API như `Path.is_relative_to` của Python hoặc `Path.startsWith` của Java làm việc với **thành phần path**, khác `str.startswith`.

### 7.3. Path-check không phải authorization-check

Nếu tất cả file của nhiều tenant đều nằm dưới `/srv/app/reports`, kiểm tra containment dưới root đó **không ngăn truy cập tệp của tenant khác**. Cần kiểm tra object-level authorization riêng.

Cấu trúc folder per-tenant có thể giảm blast radius, nhưng nếu client có thể tự chọn tên tenant trong path, root-per-tenant cũng không thay metadata/identity validation.

## 8. Python: ví dụ đọc file trong một root cố định

Ví dụ dưới đây xử lý **file có thật**. Root là cấu hình của ứng dụng, không lấy từ query; caller chỉ được yêu cầu một path tương đối theo policy.

```python
from pathlib import Path
import re

REPORT_ROOT = Path("/srv/app/reports").resolve(strict=True)
SAFE_SEGMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}\Z")

def validate_segments(raw: str) -> tuple[str, ...]:
    if not isinstance(raw, str):
        raise ValueError("Expected relative path")
    if not raw or raw.startswith(("/", "\\")):
        raise ValueError("Absolute path not allowed")
    if "\\" in raw or ":" in raw:
        raise ValueError("Unsupported path syntax")

    segments = raw.split("/")
    if not segments or len(segments) > 4:
        raise ValueError("Invalid path depth")
    for segment in segments:
        if segment in ("", ".", ".."):
            raise ValueError("Dot or empty segment")
        if not SAFE_SEGMENT.fullmatch(segment):
            raise ValueError("Invalid path segment")
    return tuple(segments)

def resolve_existing_report(relative_name: str) -> Path:
    segments = validate_segments(relative_name)
    candidate = REPORT_ROOT.joinpath(*segments).resolve(strict=True)

    # So sánh theo path components và sau khi resolve symlinks.
    if not candidate.is_relative_to(REPORT_ROOT):
        raise PermissionError("File outside report root")
    if not candidate.is_file():
        raise ValueError("Not a regular file")
    return candidate

# Usage sau khi authentication + object authorization:
# path = resolve_existing_report("2026/summary.pdf")
# with path.open("rb") as stream:
#     ...
```

**Các giới hạn phải nêu rõ:**

- `Path.is_relative_to` yêu cầu Python đủ mới (có từ Python 3.9). Vì `candidate` và `REPORT_ROOT` đã được resolve, kiểm tra này có ý nghĩa về location hiện tại.
- `Path.resolve(strict=True)` có thể ném `FileNotFoundError`, `OSError` hoặc lỗi permission. Không nên trả raw path/stack trace cho client; map thành mã lỗi API phù hợp.
- `resolve` và `is_file` kiểm tra filesystem tại một thời điểm; **file hoặc symlink có thể bị thay đổi trước khi `open`** nếu attacker kiểm soát directory entries.
- Cách trên phù hợp hơn khi **storage root và mọi thư mục liên quan chỉ do service đáng tin quản lý**; trong hệ thống nhiều user cùng có quyền sửa cấu trúc folder, cần cơ chế mạnh hơn.
- Không nhầm containment với authorization. File thuộc tenant khác nhưng nằm dưới root vẫn phải bị từ chối theo metadata.

### 8.1. Kiểm tra quyền trước khi mở

Một service layer hợp lý:

```python
def download_report(file_id: str, identity, repository, storage):
    record = repository.find_file_by_id(file_id)

    if record is None:
        raise FileNotFoundError("Unknown file ID")
    if record.tenant_id != identity.tenant_id:
        raise PermissionError("File not accessible")
    if not identity.can_download(record):
        raise PermissionError("File not accessible")

    # Storage key là server-owned và đã validate theo schema.
    # Không sử dụng display_name làm file path.
    return storage.open_by_generated_key(record.storage_key)
```

API `find_file_by_id`/`can_download`/`open_by_generated_key` là abstraction minh họa. Trong ứng dụng thực, cần query có tenant scope và có thể trả một public error chung để không lộ sự tồn tại của file ngoài quyền. Quyết định quyền nên gắn với **object record**, không dựa một mình vào tên file.

## 9. Race condition và symlink: kiểm tra path rồi mở file chưa đủ

Một kịch bản TOCTOU:

```text
T1: Ứng dụng kiểm tra /srv/app/reports/shared/report.pdf
T2: Đường dẫn/symlink được thay đổi bởi actor khác
T3: Ứng dụng mở lại cùng path string
T4: Target thực có thể không còn là tệp đã kiểm tra ở T1
```

Nếu process hoặc user khác có quyền thay directory entries, containment-check tách biệt với file-open sẽ có khoảng thời gian bị thay đổi. **Không thể sửa lỗi này bằng việc gọi `realpath` thêm nhiều lần** vì vẫn là các bước riêng.

### 9.1. Dùng handle-relative APIs khi nền tảng hỗ trợ

Trên Unix-like systems, có thể dùng **directory file descriptor**, `openat`-style operations và `O_NOFOLLOW` để mở từng segment với chính sách không theo symlink. Trên Linux hiện đại có thêm `openat2` với các resolution constraints như `RESOLVE_BENEATH` hoặc `RESOLVE_IN_ROOT` khi phù hợp.

Những API này cho phép thể hiện ranh giới dưới dạng **file/directory handle đã mở**, thay vì “kiểm tra path string rồi dùng lại string”. Song chúng vẫn phải được kết hợp với ownership/ACL, mount namespace, object authorization và việc kiểm soát hard links nếu threat model yêu cầu.

### 9.2. Python POSIX: mở từng segment tương đối với directory handle

Ví dụ sau áp dụng cho **POSIX** có `dir_fd`, `O_DIRECTORY` và `O_NOFOLLOW`; không phải đoạn code portable nguyên xi cho Windows.

```python
import os
import re
import stat

SEGMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}\Z")

def open_regular_in_root(root_dir: str, segments: list[str]):
    if not segments or len(segments) > 8:
        raise ValueError("Invalid path depth")
    for part in segments:
        if part in (".", "..") or not SEGMENT.fullmatch(part):
            raise ValueError("Invalid path component")

    directory_flags = (
        os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        | os.O_CLOEXEC
    )
    file_flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC

    dir_fd = os.open(root_dir, directory_flags)
    try:
        # Mỗi intermediate directory được mở không theo symlink.
        for part in segments[:-1]:
            next_fd = os.open(
                part, directory_flags, dir_fd=dir_fd
            )
            os.close(dir_fd)
            dir_fd = next_fd

        file_fd = os.open(
            segments[-1], file_flags, dir_fd=dir_fd
        )
        try:
            if not stat.S_ISREG(os.fstat(file_fd).st_mode):
                raise ValueError("Expected regular file")

            # File descriptor đã mở là tài nguyên được trả về.
            return os.fdopen(file_fd, "rb")
        except BaseException:
            os.close(file_fd)
            raise
    finally:
        os.close(dir_fd)

# Gọi hàm trên chỉ sau object-level authorization và
# với root_dir thuộc vùng storage do ứng dụng kiểm soát.
```

**Tại sao mã này khác `resolve + open`?** Mỗi thành phần được mở qua `dir_fd` của thư mục đã mở, dùng `O_NOFOLLOW` để không vô tình đi theo symlink. File cuối được kiểm tra kiểu bằng `fstat` trên **file descriptor vừa mở**; không phải kiểm tra một path rồi mở lại.

**Phạm vi và lưu ý quan trọng:**

- Tính năng `O_NOFOLLOW`/`O_DIRECTORY` và ngữ nghĩa `dir_fd` phụ thuộc POSIX/kernel/filesystem; cần kiểm thử trên môi trường thật.
- Không tự động chặn hard links, bind mounts hoặc việc một actor có quyền rộng sửa directory/mount cấu trúc. Để đảm bảo ranh giới chặt, storage root và cấu trúc phải do service quản lý, hạn chế quyền sửa/mount.
- Chỉ cho filename segment theo allowlist nên không có absolute path hoặc `..`; đây là phòng vệ tách biệt với `O_NOFOLLOW`.
- Nếu file contents có thể bị actor khác chỉnh sau khi mở, đó là rủi ro integrity khác; có thể cần immutable storage, checksum hoặc ACL.
- Không được diễn giải `O_NOFOLLOW` cho **file cuối** như bằng chứng mọi thư mục trung gian đều an toàn nếu những thư mục ấy được mở bằng một API khác có theo symlink. Ví dụ này áp dụng cờ cho **từng segment**.
- Đừng bê đoạn POSIX này sang Windows; dùng handle-aware APIs/chính sách quyền phù hợp hoặc dịch vụ storage server-managed.

### 9.3. Vì sao kiểm soát quyền filesystem vẫn cần thiết?

Nếu một user có quyền tạo hard link tới file ngoài scope, thay mount points hoặc chỉnh trực tiếp storage root, các đảm bảo của traversal filter có thể bị suy giảm. Cần xét **ai có thể tạo/sửa file và directory entries** dưới root và process có quyền gì ở file bên ngoài.

Một lớp phòng vệ quan trọng là service chạy với user riêng, read-only access khi chỉ download, tách thư mục private, container/OS filesystem restrictions và không mount secret/config vào nơi dễ bị tác động bởi input.

## 10. Node.js: `path.resolve`/`fs.realpath` và giới hạn TOCTOU

Node.js cung cấp `path` và `fs/promises` để xây đường dẫn và tìm realpath. Ví dụ dưới đây là cách kiểm tra **file đã tồn tại** trong storage root do server sở hữu.

```ts
import path from "node:path";
import { promises as fs } from "node:fs";

const SEGMENT = /^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$/u;

function validateRelativeName(input: unknown): string[] {
  if (typeof input !== "string" ||
      input.length === 0 ||
      input.includes("\\") ||
      input.includes(":") ||
      path.isAbsolute(input)) {
    throw new Error("Invalid file name");
  }

  const segments = input.split("/");
  if (segments.length > 4 || segments.some((segment) =>
      segment === "" ||
      segment === "." ||
      segment === ".." ||
      !SEGMENT.test(segment))) {
    throw new Error("Invalid path segments");
  }
  return segments;
}

function isStrictChild(base: string, target: string): boolean {
  const relative = path.relative(base, target);
  return relative !== "" &&
    relative !== ".." &&
    !relative.startsWith(".." + path.sep) &&
    !path.isAbsolute(relative);
}

async function getExistingFilePath(
  reportRoot: string,
  userRelativeName: unknown
): Promise<string> {
  const segments = validateRelativeName(userRelativeName);

  const rootReal = await fs.realpath(reportRoot);
  const lexical = path.resolve(rootReal, ...segments);
  const targetReal = await fs.realpath(lexical);

  if (!isStrictChild(rootReal, targetReal)) {
    throw new Error("File outside report root");
  }

  const metadata = await fs.stat(targetReal);
  if (!metadata.isFile()) {
    throw new Error("Expected regular file");
  }
  return targetReal;
}
```

**Phân tích:**

- `validateRelativeName` áp một grammar hạn chế, từ chối absolute path theo Node platform và đồng thời từ chối `\`/`:` cho trường hợp cross-platform.
- `fs.realpath` giải quyết symlink cho file đã tồn tại, sau đó `path.relative` kiểm tra đường dẫn theo **components**.
- Không dùng `targetReal.startsWith(rootReal)` vì có thể nhận nhầm sibling path chung tiền tố.
- Ví dụ **không khắc phục TOCTOU** khi thư mục dưới root có thể bị người khác sửa giữa `realpath`/`stat`/`fs.open`. Cần storage ownership/ACL hoặc OS-level handle-based approach.
- Nếu muốn chỉ cho một filename, hãy bỏ hẳn khả năng lồng folder để giảm attack surface.

### 10.1. Không ghép raw path vào shell command

```js
// KHÔNG AN TOÀN: vừa có nguy cơ command injection,
// vừa không kiểm soát filesystem target.
exec("convert " + userInput + " output.png");
```

Ngay cả nếu thay `exec` bằng `spawn` và argv được tách biệt, vẫn cần đảm bảo path được chọn là một tài nguyên hợp lệ và phù hợp quyền:

```js
import { spawn } from "node:child_process";

// Giả định trustedInputFile là storage path do server đã
// xác minh quyền/capability; không phải raw request filename.
const child = spawn(
  "/usr/bin/convert",
  ["--", trustedInputFile, trustedOutputFile],
  { shell: false }
);
```

Ví dụ `spawn` minh họa nguyên tắc **không dùng shell**, không phải đảm bảo mọi executable hỗ trợ option `--` hoặc cùng CLI semantics. Với từng công cụ thật, cần kiểm tra option parsing và hạn chế input filenames/options theo contract của chương trình đó.


## 11. Java NIO: kiểm tra đường dẫn theo thành phần

Java `java.nio.file.Path` có `resolve`, `toRealPath` và `startsWith` để thao tác trên đường dẫn theo cấu trúc, không phải so sánh tiền tố chuỗi.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.regex.Pattern;

public final class FilePolicy {
    private static final Pattern PART =
        Pattern.compile("[A-Za-z0-9][A-Za-z0-9_.-]{0,79}");

    private final Path root;

    public FilePolicy(Path configuredRoot) throws IOException {
        root = configuredRoot.toRealPath();
    }

    public Path existingReport(String raw) throws IOException {
        if (raw == null || raw.isBlank() ||
            raw.contains("\\") || raw.contains(":")) {
            throw new IllegalArgumentException("Invalid file name");
        }

        String[] segments = raw.split("/", -1);
        if (segments.length < 1 || segments.length > 4) {
            throw new IllegalArgumentException("Invalid depth");
        }

        Path candidate = root;
        for (String segment : segments) {
            if (segment.equals(".") || segment.equals("..") ||
                !PART.matcher(segment).matches()) {
                throw new IllegalArgumentException("Invalid segment");
            }
            candidate = candidate.resolve(segment);
        }

        // Giải quyết symlink tại thời điểm kiểm tra.
        Path real = candidate.toRealPath();
        if (!real.startsWith(root) || real.equals(root)) {
            throw new SecurityException("Outside storage root");
        }
        if (!Files.isRegularFile(real)) {
            throw new IllegalArgumentException("Not a regular file");
        }
        return real;
    }
}
```

`Path.startsWith` so sánh **components** chứ không phải `String.startsWith`. `toRealPath` giúp phát hiện symlink trỏ ra ngoài root tại thời điểm kiểm tra. **Không phải race-free:** nếu attacker có thể đổi symlink trước khi `Files.newInputStream(real)`, cần filesystem ownership/ACL hoặc handle-aware API. Một số Java filesystem providers hỗ trợ `SecureDirectoryStream` để thao tác tương đối với directory handle; không nên mặc định mọi provider đều hỗ trợ.

Trên Windows, cần thêm kiểm soát những đường dẫn và tên đặc thù như drive-relative, UNC, reparse points, reserved names và case/normalization rules. Không tự suy behavior Windows từ thử nghiệm trên Linux.

## 12. Upload: client filename chỉ là metadata

Khi browser gửi multipart:

```http
Content-Disposition: form-data; name="attachment"; filename="invoice.pdf"
```

`filename` là metadata do client kiểm soát. **Không dùng nó để quyết định vị trí ghi**:

```python
# KHÔNG AN TOÀN:
target = upload_root / uploaded_file.filename
uploaded_file.save(target)
```

Một thiết kế tốt hơn:

1. Backend cấp **storage key mới**, không chứa user-controlled path segments.
2. Ghi vào **private, non-executable root** được service quản lý.
3. Dùng create-exclusive để không ghi đè file có sẵn.
4. Giới hạn body bytes, file bytes, MIME/định dạng và concurrency.
5. Quét/kiểm tra nội dung khi threat model yêu cầu; không tin extension.
6. Lưu `original_filename` riêng sau validation và chỉ dùng để hiển thị hoặc download header, không làm physical path.
7. Gắn record với owner/tenant và quyền truy cập.

Ví dụ Python:

```python
import os
from pathlib import Path
from uuid import uuid4

def write_upload(chunks, private_root: Path) -> str:
    # private_root phải tồn tại, được tạo bởi service tin cậy,
    # không cho user khác chỉnh directory entries.
    key = uuid4().hex + ".bin"
    target = private_root / key
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW

    fd = os.open(target, flags, 0o600)
    total = 0
    try:
        with os.fdopen(fd, "wb") as out:
            for chunk in chunks:
                total += len(chunk)
                if total > 10_000_000:
                    raise ValueError("Upload too large")
                out.write(chunk)
    except BaseException:
        # Cleanup là an toàn khi root không bị actor khác sửa.
        target.unlink(missing_ok=True)
        raise

    return key
```

`O_EXCL` cùng `O_CREAT` bảo đảm tạo entry mới hoặc thất bại tại lúc mở; `O_NOFOLLOW` (nếu có) giảm rủi ro theo final symlink. **Vẫn cần** bảo vệ thư mục cha và authorization. Nếu nhiều actor có thể thay directory entries, cả path cleanup cũng cần API/ownership phù hợp.

Một upload an toàn về path vẫn có thể mang mã độc hoặc markup hoạt động nếu được phục vụ với MIME/browser context không phù hợp. Kiểm tra path, content type, header và sandbox cho tệp tải lên là những vấn đề liên quan nhưng khác nhau.

## 13. Archive extraction: Zip Slip và resource exhaustion

**Zip Slip** là một biến thể path traversal xảy ra khi extractor dùng **entry name trong archive** làm destination path mà không đảm bảo containment.

Ví dụ các entry names minh họa:

```text
invoice.pdf
attachments/photo.png
../../private/demo.txt
```

Nếu code thực hiện `extract_root / entry.filename` rồi ghi file, một entry như `../../private/demo.txt` có thể vượt output root. Trên Windows, backslash, drive/UNC và reparse points cũng phải được xét. Ngoài traversal, archive còn có thể chứa symlink/hardlink, quá nhiều entry, duplicate names, case collisions hoặc khối lượng dữ liệu sau giải nén lớn.

### 13.1. Không tự ghép extraction path từ entry name

```python
# KHÔNG AN TOÀN:
for item in archive:
    output = extract_root / item.filename
    with open(output, "wb") as f:
        f.write(item.read())
```

Một số thư viện có cơ chế normalize/traversal protection ở API cụ thể, nhưng **không được suy rằng mọi version, format hay API đều bảo vệ như nhau**. Test extractor thật và ưu tiên cách không sử dụng entry path khi không cần bảo toàn cây thư mục.

### 13.2. Chỉ giải nén file phẳng, cấp tên mới phía server

Nếu chức năng chỉ cần import một số attachments, thiết kế sau đơn giản hơn:

- Từ chối entry directory, symlink, absolute path hoặc tên chứa dấu phân cách `/`, `\`, colon, `.`/`..`.
- Giới hạn tổng số entry, bytes mỗi file, tổng bytes sau giải nén, thời gian và concurrency.
- Tạo **random storage key** cho mỗi entry; chỉ giữ original name như metadata hiển thị.
- Ghi vào private directory bằng create-exclusive, cleanup khi gặp lỗi.
- Không tự động extract TAR special files, symlink/hardlink entries hoặc preserve permission bits từ client.

Ví dụ Python chỉ xử lý **flat files**:

```python
import os
import stat
import zipfile
from pathlib import Path
from uuid import uuid4

MAX_ENTRIES = 20
MAX_FILE = 5_000_000
MAX_TOTAL = 30_000_000

def checked_zip_entry(info: zipfile.ZipInfo):
    name = info.filename
    if (not name or name in {".", ".."} or
        "/" in name or "\\" in name or ":" in name):
        raise ValueError("Unsupported archive entry path")
    if info.is_dir() or stat.S_ISLNK(info.external_attr >> 16):
        raise ValueError("Special file not allowed")
    if info.file_size > MAX_FILE:
        raise ValueError("Entry too large")

def extract_flat_zip(zip_path: Path, private_root: Path):
    written = []
    total = 0

    with zipfile.ZipFile(zip_path) as zf:
        entries = zf.infolist()
        if len(entries) > MAX_ENTRIES:
            raise ValueError("Too many entries")
        try:
            for info in entries:
                checked_zip_entry(info)
                key = uuid4().hex + ".bin"
                target = private_root / key
                flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
                if hasattr(os, "O_NOFOLLOW"):
                    flags |= os.O_NOFOLLOW

                fd = os.open(target, flags, 0o600)
                written.append(target)
                count = 0
                with os.fdopen(fd, "wb") as out:
                    with zf.open(info) as src:
                        while True:
                            data = src.read(65536)
                            if not data:
                                break
                            count += len(data)
                            total += len(data)
                            if count > MAX_FILE or total > MAX_TOTAL:
                                raise ValueError("Extraction quota exceeded")
                            out.write(data)
        except BaseException:
            for target in written:
                target.unlink(missing_ok=True)
            raise
    return [p.name for p in written]
```

Trong ví dụ, **entry name không bao giờ trở thành write path**, và bytes thực giải nén được đo thay vì chỉ tin `ZipInfo.file_size`. Cần thêm limit CPU/time, quota theo tenant, scan nội dung, xử lý ZIP CRC errors, storage transactions và file metadata. Root phải thuộc sở hữu service; nếu attacker sửa thư mục được, path-based cleanup có thể trở thành vấn đề.

### 13.3. Khi archive thật sự cần thư mục con

Nếu phải giữ directory hierarchy:

1. Chuẩn hóa/validate từng path segment, từ chối absolute path, dot segments và platform-specific aliases.
2. Dùng **directory-handle-relative operations**, không chỉ normalize rồi ghi vào string path.
3. Chặn symbolic/hard links và special files trừ khi có policy riêng rất chặt.
4. Tạo directory với quyền hạn chế; cấm overwrite ngoài ý định.
5. Đặt quota entry count, expanded bytes, depth, decompression ratio, CPU/time.
6. Test trên nền tảng/FS thật, bao gồm collision và symlink race.

Không nới hàm flat-file ở trên thành “hỗ trợ mọi ZIP/TAR” bằng cách bỏ kiểm tra slash.

## 14. LFI/RFI, template loading và giao điểm với command injection

**Path traversal**, **Local File Inclusion (LFI)**, **Remote File Inclusion (RFI)**, **SSRF** và **OS command injection** có thể kết hợp nhưng không đồng nhất.

| Khái niệm | Đường diễn giải | Điểm cần bảo vệ |
|---|---|---|
| Path traversal | Filesystem path resolution vượt root | Storage namespace, paths, handles, quyền |
| LFI | Include/load một local file ngoài policy | Template/config loader, quyền file, registry |
| RFI | Include/load remote resource ngoài policy, nếu engine hỗ trợ | URI resolver, allowlist, sandbox |
| SSRF | Server gửi request do input chọn | URL scheme/host, redirects, egress |
| OS command injection | Input thành shell/code syntax | Executable cố định, argv, options, shell=false |

### 14.1. Chọn template theo registry, không theo raw path

```python
# KHÔNG NÊN:
template = engine.get_template(request.args["template"])
```

Nếu template name được dùng để tìm file trong loader, có thể xuất hiện LFI/path traversal hoặc tải template không được duyệt. Cách tốt hơn:

```python
APPROVED_TEMPLATES = {
    "receipt": "emails/receipt.html",
    "reminder": "emails/reminder.html",
}

requested_key = request.args.get("template")
if requested_key not in APPROVED_TEMPLATES:
    raise ValueError("Unsupported template")

template = engine.get_template(APPROVED_TEMPLATES[requested_key])
```

Registry bảo vệ **cấu trúc chọn template**; data user vẫn cần truyền làm named values. Không lấy nội dung từ file/DB chưa tin cậy rồi `from_string`/`eval` nó như template source.

### 14.2. URL khác file path

Một remote resource URL trong PDF renderer, XSLT, avatar fetch hoặc import-from-URL cần **SSRF policy** và giới hạn network/redirect, không dùng path sanitizer. Ngược lại, một POSIX file root check không chứng minh URL host được phép.

### 14.3. Path an toàn vẫn có thể bị shell giải thích sai

Ngay cả khi file nằm trong root, việc dùng nó trong `exec("tool " + filePath)` có thể gây **command injection**. Sử dụng executable cố định, argv riêng, `shell: false`, kiểm soát option parsing và quyền file. Không giả định mọi command-line program hỗ trợ `--` giống nhau.


## 15. Static file routes và nhiều tầng URL decoding

Khi phục vụ một tài nguyên qua HTTP, đường đi có thể qua browser, CDN, reverse proxy, application router và cuối cùng là filesystem:

```mermaid
flowchart LR
    A["Browser URL"] --> B["CDN / reverse proxy"]
    B --> C["Router & decoder"]
    C --> D["Static middleware / API"]
    D --> E["Filesystem resolver"]
    E --> F["File response"]
```

Mỗi tầng có thể có quy tắc riêng về percent decoding, slash, backslash, case và normalization. Một request được tầng proxy cho qua không có nghĩa ứng dụng nhận cùng **path representation**.

### 15.1. Không tự xây static file server bằng raw path

```js
// KHÔNG NÊN: không có security root/authorization policy rõ.
app.get("/files/*", async (req, res) => {
  const file = storageRoot + "/" + req.params[0];
  // Đọc và gửi file tự dựng từ request path.
});
```

Với **public static assets**, sử dụng middleware chuyên dụng có root cố định và kiểm tra behavior của chính version/framework: symlink, dotfiles, canonicalization, double decoding và cache. Với **private file**, nên dùng endpoint xác thực theo opaque file ID, không xuất bản cả storage root làm static site.

### 15.2. Không dùng tên tenant trong URL làm quyền

Ví dụ:

```http
GET /api/tenants/tenant-B/files/invoice.pdf
```

Ngay cả khi path không traversal, user ở tenant A vẫn có thể thử thay `tenant-B`. Vấn đề này là **broken object-level authorization**, cần backend xác minh quyền, không chỉ containment dưới một folder.

### 15.3. Unit test normalize không thay integration test

Một test cho `path.normalize` trên một string chưa chứng minh:

- Proxy/router có decode thành phần encoded giống nhau.
- Framework có nhận backslash/slash và duplicate separators giống nhau.
- Middleware có cho theo symlink hoặc phục vụ dotfiles.
- URL sau redirect vẫn thuộc root/host mong muốn.
- Private route có thực hiện authz với đúng file ID.

Vì vậy, có integration test qua đường **HTTP thật** (trong môi trường được phép) và test trên OS/filesystem đang triển khai, thay vì suy diễn từ unit test đơn lẻ.

## 16. Authorization, storage isolation và object-store keys

Một path có thể nằm dưới root hợp lệ mà vẫn không thuộc quyền người yêu cầu. Ví dụ file của nhiều tenant cùng nằm dưới `/srv/app/reports`; kiểm tra path containment dưới root này **không phân biệt quyền sở hữu**.

### 16.1. Ranh giới hai lớp

| Lớp | Câu hỏi | Biện pháp |
|---|---|---|
| **Filesystem/storage containment** | Target có nằm trong namespace được phép cho service không? | Root/key allowlist, handle-relative open, ACL, không cho arbitrary path. |
| **Business authorization** | User có được đọc/ghi/xóa đúng file này không? | ID → record, tenant scope, owner/role/object permission, trạng thái file. |

Cần cả hai. Nếu chỉ có authorization nhưng storage key chứa traversal từ DB không được kiểm tra, thao tác có thể đi ra ngoài namespace. Nếu chỉ có containment, user có thể đọc file của tenant khác trong cùng root.

### 16.2. Query metadata đúng scope

```ts
type Identity = {
  userId: string;
  tenantId: string;
};

type StoredFile = {
  id: string;
  tenantId: string;
  ownerId: string;
  storageKey: string;
  displayName: string;
  sizeBytes: number;
};

async function downloadFile(fileId: string, identity: Identity) {
  const file: StoredFile | null =
    await repository.findByIdAndTenant(fileId, identity.tenantId);

  if (!file || !(await canRead(identity, file))) {
    // Có thể trả 404 chung để tránh tiết lộ tồn tại.
    throw new FileNotFoundError();
  }

  // Storage adapter chỉ chấp nhận key do server cấp,
  // đúng schema, không chấp nhận client-provided path.
  return storage.readGeneratedKey(file.storageKey);
}
```

`repository`, `canRead`, `storage` và `FileNotFoundError` là abstraction minh họa. Trong code thật, cần kiểm tra key được sinh bởi service tin cậy và storage adapter không cho đọc vượt namespace; đồng thời log/audit phải tránh lộ key/path khi lỗi.

### 16.3. Cloud object storage: không giống POSIX filesystem

Một object key như:

```text
tenant-42/reports/9a89f2c7.bin
```

thường là **chuỗi khóa trong bucket**, không phải filesystem path với semantics `..` giống POSIX. Tuy nhiên, nếu ứng dụng dùng key prefix để xác định tenant/authorization, hoặc có bước đồng bộ key về filesystem, giá trị `../`, slash hoặc các dạng normalization khác vẫn có thể làm sai logic hoặc bị parser trung gian diễn giải khác.

Policy:

- Client không quyết định bucket/key tùy ý; server tạo key từ ID/tenant được xác thực.
- Không tin `prefix` trên request làm bằng chứng tenant; query record/quyền ở backend.
- Giới hạn scope IAM/storage credentials, chỉ cấp các thao tác cần thiết.
- Khi tạo signed URL, xác nhận đúng object key và quyền của caller; expiry phù hợp.
- Nếu copy/sync object key xuống local FS, áp **filesystem traversal policy ở ranh giới mới**.
- Không log signed URL có token/secret.

### 16.4. URL tải có chữ ký không thay metadata authorization

Signed URL có thể cấp quyền truy cập tạm thời tới một object; nó phải được tạo **sau khi server kiểm tra quyền**. Không nhận `objectKey` tự do rồi ký, cũng không để người dùng đổi tenant/key trước khi ký mà backend chỉ kiểm tra có token đăng nhập.

Nếu quyền bị thu hồi trước lúc tải, phải có chính sách về thời hạn, scope và khả năng thu hồi signed URL; không giả định nút download trên frontend kiểm soát toàn bộ truy cập.

## 17. File write, delete, rename và xử lý lỗi an toàn

Path traversal không chỉ liên quan đọc file. **Ghi/xóa/di chuyển** có thể nguy hiểm hơn vì thay đổi trạng thái hệ thống.

### 17.1. Không ghi đè theo client filename

Một API như:

```http
POST /api/reports/save?filename=report.pdf
```

có thể dùng display filename để đặt tên artifact, nhưng **storage key thực tế nên do server cấp**. Nếu nghiệp vụ buộc đặt một tên tệp trong directory do user sở hữu, cần allowlist name, kiểm tra quyền trên directory, create-exclusive/atomic rename theo policy, và chống symlink race.

Chỉ `open(path, "w")` sau khi normalize có thể **truncate file hiện có** nếu path bị đổi hoặc caller chọn tên trùng. Khi tạo file mới, dùng create-exclusive; khi cập nhật file có sẵn, xác minh file record/quyền/version và sử dụng thao tác atomic/versioned storage phù hợp.

### 17.2. File deletion cũng cần object-level authorization

Không dùng:

```python
# KHÔNG AN TOÀN:
os.unlink(storage_root / request.query["file"])
```

Thay vào đó, xác minh file ID, tenant, role, trạng thái và storage key được server quản lý. Khi xóa, cân nhắc soft-delete, audit, retention, cleanup và concurrency. Nếu các tiến trình khác có thể thay entries, cần handle-aware unlink hoặc storage API bảo đảm đúng target.

### 17.3. Logging và error messages

Một file API không nên trả trực tiếp:

- Absolute paths chứa cấu trúc ứng dụng.
- Tên user, account/tenant directory khác.
- Internal storage bucket/key có secret hoặc token.
- Raw exception có path, stack trace hoặc mount details.
- Directory listing của một root nhạy cảm.

Ví dụ hợp đồng API:

```json
{
  "code": "FILE_NOT_AVAILABLE",
  "message": "Tài nguyên không tồn tại hoặc không thể truy cập.",
  "requestId": "req-demo-001"
}
```

Việc gộp `not found` với `forbidden` để tránh lộ sự tồn tại phụ thuộc threat model/hợp đồng sản phẩm. Log nội bộ có thể ghi **file ID, phase, error code, request ID**; tránh raw user path/CR-LF, không ghi secret.

### 17.4. Filesystem permissions là lớp giảm thiệt hại

Dù validation/authorization có lỗi, process ít quyền hơn sẽ giảm hậu quả:

- Read-only mount cho tài nguyên chỉ cần đọc.
- Không mount secret vào worker xử lý user files nếu không cần.
- Tách upload/report khỏi config, code, log, executable directories.
- Dùng container/OS user riêng, hạn chế filesystem capabilities và network access.
- Không chạy pipeline upload/thumbnail/archive với quyền quản trị toàn hệ thống.
- Kiểm soát ai có thể sửa symlink, hardlink, directory entries và mount points.

**Không coi sandbox/ACL là lý do bỏ input validation.** Ngược lại, đừng coi path validation là đủ khi process có quyền truy cập hầu hết hệ thống. Hai lớp phòng vệ hỗ trợ nhau.


## 18. Ma trận kiểm thử path traversal và các biến thể

Kiểm thử không chỉ tìm chuỗi `../`; cần chứng minh **không có file ngoài phạm vi bị đọc/ghi/xóa**, và file thuộc đúng user/tenant. Dùng fixture giả và directory tree riêng trong môi trường được phép.

| Nhóm | Đầu vào/tình huống | Kỳ vọng |
|---|---|---|
| Filename hợp lệ | `report-2026.pdf` | Truy cập đúng tệp đã cấp quyền. |
| Relative path có `..` | `../private/demo.txt` | Bị từ chối hoặc không vượt root. |
| Path lồng `a/../../b` | Parent segments nhiều tầng | Không vượt root dù sau normalize. |
| Absolute POSIX | `/var/data/demo.txt` | Không override root. |
| Windows drive path | `C:\data\demo.txt` | Không được coi là relative name hợp lệ. |
| Windows UNC | `\\server\share\demo.txt` | Không truy cập network share ngoài policy. |
| Backslash traversal | `..\demo.txt` | Không bypass khi xử lý trên Windows. |
| URL encoded dot/slash | `%2e%2e%2fprivate` | Validation áp trên cùng representation như sink sau decode. |
| Double encoded | Nhiều lớp percent encoding | Không có decoder bổ sung biến data thành traversal sau kiểm tra. |
| Dot segment trực tiếp | `.` hoặc `..` | Không là một filename hợp lệ. |
| Empty/duplicate separator | `a//b` | Xử lý theo grammar; không tạo path không rõ. |
| Root-sibling prefix | `/reports-old/demo.txt` so với `/reports` | Component containment từ chối, không dựa string prefix. |
| Symlink ra ngoài | `reports/link` → thư mục khác | Không mở target ngoài root. |
| Symlink race | Thay symlink giữa check và open trong fixture | Handle-based policy hoặc storage ownership giữ tài nguyên đúng. |
| Hard link | File dưới root hard-linked tới inode khác | Threat model/ACL ngăn quyền vượt scope; không coi no-symlink là đủ. |
| Mount/reparse point | Bind mount, Windows junction | Không mở tài nguyên ngoài namespace nếu policy cấm. |
| File type | Target là directory/socket/device | Chỉ regular file khi API yêu cầu. |
| File không tồn tại | ID/key không tìm thấy | Lỗi an toàn, không lộ root/path nội bộ. |
| Cross-tenant | User A yêu cầu file B | Backend từ chối theo object authorization. |
| Storage key từ DB | Record key bị sửa thành path khác | Schema và storage adapter từ chối. |
| Upload filename | `../demo.pdf` trong multipart metadata | Tên hiển thị không trở thành write path. |
| Upload duplicate | Trùng generated key hoặc file tồn tại | Không overwrite; create-exclusive thất bại. |
| Uploaded file type | Extension `.pdf` nhưng bytes sai | Validation content/MIME theo policy. |
| Zip entry traversal | `../../private/demo.txt` | Không ghi ngoài extraction root. |
| Zip absolute/UNC | Entry dùng absolute path hoặc drive | Từ chối. |
| Zip symlink | Entry thuộc loại symlink | Không theo symlink ra ngoài. |
| Zip bomb nhỏ trong test | Metadata/expanded size vượt quota | Cleanup, quota và timeout hoạt động. |
| Zip duplicate/case collision | Hai entry cùng tên | Không ghi đè hoặc ghi ra path không mong muốn. |
| Static route encoded | URL decode qua proxy + router | Middleware/root policy nhất quán. |
| LFI template | Key không trong registry | Không load file/template tùy ý. |
| Shell tool | Filename trông như option | Không trở thành shell command hoặc flag tùy ý. |
| Object storage | Key chứa slash/dot hoặc tenant khác | Chỉ server-owned key và quyền được dùng. |
| Delete/rename | Input file ID ngoài quyền | Không xóa/đổi file; audit đúng. |
| Error message | OS exception có path nội bộ | Public error chỉ có code/requestId an toàn. |
| Concurrency | Hai request cùng file ID hoặc output key | Atomic/exclusive/version policy, không ghi nhầm. |

### 18.1. Unit test Python: tên file và symlink

Ví dụ định hướng dùng `pytest`, giả định các hàm `validate_segments` và `resolve_existing_report` được đưa vào module `file_policy`:

```python
from pathlib import Path

import pytest
import file_policy

@pytest.mark.parametrize("name", [
    "../private/demo.pdf",
    "a/../../demo.pdf",
    "/tmp/demo.pdf",
    r"..\demo.pdf",
    r"C:\demo.pdf",
    "a//demo.pdf",
    "",
    ".",
    "..",
])
def test_reject_unapproved_path(name):
    with pytest.raises(ValueError):
        file_policy.validate_segments(name)

def test_existing_file_within_root(tmp_path, monkeypatch):
    root = tmp_path / "reports"
    root.mkdir()
    (root / "ok.pdf").write_bytes(b"demo file")
    monkeypatch.setattr(file_policy, "REPORT_ROOT", root.resolve())

    resolved = file_policy.resolve_existing_report("ok.pdf")
    assert resolved == (root / "ok.pdf").resolve()

def test_symlink_outside_root(tmp_path, monkeypatch):
    root = tmp_path / "reports"
    outside = tmp_path / "private"
    root.mkdir()
    outside.mkdir()

    (outside / "demo.pdf").write_bytes(b"private fixture")

    try:
        (root / "shared").symlink_to(
            outside, target_is_directory=True
        )
    except (OSError, NotImplementedError):
        pytest.skip("Symlink not available in this environment")

    monkeypatch.setattr(file_policy, "REPORT_ROOT", root.resolve())

    with pytest.raises(PermissionError):
        file_policy.resolve_existing_report("shared/demo.pdf")
```

Các fixture chỉ là file giả do test tạo. Test symlink trong ví dụ chứng minh **`Path.resolve`-based containment tại thời điểm check**. Nó không chứng minh code `resolve + later open` chống được symlink race trong filesystem mà attacker có quyền thay directory entries.

### 18.2. Integration tests cho upload/Zip Slip

- Tạo ZIP thử nghiệm nhỏ có entries hợp lệ, entry có parent segment, entry chứa backslash, path tuyệt đối và duplicate names.
- Quan sát **danh sách file thực được tạo trên disk** sau khi extract; không chỉ status code.
- Đảm bảo tất cả generated keys nằm trong private root và không có file nào ngoài fixture root bị ghi/ghi đè.
- Thử lỗi giữa chừng khi quá byte quota; xác minh cleanup toàn bộ file đã tạo theo contract.
- Thử symlink/reparse point khi platform hỗ trợ, nhưng không dùng đường dẫn/tài liệu nhạy cảm thật.
- Với TAR, test riêng special files, hardlinks, symlinks và permission metadata; không suy kết quả từ test ZIP.
- Với upload, test original filename chứa separator/CR-LF và bảo đảm nó **chỉ được xử lý như metadata**.

### 18.3. Kiểm thử TOCTOU

Nếu attacker có khả năng thay đổi symlink giữa kiểm tra và mở, cần test cạnh tranh trong sandbox nhỏ, hoặc audit API để bảo đảm thao tác qua handle đã mở. **Race tests không chứng minh sự vắng mặt của race nếu chỉ chạy vài lần không gặp lỗi**. Phải review thiết kế API và quyền sửa directory entries, đặc biệt khi storage dùng chung giữa nhiều process/user.

### 18.4. Kiểm thử quyền

- User A và user B thuộc hai tenant khác nhau; A biết ID của file B nhưng bị từ chối.
- User có quyền xem metadata nhưng không có quyền download/delete file.
- Quyền bị thu hồi sau khi export job tạo; download URL phải tuân chính sách expiration/revocation.
- File ID hợp lệ nhưng storage key trong metadata bị giả định sai hoặc bị sửa: storage adapter phải từ chối khi key không đúng schema.
- Log/audit không chứa path bí mật và không leak sự tồn tại file ngoài quyền khi API policy yêu cầu che giấu.

## 19. Case study: sửa API tải hợp đồng đính kèm

Ứng dụng có endpoint ban đầu:

```js
// KHÔNG AN TOÀN: userPath đến từ query.
app.get("/api/attachments", async (req, res) => {
  const userPath = String(req.query.path);
  const file = await fs.promises.readFile(
    "/srv/app/attachments/" + userPath
  );
  res.send(file);
});
```

Rủi ro bao gồm:

1. `userPath` có thể tác động đường dẫn filesystem.
2. Chưa có object-level authorization — biết path có thể đủ để lấy tài nguyên.
3. Không kiểm soát symlink, root containment và file type.
4. Response lỗi có thể lộ đường dẫn nội bộ nếu framework serializes exception.
5. Nếu storage chia sẻ cho nhiều tenant, user có thể truy cập file khác tenant ngay cả khi path nằm trong root.

### 19.1. Thiết kế mới theo ID

```http
GET /api/attachments/9a89f2c7-98b4-47d3-8b26-4fbaf5a58248/download
```

Luồng:

```mermaid
flowchart TD
    A["Authenticated request + file ID"] --> B["Validate ID syntax"]
    B --> C["Query metadata with tenant scope"]
    C --> D["Check owner/role/object permissions"]
    D --> E["Server-generated storage key"]
    E --> F["Private storage adapter with root/key policy"]
    F --> G["Open file via safe storage API"]
    G --> H["Stream with size/time limits + safe headers"]
    C --> X["Not found/forbidden: safe public error"]
    D --> X
    E --> X
    F --> X
```

### 19.2. Pseudocode controller

```ts
async function getAttachment(req, res) {
  const identity = requireAuthenticatedIdentity(req);
  const fileId = parseUuid(req.params.fileId);

  const file = await repository.findByIdAndTenant(
    fileId,
    identity.tenantId
  );

  if (!file || !(await authorizeDownload(identity, file))) {
    return res.status(404).json({
      code: "FILE_NOT_AVAILABLE",
      requestId: req.id
    });
  }

  // Storage adapter không chấp nhận raw query path.
  const stream = await storage.openGeneratedKey(file.storageKey);

  res.setHeader("Content-Type", "application/octet-stream");
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("Cache-Control", "private, no-store");
  // Tên download được encode bởi header utility riêng.
  setDownloadDisposition(res, file.displayName);

  stream.pipe(res);
}
```

Đây là **pseudocode ứng dụng**, không phải controller hoàn chỉnh: hàm `parseUuid`, `requireAuthenticatedIdentity`, `authorizeDownload`, `storage.openGeneratedKey` và `setDownloadDisposition` là API giả định. Cần xử lý stream errors, abort/disconnect, byte quotas, audit và file descriptor cleanup theo framework thật.

**Quan trọng:** `storage.openGeneratedKey` phải có **hợp đồng an toàn**: key do server cấp/validate, không rời root, không bị client chọn và phù hợp mô hình symlink/ACL/TOCTOU của môi trường triển khai. Việc đổi `path` thành `fileId` ở URL **chưa đủ** nếu backend vẫn lấy `storageKey` không tin cậy rồi mở arbitrary path.

### 19.3. Mở rộng sang delete và upload

- **Upload:** server sinh key, create-exclusive, lưu original filename như metadata, không cho file vào webroot.
- **Download:** kiểm tra quyền theo file record rồi mở qua storage adapter.
- **Delete:** kiểm tra quyền delete riêng với download, xóa đúng generated key, áp audit và retention.
- **Archive import:** không dùng archive entry names làm output file paths; ghi key mới và giữ entry name ở metadata.
- **Background job:** mỗi worker chỉ truy cập storage scope cần thiết và kiểm tra lại quyền khi xử lý lâu dài.

## 20. Bài tập tự đánh giá

### Bài A — Vì sao `normalize` chưa đủ?

```js
const outputPath = path.normalize(userInput);
```

**Câu hỏi:** đã ngăn traversal chưa?

**Đáp án:** chưa. Normalize không ép path nằm trong root, không chứng minh quyền và có thể không resolve symlink. Cần policy relative/segment, path component containment, storage ownership/handle APIs và object authorization.

### Bài B — Kiểm tra tiền tố string

```python
if str(candidate).startswith(str(root)):
    return open(candidate, "rb")
```

**Câu hỏi:** vì sao có thể sai?

**Đáp án:** root `/srv/app/reports` và sibling `/srv/app/reports-old` chung tiền tố. Cần API so sánh **path components** trên canonical paths, và xử lý TOCTOU theo threat model.

### Bài C — Filename upload

Client gửi filename `../../private/demo.txt`. Upload handler ghép filename vào storage root.

**Câu hỏi:** cách sửa ưu tiên?

**Đáp án:** không dùng raw filename làm write path; sinh storage key phía server, dùng private root/create-exclusive, giữ filename làm metadata, kiểm tra MIME/size/quyền. Không dựa vào `basename` đơn lẻ như lời bảo đảm tổng quát.

### Bài D — Một symlink bên trong root

User chỉ gửi `shared/demo.pdf`, không chứa `..`. Tuy nhiên `shared` là symlink tới folder ngoài root.

**Câu hỏi:** regex chặn `..` đã đủ chưa?

**Đáp án:** chưa. Cần filesystem realpath containment hoặc directory-handle-relative open với no-follow policy, kết hợp quyền sửa folder/ACL. Realpath-check rồi open vẫn có thể có race nếu actor khác đổi symlink.

### Bài E — Zip entry path

Archive có entry `../../private/demo.txt`; extractor tự ghi `outputRoot / entry.filename`.

**Câu hỏi:** lỗi gì?

**Đáp án:** Zip Slip/path traversal. Nếu nghiệp vụ không cần folder tree, từ chối path-like entry names và ghi bằng key mới. Nếu cần tree, dùng path-aware secure extraction/handle-based operations, chặn symlinks và đặt quotas.

### Bài F — File ID hợp lệ nhưng khác tenant

User A gọi download với file ID thuộc B. `storageKey` vẫn nằm dưới storage root.

**Câu hỏi:** containment có bảo vệ không?

**Đáp án:** không. Đây là object-level authorization. Query metadata theo tenant, kiểm tra quyền cụ thể và chỉ mở file sau khi authorized.

### Bài G — Filename đi vào shell

Backend chạy image converter bằng `exec("tool " + filename)`.

**Câu hỏi:** path validation đủ chưa?

**Đáp án:** chưa. Ngoài traversal còn có **OS command injection/argument injection**. Dùng executable cố định, argv tách biệt và kiểm soát options/path theo CLI, không dùng shell string.


## 21. Checklist code review: path traversal và các lỗi liên quan

### Nhận diện ranh giới

- [ ] Đã xác định mọi filesystem/resource sink: open, read, write, delete, rename, extract, static route, template loader và external tool.
- [ ] Đã xác định mọi nguồn path/key có thể ảnh hưởng bởi request, DB, webhook, archive, upload filename hoặc worker.
- [ ] Đã phân biệt path traversal, LFI/RFI, SSRF, OS command injection và object-level authorization.
- [ ] Nếu chức năng chỉ cần file ID hoặc một tên cố định, **không nhận arbitrary path**.
- [ ] Storage key được server cấp, schema rõ, tách khỏi display filename và luôn gắn với metadata quyền.

### Path và filesystem

- [ ] Đã từ chối absolute paths, dot segments và các cú pháp separator/drive/UNC ngoài nhu cầu.
- [ ] Không lọc traversal chỉ bằng `replace("../", "")`, regex blacklist, extension hoặc string prefix.
- [ ] Nếu chấp nhận relative path, mỗi segment được validate theo grammar/độ sâu và dùng representation thống nhất sau URL decode.
- [ ] Containment sử dụng path components/canonical paths, không dùng `String.startsWith`.
- [ ] Có kiểm tra symlink, junction/reparse point, hardlink và mount theo threat model của nền tảng.
- [ ] Nếu directory entries có thể bị actor khác sửa, đã xử lý **TOCTOU** bằng handle-based operations hoặc tách quyền/ownership phù hợp.
- [ ] Chỉ mở regular file hoặc loại tài nguyên được phép, không vô ý mở directory, device hay socket.
- [ ] File write dùng create-exclusive/versioned/atomic operations theo hợp đồng, không truncate tệp ngoài ý muốn.
- [ ] File deletion/rename cũng xác minh record/quyền và đúng storage key.
- [ ] Process chỉ có filesystem permission tối thiểu; private uploads không nằm trong executable/public webroot.

### Upload, archive và static file

- [ ] Multipart `filename` chỉ dùng làm metadata; storage target được server tạo.
- [ ] Upload có byte limit, file type validation, retention/cleanup và quyền truy cập.
- [ ] Archive extraction không ghi theo entry path chưa tin cậy; có policy absolute, dot segments, symlinks và special entries.
- [ ] Archive có quota entry count, expanded bytes, depth, CPU/time và xử lý lỗi giữa chừng.
- [ ] Nếu cần hỗ trợ cây thư mục archive, extractor dùng component validation/handle-relative operations trên FS thật.
- [ ] Static file middleware có root được review, policy symlink/hidden files và integration tests qua proxy/router.
- [ ] Private files không được vô tình phục vụ như public static assets.
- [ ] Template/resource loader chọn từ registry cố định hoặc namespace được phê duyệt, không đọc raw path/request vào code/template source.

### Quyền, lỗi và kiểm thử

- [ ] Mọi file ID được kiểm tra authentication, tenant, owner/role/object permission và trạng thái tài nguyên.
- [ ] Signed download URL được tạo sau authz, giới hạn scope/expiry; không log secret-bearing URLs.
- [ ] Content-Disposition filename được encode theo HTTP header, không dùng path/string escaping của nơi khác.
- [ ] Lỗi file/permission trả mã công khai ổn định và request ID, không tiết lộ absolute path, root hoặc secret.
- [ ] Đã có unit test các path forms, canonicalization, symlink và prefix sibling.
- [ ] Đã có integration test filesystem real, Windows/POSIX nếu deploy cả hai, URL route và reverse proxy.
- [ ] Đã test archive file placement, cleanup, size limits và TOCTOU/ownership theo threat model.
- [ ] Đã test quyền chéo tenant, user biết file ID của người khác và thao tác read/write/delete riêng.
- [ ] Khi filename đi vào shell, SQL, HTML, template, log hoặc URL, tiếp tục bảo vệ theo **sink mới**.
- [ ] Dependency/storage library/framework và defaults về symlink/path resolution được xem xét khi update.

## Ghi nhớ

**Path traversal là lỗi để dữ liệu không tin cậy điều khiển việc chọn tài nguyên ngoài phạm vi cho phép.** Ký tự `..` là một dấu hiệu quen thuộc, nhưng không phải toàn bộ vấn đề: absolute paths, Windows separators/drive, URL decoding, symbolic links, junctions, archive entry names và race conditions đều có thể làm một đường dẫn vượt chính sách.

Cách ưu tiên là **không để người dùng tự chọn filesystem path**: nhận opaque file ID, kiểm tra đúng object và tenant, lấy storage key do server cấp và truy cập qua storage adapter có root/quyền hạn chế. Nếu phải nhận relative path, cần allowlist segment, canonical/component containment và biết rõ giới hạn TOCTOU của kiểu “check rồi open”; với storage chịu ảnh hưởng của actor không tin cậy, cân nhắc directory-handle-relative operations và filesystem ownership.

Với upload, hãy **sinh tên file để lưu ở server**; với archive, không dùng entry name để quyết định write path nếu nghiệp vụ không cần cây thư mục. Cuối cùng, traversal defense, object-level authorization, OS filesystem permissions, command-injection prevention và output encoding là các lớp độc lập.

**Bất biến cần kiểm chứng:** thay đổi một giá trị do người dùng cung cấp không được khiến ứng dụng mở, ghi, xóa, include hoặc thực thi tài nguyên nằm ngoài **namespace và quyền** đã được cấp cho chính hành động đó.











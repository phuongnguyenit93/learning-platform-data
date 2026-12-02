# Path canonicalization: Chuẩn hóa đường dẫn đúng ngữ cảnh để ngăn traversal và truy cập file trái quyền

## 1. Vì sao đường dẫn không chỉ là một chuỗi?

Một ứng dụng có thể nhận tên tài liệu, mã ảnh, đường dẫn báo cáo, tên file upload, tên thư mục hoặc một entry trong tệp ZIP. Dữ liệu này thường được chuyển thành đường dẫn hệ thống file:

```text
/srv/app/documents/report.pdf
```

Vấn đề là dấu `/`, `\`, `.`, `..`, ký tự ổ đĩa, symbolic link và những quy tắc của filesystem **có ý nghĩa cấu trúc**. Nếu ứng dụng cho người dùng cung cấp một đoạn path rồi ghép trực tiếp vào root directory, input có thể thay đổi **file thực sự được mở**, chứ không chỉ là tên hiển thị.

Ví dụ minh họa:

```python
# KHÔNG AN TOÀN khi requested_name đến từ HTTP.
from pathlib import Path

ROOT = Path("/srv/app/reports")
candidate = ROOT / requested_name
payload = candidate.read_bytes()
```

Với dữ liệu chứa `../`, phép nối trên không có nghĩa “chỉ được đọc trong `reports`”. Sau khi đường dẫn được hệ điều hành phân giải, thành phần `..` có thể đưa phép truy cập ra ngoài thư mục dự kiến. Ngay cả khi cấm `..` dưới dạng chuỗi, **symbolic link** bên trong root vẫn có thể trỏ ra một vị trí khác.

**Path canonicalization** là quá trình đưa một đường dẫn về cách biểu diễn được xác định theo **ngữ nghĩa của môi trường phân giải đường dẫn**. Nó thường bao gồm xử lý dấu `.`, `..`, separator, đường dẫn tuyệt đối/tương đối và, khi cần, **phân giải symbolic links hoặc reparse points**.

Tuy nhiên, một điểm rất quan trọng:

> **Canonicalization không tự động bảo đảm authorization hoặc khả năng chống race condition.** Một path được xác định chính xác vẫn có thể trỏ đến file mà người gọi không được phép xem; và kiểm tra path trước rồi mở sau vẫn có thể bị thay đổi đối tượng thông qua symlink hoặc rename.

Bài thuộc chương **File và path** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module tìm hiểu các lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi trong SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, đồng thời trình bày kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trong bài này, **sink** là **filesystem path resolver** và những API thực hiện thao tác đọc, ghi, xóa, giải nén, di chuyển hoặc tải file.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **lexical normalization**, **canonical path resolution**, URL decoding và kiểm tra **path containment**.
2. Giải thích path traversal qua `..`, absolute paths, symlinks/junctions, separator khác nhau và các dạng encoding.
3. Hiểu vì sao `startsWith` trên chuỗi, `normalize` đơn lẻ hoặc cấm hai dấu chấm không phải giải pháp đầy đủ.
4. Áp dụng mô hình **resource ID → metadata → authorized storage key** thay vì nhận arbitrary filesystem path.
5. Dùng `Path.resolve`/`realpath` để kiểm tra **file đang tồn tại** và nêu rõ giới hạn **TOCTOU**.
6. Hiểu cách **directory file descriptor + descriptor-relative open** hoặc API giới hạn root giảm nguy cơ symlink races.
7. Cân nhắc khác biệt giữa POSIX/Linux, Windows, UNC, NTFS alternate data streams và các thao tác archive extraction.
8. Thiết kế upload/download/file-write an toàn với authorization, byte quota, file type checks và kiểm thử.
9. Kết hợp kiểm tra path với quyền filesystem tối thiểu, sandbox, logging và quy tắc output ở những sink tiếp theo.

## 2. Mô hình cơ bản: lexical path khác file thực sự

Một **path string** gồm những ký tự mà ứng dụng hoặc filesystem API sẽ diễn giải. Nhưng chuỗi đó không nhất thiết định danh duy nhất một đối tượng trên đĩa.

Ví dụ POSIX:

```text
/srv/app/reports/2026/../2025/q4.pdf
```

Lexical normalization có thể rút gọn thành:

```text
/srv/app/reports/2025/q4.pdf
```

Còn khi `/srv/app/reports/current` là symlink, biểu thức:

```text
/srv/app/reports/current/q4.pdf
```

có thể được filesystem resolver đưa đến một thư mục khác tùy **đích của symlink**. Trong khi đó, hai chuỗi nhìn rất giống nhau có thể trỏ đến file khác nếu có **case sensitivity**, mount point, junction hoặc quy tắc Unicode khác nhau.

### 2.1. Bốn khái niệm dễ bị dùng lẫn

| Khái niệm | Nó làm gì? | Điều nó không bảo đảm |
| --- | --- | --- |
| **Lexical normalization** | Xử lý dấu phân cách, `.`, một số `..` trên chuỗi path | Không bắt buộc truy vấn filesystem/symlink |
| **Canonical path resolution** | Phân giải theo filesystem hiện tại, có thể theo symlink | Không cấp quyền; có thể bị TOCTOU sau check |
| **Containment validation** | Kiểm tra path/object có thuộc root dự kiến không | Không bảo đảm user có quyền với file trong root |
| **Authorization** | Kiểm tra subject/action/resource/tenant | Không tự chống traversal hoặc symlink swap |
| **Descriptor-relative open** | Truy cập dựa trên directory handle đã mở | Còn cần policy symlink, file type, mount và quyền |
| **URL canonicalization** | Parse/serialize URL theo quy tắc URL | Không phải filesystem canonicalization |

Ví dụ `path.normalize`, `os.path.normpath` hoặc `Path.normalize()` (tùy ngôn ngữ) thường là **lexical operations**. `realpath` hoặc `Path.resolve` có thể xử lý symbolic links dựa trên filesystem. Không thể thay thế một thao tác bằng thao tác khác chỉ vì cả hai thường được gọi là “chuẩn hóa path”.

### 2.2. Không có một canonical path phổ quát

Kết quả phụ thuộc:
- Hệ điều hành (POSIX, Windows, macOS).
- Filesystem (case-sensitive, case-insensitive, Unicode normalization).
- Mount points, symlinks, reparse points và bind mounts.
- Directory hiện tại hoặc root được cấu hình.
- Quyền của process, file đang tồn tại hay chưa.
- Cách URL/router/middleware decode trước khi truyền path cho filesystem.
- Những thao tác tiếp theo: `open`, `rename`, `unlink`, `stat`, `extract`, `exec`.

Vì vậy, **đừng chuẩn hóa một chuỗi theo quy tắc Windows rồi dùng nó như đã kiểm tra cho Linux**, hoặc ngược lại.

## 3. Path traversal và biểu diễn `..`

Giả sử service chỉ được đọc báo cáo bên dưới:

```text
/srv/app/reports/
```

Client cung cấp một tên tương đối:

```text
2026/january.pdf
```

Ứng dụng ghép:

```text
/srv/app/reports/2026/january.pdf
```

Nhưng nếu người dùng cung cấp:

```text
../private/example.txt
```

thì đường dẫn cuối có thể được phân giải về nơi **không còn nằm dưới reports**. Đây là **path traversal** (thường được gọi là directory traversal).

Các dạng liên quan:

- `../` và nhiều đoạn `../`.
- `./` hoặc dấu phân cách lặp.
- Đường dẫn tuyệt đối làm root bị bỏ qua hoặc thay thế.
- Dấu `\` trên Windows và trên những tầng có xử lý cả hai separator.
- Dạng URL-encoded như `%2e%2e` hoặc `%2f` sau khi được decode.
- Input được decode nhiều lần bởi proxy/framework/application.
- Symbolic links, junctions hoặc những cơ chế alias filesystem.
- Archive entries trỏ ra ngoài thư mục extraction.

**Không cần có một ký tự nguy hiểm duy nhất xuất hiện nguyên văn trong raw request**. Vấn đề là đường dẫn **được sink cuối cùng diễn giải thành đối tượng nào**.

### 3.1. Hai kiểu tấn công cần tách biệt

**Kiểu A — Lexical traversal:** client dùng các thành phần như `..` hoặc path tuyệt đối để đổi đường dẫn.

**Kiểu B — Filesystem indirection:** client chọn một đường dẫn nhìn có vẻ nằm trong root, nhưng symlink/junction/mount trỏ tới nơi khác.

Chặn ký tự `..` chỉ có thể giảm một phần kiểu A; nó không giải quyết kiểu B.

## 4. Vì sao kiểm tra chuỗi bằng `startsWith` là sai?

Một anti-pattern:

```python
root = "/srv/app/reports"
target = "/srv/app/reports-private/secret.txt"

if target.startswith(root):
    # Sai: đây không chứng minh target nằm dưới root.
    allow()
```

Chuỗi `/srv/app/reports-private` có chung prefix với `/srv/app/reports` nhưng **không phải thư mục con**.

Đây là vấn đề ranh giới **path segment**, không phải prefix ký tự.

Tương tự, việc thêm dấu `/` phía sau root rồi dùng string prefix có thể giảm một số false positive nhưng vẫn không xử lý **symlinks, normalization, filesystem-specific paths, Windows case handling hoặc race**.

**Dùng path-aware APIs** như `Path.relative_to` sau khi phân giải theo chính sách, `os.path.commonpath` với canonical paths hoặc `path.relative` được kiểm tra đúng. Nhưng ngay cả kiểm tra theo path segment vẫn chỉ là một **snapshot** trước khi mở file.

### 4.1. `commonprefix` không phải `commonpath`

Python:

```python
import os

a = "/srv/app/reports"
b = "/srv/app/reports-private/demo.txt"

print(os.path.commonprefix([a, b]))
# Có thể trả "/srv/app/reports": prefix chuỗi.

print(os.path.commonpath([a, b]))
# Trả common ancestor path, ví dụ "/srv/app".
```

`os.path.commonprefix` làm việc theo ký tự. `os.path.commonpath` làm việc theo các thành phần đường dẫn.

Tuy nhiên, `commonpath` không tự **resolve symlink**. Để kiểm tra filesystem object đang tồn tại, cần quyết định chính sách symlink và phân giải trước bằng API phù hợp. Với root và candidate ở ổ đĩa khác nhau trên Windows, `commonpath` có thể báo lỗi; không được coi lỗi ấy là “được phép”.

## 5. Thứ tự phòng vệ: parse → canonicalize → containment → access

Mô hình khái niệm:

```mermaid
flowchart TD
    A["HTTP/upload/archive/DB path input"] --> B["Decode đúng định dạng đầu vào"]
    B --> C["Validate schema path hoặc resource ID"]
    C --> D{"Ứng dụng cần filesystem path tùy ý?"}
    D -->|"Không"| E["Resource ID -> lookup authorized metadata"]
    D -->|"Có, tương đối và giới hạn"| F["Path normalization/resolution theo OS"]
    E --> G["Root hoặc directory handle đáng tin"]
    F --> G
    G --> H["Containment và symlink policy"]
    H --> I["Open/operate qua handle hoặc API root-confined"]
    I --> J["fstat/type/size/quota + authorization"]
    J --> K["Đọc/ghi/trả output an toàn"]
    L["Least privilege / mount policy / quotas"] --> I
```

**Các bất biến quan trọng:**

1. Người dùng không được tự chọn **toàn bộ filesystem namespace** nếu nghiệp vụ chỉ cần một file ID.
2. Root directory và storage key do server xác định.
3. Nếu path là input, phải có **hợp đồng cú pháp và hành vi symlink** rõ.
4. Kiểm tra được áp dụng trên **đúng dạng dữ liệu mà filesystem API nhận**.
5. File access xảy ra qua API giữ được ranh giới root khi có attacker concurrency.
6. Server phải kiểm tra **quyền đối với tài nguyên** độc lập với containment.
7. Nếu file có thể đổi trong lúc xử lý, giữ **file handle đã mở**, không validate một tên rồi mở lại bằng tên đó.
8. Thao tác archive extraction, file write và delete có chính sách riêng, không chỉ dùng hàm đọc file.

## 6. Lexical normalization: cần thiết nhưng không đủ

Các thao tác lexical phổ biến:
- Gộp nhiều dấu `/` trong một số môi trường.
- Loại `.` segment.
- Rút gọn `dir/../` ở mức chuỗi.
- Chuyển path tương đối thành path tuyệt đối dựa trên thư mục gốc.
- Chuẩn hóa separator theo platform.

Ví dụ Node.js:

```javascript
import path from "node:path";

const root = "/srv/app/reports";
const candidate = path.resolve(root, "2026", "..", "2025", "q4.pdf");

// path.resolve chỉ tính đường dẫn trên chuỗi/OS path grammar.
// Nó không kiểm tra quyền, sự tồn tại hoặc symlink target.
```

Ví dụ Python:

```python
import os

print(os.path.normpath("/srv/app/reports/2026/../2025/q4.pdf"))
# /srv/app/reports/2025/q4.pdf
```

**Tại sao không dừng ở đây?** Một path sau `normalize` vẫn có thể chứa segment trỏ qua **symlink** đến nơi ngoài root; hoặc có thể được mở sau khi attacker thay đối tượng filesystem.

### 6.1. Đường dẫn chưa tồn tại

Trong upload/write flow, file đích có thể chưa tồn tại. `realpath`/`resolve(strict=True)` thường cần các path components thực sự tồn tại; `strict=False` hoặc normalize lexical có thể cho ra một tên dự kiến nhưng **không chứng minh file tương lai sẽ nằm trong root tại thời điểm ghi**.

Với file cần tạo mới, nên **mở parent directory an toàn rồi tạo file tương đối với directory handle**, hoặc dùng API root-confined tương đương. Không “canonicalize một file chưa tồn tại” rồi cho rằng đã chống race.

## 7. URL decoding không phải filesystem canonicalization

Một endpoint tải tài liệu có thể nhận URL:

```text
GET /download?name=2026%2Fjanuary.pdf
```

Framework có thể percent-decode query parameter thành:

```text
2026/january.pdf
```

Nếu input có `%2e%2e`, `%2f` hoặc `%5c`, bộ giải mã có thể tạo các ký tự có nghĩa với path parser phía sau. Nhưng cách decode phụ thuộc **query, URL path, proxy và framework**.

### 7.1. Lỗi “check trước, decode sau”

```text
Raw HTTP parameter
    -> kiểm tra không có dấu "../"
    -> URL decode
    -> filesystem open
```

Nếu validation được chạy trên raw bytes nhưng filesystem nhận path sau decode, hai tầng đang hiểu **hai chuỗi khác nhau**.

Cách đúng:
1. Dùng framework request parser theo hợp đồng rõ.
2. Xác định server nhận **resource ID hay relative path**.
3. Validate giá trị cuối đã parse trước khi ánh xạ tới file.
4. Không decode lặp lại một cách tùy tiện sau khi validation.
5. Thao tác file qua đường truy cập bảo vệ root/symlink policy.

### 7.2. Không có quy tắc “decode cho tới khi hết phần trăm”

Ví dụ:

```text
Raw input:  %252e%252e%252f
Decode 1:   %2e%2e%2f
Decode 2:   ../
```

Đây là ví dụ về **nhiều tầng decode**, không phải hướng dẫn ứng dụng tự decode hai lần. Thực tế cần **một contract decode** theo format và tránh consumer decode lại. Nếu có nhiều proxy/adapter, test behavior thực tế và từ chối input mơ hồ khi cần.

### 7.3. URL path và file path là hai grammar khác nhau

Một URL sử dụng slash, scheme, query và fragment. Filesystem có luật của OS, root và symlink. `new URL(...)` có thể chuẩn hóa dot-segments ở URL, nhưng **không chứng minh một file ở trong storage root**.

Đừng dùng `encodeURIComponent` hoặc HTML escaping như một phép kiểm tra an toàn filesystem path. URL encoding có nhiệm vụ giữ **cấu trúc URL**, không phải giới hạn quyền đọc file.

## 8. Unix/POSIX: symlinks và mount points

Trên POSIX, slash `/` ngăn cách path components; `.` là thư mục hiện tại và `..` thường trỏ tới parent. Symbolic link là một filesystem object chứa đường dẫn đích; khi được follow, path resolution có thể đi nơi khác.

Ví dụ:

```text
/srv/app/reports/
    q4.pdf
    latest -> /srv/app/private/financial.pdf
```

Một request `latest` nhìn giống tên file hợp lệ ở trong root. Nhưng nếu API file open **follow symlink**, object cuối có thể ở `/srv/app/private`.

### 8.1. Symlink ở đoạn giữa

Không chỉ leaf file mới nguy hiểm:

```text
/srv/app/reports/current -> /srv/app/private
/srv/app/reports/current/report.pdf
```

Nếu chỉ từ chối symlink ở **final component**, một symlink ở **parent component** vẫn có thể đổi nghĩa path. Với thao tác nhiều cấp, cần policy áp dụng toàn bộ đường phân giải.

### 8.2. Hard links và mount points

- **Hard link** là nhiều tên trỏ cùng inode; nó không cần symlink resolution. Nếu attacker có quyền tạo hard link tới một file mà policy không dự kiến, lexical containment **không đủ để diễn đạt ownership của nội dung**.
- **Mount point/bind mount** có thể làm một thư mục bên dưới root ánh xạ tới filesystem khác. Một root boundary dạng “không thoát path” và policy “không đi qua mount” là **hai yêu cầu khác nhau**.
- Filesystem permissions, namespace/mount configuration và khả năng tạo hard link quyết định tác động.

Một chính sách **root-confined path resolution** không tự đảm bảo tất cả dữ liệu bên dưới root thuộc đúng tenant. Để bảo vệ nội dung riêng, cần **authorization gắn với resource ID/ACL**.

## 9. TOCTOU: canonicalize rồi mở vẫn có race

**TOCTOU (Time of Check to Time of Use)** là khoảng thời gian giữa:
1. Kiểm tra path có vẻ hợp lệ.
2. Sử dụng path để mở/ghi/xóa file.

Trong khoảng đó, một actor có quyền sửa thư mục có thể **đổi symlink, rename file hoặc thay đổi directory entry**.

```text
t0: candidate.resolve() -> /srv/app/reports/allowed.txt
t1: kiểm tra candidate nằm trong root
t2: attacker thay allowed.txt hoặc một parent bằng symlink
t3: open(candidate) follow đối tượng mới
```

Nếu mở lại bằng path string ở t3, file được mở có thể **khác đối tượng đã kiểm tra** tại t0.

**Kết luận:** với thư mục có khả năng bị tác động đồng thời, kiểm tra `realpath` rồi gọi `open(original_path)` **không đủ để loại bỏ symlink race**.

### 9.1. Giữ file descriptor của đối tượng đã được mở

Thay vì validate một path rồi mở lại path đó, hệ thống có thể:
- Mở **trusted root directory handle**.
- Duyệt những path components tương đối với handle đó.
- Từ chối symlinks theo policy, hoặc dùng primitive root-confined hỗ trợ symlinks an toàn.
- Mở final file và kiểm tra kiểu/metadata qua **handle đã mở** (`fstat`).
- Đọc/ghi qua **cùng handle**, không tra lại tên file.

Đây là cách giảm sự lệch đối tượng giữa check và use. Nó đòi hỏi API đúng platform; `O_NOFOLLOW` trên **final component** không tự bảo vệ các symlinks ở parent nếu các parent được phân giải lại bằng path string.

## 10. Python: `Path.resolve()` và kiểm tra containment tại một thời điểm

Với một ứng dụng có **thư mục lưu trữ đáng tin**, không có actor sửa tên/symlink giữa check và open, có thể dùng `pathlib`:

```python
from pathlib import Path

ROOT = Path("/srv/app/reports").resolve(strict=True)

def checked_existing_file(relative_name: str) -> Path:
    if type(relative_name) is not str or not relative_name:
        raise ValueError("Invalid path")

    candidate = (ROOT / relative_name).resolve(strict=True)

    # Path.is_relative_to kiểm tra theo path components.
    if not candidate.is_relative_to(ROOT):
        raise PermissionError("Path outside allowed root")

    if not candidate.is_file():
        raise ValueError("Not a regular file")

    return candidate
```

Điểm đúng:
- `resolve(strict=True)` phân giải đường dẫn cho object **đang tồn tại**, bao gồm symlinks theo platform.
- `is_relative_to(ROOT)` dựa trên **path components**, không phải so khớp prefix ký tự.
- File nằm ngoài root sau symlink resolution sẽ bị từ chối ở thời điểm kiểm tra.
- Nếu file không tồn tại, phương thức có thể báo lỗi; nên từ chối hoặc chuyển sang policy file creation riêng.

**Giới hạn thiết yếu:** hàm trả về một **path string**, không khóa object. Nếu một attacker có quyền đổi entry trước `candidate.open()`, **TOCTOU vẫn tồn tại**. Với kho do hệ thống quản lý và chỉ service account có quyền sửa, rủi ro thấp hơn; với thư mục share/upload/temp không tin cậy, cần phương pháp handle-based mạnh hơn.

### 10.1. `Path.is_relative_to` không tự resolve symlink

`Path.is_relative_to` kiểm tra quan hệ path dựa trên cách biểu diễn lexical của hai `Path`. Vì vậy:

```python
# Không dùng riêng điều này để bảo vệ filesystem path.
if (ROOT / user_path).is_relative_to(ROOT):
    allow()
```

Một path có symlink nằm trong root vẫn có thể follow ra ngoài. Nếu dùng cách `resolve` + `is_relative_to`, phải hiểu policy về symlink và giới hạn race.

### 10.2. Không dùng `resolve(strict=False)` để xác nhận file tương lai

`strict=False` có thể chuẩn hóa các thành phần hiện có và giữ những phần chưa tồn tại. Nó hữu ích cho tính toán đường dẫn dự kiến nhưng không phải bằng chứng file được tạo tại đó **sẽ không bị chuyển hướng khi mở**.

Với upload, tạo file bằng API trên **parent directory đã được giữ handle** và dùng tên do server tạo.

## 11. Python trên POSIX: duyệt từ directory file descriptor

Một cách mạnh hơn khi ứng dụng chỉ cần **đọc file thường** và **không cho symlink ở bất kỳ path component nào** là mở từng segment tương đối với directory handle.

Ví dụ minh họa cho POSIX hỗ trợ `dir_fd`, `O_DIRECTORY` và `O_NOFOLLOW`:

```python
import os
import re
import stat

MAX_FILE_BYTES = 4 * 1024 * 1024
SEGMENT = re.compile(r"[A-Za-z0-9._-]{1,100}\Z")

def parse_relative_segments(value: object) -> list[str]:
    if type(value) is not str or not value or len(value) > 512:
        raise ValueError("Invalid relative file name")

    # API chỉ nhận POSIX-style relative names; không nhận Windows slash,
    # absolute path hoặc colon syntax. Quy tắc này là hợp đồng ứng dụng.
    if value.startswith("/") or "\\" in value or ":" in value:
        raise ValueError("Unsupported path syntax")

    parts = value.split("/")
    if (
        not parts or
        any(p in ("", ".", "..") or SEGMENT.fullmatch(p) is None
            for p in parts)
    ):
        raise ValueError("Invalid path segments")

    return parts

def read_regular_file_beneath(root_dir: str, user_relative: str) -> bytes:
    parts = parse_relative_segments(user_relative)

    root_flags = (
        os.O_RDONLY |
        os.O_DIRECTORY |
        os.O_CLOEXEC |
        os.O_NOFOLLOW
    )
    current_fd = os.open(root_dir, root_flags)

    try:
        for segment in parts[:-1]:
            next_fd = os.open(
                segment,
                root_flags,
                dir_fd=current_fd,
            )
            os.close(current_fd)
            current_fd = next_fd

        file_flags = (
            os.O_RDONLY |
            os.O_CLOEXEC |
            os.O_NOFOLLOW |
            os.O_NONBLOCK
        )
        file_fd = os.open(
            parts[-1],
            file_flags,
            dir_fd=current_fd,
        )

        with os.fdopen(file_fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("Expected a regular file")
            if info.st_size > MAX_FILE_BYTES:
                raise ValueError("File too large")

            data = stream.read(MAX_FILE_BYTES + 1)
            if len(data) > MAX_FILE_BYTES:
                raise ValueError("File too large")
            return data
    finally:
        os.close(current_fd)
```

### 11.1. Tại sao thiết kế này khác `resolve` rồi `open`?

- `parse_relative_segments` **không cho** `.`, `..`, empty segment hoặc separators ngoài contract.
- `os.open(root_dir, ...)` mở một directory descriptor làm điểm neo.
- Mỗi parent segment được mở **tương đối với descriptor trước đó**, dùng `O_DIRECTORY | O_NOFOLLOW`.
- Final component được mở bằng `O_NOFOLLOW`, tránh follow **symlink ở leaf**.
- `os.fstat` xác nhận **đối tượng đã mở** là regular file.
- `read(MAX_FILE_BYTES + 1)` còn bảo vệ khi file tăng kích thước sau khi đã đọc metadata.
- `O_NONBLOCK` giúp tránh bị kẹt khi một entry là FIFO trước khi `fstat` từ chối. Nó **không thay thế kiểm soát device files hoặc một sandbox**.

Nhờ các parent directories cũng được giữ bằng descriptor, một thao tác rename ngoài tiến trình không dễ chuyển chuỗi path mới vào bước open kế tiếp theo kiểu **validate rồi resolve lại từ tên gốc**.

### 11.2. Những giới hạn cần tuyên bố rõ

- Đây là code minh họa **POSIX/Linux**, không chạy nguyên trạng trên Windows; `dir_fd` và flags có thể không được hỗ trợ bởi platform khác.
- Nó cố tình **cấm mọi symlink**, kể cả symlink hợp lệ vẫn nằm trong root. Nếu ứng dụng cần cho symlink nội bộ, dùng primitive root-confined thích hợp.
- Các root/ancestor paths khi `os.open(root_dir)` được gọi vẫn phải được quản lý đáng tin; root directory không được attacker tự thay thế.
- Cần **filesystem permissions** ngăn user khác sửa trực tiếp kho tài liệu nếu policy không cho.
- Một regular file có thể là hard link hoặc nằm trên mount point; nếu chính sách cần không đi qua mount/hardlink, phải bảo vệ bổ sung.
- Một process được cấp quyền đọc toàn bộ hệ thống vẫn có thể có nhiều con đường truy cập ngoài root ở nơi khác; **least privilege** là phòng vệ cần thiết.
- Giới hạn file size không phải thời gian đọc tuyệt đối; cần timeout và request/job quotas.
- Nếu quy trình đọc dữ liệu theo encoding/text khác, thêm validation phù hợp sau khi đọc bytes.
- Nếu root bị thay thế **trước thời điểm mở**, ví dụ bởi quyền OS của attacker, bài toán trust root chưa được giải quyết.

**Quan trọng:** API này bảo vệ một loại file read. Upload/write/delete/archive extraction cần những thao tác handle-based riêng, không tự động an toàn chỉ vì hàm đọc trên tồn tại.

## 12. Linux `openat2`: giới hạn path resolution ở kernel

Trên Linux hỗ trợ `openat2(2)` (được giới thiệu ở Linux 5.6), ứng dụng có thể yêu cầu kernel áp dụng những ràng buộc path resolution đối với một directory file descriptor.

Những flags thường liên quan:

| Cờ `openat2` | Ý nghĩa ở mức khái niệm | Khi hữu ích |
| --- | --- | --- |
| `RESOLVE_BENEATH` | Không cho path resolution thoát ra khỏi directory fd | Root-confined relative access |
| `RESOLVE_IN_ROOT` | Diễn giải root directory như root tạm cho lookup | Một kiểu hạn chế đường phân giải khác |
| `RESOLVE_NO_SYMLINKS` | Cấm symlinks trong các thành phần được phân giải | Policy không cho symlinks |
| `RESOLVE_NO_MAGICLINKS` | Cấm magic links như một số đường `/proc` | Defense in depth |
| `RESOLVE_NO_XDEV` | Không đi qua mount points trong path resolution | Khi policy không cho mount crossing |

Ví dụ **minh họa Linux-specific**, chưa bao gồm toàn bộ xử lý lỗi, quyền và resource limits:

```c
#define _GNU_SOURCE
#include <fcntl.h>
#include <linux/openat2.h>
#include <sys/syscall.h>
#include <unistd.h>

int open_beneath_root(int root_fd, const char *relative_name) {
    struct open_how how = {
        .flags = O_RDONLY | O_CLOEXEC,
        .resolve =
            RESOLVE_BENEATH |
            RESOLVE_NO_SYMLINKS |
            RESOLVE_NO_MAGICLINKS
    };

    return (int)syscall(
        SYS_openat2,
        root_fd,
        relative_name,
        &how,
        sizeof(how)
    );
}
```

`root_fd` phải trỏ đến **directory đáng tin đã mở**. Code gọi phải kiểm tra:
- `relative_name` theo contract, không nhận path tùy ý.
- Return code và `errno`; **fail-closed** nếu syscall/flag không hỗ trợ.
- Type/size/permissions trên file descriptor đã mở.
- Authorization theo resource ID, không chỉ check path.
- CPU/IO quota, network/filesystem namespace khi cần.

**Không coi `RESOLVE_BENEATH` và `RESOLVE_IN_ROOT` là các cờ nên bật đồng thời một cách mặc định.** Chúng biểu đạt hai cách policy khác nhau và có giới hạn kết hợp/khả năng hỗ trợ tùy kernel; phải dùng đúng Linux API và kiểm thử.

### 12.1. Nếu ứng dụng cần symlinks nội bộ

Có trường hợp symlink bên trong root trỏ đến file khác **vẫn ở trong root**. Một chính sách root-confined có thể cho phép điều này với `RESOLVE_BENEATH` hoặc `RESOLVE_IN_ROOT` khi được cấu hình đúng, thay vì cấm mọi symlink.

Nhưng phải xác định:
- Có cho absolute symlinks không?
- Có cho magic links không?
- Có cho mount crossing không?
- File đích thuộc resource/tenant nào?
- Có đủ kernel/platform support và negative tests không?

Nếu không cần symlinks, **cấm symlinks** thường dễ review và ít nhập nhằng hơn.

## 13. Go: `filepath.Clean` khác cơ chế root-confined open

Trong Go, `filepath.Clean` xử lý đường dẫn ở mức lexical. Nó không tự xác minh symlink hoặc quyền.

```go
package example

import "path/filepath"

func CleanName(userInput string) string {
    return filepath.Clean(userInput)
}
```

Đây **không** phải hàm chống path traversal: `Clean("a/../../b")` có thể cho ra tên nằm ngoài cấu trúc dự kiến, và symlinks có thể dẫn tới object khác.

### 13.1. Go `os.OpenRoot` (Go 1.24 trở lên)

Các phiên bản Go mới cung cấp `os.OpenRoot` và đối tượng `Root` để thực hiện filesystem operations giới hạn trong một thư mục gốc.

```go
package storage

import (
    "errors"
    "io"
    "os"
    "regexp"
)

var safeName = regexp.MustCompile("^[A-Za-z0-9._-]{1,80}$")

func ReadReport(rootPath string, filename string) ([]byte, error) {
    if !safeName.MatchString(filename) ||
        filename == "." || filename == ".." {
        return nil, errors.New("invalid filename")
    }

    root, err := os.OpenRoot(rootPath)
    if err != nil {
        return nil, err
    }
    defer root.Close()

    file, err := root.Open(filename)
    if err != nil {
        return nil, err
    }
    defer file.Close()

    // Hạn chế lượng dữ liệu và kiểm tra kiểu đối tượng.
    st, err := file.Stat()
    if err != nil || !st.Mode().IsRegular() {
        return nil, errors.New("not a regular file")
    }

    const limit = 4 * 1024 * 1024
    if st.Size() > limit {
        return nil, errors.New("file too large")
    }

    data, err := io.ReadAll(io.LimitReader(file, limit+1))
    if err != nil || len(data) > limit {
        return nil, errors.New("file outside size policy")
    }
    return data, nil
}
```

**Phạm vi:** ví dụ chỉ dùng một filename segment và API root-confined theo phiên bản Go hỗ trợ. Cần kiểm tra hành vi symlink, mount points và hệ điều hành cụ thể, vì “không thoát root” không đồng nghĩa “cấm mọi symlink”. Với các bản Go cũ, không thể gọi `os.OpenRoot`; phải sử dụng cơ chế tương ứng đã kiểm chứng hoặc thư viện hỗ trợ root-confined operations.

Việc root-confined open giúp kiểm soát namespace filesystem, nhưng **không biết file thuộc quyền của user nào**. Authorization và permissions vẫn tách biệt.

## 14. Node.js: `path.resolve`, `fs.realpath` và giới hạn của check trước open

Trong Node.js:

- `path.resolve` và `path.normalize` chủ yếu làm việc ở mức lexical path.
- `fs.realpath`/`fs.promises.realpath` có thể phân giải symlink cho file đang tồn tại.
- `path.relative` hỗ trợ kiểm tra quan hệ path theo segments trên platform đang chạy.
- `fs.open` mở file, nhưng không tự có cùng mô hình “root confined” như một API kernel chuyên dụng nếu chỉ nhận raw path string.

Ví dụ **kiểm tra snapshot**, phù hợp với thư mục chỉ được dịch vụ đáng tin chỉnh sửa:

```javascript
import fs from "node:fs/promises";
import path from "node:path";

async function checkedExistingPath(rootDir, userRelative) {
  if (
    typeof userRelative !== "string" ||
    userRelative.length === 0 ||
    userRelative.length > 512 ||
    path.isAbsolute(userRelative)
  ) {
    throw new Error("Invalid relative path");
  }

  const realRoot = await fs.realpath(rootDir);
  const realCandidate = await fs.realpath(
    path.resolve(realRoot, userRelative)
  );

  const rel = path.relative(realRoot, realCandidate);
  const outside =
    rel === ".." ||
    rel.startsWith(".." + path.sep) ||
    path.isAbsolute(rel);

  if (outside || rel === "") {
    throw new Error("Path outside allowed root");
  }

  return realCandidate;
}
```

**Cách đọc đúng:** nó kiểm tra vị trí file **tại thời điểm `realpath` trả kết quả**. Không dùng hàm này làm bằng chứng chống race nếu file/directory có thể bị thay đổi trước khi gọi `fs.open`. Nó cũng không tự từ chối alternate streams hoặc reparse point behaviors trên Windows nếu contract không xử lý các trường hợp đó.

### 14.1. `O_NOFOLLOW` cho final component không đủ cho toàn path

Node.js có thể cung cấp các file open flags tương ứng với OS, nhưng một chế độ từ chối symlink ở **leaf** không tự từ chối symlinks ở **parent path components** nếu các parent vẫn được giải quyết từ một path string.

Khi cần bảo đảm root confinement dưới concurrent attacker changes:
- Dùng một service/worker không cho attacker sửa trực tiếp directory tree.
- Hoặc dùng **native root-confined filesystem APIs** có support trên platform/Node runtime tương ứng.
- Hoặc chuyển thao tác tới backend hỗ trợ directory descriptors/openat2.
- Không suy rằng `realpath` + `open` đã loại bỏ TOCTOU.

## 15. Java `Path.normalize`, `toRealPath` và `SecureDirectoryStream`

Trong Java NIO:

```java
import java.nio.file.Path;
import java.nio.file.Paths;

Path root = Paths.get("/srv/app/reports");
Path lexical = root.resolve("../private/example.txt").normalize();
```

`normalize` là lexical. Để làm việc với file tồn tại, `toRealPath` có thể phân giải filesystem path và symlinks:

```java
import java.nio.file.Files;
import java.nio.file.Path;

Path rootReal = root.toRealPath();
Path candidateReal = rootReal
    .resolve(userRelativeName)
    .toRealPath();

if (!candidateReal.startsWith(rootReal)) {
    throw new SecurityException("Outside root");
}

if (!Files.isRegularFile(candidateReal)) {
    throw new IllegalArgumentException("Not a regular file");
}
```

`Path.startsWith(Path)` kiểm tra các components theo semantics của provider, khác với `String.startsWith`. Tuy nhiên:
- `toRealPath` cần xử lý lỗi file không tồn tại.
- Symlink đích có thể thay đổi giữa `toRealPath` và thao tác file.
- `Files.isRegularFile` là một phép check khác, cũng có thể chịu race.
- Authorization theo user/tenant vẫn cần.
- Windows và POSIX có provider semantics khác nhau.

### 15.1. `SecureDirectoryStream`

Java NIO có `SecureDirectoryStream` cho một số filesystem providers, hỗ trợ thao tác tương đối với directory stream trong bối cảnh cần giảm race. Không phải provider nào cũng trả về loại này và cách thao tác phải được thiết kế đúng cho **mỗi component**.

Nếu yêu cầu bảo mật nghiêm ngặt:
1. Kiểm tra provider hỗ trợ `SecureDirectoryStream`.
2. Sử dụng relative operations trên directory stream.
3. Xác định rõ policy symlinks với `LinkOption.NOFOLLOW_LINKS` khi phù hợp.
4. Kiểm tra file type và thao tác bằng handle/open channel.
5. **Fail-closed** nếu provider không hỗ trợ cơ chế bắt buộc.
6. Test symlink swaps và move/rename trong sandbox.

Không thể chỉ thêm `normalize` hoặc `toRealPath` vào đầu phương thức rồi khẳng định Java code đã an toàn trước TOCTOU.

## 16. Windows: drive, UNC, reparse point và tên file đặc biệt

Windows có path grammar và aliasing riêng. Ví dụ:

```text
C:\App\Data\Reports\report.pdf
C:relative-to-drive-current-directory.txt
\rooted-on-current-drive\file.txt
\\server\share\folder\file.txt
\\?\C:\App\Data\file.txt
```

Những dạng này có ngữ nghĩa khác nhau:
- `C:\...` là drive-qualified absolute path thông thường.
- `C:foo` là **drive-relative path**, không giống `C:\foo`.
- `\foo` là rooted path trên drive context phù hợp.
- `\\server\share\...` là UNC network path.
- `\\?\...` liên quan Windows extended-length/device namespace semantics.

Ngoài ra cần lưu ý:
- **Junctions và reparse points** có thể chuyển hướng resolution như symlinks ở nhiều tình huống.
- **Alternate Data Streams (ADS)** trên NTFS có syntax dạng `name:stream`; nên từ chối colon trong filename nếu không có nhu cầu.
- **Trailing spaces/dots** có thể được chuẩn hóa khác nhau tùy Windows API/namespace.
- Một số **reserved device names** như `CON`, `NUL`, `PRN`, `AUX`, `COM1` và `LPT1` cần policy riêng.
- Case-insensitive comparison có thể áp dụng ở nhiều filesystem/directory configurations nhưng không phải toàn Windows đồng nhất.
- Mạng share, mapped drives và filesystem ACL có thể ảnh hưởng quyền truy cập.

**Không nên tự viết một “Windows canonicalizer” bằng replace backslash/lowercase.** Sử dụng APIs có semantics Windows rõ, deny những dạng path ngoài contract, và khi cần chống race, dùng handle-based operations cùng reparse-point policy tương ứng.

### 16.1. Một regex filename cho Windows không tự đủ

Ví dụ `^[A-Za-z0-9._-]+$` có thể chặn slash và colon, nhưng nó vẫn cho:
- `.` và `..` nếu không kiểm tra riêng.
- `CON` hoặc `NUL` là những tên nhạy cảm theo Windows.
- Tên kết thúc bằng dấu chấm có thể bị API xử lý khác.
- Tên quá dài hoặc không hợp policy sản phẩm.

Nếu ứng dụng cần cross-platform filename, một **server-generated opaque name** như UUID/asset ID thường ít nhập nhằng hơn chấp nhận filename tùy ý trên mọi OS.

## 17. Case sensitivity, Unicode và canonical identity

Một số filesystem là case-sensitive, một số case-insensitive hoặc cho cấu hình khác nhau. Unicode cũng có nhiều cách biểu diễn những ký tự nhìn tương tự.

Ví dụ hai filename có thể trông giống nhau nhưng khác:
- Cách kết hợp Unicode code points (NFC/NFD).
- Case folding của chữ cái.
- Dấu cách không phá vỡ (non-breaking space).
- Dấu chấm/ký tự gần giống dấu chấm.
- Ký tự separator có vẻ giống slash nhưng không phải slash theo parser.

**Không có phép Unicode normalization phổ quát để biến mọi filename thành một object duy nhất trên mọi filesystem**. Ứng dụng cần:
1. Chọn policy canonical text cho **identifiers** nếu cần, không tự động sửa tùy ý tên đã lưu.
2. Dựa vào **filesystem API thực tế** khi thao tác file.
3. Dùng **opaque storage keys** để tránh xung đột tên hiển thị.
4. Kiểm tra uniqueness/ACL tại database/metadata layer.
5. Không dùng lowercase string prefix để xác minh containment trên hệ thống hỗn hợp.

### 17.1. Tên hiển thị khác tên lưu trên đĩa

Với upload:
- `original_filename` là metadata chưa tin cậy để hiển thị.
- `storage_key` là giá trị server tạo, dùng để lưu.
- `asset_id` là khóa tài nguyên trong database, gắn với owner/tenant.
- `download_name` là tên được format cho Content-Disposition.
- `storage_path` là vị trí nội bộ do service quản lý.

Trộn các giá trị này làm tăng rủi ro: một filename có ký tự path control trở thành storage path; một storage path bị lộ qua response; một download name được dùng để đọc file mà client không được phép xem.

## 18. Phòng vệ ưu tiên: không nhận path tùy ý nếu chỉ cần resource ID

Một thiết kế thường tốt hơn:

```text
GET /files/FILE-42/download
    -> xác thực principal
    -> DB lookup FILE-42
    -> kiểm tra owner/tenant/action
    -> storage key do server tạo
    -> mở tài nguyên qua trusted storage API
    -> stream file với Content-Disposition riêng
```

Code nghiệp vụ có thể làm:

```python
def download_file(user, file_id):
    record = repository.get_file(file_id)

    if record is None:
        raise NotFound()

    authorize(
        subject=user,
        action="download",
        resource=record,
    )

    # record.storage_key do service tạo và kiểm soát.
    stream = storage.open_by_key(record.storage_key)
    return stream
```

`NotFound`, `authorize` và `storage.open_by_key` là các abstractions minh họa. Điểm cốt lõi:
- Client gửi **ID**, không gửi `/srv/app/secret`.
- Metadata liên kết ID với owner và storage key đáng tin.
- Storage backend không lấy raw input làm path.
- Authorization chạy trước khi stream dữ liệu.
- Có thể thay local disk bằng object storage mà không đổi giao thức client.

### 18.1. Resource ID vẫn phải được kiểm tra quyền

Ngay cả một `FILE-42` match regex hoàn hảo cũng có thể là tài liệu của người khác. **Path validation, canonicalization và ID syntax không thay thế BOLA/IDOR protection**.

Một app dùng URL có mã tài liệu đoán được phải luôn đối chiếu owner/ACL tại server. Không tự coi folder `tenant-42` do request cung cấp là bằng chứng user thuộc tenant đó.

## 19. Upload file an toàn: không lưu theo original filename

Mẫu sai:

```python
# KHÔNG NÊN.
destination = upload_root / uploaded_file.filename
with destination.open("wb") as stream:
    stream.write(uploaded_file.read())
```

Nguy cơ:
- Filename có path separators hoặc `..`.
- Absolute path hoặc Windows-specific path.
- Filename trùng file khác, gây overwrite.
- Symlink/rename trong upload folder.
- File rất lớn hoặc nén quá mạnh.
- Nội dung file không đúng loại công bố.
- User có thể ghi file vào vị trí được phục vụ/thực thi ngoài ý định.

### 19.1. Pipeline upload đề xuất

```mermaid
flowchart TD
    A["User upload: bytes + display filename"] --> B["Authentication + quyền upload"]
    B --> C["Request/body size quota"]
    C --> D["Validate actual content/media type"]
    D --> E["Generate random storage key"]
    E --> F["Create file qua directory handle / private storage API"]
    F --> G["O_EXCL/no overwrite + permissions tối thiểu"]
    G --> H["Write bounded bytes + fsync theo yêu cầu"]
    H --> I["Persist owner/tenant/ACL metadata"]
    I --> J["Trả asset ID, không trả raw storage path"]
    K["Filename chỉ là metadata hiển thị"] --> I
```

Tên file gốc có thể được lưu riêng sau khi áp dụng giới hạn, chuẩn hóa hợp đồng hiển thị và loại bỏ control characters. **Không dùng nó để tự tạo đường dẫn lưu trữ**.

### 19.2. Tạo mới thay vì ghi đè

Với file upload, `O_CREAT | O_EXCL` (hoặc primitive “create only”) có thể giúp từ chối một tên đã tồn tại, thay vì vô tình overwrite file hoặc follow một entry ngoài ý định. Nhưng cần:
- Directory handle/root an toàn.
- Filename do server tạo.
- Permissions phù hợp (ví dụ file riêng tư).
- Hạn chế symlink/hardlink và untrusted directory mutation.
- Đảm bảo không có bước rename/move sau đó vượt root.

Không chỉ thêm `"x"` vào mode file rồi coi toàn bộ upload flow an toàn; mọi parent directory và authority của process vẫn quan trọng.

## 20. File write an toàn và atomic replacement

Ghi file khác đọc file. Một path check sai có thể khiến hệ thống:
- Ghi đè tài liệu khác.
- Sửa cấu hình/asset thuộc ứng dụng.
- Ghi vào file ngoài thư mục dự kiến.
- Thay file sau khi validation, hoặc tạo link thay vì file.
- Làm hỏng dữ liệu đồng thời khi nhiều worker cập nhật.

### 20.1. Mô hình ghi theo directory handle

Trong môi trường POSIX, một thiết kế có thể:
1. Mở root directory đáng tin và giữ file descriptor.
2. Chọn tên file **server-generated** không chứa separator.
3. Dùng `openat` tương đương với `O_CREAT | O_EXCL | O_NOFOLLOW` và permission mode chặt.
4. Chỉ ghi bytes đã giới hạn và đúng nội dung được phép.
5. `fsync` khi yêu cầu durability.
6. Dùng `renameat`/`renameat2` hoặc primitive tương đương với source/destination directory handles nếu cần atomic publish.
7. Đảm bảo name collision và overwrite policy rõ.
8. Đóng descriptors đúng, dọn temporary artifacts khi lỗi.

**Atomic rename chỉ bảo đảm một nhóm tính chất nhất quán nhất định; nó không tự bảo đảm quyền, root containment hoặc bí mật dữ liệu** nếu tên và directory không được kiểm soát.

### 20.2. Tránh `check exists → open for write`

```python
# KHÔNG NÊN nếu folder có actor khác sửa entry.
if not target.exists():
    with target.open("wb") as f:
        f.write(data)
```

Giữa `exists` và `open`, file khác có thể xuất hiện. Với file creation, dùng **atomic create** (`O_EXCL` hoặc API tương đương) và xử lý lỗi “already exists” thay vì kiểm tra rồi hành động.

## 21. Archive extraction và Zip Slip

Một archive chứa nhiều entry names. Nếu mỗi entry được nối vào extraction root mà không kiểm tra, một entry có `../` hoặc absolute path có thể hướng ghi ra ngoài thư mục đích. Đây thường được gọi là **Zip Slip**.

Ví dụ logic sai:

```python
# KHÔNG NÊN: pseudocode.
for member in archive:
    target = extract_root / member.name
    write_bytes(target, member.data)
```

Đầu vào thực tế có thể đến từ ZIP, TAR hoặc những định dạng backup/attachment khác; **mỗi loại có semantics và special entries riêng**.

### 21.1. Những vấn đề cần kiểm tra

- Path entry là absolute hay relative?
- Có `..` hoặc separator trái policy?
- Windows-style `\` có được importer/OS diễn giải là separator không?
- Có symlink, hardlink, directory link, device file hoặc special type không?
- Một entry có thể tạo symlink, rồi entry sau dùng symlink đó để đi ra ngoài root không?
- Có file trùng tên sau normalization/case folding?
- Có zip/tar bomb từ compressed size nhỏ nhưng expanded size lớn không?
- Có quá nhiều entries hoặc nesting quá sâu không?
- Có metadata permission/owner/timestamp nào cần loại bỏ không?
- File có đuôi/thực thể được thực thi bởi hệ thống sau extraction không?

### 21.2. Quy trình extraction được kiểm soát

1. Parse archive bằng library phù hợp; không sử dụng raw member names làm filesystem paths.
2. Giới hạn **số entries, tổng expanded bytes, bytes mỗi file, độ sâu và thời gian**.
3. Định nghĩa contract entry paths, ví dụ POSIX-style relative segments và không có `..`.
4. Từ chối absolute/drive-relative/UNC/devices và separators ngoài contract.
5. Chỉ chấp nhận regular files và directories nếu nghiệp vụ không cần links.
6. Tạo directories/files **relative to root directory handle** bằng primitive an toàn.
7. Không để entry trong archive tạo symlink/hardlink được các entries sau lợi dụng.
8. Đặt permissions và ownership do server quyết định.
9. Không ghi đè các file/metadata ngoài policy.
10. Chạy scan/validation file type sau extraction khi nghiệp vụ cần.
11. Dùng thư mục extraction cô lập, không dùng root chứa cấu hình/secret.
12. Chỉ publish dữ liệu qua một bước xác minh/authorization.

**Không suy rằng gọi `extractall` của một thư viện là đã áp đúng mọi policy của sản phẩm.** Có thư viện thực hiện một số normalization/traversal protections, nhưng khả năng hỗ trợ symlink/hardlink, limits, overwrites và behavior khác nhau theo phiên bản. Cần test chính implementation.

## 22. Đường dẫn file trong HTML, URL, SQL và shell: nhiều sink liên tiếp

Một filename có thể đi qua:
1. HTTP request parameter.
2. URL decoder.
3. Filesystem path builder.
4. Database metadata.
5. Download response header `Content-Disposition`.
6. HTML/JavaScript dùng làm link.
7. Log collector hoặc email.

Các ranh giới khác nhau:

| Sink | Lỗi có thể xảy ra | Phòng vệ |
| --- | --- | --- |
| Filesystem path | Traversal, symlink, TOCTOU | Root confinement + directory handles |
| Database query | SQL injection | Parameterized query/ORM |
| HTML text/attribute | XSS/HTML injection | Context-specific output encoding |
| URL path/query | URL structure injection | URL builder + component encoding |
| HTTP download header | Header/CRLF injection | Content-Disposition builder |
| Shell command | Option/command injection | Tránh shell; argument list/option policy |
| Log record | Log forging | Structured logging, control chars handling |
| Object storage key | Cross-tenant access | Key mapping + ACL + storage policy |
| Archive extraction | Zip Slip, special entries | Safe entry parsing + handle-based extraction |

**Một bước `Path.resolve` không làm dữ liệu an toàn cho các parser sau đó.** File đã được đọc an toàn nhưng nội dung được đưa vào `innerHTML` vẫn có thể gây HTML injection; metadata được dùng làm command argument có thể gây argument injection nếu thiếu `--`/option policy.

## 23. Kiểm tra quyền theo tài nguyên, không theo “path nằm dưới root”

Hai người dùng có thể lưu file dưới cùng một thư mục root:

```text
/srv/app/tenant-files/
    tenant-A/
    tenant-B/
```

Nếu ứng dụng chỉ xác nhận candidate nằm dưới `/srv/app/tenant-files`, user A có thể yêu cầu file của B nếu được phép chỉ định `tenant-B`. **Containment theo root chung không chứng minh quyền tenant**.

Cần:
- Subject được xác thực, role/tenant từ nguồn đáng tin.
- Metadata record xác định file và owner/ACL.
- Action như read/download/write/delete/share phải được kiểm tra riêng.
- Server mapping file ID → storage key không do client tùy ý dựng.
- Không tin tenant ID, directory hoặc URL do client cung cấp như proof of membership.
- Với shared files, kiểm tra capability/signed URL và TTL/scope.
- Không lộ filesystem path/secret trong errors/logs.

**Path canonicalization bảo vệ ranh giới namespace. Authorization bảo vệ ranh giới quyền.**

## 24. Least privilege và isolation của filesystem

Một lỗi canonicalization nguy hiểm hơn nếu process chạy với quyền đọc/ghi nhiều thư mục. Vì vậy cần:

- Service account chỉ có quyền với những thư mục cần thiết.
- Upload/extraction directories tách khỏi source code, executable paths, configs và secrets.
- Thư mục tạm có ownership/permissions phù hợp, không chia sẻ tên dễ đoán giữa tenants.
- Không để user tạo symlink/hardlink tùy ý trong root nhạy cảm.
- Mount read-only khi có thể.
- Container/mount namespace, chroot hoặc sandbox có chính sách đúng và được kiểm thử nếu phù hợp.
- Resource limits cho bytes, file count, open descriptors và I/O.
- Dọn stale temporary files và hạn thời gian lưu trữ.

**Chroot/container không tự thay thế path validation hoặc authorization**: nếu process có quyền nội bộ quá rộng, nó vẫn có thể đọc file không dành cho người gọi trong vùng nhìn thấy.

### 24.1. Không chạy parser hoặc converter với quyền không cần thiết

File upload có thể được gửi cho image converter, PDF renderer, archive extractor hoặc document parser. Những thành phần này có thể dùng tài nguyên ngoài hoặc ghi temporary files. Hãy cô lập chúng với quyền file/network hạn chế và không truyền raw filenames như shell commands.

## 25. Những anti-pattern thường gặp

| Anti-pattern | Vì sao sai? | Phòng vệ phù hợp |
| --- | --- | --- |
| Ghép `root + "/" + userPath` | User có thể đổi cấu trúc path | Resource ID hoặc strict relative path |
| Chỉ chặn chuỗi `../` | Bỏ sót absolute, symlink, encoding, platform | Parser/path policy theo sink |
| Dùng `String.startsWith(root)` | Nhầm prefix ký tự với directory boundary | Path-component-aware comparison |
| Dùng `normalize` làm containment | Chỉ lexical, không xử lý symlink | Root-confined operations |
| Dùng `realpath` rồi mở lại tên gốc | TOCTOU | Handle-based open |
| Chỉ `O_NOFOLLOW` ở leaf | Parent vẫn có thể là symlink | Kiểm soát từng component hoặc openat2 |
| Tin `Path.is_relative_to` tự resolve | Lexical check không follow symlink | Resolve đúng policy, hiểu race |
| Cho user chọn absolute path | Mở toàn bộ filesystem namespace | Server-generated storage key |
| Dùng original filename để lưu | Traversal/overwrite/collision | Opaque storage name |
| `exists` rồi `open("wb")` | Check/use race | Atomic create và dirfd |
| Tự extract mọi archive entries | Zip Slip, symlink, bomb | Safe extraction pipeline |
| Đặt mọi tenant chung root và chỉ check root | Thiếu authz | Owner/tenant/action ACL |
| Tin `encodeURIComponent` đủ cho file path | URL encoder khác FS resolver | Đúng parser, rooted access |
| Coi regex filename là mọi bảo vệ | Không xử lý symlink/TOCTOU | Schema + handle policy |
| Dùng path string làm ACL | Rename/alias/case issues | Metadata identity + handles |
| Log raw path với secret | Lộ đường dẫn và data | Safe structured logs |
| Bỏ qua lỗi canonicalization | Fail-open | Reject, audit cấu hình |
| Coi Windows và POSIX giống nhau | Drive/UNC/reparse/ADS khác nhau | Platform-specific policy |

## 26. Kiểm thử: path semantics phải được xác minh với filesystem thật

Unit tests cho path strings hữu ích nhưng chưa đủ. Cần integration tests trên **filesystem/platform của production** để kiểm tra symlink, rename và file operations.

### 26.1. Unit tests Python cho relative path schema

Với `parse_relative_segments` ở mục 11:

```python
import pytest

@pytest.mark.parametrize("value, expected", [
    ("report.pdf", ["report.pdf"]),
    ("2026/report.pdf", ["2026", "report.pdf"]),
    ("team_a/Q4-2026.txt", ["team_a", "Q4-2026.txt"]),
])
def test_valid_relative_segments(value, expected):
    assert parse_relative_segments(value) == expected

@pytest.mark.parametrize("value", [
    "",
    "/etc/example",
    "../private.txt",
    "2026/../private.txt",
    "./report.pdf",
    "2026//report.pdf",
    "C:\\temp\\a.txt",
    "\\\\server\\share\\a.txt",
    "file.txt:stream",
    "a/b/../../c",
    "a\x00b",
    None,
    17,
])
def test_reject_invalid_relative_segments(value):
    with pytest.raises(ValueError):
        parse_relative_segments(value)
```

Bộ test này kiểm tra **hợp đồng path theo ứng dụng**, không tự chứng minh một file tương ứng được phép đọc. Đây là bước đầu trước khi root-confined open và authorization.

### 26.2. Unit test prefix confusion

```python
from pathlib import Path

def test_path_prefix_is_not_containment():
    root = Path("/srv/app/reports")
    sibling = Path("/srv/app/reports-private/file.txt")

    assert str(sibling).startswith(str(root))
    assert not sibling.is_relative_to(root)
```

Ví dụ này minh họa sự khác biệt giữa string prefix và path components; không tương tác filesystem thật.

### 26.3. Integration test symlink ra ngoài root

Trên POSIX, trong thư mục test có quyền:

1. Tạo temporary root riêng.
2. Tạo file canary bên ngoài root chứa nội dung giả.
3. Tạo symlink trong root trỏ tới canary.
4. Gọi file reader dùng root-confined open.
5. Xác nhận **từ chối symlink** và không đọc canary.
6. Dọn file/symlink tự tạo sau test.

```python
import os
import pytest

def test_reject_symlink_to_outside(tmp_path):
    root = tmp_path / "root"
    root.mkdir()

    outside = tmp_path / "outside.txt"
    outside.write_text("CANARY_ONLY")

    (root / "link.txt").symlink_to(outside)

    with pytest.raises(OSError):
        read_regular_file_beneath(str(root), "link.txt")
```

Test yêu cầu POSIX hỗ trợ flags và quyền tạo symlink; **không chạy nguyên trạng trên Windows**. Nếu code sản phẩm bọc lỗi thành một loại exception nghiệp vụ, test nên assert loại lỗi tương ứng.

### 26.4. Integration test parent symlink

```python
import pytest

def test_reject_symlink_parent(tmp_path):
    root = tmp_path / "root"
    root.mkdir()

    outside_dir = tmp_path / "private"
    outside_dir.mkdir()
    (outside_dir / "secret.txt").write_text("CANARY_ONLY")

    (root / "alias").symlink_to(outside_dir, target_is_directory=True)

    with pytest.raises(OSError):
        read_regular_file_beneath(str(root), "alias/secret.txt")
```

Ví dụ này kiểm tra **symlink ở parent component**, nơi việc chỉ bật `O_NOFOLLOW` cho leaf chưa đủ.

### 26.5. Positive test file thường

```python
def test_read_regular_file(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "note.txt").write_bytes(b"hello")

    assert read_regular_file_beneath(
        str(root),
        "note.txt",
    ) == b"hello"
```

**Positive tests rất cần thiết**: nếu mọi input đều bị từ chối do permission/configuration sai, negative tests “pass” không chứng minh cơ chế an toàn hoạt động đúng.

### 26.6. Race tests

Một integration harness có thể thay/rename một directory entry trong lúc service mở file. Mục tiêu là xác minh:
- Không có lần đọc nào lộ nội dung ngoài root.
- Nếu entry đổi trong lúc mở, thao tác bị từ chối hoặc mở object hợp lệ đã được giữ descriptor.
- Không treo, crash hoặc rò file descriptors.
- Không phụ thuộc vào việc “rất khó canh đúng timing” làm bằng chứng an toàn.

Race tests có thể không tái hiện được mọi interleaving. **Dùng primitive có đảm bảo từ OS và static review**, không dựa duy nhất vào một stress test không thấy lỗi.

## 27. Ma trận kiểm thử tổng hợp

| Input/tình huống | Ranh giới | Kỳ vọng |
| --- | --- | --- |
| `report.pdf` | Relative segment | Chấp nhận nếu resource có quyền |
| `2026/q4.pdf` | Nested path | Được phép khi policy hỗ trợ |
| `../private.txt` | Traversal | Từ chối |
| `a/../../b` | Traversal | Từ chối |
| Absolute POSIX path | Path schema | Từ chối |
| Windows drive-absolute `C:\...` | Cross-platform path policy | Từ chối nếu không cho Windows paths |
| Windows drive-relative `C:foo` | Path policy | Từ chối nếu không cho |
| UNC `\\server\share` | Path policy | Từ chối nếu không cho |
| Mixed slash và backslash | Separator policy | Không đổi nghĩa ngoài hợp đồng |
| URL `%2e%2e%2f` | URL decode → path | Từ chối sau decode |
| Double-encoded path | Multi-stage decode | Không bị decode lại ngoài contract |
| Path có `.`/`..` components | Lexical policy | Từ chối theo schema |
| Path sibling có prefix tương tự root | Containment | Từ chối |
| Leaf symlink ra ngoài | FS resolution | Từ chối theo symlink policy |
| Parent symlink ra ngoài | FS resolution | Từ chối |
| Symlink nội bộ | FS policy | Từ chối nếu policy cấm symlinks |
| Hard link tới file khác | Filesystem identity | Không coi tên path là owner |
| Bind mount bên dưới root | Mount policy | Kiểm soát nếu không cho crossing |
| File đổi tên khi request đang xử lý | TOCTOU | Operate trên handle hoặc từ chối |
| Target chưa tồn tại | File creation | Atomic create trong root |
| Upload filename chứa separator | Storage naming | Không dùng làm storage key |
| Upload trùng tên | Overwrite | Không ghi đè ngoài policy |
| File không phải regular | Type validation | Từ chối |
| File lớn bất thường | Resource limit | Từ chối/stream theo budget |
| ZIP entry có `../` | Archive extraction | Từ chối |
| Archive tạo symlink trước file | Extraction ordering | Không cho escape |
| TAR hardlink hoặc special entry | Archive policy | Từ chối nếu không cần |
| Archive decompression bomb | Quota | Từ chối |
| User A tải file user B | Authorization | Từ chối |
| ID hợp lệ, file thiếu ACL | Authorization | Từ chối |
| Filename có CRLF | Download header | Serializer không cho header injection |
| File contents đưa vào HTML | Output sink | HTML encoding riêng |
| Path ghi vào log | Logging | Không lộ secret/PII/raw controls |
| Windows reserved name/ADS | Win32/NTFS | Từ chối theo contract |
| Case/Unicode collision | File identity | Không overwrite ngoài policy |
| Process thiếu quyền OS | Defense in depth | OS từ chối thao tác ngoài phạm vi |
| Nâng OS/FS/runtime | Regression | Chạy lại tests platform |

**Không nên chỉ test chuỗi `../`.** Những trường hợp quan trọng nhất trong thực tế thường liên quan **file system indirection, race, khác biệt OS và quyền truy cập**.

## 28. Tình huống vận dụng: dịch vụ lưu và tải tài liệu nhiều tenant

Một nền tảng quản lý tài liệu có các chức năng:
- Nhân viên tải file lên một workspace.
- Người quản lý tải lại PDF và bảng tính.
- Hệ thống sinh thumbnail và báo cáo.
- Tài liệu được chia sẻ có thời hạn.

### 28.1. Thiết kế ban đầu có rủi ro

```python
from pathlib import Path

BASE = Path("/srv/app/files")

def save_uploaded_file(tenant_id, uploaded):
    target = BASE / tenant_id / uploaded.filename
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(uploaded.read())

def download_file(tenant_id, name):
    return (BASE / tenant_id / name).read_bytes()
```

Các vấn đề:
1. `tenant_id` có thể bị client tự chọn.
2. `uploaded.filename` chứa path syntax và có thể overwrite.
3. `mkdir`/`write_bytes`/`read_bytes` không có root-confined policy.
4. Symlink/rename có thể dẫn tới object ngoài dự kiến.
5. Không có content type, byte/pixel/page limits.
6. Không có subject/action/resource authorization.
7. Không có audit/retention/signed link policy.
8. Mọi file dùng chung một process credential có thể truy cập quá rộng.
9. Một converter hoặc ZIP extractor có thể tạo path khác trong cùng folder.
10. Download name có thể bị dùng làm HTTP header thô.

### 28.2. Thiết kế đề xuất

**Upload flow:**

```text
POST /workspaces/{workspaceId}/files
    -> Authenticate
    -> Authorize upload vào workspaceId
    -> Limit bytes + validate file type
    -> Generate opaque storage key (server-owned)
    -> Root-confined create-only write
    -> Persist file_id, owner, tenant, metadata
    -> Return file_id
```

**Download flow:**

```text
GET /files/{fileId}/download
    -> Authenticate
    -> Lookup fileId in metadata
    -> Authorize read for subject/tenant/action
    -> Open storage key through protected storage API
    -> Check file type/size
    -> Stream via framework response API
    -> Set safe Content-Disposition name
```

**Background processing:**

```text
file_id
    -> worker obtains authorized job metadata
    -> opens source through storage API
    -> converter runs with minimal OS/network permissions
    -> writes derivative under server-generated name
    -> records ownership and limits
    -> no raw path/filename from user in command shell
```

### 28.3. Vì sao không dùng “đã canonicalize tên” làm bằng chứng an toàn?

Tên hiển thị `report.pdf` có thể hoàn toàn hợp lệ nhưng vẫn là file của tenant khác. Một file nằm dưới root đúng có thể là symlink được thay trước khi open. Một object được tạo trong root đúng có thể là file executable mà một service khác vô tình nạp. Phải kết hợp **resource authorization, root-confined operations, content validation và deployment isolation**.

### 28.4. Bộ test tối thiểu cho tình huống

- Upload/download bình thường thành công với đúng file ID.
- Path traversal ở filename, upload path hoặc archive entry bị từ chối.
- Absolute path, Windows path, UNC và mixed separators không vượt contract.
- Symlink leaf và parent không đưa tới canary bên ngoài root.
- File cùng tên ở hai tenants không bị ghi đè.
- User A không tải được file của B bằng cách đoán ID.
- File quá lớn/special file không được đưa qua normal download flow.
- Concurrent rename/symlink tests không lộ file ngoài root.
- File được tải có đúng Content-Disposition; tên file không tạo CRLF headers.
- Converter/thumbnail jobs không được cấp quyền sửa code/config/secrets.
- Các thao tác log không tiết lộ raw filesystem path hoặc nội dung riêng.
- Khi thay OS/FS/storage provider, integration tests được chạy lại.

## 29. Những hiểu lầm thường gặp

**“Dùng `normalize` là đã chặn traversal.”** Không đúng: normalize lexical không nhất thiết xử lý symlink, filesystem permissions hoặc TOCTOU.

**“Chỉ cần cấm `../`.”** Không đủ khi input có absolute paths, encoding nhiều tầng, Windows separators, symlinks hoặc archive entries.

**“Dùng string `startsWith(root)` là kiểm tra trong thư mục.”** Không đúng, sibling path có prefix tương tự vẫn match.

**“Dùng `resolve()` rồi `open()` là không thể race.”** Không đúng nếu directory entries có thể bị attacker sửa giữa check và use.

**“`O_NOFOLLOW` ở file cuối sẽ chặn mọi symlink.”** Không đúng nếu parent path vẫn được follow ngoài chính sách.

**“File dưới root thì mọi user đều được phép tải.”** Không đúng: quyền theo owner/tenant/action phải được kiểm tra độc lập.

**“Tên upload hợp lệ nên là storage key tốt.”** Không hẳn: còn collision, overwrite, Unicode/case và dữ liệu user-controlled.

**“URL đã percent-encode nên là filesystem path an toàn.”** Không đúng: URL encoding và filesystem resolution là hai ngữ pháp khác nhau.

**“ZIP library đã giải nén được thì không có Zip Slip.”** Không đúng: cần xét entry names, symlink/hardlink, overwrite và quota cụ thể.

**“Filesystem sandbox đủ để không cần kiểm tra quyền dữ liệu.”** Không đúng: tenant isolation và authorization vẫn là ranh giới nghiệp vụ.

**“Một file ID đúng regex chứng minh file thuộc user.”** Không đúng: cú pháp ID không là authorization.

## 30. Checklist code review: Path canonicalization

Khi review một API hoặc job xử lý file/path:

1. **Source:** HTTP query, JSON, upload filename, DB, queue, archive member hay config?
2. **Hợp đồng:** user nhập file ID, một filename segment hay relative path nhiều cấp?
3. **Root:** do server quản lý, được mở/khóa quyền bởi OS, hay user có thể thay?
4. **Decode:** query/URL/JSON encoding đã được xử lý theo hợp đồng, không double-decode?
5. **Path grammar:** POSIX hay Windows; absolute, drive-relative, UNC và mixed separators xử lý ra sao?
6. **Schema:** có từ chối empty segment, `.`, `..` và ký tự ngoài nhu cầu?
7. **Normalize:** có nhầm lexical normalization với realpath?
8. **Containment:** có dùng path components, không dùng string prefix?
9. **Symlink policy:** cho/cấm symlink ở leaf và parent? Có junction/reparse points trên Windows?
10. **TOCTOU:** validation và open có dựa trên cùng directory/file handles không?
11. **Root confinement:** có openat2, directory fd walk hoặc API root-confined được kiểm chứng không?
12. **Hard links/mounts:** policy có cần không vượt filesystem hoặc không dùng hardlinks không?
13. **File creation:** có server-generated name, exclusive create, permission mode và overwrite policy?
14. **File delete/move:** có handle-based operation và authz theo action không?
15. **Upload:** original filename có chỉ là metadata, không làm storage key không?
16. **Archive:** entry names, symlink/hardlink/special file, expanded bytes và concurrency được kiểm tra?
17. **Authorization:** principal/tenant/owner/action/resource được đối chiếu với metadata đáng tin?
18. **File type:** regular file hay device/FIFO/socket? Có checks phù hợp không?
19. **Quotas:** bytes, file count, read/write time, descriptor count và job queue?
20. **Content validation:** file parser/converter có chính sách media type và isolation?
21. **Output:** HTTP download header, URL, HTML, SQL, shell và logs có encoding/builder đúng sink?
22. **Permissions:** service account có chỉ quyền tối thiểu và upload folder tách secrets/code?
23. **Errors:** path resolution failures có bị bỏ qua để fallback sang unsafe open không?
24. **Tests:** unit schema, symlink parent/leaf, race harness và integration trên OS/FS thật?
25. **Deployment:** thay runtime/Windows/Linux/mount/storage có kiểm thử lại không?

**Một câu trả lời code review tốt không chỉ là “đã gọi `realpath`”.** Cần biết **object nào được mở, root nào được bảo vệ, ai có thể đổi directory entries, và user nào được phép thao tác với object đó**.

## 31. Câu hỏi tự đánh giá

1. Lexical normalization khác canonical path resolution ở điểm nào?
2. Vì sao `/srv/app/reports-private` có thể vượt kiểm tra string `startsWith("/srv/app/reports")`?
3. `os.path.commonpath` khác `commonprefix` thế nào?
4. Tại sao `Path.is_relative_to` riêng lẻ không giải quyết symlink?
5. Vì sao `realpath` rồi `open` có thể bị TOCTOU nếu attacker sửa directory?
6. Cấm `..` có bảo vệ khỏi symlink ở leaf hoặc parent không?
7. `O_NOFOLLOW` chỉ đặt ở leaf có đủ chống symlink parent không?
8. Tại sao directory file descriptor giúp giảm lookup race?
9. `RESOLVE_BENEATH`, `RESOLVE_NO_SYMLINKS` và `RESOLVE_NO_XDEV` giải quyết những chính sách khác nhau nào?
10. Vì sao hardlink và bind mount làm policy “path nằm dưới root” chưa nói hết về dữ liệu?
11. `Path.resolve(strict=False)` có đủ bảo vệ file chưa tồn tại không?
12. Dạng `C:foo` trên Windows khác `C:\foo` ra sao?
13. UNC, reparse points và NTFS ADS liên quan gì tới path policy?
14. Vì sao URL percent-decoding phải được phân biệt với filesystem canonicalization?
15. Tại sao không nên decode percent sequences vô hạn?
16. Original upload filename nên được dùng làm storage path hay metadata?
17. Vì sao atomic create có giá trị hơn `exists` rồi `open("wb")`?
18. Zip Slip có thể xuất hiện ở bước nào khi giải nén archive?
19. Vì sao entry symlink trong archive có thể ảnh hưởng entry được extract sau nó?
20. Một file nằm trong root đúng có mặc nhiên thuộc quyền user A không?
21. Với ứng dụng nhiều tenant, vì sao resource ID → metadata/ACL → storage key tốt hơn nhận raw path?
22. Một filename được filesystem chấp nhận có thể vẫn nguy hiểm khi đi vào Content-Disposition như thế nào?
23. Tại sao file upload cần byte/expanded size quotas và isolated parser?
24. Tại sao chỉ pass unit tests `../` không chứng minh chống TOCTOU?
25. Khi đổi filesystem/provider, những behavior nào cần regression tests?

## 32. Tổng kết

**Path canonicalization** giúp ứng dụng hiểu **một path có nghĩa gì sau khi được phân giải**, nhưng không tự biến dữ liệu người dùng thành quyền truy cập filesystem. Phải phân biệt **lexical normalization**, **filesystem resolution**, **containment** và **authorization**.

Để ngăn path traversal, ưu tiên **resource ID và storage key do server kiểm soát** thay vì cho client chọn path. Nếu buộc phải hỗ trợ relative paths, thiết kế schema nghiêm, giải mã đúng ranh giới, kiểm tra path components thay vì string prefix, và áp policy symlink/reparse points theo OS. Khi có actor có thể sửa directory entries đồng thời, **canonicalize rồi mở bằng tên có nguy cơ TOCTOU**; cần dùng **directory-handle/root-confined operations** và giữ file handle đã mở. Cùng với đó là **least privilege, upload/download authorization, archive limits, content validation và logging an toàn**.

Không thể copy một thuật toán `normalize` cho mọi POSIX, Windows, URL và archive format. Kiểm thử phải diễn ra trên **filesystem và API thực tế**, gồm các trường hợp symlink parent/leaf, race, absolute paths, encoded paths, cross-tenant access và upload/extraction.

Câu hỏi cốt lõi khi review: **“Đường dẫn mà ta đã kiểm tra có thực sự dẫn đến *cùng đối tượng* khi thao tác hay không, đối tượng ấy có còn nằm trong *phạm vi root* mà OS cưỡng chế, và người gọi có *quyền* với nó hay không?”**

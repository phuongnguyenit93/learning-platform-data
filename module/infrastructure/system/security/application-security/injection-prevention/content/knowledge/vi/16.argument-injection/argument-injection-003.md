# Filename thành option: Khi tên tệp bị chương trình hiểu là tham số điều khiển

## 1. Vấn đề cốt lõi

**Argument injection** xảy ra khi dữ liệu không tin cậy được đưa vào danh sách đối số của một chương trình nhưng lại bị **chương trình đích diễn giải thành option, chế độ chạy hoặc chỉ thị**, thay vì dữ liệu thông thường. Một trường hợp kinh điển là **filename bắt đầu bằng dấu gạch ngang (`-`)**: tiện ích dòng lệnh có thể hiểu tên tệp thành một option.

Xét ứng dụng cần tìm văn bản trong tệp có tên `-notes.txt`. Nếu gọi chương trình tìm kiếm như sau:

```text
grep -F needle -notes.txt
```

trên nhiều tiện ích POSIX, chuỗi `-notes.txt` nằm ở vị trí operand nhưng bắt đầu bằng `-` nên có thể bị parser option xử lý như **một nhóm option không hợp lệ** hoặc **option có nghĩa khác**. Tệp có thật hay không không giải quyết được sự nhập nhằng đó.

Điểm đặc biệt: lỗi này **không cần shell injection**. Ngay cả khi ứng dụng gọi:

```python
import subprocess

subprocess.run(
    ["/usr/bin/grep", "-F", "needle", filename],
    shell=False,
)
```

thì `filename` vẫn có thể bị **chính `grep`** coi là một option nếu nó bắt đầu bằng dấu `-`. `shell=False` đảm bảo shell không phân tích ký tự điều khiển lệnh theo cách thông thường, **không đảm bảo chương trình đích hiểu mọi đối số là dữ liệu**.

Khi chương trình hỗ trợ quy ước option terminator `--`, có thể dùng:

```python
subprocess.run(
    ["/usr/bin/grep", "-F", "-e", "needle", "--", filename],
    shell=False,
    check=False,
)
```

Ở đây `--` kết thúc phần option của `grep`; `filename` được đặt ở phần operand. Ngoài ra, `-e` gắn nghĩa **pattern** cho đối số `needle`. Tuy nhiên `--` không phải bảo đảm phổ quát cho mọi CLI, và một filename đúng bằng `-` có thể vẫn mang nghĩa **standard input** với một số công cụ.

Bài thuộc chương **Argument injection** trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module học các lỗ hổng khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi trong SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng các biện pháp tham số hóa, output encoding, kiểm thử và phòng vệ đúng ngữ cảnh. Trong bài này, **sink cụ thể** là *bộ phân tích command-line arguments của chương trình con*; tên tệp chỉ là dữ liệu khi ta đảm bảo chương trình tiếp nhận nó theo vai trò dữ liệu.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt **shell command injection**, **argument/option injection** và **path traversal**.
2. Giải thích lý do một filename bắt đầu bằng `-` có thể bị hiểu là option dù đã gọi API argument list.
3. Áp dụng `--`, option nhận giá trị tường minh, cách biểu diễn đường dẫn không nhập nhằng và allowlist theo tài liệu của **CLI cụ thể**.
4. Hiểu các trường hợp `--` không được hỗ trợ hoặc không đủ, gồm filename `-`, Windows, response-file và bộ thông dịch thứ hai.
5. Kiểm tra tên tệp, file path, quyền đọc/ghi, symlink, giới hạn tài nguyên và tính toàn vẹn của executable.
6. Viết unit/integration test với những tên tệp vô hại nhưng dễ bị parser hiểu thành option.

## 2. Tách hai tầng phân tích: shell và chương trình đích

Hệ thống có thể có **hai bộ phân tích cú pháp độc lập**:

- **Shell parser**: nếu chạy `sh -c`, `bash -c`, `cmd /c` hoặc một API có `shell=True`, shell có thể hiểu `;`, pipe, redirect, substitution, dấu nháy và nhiều ký tự điều khiển khác.
- **CLI option parser**: sau khi tiến trình được tạo, chương trình đích có thể xử lý các đối số bắt đầu bằng `-`, `--` hoặc, với một số tiện ích Windows, `/` làm option.

Ví dụ minh họa:

```mermaid
flowchart TD
    A["Client chọn file: -notes.txt"] --> B["Ứng dụng tạo tiến trình"]
    B --> C{"Có gọi shell không?"}
    C -->|"Có"| D["Shell phân tích command string"]
    C -->|"Không"| E["OS/API truyền argv"]
    D --> F["Chương trình con nhận các đối số"]
    E --> F
    F --> G{"CLI parser hiểu tên file là gì?"}
    G -->|"Option"| H["Thay đổi hành vi, lỗi hoặc thao tác ngoài ý định"]
    G -->|"Operand đúng nghĩa"| I["Mở tệp theo chính sách ứng dụng"]
    J["Dấu -- / cách biểu diễn path / API phù hợp"] --> G
```

**Argument list không biến mất khi có CLI parser.** Khi gọi `subprocess.run(["/usr/bin/grep", ..., filename], shell=False)`, thông thường shell không xử lý chuỗi trong `filename`. Nhưng sau đó `grep` vẫn có thể phân loại đối số như `-n`, `--help` hoặc một giá trị đặc biệt.

### 2.1. Ví dụ các loại đối số

| Đối số | Cách một số CLI có thể hiểu | Điều cần chú ý |
| --- | --- | --- |
| `report.txt` | Operand/tên file | Vẫn cần quyền truy cập |
| `-notes.txt` | Một chuỗi option ngắn | Có thể không được coi là filename |
| `--help` | Option trợ giúp | Có thể thay đổi luồng xử lý |
| `-o` | Option yêu cầu giá trị | Có thể làm chương trình dùng đối số kế tiếp làm giá trị option |
| `--output=...` | Option dài có giá trị | Có thể thay đổi đích ghi nếu chương trình hỗ trợ |
| `-` | Thường là stdin/stdout trong một số công cụ | `--` có thể không biến nó thành file literal |
| `./-notes.txt` | Đường dẫn bắt đầu bằng `.` | Với parser chỉ nhận option khi argv bắt đầu `-`, thường được xem là operand |
| `/srv/reports/-notes.txt` | Đường dẫn tuyệt đối POSIX | Bắt đầu bằng `/`, không phải `-`; còn phải xét quyền và symlink |

Bảng chỉ minh họa các quy tắc phổ biến trên POSIX. **Không phải mọi chương trình đều chấp nhận `--`, hoặc diễn giải `-` và dấu `/` giống nhau.** Phải kiểm tra tài liệu và hành vi của chương trình trong phiên bản thực tế.

## 3. Một tên tệp bình thường có thể trở thành option như thế nào?

Giả sử API cho phép người dùng chọn tên một báo cáo đã tải lên. Một tệp được đặt tên `--help` có thể tồn tại hợp lệ trong hệ thống tệp POSIX. Nhưng lời gọi:

```python
# Ví dụ sai về ranh giới đối số:
subprocess.run(
    ["/usr/bin/grep", "-F", "invoice", "--help"],
    shell=False,
)
```

không đảm bảo `grep` sẽ mở tệp có tên `--help`. Nhiều công cụ hiểu đối số ấy là yêu cầu hiển thị trợ giúp. Ở ví dụ này, tác động chủ yếu là **thay đổi hành vi**; trong một công cụ khác, một option có thể ảnh hưởng đến đầu ra, đường ghi, cấu hình hoặc các thao tác nhạy cảm hơn.

Với quy ước được `grep` hỗ trợ:

```python
subprocess.run(
    ["/usr/bin/grep", "-F", "-e", "invoice", "--", "--help"],
    cwd="/srv/reports",
    shell=False,
    check=False,
)
```

`--` làm rõ rằng `--help` sau đó là một **file operand**. Ví dụ giả định thư mục làm việc được server kiểm soát, tệp tồn tại và đã được kiểm tra quyền; bản thân `cwd` không thay thế authorization.

### 3.1. Vì sao cách phòng này khác shell quoting?

Giả sử ta gọi:

```python
subprocess.run(
    ["/usr/bin/grep", "-F", "invoice", "'--help'"],
    shell=False,
)
```

Dấu nháy đơn tự thêm vào đối số có thể trở thành **ký tự literal trong filename**, không có ý nghĩa shell quoting khi không qua shell. Công cụ sẽ tìm một tên khác hoặc lỗi, chứ không có bằng chứng rằng dấu nháy làm an toàn option parser.

Đừng dùng `shlex.quote` để “escape” đối số rồi đưa kết quả vào argument list. `shlex.quote` nhằm hỗ trợ một số ngữ cảnh POSIX shell khi bắt buộc tạo chuỗi shell; nó **không thay thế** `--` hoặc kiểm tra semantics của CLI.

### 3.2. Phân biệt loại option

Nhiều parser phân loại:

- **Short option:** `-n`, `-v`; một số hỗ trợ ghép thành nhóm.
- **Long option:** `--help`, `--verbose`.
- **Option có giá trị:** ví dụ `-o output.txt` hoặc `--output=output.txt` nếu công cụ hỗ trợ.
- **Operand:** file, pattern, URL hoặc tên tài nguyên mà ứng dụng muốn xử lý.
- **Option terminator:** `--`, ở nhiều tiện ích đánh dấu không phân tích thêm option trong các đối số sau.

Một tên tệp đặt nhầm vào vùng option có thể tạo **lỗi vận hành**, làm thay đổi tác vụ, hoặc gây hệ quả nghiêm trọng nếu tool có quyền ghi/đọc/nhập cấu hình. Vì vậy không thể phân loại tất cả argument injection chỉ là “chương trình báo sai option”.

## 4. Bối cảnh thực tế tên tệp đến từ đâu?

Tên tệp không tin cậy có thể đi qua nhiều lớp trước khi tới CLI:

1. **Upload:** tên gốc của tệp trong form multipart hoặc metadata upload.
2. **Kho object:** key hoặc display name được lưu kèm tệp.
3. **Cơ sở dữ liệu:** tên báo cáo, tên attachment, cấu hình người dùng.
4. **Giải nén archive:** tên thành viên của ZIP/TAR do nguồn ngoài cung cấp.
5. **Webhook hoặc API đối tác:** tên file hoặc path được gửi qua JSON.
6. **Thư mục dùng chung:** tài khoản hoặc tiến trình khác có khả năng tạo tệp.
7. **Tác vụ nền:** job lấy lại tên từ queue/db sau khi request ban đầu đã kết thúc.

Một lỗi phổ biến là ứng dụng **lưu tên an toàn bằng SQL parameterization**, rồi nhiều giờ sau truyền tên đó vào một chương trình con không có quy tắc phân biệt operand/option. Lỗi ở lần sử dụng sau gọi là **second-order argument injection**. Dữ liệu đã nằm trong database không tự trở nên đáng tin cậy cho CLI.

Đặc biệt, một hệ thống cho upload tệp có thể lưu tệp với **tên nội bộ ngẫu nhiên**, đồng thời giữ tên gốc chỉ để hiển thị. Cách tách này giúp giảm khả năng tên do người dùng chọn đi thẳng đến filesystem/CLI, nhưng vẫn phải bảo vệ tên khi hiển thị HTML, log hoặc xuất file.

## 5. Biện pháp 1: dùng `--` đúng vị trí khi CLI hỗ trợ

Nhiều tiện ích Unix/POSIX và GNU hỗ trợ `--` để kết thúc phần options.

### 5.1. Đặt ranh giới giữa option cố định và file operand

```python
from subprocess import run

argv = [
    "/usr/bin/grep",
    "-F",
    "-n",
    "-e",
    "invoice",
    "--",
    "-notes.txt",
]
run(argv, cwd="/srv/reports", shell=False, check=False)
```

Trong ví dụ:

- `/usr/bin/grep` là executable cố định.
- `-F` yêu cầu tìm chuỗi literal.
- `-n` yêu cầu thêm số dòng.
- `-e` nói rõ đối số kế tiếp là **search pattern**, kể cả khi nó có hình dạng option.
- `--` đánh dấu các đối số sau đó là **file operands**.
- `-notes.txt` được đưa dưới dạng một string đối số, không phải fragment của command string.

Cần xác minh tool có thật sự hỗ trợ `--`; không sao chép giả định này sang mọi chương trình. Khi tool có nhiều nhóm tham số hoặc subcommand, phải xét **parser nào** nhận `--` và nó có áp dụng tại vị trí đã đặt không.

### 5.2. `--` không làm file `-` thành tệp literal ở mọi CLI

Trong nhiều công cụ Unix, operand `-` có ý nghĩa đặc biệt: **đọc từ stdin** hoặc **ghi ra stdout**. Ví dụ một công cụ có thể xử lý `-` như stdin ngay cả khi nó xuất hiện sau `--`. Tên tệp literal `-` cần biểu diễn bằng một đường dẫn như `./-` hoặc một đường dẫn tuyệt đối đã được phép, nếu ngữ nghĩa công cụ hỗ trợ.

```text
Tên tệp trên đĩa: -
Đối số có thể mang nghĩa stdin: -
Biểu diễn như đường dẫn trong thư mục hiện tại: ./-
```

Điểm quan trọng là **ngôn ngữ operand** cũng có thể có ký hiệu đặc biệt, không chỉ vùng option.

### 5.3. `--` không thể sửa script interpreter ở tầng kế tiếp

Ví dụ:

```python
# VẪN CÓ RỦI RO nếu raw_script không tin cậy.
subprocess.run(
    ["/bin/sh", "-c", raw_script, "--"],
    shell=False,
)
```

Dù API ngoài không gọi shell để phân tích một command string, **chính executable `/bin/sh`** được chọn và option `-c` yêu cầu nó diễn giải `raw_script` như mã lệnh. Một `--` ở cuối không biến script source thành dữ liệu an toàn.

Để bảo vệ đúng, cần biết **chương trình đích có tự gọi trình thông dịch khác không**, và từng đối số của nó được parse theo ngữ pháp nào.

## 6. Biện pháp 2: biểu diễn file bằng đường dẫn không bắt đầu bằng `-`

Nếu chương trình không có `--` nhưng quy tắc option parser phân biệt theo ký tự đầu, có thể biểu diễn một tệp tương đối bằng:

```text
Tên trong thư mục hiện tại: -notes.txt
Đường dẫn tương đối:        ./-notes.txt
```

Nhiều CLI POSIX sẽ thấy `./-notes.txt` bắt đầu bằng `.`, không phải `-`, và coi nó là operand. Tương tự, một đường dẫn tuyệt đối POSIX do server xác định như `/srv/reports/-notes.txt` không bắt đầu bằng dấu gạch ngang.

**Điều kiện và giới hạn:**

- Công cụ phải thực sự nhận **file path**, không xử lý đối số theo một ngôn ngữ khác.
- `cwd` phải là thư mục đã biết, được kiểm soát; không thể chỉ thêm `./` vào một path bất kỳ và cho rằng an toàn.
- Đường dẫn tuyệt đối chỉ tránh sự nhập nhằng **bắt đầu bằng `-`** ở POSIX; không phải xác minh quyền hoặc chống symlink/TOCTOU.
- Trên Windows, một số tiện ích xem `/` là tiền tố option; không mang nguyên mẹo POSIX sang Windows mà không kiểm tra.
- Với file name đúng là `-`, `./-` cũng có thể tránh quy ước stdin, nếu CLI thực sự mở đường dẫn này.
- Nếu công cụ phân tích các ký tự đặc biệt **bên trong** operand, mẹo đổi cách biểu diễn path có thể không đủ.

Không có quy tắc “mọi filename đều có thể sửa bằng cách gắn `./`”. Cách an toàn phụ thuộc **giao diện được chương trình hỗ trợ**.

## 7. Biện pháp 3: tách filename hiển thị khỏi tên lưu trữ nội bộ

Một hệ thống upload nên xem tên gốc là **metadata không tin cậy**. Thay vì lưu tệp với tên người dùng khai báo rồi truyền trực tiếp tên đó cho CLI, có thể:

```text
Tên gốc người dùng gửi:
  --help

ID do server sinh:
  f_8d3a7f0c...

Tên lưu trữ:
  /srv/app/uploads/f_8d3a7f0c.bin

Tên hiển thị:
  --help
```

Bằng cách đó, file path mà các công cụ dùng được **server quyết định**. Mô hình dữ liệu có thể lưu `originalFilename`, `storageKey`, `ownerId` và các thuộc tính kiểm soát quyền riêng.

Để tránh biến tên hiển thị thành lệnh hoặc XSS tại nơi khác:
- Dùng HTML output encoding/DOM text API khi hiển thị `originalFilename`.
- Không ghi log raw filename không giới hạn nếu có thể chứa newline/control characters.
- Không sử dụng tên hiển thị làm đường dẫn tệp mà không qua ánh xạ và kiểm tra quyền.
- Không cho user chọn đường dẫn lưu trữ nội bộ hoặc thay đổi `storageKey` đã được cấp.
- Không cho các hệ thống bên ngoài dựa vào format của tên lưu trữ nếu đó là chi tiết triển khai.

Đây là biện pháp giảm bề mặt rủi ro mạnh, nhưng **không loại bỏ mọi argument injection** nếu một đường gọi khác lại sử dụng tên gốc hoặc công cụ nhận các options tùy ý.

## 8. Biện pháp 4: dùng API thư viện thay cho chương trình dòng lệnh

Nếu chức năng chỉ cần đọc file, tính hash, chuyển đổi dữ liệu đơn giản hoặc tìm chuỗi, nên xem xét **API trong tiến trình**. Khi không có CLI parser, không còn khả năng filename bị CLI hiểu thành option ở đường đi đó.

Ví dụ Python tính SHA-256 bằng thư viện chuẩn:

```python
from hashlib import sha256
from pathlib import Path

def hash_authorized_file(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as source:
        while chunk := source.read(64 * 1024):
            digest.update(chunk)
    return digest.hexdigest()
```

**Giả định:** `path` đã được server ánh xạ từ tài nguyên được phép và kiểm tra filesystem security. Hàm không xác thực chủ sở hữu, không hạn kích thước/file time và không giải quyết symlink race tự động. Nhưng nó không đưa tên file vào một argument parser bên ngoài.

Nếu cần chương trình con vì hiệu năng hoặc tính năng đặc thù, dùng **executable cố định + argument list + semantics operand được xác minh**, thay vì quay lại ghép chuỗi shell.

## 9. Python: xây lời gọi kiểm soát tên tệp

Giả sử chức năng tìm từ khóa literal trong báo cáo văn bản thuộc quyền người dùng. Server nhận **report ID**, không nhận đường dẫn tùy ý. Ứng dụng tra metadata từ repository và lấy `Path` đã được kiểm tra quyền.

### 9.1. Định nghĩa builder chỉ chấp nhận path đã duyệt

```python
from dataclasses import dataclass
from pathlib import Path
import subprocess

@dataclass(frozen=True)
class AuthorizedReport:
    report_id: str
    path: Path


def build_grep_args(report: AuthorizedReport, needle: str) -> list[str]:
    if type(needle) is not str or not (1 <= len(needle) <= 100):
        raise ValueError("Invalid search term")

    # Giả định report.path được repository cấp sau kiểm tra quyền.
    # Không nhận AuthorizedReport được tự tạo trực tiếp từ HTTP JSON.
    return [
        "/usr/bin/grep",
        "-F",
        "-n",
        "-e",
        needle,
        "--",
        str(report.path),
    ]


def search_in_report(report: AuthorizedReport, needle: str) -> list[str]:
    args = build_grep_args(report, needle)
    completed = subprocess.run(
        args,
        shell=False,
        capture_output=True,
        text=True,
        timeout=3,
        check=False,
    )
    if completed.returncode == 1:
        return []  # Theo quy tắc exit code của grep: không có dòng khớp.
    if completed.returncode != 0:
        raise RuntimeError("Search process failed")
    return completed.stdout.splitlines()
```

Cách này có các lớp rõ ràng:

1. **Không nối command string:** các phần được truyền là đối số riêng biệt.
2. **Binary cố định:** `/usr/bin/grep` không đến từ client.
3. **Option cố định:** `-F`, `-n`, `-e` do server chọn.
4. **Pattern là dữ liệu:** `-e` nói rõ đối số sau là pattern, `-F` yêu cầu literal matching.
5. **Filename là operand:** `--` được `grep` hỗ trợ để kết thúc phần options.
6. **Nguồn filename được kiểm soát:** `report.path` là kết quả tra cứu tài nguyên đã cấp quyền.
7. **Timeout và exit code:** ứng dụng xử lý không tìm thấy khác với lỗi tiến trình.

**Các giới hạn cần bổ sung trong production:** `capture_output` tích lũy dữ liệu trong bộ nhớ; cần hạn kích thước file/output, tài nguyên, thời gian, concurrency và streaming khi cần. `AuthorizedReport` là kiểu minh họa, không phải chứng chỉ không thể giả mạo; caller phải lấy nó từ một dịch vụ/repository đã xác thực và không cho handler tự khởi tạo từ path do user gửi.

### 9.2. Không gọi `str(filename)` khi chưa kiểm tra cách CLI nhận operand

Một đối tượng `Path` có thể trỏ tới tên `--help`, chứa ký tự xuống dòng hoặc đường dẫn tới file khác tenant. `str(path)` chỉ đổi đối tượng Python thành chuỗi; nó **không tạo an toàn về cú pháp CLI hoặc quyền**.

```python
# SAI: biến path thành string không kiểm soát parser option.
subprocess.run(
    ["/usr/bin/grep", "-F", needle, str(request_path)],
    shell=False,
)
```

Hãy kiểm tra **chỗ đặt `--`, cách công cụ đọc filename và nguồn `request_path`**. Đừng tự thêm dấu nháy shell quanh path vì argument list không cần shell quoting.

### 9.3. Nếu file nằm ngay thư mục làm việc?

Một ví dụ chỉ để minh họa option terminator với filename tương đối:

```python
subprocess.run(
    ["/usr/bin/grep", "-F", "-e", "needle", "--", "--help"],
    cwd="/srv/reports",
    shell=False,
    check=False,
)
```

Ở đây `--help` là tên file có thể tồn tại trong `/srv/reports`. **Bảo mật thư mục `cwd` và quyền với file vẫn là việc riêng**; không mở bất kỳ thư mục nào do client chọn chỉ để chạy ví dụ này.

## 10. Node.js: `execFile`/`spawn` vẫn cần chú ý option

### 10.1. Dùng `execFile` với đối số tách biệt

```javascript
import { execFile } from "node:child_process";

function searchReport(needle, approvedPath, callback) {
  if (typeof needle !== "string" || needle.length < 1 ||
      needle.length > 100) {
    throw new Error("Invalid search term");
  }

  execFile(
    "/usr/bin/grep",
    ["-F", "-n", "-e", needle, "--", approvedPath],
    { timeout: 3000, maxBuffer: 64 * 1024 },
    (error, stdout) => {
      if (error && error.code === 1) return callback(null, []);
      if (error) return callback(new Error("Search failed"));
      callback(null, stdout.split(/\r?\n/).filter(Boolean));
    }
  );
}
```

`execFile` tránh thực thi command string qua shell theo chế độ mặc định, còn `--`/`-e` giải quyết **ngữ nghĩa đối số của `grep`**. Không chỉ thay `exec` bằng `execFile` rồi giữ một input tự do ở vị trí option.

### 10.2. Dùng `spawn` khi cần streaming

```javascript
import { spawn } from "node:child_process";

const child = spawn(
  "/usr/bin/grep",
  ["-F", "-e", needle, "--", approvedPath],
  {
    shell: false,
    cwd: "/srv/app",
    windowsHide: true
  }
);

// Production cần xử lý error/close, stdout/stderr,
// timeout, output limit và hủy child process.
```

Nếu đổi thành `shell: true` hoặc cho client gửi toàn bộ array options, mô hình bảo vệ thay đổi đáng kể. Phải kiểm tra cả **quyền truy cập file**, **tính nguyên vẹn executable** và **ngân sách tài nguyên**.

## 11. Java, Go và .NET: cùng nguyên tắc, khác API

### 11.1. Java `ProcessBuilder`

```java
import java.util.List;

List<String> argv = List.of(
    "/usr/bin/grep",
    "-F",
    "-e",
    searchTerm,
    "--",
    authorizedFilePath
);

Process process = new ProcessBuilder(argv).start();
```

`ProcessBuilder` nhận danh sách đối số, nhưng nếu một phần tử là filename bắt đầu bằng `-` ở vị trí option, chương trình vẫn có thể hiểu sai. Ví dụ đưa `"--help"` làm filename mà **thiếu `"--"`** không được Java tự sửa.

Nếu ứng dụng chạy `new ProcessBuilder("/bin/sh", "-c", commandString)`, thì dù API nhận list, nó vẫn gọi shell để parse `commandString`. Trường hợp này cần được review như **shell injection**, không phải chỉ option injection.

### 11.2. Go `exec.CommandContext`

```go
package reports

import (
    "context"
    "os/exec"
    "time"
)

func Search(ctx context.Context, needle, path string) ([]byte, error) {
    ctx, cancel := context.WithTimeout(ctx, 3*time.Second)
    defer cancel()

    cmd := exec.CommandContext(
        ctx,
        "/usr/bin/grep",
        "-F",
        "-e",
        needle,
        "--",
        path,
    )
    return cmd.CombinedOutput()
}
```

Ví dụ nhấn mạnh cấu trúc `argv` và deadline. Trong môi trường thật, `CombinedOutput` giữ cả output trong RAM; cần hạn kích thước và phân biệt exit code `1` của grep (không tìm thấy) với lỗi cần báo. `path` phải do hệ thống tra từ tài nguyên có quyền, không nhận trực tiếp từ một string client khai.

### 11.3. .NET `ProcessStartInfo.ArgumentList`

```csharp
using System.Diagnostics;

var start = new ProcessStartInfo
{
    FileName = "/usr/bin/grep",
    UseShellExecute = false,
    RedirectStandardOutput = true,
    RedirectStandardError = true
};

start.ArgumentList.Add("-F");
start.ArgumentList.Add("-e");
start.ArgumentList.Add(needle);
start.ArgumentList.Add("--");
start.ArgumentList.Add(approvedPath);

using var process = Process.Start(start)
    ?? throw new InvalidOperationException("Cannot start process");
```

`ArgumentList` tránh tự quoting từng đối số, nhưng không bỏ qua parser option của executable. Đoạn minh họa chưa xử lý stdout/stderr, timeout, cancellation và output limit; một implementation thật phải quản lý các phần đó.

## 12. Khi `--` không được hỗ trợ hoặc có nhiều tầng parser

Không nên mặc định chỉ cần thêm `--` cho bất kỳ CLI nào. Một số công cụ:

- Không hỗ trợ option terminator.
- Có parser con theo subcommand, mỗi parser có quy tắc riêng.
- Dùng dấu `/` làm option trên Windows.
- Dùng `-` mang nghĩa stdin/stdout kể cả sau khi kết thúc options.
- Nhận một argument biểu diễn **script, expression, URI, response file** hoặc định dạng cấu hình thứ hai.
- Có option làm thay đổi cách diễn giải những argument tiếp theo.
- Cho chương trình con sử dụng một ngôn ngữ khác để diễn giải dữ liệu (chẳng hạn regex, shell hoặc remote command).

Trong những trường hợp này, thứ tự ưu tiên:

1. **Không dùng CLI** nếu có API/thư viện an toàn hơn cho cùng nghiệp vụ.
2. Tìm option/hình thức **khai báo operand tường minh** theo tài liệu của đúng chương trình/phiên bản.
3. Nếu có thể, đưa file qua **đường dẫn do server tạo không nhập nhằng**; không tự chọn `./` khi path chưa được xác minh.
4. Sử dụng **allowlist option và mã nghiệp vụ** thay vì nhận flags tự do.
5. Nếu CLI có nhiều tầng parsing, kiểm tra cả tầng phụ; không coi argument list bên ngoài là toàn bộ ranh giới bảo mật.
6. Nếu không thể ràng buộc semantics an toàn, **không mở tính năng cho input tự do**.

### 12.1. Biểu thức và response-file khác filename

Một chương trình có thể cho một operand bắt đầu bằng `@` mang nghĩa “đọc danh sách đối số từ file”, hoặc cho một operand chứa một biểu thức/script. Trong trường hợp đó, việc chặn filename bắt đầu `-` **không đủ**, và `--` chỉ có thể ảnh hưởng phần option parser.

Đây không phải quy tắc chung của mọi CLI. Phải xác định **ngữ pháp của chính công cụ đích**, rồi quyết định có cần chuyển đổi tên, dùng một API riêng, hoặc giới hạn đầu vào.

## 13. Windows và dấu `/`: không áp dụng máy móc mẹo POSIX

Trong nhiều công cụ Windows, đối số bắt đầu bằng `/` cũng có thể được hiểu là option. Trên Windows, `CreateProcess` truyền một command-line string và thư viện cấp cao thường xây nó từ argument list theo quy tắc quoting; một số chương trình tự parse theo quy ước riêng.

Điều cần nhớ:

- **Không coi `--` là giao thức chung của mọi executable Windows**.
- Không chuyển thẳng thủ thuật `./-file` sang Windows mà không biết chương trình nhận path thế nào.
- Không gọi `cmd.exe /c` hoặc PowerShell `-Command` với string tạo từ dữ liệu người dùng.
- Cẩn thận với tệp `.bat`/`.cmd`, vì việc chạy có thể đi qua command interpreter tùy API/môi trường.
- Kiểm tra filename `-file`, path chứa khoảng trắng, dấu nháy, backslash, Unicode và tên dành riêng của Windows theo quy tắc filesystem/ứng dụng.
- Nếu dịch vụ triển khai đa nền tảng, **kiểm thử trên từng nền tảng**; một bài test thành công trên Linux không chứng minh Windows cũng dùng cùng option parser.

**“Đường dẫn tuyệt đối luôn tránh option injection” là nhận định quá rộng**. Tùy CLI, path bắt đầu bằng `/` có thể có nghĩa option, hoặc tool có cách phân tích operand khác. Phải đoán ít, kiểm chứng nhiều.

## 14. Input validation: đừng biến việc lọc ký tự thành chính sách duy nhất

Một số nhóm cố chống argument injection bằng cách xóa dấu gạch ngang đầu tên tệp:

```python
# Không phải giải pháp tổng quát:
sanitized = raw_filename.lstrip("-")
```

Cách này có thể:

- Làm tên tệp khác đi, dẫn đến chọn sai file hoặc trùng tên.
- Không giải quyết các option khác theo quy ước chương trình đích.
- Bỏ sót file được lưu từ trước hoặc lấy từ nguồn khác.
- Không xác định người dùng có quyền đọc/ghi tài nguyên.
- Không kiểm soát symlink, path traversal, stdin sentinel hay thứ tự parse.

**Validation nên xác định hợp đồng nghiệp vụ.** Ví dụ, nếu API chỉ cho người dùng chọn report bằng ID dạng `R-123`, hãy kiểm tra ID theo schema, tra dữ liệu trong repository, rồi lấy đường dẫn nội bộ. Không cần cho client gửi một filename gốc để executable tự tìm file.

Nếu phải chấp nhận tên từ nguồn ngoài, cần quy định rõ:
- Độ dài/byte encoding, ký tự điều khiển và dấu phân cách đường dẫn.
- Sự tồn tại và tính duy nhất; chính sách tên trùng.
- Không chấp nhận tên dẫn đến tài nguyên ngoài phạm vi được phép.
- Không dùng tên người dùng gửi để chọn executable hoặc option.
- Khả năng lưu trữ tên bất kỳ dưới **storage key do server sinh**, thay vì biến đổi tên gốc tùy tiện.

### 14.1. Đừng tin tên sau khi đã “sanitize” ở một sink khác

Tên file đã HTML-escape có thể an toàn khi được hiển thị dưới dạng văn bản HTML, nhưng hoàn toàn không chứng minh an toàn để làm CLI operand. Tương tự, SQL binding khi lưu tên tệp vào database không khiến việc dùng tên sau đó trong CLI trở nên an toàn.

**Phòng vệ theo ngữ cảnh** là nội dung xuyên suốt module: mỗi parser mới đều cần quy tắc riêng để giữ dữ liệu khỏi thành cú pháp.

## 15. Quyền truy cập tệp: option safety không phải authorization

Một file có tên `report.txt` hoàn toàn không giống option nhưng vẫn có thể nằm ngoài quyền của người gọi.

Ví dụ API:

```text
GET /reports/R-42/search?q=invoice
```

Để bảo vệ đúng, server cần:

1. **Authentication:** xác minh principal từ session/token hợp lệ.
2. **Authorization:** kiểm tra principal được phép đọc report `R-42`, trong đúng tenant/ACL.
3. **Resource lookup:** tra file path nội bộ từ metadata được kiểm soát.
4. **File access:** mở/đưa path vào công cụ theo chính sách path và filesystem.
5. **Safe argv:** executable và options cố định; operand không thể thành option.
6. **Output safety:** kết quả được giới hạn, không trả field/line ngoài quyền; escape khi hiển thị HTML.

Một tên file bắt đầu bằng `-` và được bảo vệ bằng `--` chỉ giải quyết **một cách parse CLI**, không giải quyết quyền. Ngược lại, quyền đọc report không cho phép lấy path của report đưa vào chuỗi shell tùy ý.

### 15.1. Với thao tác ghi hoặc xóa càng cần kiểm soát riêng

Nhiều CLI có khả năng ghi file, đổi tên, tạo archive hoặc xóa tài nguyên. Nếu filename bị hiểu thành option, hậu quả có thể vượt xa một kết quả tìm kiếm sai. Khi thực hiện thao tác ghi:

- Chỉ cho người dùng thực hiện **action** họ được phép.
- Chọn output directory và tên lưu trữ do server quản lý.
- Không cho client quyết định flags ảnh hưởng ghi/xóa.
- Xác minh phạm vi file nguồn và đích, chính sách overwrite và trạng thái hiện hành.
- Sử dụng giao dịch/khóa/cơ chế tạm phù hợp với tính nguyên tử.
- Chạy công cụ bằng tài khoản OS tối thiểu và môi trường giới hạn.

**Một CLI quyền root/admin không phải công cụ thông thường cho input web**. Đặc quyền quá rộng khiến một lỗi chọn option hoặc path có tác động lớn hơn.

## 16. Symlink và TOCTOU: đường dẫn hợp lệ hôm nay chưa chắc còn đúng lúc mở

Một cách kiểm tra path thường thấy:

```python
from pathlib import Path

ROOT = Path("/srv/reports").resolve(strict=True)

def resolve_candidate(name: str) -> Path:
    if not isinstance(name, str):
        raise ValueError("Invalid filename")
    if "/" in name or "\\" in name or name in {"", ".", ".."}:
        raise ValueError("Unsupported filename")

    candidate = (ROOT / name).resolve(strict=True)
    if not candidate.is_relative_to(ROOT):
        raise ValueError("File outside report root")
    if not candidate.is_file():
        raise ValueError("Not a regular file")
    return candidate
```

Ví dụ trên giảm một số rủi ro path traversal/symlink ở **thời điểm kiểm tra**, với Python hỗ trợ `Path.is_relative_to`. Nhưng đây **không phải giải pháp hoàn chỉnh** cho tài nguyên mà người khác có thể thay đổi đồng thời:

- Một attacker có quyền ghi thư mục có thể thay symlink/file entry **sau lúc kiểm tra và trước lúc CLI mở**.
- Việc `resolve()` trả path dưới ROOT không tự cấp quyền đọc tài liệu theo tenant/ACL.
- Nếu đường dẫn được mở lại bởi tiến trình khác, có thể xảy ra **TOCTOU (time-of-check/time-of-use)**.

Trong môi trường adversarial, cân nhắc mở tài nguyên qua API phù hợp để tránh chạy lại path resolution, sử dụng directory/file descriptor, chính sách symlink, thư mục cô lập không cho người dùng khác ghi, hoặc sao chép nội dung đã được cho phép vào một vùng làm việc được kiểm soát. Nếu CLI bắt buộc nhận path, phải đánh giá khả năng an toàn giữa bước chọn path và bước nó mở file.

Đừng chỉ giải quyết dấu `-` đầu tên rồi bỏ qua các ranh giới quan trọng hơn.

## 17. Xử lý theo lô: một filename không an toàn có thể làm hỏng cả job

Nhiều ứng dụng không gọi tool cho một file mà xử lý **danh sách file**. Một tên bắt đầu bằng `-` trong số hàng trăm file có thể bị diễn giải thành option, khiến job dừng hoặc thay đổi hành vi.

Ví dụ:

```python
# RỦI RO: filename từ kho dữ liệu được đưa vào vùng option.
argv = ["/usr/bin/some-tool", *file_names]
```

An toàn hơn phải bắt đầu từ **hợp đồng của chương trình**:

- Sắp xếp options cố định trước operands.
- Thêm `--` ở vị trí công cụ hỗ trợ.
- Biến file names thành các path đã qua tra cứu quyền, không dùng metadata gốc.
- Giới hạn số tệp và tổng kích thước.
- Không cho client chọn `some-tool` hoặc danh sách flags tự do.
- Kiểm tra output/exit code/rollback cho một phần job thất bại.
- Với thao tác ghi/xóa, tách từng tài nguyên và kiểm tra quyền độc lập.

### 17.1. `xargs -0` giải quyết lỗi phân tách, không tự giải quyết option parser

Trong POSIX, `find -print0` và `xargs -0` thường được dùng để xử lý filename có khoảng trắng hoặc newline một cách nhất quán. Nhưng **việc phân tách tên tệp đúng** không có nghĩa chương trình ở phía sau `xargs` sẽ không coi filename bắt đầu bằng `-` là option.

Nếu dùng tool theo lô, vẫn phải kiểm tra option terminator hoặc API nhận file operands của **chương trình được gọi**. Đây là hai lớp độc lập:

- **Tokenization:** một tên tệp có khoảng trắng/newline vẫn là một đối số.
- **Semantic parsing:** đối số đó được hiểu là file hay option?

### 17.2. Đừng xây shell glob từ input

Một số script dùng pattern như `*.txt` hoặc tham số đường dẫn từ người dùng trong shell expansion. Nếu business chỉ cho tìm file theo loại, nên dùng API filesystem để liệt kê dưới thư mục đã kiểm soát, lọc theo schema, rồi đưa **từng path đã kiểm tra** vào API library hoặc CLI có operand boundary. Không ghép pattern do user chọn thành script shell.

## 18. Kiểm thử: cần tạo file thật có tên giống option

Một test chỉ nhìn thấy `shell=False` không đủ để chứng minh phòng được filename-as-option. Hãy kiểm tra **argv cuối cùng**, parser option thực tế và phạm vi tài nguyên.

### 18.1. Ma trận ca thử

| Tình huống | Điều cần kiểm tra | Kỳ vọng |
| --- | --- | --- |
| `report.txt` | Operand thông thường | Được xử lý nếu có quyền |
| `-notes.txt` | Filename bắt đầu `-` | Không bị đọc thành nhóm option |
| `--help` | Trùng option dài phổ biến | Được coi là tên file, không hiển thị help |
| `-n` | Trùng option ngắn | Được coi là tên file nếu file được phép |
| `-` | Quy ước stdin/stdout | Phân biệt filename literal với sentinel |
| `./-notes.txt` | Prefix path POSIX | Hành vi đúng với tool đích |
| Filename có khoảng trắng | Phân tách argv | Vẫn là một operand |
| Filename chứa dấu nháy hoặc chấm phẩy | Shell injection boundary | Không gọi shell để diễn giải |
| Filename chứa newline | Tokenization và log | Không tách operand hoặc làm giả log |
| Pattern tìm kiếm `-n` | Pattern thành option | `-e` hoặc cách khai báo pattern tường minh |
| CLI không hỗ trợ `--` | Compatibility | Có phương án khác hoặc từ chối chức năng |
| Client chọn option `--output` | Allowlist options | Không đưa flag tùy ý vào CLI |
| File thuộc tenant khác | Authorization | Không chạy thao tác trên file đó |
| Symlink dẫn ra ngoài root | Path isolation | Bị từ chối hoặc xử lý qua cơ chế an toàn |
| File đổi sau preflight | TOCTOU | Không mở ngoài phạm vi cho phép |
| Tool chạy quá lâu | Availability | Timeout và cleanup |
| Tool trả quá nhiều output | Resource limit | Giới hạn lượng dữ liệu |
| Tên file từ database cũ | Second-order injection | Không bỏ qua validation/argv builder |
| Chạy trên Windows | Parser khác POSIX | Test riêng theo executable đích |

### 18.2. Unit test: bất biến của argument list

Giả sử có builder đơn giản, nhận một path đã được repository trả về:

```python
def build_search_argv(pattern: str, approved_file: str) -> list[str]:
    if type(pattern) is not str or not (1 <= len(pattern) <= 100):
        raise ValueError("Invalid pattern")
    if type(approved_file) is not str or approved_file == "":
        raise ValueError("Invalid approved file")

    return [
        "/usr/bin/grep",
        "-F",
        "-n",
        "-e",
        pattern,
        "--",
        approved_file,
    ]
```

Hàm này chỉ xây argv, **không chứng minh** `approved_file` đã được cấp quyền. Trong hệ thống thật, nó phải được gọi sau một bước resource lookup/authorization, không nhận path trực tiếp từ HTTP.

Test với pytest:

```python
import pytest

@pytest.mark.parametrize(
    "filename",
    ["report.txt", "-notes.txt", "--help", "-n", "-"],
)
def test_filename_is_after_option_terminator(filename):
    args = build_search_argv("needle", filename)
    assert args == [
        "/usr/bin/grep", "-F", "-n", "-e",
        "needle", "--", filename
    ]


def test_dash_prefixed_search_pattern_is_explicit_value():
    args = build_search_argv("--help", "report.txt")
    assert args[3] == "-e"
    assert args[4] == "--help"


@pytest.mark.parametrize("bad_pattern", ["", "x" * 101, None, 7])
def test_bad_pattern_rejected(bad_pattern):
    with pytest.raises(ValueError):
        build_search_argv(bad_pattern, "report.txt")
```

Các test này xác nhận **một cấu trúc argv đã định**. Riêng trường hợp filename `-`, test chỉ chứng minh vị trí trong argv; phải có test tích hợp để thấy tool có đọc stdin hay xử lý file literal theo ngữ nghĩa riêng.

### 18.3. Integration test với filename `--help` vô hại

Ví dụ dưới đây dành cho hệ POSIX có `/usr/bin/grep` và pytest, chạy trong **thư mục test riêng do bộ test tạo**:

```python
import subprocess

def test_grep_reads_file_named_like_option(tmp_path):
    target = tmp_path / "--help"
    target.write_text("needle\n", encoding="utf-8")

    result = subprocess.run(
        ["/usr/bin/grep", "-F", "-e", "needle", "--", "--help"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=2,
        check=False,
    )
    assert result.returncode == 0
    assert result.stdout == "needle\n"
```

Ở đây, file `--help` có thật trong `tmp_path`. Nếu thiếu `--`, công cụ có thể chọn xử lý option trợ giúp thay vì mở file. Test không cần chạy lệnh nguy hiểm hay dùng dữ liệu production.

**Cần điều chỉnh test theo nền tảng:** không mặc định `/usr/bin/grep` có ở Windows, không mặc định mọi CLI có `--`, và kiểm tra dấu kết thúc dòng theo môi trường nếu dùng công cụ khác.

### 18.4. Test quyền và tác động

Ngoài kiểm tra option boundary, cần test:

1. User A không thể đọc file thuộc user/tenant B, dù filename hợp lệ và không bắt đầu `-`.
2. Input do client gửi không thể đổi executable, flags và output directory.
3. Một file name được lấy lại từ database không đi qua đường gọi `shell=True`.
4. File symlink, đường dẫn bên ngoài, file bị thay đổi đồng thời được xử lý theo chính sách.
5. Tool không chạy khi authorization thất bại; không tạo file phụ/tạm trái phép.
6. Timeout, output limit, cleanup và quota hoạt động khi file lớn hoặc lệnh lỗi.
7. Stderr/stdout không tiết lộ path, token, secret hoặc nội dung ngoài quyền.
8. Nếu có bước render HTML hoặc tạo file tải xuống, dữ liệu đầu ra được encode và kiểm tra quyền riêng.

Một test thành công với `--help` không chứng minh tất cả các đường gọi khác đều có `--`. Hãy tìm và kiểm thử **mọi điểm gọi CLI có filename hoặc operand từ dữ liệu ngoài**.

## 19. Tình huống tổng hợp: hệ thống nén tệp upload

Một dịch vụ cho người dùng upload file và tạo gói archive. Người dùng có thể đặt tên tệp bất kỳ, trong đó có `--help` hoặc `-notes.txt`. Sau upload, background worker duyệt danh sách tên gốc rồi gọi tiện ích nén từ command line.

**Thiết kế có nguy cơ:**

```python
# Không nên: filename của user được ghép vào command string.
command = "archive-tool --create " + raw_filename
subprocess.run(command, shell=True)
```

Ngay cả khi sửa thành:

```python
# Giảm shell injection, nhưng chưa xử lý filename thành option.
subprocess.run(
    ["/opt/app/bin/archive-tool", "--create", raw_filename],
    shell=False,
)
```

vẫn phải biết `archive-tool` có hỗ trợ option terminator không, có hiểu operand đặc biệt không, và có thể đọc/ghi những vùng tệp nào.

**Thiết kế phù hợp hơn:**

1. Tại upload, **lưu file với storage key do server sinh**; tên gốc chỉ là metadata.
2. Xác thực chủ thể và kiểm tra quyền tạo archive từ **đúng tập file được phép**.
3. Chọn file qua ID/repository thay vì nhận raw path từ request.
4. Nếu vẫn dùng CLI, xác định exact syntax của tool; đặt option cố định và `--` nếu tool thực sự hỗ trợ.
5. Truyền từng path như một argument, không nối command string.
6. Không cho input quyết định output archive path hay các flags của công cụ.
7. Chạy worker trong thư mục cô lập, quyền tối thiểu, tránh symlink không tin cậy.
8. Giới hạn số file, tổng dung lượng, thời gian, đầu ra và số job đồng thời.
9. Theo dõi exit code, cleanup và quyền truy cập file archive khi người dùng tải.
10. Kiểm thử file thật có tên `--help`, `-notes.txt` và file thuộc tenant khác.

Nếu tool **không hỗ trợ truyền an toàn các file name mà sản phẩm phải chấp nhận**, cân nhắc dùng thư viện tạo archive trong tiến trình hoặc sao chép file vào thư mục làm việc dưới **tên nội bộ được kiểm soát**, sau đó cho tool thao tác trên những tên đó.

### Bài tập suy luận

Một endpoint gọi:

```python
subprocess.run(
    ["/usr/bin/grep", "-F", user_query, upload_filename],
    shell=False,
)
```

Hãy trả lời:

1. Vì sao `shell=False` vẫn chưa đủ nếu `upload_filename` là `--help`?
2. Nếu `user_query` là `-n`, tại sao nó cũng có thể bị hiểu thành option?
3. Ở `grep`, `-e` và `--` có vai trò khác nhau như thế nào?
4. Khi filename đúng là `-`, điều gì cần kiểm tra thêm về stdin sentinel?
5. Nếu người dùng không có quyền với upload đó, liệu thêm `--` có giải quyết được không?
6. Nếu chương trình là một công cụ Windows nhận `/` làm option, cần đổi cách kiểm thử ra sao?
7. Khi tệp được phép nằm trong thư mục attacker có quyền ghi, `resolve()` có đủ bảo vệ TOCTOU?
8. Nếu cần tìm từ khóa trên file văn bản, có thể bỏ CLI bằng API thư viện nào để giảm attack surface?

**Gợi ý hướng xử lý:** dùng ID thay raw filename; xác thực/ủy quyền trước; chọn executable cố định; đưa search term thành một argument tường minh; kết thúc phần option khi công cụ hỗ trợ; lấy file path từ kho nội bộ đáng tin; kiểm tra parser/OS, tài nguyên và kết quả.

## 20. Checklist code review

Khi có một filename hoặc path đi vào lệnh ngoài, hãy kiểm tra:

1. **Nguồn dữ liệu:** request, upload, archive, DB, webhook hay queue?
2. **Executable:** có cố định, thuộc quyền server và bảo vệ khỏi thay thế không?
3. **Shell:** có điểm nào chạy `shell=True`, `sh -c`, `cmd /c` hoặc PowerShell script không?
4. **Argument list:** input có được truyền thành từng đối số, không ghép thành command string không?
5. **Option parser:** CLI hỗ trợ `--` không? Dấu này đặt đúng vị trí và cấp parser chưa?
6. **Tên file `-`:** có được coi là stdin/stdout sentinel không?
7. **Đường dẫn:** có cần `./` hoặc path nội bộ tuyệt đối, và việc đó có đúng trên OS mục tiêu không?
8. **Operand semantics:** chương trình còn có response file, regex, script, URL, config hoặc cú pháp phụ không?
9. **Input schema:** client có gửi raw filename/path/flags, hay chỉ ID và enum nghiệp vụ?
10. **Authorization:** user có quyền với từng file, thao tác read/write/export không?
11. **Filesystem:** containment, symlink, thư mục người khác ghi được và TOCTOU đã được xử lý phù hợp chưa?
12. **OS privilege:** child process có chạy quyền tối thiểu và môi trường giới hạn không?
13. **Availability:** giới hạn file size, số file, output, timeout, concurrency và cleanup đã có chưa?
14. **Testing:** có test `-notes.txt`, `--help`, `-`, filename chứa khoảng trắng/newline, path ngoài quyền và Windows khi cần không?
15. **Second-order flow:** filename lấy lại từ DB hoặc queue có còn dùng qua cùng builder an toàn không?

**Không có một dấu hiệu đơn lẻ như `shell=False`, `--` hay “đã sanitize filename” đủ để chứng minh hệ thống an toàn.** Phải hiểu bộ parser của chương trình, tài nguyên được xử lý và quyền của tác vụ.

## 21. Tổng kết

**Filename thành option** là một dạng **argument injection**: một tên tệp không tin cậy được truyền đến CLI nhưng bị **chương trình đích** hiểu như một flag hoặc chỉ thị, không như operand. Lỗi này có thể xảy ra **ngay cả khi không dùng shell** và đã truyền argument list.

Biện pháp quan trọng là: **giữ executable và options dưới quyền kiểm soát của server; truyền input qua argument list; sử dụng `--` khi chương trình hỗ trợ; biểu diễn path không nhập nhằng; hoặc tránh CLI bằng thư viện**. Đặc biệt cần phân biệt `--` với tên file literal `-`, và kiểm tra các ngôn ngữ đối số thứ cấp cùng khác biệt hệ điều hành.

Sau cùng, **an toàn cú pháp không phải authorization**. Dù CLI nhận đúng một file operand, ứng dụng vẫn phải kiểm tra user được phép đọc/ghi file đó, giới hạn path/symlink/race, thực thi với quyền tối thiểu và kiểm soát thời gian, bộ nhớ, đầu ra.

Khi review, hãy hỏi: **“Đối số mà ứng dụng gọi là filename có chắc được chương trình đích hiểu như một tệp, hay parser của nó vẫn có thể hiểu giá trị đó thành một option hoặc lệnh khác?”**

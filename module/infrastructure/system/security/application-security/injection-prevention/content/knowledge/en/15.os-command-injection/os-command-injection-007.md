# Working directory cố định — kiểm soát ngữ cảnh thực thi lệnh hệ điều hành

> **Chương:** OS command injection  
> **Bài học:** Working directory cố định  
> **Phạm vi:** Application Security — Injection Prevention

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **current working directory (CWD)** của một tiến trình, cách nó tác động đến đường dẫn tương đối và lý do không nên để nguồn dữ liệu không tin cậy tự chọn CWD.
2. Phân biệt ba thứ thường bị nhầm: **thư mục làm việc**, **đường dẫn executable** và **đường dẫn file/đối số** mà chương trình con xử lý.
3. Sử dụng API đặt CWD riêng cho **child process** trong Python `subprocess`, Java `ProcessBuilder`, Node.js `spawn` và Go `os/exec`.
4. Kết hợp CWD do ứng dụng quyết định với **executable path tuyệt đối**, **argv tách biệt**, không gọi shell khi không cần, allowlist, môi trường thực thi tối thiểu và quyền filesystem.
5. Phân tích các rủi ro còn lại: **path traversal, symlink, option injection, executable hijacking, cấu hình đọc theo CWD** và việc gọi chương trình con khác.
6. Thiết kế kiểm thử xác nhận thay đổi CWD của client không làm đổi thư mục thực thi, không truy cập file ngoài quyền và không làm ảnh hưởng CWD toàn cục của server.

## 1. Working directory là gì?

**Working directory** hay **current working directory (CWD)** là thư mục mà một tiến trình dùng làm điểm tham chiếu cho nhiều thao tác đường dẫn tương đối.

Ví dụ, khi tiến trình có CWD là:

```text
/srv/app/reports
```

và mở file:

```text
monthly.csv
```

thì chương trình thường tìm file tương ứng với:

```text
/srv/app/reports/monthly.csv
```

Nếu một chương trình được chạy từ CWD khác, cùng chuỗi `monthly.csv` có thể chỉ tới **một file khác**. Bên cạnh việc đọc/ghi file, một số công cụ còn sử dụng CWD để tìm **file cấu hình, template, plugin, script hỗ trợ hoặc tài nguyên tương đối**.

Điều này khiến CWD trở thành một phần của **ngữ cảnh thực thi**. Nó không phải là cơ chế phân quyền, nhưng có thể ảnh hưởng sâu đến dữ liệu mà chương trình con sẽ đọc, thay đổi hoặc tạo ra.

### Tình huống trong ứng dụng web

Một API cho phép tải báo cáo, rồi gọi một chương trình chuyển đổi:

```text
HTTP request
    |
    v
Backend tạo process chuyển đổi
    |
    +-- Executable: /usr/local/bin/report-tool
    +-- Working directory: /srv/app/reports
    +-- Input argument: monthly.csv
    +-- Output: monthly.pdf
```

Nếu backend tùy ý dùng `cwd` do client cung cấp, tiến trình có thể chạy trong một thư mục chứa **file cùng tên nhưng không thuộc báo cáo được phép**, hoặc tải một file cấu hình ngoài ý muốn.

**Mục tiêu của “working directory cố định”** là đảm bảo đường dẫn CWD do phía server quản lý, được xác định trước hoặc được cấp phát theo chính sách đáng tin; **không lấy nguyên một đường dẫn do request/queue/tệp/AI cung cấp**.

## 2. Phải phân biệt CWD, executable path và argv

Khi tạo tiến trình con, ba yếu tố có chức năng khác nhau:

| Thành phần | Ví dụ | Vai trò | Lỗi bảo mật thường gặp |
| --- | --- | --- | --- |
| Executable | `/usr/bin/sha256sum` | Chương trình được thực thi | Chọn executable từ input; gọi chương trình qua `PATH` không kiểm soát |
| CWD | `/srv/app/reports` | Gốc cho các đường dẫn tương đối của process | Cho client quyết định thư mục; phụ thuộc CWD của server |
| Argv | `["--", "monthly.csv"]` | Các đối số gửi tới chương trình | Ghép thành shell command; option injection; path traversal |
| Environment | `PATH`, `HOME`, `LANG` | Ảnh hưởng hành vi chương trình và thư viện | Kế thừa biến môi trường độc hại, tải cấu hình/plug-in |
| OS identity | UID/GID hoặc token hệ điều hành | Xác định quyền truy cập thực tế | Chạy bằng tài khoản đặc quyền cao |
| Filesystem | Quyền, mount, symlink | Quyết định những file có thể đọc/ghi | Thư mục có thể bị thay thế, file bên ngoài vùng cho phép |

Một chương trình có **CWD cố định** vẫn có thể bị OS command injection nếu backend dùng `shell=True` và nối dữ liệu không tin cậy vào một chuỗi lệnh. Ngược lại, argv tách biệt có thể tránh shell injection nhưng **không ngăn** chương trình mở file `../../private.txt` nếu file path được lấy từ client và tiến trình có quyền đọc.

Khi review, hãy xác nhận **từng trường** trong cấu hình tạo tiến trình con và chính sách quyền tương ứng, không chỉ nhìn một cờ `cwd`.

## 3. Những nguồn dữ liệu không nên quyết định CWD

Các nguồn dưới đây cần được xem là **không tin cậy** đối với việc chọn working directory, trừ khi đã trải qua chính sách kiểm soát rõ ràng:

- HTTP query/body, tên file tải lên, header, cookie.
- Webhook, queue message, cấu hình báo cáo do người dùng lưu.
- Tham số dòng lệnh do một dịch vụ khác truyền vào.
- Dữ liệu từ CSV, JSON, XML hoặc database được nhập từ người dùng.
- Kết quả công cụ tìm kiếm, tài liệu bên ngoài và nội dung do mô hình AI đề xuất.
- Biến môi trường do môi trường triển khai ít tin cậy có thể thay đổi.
- Directory path do các job khác tạo nhưng quyền sở hữu và vòng đời không được kiểm soát.

Anti-pattern thường thấy:

```python
# KHÔNG AN TOÀN: client tự chọn nơi tiến trình chạy.
workdir = request.json["workdir"]
subprocess.run(
    ["/usr/local/bin/report-tool", "monthly.csv"],
    cwd=workdir,
    check=True,
)
```

Nếu `workdir` là một đường dẫn tuyệt đối khác, hoặc một đường dẫn tương đối có thành phần `..`, chương trình có thể dùng tài nguyên nằm ngoài thư mục dự kiến. Kết quả còn phụ thuộc quyền filesystem, hành vi của công cụ và cách Python/OS giải quyết đường dẫn.

**Không thể kết luận chỉ từ payload rằng kẻ tấn công đã đọc được file:** cần kiểm chứng tài nguyên tồn tại, quyền process, tác động của chương trình và mọi bước kiểm tra phía server. Nhưng **trao quyền chọn CWD từ client là sai thiết kế** khi API chỉ nhằm chọn một báo cáo.

## 4. Mô hình an toàn: CWD do ứng dụng xác định

```mermaid
flowchart TD
    A[Request: reportKey = monthly] --> B[Schema validation]
    B --> C[Map reportKey sang filename được duyệt]
    C --> D[Application chọn CWD cố định]
    D --> E[Spawn absolute executable + argv list]
    E --> F[Child process có quyền tối thiểu]
    F --> G[Đọc/ghi chỉ tài nguyên được phép]
    H[Request: cwd = đường dẫn tùy ý] --> I[Từ chối: không thuộc hợp đồng]
    J[Input không tin cậy khác] --> K[Giá trị argv / file ID đã kiểm tra]
    K --> E
```

Quy tắc ưu tiên:

1. **Không gọi chương trình ngoài nếu có API thư viện tương đương.**
2. Nếu cần process con, dùng **executable tuyệt đối, đã phê duyệt**.
3. Dùng **argv dạng danh sách**, không xây một shell command bằng phép nối chuỗi.
4. Cấp **CWD tuyệt đối từ cấu hình đáng tin**, không lấy nguyên đường dẫn từ request.
5. Chọn file/hoạt động bằng **khóa nghiệp vụ và allowlist**, không bằng raw path.
6. Giới hạn quyền filesystem, biến môi trường, thời gian, đầu ra, network và tài nguyên.
7. Kiểm thử trên **đúng hệ điều hành và chương trình mục tiêu**, vì cách phân giải đường dẫn/đối số có thể khác nhau.

### “Cố định” có nhất thiết là một thư mục duy nhất?

Không. Một hệ thống có thể tạo **thư mục riêng cho mỗi job** hoặc chọn một trong vài thư mục đã phê duyệt. Điều kiện bảo mật là việc chọn thư mục phải do **server quyết định và kiểm soát**, không phải cho client nhập một `cwd` tùy ý.

Ví dụ:

```text
/srv/app/work/jobs/
    8d2f.../
    1e4a.../
```

Các tên thư mục được sinh ở server, được cấp quyền đúng và gắn với job/tenant tương ứng. Đây vẫn là chính sách working directory có kiểm soát, dù giá trị CWD cụ thể khác nhau giữa các job.

## 5. Anti-pattern: thay đổi CWD toàn cục bằng os.chdir

Python cho phép thay đổi thư mục làm việc của **tiến trình hiện tại**:

```python
import os

# KHÔNG NÊN làm trong web server đa request.
def run_report(request):
    os.chdir(request["workdir"])
    # Những thao tác sau dùng một CWD đã bị client điều khiển.
    ...
```

`os.chdir` đổi CWD của **toàn bộ tiến trình Python**, không chỉ của một tác vụ hay một thread. Trong server có nhiều request đồng thời, một request có thể thay đổi CWD ngay trước lúc request khác mở file hoặc chạy process con.

Hệ quả:

- Một endpoint đọc template/config từ một thư mục ngoài dự kiến.
- Hai job tương tác với nhau thông qua trạng thái CWD dùng chung.
- File output được ghi vào sai nơi, dẫn tới thất lạc hoặc ghi đè.
- Unit test chạy đơn lẻ vẫn qua, nhưng khi tải đồng thời xảy ra lỗi khó lặp lại.
- Một thư viện tưởng dùng path tương đối ổn định nhưng phụ thuộc CWD bị thay đổi.

**Cách tốt hơn:** truyền tham số `cwd` **riêng cho tiến trình con**, không thay CWD của web server. Đối với thao tác file trong ứng dụng, dùng đường dẫn tuyệt đối hoặc object `Path` được xây từ gốc tin cậy.

### So sánh

```python
# Tránh thay đổi trạng thái của process phục vụ request:
os.chdir(some_directory)
subprocess.run([...])

# Tốt hơn:
subprocess.run(
    ["/usr/bin/sha256sum", "--", "monthly.csv"],
    cwd="/srv/app/reports",
    shell=False,
    check=True,
)
```

Trong ví dụ thứ hai, `cwd` được truyền khi tạo process con; tiến trình cha không cần thay đổi CWD của nó.

## 6. Python: ví dụ đầy đủ với cwd cố định và allowlist

Giả sử API được phép tính SHA-256 cho hai báo cáo mẫu. Server tự xác định root, file và công cụ.

```python
from pathlib import Path
import subprocess

REPORT_ROOT = Path("/srv/app/reports")
SHA256SUM = Path("/usr/bin/sha256sum")

REPORT_FILES = {
    "monthly": "monthly.csv",
    "weekly": "weekly.csv",
}

def checksum_report(report_key: str, principal) -> str:
    if not isinstance(report_key, str):
        raise ValueError("reportKey phải là chuỗi")
    if report_key not in REPORT_FILES:
        raise ValueError("Loại báo cáo không hợp lệ")

    # Authorization phải áp dụng theo người dùng và loại báo cáo.
    if not principal.may_read_report(report_key):
        raise PermissionError("Không có quyền xem báo cáo")

    # Cấu hình đáng tin: REPORT_ROOT và SHA256SUM không đến từ client.
    root = REPORT_ROOT.resolve(strict=True)
    if not root.is_dir():
        raise RuntimeError("Thư mục báo cáo không tồn tại")

    if not SHA256SUM.is_file():
        raise RuntimeError("Executable không có sẵn")

    filename = REPORT_FILES[report_key]

    completed = subprocess.run(
        [str(SHA256SUM), "--", filename],
        cwd=str(root),
        shell=False,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=5,
        check=True,
        env={"PATH": "/usr/bin:/bin", "LANG": "C"},
    )

    # Chỉ vì công cụ chạy thành công không có nghĩa output
    # được phép công bố nguyên văn: cần parse theo hợp đồng.
    digest = completed.stdout.split(maxsplit=1)[0]
    if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
        raise RuntimeError("Kết quả checksum không hợp lệ")
    return digest
```

**Các lớp bảo vệ hiện diện:**

- `report_key` chỉ chọn được hai giá trị đã định nghĩa.
- `REPORT_ROOT` là đường dẫn gốc cố định trong code/cấu hình đáng tin; không có tham số `cwd` từ client.
- `SHA256SUM` là đường dẫn executable tuyệt đối và được triển khai có kiểm soát.
- `["--", filename]` là các đối số riêng, không phải một chuỗi shell. `--` được công cụ `sha256sum` hỗ trợ nhằm kết thúc option.
- `filename` do server chọn từ allowlist; người dùng không thể gửi `../../private` làm path.
- Quyền báo cáo được kiểm tra **trước khi gọi process**.
- Thời gian, stdin, environment và output được kiểm soát.

**Giới hạn cần nêu rõ:** Ví dụ này dựa trên công cụ `sha256sum` của môi trường Linux tương thích; đường dẫn thật phải được cấu hình theo deployment. Code không tự bảo đảm root/file không bị thay thế bởi một tiến trình có quyền ghi thư mục. Cần quản lý **owner, mode, symlink, mount và vòng đời file**. Việc tạo và trả checksum của báo cáo cũng có thể tiết lộ thông tin về sự tồn tại/nội dung nếu authorization sai.

### Thường tốt hơn: không tạo tiến trình con

Khi chỉ cần hash file, Python đã có `hashlib`:

```python
from hashlib import sha256

def checksum_file_approved(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(64 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
```

Trong ứng dụng thật, `path` phải được xác định từ tài nguyên đã kiểm tra quyền, không nhận nguyên đường dẫn từ client. Ưu điểm là **không có interpreter lệnh hay executable ngoài**; nhưng vẫn cần kiểm soát filesystem, symlink và quyền đọc file.

## 7. CWD cố định không thay thế argv an toàn

Nếu ứng dụng đặt CWD đúng nhưng vẫn gọi shell với input ghép chuỗi:

```python
# KHÔNG AN TOÀN: cố định cwd không làm sạch command string.
user_pattern = request.args.get("pattern", "")
subprocess.run(
    "grep " + user_pattern + " app.log",
    cwd="/srv/app/logs",
    shell=True,
)
```

Shell sẽ diễn giải **câu lệnh kết hợp** theo ngữ pháp riêng. CWD chỉ ảnh hưởng một số đường dẫn tương đối trong câu lệnh; nó không biến input thành dữ liệu an toàn.

Nếu bắt buộc sử dụng `grep`, hãy truyền argv:

```python
import subprocess

def search_fixed_log(needle: str) -> list[str]:
    if not isinstance(needle, str) or not (1 <= len(needle) <= 100):
        raise ValueError("Chuỗi tìm kiếm không hợp lệ")

    result = subprocess.run(
        ["/usr/bin/grep", "-F", "--", needle, "app.log"],
        cwd="/srv/app/logs",
        shell=False,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=3,
        check=False,
        env={"PATH": "/usr/bin:/bin", "LANG": "C"},
    )

    if result.returncode == 1:
        return []
    if result.returncode != 0:
        raise RuntimeError("Không thể tìm kiếm log")

    return result.stdout.splitlines()
```

Trong ví dụ:

- `-F` yêu cầu tìm chuỗi literal, không dùng regex pattern.
- `--` khiến các đối số tiếp theo không bị chương trình diễn giải như option nếu công cụ hỗ trợ.
- `needle` là một argv element, không thể tự trở thành shell pipeline.
- `cwd` vẫn do server quyết định.

**Không được coi `--` là cơ chế phổ quát.** Mỗi chương trình có quy tắc riêng: có chương trình không hỗ trợ `--`, có công cụ nhận thêm ngôn ngữ trong một đối số, có công cụ vẫn xử lý ký tự đầu vào như directive hoặc đường dẫn. Cần đọc tài liệu công cụ và giới hạn chức năng tương ứng.

## 8. Option injection: không có shell vẫn có rủi ro

**OS command injection** thường được nhắc tới ở mức shell parser, nhưng có kiểu khác gọi là **argument/option injection**: input do người dùng cung cấp khiến **chương trình con** hiểu một argv element như option hoặc một ngôn ngữ điều khiển riêng.

Ví dụ:

```python
# Dù shell=False, chương trình có thể xem filename bắt đầu "-"
# như một option thay vì tên file.
subprocess.run(
    ["/usr/bin/some-tool", user_filename],
    cwd="/srv/app/uploads",
    shell=False,
)
```

Ngay cả khi `user_filename` không thoát sang lệnh shell, hành vi của chương trình vẫn có thể bị đổi. Quy tắc phòng vệ:

1. Ưu tiên **file ID/khóa nghiệp vụ** được ánh xạ sang tên server sinh.
2. Nếu công cụ hỗ trợ, dùng **`--`** trước đối số dữ liệu dễ bị nhận thành option.
3. Cân nhắc truyền **đường dẫn tuyệt đối** tới file đã được phê duyệt để giảm mơ hồ, nhưng không dựa vào ký tự `/` hoặc `\` như một "escape option" chung.
4. Xác thực loại thao tác và các cờ được phép; không nhận option list tùy ý.
5. Kiểm thử riêng các tên bắt đầu bằng dấu `-`, dấu cách và ký tự điều khiển theo hợp đồng.

**CWD cố định không bảo vệ option parser**. Ranh giới cần kiểm soát tiếp theo là **ngôn ngữ đối số của chính công cụ đích**.

## 9. Executable path: tránh phụ thuộc PATH và thư mục hiện hành

Một lệnh như:

```python
subprocess.run(["report-tool", "monthly.csv"], cwd=REPORT_ROOT)
```

phụ thuộc cách runtime/OS **tìm executable**. Trong các môi trường khác nhau, chương trình có thể được tìm qua `PATH`, quy tắc đặc thù Windows hoặc shell. Nếu tiến trình con vô tình thực thi một binary/script khác tên, việc đặt đúng CWD **không đủ** để bảo vệ.

Ưu tiên:

```python
subprocess.run(
    ["/usr/local/bin/report-tool", "monthly.csv"],
    cwd="/srv/app/reports",
    shell=False,
    env={"PATH": "/usr/bin:/bin", "LANG": "C"},
)
```

Đường dẫn executable phải được triển khai và quản lý bởi thành phần đáng tin. Chỉ kiểm tra `Path.is_file()` không chứng minh executable bất biến nếu thư mục chứa nó cho phép người ít quyền thay thế file.

### Khác biệt giữa POSIX và Windows

Với `subprocess` của Python, cơ chế tra cứu executable có khác biệt theo nền tảng. Trên POSIX, `cwd` và `env["PATH"]` có thể ảnh hưởng đến cách tra executable khi dùng tên tương đối. Trên Windows với `shell=False`, việc tìm executable theo `CreateProcess` có những quy tắc riêng; **không nên giả định `cwd` sẽ thay thế current directory dùng để tìm binary**, và thay `PATH` trong `env` không nhất thiết có tác dụng theo mong đợi tại bước tra executable.

**Khuyến nghị chung:** dùng **đường dẫn executable tuyệt đối** trên mọi nền tảng, kiểm soát executable và các thư viện phụ thuộc, và không dựa vào CWD như một cách chọn binary an toàn.

### CWD có thể ảnh hưởng file cấu hình và plugin

Một số chương trình chủ động đọc:

```text
./config.yaml
./settings.json
./templates/
./plugins/
```

Khi CWD thay đổi, các file này có thể thay đổi. Vì thế cần kiểm tra không chỉ **đường dẫn executable**, mà cả **quy tắc load config/plugin** của chương trình. Nếu thư mục CWD cho phép người dùng ghi `config.yaml` hoặc tạo plugin, process có thể hành động ngoài ý định dù chạy đúng executable.

**CWD do server chọn nên ở thư mục có quyền quản lý rõ ràng**; nếu cần xử lý dữ liệu upload không tin cậy, cân nhắc tách data directory khỏi directory chứa executable/config/plugin.

## 10. Path traversal: cwd cố định không phải filesystem sandbox

Giả sử CWD là `/srv/app/reports`. Một đối số file như:

```text
../private/secret.txt
```

được hiểu tương đối với CWD và có thể đi ra ngoài thư mục này nếu chương trình có quyền. Một đường dẫn tuyệt đối như:

```text
/etc/example.conf
```

thường không cần CWD để xác định vị trí.

Vì vậy:

- **CWD không cô lập hệ thống file** và không chặn `..`.
- **Chroot/container/namespace** cũng không được tự đồng nhất với kiểm tra quyền nghiệp vụ.
- Nếu file được xác định bằng client input, ưu tiên ánh xạ **resource ID → file do server quản lý**.
- Không cho client nhập đường dẫn tuyệt đối, traversal hay path tùy ý khi tính năng chỉ cần một tên báo cáo.
- Tài khoản chạy process chỉ nên có quyền đọc/ghi các file cần thiết.

### Minh họa mapping sang hằng số

```python
from pathlib import Path

REPORT_ROOT = Path("/srv/app/reports")
FILE_BY_KEY = {
    "daily": "daily.csv",
    "monthly": "monthly.csv",
}

def approved_report_path(report_key: str) -> Path:
    if not isinstance(report_key, str):
        raise ValueError("reportKey không hợp lệ")
    filename = FILE_BY_KEY.get(report_key)
    if filename is None:
        raise ValueError("reportKey không được phép")

    # Không lấy nguyên path từ request.
    return REPORT_ROOT / filename
```

Không cần cố "làm sạch" mọi dạng `../`, slash/backslash, URL-encoding hoặc Unicode của path do người dùng tự nhập: hợp đồng yêu cầu **khóa lựa chọn**, nên chỉ chấp nhận những khóa đã biết.

## 11. Symlink và kiểm tra đường dẫn: không chỉ resolve rồi tin mãi

Ngay cả khi dùng allowlist, cần xem xét quyền ghi của các thư mục và cách filesystem xử lý **symbolic link (symlink)**.

Giả sử một file cố định `monthly.csv` trong root là symlink trỏ sang nơi khác. Công cụ con có thể đọc file đích, tùy hệ điều hành và quyền.

Ví dụ kiểm tra phạm vi khi **thật sự cần nhận một tên file tương đối**:

```python
from pathlib import Path

def resolve_within_root(root: Path, relative_name: str) -> Path:
    if not isinstance(relative_name, str) or not relative_name:
        raise ValueError("Tên file không hợp lệ")

    root_real = root.resolve(strict=True)
    candidate_real = (root_real / relative_name).resolve(strict=True)

    try:
        candidate_real.relative_to(root_real)
    except ValueError:
        raise ValueError("File nằm ngoài thư mục cho phép") from None

    if not candidate_real.is_file():
        raise ValueError("File không hợp lệ")
    return candidate_real
```

Hàm này minh họa **kiểm tra vị trí đích đã resolve**; nó chưa phải bảo vệ tuyệt đối nếu một tác nhân có thể **thay symlink hoặc đổi tên file giữa lúc kiểm tra và lúc process mở file** (TOCTOU — time-of-check/time-of-use).

Để giảm rủi ro:

1. Không cho người ít quyền sửa thư mục chứa executable/config và file nhạy cảm.
2. Tạo thư mục job với quyền truy cập tách biệt; không chia sẻ quyền ghi giữa các tenant.
3. Ưu tiên **tên file do server sinh và allowlist** thay cho path tự do.
4. Với yêu cầu chống symlink traversal mạnh, cân nhắc API mở file qua **directory handle / descriptor-relative** hoặc cơ chế nền tảng tương ứng, với flags hạn chế follow link; việc hỗ trợ tùy OS và thư viện.
5. Cân nhắc **truyền file descriptor/stream** cho công cụ khi API thực sự hỗ trợ, thay vì chỉ truyền một path có thể bị thay thế.
6. Kiểm thử race condition và quyền filesystem trong môi trường tương tự production.

**Một lần `Path.resolve()` không bảo đảm file không đổi trong tương lai.** Bảo mật cuối cùng dựa trên thiết kế quyền truy cập, API file và ranh giới runtime, không phải một phép so sánh chuỗi.

## 12. CWD và cấu trúc đường dẫn Windows

Trên Windows, đường dẫn và các shell có những quy tắc riêng:

- Đường dẫn ổ đĩa như `C:\app\reports`.
- UNC path và network shares, tùy quyền/token.
- Đường dẫn tương đối, đường dẫn có drive prefix và các trường hợp **drive-relative** cần được xử lý thận trọng.
- `cmd.exe` và PowerShell có ngữ pháp quoting/expansion khác POSIX shell.
- Nhiều chương trình Windows nhận toàn bộ command line rồi tự parse thành argv; cách xử lý không đồng nhất tuyệt đối giữa mọi executable.

Ví dụ Python trên Windows:

```python
import subprocess

result = subprocess.run(
    [
        r"C:\Program Files\TrustedTool\tool.exe",
        "--input",
        "monthly.csv",
    ],
    cwd=r"C:\AppData\Reports",
    shell=False,
    timeout=5,
    capture_output=True,
    check=True,
)
```

Trong ví dụ, `C:\AppData\Reports` và đường dẫn tool là giá trị **được cấu hình trong ứng dụng**, không phải input tự do của client. Tên option `--input` chỉ mang tính minh họa và phải khớp cú pháp của chương trình thực.

Không dùng `shlex.quote` của POSIX như một biện pháp tổng quát để escape chuỗi đưa tới `cmd.exe` hoặc PowerShell. **Cách ưu tiên vẫn là không gọi shell**, dùng executable tuyệt đối và API tạo tiến trình của platform, sau đó kiểm thử cụ thể cách chương trình đích phân tích đối số.

### CWD trên network share

Một thư mục CWD nằm trên network share có thể phụ thuộc credential, connectivity, quyền truy cập và chính sách mount. Đừng chọn network path do người dùng cung cấp làm CWD. Nếu bắt buộc làm việc trên share, cần kiểm soát server/share, identity, thời gian, quyền ghi và khả năng bị thay đổi dữ liệu bởi bên khác.

## 13. Java: ProcessBuilder.directory thay vì thao tác thư mục toàn cục

Java `ProcessBuilder` cho phép chọn CWD cho process con qua `directory(File)`.

```java
import java.io.File;
import java.io.IOException;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;

public final class ReportProcess {
    private static final File WORKDIR = new File("/srv/app/reports");

    public static void verifyReport(String reportKey) throws Exception {
        Map<String, String> files = Map.of(
            "daily", "daily.csv",
            "monthly", "monthly.csv"
        );
        String filename = files.get(reportKey);
        if (filename == null) {
            throw new IllegalArgumentException("Report không được phép");
        }

        ProcessBuilder builder = new ProcessBuilder(
            List.of("/usr/bin/sha256sum", "--", filename)
        );

        // Chỉ ảnh hưởng tiến trình con.
        builder.directory(WORKDIR);

        // Cân nhắc cấu hình environment theo chính sách.
        Map<String, String> env = builder.environment();
        env.clear();
        env.put("PATH", "/usr/bin:/bin");
        env.put("LANG", "C");

        // Ví dụ không cần giữ output trong ứng dụng.
        builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        builder.redirectError(ProcessBuilder.Redirect.DISCARD);

        Process child = builder.start();
        boolean finished = child.waitFor(5, TimeUnit.SECONDS);

        if (!finished) {
            child.destroyForcibly();
            child.waitFor();
            throw new IOException("Process quá thời gian");
        }
        if (child.exitValue() != 0) {
            throw new IOException("Không thể xử lý báo cáo");
        }
    }
}
```

Đây là mã minh họa dành cho Java runtime hỗ trợ `ProcessBuilder.Redirect.DISCARD` và môi trường có `sha256sum`. Một ứng dụng thật cần kiểm tra quyền trước khi gọi `verifyReport`, tạo log lỗi an toàn và xử lý hủy request/concurrency.

**Điểm cần lưu ý:**

- `directory(WORKDIR)` đặt thư mục làm việc cho **child**, không gọi `System.setProperty("user.dir", ...)` để thay đổi ngữ cảnh toàn cục. Thuộc tính `user.dir` không phải API bảo mật để đổi thư mục làm việc thực của các process.
- `ProcessBuilder` nhận danh sách argv; đừng tự xây một shell command rồi gọi `sh -c` với input.
- Chương trình có thể không thể chạy nếu CWD không tồn tại hoặc process identity không có quyền vào thư mục.
- Tắt output bằng `Redirect.DISCARD` chỉ phù hợp khi không cần kết quả; nếu cần output, phải đọc stream với giới hạn và tránh deadlock.

## 14. Node.js: spawn với cwd và shell: false

Với Node.js, sử dụng `child_process.spawn` khi thật sự cần chương trình ngoài:

```javascript
import { spawn } from "node:child_process";

const REPORT_FILES = Object.freeze({
  daily: "daily.csv",
  monthly: "monthly.csv",
});

function runReportTool(reportKey) {
  if (
    typeof reportKey !== "string" ||
    !Object.prototype.hasOwnProperty.call(REPORT_FILES, reportKey)
  ) {
    throw new Error("Report không được phép");
  }

  const filename = REPORT_FILES[reportKey];

  const child = spawn(
    "/usr/bin/sha256sum",
    ["--", filename],
    {
      cwd: "/srv/app/reports",
      shell: false,
      env: { PATH: "/usr/bin:/bin", LANG: "C" },
      stdio: ["ignore", "pipe", "pipe"],
      timeout: 5000,
    }
  );

  return child;
}
```

Trong ứng dụng thực tế cần xử lý `error`, `close`, timeout/kill, đọc stdout/stderr có **giới hạn kích thước** và kiểm tra exit code trước khi sử dụng kết quả. Không trả nguyên output hoặc stderr của công cụ ra client nếu chúng có thể chứa file path, dữ liệu hoặc nội dung nhạy cảm.

Node.js cho phép `spawn` nhận `cwd`; nếu không đặt, tiến trình con thường kế thừa thư mục làm việc của tiến trình Node. Đừng dựa vào việc server **vô tình** được khởi chạy từ đúng thư mục. Cấu hình explicit giúp việc deploy giữa terminal, service manager và container có kết quả nhất quán.

### Không nhận options nguyên từ request

```javascript
// KHÔNG NÊN: cho client kiểm soát toàn bộ spawn options.
const child = spawn("/usr/bin/some-tool", args, req.body.options);
```

Nếu request quyết định `cwd`, `env`, `shell` hoặc `stdio`, client có thể vượt khỏi hợp đồng an toàn. Cần xây options ở phía server từ giá trị cố định hoặc tập lựa chọn được kiểm soát.

## 15. Go: exec.Cmd.Dir và context timeout

Trong Go, `os/exec` cho phép đặt working directory của process qua `Cmd.Dir`.

```go
package reports

import (
    "context"
    "errors"
    "os/exec"
    "time"
)

func ChecksumReport(key string) ([]byte, error) {
    names := map[string]string{
        "daily":   "daily.csv",
        "monthly": "monthly.csv",
    }
    filename, ok := names[key]
    if !ok {
        return nil, errors.New("report key không hợp lệ")
    }

    ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
    defer cancel()

    cmd := exec.CommandContext(
        ctx,
        "/usr/bin/sha256sum",
        "--",
        filename,
    )
    cmd.Dir = "/srv/app/reports"
    cmd.Env = []string{"PATH=/usr/bin:/bin", "LANG=C"}

    output, err := cmd.Output()
    if err != nil {
        return nil, errors.New("không thể xử lý báo cáo")
    }
    return output, nil
}
```

`exec.CommandContext` không dùng shell để parse chuỗi lệnh theo kiểu `sh -c`. Các tham số được đưa riêng qua argv. Nhưng chương trình đích vẫn có thể phân tích option hay đường dẫn với ngữ nghĩa riêng, vì thế allowlist và `--` (nếu được hỗ trợ) vẫn cần thiết.

**Cảnh báo output:** `cmd.Output()` gom stdout vào bộ nhớ, phù hợp với công cụ tạo output nhỏ như ví dụ; với công cụ có output có thể lớn, cần streaming với **giới hạn byte**. Việc hủy context xử lý process chính, nhưng một số công cụ có thể sinh process con; cần xem process tree, timeout, cleanup và isolation theo nền tảng.

## 16. Môi trường thực thi và CWD: các file cấu hình phụ thuộc ngữ cảnh

Một process có thể đọc tài nguyên theo nhiều nguồn:

```text
CWD                           /srv/app/reports
Executable                    /usr/local/bin/tool
Environment HOME              /home/service
Environment PATH              /usr/bin:/bin
Tool-specific config          /etc/app/tool.conf
Input file                    /srv/app/reports/monthly.csv
Temporary directory           /srv/app/work/tmp
```

**Không nên giả định chỉ cần cố định CWD là tất cả đường dẫn đã cố định.** Một công cụ có thể tìm config trong `HOME`, tìm executable trợ giúp trong `PATH`, tải thư viện theo cơ chế runtime hoặc dùng thư mục tạm từ environment.

Các biến cần rà soát theo platform và công cụ gồm:

- `PATH`: tìm executable phụ trợ.
- `HOME`, `USERPROFILE`: xác định cấu hình người dùng.
- `TMPDIR`, `TEMP`, `TMP`: chọn nơi tạo file tạm.
- `PYTHONPATH`, `NODE_PATH` và biến cấu hình runtime: ảnh hưởng đường tìm module.
- Biến thư viện/dynamic loader phù hợp hệ điều hành, nếu chương trình có sử dụng.
- Biến riêng của công cụ, như config path, plugin path hoặc credential provider.

Không nhất thiết xóa mọi biến môi trường: một số chương trình cần `SYSTEMROOT` hoặc các biến platform để hoạt động. Hãy thiết kế **môi trường tối thiểu nhưng hợp lệ**, xác định từ deployment đáng tin, và kiểm thử trên hệ điều hành mục tiêu. **Không cho request body quyết định environment** khi API không có tính năng quản trị rõ ràng.

### CWD và tìm executable trợ giúp

Ngay cả khi backend gọi executable tuyệt đối, công cụ đó có thể gọi tiếp một công cụ khác bằng **tên tương đối**. Nếu công cụ tự sử dụng `PATH` hoặc đọc plugin từ CWD, người có quyền ghi các vị trí đó có thể ảnh hưởng hành vi.

Đánh giá **toàn bộ chuỗi tiến trình con**, không chỉ lệnh đầu tiên. Nếu có thể, dùng công cụ không hỗ trợ plugin/cấu hình động từ dữ liệu upload hoặc chạy trong môi trường được cô lập.

## 17. Quyền filesystem và vùng làm việc riêng cho từng job

Một ứng dụng xử lý upload/convert thường cần thư mục tạm. Cách thiết kế an toàn hơn là:

- Dùng một **gốc đáng tin** như `/srv/app/work/jobs` do service quản lý.
- Tạo thư mục con bằng **ID do server sinh** thay vì lấy path từ tên file người dùng.
- Đặt quyền file và directory phù hợp; thư mục job A không được bị job B hoặc tenant B sửa.
- Không đặt file cấu hình/plugin/executable ở thư mục upload do user ghi được.
- Kiểm tra quota về dung lượng, số file, số process và thời gian.
- Dọn dẹp theo vòng đời job, tránh tái sử dụng không chủ đích một thư mục chứa dữ liệu cũ.
- Nếu cần xử lý nội dung chưa tin cậy, dùng sandbox/container/OS identity thích hợp theo độ rủi ro.

### Per-job CWD do server tạo

```python
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

TRUSTED_JOB_ROOT = Path("/srv/app/work/jobs")

def run_isolated_job(approved_input: bytes) -> None:
    if not isinstance(approved_input, bytes) or len(approved_input) > 1_000_000:
        raise ValueError("Input quá lớn hoặc sai kiểu")

    # Parent directory phải do deployment tạo và cấp quyền đúng.
    with TemporaryDirectory(prefix="job-", dir=TRUSTED_JOB_ROOT) as job_dir:
        path = Path(job_dir) / "input.txt"
        path.write_bytes(approved_input)

        subprocess.run(
            ["/usr/bin/sha256sum", "--", "input.txt"],
            cwd=job_dir,
            shell=False,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=5,
            check=True,
            env={"PATH": "/usr/bin:/bin", "LANG": "C"},
        )
```

`TemporaryDirectory` tạo tên directory bằng cơ chế của thư viện, không phải chuỗi do client ghép. Tuy nhiên, thư mục cha phải có **quyền tin cậy**; tiến trình con phải hoàn tất trước khi thư mục bị dọn, và các file tạo bên trong phải được xử lý theo chính sách bảo mật/retention.

**Per-job directory không phải sandbox OS.** Tiến trình con vẫn có thể đọc những file ngoài thư mục đó nếu OS identity và môi trường cho phép. Với dữ liệu nguy hiểm hoặc công cụ xử lý định dạng phức tạp, cần thêm process isolation, filesystem mount restrictions và quyền tối thiểu.

## 18. Working directory và container, systemd, cron, CI

Môi trường triển khai thường có một working directory mặc định:

| Nơi triển khai | Cách CWD thường được đặt | Rủi ro nếu ứng dụng mặc định tin CWD |
| --- | --- | --- |
| Container | `WORKDIR` trong image hoặc cấu hình runtime | Image/runtime khác có thể dùng directory khác |
| systemd | `WorkingDirectory=` trong unit | Service chạy không giống lúc developer test |
| cron | CWD có thể khác kỳ vọng, tùy hệ thống và cách gọi | Relative path trỏ nhầm file |
| Kubernetes job | Image entrypoint/workingDir do cấu hình | Job có volume/mount khác service |
| IDE/terminal | Working directory của shell hoặc cấu hình launch | Test local qua nhưng production lỗi |
| CI runner | Checkout directory/workspace được cấu hình | Test phụ thuộc working dir có thể gây false confidence |

Dù deploy đã đặt một CWD hợp lý, **process con có yêu cầu bảo mật riêng nên đặt `cwd` explicit** hoặc dùng đường dẫn tuyệt đối, tránh phụ thuộc ngầm vào môi trường.

### CWD không thay thế security boundary

Container `WORKDIR` hoặc `ProcessBuilder.directory` **không phải chroot**, cũng không tự hạn chế quyền đọc file ở những thư mục khác. Cần phân biệt:

- **CWD:** điểm tham chiếu cho path tương đối.
- **Filesystem isolation/mount:** những nơi nhìn thấy được.
- **UID/GID, ACL, SELinux/AppArmor hoặc quyền OS tương ứng:** những hành động nào được phép.
- **Ứng dụng:** người dùng/tenant nào được thao tác với tài nguyên nào.

Đặt CWD cố định giúp tạo ngữ cảnh **dễ dự đoán**, còn bảo vệ quyền truy cập thật phải được thực hiện bằng các kiểm soát khác.

## 19. CWD có thể ảnh hưởng output, log và file tạm

Không chỉ đường dẫn input bị ảnh hưởng. Một chương trình có thể ghi:

```text
./output.pdf
./result.json
./debug.log
./.cache/
```

Nếu CWD không ổn định, file có thể được tạo ở một thư mục do user kiểm soát, bị tiến trình khác ghi đè, hoặc làm lộ thông tin qua log/artefact.

Thiết kế nên tách:

1. **Input directory:** nơi chứa dữ liệu đầu vào đã được phê duyệt.
2. **Output directory:** nơi kết quả được ghi, cấp quyền và kiểm soát tên file.
3. **Executable/config directory:** chỉ deployment/admin đáng tin được sửa.
4. **Temporary directory:** riêng cho job hoặc tenant, hạn mức và cleanup rõ.
5. **Log/telemetry:** không lưu bí mật, raw command hoặc đường dẫn nhạy cảm ngoài chính sách.

Nếu công cụ chỉ hỗ trợ output theo path tương đối, dùng **CWD do server chọn** và đảm bảo thư mục đó là vùng output được cấp quyền đúng. Nếu công cụ hỗ trợ output path explicit, thường nên cung cấp đường dẫn được xây từ cấu hình tin cậy thay vì phụ thuộc ngầm vào CWD.

### Không tin raw stdout/stderr

Lệnh được chạy an toàn về cú pháp vẫn có thể trả dữ liệu nhạy cảm trong stderr hoặc file log. Tránh trả nguyên error message, stack trace hoặc absolute internal path cho client. Ghi **mã sự kiện + request ID** và các metadata an toàn; nội dung chi tiết chỉ ở kênh vận hành hạn chế quyền nếu thật sự cần.

## 20. Kiểm thử working directory cố định

Kiểm thử tập trung vào **những bất biến có thể quan sát**, không chỉ kiểm tra code có tham số `cwd`.

### Bất biến cần giữ

- Child process chạy trong **thư mục được server chọn**, bất kể CWD của web server hoặc giá trị client cố gửi.
- CWD của **tiến trình cha không bị thay đổi** bởi một lần gọi child.
- Lệnh thực thi vẫn là **executable đã phê duyệt**, không bị đổi vì `PATH` hoặc tên file trong directory.
- Input được truyền qua **argv riêng**, không qua shell parser.
- File ID ngoài allowlist bị từ chối **trước khi gọi process**.
- Path traversal hoặc symlink không làm lộ tài nguyên ngoài quyền.
- Job của tenant A không đọc/ghi file của tenant B.
- Tiến trình timeout, output lớn hoặc exit code lỗi được xử lý theo hợp đồng.

### Ma trận test

| Đầu vào/tình huống | Kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| `reportKey=monthly` | Chọn file hợp lệ | CWD cố định, chỉ xử lý monthly.csv |
| `cwd=/tmp/other` từ request | Trường không thuộc hợp đồng | Bị từ chối hoặc bỏ qua theo schema strict; không thay CWD |
| `reportKey=../../private` | Không thuộc allowlist | Từ chối, không gọi process |
| `reportKey=monthly;...` | Chuỗi không đúng khóa | Từ chối, không diễn giải shell |
| Tên file bắt đầu bằng `-` | Option parser | Được truyền như dữ liệu nếu nghiệp vụ hỗ trợ |
| `cwd` không tồn tại | Lỗi triển khai | Không fallback sang CWD bất định |
| `cwd` không có quyền | Lỗi OS | Fail closed, response không lộ internal path |
| Thư mục có file trùng tên | Cùng tên ở directory khác | Child vẫn chọn đúng nguồn server duyệt |
| Symlink trong root | File trỏ ra ngoài | Không đọc file ngoài quyền; policy symlink rõ |
| Client cung cấp absolute path | Tên file ngoài hợp đồng | Không dùng làm file argument |
| Parent process CWD thay đổi ở test | Kiểm tra child `cwd` | Child vẫn chạy theo explicit CWD |
| Gọi nhiều job đồng thời | Race giữa request | Không đổi CWD toàn cục, không lẫn output |
| `PATH` bị thay đổi | Tìm executable | Chỉ thực thi đường dẫn binary đã phê duyệt |
| `HOME`/config thay đổi | Config discovery | Không lấy config/plug-in từ nguồn không tin |
| Công cụ sinh stderr | Error boundary | Không trả đường dẫn/config nhạy cảm |
| Process chạy quá lâu | Timeout/cleanup | Bị giới hạn, không treo request vô hạn |
| Process sinh output lớn | Output capture | Có byte cap hoặc streaming phù hợp |
| Per-job directory bị bỏ dở | Cleanup | Không để data/permission không kiểm soát |

## 21. Ví dụ pytest: xác nhận cwd chỉ áp dụng cho child

Bài test sau dùng **Python interpreter tuyệt đối** làm một helper cố định để quan sát CWD. Chuỗi mã `-c` là **hằng số trong test**, không phải dữ liệu do người dùng cung cấp.

```python
import os
from pathlib import Path
import subprocess
import sys

def test_child_uses_explicit_cwd_without_changing_parent(tmp_path):
    parent_cwd_before = Path.cwd()
    approved_cwd = tmp_path / "approved"
    approved_cwd.mkdir()

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import os; print(os.getcwd())",
        ],
        cwd=str(approved_cwd),
        shell=False,
        capture_output=True,
        text=True,
        check=True,
        timeout=5,
    )

    assert Path(result.stdout.strip()).resolve() == approved_cwd.resolve()
    assert Path.cwd() == parent_cwd_before
```

Test không dùng `os.chdir` nên không gây thay đổi ngữ cảnh toàn cục. Để xác nhận thêm hành vi dưới nhiều CWD khác nhau, chạy test trong runner có thư mục khởi chạy khác nhau và kiểm tra child luôn nhận explicit `cwd`.

### Kiểm thử input là một argv element

```python
import subprocess
import sys

def test_user_value_is_not_parsed_as_shell_code(tmp_path):
    # Giá trị minh họa dùng để kiểm tra literal argv.
    candidate = "name; echo other-command"

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; print(sys.argv[1])",
            candidate,
        ],
        cwd=str(tmp_path),
        shell=False,
        capture_output=True,
        text=True,
        check=True,
        timeout=5,
    )

    assert result.stdout.strip() == candidate
```

Test này chứng minh dữ liệu ở **một argv element** không trở thành một câu lệnh shell trong tình huống minh họa. Nó **không chứng minh mọi chương trình đích đều an toàn**, vì một tool vẫn có thể tự hiểu argument thành option, script, regex hoặc lệnh riêng.

### Test không tồn tại CWD

```python
import pytest
import subprocess
import sys

def test_missing_cwd_fails_instead_of_using_parent(tmp_path):
    missing = tmp_path / "does-not-exist"

    with pytest.raises(OSError):
        subprocess.run(
            [sys.executable, "-c", "print('ok')"],
            cwd=str(missing),
            shell=False,
            check=True,
            timeout=5,
        )
```

Trong production, handler nên chuyển lỗi OS thành thông báo chung và mã tương quan, không fallback sang directory hiện tại nếu chính sách bắt buộc CWD cố định.

## 22. Kiểm thử filesystem và quyền truy cập ở integration level

Unit test trên `tmp_path` hữu ích nhưng chưa đại diện cho toàn bộ hệ thống triển khai. Một integration test thực tế nên có:

```text
/srv/test-app/
    reports/
        allowed.csv
    private/
        denied.csv
    other-tenant/
        denied.csv
```

Dùng **tài khoản OS tương tự production** và dữ liệu giả để kiểm tra:

1. Job chỉ chọn `allowed.csv` thông qua khóa đã phê duyệt.
2. Cố chọn `../private/denied.csv` hoặc đường dẫn tuyệt đối bị từ chối ở API.
3. File symlink đến tài nguyên ngoài quyền không bị mở ngoài policy.
4. Job chạy song song không thay đổi CWD toàn cục hay lẫn file kết quả.
5. Tài khoản service không thể đọc `private/denied.csv` dù chương trình con bị điều khiển sai.
6. Các file output được tạo trong directory do server quản lý, không bị guest/tenant khác thay thế.
7. Chương trình không tự tìm config/script/plugin từ upload directory.
8. Error response và telemetry không lộ file contents, absolute path nhạy cảm hay environment secrets.

Test **được phép** nên dùng fixture sandbox hoặc staging, không truy cập file riêng của người dùng hoặc môi trường ngoài phạm vi.

### Kiểm thử symlink và race condition

Khi threat model có user có quyền ghi trong workdir, cần test thay thế symlink/file trong thời gian job khởi chạy và thực thi, quan sát liệu file ngoài phạm vi có thể bị đọc hay không. Nếu có điều kiện race, giải pháp không chỉ là thêm `resolve()` một lần; cần sửa **ownership, quyền directory, API file và cách truyền handle** cho chương trình.

Các tình huống nhạy với OS (symlink, mount, Windows junction/reparse point) phải được kiểm thử trên nền tảng triển khai thật.

## 23. Ranh giới với các nhóm injection khác

Working directory cố định nằm trong phòng chống **OS command injection**, nhưng một ứng dụng có nhiều điểm sử dụng dữ liệu không tin cậy:

| Sink | Rủi ro | Biện pháp phù hợp |
| --- | --- | --- |
| Shell hoặc process | Command/argument injection, thay CWD | Không shell khi không cần, argv, fixed cwd, binary tuyệt đối |
| SQL | Nối dữ liệu thành query | Parameterized query, allowlist định danh |
| NoSQL | Raw object thành operator/filter | Typed schema, server-owned query |
| LDAP | Raw filter hoặc DN | Filter binding / DN builder theo ngữ cảnh |
| XPath/XQuery | Raw text thành biểu thức | Variable binding, query source cố định |
| Template | Text ngoài thành template source | Template cố định, truyền biến |
| HTML | Text thành markup/script | Output encoding đúng ngữ cảnh, `textContent` |
| Prompt injection | Nội dung ngoài điều khiển công cụ | Phân tầng nguồn, kiểm tra quyền ở tool |

Nếu một công cụ AI được phép "chạy tác vụ xuất báo cáo", tool không nên nhận:

```json
{
  "command": "any-command",
  "cwd": "any-directory"
}
```

Hợp đồng tốt hơn:

```json
{
  "reportKey": "monthly",
  "format": "pdf"
}
```

Server xác thực `reportKey` và `format` theo allowlist, kiểm tra principal rồi tự chọn executable, CWD và argv. **Prompt instruction hay tài liệu tham khảo không được tự nâng quyền** bằng cách cung cấp chuỗi thư mục hoặc lệnh khác.

## 24. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| "Cố định CWD là hết command injection." | Shell injection và option injection vẫn xảy ra nếu input bị diễn giải thành lệnh/option. |
| "`cwd` là sandbox nên không đọc được `../`." | CWD chỉ là gốc cho relative path; OS permissions và isolation mới quyết định truy cập. |
| "`shell=False` có nghĩa tên file nào cũng an toàn." | Chương trình đích vẫn có option parser, raw path và ngôn ngữ riêng. |
| "Thay `os.chdir` trước khi chạy job là được." | Trong server đa request, nó đổi trạng thái toàn tiến trình, gây race. |
| "Chỉ cần đường dẫn executable không có dấu cách." | Điều cốt yếu là binary **đáng tin**, absolute path, không bị thay thế. |
| "`PATH` không quan trọng vì đã set CWD." | PATH và CWD phục vụ các chức năng khác nhau; helper process cũng có thể dùng PATH. |
| "Một lần `Path.resolve()` chặn mọi symlink attack." | Có race giữa check và use; quyền filesystem và API mở file vẫn quyết định. |
| "Dùng directory per-job đồng nghĩa đã cô lập các tenant." | Per-job CWD giúp tổ chức dữ liệu, không tự hạn chế quyền OS. |
| "Giới hạn timeout bảo đảm không có DoS." | Output, CPU, memory, process tree và concurrency vẫn cần kiểm soát. |
| "User chỉ chọn directory chứ không chọn command nên vô hại." | Công cụ có thể đọc file/config/plugin theo CWD và thay đổi hành vi. |
| "Đường dẫn tương đối từ client chỉ nằm trong root." | `..`, đường dẫn tuyệt đối, symlink và mount có thể thay đổi vị trí file. |
| "Python/Java/Node/Go cùng một quy tắc tìm executable." | Platform và runtime có khác biệt; dùng absolute binary path và test thực tế. |
| "Dữ liệu lấy từ database là đủ đáng tin để làm CWD." | Một giá trị được lưu trước đó vẫn có thể do user kiểm soát (second-order). |
| "Không có lỗi hiển thị nghĩa là không khai thác được." | Tiến trình có thể đọc/ghi sai file dù response vẫn thành công hoặc báo lỗi chung. |

## 25. Tình huống tổng hợp: dịch vụ chuyển đổi file đa tenant

Một ứng dụng cho thuê phần mềm có chức năng chuyển đổi file khách hàng thành định dạng xuất:

1. **API:** client gửi `documentId` và `outputFormat`, không gửi raw command/CWD/path.
2. **Xác thực:** backend kiểm tra định dạng ID, lựa chọn định dạng và quyền của principal với document.
3. **Work directory:** server tạo job directory bằng ID mới dưới root có quyền quản lý, không dùng tên file người dùng làm thư mục.
4. **Input:** file gốc được lấy từ storage qua metadata/authorization, sao chép hoặc stream vào tên file do server chọn.
5. **Executable:** chọn từ tập converter đã phê duyệt, đường dẫn executable tuyệt đối.
6. **Argv:** lập danh sách đối số và option cố định; field text là dữ liệu, không qua shell; kiểm tra option injection theo tài liệu công cụ.
7. **Runtime:** hạn chế OS identity, mount, network, environment, timeout, memory và output size; nếu converter xử lý định dạng phức tạp không tin cậy, tăng isolation.
8. **Output:** chỉ lấy file kết quả từ directory job được kiểm soát, kiểm tra loại file và giới hạn trước khi phát hành.
9. **Cleanup:** xóa job directory theo lifecycle, xử lý timeout/hủy yêu cầu; không để file của tenant A tồn tại trong workspace phục vụ tenant B.
10. **Observability:** log request/job ID, event code, thời gian và kết quả an toàn; không đưa raw stderr, absolute paths nhạy cảm hoặc nội dung tài liệu vào client.

```mermaid
flowchart LR
    A[Client: documentId + format] --> B[AuthN/AuthZ + schema]
    B --> C[Tra metadata, chọn input đúng quyền]
    C --> D[Server tạo workdir job]
    D --> E[Fixed executable + argv]
    E --> F[Child cwd = jobdir]
    F --> G[OS isolation + quotas]
    G --> H[Validate output]
    H --> I[Trả kết quả / cleanup]
```

**Điểm cốt lõi:** client được yêu cầu **một kết quả nghiệp vụ**, không được chỉ định một **ngữ cảnh thực thi tùy ý**. Mọi thành phần có khả năng ảnh hưởng đến file và chương trình mà process mở phải thuộc quyền quản lý của server hoặc được ánh xạ từ các lựa chọn được phép.

## 26. Checklist review code tạo child process

- [ ] Có thể thay process ngoài bằng thư viện nội bộ an toàn không?
- [ ] CWD của child có được đặt **explicit**, tuyệt đối và từ cấu hình/server-managed job directory không?
- [ ] Có chỗ nào lấy `cwd` từ request, queue, saved job hoặc tài liệu do AI tạo mà không kiểm soát không?
- [ ] Có sử dụng `os.chdir`/CWD toàn cục trong server nhiều request không?
- [ ] Executable có **đường dẫn tuyệt đối**, owner/permission tin cậy và không bị ảnh hưởng bởi upload directory không?
- [ ] Có tránh shell khi không cần và truyền argv riêng từng phần tử không?
- [ ] Có kiểm soát `--`/option parser, regex/script input và hành vi riêng của công cụ đích không?
- [ ] Có allowlist tài nguyên/file ID; không tin raw path, `..`, absolute path và symlink không?
- [ ] Thư mục workdir/config/output có quyền đúng; user/tenant khác có thể thay nội dung trước hoặc trong lúc job chạy không?
- [ ] `PATH`, `HOME`, temp directory và tool-specific config/plugin paths có được kiểm soát không?
- [ ] Child có chạy bằng OS identity quyền tối thiểu, mount/network và quota phù hợp không?
- [ ] Có timeout, giới hạn stdout/stderr, xử lý exit code và cleanup khi bị hủy không?
- [ ] Với per-job CWD, directory có do server sinh, cấp quyền và xóa theo vòng đời không?
- [ ] Có test thay CWD của parent, nhiều job đồng thời, lỗi thiếu directory, symlink và traversal không?
- [ ] Có test trên OS/runtime production-compatible, đặc biệt khi dùng Windows hoặc network share không?
- [ ] Error/log/APM có tránh lộ path, secret, command chi tiết và file contents ngoài chính sách không?
- [ ] Những dữ liệu được dùng tiếp trong SQL, LDAP, XPath, HTML hoặc AI tool có kiểm soát riêng theo sink không?

## 27. Ghi nhớ

**Working directory cố định** là nguyên tắc không để dữ liệu không tin cậy tùy ý quyết định **thư mục làm việc của tiến trình con**. Hãy chọn CWD từ cấu hình tin cậy hoặc tạo per-job directory theo chính sách của server; truyền CWD qua API tạo process thay vì thay đổi thư mục làm việc toàn cục của web server.

Nhưng **CWD không phải sandbox**. Muốn phòng OS command injection hiệu quả, cần kết hợp **API thư viện thay process khi có thể**, **executable tuyệt đối**, **argv không qua shell**, **allowlist file/option**, **môi trường và quyền OS tối thiểu**, **giới hạn tài nguyên**, **quản lý symlink/path traversal** và **kiểm thử hành vi thực tế**.

Bất biến cần giữ: **client chỉ chọn nghiệp vụ được phép; server quyết định chương trình, nơi thực thi, tài nguyên và quyền của tiến trình**. Khi cùng dữ liệu được chuyển sang interpreter khác, bảo vệ phải được áp dụng tiếp theo đúng ngữ cảnh của interpreter đó.

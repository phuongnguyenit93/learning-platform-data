# Path argument validation: kiểm tra đường dẫn an toàn khi truyền vào công cụ dòng lệnh

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **đường dẫn file được truyền như một argument** vẫn có thể gây lỗi bảo mật dù ứng dụng dùng `shell=False` hoặc truyền một danh sách argv tách biệt.
2. Phân biệt **argument/option injection**, **path traversal**, nhầm tài nguyên, **symlink race**, rủi ro từ output path và việc công cụ tự diễn giải đường dẫn như URL, response file hoặc cấu hình.
3. Thiết kế hợp đồng input theo **ID tài nguyên do server quản lý**, phạm vi tenant/owner và thư mục lưu trữ đáng tin; không giao quyền chọn đường dẫn filesystem tự do cho client.
4. Áp dụng kiểm tra kiểu, giới hạn độ dài, canonicalization nhất quán, containment theo **thành phần đường dẫn**, kiểm tra file type và quyền trước khi gọi CLI.
5. Sử dụng đúng cách **absolute executable**, **argv**, dấu kết thúc option `--` khi công cụ hỗ trợ, environment tối thiểu, working directory đáng tin và quyền OS tối thiểu.
6. Phân tích giới hạn của `realpath`/`resolve` trước **TOCTOU**, khác biệt POSIX/Windows và khả năng dùng file descriptor, directory descriptor hoặc staging directory an toàn.
7. Viết và kiểm thử lời gọi Python/Java nhằm giữ dữ liệu, lựa chọn tài nguyên và quyền thực thi ở các ranh giới riêng biệt.

## 1. Vì sao một path argument có thể nguy hiểm?

Khi một ứng dụng chạy công cụ bên ngoài, lập trình viên thường đưa đường dẫn file vào một tham số:

```python
import subprocess

# Đã tránh shell, nhưng filename chưa được xác thực.
subprocess.run(
    ["/usr/bin/sha256sum", user_supplied_filename],
    shell=False,
    check=True,
)
```

Trong trường hợp này không có shell nào phân tích `;` hoặc `&&` để tạo thêm lệnh. Tuy nhiên, **công cụ được gọi vẫn tự phân tích các phần tử argv**. Một chuỗi bắt đầu bằng `-` có thể bị hiểu thành option; một đường dẫn có `../` có thể trỏ ngoài thư mục cho phép; một symlink có thể dẫn đến file khác; tên có cú pháp đặc biệt của tool có thể khiến chương trình mở URL, đọc từ stdin hoặc nạp response file.

**Path argument validation** là tập hợp biện pháp bảo đảm rằng một chuỗi đại diện cho file, thư mục hoặc đầu ra:

- Trỏ đến **đúng loại tài nguyên** mà chức năng cho phép;
- Nằm trong **phạm vi filesystem được kiểm soát**;
- Đã được **người gọi cấp quyền truy cập**;
- Được công cụ đích hiểu như **operand dữ liệu**, không phải option hay cú pháp điều khiển;
- Không thể bị tráo thành đối tượng khác giữa lúc kiểm tra và lúc sử dụng, trong phạm vi threat model đã chọn.

Đây là một chủ đề trong **argument injection**, có liên hệ với **OS command injection** nhưng không hoàn toàn giống shell injection.

## 2. Ba ranh giới cần giữ riêng: shell, argv parser và filesystem

Hãy xem một yêu cầu xử lý ảnh do người dùng gửi:

```mermaid
flowchart TD
    A["HTTP body: fileId / format"] --> B["Parse + validation"]
    B --> C["Authentication + authorization"]
    C --> D["Storage lookup: fileId → server-owned path"]
    D --> E["Đóng gói argv theo hợp đồng CLI"]
    E --> F["Process launcher, shell=False"]
    F --> G["CLI parse options và operands"]
    G --> H["OS mở file / tạo output"]
    H --> I["File đúng quyền và response an toàn"]
```

Ba ranh giới dễ bị bỏ sót:

| Ranh giới | Ai diễn giải? | Lỗi điển hình | Phòng vệ chính |
| --- | --- | --- | --- |
| **Command text → shell** | `sh`, `bash`, `cmd.exe`, PowerShell | Dữ liệu thành toán tử shell | Không dùng shell; dùng API trực tiếp/argv |
| **argv → CLI option parser** | Chính executable đích | Tên file được hiểu thành `--help`, `-o` hoặc cú pháp đặc biệt | Tool-specific argument contract; `--` khi hỗ trợ; allowlist |
| **Path → filesystem object** | OS và filesystem | `../`, symlink, path ngoài tenant, ghi đè file | Storage ID, canonical path containment, quyền, an toàn với race |

Ngay cả khi hai bước đầu an toàn, việc ứng dụng đọc file của tenant khác vẫn là **Broken Object Level Authorization (BOLA/IDOR)**. Ngược lại, một file nằm đúng thư mục cho phép vẫn có thể được CLI coi là **option** nếu tên được truyền sai vị trí.

**Câu hỏi code review quan trọng:** Giá trị này là tên một tài nguyên hay là một đoạn **ngôn ngữ điều khiển** mà công cụ sẽ phân tích? Kiểm tra phải dựa vào **ngữ nghĩa của tool cụ thể**, không chỉ vào kiểu `String`.

## 3. Option injection: tên file trở thành cờ điều khiển

Nhiều công cụ dòng lệnh hỗ trợ option bắt đầu bằng `-` hoặc `--`. Ví dụ người dùng nhập filename:

```text
--help
```

Nếu chương trình gọi:

```python
subprocess.run(
    ["/usr/bin/example-tool", user_filename],
    shell=False,
)
```

thì công cụ có thể hiểu `--help` là yêu cầu hiển thị trợ giúp **thay vì tên file**. Đó là một ví dụ **argument/option injection**: input không tạo thêm argv và không cần shell, nhưng đã thay đổi **vai trò của một đối số** trong grammar của CLI.

Với nhiều công cụ theo quy ước GNU/POSIX, token `--` báo hiệu **hết phần option**, các token sau đó được hiểu như operand:

```text
example-tool -- /srv/app/uploads/--help
             ^^
             ngăn path bị coi là option nếu tool hỗ trợ
```

Ví dụ minh họa với GNU `sha256sum`:

```python
subprocess.run(
    ["/usr/bin/sha256sum", "--", str(trusted_input_path)],
    shell=False,
    check=True,
)
```

Nhưng **`--` không phải phép bảo vệ phổ quát**:

- Một số công cụ **không hỗ trợ** `--` hoặc có cú pháp subcommand lồng nhau.
- Một số tùy chọn nhận chính đường dẫn làm **giá trị của option**; ở vị trí đó `--` có thể không có cùng ý nghĩa.
- Công cụ có thể tự hiểu operand `-` là **stdin/stdout**, `@file` là response file hoặc một string là URL/protocol.
- Có công cụ vẫn nạp config, plugin, hook hay option từ file dữ liệu, môi trường hoặc working directory.
- Trên Windows, một số CLI nhận switch bắt đầu bằng `/` và xử lý tên file khác POSIX.

Do vậy, **đọc đặc tả command-line của executable và phiên bản sẽ chạy** là một phần của kiểm tra bảo mật. Nếu tool không có cách biểu diễn operand an toàn, cân nhắc đổi API hoặc dùng thư viện thay thế.

## 4. Path traversal: một đường dẫn hợp lệ về cú pháp chưa chắc hợp lệ về quyền

Ví dụ ứng dụng lưu file dưới:

```text
/srv/app/uploads/tenant-a/
    photo-001.jpg
    photo-002.jpg
```

Đoạn code sai:

```python
# KHÔNG AN TOÀN: filename do client chọn trực tiếp.
path = "/srv/app/uploads/tenant-a/" + request_json["filename"]
subprocess.run(["/usr/bin/file", path], shell=False)
```

Người dùng có thể gửi tên chứa `..` hoặc một đường dẫn tuyệt đối, tùy cách ứng dụng nối và chuẩn hóa. Hệ điều hành có thể phân giải đường dẫn sang file nằm **ngoài thư mục tenant**.

Một rủi ro khác là **nhầm tiền tố đường dẫn**:

```text
Thư mục được phép:
  /srv/app/uploads/tenant-a

Đường dẫn không được phép nhưng cùng prefix ký tự:
  /srv/app/uploads/tenant-a-backup/private.txt
```

Điều kiện `str(candidate).startswith(str(root))` là **so sánh chuỗi**, không phải containment theo cấu trúc đường dẫn; nó có thể trả đúng với đường dẫn ngoài phạm vi.

Cần kiểm tra **các thành phần đường dẫn** sau khi canonicalize, ví dụ Python `Path.relative_to(...)` hoặc `os.path.commonpath(...)`, Java `Path.startsWith(Path)`. Nhưng kiểm tra path **không thay thế kiểm tra quyền sở hữu đối tượng**, và không tự giải quyết **TOCTOU** khi filesystem có thể bị thay đổi đồng thời.

### Đường dẫn có thể bị diễn giải nhiều lần

Ví dụ request URL có `%2e%2e%2f`, một lớp HTTP có thể decode thành `../`. Nếu service lại tự URL-decode lần nữa, dữ liệu dùng tại filesystem khác với dữ liệu được validate ở lớp trước.

Đặt quy tắc rõ ràng: **parse và decode theo hợp đồng đúng một lần**, kiểm tra giá trị sau parse, không chuyển qua lại giữa dạng raw/decoded tùy từng lớp. Unicode normalization, slash/backslash và case sensitivity cũng phải được đánh giá theo filesystem thực tế; không coi một regex đơn giản có thể đại diện mọi nền tảng.

## 5. Thiết kế input contract: ID tài nguyên thay vì raw filesystem path

Cách dễ kiểm soát nhất là **không cho client gửi đường dẫn filesystem**. Client gửi một **opaque file ID** do service cấp phát:

```json
{
  "fileId": "up_9dbf1ed76d9d42c7",
  "operation": "hash"
}
```

Server thực hiện:

1. Lấy principal từ session/token đã được xác minh.
2. Tra metadata của `fileId` trong storage registry/database.
3. Kiểm tra chủ sở hữu, tenant, trạng thái upload, loại tài nguyên và quyền cho hành động (`files.read`, `files.convert`...).
4. Lấy **storage bucket/key** nội bộ, được hệ thống sinh và ghi trong metadata được bảo vệ.
5. Dựng path dưới storage root đã cấu hình, kiểm tra containment, kiểu file và chính sách symlink.
6. Chuyển path được phê duyệt thành operand cho một **CLI template cố định**.
7. Chạy bằng identity OS, environment và giới hạn tài nguyên thích hợp; chỉ trả kết quả được phép.

```text
Client input          Server-owned metadata            Filesystem
------------          ---------------------            ----------
fileId         -->    owner / tenant / storage_key -->  trusted root + key
                         |
                    authorization
                         |
                    approved path
                         |
                CLI argv operand
```

Không để client chọn `/etc/...`, `C:\Windows\...` hoặc một đường dẫn tương đối tùy ý chỉ vì frontend đã ẩn trường đó.

### Mỗi loại path phải có hợp đồng riêng

| Loại tài nguyên | Input hợp lý | Điều cần kiểm soát |
| --- | --- | --- |
| File upload để đọc | `fileId` | Owner/tenant, tồn tại, file type, size, symlink |
| Ảnh cần tạo thumbnail | `imageId` và format enum | Quyền, decoder an toàn, output do server sinh |
| Report export | `reportId` hoặc request filter đã kiểm tra | Quyền xuất dữ liệu, thư mục đích, không overwrite |
| Thư mục dự án | `workspaceId` | Mapping workspace, quyền và chính sách file bên trong |
| File cấu hình được chọn | Config ID từ allowlist | Không cho client chỉ định đường dẫn config/plugin |
| File archive | Archive ID | Kiểm tra định dạng, nội dung, symlink, kích thước giải nén |

Một `fileId` đúng regex vẫn chưa chứng minh quyền truy cập. Chức năng lookup phải **bắt buộc kiểm tra scope theo principal và action**.

## 6. Quy trình validation cho path argument

Đối với một đường dẫn dùng làm **input file**, nên đi theo trình tự sau:

**Bước A — Xác định ý nghĩa trước khi parse:** Chỉ nhận ID hay tên file? Có được phép thư mục con không? Có cho phép tên chứa dấu cách, dấu chấm, Unicode hoặc dấu gạch đầu không? Có cần Windows không?

**Bước B — Kiểm tra kiểu và giới hạn:** Yêu cầu một string, giới hạn độ dài hợp lý; không chấp nhận array/object thay string; loại bỏ NUL, ký tự điều khiển hoặc các định dạng mà API không hỗ trợ. Đừng tự strip ký tự làm thay đổi tên tài nguyên sau khi kiểm tra.

**Bước C — Giới hạn từ điển hoặc grammar:** Nếu chỉ cho storage key do server sinh, dùng ID/hex token có format cố định. Nếu bắt buộc nhận filename, cần định nghĩa hợp đồng tên file rõ ràng; không lấy regex đó làm biện pháp an ninh duy nhất.

**Bước D — Ánh xạ sang root đáng tin:** Root từ deployment hoặc metadata được phân quyền. Không ghép một absolute path do client gửi, không cho lựa chọn `cwd` tùy ý.

**Bước E — Canonicalize và containment:** Xác minh path nằm trong root theo **các thành phần**, không theo tiền tố chuỗi. Quyết định rõ chính sách symlink và hard link.

**Bước F — Kiểm tra filesystem object:** File tồn tại hay sẽ được tạo? Là regular file hay directory/device/socket? Có vượt giới hạn kích thước không? Có bị sửa đồng thời không?

**Bước G — Kiểm tra authorization:** Đảm bảo principal có quyền với **đối tượng thực tế** được chọn và thao tác yêu cầu. Đừng chỉ so sánh tenant string do client tự khai.

**Bước H — Chuẩn bị giao thức CLI:** Dùng executable absolute, argv không qua shell, option/operand order phù hợp; dùng `--` nếu tool hỗ trợ, kiểm tra mọi special path syntax của công cụ.

**Bước I — Runtime defense:** Working directory đáng tin, environment allowlist, không truyền secret không cần, timeout, stdout/stderr giới hạn, user OS ít quyền, filesystem/network sandbox khi cần.

**Bước J — Kiểm chứng sau thực thi:** Exit code, output type, vị trí file sinh ra, quyền truy cập, không lộ thông tin trong log; cleanup file tạm và xác nhận hành động vẫn thuộc tenant đúng.

Không phải tất cả chức năng đều cần một quy trình nặng như nhau. Tuy nhiên, các bước xác định **đúng tài nguyên, đúng quyền và đúng vai trò argument** phải có trong mọi thiết kế.

## 7. Python: containment bằng Path, không dùng string-prefix

Ví dụ một service có storage key nội bộ là 32 ký tự hex, đặt file trực tiếp dưới thư mục của tenant:

```python
import re
from pathlib import Path

UPLOAD_ROOT = Path("/srv/app/uploads").resolve(strict=True)

def approved_upload_path(tenant_bucket: str, storage_key: str) -> Path:
    # Hai giá trị phải đến từ metadata do server cấp và đã phân quyền.
    if not re.fullmatch(r"[0-9a-f]{32}", tenant_bucket):
        raise ValueError("Bucket metadata không hợp lệ")
    if not re.fullmatch(r"[0-9a-f]{32}", storage_key):
        raise ValueError("Storage key metadata không hợp lệ")

    tenant_root = (UPLOAD_ROOT / tenant_bucket).resolve(strict=True)
    if tenant_root.parent != UPLOAD_ROOT:
        raise PermissionError("Tenant root ngoài phạm vi")

    candidate = tenant_root / storage_key
    real_file = candidate.resolve(strict=True)

    # Tài nguyên phải là con trực tiếp của tenant root.
    if real_file.parent != tenant_root:
        raise PermissionError("File ngoài phạm vi tenant")
    if not real_file.is_file():
        raise ValueError("Không phải regular file")
    return real_file
```

Ưu điểm:

- Client không được tự chọn `tenant_bucket` hay `storage_key`: chúng đến từ bản ghi metadata đáng tin sau authorization.
- Tên được giới hạn thành các thành phần đơn; không thể chứa `../`, slash hoặc dấu gạch đầu.
- `resolve(strict=True)` giúp xử lý đường dẫn thực sự và phát hiện path không tồn tại ở thời điểm kiểm tra.
- So sánh `parent` là so sánh **Path object**, không phải tiền tố chuỗi.

**Giới hạn an toàn:** Đoạn code này là lớp kiểm tra path thông thường, **chưa loại bỏ TOCTOU**. Nếu attacker có quyền thay symlink, rename file hoặc chỉnh sửa storage giữa lúc `resolve` và lúc công cụ mở file, đối tượng có thể thay đổi. Phải kiểm soát quyền ghi của storage, dùng chiến lược handle/file-descriptor hoặc sao chép an toàn sang vùng riêng khi threat model yêu cầu. Đồng thời, hard link đến nội dung nhạy cảm có thể không bị phát hiện chỉ qua `resolve`; quyền tạo hard link, ownership và layout lưu trữ cần được bảo vệ.

Đoạn ví dụ không có principal làm tham số vì **authorization phải diễn ra trước**, tại bước metadata lookup; nếu tái sử dụng helper này trong code, không được bỏ qua kiểm tra đó.

## 8. Python: ưu tiên API đọc file trực tiếp khi có thể

Nếu nhu cầu chỉ là tính SHA-256, không cần tạo process. Với môi trường POSIX hỗ trợ `dir_fd`, có thể mở các thành phần filename từ một **directory descriptor** đã kiểm soát. Cách này giảm race so với kiểm tra path string rồi mở lại theo tên:

```python
import hashlib
import os
import re
import stat

UPLOAD_ROOT = "/srv/app/uploads"  # Root được bảo vệ bởi deployment.

def hash_owned_upload(tenant_bucket: str, storage_key: str) -> str:
    # Caller phải tra metadata và xác minh quyền user trước khi gọi.
    for item in (tenant_bucket, storage_key):
        if not re.fullmatch(r"[0-9a-f]{32}", item):
            raise ValueError("Storage metadata không hợp lệ")

    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    root_fd = os.open(UPLOAD_ROOT, directory_flags)
    try:
        tenant_fd = os.open(
            tenant_bucket, directory_flags, dir_fd=root_fd
        )
        try:
            file_fd = os.open(
                storage_key,
                os.O_RDONLY | os.O_NOFOLLOW,
                dir_fd=tenant_fd
            )
            with os.fdopen(file_fd, "rb") as source:
                info = os.fstat(source.fileno())
                if not stat.S_ISREG(info.st_mode):
                    raise ValueError("Không phải regular file")
                if info.st_size > 50 * 1024 * 1024:
                    raise ValueError("File vượt giới hạn")

                digest = hashlib.sha256()
                total = 0
                while chunk := source.read(64 * 1024):
                    total += len(chunk)
                    if total > 50 * 1024 * 1024:
                        raise ValueError("File thay đổi/vượt giới hạn")
                    digest.update(chunk)
                return digest.hexdigest()
        finally:
            os.close(tenant_fd)
    finally:
        os.close(root_fd)
```

Mẫu trên giả định Python hỗ trợ toán tử walrus (3.8+) và OS có `O_DIRECTORY`, `O_NOFOLLOW`, `dir_fd`; không áp dụng nguyên xi cho Windows. Mỗi thành phần được mở **riêng** dưới directory descriptor đã có, giảm khả năng traversal và symlink swap trong đường đi. `O_NOFOLLOW` áp dụng cho thành phần cuối của mỗi lần `open`; vì thế việc mở từng thư mục một là có chủ đích.

**Không coi mẫu này là sandbox đầy đủ:**

- Các thư mục cha của `UPLOAD_ROOT` phải được quản trị bảo vệ; root tuyệt đối có thể được hệ thống resolve qua các thành phần cha khác.
- Nội dung regular file có thể **bị sửa trong khi đang đọc** nếu người khác có quyền ghi; lưu trữ bất biến, lock hoặc snapshot có thể cần thiết.
- Mount point, bind mount, hard link, inode permissions và policy filesystem có thể ảnh hưởng phạm vi; không chỉ dựa vào tên path.
- Phải kiểm tra quyền người gọi với **record chứa storage metadata** trước khi mở file; ID có format đúng không phải authorization.
- Nếu phải truyền file cho CLI, cần thiết kế tiếp theo để tránh biến một **handle đã được kiểm tra** trở lại thành một path dễ bị tráo. Nhiều tool không nhận file descriptor trực tiếp.

Sử dụng API thư viện phù hợp là cách **loại bỏ hẳn** bề mặt option parsing của CLI khi nghiệp vụ cho phép.

## 9. Python: khi bắt buộc gọi CLI với một file path

Giả sử deployment Linux yêu cầu gọi GNU `sha256sum`, và service có một helper chỉ trả **đường dẫn thực tới file bất biến trong storage chỉ do service ghi** sau authorization. Khi đó launcher có thể là:

```python
import re
import subprocess
from pathlib import Path

SHA256SUM_BIN = "/usr/bin/sha256sum"
WORK_DIR = "/srv/app/work"

def digest_with_cli(approved_file: Path) -> str:
    # approved_file là path do service tra và phân quyền từ storage registry.
    # Storage phải không cho user khác thay file giữa lookup và CLI open.
    if not approved_file.is_absolute() or not approved_file.is_file():
        raise ValueError("File không hợp lệ")

    child_env = {
        "LANG": "C",
        "LC_ALL": "C",
        "HOME": "/nonexistent",
    }

    result = subprocess.run(
        [SHA256SUM_BIN, "--", str(approved_file)],
        shell=False,
        env=child_env,
        cwd=WORK_DIR,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    token = result.stdout.split(maxsplit=1)[0]
    if not re.fullmatch(r"[0-9a-fA-F]{64}", token):
        raise RuntimeError("CLI trả digest không hợp lệ")
    return token.lower()
```

Ở đây:

- `SHA256SUM_BIN` là executable absolute **đã xác minh ở deployment**.
- `["/usr/bin/sha256sum", "--", path]` tách từng argv; GNU `sha256sum` hỗ trợ `--` kết thúc option.
- `approved_file` **không được lấy nguyên văn từ request**. Nó là kết quả của lookup metadata, authorization và xác minh path trên storage không bị sửa tùy ý.
- `env` không kế thừa secret của web process; `cwd` không do client chọn.
- `stdin` bị đóng và execution có timeout; output được kiểm tra theo hợp đồng digest.

Đây là **mẫu launcher minh họa**, không phải hàm độc lập tự giải quyết TOCTOU. Kiểm tra `is_file()` trong hàm không làm cho file path trở thành bất biến. Khi attacker có thể sửa filesystem đồng thời, cần file handle hoặc **staging copy có kiểm soát** trong thư mục riêng không cho attacker ghi, trước khi đưa path cho CLI. Đối với output không giới hạn, `capture_output=True` có thể ngốn RAM và phải thay bằng streaming/giới hạn output.

## 10. Java: Paths, toRealPath và ProcessBuilder

Với Java, `Path` giúp phân biệt các **thành phần đường dẫn**, còn `ProcessBuilder` xây argv mà không tự yêu cầu shell:

```java
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Map;

public final class CheckedPathRunner {
    public static void inspectFile(
            String authorizedBucket, String storageKey) throws Exception {
        // authorizedBucket/storageKey phải đến từ registry đã phân quyền.
        if (!authorizedBucket.matches("[0-9a-f]{32}")
                || !storageKey.matches("[0-9a-f]{32}")) {
            throw new IllegalArgumentException("Metadata không hợp lệ");
        }

        Path root = Paths.get("/srv/app/uploads").toRealPath();
        Path tenantRoot = root.resolve(authorizedBucket).toRealPath();
        if (!tenantRoot.getParent().equals(root)) {
            throw new SecurityException("Root tenant không hợp lệ");
        }

        Path candidate = tenantRoot.resolve(storageKey);
        Path realFile = candidate.toRealPath();
        if (!realFile.getParent().equals(tenantRoot)
                || !Files.isRegularFile(realFile, LinkOption.NOFOLLOW_LINKS)) {
            throw new SecurityException("File ngoài phạm vi");
        }

        ProcessBuilder builder = new ProcessBuilder(
            "/usr/bin/sha256sum", "--", realFile.toString()
        );
        builder.directory(Paths.get("/srv/app/work").toFile());
        Map<String, String> env = builder.environment();
        env.clear();
        env.put("LANG", "C");
        env.put("LC_ALL", "C");
        env.put("HOME", "/nonexistent");

        // Chỉ minh họa dựng ProcessBuilder, quản lý I/O/timeout
        // và kiểm tra exit code phải được triển khai ở lớp executor.
        Process process = builder.start();
        process.getOutputStream().close();
        // Ví dụ không xử lý stdout/stderr: không dùng nguyên xi trong production.
        process.waitFor();
    }
}
```

**Lưu ý quan trọng:** `toRealPath()` chuẩn hóa theo filesystem ở thời điểm gọi và theo mặc định theo symbolic links; nó **không** cố định inode sau khi trả về. Java `Path.startsWith(Path)` làm việc theo **thành phần đường dẫn**, khác với `String.startsWith(...)`. Ví dụ dùng so sánh parent vì storage key được thiết kế là **một thành phần duy nhất**, không chứa thư mục con.

Trong code production, bắt buộc xử lý stdout/stderr với giới hạn, timeout, exit status, cleanup, thread interruption và quyền OS. Với Java NIO, `SecureDirectoryStream` có thể hỗ trợ thao tác tương đối với directory handle trên provider/filesystem phù hợp; không được mặc định tất cả hệ điều hành hoặc filesystem đều hỗ trợ.

Nếu cùng code chạy trên Windows, đường executable, home, temp, path interpretation và cách gọi file batch cần được thiết kế lại theo nền tảng; không bê nguyên `/usr/bin/sha256sum` sang máy Windows.

## 11. Windows: drive, UNC, reparse point và ký tự đặc biệt

Trên Windows, những mẫu path có ý nghĩa khác POSIX:

```text
C:\data\reports\file.txt             Absolute path có drive
\\server\share\folder\file.txt       UNC path
..\..\secret.txt                      Relative traversal
C:relative\file.txt                  Drive-relative path
file.txt:alternate_stream            NTFS alternate data stream (trên nơi hỗ trợ)
\\?\C:\path\file.txt                  Extended-length path syntax
```

Ứng dụng không được tự coi mọi chuỗi chứa dấu `\` là “đã được escape” hoặc tự thay toàn bộ backslash thành slash rồi kết luận an toàn. Trên Windows:

- **Drive-relative path** như `C:foo` không giống đường dẫn tuyệt đối `C:\foo`; cách resolve có thể phụ thuộc current directory theo drive.
- **UNC path** có thể trỏ tới network share và tạo truy cập ngoài phạm vi mong đợi.
- **Reparse point/junction/symlink** có thể chuyển hướng truy cập qua thư mục khác; chỉ kiểm tra chuỗi path là chưa đủ.
- NTFS có thể hỗ trợ **alternate data stream**, làm thay đổi ý nghĩa một tên chứa dấu `:`.
- Một số filesystem và API xử lý khác nhau với **case**, dấu chấm/khoảng trắng cuối tên, reserved device names và đường dẫn có tiền tố đặc biệt.
- Windows native process nhận command line theo các quy tắc phân tách/quoting khác argv kiểu POSIX; các launcher/runtime có cách chuyển danh sách argument thành command line riêng.
- `.bat` hoặc `.cmd` có thể bị phân tích qua command processor; `shell=False` trong một thư viện không bảo đảm mọi trường hợp script được đối xử như executable native an toàn.
- Một số CLI dùng `/option` thay vì `-option`; dấu `--` không phải quy tắc chung.

Vì vậy, khi hỗ trợ Windows, **ưu tiên opaque storage IDs**, dùng `Path`/Windows API để xác thực đường đi theo chính sách, kiểm tra reparse points và chọn executable `.exe` đã kiểm soát. Viết test riêng cho drive-relative, UNC, ADS, path dài và option syntax của từng tool.

Không dùng một regex dành cho POSIX làm **tiêu chuẩn an ninh độc nhất** trên Windows.

## 12. TOCTOU, symlink và hard link: path đúng lúc kiểm tra có thể sai lúc dùng

`TOCTOU` (*time-of-check to time-of-use*) là khoảng cách giữa **kiểm tra đường dẫn** và **mở file thực tế**:

```mermaid
sequenceDiagram
    participant App as Web service
    participant FS as Filesystem
    participant A as Actor có quyền ghi
    participant Tool as CLI process
    App->>FS: resolve(path), is_file(), kiểm tra root
    FS-->>App: Hiện tại hợp lệ
    A->>FS: Thay symlink/rename file trong vùng writable
    App->>Tool: argv chứa path đã kiểm tra
    Tool->>FS: open(path)
    FS-->>Tool: Có thể là đối tượng khác
```

Các tình huống cần phân biệt:

- **Symlink traversal:** symlink trỏ ngoài allowed root. `resolve` có thể phát hiện tại một thời điểm, nhưng nếu bị đổi ngay sau đó thì kiểm tra cũ không còn hiệu lực.
- **Symlink race:** attacker thay link giữa validation và open.
- **Hard link:** cùng một inode có thể xuất hiện dưới tên khác; `realpath` không chứng minh file thuộc đúng chủ sở hữu.
- **Directory replacement:** một thành phần thư mục trung gian bị rename hoặc đổi mount.
- **Concurrent write:** process đọc đúng inode nhưng nội dung bị sửa đồng thời.
- **Output race:** file output chưa tồn tại lúc kiểm tra nhưng được attacker tạo trước khi tool ghi.

Biện pháp theo mức độ:

1. Thiết kế storage directory và metadata **không cho client tùy ý tạo symlink, hard link hoặc rename file**; sử dụng upload service với file key do server sinh.
2. Nếu xử lý trực tiếp trong cùng process, ưu tiên **file descriptor** được mở tương đối với directory descriptor và flags chống symlink phù hợp; kiểm tra bằng `fstat` sau khi mở.
3. Trên Linux, một số giải pháp dùng `openat2` với flags như `RESOLVE_BENEATH`, `RESOLVE_IN_ROOT` hoặc `RESOLVE_NO_SYMLINKS` theo chính sách và kernel hỗ trợ. Cần thao tác đúng API và test platform, không giả định có ở mọi hệ điều hành.
4. Nếu CLI chỉ nhận path, cân nhắc **copy dữ liệu vào staging directory riêng** bằng luồng đọc có kiểm soát, rồi cho CLI đọc bản staging bất biến, chỉ writable bởi helper/service đáng tin.
5. Đối với dữ liệu có tính nhạy cảm cao, dùng **sandbox hoặc service riêng** có filesystem view giới hạn. Không dựa vào việc “đã gọi `realpath`” làm lớp cách ly duy nhất.
6. Kiểm tra authorization cả tại thời điểm cấp metadata và tại lúc thực hiện hành động theo chính sách; không để thay đổi owner/tenant làm cache quyền trở nên sai.

Quyền của OS là nền tảng: nếu service chạy với quyền đọc toàn hệ thống, một lỗi path vẫn có thể đọc dữ liệu ngoài dự kiến. Chạy helper bằng identity ít quyền và mount chỉ những thư mục cần thiết giúp giảm tác động.

## 13. Đầu vào và đầu ra cần được kiểm tra khác nhau

**Input path** thường phải trỏ tới một file đã tồn tại. **Output path** thường là file chuẩn bị được tạo. Áp cùng một cách kiểm tra cho hai tình huống có thể sai.

### 13.1. Input file

- Xác minh metadata và quyền đọc của principal.
- Chỉ chấp nhận loại file theo contract (regular file/allowed MIME/format; kiểm tra nội dung thực tế khi cần).
- Giới hạn kích thước file, số lượng trang/khung ảnh, thời gian và mức dùng tài nguyên của parser.
- Nếu cho phép symlink, cần policy rõ về đích; nếu không, phải chặn cả đường symlink và race phù hợp.
- Không để tên file được hiểu thành option, URL, stdin hoặc cấu hình lệnh.

### 13.2. Output file

Không cho client tự chọn đích như `../../other-tenant/report.pdf`. Nên để server tạo output key duy nhất:

```python
import os
import secrets

# OUTPUT_DIR phải là thư mục riêng được cấp quyền và không cho client ghi.
output_name = secrets.token_hex(16) + ".pdf"
fd = os.open(
    output_name,
    os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
    0o600,
    dir_fd=output_dir_fd,
)
# fd đã mở độc quyền. Ghi qua fd hoặc tổ chức CLI/staging sao cho
# công cụ không mở lại một path có thể bị kẻ khác tráo.
```

Ví dụ dựa trên POSIX có `dir_fd` và `O_NOFOLLOW`. Nếu đóng fd rồi đưa lại filename cho CLI mở bằng quyền cao, cần xác định rõ **ai có thể thay file giữa hai lần mở**. Với tool chỉ có output path, có thể cho chạy trong directory riêng có quyền `0700`, tên output do server tạo, sau đó xác minh file kết quả trước khi publish/download.

Một số CLI tự ghi đè output khi file đã tồn tại; nhiều tool còn cho phép chọn output path qua option. Khi đó ứng dụng phải xác định rõ **no-overwrite/atomic create** và có thể cần chạy CLI trong sandbox không thể ghi ngoài vùng staging.

### 13.3. Archive là tập hợp nhiều path

Với ZIP/TAR, rủi ro không chỉ ở path của file archive truyền cho CLI. **Tên file bên trong archive** cũng có thể chứa `../`, absolute path, symlink hoặc hard link. Nếu giải nén, kiểm tra từng entry theo namespace của archive, không chỉ filename ngoài; đặt giới hạn số file, tổng dung lượng giải nén, loại entry và quyền ghi.

Dấu `--` trước path archive **không phòng được Zip Slip** trong archive entry. Đây là một lớp kiểm soát filesystem khác cần áp dụng song song.

## 14. Cú pháp đặc biệt của tool: không phải mọi operand là file thường

Một số công cụ có các quy ước riêng:

| Dạng input | Có thể được hiểu là gì | Cách xử lý |
| --- | --- | --- |
| `-` | stdin/stdout thay vì filename | Không cho dùng nếu hợp đồng chỉ cho file; kiểm tra tài liệu tool |
| `--help`, `-o` | Option của CLI | Dùng `--` khi hỗ trợ; chỉ chấp nhận operand hợp lệ |
| `@file` | Response file hoặc danh sách argument ở một số công cụ | Không cho client chọn; kiểm soát grammar của tool |
| `http://...`, `file:...` | URL/protocol input trong một số media/tool | Giới hạn protocol, network và file access |
| `../name` | Relative traversal | Server-owned mapping + containment |
| `/absolute/path` | File ngoài root nếu caller tự chọn | Không nhận raw absolute path từ client |
| `*.png` | Glob pattern nếu qua shell hoặc tool tự glob | Không cho shell expand; hiểu tool-specific glob |
| `.toolconfig` hoặc config path | Cấu hình, plugin hoặc hook | Cố định config do server quản lý, tắt tính năng ngoài nhu cầu |
| Path chứa newline/control | Có thể làm hỏng log/parser hoặc UI | Giới hạn input và encode đúng khi log |
| Archive entry `../../x` | Thoát thư mục đích lúc giải nén | Validate từng entry và xử lý symlink/hard link |

Hai cách làm sai phổ biến:

**Thứ nhất:** “Miễn là `shell=False` thì mọi giá trị argv đều an toàn”. Sai: CLI tự phân tích option và các protocol, file paths có thể trỏ ra ngoài quyền.

**Thứ hai:** “Chỉ cần thêm `--` là đã giải quyết mọi lỗi path”. Sai: `--` chỉ tác động tới option parser của những tool hỗ trợ; nó không chặn traversal, symlink, file ownership, response-file semantics ở nơi khác hay việc công cụ xử lý dữ liệu nguy hiểm.

## 15. Authentication, authorization và least privilege

Giả sử tên file đã được canonicalize đúng và đưa vào argv dưới dạng operand hợp lệ:

```text
/srv/app/uploads/tenant-b/statement.pdf
```

Nếu người dùng đang ở tenant A mà backend vẫn xử lý file của B, hệ thống có lỗi **authorization**, không nhất thiết có shell hoặc argument injection. Không có cơ chế `realpath` hay `--` nào tự chứng minh user A có quyền xem file của B.

Cần kiểm tra:

- **Principal:** định danh người dùng hoặc dịch vụ lấy từ token/session đã xác minh.
- **Tài nguyên:** `fileId` có thuộc principal, tổ chức hoặc phạm vi chia sẻ được phép?
- **Hành động:** được xem, sửa, chuyển đổi, export, xóa hay thay thế file?
- **Trạng thái:** upload đã hoàn tất/được quét? File còn hợp lệ? Người dùng đã bị thu hồi quyền chưa?
- **Output:** file kết quả có bị publish sang người khác hoặc lưu trong thư mục chung không?

Với helper có quyền OS rộng, một lỗi authorization có thể gây hậu quả lớn hơn. Tách runtime identity, giới hạn thư mục được mount, quyền ghi và network giúp giảm blast radius. Nếu có nhiều tenant nhạy cảm, đánh giá cách ly tiến trình hoặc storage riêng theo yêu cầu nghiệp vụ.

**Không chuyển quyền từ client qua path.** Header `X-Tenant-Id` hoặc một thư mục `tenant-admin` do người dùng chỉ định không phải bằng chứng quyền.

## 16. Kiểm thử path argument validation

Kiểm thử trên môi trường được phép, với filesystem giả lập, hai tenant có file riêng và executable test nhỏ. Không chạy payload gây hại trên hệ thống thật. Kiểm tra cả **argv**, **filesystem object thực sự được mở**, **quyền** và **output sau thực thi**.

| Ca thử | Đầu vào / điều kiện | Kỳ vọng |
| --- | --- | --- |
| File hợp lệ | `fileId` của người gọi | Xử lý đúng file trong tenant |
| File của người khác | User A gửi `fileId` thuộc B | Bị từ chối trước khi spawn |
| ID sai kiểu | Object/array/null thay string | Runtime validation từ chối |
| ID vượt độ dài | ID cực dài | Từ chối theo giới hạn |
| Dấu gạch đầu | Filename `--help` | Không được hiểu thành option |
| Operand `-` | Filename chỉ có `-` | Không bị chuyển thành stdin ngoài ý muốn |
| Dấu cách và nháy | Tên file có whitespace, dấu nháy | Là một argument; không shell interpretation |
| Semicolon hoặc ký tự shell | `;`, `&`, `|` trong tên | Không tạo command mới; xử lý theo filename policy |
| Traversal | `../` hoặc `..\\` | Không thể ra ngoài root |
| Absolute path | User gửi `/etc/...` hoặc `C:\\...` | Không được chọn path ngoài registry |
| Prefix confusion | `tenant-a-backup` | Không được coi là nằm trong `tenant-a` |
| Path đã URL encode | `%2e%2e%2f` qua request | Decode/validate nhất quán, không traversal |
| Symlink ra ngoài root | File là link trỏ ngoài | Bị từ chối hoặc không truy cập ngoài phạm vi |
| Symlink race | Thay link giữa check và open | Cơ chế fd/staging/OS isolation giữ đúng đối tượng |
| Hard link | Link tới inode không được phép | Quyền/mô hình storage không cho truy cập sai |
| Directory thay file | Đối tượng là thư mục | Từ chối nếu contract cần regular file |
| Device/FIFO/socket | Đối tượng không phải file thường | Từ chối, không bị treo hoặc đọc thiết bị |
| File thay đổi khi đọc | Concurrent writer | Hành vi theo policy bất biến/lock/snapshot |
| Output trùng | File kết quả đã tồn tại | Không ghi đè ngoài chính sách |
| Output path khác tenant | Gửi đích của B | Không thể ghi ngoài vùng được phép |
| Archive entry traversal | Tên file bên trong ZIP/TAR chứa `../` | Không giải nén vượt root |
| Response-file syntax | Operand bắt đầu bằng `@` ở tool có hỗ trợ | Không bị nạp thành danh sách argument |
| Network/protocol input | Công cụ hỗ trợ `http:` nhưng task chỉ cho local file | Bị chặn bởi contract/sandbox |
| Binary bị thay | Đường executable nằm trong thư mục writable | Triển khai kiểm soát quyền và version |
| Timeout/output lớn | Helper treo hoặc in quá nhiều | Bị giới hạn, cleanup đúng |
| Windows | UNC, drive-relative, ADS, junction | Không thoát storage hoặc đổi vai trò operand |

### Test xác nhận argv và executable

Một test helper an toàn có thể ghi ra **số lượng argument, loại command được chọn và mã operation**, nhưng không cần in password hoặc nội dung file nhạy cảm:

```text
Expected:
  executable = /usr/bin/sha256sum
  argc       = 2
  argv[0]    = --
  argv[1]    = /srv/app/uploads/<tenant-bucket>/<file-key>

Không được:
  executable = giá trị do request gửi
  argv       = chuỗi command bị shell phân tách
  argv[1]    = đường dẫn của tenant khác
```

Ngoài test launcher, cần integration test với file thật và metadata A/B. Nếu test chỉ bị `404` vì ID không tồn tại, chưa chứng minh authorization; hãy tạo file của B thực sự tồn tại và xác minh A không thể đọc/ghi nó.

Test TOCTOU đòi hỏi môi trường có quyền thay đổi filesystem và cơ chế đồng bộ giả lập; mục tiêu là phát hiện **mô hình không an toàn**, không phải tạo race nguy hiểm trên production.

## 17. Checklist code review cho path arguments

Khi thấy `subprocess`, `ProcessBuilder`, `exec` hoặc tương đương, hãy hỏi:

1. Chức năng có thể dùng API thư viện thay CLI không?
2. Executable có là **absolute path đáng tin**, thuộc package/version đã kiểm soát không?
3. Launcher có bỏ shell hoàn toàn không? Nếu có shell, vì sao và input được cách ly khỏi command text thế nào?
4. Input có phải **opaque resource ID** hay raw path? Nếu raw path, tại sao nghiệp vụ cần quyền đó?
5. Principal và quyền hành động trên object đã được xác minh **trước khi spawn** chưa?
6. Storage key/path có từ registry đáng tin, có kiểm tra kiểu/độ dài/format không?
7. Có dùng string `startswith` thay containment theo Path components không?
8. Có cơ chế xử lý symlink, hard link, directory rename và TOCTOU theo threat model không?
9. Có chặn việc operand thành option, stdin, response-file hoặc URL/protocol theo tool không?
10. `--` có thực sự được tool/phiên bản hỗ trợ không, đặt đúng vị trí không?
11. `cwd`, `HOME`, `PATH`, `TMPDIR`, plugin/config có do server kiểm soát không?
12. Child environment có dùng allowlist và loại secret không cần không?
13. Input/output file có bị giới hạn type, size và phạm vi quyền?
14. Nếu có archive extraction, kiểm tra từng entry và chống zip-slip, decompression bomb chưa?
15. Có timeout, resource limits, bounded output, xử lý exit code, log an toàn và cleanup không?
16. Có test chạy trên OS, filesystem, CLI version thực tế, kể cả Windows nếu hỗ trợ không?

Một API nội bộ hẹp như `hashUpload(authorizedFileId)` hoặc `renderThumbnail(authorizedImageId)` dễ kiểm toán hơn nhiều so với `executeTool(program, arguments, paths)` cho phép caller quyết định cấu trúc lệnh và tài nguyên tùy ý.

## 18. Tình huống thực hành: xuất ảnh thumbnail theo fileId

Một API nhận request:

```json
{
  "tenantId": "tenant-b",
  "fileName": "../tenant-b/private.png",
  "output": "../../public/result.png",
  "format": "png"
}
```

Backend có code:

```python
# KHÔNG AN TOÀN — minh họa lỗi path, option, quyền và output.
input_path = "/srv/app/uploads/" + body["tenantId"] + "/" + body["fileName"]
output_path = "/srv/app/output/" + body["output"]
subprocess.run([
    "image-tool", input_path, "-o", output_path
], shell=False, check=True)
```

Developer cho rằng code an toàn vì không dùng `shell=True`.

**Yêu cầu:** xác định lỗi, thiết kế luồng sửa và đề xuất kiểm thử xác nhận đúng quyền.

**Gợi ý đáp án:**

1. **Không có shell injection trực tiếp** trong mẫu argv, nhưng điều đó không chứng minh toàn bộ lệnh an toàn. `image-tool` được tìm theo tên, có thể phụ thuộc PATH/config; file path có thể bị phân tích như option hoặc protocol theo tool.
2. `tenantId` và `fileName` của client đang quyết định đường filesystem. User có thể thử traversal hoặc chọn tenant khác; cần **fileId do server cấp**, lookup metadata và kiểm tra principal có quyền `files.convert` đối với file đó.
3. `output` không được cho caller chọn raw path. Server tạo output ID/filename ngẫu nhiên dưới thư mục staging riêng, không cho ghi đè hoặc publish file của tenant khác.
4. Chọn **executable absolute** được triển khai đáng tin; dùng argv đúng cấu trúc, cờ `--` nếu tool hỗ trợ và đúng nơi. Không mặc định phần tử sau `-o` luôn an toàn khi công cụ có cú pháp đặc biệt.
5. Kiểm tra content/size thật của file, extension/MIME theo chính sách, không chỉ tin `format="png"`; chọn output format qua enum do server quản lý.
6. Xác minh symlink, hard link, race và bất biến dữ liệu. Nếu storage có thể bị user chỉnh sửa đồng thời, đưa input qua file handle/staging có kiểm soát hoặc sandbox.
7. Chạy child bằng quyền OS, environment, working directory, CPU/memory/time và network tối thiểu; không kế thừa credential của backend khi không cần.
8. Sau xử lý, xác minh output thuộc đúng workspace/tenant và chỉ trả download link theo quyền; không log raw stderr hoặc secret.
9. Kiểm thử file của tenant B khi principal chỉ thuộc A; filename có `..`, leading `-`, URL, symlink, output trùng, file khổng lồ, tool timeout và các path Windows nếu hỗ trợ.

Thiết kế ở mức kiến trúc:

```text
POST /thumbnails { fileId, format }
  -> parse format enum
  -> authenticate principal
  -> authorize files.convert trên fileId
  -> metadata lookup tới server-owned immutable storage
  -> open/verify file theo policy
  -> chọn absolute trusted executable hoặc image library
  -> tạo staging input/output riêng, file keys do server sinh
  -> argv là những thành phần đã xác định; tool-specific option contract
  -> environment allowlist + least-privilege runtime + timeout
  -> kiểm tra output, lưu metadata/owner, audit
  -> trả response chỉ có ID hoặc URL được kiểm soát quyền
```

Nếu ứng dụng sử dụng một thư viện xử lý ảnh đáng tin, **không spawn CLI** có thể giảm hẳn một số bề mặt argument injection; tuy nhiên parser của thư viện vẫn cần giới hạn dữ liệu và tài nguyên.

## Ghi nhớ

**Path argument validation bảo vệ ranh giới giữa giá trị đường dẫn, option parser của CLI và tài nguyên filesystem thực tế.** Dùng `shell=False` và danh sách argv là cần thiết nhưng **chưa đủ**: phải bảo đảm input không được hiểu thành option/response file/protocol, đường dẫn không vượt root hoặc theo symlink ngoài ý muốn, và principal có quyền trên file thực sự được chọn. Ưu tiên **opaque file ID + metadata được phân quyền**, executable absolute, option contract cụ thể, environment tối thiểu, working directory đáng tin và helper ít quyền. Canonicalization, containment theo thành phần, file descriptor hoặc staging có kiểm soát giúp giảm traversal và TOCTOU. Kiểm tra output và archive entries riêng; kiểm thử trên OS và công cụ thật để chứng minh dữ liệu không biến thành quyền điều khiển hoặc truy cập sai tài nguyên.


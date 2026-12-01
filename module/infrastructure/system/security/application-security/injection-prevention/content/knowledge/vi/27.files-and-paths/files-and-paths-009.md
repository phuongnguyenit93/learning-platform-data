# Safe temporary path: tạo và sử dụng đường dẫn tạm an toàn

## 1. Vì sao đường dẫn tạm có thể trở thành lỗ hổng bảo mật?

Ứng dụng thường cần một nơi lưu tạm để xử lý tệp được upload, kết xuất báo cáo, giải nén tài liệu, chuyển đổi ảnh/video, tạo bản sao trung gian hoặc giao tiếp với một công cụ bên ngoài. Khi đó, lập trình viên có thể nghĩ rằng một tên file tạm chỉ là **chi tiết triển khai**, không cần thiết kế bảo mật.

Trên thực tế, một **temporary path** là tên một đối tượng trong filesystem; nó chịu ảnh hưởng của **quyền truy cập, đường dẫn cha, symbolic link, tên trùng, thời điểm tạo, vòng đời và quyền của tiến trình**. Nếu đường dẫn được dự đoán trước hoặc tạo trong thư mục mà tác nhân khác có thể ghi, ứng dụng có thể vô tình đọc, ghi đè, xóa hoặc xử lý **đối tượng không phải do mình tạo**.

Ví dụ có vấn đề:

~~~python
# KHÔNG AN TOÀN: file tạm có tên dự đoán được.
from pathlib import Path

def save_preview_unsafe(request_id: str, content: bytes):
    path = Path("/tmp") / ("preview-" + request_id + ".bin")
    path.write_bytes(content)
    return path
~~~

Đoạn mã trên có nhiều vấn đề độc lập:

- Tên được ghép từ `request_id`, có thể do client chọn hoặc có thể dự đoán.
- `/tmp` thường là vùng dùng chung trên POSIX; **không phải ai cũng được đọc file của nhau**, nhưng có thể có tác nhân khác được phép tạo entry trong thư mục này.
- `write_bytes` mở file theo cơ chế có thể **ghi đè file đã tồn tại**, tùy hệ điều hành/quyền.
- Nếu đường dẫn tồn tại dưới dạng **symlink**, việc mở có thể đi theo link tới mục tiêu khác.
- Không có chính sách xóa file hoặc giữ quyền sở hữu trong suốt quá trình xử lý.
- Không có hạn chế dung lượng, quyền theo tenant hoặc kiểm tra dữ liệu sau khi ghi.

**Safe temporary path** không đơn thuần là chọn một chuỗi tên khó đoán. Đây là quá trình **tạo đối tượng tạm bằng thao tác nguyên tử**, giữ **quyền và ranh giới thư mục**, sử dụng đúng **file handle**, kiểm soát dữ liệu và bảo đảm **cleanup** theo lifecycle.

Bài **“Safe temporary path”** thuộc chương **“File và path”** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải thành cú pháp thực thi hoặc lệnh/truy vấn: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Ở đây ranh giới cần bảo vệ là **dữ liệu đường dẫn → filesystem namespace → thao tác đọc/ghi/chạy/xóa**; một tên file không đáng tin không được biến thành quyền lựa chọn đối tượng filesystem bên ngoài phạm vi cho phép.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **temporary filename**, **temporary file**, **temporary directory** và **file descriptor/handle**.
2. Giải thích lỗi **predictable temporary name**, symlink/hard-link attacks, TOCTOU và path traversal.
3. Biết vì sao **kiểm tra tồn tại rồi tạo file** không phải thao tác an toàn.
4. Dùng các API chuyên dụng như Python `tempfile`, Node.js `fs.mkdtemp`, Go `os.CreateTemp`/`os.MkdirTemp` và Java NIO.
5. Hiểu quyền POSIX `0700`/`0600`, ACL Windows, shared temp, containers và network filesystems.
6. Kiểm soát đường dẫn, tên file và nội dung từ user **theo context**.
7. Thiết kế lifecycle tệp tạm: tạo, ghi, xử lý, công bố kết quả, dọn dẹp khi lỗi và khi crash.
8. Viết kiểm thử về path collision, symlink, cleanup, permissions và concurrency mà không tác động dữ liệu thật.

## 2. Temporary path khác temporary file như thế nào?

Bốn khái niệm thường bị dùng lẫn:

| Khái niệm | Ý nghĩa | Rủi ro nếu hiểu nhầm |
| --- | --- | --- |
| **Path string** | Một tên như `/tmp/job-123/output.csv` | Tên có thể chưa tồn tại hoặc trỏ tới đối tượng khác vào thời điểm sử dụng |
| **Temporary file** | Một file đã **được tạo** bởi filesystem | Quyền, nội dung và handle cần được kiểm soát |
| **Temporary directory** | Thư mục dành cho tập file trung gian | Nếu private, giúp giảm rủi ro can thiệp từ tiến trình khác |
| **File descriptor/handle** | Đối tượng đang mở do OS cấp | Gắn với file đã mở; tránh phải phân giải lại tên ở một số thao tác |
| **File ID/inode** | Định danh filesystem theo nền tảng | Khác tên đường dẫn, có thể cần khi xác minh cùng đối tượng |
| **Temporary object lifecycle** | Thời gian tồn tại và ownership | Rò rỉ dữ liệu, file tồn lưu, xóa nhầm |

Một phương thức **“generate temporary filename”** chỉ trả về chuỗi tên có thể **chưa tạo file**. Nếu code sau đó gọi `open(path, "w")`, có **khoảng thời gian giữa chọn tên và thực sự tạo** để tiến trình khác chiếm tên.

Ngược lại, API **“create temporary file”** đúng chuẩn thường **chọn tên không trùng và tạo file ngay trong cùng thao tác có bảo vệ collision**, rồi trả về handle/path.

**Ưu tiên file handle được tạo thành công thay vì một path string chưa có đối tượng.**

## 3. Mô hình trust boundary

~~~mermaid
flowchart TD
    A["Request / upload / tên file từ user"] --> B["Schema + size + authorization"]
    B --> C{"Có thật sự cần file tạm?"}
    C -->|Không| D["In-memory/streaming, hạn chế buffer"]
    C -->|Có| E["Private trusted temp root"]
    E --> F["Secure create: tempfile,<br/>mkdtemp, CreateTemp, CREATE_NEW"]
    F --> G["OS file handle + permissions"]
    G --> H["Xử lý dữ liệu theo loại file"]
    H --> I{"Kết quả cần lưu lâu dài?"}
    I -->|Không| J["Đóng handle + cleanup"]
    I -->|Có| K["Validate output + authorization<br/>atomic publish phù hợp"]
    K --> J
    L["User path / predictable name"] -. "Không ghép thành temp destination" .-> F
    M["Quotas + TTL + job isolation + audit"] -.-> E
    M -.-> H
~~~

Trong sơ đồ, **người dùng được quyền cung cấp nội dung** và, nếu nghiệp vụ cho phép, **chọn một ID/preset**. Nhưng **người dùng không nên tự quyết định đường dẫn tạm tuyệt đối mà tiến trình có đặc quyền sẽ ghi/xóa**.

## 4. Những điều kiện tạo nên một temporary path an toàn

Một cơ chế tạo temp file/dir tốt thường có:

1. **Base directory đáng tin**: đường dẫn cha là vùng có chính sách sở hữu/quyền rõ ràng.
2. **Unique name generation**: tránh tên trùng giữa requests, processes và tenants.
3. **Atomic creation**: tên được chọn **và file được tạo** bằng API có chống collision; không dùng `exists()` rồi `open()`.
4. **Quyền tạo ban đầu phù hợp**: trên POSIX thường `0600` cho file và `0700` cho thư mục private; không dựa vào `chmod` sau khi mở công khai.
5. **Không follow symlink ngoài ý định**: đặc biệt nếu thao tác trên thư mục mà tác nhân khác có thể ghi.
6. **File handle lifecycle**: đóng handle đúng thời điểm, tránh mở lại bằng tên không tin cậy khi không cần.
7. **Chính sách names/paths**: tên user upload không được trực tiếp quyết định filesystem location.
8. **Resource bounds**: số file, tổng bytes, thời gian tồn tại và CPU của tác vụ.
9. **Cleanup đáng tin**: lỗi/timeout/cancel/crash đều có cơ chế xử lý.
10. **Tách phạm vi đặc quyền**: tiến trình xử lý data untrusted dùng identity và storage scope tối thiểu.

Không phải ứng dụng nào cũng cần tự triển khai tất cả: **API temp file chuẩn của ngôn ngữ** và private job directory thường giải quyết nhiều vấn đề tốt hơn code tự xây.

## 5. Predictable names: lỗi kinh điển

Ví dụ:

~~~text
/tmp/report.csv
/tmp/upload-1234.bin
/tmp/convert-20261130.pdf
/tmp/app-process-4321.log
~~~

Tên file dựa vào timestamp, PID, request ID tuần tự hoặc chuỗi cố định **có thể dễ đoán**. Trong thư mục shared writable, một tài khoản khác có thể tạo một entry với tên đó trước khi ứng dụng sử dụng.

### 5.1. Vì sao PID và timestamp không đủ?

- PID thường có phạm vi số hữu hạn và có thể đoán.
- Timestamp có độ phân giải và khả năng đoán cao.
- Counter có thể bị reset hoặc trùng giữa processes.
- Filename do user gửi có thể tạo va chạm giữa nhiều requests.
- Random tự viết từ nguồn không đủ bảo đảm có thể va chạm.
- Dù tên đủ ngẫu nhiên, quy trình **check-then-create** vẫn có thể có race.

**Đừng biến độ khó đoán thành biện pháp kiểm soát quyền.** Temporary files có thể cần tên ít đoán được, nhưng tính an toàn chính dựa vào **atomic creation, permissions và ownership**.

### 5.2. API phù hợp

- Python: `tempfile.TemporaryFile`, `NamedTemporaryFile`, `mkstemp`, `TemporaryDirectory`.
- Node.js: `fs.mkdtemp` và mở file bằng chế độ exclusive `wx` khi cần tên nội bộ cố định.
- Go: `os.CreateTemp`, `os.MkdirTemp`.
- Java: `Files.createTempFile`, `Files.createTempDirectory`.
- POSIX C: `mkstemp`, `mkdtemp`.

Tránh `tempfile.mktemp()` của Python vì chỉ tạo **tên**, không tạo file ngay; tài liệu Python cảnh báo nguy cơ race. Các hàm legacy `tmpnam`/`tempnam` trong C cũng không phải lựa chọn hiện đại để tạo file tạm an toàn.

## 6. TOCTOU: check-then-use không an toàn

**Time-of-check to time-of-use (TOCTOU)** là khoảng cách giữa lúc chương trình **kiểm tra** trạng thái một path và lúc nó **sử dụng** path ấy.

~~~python
# ANTI-PATTERN: kiểm tra trước rồi mở file tạo/ghi sau.
if not temp_path.exists():
    temp_path.write_bytes(payload)
~~~

Trong filesystem có các actor khác có khả năng tác động lên thư mục, một path có thể được tạo, đổi tên hoặc trỏ tới đối tượng khác **giữa hai câu lệnh**.

### 6.1. Atomic exclusive create

Trong một số API, cờ tạo exclusive giúp **thất bại nếu tên đã tồn tại** thay vì ghi đè:

~~~python
# Ví dụ cho một filename nội bộ trong private directory.
with open(private_work_dir / "payload.bin", "xb") as output:
    output.write(payload)
~~~

Mode `xb` của Python yêu cầu tạo file mới theo semantics exclusive create của runtime/filesystem. Nếu file đã tồn tại, nó ném `FileExistsError`; không ghi đè file sẵn có.

**Điều kiện:** `private_work_dir` phải là thư mục do ứng dụng tạo/quản lý và không cho user hoặc tiến trình kém tin cậy ghi/đổi các path components. Exclusive creation **không tự bảo vệ** khỏi parent directory bị thay thế ở một đường dẫn không tin cậy.

### 6.2. Không viết `exists()` rồi `open("wb")`

Chỉ cần chuyển sang một API **create mới, không overwrite** đã loại bỏ race **giữa check và create** đối với file name. Nhưng vẫn phải áp permissions, authorization và xử lý các phần đường dẫn cha.

## 7. Symlink và hard link: tên không đồng nghĩa với đối tượng

**Symbolic link** là một entry trỏ tới path khác. Trên hệ thống cho phép, khi mở file theo path, OS có thể **theo symlink** và thao tác trên target.

Ví dụ khái niệm:

~~~text
Ứng dụng muốn ghi:
  /shared/tmp/report.csv

Một entry khác chiếm tên report.csv:
  report.csv -> /path/outside/allowed/workspace

Ứng dụng mở theo tên và ghi:
  dữ liệu có thể đi tới target ngoài dự kiến
~~~

Đây là mô hình **symlink following**. Khả năng thực tế tùy OS permissions, mount options, sticky-bit protections, service identity và thao tác open.

### 7.1. Dùng private directory giúp giảm khả năng can thiệp

Nếu ứng dụng tạo một thư mục riêng với quyền `0700` trên POSIX và không cho actor khác tạo entry trong thư mục, kẻ khác khó chèn symlink hoặc thay file name vào workspace ấy.

Nhưng vẫn phải thận trọng khi:

- Root của private dir bị quản lý bởi người khác.
- Process cùng identity có thể ghi và không đáng tin.
- Chạy converter/parser không đáng tin dưới cùng quyền.
- Đường dẫn cha có thể bị thay đổi.
- Có mount bind, network share hoặc ACL ngoài dự kiến.

### 7.2. Hard links và quyền filesystem

Hard link có thể tạo nhiều tên cùng trỏ tới một file object, trong phạm vi filesystem hỗ trợ. Không thể giải quyết mọi rủi ro bằng **chỉ kiểm tra `is_symlink()`**. Chính sách OS về hard links và quyền tạo entry cũng quan trọng.

**Đừng tự viết một bộ lọc chống mọi loại link bằng một vài phép `lstat` rồi `open`**: nếu thư mục writable, giữa hai bước vẫn có race. Khi xử lý thư mục có đối thủ cùng truy cập, cần các API dựa trên directory handle/file descriptor và flags thích hợp.

## 8. Vai trò của O_EXCL, O_NOFOLLOW, directory handles

Trên POSIX, các API cấp thấp có các flags hữu ích:

| Cơ chế | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| `O_CREAT | O_EXCL` | Tạo file mới thất bại nếu tên đã tồn tại | Không tự bảo vệ mọi parent component |
| `O_NOFOLLOW` | Không follow symlink tại thành phần cuối theo semantics OS | Parent components vẫn cần được kiểm soát |
| Directory file descriptor + `openat` | Thao tác tương đối theo dirfd đã mở | Cần quản lý dirfd và các yếu tố link/path |
| Linux `openat2` resolution flags | Ràng buộc cách đi qua path dưới một directory | Linux-specific, cần cấu hình đúng flags |
| Linux `O_TMPFILE` | Tạo file tạm không có tên trong thư mục nếu filesystem hỗ trợ | Không phải API đa nền tảng; publish cần thao tác phù hợp |
| `mkstemp` | Tạo file tạm với tên unique qua atomic create | Vẫn cần root đáng tin và lifecycle cleanup |

**Không cần tự sử dụng những flags thấp cấp** nếu một API temp file chuẩn đã thỏa nhu cầu. Mục đích của bảng là nhận ra rằng **symlink/path security là vấn đề của filesystem resolution**, không phải chỉ regex lọc ký tự tên file.

### 8.1. Path normalization không xóa được race

Một code có thể gọi `realpath`/`resolve` để kiểm tra path nằm dưới thư mục cho phép. Kiểm tra này có giá trị cho nhiều tình huống, nhưng nếu attacker có thể đổi filesystem entries sau bước resolve, kết quả kiểm tra có thể **khác với đối tượng mở thực tế**.

Khi mở theo path do user ảnh hưởng trong một cây thư mục cạnh tranh, cần APIs chống path traversal/link resolution và quyền trên thư mục, không chỉ `startswith` trên string path.

## 9. Shared temporary directories: /tmp không đồng nghĩa “công khai mọi file”

Trên nhiều hệ thống POSIX, `/tmp` có cơ chế **world-writable** kèm **sticky bit**. Sticky bit hạn chế ai được xóa/đổi tên entries của người khác trong điều kiện tương ứng; nó không biến mọi thao tác file thành an toàn.

Những điều không nên suy luận:

- **Sai:** mọi user đều đọc được mọi file trong `/tmp`. Quyền từng file/thư mục vẫn áp dụng.
- **Sai:** sticky bit bảo đảm không có symlink attack. Nó không thay atomic creation và path policy.
- **Sai:** chỉ cần file name ngẫu nhiên là không ai đọc được nội dung. Phải kiểm quyền truy cập.
- **Sai:** mọi container có `/tmp` cô lập riêng. Mount/namespace/config có thể thay đổi.
- **Sai:** xóa tên path là đã chắc chắn xóa mọi bản sao dữ liệu trên storage.

### 9.1. Khi chọn private temp root

Có thể có một thư mục cấu hình riêng, ví dụ:

~~~text
/var/lib/myapp/private-tmp/
  job-a1...
  job-b8...
~~~

Ứng dụng hoặc deployment cần đảm bảo:

- Parent thuộc quyền service account đáng tin.
- Quyền/ACL cho phép đúng actor, không cho tenant/user khác tạo entries.
- Không có symlink ngoài ý định trong đường dẫn root.
- Có quota hoặc filesystem capacity limits.
- Backup/monitoring/cleanup policy không làm lộ dữ liệu.
- Không xuất thư mục này qua web server static routing.
- Không dùng chung vùng temp với file uploads mà tác nhân ngoài có quyền tạo file.

**Đường dẫn tuyệt đối trong ví dụ chỉ minh họa**, không phải mặc định bắt buộc của mọi hệ thống.

## 10. File permissions: tạo đúng từ đầu

Trên POSIX, hai chế độ thường được khuyến nghị cho dữ liệu tạm nhạy cảm:

- `0600`: owner được đọc/ghi, không cho group/others.
- `0700`: owner được đọc/ghi/duyệt thư mục, không cho group/others.

Các API temp file chuẩn thường dùng quyền hạn chế khi tạo. Phải kiểm chứng trên runtime và filesystem thực tế.

### 10.1. Vì sao chmod sau khi tạo chưa đủ?

~~~python
# ANTI-PATTERN: tạo với quyền mặc định rồi sửa sau.
path.write_bytes(secret_data)
path.chmod(0o600)
~~~

Có thể có **khoảng thời gian** giữa tạo và chmod, hoặc đường dẫn đã tồn tại và trỏ tới đối tượng khác. File creation nên chỉ định quyền hạn chế **ngay lúc tạo**, ví dụ thông qua API temp chuyên dụng hoặc create flags/mode phù hợp.

### 10.2. umask không phải một cơ chế cấp quyền theo user/tenant

`umask` có thể hạn chế quyền tạo file mới trên POSIX. Tuy nhiên, không nên dựa vào umask như biện pháp duy nhất nếu ứng dụng cần confidentiality cao. Những tiến trình/threads dùng chung process settings, code khác và filesystem policies có thể khiến kết quả khác dự kiến.

### 10.3. Windows sử dụng ACL, không chỉ POSIX mode bits

Trên Windows, quyền truy cập thực tế chịu tác động của **Access Control Lists (ACLs)**, danh tính process, inheritances và cấu hình storage. Những con số như `0o600` trong ví dụ Node/Python có thể **không tương đương hoàn toàn** với POSIX permissions trên Windows.

Với dữ liệu nhạy cảm, cần cấu hình **private directory với ACL phù hợp**, kiểm thử khả năng truy cập của account khác và không mặc định `os.tmpdir()` hoặc biến môi trường temp luôn đáng tin.

## 11. Python tempfile: lựa chọn mặc định an toàn hơn tự ghép tên

Python `tempfile` cung cấp nhiều API phục vụ vòng đời khác nhau:

| API | Công dụng | Lưu ý |
| --- | --- | --- |
| `TemporaryFile()` | File tạm thường tự cleanup khi đóng | Có thể không có tên usable trên một số hệ thống |
| `NamedTemporaryFile()` | File tạm có tên trong filesystem | Quy tắc reopen/delete khác theo platform |
| `mkstemp()` | Tạo file tạm trả descriptor và path | Caller chịu trách nhiệm đóng/xóa |
| `TemporaryDirectory()` | Tạo private workdir và cleanup theo context | Các file con phải được xử lý đúng quyền |
| `mkdtemp()` | Tạo directory unique, trả path | Caller tự cleanup |
| `mktemp()` | Chỉ trả tên tạm, không tạo file | **Không sử dụng** cho workflow cần tạo file an toàn |

**Không xem `NamedTemporaryFile().name` như một giấy phép để đưa path ấy cho user hoặc công cụ có quyền truy cập rộng hơn.** File đã tạo cần được giữ trong trust boundary của tác vụ.

### 11.1. Mẫu đơn giản: tạo file, ghi, đọc và xóa tự động

~~~python
import tempfile

def transform_bytes(data: bytes) -> bytes:
    if type(data) is not bytes or len(data) > 4 * 1024 * 1024:
        raise ValueError("Invalid payload")

    with tempfile.TemporaryFile(mode="w+b") as temp:
        temp.write(data)
        temp.seek(0)
        return temp.read()
~~~

Ví dụ này chỉ minh họa lifecycle; thao tác đọc lại bytes không phải bộ chuyển đổi thực tế. Điểm đáng chú ý:

- Không xây filename từ input.
- File được tạo qua API tempfile.
- Context manager đóng file kể cả khi có exception.
- Không cần expose path cho một subprocess.

Nếu có thể **streaming hoặc xử lý trong memory** mà không tạo file tạm, còn giảm bề mặt filesystem; nhưng in-memory buffers vẫn cần giới hạn kích thước.

### 11.2. NamedTemporaryFile và Windows

Một số công cụ bên ngoài chỉ nhận **đường dẫn** chứ không nhận file descriptor. Python `NamedTemporaryFile` đáp ứng trường hợp cần path, nhưng:

- Trên Windows, việc mở lại file đang được giữ mở và việc xóa file có thể bị ảnh hưởng bởi **sharing/delete flags**.
- Quy tắc `delete`/`delete_on_close` phụ thuộc phiên bản Python và platform.
- Không nên copy một đoạn code giả định “luôn mở lại file đang mở từ process khác được” trên mọi OS.
- Cần đóng handles đúng cách và cleanup trong `finally` nếu dùng API không tự xóa.

Khi công cụ yêu cầu nhiều file trong cùng workspace, **private TemporaryDirectory** thường dễ kiểm soát hơn.

## 12. Python: workspace riêng cho một request/job

Ví dụ ghi một tệp tạm có **tên nội bộ cố định** trong directory unique mà không cho client chọn path:

~~~python
import os
import tempfile
from pathlib import Path

MAX_UPLOAD_BYTES = 8 * 1024 * 1024

def process_upload_bytes(
    content: bytes,
    private_temp_root: str,
) -> bytes:
    if type(content) is not bytes or len(content) > MAX_UPLOAD_BYTES:
        raise ValueError("Invalid upload content")

    # private_temp_root phải đến từ deployment config đáng tin
    # và tồn tại với quyền/ACL phù hợp, không đến từ request.
    with tempfile.TemporaryDirectory(
        prefix="upload-job-",
        dir=private_temp_root,
    ) as workspace:
        input_path = Path(workspace) / "input.bin"

        # "xb" tạo mới exclusive; filename chỉ do code quyết định.
        with input_path.open("xb") as output:
            output.write(content)

        # Chỉ minh họa thao tác trong directory riêng.
        # Parser/decoder thật cần sandbox và resource limits riêng.
        data = input_path.read_bytes()
        return data
~~~

Điều kiện của ví dụ:

1. `private_temp_root` là cấu hình deployment có **thẩm quyền**, không lấy từ HTTP request.
2. Thư mục root đã được tạo với quyền phù hợp và không bị tiến trình kém tin cậy thay entry.
3. `TemporaryDirectory` tạo workspace unique; trên POSIX thường dùng permission private.
4. `input_path` không chứa tên do user chọn nên không có path traversal qua filename.
5. `xb` không ghi đè một entry đã tồn tại.
6. File được đọc trong thời gian workspace còn tồn tại, sau đó context manager cleanup.
7. Bộ xử lý thực tế cần giới hạn bytes, số file, thời gian, resource quotas và validation loại nội dung.

**Không dùng đường dẫn workspace trả ra cho client như một URL download**: path filesystem nội bộ không phải public route và cũng không phải authorization token.

### 12.1. Sử dụng mkstemp nếu cần descriptor và path

~~~python
import os
import tempfile

def write_temp_file(data: bytes, private_root: str) -> str:
    fd, path = tempfile.mkstemp(
        prefix="artifact-",
        suffix=".bin",
        dir=private_root,
    )

    try:
        with os.fdopen(fd, "wb") as out:
            fd = -1  # Context manager đã nhận quyền sở hữu descriptor.
            out.write(data)

        # Ví dụ này trả path để caller dùng, caller PHẢI
        # có cleanup contract và không phơi bày đường dẫn.
        return path
    except BaseException:
        # Nếu fdopen thất bại trước khi nhận ownership, đóng fd.
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass
        raise
~~~

Mẫu trên minh họa `mkstemp` tạo file + trả descriptor, nhưng **trả path chuyển trách nhiệm cleanup sang caller**. Trong production, quản lý lỗi rất sớm trước khi `fdopen` thành công, quyền sở hữu file, timeout/crash và đường cleanup phải được thiết kế rõ ràng. Nếu không cần trả path ra khỏi hàm, ưu tiên context manager giữ ownership và xóa file trong cùng scope.

### 12.2. mktemp nguy hiểm

~~~python
# ANTI-PATTERN: tempfile.mktemp chỉ sinh tên.
name = tempfile.mktemp(prefix="report-")
with open(name, "wb") as out:
    out.write(data)
~~~

Có race giữa tạo tên và mở file. Hãy thay bằng `mkstemp` hoặc `NamedTemporaryFile`, không sửa bằng thêm random timestamp.

## 13. Node.js: mkdtemp + exclusive file creation

Trong Node.js, `fs.promises.mkdtemp` tạo một thư mục unique. Có thể kết hợp với `fs.promises.open` và flag `"wx"` để tạo file mới, tránh ghi đè.

~~~javascript
import fs from "node:fs/promises";
import path from "node:path";

export async function processInTempWorkspace(
  payload,
  trustedTempRoot
) {
  if (!Buffer.isBuffer(payload) ||
      payload.length > 8 * 1024 * 1024) {
    throw new Error("Invalid payload");
  }

  // trustedTempRoot phải là absolute private directory
  // do deployment quản lý; không được lấy từ request.
  if (typeof trustedTempRoot !== "string" ||
      !path.isAbsolute(trustedTempRoot)) {
    throw new Error("Invalid temp root");
  }

  const workdir = await fs.mkdtemp(
    path.join(trustedTempRoot, "job-")
  );

  try {
    const inputPath = path.join(workdir, "input.bin");
    const handle = await fs.open(inputPath, "wx", 0o600);

    try {
      await handle.writeFile(payload);
      await handle.sync(); // Nếu workflow cần flush trước bước sau.
    } finally {
      await handle.close();
    }

    // Hàm ví dụ chỉ đọc lại, không thực hiện parser ngoài.
    return await fs.readFile(inputPath);
  } finally {
    // Chỉ xóa directory do chính mkdtemp vừa tạo.
    await fs.rm(workdir, { recursive: true, force: true });
  }
}
~~~

### 13.1. Vì sao phương án này tốt hơn Date.now()?

`mkdtemp` chọn hậu tố unique và tạo directory qua API hệ điều hành. Không có khoảng thời gian giữa **chọn tên workspace** và **tạo workspace** như `Date.now() + mkdir()` tự viết.

`fs.open(..., "wx")` yêu cầu **exclusive creation** của file bên trong directory; nếu tên `input.bin` đã tồn tại, thao tác thất bại thay vì ghi đè.

### 13.2. Điều kiện bảo mật không nằm hết trong đoạn code

- `trustedTempRoot` phải được cấu hình bởi deployment và **đã kiểm tra ownership/ACL**; `path.isAbsolute` chỉ xác minh cú pháp, không xác minh quyền.
- Mode `0o600` hữu ích trên POSIX, nhưng Windows cần kiểm tra ACL.
- `mkdtemp` không thay quota/rate limits.
- Nếu process gọi công cụ ngoài với quyền rộng, không cho công cụ ấy sửa workspace của job khác.
- Nếu kết quả được lưu lâu dài, cần publish theo policy riêng trước khi `finally` xóa workdir.
- Lệnh `fs.rm(..., recursive)` rất nhạy cảm: chỉ dùng trên **path do mkdtemp trả về, không phải path từ client**.

### 13.3. Không lấy temp root từ query parameter

~~~javascript
// ANTI-PATTERN.
const workdir = await fs.mkdtemp(
  path.join(req.query.tempRoot, "job-")
);
~~~

Một path như vậy trao cho client quyền quyết định nơi server tạo directory, có thể ảnh hưởng vùng filesystem ngoài ý định. **Root phải do service/deployment kiểm soát**, user chỉ được chọn nội dung hoặc business ID.

## 14. Go: os.CreateTemp và os.MkdirTemp

Go standard library có các API dành riêng cho temporary files:

~~~go
package safeupload

import (
    "errors"
    "os"
)

func StoreAndProcess(data []byte, trustedRoot string) error {
    if len(data) > 8*1024*1024 {
        return errors.New("payload too large")
    }

    // trustedRoot: private directory do deployment cấu hình.
    workdir, err := os.MkdirTemp(trustedRoot, "job-")
    if err != nil {
        return err
    }
    defer os.RemoveAll(workdir)

    file, err := os.CreateTemp(workdir, "input-*.bin")
    if err != nil {
        return err
    }
    // CreateTemp tạo file mới với permission hạn chế trên POSIX.
    defer file.Close()

    if _, err := file.Write(data); err != nil {
        return err
    }

    // Parser thực tế cần dùng file handle/filename theo contract.
    return nil
}
~~~

Điểm mạnh:

- `os.MkdirTemp` tạo workspace unique.
- `os.CreateTemp` chọn tên và tạo file mới.
- Không ghép user path vào tên tệp tạm.
- Có thể dùng `file` handle trực tiếp thay mở lại bằng tên.

**Giới hạn cần bổ sung:**

- `defer os.RemoveAll(workdir)` chỉ phù hợp khi workdir đúng là path vừa tạo từ root tin cậy, không bị actor khác can thiệp.
- Trong ví dụ, `defer file.Close()` chạy **sau** `defer os.RemoveAll(workdir)` do thứ tự LIFO, vì vậy file được đóng trước khi xóa workspace; trong code thực tế cần kiểm tra lỗi Close/RemoveAll nếu dữ liệu nhạy cảm.
- Trên Windows, xóa file còn mở có thể có những hành vi khác POSIX.
- Nếu không truyền root tin cậy mà dùng chuỗi rỗng, Go có thể chọn temp directory mặc định theo environment; phải đánh giá boundary này.
- Chưa có giới hạn số jobs, số files, CPU/IO và xử lý crash.

### 14.1. Khi chỉ cần một file tạm

~~~go
f, err := os.CreateTemp(trustedRoot, "report-*.csv")
if err != nil {
    return err
}
defer func() {
    name := f.Name()
    _ = f.Close()
    _ = os.Remove(name)
}()
~~~

Tại đây `trustedRoot` vẫn cần private/đáng tin. Không truyền path do client chọn vào mẫu tên; đường dẫn trả về chỉ dùng cho chính tác vụ và phải bị xóa sau khi không cần.

## 15. Java NIO: Files.createTempFile/createTempDirectory

Java cung cấp `Files.createTempFile` và `Files.createTempDirectory` để tạo đối tượng tạm mới, tránh tự ghép tên dự đoán được.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class TempWorkspaceExample {

    public static byte[] process(
        Path trustedRoot,
        byte[] content
    ) throws IOException {
        if (content == null || content.length > 8 * 1024 * 1024) {
            throw new IllegalArgumentException("Invalid content");
        }

        // trustedRoot phải được triển khai/kiểm tra permission.
        Path workspace = Files.createTempDirectory(
            trustedRoot, "job-"
        );

        Path input = null;

        try {
            input = Files.createTempFile(
                workspace, "input-", ".bin"
            );

            Files.write(
                input,
                content,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING
            );

            return Files.readAllBytes(input);
        } finally {
            try {
                if (input != null) {
                    Files.deleteIfExists(input);
                }
            } finally {
                Files.deleteIfExists(workspace);
            }
        }
    }
}
~~~

Ví dụ chỉ xử lý một file nên cleanup bằng `deleteIfExists`. Nếu tạo nhiều file/thư mục, cần cơ chế cleanup theo **danh sách các paths do ứng dụng tạo**, tránh tự xóa đệ quy một directory do user có thể thay đổi.

### 15.1. Quyền POSIX và Windows

Trên filesystem hỗ trợ POSIX attributes, Java có thể truyền `FileAttribute` cho `createTempDirectory`/`createTempFile` để đặt quyền ngay khi tạo. Trên Windows, cần đánh giá ACL và có thể dùng API riêng của provider.

**Không mặc định private directory của mọi Java FileSystem provider có cùng permissions.** Deployment nên chuẩn bị `trustedRoot` với quyền hạn chế, kiểm chứng quyền file/directory ở OS được hỗ trợ.

### 15.2. Đừng dùng tên từ client làm prefix

Prefix/suffix chỉ là các yếu tố tạo tên; nếu nhận raw user input, cần giới hạn dữ liệu và tránh path separators. Trong nhiều ứng dụng, prefix nên là **literal `"job-"`**, suffix chỉ định loại artifact do code quyết định.

## 16. POSIX C: mkstemp thay tên file được đoán trước

Trong C trên POSIX, `mkstemp` nhận một template kết thúc bằng `XXXXXX`, tạo file mới và trả về **file descriptor**.

~~~c
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main(void) {
    char pattern[] = "/trusted/private/tmp/data-XXXXXX";
    int fd = mkstemp(pattern);

    if (fd == -1) {
        perror("mkstemp");
        return 1;
    }

    const char payload[] = "demo";
    ssize_t written = write(fd, payload, strlen(payload));
    if (written < 0) {
        perror("write");
    }

    if (close(fd) != 0) {
        perror("close");
    }
    if (unlink(pattern) != 0) {
        perror("unlink");
    }

    return written == (ssize_t)strlen(payload) ? 0 : 1;
}
~~~

Ví dụ chỉ mang tính minh họa, giả định root tồn tại và có quyền an toàn. Production cần xử lý **partial writes**, `EINTR`, lỗi close/unlink, quyền filesystem và mọi đường cleanup. Điểm quan trọng là `mkstemp` **tạo file qua cơ chế an toàn hơn** việc gọi `tmpnam` để lấy tên rồi mở file ở bước sau.

### 16.1. O_TMPFILE khi phù hợp

Trên một số hệ thống Linux và filesystem được hỗ trợ, `O_TMPFILE` cho phép tạo file **chưa có tên trong directory**. Điều này có thể tránh một số kiểu tranh chấp theo tên. Tuy nhiên, tính năng không phổ biến trên mọi OS/filesystem, và việc công bố file về sau cần API/semantics cụ thể. Chỉ dùng khi đội ngũ nắm rõ support và lifecycle.

## 17. Windows: TEMP, ACL và share/delete semantics

Trên Windows, temporary files thường liên quan `TEMP`/`TMP` hoặc các API hệ điều hành. Một số khác biệt cần hiểu:

- Đường dẫn có drive letter, UNC share và những dạng tên đặc biệt.
- Dấu phân cách `\` là phổ biến; API path của runtime xử lý cả một số biến thể.
- Quyền thực tế dựa trên **ACL**, account và inheritance.
- File đang mở có thể không xóa/đổi tên được nếu các handles không chia sẻ quyền phù hợp.
- Tên file không phân biệt hoa/thường trong nhiều cấu hình, nhưng cần theo filesystem.
- Có reserved names và alternate data streams theo ngữ cảnh.
- Độ dài đường dẫn và filesystem policy phụ thuộc config.
- TemporaryDirectory/NamedTemporaryFile có thể có **reopen/delete behavior** khác POSIX.

### 17.1. Không hardcode /tmp khi cần chạy đa nền tảng

Một ứng dụng Python hoặc Node nên dùng temp APIs của runtime và một **private root** do deployment lựa chọn. Không giả định `/tmp` tồn tại trên Windows.

### 17.2. Biến môi trường temp không phải nguồn tin cậy tuyệt đối

Trong một process chạy quyền cao, không nên để caller tùy ý đặt temp root qua HTTP input hoặc environment injection. Ngay cả `os.tmpdir()`, `tempfile.gettempdir()` hoặc tương đương cũng cần đánh giá **ai có quyền cấu hình môi trường và quyền thư mục được chọn**.

### 17.3. Kiểm thử quyền truy cập thật

Không chỉ assert numeric POSIX mode bits trên Windows. Có thể cần integration tests bằng account có quyền thấp để bảo đảm file workspace không đọc/ghi được từ identity không được phép.

## 18. Path traversal: không dùng tên file upload làm đường dẫn tạm

Một lỗi khác:

~~~python
# KHÔNG AN TOÀN: name đến từ multipart upload.
dest = Path(private_work_dir) / uploaded_filename
dest.write_bytes(content)
~~~

`uploaded_filename` có thể chứa đường dẫn tương đối, ký tự phân cách, absolute path hoặc giá trị tạo xung đột. `Path(...) / uploaded_filename` không biến nó thành **basename an toàn**.

### 18.1. File name của client chỉ là metadata

Thiết kế tốt:

~~~text
User upload:
    original_filename = "report.xlsx"

Backend:
    upload_id = server-generated identifier
    temp workspace = securely created
    temp filename = fixed "input.bin" hoặc random generated name
    original_filename = metadata được validate riêng
~~~

Nếu cần hiển thị tên file gốc:

- Chỉ dùng cho UI metadata sau validation/encoding.
- Không dùng làm directory, executable hoặc URL tùy ý.
- Giới hạn độ dài, ký tự điều khiển, dấu phân cách path theo policy.
- Xác định Unicode normalization và tên tương đương.
- Không tin phần mở rộng làm bằng chứng content type.
- Khi hiển thị trong HTML, dùng contextual escaping.

### 18.2. Basename extraction không phải toàn bộ giải pháp

`os.path.basename` hoặc `path.basename` giúp lấy thành phần cuối theo semantics nền tảng, nhưng không phải **bộ kiểm soát filesystem access hoàn chỉnh**. Nếu input đến từ hệ điều hành khác hoặc chứa separator không được nhận diện trên platform đang chạy, cần contract path rõ ràng.

Tốt nhất là **không dùng tên upload để tạo tên file thực**. Giữ nguyên original name như metadata và tạo storage ID/temporary name độc lập.

## 19. Canonicalization và kiểm tra nằm dưới thư mục gốc

Một kỹ thuật phổ biến là normalize/resolve path rồi so sánh với root. Điều này hữu ích khi **nghiệp vụ bắt buộc phải nhận path tương đối**, nhưng phải hiểu giới hạn.

~~~python
# Chỉ minh họa kiểm tra đường dẫn đã resolve:
from pathlib import Path

root = Path("/trusted/workspace").resolve()
candidate = (root / "subdir" / "file.bin").resolve()

if root not in candidate.parents and candidate != root:
    raise ValueError("Outside allowed root")
~~~

Ví dụ này giúp tránh một số dạng path traversal đối với **filesystem state tại thời điểm resolve**. Nhưng nó **không tạo một binding bất biến** giữa path được kiểm và file được mở: nếu các thư mục có thể bị actor khác thay thế sau khi kiểm tra, vẫn có TOCTOU.

### 19.1. Không dùng string startswith cho path containment

~~~python
# ANTI-PATTERN:
if str(candidate).startswith(str(root)):
    open(candidate)
~~~

Ví dụ `/trusted/workspace-other` cũng bắt đầu bằng chuỗi `/trusted/workspace` nhưng không nằm bên trong thư mục mục tiêu. Dùng API path-aware, và khi có attacker có quyền mutate namespace, cần directory-handle-based opens và ownership policy.

### 19.2. Tự chuẩn hóa quá nhiều có thể tạo mismatch

Symlink resolution, Unicode normalization, case folding, URL percent decoding và file system paths có **quy tắc khác nhau**. Không dùng một hàm `sanitizePath` chung cho URL, Windows path, POSIX path và HTML.

## 20. Tên file tạm không phải capability token

Một đường dẫn có tên ngẫu nhiên có thể khó đoán, nhưng:

- Người có quyền liệt kê thư mục có thể thấy tên.
- Process logs có thể vô tình ghi đường dẫn.
- Một tên path có thể bị rò rỉ qua error stack trace.
- Người có quyền OS rộng hơn vẫn có thể truy cập.
- Một endpoint download nhận path từ client có thể tạo path traversal/IDOR.

**Không dùng path tạm như cơ chế authorization**. Nếu user cần tải kết quả, server nên cấp **asset ID hoặc opaque job ID** với kiểm tra quyền, thay vì cho client đưa arbitrary temp path.

### 20.1. Mapping đúng giữa job và temp object

~~~text
Authenticated actor -> job_id
                         |
                         v
              Backend authorization
                         |
                         v
             Internal temp workspace
                         |
                         v
            Result artifact / storage ID
~~~

Giữa các lớp, `job_id` là định danh nghiệp vụ, còn filesystem path là chi tiết nội bộ do server kiểm soát.

## 21. Tệp tạm và OS command injection: hai ranh giới riêng

Một số công cụ như image converter hoặc PDF renderer nhận đường dẫn file qua command-line arguments. Có thể có **hai lỗi đồng thời**:

1. Temp path được tạo không an toàn: symlink/collision/permissions.
2. Temp path bị đưa vào shell string: command injection hoặc argument injection.

Anti-pattern:

~~~python
# KHÔNG AN TOÀN: raw filename thành shell source.
command = "converter " + user_filename + " " + output_path
os.system(command)
~~~

Tốt hơn, khi công cụ được phép:

~~~python
import subprocess

def convert_file(input_path: str, output_path: str):
    subprocess.run(
        [
            "/usr/local/bin/converter",
            "--input", input_path,
            "--output", output_path,
        ],
        check=True,
        shell=False,
        timeout=30,
    )
~~~

Đây là mẫu **argv-based invocation**, không phải lời khẳng định công cụ giả định `converter` tồn tại hay hỗ trợ `--input`/`--output`. Cần kiểm tra tài liệu của công cụ thật, kiểm soát các arguments, cấu hình environment/cwd và tránh argument injection bằng options phù hợp.

**`shell=False` không làm temp path tự an toàn.** Một công cụ vẫn có thể đọc/ghi file không mong muốn nếu đường dẫn hoặc thư mục bị kiểm soát bởi attacker.

### 21.1. Giới hạn công cụ xử lý nội dung ngoài

Nếu một converter/parser xử lý file không đáng tin, cần:

- Runtime/sandbox chạy ít quyền.
- Input/output directories được cố định.
- CPU/memory/time/file count quotas.
- Không có network nếu chức năng không cần.
- Không ghi vào workspace của tenant khác.
- Không cho mở file path ngoài directory hoặc dùng resource loader tùy ý.
- Không tin exit code/output file nếu chưa validate theo contract.

## 22. “Safe temp path” không có nghĩa “safe content”

File được tạo với tên ngẫu nhiên và permission đúng **vẫn có thể chứa dữ liệu độc hại**:

- Archive có path traversal trong entry names.
- File giả định dạng hoặc polyglot.
- SVG/HTML có nội dung active khi được hiển thị.
- Tệp quá lớn hoặc decompression bomb.
- Tệp chứa symlink entries khi giải nén.
- Mã thực thi được upload rồi nhầm sử dụng như script.
- Tài liệu chứa macro/script/formula.
- Video/ảnh gây lỗi parser.

**Path safety** và **content parsing safety** là hai lớp bảo vệ khác nhau.

### 22.1. Trích xuất archive vào temporary directory

Khi giải nén, không chỉ tin rằng workspace root là private. **Archive entry names** có thể mang `../` hoặc đường dẫn tuyệt đối; một số archive formats còn hỗ trợ symbolic links và file metadata.

Để phòng vệ cần:

1. Dùng thư viện giải nén có cơ chế **safe extraction** hoặc kiểm soát entry paths và types.
2. Không cho entry thoát khỏi root khi tạo file.
3. Không follow symlink từ archive một cách tùy ý.
4. Giới hạn số entries, tổng uncompressed bytes, nesting và thời gian xử lý.
5. Tránh overwrite path nội bộ nhạy cảm.
6. Chạy parser/extractor ít quyền nếu data không đáng tin.
7. Verify output trước khi công bố.

**Một temporary directory có quyền `0700` không tự chống zip slip/path traversal bên trong archive extraction.**

## 23. File handles: giảm việc phân giải lại tên

Nếu API hỗ trợ xử lý **file descriptor/handle** trực tiếp, có thể tránh mở lại path và giảm cơ hội một entry bị thay thế giữa các bước.

Ví dụ:

~~~python
import tempfile

with tempfile.TemporaryFile("w+b") as f:
    f.write(b"preview")
    f.seek(0)
    data = f.read()
~~~

Ứng dụng làm việc trên handle đã mở, không cần lấy path từ input. Điều này đặc biệt hữu ích nếu **không có external tool yêu cầu path**.

### 23.1. Handle không phải capability vô hạn

Nếu một process không đáng tin có quyền truy cập descriptor hoặc cùng identity với service, vẫn có thể có rủi ro. Đừng gửi file descriptor hoặc path sang một tiến trình có quyền lớn hơn một cách tùy tiện. Cần giới hạn quyền đọc/ghi của handle, các handles được truyền qua IPC và lifetime của process nhận.

### 23.2. Reopen path khi cần: bảo vệ namespace

Nếu external API chỉ nhận file path, hãy dùng private workspace và không cho actor khác thay entry trong lúc chờ. Khi có data từ thư mục chung/không tin cậy, cân nhắc các API open theo directory handles và chính sách không follow symlink, tùy OS và thư viện.

## 24. Atomic publish: từ tệp tạm thành kết quả chính thức

Một tác vụ thường ghi **bản tạm** rồi thay thế file chính thức. Mục đích là không để client thấy output chỉ được ghi một phần.

~~~text
Create temp file
  -> Write all data
  -> Flush/fsync when required
  -> Validate output
  -> Publish/rename into destination
~~~

Tuy nhiên, **atomic rename** và **no-overwrite semantics** là hai yêu cầu khác nhau.

- Một số rename/replace APIs có thể **ghi đè destination** nếu đã tồn tại.
- Rename có thể không atomic **giữa hai filesystems** khác nhau.
- Directory permission, symlinks và path resolution vẫn cần được bảo vệ.
- Với yêu cầu durability khi crash, việc `fsync` file và parent directory có vai trò tùy OS/filesystem.
- Nếu destination thuộc tenant khác, một atomic rename vẫn là **ghi sai quyền**.
- Object storage có semantics khác filesystem rename.

### 24.1. Không tự dùng os.replace trên destination do user chọn

~~~python
# ANTI-PATTERN nếu user được điều khiển destination_path:
os.replace(temp_path, user_supplied_destination)
~~~

`os.replace` có thể thay thế một file đã tồn tại theo semantics nền tảng. Nó không xác minh actor có quyền ghi đè file mục tiêu.

### 24.2. Thiết kế publish đúng hơn

1. Server xác định **authorized destination** từ object ID và actor/tenant.
2. Tạo temp trong storage/workspace phù hợp với yêu cầu atomicity.
3. Ghi và validate output, giới hạn resource.
4. Chọn atomic replace hoặc **atomic create-if-absent** đúng chính sách.
5. Kiểm tra lỗi filesystem, quota, disk full, cross-device rename.
6. Ghi metadata/index transaction nhất quán theo hệ thống.
7. Xóa temp sau khi publish hoặc rollback.
8. Có cleanup job cho orphaned artifacts sau crash.

**Atomicity bảo vệ tính nhất quán**, không thay authorization và không mặc nhiên bảo vệ khỏi namespace attacker-controlled.

## 25. Cleanup: finally là cần nhưng chưa đủ

Temporary files thường chứa dữ liệu có vòng đời ngắn. Nếu không xóa, hệ thống có thể:

- Lộ báo cáo/private uploads khi quyền root thay đổi.
- Làm đầy disk hoặc inode.
- Giữ thông tin nhiều hơn retention policy.
- Gây nhầm lẫn giữa các jobs sau restart.
- Khiến batch sau dùng nhầm dữ liệu cũ.
- Tạo nhiều file để attacker gây resource exhaustion.

### 25.1. Cleanup trên success và exception

Trong Python, dùng context manager; trong Node/Java dùng `try/finally`; trong Go dùng `defer` có quản lý lỗi. Không chỉ cleanup ở happy path.

### 25.2. Khi process bị kill hoặc máy crash

`finally` có thể **không chạy** nếu process bị terminate cưỡng bức, node mất điện hoặc môi trường container dừng bất ngờ. Vì vậy production cần:

- Workspace names/metadata có owner và thời gian tạo.
- Job manager/periodic janitor dọn orphaned workspaces theo **TTL**.
- Chính sách xác nhận job không còn chạy trước khi xóa.
- Không để janitor xóa thư mục do user cấp qua raw path.
- Filesystem quotas, disk monitoring và alerting.
- Kiểm soát race giữa cleanup và job đang sử dụng.
- Retention và audit chính sách cho dữ liệu nhạy cảm.

### 25.3. Không xóa đệ quy path không đáng tin

~~~javascript
// TUYỆT ĐỐI KHÔNG đặt req.query.path vào recursive delete.
await fs.rm(req.query.path, { recursive: true, force: true });
~~~

Một cleanup operation dùng quyền của server, nên nguy cơ **path traversal/symlink/authorization** đặc biệt nghiêm trọng. Chỉ xóa workspace **do ứng dụng tạo** và có metadata/identity chính xác; khi cần cleanup theo ID, server phải resolve từ job registry tin cậy.

### 25.4. Xóa file không nhất thiết xóa vật lý mọi bytes

Filesystem snapshots, backups, journaling, SSD wear leveling và storage replication có thể giữ bản sao dữ liệu. Nếu yêu cầu bảo mật dữ liệu rất cao, cần chính sách **encryption at rest, key lifecycle, retention/storage controls** và đánh giá “secure deletion” đúng môi trường; `unlink` không bảo đảm xóa vật lý mọi bản sao.

## 26. Multi-tenant isolation: một job, một workspace

Giả sử một platform cho nhiều khách hàng upload tệp cùng lúc. Không nên dùng:

~~~text
/shared/tmp/current-upload.bin
/shared/tmp/result.csv
~~~

Nếu các requests cùng sử dụng một tên, có thể xảy ra **cross-request overwrite** và lộ dữ liệu. Dù tên không do attacker chọn, concurrency vẫn có thể gây lỗi.

### 26.1. Mô hình đề xuất

~~~text
Trusted private root
  |
  +-- tenant-independent random job workspace A
  |     +-- input.bin
  |     +-- output.bin
  |
  +-- tenant-independent random job workspace B
        +-- input.bin
        +-- output.bin
~~~

Tên workspace do API secure create tạo và **không dựa vào ID tenant dạng có thể dự đoán**. Job registry ghi actor/tenant/job ID, còn filesystem path là nội bộ.

### 26.2. Quyền theo tenant và service identity

Nếu nhiều tenants cùng chạy dưới một service account, POSIX `0700` chỉ phân tách service với users khác, **không tự phân tách tenants bên trong cùng process/identity**. Cần application-layer authorization, workspace ownership tracking, job isolation và giới hạn quyền của các tasks.

Đối với workloads rủi ro cao, cân nhắc **container/process identity tách biệt**, mount namespaces và storage policies theo tenant.

### 26.3. Output naming

Tên output có thể là literal `"result.pdf"` bên trong workspace unique; không cần mỗi file trong workdir đều có tên ngẫu nhiên. Điều quan trọng là **workspace đã private**, code được phép tạo tên đó và không có actor khác có thể chiếm tên.

## 27. Resource exhaustion và file tạm

Một attacker có thể tạo nhiều requests, mỗi request tạo file tạm an toàn về tên nhưng gây **disk exhaustion**.

Các giới hạn cần áp:

| Tài nguyên | Biện pháp |
| --- | --- |
| Tổng bytes upload | Request size limit, streaming cap |
| Disk bytes trên worker | Filesystem quota, free-space monitoring |
| Inodes / số file | Max files per job, directory quota |
| Số jobs đồng thời | Bounded queue, admission control |
| Thời gian sống của job | Deadline + cancellation |
| CPU/memory converter | Sandbox/container quotas |
| Kết quả nén/giải nén | Max expanded bytes/ratio/entries |
| Temp root capacity | Dedicated volume/quota, không dùng chung vùng hệ thống nhạy cảm |
| Logs | Không ghi dữ liệu file raw hoặc secrets |
| Orphaned workspaces | Cleanup TTL có ownership verification |

**Secure filename generation không thay rate limiting hoặc quotas.** Một tính năng upload phải có ngân sách tài nguyên từ khi nhận request đến lúc dọn dẹp.

## 28. Logging, error messages và đường dẫn nhạy cảm

Một đường dẫn tạm có thể chứa cấu trúc deployment hoặc các nội dung dễ liên hệ tới user nếu code đặt tên từ thông tin cá nhân.

Không nên log:

~~~text
Full temp path + raw filename + token + private file contents
~~~

Hướng tốt hơn là log structured metadata:

~~~json
{
  "event": "temp_job_failed",
  "job_id": "job_123",
  "operation": "document_conversion",
  "stage": "parse",
  "error_code": "INVALID_DOCUMENT",
  "cleanup_attempted": true
}
~~~

**Đây là log minh họa**, không phải dữ liệu thật. `job_id` phải do server quản lý và không mặc định đủ để cấp quyền đọc file.

### 28.1. Log injection và path injection là hai sink khác nhau

Một filename từ user có thể chứa newline, control chars hoặc HTML-like text. Nếu log raw filename, có thể làm sai cấu trúc log; nếu hiển thị lỗi trong dashboard, có thể gây HTML injection nếu dùng `innerHTML`. Hãy:

- Chỉ log metadata cần thiết.
- Dùng structured logging/field encoding.
- Mask secrets và giới hạn độ dài.
- Đưa text lên UI qua safe text binding.
- Không hiển thị absolute internal paths trong lỗi public.

## 29. Test đơn vị: hành vi phải có và không được có

Một bộ test về safe temporary path cần xác minh:

| Tình huống | Kỳ vọng |
| --- | --- |
| Tạo hai temp files liên tiếp | Hai path/handles khác nhau, đều đã tồn tại khi trả về |
| Hai jobs đồng thời | Không dùng chung workspace |
| File name trùng | Exclusive create báo lỗi, không ghi đè |
| User filename có `../` | Không quyết định internal temp path |
| User filename là absolute path | Không thay trusted root |
| Symlink ở tên đích | Không bị follow khi exclusive create trên filesystem hỗ trợ |
| File có nội dung nhạy cảm | Chỉ identity hợp quyền mới truy cập được |
| POSIX private dir | Permission phù hợp với contract |
| Windows ACL | Account ngoài phạm vi không đọc/ghi được |
| Exception khi ghi | Handle được đóng và file/workspace cleanup |
| Timeout/cancel job | Workdir được release hoặc đánh dấu orphan để cleanup |
| Process crash | Janitor xử lý workspace hết hạn có xác minh ownership |
| Shared volume | Không có tenant khác can thiệp |
| Output publish | Không overwrite unauthorized destination |
| Cross-device rename | Được xử lý bằng error/fallback phù hợp |
| Full disk/quota | Lỗi có kiểm soát và cleanup |
| Malicious archive entry | Extraction không thoát root |
| Log/error | Không lộ raw path/secrets |
| High concurrency | Giới hạn resource/jobs |
| Container restart | Không nhầm artifact cũ thành của job mới |

### 29.1. Không test bằng cách đụng file nhạy cảm thật

Khi kiểm chứng symlink hoặc path traversal, tạo **một sandbox test directory** và file mục tiêu vô hại bên trong thư mục thử nghiệm. Không sử dụng đường dẫn hệ thống quan trọng hay thực hiện ghi đè file thật để chứng minh một lỗ hổng.

## 30. Python pytest: kiểm chứng tạo workspace và cleanup

Ví dụ dùng `tmp_path` của pytest làm root riêng cho test:

~~~python
from pathlib import Path
import tempfile
import pytest

def create_job_workspace(trusted_root: Path):
    return tempfile.TemporaryDirectory(
        prefix="job-",
        dir=str(trusted_root),
    )

def test_two_jobs_have_distinct_directories(tmp_path):
    with create_job_workspace(tmp_path) as work1:
        with create_job_workspace(tmp_path) as work2:
            assert work1 != work2
            assert Path(work1).is_dir()
            assert Path(work2).is_dir()

    assert not Path(work1).exists()
    assert not Path(work2).exists()

def test_exclusive_create_does_not_overwrite(tmp_path):
    with create_job_workspace(tmp_path) as work:
        file_path = Path(work) / "input.bin"
        with file_path.open("xb") as handle:
            handle.write(b"first")

        with pytest.raises(FileExistsError):
            with file_path.open("xb"):
                pass

        assert file_path.read_bytes() == b"first"

def test_user_filename_does_not_choose_path(tmp_path):
    original_filename = "../other-tenant/report.csv"

    with create_job_workspace(tmp_path) as work:
        # original_filename chỉ là metadata không đi vào path.
        path = Path(work) / "input.bin"
        path.write_bytes(b"demo")

        assert path.parent == Path(work)
        assert "other-tenant" not in str(path)
        assert original_filename != path.name

def test_cleanup_runs_after_exception(tmp_path):
    holder = {}

    with pytest.raises(RuntimeError):
        with create_job_workspace(tmp_path) as work:
            holder["path"] = Path(work)
            (Path(work) / "input.bin").write_bytes(b"data")
            raise RuntimeError("converter failed")

    assert not holder["path"].exists()
~~~

**Các test trên chỉ chứng minh tính năng của workflow tempdir trong sandbox**, không thay kiểm chứng permission/ACL trên OS triển khai, worker process cleanup sau crash hay protection chống tác nhân cùng quyền có thể sửa filesystem.

### 30.1. Test sự tồn tại khác test quyền truy cập

`Path(work).exists()` chỉ xác nhận directory tồn tại, không chứng minh private. Trên POSIX có thể assert permission bits phù hợp nếu filesystem hỗ trợ, nhưng để test security boundary hoàn chỉnh cần **thử truy cập bằng một account khác** hoặc phân tích ACL/mount policy.

### 30.2. Race tests

Không nên cố chạy race vô hạn cho đến khi thành công trên CI. Test bằng exclusive creation và API semantics trước; nếu cần mô phỏng concurrency, dùng các tác vụ hữu hạn trong workspace kiểm soát, assert không overwrite. Các kiểm thử OS-specific symlink/hardlink cần chạy trên môi trường được phép và không tác động đường dẫn hệ thống thật.

## 31. Kiểm thử tích hợp khi dùng công cụ bên ngoài

Nếu tác vụ dùng image converter, PDF renderer hoặc archive extractor, bài test chỉ kiểm tra `TemporaryDirectory` là chưa đủ.

Cần assert:

1. Tệp đầu vào được ghi trong workdir riêng.
2. Command dùng executable và argv cố định; không nối user filename thành shell.
3. Input path không thể chứa flag/option injection do user.
4. Công cụ không được phép ghi ra ngoài output directory theo chính sách.
5. Dữ liệu đầu vào sai loại gây lỗi có kiểm soát, không để file nửa chừng bị công bố.
6. Đầu ra có MIME/content/size đúng yêu cầu.
7. Process timeout được kết thúc và descendants cleanup.
8. Workspace cleanup khi converter thất bại.
9. Concurrent tenants không dùng chung tên file/dir.
10. Artifact sau publish chỉ có actor/tenant phù hợp được truy cập.
11. Temp không bị phục vụ qua public static web root.
12. Log/stack traces không lộ internal temp path hoặc dữ liệu nhạy cảm.

## 32. Case study: pipeline kết xuất báo cáo PDF nhiều tenant

Giả sử một hệ thống quản lý cho tenant A và tenant B cùng yêu cầu xuất báo cáo. Tính năng tạo file CSV tạm, chạy converter rồi công bố PDF.

### 32.1. Thiết kế ban đầu

~~~python
# ANTI-PATTERN: tên do client quyết định, shared directory.
temp_csv = "/tmp/" + request_data["filename"] + ".csv"
temp_pdf = "/tmp/" + request_data["filename"] + ".pdf"

with open(temp_csv, "wb") as out:
    out.write(csv_bytes)

subprocess.run("csv-to-pdf " + temp_csv + " " + temp_pdf,
               shell=True)

return send_file(temp_pdf)
~~~

Những vấn đề:

- Path traversal nếu `filename` có separator/path components.
- Tên dự đoán được hoặc trùng giữa các jobs.
- Ghi file có thể overwrite hoặc follow symlink.
- Shell command injection hoặc argument injection.
- Không có auth/tenant ownership theo artifact.
- Không giới hạn timeout/CPU/disk.
- Không cleanup lúc lỗi.
- File result có thể bị tác vụ khác thay trước khi download.
- Path tạm bị trả cho web/download layer không có ranh giới rõ.

### 32.2. Thiết kế an toàn hơn

API chỉ nhận:

~~~json
{
  "report_id": "rpt_123",
  "format": "pdf"
}
~~~

Backend:

1. Authenticate actor; xác minh `report_id` thuộc tenant và role.
2. Tạo **server-side job ID** và quota cho tác vụ.
3. Tạo **private temporary directory** qua API nguyên tử.
4. Ghi `input.csv` với filename do code định nghĩa/exclusive create.
5. Gọi converter trusted qua argv array, có working directory và output path do code quản lý.
6. Chạy converter trong sandbox/low privilege; giới hạn CPU/memory/time/file size.
7. Xác minh output PDF trước khi công bố.
8. Lưu artifact vào storage chính thức theo **object ID/owner**, không dùng temp path làm URL.
9. Endpoint download kiểm tra quyền mỗi lần truy xuất.
10. Cleanup workspace trong `finally` và bằng orphan janitor nếu worker crash.

### 32.3. Data flow

~~~mermaid
flowchart TD
    A["Tenant request: report_id"] --> B["Authenticate + ACL"]
    B --> C["Job registry + quota"]
    C --> D["Secure TemporaryDirectory<br/>dưới private root"]
    D --> E["input.csv với exclusive create"]
    E --> F["Converter argv + sandbox"]
    F --> G["Validate PDF + size"]
    G --> H["Authorized permanent artifact ID"]
    H --> I["Download endpoint kiểm tra quyền"]
    D --> J["Cleanup finally / orphan janitor"]
    F --> J
    G --> J
~~~

### 32.4. Tiêu chí chấp nhận

- Tenant A không truy cập được nội dung của tenant B.
- Hai jobs đồng thời không có file name collision.
- Input có tên `../...` không ảnh hưởng temp path.
- Không có shell injection qua tên file.
- Symlink/collision trong thư mục kém tin cậy không bị dùng làm output.
- Tệp tạm có quyền phù hợp, không được public static server phục vụ.
- Converter timeout hoặc crash không để lại dữ liệu vô hạn.
- Output chỉ được publish sau validation.
- Download authorization không dựa vào độ khó đoán của tên tạm.
- Có audit cho job state mà không log secrets.

## 33. Những ngộ nhận thường gặp

**“Chỉ thêm random suffix là đủ.”** Không. Cần atomic creation, permissions, trusted parent directory và cleanup.

**“Tên dùng timestamp/PID nên hiếm khi trùng.”** Không bảo đảm uniqueness hoặc chống precreation; còn dễ đoán.

**“`/tmp` có sticky bit nên mọi thao tác an toàn.”** Không. Sticky bit không thay file-level permissions, symlink policy và atomic create.

**“Đã kiểm `not exists` rồi thì mở ghi an toàn.”** Không. Có TOCTOU giữa check và open.

**“`realpath` chắc chắn chặn symlink attack.”** Không nếu attacker vẫn có thể thay entries sau check.

**“`O_NOFOLLOW` chặn mọi symlink trong đường dẫn.”** Thông thường nó áp vào final component theo semantics OS; parent components cần kiểm soát riêng.

**“`chmod 0600` sau khi ghi là đủ.”** Không. Quyền nên phù hợp ngay lúc tạo, và đường dẫn được mở phải là đối tượng đúng.

**“`tempfile.mktemp` của Python là API temp file chuẩn nên an toàn.”** Nó tạo tên nhưng không tạo file, có race; dùng `mkstemp`/`TemporaryFile`.

**“`NamedTemporaryFile` luôn mở lại/xóa giống nhau trên POSIX và Windows.”** Không. Cần xét share/delete semantics và API/version.

**“Chỉ cần private directory thì tên upload có `../` cũng không sao.”** Không. Nếu đem path components của user vào open/extract, vẫn có path traversal.

**“Windows mode `0o600` chắc chắn bằng POSIX 0600.”** Không. Windows ACL quyết định quyền thực tế.

**“Symlink là dạng link duy nhất cần quan tâm.”** Không. Hard links, mounts, directory replacement và privileges cũng ảnh hưởng.

**“File tạm có tên ngẫu nhiên là quyền download.”** Không. Cần authorization theo actor/tenant/resource.

**“TemporaryDirectory tự dọn hết sau crash.”** Không. Cleanup context manager/finally không nhất thiết chạy nếu process bị kill hoặc máy mất điện.

**“`fs.rm(recursive)` phù hợp để xóa bất kỳ path nào user gửi.”** Không. Đó là primitive rất nguy hiểm; chỉ xóa workspace do app tạo/xác minh.

**“Atomic rename đồng nghĩa không ghi đè file khác.”** Không. Một số rename/replace APIs cho phép overwrite; cần no-overwrite semantics riêng.

**“Temp path an toàn nghĩa là nội dung upload an toàn.”** Không. Parser, zip slip, content type và resource exhaustion là rủi ro riêng.

**“`shell=False` giải quyết mọi rủi ro path.”** Không. Nó tách argv khỏi shell, nhưng công cụ vẫn nhận path/options và có thể truy cập filesystem ngoài ý định.

**“Container filesystem tạm luôn cô lập mọi tenant.”** Không. Shared volumes, service identity và mounts có thể tạo vùng chung.

**“Dọn file bằng unlink đảm bảo xóa vật lý mọi bản sao.”** Không. Snapshots, backups và SSD/storage semantics có thể giữ dữ liệu.

## 34. Checklist code review cho Safe temporary path

1. Vì sao cần filesystem temp? Có thể dùng streaming/in-memory với limits không?
2. Temp root được chọn từ **deployment config đáng tin**, không từ request/CMS?
3. Root có ownership/ACL/permissions được kiểm soát trên đúng OS?
4. Có sử dụng **API secure temp create** thay tên dự đoán được?
5. Có chỗ nào dùng `mktemp`/`tmpnam` hoặc timestamp/PID tạo filename?
6. Có check-then-create bằng `exists` rồi `open("w")` không?
7. File creation có dùng exclusive create khi cần và không overwrite?
8. Quyền tạo ban đầu có đúng `0600`/`0700` hoặc ACL tương đương?
9. Có thư mục tạm riêng cho mỗi job/tenant operation?
10. Tên từ upload/client có bị đưa vào absolute path, prefix, output path hoặc extractor không?
11. Filename gốc có được lưu **như metadata**, không như filesystem location?
12. Có symlink/hardlink/TOCTOU nếu root hoặc parent writable bởi actor khác?
13. Có lạm dụng string startswith thay path-aware containment?
14. Nếu bắt buộc xử lý untrusted paths, có dùng directory handles/no-follow semantics thích hợp?
15. Có giữ file descriptor/handle thay vì reopen path khi không cần?
16. External converter có chạy bằng argv, không qua shell interpolation?
17. Temp file có thể bị đọc/sửa bởi process kém tin cậy trong lúc converter chạy?
18. File upload/extracted archive có safe extraction, type/size/entry limits?
19. Có disk, inode, CPU/memory, file count, timeout và concurrency quotas?
20. Có cleanup khi success, validation error, process error và timeout?
21. Có orphan cleanup sau crash với kiểm tra job ownership và TTL?
22. Có recursive delete trên path từ user hoặc dữ liệu chưa xác minh không?
23. Khi publish, có atomicity/durability/no-overwrite semantics đúng requirement?
24. Destination có được xác định bằng actor/tenant authorization?
25. Có xử lý cross-filesystem rename, disk full và partial write không?
26. Temp root có bị static web server hoặc backup pipeline expose không?
27. Logs/errors có lộ absolute paths, secrets hoặc user filenames raw không?
28. Có test POSIX permissions và Windows ACL nếu hỗ trợ đa nền tảng?
29. Có test concurrency, path collision, symlink trong sandbox và cleanup?
30. Sau thay đổi OS/storage/container runtime, có regression tests lại boundary không?

## 35. Bài tập thực hành

### Bài 1 — Tên tạm theo request ID

Một service ghi `/tmp/upload-{request_id}.bin` rồi mở bằng `open("wb")`.

**Yêu cầu:** xác định các rủi ro về predictable name, collision, symlink, permissions và TOCTOU. Viết lại bằng `tempfile.TemporaryDirectory` hoặc `mkstemp` với root đáng tin.

### Bài 2 — Exclusive create

Một lập trình viên dùng `if not exists: open(path, "wb")`.

**Yêu cầu:** giải thích thời điểm tạo race; thay bằng atomic exclusive create, test rằng file có sẵn không bị ghi đè.

### Bài 3 — Tên file upload

Người dùng gửi original filename `../../other-tenant/result.pdf`.

**Yêu cầu:** giải thích vì sao dùng `Path(workdir)/filename` không an toàn. Thiết kế metadata riêng và internal temp filename do server sinh.

### Bài 4 — Windows và POSIX

Một hệ thống chạy trên Linux và Windows, dùng temp files để lưu token bí mật trong vài giây.

**Yêu cầu:** mô tả quyền POSIX `0600`/`0700` và ACL Windows, behavior khác nhau của NamedTemporaryFile khi reopen/delete, và integration test bằng account ít quyền.

### Bài 5 — Archive extraction

Backend giải nén một archive vào một private TemporaryDirectory.

**Yêu cầu:** giải thích vì sao directory private không tự chặn archive entry path traversal, symlink entries, decompression bomb; đề xuất safe extraction và quotas.

### Bài 6 — Dọn dẹp khi crash

Một worker bị kill nên `finally` không chạy, để lại hàng nghìn temporary directories.

**Yêu cầu:** thiết kế janitor theo job registry, TTL, ownership, active-job verification, log metrics và quota; nêu vì sao không được xóa recursive bằng path do request gửi.

### Bài 7 — Atomic publish

Một job xuất PDF ra temp rồi gọi `os.replace(temp, destination)`; destination do client chọn.

**Yêu cầu:** tách atomicity khỏi authorization; thiết kế object ID/approved destination và quy tắc create-if-absent hoặc overwrite có quyền.

### Bài 8 — Multi-tenant converter

Tenant A và B chạy cùng converter với một service account.

**Yêu cầu:** thiết kế private per-job workspaces, fixed argv, sandbox, quyền đọc file, output checks, no cross-tenant access, và kiểm thử concurrency.

## 36. Tổng kết

**Safe temporary path** là một phần quan trọng của phòng chống injection và bảo vệ filesystem: một chuỗi tên file do nguồn ngoài chọn có thể vô tình trở thành **chỉ dẫn chọn đối tượng để đọc, ghi, thay thế, chạy hoặc xóa**. Các lỗi phổ biến gồm predictable names, check-then-create races, symlink following, path traversal, permissions sai và dọn dẹp thiếu kiểm soát.

Mẫu phòng vệ chính là **tạo file/directory tạm bằng API chuyên dụng với atomic creation**, dùng **private trusted root**, **quyền hạn chế ngay từ đầu**, và ưu tiên giữ **file handle** thay vì liên tục phân giải lại tên. Khi tên file gốc đến từ user, hãy coi đó là **metadata**, không phải filesystem path. Trường hợp cần nhiều file nên dùng **workspace riêng cho mỗi job** và internal filenames do code kiểm soát.

Temporary path an toàn vẫn phải đi cùng **content validation, parser sandbox, quotas, authorization theo tenant, command/argument safety, atomic publish và cleanup cả khi crash**. Đường dẫn tạm không phải capability token; xóa file không luôn xóa mọi bản sao vật lý. Nguyên tắc xuyên suốt module là **không trao cho dữ liệu không tin cậy quyền quyết định cú pháp, ranh giới hay đối tượng mà hệ thống có đặc quyền sẽ thao tác**.

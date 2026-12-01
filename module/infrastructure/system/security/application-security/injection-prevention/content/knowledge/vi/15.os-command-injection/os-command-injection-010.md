# Exit code validation: kiểm tra mã thoát an toàn khi gọi lệnh hệ điều hành

> **Chương:** OS command injection  
> **Bài học:** Exit code validation  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Nội dung liên hệ SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau khi học bài này, bạn có thể:

1. Giải thích **exit code** là gì và phân biệt trạng thái chạy tiến trình với **kết quả nghiệp vụ**.
2. Nhận diện các nhánh cần xử lý: chạy không được, kết thúc bình thường, thoát với mã lỗi, bị signal/kill, timeout, output sai và tác động từng phần.
3. Áp dụng kiểm tra mã thoát theo **hợp đồng của đúng executable**, không mặc định mọi mã khác `0` đều đồng nghĩa một kiểu lỗi.
4. Gọi tiến trình bằng **executable và danh sách đối số riêng**, không đưa dữ liệu ngoài vào chuỗi shell; phòng ngừa thêm **argument/option injection**.
5. Viết các mẫu xử lý đúng với Python `subprocess`, Node.js `child_process`, Java `ProcessBuilder` và script shell.
6. Phân loại lỗi để log, giám sát và phản hồi API mà không lộ `stderr`, đường dẫn, secret hoặc nội dung nhạy cảm.
7. Thiết kế unit/integration test chứng minh hành vi an toàn khi exit code, tín hiệu, timeout, output và quyền tài nguyên thay đổi.

## 1. Exit code là gì?

Khi hệ điều hành tạo một tiến trình, chương trình đó có thể **kết thúc và báo trạng thái** cho tiến trình cha. Trạng thái thường được diễn giải dưới dạng **exit code** (mã thoát).

Theo quy ước phổ biến của nhiều công cụ Unix/Linux:

- `0`: công cụ báo hoàn thành thành công theo **định nghĩa của chính công cụ**.
- Mã khác `0`: một trạng thái khác; có thể là “không tìm thấy”, “đầu vào sai”, “lỗi hệ thống”, “không được phép”, “có thay đổi” hoặc “thao tác thất bại”.
- Tiến trình kết thúc do **signal** là một trường hợp riêng; API của ngôn ngữ lập trình có thể biểu diễn nó khác exit code bình thường.

Tuy vậy, **exit code không phải bằng chứng tổng quát rằng nghiệp vụ đã thành công, dữ liệu đã được ghi đầy đủ hoặc hành động được phân quyền**. Nó chỉ là một tín hiệu từ chương trình con; ý nghĩa phải tra theo contract của executable, phiên bản và cách gọi.

Ví dụ lệnh `grep` thường quy định:

| Trạng thái của `grep` | Exit code thường dùng | Ý nghĩa cho API tìm kiếm |
|---|---:|---|
| Tìm được một dòng khớp | `0` | Có kết quả |
| Không tìm thấy dòng khớp | `1` | Không có kết quả; có thể là kết quả nghiệp vụ bình thường |
| Gặp lỗi | Thường `2` hoặc mã lỗi được tài liệu hóa | Lỗi kỹ thuật cần xử lý |

Ví dụ này áp dụng cho những triển khai `grep` thông dụng; **không lấy bảng mã của `grep` để suy luận trạng thái của `git`, `curl`, trình biên dịch hoặc một script nội bộ**.

## 2. Exit code validation là gì?

**Exit code validation** là việc ứng dụng **đợi tiến trình có kết quả cuối cùng**, đọc trạng thái kết thúc, đối chiếu với **tập trạng thái được phép của thao tác**, rồi quyết định:

- Trả về kết quả thành công đúng nghĩa.
- Trả trạng thái nghiệp vụ bình thường như “không tìm thấy”.
- Báo lỗi kỹ thuật có kiểm soát.
- Dừng chuỗi xử lý và không thực hiện các bước phụ thuộc.
- Ghi log, số liệu vận hành hoặc phát cảnh báo phù hợp.
- Nếu thao tác có side effect, **kiểm tra trạng thái cuối cùng** hoặc thực hiện khôi phục/đối soát khi cần.

Về mặt mô hình:

```text
Request đã xác thực / dữ liệu đã validate
                  |
                  v
   Chọn executable + argv cố định/giới hạn
                  |
                  v
        Khởi chạy subprocess
                  |
        +---------+----------+
        |                    |
        v                    v
   Spawn thất bại      Spawn thành công
        |                    |
        v                    v
   Lỗi kỹ thuật        Đợi tiến trình
                             |
                 +-----------+------------+
                 |           |            |
                 v           v            v
              Timeout     Bị signal     Thoát bình thường
                 |           |            |
                 v           v            v
             Lỗi có      Lỗi có       Đối chiếu exit code
             kiểm soát   kiểm soát           |
                                  +----------+----------+
                                  |          |          |
                                  v          v          v
                               Success   No match    Failure
                                  |          |          |
                                  +----------+----------+
                                             |
                                             v
                                  Kiểm tra output/side effect
                                  rồi mới trả kết quả API
```

Đối chiếu exit code phải là một bước trong **quy trình điều khiển tiến trình an toàn**, không phải dòng `if (returncode == 0)` đứng độc lập.

## 3. Liên hệ trực tiếp với OS command injection

**OS command injection** xảy ra khi dữ liệu không đáng tin cậy được đưa vào một chuỗi lệnh mà **shell hoặc một interpreter lệnh** đọc như cú pháp, thay vì chỉ làm dữ liệu.

Ví dụ Python không an toàn:

```python
import subprocess

def search_unsafe(term):
    command = "grep " + term + " /srv/app/catalog.txt"
    return subprocess.run(command, shell=True)
```

`shell=True` cho shell diễn giải **cả chuỗi** `command`. Nếu `term` chứa cú pháp shell, người gửi có thể làm thay đổi ý nghĩa chương trình được thực thi.

Một lập trình viên có thể thêm:

```python
completed = subprocess.run(command, shell=True)
if completed.returncode != 0:
    raise RuntimeError("Command failed")
```

Việc kiểm tra exit code ở đây **không sửa lỗi injection**. Khi shell đã thực thi cú pháp không mong muốn, mã thoát có thể phản ánh lệnh cuối, wrapper hoặc hành vi do attacker điều khiển. Hành động ngoài ý định có thể đã xảy ra **trước** khi process trả kết quả.

**Nguyên tắc:** 

1. Trước tiên, **loại bỏ nhu cầu gọi shell** nếu có API thư viện trực tiếp.
2. Nếu phải tạo process, dùng **executable được chọn từ code đáng tin + danh sách đối số riêng**, không tạo một shell command string từ input.
3. Kiểm soát **ngữ nghĩa option và path** của executable.
4. Sau đó mới **kiểm tra exit code** và kết quả thực tế theo contract.
5. Giới hạn quyền process/DB/file/network để giảm tác động nếu còn lỗi.

Exit code validation là một phần của **kiểm soát hậu quả và tính đúng đắn**, không phải biện pháp thay thế chống injection tại sink.

## 4. Bốn câu hỏi trước khi tin một exit code

Trước khi viết điều kiện `returncode == 0`, trả lời:

1. **Chương trình nào trả mã này?** Có đúng executable dự định, đường dẫn và phiên bản không? Có wrapper hoặc shell trung gian không?
2. **Mã có ý nghĩa gì?** `0` có xác nhận hành động cần thiết hay chỉ xác nhận lệnh đã chạy? `1` là “no match” hay lỗi?
3. **Tiến trình đã kết thúc thật chưa?** Có chờ `wait`/`communicate`/`close` hay chỉ thấy process được tạo? Có bị timeout/signal?
4. **Hậu điều kiện nghiệp vụ đã được xác minh chưa?** Dữ liệu đúng, file tồn tại, checksum phù hợp, đối tượng đúng quyền, không có cập nhật một phần?

Ví dụ, một công cụ tải nội dung có thể kết thúc với exit `0` mặc dù server HTTP trả trạng thái ứng dụng không mong muốn nếu chế độ lỗi HTTP chưa được bật. Một công cụ đồng bộ có thể báo thành công với cảnh báo cần xử lý hoặc chỉ hoàn tất một giai đoạn. Một chương trình tự viết có thể dùng những exit codes hoàn toàn khác.

**Không xây quy tắc bảo mật trên giả định “mọi exit 0 là đã được phép”.** Quyền phải được kiểm tra **trước** khi lệnh chạy và bất kỳ side effect nào phải được xác minh theo use case.

## 5. Phân biệt các kết quả tiến trình

| Tình huống | Biểu hiện thường gặp | Xử lý |
|---|---|---|
| Không tìm được executable | Exception khi spawn, ví dụ `FileNotFoundError` | Lỗi cấu hình/deployment; không xem là no-match |
| Không có quyền chạy executable | Exception OS, ví dụ `PermissionError` | Lỗi quyền; kiểm tra principal, không tự chạy bằng admin |
| Process chạy và trả `0` | Exit bình thường | Chỉ đánh dấu thành công khi contract và hậu điều kiện phù hợp |
| Process chạy và trả mã no-match | Ví dụ `grep` trả `1` | Kết quả nghiệp vụ bình thường nếu endpoint cho phép |
| Process trả mã lỗi | Mã ngoài tập hợp lệ | Fail closed; không chạy bước phụ thuộc |
| Process bị signal/kill | Trạng thái termination riêng | Không suy là success; có thể có side effect một phần |
| Timeout | Quá ngân sách thời gian | Dừng tiến trình, thu dọn, báo lỗi kiểm soát |
| Trả `0` nhưng output không hợp đồng | JSON lỗi, thiếu file, hash lệch | Kết quả nghiệp vụ/verification thất bại |
| Trả nonzero sau khi đã ghi một phần | Lệnh lỗi giữa chừng | Kiểm tra/rollback/đối soát side effect |
| Shell pipeline/wrapper | Mã của shell hoặc bước cuối | Phải xem semantics của wrapper; tránh tin mã thoát thay cho từng bước |

Trong Python `subprocess` trên hệ POSIX, một `returncode` **âm** thường biểu thị tiến trình con bị chấm dứt bởi signal tương ứng. Trên các môi trường khác, cách mã hóa khác; đừng giả định mọi số âm đều là signal trên Windows.

Trong Node.js, sự kiện kết thúc có thể cung cấp `code` và `signal` riêng; khi process bị signal, `code` có thể là `null`. Khi spawn không thành công, sự kiện `error` cũng cần xử lý.

## 6. Không phải mọi nonzero đều là một lỗi

Một chính sách sai thường gặp:

```python
if result.returncode != 0:
    return {"error": "Search failed"}, 500
```

Với chức năng search dùng `grep`, **không tìm thấy** là một kết quả hợp lệ. Gộp `1` với lỗi hệ thống khiến endpoint trả `500` cho mọi truy vấn không có kết quả; có thể kích hoạt retry vô ích và tạo sai số liệu vận hành.

Ngược lại, chấp nhận mọi mã `0` hoặc `1` trong một chương trình có contract khác cũng sai.

Hãy lập **bảng trạng thái theo công cụ**:

| Công cụ/tác vụ | Ví dụ trạng thái hợp lệ | Ý nghĩa |
|---|---|---|
| `grep` | `0`, `1` | Có khớp / không khớp; lỗi khác tùy triển khai |
| `git diff --quiet` | `0`, `1` | Không khác biệt / có khác biệt; lỗi khác được xử lý riêng |
| Compiler | `0` thông thường | Biên dịch thành công theo tool; cần kiểm tra artifact và cảnh báo theo policy |
| Công cụ sao lưu | Theo tài liệu/version cụ thể | Có thể phân biệt thành công, một phần, warning, lỗi |
| CLI nội bộ | Do team định nghĩa bằng contract versioned | Có thể có enum success/no-op/invalid/config/system failure |

Đây là **ví dụ minh họa**, không phải bảng mã thay thế tài liệu công cụ. Đặc biệt, với script nội bộ, hãy công bố ý nghĩa exit code trong tài liệu giao diện của script và test tương ứng.

## 7. Python: subprocess.run và kiểm tra exit code

### 7.1. Mẫu an toàn hơn cho tìm chuỗi

Giả sử API cần trả boolean xem một chuỗi có xuất hiện trong file dữ liệu **cố định và được phép đọc** hay không. Nếu có thể, nên dùng thư viện Python để đọc và tìm chuỗi, không gọi `grep`. Khi bắt buộc phải dùng CLI được cài trên Linux, một ví dụ:

```python
import subprocess

CATALOG = "/srv/app/catalog.txt"

class SearchFailure(Exception):
    pass

def catalog_contains(term: str) -> bool:
    if not isinstance(term, str) or not (1 <= len(term) <= 100):
        raise ValueError("Invalid search term")
    if "\x00" in term:
        raise ValueError("NUL is not allowed")

    argv = [
        "/usr/bin/grep",
        "-F",
        "-q",
        "-e", term,
        "--",
        CATALOG
    ]

    try:
        result = subprocess.run(
            argv,
            shell=False,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=3,
            check=False
        )
    except subprocess.TimeoutExpired as exc:
        raise SearchFailure("Search timed out") from exc
    except OSError as exc:
        raise SearchFailure("Search process could not start") from exc

    if result.returncode == 0:
        return True
    if result.returncode == 1:
        return False

    raise SearchFailure("Search tool failed")
```

**Các lớp bảo vệ khác nhau:**

- `argv` là một **danh sách đối số**: input không được ghép vào shell command.
- `shell=False` tránh một lớp diễn giải cú pháp shell.
- `/usr/bin/grep` là executable cụ thể, không lấy tên chương trình từ client.
- `-F` tìm literal string thay vì regex.
- `-e` cho phép truyền keyword như một pattern **dù bắt đầu bằng dấu `-`**, tránh nó bị hiểu như option.
- `--` đánh dấu kết thúc option trước tên file (được hỗ trợ bởi GNU/BSD grep trong các môi trường tương ứng).
- File đích là đường dẫn được server chọn; caller không điều khiển file path.
- `timeout` chặn việc chờ vô hạn trong ví dụ; `stdin/stdout/stderr` không cần dữ liệu nên bị tách khỏi request.
- Mã `0`/`1` được map sang đúng hai trạng thái nghiệp vụ; mọi mã khác, bao gồm termination bất thường, là lỗi.
- Không trả nguyên `stderr` hoặc số mã lỗi cho client như dữ liệu bảo mật.

**Lưu ý tinh tế của `grep -q`:** một số triển khai như GNU grep có thể trả `0` ngay khi thấy match **kể cả có lỗi đọc ở vị trí khác**. Do đó ví dụ phù hợp với yêu cầu **“có tìm thấy chuỗi hay không”** trên file được quản lý, nhưng **không phải cơ chế xác minh tính toàn vẹn toàn file**. Nếu nghiệp vụ cần chắc chắn đọc hết file không lỗi, hãy dùng API đọc file và kiểm chứng lỗi I/O, hoặc một công cụ/chế độ có contract khác.

Trên Windows, `/usr/bin/grep` và cách mã signal này không áp dụng; hãy dùng API hoặc executable được xác nhận trong môi trường tương ứng.

### 7.2. Vì sao check=False ở đây là có chủ đích?

`subprocess.run` có tùy chọn `check=True`. Khi được bật, Python ném `CalledProcessError` nếu exit code khác `0`. Nhưng với `grep`, mã `1` là trạng thái no-match bình thường. Việc dùng `check=False` cho phép ứng dụng phân loại **cả 0 và 1** rồi fail với các mã khác.

Nếu tác vụ chỉ có một trạng thái thành công hợp lệ (`0`), `check=True` có thể phù hợp, miễn là:

- Bắt `CalledProcessError` và không lộ nội dung exception/stderr ra response.
- Vẫn xử lý riêng `TimeoutExpired` và `OSError`.
- Vẫn xác minh output/side effect khi contract yêu cầu.
- Không tin rằng `check=True` chặn command injection.

Ví dụ:

```python
try:
    completed = subprocess.run(
        ["/usr/bin/tool", "--fixed-operation"],
        check=True,
        timeout=5,
        capture_output=True,
        text=True
    )
except subprocess.CalledProcessError:
    # Nonzero exit: điều tra nội bộ, trả lỗi chung ra API.
    raise ServiceError("Operation failed")
except subprocess.TimeoutExpired:
    raise ServiceError("Operation timed out")
except OSError:
    raise ServiceError("Could not start operation")
```

Đây là ví dụ giả định `/usr/bin/tool` tồn tại và có contract thành công bằng `0`. `capture_output=True` có thể tích lũy output trong bộ nhớ; với output lớn hoặc không tin cậy, cần **giới hạn kích thước/streaming hoặc không capture**, không dùng nguyên mẫu cho tiến trình có output không giới hạn.

## 8. Argument injection vẫn có thể xảy ra khi không dùng shell

Không qua shell **không có nghĩa executable không có parser riêng**. Nhiều chương trình đọc đối số bắt đầu bằng `-` hoặc `--` như option, nhận expression, regex, path, URL hay cấu hình từ file.

Ví dụ sai về ngữ nghĩa:

```python
subprocess.run([
    "/usr/bin/grep",
    user_term,
    "/srv/app/catalog.txt"
], shell=False)
```

Ở đây `user_term` là một argv element, nên nó không trở thành dấu `;` hoặc pipeline của shell. Nhưng nếu nó bắt đầu bằng ký tự `-`, `grep` có thể diễn giải thành option.

Cách tránh ở ví dụ phần 7 là dùng `-e` đứng trước argument pattern:

```python
[
  "/usr/bin/grep",
  "-F", "-q", "-e", user_term,
  "--", "/srv/app/catalog.txt"
]
```

Tuy nhiên:

- Không phải mọi executable hỗ trợ `--`.
- Cú pháp `-e` chỉ đúng với những công cụ hỗ trợ option đó.
- Một số CLI coi chuỗi bắt đầu bằng `@`, dấu `=` hoặc prefix khác là **response file/config/option đặc biệt**.
- Input không tin cậy có thể là **đường dẫn** có symlink/traversal, không chỉ dấu gạch đầu dòng.
- Một số CLI tự chạy subcommand, script hoặc chương trình khác dựa trên argument.

Vì vậy, phải **đọc hợp đồng argument của chính công cụ**, dùng option cố định, validator theo nghiệp vụ, đường dẫn được kiểm soát và quyền tối thiểu. Exit code chỉ cho biết công cụ đã kết thúc ra sao; nó **không thể phát hiện mọi lựa chọn option sai** nếu CLI coi lựa chọn đó là hợp lệ.

## 9. Node.js: chờ sự kiện kết thúc và phân biệt code/signal/error

Trong Node.js:

- `child_process.exec(...)` thường chạy command string qua shell; không thích hợp cho dữ liệu ngoài được ghép thành lệnh.
- `spawn(file, args, options)` và `execFile(file, args, ...)` có thể truyền executable/argv có cấu trúc, mặc định không cần shell theo cách sử dụng thông thường.
- `spawn` là bất đồng bộ; tạo đối tượng process **không đồng nghĩa process đã thành công**.
- Cần phân biệt sự kiện `error` khi không spawn được với `close` khi stream đã đóng và tiến trình đã kết thúc.

Ví dụ với công cụ `grep` trên Linux:

```javascript
const { spawn } = require("node:child_process");

function catalogContains(term) {
  if (typeof term !== "string" ||
      term.length < 1 || term.length > 100 ||
      term.includes("\0")) {
    return Promise.reject(new Error("Invalid search term"));
  }

  return new Promise((resolve, reject) => {
    const child = spawn(
      "/usr/bin/grep",
      ["-F", "-q", "-e", term, "--", "/srv/app/catalog.txt"],
      {
        shell: false,
        stdio: "ignore",
        timeout: 3000
      }
    );

    child.once("error", () => {
      reject(new Error("Search process failed to start"));
    });

    child.once("close", (code, signal) => {
      if (signal !== null || code === null) {
        reject(new Error("Search process was interrupted"));
        return;
      }
      if (code === 0) {
        resolve(true);
      } else if (code === 1) {
        resolve(false);
      } else {
        reject(new Error("Search process failed"));
      }
    });
  });
}
```

`Promise` chỉ chấp nhận lần hoàn tất đầu tiên; Node có thể phát `close` sau `error` trong một số trường hợp, nhưng phần xử lý không được trả success nếu spawn đã lỗi. Ví dụ không thu thập output vì `grep -q` chỉ cần tín hiệu có/không có kết quả.

Ở đây `timeout` kích hoạt kết thúc process theo cơ chế Node; đường lỗi được phân loại thông qua `signal/code`, nhưng không thể mặc định cách ngắt process giống nhau trên mọi OS. Nếu tác vụ phải quản lý **process tree**, child tự sinh thêm process hoặc cleanup phức tạp, cần thiết kế hủy bỏ và giám sát riêng.

Với API web, handler nên map lỗi kỹ thuật sang thông báo chung và log chi tiết có kiểm soát; **không** trả đối tượng `Error` hay `stderr` thô cho client.

## 10. Java: ProcessBuilder, waitFor và exitValue

`ProcessBuilder` cho phép cung cấp executable và argv như các phần tử riêng, tránh phải chạy `sh -c` hoặc `cmd.exe /c` khi không cần.

```java
import java.io.IOException;
import java.util.concurrent.TimeUnit;

public final class CatalogSearch {
    public static boolean contains(String term)
            throws IOException, InterruptedException {

        if (term == null || term.isEmpty() ||
            term.length() > 100 || term.indexOf('\0') >= 0) {
            throw new IllegalArgumentException("Invalid term");
        }

        ProcessBuilder builder = new ProcessBuilder(
            "/usr/bin/grep",
            "-F", "-q", "-e", term,
            "--", "/srv/app/catalog.txt"
        );

        // Java 9+: output không dùng đến.
        builder.redirectInput(ProcessBuilder.Redirect.PIPE);
        builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        builder.redirectError(ProcessBuilder.Redirect.DISCARD);

        Process process = builder.start();
        try {
            boolean finished = process.waitFor(3, TimeUnit.SECONDS);
            if (!finished) {
                process.destroyForcibly();
                process.waitFor();
                throw new IOException("Search process timed out");
            }

            int code = process.exitValue();
            if (code == 0) return true;
            if (code == 1) return false;
            throw new IOException("Search process failed");
        } catch (InterruptedException e) {
            process.destroyForcibly();
            Thread.currentThread().interrupt();
            throw e;
        }
    }
}
```

Các điểm cần hiểu:

- `builder.start()` chỉ xác nhận việc tạo process theo khả năng runtime; **không** phải công cụ hoàn thành tác vụ.
- `waitFor(timeout, unit)` cho biết process đã kết thúc trong thời gian quy định chưa.
- Chỉ gọi `exitValue()` khi đã biết process kết thúc, hoặc chuẩn bị xử lý `IllegalThreadStateException` nếu chưa.
- `destroyForcibly()` có thể không đồng bộ tức thì trên mọi nền tảng; ví dụ đợi tiếp để thu dọn, nhưng production cần chính sách shutdown/process tree rõ ràng.
- Nếu thread bị interrupt, phải xử lý và khôi phục interrupt flag phù hợp.
- `Redirect.DISCARD` cần Java 9+; các phiên bản cũ cần phương án xử lý stream tương đương.
- `Redirect.PIPE` cho input là default; với công cụ không đọc stdin, có thể **đóng output stream của process** để gửi EOF. Nếu công cụ có thể chờ stdin hoặc sinh nhiều output, phải thiết kế giao tiếp/streaming để tránh deadlock.
- Không đưa raw `term` vào câu lệnh shell; những tham số khác đều được định nghĩa bởi server.

Khi dùng `Runtime.exec(String)`, không nên suy rằng nó có cùng cách parse với một shell Unix; nhiều API có tokenizer riêng. Dùng `ProcessBuilder` với **danh sách token có chủ đích** giúp rõ ràng hơn.

## 11. Shell script: capture exit code đúng thời điểm

Có trường hợp task là một script **cố định do đội phát triển kiểm soát**. Dù vậy, shell là interpreter có cú pháp phức tạp; tránh đưa raw input thành một đoạn script hoặc truyền trực tiếp vào `sh -c`.

Khi một script cần phân loại kết quả của một command:

```bash
#!/usr/bin/env bash

# Ví dụ minh họa: file và option cố định, term là tham số.
term=$1

if grep -F -q -e "$term" -- /srv/app/catalog.txt; then
    printf 'found\n'
else
    code=$?
    if [ "$code" -eq 1 ]; then
        printf 'not-found\n'
    else
        printf 'search-error\n' >&2
        exit 2
    fi
fi
```

Các điểm tinh tế:

- Dấu ngoặc kép quanh `"$term"` giúp shell truyền **một argument**, không tự tách theo khoảng trắng hoặc globbing.
- `-e` và `--` bảo vệ **option parsing** của `grep` trong ví dụ, không chỉ shell parsing.
- `$?` được lưu **ngay sau** nhánh command thất bại; nếu chạy `echo`/`printf` trước rồi mới đọc `$?`, mã đã bị thay bởi lệnh mới.
- `if grep ...; then ... else ...` phân biệt `0` với các mã khác, không làm rơi trạng thái `1`.
- Nếu script chạy nhiều lệnh nối tiếp, phải định nghĩa rõ mã thoát của **toàn bộ script**.

Cảnh báo: `grep -q` có hành vi đặc biệt liên quan lỗi đọc như đã nêu; nếu cần xác minh tính toàn vẹn của input, phải dùng quy trình khác.

**Không dùng `|| true` như cách xử lý lỗi chung:**

```bash
do_important_work || true
echo "success"
```

Mẫu này có thể **che mã lỗi** và khiến wrapper trả `0` dù thao tác chính thất bại. Nếu một lỗi có thể được bỏ qua theo nghiệp vụ, hãy **phân loại mã cụ thể** và ghi nhận lý do rõ ràng.

## 12. Pipeline, wrapper và nguy cơ mã thoát bị che

Giả sử shell chạy:

```bash
command_a | command_b
```

Trong nhiều shell, status của pipeline mặc định phản ánh **lệnh cuối cùng**; do đó `command_a` có thể lỗi nhưng `command_b` trả `0`. Nếu ứng dụng chỉ nhìn exit code của toàn chuỗi pipeline, lỗi bước đầu có thể bị che.

Trong Bash, `set -o pipefail` giúp pipeline trả lỗi khi có lệnh trong pipeline thất bại, theo quy tắc cụ thể của Bash. Nhưng:

- `pipefail` **không** phải tính năng bắt buộc của mọi POSIX `/bin/sh`.
- Nó không tự cung cấp ngữ nghĩa “thành công nghiệp vụ”.
- Nó không thay kiểm tra riêng từng bước hoặc khôi phục side effect.
- `set -e` có ngoại lệ theo ngữ cảnh `if`, pipeline, hàm và shell; không nên dựa duy nhất vào đó để chứng minh mọi lỗi đã được xử lý.

Ví dụ:

```bash
#!/usr/bin/env bash
set -o pipefail

trusted_generator | trusted_consumer
code=$?

if [ "$code" -ne 0 ]; then
    printf 'pipeline failed\n' >&2
    exit 1
fi
```

Ví dụ này chỉ phù hợp khi **hai command đều do code tin cậy định nghĩa**, không có input không tin cậy được chèn vào text shell. Nếu application code có thể tổ chức streaming/pipe bằng API process trực tiếp, việc quản lý từng process và exit code riêng thường dễ kiểm soát hơn.

### 12.1. Wrapper và nested command

Khi gọi `sh -c "..."`, `cmd.exe /c "..."`, PowerShell `-Command`, một script/batch wrapper hoặc launcher khác, caller có thể chỉ nhận exit code **của wrapper**. Wrapper có thể chuyển tiếp, biến đổi hoặc bỏ qua mã của tiến trình bên trong.

Hãy quyết định:

- Chương trình nào là **đơn vị có contract exit code**?
- Wrapper có `exit` đúng trạng thái của bước quan trọng không?
- Nếu có nhiều bước, kết quả cuối có xác minh các bước **đều** đạt yêu cầu không?
- Nếu bị timeout/kill, wrapper có để process con tiếp tục chạy không?

**Ưu tiên gọi executable đích trực tiếp**, truyền argv và kiểm tra trạng thái của chính tiến trình cần giám sát.

## 13. Windows: exit code, PowerShell và cmd

Trên Windows, cách mã thoát được biểu diễn và cách shell quản lý trạng thái khác Unix/POSIX.

Với PowerShell:

- `$LASTEXITCODE` phản ánh exit code từ chương trình native mới chạy gần nhất trong những ngữ cảnh tương ứng.
- `$?` biểu diễn trạng thái thành công/thất bại của lệnh PowerShell gần nhất; nó **không phải một mã thoát số** và có thể thay đổi sau lệnh tiếp theo.
- `Start-Process -PassThru -Wait` có thể cung cấp đối tượng process để đọc `ExitCode` khi đã kết thúc.
- `cmd.exe /c` có cơ chế đặc thù của `cmd` và `ERRORLEVEL`; không tự áp quy tắc Bash.
- Một số Windows process dùng exit code 32-bit hoặc trạng thái NTSTATUS, cách hiển thị signed/unsigned tùy API.

Ví dụ PowerShell minh họa capture ngay:

```powershell
# Đường dẫn command và tham số đều do code kiểm soát.
& "C:\Windows\System32\where.exe" "notepad.exe"
$code = $LASTEXITCODE

if ($code -eq 0) {
    Write-Output "found"
} elseif ($code -eq 1) {
    Write-Output "not-found"
} else {
    throw "lookup failed"
}
```

Mã thực tế của `where.exe` cần kiểm thử theo Windows version và nhu cầu, không coi `1` là contract toàn cầu cho mọi command.

Nếu xây một ứng dụng Windows/.NET, nên dùng API `ProcessStartInfo.ArgumentList` hoặc cơ chế truyền đối số có cấu trúc phù hợp thay vì ghép raw chuỗi vào `cmd.exe /c` hoặc `powershell -Command`. Các luật quoting/escaping command line trên Windows khác POSIX, và một số công cụ tự parse command line theo cách riêng.

**Không biến exit code Windows thành HTTP status theo phép so sánh máy móc.** Application layer vẫn cần định nghĩa mã lỗi có ý nghĩa nghiệp vụ.

## 14. Khi stdout, stderr và exit code mâu thuẫn

Thông thường:

- **stdout** là kênh kết quả dữ liệu.
- **stderr** là kênh diagnostic.
- **exit code** là trạng thái quá trình kết thúc.

Nhưng đó chỉ là **quy ước**, không phải quy tắc bắt buộc của mọi chương trình. Có CLI ghi cảnh báo vào stderr nhưng vẫn hoàn thành với `0`; có CLI ghi JSON báo lỗi ra stdout và cũng trả `0` tùy contract.

Tình huống cần xét:

| Exit code | stdout/stderr | Cách quyết định |
|---|---|---|
| `0` | Kết quả đúng schema | Có thể success nếu hậu điều kiện đạt |
| `0` | Output thiếu trường bắt buộc | **Không** coi thành công nghiệp vụ |
| `0` | stderr có warning | Theo policy của tool; warning có thể cần ghi nhận |
| Nonzero | stdout có dữ liệu một phần | Không tự coi dữ liệu đầy đủ |
| Nonzero | stderr chứa đường dẫn/secret | Không trả nguyên ra client |
| Timeout/kill | Có file output tạm | Xác minh/thu dọn vì có thể chưa hoàn tất |

Một API nhận JSON từ CLI phải validate **schema, phiên bản format, encoding, kích thước và giá trị kết quả** trước khi sử dụng. Nếu CLI tạo artifact, kiểm tra tồn tại, tên/path đúng quyền, kích thước, checksum hoặc marker hoàn tất nếu nghiệp vụ cần.

### 14.1. Không capture output không giới hạn

`subprocess.run(capture_output=True)`, `execFile` callback hoặc đọc `stdout`/`stderr` vào một string lớn có thể tiêu tốn bộ nhớ khi tool in quá nhiều dữ liệu. Cần:

- Giới hạn dữ liệu đầu vào, số dòng/kích thước output và timeout.
- Streaming hoặc ghi ra file tạm được cấp quyền đúng, có quota.
- Không cho process chặn vì pipe output đầy nếu parent không đọc.
- Không parse stdout do executable không tin cậy thành mã, HTML hoặc query raw ở bước kế tiếp.

Trạng thái `0` không thể sửa các rủi ro **resource exhaustion** hoặc **injection ở sink kế tiếp** khi output được sử dụng sai ngữ cảnh.

## 15. Không lấy exit code làm kiểm tra xác thực/phân quyền

Một lỗi logic nghiêm trọng là dựa vào kết quả command để suy rằng caller có quyền thực hiện hành động:

```text
User yêu cầu xuất dữ liệu tenant B
                   |
                   v
       Ứng dụng gọi CLI với tenant B
                   |
                   v
             CLI trả exit 0
                   |
                   v
       Ứng dụng cho tải dữ liệu
```

Ngay cả khi lệnh hoàn thành, **tenant B có thể nằm ngoài quyền**. Quyền phải được kiểm tra trước khi khởi chạy CLI, và process identity/service account chỉ nên có quyền tối thiểu trên tài nguyên tương ứng.

Phân biệt:

1. **Authorization:** caller có quyền yêu cầu hành động/tài nguyên này không?
2. **Input validation:** argument có kiểu, miền và ý nghĩa hợp lệ không?
3. **Injection prevention:** data có bị shell/CLI parser hiểu như cú pháp ngoài dự kiến không?
4. **Exit code validation:** process kết thúc theo trạng thái nào?
5. **Outcome verification:** hành động đúng đã xảy ra với dữ liệu và đối tượng nào?

Năm câu hỏi này **không thay thế lẫn nhau**. Một hành động trái quyền cũng có thể trả `0`.

## 16. Exit code cũng không thay hậu điều kiện dữ liệu

Một tác vụ sao lưu có thể gồm nhiều bước:

```text
Tạo file tạm
     |
     v
Ghi dữ liệu
     |
     v
Đóng/flush
     |
     v
Xác minh kích thước/checksum
     |
     v
Đổi tên atomically sang artifact hoàn tất
     |
     v
Đánh dấu bản sao lưu thành công
```

Nếu chỉ kiểm tra lệnh tạo file trả `0`, có thể bỏ qua dữ liệu thiếu, file sai định dạng hoặc đối tượng lưu sai vị trí. Quy trình phù hợp cần **hậu điều kiện** như:

- Artifact đúng đường dẫn đã được server phê duyệt.
- Không phải symlink trỏ tới tài nguyên ngoài scope.
- Dữ liệu có kích thước/checksum hoặc cấu trúc đúng.
- Việc ghi chỉ được coi hoàn tất sau bước commit/rename được định nghĩa.
- File tạm và dữ liệu một phần được xử lý đúng khi tiến trình thất bại.

Với thao tác thay đổi dữ liệu/DB, có thể cần transaction, idempotency key, outbox/job-state và đối soát. Exit code giúp phát hiện lỗi của tiến trình; không phải **bằng chứng tính toàn vẹn end-to-end**.

## 17. Timeout và signal: không có nghĩa “chưa làm gì”

Giả sử một command đã cập nhật một số file rồi bị timeout. Parent nhận lỗi timeout nhưng thao tác **có thể đã gây side effect một phần**.

Những câu hỏi cần xử lý:

- Có phải process đã bị hủy thực sự, hay child/grandchild vẫn đang chạy?
- Artifact tạm hoặc bản ghi đã thay đổi chưa?
- Có thể chạy lại một cách **idempotent** không?
- Có cần rollback, bù trừ hoặc gắn job vào trạng thái cần điều tra?
- Nếu API trả lỗi, client retry có tạo dữ liệu trùng hay hành động lặp không?
- Có thể đảm bảo chỉ một worker chạy cùng một job không?

Thiết kế một trạng thái nội bộ như:

```text
QUEUED -> RUNNING -> SUCCEEDED
                 \-> FAILED
                 \-> TIMED_OUT
                 \-> NEEDS_RECONCILIATION
```

Không coi timeout là `success=false` đơn giản nếu nghiệp vụ có side effect quan trọng. Với một thao tác đọc file thuần túy, có thể chỉ cần lỗi có kiểm soát; với chuyển tiền, xóa dữ liệu hoặc triển khai hạ tầng, cần cơ chế đối soát mạnh hơn.

## 18. Tránh rò rỉ thông tin qua lỗi process

Không trả raw `stderr` hoặc `exception.message` cho người gọi công khai:

```python
# Không nên: thông báo có thể chứa file path, option, secret.
return {
    "exitCode": result.returncode,
    "stderr": result.stderr
}, 500
```

Một CLI có thể in:

- Đường dẫn filesystem, tên user, hostname, tên biến môi trường.
- Tham số dòng lệnh, access token, password hoặc URL chứa credential.
- Nội dung file đầu vào hoặc kết quả nội bộ.
- Stack trace, version chi tiết và đường dẫn thư viện.
- Ký tự điều khiển terminal, xuống dòng hoặc nội dung HTML.

Thiết kế response:

```json
{
  "error": {
    "code": "PROCESSING_FAILED",
    "message": "Không thể hoàn thành thao tác.",
    "requestId": "srv-opaque-21c"
  }
}
```

Dùng `requestId` do server tạo; log nội bộ nên ghi **loại tác vụ, exit classification, thời lượng, template command ID, request ID**, không in raw command/args có secret.

Log và giao diện giám sát cũng là sink: dữ liệu stderr không tin cậy cần được lưu có cấu trúc, hạn chế độ dài và **output encode** khi hiển thị. Nếu dữ liệu log được đưa vào LLM/agent, coi đó là nguồn dữ liệu không tin cậy để tránh prompt injection.

## 19. API design: kết quả có kiểu thay vì truyền exit code thô

Một service tốt không buộc controller biết rằng `grep` có mã `1` nghĩa là “không tìm thấy”. Layer adapter cho công cụ nên chuyển exit code thành **kết quả miền nghiệp vụ**.

Ví dụ:

```text
Subprocess adapter
    |
    +-- exit 0 --> SearchResult.FOUND
    |
    +-- exit 1 --> SearchResult.NOT_FOUND
    |
    +-- other  --> SearchToolError
    |
    +-- timeout/spawn failure --> SearchToolError
```

Controller chỉ làm việc với `FOUND`, `NOT_FOUND` hoặc lỗi kỹ thuật. Cách này có lợi vì:

- Mỗi công cụ có bảng exit code riêng được review tại **một nơi**.
- Không có caller khác vô tình coi `1` là success hoặc thành `500`.
- Có thể thay `grep` bằng API thư viện mà không đổi contract HTTP.
- Các exception kỹ thuật không đi thẳng vào public response.
- Unit test và integration test dễ tách trách nhiệm.

### 19.1. Python: phân loại exit status thành enum

```python
from enum import Enum, auto

class SearchResult(Enum):
    FOUND = auto()
    NOT_FOUND = auto()

class SearchToolError(RuntimeError):
    pass

def classify_grep_exit(code: int) -> SearchResult:
    if code == 0:
        return SearchResult.FOUND
    if code == 1:
        return SearchResult.NOT_FOUND
    raise SearchToolError("Unexpected grep exit status")
```

Trong thực tế, adapter cần xử lý **spawn failure, timeout và signal** trước khi gọi `classify_grep_exit`, không tự biến chúng thành một số dương hợp lệ.

### 19.2. Không tạo một bảng mã chung cho mọi executable

Không viết một utility toàn cục như:

```python
def is_ok(code):
    return code in (0, 1)
```

Hàm đó có thể đúng cho một số lệnh tìm kiếm nhưng sai đối với lệnh xuất dữ liệu, ghi file hoặc upload. Chính sách exit code phải **gắn với tool + thao tác + phiên bản contract**.

## 20. Đường dẫn executable, môi trường và quyền tiến trình

Ngay cả khi đã kiểm tra mã thoát, một process không nên chạy với quyền quá rộng hoặc nhận môi trường thực thi không được kiểm soát.

Checklist theo nguyên tắc least privilege:

- **Executable cố định** hoặc được chọn từ allowlist do server sở hữu, không nhận tên chương trình tùy ý từ request.
- Tránh tìm executable qua `PATH` không tin cậy; dùng đường dẫn được quản lý và xác minh triển khai.
- **Working directory** được chọn trước và có quyền phù hợp; không để caller đổi sang vùng file nhạy cảm.
- **Environment variables** tối thiểu; không chuyển toàn bộ bí mật hoặc cấu hình nhạy cảm nếu tool không cần.
- Tránh để input chọn thư viện/plugin/config được executable nạp tự động.
- Process chạy dưới OS account ít quyền, bị giới hạn filesystem, network, CPU, bộ nhớ và số tiến trình.
- File path từ caller phải được xác minh trong phạm vi được phép, xử lý traversal/symlink/TOCTOU tùy threat model.
- Có timeout và giới hạn output; quản lý child processes và cleanup.
- Không chạy tool bằng root/administrator chỉ để tránh lỗi `Permission denied`.
- Kiểm soát version/nguồn gốc executable và dependency; exit code `0` từ binary bị thay thế không có giá trị bảo đảm an toàn.

Một công cụ thành công dưới quyền root có thể **nguy hiểm hơn** một công cụ thất bại dưới quyền hạn chế. Thay vì sửa bằng cách nâng quyền, hãy xem quyền nào thật sự cần và sửa chính sách/file ownership phù hợp.

## 21. Second-order OS command injection và các tác vụ nền

Input không tin cậy có thể đi qua nhiều tầng trước khi thành đối số hoặc chuỗi command:

```text
HTTP request
     |
     v
Lưu tên report vào database
     |
     v
Scheduled job đọc lại tên report
     |
     v
Dựng shell command bằng phép nối chuỗi
     |
     v
Shell diễn giải dữ liệu đã lưu
     |
     v
Exit code được log sau khi nguy cơ đã xảy ra
```

Dữ liệu đã lưu trong DB **không tự trở thành đáng tin**. Nếu cron lấy một chuỗi do user đặt làm phần command rồi chạy `shell=True`, việc đã kiểm tra exit code từ process **không chữa** second-order injection.

Sửa theo hai hướng:

1. **Thay contract lưu trữ:** lưu loại thao tác/ID có schema và các giá trị dữ liệu thay vì một mảnh shell script.
2. **Sửa sink tại job:** dựng executable/argv từ cấu trúc do server kiểm soát, validate lại dữ liệu lịch sử, quản lý quyền và kiểm tra exit code/hậu điều kiện.

Đừng giữ nhánh fallback “nếu job mới lỗi thì chạy raw command đã lưu”, vì nó mở lại toàn bộ bề mặt injection.

## 22. Kiểm thử exit code validation

Bộ kiểm thử nên mô phỏng và kiểm tra **từng trạng thái kết thúc**, thay vì chỉ test đường happy path.

### 22.1. Ma trận kiểm thử

| Ca kiểm thử | Kỳ vọng |
|---|---|
| Tool trả `0` theo contract | Thành công khi output/hậu điều kiện đạt |
| Tool tìm kiếm trả `1` (no-match) | Kết quả nghiệp vụ không có kết quả, không tự thành `500` |
| Tool trả mã lỗi ngoài tập hợp lệ | Lỗi kỹ thuật, không chạy bước phụ thuộc |
| Executable không tồn tại | Xử lý lỗi spawn riêng |
| Không đủ quyền chạy file | Lỗi quyền có kiểm soát, không retry bằng admin |
| Process bị signal/kill | Không xem là success; xử lý cleanup |
| Tool vượt timeout | Kết thúc/đối soát, tránh process mồ côi |
| Input chứa dấu cách/dấu nháy | Một argv element, không đổi shell syntax |
| Input bắt đầu bằng `-` | Không trở thành option nhờ contract CLI phù hợp |
| Input chứa ký tự shell như `;` hoặc `&` | Được coi là dữ liệu argv; không mở command mới |
| Input là regex đặc biệt | Tìm literal khi dùng `-F` hoặc API tương đương |
| Tool trả `0` nhưng output JSON sai schema | Fail validation kết quả |
| Tool trả nonzero sau side effect | Đánh dấu cần cleanup/đối soát |
| Tool ghi stderr chứa secret hoặc xuống dòng | Response không lộ; log giới hạn/structured |
| Pipeline bước đầu lỗi, bước cuối thành công | Hệ thống nhận biết lỗi từng bước |
| Wrapper trả mã không đúng | Integration test phát hiện contract sai |
| Tenant khác yêu cầu cùng resource | Authorization chặn trước khi chạy process |
| Request lặp sau timeout | Không tạo side effect trùng ngoài policy |
| Lệnh trong môi trường Windows | Kiểm tra code/signal/escaping theo runtime thực |
| Dữ liệu từ queue/DB bị dùng lại | Không ghép thành shell command ở job |

Không chạy các input kiểm thử phá hoại trên host production. Nên dùng executable và dữ liệu giả lập, quyền hạn chế và môi trường test được cấp phép.

### 22.2. Unit test cho classifier

```python
import pytest

def test_grep_exit_classes():
    assert classify_grep_exit(0) is SearchResult.FOUND
    assert classify_grep_exit(1) is SearchResult.NOT_FOUND

    with pytest.raises(SearchToolError):
        classify_grep_exit(2)

    with pytest.raises(SearchToolError):
        classify_grep_exit(-9)
```

Test này có ý nghĩa trên nền tảng POSIX khi mã âm biểu thị signal; trong adapter thật, signal/timeout nên được phân loại **trước** khi gọi classifier. Test cũng cần xác nhận `check=False` được thiết lập có chủ đích và mọi mã ngoài contract đều fail.

### 22.3. Mock subprocess khi unit test

Một test adapter có thể mock kết quả `subprocess.run` với `returncode=0`, `1`, `2`, `TimeoutExpired` và `OSError`. Đừng chỉ assert output boolean; hãy assert:

- `shell=False`.
- Command là list và executable được chọn từ cấu hình đáng tin.
- Keyword là **một phần tử argv**, không bị interpolate vào command string.
- Timeout, stdin, stdout, stderr phù hợp mục đích.
- Không có log chứa raw secret hoặc error detail.
- Lỗi được map đúng, không nuốt exception rồi trả success.

Mock không thể chứng minh behavior của executable thật. Thêm integration test trên OS, tool version và quyền tương ứng production.

## 23. Kiểm thử kết hợp injection và exit status

Một test bảo mật tốt cần kiểm tra **cả trước và sau khi process chạy**:

```text
Input request
      |
      v
Validation + Authorization
      |
      v
Command builder (argv, không shell)
      |
      v
Subprocess execution
      |
      v
Exit/signal/timeout classification
      |
      v
Output/side-effect validation
      |
      v
API response + audit
```

Đối với input chứa các ký tự có nghĩa với shell, điều cần chứng minh không phải “tool trả mã lỗi”, mà là:

1. Không có một câu shell mới được tạo.
2. Tên executable, working directory, environment và danh sách option không bị đổi.
3. Dữ liệu được truyền nguyên vẹn ở một hoặc một số vị trí **được xác định theo contract**.
4. Kết quả nonzero/timeout không bị che bởi wrapper.
5. Lỗi không làm lộ secret hoặc thực thi bước phụ thuộc ngoài ý định.

Một test chỉ xác nhận “input bất thường trả HTTP 500” có thể bỏ sót trường hợp lệnh ngoài ý định **đã chạy và trả exit code nonzero**. Ngược lại, trả `200` không chứng minh an toàn khi program bị argument injection nhưng vẫn kết thúc `0`.

## 24. Case study: tác vụ kiểm tra danh mục sản phẩm

### Bối cảnh

Ứng dụng có endpoint nội bộ cho người vận hành kiểm tra xem một mã sản phẩm đã xuất hiện trong danh mục text hay chưa. Phiên bản ban đầu chạy:

```python
command = "grep " + product_code + " /srv/app/catalog.txt"
result = subprocess.run(command, shell=True)
if result.returncode == 0:
    return {"found": True}
return {"found": False}
```

### Vấn đề

- `product_code` bị đưa trực tiếp vào **chuỗi shell**.
- Dữ liệu có thể bị shell hiểu như cú pháp, không phải chuỗi tìm kiếm.
- `grep` mặc định xử lý pattern như regex, không phải tìm literal.
- Input bắt đầu bằng dấu `-` có thể trở thành option.
- Mọi nonzero đều bị coi là “không tìm thấy”, kể cả lỗi file, quyền hoặc executable.
- Không có timeout và không giới hạn tài nguyên.
- Exit code chỉ được đọc **sau khi** chuỗi shell đã được chạy.

### Thiết kế cải thiện

1. **Ưu tiên bỏ CLI** nếu chỉ cần tra text trong file, dùng thư viện đọc/tìm dữ liệu có giới hạn.
2. Nếu bắt buộc gọi CLI, dùng executable cố định `/usr/bin/grep` và argv list `-F`, `-q`, `-e term`, `-- fixedPath`.
3. Kiểm tra đầu vào theo mã sản phẩm, không chặn tùy ý ký tự chỉ để “vá shell”.
4. Chạy bằng account chỉ đọc file danh mục; không có quyền sửa file hoặc truy cập tài nguyên ngoài phạm vi.
5. Đặt timeout và giới hạn đồng thời.
6. Phân loại `0` = có, `1` = không, các trạng thái khác = lỗi kỹ thuật.
7. Vì `grep -q` có thể báo match ngay khi thấy dòng, nếu yêu cầu tính toàn vẹn toàn file phải thêm cách xác minh lỗi I/O khác.
8. Trả response JSON chỉ gồm `found` cho kết quả hợp lệ; không chuyển stderr/raw command ra client.
9. Tạo unit test phân loại mã, integration test option injection, tín hiệu, timeout, file lỗi và quyền đọc.
10. Nếu danh mục là dữ liệu riêng từng tenant, kiểm tra quyền tenant **trước** khi chọn file/khởi chạy process.

**Kết luận case study:** sửa command injection đòi hỏi thay **cách khởi chạy process**, còn exit code validation đảm bảo API **không nhầm “không tìm thấy” với “không chạy được”**. Cả hai có vai trò khác nhau và đều cần khi vẫn phải dùng CLI.

## 25. Những sai lầm thường gặp

### “Đã kiểm tra returncode nên không thể bị command injection”

Không đúng. Shell injection xảy ra khi dữ liệu được diễn giải **trước** khi process trả exit code. Sửa bằng không ghép shell command, dùng argv và kiểm soát option.

### “Mọi nonzero đều là lỗi server”

Không đúng. Một số công cụ quy định mã khác `0` là trạng thái nghiệp vụ, như no-match hoặc có khác biệt. Phân loại theo contract của từng tool.

### “Exit 0 nghĩa là mọi thứ chắc chắn an toàn”

Không đúng. Process có thể chạy trên đối tượng sai quyền, trả output sai schema hoặc có side effect không mong muốn. Cần authorization và hậu điều kiện.

### “shell=False xử lý toàn bộ argument injection”

Không đúng. Exe vẫn parse argv thành option, pattern, filename, URL hoặc subcommand. Kiểm soát grammar CLI theo ngữ cảnh.

### “Chỉ cần bỏ qua stderr vì không quan trọng”

Không đúng. stderr có thể chứa thông tin chẩn đoán cần cho vận hành, nhưng phải được xử lý có kiểm soát. Ngược lại, không mặc định stderr không rỗng là failure nếu tool contract cho phép warning.

### “Dùng check=True là xong”

`check=True` làm Python ném exception khi nonzero; nó không map status nghiệp vụ, không tự xử lý timeout/spawn failure và không chặn injection.

### “Shell pipeline trả 0 tức là mọi bước đã thành công”

Không chắc. Một shell có thể chỉ báo mã của lệnh cuối; wrapper cũng có thể che lỗi. Theo dõi từng bước và hợp đồng pipeline.

### “Timeout nghĩa là chưa có tác động”

Không đúng. Process có thể đã ghi một phần hoặc tạo child; cần cleanup và đối soát khi tác vụ có side effect.

### “Có thể trả stderr cho người dùng để debug”

Không nên. stderr có thể lộ đường dẫn, secret, argument hoặc chi tiết hạ tầng. Dùng mã lỗi công khai và correlation ID.

### “Process chạy dưới service account là đã kiểm soát được quyền user”

Không đúng. Service account có thể chia sẻ giữa nhiều tenant; cần kiểm tra quyền caller tới tài nguyên trước khi chạy.

## 26. Checklist review và triển khai

- [ ] Đã đánh giá có thể thay CLI bằng API thư viện trực tiếp hay không.
- [ ] Executable là file cố định/allowlist, không nhận chương trình tùy ý từ client.
- [ ] Không nối input vào `sh -c`, `cmd.exe /c`, `powershell -Command` hoặc chuỗi shell tùy ý.
- [ ] Dùng argv list và kiểm soát option/argument theo cú pháp của công cụ đích; dùng `--`/`-e` khi được hỗ trợ và phù hợp.
- [ ] Input có validation theo kiểu, phạm vi, chiều dài, path/ID và quyền nghiệp vụ.
- [ ] Đã xác định **contract exit code của executable và thao tác cụ thể** (bao gồm phiên bản).
- [ ] Không coi mọi nonzero là “không tìm thấy”, và không coi mọi `0` là hoàn tất nghiệp vụ.
- [ ] Phân biệt spawn failure, timeout, signal/kill, nonzero exit, output invalid và partial side effect.
- [ ] Có `wait`/`communicate`/`close` đúng để không kết luận khi process mới được tạo.
- [ ] Không che lỗi bằng `|| true`, wrapper bỏ qua status hoặc pipeline không được kiểm soát.
- [ ] Giới hạn timeout, output size, đồng thời, CPU/memory và process tree phù hợp.
- [ ] Stdin/stdout/stderr được xử lý để tránh block, deadlock, tràn bộ nhớ hoặc rò rỉ dữ liệu.
- [ ] Process chạy bằng OS account ít quyền, environment và working directory do server kiểm soát.
- [ ] Quyền caller/tenant/đối tượng được kiểm tra độc lập với exit code.
- [ ] Các artifact, dữ liệu và side effect quan trọng có hậu điều kiện/đối soát.
- [ ] API không tiết lộ raw stderr, command string, secret, file path hoặc exception.
- [ ] Log có cấu trúc, giới hạn độ dài, request ID và phân quyền truy cập; output encoding khi hiển thị.
- [ ] Unit test bao phủ `0`, no-match, mã lỗi, spawn failure, signal, timeout và các trạng thái mâu thuẫn.
- [ ] Integration test chạy trên đúng OS/tool version và quyền, kiểm tra input có ký tự shell/option.
- [ ] Job/queue/cấu hình đã lưu không tạo second-order command injection.
- [ ] Không dùng exit code như bằng chứng duy nhất cho authorization hoặc tính toàn vẹn end-to-end.

## 27. Liên hệ với các nhóm injection khác

Exit code validation là kỹ thuật đặc thù của **quản lý tiến trình OS**, nhưng nguyên lý tách dữ liệu/cú pháp và xác minh kết quả xuất hiện trong nhiều sink:

| Ngữ cảnh | Ranh giới injection | Cơ chế trọng tâm | Tương đương về xác minh kết quả |
|---|---|---|---|
| **OS command** | Shell syntax, CLI options | Không shell khi không cần; argv, allowlist | Exit/signal/timeout, output và side effect |
| **SQL** | SQL query text và identifier | Prepared statement, parameter binding | Số dòng, transaction, quyền dữ liệu |
| **NoSQL** | Filter/update/pipeline operator | Schema/DSL allowlist, server dựng query | Matching/modified count, scope |
| **LDAP** | Filter/DN grammar | Filter arguments, DN builder | Search result, bind/auth flow |
| **XPath** | XPath/XQuery expression | Variable binding, query templates | Node result, evaluator errors, quyền XML |
| **Template** | Template source được compile | Mẫu đáng tin, data variables | Output encode, policy hiển thị |
| **XSS** | HTML/DOM/JavaScript parser | Contextual encoding, text API | DOM không tạo hành vi ngoài dự định |
| **Prompt injection** | Nội dung ngoài bị hiểu thành chỉ thị | Tool schema, policy, server authorization | Validate tool action và side effect |

Không dùng exit code để thay parameterization ở SQL/LDAP/XPath hay output encoding ở HTML. Mỗi interpreter có ngữ nghĩa riêng; điểm chung là **kiểm soát input ở sink, giới hạn quyền và kiểm tra hành vi thực tế**.

## 28. Tổng kết

**Exit code validation** là việc đọc và diễn giải **trạng thái kết thúc của tiến trình** theo hợp đồng của đúng công cụ, để phân biệt thành công, kết quả nghiệp vụ bình thường như “không tìm thấy”, lỗi chạy lệnh, timeout và termination bất thường. Nó giúp ứng dụng **không nhầm lỗi với kết quả hợp lệ**, phát hiện thao tác dở dang và phản hồi có kiểm soát.

Trong phòng chống **OS command injection**, đây là một **lớp bảo vệ bổ sung**, không phải sửa lỗi gốc. Phòng vệ quan trọng là **không biến dữ liệu ngoài thành shell syntax**, dùng executable/argv có cấu trúc, kiểm soát option và quyền hệ điều hành. Sau khi command chạy, vẫn cần **kiểm tra exit code, output, hậu điều kiện và authorization** theo ngữ cảnh. Một process trả `0` chỉ là **một tín hiệu**, không phải giấy chứng nhận rằng toàn bộ thao tác đã an toàn và đúng quyền.

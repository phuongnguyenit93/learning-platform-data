# Không gọi shell khi không cần: phòng chống OS command injection từ thiết kế

## 1. Vì sao nên tránh gọi shell?

**OS command injection** xảy ra khi dữ liệu không đáng tin bị diễn giải thành **cú pháp lệnh hệ điều hành** thay vì chỉ là dữ liệu. Trong ứng dụng web, nguồn dữ liệu có thể là tên file, tham số tìm kiếm, nội dung webhook, file import, bản ghi database, kết quả API bên thứ ba hoặc đầu ra của một hệ thống AI.

Một lỗi thường gặp là dùng shell để thực hiện một tác vụ vốn đã có **API thư viện** hoặc có thể gọi chương trình ngoài mà không cần shell. Ví dụ API nhận tên file rồi chạy:

~~~python
import subprocess

# KHÔNG AN TOÀN: tên file từ client được nối vào shell command.
subprocess.run("sha256sum " + user_filename, shell=True, check=True)
~~~

Shell không biết rằng phần `user_filename` chỉ có ý nghĩa “tên file”. Khi nhận command string, nó xử lý theo ngữ pháp riêng, bao gồm dấu nháy, ký tự điều khiển, chuyển hướng luồng, biến môi trường, command substitution và nhiều tính năng khác. Vì thế, đầu vào không đáng tin có thể làm thao tác khác ý định của ứng dụng.

Giải pháp ưu tiên cho tác vụ tính SHA-256 không phải là tìm một “cách escape shell tuyệt đối”, mà là **không gọi shell, không tạo tiến trình**:

~~~python
from hashlib import sha256

def sha256_file(server_selected_path):
    digest = sha256()
    with open(server_selected_path, "rb") as source:
        while chunk := source.read(64 * 1024):
            digest.update(chunk)
    return digest.hexdigest()
~~~

Đường dẫn ở ví dụ phải do server xác định sau khi kiểm tra quyền. API `hashlib` loại bỏ rủi ro shell parser cho tác vụ này, nhưng **không tự giải quyết path traversal, symbolic link, quyền đọc file và resource exhaustion**.

Bài **“Không gọi shell khi không cần”**, thuộc chương **OS command injection** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, tập trung vào cách giảm bề mặt injection khi thực thi tác vụ hệ thống. Mục tiêu chung của module là ngăn dữ liệu không tin cậy bị diễn giải thành lệnh/truy vấn/cú pháp thực thi trong SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; mỗi sink cần biện pháp riêng. Ở đây, lựa chọn **Safe API không qua shell** là ưu tiên hàng đầu.

Sau bài học, bạn có thể:

- Phân biệt shell command, direct process invocation và API thư viện.
- Thay shell bằng API phù hợp cho các thao tác file, hash, tìm kiếm và xử lý dữ liệu.
- Gọi chương trình ngoài với **executable cố định + argv riêng**, không tạo chuỗi lệnh.
- Nhận diện **argument/option injection** dù `shell=False`.
- Kiểm soát executable, `PATH`, environment, current working directory, file path và quyền process.
- Thiết kế kiểm thử đảm bảo dữ liệu ngoài không thay đổi loại lệnh, argument và tài nguyên bị tác động.

## 2. Ba cách thực hiện cùng một tác vụ

| Cách triển khai | Ví dụ | Bộ diễn giải chính | Rủi ro cần quan tâm |
| --- | --- | --- | --- |
| **API trong ứng dụng** | `hashlib`, `pathlib`, `shutil`, API xử lý file | Thư viện/format parser | Path traversal, quyền, parser, tài nguyên |
| **Process trực tiếp** | `subprocess.run([binary, arg1, arg2], shell=False)` | Parser argv của chương trình đích | Option injection, binary/path, quyền tiến trình |
| **Qua shell** | `subprocess.run(command_string, shell=True)` | Shell parser trước khi gọi chương trình đích | Shell syntax injection **và** mọi rủi ro của chương trình đích |

~~~mermaid
flowchart TD
    A["Dữ liệu không tin cậy<br/>HTTP, file, webhook, AI"] --> B["Parse, validate và authorize"]
    B --> C{"Thao tác thật sự cần gì?"}
    C --> D["Thư viện/APIs<br/>không tạo process"]
    C --> E["Chạy program + argv<br/>không qua shell"]
    C --> F["Shell command string"]
    D --> G["Library parser"]
    E --> H["Parser của CLI đích"]
    F --> I["Shell parser:<br/>expansion, pipeline, redirect"]
    I --> H
    G --> J["Tài nguyên hệ thống"]
    H --> J
    K["Least privilege / sandbox / timeout"] -.-> J
~~~

**Sự khác biệt:** khi dùng API trực tiếp, chương trình có thể truyền một tên file như **một giá trị**. Khi đưa cùng nội dung vào shell command string, shell có quyền diễn giải cú pháp trong chuỗi đó trước khi lệnh được thực thi.

## 3. Shell có những ngữ nghĩa nào khiến việc ghép chuỗi nguy hiểm?

Shell như POSIX `sh`, Bash, `cmd.exe` và PowerShell cho phép:

- Chạy chương trình và truyền arguments.
- Thực hiện variable expansion và những hình thức substitution theo ngôn ngữ riêng.
- Kết nối commands bằng pipeline, điều kiện và trình tự.
- Chuyển hướng stdin, stdout và stderr.
- Khai triển các filename patterns.
- Thực hiện quoting/escaping và tìm chương trình để chạy.

Những tính năng này phục vụ quản trị hệ thống, nhưng không nên được trao cho **dữ liệu dùng làm tên file, chuỗi tìm kiếm hoặc nhãn báo cáo**.

Ví dụ không an toàn:

~~~python
# Search text không đáng tin đi vào một command string.
cmd = "grep -F " + search_text + " " + server_file_path
subprocess.run(cmd, shell=True)
~~~

Ngay cả khi bổ sung dấu nháy quanh `search_text`, ứng dụng vẫn dựa vào escaping theo **đúng shell, đúng OS và đúng vị trí cú pháp**. Cách bền vững hơn là tránh shell.

Với mục đích tìm text literal trong file, có thể dùng thư viện:

~~~python
def search_lines(server_file_path, term: str):
    if type(term) is not str or not 1 <= len(term) <= 100:
        raise ValueError("Invalid search term")

    matches = []
    with open(server_file_path, "r", encoding="utf-8") as stream:
        for line_no, line in enumerate(stream, 1):
            if term in line:
                matches.append((line_no, line.rstrip("\n")))
                if len(matches) == 100:
                    break
    return matches
~~~

Ứng dụng còn cần kiểm tra quyền đọc file, giới hạn file size, số lượt tìm kiếm và xử lý encoding. **Không có shell** chỉ xóa một lớp rủi ro, không thay mọi kiểm tra khác.

## 4. Ưu tiên thư viện hoặc API mô tả nghiệp vụ

Khi yêu cầu của người dùng là “tính checksum”, “giải nén file”, “chuyển ảnh”, “tải tài liệu” hoặc “tạo báo cáo”, API nên nhận **đối tượng và lựa chọn nghiệp vụ**, không nhận câu lệnh hệ thống.

| Tác vụ | Hướng tránh shell | Rủi ro độc lập còn lại |
| --- | --- | --- |
| Đọc/ghi/di chuyển file | `pathlib`, `os`, `shutil` hoặc API filesystem | Path traversal, symlink/TOCTOU, quyền, overwrite |
| Tính checksum | `hashlib`, cryptography API | Chọn đúng file, giới hạn size |
| Tìm chuỗi literal | Stream reader/regex library theo nhu cầu | ReDoS nếu dùng regex, encoding, size |
| Nén/giải nén | `zipfile`/`tarfile` hoặc thư viện đã thẩm định | Zip Slip, symlink, file bomb |
| HTTP download | HTTP client/library | SSRF, redirect, DNS, timeout, TLS |
| Tạo PDF | PDF library | Template input, tài nguyên và file output |
| Đọc media | Media library hoặc worker có sandbox | Parser vulnerability, format bomb |
| Liệt kê file | Filesystem API | Quyền xem, depth, symlink |
| Chạy workflow | Các bước job/service rõ ràng | Authorization, retry, idempotency |

**Không đổi shell injection lấy một lỗi khác.** Ví dụ dùng Python `zipfile` thay cho `unzip` không tự động chống Zip Slip; dùng HTTP library thay `curl` không tự ngăn SSRF. Mỗi sink và loại thao tác phải được bảo vệ theo đúng ngữ nghĩa.

### 4.1. API nên nhận asset ID thay vì raw command

Không nên nhận:

~~~json
{
  "command": "image-processor",
  "arguments": ["--input", "arbitrary-path", "--output", "arbitrary-output"]
}
~~~

Nên thiết kế contract:

~~~json
{
  "asset_id": "asset_123",
  "operation": "thumbnail",
  "preset": "small"
}
~~~

Server xác thực actor, kiểm tra `asset_id` thuộc quyền truy cập, ánh xạ `operation` và `preset` sang **những chức năng đã cho phép**, sau đó dùng thư viện hoặc worker chuyên dụng. Không trao toàn bộ ngữ pháp process invocation cho client.

## 5. Python: subprocess không qua shell

### 5.1. Chọn executable cố định và argv array

Nếu phải chạy một utility ngoài, hãy gọi program và arguments riêng biệt. Ví dụ sau **chỉ áp dụng cho Linux có GNU sha256sum**:

~~~python
from pathlib import Path
import subprocess

SHA256SUM = "/usr/bin/sha256sum"

def hash_file_with_cli(server_selected_path: Path) -> str:
    completed = subprocess.run(
        [SHA256SUM, "--", str(server_selected_path)],
        shell=False,
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )
    return completed.stdout
~~~

- `SHA256SUM` cố định và do deployment quản lý; không lấy từ request.
- Mảng `[program, arg1, arg2]` phân định rõ **từng argument**.
- `shell=False` không yêu cầu Python đưa command string qua shell.
- `--` là dấu kết thúc options được GNU sha256sum hỗ trợ; **không mặc định utility nào cũng hỗ trợ**.
- `check=True` báo lỗi khi chương trình kết thúc với exit code không thành công.
- `timeout=10` giới hạn thời gian chờ; vẫn cần chiến lược cleanup và quota.
- `capture_output=True` thu output vào memory; cần xem giới hạn và độ tin cậy của output thực tế.

Ở sản phẩm thật, `server_selected_path` phải được xác định từ asset đã được authorize. Vì đây chỉ là thao tác hash, **`hashlib` vẫn tốt hơn** do không cần tạo process.

### 5.2. `shell=False` với một command string dễ bị hiểu sai

~~~python
# Không nên dùng cho lệnh với nhiều args:
subprocess.run("tool --input file", shell=False)
~~~

Trên POSIX, string kiểu này thường được coi là tên executable cần tìm, **không** được tách như một dòng lệnh shell. Trên Windows, quy tắc biểu diễn command line khác nữa. Dùng list/tuple args khi có thể.

Và quan trọng: đoạn sau **vẫn gọi shell**, mặc dù `shell=False`:

~~~python
# Anti-pattern: chính executable được chọn là shell.
subprocess.run(
    ["/bin/sh", "-c", user_controlled_command],
    shell=False,
)
~~~

Rủi ro nằm ở việc đưa `user_controlled_command` cho `sh -c` xử lý, không nằm ở API `subprocess.run`.

### 5.3. Không truyền bí mật tùy tiện trong argv

Command-line arguments có thể xuất hiện trong công cụ giám sát process, crash report hoặc log. Với dữ liệu nhạy cảm, sử dụng API nhận secret qua cơ chế chuyên dụng (stdin, file descriptor, credential store hoặc SDK), tùy hợp đồng của công cụ. Tuy nhiên nếu stdin được chương trình đích diễn giải như **script/code**, việc chuyển sang stdin cũng không làm dữ liệu an toàn.

Ví dụ một utility nội bộ **giả định** hỗ trợ nhập dữ liệu text qua stdin:

~~~python
completed = subprocess.run(
    ["/opt/app/bin/text-formatter", "--stdin"],
    input=user_text,
    text=True,
    capture_output=True,
    shell=False,
    check=True,
    timeout=5,
)
~~~

Ví dụ chỉ có ý nghĩa khi utility thực sự tồn tại, có contract `--stdin` và đã được thẩm định. Không thể xem việc truyền dữ liệu bằng stdin như một biện pháp chống mọi loại injection.

## 6. Node.js: exec khác execFile và spawn

Trong `node:child_process`:

| API | Cách hoạt động | Hướng dùng |
| --- | --- | --- |
| `exec(command, callback)` | Thực thi **command string qua shell** | Tránh khi command chứa dữ liệu ngoài |
| `execFile(file, args, options, callback)` | Thông thường chạy executable trực tiếp, không shell khi không bật | Dùng chương trình cố định, args array |
| `spawn(command, args, options)` | Tạo process và streams, `shell` thông thường mặc định `false` | Phù hợp streaming/long-running jobs |
| `fork(modulePath, ...)` | Khởi chạy module Node.js | Chỉ dùng module tin cậy và kiểm soát process |

Anti-pattern:

~~~javascript
const { exec } = require("node:child_process");

// Không an toàn khi fileName đến từ request.
exec("sha256sum " + fileName, callback);
~~~

Ví dụ direct execution trên Linux/GNU:

~~~javascript
const { execFile } = require("node:child_process");

execFile(
  "/usr/bin/sha256sum",
  ["--", serverManagedPath],
  {
    shell: false,
    timeout: 10000,
    maxBuffer: 128 * 1024,
  },
  (error, stdout, stderr) => {
    if (error) {
      return handleProcessingError(error);
    }
    return processValidatedOutput(stdout);
  }
);
~~~

Các hàm xử lý callback trong ví dụ là hàm ứng dụng tự định nghĩa. Không đẩy nguyên `stderr` ra client vì nó có thể chứa dữ liệu nhạy cảm hoặc dữ liệu do file không tin cậy ảnh hưởng.

`execFile` có cơ chế buffer output; khi output lớn, dùng `spawn` và stream với giới hạn phù hợp.

~~~javascript
const { spawn } = require("node:child_process");

const child = spawn(
  "/usr/bin/sha256sum",
  ["--", serverManagedPath],
  { shell: false, stdio: ["ignore", "pipe", "pipe"] }
);

// Code ứng dụng thực tế phải giới hạn byte đọc được, xử lý error,
// close/exit, timeout và hủy process khi request/job bị cancel.
child.stdout.on("data", (chunk) => consumeBoundedOutput(chunk));
child.stderr.on("data", (chunk) => recordSafeErrorMetadata(chunk));
child.on("error", (err) => handleLaunchError(err));
child.on("close", (exitCode) => handleExitCode(exitCode));
~~~

**Trên Windows:** batch files `.bat`/`.cmd` và command processor có cách thực thi khác POSIX. Một số tình huống khởi chạy batch file có thể dẫn tới command processor dù ứng dụng không chủ động bật shell. Không suy luận rằng `shell:false` bảo vệ mọi script Windows giống một binary độc lập. Ưu tiên API/native executable phù hợp và test theo OS triển khai.

## 7. Java: ProcessBuilder với danh sách đối số

~~~java
import java.io.IOException;
import java.util.concurrent.TimeUnit;

public class HashJob {
    public static int run(String serverSelectedPath)
            throws IOException, InterruptedException {

        ProcessBuilder builder = new ProcessBuilder(
            "/usr/bin/sha256sum",
            "--",
            serverSelectedPath
        );

        builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        builder.redirectError(ProcessBuilder.Redirect.DISCARD);

        Process process = builder.start();

        if (!process.waitFor(10, TimeUnit.SECONDS)) {
            process.destroyForcibly();
            process.waitFor();
            throw new IllegalStateException("Hash command timeout");
        }

        return process.exitValue();
    }
}
~~~

Ví dụ chỉ chạy trên môi trường có utility phù hợp và **bỏ qua output hash** để tập trung minh họa cách tạo process. Với hash thật, Java có `MessageDigest` nên thường không cần tiến trình ngoài.

Những điểm cần lưu ý:

- `ProcessBuilder(executable, arg1, arg2)` truyền arguments theo interface của Java.
- `Runtime.exec(String)` **không mặc định đồng nghĩa chạy shell**, nhưng việc tách token từ một chuỗi dễ sai với filename có khoảng trắng; dùng argument array/ProcessBuilder dễ review hơn.
- `ProcessBuilder("/bin/sh", "-c", command)` vẫn gọi shell do lập trình viên chủ động chọn.
- Phải xử lý input/output streams để tránh block khi chương trình ghi nhiều dữ liệu, timeout và cleanup.
- `directory()` và `environment()` có thể làm đổi hành vi của chương trình đích; không để dữ liệu ngoài kiểm soát các cấu hình này.

## 8. Go: os/exec không tự động chạy shell

Trong Go, `exec.CommandContext` cho phép đặt timeout/cancel và tách program khỏi arguments.

~~~go
package example

import (
    "context"
    "fmt"
    "os/exec"
    "time"
)

func HashFileWithTool(serverSelectedPath string) (string, error) {
    ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
    defer cancel()

    cmd := exec.CommandContext(
        ctx,
        "/usr/bin/sha256sum",
        "--",
        serverSelectedPath,
    )
    output, err := cmd.Output()
    if err != nil {
        return "", fmt.Errorf("hash failed: %w", err)
    }
    return string(output), nil
}
~~~

Ví dụ minh họa việc truyền argv trên Linux/GNU; nếu output không thể đoán trước, cần tránh `Output()` không giới hạn bằng cách áp giới hạn byte/streaming. Với tác vụ hash thật, Go có `crypto/sha256`.

~~~go
// Vẫn là shell injection risk nếu giá trị này không đáng tin:
// shell=False không phải khái niệm dành riêng cho Go.
cmd := exec.CommandContext(ctx, "/bin/sh", "-c", untrustedCommand)
~~~

Điều cần review là **program thực tế được chọn**. API chạy direct process có thể được dùng để chạy chính một shell.

## 9. Argument/option injection vẫn xảy ra khi không có shell

**Shell injection** là dữ liệu bị shell phân tích thành cú pháp. **Argument/option injection** là dữ liệu được truyền như một argument nhưng chương trình đích lại hiểu nó như một flag, mode, config, response-file reference hoặc một chỉ dẫn riêng.

Ví dụ khái niệm:

~~~text
Mục tiêu của ứng dụng:
    tool --input FILE

Nếu giá trị FILE do client quyết định hoàn toàn, cần xem:
    - Chương trình có coi tên bắt đầu bằng "-" là option không?
    - "--input" có luôn nhận một đối số dữ liệu không?
    - Tool có hỗ trợ response files hoặc config directives không?
    - Tool có xử lý URL, template hoặc script trong FILE không?
~~~

Lời gọi bằng argv array tránh **shell parser**, nhưng không thể vô hiệu hóa **parser của chương trình đích**.

### 9.1. Các bước bảo vệ

1. **Cố định executable.** Không nhận binary name/path từ client.
2. **Cố định flags.** Chọn feature bằng enum và mapping code phía server.
3. **Lấy file qua asset ID đã được authorize.** Không chuyển nguyên arbitrary path của client thành argument.
4. **Sử dụng dấu `--` chỉ khi đúng theo tài liệu của CLI.** Nhiều GNU utilities hỗ trợ kết thúc option parsing, nhưng không phải tất cả.
5. **Giới hạn kích thước và cấu trúc arguments.** Không nhận raw array argv, config script hoặc command line từ nguồn ngoài.
6. **Kiểm tra parser thứ cấp.** Một số tool có chế độ tải plugin, gọi chương trình khác, đọc response file hoặc đánh giá expression.
7. **Least privilege và sandbox.** Giảm tác động nếu parser hoặc utility có hành vi ngoài dự kiến.

Ký hiệu `--` **không phải biện pháp phổ quát**. Có chương trình không hỗ trợ; một số utility dùng `-` để chỉ stdin/stdout ngay cả ở vị trí file operand. Cần test từng công cụ và phiên bản.

### 9.2. Thiết kế API không nhận raw argv

Thay vì:

~~~json
{
  "executable": "report-tool",
  "args": ["--output", "arbitrary-path", "--mode", "arbitrary-mode"]
}
~~~

Hãy nhận một thao tác hữu hạn:

~~~json
{
  "report_id": "report_123",
  "format": "pdf",
  "quality": "standard"
}
~~~

Server xác minh `report_id` thuộc phạm vi actor, validate enum `format`/`quality`, chọn đường dẫn nội bộ và build argv từ tập lựa chọn được phép.

## 10. Executable resolution: PATH, cwd, environment

### 10.1. Binary path

~~~python
# Tên chương trình phải được tìm qua cơ chế PATH của OS/runtime.
subprocess.run(["asset-inspector", "--input", server_file], shell=False)
~~~

Nếu `PATH` hoặc vị trí tìm executable chịu ảnh hưởng từ thư mục kém tin cậy, process được chạy có thể khác với binary dự kiến. Với chức năng nhạy cảm:

- Dùng absolute executable path được deployment tin cậy hoặc cơ chế pin binary tương đương.
- Bảo đảm thư mục binary không thể bị user/tenant sửa.
- Không để request quyết định executable name.
- Kiểm tra cách runtime/OS tìm executable thực tế (có khác biệt POSIX và Windows).

### 10.2. Environment

Một process có thể chịu ảnh hưởng từ biến môi trường về library loading, proxy, cấu hình, locale, temporary directories và secrets. Đừng mặc định kế thừa **toàn bộ environment** của web server là an toàn.

Ví dụ Linux/GNU với môi trường tối giản:

~~~python
import subprocess

safe_env = {
    "PATH": "/usr/bin:/bin",
    "LANG": "C",
}

subprocess.run(
    ["/usr/bin/sha256sum", "--", server_file_path],
    env=safe_env,
    shell=False,
    check=True,
    timeout=10,
)
~~~

**Không copy cấu hình env này cho mọi ứng dụng**: nhiều chương trình cần HOME, locale, certificate paths hoặc biến vận hành được phê duyệt. Mục tiêu là tránh kế thừa tùy tiện `LD_PRELOAD`, `PYTHONPATH`, `NODE_OPTIONS`, proxy/config và secrets không liên quan khi chúng có thể làm thay đổi hành vi.

### 10.3. Working directory

Chương trình có thể mở file cấu hình, plugin hoặc đường dẫn tương đối dựa trên **cwd**. Dùng working directory do server chọn, có quyền phù hợp, hoặc truyền đường dẫn tuyệt đối. Không để người gửi file quyết định cwd hoặc tạo file config trong một thư mục được chương trình tự động tin cậy.

## 11. File path và TOCTOU: rủi ro độc lập với shell

Lời gọi sau không qua shell nhưng vẫn có thể sai quyền:

~~~python
# Shell không được gọi, nhưng user_path có thể trỏ ra ngoài tenant.
subprocess.run(
    ["/usr/bin/sha256sum", "--", user_path],
    shell=False,
)
~~~

Nếu process chạy với quyền đọc rộng, client có thể lợi dụng chức năng checksum để đọc/khai thác metadata của một file không được phép. Quy trình tốt hơn:

~~~text
Request: asset_id

Backend:
  1. Authenticate actor.
  2. Resolve asset_id qua repository gắn tenant/owner.
  3. Authorize quyền đọc object.
  4. Lấy handle hoặc storage path do server quản lý.
  5. Kiểm tra file type, size, owner, giới hạn resource.
  6. Dùng library hoặc direct process với argv do server tạo.
~~~

Đặc biệt chú ý:

- `../`, đường dẫn tuyệt đối và chuỗi path prefix giống nhau.
- Symbolic links/hardlinks và file bị thay thế giữa lúc kiểm tra và lúc mở (**TOCTOU**).
- Filename được URL-decode hoặc normalize khác nhau giữa các lớp.
- Các file “đầu vào” có thể khiến utility tự mở thêm file phụ, config, cache hoặc output path.
- Process con có quyền hệ thống, không tự mang quyền actor/tenant của HTTP request.

Một lần gọi `Path.resolve()` không tự loại bỏ mọi race condition. Với dịch vụ nhạy cảm, cân nhắc file handle/descriptor, filesystem sandbox hoặc API thao tác tương đối với directory handle để giảm rủi ro path replacement.

## 12. Tránh shell khi cần pipeline, redirect và glob

### 12.1. Pipeline

Thay vì dựng chuỗi `cat FILE | grep TERM` từ input, có thể đọc file và lọc trực tiếp bằng API stream. Nếu thật sự cần nhiều tiến trình, nối **stdout stream của tiến trình A** với **stdin của B** bằng process API, thay vì đưa toàn bộ câu lệnh qua `sh -c`. Cần giới hạn output, vòng đời và quyền ở cả hai process.

### 12.2. Redirection

Thay vì tạo command có dấu `>`, mở output file bằng filesystem API và truyền file handle cho process:

~~~python
import subprocess

# server_input_path và server_output_path đã được server chọn và authorize.
with open(server_output_path, "wb") as output_file:
    subprocess.run(
        ["/usr/bin/sha256sum", "--", server_input_path],
        stdout=output_file,
        stderr=subprocess.PIPE,
        check=True,
        shell=False,
        timeout=10,
    )
~~~

Giới hạn `stderr` nếu chương trình có khả năng ghi lượng lớn; kiểm soát file overwrite, symlink và quyền output. Mục tiêu ví dụ là **redirect bằng API, không qua shell**.

### 12.3. Wildcard và xử lý nhiều file

Thay vì đưa `*.csv` cho shell khai triển, liệt kê file bằng filesystem API trong một vùng cố định, kiểm tra từng entry, giới hạn số lượng và tránh đi theo symlink ngoài chính sách.

### 12.4. Nhiều bước xử lý

Thay vì tạo `cmd1 && cmd2 && cmd3`, viết các **job steps** rõ ràng: validate input → tạo tài nguyên → xử lý → xuất kết quả. Mỗi bước có status, quyền, timeout, retry và cleanup riêng. Điều này vừa giảm bề mặt injection, vừa giúp audit và xử lý lỗi chính xác.

## 13. Khi bắt buộc có shell

Một số script quản trị nội bộ có thể cần shell. Điều đó không có nghĩa một backend công khai nên nhận command string từ user rồi thực thi.

Ưu tiên:

1. **Tìm API khác trước.** Có thể thay thao tác bằng thư viện hoặc direct process không?
2. **Giữ script source cố định và đáng tin.** Không đưa request hoặc AI output làm một phần script text.
3. **Dữ liệu đi qua interface riêng.** Nếu script nhận args/stdin/config, xác định parser và áp validation/escaping theo context đó.
4. **Kiểm soát quyền script, binary và dependencies.** Không cho tài khoản kém tin cậy sửa code/script.
5. **Giới hạn quyền và môi trường thực thi.** Account ít quyền, filesystem/network sandbox, timeout và resource quotas.
6. **Phê duyệt hành động nhạy cảm.** Việc gọi script phải qua authentication và authorization độc lập.

Đối với sản phẩm thực sự cung cấp dịch vụ chạy lệnh cho người dùng, hãy coi đó là **hệ thống remote code execution có chủ đích**, cần môi trường cô lập chuyên biệt. Không có một hàm `escapeShell()` tự viết nào biến arbitrary user-controlled command string thành an toàn cho backend nhiều tenant.

## 14. Least privilege và resource limits

Ngay cả khi toàn bộ argv được tạo đúng, process bên ngoài vẫn có thể:

- Đọc/ghi file bằng quyền của account chạy worker.
- Kết nối mạng hoặc tải nội dung ngoài ý định.
- Phân tích file bị lỗi hoặc có nội dung độc hại.
- Tiêu thụ CPU, RAM, file descriptors, dung lượng đĩa.
- Chạy quá lâu hoặc tạo các process con.
- Ghi dữ liệu nhạy cảm lên stdout/stderr/log.

| Lớp | Biện pháp |
| --- | --- |
| **Identity** | Service account ít quyền, không chạy root/admin nếu không cần |
| **Filesystem** | Chỉ cho phép thao tác trên vùng input/output theo công việc |
| **Network** | Chặn outbound không cần, giới hạn đích truy cập |
| **Sandbox** | Container/job isolation/OS sandbox theo mô hình đe dọa |
| **Timeout** | Deadline, hủy process và descendants khi cần |
| **Resource** | CPU/memory/disk quotas, input size, concurrency caps |
| **Output** | Bounded stdout/stderr, không trả raw stderr cho client |
| **Integrity** | Pin executable/dependencies, bảo vệ thư mục và plugin paths |
| **Observability** | Command ID, trace ID, duration, exit status; tránh lộ secrets |

Container không phải hàng rào đầy đủ nếu chạy privileged, mount host paths nhạy cảm hoặc có quyền mạng rộng. Phải kiểm tra **quyền thực** của job, không chỉ tên công nghệ sandbox.

## 15. Các lỗi còn tồn tại dù không gọi shell

**Option injection.** Program đích diễn giải một argument như flag. Dùng mapping/allowlist và đọc docs của CLI.

**Path traversal hoặc confused deputy.** Backend đọc/ghi file ngoài quyền caller vì process có quyền rộng. Dùng asset ID, authorization và storage handles.

**Config/template/script injection bên trong CLI.** Utility có thể coi một argument/file/stdin như ngôn ngữ cấu hình hoặc lệnh. Cần parser-safe API, whitelist capabilities hoặc sandbox.

**Unsafe output reuse.** Stdout, stderr, tên file và metadata từ tool có thể chứa dữ liệu không tin cậy. Khi chuyển sang SQL, HTML, LDAP, XPath, template hoặc LLM/agent, cần **phòng vệ tại sink mới**.

**Quyền và logic nghiệp vụ.** Một argv hoàn toàn hợp lệ vẫn có thể yêu cầu chuyển đổi sai tài sản hoặc xuất thông tin người dùng không được phép xem.

Những ví dụ này cho thấy **“không dùng shell” là phòng vệ cần thiết trong nhiều tác vụ, nhưng không phải toàn bộ mô hình bảo mật**.

## 16. Case study: API tính checksum cho file upload

### 16.1. Thiết kế ban đầu

~~~python
# Anti-pattern: client cung cấp filename raw.
file_name = request_json["filename"]

result = subprocess.run(
    "sha256sum " + file_name,
    shell=True,
    capture_output=True,
    text=True,
)
return {"checksum": result.stdout}
~~~

Vấn đề gồm shell injection, arbitrary path, thiếu quyền tenant/owner, thiếu timeout và output handling.

### 16.2. Thiết kế sử dụng thư viện và object authorization

~~~python
from hashlib import sha256

def checksum_asset(actor, asset_id, asset_repository):
    if type(asset_id) is not str or not 1 <= len(asset_id) <= 128:
        raise ValueError("Invalid asset ID")

    # Hàm giả định phải xác minh quyền actor/tenant trong storage.
    asset = asset_repository.get_authorized_asset(actor, asset_id)

    digest = sha256()
    size = 0

    with asset.open_binary_read() as stream:
        while chunk := stream.read(64 * 1024):
            size += len(chunk)
            if size > 100 * 1024 * 1024:
                raise ValueError("Asset too large")
            digest.update(chunk)

    return {"asset_id": asset_id, "sha256": digest.hexdigest()}
~~~

`get_authorized_asset` và `open_binary_read` là interface minh họa, cần được hiện thực theo storage thực tế. Chúng phải giải quyết việc xác minh quyền, handle/path, race và phiên bản file. Đoạn mã chỉ minh họa cách **loại bỏ shell và process** cho tính toán checksum.

### 16.3. Khi vẫn cần utility ngoài

Nếu công cụ chuyên dụng không có library phù hợp, dùng một worker:

- Executable cố định, version đã pin.
- Arguments tạo từ enum và server-selected paths.
- Cấu hình không cho tải plugin/script/network nếu công việc không cần.
- Worker chạy ít quyền, sandbox, timeout và quota.
- Log metadata, không log raw data chứa secrets.
- Kiểm thử với data giả và trên đúng OS/utility thực tế.

## 17. Unit test xác minh không dùng shell

Một test không cần thực thi công cụ thật có thể xác minh **lời gọi**:

~~~python
import subprocess

def inspect_file(server_path):
    return subprocess.run(
        ["/opt/app/bin/inspector", "--input", server_path],
        shell=False,
        check=True,
        timeout=10,
    )
~~~

~~~python
from unittest.mock import patch

def test_argv_is_separated_and_shell_disabled():
    path = "/srv/assets/report; draft.txt"  # Dấu câu là dữ liệu.

    with patch("subprocess.run") as run:
        inspect_file(path)

    args, kwargs = run.call_args
    assert args[0] == ["/opt/app/bin/inspector", "--input", path]
    assert kwargs["shell"] is False
    assert kwargs["check"] is True
    assert kwargs["timeout"] == 10
~~~

`/opt/app/bin/inspector` là executable **giả định**. Bài test chứng minh hàm Python truyền argument như dự kiến, **chưa** chứng minh binary nhận `--input` an toàn hay kiểm tra quyền path. Cần test tích hợp trên binary thật và sandbox khi triển khai.

### 17.1. Ma trận test

| Trường hợp | Đầu vào/điều kiện | Bất biến |
| --- | --- | --- |
| Tên file có dấu cách, `;`, `&` | Filename hợp lệ đặc biệt | Một argument; không sinh command khác |
| Dấu nháy, Unicode | Tên/label có ký tự đặc biệt | Không cần shell quoting |
| Tên bắt đầu bằng dấu `-` | Input trông như flag | CLI không đổi option ngoài ý định |
| Raw program name | Client yêu cầu binary khác | Bị từ chối; server chọn executable |
| Raw argv | Client gửi flags bất kỳ | Bị từ chối hoặc chuyển qua allowlist |
| PATH bị thay đổi | Môi trường test có binary cùng tên | Không chạy executable giả |
| CWD không tin cậy | Có file config cùng tên | Tool không tự tải config ngoài chính sách |
| Đường dẫn ngoài tenant | Asset ID của tenant khác | Không đọc/ghi dữ liệu ngoài quyền |
| Symlink/file bị thay | Race trong storage | Không vượt quyền theo handle/sandbox |
| CLI output rất lớn | Tool test phát nhiều stdout/stderr | Không làm hết memory/disk |
| Utility treo | Test giả lập tiến trình chậm | Timeout, hủy và cleanup |
| Windows batch file | Script `.bat/.cmd` | Kiểm tra OS semantics thực, không giả định POSIX |
| Kết quả tool đưa lên web | Output chứa HTML-like data | Render như dữ liệu, tránh stored XSS |
| AI phát sinh công cụ | Model đề xuất lệnh/argv | Tool server xác thực và allowlist thao tác |

Unit test nên kiểm tra **argument list và options**, integration test quan sát **program thực sự chạy, tài nguyên bị tác động và quyền**. Đừng dùng lệnh phá hoại trên môi trường production để thử phòng vệ. Dữ liệu giả, filesystem sandbox và mô phỏng output là đủ cho phần lớn regression tests.

## 18. Những hiểu nhầm phổ biến

**“Chỉ cần đặt dấu nháy quanh input là an toàn.”** Không. Quoting phụ thuộc shell, OS và vị trí; tránh shell tốt hơn việc phát triển hàm quote chung.

**“`shell=False` ngăn mọi command injection.”** Không. Nếu chạy `/bin/sh -c` dưới `shell=False` thì vẫn gọi shell; nếu binary phân tích flags hoặc script từ dữ liệu thì còn option/parser injection.

**“`execFile` hoặc `ProcessBuilder` kiểm soát file permissions.”** Không. Chúng chỉ là APIs tạo process; quyền tài nguyên phải được kiểm tra riêng.

**“`--` luôn ngăn option injection.”** Không. Nó phụ thuộc utility và không chặn mọi kiểu argument semantics.

**“Lệnh đã an toàn trên Linux thì cũng an toàn trên Windows.”** Không. Command-line quoting, executable types và batch scripts có hành vi khác.

**“Dùng thư viện không bao giờ có injection.”** Không. Một số thư viện nhận expression, template, URL hoặc config script; vẫn cần cấu trúc an toàn và authorization đúng sink.

**“Container có nghĩa là process không gây hại.”** Không. Quyền container, mounts, network và quotas quyết định phạm vi tác động.

**“Dữ liệu trả về từ utility là tin cậy.”** Không. Output có thể chịu ảnh hưởng input, có thể gây XSS hoặc prompt injection nếu dùng sai ở sink tiếp theo.

## 19. Checklist code review

1. Có thể **không chạy shell và không chạy subprocess** bằng library API không?
2. Có code nào ghép command string rồi gọi `shell=True`, `exec(...)`, `sh -c`, `cmd /c` hoặc `powershell -Command` không?
3. Executable có cố định, đường dẫn được deployment quản lý, binary được pin và không bị sửa bởi user không?
4. Có truyền argument array thay cho tự ghép/quote một command line không?
5. Flags, subcommands, option prefixes, response files và parser của CLI có được allowlist/thẩm định không?
6. Có phân biệt name/path từ client và asset/file handle đã xác thực quyền không?
7. Có kiểm tra symlink, path traversal, working directory và TOCTOU theo mức đe dọa không?
8. `PATH`, environment, secrets, proxy/config và file permissions có được hạn chế không?
9. Trên Windows có script `.bat/.cmd`/command processor; đã xác minh runtime thực tế chưa?
10. Process có least privilege, sandbox, timeout, output cap và concurrency limit không?
11. Stdout/stderr/log có thể lộ secret hoặc được đưa vào HTML/LLM/SQL mà không qua kiểm soát không?
12. Có unit test cho argv/shell options và test tích hợp trên đúng OS, binary, tenant và input đặc biệt không?

## 20. Bài tập thực hành

**Bài 1 — Loại bỏ shell.** Một endpoint dùng `subprocess.run("sha256sum " + filename, shell=True)` để tính hash. Hãy thiết kế lại API nhận `asset_id` và dùng `hashlib`; giải thích cách ràng buộc quyền/tenant trước khi mở file.

**Bài 2 — Vẫn có shell dù `shell=False`.** Vì sao `subprocess.run(["/bin/sh", "-c", command], shell=False)` vẫn nguy hiểm khi `command` đến từ request?

**Bài 3 — Option injection.** Một lời gọi direct process nhận tên file từ user làm argument. Tên file bắt đầu bằng `-`. Bạn cần kiểm tra những gì trong docs của utility và chọn cấu trúc API nào để giảm rủi ro?

**Bài 4 — Binary path.** Một service dùng `subprocess.run(["converter", path], shell=False)` nhưng thư mục trong `PATH` có thể bị người dùng ghi. Xác định rủi ro và đề xuất thay đổi về executable location, quyền thư mục và environment.

**Bài 5 — Công cụ AI.** Một model trả JSON chứa `executable` và `args` để xử lý ảnh. Hãy đổi thành contract `asset_id`, `operation`, `preset` có allowlist, authorization, sandbox và giới hạn tác vụ; giải thích vì sao JSON hợp lệ không làm command đáng tin.

## 21. Tổng kết

**Không gọi shell khi không cần** là một nguyên tắc trực tiếp chống OS command injection: loại bỏ tầng shell parser khỏi đường đi của dữ liệu không tin cậy. Khi tác vụ có API trong thư viện, hãy ưu tiên thư viện. Nếu phải gọi chương trình ngoài, hãy sử dụng **executable tin cậy + argv tách riêng** qua API direct process, thay vì tạo shell command string.

Tuy nhiên, `shell=False` không ngăn mọi loại lỗi. Chương trình đích vẫn có thể diễn giải argument như flag hoặc script; path có thể trỏ ra ngoài phạm vi quyền; process có thể thừa hưởng environment, secret và quyền quá rộng. Vì vậy cần kết hợp **server-controlled options, validation, authorization, kiểm soát path/PATH/cwd/env, least privilege, sandbox, timeout và kiểm thử theo OS thực tế**.

Đây là một ứng dụng của nguyên tắc xuyên suốt module phòng chống injection: **mỗi khi dữ liệu đi đến một interpreter hoặc sink mới, phải giữ nó ở vai trò dữ liệu bằng API và kiểm soát phù hợp ngữ cảnh** — dù đó là OS command, SQL/NoSQL, LDAP/XPath, HTML/template hay công cụ AI agent.

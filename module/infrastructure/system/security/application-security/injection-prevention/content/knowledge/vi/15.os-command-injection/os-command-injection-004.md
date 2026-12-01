# Argument list: Truyền tham số tiến trình an toàn để phòng chống OS command injection

## 1. Tại sao argument list là kỹ thuật phòng thủ quan trọng?

**OS command injection** xảy ra khi dữ liệu không tin cậy bị đưa vào một ngữ cảnh mà hệ điều hành, shell hoặc chương trình con diễn giải như **cú pháp điều khiển lệnh** thay vì một giá trị dữ liệu. Một lỗi thường gặp là xây chuỗi lệnh từ input rồi yêu cầu shell phân tích chuỗi đó.

Ví dụ một ứng dụng muốn in một tên vào đầu ra:

```python
import subprocess

user_name = "An"

# KHÔNG AN TOÀN khi user_name đến từ request:
subprocess.run("echo " + user_name, shell=True)
```

Nếu `user_name` chứa ký tự có nghĩa với shell, phần ghép thêm có thể bị xem là **một phần chương trình shell**. Kết quả không còn giới hạn ở việc truyền một tên để in.

**Argument list** (danh sách đối số, *argument vector* hoặc `argv`) là cách truyền **đường dẫn chương trình** và **từng đối số tách biệt** qua API tạo tiến trình, không tự dựng một câu lệnh cần shell phân tích:

```python
subprocess.run(
    ["/usr/bin/printf", "%s\n", user_name],
    shell=False,
    check=True,
)
```

Với cách này, `user_name` được truyền thành **một đối số riêng** của `printf`. Nếu giá trị có những ký tự như dấu chấm phẩy, khoảng trắng hay dấu dollar, những ký tự đó **không tự được shell thực thi** vì đoạn gọi này không yêu cầu shell phân tích chúng. Chương trình con vẫn có thể tự diễn giải nội dung đối số theo ngữ pháp riêng, vì vậy đây **chưa phải toàn bộ giải pháp**.

Bài thuộc chương **OS command injection** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi trong SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; các biện pháp gồm tham số hóa, output encoding, kiểm thử và phòng thủ theo ngữ cảnh. Trọng tâm của bài này là **ranh giới giữa shell command string và argument list**, cùng những giới hạn của biện pháp khi chương trình đích vẫn xử lý option, path, tài nguyên và quyền thực thi.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt executable, shell, command string, `argv`, option và đối số dữ liệu.
2. Giải thích vì sao `shell=False` kết hợp argument list giúp ngăn shell metacharacter trở thành cú pháp ở nhiều trường hợp.
3. Sử dụng API phù hợp trong Python, Node.js, Java, Go và .NET để tránh ghép chuỗi shell.
4. Nhận diện **argument injection/option injection** dù đã truyền danh sách đối số.
5. Kiểm soát executable, option, file path, environment, working directory, quyền và giới hạn tài nguyên.
6. Thiết kế kiểm thử phân biệt dữ liệu literal, option của chương trình và hành vi shell.

## 2. Mô hình thực thi: shell string khác argument vector

Khi chạy một chương trình, có thể tồn tại nhiều bộ phân tích theo thứ tự:

```mermaid
flowchart TD
    A["HTTP request / dữ liệu ngoài"] --> B["Ứng dụng xây lời gọi tiến trình"]
    B --> C{"Sử dụng shell để phân tích chuỗi?"}
    C -->|"Có: shell=True / sh -c / cmd /c"| D["Shell phân tích toán tử, quote, redirect, substitution"]
    D --> E["Shell tạo tiến trình hoặc chạy lệnh phụ"]
    C -->|"Không: executable + argument list"| F["API hệ điều hành tạo tiến trình"]
    F --> G["Chương trình đích nhận các đối số"]
    E --> G
    G --> H{"Chương trình đích hiểu đối số như gì?"}
    H -->|"Dữ liệu được phép"| I["Xử lý nghiệp vụ"]
    H -->|"Option / path / ngôn ngữ lệnh khác"| J["Vẫn cần validation và bảo vệ riêng"]
```

Với nhiều hệ Unix/POSIX, lời gọi kiểu `execve` đưa tên executable và mảng string làm đối số tới tiến trình mới. Nếu ứng dụng không gọi shell, hệ thống **không tự diễn giải** dấu chấm phẩy, pipe, redirect, wildcard hay command substitution theo quy tắc shell. Tuy nhiên, **chương trình đích** vẫn có thể xử lý những string nhận được dưới dạng flags, file names, URLs, biểu thức tìm kiếm hoặc ngôn ngữ thứ hai.

Trên Windows, cơ chế tạo tiến trình điển hình là `CreateProcess`, nơi phần command line thường được truyền dưới dạng chuỗi; thư viện cấp cao có thể chuyển argument list thành command line theo một quy tắc quote. Không phải mọi chương trình Windows dùng cùng một bộ parser đối số. Vì vậy, **không nên khẳng định argument list luôn là ranh giới tuyệt đối trên mọi nền tảng**, đặc biệt khi gọi `cmd.exe`, PowerShell, tệp `.bat`/`.cmd` hoặc chương trình có quy tắc parse đặc biệt.

### Những khái niệm khác nhau

| Khái niệm | Ví dụ | Vai trò |
| --- | --- | --- |
| **Executable** | `/usr/bin/grep` | Chương trình mà ứng dụng chọn để chạy |
| **Argument list** | `["-F", "--", needle, path]` | Từng đối số được API truyền riêng |
| **Shell command string** | `"grep -F " + needle + " " + path` | Một chuỗi sẽ được shell phân tích nếu chạy qua shell |
| **Option/flag** | `-F`, `--output` | Cú pháp do chính chương trình đích định nghĩa |
| **Option terminator** | `--` | Ở nhiều CLI POSIX, đánh dấu hết options, nếu chương trình hỗ trợ |
| **Data argument** | Từ khóa tìm kiếm, đường dẫn file | Giá trị có nghĩa nghiệp vụ; có thể vẫn cần kiểm tra ngữ nghĩa |
| **Environment/cwd** | `PATH`, thư mục hiện hành | Ngữ cảnh có thể ảnh hưởng executable và file được truy cập |

**Đừng trộn hai tầng bảo vệ:** không qua shell giảm rủi ro **shell command injection**; kiểm soát flags và file path giảm rủi ro **option injection, path traversal và thao tác vượt quyền**.

## 3. Ví dụ minh họa: ký tự shell trở thành dữ liệu literal

Giả sử người dùng cung cấp một đoạn văn bản:

```text
Xin chào; echo EXTRA
```

Mẫu không phù hợp với dữ liệu request:

```python
import subprocess

value = "Xin chào; echo EXTRA"
subprocess.run("echo " + value, shell=True)
```

Với shell có dấu chấm phẩy làm toán tử phân tách lệnh, chuỗi trên có thể bị phân tích thành **hai câu lệnh shell**, không còn là một lệnh in dữ liệu.

Mẫu dùng argument list:

```python
subprocess.run(
    ["/usr/bin/printf", "%s\n", value],
    shell=False,
    check=True,
)
```

Ở mẫu thứ hai, chuỗi chứa dấu chấm phẩy được truyền như **một đối số dữ liệu**; `printf` nhận format cố định `"%s\n"`. Phần `echo EXTRA` chỉ là nội dung được in, không được shell xử lý thành lệnh thứ hai.

### Tại sao format string cũng phải cố định?

Ngay cả khi không có shell, vẫn có thể sai nếu để dữ liệu không tin cậy quyết định **format/option** của công cụ. Với `printf`, format string có cú pháp riêng. Do đó ví dụ giữ `"%s\n"` là hằng số và đặt dữ liệu ở **đối số tiếp theo**.

Bài học không phải “bất cứ string nào trong argument list cũng an toàn”, mà là **tách cấu trúc lệnh do ứng dụng sở hữu khỏi những giá trị đã kiểm tra**.

## 4. Những mẫu gọi tiến trình dễ gây command injection

### 4.1. Python `shell=True` với dữ liệu ghép vào lệnh

```python
# RỦI RO: file_name đến từ request, shell sẽ parse toàn bộ chuỗi.
subprocess.run("cat " + file_name, shell=True)
```

Một chuỗi do client điều khiển có thể chứa những ký hiệu mà shell coi là toán tử. Việc thử xóa dấu chấm phẩy hoặc dấu nháy không đủ: các shell có nhiều cơ chế khác nhau như command substitution, redirect, biến môi trường, newline và escape.

### 4.2. Node.js `exec` với chuỗi động

```javascript
import { exec } from "node:child_process";

// RỦI RO: exec chạy một shell để diễn giải command string.
exec("grep " + searchTerm + " " + filePath, (error, stdout) => {
  // ...
});
```

`exec` dành cho command string cần shell; nó không tương đương với `execFile` hoặc `spawn` mặc định không dùng shell. Dù có API tên là “exec”, cần kiểm tra **nó có gọi shell không và kiểu đối số được truyền như thế nào**.

### 4.3. Java gọi shell một cách tường minh

```java
// RỦI RO: phần lệnh trong tham số sau -c có cú pháp shell.
new ProcessBuilder(
    "/bin/sh", "-c", "grep " + userPattern + " /srv/reports/data.txt"
).start();
```

`ProcessBuilder` nhận một danh sách đối số, nhưng **executable đang được chọn chính là shell `/bin/sh`**; đối số `-c` yêu cầu shell diễn giải string tiếp theo. Do đó chỉ “đã dùng ProcessBuilder” chưa chứng minh rằng không có shell injection.

### 4.4. Khi nào nên bỏ hẳn tiến trình ngoài?

Nếu chỉ cần tìm chuỗi trong file, đọc JSON, xử lý ảnh đơn giản, giải nén định dạng được hỗ trợ hoặc tính hash, ứng dụng nên cân nhắc **thư viện/API trong tiến trình** thay vì gọi command. Việc không tạo tiến trình loại bỏ một bề mặt rủi ro và giảm phụ thuộc executable, môi trường, quyền và timeout.

Ví dụ Python tính SHA-256 có thể dùng `hashlib`, không phải tạo chuỗi `sha256sum <filename>` để shell chạy. Tuy nhiên, thư viện thay thế cũng phải an toàn trước file path traversal, input khổng lồ, parser bugs và authorization.

## 5. Python: dùng `subprocess.run` với danh sách đối số

### 5.1. Mẫu cơ bản

```python
import subprocess

def print_user_text(text: str) -> None:
    if type(text) is not str or len(text) > 200:
        raise ValueError("Invalid text")

    subprocess.run(
        ["/usr/bin/printf", "%s\n", text],
        shell=False,
        check=True,
        timeout=2,
    )
```

Phân tích:

- `/usr/bin/printf` là đường executable do server chọn, không lấy từ request.
- `"%s\n"` là format cố định; `text` chỉ là một đối số.
- `shell=False` giữ lời gọi khỏi quá trình phân tích shell thông thường.
- `check=True` khiến mã phát hiện exit code khác 0 bằng exception; **không liên quan trực tiếp tới chống injection**.
- `timeout=2` giảm thời gian chờ ở trường hợp tiến trình treo; vẫn cần quản lý tài nguyên và hậu quả ở mức nghiệp vụ.
- `len(text)` chỉ minh họa giới hạn kích thước; với Unicode và encoding phức tạp, độ dài chuỗi không luôn tương đương số byte.

Ví dụ dùng đường dẫn POSIX và công cụ `printf`; cần điều chỉnh **binary path** theo môi trường triển khai. Đừng chuyển lại thành `shell=True` chỉ vì hệ điều hành khác không có file này.

### 5.2. Truyền command dưới dạng mảng không tự quoting chuỗi

```python
args = ["/usr/bin/printf", "%s\n", user_text]
subprocess.run(args, shell=False)
```

Không cần tự bọc `user_text` trong dấu nháy kép hoặc gọi `shlex.quote` trước khi đưa vào mảng. Những dấu nháy tự thêm có thể được truyền thành ký tự literal và làm đổi dữ liệu.

`shlex.quote` là một tiện ích cho **một số ngữ cảnh POSIX shell**, không phải cơ chế escaping chung cho Windows, JSON, SQL hay chương trình đích. Nếu không cần shell, **không tạo command string để escape nó**.

### 5.3. Không truyền một chuỗi rồi kỳ vọng API tự tách đúng

```python
# Không nên coi đây là một argument list.
command = "/usr/bin/grep -F -- " + user_pattern
subprocess.run(command, shell=False)
```

Trên POSIX, string `command` ở `shell=False` không tự được tách như một câu shell đầy đủ theo cách nhiều người kỳ vọng. Hãy truyền **sequence gồm executable và từng đối số riêng**.

### 5.4. Ví dụ thực tế: tìm chuỗi literal trong báo cáo

Giả sử server có một file báo cáo đã được kiểm tra quyền, định danh từ kho tài nguyên nội bộ. Chức năng tìm văn bản literal có thể dùng `grep`:

```python
from pathlib import Path
import subprocess

def find_in_authorized_report(
    report_path: Path,
    needle: str,
) -> list[str]:
    if type(needle) is not str or not (1 <= len(needle) <= 100):
        raise ValueError("Invalid search text")

    # report_path phải được server xác định từ tài nguyên đã cấp quyền.
    # Bản ví dụ giả định file nhỏ, được giới hạn kích thước từ trước.
    result = subprocess.run(
        ["/usr/bin/grep", "-F", "-n", "--", needle, str(report_path)],
        shell=False,
        capture_output=True,
        text=True,
        timeout=2,
        check=False,
    )

    if result.returncode == 1:
        return []  # grep không tìm thấy kết quả
    if result.returncode != 0:
        raise RuntimeError("Search command failed")

    return result.stdout.splitlines()
```

Trong ví dụ POSIX này:

1. `-F` yêu cầu `grep` tìm **chuỗi literal**, không coi input là regular expression.
2. `-n` là option do server chọn để hiển thị số dòng.
3. `--` kết thúc phần option của `grep`, giúp một pattern bắt đầu bằng `-` không bị hiểu là option của lệnh.
4. `needle` và `report_path` đi dưới dạng **hai đối số riêng**, không dùng shell.
5. `report_path` **không đến trực tiếp từ client**, mà được chọn sau kiểm tra quyền.
6. Mã kiểm tra exit code vì `grep` thường trả `1` khi không tìm thấy; không bật `check=True` rồi coi “không tìm thấy” là lỗi hệ thống.

**Giới hạn của ví dụ:** `capture_output=True` giữ toàn bộ output trong RAM; chỉ phù hợp nếu file và kết quả đã được giới hạn. Với file lớn, cần stream đầu ra với **giới hạn byte/dòng**, đóng/hủy tiến trình đúng cách và kiểm tra rủi ro race condition. `grep` là tiện ích POSIX minh họa; CLI cụ thể có thể khác theo hệ điều hành.

### 5.5. Trường hợp dùng `Popen`

```python
process = subprocess.Popen(
    ["/usr/bin/grep", "-F", "--", needle, report_path],
    shell=False,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)
```

`Popen` cũng có thể dùng argument list. Nhưng phải thu thập stdout/stderr đúng cách và đặt timeout; nếu không, pipe đầy có thể khiến tiến trình block. Cách phổ biến là `communicate(timeout=...)` cùng xử lý timeout/kill theo tài liệu API. Khi kết quả lớn, không nên cố đọc tất cả vào bộ nhớ.

## 6. Node.js: `execFile` và `spawn` không dùng shell

### 6.1. Phân biệt `exec`, `execFile` và `spawn`

| API Node.js | Cách sử dụng thường gặp | Lưu ý bảo mật |
| --- | --- | --- |
| `exec(commandString)` | Chạy command string qua shell | Nguy hiểm khi có input nối vào string |
| `execFile(file, args)` | Chạy executable với danh sách đối số, mặc định không qua shell | Cần kiểm tra option injection, path và giới hạn output |
| `spawn(command, args)` | Tạo tiến trình và stream dữ liệu, mặc định `shell: false` | Phù hợp khi cần stream; vẫn kiểm soát flags và tài nguyên |
| `spawn(..., {shell: true})` | Nhờ shell phân tích lệnh | Argument list không còn là bảo đảm độc lập |
| `fork(modulePath)` | Tạo tiến trình Node cho module | Đường module và options vẫn cần kiểm soát |

### 6.2. Ví dụ `execFile` với danh sách đối số

```javascript
import { execFile } from "node:child_process";

function searchInReport(needle, approvedPath, callback) {
  if (typeof needle !== "string" || needle.length < 1 || needle.length > 100) {
    throw new Error("Invalid search text");
  }

  // approvedPath được tra từ tài nguyên đã kiểm tra quyền.
  execFile(
    "/usr/bin/grep",
    ["-F", "-n", "--", needle, approvedPath],
    {
      timeout: 2000,
      maxBuffer: 64 * 1024,
      windowsHide: true
    },
    (error, stdout, stderr) => {
      // grep exit code 1: không có dòng khớp.
      if (error && error.code === 1) return callback(null, []);
      if (error) return callback(new Error("Search command failed"));
      callback(null, stdout.split(/\r?\n/).filter(Boolean));
    }
  );
}
```

Điểm tốt: không dùng command string, tên executable và options do server quyết định, kết quả buffer được giới hạn. Cần bảo đảm `approvedPath` là path thực sự đã được cấp quyền, callback không phát tán stderr nhạy cảm, và cấu hình binary phù hợp hệ điều hành.

`execFile` trên Windows có khác biệt đáng chú ý đối với tệp `.bat`/`.cmd`, vốn thường cần trình thông dịch lệnh. Đừng đổi sang `shell:true` và ghép input tùy ý để chữa lỗi chạy batch file; ưu tiên executable an toàn hoặc tái thiết kế thao tác.

### 6.3. Ví dụ `spawn` với `shell:false`

```javascript
import { spawn } from "node:child_process";

const child = spawn(
  "/usr/bin/grep",
  ["-F", "--", needle, approvedPath],
  {
    shell: false,
    cwd: "/srv/app",
    windowsHide: true,
  }
);

// Trong hệ thống thật: đọc stdout/stderr theo giới hạn,
// xử lý error, exit, timeout và hủy tiến trình khi cần.
```

`spawn` hỗ trợ stream output; ứng dụng cần chủ động kiểm soát số byte, số tiến trình chạy đồng thời, exit code và cancellation. **Không biến `shell` thành giá trị do client lựa chọn**.

## 7. Java: `ProcessBuilder` tạo argument list, nhưng có thể gọi shell nếu muốn

```java
import java.util.List;

List<String> command = List.of(
    "/usr/bin/grep",
    "-F",
    "-n",
    "--",
    userNeedle,
    approvedFilePath
);

ProcessBuilder builder = new ProcessBuilder(command);
Process process = builder.start();
```

`ProcessBuilder` giữ các phần tử command list thành các thành phần riêng cho việc tạo tiến trình theo cơ chế của Java và hệ điều hành. Tuy nhiên:

- Nếu phần tử executable là `/bin/sh` và một đối số là `-c`, shell vẫn parse command string tiếp theo.
- Một input được đặt ở vị trí option của `grep` vẫn có thể bị chương trình diễn giải thành flag.
- Một input đường dẫn file vẫn có thể trỏ tới file trái phép nếu không kiểm tra quyền.
- Nếu không đọc stdout/stderr hoặc redirect phù hợp, process có thể block vì pipe đầy.
- Phải đặt deadline/hủy tiến trình và xử lý return code theo đặc điểm CLI.

Một mẫu quản lý timeout ở mức minh họa cho tác vụ không cần output:

```java
import java.util.List;
import java.util.concurrent.TimeUnit;

ProcessBuilder pb = new ProcessBuilder(
    List.of("/usr/bin/printf", "%s\n", userText)
);
// Demo này không sử dụng output; hệ thống thật cần ghi nhận kết quả có giới hạn.
pb.redirectOutput(ProcessBuilder.Redirect.DISCARD);
pb.redirectError(ProcessBuilder.Redirect.DISCARD);

Process p = pb.start();
if (!p.waitFor(2, TimeUnit.SECONDS)) {
    p.destroyForcibly();
    p.waitFor();
    throw new IllegalStateException("Child process timed out");
}
if (p.exitValue() != 0) {
    throw new IllegalStateException("Child process failed");
}
```

Đoạn code trình bày cách **không dùng shell** và xử lý timeout; không phải bộ quản lý process/descendants đầy đủ cho mọi tình huống.

## 8. Go: `exec.CommandContext` và đối số tách biệt

Với Go, `os/exec` cung cấp `exec.Command` và `exec.CommandContext`. Chúng thường tạo tiến trình mà không tự chạy một shell để phân tích command string. Ví dụ:

```go
package report

import (
    "context"
    "errors"
    "os/exec"
    "time"
)

func FindLiteral(ctx context.Context, needle, approvedFile string) ([]byte, error) {
    ctx, cancel := context.WithTimeout(ctx, 2*time.Second)
    defer cancel()

    cmd := exec.CommandContext(
        ctx,
        "/usr/bin/grep",
        "-F",
        "--",
        needle,
        approvedFile,
    )
    output, err := cmd.CombinedOutput()

    // grep trả exit code 1 nếu không tìm thấy.
    var exitErr *exec.ExitError
    if errors.As(err, &exitErr) && exitErr.ExitCode() == 1 {
        return []byte{}, nil
    }
    if err != nil {
        return nil, err
    }
    return output, nil
}
```

`needle` là **một đối số riêng**, không được ghép vào shell command string. Trước khi sử dụng, handler vẫn phải validate needle và lấy `approvedFile` qua kiểm tra quyền.

**Giới hạn:** `CombinedOutput` có thể tích lũy nhiều dữ liệu trong RAM nếu chương trình đích sinh output lớn. `CommandContext` hủy tiến trình được quản lý theo context, nhưng ứng dụng thực tế còn phải xét tiến trình con, tài nguyên còn lại, giới hạn concurrency và hành vi của OS. Nên ưu tiên xử lý file trực tiếp bằng thư viện Go nếu chức năng không thực sự cần CLI.

## 9. .NET: `ProcessStartInfo.ArgumentList` và `UseShellExecute`

Trong .NET hiện đại, `ProcessStartInfo` có `ArgumentList` để lập từng đối số thay vì tự nối `Arguments` thành một string cần quoting.

```csharp
using System.Diagnostics;

var info = new ProcessStartInfo
{
    FileName = "/usr/bin/grep",
    UseShellExecute = false,
    RedirectStandardOutput = true,
    RedirectStandardError = true,
    CreateNoWindow = true
};

info.ArgumentList.Add("-F");
info.ArgumentList.Add("--");
info.ArgumentList.Add(needle);
info.ArgumentList.Add(approvedFile);

using var process = Process.Start(info)
    ?? throw new InvalidOperationException("Could not start process");

// Trong chương trình thật: đọc stdout/stderr không gây deadlock,
// chờ/hủy có deadline và giới hạn lượng dữ liệu đã nhận.
```

`ArgumentList` làm giảm lỗi quoting từng tham số. Không nên vừa tùy ý sửa `Arguments` vừa thêm `ArgumentList`; chọn một cách nhất quán theo API. Trên Windows, phải xem xét cách chương trình đích parse command line và tránh trực tiếp gọi `cmd.exe`/PowerShell/batch script với input không đáng tin cậy.

## 10. Argument list không tự động chặn option injection

### 10.1. Một đối số vẫn có thể là option

Đây là bẫy thiết kế quan trọng:

```python
# Không qua shell, nhưng đầu vào có thể bị grep coi là option.
subprocess.run(
    ["/usr/bin/grep", user_pattern, report_path],
    shell=False,
)
```

Nếu `user_pattern` bắt đầu bằng ký tự `-`, CLI có thể hiểu nó là một option thay vì **chuỗi tìm kiếm**, tùy quy tắc parse của `grep`.

Cách xử lý thích hợp khi CLI hỗ trợ:

```python
subprocess.run(
    ["/usr/bin/grep", "-F", "--", user_pattern, report_path],
    shell=False,
)
```

`--` là **dấu kết thúc options** của nhiều tiện ích Unix/POSIX; sau đó những đối số bắt đầu bằng `-` được hiểu là operand. Nhưng `--` **không được bảo đảm tồn tại với mọi chương trình**, không kiểm soát được mọi parser con, và không tự ngăn chương trình diễn giải một operand thành URL, script, biểu thức khác hay path trái phép.

### 10.2. Nếu `--` không được hỗ trợ?

Áp dụng bảo vệ phù hợp với **chính CLI đang gọi**:

1. Chỉ chấp nhận dữ liệu theo **grammar nghiệp vụ** đã định, ví dụ ID hoặc filename.
2. Dùng option có nghĩa tường minh như `--pattern=...` nếu công cụ hỗ trợ và được kiểm chứng.
3. Kiểm soát vị trí argument theo tài liệu chương trình.
4. Map lựa chọn chức năng sang **option hằng số**, không cho client đưa tùy ý một flag.
5. Khi CLI quá phức tạp hoặc không có cách truyền dữ liệu rõ ràng, thay bằng thư viện/API trong tiến trình.

Không khuyến khích thiết kế bộ escape argument tùy tiện cho mọi CLI. **Cơ chế cần biết đích nhận và ngữ nghĩa operand**.

### 10.3. Đừng cho client chọn executable hoặc option bằng chuỗi tự do

Sai:

```python
tool = request_json["tool"]
flags = request_json["flags"]
subprocess.run([tool, *flags], shell=False)
```

Dù không gọi shell, client được quyền chọn **chương trình và options cần chạy**. Đây là một thiết kế nguy hiểm vì nó mở ra một giao diện chạy lệnh tổng quát.

Nên cho client chọn mã nghiệp vụ:

```python
OPERATIONS = {
    "summary": ["/usr/local/bin/report-tool", "--summary"],
    "details": ["/usr/local/bin/report-tool", "--details"],
}

def run_report_operation(operation: str, report_id: str):
    if operation not in OPERATIONS:
        raise ValueError("Unsupported operation")
    if not report_id.isascii() or not report_id.isdigit():
        raise ValueError("Invalid report ID")

    # report_id còn phải được kiểm tra quyền ở tầng dữ liệu.
    args = [*OPERATIONS[operation], "--", report_id]
    return subprocess.run(
        args,
        shell=False,
        timeout=3,
        check=True,
    )
```

Ví dụ giả định `report-tool` **hỗ trợ `--`** và xử lý report ID thành dữ liệu đúng hợp đồng. Kiểm tra `isdigit` chưa giới hạn độ dài, nên triển khai thực tế cần kiểm tra tối đa, kiểu/canonicalization, quyền truy cập và cách program parse report ID. Hai thao tác `summary` và `details` cũng phải có authorization riêng nếu quyền khác nhau.

## 11. Executable, `PATH`, environment và working directory

Ngay cả argument list có các phần tử đúng kiểu, **lệnh thực sự được chạy** và **ngữ cảnh chạy** vẫn ảnh hưởng an toàn.

### 11.1. Cố định executable

Không lấy tên chương trình từ request, file upload, một bản ghi chưa tin cậy hoặc biến môi trường có thể bị kiểm soát. Nên cấu hình executable cụ thể tại server và quản lý tính toàn vẹn của binary.

Sử dụng đường dẫn tuyệt đối như `/usr/bin/grep` giúp giảm rủi ro tìm nhầm chương trình qua `PATH` trên môi trường POSIX. Tuy nhiên phải bảo đảm bản thân đường dẫn/binary có quyền sở hữu và quyền ghi phù hợp; không dùng path nằm trong thư mục người dùng có thể chỉnh sửa.

### 11.2. Không tin mọi environment variable

Một số chương trình thay đổi hành vi theo environment: `PATH`, locale, home directory, cấu hình, dynamic library search path, proxy, runtime options và các biến đặc thù ứng dụng. Nếu tạo child process bằng môi trường do người dùng tác động, option/script/plugin không mong muốn có thể được nạp hoặc chương trình tìm resource sai.

Ví dụ Python với environment được kiểm soát theo deployment:

```python
import os
import subprocess

child_env = {
    "PATH": "/usr/bin:/bin",
    "LANG": "C",
}

result = subprocess.run(
    ["/usr/bin/grep", "-F", "--", needle, approved_file],
    shell=False,
    env=child_env,
    cwd="/srv/app",
    timeout=2,
    capture_output=True,
    text=True,
)
```

Đây là **mẫu minh họa**, không phải danh sách env đủ cho mọi binary. Một số chương trình cần biến cấu hình hợp lệ khác. Không truyền secret hoặc environment thừa cho child nếu nó không cần; tránh đưa biến nguy hiểm từ request vào `env`.

### 11.3. Working directory và đường dẫn tương đối

Nếu chương trình nhận đường dẫn tương đối, `cwd` ảnh hưởng file nào được mở. Một tên file tưởng an toàn có thể trỏ tới file không mong muốn nếu working directory bị thay đổi hoặc môi trường chứa symlink.

Nên chọn thư mục làm việc cố định, xác minh file theo quyền của chủ thể và ưu tiên **file ID → metadata server → đường dẫn thực tế**. Việc lọc ký tự của filename không thể xác định người dùng có quyền đọc file đó hay không.

## 12. File path, symlink và path traversal vẫn là vấn đề riêng

Giả sử endpoint nhận:

```text
GET /reports/download?id=R-42
```

Ứng dụng nên dùng `R-42` để tra bản ghi báo cáo trong database và kiểm tra tenant/owner/ACL, sau đó mới lấy đường dẫn file. Không nên dùng trực tiếp query parameter `?path=...` làm operand của một CLI, kể cả khi có `shell=False`.

Ví dụ chỉ minh họa validation file path:

```python
from pathlib import Path

REPORT_ROOT = Path("/srv/reports").resolve(strict=True)

def resolve_report_file(raw_name: str) -> Path:
    if type(raw_name) is not str:
        raise ValueError("Filename must be text")
    if raw_name.startswith(".") or "/" in raw_name or "\\" in raw_name:
        raise ValueError("Unsupported filename")
    if len(raw_name) > 80:
        raise ValueError("Filename too long")

    candidate = (REPORT_ROOT / raw_name).resolve(strict=True)
    if not candidate.is_relative_to(REPORT_ROOT):
        raise ValueError("File escapes report directory")
    if not candidate.is_file():
        raise ValueError("Not a regular file")
    return candidate
```

**Lưu ý:** `Path.is_relative_to` yêu cầu Python phiên bản hỗ trợ; ở đây đang chạy trên môi trường POSIX minh họa. Hàm này chỉ kiểm tra containment/path và loại file ở **thời điểm gọi**; nó **không bảo đảm quyền truy cập** và không loại bỏ **TOCTOU/race condition** nếu attacker có thể đổi symlink hay entry giữa lúc kiểm tra và lúc chương trình mở file.

Với workspace có thể bị ghi bởi user không tin cậy, cần cân nhắc API mở file theo descriptor, directory handle, `openat`/`openat2` và chính sách symlink, hoặc sao chép tài nguyên đã được cấp quyền vào không gian cô lập. Không suy ra “đã gọi `resolve()` nên file luôn an toàn”.

### File có tên bắt đầu bằng `-`

Một filename `-report.txt` có thể bị một CLI hiểu nhầm thành option nếu được đặt ở vị trí không rõ ràng. Khi công cụ hỗ trợ, đặt `--` trước operand; ngoài ra có thể sử dụng absolute path đã được kiểm soát. **Tuy nhiên, absolute path hoặc `--` không thay thế quyền đọc file và giới hạn những gì chương trình sẽ làm với file đó.**

## 13. Những nơi argument list không đủ bảo vệ

Argument list giữ ranh giới **tham số tiến trình**, nhưng không bảo đảm chương trình đích không diễn giải **nội dung tham số** như một ngôn ngữ khác.

| Tình huống | Vì sao argument list không đủ? | Cần làm thêm |
| --- | --- | --- |
| `/bin/sh -c` hoặc `cmd /c` | Đối số tiếp theo là source shell | Tránh gọi shell; nếu bất khả kháng, thiết kế command cố định và cơ chế truyền dữ liệu riêng |
| PowerShell `-Command` | Chuỗi sau option là chương trình PowerShell | Tránh nối input thành script; dùng API/hàm trực tiếp hoặc tham số có schema |
| CLI nhận biểu thức tìm kiếm/regex | Operand có ngữ nghĩa expression | Validate grammar hoặc dùng literal mode |
| CLI nhận đường dẫn file | Operand quyết định file được truy cập | Authorization, root isolation, symlink policy |
| CLI nhận URL | Có thể truy cập tài nguyên mạng ngoài ý định | Scheme/host allowlist, DNS/IP policy, chống SSRF |
| CLI hỗ trợ option tải plugin/config | Dữ liệu có thể ảnh hưởng hành vi thực thi | Option allowlist, config/binary thuộc quyền server |
| Chương trình gọi shell nội bộ | Có thể parse lại dữ liệu từ argv | Chọn tool an toàn, review hành vi của tool |
| `ssh` hoặc công cụ remote command | Phía từ xa có thể diễn giải chuỗi lệnh khác | API cấu trúc/remote command cố định, quyền từ xa tối thiểu |
| Tool xử lý tệp không tin cậy | File có thể khai thác parser/decoder | Sandbox, limit, cập nhật thư viện, quyền OS tối thiểu |
| Chạy dưới quyền root/admin | Mọi sai sót có tác động lớn hơn | Tài khoản tiến trình quyền tối thiểu, isolation |

Ví dụ nếu code gọi `["/bin/sh", "-c", untrusted_text]`, nó **vẫn đang đưa chuỗi không tin cậy vào shell**. Hình thức dữ liệu đầu vào của API có là list hay tuple không thay đổi bản chất của sink này.

Tương tự, một utility có thể tự dùng shell để thực thi hook, plugin hoặc command file. **Phải hiểu semantics của chương trình đích**, không chỉ đánh giá đoạn gọi tạo tiến trình.

## 14. Windows: command-line parsing khác POSIX

Trên POSIX, `execve` truyền một mảng đối số thực sự cho process mới. Trên Windows, `CreateProcess` nhận thông tin executable và command line; thư viện cấp cao thường **quote/escape các argument** thành một chuỗi command line theo một quy ước. Chương trình đích có thể sử dụng parser thông dụng của C runtime, nhưng một số chương trình tự parse và có quy tắc khác.

Vì vậy:

1. Ưu tiên API **argument list** của ngôn ngữ/framework hiện tại.
2. Không tự xây `cmd.exe /c <user input>` hoặc `powershell.exe -Command <user input>`.
3. Tránh gọi trực tiếp batch script `.bat`/`.cmd` từ input; chúng có thể kích hoạt xử lý bởi command interpreter tùy API/OS.
4. Kiểm tra cách executable đích phân tách dấu nháy, dấu gạch chéo ngược và option.
5. Nếu cần gọi script do tổ chức sở hữu, thiết kế script nhận tham số dữ liệu tách biệt, kiểm tra tham số ngay trong script và hạn chế quyền thực thi.
6. Kiểm thử hành vi thực tế trên Windows; không coi việc vượt test Linux là đủ cho cùng đường gọi trên Windows.

**Không có “một hàm escape shell chung cho mọi nền tảng”.** Việc ghép quote theo quy tắc POSIX rồi chuyển sang Windows shell có thể tạo ra kết quả ngoài ý định. Cách tốt nhất vẫn là tránh đưa input vào command string được shell diễn giải.

## 15. Security boundaries: argument list không phải authorization

Một user có thể gửi tên file không có ký tự điều khiển shell nhưng **không được quyền xem file đó**. Ví dụ:

```text
GET /export?reportId=483
ID 483: số nguyên hợp lệ
Lệnh gọi tool: executable cố định, argument list đúng
Báo cáo 483: thuộc tenant khác
Kết quả đúng: TỪ CHỐI, không chạy job đọc dữ liệu
```

Đối với mỗi tác vụ thực thi công cụ, cần kiểm tra:

- **Subject:** danh tính và role được xác thực từ server.
- **Action:** người dùng có quyền chạy `export`/`convert`/`delete`/`inspect` không?
- **Resource:** file, báo cáo hoặc bản ghi cụ thể thuộc ai, tenant/ACL nào?
- **Context:** trạng thái hiện hành, yêu cầu phê duyệt, số lượng và mức độ nhạy cảm?
- **OS principal:** tiến trình con đang chạy bằng UID/GID/service account nào, có quyền tối thiểu không?

Thứ tự kiểm tra cần phù hợp tính nguyên tử của thao tác. Với tác vụ bất đồng bộ, quyền có thể cần được kiểm tra lại lúc chạy và lúc tải kết quả; việc xác thực một request cũ không đương nhiên cho phép thao tác mãi về sau.

**Đường dẫn được sanitize hay argument list tách biệt không thể chứng minh quyền truy cập**. Ngược lại, đã được cấp quyền với file vẫn không cho phép nối đường dẫn đó vào chuỗi shell tùy ý.

## 16. Availability: process có thể treo, sinh quá nhiều output hoặc tạo tiến trình con

Chuyển từ shell string sang argument list giúp giảm một nhóm injection, nhưng tiến trình được phép chạy vẫn có thể:

- Chạy quá lâu hoặc không kết thúc.
- Sinh quá nhiều stdout/stderr làm đầy bộ nhớ hoặc pipe.
- Tiêu thụ CPU, disk, RAM hoặc file descriptors.
- Tạo các tiến trình con không bị dừng cùng parent.
- Giữ lock hoặc tệp tạm sau khi request timeout.
- Bị gọi lặp với tốc độ cao làm cạn worker/connection.
- Xử lý file quá lớn hoặc định dạng độc hại.

Cần kết hợp:

1. **Timeout và cancellation** có cơ chế giết tiến trình hoặc nhóm tiến trình phù hợp với OS.
2. **Giới hạn output:** đọc/stream có trần byte, dòng và kích thước dữ liệu; tránh `capture_output` vô hạn.
3. **Concurrency limit:** worker pool/queue, hạn mức theo user/tenant.
4. **Resource limits/isolation:** CPU, memory, filesystem và network theo khả năng của môi trường như container/cgroup hoặc OS job object.
5. **Giới hạn input/file:** số đối số, độ dài, kích thước tệp và độ sâu giải nén.
6. **Theo dõi exit code, latency và lỗi** mà không log dữ liệu nhạy cảm.
7. **Cleanup:** dọn temp file, file descriptor và tài nguyên sau timeout/failure.

Chỉ đặt `timeout=2` không đủ để tuyên bố mọi resource được thu hồi. Phải kiểm tra hành vi của API, hệ điều hành và chương trình đích, đặc biệt nếu nó tự sinh child process.

## 17. Kiểm thử argument list và ngữ nghĩa đối số

### 17.1. Ma trận tình huống

| Input/tình huống | Ranh giới cần kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| Văn bản `An` | Dữ liệu bình thường | Đúng một argument dữ liệu |
| Văn bản có dấu cách | Tách biệt argv | Vẫn là một argument |
| Văn bản có dấu chấm phẩy | Không có shell parse | Hiển thị/xử lý literal |
| Văn bản có dấu `$` hoặc dấu nháy | Không command substitution | Không chạy lệnh bổ sung |
| Dữ liệu chứa xuống dòng | Không sinh câu lệnh shell | Là một giá trị; log/output xử lý đúng |
| Search pattern bắt đầu bằng `-` | Option injection | Dùng `--` hoặc API literal phù hợp |
| Search string giống regex | Ngữ nghĩa chương trình | Chạy literal mode nếu nghiệp vụ cần literal |
| `mode=summary` | Option allowlist | Chỉ tạo flags cố định cho summary |
| `mode=arbitrary` | Chọn cấu trúc ngoài danh sách | Từ chối trước khi spawn |
| Client gửi tên executable | Quyền chạy chương trình | Không cho client chọn |
| User A gửi report ID của B | Authorization | Từ chối, không chạy tool |
| Path chứa `../` | Path traversal | Không truy cập ngoài root được phép |
| Path symlink có thể bị đổi | TOCTOU | Không mở tài nguyên trái phép |
| Tool trả exit code khác 0 | Xử lý lỗi | Không coi thành công |
| Tool sinh quá nhiều output | Availability | Bị giới hạn byte/memory |
| Tool chạy quá timeout | Availability | Bị hủy và cleanup đúng chính sách |
| Windows batch/PowerShell target | Ranh giới shell thứ hai | Không nội suy input vào script source |
| Dữ liệu từ DB được dùng làm argument | Second-order injection | Tiếp tục dùng API an toàn và validate |
| Tool nhận URL ngoài | SSRF/network authorization | Chỉ truy cập đích được phép |
| CLI chạy với quyền admin | Least privilege | Không sử dụng quyền cao không cần thiết |

### 17.2. Unit test bằng mock cho Python

Giả sử ta tách bước dựng danh sách đối số:

```python
def build_search_argv(pattern: str, approved_path: str) -> list[str]:
    if type(pattern) is not str or not (1 <= len(pattern) <= 100):
        raise ValueError("Invalid search pattern")
    if type(approved_path) is not str or not approved_path.startswith("/srv/"):
        raise ValueError("Unapproved path")
    return [
        "/usr/bin/grep",
        "-F",
        "-n",
        "--",
        pattern,
        approved_path,
    ]
```

**Lưu ý:** `startswith("/srv/")` chỉ là kiểm tra minh họa cho unit test argv, **không phải xác minh quyền/path hoàn chỉnh**. Trong sản phẩm thật, `approved_path` phải đến từ kho tài nguyên đã kiểm tra ACL, và cần xử lý symlink/TOCTOU theo mô hình tin cậy.

```python
import pytest

def test_literal_shell_like_text_is_one_argument():
    pattern = "hello; echo EXTRA"
    args = build_search_argv(pattern, "/srv/reports/one.txt")
    assert args == [
        "/usr/bin/grep",
        "-F",
        "-n",
        "--",
        "hello; echo EXTRA",
        "/srv/reports/one.txt",
    ]

def test_dash_prefixed_search_is_not_option():
    args = build_search_argv("--help", "/srv/reports/one.txt")
    assert args[3] == "--"
    assert args[4] == "--help"

@pytest.mark.parametrize("value", ["", "x" * 101, None, 1])
def test_invalid_search_value_rejected(value):
    with pytest.raises(ValueError):
        build_search_argv(value, "/srv/reports/one.txt")
```

Các test này kiểm tra **cấu trúc argv**, không thực sự chạy công cụ. Chúng cũng không chứng minh `approved_path` đã qua authorization, hoặc `grep` trên nền tảng mục tiêu có đúng semantics. Phải bổ sung integration test ở môi trường kiểm thử được kiểm soát.

### 17.3. Integration test an toàn

Với một executable/công cụ thật trong môi trường test:

1. Kiểm tra input có khoảng trắng, dấu nháy và dấu chấm phẩy được truyền như **một giá trị**, không tạo lệnh phụ.
2. Với công cụ hỗ trợ `--`, xác minh string bắt đầu bằng `-` không bị coi thành option.
3. Chạy test với file/đối tượng do test sở hữu, không thử trên dữ liệu người khác.
4. Kiểm tra danh sách option và binary không bao giờ chịu ảnh hưởng từ `req.body` ngoài enum đã định.
5. Dùng principal ít quyền để xác nhận không đọc/sửa file ngoài phạm vi.
6. Test timeout, output limit, exit code, stdout/stderr và cleanup.
7. Test đường Windows nếu sản phẩm chạy Windows; không suy ra kết quả chỉ từ Unix.
8. Nếu công cụ có chức năng gọi shell/remote command, kiểm tra quy tắc riêng của công cụ đích.
9. Kiểm tra log không làm lộ secret hoặc bị giả dạng dòng log bởi ký tự xuống dòng từ input.
10. Quan sát số tiến trình, tài nguyên và quyền thực thi sau lỗi.

Không cần thử những payload phá hoại để chứng minh nguyên tắc: **các string vô hại nhưng mang hình dáng shell metacharacters** đủ kiểm tra việc truyền literal, còn giới hạn quyền phải kiểm thử bằng tài nguyên test riêng.

## 18. So sánh với các kỹ thuật tách cấu trúc khỏi dữ liệu

Nguyên tắc **“server sở hữu cấu trúc, input chỉ cung cấp giá trị”** xuất hiện ở nhiều lớp:

| Bộ diễn giải | Cấu trúc không được nhận tùy ý | Cách truyền dữ liệu phù hợp |
| --- | --- | --- |
| **OS command** | Executable, shell syntax, flags | Argument list, option allowlist, path/permission validation |
| **SQL** | Query statement, identifier, keyword | Prepared statement cho giá trị; allowlist cấu trúc |
| **NoSQL** | Operator, field, pipeline | Typed query builder, runtime schema validation |
| **LDAP** | Filter expression | Escape/bind theo cú pháp LDAP |
| **XPath/XQuery** | Selector, query expression | XPath variables, selector allowlist |
| **Template engine** | Template source | Template variable binding và escaping đích |
| **HTML/JavaScript** | Markup/script syntax | Output encoding, serializer hoặc DOM text APIs |
| **LLM/agent** | Chỉ thị có thẩm quyền và quyền công cụ | Phân cấp tin cậy, tool authorization và schema cưỡng chế |

**Argument list không phải “parameterization vạn năng”.** Với shell, nó tránh việc hệ thống tự phân tích các metacharacters thành câu lệnh khi thật sự không qua shell. Nhưng dữ liệu đó vẫn có thể bị **chương trình đích** diễn giải như một option, URL, regex, file path hoặc ngôn ngữ khác. Phải áp dụng phòng vệ theo đúng sink thực tế.

### Second-order command injection

Dữ liệu lấy lại từ database, báo cáo hoặc tài liệu ngoài vẫn có thể chưa tin cậy:

```python
# Tên tệp lưu trong database có thể bắt nguồn từ người dùng.
saved_name = record.file_name

# Không an toàn nếu tạo lại shell command string.
subprocess.run("process-file " + saved_name, shell=True)
```

Việc một string đã được lưu bằng SQL binding không biến nó thành shell command an toàn. Hãy truyền argument list và kiểm soát quyền/path/option như đối với input trực tiếp.

## 19. Tình huống vận dụng: API xuất báo cáo

Một nền tảng có API:

```text
POST /reports/export
{
  "reportId": "R-42",
  "format": "pdf",
  "mode": "summary"
}
```

API gọi một công cụ tạo PDF ngoài tiến trình. Thiết kế dễ mắc lỗi:

```python
command = (
    "report-export --report " + request_json["reportId"]
    + " --format " + request_json["format"]
    + " --mode " + request_json["mode"]
)
subprocess.run(command, shell=True)
```

Bên cạnh shell injection, mã trên không xác minh quyền với report, option được phép, output path, timeout hoặc quyền của tiến trình.

**Một thiết kế phù hợp hơn:**

1. Parse JSON và validate chính xác `reportId`, `format`, `mode`; từ chối giá trị ngoài hợp đồng.
2. Từ phiên xác thực, kiểm tra user có quyền **export** đúng report và đúng tenant/ACL.
3. Lấy file nguồn và đường output từ metadata do server kiểm soát, không nhận raw path từ client.
4. Map `format=pdf`/`csv` và `mode=summary`/`detail` sang **options cố định do ứng dụng khai báo**.
5. Gọi executable theo đường cố định, truyền từng đối số bằng **argument list**, không `shell=True`.
6. Nếu chương trình hỗ trợ, đặt `--` trước những operand có thể bắt đầu bằng `-`; nếu không, dùng cơ chế truyền dữ liệu riêng của chương trình.
7. Chạy bằng service account ít quyền, trong môi trường giới hạn filesystem/network và tài nguyên.
8. Đặt timeout, giới hạn output và số job đồng thời; không để file tạm tồn tại vô hạn sau lỗi.
9. Ghi log tối thiểu, xử lý exit code, xác minh output được tạo đúng vùng lưu trữ.
10. Khi user tải báo cáo hoàn tất, kiểm tra lại quyền tải và không tiết lộ path hoặc credential của hệ thống.

Ví dụ mapping options:

```python
FORMAT_ARGS = {
    "pdf": ["--format", "pdf"],
    "csv": ["--format", "csv"],
}
MODE_ARGS = {
    "summary": ["--mode", "summary"],
    "detail": ["--mode", "detail"],
}

def build_export_argv(report_id: str, fmt: str, mode: str) -> list[str]:
    if fmt not in FORMAT_ARGS or mode not in MODE_ARGS:
        raise ValueError("Unsupported export option")
    if not report_id.startswith("R-") or len(report_id) > 40:
        raise ValueError("Invalid report ID")

    return [
        "/opt/app/bin/report-export",
        *FORMAT_ARGS[fmt],
        *MODE_ARGS[mode],
        "--report",
        report_id,
    ]
```

Mã trên chỉ minh họa **kiến trúc argv**, chưa phải quy trình xuất an toàn đầy đủ. Nó giả định công cụ `report-export` của hệ thống có các options đã nêu và `--report` nhận ID như một giá trị; phải xác minh semantics thực tế. `startswith("R-")` chưa đủ định nghĩa format ID nghiêm ngặt, và **không phải kiểm tra authorization**. Đặc biệt, mode `detail` có thể đòi quyền cao hơn `summary`.

### Câu hỏi tự đánh giá

1. Vì sao `["/bin/sh", "-c", userText]` **vẫn có rủi ro shell injection** mặc dù nó là danh sách ba đối số?
2. `shell=False` có bảo đảm một đối số `--help` không bị chương trình hiểu thành option không?
3. Trong ví dụ `grep`, vai trò của `-F` và `--` khác nhau thế nào?
4. Vì sao không nên gọi `shlex.quote` trước khi truyền input trong `subprocess.run([..., value], shell=False)`?
5. Khi một file path đã có dạng hợp lệ và đã resolve vào một thư mục, còn những vấn đề authorization/TOCTOU nào?
6. Trên Windows, vì sao cần thận trọng khi gọi `cmd.exe`, PowerShell hoặc `.bat` qua thư viện có argument list?
7. Nếu report export được gửi vào queue và chạy sau vài giờ, quyền nào cần kiểm tra lại tại thời điểm job chạy/tải kết quả?
8. Khi tiến trình con bị timeout, làm sao xác minh mọi tiến trình con, file tạm và tài nguyên đã được xử lý theo chính sách?

## 20. Checklist code review

Trước khi merge một tính năng gọi tiến trình ngoài, hãy trả lời:

1. **Có thực sự cần spawn process không**, hay dùng thư viện trong tiến trình?
2. **Executable được ai chọn?** Có cố định hoặc chỉ nằm trong allowlist có review không?
3. **API có dùng argument list** với shell disabled không?
4. Có đường đi nào dùng `shell=True`, `-c`, `/c`, PowerShell script source hoặc batch file không?
5. **Mỗi đối số có nghĩa gì đối với chương trình đích?** Có thể là flag, URL, regex hoặc path không?
6. Các option có được **map từ enum nghiệp vụ** không; `--` có được công cụ hỗ trợ không?
7. File/resource đã được kiểm tra tenant, owner/ACL, trạng thái và quyền hành động chưa?
8. Có xử lý path traversal, symlink, TOCTOU và working directory phù hợp mô hình không?
9. Environment/`PATH`/binary và file cấu hình có nằm dưới quyền kiểm soát của server không?
10. Child process có chạy bằng **đặc quyền tối thiểu** và vùng cô lập phù hợp không?
11. Input, số đối số, output, CPU/memory, thời gian và concurrency có giới hạn không?
12. Exit code, stdout/stderr, lỗi và cleanup có được xử lý đúng không?
13. Có test metacharacter thành dữ liệu literal, option injection, đường dẫn ngoài quyền và Windows khi cần không?
14. Có kiểm tra các sink tiếp theo nếu output được dùng trong HTML, SQL, template hoặc LLM không?

**Một lời gọi có `shell=False` là tín hiệu tích cực nhưng chưa đủ để kết luận tính năng an toàn**, nếu chương trình đích vẫn nhận những flags nguy hiểm hoặc có quyền truy cập file ngoài phạm vi.

## 21. Ghi nhớ

**Argument list là kỹ thuật quan trọng để tách executable và các giá trị đối số khỏi cú pháp shell.** Ưu tiên lời gọi dạng `subprocess.run([binary, arg1, arg2], shell=False)`, `execFile`/`spawn` với `shell:false`, `ProcessBuilder`, `exec.CommandContext` hoặc `ProcessStartInfo.ArgumentList` thay vì ghép chuỗi lệnh từ request rồi chạy qua shell.

Tuy nhiên, **argument list không tự chặn option injection, path traversal, truy cập vượt quyền, chương trình con tự parse script/regex/URL, hay việc tiêu thụ tài nguyên quá mức**. Phải giữ executable/flags do server sở hữu, validate dữ liệu theo ý nghĩa chương trình đích, áp dụng option terminator khi thực sự được hỗ trợ, kiểm tra authorization và chạy với quyền tối thiểu.

Khi review, hãy hỏi: **“Input từ bên ngoài đang được truyền như một đối số dữ liệu với ý nghĩa được giới hạn, hay có một lớp shell/chương trình con nào vẫn có thể diễn giải nó thành lệnh, option hoặc thao tác ngoài ý định?”**

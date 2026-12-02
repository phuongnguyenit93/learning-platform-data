# OS command injection là gì? Cơ chế, tác động và phòng vệ theo ngữ cảnh

## 1. Khái niệm và nguyên nhân gốc

**OS command injection** (chèn lệnh hệ điều hành) là lỗ hổng xảy ra khi **dữ liệu không tin cậy** được ghép hoặc diễn giải như **cú pháp của một lệnh hệ điều hành**. Thay vì chỉ là tên file, địa chỉ, tham số tìm kiếm hoặc một đoạn văn bản, dữ liệu có thể ảnh hưởng đến chương trình được thực thi, số lượng lệnh, luồng điều khiển, đường dẫn hay hành động mà tiến trình thực hiện.

Ví dụ một dịch vụ nhận tên máy chủ để kiểm tra tình trạng kết nối. Nếu ứng dụng nối giá trị này vào chuỗi lệnh rồi chuyển cho shell, ký tự đặc biệt trong giá trị có thể được shell hiểu là **dấu phân tách lệnh, toán tử hoặc cú pháp thay thế lệnh**. Việc cho người dùng nhập tên host là chức năng hợp lệ; việc cho đầu vào quyết định cấu trúc lệnh là lỗi thiết kế.

Trong hệ thống phòng chống injection, nguyên lý tương tự SQL injection, LDAP injection, template injection và prompt injection: **ranh giới giữa dữ liệu và chỉ thị bị phá vỡ**. Nhưng mỗi loại sử dụng một bộ thông dịch khác nhau. Với OS command injection, điểm thực thi thường là shell như `/bin/sh`, `bash`, `cmd.exe`, `PowerShell` hoặc một API hệ điều hành chạy process.

### Ba ý cần phân biệt

1. **Đầu vào nguy hiểm không tự động là lỗ hổng.** Một tên file chứa dấu chấm phẩy có thể hoàn toàn hợp lệ; nó chỉ trở thành rủi ro injection khi được đưa vào ngữ cảnh diễn giải dấu đó như lệnh.
2. **Không cần có shell mới có mọi loại rủi ro khi chạy chương trình.** Truyền đối số riêng cho process thường ngăn *shell command injection*, nhưng một chương trình đích vẫn có thể hiểu giá trị như *option*, *subcommand*, tên file nhạy cảm hoặc ngôn ngữ riêng của nó.
3. **Least privilege giới hạn hậu quả, không sửa injection tại gốc.** Một process ít quyền vẫn có thể đọc/sửa dữ liệu trong phạm vi của nó, dùng tài nguyên CPU hoặc gửi request tới những đích mạng mà nó được phép.

### Mục tiêu học tập

Sau bài này, người học cần có thể:

- Giải thích OS command injection khác với việc gọi một chương trình hợp lệ bằng đối số dữ liệu.
- Nhận diện ranh giới từ HTTP/queue/file/database đến shell, process launcher và chương trình con.
- Hiểu rủi ro từ dấu phân cách shell, quoting, command substitution, option injection và cấu hình môi trường.
- Ưu tiên API thư viện; khi bắt buộc chạy process, dùng executable cố định và các đối số tách biệt.
- Thiết kế validation, authorization, sandbox, giới hạn tài nguyên và kiểm thử tương ứng.

## 2. Trust boundary: dữ liệu được biến thành lệnh như thế nào?

Một request đi qua nhiều lớp có thể trông như sau:

```mermaid
flowchart TD
    A["User / webhook / queue / file"] --> B["Parse + validate input"]
    B --> C["Business handler"]
    C --> D{"Thao tác với hệ điều hành?"}
    D -->|"Dùng API thư viện"| E["Thao tác có cấu trúc"]
    D -->|"Ghép chuỗi rồi gọi shell"| F["Shell diễn giải cả lệnh và input"]
    D -->|"Executable cố định + argv"| G["OS tạo process với đối số riêng"]
    F --> H["Nguy cơ dữ liệu trở thành cú pháp shell"]
    G --> I["Vẫn cần kiểm tra option, path và quyền"]
```

Input không chỉ đến trực tiếp từ query parameter. Nó có thể đi theo đường dài:

- Tên ảnh do người dùng tải lên, được lưu trong database rồi batch worker đem đi xử lý.
- Địa chỉ URL, email, tên thư mục hoặc tham số export đọc từ message queue.
- Tên repository, tên nhánh Git, commit message hoặc nhãn CI/CD.
- File cấu hình, metadata từ API đối tác hoặc phần văn bản do LLM đề xuất.
- Tên object trong cloud storage, tên file đính kèm, đường dẫn được lấy từ archive.

Dù đầu vào đã đi qua database hoặc queue, **nguồn gốc ban đầu vẫn có thể không tin cậy**. Việc một chuỗi “đến từ hệ thống nội bộ” không khiến nó được phép trở thành shell syntax.

### Vị trí thường gặp của sink

| Ngôn ngữ / môi trường | Cách gọi cần chú ý | Điều cần kiểm tra |
| --- | --- | --- |
| Node.js | `child_process.exec`, `spawn` với `shell: true` | Có đưa string không tin cậy vào shell không? |
| Python | `os.system`, `subprocess.run(..., shell=True)` | Có ghép input vào command string không? |
| Java | `Runtime.exec`, `ProcessBuilder` | Có chạy shell tường minh? Có tách argument đúng không? |
| PHP | `system`, `exec`, `shell_exec`, backticks | Có diễn giải input như lệnh không? |
| Ruby | `system`, `exec`, `Open3` | Overload nào dùng shell, argv nào do user kiểm soát? |
| Go | `os/exec`, lời gọi `sh -c` | Có dùng shell trung gian hoặc option động không? |
| Bash / CI scripts | `eval`, `sh -c`, nội suy biến vào source | Có chuyển biến thành chương trình shell không? |
| Container / job runner | `command`, `args`, entrypoint | Client có được tự quyết định executable, image, flags hoặc mount không? |

Tên API không đủ để kết luận. Một số API khởi chạy process trực tiếp, một số gọi shell, và hành vi có thể phụ thuộc platform/overload/configuration. **Cần xem các tham số thực tế và đường đi dữ liệu**.

## 3. Ví dụ điển hình: ghép input vào lệnh ping

Một API dùng hostname từ query parameter để kiểm tra connectivity:

```js
import { exec } from "node:child_process";

// KHÔNG AN TOÀN: hostname từ request tham gia shell source.
function checkHost(untrustedHostname) {
  exec("ping -c 1 " + untrustedHostname, (error, stdout) => {
    // ...
  });
}
```

Trong môi trường Unix-like, chuỗi shell có các ký tự mang ý nghĩa điều khiển. Ví dụ biểu diễn đầu vào mang tính minh họa:

```text
example.org; echo INJECTED
```

Chuỗi lệnh được dựng sẽ tương đương:

```sh
ping -c 1 example.org; echo INJECTED
```

Ở đây `;` là dấu phân tách command trong nhiều shell POSIX. Shell có thể chạy `ping` rồi chạy tiếp `echo`: đầu vào không còn được xử lý đơn thuần như hostname. `echo INJECTED` là thao tác minh họa vô hại; cùng cơ chế có thể dẫn tới thao tác nghiêm trọng hơn nếu tiến trình có quyền và môi trường phù hợp.

**Vấn đề không nằm ở lệnh `ping` tự nó**, mà nằm ở cách dựng câu lệnh và để shell xử lý đầu vào không tin cậy. Việc thay `ping` bằng `convert`, `tar`, `git` hoặc một chương trình khác không giải quyết được điểm yếu nếu vẫn ghép chuỗi rồi gọi shell.

### Ví dụ sửa theo hướng thiết kế

Với nhu cầu thực sự là kiểm tra một host, tốt nhất có thể dùng API DNS/network chuyên dụng có kiểm soát về mục đích, địa chỉ đích và thời gian thực thi. Nếu **bắt buộc** dùng chương trình ngoài, hãy truyền executable và đối số riêng:

```js
import { execFile } from "node:child_process";

function pingHost(hostname, callback) {
  // Giả định hostname đã được validate theo business contract.
  execFile(
    "/usr/bin/ping",
    ["-c", "1", "--", hostname],
    { timeout: 3000, maxBuffer: 64 * 1024 },
    callback
  );
}
```

Ví dụ giả định một bản `ping` hỗ trợ `--` để kết thúc option; **không phải phiên bản `ping` trên mọi hệ điều hành đều hỗ trợ**, nên phải kiểm tra chương trình mục tiêu. Nếu không hỗ trợ, cần API hoặc kỹ thuật kiểm soát option tương ứng. Việc validate hostname cũng phải xét nguy cơ **SSRF-like network abuse**: một hostname hợp lệ về cú pháp vẫn có thể trỏ tới tài nguyên mạng nội bộ hoặc ngoài phạm vi được phép.

`execFile` không dùng shell mặc định trên những platform phù hợp, giúp ký tự `;`, `|` hoặc dấu cách trong một argument không tự thành shell token. Tuy vậy, executable còn có thể hiểu giá trị theo logic riêng của nó. Vì vậy API này **giảm một lớp rủi ro cụ thể**, không bảo đảm an toàn toàn diện.

## 4. Shell hiểu cú pháp khác với chương trình đích

Shell là một *command interpreter*: nó nhận **source text**, phân tách thành token và áp dụng các quy tắc như expansion, redirection, pipeline và conditional execution trước khi gọi chương trình.

Một số ký tự/cú pháp có vai trò đặc biệt trong những shell nhất định:

| Cú pháp minh họa | Ý nghĩa thường gặp ở shell POSIX | Vì sao liên quan injection |
| --- | --- | --- |
| `;` | Kết thúc một command để bắt đầu command khác | Có thể thêm hành động ngoài ý định |
| `&&` / `||` | Thực hiện command tiếp theo theo điều kiện thành công/thất bại | Có thể thay đổi luồng điều khiển |
| `|` | Dẫn output từ command này sang command khác | Có thể khiến dữ liệu được xử lý bởi chương trình khác |
| `>` / `<` | Redirect output/input | Có thể đọc/ghi file không mong muốn |
| `$(...)` | Command substitution | Có thể chạy command khi shell mở rộng biểu thức |
| Backticks | Một dạng command substitution trong nhiều shell POSIX | Đầu vào có thể tạo command chạy ngầm |
| Dấu nháy, backslash, khoảng trắng | Quy tắc quote/escape và phân tách token | Ghép chuỗi thủ công dễ sai ngữ cảnh |
| Newline | Có thể kết thúc command | Input nhiều dòng có thể thay đổi script |

**Cú pháp phụ thuộc shell.** `cmd.exe` trên Windows, PowerShell và shell POSIX không dùng cùng toàn bộ quy tắc escape, expansion và quote; ví dụ ký tự phần trăm, dấu mũ, chuỗi biến môi trường hoặc pipeline có ý nghĩa khác nhau. Không lấy bộ lọc dành cho Linux áp dụng trực tiếp cho Windows rồi tuyên bố an toàn.

Quy trình diễn giải có thể gồm nhiều lớp:

```text
HTTP query được URL-decode
   → Ứng dụng ghép command string
   → Shell parse quote, expansion, separator
   → Hệ điều hành tạo process
   → Chương trình đích tự parse argv/flags
   → Chương trình có thể mở file, gọi mạng hoặc chạy subprogram
```

Bởi vậy, **validate ở một lớp nhưng dùng dữ liệu ở lớp khác** là nguồn gốc nhiều lỗ hổng injection. Không dùng mẹo “encode các ký tự shell” như biện pháp tổng quát, vì các lớp decode, quoting và shell dialect có thể thay đổi ý nghĩa dữ liệu.

## 5. Command injection, argument injection và path traversal khác gì nhau?

Các lỗi có thể liên quan nhưng không đồng nhất:

| Loại rủi ro | Dữ liệu tác động vào đâu? | Ví dụ khái niệm | Phòng vệ cốt lõi |
| --- | --- | --- | --- |
| **Shell command injection** | Cú pháp do shell xử lý | Dữ liệu chứa `;`, pipeline hay substitution trong chuỗi shell | Tránh shell; dùng API có cấu trúc và argv riêng |
| **Argument/option injection** | Cách **chương trình đích** parse arguments | Tên file bắt đầu bằng `-` bị hiểu như một option | Dùng option allowlist, `--` nếu được hỗ trợ, kiểm tra tên và API chương trình |
| **Path traversal** | Đường dẫn file của chương trình hoặc filesystem | `../` thoát vùng lưu trữ | ID nội bộ, resolve path, kiểm tra root/symlink |
| **Executable selection abuse** | Chương trình được thực thi | User quyết định executable hoặc subcommand | Executable cố định/allowlist, không tin lệnh từ request |
| **Environment/PATH hijack** | Cách OS/tool chọn thư viện/chương trình hoặc hành vi | Process thừa hưởng `PATH` hoặc biến môi trường bị điều khiển | Absolute executable path, env cố định tối thiểu, cwd được kiểm soát |
| **SSRF qua công cụ ngoài** | Địa chỉ mạng mà chương trình con kết nối | URL hợp lệ nhưng trỏ vào dịch vụ nội bộ | Egress policy, URL/IP validation và quyền mạng |

Đặc biệt, **không dùng shell** chỉ loại bỏ việc **shell** diễn giải dữ liệu. Một lệnh như `tar`, `git` hoặc chương trình chuyển đổi ảnh vẫn có tập options riêng; nếu tham số do người dùng cung cấp được hiểu là flag, nó có thể thay đổi chức năng mà ứng dụng dự định. Một số chương trình chấp nhận `--` để đánh dấu kết thúc option; một số không. Cần nghiên cứu chính xác command đang gọi và giới hạn bộ tham số hợp lệ.

## 6. Tác động có thể xảy ra

Tùy quyền của tiến trình, shell và công cụ được gọi, injection có thể dẫn đến:

- **Rò rỉ dữ liệu:** đọc file cấu hình, secret, thông tin người dùng hoặc xuất dữ liệu qua kết nối mạng trong phạm vi tiến trình có thể truy cập.
- **Mất toàn vẹn:** sửa/xóa file, ghi dữ liệu sai, can thiệp tiến trình hoặc thay đổi kết quả batch job.
- **Gián đoạn dịch vụ:** tiêu thụ CPU/memory, tạo nhiều process, giữ lock, đọc file cực lớn hoặc chạy lệnh không kết thúc.
- **Di chuyển sang tài nguyên khác:** dùng credential/network permission của service để truy cập DB, object storage hoặc dịch vụ nội bộ.
- **Sai lệch nghiệp vụ:** thao tác backup/export/import được thực thi với tên file, flag hoặc đích không dự kiến.

**Không phải mọi trường hợp đều dẫn đến chiếm quyền máy chủ.** Hậu quả phụ thuộc vào quyền thực tế của process, giới hạn filesystem/network, khả năng gọi chương trình con và những lớp bảo vệ khác. Tuy nhiên, một process chỉ cần quyền trên **dữ liệu quan trọng của chính ứng dụng** đã có thể gây thiệt hại đáng kể.

## 7. Thứ tự ưu tiên phòng vệ: tránh shell là lựa chọn đầu tiên

Một hệ thống có nhiều lựa chọn khi cần thao tác với hệ điều hành. Thứ tự ưu tiên tham khảo:

1. **Không tạo process nếu đã có API thư viện phù hợp.** Dùng thư viện để đọc/ghi file, tính hash, xử lý ảnh, nén dữ liệu hoặc phân tích URL khi có thể. Điều này loại bỏ một lớp command parser không cần thiết.
2. **Nếu cần process, chọn executable do ứng dụng kiểm soát và truyền argument riêng.** Không biến input thành một command string cho shell.
3. **Giới hạn ý nghĩa của mỗi argument.** Validate kiểu, enum, kích thước, path và option; dùng `--` khi chương trình hỗ trợ, không cho user chọn flag nguy hiểm.
4. **Giới hạn năng lực của tiến trình con.** Service account ít quyền, filesystem/mount riêng, network egress có kiểm soát, secret tối thiểu, giới hạn CPU/memory/time.
5. **Kiểm thử cả hành vi của chương trình con.** Truyền argv riêng không chứng minh parser nội bộ của executable an toàn trước input tùy ý.

### Ví dụ: tính hash file không cần gọi shell

Thay vì lệnh shell `sha256sum <file>`, Python có thể dùng thư viện tiêu chuẩn:

```python
import hashlib
from pathlib import Path

def sha256_file(file_path: Path) -> str:
    """file_path phải là path được backend xác thực và quản lý."""
    digest = hashlib.sha256()
    with file_path.open("rb") as stream:
        for block in iter(lambda: stream.read(64 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
```

Đoạn này **không có shell command injection**, vì không gửi source lệnh tới shell. Tuy vậy, `file_path` vẫn cần được phép truy cập và không được dẫn ra khỏi vùng lưu trữ (path traversal, symlink, race condition). Việc đổi sang API thư viện **di chuyển rủi ro còn lại sang đúng ngữ cảnh** thay vì xóa mọi yêu cầu bảo vệ.

Ví dụ tương tự:

| Nhu cầu | Cách làm thường không cần shell |
| --- | --- |
| Sao chép hoặc đổi tên file | Filesystem API của ngôn ngữ |
| Tính hash | Thư viện crypto/hashing |
| Tạo archive | Thư viện archive đáng tin; kiểm soát extraction paths và quota |
| Tra cứu DNS | DNS resolver API, kết hợp allowlist mục tiêu |
| Gửi HTTP request | HTTP client thư viện với chính sách URL/redirect/egress |
| Xử lý JSON/XML | Parser chuẩn với cấu hình an toàn |
| Xử lý ảnh | Thư viện chuyên dụng hoặc service sandbox; validate content |

Không nên chuyển từ gọi shell sang dùng thư viện tự động “chạy lệnh hộ” nếu thư viện đó vẫn thực thi chương trình ngoài bằng input không kiểm soát. Khi đánh giá dependencies, cần hiểu chúng có tạo subprocess hoặc biên dịch câu lệnh từ dữ liệu không.

## 8. Khi bắt buộc chạy process: cách tổ chức argv trong nhiều ngôn ngữ

### 8.1. Node.js: exec và execFile/spawn không giống nhau

```js
import { exec, execFile, spawn } from "node:child_process";

// KHÔNG AN TOÀN khi input chưa tin cậy trở thành shell source.
exec("file --mime-type " + untrustedFilePath, () => {});

// Giả định authorizedPath do backend xác định, không lấy raw từ client.
// Với bản 'file' hỗ trợ '--', option và pathname được phân tách rõ.
execFile(
  "/usr/bin/file",
  ["--mime-type", "--", authorizedPath],
  {
    shell: false,
    timeout: 3000,
    maxBuffer: 64 * 1024
  },
  (error, stdout, stderr) => {
    if (error) {
      // Ghi loại lỗi được chuẩn hóa; không đưa stderr thô ra client.
      return;
    }
    // stdout còn phải được kiểm tra kiểu/kích thước trước khi sử dụng.
  }
);

// spawn cũng nhận executable và mảng đối số.
const child = spawn(
  "/usr/bin/file",
  ["--mime-type", "--", authorizedPath],
  { shell: false, stdio: ["ignore", "pipe", "pipe"] }
);
```

Trong ví dụ `spawn`, ứng dụng thực tế phải **đọc/giới hạn cả stdout và stderr**, xử lý `error`, `close`, timeout và hủy tiến trình. Nếu không tiêu thụ pipe, process con có thể bị block khi buffer đầy. Cần đặt deadline và giới hạn output; không coi `maxBuffer` là quota chung cho mọi process hoặc cho `spawn`.

**Lưu ý Windows:** Đường dẫn executable, việc gọi `.bat`/`.cmd`, cách truyền command-line cho Win32 và shell behavior khác Unix. Không giả định một lệnh tạo trên Linux sẽ hoạt động/được quote giống trên Windows; dùng API và lựa chọn executable phù hợp platform, tránh chạy script shell thông qua request.

### 8.2. Python: dùng list args với subprocess, không dùng shell=True

```python
import subprocess
from pathlib import Path

def inspect_file(authorized_path: Path) -> None:
    # authorized_path do server tạo hoặc đã kiểm tra quyền/đường dẫn.
    subprocess.run(
        ["/usr/bin/file", "--mime-type", "--", str(authorized_path)],
        shell=False,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=3,
    )
```

`subprocess.run` với **list argument** và `shell=False` không cho shell POSIX tự diễn giải `;`, `|` hay `$(...)` trong một phần tử của list. Đó là biện pháp ngăn shell command injection ở tầng process launcher. Ví dụ trên giả định chương trình `file` tồn tại ở đường dẫn cố định và hỗ trợ `--`; cần kiểm tra bản cài đặt thực.

`check=True` khiến exit code không thành công tạo exception; tầng gọi phải chuyển thành lỗi phù hợp, không trả nguyên thông tin command line hay file path nội bộ ra người dùng. Ví dụ không đọc MIME output mà chỉ minh họa cách chạy một process với argument tách biệt. Khi nghiệp vụ cần **thu thập stdout/stderr**, phải triển khai thu thập có **giới hạn trong lúc đọc**; kiểm tra độ dài *sau khi* `capture_output=True` đã thu toàn bộ kết quả không thật sự giới hạn bộ nhớ. Timeout cần được tính cùng deadline/request quota, và path/permissions phải được kiểm tra **trước** khi chạy.

### 8.3. Java: ProcessBuilder có cấu trúc

```java
import java.io.IOException;
import java.util.List;
import java.util.concurrent.TimeUnit;

// authorizedPath do backend kiểm soát; chương trình mục tiêu hỗ trợ '--'.
ProcessBuilder builder = new ProcessBuilder(
    List.of("/usr/bin/file", "--mime-type", "--", authorizedPath)
);
// Ví dụ chỉ kiểm tra exit status, không thu thập output.
builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
builder.redirectError(ProcessBuilder.Redirect.DISCARD);
Process process = builder.start();

try {
    boolean finished = process.waitFor(3, TimeUnit.SECONDS);
    if (!finished) {
        process.destroyForcibly();
        throw new IOException("PROCESS_TIMEOUT");
    }
    if (process.exitValue() != 0) {
        throw new IOException("PROCESS_FAILED");
    }
} finally {
    process.destroy();
}
```

Đây là đoạn **minh họa ý tưởng argv**, chưa phải utility xử lý process hoàn chỉnh. Ví dụ bỏ stdout/stderr để tránh buffer pipe. Nếu ứng dụng cần output, phải đọc stream **trong khi process chạy**, có giới hạn bytes, tránh chỉ chờ `waitFor` rồi mới đọc; nếu không, pipe buffer có thể gây deadlock và timeout giả. Một thư viện quản lý process tin cậy có thể giúp tổ chức timeout, output capture và hủy process tree.

Ở Java, `Runtime.exec(String)` không tự động có nghĩa “thực hiện một shell script POSIX”, nhưng dạng chuỗi có thể bị token hóa theo cách khó kiểm soát. Nếu dùng `ProcessBuilder("sh", "-c", commandString)` hoặc `cmd.exe /c`, bạn đã **chủ động mở lại shell parser**. Ưu tiên mảng argument và executable cố định.

### Bài học rút ra từ ba ngôn ngữ

Một quy tắc có thể kiểm tra khi code review:

> Không truyền câu lệnh được **dựng từ input bên ngoài** cho command interpreter; hãy truyền giá trị như một argument vào **thao tác cố định** do ứng dụng chọn.

Điều kiện “thao tác cố định” rất quan trọng. Truyền `["/usr/bin/...", arg]` là có cấu trúc, nhưng nếu phần executable hoặc argument chứa **tên lệnh con** có thể do người dùng điều khiển, ứng dụng vẫn cần kiểm tra tính hợp lệ và quyền.

## 9. Argument injection: không có shell vẫn cần hiểu ngôn ngữ của tool

Xét một CLI nhận options qua ký tự `-`. Nếu một API mong đợi filename nhưng cho phép filename bắt đầu bằng `-`, tool có thể hiểu nó là option. Ví dụ tưởng tượng chương trình đích chấp nhận `--output` để chỉ định nơi ghi; một giá trị không tin cậy bị đọc như option có thể làm thay đổi nơi tạo kết quả.

Trong trường hợp này, **shell không cần xuất hiện**. Chương trình đích là parser thứ hai, và dữ liệu đang được đưa vào vùng có ý nghĩa điều khiển của nó.

Các biện pháp:

1. **Ưu tiên API thư viện** để thể hiện thao tác bằng kiểu dữ liệu rõ ràng, không cần option parser.
2. **Executable và các flag phải cố định** hoặc chọn từ allowlist có chủ đích.
3. **Dùng `--` khi chương trình hỗ trợ** để kết thúc danh sách options trước pathname; kiểm tra chính xác phiên bản CLI.
4. **Dùng path tuyệt đối hoặc path được server tạo** khi tool cần filename; validate root, symlink và quyền truy cập.
5. **Không truyền input như subcommand, expression hoặc script** nếu chỉ cần giá trị dữ liệu.
6. **Giới hạn số lượng và kích thước đối số**, runtime và output; một flag hợp lệ vẫn có thể kích hoạt công việc quá nặng.

Một số chương trình có **mini-language** ngay trong argument: ví dụ search regex, expression của công cụ ảnh, lệnh điều khiển của tool version control hoặc file format interpreter. Mảng argv ngăn shell splitting nhưng **không biến regex, biểu thức truy vấn hoặc template thành văn bản literal**. Nếu chức năng yêu cầu literal search, dùng chế độ literal của tool hoặc API tìm kiếm dữ liệu; nếu cho phép expression, cần contract/allowlist/quota tương ứng.

### Không coi sanitize chuỗi là câu trả lời duy nhất

Ví dụ một regex xóa dấu chấm phẩy có thể bỏ sót cách shell diễn giải newline, substitution, quote, escape, environment hoặc những cú pháp khác. Nếu tiếp tục gọi `sh -c` với input đã “lọc”, ứng dụng vẫn đang giữ **cơ chế diễn giải sai ranh giới**.

Validation theo allowlist có ích cho tên host, ID file, enum action hoặc option, nhưng cần **kết hợp** thay đổi cách gọi process. Với nội dung text tự do, cấm tất cả ký tự giống shell syntax thường phá nghiệp vụ mà không bảo đảm an toàn khi sau này dữ liệu được dùng ở context khác.

## 10. File path, working directory, environment và executable lookup

Ngay cả với executable và argv cố định, hành vi của process có thể bị chi phối bởi **đường dẫn, thư mục làm việc và biến môi trường**:

| Bề mặt | Ví dụ rủi ro | Thiết kế phù hợp |
| --- | --- | --- |
| Executable lookup | `PATH` bị thay khiến ứng dụng chạy binary giả | Dùng đường dẫn tuyệt đối tới binary đã kiểm soát; bảo vệ quyền file |
| Working directory | Path tương đối trỏ tới vị trí khác dự tính | Chọn `cwd` cố định đáng tin; hạn chế path tương đối |
| Environment variables | Config của tool, biến ảnh hưởng tới loader/plugin hoặc HTTP proxy | Env được tạo từ allowlist tối thiểu; không kế thừa secret không cần |
| Input file | Path traversal, symlink, file ngoài workspace | Server-generated ID, giới hạn root và kiểm tra file thực sự |
| Output file | Ghi đè file nhạy cảm hoặc tạo artifact sai vị trí | Output directory riêng, tên ngẫu nhiên, quyền/atomic creation |
| Temporary directory | Race condition, symlink, filename dự đoán được | API tạo temp file an toàn và permission phù hợp |
| Network | CLI fetch URL nội bộ hoặc ngoài chính sách | URL/host/IP policy, DNS/redirect checks và egress network controls |

Chẳng hạn worker xử lý archive nhận tên file từ bên ngoài. Tên file có thể không chứa dấu chấm phẩy nên **không gây shell injection**, nhưng archive vẫn có thể chứa `../`, symlink hoặc file quá lớn và phá vùng lưu trữ. Đây là các rủi ro khác cần xử lý tại **file/archive parser và filesystem**; không gom tất cả thành “OS command injection” rồi cố chặn bằng một regex.

Khi cần phát lệnh phức tạp qua tool ngoài, một thiết kế ít rủi ro thường là: upload file vào vùng cách ly, gắn ID nội bộ, chuẩn hóa metadata, chọn executable/flags cố định, chỉ mount vùng cần đọc/ghi, giới hạn network, thời gian và output, rồi kiểm tra artifact trả về trước khi đưa vào ứng dụng.

## 11. Defense in depth: phân quyền tối thiểu và giới hạn tác động

Phòng chống injection ưu tiên **không cho dữ liệu trở thành câu lệnh**. Nhưng một chương trình xử lý file, một dependency hoặc một nhánh gọi process vẫn có thể có lỗi. Cần thiết kế lớp giảm thiệt hại:

| Lớp | Biện pháp | Ý nghĩa khi một command bị lạm dụng |
| --- | --- | --- |
| Identity của process | Chạy service account riêng, không root/administrator, không `sudo` | Không tự có quyền toàn bộ máy chủ |
| Filesystem | Read-only code/config, chỉ write vùng output cần thiết, tránh mount nhạy cảm | Hạn chế khả năng ghi đè và đọc file khác |
| Container/sandbox | Không privileged, capabilities tối thiểu, namespace, seccomp/AppArmor/SELinux tùy platform | Giảm phạm vi thao tác với host/kernel |
| Secret | Chỉ cấp credential cần dùng, scope hẹp, vòng đời phù hợp | Giảm số secret có thể bị đọc |
| Network | Egress allowlist, chặn mạng nội bộ/metadata service khi không cần | Hạn chế kết nối ngoài chức năng |
| Resource quotas | Timeout, CPU/memory, số process, output bytes, disk quota | Hạn chế DoS và task chạy không kết thúc |
| Application authorization | Principal, tenant, action, file ID được phép | Không dùng quyền của worker thay quyền của người gọi |
| Observability | Log/audit có kiểm soát, mã lỗi ổn định, cảnh báo bất thường | Phát hiện sớm và điều tra sự cố |

**Không đánh đồng một container với sandbox hoàn chỉnh.** Container vẫn có kernel dùng chung, mount, network và credential; nếu chạy privileged hoặc mount Docker socket/host filesystem, phạm vi quyền có thể rất rộng. Quyền thực tế phải được kiểm tra ở runtime.

### Kiểm soát quyền người dùng và quyền của worker

Một worker có quyền đọc file trong `/srv/app/jobs` không có nghĩa mọi user được phép yêu cầu nó đọc mọi file trong thư mục. Nếu API nhận `jobId`, phải kiểm tra job thuộc tenant, người gọi được phép thao tác và trạng thái nghiệp vụ cho phép. Sau đó worker tạo path từ **ID đã kiểm soát**. Nếu user được truyền `path` tùy ý, ứng dụng dễ mắc lỗi path traversal hoặc confused deputy ngay cả khi không có shell command injection.

Tương tự, nếu chương trình con gọi network, cần kiểm tra đích do user chọn. Một URL hợp lệ có thể dẫn tới địa chỉ nội bộ sau DNS resolve hoặc redirect; đây là nguy cơ **SSRF qua subprocess**, và egress policy là lớp bảo vệ bổ sung.

### Không mở fallback quyền cao khi gặp lỗi

Một cách xử lý nguy hiểm là: nếu process chạy bằng role thường trả lỗi permission denied, ứng dụng tự retry bằng `sudo` hoặc credential admin. Điều này biến mọi lỗi input/permission thành đường leo thang quyền. Hãy coi permission error là dấu hiệu phải xem lại **phân quyền theo nghiệp vụ** hoặc cấu hình triển khai; không tự động cấp thêm quyền cho request.

## 12. Validation và escaping: có vai trò nhưng không thay đổi ranh giới thực thi

### Validate theo loại dữ liệu

| Dữ liệu đầu vào | Contract nên xác định | Điểm thực thi cần bảo vệ |
| --- | --- | --- |
| Hostname | FQDN/IP hợp lệ, độ dài và đích được phép | DNS/network client, egress; không ghép vào shell |
| Job ID | UUID hoặc ID do server cấp, quyền đối tượng | Lookup metadata và file từ server |
| Tên file | Kiểu, độ dài, prefix/root, path resolution | Filesystem API/argv; tránh option và symlink |
| Action | Enum các chức năng được phép | Chọn branch/CLI flags cố định |
| Tham số encode ảnh | Width/height/format thuộc range/enum | Thư viện xử lý ảnh hoặc executable với flags cố định |
| Văn bản tự do | String, encoding, độ dài; có thể chứa dấu shell | Truyền làm dữ liệu, không biến thành shell source |
| URL cần fetch | Scheme, host, IP, redirects, port, quota | HTTP library, policy mạng và quyền |

Một số trường không nên cho giá trị bắt đầu bằng `-` nếu nó được đưa vào vị trí tên file của CLI và tool không hỗ trợ `--`. Tuy nhiên chỉ cấm `-` có thể vẫn không đủ nếu tool có nhiều cú pháp, prefix hoặc file format đặc biệt. Phải kiểm tra **parser thực tế của tool**.

### Escaping chỉ là phương án hẹp khi không thể tránh shell

Một hệ thống legacy đôi khi buộc phải gọi shell vì nhiệm vụ là thực thi một đoạn script cố định. Khi đó:

1. Giữ **script/source shell do ứng dụng sở hữu** và không cho request cung cấp shell fragment.
2. Truyền dữ liệu qua argv, stdin hoặc file có kiểm soát thay vì nội suy thẳng vào script.
3. Nếu cần quote vì hạn chế kỹ thuật, dùng thư viện **quote dành riêng cho shell và platform chính xác**, kiểm thử các trường hợp Unicode, newline, empty string và metacharacters; không tự tạo hàm “escape mọi shell”.
4. Không dùng `eval` hoặc mở thêm một vòng `sh -c` bên trong script.
5. Giữ privilege thấp, cô lập process và có kế hoạch loại bỏ thiết kế legacy khi phù hợp.

**Ví dụ thiết kế ít rủi ro hơn:** Thay vì dựng một chuỗi `sh -c "tool --file <input>"`, gọi một **script cố định** bằng mảng argv và để script kiểm tra `"$1"` theo ngữ nghĩa của chính script. Mặc dù shell vẫn chạy bên trong script, phần script do ứng dụng sở hữu; dữ liệu không được sử dụng để tạo source shell mới. Script phải dùng quote biến đúng context và tránh các lệnh như `eval`.

Không có “sanitize một lần” áp dụng mọi trường hợp. Shell quoting, SQL parameterization, HTML output encoding, LDAP filter escaping, XPath expression handling và prompt-injection defenses giải quyết những **ngữ cảnh khác nhau**. Một giá trị đã HTML-escape không tự an toàn khi ghép vào shell.

## 13. OS command injection bậc hai và giao diện với các hệ thống khác

### Second-order command injection

Một dữ liệu nguy hiểm có thể được lưu an toàn trước khi thực thi:

```text
User gửi tên file/nhãn công việc
  → API lưu vào database bằng parameterized query
  → Worker đọc lại sau vài phút
  → Worker nối giá trị vào shell command
  → Shell diễn giải như một phần câu lệnh
```

Prepared statement ở bước ghi database chỉ bảo vệ **SQL tại thời điểm ghi**, không bảo vệ shell ở bước worker sử dụng. Điều này được gọi là **second-order injection** khi payload chỉ gây hại ở giai đoạn sau. Các nguồn như tên tệp đã upload, nhãn job, commit message hoặc cấu hình từng được ghi từ request vẫn phải được xem là dữ liệu không tin cậy tại thời điểm tạo process.

### Ranh giới với AI agent và automation

Một hệ thống dùng LLM có thể nhờ model đề xuất lệnh xử lý tác vụ. Nếu backend nhận văn bản do model sinh rồi đưa thẳng vào shell, hệ thống đã trao quyền **điều khiển command** cho nội dung có thể bị ảnh hưởng bởi prompt injection trong email, trang web hoặc log.

Thiết kế an toàn hơn là:

- AI chỉ trả **ý định nghiệp vụ đã định kiểu**, ví dụ `{"task":"convert_image","format":"png","fileId":"..."}`.
- Backend kiểm tra schema/enum, principal, quyền file và hạn mức.
- Backend chọn executable/flags cố định hoặc thư viện; không lấy `command` nguyên văn từ AI.
- Các hành động nhạy cảm có xác thực bổ sung/phê duyệt khi cần.
- Tool/backend không mở shell rộng chỉ vì model nói rằng lệnh đã được cho phép.

Điều này phân tách hai vấn đề: prompt injection có thể khiến AI **đề xuất** hành động sai, còn backend least privilege/structured API giữ việc **thực thi** trong chính sách.

### Những ngữ cảnh dễ bị hiểu nhầm

Một webhook chứa field `script` có thể là văn bản để lưu, hoặc một script được chạy theo chức năng sản phẩm. Nếu chức năng cho phép khách hàng chạy code, đó là một **nền tảng thực thi code không tin cậy** cần sandbox, quota, isolation và chính sách quyền được thiết kế chuyên biệt; không nên giải quyết bằng cách “loại vài ký tự” rồi cho thực thi trong môi trường ứng dụng.

Với CI/CD, tên branch và tên file trong pull request cũng do người đóng góp kiểm soát. Nếu pipeline ghép chúng vào dòng shell, command injection có thể xảy ra dù không tồn tại endpoint HTTP. Không truyền secret production cho job chạy nội dung không tin cậy hoặc pull request từ nguồn chưa được duyệt.

## 14. Nhận diện và kiểm thử OS command injection

### Đọc code để tìm sink, không chỉ tìm payload

Một quy trình review hiệu quả:

1. Xác định mọi nơi có thể tạo subprocess: process launcher, helper gọi CLI, shell script, image converter, archive tool, job runner và thư viện có shell option.
2. Truy ngược từng argument, executable, `cwd`, env và file path về nguồn dữ liệu; ghi rõ đâu là dữ liệu không tin cậy.
3. Kiểm tra có shell interpreter tường minh hoặc implicit hay không; tìm `sh -c`, `cmd /c`, `powershell -Command`, `shell=True`, `shell: true`, `eval`.
4. Kiểm tra các mảnh của câu lệnh có được ghép từ request/DB/queue không; xem quoting theo dialect.
5. Nếu không dùng shell, kiểm tra **option parser** của chương trình và nguồn chọn executable, subcommand, flag, path.
6. Kiểm tra privilege, network, secret, quota, timeout, output và các đường fallback/retry.
7. Chạy test tích hợp trên môi trường cô lập và kiểm tra hành động thực tế, không chỉ HTTP status.

### Ma trận test mẫu

| Trường hợp | Mục đích | Kỳ vọng khi thiết kế đúng |
| --- | --- | --- |
| Hostname bình thường | Đường nghiệp vụ hợp lệ | Gọi đúng thao tác được phép, trong timeout |
| Giá trị chứa `;` hoặc newline | Tìm shell tokenization | Chỉ là một giá trị; không tạo command thứ hai |
| Giá trị chứa `&&`, `|`, `$(...)` | Tìm command control/substitution | Không bị shell diễn giải; input được reject nếu ngoài contract |
| Filename có khoảng trắng và dấu nháy | Phát hiện lỗi ghép/quote | Được truyền nguyên trong một argument nếu hợp lệ |
| Filename bắt đầu bằng `-` | Tìm option injection | Không thành option; dùng `--` nếu tool hỗ trợ hoặc từ chối |
| Filename `../...` | Path traversal | Không thoát vùng lưu trữ được cấp quyền |
| Exe/subcommand từ request | Chọn chương trình trái phép | Không có generic command endpoint; chỉ enum được phép |
| Input dài, Unicode, NUL | Kiểm tra type/size và framing | Validate và xử lý lỗi ổn định; không crash/treo process |
| URL trỏ vào mạng nội bộ | SSRF qua công cụ ngoài | Bị egress/network policy và kiểm tra URL chặn |
| Process chạy quá thời gian | DoS | Bị dừng theo timeout và thu hồi resource |
| Output quá lớn | Cạn memory/log | Được giới hạn hoặc dừng an toàn |
| Thiếu quyền filesystem | Kiểm tra least privilege | Không retry bằng role admin; báo lỗi phù hợp |
| Lỗi exit code hoặc stderr | Kiểm tra error handling | Không trả raw stderr/path/secret ra client |
| Dữ liệu từ DB/queue có chuỗi shell | Second-order injection | Không được nội suy thành command string |
| AI tạo đề xuất lệnh ngoài enum | Giới hạn tool | Backend từ chối, không mở shell tùy ý |

### Ví dụ kiểm thử hành vi với một process mock

Để thử API mà không cần thực thi chương trình ngoài, có thể inject một **process runner** giả lập và xác nhận danh sách argument được truyền:

```ts
type Runner = (
  executable: string,
  args: string[]
) => Promise<void>;

async function inspectAuthorizedFile(
  filePathFromServer: string,
  runner: Runner
) {
  // Giả định filePathFromServer đã được authorize và resolve.
  await runner("/usr/bin/file", [
    "--mime-type",
    "--",
    filePathFromServer
  ]);
}

const calls: Array<{exe: string; args: string[]}> = [];
const fakeRunner: Runner = async (exe, args) => {
  calls.push({ exe, args });
};

await inspectAuthorizedFile(
  "/srv/app/uploads/file with ; spaces.txt",
  fakeRunner
);

if (calls.length !== 1 ||
    calls[0].exe !== "/usr/bin/file" ||
    calls[0].args.length !== 3 ||
    calls[0].args[2] !== "/srv/app/uploads/file with ; spaces.txt") {
  throw new Error("UNEXPECTED_COMMAND_SHAPE");
}
```

Test này giúp xác nhận input không bị tự động tách thành nhiều argument **ở tầng ứng dụng**. Nó **chưa chứng minh** executable thực tế không hiểu option nguy hiểm, sandbox hoạt động, hay process runner production không dùng shell. Cần kết hợp integration test trên hệ điều hành và phiên bản tool được triển khai.

### Kiểm thử an toàn và giới hạn phạm vi

Hãy dùng **môi trường thử nghiệm được phép**, dữ liệu giả, account ít quyền và tool vô hại để kiểm tra xem một chuỗi có thể đổi cấu trúc command hay không. Không chạy payload phá hủy, xóa dữ liệu hoặc đọc secret thật. Với môi trường nhiều tenant, test phải xác nhận không có file ngoài phạm vi bị đọc/ghi và không có truy cập mạng tới đích trái policy.

Đừng khẳng định an toàn chỉ vì một chuỗi như `; echo TEST` không thực thi: có thể chương trình chạy trên Windows, không dùng shell đó, hoặc input đi vào option/parser khác. Kết luận cần dựa vào **cấu trúc thực thi**, quyền thực tế và test tích hợp theo môi trường mục tiêu.

## 15. Lỗi và quan sát vận hành an toàn

Một process có thể thất bại vì input không hợp lệ, tài nguyên chưa tồn tại, permission denied, timeout, exit code khác 0 hoặc bị hệ điều hành dừng. Cách phản hồi cần phân biệt:

| Tình huống | Hành vi gợi ý |
| --- | --- |
| Input sai contract | Trả lỗi validation; không khởi chạy process |
| Caller không có quyền trên file/job | Từ chối authorization trước process |
| Executable không tồn tại hoặc lỗi cấu hình | Báo lỗi hệ thống, không thử chạy shell fallback |
| Exit code khác 0 | Ghi loại lỗi và operation; không trả nguyên command/stdout/stderr |
| Timeout, output quá lớn | Dừng process và tài nguyên liên quan; trả lỗi có kiểm soát |
| Process bị từ chối quyền | Fail closed; không nâng quyền ngầm |
| Network bị chặn theo policy | Không retry qua proxy hoặc endpoint ít kiểm soát hơn |

Trong log có thể ghi **operation ID, executable thuộc allowlist, kết quả exit code, thời lượng, timeout và correlation ID**. Không ghi raw command chứa token, mật khẩu, đường dẫn nhạy cảm hoặc toàn bộ stdout/stderr của chương trình không đáng tin vào log phổ thông. Nếu phải ghi một phần dữ liệu từ user, cần giới hạn độ dài và xử lý ký tự xuống dòng để tránh log forging.

Giám sát số lần process timeout, số lần input bị reject, quyền filesystem/network bị từ chối và mức dùng CPU/memory có thể giúp phát hiện abuse. Tuy nhiên sự gia tăng lỗi không tự chứng minh có command injection; cần kết hợp code review và telemetry của từng bước.

## 16. Checklist và bài tập tự đánh giá

### Checklist code review

1. Có chỗ nào gọi shell/process, trực tiếp hoặc qua helper/dependency, từ dữ liệu HTTP, queue, DB, file hoặc AI không?
2. Có thể thay CLI bằng API thư viện phù hợp không?
3. Nếu bắt buộc chạy process, executable có cố định và các đối số có được truyền riêng thay vì ghép source shell không?
4. Có `shell: true`, `shell=True`, `sh -c`, `cmd /c`, `eval` hoặc biến shell script từ input không?
5. Các argument có thể trở thành flag, subcommand, expression hoặc path nguy hiểm của tool không?
6. Dữ liệu hostname, URL, filename, job ID, action, range và enum có được validate theo contract không?
7. Có kiểm tra tài nguyên/tenant và **quyền nghiệp vụ** trước khi tạo process không?
8. `cwd`, `PATH`, executable, environment, temporary files và secrets có nguồn đáng tin, ít quyền không?
9. Có giới hạn network egress, filesystem, capabilities, CPU/memory, số process, timeout và output bytes không?
10. Lỗi process có bị chuyển thành shell fallback hoặc retry bằng quyền cao hơn không?
11. Dữ liệu từng được lưu trong DB/queue có được coi là không tin cậy tại thời điểm sử dụng không?
12. Các test có chứng minh input không đổi cấu trúc command, không truy cập file/network trái quyền và không tạo side effect không?
13. Khi đưa output của process vào HTML, database, template hoặc LLM, có tiếp tục áp dụng phòng vệ theo ngữ cảnh không?

### Tình huống 1 — Escape vài ký tự có đủ không?

Một API xóa `;` và `&` khỏi hostname nhưng vẫn gọi `exec("ping " + hostname)`.

**Phân tích:** Chưa an toàn. Shell có nhiều cơ chế diễn giải ngoài hai ký tự đó, còn hostname có thể dẫn tới mạng nội bộ hoặc các option không mong muốn. Đổi sang DNS/network API hoặc executable/argv cố định; validate hostname và đích được phép, giới hạn runtime.

### Tình huống 2 — Đã dùng execFile, sao vẫn phải review?

Một worker dùng `execFile("tool", [userProvidedOption, filename])` với `shell: false`.

**Phân tích:** Shell injection được giảm, nhưng `userProvidedOption` có thể thay đổi cách tool hoạt động. Exe cũng được tìm qua môi trường nếu dùng tên tương đối. Phải dùng executable path cố định và mapping options từ enum nghiệp vụ.

### Tình huống 3 — Đã dùng prepared statement để lưu tên file

Tên file được ghi an toàn xuống DB bằng query tham số hóa, nhưng batch worker đọc lại rồi nối vào `sh -c`.

**Phân tích:** Đây là **second-order command injection**. Prepared statement ngăn SQL injection ở bước lưu, không ngăn tên file thành cú pháp shell về sau. Worker cần tạo path từ metadata đã kiểm soát và truyền như argument riêng, ưu tiên không dùng shell.

### Tình huống 4 — Chạy không phải root là đủ?

Một service không có root nhưng có token truy cập object storage và network tới nhiều dịch vụ nội bộ. Nó nối URL vào shell command của downloader.

**Phân tích:** Process vẫn có thể lạm dụng token, network và dữ liệu trong phạm vi hiện có. Cần tránh shell và kiểm soát URL/redirect/IP, giảm scope credential, áp dụng egress và quota. Least privilege là lớp giảm hậu quả, không sửa nguồn injection.

### Tình huống 5 — AI đề xuất lệnh shell

Một agent đọc tài liệu ngoài rồi tạo text `command`; backend lấy text này và chạy trên server.

**Phân tích:** Nội dung ngoài có thể chứa prompt injection làm agent đổi mục tiêu. Backend không nên có tool “chạy bất kỳ lệnh nào” cho nhiệm vụ thông thường; cần tool nghiệp vụ với schema/enum, authorization và executable/argv cố định, cộng phê duyệt hành động nhạy cảm khi cần.

**Ghi nhớ:** **OS command injection là sự nhầm lẫn giữa dữ liệu và cú pháp lệnh hệ điều hành.** Cách phòng vệ ưu tiên là loại bỏ nhu cầu gọi shell, dùng API có cấu trúc hoặc executable cố định với argv riêng, rồi kiểm soát option, đường dẫn, quyền, môi trường và tài nguyên của process. Dữ liệu không tin cậy không được nâng thành quyền thực thi chỉ vì nó đã được validate, lưu vào DB, đọc từ queue hoặc đề xuất bởi AI.

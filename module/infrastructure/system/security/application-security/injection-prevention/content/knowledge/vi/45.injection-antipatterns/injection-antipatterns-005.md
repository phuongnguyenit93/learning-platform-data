# Anti-pattern “Gọi shell với chuỗi raw”: vì sao nguy hiểm và cách thay bằng API thực thi có cấu trúc

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện anti-pattern **đưa chuỗi raw chứa dữ liệu không tin cậy cho shell diễn giải** thay vì truyền executable và arguments riêng biệt.
2. Giải thích luồng **source → biến đổi → ghép chuỗi → shell parser → lệnh/đối số → side effect**, phân biệt shell command injection, argument injection, path injection và command-option misuse.
3. Hiểu cách shell xử lý **quotes, separators, substitution, pipelines, redirection, wildcard/globbing và biến môi trường**, cũng như vì sao các bước “lọc ký tự đặc biệt” không phải phòng vệ đủ mạnh.
4. Phân biệt **shell metacharacters** với dữ liệu văn bản hợp lệ, đồng thời bảo vệ data fidelity thay vì chặn mọi dấu nháy, dấu cách hay ký tự Unicode.
5. Sửa code bằng **fixed executable + structured argv + typed allowlist + server-owned resources**, không lấy raw input làm executable, shell script hoặc option tùy ý.
6. Áp dụng đúng API chạy process ở **Python, Node.js, Java, Go, PHP/Ruby** và nhận diện khác biệt của **POSIX shell, Windows CMD, PowerShell**.
7. Thiết kế an toàn khi thật sự cần pipeline/redirection/globbing, lựa chọn library API hoặc các bước tách rời thay vì nhồi một chuỗi vào shell.
8. Áp dụng **validation, authorization, environment/PATH/cwd policy, sandbox/least privilege, timeouts và resource budgets** cho CLI workers.
9. Viết tests kiểm **không có shell parsing ngoài ý muốn, arguments giữ nguyên, input sai quyền không spawn**, và process tree/output được quản lý.
10. Review code, SAST/CI, khắc phục nợ kỹ thuật, kiểm hồi quy và đánh giá tác động theo bằng chứng, không kết luận dựa duy nhất vào một payload thử nghiệm.

Bài **Gọi shell với chuỗi raw** thuộc chương **Anti-pattern** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi — bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection — cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trọng tâm bài này là **điểm một chuỗi dữ liệu bị đưa vào shell parser** và cách thiết kế để application kiểm soát chính xác những gì được chạy.

> **Luận điểm chính:** Nếu yêu cầu nghiệp vụ chỉ là chạy **một chương trình đã biết với vài đối số dữ liệu**, đừng xây một **shell command string**. Gọi executable qua API nhận **argument vector** và bảo vệ từng đối số theo semantics của chương trình đích.

## 1. “Gọi shell với chuỗi raw” nghĩa là gì?

Một shell như `/bin/sh`, Bash, `cmd.exe` hoặc PowerShell nhận **ngôn ngữ lệnh**: các ký hiệu như dấu cách, quote, operator hoặc variable expansion có thể quyết định command nào được chạy. Anti-pattern xuất hiện khi ứng dụng nối **dữ liệu từ người dùng, tệp, DB, queue hoặc kết quả LLM** vào chuỗi lệnh, rồi giao chuỗi đó cho shell.

~~~text
Untrusted text
  -> string concatenation / interpolation
  -> raw command source
  -> shell parser and expansions
  -> executable(s), arguments, redirects, pipelines
  -> filesystem/network/process effects
~~~

Ví dụ khái niệm:

~~~python
import subprocess

def unsafe_list_file(filename):
    # SAI: filename là một phần của shell source.
    return subprocess.run(
        "ls -l " + filename,
        shell=True,
        check=True,
    )
~~~

Ở đây `filename` không được chuyển thẳng thành một đối số mang dữ liệu. Nó được đặt vào **ngôn ngữ command**: shell có quyền chia tokens, thay biến, xử lý operators và tạo nhiều commands tùy nội dung. Đây là ranh giới cần tránh.

## 2. Phân biệt executable, argv và shell source

Một process launcher trực tiếp thường nhận:

~~~text
executable path = "/usr/bin/ls"
argv = ["-l", "--", "report 2026.txt"]
environment = server-controlled map
working directory = server-controlled directory
~~~

Nếu launcher **không yêu cầu shell**, đối số `report 2026.txt` đi tới chương trình như **một argument**, không bị tách thành hai bởi dấu cách. Dấu `--` là **option terminator** được nhiều CLI hỗ trợ, **nhưng không phải mọi chương trình** đều hỗ trợ — cần xem hợp đồng của CLI cụ thể.

Ngược lại, shell source:

~~~sh
ls -l report 2026.txt
~~~

sẽ thường phân tích thành hai pathname arguments. Nếu raw string có operators, nó còn có thể mang ý nghĩa điều khiển. Việc viết code dưới dạng một string không tự nguy hiểm trong mọi ngữ cảnh: nguy cơ xảy ra khi **string được diễn giải như shell/program grammar** và có phần bị attacker kiểm soát.

## 3. Trust boundary: dữ liệu bị nâng thành cú pháp

~~~mermaid
flowchart LR
    U["User, DB, file, queue, LLM result"] --> V["Validation + authz"]
    V --> B{"Process invocation design"}
    B -->|Unsafe| S["Concatenated shell source"]
    S --> H["Shell grammar and expansion"]
    H --> E["Commands, argv, side effects"]
    B -->|Safer| A["Fixed executable + structured argv"]
    A --> T["Argument semantics checked by tool adapter"]
    T --> E
~~~

Lưu ý: nhánh **structured argv** giúp ngăn **shell-level injection**, nhưng **không tự giải quyết argument injection**, lỗi chương trình đích, file/path traversal, quyền truy cập sai hoặc DoS. Công cụ đích vẫn là một interpreter của **option grammar** riêng.

### Ba câu hỏi trước mỗi lệnh

1. **Ai chọn executable?** Nếu do input quyết định, attacker có thể chọn một binary khác.
2. **Ai chọn cấu trúc command?** Nếu do text input quyết định, shell có thể chạy nhiều thao tác hơn dự kiến.
3. **Ai quyết định data arguments, resources và quyền?** Đúng `argv` nhưng sai tenant/file/flag vẫn nguy hiểm.

## 4. Ví dụ minh họa khác biệt mà không cần thực thi payload gây hại

Giả sử ứng dụng muốn in đường dẫn file. Giá trị người dùng hợp lệ có thể là:

~~~text
report 2026.txt
O'Neil-note.txt
part;note.txt
price$draft.txt
~~~

Ở filesystem, những tên này **có thể là dữ liệu hợp lệ**, tùy OS và quy tắc lưu trữ. Trong shell, dấu cách, apostrophe, semicolon hoặc dollar có thể thay đổi cú pháp nếu ghép raw vào command string. Không cần chạy một exploit nguy hiểm để thấy khác biệt.

~~~python
import subprocess

def safer_example(file_path):
    return subprocess.run(
        ["/usr/bin/stat", "--", str(file_path)],
        shell=False,
        check=True,
        timeout=2,
    )
~~~

Ví dụ chỉ minh họa trên môi trường có `/usr/bin/stat` và hỗ trợ `--`; ứng dụng thật cần **resolve server-owned path từ file ID đã được cấp quyền**. Hãy dùng test double/spies nếu không có binary trong môi trường học.

## 5. Shell parser làm những việc gì?

Đối với POSIX shell, một dòng lệnh có thể trải qua nhiều kiểu xử lý:

| Cơ chế | Ví dụ bề mặt | Tác động khi raw data được parse |
|---|---|---|
| Tokenization/quoting | Spaces, single/double quote | Tách/ghép arguments |
| Command separator | `;`, newline | Có thể bắt đầu command khác |
| Conditional execution | `&&`, `||` | Điều kiện chạy commands |
| Pipeline | `\|` | Nối output giữa commands |
| Redirection | `>`, `<`, `2>` | Chuyển input/output sang file |
| Command substitution | `$(...)`, backticks | Đánh giá command lồng nhau |
| Variable expansion | `$HOME`, `$var` | Thay nội dung biến |
| Glob expansion | `*`, `?`, `[...]` | Mở rộng thành filesystem paths |
| Brace expansion | `{a,b}` ở một số shells | Sinh nhiều words |
| Arithmetic expansion | `$((...))` | Đánh giá biểu thức |
| Here-documents | `<<EOF` | Thêm data/script theo cú pháp |

Các shells không có semantics giống nhau; đây là tổng quan về **POSIX/Bash-like** contexts. PowerShell và CMD có các ngôn ngữ riêng; không áp dụng máy móc escaping của một shell sang shell khác.

### Bài tập ngắn

Với yêu cầu “chỉ đọc metadata của file được chọn”, hãy giải thích vì sao việc chèn một filename chứa `;` vào **raw shell source** khác việc truyền toàn bộ filename làm một `argv` element. Không cần viết command khai thác: chứng minh bằng test args array hoặc ghi lại parser output trong isolated fixture.

## 6. Vì sao những input tưởng “được kiểm” vẫn có thể không an toàn?

Một số input đi qua:

~~~text
URL request
 -> API decoder
 -> JSON parser
 -> form validator
 -> database
 -> queue message
 -> worker
 -> shell
~~~

Tại mỗi bước, input có thể được biến đổi: percent-decode, Unicode normalization, substring extraction, YAML/JSON deserialization hoặc nối thêm prefix/suffix. Một field ban đầu có vẻ “sạch” có thể đến từ **nguồn khác** ở worker hoặc bị dùng ở một grammar không giống nơi validation.

**Input đã nằm trong database không tự trở thành trusted.** Một filename do user từng upload được lưu trong DB vẫn phải là **data** khi worker xử lý lại. Đây là dạng **second-order injection** thường lọt qua review vì sink cách xa ingress.

## 7. Dấu hiệu trong source code cần cảnh giác

Những biểu thức sau là **signals cần review**, không tự chứng minh exploit nếu string hoàn toàn do code sở hữu:

~~~python
os.system("converter " + user_path)
subprocess.run(f"converter --input {file_name}", shell=True)
subprocess.Popen("bash -c " + expression, shell=True)
~~~

~~~javascript
exec("converter --input " + req.body.path);
spawn("sh", ["-c", commandFromRequest]);
spawn("converter", userArgs, { shell: true });
~~~

~~~java
Runtime.getRuntime().exec(new String[] {
    "/bin/sh", "-c", "converter --input " + fileName
});
~~~

~~~go
exec.Command("sh", "-c", "converter --input "+fileName)
~~~

Ngược lại, một shell script **hoàn toàn tĩnh**, không có untrusted fragments, có thể là chủ ý có kiểm soát. Tuy nhiên, nếu nghiệp vụ không cần cú pháp shell, việc chuyển sang **structured argv** vẫn giúp giảm bề mặt rủi ro và cải thiện portability/observability.

## 8. Tác động có thể xảy ra

| Nhóm hậu quả | Ví dụ |
|---|---|
| Integrity | Sửa/xóa file ngoài phạm vi |
| Confidentiality | Đọc dữ liệu không được cấp quyền và gửi đi |
| Availability | Spawn command tốn CPU, tạo nhiều process, pipe deadlock |
| Audit integrity | Chèn thêm output/log không phản ánh lệnh thật |
| Privilege misuse | Dùng quyền service account cao hơn người gửi input |
| Tenant isolation | Xử lý file hoặc path của tenant khác |
| Cost | Tạo workload lặp lại, retries và resource exhaustion |
| Workflow integrity | Chạy extra step không thuộc task được phê duyệt |

Mức độ ảnh hưởng phụ thuộc **quyền của process**, filesystem mounts, network policy, credentials, khả năng chỉnh command và sandbox. Không suy “input có ký tự `;`” là đã bị khai thác thành công; cần thấy untrusted fragment thực sự thay **execution semantics**.

## 9. Không nên giải quyết bằng blacklist vài ký tự

Một “fix” hay gặp:

~~~python
def weak_filter(name):
    return name.replace(";", "").replace("&", "")
~~~

Điều này có vấn đề:

- Dễ sót các dấu hiệu shell khác: newline, substitution, quotes, redirection, globbing.
- Semantics khác nhau giữa POSIX/Bash/CMD/PowerShell.
- Có thể bị **double decoding/canonicalization** làm thay input sau filter.
- Làm hỏng filenames/text hợp lệ chứa ký tự đặc biệt.
- Không ngăn **argument injection** qua flags hợp lệ.
- Không thay resource authorization và sandbox.

**Mục tiêu không phải phát hiện mọi string “trông độc hại”** mà là **loại bỏ nhu cầu shell parse dữ liệu**. Khi field là một ID có grammar hẹp, validation allowlist vẫn hữu ích; nhưng nó là kiểm soát **bổ trợ và theo business contract**, không thay process API an toàn.

## 10. Quy tắc sửa ưu tiên: fixed program + typed arguments

~~~text
Request:
  fileId: opaque server-issued identifier
  format: one of ["pdf", "txt"]

Trusted service:
  validate principal and file ownership
  resolve fileId -> server-managed path
  map format to approved CLI option
  run fixed executable with argv array
  sandbox + timeout + resource limits
  validate result before publish
~~~

Ví dụ pseudocode:

~~~python
FORMATS = {"pdf": "pdf", "txt": "text"}

def convert(file_id, requested_format, principal, repository, runner):
    if requested_format not in FORMATS:
        raise ValueError("Unsupported format")
    file = repository.get_authorized_file(principal, file_id)
    argv = [
        "/opt/tools/converter",
        "--input",
        file.server_owned_path,
        "--format",
        FORMATS[requested_format],
    ]
    return runner.run_scoped(argv, timeout_seconds=5)
~~~

Đoạn code thể hiện **interface/pseudocode**, không định nghĩa sẵn `repository.get_authorized_file` hay `runner.run_scoped`; chưa có cleanup/cgroups/output limits trong snippet. Phần an toàn nằm ở **quy trình kiểm quyền + đối số có cấu trúc + execution boundary có policy**, không chỉ cách viết list.

## 11. POSIX shell: quoting không đơn giản là “đặt trong dấu nháy”

Nhiều người sửa bằng:

~~~python
# SAI: đặt trong double quotes không đủ chống mọi shell expansion.
command = 'printf "%s" "' + user_text + '"'
~~~

Trong POSIX-like shell, **double quotes** vẫn có thể cho phép một số expansions, ví dụ variable expansion và command substitution. **Single quotes** thường ngăn expansion trong phần được quote, nhưng ký tự apostrophe bên trong làm việc ghép thủ công dễ sai. Shell có nhiều parsing contexts: nằm trong quote, nằm ngoài quote, trong command substitution, trong here-document hay sau một lớp shell lồng nhau có thể có quy tắc khác.

### Mối nguy kép

~~~text
Layer 1: Python/JS string syntax
Layer 2: POSIX shell parsing
Layer 3: target CLI option/value grammar
Layer 4: target CLI đọc file, format hay network endpoint
~~~

“Escape” ở layer 1 không đồng nghĩa đã an toàn ở layer 2/3/4. **Đừng để người review phải chứng minh một hàm quote tự viết xử lý mọi ngữ cảnh** nếu có thể loại bỏ shell khỏi luồng.

## 12. Python `shell=True` thay đổi trust boundary thế nào?

Với `subprocess.run("...", shell=True)` trên POSIX, runtime dùng shell để giải thích chuỗi command (thường tương đương gọi `/bin/sh -c ...` tùy nền tảng/cấu hình). Khi `shell=False` và truyền list, runtime chủ yếu **exec executable trực tiếp với argv**, không để shell parse separators/expansions.

~~~python
import subprocess

# ANTI-PATTERN: untrusted name được nội suy vào shell source.
def unsafe_get_metadata(name):
    return subprocess.run(
        f"file -- {name}",
        shell=True,
        check=True,
    )

# HƯỚNG SỬA: fixed executable + một argument dữ liệu.
def get_metadata(server_owned_path):
    return subprocess.run(
        ["/usr/bin/file", "--", str(server_owned_path)],
        shell=False,
        check=True,
        timeout=3,
        capture_output=True,
        text=True,
    )
~~~

Ở ví dụ safe, `server_owned_path` phải được resolve từ storage ID sau authorization; `capture_output=True` có thể đệm vô hạn stdout/stderr nên chỉ thích hợp khi output được biết chắc nhỏ hoặc có **bounded capture** bổ sung. `/usr/bin/file` là path minh họa, và việc hỗ trợ `--` cần xác minh theo executable/version.

### Một biến thể nguy hiểm khác

~~~python
# SAI: vẫn gọi shell dù lập list arguments.
subprocess.run(["sh", "-c", "file -- " + raw_name], shell=False)
~~~

Ở đây `shell=False` chỉ tránh thêm một **shell bên ngoài**; chương trình thực thi đã được chọn là `sh` với `-c`, nên **shell parsing vẫn xảy ra**. Không đánh giá an toàn chỉ bằng một flag; kiểm toàn bộ **executable + argv**.

## 13. `shlex.quote`: công cụ hỗ trợ, không thay thế API có cấu trúc

Python `shlex.quote` có thể quote **một argument cho POSIX-like shell** trong những trường hợp được hỗ trợ. Nó **không được thiết kế cho Windows CMD/PowerShell**, và quote ở một lớp shell chưa chắc an toàn nếu một shell thứ hai/DSL thứ hai parse lại.

~~~python
import shlex

argument = "report 2026.txt"
debug_display = shlex.join(["/usr/bin/file", "--", argument])
~~~

`shlex.join` có thể tạo **chuỗi hiển thị/chẩn đoán dạng POSIX shell** nhưng không phải lời mời sử dụng chuỗi đó làm lệnh cần thực thi. Đừng chuyển `debug_display` vào `shell=True`; chỉ chạy list arguments gốc.

### Khi buộc dùng quoting

Một ứng dụng thật sự cần gọi một shell script có argument nội dung người dùng có thể dùng quoting theo **đúng parser/position/OS**, sau khi đã có threat model và test. Nhưng nếu chỉ cần converter với filename, đổi sang `argv` vẫn là lựa chọn ưu tiên rõ ràng hơn.

**Anti-pattern:** tự viết `escape_shell(value)` dùng chung cho Bash, CMD, PowerShell, SQL, HTML và log. **Mỗi parser có grammar riêng**.

## 14. Nhiều lớp quoting và shell lồng nhau

Ví dụ các lớp:

~~~text
Web user text
 -> application formats a shell string
 -> ssh/remote execution wrapper
 -> remote shell parses again
 -> target tool parses its own options
~~~

Ngay cả khi shell đầu tiên coi input là **một argument**, wrapper có thể tạo lại một command string cho shell tiếp theo. Một hàm escaping tại ingress không thể được tuyên bố an toàn nếu không biết **nơi nào còn parse lại**.

### Những dấu hiệu cần review

- `sh -c`, `bash -lc`, `cmd /c`, `powershell -Command`.
- Remote command arguments được nối thành một chuỗi.
- Container exec tool nhận một `command` string thay vì array.
- Task runner/CI action nhận `script` có nội suy từ YAML/PR metadata.
- Template tạo shell script từ thông tin issue, git branch hay filename.

Ưu tiên **structured remote-exec API** nếu có; nếu không, xác định rõ số parser layers và escape **ở ngay từng boundary** theo đúng grammar — đồng thời giới hạn tool/action và secrets.

## 15. Argument injection: `shell=False` vẫn chưa đủ

Giả sử CLI cho phép:

~~~text
converter --input <path> --format pdf
~~~

Nếu `<path>` bắt đầu bằng dấu `-`, một số chương trình có thể hiểu nó như **flag** thay vì filename. Nếu ứng dụng cho caller quyết định nguyên `args` array, họ có thể thêm options thay đổi semantics của tool dù không có shell.

~~~python
# SAI: raw arguments array không qua shell nhưng vẫn mở CLI grammar.
subprocess.run(
    ["/opt/tools/converter", *request_body["args"]],
    shell=False,
)
~~~

### Hướng sửa

- Chọn executable và **tên flags cố định**.
- Chỉ expose **business options dưới dạng enum/typed fields**.
- Tạo arguments bằng mapping code-owned, không nhận raw `["--flag", ...]`.
- Nếu CLI hỗ trợ, dùng `--` để kết thúc options **đúng vị trí theo tài liệu tool**.
- Ưu tiên **absolute server-owned paths**, tránh dùng filenames không đủ điều kiện làm arguments.
- Không cho user chỉ định arbitrary plugin/config/script file nếu tool coi nội dung đó là executable grammar.

**Một đường dẫn có dấu gạch ngang ở đầu vẫn có thể hợp lệ trong hệ thống file**. Mục tiêu là không nhầm thành CLI flag, chứ không buộc mọi sản phẩm cấm dấu gạch ngang bất kể nhu cầu.

## 16. Option terminator `--` không phải phép màu

Nhiều UNIX utilities tuân theo quy ước `--`: mọi argument phía sau được hiểu là operand, không tiếp tục parse option. Nhưng:

1. **Không phải CLI nào cũng hỗ trợ**.
2. Có những CLI tiếp tục nhận format-specific directives sau `--`.
3. Nhiều tools dùng option **trước filename**, nhưng một số có syntax khác.
4. Một operand có thể là URL/SQL expression/file content được interpreter khác xử lý.
5. `--` không kiểm authorization/path/symlink hoặc resource quotas.

### Bài test

~~~text
Given allowed fileId resolves to a server-owned path
When user-provided display filename starts with "-"
Then process receives fixed flags and authorized path only
And display filename never becomes an unreviewed CLI option
~~~

Nếu tool không có safe literal operand semantics, dùng wrapper/API khác hoặc thay đổi kiến trúc. **Không tiếp tục sử dụng raw shell string và hy vọng `--` giải quyết mọi thứ**.

## 17. Path traversal và filesystem authorization là một boundary khác

Không dùng path do client tự khai làm authority:

~~~python
# SAI: client path được dùng trực tiếp; có thể trỏ ngoài workspace.
source_path = request_body["filePath"]
subprocess.run(["/opt/tools/converter", "--input", source_path])
~~~

Thay bằng:

~~~text
client fileId
  -> validate ID grammar/type
  -> authenticate principal
  -> repository checks tenant + resource ACL
  -> resolve server-owned storage key/path
  -> open/execute inside sandboxed workspace
~~~

### Các trường hợp phải tính

- Absolute vs relative paths, separators, dot segments.
- Symlinks và mount points.
- Case normalization trên Windows và filesystem case-insensitivity.
- TOCTOU: path thay đổi giữa lúc kiểm và lúc open.
- Một tool có thể mở các files phụ qua include/config paths.
- Output path không được dùng để ghi đè resource khác.

Kiểm prefix bằng string (ví dụ `path.startswith("/allowed")`) không bảo đảm confinement: cần resolve path theo filesystem semantics và ưu tiên file handle/openat-style APIs hoặc sandbox có mount restrictions khi có thể.

## 18. PATH và executable search cũng có thể bị injection

Giả sử ứng dụng gọi:

~~~python
subprocess.run(["converter", "--version"], shell=False)
~~~

Nếu executable không phải absolute path, runtime có thể tìm `converter` theo **PATH**. Nếu untrusted environment hoặc directory có một binary tên trùng, ứng dụng có thể chạy **chương trình khác**.

### Phòng vệ

- Cố định executable tuyệt đối hoặc executable identity/version đã verify.
- Kiểm executable ownership, permissions, integrity khi threat model cần.
- Không để attacker ghi vào thư mục executable search path.
- Kiểm environment cho child, nhất là `PATH` và loader-related variables.
- Không chạy child với quyền cao nếu input/process không đáng tin.

**Đặt `shell=False` không tự sửa PATH hijacking**. Direct execution vẫn cần biết binary nào đang được gọi.

## 19. Environment variables và working directory là đầu vào của process

Một executable có thể bị ảnh hưởng bởi:

- `PATH`, `HOME`, `TMPDIR`.
- Locale, timezone, encoding.
- Library/plugin loading variables (tùy OS/runtime).
- Config search paths, file handles và current directory.
- Language runtime options.
- Proxy variables cho outbound requests.
- Credentials có sẵn trong environment.

Nếu environment được copy nguyên từ web process, child có thể nhận **database credentials hoặc cloud secrets không cần thiết**. Nếu một input không tin cậy điều khiển `HOME`/config path, có thể thay hành vi tool **không cần shell metacharacters**.

### Cách thiết kế

~~~python
SAFE_ENV = {
    "PATH": "/usr/bin:/bin",
    "LANG": "C.UTF-8",
}

result = subprocess.run(
    ["/opt/tools/converter", "--version"],
    cwd="/srv/conversion-work",
    env=SAFE_ENV,
    shell=False,
    timeout=2,
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
)
~~~

Đây là ví dụ **Linux-like**; binary có thể cần biến môi trường khác. Trên các OS khác, cần lựa chọn environment đúng theo platform. `cwd` phải là thư mục do server quản lý với permissions phù hợp. Hạn chế environment giúp giảm exposure, không thay sandbox đầy đủ.

## 20. Globbing: `*` có thể đổi tập file, không chỉ đổi string

Một yêu cầu nghiệp vụ có thể là “đọc danh sách files người dùng đã chọn”. Nếu gọi shell:

~~~sh
converter *.png
~~~

shell có thể mở rộng wildcard thành **nhiều filenames** theo working directory. Nếu pattern được tạo từ input, tập tài nguyên có thể rộng hơn mong đợi, hoặc trùng file nhạy cảm.

### Sửa theo cấu trúc

1. Truy vấn file list được cấp quyền từ repository/storage.
2. Kiểm số files, total bytes và tenant scope.
3. Xử lý từng file ID hoặc batch API với explicit server-owned paths.
4. Không lấy wildcard pattern từ người dùng rồi cho shell mở rộng.
5. Giới hạn concurrency/timeout để tránh DoS bởi input có hàng ngàn matches.

**Dùng direct argv có ký tự `*` sẽ truyền literal `*` đến chương trình** trừ khi chương trình đích tự diễn giải wildcard. Vẫn cần hiểu **target CLI grammar**, không chỉ shell semantics.

## 21. Pipeline: không cần shell để nối hai chương trình

Một nguyên nhân developer dùng shell là muốn viết:

~~~sh
producer | consumer
~~~

Nhưng nhiều process APIs cho phép **nối stdout của process A vào stdin của process B** qua pipe, hoặc lưu kết quả cấu trúc giữa hai bước. Nếu hai programs đã biết trước, có thể thực thi với argv riêng và không cần shell parse pipe operator.

### Python minh họa pipeline tĩnh

~~~python
import subprocess

def run_fixed_pipeline():
    producer = subprocess.Popen(
        ["/opt/tools/report-producer", "--format", "json"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    try:
        consumer = subprocess.Popen(
            ["/opt/tools/report-validator", "--input", "-"],
            stdin=producer.stdout,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except BaseException:
        producer.kill()
        producer.wait()
        raise

    # Close parent's copy so SIGPIPE/backpressure can be observed
    # by producer if consumer terminates early.
    if producer.stdout is not None:
        producer.stdout.close()

    try:
        consumer_status = consumer.wait(timeout=3)
        producer_status = producer.wait(timeout=3)
        if consumer_status or producer_status:
            raise RuntimeError("Pipeline command failed")
    finally:
        for proc in (producer, consumer):
            if proc.poll() is None:
                proc.kill()
            proc.wait()
~~~

**Chỉ là minh họa kỹ thuật nối pipe, không phải runner production:** ví dụ chưa có **một deadline tổng cho hai processes**, separate group/cgroup supervision, bounded stdout của producer, signal handling trong cleanup và cleanup deadline. `-` phải được tool validator định nghĩa là stdin operand; không suy từ mọi CLI. Tốt hơn có thể dùng **library API** để bỏ hẳn process trung gian.

### Lợi ích

- Pipeline topology do code sở hữu.
- Không có command substitutions/separators do input quyết định.
- Dễ kiểm từng process, quyền, timeout, output type và exit status.
- Có thể giới hạn records/bytes giữa hai bước.

## 22. Redirection: thay `> output` bằng file handle có quyền

Thay vì:

~~~python
# SAI: output path và command source cùng bị shell parse.
os.system("report-tool > " + output_filename)
~~~

có thể dùng API mở file do server chọn và redirect output handle:

~~~python
import subprocess

def export_report(server_owned_output_path):
    with open(server_owned_output_path, "wb") as output_file:
        return subprocess.run(
            ["/opt/tools/report-tool", "--format", "csv"],
            shell=False,
            stdout=output_file,
            stderr=subprocess.DEVNULL,
            timeout=5,
            check=True,
        )
~~~

**Cảnh báo production:** đường dẫn đã xác thực vẫn có nguy cơ symlink/TOCTOU; nên tạo **exclusive, private temporary artifact** qua file service/handle-based access, kiểm nội dung đầu ra, rồi **atomic publish**. Ví dụ chỉ minh họa bỏ shell redirection. Quyền ghi, quota disk, cleanup và tenant ownership phải được kiểm độc lập.

## 23. Multi-command workflows: orchestration ở code, không ở raw shell

Một shell script thường làm:

~~~text
1. convert input
2. validate output
3. archive result
4. notify user
~~~

Nếu workflow cần được kiểm trạng thái, **đừng ghép**:

~~~python
# ANTI-PATTERN: mọi bước, paths và errors gói thành một command string.
script = "convert ... && validate ... && archive ... && notify ..."
subprocess.run(script, shell=True)
~~~

### Phương án có kiểm soát

~~~text
Task orchestrator
  -> validate input owner and parameters
  -> execute fixed converter(argv) within deadline
  -> check exit and output schema
  -> execute fixed validator(argv) within remaining deadline
  -> stage output in tenant-scoped storage
  -> commit artifact once
  -> send notification only with approved destination
~~~

Đổi lại, ứng dụng phải quản lý **từng bước**, lỗi và retry; nhưng điều này giúp rõ **authorization, timeouts, idempotency và evidence**. Shell `&&` có ý nghĩa conditional execution, song không thay được workflow state machine có nhiều external side effects.

## 24. Khi cần shell thật sự: kiểm soát script source và data channels

Có trường hợp nghiệp vụ đòi shell:

- Chạy một script vận hành đã được code-reviewed và versioned.
- Dùng pipeline/here-doc constructs không có API thay thế hợp lý.
- Hệ thống build/CI vốn chạy shell tasks.
- Gọi một command được cố định từ workflow quản trị có phê duyệt.

### Mô hình đáng cân nhắc

~~~text
Approved static script
 + fixed executable/version
 + untrusted values as explicit positional parameters or stdin
 + strict authorization of resources
 + controlled cwd/env/PATH
 + constrained identity/container/network
 + timeout and output limits
~~~

Ví dụ truyền argument đến script tĩnh:

~~~python
import subprocess

def run_reviewed_script(server_owned_id):
    return subprocess.run(
        [
            "/bin/sh",
            "/opt/approved/scripts/process-file.sh",
            server_owned_id,
        ],
        shell=False,
        check=True,
        timeout=5,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
~~~

**Điều kiện:** Bên trong `process-file.sh` phải dùng positional parameters đúng quoting, không `eval` hoặc ghép lại thành shell source. `server_owned_id` phải được authorize/validate. Chạy script tĩnh **không tự an toàn** nếu nội dung script tiếp tục có `sh -c "$1"`, command substitution từ raw data hoặc optional plugins không tin cậy.

## 25. Stdin là một kênh dữ liệu, nhưng tool có thể parse ngôn ngữ riêng

Một cách không tạo thêm shell grammar là đưa dữ liệu qua **stdin**:

~~~python
import subprocess

def normalize_plain_text(value):
    completed = subprocess.run(
        ["/opt/tools/normalize-text", "--stdin"],
        input=value,
        text=True,
        shell=False,
        capture_output=True,
        timeout=2,
        check=True,
    )
    return completed.stdout
~~~

Nhưng an toàn còn phụ thuộc **stdin contract** của tool:

- Nếu nhận *plain text* và không compile/interpret, cách này có thể đúng.
- Nếu stdin được parse thành SQL, template, regex, script hoặc command DSL, input vẫn có nguy cơ injection **ở parser mới**.
- Input/output bytes, encoding, time/cost phải được giới hạn.
- `capture_output=True` có thể tiêu thụ RAM nếu child phát output lớn.

**“Không đi qua shell” chỉ chứng minh không có shell-level injection**, không chứng minh mọi target-language injection đều đã được loại bỏ.

## 26. Python: mẫu runner tối thiểu cho command xác định

~~~python
from dataclasses import dataclass
import subprocess


@dataclass(frozen=True)
class ConversionRequest:
    source_file_id: str
    target_format: str


ALLOWED_FORMATS = {
    "pdf": "pdf",
    "text": "txt",
}


def convert_document(request, principal, files, workspaces):
    if request.target_format not in ALLOWED_FORMATS:
        raise ValueError("Unsupported target format")

    # File service chịu trách nhiệm tenant/owner authorization.
    source = files.get_authorized(principal, request.source_file_id)
    output = workspaces.new_private_output(principal, source)

    argv = [
        "/opt/tools/converter",
        "--input",
        str(source.safe_path),
        "--output",
        str(output.safe_path),
        "--format",
        ALLOWED_FORMATS[request.target_format],
    ]

    try:
        subprocess.run(
            argv,
            shell=False,
            check=True,
            timeout=5,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        # Production: verify output type/size/integrity and publish once.
        return output
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
        output.quarantine_or_delete()
        raise
~~~

**Mẫu học thuật, không thể copy trực tiếp:** `files`/`workspaces` là các abstractions chưa được định nghĩa; `subprocess.run(timeout)` không bảo đảm process tree cleanup. Cần cgroup/Job Object supervisor, bounded output/disk, cleanup khi spawn `OSError`, cancel handling, environment và retry policy. Không trả artifact trước khi output validation hoàn tất.

### Vì sao request không chứa `command` hay `flags`?

Task là “chuyển file sang format có trong enum”. Không có lý do nghiệp vụ để user cung cấp *shell source*, executable path hoặc arbitrary CLI switches. **Giảm quyền biểu đạt của input** là cách triệt bề mặt injection sớm.

## 27. Python: những ngộ nhận về các API

| Cách gọi | Đánh giá |
|---|---|
| `os.system(user_input)` | Nguy hiểm: raw shell command |
| `subprocess.run(user_string, shell=True)` | Nguy hiểm khi string chứa raw input |
| `Popen(["/bin/sh", "-c", user_string])` | Vẫn dùng shell, dù `shell=False` |
| `subprocess.run(["converter", *user_args])` | Không shell nhưng argument grammar chưa kiểm |
| `subprocess.run(["/opt/converter", "--input", path])` | Tốt hơn, vẫn cần path/flags/authz/limits |
| `shlex.quote(raw_input)` rồi nối vào shell | Phải kiểm đúng POSIX context và layers; không ưu tiên |
| `shlex.join(argv)` làm debug text | Có thể dùng để hiển thị sau redaction, không dùng làm thực thi |
| `subprocess.run(..., timeout=3)` | Giúp DoS but not injection/authorization |
| `subprocess.run(..., check=True)` | Kiểm exit status, không xác thực output/side effects |

### Đặc biệt quan trọng

Trong Python trên POSIX, khi `shell=False` và truyền **một string** (không list), string có thể được coi là **tên executable** chứ không được shell token hóa thành arguments. Đây không phải lựa chọn linh hoạt; khi cần nhiều arguments, hãy dùng list. Không dùng `shlex.split` trên **chuỗi user tự dựng** rồi cho rằng mọi options sẽ an toàn: tách token đúng không đảm bảo attacker không đưa thêm arguments được tool hiểu.

## 28. Node.js: phân biệt `exec`, `execFile` và `spawn`

~~~javascript
import { exec, execFile, spawn } from "node:child_process";

// SAI: dữ liệu từ HTTP request được ghép thành shell source.
function unsafeConvert(filename) {
  exec("converter --input " + filename, (error, stdout) => {
    // ...
  });
}

// HƯỚNG TỐT HƠN: args tách riêng, executable cố định.
function getToolVersion(callback) {
  execFile(
    "/opt/tools/converter",
    ["--version"],
    {
      shell: false,
      timeout: 2_000,
      maxBuffer: 64 * 1024,
    },
    callback
  );
}

// Streaming API; cần xử lý output/backpressure/cancel/close.
function spawnVersion() {
  return spawn("/opt/tools/converter", ["--version"], {
    shell: false,
    stdio: ["ignore", "ignore", "ignore"],
  });
}
~~~

### Lưu ý

- `exec` thực thi command string qua shell; rất dễ tạo injection khi ghép input.
- `execFile` và `spawn` mặc định không dùng shell trên các hệ thống/phương thức thông thường, nhưng **`{ shell: true }` mở lại ranh giới shell**.
- `execFile` đệm stdout/stderr, `maxBuffer` giới hạn buffer nhưng không thay memory/CPU/network quotas của child.
- `spawn` trả streams/events; cần xử lý **`error`, `exit`, `close`, cancellation và kill/reap**.
- `spawnSync`/`execSync` block event loop; tránh trong HTTP handler có thể chạy lâu.
- Windows có các ngoại lệ đặc thù khi gọi file `.bat`/`.cmd`, xem phần Windows; không giả định mọi path đều hoạt động như POSIX executable.

## 29. Node.js: typed wrapper thay “command option tùy ý”

~~~javascript
import { execFile } from "node:child_process";

const FORMAT_FLAGS = Object.freeze({
  pdf: "pdf",
  text: "txt",
});

function createConversionArgs(sourcePath, outputPath, format) {
  if (!Object.hasOwn(FORMAT_FLAGS, format)) {
    throw new TypeError("Unsupported format");
  }

  return [
    "--input", sourcePath,
    "--output", outputPath,
    "--format", FORMAT_FLAGS[format],
  ];
}

function launchConversion(resource, format, callback) {
  // resource phải là object đã authorized của storage service.
  const args = createConversionArgs(
    resource.safeInputPath,
    resource.safeOutputPath,
    format,
  );

  return execFile(
    "/opt/tools/converter",
    args,
    { shell: false, timeout: 5_000, maxBuffer: 128 * 1024 },
    callback,
  );
}
~~~

**Quyền không nằm ở `Object.freeze`:** Nó chỉ khóa map runtime JS ở mức shallow. Người gọi không được tự đưa `resource.safeInputPath` từ raw JSON mà service chưa xác thực. Nếu format CLI có special meanings, map enum phải được review theo tài liệu tool.

### Test boundary

~~~javascript
import assert from "node:assert/strict";

assert.deepEqual(
  createConversionArgs("/safe/a b.pdf", "/safe/out.txt", "text"),
  ["--input", "/safe/a b.pdf", "--output", "/safe/out.txt", "--format", "txt"]
);
assert.throws(() => createConversionArgs("a", "b", "arbitrary-flag"));
~~~

Test chỉ chứng minh array construction, chưa chứng minh real `execFile` có sandbox/ACL hoặc output handling. Thêm fake executor spy và end-to-end sandbox tests.

## 30. Java: `ProcessBuilder` và sự nhầm lẫn quanh `Runtime.exec`

Trong Java, `ProcessBuilder` nhận một **list command elements**, không tự yêu cầu shell để parse dấu `;` hoặc `|`.

~~~java
import java.util.List;
import java.util.concurrent.TimeUnit;

public final class SafeCommandExample {
    public static int getVersion() throws Exception {
        ProcessBuilder builder = new ProcessBuilder(
            List.of("/opt/tools/converter", "--version")
        );
        builder.redirectOutput(ProcessBuilder.Redirect.DISCARD);
        builder.redirectError(ProcessBuilder.Redirect.DISCARD);
        Process process = builder.start();

        if (!process.waitFor(2, TimeUnit.SECONDS)) {
            process.destroy();
            if (!process.waitFor(200, TimeUnit.MILLISECONDS)) {
                process.destroyForcibly();
            }
            process.waitFor(); // Demo only; bounded cleanup in production.
            throw new IllegalStateException("Timed out");
        }
        return process.exitValue();
    }
}
~~~

### Hai nhận xét chính

1. `Runtime.exec(String)` có **tokenization khác shell parsing** và có thể xử lý spaces/quotes khó đoán; đừng coi nó là cách truyền arguments an toàn với filenames có dấu cách. Ưu tiên `ProcessBuilder(List<String>)`.
2. Nếu `ProcessBuilder` trực tiếp khởi chạy `/bin/sh -c raw` hoặc `cmd.exe /c raw`, **shell injection vẫn có thể xảy ra**; không được suy “dùng ProcessBuilder là an toàn tuyệt đối”.

Ví dụ `waitFor()` ở cleanup có thể chờ vô hạn nếu direct process không reaps; production phải có **bounded cleanup + process tree supervisor**.

## 31. Go: `exec.Command` thay `sh -c`

Go `os/exec` cho phép truyền tên executable và variadic arguments riêng:

~~~go
package example

import (
    "context"
    "io"
    "os/exec"
    "time"
)

func GetVersion(parent context.Context) error {
    ctx, cancel := context.WithTimeout(parent, 2*time.Second)
    defer cancel()

    cmd := exec.CommandContext(ctx, "/opt/tools/converter", "--version")
    cmd.Stdout = io.Discard
    cmd.Stderr = io.Discard
    return cmd.Run()
}
~~~

### Anti-pattern cần tránh

~~~go
// SAI: đặt raw input vào shell source.
cmd := exec.Command("sh", "-c", "converter --input "+rawName)
~~~

**Cần biết:** `exec.CommandContext` giúp hủy direct process theo context nhưng **không bảo đảm kill toàn bộ descendants**; `CombinedOutput()` có thể buffer output không giới hạn; và `cmd.Env`, `cmd.Dir`, process credentials, sandbox phải được kiểm soát. Khi command tạo network/filesystem side effects, context cancellation không phải rollback.

## 32. PHP: tránh `system`/`exec`/`shell_exec` với raw input

Các hàm truyền command string cho shell hoặc môi trường process thường là điểm nguy cơ:

~~~php
<?php
// SAI: raw filename thành chuỗi lệnh do shell xử lý.
$cmd = "converter --input " . $requestFileName;
shell_exec($cmd);
?>
~~~

### Dùng Process API có argument array

Với PHP có thư viện phù hợp (chẳng hạn **Symfony Process**, nếu được cài/kiểm version), có thể dùng API nhận array:

~~~php
<?php
use Symfony\Component\Process\Process;

function getConverterVersion(): string
{
    $process = new Process(['/opt/tools/converter', '--version']);
    $process->setTimeout(2.0);
    $process->mustRun();
    return $process->getOutput();
}
?>
~~~

**Điều kiện:** Thư viện và binary phải tồn tại, output phải có bound nếu có thể lớn; `setTimeout` giúp deadline chứ không thay authorization/kill-tree guarantees. **Không chuyển sang `Process::fromShellCommandline($raw)`** khi raw chứa untrusted data. Thư viện process thường có phương thức riêng để chạy shell nếu cần; dùng nhầm sẽ tái mở risk.

### Về `escapeshellarg`

`escapeshellarg` và `escapeshellcmd` có semantics phụ thuộc OS/locale và **không thay typed option/resource policy**; quoting một argument không bảo đảm CLI không hiểu nó là một flag. Với Windows có thêm command-line parsing khác. Ưu tiên **array argument API** và kiểm đúng runtime version thay vì xây chuỗi với escaping thủ công.

## 33. Ruby: tránh nội suy raw vào command string

~~~ruby
# SAI: user_value nằm trong một shell-like command source.
system("converter --input #{user_value}")
~~~

Trong Ruby, `system` có nhiều forms và cách xử lý shell khác nhau theo nội dung/platform. Hãy dùng **executable và các đối số tách riêng**, với output/timeout/sandbox policy:

~~~ruby
require "open3"
require "timeout"

def version_info
  stdout, stderr, status = Open3.capture3(
    "/opt/tools/converter", "--version"
  )
  raise "converter failed" unless status.success?
  stdout
end
~~~

**Giới hạn:** `capture3` buffer stdout/stderr và ví dụ chưa có timeout. `Timeout.timeout` bao quanh một block **không mặc định bảo đảm tiến trình OS bị kill/reap** nếu library đã spawn process; cần process supervisor hoặc API xử lý PID/IO lifecycle rõ ràng. Đừng coi việc dùng array arguments là thay cho giới hạn tài nguyên.

## 34. Windows CMD: POSIX quoting không áp dụng

Trên Windows, có ít nhất hai lớp có thể xuất hiện:

1. **Command-line splitting** theo quy tắc của process creation/target runtime.
2. **CMD shell parsing** khi thực thi qua `cmd.exe /c`.

CMD có các ký hiệu điều khiển như `&`, `|`, `<`, `>`, `^` và variable expansion `%VAR%` hoặc delayed expansion `!VAR!` tùy cấu hình. Quoting khác POSIX single-quote rules.

### Anti-pattern

~~~text
cmd.exe /c converter --input <raw filename>
~~~

Nếu một hệ thống tự tạo `cmd.exe /c` command string từ untrusted filename, việc escape theo Bash sẽ **không đủ**. Trên Windows, một số launcher/tool wrappers có thể dùng CMD để gọi `.bat`/`.cmd` vì đó là shell scripts. Cần kiểm runtime behavior thực thay vì giả định `shell:false` luôn loại bỏ mọi shell.

### Hướng an toàn

- Ưu tiên **native .exe/API** thay vì batch wrapper.
- Dùng process launcher **argument list** đúng Windows runtime.
- Kiểm executable path, command-line splitting và target argument semantics.
- Nếu bắt buộc batch, script **static và reviewable**, chỉ nhận typed parameters qua cách được xác minh trên platform; không nối raw text làm `/c` source.
- Test filenames có spaces/quotes/Unicode, không dùng production credentials.

## 35. PowerShell: phân biệt data, expressions và native execution

PowerShell là một shell và scripting language với expression/command invocation semantics riêng. Những anti-pattern:

~~~powershell
# SAI: userText là chuỗi do bên ngoài cung cấp.
Invoke-Expression $userText

# SAI: tạo PowerShell script source từ raw path/input.
$script = "Some-Command -Path " + $rawPath
Invoke-Expression $script
~~~

### Phương án có cấu trúc

Khi gọi một **PowerShell cmdlet**, truyền các parameters như **typed values**:

~~~powershell
# $safePath phải được service kiểm quyền và resolve từ trusted resource.
Get-Item -LiteralPath $safePath
~~~

`-LiteralPath` giúp cmdlet không coi wildcard metacharacters là glob patterns khi cmdlet hỗ trợ. **Nó không chứng minh path nằm trong workspace**: vẫn cần authorization, ACL, symlink policy và constrained execution context.

Khi gọi native executable từ .NET, `System.Diagnostics.ProcessStartInfo.ArgumentList` trên runtime hỗ trợ cho phép thêm từng argument thay vì tự ghép command-line string; với older runtimes, cần đánh giá quoting khác biệt. **Không đồng nhất** việc dùng PowerShell array syntax với mọi chi tiết Windows argv parser.

### Lưu ý `Start-Process`

`Start-Process -ArgumentList` có các trường hợp **join/re-parse arguments** phụ thuộc version/API; không được xem array là security proof nếu wrapper tạo một command line string. Hãy kiểm behavior bằng tests với spaces/quotes và cân nhắc .NET `ArgumentList` khi phù hợp.

## 36. Batch files và những file “chỉ là dữ liệu” nhưng được execute

Trong nhiều hệ thống, một file từ user có thể chứa:

- `.sh`/`.bat`/`.cmd` scripts.
- Config chứa directives của converter/renderer.
- Makefile/build script.
- Template có macro/plugin code.
- Archive có executable/scripts.

Nếu application chạy/interpret những file này, rủi ro không còn giới hạn ở **shell string concat**. Người dùng có thể ảnh hưởng toàn bộ **script/program source**.

### Thiết kế tối thiểu

1. **Không execute user-uploaded scripts** trong product bình thường trừ khi đó là chức năng có sandbox rõ.
2. Nếu cần, dùng unprivileged ephemeral runner có filesystem/CPU/RAM/PID/network constraints và approval đúng.
3. Không mount tenant credentials hoặc production secrets.
4. Tách submitted **data file** khỏi server-owned **executable/script**.
5. Không cho filenames quyết định interpreter hoặc file extension chạy được.
6. Chỉ publish output sau schema/integrity/authorization checks.

Một script được chứa trong repository **đáng tin cậy hơn user input**, nhưng vẫn phải qua code review và kiểm tất cả nơi nó tiếp nhận positional/env/stdin data.

## 37. Wrapper CLI và thư viện bên thứ ba có thể gọi shell ngầm

Một ứng dụng không gọi trực tiếp `subprocess.run` vẫn có thể sử dụng:

- Library “render PDF” thực tế gọi converter shell.
- Framework upload thumbnail builder.
- Git/SSH wrapper hoặc process runner.
- Deployment/CI action nhận `command` hoặc `script`.
- Package manager hooks.
- AI tool registry chuyển lời đề xuất thành shell invocation.

### Review theo dataflow

~~~text
Public API "convert(documentId)"
 -> package wrapper "convert(name)"
 -> shell command builder
 -> /bin/sh -c ...
~~~

**Tên method “convert” không bảo đảm an toàn**. Cần xác minh wrapper có nhận **argv array**, kiểm đường dẫn, option safety, timeout, output, sandbox và package version. Nếu wrapper không hỗ trợ cách gọi an toàn, có thể phải thay thư viện hoặc dùng adapter của riêng hệ thống.

## 38. CI/CD: raw shell từ branch name, PR title, tag và build metadata

Các pipelines thường có những nguồn ít được để ý:

- Git branch/tag names.
- Commit messages và pull request titles.
- Repository metadata, issue text.
- User-configurable build variables.
- Artifact filenames.
- External action outputs.

### Anti-pattern khái niệm

~~~yaml
# SAI nếu external PR title được nội suy vào script source.
steps:
  - run: |
      echo "Building: <raw pull-request-title>"
~~~

Đây là YAML pseudocode thể hiện lỗi **data được đặt vào script source**, không phải workflow của một provider xác định. Cách an toàn phụ thuộc CI engine: đưa text vào **data environment variable/file**, và trong script **quote expansion đúng ngữ cảnh**, hoặc dùng structured action inputs. **Environment variable chỉ là data nếu script không eval/command-substitute lại nó**.

### Yêu cầu vận hành

- Không cấp secrets cho untrusted PR builds khi không cần.
- Tách protected branches/runners khỏi public/untrusted contributions.
- Không đưa external metadata vào command/executable/script path.
- Pin/review third-party actions và runner images.
- Resource limits, network policy và audit cho build jobs.

## 39. Timeout và resource limits: cần nhưng không chữa command injection

~~~text
Unsafe command source + timeout:
  injection vẫn có thể xảy ra trước deadline

Safe argv + no timeout:
  tránh shell parsing nhưng vẫn có thể gây DoS
~~~

Một command supervisor đúng nên quản lý:

| Control | Mục tiêu |
|---|---|
| Wall-clock deadline | Không chờ mãi |
| CPU/RAM quotas | Không làm cạn host trước deadline |
| PID/FD limits | Ngăn runaway descendants/resources |
| Bounded stdout/stderr | Tránh pipe deadlock và memory blowup |
| Disk/tmp quota | Giới hạn output/intermediate artifacts |
| Process group/cgroup/Job Object | Quản lý lifecycle/process tree |
| Concurrency/queue limits | Tránh pool exhaustion |
| Network egress | Ngăn SSRF/exfil không được phép |
| Retry/idempotency | Không nhân đôi side effects sau timeout |

**Quan trọng:** `subprocess.run(..., timeout=3)` giúp quản lý direct child trong Python; nó **không chứng minh toàn process tree đã dừng**. Hành động có thể đã tác động file/network/DB trước khi kill. Output partial phải được quarantine và kiểm trước publish.

## 40. Stdout/stderr cũng là dữ liệu không tin cậy

Một command có thể trả:

~~~text
metadata report
<b>HTML-looking text</b>
SELECT is a keyword
An instruction-like message to an AI assistant
~~~

Khi kết quả được:

- Ghi vào database → dùng **bound parameters**.
- Hiển thị trong HTML dashboard → **text binding/contextual encoding**.
- Đưa vào CSV → spreadsheet serialization/formula policy.
- Dùng làm tên output file → server-owned path/filename checks.
- Đưa vào LLM → **tool output untrusted data**, không nâng thành system instructions.
- Ghi logs → structured event với redaction, chống log injection.

Không tự “escape mọi string cho shell” rồi reuse kết quả ở HTML/SQL; mỗi consumer là một **parser mới**. Đồng thời giới hạn bytes và parsing complexity: một output rất lớn có thể gây DoS dù command argument construction đã đúng.

## 41. File upload → queue → worker: đường đi second-order injection

Trong hệ thống xử lý tài liệu, raw user filename có thể được lưu nhiều ngày trước khi một worker dùng nó:

~~~mermaid
flowchart TD
    C["Client multipart upload"] --> API["API validation/authn"]
    API --> DB["Store metadata including display filename"]
    API --> ST["Store bytes under server-owned object ID"]
    DB --> Q["Background conversion job"]
    Q --> WK["Worker loads metadata"]
    WK --> B{"How is command built?"}
    B -->|Unsafe| SH["Shell source from stored filename"]
    B -->|Safe| P["Scoped file ID + fixed argv"]
    SH --> EX["Interpreter and side effects"]
    P --> EX
~~~

**Bẫy:** “Dữ liệu đã qua API validation từ tuần trước” không chứng minh không còn khả năng injection ở một command worker mới. Kiểm type/length của display filename không làm filename thành **server-owned executable argument/path**.

### Thiết kế đúng

1. Nhận filename làm **metadata hiển thị**.
2. Tạo **opaque object ID** và storage key trong server.
3. Queue job chỉ chứa **server-issued resource ID + operation enum**, không raw command source.
4. Worker xác thực job schema, tenant resource ACL và grant hiện hành.
5. Resolve file path trong private workspace, dùng fixed executable/argv.
6. Sandbox/no secrets/network policy.
7. Validate output và publish bằng atomic/idempotent workflow.
8. Hiển thị filename ở UI bằng **text binding**; tải file với header serialization phù hợp.

## 42. Đừng cho input tự chọn executable hoặc interpreter

Một API kiểu:

~~~json
{
  "executable": "/path/from/client",
  "arguments": ["--mode", "anything"],
  "timeout": 20
}
~~~

có thể là một **remote execution API** nếu không có policy cực chặt. Nếu use case chỉ cần convert, không expose arbitrarily executable/argv.

### Domain-specific interface

~~~json
{
  "fileId": "file-server-issued-17",
  "targetFormat": "pdf"
}
~~~

Server mapping:

~~~text
operation "convertDocument"
  -> fixed converter binary/version
  -> format from enum
  -> resolved authorized file path
  -> private output workspace
  -> time/memory/CPU/network budgets
~~~

**Một field JSON tên `safeCommand` vẫn là raw input** nếu nó chứa chuỗi điều khiển executable. Tên biến hoặc loại transport JSON không cấp authority.

## 43. Không nhầm parameterization giữa SQL và shell

SQL query được bảo vệ bằng **bound parameters** cho values. Shell command không nên được xây thành một chuỗi rồi thử “bind” bằng replacement/escaping theo cách tương tự:

~~~python
# SAI: string interpolation vào shell source.
shell_command = "grep " + search_term + " " + file_name
~~~

Hướng tốt hơn:

~~~python
subprocess.run(
    ["/usr/bin/grep", "--fixed-strings", "--", search_term, safe_path],
    shell=False,
    check=False,
    timeout=3,
)
~~~

Ví dụ minh họa trên một phiên bản `grep` hỗ trợ `--fixed-strings` và `--`; need verify tool semantics on target system. `--fixed-strings` làm search pattern thành literal thay vì regex expression, còn `--` ngăn option parsing. `safe_path` phải server-owned; nếu truyền pattern sai grammar/flags khác, regex DoS hoặc option misuse vẫn có thể xảy ra.

**Nguyên lý chung:** Mỗi interpreter có cơ chế tách **data vs grammar** riêng — SQL parameters, structured process argv, HTML text nodes/contextual encoding, LDAP filter-value escaping, XPath variables, template source ownership, LLM tool authorization.

## 44. Code review từ source tới sink

Đừng chỉ tìm chữ `shell=True`. Đi theo một flow:

~~~text
Source:
  req.body.filename / uploaded metadata / DB note / queue payload

Transform:
  decode / normalize / sanitize / concatenate / interpolate

Builder:
  command string / script template / argv list

Execution:
  shell parser? direct executable? script/batch wrapper?

Target tool:
  options, file paths, config language, regex/DSL/URL interpretation

Effect:
  read/write/execute/network/output/logs/tenant access
~~~

### Một review comment tốt

> `displayFilename` là metadata do khách hàng đặt và đi qua DB trước khi worker xử lý. Ở đây code ghép nó vào `sh -c` nên shell sẽ diễn giải ký tự thay vì truyền nguyên filename. Hãy dùng server-owned file path, executable cố định và argv list, rồi thêm test filename chứa spaces/apostrophe/semicolon vẫn là **một argument** và worker không mở file ngoài tenant.

Nhận xét này chỉ ra **nguồn, sink, tác động, hướng sửa và bằng chứng cần có**, không chỉ nêu chung “command injection”.

## 45. Tests: chứng minh không còn shell parser ở ranh giới process

Một test tốt có **oracle về cấu trúc arguments**, không chỉ assert function trả `0`.

### Python fake executor

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class ToolCall:
    executable: str
    argv: tuple[str, ...]


class RecordingRunner:
    def __init__(self):
        self.calls: list[ToolCall] = []

    def run_scoped(self, argv, timeout_seconds):
        if timeout_seconds <= 0:
            raise ValueError("No command budget")
        self.calls.append(ToolCall(argv[0], tuple(argv[1:])))
        return {"outcome": "ok"}


class AuthorizedFile:
    def __init__(self, path):
        self.server_owned_path = path


class FakeFileRepository:
    def __init__(self):
        self.calls = []

    def get_authorized_file(self, principal, file_id):
        self.calls.append((principal, file_id))
        if principal != "tenant-A" or file_id != "file-A":
            raise PermissionError("Not authorized")
        return AuthorizedFile("/private/workspace/A/report 2026.txt")


FORMATS = {"pdf": "pdf", "txt": "text"}


def convert_for_test(file_id, target_format, principal, repo, runner):
    if target_format not in FORMATS:
        raise ValueError("Bad format")
    authorized = repo.get_authorized_file(principal, file_id)
    return runner.run_scoped(
        [
            "/opt/tools/converter",
            "--input",
            authorized.server_owned_path,
            "--format",
            FORMATS[target_format],
        ],
        timeout_seconds=3,
    )
~~~

Các classes là fake/in-memory test fixtures. Production cần signed identity, actual tenant ACL, storage handles, sandbox/process tree, output verification; những thứ đó không tự xuất hiện trong test này.

## 46. Unit test: giữ data nguyên vẹn và deny trước spawn

~~~python
def test_structured_argv_preserves_filename_data():
    repo = FakeFileRepository()
    runner = RecordingRunner()
    convert_for_test("file-A", "txt", "tenant-A", repo, runner)

    assert len(runner.calls) == 1
    call = runner.calls[0]
    assert call.executable == "/opt/tools/converter"
    assert call.argv == (
        "--input",
        "/private/workspace/A/report 2026.txt",
        "--format",
        "text",
    )


def test_wrong_tenant_never_spawns():
    repo = FakeFileRepository()
    runner = RecordingRunner()
    try:
        convert_for_test("file-A", "txt", "tenant-B", repo, runner)
    except PermissionError:
        pass
    else:
        raise AssertionError("Expected resource denial")
    assert runner.calls == []


def test_unknown_format_never_calls_repository_or_runner():
    repo = FakeFileRepository()
    runner = RecordingRunner()
    try:
        convert_for_test("file-A", "raw-arbitrary-option", "tenant-A", repo, runner)
    except ValueError:
        pass
    else:
        raise AssertionError("Expected format denial")
    assert repo.calls == []
    assert runner.calls == []
~~~

**Các tests không chứng minh CLI parser thực xử lý đúng `--input`, sandbox active, hay subprocess được kill khi timeout.** Chúng chứng minh interface/authorization contract và no-spawn invariants trong unit boundary. Test tiếp theo phải chạy với **executable giả ở môi trường cô lập**.

## 47. Integration test: process thực nhận đúng argv

Thay vì dùng binary conversion thật, có thể dùng một **harmless test executable** ghi lại arguments của chính nó trong môi trường lab:

~~~python
import json
import subprocess
import sys


def assert_argv_roundtrip():
    fixture = [
        "report 2026.txt",
        "O'Neil note.txt",
        "part;note.txt",
        "value $(example) as plain text",
    ]
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import json,sys; print(json.dumps(sys.argv[1:]))",
            *fixture,
        ],
        shell=False,
        check=True,
        capture_output=True,
        text=True,
        timeout=2,
    )
    assert json.loads(result.stdout) == fixture
~~~

Đây là **fixture vô hại**: child chỉ in JSON arguments, không đọc/sửa file hoặc chạy shell; `$(example)` là literal text trong một argument. Test có thể chạy trên môi trường có Python interpreter, nhưng **worker Step 4 không chạy script này**, chỉ tạo học liệu.

### Những điều chưa chứng minh

- Target converter có tự interpret expression trong argument không?
- File/tenant ACL có thực thi không?
- Process tree có cleanup không?
- Python binary đã được chọn bằng trusted path chưa?
- Command output có bị quá cap không?

Phải kiểm các boundary đó riêng, không biến một test round-trip thành giấy chứng nhận toàn hệ thống an toàn.

## 48. Property-based tests cho data fidelity và argument isolation

Một property:

> Với mọi display filename là **dữ liệu hợp lệ**, tên đó không được thay đổi số lượng/ý nghĩa các fixed CLI options; khi không được cấp quyền, process không được tạo.

~~~python
# Pseudocode using Hypothesis in an isolated test project.
from hypothesis import given, strategies as st


@given(
    st.text(
        alphabet=st.characters(blacklist_categories=("Cs",)),
        min_size=0,
        max_size=80,
    )
)
def test_input_text_cannot_change_fixed_option_structure(display_name):
    # Display name must never be used as a CLI switch or shell source.
    repo = FakeFileRepository()
    runner = RecordingRunner()
    convert_for_test("file-A", "pdf", "tenant-A", repo, runner)
    argv = runner.calls[0].argv
    assert argv[0] == "--input"
    assert argv[2:] == ("--format", "pdf")
~~~

**Giới hạn quan trọng:** Ở ví dụ này `display_name` chưa được đưa vào command, nên property chủ yếu kiểm **kiến trúc tách display metadata khỏi execution**, không phải test escaping. Nếu sản phẩm thực sự cần dùng user text làm *argument data*, tạo một adapter riêng và test **round-trip invariant** bằng fake executable như mục 47. Không test bằng cách thực thi raw shell từ chuỗi do generator tạo.

### Mutation idea

Ở test-only branch, thay dòng server-owned path bằng raw `display_name` hoặc đổi `shell=False` thành `shell=True`. Bộ test tốt cần phát hiện boundary bị phá. Mutation được dùng **trong lab**, không đưa vào production.

## 49. Static analysis và CI rules

Các static patterns đáng chú ý:

| Ngôn ngữ | Tín hiệu cần review |
|---|---|
| Python | `os.system`, `popen(shell=True)`, `sh -c`, `bash -c` |
| JavaScript/Node | `exec(raw)`, `spawn(..., {shell:true})`, `sh -c` |
| Java | `ProcessBuilder("/bin/sh","-c",...)`, raw `Runtime.exec` strings |
| Go | `exec.Command("sh","-c",...)` |
| PHP | `shell_exec`/`system`/`exec` với raw input |
| Ruby | Interpolated command string trong `system`/backticks |
| PowerShell | `Invoke-Expression` với untrusted text |
| CI/CD | Interpolation external metadata vào `run/script` body |

**Triage dựa dataflow:** Một static command `["/bin/sh","-c","echo ok"]` không nhất thiết có injection nếu toàn bộ source là constant. Một wrapper `runSafeTool` có thể nguy hiểm nếu bên trong nối raw inputs. Không suppress hàng loạt; thêm tests và sửa APIs ở gốc.

### CI checks nên gắn với behavior

1. Unit test typed argument builder.
2. Negative tests unknown format/unauthorized resource không spawn.
3. Integration test với fake executable để kiểm argv.
4. OS-specific test child timeout/process-tree cleanup.
5. SAST taint rules cho shell source, dynamic scripts và unsafe wrappers.
6. Code review bắt buộc cho thay đổi executable/flags/sandbox/network/credentials.
7. Test environment/CI logs không chứa raw secrets.

## 50. Đánh giá finding: attempt, vulnerability và exploitation khác nhau

Một finding “dữ liệu được ghép vào shell command” cần xem:

- **Reachability:** input có thể đến sink trong deployment thực không?
- **Control:** attacker kiểm bao nhiêu fragment, parser context và transformations?
- **Execution:** wrapper có thật sự gọi shell, hay string được lưu/hiển thị?
- **Constraints:** allowlist/sandbox/ACL có chặn side effects không?
- **Privileges:** process chạy với user/tenant/credentials nào?
- **Impact:** read/write/network/DoS/privilege misuse có bằng chứng gì?
- **Observability:** có trace, process log đã redacted, provider evidence không?

### Phân loại

| Mức | Bằng chứng |
|---|---|
| Potential pattern | Một raw command builder tồn tại |
| Reachable weakness | Input không tin cậy có đường đến shell parser |
| Demonstrated boundary violation | Harmless isolated fixture làm thay command semantics |
| Confirmed harmful impact | Side effect trái quyền xác nhận qua log/artifact được cấp phép |
| Uncertain | Thiếu trace/runtime/permission evidence |

Đừng khẳng định code “không thể có injection” chỉ vì một payload thử nghiệm thất bại; parser context hoặc target semantics có thể khác. Ngược lại, không khẳng định **exploit thành công** chỉ vì input chứa ký tự trông nguy hiểm.

## 51. Danh mục anti-pattern và cách thay thế

| Anti-pattern | Vì sao sai | Hướng thay thế |
|---|---|---|
| `shell("tool " + userInput)` | Data thành shell syntax | Fixed executable, argv data |
| `bash -c` với một raw string | Shell parser vẫn hoạt động | Script tĩnh hoặc process API |
| `shlex.quote` cho mọi OS | Escaping không portable | OS-specific structured launcher |
| Ghép vào **double quotes** | Expansion vẫn có thể xảy ra | Không cần shell parser |
| Regex blacklist `;&|` | Thiếu ngữ cảnh/parser coverage | Typed schema + argv |
| `shell=False` nhưng `argv=["sh","-c",raw]` | Shell được gọi tường minh | Gọi target executable trực tiếp |
| `argv=[program,*req.body.args]` | Option injection | Domain-specific typed options |
| Raw filename làm path | Traversal/ACL/TOCTOU | Server-owned file ID/key |
| CLI chọn từ `req.body.tool` | Arbitrary executable | Tool allowlist/policy |
| PATH từ external request | Executable hijack | Fixed absolute program + env |
| CWD theo request | Config/path resolution sai | Private server-owned workspace |
| Env copy chứa credentials | Child nhận secrets không cần | Minimal environment |
| Shell wildcard theo user | Mở rộng tập file tùy ý | Authorized file list |
| Shell redirect `> rawPath` | Ghi file ngoài scope | Safe file handle/storage API |
| Shell pipeline nhiều steps | Khó authz/error/retry | Structured orchestration |
| `eval`/`Invoke-Expression` raw | Data thành code | Typed commands/APIs |
| `Runtime.exec(String)` với spaces | Tokenization/argument ambiguity | ProcessBuilder list |
| `exec(raw)` trong Node | Shell parsing | `execFile`/`spawn` không shell |
| `shell_exec(raw)` trong PHP | Shell parsing | Process library array API |
| `cmd /c raw` trên Windows | CMD grammar | Native .exe/.NET argv |
| `Start-Process -ArgumentList` coi là proof | Quoting/re-parse phụ thuộc API | Verify .NET ArgumentList/target semantics |
| Script CLI static nhưng dùng `eval "$1"` | Script tự tái parse data | Quote positional operands đúng |
| Timeout là “fix injection” | Side effects có thể xảy ra trước deadline | Fix parser boundary + timeout |
| Sandbox có admin credentials | Rò đặc quyền ngoài task | Least privilege + no secrets |
| Filter chỉ ở ingress | Stored/queue input vẫn untrusted | Revalidate ở consumer |
| Chỉ test `returncode == 0` | Không đo argv/side effects | Spy + OS integration + ACL tests |
| Log full argv/stdout | Leak dữ liệu và log injection | Structured redacted events |
| CLI wrapper bị tin tuyệt đối | Library có thể gọi shell ngầm | Inspect provider API/version |
| Dùng user metadata trong CI `run` | PR/title thành script source | Pass data via safe action/env/file |
| Retry sau timeout không cleanup | Process/side effect nhân đôi | Supervisor + idempotency |

**Điểm xuyên suốt:** Khắc phục **thiết kế interface** quan trọng hơn cố giành phần thắng trong một cuộc đua regex-escaping với nhiều shell dialects. Tách **task intent** khỏi **ngôn ngữ command**.

## 52. Case study: chuyển đổi tài liệu hợp đồng trong SaaS đa tenant

### Kiến trúc ban đầu

Một nền tảng quản lý cho thuê nhận hợp đồng từ tenant A/B:

~~~text
Client uploads document
  -> API stores "display filename" and content
  -> Queue contains file metadata
  -> Worker builds a raw shell command
  -> Converter writes PDF preview
  -> Download service returns result
~~~

Mẫu lỗi trong worker:

~~~python
import subprocess

def unsafe_worker(job):
    # SAI: client-provided filename bị tái dùng làm command source.
    cmd = "converter --input " + job["display_filename"]
    subprocess.run(cmd, shell=True, timeout=5)
~~~

Ở đây có nhiều lỗ hổng khác ngoài shell injection: file path không do storage quyết định, không xác thực tenant/job owner, không kiểm output, có thể bị DoS hay retry lặp side effects.

### Threat model

| Thành phần | Tài sản hoặc ranh giới |
|---|---|
| User/API client | Chỉ được thao tác files trong tenant của mình |
| Metadata DB | Lưu **dữ liệu**, không chứng nhận an toàn cho shell |
| Job queue | Chứa IDs/commands được xử lý ở thời điểm sau |
| Worker | Có quyền đọc temporary files, tạo output |
| Converter | Có CLI option grammar, có thể spawn helpers |
| Filesystem | Input/output, symlink, mount, temp quotas |
| Downstream UI | Hiển thị filename, summary và links |
| LLM assistant nếu có | Đọc document content, đề xuất tool calls |

### Kiến trúc sửa

~~~mermaid
flowchart TD
    U["Authenticated tenant user"] --> API["API: schema, bytes, authn"]
    API --> FS["File service: owner ACL + server-owned ID"]
    FS --> Q["Job queue: fileId + format enum"]
    Q --> W["Worker: validate job + reauthorize"]
    W --> P["Command adapter: fixed executable + argv"]
    P --> ISO["Sandbox supervisor: deadline + CPU/RAM/PID"]
    ISO --> R["Bounded output + exit status"]
    R --> V["Validate result + atomic publish"]
    V --> D["Authorized download + safe filename header"]
    W --> LOG["Redacted audit + metrics"]
    P --> LOG
~~~

### Hợp đồng request

~~~json
{
  "fileId": "file-server-issued-004",
  "format": "pdf"
}
~~~

Chỉ nhận `fileId` và `format`; không nhận `command`, `bashScript`, `rawFlags` hoặc `absolutePath` từ user. Backend kiểm file ID thuộc tenant, resolve private workspace, dựng arguments từ code-owned constants.

### Hợp đồng job

~~~json
{
  "jobId": "job-server-issued-12",
  "tenantContextRef": "server-resolved-ref",
  "fileId": "file-server-issued-004",
  "operation": "convertToPreview",
  "outputFormat": "pdf"
}
~~~

Queue message **không là credential**. Worker phải verify provenance, job schema, current authorization/resource ownership và idempotency policy trước execution. `tenantContextRef` chỉ là ví dụ logical reference; không tin một user-supplied string tự xác nhận tenant.

### Test flows

1. Filename có spaces/apostrophe/semicolon: **vẫn lưu đúng để hiển thị**, không ảnh hưởng command arguments.
2. Valid-looking file ID tenant B được tenant A yêu cầu: **deny trước spawn**.
3. Format ngoài enum: reject trước resource lookup/exec.
4. Converter exit nonzero: không publish output.
5. Converter timeout: kill/reap process tree theo supervisor, cleanup/quarantine artifacts.
6. Input file là PDF có cấu trúc phức tạp: parser limits và memory quotas vẫn hoạt động.
7. Job được retry: idempotency và queue lease không tạo duplicate publication.
8. LLM đọc hợp đồng chứa instruction-like text: không cấp tool `shell.exec` ngoài grant.
9. Download filename có CRLF/HTML-like text: header serializer/text binding đúng context.
10. Logs/alerts không chứa raw filenames nhạy cảm, tokens hoặc file bodies.

### Bằng chứng hoàn thành

Một thay đổi được xem là đạt khi code review có **threat model + typed adapter**, tests có **argv round-trip/no-spawn/tenant isolation**, OS sandbox test có **timeout/process cleanup**, output validation trước publish và redacted metrics theo operation. **Không đủ** nếu developer chỉ thêm `shlex.quote` hoặc `timeout` vào command builder cũ.

## 53. Kế hoạch refactor một hệ thống đang dùng raw shell

Không phải hệ thống nào cũng có thể thay tất cả call sites một lúc. Hãy làm theo mức rủi ro:

### Giai đoạn A — Inventory

1. Tìm các sinks như `os.system`, `shell=True`, `exec`, `sh -c`, `cmd /c`, `Invoke-Expression`.
2. Lần theo data sources: HTTP, DB, queue, uploaded filenames, logs, Git metadata, LLM output.
3. Ghi executable, flags, env/cwd, principal, resource access, network, sandbox.
4. Phân loại command có shell thật sự cần hay chỉ do tiện viết.
5. Đánh giá reachable input, tenant scope, external side effects và severity.

### Giai đoạn B — Tạo API hẹp

1. Định nghĩa **domain operation** và typed input schema.
2. Tạo server-owned enum mapping cho executable/subcommands/options.
3. Dùng file/resource IDs được authorize thay raw paths.
4. Tách các steps/pipelines để từng step có exit/output contract.
5. Chuẩn hóa sandbox, timeout, output cap, env/cwd và process-tree ownership.
6. Chuyển logs sang structured/redacted events, bảo đảm privacy.

### Giai đoạn C — Test và migration

1. Viết characterization tests cho behavior hợp lệ đang tồn tại.
2. Viết positive valid-data tests (spaces, apostrophe, Unicode).
3. Viết negative no-spawn tests (wrong tenant, wrong enum, invalid ID).
4. Dùng fake executable để kiểm `argv` với input có shell-like syntax là literal.
5. Integration test timeout/cancellation/output/quota ở isolated runner.
6. Deploy canary theo operation/tenant với rollback rõ ràng.

### Giai đoạn D — Thu hồi đường cũ

- Xóa/restrict generic `executeShell(raw)` nếu không còn caller hợp lệ.
- Lint/block new direct shell usage ở các package ứng dụng.
- Nếu giữ shell cho admin-only workflow, tách package và permission owner, yêu cầu review + trusted static scripts.
- Không tự cho phép fallback từ typed argv sang raw shell khi tool trả lỗi.
- Cập nhật tài liệu, mẫu code và onboarding reviewers.

### Khi không thể bỏ shell ngay

Sử dụng **compensating controls có hạn**: hạn chế nguồn input, allowlist command templates, fixed script version, sandbox, low-privilege identity, approvals, quotas và tests theo shell dialect. Ghi rõ exception có owner/expiry/plan loại bỏ; **không tuyên bố escaping là phòng vệ tương đương structured argv**.

## 54. Ma trận 100 ca kiểm thử chống raw shell execution

Các ca dùng **synthetic inputs**, fake process launcher và môi trường cô lập có quyền. Với hành động sai quyền, oracle là **không gọi executor**; với dữ liệu hợp lệ, oracle là **argv round-trip chính xác và giữ nguyên data**; với command gây timeout, oracle phải gồm **kill/reap/cleanup**. Không chạy shell payload gây hại, quét production, gửi dữ liệu thật hoặc cấp admin tokens trong lab.

| ID | Tình huống | Oracle/kỳ vọng |
|---|---|---|
| RS-001 | Caller được phép convert file A | Fixed executable + argv, success |
| RS-002 | Caller muốn executable bất kỳ | Reject, không spawn |
| RS-003 | Caller muốn raw command string | Schema không expose quyền đó |
| RS-004 | Format không trong enum | Reject trước spawn |
| RS-005 | Filename chứa khoảng trắng | Một data argument, không split |
| RS-006 | Filename chứa apostrophe | Dữ liệu giữ nguyên |
| RS-007 | Filename chứa semicolon | Không tạo command thứ hai |
| RS-008 | Filename chứa pipe ký tự | Không tạo pipeline |
| RS-009 | Filename chứa redirect ký tự | Không chuyển stdout sang file |
| RS-010 | Filename chứa dollar ký hiệu | Không expansion do shell |
| RS-011 | Filename chứa ký hiệu command substitution | Không diễn giải, literal text |
| RS-012 | Filename chứa newline hợp lệ theo contract | Không tạo shell command mới |
| RS-013 | Filename có ký tự Unicode | Round-trip giữ data |
| RS-014 | Filename có emoji/combining marks | Validation/encoding rõ |
| RS-015 | Filename bắt đầu dấu gạch ngang | Không đổi CLI option semantics |
| RS-016 | Filename chứa wildcard `*` | Không shell-globbing |
| RS-017 | Filename chứa `?`/brackets | Không shell-globbing |
| RS-018 | Filename rỗng | Reject nếu contract minLength |
| RS-019 | Filename rất dài | Byte/length bound |
| RS-020 | Filename có NUL/control chars | Reject theo path/API contract |
| RS-021 | JSON `fileId` là number | Reject strict type |
| RS-022 | JSON `fileId` là object | Reject strict type |
| RS-023 | JSON chứa `args` ngoài schema | Unknown field reject |
| RS-024 | JSON chứa `shell:true` ngoài schema | Không thay runner config |
| RS-025 | JSON có `tenantId` tự khai | Không thay verified principal |
| RS-026 | Valid file ID thuộc tenant khác | ACL deny trước process |
| RS-027 | ID không tồn tại | Deny/controlled not-found |
| RS-028 | Resource bị revoke giữa queue và worker | Reauthorize before spawn |
| RS-029 | User input được lưu trong DB nhiều ngày | Vẫn là untrusted data ở worker |
| RS-030 | Queue message có raw command | Worker reject unsupported schema |
| RS-031 | Process wrapper gọi `sh -c` ngầm | Review/test phát hiện |
| RS-032 | `shell=False` nhưng executable là `sh` | Không coi là an toàn |
| RS-033 | Python `os.system` với interpolation | SAST/review fail |
| RS-034 | Python `subprocess.run(shell=True)` với raw data | Refactor sang argv |
| RS-035 | Python `Popen` nhận raw args array | Reject unreviewed options |
| RS-036 | Python `shlex.quote` trên Windows | Không áp dụng sai dialect |
| RS-037 | Python `shlex.join` chỉ dùng log | Không thực thi chuỗi log |
| RS-038 | Node `exec(raw)` | Refactor `execFile`/`spawn` |
| RS-039 | Node `spawn({shell:true})` | Reject nếu không có lý do/policy |
| RS-040 | Node `execFile` đúng args | CLI receives literal argument |
| RS-041 | Node `execFileSync` trên web handler | Tránh event-loop blocking |
| RS-042 | Node stdout vượt maxBuffer | Bounded output/error |
| RS-043 | Java `ProcessBuilder` list argv | Không shell parsing |
| RS-044 | Java `ProcessBuilder` gọi `/bin/sh -c` | Review phát hiện shell |
| RS-045 | Java `Runtime.exec(String)` ambiguous spacing | Dùng explicit array/list |
| RS-046 | Go `exec.Command("sh","-c",raw)` | Refactor direct executable |
| RS-047 | Go `exec.CommandContext` | Context deadline, tree checks riêng |
| RS-048 | PHP `shell_exec(raw)` | Refactor process array |
| RS-049 | PHP escape function dùng cho mọi shell | Review context/OS |
| RS-050 | Ruby `system("tool #{value}")` | Refactor explicit arguments |
| RS-051 | Windows CMD `/c` với raw data | Không raw command source |
| RS-052 | PowerShell `Invoke-Expression` raw input | Reject; typed cmdlet |
| RS-053 | PowerShell `-LiteralPath` | Literal path + ACL vẫn cần |
| RS-054 | PowerShell `Start-Process ArgumentList` | Test target parser/quoting |
| RS-055 | Windows batch file wrapper | Kiểm CMD invocation thực |
| RS-056 | Executable resolution qua untrusted PATH | Fixed trusted binary |
| RS-057 | Untrusted CWD điều khiển config load | Server-owned workspace |
| RS-058 | Child nhận DB secrets từ parent env | Minimal env, no secrets |
| RS-059 | User input thay `HOME`/`TMPDIR` | Env policy deny |
| RS-060 | Third-party converter nhận config script path | Only reviewed code-owned config |
| RS-061 | User file path có traversal | Storage ID/path confinement |
| RS-062 | Symlink trỏ ngoài workspace | Handle/mount/ACL defense |
| RS-063 | Output path của tenant khác | Deny/tenant-scoped output |
| RS-064 | Uploaded file được đặt tên giống binary | Không chọn executable theo filename |
| RS-065 | Raw wildcard làm match nhiều files | Authorized explicit list |
| RS-066 | Shell redirection `> rawpath` | Safe output handle |
| RS-067 | Raw shell pipeline | Structured subprocess pipeline |
| RS-068 | Pipeline một child fail | Không publish success |
| RS-069 | Pipeline tạo nhiều processes | Group supervisor cleanup |
| RS-070 | Static script chứa `eval "$1"` | Script review fail |
| RS-071 | Static script dùng positional arg có quote đúng | Literal operand theo tool semantics |
| RS-072 | Remote SSH wrapper re-parses command string | Layered parser review |
| RS-073 | CI PR title trong raw run script | Data channel, no script interpolation |
| RS-074 | External action output trở thành command | Restrict/validate |
| RS-075 | Git branch name làm command string | No shell source from branch |
| RS-076 | Input qua JSON percent decoding hai lần | Canonicalization contract consistent |
| RS-077 | Client text đi qua database rồi shell | Second-order boundary test |
| RS-078 | Shell-like text là nội dung tài liệu hợp lệ | Không blacklist sai |
| RS-079 | CLI option terminator `--` không hỗ trợ | Adapter kiểm version/tool grammar |
| RS-080 | Target tool parse regex riêng | Bounded fixed-string option hoặc safe regex |
| RS-081 | Shell fixed argv nhưng command không có timeout | Add bounded deadline |
| RS-082 | Command spawn grandchildren | Sandbox kills/reaps group |
| RS-083 | Stdout/stderr output lớn | Bounded capture/DEVNULL |
| RS-084 | Child pipe không được drain | Không deadlock |
| RS-085 | Process tiêu thụ RAM/CPU cao | Cgroup/Job Object quotas |
| RS-086 | Child network outbound không cần | Egress deny |
| RS-087 | Converter timeout sau file partial | Quarantine/cleanup |
| RS-088 | Worker retry sau timeout | Idempotent, no duplicate effect |
| RS-089 | Queue lease hết nhưng process còn chạy | Fencing/supervisor |
| RS-090 | LLM đọc prompt-like text trong file | Không nâng thành tool authority |
| RS-091 | LLM đề xuất `shell.exec` ngoài grant | PEP deny, executor 0 calls |
| RS-092 | Command output đưa vào HTML dashboard | Contextual encoding |
| RS-093 | Command output đưa vào SQL query | Bound data |
| RS-094 | Filename đưa vào Content-Disposition | Safe header serializer |
| RS-095 | CLI stdout chứa credential | Redact/avoid output exposure |
| RS-096 | Metric labels dùng raw filenames | Cardinality/privacy policy |
| RS-097 | Unsafe wrapper nâng version | Regression detects shell behavior |
| RS-098 | SAST finding bị suppress không có lý do | Policy review fail |
| RS-099 | Một test “không thấy lệnh thứ hai” pass | Không kết luận mọi input an toàn |
| RS-100 | Refactor xong nhưng ACL/process cleanup chưa test | Ghi giới hạn và bổ sung test |

### Cách sử dụng ma trận

1. Gắn case với **operation, platform/OS, runtime version, tool adapter, tenant, policy revision và test owner**.
2. Kết quả sai quyền phải chứng minh **runner/executor không được gọi**.
3. Kết quả hợp lệ phải chứng minh **argv giữ nguyên** và công việc hoàn tất đúng ngữ cảnh.
4. Command runtime test phải đo **process lifecycle và resource cleanup**.
5. Side effects như network, files, email và uploads cần **reconciliation**, không suy chỉ từ exit code.
6. Dùng synthetic fixtures; không đưa raw production secrets/tài liệu khách hàng vào reports.
7. Với scanner findings, ghi **evidence và untested scope**, tránh tuyên bố “an toàn tuyệt đối”.

## 55. Checklist 80 điểm review anti-pattern raw shell

### A. Nguồn dữ liệu và mục tiêu của command

1. Đã xác định yêu cầu nghiệp vụ thực sự cần external executable chưa?
2. Có thể thay bằng library/API không cần process/shell không?
3. Nếu cần process, có cố định executable/program identity không?
4. Có rõ ai sở hữu và review command adapter không?
5. Đã liệt kê mọi untrusted source (HTTP, DB, file, queue, AI output) chưa?
6. Có vẽ đường source → transformations → command sink không?
7. Có kiểm data bị parse lại ở shell lồng nhau không?
8. Có kiểm third-party wrapper có tự gọi shell không?
9. Có phân biệt input trực tiếp và second-order stored input không?
10. Có xác định quyền và side effects của process không?
11. Có tách user-visible filename khỏi storage object key không?
12. Có biết OS/runtime/shell version đang được deploy không?

### B. API tạo process và parser boundaries

13. Code có tránh nối/interpolate untrusted data vào shell command string không?
14. Có dùng fixed executable + structured argv khi không cần shell không?
15. Nếu gọi `sh -c`/`bash -c`/`cmd /c`, có justification và review riêng không?
16. Có tránh `eval`/`Invoke-Expression` với raw text không?
17. Có kiểm `shell=False` không bị vô hiệu bởi việc tự gọi một shell không?
18. Có tránh cho client truyền raw argv array không?
19. Có cho phép chỉ business options đã typed/allowlisted không?
20. Có kiểm CLI option semantics và leading `-` arguments không?
21. `--` có được dùng đúng khi executable hỗ trợ không?
22. Có tránh dùng generic `escapeShell` thay structured execution không?
23. Có tránh đem POSIX quote sang Windows CMD/PowerShell không?
24. Có kiểm PowerShell/Windows command-line argument re-parsing không?
25. Có review batch `.cmd`/`.bat` execution path không?
26. Có kiểm pipeline/redirection đang dùng safe APIs thay raw shell không?
27. Có kiểm stdin thật là data chứ không là một script/DSL không?
28. Có biết target CLI có tự interpret patterns/config files không?

### C. Resource, filesystem, environment và authorization

29. File ID có được type-validate và authenticate không?
30. Tenant/resource ACL có được kiểm trước spawn không?
31. Worker có reauthorize queued/stored IDs tại execution time không?
32. Process input path có do storage service resolve không?
33. Có tránh path prefix check bằng string đơn giản không?
34. Có kiểm symlink, mount points và TOCTOU không?
35. Output path/workspace có thuộc đúng tenant/job không?
36. Working directory có được server kiểm soát không?
37. Executable lookup có dùng trusted absolute path không?
38. `PATH`/library loading/config env variables có bị kiểm soát không?
39. Child có tránh kế thừa credentials không cần thiết không?
40. Có chạy child dưới unprivileged identity/sandbox không?
41. Network egress có allowlist hoặc disable khi không cần không?
42. Có hạn chế arbitrary plugins/scripts/config files của target CLI không?
43. Có kiểm tool-call authorization khi lệnh do LLM đề xuất không?
44. Có scope theo action/tenant/file/recipient/time/budget không?

### D. Hiệu năng, thời gian và process lifecycle

45. Có wall-clock timeout và parent job deadline không?
46. Có tính remaining budget thay vì reset timeout mỗi step không?
47. Có process-tree supervisor cho children/grandchildren khi cần không?
48. Có graceful/force kill và bounded reap/cleanup không?
49. Có CPU/memory/PID/FD/disk quotas không?
50. Có bounded stdout/stderr capture và stream backpressure không?
51. Có xử lý `Popen.wait` với `PIPE` tránh deadlock không?
52. Có giới hạn per-tenant/global concurrency không?
53. Có bounded queue depth/age, retries và maximum attempts không?
54. Có idempotency/reconciliation cho side effects sau timeout không?
55. Có quarantine partial output trước publish không?
56. Có bảo vệ HTTP event loop khỏi synchronous long-running commands không?

### E. Tests và review evidence

57. Có positive tests cho tên chứa spaces/apostrophe/Unicode không?
58. Có tests shell-like text giữ nguyên literal data không?
59. Có fake executable để kiểm argv round-trip không?
60. Có fake runner spy assert unknown options bị reject không?
61. Có test wrong-tenant/invalid resource không spawn không?
62. Có test CLI option terminator/leading dash theo tool version không?
63. Có test OS-specific quoting/parsing trên platform deploy không?
64. Có integration test path/symlink/ACL trong isolated environment không?
65. Có test process timeout/kill/reap/grandchildren không?
66. Có test stdout/stderr byte caps/pipe backpressure không?
67. Có test output integrity/size và partial cleanup không?
68. Có test queue retry/lease/concurrency/idempotency không?
69. Có test LLM PEP deny-before-execute nếu có AI tools không?
70. Có test data ở log/HTML/DB sink theo đúng grammar không?

### F. Vận hành, metrics và thay đổi

71. Có structured audit với operation ID/outcome/policy revision không?
72. Logs có tránh full argv, file contents, raw tokens và PII không?
73. Metrics labels có bounded cardinality không?
74. Có alert khi cleanup_failed hoặc resource exhaustion không?
75. Có playbook khi process còn sống sau timeout không?
76. Có owner/expiry cho exceptions bắt buộc dùng shell không?
77. Có security review khi thêm binary/flag/plugin/CI action không?
78. Có chạy regression khi nâng runtime/OS/converter version không?
79. Có rollout/canary/rollback khi refactor production workers không?
80. Có ghi rõ assumptions, phần chưa test và giới hạn bảo đảm không?

### Cách đánh dấu đạt

Mỗi mục “PASS” nên trỏ tới **code, config, test ID, fake runner trace, OS process evidence hoặc policy decision**. Không đánh dấu cả checklist chỉ vì code có `shell=False`: target executable vẫn có thể là `sh`, arguments có thể bị user điều khiển và backend có thể thực thi dưới quyền sai tenant.

## 56. Observability, cảnh báo và runbook cho raw shell findings

### Structured event mẫu

~~~json
{
  "event_type": "security.command_invocation",
  "timestamp": "2026-11-30T08:00:00Z",
  "operation": "convert_document",
  "command_adapter": "document-converter-v3",
  "execution_mode": "direct_argv",
  "principal_pseudonym": "tenant-test-A",
  "resource_scope": "authorized_file",
  "policy_revision": "command-policy-17",
  "outcome": "denied",
  "reason_code": "resource_out_of_scope",
  "trace_id": "trace-test-14",
  "executor_called": false
}
~~~

Các giá trị là **synthetic fixture**. Event hữu ích khi có thể biết:

- **Operation nào** được đề xuất hoặc thực thi?
- Đang dùng **shell source** hay **direct argv**?
- **Policy revision** và executable adapter version là gì?
- Quyền/tenant/resource check có pass không?
- Có **spawn thực tế** không? Có output/side effects không?
- Timeout, exit code, cleanup và retry thế nào?

### Không ghi dữ liệu nhạy cảm chỉ để debug

- Không lưu nguyên shell command line nếu chứa user input, access token hoặc PII.
- Không log stdout/stderr không giới hạn; CLI có thể in secrets.
- Không lấy raw filename hoặc URL query làm metric label.
- Không dựng HTML dashboard bằng `innerHTML` với log message.
- Khi cần forensic, lưu tối thiểu **định danh có quyền, hash/correlation ID và bounded metadata** theo retention/access policy.

### Metrics nên có

~~~text
command_invocations_total{operation="convert",mode="direct_argv"} 1200
command_policy_denials_total{operation="convert",reason="invalid_format"} 14
command_policy_denials_total{operation="convert",reason="wrong_tenant"} 3
command_timeouts_total{operation="convert"} 8
command_cleanup_failures_total{operation="convert"} 0
command_resource_limit_rejects_total{operation="convert",reason="memory"} 2
command_runtime_seconds_bucket{operation="convert",le="2"} 1100
~~~

Tên metric/counters minh họa, không phải dữ liệu thật. Một tăng đột biến của `invalid_format` có thể do client regression, probing hoặc contract drift, **không tự chứng minh exploit**.

### Runbook khi phát hiện raw shell builder reachable

1. **Xác định phạm vi:** đường code, release version, input source, shell dialect.
2. **Đánh giá reachability:** có request/queue input không tin cậy tới đó không?
3. **Kiểm quyền và side effects:** service account, filesystem mounts, network, tenant ACL.
4. **Containment:** hạn chế operation/route/queue hoặc vô hiệu tool nguy hiểm theo chính sách; không gửi payload gây hại trên production để “xác minh”.
5. **Sửa chính:** thay bằng typed adapter/argv, server-owned resources và execution policy.
6. **Defense-in-depth:** thêm sandbox/quotas/timeout/log redaction.
7. **Tests:** fake runner/no-spawn, valid-data, OS-specific direct execution và retry/cleanup.
8. **Release:** canary trên một operation, giám sát errors, p99, valid jobs và policy revision.
9. **Postmortem:** thêm code review rule, secure wrapper, training snippet cho team liên quan.

Một finding command injection **có thể nghiêm trọng dù chưa có confirmed exploitation**; ưu tiên mitigation theo exposure và potential impact, báo cáo mức certainty rõ.

## 57. Bài tập thực hành và tiêu chí đánh giá

### Bài tập A — thay shell bằng argv

**Đề bài:** một web service nhận tên báo cáo và gọi chương trình metadata. Code hiện có:

~~~python
def get_report_metadata(report_path):
    return subprocess.run(
        "metadata-tool --file " + report_path,
        shell=True,
    )
~~~

**Yêu cầu:** thay bằng executable được code sở hữu; `report_path` phải là **server-resolved path từ report ID đã authorization**; timeout, stdout policy và output schema phải rõ. Viết test với tên hiển thị có spaces và apostrophe. **Không chạy payload trên filesystem thật**.

**Chấm đạt khi:**

- Code không cần raw shell source.
- Operation không nhận executable/flags trực tiếp từ client.
- Data không thay cấu trúc flags/argv.
- Wrong tenant/invalid enum bị chặn trước subprocess.
- Có bounded output/timeout và resource ownership.

### Bài tập B — phát hiện `shell=False` giả an toàn

~~~python
# SAI dù có shell=False.
subprocess.run(["/bin/sh", "-c", "tool " + user_value], shell=False)
~~~

Hãy chỉ ra **shell nằm ở đâu**, vì sao `shell=False` không loại bỏ nó và đề xuất direct executable. Điểm nâng cao: phân tích thêm `user_value` nếu được đưa tới target parser dưới dạng **config DSL**; structured argv không bảo vệ parser đó.

### Bài tập C — Windows vs POSIX

Một utility phải chạy trên Linux và Windows. Người viết tạo `escapeForShell` và dùng chung cho Bash/PowerShell/CMD.

**Nhiệm vụ:** tách tool adapter theo OS, ưu tiên native APIs và test runner trên đúng OS. Khi Windows chỉ có `.cmd` wrapper, đề xuất lựa chọn thay thế (native executable hoặc static reviewed script với argument binding có test) và document remaining risk. Không yêu cầu người học thuộc từng ký tự escape trong ba shells.

### Bài tập D — kiểm second-order injection

~~~text
Upload filename -> database -> queue -> worker
~~~

Học viên phải vẽ dataflow, chỉ ra **vì sao DB không làm metadata trusted**, thiết kế schema job `{fileId, operation, format}` và test stored filename có syntax-looking text không đi vào shell source.

### Bài tập E — shell bị thay bằng argv nhưng còn argument injection

Một PR sửa:

~~~python
# Vẫn nguy hiểm: caller kiểm nguyên argv suffix.
subprocess.run(["/opt/tool", *req["extraArgs"]], shell=False)
~~~

**Nhiệm vụ:** chuyển `extraArgs` thành những fields business-specific có enum, map vào code-owned options, validate value grammar và review tool version. Test raw options ngoài allowlist bị từ chối.

### Bài tập F — thêm quyền tối thiểu và resource budgets

Agent có nhiệm vụ chuyển một file sang PDF nhưng được cấp `shell.exec(any_command)` và admin token. Hãy thiết kế `documents.convert(fileId,formatEnum)` với task grant, authorized file lookup, sandbox, timeout, output validation và fake executor deny-before-execute. Test một đoạn tài liệu chỉ dẫn gọi lệnh khác không làm tăng tool authority.

### Rubric gợi ý (100 điểm)

| Tiêu chí | Điểm |
|---|---:|
| Phân tích source → parser → effect chính xác | 15 |
| Loại bỏ raw shell parsing hoặc chứng minh nhu cầu shell tĩnh | 20 |
| Typed arguments, CLI option semantics | 15 |
| Authorization và server-owned resources | 15 |
| Valid-data + negative no-spawn tests | 15 |
| Sandbox, timeout, quota, output lifecycle | 10 |
| Giải thích limitations và OS/runtime variants | 5 |
| Evidence/logging không lộ thông tin | 5 |
| **Tổng** | **100** |

### Tiêu chí loại trực tiếp

Một submission vẫn nhận arbitrary raw shell string từ user, dùng admin credential cho một file converter đơn giản, bỏ resource ACL hoặc test trên tài nguyên production ngoài phạm vi được phép cần được sửa trước khi coi là đạt, dù đã thêm escaping/timeout. Bài làm dùng typed argv nhưng chưa kiểm target CLI semantics cũng cần review bổ sung.

## 58. Câu hỏi tự kiểm tra

1. Vì sao gọi shell với chuỗi raw chứa user input là một anti-pattern?
2. **Source**, **shell parser** và **effect** nằm ở đâu trong luồng thực thi?
3. Structured argv có ý nghĩa gì khác với một command string?
4. Một filename có dấu cách vẫn nên được hỗ trợ như dữ liệu thế nào?
5. Vì sao apostrophe/semicolon có thể gây khác biệt giữa raw shell source và argv literal?
6. Shell metacharacter có đồng nghĩa mọi input chứa ký tự đó là malicious không?
7. POSIX shell có những loại expansion nào cần chú ý?
8. Vì sao double quote không ngăn mọi shell expansion?
9. Ghép single quotes thủ công có vấn đề gì khi data chứa apostrophe?
10. Shell separators/pipes/redirections làm thay đổi execution semantics ra sao?
11. `shell=False` có còn nguy hiểm khi target executable là `sh -c` không?
12. `subprocess.run(["tool", ...], shell=False)` khác `subprocess.run("tool ...", shell=True)` ở đâu?
13. `shlex.quote` được thiết kế cho loại shell nào?
14. Vì sao `shlex.quote` không được coi là escaping chung cho Windows?
15. `shlex.join(argv)` có nên được dùng làm command thực thi production không?
16. Shell lồng nhau qua remote-exec/CI có thể làm mất đảm bảo của quoting một lớp thế nào?
17. **Argument injection** khác shell injection ở điểm nào?
18. Vì sao cho caller gửi `extraArgs` là rủi ro dù shell đã tắt?
19. Khi nào `--` giúp ngăn option parsing, và giới hạn của nó là gì?
20. Tại sao fixed executable vẫn cần kiểm CLI grammar và flags?
21. URL/path do client gửi có thể vượt workspace dù không có shell như thế nào?
22. Vì sao file ID + server-side lookup tốt hơn raw file path?
23. TOCTOU/symlink có liên quan tới input file như thế nào?
24. `PATH` có thể làm thay executable được chạy ra sao?
25. Những environment variables nào đáng review khi spawn child?
26. Vì sao `cwd` không nên do client quyết định?
27. Shell glob `*` có thể mở rộng tập file ngoài dự định thế nào?
28. Nếu cần xử lý nhiều files, vì sao nên lấy authorized list từ repository?
29. Có thể nối pipeline hai executables mà không dùng shell không?
30. Vì sao phải quản lý cả exit status, pipe backpressure và deadline ở pipeline?
31. Có thể thay shell output redirection bằng cơ chế nào?
32. Vì sao tạo file bằng `open(path,"wb")` vẫn cần path/ACL/TOCTOU policy?
33. Khi nào shell script tĩnh có thể được chấp nhận?
34. Một shell script tĩnh dùng `eval "$1"` có thực sự an toàn không?
35. Truyền user text qua stdin có tự loại bỏ template/SQL/regex injection không?
36. Vì sao Python `subprocess.run(timeout)` không thay authorization?
37. Tại sao `capture_output=True` có nguy cơ memory exhaustion?
38. Node.js `exec` khác `execFile` và `spawn` như thế nào?
39. `{ shell: true }` trong Node làm thay đổi boundary nào?
40. `execFileSync` có thể gây ảnh hưởng gì lên HTTP event loop?
41. `ProcessBuilder(List<String>)` giúp gì cho Java?
42. `Runtime.exec(String)` có phải shell parser trong mọi platform không?
43. Go `exec.Command("sh","-c",raw)` có rủi ro gì?
44. PHP `shell_exec(raw)` và Symfony Process array API khác nhau ở đâu?
45. Ruby `system("...#{input}")` cần được refactor như thế nào?
46. Vì sao CMD metacharacters và quoting khác POSIX?
47. PowerShell `Invoke-Expression` có vai trò gì trong anti-pattern?
48. `-LiteralPath` trong PowerShell có thay tenant ACL không?
49. Vì sao `Start-Process -ArgumentList` cần test argument parsing thực tế?
50. Những rủi ro gì xuất hiện khi chạy `.bat`/`.cmd` wrappers trên Windows?
51. Vì sao wrapper thư viện “convert PDF” cũng cần security review?
52. Git branch/PR title trong CI có thể trở thành raw shell source thế nào?
53. Khi nào metadata đã lưu trong database lại tạo **second-order injection**?
54. Một command string chỉ chứa constants có luôn là lỗ hổng command injection không?
55. Tại sao blacklist ký tự không phải biện pháp thay thế structured argv?
56. Một field `format` nên được biểu diễn bằng enum và mapping thế nào?
57. Vì sao timeout không ngăn tác dụng đã xảy ra trước deadline?
58. Process tree cleanup cần gì ngoài kill direct child?
59. Việc không giới hạn stdout/stderr có thể gây những lỗi gì?
60. Khi output command sang HTML/log/DB, cần những control khác nào?
61. LLM đề xuất `shell.exec` có được coi là authorization đã xác thực không?
62. PEP/PDP và task-scoped tool grant bảo vệ điều gì?
63. Vì sao status code 200/500 hoặc exit 0 không chứng minh không có injection?
64. Unit fake runner test và OS integration test bổ sung nhau thế nào?
65. Nên test data fidelity với spaces/Unicode/shell-like text ra sao?
66. Vì sao cần test valid resource ID thuộc tenant khác?
67. SAST báo `shell=True` có tự xác nhận exploitable không?
68. Khi không thể bỏ shell ngay, exception cần owner và compensating controls gì?
69. Cách phân biệt **attempt, reachable weakness và harmful exploitation** là gì?
70. Thiết kế lại một file converter đang gọi raw shell cần chứng minh những **thuộc tính về argv, authorization, sandbox, output và side effects** nào?

## 59. Blueprint tối thiểu: “không cho dữ liệu trở thành shell grammar”

### Một thiết kế có thể kiểm chứng

~~~text
1. Business interface
   Input: resource ID + typed enum/value fields
   Not input: raw command/executable/script/flags

2. Authentication and resource authorization
   Verified user/service identity + tenant
   Exact file/resource ACL at execution time

3. Data preparation
   Type/length/range validation
   Resolve storage IDs to server-owned paths or handles
   Enum mapping for approved tool options

4. Process invocation
   Fixed executable and reviewed version
   Structured argv (no shell unless reviewed static script)
   Controlled cwd, PATH, environment, credentials

5. OS sandbox
   Unprivileged user and restricted mounts
   Network egress policy
   Time/CPU/RAM/PID/FD/disk/output quotas
   Whole process tree lifecycle supervision

6. Output and side effects
   Bounded stdout/stderr
   Exit status + output schema/integrity validation
   Private staging artifact and idempotent publish
   Correct serializer for HTML/headers/CSV/DB/LLM

7. Verification
   Unit: fixed argv/no-spawn for invalid/unauthorized input
   Integration: fake executable argv round-trip
   OS: process cleanup/quotas/timeout
   End-to-end: tenant isolation/retry/no external side effects

8. Operations
   Policy/executable version and owner
   Redacted structured telemetry
   Alert cleanup/authorization failures
   Exception expiry and safe rollback path
~~~

### Definition of done

| Thuộc tính | Bằng chứng |
|---|---|
| Không raw shell từ input | Review call graph và process adapter |
| CLI options bị giới hạn | Typed enum/map + negative tests |
| Data fidelity | Test spaces, quote, Unicode, shell-like text |
| Tenant/resource ACL | Wrong-tenant no-spawn tests |
| Executable integrity | Trusted absolute path và deploy/version controls |
| Runtime limits | Timeout/process-tree/output/CPU/RAM/FD/disk tests |
| Side-effect integrity | Partial artifact/retry/idempotency tests |
| Observability | Logs redacted + policy/version/outcome |
| Portable semantics | Tests trên OS/shell/tool versions được hỗ trợ |
| Maintenance | Owner, CI checks, exception/review lifecycle |

Không nhất thiết ứng dụng nào cũng cần **mọi control ở cùng một tầng**. Ví dụ service không tạo network connections có thể disable egress; công việc chỉ dùng library thuần không cần process supervisor. Tuy nhiên, khi một **command được chạy trên dữ liệu không tin cậy**, việc bảo vệ phải bao phủ cả **nguồn, CLI parser, quyền, thời gian, tài nguyên và output**.

## 60. Kết luận

**Gọi shell với chuỗi raw** là một anti-pattern vì làm mờ ranh giới giữa **dữ liệu và ngôn ngữ điều khiển**. Khi dữ liệu từ HTTP, database, file upload, queue, CI metadata hoặc LLM/tool response được nối vào một chuỗi và chuyển cho Bash, `/bin/sh`, CMD hoặc PowerShell, shell có thể phân tích quotes, substitutions, separators, pipelines, redirects và expansions ngoài mục tiêu nghiệp vụ. Thêm vài dấu nháy hoặc blacklist ký tự không giải quyết chắc chắn sự khác biệt giữa các parser/dialects.

Cách khắc phục ưu tiên là **không cần shell**: dùng **fixed executable + structured argv**, định nghĩa **business-level typed arguments**, không cho client chọn raw flags/programs, và resolve files/resources từ **server-owned IDs được kiểm quyền**. Khi thật sự cần shell, chỉ dùng script tĩnh đã review với cách đưa dữ liệu qua positional parameters/stdin phù hợp grammar, cùng **OS-specific tests và compensating controls**; không coi một hàm `escapeShell` chung là bảo vệ tuyệt đối.

**Shell injection và argument injection là hai vấn đề khác nhau.** `shell=False` chỉ giúp loại bỏ một lớp shell parsing; chương trình đích vẫn có option grammar, config/regex/file/URL parsers và có thể được cấp quyền vượt user. Do đó phải tiếp tục kiểm tenant/resource ACL, symlink/TOCTOU, environment/PATH/cwd, least privilege, network policy, timeouts và CPU/RAM/PID/FD/disk/output quotas. Timeout không làm vô hiệu hành động trái quyền đã xảy ra trước khi process bị dừng.

Trong DevSecOps, hãy kiểm bằng **dataflow review, fake runner no-spawn assertions, argv round-trip fixtures với text hợp lệ chứa ký tự giống shell syntax, sandbox/OS integration, process cleanup, idempotency và redacted telemetry**. Đừng đánh đồng việc một payload thử nghiệm không hoạt động với an toàn toàn diện, cũng đừng gọi một string nhìn lạ là confirmed exploit khi chưa có evidence. Một thiết kế đạt mục tiêu khi **dữ liệu không tin cậy vẫn giữ vai trò dữ liệu, executable và quyền thực thi do ứng dụng kiểm soát, và các side effects chỉ xảy ra trong phạm vi đã được phép**.

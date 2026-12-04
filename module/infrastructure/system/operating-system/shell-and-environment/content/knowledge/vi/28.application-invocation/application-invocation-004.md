# Giữ nguyên dữ liệu khi đi qua API tạo tiến trình

Một ứng dụng muốn gọi công cụ chuyển đổi với tên file `Báo cáo quý 4 (bản cuối).csv`. Nếu ứng dụng ghép thành chuỗi `converter --input Báo cáo quý 4 (bản cuối).csv`, chương trình nhận có thể thấy nhiều đối số thay vì **một đường dẫn**. Nếu tên file chứa dấu nháy, `&`, `|`, `$`, `!` hoặc dấu xuống dòng, việc “thêm hai dấu nháy” còn có thể thất bại khi lệnh bị phân tích qua Bash, CMD hay PowerShell. Ngay cả khi đối số đúng, stdout có thể bị giải mã sai, khiến tiếng Việt thành ký tự lỗi hoặc dữ liệu nhị phân thay đổi byte.

Khi ứng dụng tạo một tiến trình con, vấn đề không chỉ là **khởi chạy thành công**; còn phải giữ được ý nghĩa và nội dung của dữ liệu qua nhiều ranh giới: từ biến của ứng dụng sang API tạo tiến trình, từ API sang parser của chương trình con, từ stdin/stdout/stderr sang bộ giải mã và từ exit status sang logic nghiệp vụ.

Bài thuộc chương **Gọi từ ứng dụng** của module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Nội dung nối kiến thức shell, quoting, biến môi trường, luồng I/O, tiến trình và mã thoát với các API thực tế như Python `subprocess`, Node.js `child_process`, Java `ProcessBuilder`, Go `os/exec`, và .NET `ProcessStartInfo`. Mục tiêu là biết **chọn API truyền dữ liệu có cấu trúc**, chẩn đoán những lớp phân tích cú pháp, xác minh kết quả theo byte và giới hạn rủi ro command injection.

> **Nguyên tắc đầu tiên:** Nếu mục tiêu là chạy **một executable đã biết** với một tập đối số, hãy dùng API nhận **đường dẫn executable và danh sách đối số riêng**, không tự xây một chuỗi lệnh cho shell phân tích. Nhưng phải hiểu thêm giới hạn riêng của Windows, các script `.bat`/`.cmd`, quy tắc parser của chương trình nhận và các byte stream.

## 1. Dữ liệu đi qua những ranh giới nào?

Một lệnh nhìn đơn giản có thể đi qua nhiều lớp:

```mermaid
flowchart TD
    A["Ứng dụng cha: chuỗi Unicode, bytes, object"] --> B{"Dùng shell?"}
    B -->|"Không"| C["API process: executable + args + env + cwd"]
    B -->|"Có"| D["Tạo shell command string"]
    D --> E["Bash / CMD / PowerShell parser"]
    E --> C
    C --> F["OS process creation"]
    F --> G["Chương trình con: argv / raw command line"]
    G --> H["Parser options, file paths, stdin"]
    H --> I["stdout / stderr / exit status"]
    I --> J["Ứng dụng cha: bytes, decode, validate"]
```

Mỗi bước có một hợp đồng riêng. Cần tách tối thiểu:

| Dữ liệu | Ranh giới | Cần bảo toàn điều gì? |
| --- | --- | --- |
| **Executable** | Tên/đường dẫn → file chương trình | Chọn đúng binary tin cậy, không bị che bởi executable khác. |
| **Arguments** | Danh sách chuỗi → chương trình con | **Số phần tử**, vị trí, chuỗi rỗng, khoảng trắng, dấu nháy, Unicode và ký tự đặc biệt. |
| **Environment** | Bản đồ key/value → process con | Tên, giá trị, phạm vi, bí mật và các biến điều khiển loader/module. |
| **Working directory** | Path `cwd` → môi trường chạy con | Ý nghĩa của đường dẫn tương đối và quyền truy cập. |
| **stdin** | Bytes/dữ liệu vào → child | Nội dung byte, EOF, thứ tự, lỗi khi đóng pipe. |
| **stdout/stderr** | Child → parent | Bytes hoặc text đã decode đúng, phân biệt data với diagnostic. |
| **Exit status** | Child kết thúc → parent | Kết quả được chương trình định nghĩa; không chỉ dựa vào output nhìn thấy. |

**Giữ nguyên một đường dẫn dưới dạng một argument** và **giữ nguyên byte của một file truyền qua stdin** là hai yêu cầu khác nhau; cần API và phép kiểm chứng riêng.

## 2. Command string khác danh sách `argv` thế nào?

Giả sử chương trình `converter` yêu cầu:

```text
argv[0] = converter
argv[1] = --input
argv[2] = Báo cáo quý 4 (bản cuối).csv
argv[3] = --format
argv[4] = json
```

Đó là **năm phần tử riêng** (kể cả tên chương trình theo quy ước `argv[0]` trên nhiều runtime). Không có phần tử nào là dấu nháy hoặc chuỗi lệnh được chắp vá.

### 2.1. Cách truyền có cấu trúc

Ý tưởng:

```text
executable = /trusted/tools/converter
args = ["--input", "Báo cáo quý 4 (bản cuối).csv", "--format", "json"]
```

API process của từng ngôn ngữ chịu trách nhiệm tạo lời gọi phù hợp với nền tảng. Tên file có dấu cách vẫn là **một phần tử** trong `args`.

### 2.2. Cách dễ sai: ghép dữ liệu thành command string

```text
command = "converter --input " + filename + " --format json"
```

Nếu command được giao cho một shell, shell có thể:

- Tách từ theo khoảng trắng.
- Diễn giải dấu nháy, backslash hoặc caret.
- Mở rộng biến `$VAR`, `%VAR%`, `!VAR!`.
- Xử lý `;`, `&`, `&&`, `|`, `>`, `<`, `$()` theo **ngữ pháp shell tương ứng**.
- Mở rộng wildcard/glob, command substitution hoặc redirection.

Ngay cả khi dữ liệu không độc hại, lệnh có thể bị **sai nghĩa**. Với dữ liệu từ nguồn không tin cậy, còn có **command injection**.

### 2.3. Không đánh đồng một array với việc đã bảo đảm an toàn

Một API nhận `args` dạng array **giảm** nguy cơ dữ liệu bị shell phân tích lại, nhưng:

1. Nếu bật `shell=True`/`shell: true`, việc truyền array **không còn bảo đảm** giữ ranh giới theo cách bạn tưởng.
2. Nếu executable thực là `cmd.exe`, `bash` hoặc `powershell.exe` với tham số `-c`/`/c`/`-Command`, **chính shell con** vẫn phân tích command string bên trong.
3. Nếu chương trình đích tự parse một đối số thành câu lệnh/query/config, dữ liệu vẫn có thể bị diễn giải ở **lớp parser của chương trình đó**.
4. Một đường dẫn bắt đầu bằng `-` có thể bị CLI hiểu là **option**, dù được truyền đúng một argument.
5. Trên Windows, API hệ điều hành cơ bản nhận command line dạng **chuỗi**; lớp thư viện phải quote/serialize arguments và chương trình con phải parse tương thích.

Vì vậy, tiêu chí đúng là **không bị phân tích nhầm ở bất kỳ ranh giới nào có ý nghĩa**, chứ không chỉ “có dùng array”.

## 3. Unix/POSIX: `execve` truyền vector đối số

Ở mức khái niệm, nhiều hệ Unix-like có API như:

```c
execve(path, argv, envp);
```

- `path` xác định chương trình được yêu cầu thực thi.
- `argv` là một **vector chuỗi** kết thúc bằng con trỏ null theo quy tắc C.
- `envp` là **vector chuỗi môi trường**.
- Process mới thừa hưởng hay được cấu hình thêm tài nguyên như file descriptors, working directory và identity theo cơ chế OS.

Đối số trong vector **không đi qua Bash parser** trừ khi chính bạn chọn chạy Bash. Nếu một phần tử chứa `a b`, `a&b`, `x;y` hoặc `$HOME`, kernel không tự chia nhỏ hay mở rộng nó theo ngữ pháp shell.

### 3.1. `argv` không phải bytes bất kỳ không giới hạn

Trên Unix, nhiều đường API process dùng chuỗi byte kết thúc bằng NUL (`\0`). Do đó:

- Một argument **không thể chứa byte NUL ở giữa**.
- Có giới hạn tổng kích thước arguments và environment phụ thuộc OS/giới hạn tài nguyên.
- Byte của arguments có thể không phải UTF-8 hợp lệ; ứng dụng/ngôn ngữ nhận cần có chính sách decode phù hợp.
- Dấu xuống dòng thường có thể tồn tại trong một argument ở mức OS, nhưng tool đích vẫn có thể không hỗ trợ.

**Nội dung nhị phân tùy ý, đặc biệt có NUL, không phù hợp để chuyển qua argv.** Dùng stdin, pipe, file hoặc IPC có định dạng rõ.

### 3.2. Shell dùng cho việc gì?

Shell hữu ích khi bạn **cố ý** cần pipeline, wildcard, redirect, expansion hoặc điều khiển luồng:

```bash
find . -type f -name '*.txt' | wc -l
```

Nhưng khi ứng dụng chỉ muốn gọi **một** executable với arguments cụ thể, không cần đưa một shell parser vào giữa.

Đừng coi `execve` là một lệnh Bash: đây là API mức hệ thống; còn builtin `exec` của shell có vai trò thay thế tiến trình shell trong ngữ cảnh tương ứng.

## 4. Windows: `CreateProcessW` không có vector `argv` chuẩn hệ điều hành

Ở mức Win32, `CreateProcessW` nhận các trường quan trọng như:

- Tên ứng dụng/đường dẫn executable tùy cách sử dụng API.
- **Command line dạng chuỗi UTF-16**.
- Environment block.
- Working directory.
- Startup information và cách kế thừa handles.

Điểm khác với `execve`: Windows **không truyền một vector `argv` thống nhất** qua API cơ bản. Chương trình nhận command line và/hoặc được runtime/library C chuyển thành các arguments theo **quy tắc của chính runtime/parser**.

### 4.1. Vì sao argument array vẫn là lựa chọn đúng?

Python, .NET, Java, Go, Node.js và những thư viện khác thường cung cấp API nhận argument list. Trên Windows, chúng **serialize/quote** danh sách đó thành command line theo những quy tắc mà các chương trình thông dụng sử dụng.

Đối với chương trình con dùng parser tương thích, điều này giữ nguyên ranh giới argument tốt hơn **tự ghép chuỗi**. Nhưng không thể đảm bảo mọi executable Windows đều dùng đúng một kiểu parser:

- Microsoft C runtime và `CommandLineToArgvW` có những quy tắc dấu nháy/backslash liên quan nhưng không phải mọi trường hợp đồng nhất.
- Một ứng dụng có thể đọc raw command line rồi tự parse.
- `.bat`/`.cmd` đi qua CMD parser, có các ký tự điều khiển và pha expansion riêng.
- Shell scripts chạy qua PowerShell hoặc Bash trên Windows có thêm tầng parsing riêng nếu được gọi bằng `-Command`, `-c` hoặc `/c`.

### 4.2. Giữ Unicode không tự bảo đảm giữ từng byte

Windows `CreateProcessW` dùng chuỗi UTF-16 cho command line. Nếu ứng dụng ban đầu có byte UTF-8, nó phải **decode** thành ký tự trước khi gửi vào Windows API; chương trình con có thể **encode** lại khi ghi file.

Vì vậy, với đường dẫn tiếng Việt, cần bảo toàn **chuỗi ký tự** qua command line và API đường dẫn. Còn nếu muốn bảo toàn **byte raw** từ một payload, nên truyền qua stream/file binary với hợp đồng rõ, không lấy argv làm container cho mọi byte.

### 4.3. Ký tự NUL và giới hạn command line

Cũng như Unix APIs, Windows command line dạng chuỗi kết thúc NUL không thể biểu diễn NUL nhúng theo cách đối số thông thường. Ngoài ra còn có giới hạn chiều dài command line và environment khác nhau tùy hệ/API; đừng nhét file lớn hoặc JSON dài tùy ý vào argument.

## 5. Lớp shell là một parser khác, không phải “API mặc định”

| Cách tạo process | Ai parse nội dung? | Rủi ro thường gặp |
| --- | --- | --- |
| Executable + argument list, không shell | API wrapper + parser của ứng dụng con. | Windows quoting/parser đặc thù; option injection ở app. |
| `bash -c '...'` | Bash parse chuỗi `-c`. | `$`, backticks, quotes, glob, pipe, redirection, `;`. |
| `cmd.exe /d /c "..."` | CMD parse chuỗi sau `/c`. | `%...%`, `!...!`, `^`, `&`, `|`, `(`, `)`, redirection. |
| `pwsh -Command '...'` | PowerShell parse command text. | `$`, `&`, quotes, script syntax và argument passing native. |
| `powershell.exe -Command ...` | Windows PowerShell 5.1 parse command text. | Khác PowerShell 7+ ở native quoting/version. |

### 5.1. “Dấu nháy giống nhau” là giả định sai

Trong Bash:

```bash
printf '%s\n' "one two"
```

Trong PowerShell:

```powershell
"one two"
```

Trong CMD:

```bat
echo "one two"
```

Ba câu trên **không cùng loại kết quả**: Bash `printf` xuất một argument có dấu cách, PowerShell xuất một chuỗi object, CMD `echo` thường in cả dấu nháy như ký tự của dòng lệnh. Dấu nháy còn có quy tắc escape và expansion khác.

**Không xây một hàm quote dùng chung cho Bash, CMD và PowerShell.** Nếu buộc dùng shell, phải biết chính xác parser, số tầng parsing và danh tính process.

### 5.2. Một ví dụ dữ liệu bị thay nghĩa

Giả sử tên file do người dùng cung cấp là:

```text
báo cáo & kiểm thử.txt
```

Trong CMD, ký tự `&` **có thể là dấu nối hai lệnh** nếu bị đưa vào command string chưa được bảo vệ đúng:

```text
cmd.exe /c converter --input báo cáo & kiểm thử.txt
```

Không cần có chủ đích phá hoại: chỉ riêng dấu `&` trong tên file đã làm cấu trúc lệnh khác ý định. Trong argument list được truyền đúng cho một executable không dùng shell, dấu `&` là **một ký tự dữ liệu**, không phải dấu nối câu lệnh.

## 6. Dùng Python `subprocess`: executable và arguments tách biệt

Python cung cấp `subprocess.run`, `Popen` và những API liên quan. Trên phần lớn tác vụ một lần, nên bắt đầu với `subprocess.run([...], shell=False)` (hoặc bỏ `shell`, vì `False` là mặc định), khai báo cả path, timeout, cwd, env và cách thu output nếu cần.

### 6.1. Mẫu an toàn khi công cụ là executable tin cậy

```python
import subprocess

tool = "/trusted/tools/converter"  # Minh họa, không mặc định tồn tại.
filename = "Báo cáo quý 4 (bản cuối).csv"

# Chỉ chạy nếu tool tồn tại, đã được tin cậy và file đầu vào hợp lệ.
# result = subprocess.run(
#     [tool, "--input", filename, "--format", "json"],
#     shell=False,
#     stdout=subprocess.PIPE,
#     stderr=subprocess.PIPE,
#     check=False,
#     timeout=30,
# )
```

Trong API này:

- `tool` là executable được chọn; lý tưởng là path tin cậy và đã kiểm tra.
- `"--input"` và `filename` là **hai arguments khác nhau**.
- `shell=False` tránh cho shell phân tích lệnh (với lưu ý đặc biệt cho `.bat`/`.cmd` trên Windows).
- `stdout=PIPE`, `stderr=PIPE` thu **bytes** nếu không bật `text=True`/`encoding`.
- `returncode` và timeout cho biết tiến trình có hoàn thành theo điều kiện phù hợp không.

### 6.2. Tránh `shell=True` khi không cần shell

```python
# KHÔNG DÙNG với input chưa tin cậy:
# subprocess.run("converter --input " + filename, shell=True)
```

Lệnh trên yêu cầu shell phân tích **chuỗi**; dữ liệu có thể trở thành cú pháp lệnh. Việc thêm `shlex.quote` có thể giúp **một số** trường hợp POSIX shell, nhưng không phải bộ quote cho CMD/PowerShell và không thay thế việc dùng argv list.

### 6.3. `.bat`/`.cmd` trên Windows cần được đánh giá riêng

Trên Windows, batch files có thể được hệ điều hành hoặc launcher xử lý qua CMD **ngay cả khi ứng dụng không cố ý gọi `shell=True`**, tùy cách gọi và phiên bản/cơ chế thư viện. Vì vậy **không được khẳng định `shell=False` tự loại bỏ mọi CMD parsing khi đích là `.bat` hoặc `.cmd`**.

Nếu phải chạy batch với input không tin cậy:

- Ưu tiên thay bằng executable/API có hợp đồng argv rõ hoặc một wrapper được thiết kế an toàn.
- Kiểm soát chặt các giá trị và cách chúng được truyền cho CMD.
- Đọc hướng dẫn của `subprocess` cho nền tảng/phiên bản Python đang dùng về batch files và `shell=True` trong tình huống này.
- Test các ký tự `&`, `%`, `!`, `^`, dấu nháy và khoảng trắng trên Windows thật.
- Không tự kết luận rằng một cách escape là an toàn qua mọi tầng parser.

## 7. Bài thử Python: xác nhận từng đối số được giữ nguyên

Ví dụ này **không cần cài công cụ ngoài**, chỉ cần Python 3 đã được phép chạy. Parent dùng chính interpreter `sys.executable` để khởi chạy child bằng `-c`; cả hai đều truyền arguments theo danh sách.

```python
import json
import subprocess
import sys

samples = [
    "one two",            # khoảng trắng
    "",                   # đối số rỗng
    'quote " inside',     # dấu nháy kép
    r"path\with\slashes", # backslash
    "alpha&beta|gamma",   # ký tự có nghĩa với shell
    "dữ liệu tiếng Việt",
    "emoji 😀",
    "line1\nline2",       # xuống dòng bên trong MỘT đối số
]

child_code = (
    "import json,sys;"
    "data=json.dumps(sys.argv[1:],ensure_ascii=False);"
    "sys.stdout.buffer.write(data.encode('utf-8'))"
)

result = subprocess.run(
    [sys.executable, "-c", child_code, *samples],
    shell=False,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    check=False,
    timeout=10,
)

if result.returncode != 0:
    raise RuntimeError(
        "Child failed; inspect stderr only in a controlled environment"
    )

received = json.loads(result.stdout.decode("utf-8", errors="strict"))
assert received == samples, (received, samples)

print("PASS: argument list survived the process boundary")
print("Arguments:", len(received))
```

Kỳ vọng: `PASS` và `Arguments: 8` trên môi trường Python 3 hỗ trợ Unicode/CLI theo cách thông dụng. Nếu không khớp, **đó là tín hiệu phải điều tra**, không được im lặng xóa ký tự khác biệt để test qua.

### 7.1. Bài thử chứng minh điều gì?

- Child nhận đúng số lượng và thứ tự các phần tử `sys.argv[1:]`.
- Chuỗi rỗng vẫn là một phần tử riêng.
- Dấu cách, nháy, `&`, `|`, backslash và Unicode thông thường không bị shell phân tích vì ta không yêu cầu shell.
- Text JSON được encode **UTF-8 tường minh**, rồi decode bằng strict UTF-8.
- Exit status được kiểm tra trước khi tin vào output.

### 7.2. Bài thử **không** chứng minh điều gì?

- Không chứng minh mọi executable Windows đều parse giống Python child.
- Không chứng minh đối số nhị phân chứa NUL được phép truyền.
- Không chứng minh chương trình `converter` có parser options an toàn.
- Không chứng minh file có tên đó tồn tại hay có quyền đọc.
- Không chứng minh stdout từ **mọi** native tool đều là UTF-8.
- Không chứng minh mọi Unicode/locale cụ thể trên Unix đều tự hỗ trợ chuỗi không hợp lệ.

Đây là một **regression test cho đường truyền argv cụ thể**; muốn đảm bảo production phải chạy test với chính executable và hệ điều hành đích.

## 8. Option injection: argv giữ nguyên nhưng chương trình hiểu sai

Ngay cả khi một pathname được truyền thành đúng một argument, CLI vẫn có thể diễn giải nó là option nếu bắt đầu bằng `-`.

Giả sử filename:

```text
--output=other.txt
```

Nếu gọi:

```text
converter <filename>
```

chương trình có thể nghĩ đó là **tham số điều khiển**, không phải tên file.

### 8.1. Dấu phân cách `--` khi CLI hỗ trợ

Nhiều CLI theo quy ước Unix hỗ trợ `--` để kết thúc options:

```python
# Chỉ minh họa nếu CLI có hỗ trợ --.
args = ["--", filename]
```

Nhưng **không phải chương trình nào cũng hỗ trợ `--`**. Có tool Windows dùng `/flag`, có tool xử lý `-` đặc biệt như stdin. Đọc tài liệu chương trình đích.

### 8.2. Dùng đường dẫn tường minh có được không?

Một số chương trình chấp nhận path có tiền tố `./` hoặc đường dẫn tuyệt đối để phân biệt với option; nhưng không phải mọi CLI/OS hiểu như nhau. Windows dùng dấu `\`, `/` còn có thể là option prefix trong vài công cụ.

**Phòng ngừa theo parser của CLI**, không chỉ theo shell. Tách bước validate option names, operand và đường dẫn thật.

## 9. `stdin` cho payload lớn hoặc byte tùy ý

Nếu cần chuyển JSON lớn, file binary, khóa ngẫu nhiên hoặc dữ liệu có NUL, **đừng nhét vào argv**.

Một lựa chọn:

```text
parent bytes --stdin pipe--> child --stdout/stderr pipe--> parent
```

Stdin có thể mang byte `00`, newline và dữ liệu có độ dài lớn hơn giới hạn command line, với điều kiện chương trình con biết đọc stdin và có giao thức phân định bản ghi/kích thước.

### 9.1. Python: kiểm tra raw bytes qua tiến trình

Ví dụ tự chứa, không ghi file:

```python
import subprocess
import sys

payload = b"\x00\x01\r\n" + "Việt 😀".encode("utf-8") + b"\xff"

child_code = (
    "import sys;"
    "data=sys.stdin.buffer.read();"
    "sys.stdout.buffer.write(data)"
)

result = subprocess.run(
    [sys.executable, "-c", child_code],
    input=payload,  # bytes, không dùng text=True
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    check=False,
    timeout=10,
)

if result.returncode != 0:
    raise RuntimeError("Child did not complete successfully")

assert result.stdout == payload
print("PASS: binary stdin/stdout preserved", len(payload), "bytes")
```

Dãy `\xff` cố ý **không phải UTF-8 hợp lệ đứng một mình**. Điều đó không vấn đề nếu dữ liệu được xử lý như **bytes**, nhưng nếu bạn gọi `.decode("utf-8")` trên payload hoàn chỉnh với strict decoder sẽ nhận lỗi. Đây là điểm mấu chốt: **không tự chuyển mọi stream thành text**.

### 9.2. Khi nào dùng file thay cho stdin?

File riêng có thể phù hợp khi:

- Child cần random access hoặc seek.
- Dữ liệu quá lớn so với bộ nhớ, cần streaming.
- API child chỉ nhận path.
- Cần lưu artifact theo hợp đồng nghiệp vụ.

Nhưng phải xét quyền file tạm, tên file không trùng, cleanup, symlink race, giới hạn đĩa và tác động bảo mật. Không dùng một path tạm cố định như `/tmp/input.txt` cho dữ liệu nhạy cảm của nhiều process.

## 10. Bytes và text là hai chế độ I/O khác nhau

Python `subprocess.run` thường trả **bytes** khi:

```python
stdout=subprocess.PIPE
```

và không đặt `text=True`, `encoding` hoặc `universal_newlines`. Khi đặt:

```python
text=True
```

Python sẽ **decode** byte sang `str`, và có thể **chuẩn hóa line endings** theo chế độ text.

### 10.1. Khi cần nguyên byte, giữ binary mode

```python
result = subprocess.run(
    [sys.executable, "-c", "import sys;sys.stdout.buffer.write(b'\\r\\n')"],
    stdout=subprocess.PIPE,
    check=True,
)

assert result.stdout == b"\r\n"
```

Lưu ý hai lớp escape:

- Chuỗi `child_code` chứa các ký tự escape Python để **child tạo bytes** `\r\n`.
- Parent nhận raw bytes và so sánh trực tiếp.

Để tránh nhầm, có thể đưa `child_code` thành một biến riêng như ví dụ phần 7/9, thay vì nhiều tầng escape lồng nhau.

### 10.2. Khi cần text, chọn decoder có chủ đích

```python
text = result.stdout.decode("utf-8", errors="strict")
```

Chỉ làm vậy **khi hợp đồng stdout là UTF-8**. Không dựa vào font terminal hoặc code page hiện tại để suy mọi native process đều xuất UTF-8.

Các cách `errors="replace"`/`errors="ignore"` có thể làm **mất thông tin**. Với dữ liệu nghiệp vụ quan trọng, nên fail và báo byte không hợp lệ, không chỉ cố khiến chữ “trông đẹp”.

### 10.3. UTF-16, BOM và newline

Một native tool Windows có thể in UTF-16LE, OEM code page hoặc UTF-8 tùy API/cấu hình. Nếu dữ liệu thật là UTF-16LE, decode UTF-8 strict thường không đúng; nếu tool đã thay ký tự thành `?`, bạn **không thể phục hồi nguyên Unicode** bằng cách đổi decoder.

Quy trình phải kiểm tra **byte nguồn**, encoder của producer và contract của consumer. BOM ở đầu stream có thể là metadata; không tự xóa `EF BB BF` nếu giao thức coi nó là dữ liệu thực.

## 11. stdout, stderr và exit status là ba kênh riêng

Trong các ứng dụng CLI thông thường:

- **stdout** là kênh chính cho dữ liệu kết quả.
- **stderr** là kênh diagnostic và có thể dùng cho lỗi/cảnh báo.
- **exit status** là cách process báo kết quả hoàn tất cho parent theo contract của chính chương trình.

Một chương trình có thể ghi stdout thành công rồi thoát nonzero do bước cuối lỗi; hoặc thoát 0 nhưng ghi cảnh báo lên stderr. **Không quy “có stderr” thành thất bại** và không quy “có stdout” thành thành công.

### 11.1. Thu status sát lời gọi

Trong Python:

```python
result = subprocess.run(
    [sys.executable, "-c", "raise SystemExit(7)"],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    check=False,
)
print(result.returncode)  # 7
```

Đây là child hữu hạn, không tạo file. Với `check=True`, `subprocess.run` sẽ ném `CalledProcessError` khi return code không phải 0; cần xử lý exception và làm rõ semantics của tool đích.

### 11.2. Mã thoát không có cùng ý nghĩa cho mọi tool

Nhiều CLI dùng `0` cho thành công, nonzero cho lỗi. Nhưng một số dùng code `1` cho “không tìm thấy kết quả”, hoặc một **bitmask** cho các loại trạng thái.

Nếu bạn coi mọi nonzero là “hệ thống hỏng” có thể xử lý sai; nếu bạn bỏ qua mọi nonzero thì lại che lỗi thật. Đọc tài liệu **của executable cụ thể** và thiết kế classification rõ.

### 11.3. Signal trên POSIX

Một process bị kết thúc bởi signal có thể được thư viện báo thành dạng khác với exit code thông thường. Trong Python `subprocess`, `returncode` **âm** trên POSIX có thể chỉ việc child bị signal `-N` kết thúc. Trên Windows, không áp dụng nguyên xi quy ước `-N`.

Không dùng một định dạng status duy nhất mà bỏ qua sự khác nhau OS và API.

## 12. Tránh deadlock khi đọc stdout/stderr

Một child có thể ghi rất nhiều bytes lên stdout và stderr. Pipe có **bộ đệm hữu hạn**; nếu parent chỉ chờ process kết thúc mà không đọc pipe, child có thể bị kẹt khi pipe đầy.

### 12.1. Mẫu dễ deadlock

```python
# KHÔNG dùng cho child có output lớn:
# p = subprocess.Popen([tool], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
# p.wait()               # child có thể kẹt vì pipe đầy
# data = p.stdout.read()
```

### 12.2. Mẫu thích hợp cho lượng output vừa phải

```python
result = subprocess.run(
    [sys.executable, "-c", "print('ok')"],
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    timeout=10,
    check=False,
)
```

`run` sử dụng cơ chế thu output phù hợp (dựa trên `communicate`) để xử lý cả hai pipe trong quá trình đợi. Tuy nhiên, `capture_output`/`PIPE` có thể **tích lũy toàn bộ output trong RAM**: không dùng như một giải pháp mặc định cho dữ liệu nhiều GB.

### 12.3. Streaming và giới hạn tài nguyên

Với output lớn:

- Stream từng khối tới file/bộ xử lý có giới hạn thay vì thu hết RAM.
- Nếu tự dùng `Popen`, phải đọc đồng thời/điều phối stdout và stderr để tránh tắc.
- Chọn một logger có mức giới hạn, redaction và backpressure.
- Nếu merge `stderr` vào `stdout`, có thể mất khả năng phân biệt hai kênh và thứ tự ngữ nghĩa.
- Đóng handle/pipe sau khi dùng, xử lý timeout/cancel và chờ child theo API.

**Một process chạy mãi vì bị kẹt pipe không thể sửa bằng cách tăng timeout vô hạn.**

## 13. `cwd`: đường dẫn tương đối thuộc ngữ cảnh process con

API tạo tiến trình thường hỗ trợ chỉ định **working directory** riêng. Ví dụ Python:

```python
# Minh họa, không chạy nếu thư mục không tồn tại.
# subprocess.run([tool, "--config", "settings.json"], cwd="/trusted/project")
```

Child hiểu `settings.json` theo **working directory của child** (trừ khi tool có semantics path riêng). Điều này khác thư mục chứa executable và thư mục chứa source script.

### 13.1. Vì sao trên CI lại lỗi path?

Một IDE, shell interactive, cron, systemd unit, Windows Service và CI runner có thể khởi chạy app từ những thư mục khác nhau. Đường dẫn tương đối do đó trỏ tới những file khác hoặc không tồn tại.

Khi cần nhất quán:

- Sử dụng `cwd` tường minh và được phép truy cập.
- Dùng đường dẫn cấu hình đầy đủ khi phù hợp.
- Không giả định `.` là thư mục script.
- Xác minh root công việc, symlink và quyền của toàn đường dẫn.

### 13.2. `cwd` không phải sandbox

Đặt `cwd` vào một thư mục không ngăn child đọc/ghi những thư mục khác nếu OS cấp quyền. Nếu child có khả năng thực thi câu lệnh, nó vẫn có thể truy cập absolute paths.

Cần sandbox, container isolation hoặc quyền tối thiểu **riêng**, không dùng working directory như ranh giới an toàn.

## 14. Environment: truyền giá trị có chủ đích cho child

API process thường cho phép tạo **bản environment** cho child. Những biến quan trọng:

- `PATH`, `PATHEXT`: tìm executable theo shell/OS.
- `HOME`, `USERPROFILE`, `TMPDIR`, `TEMP`: thư mục user/tạm.
- `PYTHONPATH`, `PSModulePath`, `CLASSPATH`: module/class lookup.
- `LD_LIBRARY_PATH`, `DYLD_*` hoặc các cấu hình loader: thư viện native.
- `LANG`, `LC_ALL`, code page/locale: cách một số công cụ xử lý text.
- Token, URL, endpoint hoặc credential: có thể rất nhạy cảm.

### 14.1. Python: sao chép và chỉ chỉnh biến cần thiết

```python
import os
import subprocess
import sys

child_env = os.environ.copy()
child_env["DEMO_MODE"] = "test"

result = subprocess.run(
    [sys.executable, "-c", "import os;print(os.environ['DEMO_MODE'])"],
    env=child_env,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    check=True,
)

assert result.stdout.strip() == b"test"
```

Không sửa environment process cha. Nhưng **copy toàn bộ env** nghĩa là child cũng nhận các biến bí mật hiện có. Nếu child không đáng tin, thiết kế **allowlist** thay vì copy mù quáng; đồng thời cần bổ sung đúng các biến tối thiểu để runtime hoạt động.

### 14.2. Environment cũng không chứa NUL tùy ý

Các API hệ điều hành áp đặt cấu trúc cho environment: tên/giá trị không thể tùy ý chứa byte NUL; trên nhiều hệ tên không được chứa `=`. Windows có thêm các quy tắc case-insensitive cho environment names theo API thông thường.

Với dữ liệu nhị phân, dùng pipe/file/IPC, không encode tùy tiện thành environment value rồi kỳ vọng giữ nguyên mọi byte.

### 14.3. Đổi PATH của child có thể đổi executable được chọn

Nếu `executable` được tìm bằng tên và child environment có PATH khác, thư viện có thể dùng PATH của **parent** hoặc **child** tùy API/nền tảng khi tìm program. Ví dụ Python `subprocess` có các chi tiết khác nhau giữa POSIX/Windows liên quan `env` và `cwd` khi tìm executable.

Đối với công việc cần chặt chẽ, nên xác định **đường dẫn executable tuyệt đối tin cậy** trước khi tạo process và kiểm tra version, không dựa vào PATH inheritance ngầm.

## 15. Tài khoản process, quyền và handles kế thừa

Giữ nguyên dữ liệu không có nghĩa child được chạy với quyền cao hơn hoặc tự có file handle bạn muốn.

### 15.1. Quyền truy cập

- Trên Linux/Unix, child chịu UID/GID, nhóm, capabilities, mount/ACL và sandbox.
- Trên Windows, child thường nhận một access token phù hợp với launcher; UAC, DACL, privileges và share permissions có thể hạn chế.
- `cwd` tồn tại nhưng không có quyền traverse có thể khiến lời gọi thất bại.
- File input tồn tại nhưng thiếu quyền đọc vẫn không thể mở.
- Một executable không được phép thực thi sẽ không chạy chỉ vì arguments đã quote đúng.

**Đừng dùng root/Administrator để che lỗi quote hoặc path.**

### 15.2. File descriptors/handles

Trong POSIX, file descriptors có thể được kế thừa hoặc đóng khi `exec` tùy `FD_CLOEXEC` và cấu hình API. Windows có quy tắc handle inheritance riêng.

Rủi ro nếu cấu hình sai:

- Child giữ một pipe handle khiến parent **không bao giờ thấy EOF**.
- Child vô tình nhận socket, file hay credential handle không được phép.
- Một pipe chưa đóng khiến tiến trình treo khi đợi kết thúc.
- Cleanup thiếu dẫn đến leak file descriptors/handles.

Ưu tiên cấu hình mặc định an toàn của thư viện hiện đại, chỉ pass những handles cần thiết và đóng theo lifecycle rõ.

## 16. Thời gian chạy, timeout và dọn tài nguyên

Một process có thể không kết thúc vì đợi input, kẹt pipe, deadlock nội bộ hoặc đang thực hiện tác vụ lâu. Một API tốt nên hỗ trợ:

- Timeout hợp lý cho công việc.
- Cancellation theo vòng đời request/job.
- Đóng stdin khi đã gửi đủ dữ liệu để child nhận EOF.
- Thu stdout/stderr hoặc chuyển stream theo chính sách.
- Thu exit status và xử lý lỗi khi tạo process.
- Cleanup process và tài nguyên tạm mà không xóa nhầm.
- Kiểm soát cả **descendant processes** nếu child sinh cây process.

### 16.1. Timeout không luôn giết cả cây process

Ví dụ `subprocess.run(..., timeout=...)` có cơ chế xử lý timeout của **child được quản lý**, nhưng không có lời hứa chung rằng nó sẽ dừng mọi grandchild do child tạo. Tương tự, `Process.Kill()` hoặc `child.kill()` có semantics khác nhau theo OS và API/version.

Khi ứng dụng gọi tool có thể tạo tiến trình phụ, phải thiết kế **process group/session/job object** và cleanup đúng hệ điều hành nếu cần. Không đưa ra một lệnh `kill` chung cho Windows/Linux.

### 16.2. Phân biệt lỗi khởi chạy và lỗi khi child chạy

Hai nhóm lỗi:

1. **Không tạo được process**: executable không có, không đủ quyền, invalid working directory, argument không hợp lệ, hết tài nguyên.
2. **Child đã chạy rồi kết thúc nonzero**: lỗi nghiệp vụ, thiếu file, invalid options, dependency runtime, signal.

Trong Python, `FileNotFoundError` từ `subprocess.run` thường là lỗi **khởi chạy**, còn `CompletedProcess.returncode != 0` là lỗi **sau khi child đã chạy**. Cần log/monitor hai nhóm khác nhau.

## 17. Node.js: `spawn`/`execFile` khác `exec`

Node.js cung cấp nhiều cách tạo process:

| API | Cách dùng thường gặp | Lưu ý |
| --- | --- | --- |
| `spawn(file, args, options)` | Khởi chạy file với **argument array**, stream I/O. | Mặc định không shell, trừ khi bật `shell`. |
| `execFile(file, args, options, callback)` | Chạy executable và thu output qua callback/buffer. | Mặc định không shell; output thường bị giới hạn `maxBuffer`. |
| `exec(command, options, callback)` | Chạy **command string** qua shell. | Shell parsing, injection khi ghép input không tin cậy. |
| `fork(modulePath, args, options)` | Khởi chạy child Node.js chuyên cho module/IPC. | Không giống POSIX `fork()` thô. |

### 17.1. `spawn` với argument array

Ví dụ chỉ mô tả; file `worker.js` phải có thật và được tin cậy:

```javascript
const { spawn } = require("node:child_process");

const child = spawn(
  process.execPath,
  ["worker.js", "Báo cáo có dấu cách & ký tự |"],
  {
    shell: false,
    stdio: ["ignore", "pipe", "pipe"],
  }
);

const stdoutChunks = [];
const stderrChunks = [];

child.stdout.on("data", chunk => stdoutChunks.push(chunk));
child.stderr.on("data", chunk => stderrChunks.push(chunk));

child.on("error", error => {
  console.error("Failed to start:", error.message);
});

child.on("close", (code, signal) => {
  const stdout = Buffer.concat(stdoutChunks);
  const stderr = Buffer.concat(stderrChunks);
  // Chỉ decode nếu đã xác nhận encoding; nếu là binary, giữ Buffer.
  console.log({ code, signal, stdoutBytes: stdout.length, stderrBytes: stderr.length });
});
```

Đoạn này không giới hạn tổng bộ nhớ nên chỉ hợp lý với output nhỏ. Trong ứng dụng thật, dùng streaming/bounded buffering, cancellation, kiểm tra code/signal và phân biệt `error` với `close`.

### 17.2. Vì sao `exec` cần cẩn trọng?

```javascript
// KHÔNG dùng với tên file/đối số chưa tin cậy:
const command = "converter --input " + userFilename;
// exec(command);
```

`exec` yêu cầu shell xử lý command string. Nếu muốn chạy một executable với arguments, thường dùng `spawn` hoặc `execFile`, không dùng `exec` chỉ để tiện viết.

### 17.3. Batch files trên Windows

Trên Windows, `.bat`/`.cmd` không hoạt động như một native executable thông thường qua mọi API `execFile`/`spawn` mặc định. Node.js hướng dẫn sử dụng `exec`, `spawn` với `shell: true` hoặc khởi chạy CMD theo tình huống phù hợp.

Điều đó **lại tạo CMD parser boundary**. Chỉ truyền input đã được kiểm soát, tránh command string tùy ý; khi có thể, dùng executable/wrapper giao tiếp qua argv hoặc stdin.

## 18. Java: `ProcessBuilder` thay vì ghép lệnh

Java `ProcessBuilder` nhận các phần của command riêng, có thể cấu hình working directory, environment và redirection.

```java
import java.io.IOException;
import java.util.List;

public class Demo {
    public static void main(String[] args) throws IOException, InterruptedException {
        // Đây chỉ là ví dụ cấu trúc; tool có thể không tồn tại.
        ProcessBuilder pb = new ProcessBuilder(
            "/trusted/tools/converter",
            "--input",
            "Báo cáo quý 4.csv",
            "--format",
            "json"
        );

        // pb.directory(new java.io.File("/trusted/project"));
        // pb.environment().put("DEMO_MODE", "test");
        // Process process = pb.start();
        // ... đọc stdin/stdout/stderr thích hợp ...
        // int code = process.waitFor();
    }
}
```

`ProcessBuilder` không tự gọi shell để parse `"--input"` và filename như một command string. Nhưng trên Windows, JVM vẫn phải serialize arguments thành command line, và child parser có thể đặc thù.

### 18.1. Không dùng `Runtime.exec(String)` như một shell đa nền tảng

Một lời gọi Java như `Runtime.exec("converter --input filename")` **không phải** API “chạy câu lệnh Bash”. Nó có thể tokenize string theo cách khác shell và không giữ quoting như người viết nghĩ. Với arguments, ưu tiên `ProcessBuilder(String...)` hoặc overload nhận danh sách các phần.

### 18.2. Streams trong Java phải được xử lý

Đừng chỉ `waitFor()` nếu child đang ghi nhiều stdout/stderr vào pipes chưa được đọc; có nguy cơ deadlock. Dùng redirects được thiết kế phù hợp hoặc xử lý streams đồng thời, kiểm soát dung lượng và lifecycle.

`ProcessBuilder.redirectErrorStream(true)` có thể gộp stderr vào stdout, nhưng **làm mất việc phân biệt** hai luồng; không chọn nếu protocol nghiệp vụ cần tách chúng.

## 19. Go: `os/exec.Command` và output bytes

Go cung cấp `os/exec` để gọi executable với arguments; nó **không tự chạy shell** khi dùng `exec.Command`.

```go
package main

import (
    "fmt"
    "os"
    "os/exec"
)

func main() {
    tool := "/trusted/tools/converter" // Ví dụ, không giả định tồn tại.
    filename := "Báo cáo quý 4.csv"

    cmd := exec.Command(tool, "--input", filename, "--format", "json")
    // cmd.Dir = "/trusted/project"
    // cmd.Env = append(os.Environ(), "DEMO_MODE=test")

    _ = cmd
    fmt.Println("Example has", len(filename), "bytes in its Go string")
}
```

Dùng `cmd.Output()` nếu cần stdout bytes theo ngữ cảnh và `cmd.CombinedOutput()` nếu muốn cả stderr (nhưng khi gộp sẽ mất phân loại kênh). Các API đó có thể **tích lũy output trong bộ nhớ**.

### 19.1. Lưu ý `len` của Go string

Trong Go, `len(string)` đếm **byte** của nội dung UTF-8 được biểu diễn trong string, không phải số code point Unicode. Vì vậy `len(filename)` trong ví dụ **không** đo số ký tự con người thấy.

Nếu cần xử lý Unicode theo code points, dùng `utf8.RuneCountInString` hoặc range semantics phù hợp. Nếu cần bảo toàn argument, so trực tiếp chuỗi ở child, không cắt theo số byte tùy tiện.

### 19.2. Timeout/cancel ở Go

Với job có thể kéo dài, `exec.CommandContext(ctx, ...)` hỗ trợ cancellation theo context. Cũng như các API khác, dừng một process không tự bảo đảm dừng toàn bộ descendants; cần thiết kế process lifecycle theo OS.

## 20. .NET: `ProcessStartInfo.ArgumentList` và ranh giới Windows

Trong .NET hiện đại, `ProcessStartInfo` có `ArgumentList` để thêm từng argument, giúp tránh tự nối chuỗi.

```csharp
using System;
using System.Diagnostics;

var psi = new ProcessStartInfo
{
    FileName = "/trusted/tools/converter", // Ví dụ, không mặc định tồn tại.
    UseShellExecute = false,
    RedirectStandardOutput = true,
    RedirectStandardError = true,
};

psi.ArgumentList.Add("--input");
psi.ArgumentList.Add("Báo cáo quý 4.csv");
psi.ArgumentList.Add("--format");
psi.ArgumentList.Add("json");

// using var process = Process.Start(psi);
// ... đọc streams, chờ kết thúc và lấy ExitCode ...
```

**Điều kiện quan trọng:**

- `ArgumentList` thuộc các **.NET implementations hiện đại**; không mặc định có trong `.NET Framework` mà Windows PowerShell 5.1 dùng.
- `UseShellExecute = false` chọn cơ chế tạo process phù hợp và cho phép redirect streams trong ngữ cảnh hỗ trợ; không nên lẫn với “không chạy ứng dụng shell” trong mọi trường hợp.
- Trên Windows, vẫn có **bước serialize argument list thành command line** và parser của child.
- Trên Linux, process creation dùng những cơ chế POSIX tương ứng.

### 20.1. `Arguments` là một chuỗi

`ProcessStartInfo.Arguments` là **một string**. Nếu tự nối:

```csharp
// KHÔNG dùng với userFilename chưa tin cậy:
psi.Arguments = "--input " + userFilename;
```

bạn tự chịu trách nhiệm cách ứng dụng parse. Trong .NET hiện đại, khi có thể, ưu tiên `ArgumentList`. Không trộn `ArgumentList` và `Arguments` với kỳ vọng chúng tự hợp nhất như bạn muốn.

### 20.2. PowerShell `Start-Process -ArgumentList` chưa chắc bảo toàn mảng

Tên tham số `-ArgumentList` của `Start-Process` có thể khiến người học nghĩ nó tương đương hoàn toàn `ProcessStartInfo.ArgumentList`, nhưng trên một số phiên bản PowerShell, cmdlet **ghép các phần tử thành chuỗi** trước khi tạo process. Vì vậy các chuỗi chứa nháy, khoảng trắng hoặc argument rỗng có thể cần kiểm tra khác.

Không lấy một đoạn code `Start-Process -ArgumentList @(... )` làm bằng chứng rằng child nhận đúng argv trong mọi phiên bản. Với bài toán yêu cầu dữ liệu tuyệt đối, dùng API có hợp đồng rõ, chạy regression test tại child và chọn runtime phù hợp.

## 21. PowerShell: call operator, native argument passing và phiên bản

Trong PowerShell, call operator `&` gọi command theo path hoặc command expression:

```powershell
$exe = 'C:\Trusted\Tools\converter.exe'  # Chỉ là đường dẫn minh họa.
$argsForTool = @('--input', 'Báo cáo quý 4.csv', '--format', 'json')

# Chỉ khi exe tồn tại và đã được kiểm tra:
# & $exe @argsForTool
# $code = $LASTEXITCODE
```

**Không** ghép một chuỗi rồi đưa cho `Invoke-Expression`:

```powershell
# KHÔNG an toàn với input chưa tin cậy:
# Invoke-Expression ("& " + $exe + " --input " + $filename)
```

`Invoke-Expression` có thể **phân tích dữ liệu như mã PowerShell**. `& $exe @argsForTool` giữ ý định tách arguments tốt hơn khi gọi native executable, với các điều kiện về phiên bản và parser.

### 21.1. Khác biệt Windows PowerShell 5.1 và PowerShell 7.3+

Windows PowerShell 5.1 có cơ chế legacy native argument passing, có thể làm mất argument rỗng hoặc thay cách quote trong một số trường hợp. PowerShell 7.3+ bổ sung các cải tiến và biến như `$PSNativeCommandArgumentPassing`, với những chế độ có tác động riêng trên Windows.

**Không giả định** `& $exe @args` tạo argv giống hệt trên mọi phiên PowerShell, nhất là khi:

- Có argument rỗng `''`.
- Có dấu nháy literal bên trong.
- Có backslash trước dấu nháy.
- Đích là `.bat`/`.cmd` hoặc Windows legacy program.
- Native tool tự dùng parser command line đặc biệt.

Trong các tình huống này phải test bằng executable đích hoặc một chương trình nhỏ in lại args nhận được.

### 21.2. Stop-parsing token `--%`

PowerShell trên Windows có stop-parsing token `--%` cho một số ngữ cảnh native command. Nó có giới hạn về mở rộng biến và phạm vi áp dụng; không phải bộ quote portable cho PowerShell trên Linux/macOS hoặc một cách thay thế `ArgumentList`.

Đặc biệt không dùng `--%` để cố “cứu” command đã được ghép từ dữ liệu không tin cậy.

## 22. CMD, `cmd /c` và nhiều tầng parser

CMD có các metacharacters như `&`, `|`, `<`, `>`, `^`, `%`, `!`, `(`, `)`. `cmd /d /c ...` yêu cầu CMD parse một **command string**. Một số token còn có thể được mở rộng ở những thời điểm khác nhau khi nằm trong khối ngoặc hoặc có `DelayedExpansion`.

### 22.1. Vì sao “quote bằng dấu nháy kép” chưa đủ?

Nếu một giá trị chứa dấu nháy do người dùng kiểm soát, việc nối:

```bat
rem KHONG AN TOAN neu INPUT chua duoc tin cay:
rem cmd /d /c converter --input "%INPUT%"
```

có thể làm dấu nháy phá ranh giới, rồi ký tự tiếp theo bị hiểu là command syntax. `call` còn có thể gây **re-expansion**. Không viết một hàm sanitize thủ công chỉ bằng replace `&` thành `^&` rồi xem là an toàn cho mọi lớp parse.

### 22.2. `start` có một đối số “title” đặc biệt

Trong CMD:

```bat
start "" /wait "C:\Trusted\Tools\converter.exe" "--help"
```

Chuỗi rỗng đầu sau `start` thường là **window title** trong cú pháp CMD, không phải argument rỗng gửi cho chương trình đích. `/wait` yêu cầu chờ theo cơ chế `start`.

Điều này minh họa rằng **shell grammar có thể thêm tham số có ý nghĩa riêng**, không thể suy từ việc bạn nhìn thấy hai dấu nháy trên dòng lệnh.

### 22.3. Batch-to-batch cần `call` để quay lại

Trong file batch:

```bat
call ".\trusted-child.cmd"
set "CHILD_STATUS=%ERRORLEVEL%"
```

`call` là cơ chế điều khiển luồng khi gọi batch khác rồi trở về caller; **nó không giúp argument escaping trở nên an toàn**. Khi child batch nhận dữ liệu tùy ý, cách `%1`, `%~1`, `%*` mở rộng có thể thêm rủi ro.

## 23. Dữ liệu không tin cậy: bốn loại injection phải tách

| Lớp | Ví dụ | Rủi ro |
| --- | --- | --- |
| **Shell command injection** | Ghép user text vào `bash -c`, `cmd /c`, `Invoke-Expression`. | Dữ liệu trở thành command syntax. |
| **Option/argument injection** | Filename `--output=...` gửi cho CLI. | CLI hiểu dữ liệu thành option điều khiển. |
| **Module/executable path hijacking** | `PATH`, `PYTHONPATH`, `PSModulePath`, DLL loader path trỏ folder writable. | Chạy nhầm code/executable không tin cậy. |
| **Payload parser injection** | CLI coi argument là SQL, regex, config, template hoặc URL điều khiển. | Đã giữ argv nhưng vẫn bị parser nghiệp vụ diễn giải. |

**Không có một lệnh escape khắc phục cả bốn loại.**

### 23.1. Nguyên tắc thiết kế

1. **Chọn executable tin cậy** bằng absolute path khi cần.
2. Truyền **arguments tách phần tử**, không shell khi không cần.
3. Xác minh **CLI semantics** và dùng `--` khi chương trình hỗ trợ.
4. Truyền dữ liệu lớn/nhị phân qua stdin hoặc file có contract rõ.
5. Không đưa dữ liệu chưa tin cậy vào `-c`, `/c`, `-Command` hay một lệnh shell string.
6. Không đưa thư mục không tin cậy vào search paths.
7. Giữ quyền process tối thiểu và giới hạn tài nguyên.
8. Đọc stdout/stderr theo protocol, kiểm tra return code.
9. Test cả edge cases và cả tình huống malicious-looking **như dữ liệu**, không thực thi payload.
10. Review mọi điểm child tự parse một argument thành cấu hình hoặc code.

### 23.2. Cẩn trọng với secrets

Arguments có thể xuất hiện trong process listings, diagnostics, telemetry hoặc crash dumps tùy OS/tool. Environment cũng có rủi ro bị lộ qua log và process inspection.

Với credentials:

- Ưu tiên cơ chế secret manager/credential helper được quản lý.
- Dùng stdin, pipe/IPC được bảo vệ hoặc API xác thực chuyên dụng khi tool hỗ trợ.
- Tránh đưa token vào `argv`, shell history và log.
- Giới hạn quyền người dùng, file descriptor và thời gian tồn tại của secret.
- Không coi stdin tự động bảo mật tuyệt đối: còn phải xét process trust, logging, permission và bộ nhớ.

## 24. Mã hóa, locale và Unicode qua API process

Một phần tử argument trong Python/Java/.NET thường là **chuỗi Unicode** ở cấp ngôn ngữ. Nhưng:

- Unix APIs có thể dùng byte strings và locale/filesystem encoding.
- Windows APIs thường dùng UTF-16 (`CreateProcessW`), nhưng chương trình đích có thể dùng ANSI APIs/legacy code pages.
- stdout/stderr là streams; chương trình native tự quyết định encoding của nó.
- Terminal font/rendering không phải bằng chứng byte đã được giữ nguyên.

### 24.1. Chuỗi `é` và byte khác nhau

`é` là U+00E9. Khi encode:

```text
UTF-8:     C3 A9
UTF-16LE:  E9 00
```

Cả hai đều có thể biểu diễn **cùng ký tự**. Kiểm tra equality của arguments Unicode khác với so raw stdout bytes. Bài thử phần 7 xác nhận **chuỗi argument**, bài thử phần 9 xác nhận **byte pipe**.

### 24.2. Dữ liệu đã mất không thể “chuyển lại” bằng cách đổi code page

Nếu encoder thay một ký tự không biểu diễn được bằng `?`, dữ liệu gốc không còn trong stream. Nếu decoder thay byte sai bằng `�`, bạn cần **byte gốc** để giải mã lại.

Đừng chạy liên tiếp nhiều lượt encode/decode chỉ để chữ trông hợp lý. Xác định encoding từ hợp đồng của child, dùng strict decoder và giữ bản raw khi cần debug.

### 24.3. Newline và độ dài

Khi bật text mode, thư viện có thể chuyển `\r\n` ↔ `\n`. Nếu protocol nhạy cảm với line endings, checksum hoặc nội dung binary, dùng byte mode.

Nếu giao thức chỉ là text records, định nghĩa rõ newline policy, BOM, lỗi decode và record framing. Không dùng `splitlines()` để tách payload mà newline có thể nằm bên trong một trường.

## 25. Quan sát tiến trình con mà không làm thay đổi dữ liệu

Để debug chính xác, **không chỉ in một command string tái tạo** rồi đoán child nhận gì. Hãy ghi những thông tin thích hợp:

- Executable path/version đã được xác minh.
- Số argument và **độ dài/phân loại** từng argument, không log bí mật.
- Environment variable **names** quan trọng đã đặt hay chưa.
- Working directory của child.
- Kiểu stdin/stdout: bytes hay text, encoding tường minh.
- Exit status, timeout và error category.
- Thời gian bắt đầu/kết thúc, mức tài nguyên.
- Kết quả round-trip test với **dữ liệu giả không nhạy cảm**.

### 25.1. Vì sao câu “Tôi đã escape đúng” chưa đủ?

Nếu bạn chỉ log:

```text
converter --input "a b.txt"
```

không thể biết đó là:

1. Một string dành cho shell.
2. Một object `ArgumentList` được trình bày như string để debug.
3. Một raw Windows command line.
4. Một output do CLI tự format lại sau khi parse.

**Dấu nháy trong log không chứng minh dấu nháy đã/đang là dữ liệu thật hay chỉ là ký hiệu hiển thị.**

### 25.2. Giao thức JSON giúp test arguments

Child test có thể xuất JSON array chứa từng argument nhận được, với `ensure_ascii`/UTF-8 hoặc JSON encoder phù hợp. Parent parse và so **phần tử**, không so command string hiển thị.

Nếu child là native tool không thể thay đổi, dùng một **wrapper test được kiểm soát** hoặc integration test qua API/behavior chính thức. Không đưa thử nghiệm input độc hại vào production.

## 26. Những lỗi thường gặp và cách phân loại

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Path có dấu cách thành nhiều phần | Ghép command string / shell split. | Dùng argument list; test argv của child. |
| Dấu `&` làm chạy hai lệnh | CMD/Bash metacharacter bị parse. | Loại bỏ shell string cho data. |
| `''` biến mất | Native argument passing legacy/quoting. | Test zero-length argument theo OS/runtime. |
| Dấu `"`/`\` mất hoặc nhân đôi | Windows quoting/parser mismatch. | Xác minh serializer và parser của executable. |
| `--name` bị coi là option | CLI option parser. | `--` khi được hỗ trợ hoặc validation/path strategy. |
| Unicode sai nhưng bytes được truyền | Sai encoding decode/encode/legacy API. | Thu raw bytes, kiểm tra contract. |
| `stdout` có byte `00`, decode sai | Dữ liệu nhị phân hoặc UTF-16. | Giữ bytes/đọc BOM, decode đúng. |
| Child “treo” | Pipe đầy, chưa đóng stdin, chờ tương tác. | `communicate`/streaming và EOF. |
| Timeout nhưng process phụ còn chạy | Chỉ dừng direct child. | Quản lý process group/tree/job object. |
| Tool chạy đúng bản trong terminal nhưng sai ở CI | PATH/cwd/env/launcher khác. | Log đường dẫn executable và version tin cậy. |
| `FileNotFoundError` từ API | Không tạo được child/path/cwd/loader. | Phân biệt spawn failure với child nonzero. |
| Có output nhưng status nonzero | Child báo lỗi sau/giữa khi in dữ liệu. | Thu returncode và validate output contract. |
| `stderr` có dữ liệu nhưng status 0 | Warning/progress được ghi stderr. | Theo tài liệu tool; không mặc định fail. |
| Script `.cmd` với `shell=False` vẫn có CMD parsing | Batch file cần CMD interpreter trên Windows. | Test riêng Windows, không tin giả định array tuyệt đối. |
| `Start-Process -ArgumentList` sai arguments | Cmdlet có thể join phần tử thành string. | Dùng API thích hợp và argv round-trip test. |
| Tool đọc sai file tương đối | Child `cwd` khác kỳ vọng. | Đặt cwd/path rõ và kiểm tra quyền. |
| Secrets lộ trong log | In command/env/raw stderr chứa token. | Redaction, protocol secrets thích hợp. |
| Một biến môi trường không tới child | Env bị lọc/thay bởi launcher. | Kiểm tra child environment theo quyền phù hợp. |
| Child báo missing DLL/shared lib | Lỗi loader/dependency, không phải argv. | Kiểm tra loader search, ABI, permission. |

## 27. Thiết kế interface CLI để dữ liệu không bị hiểu thành mã lệnh

Nếu bạn **viết chính chương trình con**, hãy thiết kế interface dễ gọi an toàn:

1. Nhận arguments theo parser xác định, có `--` để kết thúc options nếu phù hợp.
2. Có `--input-file`, `--output-file` hoặc `--input -` (stdin) với semantics rõ.
3. Không âm thầm thực thi shell command được ghép từ filename.
4. Có chế độ đọc JSON/NDJSON hoặc binary stream khi payload phức tạp.
5. Tách dữ liệu stdout khỏi diagnostics stderr khi có thể.
6. Công bố stdout encoding và newline policy.
7. Dùng exit codes có bảng ý nghĩa công khai.
8. Cung cấp option non-interactive để không chờ terminal trong CI.
9. Xác nhận đường dẫn bằng API file và quyền thực tế, không chỉ string prefix.
10. Không làm mất ký tự Unicode trong log/error message.
11. Có giới hạn kích thước/timeout để tránh resource exhaustion.
12. Cung cấp lệnh kiểm tra phiên bản/capabilities không gây side effect.

Một interface rõ ràng giúp caller viết code **không cần shell** và tích hợp dễ hơn trên Windows/Linux/macOS.

## 28. Quy trình CI kiểm chứng từ đầu đến cuối

Một job đáng tin cần test các lớp riêng:

### Bước 1 — Pin runtime và tool

Chỉ định phiên bản Python/Node/Java/.NET/Go và executable con; tránh dựa vào PATH tùy ý.

### Bước 2 — Test argv round-trip

Dùng những mẫu:

```text
plain
one two
<chuỗi rỗng>
a"b
path\with\backslashes
a&b|c
--looks-like-option
Việt 😀
line1<newline>line2
```

Khi test, **chúng là dữ liệu**, không phải command để shell xử lý.

### Bước 3 — Test bytes stdin/stdout

Thử byte:

```text
00 01 0A 0D C3 A9 FF
```

Chỉ dùng byte mode khi cần **nguyên byte**; test hash/equality, không chỉ hiển thị terminal.

### Bước 4 — Test lỗi và resource limits

- Executable không tồn tại.
- Invalid working directory.
- Input bị từ chối bởi CLI.
- Child trả nonzero.
- Child ghi stderr.
- Child chờ stdin hoặc quá timeout.
- Output lớn hơn giới hạn buffer.
- Process bị cancel trong lúc đang ghi.

### Bước 5 — So sánh nền tảng

Chạy trên **những hệ được sản phẩm hỗ trợ**:

| Nền tảng | Vấn đề trọng tâm |
| --- | --- |
| Linux + Python/Node/Go | `execve` arguments, POSIX path, locale, signals, loader. |
| macOS | POSIX arguments, dyld, filesystem, sandbox, encoding. |
| Windows + Python/.NET | `CreateProcessW`, quoting/backslash, empty arguments, command line parser. |
| Windows + CMD/PowerShell | Batch parser, native argument passing theo version, code page. |

### Bước 6 — Quan sát nhưng không rò thông tin

Ghi loại lỗi, lengths, status và metadata không nhạy cảm; **không dump token từ argv/env**, dữ liệu khách hàng hay file tạm.

### Bước 7 — Định nghĩa rollback

Nếu thay process API từ string sang argument list làm một công cụ legacy thay hành vi, phải có test regression và kế hoạch quay lại phiên bản wrapper trước hoặc thay tool an toàn, **không đưa command string chưa tin cậy trở lại chỉ để hết lỗi tạm thời**.

## 29. Checklist trước khi đưa lời gọi tiến trình vào production

- [ ] Executable có nguồn tin cậy, path và version rõ?
- [ ] API nhận argument **list** thay vì shell command string?
- [ ] Nếu dùng shell, việc dùng shell có thật sự cần thiết và input đã được giới hạn?
- [ ] Tập arguments có thể chứa dấu cách, nháy, backslash, Unicode hoặc chuỗi rỗng?
- [ ] Đích `.bat`/`.cmd` hay shell `-c` có thêm parser boundary?
- [ ] CLI có nhận `--` hay quy tắc riêng cho operands bắt đầu bằng `-`?
- [ ] Có byte NUL/payload lớn cần truyền qua stdin/file?
- [ ] Cần so sánh chuỗi Unicode hay raw bytes?
- [ ] stdout/stderr encoding được định nghĩa và decode strict khi phù hợp?
- [ ] Có cơ chế tránh deadlock khi đọc hai pipes?
- [ ] Có giới hạn output memory và thời gian chạy?
- [ ] Đã xử lý exit status, lỗi spawn và timeout riêng?
- [ ] CWD và các đường dẫn tương đối đã kiểm soát?
- [ ] Environment được allowlist hoặc truyền tối thiểu?
- [ ] Child có quyền file/working directory phù hợp và không chạy đặc quyền thừa?
- [ ] Search paths của executable/module/DLL có đáng tin?
- [ ] File descriptors/handles được đóng và không lộ sang child?
- [ ] Quá trình cleanup xử lý descendant processes khi cần?
- [ ] Không truyền credential qua argv/log?
- [ ] Đã test Windows/POSIX thực thay vì chỉ kiểm tra một shell trên dev machine?

## 30. Bài thực hành

### Bài A — Một tên file, nhiều phần tử hay một phần tử?

Cho filename:

```text
Báo cáo quý 4 (bản cuối).csv
```

Thiết kế `executable` và `args` để filename đến child như **một argument duy nhất**. Giải thích vì sao ghép filename vào command string chưa quote sẽ làm sai semantics.

### Bài B — Xác định shell boundary

Phân loại những cách gọi sau: dùng shell hay không dùng shell?

```python
subprocess.run([tool, "--input", filename], shell=False)
subprocess.run("tool --input " + filename, shell=True)
```

```javascript
spawn(tool, ["--input", filename], {shell: false});
exec("tool --input " + filename);
```

Nêu nguy cơ của mỗi cách với input chứa dấu nháy và `&`.

### Bài C — POSIX argv và giới hạn NUL

Tại sao một argument POSIX có thể chứa dấu xuống dòng nhưng không chứa byte `00`? Nếu payload là binary có byte NUL, chọn stdin, file hay argument? Cần định nghĩa framing như thế nào?

### Bài D — Windows không có argv API chuẩn như execve

So sánh `execve(path, argv, envp)` với `CreateProcessW`. Vì sao Python/.NET vẫn cung cấp argument list trên Windows? Tại sao một executable tự parse raw command line có thể nhận dữ liệu khác chương trình dùng Microsoft C runtime?

### Bài E — Python argv round-trip

Chạy ví dụ phần 7 trong một môi trường Python 3 thử nghiệm. Thêm mẫu `"--looks-like-option"` và `'"quoted"'`. Xác nhận JSON array nhận từ child có **đúng số phần tử và giá trị**. Những kết luận nào bài thử không được phép suy rộng cho mọi executable?

### Bài F — Chuỗi rỗng và dấu nháy

Với dữ liệu:

```text
["", "a b", "x\"y", "a\\b"]
```

Hãy giải thích khác nhau giữa **dữ liệu chuỗi trong một ngôn ngữ lập trình** và **cách biểu diễn/quote để shell parse**. Vì sao một câu log command string không chứng minh child đã nhận đúng argument rỗng?

### Bài G — Option injection

Một file hợp lệ có tên `--verbose`. Cho dù filename được truyền thành một argument, vì sao CLI có thể hiểu nhầm? Khi nào `--` hữu ích? Nếu CLI không hỗ trợ nó, cần làm gì?

### Bài H — Binary stdin/stdout

Chạy ví dụ phần 9.1 và kiểm tra equality của `result.stdout` với payload có NUL, CRLF, UTF-8 và `FF`. Vì sao `.decode("utf-8", errors="strict")` sẽ không thành công với toàn payload? Khi nào nên dùng binary mode?

### Bài I — stdout/stderr và status

Một tool xuất JSON hợp lệ lên stdout rồi trả exit code `3`. Một tool khác ghi warning lên stderr nhưng trả `0`. Thiết kế cách parent phân loại cả hai. Vì sao “có stdout” và “có stderr” đều không đủ quyết định thành công?

### Bài J — Deadlock do pipe

Vì sao `Popen(stdout=PIPE, stderr=PIPE)` rồi `wait()` trước khi đọc có thể treo? `communicate` hoặc `subprocess.run` giúp thế nào? Nếu output cực lớn, vì sao vẫn phải dùng streaming/bounded buffers?

### Bài K — Unicode và code page

Cho `é` có byte `C3 A9` khi encode UTF-8 và `E9 00` trong UTF-16LE. Nếu một chương trình Windows legacy dùng code page khác, lỗi có thể xuất hiện tại bước nào? Vì sao đổi font terminal không sửa dữ liệu đã encode sai?

### Bài L — Node child_process

Phân biệt `spawn`, `execFile`, `exec`, `fork`. Chọn API cho ba tình huống: tool xuất file lớn qua stdout; một tool in ít text; tác vụ Node module cần IPC. Nêu rủi ro dùng `shell: true` với filename tùy ý.

### Bài M — Java ProcessBuilder

Một Java app cần chạy một native CLI với filename chứa khoảng trắng. Viết `ProcessBuilder` truyền từng argument riêng và chỉ định `directory` khi cần. Vì sao `Runtime.exec(String)` không được coi là shell parser đa nền tảng?

### Bài N — Go exec.Command

Viết mô tả Go `exec.Command(tool, "--input", filename)` và giải thích vì sao `len(filename)` không phải số code point Unicode. Với job có timeout, vì sao chọn `CommandContext` và vẫn cần quan tâm process descendants?

### Bài O — .NET ArgumentList

Trong .NET hiện đại, phân biệt `ProcessStartInfo.ArgumentList` và `Arguments`. Tại sao `UseShellExecute=false` hữu ích cho redirect và vì sao Windows vẫn còn parser của child? Windows PowerShell 5.1 có luôn dùng được cùng API mới không?

### Bài P — PowerShell `&` và Start-Process

So sánh `& $exe @argsForTool`, `Start-Process -ArgumentList`, và `Invoke-Expression`. Vì sao `Start-Process` nhận một mảng vẫn có thể tạo chuỗi arguments không như mong đợi? Tại sao PowerShell 7.3+ cần test khác với Windows PowerShell 5.1?

### Bài Q — CMD và batch

Một tên file chứa `&`, `%` và `!` được truyền qua `cmd.exe /c` tới batch script. Liệt kê các pha parser có thể ảnh hưởng dữ liệu, nhất là delayed expansion và `call`. Tại sao không thể dùng một hàm escape Bash cho CMD?

### Bài R — Environment và CWD

Một child hoạt động trong terminal nhưng fail ở CI. Lập checklist: executable absolute path, current working directory, `PATH`, module paths, locale, child `env`, process identity và quyền. Vì sao truyền toàn bộ environment không tự là an toàn?

### Bài S — Secrets và process listing

Một ứng dụng gửi token bằng argument `--token ...`. Nêu các đường rò tiềm năng như process listing/log/telemetry. Nếu tool hỗ trợ stdin hoặc credential helper, giải thích cách giảm nguy cơ và những rủi ro vẫn còn.

### Bài T — Case study tổng hợp

Một service Windows gọi CLI qua CMD, nhận filenames từ API, thu stdout là text theo code page không rõ; service thỉnh thoảng treo khi CLI in nhiều stderr. Thiết kế kế hoạch sửa:

1. Xác định executable và bản CLI.
2. Tránh CMD parser nếu tool hỗ trợ native argv.
3. Test filename dấu cách, dấu nháy, `&`, `!`, Unicode và chuỗi rỗng.
4. Giải quyết option injection theo contract CLI.
5. Nếu CLI chỉ có batch wrapper, thiết kế boundary và validation riêng.
6. Thu stdout/stderr **đồng thời**, có giới hạn và timeout.
7. Xác định encoding đầu ra từ byte và tài liệu tool.
8. Kiểm tra exit status, lỗi launch và deadline.
9. Chạy regression tests theo Windows PowerShell 5.1/PowerShell 7+/CMD khi liên quan.
10. Giới hạn quyền, CWD, environment, secrets và cleanup theo vòng đời service.

Giải thích vì sao **thêm dấu nháy vào command string** chỉ có thể sửa một trường hợp nhỏ, không xử lý nguyên nhân đầy đủ.

**Kết quả cần đạt:** người học hiểu **danh sách `argv` khác shell command string**, POSIX `execve` khác Windows `CreateProcessW`, biết dùng API process của Python/Node/Java/Go/.NET, nhận diện CMD/Bash/PowerShell parser boundary, giữ đúng argument rỗng/Unicode/ký tự đặc biệt qua round-trip test, chuyển dữ liệu nhị phân bằng stdin/stdout dạng byte, kiểm tra encoding/status, tránh deadlock/timeout leak, và áp dụng kiểm soát đường dẫn, environment, quyền tối thiểu để gọi tiến trình an toàn, có thể kiểm chứng.

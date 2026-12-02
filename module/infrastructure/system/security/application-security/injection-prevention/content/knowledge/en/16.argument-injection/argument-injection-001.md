# Argument injection là gì? Ranh giới giữa dữ liệu và tùy chọn dòng lệnh

## 1. Khái niệm cốt lõi

**Argument injection** là tình huống dữ liệu không đáng tin cậy được truyền cho một chương trình dưới dạng **đối số dòng lệnh** (command-line arguments), nhưng chương trình đích lại **diễn giải đối số đó như tùy chọn, cờ điều khiển, tên subcommand hoặc tham số mang ý nghĩa điều khiển ngoài dự kiến**. Hệ quả là hành vi của chương trình có thể khác mục đích mà ứng dụng gọi chương trình muốn thực hiện.

Một dạng rất thường gặp là **option injection**: giá trị mà ứng dụng coi là dữ liệu bắt đầu bằng `-` hoặc `--` và được chương trình đích phân tích như một option. Điều này vẫn có thể xảy ra khi ứng dụng sử dụng API thực thi tiến trình **không đi qua shell**, ví dụ Python `subprocess.run([...], shell=False)`, Node.js `spawn(..., {shell: false})` hoặc Java `ProcessBuilder`.

Bài thuộc chương **Argument injection** trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module này tìm hiểu các dạng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng các kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Bài tập trung vào **ngữ pháp đối số của chương trình đích**, nơi phòng vệ phù hợp không chỉ là tránh shell mà còn phải kiểm soát **cấu trúc argv, option parser, đường dẫn, quyền và tác dụng phụ**.

### Mục tiêu học tập

Sau khi học, bạn có thể:

- Phân biệt **shell command injection**, **argument/option injection** và các lỗi liên quan như path traversal hoặc SSRF.
- Giải thích ý nghĩa của `argv`, option parser, positional operand, subcommand và ký hiệu `--`.
- Nhận diện trường hợp `shell=False` hoặc `execFile` **chưa đủ** để ngăn tool nhận cờ không mong muốn.
- Thiết kế API chỉ nhận **dữ liệu có kiểu**, allowlist lựa chọn và xây danh sách đối số **do server kiểm soát**.
- Dùng `--` hoặc option chuyên dụng như `-e` **khi chương trình đích thực sự hỗ trợ**, không giả định một quy tắc chung cho mọi CLI.
- Kiểm tra đường dẫn, môi trường, thư mục làm việc, quyền tiến trình, timeout và output.
- Viết regression test chứng minh giá trị đầu vào **không làm thay đổi vai trò của từng đối số**.

## 2. Mô hình thực thi: argv không phải một chuỗi lệnh shell

Một ứng dụng có thể muốn gọi một công cụ bên ngoài để tìm trong log, chuyển đổi hình ảnh, nén tệp hoặc xuất báo cáo. Tại mức trừu tượng, chương trình nhận:

~~~text
executable: /usr/bin/grep
argv:
  argv[0] = grep
  argv[1] = -F
  argv[2] = -n
  argv[3] = -e
  argv[4] = search term
  argv[5] = --
  argv[6] = /srv/app/logs/access.log
~~~

Trong nhiều hệ điều hành và runtime, đối số được biểu diễn thành những phần tử riêng của `argv`. Với chương trình sử dụng option parser, ý nghĩa của mỗi phần tử **phụ thuộc vị trí và quy tắc CLI**:

| Vai trò | Ví dụ | Ai nên quyết định? |
| --- | --- | --- |
| **Executable** | `/usr/bin/grep` | Ứng dụng/triển khai; không nhận đường dẫn lệnh tùy ý từ client. |
| **Option / flag** | `-F`, `-n`, `--output` | Ứng dụng từ các lựa chọn nghiệp vụ đã được allowlist. |
| **Option argument** | Đối số theo sau `-e` | Có thể là dữ liệu người dùng, nhưng phải đúng vị trí và kiểu. |
| **Positional operand** | Tên tệp, từ khóa, mã đối tượng | Kiểm tra hợp đồng; bảo vệ khỏi diễn giải thành option. |
| **Subcommand** | `convert`, `inspect`, `export` | Chọn từ nhánh nghiệp vụ cố định; không chấp nhận raw client token. |
| **Environment / working directory** | `PATH`, `HOME`, `cwd` | Cấu hình tin cậy với quyền và ranh giới tài nguyên rõ ràng. |

Không có đảm bảo rằng **mỗi argv element chỉ là dữ liệu thuần**. Chính ứng dụng đích xác định chúng là options, operands, config paths, code expressions hay subcommands.

~~~mermaid
flowchart TD
    A["HTTP / queue / file: dữ liệu chưa tin cậy"] --> B["Application code"]
    B --> C{"Gọi tiến trình bằng cách nào?"}
    C -->|"Chuỗi lệnh qua shell"| D["Shell parser: dấu nháy, pipeline, redirection"]
    C -->|"Danh sách argv, không shell"| E["Không qua shell parser"]
    D --> F["CLI option parser của tool"]
    E --> F
    F --> G{"Input nằm ở vị trí nào?"}
    G -->|"Operand đúng nghĩa"| H["Tool xử lý dữ liệu dự kiến"]
    G -->|"Option / subcommand / config"| I["Hành vi bị thay đổi"]
    H --> J["Cần kiểm tra quyền và giới hạn tài nguyên"]
    I --> K["Argument injection / option injection"]
~~~

Sơ đồ thể hiện một ranh giới quan trọng: **loại bỏ shell parser không đồng nghĩa loại bỏ parser của chính chương trình đích**.

## 3. Phân biệt shell command injection và argument injection

### 3.1. Shell command injection

Shell injection xảy ra khi dữ liệu được ghép vào **cú pháp lệnh shell** rồi được shell diễn giải. Ví dụ kiểu thiết kế không an toàn:

~~~python
# KHÔNG AN TOÀN: user_term trở thành một phần của shell command text.
import subprocess

command = "grep " + user_term + " /srv/app/logs/access.log"
subprocess.run(command, shell=True)
~~~

Đây là ranh giới dữ liệu → shell syntax, có thể bị ảnh hưởng bởi các ký tự hoặc biểu thức có vai trò đặc biệt đối với shell.

### 3.2. Argument injection dù không dùng shell

Một cách sửa chưa đầy đủ là:

~~~python
# Đã tránh shell parsing, nhưng còn rủi ro option parsing.
subprocess.run(
    ["grep", user_term, "/srv/app/logs/access.log"],
    shell=False,
    check=False,
)
~~~

Ở đây `user_term` được truyền làm **một argv element**. Nếu nó là một từ khóa thông thường, công cụ có thể tìm đúng. Nhưng khi đối số bắt đầu bằng dấu gạch ngang và parser của `grep` coi đó là option, **vai trò của đầu vào có thể thay đổi**.

Ví dụ minh họa không phá hoại: khi chương trình được truyền một đối số giống `--help` ở vị trí tìm kiếm, nhiều phiên bản `grep` có thể xử lý nó như yêu cầu trợ giúp thay vì như pattern cần tìm. Hành vi cụ thể phụ thuộc phiên bản và cú pháp công cụ.

Điểm yếu **không phải** vì người dùng “thoát khỏi chuỗi” hay chèn thêm dấu phân cách của shell. Điểm yếu là **người dùng có thể chọn token trùng cú pháp tùy chọn của tool**.

### 3.3. Bảng đối chiếu

| Thuộc tính | Shell injection | Argument/option injection |
| --- | --- | --- |
| Interpreter bị điều khiển | Shell như `sh`/`cmd.exe`/PowerShell | Option parser hoặc logic command của chính chương trình đích. |
| Điểm thường gặp | `shell=True`, `exec("command " + input)` | `spawn`/`execFile`/`subprocess.run(argv)` với dữ liệu ở vị trí option. |
| Đầu vào nguy hiểm theo ngữ cảnh | Dấu quote, toán tử shell, redirection, command substitution... | Cờ `-x`, `--option`, positional operand đặc biệt, subcommand, file cấu hình... |
| Truyền argv array có ích? | Có, thường tránh diễn giải bởi shell. | Có, nhưng **chưa đủ** nếu tool diễn giải operand thành option. |
| Cách khắc phục chính | Tránh shell, dùng API với executable và argv tách biệt. | Giới hạn argv grammar, option allowlist, tool-supported end-of-options, validation và ít quyền. |
| Hậu quả | Phụ thuộc shell/command được chạy. | Phụ thuộc các tính năng tool cung cấp và quyền tiến trình. |

Hai loại lỗi có thể đồng thời tồn tại. Cần sửa **cả shell boundary và CLI boundary** khi thiết kế tác vụ chạy công cụ.

## 4. Ví dụ thực tế với grep

Giả sử một API cho người dùng tra cứu log theo **từ khóa literal**. Bản thân việc tra cứu này cần giới hạn quyền đọc log; ở đây chỉ minh họa vấn đề argv.

### 4.1. Truyền từ khóa ở vị trí dễ bị hiểu là option

~~~python
import subprocess

def search_log_unsafe(term: str):
    return subprocess.run(
        ["/usr/bin/grep", term, "/srv/app/logs/app.log"],
        shell=False,
        text=True,
        capture_output=True,
        check=False,
    )
~~~

Dù đã có `shell=False` và không nối command string, tham số `term` vẫn nằm ở vị trí parser có thể xem là option. Một giá trị bắt đầu bằng `--` có thể ảnh hưởng hành vi, không phải tìm chuỗi literal như API công bố.

### 4.2. Dùng option chuyên dụng để chỉ rõ vai trò pattern

Với `grep` hỗ trợ `-e` và `-F`:

~~~python
import subprocess

def search_log_literal(term: str):
    if type(term) is not str or not (1 <= len(term) <= 128):
        raise ValueError("Invalid search term")
    if "\x00" in term:
        raise ValueError("NUL is not a valid argument byte")

    result = subprocess.run(
        [
            "/usr/bin/grep",
            "-F",       # Tìm chuỗi cố định, không phải regex.
            "-n",       # In số dòng (option do server quyết định).
            "-e", term, # Đối số theo sau -e là pattern.
            "--",       # Đánh dấu kết thúc options khi được hỗ trợ.
            "/srv/app/logs/app.log",
        ],
        shell=False,
        text=True,
        capture_output=True,
        timeout=3,
        check=False,
    )
    if result.returncode not in (0, 1):
        raise RuntimeError("Search tool failed")
    return result.stdout
~~~

Ý nghĩa từng lớp:

1. Executable là **đường dẫn cố định** do server chọn.
2. Options `-F` và `-n` được xác định bởi ứng dụng; client không cung cấp option.
3. `-e` chỉ định phần tử tiếp theo là **pattern**, kể cả khi pattern bắt đầu bằng dấu `-`.
4. `--` được công cụ hỗ trợ dùng để ngăn tên file phía sau bị phân tích thành option.
5. `timeout` và giới hạn độ dài đầu vào giảm khả năng tiến trình chạy không kiểm soát.

**Cảnh báo triển khai:** `capture_output=True` vẫn có thể giữ lượng output lớn trong bộ nhớ. Production cần giới hạn **kích thước kết quả**, phân trang/stream output và quyền xem log. Dù argv an toàn, người dùng vẫn không mặc nhiên được đọc mọi dòng log.

### 4.3. Vì sao `-e` và `--` có hai vai trò khác nhau?

| Cú pháp | Trong ví dụ grep | Ý nghĩa |
| --- | --- | --- |
| `-e pattern` | Chỉ rõ pattern được truyền dưới dạng operand của `-e`. | Ngăn pattern bắt đầu bằng `-` bị hiểu như option mới. |
| `-F` | Chọn so khớp literal, không regex. | Ngăn wildcard/regex metacharacter đổi semantics tìm kiếm nếu không được phép. |
| `--` | Kết thúc vùng nhận options của tool có hỗ trợ. | Giúp tên file `-something` được xem là operand. |
| `timeout` của host API | Giới hạn thời gian. | Giảm tác động tài nguyên, không sửa option injection một mình. |

Đừng suy rằng chỉ đặt dấu nháy quanh từ khóa hoặc escape ký tự shell sẽ xử lý được các vị trí trên: **shell quoting không điều khiển option parser của grep**.

## 5. `--` là end-of-options, nhưng không phải lá chắn phổ quát

Nhiều công cụ theo quy ước POSIX/GNU hiểu token `--` là **kết thúc danh sách tùy chọn**. Ví dụ:

~~~text
tool --fixed-option -- <untrusted-file-name>
~~~

Nhưng cách dùng cần thỏa **đồng thời**:

- Công cụ hoặc subcommand thực sự hỗ trợ `--`.
- `--` được đặt **trước những operand chưa tin cậy** nhưng **sau các option cố định cần thiết**.
- Đối số phía sau `--` không bị đưa vào **interpreter khác** mà chương trình tự gọi.
- Không có parser phụ hoặc API đặc thù biến operand thành **config path, URL, script hoặc một cú pháp riêng**.
- Quy tắc đường dẫn/authorization không bị bỏ qua chỉ vì ký tự `-` không còn mang nghĩa option.

Một số chương trình **không hỗ trợ `--`**, dùng cú pháp khác, hoặc có option parser riêng cho từng subcommand. Có chương trình đọc cả **file tên đặc biệt** hay các giá trị có ngữ nghĩa riêng sau khi xử lý options. Do đó, muốn dùng `--` phải **xác minh theo chính chương trình và phiên bản đang triển khai**.

### 5.1. Tên file bắt đầu bằng dấu gạch ngang

Một tên file do người dùng đặt có thể là `-report.txt`. Nếu công cụ đọc nó ở vị trí option, tác vụ có thể bị đổi hành vi.

Giải pháp tùy tool:

- Chèn `--` trước các file operands **nếu tool hỗ trợ**.
- Khi thích hợp, biến một đường dẫn tương đối như `-report.txt` thành `./-report.txt` để tránh dấu `-` ở đầu token; đây chỉ là biện pháp bổ sung, không thay thế kiểm tra đường dẫn.
- Đảm bảo đường dẫn được resolve trong **thư mục/tập tài nguyên được phép**.
- Tránh cho user chọn raw absolute path, symlink tùy ý hoặc thư mục chứa bí mật.

**Đường dẫn tuyệt đối** có thể tránh việc token bắt đầu bằng `-` trong một số tool, nhưng **không tự giải quyết path traversal, symlink, file disclosure hoặc option có ngữ nghĩa đường dẫn khác**.

### 5.2. Khi tool yêu cầu dấu phân tách khác

Một số CLI dùng subcommand và có quy tắc riêng cho `--`; một số tool dùng options như `-e pattern`, `--pattern=value` hoặc giải pháp đưa đối số qua standard input. Cần chọn **cơ chế chính thức của tool** thay vì tự suy đoán.

Ví dụ với `grep`, `-e` là lựa chọn tốt vì buộc một token trở thành pattern. Với một tool khác, chưa chắc có `-e` hoặc `--`, nên câu trả lời có thể là **không sử dụng tool đó cho dữ liệu chưa tin cậy**, hoặc dùng API thư viện thay thế.

## 6. Kịch bản argument injection ngoài grep

Argument injection không chỉ xuất hiện ở tìm kiếm file. Bất kỳ ứng dụng nào gọi một CLI nhiều chức năng đều cần đánh giá đối số không tin cậy có thể đổi vai trò hay không.

| Nhóm công cụ | Input ứng dụng muốn truyền | Khi nào có rủi ro? | Cách giảm rủi ro |
| --- | --- | --- | --- |
| Trình tìm kiếm text | Từ khóa, tên tệp | Pattern/file bị hiểu thành option hoặc regex ngoài ý định. | `-e`/`--` theo hỗ trợ; literal matching, allowlist file. |
| Trình nén/giải nén | Danh sách file, tên output | Tên file trở thành cờ, hoặc đường dẫn output/input vượt phạm vi. | Cố định options, bảo vệ operand, giới hạn file/tree, kiểm tra archive paths. |
| Công cụ xử lý ảnh/media | Đường dẫn input/output, preset | Đường dẫn hoặc preset trở thành option, protocol hay tham số mang semantics nguy hiểm. | Dùng API thư viện nếu có; allowlist format, giới hạn filesystem và tài nguyên. |
| HTTP client CLI | URL mục tiêu, tên file | URL/argument bị hiểu thành option; URL có thể dẫn tới tài nguyên cấm. | URL parsing, allowlist origin, khóa flags, kiểm soát mạng; lưu ý SSRF là lỗi riêng. |
| Công cụ quản lý phiên bản | Ref, đường dẫn, tên nhánh | Ref/path/subcommand bị hiểu nhầm thành option hoặc tham chiếu khác. | Kiểm tra ref/path, dùng delimiter đúng subcommand, cố định lệnh. |
| Công cụ backup/export | Tên tệp, thư mục đích, chế độ xuất | Client ảnh hưởng format, nơi ghi, quyền và dữ liệu được trích xuất. | Chỉ cho lựa chọn preset, thư mục cố định, quyền tiến trình thấp. |
| Compiler/build/test CLI | Tên file, tham số build | Tham số tạo chức năng ngoài phép hoặc chọn plugin/script. | Không nhận raw flags, chạy trong sandbox, giới hạn plugins/network. |
| Công cụ truy vấn/DB CLI | Tên bảng, file query hoặc kết nối | Input thành option, connection target hoặc source query. | Dùng driver/API có tham số; không ghép command line. |

**Tác động không đồng nhất:** một option có thể chỉ hiển thị trợ giúp, nhưng cũng có thể thay đổi file output, đọc config, vô hiệu hóa kiểm tra hoặc kích hoạt tính năng đáng chú ý tùy chương trình. Không mặc định rằng mọi argument injection đều dẫn tới thực thi lệnh tùy ý.

## 7. Option injection, command-line parser và nhiều lớp diễn giải

Một chuỗi dữ liệu có thể đi qua nhiều parser:

~~~text
HTTP / JSON parser
    -> application schema
    -> host process-execution API
    -> OS process argument representation
    -> target CLI option parser
    -> tool-specific parser (URL / regex / config / script / file)
    -> OS / network / filesystem
~~~

Ví dụ `shell=False` xử lý **một lớp**, còn `grep -F -e` kiểm soát **lớp pattern parser**. Với một công cụ chuyển đổi tài liệu, ngay cả khi input đã được xác định là tên file, **nội dung file** có thể được parser khác diễn giải sau đó. Mỗi ranh giới cần cơ chế riêng.

### 7.1. Nested command hoặc shell ở đầu bên kia

Trường hợp gọi một chương trình có khả năng tự tạo command:

~~~python
# Minh họa: local shell=False không đảm bảo ngữ pháp remote.
subprocess.run(
    ["ssh", trusted_host, remote_text],
    shell=False,
    check=False,
)
~~~

Ở một số công cụ remote execution, đối số cuối có thể trở thành **câu lệnh được một môi trường khác diễn giải**; vì vậy `shell=False` của tiến trình local không quyết định an toàn ở remote side.

Thiết kế tốt hơn là dùng **protocol/API có cấu trúc** cho phép yêu cầu một số hành động cụ thể, không nhận raw remote command. Nếu bắt buộc gọi CLI/remote tool, cần xác minh ngữ nghĩa thực tế của từng tầng và tách hoàn toàn dữ liệu chưa tin cậy khỏi shell/script/DSL ở tầng kế tiếp.

### 7.2. Công cụ nhận đường dẫn đến file cấu hình hoặc script

Một đối số không bắt đầu bằng `-` vẫn có thể nguy hiểm nếu chương trình xem nó là **đường dẫn đến file cấu hình, script, plugin hoặc response file**. Trong một số công cụ, token có tiền tố đặc biệt có thể khiến tool nạp thêm đối số từ file. Những cú pháp này phụ thuộc sản phẩm; không giả định một bộ quy tắc chung.

Lúc đó, câu hỏi không chỉ là “có option injection không?” mà là:

- Ai có thể chọn đường dẫn?
- Chương trình sẽ mở và **diễn giải nội dung** đó theo ngôn ngữ nào?
- Ai có thể ghi nội dung file?
- Tiến trình chạy với quyền gì?
- Có thể thay thế CLI bằng API thư viện cố định hoặc format ít quyền hơn không?

## 8. Tại sao shell escaping và regex lọc ký tự không đủ?

Một cách vá lỗi là thêm dấu nháy hoặc escape dấu khoảng trắng, dấu chấm phẩy, dấu nháy kép... Nhưng nếu chương trình nhận được một argv token như `--help` hoặc `-v` ở vị trí option, **dấu quote của shell không còn ý nghĩa sau khi argv đã được tạo**.

Tương tự:

~~~python
# KHÔNG ĐỦ: chỉ chặn một vài ký tự shell.
if ";" in user_term or "|" in user_term:
    raise ValueError("Unsupported characters")

subprocess.run(["grep", user_term, "app.log"], shell=False)
~~~

Đầu vào bắt đầu bằng dấu `-` vẫn có thể được công cụ hiểu là option. Nếu sửa bằng cách cấm mọi dấu `-`, bạn có thể làm hỏng từ khóa hợp lệ, tên file hoặc giá trị nghiệp vụ.

**Nguyên tắc tốt hơn:** xác định chính xác phần input cần là *data operand* hay *option*, sau đó dùng **API và grammar đúng vị trí**. Tránh kiểu blacklist theo ký tự khi có cách biểu đạt giá trị an toàn do tool hỗ trợ.

## 9. Tách dữ liệu từ CLI khỏi cú pháp regex, đường dẫn và URL

### 9.1. Regex injection là ranh giới khác

Một pattern truyền cho grep với `-e` có thể không bị hiểu là option, nhưng nếu công cụ mặc định diễn giải nó như **biểu thức chính quy**, các ký tự đặc biệt vẫn có thể thay đổi logic tìm kiếm. Dùng `-F` nếu hợp đồng chỉ hỗ trợ **literal search**; nếu yêu cầu regex chủ động, cần hợp đồng cú pháp riêng cùng kiểm soát tài nguyên.

### 9.2. Path traversal và symlink không tự biến mất

Một file operand được bảo vệ bằng `--` vẫn có thể trỏ tới `../../private/file` hoặc một symlink vượt khỏi thư mục được phép. Nếu ứng dụng cần chỉ cho phép đọc một file log, tốt nhất là **server tự chọn file**. Nếu người dùng chọn từ nhiều file, map khóa nghiệp vụ sang đường dẫn được phê duyệt thay vì nhận raw path.

Khi phải xử lý đường dẫn động, canonicalization, kiểm tra root, symlink và race condition cần thiết kế theo filesystem API của ngôn ngữ, đặc biệt ở tác vụ ghi. Kiểm tra đường dẫn chỉ bằng chuỗi prefix thường không đủ. Đây là **file access boundary** bổ sung cho CLI argument boundary.

### 9.3. SSRF và URL input là ranh giới khác

Đối số URL có thể được truyền an toàn như **một token** nhưng vẫn chỉ tới địa chỉ không được phép. Một ứng dụng gọi HTTP client/CLI với URL do user chọn cần kiểm soát scheme, origin, DNS resolution, redirect, IP đích và kết nối mạng theo chính sách; không dùng `--` để thay cho SSRF defense.

### 9.4. Option injection khác dữ liệu độc hại trong output

Tool có thể trả chuỗi chứa HTML hoặc cú pháp terminal. Nếu ứng dụng hiển thị raw output trên trang quản trị, cần output encoding/terminal-safe rendering để tránh **XSS** hoặc terminal escape issues. Biện pháp này không thay thế việc kiểm soát input trước khi thực thi tiến trình.


## 10. Ưu tiên thư viện trực tiếp khi chức năng không cần CLI

Biện pháp mạnh nhất trước cả shell và argument injection là **không tạo tiến trình ngoài nếu ứng dụng có thể thực hiện tác vụ bằng API thư viện phù hợp**. Ví dụ, thay vì gọi `grep` chỉ để tìm một chuỗi literal trong file log, có thể đọc dòng bằng API filesystem đã kiểm soát và so khớp string.

~~~python
from pathlib import Path

APP_LOG = Path("/srv/app/logs/app.log")

def find_log_lines(term: str, max_matches: int = 100):
    if type(term) is not str or not (1 <= len(term) <= 128):
        raise ValueError("Invalid term")
    if type(max_matches) is not int or not (1 <= max_matches <= 100):
        raise ValueError("Invalid limit")

    matches = []
    with APP_LOG.open("r", encoding="utf-8", errors="replace") as log:
        for line_number, line in enumerate(log, start=1):
            if term in line:
                matches.append((line_number, line.rstrip("\n")))
                if len(matches) >= max_matches:
                    break
    return matches
~~~

Ưu điểm:

- Không có shell parser hoặc CLI option parser để input điều khiển.
- File log là **đường dẫn cố định do ứng dụng chọn**.
- `term` là string được so sánh trực tiếp, không phải regex hay option.
- Giới hạn kết quả được đặt trong chương trình.

Tuy vậy, giải pháp này **vẫn cần** authorization đối với log, giới hạn kích thước dòng/file, timeout phù hợp với môi trường và chính sách lưu/hiển thị dữ liệu nhạy cảm. Tránh hiểu “không dùng CLI” đồng nghĩa tác vụ hoàn toàn không có rủi ro.

## 11. Python subprocess: cấu trúc argv và giới hạn thực thi

Khi vẫn phải dùng CLI, xây argv dựa trên **template cố định** với các vị trí dữ liệu rõ ràng. Đừng để người dùng tự định nghĩa `command`, `flags`, `subcommand` hoặc danh sách argv nguyên bản.

~~~python
from pathlib import Path
import subprocess

LOG_FILES = {
    "app": Path("/srv/app/logs/app.log"),
    "audit": Path("/srv/app/logs/audit.log"),
}

def search_selected_log(log_key: str, term: str):
    if type(log_key) is not str or log_key not in LOG_FILES:
        raise ValueError("Unsupported log")
    if type(term) is not str or not (1 <= len(term) <= 128):
        raise ValueError("Invalid search term")
    if "\x00" in term:
        raise ValueError("NUL is not a valid argument byte")

    log_path = LOG_FILES[log_key]

    args = [
        "/usr/bin/grep",
        "-F", "-n",
        "-e", term,
        "--", str(log_path),
    ]

    return subprocess.run(
        args,
        shell=False,
        cwd="/srv/app",
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=3,
        check=False,
    )
~~~

**Những điều cần hiểu đúng:**

- `args` là một **list**, không phải chuỗi để shell phân tách.
- Executable `/usr/bin/grep` được chỉ định rõ thay vì tìm theo `PATH` chưa kiểm soát.
- `log_key` không trở thành path tùy ý; nó được map sang hai đường dẫn được phê duyệt.
- `term` là operand của `-e`; nếu là `--help`, nó vẫn chỉ là **chuỗi cần tìm**.
- `stdin=DEVNULL` tránh việc tool bất ngờ chờ dữ liệu từ standard input.
- `timeout` giới hạn thời gian thực thi, nhưng **không giới hạn mọi tài nguyên** và **không thay thế output size limit**.
- Nếu đối số chứa NUL, phần lớn API tạo tiến trình sẽ không thể truyền nguyên vẹn; nên từ chối rõ theo hợp đồng.

Trong hệ thống production, hãy đặt mức giới hạn output, không trả nguyên nội dung log nhạy cảm cho mọi user và xử lý các mã thoát của công cụ. `grep` thường phân biệt trường hợp không khớp với lỗi thực thi; code cần hiểu exit-code semantics **theo đúng tool**, không coi mọi non-zero là một kiểu lỗi.

### 11.1. Tránh lối tắt `shlex.quote` như giải pháp cho option injection

`shlex.quote` có thể dùng để quote token cho **một số ngữ cảnh POSIX shell**, nhưng nó **không phải bộ bảo vệ tổng quát cho argv/option parser**. Nếu `term` là `--help` và một CLI đang đọc nó như option, quote thành chuỗi shell hợp lệ chưa biến nó thành literal pattern trong option parser.

Không nên sử dụng `shlex.quote` để biện minh cho việc nối chuỗi shell ở một ứng dụng mới khi có thể dùng argv array và API thư viện. Trên Windows, cú pháp shell và cách tách command line còn khác POSIX.

## 12. Node.js: spawn hoặc execFile với argv cố định

Trong Node.js, `child_process.spawn` hoặc `execFile` có thể nhận executable và **array arguments**; chúng thường phù hợp hơn `exec` với command string khi cần tách dữ liệu khỏi cú pháp shell.

~~~javascript
const { spawn } = require("node:child_process");

const LOG_PATHS = Object.freeze({
  app: "/srv/app/logs/app.log",
  audit: "/srv/app/logs/audit.log"
});

function startLiteralSearch(logKey, term) {
  if (!Object.hasOwn(LOG_PATHS, logKey)) {
    throw new Error("Unsupported log");
  }
  if (typeof term !== "string" ||
      term.length < 1 ||
      term.length > 128 ||
      term.includes("\u0000")) {
    throw new Error("Invalid search term");
  }

  return spawn(
    "/usr/bin/grep",
    ["-F", "-n", "-e", term, "--", LOG_PATHS[logKey]],
    {
      shell: false,
      cwd: "/srv/app",
      stdio: ["ignore", "pipe", "pipe"]
    }
  );
}
~~~

Cần quản lý thêm:

- Thu thập stdout/stderr theo **giới hạn byte**, xử lý backpressure và đóng pipe đúng cách.
- Đặt timeout và hủy tiến trình nếu vượt thời gian; bảo đảm child/grandchild processes được thu dọn phù hợp.
- Theo dõi sự kiện `error`, `close` và exit code đúng theo API Node.
- Không giả định chỉ cần `shell: false` là input luôn là data operand; **argv vẫn phải đúng grammar của tool**.
- Không để input điều khiển tên executable, `cwd` hoặc môi trường chạy.
- Nếu cần chạy trên Windows, kiểm tra chính xác API tạo tiến trình, extension `.bat`/`.cmd` và quy tắc quoting theo runtime/OS.

`execFile` cũng sử dụng argument array khi được gọi đúng cách, nhưng cần lưu ý các giới hạn buffered output như `maxBuffer` và đặc điểm platform. Không chuyển ngược sang chuỗi shell chỉ để xử lý “tên file có khoảng trắng”: khoảng trắng trong **một phần tử argv** là dữ liệu của phần tử đó.

## 13. Java ProcessBuilder: tách option khỏi value

Java `ProcessBuilder` nhận một list các string làm lệnh và đối số. Ví dụ tạo tiến trình tìm literal trong file log được định sẵn:

~~~java
import java.util.List;
import java.util.Map;

public class SafeSearchCommand {
    private static final Map<String, String> LOG_PATHS = Map.of(
        "app", "/srv/app/logs/app.log",
        "audit", "/srv/app/logs/audit.log"
    );

    public static ProcessBuilder build(
            String logKey,
            String term
    ) {
        String path = LOG_PATHS.get(logKey);
        if (path == null) {
            throw new IllegalArgumentException("Unsupported log");
        }
        if (term == null || term.isEmpty() ||
                term.length() > 128 ||
                term.indexOf('\0') >= 0) {
            throw new IllegalArgumentException("Invalid term");
        }

        List<String> argv = List.of(
            "/usr/bin/grep",
            "-F", "-n",
            "-e", term,
            "--", path
        );

        ProcessBuilder builder = new ProcessBuilder(argv);
        builder.directory(new java.io.File("/srv/app"));
        builder.redirectInput(ProcessBuilder.Redirect.PIPE);
        return builder;
    }
}
~~~

Đoạn mã này **chỉ xây ProcessBuilder**; phần còn lại của service phải quản lý vòng đời tiến trình, streams, timeout và quyền truy cập. Nếu không cần stdin, có thể đóng ngay output stream phía stdin của child hoặc cấu hình nguồn input phù hợp theo API thực tế.

Điểm bảo mật không nằm ở việc đặt tên biến `argv`, mà ở:

- executable cố định;
- flags cố định;
- value operand nằm đúng chỗ;
- tool hỗ trợ cơ chế bảo vệ operand;
- path được map theo quyền;
- không có shell/script/DSL thứ hai tự diễn giải giá trị về sau.

## 14. Go os/exec: CommandContext không xử lý hộ option grammar

Trong Go, `exec.CommandContext` cho phép truyền tên chương trình và các đối số riêng biệt, đồng thời liên kết tiến trình với context có timeout:

~~~go
package search

import (
    "context"
    "errors"
    "os/exec"
    "time"
)

func BuildSearchCommand(
    parent context.Context,
    term string,
    logPath string,
) (*exec.Cmd, context.CancelFunc, error) {
    if len(term) == 0 || len(term) > 128 {
        return nil, nil, errors.New("invalid term")
    }

    // logPath phải được chọn trước từ mapping tin cậy; không dùng
    // trực tiếp path do request cung cấp.
    ctx, cancel := context.WithTimeout(parent, 3*time.Second)
    cmd := exec.CommandContext(
        ctx,
        "/usr/bin/grep",
        "-F", "-n", "-e", term, "--", logPath,
    )
    return cmd, cancel, nil
}
~~~

Đây là ví dụ **xây command** để minh họa argv shape, không phải service hoàn chỉnh. Trong Go thực tế, cần kiểm tra NUL, giới hạn output và xác nhận `logPath` đã được xác định từ allowlist; caller phải gọi `cancel`. `CommandContext` tắt shell parser trong trường hợp chạy executable thông thường, nhưng vẫn chuyển argv cho **option parser của grep**.

Nếu muốn xử lý file log thuần túy, thư viện Go đọc dòng và so khớp literal có thể loại bỏ hẳn CLI boundary.

## 15. Cấu trúc argv từ schema và allowlist

Một API nội bộ xuất báo cáo có thể yêu cầu:

~~~json
{
  "format": "json",
  "sort": "created",
  "limit": 50
}
~~~

**Không cho client gửi**:

~~~json
{
  "args": ["--format=json", "--some-unexpected-option", "..."]
}
~~~

Thay vào đó, chuyển mỗi lựa chọn sang **một tập token do ứng dụng kiểm soát**. Ví dụ minh họa cho một tool giả định hỗ trợ những option cụ thể:

~~~python
FORMAT_FLAGS = {
    "json": "--format=json",
    "text": "--format=text",
}
SORT_FLAGS = {
    "created": "--sort=created",
    "name": "--sort=name",
}

def build_export_argv(format_key, sort_key, limit):
    format_flag = FORMAT_FLAGS.get(format_key)
    sort_flag = SORT_FLAGS.get(sort_key)

    if format_flag is None or sort_flag is None:
        raise ValueError("Unsupported export option")
    if type(limit) is not int or not (1 <= limit <= 1000):
        raise ValueError("Invalid export limit")

    return [
        "/usr/local/bin/report-tool",
        format_flag,
        sort_flag,
        "--limit", str(limit),
        "--",
        "/srv/app/reports/input.csv",
    ]
~~~

`report-tool` trong ví dụ **là công cụ giả định**; cú pháp thực tế phải được xác minh trong tài liệu/version của CLI được dùng. Mục tiêu minh họa là người dùng **chọn giá trị nghiệp vụ** còn code chọn **option token** tương ứng. Nếu chỉ có hai định dạng, không cần cho client nhập một tên format tùy ý.

### 15.1. Kiểu dữ liệu và miền giá trị là rào chắn quan trọng

- Với boolean: API nhận true/false; code quyết định **thêm hoặc không thêm flag** đã định nghĩa.
- Với enum: API nhận key như `json`/`text`; code map sang hằng số CLI.
- Với số: parse thành integer, kiểm tra range, rồi chuyển về string khi tạo argv.
- Với ngày: parse kiểu date/time theo format rõ, không nhận một fragment SQL hoặc CLI expression.
- Với đường dẫn: map tài nguyên theo ID hoặc resolve từ base tin cậy với chính sách symlink.
- Với subcommand: cho chọn đúng nhánh nghiệp vụ, không nhận chuỗi lệnh tùy ý.

Một bảng allowlist **quá rộng** cũng có thể nguy hiểm: không nên expose mọi option mà tool hỗ trợ nếu người dùng chỉ cần export một định dạng. **Allowlist phải theo từng endpoint và role**, không chỉ theo cú pháp hợp lệ của CLI.

### 15.2. Vì sao không nhận một chuỗi tùy chọn rồi tự tách?

~~~python
# KHÔNG AN TOÀN: options được client chọn tự do.
requested_args = request_json["extra_args"]
argv = ["/usr/local/bin/report-tool"] + requested_args
~~~

Ngay cả khi `requested_args` là array và không đi qua shell, client vẫn đang **điều khiển trực tiếp option grammar**. Tách một chuỗi bằng `split(" ")` còn gây sai semantics với khoảng trắng và quote. Không nên làm parser thứ hai cho một ngôn ngữ tùy chọn mà API không cần cung cấp.

## 16. Process environment và quyền thực thi

Argument injection là vấn đề cú pháp đối số, nhưng hậu quả phụ thuộc mạnh vào **môi trường và quyền của tiến trình**.

### 16.1. PATH và đường dẫn executable

Khi gọi executable chỉ bằng tên `grep` hoặc `tool`, hệ thống có thể tìm chương trình dựa trên biến môi trường `PATH` và quy tắc platform. Nếu môi trường hoặc thư mục được dùng để tìm executable không được kiểm soát, có thể phát sinh **executable hijacking** hoặc hành vi khác dự kiến.

Biện pháp:

- Khi thích hợp, chỉ định **đường dẫn executable cố định** và kiểm tra provenance của binary.
- Không cho request thay `PATH`, thư mục hiện hành hoặc thư mục chứa binary.
- Tránh kế thừa environment rộng không cần thiết, đặc biệt khi chạy tiến trình đặc quyền.
- Quản lý ownership/quyền ghi của binary, thư mục làm việc, config files và plugins.

### 16.2. HOME, config và các biến đặc thù của tool

Một tool có thể đọc default config hoặc chịu ảnh hưởng từ biến môi trường. Dù argv an toàn, config do user kiểm soát vẫn có thể thay đổi hành vi. Khi chạy command với dữ liệu từ nhiều tenant, cân nhắc **environment tối thiểu** và thư mục cấu hình cố định theo use case.

Không nên xóa mọi biến môi trường một cách mù quáng vì một số chương trình cần locale, certificate store hoặc runtime-specific settings. Hãy xác định **những biến được tin cậy và cần thiết** theo tài liệu tool.

### 16.3. Least privilege, sandbox và resource limits

- Chạy dưới một **service account quyền thấp** phù hợp tác vụ.
- Hạn chế quyền đọc/ghi filesystem, network và secrets.
- Giới hạn CPU, bộ nhớ, thời gian, số tiến trình và dữ liệu output khi có thể.
- Cách ly công cụ chuyển đổi phức tạp trong sandbox/container có cấu hình quyền rõ ràng.
- Không đặt token hoặc secret trong argv nếu công cụ/API có phương án an toàn hơn: command-line arguments có thể bị ghi log hoặc quan sát qua cơ chế hệ điều hành/tác vụ giám sát tùy môi trường.

Các lớp này giảm thiểu hậu quả nhưng **không biến option injection thành an toàn** nếu người gọi vẫn chọn được flags nguy hiểm.

## 17. Nhiều platform: POSIX, Windows và wrappers

### 17.1. POSIX

Trên hệ POSIX, các API kiểu `execve` nhận một executable, argv array và environment. Tuy nhiên, các CLI vẫn có parser riêng; nhiều tool hỗ trợ `--` nhưng không phải tất cả.

### 17.2. Windows

Trên Windows, cơ chế tạo tiến trình và truyền command line khác với POSIX. Thư viện host có thể phải chuyển argument array thành một **Windows command-line string** theo quy tắc quoting của runtime hoặc chương trình đích. Các chương trình dùng parser khác nhau có thể hiểu quote/backslash khác nhau; một số executable như batch files có thể liên quan đến shell semantics.

Vì vậy:

- Kiểm thử trên đúng OS/runtime/CLI target.
- Đừng áp `shlex.quote` của POSIX cho Windows.
- Tránh coi cách quoting của một chương trình là bảo đảm cho mọi chương trình.
- Không sử dụng `.bat`/`.cmd` như lối tắt xử lý option nếu không hiểu cách shell được gọi.
- Ưu tiên thư viện không cần child process nếu có thể.

### 17.3. Wrappers và launcher scripts

Một ứng dụng gọi `tool-wrapper` bằng argv an toàn, nhưng wrapper có thể tái ghép argv thành chuỗi shell hoặc câu lệnh ở bên trong. Code review phải đi hết đến **parser cuối cùng thực thi**.

Ví dụ:

~~~text
Application -> argv to wrapper -> shell command string -> real tool
                safe?             unsafe if reconstructed from data
~~~

Không thể dựa trên `shell=False` tại **lần gọi đầu tiên** để chứng minh wrapper không có lỗ hổng. Nếu tool là một shell script, hãy xem chính script đó xây lệnh tiếp như thế nào và kiểm tra quote/arrays đúng shell tương ứng.

## 18. Phòng thủ nhiều lớp theo trust boundary

| Lớp | Kiểm soát | Chống gì? |
| --- | --- | --- |
| **Thiết kế** | Dùng thư viện thay CLI khi thực tế cho phép | Loại bớt một parser và bề mặt tấn công. |
| **API contract** | Chỉ nhận giá trị có kiểu, enum, ID tài nguyên | Không cho client gửi raw argv/flags/subcommands. |
| **Process creation** | Truyền executable và argv array tách biệt, không shell | Giảm shell command injection. |
| **Option grammar** | Chọn flags cố định, end-of-options/operand-specific option theo tool | Giảm option/argument injection. |
| **Resource validation** | Allowlists path/URL/config/format và quyền | Ngăn file/URL/script ngoài phạm vi. |
| **Runtime isolation** | Executable tin cậy, env/cwd kiểm soát, ít quyền | Giới hạn tác động nếu tool vẫn bị điều khiển. |
| **Resource limits** | Timeout, output quota, memory/process limits | Giảm khả năng cạn kiệt tài nguyên. |
| **Authorization** | Actor, tenant, action, file hoặc báo cáo phải được xác minh | Ngăn thao tác trái quyền dù argv đúng cấu trúc. |
| **Audit/testing** | Quan sát argv shape, exit code, side effects; regression | Phát hiện và ngăn tái diễn. |

### 18.1. Thứ tự ưu tiên hợp lý

1. **Tránh gọi tool không cần thiết.**
2. Nếu cần, **không dùng shell command string**; truyền argv riêng.
3. Không nhận raw executable/argv; định nghĩa **lược đồ nghiệp vụ nhỏ**.
4. Bảo đảm từng token chưa tin cậy có **vai trò operand/value cố định**, dựa vào công cụ/phiên bản thực tế.
5. Chặn các tác động khác qua **authorization, sandbox, least privilege và resource limits**.
6. Kiểm thử cả cú pháp đối số và trạng thái dữ liệu.

Chỉ chọn một lớp, ví dụ “đã có shell=False nên an toàn”, sẽ bỏ sót các ranh giới còn lại.

## 19. Threat modeling một endpoint xuất báo cáo

Giả sử API `POST /reports/export` nhận lựa chọn định dạng, khoảng thời gian và báo cáo cần xuất. Hệ thống gọi một CLI báo cáo có các flags và option, sau đó lưu file output vào kho lưu trữ.

Các câu hỏi cần đặt ra:

1. **Source:** trường nào do client kiểm soát? Có đến từ queue, config hoặc record đã lưu không?
2. **Executable:** chương trình nào được gọi? Đường dẫn binary/config có nằm trong thư mục do client ghi được không?
3. **Args:** client đang chọn **giá trị** hay chọn luôn **option/subcommand**?
4. **Parser:** CLI có hỗ trợ `--`? Option nào có thể đọc/ghi file, truy cập mạng, chạy plugin hay bật chế độ đặc quyền?
5. **Path/URL:** dữ liệu có chỉ đến file/host ngoài phạm vi được phép không?
6. **Privileges:** service account có quyền gì? Ai có thể xem output?
7. **Side effects:** có thể ghi đè file, tạo log lộ thông tin hoặc làm hỏng dữ liệu dù HTTP trả lỗi không?
8. **Observability:** có cách kiểm tra argv thực tế, process exit và trạng thái tài nguyên sau xử lý không?

~~~mermaid
flowchart TD
    R["Request: format, reportId, limit"] --> V["Schema và authorization"]
    V --> M["Map enum/ID qua allowlist"]
    M --> A["Build argv từ template cố định"]
    A --> P["Process API không shell"]
    P --> T["Tool option parser"]
    T --> S["Sandbox + quyền tối thiểu"]
    S --> O["Output có giới hạn và audit"]
    V --> X["Từ chối raw args / path / command"]
~~~

Kết luận từ threat model: việc output là một file báo cáo không có nghĩa input được phép chọn arbitrary file path. Lựa chọn `reportId` nên map sang dữ liệu mà actor có quyền xem; định dạng nên map thành flags đã được duyệt; tên file output nên do server quản lý.

## 20. Kiểm thử argument injection có bằng chứng

Kiểm thử nên tập trung vào **bất biến của argv** hơn là sưu tầm chuỗi tấn công. Thực hiện trong môi trường được phép, với dữ liệu giả và quyền tiến trình thấp.

| Tình huống | Input thử | Bất biến mong muốn |
| --- | --- | --- |
| Từ khóa thông thường | `alice` | Được chuyển thành literal pattern/value. |
| Từ khóa giống long option | `--help` | Không thay đổi chế độ công cụ; vẫn là data operand. |
| Từ khóa giống short option | `-n` | Không chèn thêm một flag; vẫn là data operand. |
| Ký tự shell | String có dấu nháy, dấu khoảng trắng hoặc dấu phân cách shell | Vẫn là **một argv element** và không qua shell parser. |
| Pattern regex | `.*` | Nếu API là literal search, không biến thành regex. |
| Tên file bắt đầu bằng dấu `-` | `-report.txt` | Không bị đọc như option khi tool hỗ trợ operand protection. |
| Path traversal | `../private/file` | Không truy cập ngoài thư mục cho phép. |
| Cấu hình tùy ý | `--config=...` hoặc key không hỗ trợ | Không được chọn từ raw request. |
| Args array tùy ý | `["--extra-option"]` | Bị từ chối nếu API không có chức năng raw argv. |
| URL không cho phép | Origin/schema ngoài allowlist | Không truy cập tài nguyên ngoài chính sách. |
| Giá trị quá dài | Vượt giới hạn | Từ chối trước khi chạy tool hoặc theo quota đã định. |
| Output lớn | Tool trả nhiều dữ liệu | Có quota, streaming và xử lý backpressure phù hợp. |
| Quyền chéo tenant | User A chọn report của B | Không chạy/không trả dữ liệu B. |
| Tool báo lỗi | Exit code bất thường, timeout | Có xử lý lỗi, thu dọn tiến trình, không side effect ngoài hợp đồng. |
| Wrapper/lớp thứ hai | Tool script gọi shell hoặc tool khác | Kiểm chứng dữ liệu không trở thành command syntax ở tầng sau. |

### 20.1. Unit test kiểm tra argv, không thực thi tool

Một hàm thuần để xây argv dễ kiểm thử:

~~~python
LOGS = {
    "app": "/srv/app/logs/app.log",
}

def build_grep_argv(log_key, term):
    if log_key not in LOGS:
        raise ValueError("Unsupported log")
    if type(term) is not str or not (1 <= len(term) <= 128):
        raise ValueError("Invalid term")

    return [
        "/usr/bin/grep", "-F", "-n", "-e", term,
        "--", LOGS[log_key]
    ]

def test_argument_shape():
    for term in ("alice", "--help", "-n", "a b", ".*"):
        argv = build_grep_argv("app", term)
        assert argv[0] == "/usr/bin/grep"
        assert argv[1:4] == ["-F", "-n", "-e"]
        assert argv[4] == term
        assert argv[5] == "--"
        assert argv[6] == "/srv/app/logs/app.log"

    try:
        build_grep_argv("secret", "alice")
        raise AssertionError("Unexpected path allowed")
    except ValueError:
        pass
~~~

Test kiểm tra **shape** và mapping, nhưng chưa chứng minh binary thực tế hỗ trợ ngữ pháp. Thêm integration test trong môi trường kiểm soát với đúng phiên bản tool và kiểm tra output/side effect. Với các tool có khả năng ghi, dùng thư mục tạm, dữ liệu giả và không chạy dưới quyền production.

### 20.2. Đừng chỉ nhìn exit code hoặc HTTP status

Một process có thể trả lỗi **sau khi đã ghi output**. Một HTTP handler có thể trả 400 **sau khi đã tạo tệp**. Vì vậy test cần:

- Kiểm tra **argv thực tế** nhận bởi tool/wrapper.
- Kiểm tra **đường dẫn, nội dung và quyền** của những file đã được đọc/ghi.
- Kiểm tra kết quả và audit theo actor/tenant.
- Xác nhận timeout không để lại tiến trình hoặc file tạm không mong muốn.
- Xác nhận không xuất hiện network access ngoài allowlist khi tool có khả năng kết nối mạng.

### 20.3. Test cho dữ liệu second-order

Một tên file hoặc từ khóa có thể được lưu vào database bằng thao tác hoàn toàn an toàn, rồi một worker đọc lại và chuyển vào CLI. Test cần bao gồm luồng:

~~~text
User input -> database / queue / cache
               |
               v
        Background worker
               |
               v
       argv builder + tool
~~~

Dữ liệu đã lưu **không tự trở thành option đáng tin**. Worker phải áp dụng lại schema/allowlist và xây argv theo template được kiểm soát tại thời điểm sử dụng.

## 21. Khi phát hiện argument injection

Quy trình ứng cứu:

1. **Xác định điểm đưa input vào argv:** ở call site nào, vị trí nào, tool và version nào?
2. **Xác định ngữ nghĩa option:** input có thể thay đổi mode, file output, config, plugin, kết nối hay chương trình con như thế nào?
3. **Đánh giá quyền:** binary chạy dưới account nào, có quyền đọc/ghi hoặc truy cập mạng gì?
4. **Khoanh vùng tác động:** kiểm tra audit, file được tạo/sửa, tiến trình con, log, dữ liệu tenant và tác vụ nền.
5. **Sửa root cause:** loại raw argv, dùng template cố định, allowlist option và cơ chế operand phù hợp với tool.
6. **Tăng kiểm soát:** giảm quyền, giới hạn tài nguyên, cố định executable/env/cwd và xem xét thay tool bằng thư viện.
7. **Thêm regression tests:** bao gồm option-like input, path, file đặc biệt, second-order data và side effects.

Tránh chỉ thêm một blacklist vài dấu hoặc đổi `shell=True` thành `shell=False` rồi kết luận đã hết rủi ro. Thay đổi đó quan trọng, nhưng cần kiểm chứng **CLI parser của tool** vẫn không bị điều khiển bởi input.

## 22. Những ngộ nhận thường gặp

**“shell=False đảm bảo không còn injection.”** Nó loại bỏ một số cách shell diễn giải dữ liệu, nhưng chương trình đích vẫn có option parser và có thể có interpreter khác bên trong.

**“Một argv element luôn là dữ liệu an toàn.”** Một argv element vẫn có thể là `--help`, `--output`, subcommand, config path hoặc operand có ngữ nghĩa đặc biệt.

**“Chỉ cần escape dấu nháy là đủ.”** Shell quoting không thay đổi cách chương trình đích phân loại options.

**“Cứ chèn -- là mọi CLI an toàn.”** `--` là convention có điều kiện; không phải tất cả công cụ/subcommand hỗ trợ và nó không chặn đường dẫn/URL trái quyền hoặc interpreter phía sau.

**“Cấm dấu - đầu input là giải pháp tốt nhất.”** Điều đó có thể làm hỏng dữ liệu hợp lệ; ưu tiên công cụ/API có cách chỉ định rõ vai trò của operand như `-e` cho grep.

**“Tool chỉ đọc nên không thể có tác động.”** Tool đọc vẫn có thể tiết lộ dữ liệu, làm cạn kiệt tài nguyên hoặc kết nối ngoài chính sách.

**“Đường dẫn tuyệt đối đã giải quyết mọi thứ.”** Nó không tự chặn path traversal, symlink, file permissions, nội dung file nguy hiểm hoặc lỗ hổng parser khác.

**“Allowlist đúng cú pháp CLI là đủ.”** Một flag được tool chấp nhận chưa chắc được **nghiệp vụ hoặc role** cho phép; allowlist phải theo chức năng.

**“Ứng dụng có shell=False nên wrapper cũng an toàn.”** Wrapper có thể tạo shell command hoặc gọi parser thứ hai từ input; phải review toàn bộ chuỗi thực thi.

**“Chỉ cần test HTTP 200/400 là đủ.”** Side effect có thể xảy ra trước khi handler trả lỗi; cần kiểm tra argv, resource access và trạng thái sau tác vụ.

**“Dữ liệu đã được lưu trong database là đáng tin.”** Nó có thể bắt nguồn từ user và gây second-order injection ở worker chạy CLI.

**“Argument injection luôn là arbitrary code execution.”** Tác động phụ thuộc tính năng của chương trình, quyền và môi trường; nhiều lỗi chỉ đổi behavior, một số dẫn đến đọc/ghi sai hoặc rủi ro lớn hơn. Không suy diễn tác động khi chưa có bằng chứng.

## 23. Checklist trước khi merge

1. **Có cần CLI không?** Có API thư viện ổn định và ít quyền hơn cho tác vụ này?
2. **Executable:** Có đường dẫn cố định, quyền ghi binary và nguồn cài đặt đáng tin?
3. **Shell boundary:** Có dùng argv array/API không shell thay vì nối command string?
4. **Argv ownership:** Client có điều khiển tên executable, subcommand, option hoặc toàn bộ args không?
5. **Option grammar:** Mỗi data operand có vị trí và cú pháp bảo vệ được tool/version hỗ trợ?
6. **`--` / `-e`:** Có kiểm tra ngữ nghĩa thật sự, không áp dụng máy móc?
7. **Typed schema:** Enum, số, boolean, ngày, path và URL được validate theo hợp đồng?
8. **Allowlist:** Flags/format/sort/preset chỉ được chọn từ tập đã phê duyệt theo endpoint/role?
9. **Path/file:** Tài nguyên được chọn có bị giới hạn root, symlink, quyền và race condition?
10. **Network:** URL/origin/redirect/network access có chính sách riêng?
11. **Wrapper:** Có tầng thực thi thứ hai diễn giải dữ liệu như shell/script/DSL không?
12. **Environment:** `PATH`/`HOME`/`cwd`/config được kiểm soát, không thừa quyền?
13. **Secrets:** Không đưa credentials vào argv/log nếu có cơ chế an toàn hơn?
14. **Least privilege:** Chạy dưới account/sandbox có quyền và tài nguyên tối thiểu?
15. **Limits:** Có timeout, memory/output quotas và dọn dẹp child processes?
16. **Authorization:** Actor/tenant/action/tài nguyên đầu vào/đầu ra được kiểm tra đúng?
17. **Second-order:** Worker đọc input từ DB/queue/config có xây argv an toàn lại không?
18. **Tests:** Có test `--help`, `-n`, khoảng trắng, path lạ, option sai và side effects?
19. **Observability:** Audit đủ điều tra, không ghi token, không render output thiếu encoding?
20. **Portability:** Có test riêng khi chạy trên POSIX/Windows hoặc tool version khác?

## 24. Câu hỏi tự đánh giá

**Câu 1.** Vì sao `subprocess.run(["grep", term, file], shell=False)` vẫn có thể gặp argument injection?

**Trả lời:** `shell=False` tránh shell parser, nhưng `grep` có option parser riêng. Nếu `term` bị xem là option, hành vi khác với tìm kiếm literal mà API dự kiến. Dùng `-e` cho pattern và bảo vệ file operand bằng cơ chế tool hỗ trợ.

**Câu 2.** `shlex.quote(term)` có đảm bảo `term="--help"` được grep coi là pattern không?

**Trả lời:** Không. Quote cho shell không định nghĩa vai trò của token trong parser của grep. Cần bố trí argv theo grammar tool, ví dụ dùng `-e`.

**Câu 3.** Dùng `--` trước tên file đã đủ chống path traversal chưa?

**Trả lời:** Chưa. `--` có thể chặn việc tên file bị đọc như option, nhưng path traversal và symlink là ranh giới filesystem riêng. Cần kiểm soát đường dẫn/tài nguyên và quyền.

**Câu 4.** Có thể cho người dùng gửi một array `args` tự do nếu host API không dùng shell không?

**Trả lời:** Không nên với API nghiệp vụ. Điều đó trao quyền chọn option/subcommand cho client, gây argument injection hoặc lạm dụng công cụ. Nên nhận lựa chọn có kiểu và tự dựng argv từ template/allowlist.

**Câu 5.** Vì sao từ khóa `.*` có thể nguy hiểm dù đã dùng `-e`?

**Trả lời:** `-e` chỉ rõ token là pattern, nhưng nếu công cụ diễn giải pattern như regex, `.*` có ý nghĩa rộng. Nếu chức năng yêu cầu tìm literal, dùng `-F` hoặc API so khớp chuỗi.

**Câu 6.** Một wrapper script nhận argv an toàn rồi ghép thành shell command. Hệ thống đã phòng vệ chưa?

**Trả lời:** Chưa. Dữ liệu có thể trở thành shell syntax ở lớp thứ hai. Cần kiểm tra toàn bộ chuỗi parser và thay đổi wrapper để không tái nội suy dữ liệu.

**Câu 7.** Argument injection có tự động có nghĩa tấn công đạt quyền thực thi mã tùy ý không?

**Trả lời:** Không. Hậu quả phụ thuộc từng option và khả năng tool, môi trường, quyền của process, tài nguyên và logic nghiệp vụ; phải đánh giá dựa trên bằng chứng.

## 25. Ghi nhớ

**Argument injection xuất hiện khi dữ liệu đầu vào của ứng dụng được chương trình đích diễn giải thành tùy chọn hoặc chỉ dẫn điều khiển ngoài ý định.** Việc sử dụng `shell=False`, `spawn`, `execFile`, `ProcessBuilder` hay `exec.Command` là bước quan trọng để tránh shell command injection, nhưng **không tự loại bỏ option parser và các lớp interpreter của công cụ**.

Cách phòng vệ vững chắc là **tránh CLI khi có thể; nếu cần thì cố định executable, xây argv từ schema/allowlist, dùng cơ chế bảo vệ operand đúng theo tool, kiểm soát path/URL, authorization, quyền tiến trình và tài nguyên**, đồng thời kiểm thử option-like values và side effects. Một dữ liệu từ HTTP, queue hay database phải luôn giữ vai trò **dữ liệu**, không được tự quyết định cú pháp thực thi hoặc quyền sử dụng tài nguyên.

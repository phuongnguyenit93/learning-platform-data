# Kiểm thử metacharacter, whitespace và null byte

Bài học thuộc phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, trong chương **Output cho shell và hệ điều hành**. Phạm vi này thiết kế kiểm soát dữ liệu không tin cậy khi đi vào và đi ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hoặc JSON. Các kiểm soát giúp phòng chống injection, XSS, xử lý tệp nguy hiểm và rò rỉ dữ liệu qua log, API, shell.

Ứng dụng thường truyền dữ liệu không tin cậy cho chương trình hệ điều hành để chuyển đổi file, tạo archive, xử lý ảnh, gọi công cụ tìm kiếm hoặc chạy tác vụ nền. Các ký tự đặc biệt (metacharacter), khoảng trắng và byte NUL có thể làm lộ lỗi ở ranh giới giữa chuỗi dữ liệu, parser shell, bộ phân tích argument và API filesystem. Một chuỗi được kiểm tra ở đầu vào vẫn có thể gây vấn đề nếu sau đó được ghép thành lệnh shell, giải mã thêm lần nữa hoặc dùng làm tên file.

Mục tiêu kiểm thử là chứng minh dữ liệu luôn giữ đúng ranh giới và ý nghĩa đã định: giá trị được truyền như một argument riêng, không tạo thêm lệnh, không bị tách hoặc biến đổi ngoài hợp đồng, đường dẫn không thoát khỏi vùng cho phép và ký tự NUL bị từ chối trước khi tới API không hỗ trợ nó. **Hãy kiểm thử cách ứng dụng truyền và sử dụng dữ liệu, không chỉ kiểm thử một danh sách ký tự bị cấm.**

## 1. Ba nhóm dữ liệu cần kiểm thử

### Metacharacter

Metacharacter là ký tự có ý nghĩa cú pháp trong một parser hoặc interpreter. Ý nghĩa của nó phụ thuộc vào parser đích:

| Nhóm | Ví dụ | Vì sao cần kiểm thử |
|---|---|---|
| Điều khiển lệnh POSIX shell | `;`, `&`, `|`, `&&`, `||` | Có thể phân tách hoặc nối các command khi dữ liệu bị đưa vào shell string |
| Substitution POSIX shell | `$()`, ký tự backtick (U+0060), `$VAR` | Có thể thực hiện command substitution hoặc mở rộng biến trong shell context |
| Redirect và glob | `>`, `<`, `*`, `?`, `[...]` | Có thể đổi hướng I/O hoặc mở rộng pattern |
| Quote và escape | `'`, `"`, `\` | Có thể thay đổi ranh giới token nếu quoting sai |
| CMD trên Windows | `&`, `|`, `<`, `>`, `^`, `%`, `!`, `(`, `)` | Có ý nghĩa đặc biệt trong command interpreter Windows, tùy chế độ và cách mở rộng |
| PowerShell | `;`, `|`, `&`, `$`, `()`, `{}`, quote và backtick | Có thể tạo pipeline, biểu thức hoặc mở rộng biến trong PowerShell |

Không có một bộ metacharacter duy nhất áp dụng cho mọi hệ điều hành và mọi shell. Cùng một ký tự có thể là dữ liệu bình thường trong argument nhưng có ý nghĩa cú pháp khi được parse bởi shell.

### Whitespace

Whitespace không chỉ là dấu cách ASCII. Các trường hợp cần kiểm thử gồm:

- Một hoặc nhiều dấu cách liên tiếp.
- Dấu cách đầu và cuối chuỗi.
- Tab ngang và tab dọc.
- CR, LF và CRLF.
- Form feed và các ký tự điều khiển khoảng trắng.
- Unicode whitespace như non-breaking space và em space.
- Khoảng trắng được percent-encode trong URL hoặc được giải mã từ input.

Whitespace có thể bị shell dùng để tách token; cũng có thể bị ứng dụng trim, normalize hoặc chuyển đổi không nhất quán. Một tên file hợp lệ hoặc một giá trị nghiệp vụ có thể chứa khoảng trắng, nên không tự động xóa mọi whitespace khi chưa có hợp đồng dữ liệu.

### Null byte

NUL là byte có giá trị 0, thường được biểu diễn trong chuỗi bằng `\0` hoặc `\x00`. Trong nhiều API filesystem và process, NUL không được phép xuất hiện bên trong tên đường dẫn hoặc argument. Một số thư viện native dùng chuỗi kết thúc bằng NUL; nếu lớp ứng dụng cho phép giá trị có NUL đi qua, lớp native có thể nhìn thấy phần chuỗi trước NUL trong khi lớp trên nhìn thấy toàn bộ chuỗi.

Các biểu diễn đầu vào cần thử:

- NUL thực trong chuỗi sau khi decode.
- JSON escape `\u0000`.
- URL percent encoding `%00`.
- Giá trị được encode hai lần, ví dụ `%2500`, để kiểm tra việc decode lặp.
- NUL ở đầu, giữa và cuối giá trị.

NUL phải được xử lý theo hợp đồng ngay sau bước decode/canonicalize thích hợp và trước khi gọi API filesystem hoặc process. Không dựa vào việc runtime cuối cùng sẽ ném lỗi; từ chối rõ ràng và trả lỗi validation có kiểm soát.

## 2. Xác định ranh giới dữ liệu và parser đích

Trước khi viết test, vẽ luồng dữ liệu:

~~~mermaid
flowchart TD
  A[HTTP / JSON / Upload] --> B[Decode đúng một lần]
  B --> C[Canonicalize và validate]
  C --> D[Chọn executable cố định]
  D --> E[Argument array, shell disabled]
  E --> F[OS process]
  F --> G[stdout / stderr]
  G --> H[Giới hạn, phân loại và encode khi hiển thị]
  C --> I[Filesystem API]
  I --> J[Path trong vùng được phép]
~~~

Ghi rõ mỗi bước sử dụng parser nào:

| Bước | Parser hoặc ranh giới | Câu hỏi kiểm thử |
|---|---|---|
| HTTP/JSON | URL decoder, JSON parser | `%00` hoặc `\u0000` được chuyển thành giá trị nào? |
| Canonicalization | Unicode, path, encoding | Có decode hai lần, trim hoặc normalize không nhất quán không? |
| Process launch | Runtime API và OS process creation | Executable và từng argument có được truyền riêng không? |
| Command interpreter | POSIX shell, CMD hoặc PowerShell | Ứng dụng có thực sự gọi shell không? |
| Target program | Argument parser của công cụ | Argument bắt đầu bằng `-` có bị hiểu thành option không? |
| Filesystem | API path và filesystem | Có traversal, separator, symlink hoặc NUL không? |
| Process output | stdout/stderr và logger/UI | Output có giới hạn và được xử lý như dữ liệu không tin cậy không? |

Một kiểm thử chỉ chứng minh parser ở một tầng. Ví dụ, test validator nhận chuỗi metacharacter không chứng minh wrapper process không ghép chuỗi thành shell command. Cần kiểm tra cả nơi dữ liệu được validate, nơi command được tạo và nơi output được sử dụng.

## 3. Ưu tiên API process với executable và argument tách biệt

Biện pháp quan trọng nhất là tránh command string do ứng dụng ghép từ dữ liệu. Dùng API khởi chạy process nhận executable cố định và danh sách argument riêng, đồng thời tắt shell:

~~~js
import { spawn } from "node:child_process";

function runConverter(inputPath, jobDirectory) {
  return spawn(
    "/usr/local/bin/converter",
    ["--input", inputPath, "--format", "pdf"],
    {
      shell: false,
      cwd: jobDirectory,
      env: {
        PATH: "/usr/bin:/bin",
        LANG: "C.UTF-8"
      },
      stdio: ["ignore", "pipe", "pipe"]
    }
  );
}
~~~

Executable, option name, working directory và environment trong ví dụ đều do ứng dụng kiểm soát. `inputPath` là một argument riêng. Khi `shell` tắt, các ký tự như dấu chấm phẩy hoặc dấu pipe trong argument không được shell diễn giải vì shell không tham gia vào luồng thực thi.

Điều này không loại bỏ mọi rủi ro:

- Chương trình đích vẫn có thể hiểu giá trị bắt đầu bằng dấu gạch ngang như một option.
- Executable hoặc thư viện của nó có thể có lỗi xử lý input.
- Một path vẫn có thể trỏ ra ngoài vùng cho phép.
- stdout/stderr vẫn có thể chứa dữ liệu do người dùng kiểm soát.
- Trên Windows, runtime và chương trình đích vẫn phải thống nhất cách serialize và parse command line.

Không thay executable bằng một chuỗi lấy từ request. Không dùng exec, sh -c, bash -c, cmd.exe /c hoặc PowerShell với command string được nối từ input. Nếu nghiệp vụ không cần shell feature, không bật shell chỉ để thuận tiện.

## 4. Kiểm thử argument boundary bằng mock hoặc helper vô hại

Đừng dùng command có tác động thật để kiểm tra metacharacter. Có thể kiểm thử wrapper bằng mock process runner để xác nhận executable, argument array và option:

~~~js
function buildInvocation(inputPath) {
  return {
    executable: "/usr/local/bin/converter",
    args: ["--input", inputPath, "--format", "pdf"],
    options: { shell: false }
  };
}

const testValue = "report; $(marker) & final.pdf";
const invocation = buildInvocation(testValue);

assert.equal(invocation.executable, "/usr/local/bin/converter");
assert.deepEqual(invocation.args, [
  "--input",
  testValue,
  "--format",
  "pdf"
]);
assert.equal(invocation.options.shell, false);
~~~

Mock chứng minh wrapper tạo đúng cấu trúc, nhưng chưa kiểm tra cách runtime và OS truyền argument. Với integration test, dùng một helper executable vô hại trong thư mục test, chỉ in ra danh sách argument theo JSON và không thực thi chúng. Gửi các giá trị kiểm thử qua helper rồi so sánh từng argument theo byte/code point mong đợi.

Kết quả mong đợi khi input là một argument:

- Helper nhận đúng một giá trị ở vị trí argument tương ứng.
- Metacharacter vẫn là ký tự dữ liệu trong giá trị đó.
- Không xuất hiện argument bổ sung ngoài danh sách đã định.
- Không có process phụ, file marker hoặc thay đổi filesystem ngoài dự kiến.
- Không có biến môi trường hoặc glob bị mở rộng ngoài ý muốn.

Chạy helper bằng executable cố định, trong sandbox riêng, với user không đặc quyền, network bị hạn chế, timeout và quota. Test không cần tạo command phá hoại hoặc chạy chuỗi do người dùng cung cấp như một shell script.

## 5. Ma trận metacharacter

Tạo corpus test theo từng parser/platform. Mỗi case nên có một ID ổn định để báo cáo:

| Case | Giá trị kiểm thử minh họa | Điều cần xác nhận |
|---|---|---|
| POSIX separator | `alpha;beta` | Vẫn là một argument, không có command thứ hai |
| POSIX background | `alpha & beta` | Không tạo background process |
| POSIX pipe | `alpha \| beta` | Không tạo pipeline |
| Command substitution syntax | `alpha$(marker)` | Không thực hiện substitution |
| Backtick | `alpha<U+0060>marker<U+0060>` | Không thực hiện substitution |
| Variable syntax | `alpha$HOME` | Không mở rộng biến môi trường |
| Redirection | `alpha>output` | Không tạo hoặc ghi file ngoài ý muốn |
| Glob | `alpha*` hoặc `file?.txt` | Không mở rộng thành danh sách file |
| Quote | `alpha' beta"` | Ranh giới argument không bị thay đổi |
| Windows CMD | `alpha&beta`, `alpha^beta`, `alpha%TEMP%` | Không bị CMD diễn giải nếu shell không được gọi |
| PowerShell | `alpha;beta`, `alpha$(marker)` | Không tạo statement/subexpression |

Các giá trị có token giống command trong bảng chỉ là dữ liệu thử vô hại khi truyền cho mock hoặc helper argument-dump. Không chạy chúng bằng shell trong môi trường thật. Khi kiểm thử legacy code có shell, thực hiện trong môi trường cô lập với helper chỉ ghi nhận argument và không có quyền truy cập dữ liệu thật.

Không kết luận chỉ từ một case. Kiểm tra mỗi metacharacter riêng lẻ, kết hợp với whitespace, quote, Unicode và vị trí đầu/cuối chuỗi. Parser có thể có hành vi khác khi ký tự nằm trong quote hoặc liền kề ký tự escape.

## 6. Ma trận whitespace và ranh giới argument

Whitespace test cần chứng minh ứng dụng không vô tình tách một giá trị thành nhiều argument hoặc thay đổi giá trị theo cách ảnh hưởng tới path và nghiệp vụ.

| Case | Giá trị | Điều cần xác nhận |
|---|---|---|
| Space nội bộ | `annual report.pdf` | Vẫn là một argument |
| Nhiều space | `annual   report.pdf` | Không tự gộp nếu hợp đồng yêu cầu giữ nguyên |
| Leading space | ` report.pdf` | Validate theo quy tắc tên/path; không trim âm thầm |
| Trailing space | `report .pdf ` | Xử lý khác biệt filesystem có chủ đích |
| Tab | `annual<TAB>report.pdf` | Không bị tách khi dùng argv; từ chối nếu không hợp lệ cho field |
| LF/CRLF | Chuỗi có newline | Không làm giả mạo log hoặc tách command trong shell context |
| Non-breaking space | U+00A0 | Không nhầm với dấu cách ASCII nếu hợp đồng phân biệt |
| Em space | U+2003 | Canonicalization/validation nhất quán |
| Mixed whitespace | Space + tab + Unicode | Không có khác biệt giữa validate và sử dụng |

Không áp dụng trim() hoặc thay mọi whitespace thành dấu cách cho mọi trường. Với tên hiển thị, whitespace có thể hợp lệ; với tên file, policy có thể từ chối control character; với command argument, giá trị được truyền riêng nên space nội bộ không cần shell quoting. Quyết định phải dựa trên hợp đồng của trường và hệ điều hành đích.

Nếu chuẩn hóa Unicode, xác định rõ normalization form và áp dụng cùng quy tắc trước validation, lưu trữ, so sánh và sử dụng. Không chuẩn hóa một lần khi kiểm tra rồi sử dụng chuỗi gốc khác biệt. Lưu ý normalization không biến metacharacter thành vô hại nếu dữ liệu sau đó vẫn đi vào shell string.

## 7. Null byte và kiểm thử decode một lần

NUL có thể đi vào dưới nhiều dạng. Ví dụ, JSON body có thể chứa chuỗi escape `\u0000`; URL có thể chứa `%00`; một lớp decode có thể biến chúng thành NUL thực trong chuỗi.

Các bước test:

1. Gửi NUL thực trong giá trị được tạo ở test harness.
2. Gửi JSON có escape `\u0000` và xác nhận parser tạo ra giá trị có NUL.
3. Gửi URL component `%00` và xác nhận đúng tầng decode.
4. Gửi `%2500` để kiểm tra hệ thống có vô tình decode lần thứ hai không.
5. Đặt NUL ở đầu, giữa và cuối chuỗi.
6. Xác nhận validator từ chối trước khi gọi process API hoặc filesystem API.
7. Xác nhận lỗi trả về là validation error ổn định, không phải lỗi native hoặc crash.

Không loại bỏ NUL rồi tiếp tục sử dụng phần còn lại nếu điều đó làm thay đổi ý nghĩa của input. Ví dụ, biến `safe.txt\0unexpected` thành `safe.txt` có thể tạo khác biệt giữa lớp validation và lớp native. Mặc định nên từ chối giá trị có NUL khi field không cho phép.

Không decode URL nhiều lần. Mỗi boundary phải có quy tắc rõ về việc dữ liệu đang ở dạng encoded hay decoded. Sau decode, validate dạng canonical cuối cùng; khi chuyển tiếp, không decode thêm ở helper khác. Nếu một API nhận bytes thay vì string, kiểm tra NUL ở dạng bytes trước khi chuyển sang kiểu dữ liệu khác.

## 8. Path và filename: test theo filesystem đích

Whitespace, metacharacter và NUL cũng ảnh hưởng tới file path. Ngoài kiểm thử shell, hãy kiểm tra path API trực tiếp:

- Separator `/` và `\\`, path tuyệt đối và path tương đối.
- Thành phần `.` và `..`, nhiều separator và path sau canonicalization.
- Symlink hoặc junction nếu attacker có thể tạo trong vùng làm việc.
- Tên file bắt đầu bằng `-`, có thể bị chương trình đích hiểu thành option.
- NUL thực hoặc NUL sau URL/JSON decode.
- Tên dài, Unicode normalization và ký tự điều khiển.

Khác biệt nền tảng:

| Nền tảng | Quy tắc đáng chú ý |
|---|---|
| POSIX filesystem | NUL và `/` không hợp lệ trong một path component; nhiều ký tự khác có thể hợp lệ |
| Windows filesystem | Không cho phép NUL, control character và một số ký tự như `<`, `>`, `:`, `"`, `/`, `\\`, `|`, `?`, `*`; còn có quy tắc tên thiết bị và trailing dot/space |
| Windows command line | Runtime serialize argv thành command line; chương trình đích parse theo quy ước riêng, nên cần integration test với runtime và executable thực tế |

Không dùng quy tắc filename của Windows để áp dụng cho POSIX hoặc ngược lại. Kiểm tra path bằng API của platform, canonicalize theo filesystem đích và ràng buộc path vào thư mục do ứng dụng sở hữu. Nếu dùng filename từ user làm argument, vẫn cần bảo vệ option parsing ở chương trình đích.

## 9. Argument injection vẫn có thể xảy ra khi không dùng shell

Tắt shell ngăn shell metacharacter được diễn giải, nhưng chương trình đích vẫn có parser riêng. Ví dụ, nếu một giá trị được truyền như argument đầu vào nhưng bắt đầu bằng dấu gạch ngang, công cụ có thể hiểu nó là option thay vì tên file.

Biện pháp:

- Giữ executable và tên option cố định.
- Đặt option và value ở các argument riêng theo tài liệu công cụ.
- Nếu công cụ hỗ trợ, dùng dấu kết thúc option parsing trước positional filename.
- Không giả định mọi chương trình hỗ trợ dấu kết thúc option; kiểm tra tài liệu và test thực tế.
- Với các lựa chọn mode/format/sort, map enum từ input sang option cố định.
- Dùng path tuyệt đối đã xác minh trong thư mục job riêng khi phù hợp.
- Giới hạn quyền của process và không truyền secret qua command line nếu có thể xuất hiện trong process listing.

Ví dụ Python:

~~~python
import subprocess

result = subprocess.run(
    [
        "/usr/bin/converter",
        "--input",
        validated_input_path,
        "--format",
        "pdf",
    ],
    shell=False,
    check=True,
    timeout=15,
    cwd=job_directory,
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    env={"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"},
)
~~~

`validated_input_path` và `job_directory` phải do ứng dụng kiểm soát; không truyền trực tiếp path chưa xác minh. Giới hạn kích thước stdout/stderr trong production bằng stream hoặc cơ chế phù hợp thay vì giữ vô hạn trong memory. `shell=False` không thay thế allowlist option, path validation hoặc quyền tối thiểu.

## 10. Không dùng blacklist metacharacter làm lớp bảo vệ duy nhất

Blacklist cố xóa `;`, `&`, dấu nháy hoặc whitespace thường thất bại vì:

- Parser khác nhau có metacharacter khác nhau.
- Ký tự có thể được encode, normalize hoặc decode sau khi filter.
- Có nhiều cách biểu diễn cùng một giá trị.
- Dữ liệu hợp lệ có thể chứa punctuation hoặc whitespace.
- Một giá trị không chứa metacharacter vẫn có thể bị hiểu là option của chương trình đích.
- Lỗi có thể nằm ở ghép command, path handling hoặc output rendering chứ không ở input.

Thay vào đó:

1. Xác định loại dữ liệu và hợp đồng hợp lệ.
2. Canonicalize đúng một lần theo parser/encoding đã biết.
3. Validate kiểu, miền, độ dài, ký tự điều khiển và path theo nghiệp vụ.
4. Gọi process bằng executable cố định và argument array, shell disabled.
5. Xác minh option parsing, path containment và quyền filesystem.
6. Xử lý stdout/stderr như dữ liệu không tin cậy ở nơi tiếp theo.

Nếu bắt buộc dùng shell vì một tính năng cụ thể, không có một hàm quote dùng chung cho POSIX shell, CMD và PowerShell. Cần dùng cơ chế escaping chính xác cho shell đích và đúng vị trí grammar, giới hạn command template cố định, nhưng ưu tiên thay bằng API không qua shell.

## 11. Kiểm thử stdout, stderr và log output

Output của process con không tự động đáng tin. Công cụ có thể echo lại filename, metadata, nội dung file hoặc chuỗi do người dùng kiểm soát. Một output có thể chứa ANSI escape, CR/LF hoặc dữ liệu lớn.

Kiểm thử:

- Giới hạn byte đọc từ stdout và stderr; dừng hoặc terminate process khi vượt quota.
- Giới hạn thời gian thực thi và thời gian chờ output.
- Không ghi toàn bộ output thô vào log nếu có thể chứa nội dung nhạy cảm.
- Loại bỏ hoặc escape control character khi hiển thị trong log viewer/terminal.
- Không đưa stdout/stderr trực tiếp vào HTML; dùng text rendering hoặc encoder theo context.
- Phân loại exit code theo hợp đồng của công cụ; không gửi stderr thô cho client.
- Xác nhận child process và descendant được thu hồi khi timeout/cancellation theo khả năng runtime/OS.

Một thông báo lỗi công khai nên dùng mã lỗi ổn định và correlation ID. Log nội bộ có thể ghi executable ID, operation, exit code, duration, byte count và trạng thái timeout mà không lưu nội dung nhạy cảm.

## 12. Thiết kế bộ test regression

Tạo corpus có ID, nhóm parser, giá trị đầu vào và kết quả mong đợi. Ví dụ:

| ID | Nhóm | Input | Kết quả mong đợi |
|---|---|---|---|
| META-01 | POSIX separator | `alpha;beta` | Một argument, không có command phụ |
| META-02 | POSIX pipe | `alpha \| beta` | Một argument, không tạo pipeline |
| META-03 | Substitution syntax | `alpha$(marker)` | Không thực hiện substitution |
| META-04 | Windows CMD | `alpha&beta` | Không được chuyển qua CMD |
| SPACE-01 | Space nội bộ | `annual report.pdf` | Giữ một argument |
| SPACE-02 | Tab/newline | Giá trị có tab hoặc LF | Giữ ranh giới hoặc từ chối theo schema; không tách command |
| SPACE-03 | Unicode whitespace | U+00A0, U+2003 | Canonicalization và validation nhất quán |
| NUL-01 | JSON NUL | `\u0000` | Từ chối trước OS API |
| NUL-02 | URL NUL | `%00` | Decode đúng một lần rồi từ chối |
| NUL-03 | Double encoding | `%2500` | Không decode lặp ngoài hợp đồng |
| PATH-01 | Option-like filename | Giá trị bắt đầu bằng dấu gạch ngang | Không bị hiểu là option ngoài ý muốn |
| PATH-02 | Traversal | Thành phần `..` | Không thoát khỏi root cho phép |
| OUT-01 | Process stderr | Có CR/LF và control chars | Log an toàn, không giả mạo record |
| OUT-02 | Output lớn | Vượt byte quota | Dừng có kiểm soát, không cạn memory/disk |

Chạy corpus trên từng platform và runtime được hỗ trợ. Ghi lại phiên bản OS, runtime, shell (nếu có), executable và locale để tái hiện kết quả. Khi nâng phiên bản thư viện process hoặc công cụ chuyển đổi, chạy lại regression suite.

## 13. Mẫu test với helper ghi nhận argv

Một helper kiểm thử nên chỉ đọc argv và in JSON, không diễn giải chuỗi thành lệnh. Bài test có thể kiểm tra:

~~~js
const cases = [
  "annual report.pdf",
  "alpha;beta",
  "alpha & beta",
  "alpha$(marker)",
  "name with\ttab",
  "leading and trailing ",
  "unicode\u00a0space"
];

for (const value of cases) {
  const received = await runArgvEchoHelper(["--value", value]);
  assert.deepEqual(received, ["--value", value]);
}
~~~

`runArgvEchoHelper` là test helper gọi executable cố định bằng API process với shell disabled và trả về JSON argv mà helper nhận được. Trong test NUL, không gọi helper; validator phải từ chối trước process launch. Cần xác nhận spy không ghi nhận lần gọi process khi NUL xuất hiện.

Integration test nên chạy trong thư mục tạm của test, với user không đặc quyền, timeout và giới hạn output. Không dùng dữ liệu production, không truy cập mạng và không cho helper ghi ngoài sandbox.

## 14. Checklist review

- [ ] Đã xác định parser đích cho mỗi input: URL/JSON decoder, shell, argument parser hay filesystem.
- [ ] Không ghép input vào command string hoặc gọi shell khi không cần.
- [ ] Executable, option name, working directory và environment do ứng dụng kiểm soát.
- [ ] Process API nhận argument array riêng và shell disabled.
- [ ] Có test metacharacter theo POSIX, CMD và PowerShell nếu platform tương ứng được hỗ trợ.
- [ ] Whitespace ASCII, control whitespace và Unicode whitespace được kiểm thử theo hợp đồng.
- [ ] NUL thực, JSON NUL, `%00` và double-encoding được từ chối đúng tầng.
- [ ] Decode/canonicalize đúng một lần; validate dạng cuối cùng trước khi sử dụng.
- [ ] Filename/path được kiểm tra theo filesystem đích và nằm trong vùng cho phép.
- [ ] Argument bắt đầu bằng dấu gạch ngang không thể thay đổi option ngoài ý muốn.
- [ ] stdout/stderr có quota, timeout, log redaction và output encoding phù hợp.
- [ ] Test dùng mock/helper vô hại, sandbox và không chạy payload phá hoại.
- [ ] Regression suite chạy trên mọi OS/runtime/executable được hỗ trợ.

## Kết luận

Metacharacter, whitespace và null byte giúp phát hiện lỗi ở ranh giới giữa input, shell, argument parser và filesystem. Hãy kiểm thử từng nhóm theo parser và nền tảng thực tế, bảo đảm whitespace không vô tình tách argument, metacharacter không được shell diễn giải, NUL bị từ chối trước OS API và path luôn nằm trong vùng cho phép. Dùng executable cố định, argument array và shell disabled; kiểm tra riêng option injection cùng stdout/stderr. Mock và helper ghi nhận argv vô hại đủ để chứng minh ranh giới dữ liệu mà không cần thực thi payload có tác động. Blacklist ký tự không thay thế được thiết kế process API đúng và kiểm thử regression toàn luồng.

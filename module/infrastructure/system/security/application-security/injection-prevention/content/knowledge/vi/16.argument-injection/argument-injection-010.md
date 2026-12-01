# Test argument edge case: kiểm thử các trường hợp biên của argument injection

> **Chương:** Argument injection  
> **Bài học:** Test argument edge case  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Phạm vi bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection và cách phòng vệ bằng tham số hóa, output encoding, kiểm thử, giới hạn quyền theo ngữ cảnh.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **shell command injection** với **argument/option injection** và giải thích vì sao `shell=False` không đủ cho mọi CLI.
2. Xác định những **bất biến cần kiểm thử** về executable, ranh giới argv, option, subcommand, đường dẫn, quyền và side effect.
3. Tạo bảng trường hợp biên cho ký tự `-`, `--`, ký tự mở đầu `@`, dấu bằng, khoảng trắng, Unicode, newline, NUL, tham số rỗng và dữ liệu lớn.
4. Viết unit test và integration test an toàn bằng **command builder thuần**, fake executable hoặc process spy; không cần chạy chuỗi lệnh phá hoại.
5. Áp dụng ví dụ với Python `subprocess`, Node.js `spawn/execFile`, Java `ProcessBuilder`, Bash và chú ý khác biệt Windows.
6. Kiểm tra cả **đầu ra, exit status, timeout, resource limits, ủy quyền và side effect**, thay vì chỉ xác nhận tiến trình không crash.
7. Tích hợp fuzz/property-based và kiểm thử hồi quy để phát hiện những đường gọi mới làm mất ranh giới dữ liệu–cú pháp.

## 1. Argument injection là gì?

Một ứng dụng đôi khi gọi chương trình ngoài:

```text
my-tool --mode safe --input VALUE
```

Nếu `VALUE` đến từ request, file, queue hoặc database, lập trình viên thường kỳ vọng nó chỉ là **dữ liệu của một tham số**. Nhưng chương trình được gọi có **trình phân tích đối số (argument/option parser)** riêng. Một giá trị bắt đầu bằng dấu gạch ngang, mang tiền tố đặc biệt, trông như đường dẫn hoặc chứa chuỗi điều khiển có thể bị parser hiểu là **option, subcommand, tên file, tên plugin hoặc cấu hình**.

**Argument injection** xảy ra khi dữ liệu không tin cậy điều khiển ý nghĩa của các tham số ngoài phạm vi ứng dụng chủ định. Nó khác với, nhưng có thể đi cùng, **OS command injection**:

- **Shell injection:** dữ liệu bị shell diễn giải như `;`, pipeline, redirect, command substitution hoặc cú pháp shell khác.
- **Argument/option injection:** dù không qua shell, chính executable vẫn diễn giải một argv element theo ngữ nghĩa option, pattern, file path hoặc cấu hình mạnh hơn ý định.

Ví dụ một lời gọi Python không dùng shell:

```python
subprocess.run(
    ["/usr/bin/grep", user_input, "/srv/app/catalog.txt"],
    shell=False
)
```

Điều tốt là `user_input` được truyền như **một phần tử argv**, không tự biến thành một pipeline của shell. Tuy nhiên, nếu nó bắt đầu bằng `-`, `grep` có thể diễn giải thành **option** thay vì pattern. Đây là **lỗi ở tầng CLI parser**, không cần shell.

**Mục tiêu kiểm thử:** chứng minh dữ liệu vẫn đóng vai trò dự kiến **ở mọi parser mà nó đi qua**, và những giá trị không biểu diễn được an toàn sẽ bị từ chối có kiểm soát.

## 2. Test argument edge case không chỉ là “thử vài ký tự lạ”

Một bộ kiểm thử hữu ích phải có **hợp đồng đúng** của executable và **oracle** (tiêu chí quyết định pass/fail). Không đủ nếu chỉ thấy request trả HTTP 400 hoặc tool không crash.

Một trường hợp như `--help` có thể là:

- **Dữ liệu hợp lệ** nếu người dùng cần tìm đúng chuỗi “--help” trong một file.
- **Option điều khiển** nếu đưa vào vị trí parser nhận option.
- **Dữ liệu cần từ chối** nếu hợp đồng nghiệp vụ chỉ cho phép mã sản phẩm gồm chữ và số.
- **Chuỗi literal trong một shell** nếu quote đúng nhưng vẫn có thể mang ý nghĩa option với executable.

Bởi vậy mỗi test cần biết **use case, grammar CLI, vị trí argv và chính sách dữ liệu**.

Mục tiêu không phải cấm tất cả ký tự đặc biệt; một username, URL, tên file hoặc mẫu tìm kiếm có thể hợp lệ với khoảng trắng, dấu nháy hoặc dấu gạch ngang. Mục tiêu là **không trao quyền điều khiển ngoài hợp đồng**.

## 3. Chuỗi interpreter: dữ liệu đi qua những lớp nào?

```text
Nguồn dữ liệu ngoài
  request / database / queue / file / LLM tool result
                        |
                        v
                API validation
                        |
                        v
                  Command builder
                  executable + argv
                        |
              +---------+---------+
              |                   |
              v                   v
          Có shell?          Không có shell?
          sh -c/cmd/etc.      spawn/execFile/execve
              |                   |
              +---------+---------+
                        |
                        v
             Parser argv của executable
                        |
             +----------+-----------+
             |          |           |
             v          v           v
          Options     Paths/URLs   Subcommands/
                                   response files
             |          |           |
             +----------+-----------+
                        |
                        v
               Side effect thật
                        |
                        v
             Exit status + output
                        |
                        v
               API response/log
```

Một lỗi có thể nằm ở bất kỳ bước nào:

1. Controller chấp nhận sai kiểu, ví dụ object thay vì string.
2. Command builder ghép chuỗi rồi đưa vào shell.
3. Code tạo argv list nhưng vô tình **tách** một giá trị thành nhiều token.
4. Exe diễn giải giá trị như option hoặc subcommand.
5. Exe mở đường dẫn ngoài workspace do traversal/symlink.
6. Exe trả exit 0 nhưng tác động tới tài nguyên ngoài quyền.
7. Wrapper/pipe che lỗi của bước trước.
8. Log/response tiết lộ secret hoặc hiển thị output không an toàn.

Bộ test phải xác nhận **cơ chế tạo argv** và **hành vi executable thực tế**, không chỉ một trong hai.

## 4. Mô hình bất biến (security invariants)

Với một chức năng cố định `F` gọi công cụ `T` để xử lý giá trị `v`, hãy mô tả trước các bất biến:

| Bất biến | Cần đúng với mọi input được chấp nhận |
|---|---|
| **Executable** | Luôn là chương trình được server phê duyệt; không phụ thuộc `v` |
| **Không shell ngoài dự định** | Không đưa `v` vào `sh -c`, `cmd /c`, PowerShell `-Command` hoặc lệnh chuỗi khác |
| **Ranh giới argv** | `v` giữ nguyên một giá trị hoặc được chuyển đổi bằng parser dữ liệu có định nghĩa, không phân tách thành option mới |
| **Option cố định** | Các option điều khiển chỉ đến từ hằng số/enum server |
| **Kết thúc option** | Nếu CLI hỗ trợ, vị trí `--` hoặc cú pháp nhận operand rõ ràng |
| **Không response-file ngoài ý định** | Giá trị bắt đầu `@` không được mở thành file chỉ thị nếu chức năng không cho phép |
| **Phạm vi đường dẫn** | Chỉ tác động file/resource đã được server kiểm tra quyền |
| **Kết quả** | Exit code, output và side effect đúng contract |
| **Giới hạn** | Input/output/process/timeout/CPU/memory không vượt ngân sách cho phép |
| **Phân quyền** | Caller chỉ thực hiện hành động/tài nguyên được phép |

Một mẫu tư duy quan trọng:

```text
For every accepted v:
  program(v) == expected_executable
  options(v) == fixed_server_options
  operands(v) == intended_data_operands
  effects(v) within authorized_resources
```

Đây là **đặc tả kiểm thử**, không phải đoạn code chạy được. Với input không hợp lệ, kỳ vọng là **bị từ chối trước khi spawn**.

## 5. Bắt đầu từ contract của công cụ, không bắt đầu từ payload

Trước khi viết test, cần trả lời:

1. Executable nào được gọi, phiên bản nào, chạy trên Linux/macOS/Windows?
2. Có parser option kiểu POSIX, GNU, custom hoặc subcommand không?
3. Có hỗ trợ `--`, `-e`, `--option=value`, response file `@file` không?
4. Các giá trị âm, chuỗi trống, dấu gạch ngang và Unicode được tool hiểu ra sao?
5. Tool có tự gọi shell, nạp plugin/config hoặc truy cập network không?
6. Path tương đối được tính theo working directory nào?
7. Tool chạy dưới OS account nào, có quyền ghi/xóa gì?
8. Mã thoát `0`/khác `0` có nghĩa gì theo từng thao tác?
9. Tool có thể tạo child process và giữ tài nguyên sau timeout không?
10. Output/diagnostic có thể chứa dữ liệu nhạy cảm hay ký tự điều khiển không?

Không có một **danh sách ký tự xấu toàn cầu** áp cho mọi CLI. Một argument an toàn cho `grep -F -e` không mặc nhiên an toàn cho trình lưu trữ, trình biên dịch hoặc trình quản lý gói.

Bảng ở các phần sau là **lớp input cần kiểm thử**; kết quả mong đợi luôn phụ thuộc contract của chức năng.

## 6. Edge case nhóm A: đối số bắt đầu bằng dấu gạch ngang

Đây là nhóm kinh điển của **option injection**. Các chuỗi mẫu để kiểm thử trong môi trường vô hại:

| Giá trị dữ liệu | Nguy cơ cần kiểm tra |
|---|---|
| `-` | Nhiều CLI coi là stdin/stdout thay vì tên file |
| `--` | Có thể là marker kết thúc option |
| `-v` | Có thể là option một ký tự |
| `--help` | Có thể bật nhánh trợ giúp và kết thúc sớm |
| `--version` | Có thể đổi hành vi thành in version |
| `--output=report.txt` | Có thể chỉ định file ghi ngoài ý định |
| `-n` | Có thể bị hiểu như tùy chọn line number hoặc số |
| `-1` | Có thể bị hiểu như số âm hay option |
| `--unknown` | Có thể gây parser error; cần xử lý có kiểm soát |

**Điểm pass/fail:** với chức năng cho phép chuỗi literal, mỗi giá trị phải **giữ nghĩa dữ liệu**; với chức năng chỉ nhận mã định danh hạn chế, nó phải bị **reject ở API boundary** trước khi gọi tool.

Không đủ nếu assert process “trả lỗi”: nếu `--help` làm chương trình bỏ tác vụ hoặc in thông tin bất ngờ, đó vẫn là dấu hiệu **dữ liệu đã đổi ngữ nghĩa CLI**.

### 6.1. Mẫu grep có chủ đích

Với GNU/BSD `grep`, dùng `-e` để xác định pattern là operand, kể cả khi bắt đầu bằng `-`:

```python
argv = [
    "/usr/bin/grep",
    "-F", "-q",
    "-e", search_term,
    "--",
    "/srv/app/catalog.txt"
]
```

`-F` chọn fixed-string, `-q` chỉ trả trạng thái có/không khớp, `-e` buộc argument sau là pattern, `--` kết thúc option trước file. Đây là **mẫu cụ thể cho grep**, không phải quy tắc có thể sao chép sang mọi executable.

## 7. Edge case nhóm B: `--` không phải lá bùa toàn năng

Nhiều command-line parser hỗ trợ `--` để đánh dấu **kết thúc phần option**, nhưng cần kiểm tra:

- Executable cụ thể có thực sự hỗ trợ `--` không?
- `--` có đứng **trước operand không tin cậy** không?
- Công cụ có subcommand với parser khác sau `--` không?
- Đối số có cú pháp đặc biệt **dù đã qua kết thúc option** không? Ví dụ `-` có thể vẫn chỉ stdin.
- Wrapper hoặc thư viện có tự parse lại chuỗi thành option ở tầng sau không?

Ví dụ:

```text
tool --fixed-mode -- USER_VALUE
```

Ở một parser hỗ trợ marker này, `USER_VALUE` thường không trở thành option. Nhưng nếu tool **tiếp tục diễn giải operand** như URL, pattern, mini-language, path hoặc tên plugin, `--` không biến nó thành dữ liệu an toàn theo mọi nghĩa.

**Test phải quan sát hành vi** của phiên bản tool đích. Chỉ assert builder đã chèn chuỗi `"--"` là một unit test hữu ích, nhưng chưa đủ làm integration test.

## 8. Edge case nhóm C: response files và tiền tố đặc biệt

Một số công cụ, đặc biệt compiler/build tool, dùng tiền tố `@filename` để đọc thêm argument từ một **response file**. Khi đó một argv element nhìn giống một giá trị đơn lẻ lại có thể kích hoạt **parser thứ hai** đọc nội dung file.

Mẫu dữ liệu dùng để kiểm thử:

```text
@fixture.txt
@@fixture.txt
@../fixture.txt
--config=fixture.ini
--input=@fixture.txt
```

Không giả định mọi CLI có cú pháp `@file`; chỉ áp dụng nếu tool đích hỗ trợ. Khi tool có khả năng này, yêu cầu “argv list nên đã an toàn” là chưa đủ.

Các câu hỏi kiểm thử:

1. Giá trị có tiền tố đặc biệt có bị reject theo contract không?
2. Tool có mở file chỉ thị do input chọn không?
3. Working directory và quyền đọc file có được giới hạn không?
4. Nếu dùng response file do server tạo, file có được tạo với quyền phù hợp và được xóa an toàn không?
5. Có kiểm soát độ dài, encoding, quoting và cú pháp bên trong response file không?
6. Có nhánh tương tự trong launcher, package manager, compiler hoặc script không?

**Phòng vệ:** không nhận raw argv/response-file path từ client; nếu công cụ bắt buộc dùng response file, ứng dụng phải **tự tạo nội dung** từ các trường đã validate và lưu ở vị trí kiểm soát, hoặc dùng API thư viện thay thế.

## 9. Edge case nhóm D: dấu bằng và subcommand

Nhiều CLI hỗ trợ cả hai dạng:

```text
--output result.txt
--output=result.txt
```

Một số tool phân tích `key=value` hoặc `name:value` theo grammar riêng. Nếu ứng dụng ghép:

```python
arg = "--output=" + user_value
```

thì **option name** do server chọn, nhưng cần xét giá trị output có được phép chọn path không, có bị hiểu như option bổ sung bởi wrapper/parser tầng sau không và có ảnh hưởng file ngoài quyền không.

Tương tự, với một công cụ có subcommand:

```text
tool inspect ITEM
tool publish ITEM
```

Nếu `inspect`/`publish` do user điều khiển thông qua một chuỗi không kiểm soát, caller có thể chọn **hành động khác** dù từng token nằm trong argv list.

Mẫu thiết kế an toàn:

- API nhận `operation` thuộc enum như `inspect` hoặc `status`.
- Server map enum sang **subcommand đã được duyệt**, với quyền tương ứng.
- Giá trị operand được validate theo đúng operation.
- Subcommand có side effect cần authorization riêng.
- Test xác nhận giá trị ngoài enum **không spawn**.

**Argument injection không chỉ đến từ option bắt đầu `-`; nó có thể là chọn sai mode hoặc subcommand.**

## 10. Edge case nhóm E: khoảng trắng, dấu nháy và shell metacharacters

Một input có thể chứa:

```text
alpha beta
alpha<TAB>beta
"quoted value"
'quoted value'
semi;colon
pipe|text
amp&text
back\slash
dollar$sign
line1<NEWLINE>line2
```

Trong bảng trên, `<TAB>` và `<NEWLINE>` là ký hiệu mô tả ký tự tab/xuống dòng, không phải chuỗi literal bắt buộc.

Khi chạy **không qua shell** và dùng API argv đúng, những ký tự này thường nằm trong **một phần tử đối số**. Nhưng có những rủi ro riêng:

- Ứng dụng tự gọi `split(" ")` làm một giá trị thành nhiều argument.
- Wrapper dựng `sh -c` hoặc `cmd /c` ở bước kế tiếp.
- Tool coi một argument là **expression** hoặc script và parse nó theo grammar khác.
- Newline/control characters làm log nhiều dòng, khó phân biệt event.
- Một số ký tự không hợp lệ theo hợp đồng nghiệp vụ dù không gây injection.

Kiểm thử cần xác minh **giá trị giữ nguyên ranh giới argv**, đồng thời nếu chuỗi không hợp lệ theo schema thì bị từ chối có kiểm soát. Không nên cấm dấu nháy trong tên người chỉ vì code đã dùng shell command string sai.

## 11. Edge case nhóm F: ký tự NUL và chuỗi rỗng

### 11.1. NUL

Ở nhiều process API, argv element **không thể chứa NUL byte**, vì cơ chế truyền đối số của hệ điều hành dùng chuỗi kết thúc NUL hoặc áp các ràng buộc tương tự. Python `subprocess` chẳng hạn có thể ném exception với embedded NUL.

Do đó:

- **Không cố escape NUL để đưa vào argv** và kỳ vọng tool nhận đúng dữ liệu.
- Nếu contract cho phép nội dung binary/NUL, nên truyền qua **file/pipe/stdin** theo protocol phù hợp, không qua argv text.
- Với string input mà không cần NUL, reject từ validation layer **trước spawn**.

### 11.2. Empty string

`""` là một argument có ý nghĩa riêng trong nhiều API, nhưng công cụ có thể:

- Coi là pattern rỗng, dẫn tới match rộng.
- Coi là đường dẫn rỗng và báo lỗi.
- Dùng giá trị mặc định nguy hiểm.
- Xử lý khác với argument bị bỏ qua hoàn toàn.

Test cần phân biệt:

| Input | Ý nghĩa kiểm tra |
|---|---|
| Missing | Trường không được gửi |
| `null` | Giá trị null từ JSON |
| `""` | Chuỗi rỗng thực sự |
| `" "` | Một dấu cách |
| `"\t"` | Tab |
| `"\n"` | Newline |
| `"\u0000"` | NUL trong chuỗi |

Đừng để fallback `value || default` vô tình gộp chuỗi rỗng với missing, nếu chúng có ý nghĩa nghiệp vụ khác nhau. Giữ contract rõ và test riêng từng trường hợp.

## 12. Edge case nhóm G: Unicode và normalization

Argument có thể chứa tiếng Việt, emoji, dấu kết hợp và ký tự nhìn giống ký tự ASCII:

```text
café
café
Đà Nẵng
ＡＢＣ
−1
–flag
--flag
😊
```

Một số chuỗi trên **trông giống nhau** nhưng biểu diễn bằng Unicode code point khác nhau; ví dụ ký tự `é` dựng sẵn so với `e` + dấu kết hợp. Dấu trừ Unicode `−` khác ký tự `-` ASCII; en dash `–` cũng khác.

Các rủi ro cần test:

- Bộ validator và executable **khác cách normalization**.
- API đếm theo byte, code point hoặc UTF-16 code unit khác nhau.
- Argument được chuyển qua encoding hệ điều hành và bị thay thế/ký tự lỗi.
- File path có normalization khác giữa filesystem và application.
- Phân biệt chữ hoa/thường hoặc locale làm chọn sai tài nguyên.
- Log hiển thị gây nhầm lẫn khi glyph gần giống nhau.

Đừng áp normalization tùy tiện lên password, token hoặc ID có ngữ nghĩa nhạy cảm. Nếu sản phẩm định nghĩa normalization, hãy **chuẩn hóa một lần tại boundary**, kiểm tra lại sau chuyển đổi và dùng biểu diễn nhất quán từ validation đến sink.

**Oracle quan trọng:** nếu dữ liệu được phép, tool phải nhận **đúng chuỗi theo contract**, không chỉ “một chuỗi nhìn có vẻ giống”.

## 13. Edge case nhóm H: đường dẫn và file operand

Argument có thể là file path, thư mục, tên artifact hoặc URL. Khi đó nguy cơ không chỉ là option injection:

- Path traversal `../` hoặc `..\`.
- Absolute path ngoài workspace.
- Symlink trỏ ra ngoài vùng được phép.
- Windows drive-relative path hoặc UNC path.
- Path bắt đầu bằng `-` khiến tool hiểu như option.
- Ký tự đặc biệt, tên file dành riêng hoặc path quá dài.
- Race condition giữa lúc validate path và lúc tool mở file.
- Input chỉ định output path gây **ghi đè file ngoài quyền**.
- Nhiều tenant cùng dùng một filesystem path.

Ví dụ một API nhận `filename` rồi đưa vào `tool --input filename`. Dù đã có `--` và argv list, ứng dụng vẫn phải kiểm tra **đối tượng file mà caller được quyền truy cập**, đặc biệt khi symlink hoặc working directory có thể thay đổi.

Giải pháp ưu tiên:

1. Không nhận path tuỳ ý nếu chỉ cần **resource ID**.
2. Từ ID đã ủy quyền, server ánh xạ sang path nội bộ được quản lý.
3. Dùng thư mục sandbox/quyền OS riêng cho tiến trình.
4. Kiểm tra file type, symlink, existence và trạng thái theo threat model; tránh TOCTOU bằng handle/file-descriptor API khi có thể.
5. Đối với output, ghi vào file tạm do server tạo rồi commit/rename theo policy.
6. Test cross-tenant và tình huống file path thay đổi trong lúc xử lý.

Không coi `path.resolve(...).startsWith(root)` đơn thuần là đủ; cần boundary path segment, symlink/realpath, platform case sensitivity và race condition.

## 14. Edge case nhóm I: URL, hostname và network operand

Một số CLI như client HTTP, trình chuyển đổi media, công cụ đồng bộ hoặc tải gói nhận URL. Khi đó một argument không bị shell diễn giải vẫn có thể làm chương trình truy cập network ngoài ý định.

Các tình huống kiểm thử:

- Scheme ngoài allowlist như `file:`, `ftp:` hoặc custom protocol.
- Host nội bộ, localhost, metadata endpoint hoặc địa chỉ private ngoài chính sách.
- Redirect sang domain/IP không được phép.
- DNS rebinding hoặc đổi IP giữa validation và connection.
- Userinfo, percent encoding, Unicode hostname và URL parser ambiguity.
- URL có query chứa secret rồi bị log lại.
- Exe tự đọc proxy config hoặc environment variables.

Đây thường là vấn đề **SSRF/network capability**, không nhất thiết là argument injection thuần túy. Tuy nhiên, nếu input chọn URL hoặc protocol bằng argv của một tool mạnh, bài test phải xác minh **mọi side effect network nằm trong phạm vi đã cho phép**.

**Không có một validator URL chung cho mọi CLI.** Nếu ứng dụng phải gọi network, dùng client library với chính sách egress, redirect, DNS và credential phù hợp thường dễ kiểm soát hơn.

## 15. Edge case nhóm J: độ dài, số lượng và resource limits

Một argument dài bất thường có thể:

- Vượt giới hạn kích thước argv/environment khi khởi chạy.
- Khiến parser CLI xử lý rất chậm.
- Tạo pattern/regex tốn CPU.
- Sinh output cực lớn hoặc child processes.
- Làm log/metric tiêu tốn bộ nhớ.
- Gây lỗi encoding hoặc truncation.
- Khiến timeout và retry vô hạn.

Test có thể dùng các lớp độ dài **0, 1, max hợp lệ, max+1** và một số tình huống payload lớn có kiểm soát. Không cần tạo payload hàng gigabyte hay stress production.

Giới hạn cần có ở nhiều lớp:

- API body/query length.
- Mỗi argument: ký tự/byte theo contract.
- Tổng số argument và tổng command-line/environment size.
- Timeout và concurrency của subprocess.
- Output byte limit; quota file tạm.
- CPU/memory/process count/network egress nếu có sandbox.
- Logging/tracing sampling và giới hạn field length.

Một tiến trình trả exit code `0` không chứng minh đã dùng tài nguyên an toàn. **Resource exhaustion** là một mục tiêu kiểm thử độc lập.

## 16. POSIX và Windows: cùng “args array” không đồng nghĩa cùng parser

Trên POSIX/Linux, API như `execve` truyền argv dưới dạng danh sách các string có ranh giới rõ. Khi không qua shell, khoảng trắng thường không tự tách một argv element.

Trên Windows, `CreateProcess` truyền một **command-line string** và chương trình đích có thể dùng quy tắc riêng để chuyển string ấy thành argv. Các runtime như Python, Node.js hoặc Java cố gắng quote/escape để bảo toàn argument, nhưng có thể có khác biệt với executable tự triển khai parser.

Những ca nên có trong **CI Windows** khi ứng dụng hỗ trợ nền tảng này:

- Argument kết thúc bằng backslash ngay trước dấu nháy.
- Nhiều dấu nháy liên tiếp, chuỗi rỗng, tab/khoảng trắng.
- Unicode/non-ASCII.
- `.cmd`/`.bat` wrapper và ngữ nghĩa của `cmd.exe`.
- Cú pháp PowerShell `-Command` so với API nhận argument trực tiếp.
- Path chứa khoảng trắng hoặc ký tự đặc biệt.
- Tên thiết bị dành riêng, UNC và file path normalization.
- Executable tự parse command line không giống CRT chuẩn.

**Không chuyển nguyên kinh nghiệm Bash quoting sang Windows.** Cần test trên đúng OS/runtime/executable production.

Đặc biệt, `.bat`/`.cmd` có thể được Windows vận hành thông qua command interpreter trong một số tình huống, kể cả khi caller nghĩ đang dùng API không shell; phải xem tài liệu runtime và tránh nhận đầu vào không tin cậy cho batch-wrapper nếu chưa kiểm soát quoting/grammar.

## 17. Python: command builder thuần để unit test

Mục tiêu đầu tiên là tách **quyết định tạo argv** khỏi việc chạy process. Ví dụ chức năng tìm literal trong file đã cố định:

```python
from pathlib import Path

CATALOG = Path("/srv/app/catalog.txt")
GREP = "/usr/bin/grep"

def build_search_argv(term: str) -> list[str]:
    if not isinstance(term, str):
        raise TypeError("term must be a string")
    if not (1 <= len(term) <= 100):
        raise ValueError("invalid term length")
    if any(ch in term for ch in ("\x00", "\r", "\n")):
        raise ValueError("NUL/CR/LF are not allowed")

    return [
        GREP,
        "-F",
        "-q",
        "-e",
        term,
        "--",
        str(CATALOG)
    ]
```

Lời gọi thật, nếu vẫn cần công cụ ngoài:

```python
import subprocess

def contains_term(term: str) -> bool:
    argv = build_search_argv(term)

    completed = subprocess.run(
        argv,
        shell=False,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=3,
        check=False
    )

    if completed.returncode == 0:
        return True
    if completed.returncode == 1:
        return False
    raise RuntimeError("Search tool failed")
```

**Lưu ý:** `/usr/bin/grep` là một giả định Linux, `grep -q` có thể trả thành công khi đã thấy match ngay cả khi có một số lỗi đọc ở vị trí khác, tùy implementation. Ví dụ dùng để minh họa tìm **có khớp hay không**, không phải kiểm chứng tính toàn vẹn của toàn file. Production cần xử lý riêng `TimeoutExpired`/`OSError` và chính sách log; builder chỉ giải quyết phần argv.

**Cạnh biên quan trọng:** Trong các triển khai `grep` thông dụng, ngay cả với `-F`, một pattern chứa newline có thể được diễn giải thành **nhiều pattern**. Vì vậy builder chủ động từ chối `\r`/`\n`: một phần tử argv không mặc nhiên mang nghĩa một chuỗi literal duy nhất ở **parser riêng của executable**. Nếu nghiệp vụ cần tìm chuỗi có xuống dòng, nên dùng API xử lý dữ liệu trực tiếp thay vì ép nó vào `grep -e`.

### 17.1. Unit test bất biến argv

```python
import pytest

@pytest.mark.parametrize("term", [
    "normal",
    "-n",
    "--help",
    "--",
    "-",
    "a b",
    "a'b",
    'a"b',
    "a;b",
    "a|b",
    "a&b",
    "Đà Nẵng",
    "cafe\u0301",
])
def test_user_term_remains_single_operand(term):
    argv = build_search_argv(term)

    assert argv[0] == GREP
    assert argv[1:4] == ["-F", "-q", "-e"]
    assert argv[4] == term
    assert argv[5:] == ["--", str(CATALOG)]
    assert len(argv) == 7

@pytest.mark.parametrize("bad", [
    "",
    "\x00",
    123,
    None,
    [],
    "\r",
    "\n",
    "a\nb",
    "x" * 101
])
def test_bad_input_is_rejected_before_spawn(bad):
    with pytest.raises((ValueError, TypeError)):
        build_search_argv(bad)
```

Test này bảo đảm builder **không tự phân tách term thành nhiều argument** hoặc thay executable/option. Nó **chưa** chứng minh parser của grep nhận mọi giá trị đúng nghĩa; cần integration test theo phiên bản CLI thật.

## 18. Mock subprocess: xác minh không spawn sai

Một test không nên chạy shell thật chỉ để chứng minh một hàm gọi `subprocess.run` đúng tham số. Có thể mock `run` rồi kiểm tra contract:

```python
from unittest.mock import patch
from types import SimpleNamespace

def test_subprocess_receives_exact_argv():
    with patch(
        "your_module.subprocess.run",
        return_value=SimpleNamespace(returncode=1)
    ) as mocked:
        result = contains_term("--help")

    assert result is False

    args, kwargs = mocked.call_args
    assert args[0] == build_search_argv("--help")
    assert kwargs["shell"] is False
    assert kwargs["timeout"] == 3
    assert kwargs["stdin"] == subprocess.DEVNULL
```

`your_module` là placeholder tên module thực tế cần thay khi triển khai test. Trong dự án, cần bổ sung assert rằng **input không hợp lệ không gọi subprocess**, và rằng exception spawn/timeout không bị biến thành success.

### Tránh test sai mục tiêu

Không test theo kiểu:

```python
# Anti-pattern: chỉ test rằng CLI trả nonzero là 'an toàn'.
assert subprocess.run(unsafe_shell_string, shell=True).returncode != 0
```

Một shell command đã gây side effect không mong muốn có thể vẫn trả nonzero. Kết quả đúng cần được quyết định bằng **bất biến cấu trúc argv và tác động thật**, không bằng một mã thoát đơn lẻ.

## 19. Integration test an toàn với fake executable nhận argv

Unit test builder có thể bỏ sót khác biệt giữa runtime và executable đích. Một **fake executable** trong thư mục test riêng có thể ghi lại những argument nó nhận, rồi thoát mà không thao tác với tài nguyên nhạy cảm.

Ví dụ Python script giả lập dùng **chỉ trong test**, không đọc file tùy ý và không gọi shell:

```python
# argv_probe.py -- executable kiểm thử vô hại.
import json
import sys

# Chỉ serialize argv do runtime cung cấp, không diễn giải option.
payload = {
    "argc": len(sys.argv) - 1,
    "argv": sys.argv[1:]
}
sys.stdout.write(json.dumps(
    payload,
    ensure_ascii=True,
    separators=(",", ":")
))
```

Test harness khởi chạy script với những đối số đầu vào:

```python
import json
import subprocess
import sys

def observe_argv(probe_path, values):
    completed = subprocess.run(
        [sys.executable, str(probe_path), *values],
        shell=False,
        capture_output=True,
        text=True,
        timeout=2,
        check=True
    )
    return json.loads(completed.stdout)

def test_probe_keeps_boundaries(probe_path):
    values = ["a b", "--help", "a'b", "Đà Nẵng"]
    observed = observe_argv(probe_path, values)

    assert observed["argc"] == len(values)
    assert observed["argv"] == values
```

`probe_path` trong ví dụ là fixture do test suite tạo ở **thư mục tạm đã kiểm soát**. Khi dùng thực tế, cần không để file từ người dùng ghi đè script probe; chỉ phục vụ kiểm thử phát triển.

**Giới hạn của probe:** nó xác nhận ranh giới argv tới interpreter của probe. Nó **không kiểm chứng logic parser riêng của chương trình production**. Vì thế cần thêm một lớp integration test dùng executable thật trong **sandbox**, chỉ với fixture và quyền tối thiểu.

Không dùng một chương trình thử có chức năng thực thi tùy ý command string; đó sẽ tạo thêm sink mới không cần thiết.

## 20. Integration test trên executable thật: quan sát ngữ nghĩa, không chỉ argv

Một test end-to-end tối thiểu cho công cụ `grep` có thể dùng file fixture thuộc sandbox:

```text
fixtures/catalog.txt:
alpha
--help
a b
Đà Nẵng
```

Sau khi đã build argv bằng hàm an toàn, test các trường hợp:

- `"alpha"` → có khớp.
- `"--help"` → có khớp **nội dung**, không in help.
- `"a b"` → có khớp đúng chuỗi gồm dấu cách.
- `"not-present"` → không khớp, theo contract exit `1`.
- `"-"` → chỉ được xử lý như pattern literal khi nằm sau `-e`; không đổi nguồn dữ liệu sang stdin.
- Input không hợp lệ như NUL → bị reject trước khi gọi process.
- File fixture không tồn tại → lỗi kỹ thuật, **không** thành no-match nếu contract yêu cầu phân biệt.

**Tách các khẳng định:**

1. Unit: command builder tạo đúng argv.
2. Integration: executable coi giá trị là data và trả đúng kết quả.
3. Security: không có file/network/side effect ngoài sandbox.
4. API: response, exit classification và logging đúng hợp đồng.

Không chạy đối số nguy hiểm có khả năng ghi/xóa dữ liệu trên executable thật trong production. Dùng fixture, quyền hạn chế và command có hành vi vô hại.

## 21. Node.js: kiểm thử spawn arguments

Node.js có `spawn(file, args, options)` và `execFile(file, args, ...)`. Khi không yêu cầu shell, chúng giúp tách executable với danh sách argument. Nhưng nếu gọi `exec(commandString)` hoặc bật `shell: true`, ranh giới này không còn được bảo đảm theo cách tương tự.

Ví dụ command builder:

```javascript
const GREP = "/usr/bin/grep";
const CATALOG = "/srv/app/catalog.txt";

function buildGrepArgs(term) {
  if (typeof term !== "string" ||
      term.length < 1 || term.length > 100 ||
      term.includes("\0") ||
      term.includes("\r") ||
      term.includes("\n")) {
    throw new TypeError("Invalid term");
  }
  return ["-F", "-q", "-e", term, "--", CATALOG];
}

function buildGrepSpec(term) {
  return {
    file: GREP,
    args: buildGrepArgs(term),
    options: {
      shell: false,
      stdio: "ignore"
    }
  };
}
```

Test Node bằng `node:assert/strict`:

```javascript
const assert = require("node:assert/strict");

for (const term of [
  "alpha",
  "--help",
  "-n",
  "a b",
  'a"b',
  "a;b",
  "Đà Nẵng"
]) {
  const spec = buildGrepSpec(term);
  assert.equal(spec.file, GREP);
  assert.deepEqual(spec.args, [
    "-F", "-q", "-e", term, "--", CATALOG
  ]);
  assert.equal(spec.options.shell, false);
}

for (const bad of ["", "\0", "\r", "\n", null, {}, 123]) {
  assert.throws(() => buildGrepSpec(bad));
}
```

Production cần thêm timeout, quản lý signal/process tree, exit status, tài nguyên và quyền; `stdio: "ignore"` phù hợp ở đây vì `grep -q` không cần output. Đối với command khác, phải xử lý stdout/stderr để tránh deadlock hoặc mất dữ liệu cần thiết.

### 21.1. Windows cần test riêng

Node chuyển args thành command line phù hợp nền tảng, nhưng executable Windows có thể parse không theo quy tắc phổ biến. Các trường hợp `.cmd`/`.bat`, `windowsVerbatimArguments` và cách script launcher xử lý quote cần được test riêng trên Windows. Không bật `windowsVerbatimArguments` chỉ để “tránh escape” nếu không hiểu parser đích.

## 22. Java: test ProcessBuilder command list

`ProcessBuilder` xây command từ danh sách phần tử. Có thể test **builder của ứng dụng** trước khi start:

```java
import java.util.List;

public final class SearchCommand {
    private static final String GREP = "/usr/bin/grep";
    private static final String CATALOG = "/srv/app/catalog.txt";

    public static List<String> build(String term) {
        if (term == null || term.isEmpty() ||
            term.length() > 100 || term.indexOf('\0') >= 0 ||
            term.indexOf('\r') >= 0 || term.indexOf('\n') >= 0) {
            throw new IllegalArgumentException("Invalid term");
        }

        return List.of(
            GREP,
            "-F", "-q", "-e", term,
            "--", CATALOG
        );
    }
}
```

JUnit 5 test:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;

class SearchCommandTest {
    @Test
    void keepsOptionLikeValueAsPattern() {
        List<String> command = SearchCommand.build("--help");

        assertEquals("/usr/bin/grep", command.get(0));
        assertEquals("-e", command.get(3));
        assertEquals("--help", command.get(4));
        assertEquals("--", command.get(5));
        assertEquals(7, command.size());
    }

    @Test
    void rejectsEmbeddedNull() {
        assertThrows(
            IllegalArgumentException.class,
            () -> SearchCommand.build("a\0b")
        );
    }

    @Test
    void rejectsNewlinePattern() {
        assertThrows(
            IllegalArgumentException.class,
            () -> SearchCommand.build("a\nb")
        );
    }
}
```

Lời gọi thật có thể là `new ProcessBuilder(SearchCommand.build(term)).start()`, nhưng test ở đây chỉ xác minh **cấu trúc command**. Với process thật, phải xử lý `waitFor`, timeout, stream, exit code, quyền và side effect. Tránh test logic Java trên một JVM/OS duy nhất rồi suy ra mọi môi trường giống nhau.

## 23. Shell script: test boundary giữa positional argument và lệnh

Khi buộc phải dùng Bash script cố định, cách an toàn hơn là truyền input qua **positional parameter**, không tạo script source từ dữ liệu:

```bash
#!/usr/bin/env bash

# Script cố định do đội phát triển kiểm soát.
term=$1
file=/srv/app/catalog.txt

if grep -F -q -e "$term" -- "$file"; then
    printf 'found\n'
else
    rc=$?
    if [ "$rc" -eq 1 ]; then
        printf 'not-found\n'
    else
        printf 'search-error\n' >&2
        exit 2
    fi
fi
```

Các bất biến cần kiểm thử:

- `"$term"` truyền giá trị như **một argument**, không bị word splitting hoặc glob expansion.
- `-e` giúp pattern bắt đầu bằng `-` không trở thành option của grep.
- `"$file"` là đường dẫn do server chọn; nếu đường dẫn đến từ input, cần policy riêng.
- Exit status được lưu **ngay sau** lệnh cần kiểm tra.
- Kết quả `not-found` được phân biệt với `search-error`.
- Script không chạy `eval`, không dùng `sh -c "$term"` và không tự dựng lệnh từ chuỗi raw.

Dùng `set -e` đơn lẻ hoặc `|| true` không thay kiểm tra hợp đồng exit code. Với pipeline, cần xem `pipefail` và trạng thái từng bước; Bash khác `/bin/sh` ở các tính năng mở rộng.

**Không phát sinh script test từ text người dùng rồi chạy.** Test shell quoting nên dựa vào một script cố định, argument dữ liệu và fake tool trong sandbox nếu cần.

## 24. Thêm property-based testing và fuzzing có ràng buộc

Các test case thủ công rất quan trọng, nhưng khó bao hết tổ hợp ký tự. Property-based testing có thể sinh giá trị với khoảng trắng, dấu nháy, Unicode, ký tự điều khiển, tiền tố `-` và độ dài biên.

Một property cho command builder:

```text
For every valid term:
  argv = build_search_argv(term)
  assert argv[0] is the approved executable
  assert argv[1:4] equals fixed options
  assert argv[4] equals term exactly
  assert argv[5:] equals fixed sentinel/path
  assert len(argv) is constant
```

Ví dụ Python + Hypothesis, dành cho test builder thuần:

```python
from hypothesis import given, strategies as st

valid_terms = st.text(
    alphabet=st.characters(blacklist_characters="\x00\r\n"),
    min_size=1,
    max_size=100
)

@given(valid_terms)
def test_argv_invariant_for_any_valid_term(term):
    argv = build_search_argv(term)

    assert argv[0] == GREP
    assert argv[1:4] == ["-F", "-q", "-e"]
    assert argv[4] == term
    assert argv[5:] == ["--", str(CATALOG)]
    assert len(argv) == 7
```

Đây là **property test của cấu trúc argv**, không gọi executable thật với mọi chuỗi ngẫu nhiên. Cần lưu ý:

- Randomized test phải có seed/reproducibility và lưu **input tối giản** khi fail.
- Giới hạn số case/thời gian trong CI.
- Với integration fuzz, dùng fake executable hoặc sandbox để không thực thi side effect nguy hiểm.
- Nếu ngôn ngữ/runtime không thể biểu diễn một số ký tự trên OS, phân loại rõ input nào **bị reject** thay vì cố ép chạy.
- Input được xem là hợp lệ cho builder chưa chắc hợp lệ theo nghiệp vụ; nên có một lớp schema validation trước fuzz argument construction.

Một số lỗi chỉ xuất hiện ở **hai parser nối tiếp nhau** (ví dụ wrapper + executable). Khi đó cần fuzz từng lớp và kiểm tra ranh giới đầu-cuối, không chỉ kiểm tra mảng argv do code tự tạo.

## 25. Test oracle: xác minh điều gì để tránh false positive?

Một bảng test có tên “injection payload” có thể dẫn tới kết luận sai nếu **không định nghĩa expected behavior**.

| Tín hiệu quan sát | Có đủ kết luận an toàn? | Lý do |
|---|---|---|
| HTTP `400` | Không | Có thể bị reject sau khi lệnh đã chạy |
| Process exit code khác `0` | Không | Side effect ngoài ý định có thể đã xảy ra |
| Không in output bất thường | Không | Tool vẫn có thể đọc/ghi file hoặc network |
| `shell=False` | Chưa đủ | Argument/options, response file và path vẫn có grammar riêng |
| Dùng `--` | Chưa đủ | Không phải tool nào hỗ trợ, parser khác còn tồn tại |
| Có regex allowlist | Chưa đủ | Regex có thể kiểm tra ký tự nhưng không kiểm tra quyền/chức năng |
| Builder giữ đúng argv | Một lớp PASS | Còn cần parser thật, quyền và side effect |
| Integration test trong sandbox | Bằng chứng mạnh hơn | Phải bao phủ trường hợp biên và xác minh tài nguyên bị tác động |
| Quyền OS tối thiểu | Giảm tác động | Không sửa input bị diễn giải sai thành option |
| Output đúng schema + exit hợp lệ | Điều kiện cần | Vẫn cần authorization và path scope |

Test nên có cả **assert âm tính** (điều gì tuyệt đối không xảy ra) và **assert dương tính** (chức năng hợp lệ vẫn hoạt động). Chỉ chặn mọi input lạ không phải thiết kế tốt nếu nghiệp vụ yêu cầu hỗ trợ Unicode hoặc tên có dấu nháy.

## 26. Ma trận test tổng hợp theo boundary

| Nhóm | Input ví dụ | Test ở tầng nào? | Kỳ vọng |
|---|---|---|---|
| Option prefix | `-n`, `--help` | Builder + executable sandbox | Là data hoặc reject trước spawn |
| End marker | `--` | Builder + parser | Không đổi mode ngoài contract |
| Response file | `@fixture.txt` | CLI version được hỗ trợ | Không mở response file trái phép |
| Whitespace | `a b`, tab, newline | Runtime argv probe | Một giá trị hoặc bị reject theo schema |
| Quotes | `a'b`, `a"b` | Runtime argv probe | Không tạo command/source mới |
| Metacharacters | `;`, `|`, `&`, `$` | Builder + process spy | Không có shell interpretation |
| Empty/null | `""`, null, missing | Input validation | Chính sách rõ, không fallback nguy hiểm |
| NUL | `"\u0000"` | Validation trước spawn | Bị reject |
| Unicode | Tiếng Việt, emoji, combining | Encoding/OS matrix | Giá trị giữ đúng contract |
| Path traversal | `../outside` | Path policy + sandbox | Không truy cập ngoài phạm vi |
| Absolute/UNC path | File ngoài workspace | Authorization/path layer | Bị từ chối nếu không thuộc quyền |
| URL/protocol | Scheme, redirect lạ | Network policy/integration | Không truy cập network ngoài scope |
| Length | `max-1`, `max`, `max+1` | Validation + quota | Boundary nhất quán |
| Exit status | `0`, no-match, error | Adapter/integration | Phân loại đúng |
| Timeout | Tool treo giả lập | Process lifecycle | Hủy/thu dọn, không retry vô hạn |
| Stdout/stderr | Output lớn hoặc chứa control chars | Output/log layer | Không tràn bộ nhớ/rò rỉ |
| Multi-tenant | ID tài nguyên tenant khác | Authorization | Chặn trước khi chạy tool |
| Stored value | Dữ liệu từ DB/queue | Job/consumer | Không tái tạo command string unsafe |
| Wrapper | Script cố định gọi tool | Integration | Không che exit/error và không parse lại input |

Khi ghi kết quả test, cần lưu **OS, runtime, phiên bản executable, cấu hình parser và đường gọi**. Một pass trên môi trường Linux không chứng minh hành vi đối với Windows batch script.

## 27. Kiểm thử lỗi, timeout và hậu điều kiện

Command builder đúng vẫn có thể gây lỗi vận hành hoặc side effect sai phạm vi. Kiểm thử nên mô phỏng:

1. **Executable không tồn tại**: spawn error, không biến thành “không tìm thấy dữ liệu”.
2. **Permission denied**: lỗi quyền, không tự retry bằng tài khoản admin.
3. **Exit code không hợp lệ**: fail closed, không tiếp tục bước phụ thuộc.
4. **Signal/kill**: process bị ngắt, không coi là thành công.
5. **Timeout**: hủy/thu dọn process theo contract; nếu có child process, kiểm tra lifecycle.
6. **Output không đúng schema**: dù exit `0` vẫn không dùng kết quả.
7. **File output chưa hoàn chỉnh**: không đánh dấu job thành công chỉ vì process đã kết thúc.
8. **Retry sau timeout**: không tạo duplicate side effect khi thao tác không idempotent.
9. **Concurrent requests**: không ghi đè artifact của request khác.
10. **Log chứa dữ liệu lạ**: escape/giới hạn, không làm hỏng JSON logs hoặc hiển thị HTML.

Đối với thao tác quan trọng như export, backup hoặc deploy, thêm **hậu điều kiện**: artifact tồn tại tại path thuộc quyền, kích thước/format/checksum đúng, commit/rename thành công và metadata được ghi nhận nhất quán.

Exit code là **tín hiệu của process**, không thay kiểm tra kết quả cuối cùng.

## 28. Authorization và least privilege trong bài test

Một process có thể nhận argument hoàn toàn hợp lệ và trả exit `0`, nhưng vẫn làm việc trên **tài nguyên caller không được phép**. Đây là lỗi phân quyền, có thể đi cùng argument injection.

Ví dụ một API nhận `reportId`:

```text
User gửi reportId
       |
       v
Service tra metadata + kiểm tra owner/tenant
       |
       v
Server xác định path đã được phép
       |
       v
Command builder tạo argv
       |
       v
Process ít quyền đọc/ghi tài nguyên phù hợp
```

Test cần xác nhận:

- Client không tự chỉ định executable hoặc working directory.
- Một resource ID không thuộc quyền bị **chặn trước spawn**.
- Tài khoản OS của subprocess chỉ có quyền cần thiết.
- Exe không có quyền ghi/xóa trên vùng ngoài tác vụ.
- Đường dẫn/URL được server chọn, không bị thay qua input.
- File output không thể ghi đè file của tenant khác.
- Audit record gắn với actor/request mà không lộ secret.

**Không coi exit `0` là bằng chứng đã phân quyền.** Cũng không xem việc một path tồn tại là người dùng được phép truy cập path đó.

## 29. Second-order argument injection và job nền

Input có thể được lưu hợp lệ hôm nay nhưng thành argument nguy hiểm khi một job khác dùng lại:

```text
Request lưu label hoặc filename
               |
               v
       Database / queue
               |
               v
         Scheduled job
               |
               v
  Chuyển label thành command argument
               |
               v
        CLI parser xử lý
```

Một số lỗi thường gặp:

- Job đọc tên file lưu trước đó rồi dùng làm path mà không kiểm tra owner.
- Job ghép label vào một shell command.
- Job dùng dữ liệu lưu để chọn subcommand/option.
- Một công cụ sau nâng cấp bắt đầu hiểu prefix `@` hoặc option mới.
- Bản ghi legacy chứa field không còn đúng schema hiện tại.

Phòng vệ và kiểm thử:

1. Lưu **dữ liệu có schema** và những enum operation được phép, không lưu raw command text.
2. Validate khi ghi và **validate lại tại lúc sử dụng**, đặc biệt với record cũ.
3. Builder do server kiểm soát, không đọc tên option/subcommand từ raw string.
4. Khóa phiên bản/kiểm thử lại khi nâng executable, vì grammar có thể đổi.
5. Test job/queue với các fixture edge case tương tự HTTP endpoint.
6. Không giữ nhánh fallback gọi shell raw để “hỗ trợ bản ghi cũ”.

Việc dữ liệu nằm trong database **không làm nó đáng tin hơn đối với CLI parser**.

## 30. Case study: xuất một báo cáo bằng công cụ CLI

### Bối cảnh

Một dịch vụ cung cấp chức năng xuất báo cáo. API nhận `reportId`, `format` và `downloadName`; một công cụ nội bộ đảm nhận tạo artifact.

Phiên bản cũ có mã dạng:

```python
command = (
    "report-cli export " +
    report_id + " --format " +
    format_from_request + " --output " +
    download_name
)
subprocess.run(command, shell=True)
```

### Những vấn đề độc lập

1. Lệnh được ghép qua shell.
2. `report_id` có thể bị CLI coi như option/subcommand nếu đặt sai vị trí.
3. `format` có thể chọn chức năng ngoài enum.
4. `download_name` bị dùng như output path, có nguy cơ ghi đè tài nguyên.
5. Không có kiểm tra quyền chủ sở hữu báo cáo.
6. Không giới hạn output size, timeout và process privilege.
7. Exit `0` có thể không chứng minh artifact đúng định dạng.

### Thiết kế cải thiện

- API chỉ nhận **reportId có kiểu** và `format` từ enum `pdf/csv`.
- Service kiểm tra quyền xem/export báo cáo theo tenant.
- Server tạo một **artifact ID và output path** trong thư mục tạm được quản lý; không dùng `downloadName` làm đường dẫn ghi.
- Server map `format` sang option cố định trong CLI contract.
- Nếu công cụ có option `--report-id`, giá trị được truyền như một argument, và parser được kiểm thử với các edge case.
- Process chạy với tài khoản ít quyền, working directory/environment cố định, timeout và quota.
- Mã thoát, output format và artifact được kiểm tra; file kết quả được publish qua cơ chế có kiểm soát.
- `downloadName`, nếu được dùng, chỉ trở thành **metadata hiển thị/Content-Disposition** sau xử lý tên file/header đúng ngữ cảnh, không phải tham số điều khiển filesystem.
- Log chỉ lưu command template ID, trạng thái, request ID, không lưu raw command string chứa secret.

### Ma trận kiểm thử riêng

| Request | Kỳ vọng |
|---|---|
| `format="pdf"` | Map sang export PDF đã định |
| `format="unknown"` | Reject trước spawn |
| `reportId` thuộc tenant khác | Reject theo quyền |
| `downloadName="--help"` | Metadata tên tải không điều khiển CLI |
| `downloadName="../outside"` | Không thay được output path |
| `downloadName` có Unicode/khoảng trắng | Header/tên tải được xử lý theo contract |
| CLI timeout sau khi tạo file tạm | File tạm không bị publish như hoàn tất |
| CLI trả `0` nhưng artifact sai định dạng | API báo lỗi xử lý, không trả file hỏng |

**Điểm học quan trọng:** một lớp kiểm thử argument injection tốt phải đi tới **tác động của lệnh**, chứ không chỉ kiểm tra chuỗi argv.

## 31. Những hiểu nhầm phổ biến

### “Đã dùng shell=False thì không còn injection”

`shell=False` tránh nhiều rủi ro shell interpretation, nhưng executable có thể tự parse option, response file, pattern, script hoặc path. Cần kiểm soát grammar CLI.

### “Chỉ cần chèn -- trước input”

`--` có ích khi executable hỗ trợ và đứng đúng vị trí. Nó không chặn response file, path traversal, URL scheme hoặc các parser ngoài lớp option.

### “Escape dấu nháy là đủ”

Không. Quoting của shell không giải quyết parser option của executable. Ngược lại, muốn giữ một giá trị có dấu nháy hợp lệ, nên truyền argv riêng thay vì thay text thủ công.

### “Mọi chuỗi bắt đầu dấu - đều phải bị cấm”

Không phải lúc nào cũng đúng. Nếu chức năng tìm kiếm literal cho phép `--help` như nội dung, phải truyền nó như pattern qua API option thích hợp. Validation cần theo nghiệp vụ, không dùng blacklist vô điều kiện.

### “Test payload trả nonzero nghĩa là đã chặn thành công”

Không. Lệnh có thể đã thực hiện side effect rồi mới trả nonzero. Cần assert không có hành động ngoài phạm vi.

### “Exit 0 là bằng chứng không có argument injection”

Không. Một option ngoài ý định có thể thực thi và trả 0. Test phải xét executable/options và side effect.

### “Một test trên Linux đủ cho Windows”

Không. Quoting, batch-wrapper, command-line parsing, path và filesystem khác nhau; cần ma trận theo OS được hỗ trợ.

### “Input đã được lưu trong DB là trusted”

Không. Second-order argument injection xảy ra khi job lấy dữ liệu cũ và đưa vào CLI parser ở thời điểm khác.

### “Regex chỉ cho chữ và số luôn là lời giải”

Đôi khi policy mã định danh đúng là như vậy, nhưng nhiều use case cần dấu cách, Unicode hoặc ký tự khác. Hơn nữa regex không giải quyết quyền file, option parser hay việc chọn executable.

### “Unit test command builder là đủ”

Builder test là lớp tốt, nhưng cần kiểm thử executable thật và quyền/side effect trong sandbox, đặc biệt khi tool có grammar riêng hoặc thay đổi theo phiên bản.

## 32. Quy trình đưa test argument edge case vào CI

Một quy trình thực tế:

1. **Inventory** các lời gọi `subprocess`, `spawn/execFile`, `ProcessBuilder`, shell script, worker job và wrapper khác.
2. **Ghi contract** cho mỗi executable: version, fixed options, operand types, exit statuses, side effects và quyền.
3. **Tách command builder** thành hàm thuần và kiểm tra argv invariants bằng unit tests.
4. **Dùng fake executable** để kiểm tra ranh giới argv trên các OS/runtime được hỗ trợ.
5. **Integration test sandbox** với công cụ thật và fixture không có dữ liệu nhạy cảm.
6. **Test malformed/unauthorized input** để xác nhận reject trước spawn.
7. **Fuzz/property-based** với ký tự đặc biệt, Unicode, độ dài biên và input thiếu/null.
8. **Test lỗi vận hành**: spawn failure, timeout, signal, output sai, wrapper/pipeline, permission.
9. **Test side effects**: file/network/tenant ngoài scope không bị tác động.
10. **Review thay đổi** khi nâng tool/runtime hoặc thêm option mới; cập nhật test fixtures và chính sách.
11. **Giám sát production** bằng chỉ số trạng thái và request ID, không cần bật debug command string công khai.
12. **Lưu regression case** từ mọi lỗi đã sửa vào test suite để tránh tái phát.

Tách test nhanh trong pull request và test tích hợp có sandbox theo lịch nếu cần; **không** chạy fuzz gây stress hoặc lệnh có khả năng thay đổi dữ liệu thật trên production.

## 33. Checklist review cuối bài

- [ ] Chức năng có cần gọi CLI không, hay thay được bằng API thư viện trực tiếp?
- [ ] Executable và subcommand được chọn từ hằng số/allowlist do server kiểm soát?
- [ ] Không dựng `sh -c`, `cmd /c`, PowerShell command string hoặc script text từ raw input?
- [ ] Mỗi input được truyền như argument đúng kiểu, không bị `split`/interpolation làm lệch ranh giới?
- [ ] Đã đọc grammar option của executable; có test input bắt đầu `-` và `--`?
- [ ] Đã kiểm tra công cụ có response-file `@`, cấu hình/plugin/subcommand hoặc parser thứ hai không?
- [ ] Nếu dùng `--`, đã xác minh hỗ trợ và vị trí đúng cho chính tool này?
- [ ] Pattern/regex/URL/file path được xử lý theo **ngữ nghĩa dữ liệu** mà use case yêu cầu?
- [ ] Có test whitespace, quotes, shell metacharacters, newline, Unicode, string rỗng, NUL và độ dài biên?
- [ ] Có test POSIX và Windows nếu sản phẩm hỗ trợ cả hai?
- [ ] Đường dẫn và tài nguyên được kiểm tra quyền theo tenant, symlink, traversal, working directory và output location?
- [ ] Invalid input bị từ chối **trước khi spawn**, không chỉ sau khi executable trả lỗi?
- [ ] Có unit test builder, argv-probe và integration test tool thật trong sandbox?
- [ ] Có property-based test và regression case cho parser ambiguity/công cụ mới nâng version?
- [ ] Có timeout, output size limit, quota và cleanup process tree phù hợp?
- [ ] Exit status, output schema và hậu điều kiện được kiểm tra độc lập với argv?
- [ ] Không trả raw stderr, command string, secret hoặc đường dẫn nội bộ ra HTTP response/log công khai?
- [ ] Process chạy OS account ít quyền và network/filesystem scope tối thiểu?
- [ ] Có test lỗi quyền, timeout, signal, output sai và side effect một phần?
- [ ] Job/queue/config đã lưu cũng đi qua builder và validation khi sử dụng?
- [ ] Test xác minh **không có side effect trái quyền**, không chỉ kỳ vọng response status?

## 34. Liên hệ các nhóm injection khác

**Test argument edge case** là ví dụ điển hình của cách tư duy theo **parser cuối cùng** trong module injection prevention.

| Nhóm | Interpreter hoặc sink | Bất biến cần kiểm thử |
|---|---|---|
| **Argument injection** | CLI option parser, subcommand, response file, path/URL handler | Dữ liệu không biến thành lựa chọn điều khiển hay side effect ngoài quyền |
| **OS command injection** | Shell interpreter | Dữ liệu không trở thành cú pháp shell; dùng executable/argv tách biệt |
| **SQL injection** | SQL parser | Giá trị được bind; identifier động từ allowlist |
| **NoSQL injection** | Filter/update/aggregation DSL | Không chấp nhận operator/tree ngoài schema |
| **LDAP injection** | LDAP filter hoặc DN parser | Giá trị được escape/bind đúng; field/base được kiểm soát |
| **XPath/XQuery injection** | XPath/XQuery expression evaluator | Bind biến hoặc cấu trúc expression cố định |
| **Template injection** | Template engine | Template source đáng tin; dữ liệu không thành template code |
| **XSS** | HTML/DOM/JavaScript interpreter | Output encode theo ngữ cảnh; markup không bị tạo từ text ngoài |
| **Prompt injection** | Agent/LLM và tool invocation | Nội dung ngoài không thành chỉ thị; action/schema/authorization được server kiểm tra |

Không có một hàm `sanitize(input)` chung giúp loại bỏ mọi rủi ro. Với CLI, phải kiểm tra **parser option và khả năng của executable đích**; với SQL dùng parameterization; với HTML dùng output encoding; với agent giới hạn quyền công cụ và kiểm tra hành động.

## 35. Ghi nhớ

**Test argument edge case** không chỉ là thử vài chuỗi như `--help` hoặc `;` rồi xem chương trình có crash không. Đó là quá trình kiểm chứng **executable cố định, ranh giới argv không đổi, option/subcommand do server quyết định, dữ liệu/đường dẫn đúng quyền và hậu điều kiện thực tế được xác minh**.

Bộ kiểm thử tốt bao phủ **ký tự bắt đầu option, response file, chuỗi rỗng/NUL, whitespace, Unicode, path, URL, lỗi process, timeout, output và nhiều OS**, bằng cách kết hợp unit test builder, argv probe, property-based tests và integration test sandbox. Quan trọng nhất, **`shell=False` và exit code `0` chỉ là hai tín hiệu cục bộ**: chúng không thay thế việc hiểu grammar CLI, kiểm soát quyền và xác nhận không có side effect ngoài dự kiến.

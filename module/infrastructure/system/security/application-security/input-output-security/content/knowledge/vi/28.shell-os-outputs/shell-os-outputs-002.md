# Ưu tiên API không qua shell

Khi ứng dụng cần đọc file, tạo thư mục, nén dữ liệu, gọi HTTP, truy vấn database, xử lý ảnh hoặc chạy một tác vụ hệ thống, lựa chọn đầu tiên nên là API của ngôn ngữ hoặc thư viện chuyên dụng. Gọi shell để ghép và thực thi một command string làm tăng bề mặt tấn công: dữ liệu đầu vào có thể bị shell diễn giải thành toán tử, redirect, pipe, command substitution hoặc lệnh khác. Ngay cả khi không có shell, chương trình bên ngoài vẫn có thể diễn giải một argument bắt đầu bằng dấu gạch ngang thành option ngoài dự kiến.

Nguyên tắc thiết kế là **thực hiện công việc bằng API trực tiếp khi có thể**. Nếu thực sự cần một chương trình bên ngoài, gọi executable cố định bằng API tạo process với danh sách argument riêng biệt, không qua shell; giới hạn quyền, môi trường, thời gian, output và tài nguyên của process. Mọi đường dữ liệu vẫn phải được validation theo ý nghĩa nghiệp vụ.

Bài học này giải thích vì sao API trực tiếp an toàn và dễ kiểm soát hơn, phân biệt command injection với argument injection, cách gọi process an toàn khi không thể tránh, cách xử lý đường dẫn và môi trường, và cách kiểm thử/logging cho tác vụ hệ điều hành.

## 1. Vì sao shell làm tăng rủi ro?

Shell là một ngôn ngữ lệnh có cú pháp riêng. Một chuỗi command có thể chứa tên chương trình, argument, quote, biến môi trường, wildcard, pipe, redirect, command substitution, toán tử nối lệnh và nhiều quy tắc expansion khác. Khi ứng dụng đưa dữ liệu không tin cậy vào chuỗi đó, shell có thể hiểu một phần dữ liệu như cú pháp thay vì một giá trị đơn thuần.

Ví dụ anti-pattern:

~~~javascript
const command = "report-tool --name " + userName;
exec(command);
~~~

Đoạn code trộn hai loại nội dung:

- Cú pháp do ứng dụng dự định: tên chương trình và option.
- Dữ liệu do người dùng kiểm soát: userName.

Nếu giá trị chứa ký tự có ý nghĩa trong shell hoặc làm thay đổi ranh giới quote, shell có thể phân tích thành nhiều token hay biểu thức. Hậu quả có thể là thực thi lệnh ngoài dự kiến, đọc/ghi file, truy cập mạng hoặc thay đổi dữ liệu với quyền của process ứng dụng.

Ngay cả khi ứng dụng cố gắng escape một số ký tự, việc tự xây bộ escape shell thường sai vì cú pháp khác nhau giữa POSIX shell, PowerShell, cmd.exe và các shell khác. Một chuỗi được quote đúng trong shell này có thể không an toàn trong shell khác hoặc khi qua thêm một lớp parser.

### Những cơ chế shell có thể diễn giải

| Cơ chế | Ý nghĩa trong shell | Rủi ro khi trộn với dữ liệu |
|---|---|---|
| Command separator | Kết thúc một command và bắt đầu command khác | Tạo thêm lệnh |
| Pipe | Chuyển output của process này sang process khác | Chạy thêm chương trình |
| Redirect | Chuyển stdin/stdout/stderr tới file hoặc handle | Đọc/ghi ngoài dự kiến |
| Variable expansion | Thay biến bằng giá trị môi trường | Thay đổi argument hoặc đường dẫn |
| Command substitution | Chạy một biểu thức rồi chèn output vào command | Thực thi command lồng nhau |
| Wildcard/globbing | Mở rộng pattern thành nhiều đường dẫn | Tập file bị tác động rộng hơn |
| Quote và escaping | Xác định ranh giới token và cách diễn giải ký tự | Thoát khỏi vùng dữ liệu nếu quote sai |
| Subshell/process syntax | Tạo process hoặc môi trường con | Mở rộng hành vi và quyền thực thi |

Không cần ghi nhớ từng ký tự shell để phòng thủ. Cách hiệu quả hơn là không đưa dữ liệu vào shell parser.

## 2. Ưu tiên API theo đúng loại công việc

Nhiều tác vụ thường được giao cho shell chỉ vì command line tiện khi thao tác thủ công. Trong ứng dụng, thư viện thường có API rõ kiểu, lỗi có cấu trúc và quyền kiểm soát tốt hơn.

| Nhu cầu | API nên ưu tiên | Tránh mặc định |
|---|---|---|
| Đọc/ghi/copy/rename file | Filesystem API | cat, cp, mv, type |
| Tạo/xóa thư mục | Filesystem API | mkdir, rmdir, rm |
| Duyệt thư mục | Directory traversal API | find, dir qua shell |
| Tìm/parse text | String API, parser hoặc thư viện | grep, sed, awk |
| Gọi HTTP | HTTP client của runtime | curl/wget qua shell |
| Truy vấn database | Driver và prepared statement | mysql/psql command ghép chuỗi |
| Nén/giải nén | Thư viện archive/compression | tar/unzip qua shell |
| Hash và chữ ký | Crypto API | openssl CLI với dữ liệu ghép command |
| Xử lý ảnh/PDF | Thư viện chuyên dụng | ImageMagick hoặc converter qua shell nếu không cần |
| Gửi email | Mail client/library hoặc service API | mail command |
| Quản lý process | Process API với executable cố định | shell command string |
| Tạo báo cáo | Thư viện tạo định dạng | Ghép command tùy dữ liệu |

Ví dụ, để đọc file:

~~~javascript
import { readFile } from "node:fs/promises";

const contents = await readFile(validatedPath, "utf8");
~~~

Để gọi HTTP:

~~~javascript
const response = await fetch(approvedUrl, {
  method: "GET",
  signal: abortSignal
});
~~~

Để truy vấn database, dùng parameter binding:

~~~javascript
const result = await db.query(
  "SELECT id, display_name FROM users WHERE id = ?",
  [userId]
);
~~~

Các ví dụ này vẫn cần validation, authorization, giới hạn kích thước và timeout phù hợp. API trực tiếp loại bỏ một parser trung gian; nó không tự làm cho mọi dữ liệu hay thao tác trở nên an toàn.

### Lợi ích của API trực tiếp

- Không cần tạo chuỗi command và quote dữ liệu theo shell.
- Tham số có kiểu hoặc vị trí rõ ràng.
- Lỗi thường được trả về dưới dạng exception hoặc mã lỗi có cấu trúc.
- Có thể đặt timeout, cancellation, buffer và giới hạn tài nguyên qua API.
- Dễ mock trong unit test và quan sát trong telemetry.
- Dễ review luồng dữ liệu từ request đến thao tác cụ thể.
- Ít phụ thuộc vào shell, quoting rules và khác biệt hệ điều hành.

API trực tiếp cũng giảm nguy cơ một thay đổi nhỏ trong input làm thay đổi cấu trúc command. Đây là lý do nên xem việc gọi shell như một ngoại lệ kiến trúc cần giải thích, không phải cách mặc định để thực hiện tác vụ.

## 3. Phân biệt command injection và argument injection

Hai lỗi này có liên quan nhưng khác nhau:

- **Command injection:** dữ liệu làm thay đổi cú pháp hoặc cấu trúc command mà shell hoặc command interpreter thực thi.
- **Argument injection:** dữ liệu được truyền như một argument riêng, nhưng chương trình đích diễn giải nó thành option, subcommand hoặc chế độ hoạt động ngoài dự kiến.

Dùng argument array và không gọi shell sẽ loại bỏ lớp phân tích shell cho dữ liệu argument. Nhưng chương trình đích vẫn có parser command-line riêng.

Ví dụ minh họa an toàn:

~~~javascript
spawn("/usr/bin/report-tool", ["--name", userSuppliedName], {
  shell: false
});
~~~

Ở đây userSuppliedName là một argument riêng. Nó không thể tạo pipe hay redirect của shell. Tuy nhiên, nếu giá trị bắt đầu bằng dấu gạch ngang, report-tool có thể hiểu nó là một option thay vì tên hiển thị, tùy cách tool parse arguments.

Vì vậy cần đồng thời:

1. Dùng executable cố định.
2. Dùng argument array thay vì command string.
3. Đặt option do ứng dụng kiểm soát ở vị trí cố định.
4. Dùng dấu phân cách option/operand như hai dấu gạch ngang nếu chương trình hỗ trợ.
5. Kiểm tra giá trị theo ngữ nghĩa mà chương trình đích mong đợi.
6. Không cho người dùng chọn executable, option tùy ý hoặc subcommand tùy ý.

Dấu phân cách hai dấu gạch ngang thường báo cho CLI rằng các giá trị sau đó là operand, không phải option. Tuy nhiên không phải mọi chương trình đều hỗ trợ hoặc hỗ trợ giống nhau. Phải kiểm tra tài liệu và hành vi của chương trình cụ thể; không xem dấu phân cách này là biện pháp thay thế validation.

## 4. Nếu bắt buộc gọi process, không qua shell

Một số tác vụ không có thư viện phù hợp hoặc yêu cầu tương thích với công cụ hệ thống đã được phê duyệt. Khi đó, dùng API process tạo executable và arguments riêng biệt.

Mẫu an toàn:

~~~text
Executable: đường dẫn cố định do ứng dụng cấu hình
Arguments: danh sách từng giá trị riêng biệt
Shell: tắt
Working directory: thư mục cố định, giới hạn quyền
Environment: allowlist biến cần thiết
Stdin: dữ liệu riêng nếu tool hỗ trợ
Stdout/stderr: đọc có giới hạn
Timeout: hữu hạn
Cancellation: hủy process khi request bị hủy
Privileges: tài khoản ít quyền nhất
~~~

Không làm:

~~~javascript
exec("tool " + userInput);
exec("tool --file " + filePath);
exec("sh -c " + commandText);
~~~

Các đoạn trên minh họa anti-pattern. Dù command string có vẻ chỉ gồm một chương trình, dữ liệu vẫn đi qua shell parser nếu API sử dụng shell.

### Ví dụ Node.js

~~~javascript
import { execFile } from "node:child_process";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);

const result = await execFileAsync(
  "/usr/local/bin/report-tool",
  ["--format", "plain", "--", validatedInputPath],
  {
    shell: false,
    cwd: "/srv/app/work",
    env: {
      PATH: "/usr/local/bin:/usr/bin",
      LANG: "C"
    },
    timeout: 5000,
    maxBuffer: 64 * 1024,
    windowsHide: true
  }
);
~~~

Executable và option được cố định bởi ứng dụng. validatedInputPath phải được kiểm tra theo quy tắc path của ứng dụng. Dấu phân cách hai dấu gạch ngang chỉ có tác dụng nếu report-tool hỗ trợ. maxBuffer giới hạn output được thu vào bộ nhớ; timeout giới hạn thời gian chạy. Cần kiểm tra API theo phiên bản Node.js đang dùng và xử lý lỗi timeout, output vượt giới hạn cùng exit code.

Không bật shell để chạy file batch hoặc command script chỉ vì tiện. Trên Windows, một số định dạng như .bat/.cmd được xử lý qua command interpreter; ưu tiên executable native đã được phê duyệt hoặc API thư viện thay thế.

### Ví dụ Python

~~~python
import subprocess

result = subprocess.run(
    [
        "/usr/local/bin/report-tool",
        "--format",
        "plain",
        "--",
        validated_input_path,
    ],
    shell=False,
    cwd="/srv/app/work",
    env={
        "PATH": "/usr/local/bin:/usr/bin",
        "LANG": "C",
    },
    timeout=5,
    check=True,
    capture_output=True,
    text=True,
)
~~~

subprocess.run mặc định không dùng shell, nhưng nêu rõ shell=False giúp reviewer thấy chủ đích. Dùng list argument, không nối thành một string. check=True biến exit code khác 0 thành lỗi; timeout và output vẫn cần được giới hạn theo nhu cầu. Nếu output có thể lớn, đọc theo stream hoặc redirect vào file tạm có quota thay vì giữ toàn bộ trong RAM.

### Khác biệt khi truyền arguments trên Unix và Windows

Trên Unix-like systems, API process thường truyền executable cùng một mảng argv trực tiếp cho hệ điều hành; shell không tham gia nếu ứng dụng không chủ động gọi shell. Trên Windows, CreateProcess nhận một command-line string. Runtime thường chuyển danh sách argument thành chuỗi theo quy tắc quoting tương thích với runtime hoặc thư viện phổ biến, sau đó chương trình đích tự phân tích chuỗi đó. Không phải mọi executable Windows đều dùng cùng một parser.

Vì vậy, argument array vẫn là lựa chọn đúng và tránh shell, nhưng cần xác minh cách executable đích nhận argument trên nền tảng triển khai. Với công cụ native có parser riêng, kiểm thử bằng stub executable hoặc integration test trên Windows thật. Không tự nối chuỗi command line để cố điều khiển quoting. Tránh gọi file .bat hoặc .cmd qua command interpreter chỉ để tiện; tìm executable native hoặc API thay thế.

## 5. Executable phải cố định và đáng tin

Không để request quyết định tên chương trình hoặc đường dẫn executable:

~~~javascript
spawn(userProvidedProgram, userProvidedArgs);
~~~

Cách này cho phép client lựa chọn chương trình mà process ứng dụng có quyền chạy. Ngay cả khi arguments tách riêng, việc cho phép tùy ý executable có thể biến endpoint thành một process launcher.

Nên:

- Chọn executable trong cấu hình triển khai do quản trị viên kiểm soát.
- Dùng đường dẫn tuyệt đối tới binary đã cài đặt và được phê duyệt.
- Không tìm executable bằng PATH có thể bị request hoặc môi trường runtime sửa.
- Không chạy binary từ thư mục upload, thư mục tạm có thể ghi bởi người dùng hoặc thư mục làm việc của request.
- Kiểm soát quyền ghi đối với binary và thư mục cha.
- Xác minh phiên bản, nguồn cài đặt và integrity của công cụ.
- Không cho người dùng truyền option, executable path hoặc subcommand tùy ý.

Nếu cần hỗ trợ nhiều thao tác, ánh xạ một enum nghiệp vụ do ứng dụng định nghĩa tới một tập executable và argument template cố định. Không biến một tham số request thành command line tổng quát.

## 6. Argument array không thay thế validation

Argument array giữ ranh giới giữa các argument; nó không đảm bảo giá trị có ý nghĩa hợp lệ với chương trình đích.

Ví dụ, một công cụ có option nhận tên file, chế độ xuất hoặc đường dẫn output. Nếu dữ liệu người dùng được truyền ở vị trí option không đúng, CLI có thể hiểu giá trị đó là một flag. Ngay cả khi đã dùng dấu phân cách kết thúc option, một đường dẫn vẫn có thể trỏ tới file ngoài vùng được phép hoặc tới symbolic link không mong muốn.

Validation nên dựa trên hợp đồng nghiệp vụ:

- Kiểm tra kiểu, độ dài và tập ký tự nếu định dạng yêu cầu.
- Kiểm tra enum theo allowlist.
- Kiểm tra đường dẫn nằm trong vùng lưu trữ được phép.
- Kiểm tra file tồn tại, loại file và quyền truy cập theo yêu cầu.
- Giới hạn số lượng, kích thước và tổng thời gian xử lý.
- Không tin extension hoặc tên file do client gửi như bằng chứng nội dung.
- Tách giá trị hiển thị khỏi giá trị dùng làm đường dẫn hoặc option.

Không xóa tùy tiện mọi ký tự đặc biệt khỏi tên người dùng chỉ để truyền cho CLI. Hãy giữ dữ liệu nghiệp vụ hợp lệ, nhưng chuyển nó qua đúng API và kiểm tra theo mục đích cụ thể.

## 7. Kiểm soát đường dẫn và symbolic link

Path traversal và command injection có thể cùng xuất hiện trong một luồng xử lý. Một path không chứa shell metacharacter vẫn có thể trỏ ra ngoài thư mục upload thông qua dấu chấm chấm, absolute path, drive prefix hoặc symbolic link.

Quy trình kiểm soát:

1. Xác định thư mục gốc do ứng dụng quản lý.
2. Chỉ nhận identifier hoặc tên file theo hợp đồng; tránh nhận absolute path tùy ý.
3. Chuẩn hóa và resolve đường dẫn theo semantics của hệ điều hành.
4. Kiểm tra đường dẫn cuối nằm dưới root được phép, có kiểm tra ranh giới separator.
5. Xử lý symbolic link/reparse point theo policy; không chỉ so sánh chuỗi path.
6. Giảm race condition giữa bước kiểm tra và lúc mở file.
7. Tạo file tạm trong thư mục riêng, quyền hạn chế và tên ngẫu nhiên.
8. Dọn file tạm khi process thành công, lỗi, timeout hoặc bị hủy.

Một phép kiểm tra prefix ngây thơ có thể nhầm thư mục có tên bắt đầu giống root với thư mục con thực sự. Cần dùng path API và phép so sánh có ranh giới thư mục. Với tình huống nhạy cảm, ưu tiên API thao tác qua file handle/descriptor đã mở và tùy chọn không theo symlink nếu hệ điều hành hỗ trợ, thay vì kiểm tra path rồi mở lại sau.

Không dùng working directory lấy trực tiếp từ request. Working directory có thể ảnh hưởng cách chương trình tìm file cấu hình, plugin, thư viện hoặc đường dẫn tương đối.

## 8. Kiểm soát option và ngữ nghĩa của CLI

Mỗi chương trình có quy tắc command-line riêng. Cần biết cách nó diễn giải option và operand:

- Option có thể có dạng một dấu gạch ngang, hai dấu gạch ngang hoặc dạng riêng của ứng dụng.
- Một số chương trình hỗ trợ dấu phân cách hai dấu gạch ngang để kết thúc option parsing.
- Một số chương trình có subcommand và option theo từng subcommand.
- Một số chương trình nhận file từ stdin hoặc tự đọc cấu hình mặc định.
- Một số chương trình tìm plugin hoặc config từ thư mục hiện tại.
- Một số chương trình có option ghi đè file, đọc file cấu hình hoặc mở network.

Đừng để dữ liệu người dùng trở thành tên option. Dùng một template argument cố định và đưa dữ liệu vào đúng operand. Nếu CLI không có cách phân biệt an toàn option với operand, hãy chọn thư viện khác hoặc viết wrapper nhỏ được kiểm soát.

Ví dụ grep minh họa cách tách pattern khỏi tên file:

~~~javascript
spawn("/usr/bin/grep", ["-F", "-e", searchText, "--", validatedPath], {
  shell: false
});
~~~

-F yêu cầu tìm chuỗi cố định thay vì regex; -e chỉ định pattern; dấu phân cách hai dấu gạch ngang kết thúc option trước operand nếu phiên bản grep hỗ trợ. Vẫn phải kiểm tra path và giới hạn thời gian/output. Đây là ví dụ cho thấy argument array và ngữ nghĩa CLI phải được xem xét cùng nhau.

## 9. Kiểm soát environment và working directory

Process con thường kế thừa environment của ứng dụng. Biến môi trường có thể ảnh hưởng executable lookup, thư viện động, proxy, locale, cấu hình runtime, thư mục tạm và hành vi chương trình.

Không truyền nguyên environment nếu process chỉ cần một số biến. Xây dựng allowlist:

- PATH cố định hoặc bỏ phụ thuộc PATH bằng executable tuyệt đối.
- Locale và encoding được xác định.
- Thư mục tạm riêng với quyền hạn chế.
- Biến cấu hình cần thiết và đã được kiểm soát.
- Các biến hệ thống bắt buộc theo nền tảng nếu process cần.

Tránh để dữ liệu request ghi vào PATH, biến loader, biến shell, biến proxy hoặc biến cấu hình tùy ý. Trên Windows, một số process cần các biến hệ thống như SystemRoot; không xóa sạch environment một cách máy móc mà không hiểu yêu cầu runtime. Chỉ giữ những biến cần thiết và đặt giá trị do deployment kiểm soát.

Working directory nên là một thư mục cố định, không cho người dùng ghi các file cấu hình mà chương trình có thể tự động nạp. Tránh chạy từ thư mục upload hoặc thư mục hiện hành không xác định.

## 10. Dùng stdin thay vì nhét dữ liệu lớn vào arguments

Nếu công cụ hỗ trợ stdin, truyền nội dung qua input stream có thể phù hợp hơn so với command-line argument:

- Tránh giới hạn độ dài command line.
- Không để nội dung xuất hiện trong process listing theo cách argument có thể bị lộ.
- Không phải quote một chuỗi dài.
- Có thể stream dữ liệu và áp dụng backpressure.

Tuy nhiên, stdin chỉ là kênh truyền dữ liệu; nó không tự xác thực hoặc làm sạch nội dung. Nếu chương trình đích coi stdin là script, query hoặc file cấu hình, nội dung vẫn có thể điều khiển hành vi của chương trình. Chỉ dùng khi giao thức stdin của tool đã hiểu rõ và dữ liệu được kiểm tra theo schema tương ứng.

Không gửi secret qua command-line argument nếu có thể tránh, vì process arguments có thể xuất hiện trong process inspection, diagnostic dump hoặc log hệ thống. Ưu tiên secret store, file descriptor/handle hoặc cơ chế credential được công cụ hỗ trợ.

## 11. Timeout, output và giới hạn tài nguyên

Một process không qua shell vẫn có thể treo, tiêu thụ CPU, cấp phát bộ nhớ lớn, tạo nhiều child process hoặc ghi output vô hạn. Cần đặt giới hạn độc lập:

| Giới hạn | Mục tiêu |
|---|---|
| Timeout/deadline | Kết thúc process không hoàn tất đúng hạn |
| Cancellation | Dừng khi request client bị hủy |
| Output cap | Không đọc stdout/stderr vô hạn vào RAM |
| Input size cap | Không gửi dữ liệu lớn ngoài hợp đồng |
| Concurrency cap | Giới hạn số process đồng thời |
| CPU/memory limit | Hạn chế tài nguyên process theo OS/container |
| File/storage quota | Ngăn tạo file tạm hoặc output không giới hạn |
| Process tree control | Dừng cả process con khi timeout nếu phù hợp |
| Network policy | Không cho công cụ truy cập mạng nếu không cần |

Khi timeout, cần xác định process có child process không và API có hủy toàn bộ process tree hay chỉ process cha. Trên hệ điều hành hỗ trợ, dùng process group/job object/container hoặc cơ chế tương đương để dừng cây process. Không giả định kill process cha sẽ tự động dừng mọi process con.

Đọc stdout và stderr theo cách không làm đầy pipe. Nếu process ghi quá nhiều dữ liệu mà ứng dụng không đọc, process có thể bị block khi pipe đầy. Có thể đọc đồng thời, giới hạn số byte, hoặc redirect tới file tạm có quota và cleanup. Không log output thô không giới hạn.

## 12. Quyền chạy và cách ly process

Process con chạy với quyền của tài khoản ứng dụng trừ khi được cấu hình khác. Nếu tài khoản đó có quyền đọc secret, ghi dữ liệu production hoặc truy cập mạng nội bộ, một lỗi trong công cụ được gọi có thể mở rộng ảnh hưởng.

Áp dụng least privilege:

- Dùng service account riêng cho tác vụ.
- Chỉ cấp quyền đọc/ghi thư mục cần thiết.
- Không mount secret hoặc thư mục nhạy cảm nếu không cần.
- Giới hạn network egress.
- Dùng container, sandbox hoặc OS security boundary phù hợp.
- Bật giới hạn CPU, memory, process count và file descriptors/handles.
- Không chạy với quyền administrator/root nếu không có yêu cầu rõ.
- Tách công cụ xử lý file upload khỏi process phục vụ request nếu rủi ro cao.

Nếu công cụ xử lý file không tin cậy, hãy cân nhắc worker pool cô lập, queue có giới hạn và thời hạn công việc. Không để request đồng bộ tạo vô hạn process mới.

## 13. Xử lý exit code, stdout và stderr như dữ liệu không tin cậy

Exit code cho biết trạng thái theo hợp đồng của chương trình, nhưng không nên giả định chỉ có 0 và 1 hoặc mọi lỗi đều có cùng ý nghĩa. Đọc tài liệu tool, ánh xạ exit code sang lỗi ứng dụng và không đưa raw stderr trực tiếp cho người dùng.

stdout và stderr cũng có thể chứa nội dung từ file, tên người dùng hoặc hệ thống bên ngoài. Nếu ghi log:

- Giới hạn độ dài.
- Redact token, path nhạy cảm và dữ liệu cá nhân.
- Escape CR/LF và ký tự điều khiển để tránh log injection.
- Gắn request ID và process task ID.
- Không ghi toàn bộ file hoặc payload đầu vào.
- Không dùng output làm command tiếp theo mà không parse và validate.

Khi hiển thị cho người dùng, encode theo context HTML hoặc JSON tương ứng. Không render stderr như trusted HTML.

## 14. Các tình huống nên thay shell bằng API

### File system

Thay vì gọi command copy hoặc remove, dùng filesystem API với path đã xác minh. API cho phép kiểm soát file handle, quyền, lỗi và symlink rõ hơn. Không dùng shell glob để chọn file do người dùng kiểm soát.

### HTTP và download

Dùng HTTP client có timeout, redirect policy, TLS validation, response size limit và cancellation. Gọi curl qua shell thường thêm một lớp quoting và làm khó việc kiểm soát redirect hoặc output.

### Database

Dùng driver với prepared statements và transaction. Không gọi CLI database với câu query ghép chuỗi. Parameter binding tách dữ liệu khỏi cú pháp SQL; vẫn cần authorization và giới hạn truy vấn.

### Archive và giải nén

Dùng thư viện archive để kiểm tra entry path, kích thước sau giải nén, số lượng entry và symlink. Không giải nén archive không tin cậy vào thư mục tùy ý bằng shell command. Cần phòng zip slip, decompression bomb và file overwrite.

### Crypto và hashing

Dùng crypto API của runtime để hash, verify signature và mã hóa. Không ghép secret hoặc dữ liệu đầu vào vào command line gọi công cụ crypto nếu API chuẩn đáp ứng được yêu cầu.

### Image/PDF conversion

Ưu tiên thư viện được duy trì. Nếu cần converter native, chạy executable cố định trong sandbox, không shell, giới hạn kích thước file, thời gian, bộ nhớ và output. Đừng coi MIME type hoặc extension là bằng chứng file thực sự thuộc định dạng khai báo.

## 15. Khi shell thực sự không thể tránh

Một số hệ thống legacy hoặc workflow đặc thù có thể chỉ cung cấp shell interface. Khi đó cần phê duyệt kiến trúc và giảm thiểu rủi ro:

1. Chỉ dùng một shell và một nền tảng đã xác định.
2. Không nối input không tin cậy trực tiếp vào command text.
3. Dùng thư viện quote/escape chính thức cho đúng shell nếu không thể truyền argument array.
4. Tốt hơn, tạo một script cố định trong source code đã review và truyền dữ liệu qua stdin hoặc file input có schema.
5. Không cho người dùng điều khiển command, option, redirect, path output hoặc shell flags.
6. Chạy với quyền tối thiểu và environment cố định.
7. Giới hạn timeout, output, concurrency và process tree.
8. Có test riêng cho quoting, Unicode, whitespace, quote và ký tự điều khiển trên đúng shell.
9. Ghi lại lý do không thể thay bằng API và người chịu trách nhiệm duy trì.
10. Review lại khi thay OS, shell version hoặc cách gọi process.

Không có một hàm escape dùng chung cho mọi shell. Nếu không thể xác định chính xác parser và quoting rules, không xây một lớp tự quote bằng replace. Thay đổi thiết kế để loại bỏ shell hoặc đưa dữ liệu qua một kênh không phải command syntax.

## 16. Kiểm thử bảo mật

Kiểm thử nên bao phủ cả cấu trúc gọi process lẫn hành vi chương trình đích.

| Nhóm test | Dữ liệu/tình huống | Kết quả mong đợi |
|---|---|---|
| Shell metacharacters | Input có ký tự đặc biệt của shell | Được truyền như dữ liệu hoặc bị validation từ chối; không tạo command mới |
| Quote/whitespace | Khoảng trắng, quote và Unicode | Ranh giới argument không thay đổi |
| Argument beginning with dash | Operand bắt đầu bằng dấu gạch ngang | Không bị hiểu thành option ngoài dự kiến |
| Executable selection | Request cố cung cấp tên chương trình | Bị từ chối; executable vẫn là cấu hình cố định |
| Path traversal | Path ra ngoài storage root | Bị từ chối sau canonicalization và kiểm tra boundary |
| Symlink | Path trỏ qua symbolic link | Không vượt khỏi vùng cho phép |
| Environment | Request cố thay biến môi trường | Không ảnh hưởng environment của child process |
| Working directory | Request cố chọn cwd | cwd vẫn là thư mục cố định |
| Timeout | Tool chạy lâu hoặc không kết thúc | Process và child process được dừng theo policy |
| Output flood | Tool ghi stdout/stderr lớn | Output bị giới hạn, không làm cạn bộ nhớ |
| Cancellation | Client disconnect | Process được hủy và tài nguyên được cleanup |
| Exit code | Tool trả mã lỗi | Được ánh xạ thành lỗi ứng dụng phù hợp |
| Logging | stderr chứa CR/LF hoặc dữ liệu nhạy cảm | Log được escape, giới hạn và redact |
| Concurrency | Nhiều request gọi tool cùng lúc | Semaphore/queue giữ giới hạn process |

Dùng mock executable hoặc test helper được kiểm soát để xác minh argument boundaries và environment. Không cần chạy payload phá hoại hoặc command tùy ý. Trong test tích hợp, dùng file fixture và thư mục tạm riêng; không chạy trên dữ liệu production.

### Kiểm tra argument boundaries

Một test helper có thể ghi lại từng argument nhận được dưới dạng JSON hoặc một định dạng có cấu trúc. Gửi input có khoảng trắng, quote, Unicode và dấu gạch ngang để xác nhận mỗi giá trị vẫn là một argument đơn, đúng vị trí. Kiểm tra executable path, cwd và environment theo allowlist.

Đừng chỉ assert command string cuối cùng, vì API không qua shell có thể không tạo một command string như vậy. Kiểm tra danh sách arguments mà process nhận được hoặc dùng stub process để quan sát.

## 17. Checklist triển khai

- [ ] Đã tìm API hoặc thư viện trực tiếp cho tác vụ trước khi cân nhắc shell.
- [ ] Không nối dữ liệu không tin cậy vào command string.
- [ ] Khi cần process, executable là đường dẫn cố định do ứng dụng kiểm soát.
- [ ] Dùng argument array và tắt shell.
- [ ] Dữ liệu được validation theo ngữ nghĩa của tool, không chỉ theo cú pháp shell.
- [ ] Dùng dấu phân cách kết thúc option parsing khi tool hỗ trợ; không xem nó là validation.
- [ ] Không để request chọn executable, option tùy ý, cwd hoặc environment.
- [ ] Path được canonicalize, kiểm tra boundary và xử lý symlink/race.
- [ ] Environment và working directory được giới hạn.
- [ ] Dữ liệu lớn/nhạy cảm dùng stdin hoặc file handle nếu tool hỗ trợ.
- [ ] Timeout, cancellation, output cap và concurrency cap được cấu hình.
- [ ] Process tree, CPU, memory, file và network được giới hạn phù hợp.
- [ ] stdout/stderr được xem là dữ liệu không tin cậy và không log nguyên văn không giới hạn.
- [ ] Process chạy với service account ít quyền nhất.
- [ ] Có test argument boundaries, path, option, timeout, cancellation và output flood.
- [ ] Nếu shell không thể tránh, có lý do, shell cụ thể, quoting library phù hợp và review riêng.

Ưu tiên API không qua shell giúp ứng dụng giữ dữ liệu tách khỏi cú pháp lệnh, giảm phụ thuộc vào quoting rules và làm rõ quyền kiểm soát từng thao tác. Khi cần gọi chương trình ngoài, dùng executable cố định với argument array, không qua shell, rồi giới hạn path, environment, quyền, thời gian, output và tài nguyên. Đây là cách giảm command injection và argument injection mà vẫn giữ được khả năng tích hợp công cụ hệ thống khi thực sự cần.

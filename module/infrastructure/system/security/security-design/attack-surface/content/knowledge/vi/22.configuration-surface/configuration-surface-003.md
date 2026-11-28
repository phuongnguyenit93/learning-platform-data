# Command-line argument

Command-line argument là giá trị được truyền cho một chương trình khi khởi chạy, thường gồm tên lệnh, option/flag và các positional argument. Ví dụ, một công cụ có thể nhận tên file, đường dẫn thư mục, URL, tên môi trường, bộ lọc, chế độ chạy hoặc tham số kết nối. Các argument có thể do người dùng nhập trực tiếp, được tạo bởi shell script, CI/CD pipeline, IDE task, scheduler, service wrapper hoặc một ứng dụng khác.

Trong configuration surface, command-line argument là một đầu vào cấu hình có thể thay đổi hành vi chương trình và đôi khi quyết định chương trình truy cập tài nguyên nào, thực thi công cụ nào hoặc gửi dữ liệu tới đâu. Một giá trị không được kiểm tra có thể gây option injection, command injection, path traversal, truy cập sai môi trường hoặc làm lộ secret. Ngay cả khi chương trình không có lỗ hổng thực thi lệnh, argument vẫn có thể bị lộ qua process listing, log, shell history, telemetry hoặc crash report.

Bảo vệ command-line argument cần hiểu chính xác cách argument được phân tích trên nền tảng chạy, tách dữ liệu khỏi cú pháp lệnh, xác thực theo ngữ cảnh sử dụng, giới hạn quyền của process, bảo vệ secret và kiểm thử cả đường gọi trực tiếp lẫn đường gọi gián tiếp từ script, API hoặc pipeline. Không nên coi một giá trị là đáng tin chỉ vì nó đến từ CLI nội bộ; script, file cấu hình, CI variable hoặc upstream caller đều có thể bị sửa đổi.

## 1. Argument nằm ở đâu trong đường thực thi

Một tiến trình thường nhận một danh sách argument khi khởi chạy. Trên hệ thống Unix-like, chương trình được gọi qua cơ chế như execve với danh sách argv riêng biệt. Shell phân tích dòng lệnh trước khi khởi chạy process, xử lý quote, escape, variable expansion, globbing và pipeline. Vì vậy, chuỗi người dùng gõ vào terminal không nhất thiết giống các phần tử mà chương trình thực sự nhận.

Trên Windows, CreateProcess truyền command-line string cho process; runtime hoặc chương trình tự phân tích chuỗi đó thành argument theo quy tắc riêng. Các runtime phổ biến có quy tắc quote và escape khác nhau ở một số tình huống. Khi có shell như cmd.exe hoặc PowerShell tham gia, còn có thêm một lớp phân tích cú pháp.

Một luồng điển hình:

1. Người dùng, script hoặc caller tạo giá trị.
2. Shell hoặc runtime xây dựng cách gọi process.
3. Hệ điều hành khởi chạy executable.
4. Runtime hoặc parser của ứng dụng phân tích argument.
5. Ứng dụng ánh xạ option và positional argument vào cấu hình.
6. Giá trị được dùng để đọc file, gọi API, truy vấn database hoặc khởi chạy process khác.

Cần kiểm tra từng ranh giới. Một giá trị có thể an toàn ở bước parse nhưng trở nên nguy hiểm khi được nối vào shell command, query, URL hoặc đường dẫn file ở bước sau.

## 2. Phân loại argument và mức độ tin cậy

Các dạng argument phổ biến:

| Loại | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| Flag | verbose, dry-run, force | Thay đổi hành vi hoặc bỏ qua guardrail |
| Option có giá trị | output, timeout, profile | Giá trị sai kiểu hoặc vượt phạm vi |
| Positional argument | file, directory, resource ID | Path traversal, sai đối tượng hoặc sai môi trường |
| Subcommand | build, deploy, delete | Kích hoạt thao tác có tác động lớn |
| Filter/query | search expression, selector | Injection hoặc truy vấn tốn tài nguyên |
| URL/host | endpoint, callback URL | SSRF, redirect hoặc lộ credential |
| Credential | token, password, private key | Lộ qua process metadata và log |
| Response/config file | @args.txt, config path | Đọc file ngoài ý muốn hoặc mở rộng cấu hình |
| Forwarded argument | tham số chuyển cho tool khác | Option injection hoặc thay đổi hành vi tool đích |

Đánh giá nguồn argument theo trust boundary:

- Giá trị nhập trực tiếp bởi người dùng.
- Giá trị lấy từ environment variable hoặc file cấu hình.
- Giá trị được sinh bởi CI/CD variable hoặc workflow input.
- Giá trị lấy từ API request, message hoặc database.
- Giá trị do process cha chuyển tiếp.
- Giá trị do package script, IDE task hoặc plugin cung cấp.

Nguồn nội bộ không đồng nghĩa đáng tin. Một pull request từ fork có thể kiểm soát input của pipeline; một job có thể nhận giá trị từ branch name; một service có thể chuyển dữ liệu request HTTP thành argument. Xác định caller thực tế và quyền của caller trước khi tin dữ liệu.

## 3. Option parsing và hành vi mặc định

Parser cần có quy tắc rõ ràng cho option, giá trị, positional argument và subcommand. Cấu hình mơ hồ có thể khiến cùng một chuỗi được hiểu theo nhiều cách hoặc làm người vận hành vô tình bật chức năng nguy hiểm.

Nên:

- Từ chối option không biết thay vì âm thầm bỏ qua.
- Xác định rõ option nào bắt buộc, tùy chọn hoặc chỉ hợp lệ với subcommand nhất định.
- Kiểm soát option bị lặp và quy định giá trị cuối cùng hay từ chối.
- Tránh viết parser thủ công bằng cách tách chuỗi theo dấu cách.
- Quy định rõ thứ tự ưu tiên giữa CLI, environment, config file và default.
- Dùng default an toàn, không tự bật chế độ debug, public bind hoặc destructive mode.
- Hiển thị help và error message không tiết lộ secret.
- Không dùng abbreviation tự động nếu nó có thể làm thay đổi ý nghĩa khi thêm option mới.
- Kiểm tra tương thích parser khi nâng cấp thư viện.

Ví dụ, nếu công cụ có option cho môi trường triển khai, giá trị thiếu hoặc không hợp lệ không nên âm thầm rơi về production. Hãy yêu cầu giá trị rõ ràng hoặc dùng default an toàn đã được xác định.

## 4. Shell parsing và ranh giới giữa dữ liệu với cú pháp

Command injection thường xuất hiện khi ứng dụng ghép dữ liệu vào một chuỗi lệnh rồi đưa chuỗi đó cho shell. Shell có thể diễn giải các ký tự như dấu chấm phẩy, pipe, redirect, command substitution, quote hoặc biến môi trường thành cú pháp điều khiển.

Cách an toàn hơn là gọi executable trực tiếp bằng API nhận executable và danh sách argument riêng, không bật shell. Ví dụ:

~~~python
import subprocess

subprocess.run(
    ["tool-name", "--output", output_path, input_path],
    check=True,
    shell=False,
)
~~~

Cách này giúp tách từng argument khỏi cú pháp shell, nhưng không tự động ngăn mọi dạng injection. Tool đích vẫn có thể hiểu một giá trị là option, query, URL hoặc expression có tác động. Cần validate theo ngữ cảnh và kiểm soát hành vi của executable được gọi.

Tránh các mẫu như nối input vào chuỗi rồi truyền cho shell, dùng shell=True với dữ liệu không tin cậy, hoặc xây dựng PowerShell/cmd command bằng string concatenation. Nếu thực sự cần shell feature, hãy giới hạn input bằng allowlist, dùng cơ chế quoting đúng nền tảng và đánh giá lại thiết kế.

## 5. Argument injection vào chương trình con

Argument injection khác command injection. Ứng dụng có thể gọi đúng executable mà không dùng shell, nhưng dữ liệu vẫn bị chương trình đích diễn giải như option hoặc tham số điều khiển.

Ví dụ, ứng dụng muốn gọi công cụ xử lý file với tên file do người dùng cung cấp. Nếu tên file bắt đầu bằng dấu gạch ngang, tool đích có thể hiểu nó là một option như xóa file, đọc cấu hình hoặc ghi ra vị trí khác. Executable không bị thay thế, nhưng hành vi của nó vẫn bị thay đổi.

Biện pháp:

- Dùng đường dẫn executable cố định hoặc resolve từ vị trí tin cậy.
- Truyền argument theo danh sách, không ghép chuỗi.
- Dùng dấu kết thúc option như -- khi tool đích hỗ trợ và tài liệu xác nhận semantics.
- Dùng dạng option=value khi parser hỗ trợ và phù hợp.
- Kiểm tra giá trị không bị hiểu thành subcommand hoặc option.
- Allowlist subcommand và option mà ứng dụng cho phép.
- Không chuyển toàn bộ argument của caller sang tool con nếu không cần.
- Kiểm tra tài liệu và phiên bản của executable đích.

Dấu -- không phải quy tắc phổ quát cho mọi chương trình. Không được giả định nó luôn kết thúc option parsing; cần xác minh parser của tool thực tế. Với một số tool, cách an toàn hơn là dùng API thư viện thay vì process bên ngoài.

## 6. Kiểm tra kiểu dữ liệu, phạm vi và số học

Argument có thể sai kiểu, quá lớn, âm, tràn số hoặc chứa giá trị đặc biệt. Chuyển đổi kiểu không thành công không nên làm chương trình rơi về giá trị mặc định nguy hiểm.

Cần:

- Parse số bằng hàm có kiểm tra lỗi rõ ràng.
- Kiểm tra min/max và giới hạn theo nghiệp vụ.
- Kiểm tra overflow trước khi nhân, cộng hoặc cấp phát bộ nhớ.
- Từ chối NaN và Infinity nếu không có use case.
- Kiểm tra đơn vị đo như milliseconds/seconds/bytes.
- Giới hạn batch size, worker count, retry count và timeout.
- Kiểm tra enum theo danh sách cho phép.
- Chuẩn hóa boolean theo cú pháp duy nhất.
- Phân biệt giá trị bị bỏ trống với giá trị bằng zero.
- Từ chối giá trị mơ hồ thay vì tự đoán.

Ví dụ, timeout âm có thể mang ý nghĩa vô hạn trong một thư viện; worker count quá lớn có thể làm cạn tài nguyên; số nguyên rất lớn có thể gây overflow hoặc cấp phát bộ nhớ không kiểm soát.

## 7. Độ dài, encoding và ký tự đặc biệt

Argument có thể chứa Unicode, ký tự điều khiển, null byte, newline hoặc chuỗi rất dài. Các lớp runtime, parser và thư viện downstream có thể xử lý chúng khác nhau.

Cần:

- Đặt giới hạn độ dài cho từng argument và tổng argv.
- Xác định encoding được chấp nhận.
- Xử lý Unicode normalization nhất quán khi so sánh identifier hoặc path.
- Từ chối ký tự null nếu API hoặc hệ thống file không hỗ trợ.
- Kiểm soát control character trong tên file, log và terminal output.
- Không dùng regex đơn giản thay cho parser của định dạng phức tạp.
- Kiểm tra ký tự giống nhau về hình thức nhưng khác code point khi tên tài nguyên nhạy cảm.
- Không cắt chuỗi tùy tiện làm thay đổi ý nghĩa hoặc tạo collision.
- Đảm bảo error message không in ký tự điều khiển có thể thao túng terminal.

Giới hạn phải phù hợp với giao thức và use case. Cắt bớt argument dài có thể làm hai giá trị khác nhau trở thành cùng một giá trị; thường nên từ chối và báo lỗi thay vì âm thầm truncate.

## 8. Path argument và kiểm soát filesystem

Argument chứa đường dẫn thường được dùng để đọc, ghi, xóa hoặc giải nén file. Nếu đường dẫn đến từ caller không tin cậy, cần ngăn path traversal và truy cập ngoài thư mục được phép.

Các biện pháp:

- Xác định thư mục gốc được phép trước khi xử lý.
- Chuẩn hóa và resolve path theo semantics của hệ điều hành.
- Kiểm tra đường dẫn cuối cùng vẫn nằm trong root được phép.
- Xử lý path tuyệt đối, relative path, drive letter và UNC path.
- Kiểm soát symlink, junction, reparse point và hard link theo nền tảng.
- Không chỉ kiểm tra prefix chuỗi vì path có thể có separator hoặc normalization khác.
- Dùng API filesystem an toàn và quyền tối thiểu.
- Giới hạn file size, loại file và số lượng file.
- Tránh ghi đè file quan trọng khi output path trùng input hoặc config.
- Xử lý race condition giữa kiểm tra path và mở file khi threat model yêu cầu.

Ví dụ, nếu công cụ chỉ được phép đọc file dưới một workspace, cần resolve đường dẫn và xác minh vị trí thực tế sau khi xử lý symlink. Kiểm tra chuỗi bắt đầu bằng tên workspace là chưa đủ.

## 9. URL, host và network argument

Một CLI có thể nhận URL hoặc hostname để tải file, gọi API, kiểm tra health hoặc đồng bộ dữ liệu. URL do caller kiểm soát có thể tạo SSRF hoặc truy cập mạng không dự kiến.

Cần:

- Allowlist scheme, host, port và path theo mục đích.
- Chặn loopback, link-local, private address hoặc metadata endpoint nếu không cần.
- Kiểm tra DNS resolution và địa chỉ thực tế.
- Kiểm tra redirect và không chuyển credential sang host khác.
- Đặt connect/read timeout và response size limit.
- Giới hạn số redirect và xử lý DNS rebinding.
- Không tin URL chỉ vì hostname có vẻ hợp lệ.
- Không cho phép protocol không cần thiết như file hoặc custom scheme.
- Dùng egress policy để giới hạn đường mạng.
- Không đưa token vào URL query string.

Một CLI nội bộ dùng để fetch URL vẫn có thể bị điều khiển gián tiếp qua pipeline, job input hoặc API wrapper. Đầu vào cần được kiểm tra ngay tại nơi thực hiện network request.

## 10. Secret trong command-line argument

Không truyền password, API key, bearer token, private key hoặc dữ liệu xác thực nhạy cảm qua argument nếu có lựa chọn an toàn hơn. Argument có thể xuất hiện trong process listing, công cụ quản trị, telemetry, crash report, shell history, log CI hoặc thông tin chẩn đoán.

Rủi ro có thể gồm:

- User khác cùng máy đọc process metadata theo quyền hệ điều hành.
- Công cụ giám sát ghi lại command line.
- CI log in lệnh đã expand secret.
- Shell history lưu câu lệnh có credential.
- Error report hoặc support bundle chứa process arguments.
- Process con kế thừa hoặc ghi lại argument.
- Lệnh bị copy vào ticket, chat hoặc tài liệu vận hành.

Ưu tiên secret manager, credential helper, OS key store, file descriptor hoặc stdin theo thiết kế của công cụ. Environment variable không tự động an toàn: chúng có thể được kế thừa bởi process con và có thể đọc được trong một số mô hình quyền. Nếu buộc phải dùng argument vì giới hạn của tool, dùng token ngắn hạn, scope hẹp, giảm thời gian tồn tại và tránh log command line.

Ví dụ cách truyền dữ liệu nhạy cảm qua stdin khi công cụ hỗ trợ:

~~~python
import subprocess

subprocess.run(
    ["tool-name", "login", "--token-stdin"],
    input=token,
    text=True,
    check=True,
    shell=False,
)
~~~

Không in token vào stdout/stderr và không lưu nó trong shell history. Cần xác minh tool thực sự hỗ trợ stdin và không ghi nội dung đó vào log nội bộ.

## 11. Cấu hình ưu tiên và xung đột nguồn

Ứng dụng thường nhận cấu hình từ nhiều nguồn: command-line argument, environment variable, config file, remote configuration và default. Nếu thứ tự ưu tiên không rõ, attacker có thể ghi đè cấu hình an toàn hoặc người vận hành tưởng một giá trị đang có hiệu lực trong khi chương trình dùng giá trị khác.

Cần:

- Công bố thứ tự ưu tiên giữa các nguồn.
- Phân biệt cấu hình vận hành với policy bảo mật bắt buộc.
- Không cho argument thông thường ghi đè guardrail được quản lý tập trung.
- Hiển thị nguồn của giá trị hiệu lực trong chế độ diagnostic an toàn.
- Không hiển thị secret khi dump cấu hình.
- Từ chối giá trị mâu thuẫn hoặc không hợp lệ.
- Ghi audit khi thay đổi cấu hình nhạy cảm.
- Kiểm tra config file có quyền truy cập phù hợp.
- Kiểm soát symlink và path của config file.
- Tránh cho user không tin cậy chỉ định file cấu hình tùy ý nếu file đó có thể nới lỏng policy.

Ví dụ, cờ bỏ qua xác minh TLS có thể được thêm vào CLI để debug. Trong môi trường production, policy có thể cấm lựa chọn này bất kể argument được truyền vào. Guardrail cần được áp dụng ở lớp có thẩm quyền, không phụ thuộc vào người dùng nhớ không bật flag.

## 12. Response file và argument expansion

Một số chương trình hỗ trợ response file, ví dụ cú pháp @file, để đọc nhiều argument từ file. Cơ chế này tiện cho lệnh dài nhưng tạo thêm nguồn input và khả năng đọc file ngoài ý muốn.

Cần:

- Xác định có hỗ trợ response file hay không.
- Chỉ cho phép đường dẫn file trong phạm vi được duyệt.
- Kiểm tra owner và permission của file.
- Giới hạn kích thước, số dòng, độ sâu expansion và số file lồng nhau.
- Ngăn vòng lặp hoặc recursive expansion.
- Xác định encoding và cách quote trong file.
- Không cho file chứa secret bị ghi vào log.
- Không cho caller không tin cậy chọn response file tùy ý.
- Kiểm tra symlink, path traversal và race condition.
- Ghi nhận nguồn cấu hình đã được mở rộng khi cần audit.

Cũng cần xem xét expansion do shell, runtime, wrapper hoặc CLI framework thực hiện. Một lớp có thể mở rộng wildcard hoặc environment variable trước khi parser của ứng dụng nhận dữ liệu. Hãy kiểm thử argv thực tế mà chương trình nhận.

## 13. Subcommand và thao tác có tác động cao

CLI thường gom nhiều chức năng dưới các subcommand như init, deploy, rotate, delete, restore hoặc admin. Một subcommand có thể làm thay đổi tài nguyên production hoặc phá hủy dữ liệu.

Nên:

- Phân quyền theo subcommand và resource scope.
- Tách thao tác đọc khỏi thao tác thay đổi hoặc phá hủy.
- Yêu cầu environment/target rõ ràng cho hành động quan trọng.
- Dùng default an toàn và dry-run khi phù hợp.
- Xác minh target trước khi thực hiện.
- Yêu cầu approval hoặc xác thực lại cho hành động nhạy cảm.
- Không để flag debug hoặc force bỏ qua policy bắt buộc.
- Ghi audit actor, command, target, outcome và request ID.
- Kiểm soát quyền của process ở hệ điều hành và dịch vụ đích.
- Kiểm thử các tổ hợp option có thể thay đổi ý nghĩa lệnh.

Ví dụ, một lệnh xóa nên yêu cầu resource identifier cụ thể và kiểm tra môi trường. Không nên mặc định chọn production hoặc xóa toàn bộ khi positional argument bị thiếu.

## 14. Gọi process con an toàn

Khi ứng dụng dùng argument để gọi chương trình khác, cần bảo vệ cả executable, argument và environment của process con.

Nguyên tắc:

- Dùng đường dẫn executable đã xác minh hoặc absolute path đáng tin cậy.
- Tránh tìm executable từ PATH có thể bị caller kiểm soát.
- Truyền danh sách argument riêng và tắt shell khi có thể.
- Allowlist subcommand và option.
- Không chuyển tiếp toàn bộ input từ người dùng.
- Giới hạn environment variable được kế thừa.
- Dùng working directory cố định hoặc đã xác minh.
- Đặt timeout và xử lý process termination.
- Giới hạn stdout/stderr và tránh log secret.
- Chạy process con với quyền tối thiểu.
- Xác minh exit code và output trước khi dùng tiếp.
- Dọn file tạm và resource khi process thất bại.

Nếu executable được chọn bằng tên ngắn, PATH hijacking có thể khiến chương trình chạy binary khác. Với tool quan trọng, resolve executable từ vị trí cài đặt được quản lý và kiểm tra quyền ghi của thư mục chứa nó.

## 15. Khác biệt giữa POSIX, Windows, cmd.exe và PowerShell

Không có một quy tắc quote/escape duy nhất áp dụng cho mọi hệ điều hành và shell.

- **POSIX shell:** xử lý quote, variable expansion, globbing, command substitution, pipeline và redirection trước khi gọi process.
- **Windows CreateProcess:** nhận command-line string; runtime hoặc ứng dụng đích phân tích chuỗi thành argument theo quy tắc của nó.
- **cmd.exe:** có metacharacter và expansion riêng; quote không giống POSIX shell.
- **PowerShell:** có parser, object pipeline, variable expansion và cơ chế gọi native executable riêng.
- **Runtime/framework:** Python, Java, .NET, Node.js và C/C++ có API tạo process và cách quote khác nhau.

Cần dùng API process phù hợp của nền tảng thay vì tự tạo hàm escape dùng chung. Test trên đúng OS và runtime production. Một cách quote an toàn cho POSIX có thể không an toàn cho cmd.exe hoặc PowerShell.

Với Windows, chú ý cách quote dấu ngoặc kép và backslash trước dấu quote, cũng như cách chương trình đích phân tích command-line string. Với PowerShell, tránh xây dựng chuỗi script từ dữ liệu; truyền dữ liệu qua tham số hoặc input channel được kiểm soát.

## 16. Logging, telemetry và error handling

Command line thường hữu ích khi điều tra lỗi, nhưng log toàn bộ argv có thể làm lộ secret hoặc dữ liệu cá nhân. Một số công cụ tự động thu thập process command line để phục vụ giám sát.

Cần:

- Phân loại argument nhạy cảm và đánh dấu tham số cần redact.
- Không ghi password, token, key hoặc nội dung nhạy cảm.
- Không in environment dump chứa secret khi lỗi.
- Ghi tên subcommand và option an toàn thay vì giá trị nhạy cảm.
- Ghi source, principal, target, outcome và correlation ID.
- Chuẩn hóa control character trước khi ghi log.
- Giới hạn độ dài log và error message.
- Không đưa raw argument vào HTML hoặc terminal mà không encode.
- Bảo vệ quyền đọc log và thời hạn lưu.
- Kiểm tra crash report, support bundle và process monitoring.

Nếu cần lưu lại lệnh để audit, hãy lưu bản đã redact hoặc command template cùng metadata. Không cố che secret bằng cách thay vài chuỗi phổ biến; nên biết rõ option nào nhạy cảm và xử lý tại parser hoặc logging layer.

## 17. Output và terminal injection

Argument có thể được phản hồi trong help, error message hoặc output của chương trình. Nếu chứa ANSI escape sequence, control character hoặc nội dung định dạng đặc biệt, nó có thể làm giả giao diện terminal, ẩn nội dung hoặc tạo link gây nhầm lẫn.

Cần:

- Escape control character khi hiển thị giá trị không tin cậy.
- Không tự động render ANSI color hoặc hyperlink từ input.
- Giới hạn độ dài output.
- Encode HTML nếu output được hiển thị trong web UI.
- Tránh ghi nguyên argument vào log terminal.
- Giữ rõ ranh giới giữa tên field và giá trị.
- Không đưa giá trị argument trực tiếp vào thông báo lệnh có thể copy/paste mà không cảnh báo.

Output của CLI có thể được CI thu thập và hiển thị trên web. Do đó, terminal injection có thể chuyển thành vấn đề trong giao diện CI hoặc log viewer nếu hệ thống đích diễn giải escape sequence.

## 18. Argument trong CI/CD, scheduler và automation

Trong pipeline, argument thường được ghép từ branch name, tag, pull request title, workflow input, environment variable hoặc secret. Những giá trị này có thể do contributor không tin cậy kiểm soát.

Cần:

- Không ghép dữ liệu pull request vào shell script bằng string interpolation.
- Dùng cơ chế input/parameter riêng của CI.
- Quote và validate theo đúng shell của runner.
- Tách job xử lý source không tin cậy khỏi job có secret.
- Không expose deploy token cho job build/test không cần.
- Allowlist environment và deployment target.
- Không dùng branch name hoặc tag trực tiếp làm shell fragment.
- Kiểm soát runner image, PATH và executable.
- Ghi lại commit, workflow identity, target và outcome.
- Test workflow với input chứa dấu cách, quote, dấu gạch ngang và ký tự điều khiển.

Ví dụ, tên branch có thể chứa ký tự khiến script shell diễn giải sai nếu được nối trực tiếp vào command. Dùng CI expression để truyền qua input an toàn và xác thực theo quy tắc tên branch của hệ thống.

## 19. Quyền process và sandbox

Ngay cả khi argument được parse an toàn, process có thể gây thiệt hại lớn nếu chạy với quyền cao. Defense in depth yêu cầu giới hạn khả năng của process theo nhiệm vụ.

Cần:

- Chạy bằng user/service account ít quyền nhất.
- Giới hạn filesystem access và working directory.
- Hạn chế network egress theo nhu cầu.
- Dùng sandbox/container khi chạy tool xử lý input không tin cậy.
- Giới hạn CPU, memory, process count và file descriptor.
- Đặt timeout và cơ chế hủy process.
- Hạn chế khả năng truy cập credential store.
- Tách thao tác đọc và ghi khi phù hợp.
- Dùng filesystem hoặc namespace isolation theo nền tảng.
- Kiểm tra process con có kế thừa handle, token hoặc environment không cần thiết không.

Sandbox không thay thế validation. Nó giảm tác động nếu parser hoặc tool có lỗi. Với command chạy từ CI, cần xem xét cả quyền của runner, mounted secret, workspace và cache.

## 20. Kiểm thử bảo mật command-line argument

Kiểm thử nên xác minh cách parser nhận input và hành vi thực tế của ứng dụng, không chỉ kiểm tra help text.

Các nhóm kiểm tra:

1. **Parser correctness:** option thiếu giá trị, option lặp, option lạ và positional count.
2. **Shell boundary:** input chứa quote, whitespace, semicolon, pipe và command substitution không tạo lệnh ngoài dự kiến.
3. **Argument injection:** giá trị bắt đầu bằng dấu gạch ngang không bị hiểu thành option nguy hiểm.
4. **Subcommand scope:** caller không thể chọn subcommand hoặc mode ngoài allowlist.
5. **Type/range:** số âm, overflow, NaN, Infinity và giá trị quá lớn bị từ chối.
6. **Encoding:** Unicode, null byte, newline và control character được xử lý đúng.
7. **Path handling:** absolute path, traversal, UNC path, symlink và junction không vượt root.
8. **URL/SSRF:** scheme, redirect, DNS và private address bị giới hạn.
9. **Secret exposure:** token không xuất hiện trong process listing, log, history hoặc crash report theo thiết kế.
10. **Response file:** file lớn, lồng nhau, path traversal và permission không hợp lệ bị từ chối.
11. **Process execution:** executable path cố định, shell tắt, environment và working directory được giới hạn.
12. **Platform compatibility:** hành vi quote/escape được kiểm tra trên OS và runtime mục tiêu.
13. **CI input:** branch, tag, PR title và workflow input được truyền an toàn.
14. **Authorization:** thao tác deploy/delete/rotate yêu cầu identity và quyền phù hợp.
15. **Resource limits:** argument lớn hoặc query tốn tài nguyên không làm process cạn CPU/memory.
16. **Logging:** error, debug và telemetry không làm lộ secret hoặc cho phép terminal injection.

Dùng test harness và dữ liệu giả trong môi trường kiểm soát. Không kiểm tra bằng cách chạy payload phá hoại trên workstation, repository hoặc hệ thống production. Ghi lại OS, runtime, parser version, argv, expected result và evidence.

## 21. Ví dụ thiết kế CLI an toàn

Giả sử công cụ nội bộ có chức năng đóng gói một thư mục. Một thiết kế an toàn nên:

- Chỉ nhận subcommand đã định nghĩa.
- Yêu cầu input directory và output file rõ ràng.
- Kiểm tra input nằm trong workspace được phép.
- Không ghi đè output đã tồn tại nếu chưa có lựa chọn rõ ràng.
- Giới hạn kích thước và số file.
- Không gọi shell để thực hiện thao tác file.
- Không theo symlink ra ngoài root nếu policy cấm.
- Không log nội dung file hoặc secret.
- Chạy dưới user không có quyền admin.
- Ghi audit về người gọi, thư mục và kết quả.

Ví dụ minh họa cách phân tích argument và kiểm tra lựa chọn:

~~~python
import argparse
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--input", required=True)
parser.add_argument("--output", required=True)
parser.add_argument("--mode", choices=["safe", "fast"], default="safe")
args = parser.parse_args()

workspace = Path("/workspace").resolve()
source = (workspace / args.input).resolve()
target = (workspace / args.output).resolve()

if workspace not in source.parents and source != workspace:
    parser.error("Input path is outside the workspace")

if workspace not in target.parents and target != workspace:
    parser.error("Output path is outside the workspace")
~~~

Đây chỉ là ví dụ minh họa, chưa xử lý đầy đủ race condition, symlink swap, file overwrite, platform-specific path và quyền filesystem. Với dữ liệu nhạy cảm hoặc môi trường nhiều người dùng, cần dùng API mở file an toàn và kiểm tra quyền ở thời điểm thao tác.

## 22. Sai lầm thường gặp

- **Nối input vào shell command:** mở đường command injection.
- **Chỉ tắt shell nhưng không validate:** vẫn có thể xảy ra argument injection vào tool đích.
- **Tự viết parser bằng split theo dấu cách:** xử lý sai quote và escape.
- **Tin dấu -- luôn có tác dụng:** tool đích có thể không hỗ trợ hoặc có semantics khác.
- **Truyền secret qua argument:** lộ trong process metadata và log.
- **Dùng PATH không kiểm soát:** có thể chạy executable giả.
- **Cho phép option không biết:** cấu hình sai có thể bị bỏ qua âm thầm.
- **Dùng default production khi thiếu target:** thao tác có thể đi nhầm môi trường.
- **Kiểm tra path bằng prefix chuỗi:** bỏ sót traversal hoặc symlink.
- **Cho URL tùy ý:** mở đường SSRF và redirect abuse.
- **Log toàn bộ argv:** làm lộ token, PII hoặc dữ liệu nội bộ.
- **Chỉ test trên một OS:** bỏ sót khác biệt parser và quoting.
- **Để CI input đi thẳng vào shell:** contributor có thể kiểm soát cú pháp lệnh.
- **Chạy CLI với quyền admin:** làm tăng tác động của lỗi parser và dependency.
- **Bỏ qua response file:** mở thêm đường đọc config và secret.
- **Cắt ngắn input quá dài:** có thể tạo collision hoặc thay đổi ý nghĩa.

## 23. Checklist thực hành

Khi thiết kế hoặc rà soát command-line argument, hãy kiểm tra:

- [ ] Đã xác định nguồn của từng argument và mức độ tin cậy chưa?
- [ ] Parser có quy tắc rõ cho option, positional argument, subcommand và option lặp không?
- [ ] Option không biết hoặc giá trị thiếu có bị từ chối không?
- [ ] Thứ tự ưu tiên CLI, environment, config file và default có được công bố không?
- [ ] Default có an toàn khi target hoặc mode bị bỏ trống không?
- [ ] Process được gọi bằng API truyền danh sách argument riêng và shell tắt khi phù hợp không?
- [ ] Executable path, PATH, working directory và environment của process con được kiểm soát không?
- [ ] Dữ liệu không tin cậy có thể bị hiểu thành option hoặc subcommand không?
- [ ] Dấu kết thúc option được dùng đúng theo parser của tool đích không?
- [ ] Kiểu dữ liệu, range, overflow, độ dài và encoding được kiểm tra không?
- [ ] Path argument được resolve và giới hạn trong filesystem root cho phép không?
- [ ] Symlink, junction, UNC path và race condition được xem xét không?
- [ ] URL/host argument có allowlist, redirect validation và SSRF protection không?
- [ ] Secret không được truyền qua argv nếu có kênh an toàn hơn không?
- [ ] Environment variable, stdin, file descriptor hoặc secret manager được đánh giá đúng rủi ro không?
- [ ] Response file có giới hạn path, permission, size và expansion depth không?
- [ ] Subcommand có tác động cao được phân quyền, xác nhận và audit không?
- [ ] CI input, branch name, tag và workflow parameter không bị ghép trực tiếp vào shell không?
- [ ] Process chạy với quyền tối thiểu và resource limit phù hợp không?
- [ ] Log, telemetry, error và crash report đã redact secret và xử lý control character không?
- [ ] Có test shell injection, argument injection, path traversal, SSRF và secret exposure không?
- [ ] Có kiểm tra trên đúng OS, shell, runtime và parser version được triển khai không?

Command-line argument là một bề mặt cấu hình và đầu vào thực thi có thể ảnh hưởng trực tiếp tới file, network, process và môi trường triển khai. Khi parser có quy tắc rõ, dữ liệu được tách khỏi cú pháp, executable và quyền process được kiểm soát, path/URL/giá trị được validate theo ngữ cảnh, secret không bị đưa vào argv, còn CI và script truyền input an toàn, tổ chức có thể giảm nguy cơ command injection, argument injection, lộ credential và thao tác nhầm trên tài nguyên quan trọng.

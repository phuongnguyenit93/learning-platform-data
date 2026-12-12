# Không đưa input vào Runtime.exec hoặc template source

## Mục tiêu

Ứng dụng Java đôi khi cần gọi chương trình hệ điều hành để xử lý file, tạo bản xem trước, chuyển đổi định dạng hoặc chạy một tác vụ quản trị. Ứng dụng cũng có thể dùng template engine để tạo HTML, email hoặc tài liệu. Cả hai trường hợp đều có ranh giới thực thi: dữ liệu không tin cậy có thể bị diễn giải thành lệnh hệ điều hành hoặc thành cú pháp template nếu được ghép vào chuỗi chương trình.

Việc dùng API Java không tự động loại bỏ rủi ro injection. Runtime.exec, ProcessBuilder, shell, template engine và các thư viện expression đều có quy tắc phân tích riêng. Cần phân biệt dữ liệu với chương trình, giữ executable/template cố định, truyền tham số theo cấu trúc và giới hạn quyền thực thi.

Sau bài học này, bạn có thể:

- Nhận diện command injection khi input được ghép vào lệnh hoặc shell command.
- Dùng ProcessBuilder với executable và argument tách biệt.
- Hiểu vì sao tách argument vẫn cần validation theo ngữ nghĩa của chương trình đích.
- Tránh đưa input vào command interpreter như cmd.exe, PowerShell hoặc bash.
- Phân biệt template data binding với server-side template injection (SSTI).
- Dùng template cố định, output encoding theo context và sandbox phù hợp khi cho phép template do người dùng tạo.
- Kiểm thử các đường gọi process và render template bằng dữ liệu bất thường.

## 1. Hai loại injection có cùng một nguyên nhân

Command injection và template injection xảy ra ở hai hệ thống diễn giải khác nhau:

| Ranh giới | Dữ liệu bị diễn giải thành | Hậu quả có thể có |
| --- | --- | --- |
| OS process hoặc shell | Tên lệnh, option, argument hoặc cú pháp shell | Chạy chương trình ngoài ý muốn, đọc/ghi file, gọi mạng hoặc phá hoại dữ liệu |
| Template engine | Directive, expression, include hoặc cú pháp template | Đọc dữ liệu server, gọi method, truy cập object hoặc thực thi hành vi ngoài ý muốn |

Ví dụ, một endpoint nhận tên file để tạo bản xem trước. Nếu ứng dụng nối tên file vào chuỗi lệnh shell, input có thể thay đổi cấu trúc lệnh. Nếu ứng dụng nối nội dung người dùng vào template source rồi compile, input có thể trở thành expression của template engine.

Nguyên tắc chung là không để input điều khiển cú pháp của chương trình. Giữ chương trình hoặc template do ứng dụng quản lý; đưa dữ liệu vào qua API tham số hoặc model có cấu trúc; xác thực dữ liệu theo mục đích; và giới hạn quyền của thành phần thực thi.

## 2. Vì sao Runtime.exec với chuỗi lệnh nguy hiểm

Java cung cấp Runtime.exec và ProcessBuilder để khởi chạy tiến trình. Một lỗi phổ biến là ghép input vào một chuỗi:

~~~java
String command = "convert " + userFileName + " preview.png";
Runtime.getRuntime().exec(command);
~~~

Đoạn code này không an toàn vì input có thể làm thay đổi cách parser phân tách lệnh và argument. Cách phân tích chuỗi của Runtime.exec không giống hoàn toàn shell; hành vi còn phụ thuộc overload và nền tảng. Nhà phát triển thường nhầm rằng chuỗi này được xử lý giống câu lệnh trong terminal, hoặc ngược lại cho rằng không có shell nên mọi dạng injection đều biến mất.

Không nên dựa vào quy tắc tokenization ngầm của một chuỗi command. Hãy xác định executable và từng argument riêng biệt, sau đó kiểm tra từng giá trị theo contract của chương trình đích.

## 3. Ưu tiên ProcessBuilder với argument tách biệt

ProcessBuilder nhận một danh sách gồm executable và các argument. Mỗi phần tử trong danh sách là một argument riêng; Java không cần ghép toàn bộ thành một command string để phân tích.

Ví dụ:

~~~java
Path input = resolveAllowedUpload(uploadId);
Path output = createServerSideOutputPath(jobId);

ProcessBuilder builder = new ProcessBuilder(
    "/usr/bin/convert",
    input.toString(),
    "-resize",
    "1200x1200",
    output.toString()
);

builder.directory(new File("/var/empty"));
builder.redirectErrorStream(true);

Process process = builder.start();
~~~

Đây là ví dụ minh họa. Đường dẫn executable phải được cấu hình cố định theo môi trường triển khai, không nhận từ request. Đường dẫn input phải được lấy từ storage mapping do server quản lý, không dùng raw filename do client gửi. Output path nên được tạo từ ID hoặc tên ngẫu nhiên do server cấp và nằm trong thư mục được giới hạn.

Argument tách biệt ngăn shell metacharacter trong một argument bị shell diễn giải khi không có shell tham gia. Tuy nhiên, chương trình đích vẫn có thể hiểu argument đó như option, path, expression hoặc tên tài nguyên đặc biệt. Vì vậy, ProcessBuilder không thay thế validation theo ngữ nghĩa.

## 4. Tách argument không loại bỏ mọi argument injection

Giả sử chương trình nhận tên file bắt đầu bằng dấu gạch ngang. Một giá trị như vậy có thể bị chương trình đích hiểu là option thay vì tên file. Tương tự, một tham số có thể chứa wildcard, pattern, format string hoặc cú pháp đặc biệt mà chính chương trình xử lý.

Các biện pháp:

- Dùng API thư viện trực tiếp thay cho tiến trình ngoài nếu thư viện đáp ứng yêu cầu.
- Cố định executable và các option điều khiển trong code/cấu hình tin cậy.
- Chỉ đưa argument dữ liệu vào vị trí được chương trình đích quy định.
- Validate theo kiểu và miền giá trị; không chỉ loại bỏ một vài ký tự.
- Nếu chương trình hỗ trợ delimiter kết thúc option như --, dùng đúng vị trí theo tài liệu của chương trình.
- Không giả định mọi executable đều hỗ trợ -- hoặc xử lý path giống nhau.
- Dùng đường dẫn tuyệt đối đã được server tạo và xác minh thuộc thư mục cho phép.

Ví dụ, nếu cần chọn kích thước ảnh, nhận một enum như SMALL, MEDIUM hoặc LARGE rồi ánh xạ sang tham số cố định. Không nhận trực tiếp chuỗi tùy ý như tham số resize.

~~~java
String resizeArgument = switch (requestedSize) {
    case "SMALL" -> "320x320";
    case "MEDIUM" -> "800x800";
    case "LARGE" -> "1200x1200";
    default -> throw new IllegalArgumentException("Unsupported size");
};
~~~

Giá trị do người dùng chọn chỉ quyết định một lựa chọn trong tập được định nghĩa trước. Nó không trở thành cú pháp command.

## 5. Không gọi shell để chạy một command đã có cấu trúc

Một lỗi nghiêm trọng là gọi shell với chuỗi ghép từ input:

~~~java
new ProcessBuilder(
    "sh", "-c",
    "convert " + userInput + " preview.png"
).start();
~~~

Hoặc trên Windows:

~~~java
new ProcessBuilder(
    "cmd.exe", "/c",
    "tool " + userInput
).start();
~~~

Khi gọi shell, dữ liệu có thể bị diễn giải theo cú pháp command substitution, chaining, redirection, quoting, variable expansion hoặc các quy tắc riêng của shell. Escape chuỗi thủ công rất dễ sai do nhiều lớp parser và khác biệt giữa môi trường.

Nếu chỉ cần chạy một executable, gọi trực tiếp executable bằng ProcessBuilder và argument list. Không thêm sh -c, bash -c, cmd.exe /c hoặc PowerShell -Command chỉ để tạo thuận tiện cho việc nối chuỗi.

Nếu nghiệp vụ thực sự yêu cầu shell script, hãy dùng script tĩnh do ứng dụng quản lý, không tạo source script từ input. Truyền dữ liệu qua file hoặc input channel có định dạng rõ; giới hạn quyền và môi trường thực thi; kiểm tra dữ liệu trong script theo contract riêng.

## 6. Lấy file bằng server-side identifier, không dùng raw path

Với chức năng chuyển đổi hoặc đọc file, không nhận đường dẫn tùy ý rồi chuyển thẳng cho process. Hãy nhận một identifier, xác minh người dùng có quyền trên tài nguyên và tra đường dẫn thực tế từ storage do server quản lý.

~~~java
Path storageRoot = Paths.get("/srv/app/uploads").toRealPath();
Path candidate = storageRoot.resolve(uploadRecord.storageKey()).normalize();

if (!candidate.startsWith(storageRoot)) {
    throw new SecurityException("Path is outside upload storage");
}

Path realInput = candidate.toRealPath();
if (!realInput.startsWith(storageRoot) || !Files.isRegularFile(realInput)) {
    throw new SecurityException("Invalid input file");
}
~~~

Đoạn code là khung minh họa. Cần xét symlink, race condition giữa kiểm tra và mở file, quyền filesystem và cách storage tạo key. Khi có thể, dùng file handle hoặc API storage tránh kiểm tra một path rồi mở lại một path có thể bị thay đổi.

Không coi normalize() đơn lẻ là đủ. Cần canonicalize theo filesystem thực tế, xác minh quyền sở hữu tài nguyên và ngăn symlink hoặc mount point thoát khỏi thư mục cho phép.

## 7. Giới hạn quyền và tài nguyên của tiến trình con

Một lệnh được gọi an toàn về mặt argument vẫn có thể gây thiệt hại nếu tiến trình con chạy với quyền quá cao hoặc không có giới hạn.

Áp dụng:

- Chạy bằng service account riêng, quyền tối thiểu.
- Không chạy tiến trình xử lý file bằng tài khoản quản trị hoặc root nếu không cần.
- Giới hạn filesystem access vào thư mục input/output cần thiết.
- Hạn chế network egress nếu chương trình không cần kết nối mạng.
- Xóa hoặc giới hạn environment variables có secret.
- Dùng working directory cố định, không phải thư mục do người dùng chọn.
- Đặt timeout, CPU, memory, số process và kích thước output.
- Giới hạn số job đồng thời và hàng đợi.
- Thu hồi tiến trình con khi request/job bị hủy hoặc timeout.
- Kiểm soát stdout/stderr và không trả raw output cho client.

Không chỉ chờ process kết thúc vô hạn. Nếu process bị treo hoặc sinh output không giới hạn, ứng dụng có thể cạn thread, disk hoặc memory.

## 8. Quản lý stdout, stderr và exit code

Output của tiến trình ngoài cũng là dữ liệu không tin cậy. Chương trình có thể ghi path nội bộ, thông tin phiên bản, nội dung file, command line hoặc dữ liệu nhạy cảm ra stdout/stderr.

Khi tích hợp process:

1. Đọc stdout và stderr để tránh pipe buffer đầy khiến process bị treo.
2. Giới hạn số byte lưu lại; không giữ output vô hạn trong memory.
3. Ghi nhận exit code và thời gian chạy.
4. Chỉ coi kết quả thành công khi exit code và output thỏa contract.
5. Không đưa stderr thô cho người dùng cuối.
6. Redact token, path nhạy cảm và dữ liệu cá nhân trước khi log.
7. Không ghép output thành HTML hoặc command tiếp theo mà chưa kiểm tra.

Nếu dùng redirectErrorStream(true), stdout và stderr được gộp. Nếu cần phân loại lỗi, đọc hai stream riêng và quản lý chúng đồng thời. Chọn cách triển khai phù hợp với thư viện process runner của ứng dụng.

## 9. Template source injection là gì?

Template engine nhận template source, phân tích cú pháp và render kết quả dựa trên model. Một template an toàn thường do ứng dụng quản lý; dữ liệu người dùng chỉ được truyền như giá trị.

Rủi ro xuất hiện khi ứng dụng ghép input vào template source rồi parse/compile:

~~~java
String source = "Xin chào " + userSuppliedText;
Template template = configuration.getTemplateFromString(source);
String output = processTemplate(template, model);
~~~

Nếu userSuppliedText có cú pháp của template engine, engine có thể diễn giải nó như expression, directive hoặc lời gọi chức năng thay vì văn bản. Đây là server-side template injection (SSTI).

Không compile template từ request hoặc nội dung người dùng để hiển thị một chuỗi. Hãy dùng template cố định và truyền dữ liệu qua model:

~~~html
<p th:text="${displayName}">Tên hiển thị</p>
~~~

Trong ví dụ này, template là source do ứng dụng quản lý; displayName là data và được escape trong HTML text context. Không thay bằng cách nối displayName vào source trước khi parse.

## 10. Phân biệt template data binding với template source

| Thiết kế | Điều được kiểm soát bởi người dùng | Đánh giá |
| --- | --- | --- |
| Template cố định, model chứa giá trị | Giá trị dữ liệu | Mẫu phù hợp cho hầu hết ứng dụng |
| Người dùng chọn một template ID trong allowlist | Lựa chọn giữa các template đã duyệt | Có thể chấp nhận nếu authorization và mapping cố định |
| Người dùng chỉnh nội dung rich text rồi render qua sanitizer | Một tập con HTML được cho phép | Cần sanitizer allowlist và kiểm tra URL |
| Người dùng gửi template source được compile trên server | Cú pháp và expression template | Rủi ro SSTI cao; cần tránh hoặc sandbox chuyên biệt |
| Người dùng cung cấp expression được evaluate bằng engine | Logic được thực thi trong runtime | Không an toàn nếu engine có quyền truy cập object, method hoặc service |

Đừng nhầm việc cho người dùng tùy chỉnh nội dung hiển thị với việc cho phép họ viết chương trình template. Nếu sản phẩm cần template tùy chỉnh, hãy xác định rõ chức năng và quyền mà template được phép sử dụng.

## 11. Chọn template theo ID cố định

Nếu người dùng được chọn mẫu email hoặc tài liệu, nhận một ID rồi ánh xạ sang template do ứng dụng quản lý:

~~~java
Map<String, String> templates = Map.of(
    "WELCOME", "mail/welcome",
    "RECEIPT", "mail/receipt",
    "NOTICE", "mail/notice"
);

String templateName = templates.get(requestedTemplateId);
if (templateName == null) {
    throw new IllegalArgumentException("Unsupported template");
}

Context context = new Context();
context.setVariable("displayName", validatedDisplayName);
context.setVariable("orderNumber", validatedOrderNumber);

String rendered = templateEngine.process(templateName, context);
~~~

Template name đến từ mapping cố định. Không dùng request parameter làm đường dẫn template, tên file, tên class hoặc expression. Mỗi template vẫn cần output encoding phù hợp cho HTML, email, URL hoặc tài liệu đích.

Dữ liệu đưa vào model cần được giới hạn theo kiểu và nghiệp vụ. Template không nên nhận toàn bộ request object, entity chứa quan hệ nhạy cảm hoặc service container.

## 12. Khi thật sự cần template do người dùng tạo

Một số hệ thống cho phép khách hàng tạo mẫu email, báo cáo hoặc thông báo. Đây là chức năng có rủi ro cao hơn template data binding thông thường.

Trước khi triển khai, xác định:

- Template có được phép chứa điều kiện và vòng lặp không?
- Có được truy cập property của object nào?
- Có được gọi method hoặc function không?
- Có được include template khác hoặc đọc file không?
- Có được gọi network, database hoặc service không?
- Có thể truy cập secret, session, environment hoặc object nội bộ không?
- Output sẽ được render trong HTML, text, email hay context khác?

Nếu phải hỗ trợ, dùng engine có sandbox được thiết kế cho template không tin cậy. Chỉ expose một model dữ liệu đơn giản, immutable và đã chọn field. Tắt reflection, arbitrary method invocation, class resolution, include từ path tùy ý và truy cập filesystem/network nếu engine cho phép cấu hình.

Đặt giới hạn số vòng lặp, độ sâu, thời gian render, kích thước output và số lượng template. Render trong process hoặc worker có quyền tối thiểu, không chứa secret và có thể bị dừng khi vượt budget. Template cần được lưu với owner, version và review/audit theo mức rủi ro.

Không tự tạo sandbox bằng cách xóa một vài từ khóa khỏi template source. Parser và expression language có thể có nhiều cú pháp, alias hoặc cách truy cập object khác nhau. Cần dùng cơ chế sandbox được thư viện hỗ trợ và kiểm thử bằng negative cases.

## 13. Output encoding vẫn cần thiết sau khi render template

Template engine không làm mọi context tự động an toàn. Cần biết dữ liệu được đặt vào đâu:

| Output context | Cách xử lý |
| --- | --- |
| HTML text | Auto-escaping hoặc textContent |
| HTML attribute | Attribute escaping; URL validation riêng nếu là href/src/action |
| JavaScript | Tránh nhúng; nếu cần, dùng serializer/JavaScript inlining an toàn |
| URL | Parse URL, allowlist scheme/host và encode từng component |
| CSS | Dùng class hoặc enum; tránh nối CSS source |
| JSON | JSON serializer chuẩn, Content-Type đúng; không nối chuỗi JSON thủ công |
| Plain text/email | Dùng output format phù hợp; không giả định HTML escaping bảo vệ mọi format |

Với Thymeleaf, dùng th:text cho văn bản và chỉ dùng th:utext với HTML đã sanitize. Với FreeMarker hoặc engine khác, kiểm tra auto-escaping theo template mode và cách tắt escaping. Không dùng raw/unescaped directive cho dữ liệu không tin cậy.

CSP có thể giảm tác động của một số XSS trong browser, nhưng không sửa lỗi SSTI ở server, không ngăn command injection và không thay output encoding. Kiểm soát phải đặt tại đúng interpreter và sink.

## 14. Ví dụ kết hợp: tạo bản xem trước an toàn

Giả sử ứng dụng cần tạo thumbnail cho một file upload:

~~~text
Client gửi upload ID
        |
        v
Authentication và authorization
        |
        v
Tra storage key do server quản lý
        |
        v
Kiểm tra file type, size và storage boundary
        |
        v
Tạo output path do server cấp
        |
        v
ProcessBuilder với executable cố định và argument list
        |
        v
Timeout, giới hạn tài nguyên và kiểm tra exit code
        |
        v
Lưu kết quả trong storage riêng
        |
        v
Render link bằng template cố định và output encoding
~~~

Ở mỗi bước, dữ liệu có vai trò riêng. Upload ID chỉ xác định tài nguyên sau khi kiểm tra quyền; nó không phải path. Process argument chỉ là giá trị theo contract của chương trình; nó không được phép trở thành option tùy ý. Template name là mapping cố định; dữ liệu hiển thị đi qua output encoding.

## 15. Kiểm thử command execution và template rendering

Kiểm thử cần bao phủ cả dữ liệu bình thường, dữ liệu biên và dữ liệu cố gắng thay đổi cú pháp.

| Nhóm | Trường hợp | Kết quả mong đợi |
| --- | --- | --- |
| Executable | Request cố chọn executable khác | Không thể thay executable cấu hình |
| Argument boundary | Input có dấu cách, dấu nháy hoặc ký tự shell | Vẫn là một argument dữ liệu; không tạo command mới |
| Option injection | Filename bắt đầu bằng dấu gạch ngang | Được xử lý theo contract; không trở thành option ngoài ý muốn |
| Path traversal | Upload ID/path không hợp lệ | Không truy cập file ngoài storage root |
| Symlink | File link trỏ ra ngoài thư mục | Bị từ chối hoặc xử lý bằng cơ chế storage an toàn |
| Shell invocation | Input được gửi qua sh -c/cmd /c | Code review/test phát hiện và loại bỏ đường gọi shell động |
| Process timeout | Chương trình bị treo | Process bị dừng trong thời hạn |
| Resource limit | Output hoặc file kết quả quá lớn | Bị giới hạn; không làm cạn disk/memory |
| Process output | stderr chứa path hoặc secret | Không trả raw cho client; log được redact |
| Template source | Input chứa cú pháp template | Được hiển thị như data hoặc bị từ chối; không được compile thành source |
| Template selection | Template ID không thuộc allowlist | Bị từ chối |
| Expression access | Template cố truy cập method/object không được phép | Sandbox chặn |
| Render budget | Template lặp sâu hoặc tạo output lớn | Dừng theo resource budget |
| Output context | Giá trị chứa ký tự HTML/URL/JS đặc biệt | Được xử lý theo đúng context |
| Authorization | Người dùng gửi ID của file người khác | Không thể xử lý file ngoài quyền |

Test nên chạy trong môi trường cô lập với executable giả hoặc fixture an toàn khi có thể. Không dùng test payload có tác động phá hoại trên máy hoặc dữ liệu production. Kiểm tra cả command line thực tế, process exit status, filesystem side effect và DOM/response được tạo.

## 16. Danh sách rà soát khi review code Java

- Có ghép request input vào Runtime.exec hoặc command string không?
- Có dùng ProcessBuilder với executable và argument tách biệt không?
- Có gọi shell interpreter hoặc PowerShell với chuỗi động không?
- Executable và option điều khiển có cố định từ code/cấu hình tin cậy không?
- Argument có được validate theo ngữ nghĩa của chương trình đích không?
- Filename/path có được tra từ storage key do server quản lý và kiểm tra boundary không?
- Process có chạy bằng quyền tối thiểu, working directory cố định và environment sạch không?
- Có timeout, CPU/memory/output limit và cleanup process không?
- stdout/stderr có được đọc, giới hạn, redact và xử lý an toàn không?
- Có ghép input vào template source hoặc expression rồi compile/evaluate không?
- Template có cố định và nhận model dữ liệu tối thiểu không?
- Template selection có dùng ID allowlist thay vì path tùy ý không?
- Nếu cho template do người dùng tạo, sandbox có giới hạn object, method, file, network và resource không?
- Output có được encode theo HTML, attribute, JavaScript, URL, CSS hoặc JSON context không?

Không đưa input vào Runtime.exec hoặc template source là nguyên tắc giữ dữ liệu tách khỏi cú pháp thực thi. Với process, dùng executable cố định, argument list, validation theo contract và quyền tối thiểu. Với template, dùng source do ứng dụng quản lý, truyền dữ liệu qua model và encode tại output sink; chỉ hỗ trợ template do người dùng tạo khi có sandbox chuyên biệt và giới hạn rõ ràng.

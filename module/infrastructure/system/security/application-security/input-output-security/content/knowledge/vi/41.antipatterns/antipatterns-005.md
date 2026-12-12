# Nối chuỗi SQL, shell command hoặc template source

## Mục tiêu

Nối chuỗi dữ liệu không tin cậy vào SQL, lệnh shell hoặc mã nguồn template là một anti-pattern vì ứng dụng trộn lẫn **dữ liệu** với **cú pháp được bộ diễn giải thực thi**. Khi input có thể thay đổi cấu trúc câu lệnh, query hoặc template, ứng dụng có thể thực hiện thao tác ngoài ý định: SQL injection, command injection, argument/option injection hoặc server-side template injection (SSTI).

Điểm chung của các lỗi này là ranh giới giữa code và data bị phá vỡ. Một chuỗi có vẻ vô hại trong giao diện có thể được parser hiểu thành toán tử SQL, token shell, tên option hoặc biểu thức template. Việc lọc một vài ký tự, escape thủ công hay kiểm tra bằng regex thường không đủ vì mỗi ngôn ngữ có grammar, quy tắc quoting, encoding và cách phân tích riêng.

Cách thiết kế an toàn là giữ câu lệnh hoặc template ở dạng cố định, truyền dữ liệu qua cơ chế binding/parameter chuyên dụng, dùng API tạo process với executable và argument tách biệt, và render template bằng biến dữ liệu đã được xử lý đúng context. Khi một phần cấu trúc bắt buộc phải thay đổi động, ví dụ tên cột, sort direction hoặc subcommand, hãy chọn từ allowlist do ứng dụng kiểm soát. Không coi parameterization là thay thế cho authorization, validation hoặc giới hạn quyền.

Sau bài học, người học có thể:

1. Giải thích vì sao nối chuỗi dữ liệu vào SQL, shell command hoặc template source tạo ra injection.
2. Phân biệt SQL parameter binding với việc tự nối hoặc escape chuỗi.
3. Dùng parameterized query và allowlist cho identifier hoặc cấu trúc SQL động.
4. Gọi tiến trình bằng executable và argument riêng, không ghép command string.
5. Nhận diện argument injection, option injection, path và environment risks ngay cả khi không dùng shell.
6. Tách template source cố định khỏi dữ liệu render và kiểm soát tính năng user-authored template.
7. Xác định khi nào cần output encoding, sanitization, validation hoặc canonicalization.
8. Review call site, viết regression test và giới hạn quyền của database, process và template engine.

## 1. Vì sao nối chuỗi làm mất ranh giới code và data?

### 1.1. Parser phân tích cú pháp, không biết ý định của ứng dụng

SQL engine, shell và template engine đều có parser riêng. Khi ứng dụng tạo một chuỗi hoàn chỉnh rồi chuyển chuỗi đó cho parser, parser phân biệt cú pháp và dữ liệu theo grammar của ngôn ngữ, không theo ý định của lập trình viên.

Ví dụ khái quát:

~~~text
Static program structure + untrusted value
                 |
                 v
          String concatenation
                 |
                 v
       Parser receives one source string
                 |
                 v
     Data may change the parsed structure
~~~

Nếu giá trị được truyền qua parameter binding hoặc data API đúng nghĩa, parser nhận cấu trúc đã xác định và dữ liệu ở kênh riêng. Dữ liệu không được diễn giải lại thành cú pháp của câu lệnh.

### 1.2. Ba bề mặt có grammar khác nhau

| Bề mặt | Cú pháp cần bảo vệ | Kênh dữ liệu phù hợp |
|---|---|---|
| SQL | Keyword, operator, expression, identifier, clause | Bound parameters; allowlist identifier |
| Shell/process | Command token, option, argument, redirection, pipeline | Executable cố định và argument array; không gọi shell khi không cần |
| Template source | Directive, expression, helper, include, evaluation | Template cố định và context data; DSL giới hạn nếu user author template |

Một kỹ thuật không thể dùng chung cho cả ba. SQL parameter không bảo vệ shell. Shell argument array không tự động ngăn một chương trình con hiểu một giá trị là option. HTML encoding không làm template source an toàn.

### 1.3. Validation và escaping không sửa được thiết kế sai

Các cách làm thường gặp nhưng không đủ:

- Xóa dấu nháy hoặc dấu chấm phẩy bằng regex.
- Chỉ chặn một số từ khóa như SELECT, UNION hoặc DROP.
- Escape thủ công theo một ví dụ rồi tái sử dụng cho nhiều context.
- Dùng shell quoting nhưng vẫn ghép command string.
- Kiểm tra chuỗi template chỉ chứa một số ký tự rồi compile như source.
- Dùng một hàm sanitize chung cho SQL, shell và HTML.

Parser có thể có cú pháp khác, encoding khác hoặc cách diễn giải khác với bộ lọc. Một input cũng có thể được decode hoặc normalize sau khi kiểm tra. Ưu tiên cơ chế tách code/data ở API; validation là lớp bổ sung theo schema và nghiệp vụ.

## 2. SQL: không nối input vào câu query

### 2.1. Anti-pattern: nối giá trị vào SQL source

Ví dụ minh họa mẫu không an toàn:

~~~javascript
const sql =
  "SELECT id, email FROM users WHERE email = '" +
  emailFromRequest +
  "'";

const rows = await db.query(sql);
~~~

emailFromRequest trở thành một phần của SQL source. Nếu giá trị làm thay đổi cách parser hiểu chuỗi, biểu thức hoặc phần còn lại của câu lệnh, query có thể thực hiện logic khác với ý định ban đầu.

Không giải quyết bằng cách xóa dấu nháy hoặc chặn một danh sách từ khóa. Cách đúng là để driver gửi giá trị qua parameter binding.

### 2.2. Dùng parameterized query

Ví dụ với API placeholder:

~~~javascript
const sql = "SELECT id, email FROM users WHERE email = ?";
const rows = await db.query(sql, [emailFromRequest]);
~~~

Hoặc API dùng named parameter:

~~~javascript
const sql = "SELECT id, email FROM users WHERE email = :email";
const rows = await db.query(sql, { email: emailFromRequest });
~~~

Ví dụ Python:

~~~python
cursor.execute(
    "SELECT id, email FROM users WHERE email = %s",
    (email_from_request,)
)
~~~

Ví dụ .NET:

~~~csharp
using var command = new SqlCommand(
    "SELECT id, email FROM users WHERE email = @email",
    connection
);
command.Parameters.Add("@email", SqlDbType.NVarChar, 320).Value = email;
~~~

Cú pháp placeholder phụ thuộc driver/database. Luôn dùng API parameter binding chính thức; không tự thay placeholder bằng string formatting. Kiểm tra tài liệu để xác nhận tham số được bind như value chứ không chỉ được nội suy vào query text.

### 2.3. Parameter binding bảo vệ giá trị, không thay schema validation

Parameter binding ngăn value được parse như SQL syntax, nhưng không đảm bảo dữ liệu hợp lệ về nghiệp vụ. Ứng dụng vẫn cần:

- Kiểm tra kiểu dữ liệu, độ dài và miền giá trị.
- Xác minh user có quyền đọc hoặc sửa record.
- Dùng transaction và constraint phù hợp.
- Giới hạn số dòng trả về và thời gian query.
- Không trả lỗi database thô cho client.
- Không ghi parameter nhạy cảm vào log.

Ví dụ, một account ID có thể được bind an toàn nhưng user vẫn không được phép truy cập account đó. Authorization phải kiểm tra độc lập.

### 2.4. Identifier không phải value parameter

Một số driver chỉ cho bind giá trị, không cho bind tên bảng, tên cột, keyword hoặc direction. Đây là điểm thường khiến lập trình viên quay lại nối chuỗi.

Không làm:

~~~javascript
const sql =
  "SELECT id, name FROM products ORDER BY " +
  request.query.sort;
~~~

Thay vào đó, map lựa chọn bên ngoài sang identifier cố định do ứng dụng kiểm soát:

~~~javascript
const sortColumns = {
  name: "name",
  created: "created_at",
  price: "price"
};

const sortColumn = sortColumns[request.query.sort] ?? "created_at";
const direction = request.query.direction === "asc" ? "ASC" : "DESC";

const sql =
  "SELECT id, name, price FROM products ORDER BY " +
  sortColumn + " " + direction;

const rows = await db.query(sql);
~~~

Trong ví dụ, identifier và direction chỉ có thể nhận giá trị từ các nhánh cố định. Nếu dùng tên bảng hoặc schema động, cũng phải map từ allowlist tương ứng. Không đưa raw input vào identifier.

Một số database có API quote identifier. Quoting giúp giữ identifier đúng cú pháp nhưng không tự tạo allowlist nghiệp vụ; vẫn phải xác định identifier nào user được phép chọn.

### 2.5. Dynamic query builder vẫn cần review

ORM hoặc query builder thường hỗ trợ parameterization, nhưng không có nghĩa mọi API đều an toàn. Kiểm tra:

- Raw SQL, literal, fragment hoặc expression API.
- API nhận column/table name.
- Order/group/join expression.
- Stored procedure tạo dynamic SQL bên trong.
- Filter object do client gửi.
- Tính năng search cho phép biểu thức hoặc operator.
- Query logging và error reporting.

Không đưa nguyên object filter từ client vào ORM nếu nó có thể quyết định field, operator, relation hoặc expression ngoài allowlist. Tạo schema server-side và map field/operator hợp lệ.

### 2.6. Stored procedure không tự động miễn SQL injection

Stored procedure có thể an toàn nếu dùng parameter binding bên trong. Nếu procedure nối tham số vào dynamic SQL rồi execute, rủi ro vẫn còn.

Review source của procedure và các helper database:

- Có dùng parameterized dynamic SQL không?
- Identifier động được allowlist và quote đúng không?
- Quyền thực thi có tối thiểu không?
- Procedure có thể truy cập bảng hoặc schema ngoài nhu cầu không?
- Error và result có làm lộ dữ liệu không?

### 2.7. Kiểm thử SQL injection an toàn

Dùng database test với dữ liệu fixture. Kiểm tra:

- Giá trị có dấu nháy, Unicode và ký tự phân cách vẫn được xử lý như một value.
- Query structure không thay đổi theo input.
- Filter, sort và pagination chỉ nhận field/operator được phép.
- Identifier ngoài allowlist bị từ chối hoặc map về default.
- Không thể truy cập record của user/tenant khác chỉ bằng thay ID.
- Error response không chứa SQL source, schema hoặc credential.
- Regression test xác nhận kết quả đúng và không có side effect ngoài dự kiến.

Không cần chạy destructive statement để chứng minh lỗ hổng. Dùng fixture và kiểm tra query/result trong môi trường kiểm thử.

## 3. Shell command: không ghép command string

### 3.1. Anti-pattern: truyền chuỗi cho shell

Ví dụ không an toàn:

~~~javascript
const command =
  "convert " + uploadedFilePath + " -resize " + requestedSize + " output.png";

exec(command);
~~~

Nếu API exec chuyển chuỗi qua shell, các ký tự có ý nghĩa với shell có thể thay đổi tokenization, redirection, pipeline hoặc command được gọi. Rủi ro còn phụ thuộc shell, OS, quoting và encoding.

Không sửa bằng cách xóa dấu chấm phẩy hoặc ký tự pipe. Shell grammar phức tạp và khác nhau giữa POSIX shell, CMD, PowerShell và batch file.

### 3.2. Dùng API tạo process với executable và argument tách biệt

Ví dụ Node.js:

~~~javascript
import { execFile } from "node:child_process";

execFile(
  "/usr/bin/convert",
  [inputPath, "-resize", validatedSize, outputPath],
  {
    shell: false,
    timeout: 5000,
    windowsHide: true
  },
  (error, stdout, stderr) => {
    if (error) {
      handleProcessFailure(error);
      return;
    }
    handleSuccess(stdout);
  }
);
~~~

Ví dụ Python:

~~~python
import subprocess

result = subprocess.run(
    ["/usr/bin/convert", input_path, "-resize", validated_size, output_path],
    shell=False,
    check=True,
    capture_output=True,
    text=True,
    timeout=5
)
~~~

Ví dụ .NET:

~~~csharp
var start = new ProcessStartInfo
{
    FileName = "/usr/bin/convert",
    UseShellExecute = false,
    RedirectStandardOutput = true,
    RedirectStandardError = true
};

start.ArgumentList.Add(inputPath);
start.ArgumentList.Add("-resize");
start.ArgumentList.Add(validatedSize);
start.ArgumentList.Add(outputPath);

using var process = Process.Start(start);
~~~

Các ví dụ cần điều chỉnh executable path, option và API theo hệ điều hành, thư viện và sản phẩm. Điểm quan trọng là executable cố định, arguments truyền thành các phần tử riêng và không bật shell.

### 3.3. Argument array ngăn shell parsing nhưng không loại bỏ mọi injection

Khi không gọi shell, metacharacter như dấu chấm phẩy hoặc pipe thường được truyền như dữ liệu trong một argument. Tuy vậy, chương trình đích vẫn có parser và grammar riêng. Một giá trị có thể bị hiểu thành:

- Option hoặc flag.
- Tên file đặc biệt.
- Subcommand.
- Expression hoặc filter language.
- URL hoặc resource reference.
- Pattern của công cụ.
- Script hoặc template riêng của ứng dụng con.

Đây thường được gọi là argument injection hoặc option injection. Không kết luận an toàn chỉ vì shell false hoặc shell=False.

### 3.4. Chặn option injection

Nếu input là tên file và bắt đầu bằng dấu gạch, một chương trình có thể diễn giải nó thành option. Biện pháp:

- Dùng path tuyệt đối do server tạo hoặc path đã xác minh.
- Đặt input sau dấu kết thúc option nếu chương trình hỗ trợ.
- Xác minh tài liệu của chương trình về cách xử lý dấu kết thúc option.
- Không cho user chọn executable hoặc option tùy ý.
- Map mode/format/operation sang enum cố định.
- Dùng API thư viện thay process khi có thể.

Dấu kết thúc option không phải quy tắc phổ quát và có công cụ không hỗ trợ. Cần xác nhận semantics của từng executable. Nếu không hỗ trợ, dùng thư mục làm việc và tên file do server tạo, cùng allowlist định dạng.

### 3.5. Kiểm soát executable và option

Không lấy command name từ request. Dùng mapping cố định:

~~~javascript
const operations = {
  thumbnail: {
    executable: "/usr/bin/convert",
    fixedArgs: ["-strip"]
  },
  metadata: {
    executable: "/usr/bin/exiftool",
    fixedArgs: ["-json"]
  }
};

const operation = operations[request.body.operation];
if (!operation) {
  throw new Error("Unsupported operation");
}
~~~

Sau đó xây argument list từ fixedArgs và giá trị đã xác thực. Không để user cung cấp một chuỗi option hoàn chỉnh hoặc danh sách argument không giới hạn.

Với executable có plugin, delegate, config file hoặc environment variable điều khiển behavior, review cả những cơ chế đó. Một executable cố định vẫn có thể nạp plugin hoặc config không tin cậy nếu môi trường chạy không được kiểm soát.

### 3.6. Kiểm soát path và filesystem

Path input cần được xử lý như dữ liệu không tin cậy. Kiểm tra:

- Path traversal và absolute path.
- Separator khác nhau giữa Windows và POSIX.
- Drive letter, UNC path và device path trên Windows.
- Symlink hoặc junction.
- Race condition giữa kiểm tra và mở file.
- File thay đổi sau khi validate.
- Quyền đọc/ghi ngoài thư mục làm việc.
- Tên file trùng hoặc collision.
- Path do process con tạo ra.

Ưu tiên object ID do server ánh xạ sang file trong thư mục riêng. Nếu cần canonicalize path, resolve theo filesystem và kiểm tra nó vẫn nằm trong root cho phép; không chỉ so sánh chuỗi prefix. Với threat model có symlink/race, dùng API mở file an toàn và handle-based access nếu platform hỗ trợ.

### 3.7. Kiểm soát môi trường và process lifecycle

Process con chạy với quyền của ứng dụng nếu không giới hạn. Review:

- Executable path tuyệt đối, không phụ thuộc PATH do client điều khiển.
- Environment tối thiểu, loại bỏ secret không cần thiết.
- Working directory riêng và quyền tối thiểu.
- User/service account ít quyền.
- Timeout và cancellation.
- CPU, memory, file size và output limit.
- Process tree termination khi timeout.
- Giới hạn số process đồng thời.
- stdout/stderr có giới hạn và redaction.
- Không log raw command arguments chứa secret.
- Không cho process truy cập network hoặc filesystem ngoài nhu cầu nếu có thể sandbox.

Không chỉ đặt timeout cho process cha nếu process con có thể tiếp tục chạy. Kiểm tra cách runtime kết thúc process tree trên OS mục tiêu.

### 3.8. Khi nào nên tránh shell hoàn toàn?

Ưu tiên API thư viện hoặc runtime API khi chức năng có thể thực hiện trực tiếp:

- Dùng image library thay command convert.
- Dùng filesystem API thay copy/move/delete command.
- Dùng database driver thay command line client.
- Dùng HTTP client thay curl/wget.
- Dùng archive API với extraction policy thay lệnh unzip chung.
- Dùng crypto library thay command openssl qua shell nếu không cần process riêng.

Thư viện vẫn cần được review parser, resource limit và dependency; nhưng tránh shell giảm một lớp grammar và quoting phức tạp.

## 4. Template source: không compile dữ liệu người dùng như code

### 4.1. Phân biệt template và dữ liệu render

Template engine thường có cú pháp expression, directive, helper, include và logic. Template source là code theo grammar của engine; template data là giá trị được đưa vào các placeholder.

Mẫu an toàn:

~~~javascript
const template = "<p>Hello, {{ displayName }}</p>";
const html = render(template, {
  displayName: untrustedDisplayName
});
~~~

Template source cố định, còn displayName là dữ liệu. Engine cần auto-escape theo HTML context và không được đánh dấu displayName là trusted HTML.

Mẫu nguy hiểm:

~~~javascript
const templateSource =
  "<p>Hello, " + untrustedDisplayName + "</p>";

const html = compile(templateSource)({});
~~~

Ở đây input được ghép vào template source trước khi compile. Nếu engine có expression hoặc directive syntax, dữ liệu có thể trở thành cấu trúc template.

### 4.2. Server-side template injection (SSTI)

SSTI xảy ra khi dữ liệu không tin cậy được diễn giải như template source. Tác động phụ thuộc engine, cấu hình, helper được expose và quyền process. Một số engine chỉ cho phép biểu thức đơn giản; engine khác có thể truy cập object, helper hoặc chức năng rộng hơn.

Không thử đánh giá payload có thể đọc file, environment, secret hoặc thực thi lệnh trên hệ thống thật. Trong môi trường test, dùng marker vô hại để xác định dữ liệu có bị compile/evaluate như source không.

### 4.3. Dùng template cố định và context data

Thiết kế:

- Template source nằm trong code/repository hoặc template registry được kiểm soát.
- User input chỉ được truyền như biến dữ liệu.
- Auto-escaping bật theo mặc định.
- Không dùng raw/safe HTML helper cho dữ liệu không tin cậy.
- Không cho dữ liệu quyết định template path, include name hoặc helper.
- Không compile lại template cho mỗi request từ nội dung người dùng.
- Không tắt escaping để sửa lỗi hiển thị mà không review context.

Ví dụ:

~~~javascript
const template = loadApprovedTemplate("welcome-email");
const html = render(template, {
  recipientName: validatedName,
  message: untrustedMessage
});
~~~

loadApprovedTemplate chỉ tra cứu template đã được quản trị. Không dùng tên template trực tiếp từ request để đọc file tùy ý.

### 4.4. Nếu sản phẩm cần user-authored template

Một số sản phẩm cho phép tenant tạo email template, report hoặc document template. Khi đó, không nên compile nội dung như một template engine tổng quát với quyền của ứng dụng.

Thiết kế một ngôn ngữ template giới hạn:

- Chỉ cho phép placeholder được định nghĩa.
- Không cho gọi function tùy ý.
- Không cho truy cập object graph hoặc property không được duyệt.
- Không cho include file hoặc import module tùy ý.
- Không cho truy cập filesystem, network, environment hoặc process.
- Giới hạn số placeholder, độ sâu và thời gian render.
- Escape output theo context cuối cùng.
- Tách quyền author, review và publish.
- Version hóa template và lưu audit trail.
- Render trong sandbox hoặc service riêng với quyền tối thiểu khi cần.

Nếu user-authored template cần logic, dùng DSL có grammar nhỏ và evaluator giới hạn thay vì bật toàn bộ ngôn ngữ lập trình.

### 4.5. Template escaping không phải policy HTML đầy đủ

Auto-escaping thường bảo vệ một số HTML contexts như text và attribute, nhưng không tự giải quyết:

- JavaScript string hoặc inline script.
- CSS block/style.
- URL scheme và destination.
- Raw HTML helper.
- HTML fragment được sanitizer xử lý không đúng.
- Template output được đưa vào context khác sau render.

Review output context của từng placeholder. Nếu cần rich HTML, dùng sanitizer chuyên dụng với allowlist. Nếu chỉ cần text, để template engine escape và không đánh dấu giá trị là safe.

### 4.6. Kiểm soát template path và include

Template name, path và include target cũng là input cấu trúc. Không nối tên template từ request vào filesystem path hoặc include directive.

Dùng mapping cố định:

~~~javascript
const templates = {
  receipt: "receipt-v2",
  welcome: "welcome-v3",
  summary: "summary-v1"
};

const selected = templates[request.body.templateType];
if (!selected) {
  throw new Error("Unsupported template");
}
~~~

Nếu có template inheritance hoặc include, các reference phải thuộc registry đã duyệt. Không cho template user-authored include template nội bộ chứa secret hoặc helper có quyền cao.

## 5. Phân biệt injection với các kiểm soát dữ liệu khác

| Kiểm soát | Vai trò | Không thay thế |
|---|---|---|
| Validation | Kiểm tra kiểu, miền giá trị và nghiệp vụ | Parameter binding hoặc safe API |
| Canonicalization | Chuẩn hóa representation trước khi so sánh policy | Authorization hoặc context encoding |
| Parameter binding | Giữ SQL value tách khỏi SQL syntax | Allowlist identifier và authorization |
| Argument array | Giữ argument tách khỏi shell tokenization | Option allowlist, path policy và process sandbox |
| Output encoding | Biểu diễn data an toàn trong output context | SQL binding hoặc shell safety |
| Sanitization | Chỉ cho phép cấu trúc rich content theo policy | Encoder cho mọi context hoặc parser hardening |
| Parser hardening | Giới hạn cách input được parse và tài nguyên dùng | Validation nghiệp vụ hoặc authorization |

Không có một bước sanitize duy nhất có thể làm cho dữ liệu an toàn trong mọi sink. Hãy xác định parser hoặc interpreter cuối cùng rồi chọn cơ chế tương ứng.

## 6. Anti-pattern và cách thay thế

### 6.1. SQL

| Anti-pattern | Thay thế |
|---|---|
| Nối request value vào query | Parameterized query |
| Format string để tạo SQL | Driver binding API |
| Dùng input làm column/table name | Map từ allowlist |
| Nối sort direction từ client | Enum ASC/DESC |
| Đưa filter object tùy ý vào ORM | Schema và operator allowlist |
| Dùng stored procedure nhưng nối dynamic SQL | Parameter binding bên trong procedure |

### 6.2. Shell/process

| Anti-pattern | Thay thế |
|---|---|
| exec với chuỗi nối input | Process API với executable và argv riêng |
| Bật shell cho tiện quoting | shell false hoặc API tương đương |
| Nhận command name từ request | Executable registry cố định |
| Nhận raw option string | Option enum và argument builder |
| Nhận path tuyệt đối tùy ý | Server-generated object ID/path |
| Chỉ xóa metacharacter | Không dùng shell; validate argument theo tool |
| Chỉ đặt timeout process cha | Quản lý process tree và quota |

### 6.3. Template

| Anti-pattern | Thay thế |
|---|---|
| Nối user input vào template source | Template cố định và data binding |
| Compile nội dung người dùng như source | DSL giới hạn hoặc placeholder-only |
| Tắt auto-escape | Bật auto-escape và review context |
| Dùng raw HTML helper cho input | Text binding hoặc sanitizer allowlist |
| Nối template path từ request | Template registry |
| Cho template truy cập helper/file/network tùy ý | Capability allowlist và sandbox |

## 7. Review code và tìm call site

### 7.1. Tìm SQL construction

Review các pattern:

- String concatenation hoặc interpolation trong query.
- Raw query/literal APIs của ORM.
- Dynamic table, column, order, group và filter.
- Stored procedure có dynamic SQL.
- Search/filter endpoint nhận field hoặc operator từ client.
- Error/log path ghi SQL và parameter.

Không chỉ tìm từ khóa SELECT. Query có thể được tạo trong repository, helper, query builder hoặc abstraction khác.

### 7.2. Tìm process invocation

Review:

- exec, shell, command runner hoặc API tương tự.
- ProcessStartInfo, subprocess, child_process và wrapper nội bộ.
- shell=true hoặc UseShellExecute.
- Executable name và arguments từ input.
- PATH, cwd và environment.
- Temp file, archive extraction và output path.
- stdout/stderr, timeout và process tree.
- Batch file, PowerShell script và platform-specific invocation.

Đánh giá cả lệnh được gọi gián tiếp qua wrapper hoặc plugin.

### 7.3. Tìm template compilation và raw rendering

Review:

- Compile/render API nhận source string.
- Template được tải từ database hoặc upload.
- User-controlled template name/path/include.
- Raw HTML hoặc safe/trusted wrapper.
- Auto-escape bị tắt.
- Dynamic helper hoặc expression evaluation.
- Client-side template compiler.
- Email/PDF/report rendering.
- Error template và preview route.

Một template được compile lúc startup vẫn có thể không an toàn nếu source đến từ database mà user có quyền sửa.

### 7.4. Review toàn bộ data flow

Với mỗi finding tiềm năng, ghi:

1. Source do ai kiểm soát.
2. Validation/canonicalization đã áp dụng.
3. Nơi tạo query, command hoặc template source.
4. Parser/interpreter thực sự nhận dữ liệu.
5. Quyền mà parser/process đang có.
6. Output hoặc side effect có thể xảy ra.
7. Cách sửa và test chứng minh code/data được tách.

Không kết luận từ một dòng nối chuỗi nếu giá trị đã được constant hoặc API có contract khác. Ngược lại, không bỏ qua nguy cơ vì tên biến có chữ safe hoặc sanitized.

## 8. Kiểm thử an toàn và regression

### 8.1. Test SQL

Dùng database test với fixture và quyền tối thiểu:

- Input chứa quote và ký tự phân cách được lưu/tìm kiếm như dữ liệu.
- Query result chỉ gồm record phù hợp điều kiện.
- Filter/sort chỉ nhận key trong allowlist.
- Tham số sai kiểu hoặc quá dài bị từ chối.
- Không có query structure thay đổi theo input.
- Không truy cập tenant hoặc record ngoài quyền.
- Không log raw password, token hoặc parameter nhạy cảm.

### 8.2. Test process invocation

Trong test harness, thay executable thật bằng một chương trình fixture chỉ ghi nhận argv, environment và working directory:

- Mỗi input xuất hiện đúng trong một argument.
- Không có shell process ngoài dự kiến.
- Option không hợp lệ bị từ chối.
- Tên file có dấu cách hoặc Unicode vẫn được truyền đúng.
- Tên bắt đầu bằng dấu gạch không bị hiểu thành option ngoài policy.
- Path nằm ngoài root bị từ chối.
- Timeout kết thúc process tree.
- stdout/stderr bị giới hạn và không chứa secret.
- Executable không thể được thay bằng input.

Không dùng command thực có thể xóa file, sửa dữ liệu hoặc truy cập mạng để kiểm tra injection.

### 8.3. Test template

Trong fixture cô lập:

- User value được render như dữ liệu, không thành directive.
- HTML text/attribute được escape theo context.
- Raw HTML chỉ được chấp nhận qua sanitizer policy đã duyệt.
- Template name không thể truy cập file ngoài registry.
- User-authored DSL không gọi được helper ngoài allowlist.
- Render có giới hạn thời gian, độ sâu và output size.
- Template lỗi không làm lộ environment hoặc secret.
- Regression test xác nhận marker chỉ xuất hiện như text.

Không dùng test template để đọc file hệ thống, biến môi trường hoặc thực thi lệnh.

### 8.4. Test theo platform

Shell và process API khác nhau giữa Linux/macOS và Windows. Kiểm tra runtime thực tế:

- POSIX argument handling.
- Windows process command-line serialization.
- CMD, PowerShell và batch file nếu được gọi.
- Encoding và Unicode path.
- Path separator, drive và UNC.
- Executable lookup và PATH behavior.

Ưu tiên API không gọi shell để giảm khác biệt, nhưng vẫn kiểm thử argument semantics của chương trình đích.

## 9. Defense in depth

### 9.1. Least privilege

Database account chỉ có quyền cần cho chức năng. Process worker chạy bằng service account riêng, không có quyền quản trị. Template renderer không có quyền đọc secret hoặc truy cập network nếu không cần.

### 9.2. Isolation và resource limits

- Tách worker xử lý file khỏi web process.
- Giới hạn CPU, memory, file descriptor và thời gian.
- Dùng thư mục tạm riêng, quota và cleanup.
- Chặn network egress khi không cần.
- Giới hạn database statement timeout và connection pool.
- Giới hạn template recursion, output size và execution time.
- Hủy process tree khi request bị hủy hoặc timeout.

### 9.3. Error handling và logging

Không trả raw SQL error, command line hoặc template stack trace cho client. Log event có cấu trúc với mã lỗi, request ID và operation name. Redact credential, token, query parameter nhạy cảm và process output không cần thiết.

Không ghi toàn bộ command arguments hoặc SQL parameters nếu chúng chứa dữ liệu cá nhân hay secret.

## 10. Ví dụ kiến trúc an toàn

~~~text
Untrusted request
      |
      v
Schema validation + authorization
      |
      +-------------------+-------------------+
      |                   |                   |
      v                   v                   v
SQL data values       Process input       Template data
      |                   |                   |
      v                   v                   v
Bound parameters      Fixed executable     Fixed template
+ identifier map      + argv allowlist     + auto-escaping
      |                   |                   |
      v                   v                   v
Database             Restricted worker     Renderer
      |                   |                   |
      +-------------------+-------------------+
                          |
                          v
              Context-specific output handling
                          |
                          v
                    Response / result
~~~

Các lớp kiểm soát bổ sung:

- Database authorization và tenant isolation.
- Process sandbox, timeout, quota và environment tối thiểu.
- Template capability allowlist, versioning và review.
- Structured logging, redaction và audit.
- Regression test ở từng trust boundary.

## 11. Sai lầm thường gặp

- **Nối SQL rồi escape dấu nháy:** dễ sai theo dialect, encoding và context; dùng parameter binding.
- **Parameter hóa identifier:** nhiều driver không bind table/column như value; dùng allowlist identifier.
- **Cho rằng ORM luôn an toàn:** raw query, expression và dynamic field vẫn có thể nối source.
- **Cho rằng stored procedure miễn injection:** dynamic SQL bên trong vẫn có thể nối chuỗi.
- **Dùng shell quoting thủ công:** khác nhau theo shell và platform; tránh shell.
- **Cho rằng argv array giải quyết tất cả:** tool đích vẫn có option và expression parser.
- **Dùng dấu kết thúc option như biện pháp phổ quát:** chỉ dùng khi executable hỗ trợ và semantics đã xác minh.
- **Chỉ validate path bằng prefix string:** symlink, canonicalization và race có thể làm sai kết quả.
- **Dùng PATH để tìm executable:** environment có thể làm thay đổi binary được chạy.
- **Nối input vào template rồi compile:** biến dữ liệu thành source và tạo SSTI.
- **Tắt auto-escape:** có thể biến placeholder thành HTML/JavaScript active.
- **Coi template sandbox là đủ:** cần capability allowlist và giới hạn resource.
- **Dùng HTML encoder cho SQL hoặc shell:** mỗi interpreter có grammar và API bảo vệ riêng.
- **Chỉ kiểm thử chuỗi bị chặn:** cần xác minh parser nhận data riêng và không có side effect.
- **Chạy test destructive:** không cần thiết để xác nhận injection và có thể làm hỏng dữ liệu.
- **Bỏ qua quyền của process/database:** injection tác động theo quyền mà thành phần có.
- **Không test platform mục tiêu:** process behavior có thể khác giữa POSIX và Windows.

## 12. Checklist review

Trước khi duyệt code tạo SQL, process hoặc template, hãy xác nhận:

- [ ] SQL value được bind bằng driver API; không format hoặc nối input vào query source.
- [ ] Identifier, sort direction, table và column động được map từ allowlist.
- [ ] ORM/raw query/stored procedure và query builder đã được review.
- [ ] Authorization và tenant scope được kiểm tra độc lập với parameter binding.
- [ ] Executable được cố định bằng path đáng tin; không lấy command name từ request.
- [ ] Process API truyền argv riêng và không bật shell khi không cần.
- [ ] Option, subcommand, format và mode được allowlist.
- [ ] Argument injection và option injection được xem xét theo tool đích.
- [ ] Path được xác minh theo filesystem, root, symlink và race policy.
- [ ] Environment, PATH, cwd, quyền process và network access được giới hạn.
- [ ] Timeout, process tree, CPU, memory và output size có giới hạn.
- [ ] Template source nằm trong registry/repository được kiểm soát.
- [ ] User input chỉ được truyền qua data binding, không compile thành source.
- [ ] Auto-escaping bật; raw HTML chỉ qua sanitizer đúng policy.
- [ ] Template name/include/helper và user-authored DSL có allowlist/capability limit.
- [ ] Output được encode theo HTML, URL, JavaScript hoặc CSS context thực tế.
- [ ] Error và log không tiết lộ query, command, secret hoặc raw input nhạy cảm.
- [ ] Có regression test cho SQL binding, argv boundary và template data binding.
- [ ] Test dùng fixture an toàn, không có destructive side effect.
- [ ] Database, process worker và renderer chạy với least privilege.

Nối chuỗi SQL, shell command hoặc template source biến dữ liệu không tin cậy thành một phần cú pháp mà parser có thể thực thi. Giữ SQL structure cố định và bind value; dùng allowlist cho identifier. Gọi process bằng executable cố định và argument riêng, đồng thời kiểm soát option, path, environment và quyền của tool đích. Giữ template source được quản trị và truyền input qua data binding với escaping đúng context. Khi cần cấu trúc động, dùng mapping hoặc DSL giới hạn. Cuối cùng, kiểm thử ranh giới code/data và giảm quyền của database, process cùng renderer để một lỗi không mở rộng thành compromise toàn hệ thống.

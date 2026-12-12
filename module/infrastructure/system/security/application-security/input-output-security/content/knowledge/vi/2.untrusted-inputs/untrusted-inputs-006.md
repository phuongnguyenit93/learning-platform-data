# Environment, file cấu hình và metadata runtime

Environment variable, file cấu hình và metadata runtime thường được xem là dữ liệu nội bộ vì chúng được cung cấp khi triển khai hoặc do nền tảng tạo ra. Cách nhìn đó dễ tạo ra lỗ hổng: các giá trị này có thể đến từ pipeline CI/CD, người vận hành, image container, biến môi trường của tiến trình cha, volume mount, control plane, proxy hoặc một request trước đó. Chúng có thể bị cấu hình sai, bị thay đổi ngoài dự kiến hoặc chứa dữ liệu do người dùng kiểm soát.

Trong bảo mật ứng dụng, **nguồn gốc của dữ liệu quyết định mức tin cậy; vị trí lưu trữ không quyết định mức tin cậy**. Một biến môi trường có tên `ADMIN_ROLE`, một trường YAML tên `trustedHost` hay nhãn container tên `internal` vẫn chỉ là dữ liệu đầu vào cho đến khi ứng dụng kiểm tra và áp dụng chính sách phù hợp.

Bài học này tập trung vào cách tiếp nhận, phân tích cú pháp, chuẩn hóa, xác thực và sử dụng an toàn ba nhóm dữ liệu trên. Mục tiêu là ngăn cấu hình độc hại hoặc sai lệch dẫn đến injection, SSRF, truy cập tệp trái phép, XSS, lộ bí mật hay làm sai lệch quyết định bảo mật.

## 1. Nhận diện ranh giới tin cậy

| Nguồn | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| Environment | `PORT`, `LOG_LEVEL`, `DATABASE_URL`, `PATH`, biến do CI/CD hoặc orchestrator truyền vào | Giá trị sai kiểu, vượt giới hạn, ghi đè cấu hình, lộ secret, ảnh hưởng lệnh con hoặc thư viện được nạp |
| File cấu hình | JSON, YAML, TOML, `.env`, file được mount, file cấu hình tenant | File bị sửa, parser không an toàn, khóa trùng, include ngoài thư mục, path traversal, cấu hình cũ hoặc sai schema |
| Metadata runtime | Instance metadata, pod label, container metadata, build info, hostname, request ID, header proxy | SSRF tới metadata service, giả mạo header, tin nhầm nhãn, tiết lộ thông tin hạ tầng hoặc dùng metadata làm quyền truy cập |

Hãy lập danh sách nguồn và người có thể thay đổi chúng. Ví dụ, một biến do pipeline cung cấp có thể được kiểm soát bởi người sửa workflow; một file cấu hình trong volume có thể được ghi bởi tài khoản chạy ứng dụng; một header `X-Forwarded-Host` có thể đến trực tiếp từ client nếu proxy không xóa và thiết lập lại header đó. Việc một nguồn thường do đội vận hành quản lý không chứng minh rằng mọi giá trị của nó đều hợp lệ.

Phân biệt rõ ba khái niệm:

- **Nguồn được phép cung cấp dữ liệu**: thành phần nào được phép ghi hoặc truyền giá trị.
- **Giá trị hợp lệ**: giá trị có đúng kiểu, định dạng, phạm vi và quan hệ nghiệp vụ hay không.
- **Quyền được thực hiện**: danh tính hoặc chính sách nào cho phép hành động tương ứng.

Ví dụ, cấu hình có thể chứa tên role `admin` hợp lệ về mặt cú pháp. Điều đó không có nghĩa request hoặc tenant có thể tự chọn role này để nhận quyền quản trị. Quyền phải được suy ra từ danh tính đã xác thực và chính sách phân quyền phía máy chủ.

## 2. Quy trình xử lý an toàn

Một luồng xử lý có thể áp dụng cho cả ba nhóm nguồn:

```mermaid
flowchart TD
    A[Environment, file cấu hình, metadata] --> B[Kiểm tra nguồn và giới hạn kích thước]
    B --> C[Parse bằng parser an toàn]
    C --> D[Canonicalization khi cần]
    D --> E[Validate schema và quy tắc nghiệp vụ]
    E --> F[Tạo cấu hình nội bộ có kiểu]
    F --> G[Kiểm tra quyền và chính sách]
    G --> H[Encode hoặc parameterize theo sink]
```

Không chuyển thẳng chuỗi thô từ nguồn vào câu lệnh, template, URL, log hoặc response. Chỉ công bố một đối tượng cấu hình nội bộ đã được kiểm tra cho phần còn lại của ứng dụng. Nếu một giá trị không hợp lệ, hãy từ chối khởi động hoặc từ chối thao tác có liên quan theo chính sách đã định; không âm thầm thay bằng giá trị mặc định dễ làm suy yếu bảo mật.

### 2.1. Bốn thao tác thường bị nhầm lẫn

| Thao tác | Mục đích | Ví dụ | Không thay thế được |
|---|---|---|---|
| Validation (xác thực) | Kiểm tra dữ liệu có đáp ứng hợp đồng hay không | `PORT` là số nguyên trong khoảng 1–65535; `LOG_LEVEL` thuộc tập cho phép | Không tự biến dữ liệu thành an toàn cho HTML hay SQL |
| Canonicalization (chuẩn hóa biểu diễn) | Đưa các biểu diễn tương đương về dạng chuẩn trước khi so sánh hoặc kiểm tra | Chuẩn hóa Unicode theo chính sách; phân giải đường dẫn trước khi kiểm tra nó nằm trong thư mục cho phép | Không phải là lọc ký tự và không cấp quyền |
| Sanitization (làm sạch) | Loại bỏ hoặc biến đổi cấu trúc không được phép theo một chính sách cụ thể | Dùng HTML sanitizer có allowlist để cho phép một tập markup hạn chế | Không thay thế output encoding theo ngữ cảnh |
| Output encoding (mã hóa đầu ra) | Biểu diễn dữ liệu để nó được hiểu là dữ liệu tại một sink cụ thể | HTML text encoding, URL component encoding, JSON serialization | Không xác thực ý nghĩa nghiệp vụ hoặc quyền truy cập |

Thứ tự quan trọng. Khi phép kiểm tra phụ thuộc vào cách biểu diễn, hãy canonicalize trước rồi validate trên biểu diễn chuẩn. Chỉ canonicalize một lần theo quy tắc rõ ràng; tránh tình huống một lớp kiểm tra chuỗi trước khi decode nhưng lớp sau lại decode lần nữa. Khi đưa dữ liệu ra ngoài, hãy chọn encoding theo đúng ngữ cảnh cuối cùng. Không có một hàm “sanitize mọi thứ” dùng an toàn cho HTML, JavaScript, URL, JSON và shell cùng lúc.

## 3. Environment variable

Environment variable thường là chuỗi. Ứng dụng phải tự chuyển đổi và kiểm tra kiểu, giới hạn và ý nghĩa của chúng. Giá trị vắng mặt, chuỗi rỗng và giá trị mặc định cần được phân biệt rõ: với một cấu hình bắt buộc, thiếu giá trị phải làm ứng dụng báo lỗi; với cấu hình tùy chọn, mặc định phải được chọn trước và ghi nhận trong thiết kế.

### 3.1. Kiểm tra theo schema và allowlist

Với từng biến, định nghĩa tối thiểu:

- Có bắt buộc hay không và mặc định là gì.
- Kiểu dữ liệu, định dạng, độ dài và miền giá trị.
- Có cho phép giá trị rỗng, khoảng trắng hoặc ký tự Unicode hay không.
- Quan hệ với biến khác, ví dụ `TLS_ENABLED=true` thì chứng chỉ và khóa phải được cung cấp.
- Thành phần nào được phép thiết lập và thành phần nào được phép đọc.

Ví dụ dưới đây kiểm tra cổng và cấp độ log trước khi tạo cấu hình dùng trong ứng dụng:

```ts
function parsePort(raw: string | undefined): number {
  const value = raw ?? '8080';
  if (!/^[1-9][0-9]{0,4}$/.test(value)) {
    throw new Error('PORT must be an integer from 1 to 65535');
  }

  const port = Number(value);
  if (port > 65535) {
    throw new Error('PORT is outside the allowed range');
  }
  return port;
}

function parseLogLevel(raw: string | undefined): string {
  const value = raw ?? 'info';
  const allowed = new Set(['error', 'warn', 'info', 'debug']);
  if (!allowed.has(value)) {
    throw new Error('LOG_LEVEL is invalid');
  }
  return value;
}

const config = Object.freeze({
  port: parsePort(process.env.PORT),
  logLevel: parseLogLevel(process.env.LOG_LEVEL),
});
```

Thông báo lỗi không đưa nguyên giá trị đầu vào vào log. Nếu giá trị có thể chứa secret, token hoặc chuỗi điều khiển, việc ghi nó sẽ tạo thêm một kênh rò rỉ. Sau khi khởi tạo, phần còn lại của ứng dụng nên đọc `config.port` và `config.logLevel`, thay vì truy cập `process.env` rải rác và tạo ra nhiều cách diễn giải khác nhau.

Đối với URL, hostname, tên file, tên thuật toán hoặc tên chế độ, dùng parser chuyên dụng và allowlist. Chẳng hạn, một URL làm đích gọi dịch vụ cần được kiểm tra scheme, hostname, port và thông tin xác thực; chỉ kiểm tra rằng chuỗi “trông giống URL” là chưa đủ. Nếu cấu hình cho phép đích mạng, hãy giới hạn host và dải mạng theo nhu cầu nghiệp vụ để tránh SSRF.

### 3.2. Kiểm soát secret và biến ảnh hưởng tiến trình

Không dump toàn bộ environment vào log, trang chẩn đoán, endpoint debug hoặc thông báo lỗi. Cần đặc biệt bảo vệ access token, mật khẩu, private key, cookie signing key, connection string và credential do nền tảng cấp. Ưu tiên secret manager hoặc cơ chế mount secret có quyền truy cập tối thiểu; nếu dùng environment, hạn chế quyền đọc tiến trình, quyền truy cập crash dump và khả năng hiển thị biến trong hệ thống giám sát.

Một số biến có thể ảnh hưởng cách tiến trình hoặc thư viện hoạt động, chẳng hạn `PATH`, biến cấu hình runtime, proxy hoặc biến điều khiển thư viện. Không để dữ liệu từ request hay tenant ghi đè các biến này. Khi chạy tiến trình con, truyền một environment tối thiểu đã chọn lọc thay vì sao chép toàn bộ environment của ứng dụng. Không dùng giá trị cấu hình để tạo tên module, plugin hoặc thư viện có thể nạp tùy ý.

## 4. File cấu hình

File cấu hình là dữ liệu có cấu trúc, nhưng parser có thể biến dữ liệu thành đối tượng phức tạp hoặc thực hiện hành động ngoài ý muốn nếu dùng sai chế độ. Hãy áp dụng kiểm soát ở cả đường dẫn file, quyền truy cập, parser và schema.

### 4.1. Bảo vệ đường dẫn và quyền đọc

- Chọn đường dẫn cấu hình từ vị trí cố định do deployment quản lý. Nếu cần cho phép chọn file, giới hạn bằng allowlist hoặc một thư mục gốc đã định.
- Kiểm tra quyền sở hữu và quyền đọc/ghi của file, thư mục cha và volume mount. Tiến trình ứng dụng thường chỉ cần quyền đọc cấu hình.
- Nếu đường dẫn có thành phần do bên ngoài cung cấp, canonicalize đường dẫn rồi xác minh nó vẫn nằm trong thư mục được phép. Kiểm tra chuỗi có tiền tố thư mục là không đủ nếu chưa xử lý `..`, separator, symlink và khác biệt chữ hoa/chữ thường của hệ thống tệp.
- Với môi trường có nguy cơ bị thay đổi đồng thời, tránh kiểm tra đường dẫn rồi mở file qua một thao tác riêng có thể tạo race condition. Dùng API mở file an toàn của hệ điều hành, hạn chế theo file descriptor hoặc cơ chế tương đương khi có thể.
- Giới hạn kích thước file và số lượng file include. Không cho cấu hình tự do tham chiếu đường dẫn tùy ý hoặc URL tùy ý.

Nếu file cấu hình chứa thông tin bí mật, áp dụng quyền truy cập tối thiểu, mã hóa khi lưu trữ theo yêu cầu hệ thống, quản lý vòng đời và xoay vòng secret. Không đưa nội dung file vào log khi xảy ra lỗi parse.

### 4.2. Parse an toàn và kiểm tra schema

Chỉ dùng parser an toàn dành cho định dạng tương ứng. Với YAML, không bật cơ chế deserialize có thể khởi tạo object hoặc gọi constructor tùy ý; dùng safe loader và giới hạn độ sâu, alias, kích thước cũng như thời gian parse. Với mọi định dạng, cân nhắc từ chối khóa trùng để tránh parser và thành phần downstream diễn giải cùng một file theo cách khác nhau.

Sau parse, kiểm tra schema rõ ràng:

- Từ chối khóa không được khai báo, trừ khi có lý do tương thích được thiết kế cụ thể.
- Kiểm tra kiểu, độ dài, miền giá trị, định dạng và trường bắt buộc.
- Kiểm tra quan hệ giữa các trường, ví dụ không cho bật tính năng nếu thiếu dependency an toàn.
- Có `schemaVersion` và quy tắc migration rõ ràng; không đoán phiên bản dựa trên việc thiếu trường.
- Giới hạn số lượng phần tử, độ sâu object, kích thước chuỗi và số lần tham chiếu.

Không dùng nội dung cấu hình như mã thực thi. Tránh `eval`, template engine có quyền thực thi, deserialize object tùy ý hoặc nội suy chuỗi theo cú pháp có thể gọi hàm. Nếu cần biến tham chiếu, định nghĩa một ngôn ngữ biểu thức nhỏ với cú pháp và tập hàm cố định, không cho truy cập filesystem, network hay environment tùy ý.

### 4.3. Include, override và thứ tự ưu tiên

Khi ứng dụng kết hợp nhiều lớp cấu hình, chẳng hạn file mặc định, file môi trường, environment variable và cấu hình tenant, phải công bố thứ tự ưu tiên. Không để một nguồn có độ tin cậy thấp ghi đè khóa bảo mật thuộc quyền quản trị cao hơn. Các trường như `authRequired`, `allowedOrigins`, `adminUsers`, `encryptionEnabled` hoặc chính sách mạng cần có chủ sở hữu và nguồn cấu hình được phép riêng.

Nếu hỗ trợ include, giới hạn include trong một thư mục đã định, kiểm tra từng file theo cùng schema và áp dụng giới hạn số lượng/độ sâu. Từ chối chu trình include. Không tải cấu hình từ URL do người dùng chọn; nếu nghiệp vụ thực sự cần tải từ xa, xác thực nguồn, giới hạn đích mạng, xác minh tính toàn vẹn và kiểm soát phiên bản.

## 5. Metadata runtime

Metadata runtime mô tả môi trường mà ứng dụng đang chạy. Nó có thể đến từ cloud provider, container runtime, orchestrator, hệ điều hành, build pipeline hoặc request. Mỗi loại có ranh giới tin cậy riêng.

### 5.1. Metadata từ request và proxy

Các header như `Host`, `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host` và `X-Forwarded-Proto` có thể do client gửi. Chỉ tin các header proxy khi request đi qua proxy được tin cậy, proxy đã xóa giá trị client gửi và ghi lại giá trị chuẩn, và ứng dụng chỉ chấp nhận đúng chuỗi proxy đã cấu hình. Không dùng header tùy ý để xác định tenant, quyền quản trị, redirect URL hoặc địa chỉ callback.

Tương tự, `User-Agent`, request ID, hostname client, tên tenant và custom header là dữ liệu có thể giả mạo. Có thể dùng chúng làm tín hiệu quan sát sau khi giới hạn độ dài và loại ký tự điều khiển, nhưng không dùng làm bằng chứng xác thực hoặc phân quyền.

### 5.2. Metadata từ cloud và container

Một số nền tảng cung cấp instance metadata qua endpoint nội bộ. Endpoint này có thể trả về thông tin instance, identity token hoặc credential tạm thời. Nếu ứng dụng có lỗ hổng SSRF, kẻ tấn công có thể tìm cách khiến máy chủ gọi endpoint metadata và lấy thông tin có giá trị cao.

Các biện pháp chính:

- Không tạo URL metadata từ input người dùng hoặc từ cấu hình tenant.
- Áp dụng egress policy để workload chỉ truy cập những đích cần thiết; chặn truy cập metadata khi ứng dụng không cần.
- Dùng cơ chế bảo vệ metadata do nền tảng hỗ trợ, chẳng hạn yêu cầu token/session cho metadata request khi có thể bật.
- Gán workload identity hoặc role có quyền tối thiểu; không dùng một credential dài hạn dùng chung cho nhiều workload.
- Không trả metadata, token hoặc credential trong response, exception, log hay endpoint health/debug.
- Coi pod label, annotation, container name và service discovery record là metadata cần xác minh. Chúng có thể hữu ích để định tuyến hoặc quan sát nhưng không tự chứng minh danh tính.

Khi cần xác minh danh tính workload, ưu tiên cơ chế identity có xác thực mật mã hoặc token được kiểm chứng với issuer, audience, thời hạn và quyền phù hợp. Không suy ra quyền chỉ từ hostname, IP nội bộ, tên pod hay nhãn `internal`.

### 5.3. Build info và thông tin triển khai

Commit hash, branch, build number và version thường được tạo trong CI/CD. Chúng hữu ích cho audit và chẩn đoán, nhưng có thể tiết lộ đường dẫn nội bộ, tên nhánh, cấu trúc repository hoặc chi tiết pipeline. Không nhúng secret vào build argument, artifact metadata hay frontend bundle. Không dùng một chuỗi version do request cung cấp để chọn artifact, bật chế độ debug hoặc quyết định quyền.

Nếu pipeline build từ pull request hoặc branch không tin cậy, không chạy script hay plugin được lấy từ artifact đó trong môi trường có secret triển khai. Xác minh nguồn artifact và chữ ký hoặc provenance theo mức bảo đảm của hệ thống.

## 6. Dùng dữ liệu cấu hình an toàn tại từng điểm đích

Một giá trị đã qua schema validation vẫn có thể gây injection khi được đưa vào sai ngữ cảnh. Cần xem xét nơi giá trị cuối cùng được sử dụng và dùng cơ chế bảo vệ riêng cho nơi đó.

| Điểm đích | Cách sử dụng an toàn | Lỗi cần tránh |
|---|---|---|
| SQL/NoSQL | Dùng prepared statement hoặc API query có tham số; kiểm tra tên trường/sort key bằng allowlist | Nối chuỗi cấu hình vào câu query |
| HTML | Dùng template có auto-escaping; nếu cho phép HTML do cấu hình cung cấp, dùng sanitizer theo allowlist | Đưa chuỗi thô vào HTML, attribute hoặc URL trong markup |
| JavaScript | Truyền dữ liệu qua JSON endpoint hoặc cơ chế data binding an toàn; tránh nội suy chuỗi vào mã script | Ghép chuỗi thành JavaScript; coi JSON serialization đơn thuần là đủ khi nhúng trực tiếp vào thẻ `script` |
| URL | Parse URL; giới hạn scheme, host, port và đường dẫn; encode từng component theo vị trí | Nối chuỗi vào URL hoặc cho phép scheme như `javascript:` ngoài dự kiến |
| JSON/API | Dùng serializer; chỉ trả trường trong response schema được công bố | Trả toàn bộ object cấu hình, environment hoặc metadata nội bộ |
| Shell/process | Gọi executable cố định với danh sách argument riêng và `shell` tắt; allowlist option và đường dẫn | Tạo command string từ biến cấu hình hoặc input rồi đưa qua shell |
| Log | Dùng structured logging, allowlist trường, giới hạn độ dài và redact secret | Ghi toàn bộ environment, file cấu hình, header hoặc exception có chứa credential |
| File path | Canonicalize và xác minh nằm trong thư mục được phép; kiểm tra quyền và loại file | Nối tên file với thư mục gốc rồi tin rằng kết quả luôn an toàn |

Ví dụ, nếu một file cấu hình chứa tên bảng hoặc cột để tạo báo cáo, parameter binding thường không áp dụng được cho identifier. Hãy ánh xạ giá trị sang một tập identifier cố định do ứng dụng định nghĩa. Nếu cấu hình chứa URL callback, kiểm tra scheme và host theo allowlist, sau đó kiểm soát redirect và DNS/địa chỉ đích theo mô hình SSRF của hệ thống.

Với HTML, phân biệt text node, attribute, JavaScript, CSS và URL context. Với URL, encode từng thành phần theo vị trí của nó, không encode cả chuỗi một cách tùy tiện. Với JavaScript, tránh chèn dữ liệu trực tiếp vào source code. Với JSON, dùng serializer chuẩn và chỉ công bố trường được phép. Encoding đúng ngữ cảnh là bước ở sink, ngay trước khi dữ liệu được render hoặc gửi đi.

## 7. Ví dụ về chuỗi lỗi và cách khắc phục

### Ví dụ A: Cấu hình URL tạo SSRF

Ứng dụng nhận `REPORT_SERVICE_URL` từ cấu hình rồi tải báo cáo. Nếu chỉ kiểm tra URL có cú pháp hợp lệ, người sửa cấu hình hoặc kẻ khai thác đường ghi cấu hình có thể trỏ ứng dụng tới dịch vụ nội bộ hoặc metadata endpoint.

Khắc phục bằng cách giới hạn scheme là HTTPS, hostname và port trong allowlist, không cho userinfo, kiểm soát redirect ở từng hop và áp dụng egress policy ở tầng mạng. Nếu đích cần thay đổi động, dùng ID dịch vụ đã đăng ký để tra cứu URL phía máy chủ thay vì nhận URL tùy ý.

### Ví dụ B: Environment variable bị đưa vào shell

Một job tạo báo cáo dùng biến `EXPORT_FORMAT` để ghép lệnh shell. Nếu biến này chứa ký tự điều khiển shell, nội dung có thể bị diễn giải thành lệnh khác.

Khắc phục bằng allowlist định dạng như `csv` hoặc `pdf`, chọn executable cố định và truyền argument riêng qua API chạy tiến trình không dùng shell. Không cho giá trị cấu hình quyết định toàn bộ command line.

### Ví dụ C: File YAML ghi đè chính sách bảo mật

Ứng dụng merge file mặc định với file tenant. Nếu tenant có thể đặt `authRequired: false` hoặc thay `allowedOrigins`, một nguồn cấu hình có độ tin cậy thấp đã ghi đè chính sách cấp hệ thống.

Khắc phục bằng cách phân vùng schema theo quyền sở hữu. Tenant chỉ được cấu hình các trường được phép; trường bảo mật cấp hệ thống được đọc từ nguồn quản trị riêng và không thể bị override bởi tenant. Kiểm tra schema sau mỗi lớp merge và kiểm tra lại các bất biến bảo mật trên cấu hình cuối.

### Ví dụ D: Debug endpoint làm lộ environment

Một endpoint chẩn đoán trả `process.env` để hỗ trợ vận hành. Response có thể chứa database password, API token hoặc cloud credential.

Khắc phục bằng endpoint health chỉ trả trạng thái tối thiểu. Endpoint diagnostics có xác thực và phân quyền riêng, trả danh sách trường allowlist đã được làm sạch, đồng thời không tiết lộ giá trị secret. Tắt hoặc giới hạn endpoint debug trong production.

## 8. Ghi log và xử lý lỗi an toàn

Lỗi parse hoặc validate thường cần đủ thông tin để người vận hành xác định tên cấu hình bị lỗi, nguồn cấu hình và phiên bản schema. Chỉ ghi metadata tối thiểu như tên khóa, mã lỗi, nguồn đã phân loại và correlation ID. Không ghi giá trị thô, nội dung file, secret hoặc toàn bộ stack trace vào response cho client.

Thông tin đến từ cấu hình hoặc metadata cũng có thể chứa newline, ký tự điều khiển và chuỗi rất dài. Khi ghi log, dùng structured logger để tránh log injection; giới hạn độ dài và áp dụng encoding phù hợp với hệ thống log. Redaction nên dựa trên danh sách trường nhạy cảm và quy tắc dữ liệu, nhưng không thay thế nguyên tắc không thu thập secret khi không cần thiết.

Thông báo cho client nên chung và không tiết lộ đường dẫn file, tên biến nội bộ, hostname, địa chỉ metadata service, phiên bản thư viện hay cấu trúc hạ tầng. Chi tiết vận hành chỉ được gửi tới kênh nội bộ có kiểm soát truy cập.

## 9. Kiểm thử và vận hành

Kiểm thử cấu hình như kiểm thử một API đầu vào:

1. Thử giá trị thiếu, rỗng, sai kiểu, sai định dạng, ngoài miền, quá dài và chứa ký tự Unicode hoặc ký tự điều khiển.
2. Thử khóa không biết, khóa trùng, trường thừa, sai phiên bản schema, file quá lớn, object quá sâu và include lặp.
3. Thử đường dẫn có `..`, separator khác nhau, symlink, file không tồn tại và file bị thay đổi trong lúc mở.
4. Thử biến môi trường có thể ảnh hưởng process, thư viện hoặc executable được gọi.
5. Thử header proxy giả mạo, metadata thiếu hoặc sai định dạng, redirect URL và các đích mạng không được phép.
6. Kiểm tra rằng log, API response, health endpoint và thông báo lỗi không chứa secret hay metadata nhạy cảm.
7. Kiểm tra cấu hình sau khi merge nhiều nguồn để bảo đảm nguồn có độ tin cậy thấp không thể ghi đè chính sách bảo mật.

Trong vận hành, theo dõi thay đổi cấu hình, nguồn phát hành, người/phần mềm thực hiện thay đổi và phiên bản schema. Ưu tiên cập nhật cấu hình theo cách atomic để ứng dụng không đọc file dở dang. Có quy trình rollback và xoay vòng secret. Khi cấu hình không hợp lệ, fail closed đối với chức năng bảo mật quan trọng và phát cảnh báo nội bộ đủ thông tin để xử lý.

## 10. Checklist áp dụng

- [ ] Mỗi environment variable, file cấu hình và metadata field có nguồn gốc, chủ sở hữu và mức tin cậy rõ ràng.
- [ ] Giá trị được parse và validate theo schema, kiểu, giới hạn và quy tắc nghiệp vụ.
- [ ] Canonicalization được áp dụng trước phép kiểm tra phụ thuộc vào biểu diễn; không decode hoặc normalize lặp tùy tiện.
- [ ] File được mở từ vị trí được phép, với quyền tối thiểu, giới hạn kích thước và parser an toàn.
- [ ] Include, override và precedence có quy tắc; nguồn tenant/request không thể thay đổi chính sách cấp hệ thống.
- [ ] Metadata từ request/proxy được xác minh qua proxy tin cậy; metadata cloud không bị lộ và không thể truy cập tùy tiện qua SSRF.
- [ ] Dữ liệu được encode hoặc parameterize theo đúng sink: HTML, JavaScript, URL, JSON, SQL, shell, log và file path.
- [ ] Secret không xuất hiện trong log, response, debug endpoint, build artifact hoặc thông báo lỗi.
- [ ] Có kiểm thử giá trị biên, cấu hình độc hại, đường dẫn bất thường và rò rỉ dữ liệu.
- [ ] Thay đổi cấu hình có audit trail, quy trình rollback và quyền truy cập tối thiểu.

Nguyên tắc cần giữ xuyên suốt là: environment, file cấu hình và metadata runtime đều là đầu vào cần kiểm soát. Hãy xác minh dữ liệu theo hợp đồng của nguồn, áp dụng quyền dựa trên danh tính và chính sách thực, rồi bảo vệ dữ liệu theo ngữ cảnh tại nơi nó được sử dụng hoặc xuất ra.

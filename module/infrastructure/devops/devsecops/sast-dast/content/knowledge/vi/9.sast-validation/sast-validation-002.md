# Kiểm tra nguồn dữ liệu có thực sự do người dùng kiểm soát

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **nguồn dữ liệu (source)**, **điểm sử dụng nhạy cảm (sink)**, đường truyền dữ liệu và **ranh giới tin cậy** khi đọc một cảnh báo SAST.
- Trả lời có căn cứ: **ai có thể thay đổi giá trị này, theo cách nào và với điều kiện quyền hạn nào?**
- Xác minh nguồn trực tiếp qua HTTP và nguồn gián tiếp qua database, queue, tệp, dịch vụ khác; nhận diện những giá trị thực sự do server kiểm soát.
- Đối chiếu phát hiện Semgrep/CodeQL với mã nguồn và hành vi thử nghiệm được phép bằng OWASP ZAP; phân loại cảnh báo sai có bằng chứng.
- Lưu hồ sơ kiểm chứng, ghi rõ giả định chưa xác minh và đưa hoạt động này vào CI/CD.

## 1. Vì sao cần kiểm chứng nguồn dữ liệu?

Trong module **DEVSECOPS_SAST_DAST**, SAST (Static Application Security Testing) giúp phát hiện những chỗ dữ liệu không tin cậy có thể đi vào thao tác nguy hiểm. Semgrep có thể tìm mẫu cú pháp hoặc phân tích taint; CodeQL có thể truy vấn luồng dữ liệu và quan hệ mã theo mô hình hỗ trợ. DAST (Dynamic Application Security Testing), chẳng hạn OWASP ZAP, quan sát ứng dụng đang chạy qua HTTP(S).

Thông báo **“User-controlled input reaches a sensitive operation”** thường chứa hai giả định: người dùng có khả năng chọn giá trị, và giá trị đó truyền tới thao tác nhạy cảm. Nếu giả định nguồn sai, finding có thể không phải đường tấn công được mô tả. Ngược lại, khi dữ liệu do người dùng cung cấp đã được lưu vào database rồi mới sử dụng, công cụ có thể bỏ sót nguồn không tin cậy.

Xem hai ví dụ Java:

~~~java
String fixedSql = "SELECT id FROM products WHERE active = true";
jdbcTemplate.queryForList(fixedSql);

String tag = request.getParameter("tag");
jdbcTemplate.queryForList(
    "SELECT id FROM products WHERE tag = '" + tag + "'");
~~~

Cả hai gọi cùng API database, nhưng dòng thứ hai ghép giá trị từ request vào cấu trúc SQL. Đó là **dấu hiệu cần xác minh SQL injection**, chưa đủ để kết luận tác động cuối cùng nếu chưa kiểm tra luồng thực thi, lớp bảo vệ khác và quyền database. Dòng đầu là hằng số theo đoạn mã minh họa, không có cùng nguồn input.

**Nguyên tắc:** Khả năng người dùng kiểm soát dữ liệu là một thuộc tính của **đường đi và tác nhân**, không phải thuộc tính tự nhiên của tên biến. Một biến tên trusted, config, safeValue hay validated vẫn có thể chứa dữ liệu do client chọn. Ngược lại, một lời gọi Files.readString hay JdbcTemplate.queryForList không tự chứng minh có input từ người dùng.

### 1.1. “Người dùng kiểm soát” có nhiều mức

| Tác nhân | Ví dụ có thể kiểm soát | Điều kiện cần kiểm chứng |
|---|---|---|
| Khách chưa đăng nhập | Query string trên route công khai | Endpoint có thực sự tiếp nhận request? |
| Người dùng đã đăng nhập | Tên tệp upload, field JSON, ID tài liệu | Backend giới hạn lựa chọn hay chỉ giao diện giới hạn? |
| Người dùng tenant khác | Dữ liệu hồ sơ lưu trong DB | Giá trị có thể được dùng trong luồng xử lý tenant khác? |
| Dịch vụ/đối tác ngoài | Webhook, HTTP response, message | Ai kiểm soát payload, chữ ký và quyền được kiểm tra ra sao? |
| Quản trị/nhân viên | Form cấu hình và dữ liệu import | Tài khoản nào có quyền sửa, có tách vai trò không? |
| Hệ thống triển khai | Hằng số, config được quản lý trong pipeline | Có API hay DB cho phép user ghi đè ở runtime không? |

**Người dùng kiểm soát** không đồng nghĩa ai cũng có thể đổi mọi giá trị. Một trường có thể chỉ sửa được sau khi đăng nhập hoặc khi thuộc một tenant nhất định. Đánh giá phải nêu chính xác **năng lực cần thiết để thay đổi dữ liệu**, tránh gộp mọi trường hợp thành “unauthenticated attacker”.

## 2. Định vị source, propagation, guard và sink

| Thành phần | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Source** | Ai tạo hoặc ghi dữ liệu này? | @RequestParam, file upload, một cột DB do user cập nhật |
| **Propagation** | Giá trị đi qua đâu và có bị thay đổi không? | DTO, mapper, service, nối chuỗi, ghi rồi đọc database |
| **Guard** | Kiểm tra gì, khi nào và cho sink nào? | Allowlist, query parameter binding, canonical path, phân quyền tenant |
| **Sink** | Giá trị được sử dụng trong thao tác nhạy cảm nào? | SQL query text, lệnh shell, mở file, URL gọi ra ngoài, HTML |

~~~mermaid
flowchart LR
    U[Client hoặc hệ thống ít tin cậy] --> I[HTTP / message / file]
    I --> S[Source]
    S --> P[Truyền dữ liệu qua các lớp]
    P --> G{Kiểm tra và biến đổi}
    G --> K[Sink]
    K --> O[Hành vi thực tế]
~~~

Không phải mọi đường truyền mà công cụ hiển thị đều tồn tại trong runtime. Công cụ có thể thiếu mô hình framework, bỏ qua branch, không thấy một phép kiểm tra ở gateway hoặc ngược lại bỏ sót đường truyền qua cache/database. Việc xác minh phải ghi nhận **mức độ chắc chắn của từng cạnh**.

## 3. Nguồn trực tiếp từ client trong Java/Spring

### 3.1. Danh mục thường gặp

| Nguồn | Ví dụ Spring/Java | Khả năng client thay đổi | Giới hạn cần nhớ |
|---|---|---|---|
| Query parameter | @RequestParam String sort | Client chọn giá trị hoặc bỏ qua tham số | Giá trị mặc định không làm các giá trị client gửi trở thành đáng tin |
| Path variable | @PathVariable Long documentId | Client chọn ID nằm trong URL | Kiểu Long giới hạn cú pháp, không kiểm tra quyền sở hữu |
| JSON body | @RequestBody SearchRequest payload | Client quyết định các field gửi đến | @Valid kiểm tra ràng buộc đã khai báo, không thay thế phân quyền |
| Form parameter | HttpServletRequest.getParameter | Client chọn dữ liệu của form | Hidden/readonly input ở UI không phải kiểm soát backend |
| Custom header | request.getHeader("X-Report-Path") | Client thường tự đặt được | Tên X-Internal không chứng minh header do gateway cấp |
| Cookie | request.getCookies() | Client có thể sửa/gửi giá trị cookie | Chỉ tin dữ liệu phiên sau xác minh server-side |
| Upload | MultipartFile.getOriginalFilename | Client điều khiển tên và nội dung file | Không ghép tên gốc trực tiếp vào đường dẫn lưu trữ |
| Host/proxy headers | Host, Forwarded, X-Forwarded-Host | Có thể do client giả mạo | Xem trust boundary và cách proxy ghi đè/loại header |

**Đừng tin giới hạn ở frontend.** Một dropdown chỉ cho sort=recent hoặc sort=amount không ngăn người dùng gửi HTTP request trực tiếp với sort khác. Kiểm tra ràng buộc phải nằm ở backend hoặc thành phần tin cậy thực sự chặn mọi đường truy cập khác.

### 3.2. Kiểu dữ liệu và validation có làm mất khả năng kiểm soát?

~~~java
@GetMapping("/api/reports/{id}")
public Report getReport(@PathVariable long id) {
    return reportService.findById(id);
}

@GetMapping("/api/items")
public List<Item> listItems(
        @RequestParam(defaultValue = "recent") String sort) {
    return itemService.sortBy(sort);
}
~~~

Trong hàm đầu, client có thể chọn **giá trị số** id. Nếu thiếu kiểm tra quyền với từng bản ghi, nguy cơ có thể là BOLA/IDOR; việc id là long không chứng minh quyền sở hữu. Trong hàm sau, defaultValue được dùng khi tham số thiếu (hoặc theo quy tắc binding với giá trị rỗng); khi client gửi giá trị, sort vẫn do họ chọn.

Các kiểm tra như isBlank, @Size, regex, chuyển sang enum, parse UUID hay bỏ ký tự đặc biệt có thể **thu hẹp tập giá trị hợp lệ**. Nhưng điều đó khác với khẳng định “dữ liệu không còn do người dùng kiểm soát”. Độ an toàn phụ thuộc **sink**: regex tên file không thay cho kiểm tra filesystem; HTML escaping không bảo vệ SQL; parse số không thay cho kiểm tra quyền.

## 4. Nguồn gián tiếp: database, queue, file, API và cấu hình

### 4.1. Dữ liệu do server đọc từ database vẫn có thể bắt nguồn từ user

~~~java
// Trong luồng upload:
record.setDisplayName(file.getOriginalFilename());
documentRepository.save(record);

// Trong tác vụ export chạy sau đó:
String displayName = documentRepository.findById(recordId)
        .orElseThrow().getDisplayName();
Path output = exportRoot.resolve(displayName);
Files.writeString(output, reportData);
~~~

Ở dòng ghi file, dữ liệu được đọc từ **database**, nhưng tên ban đầu do client cung cấp. Đây là **nguồn gián tiếp/second-order input**: dữ liệu không tin cậy được lưu để sử dụng ở một thời điểm khác. Một công cụ chỉ phân tích đường đi bên trong worker có thể không nối được tới request upload.

Để xác minh:

1. Tìm các đường **ghi vào displayName**, không chỉ đường đọc.
2. Xác định ai được phép gọi mỗi đường ghi: user, admin, job import hay service khác.
3. Kiểm tra giá trị được thay đổi như thế nào lúc ghi và lúc đọc.
4. Tìm những producer khác, ví dụ CSV, webhook, migration, cấu hình admin.
5. Xác minh người có thể sửa dữ liệu có thể kích hoạt hoặc ảnh hưởng tác vụ xuất tệp không.

Không kết luận **“DB = trusted”** hoặc **“mọi dữ liệu DB đều tainted”**. Phải kiểm tra cột cụ thể, nguồn ghi, điều kiện phân quyền và cách lưu.

### 4.2. Message nội bộ không tự chứng minh nguồn đáng tin

~~~text
Người dùng gửi POST /api/import
   -> dữ liệu JSON { filename: ... }
   -> producer tạo message
   -> queue nội bộ
   -> worker nhận filename
   -> Files.readString(root.resolve(filename))
~~~

Queue có thể được quản lý nội bộ, nhưng payload có thể mang dữ liệu user do producer chuyển tiếp. **Danh tính của service gửi message** và **quyền kiểm soát từng field** là hai vấn đề khác nhau. Cần tra đường producer, hợp đồng message, kiểm tra signature/auth và các biến đổi trước khi worker sử dụng.

Ngược lại, một trường storageKey có thể là UUID do service tin cậy tạo, không cho client tự chọn. Điều đó giảm khả năng traversal qua field ấy, nhưng vẫn phải kiểm tra authorization và quyền truy cập file.

### 4.3. Hằng số và cấu hình triển khai

~~~java
String reportName = "daily-summary.csv";
Path reportRoot = Path.of(System.getenv("REPORT_STORAGE_ROOT"));
Path output = reportRoot.resolve(reportName);
~~~

Với giả định **REPORT_STORAGE_ROOT chỉ do quy trình triển khai đáng tin quản lý** và không có API cho client thay đổi, reportName là hằng số; reportRoot cũng không bắt nguồn từ request HTTP thường lệ. Một finding về “user-controlled path” ở đoạn này có thể không thỏa điều kiện nguồn.

Tuy nhiên, vẫn cần kiểm tra ai có thể thay đổi biến môi trường, có cấu hình per-tenant hoặc admin API ghi đè không, và liệu hệ thống đọc lại cấu hình từ DB vào runtime không. “Config” là **vị trí chứa giá trị**, chưa phải bằng chứng về ranh giới tin cậy.

### 4.4. API bên ngoài và file import

Response từ một API đối tác có thể được ký và xác thực nguồn gửi, nhưng đối tác vẫn có thể đưa dữ liệu do khách hàng của họ nhập vào. Một file CSV do nhân viên import có thể chứa dữ liệu được tổng hợp từ khách hàng. Tính tin cậy cần xét theo **tác nhân có thể tạo nội dung cuối cùng**, không chỉ người vận chuyển hoặc công cụ nhập file.

## 5. Authentication khác với quyền kiểm soát dữ liệu

### 5.1. Người dùng đã đăng nhập vẫn điều khiển input

Authentication trả lời **ai đang gọi**; authorization trả lời **họ được phép thực hiện hành động gì trên tài nguyên nào**; validation trả lời **giá trị có đáp ứng điều kiện đầu vào**; khả năng user control trả lời **họ có thể chọn giá trị nào**.

Ví dụ:

~~~java
String verifiedSubject = authentication.getName();
String requestedOwner = request.getParameter("owner");
~~~

Khi Spring Security được cấu hình đúng, verifiedSubject là danh tính được xác minh qua security context. requestedOwner vẫn là dữ liệu client gửi, kể cả khi user đã đăng nhập. Không cho requestedOwner tự quyết định quyền truy cập hồ sơ nếu chưa kiểm tra danh tính và quyền.

### 5.2. JWT có chữ ký không làm mọi claim trở thành dữ liệu an toàn

Một JWT được xác minh đúng chữ ký, issuer, audience, thời hạn và chính sách cấp token giúp đảm bảo tính toàn vẹn của các claim **sau khi token được phát hành**. Nhưng có claim được hệ thống tạo (user ID) và claim người dùng có thể ảnh hưởng (display name, nickname). Một claim có chữ ký hợp lệ có thể chứa giá trị đã do người dùng nhập từ trước.

Do đó, phải tách:

- **Tính xác thực của nguồn token:** token có hợp lệ không?
- **Nguồn gốc từng claim:** ai chọn giá trị ban đầu?
- **Quyền sử dụng giá trị:** claim đó có được dùng làm tên file, SQL, HTML, ID tài nguyên hay không?

Với identity header do gateway ghi vào, backend chỉ được tin khi proxy loại bỏ/ghi đè header mà client tự đặt và chặn đường vào có thể bỏ qua gateway. Header tên X-Authenticated-User không tự chứng minh điều này.

## 6. Quy trình bảy bước kiểm chứng một finding SAST

### Bước 1 — Đọc đúng điều rule khẳng định

Ghi rule ID, file/dòng, ngôn ngữ, commit, vệt data flow, severity và nội dung message. Phân biệt:

- **Syntax pattern:** đánh dấu một dạng lời gọi hoặc cấu trúc mã.
- **Taint/data flow:** mô tả đường truyền từ source tới sink theo mô hình của công cụ.
- **Query ngữ nghĩa:** kiểm tra điều kiện mã cụ thể được thư viện và truy vấn định nghĩa.

Một pattern chỉ tìm Runtime.exec không biết câu lệnh có bắt nguồn từ request. Một vệt taint không tự chứng minh mọi nhánh đều chạy được trong production.

### Bước 2 — Tìm sink và đối số thực sự nhạy cảm

Hỏi giá trị đang tác động lên **cấu trúc SQL, tham số SQL, command argument, file path, URL đích hay nội dung HTML**. Cùng là câu lệnh queryForList nhưng cách truyền dữ liệu khác nhau:

~~~java
// Đưa input vào cú pháp SQL: cần kiểm tra injection.
String sql = "SELECT id FROM users WHERE name = '" + name + "'";
jdbcTemplate.queryForList(sql);

// Dùng placeholder, giữ input trong phần dữ liệu của query:
jdbcTemplate.queryForList(
        "SELECT id FROM users WHERE name = ?", name);
~~~

Trong cả hai trường hợp name có thể do client chọn. Ví dụ thứ hai giảm nguy cơ SQL injection do dùng tham số hóa; **không biến name thành hằng số đáng tin** và không giải quyết các vấn đề phân quyền khác.

### Bước 3 — Lần ngược từng phép gán tới nơi tạo hoặc ghi giá trị

Theo dõi biến, field, method return, DTO, mapper và kết quả API. Nếu vệt dừng ở database hoặc queue, tìm đường producer/write path của trường liên quan. Kiểm tra các biến đổi qua nhiều tầng, kể cả cache, job nền và import dữ liệu.

Nếu không có mã producer trong phạm vi được quét, ghi nhận **“chưa xác minh nguồn gốc”**; không mặc nhiên coi đó là trusted.

### Bước 4 — Mô tả ai kiểm soát giá trị và điều kiện để thay đổi

Một phát biểu cụ thể:

> Người dùng có vai trò MEMBER đã đăng nhập có thể chọn sort trong query của GET /api/reports. Giá trị đó được ghép trực tiếp vào SQL ORDER BY tại ReportService và chưa quan sát thấy allowlist trên đường chạy được rà soát.

Một phát biểu thiếu căn cứ:

> Biến sort được đánh dấu tainted nên có lỗ hổng.

Nếu chỉ admin hoặc hệ thống đối tác có thể đổi giá trị, nêu đúng quyền hạn đó và điều kiện cần để tác nhân tấn công thực hiện.

### Bước 5 — Kiểm tra guard theo đúng ngữ cảnh

Hỏi:

- Guard chạy trước sink trên **mọi đường liên quan** hay chỉ một nhánh?
- Giá trị nào được kiểm tra: trước hay sau khi decode, normalize, parse hoặc mapping?
- Kiểm soát có phù hợp sink không: parameter binding cho SQL, allowlist cột, canonical path cho file, encode HTML theo ngữ cảnh, kiểm tra URL/host cho SSRF?
- Có bước biến đổi hoặc ghép chuỗi **sau guard** làm thay đổi nguy cơ không?
- Quyền theo user/tenant được kiểm tra ở đâu nếu sink truy cập tài nguyên?

Không coi một hàm tên validate() hoặc sanitize() là bằng chứng đủ. Hãy đọc nội dung hàm và kiểm tra tính phù hợp với thao tác cuối.

### Bước 6 — Đối chiếu khả năng tiếp cận và điều kiện runtime

Xác định route thực sự được đăng ký, role được phép gọi, feature flag, điều kiện branch, môi trường và quyền của tiến trình. Một source có thể do user chọn nhưng **không đến sink trên đường chạy hiện tại**; một worker chạy dưới quyền hệ thống có thể khiến tác động khác hẳn API web.

Nếu chưa xác minh được nhánh chạy hoặc cấu hình, để trạng thái **cần thêm dữ kiện** thay vì vội loại cảnh báo.

### Bước 7 — Xác minh động an toàn và ghi kết luận

Khi phù hợp, dùng tài khoản thử nghiệm, dữ liệu giả và endpoint staging **đã được cho phép**. Gửi hai giá trị hợp lệ để quan sát server nhận và sử dụng tham số. Đối chiếu response với log hoặc test ở phía server nếu có. Kết luận cần dựa trên cả đường mã và bằng chứng thực tế, nêu rõ giới hạn.

~~~mermaid
flowchart TD
    A[Finding SAST] --> B[Đọc rule và sink]
    B --> C[Lần nguồn về nơi tạo hoặc ghi]
    C --> D{Tác nhân thay đổi được?}
    D -->|Có| E[Kiểm tra guard và đường chạy]
    D -->|Không, có chứng cứ| F[Đánh giá FP theo mục tiêu rule]
    D -->|Chưa rõ| G[Điều tra producer và quyền]
    E --> H[Xác minh bằng code và test có phạm vi]
    H --> I[Phân loại và ghi bằng chứng]
~~~

## 7. Ví dụ xuyên suốt: sort của báo cáo trong Spring

Giả sử frontend chỉ hiển thị hai giá trị sắp xếp, nhưng backend thực hiện:

~~~java
@RestController
class ReportController {
    private final JdbcTemplate jdbcTemplate;

    ReportController(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @GetMapping("/api/reports")
    List<Map<String, Object>> listReports(@RequestParam String sort) {
        String sql = "SELECT id, total FROM reports ORDER BY " + sort;
        return jdbcTemplate.queryForList(sql);
    }
}
~~~

Phân tích:

1. **Source:** sort nhận từ HTTP query. Client có thể chọn giá trị ngay cả khi dropdown chỉ cho hai lựa chọn.
2. **Propagation:** sort được nối vào sql mà không có kiểm soát trong đoạn code.
3. **Sink:** queryForList thực thi câu SQL có phần ORDER BY chịu ảnh hưởng trực tiếp của chuỗi request.
4. **Khả năng chạy:** Cần kiểm tra quyền gọi route, nhánh khác và tài khoản database.
5. **Kết luận:** Có đường user-controlled input tham gia cú pháp SQL, là ứng viên injection cần xử lý; tác động và độ nghiêm trọng cụ thể còn phải được đánh giá.

Với tên cột trong ORDER BY, không thể dùng placeholder SQL thông thường để thay thế tùy ý SQL identifier. Cần ánh xạ lựa chọn client sang tên cột cố định do server quy định:

~~~java
private static final Map<String, String> SORT_COLUMNS = Map.of(
        "recent", "created_at",
        "amount", "total"
);

@GetMapping("/api/reports")
List<Map<String, Object>> listReports(@RequestParam String sort) {
    String column = SORT_COLUMNS.get(sort);
    if (column == null) {
        throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Unsupported sort value");
    }

    String sql = "SELECT id, total FROM reports ORDER BY " + column;
    return jdbcTemplate.queryForList(sql);
}
~~~

**sort vẫn do client kiểm soát**, nhưng column được đưa vào cú pháp SQL chỉ lấy từ hai literal của server. Nếu không có nhánh bypass, allowlist này giúp chặn input tùy ý ở vị trí identifier. Vẫn cần kiểm tra quyền truy cập báo cáo, logic truy vấn và các đường gọi khác.

Ngược lại, nếu sql được ghép chỉ từ hằng số server và không có đường runtime sửa, một rule chỉ tìm phép nối chuỗi có thể tạo cảnh báo rộng hơn điều kiện “SQL injection do input user”.

## 8. Semgrep và CodeQL mô hình nguồn dữ liệu như thế nào?

### 8.1. Pattern cú pháp chưa chứng minh nguồn user

~~~yaml
rules:
  - id: java-jdbc-call-review
    languages: [java]
    severity: INFO
    message: "Rà soát cách xây dựng chuỗi SQL và nguồn dữ liệu."
    pattern: $JDBC.queryForList($SQL)
~~~

Đây là rule tìm lời gọi cụ thể có một đối số, không xác định $SQL được tạo từ đâu và không bao phủ mọi overload hoặc API database. Finding là **vị trí cần review**, chưa phải lỗ hổng.

### 8.2. Minh họa taint rule với HttpServletRequest

~~~yaml
rules:
  - id: java-http-param-to-query-review
    languages: [java]
    mode: taint
    severity: WARNING
    message: >-
      Dữ liệu lấy từ HTTP parameter có thể truyền tới đối số SQL.
      Xác minh ngữ cảnh tạo SQL và parameterization.
    pattern-sources:
      - pattern: $REQ.getParameter(...)
    pattern-sinks:
      - pattern: $JDBC.queryForList($QUERY)
        focus-metavariable: $QUERY
~~~

Đây là **mẫu giảng dạy giới hạn phạm vi**, không phải bộ quy tắc hoàn chỉnh cho SQL injection:

- Source chỉ mô tả lời gọi getParameter; chưa tự bao phủ @RequestParam, @RequestBody, DB, queue hoặc các lớp binding khác.
- Sink chỉ mô tả một dạng queryForList; JDBC, JPA, repository và query builder khác cần mô hình riêng.
- Engine có thể thiếu propagation qua hàm, object hoặc framework; cần tạo fixture và xác minh phiên bản Semgrep đang dùng.
- Taint có thể được dùng như dấu hiệu giá trị đến sink; phải kiểm tra **giá trị nằm trong SQL text hay trong tham số được bind**, không dựa duy nhất vào mũi tên source-to-sink.
- Quy tắc sanitizer/barrier cần chứng minh phù hợp với SQL; không mặc định coi tên phương thức sanitize() là an toàn.

### 8.3. CodeQL và mô hình data flow

CodeQL có khả năng mô tả **source, sink, đường truyền và barrier** qua thư viện truy vấn cho ngôn ngữ được hỗ trợ. Khi kiểm tra finding, cần đọc:

- Node nào được chọn làm nguồn; lý do công cụ coi node đó không tin cậy.
- Từng bước truyền qua biến, field, method, mapper, framework hoặc collection.
- Đối số chính xác ở sink và cách API sử dụng nó.
- Điều kiện sanitizer/barrier nào đã được mô hình hóa hoặc bị bỏ qua.
- Những module, ngôn ngữ, framework hoặc đường truyền async có nằm trong phạm vi analysis hay không.

Một truy vấn CodeQL có thể phát hiện đường mà pattern đơn giản bỏ sót; nó cũng có thể không theo được dữ liệu qua nhiều request, database hoặc queue. **Không suy rằng vệt data flow đầy đủ về mặt nghiệp vụ chỉ vì công cụ hiển thị nhiều bước.**

### 8.4. Tại sao công cụ có thể khác kết quả?

| Nguyên nhân | Hệ quả |
|---|---|
| Pattern tìm lời gọi, taint rule tìm đường truyền | Hai kết quả có mục tiêu khác nhau |
| Rule thiếu source @RequestBody | Bỏ sót dữ liệu client gửi qua JSON |
| Producer queue không thuộc code được scan | Worker trông như chỉ nhận nguồn nội bộ |
| Đánh dấu mọi database read là user-controlled | Có thể tăng FP ở cột chỉ được server tạo |
| Coi mọi validate() là sanitizer | Có thể tạo FN nếu validate không đúng ngữ cảnh |
| Source revision khác bản staging | Không thể gắn kết luận mã với hành vi runtime tương ứng |

## 9. Xác minh thực tế bằng API test và ZAP

Để kiểm tra client có điều khiển tham số hay không, có thể thử **hai giá trị hợp lệ** trên endpoint staging thuộc phạm vi:

~~~http
GET /api/reports?sort=recent HTTP/1.1
Host: app-staging.example.test
Authorization: Bearer <REDACTED_TEST_TOKEN>
~~~

~~~http
GET /api/reports?sort=amount HTTP/1.1
Host: app-staging.example.test
Authorization: Bearer <REDACTED_TEST_TOKEN>
~~~

Nếu kết quả sắp xếp thay đổi, đó là bằng chứng endpoint đã nhận và áp dụng sort. **Nó không tự chứng minh SQL injection.** Có thể thử giá trị ngoài allowlist như sort=unsupported-test để xác minh việc từ chối có kiểm soát, không dùng payload gây thay đổi dữ liệu. Kết hợp với review source để biết giá trị được sử dụng tại sink thế nào.

ZAP hỗ trợ xem cặp **Request/Response**, phương thức, query, body, header, status và chuỗi redirect. Trước khi kết luận, cần loại trừ các tình huống:

- **Redirect:** công cụ theo 302 tới login, sau đó thấy 200 của trang đăng nhập.
- **Proxy/WAF:** request chưa tới controller do gateway chặn.
- **Cache:** phản hồi giống nhau không có nghĩa server bỏ qua tham số.
- **Fallback:** client gửi một giá trị, server thay bằng giá trị mặc định; khả năng client nhập vẫn tồn tại nhưng ảnh hưởng tới sink đã bị giới hạn.
- **Tác vụ bất đồng bộ:** status 202 không chứng minh worker đã dùng giá trị.
- **Phân quyền:** role thử nghiệm không truy cập được route; role khác có thể có quyền.

Không nên thử khai thác trên dữ liệu thật hoặc endpoint chưa được phép để chứng minh user control. Unit/integration test với fixture giả, log đã che bí mật và review mã thường cung cấp bằng chứng chính xác hơn cho những đường xử lý chỉ nằm bên trong worker hoặc database.

## 10. Triage: khi nào cảnh báo đúng, sai hoặc chưa đủ dữ kiện?

| Bằng chứng quan sát | Kết luận phù hợp | Bước tiếp theo |
|---|---|---|
| Giá trị chỉ là hằng số server, không có đường ghi không tin cậy đã xác nhận | Có thể FP nếu rule đòi user-controlled source | Lưu chứng cứ và giả định về quyền sửa cấu hình |
| Dữ liệu do client chọn nhưng không đạt sink trên đường chạy được xem xét | Đường rủi ro chưa được chứng minh ở bối cảnh đó | Kiểm tra branch, role, phiên bản và đường gọi khác |
| Dữ liệu do client chọn, tới sink nhưng guard phù hợp | Source không tin cậy; nguy cơ cụ thể có thể đã được kiểm soát | Xác minh guard và viết test chống hồi quy |
| Dữ liệu do client chọn, tới sink và thiếu kiểm soát | Candidate risk có căn cứ | Đánh giá tác động, ưu tiên sửa, xác minh an toàn |
| Nguồn gần là DB/queue, chưa biết đường ghi | Chưa thể kết luận trusted hay user-controlled | Điều tra producer, schema, quyền ghi |
| Chỉ thấy tool nói “tainted” mà không có vệt/thử nghiệm | Chưa đủ bằng chứng khai thác | Review rule, đường truyền, code và test |

**False positive** phụ thuộc mục tiêu rule. Rule “tìm mọi shell=True” có thể báo đúng cả lệnh cố định; rule “command injection từ dữ liệu user” dùng cùng đoạn mã có thể không thỏa điều kiện nguồn. **Không dùng “không tái hiện được” như lý do duy nhất để đóng false positive** khi còn thiếu quyền, cấu hình hoặc môi trường kiểm thử.

### 10.1. Hồ sơ finding minh họa

~~~yaml
finding_id: SAST-2026-042
tool: Semgrep-or-CodeQL
rule_id: java-http-input-to-sql
source_revision: "<COMMIT_SHA>"
environment: staging
entry_point: "GET /api/reports"
actor: "Authenticated MEMBER"
source:
  location: "ReportController.sort"
  origin: "HTTP query parameter"
  control: "Client chooses a string value"
  evidence: "Controller signature and benign staging requests"
sink:
  operation: "JdbcTemplate.queryForList"
  argument: "SQL text assembled with sort"
guards:
  reviewed: "No allowlist in the reviewed code path"
  pending: "Verify other wrappers and gateway conditions"
runtime:
  observation: "Two allowed sort values produced different ordering"
  limitation: "No exploit payload used"
triage:
  status: "Needs security review"
  owner: "Team reports"
  recommendation: "Map sort to server-owned column allowlist"
~~~

Đây là **dữ liệu minh họa**, không phải finding thật. Hồ sơ thực tế cần ghi rõ môi trường, thời gian, commit, role, bằng chứng code, hạn chế và người chịu trách nhiệm; che bearer token, cookie, PII và bí mật.

## 11. Đưa kiểm chứng nguồn vào CI/CD

| Giai đoạn | Hoạt động | Bằng chứng cần lưu |
|---|---|---|
| Pull request | SAST rule Semgrep/CodeQL và review thay đổi source/sink | Commit, tool/rule version, file và data flow |
| Phát triển rule | Fixture dương/âm cho input thực, hằng số và guard | Kỳ vọng, finding thực tế, giải thích FP/FN |
| Unit/integration | Kiểm tra backend ràng buộc input, quyền và cách gọi sink | Test case, assertion, log đã che dữ liệu nhạy cảm |
| Staging DAST | Quan sát endpoint/role trong phạm vi | Request/response, deployment revision và coverage |
| Triage | Xác minh/khắc phục/suppression có lý do | Owner, quyết định, đường tái hiện và ngày rà soát |

### 11.1. Ví dụ fixture phân biệt nguồn và guard

~~~java
// A: HTTP input đi trực tiếp vào cú pháp SQL.
String chosen = request.getParameter("sort");
String sqlA = "SELECT id FROM reports ORDER BY " + chosen;
jdbcTemplate.queryForList(sqlA);

// B: SQL cố định ở server.
String sqlB = "SELECT id FROM reports ORDER BY created_at";
jdbcTemplate.queryForList(sqlB);

// C: HTTP input được ánh xạ thành literal server cho phép.
String requested = request.getParameter("sort");
String column = "amount".equals(requested) ? "total" : "created_at";
String sqlC = "SELECT id FROM reports ORDER BY " + column;
jdbcTemplate.queryForList(sqlC);
~~~

Với rule cú pháp “báo mọi queryForList”, cả A/B/C đều là trận khớp hợp lệ. Với rule có mục tiêu “HTTP input tham gia SQL không an toàn”, cần có fixture chứng minh khả năng nhận A, loại B theo điều kiện nguồn và phân tích C theo chính sách allowlist được mô hình hỗ trợ. Một kết quả im lặng ở C chưa chứng minh engine hiểu mọi sanitizer.

Trong CI, **0 finding không chứng minh không có input user nguy hiểm**. Có thể rule bỏ sót nguồn JSON, database, message, wrapper, hoặc module chưa được scan. Bắt buộc ghi repo, commit, đường dẫn nguồn, ngôn ngữ, quy tắc, khoảng trống phân tích và môi trường tương ứng.

## 12. Bài thực hành: ai thật sự kiểm soát giá trị?

Đối với từng tình huống dưới đây, hãy xác định **source trực tiếp, nguồn gốc cuối, tác nhân có thể thay đổi, sink, kiểm soát đã có, bằng chứng cần bổ sung và triage tạm thời**.

### Tình huống A — Header tự xưng nội bộ

~~~java
String path = request.getHeader("X-Export-Path");
Files.writeString(exportRoot.resolve(path), reportData);
~~~

**Câu hỏi:** Tên X-Export-Path có biến header thành trusted không? Nếu backend chạy sau reverse proxy, cần xác minh điều gì?

### Tình huống B — Hằng số server

~~~java
String name = "summary.csv";
Files.writeString(exportRoot.resolve(name), reportData);
~~~

**Câu hỏi:** Có bằng chứng nào rằng client có thể đổi name không? Nếu scanner chỉ tìm resolve + writeString thì finding mang ý nghĩa gì?

### Tình huống C — Giá trị đọc từ database

~~~java
String stored = documentRepository.findNameById(documentId);
Files.writeString(exportRoot.resolve(stored), reportData);
~~~

**Câu hỏi:** documentId từ @PathVariable có tự chứng minh stored do user chọn không? Phải truy những đường ghi nào?

### Tình huống D — Input có ánh xạ allowlist

~~~java
String requested = request.getParameter("sort");
String column = "amount".equals(requested) ? "total" : "created_at";
String sql = "SELECT id FROM reports ORDER BY " + column;
jdbcTemplate.queryForList(sql);
~~~

**Câu hỏi:** requested có còn user-controlled không? Dữ liệu nào thực sự tham gia cú pháp SQL? Tại sao nguy cơ khác nối trực tiếp requested?

### Gợi ý đáp án

1. **A:** Header client thường có thể đặt tùy ý. Cần xác minh proxy loại bỏ/ghi đè header từ client, không có đường đi bỏ qua proxy, cách giới hạn Path và quyền ghi. Tên “internal” không phải chứng thực.
2. **B:** Theo đoạn mã, name là hằng số. Nếu không có đường thay đổi giá trị khác, không có bằng chứng user-controlled source. Rule tìm lời gọi vẫn có thể đúng theo mục tiêu rộng, nhưng không chứng minh path traversal từ input.
3. **C:** ID do client chọn không có nghĩa tên file do client chọn. Cần xem nguồn ghi tên: upload, admin, migration, producer message, quá trình tạo UUID server; đồng thời kiểm tra quyền theo ID/tenant.
4. **D:** requested vẫn do client cung cấp, nhưng column nhận một trong hai literal server. Nếu không có nhánh bỏ qua kiểm tra, đây là kiểm soát phù hợp cho SQL identifier; vẫn phải xem quyền đọc báo cáo và logic khác.

**Tiêu chí hoàn thành:** Mỗi kết luận phải nêu rõ **ai kiểm soát, qua đường nào, dữ liệu tới sink ra sao, guard nào được chứng minh, còn điều kiện nào chưa rõ**. Thiết kế thêm tối thiểu một test dương và một test âm an toàn cho giả thuyết.

## 13. Checklist trước khi đóng finding

- [ ] Đọc đúng rule: pattern cú pháp hay vệt data flow/taint?
- [ ] Xác định sink và **đối số nhạy cảm cụ thể**.
- [ ] Lần source qua controller, service, DB, queue, file hoặc API về nơi tạo/ghi ban đầu.
- [ ] Mô tả tác nhân, quyền hạn và điều kiện để họ thay đổi giá trị.
- [ ] Phân biệt danh tính đã xác minh, dữ liệu do user chọn và quyền truy cập tài nguyên.
- [ ] Xem guard/allowlist/sanitization theo đúng sink, thứ tự và nhánh thực thi.
- [ ] Xác minh khả năng tiếp cận endpoint, feature flag và cấu hình runtime liên quan.
- [ ] Đối chiếu commit phân tích với bản triển khai nếu dùng DAST.
- [ ] Lưu bằng chứng source-to-sink, test an toàn, giới hạn và phần chưa xác minh.
- [ ] Ghi quyết định confirmed, false positive, accepted risk hoặc unresolved có owner và lý do.
- [ ] Duy trì fixture và thông tin phiên bản rule/tool để tránh lỗi tái xuất hiện trong CI/CD.

## Tổng kết

Kiểm chứng SAST cần đi xa hơn nhãn “tainted” hay tên một API nhạy cảm. Phải lần ngược dữ liệu đến nơi nó được tạo/ghi, xác định **tác nhân nào có thể quyết định giá trị**, quyền hạn của họ, đường đi tới sink và kiểm soát đã thực thi. Trong Java/Spring, input trực tiếp từ HTTP khá dễ nhận biết; dữ liệu qua database, queue, tệp, token và cấu hình đòi hỏi kiểm tra ranh giới tin cậy sâu hơn. Semgrep, CodeQL, review mã và ZAP cung cấp những loại bằng chứng bổ sung; kết hợp chúng đúng phạm vi giúp xác minh nguy cơ thật, xử lý cảnh báo sai có căn cứ và nâng chất lượng kiểm tra trong CI/CD.

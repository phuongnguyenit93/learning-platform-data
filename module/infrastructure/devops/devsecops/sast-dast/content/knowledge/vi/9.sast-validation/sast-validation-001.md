# Đọc vị trí cảnh báo, dấu vết dữ liệu và ngữ cảnh gọi hàm

## Mục tiêu bài học

Một công cụ SAST có thể báo rằng một dòng mã chứa nguy cơ SQL injection, command injection hoặc truy cập tệp không an toàn. Tuy nhiên, **một dòng được đánh dấu không đủ để kết luận lỗ hổng có thể khai thác**. Người kiểm chứng phải biết đoạn mã thuộc phiên bản nào, đầu vào đến từ đâu, dữ liệu đã đi qua những hàm nào, các điều kiện nào quyết định đường chạy và lời gọi nhạy cảm thực sự sử dụng dữ liệu ra sao.

Trong module **DEVSECOPS_SAST_DAST**, bài học thuộc chương **Kiểm chứng SAST** và tập trung vào việc đọc kết quả từ **Semgrep** và **CodeQL**. Kiểm thử động bằng **OWASP ZAP** có thể bổ sung bằng chứng hành vi trên ứng dụng đang chạy, nhưng không thay thế việc phân tích ngữ cảnh mã nguồn.

Sau bài học, bạn có thể:

- Đọc đúng **rule ID, vị trí tệp/dòng/cột, commit, thông điệp và mức độ** trong một finding.
- Phân biệt vị trí scanner đánh dấu với **nguồn dữ liệu (source)**, các bước **lan truyền (propagation)** và **đích nhạy cảm (sink)**.
- Theo dõi luồng dữ liệu qua controller, service, repository, helper và lời gọi liên hàm.
- Phân tích đường gọi hàm, điều kiện rẽ nhánh, ràng buộc truy cập và các biện pháp xử lý dữ liệu.
- Xác minh một cảnh báo thật, cảnh báo sai hoặc kết quả chưa đủ bằng chứng mà không đoán từ nhãn severity.
- Lưu bằng chứng triage và kiểm tra lại trên đúng phiên bản sau khi sửa.

## 1. Bắt đầu từ finding, không bắt đầu từ nhãn High

Một finding SAST thường chứa nhiều thông tin hơn một đoạn mã được tô màu. Trước khi nghiên cứu chi tiết, cần xác định **công cụ đã kiểm tra đúng mã nguồn và đúng phạm vi chưa**.

| Trường | Ý nghĩa | Câu hỏi khi đọc |
| --- | --- | --- |
| Công cụ và phiên bản | Semgrep, CodeQL, engine và bộ quy tắc | Kết quả có thể tái lập với cấu hình nào? |
| Rule ID / tên quy tắc | Logic phát hiện được kích hoạt | Rule tìm API rủi ro hay tìm đường dữ liệu từ source đến sink? |
| Severity / precision / confidence | Đánh giá ban đầu theo quy tắc | Đây là thuộc tính của rule hay mức rủi ro đã xác minh? |
| Repository, commit và branch | Trạng thái mã được kiểm tra | Dòng mã báo lỗi có còn trong bản triển khai hiện tại không? |
| File path, start line/end line, column | Vị trí mà scanner muốn người đọc chú ý | Đây là source, sink, lời gọi trung gian hay chỉ điểm đánh dấu? |
| Message và metadata | Mô tả điều kiện, CWE, hướng xử lý | Điều kiện nào đã được công cụ chứng minh, điều kiện nào mới là giả định? |
| Dataflow trace / related locations | Các bước dẫn từ source tới sink, nếu rule và engine hỗ trợ | Có đường truyền dữ liệu khả thi qua các hàm hay không? |
| Scan status và coverage | Tệp/ngôn ngữ đã quét, lỗi parse, build và timeout | Không thấy finding có phải vì phần mã đó không được phân tích? |

**Ví dụ bản ghi khái niệm** (dữ liệu giả định, không phải kết quả thật của một lần chạy):

~~~yaml
finding:
  tool: CodeQL
  rule_id: java/sql-injection-example
  repository: team/customer-service
  commit: abc1234
  location:
    file: src/main/java/example/UserRepository.java
    line: 23
  message: "Dữ liệu không tin cậy có thể ảnh hưởng đến SQL query"
  severity_from_rule: high
  trace:
    source: "UserController.lookup(email)"
    via: "UserService.lookup(email)"
    sink: "Statement.executeQuery(sql)"
  triage_status: needs-review
~~~

Những định danh và số dòng trong ví dụ dùng để minh họa cách đọc báo cáo. **Không lấy dòng 23 trong một báo cáo cũ để mở trực tiếp trên nhánh chính hiện tại**: mã có thể đã được chèn, xóa hoặc đổi vị trí. Hãy checkout đúng commit hoặc sử dụng chức năng mở mã theo revision của công cụ quản lý source.

## 2. Đọc vị trí cảnh báo cho đúng

### 2.1. File path phải gắn với revision và đơn vị build

Một dự án có thể có nhiều tệp tên giống nhau như UserRepository.java trong các module khác nhau. Vì vậy, cần đọc:

1. Đường dẫn **tính từ gốc repository** hoặc artifact được phân tích.
2. Commit SHA, nhánh và thời gian thực hiện quét.
3. Module hoặc package chứa mã: ứng dụng runtime, bộ kiểm thử, thư viện dùng chung, generated code hay mẫu minh họa.
4. Đường build/deploy liên quan: đoạn mã có được đóng gói vào dịch vụ thực tế không?
5. Tệp được quét có cùng nội dung với tệp đang review hay đã bị formatter hoặc code generation thay đổi?

Đường dẫn tương đối trong artifact SARIF có thể cần được giải quyết theo cấu hình của runner và source root. Tên đường dẫn xuất hiện trong báo cáo chưa chắc là đường dẫn trên máy của người đọc.

### 2.2. Dòng/cột đánh dấu có thể là vị trí sink

Trong truy vấn SAST kiểm tra luồng dữ liệu, scanner thường đặt **vị trí chính** ở API nhạy cảm, nơi dùng đầu vào không tin cậy. Ví dụ:

~~~java
String sql = "SELECT id FROM users WHERE email = '" + email + "'";
Statement statement = connection.createStatement();
ResultSet result = statement.executeQuery(sql);  // Vị trí finding có thể ở đây
~~~

Tuy nhiên, rủi ro bắt đầu từ nơi biến email nhận dữ liệu, không chỉ ở executeQuery. Scanner khác hoặc rule khác có thể đánh dấu phép nối chuỗi, toàn bộ biểu thức hoặc lời gọi tạo Statement. **Vị trí chính là chỗ để bắt đầu đọc, chưa chắc là nguyên nhân gốc.**

Chú ý thêm:

- **startLine/endLine** biểu diễn vùng được báo; lỗi có thể trải qua nhiều dòng.
- **startColumn/endColumn** hữu ích khi một dòng có nhiều lời gọi; đừng giả định mọi chỉ số dùng cùng quy ước nếu nguồn báo cáo khác nhau.
- **Snippet** giúp định vị, nhưng có thể bị cắt ngắn; phải mở cả hàm và các hàm gọi.
- **Related locations** có thể chứa source, dữ liệu dẫn truyền hoặc vị trí tham chiếu; kiểm tra ý nghĩa từng nhãn.
- **Code generated** hoặc file transpiled cần đối chiếu với mã nguồn gốc trước khi chọn nơi sửa.

### 2.3. Phân biệt finding mới, cũ và trùng

Hai công cụ có thể báo cùng sink nhưng dùng rule ID khác nhau. Một rule cũng có thể báo nhiều đường dữ liệu khác nhau tới cùng sink. Vì vậy:

- So sánh theo **nguyên nhân gốc, đường dữ liệu và vị trí mã**, không gộp chỉ theo CWE.
- Xác minh bản sửa, commit và baseline trước khi kết luận một finding là mới.
- Nếu báo cáo có fingerprint, dùng như một tín hiệu hỗ trợ đối chiếu; fingerprint không phải bằng chứng hai finding luôn cùng một lỗi.
- Khi gộp cảnh báo Semgrep và CodeQL vào cùng ticket, giữ cả hai nguồn bằng chứng để có thể tái kiểm tra.

## 3. Ba khái niệm tạo nên dấu vết dữ liệu

**Source** là nơi dữ liệu có thể không đáng tin; **propagation** là các bước truyền/biến đổi dữ liệu; **sink** là thao tác nhạy cảm mà dữ liệu đó có thể ảnh hưởng.

~~~mermaid
flowchart LR
  S["Source: tham số HTTP"] --> C["Controller"]
  C --> V["Service: truyền/biến đổi"]
  V --> R["Repository: nối chuỗi query"]
  R --> K["Sink: thực thi SQL"]
  K --> F["Finding cần xác minh"]
~~~

| Thành phần | Ví dụ trong ứng dụng | Câu hỏi cần hỏi |
| --- | --- | --- |
| Source | @RequestParam, @RequestBody, header, queue event, dữ liệu nhập từ tệp | Ai có thể quyết định giá trị? Có biện pháp tin cậy hợp lệ trước khi sử dụng không? |
| Propagation | Gán biến, truyền tham số, trả kết quả, StringBuilder, DTO, mapper | Dữ liệu có giữ nguyên hay đã được biến đổi? Có đường nào khác gọi hàm không? |
| Sink | Statement.executeQuery, ProcessBuilder shell, ghi đường dẫn tệp, xuất HTML | API diễn giải dữ liệu thành lệnh, truy vấn hay nội dung trong ngữ cảnh nào? |
| Sanitizer / barrier | PreparedStatement với tham số, mã hóa đầu ra theo ngữ cảnh, allowlist đúng nghiệp vụ | Biện pháp có bảo vệ **đúng sink** và được áp dụng trước sink không? |

**Dấu vết dữ liệu do SAST tạo ra là mô hình phân tích**, không phải log cho thấy request thực tế đã đi qua mọi dòng trong production. Có thể tồn tại các đường chạy phụ thuộc cấu hình, điều kiện nghiệp vụ hoặc quyền truy cập mà mô hình chưa biết.

### 3.1. Source không chỉ có trong controller

Trong hệ thống Spring, source thường là tham số HTTP qua @RequestParam, @PathVariable, @RequestBody hoặc Servlet API. Nhưng dữ liệu không tin cậy cũng có thể đến từ:

- Nội dung webhook hoặc event từ message queue.
- File upload, object storage hoặc tài liệu được nhập.
- Database chứa dữ liệu từng được người dùng ghi vào trước đó (*second-order injection*).
- Biến môi trường hoặc file cấu hình do quy trình bên ngoài có thể thay đổi.
- Header do proxy chuyển tiếp nhưng chưa được thiết lập ranh giới tin cậy phù hợp.

Một rule chỉ mô hình hóa request.getParameter có thể bỏ sót @RequestBody hoặc queue. Khi thiếu source trong báo cáo, xem liệu rule không hỗ trợ, dữ liệu được coi là tin cậy hay đường đó thực sự không tiếp cận được.

### 3.2. Biến đổi dữ liệu không đồng nghĩa với khử nguy cơ

Các phép trim, toLowerCase, URL decode, Base64 decode, nối chuỗi hoặc chuyển kiểu **không tự động là sanitizer**. Ngay cả một regex kiểm tra định dạng cũng phải được đánh giá theo sink cụ thể.

Ví dụ:

- **HTML escaping** hỗ trợ chống một số trường hợp HTML injection/XSS; không phải bảo vệ SQL.
- **Tham số hóa SQL** tách dữ liệu khỏi cấu trúc truy vấn; thường là biện pháp phù hợp cho giá trị SQL.
- **Danh sách đối số với ProcessBuilder không gọi shell** loại bỏ diễn giải qua shell nhưng vẫn cần xét option injection của chương trình đích.
- **Allowlist cột, bảng hoặc tên lệnh** phải được quyết định bởi server nếu người dùng được chọn một phần cấu trúc lệnh/truy vấn mà prepared statement không thể tham số hóa.

### 3.3. Phân biệt dataflow và control flow

- **Dataflow** trả lời: dữ liệu từ A có thể đến B theo những phép truyền nào?
- **Control flow** trả lời: khi nào câu lệnh hoặc nhánh chương trình được thực thi?
- **Call graph** biểu diễn những lời gọi hàm/phương thức có thể xảy ra.

Ba mô hình liên hệ với nhau nhưng **không phải một**. Có đường truyền dữ liệu theo phân tích tĩnh nhưng điều kiện rẽ nhánh không thể đồng thời đúng trong cấu hình thực tế. Ngược lại, một lời gọi xuất hiện trong call graph chưa chứng minh đầu vào không tin cậy đi tới sink.

## 4. Ví dụ xuyên hàm trong Java/Spring

Giả sử một ứng dụng tra cứu người dùng theo email. Đoạn dưới đây cố ý sử dụng cách tạo SQL không an toàn để minh họa cách đọc finding, **không nên dùng trong hệ thống thật**:

~~~java
// UserController.java
@RestController
class UserController {
    private final UserService service;

    UserController(UserService service) {
        this.service = service;
    }

    @GetMapping("/users/lookup")
    List<String> lookup(@RequestParam String email) throws SQLException {
        // SOURCE: client có thể quyết định giá trị email
        return service.lookupByEmail(email);
    }
}

// UserService.java
@Service
class UserService {
    private final UserRepository repository;

    UserService(UserRepository repository) {
        this.repository = repository;
    }

    List<String> lookupByEmail(String email) throws SQLException {
        // PROPAGATION: truyền email sang repository
        return repository.findByEmail(email);
    }
}

// UserRepository.java
@Repository
class UserRepository {
    private final DataSource dataSource;

    UserRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    List<String> findByEmail(String email) throws SQLException {
        // PROPAGATION: ghép input vào cấu trúc SQL
        String sql = "SELECT id FROM users WHERE email = '" + email + "'";
        List<String> ids = new ArrayList<>();
        try (Connection con = dataSource.getConnection();
             Statement stmt = con.createStatement();
             ResultSet rs = stmt.executeQuery(sql)) { // SINK
            while (rs.next()) {
                ids.add(rs.getString("id"));
            }
        }
        return ids;
    }
}
~~~

Ví dụ cố ý lược bỏ import và các thành phần cấu hình ứng dụng để tập trung vào dấu vết dữ liệu. Tùy cấu hình source code và phiên bản framework, một engine SAST có thể hiển thị số bước trung gian khác nhau.

### 4.1. Đọc dấu vết từ source tới sink

| Bước | Vị trí trong ví dụ | Vì sao quan trọng |
| --- | --- | --- |
| 1 | UserController.lookup(@RequestParam String email) | Nguồn dữ liệu HTTP có thể do client kiểm soát |
| 2 | service.lookupByEmail(email) | Controller chuyển giá trị sang service |
| 3 | repository.findByEmail(email) | Service tiếp tục chuyển cùng giá trị |
| 4 | String sql = "...'" + email + "'" | Giá trị trở thành một phần cấu trúc SQL |
| 5 | stmt.executeQuery(sql) | Database thực thi câu SQL đã được xây dựng |

Nếu scanner đánh dấu dòng **executeQuery**, không nên chỉ tìm cách thay lời gọi đó để dập cảnh báo. **Nguyên nhân gốc là ghép đầu vào vào SQL**. Bản sửa phải ngăn dữ liệu ảnh hưởng đến cấu trúc truy vấn.

### 4.2. Kiểm tra ngữ cảnh gọi hàm

Đọc ngược và đọc xuôi từ finding:

1. **Ai gọi hàm này?** Tìm caller của findByEmail, bao gồm controller, scheduled job, message handler và test.
2. **Tham số nào đưa vào?** Có biến email nào khác đến từ cấu hình nội bộ hoặc tham số không tin cậy không?
3. **Có đường đi xuyên interface/proxy không?** Spring có thể gọi qua interface, dependency injection, AOP hoặc bean; tìm implementation thực tế.
4. **Hàm được gọi trong điều kiện nào?** Có ràng buộc feature flag, môi trường, role, authorization hoặc nhánh nghiệp vụ không?
5. **Dữ liệu có bị biến đổi không?** Xem helper/mapper/validator trước khi tới SQL.
6. **Sink thực chất làm gì?** API có thực sự thực thi SQL thô, hay framework dùng tham số hóa phía dưới?
7. **Có cách gọi khác né qua kiểm tra không?** Một path có authz không có nghĩa mọi caller đều được bảo vệ.

**Ngữ cảnh gọi hàm** đặc biệt quan trọng khi scanner chỉ hiển thị một đoạn đường đi. Một helper có thể được gọi từ ba nguồn: REST công khai, job nội bộ và test fixture. Không thể lấy đặc tính của một caller làm đại diện cho tất cả.

### 4.3. Bản sửa để so sánh đường đi

~~~java
List<String> findByEmail(String email) throws SQLException {
    String sql = "SELECT id FROM users WHERE email = ?";
    List<String> ids = new ArrayList<>();
    try (Connection con = dataSource.getConnection();
         PreparedStatement stmt = con.prepareStatement(sql)) {
        stmt.setString(1, email);
        try (ResultSet rs = stmt.executeQuery()) {
            while (rs.next()) {
                ids.add(rs.getString("id"));
            }
        }
    }
    return ids;
}
~~~

Trong bản sửa, cấu trúc truy vấn được xác định trước và giá trị email được gắn bằng **PreparedStatement.setString**. Dữ liệu được xử lý như một tham số, không trở thành cú pháp SQL. Cần kiểm thử kết quả bình thường, giá trị không hợp lệ và các đường gọi liên quan.

**Lưu ý:** chỉ đổi Statement thành PreparedStatement nhưng vẫn nối email vào chuỗi SQL trước khi prepare **không giải quyết nguyên nhân gốc**.

## 5. Dấu vết trong Semgrep và CodeQL

### 5.1. Semgrep: match đơn giản khác với kết quả taint

Một quy tắc Semgrep theo mẫu có thể tìm:

~~~java
stmt.executeQuery(sql);
~~~

Rule kiểu này xác định một API hoặc cú pháp đáng xem xét; nó có thể báo cả truy vấn cố định và truy vấn nguy hiểm. **Không nên đọc finding kiểu pattern như thể đã có bằng chứng dữ liệu từ client đi tới sink**.

Với quy tắc **taint** được cấu hình phù hợp, Semgrep có thể theo dõi source và sink; hình thức hiển thị trace phụ thuộc ngôn ngữ, engine, phiên bản, loại rule và định dạng báo cáo. Người đọc cần kiểm tra:

- Rule có khai báo source nào và sink nào?
- Có hỗ trợ propagation qua các hàm/lớp đang xét không?
- Có sanitizer/barrier nào được mô hình hóa không?
- Finding đưa ra những dòng truyền dữ liệu nào? Có thiếu bước do giới hạn phân tích không?
- Lời gọi có ở file mà scanner đã thực sự phân tích không?

Một match ở sink kèm một chuỗi metavariable **không tự động có nghĩa Semgrep đã chứng minh toàn bộ đường đi của dữ liệu**. Phải nhìn loại rule và thông tin trace thật.

### 5.2. CodeQL: đường đi từ source tới sink

Với các truy vấn **path-problem** được thiết kế để theo dõi luồng dữ liệu, CodeQL có thể báo một vị trí sink kèm các bước dẫn từ nguồn tới đích trong code. Cách hiển thị có thể khác giữa giao diện GitHub Code Scanning, SARIF và CLI.

Khi đọc đường đi, kiểm tra:

1. **Source** được truy vấn định nghĩa như thế nào (HTTP parameter, file, queue...)?
2. **Sink** được truy vấn coi là thao tác nào và API thực tế có đúng ngữ cảnh không?
3. Các bước có đi qua biến, field, method return, callback hoặc helper nào?
4. Có nhánh thực thi, điều kiện ủy quyền hoặc sanitizer nào chưa được mô hình hóa?
5. Truy vấn có cung cấp một **đường đi tiềm năng** hay chứng cứ runtime? Đa số báo cáo SAST là kết quả phân tích tĩnh.
6. Các file của source/sink có được build/trích xuất đầy đủ vào CodeQL database không?

CodeQL không thể mặc định biết mọi framework tự định nghĩa, bean dynamic, code qua reflection hoặc logic cấu hình lúc chạy. Vì vậy cần kiểm tra trực tiếp mã và môi trường.

### 5.3. SARIF: cách tìm thông tin trong báo cáo chuẩn hóa

Nhiều công cụ và nền tảng CI/CD trao đổi kết quả SAST bằng **SARIF (Static Analysis Results Interchange Format)**. Trong SARIF 2.1.0, các trường thường hữu ích:

| Vị trí trong báo cáo | Công dụng |
| --- | --- |
| runs[].tool.driver | Tên công cụ, phiên bản và quy tắc |
| runs[].results[].ruleId | Rule tạo finding |
| runs[].results[].level | Mức kết quả trong định dạng báo cáo (ví dụ warning, error) |
| runs[].results[].message.text | Thông điệp hiển thị |
| runs[].results[].locations[] | Vị trí chính của finding |
| physicalLocation.artifactLocation.uri | URI/tệp chứa đoạn mã |
| physicalLocation.region.startLine | Dòng bắt đầu |
| runs[].results[].codeFlows[] | Dấu vết luồng, **nếu công cụ xuất ra** |
| threadFlows[].locations[] | Các vị trí từng bước trên một luồng, **nếu có** |
| fingerprints, partialFingerprints, baselineState | Tín hiệu đối chiếu finding qua các lần quét, khi được cung cấp |

Một kết quả **không có codeFlows** chưa chắc quét sai. Có thể vì quy tắc chỉ tìm mẫu, truy vấn không xuất path hoặc tính năng/định dạng báo cáo không chứa trace.

Ví dụ SARIF **rút gọn và giả định**:

~~~json
{
  "version": "2.1.0",
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "runs": [
    {
      "tool": {"driver": {"name": "ExampleSAST"}},
      "results": [
        {
          "ruleId": "demo/java/sql-concatenation",
          "level": "warning",
          "message": {"text": "Review SQL built from untrusted input"},
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/UserRepository.java"
                },
                "region": {"startLine": 23}
              }
            }
          ]
        }
      ]
    }
  ]
}
~~~

Ví dụ nhằm minh họa **cách đọc trường**, không khẳng định một scanner thực tế xuất đúng nội dung này hay đã chứng minh SQL injection. Những công cụ xuất luồng dữ liệu có thể bổ sung codeFlows, nhưng không phải finding nào cũng chứa phần ấy.

## 6. Đọc ngữ cảnh gọi hàm theo một quy trình nhất quán

Khi mở một finding, nên đọc **ba vòng ngữ cảnh** thay vì chỉ đọc ba dòng quanh cảnh báo.

### Vòng 1 — Ngữ cảnh cục bộ tại vị trí báo lỗi

Xác định tên class, method, tham số, biến được sử dụng, cách xây dựng biểu thức và API tại dòng báo lỗi. Đọc đủ khối try/catch, if, for, callback hoặc lambda liên quan.

Các câu hỏi hữu ích:

- Dòng này thực sự có thể chạy không hay nằm trong nhánh đã bị loại?
- Biến có thể null/rỗng hoặc đã đổi kiểu không?
- Tên method có bị overload, override hoặc dispatch tới implementation khác không?
- Có thao tác chuyển đổi dữ liệu, mã hóa hoặc xác thực ngay trước sink không?
- Có ràng buộc của ORM/query builder khiến cú pháp hoạt động khác cách nhìn từ chuỗi không?

### Vòng 2 — Ngữ cảnh liên hàm

Đi theo caller và callee:

- **Caller:** ai truyền dữ liệu vào hàm?
- **Callee:** hàm được gọi tiếp theo làm gì?
- **Return value:** một dữ liệu có thể đi ngược lên caller hoặc sang helper khác không?
- **Field/state:** có dữ liệu lưu ở object, cache hoặc biến chia sẻ không?
- **Exception/fallback:** khi validation lỗi, luồng có bỏ qua hay tiếp tục đến sink qua nhánh khác?
- **Interface/DI:** chương trình gọi bản cài đặt nào trong cấu hình được triển khai?

Một call trace có thể thiếu các bước trung gian do tối ưu mô hình. Khi thấy một cạnh đi từ service thẳng tới repository, hãy xem method thực tế nếu vấn đề liên quan sanitizer hoặc điều kiện rẽ nhánh nằm trong khoảng đó.

### Vòng 3 — Ngữ cảnh hệ thống và triển khai

Sau khi biết đường mã, kiểm tra khả năng tiếp cận:

- Endpoint có được publish qua gateway không?
- Có yêu cầu xác thực, **phân quyền** hay giới hạn theo tenant không?
- Function được gọi bởi request của người dùng, webhook hay batch job?
- Mã tồn tại trong artifact và environment nào?
- Có tính năng chỉ bật bởi feature flag hoặc cấu hình riêng không?
- Hệ thống xử lý dữ liệu gì và tài khoản thực thi có quyền nào?
- Có biện pháp bảo vệ ở lớp khác? Độ tin cậy của biện pháp ấy đã được xác minh chưa?

Các kiểm soát này giúp đánh giá **khả năng khai thác và mức ưu tiên**. Không coi việc endpoint có xác thực là bằng chứng duy nhất để đóng một cảnh báo injection, vì tài khoản có đặc quyền thấp hoặc bị chiếm quyền vẫn có thể gửi dữ liệu không tin cậy.

## 7. Đánh giá một trace có thực sự hợp lý không

SAST có thể tạo đường đi tiềm năng trên cơ sở tĩnh. Dùng ma trận sau để tìm những chỗ cần xác minh:

| Giả định của trace | Tình huống cần kiểm tra | Hành động |
| --- | --- | --- |
| Dữ liệu đầu vào do bên ngoài kiểm soát | Giá trị thực ra chỉ đến từ enum do server quyết định | Kiểm tra tất cả caller và điểm gán giá trị |
| Dữ liệu còn nguyên đến sink | Có bước chuẩn hóa/giới hạn đúng ngữ cảnh | Đọc implementation và test của sanitizer |
| Hàm được gọi trong runtime | Chỉ nằm ở test fixture hoặc code không đóng gói | Xem build artifact và đường deploy |
| Hai nhánh có thể nối với nhau | Điều kiện mutually exclusive trong cấu hình thực tế | Đọc điều kiện, feature flag và trạng thái ảnh hưởng |
| Cùng một method luôn dùng cùng implementation | Spring DI chọn bean khác theo profile | Xác định bean và profile thực tế |
| Sink thực thi câu lệnh được nối | Framework có thể tham số hóa hoặc escape tại lớp bên dưới | Xác minh API và SQL thực tế, không suy từ tên hàm |
| Input qua wrapper có thể ảnh hưởng sink | Wrapper có thể kiểm tra allowlist hoặc thay giá trị | Kiểm tra code wrapper, test và toàn bộ đường gọi |

### False positive không đồng nghĩa với rủi ro thấp

- **False positive:** rule nói có một điều kiện nguy hiểm nhưng bằng chứng cho thấy điều kiện ấy không đúng trong phạm vi và phiên bản xét.
- **True positive, rủi ro thấp:** rule phát hiện đúng hành vi; nguy cơ có thật nhưng bị giới hạn bởi phạm vi, quyền hoặc tài sản ít nhạy cảm.
- **Needs information:** chưa đủ dữ liệu để chứng minh hoặc bác bỏ điều kiện.
- **Duplicate:** hai kết quả cùng nói về một nguyên nhân gốc; vẫn giữ dấu vết của từng công cụ.
- **Risk accepted:** lỗ hổng được xác nhận nhưng chủ sở hữu rủi ro có thẩm quyền chấp nhận theo điều kiện và thời hạn.

Ví dụ, một rule chỉ nhằm **phát hiện việc sử dụng Statement** có thể match chính xác mã dùng Statement với SQL cố định. Không có SQL injection đã xác nhận, nhưng finding **không phải false positive theo ý nghĩa rule chỉ tìm API**. Tránh nhập nhằng giữa “rule match đúng” và “lỗ hổng đã xác nhận”.

## 8. Quy trình triage từ báo cáo đến kết luận

~~~mermaid
flowchart TD
  A["Nhận finding SAST"] --> B["Xác minh tool, rule, commit, phạm vi và vị trí"]
  B --> C["Mở mã và xác nhận source / sink"]
  C --> D["Theo dataflow và các hàm gọi"]
  D --> E["Xác minh điều kiện, sanitizer, quyền và runtime"]
  E --> F{"Đủ bằng chứng?"}
  F -->|Chưa| G["Needs information: ghi phần cần làm rõ"]
  G --> D
  F -->|Có| H{"Điều kiện lỗi tồn tại?"}
  H -->|Không| I["False positive: lưu bằng chứng"]
  H -->|Có| J["Đánh giá rủi ro và giao người sửa"]
  J --> K["Sửa nguyên nhân, kiểm thử hồi quy"]
  K --> L["Chạy lại SAST và xác minh"]
  L -->|Chưa đạt| K
  L -->|Đạt| M["Đóng với commit và bằng chứng"]
~~~

Một quy trình khả dụng:

1. **Kiểm tra báo cáo:** tool/rule version, commit, module và trạng thái quét.
2. **Định vị:** mở đúng file/dòng, ghi rõ vùng mã và method chứa sink.
3. **Tìm nguồn:** trace ngược tới request hoặc nguồn được quy tắc định nghĩa.
4. **Theo dữ liệu:** đọc biến đổi, wrapper, helper, return và các nhánh có thể chạy.
5. **Đánh giá ngữ cảnh:** ràng buộc framework, quyền truy cập, build/deploy và biện pháp xử lý an toàn.
6. **Ra kết luận có căn cứ:** true positive, false positive, duplicate hoặc needs information.
7. **Ưu tiên và giao xử lý:** xét khả năng khai thác, tác động và tài sản; ghi owner và hạn.
8. **Xác minh bản sửa:** kiểm tra nguyên nhân gốc, test hồi quy và chạy lại rule trên commit đã sửa.
9. **Đóng có truy vết:** lưu kết quả, lý do, ngoại lệ nếu có và tình trạng độ phủ.

### Mẫu phiếu kiểm chứng

~~~yaml
finding_id: SAST-EXAMPLE-051
status: confirmed
tool: CodeQL
rule: "query-id-from-report"
source_revision: "abc1234"
affected_component: customer-service
primary_location: "UserRepository.java:23"
source: "UserController.lookup(@RequestParam email)"
path:
  - "Controller.lookup -> Service.lookupByEmail"
  - "Service.lookupByEmail -> Repository.findByEmail"
sink: "Statement.executeQuery(sql)"
context:
  reachable: "requires confirmation from routing and authz review"
  sanitizer: "none observed before SQL concatenation"
  runtime: "confirm affected build and deployment"
decision: "Confirmed unsafe SQL construction in reviewed path"
owner: customer-service-team
fix: "Use PreparedStatement and setString"
retest: "Run SAST and integration tests on the fixed commit"
evidence: "Link to access-controlled report; no secrets"
~~~

Đây là **mẫu ghi chép**, chưa phải trạng thái xác minh cho một hệ thống thật. Nếu chưa kiểm tra điều kiện tiếp cận, cần ghi rủi ro và độ chắc chắn tương ứng, tránh tuyên bố rằng mọi người dùng đều có thể khai thác.

## 9. Phối hợp kiểm thử tĩnh và động khi cần

Semgrep và CodeQL tìm bằng chứng trong **mã nguồn**. DAST như OWASP ZAP kiểm tra **hành vi ứng dụng đang chạy** qua điểm vào HTTP. Với cùng một finding, chúng có các vai trò khác nhau:

| Mục đích | SAST Semgrep/CodeQL | DAST ZAP / kiểm thử tích hợp |
| --- | --- | --- |
| Xác định nơi code xây dựng SQL không an toàn | Có thể tìm cú pháp/luồng dữ liệu | Không trực tiếp quan sát câu SQL trong source |
| Theo dõi controller → service → repository | Tùy rule và engine có thể có trace | Thấy endpoint và phản hồi, không tự động có call graph nội bộ |
| Xác nhận endpoint chạy ở staging | Dựa vào build và cấu hình để suy luận | Có thể quan sát trong môi trường được phép |
| Xác minh bản sửa | Quét lại đúng mã và rule | Kiểm thử hành vi ở runtime phù hợp |
| Kết luận hệ thống an toàn hoàn toàn | Không | Không |

**Không cần gửi payload gây tác động để chứng minh mọi phát hiện.** Với SQL injection, bằng chứng kết hợp giữa source, đường dữ liệu, kiểm thử đơn vị và kết quả integration test của truy vấn tham số hóa có thể đủ cho nhiều quyết định kỹ thuật. Nếu cần DAST, chỉ kiểm thử trên môi trường có quyền, dữ liệu tổng hợp, tài khoản thử và giới hạn tốc độ/đồng thời phù hợp; tránh truy cập hoặc thay đổi dữ liệu thật.

## 10. Những sai lầm thường gặp khi đọc finding

| Sai lầm | Hậu quả | Hướng khắc phục |
| --- | --- | --- |
| Mở dòng từ báo cáo cũ trên branch mới | Phân tích nhầm vị trí hoặc mã đã sửa | Mở đúng commit/revision |
| Đọc mỗi dòng sink | Bỏ qua source, sanitizer và các caller khác | Mở cả đường dataflow và vùng liên hàm |
| Nhầm call graph là dataflow | Kết luận sai input đã tới sink | Xác minh biến/giá trị được truyền thực sự |
| Coi mọi trace là đường chạy thực tế | Phóng đại khả năng khai thác | Kiểm tra điều kiện, runtime, framework và quyền |
| Coi regex validate bất kỳ là sanitizer | Bỏ sót việc dữ liệu vẫn điều khiển cú pháp | Đánh giá sanitizer theo sink |
| Coi authn là đủ để loại trừ | Bỏ qua rủi ro từ tài khoản có quyền thấp | Xem authz, tenant, độ phơi lộ và tác động |
| Gắn false positive vì “lỗi khó khai thác” | Lẫn lộn tính đúng của rule và mức rủi ro | Phân biệt confirmed, risk rating, accepted risk |
| Scan không có trace thì kết luận vô hại | Thiếu bằng chứng về source/sink | Xem loại rule và giới hạn phân tích |
| Sửa để rule không còn match | Lỗ hổng còn ở biến thể hoặc wrapper | Sửa nguyên nhân gốc, test hành vi và quét lại |
| Ghi payload/secret vào ticket | Rò rỉ dữ liệu trong CI và báo cáo | Ẩn bí mật, giới hạn truy cập và lưu liên kết an toàn |

## 11. Bài tập đọc và xác minh một cảnh báo

Giả sử một báo cáo Semgrep phát hiện lời gọi:

~~~java
class ReportController {
    private final ExportService service;

    @GetMapping("/reports/export")
    String export(@RequestParam String name) {
        return service.export(name);
    }
}

class ExportService {
    String export(String name) {
        String safeName = name.trim();
        return buildPath(safeName);
    }

    String buildPath(String name) {
        return "/reports/" + name;
    }
}
~~~

Rule báo việc ghép chuỗi trong buildPath có thể tạo **path traversal**, nhưng báo cáo không cho biết nơi đường dẫn được sử dụng tiếp theo.

**Hãy trả lời:**

1. Vị trí cảnh báo là source, propagation hay sink thật sự?
2. Các bước trong trace cần mở rộng ở đâu?
3. trim() đã đủ để loại bỏ nguy cơ path traversal chưa?
4. Cần tìm thông tin gì trước khi xác nhận đây là một lỗ hổng khai thác được?
5. Nếu buildPath chỉ tạo một chuỗi để hiển thị và không dùng truy cập tệp, nên kết luận ra sao?

**Gợi ý lời giải:**

| Câu hỏi | Phân tích |
| --- | --- |
| 1 | @RequestParam là source; trim và nối chuỗi là propagation. **Chưa thấy sink truy cập tệp** trong đoạn mã |
| 2 | Theo caller của ExportService.export và người sử dụng giá trị buildPath trả về; tìm Files, FileInputStream, sendFile hoặc API đọc/ghi tương đương |
| 3 | Không. trim chỉ bỏ khoảng trắng đầu/cuối theo quy tắc Java, không ràng buộc đường dẫn bên trong thư mục được phép |
| 4 | Xem đường dẫn có được giải mã/chuyển chuẩn không, có dùng để đọc/ghi tệp không, kiểm tra quyền và cơ chế chặn thoát thư mục |
| 5 | Nếu có bằng chứng không có sink liên quan, có thể là false positive của quy tắc tuyên bố path traversal; nếu rule chỉ tìm chuỗi đường dẫn, nó vẫn match đúng nhưng chưa xác nhận lỗ hổng |

**Bài học từ tình huống:** chỉ thấy dữ liệu người dùng đi vào một chuỗi chưa chứng minh path traversal. Phải kiểm tra **ngữ cảnh gọi hàm tiếp theo và sink thật sự**.

## 12. Checklist trước khi đóng một finding SAST

- [ ] Đã xác minh công cụ, rule ID, phiên bản, commit, nhánh và module.
- [ ] Đã mở đúng file và vùng mã, không dùng dòng từ revision khác.
- [ ] Đã phân biệt vị trí chính được báo với source, propagation và sink.
- [ ] Đã lần theo caller/callee, dữ liệu truyền qua tham số, return và field khi liên quan.
- [ ] Đã kiểm tra nhánh, cấu hình, dependency injection, quyền truy cập và artifact chạy thực tế.
- [ ] Đã xác minh sanitizer hoặc biện pháp kiểm soát **đúng ngữ cảnh** và tất cả đường gọi cần thiết.
- [ ] Đã phân biệt match của rule với lỗ hổng và mức độ rủi ro đã xác nhận.
- [ ] Nếu thiếu bằng chứng, đã giữ trạng thái needs information thay vì đóng vội.
- [ ] Nếu sửa, đã kiểm thử hồi quy và chạy lại đúng rule trên commit mới.
- [ ] Đã lưu bằng chứng, owner, kết luận và phạm vi quét; không tiết lộ bí mật trong báo cáo.

## Ghi nhớ

Khi kiểm chứng SAST, hãy đọc theo thứ tự **đúng phiên bản → vị trí → nguồn dữ liệu → đường truyền → sink → ngữ cảnh gọi hàm → kết luận**. Semgrep và CodeQL có thể cung cấp các mức bằng chứng khác nhau tùy rule và khả năng phân tích; đường trace là chỉ dẫn cần xác minh, không phải nhật ký runtime. Chỉ đóng một finding khi đã hiểu điều kiện phát hiện và nguyên nhân gốc, có bằng chứng về bản sửa hoặc lý do loại trừ rõ ràng, và biết chính xác phần mã nào đã được quét.

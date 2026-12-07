# Đọc báo cáo SAST theo tệp, dòng mã và dấu vết dữ liệu

## Mục tiêu bài học

Một báo cáo **SAST (Static Application Security Testing)** có thể chỉ ra một dòng mã đáng ngờ, hoặc cung cấp cả chuỗi bước cho thấy dữ liệu từ **nguồn không tin cậy (source)** đi qua nhiều hàm rồi tới **điểm sử dụng nhạy cảm (sink)**. Người mới đọc thường mắc hai lỗi: xem vị trí file/dòng là bằng chứng chắc chắn có lỗ hổng, hoặc chỉ đọc thông điệp cảnh báo mà không kiểm tra đường đi dữ liệu. Cả hai đều dẫn đến xử lý nhầm, bỏ sót hoặc sửa không đúng nguyên nhân.

Bài này thuộc chương **Đọc kết quả** của module **DEVSECOPS_SAST_DAST**. Mục tiêu module là phân biệt phân tích bảo mật tĩnh **SAST** với kiểm thử động **DAST**, xác minh kết quả, xử lý cảnh báo sai và đưa kiểm tra bằng **Semgrep, CodeQL, OWASP ZAP** vào CI/CD. Trong bài này, chúng ta tập trung cụ thể vào **cách định vị finding theo tệp, dòng, cột và cách diễn giải dấu vết dữ liệu mà SAST cung cấp**; DAST được dùng bổ sung khi cần đối chiếu với hành vi của ứng dụng đang chạy.

Sau bài học, bạn có thể:

- Đọc đúng **đường dẫn tệp, dòng bắt đầu/kết thúc, cột, đoạn mã và commit** trong kết quả SAST.
- Phân biệt **kết quả khớp mẫu cú pháp**, **cảnh báo dataflow/taint** và **cảnh báo cấu hình**.
- Giải thích đường **source → propagation → sink**, hiểu vai trò của kiểm tra kiểu, xác thực đầu vào, sanitizer và kiểm tra quyền.
- Tìm đường gọi qua **controller, service, repository, helper hoặc thư viện** mà không nhầm trace tĩnh với trace đã chạy thật.
- Đọc ví dụ đầu ra **Semgrep JSON** và **CodeQL SARIF/codeFlows** ở mức thực hành.
- Ghi nhận **điều công cụ đã chứng minh**, giả định chưa kiểm chứng và nguyên nhân khả dĩ của false positive/false negative.
- Chuyển finding thành ticket có chủ sở hữu, hướng sửa và kiểm thử hồi quy trong CI/CD.

## 1. SAST thực sự quan sát điều gì?

SAST đọc mã nguồn, mã trung gian hoặc biểu diễn chương trình được xây từ repository/build rồi tìm các điều kiện có khả năng liên quan bảo mật. Kết quả phụ thuộc **ngôn ngữ**, framework, phiên bản bộ phân tích, bộ quy tắc, cấu hình scan, files được đưa vào và khả năng xây dựng mô hình chương trình.

Có ba lớp bằng chứng thường gặp:

| Kiểu phân tích | Ví dụ | Điều có thể kết luận | Điều chưa thể kết luận |
| --- | --- | --- | --- |
| **Pattern / structural matching** | Một dòng gán dữ liệu cho innerHTML | Cấu trúc mã phù hợp pattern của rule | Dữ liệu có thực sự không tin cậy hoặc chạy tới sink không |
| **Dataflow / taint analysis** | Request parameter được truyền qua các hàm tới một API query | Theo mô hình tĩnh, có đường truyền tới vị trí nhạy cảm | Đường thực thi này xảy ra trên bản deploy, quyền và dữ liệu cụ thể |
| **Configuration / API misuse** | Thiết lập bảo mật tắt, sử dụng API rủi ro | Có mã hoặc cấu hình cần xem xét | Cấu hình cuối ở runtime giống nguyên file đó hoặc gây tác động thực tế |

SAST khác DAST ở bằng chứng nền tảng:

- **Semgrep/CodeQL** thường báo **tệp, dòng, cấu trúc mã và luồng dữ liệu**.
- **ZAP** thường báo **URL, phương thức HTTP, tham số, request/response và hành vi khi ứng dụng chạy**.
- SAST có thể nhìn thấy nhánh chưa được thực thi bởi test; DAST có thể kiểm tra cấu hình gateway/browser mà mã nguồn ứng dụng không thể hiện.
- Cả hai **không tự chứng minh toàn bộ ứng dụng đã được kiểm tra hoặc không có lỗ hổng**.

**Nguyên tắc đọc:** mọi finding là một giả thuyết hoặc quan sát có giới hạn. Phải hiểu loại bằng chứng trước khi đánh giá mức độ nghiêm trọng.

## 2. Bố cục một finding SAST theo tệp và dấu vết

Một finding thường có:

~~~text
Tool / version       : Semgrep hoặc CodeQL / phiên bản đã ghi
Rule / query ID      : định danh quy tắc
Severity / precision : đánh giá của công cụ hoặc rule
Repository / commit  : đúng bản mã được phân tích
Primary location     : tệp, dòng, cột và đoạn mã
Related locations    : source, sink hoặc bước trung gian nếu có
Evidence             : code snippet, dataflow path, cấu hình
Recommendation       : hướng khắc phục, tham chiếu CWE
Triage status        : chưa xác minh / true positive / false positive / ...
~~~

**Primary location** là vị trí công cụ chọn để gắn kết quả. Nó **không mặc nhiên là source, sink hoặc nơi duy nhất cần sửa**. Một rule có thể gắn cảnh báo vào lời gọi hàm, một rule khác gắn vào chỗ khai báo biến; một path query có thể hiển thị nhiều vị trí liên quan.

### Câu hỏi phải trả lời khi nhìn thấy một finding

1. Rule có định nghĩa **đúng loại lỗ hổng** đang xét không?
2. Tệp và dòng là **ở bản commit nào**? Có phải code đang build/deploy không?
3. Dòng được đánh dấu là **nguồn dữ liệu, điểm trung gian, điểm sử dụng hay chỉ chỗ rule khớp**?
4. Đường dataflow được công cụ báo là **intra-procedural**, liên hàm hay chỉ pattern?
5. Có bước kiểm soát nào **nằm ngoài dấu vết** hoặc không được rule mô hình hóa không?
6. Tác động bảo mật theo **ngữ cảnh nghiệp vụ, quyền và loại dữ liệu** là gì?

## 3. Đọc vị trí tệp (path) chính xác

Một kết quả giả định:

~~~text
path          : services/customer-api/src/main/java/demo/repo/CustomerRepository.java
start.line    : 37
start.column  : 17
end.line      : 37
end.column    : 42
rule_id       : example/java/dynamic-sql
revision      : example-commit-sha
~~~

Đọc đúng gồm ba bước: **tìm đúng repository**, **checkout đúng commit**, **xem vùng mã của dòng 37 cùng các dòng/hàm xung quanh**. Nếu ứng dụng là monorepo, một tên tệp ngắn có thể tồn tại ở nhiều module; đường dẫn tương đối phải được giải quyết theo root scan tương ứng.

### 3.1. Những dạng đường dẫn thường gặp

| Dạng | Ví dụ | Lưu ý |
| --- | --- | --- |
| Relative path từ repository | src/main/java/.../CustomerRepository.java | Phải biết working directory hoặc scan root |
| Relative path trong monorepo | services/customer-api/src/... | Không nhầm với file tên giống ở service khác |
| Absolute path từ runner | /workspace/project/src/... | Có thể không tồn tại trên máy developer; ánh xạ lại repo root |
| Artifact URI trong SARIF | services/customer-api/src/... | Có thể phụ thuộc base URI của run |
| Mã sinh ra | build/generated/... hoặc dist/... | Tìm template/source gốc trước khi sửa |
| Thư viện/phụ thuộc | node_modules, vendor, mã binary/extracted | Xem ai sở hữu mã, bản thư viện và khả năng cập nhật |

**Đừng tự sửa file generated rồi coi đã fix**: lần build sau có thể ghi đè. Với mã sinh từ OpenAPI, protobuf, annotation processor hoặc frontend bundler, cần xác định **nguồn tạo mã** và nơi áp đặt kiểm soát thật.

### 3.2. Dòng và cột không phải định danh vĩnh viễn

- Một commit mới có thể chèn 20 dòng trước vị trí cũ.
- Thay đổi định dạng, CRLF/LF, tab hoặc encoding có thể khiến hiển thị cột khác.
- Vị trí ở bản build khác có thể không tương ứng với file source người đọc đang mở.
- Với một số báo cáo, **end column** có thể được hiểu theo quy ước vùng ký tự của định dạng/tool; không suy ra số ký tự nếu chưa xem đặc tả.
- Với SARIF, số dòng thường **1-based**; các API/editor khác có thể dùng offset 0-based. Đừng tự trừ một khi chưa biết định dạng.

Vì vậy nên lưu cả **commit SHA + path + function + rule ID + snippet/fingerprint**, không dựa duy nhất vào số dòng. Một finding “biến mất” có thể chỉ do mã di chuyển hoặc fingerprint thay đổi.

### 3.3. Tìm bối cảnh, không chỉ đọc một dòng

Giả sử scanner đánh dấu:

~~~java
jdbcTemplate.query(sql, rowMapper);
~~~

Chỉ nhìn lời gọi này **không đủ** để kết luận SQL injection. Cần biết:

- Biến sql được **tạo ở đâu**?
- Nó có chứa dữ liệu từ request được nối thành **cú pháp query** không?
- Có dùng placeholder và **binding tham số** đúng API không?
- Có helper/validator/allowlist nào được gọi trước đó?
- Query này có thể được gọi từ endpoint chưa xác thực hay chỉ từ job tin cậy?
- Driver/JdbcTemplate thực sự nhận đối số nào?

Đọc **toàn function và những caller/callee liên quan**, không chỉ dựa trên vài ký tự được highlight.

## 4. Quy tắc, location và dữ liệu bằng chứng có vai trò khác nhau

| Trường | Ý nghĩa | Sai lầm phổ biến |
| --- | --- | --- |
| rule ID / query ID | Logic nào sinh ra cảnh báo | Xem ID là chứng nhận lỗ hổng |
| primary file/line | Điểm rule chọn để hiển thị | Cho rằng nguyên nhân gốc luôn ở dòng này |
| source location | Nơi dữ liệu được xem là không tin cậy | Không kiểm tra trust boundary thật |
| propagation steps | Những phép truyền dữ liệu theo mô hình | Coi đó là log runtime |
| sink location | Nơi dữ liệu được sử dụng trong ngữ cảnh nguy hiểm | Không xét cách dùng API và loại tham số |
| sanitizer / barrier | Điều kiện chặn hoặc biến đổi dữ liệu mà mô hình nhận biết | Coi mọi lần “escape” đều phù hợp ngữ cảnh |
| rule severity / confidence | Ước lượng từ rule | Đồng nhất với rủi ro đã được triage |
| message/recommendation | Tóm tắt và ý tưởng sửa | Sửa máy móc mà không xác minh nguyên nhân |

**CWE** thường là nhãn phân loại dạng điểm yếu, ví dụ CWE-89 cho SQL injection, CWE-79 cho XSS; nó không phải kết quả kiểm tra tác động cho một endpoint cụ thể. **CVSS**, nếu cần chấm, phải được đánh giá theo thông tin thực chứ không tự tính từ việc có CWE.

## 5. Dấu vết dữ liệu: source → propagation → sink

Một đường dataflow có thể biểu diễn như:

~~~mermaid
flowchart TD
    HTTP["HTTP request: q không tin cậy"] --> CT["Controller: nhận q"]
    CT --> SV["Service: chuyển q"]
    SV --> RP["Repository: ghép q vào SQL text"]
    RP --> SINK["Sink: JDBC query thực thi SQL"]
    SINK --> DB["Database"]
    V["Điểm nên kiểm tra: kiểu, quyền, parameterization"] -.-> CT
    V -.-> RP
~~~

### 5.1. Source là điểm bắt đầu của dữ liệu theo mô hình

Một **source** có thể là:

- Tham số HTTP: @RequestParam, @RequestBody, servlet request, req.query/req.body.
- Header, cookie, URL fragment hoặc message từ trình duyệt.
- Dữ liệu từ queue, webhook, file upload, hệ thống bên thứ ba.
- Dữ liệu đã lưu trong database rồi được đọc lại (**second-order flow**).
- Environment/config hoặc kết quả lệnh ngoài, tùy loại rule và mô hình tin cậy.

**Không phải mọi source có chữ request đều nguy hiểm**. Một controller có thể chỉ nhận giá trị từ tài khoản nội bộ hoặc sau gateway, nhưng vẫn cần xem người gọi thật, quyền, kiểm tra schema và trust boundary. Ngược lại, dữ liệu được đọc từ database không tự trở thành đáng tin chỉ vì đã được lưu.

### 5.2. Propagation là bước dữ liệu di chuyển/biến đổi

Các bước thường gặp:

- Gán biến hoặc truyền đối số.
- Trả về từ hàm, qua method của service/repository.
- Ghép chuỗi, định dạng string hoặc interpolation.
- Lấy thuộc tính object, destructuring, collection mapping.
- Ghi và đọc qua một field/object khi công cụ mô hình hóa được.
- Truyền qua wrapper của framework hoặc library.

Một bước dataflow **không nhất thiết là thay đổi có ý nghĩa bảo mật**: đôi khi nó chỉ là truyền lại biến. Cần xác định **điểm nào dữ liệu từ giá trị trở thành cú pháp/query/code**, vì đó thường là ranh giới nguy hiểm.

### 5.3. Sink là nơi ngữ cảnh xử lý tạo ra rủi ro

| Loại rủi ro | Sink minh họa | Biện pháp bảo vệ thường phù hợp |
| --- | --- | --- |
| SQL injection | Query được tạo bằng ghép chuỗi rồi đưa vào driver | Prepared statement/parameter binding |
| DOM XSS | innerHTML, insertAdjacentHTML với dữ liệu không tin cậy | textContent cho text; sanitizer khi thực sự cần rich HTML |
| OS command injection | Gọi shell bằng dữ liệu request | Tránh shell; API chuyên dụng, allowlist và tách argv |
| NoSQL operator injection | Filter/pipeline object từ client chuyển tới database | Schema strict, query structure do server quyết định |
| Path traversal | Path từ client dùng đọc/ghi tệp | Canonicalization, ràng buộc thư mục và quyền |
| SSRF | URL từ client được server dùng gửi request | Allowlist target, kiểm soát DNS/IP/redirect và network |
| Deserialization nguy hiểm | Deserializer nhận dữ liệu không tin cậy ở cấu hình nguy hiểm | Format/kiểu an toàn, loại bỏ cơ chế thực thi ngoài ý định |

**Không có một sanitizer chung cho mọi sink.** HTML escaping không chữa SQL injection; URL encoding không tự động chặn SSRF; validate kiểu string không đủ để bảo đảm phân quyền.

## 6. Ví dụ xuyên ba tệp Java/Spring: đọc từ request tới JDBC

Giả sử dịch vụ tìm kiếm khách hàng trên **staging cô lập** có mã minh họa sau. Các đoạn code cố ý rút gọn để học đọc path, không phải ứng dụng production hoàn chỉnh.

### 6.1. Tệp 1: Controller — nguồn đầu vào

~~~java
// services/customer-api/src/main/java/demo/web/CustomerController.java
@RestController
class CustomerController {
    private final CustomerService service;

    CustomerController(CustomerService service) {
        this.service = service;
    }

    @GetMapping("/api/customers/search")
    List<CustomerDto> search(@RequestParam String q) {
        return service.search(q);
    }
}
~~~

**Source có thể là** giá trị q từ HTTP query parameter. Controller chỉ truyền q vào service; bản thân việc khai báo @RequestParam không phải lỗ hổng.

### 6.2. Tệp 2: Service — propagation

~~~java
// services/customer-api/src/main/java/demo/service/CustomerService.java
@Service
class CustomerService {
    private final CustomerRepository repository;

    CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    List<CustomerDto> search(String q) {
        String normalized = q.trim();
        return repository.searchByName(normalized);
    }
}
~~~

Lời gọi trim() chỉ loại bỏ khoảng trắng đầu/cuối; nó **không biến một giá trị thành cú pháp SQL an toàn**. Nếu SAST vẫn theo dõi normalized, đó có thể là hành vi đúng của taint model. Không gọi thao tác làm sạch hình thức là **sanitizer bảo mật** nếu nó không bảo vệ đúng sink.

### 6.3. Tệp 3: Repository — sink

~~~java
// services/customer-api/src/main/java/demo/repo/CustomerRepository.java
@Repository
class CustomerRepository {
    private final JdbcTemplate jdbcTemplate;
    private final RowMapper<CustomerDto> rowMapper;

    CustomerRepository(JdbcTemplate jdbcTemplate,
                       RowMapper<CustomerDto> rowMapper) {
        this.jdbcTemplate = jdbcTemplate;
        this.rowMapper = rowMapper;
    }

    List<CustomerDto> searchByName(String q) {
        // CỐ Ý KHÔNG AN TOÀN: input trở thành một phần SQL text.
        String sql = "SELECT id, name FROM customers WHERE name = '" + q + "'";
        return jdbcTemplate.query(sql, rowMapper);
    }
}
~~~

Tại đây, q được nối vào **chuỗi SQL** rồi gửi tới phương thức query. Đây là điểm cần xem xét khả năng SQL injection. Tác động thực tế còn phụ thuộc đường truy cập, quyền database, dữ liệu và phương thức thực thi; nhưng về thiết kế, ghép chuỗi đầu vào vào SQL là điều cần thay.

### 6.4. Đường đi SAST có thể hiển thị

~~~text
Step  Role          File:line (minh họa)                Data
----  ------------  ----------------------------------  ---------------------
 1    SOURCE        CustomerController.java:12           @RequestParam q
 2    PROPAGATION   CustomerController.java:13           service.search(q)
 3    PROPAGATION   CustomerService.java:11              normalized = q.trim()
 4    PROPAGATION   CustomerService.java:12              searchByName(normalized)
 5    CONSTRUCTION  CustomerRepository.java:17           SQL text + q
 6    SINK          CustomerRepository.java:18           jdbcTemplate.query(sql, ...)
~~~

**Các số dòng là ví dụ minh họa**, không được lấy làm địa chỉ file thật. Một công cụ có thể hiển thị ít bước hơn, gắn kết quả tại chỗ ghép chuỗi hoặc chỉ đánh dấu JDBC call. **Việc thiếu một bước trong UI không chứng minh dữ liệu đã bị chặn**; nó có thể do cách rút gọn trace.

### 6.5. Sửa bằng tham số hóa đúng sink

~~~java
List<CustomerDto> searchByName(String q) {
    String sql = "SELECT id, name FROM customers WHERE name = ?";
    return jdbcTemplate.query(sql, rowMapper, q);
}
~~~

Giá trị q được gửi qua **tham số binding** chứ không nối vào cú pháp SQL. Ví dụ sử dụng overload JdbcTemplate nhận RowMapper và varargs đối số; trong dự án thật cần xác nhận API/phiên bản driver và cách mapping. **Tham số hóa là kiểm soát chính chống SQL injection cho giá trị**, nhưng vẫn cần:

- **Authorization:** người gọi được phép tìm những khách hàng nào, theo tenant nào?
- **Input policy:** giới hạn độ dài, kiểu, ký tự cần thiết cho nghiệp vụ và chi phí truy vấn.
- **Output policy:** không trả các field riêng tư ngoài nhu cầu.
- **Database permissions:** tài khoản ứng dụng chỉ có quyền tối thiểu.
- **Resource control:** timeout, pagination, index, rate limit.

Đừng giải quyết injection bằng cách chỉ xóa dấu nháy khỏi input; cách đó dễ làm hỏng dữ liệu hợp lệ và không thay thế parameterization.

## 7. Cách đọc trace mà không nhầm source, sink và nguyên nhân

Khi xem kết quả liên hàm, đi **hai lượt**:

**Lượt xuôi (source → sink):** từ request, theo từng phép gán/hàm để xem giá trị thay đổi kiểu, cấu trúc hoặc mức tin cậy ở đâu. **Lượt ngược (sink → source):** từ nơi thực thi, kiểm tra tất cả caller có thể tới sink và các biện pháp kiểm soát trước đó.

### Checklist khi lần theo dấu vết

| Câu hỏi | Điều cần xem | Nếu không rõ thì sao? |
| --- | --- | --- |
| Input từ đâu? | request/queue/DB và principal liên quan | Ghi source chưa xác nhận |
| Giá trị bị biến đổi? | trim, parse, cast, encode, map, concat | Không gọi mọi transform là sanitizer |
| Có kiểm tra kiểu/schema? | Chỉ nhận string/enum/ID? | Phải xem validation có đúng nhánh không |
| Có parameterization/escaping đúng sink? | Placeholder và binding; output encoding theo context | Đánh giá cách dữ liệu đi vào cú pháp thực |
| Có phân quyền? | role, scope, tenant, object ownership | Có thể tồn tại lỗ hổng quyền riêng |
| Sink có chạy? | route, feature flag, build, caller, framework | Tách khả năng theo mô hình khỏi runtime |
| Có các đường khác tới sink? | overloaded method, wrapper, callback | Đừng chỉ sửa một caller khi helper dùng chung |
| Công cụ bỏ bước nào? | path rút gọn, thư viện ngoài, model thiếu | Ghi giới hạn phân tích và cần review thủ công |

### Đặc biệt lưu ý đường dataflow “đứt”

Một trace có thể chấm dứt ở hàm tự viết như executeQuery(...) mà không đi sâu vào database driver. Điều đó **không tự chứng minh an toàn**: có thể query không mô hình hóa wrapper. Ngược lại, nếu engine coi mọi executeQuery(...) là sink, có thể có false positive khi hàm thực tế chỉ nhận SQL template cố định và binding an toàn.

**Cần đọc implementation hoặc hợp đồng của wrapper**, không suy đoán từ tên hàm.

## 8. Phân biệt taint tracking và call graph

Một **call graph** cho biết hàm A có thể gọi B, B gọi C. Nó **không chứng minh** rằng dữ liệu từ biến q đi vào đối số nguy hiểm của C. **Dataflow/taint tracking** theo dõi giá trị và đường truyền của dữ liệu; thường có ý nghĩa hơn khi đánh giá injection.

Ví dụ:

~~~java
void handle(String userInput) {
    auditService.record("search invoked");
    repository.searchByName(userInput);
}
~~~

Call graph có thể chứa cả auditService.record và repository.searchByName. Nhưng dữ liệu userInput **không đi vào** đối số auditService.record trong ví dụ này. Không gọi cả hai lời gọi là sink của cùng một đường dataflow.

### Những điểm kỹ thuật tác động đến độ chính xác

- **Alias:** hai biến có cùng tham chiếu object; thay đổi field ở một nơi có thể ảnh hưởng nơi khác.
- **Interprocedural flow:** dữ liệu đi qua tham số/giá trị trả về giữa các hàm.
- **Implicit flow:** dữ liệu điều khiển một nhánh nhưng không được copy trực tiếp; nhiều phân tích taint không theo dõi đầy đủ loại này.
- **Dynamic dispatch/reflection:** lời gọi có thể phụ thuộc runtime, khó mô hình hóa.
- **Async callback/event:** dữ liệu đi qua promise, handler, queue hoặc state framework.
- **Serialization/deserialization:** nguồn là object/JSON, sink có thể nhận field lồng nhau.
- **Custom library/framework:** query có thể cần model bổ sung cho source, sink hoặc sanitizer.

Trong báo cáo, hãy phân biệt **giới hạn phân tích tĩnh** với **bằng chứng chính xác của chương trình**. Không hạ độ ưu tiên một finding có dấu hiệu mạnh chỉ vì trace không hiển thị tất cả bước; cũng không nâng mức độ lên “confirmed exploit” chỉ vì path dài.

## 9. Semgrep: đọc báo cáo theo tệp và phạm vi match

**Semgrep** có thể tìm các mẫu theo cấu trúc mã và, với những loại rule/tính năng phù hợp, phân tích luồng dữ liệu. Một kết quả thường có **check_id, path, start/end và extra**; các trường chi tiết phụ thuộc loại rule, engine, phiên bản và định dạng xuất.

### 9.1. Ví dụ JSON rút gọn

~~~json
{
  "results": [
    {
      "check_id": "demo.javascript.dom-html-sink",
      "path": "src/ui/notice.js",
      "start": { "line": 14, "col": 3 },
      "end": { "line": 14, "col": 35 },
      "extra": {
        "message": "Review untrusted data assigned to innerHTML",
        "severity": "WARNING",
        "metadata": {
          "category": "security",
          "cwe": ["CWE-79"]
        }
      }
    }
  ],
  "errors": []
}
~~~

Đây là **output minh họa**, không phải bản ghi một scan thực tế. Một số phiên bản/kết quả có thể có thêm fingerprints, metavars, fixes, traces và fields khác. Không hard-code giả định rằng mọi report đều có dataflow.

### Cách đọc từng trường

| Trường | Cách hiểu | Kiểm tra bổ sung |
| --- | --- | --- |
| results[] | Các finding trả về theo run | Có rule/file nào không được quét không? |
| check_id | ID rule | Rule thực tế áp dụng pattern hay taint? |
| path | Tệp chứa match | Có thuộc source đang build không? |
| start.line / start.col | Điểm bắt đầu vùng code | Dòng khớp theo đúng revision nào? |
| end.line / end.col | Kết thúc vùng được highlight | Không suy ra chính xác số ký tự nếu khác encoding/tool |
| extra.message | Lời giải thích ngắn | Có cần mở tài liệu/rule và xem code đầy đủ không? |
| extra.severity | Mức severity của rule | Không thay kết luận triage |
| extra.metadata | Tags, CWE và thông tin mở rộng | Chỉ là metadata do rule/tool cung cấp |
| errors[] | Lỗi scan nếu có | Lỗi parse/scan có thể gây thiếu coverage |

### 9.2. Một pattern match không mặc nhiên có source–sink

Ví dụ:

~~~javascript
const notice = new URLSearchParams(window.location.search)
  .get("notice") || "";

document.querySelector("#notice").innerHTML = notice;
~~~

Nếu rule chỉ là:

~~~yaml
rules:
  - id: demo.javascript.dom-html-sink
    languages: [javascript, typescript]
    severity: WARNING
    message: "Review an HTML parsing sink"
    pattern: $EL.innerHTML = $DATA
~~~

Nó có thể highlight **dòng gán innerHTML**, ngay cả khi $DATA là string được tạo an toàn. Để xác định XSS, cần lần theo nguồn notice, kiểm soát/sanitizer và cách render tại runtime. Nếu rule là **taint mode**, kết quả có thể đưa thêm trace theo khả năng engine, nhưng phải xem **source/sink definitions của rule** thay vì mặc định mọi thứ đã được mô hình hóa.

### 9.3. Khi so sánh hai lần quét

Một rule mới hoặc file include/exclude thay đổi có thể khiến số finding tăng/giảm, dù code không đổi. Nên lưu:

- Semgrep version và ruleset version.
- Đối tượng được quét (directories, languages, include/exclude).
- Commit SHA và chế độ scan.
- Lỗi parse, timeout hoặc những file bỏ qua.
- Fingerprint/kết quả match khi có, nhưng không thay cho root-cause identity.

**Không kết luận “đã fix” chỉ vì finding không còn xuất hiện** sau khi chuyển file, tắt rule hoặc thay phạm vi quét.

## 10. CodeQL: đọc locations và đường codeFlows trong SARIF

**CodeQL** thường xuất kết quả dưới dạng **SARIF** khi tích hợp code scanning, hoặc các định dạng khác tùy công cụ. Với một truy vấn có path visualization, SARIF có thể lưu vị trí chính trong **results[].locations** và luồng dữ liệu trong **results[].codeFlows**.

### 10.1. Dữ liệu SARIF minh họa

~~~json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "CodeQL",
          "rules": [
            { "id": "example/java/dynamic-sql" }
          ]
        }
      },
      "results": [
        {
          "ruleId": "example/java/dynamic-sql",
          "level": "error",
          "message": {
            "text": "Untrusted input may reach dynamic SQL"
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "services/customer-api/src/main/java/demo/repo/CustomerRepository.java"
                },
                "region": { "startLine": 18 }
              }
            }
          ],
          "codeFlows": [
            {
              "threadFlows": [
                {
                  "locations": [
                    {
                      "location": {
                        "physicalLocation": {
                          "artifactLocation": {
                            "uri": "services/customer-api/src/main/java/demo/web/CustomerController.java"
                          },
                          "region": { "startLine": 12 }
                        }
                      }
                    },
                    {
                      "location": {
                        "physicalLocation": {
                          "artifactLocation": {
                            "uri": "services/customer-api/src/main/java/demo/repo/CustomerRepository.java"
                          },
                          "region": { "startLine": 18 }
                        }
                      }
                    }
                  ]
                }
              ]
            }
          ]
        }
      ]
    }
  ]
}
~~~

**Lưu ý:** đây là ví dụ rút gọn để học cấu trúc, với ID query và số dòng giả định; **không phải kết quả chính thức của CodeQL**. Một CodeQL path thật có thể có nhiều related locations, step descriptions, các bước trung gian và metadata. Không phải mọi query CodeQL đều tạo **codeFlows**.

### 10.2. Đọc cấu trúc SARIF

| Field | Ý nghĩa thực hành |
| --- | --- |
| runs[].tool.driver | Tên công cụ, rule definitions và metadata |
| results[].ruleId | Query/rule tạo finding |
| results[].level | Mức của result theo SARIF; không phải verdict runtime |
| results[].message | Nội dung cảnh báo |
| results[].locations | Vị trí chính mà tool chọn hiển thị |
| results[].codeFlows | Một hoặc nhiều luồng mã nếu query báo path |
| threadFlows[].locations[] | Các bước của trace; xem thứ tự và mô tả từng bước |
| artifactLocation.uri | Tệp/artifact liên quan, thường là URI tương đối |
| region.startLine/startColumn | Phạm vi vùng được đánh dấu |
| partialFingerprints | Có thể hỗ trợ theo dõi finding qua run khi có |

Với SARIF dùng relative URI, cần xác định **repo/build root** hoặc base URI mà producer khai báo; không tự lấy một đường URI tương đối làm đường dẫn tuyệt đối trên máy.

### 10.3. Không phải vị trí cuối luôn là bước sửa duy nhất

CodeQL có thể đặt **primary location ở sink** nhưng nguyên nhân nằm ở nơi **xây query text** hoặc nơi helper truyền dữ liệu không tin cậy. Ví dụ, sửa duy nhất một controller bằng cách cấm một vài ký tự không giải quyết đường gọi khác vào repository dùng chung. Cách sửa bền hơn thường là **parameterization tại vị trí tạo query** và unit/integration tests cho tất cả caller.

### 10.4. CodeQL database, build và coverage

Kết quả phụ thuộc CodeQL database được tạo như thế nào và code có được extractor phân tích không. Khi thiếu finding hoặc thiếu đường:

- Xem đúng ngôn ngữ, build mode và version của CodeQL/queries.
- Xem source/generated files nào được trích xuất.
- Kiểm tra dependency, framework models hoặc API wrapper có được mô hình hóa.
- Kiểm tra query có dạng **path query** hay chỉ báo một location.
- Ghi lại giới hạn thay vì suy ra rằng mọi nhánh đã an toàn.

Một truy vấn có kết quả từ commit cũ không chứng minh tình trạng của deployment mới; cần đối chiếu **commit/build/deploy**.

## 11. Đọc sanitizer/barrier trong dấu vết

Từ **sanitizer** thường được dùng không chính xác. Nó có nghĩa là một thao tác **đáp ứng đúng rủi ro tại sink cụ thể**, không đơn thuần “đầu vào có đi qua hàm transform”.

| Transform / kiểm soát | Có bảo vệ sink nào? | Giới hạn |
| --- | --- | --- |
| trim(), lowercase() | Chuẩn hóa văn bản nghiệp vụ | Không giải quyết SQL injection, XSS hoặc OS command injection |
| Kiểm tra kiểu string / enum | Giới hạn hình dạng input | Không tự bảo đảm quyền đối tượng hoặc output encoding |
| Prepared statement với parameter binding | Chống dữ liệu trở thành cú pháp SQL ở vị trí giá trị | Không thay quyền đọc dữ liệu hoặc allowlist tên bảng/cột |
| textContent | Đưa dữ liệu vào DOM như text | Không phù hợp nếu thật sự cần render rich HTML |
| HTML escaping | Bảo vệ HTML text/attribute theo ngữ cảnh đúng | Không tự phù hợp với JS code, URL scheme hoặc CSS |
| URLSearchParams | Encoding thành phần query | Không thay validation đích URL hoặc SSRF |
| Schema/allowlist MongoDB filter | Giữ client khỏi điều khiển query structure | Cần server-side tenant authorization |
| Authorization middleware | Hạn chế operation theo principal | Không tự xử lý injection trong logic đã được phép gọi |

### Đọc trường hợp SAST tiếp tục báo sau khi có kiểm soát

Giả sử CodeQL vẫn báo source → sink dù developer đã thêm một wrapper:

~~~java
String normalized = inputSanitizer.clean(q);
return repository.searchByName(normalized);
~~~

**Không nên mặc định finding là false positive** vì tên hàm inputSanitizer.clean. Hãy đọc implementation: hàm có thực sự giữ dữ liệu ngoài cú pháp SQL hay chỉ xóa khoảng trắng? Nếu nó mã hóa HTML thì vẫn không bảo vệ SQL sink. Nếu sử dụng parameter binding phía repository, rule có thể chưa nhận biết wrapper và cần model bổ sung hoặc suppression có bằng chứng.

Một **barrier trong CodeQL/Semgrep taint model** cho biết **công cụ đã mô hình hóa** rằng dữ liệu được chặn; điều đó vẫn phải được so sánh với thực tế triển khai. Ngược lại, thiếu barrier trong report không tự chứng minh app thiếu bảo vệ.

## 12. Xác định false positive, false negative và kết quả chưa đủ bằng chứng

### 12.1. False positive thường xuất hiện khi nào?

- Pattern chỉ thấy innerHTML nhưng giá trị là HTML cố định do chương trình tạo.
- Một hàm query wrapper dùng parameterization nội bộ nhưng rule coi nó là sink nguy hiểm.
- Taint model không nhận diện sanitizer đúng ngữ cảnh hoặc nhánh validation.
- File bị báo là code mẫu/test/generated không được deploy, nhưng rule quét toàn repository.
- Một callback hoặc route đã ngừng dùng mà kết quả vẫn có trong source.
- Dataflow path được dựng qua trường hợp không thể cùng xảy ra ở runtime (cần xác minh control-flow/branch).

**False positive phải được chứng minh**, không chỉ dựa vào cảm giác “chỗ này an toàn”. Ghi đoạn code/kiểm thử làm căn cứ và phiên bản rule.

### 12.2. False negative có thể xuất hiện vì đâu?

- Module/ngôn ngữ/framework không được rule hỗ trợ.
- File bị exclude, build thất bại, CodeQL extractor không thấy code hoặc scan timeout.
- Dữ liệu đi qua thư viện, reflection, IPC, message queue hoặc generated code chưa được mô hình hóa.
- Có nhiều loại sink/alias nhưng rule chỉ tìm một mẫu.
- Sanitizer được mô hình hóa quá rộng dẫn tới cắt nhầm đường dữ liệu.
- Quyền hoặc cấu hình runtime tạo lỗ hổng mà source scanner không nhìn thấy.

**“Không có findings” không có nghĩa tất cả dữ liệu đều an toàn**; cần xem coverage và tính phù hợp của ruleset.

### 12.3. Phân biệt kết luận

| Verdict | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **True positive** | Điều kiện bảo mật có thật theo policy và bằng chứng phù hợp | Input HTTP được ghép vào câu SQL và đi đến database query |
| **False positive** | Rule khớp nhưng bối cảnh đã xác minh không tạo rủi ro được mô tả | Query helper sử dụng parameter binding đúng và source chỉ là giá trị |
| **Needs information** | Chưa đủ dữ liệu về wrapper, gọi hàm, build hay policy | Không thấy implementation trong phạm vi review |
| **Not applicable** | Đường không thuộc bản deploy/phạm vi được đánh giá | File ví dụ chưa từng được build, có bằng chứng |
| **Duplicate** | Cùng root cause với finding đã ghi | Semgrep và CodeQL cùng báo một dynamic SQL sink |
| **Risk accepted** | Finding thật được chấp nhận có thẩm quyền, phạm vi và hạn | Không được đồng nhất với false positive |

Severity của tool, confidence của rule và priority thực tế là các khái niệm khác nhau. Một **true positive mức thấp** vẫn là true positive; một cảnh báo **High** chưa xác minh có thể ở trạng thái needs information.

## 13. Quy trình triage từ vị trí dòng mã

~~~mermaid
flowchart TD
    A["Nhận SAST finding"] --> B["Đúng commit/repo/module/rule?"]
    B --> C["Đọc primary file/line và function"]
    C --> D{"Có trace source-sink?"}
    D -->|Có| E["Theo source → propagation → sink và ngược lại"]
    D -->|Không| F["Review pattern, caller/callee và dữ liệu"]
    E --> G["Kiểm tra validator, sanitizer, binding, auth"]
    F --> G
    G --> H{"Bằng chứng và ngữ cảnh đủ chưa?"}
    H -->|Chưa| I["Needs information + action cụ thể"]
    H -->|Có| J{"Điều kiện nguy hiểm có thật?"}
    J -->|Không| K["False positive/Not applicable có lý do"]
    J -->|Có| L["True positive: root cause và tác động"]
    L --> M["Fix + test + retest trên commit mới"]
~~~

### Bước 1 — Cố định phiên bản

Ghi:

- Repository/service/module.
- Commit SHA, branch hoặc tag, build/deployment revision nếu có.
- Rule ID và ruleset/query pack version, tool version.
- Scan scope, exclusions, parse/build errors.

Nếu cảnh báo đến từ PR branch trong khi ứng dụng DAST đang chạy ở staging từ bản main cũ, **không tự ghép chúng thành một đường đã được kiểm chứng runtime**.

### Bước 2 — Mở file, đọc code vùng lân cận

Đọc function chứa dòng được đánh dấu, cách tạo dữ liệu ở phía trước và các caller/callee liên quan. Tránh sửa dựa trên screenshot vài dòng không có import/middleware. Với monorepo, tìm đúng module và package.

### Bước 3 — Đi theo từng bước trace

Hỏi từng đoạn:

1. Biến này có thực sự chứa giá trị từ source không?
2. Tại bước này dữ liệu được chuyển thành kiểu gì?
3. Có phép làm sạch/kiểm tra nào và nó phù hợp sink không?
4. Có đường gọi thay thế hoặc nhánh quyền khác?
5. Công cụ có bỏ qua wrapper/framework làm kết luận thay đổi không?

### Bước 4 — Xác minh tác động trên dữ liệu thử khi cần

SAST có thể đủ để khuyến nghị sửa một cấu trúc mã không an toàn. Nếu cần xác minh runtime, chỉ dùng **môi trường staging được phép**, tài khoản và dữ liệu tổng hợp, endpoint ít tác động, giới hạn request/đồng thời/thời gian. Với SQL injection, thường có thể chứng minh cách sửa qua **unit/integration test của query builder và parameter binding** mà không cần gửi payload khai thác.

### Bước 5 — Ghi verdict và hành động

Không viết “false positive” chỉ vì chưa tái hiện. Nếu chưa có bằng chứng đầy đủ, ghi **needs information**, ai sẽ kiểm tra gì và tiêu chí khi nào được đóng. Nếu xác nhận vấn đề, tách **root cause**, phạm vi ảnh hưởng và hướng fix cụ thể.

## 14. Đổi từ dòng mã sang khuyến nghị sửa đúng tầng

| Finding SAST | Dòng bị đánh dấu | Nguyên nhân cần tìm | Hướng sửa và test |
| --- | --- | --- | --- |
| SQL injection | jdbcTemplate.query(sql, ...) | Biến sql chứa input đã nối thành cú pháp | Parameter binding ở repository; integration test query |
| DOM XSS | element.innerHTML = value | value đến từ URL/API chưa được kiểm soát | textContent nếu chỉ cần text; DOM regression |
| OS command | ProcessBuilder("sh","-c",command) | Input đi vào command string cho shell | Bỏ shell, argv/API có cấu trúc, allowlist và test |
| NoSQL operator injection | collection.find(req.body.filter) | Client điều khiển query document | Schema strict, filter server-side và authz |
| Trả dữ liệu nhạy cảm | res.json(entity) | Serializer đưa field nội bộ vào response | DTO allowlist/response contract và test keys |
| Path traversal | Files.readString(base.resolve(input)) | Path không được ràng buộc đúng thư mục | Ràng buộc canonical path, quyền file và fixture test |

Đừng **sửa riêng dòng scanner chỉ ra** nếu root cause nằm ở helper dùng chung. Ví dụ, nếu nhiều controller gọi repository tự ghép SQL, việc chặn input ở một controller **không xử lý những đường gọi còn lại**. Sửa tại **điểm giữ ranh giới tin cậy** rồi kiểm tra các caller.

### Sai lầm “thêm sanitizer tên hay” để làm mất alert

Nếu một rule coi hàm tên sanitize là đã bảo vệ, việc đặt một wrapper rỗng hoặc chỉ gọi trim có thể làm scanner im lặng nhưng không thay đổi ngữ nghĩa bảo mật. **Test phải kiểm chứng cách dữ liệu tới sink**: SQL có placeholder và bound values; HTML được render như text; API không trả field nhạy cảm; operation trái quyền không tạo side effect.

## 15. Kiểm thử hồi quy cho ví dụ Java/Spring

Không cần phát một payload nguy hiểm vào production để xác minh **query dùng tham số hóa**. Với integration test trên database thử, có thể kiểm tra dữ liệu nhập có ký tự đặc biệt vẫn được xem là giá trị, kết quả tìm kiếm đúng và tenant được giới hạn theo nghiệp vụ.

### 15.1. Unit test cho repository adapter

Một cách kiểm tra cấu trúc là mock JdbcTemplate:

~~~java
// Ví dụ minh họa JUnit + Mockito, giả định có repository và rowMapper.
@Test
void searchUsesBoundParameter() {
    String searchedName = "Demo O'Reilly";
    repository.searchByName(searchedName);

    verify(jdbcTemplate).query(
        eq("SELECT id, name FROM customers WHERE name = ?"),
        same(rowMapper),
        eq(searchedName)
    );
}
~~~

**Giới hạn:** đây là test minh họa cho lời gọi query có binding, không chứng minh database policy, object authorization hoặc mọi biến thể SQL của ứng dụng. Trong dự án thật cần đầy đủ imports, cấu hình mock/fixture và phiên bản overload phù hợp.

### 15.2. Integration test trên database thử

1. Tạo hai bản ghi tổng hợp, có giá trị tên chứa ký tự đặc biệt nhưng không dùng dữ liệu người thật.
2. Gọi repository qua service bằng chuỗi thử.
3. Kiểm tra kết quả **đúng một giá trị nghiệp vụ**, không làm thay đổi cấu trúc câu SQL.
4. Nếu API đa tenant, thử tenant A/B với quyền riêng, bảo đảm kết quả không lẫn.
5. Xác minh query timeout/limit và log không ghi credential.
6. Chạy lại SAST trên commit sửa để kiểm tra rule/path liên quan.

### 15.3. Lưu evidence retest

~~~text
Finding ID       : SAST-DEMO-014
Original commit  : example-before-sha
Original sink    : CustomerRepository.searchByName()
Fix commit       : example-after-sha
Fix strategy     : Prepared SQL with bound parameter
Unit test        : searchUsesBoundParameter — PASS
Integration test : search with synthetic data — PASS
SAST rerun       : completed, rule coverage recorded
Verdict          : resolved / verified in fixed build
~~~

Việc một SAST rule không còn xuất hiện **chỉ có nghĩa trong phạm vi quét đó không còn finding ấy**. Kết luận verified đáng tin hơn khi đi kèm code diff, test và xác nhận đúng bản deploy.

## 16. Tự động hóa việc đọc findings trong CI/CD

~~~mermaid
flowchart LR
    PR["Pull request / commit"] --> SCAN["Semgrep + CodeQL"]
    SCAN --> OUT["JSON/SARIF + tool/config metadata"]
    OUT --> N["Normalize file/line/rule/source/sink"]
    N --> C["Compare baseline / deduplicate"]
    C --> T["Triage, owner, impact, root cause"]
    T --> G{"Policy gate"}
    G -->|Fix| FIX["Code change + regression tests"]
    FIX --> PR
    G -->|Approved| D["Deploy staging + DAST khi phù hợp"]
    D --> R["Retest / report / cleanup"]
~~~

### 16.1. Chuẩn hóa mà không làm mất trace

Một record quản trị nội bộ có thể lưu:

~~~yaml
sast_finding:
  id: "demo-sast-014"
  tool: "CodeQL"
  query_id: "example/java/dynamic-sql"
  repository: "demo-monorepo"
  service: "customer-api"
  revision: "example-commit-sha"

  primary_location:
    path: "services/customer-api/src/main/java/demo/repo/CustomerRepository.java"
    line: 18
    function: "searchByName"

  flow:
    source: "CustomerController.search(q)"
    propagation:
      - "CustomerService.search(q)"
      - "CustomerRepository.searchByName(q)"
    sink: "jdbcTemplate.query(sql, rowMapper)"
    runtime_confirmed: false

  assessment:
    tool_severity: "error"
    verdict: "needs-information"
    business_impact: "not-assessed"
    owner: "customer-api-team"

  remediation:
    plan: "Use SQL parameter binding and add regression tests"
    retest_status: "pending"
~~~

Đây là **YAML nội bộ minh họa**, không phải định dạng CodeQL/Semgrep đọc trực tiếp. Các field ví dụ là diễn giải triage, không có nghĩa engine tự cung cấp mọi bước hoặc business impact. Giữ cả **raw SARIF/JSON an toàn** và reference tới scan run để tránh mất bằng chứng.

### 16.2. Fingerprint, baseline và kết quả trùng

- Hai scanner báo cùng sink có thể là **hai quan sát của một root cause**, nhưng phải xác minh source/commit/đường gọi.
- Hai kết quả cùng CWE ở hai function khác nhau **chưa chắc trùng**.
- Fingerprint có thể đổi khi code được format, di chuyển file hoặc ruleset cập nhật.
- Khi so sánh theo PR diff, phải bảo đảm quy tắc thực sự quét cả vị trí cần thiết; “new findings only” không chứng minh phần cũ an toàn.
- Với remediation tại helper chung, phải retest **mọi caller và endpoint có liên quan**.

### 16.3. Gate phải phân biệt lỗi thật và lỗi chạy tool

| Trạng thái | Ý nghĩa | Xử lý |
| --- | --- | --- |
| **COMPLETED_NO_FINDINGS** | Không có finding theo ruleset và scope đã chạy | Ghi độ phủ, không chứng nhận toàn bộ hệ thống an toàn |
| **COMPLETED_WITH_FINDINGS** | Có cảnh báo SAST để triage | Quyết định theo mức rủi ro/độ tin cậy đã xác minh |
| **INCOMPLETE_PARSE/BUILD** | File không được parse/extract đầy đủ | Sửa build/config; không coi là PASS |
| **INCOMPLETE_COVERAGE** | Bỏ sót ngôn ngữ, thư mục hoặc rule quan trọng | Bổ sung phạm vi, không ẩn trong tổng số findings |
| **TOOL_FAILURE** | Runner/scan bị lỗi, timeout | Tách khỏi verdict bảo mật |
| **RISK_ACCEPTED** | Vấn đề có thật được phê duyệt ngoại lệ có hạn | Lưu owner, scope, expiry và kiểm soát bù trừ |
| **VERIFIED_FIXED** | Có code fix + test/retest hợp lệ | Đóng ticket với bằng chứng và revision |

**Chỉ số hữu ích:** thời gian triage, thời gian khắc phục, tỷ lệ false positive sau xác minh, số luồng dataflow mới theo risk, file/ngôn ngữ được quét và độ bao phủ endpoint/role của DAST bổ sung. Đừng dùng **số finding giảm** làm KPI duy nhất: có thể do ruleset hoặc scan coverage thay đổi.

## 17. Bài tập 1 — Đọc một finding Semgrep

Bản ghi:

~~~text
Tool      : Semgrep
Rule      : demo.javascript.dom-html-sink
Path      : src/ui/notice.js
Start     : line 14, column 3
Severity  : WARNING
Code      : noticeElement.innerHTML = message
Message   : Review an HTML parsing sink
Commit    : example-commit-a
~~~

### Câu hỏi

1. Bạn biết chắc điều gì từ bản ghi?
2. Có thể khẳng định message là dữ liệu người dùng chưa kiểm soát không?
3. Cần mở những dòng code nào để xác minh?
4. Nếu message được tạo từ một object cố định do developer viết, verdict có thể là gì?
5. Nếu message lấy từ URL query và chỉ cần hiển thị text, hướng sửa nào hợp lý?

### Đáp án

1. Biết rule khớp ở **src/ui/notice.js**, dòng 14, với một lời gán vào **innerHTML** trong commit A. Severity là mức do rule gán.
2. **Không.** Đây chỉ là structural match; chưa có nguồn/trace.
3. Đọc function chứa dòng 14, nơi message được khởi tạo, caller, sanitizer/validation, đường render và các helper liên quan.
4. Nếu HTML hoàn toàn cố định, không thể bị dữ liệu ngoài tác động và bối cảnh được chứng minh, có thể là **false positive cho rủi ro XSS** dù pattern vẫn khớp.
5. Dùng **textContent** và thêm DOM test rằng marker HTML chỉ được hiển thị như văn bản.

## 18. Bài tập 2 — Đọc một đường CodeQL qua ba tệp

~~~text
Tool      : CodeQL (kết quả mô phỏng)
Query     : example/java/dynamic-sql
Source    : CustomerController.java:12 @RequestParam q
Step 1    : CustomerService.java:11 q.trim()
Step 2    : CustomerRepository.java:17 SQL text + q
Sink      : CustomerRepository.java:18 jdbcTemplate.query(sql, ...)
Commit    : example-commit-b
~~~

### Câu hỏi

1. Tại sao q.trim() không nhất thiết là sanitizer cho SQL?
2. Primary location có thể ở sink dù lỗi bắt đầu từ source không?
3. Nếu phương thức repository chuyển sang SQL có placeholder và bound values, nên đánh giá thế nào?
4. Nếu scanner không thấy wrapper QueryService, bạn có được kết luận an toàn không?
5. Sau sửa, cần lưu bằng chứng nào trong ticket?

### Đáp án

1. trim() chỉ chuẩn hóa khoảng trắng; SQL injection liên quan dữ liệu trở thành **cú pháp SQL**, không phải có/không có khoảng trắng ở đầu chuỗi.
2. **Có.** Location chính thường gắn với nơi rủi ro biểu hiện. Source và bước truyền có thể nằm ở file khác.
3. **Parameterization đúng** là cách sửa chính cho giá trị SQL; xác minh API/binding, test hồi quy và dữ liệu/permission riêng. Nếu rule tiếp tục báo, kiểm tra model trước khi coi là lỗi thật.
4. **Không.** Thiếu model wrapper có thể tạo false negative; cần đọc implementation và kiểm thử.
5. Lưu original rule/path, commit trước/sau, code fix, kết quả unit/integration test, retest SAST và scope/coverage.

## 19. Bài tập 3 — Khi hai báo cáo khác nhau

Giả sử:

- **Semgrep** đánh dấu một lời gọi helper ở src/api/CustomerApi.java theo pattern.
- **CodeQL** báo đường source → helper → repository sink.
- **ZAP** trên staging trả HTTP 400 cho một request sai kiểu và không có finding.

**Có thể kết luận “CodeQL sai, vì ZAP không tìm thấy lỗi” không?** Không. Có nhiều khả năng:

- DAST chưa đưa được input tới đường xử lý có vấn đề.
- ZAP đang chạy **revision khác** với SAST.
- Validation ở một nhánh chặn request được thử nhưng đường khác chưa được kiểm tra.
- Rule SAST không mô hình hóa sanitizer/binding của helper.
- Bản staging thật sự đã được sửa trong khi scan tĩnh dùng commit cũ.

**Hướng xử lý:** đồng bộ commit/deploy, xem rule và trace, kiểm tra đường code theo phương pháp source–sink, thêm unit/integration test đúng ranh giới và dùng DAST có kiểm soát trên fixture khi cần. Không bỏ phiếu theo số công cụ cảnh báo.

## 20. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ đọc severity | Ưu tiên sai và false positive | Đọc rule, path, evidence và business impact |
| Sửa theo số dòng nhưng không khóa commit | Chỉnh nhầm code | Xác định repository/commit/function |
| Coi primary location là root cause duy nhất | Bỏ sót helper/caller liên quan | Đi xuôi và ngược dataflow |
| Nhầm call graph với dataflow | Khẳng định dữ liệu tới sink sai | Theo dõi biến/đối số và field cụ thể |
| Coi trim, lowercase hoặc HTML escaping là sanitizer mọi nơi | Sửa sai ngữ cảnh | Xác định sink rồi chọn biện pháp đúng |
| Coi path CodeQL là trace runtime | Khẳng định khai thác không có bằng chứng | Xem path là mô hình tĩnh, test khi cần |
| Coi Semgrep structural match là taint proof | Kết luận XSS/injection quá mức | Xác định loại rule và xem source |
| Coi thiếu codeFlows là không có luồng nguy hiểm | False negative | Kiểm tra loại query và framework coverage |
| Sửa file dist/generated | Bản build sau ghi đè | Sửa source/template gốc |
| Đóng finding vì rule không còn báo | Vấn đề có thể di chuyển hoặc scope đổi | Test fix và so sánh coverage/ruleset |
| Gộp mọi finding cùng CWE | Mất lỗi độc lập | Gom theo root cause và vị trí/luồng |
| Chép token, PII, secret vào ticket | Gây rò rỉ mới | Redact và lưu evidence tối thiểu |
| DAST không báo nên bỏ finding SAST | Bỏ sót đường chưa được chạy | Đối chiếu revision, role và request coverage |
| Pipeline lỗi build nhưng báo 0 findings | Che phủ thiếu nghiêm trọng | Gate riêng cho incomplete/tool failure |

## 21. Checklist trước khi bàn giao finding SAST

**Định vị**

- [ ] Đã xác nhận tool/version/ruleset và rule/query ID.
- [ ] Có repo/service/module, commit SHA, path, line/column và function.
- [ ] Đã mở vùng mã xung quanh; không chỉ nhìn screenshot highlight.
- [ ] Nếu file generated, đã tìm nơi tạo mã nguồn thực.
- [ ] Đã kiểm tra file/ngôn ngữ nào bị exclude hoặc parse/build lỗi.

**Dấu vết dữ liệu**

- [ ] Biết finding là pattern, dataflow/taint hay cấu hình.
- [ ] Đã định vị source, propagation và sink; ghi bước còn thiếu.
- [ ] Đã phân biệt call graph với luồng giá trị cụ thể.
- [ ] Đã kiểm tra type/schema, sanitizer, parameter binding và authorization đúng context.
- [ ] Đã rà helper, wrapper, callback và những caller khác của sink.
- [ ] Đã phân biệt path tĩnh với bằng chứng thực thi ở runtime.

**Kết luận và sửa**

- [ ] Đã ghi rõ điều tool quan sát và điều còn cần xác minh.
- [ ] Verdict có lý do: true positive, false positive, needs information hoặc trạng thái khác.
- [ ] Hướng sửa nhắm vào root cause, không chỉ suppress rule.
- [ ] Có owner, mức ưu tiên theo policy, commit sửa và tiêu chí chấp nhận.
- [ ] Unit/integration regression test kiểm chứng hành vi, không chỉ làm mất alert.
- [ ] Nếu cần DAST, đã giới hạn staging, role, dữ liệu, RPS và request budget.

**CI/CD và báo cáo**

- [ ] Đã lưu raw JSON/SARIF an toàn và normalized finding có link scan run.
- [ ] Không để lộ cookie/token/API key, dữ liệu cá nhân trong artifact.
- [ ] Khi so sánh hai lần quét, đã kiểm tra khác biệt ruleset và coverage.
- [ ] Tool failure hoặc parse/build incomplete không được đánh dấu PASS.
- [ ] Retest ghi đúng commit/deploy và vẫn kiểm tra các caller/operation liên quan.

## Ghi nhớ

Đọc một báo cáo SAST hiệu quả là **lần theo bằng chứng từ vị trí tệp và dòng mã tới ý nghĩa của luồng dữ liệu**, chứ không chỉ đọc tên lỗi hoặc severity. **Semgrep** có thể cho thấy một match cấu trúc và, ở các rule phù hợp, dấu vết taint; **CodeQL** có thể trình bày path trong SARIF/codeFlows khi truy vấn hỗ trợ. Hãy xác định **source, từng bước propagation, sink, kiểm soát đúng ngữ cảnh và commit đang được phân tích**. Một dấu vết tĩnh không tự chứng minh khai thác runtime, nhưng cũng không thể bị phủ nhận chỉ vì một phép thử DAST không phát hiện lỗi. Kết luận đáng tin cần **review code, kiểm thử hồi quy, độ phủ và bản sửa đúng nguyên nhân**, được ghi rõ trong quy trình DevSecOps/CI/CD.

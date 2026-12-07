# Đọc dấu vết đường đi dữ liệu của phát hiện bảo mật

## 1. Vì sao một cảnh báo CodeQL cần được đọc như một đường dữ liệu?

Trong hệ thống API, lỗi bảo mật thường không nằm gọn trên một dòng. Dữ liệu từ tham số HTTP có thể đi qua controller, service, thư viện tiện ích và repository trước khi trở thành câu SQL, đường dẫn file, URL outbound hoặc đối số thực thi lệnh. Một công cụ chỉ chỉ ra **sink** có thể làm người đọc không hiểu **nguồn nào** đã đưa dữ liệu tới đó. **CodeQL** sử dụng mô hình mã nguồn và phân tích luồng dữ liệu để hỗ trợ tìm và trình bày những kết nối như vậy.

Giả sử CodeQL báo: *“Giá trị từ HTTP request có thể đến đối số câu SQL được thực thi không an toàn”*. Tại chỗ gọi `executeQuery`, người lập trình chỉ thấy biến `sql`. Một **dấu vết đường đi dữ liệu (data-flow path/trace)** có thể gợi ý những bước: request parameter → controller argument → service parameter → string concatenation → JDBC execution. Muốn quyết định sửa, chấp nhận hay loại cảnh báo, người đọc phải hiểu **từng bước**, kiểm tra **điều kiện thực thi**, **sanitization** và **mức độ tác động thực tế**.

Trong chương **SAST với CodeQL** của mô-đun **DEVSECOPS_SAST_DAST**, mục tiêu chính là **đọc, giải thích và xác minh trace**, không phải chỉ thuộc tên rule hoặc biết bấm nút xem alert. Bài cũng chỉ ra khi nào nên kết hợp **Semgrep** để nhận diện mẫu, **OWASP ZAP** và API tests để kiểm chứng ứng dụng đang chạy, và cách đưa kết quả có bằng chứng vào **CI/CD**.

**Lưu ý cốt lõi:** đường CodeQL hiển thị là **một đường khả dĩ theo mô hình phân tích tĩnh**, **không phải bản ghi các bước đã xảy ra ở runtime**. Kết quả phụ thuộc phiên bản CodeQL, query pack, database extraction, mô hình source/sink/flow/sanitizer và phạm vi build. Một trace rõ ràng giúp xác minh nhanh hơn, nhưng **không tự chứng minh hệ thống đã bị khai thác**.

## 2. Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt **finding**, **problem**, **path-problem**, **source**, **sink**, **data-flow node**, **edge**, **taint step** và **call path**.
2. Đọc một trace CodeQL từ nguồn tới sink, truy ngược từng tham số, return value, phép gán, chuỗi nối và wrapper.
3. Phân biệt **value-preserving data flow**, **taint tracking**, **control-flow feasibility** và **runtime execution**.
4. Đối chiếu source–sink trace với guard, validation, sanitization, framework và business/security invariant.
5. Nhận biết false positive, false negative, duplicate, thiếu coverage hoặc model sai mà không coi report rỗng là an toàn.
6. Đọc các thành phần liên quan trong SARIF như `ruleId`, `locations`, `codeFlows` và `threadFlows` khi report thực sự cung cấp.
7. Xác minh bản sửa SQLi, SSRF, XSS hoặc authz bằng code review, test và runtime evidence đúng artifact.
8. Ghi quyết định triage có thể truy vết và tích hợp CodeQL cùng Semgrep/ZAP vào quality gate CI/CD.

## 3. Phân biệt alert có vị trí với alert có đường đi

Một cảnh báo CodeQL có thể chỉ một **vị trí** cần review, hoặc có **đường đi dữ liệu** giải thích quan hệ nguồn → sink. Không phải mọi rule đều có trace.

| Dạng kết quả | Thường thể hiện | Người review cần hỏi |
|---|---|---|
| **Problem/location alert** | Một vị trí code/config vi phạm điều kiện query | Mẫu này có thực sự nguy hiểm trong ngữ cảnh không? |
| **Path-problem/data-flow alert** | Một đường mô hình hóa từ source tới sink, có bước trung gian | Đường truyền có hợp lệ? Có guard, sanitizer, path bất khả thi? |
| **Multiple paths/related results** | Nhiều đường hoặc cùng root cause ở các vị trí | Cùng logical vulnerability hay nhiều vấn đề khác nhau? |
| **No finding** | Không có result trong report đã quét | Tool/query/model/coverage đã chạy đủ chưa? |
| **Incomplete/failed analysis** | Build DB, query hoặc report gặp vấn đề | Không được kết luận không có lỗ hổng |

Trong các query CodeQL dùng để báo đường, metadata thường liên quan `@kind path-problem` và phần query xây dựng `PathGraph`; tuy nhiên **cách hiển thị đường đi tùy query, SARIF producer và giao diện code scanning**. Với một result chỉ có location, đừng tự bịa rằng công cụ đã chứng minh được dataflow.

### 3.1. Tên cảnh báo không thay nội dung trace

Một alert mang nhãn “SQL injection” có thể là **dòng input tới SQL text**. Nó không tự cho biết DB role có quyền gì, route có public không, có validation ngoài mô hình không, hoặc attacker đã truy cập dữ liệu. Nên đọc **query help, source, sink, assumptions và security context**, không quyết định từ title/severity.

## 4. Ngôn ngữ của một data-flow trace: source, step, sink

| Thuật ngữ | Ý nghĩa trong trace | Ví dụ Java/Spring |
|---|---|---|
| **Source** | Node mà query xem là điểm bắt đầu dữ liệu không tin cậy | `request.getParameter("ref")` |
| **Propagation step** | Quan hệ từ một node sang node tiếp theo theo data-flow/taint model | `ref → search(ref) → repository.search(ref)` |
| **Transformation** | Dữ liệu được xử lý nhưng ảnh hưởng có thể còn | Nối `"SELECT ... '" + ref` |
| **Sink** | Node query xem là chỗ sử dụng nhạy cảm | Đối số SQL text của `Statement.executeQuery` |
| **Sanitizer/barrier** | Điều kiện/chuyển đổi mà model xem là chặn luồng nguy hiểm | Chuyển user input thành enum/giá trị được ràng buộc đúng semantics |
| **Guard** | Kiểm tra điều kiện/authorization có thể làm path không chạy được | Feature flag, role check, owner/tenant policy |
| **Path node** | Đơn vị biểu diễn trong đường do query tạo | Argument, local variable, return, field |
| **Path edge** | Bước mô hình hóa kết nối hai path nodes | Assignment, parameter passing, return, taint step |
| **Finding location** | Vị trí được báo chính, thường gần sink | Dòng thực thi SQL |

**Không mặc định node đầu tiên là “attacker thực sự kiểm soát”**. Một query có thể đánh dấu toàn bộ method parameter ở API framework là source theo convention. Cần xác định liệu request thực tế có lấy giá trị từ client và có ràng buộc ở tầng trước không.

## 5. Sơ đồ tổng quan: trace là một đường được chọn trong đồ thị

```mermaid
flowchart LR
    A["HTTP request: reference"] --> B["Controller method argument"]
    B --> C["OrderService.search(reference)"]
    C --> D["OrderRepository.search(reference)"]
    D --> E["SQL string concatenation"]
    E --> F["JDBC Statement.executeQuery(sql)"]
    G["CodeQL source model"] -.-> A
    H["CodeQL propagation model"] -.-> C
    I["CodeQL sink model"] -.-> F
    F --> J["Finding: review potential SQL injection"]
    J --> K["Human validates guard, exploit prerequisites, impact"]
```

**Đồ thị thực có thể có rất nhiều nhánh.** Giao diện thường hiển thị một đường nổi bật hoặc vài đường có ích; nó không cần liệt kê mọi source–sink combination. Một path do analyzer hiển thị **không bảo đảm** mọi nhánh sẽ được thực thi như vậy ở runtime, cũng không chứng minh các nhánh khác không tồn tại.

## 6. Ví dụ xuyên suốt: HTTP request tới câu SQL động

Giả sử một service Java/Spring sử dụng chuỗi do khách hàng cung cấp để tra đơn hàng. Mã sau **cố ý không an toàn** để luyện đọc trace, không triển khai vào sản phẩm:

```java
@RestController
class OrderController {
    private final OrderService service;

    @GetMapping("/api/orders/search")
    public List<OrderDto> search(@RequestParam String reference) {
        return service.searchByReference(reference);
    }
}

class OrderService {
    private final OrderRepository repository;

    public List<OrderDto> searchByReference(String reference) {
        String normalized = reference.trim();
        return repository.findMatching(normalized);
    }
}

class OrderRepository {
    private final Connection connection;

    public List<OrderDto> findMatching(String reference) throws SQLException {
        String sql = "SELECT id, reference FROM orders WHERE reference = '"
                   + reference + "'";
        try (Statement stmt = connection.createStatement();
             ResultSet rs = stmt.executeQuery(sql)) {
            return mapRows(rs);
        }
    }
}
```

Mã được rút gọn để tập trung vào dataflow, chưa trình bày constructor, exception handling của các lớp trên và owner/tenant policy. Trong ứng dụng thật, ngoài SQL injection còn cần kiểm tra **quyền trên từng đơn hàng**, bởi sửa SQL binding không đồng nghĩa sửa BOLA.

### 6.1. Những điều đã có thể suy từ mã

- `reference` là input HTTP do caller cung cấp trong route này.
- `trim()` chỉ bỏ whitespace ở đầu/cuối, **không bảo đảm** input an toàn để trở thành cấu trúc SQL.
- `reference` được ghép vào `sql` rồi truyền cho `Statement.executeQuery`.
- Không thấy parameter binding trong ví dụ; câu SQL được tạo bằng thao tác nối chuỗi.
- Tác động cuối cùng phụ thuộc DB permissions, đối tượng được truy vấn, route access, framework và các kiểm soát khác.

**Chưa thể kết luận** ai có thể gọi route ở production, những query/data nào DB role được phép đọc hoặc exploit đã xảy ra. Cần phân biệt **bằng chứng source code** với **bằng chứng impact runtime**.

## 7. Đọc trace từ trên xuống: một bảng từng bước

Một path **minh họa** tương ứng ví dụ trên:

| Bước | Code/location giả định | Diễn giải dataflow | Câu hỏi xác minh |
|---:|---|---|---|
| 1 | `OrderController.search(reference)` | `reference` vào từ HTTP binding | Có auth/validation trước controller không? |
| 2 | `service.searchByReference(reference)` | Argument truyền vào service | Có wrapper thay đổi giá trị không? |
| 3 | `OrderService.searchByReference(String reference)` | Parameter nhận dữ liệu | Parameter có phải đúng lời gọi từ route? |
| 4 | `reference.trim()` | Input đổi hình thức nhưng còn nội dung do caller chi phối | `trim` có loại rủi ro SQL structure không? |
| 5 | `repository.findMatching(normalized)` | Argument truyền tới repository | Có allowlist ở code bị ẩn trong trace không? |
| 6 | `"SELECT ..." + reference + "'"` | Chuỗi SQL được tạo bằng input | Đây là bind value hay SQL text? |
| 7 | `stmt.executeQuery(sql)` | Sink xử lý SQL text | Kiểu `stmt`, DB role và reachable path? |

**Điều quan trọng:** đánh dấu mỗi bước là **đã xác minh bằng source**, **do model suy ra**, hay **còn chưa rõ**. Với một trace dài, các bước tham số và return có thể được rút gọn trong UI. Khi cần, mở code tại **cả caller và callee** để kiểm tra cách truyền dữ liệu thật.

## 8. Cách đọc source: input từ đâu và ai điều khiển?

Source trong các query bảo mật có thể là:

- HTTP request: `@RequestParam`, `@PathVariable`, header, cookie, JSON body.
- Servlet: `HttpServletRequest.getParameter`, `getHeader`, `getInputStream`.
- Webhook payload, message queue, dữ liệu từ đối tác.
- File upload, environment/config hoặc database content **nếu trust boundary yêu cầu**.
- Nguồn khai báo tùy biến trong CodeQL model cho framework nội bộ.

Với mỗi source hãy ghi:

1. **Method/route thực:** GET/POST nào, URL nào, version và handler nào?
2. **Actor:** anonymous, user thường, support, admin hay service account?
3. **Nguồn đầu vào:** caller gửi giá trị tự do hay chỉ ID/enum được server giới hạn?
4. **Giới hạn nguồn:** size, charset, parser, schema validation, pre-auth middleware.
5. **Khả năng tới được:** route có được deploy/enable không, có feature flag hay proxy chặn không?
6. **Mức tin cậy:** attacker-controlled, untrusted third-party, partially trusted hay server-generated?

### 8.1. Ví dụ source nhìn giống request nhưng chưa phải attacker-controlled

Một controller có thể nhận `@RequestParam String sort` rồi **ánh xạ sort thành enum cố định** trước khi gọi repository. Nếu path graph nối tham số với một SQL builder nhưng bỏ qua bước mapping, cần review thực tế. Ngược lại, **chỉ có `@Validated` trên DTO** chưa đủ chứng minh mapping là allowlist với mọi kiểu SQL identifier.

## 9. Cách đọc sink: điểm nguy hiểm nằm ở đối số nào?

Sink là một node **được query chọn**, không phải mọi method có tên đáng sợ đều giống nhau.

| Nhóm sink | Ví dụ | Điều cần xem |
|---|---|---|
| **SQL query structure** | `Statement.executeQuery(sql)`, dynamic JPQL | SQL/JPQL text có bị input điều khiển cấu trúc? |
| **OS command** | `Runtime.exec(command)`, `ProcessBuilder(...)` | Operation/arguments có được server giới hạn? |
| **Network request** | `RestTemplate.getForObject(url, ...)` | Scheme/host/redirect/egress policy có hiệu lực? |
| **Filesystem** | `Files.readString(path)`, file response | Root/path, symlink, object-level authorization |
| **HTML/DOM output** | Template raw output, `innerHTML` | Contextual escaping và browser execution |
| **Deserialization** | Deserializer từ input không tin cậy | Type allowlist, dependencies, gadget/context |
| **Authorization-sensitive operation** | Repository fetch/update by ID | Có owner/tenant/field/role guard đúng không? |

CodeQL query có thể đặt sink ở **argument expression**, **receiver**, **API call** hoặc một **node tóm tắt** tùy định nghĩa query. Ví dụ với SQL injection, sink thường phải liên quan **text câu SQL**, không chỉ “giá trị dữ liệu được bind” vào prepared statement. Hãy đọc query help/source/sink model và xem **precise selected node**.

### 9.1. Method name giống nhau không bảo đảm cùng semantics

Một method tên `executeQuery` trên class tự viết chưa chắc là `java.sql.Statement`. Một wrapper `safeQuery(sql, args)` có thể bind values đúng nhưng tên trông nguy hiểm. Ngược lại, một method tên `findOrders` có thể thực thi raw SQL. **Kiểu đối tượng và implementation** quan trọng hơn chuỗi tên method.

## 10. Bước truyền dữ liệu: assignment, parameter và return

Trace thường đi qua một số cấu trúc cơ bản:

```java
String input = request.getParameter("q"); // source
String local = input;                     // assignment
String cleaned = local.trim();            // transformation
String sql = buildSql(cleaned);           // argument -> function -> return
statement.executeQuery(sql);             // sink
```

Đọc từng cạnh:

- `input → local`: giá trị được chép qua assignment.
- `local → local.trim()`: dữ liệu bị biến đổi; **taint có thể còn**.
- `cleaned → buildSql(cleaned)`: input vào parameter của hàm.
- `buildSql(...) → sql`: dữ liệu kết quả trở lại caller; cần mở implementation để biết có allowlist/binding không.
- `sql → executeQuery(sql)`: đầu vào có khả năng ảnh hưởng sink.

Đừng nhầm **function call path** với **data-flow path**. Call graph cho biết hàm có thể gọi hàm khác; dataflow cho biết **giá trị/ảnh hưởng của dữ liệu** có thể truyền giữa các node. Một lời gọi trong call graph không tự chứng minh argument cụ thể do HTTP input điều khiển.

## 11. Value-preserving flow khác taint tracking

Hai khái niệm dễ nhầm khi đọc kết quả CodeQL:

| Phân tích | Theo dõi | Ví dụ |
|---|---|---|
| **Value-preserving data flow** | Giá trị hoặc đối tượng được chuyển theo các bước được mô hình hóa tương đối trực tiếp | `x = userInput; process(x)` |
| **Taint tracking** | Ảnh hưởng của dữ liệu vẫn liên quan dù giá trị có biến đổi | `"SELECT ... '" + userInput + "'"` |
| **Control flow** | Các nhánh/đường thực thi có thể xảy ra | `if (authorized) { execute(...) }` |
| **Runtime trace** | Các thao tác thực sự xảy ra trong một lần chạy | Logs/spans sau khi gọi API thử nghiệm |

Ở ví dụ SQL, query text **không còn bằng** `reference`. Phân tích cần nhận biết **chuỗi query mới vẫn chịu ảnh hưởng** từ `reference` qua phép nối. Đó là kiểu thông tin taint tracking thường muốn biểu diễn.

### 11.1. Một bước trong trace không phải luôn là thao tác nguy hiểm

`String.trim()`, `toLowerCase()` hay chuyển giữa DTO/service có thể chỉ là bước trung gian. Không đánh dấu cả method là vulnerability. Tập trung vào **dữ liệu không tin cậy có thể kiểm soát phần nào của sink** và **đã có một ranh giới biến đổi/validation nào thực sự bảo đảm invariant hay chưa**.

## 12. Đọc một path graph có nhánh và đường rút gọn

```mermaid
flowchart TD
    A["Request parameter q"] --> B["Controller: normalize(q)"]
    B --> C["Service.search(q)"]
    C --> D{"Nhánh code path"}
    D --> E["Repository.rawQuery(q)"]
    D --> F["Repository.preparedQuery(q)"]
    E --> G["String concatenation"]
    G --> H["Statement.executeQuery(sql)"]
    F --> I["PreparedStatement.setString(1, q)"]
    I --> J["PreparedStatement.executeQuery()"]
    H --> K["SQL text sink candidate"]
    J --> L["Value bound as data, not SQL structure"]
```

Một graph có thể chứa cả đường không an toàn và đường dùng bind parameter đúng. **Nếu CodeQL chọn một path qua `rawQuery`**, reviewer phải tìm điều kiện nào khiến path đó được dùng: flag, role, input type, runtime configuration? Nếu rawQuery là nhánh chết trong build đang phát hành, triage khác với khi public route gọi nó thường xuyên. Nếu path khả dĩ theo mô hình nhưng không thể chạy do các guard liên quan, có thể là false positive **trong scope đã chứng minh**, không phải kết luận để dismiss mọi path khác.

## 13. Trình tự thao tác đọc path trong giao diện code scanning

Tên nút có thể khác giữa CodeQL CLI, VS Code extension, GitHub code scanning và công cụ import SARIF. Tuy vậy quy trình đọc ổn định:

1. **Mở alert** và ghi rule/query ID, severity, ngôn ngữ, file và commit tương ứng.
2. Xem liệu result có **data-flow path/code flow** không. Không giả định mọi alert có nút mở trace.
3. Xác định **source** đầu path: expression, type, method và trust boundary.
4. Đi tuần tự qua các **trung gian**, mở file/hàm ở cả hai phía khi gặp call/return.
5. Đánh dấu **transformation, assignment, conversion và object field** có ý nghĩa.
6. Tới **sink**: kiểm tra receiver type, đối số thực, API semantics và guard.
7. Đối chiếu **branch feasibility, auth/validation/sanitization, feature flags** bị rút gọn hoặc không mô hình hóa.
8. Kiểm tra **bối cảnh deploy**, dữ liệu/role/tài sản và tác động nếu sink có thể bị điều khiển.
9. Ghi **kết luận triage cùng bằng chứng**, trạng thái và bước fix/verification.

### 13.1. Tránh chỉ nhìn hai đầu mũi tên

Hai ảnh chụp “HTTP source” và “SQL sink” có thể che bước giữa là **allowlist hiệu quả**, hoặc ngược lại là một **helper làm mất kiểm soát**. Không kết luận trước khi đọc những bước cần thiết để hiểu data đã bị biến đổi thế nào.

## 14. Dấu hiệu trên đường: tham số, local, field và return

Khi click từng node, hãy phân loại:

| Node trong UI | Câu hỏi nên đặt | Lý do |
|---|---|---|
| `Parameter reference` | Caller nào truyền input? | Đối chiếu nguồn thật |
| `Argument expression` | Đối số thứ mấy và của overload nào? | Mô hình sink có đúng API không? |
| `Local variable` | Có được reassigned hoặc shadowed không? | Phân biệt cùng tên biến khác scope |
| `Field read/write` | Object instance nào? Mutable/shared state? | Alias có thể gây nhầm |
| `Return expression` | Hàm có nhiều return branches? | Kiểm tra điều kiện của path |
| `String concat/format` | Tainted input đi vào phần **cấu trúc** hay chỉ data? | Đánh giá injection |
| `Collection/map access` | Index/key hoặc value nào được lấy? | Mô hình hóa phần tử có chính xác không? |
| `Library summary` | Implementation thực hay model tóm tắt? | Kiểm tra độ tin cậy của đường |

**Số dòng không là danh tính ổn định của finding.** Refactor hoặc code formatting có thể dịch chuyển location; muốn liên kết lịch sử cần rule ID, source/sink, symbols, fingerprints và review khi cần.

## 15. Một bảng ghi chú trace giúp triage nhất quán

Đối với SQLi case ở phần 6, điền bảng:

| Tín hiệu | Bằng chứng tại code | Mức chắc chắn |
|---|---|---|
| Input đến từ client | `@RequestParam String reference` | Có ở ví dụ |
| Input đến service/repository | Lời gọi với `reference/normalized` | Có trong source |
| Bước trung gian loại rủi ro | Chỉ `trim()` | **Không** đủ làm SQL sanitizer |
| Sink là SQL text | `Statement.executeQuery(sql)` | Có |
| Values được bind | Không thấy `PreparedStatement` tại path này | Không ở ví dụ |
| Route production reachable | Không có thông tin deploy/auth | Chưa xác minh |
| DB quyền đọc/ghi | Không có DB grant/profile | Chưa xác minh |
| Rủi ro tenant/owner | Không thấy policy; SQL trả orders | Cần đánh giá riêng |

Phần cuối không thể tự chuyển từ “chưa xác minh” thành “an toàn” hay “đã khai thác”. Một kết luận chuẩn xác sẽ tách **kết luận tĩnh** và **mức tác động/khả năng khai thác**.

## 16. SARIF: định dạng mang thông tin đường đi khi được producer hỗ trợ

Trong nhiều pipeline, CodeQL xuất **SARIF (Static Analysis Results Interchange Format)** để hệ thống code scanning hoặc báo cáo nội bộ đọc. Các trường có thể gặp:

| Thành phần SARIF | Công dụng |
|---|---|
| `version` | Phiên bản SARIF, thường 2.1.0 trong báo cáo hiện đại |
| `runs[].tool.driver` | Tên/phiên bản công cụ, metadata query/rules |
| `runs[].results[]` | Các alerts/results của lượt phân tích |
| `ruleId` | Quy tắc sinh finding |
| `message.text` | Mô tả vấn đề từ query |
| `locations` | Vị trí chính của result |
| `codeFlows` | Các luồng được báo trong result nếu có |
| `threadFlows[].locations[]` | Chuỗi step/location trong một luồng được biểu diễn |
| `physicalLocation` | File URI/region của bước hoặc result |
| `partialFingerprints` | Trường fingerprint **nếu producer hỗ trợ** |
| `relatedLocations` | Tham chiếu bổ sung, không nhất thiết là toàn bộ path |

**Không giả định mọi SARIF có `codeFlows`.** Có các results chỉ có `locations`; UI có thể trình bày trace theo cơ chế riêng, hoặc import tool làm mất một phần metadata. Một số bước có thể có location trùng nhau hoặc metadata diễn giải riêng, không nên tự tạo “edge” nếu producer không cung cấp đủ.

## 17. Ví dụ đọc một SARIF codeFlow rút gọn

Đoạn JSON **minh họa giáo dục**, không phải output thực của CodeQL:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleCodeQLLikeProducer",
          "version": "PINNED_VERSION",
          "rules": [
            {
              "id": "java/example-unsafe-sql-flow",
              "shortDescription": {
                "text": "Potential request input in SQL text"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "java/example-unsafe-sql-flow",
          "level": "warning",
          "message": {
            "text": "Review request-derived data reaching SQL query text."
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "src/main/java/example/OrderRepository.java"
                },
                "region": {"startLine": 57}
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
                            "uri": "src/main/java/example/OrderController.java"
                          },
                          "region": {"startLine": 18}
                        },
                        "message": {"text": "Request reference enters here"}
                      }
                    },
                    {
                      "location": {
                        "physicalLocation": {
                          "artifactLocation": {
                            "uri": "src/main/java/example/OrderService.java"
                          },
                          "region": {"startLine": 33}
                        },
                        "message": {"text": "Value is passed to repository"}
                      }
                    },
                    {
                      "location": {
                        "physicalLocation": {
                          "artifactLocation": {
                            "uri": "src/main/java/example/OrderRepository.java"
                          },
                          "region": {"startLine": 57}
                        },
                        "message": {"text": "SQL text is executed here"}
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
```

Để đọc:

1. `ruleId` định danh **query** sinh cảnh báo.
2. `locations` chỉ nơi report nhấn mạnh, ở đây gần sink.
3. Trong `codeFlows`, `threadFlows[].locations[]` liệt kê các điểm của path do producer báo: controller → service → repository.
4. Có thể thiếu những bước nhỏ như assignment/return/trim do output được rút gọn; **không tự khẳng định chúng không tồn tại**.
5. Không xem các đường file và số dòng mẫu là tọa độ thật; cần mở **đúng version source** của scan.

### 17.1. Liên kết report với lần phân tích

SARIF alone có thể không chứa đầy đủ build provenance. Lưu manifest bên cạnh: **source SHA, CodeQL CLI version, query pack revision, DB creation status, language, module coverage, report SHA-256, runner ID và thời điểm**. Nếu report bị tải nhầm từ run khác, path có thể hợp lý nhưng không liên quan candidate đang cần đánh giá.

## 18. Đọc path ở CodeQL query: “path-problem” có nghĩa gì?

Với các query được viết để báo flow, CodeQL query có thể khai báo `@kind path-problem`, sử dụng mô hình DataFlow/TaintTracking và `PathGraph` để tạo kết quả nguồn–sink. Đoạn minh họa **hình thức query Java**:

```ql
/**
 * @name Example request-derived SQL text
 * @description Educational flow illustration; not a production rule.
 * @kind path-problem
 * @problem.severity warning
 * @id java/example-request-sql-flow
 */
import java
import semmle.code.java.dataflow.DataFlow
import semmle.code.java.dataflow.TaintTracking

module Config implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node source) {
    exists(MethodAccess call |
      call.getMethod().getName() = "getParameter" and
      source.asExpr() = call
    )
  }

  predicate isSink(DataFlow::Node sink) {
    exists(MethodAccess call |
      call.getMethod().getName() = "executeQuery" and
      sink.asExpr() = call.getArgument(0)
    )
  }
}

module Flow = TaintTracking::Global<Config>;
import Flow::PathGraph

from Flow::PathNode source, Flow::PathNode sink
where Flow::flowPath(source, sink)
select sink.getNode(), source, sink,
  "Review request input flowing into SQL query text."
```

**Cảnh báo về ví dụ:** đây là **phác thảo giảng dạy theo modular data-flow API**, cần kiểm tra khả năng compile trên phiên bản CodeQL và Java libraries/query packs thực tế trước khi sử dụng. Nó intentionally **rộng**: chỉ so method name `getParameter/executeQuery`, chưa ràng buộc declaring type, framework source, overload, sanitizer, query context hoặc version model. Có thể tạo nhiều false positives và false negatives. **Không dùng thẳng làm quality gate production.**

### 18.1. Đọc query để hiểu nguồn gốc kết quả

Chỉ cần nhìn các thành phần:

- `isSource`: định nghĩa **node nào** được xem là input không tin cậy.
- `isSink`: định nghĩa node nào nhạy cảm, ở đây argument đầu của method tên `executeQuery`.
- `TaintTracking::Global`: mô hình propagation taint rộng hơn direct local-value matching.
- `PathGraph`: hỗ trợ hiển thị đường đi cho dạng kết quả tương ứng.
- `flowPath(source, sink)`: yêu cầu tồn tại đường flow trong mô hình.
- `select`: gắn vị trí chính và source/sink của alert.

Khi cần kiểm chứng một alert thực, đọc **query help, source/sink specs và model code/overrides** của phiên bản đã dùng, không đoán toàn bộ logic từ tên rule.

## 19. Đường dữ liệu có thể không bao phủ mọi thực thi

Phân tích tĩnh là một **xấp xỉ**. Những nguyên nhân quan trọng:

1. **Framework callbacks** có thể được mô hình hóa chưa đầy đủ.
2. **Reflection, dynamic dispatch, dependency injection** làm call path khó xác định.
3. **Third-party libraries** có thể dùng mô hình/tóm tắt thay vì toàn bộ source.
4. **Native methods, network, message queues, RPC** thường cần mô hình xuyên ranh giới.
5. **Aliasing/mutable objects** khiến nhiều tham chiếu trỏ cùng dữ liệu.
6. **Control-flow/path feasibility** không luôn được chứng minh chính xác.
7. **Sanitizers/validators** có thể được mô hình hóa thiếu hoặc quá rộng.
8. **Build extraction** không đưa code cần thiết vào database.

Không có path không có nghĩa an toàn; có path không tự chứng minh nó sẽ chạy trên mọi request. Phải **tách giới hạn model** khỏi kết luận về mã thực.

## 20. Guard theo nhánh điều kiện: dữ liệu đến sink chưa chắc nhánh chạy được

Xem ví dụ:

```java
String value = request.getParameter("reference");
if (!featureFlags.isEnabled("legacySearch")) {
    return List.of();
}
if (!accessPolicy.canUseLegacySearch(currentUser)) {
    throw new AccessDeniedException("Not allowed");
}
String sql = "SELECT id FROM orders WHERE reference = '" + value + "'";
return runRawQuery(sql);
```

Trace có thể cho thấy **request input → SQL text**, nhưng reviewer cần xác định:

- `legacySearch` có bật ở environment nào? Có khả năng bật sau này?
- `canUseLegacySearch` kiểm tra role, tenant và state nào? Có bypass không?
- Route có thể được gọi bởi user không tin cậy hay chỉ job nội bộ?
- `runRawQuery` có thực sự dùng raw SQL hay bind lại theo cách an toàn?
- Nếu feature flag tắt hôm nay, policy yêu cầu sửa **latent vulnerability** trước khi bật sau này không?

**Không mặc định “guard tồn tại” là “guard đúng”.** Một feature flag tắt ở staging nhưng bật ở production có thể khiến kết luận khác nhau. Nếu chưa kiểm được điều kiện, trạng thái là **NEEDS_REVIEW**, không tự dismiss.

## 21. Sanitizer: phân biệt biến đổi dữ liệu và loại bỏ nguy cơ

Đây là phần dễ xảy ra false positive hoặc false negative nhất khi đọc trace.

| Biến đổi | Có bảo đảm an toàn cho SQL structure? | Vì sao? |
|---|---|---|
| `trim()` | Không | Chỉ xóa whitespace |
| `toLowerCase()` | Không | Chuyển case, vẫn user-controlled |
| `replace("'", "")` | Không đủ | Blacklist ký tự không thay binding an toàn |
| Regex allowlist cố định cho một enum | Có thể giảm rủi ro cho một input cụ thể | Phải xem dùng làm value hay SQL identifier |
| `PreparedStatement.setString` cho `?` | **Phù hợp cho SQL values** | Tách dữ liệu khỏi SQL structure |
| Server-side allowlist `ORDER BY` column | Phù hợp cho identifiers khi đúng map | Không cho client cung cấp token SQL tự do |
| HTML escaping | Phù hợp một số output contexts | Không là SQL sanitizer |
| URL encoding | Không | Encoding không tự chặn SSRF/SQLi |

### 21.1. Sai lầm “đã có validate nên path là false positive”

`@NotBlank` hoặc giới hạn độ dài không làm raw SQL concatenation an toàn. `@Pattern(regexp = "[A-Za-z0-9]+")` có thể là input restriction hữu ích cho business reference nhưng phải chứng minh invariant đó **đủ, không bị bypass và được áp trên đường thực**. Với SQL values, **parameter binding** vẫn là cách khắc phục chuẩn, tránh phụ thuộc các giả định validation mong manh.

### 21.2. Dataflow taint và sanitizer model không phải dữ liệu thật

Một query có thể coi một method là sanitizer/barrier; nếu implementation method đổi nhưng model chưa cập nhật, analyzer có thể **bỏ sót đường nguy hiểm**. Ngược lại, một sanitizer thực nhưng model chưa biết có thể tạo **false positive**. Cần review cả model và code khi trace bất thường.

## 22. Sửa gốc SQL Injection: prepared statement và kiểm chứng

Thay đoạn raw query:

```java
String sql = "SELECT id, reference FROM orders WHERE reference = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, reference);
    try (ResultSet rs = ps.executeQuery()) {
        return mapRows(rs);
    }
}
```

Ở đây input `reference` vẫn **đi đến database**, nhưng **như một value được bind**, không thành token SQL điều khiển cấu trúc query. Điều đó là điểm mấu chốt: **không phải mọi flow của untrusted data tới DB đều là SQL Injection**.

### 22.1. Kiểm tra không chỉ “alert biến mất”

1. CodeQL database chứa **fix commit** và đúng codepath.
2. CodeQL query pack tương đương được chạy và report hoàn chỉnh.
3. Đường cũ không còn đưa untrusted input vào raw SQL text.
4. Integration test dùng fixture synthetic xác nhận input bình thường trả đúng kết quả.
5. Negative test dữ liệu có ký tự đặc biệt được xử lý như **giá trị**, không đổi query semantics.
6. Kiểm tra owner/tenant policy riêng; parameter binding không tự sửa authorization.
7. Nếu staging được dùng, xác minh image digest gắn với fix commit.

**Không đóng `FIXED_VERIFIED` chỉ vì CodeQL không còn alert**, nếu file bị exclude, query pack đổi hoặc build database thiếu service.

## 23. JPQL/HQL và dynamic query: cùng nguyên tắc, sink khác

Một repository JPA có thể tạo JPQL:

```java
// Rủi ro nếu filterValue do caller kiểm soát.
String jpql = "SELECT o FROM Order o WHERE o.reference = '" +
              filterValue + "'";
List<Order> orders = entityManager.createQuery(jpql, Order.class)
                                  .getResultList();
```

Trong trường hợp này sink không phải `Statement.executeQuery` mà là `EntityManager.createQuery`. **Một CodeQL query chỉ mô hình JDBC Statement sẽ không bắt được mọi JPQL**. Cần xem query pack có model cho JPA/Hibernate và builder trong dự án không.

Sửa:

```java
List<Order> orders = entityManager.createQuery(
    "SELECT o FROM Order o WHERE o.reference = :reference", Order.class)
    .setParameter("reference", filterValue)
    .getResultList();
```

Nếu phần động là **tên cột/ORDER BY**, tham số query không thay được identifier; cần allowlist rõ. Trace nên được đọc theo **sink semantics** chứ không chỉ tìm chuỗi `createQuery`.

## 24. Tình huống SSRF: nguồn URL tới HTTP client

```java
@GetMapping("/api/preview")
public String preview(@RequestParam String targetUrl) {
    // Mẫu lab-only: không có destination policy.
    return restTemplate.getForObject(targetUrl, String.class);
}
```

Một trace CodeQL/taint có thể cho:

```text
HTTP request.targetUrl
  → PreviewController.preview(targetUrl)
  → RestTemplate.getForObject(targetUrl, String.class)
```

**Cần hỏi:** URL có do client tự do chọn? Có server-side allowlist scheme/hostname/port? Có xử lý redirects và DNS resolve/rebinding, private IP/egress policy đúng không? URL đã bị giới hạn vào domain test được phép chưa? Network outbound có thể tới đâu?

### 24.1. Một ví dụ false-positive candidate

Controller nhận `destinationId` nhưng map sang **constant URL được cấu hình sẵn**:

```java
URI uri = switch (destinationId) {
    case "catalog" -> URI.create("https://catalog.example.test/api");
    case "status"  -> URI.create("https://status.example.test/api");
    default -> throw new IllegalArgumentException("unsupported");
};
return restTemplate.getForObject(uri, String.class);
```

Nếu model nhầm `destinationId` là một URL tự do và nối source→sink mà không phản ánh mapping, cần xem trace và implementation. Tuy vậy, **constant allowlist** còn phải xét redirect/egress policy; không đóng issue chỉ vì nhìn thấy switch.

### 24.2. Xác minh DAST an toàn

Chỉ dùng các endpoint **thuộc quyền kiểm thử** trong staging cô lập, với allowlist network và request limits. Không thử trỏ tới internal metadata endpoints hay dịch vụ bên ngoài phạm vi. Có thể dùng **mock HTTP service** để chứng minh request chỉ đi tới đích được phép.

## 25. Tình huống OS command: sink có thể không cần shell để nguy hiểm

```java
@PostMapping("/api/reports/run")
public String run(@RequestParam String operation) throws Exception {
    Runtime.getRuntime().exec(operation); // cố ý nguy hiểm trong lab
    return "submitted";
}
```

Trace có thể bắt đầu ở `@RequestParam operation` và tới đối số của `Runtime.exec`. Khi triage:

1. `operation` là **tên hành động** hay **command string tự do**?
2. App có map sang server-side fixed operations không?
3. Có shell interpreter hay process trực tiếp; cách argument được xử lý thế nào?
4. Service chạy với quyền gì, trong sandbox/container nào?
5. Route có auth/role guard và allowlist không?
6. Có cách thiết kế không gọi OS command từ request không?

**Không suy “mọi `Runtime.exec` đều bị command injection”**: command constant có thể hợp lệ trong service nội bộ, nhưng vẫn là sink nhạy cảm. Ngược lại, dùng `ProcessBuilder` hoặc helper tự viết có thể vẫn nguy hiểm; query/model không hỗ trợ sẽ bỏ sót.

### 25.1. Cách sửa dựa trên operation IDs

API nên nhận **operation ID trong tập được phép**, ánh xạ tới action được server kiểm soát và kiểm tra role/arguments tường minh. Không chỉ regex bỏ vài ký tự hoặc rename biến để analyzer im lặng. Test negative cases không được phép thực thi commands tùy ý.

## 26. Tình huống XSS: dataflow tới HTML/DOM sink

Ở giao diện web:

```javascript
const message = new URLSearchParams(location.search).get("message");
document.getElementById("result").innerHTML = message;
```

Một query CodeQL cho JavaScript có thể mô hình hóa:

```text
URLSearchParams(...).get("message")  [source]
  → variable message                [propagation]
  → element.innerHTML = message     [sink]
```

### 26.1. Đọc đúng HTML context

- `innerHTML` parse chuỗi như markup; `textContent` hiển thị literal text.
- Nếu HTML do user kiểm soát là nghiệp vụ bắt buộc, cần sanitizer phù hợp và policy DOM sink.
- Một sanitizer đúng cho **HTML text** có thể không đúng cho **URL/attribute/JavaScript string**.
- **CSP là defense-in-depth**, không thay việc sửa unsafe DOM sink.
- Đường tĩnh có thể cần browser test với **marker vô hại** để xác minh DOM behavior; không thử payload phá hoại.

Đọc trace không chỉ hỏi “input tới sink chưa?” mà còn **sink thực xử lý dữ liệu theo context gì**. Một response JSON khác HTML response; cùng chuỗi input có tác động khác nhau.

## 27. BOLA/IDOR: khi data-flow path không thể thay chính sách quyền

```java
@GetMapping("/api/orders/{orderId}")
public OrderDto getOrder(@PathVariable String orderId) {
    return mapper.toDto(repository.findById(orderId));
}
```

Một static trace có thể nối `orderId` từ URL tới repository lookup. Điều này **không tự chứng minh** người dùng có quyền đọc order đó. CodeQL/đồ thị lời gọi hỗ trợ xác định **vị trí guard cần review**, nhưng object-level authorization đòi hỏi hiểu:

- **Actor:** Alice, Bob, Carol, service/system.
- **Tenant/owner:** order thuộc ai, ai có quyền truy cập?
- **Policy:** user thường được đọc order của mình hay cả tenant?
- **Guard location:** controller, service, repository hoặc RLS ở DB?
- **State:** draft, paid, archived, shared; quyền có thay theo state không?

### 27.1. Fixture và negative control

| Actor | Tenant | Order fixture | Marker |
|---|---|---|---|
| `alice-blue` | `tenant-blue` | `order-a` | `SYNTHETIC_ORDER_A` |
| `bob-blue` | `tenant-blue` | `order-b` | `SYNTHETIC_ORDER_B` |
| `carol-red` | `tenant-red` | `order-c` | `SYNTHETIC_ORDER_C` |

Positive control: Carol truy cập `order-c` hợp lệ. Negative control: Alice truy cập `order-c` bị từ chối theo policy và không thấy marker C ở response hoặc side effect. Nếu code đang deploy khác code được CodeQL quét, phép xác minh phải được đánh dấu **không tương đương**, không tự đóng finding.

**SQL parameter binding không giải quyết BOLA**, và một data-flow trace từ orderId tới repository không đủ để kết luận BOLA. Hai lớp bảo mật được kiểm riêng.

## 28. Phân biệt false positive, false negative và giới hạn model

| Hiện tượng | Ví dụ | Cần làm |
|---|---|---|
| **False positive candidate** | CodeQL cho rằng input tới raw sink nhưng ở đường thật có verified allowlist | Review guard/model và test, ghi bằng chứng |
| **False negative candidate** | Query không bắt sink trong `EntityManager.createQuery` | Kiểm tra scope/query pack/model |
| **Unreachable path** | Sink nằm trong feature tắt ở mọi target đang xét | Xác minh deploy/flags, xét latent risk |
| **Source không attacker-controlled** | Input được server map từ enum sang constant | Review trust boundary, không chỉ tên biến |
| **Sink khác semantics** | Wrapper dùng parameter binding an toàn | Xem implementation/type thật |
| **Model chưa cập nhật** | Framework mới, custom controller annotations | Cập nhật model/query pack hoặc custom test |
| **Coverage gap** | CodeQL DB build thiếu module | BLOCKED/NOT_ASSESSED, không là TN |
| **Duplicate path** | Nhiều trace cùng SQL sink/root cause | Dedupe logical issue, giữ occurrences |

Một kết luận `FALSE_POSITIVE` cần **chứng cứ rằng giả thuyết của alert sai trong scope rõ ràng**. Không thể dismiss chỉ vì “không reproduce” khi ZAP chưa đăng nhập hoặc feature flag chưa được biết.

## 29. False positive thường bắt đầu từ giả định sai của mô hình

Ví dụ:

```java
String userChoice = request.getParameter("sort");
String sortColumn = switch (userChoice) {
    case "date" -> "created_at";
    case "name" -> "customer_name";
    default -> "created_at";
};
String sql = "SELECT id FROM orders ORDER BY " + sortColumn;
```

Về kỹ thuật, `sortColumn` được chọn từ **constant allowlist**, không lấy SQL tokens tùy ý từ request. Nếu query báo SQL injection do theo dõi influence mà không hiểu switch mapping, reviewer cần chứng minh:

1. Không có branch khác cho phép chèn input tự do.
2. Ký tự SQL cuối cùng chỉ là một trong **literal tokens** được server chọn.
3. Không có query khác dùng `userChoice` raw.
4. Tập allowed columns không bị tải từ nguồn không đáng tin.
5. Behavior runtime phù hợp với allowlist.

Đó là một **candidate false positive cho SQL injection theo invariant đã khai báo**, không đồng nghĩa mọi thay đổi dynamic `ORDER BY` sau này sẽ an toàn. Ghi phạm vi và trigger review lại khi mapping đổi.

## 30. False negative có thể do thiếu cả source, propagation hoặc sink

Một result không được tạo khi query không nhìn thấy ít nhất một mắt xích:

```text
Source model missing?          [request/header/body chưa nhận dạng]
       ↓
Propagation model missing?     [custom wrapper, serialization, event bus]
       ↓
Sink model missing?            [custom query builder, framework mới]
       ↓
No path reported
```

Ngoài model, database còn có thể thiếu **module, library, generated code, build profile**. Một full scan báo 0 findings với DB thiếu source không có nghĩa không có lỗi.

### 30.1. Cách điều tra một đường bị đứt

1. Tìm source/sink trong code bằng search tĩnh hoặc Semgrep rule pattern.
2. Xác minh CodeQL DB chứa source và sink (đúng ngôn ngữ/build).
3. Kiểm tra query thực hỗ trợ framework và kind sink đó chưa.
4. Phân tách source–parameter–return–sink; tìm đoạn model không nối.
5. Xem có sanitizer/barrier được mô hình quá rộng không.
6. Tạo fixture nhỏ với đường dữ liệu đơn giản hóa để tái hiện.
7. Nếu cần, dùng custom CodeQL model/query có review và kiểm thử, hoặc API test.

**Không tắt sanitizer toàn cục chỉ để tạo thêm alerts**. Điều chỉnh model phải có regression tests cho cả true positive và hard negative cases.

## 31. Đọc path dài: chia thành đoạn có ý nghĩa

Với trace xuyên nhiều class, việc đọc từng dòng không có cấu trúc dễ gây mệt mỏi. Nên chia thành:

```text
Segment A — Entry / source
  HTTP request binding → controller parameter

Segment B — Application propagation
  controller → service → normalization → repository argument

Segment C — Sensitive construction
  query builder → concatenation / formatted SQL text

Segment D — Sink / operation
  Statement.executeQuery(sql)

Segment E — Security context
  role/tenant guard, feature flags, DB permissions, deployed artifact
```

Mỗi segment có thể ghi **evidence ref** (commit/file/method/test). Segment E thường **không nằm đầy đủ trong trace**, nhưng lại quyết định mức ảnh hưởng. Đó là lý do CodeQL dataflow và kiểm thử DAST/API cần bổ sung nhau.

## 32. Khi một finding có nhiều đường nguồn–sink

Giả sử cùng `runRawQuery(sql)` được gọi từ:

- Route public `GET /api/orders/search` với input tự do.
- Batch job nhận dữ liệu từ queue bên thứ ba.
- Migration job sử dụng chuỗi SQL constant được server cấu hình.

Một CodeQL result có thể hiển thị **một đường**, nhiều results cùng sink, hoặc một số đường đã rút gọn. Không được giả định chỉ có path duy nhất. Khi fix:

1. Liệt kê **callers/entrypoints** cần kiểm tra.
2. Phân biệt **tương đương một root cause** với nhiều vulnerabilities riêng.
3. Đánh giá mỗi source theo trust boundary và exposure.
4. Sửa ở lớp chung an toàn nếu hợp lý, nhưng test mọi entrypoint quan trọng.
5. Không đóng tất cả occurrences chỉ vì một API test đã PASS.

### 32.1. Dedup không làm mất trace gốc

Hệ thống triage có thể nhóm nhiều occurrences vào một **logical finding ID**; vẫn lưu source, sink, rule, path report và phiên bản tool. Nếu code được di chuyển, fingerprint có thể đổi; cần review mapping thay vì coi finding mới hoặc đã sửa một cách tự động.

## 33. Triage theo từng câu hỏi và kết luận có mức tin cậy

| Câu hỏi | Loại bằng chứng | Kết luận nên ghi |
|---|---|---|
| Source do caller kiểm soát? | Controller/parser/actor tests | CONFIRMED hoặc NEEDS_REVIEW |
| Propagation đúng? | Callsite, assignments, wrappers, model | VALID_FLOW / MODEL_GAP |
| Sink có đúng semantics? | API type, implementation, driver | CONFIRMED_SINK / TYPE_MISMATCH |
| Sanitizer đủ? | Allowlist, prepared binding, unit tests | EFFECTIVE / INSUFFICIENT / UNKNOWN |
| Guard khiến path khả thi? | Auth roles, flags, code branches | REACHABLE / CONDITIONED / UNVERIFIED |
| Impact là gì? | Data class, DB grants, synthetic runtime tests | OBSERVED / PLAUSIBLE / UNKNOWN |
| Fix đã được kiểm tra? | Fix commit + scan + test đúng digest | FIXED_VERIFIED hoặc FIX_PENDING |

**Confidence của scanner ≠ confidence sau triage ≠ mức rủi ro.** Một trace có source–sink rõ nhưng chỉ ảnh hưởng data public có impact khác trace đọc secret nhiều tenant. Ngược lại, một trace chưa chắc chắn tại sink cực kỳ nguy hiểm cần **review ưu tiên**, không mặc định Low.

## 34. Mẫu ghi chú triage một CodeQL path finding

```yaml
# Dữ liệu nội bộ minh họa, không phải schema gốc của CodeQL.
finding_id: SEC-QL-014
tool: CodeQL
rule_id: java/example-request-sql-flow
scan:
  source_sha: "<FULL_SOURCE_SHA>"
  language: java
  query_pack_revision: "<PINNED_QUERY_PACK>"
  database_id: codeql-java-db-1042
  scan_status: completed
  report_sha256: "<REPORT_SHA256>"
path:
  source: "OrderController.search(reference)"
  intermediate:
    - "OrderService.searchByReference(reference)"
    - "OrderRepository.findMatching(normalized)"
  sink: "Statement.executeQuery(sql)"
  key_transformation: "String concatenation in SQL text"
review:
  source_control: request_parameter
  guard: NEEDS_REVIEW
  sanitizer: INSUFFICIENT
  impact: UNKNOWN
  confidence: HIGH_CONFIDENCE_STATIC_FLOW
  disposition: NEEDS_REVIEW
  owner: orders-service-team
  next_action: "Replace raw SQL concatenation with parameter binding"
evidence_refs:
  - "reviews/source-sink-SEC-QL-014"
  - "tests/sql-reference-regression"
```

**Chỉ là ví dụ**, không khẳng định đã có scan thật. Một record tốt không chỉ có `severity=HIGH`, mà có **path, lý do kết luận, điều còn thiếu, owner và bước xác minh**. Tránh chép raw secrets hoặc request token vào báo cáo.

## 35. SAST path và runtime verification là hai bằng chứng khác nhau

Một trace CodeQL xuất hiện trên **source commit c2**; muốn kiểm tra runtime cần bảo đảm staging chạy **artifact được build từ c2**. Nếu staging còn image từ c1, việc ZAP không thấy vấn đề **không chứng minh fix c2 đúng**.

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant CI as Trusted CI
    participant QL as CodeQL
    participant Env as Isolated staging
    participant Test as ZAP/API tests
    Dev->>CI: PR fix commit c2
    CI->>QL: Analyze exact source c2 + pinned queries
    QL-->>CI: SARIF path results + scan manifest
    CI->>CI: Build immutable image digest d2
    CI->>Env: Deploy d2 + config revision k2
    Env-->>CI: Verify rollout d2 stable
    CI->>Test: Run authorized synthetic tests
    Test-->>CI: Runtime behavior + sanitized evidence
    CI-->>Dev: Triage decision + verified artifact/evidence refs
```

Đối với SQLi, DAST/API tests nên kiểm tra **input được xử lý như data, response đúng, không có side effect trái policy** trên fixture. Không phải lúc nào ZAP passive scan cũng kiểm tra được SQLi, đặc biệt khi route yêu cầu auth, session state hoặc workflow phức tạp.

## 36. Semgrep và CodeQL: đọc pattern finding khác trace finding

**Semgrep** có thể viết rule đơn giản:

```yaml
rules:
  - id: java.review-direct-sql-concat
    languages: [java]
    severity: WARNING
    message: Review concatenated SQL text passed directly to JDBC executeQuery.
    pattern: $STMT.executeQuery($LEFT + $RIGHT)
```

Rule structural này chỉ match **phép nối chuỗi trực tiếp trong đối số**; có thể bỏ sót `String sql = ... + input; executeQuery(sql)`. CodeQL dataflow có thể phát hiện những đường trung gian nếu query/model hỗ trợ, nhưng cũng có thể có false positives/false negatives do guard/model.

| Tiêu chí | Semgrep structural rule | CodeQL path/dataflow result |
|---|---|---|
| Tín hiệu chính | Cấu trúc code có vấn đề đáng review | Đường source–sink theo mô hình |
| Bằng chứng | Rule ID, vị trí, metavariables | Source, các step, sink, code flow |
| Bỏ sót thường gặp | Biến trung gian, helper, refactor | Missing models, DB coverage, sanitizer assumptions |
| Khi dễ dùng | Mẫu cụ thể muốn quét PR sớm | Điều tra flow qua nhiều method |
| Giới hạn | Không tự chứng minh exploit | Không tự chứng minh runtime exploit |
| Cách bổ sung | Semgrep taint tùy phiên bản/rules | API/DAST tests, framework/business review |

**Không coi tool nào “luôn chính xác hơn”** nếu chưa so trên tập dữ liệu đại diện với cùng lớp lỗi và ground truth. Dùng kết quả bổ trợ để xác minh trace và tăng khả năng phát hiện.

## 37. Tổ chức một buổi review: từ alert tới hành động

Một quy trình nhóm có thể dùng:

1. **AppSec** đọc query help, source/sink và đánh dấu assumptions.
2. **Developer** mở implementation của controller/service/repository để xác nhận propagation.
3. **Domain owner** xác định tài sản, role, tenant và impact.
4. **QA/security tester** xây positive/negative controls trên fixture tổng hợp.
5. **Developer** sửa nguyên nhân gốc; không chỉ suppress hoặc rename biến.
6. **CI** quét lại đúng source/build, ghi scan health và report.
7. **Tester** xác minh staging đúng digest nếu cần runtime behavior.
8. **Reviewer** kết luận, ghi disposition, scope, hạn xử lý và evidence refs.

### 37.1. Một mẫu câu giải thích tốt

> Source là `reference` từ `GET /api/orders/search`; biến được truyền qua `OrderService.searchByReference`, `trim()` không biến thành literal SQL an toàn, repository nối input vào SQL text rồi gọi `Statement.executeQuery`. Cần thay bằng parameter binding và kiểm tra positive/negative fixtures; quyền DB, role/tenant và trạng thái triển khai chưa được xác minh.

Đoạn này có ích hơn “CodeQL báo High, sửa ngay” vì nêu **đường bằng chứng, giả định và hành động cụ thể**.

## 38. CodeQL CLI/SARIF trong CI: lưu dấu đúng lần phân tích

Trong môi trường có database CodeQL được tạo **đúng source/build và ngôn ngữ**, ví dụ phân tích:

```bash
# Ví dụ minh họa. ./codeql-db và suite phải tồn tại, đúng ngôn ngữ.
codeql database analyze ./codeql-db \
  ./queries/security.qls \
  --format=sarif-latest \
  --output=codeql-results.sarif
```

**Không chỉ chạy lệnh là đủ**:

- CodeQL CLI version và query pack/suite phải được pin.
- CodeQL database phải chứa đủ module/language cần quét.
- Build/extraction errors, query failures, timeouts và partial results phải được phát hiện.
- SARIF cần schema/integrity validation và liên kết source SHA của DB.
- Một query pack change có thể làm số paths tăng/giảm **dù code không đổi**.
- Report phải được bảo vệ quyền truy cập; code snippets và internal paths có thể nhạy cảm.

Không suy `0 paths = an toàn` nếu query không chạy, database không chứa service hoặc mô hình source/sink không bao phủ framework.

### 38.1. Lưu metadata kèm report

```json
{
  "scanRunId": "codeql-java-1042",
  "sourceSha": "<FULL_SOURCE_SHA>",
  "codeqlVersion": "<PINNED_CLI_VERSION>",
  "queryPackRevision": "<PINNED_QUERY_REVISION>",
  "databaseBuildStatus": "completed",
  "languages": ["java"],
  "modulesAssessed": ["orders-api"],
  "modulesNotAssessed": ["billing-api"],
  "reportRef": "reports/codeql-java-1042.sarif",
  "reportSha256": "<REPORT_SHA256>",
  "scanStatus": "partial"
}
```

Manifest **giả định** trên cố ý ghi `billing-api` chưa được quét, do đó không được tự dùng để **PASS toàn monorepo**. Trạng thái `partial` cần được hiển thị rõ trong quality gate.

## 39. Baseline CodeQL: cùng finding hay đường mới?

Khi CodeQL được đưa vào kho mã legacy, nhiều alerts cũ có thể tồn tại. **Debt baseline** giúp phân biệt những vấn đề đã kiểm kê với **phát hiện mới ở PR**; **PR merge-base** là commit dùng so nguồn thay đổi — hai baseline không nhất thiết trùng nhau.

| Trường hợp | Cách đánh giá |
|---|---|
| Cùng source/sink nhưng số dòng đổi | Có thể là `EXISTING` sau correlation/review |
| Thêm đường từ public route tới sink cũ | Risk có thể tăng, dù sink fingerprint cũ |
| Nâng query pack tìm thêm path trên code cũ | `NEWLY_DETECTED`, chưa chắc `NEWLY_INTRODUCED` |
| Finding biến mất vì file bị exclude | `NOT_ASSESSED`, không phải `FIXED` |
| DB build fail nhưng SARIF rỗng | `BLOCKED` |
| Trace được sửa bằng binding và tests PASS | `FIXED_CANDIDATE` → verify theo policy |
| Suppression có lý do và review hạn chế | `FALSE_POSITIVE` hoặc scoped exception, giữ audit |

Không tự reset debt baseline sau mỗi merge để biến findings mới thành “legacy”. **Một alert cũ đã xác minh có impact nghiêm trọng vẫn có thể chặn release** theo chính sách, dù PR không tạo ra nó.

## 40. Quality gate cho path findings: tách scan health và rủi ro

Một pipeline an toàn nên quyết định theo thứ tự:

```mermaid
flowchart TD
    A["CodeQL report + source SHA + query pack"] --> B{"DB build và scan coverage hợp lệ?"}
    B -- "Không" --> X["BLOCKED / NOT_ASSESSED"]
    B -- "Có" --> C["Parse SARIF, correlate finding + path"]
    C --> D["Source / propagation / sink / guard review"]
    D --> E{"Bằng chứng đủ theo policy?"}
    E -- "Không" --> R["NEEDS_REVIEW + owner + deadline"]
    E -- "Có" --> F{"Rủi ro mới mức chặn hoặc legacy critical?"}
    F -- "Có" --> G["FAIL + remediation/approved mitigation"]
    F -- "Không" --> H["PASS theo phạm vi, vẫn theo dõi debt"]
    H --> I["Build/deploy staging digest"]
    I --> J["ZAP / API regression + release evidence"]
```

**PR gate PASS không chứng minh production an toàn**. Nó cho biết các điều kiện **đã được kiểm tra trong stage đó** đạt. Release có thể cần DAST/authorization tests trên artifact đúng digest, và một legacy finding Critical vẫn có thể tạo `FAIL`.

## 41. Tình huống nhiều actors: một trace không thay role/tenant tests

Trong hệ thống đơn hàng:

```text
Alice (tenant-blue) → GET /api/orders/order-a  [hợp lệ]
Alice (tenant-blue) → GET /api/orders/order-c  [phải bị từ chối]
Carol (tenant-red)  → GET /api/orders/order-c  [hợp lệ]
```

CodeQL có thể đưa `orderId` tới SQL/query parameter, nhưng không khẳng định guard owner/tenant đúng. Việc có **trace sạch về SQL injection** chỉ nói về thao tác câu SQL, không nói dữ liệu thuộc user nào. Nhóm cần kiểm:

1. **Positive controls:** đúng session/role/tenant truy cập đúng resource.
2. **Negative controls:** actor sai không đọc được marker và không gây side effect.
3. **Preflight:** token còn hiệu lực, API route đúng, fixture có dữ liệu.
4. **Correct build:** staging digest khớp release candidate.
5. **Oracle:** status, response body, database/event changes.

Không dùng dữ liệu khách hàng thật để chứng minh. Các marker synthetic `SYNTHETIC_ORDER_A/B/C` cho phép xác minh mà không rò dữ liệu cá nhân.

## 42. Bài thực hành A: chú giải một SQL trace

**Cho trace giả định:**

```text
1  Controller.search(@RequestParam reference)
2  Service.searchByReference(reference)
3  String normalized = reference.trim()
4  Repository.findMatching(normalized)
5  String sql = "SELECT ..." + normalized + "'"
6  Statement.executeQuery(sql)
```

**Yêu cầu:**

1. Ghi source, sink và các propagation/transformation steps.
2. Nêu vì sao `trim()` không làm SQL value an toàn.
3. Phân biệt điều đã biết từ source và điều phải kiểm trên runtime.
4. Đề xuất sửa bằng `PreparedStatement`.
5. Viết positive/negative controls trên fixture; không dùng dữ liệu thật.
6. Nêu vì sao **sửa SQLi không tự sửa BOLA**.
7. Chọn trạng thái triage trước và sau khi fix/test.

### 42.1. Hướng giải

**Source** là HTTP `reference`, **sink** là SQL text ở `Statement.executeQuery`, các bước qua service/trim/repository và concatenation. `trim` chỉ biến đổi whitespace, không tách code khỏi data. Rủi ro static flow có cơ sở; **exploit prerequisites và impact** vẫn cần kiểm. Sửa bằng binding, quét lại đúng commit, test query semantics và quyền owner/tenant, sau đó mới đóng theo policy.

## 43. Bài thực hành B: phân loại những trường hợp trace gây hiểu lầm

| Tình huống | Câu hỏi then chốt | Hướng xử lý |
|---|---|---|
| **B1** Taint vào `Statement.executeQuery` nhưng value qua enum mapping hẹp | Mapping có thật là constant/allowlist mọi nhánh? | Review; false-positive candidate nếu invariant đúng |
| **B2** CodeQL SQLi path không báo ở `EntityManager.createQuery` | Query/model có hỗ trợ JPQL? | Capability/coverage review, tìm FN |
| **B3** Source→`RestTemplate` URL, host do caller chọn | Có server-side destination/egress controls? | SSRF triage, staging mock test |
| **B4** Source→`Runtime.exec`, route chỉ admin | Admin có được phép gửi command tự do? | Không coi auth đủ thay operation allowlist |
| **B5** Route lookup order ID, SQL bind đúng | Có owner/tenant authorization? | API BOLA test độc lập |
| **B6** SARIF rỗng, CodeQL DB thiếu billing-api | Có scan coverage đáng tin? | BLOCKED, không gắn 0 vulnerabilities |
| **B7** CodeQL path đổi sau query pack upgrade | Source/sink/fingerprint/rule model có đổi? | Newly detected vs new code review |
| **B8** CodeQL path không còn, staging image cũ | Có đúng fix commit và digest? | Runtime verification BLOCKED |

### 43.1. Câu hỏi bổ sung

Nếu một CodeQL query chỉ mô hình source từ `HttpServletRequest.getParameter`, nó có thể bỏ sót `@RequestBody` của Spring không? Có thể, tùy mô hình/query. Làm gì nếu Semgrep phát hiện sink nguy hiểm mà CodeQL không ra path? Xác minh DB/query scope, nguồn đầu vào và mô hình propagation; không suy CodeQL “phủ định” Semgrep chỉ vì không báo.

## 44. Bài thực hành C: viết hồ sơ finding có bằng chứng

Tạo một record cho `SEC-QL-014` với ít nhất:

- Rule/query ID, **source SHA** và CodeQL database/build status.
- Source expression, propagation sequence, sink và type/overload.
- Guard/sanitizer, known gaps, auth/feature-flag assumptions.
- Asset, impact giả định, confidence, trạng thái review.
- Fix commit/PR, test positive/negative, staging image digest (nếu có).
- Report hash, query pack revision, owner, due date, decision.

**Chấm theo chất lượng lập luận, không theo số lượng trường.** Một record có `CONFIRMED` nhưng không mô tả evidence, route và asset yếu hơn record `NEEDS_REVIEW` chỉ rõ phần còn thiếu và kế hoạch xác minh.

## 45. Gherkin: tiêu chí nghiệm thu cho việc đọc và xác minh trace

```gherkin
Feature: Đọc và xác minh dấu vết dữ liệu từ CodeQL

  Scenario: Phân biệt source, propagation và sink
    Given một trace từ HTTP request parameter qua service tới JDBC Statement
    When reviewer đọc path trong CodeQL report
    Then reviewer xác định source, intermediate steps và sink
    And reviewer ghi rõ những giả định về guard và runtime reachability

  Scenario: Trim không được coi là SQL sanitizer
    Given input HTTP được trim trước khi nối vào SQL text
    When reviewer đánh giá dataflow tới Statement.executeQuery
    Then trim không được xem là parameter binding
    And finding vẫn cần remediation hoặc kiểm chứng theo policy

  Scenario: Prepared statement xử lý input như dữ liệu
    Given SQL statement sử dụng placeholder cho reference
    And application bind reference bằng PreparedStatement.setString
    When chạy test với giá trị tổng hợp và ký tự đặc biệt
    Then truy vấn giữ nguyên cấu trúc SQL
    And behavior đúng với dữ liệu hợp lệ

  Scenario: Thiếu CodeQL database module không chứng minh an toàn
    Given service billing-api thuộc phạm vi scan bắt buộc
    And CodeQL database không chứa mã của billing-api
    When SARIF không có finding ở billing-api
    Then coverage của billing-api là BLOCKED hoặc NOT_ASSESSED
    And CI không tự báo PASS bảo mật cho module

  Scenario: Không suy BOLA từ đường dữ liệu ID tới repository
    Given API tra order theo orderId
    And dataflow đến repository đã được hiển thị
    When reviewer đánh giá object authorization
    Then reviewer phải kiểm tra owner/tenant policy riêng
    And API negative test dùng hai tenant tổng hợp để xác minh

  Scenario: Đóng finding phải dùng đúng source và artifact
    Given fix SQL injection nằm trong commit c2
    And staging hiện đang chạy image của commit c1
    When DAST không tái hiện alert trên staging
    Then runtime verification của c2 bị BLOCKED
    And không tự đóng finding FIXED_VERIFIED cho c2

  Scenario: Nâng CodeQL query pack không đồng nghĩa PR tạo bug
    Given source SHA không thay đổi
    And query pack mới phát hiện thêm flow so với pack cũ
    When pipeline phân loại findings
    Then finding mới thấy được ghi NEWLY_DETECTED để triage
    And không tự đánh dấu NEWLY_INTRODUCED do PR hiện tại
```

Gherkin là **tiêu chí nghiệm thu**, không tự chạy nếu thiếu test fixtures, step definitions, CodeQL analysis, scanner manifest và API tests. Không dùng payload khai thác thật hoặc target ngoài quyền để đạt các điều kiện học tập.

## 46. Checklist trước khi kết luận một CodeQL path finding

- [ ] Ghi đúng **query ID, version, source SHA, database build status và report hash**.
- [ ] Xác định result có **code flow/path** thật hay chỉ một location alert.
- [ ] Phân biệt path graph **tĩnh** với runtime execution trace.
- [ ] Đọc source: request, message, file, config hay nguồn nào; actor/trust boundary gì?
- [ ] Đọc sink: method type/overload và argument nào nhạy cảm?
- [ ] Đi từng propagation step, kể cả assignment, parameter, return và object fields.
- [ ] Xác định các transformation như concat, trim, parse, mapping và aliases.
- [ ] Phân biệt value flow với taint tracking; dữ liệu đổi dạng chưa chắc đã an toàn.
- [ ] Kiểm tra source–sink connection có được model đúng cho framework không.
- [ ] Kiểm tra **auth, owner/tenant, feature flags và control-flow reachability** ngoài path.
- [ ] Kiểm tra sanitizer/allowlist là **hiệu quả theo sink context**, không chỉ tên hàm.
- [ ] Không coi `trim` hoặc `replace` là SQL sanitizer thay prepared binding.
- [ ] Không coi CSP là giải pháp thay contextual output encoding.
- [ ] Phân biệt SQL value binding và dynamic SQL identifiers cần allowlist.
- [ ] Tìm thêm callers và paths khác tới cùng root cause; giữ occurrence evidence.
- [ ] Ghi các assumptions chưa biết thay vì tự kết luận exploitable/safe.
- [ ] Đánh giá impact theo data class, role, tenant và DB/network/process permissions.
- [ ] False positive có bằng chứng và phạm vi review; không suppress tràn lan.
- [ ] False negative/coverage gap được ghi rõ khi query pack hay DB thiếu model/code.
- [ ] SARIF `codeFlows` được đọc theo dữ liệu thực; không bịa steps không tồn tại.
- [ ] `0 findings` chỉ có nghĩa trong phạm vi query/DB đã hoàn tất và được xác minh.
- [ ] Không dùng source SHA của PR thay cho digest của runtime deploy.
- [ ] Đã thử fix bằng positive/negative tests; không chỉ nhìn alert biến mất.
- [ ] Có API tests riêng cho BOLA/mass assignment và nghiệp vụ theo owner/tenant.
- [ ] ZAP/passive scan không bị nhầm với kiểm thử SQLi/authz đầy đủ.
- [ ] Tool errors, report invalid hoặc thiếu coverage tạo `BLOCKED`, không PASS.
- [ ] Legacy baseline có owner/SLA; newly detected do rule change khác newly introduced.
- [ ] Scan report và triage record không tiết lộ token/PII/secret thật.
- [ ] Security gate ghi risk, confidence, owner, deadline, decision và evidence refs.
- [ ] Có đường review khi CodeQL/Semgrep kết quả mâu thuẫn; không mặc định một công cụ luôn đúng.

## 47. Tổng kết

**Đọc dấu vết đường đi dữ liệu của phát hiện bảo mật** là khả năng quan trọng khi dùng **CodeQL**: bắt đầu từ **source**, lần theo **argument, parameter, assignment, return, transformation**, rồi kiểm tra **sink và security invariant**. Cần phân biệt **data-flow/taint path tĩnh** với **đường thực thi runtime**, xem **guard, sanitizer, model gaps và độ bao phủ database** trước khi quyết định một cảnh báo là thật, sai hay cần xác minh. Một path SQLi có thể dẫn tới sửa bằng parameter binding, nhưng **một path không tự chứng minh khả năng khai thác**, và việc nó biến mất không tự chứng minh lỗi đã sửa.

Trong **DEVSECOPS_SAST_DAST**, dùng **CodeQL/SARIF** để truy dấu source–sink và hỗ trợ sửa nguyên nhân gốc; **Semgrep** bổ sung structural patterns và kiểm tra sớm trong PR; **OWASP ZAP cùng API/browser tests** giúp xác minh hành vi trên artifact được triển khai trong staging có quyền và dữ liệu tổng hợp. Kết hợp các bằng chứng này trong CI/CD với source SHA, query pack, coverage, owner và triage record để đưa ra quyết định có thể giải thích. **Một người đọc trace giỏi không chỉ theo mũi tên đến sink, mà còn kiểm chứng xem dữ liệu, quyền và điều kiện thực thi có thực sự tạo ra rủi ro trong phạm vi đang xét hay không.**

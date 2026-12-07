# Đánh giá tác dụng của kiểm tra đầu vào và biện pháp bảo vệ hiện có

Một cảnh báo SAST thường mô tả đường dữ liệu từ **nguồn chưa đáng tin (source)** tới một **điểm sử dụng có thể nguy hiểm (sink)**. Khi xem mã, người kiểm thử thấy lập trình viên đã thêm điều kiện **if**, annotation **@Valid**, hàm **sanitize(...)**, truy vấn tham số hóa, lớp phân quyền hoặc tường lửa ứng dụng. Vậy cảnh báo là **false positive**, hay lỗ hổng vẫn có thể xảy ra?

Câu trả lời không nằm ở việc *có nhìn thấy một kiểm tra hay không*. Cần chứng minh **kiểm tra thực sự chạy**, **kiểm tra đúng dữ liệu**, **ngăn đúng kiểu nguy cơ tại sink**, **không có đường đi thay thế**, và **biện pháp còn hiệu lực trong môi trường triển khai**. Một kiểm tra đầu vào rất tốt cho logic nghiệp vụ có thể không liên quan đến SQL injection; một chính sách phân quyền có thể chặn người dùng A xem hóa đơn B nhưng không giúp HTML được escape; một WAF có thể giảm một số trường hợp tấn công mà không làm đoạn code nguy hiểm trở nên đúng.

Bài thuộc chương **Kiểm chứng SAST** của mô-đun **DEVSECOPS_SAST_DAST**. Mô-đun này giúp phân biệt SAST với DAST, chọn cách kiểm tra lỗ hổng trong mã nguồn và ứng dụng đang chạy, đọc và xác minh kết quả, xử lý cảnh báo sai, tích hợp **Semgrep**, **CodeQL** và **OWASP ZAP** vào CI/CD. Trọng tâm ở đây là **đánh giá hiệu lực thực tế của những biện pháp bảo vệ đã có**, từ code review tới bằng chứng kiểm thử.

**Mục tiêu học tập:**

- Phân biệt kiểm tra **cú pháp**, **ngữ nghĩa nghiệp vụ**, **chuẩn hóa**, **encoding**, **sanitization**, **parameterization**, **authorization** và **kiểm soát triển khai**.
- Đọc một đường source → propagation → sink và xác định guard/sanitizer có thực sự nằm trên đường đi bị cảnh báo hay không.
- Đánh giá hiệu lực của **Jakarta Bean Validation**, kiểm tra trong service, truy vấn SQL có tham số, render HTML an toàn và biện pháp phòng vệ ở Java/Spring.
- Xác minh một phát hiện bằng test dương tính, test âm tính, kiểm thử phân quyền và DAST trong staging được cấp phép.
- Phân loại chính xác **true positive**, **false positive**, **not exploitable under current controls**, **needs investigation** và **coverage gap**.
- Đưa chứng cứ kiểm thử và tiêu chí quality gate vào CI/CD, tránh coi “scanner không báo” là bảo đảm an toàn tuyệt đối.

> **Quy tắc trọng tâm:** một biện pháp chỉ được ghi nhận là làm giảm hoặc loại trừ finding khi chứng minh được **nó áp dụng trước sink, cho đúng giá trị và đúng ngữ cảnh**, đồng thời những giả định về runtime/configuration còn đúng.

## 1. “Có validation” không đồng nghĩa “đã hết lỗ hổng”

Xét endpoint giả lập tìm người dùng bằng tên:

~~~java
@GetMapping("/users/search")
List<User> search(@RequestParam String name) {
    if (name.length() > 40) {
        throw new IllegalArgumentException("Too long");
    }
    String sql = "SELECT * FROM users WHERE name = '" + name + "'";
    return repository.executeRawSql(sql);
}
~~~

Lập trình viên đã kiểm **độ dài**: dữ liệu có quá 40 ký tự không? Nhưng kiểm tra này **không tách dữ liệu khỏi cú pháp SQL**. Nếu **executeRawSql** thực hiện câu SQL được ghép chuỗi, điểm nguy hiểm vẫn tồn tại. Ngay cả khi **name** đã được giới hạn kiểu, độ dài hoặc một số ký tự, cách ghép chuỗi vẫn không phải thiết kế truy vấn an toàn được ưu tiên.

So sánh với API sử dụng tham số truy vấn:

~~~java
String sql = "SELECT id, name FROM users WHERE name = ?";
return jdbcTemplate.query(
    sql,
    (rs, index) -> new User(
        rs.getLong("id"),
        rs.getString("name")
    ),
    name
);
~~~

Ở ví dụ thứ hai, **name** vẫn có thể là dữ liệu chưa đáng tin, nhưng được truyền **tách khỏi cấu trúc SQL** qua cơ chế bind của driver/framework. Đây là kiểm soát trực tiếp phù hợp với sink SQL. Kiểm độ dài vẫn hữu ích về nghiệp vụ và tài nguyên, nhưng không phải lý do chính giúp chống SQL injection.

### 1.1. Bốn câu hỏi trước khi đóng finding

1. **Đúng vị trí?** Validation có được thực thi trên mọi đường đi dẫn tới sink, bao gồm helper, batch job, API khác hoặc luồng chạy nền không?
2. **Đúng giá trị?** Giá trị được kiểm có chính là giá trị đi tới sink sau khi parse, decode, ghép chuỗi và biến đổi không?
3. **Đúng mục đích?** Quy tắc đó ngăn được rủi ro cụ thể (SQL injection, XSS, SSRF, path traversal, BOLA...) hay chỉ xác nhận hình thức hợp lệ?
4. **Đúng thực tế?** Annotation/provider, code path, cấu hình client, bộ giải mã, middleware, reverse proxy và test runtime có xác nhận biện pháp thật sự hoạt động không?

Nếu một trong bốn câu hỏi chưa đủ dữ liệu, nên giữ trạng thái **needs investigation** thay vì đánh dấu false positive.

## 2. Phân loại các biện pháp bảo vệ để tránh nhầm vai trò

| Biện pháp | Đảm bảo được điều gì khi triển khai đúng? | Không tự đảm bảo điều gì? |
|---|---|---|
| **Syntactic input validation** | Dữ liệu đúng kiểu, độ dài, định dạng hoặc tập giá trị | Không tự chống SQLi/XSS tại mọi sink |
| **Semantic/business validation** | Giá trị hợp logic nghiệp vụ (ngày bắt đầu trước ngày kết thúc, số lượng phù hợp) | Không thay kiểm tra quyền và output encoding |
| **Canonicalization/normalization** | Có biểu diễn thống nhất để so sánh và áp policy | Không làm dữ liệu “sạch” cho mọi mục đích |
| **Allowlist** | Chỉ chấp nhận những giá trị hoặc đích có chủ đích | Không thay parameterization hay authorization nếu đối tượng vẫn do user chọn |
| **Parameterized SQL** | Cấu trúc SQL và dữ liệu được tách riêng tại API driver đúng cách | Không tự kiểm quyền truy cập bản ghi; không bind được mọi identifier |
| **Output encoding theo ngữ cảnh** | Giúp nội dung được coi là dữ liệu tại đúng HTML/attribute/JS context | Không tự an toàn cho SQL, shell, mọi DOM sink |
| **HTML sanitization** | Loại thành phần HTML nguy hiểm theo chính sách thư viện | Không bảo đảm an toàn nếu nội dung bị biến đổi không đúng sau sanitize |
| **Authorization** | Quyết định ai được làm gì với tài nguyên nào | Không sửa code injection trong luồng được phép |
| **CSRF protection** | Giảm request thay đổi trạng thái trái ý người dùng trong mô hình xác thực phù hợp | Không thay authz, validation hay XSS prevention |
| **CSP, WAF, network egress** | Phòng vệ bổ sung ở trình duyệt hoặc hạ tầng | Không mặc định loại bỏ lỗ hổng gốc trong mã |
| **Timeout, quota, size limit** | Giới hạn tải và ảnh hưởng tài nguyên | Không nhất thiết ngăn truy cập trái phép hoặc injection |

Phân biệt **input validation** với **sink-specific defense** là kỹ năng trung tâm khi đánh giá một cảnh báo SAST. Hầu hết dữ liệu hợp lệ theo nghiệp vụ vẫn có thể chứa ký tự có ý nghĩa đặc biệt khi được đưa vào một bộ thông dịch khác.

### 2.1. Cú pháp và ngữ nghĩa là hai lớp kiểm tra khác nhau

Giả sử API nhận lịch đặt phòng:

- **Cú pháp:** ngày có đúng định dạng không, số lượng người có phải số nguyên dương, mã phòng có nằm trong tập mã chấp nhận?
- **Ngữ nghĩa:** ngày kết thúc phải sau ngày bắt đầu, phòng có thật và còn phục vụ không, số lượng không vượt sức chứa.
- **Authorization:** tài khoản hiện tại có được đổi hoặc xem lịch đặt phòng **cụ thể ấy** không?
- **Sử dụng an toàn:** giá trị được bind vào SQL, đưa ra HTML bằng encoding phù hợp hoặc dùng như đường dẫn file theo chính sách tương ứng.

Một bản ghi có mã phòng hợp lệ không đồng nghĩa người gọi có quyền xem lịch sử đặt phòng của người khác.

### 2.2. Allowlist phù hợp mục đích, không phải cấm mọi ký tự lạ

Với **countryCode** hoặc **role** chỉ có vài giá trị, allowlist chính xác rất hiệu quả:

~~~java
enum ExportFormat { CSV, JSON }
~~~

Đối với tên người hoặc bình luận tự do, chỉ nhận chữ Latin không dấu có thể vừa làm hỏng dữ liệu hợp lệ vừa **không thay thế** output encoding. Kiểm tra hợp lý là giới hạn độ dài, encoding hợp lệ và quy tắc nghiệp vụ của trường; khi hiển thị vẫn phải xử lý đúng ngữ cảnh.

Không nên biến yêu cầu bảo mật thành bộ lọc cấm nháy đơn hoặc dấu ngoặc nhọn trên mọi trường. Dữ liệu hợp pháp vẫn có thể chứa chúng, và cách lọc dựa vào blacklist rất khó bao phủ mọi biến thể diễn giải.

## 3. Phương pháp đánh giá một guard trên đường source → sink

### 3.1. Đọc luồng, không chỉ dòng gây cảnh báo

Một SAST finding thường cho thấy:

~~~text
HTTP request
  → controller parameter / DTO
  → biến trung gian
  → hàm validate hoặc normalize
  → service / helper
  → sink SQL / HTML / outbound HTTP / file
~~~

Để xác định validation có tác dụng, hãy dựng lại **đường dữ liệu** và **đồ thị điều khiển**:

~~~mermaid
flowchart TB
    A["Source: request input"] --> B["Parse + chuẩn hóa"]
    B --> C{"Validation có chạy trước sink?"}
    C -- "Không" --> X["Finding cần điều tra"]
    C -- "Có" --> D{"Sai dữ liệu thì fail-closed?"}
    D -- "Không" --> X
    D -- "Có" --> E{"Đúng nguy cơ/sink?"}
    E -- "Không" --> X
    E -- "Có" --> F{"Mọi path/caller đều chịu policy?"}
    F -- "Không/chưa rõ" --> G["Kiểm đường bypass"]
    F -- "Có" --> H["Xác minh runtime + regression"]
    G --> X
    H --> I["Kết luận có bằng chứng"]
~~~

### 3.2. Guard và sanitizer khác nhau trong mô hình SAST

**Guard** là điều kiện như:

~~~java
if (!isAllowed(value)) {
    throw new IllegalArgumentException("Rejected");
}
use(value);
~~~

Kết quả kiểm **isAllowed** điều khiển việc sink có chạy hay không. Nếu điều kiện đủ mạnh cho mục tiêu, đó có thể là một **barrier guard** trong phân tích luồng dữ liệu.

**Sanitizer** thường là một phép biến đổi tạo giá trị đã xử lý:

~~~java
String output = escapeHtmlText(input);
renderHtmlText(output);
~~~

Để công cụ công nhận sanitizer/barrier, người viết rule phải biết **chính xác** hợp đồng của **isAllowed** hoặc **escapeHtmlText**, đúng ngữ cảnh sink và bảo đảm nó không bị bỏ qua.

Có các trường hợp trung gian: hàm validator có thể **ném exception** khi không hợp lệ mà không trả giá trị; một hàm escape có thể trả dữ liệu khác. Vì vậy khi viết model CodeQL/Semgrep, đừng đánh đồng tất cả các hàm có tên **validate**, **clean**, **sanitize** thành sanitizer.

### 3.3. Guard phải nằm trên mọi đường đi tới sink

~~~java
void handle(String input, boolean preview) {
    if (preview) {
        validateAllowedId(input);
    }
    dangerousSink(input);
}
~~~

Nếu **preview = false**, sink chạy mà không qua validation. Đây không phải bảo vệ đầy đủ dù code có gọi **validateAllowedId**.

Phiên bản chặn đúng trước sink:

~~~java
void handle(String input, boolean preview) {
    validateAllowedId(input); // Ném exception khi không hợp lệ
    if (preview) {
        renderPreview(input);
    }
    useAllowedId(input);
}
~~~

Cần xem **validateAllowedId** thực sự kiểm gì và **useAllowedId** sử dụng input theo cách nào. Ví dụ nếu **useAllowedId** ghép giá trị vào SQL, validator chỉ kiểm độ dài vẫn không đáp ứng mục tiêu injection.

### 3.4. Kiểm cùng giá trị sau biến đổi

~~~java
String checked = request.getParameter("target");
validateTarget(checked);

String actual = request.getParameter("otherTarget");
httpClient.get(actual);
~~~

Validator kiểm **checked** nhưng sink dùng **actual**. Đây là một khoảng cách dữ liệu rõ ràng. Trường hợp tinh vi hơn: kiểm raw URL rồi mã ở tầng sau **decode một lần nữa**, thay host bằng redirect, đọc từ DTO khác hoặc cập nhật object qua alias trước khi sử dụng.

**Hãy truy nguồn giá trị thật đến sink, không chỉ nhìn tên biến giống nhau.**

### 3.5. Validation có thật sự fail-closed không?

Các cách xử lý sai thường gặp:

~~~java
try {
    validateId(input);
} catch (Exception ignored) {
    log.warn("Invalid input; continuing");
}
repository.load(input);  // Vẫn sử dụng dữ liệu đã bị từ chối
~~~

Hoặc:

~~~java
if (!isAllowed(input)) {
    log.warn("Not allowed");
}
sendToUpstream(input);   // Không return/throw
~~~

Một hàm kiểm đúng nhưng **caller bỏ qua kết quả** hoặc tiếp tục sau exception vẫn không bảo vệ được sink. Khi review, xác minh **return**, **throw**, kiểu exception, catch block và mọi nhánh fallback.

## 4. Java/Spring: đánh giá hiệu lực thật của Bean Validation

### 4.1. Annotation mô tả ràng buộc, nhưng cần luồng thực thi

Jakarta Bean Validation cho phép khai báo:

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

record SearchRequest(
    @NotBlank @Size(max = 80) String name,
    @NotNull @Min(1) @Max(100) Integer limit
) {}
~~~

Annotation cho biết ý định: tên không rỗng và không quá dài, limit trong khoảng **1–100**. Nhưng để kết luận các ràng buộc thực thi ở endpoint, cần xem:

- Controller có kích hoạt validation qua **@Valid** hoặc **@Validated** đúng trường hợp hay không?
- Ứng dụng có một **Bean Validation provider** hoạt động và được cấu hình đúng không?
- DTO có field lồng nhau, List, Map hoặc nhóm validation cần kiểm tiếp không?
- Khi validation thất bại, controller có trả 4xx phù hợp và **không tiếp tục xử lý nghiệp vụ** không?
- Có đường gọi service trực tiếp từ queue, scheduler, test utility hoặc API khác **bỏ qua controller** không?
- Các ràng buộc có phản ánh **đúng luật nghiệp vụ** và không chỉ hình thức không?

### 4.2. Endpoint minh họa với @Valid

~~~java
import jakarta.validation.Valid;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

record UserDto(long id, String name) {}

@RestController
class UserSearchController {
    private final JdbcTemplate jdbc;

    UserSearchController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @PostMapping("/users/search")
    List<UserDto> search(@Valid @RequestBody SearchRequest input) {
        return jdbc.query(
            "SELECT id, name FROM users WHERE name = ? LIMIT ?",
            (rs, rowNum) -> new UserDto(
                rs.getLong("id"),
                rs.getString("name")
            ),
            input.name(),
            input.limit()
        );
    }
}
~~~

Ở đây có **hai lớp bảo vệ với nhiệm vụ khác nhau**:

1. **@Valid** cùng constraint của **SearchRequest** kiểm định dạng và giới hạn nghiệp vụ; cần xác minh có provider và Spring thực sự kích hoạt, rồi test HTTP invalid.
2. **JdbcTemplate.query** nhận SQL cố định với **?** và dữ liệu ở các tham số riêng; đó là cơ chế quan trọng để tránh SQL injection ở trường hợp này, không phải sự tồn tại của **@Size**.

**Chú ý phiên bản:** ví dụ dùng kiểu **record** và import **jakarta.validation**, phù hợp với các hệ Java/Spring hiện đại. Cách áp validation tới tham số, method và nested value phụ thuộc Spring Framework version và vị trí annotation; phải xác minh bằng test thay vì suy từ snippet. Các ngoại lệ của Spring MVC, chẳng hạn **MethodArgumentNotValidException** hoặc **HandlerMethodValidationException**, có thể khác nhau theo trường hợp.

### 4.3. Ví dụ không có @Valid

~~~java
@PostMapping("/users/search")
List<UserDto> search(@RequestBody SearchRequest input) {
    return service.search(input.name(), input.limit());
}
~~~

Các constraint vẫn được khai báo trên DTO, nhưng **không thể chỉ từ snippet này mà kết luận Spring sẽ thực thi chúng**. Không có **@Valid** hoặc một đường validation khác đã được chứng minh, người đánh giá phải xem cấu hình và test. Kể cả controller có @Valid, service có thể được gọi từ đường khác với dữ liệu không được kiểm.

### 4.4. Validation tại service có hiệu lực không?

Một service có annotation **@Validated** và constraint trên phương thức có thể dùng **method validation**, nhưng việc thực thi phụ thuộc cơ chế Spring/Bean Validation đang cấu hình. Với proxy-based validation, những lời gọi không đi qua proxy (ví dụ self-invocation ở một số thiết lập AOP) có thể bỏ qua interceptor. Spring MVC cũng có khả năng method validation riêng ở phiên bản tương ứng.

**Kiểm chứng bằng test:** gọi qua đúng bean/controller như ứng dụng thực, gửi dữ liệu sai và kiểm service/sink **không được gọi**. Đừng kết luận chỉ từ annotation hoặc từ một unit test gọi trực tiếp một object mà không có runtime container.

### 4.5. Xác minh bằng MockMvc

Ví dụ đoạn test dành cho endpoint có **@Valid**, Bean Validation provider và cấu hình Spring MVC được nạp đầy đủ:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class SearchValidationTest {
    @Autowired MockMvc mvc;

    @Test
    void rejectsBlankName() throws Exception {
        mvc.perform(post("/users/search")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"name\":\"\",\"limit\":10}"))
           .andExpect(status().isBadRequest());
    }

    @Test
    void rejectsOutOfRangeLimit() throws Exception {
        mvc.perform(post("/users/search")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"name\":\"Lan\",\"limit\":101}"))
           .andExpect(status().isBadRequest());
    }
}
~~~

Ví dụ chủ yếu xác nhận status **400**. Để kiểm chứng sâu hơn, cần spy/mock repository hoặc kiểm log truy vấn để chứng minh **request bị từ chối trước khi sink được gọi**. Không mặc định bất kỳ response 400 nào chứng minh validation: 400 cũng có thể do JSON parse lỗi hoặc exception khác.

Nếu dùng **@WebMvcTest**, phải bảo đảm những bean cần cho controller, validator và security filter được cung cấp/mô phỏng hợp lệ; mục tiêu test là kiểm **cùng cơ chế runtime** với bản triển khai sẽ phát hành.

## 5. SQL injection: validation bổ trợ, parameterization mới trực tiếp bảo vệ câu SQL

### 5.1. Một allowlist nghiêm có thể làm giảm rủi ro, nhưng đừng lạm dụng

Ví dụ endpoint nhận mã sản phẩm bắt buộc đúng **[A-Z]{2}[0-9]{4}**. Kiểm toàn bộ chuỗi bằng quy tắc ấy khiến input bị giới hạn đáng kể, có thể ngăn nhiều cách đưa cú pháp SQL vào dữ liệu. Đây là **bằng chứng có giá trị** khi đánh giá điều kiện của một finding.

Tuy nhiên:

- Nguy cơ có thể tái xuất khi định dạng mã thay đổi hoặc mã được tái sử dụng ở ngữ cảnh SQL khác.
- Một endpoint khác hoặc đường chạy nền có thể không áp dụng allowlist.
- Việc kiểm định dạng không thay thế quyền truy cập bản ghi và không khiến câu SQL ghép chuỗi trở thành thực hành nên giữ lâu dài.
- Validator có thể không match toàn bộ input nếu regex hoặc API dùng sai.

Do đó, với **giá trị dữ liệu**, nên dùng **PreparedStatement/JdbcTemplate/JPA parameter binding** ngay cả khi input đã được validate.

### 5.2. Đối với tên bảng, cột và hướng sắp xếp

SQL placeholder thường dùng để bind **giá trị dữ liệu**, không thay thế trực tiếp tên bảng/cột hoặc keyword như **ASC/DESC**. Với các phần cấu trúc này, ánh xạ lựa chọn của user sang tập hằng server-side:

~~~java
enum SortKey {
    NAME, CREATED_AT
}

String sqlColumn(SortKey key) {
    return switch (key) {
        case NAME -> "name";
        case CREATED_AT -> "created_at";
    };
}
~~~

Sau đó dùng cột hằng đã được chọn và tiếp tục bind các **giá trị** còn lại. Ở đây allowlist enum giúp giới hạn **cú pháp SQL mà người dùng có thể chọn**; phải xem mọi nhánh default/fallback.

### 5.3. Ma trận đánh giá SQL finding

| Mã thực tế | Kết luận sơ bộ | Bước xác minh |
|---|---|---|
| Dữ liệu request được nối thành SQL | Nghi ngờ SQLi có cơ sở | Xác minh sink thực thi và điều kiện gọi |
| Có kiểm **length <= 80**, sau đó nối SQL | Kiểm chưa phù hợp để loại bỏ SQLi | Sửa sang bind parameter |
| Có **@Pattern** rất hẹp và bắt buộc, vẫn nối SQL | Có thể giảm rủi ro theo một trường hợp cụ thể | Xem coverage, full-match, đường bypass; vẫn khuyến nghị bind |
| SQL literal với **?**, input ở tuple/parameter bind | Bằng chứng mạnh chống SQLi tại sink | Xem driver và ORM có thực hiện binding đúng |
| Tên cột lấy từ enum và ánh xạ tới hằng | Thích hợp cho phần identifier | Kiểm map đủ chặt, mọi branch |
| Stored procedure dùng parameter nhưng bên trong tự nối SQL | Vẫn có thể có injection | Review implementation bên trong procedure |

Kết quả cuối không chỉ nhìn dòng **prepareStatement(...)**: nếu code đã **nối input trước khi prepare**, việc gọi API prepare **không làm mất nguy cơ**.

## 6. XSS: kiểm input không thay output encoding theo ngữ cảnh

Một chuỗi hợp lệ theo nghiệp vụ, chẳng hạn tên hiển thị hay bình luận, vẫn có thể chứa các ký tự trình duyệt diễn giải thành HTML khi bị ghép thẳng vào template hoặc DOM sink.

~~~javascript
const name = new URLSearchParams(location.search).get("name") || "";
if (name.length <= 80) {
  document.querySelector("#welcome").innerHTML = name; // Sink
}
~~~

Kiểm độ dài giảm kích thước input, **không chứng minh an toàn HTML**. Nếu muốn hiển thị văn bản, dùng API nhận text:

~~~javascript
const name = new URLSearchParams(location.search).get("name") || "";
if (name.length <= 80) {
  document.querySelector("#welcome").textContent = name;
}
~~~

Cùng một giá trị nếu được đặt trong **HTML text**, **HTML attribute**, **URL**, **JavaScript string**, **CSS** có thể cần quy tắc khác nhau. Không có hàm escape chung tự bảo vệ mọi ngữ cảnh. Khi cần render HTML do người dùng soạn, dùng thư viện **HTML sanitizer được duy trì**, với policy rõ ràng, rồi tránh làm nội dung đã sanitize bị biến đổi theo cách tái tạo nguy cơ.

### 6.1. Phân biệt các tình huống dễ báo nhầm

| Cách sử dụng | Điều cần xem |
|---|---|
| Template server auto-escape dữ liệu text | Engine/version có escape thật tại vị trí đó không? |
| Frontend framework render qua biểu thức text | Có cơ chế escape mặc định không? Có API bỏ escape nào được dùng không? |
| **innerHTML** hoặc hàm HTML động | Input có qua sanitizer đúng policy hoặc thay bằng text API không? |
| **textContent** | Đây là sink text thích hợp, thường tránh HTML parsing cho giá trị ấy |
| HTML sanitizer rồi nối thêm HTML chưa kiểm | Sanitization có còn hiệu lực sau bước biến đổi không? |
| CSP hoặc WAF được bật | Phòng vệ bổ sung; không thay output handling đúng ngữ cảnh |

Khi một rule SAST báo XSS, cần truy **source**, **điểm render thật**, **framework encoding** và **những phép xử lý giữa chúng**. Việc nhìn thấy hàm **escapeHtmlText** ở nơi khác trong file không chứng minh sink bị cảnh báo đã được bảo vệ.

### 6.2. Test hành vi không cần dùng payload khai thác

Có thể dùng chuỗi thử chứa ký tự markup thông thường, chẳng hạn **<sample>&"**, trong dữ liệu giả để xác định browser hiển thị nó là **văn bản** hay chuyển thành DOM element. Cần xem thêm HTML source/response encoding và ngữ cảnh. Không cần thử kịch bản gây tác động ngoài phạm vi để kiểm liệu output có được encode đúng.

Một response được encode đúng ở HTML text **không** chứng minh cùng chuỗi an toàn nếu sau đó JavaScript đọc lại và gán vào **innerHTML**.

## 7. Authorization, mass assignment và CSRF: kiểm tra đúng loại kiểm soát

### 7.1. BOLA/IDOR: input hợp lệ nhưng người dùng không có quyền

Xét API:

~~~java
@GetMapping("/invoices/{id}")
Invoice invoice(@PathVariable @Positive Long id) {
    return invoiceRepository.findById(id).orElseThrow();
}
~~~

**@Positive** chỉ kiểm **id lớn hơn 0**. Nó không trả lời hóa đơn ấy có thuộc người dùng đang đăng nhập hay không. Nếu repository trả hóa đơn của người khác, hệ thống vẫn có thể có lỗi **Broken Object Level Authorization (BOLA/IDOR)**.

Cần truy vấn theo chủ sở hữu/quyền hoặc áp cơ chế authorization server-side:

~~~java
@GetMapping("/invoices/{id}")
Invoice invoice(
        @PathVariable @Positive Long id,
        Authentication authentication) {
    String userId = authentication.getName();
    return invoiceRepository
            .findByIdAndOwnerId(id, userId)
            .orElseThrow(() -> new ResponseStatusException(
                    HttpStatus.NOT_FOUND));
}
~~~

Đoạn code minh họa cách ràng buộc một đối tượng với định danh đã xác thực, **chưa phải** một mô hình hoàn chỉnh cho hệ thống có chia sẻ quyền, tenant, proxy identity hoặc administrator. Cần bảo đảm **authentication.getName()** thực sự là khóa user/owner đúng trong hệ thống. Tên phương thức repository không thay thế test chứng minh lọc theo chủ sở hữu thực tế.

### 7.2. Mass assignment/overposting

Một request JSON có thể chứa **role**, **ownerId**, **isAdmin** dù UI không hiển thị trường đó. Nếu controller bind nguyên DTO vào entity và lưu, attacker có thể làm thay đổi field không được phép.

**@Valid** trên DTO có thể chặn giá trị sai định dạng nhưng không chứng minh user **được phép sửa field đó**. Nên dùng DTO đầu vào chỉ chứa thuộc tính được chỉnh sửa, và service lấy owner/role từ danh tính đã xác thực cùng chính sách server-side.

### 7.3. CSRF và cơ chế cookie

Đối với endpoint thay đổi trạng thái dùng cookie phiên tự động gửi, CSRF protection có thể cần thiết theo mô hình trình duyệt và chính sách hệ thống. Chặn input chứa ký tự lạ hoặc dùng **@Valid** không ngăn một request hợp lệ nhưng không được người dùng chủ động cho phép.

Khi đánh giá biện pháp hiện có, kiểm **CSRF token, Origin/SameSite, cấu hình Spring Security, loại request được bảo vệ** và các luồng không đi qua UI. Không kết luận mọi API dùng Bearer token đều tương đương cookie, cũng không cho rằng SPA thì mặc nhiên không có CSRF.

## 8. Path traversal, SSRF và canonicalization: rủi ro “kiểm một thứ, dùng thứ khác”

### 8.1. Kiểm định dạng file name chưa đủ nếu cho tạo đường dẫn tùy ý

Với đầu vào tên file, một cách giảm bề mặt rủi ro là để server ánh xạ **documentId → file path đã lưu**, thay vì nhận full path từ người dùng.

Nếu thật sự phải xử lý đường dẫn, cần xem:

- Giá trị được decode/normalize **trước khi** kiểm hay không.
- Đường dẫn là absolute hay relative, có component **..** hay không.
- **Canonical path** hoặc symlink có khiến file trỏ ra ngoài thư mục cho phép không.
- Có TOCTOU giữa kiểm và mở file không; hệ thống hỗ trợ cách mở an toàn nào?
- Bên dưới có mount, filesystem hoặc môi trường chạy khác dự kiến không?

Code **path.normalize().startsWith(root)** có thể là một lớp kiểm quan trọng, nhưng với **symlink hoặc thay đổi filesystem giữa lúc kiểm và lúc mở**, không thể mặc định đầy đủ. Với yêu cầu nghiêm ngặt cần sandbox, file ID server-side và primitive mở file phù hợp như **SecureDirectoryStream** khi có hỗ trợ.

### 8.2. SSRF: regex host chưa đủ nếu redirect/DNS thay đích

Giả sử code chỉ cho phép URL có **host = images.partner.test**, nhưng HTTP client tự follow **Location** sang host khác hoặc phân giải DNS lại ngay trước khi kết nối. Điều kiện đã kiểm với **URI** ban đầu có thể không còn đúng với **đích thực tế**.

Đánh giá hiệu lực của biện pháp SSRF nên hỏi:

1. URL có được parse, so exact scheme/host/port/path không?
2. Có áp policy lại trên **từng redirect hop** hay tắt follow không?
3. Đích IP sau DNS có nằm trong tập mạng được cho phép không?
4. Client có sử dụng **chính địa chỉ đã được kiểm**, tránh kiểm DNS một lần rồi tự resolve lại (**TOCTOU/DNS rebinding**) không?
5. Proxy, cloud metadata và outbound egress có hàng rào thực thi không?

**Một hàm isValidUrl() có thể hợp lệ về cú pháp nhưng không phải SSRF sanitizer.** Cần đọc đầy đủ cách client kết nối trong staging và log egress.

### 8.3. Parse rồi validate, không decode lại bất nhất

Các trường hợp dễ sai:

- Kiểm request thô nhưng thư viện sau đó **URL-decode lần hai**.
- Kiểm path đã normalize nhưng dùng **path chưa normalize** ở sink.
- Kiểm một hostname theo chuỗi con nhưng HTTP client parse thành host khác.
- Kiểm filename nhưng upload parser hoặc storage layer tự đổi tên/đường dẫn.
- Kiểm JSON schema ở lớp ngoài nhưng không giới hạn nested object/array.

Quy tắc tốt: quy định rõ bước **decode/parse**, **normalization** cần thiết theo nghiệp vụ, **validation** trên biểu diễn thực sự dùng, và **không biến đổi không kiểm soát** sau đó. Trong một số hệ thống, việc chuẩn hóa Unicode cần nhất quán khi so sánh, nhưng **normalization không tự là sanitization**.

## 9. Phương pháp xác minh một finding có bảo vệ hiện có

Dùng một hồ sơ kiểm chứng gồm **bằng chứng từ code**, **bằng chứng từ runtime** và **bằng chứng cho khoảng trống**.

### 9.1. Bước 1 — Hiểu cảnh báo và threat model

Ghi:

- Rule/query ID, công cụ, version, commit, file và dòng.
- Loại nguy cơ (SQLi, XSS, SSRF, path traversal, authorization...).
- Source: ai kiểm soát dữ liệu và khi nào?
- Sink: API nào tiêu thụ dữ liệu, trong ngữ cảnh gì?
- Mục tiêu kiểm thử: hậu quả cần ngăn là gì, những điều kiện nào đủ để phát sinh?

Đừng giảm severity chỉ vì endpoint cần đăng nhập nếu tài khoản quyền thấp vẫn truy cập được sink. Ngược lại, nếu endpoint không triển khai hoặc một feature flag tắt vĩnh viễn trong môi trường xác định, ghi rõ **assumption** và xem khả năng bật lại trong phát hành khác.

### 9.2. Bước 2 — Vẽ luồng và tìm các lớp bảo vệ

~~~mermaid
flowchart LR
    S["Source"] --> P["Parse/normalize"]
    P --> V["Validation cú pháp/nghiệp vụ"]
    V --> A["Authorization"]
    A --> C["Chuyển qua service/helper"]
    C --> D["Sink-specific defense"]
    D --> K["Sensitive sink"]
    M["CSP/WAF/egress/rate limit"] -. "Defense in depth" .-> K
~~~

**Cần hỏi cho từng lớp:**

- Chạy **trước sink** hay chỉ có mặt ở một đường đi khác?
- Biện pháp nằm ở **đúng phiên bản/đúng profile** runtime chưa?
- Khi thất bại có **fail closed** hay vẫn tiếp tục?
- Biện pháp có đủ cho **loại sink đang xét**?
- Có **đường bypass** qua endpoint khác, queue, batch, direct service call hoặc tương tác giữa các vai trò không?

### 9.3. Bước 3 — Xác minh bảo vệ độc lập với SAST

SAST nhìn code và có thể xem logic một validator nhưng không chắc annotation/provider/config thực sự hoạt động ở runtime. Vì vậy cần test:

- **Test unit của validator:** dữ liệu được chấp nhận/từ chối đúng theo luật.
- **Test tích hợp controller/service:** khi invalid, không có thao tác xuống repository, file hoặc outbound client.
- **Test quyền với hai tài khoản A/B:** B không truy cập hoặc sửa tài nguyên của A nếu không có quyền.
- **Test output encoding:** browser/response coi input là text đúng ngữ cảnh.
- **Test configuration:** security filter chain, Bean Validation provider, proxy, redirect, egress, cache.
- **DAST trên staging:** quan sát request/response, điều kiện lỗi và phạm vi mà scanner thực sự kiểm.

Một test đơn vị trực tiếp gọi **validate(...)** và thành công chưa chứng minh controller **sử dụng** validator ấy trên mọi request.

### 9.4. Bước 4 — Lặp lại với biến thể âm tính

Nếu dữ liệu bị từ chối đúng với một input sai, cần kiểm thêm các dạng:

| Nhóm | Ví dụ cần thử | Mục đích |
|---|---|---|
| Missing/null | Không có trường, null, chuỗi rỗng | Kiểm required/nullable, default |
| Boundary | Dưới min, đúng min, đúng max, vượt max | Kiểm off-by-one |
| Structure | Nested object lạ, extra field, array quá dài | Kiểm schema, overposting, resource |
| Encoding | Unicode, ký tự phân tách, biểu diễn được chuẩn hóa | Kiểm consistency giữa parse và use |
| Alternate path | Endpoint khác, batch job, async worker | Tìm đường bypass guard |
| Identity | Chưa đăng nhập, user A, user B, admin test | Kiểm authorization khác validation |
| Sink variant | SQL query khác, HTML context khác, redirect hop | Xác định defense có đúng mọi vị trí |
| Runtime | Cấu hình staging/prod, library version, feature flag | Kiểm assumptions của finding |

Không phải mọi test cần là payload tấn công. Với logic validation, input sai hình thức và dữ liệu thử nghiệm có kiểm soát thường đủ để chứng minh một quyết định chặn. Với injection, ưu tiên kiểm cấu trúc query/DOM/URL, các API an toàn và tác dụng thực tế mà không ảnh hưởng hệ thống ngoài quyền.

### 9.5. Bước 5 — Kết luận có điều kiện rõ ràng

Không có một nhãn duy nhất giải thích mọi trường hợp:

| Kết luận | Bằng chứng yêu cầu | Hành động |
|---|---|---|
| **True positive / confirmed** | Luồng có thể chạy, bảo vệ không đủ, rủi ro được xác nhận | Sửa nguyên nhân, thêm hồi quy |
| **False positive** | Code/guard/sink được hiểu sai, không có luồng rủi ro theo giả định đúng | Ghi chứng cứ, có thể tinh chỉnh rule |
| **Mitigated by verified control** | Đường code đáng ngờ tồn tại nhưng lớp phòng vệ cụ thể ngăn tác động đã được xác minh | Ghi lớp phụ thuộc, owner và điều kiện thay đổi |
| **Needs investigation** | Chưa biết provider/config, đường đi, thư viện hoặc dữ liệu test | Giữ finding mở, bổ sung kiểm chứng |
| **Coverage gap** | Một nguồn, sink, role hoặc môi trường chưa được kiểm tra | Báo thiếu độ phủ riêng, bổ sung test |
| **Accepted risk** | Rủi ro còn tồn tại nhưng có quyết định chấp nhận của người có thẩm quyền | Ghi người duyệt, phạm vi, thời hạn |

Tùy quy trình của tổ chức, **mitigated** có thể được ghi như risk reduction, accepted risk hoặc trạng thái khác; **không đánh tráo thành false positive** khi rủi ro gốc vẫn tồn tại nhưng được chặn bởi cấu hình bên ngoài có thể thay đổi.

## 10. Semgrep và CodeQL: mô hình hóa validator như thế nào cho đúng?

### 10.1. Taint rule có thể báo sai khi không hiểu một sanitizer

Một rule Semgrep thường khai báo **pattern-sources**, **pattern-sinks**, và tùy nhu cầu **pattern-sanitizers** hoặc propagators. Ví dụ minh họa để tìm dữ liệu request được truyền vào đối số của API SQL thô:

~~~yaml
rules:
  - id: java-untrusted-to-raw-sql
    languages: [java]
    severity: WARNING
    message: "Review SQL built from request-controlled values."
    mode: taint
    pattern-sources:
      - pattern: $REQ.getParameter(...)
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: $STMT.executeQuery($SQL)
          - focus-metavariable: $SQL
      - patterns:
          - pattern: $CONN.prepareStatement($SQL)
          - focus-metavariable: $SQL
~~~

Đây là **quy tắc học thuật phạm vi hẹp**, không bao phủ mọi source/sink hoặc engine. Nó theo source servlet **getParameter(...)** tới biểu thức SQL. Nếu SQL là literal cố định và input được gắn vào PreparedStatement bằng **setString(...)**, rule không nên coi chính input ấy là SQL string. Nếu câu SQL được ghép từ input **trước** khi gọi **prepareStatement**, vẫn có nguy cơ.

### 10.2. Vì sao không nên khai báo sanitizer tùy tiện?

Một đoạn rule minh họa cho **một loại sink riêng** có thể dùng:

~~~yaml
pattern-sanitizers:
  - pattern: escapeHtmlText(...)
    exact: true
~~~

Nhưng **chỉ** thêm vào rule XSS dành cho **HTML text** nếu đã xem implementation và chứng minh cách escape phù hợp. Không thêm một sanitizer HTML vào rule SQL. Không khai báo mọi hàm tên **validateInput(...)** là sanitizer.

Ví dụ helper:

~~~java
String sanitizeInput(String value) {
    return value.trim();
}
~~~

**trim** không làm chuỗi an toàn cho SQL injection hoặc HTML output. Nếu rule coi kết quả của helper là sạch, scanner có thể tạo **false negative**.

Một helper kiểm **isAllowed(value)** rồi **return false** có thể là **barrier guard** theo nhánh, khác với sanitizer trả chuỗi đã biến đổi. Khi mô hình hóa, phải thể hiện đúng kiểu kiểm và điều kiện chạy sink.

### 10.3. CodeQL: kiểm luồng theo mô hình và giới hạn barrier

Trong CodeQL, các truy vấn data flow/taint có thể định nghĩa **source**, **sink**, **barrier** và các bước luồng bổ sung. **Path query** giúp xem các bước mà phân tích suy ra giữa source và sink.

Một source→sink path **không tự khẳng định** mọi điều kiện rẽ nhánh đều khả thi. Đồng thời, một barrier được mô hình hóa quá rộng có thể làm biến mất finding thật. Với những yêu cầu phức tạp, CodeQL **flow state** có thể giữ nhiều thuộc tính khác nhau của dữ liệu, ví dụ đường dẫn còn khả năng là absolute hay còn chứa traversal component. Điều đó hữu ích khi **một kiểm tra đơn lẻ chưa đủ**, nhưng hai kiểm tra phối hợp mới bảo vệ được sink.

**Đừng suy rằng engine đã mô hình hóa mọi validator của dự án.** Library version, kiểu gọi hàm, proxy và custom helper ảnh hưởng đường phân tích. Nếu rule bỏ qua một validator hợp lệ, có thể bổ sung model hoặc điều chỉnh rule sau khi có test hồi quy; nếu kết quả giảm false positive mà bỏ sót ca lỗi thật, đó không phải cải tiến.

### 10.4. Bộ regression test cho quy tắc

| Test fixture | SAST nên làm gì? |
|---|---|
| Request → ghép SQL → executeQuery | Báo |
| Request → SQL ghép chuỗi → prepareStatement | Báo |
| Request → PreparedStatement parameter **setString**; SQL literal | Không báo SQL injection qua dữ liệu được bind |
| Request → trim → ghép SQL | Vẫn báo |
| Request → một hàm escape HTML → ghép SQL | Vẫn báo SQL injection |
| Request → validator được chứng minh chặn nhánh trước sink | Tùy loại validation và sink; cần so hành vi |
| Source không thực sự đến sink vì hai nhánh loại trừ nhau | Tránh false positive nếu engine có đủ path sensitivity |
| Source đi qua helper khác file rồi đến sink | Kiểm khả năng liên hàm/liên tệp, ghi giới hạn |

Khi viết test rule Semgrep, có thể dùng chú thích **ruleid: <id>** ở trước vị trí kỳ vọng cảnh báo và **ok: <id>** ở trước vị trí không nên báo; chạy **semgrep --test** trên rule và fixture phù hợp. Bài học này tập trung vào **đánh giá biện pháp bảo vệ**, không coi rule minh họa là bộ nhận diện production đã qua kiểm chứng.

## 11. Tình huống thực hành xuyên suốt: API sửa hồ sơ người dùng

Giả sử ứng dụng quản lý hồ sơ có endpoint **PATCH /api/profiles/{id}**. Tài khoản A được phép cập nhật tên hiển thị của chính A; không được sửa **role**, **ownerId** hoặc hồ sơ của B. Hệ thống dùng Spring MVC, repository và trang web hiển thị tên người dùng.

### 11.1. Thiết kế dễ nhầm

~~~java
@PatchMapping("/api/profiles/{id}")
Profile update(
        @PathVariable @Positive Long id,
        @Valid @RequestBody ProfileRequest req) {
    Profile profile = repository.findById(id).orElseThrow();
    profile.setDisplayName(req.displayName());
    profile.setRole(req.role());
    return repository.save(profile);
}
~~~

Giả sử **ProfileRequest** có **@NotBlank** và **@Size(max = 80)** trên **displayName**. Các vấn đề cần phân biệt:

- **Input validation:** kiểm tên không rỗng, độ dài hợp lệ.
- **Authorization:** code trên chưa cho thấy việc kiểm người gọi có quyền sửa hồ sơ **id** này.
- **Mass assignment/overposting:** **role** được lấy từ request và ghi vào profile, trong khi nghiệp vụ không cho phép.
- **XSS:** nếu trang hiển thị **displayName** qua **innerHTML** thì kiểm độ dài không đủ.
- **SQL injection:** chưa thể kết luận chỉ từ code repository; phải xem cách truy vấn thực hiện.

Một finding về authorization **không thể được đóng** vì có @Valid trên DTO.

### 11.2. Thiết kế tách quyền và dữ liệu được sửa

Ý tưởng cải thiện:

~~~java
record EditDisplayName(
    @NotBlank @Size(max = 80) String displayName
) {}

@PatchMapping("/api/profiles/{id}")
ProfileView update(
        @PathVariable @Positive Long id,
        @Valid @RequestBody EditDisplayName req,
        Authentication authentication) {
    String actorId = authentication.getName();
    Profile profile = profileService.loadEditable(id, actorId);
    profile.setDisplayName(req.displayName());
    return profileService.saveAsView(profile);
}
~~~

**Các giả định phải được kiểm chứng:**

1. **loadEditable(id, actorId)** thực sự kiểm quyền trên hồ sơ được yêu cầu, không chỉ kiểm actor đã đăng nhập.
2. **EditDisplayName** chỉ expose field người dùng được sửa; binding JSON có quy tắc rõ ràng cho extra fields theo cấu hình parser (và test không có field admin được map).
3. **@Valid** có hiệu lực, invalid data bị từ chối trước save.
4. **saveAsView** không vô tình làm lộ trường nhạy cảm.
5. Frontend dùng output encoding phù hợp khi render displayName.
6. Các đường update khác — job nội bộ, API cũ, admin tool — có chính sách riêng, không dựa hoàn toàn vào endpoint này.

### 11.3. Ma trận kiểm chứng

| Tình huống | Input | Kỳ vọng |
|---|---|---|
| A sửa tên của A | Tên hợp lệ | 2xx, dữ liệu thay đổi đúng |
| A sửa tên của A | Chuỗi rỗng / vượt 80 ký tự | 4xx, không ghi database |
| A sửa hồ sơ B | Tên hợp lệ | 403/404 hoặc từ chối tương đương, không sửa B |
| A cố truyền **role=admin** | JSON có extra field | Không tăng quyền; không bind role vào entity |
| A xem tên có ký tự markup | Dữ liệu hợp lệ theo nghiệp vụ | Render thành text hoặc HTML an toàn |
| Người chưa đăng nhập | Payload hợp lệ | Bị từ chối theo chính sách auth |
| A dùng đường API cũ | Payload tương tự | Không được bypass quyền hay validation |
| Validator tắt do cấu hình sai | Payload không hợp lệ | Test phát hiện ngay trước release |

Mỗi ca cần bằng chứng ngoài HTTP status: với ca không được phép, kiểm **không có side effect** trong database. Với ca XSS, kiểm cách UI render, không chỉ endpoint JSON trả 200.

## 12. DAST và test tích hợp giúp kiểm chứng điều gì?

**DAST** như OWASP ZAP quan sát request/response của ứng dụng đang chạy. Nó có thể giúp thấy việc reject input, cookie, header, redirect, phản hồi HTML và một số hành vi injection. Tuy nhiên DAST không tự nhận biết mọi **quy định nghiệp vụ** hoặc so sánh tài khoản A/B nếu không được cấu hình/thiết kế test thích hợp.

### 12.1. Quy trình kiểm chứng bảo vệ tại staging

1. **Phạm vi:** dùng môi trường staging cô lập được cấp phép, dữ liệu giả, tài khoản test A/B và giới hạn request.
2. **Khám phá:** dùng browser hoặc tài liệu API để tìm đúng endpoint, method, route và thao tác liên quan.
3. **Baseline hợp lệ:** chạy một request hợp lệ để biết hành vi dự kiến.
4. **Input invalid:** thử giá trị ngoài range, null, không đúng schema, ký tự định dạng và trường lạ.
5. **Bằng chứng sink:** kiểm repository/HTTP stub/event log có phát sinh side effect sau request bị reject không.
6. **Bảo vệ ngữ cảnh:** kiểm HTML output, SQL binding, quyền đối tượng, redirect, egress theo từng finding.
7. **Hồi quy:** sau khi sửa, chạy lại cả negative và positive cases để phát hiện trường hợp chặn quá mức.
8. **Triage:** đối chiếu finding SAST với test và giữ ghi chú rõ về những đường chưa kiểm.

### 12.2. Những điều DAST không tự chứng minh

- **Không tái hiện được SQLi** chưa chắc rule SAST báo sai: scanner có thể không tới đúng code path hoặc app xử lý lỗi khác.
- **Response 400** chưa chắc validator chặn trước sink: ứng dụng có thể đã thực hiện thao tác rồi mới lỗi.
- **Không có XSS hiển thị** có thể vì frontend khác, role khác hoặc feature flag chưa bật.
- **WAF chặn request** chứng minh một lớp phòng vệ ở thời điểm test, không chứng minh code gốc đã an toàn.
- **ZAP completed** không nghĩa scanner đã kiểm tất cả API, role và trạng thái SPA.

Với finding có ảnh hưởng cao, kết hợp **code trace**, **unit/integration tests**, **log runtime sạch dữ liệu nhạy cảm** và DAST trong scope. Không cần kiểm thử trên production hoặc dữ liệu khách hàng thật để có bằng chứng hữu ích.

## 13. Dùng bằng chứng để ra quyết định trong CI/CD

Một pipeline hiệu quả không chỉ chạy scanner mà còn kiểm **độ tin cậy của những biện pháp được viện dẫn để đóng finding**.

~~~mermaid
flowchart TB
    A["Pull request"] --> B["Build, unit + integration tests"]
    B --> C["SAST: Semgrep / CodeQL"]
    C --> D["Triage source → guard → sink"]
    D --> E{"Bảo vệ đã được chứng minh?"}
    E -- "Chưa" --> F["Giữ finding / thêm test / sửa code"]
    F --> A
    E -- "Có" --> G["Deploy staging được cấp phép"]
    G --> H["ZAP + test âm tính/dương tính theo ngữ cảnh"]
    H --> I{"Có bypass, side effect hoặc coverage gap?"}
    I -- "Có" --> F
    I -- "Không" --> J["Ghi evidence + trạng thái finding"]
    J --> K["Release quality gate"]
~~~

### 13.1. Những cổng chất lượng nên tách riêng

| Gate | Kiểm gì? | Hành động khi không đạt |
|---|---|---|
| **Build/extraction** | SAST đã phân tích đúng commit và mã cần thiết chưa? | INCOMPLETE; không cho “scan xanh” giả |
| **Rule regression** | Rule vẫn báo ca dương tính, không báo nhầm ca âm tính? | Sửa rule/test |
| **Input validation tests** | Giá trị sai bị reject, không có side effect? | Chặn PR/triage theo mức độ |
| **Sink-specific tests** | Parameterized query, output encoding, URL policy có đúng? | Sửa tại sink |
| **Authorization tests** | A/B, tenant, role, endpoint thay thế | Chặn release khi lỗi nghiêm trọng |
| **DAST staging** | Scope, account, state, response và coverage | INCOMPLETE khi quét chưa đủ |
| **Finding triage** | Có bằng chứng để đóng/giảm mức rủi ro? | Giữ mở, yêu cầu xác minh |
| **Risk exception** | Có owner, lý do, thời hạn và biện pháp bù trừ? | Không chấp nhận ngoại lệ mơ hồ |

### 13.2. Đo độ phủ theo bảo vệ, không chỉ số ca test

Ví dụ một service có bốn cách gọi **updateProfile**:

- REST API người dùng.
- REST API quản trị.
- Message queue consumer.
- CLI migration nội bộ.

Nếu validation chỉ chạy ở REST API người dùng, báo cáo **“@Valid có mặt”** không đủ. Cần ma trận **entry point × validation × auth × sink** và số đường được kiểm chứng.

Một bảng theo dõi đơn giản:

| Entry point | Guard đúng? | Sink-specific defense? | Test runtime? | Trạng thái |
|---|---|---|---|---|
| User REST | Có | Có | Có | Được xác minh |
| Admin REST | Có theo quyền admin | Có | Có | Được xác minh |
| Queue consumer | Chưa biết | Có | Chưa | Coverage gap |
| Migration CLI | Dữ liệu nội bộ nhưng có thể ảnh hưởng | Có | Chưa | Cần xem xét |

Điểm có status **chưa** không tự đồng nghĩa có lỗ hổng, nhưng cũng không được gộp vào nhóm đã xác minh an toàn.

### 13.3. Quy trình quản lý ngoại lệ và false positive

Khi kết luận một finding không cần sửa code ngay, lưu:

- ID scanner/rule/query và commit bị ảnh hưởng.
- Bằng chứng source–sink, guard hoặc biện pháp bảo vệ tại sink.
- Kết quả test chứng minh tác dụng, môi trường và phiên bản cấu hình.
- **Giả định phụ thuộc**: ví dụ WAF policy, CSP, egress network, framework escaping.
- Người xác nhận và ngày đánh giá lại.
- Điều kiện mở lại: nâng thư viện, đổi endpoint, đổi validator, thay renderer, bật feature flag, thay proxy hoặc công cụ phân tích.

**Không tắt rule toàn repository** chỉ vì một finding sai. Nếu false positive thực sự lặp lại do một model thiếu, bổ sung test và sửa model hoặc dùng exception đủ hẹp, có lý do và thời hạn.

## 14. Các tình huống thảo luận ngắn

### Tình huống A — Có @Size nên SQL an toàn?

Một endpoint chỉ nhận tên dài tối đa 40 ký tự, sau đó tự nối tên vào SQL. SAST báo SQL injection.

**Đánh giá:** @Size không bảo đảm chống thay đổi cú pháp SQL. Cần dùng parameterization. Validation bổ sung để giới hạn nghiệp vụ, nhưng không đủ đóng finding.

### Tình huống B — Sanitizer HTML có mặt nhưng sink dùng dữ liệu gốc

~~~javascript
const clean = sanitizeHtml(untrusted);
target.innerHTML = untrusted;
~~~

**Đánh giá:** sanitizer tạo ra **clean**, nhưng sink lại đọc **untrusted**. Có sanitizer trong file là không đủ; luồng từ source tới sink vẫn thiếu bảo vệ.

### Tình huống C — A không sửa được hóa đơn B nhờ nút bị ẩn

SPA ẩn nút chỉnh sửa hóa đơn không thuộc user, nhưng API vẫn chấp nhận request hợp lệ nếu gọi trực tiếp.

**Đánh giá:** client-side visibility không phải authorization. Test gửi request bằng A tới hóa đơn B (dữ liệu giả đã cấp phép), kiểm server từ chối và không có side effect.

### Tình huống D — Mã vẫn nguy hiểm nhưng egress firewall chặn kết nối

SAST báo SSRF trong service nhận URL tùy ý. Staging có egress policy chặn mạng khác allowlist.

**Đánh giá:** firewall có thể **giảm hoặc chặn tác động** trong môi trường được kiểm chứng, nhưng code vẫn chấp nhận URL ngoài ý định. Cần ghi phụ thuộc vào network policy, kiểm DNS/redirect và đánh giá nếu deployment khác không có policy. Không nên tự gắn false positive chỉ dựa vào trạng thái staging.

### Tình huống E — Test chỉ kiểm HTTP 400

SAST báo truy cập file ngoài thư mục cho phép. API trả 400 khi nhận tên file lạ.

**Đánh giá:** cần biết 400 đến từ validator trước thao tác đọc file hay một lỗi xảy ra sau khi đã mở file. Dùng filesystem stub/log hoặc unit test có spy để chứng minh không có lần đọc trái phép.

### Tình huống F — Input được JSON parser parse rồi validate

Controller kiểm các trường trong JSON object nhưng không giới hạn kích thước và độ sâu của payload. Một request rất lớn gây tiêu hao tài nguyên ngay trong bước parse.

**Đánh giá:** validation sau parse **không tự bảo vệ parser**. Cần giới hạn request body, nesting và resource ngay tại gateway/server/parser, rồi kiểm schema và nghiệp vụ sau đó.

## 15. Câu hỏi tự đánh giá

**Câu 1.** SAST báo SQL injection. Bạn nhìn thấy điều kiện **name.length() <= 80** trước khi ghép name vào query. Có thể đóng false positive không?

**Đáp án:** Không chỉ dựa vào điều kiện độ dài. Cần chứng minh sink không cho input thay đổi cú pháp SQL, ưu tiên parameterization và kiểm thực thi.

**Câu 2.** Một endpoint có **@Valid @RequestBody**. Bằng chứng nào cần để kết luận validation thật sự hoạt động?

**Đáp án:** Có provider và cấu hình phù hợp, test request sai bị reject, xác nhận service/sink không chạy khi invalid; kiểm các entry point khác có thể bỏ qua controller.

**Câu 3.** Khi nào output encoding có thể giúp xử lý finding XSS mà input validation không xử lý được?

**Đáp án:** Khi dữ liệu hợp lệ theo nghiệp vụ vẫn được đưa vào HTML/DOM. Encoding hoặc safe DOM API đảm bảo dữ liệu được xem là văn bản ở đúng ngữ cảnh; kiểm đầu vào không thay nó.

**Câu 4.** Tại sao **id > 0** không đủ để bảo vệ **GET /invoices/{id}**?

**Đáp án:** Đây là kiểm hợp lệ của định danh, không kiểm người gọi có quyền với hóa đơn ấy. Cần authorization theo object/tenant ở server.

**Câu 5.** Một hàm tên **sanitizeInput** chỉ dùng **trim()**. Có nên khai báo nó làm sanitizer cho rule SQL injection không?

**Đáp án:** Không. Trim không chứng minh dữ liệu an toàn cho SQL; khai báo sai có thể tạo false negative.

**Câu 6.** ZAP không tái hiện XSS, nhưng CodeQL cho thấy input có thể đến **innerHTML**. Có thể kết luận CodeQL báo sai không?

**Đáp án:** Chưa. Cần kiểm đường đi thực tế, role/state, nguồn dữ liệu, cách DOM render và phạm vi DAST; nếu có đường bypass hoặc test chưa phủ, giữ needs investigation.

**Câu 7.** Một WAF bảo vệ endpoint hôm nay. Nên phân loại SAST finding thế nào?

**Đáp án:** Đánh giá biện pháp bù trừ theo bằng chứng, môi trường, thay đổi cấu hình và rủi ro gốc. Có thể ghi mitigated under verified control, không mặc định false positive.

**Câu 8.** Một biểu thức được validate trước khi decode thêm một lần rồi dùng làm file path. Rủi ro gì?

**Đáp án:** Giá trị tại sink khác biểu diễn đã được kiểm; có thể có canonicalization/decoding bypass. Cần nhất quán parse/normalize/validate và áp policy trên giá trị thực dùng.

**Câu 9.** Vì sao phải có test dương tính cho dữ liệu hợp lệ lẫn test âm tính cho dữ liệu bị từ chối?

**Đáp án:** Test âm tính chứng minh chặn sai đầu vào; test dương tính chứng minh guard không phá nghiệp vụ. Cả hai giúp phát hiện rule hoặc sửa code quá hẹp/quá rộng.

**Câu 10.** Khi nào báo **coverage gap** thay vì false positive?

**Đáp án:** Khi chưa kiểm được endpoint, role, source, sink, runtime hoặc điều kiện cụ thể. Thiếu bằng chứng không đồng nghĩa cảnh báo sai.

## 16. Bảng kiểm khi review một biện pháp bảo vệ hiện có

- [ ] Đã xác định source, sink, threat model và đường propagation cụ thể.
- [ ] Đã phân biệt validation cú pháp, validation nghiệp vụ và sink-specific defense.
- [ ] Guard/sanitizer có chạy trên **mọi đường quan trọng** tới sink.
- [ ] Giá trị được kiểm chính là giá trị thực dùng sau parse/normalize.
- [ ] Kiểm tra thất bại sẽ dừng xử lý và không phát sinh side effect.
- [ ] Annotation, provider, interceptor/proxy và security filter thực sự hoạt động ở runtime.
- [ ] SQL sử dụng bind parameter đúng API; identifier động có allowlist hằng.
- [ ] HTML/DOM dùng safe API hoặc encoding/sanitizer đúng ngữ cảnh.
- [ ] Authorization được kiểm theo đối tượng, tenant, role thay vì chỉ kiểm định dạng ID.
- [ ] Đích file/HTTP có path/URL policy, DNS/redirect/egress khi cần.
- [ ] Có test cho boundary, null, nested input, role và đường entry point thay thế.
- [ ] Kết quả DAST được đối chiếu với source code và log side effect.
- [ ] False positive/mitigated/accepted risk/coverage gap được phân loại khác nhau.
- [ ] Regression test và người sở hữu lớp bảo vệ đã được ghi nhận.
- [ ] Kết quả được gắn với đúng commit, scanner version, cấu hình và môi trường kiểm.

## Tài liệu tham khảo

- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html) — phân biệt cú pháp/ngữ nghĩa, allowlist, parse và kiểm consistency.
- [OWASP — SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html) — parameterized query, allowlist identifier và giới hạn validation.
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) — output encoding/sanitization theo ngữ cảnh và safe sink.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — kiểm quyền theo tài nguyên và nguyên tắc least privilege.
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — allowlist, DNS, redirect và egress.
- [Spring Framework — Java Bean Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html) và [Spring MVC Validation](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-controller/ann-validation.html) — constraints và runtime activation.
- [Semgrep — Taint Analysis](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/) — source/sink/sanitizer/propagation, đọc kết quả.
- [CodeQL — About Data Flow Analysis](https://codeql.github.com/docs/writing-codeql-queries/about-data-flow-analysis/) và [Flow State](https://codeql.github.com/docs/codeql-language-guides/using-flow-labels-for-precise-data-flow-analysis/) — mô hình data flow, barrier và partial sanitization.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — kiểm thử hành vi ứng dụng đang chạy.

**Ghi nhớ:** khi đánh giá một finding SAST, đừng hỏi **“có kiểm tra đầu vào không?”** mà hãy hỏi **“biện pháp nào thực sự ngăn nguy cơ ở sink, trên đúng đường đi và trong đúng môi trường?”**. Validation kiểm định dạng/nghiệp vụ, parameterization bảo vệ SQL, output encoding bảo vệ ngữ cảnh hiển thị, authorization bảo vệ tài nguyên; WAF/CSP/egress là những lớp bổ sung có điều kiện. Chỉ đóng cảnh báo hoặc giảm mức rủi ro khi có **bằng chứng mã nguồn, kiểm thử runtime và các giả định đã được ghi rõ**, rồi duy trì bằng regression tests và quality gates trong CI/CD.

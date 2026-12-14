# Tách cấu hình cho mã chính, mã test và mã sinh khi có lý do

Trong một dự án Java, không phải mọi tệp nguồn đều có cùng vai trò. **Mã chính** có thể phục vụ yêu cầu người dùng và chạy trong production; **mã test** thường tạo dữ liệu giả, chủ động kích hoạt ngoại lệ hoặc kiểm tra các đường lỗi; **mã sinh** có thể được tạo lại bởi annotation processor, trình sinh API client, công cụ tạo ORM model hoặc bước build.

Vì vậy, một quy tắc phân tích tĩnh có thể rất quan trọng đối với mã chính nhưng cần cách đánh giá khác đối với một đoạn fixture test. Ngược lại, không được kết luận “test hoặc generated code thì không cần quét”: code test có thể làm lộ secret, còn mã sinh vẫn có thể nằm trong ứng dụng production và gây rò rỉ tài nguyên, SQL injection hoặc null dereference.

Bài học thuộc chương **Chính sách và ngoại lệ** trong mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mục tiêu là thiết kế **chính sách kiểm tra khác nhau khi có lý do**, hiểu các lớp cấu hình rule/scope/severity/quality gate/suppression, giữ độ bao phủ khi phân tích mã nguồn và bytecode Java, biết cách xác minh ngoại lệ không biến thành false negative và áp dụng thực tế trong IDE, build, CI.

**Nguyên tắc xuyên suốt:** *Tách cấu hình theo vai trò và rủi ro của mã, không tắt phân tích hàng loạt chỉ dựa vào tên thư mục.*

## 1. Vì sao cần phân biệt ba nhóm mã?

Giả sử repository có cấu trúc quen thuộc:

~~~text
project/
  src/
    main/java/                   <- Mã ứng dụng
    test/java/                   <- Unit/integration tests
  build/
    generated/                   <- Mã do bước build sinh ra
    classes/                     <- Bytecode biên dịch
  ...
~~~

Đây là cấu trúc **minh họa**. Dự án có thể dùng Maven, Gradle, nhiều module, thư mục test fixtures hoặc generated sources khác. Một tệp có nằm trong `src/main/java` không chưa đủ để xác định rủi ro: một generated class có thể được đưa vào artifact production, còn test utility có thể được đóng gói trong một công cụ nội bộ có quyền truy cập dữ liệu thật.

| Loại mã | Vai trò thường gặp | Mối quan tâm chính |
| --- | --- | --- |
| **Mã chính (production/main)** | Thực thi nghiệp vụ, nhận dữ liệu, quản lý tài nguyên và bảo mật runtime | Lỗi correctness, security, reliability, API contracts, khả năng duy trì |
| **Mã test** | Xác minh mã chính, tạo mock, fixture, dữ liệu bất thường và đường lỗi | Độ tin cậy của test, false positive do ví dụ lỗi cố ý, test có thể rò secret/tài nguyên |
| **Mã sinh (generated)** | Tạo code từ schema, annotation, template hoặc công cụ | Ai sở hữu code, đường sửa bền vững, coverage runtime và lỗi do generator/template |

**Không phải mọi mã test đều vô hại**: test có thể kết nối database thật, gọi dịch vụ ngoài, ghi file, đọc secret của CI, hoặc khởi động container. **Không phải mọi mã sinh đều an toàn**: code được sinh vẫn có hành vi thật nếu được biên dịch và chạy trong ứng dụng.

Vì vậy, việc chia cấu hình nên bắt đầu từ **sự khác biệt trong mục đích, khả năng sửa và rủi ro**, chứ không từ một danh sách path muốn bỏ qua cho nhanh.

## 2. “Tách cấu hình” có thể nghĩa là năm việc khác nhau

Một profile phân tích không chỉ bao gồm “bật hay tắt rule”. Cần phân biệt các lớp:

1. **Scope / coverage:** tệp, module, class, source set, bytecode và entry point nào được đưa vào phân tích?
2. **Rule enablement:** bộ luật nào được thực thi trên từng nhóm mã?
3. **Rule parameters và severity:** cùng một luật nhưng có threshold, ngữ cảnh hoặc mức phân loại khác nhau không?
4. **Reporting / quality gate:** finding nào hiển thị, finding nào làm fail build hoặc PR?
5. **Exception / suppression:** trường hợp cụ thể nào được miễn, do ai phê duyệt và khi nào xem lại?

~~~mermaid
flowchart TD
    I["Source/JAR + classpath"] --> S["1. Xác định phạm vi"]
    S --> R["2. Chạy rule được bật"]
    R --> E["3. Tạo findings và mức phân loại"]
    E --> F["4. Filter / baseline / quality gate"]
    F --> O["Báo cáo IDE / CI"]
    X["5. Suppression / ngoại lệ"] -.-> F
~~~

**Một lỗi ở tầng khác nhau cần cách sửa khác nhau.** Nếu file bị loại khỏi scope, đổi severity không khiến rule chạy trên file ấy. Nếu rule chạy nhưng finding bị ẩn vì filter, tăng call depth không giúp người đọc thấy cảnh báo. Nếu một trường hợp là false positive do thiếu model thư viện, tắt rule trên toàn bộ test source set có thể làm mất những lỗi thật.

### Phân biệt ba kết luận về “không có warning”

~~~text
A. Đã quét và không phát hiện lỗi trong phạm vi/rule đang chạy.
B. Không quét file hoặc không chạy rule, nên không có kết quả.
C. Có finding nhưng bị filter, suppress hoặc loại bởi baseline.
~~~

Cả ba đều có thể cho giao diện “0 warnings”. Chỉ trường hợp A có thể cung cấp một mức bằng chứng hạn chế cho **phạm vi đã kiểm tra**; ngay cả vậy, nó không phải chứng minh chương trình hoàn toàn an toàn.

## 3. Mục tiêu chính sách: cân bằng tín hiệu và độ bao phủ

Mục tiêu của một chính sách phân tích tĩnh không nên là “mọi tệp đều có cùng số rule” hoặc “không còn warning màu đỏ”. Nên đánh giá theo bốn trục:

| Tiêu chí | Câu hỏi |
| --- | --- |
| **Độ bao phủ** | Các điểm vào runtime, thư viện và đường dữ liệu quan trọng đã được xét chưa? |
| **Chất lượng tín hiệu** | Finding có đủ căn cứ để triage, hay nhiễu do code được cố ý viết để test? |
| **Chi phí** | IDE, build và CI có thể xử lý số file/độ nhạy này với thời gian/bộ nhớ phù hợp không? |
| **Khả năng sửa** | Developer có thể sửa trực tiếp, phải sửa template/generator, hay chỉ có thể báo upstream? |

Một ngoại lệ tốt **nêu rõ mục tiêu được bảo vệ** và **giới hạn tác dụng**. Ví dụ: nới quy tắc về độ dài method cho file fixture tự sinh có thể hợp lý nếu generator quyết định cấu trúc. Nhưng loại toàn bộ generated bytecode khỏi rule SQL injection trong khi nó tạo truy vấn ở production là thay đổi coverage cần đánh giá kỹ.

## 4. Baseline cho mã chính: ưu tiên thuộc tính ảnh hưởng runtime

Mã chính thường nhận dữ liệu người dùng và điều phối hoạt động hệ thống. Những luật liên quan tới rủi ro runtime thường có giá trị cao:

- Null dereference và vi phạm nullness contract.
- Resource leak, use-after-close, sai thứ tự giao dịch hoặc lock/unlock.
- SQL injection, command injection, path traversal, dữ liệu không tin cậy đi tới sink.
- Lỗi số học, index, thao tác với trạng thái mutable và điều kiện.
- Bỏ qua giá trị trả về quan trọng hoặc exception có ý nghĩa.
- API lỗi thời nguy hiểm hoặc quy tắc kiến trúc được nhóm chấp thuận.

Ví dụ:

~~~java
import java.sql.SQLException;
import java.sql.Statement;

final class UserRepository {
    void search(Statement statement, String fromRequest)
            throws SQLException {
        String sql =
            "SELECT id FROM users WHERE name = '" + fromRequest + "'";
        statement.executeQuery(sql);
    }
}
~~~

Nếu `fromRequest` đến từ HTTP request chưa tin cậy, việc ghép chuỗi trực tiếp vào SQL có nguy cơ injection. Với mã chính, một luật taint có source/sink model đúng thường cần được ưu tiên.

Tuy nhiên **không thể chỉ dựa trên file nằm trong `src/main/java`** mà khẳng định `fromRequest` là source chưa tin cậy; cần biết nguồn dữ liệu và đường gọi. Cũng không phải mọi rule có severity cao đều phải chặn CI nếu công cụ đang báo false positive do model chưa hoàn thiện. Chính sách cần phân biệt **finding có bằng chứng** và **quy tắc cấu trúc cần rà soát**.

### Ví dụ sửa đúng rủi ro

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

final class UserRepositorySafe {
    void search(Connection connection, String fromRequest)
            throws SQLException {
        try (PreparedStatement statement = connection.prepareStatement(
                "SELECT id FROM users WHERE name = ?")) {
            statement.setString(1, fromRequest);
            statement.executeQuery();
        }
    }
}
~~~

`PreparedStatement` với bind parameter xử lý giá trị dữ liệu ở ngữ cảnh SQL phù hợp hơn so với ghép câu lệnh. **Không nên thay việc sửa logic bằng cách tắt cảnh báo** trên `UserRepository`.

## 5. Mã test thường cần ngoại lệ, nhưng là ngoại lệ có giới hạn

Unit test có thể **cố ý truyền `null`**, tạo stream không hợp lệ, gọi API sai thứ tự hoặc dùng dữ liệu chứa ký tự nguy hiểm để xác minh cơ chế phòng vệ. Nếu quét test bằng mọi rule áp dụng cho mã chính và đánh đồng mọi path, người đọc có thể thấy nhiều finding về những tình huống cố ý.

Ví dụ với JUnit Jupiter (cần dependency JUnit 5 phù hợp):

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

final class ParserTest {
    @Test
    void rejectsNullInput() {
        assertThrows(IllegalArgumentException.class,
            () -> Parser.parse(null));
    }
}
~~~

`Parser` là API ứng dụng minh họa được kỳ vọng **ném `IllegalArgumentException` khi input null**. `null` trong test là đầu vào chủ động để xác minh hợp đồng, không có nghĩa test cần im lặng trước mọi rủi ro.

Tùy luật, một checker đơn giản có thể xem `Parser.parse(null)` là lời gọi vi phạm tiền điều kiện. Nếu mục đích của test là xác minh behavior khi có input sai, nhóm có thể cần cơ chế ngoại lệ **cục bộ**, hoặc rule hiểu `assertThrows`. Không nhất thiết phải tắt mọi nullness rule trên `src/test/java`.

### Nên giữ những phép kiểm tra nào ở mã test?

| Loại kiểm tra | Vì sao vẫn hữu ích trong test? |
| --- | --- |
| Resource leak | Test chạy lặp lại trong CI, có thể làm cạn file descriptor hoặc socket. |
| Hardcoded secret thật | Secret trong test có thể bị commit hoặc xuất log. |
| Unsafe network/file operation | Test có thể chạy với quyền truy cập hệ thống build. |
| NPE ngoài đường cố ý | Test cũng có thể có bug và đưa kết quả sai. |
| Flaky concurrency / race khi test song song | Làm CI thiếu ổn định và che lỗi trong mã chính. |
| Ignored failure của assert hoặc helper | Test có thể **pass giả** dù behavior sai. |

Một chính sách tốt có thể **nới một số luật style hoặc convention** trong fixture nhiều dòng, nhưng vẫn duy trì những luật liên quan đến an toàn, tính tin cậy của test và tài nguyên của CI.

## 6. Không nhầm code cố ý lỗi với test code an toàn

Hai trường hợp dưới đây khác nhau:

### Trường hợp A — Test bắt đúng lỗi kỳ vọng

~~~java
@Test
void rejectsInvalidAccountId() {
    assertThrows(IllegalArgumentException.class,
        () -> accountService.load("INVALID-ID"));
}
~~~

Mục tiêu test là xác minh API từ chối input không hợp lệ. Việc đưa input xấu vào API có thể hoàn toàn phù hợp.

### Trường hợp B — Test tạo lỗi ngoài ý định

~~~java
@Test
void readsFixture() throws java.io.IOException {
    java.io.InputStream in =
        java.nio.file.Files.newInputStream(fixturePath);

    int first = in.read();
    org.junit.jupiter.api.Assertions.assertTrue(first >= -1);
    // Không đóng in trên đường bình thường và exception.
}
~~~

Đoạn mã này có thể rò resource dù là test. Cách sửa vẫn là `try-with-resources`:

~~~java
@Test
void readsFixtureSafely() throws java.io.IOException {
    try (java.io.InputStream in =
             java.nio.file.Files.newInputStream(fixturePath)) {
        int first = in.read();
        org.junit.jupiter.api.Assertions.assertTrue(first >= -1);
    }
}
~~~

`fixturePath` là biến minh họa được khai báo/cung cấp ở lớp test trong ứng dụng thật; hai fragment không phải lớp độc lập có thể biên dịch nếu thiếu context.

**Nguyên tắc:** Phân biệt **lỗi được chủ động kích hoạt để kiểm thử** với **lỗi trong chính phương tiện thực hiện test**. Tắt toàn bộ resource leak rule trong test có thể che trường hợp B, làm CI khó ổn định hơn.

## 7. Test fixtures, mocks và code mẫu âm tính

Trong phân tích tĩnh, một bộ test cho **chính analyzer** thường chứa mã có lỗi để xác minh detector. Ví dụ một fixture như:

~~~java
// Fixture dùng để kiểm thử rule, không phải code production.
static int expectedNullDereference(boolean enabled) {
    String text = enabled ? "ok" : null;
    return text.length();
}
~~~

Đây là đoạn **cố ý chứa đường NPE** nếu `enabled == false`, để kiểm thử xem analyzer có báo đúng hay không.

Nếu fixture được quét như mã ứng dụng thông thường, finding là **đúng** theo thuộc tính nullness, nhưng có thể **không cần sửa fixture** vì mục đích của nó là tồn tại lỗi. Có thể áp dụng chính sách:

- Đánh dấu fixture riêng theo module/source set.
- Không để warning của fixture làm fail gate của ứng dụng.
- Vẫn chạy kiểm tra **kỳ vọng của test analyzer** và so sánh finding với golden result.
- Giữ nguyên code gây lỗi nhằm kiểm tra khả năng phát hiện.

Đây là ví dụ một finding **đúng về mặt kỹ thuật** nhưng được phân loại **expected/intentional** trong workflow, không nên gọi nó là false positive.

### Đừng dùng suppression che luôn test của analyzer

Nếu test đang xác minh luật null dereference nhưng suppression hoặc exclusion khiến analyzer không quét fixture, test có thể “pass” vì không chạy kiểm tra nào. Vì vậy, khi test chính analyzer, cần xác nhận **rule thực sự chạy và phát ra finding mong đợi**.

## 8. Generated code: cần hỏi nguồn sinh và nơi chạy

Mã sinh có thể đến từ:

- Annotation processor và framework code generation.
- OpenAPI/GraphQL/Protobuf schemas.
- ORM metamodel hoặc data binding classes.
- Template cho DTO, service stub hoặc client.
- Tools tạo source từ schema, grammar hoặc cấu hình.
- Build-time transformations hoặc compiler plugins.

Thông thường, sửa trực tiếp file generated **không bền vững** vì file sẽ bị ghi đè khi build lại. Điều đó là lý do hợp lệ để **đổi điểm tiếp nhận/sửa finding**, chứ không tự động là lý do để **không phân tích runtime behavior**.

Ví dụ một stub sinh từ schema:

~~~java
// Generated client - minh họa, không phụ thuộc framework cụ thể.
final class GeneratedApiClient {
    String endpointFor(String resource) {
        return "/api/" + resource;
    }
}
~~~

Nếu `resource` có thể chứa segment do người dùng kiểm soát và được sử dụng để xây URL cho một network request, có thể phát sinh vấn đề encoding hoặc policy của đích. Không được tự khẳng định có SSRF hay path traversal chỉ từ đoạn ghép chuỗi này; cần biết contract và cách dùng thực tế. Nhưng việc file **được sinh** không làm luồng dữ liệu trở nên tự động đáng tin.

Nếu một rule báo trong `GeneratedApiClient`, đường sửa hợp lý có thể là:

1. Kiểm tra schema/template đầu vào.
2. Nâng version generator hoặc báo lỗi upstream.
3. Thêm validation/encoding tại API gọi generator hoặc wrapper thích hợp.
4. Thay đổi cấu hình sinh khi được công cụ hỗ trợ.
5. Chỉ chấp nhận ngoại lệ tạm thời nếu có bằng chứng và biện pháp kiểm soát khác.

## 9. Annotation `@Generated` không tự là vé miễn kiểm tra

Một số hệ sinh thái đánh dấu code được sinh bằng annotation mang ý nghĩa “generated”, bằng comment đầu file hoặc qua đường dẫn build. Tuy nhiên:

- Các annotation tên `Generated` có thể thuộc **package/chuẩn khác nhau**, retention và target khác nhau.
- Không phải mọi analyzer đều đọc hoặc dùng chúng để loại code.
- Một analyzer source có thể thấy metadata khác với analyzer bytecode.
- Source được sinh và đóng gói vào ứng dụng vẫn có thể chứa lỗ hổng thật.
- Comment như `// generated` không có ngữ nghĩa chuẩn khiến mọi tool tự bỏ qua.

**Không được mặc định đánh dấu generated là an toàn** hoặc mặc định mọi công cụ tự động exclude mọi tệp `@Generated`.

Nếu chính sách dự án có ngoại lệ generated code, phải nêu rõ nó áp dụng cho **những luật nào**, **đầu vào nào**, **công cụ nào**, **vì sao** và **bằng chứng kiểm tra thay thế**.

## 10. Khi nào tách cấu hình cho generated code là hợp lý?

Một số tình huống có căn cứ:

| Tình huống | Cách xử lý có thể hợp lý | Rủi ro nếu lạm dụng |
| --- | --- | --- |
| Generator tạo method rất dài theo khuôn mẫu | Loại hoặc nới rule độ dài/complexity trên output sinh, quản trị ở template | Nếu exclude cả bug/security rule sẽ mất coverage runtime |
| Generated DTO không có quyền sửa thủ công | Đánh dấu issue để sửa schema/generator | Suppress vĩnh viễn mà không xử lý nguyên nhân |
| Thư viện bên thứ ba có mã được sinh | Quét tại ranh giới ứng dụng và quản lý dependency/version; tăng cường SCA khi phù hợp | Tưởng thư viện không có lỗi chỉ vì không quét source |
| Generated source trùng bytecode được phân tích | Tránh đếm trùng finding hoặc điều chỉnh nơi báo | Nhầm “tránh trùng” với không phân tích |
| Processor sinh code bị lỗi ở version cụ thể | Ghi ngoại lệ hẹp, owner, issue upstream và hạn xem lại | Tạo khoản nợ rủi ro không bao giờ hết hạn |
| Generated code chỉ dùng cho test | Áp chính sách test theo rủi ro thật | Bỏ qua khả năng test chạy với secret/quyền CI |

**Một quy tắc bảo mật áp dụng cho bytecode production không nên bị tắt chỉ vì class tương ứng được sinh.** Nếu generated class chạy ở production, rủi ro runtime cần được đánh giá cùng lớp mã chính.

## 11. Source code và bytecode có thể có phạm vi khác nhau

Đây là điểm quan trọng khi áp chính sách theo đường dẫn.

Giả sử:

~~~text
build/generated/sources/.../GeneratedApiClient.java
build/classes/java/main/.../GeneratedApiClient.class
~~~

Một analyzer source được cấu hình exclude `build/generated/**` có thể **không đọc `GeneratedApiClient.java`**. Nhưng analyzer bytecode chạy trên `build/classes/java/main` có thể vẫn thấy `GeneratedApiClient.class` vì class được biên dịch vào `main`.

Ngược lại, một analyzer chỉ quét `src/main/java` và không thấy source generated nhưng cũng không quét bytecode có thể bỏ sót toàn bộ logic sinh.

Do đó cần kiểm tra cả:

- **Input thực tế:** `.java`, `.class`, JAR hay AST/IR khác?
- **Cấu hình source set:** generated sources có được biên dịch vào main/test không?
- **Classpath và build profile:** artifact đang kiểm tra có đúng phiên bản deploy không?
- **Rule execution scope:** exclude path chỉ tác động source scan hay cả bytecode scan?
- **Reporting mapping:** finding bytecode có được ánh xạ về source generated không?

Không nên suy ra *rule đã chạy trên runtime* chỉ từ việc một bộ source check hoàn thành thành công.

## 12. Mô hình chính sách theo nhiều lớp

Thay vì ba cấu hình hoàn toàn độc lập và trùng lặp, một cách thiết kế bền vững là:

1. **Baseline chung:** các phép kiểm tra nền tảng cho những loại mã được hỗ trợ.
2. **Production profile:** thêm hoặc tăng cường rule có rủi ro runtime/bảo mật.
3. **Test profile:** giữ rule an toàn và độ tin cậy; điều chỉnh những rule không phù hợp với test fixtures.
4. **Generated profile:** nới rule khó sửa trực tiếp, ưu tiên nguồn generator và vẫn duy trì bảo vệ runtime.
5. **Exceptions:** ngoại lệ cụ thể trên rule và phạm vi hẹp, không làm biến dạng baseline.

~~~mermaid
flowchart TD
    B["Baseline: bug/security cơ bản"] --> P["Main profile"]
    B --> T["Test profile"]
    B --> G["Generated profile"]
    P --> PP["Mở rộng taint / API contract / quality gate"]
    T --> TT["Nới style theo mục đích; giữ an toàn CI"]
    G --> GG["Nới rule hình thức; giám sát runtime và generator"]
    X["Exceptions hẹp + owner + expiry"] -.-> P
    X -.-> T
    X -.-> G
~~~

Với dự án nhỏ, có thể **không cần tạo ba profile**. Nếu chỉ có ít test và generated source, giữ một bộ rule chung với vài ngoại lệ hẹp có thể đơn giản và an toàn hơn. Tách cấu hình chỉ khi có **lý do đủ rõ và lợi ích có thể đo**.

## 13. Pseudoconfig: diễn tả ý định, không giả làm cú pháp của công cụ

Ví dụ sau là **YAML giả lập cho bài học**, không phải cấu hình hợp lệ mặc định của Checkstyle, SpotBugs, PMD, Error Prone, SonarQube, Gradle hay Maven:

~~~yaml
# PSEUDOCONFIG - dùng minh họa quyết định chính sách.
analysisPolicy:
  baseline:
    enabled:
      - null-dereference
      - resource-leak
      - unsafe-sql-flow

  scopes:
    main:
      include: ["src/main/java/**"]
      additionalRules: ["public-api-contract"]
      gate: "block-on-confirmed-high-risk-findings"

    test:
      include: ["src/test/java/**"]
      additionalRules: ["test-assertion-reliability"]
      ruleOverrides:
        method-length: "relaxed-for-fixtures"
      gate: "report-reliability-and-security"

    generated:
      include: ["build/generated/sources/**"]
      ruleOverrides:
        generated-boilerplate-style: "not-applicable"
      securityCoverage: "preserve-if-in-production"
      remediationOwner: "generator-or-template"

  exceptions:
    - id: "EXAMPLE-123"
      scope: "src/test/java/example/InvalidInputFixture.java"
      rule: "example-specific-contract-rule"
      reason: "The test intentionally passes invalid input."
      reviewBy: "YYYY-MM-DD"
~~~

Nội dung trên chỉ minh họa **chính sách dạng dữ liệu**, không nên sao chép và mong analyzer hiểu các khóa như `analysisPolicy`, `gate` hay `securityCoverage`. Trong thực tế cần tra cú pháp, rule ID, precedence và khả năng hỗ trợ của đúng công cụ/phiên bản.

### Đọc policy này cho đúng

- `baseline` duy trì các phép kiểm tra cốt lõi.
- `main` tăng yêu cầu ở API/chất lượng runtime.
- `test` có ngoại lệ có mục tiêu cho những fixture nhiều dòng, không tắt toàn bộ an toàn.
- `generated` điều chỉnh những rule hình thức nhưng không mặc định loại bytecode runtime.
- `exceptions` yêu cầu lý do, phạm vi và hạn xem lại.

Ví dụ `reviewBy: "YYYY-MM-DD"` là placeholder chính sách, không phải một ngày có thật hay cấu hình task tự động.

## 14. Thứ tự ưu tiên (precedence) của cấu hình cần được định nghĩa

Một file có thể thỏa nhiều tiêu chí:

~~~text
Module: core
Source set: test
Path: build/generated/test-fixtures/
Rule: resource-leak
Global profile: enabled
Test override: enabled
Generated override: unknown
Exception: one specific fixture
~~~

Nếu không biết **rule nào thắng**, kết quả có thể khác giữa IDE và CI. Tùy công cụ, cấu hình có thể kết hợp theo thứ tự:

- Toàn cục → project → module → source set.
- Include/exclude path.
- Rule profile và rule-specific overrides.
- Suppression trong source hoặc từ file ngoài.
- Bộ lọc hiển thị và quality gate.

Không có một thứ tự precedence chung cho mọi sản phẩm. Khi triển khai cần **viết ra precedence mong muốn** rồi thử bằng một finding xác định để kiểm tra công cụ thực sự xử lý như vậy.

### Quy tắc tự đặt có thể kiểm toán

Một cách diễn đạt chính sách ở cấp tổ chức:

> Mã nằm trong production artifact luôn giữ các kiểm tra security/correctness tối thiểu, bất kể được viết tay hay sinh ra. Ngoại lệ có căn cứ phải chỉ rõ rule, phạm vi, người chịu trách nhiệm và thời điểm xem lại. Những ngoại lệ trên test không được vô tình áp dụng sang main.

Đây là **mẫu quyết định quản trị**, không phải hành vi built-in của mọi analyzer.

## 15. Tránh chồng chéo cấu hình khiến mất coverage

Giả sử `GeneratedClient.java` được sinh vào `build/generated/sources` rồi biên dịch vào `main`. Nếu nhóm quyết định “bỏ toàn bộ generated để giảm warning”, cần trả lời:

1. Mã có được đóng gói vào JAR production không?
2. Bộ quét bytecode còn bao phủ class đã biên dịch không?
3. Những rule nào bị loại — style hay cả security?
4. Có rule phát hiện ở nơi gọi wrapper không, hay cần đi vào thân code generated?
5. Nếu có lỗi ở generator, việc nâng generator có nằm trong quy trình dependency review không?
6. Có test xác nhận các đường runtime quan trọng vẫn được phát hiện sau override không?

Nếu không trả lời được, một quyết định tưởng giúp giảm false positive có thể làm tăng **false negative**.

### Không nên coi “0 findings trong generated” là mục tiêu

Generated code có thể tạo rất nhiều warning style không hữu ích để sửa thủ công. Giảm **nhiễu style** là hợp lý. Nhưng không có finding bảo mật sau khi exclude toàn bộ generated source là một **khoảng trống kiểm tra**, không phải bằng chứng generator tạo mã an toàn.

## 16. Những loại rule nên cân nhắc tách hoặc giữ

Bảng dưới đây chỉ là **gợi ý đặt câu hỏi**, không phải luật chung cho mọi dự án:

| Nhóm rule | Mã chính | Mã test | Mã sinh |
| --- | --- | --- | --- |
| Null dereference | Thường rất hữu ích | Giữ cho lỗi ngoài ý định; miễn fixture âm tính cụ thể | Giữ nếu thực thi runtime; model annotation/generator |
| Resource leak | Giữ, xét ownership | Giữ: CI cũng dùng file/socket | Giữ trên runtime; điều chỉnh remediation |
| Injection/taint | Ưu tiên theo trust boundary | Giữ khi test thao tác dữ liệu/secret thật | Giữ nếu code sinh nằm trên luồng thực tế |
| API contract | Giữ cho public/internal APIs | Cho phép test cố ý vi phạm contract qua ngoại lệ hẹp | Rà generator và contract ở interface |
| Naming/format | Theo convention | Có thể nới với fixture | Thường nới nếu generator quyết định |
| Method length/complexity | Xem khả năng duy trì | Có thể thay đổi ngưỡng cho fixture | Có thể bỏ rule hình thức và sửa template |
| Hardcoded credentials | Giữ | Giữ phát hiện secret thật; có whitelist cho sentinel giả | Giữ nếu generator có thể chèn secret |
| Test-specific reliability | Không nhất thiết áp toàn main | Rất hữu ích | Chỉ phù hợp nếu generated tests có contract tương ứng |

**Không mặc định whitelist toàn bộ chuỗi giống secret trong test.** Nếu test lỡ chứa credential thật, việc tắt secret scanning trên `src/test/java` có thể làm lộ dữ liệu nghiêm trọng.

## 17. Ví dụ đối chiếu: hardcoded secret giả và secret thật

Test thường dùng chuỗi giả:

~~~java
@Test
void formatsTokenLabel() {
    String fakeToken = "TEST_TOKEN_NOT_A_REAL_SECRET";
    String label = formatter.label(fakeToken);
    org.junit.jupiter.api.Assertions.assertTrue(label.contains("TEST"));
}
~~~

Một secret detector dựa trên pattern có thể đánh dấu chuỗi trông giống token. Nếu nhóm đã xác minh đó là **sentinel giả**, ngoại lệ hẹp hoặc test-specific pattern phù hợp có thể giúp giảm nhiễu.

Nhưng nếu test chứa:

~~~java
String token = System.getenv("CI_SERVICE_TOKEN");
logger.info("token={}", token);
~~~

Điều đáng lo là **secret thật** được lấy từ môi trường rồi ghi log. Không nên loại cảnh báo chỉ vì đoạn mã nằm trong test; log CI có thể được lưu và chia sẻ rộng hơn mong đợi.

Ví dụ trên cố ý minh họa **đường rủi ro**, không cung cấp một token thực. Một rule bảo mật có thể cần model `System.getenv` là nguồn nhạy cảm trong ngữ cảnh project.

### Cần phân biệt chính sách và bằng chứng

- **Token giả được xác minh** → có thể ngoại lệ cụ thể, lưu lý do.
- **Token thật có thể đi vào log** → phải sửa, ví dụ chỉ log trạng thái không nhạy cảm.
- **Tool không phân biệt được hai loại** → cải thiện model/test data và quy trình triage, không tắt toàn bộ rule.

## 18. Source-level suppression: phạm vi càng hẹp càng tốt

Java có `@SuppressWarnings`, nhưng những loại warning được công cụ hiểu khác nhau. Ví dụ dưới đây dùng một cảnh báo `unchecked` quen thuộc:

~~~java
@SuppressWarnings("unchecked")
static <T> T castFromLegacyApi(Object value) {
    return (T) value;
}
~~~

Trong một ngữ cảnh legacy có contract type được kiểm tra ở biên, nhóm có thể lựa chọn suppression cục bộ với bình luận giải thích điều kiện an toàn. Tuy nhiên **đoạn cast vẫn có thể gây `ClassCastException` ở điểm sử dụng** nếu điều kiện không được thỏa.

Không nên viết:

~~~java
@SuppressWarnings("all")
class EverythingIgnored {
    // Nguy cơ che nhiều nhóm cảnh báo nếu tool hỗ trợ giá trị này.
}
~~~

`"all"` không phải bảo đảm chung của mọi Java analyzer, và ví dụ trên **không khẳng định javac hoặc tool bất kỳ đều chấp nhận khóa này**. Nó chỉ minh họa sự nguy hiểm của một suppression quá rộng khi công cụ có cơ chế tương ứng.

### Năm câu hỏi trước suppression

1. Rule có đúng với thuộc tính đang kiểm tra không?
2. Finding có thực sự là false positive hay là **lỗi cố ý trong test**?
3. Có thể sửa code/contract/model thay vì che kết quả không?
4. Có thể giới hạn suppression ở **một method, một rule hoặc một file cụ thể** không?
5. Có ghi người sở hữu, lý do và cơ chế xem lại không?

Một số công cụ hỗ trợ suppress ở dòng, method hoặc path; công cụ khác dùng external filter. Cần dùng cơ chế thực được tài liệu hóa, không tự đoán rule key.

## 19. Ngoại lệ theo path: tiện nhưng dễ vượt phạm vi

Giả sử có quy tắc khái niệm:

~~~text
exclude: **/test/**
~~~

Nếu áp dụng vào mọi checker, nó có thể vô tình loại:

- Unit tests.
- Integration tests chạy với cơ sở dữ liệu thật.
- Test utility được reuse trong application artifact.
- Generated test clients gọi API bên ngoài.
- Những file source nằm trong thư mục có tên chứa `test` nhưng được đóng gói vào production.

Cũng cần tránh **glob quá rộng** như `**/generated/**` nếu nó loại cả mã chính được sinh để chạy production.

Tốt hơn là:

- Dựa trên **source set/module và artifact thực tế**, không chỉ đường dẫn.
- Nêu rõ **tool/rule** nào dùng include/exclude đó.
- Kiểm tra **số tệp/class bị loại** sau mỗi lần đổi glob.
- Có bài test cấu hình bảo đảm một file main thật không bị rule test override che mất.

**Glob là công cụ xác định scope, không phải bằng chứng về độ tin cậy của code.**

## 20. Cùng một rule, khác policy chặn build

Có thể nhóm muốn **ghi nhận** tất cả finding resource leak trong test nhưng chỉ **chặn PR** nếu finding xác minh được gây lỗi nghiêm trọng trong main. Điều này khác với việc tắt rule trên test.

Ví dụ policy tư duy:

~~~text
Main source:
    Run: nullness, resource, taint, important API checks
    Gate: block selected severe new findings

Test source:
    Run: nullness, resource, selected security, test-reliability
    Gate: report; block selected test reliability/security regressions

Generated source:
    Run: meaningful runtime/security checks where applicable
    Gate: route to generator owner; handle duplicate/style findings separately
~~~

Đây là **chính sách minh họa**, không phải cấu hình có thể paste vào CI. Severity và gate của dự án phải phù hợp rủi ro và độ tin cậy của rule.

### Tách báo cáo khỏi quality gate

Một số hệ thống phân biệt:

- Finding được **phát hiện**.
- Finding được **hiển thị**.
- Finding được **tính vào baseline**.
- Finding **vi phạm điều kiện gate**.

Một rule chạy nhưng không chặn build vẫn có thể tạo finding hữu ích để sửa sau. Ngược lại, nếu tắt rule để build xanh, đội ngũ đã làm giảm **độ bao phủ**, không chỉ thay đổi ưu tiên xử lý.

## 21. Quản lý ngoại lệ như một quyết định có thời hạn

Một ngoại lệ tốt cần để người khác hiểu **vì sao tồn tại và khi nào được bỏ**. Có thể lưu một bản ghi quản trị như sau:

~~~text
Exception ID: QA-STATIC-027
Tool / rule: <exact analyzer and rule ID>
Scope: src/test/java/com/example/InvalidInputFixture.java
Reason: Test fixture intentionally violates contract to verify handling
Evidence: Test name + expected exception + reviewed code path
Owner: Test infrastructure team
Approved by: Code owner / security reviewer as required
Created: <date>
Review by: <date>
Removal condition: Fixture replaced or rule gains fixture-awareness
Alternative coverage: Expected diagnostic checked in analyzer tests
~~~

Các giá trị angle-bracket ở đây là **placeholder**, không phải dữ liệu thật hoặc thông tin bổ sung của module.

### Các thông tin không nên thiếu

| Trường | Lý do |
| --- | --- |
| **Rule ID chính xác** | Tránh suppression nhầm loại warning. |
| **Scope hẹp** | Không ảnh hưởng code không liên quan. |
| **Reason + evidence** | Chứng minh ngoại lệ có căn cứ, không phải dập warning. |
| **Owner** | Có người chịu trách nhiệm rà soát. |
| **Review date/condition** | Tránh miễn trừ tồn tại vô thời hạn. |
| **Compensating control** | Nêu kiểm tra khác nếu có, không tuyên bố đã hết rủi ro. |
| **Tool/version** | Giúp đánh giá lại khi rule hoặc model thay đổi. |

Ngoại lệ được phê duyệt **không tự khiến chương trình an toàn**. Nó có thể chỉ thể hiện việc nhóm chấp nhận rủi ro hoặc tạm thời thay đổi cách báo cáo.

## 22. Kiểm tra “lỗi cố ý” bằng triage thay vì gắn false positive

Giả sử test cho bộ xử lý HTTP cố ý tạo input không hợp lệ để thử exception. Analyzer báo một đường có NPE thật trong fixture dùng để kiểm thử rule.

Cần phân biệt ba kết luận:

| Kết luận | Khi nào đúng? |
| --- | --- |
| **True positive, expected by test** | Đường lỗi thực sự tồn tại và được cố ý tạo để test detector. |
| **False positive** | Tool báo đường lỗi nhưng ngữ nghĩa/điều kiện thực không cho đường đó xảy ra. |
| **True positive, bug in test** | Lỗi thực sự tồn tại nhưng không phải hành vi test muốn kiểm tra. |

Không nên gắn “false positive” cho một finding đúng chỉ vì “nằm trong `src/test`”. Điều đó làm sai thống kê precision, gây khó khăn khi cải thiện rule.

Với fixture cố ý, một **expected diagnostic** hoặc nhóm trạng thái quản trị riêng (nếu nền tảng hỗ trợ) chính xác hơn so với bảo rằng analyzer đã phát hiện sai.

## 23. Chọn giải pháp từ nguyên nhân thay vì tắt rule

Một finding sinh ra từ generated code thường có ba kiểu nguyên nhân:

1. **Hành vi thật nguy hiểm**, ví dụ dữ liệu không tin cậy được ghép vào SQL trong code được sinh.
2. **Rule không phù hợp với code sinh**, ví dụ phương thức accessor có tên/độ dài do generator áp đặt.
3. **Analyzer thiếu model**, ví dụ không biết generated wrapper luôn kiểm tra null hoặc chuyển ownership đúng.

Hướng xử lý:

| Nguyên nhân | Ưu tiên |
| --- | --- |
| Hành vi nguy hiểm | Sửa generator/template/schema hoặc wrapper ở ranh giới phù hợp; giữ coverage. |
| Rule style không phù hợp | Override hẹp cho nhóm generated có căn cứ; cân nhắc sửa config generator. |
| Model thiếu hoặc false positive | Bổ sung annotation/summary/model hoặc ngoại lệ hẹp có bằng chứng. |
| Phát hiện trùng khi quét source và bytecode | Dedupe/reporting phù hợp; không bỏ hoàn toàn kiểm tra runtime. |
| Không thể sửa generator ngay | Ghi issue upstream, owner, hạn xem lại và kiểm soát thay thế. |

**Không nên sửa trực tiếp generated file rồi coi issue đã giải quyết**: lần generate tiếp theo có thể tạo lại lỗi. Ngoại lệ cũng không nên là cách che mãi một lỗ hổng có thể được sửa ở đầu vào generator.

## 24. Giải pháp cấu hình cần được kiểm chứng bằng mẫu

Để biết một override đã **giảm nhiễu mà không mất lỗi thật**, cần một tập kiểm tra đại diện:

~~~text
Case A: Main code có NPE thực       -> phải phát finding
Case B: Test fixture cố ý NPE       -> expected diagnostic hoặc ngoại lệ được giải thích
Case C: Test code rò resource thật  -> vẫn phải phát finding theo policy
Case D: Generated runtime có SQL injection -> phải có đường kiểm tra bảo mật phù hợp
Case E: Generated getter vi phạm naming style -> có thể được miễn hẹp
Case F: Main code ghép SQL từ request -> không bị filter theo test/generated
~~~

Đây là **kỳ vọng chính sách**, cần chuyển thành kiểm thử phù hợp công cụ thật. Không phải mọi analyzer có thể phát hiện cùng một dạng lỗi; điều kiện đầu tiên là nó có rule hỗ trợ và model đủ để theo đường lỗi.

### So sánh trước/sau

| Số liệu | Trước override | Sau override | Cần xác minh |
| --- | --- | --- | --- |
| Files/classes included | N | N hoặc thay đổi có chủ đích | Không vô tình mất main runtime |
| Enabled security rules | S | S | Rule quan trọng còn bật |
| Test fixture style findings | Nhiều | Ít hơn | Nhiễu thực sự giảm |
| Confirmed bug detections | B | Không giảm ngoài scope chấp thuận | Không mất lỗi thật |
| Suppressed findings | X | Y | Tăng có lý do/owner |
| Analysis time | T1 | T2 | Chi phí có tương xứng lợi ích? |

Các biến `N, S, B, X, Y, T1, T2` là ký hiệu, không phải số đo thực tế.

Một phép thử **chỉ đếm warning** không đủ: warning giảm có thể do lọc đúng nhiễu, nhưng cũng có thể do tắt rule hoặc loại code khỏi scope.

## 25. Xây quy trình CI phân tầng

Đối với nhiều dự án, cách tổ chức thực tế có thể gồm:

### Tầng 1 — Phản hồi nhanh trong IDE

- Chạy những rule nhẹ và hữu ích trong code đang chỉnh sửa.
- Có nhận diện source set để không áp một số quy tắc style production lên fixture test.
- Hiển thị lý do suppression hoặc ngoại lệ tại vị trí cụ thể.
- Cho phép mở tài liệu rule và trace khi có finding nghiêm trọng.

### Tầng 2 — Build / pull request

- Phân tích mã chính với các bug/security rule trọng yếu.
- Phân tích mã test với nhóm rule về reliability, tài nguyên và secret phù hợp.
- Áp override có căn cứ cho generated code, nhưng giữ việc kiểm tra artifact runtime theo chiến lược của dự án.
- So finding với baseline để tập trung vào lỗi mới mà không quên nợ tồn tại.

### Tầng 3 — Quét chuyên sâu / định kỳ

- Chạy phân tích liên phương thức sâu hơn cho luồng source → sink và callback.
- Bao phủ generated bytecode được triển khai, dependency quan trọng và những phần không nằm trong quét nhanh.
- Kiểm tra ngoại lệ sắp đến hạn xem lại.
- Phân tích những cảnh báo bị suppress hoặc chưa giải quyết.

~~~mermaid
flowchart TD
    D["IDE: feedback nhanh"] --> P["PR: checks có gate"]
    P --> C["CI chuyên sâu/định kỳ"]
    C --> A["Triage + cải thiện rule/model"]
    A --> D
    A --> E["Rà soát ngoại lệ"]
    E --> P
~~~

**Không phải lúc nào cũng cần ba tầng.** Một dự án nhỏ có thể dùng một pipeline duy nhất. Điểm quan trọng là *biết tầng nào bao phủ loại rủi ro nào* và ghi rõ giới hạn.

## 26. Khi IDE, build và CI không đồng ý

Giả sử IDE không báo một NPE trong test, nhưng CI có finding. Có thể do:

- IDE không bật cùng bộ rule.
- IDE chỉ phân tích file/method đang mở.
- CI có thêm classpath hoặc summary thư viện.
- CI quét bytecode, IDE quét source.
- IDE/CI dùng phiên bản JDK hoặc analyzer khác.
- Quy tắc test-specific được áp không đồng nhất.
- Một bên áp suppression hoặc baseline còn bên kia không.
- Một bên hết budget/timeout nên không phát finding.

Không nên tự kết luận CI “khắt khe hơn” hoặc IDE “sai”. Hãy so:

~~~text
Analyzer + version
JDK + build profile
Source sets / modules / artifact
Enabled rules + parameters
Include/exclude patterns
Rule severity mapping
Suppression and baseline
Call graph / library models / analysis budget
Raw findings and visible findings
~~~

Nếu khác biệt bắt nguồn từ **cấu hình scope**, nên giải quyết bằng việc đồng bộ chính sách hoặc ghi rõ sự khác nhau có chủ đích. Nếu khác do **độ nhạy phân tích**, cần xem mục tiêu và chi phí; không nhất thiết ép IDE chạy toàn bộ phép quét sâu của CI.

## 27. Quality gate theo rủi ro, không theo cảm tính

Một chính sách gate có thể trả lời:

- Có lỗi security mới thuộc nhóm chặn PR không?
- Có bug correctness đã xác minh trên đường production không?
- Test có chứa secret hoặc leak ảnh hưởng CI không?
- Generated code runtime có một finding mới quan trọng không?
- Finding có nằm trong baseline/ngoại lệ hợp lệ và còn hiệu lực không?
- Lần chạy có hoàn tất đủ scope/rules hay bị timeout?

Ví dụ minh họa kết quả:

~~~text
Profile: Main security
Raw findings: 5
Filtered as existing baseline: 2
Accepted exception (valid): 1
New actionable findings: 2
Gate: FAIL by policy (two new critical issues)

Profile: Test reliability
Raw findings: 3
Intentional test-fixture findings: 1
New actionable findings: 2
Gate: REVIEW (according to project policy)
~~~

Không được coi nhãn `critical`, `FAIL` hay `REVIEW` trong ví dụ là cú pháp/thang severity chuẩn của mọi công cụ. Đây là quy trình ra quyết định, cần được hiện thực hóa theo sản phẩm thực tế.

Nếu một bước phân tích bị timeout nghiêm trọng, chính sách có thể yêu cầu **mark incomplete/fail closed** đối với một số khu vực rủi ro cao. Nhưng phải cân bằng tính ổn định của pipeline; không thể mặc định mọi timeout đều có cùng mức tác động.

## 28. Tránh phát sinh false negative do ngoại lệ quá rộng

Một ngoại lệ có thể là nguyên nhân trực tiếp khiến lỗi thật biến mất.

Ví dụ chính sách nguy hiểm:

~~~text
Disable all security rules for:
    src/test/**
    build/generated/**
~~~

Những vấn đề có thể bị che:

- Test ghi credential thật vào log CI.
- Generated API client chứa thao tác không an toàn trong production.
- Generated SQL fragment được gọi từ main.
- Test harness khởi động service với cấu hình mở hoặc endpoint chưa được bảo vệ.
- Mã test được tái sử dụng như tiện ích production.

Cách thay thế:

~~~text
Test:
    Relax naming/boilerplate rules for selected fixtures
    Keep secret/resource/relevant security checks
    Suppress expected warning narrowly with evidence

Generated:
    Relax style findings that cannot be fixed in output
    Route remediation to schema/template/generator
    Keep runtime/security coverage via source or bytecode
~~~

Đây là **logic chính sách**, không phải cú pháp cấu hình. Nó giúp giữ nhận thức rõ ràng giữa “giảm nhiễu cảnh báo” và “không còn kiểm tra rủi ro”.

## 29. Quy trình quyết định có nên tách cấu hình hay không

~~~mermaid
flowchart TD
    A["Finding trong main/test/generated"] --> B{"Có rủi ro runtime/security thật?"}
    B -->|Có| C["Giữ rule; xác minh đường lỗi và sửa"]
    B -->|Không hoặc chưa rõ| D{"Rule không phù hợp vai trò mã?"}
    D -->|Không| E["Giữ baseline và triage"]
    D -->|Có| F{"Có thể sửa code/template/model?"}
    F -->|Có| G["Ưu tiên sửa nguyên nhân"]
    F -->|Chưa thể| H["Override hẹp: rule + scope"]
    H --> I["Lý do + owner + expiry"]
    I --> J["Test coverage trước/sau"]
    C --> J
    E --> J
    G --> J
    J --> K["Áp trong IDE/build/CI theo policy"]
~~~

Sơ đồ chỉ là **khung ra quyết định**. Không phải mỗi finding đều cần tạo exception hay chạy lại mọi analyzer. Điều cần tránh là tắt rule một cách máy móc khi chưa biết lỗi ở source, generator, model hay bộ lọc.

### Các bước thao tác

1. Xác định file thuộc nhóm mã nào **và** có được triển khai production không.
2. Xác định rule ID, message, location, trace và bản chất lỗi.
3. Phân loại finding thành bug thật, false positive, expected test diagnostic hoặc vấn đề cần điều tra.
4. Tìm nguồn có thể sửa bền vững: code viết tay, template, schema, generator hoặc library model.
5. Nếu ngoại lệ cần thiết, chọn **scope nhỏ nhất** và **rule cụ thể nhất**.
6. Ghi owner, reason, bằng chứng và điều kiện hết hiệu lực.
7. Kiểm tra coverage bằng mẫu lỗi, raw report và thống kê phân tích.
8. Đồng bộ quyết định giữa IDE, build và CI hoặc ghi rõ khác biệt có chủ đích.

## 30. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Test code không chạy ở production nên không cần static analysis.” | Test chạy trong CI và có thể dùng tài nguyên/secret thật. |
| “Generated code không do người viết nên không thể có bug.” | Code sinh vẫn có hành vi và có thể nằm trong production artifact. |
| “Nếu tắt rule thì warning biến mất, vậy lỗi đã hết.” | Rule không chạy hoặc finding bị ẩn; code có thể không thay đổi. |
| “Một NPE cố ý trong fixture là false positive.” | Nếu lỗi thực tồn tại, đó có thể là true positive được kỳ vọng. |
| “`@Generated` làm mọi checker tự bỏ qua code.” | Phụ thuộc công cụ, annotation/retention và cấu hình. |
| “Generated code chỉ nên sửa trực tiếp file output.” | Output thường bị sinh lại; cần sửa template/schema/generator hoặc ranh giới API. |
| “Tất cả severity của mã test đều phải thấp hơn main.” | Secret leak hoặc thao tác nguy hiểm trong CI có thể nghiêm trọng. |
| “Dùng path exclude là đủ để phân biệt mọi loại code.” | Module, source set, bytecode và artifact runtime có thể khác đường dẫn. |
| “Tách ba profile sẽ luôn tốt hơn một profile.” | Chỉ tách khi có lý do và khả năng kiểm chứng; cấu hình phức tạp dễ lệch. |
| “Không có finding mới trong PR nghĩa repo sạch.” | Baseline, scope và rule set có thể ẩn issue cũ. |
| “Severity cao luôn là bằng chứng lỗi chắc chắn.” | Severity khác confidence và mức ưu tiên xử lý. |
| “Sau override, số warning giảm là cải thiện chất lượng.” | Có thể do false negative từ việc tắt rule hoặc exclude code. |
| “Ngoại lệ có thể tồn tại vĩnh viễn nếu code generated.” | Cần owner, lý do và cơ chế xem lại theo thay đổi generator/tool. |

## 31. Bài tập tự kiểm tra kèm đáp án

### Bài 1. Test fixture cố ý ném exception

Một test truyền `null` để xác minh API ném `IllegalArgumentException`. Analyzer báo vi phạm contract ở call site.

**Hỏi:** Có nên tắt toàn bộ nullness rules trên test source set?

**Đáp án:** Không. Cần phân loại đây là test có chủ đích, kiểm tra rule và hợp đồng cụ thể rồi dùng ngoại lệ/expected diagnostic hẹp nếu cần. Tắt toàn bộ có thể che NPE ngoài ý định trong test.

### Bài 2. Test rò tài nguyên

~~~java
@Test
void readsFile() throws java.io.IOException {
    var input = java.nio.file.Files.newInputStream(path);
    input.read();
}
~~~

**Hỏi:** Vì sao vẫn cần rule resource leak?

**Đáp án:** Test cũng chạy trong CI, có thể mở nhiều file và không đóng. Resource leak là lỗi thật của test infrastructure; dùng `try-with-resources` thay vì tắt rule.

### Bài 3. Generated code dùng ở production

Một generated client chứa câu lệnh xử lý dữ liệu không tin cậy rồi được biên dịch vào JAR production.

**Hỏi:** Có nên loại mọi security finding vì file generated?

**Đáp án:** Không. Cần giữ kiểm tra rủi ro runtime. Cách sửa có thể ở generator, template, schema hoặc wrapper phù hợp, không nhất thiết ở file generated.

### Bài 4. Finding về tên getter trong generated DTO

Một generator sinh tên getter không theo convention của dự án; sửa output thủ công bị ghi đè khi build.

**Đáp án:** Có thể điều chỉnh rule naming/style cho nhóm generated được xác định chính xác hoặc sửa cấu hình generator, nhưng không vì thế tắt cả nullness/taint cho class ấy.

### Bài 5. Source và bytecode

`GeneratedApiClient.java` nằm dưới `build/generated`; `GeneratedApiClient.class` nằm trong `build/classes/java/main`.

**Hỏi:** Nếu một source scanner exclude `build/generated/**`, bytecode scanner có chắc cũng bỏ class không?

**Đáp án:** Không. Hai scanner có scope và cơ chế include/exclude riêng. Phải kiểm tra đầu vào thực của từng công cụ và artifact được triển khai.

### Bài 6. Secret trong test

Một unit test đọc `CI_SERVICE_TOKEN` rồi ghi vào log.

**Hỏi:** Đây có phải cảnh báo ít nghiêm trọng chỉ vì là test?

**Đáp án:** Không. Log CI có thể lưu và chia sẻ secret thật. Nên giữ rule thích hợp và sửa đường ghi dữ liệu nhạy cảm.

### Bài 7. Severity và rule enablement

Main và test đều chạy rule resource leak, nhưng CI gate chỉ fail trên finding nghiêm trọng ở main.

**Hỏi:** Rule có bị tắt ở test không?

**Đáp án:** Chưa chắc. Rule vẫn có thể chạy và báo ở test; chỉ chính sách gate khác. Phải tách tầng phát hiện, hiển thị và quyết định fail build.

### Bài 8. Nhiều profile trùng lặp

Main/test/generated được cấu hình bằng ba file độc lập, mỗi file copy cùng rule list. Sau nâng version, chỉ main bật luật mới.

**Hỏi:** Vấn đề thiết kế là gì?

**Đáp án:** Cấu hình bị **drift** do trùng lặp. Có thể dùng baseline chung và overrides hẹp, cùng kiểm tra profile coverage trong CI.

### Bài 9. `@Generated` có tự loại finding không?

**Đáp án:** Không thể khẳng định. Phải xem annotation thuộc package nào, analyzer có hỗ trợ không, retention và policy hiện tại. Metadata không tự sửa runtime.

### Bài 10. Override quá rộng

Nhóm exclude toàn bộ `src/test/**` khỏi tất cả rule vì một fixture có warning cố ý.

**Đáp án:** Phạm vi quá rộng. Cần ngoại lệ đúng rule và file/đoạn fixture, giữ các cảnh báo khác có ý nghĩa trong test.

### Bài 11. True positive được kỳ vọng

Một fixture cố ý tạo đường NPE để test chính analyzer. Analyzer báo NPE đúng.

**Hỏi:** Gắn nhãn false positive có chính xác không?

**Đáp án:** Không. Đây là **true positive expected by test**. Nên quản lý dưới dạng expected diagnostic/fixture-specific handling, không làm sai thống kê precision.

### Bài 12. Finding biến mất sau override

Sau khi chỉnh glob, số warning giảm 30%, nhưng số file được quét cũng giảm mạnh.

**Hỏi:** Có thể kết luận chất lượng code cải thiện không?

**Đáp án:** Không. Cần đối chiếu coverage, các findings thật và rule bị tác động. Có thể nhóm vừa làm tăng false negative.

### Bài 13. Owner và hạn ngoại lệ

Một suppression không có người chịu trách nhiệm và không có điều kiện xem lại tồn tại qua nhiều năm.

**Hỏi:** Nguy cơ là gì?

**Đáp án:** Lỗi hoặc rủi ro có thể bị che vô thời hạn; rule/tool đã cải thiện cũng không được tận dụng. Cần ghi owner, lý do, bằng chứng và hạn/điều kiện xem lại.

### Bài 14. Code sinh ra từ schema sai

Generator lặp lại một lỗi mỗi lần chạy. Sửa trực tiếp generated Java giúp CI xanh ở build hiện tại.

**Đáp án:** Sửa file output có thể bị mất ở lần generate sau. Cần điều chỉnh template/schema/config generator hoặc giải quyết upstream, rồi tái tạo và kiểm tra.

### Bài 15. Generated test utilities

Một utility được tạo dưới source set test nhưng được đóng gói nhầm vào production artifact.

**Hỏi:** Nên áp chính sách test hay main?

**Đáp án:** Cần dựa trên **artifact và hành vi thực tế**. Nếu code chạy trong production, tối thiểu các rule runtime/security tương ứng phải có coverage, dù đường dẫn hoặc nhãn build ban đầu là test.

### Bài 16. Bật mọi rule tối đa?

**Hỏi:** Có nên bật mọi rule nặng cho tất cả file để “không bỏ sót” không?

**Đáp án:** Không nhất thiết. Cần cân bằng độ bao phủ, nhiễu, chi phí và mục tiêu. Dùng phân tầng IDE/CI, ưu tiên rủi ro và kiểm chứng giới hạn; tăng độ nhạy có mục tiêu khi có bằng chứng thiếu thông tin.

## 32. Mẫu quyết định ngắn cho một ngoại lệ

Khi đề xuất ngoại lệ, có thể trả lời tuần tự:

~~~text
What?     Rule cụ thể nào đang báo?
Where?    Mã main, test hay generated? Có chạy trong production không?
Why?      Lỗi thật, expected fixture hay false positive có bằng chứng?
Owner?    Ai có thể sửa nguồn gốc: developer, test owner hay generator owner?
Scope?    Có thể giới hạn tới một file/method/rule không?
Risk?     Ngoại lệ có làm mất bảo vệ security/correctness không?
Coverage? Có mẫu kiểm chứng rằng lỗi thật vẫn được phát hiện?
Review?   Khi nào, bởi ai, dựa trên điều kiện nào sẽ bỏ ngoại lệ?
~~~

Nếu không trả lời được **Risk** và **Coverage**, việc tắt rule hoặc exclude scope rộng thường chưa phải quyết định đủ căn cứ.

## 33. Ghi nhớ

**Tách cấu hình phân tích tĩnh cho mã chính, mã test và mã sinh là một lựa chọn quản trị rủi ro**, không phải quy tắc rằng ba nhóm phải được kiểm tra ít, vừa, nhiều theo thứ bậc cố định. Mã chính thường cần bảo vệ runtime nghiêm ngặt; mã test có các hành vi lỗi cố ý nhưng vẫn có thể làm lộ secret hoặc rò tài nguyên; mã sinh khó sửa trực tiếp nhưng vẫn có thể được triển khai production.

Muốn thiết kế chính sách đúng, hãy phân biệt **scope, rule enablement, severity, reporting/quality gate và suppression**. Nên dùng baseline chung với override hẹp khi có lý do, ghi bằng chứng, người sở hữu và điều kiện xem lại, đồng thời kiểm tra **số class/file được quét và các lỗi thực sự còn được phát hiện** sau thay đổi.

Khi đứng trước một cảnh báo Java trong IDE, build hoặc CI, đừng hỏi đơn giản **“File này nằm trong test/generated, có thể tắt rule không?”**. Hãy hỏi: **“Mã này làm gì, chạy ở đâu, rule đang bảo vệ thuộc tính nào, ngoại lệ có phạm vi nhỏ nhất là gì và còn bằng chứng nào cho thấy lỗi quan trọng không bị bỏ sót?”**. Đó là nền tảng để giảm false positive mà không vô tình tạo false negative trong phân tích tĩnh.

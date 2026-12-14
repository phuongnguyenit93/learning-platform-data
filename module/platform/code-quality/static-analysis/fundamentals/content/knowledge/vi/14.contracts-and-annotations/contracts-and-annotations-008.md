# Mô hình thư viện và hợp đồng cho dependency không có mã nguồn

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, phân tích tĩnh mã nguồn và bytecode Java được dùng để suy luận về luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, từ đó phát hiện lỗi và nguy cơ bảo mật. Trong hệ thống thật, ứng dụng thường gọi hàng chục hoặc hàng trăm dependency: JAR của nhà cung cấp, SDK, JDBC driver, thư viện native, plugin hoặc dịch vụ bên ngoài. Không phải lúc nào bộ phân tích cũng có thể đọc được phần triển khai của các dependency ấy.

Chương **Hợp đồng và annotation** đặt câu hỏi thực dụng: **khi không thể xem đầy đủ thân một phương thức thư viện, chúng ta khai báo và kiểm chứng điều gì để analyzer vẫn suy luận có căn cứ?** Câu trả lời là dùng *hợp đồng API* (contracts), *annotation* được công cụ hiểu và *mô hình thư viện bên ngoài* (external library models) để mô tả những hành vi có liên quan đến quy tắc đang kiểm tra.

Một hợp đồng hữu ích không chỉ nói “phương thức trả về kiểu `String`”; nó có thể cho biết **khi nào trả `null`, tham số nào phải khác null, dữ liệu không tin cậy có thể chảy từ đâu đến đâu, đối tượng nào có thể bị sửa, tài nguyên thuộc quyền sở hữu của ai và điều kiện nào khiến lời gọi thất bại**. Hợp đồng sai hoặc lỗi thời có thể che một đường lỗi thật; hợp đồng quá rộng lại có thể sinh cảnh báo giả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt thiếu **source** với thiếu **bytecode/implementation có thể phân tích**.
2. Định nghĩa tiền điều kiện, hậu điều kiện, kết quả trả về, ngoại lệ và tác dụng phụ của một lời gọi thư viện.
3. Giải thích sự khác nhau giữa **annotation trong Java**, **hợp đồng mô tả trong tài liệu**, **stub** và **external model của công cụ**.
4. Áp dụng annotation nullness, đặc tả taint, typestate/ownership và heap effect cho ví dụ Java.
5. Hiểu cách mô hình hóa bảo thủ: `MAYBE_NULL`, `UNKNOWN`, **havoc** và tập đích lời gọi khả dĩ.
6. Lập quy trình thu thập bằng chứng, viết summary, thử nghiệm và quản lý hợp đồng theo phiên bản dependency.
7. Đọc cảnh báo trong IDE, build và CI mà không nhầm “có annotation” với “đã chứng minh đúng” hay “0 finding” với “toàn bộ thư viện an toàn”.

## 2. Không có mã nguồn không đồng nghĩa không có mã để phân tích

Trong Java, một thư viện đóng gói dạng `.jar` thường có các tập tin `.class`. Bộ phân tích hỗ trợ bytecode có thể dựng một biểu diễn trung gian (IR), CFG, chuỗi def-use và một phần call graph **ngay cả khi không có `.java`**.

| Tình huống | Thông tin có thể quan sát | Phương án phù hợp |
| --- | --- | --- |
| Có source và bytecode của dependency | Cấu trúc nguồn, bytecode, kiểu, nhánh, lời gọi | Phân tích trực tiếp; thêm mô hình cho các hành vi ngoài mã |
| Không có source nhưng có bytecode triển khai | Lệnh JVM, CFG, biểu thức sau IR, chữ ký | Ưu tiên phân tích bytecode nếu công cụ hỗ trợ |
| Chỉ có interface/chữ ký, thiếu implementation | Tên, kiểu tham số, return, các annotation hiện diện | Sử dụng hợp đồng được kiểm chứng và external model |
| Phương thức native/JNI | Phần biên Java, chữ ký và wrapper nếu có | Mô hình tác dụng phụ, dữ liệu, ngoại lệ, tài nguyên |
| SDK gọi RPC/HTTP hoặc cơ sở dữ liệu | Wrapper, lời gọi request; không thấy hết hệ thống từ xa | Tách hợp đồng API khỏi giả định về môi trường |
| Plugin/proxy/reflection | Có thể thiếu tập class và đích gọi lúc runtime | Mô hình dispatch/callback, khai báo giới hạn open-world |

Vì vậy, **bước đầu tiên không phải viết stub**, mà là xác nhận công cụ thực sự thiếu phần thông tin nào. Một JAR nằm ngoài classpath phân tích có thể khiến analyzer hiểu sai “không có implementation”, trong khi vấn đề thực là **cấu hình build hoặc scanner**.

Ngay cả khi có bytecode, hành vi của database, filesystem, network, native code hay framework có thể không được biểu diễn đầy đủ. Contract hữu ích chính ở những **ranh giới quan sát** đó.

## 3. Hợp đồng thư viện là gì?

Một **hợp đồng (contract)** là tập những cam kết và điều kiện để sử dụng một API một cách hợp lệ. Trong phân tích liên phương thức, nó có thể thay việc mở toàn bộ thân callee bằng một quan hệ trừu tượng giữa trạng thái trước và sau lời gọi.

~~~text
Trạng thái trước:
  arguments, receiver, heap, global state

           CALL method(args)
                  |
                  v

Trạng thái sau:
  return value hoặc exceptional exit
  heap/global effects, ownership, taint relationships
~~~

Một hợp đồng điển hình có:

| Thành phần | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Precondition** | Caller phải bảo đảm điều gì trước lời gọi? | `key != null`; `index >= 0` |
| **Normal postcondition** | Nếu lời gọi trả bình thường, điều gì đúng? | `return != null`; `result >= 0` |
| **Conditional postcondition** | Kết quả phụ thuộc điều kiện nào? | Nếu trả `true` thì `out.value != null` |
| **Exceptional behavior** | Trường hợp nào ném ngoại lệ, trạng thái nào còn lại? | Input sai gây `IllegalArgumentException` |
| **Heap effect** | Thư viện có thể sửa những đối tượng nào? | Thêm/xóa phần tử của `List` đầu vào |
| **Taint/data-flow effect** | Kết quả hoặc sink có phụ thuộc dữ liệu đầu vào không? | Return phụ thuộc tham số 0 |
| **Ownership/typestate** | Ai đóng tài nguyên? Lời gọi chuyển trạng thái nào? | Caller sở hữu stream trả về |
| **Global/I/O effect** | Có tương tác ngoài tiến trình hoặc callback không? | Gửi HTTP, ghi cache, gọi callback |

**Lưu ý:** Một hợp đồng có thể chỉ bao phủ **một thuộc tính**. Annotation nullness không đủ thay cho mô hình taint; model taint không đủ diễn giải quyền sở hữu tài nguyên. Không nên suy “không có cảnh báo từ nullness” thành “mọi tác dụng phụ đều an toàn”.

### 3.1. Phân biệt giả định, bảo đảm và thực thi

Ví dụ tài liệu thư viện nói:

~~~text
lookup(id)
Requires: id >= 0
Ensures on normal return: result != null
May throw: IllegalArgumentException if id < 0
~~~

- **Requires** là nghĩa vụ của caller: analyzer cần kiểm tra `id >= 0` ở call site.
- **Ensures** chỉ được áp dụng theo đúng điều kiện/hành vi hợp đồng mô tả.
- Một **annotation không tự thi hành** kiểm tra runtime, trừ khi có framework, instrumentation hoặc mã thực hiện việc đó.
- Nếu API đổi hành vi trong phiên bản mới, hợp đồng cũ có thể không còn đúng.

Không được lặng lẽ xem một đường vi phạm precondition là **không thể xảy ra** chỉ vì hợp đồng ghi “requires”; tùy mục tiêu, công cụ phải **phát cảnh báo lỗi hợp đồng** hoặc mô hình hóa hành vi ngoài điều kiện được bảo đảm.

## 4. Annotation, stub và external model khác nhau thế nào?

| Cơ chế | Nơi chứa | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| **Java annotation** | Trong source, bytecode hoặc metadata được công cụ đọc | Gần chữ ký; IDE/compiler/plugin có thể nhận biết | Mỗi bộ phân tích hỗ trợ annotation khác nhau |
| **Tài liệu hợp đồng** | JavaDoc, API specification, tài liệu nhà cung cấp | Là nguồn bằng chứng về hành vi dự kiến | Không tự chuyển thành fact cho analyzer |
| **Stub file** | Tệp mô tả khai báo không kèm implementation | Có thể gắn annotation vào API không sửa source nhà cung cấp | Cú pháp, mức ưu tiên và cách nạp tùy công cụ |
| **External library model** | Rule pack, file model, cấu hình tool hoặc plugin | Mô tả data-flow, taint, heap, exceptions, ownership | Thường đặc thù theo engine và phiên bản |
| **Method summary suy ra tự động** | Kết quả phân tích bytecode/source của dependency | Giảm công sức và có thể tái dùng | Bị giới hạn bởi code quan sát được và giả định |
| **Havoc / unknown model** | Hàm truyền bảo thủ của analyzer | Tránh mặc định thư viện vô hại | Độ chính xác thấp, có thể sinh nhiều false positive |

**Không có cú pháp chung** cho tất cả công cụ Java để định nghĩa thư viện. Các đoạn `text` ở bài này mô tả **ngữ nghĩa cần biểu diễn**, không phải tệp cấu hình chạy được cho một scanner cụ thể. Khi triển khai thật, phải tra tài liệu đúng công cụ và phiên bản.

### 4.1. Khi nào ưu tiên phương án nào?

1. Nếu có bytecode triển khai và rule hỗ trợ, ưu tiên **khôi phục hành vi quan sát được**.
2. Nếu còn thiếu phần native/remote, dùng **hợp đồng API có bằng chứng**.
3. Nếu dependency không thể sửa, dùng **stub/annotation bên ngoài** hoặc cơ chế external model được engine hỗ trợ.
4. Nếu chưa biết hành vi, dùng **mô hình unknown/havoc bảo thủ theo thuộc tính**, ghi nhận sự thiếu chắc chắn.
5. Khi cập nhật dependency, **kiểm tra và tái xác nhận** cả mô hình lẫn giả định classpath.

## 5. Nullness annotation trong Java

Nullness là một ví dụ dễ thấy về hợp đồng. Java cho phép một phương thức khai báo `String` rồi vẫn trả `null`; kiểu tham chiếu không đủ chứng minh kết quả khác null.

Các hệ annotation thường gặp có cách viết và ý nghĩa khác nhau, ví dụ **JSpecify**, **Checker Framework**, **JetBrains Annotations** hoặc bộ annotation mà công cụ riêng hỗ trợ. Không nên coi mọi tên `@NonNull` và `@Nullable` thuộc các package khác nhau là hoàn toàn tương đương về mặc định, vị trí áp dụng hoặc hành vi của analyzer.

### 5.1. Ví dụ với JSpecify

Đoạn dưới minh họa một **API tự khai báo** sử dụng JSpecify, giả sử dependency cung cấp `org.jspecify.annotations` và công cụ đã được cấu hình để hiểu:

~~~java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
public interface PartnerDirectory {
    @Nullable String findDisplayName(long customerId);

    String requireDisplayName(long customerId);
}
~~~

Trong phạm vi `@NullMarked`, cách diễn đạt nullness ngầm định cho các kiểu sử dụng phù hợp được hiểu là **không null** theo quy tắc JSpecify; `@Nullable` đánh dấu trường hợp có thể null.

- `findDisplayName` **có thể** trả `null`, ví dụ khi không tìm thấy.
- `requireDisplayName` được khai báo với kết quả không null theo hợp đồng trong vùng đánh dấu.
- Các annotation mô tả **cam kết mà code cần tuân thủ**, không chứng minh thư viện thực sự tuân thủ.
- Công cụ phải thực sự **nhận ra và diễn giải** annotation ấy; nếu không, bản khai báo vẫn chỉ là dữ liệu chưa được áp dụng cho rule.

Ví dụ caller:

~~~java
static String label(PartnerDirectory directory, long id) {
    String name = directory.findDisplayName(id);
    return name == null ? "(unknown)" : name.toUpperCase(java.util.Locale.ROOT);
}
~~~

Ở đây, nhánh `name == null` xử lý tình huống nullable. Nếu gọi trực tiếp `directory.findDisplayName(id).length()`, một nullness analyzer hiểu hợp đồng có thể phát cảnh báo dereference `null`.

### 5.2. Annotation không tự thêm kiểm tra runtime

So sánh:

~~~java
static String requireName(String input) {
    return java.util.Objects.requireNonNull(input, "input");
}
~~~

`Objects.requireNonNull` **thực sự kiểm tra runtime** và ném `NullPointerException` khi `input == null`. Ngược lại, một nhãn nullness trên API chỉ là thông tin cho công cụ và người dùng API, trừ khi có cơ chế riêng thi hành hợp đồng.

Không được gọi `@NonNull` là “tự động chặn mọi null” cho mọi thư viện. Bản thân bytecode có thể thiếu kiểm tra, annotation có thể không được giữ ở nơi scanner đọc được, và implementation có thể vi phạm cam kết.

### 5.3. Không có annotation chưa chắc có nghĩa nullable

Trong các hệ nullness, trường hợp **chưa được chú thích** có thể mang nghĩa khác nhau tùy **package scope, default, configuration và loại annotation**. Ví dụ một API ngoài vùng `@NullMarked` không tự động có cùng kết luận với API nằm trong vùng đó.

Đừng tự đặt quy tắc: “thiếu `@Nullable` thì chắc chắn không null”. Với dependency opaque, analyzer cần biết **chính xác convention** của thư viện trước khi gắn kết luận.

### 5.4. Generics, arrays và type-use nullness

Nullness có thể áp dụng ở nhiều vị trí:

~~~java
import org.jspecify.annotations.Nullable;

java.util.List<@Nullable String> names;
@Nullable java.util.List<String> optionalNames;
~~~

Hai khai báo **khác nhau về ý nghĩa**:

- `List<@Nullable String>`: tham chiếu tới danh sách và **các phần tử** có thể null theo annotation phần tử, trong phạm vi defaults phù hợp.
- `@Nullable List<String>`: **chính tham chiếu danh sách** có thể null.

Với mảng nhiều chiều, generic lồng nhau và type variable, vị trí annotation cũng quan trọng. Nếu hệ thống hóa chúng thành một cờ “nullable” chung cho toàn bộ đối tượng, analyzer dễ phát cảnh báo dư hoặc bỏ qua dereference thật.

## 6. Gắn hợp đồng ngoài cho dependency không thể sửa

Giả sử SDK cung cấp API dạng:

~~~java
package example.vendor;

public interface AccountGateway {
    Account findById(String id);
}
~~~

Ta không được sửa JAR vendor, nhưng tài liệu phiên bản đang dùng nói: **trả `null` nếu không tìm thấy tài khoản**.

Một cơ chế stub của công cụ có thể biểu diễn ý nghĩa:

~~~text
Target API:
  example.vendor.AccountGateway.findById(java.lang.String)
Property:
  return nullness = MAYBE_NULL
Evidence:
  vendor API contract, version = verified-version
Applies to:
  matching signature and dependency version
~~~

**Đây là mô hình khái niệm**, không phải cú pháp stub có thể nạp trực tiếp vào Checker Framework, SonarJava, SpotBugs, Semgrep hoặc CodeQL.

Một công cụ hỗ trợ external annotation/stub có thể cho phép gắn `@Nullable` vào **kiểu trả về** của chữ ký tương ứng mà không cần thay đổi file vendor. Nhưng cần kiểm tra rõ:

- **Đúng overload:** tên class, tên method, danh sách tham số, kiểu trả về và dạng gọi.
- **Đúng phiên bản thư viện:** hợp đồng có thể thay đổi sau nâng cấp.
- **Đúng vị trí annotation:** return, parameter, receiver hoặc type argument.
- **Đúng nguồn dữ liệu:** tool đang đọc source stub, bytecode annotation hay file model?
- **Đúng thứ tự ưu tiên:** nếu annotation vendor và external stub mâu thuẫn, engine chọn nguồn nào?
- **Không đưa stub giả thành implementation runtime:** mục đích là mô tả API cho phân tích; **không thay lớp thật lúc chạy**.

### 6.1. Phải phân biệt stub và class giả thực thi

Nếu tạo một Java class giả trả một hằng rồi để scanner phân tích như thể đó là implementation thật, ta có thể vô tình thay thế hành vi thư viện bằng một đường **quá hẹp**. Điều này nguy hiểm hơn việc dùng declaration stub đúng cơ chế, bởi solver có thể tin rằng callee **chỉ** trả hằng đó.

Nếu không có hỗ trợ stub riêng, tốt hơn là sử dụng external model chính thức của công cụ hoặc đánh dấu thiếu mô hình, **không đưa class giả vào ứng dụng chỉ để tắt warning**.

## 7. Hợp đồng có điều kiện: precondition và postcondition

Chỉ ghi `@Nullable` hoặc `@NonNull` đôi khi không đủ. Có những API trả kết quả phụ thuộc vào trạng thái đầu vào.

~~~java
interface TokenRepository {
    // Kết quả có thể null nếu token không tồn tại.
    String findToken(String accountId);
}
~~~

Trong bối cảnh thiếu annotation, tài liệu có thể mô tả:

~~~text
Precondition:
  accountId != null

Normal return:
  result may be null

If result != null:
  result is associated with accountId

Exceptional:
  may fail on backend/network access
~~~

Một phương thức khác có thể có **hậu điều kiện theo giá trị boolean trả về**:

~~~java
interface Cache {
    boolean hasEntry(String key);
    String get(String key);
}
~~~

Không được mặc định suy:

~~~text
hasEntry(key) == true  ==>  get(key) != null
~~~

nếu nhà cung cấp **chưa hứa** điều đó. Dữ liệu có thể thay đổi giữa hai lời gọi, ví dụ cache bị xóa bởi luồng khác hoặc backend, và API có thể cho phép lưu giá trị null. Muốn dùng quan hệ ấy cần **hợp đồng thực sự có hiệu lực trong điều kiện cụ thể**, gồm điều kiện đồng bộ/độc quyền truy cập nếu cần.

### 7.1. Tiền điều kiện không phải phép loại đường đi tùy tiện

~~~java
static int lengthOfName(String name) {
    return name.length();
}
~~~

Nếu hợp đồng caller quy định `name != null`, analyzer có thể:

1. Kiểm tra các call site có bảo đảm tiền điều kiện không.
2. Trong những lần gọi đã chứng minh hợp lệ, áp dụng hậu điều kiện của callee.
3. Nếu caller đưa null, báo vi phạm hợp đồng hoặc giữ đường exception tương ứng.

Không nên tự đặt `name != null` là một **axiom toàn cục không cần xác minh** rồi cho rằng mọi call site đều an toàn.

## 8. Taint model: nguồn, truyền dữ liệu, sanitizer và sink

Với bảo mật, nullness không đủ. Một thư viện có thể trả một chuỗi **khác null** nhưng vẫn mang dữ liệu **không đáng tin**.

~~~java
interface ExternalFormatter {
    String normalize(String input);
}
~~~

Ví dụ phương thức dùng đầu vào HTTP:

~~~java
static void search(
        java.sql.Statement statement,
        ExternalFormatter formatter,
        String userInput) throws java.sql.SQLException {

    String formatted = formatter.normalize(userInput);
    String sql = "SELECT id FROM users WHERE name = '" + formatted + "'";

    try (java.sql.ResultSet result = statement.executeQuery(sql)) {
        while (result.next()) {
            // Xử lý dữ liệu.
        }
    }
}
~~~

Một mô hình taint bảo thủ cần xét:

~~~mermaid
flowchart LR
    A["HTTP userInput: untrusted source"]
    B["ExternalFormatter.normalize"]
    C["String concatenation"]
    D["Statement.executeQuery: SQL sink"]
    A --> B --> C --> D
~~~

Nếu không biết implementation của `normalize`, **không được tự coi tên “normalize” là sanitizer**. Việc cắt khoảng trắng hoặc đổi chữ hoa/thường không làm đầu vào an toàn để nối vào SQL.

### 8.1. External taint summary khái niệm

~~~text
Target: ExternalFormatter.normalize(String)
Parameter 0:
  may be TAINTED
Return:
  may depend on parameter 0
  may remain TAINTED
Exceptions / side effects:
  unknown unless contract provides evidence
~~~

Đây là **quy tắc propagation**, không chứng minh rằng mọi implementation đều trả lại nguyên văn. Nó chỉ giữ khả năng taint chảy từ input sang output để tránh bỏ mất một đường nguy hiểm.

Những nhãn sau có vai trò **khác nhau**:

| Loại mô hình | Nội dung |
| --- | --- |
| **Source** | Dữ liệu không đáng tin xuất hiện từ request, file, môi trường... |
| **Propagation** | Dữ liệu có thể truyền giữa parameter, receiver, return hoặc heap |
| **Sink** | Điểm sử dụng nguy hiểm với dữ liệu không đáng tin, ví dụ raw SQL execution |
| **Sanitizer** | Cách chuyển đổi được chứng minh an toàn cho một **ngữ cảnh cụ thể** |
| **Barrier/parameterization** | Ranh giới API tách dữ liệu khỏi cú pháp, ví dụ tham số SQL |

Không nên gắn **sanitizer** cho hàm chỉ vì tên gọi hoặc vì không thấy cảnh báo sau khi gọi.

### 8.2. Sửa mã nguồn bằng API tham số hóa

~~~java
static void searchSafely(
        java.sql.Connection connection,
        ExternalFormatter formatter,
        String userInput) throws java.sql.SQLException {

    String formatted = formatter.normalize(userInput);
    String sql = "SELECT id FROM users WHERE name = ?";

    try (java.sql.PreparedStatement statement =
                 connection.prepareStatement(sql)) {
        statement.setString(1, formatted);

        try (java.sql.ResultSet result = statement.executeQuery()) {
            while (result.next()) {
                // Xử lý dữ liệu.
            }
        }
    }
}
~~~

`PreparedStatement` tham số hóa **giá trị**, ngăn nó bị ghép trực tiếp vào cú pháp truy vấn ở ví dụ này. Điều đó không tự giải quyết phân quyền, identifier SQL động hoặc mọi kiểu lỗ hổng ứng dụng khác.

## 9. Ownership và typestate: tài nguyên không chỉ là giá trị trả về

Xét API thư viện:

~~~java
interface ExternalSource {
    java.io.InputStream open(String key) throws java.io.IOException;
}
~~~

Nếu chỉ biết chữ ký, ta chưa thể kết luận:

- `open` trả stream khác null trong mọi trường hợp?
- Stream trả về thuộc **quyền sở hữu caller** hay được SDK quản lý?
- Stream đã mở, có thể đọc, hoặc có thể tự đóng?
- Lời gọi có thể mở tài nguyên khác rồi ném ngoại lệ?
- Nếu caller truyền stream vào thư viện, thư viện có đóng nó không?

Một mô hình tài nguyên có thể dùng **typestate**:

~~~text
State(stream) ∈ {UNOPENED, OPEN, CLOSED, UNKNOWN}
Ownership(stream) ∈ {CALLER, LIBRARY, SHARED, UNKNOWN}
~~~

Nếu hợp đồng nói **caller sở hữu stream và phải đóng**, mẫu Java thường dùng:

~~~java
static int firstByte(ExternalSource source, String key)
        throws java.io.IOException {

    try (java.io.InputStream stream = source.open(key)) {
        return stream.read();
    }
}
~~~

`try-with-resources` sẽ gọi `close()` khi rời khối theo quy tắc Java. Tuy nhiên, nếu thư viện **cho phép trả null** thì `stream.read()` vẫn có thể NPE. Nếu caller **không** sở hữu tài nguyên, tự đóng nó có thể không đúng hợp đồng. Cần mô hình **cả nullness lẫn ownership**, không phải chỉ chọn một.

### 9.1. Annotation đóng tài nguyên không phổ quát

Một số công cụ/thư viện có annotation về đóng tài nguyên hoặc chuyển quyền sở hữu, nhưng **Java SE không cung cấp một annotation toàn năng** mô tả mọi giao thức mở/đóng. Khi dùng, hãy xác nhận:

- Package và phiên bản annotation.
- Scanner có kiểm tra hợp đồng đó không.
- Quy tắc áp dụng cho return, parameter, factory method hay wrapper.
- Ngoại lệ và quyền sở hữu chuyển giao được xử lý ra sao.

## 10. Heap, alias và side effect của thư viện opaque

~~~java
interface ExternalMutator {
    void update(java.util.List<String> values);
}

static int diff(
        ExternalMutator mutator,
        java.util.List<String> values) {

    int before = values.size();
    mutator.update(values);
    int after = values.size();
    return after - before;
}
~~~

`update` trả `void` nhưng có thể thêm hoặc xóa phần tử. Nếu analyzer giả định:

~~~text
update(values) has no side effects
~~~

rồi kết luận `after == before`, mô hình **có thể quá hẹp** và bỏ sót hành vi thật.

Một mô hình bảo thủ hơn có thể nói:

~~~text
Mutates:
  may modify mutable state reachable from parameter 0

Normal return:
  void

Exceptional exit:
  may throw exceptions not ruled out by evidence
~~~

Tùy loại checker, bộ phân tích có thể **havoc** (quên giá trị đã biết) về `values.size()` sau lời gọi.

### 10.1. Alias khiến tác dụng phụ lan sang tên khác

~~~java
java.util.List<String> first = new java.util.ArrayList<>();
java.util.List<String> second = first;

mutator.update(first);
int count = second.size();
~~~

`first` và `second` trỏ cùng đối tượng. Nếu thư viện thay đổi danh sách qua `first`, `second` cũng nhìn thấy thay đổi. Hợp đồng cần mô tả **đối tượng/heap location**, không chỉ một tên local.

Mặt khác, havoc **mọi biến local** là quá rộng: callee không thể gán lại trực tiếp biến local nguyên thủy của caller bằng cơ chế truyền tham số Java thông thường. Model tốt chỉ nới lỏng **những trạng thái callee có thể ảnh hưởng** theo points-to và phạm vi kiểm tra.

### 10.2. Tác dụng phụ bị bỏ quên thường gặp

- Trạng thái global/static và cache.
- Lưu giữ tham chiếu đầu vào để sửa sau.
- Callback vào mã ứng dụng.
- Tạo thread/task bất đồng bộ.
- Native/JNI và I/O tới file, database, network.
- Ngoại lệ làm thay đổi luồng điều khiển.

Một summary chỉ gồm `return = UNKNOWN` không nhất thiết bảo thủ nếu bỏ qua các hiệu ứng trên.

## 11. Thư viện đa hình, call graph và hợp đồng ghi trên interface

~~~java
interface PaymentGateway {
    Receipt charge(String accountId, long amount);
}
~~~

Một call site có thể nhận implementation khác nhau: gateway local, remote, proxy, test adapter. Annotation ở **interface** là hợp đồng mà các implementation phải tuân thủ nếu được xem như subtype hợp lệ; không phải bằng chứng runtime rằng **mọi implementation thực tế** đều tuân thủ.

Trong tư duy **thay thế Liskov / behavioral subtyping**, implementation không nên:

- Tăng yêu cầu lên caller vượt quá precondition của interface.
- Hạ mức hậu điều kiện được interface hứa (ví dụ cho phép null dù interface bảo đảm nonnull).
- Phá các bảo đảm effect/ownership đã công bố.

Nếu scanner chỉ biết interface mà không phân giải được tất cả đích gọi, nó phải dùng hợp đồng với **phạm vi và giả định rõ**. Trong môi trường plugin/open-world, một implementation chưa được tải vẫn có thể tồn tại.

### 11.1. Những câu hỏi quan trọng

- Toàn bộ implementation đã nằm trong classpath phân tích chưa?
- Annotation nằm trên interface, implementation hay được cung cấp bằng external model?
- Nếu hai lớp khai báo nullness khác nhau, analyzer báo vi phạm override hay tự gộp?
- Có proxy/reflection tạo ra đích không có trong call graph không?
- Callback và ngoại lệ có được mô hình qua các lời gọi không?

Bỏ mất implementation có thể sinh **false negative**; thêm quá nhiều đích giả cũng có thể gây **false positive**.

## 12. Mức bảo đảm của hợp đồng: sound over-approximation

Khi muốn chứng minh an toàn, một mô hình thư viện bảo thủ cần **bao phủ các hành vi thật liên quan thuộc tính** trong phạm vi đang xét.

~~~text
Behaviors_real(method) ⊆ Behaviors_model(method)
~~~

Ví dụ với nullness:

| Hành vi thực | Summary | Rủi ro |
| --- | --- | --- |
| Có thể trả null | `MAYBE_NULL` | Bao phủ thích hợp |
| Có thể trả null | `NONNULL` | **Quá hẹp**, che null dereference thật |
| Luôn trả nonnull | `MAYBE_NULL` | Có thể sinh cảnh báo giả |
| Luôn trả nonnull | `NONNULL` | Chính xác nếu contract đúng và đủ điều kiện |

Một model `MAYBE_NULL` có thể khiến scanner báo dư nhưng không loại hành vi null thật. Model `NONNULL` thiếu chứng cứ có thể làm scanner bỏ qua lỗi.

### 12.1. Từ tài liệu đến chứng cứ

Mỗi mệnh đề hợp đồng nên có:

1. **Nguồn:** tài liệu API, mã bytecode, annotation vendor, contract được kiểm chứng.
2. **Phiên bản:** artifact và version cụ thể.
3. **Phạm vi:** method signature, overload, generic specialization, môi trường triển khai.
4. **Điều kiện áp dụng:** precondition, trạng thái đối tượng, cấu hình.
5. **Thuộc tính:** nullness, taint, heap, ownership, exception...
6. **Mức tin cậy:** cam kết theo spec, quan sát qua test, hay giả định bảo thủ.
7. **Phần chưa biết:** được giữ dưới dạng unknown/havoc nếu cần.

Một test đơn lẻ trả nonnull **không chứng minh** phương thức không bao giờ trả null với mọi đầu vào. Tăng độ tin cậy bằng test biên, property-based test, xem bytecode và đối chiếu hợp đồng, nhưng phải phân biệt **quan sát** với **cam kết chính thức**.

## 13. Quy trình xây external model cho dependency

### Bước 1 — Chốt câu hỏi kiểm tra

Ví dụ: “`AccountGateway.findById` có thể trả null không?”, hoặc “đầu vào HTTP có thể chảy qua `ExternalFormatter.normalize` tới SQL sink không?”. Đừng xây một model khổng lồ không có mục tiêu rõ.

### Bước 2 — Kiểm tra dependency thực sự có những gì

Xem khả năng scanner truy cập bytecode, annotation và chữ ký trong classpath. Xác định version, artifact, đích gọi động và phần hành vi nằm ngoài JVM.

### Bước 3 — Thu thập hợp đồng và tiền điều kiện

Ghi lại các cam kết nullness, ngoại lệ, side effect, ownership và truyền dữ liệu. Với mệnh đề chưa có bằng chứng, giữ `UNKNOWN` thay vì tự tưởng tượng.

### Bước 4 — Chọn cơ chế model được engine hỗ trợ

Có thể là external annotation, stub, API summary hoặc rule cấu hình taint. **Không tái sử dụng cú pháp của công cụ khác** mà chưa xác minh. Mỗi engine có thể có quy ước riêng về loại annotation, thứ tự ưu tiên và nơi đặt file.

### Bước 5 — Tạo ca thử có đáp án mong đợi

Ví dụ nullness:
- Một call site dereference kết quả `@Nullable` không guard phải được cảnh báo.
- Một call site kiểm tra null rồi mới dereference không nên bị cảnh báo do riêng thuộc tính đó.
- Một call site vi phạm precondition phải được nhận diện hoặc giữ trạng thái nguy hiểm tương ứng.

Ví dụ taint:
- Dữ liệu không tin cậy qua một hàm chỉ định dạng tên vẫn phải được theo dõi nếu model cho phép propagation.
- Dữ liệu được đưa qua `PreparedStatement.setString` không bị nối vào cú pháp SQL trong ca minh họa.

### Bước 6 — Xác nhận trước/sau thay đổi model

So sánh:
- Finding thay đổi thế nào?
- Có cảnh báo giả mới không?
- Có đường lỗi thật bị mất bất thường không?
- Có warning về model không nạp được, trùng overload hoặc class chưa resolve không?

### Bước 7 — Quản lý model cùng phiên bản dependency

Nâng version JAR có thể thay nullness, exception, ownership hoặc logic sanitizer. Khi dependency thay đổi, cần **review hợp đồng, chạy lại test model và phân tích CI**.

## 14. Mẫu ghi chép hợp đồng có thể review

Đây là **mẫu tài liệu khái niệm**, không phải cú pháp engine:

~~~text
Dependency:
  group: example.vendor
  artifact: partner-sdk
  version: <verified-version>

Target:
  example.vendor.AccountGateway.findById(java.lang.String)

Property:
  nullness

Precondition:
  id != null         (documented / to verify)

Normal return:
  MAYBE_NULL         (documented when not found)

Exceptions:
  may throw on transport failure (to verify)

Heap/side effects:
  unknown unless evidenced

Source of truth:
  vendor API documentation, matching version

Analyzer integration:
  external annotation / stub / model chosen for tool

Validation:
  positive test: nullable result is reported at dereference
  negative test: caller null guard is respected

Owner/review:
  team maintaining dependency and scanner configuration
~~~

Các nhãn `to verify` chỉ **câu hỏi cần kiểm chứng**, không phải thông tin khẳng định về một SDK có thật. Sự khác biệt giữa “đã được tài liệu bảo đảm” và “mình đoán vậy” phải được thể hiện trong review.

## 15. Tích hợp vào IDE, build và CI

Trong IDE, một annotation được plugin hỗ trợ có thể giúp developer thấy lỗi nullness ngay tại call site. Nhưng việc nó hiện trong IDE **không bảo đảm** cùng rule/model đã được nạp vào Maven/Gradle hoặc CI.

Một quy trình kiểm soát hợp đồng nên:

- Quản lý version JAR và model cùng nhau; pin dependency theo cơ chế quản lý của dự án.
- Bảo đảm classpath phân tích chứa **đúng dependency** cần kiểm tra.
- Cấu hình scanner tải file annotation/stub/model thật sự; kiểm tra log nạp model.
- Chạy các ca test kiểm chứng model khi thay đổi version hoặc công cụ.
- Kiểm soát việc suppression: mỗi cảnh báo bỏ qua phải có lý do và phạm vi.
- Phân biệt job thành công với job bị skip/timeout hoặc chỉ phân tích một phần mã.
- Theo dõi những lời gọi thiếu mô hình để quyết định ưu tiên bổ sung.

### 15.1. Một cảnh báo minh họa

~~~text
Rule: possible-null-dereference
Call: AccountGateway.findById(String)
Model: external nullness model
Return state: MAYBE_NULL
Use: account.getId()
Dependency version: 3.x
Analysis status: completed
~~~

Để đánh giá:
1. Method signature và overload có đúng không?
2. Model `MAYBE_NULL` dựa vào tài liệu vendor hay là fallback vì thiếu implementation?
3. Caller có guard null trước `account.getId()` không?
4. Có nhánh exception hoặc lời gọi khác làm thay đổi trạng thái không?
5. File model có khớp version đang quét không?
6. Có thể viết test cho trường hợp “không tìm thấy” để xác nhận hợp đồng không?

Cảnh báo loại `MAYBE_NULL` có thể là **nguy cơ theo mô hình**, không phải bằng chứng một đầu vào đã gây NPE. Nếu có nhân chứng tái hiện, kết luận mạnh hơn.

### 15.2. “0 cảnh báo” chưa chứng minh hợp đồng đúng

Một báo cáo như:

~~~text
Findings: 0
Dependency JAR: unresolved
External model: not loaded
Source coverage: partial
~~~

không đủ để kết luận an toàn. Có thể công cụ không thấy đường gọi, bỏ qua annotation hoặc chỉ áp dụng rule trong phạm vi nhỏ. Cần xác nhận **job đã hoàn tất, model đã được nạp, các call target đã được resolve**, và mức bao phủ phù hợp trước khi phát biểu bảo đảm.

## 16. Những lỗi mô hình hóa phổ biến

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Xem mọi phương thức trả kiểu tham chiếu là nonnull | Bỏ sót null dereference thật | Dựa trên contract và mô hình `MAYBE_NULL` khi chưa biết |
| Xem mọi hàm tên “sanitize” là sanitizer | Có thể che SQL injection và lỗ hổng khác | Chứng minh an toàn theo **ngữ cảnh sink** |
| Xem `void` là không có tác dụng phụ | Mất heap mutation, callback, I/O | Mô hình effects và alias |
| Xem annotation như kiểm tra runtime | Runtime vẫn có thể vi phạm hợp đồng | Dùng kiểm tra thực/validation khi cần |
| Stub không khớp overload hoặc version | Rule không áp dụng hoặc áp dụng sai | Kiểm thử nạp model và quản lý phiên bản |
| Giả định mọi implementation đều giống interface | Bỏ sót subclass vi phạm, proxy | Kiểm tra call graph và behavioral subtyping |
| Havoc mọi trạng thái không phân biệt | Quá nhiều false positive | Giới hạn theo đối tượng có thể thay đổi và thuộc tính |
| Bỏ qua exceptional exit | Thiếu đường NPE, I/O failure, cleanup | Mô hình CFG ngoại lệ và hợp đồng throws |
| Lấy test đơn lẻ làm bảo đảm toàn cục | Mô hình quá hẹp | Dùng contract/version và test biên |
| Tin “0 warning” khi scanner không đọc model | False negative do thiếu phân tích | Kiểm tra log, classpath, model coverage |

## 17. Bài tập thực hành có đáp án

### Bài A — Không có source, có JAR

Bạn nhận `partner-sdk.jar` chứa `.class` nhưng không có `-sources.jar`.

**Câu hỏi:** Có bắt buộc coi mọi phương thức trong SDK là opaque không? Cần kiểm tra gì?

**Đáp án:** Không. Nếu scanner hỗ trợ bytecode và JAR nằm trên classpath, nhiều phương thức Java vẫn phân tích trực tiếp được. Cần kiểm tra native/RPC/reflection, cấu hình classpath và những phần hành vi không quan sát được, rồi mới bổ sung model.

### Bài B — Annotation nullness

~~~java
import org.jspecify.annotations.Nullable;

interface Directory {
    @Nullable String lookup(String id);
}

static int nameLength(Directory directory, String id) {
    return directory.lookup(id).length();
}
~~~

**Câu hỏi:** Rule nullness có thể báo gì, giả sử hiểu JSpecify? Sửa caller ra sao?

**Đáp án:** `lookup` có thể trả `null`, nên gọi `length()` trực tiếp có thể gây NPE. Có thể tách kết quả và kiểm tra:

~~~java
static int nameLength(Directory directory, String id) {
    String result = directory.lookup(id);
    return result == null ? 0 : result.length();
}
~~~

Trả 0 khi không tìm thấy là **lựa chọn nghiệp vụ trong ví dụ**, không phải yêu cầu chung của API.

### Bài C — Tiền điều kiện của thư viện

Một API bảo đảm kết quả nonnull **nếu `key != null`**. Caller gọi với `key` có thể null.

**Câu hỏi:** Có thể áp dụng hậu điều kiện nonnull vô điều kiện không?

**Đáp án:** Không. Cần kiểm tra precondition, báo vi phạm hợp đồng hoặc giữ hành vi chưa được bảo đảm khi `key==null`. Không được tự cắt bỏ đường null chỉ để dùng summary thuận lợi.

### Bài D — Hai cách đánh dấu taint

~~~java
String normalized = formatter.normalize(userInput);
statement.executeQuery(
        "SELECT id FROM users WHERE name = '" + normalized + "'");
~~~

**Câu hỏi:** Tên `normalize` có đủ để đánh dấu return CLEAN không? Nếu chưa có implementation thì hướng model an toàn là gì?

**Đáp án:** Không. Tên hàm không chứng minh nó ngăn SQL injection. Nếu dữ liệu đầu vào có thể không đáng tin, model có thể giữ **taint propagation** qua return cho tới khi có bằng chứng sanitizer theo đúng ngữ cảnh. Sửa code bằng parameterized query.

### Bài E — Tài nguyên

~~~java
interface FileSource {
    java.io.InputStream open(String key)
            throws java.io.IOException;
}
~~~

**Câu hỏi:** Có thể khẳng định caller luôn phải đóng stream chỉ từ chữ ký không? Một summary cần thêm gì?

**Đáp án:** Chưa thể. Cần thông tin **ownership**, nullness, trạng thái mở/đóng, exceptional behavior và quy tắc chuyển giao. Nếu contract xác nhận caller sở hữu, sử dụng `try-with-resources` là phương án thích hợp.

### Bài F — Void và heap mutation

~~~java
interface Mutator {
    void update(java.util.List<String> items);
}
~~~

**Câu hỏi:** Có thể giữ kết luận `items.size()==2` sau `update(items)` khi chưa biết implementation không?

**Đáp án:** Không. Callee có thể thay danh sách. Phải có contract “không sửa kích thước” đã xác minh, hoặc nới lỏng trạng thái size theo ảnh hưởng có thể xảy ra.

### Bài G — Phiên bản model không khớp

Ở version cũ, `findById` luôn trả một object không null; version mới cho phép trả `null` khi không tìm thấy. CI vẫn dùng summary cũ.

**Câu hỏi:** Rủi ro gì và cần làm gì?

**Đáp án:** Summary `NONNULL` quá hẹp có thể tạo **false negative**. Cần cập nhật model thành `MAYBE_NULL`, xác nhận version đang dùng, bổ sung test và chạy lại phân tích các caller dereference.

### Bài H — Mẫu kế hoạch model

Hãy chọn một API dependency trong dự án và lập bảng:

| Trường | Cần ghi gì? |
| --- | --- |
| Method signature | FQN, overload, kiểu tham số và return |
| Dependency/version | Artifact, phiên bản đã kiểm chứng |
| Preconditions | Nghĩa vụ của caller |
| Postconditions | Bảo đảm khi trả bình thường |
| Nullable/taint/ownership | Thuộc tính liên quan rule |
| Heap/exception effects | Những hiệu ứng có thể xảy ra |
| Evidence | API doc, bytecode, tests, annotation |
| Unknowns | Những hành vi chưa chứng minh |
| Scanner integration | Stub/model cụ thể và cách kiểm tra nạp |
| Validation | Test dương/âm, kết quả mong đợi |

**Tiêu chí tự đánh giá:** Có thể chỉ ra **câu nào là cam kết được kiểm chứng, câu nào là giả định, câu nào chưa biết**. Không tự thay `UNKNOWN` bằng kết luận an toàn và không dùng thông tin của version khác.

## 18. Ghi nhớ

- **Thiếu source không đồng nghĩa thiếu bytecode**. Trước khi viết external model, hãy xác định chính xác phần hành vi công cụ không quan sát được.
- **Contract** mô tả precondition, postcondition, kết quả, ngoại lệ, side effect và quan hệ dữ liệu. **Annotation** chỉ là một cách biểu diễn contract; nó không tự chứng minh implementation tuân thủ.
- Với dependency không thể sửa, dùng **external annotation, stub hoặc tool-specific library model** theo cơ chế được hỗ trợ; đừng giả lập một implementation runtime để che warning.
- Nullness, taint, typestate/ownership và heap effect là **những thuộc tính khác nhau**. Một `@NonNull` không có nghĩa output đã được sanitize, và `void` không có nghĩa no-op.
- Mô hình để chứng minh an toàn phải **không loại bỏ hành vi thực liên quan** trong phạm vi giả định. Model quá hẹp gây false negative; model bảo thủ rộng có thể gây false positive.
- **Đúng phiên bản, đúng overload, đúng classpath và đúng công cụ** là điều kiện để hợp đồng có tác dụng. Kiểm thử việc nạp model và rà soát mỗi khi nâng dependency.
- Khi dùng kết quả trong **IDE, build và CI**, xác định rule, nguồn bằng chứng, mức bao phủ, các lời gọi opaque, tình trạng job và cách xử lý suppression trước khi diễn giải “0 cảnh báo”.

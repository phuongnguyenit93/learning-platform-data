# Thư viện không có mã nguồn và mô hình hành vi thay thế

Trong module **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, chúng ta tìm hiểu cách phân tích tĩnh mã nguồn và bytecode Java để phát hiện lỗi, nguy cơ bảo mật và vấn đề chất lượng, từ đồ thị luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng đến đọc cảnh báo và tích hợp vào IDE, build, CI.

Khi phân tích **liên phương thức** (*interprocedural analysis*), công cụ phải nối thông tin qua lời gọi: từ đối số sang tham số, từ giá trị trả về tới caller, và qua các thay đổi trạng thái đối tượng hoặc ngoại lệ. Trong dự án Java thực tế, nhiều lời gọi đi vào thư viện bên thứ ba. Đôi khi công cụ **không có source**, **không có bytecode triển khai**, hoặc không thể mô hình đầy đủ cách thư viện hoạt động. Nếu tùy tiện coi một lời gọi là “không làm gì”, kết luận phân tích có thể sai.

Bài học thuộc chương **Liên phương thức** này trình bày cách phân biệt những tình huống thiếu mã, xây dựng **mô hình hành vi thay thế** (*library models*, *method summaries*, *stubs/contracts*), nhận biết tác động tới call graph, luồng dữ liệu, nullness, tài nguyên và taint analysis, rồi kiểm tra độ tin cậy của kết quả trong build và CI.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **không có mã nguồn** với **không có bytecode hoặc triển khai quan sát được**.
2. Giải thích vì sao một lời gọi không rõ hành vi có thể làm sai kết luận về giá trị trả về, heap, ngoại lệ và đường đi dữ liệu.
3. Đọc và viết một **method summary** khái niệm, gồm tiền điều kiện, hậu điều kiện, quan hệ đầu vào–đầu ra và tác dụng phụ.
4. So sánh các chiến lược **phân tích bytecode, mô hình thủ công, stub, hợp đồng API, havoc và giả định bảo thủ**.
5. Áp dụng mô hình cho ví dụ Java về nullness, tài nguyên và nguy cơ SQL injection.
6. Đánh giá nguồn false positive/false negative và chọn cách kiểm chứng mô hình khi tích hợp công cụ vào IDE, Maven/Gradle hoặc CI.

## 2. “Không có mã nguồn” thực sự nghĩa là gì?

Trong Java, ứng dụng có thể gọi một thư viện phân phối dưới dạng `.jar` chứa các lớp `.class`. **Thiếu tập tin `.java` không tự động đồng nghĩa thiếu thông tin để phân tích**: bytecode vẫn cho biết nhiều lệnh, nhánh, lời gọi, kiểu và thao tác trên trường.

| Tình huống | Công cụ có thể quan sát gì? | Hướng phân tích phù hợp |
| --- | --- | --- |
| **Có source và bytecode** | AST, biểu tượng kiểu, lệnh JVM và metadata | Phân tích trực tiếp mã hoặc IR với mô hình thư viện cần thiết |
| **Không có source, có JAR chứa bytecode** | Lệnh `.class`, call site, CFG sau dựng lại, một phần thông tin debug | Phân tích bytecode; bổ sung summary cho API khó suy luận |
| **Chỉ có API/interface hoặc JAR khai báo, thiếu implementation** | Chữ ký, kiểu, annotation, hợp đồng tài liệu nếu có | Mô hình hóa hành vi có thể xảy ra; không suy từ chữ ký ra kết quả chắc chắn |
| **Native/JNI, lời gọi hệ thống hoặc dịch vụ từ xa** | Ranh giới Java, kiểu tham số, đôi khi wrapper Java | Mô hình tác dụng phụ, kết quả, lỗi và tương tác ngoài tiến trình |
| **Reflection, proxy hoặc framework tạo hành vi động** | Một phần lời gọi, cấu hình và kiểu; đích có thể chỉ biết khi chạy | Mô hình entry point/call target, cấu hình framework hoặc bổ sung luật |
| **JAR có bytecode nhưng bị loại khỏi classpath phân tích** | Có thể chỉ resolve được một phần hoặc không resolve được | Sửa cấu hình phân tích; không nhầm đây là giới hạn nội tại của Java |

Ví dụ, nếu dự án có `vendor-client.jar` nhưng không có `-sources.jar`, một công cụ phân tích bytecode vẫn **có thể** xem các phương thức Java đã được biên dịch. Tuy nhiên, nó có thể thiếu lời gọi động do reflection, phần JNI, cấu hình runtime, hành vi của dịch vụ HTTP và những phương thức được nạp muộn.

**Không có source** vì vậy là một tình trạng cung cấp mã; **không nhìn thấy hành vi** mới là thách thức chính cho phân tích liên phương thức. Hai tình trạng liên quan nhưng không đồng nhất.

## 3. Vì sao lời gọi liên phương thức cần mô hình hành vi?

Xét ví dụ Java có thư viện chỉ lộ interface:

```java
interface ExternalNormalizer {
    String normalize(String value);
}

final class AccountService {
    private final ExternalNormalizer normalizer;

    AccountService(ExternalNormalizer normalizer) {
        this.normalizer = normalizer;
    }

    boolean isAdmin(String role) {
        String normalized = normalizer.normalize(role);
        return "admin".equals(normalized);
    }
}
```

Tại call site `normalizer.normalize(role)`, chữ ký cho biết phương thức nhận `String` và trả `String`. **Nó không chứng minh**:

- Giá trị trả về có chắc chắn khác `null` hay không.
- Giá trị trả về có bằng đầu vào, viết thường, hoặc luôn khác `"admin"` hay không.
- Phương thức có thể ném ngoại lệ hoặc không trở về bình thường hay không.
- Implementation có thể đọc cấu hình, gửi log, thực hiện I/O hoặc làm thay đổi trạng thái khác hay không.
- Implementation nào thực sự được cung cấp bởi dependency injection.

Ở đây, `"admin".equals(normalized)` là cách so sánh chịu được trường hợp `normalized == null`; tuy vậy, từ tên phương thức `normalize` không thể suy ra chức năng xác thực hay phân quyền an toàn.

Phân tích chỉ trong một phương thức (*intraprocedural*) có thể xem giá trị trả về là **unknown**. Phân tích liên phương thức cần một trong hai cách: **mở và phân tích thân callee**, hoặc **dùng mô hình hành vi thay thế** đủ mạnh cho câu hỏi đang xét.

### 3.1. Dữ liệu không chỉ chảy qua return

Với phương thức `void update(List<String> names)`, việc không có giá trị trả về **không** chứng minh phương thức vô hại: nó có thể thêm/xóa phần tử, thay đổi đối tượng được tham chiếu, ném ngoại lệ, gọi API bên ngoài hoặc lưu thông tin vào trạng thái toàn cục.

Trên CFG của caller, lời gọi có thể có đường **tiếp tục bình thường** và những đường **thoát bất thường**. Trên đồ thị luồng dữ liệu, nó có thể tạo quan hệ giữa đối số, kết quả, heap và nguồn dữ liệu bên ngoài. Bỏ qua bất kỳ phần nào có thể làm kết luận sai.

## 4. Method summary: thay thân phương thức bằng quan hệ có kiểm soát

Một **method summary** không nhất thiết là “đoán trước kết quả” của phương thức. Nó mô tả **những hành vi mà phân tích cần biết**, ở một mức trừu tượng vừa đủ.

Có thể hình dung lời gọi:

```text
(args, heap_before, global_state)
     --[library method]-->
(return_value, heap_after, exception_or_normal_exit, effects)
```

Một summary có thể bao gồm:

| Thành phần | Câu hỏi mô hình cần trả lời | Ví dụ |
| --- | --- | --- |
| **Precondition** | Đầu vào nào được hợp đồng chấp nhận? | `arg != null`, `index >= 0` |
| **Return relation** | Kết quả phụ thuộc đầu vào ra sao? | `return = arg.trim()`, hoặc `return may be null` |
| **Heap effect** | Những đối tượng/trường nào có thể thay đổi? | `list` bị sắp xếp hoặc thêm phần tử |
| **Exception effect** | Có thể thoát bằng lỗi nào? | `IOException`, `SQLException`, unchecked exception |
| **Taint propagation** | Dữ liệu không tin cậy có thể chảy đến đâu? | `return` phụ thuộc dữ liệu ở tham số 0 |
| **Resource/typestate effect** | Tài nguyên chuyển sang trạng thái nào? | Luồng được mở, đóng, hoặc chuyển quyền sở hữu |
| **Call/side effects** | Có tạo tác động ngoài phương thức? | Gọi mạng, ghi tệp, xuất log, callback |

Tùy công cụ, summary được biểu diễn bằng annotation, quy tắc riêng, đặc tả API, cấu hình dạng query, tập stubs hoặc các cấu trúc nội bộ. **Bảng này mô tả nội dung logic**, không phải một định dạng cấu hình chung của Java.

### 4.1. Summary là một xấp xỉ theo thuộc tính cần kiểm tra

Không cần có một mô hình mô tả chính xác mọi hành vi thư viện cho mọi mục đích:

- Rule **nullness** quan tâm khi nào kết quả có thể `null`.
- Rule **taint/security** quan tâm nguồn dữ liệu, đường truyền và sink.
- Rule **resource leak** cần biết phương thức nào mở, đóng, chuyển giao quyền sở hữu.
- Rule **constant propagation** cần quan hệ giá trị giữa đối số và kết quả.
- Rule **kiến trúc** cần biết các cạnh phụ thuộc và lời gọi.

Một summary đủ cho nullness có thể hoàn toàn **chưa đủ** để chứng minh dữ liệu trả về đã an toàn cho SQL. Không được tự dùng “không null” như một loại sanitizer, hoặc “trả một `String`” như bằng chứng không có tác dụng phụ.

## 5. Ba cách xử lý một lời gọi không có thân được phân tích

### 5.1. Phân tích trực tiếp bytecode nếu có

Khi JAR chứa bytecode Java và cấu hình phân tích cho phép, có thể xây CFG, call graph và các dữ kiện luồng dữ liệu từ `.class`. Cách này giữ thông tin tốt hơn so với coi toàn bộ API là opaque, nhất là với logic thuần Java.

Tuy nhiên, bytecode không tự cho biết hành vi phía sau native call, service HTTP, môi trường triển khai, framework hoặc phép gọi phản xạ chưa resolve. Phân tích bytecode thường vẫn cần mô hình về JDK và thư viện phổ biến.

### 5.2. Dùng summary/hợp đồng được hỗ trợ

Nếu tài liệu và kiểm chứng cho thấy một API có quan hệ cụ thể, ta có thể biểu diễn quan hệ đó. Ví dụ, với `String.trim()`, phép gọi tạo một `String` trả về dựa trên nội dung chuỗi receiver; **nó không tự biến dữ liệu không tin cậy thành dữ liệu an toàn cho SQL**.

Một đặc tả giả định:

```text
METHOD: example.vendor.TextOps.transform(input: String) -> String
RETURN:
  may_be_null = true
  may_depend_on = input
EXCEPTION:
  may_throw = true
HEAP:
  mutable_reachable_state = unknown
TAINT:
  output_may_depend_on_untrusted_input = true
```

Đây là **mã giả diễn giải một mô hình bảo thủ**, không phải cú pháp thực thi của SpotBugs, CodeQL, Semgrep, SonarJava hoặc công cụ cụ thể. Với một API thực, phải kiểm chứng từng mệnh đề trước khi đưa vào model.

### 5.3. Dùng `unknown` hoặc `havoc` có chọn lọc

Khi không biết hành vi, một phép trừu tượng hóa bảo thủ có thể **quên** các kết luận không còn được bảo đảm:

```text
Trước lời gọi:
  list.size = 3
  state.flag = false

Sau lời gọi chưa có mô hình:
  return = UNKNOWN
  reachable_mutable_heap = UNKNOWN   (nếu thư viện có thể sửa)
  may_throw = UNKNOWN / possible
  global_effects = UNKNOWN          (trong phạm vi cần kiểm tra)
```

Thao tác nới lỏng kết quả như vậy thường được gọi là **havoc**. Nó tránh khẳng định sai “thư viện không thay đổi gì” khi thiếu chứng cứ.

**Quan trọng:** `return = UNKNOWN` đơn lẻ **chưa chắc bảo thủ** nếu thư viện còn có thể sửa heap, ném ngoại lệ, gọi callback hoặc truyền dữ liệu đến sink. Phạm vi havoc phải phù hợp với mô hình ngôn ngữ, quyền truy cập và thuộc tính đang chứng minh.

## 6. Xấp xỉ trên, xấp xỉ dưới và độ tin cậy của kết quả

Hãy coi `Behaviors(m)` là tập hành vi thực của một phương thức khi được gọi trong phạm vi đang xét. Một mô hình bảo thủ để **chứng minh không có lỗi** thường cần:

```text
Behaviors_real(m) ⊆ Behaviors_model(m)
```

Nghĩa là mô hình có thể **thêm khả năng** nhưng không được bỏ sót hành vi thật, theo các giả định và ranh giới đã công bố.

| Cách giả định | Tác động có thể có |
| --- | --- |
| **Mô hình quá hẹp**: giả định return luôn khác null hoặc không ném ngoại lệ | Có thể loại một đường lỗi thật → **false negative** |
| **Mô hình quá rộng**: mọi kết quả/heap đều unknown | Có thể thêm những đường không xảy ra → **false positive** |
| **Mô hình đúng theo hợp đồng đã kiểm chứng** | Giảm cảnh báo dư trong phạm vi hợp đồng |
| **Mô hình đã lỗi thời** sau cập nhật thư viện | Có thể sai theo cả hai hướng, tùy thay đổi API |

Mô hình “thư viện luôn trả về `null`” cũng không phải lựa chọn an toàn nếu thực tế có thể trả giá trị khác; mô hình muốn bao phủ hành vi phải giữ **đủ các khả năng**, không chọn một kết quả tùy ý.

### 6.1. Tính an toàn phụ thuộc tiền điều kiện

Một API có thể bảo đảm kết quả khác null **chỉ khi** tham số khác null hoặc cấu hình hợp lệ. Nếu summary quên tiền điều kiện, người dùng có thể áp dụng bảo đảm vào trường hợp không được hợp đồng bao phủ.

Mô hình tốt nêu rõ:

```text
IF precondition is established:
    apply documented postcondition
ELSE:
    follow modeled error/unknown behavior
```

Không nên xử lý “không đáp ứng tiền điều kiện” bằng cách âm thầm giả định nhánh đó không thể xảy ra, trừ khi analyzer có bằng chứng rằng caller đã bảo đảm tiền điều kiện.

## 7. Ví dụ Java 1: thiếu mô hình giá trị trả về và nullness

Giả sử dự án gọi một thư viện opaque:

```java
interface CustomerDirectory {
    String findDisplayName(long customerId);
}

final class GreetingService {
    private final CustomerDirectory directory;

    GreetingService(CustomerDirectory directory) {
        this.directory = directory;
    }

    String greeting(long id) {
        String name = directory.findDisplayName(id);
        return name.toUpperCase();
    }
}
```

Mã này **có thể ném `NullPointerException`** nếu `findDisplayName` trả `null`. Chữ ký `String` không ngăn Java trả về `null`. Nếu analyzer không thấy implementation và không có annotation/hợp đồng phù hợp, cách xử lý thận trọng là giữ **`MAYBE_NULL`**.

```text
Caller: greeting(id)
    |
    v
findDisplayName(id) -- mô hình trả về --> {null, nonnull}
    |
    v
name.toUpperCase()
    |
    +--> name == null: NPE
    +--> name != null: tiếp tục bình thường
```

Nếu tài liệu API chính thức và những điều kiện áp dụng chứng minh kết quả **luôn khác null**, có thể thêm summary `NONNULL` phù hợp. Nhưng nếu service có thể trả `null` khi không tìm thấy khách hàng, summary `NONNULL` sẽ **che lỗi**.

Một cách sửa trực tiếp, không phụ thuộc đặc tả của thư viện:

```java
String greeting(long id) {
    String name = directory.findDisplayName(id);
    if (name == null) {
        return "GUEST";
    }
    return name.toUpperCase(java.util.Locale.ROOT);
}
```

Đoạn mã sửa giải quyết nhánh `null`; nó **không** tự xử lý ngoại lệ khác do thư viện ném hoặc lỗi phân quyền khi truy xuất thông tin khách hàng.

## 8. Ví dụ Java 2: taint đi qua thư viện không có source

Xét đường dữ liệu từ một tham số người dùng đến truy vấn SQL:

```java
interface ExternalFormatter {
    String formatName(String input);
}

static void search(
        java.sql.Statement statement,
        ExternalFormatter formatter,
        String userInput) throws java.sql.SQLException {

    String formatted = formatter.formatName(userInput);
    String query =
            "SELECT id FROM users WHERE name = '" + formatted + "'";

    try (java.sql.ResultSet rows = statement.executeQuery(query)) {
        while (rows.next()) {
            // Xử lý kết quả
        }
    }
}
```

Giả sử `userInput` đến từ HTTP request và chưa được tin cậy. Analyzer có thể xét:

```mermaid
flowchart LR
    S["userInput: nguồn không tin cậy"]
    F["ExternalFormatter.formatName"]
    Q["Ghép chuỗi SQL"]
    K["Statement.executeQuery: sink"]
    S --> F --> Q --> K
```

**Vấn đề:** Khi không biết thân `formatName`, có được coi kết quả trả về là đã an toàn cho SQL không? **Không.** Tên `formatName` hay `sanitize` không đủ để kết luận nó là bộ làm sạch phù hợp với ngữ cảnh cú pháp SQL.

Mô hình taint bảo thủ có thể ghi:

```text
If input may be TAINTED:
    formatter.formatName(input) return may be TAINTED
```

Đây là quan hệ **có thể** truyền taint, không khẳng định mọi implementation đều truyền nguyên dữ liệu. Nếu thư viện thực sự chuyển đổi thành hằng an toàn, quy tắc có thể báo dư (*false positive*); cần xác minh hợp đồng và việc triển khai.

### 8.1. Không nên giải quyết bằng “tự công nhận sanitizer”

Tự thêm summary “`ExternalFormatter.formatName` luôn CLEAN” để làm mất cảnh báo có thể tạo **false negative** nếu implementation chỉ cắt khoảng trắng, đổi chữ hoa/chữ thường hoặc làm một phép định dạng không ngăn SQL injection.

Cách sửa đúng trọng tâm là **tham số hóa giá trị**:

```java
static void searchSafely(
        java.sql.Connection connection,
        ExternalFormatter formatter,
        String userInput) throws java.sql.SQLException {

    String formatted = formatter.formatName(userInput);
    String sql = "SELECT id FROM users WHERE name = ?";

    try (java.sql.PreparedStatement statement =
                 connection.prepareStatement(sql)) {
        statement.setString(1, formatted);
        try (java.sql.ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                // Xử lý kết quả
            }
        }
    }
}
```

`PreparedStatement` tham số hóa **giá trị**, nên đầu vào không bị nối trực tiếp vào cú pháp truy vấn trong ví dụ. Điều này không đồng nghĩa mọi giá trị đầu vào đều đúng nghiệp vụ hay đã được phân quyền; các định danh bảng/cột động vẫn cần cơ chế kiểm soát riêng.

### 8.2. Source, sink, sanitizer và summary là những khái niệm khác nhau

| Khái niệm | Vai trò |
| --- | --- |
| **Source** | Nơi dữ liệu không đáng tin hoặc nhạy cảm xuất hiện, ví dụ tham số HTTP |
| **Propagation summary** | Quan hệ truyền dữ liệu/taint giữa đối số, return và heap |
| **Sanitizer/model làm sạch** | Chỉ hợp lệ khi bảo đảm an toàn cho **đúng ngữ cảnh** sử dụng |
| **Sink** | Thao tác nhạy cảm, ví dụ thực thi SQL được tạo bằng nối chuỗi |
| **Barrier/parameterization** | Ranh giới an toàn cụ thể, như truyền giá trị qua API tham số hóa |

Không phải mọi phép biến đổi chuỗi đều là sanitizer, và không phải mọi hàm trả về hằng đều bảo đảm hệ thống không còn rủi ro bảo mật khác.

## 9. Ví dụ Java 3: tài nguyên, quyền sở hữu và trạng thái heap

Một lớp thư viện trả về tài nguyên:

```java
interface ExternalFileSource {
    java.io.InputStream open(String key) throws java.io.IOException;
}

static int firstByte(ExternalFileSource source, String key)
        throws java.io.IOException {
    java.io.InputStream input = source.open(key);
    return input.read();
}
```

Từ chữ ký, analyzer biết `open` có thể ném `IOException` được khai báo, nhưng chưa biết:

- Nó trả luồng khác null hay có thể trả `null`.
- Caller hay thư viện chịu trách nhiệm `close()`.
- Luồng có thể đã đóng sẵn hay còn mở.
- `read()` có thể trả `-1` khi hết dữ liệu hoặc ném lỗi I/O.

Nếu hợp đồng quy định caller **sở hữu và phải đóng** luồng trả về, một lời gọi không đóng có thể gây resource leak. Với hợp đồng đó, cách viết thích hợp là:

```java
static int firstByte(ExternalFileSource source, String key)
        throws java.io.IOException {
    try (java.io.InputStream input = source.open(key)) {
        return input.read();
    }
}
```

Nhưng `try-with-resources` ở đây giả định `open` trả về một `InputStream` có thể đọc; nếu API cho phép `null`, lời gọi `input.read()` vẫn có thể gây NPE. Nếu hợp đồng sở hữu **không** thuộc caller, việc đóng luồng cũng có thể vi phạm quy ước sử dụng. **Cần kiểm tra hợp đồng thật**, không suy từ việc phương thức tên `open`.

### 9.1. Typestate của tài nguyên

Một rule tài nguyên có thể dùng mô hình:

```text
state ∈ {UNOPENED, OPEN, CLOSED, UNKNOWN}
open():  UNOPENED -> OPEN     (theo hợp đồng cụ thể)
close(): OPEN -> CLOSED
read():  chỉ an toàn theo giao thức cho trạng thái thích hợp
```

Đây là khung **typestate trừu tượng**. Nhiều API có hành vi đóng lặp, chuyển giao quyền sở hữu, luồng không có tài nguyên hệ điều hành, hoặc ngoại lệ khi đóng khác nhau; một mô hình chính xác cần bám API thực.

Một phương thức thư viện `consume(input)` có thể đọc, đóng, lưu giữ tham chiếu hoặc chuyển quyền sở hữu. Nếu không biết tác dụng, chỉ xem return là `void` rồi giữ trạng thái `OPEN` sẽ có thể không an toàn.

## 10. Phân tích heap và alias khi thư viện thay đổi đối tượng

Xét:

```java
interface ExternalMutator {
    void update(java.util.List<String> items);
}

static int sizeAfterUpdate(
        ExternalMutator mutator,
        java.util.List<String> values) {

    int before = values.size();
    mutator.update(values);
    int after = values.size();
    return after - before;
}
```

Một mô hình sai có thể kết luận `after == before` chỉ vì phương thức thư viện trả `void`. Nhưng implementation có thể thay đổi danh sách, kể cả thêm/xóa phần tử. Nếu `values` là một `List` có thể sửa, không có hợp đồng rằng `update` là pure, analyzer nên **không giữ kết luận `size` bất biến** qua lời gọi.

### 10.1. Alias làm hiệu ứng lan xa hơn

```java
java.util.List<String> first = new java.util.ArrayList<>();
java.util.List<String> second = first;
mutator.update(first);
int count = second.size();
```

`first` và `second` trỏ cùng một đối tượng. Nếu thư viện thay đổi nội dung qua `first`, `second.size()` cũng quan sát thay đổi đó. Một summary chỉ nêu tên biến `first` mà không xét **alias/points-to** có thể bỏ sót đường ảnh hưởng.

Khi chưa có mô hình heap chính xác, analyzer có thể cần **havoc các phần trạng thái mutable mà thư viện được phép chạm tới** theo ràng buộc Java và thông tin points-to, thay vì xóa sạch mọi thông tin trong ứng dụng. Havoc quá rộng gây nhiễu; havoc quá hẹp dễ tạo kết luận sai.

### 10.2. Những hiệu ứng khó thấy trong source

Thư viện cũng có thể:

- Lưu tham chiếu vào trường static hoặc đối tượng khác để xử lý sau.
- Gọi callback do ứng dụng cung cấp và khiến mã ứng dụng chạy lại.
- Đọc/ghi dữ liệu ngoài tiến trình, log hoặc gửi telemetry.
- Tạo tác vụ bất đồng bộ chạy sau khi lời gọi đã trả về.
- Thay đổi trạng thái qua reflection hoặc native method.

Vì vậy, mô hình tác dụng phụ thường cần phân biệt **trạng thái hiện tại**, **trạng thái toàn cục**, **heap có thể đạt tới** và **tác động bất đồng bộ**. Không phải công cụ phân tích tĩnh nào cũng bao phủ các yếu tố này.

## 11. Call graph: thư viện opaque có thể gây thiếu hoặc thừa cạnh

Trong Java, gọi qua interface hoặc override không xác định toàn bộ đích thực thi chỉ bằng chữ ký. Ví dụ:

```java
interface Plugin {
    void run();
}

static void execute(Plugin plugin) {
    plugin.run();
}
```

Để dựng **call graph**, analyzer có thể dùng class hierarchy, thông tin lớp được khởi tạo, points-to analysis và dữ liệu framework. Nếu implementation nằm trong JAR không đưa vào classpath, được nạp động hoặc tạo bằng proxy, **đồ thị lời gọi có thể thiếu những đích thực**.

Sự thiếu hụt này ảnh hưởng các rule liên phương thức:

- **Bảo mật:** không nối được đường từ HTTP controller tới một sink trong thư viện.
- **Nullness:** bỏ qua phương thức có thể trả null.
- **Tài nguyên:** không nhìn thấy callback đóng/mở tài nguyên.
- **Kiến trúc:** không thấy cạnh phụ thuộc động.

Ở chiều ngược lại, phân tích kiểu bảo thủ có thể thêm nhiều đích gọi không thực sự nhận đối tượng tại runtime, khiến trace cảnh báo đi qua một callee bất khả thi.

```mermaid
flowchart TD
    A["Application caller"] --> I["Interface method"]
    I -.->|đích khả dĩ 1| B["Implementation A"]
    I -.->|đích khả dĩ 2| C["Implementation B"]
    I -.->|còn thiếu mô hình?| D["Dynamic proxy / external code"]
```

Sơ đồ minh họa các đích khả dĩ; việc có những cạnh này trong **báo cáo thực tế** phụ thuộc thuật toán và phạm vi phân tích. Không nên coi một cạnh là bằng chứng chắc chắn implementation đó đã chạy.

### 11.1. Closed-world và open-world

Nếu analyzer giả định đã biết **toàn bộ** implementation (*closed-world assumption*), nó có thể thu hẹp đích gọi tốt hơn. Nhưng với plugin, ứng dụng mở rộng qua reflection hoặc lớp được nạp sau, giả định này có thể không đúng.

Trong bối cảnh *open-world*, các implementation chưa biết vẫn có thể xuất hiện. Một mô hình an toàn theo giả định ấy thường phải bảo lưu khả năng có **đích không quan sát được**, thay vì kết luận tập implementation hiện tại là đầy đủ.

## 12. Thiết kế summary trên thực tế: quy trình năm bước

**Bước 1 — Xác định thuộc tính cần chứng minh.** Hãy nói rõ rule cần biết nullness, taint, typestate, số học, side effect hay những đường gọi. Tránh cố dựng một mô hình chi tiết mọi thứ khi không có yêu cầu.

**Bước 2 — Thu thập bằng chứng được phép dùng.** Có thể dùng JAR/bytecode đã sẵn trong classpath, chữ ký public API, annotation có ngữ nghĩa được xác nhận, tài liệu phiên bản đúng và test của thư viện nếu có. **Không suy hành vi chỉ từ tên phương thức**.

**Bước 3 — Viết hợp đồng và ranh giới.** Nêu rõ điều kiện caller phải đáp ứng, kết quả có thể trả, ngoại lệ, đối tượng có thể thay đổi và quan hệ source/sink. Xác định phần nào còn unknown.

**Bước 4 — Chọn trừu tượng hóa an toàn.** Với thuộc tính may-analysis, giữ các hành vi có thể xảy ra. Dùng `UNKNOWN` hoặc havoc cho phần chưa thể xác định; có thể áp dụng mô hình chính xác hơn khi có chứng cứ.

**Bước 5 — Kiểm chứng theo phiên bản và kịch bản.** Tạo test cho điều kiện biên, `null`, ngoại lệ, mutation, vòng đời tài nguyên và luồng dữ liệu. Đối chiếu summary với chính thư viện ở **phiên bản đang chạy**. Khi nâng phiên bản, xem lại mô hình.

### 12.1. Mẫu tài liệu summary minh họa

```text
Library: ExampleClient (version: phiên bản được kiểm tra)
Method: fetch(String key) -> Response
Property being analyzed: nullness + exceptions + taint

Preconditions:
  key != null  [chỉ khi đã được tài liệu/hợp đồng xác nhận]

Normal return:
  response may be null?  [cần xác minh]
  response.body may depend on key?  [cần xác minh]

Exceptional exit:
  checked/unchecked failures  [cần mô hình tương ứng]

Heap/global effects:
  network access, cache writes  [nếu đã có bằng chứng]

Evidence:
  versioned API contract / bytecode / tests

Unknowns:
  implementation behind remote service
```

Đây là **mẫu ghi chép phục vụ review** chứ không phải file cấu hình có thể chạy trực tiếp. Các nội dung trong ngoặc vuông là mục cần kiểm chứng, **không phải sự thật được khẳng định về một thư viện có thật**.

### 12.2. Kiểm thử mô hình không giống chứng minh mô hình

Một unit test có thể cho thấy phương thức trả khác null với vài đầu vào. Nó **không chứng minh** mọi đầu vào và môi trường đều như vậy. Có thể tăng độ tin cậy bằng property-based test, fuzzing, xem bytecode và đối chiếu tài liệu, nhưng phải phân biệt **bằng chứng thực nghiệm** với **bảo đảm của hợp đồng đã được kiểm tra**.

Khi mô hình trở thành cơ sở **loại một cảnh báo bảo mật**, yêu cầu về bằng chứng nên cao hơn so với một mô hình chỉ nhằm ưu tiên vị trí review.

## 13. Mô hình thay thế và diễn giải trừu tượng

Trên CFG/call graph, phân tích luồng dữ liệu thường cập nhật trạng thái trừu tượng:

```text
IN[call_site] = trạng thái trước lời gọi
OUT[call_site] = SUMMARY(callee, IN[call_site])
```

Nếu có nhiều callee khả dĩ, kết quả phải bao phủ các khả năng phù hợp:

```text
OUT = JOIN(
  SUMMARY(implementation_A, IN),
  SUMMARY(implementation_B, IN),
  SUMMARY(unknown_target, IN)  // nếu có thể xuất hiện
)
```

**Join** và hàm truyền phải phù hợp miền trừu tượng đang dùng. Ví dụ trong nullness, một implementation trả `NONNULL` và implementation khác có thể trả `NULL` thường cho kết quả `MAYBE_NULL`.

Trong taint analysis, việc một target có thể giữ taint đòi trạng thái gộp giữ khả năng `TAINTED`. Với typestate, hai đường gọi có thể dẫn tới trạng thái `OPEN` và `CLOSED`; khi hợp, analyzer cần biểu diễn **cả hai** thay vì chọn một trạng thái tùy ý.

### 13.1. Summary giúp giảm chi phí phân tích liên thủ tục

Thay vì mở toàn bộ CFG của cùng một phương thức ở mọi call site, analyzer có thể:

- Tính summary một lần rồi dùng lại khi đáp ứng điều kiện áp dụng.
- Dùng summary khác nhau theo ngữ cảnh gọi (*context sensitivity*) nếu cần phân biệt đầu vào.
- Lưu cache theo phiên bản bytecode, classpath, profile quy tắc hoặc các khóa tương ứng.

Tuy nhiên, một summary dùng lại không đúng ngữ cảnh có thể trộn các trạng thái độc lập, tạo false positive. Một summary được **tái sử dụng nhầm** sau khi thay đổi JAR hoặc cấu hình có thể mất an toàn.

### 13.2. Đệ quy và vòng lặp trong thư viện

Khi phân tích thân một thư viện có đệ quy hoặc vòng lặp, summary cũng có thể cần tính tới **điểm cố định**. Nếu thân không có hoặc không được phép phân tích, mô hình thay thế cung cấp ranh giới trừu tượng; đó **không phải** bằng chứng thư viện không thể lặp hoặc không ném ngoại lệ.

Một summary tốt giúp tiết kiệm chi phí, nhưng vẫn phải mô hình đủ hành vi để không che mất đường lỗi liên quan.

## 14. Khi nào dùng loại mô hình nào?

| Tình huống thực tế | Cách ưu tiên | Rủi ro cần lưu ý |
| --- | --- | --- |
| JAR có bytecode, không có source | Phân tích bytecode với classpath đầy đủ | Reflection, native và tài nguyên ngoài quy trình |
| Chỉ có interface, implementation trong plugin | Kiểm tra khả năng resolve target; thêm summary bảo thủ | Bỏ sót dynamic dispatch, assume closed-world sai |
| API chuẩn có hợp đồng đáng tin | Dùng model/hợp đồng theo phiên bản | Annotation hoặc tài liệu không bao phủ mọi trường hợp |
| Native/JNI hoặc RPC | Mô hình return, ngoại lệ, trạng thái ngoài và taint | Thế giới ngoài có thể thay đổi độc lập |
| Thư viện bảo mật có sanitizer được kiểm chứng | Mô hình theo **đúng sink và ngữ cảnh** | Tự công nhận sanitizer gây false negative |
| Tài nguyên có vòng đời phức tạp | Typestate/ownership summary | Hiểu sai ai chịu trách nhiệm close |
| Hoàn toàn thiếu thông tin hành vi | Unknown/havoc có phạm vi hợp lý | Nhiều false positive; không được coi là no-op |

Nguyên tắc: **khôi phục hành vi quan sát được trước khi thay bằng giả định**; phần không biết nên được đánh dấu rõ ràng, đặc biệt với phân tích an toàn và bảo mật.

## 15. Đọc cảnh báo từ IDE, build và CI

Một cảnh báo giả định:

```text
Rule: possible-null-dereference
Location: GreetingService.greeting
Call: CustomerDirectory.findDisplayName
Return model: MAYBE_NULL (implementation unavailable)
Sink: name.toUpperCase()
Analysis scope: application source + declared dependencies
Library model version: 2
```

Để đọc đúng cảnh báo:

1. **Nhận diện bằng chứng:** `MAYBE_NULL` do thư viện thực sự cho phép null, hay do analyzer dùng `UNKNOWN` khi thiếu implementation?
2. **Xác định dữ liệu hiện có:** JAR của thư viện có bytecode không? Phân tích đã đọc bytecode đó chưa, hay mới chỉ biết interface?
3. **Đối chiếu hợp đồng API:** `null` được cho phép hay không, có annotation và điều kiện gọi nào áp dụng?
4. **Xem đường đi:** Có guard trước `toUpperCase` không? Lời gọi có thể ném exception, callback, hoặc thay đổi trạng thái liên quan?
5. **Kiểm tra model:** Summary có đúng tên phương thức, overload, kiểu, phiên bản JAR, framework và phạm vi rule không?
6. **Xác minh bằng test/review:** Thử các trường hợp biên; nếu có bằng chứng null là hợp lệ, sửa caller; nếu báo dư, ghi rõ lý do model hoặc suppression.
7. **Kiểm tra CI:** Có job nào fail, skip, timeout, thiếu classpath, tắt rule, bỏ module hoặc lọc cảnh báo không?

### 15.1. Kết quả “0 cảnh báo” không chứng minh thư viện an toàn

```text
Application: analyzed
Vendor JAR: unresolved
External call model: returns unknown, effects omitted
Findings: 0
```

Ví dụ này **không đủ** để kết luận không còn lỗi. Nếu `effects omitted` nghĩa là bỏ qua tác dụng phụ hoặc không theo dõi dữ liệu qua thư viện, việc không có finding có thể bắt nguồn từ **lỗ hổng trong mô hình** chứ không phải sự an toàn của chương trình.

Trong một pipeline đáng tin cậy, những module thiếu phân tích, lời gọi không resolve được, summary chưa được xác minh và giới hạn tài nguyên nên được ghi nhận, theo dõi hoặc báo riêng.

## 16. Bài tập thực hành có đáp án

### Bài A — Source hay bytecode?

Bạn nhận một `vendor-sdk.jar` chỉ có các tập tin `.class`, không có source đính kèm.

**Câu hỏi:** Có phải công cụ phân tích tĩnh hoàn toàn không thể xem các nhánh bên trong SDK không? Bằng chứng nào cần kiểm tra?

**Đáp án:** Không. Nhiều công cụ có thể dựng cấu trúc từ bytecode. Cần kiểm tra SDK thực sự chứa implementation Java, công cụ có hỗ trợ phân tích bytecode, JAR có trong classpath và phương thức liên quan có bị native/reflection/remote call chi phối hay không. Thiếu source **không tự động** đồng nghĩa thiếu thân phương thức.

### Bài B — Kết quả null của thư viện opaque

```java
interface Library {
    String lookup(int id);
}

static int length(Library lib, int id) {
    return lib.lookup(id).length();
}
```

**Câu hỏi:** Nếu chỉ biết chữ ký `String lookup(int)`, có thể loại cảnh báo null dereference không? Sửa caller thế nào?

**Đáp án:** Không thể dựa vào chữ ký để loại. Một implementation Java có thể trả `null`. Cần hợp đồng đáng tin hoặc guard:

```java
static int length(Library lib, int id) {
    String result = lib.lookup(id);
    return result == null ? 0 : result.length();
}
```

Cách sửa minh họa chọn trả 0 khi không tìm thấy; việc chọn 0, ném exception hay xử lý khác là **quyết định nghiệp vụ**, cần phù hợp yêu cầu thực tế.

### Bài C — Void không có nghĩa không đổi trạng thái

```java
interface Plugin {
    void modify(java.util.List<String> values);
}
```

**Câu hỏi:** Có thể giữ nguyên kết luận `values.size() == 2` sau `plugin.modify(values)` nếu không biết implementation không?

**Đáp án:** Không. Plugin có thể thêm/xóa phần tử; cần mô hình heap effect hoặc quên thuộc tính `size` mà lời gọi có thể thay đổi. Chỉ giữ `size == 2` khi có hợp đồng đã kiểm chứng và các điều kiện áp dụng phù hợp.

### Bài D — Truyền taint qua hàm tên “sanitize”

```java
interface Sanitizer {
    String sanitize(String input);
}
```

**Câu hỏi:** Có nên tự đánh dấu `sanitize()` là sanitizer an toàn cho SQL chỉ dựa vào tên phương thức?

**Đáp án:** Không. Cần biết nó làm sạch trong **ngữ cảnh nào**, xử lý tất cả ký tự/tình huống liên quan ra sao và hợp đồng có phù hợp sink không. Khi không biết, vẫn giữ khả năng taint truyền qua return. Với giá trị đưa vào SQL, dùng `PreparedStatement` tham số hóa thay vì tự dựa vào một phép định dạng tên không rõ ngữ nghĩa.

### Bài E — Một call site, nhiều đích

Giả sử `PaymentHandler.handle()` có hai implementation: `LocalHandler` trả kết quả khác null; `RemoteHandler` có thể trả null.

**Câu hỏi:** Trong một call graph mà cả hai implementation đều là đích khả dĩ, miền nullness tại caller sau lời gọi là gì?

**Đáp án:** **`MAYBE_NULL`**, vì phải hợp khả năng từ cả hai. Chỉ thu về `NONNULL` khi có bằng chứng receiver không thể là `RemoteHandler` tại call site đó hoặc summary của nó được kiểm chứng phù hợp.

### Bài F — Thiết kế kế hoạch xử lý mô hình lỗi thời

Một phiên bản thư viện mới thay đổi hợp đồng: phương thức trước đây luôn trả danh sách rỗng khi không có kết quả, nay có thể trả `null`. CI vẫn dùng summary cũ và báo 0 finding.

**Câu hỏi:** Rủi ro chính và các bước khắc phục là gì?

**Đáp án:** Summary cũ quá hẹp có thể dẫn tới **false negative**. Cần liên kết mô hình với phiên bản dependency, cập nhật `return = MAYBE_NULL`, chạy lại phân tích, kiểm tra caller dereference và thêm test cho đường không có kết quả. Tài liệu “0 warning” cũ không chứng minh an toàn sau khi hành vi thư viện thay đổi.

### Bài G — Tự lập summary tối thiểu

Chọn một API thư viện thật trong dự án (không nhất thiết có source) và tạo bảng với các cột: **input**, **return relation**, **nullness**, **exceptions**, **heap effects**, **taint flow**, **evidence/version**, **unknowns**. Sau đó trả lời:

1. Mệnh đề nào dựa trên tài liệu/hợp đồng?
2. Mệnh đề nào mới chỉ được test trên vài đầu vào?
3. Mệnh đề nào phải giữ `UNKNOWN` hoặc havoc?
4. Nếu một mô hình quá hẹp, finding nào có thể bị bỏ sót?
5. Làm thế nào đưa kiểm tra mô hình vào vòng review dependency và CI?

**Tiêu chí tự đánh giá:** Summary được xem là có căn cứ khi phân biệt rõ **bằng chứng**, **giả định**, **phạm vi**, **phiên bản** và **khả năng chưa biết**. Không tự chuyển unknown thành kết luận an toàn.

## 17. Ghi nhớ

- **Thiếu source không đồng nghĩa thiếu bytecode**: JAR có `.class` vẫn có thể được phân tích; native, RPC, reflection và implementation không hiện diện mới gây những vùng hành vi opaque.
- **Method summary** thay thân phương thức bằng quan hệ về **đối số, return, heap, ngoại lệ, taint, typestate và tác dụng phụ**, ở mức cần thiết cho rule.
- Khi thiếu thông tin, **unknown/havoc bảo thủ** thường tốt hơn giả định **pure/no-op/non-null/sanitized** không có chứng cứ; nhưng mô hình quá rộng có thể tăng false positive.
- **Mô hình phải bao phủ hành vi thực trong phạm vi giả định** nếu được dùng để chứng minh an toàn. Mô hình quá hẹp, thiếu callee, hoặc summary lỗi thời có thể tạo false negative.
- Mỗi loại phân tích cần một summary phù hợp: **nullness khác taint; taint khác quyền sở hữu tài nguyên; return khác hiệu ứng lên heap**.
- Khi tích hợp Java static analysis vào **IDE, build và CI**, kiểm tra bytecode/classpath, phiên bản thư viện, mức bao phủ, trạng thái job và xuất xứ của model trước khi kết luận từ một warning hoặc kết quả không có warning.

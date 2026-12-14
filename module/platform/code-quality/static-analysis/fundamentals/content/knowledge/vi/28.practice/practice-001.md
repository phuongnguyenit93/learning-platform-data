# Phân loại một tập ví dụ thành lỗi cú pháp, lỗi kiểu, lỗi hành vi và vi phạm quy ước

## 1. Mục tiêu của bài thực hành

Trong một lần review dự án Java, bạn nhận được nhiều nhận xét:

```text
';' expected
incompatible types: String cannot be converted to int
Possible NullPointerException
The loop skips the last element
Class name should use UpperCamelCase
The resource is never closed
```

Tất cả đều có thể xuất hiện trong quy trình xây dựng phần mềm, nhưng **chúng không cùng một loại vấn đề**. Có lỗi khiến source không parse được, có lỗi vi phạm hệ thống kiểu và làm compilation thất bại, có lỗi chỉ lộ ra khi chương trình chạy hoặc trả kết quả sai, và có cảnh báo về quy ước giúp code dễ đọc/dễ bảo trì nhưng không nhất thiết làm chương trình sai.

Nếu phân loại nhầm, nhóm có thể sửa sai chỗ: cố chạy test cho một file còn lỗi cú pháp, tìm bug runtime trong khi compiler đã chỉ ra kiểu không tương thích, hoặc chặn release vì một quy ước đặt tên không liên quan đến hành vi. Ngược lại, nếu coi lỗi hành vi là “chỉ là style”, defect có thể lọt vào production.

Bài **“Phân loại một tập ví dụ thành lỗi cú pháp, lỗi kiểu, lỗi hành vi và vi phạm quy ước”** thuộc chương **Thực hành tổng hợp** của học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Học phần nghiên cứu phân tích tĩnh mã nguồn và bytecode Java, luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, quy tắc phát hiện lỗi và nguy cơ bảo mật, đọc cảnh báo, nhận diện false positive và đưa công cụ phân tích vào build, IDE, CI. Bài này là bài thực hành tổng hợp: người học quan sát code/diagnostic, phân loại theo bằng chứng, xác định giai đoạn phát hiện và giải thích mức độ ảnh hưởng.

Sau bài thực hành, bạn có thể:

1. Phân biệt **lỗi cú pháp**, **lỗi kiểu**, **lỗi hành vi** và **vi phạm quy ước** trong Java.
2. Phân biệt lỗi compile-time với lỗi runtime và lỗi chỉ có thể phát hiện bằng review/static analysis.
3. Phân loại một ví dụ theo **nguyên nhân chính**, đồng thời ghi nhận các thuộc tính phụ khi một ví dụ có nhiều vấn đề.
4. Giải thích compiler, type checker, test, analyzer và reviewer có thể phát hiện điều gì.
5. Không nhầm một warning với một defect đã được chứng minh hoặc một convention violation với lỗi chức năng.
6. Đưa ra cách sửa nhỏ nhất nhưng giữ đúng contract và yêu cầu nghiệp vụ.
7. Tạo test dương/âm để xác minh lỗi hành vi và tránh false positives.
8. Đọc một tập diagnostics, gom các kết quả trùng root cause và ưu tiên xử lý.

## 2. Bốn nhóm cần phân biệt

| Nhóm | Bản chất | Khi nào thường phát hiện? | Hậu quả điển hình |
| --- | --- | --- | --- |
| **Lỗi cú pháp (syntax error)** | Cấu trúc token/grammar không hợp lệ theo Java language grammar | Parser/compiler khi parse source | Không tạo được AST hợp lệ cho đoạn mã |
| **Lỗi kiểu (type error)** | Expression, biến, lời gọi hoặc phép chuyển đổi không thỏa quy tắc kiểu/kiểm tra compile-time | Compiler, type checker, annotation processor hoặc checker chuyên biệt | Không biên dịch được hoặc vi phạm contract kiểu được kiểm tra |
| **Lỗi hành vi (behavioral defect)** | Chương trình chạy nhưng làm sai yêu cầu, ném exception ngoài ý muốn, vi phạm invariant hoặc tạo rủi ro | Test, review, static analysis, runtime monitoring hoặc phân tích bảo mật | Kết quả sai, crash, rò rỉ tài nguyên, lỗ hổng |
| **Vi phạm quy ước (convention violation)** | Không tuân thủ quy tắc đặt tên, format, tổ chức code hoặc style đã thống nhất | Formatter, linter, IDE inspection, review | Giảm tính nhất quán/khả năng đọc; thường không tự làm đổi kết quả chạy |

### 2.1. Lỗi cú pháp

Java source phải tuân theo grammar. Ví dụ:

```java
int count = 3
System.out.println(count);
```

Thiếu dấu chấm phẩy sau khai báo. Parser có thể báo `';' expected` ở dòng tiếp theo. Vị trí diagnostic đôi khi nằm **sau token thực sự gây lỗi**, vì parser chỉ nhận ra cấu trúc không thể tiếp tục khi đọc token kế tiếp.

Lỗi cú pháp không đồng nghĩa lỗi logic. Khi source chưa parse được, chưa thể suy luận đầy đủ luồng điều khiển và hành vi của chương trình từ đoạn code đó.

### 2.2. Lỗi kiểu

Source có thể đúng grammar nhưng sai kiểu:

```java
int quantity = "five";
```

Đây là cú pháp Java hợp lệ về hình thức, nhưng giá trị `String` không thể gán trực tiếp cho biến `int`. Compiler báo lỗi kiểu như `incompatible types`.

### 2.3. Lỗi hành vi

Code có thể biên dịch thành công nhưng sai kết quả:

```java
for (int i = 0; i <= items.length; i++) {
    process(items[i]);
}
```

Điều kiện `i <= items.length` cho phép truy cập index bằng `length`, vượt phạm vi array. Đây là lỗi hành vi có thể dẫn tới `ArrayIndexOutOfBoundsException`.

### 2.4. Vi phạm quy ước

```java
public class customer_service {
    private static final int max_retry = 3;
}
```

Tên class và constant không theo quy ước đặt tên phổ biến của Java. Source vẫn có thể compile và chạy; đây thường là convention violation, trừ khi dự án có policy hoặc generator phụ thuộc chính xác tên đó.

## 3. Phân loại theo nguyên nhân, không chỉ theo thông điệp

Một diagnostic có thể dùng từ “error”, “warning”, “critical” hoặc “violation”. Các từ này **không đủ để xác định nhóm**.

Hãy tự hỏi theo thứ tự:

1. **Parser có đọc được cấu trúc source không?** Nếu không, xem xét lỗi cú pháp.
2. **Các expression, assignment, argument, return và generic types có thỏa quy tắc kiểu không?** Nếu không, xem xét lỗi kiểu.
3. **Code có thể compile nhưng vi phạm kết quả, invariant, lifecycle, security hoặc exception contract không?** Nếu có, xem xét lỗi hành vi.
4. **Vấn đề chỉ liên quan tên, format, bố cục, tài liệu hoặc style?** Nếu có, xem xét convention violation.
5. **Có đủ bằng chứng không?** Nếu chưa đủ, đánh dấu possible/unknown và nêu điều kiện cần xác minh.

### Một ví dụ có nhiều nhãn

```java
public class account_service {
    public int balance(String amount) {
        return Integer.parseInt(amount);
    }
}
```

Nếu chỉ xét code trên:

- `account_service` vi phạm convention đặt tên class nếu policy yêu cầu UpperCamelCase.
- `Integer.parseInt(amount)` có thể ném `NumberFormatException` khi input không phải số; đây là rủi ro hành vi phụ thuộc input/contract.
- Chữ ký method và expression vẫn hợp lệ về cú pháp, kiểu.

Không nên nói toàn bộ method “sai cú pháp” chỉ vì class name không theo style. Hãy gắn nhãn **từng finding** vào đúng expression hoặc symbol.

## 4. Quy trình làm bài: từ source đến kết luận

Sử dụng quy trình sáu bước:

```text
1. Đọc context và yêu cầu
          |
          v
2. Kiểm tra parse / grammar
          |
          v
3. Kiểm tra kiểu / compile-time contracts
          |
          v
4. Phân tích đường chạy, dữ liệu và side effects
          |
          v
5. Đối chiếu conventions / project policy
          |
          v
6. Ghi nhãn, bằng chứng, cách sửa và test
```

**Thứ tự này giúp tránh chẩn đoán sai tầng.** Nếu source không parse được, xử lý lỗi cú pháp trước. Sau khi parse được, giải quyết type errors để có chương trình có thể compile. Sau đó mới đánh giá hành vi trên các đường chạy. Cuối cùng, áp dụng conventions theo policy.

Một tool có thể báo nhiều loại vấn đề trong một lần chạy, nhưng kết quả phân loại cần dựa trên bản chất từng vấn đề, không phụ thuộc thứ tự hiển thị của dashboard.

## 5. Cách ghi một phiếu phân loại

Với mỗi ví dụ, ghi:

```text
ID:
Snippet / location:
Primary category:
Secondary category (if any):
Evidence:
Detection stage:
Impact:
Confidence:
Suggested correction:
Regression test / verification:
```

Ví dụ:

```text
ID: BEH-01
Location: items[i]
Primary category: Behavioral defect
Secondary category: None
Evidence: Loop condition permits i == items.length
Detection stage: Static analysis / review / runtime test
Impact: ArrayIndexOutOfBoundsException on final iteration
Confidence: High
Correction: Use i < items.length
Verification: Test empty, one-element and multi-element arrays
```

Đây là mẫu phiếu do bài học đề xuất, không phải schema bắt buộc của analyzer.

## 6. Bộ ví dụ A — Lỗi cú pháp

Với mỗi đoạn, hãy xác định token/cấu trúc sai và giải thích vì sao parser không thể hiểu theo grammar Java.

### A1. Thiếu dấu chấm phẩy

```java
class SyntaxA1 {
    void run() {
        int total = 10
        System.out.println(total);
    }
}
```

**Phân loại:** Lỗi cú pháp.

**Bằng chứng:** Khai báo local variable cần kết thúc bằng `;`. Diagnostic có thể được hiển thị tại dòng `System.out.println` dù token bị thiếu ở cuối dòng trước.

**Cách sửa:**

```java
int total = 10;
```

### A2. Chuỗi ký tự không đóng

```java
class SyntaxA2 {
    String message() {
        return "analysis started;
    }
}
```

**Phân loại:** Lỗi cú pháp.

**Bằng chứng:** String literal mở bằng dấu `"` nhưng không có dấu đóng trước cuối dòng.

**Cách sửa:** Đóng literal đúng vị trí:

```java
return "analysis started";
```

### A3. Dùng dấu ngoặc sai cấu trúc

```java
class SyntaxA3 {
    void check(boolean enabled) {
        if (enabled {
            System.out.println("enabled");
        }
    }
}
```

**Phân loại:** Lỗi cú pháp.

**Bằng chứng:** Điều kiện `if` cần đóng `)` trước block `{`.

### A4. Khai báo lambda sai grammar

```java
import java.util.function.Predicate;

class SyntaxA4 {
    Predicate<String> nonEmpty = value -> {
        return !value.isEmpty()
    };
}
```

**Phân loại:** Lỗi cú pháp.

**Bằng chứng:** Thiếu `;` sau câu lệnh `return` trong block lambda.

### A5. Dấu phẩy thay cho dấu chấm phẩy

```java
class SyntaxA5 {
    void run() {
        int first = 1, int second = 2;
    }
}
```

**Phân loại:** Lỗi cú pháp.

**Bằng chứng:** Trong cùng một local variable declaration, kiểu được khai báo một lần rồi đến các declarator; không lặp từ khóa `int` sau dấu phẩy. Có thể viết thành hai khai báo riêng hoặc `int first = 1, second = 2;`.


## 7. Bộ ví dụ B — Lỗi kiểu

Các đoạn dưới đây có cấu trúc grammar hợp lệ. Vấn đề nằm ở quan hệ kiểu, generic, invocation hoặc compile-time contract.

### B1. Gán sai kiểu

```java
class TypeB1 {
    void run() {
        int quantity = "12";
    }
}
```

**Phân loại:** Lỗi kiểu.

**Bằng chứng:** `String` không thể gán trực tiếp cho `int`.

**Cách sửa:** Nếu dữ liệu là text cần parse:

```java
int quantity = Integer.parseInt("12");
```

Việc parse có thể ném `NumberFormatException` nếu input không hợp lệ. Sửa lỗi kiểu không tự giải quyết toàn bộ lỗi hành vi; vẫn phải xác định contract của input.

### B2. Truyền argument sai kiểu

```java
class TypeB2 {
    static int lengthOf(String value) {
        return value.length();
    }

    public static void main(String[] args) {
        int result = lengthOf(42);
    }
}
```

**Phân loại:** Lỗi kiểu.

**Bằng chứng:** Method nhận `String`, nhưng caller truyền `int`.

### B3. Generic type không tương thích

```java
import java.util.ArrayList;
import java.util.List;

class TypeB3 {
    void run() {
        List<String> names = new ArrayList<Integer>();
    }
}
```

**Phân loại:** Lỗi kiểu.

**Bằng chứng:** `List<String>` và `ArrayList<Integer>` không tương thích; generic types invariant trong trường hợp này.

### B4. Return type không phù hợp

```java
class TypeB4 {
    int findCount() {
        return "many";
    }
}
```

**Phân loại:** Lỗi kiểu.

**Bằng chứng:** Method khai báo trả `int`, nhưng expression trả về là `String`.

### B5. Gọi method không tồn tại với receiver type

```java
class TypeB5 {
    void run() {
        String name = "Java";
        name.add("!");
    }
}
```

**Phân loại:** Lỗi kiểu/compile-time symbol resolution.

**Bằng chứng:** Kiểu `String` không có method instance `add(String)`. Cú pháp invocation hợp lệ, nhưng không resolve được method phù hợp.

### B6. Checked exception không được xử lý

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

class TypeB6 {
    String read(Path path) {
        return Files.readString(path);
    }
}
```

**Phân loại:** Lỗi compile-time về checked exception handling (thuộc nhóm lỗi kiểu/kiểm tra tĩnh trong bài thực hành).

**Bằng chứng:** `Files.readString` khai báo ném `IOException`, nhưng method không catch và cũng không khai báo `throws IOException`.

**Cách sửa:** Thêm `throws IOException` hoặc xử lý exception theo contract. Không nên catch rồi bỏ qua exception chỉ để compiler im lặng.

### B7. Override không tương thích

```java
class ParentB7 {
    Number value() {
        return 1;
    }
}

class ChildB7 extends ParentB7 {
    @Override
    String value() {
        return "one";
    }
}
```

**Phân loại:** Lỗi kiểu/override contract.

**Bằng chứng:** Return type `String` không phải subtype tương thích với return type `Number` của method bị override. Annotation `@Override` khiến compiler xác minh quan hệ override.

## 8. Bộ ví dụ C — Lỗi hành vi

Các ví dụ này có thể parse và compile, nhưng kết quả hoặc side effect không đáp ứng yêu cầu. Khi đọc, hãy nêu **điều kiện kích hoạt** thay vì chỉ ghi “có bug”.

### C1. Off-by-one trong vòng lặp

```java
static int sum(int[] values) {
    int total = 0;
    for (int i = 0; i <= values.length; i++) {
        total += values[i];
    }
    return total;
}
```

**Phân loại:** Lỗi hành vi.

**Bằng chứng:** Index hợp lệ là từ `0` đến `length - 1`; điều kiện `<=` cho phép `i == length`.

**Cách sửa:** Dùng `i < values.length`.

**Test cần có:** Array rỗng, một phần tử, nhiều phần tử. Array rỗng là test quan trọng vì vòng lặp vẫn chạy một lần với điều kiện sai hiện tại.

### C2. So sánh String bằng identity

```java
static boolean isAdmin(String role) {
    return role == "ADMIN";
}
```

**Phân loại:** Lỗi hành vi.

**Bằng chứng:** `==` so sánh identity/reference; yêu cầu nghiệp vụ thường là so sánh nội dung. Kết quả có thể phụ thuộc string interning và cách tạo object.

**Cách sửa:**

```java
return "ADMIN".equals(role);
```

Cách viết này còn xử lý được trường hợp `role == null` mà không ném NPE.

### C3. Chia số nguyên làm mất phần thập phân

```java
static double average(int total, int count) {
    return total / count;
}
```

**Phân loại:** Lỗi hành vi nếu yêu cầu là trung bình có phần thập phân.

**Bằng chứng:** `total / count` được thực hiện bằng integer division trước khi chuyển kết quả sang `double`. Ví dụ `5 / 2` cho `2`, rồi mới thành `2.0`.

**Cách sửa:**

```java
return (double) total / count;
```

Điều kiện `count == 0` vẫn cần được xử lý theo contract. Đây là một vấn đề hành vi riêng.

### C4. Có thể dereference null

```java
static int nameLength(java.util.Map<String, String> names, String key) {
    String name = names.get(key);
    return name.trim().length();
}
```

**Phân loại:** Lỗi hành vi tiềm tàng.

**Bằng chứng:** `Map.get` có thể trả `null` khi key không có mapping (và một số Map cho phép mapped value là null). Khi đó `name.trim()` ném `NullPointerException`.

**Cách sửa:** Xử lý missing/null theo hợp đồng nghiệp vụ; không tự động thay null bằng chuỗi rỗng nếu điều đó che mất trường hợp dữ liệu bắt buộc.

### C5. Resource không được đóng

```java
static int readFirst(java.nio.file.Path path)
        throws java.io.IOException {
    java.io.InputStream input =
        java.nio.file.Files.newInputStream(path);
    return input.read();
}
```

**Phân loại:** Lỗi hành vi/lifecycle.

**Bằng chứng:** Stream được mở nhưng không có `close` trên đường return. Nếu `read` ném exception, đường thoát cũng không bảo đảm đóng stream.

**Cách sửa:** Dùng try-with-resources:

```java
static int readFirstSafely(java.nio.file.Path path)
        throws java.io.IOException {
    try (java.io.InputStream input =
             java.nio.file.Files.newInputStream(path)) {
        return input.read();
    }
}
```

### C6. Điều kiện gán thay vì so sánh

```java
static boolean shouldProcess(boolean enabled) {
    if (enabled = true) {
        return true;
    }
    return false;
}
```

**Phân loại:** Lỗi hành vi.

**Bằng chứng:** Assignment trong điều kiện là cú pháp và kiểu hợp lệ vì biểu thức gán có kiểu `boolean`; nó gán `true` cho `enabled`, khiến nhánh luôn được chọn. Đây không phải syntax error.

**Cách sửa:** Nếu muốn kiểm tra giá trị, viết `if (enabled)` hoặc `if (enabled == true)` (cách đầu thường rõ hơn).

### C7. Nhánh switch rơi xuyên ngoài ý muốn

```java
static String label(int code) {
    switch (code) {
        case 1:
            return "created";
        case 2:
            System.out.println("updated");
        case 3:
            return "deleted";
        default:
            return "unknown";
    }
}
```

**Phân loại:** Lỗi hành vi nếu yêu cầu code `2` phải trả `"updated"`.

**Bằng chứng:** Case `2` không có `return`, `break` hoặc cơ chế kết thúc khác, nên tiếp tục thực thi case `3` và trả `"deleted"`.

**Cách sửa:** Thêm return đúng hoặc dùng switch expression với các nhánh rõ ràng.

### C8. Rủi ro SQL injection

```java
static java.sql.ResultSet find(
        java.sql.Statement statement, String name)
        throws java.sql.SQLException {
    String sql =
        "SELECT id FROM users WHERE name = '" + name + "'";
    return statement.executeQuery(sql);
}
```

**Phân loại:** Lỗi hành vi/security defect tiềm tàng.

**Bằng chứng:** Dữ liệu `name` được nối vào cú pháp SQL rồi đưa tới execution sink. Nếu dữ liệu đến từ nguồn không tin cậy, input có thể thay đổi cấu trúc truy vấn.

**Cách sửa:** Dùng `PreparedStatement` và bind parameter; đồng thời xác minh authorization và các yêu cầu nghiệp vụ riêng.

### C9. Bỏ qua kiểm tra quyền

```java
static void deleteAccount(
        boolean authenticated, boolean isOwner, Account account) {
    if (authenticated || isOwner) {
        account.delete();
    }
}
```

**Phân loại:** Lỗi hành vi/security defect nếu yêu cầu là người dùng phải đăng nhập **và** là chủ tài khoản.

**Bằng chứng:** Toán tử `||` cho phép chỉ cần một điều kiện true. Contract yêu cầu cả hai nên cần `&&`.

**Cách sửa:** `if (authenticated && isOwner)`.

Điều kiện này chỉ minh họa logic; hệ thống thật cần xác minh `isOwner` được tính từ danh tính đã xác thực và đối tượng đích, không lấy từ input do client tự khai.

### C10. Không xử lý biên số học

```java
static int next(int value) {
    return value + 1;
}
```

**Phân loại:** Có thể là lỗi hành vi tùy miền giá trị hợp lệ.

**Bằng chứng:** Với `Integer.MAX_VALUE`, phép cộng tràn số nguyên và quay về giá trị âm. Nếu contract cho phép mọi `int` và yêu cầu phép tăng chính xác, implementation sai.

**Cách xử lý:** Chọn hợp đồng: từ chối giá trị biên, dùng `Math.addExact`, hoặc dùng kiểu biểu diễn lớn hơn. Không tự coi mọi overflow là defect nếu miền đầu vào đã giới hạn.


## 9. Bộ ví dụ D — Vi phạm quy ước

Các ví dụ dưới đây thường không đổi semantics, nhưng làm code khó đọc hoặc lệch policy của repository.

### D1. Tên class không theo UpperCamelCase

```java
class order_repository {
}
```

**Phân loại:** Vi phạm quy ước đặt tên.

**Cách sửa:** `OrderRepository`.

### D2. Tên constant không theo quy ước

```java
class RetryPolicy {
    static final int maxAttempts = 4;
}
```

**Phân loại:** Vi phạm quy ước nếu project yêu cầu constant dùng `UPPER_SNAKE_CASE`.

**Cách sửa:** `MAX_ATTEMPTS`.

### D3. Tên biến không rõ nghĩa

```java
void calculate(List<Order> x) {
    for (Order a : x) {
        System.out.println(a.id());
    }
}
```

**Phân loại:** Vi phạm quy ước/readability.

**Bằng chứng:** `x` và `a` không diễn đạt vai trò trong một method nghiệp vụ. Tuy vậy, tên ngắn có thể phù hợp với lambda ngắn hoặc index loop; cần áp dụng theo context và style guide.

### D4. Magic number

```java
if (retryCount > 7) {
    retry();
}
```

**Phân loại:** Thường là vi phạm maintainability convention.

**Bằng chứng:** Con số `7` không giải thích ý nghĩa. Nếu đây là giới hạn nghiệp vụ, nên đặt tên constant hoặc cấu hình có ý nghĩa.

**Lưu ý:** Không phải mọi literal đều là magic number; `0`, `1` trong phép đếm hoặc biểu thức đơn giản có thể dễ hiểu theo ngữ cảnh.

### D5. Import wildcard không theo style

```java
import java.util.*;
```

**Phân loại:** Vi phạm quy ước nếu repository yêu cầu explicit imports. Wildcard import vẫn là cú pháp Java hợp lệ.

### D6. Format không nhất quán

```java
if (ready){run();}else{stop();}
```

**Phân loại:** Vi phạm quy ước formatting.

**Cách sửa:** Dùng formatter đã thống nhất để chuẩn hóa khoảng trắng, braces và xuống dòng.

### D7. Thứ tự modifier không theo style

```java
static public final int LIMIT = 10;
```

**Phân loại:** Vi phạm quy ước nếu style guide yêu cầu `public static final`. Thứ tự modifier trong Java có thể được chấp nhận theo grammar; formatter/checkstyle có thể áp policy chặt hơn.

## 10. Ranh giới khó: một ví dụ có thể thuộc nhiều nhóm

Không phải lúc nào bốn nhóm cũng tách biệt hoàn toàn. Hãy chọn **primary category** theo nguyên nhân trực tiếp của finding, rồi ghi secondary category khi có vấn đề độc lập.

| Ví dụ | Primary category | Có thể có nhãn phụ |
| --- | --- | --- |
| `int count = "3";` | Lỗi kiểu | Không phải syntax error |
| `if (enabled = true)` | Lỗi hành vi nếu ý định là so sánh | Có thể bị style rule cảnh báo |
| `String role = null; role.length();` | Lỗi hành vi | Nullness rule finding |
| `public class user_service` | Convention | Không tự là behavioral defect |
| `List<String> xs = new ArrayList<Integer>();` | Lỗi kiểu | Generic contract |
| `value.trim()` khi `value` unknown | Possible behavioral defect | Confidence/unknown cần ghi rõ |
| SQL nối chuỗi từ HTTP input | Security/behavioral defect | Taint rule finding |
| Thiếu `;` và tên class sai | Syntax error tại statement | Convention ở class name |
+
### Diagnostic có thể phát hiện một triệu chứng chứ không phải nguyên nhân gốc
+
Ví dụ một biến có thể null do method upstream vi phạm contract. Analyzer có thể phát warning tại dereference; root cause có thể nằm ở producer. Trong phiếu phân loại:
+
- Primary finding: behavioral risk tại dereference.
- Related evidence: producer có thể trả null.
- Suggested fix: xác định contract và xử lý tại boundary phù hợp.
+
Đừng tạo thêm một finding “type error” chỉ vì giá trị có thể null. Java static type `String` không tự diễn đạt non-nullness; nullness là một thuộc tính bổ sung được annotation hoặc analyzer mô hình hóa.
+
## 11. Compiler, static analyzer, test và formatter phát hiện những gì?
+
| Công cụ/cơ chế | Thường phát hiện tốt | Không nên mặc định kết luận |
| --- | --- | --- |
| Java parser/compiler | Syntax, type resolution, checked exceptions, một số lint diagnostics | Không chứng minh logic nghiệp vụ đúng |
| Type checker bổ sung | Nullness, generic/ownership/effect contracts tùy checker | Không phát hiện mọi lỗi runtime |
| Static analyzer | Dataflow, null dereference, resource leaks, taint, API misuse, convention rules | Finding possible không luôn là runtime counterexample |
| Unit/integration tests | Behavior trên inputs và paths đã kiểm thử | Test pass không chứng minh mọi path an toàn |
| Formatter | Formatting convention | Không sửa logic hoặc type errors |
| Linter/style checker | Naming, imports, complexity/style và một số bug patterns | Vi phạm style không nhất thiết là defect |
| Code review | Contract, intent, context và maintainability | Chất lượng phụ thuộc kiến thức/ngữ cảnh reviewer |
+
### Một lệnh build có thể chạy nhiều tầng
+
Ví dụ Maven hoặc Gradle có thể gọi compiler, test, formatter check và static analyzer. Một build fail không có nghĩa tất cả diagnostics là syntax errors. Cần đọc **task/goal và message nguồn** để xác định thành phần nào thất bại.
+
## 12. Quy tắc ưu tiên khi phân loại
+
Khi một snippet chứa nhiều lỗi, dùng nguyên tắc:
+
1. Chọn **một primary label cho mỗi finding**, không nhất thiết một label cho cả file.
2. Nếu parser không hiểu source, ghi syntax error trước; không suy diễn các lỗi phía sau từ AST không hợp lệ.
3. Nếu source parse được nhưng compile-time type checking thất bại, ghi type/compile-time error.
4. Nếu compile được, phân tích hành vi theo yêu cầu, input, path và side effects.
5. Chỉ ghi convention violation khi có style guide hoặc rule định nghĩa cụ thể.
6. Nếu không có contract hoặc dữ liệu cần thiết, dùng possible/unknown thay vì tự khẳng định defect.
7. Nếu nhiều vấn đề độc lập cùng xuất hiện, tạo nhiều findings với location và evidence riêng.
+
### Ví dụ precedence
+
```java
class user_service {
    int count = "many"
    return count;
}
```
+
Có ít nhất:
+
- Class name có thể vi phạm convention.
- Thiếu `;` là syntax error.
- `String` không gán được cho `int` là type error, nhưng compiler có thể không tiếp tục phân tích mọi hậu quả sau lỗi parse.
- `return` ở vị trí này cũng không hợp lệ vì nằm trực tiếp trong class body; đoạn còn thiếu method declaration.
+
Không nên cố đếm mọi message parser/compiler thành các defect độc lập nếu một lỗi cú pháp làm các message phía sau chỉ là cascading diagnostics. Sửa lỗi gốc, compile lại rồi phân loại các lỗi còn lại.


## 13. Bài thực hành chính — Phân loại 20 trường hợp

Với mỗi trường hợp:

1. Gán primary category: `SYNTAX`, `TYPE`, `BEHAVIOR` hoặc `CONVENTION`.
2. Ghi secondary category nếu có.
3. Chỉ ra vị trí hoặc biểu thức gây vấn đề.
4. Giải thích bằng chứng, không chỉ lặp lại tên warning.
5. Nêu giai đoạn phát hiện phù hợp.
6. Đề xuất sửa và cách xác minh.

Các đoạn code được xét độc lập; imports/class context được ghi trong từng câu nếu cần.

### Nhóm 1 — Cấu trúc và cú pháp

**P01**

```java
class P01 {
    void run() {
        int retries = 2
    }
}
```

**P02**

```java
class P02 {
    String message() {
        return "ready;
    }
}
```

**P03**

```java
class P03 {
    void run(boolean enabled) {
        if (enabled {
            start();
        }
    }
    void start() {}
}
```

**P04**

```java
import java.util.function.Function;

class P04 {
    Function<String, Integer> parse = text -> {
        return Integer.parseInt(text)
    };
}
```

### Nhóm 2 — Kiểu và compile-time contract

**P05**

```java
class P05 {
    void run() {
        long total = "900";
    }
}
```

**P06**

```java
class P06 {
    static String normalize(String value) {
        return value.trim();
    }

    void run() {
        String result = normalize(100);
    }
}
```

**P07**

```java
import java.util.ArrayList;
import java.util.List;

class P07 {
    void run() {
        List<Number> values = new ArrayList<Integer>();
    }
}
```

**P08**

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

class P08 {
    byte[] load(Path path) {
        return Files.readAllBytes(path);
    }
}
```

**P09**

```java
class P09 {
    Number id() {
        return 10;
    }
}

class P09Child extends P09 {
    @Override
    String id() {
        return "10";
    }
}
```

### Nhóm 3 — Hành vi và logic

**P10**

```java
static int last(int[] values) {
    return values[values.length];
}
```

**P11**

```java
static boolean matches(String actual) {
    return actual == "SUCCESS";
}
```

**P12**

```java
static double ratio(int numerator, int denominator) {
    return numerator / denominator;
}
```

**P13**

```java
static int length(java.util.Map<String, String> values, String key) {
    return values.get(key).length();
}
```

**P14**

```java
static boolean allowed(boolean signedIn, boolean owner) {
    return signedIn || owner;
}
```

**P15**

```java
static int increment(int value) {
    if (value == Integer.MAX_VALUE) {
        return value + 1;
    }
    return value + 1;
}
```

**P16**

```java
static int total(int[] values) {
    int result = 0;
    for (int i = 0; i <= values.length; i++) {
        result += values[i];
    }
    return result;
}
```

### Nhóm 4 — Quy ước và maintainability

**P17**

```java
class payment_gateway {
    public static final int maxRetries = 3;
}
```

**P18**

```java
import java.util.*;

class P18 {
    List<String> names = new ArrayList<>();
}
```

**P19**

```java
import java.util.List;

class P19 {
    void process(List<String> x) {
        for (String a : x) {
            System.out.println(a);
        }
    }
}
```

**P20**

```java
class P20 {
    void retry() {
        if (attempt > 7) {
            reconnect();
        }
    }

    int attempt;
    void reconnect() {}
}
```

## 14. Phiếu làm bài cho từng trường hợp

Sao chép mẫu sau vào bảng tính/issue hoặc ghi trong vở:

```text
Case ID:
Snippet / location:
Primary category:
Secondary category:
Evidence:
Detection stage:
Possible runtime/input condition:
Static-analysis rule family:
Suggested fix:
Verification test:
Confidence: HIGH / MEDIUM / LOW
```

### Gợi ý phân biệt confidence

- **HIGH:** lỗi trực tiếp, xác định được từ grammar/type rule hoặc counterexample cụ thể.
- **MEDIUM:** có điều kiện đầu vào/path rõ nhưng cần xác minh contract hoặc môi trường.
- **LOW/UNKNOWN:** thiếu call target, model, input contract hoặc scan scope để kết luận.

Confidence không phải severity. Một lỗi có tác động cao nhưng cần thêm dữ liệu vẫn có thể có confidence thấp.


## 15. Đáp án tham khảo cho 20 trường hợp

Đáp án dưới đây đưa ra phân loại chính và lý do. Một số trường hợp cần contract của ứng dụng để quyết định có thực sự là defect hay chỉ là risk.

| ID | Primary category | Bằng chứng và hướng xử lý |
| --- | --- | --- |
| P01 | SYNTAX | Thiếu `;` sau khai báo `retries`. |
| P02 | SYNTAX | String literal không có dấu `"` đóng. |
| P03 | SYNTAX | Thiếu `)` trong điều kiện `if`. |
| P04 | SYNTAX | Thiếu `;` sau `return` trong lambda block. |
| P05 | TYPE | Không gán `String` trực tiếp cho `long`; cần parse hoặc sửa kiểu theo contract. |
| P06 | TYPE | Method nhận `String` nhưng caller truyền `int`. |
| P07 | TYPE | Generic invariance: `ArrayList<Integer>` không phải `List<Number>`. |
| P08 | TYPE | `Files.readAllBytes` ném checked `IOException`; cần catch hoặc khai báo `throws`. |
| P09 | TYPE | Return type của override không tương thích với `Number`. |
| P10 | BEHAVIOR | `values.length` không phải index hợp lệ; nếu array rỗng còn truy cập index 0. |
| P11 | BEHAVIOR | `==` so sánh reference identity; dùng `.equals` cho nội dung. |
| P12 | BEHAVIOR | Integer division làm mất phần thập phân; cần cast và xử lý denominator bằng 0 theo contract. |
| P13 | BEHAVIOR | `Map.get` có thể trả null; dereference có thể ném NPE. |
| P14 | BEHAVIOR | Nếu yêu cầu cả hai điều kiện thì `||` là bypass; cần `&&` và xác minh nguồn của `owner`. |
| P15 | BEHAVIOR | Nhánh `MAX_VALUE` vẫn cộng 1 và overflow; hai nhánh hiện trả cùng biểu thức. |
| P16 | BEHAVIOR | Off-by-one: `<=` cho phép index bằng `length`; sửa thành `<`. |
| P17 | CONVENTION | Class nên dùng UpperCamelCase; constant thường dùng UPPER_SNAKE_CASE. |
| P18 | CONVENTION | Wildcard import có thể vi phạm style guide yêu cầu explicit imports. |
| P19 | CONVENTION | Tên `x`, `a` quá chung chung trong ngữ cảnh này; đổi thành tên mô tả. |
| P20 | CONVENTION hoặc BEHAVIOR tùy contract | Literal `7` không có tên là magic number nếu policy yêu cầu constant; nếu 7 là ngưỡng sai nghiệp vụ thì đó là behavioral defect. |
+
### Giải thích những trường hợp dễ nhầm
+
**P08:** Checked exception không được khai báo/catch là compile-time checking error. Trong bài thực hành, xếp vào nhóm TYPE/compile-time contract để phân biệt với syntax grammar. Một số tài liệu phân loại nó thành compile-time semantic error riêng; nếu rubric dự án có nhóm riêng, ghi thêm nhãn phụ thay vì ép thành syntax.
+
**P11:** Java cho phép dùng `==` với hai reference kiểu `String`; đây không phải lỗi kiểu. Nó thường là lỗi hành vi nếu ý định là so sánh nội dung. Một static analyzer có thể phát rule về string comparison.
+
**P13:** Tại compile-time, `Map.get` trả kiểu `String` theo generic signature. Nullness không được diễn đạt bởi kiểu Java cơ bản này. Analyzer nullness có thể báo possible NPE; không được gọi đó là type error chỉ vì giá trị có thể null.
+
**P14:** Không thể xác nhận lỗi nếu chưa biết contract. Nếu yêu cầu là “đã đăng nhập và là chủ sở hữu”, `||` là sai. Nếu yêu cầu là “đã đăng nhập hoặc là owner được ủy quyền theo một cơ chế khác”, kết quả có thể khác. Luôn đối chiếu yêu cầu.
+
**P15:** Phép cộng `int` overflow là hành vi được Java định nghĩa; không phải compiler error. Nó chỉ là defect khi contract yêu cầu giá trị tăng chính xác hoặc miền đầu vào phải được xử lý an toàn.
+
**P17:** Snippet dùng class package-private nên không có ràng buộc tên file. Nếu đổi thành public class, tên file phải khớp; compiler error do file name là vấn đề compile-time riêng, không phải naming-style finding.
+
**P20:** Đây là ví dụ cố ý có thể mang hai nhãn. Nếu chỉ có style policy, `7` là convention/maintainability issue. Nếu đặc tả nói retry tối đa 5 lần, con số 7 còn là behavioral defect. Một finding không nên gộp hai lý do vào một nhãn mơ hồ.
+
## 16. Kiểm tra lại bằng compiler và công cụ
+
Thực hành với các ví dụ độc lập:
+
1. Tạo một source file cho mỗi case, dùng tên class phù hợp.
2. Biên dịch các case syntax/type riêng để không bị một lỗi che diagnostics của case khác.
3. Với behavioral cases, tạo test input tái hiện được điều kiện lỗi.
4. Với convention cases, chạy formatter/linter đã được cấu hình theo style guide.
5. Ghi lại tool, version, JDK, rule profile và command đã chạy.
+
Ví dụ:
+
```bash
javac P01.java
```
+
Lệnh trên sẽ thất bại với source còn lỗi cú pháp. Đừng chạy test và kết luận test không phát hiện lỗi nếu class chưa compile được.
+
Với một project Maven/Gradle, build command chỉ chạy analyzer nếu plugin/task đã được cấu hình. Kiểm tra task/goal thực tế và report output thay vì giả định `test`, `verify` hoặc `check` luôn kích hoạt mọi rule.
+
### Mẫu log cần ghi
+
```text
Case:
JDK:
Compiler source/release:
Build tool:
Analyzer/version:
Rule profile:
Command/task:
Exit code:
Diagnostics:
Scan completed:
```
+
## 17. Thử phân biệt warning với defect đã xác minh
+
Một analyzer báo:
+
```text
Possible null dereference at result.length()
```
+
Điều này có thể có nghĩa:
+
- Analyzer tìm được một đường có thể mang null tới sink.
- Abstract state tại sink là `MAYBE_NULL`.
- Path sensitivity chưa đủ để chứng minh đường đó khả thi.
- Contract của callee chưa được resolve.
- Có thể tồn tại false positive.
+
Để nâng từ possible finding thành defect đã xác minh:
+
1. Xác định nguồn của `result`.
2. Theo dõi assignment, method calls, return và heap effects.
3. Kiểm tra branch/path conditions.
4. Xác định input hợp lệ có thể tới đường lỗi.
5. Viết regression test hoặc chứng cứ độc lập.
6. Kiểm tra sửa code có giữ đúng business contract.
+
Không tự động đổi nhãn từ “possible” thành “confirmed” chỉ vì analyzer phát warning.


## 18. Bài tập mở rộng — Một file có nhiều loại vấn đề

Đọc đoạn sau:

```java
import java.util.*;

public class order_service {
    private static final int max = 3;

    int total(List<String> prices) {
        int result = 0
        for (int i = 0; i <= prices.size(); i++) {
            result += Integer.parseInt(prices.get(i));
        }
        return result;
    }
}
```

Hãy phân tích:

1. Có lỗi cú pháp nào ngăn parser/compiler tiếp tục không?
2. Sau khi sửa syntax, có lỗi kiểu nào không?
3. Có lỗi hành vi nào còn lại? Điều kiện input nào kích hoạt?
4. Có convention violations nào?
5. Lỗi nào nên sửa trước và vì sao?
6. Có thể viết test nào để kiểm tra `total` trên list rỗng, list một phần tử, giá trị không phải số và giá trị hợp lệ?

### Gợi ý thứ tự

- Thêm `;` sau `int result = 0`.
- Compile lại để xác nhận syntax/type.
- Sửa loop boundary: `i < prices.size()`.
- Xác định cách xử lý chuỗi không phải số theo contract; `parseInt` có thể ném `NumberFormatException`.
- Đổi class thành `OrderService` và constant thành `MAX`.
- Cân nhắc `List<Integer>` nếu domain thật sự là số nguyên; thay đổi kiểu dữ liệu chỉ khi phù hợp API/contract.

Một lỗi syntax có thể che các diagnostics phía sau. Sau khi sửa nó, **chạy lại compiler/analyzer**; đừng giả định đã nhìn thấy toàn bộ vấn đề ngay từ lần đầu.

## 19. Bài tập mở rộng — Viết test theo category

Chọn bốn ví dụ, mỗi nhóm một ví dụ:

| Category | Ví dụ chọn | Cách xác minh |
| --- | --- | --- |
| Syntax | A1 hoặc P01 | Compiler parse thành công sau sửa |
| Type | B3 hoặc P07 | Compiler chấp nhận assignment sau sửa |
| Behavior | C1/C4 hoặc P10/P13 | Test tái hiện lỗi trước sửa và pass sau sửa |
| Convention | D1/D4 hoặc P17/P20 | Linter/formatter hết finding theo policy |

### Yêu cầu test hành vi

Test nên bao gồm:

- Happy path.
- Input rỗng/null/biên nếu contract cho phép.
- Nhánh điều kiện true/false.
- Exception path.
- Giá trị lớn/nhỏ có thể gây overflow hoặc boundary errors.

Một test chỉ gọi method một lần với input thuận lợi không đủ để kết luận lỗi đã được sửa.

## 20. Rubric chấm điểm

| Tiêu chí | Điểm |
| --- | ---: |
| Phân loại đúng primary category cho 20 case | 40 |
| Nêu bằng chứng tại token/expression và điều kiện kích hoạt | 20 |
| Phân biệt compile-time, runtime và convention | 10 |
| Đề xuất sửa đúng contract, không tạo lỗi mới | 15 |
| Thiết kế verification/test phù hợp | 10 |
| Ghi nhận secondary labels và uncertainty hợp lý | 5 |
| **Tổng** | **100** |

### Mức đánh giá

- **90–100:** Phân loại chính xác, có evidence và test; xử lý tốt trường hợp ranh giới.
- **75–89:** Hiểu phần lớn nhóm lỗi; còn thiếu một số điều kiện hoặc test biên.
- **60–74:** Nhận diện được lỗi hiển nhiên nhưng nhầm compile-time với behavior/convention.
- **Dưới 60:** Cần ôn lại grammar, type checking, runtime semantics và style policy trước khi đánh giá analyzer.

## 21. Những sai lầm thường gặp khi làm bài

1. Gọi mọi compiler error là syntax error. Compiler còn kiểm tra kiểu, symbol và checked exceptions.
2. Gọi `String == String` là lỗi kiểu. Phép so sánh hợp lệ về kiểu nhưng có thể sai mục đích.
3. Gọi nullable value là type error mặc định. Java reference type cơ bản không tự mang nullness guarantee.
4. Gọi magic number là bug hành vi trong mọi trường hợp. Cần contract để kết luận.
5. Gọi convention violation là runtime failure. Naming/style thường không đổi behavior.
6. Gọi mọi static analyzer warning là defect đã xác minh. Cần kiểm tra path và assumptions.
7. Gọi lỗi cú pháp ở dòng sau là vị trí root cause. Parser có thể chỉ phát hiện lỗi khi gặp token tiếp theo.
8. Đếm cascading diagnostics như nhiều lỗi độc lập. Sửa root syntax/type issue rồi chạy lại.
9. Sửa null bằng chuỗi rỗng mà không xét semantics. Có thể che dữ liệu thiếu hoặc làm sai nghiệp vụ.
10. Sửa checked exception bằng catch rỗng. Có thể biến lỗi có thể quan sát thành lỗi bị nuốt.
11. Chỉ test happy path. Off-by-one, nullness và overflow thường nằm ở biên.
12. Chọn nhãn theo severity. Severity không phải category.
13. Gộp hai findings có cùng dòng code. Chúng có thể thuộc hai rule/contract khác nhau.
14. Không ghi confidence. Một warning possible khác một counterexample đã xác minh.
15. Không lưu JDK/tool/ruleset. Kết quả phân tích có thể thay đổi giữa các phiên bản.

## 22. Câu hỏi tự kiểm tra cuối bài

1. Lỗi cú pháp khác lỗi kiểu ở điểm nào?
2. Vì sao một chương trình parse được vẫn có thể không compile?
3. Vì sao compiler không chứng minh logic nghiệp vụ đúng?
4. Một off-by-one error thuộc nhóm nào và cần test input nào?
5. `String` dùng `==` có phải lỗi kiểu không? Giải thích.
6. Checked exception không được khai báo/catch nên phân loại thế nào trong rubric này?
7. Khi nào nullness finding là possible và khi nào có counterexample xác minh?
8. Vì sao `Map.get` có thể trả null dù kiểu trả về là `String`?
9. Khi nào magic number chỉ là convention, khi nào còn là behavioral defect?
10. Tại sao một style violation không tự động là security vulnerability?
11. Vì sao syntax error đầu tiên có thể che diagnostics phía sau?
12. Phân biệt primary category và secondary category.
13. Khi nào cần ghi UNKNOWN thay vì ép một finding thành FP?
14. Một test regression tốt cho loop boundary cần những trường hợp nào?
15. Tại sao catch rỗng không phải cách sửa chung cho checked exception?
16. Phân biệt lỗi resource lifecycle và convention violation.
17. Vì sao một finding tại sink có thể có root cause ở producer?
18. Những metadata nào cần lưu để tái lập kết quả compiler/analyzer?
19. Làm sao kiểm tra convention theo đúng policy của dự án?
20. Tại sao phải chạy lại compiler/analyzer sau khi sửa lỗi cú pháp đầu tiên?

**Ghi nhớ:** Hãy phân loại theo **bản chất và bằng chứng**: lỗi cú pháp làm source không tuân grammar; lỗi kiểu vi phạm quy tắc kiểu hoặc compile-time contract; lỗi hành vi khiến chương trình có thể trả sai kết quả, ném exception, vi phạm lifecycle/security; convention violation lệch style guide và thường không tự thay đổi behavior. Một file có thể chứa nhiều findings, nhưng mỗi finding cần location, evidence và cách xác minh riêng. **Sửa từ tầng parse/type tới behavior rồi mới chuẩn hóa conventions; kiểm tra lại bằng compiler, analyzer và tests theo đúng phạm vi.** Đừng đánh đồng warning với defect đã chứng minh, cũng đừng xem code compile thành công là bảo đảm chương trình đúng.


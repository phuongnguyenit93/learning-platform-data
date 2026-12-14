# Đánh giá bản sửa về kiểu, ngoại lệ, tác dụng phụ và số lần đánh giá

## Mục tiêu học tập

Một công cụ phân tích tĩnh có thể tìm ra biểu thức đáng ngờ và đề xuất quick-fix: đổi kiểu, thêm kiểm tra null, thay toán tử, gom biểu thức lặp, bắt ngoại lệ cụ thể hoặc chuyển sang API khác. Bản sửa có thể làm cảnh báo biến mất nhưng vẫn **thay đổi hành vi chương trình**. Nó có thể chọn overload khác, phát sinh unboxing exception, bỏ qua tác dụng phụ, gọi một phương thức ít hoặc nhiều lần hơn, hoặc thay đổi thứ tự và thời điểm ném exception.

Vì vậy, khi đánh giá bản sửa do người phát triển hoặc công cụ đề xuất, câu hỏi không chỉ là **“cảnh báo đã hết chưa?”** mà còn là **“bản sửa có giữ đúng ngữ nghĩa mà hệ thống cần không?”**. Bài học này xây dựng cách review theo bốn trục: **kiểu dữ liệu, ngoại lệ, tác dụng phụ và số lần đánh giá**. Bốn trục liên quan chặt chẽ đến luồng điều khiển, luồng dữ liệu, hợp đồng phương thức và semantics của Java.

Bài thuộc chương **Thiết kế và kiểm thử luật**, học phần **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Nội dung kết nối thiết kế rule với kiểm tra kết quả sau khi áp dụng fix, đặc biệt với các rule về nullness, API usage, tài nguyên, biểu thức boolean, boxing/unboxing, exception handling và tối ưu hóa mã.

Sau bài này, bạn có thể:

- Phân biệt **bản sửa làm cảnh báo biến mất** với **bản sửa bảo toàn thuộc tính và hành vi cần thiết**.
- Kiểm tra ảnh hưởng của kiểu tĩnh, kiểu runtime, overload resolution, generic, boxing/unboxing, widening và narrowing conversion.
- Đánh giá thay đổi về checked/unchecked exception, thứ tự catch, finally, try-with-resources và suppressed exceptions.
- Nhận diện tác dụng phụ trong method call, getter, phép gán, increment, I/O, logging, mutation và truy cập trạng thái dùng chung.
- Đếm và so sánh số lần một biểu thức được đánh giá trước/sau khi sửa.
- Hiểu khác biệt giữa `&&`/`&`, `||`/`|`, `Optional.orElse()`/`orElseGet()` và các phép biến đổi có thể thay đổi tính eager/lazy.
- Thiết kế test hồi quy để kiểm tra giá trị trả về, exception, side effect, thứ tự gọi và số lần gọi.
- Review quick-fix hoặc refactor dựa trên hợp đồng, thay vì chỉ dựa vào diff nhỏ hay trạng thái xanh của analyzer.

## 1. Bốn trục cần kiểm tra khi đánh giá một bản sửa

Một bản sửa có thể đúng về cú pháp và kiểu nhưng sai về hành vi. Hãy xét bốn trục:

| Trục | Câu hỏi chính | Dạng thay đổi dễ bị bỏ sót |
| --- | --- | --- |
| **Kiểu dữ liệu** | Compiler chọn kiểu, overload và conversion nào? | Boxing/unboxing, overflow, precision, generic cast |
| **Ngoại lệ** | Exception nào có thể xảy ra, ở thời điểm nào và được truyền/bắt ra sao? | NPE sớm hơn, catch rộng/hẹp, close exception |
| **Tác dụng phụ** | Biểu thức có thay đổi trạng thái hoặc tương tác bên ngoài không? | Gọi API, mutation, I/O, logging, cập nhật counter |
| **Số lần đánh giá** | Mỗi biểu thức/method được chạy bao nhiêu lần và theo thứ tự nào? | Lặp getter, tính fallback eager, short-circuit |

Một cách review thực tế là đọc diff rồi lần lượt hỏi:

1. Kiểu tĩnh của từng biểu thức có đổi không?
2. Có thể phát sinh, mất đi hoặc đổi loại exception không?
3. Có tác dụng phụ nào bị bỏ, thêm hoặc đổi thứ tự không?
4. Mỗi biểu thức có còn được đánh giá đúng số lần cần thiết không?
5. Những thay đổi đó có phù hợp với hợp đồng nghiệp vụ và API không?

### 1.1. Ví dụ về bản sửa “đẹp hơn” nhưng chưa chắc tương đương

Bản gốc:

```java
if (user != null && user.isActive()) {
    grantAccess(user);
}
```

Bản sửa sai:

```java
if (user != null & user.isActive()) {
    grantAccess(user);
}
```

Cả hai biểu thức đều có kiểu `boolean` và compiler chấp nhận. Nhưng `&&` **short-circuit**: nếu `user == null`, vế phải không được đánh giá. Toán tử `&` trên boolean đánh giá cả hai vế, nên bản sửa có thể gọi `user.isActive()` trên null và ném `NullPointerException`.

### 1.2. Bảo toàn ngữ nghĩa không phải lúc nào cũng là giữ nguyên từng chi tiết

Có những bản sửa **cố ý thay đổi hành vi sai**: ví dụ thay một `NullPointerException` ngoài ý muốn bằng `IllegalArgumentException` có thông điệp rõ ràng khi đầu vào vi phạm hợp đồng. Khi đó mục tiêu không phải tương đương tuyệt đối, mà là **thỏa hợp đồng mới đã được phê duyệt**.

Hồ sơ review nên nói rõ:

- Hành vi nào cần giữ nguyên.
- Hành vi nào chủ động thay đổi.
- Hành vi nào chưa được xác minh.
- Bằng chứng nào chứng minh thay đổi phù hợp.

## 2. Xác định hợp đồng trước khi đọc quick-fix

Một biểu thức chỉ có ý nghĩa trong hợp đồng của method và hệ thống xung quanh. Trước khi chấp nhận bản sửa, hãy xác định:

- **Input domain:** tham số có thể null, âm, vượt giới hạn hoặc không hợp lệ không?
- **Output contract:** method trả giá trị nào, có cho phép null không?
- **Exception contract:** loại exception nào được phép hoặc được tài liệu hóa?
- **Side-effect contract:** method có được phép ghi DB, sửa object, tăng counter hay gửi message không?
- **Ownership:** ai tạo, đóng, giữ hoặc chuyển giao tài nguyên?
- **Timing:** giá trị được đọc một lần hay phải phản ánh trạng thái mới nhất?
- **Concurrency:** có thread khác thay đổi trạng thái giữa hai lần đọc không?
- **Compatibility:** public API có caller hoặc module khác phụ thuộc vào semantics cũ không?

### 2.1. Phân biệt precondition, postcondition và invariant

| Khái niệm | Mô tả | Ví dụ |
| --- | --- | --- |
| **Precondition** | Điều kiện caller phải đáp ứng trước lời gọi | `count > 0` |
| **Postcondition** | Điều method đảm bảo khi hoàn tất bình thường | Kết quả không âm |
| **Invariant** | Điều luôn phải đúng tại các điểm được quy định | `balance >= 0` |
| **Exception guarantee** | Hành vi khi method thất bại | Không để resource mở khi ném `IOException` |
| **Side-effect guarantee** | Trạng thái bên ngoài bị thay đổi như thế nào | Không ghi dữ liệu nếu validation thất bại |

Một quick-fix có thể giữ postcondition trong test đơn giản nhưng phá exception guarantee hoặc invariant khi có đầu vào biên.

### 2.2. Ví dụ: null contract

```java
static int length(String value) {
    return value.length();
}
```

Có ít nhất hai hợp đồng hợp lệ khác nhau:

- `value` bắt buộc non-null; caller chịu trách nhiệm, method có thể fail-fast.
- `value` được phép null; method phải quy định giá trị mặc định hoặc cách xử lý.

Thêm `if (value == null) return 0;` không đơn giản là “fix NPE”. Nó **thay đổi hợp đồng** từ yêu cầu non-null thành chấp nhận null và gán ý nghĩa cho null là độ dài 0. Chỉ làm vậy nếu nghiệp vụ cho phép.

## 3. Kiểu tĩnh, kiểu runtime và overload resolution

Java chọn nhiều hành vi ngay tại compile time dựa trên **kiểu tĩnh** của biểu thức. Thay kiểu biến, kiểu return hoặc kiểu tham số có thể làm compiler chọn overload khác dù object runtime không đổi.

### 3.1. Overload được chọn theo kiểu tĩnh

```java
final class Formatter {
    static String format(Object value) {
        return "object";
    }

    static String format(String value) {
        return "string";
    }

    static String format(Integer value) {
        return "integer";
    }
}
```

Lời gọi:

```java
Object value = "hello";
String result = Formatter.format(value); // Chọn format(Object)
```

Nếu bản sửa đổi khai báo:

```java
String value = "hello";
String result = Formatter.format(value); // Chọn format(String)
```

Giá trị runtime đều là chuỗi `"hello"`, nhưng overload được chọn khác. Nếu các overload có validation, logging, metrics hoặc semantics khác nhau, hành vi quan sát được cũng khác.

### 3.2. Overload với null literal

```java
static void log(Object value) {
    System.out.println("object");
}

static void log(String value) {
    System.out.println("string");
}

log(null); // Chọn overload String vì String cụ thể hơn Object.
```

Nếu thêm một overload có kiểu tham chiếu khác không có quan hệ subtype phù hợp, lời gọi `log(null)` có thể trở nên **ambiguous** và không biên dịch. Một refactor tưởng chỉ thêm overload có thể phá source compatibility của caller.

### 3.3. Review thay đổi kiểu ở mọi call site quan trọng

Khi đổi kiểu:

- Tìm các overload có cùng tên.
- Kiểm tra generic type inference.
- Kiểm tra varargs và boxing.
- Kiểm tra method reference/lambda target type.
- Biên dịch toàn bộ module/caller có liên quan, không chỉ class vừa sửa.
- Xem API công khai và binary compatibility nếu phát hành thư viện.

Không kết luận “kiểu cụ thể hơn nên tốt hơn” nếu chưa xem overload resolution.

## 4. Boxing, unboxing và null

Autoboxing/unboxing giúp Java chuyển giữa primitive và wrapper, nhưng wrapper có thể null còn primitive thì không.

### 4.1. Thay Integer bằng int có thể đổi exception

```java
static int normalize(Integer count) {
    return count;
}
```

Phép return ở đây unbox `Integer` thành `int`. Nếu `count == null`, JVM ném `NullPointerException`.

Nếu bản sửa thay tham số bằng primitive:

```java
static int normalize(int count) {
    return count;
}
```

caller không thể truyền null trực tiếp, nhưng có thể gặp unboxing exception **ngay tại call site** nếu truyền một `Integer` null. Điểm phát sinh exception đã thay đổi; method signature và khả năng tương thích cũng đổi.

### 4.2. So sánh wrapper có thể khác primitive

```java
Integer a = 1000;
Integer b = 1000;

boolean sameReference = (a == b);
boolean sameValue = a.equals(b);
```

`==` trên hai wrapper so sánh **tham chiếu**, không phải giá trị số. Với một số giá trị nhỏ, cache wrapper có thể khiến ví dụ khác kết quả quan sát; không dựa vào cache để kiểm tra equality nghiệp vụ.

Dùng:

```java
boolean sameValue = Objects.equals(a, b);
```

nếu muốn equality có xử lý null. `Objects.equals(null, null)` trả true; gọi `a.equals(b)` khi `a` null sẽ ném NPE.

### 4.3. Unboxing trong biểu thức điều kiện

```java
Boolean enabled = null;

if (enabled) {
    run();
}
```

Điều kiện `if` cần primitive boolean, nên `enabled` bị unbox và có thể ném NPE. Một bản sửa:

```java
if (Boolean.TRUE.equals(enabled)) {
    run();
}
```

không ném NPE và xem null như false. Đây là thay đổi semantics có chủ ý; cần xác nhận null thực sự có ý nghĩa “không bật” trong nghiệp vụ.

### 4.4. Wrapper và equals có hợp đồng khác nhau

```java
Integer expected = null;
Integer actual = null;

boolean result1 = Objects.equals(expected, actual); // true
boolean result2 = expected.equals(actual);          // NPE
```

Một quick-fix thay `Objects.equals(a,b)` thành `a.equals(b)` có thể làm code ngắn hơn nhưng **không tương đương khi a null**.

## 5. Numeric promotion, overflow và phép chia

Thay đổi kiểu số có thể đổi kết quả ngay cả khi code vẫn biên dịch và không ném exception.

### 5.1. Chia nguyên và chia số thực

```java
int total = 5;
int count = 2;

double average1 = total / count;          // 2.0
double average2 = (double) total / count; // 2.5
```

Ở `average1`, phép chia diễn ra trên hai `int` trước khi kết quả được gán sang `double`; phần thập phân đã bị bỏ. Ở `average2`, một toán hạng được chuyển sang `double` trước phép chia.

Một quick-fix “thêm kiểu double” ở biến nhận kết quả nhưng không đổi biểu thức không giải quyết được phép chia nguyên.

### 5.2. Widening và narrowing conversion

```java
int x = 1_500_000_000;
int y = x + x;          // Overflow theo int
long z = (long) x + x;  // Phép cộng diễn ra trên long
```

Chỉ cast **kết quả**:

```java
long z = (long) (x + x); // Overflow đã xảy ra trong int trước khi cast
```

khác với cast **toán hạng trước phép cộng**. Khi sửa cảnh báo overflow, cần xem kiểu của từng toán hạng và nơi promotion diễn ra.

### 5.3. Thu hẹp kiểu có thể mất thông tin

```java
long id = 4_500_000_000L;
int narrowed = (int) id;
```

Narrowing từ `long` xuống `int` có thể làm mất các bit cao. Nếu analyzer đề xuất cast để thỏa signature, phải kiểm tra miền giá trị, validation hoặc dùng kiểu đích phù hợp.

### 5.4. BigDecimal và độ chính xác

Với tính toán tiền tệ, thay `BigDecimal` bằng `double` có thể đưa sai số biểu diễn nhị phân vào phép tính. Ngược lại, dùng `new BigDecimal(0.1)` không giống `new BigDecimal("0.1")` vì constructor nhận double chuyển giá trị nhị phân đã có.

Bản sửa về kiểu số phải xem:
- Miền giá trị.
- Độ chính xác và scale.
- Quy tắc làm tròn.
- Overflow/underflow.
- Equality (`compareTo` và `equals` của `BigDecimal` có semantics khác nhau về scale).

## 6. Generic, wildcard và type erasure

Một sửa đổi generic có thể dời lỗi từ compile time sang runtime hoặc làm caller không còn biên dịch.

### 6.1. Raw type làm mất kiểm tra kiểu

```java
List values = new ArrayList();
values.add("hello");
values.add(42);

String name = (String) values.get(0);
String second = (String) values.get(1); // ClassCastException
```

Dùng generic:

```java
List<String> values = new ArrayList<>();
values.add("hello");
// values.add(42); // Compile-time error
```

giúp compiler bắt sai kiểu sớm hơn. Nhưng generic Java dùng type erasure; không thể mặc định mọi thông tin generic còn tồn tại ở runtime.

### 6.2. Invariance của generic

`List<Integer>` không phải subtype của `List<Number>`, dù `Integer` là subtype của `Number`.

```java
List<Integer> integers = new ArrayList<>();
// List<Number> numbers = integers; // Không hợp lệ
```

Dùng wildcard theo mục đích:

```java
static double sum(List<? extends Number> values) {
    double result = 0;
    for (Number value : values) {
        result += value.doubleValue();
    }
    return result;
}
```

`? extends Number` thuận cho đọc như Number; không thể thêm một giá trị Number tùy ý vào danh sách vì kiểu phần tử cụ thể chưa biết. Nếu sửa chữ ký method để “linh hoạt hơn”, phải xem cả khả năng ghi, đọc và caller.

### 6.3. Cast unchecked không sửa được hợp đồng kiểu

```java
@SuppressWarnings("unchecked")
static <T> T unsafe(Object value) {
    return (T) value;
}
```

Suppress warning chỉ làm compiler bớt báo. Nếu caller yêu cầu kiểu không tương thích, lỗi có thể xuất hiện ở call site khi cast do erasure được thực hiện. Một bản sửa đúng nên kiểm tra nguồn dữ liệu, thiết kế generic contract hoặc thực hiện validation có căn cứ.

## 7. Exception behavior: loại, thời điểm và đường truyền

Ngoại lệ là một phần của hành vi quan sát được. Một bản sửa có thể:

- Tạo exception mới.
- Đổi loại exception.
- Ném sớm hơn hoặc muộn hơn.
- Bắt exception mà trước đây caller nhận được.
- Để exception khác che mất exception ban đầu.
- Làm mất thông tin nguyên nhân hoặc suppressed exception.

### 7.1. Thêm null guard có thể đổi exception và thời điểm

Bản gốc:

```java
static String upper(String value) {
    return value.toUpperCase();
}
```

Bản sửa:

```java
static String upper(String value) {
    if (value == null) {
        throw new IllegalArgumentException("value is required");
    }
    return value.toUpperCase();
}
```

Bản sửa đổi NPE ngẫu nhiên thành IAE có thông điệp. Đây có thể là thiết kế tốt nếu hợp đồng method quy định null là input không hợp lệ. Nhưng caller/test đang bắt `NullPointerException` sẽ thay đổi hành vi; cần điều chỉnh contract và test tương ứng.

### 7.2. Catch rộng có thể che lỗi

```java
try {
    process();
} catch (Exception ex) {
    return fallback();
}
```

Bắt `Exception` có thể bắt cả nhiều loại exception không dự kiến từ `process()`, bao gồm runtime exceptions. Nếu bản sửa thay một catch cụ thể thành catch rộng để “không còn build fail”, lỗi lập trình có thể bị chuyển thành kết quả fallback.

Ngược lại, thu hẹp catch từ `Exception` thành `IOException` có thể để `RuntimeException` truyền ra. Cả hai thay đổi đều cần so sánh với hợp đồng.

### 7.3. Thứ tự catch quan trọng

```java
try {
    read();
} catch (FileNotFoundException ex) {
    handleMissing();
} catch (IOException ex) {
    handleIoFailure();
}
```

Subclass phải được bắt trước superclass. Đổi thứ tự có thể không biên dịch hoặc làm nhánh xử lý cụ thể không còn tới được. Một quick-fix tự sắp xếp catch cần được review cả semantics, không chỉ formatting.

### 7.4. Checked exception là một phần chữ ký API

Thêm `throws IOException` có thể buộc caller xử lý hoặc khai báo tiếp. Bỏ `throws` bằng cách wrap thành unchecked exception có thể thay đổi contract và cách caller phục hồi. Không coi thay đổi signature là sửa nội bộ nếu method được dùng từ module khác.

## 8. finally và try-with-resources: ngoại lệ có thể bị thay thế hoặc suppressed

### 8.1. return trong finally có thể che exception

```java
static int readValue() {
    try {
        throw new IllegalStateException("primary");
    } finally {
        return 1;
    }
}
```

`return` trong `finally` làm luồng return hoàn tất và có thể **che exception đang được ném**. Đây là một pattern nguy hiểm. Thêm `return` vào `finally` để thỏa một rule về return path không phải bản sửa an toàn.

### 8.2. Try-with-resources có semantics riêng

```java
try (InputStream input = Files.newInputStream(path)) {
    return input.readAllBytes();
}
```

Khi thân `try` ném exception và `close()` cũng ném exception, exception từ thân thường là exception chính; exception khi đóng được ghi vào danh sách **suppressed exceptions**. Nếu thân hoàn tất bình thường nhưng close ném exception, exception close có thể được truyền ra.

Chuyển từ `try/finally` sang try-with-resources thường giúp đóng tài nguyên đúng hơn, nhưng khi cần giữ hành vi exception, hãy kiểm tra:
- Có nhiều resource không, thứ tự đóng ra sao?
- `close()` có thể ném checked exception nào?
- Exception nào trở thành primary, exception nào suppressed?
- Có code cũ catch exception close riêng không?

### 8.3. Nhiều resource được đóng theo thứ tự ngược

```java
try (InputStream input = Files.newInputStream(path);
     BufferedInputStream buffered = new BufferedInputStream(input)) {
    return buffered.readAllBytes();
}
```

Resource được khởi tạo theo thứ tự khai báo và đóng theo thứ tự ngược. Nếu thứ tự đóng có ý nghĩa, không được đảo declaration một cách tùy tiện trong refactor.

## 9. Tác dụng phụ: method call không phải lúc nào cũng là phép tính thuần

Một biểu thức có thể thay đổi trạng thái bên ngoài, ghi log, gửi request, cập nhật DB, tiêu thụ iterator hoặc đọc đồng hồ. Khi refactor, đừng coi method call như một giá trị cố định.

### 9.1. Getter cũng có thể có tác dụng phụ

Tên `getValue()` không bảo đảm phương thức thuần. Nó có thể:
- Lazy-load dữ liệu từ ORM.
- Tăng metric.
- Đọc trạng thái volatile.
- Cập nhật cache.
- Ném exception.
- Thực hiện I/O hoặc kiểm tra quyền.

Không được tự giả định getter có thể gọi bao nhiêu lần tùy ý.

### 9.2. Ví dụ tăng số lần gọi

Bản gốc:

```java
if (service.isReady()) {
    start(service);
}
```

Bản sửa:

```java
if (service.isReady() && service.isReady()) {
    start(service);
}
```

Nếu `isReady()` thay đổi trạng thái, đọc clock hoặc gọi remote service, hai lần đánh giá không tương đương một lần. Ngay cả khi method thường trả cùng giá trị, nó có thể thất bại ở lần thứ hai.

### 9.3. Tách biểu thức thành biến cục bộ

```java
boolean ready = service.isReady();
if (ready) {
    start(service);
}
```

Biến cục bộ giúp ghi nhận kết quả một lần và dễ đọc. Nhưng nếu yêu cầu là đọc trạng thái mới nhất tại điểm điều kiện, việc cache có thể thay đổi semantics. Phải quyết định theo hợp đồng thời gian và concurrency.

### 9.4. Tác dụng phụ trong toán hạng

```java
int index = 0;
int value = values[index++] + values[index++];
```

Hai toán hạng có tác dụng phụ cập nhật `index`; Java đánh giá toán hạng theo thứ tự xác định từ trái sang phải. Tách/gộp biểu thức phải giữ đúng thứ tự và số lần tăng. Trong code thực tế, nên tách thành câu lệnh riêng để tránh khó review.

## 10. Số lần đánh giá: lặp, bỏ qua hay tính eager?

Một thay đổi quan trọng là số lần một biểu thức được đánh giá. Đặc biệt lưu ý:

- Getter hoặc method có tác dụng phụ.
- `Optional.orElse()` và `orElseGet()`.
- Toán tử short-circuit.
- Ternary và nhánh `if`.
- Stream pipeline lazy.
- Lambda và callback.
- Regex, parsing hoặc phép tính tốn kém.
- Giá trị đọc từ trạng thái dùng chung.

### 10.1. Optional.orElse() đánh giá fallback ngay

```java
String name = optionalName.orElse(loadDefaultName());
```

Đối số của `orElse()` được đánh giá trước khi method được gọi. Vì vậy `loadDefaultName()` chạy ngay cả khi Optional có giá trị.

Dùng:

```java
String name = optionalName.orElseGet(() -> loadDefaultName());
```

thì supplier chỉ được gọi khi Optional rỗng.

Hai cách chỉ tương đương nếu việc tính fallback không có tác dụng phụ/exception đáng kể hoặc chi phí không quan trọng. Nếu `loadDefaultName()` gửi request hoặc ném exception, khác biệt có thể quan sát được.

### 10.2. Ví dụ test số lần gọi

```java
AtomicInteger calls = new AtomicInteger();

String eager = Optional.of("present")
        .orElse(load(calls));

assertEquals(1, calls.get());
```

Ở đây `load(calls)` được gọi trước khi `orElse()` nhận đối số, nên counter tăng dù Optional có giá trị.

```java
AtomicInteger calls = new AtomicInteger();

String lazy = Optional.of("present")
        .orElseGet(() -> load(calls));

assertEquals(0, calls.get());
```

Với `orElseGet`, supplier không được gọi nếu Optional có giá trị. Đây là ví dụ trực tiếp để kiểm tra evaluation count.

### 10.3. && và || short-circuit

```java
if (account != null && account.isEnabled()) {
    proceed();
}

if (account == null || !account.isEnabled()) {
    reject();
}
```

- `&&`: vế phải chỉ chạy khi vế trái true.
- `||`: vế phải chỉ chạy khi vế trái false.

Thay bằng `&` hoặc `|` trên boolean làm cả hai vế được đánh giá. Nếu vế phải dereference, mutation hoặc I/O, hành vi thay đổi.

### 10.4. Ternary và if có thể thay đổi evaluation count nếu viết lại sai

Bản gốc:

```java
String label = condition ? buildPrimary() : buildFallback();
```

Chỉ một nhánh được gọi. Một bản sửa ngây thơ:

```java
String primary = buildPrimary();
String fallback = buildFallback();
String label = condition ? primary : fallback;
```

đánh giá cả hai method. Nếu một nhánh ném exception hoặc gây tác dụng phụ, hành vi khác rõ ràng.

## 11. Đánh giá biểu thức lặp và cache giá trị

Một refactor có thể gom lời gọi lặp thành biến tạm để tiết kiệm công việc. Điều này thường tốt khi biểu thức **thuần và ổn định**; nhưng có thể đổi hành vi nếu biểu thức phụ thuộc trạng thái.

### 11.1. Hai lần đọc map có thể không tương đương một lần

```java
if (map.get(key) != null) {
    return map.get(key).trim();
}
return fallback();
```

Bản sửa:

```java
String value = map.get(key);
if (value != null) {
    return value.trim();
}
return fallback();
```

Với `HashMap` không bị sửa đồng thời trong đoạn code, kết quả thường tương đương về giá trị. Nhưng nếu `map` là implementation có side effect, proxy hoặc bị thread khác thay đổi, số lần đọc giảm từ hai xuống một có thể thay đổi quan sát được. Cần xem loại map, concurrency và contract.

### 11.2. Cache có thể làm thay đổi tính mới của dữ liệu

```java
if (config.currentMode().equals("safe")) {
    execute(config.currentMode());
}
```

Nếu `currentMode()` đọc trạng thái mutable, hai lần gọi có thể trả giá trị khác. Bản sửa cache:

```java
String mode = config.currentMode();
if ("safe".equals(mode)) {
    execute(mode);
}
```

giữ cùng một snapshot trong method. Đây có thể là cải thiện đúng nếu requirement muốn dùng cùng một giá trị; nhưng nếu cần đọc mode mới tại thời điểm gọi `execute`, đó là thay đổi semantics. Hợp đồng phải quyết định.

### 11.3. Đừng tối ưu số lần gọi mà bỏ qua concurrency

`volatile` đảm bảo quy tắc visibility/order nhất định cho từng lần đọc/ghi, nhưng **hai lần đọc volatile có thể quan sát hai giá trị khác nhau** nếu thread khác cập nhật ở giữa. Lưu một lần đọc vào biến cục bộ tạo snapshot cho phần còn lại của method.

Nếu thay đổi này liên quan đến logic đồng bộ, cần test concurrency hoặc phân tích Java Memory Model; unit test tuần tự không đủ.

## 12. Stream API: lazy evaluation và side effects

Stream là nguồn gây nhầm lẫn phổ biến khi đánh giá số lần thực thi.

### 12.1. Intermediate operation chưa chắc chạy ngay

```java
Stream<String> stream = names.stream()
        .filter(name -> {
            System.out.println("checking " + name);
            return !name.isBlank();
        });
```

`filter` là intermediate operation; pipeline chưa được tiêu thụ thì predicate thường chưa được thực thi.

Khi gọi terminal operation:

```java
long count = stream.count();
```

pipeline mới được xử lý theo yêu cầu của terminal operation. Tối ưu hóa implementation có thể ảnh hưởng một số thao tác quan sát được; **không nên dựa vào `peek` hoặc side effect trong lambda như một hợp đồng thực thi bắt buộc** nếu API không bảo đảm.

### 12.2. Không dùng peek làm logic nghiệp vụ

```java
List<String> result = names.stream()
        .peek(this::writeAudit)
        .filter(this::isValid)
        .toList();
```

Nếu audit là yêu cầu nghiệp vụ bắt buộc, đặt side effect trong `peek` có thể không phải thiết kế vững chắc: pipeline có thể được tối ưu hoặc không được tiêu thụ theo cách người viết tưởng tượng. Dùng một bước xử lý có semantics rõ ràng hoặc vòng lặp khi side effect là phần quan trọng.

### 12.3. Stream không tái sử dụng được sau terminal operation

```java
Stream<String> stream = names.stream();
long count = stream.count();
List<String> values = stream.toList(); // IllegalStateException
```

Một quick-fix tách pipeline thành biến stream có thể vô tình dùng lại stream đã tiêu thụ. Nếu cần hai kết quả, tạo pipeline mới từ nguồn có thể tái duyệt hoặc thu thập một lần vào cấu trúc phù hợp.

### 12.4. Parallel stream làm side effect khó suy luận

Với parallel stream, thứ tự thực thi có thể không theo thứ tự encounter ở nhiều thao tác; lambda có thể chạy đồng thời. Không thay vòng lặp tuần tự bằng `parallelStream()` chỉ vì hiệu năng mà chưa kiểm tra thread safety, ordering và side effect.

## 13. Thay đổi thứ tự đánh giá có thể đổi kết quả và exception

Java có quy tắc evaluation order xác định cho các biểu thức. Refactor cần giữ thứ tự khi các phần có side effect hoặc có thể ném exception.

### 13.1. Đảo hai lời gọi không thuần

```java
int result = updateBalance() + chargeFee();
```

Java đánh giá toán hạng trái trước toán hạng phải. Nếu `updateBalance()` thay trạng thái mà `chargeFee()` đọc, đổi thứ tự hai lời gọi trong refactor có thể đổi kết quả.

### 13.2. Đưa lời gọi ra ngoài điều kiện

Bản gốc:

```java
if (enabled && verifyToken()) {
    dispatch();
}
```

Bản sửa:

```java
boolean valid = verifyToken();
if (enabled && valid) {
    dispatch();
}
```

Bản sửa gọi `verifyToken()` ngay cả khi `enabled` false. Nếu method gọi network, ghi audit hoặc ném exception, behavior khác.

Một cách giữ short-circuit:

```java
boolean valid = enabled && verifyToken();
if (valid) {
    dispatch();
}
```

Ở đây `verifyToken()` vẫn chỉ chạy khi `enabled` true. Tuy nhiên, nếu `enabled` có tác dụng phụ khi đọc hoặc có thể thay đổi đồng thời, vẫn phải xét contract của getter.

### 13.3. Ném exception sớm có thể ngăn side effect khác

```java
if (request == null) {
    throw new IllegalArgumentException("request");
}
auditAttempt();
process(request);
```

Thứ tự này đảm bảo request null bị từ chối trước khi audit. Nếu đổi thành audit trước rồi mới validate, một audit record được ghi ngay cả với request không hợp lệ. Đó có thể là chủ ý hoặc bug; phải ghi rõ.

## 14. Thay đổi thứ tự xử lý exception và side effect

Exception thường làm luồng điều khiển rẽ khỏi đường bình thường. Khi sửa catch/finally, hãy kiểm tra những side effect đã xảy ra trước điểm ném.

### 14.1. Side effect trước exception không tự rollback

```java
static void transfer(Account from, Account to, int amount) {
    from.debit(amount);
    to.credit(amount);
}
```

Nếu `to.credit()` ném exception sau khi `from.debit()` thành công, trạng thái có thể đã thay đổi một phần. Bọc `try/catch` rồi trả fallback không tự rollback `debit`.

Trong code thực tế, transaction boundary, compensation hoặc thiết kế atomic operation cần được xem xét. Một bản sửa chỉ thay exception handling có thể che trạng thái dở dang.

### 14.2. Catch rồi tiếp tục có thể tạo dữ liệu không nhất quán

```java
try {
    saveHeader();
    saveLines();
} catch (IOException ex) {
    log.warn("Could not save", ex);
}
publishSuccess();
```

Nếu `saveLines()` thất bại, `publishSuccess()` vẫn chạy. Bản sửa thêm catch để “không còn exception thoát ra” có thể làm hệ thống thông báo thành công dù dữ liệu lưu chưa hoàn chỉnh.

### 14.3. Exception suppression cần được giữ

Khi đóng nhiều resource hoặc cleanup nhiều bước, một exception cleanup có thể che exception gốc nếu viết `finally` không cẩn thận. Try-with-resources lưu các lỗi close như suppressed exceptions trong tình huống có primary exception.

Nếu chuyển từ try-with-resources sang `finally` thủ công, cần so sánh:
- Exception gốc có còn là primary không?
- Các lỗi cleanup có bị mất không?
- Tất cả resource có được thử đóng không?
- Close order có được giữ không?

## 15. API thay thế: cùng kiểu trả về không có nghĩa cùng semantics

Một quick-fix có thể đổi API mà kiểu trả về vẫn giống, nhưng contract khác.

| API/cặp thay thế | Khác biệt cần xem |
| --- | --- |
| `Objects.equals(a,b)` → `a.equals(b)` | Null behavior |
| `Optional.orElse(x)` → `orElseGet(s)` | Eager vs lazy evaluation |
| `List.of(x)` → `Arrays.asList(x)` | Mutability và null policy |
| `Stream.toList()` → `Collectors.toList()` | Contract mutability/implementation không giống nhau |
| `String ==` → `String.equals()` | Identity vs value equality |
| `int` → `long` | Promotion, overload, range và API signature |
| `catch (IOException)` → `catch (Exception)` | Phạm vi lỗi bị bắt |
| `new BigDecimal(double)` → `new BigDecimal(String)` | Giá trị thập phân chính xác khác nhau |

### 15.1. List.of() và Arrays.asList()

```java
List<String> immutable = List.of("a", "b");
List<String> fixedSize = Arrays.asList("a", "b");
```

- `List.of` trả list không sửa đổi và từ chối null.
- `Arrays.asList` trả list có kích thước cố định, hỗ trợ thay phần tử qua `set`, và phản ánh mảng backing theo contract của API.

Thay API để làm một warning generic biến mất có thể đổi khả năng mutation và xử lý null. Nếu caller gọi `add`, `set` hoặc truyền phần tử null, hành vi khác.

### 15.2. String == và String.equals

```java
String a = new String("ready");
String b = new String("ready");

boolean sameObject = a == b;       // false
boolean sameText = a.equals(b);    // true
```

Thay `==` bằng `equals` thường đúng khi so sánh nội dung. Nhưng nếu code đang cố ý so sánh identity, chẳng hạn object sentinel hoặc interned identity theo contract đặc biệt, phải xem mục đích trước khi chấp nhận fix.

### 15.3. Stream.toList() và Collectors.toList()

Không nên dựa vào implementation cụ thể hoặc giả định cả hai luôn trả list mutable. Nếu caller cần mutable list, hãy biểu đạt rõ:

```java
List<String> mutable = stream.collect(
        Collectors.toCollection(ArrayList::new));
```

Chọn API theo **hợp đồng mutability** cần thiết, không chỉ theo số ký tự hoặc cảnh báo style.

## 16. Đánh giá quick-fix của IDE và analyzer

Quick-fix là đề xuất thay đổi code dựa trên rule. Có thể chia:

- **Mechanical fix:** thay đổi cấu trúc đơn giản, semantics thường dễ chứng minh (ví dụ thêm import cụ thể thay wildcard).
- **Contextual fix:** cần hiểu null contract, ownership hoặc exception contract.
- **Behavior-changing fix:** chủ động đổi output/exception/side effects theo quyết định nghiệp vụ.
- **Potentially unsafe fix:** thay kiểu, thay API, di chuyển call hoặc thay control flow mà chưa đủ thông tin.

### 16.1. Bốn câu hỏi trước khi apply

1. Rule đang cảnh báo thuộc tính nào?
2. Quick-fix thay đổi token/syntax hay thay đổi control/data flow?
3. Có thể thay overload, type inference, exception, side effect hoặc evaluation count không?
4. Test nào có thể phân biệt bản cũ và bản sửa ở những trường hợp quan trọng?

### 16.2. Không áp dụng hàng loạt chỉ dựa vào số finding giảm

Một IDE có thể đề xuất “replace with Optional”, “simplify boolean expression” hoặc “use method reference”. Mỗi phép sửa có thể thay đổi:
- Khi nào supplier/lambda chạy.
- Exception nào được ném.
- Kiểu đích của lambda.
- Thứ tự gọi method.
- Null handling.
- Allocation hoặc mutability.

Nếu một batch fix chạm hàng trăm file, nên chia nhóm theo rule, review sample diff và chạy test phù hợp. Một lần build xanh không tự chứng minh mọi thay đổi tương đương.

## 17. Thiết kế test hồi quy cho bốn trục

Test phải xác nhận **hành vi cần giữ** và **hành vi cố ý thay đổi**.

### 17.1. Kiểm tra kiểu và giá trị biên

Ví dụ chia số:

```java
@Test
void averageUsesFractionalDivision() {
    assertEquals(2.5, average(5, 2));
}
```

Bổ sung các giá trị biên:
- 0, âm, dương.
- `Integer.MIN_VALUE`, `Integer.MAX_VALUE`.
- Giá trị lớn hơn miền `int` nếu chuyển sang `long`.
- Null nếu API dùng wrapper.
- Giá trị gây rounding/precision issue.

### 17.2. Kiểm tra exception type và thời điểm

```java
@Test
void nullInputIsRejectedByContract() {
    assertThrows(IllegalArgumentException.class,
            () -> upper(null));
}
```

Nếu bản sửa đổi contract từ NPE sang IAE, test cần xác nhận **exception mới được mong đợi**. Nếu contract yêu cầu NPE, không viết test chấp nhận IAE chỉ vì code mới pass.

### 17.3. Kiểm tra side effect bằng spy/counter

```java
@Test
void fallbackIsNotEvaluatedWhenValueExists() {
    AtomicInteger calls = new AtomicInteger();

    String result = Optional.of("present")
            .orElseGet(() -> {
                calls.incrementAndGet();
                return "fallback";
            });

    assertEquals("present", result);
    assertEquals(0, calls.get());
}
```

Counter cho phép xác minh **supplier không được gọi**. Với side effect quan trọng, có thể dùng spy/fake để kiểm tra số lần gọi và thứ tự.

### 17.4. Kiểm tra thứ tự sự kiện

```java
@Test
void validatesBeforeAudit() {
    List<String> events = new ArrayList<>();

    assertThrows(IllegalArgumentException.class, () ->
            service.process(null, () -> events.add("audit")));

    assertTrue(events.isEmpty());
}
```

Test minh họa rằng input null bị từ chối trước khi audit callback chạy. Phải thay `service` bằng implementation thật trong dự án.

### 17.5. Không test quá nhiều chi tiết nội bộ

Đếm số lần một helper private được gọi có thể khiến test giòn nếu refactor nội bộ nhưng hành vi quan sát được không đổi. Chỉ assert evaluation count khi nó là **một phần contract hoặc có tác dụng phụ/chi phí quan trọng**. Nếu method thuần, việc compiler/JIT tối ưu không nên ảnh hưởng correctness test.

## 18. Property-based, differential và metamorphic testing

Ngoài unit test ví dụ cụ thể, có thể dùng các chiến lược mạnh hơn.

### 18.1. Property-based testing

Thay vì chỉ test một giá trị, sinh nhiều input trong miền hợp lệ và kiểm tra bất biến:

```java
@Property
void normalizedValueIsNeverNull(@ForAll String input) {
    assertNotNull(normalize(input));
}
```

Đây là ví dụ dùng thư viện property-based testing; cần thêm dependency/engine phù hợp mới chạy được. Property phải đúng với đặc tả: nếu `normalize(null)` được phép trả null thì assertion này không hợp lệ.

### 18.2. Differential testing trước/sau

Chạy cùng bộ input lên bản gốc và bản sửa, rồi so sánh:
- Giá trị trả về.
- Loại exception và cause.
- Side-effect log hoặc trạng thái.
- Số lần gọi collaborator.
- Thứ tự sự kiện.
- Output serialization nếu API có hợp đồng.

Không so sánh máy móc mọi khác biệt nếu bản sửa chủ động thay đổi contract; phải đánh dấu **expected difference** rõ ràng.

### 18.3. Metamorphic testing

Một biến đổi đầu vào/đầu ra có quan hệ dự kiến:
- Đổi tên biến cục bộ không đổi kết quả.
- Thêm comment không đổi findings của rule AST.
- Với `normalize`, chuẩn hóa hai lần có thể idempotent nếu đó là contract.
- Thay một giá trị không liên quan không đổi kết quả tính toán.

Metamorphic relation cần được chứng minh từ requirement, không chỉ là phỏng đoán.

### 18.4. Mutation testing cho rule và test

Có thể cố ý:
- Bỏ null guard.
- Đổi `&&` thành `&`.
- Thay parameterized SQL bằng nối chuỗi.
- Xóa `close()` hoặc chuyển code ra ngoài `try`.
- Đổi `orElseGet` thành `orElse`.

Nếu test không phát hiện thay đổi đáng lẽ sai, bộ test có thể chưa kiểm tra thuộc tính cần bảo vệ. Mutation phải nằm trong fixture hoặc working copy cách ly.

## 19. Ví dụ tổng hợp: một bản sửa làm mất short-circuit

Mã ban đầu:

```java
static boolean canProceed(Session session) {
    return session != null && session.isAuthorized();
}
```

Một analyzer/formatter đề xuất:

```java
static boolean canProceed(Session session) {
    return session != null & session.isAuthorized();
}
```

### 19.1. Phân tích trước và sau

| Thuộc tính | Bản gốc && | Bản sửa & |
| --- | --- | --- |
| Kiểu kết quả | boolean | boolean |
| Đánh giá vế phải khi session null | Không | Có |
| Exception khi session null | Không phát sinh từ `isAuthorized()` | Có thể NPE |
| Số lần gọi `isAuthorized()` | 0 hoặc 1 | 1 |
| Hành vi authorization | Short-circuit đúng | Có thể lỗi trước kết quả |

### 19.2. Test phân biệt

```java
@Test
void nullSessionDoesNotCallAuthorizationMethod() {
    assertFalse(canProceed(null));
}
```

Test trên đủ phát hiện NPE trong trường hợp null, nhưng nếu cần chứng minh số lần gọi collaborator, dùng spy/mock hoặc một `Session` fake có counter.

### 19.3. Kết luận review

Bản sửa không được chấp nhận chỉ vì compiler vẫn biên dịch và kiểu kết quả không đổi. Nó phá **evaluation semantics** và có thể tạo NPE. Đây là ví dụ điển hình cho việc kiểm tra đủ bốn trục: kiểu giống nhau, exception khác, side effect/call count khác.

## 20. Ví dụ tổng hợp: thay đổi kiểu làm đổi overflow

Bản gốc:

```java
static long total(int price, int quantity) {
    return price * quantity;
}
```

Hai toán hạng là `int`, vì vậy phép nhân được thực hiện trong `int` trước khi widen sang `long`. Nếu tích vượt miền `int`, kết quả bị overflow.

Bản sửa:

```java
static long total(int price, int quantity) {
    return (long) price * quantity;
}
```

Giờ phép nhân thực hiện trên `long`. Đây là bản sửa đúng nếu requirement là tính tích trong miền `long`, nhưng nó **thay đổi kết quả** với các input gây overflow trước đây. Hãy kiểm tra:
- Input hợp lệ lớn nhất.
- Output API có phải `long` không.
- Có downstream serialization/database column đủ rộng không.
- Có yêu cầu từ chối overflow thay vì wrap không.

Nếu cần phát hiện overflow:

```java
static long totalExact(int price, int quantity) {
    return Math.multiplyExact((long) price, quantity);
}
```

`multiplyExact` ném `ArithmeticException` khi kết quả vượt miền `long`. Đây là một contract khác với phép nhân wraparound. Bản sửa phải chọn semantics theo yêu cầu nghiệp vụ, không theo cảm giác “kiểu lớn hơn chắc chắn an toàn”.

## 21. Ví dụ tổng hợp: try/finally và suppressed exception

Bản thủ công:

```java
static void write(Path path) throws IOException {
    OutputStream out = Files.newOutputStream(path);
    try {
        writeData(out);
    } finally {
        out.close();
    }
}
```

Bản sửa:

```java
static void write(Path path) throws IOException {
    try (OutputStream out = Files.newOutputStream(path)) {
        writeData(out);
    }
}
```

Try-with-resources thường là lựa chọn tốt. Nhưng khi đánh giá bản sửa:
- `writeData` có thể ném exception nào?
- `close()` có thể ném exception nào?
- Bản cũ nếu close ném có che exception từ `writeData` không?
- Bản mới giữ primary exception và suppressed exception thế nào?
- Có thêm resource nào và thứ tự đóng có đúng không?

Một regression test có thể dùng resource fake mà `write` và `close` đều ném, rồi xác minh exception chính và `getSuppressed()`. Điều này kiểm tra **exception semantics**, không chỉ việc stream đã được đóng.

## 22. Các lỗi review thường gặp

| Nhận định sai | Vì sao sai | Cách review tốt hơn |
| --- | --- | --- |
| “Compiler pass nên không đổi hành vi” | Compiler chỉ xác nhận tính hợp lệ theo type/language rules | Kiểm tra overload, conversion, control flow và runtime effects |
| “Cùng kiểu trả về thì tương đương” | Exception, mutation và evaluation count có thể khác | So sánh hợp đồng quan sát được |
| “Thêm null guard luôn an toàn” | Có thể đổi API contract hoặc side-effect order | Xác định ý nghĩa null và caller |
| “Gom lời gọi lặp luôn tốt” | Có thể thay đổi snapshot/timing/concurrency | Xác minh method thuần và trạng thái |
| “Catch Exception để tránh lỗi” | Có thể che bug và tiếp tục trạng thái dở dang | Bắt loại cụ thể, truyền hoặc phục hồi đúng |
| “Có close() là không leak” | Có đường exception bỏ qua close | Xét exceptional CFG/ownership |
| “Optional luôn lazy” | `orElse` eager; `orElseGet` lazy | Đếm supplier invocation |
| “Refactor stream tương đương vòng lặp” | Lazy/parallel/ordering và side effects khác | Test output, order, execution semantics |
| “Quick-fix của IDE chắc đúng” | Fix dựa trên heuristic và context hạn chế | Review diff và test thuộc tính |
| “Không còn finding là đã sửa đúng” | Rule có thể bị tắt, suppress hoặc scope đổi | Kiểm tra config và bằng chứng sau sửa |

## 23. Mẫu checklist review một bản sửa

```text
FIX_ID:
  Ticket / PR / commit:

ORIGINAL_FINDING:
  Rule ID / tool version / location:

INTENDED_PROPERTY:
  Thuộc tính cần giữ hoặc thay đổi có chủ ý:

TYPE_REVIEW:
  Static type before/after:
  Overload / generic / boxing:
  Numeric conversion / precision:

EXCEPTION_REVIEW:
  Exceptions before/after:
  Catch / finally / resource close:
  Timing / primary / suppressed:

SIDE_EFFECT_REVIEW:
  State mutation:
  I/O / logging / remote calls:
  Ordering:

EVALUATION_REVIEW:
  Calls/expressions before:
  Calls/expressions after:
  Short-circuit / lazy behavior:

TEST_EVIDENCE:
  Valid input:
  Boundary input:
  Exception test:
  Side-effect/call-count test:
  Differential/property test:

STATIC_ANALYSIS:
  Same rules/config/scope?
  Finding resolved or suppressed?
  Analysis complete?

DECISION:
  ACCEPT / REVISE / NEEDS_MORE_EVIDENCE
  Reviewer:
  Remaining limitations:
```

Không cần điền tất cả trường cho một thay đổi một dòng vô hại. Nhưng nếu bản sửa chạm kiểu, exception hoặc side effect, **trường liên quan phải có bằng chứng**.

## 24. Bài tập thực hành có lời giải

### Bài 1 — && thành &

```java
if (account != null && account.isOpen()) {
    settle(account);
}
```

Một quick-fix đổi `&&` thành `&`.

**Yêu cầu:** xác định trục bị ảnh hưởng và phản ví dụ.

**Gợi ý đáp án:** cả hai trả boolean nhưng `&` đánh giá cả hai vế. Với `account == null`, `account.isOpen()` có thể ném NPE. Đây là thay đổi evaluation count/control flow và exception behavior.

### Bài 2 — Objects.equals thành equals

```java
if (Objects.equals(expected, actual)) {
    accept();
}
```

**Yêu cầu:** khi nào thay bằng `expected.equals(actual)` là không an toàn?

**Gợi ý đáp án:** khi `expected` có thể null. `Objects.equals` hỗ trợ hai toán hạng null; gọi instance method trên null ném NPE. Cần xác minh precondition non-null trước khi thay.

### Bài 3 — orElse và orElseGet

Một fallback method gọi remote API và có thể ném IOException được wrap thành runtime exception. Optional thường có giá trị.

**Yêu cầu:** phân biệt số lần đánh giá và exception behavior.

**Gợi ý đáp án:** đối số `orElse(load())` được đánh giá eager dù Optional có giá trị; `orElseGet(() -> load())` chỉ gọi khi Optional rỗng. Thay bằng `orElseGet` có thể tránh side effect/exception không cần thiết.

### Bài 4 — Integer thành int

Một method nhận `Integer` và trả trực tiếp về `int`.

**Yêu cầu:** exception có thể xuất hiện ở đâu?

**Gợi ý đáp án:** unboxing null ném NPE trong method. Nếu đổi signature sang `int`, caller truyền wrapper null có thể ném NPE tại call site khi unbox. Kiểu API và vị trí lỗi thay đổi.

### Bài 5 — Cast sau phép cộng

```java
int a = Integer.MAX_VALUE;
int b = 1;
long result = (long) (a + b);
```

**Yêu cầu:** kết quả có giữ được tổng toán học không? Viết lại.

**Gợi ý đáp án:** không; `a+b` overflow trong int trước khi cast. Viết `(long) a + b` để phép cộng thực hiện trên long. Nếu cần báo overflow, dùng `Math.addExact` với kiểu phù hợp.

### Bài 6 — Thay catch IOException bằng catch Exception

**Yêu cầu:** rủi ro gì?

**Gợi ý đáp án:** catch rộng có thể nuốt RuntimeException/bug lập trình và chạy fallback sai. Xem contract phục hồi, loại exception được dự kiến và trạng thái side effect trước khi catch.

### Bài 7 — close trong finally

```java
InputStream in = open();
try {
    consume(in);
} finally {
    in.close();
}
```

**Yêu cầu:** vì sao chuyển sang try-with-resources có thể cải thiện exception behavior?

**Gợi ý đáp án:** try-with-resources xử lý close trên đường thoát và giữ exception từ thân làm primary, close failure được suppressed khi có primary. Cần test nhiều exception và thứ tự resource.

### Bài 8 — Gọi getter hai lần

Một getter đọc giá trị từ volatile field và có thể bị thread khác cập nhật.

**Yêu cầu:** cache vào biến local có tương đương không?

**Gợi ý đáp án:** không nhất thiết. Hai lần đọc có thể thấy hai giá trị; cache tạo một snapshot. Chọn theo yêu cầu consistency và concurrency, không chỉ tối ưu hiệu năng.

### Bài 9 — List.of thành Arrays.asList

**Yêu cầu:** liệt kê ít nhất hai khác biệt có thể ảnh hưởng caller.

**Gợi ý đáp án:** null: `List.of` từ chối null, `Arrays.asList` cho phép; mutability: `List.of` không sửa đổi, `Arrays.asList` có kích thước cố định và cho phép `set`. Còn có quan hệ với backing array.

### Bài 10 — Stream và peek

Một method ghi audit trong `peek` rồi gọi `count()` trên stream đã lọc.

**Yêu cầu:** có thể dựa vào side effect trong peek như bảo đảm audit không?

**Gợi ý đáp án:** không nên. Stream lazy và implementation có thể tối ưu một số pipeline; side effect trong behavioral parameter không phải nền tảng vững cho logic nghiệp vụ bắt buộc. Tách audit thành thao tác có semantics rõ ràng.

### Bài 11 — Tăng số lần gọi để kiểm tra

Một method `verify()` có side effect tăng counter. Bản gốc gọi một lần, bản sửa gọi hai lần trong điều kiện.

**Yêu cầu:** test nào chứng minh regression?

**Gợi ý đáp án:** dùng fake/spy hoặc `AtomicInteger`, gọi method qua đường cần kiểm tra và assert counter bằng 1. Đồng thời kiểm tra kết quả/exception nếu lần gọi thứ hai có thể khác.

### Bài 12 — Quick-fix thêm null fallback

Method trả `0` khi input null để hết cảnh báo.

**Yêu cầu:** cần hỏi gì trước khi chấp nhận?

**Gợi ý đáp án:** null có hợp lệ không? `0` có ý nghĩa nghiệp vụ nào? Caller có đang dựa vào exception để phát hiện vi phạm contract không? API documentation/test có cần đổi? Nếu null là lỗi, fail-fast có thể phù hợp hơn.

### Bài 13 — Bản sửa làm thay đổi exception timing

Bản gốc chỉ gọi `load()` khi `enabled` true; bản sửa tính `load()` trước rồi mới kiểm tra flag.

**Yêu cầu:** nêu khác biệt.

**Gợi ý đáp án:** bản sửa có thể gọi I/O và ném exception ngay cả khi disabled; side effect và số lần đánh giá thay đổi. Đưa lời gọi trở lại vế phải short-circuit nếu contract yêu cầu.

### Bài 14 — Review tổng hợp

Một refactor:
- Đổi `Integer` thành `int`.
- Thay `orElseGet` bằng `orElse`.
- Bắt `Exception` thay vì `IOException`.
- Cache kết quả getter.

**Yêu cầu:** lập bốn nhóm test cần có.

**Gợi ý đáp án:** (1) null/unboxing và compile/caller tests; (2) counter chứng minh fallback evaluation count; (3) test IOException và RuntimeException để xác minh catch behavior; (4) fake/volatile/concurrency test để xác minh snapshot semantics của getter. Bổ sung test kết quả nghiệp vụ và static analysis sau sửa.

## 25. Checklist trước khi chấp nhận bản sửa

- [ ] Requirement/hợp đồng của method đã rõ.
- [ ] Kiểu tĩnh, kiểu runtime và overload resolution không đổi ngoài dự kiến.
- [ ] Boxing/unboxing và nullability được kiểm tra.
- [ ] Numeric promotion, overflow, narrowing, precision và rounding được xem xét.
- [ ] Generic variance, wildcard, erasure và unchecked cast được hiểu.
- [ ] Loại exception, thời điểm ném, catch propagation và suppressed exception được kiểm tra.
- [ ] finally không vô tình che exception hoặc return.
- [ ] Resource ownership và close order được giữ đúng.
- [ ] Tác dụng phụ I/O, mutation, logging, metrics, remote call không bị thêm/bỏ ngoài ý muốn.
- [ ] Thứ tự đánh giá operand và điều kiện short-circuit được giữ.
- [ ] Số lần getter, supplier, callback và method call được so sánh.
- [ ] Eager/lazy behavior của Optional, Stream và lambda được xác minh.
- [ ] Concurrency/volatile snapshot semantics được xem xét nếu liên quan.
- [ ] Test có input hợp lệ, biên, null và exception phù hợp.
- [ ] Có test side effect/call count khi đó là một phần contract.
- [ ] Có differential/property/mutation test nếu thay đổi rộng hoặc rule phức tạp.
- [ ] Static analysis chạy lại trên cùng scope/config; finding được xử lý đúng, không chỉ suppress.
- [ ] Mọi thay đổi contract được ghi nhận và caller liên quan được kiểm tra.

## 26. Tổng kết

1. **Một bản sửa không được đánh giá chỉ bằng việc cảnh báo biến mất.** Phải kiểm tra kiểu, ngoại lệ, tác dụng phụ và số lần đánh giá.
2. **Kiểu tĩnh ảnh hưởng overload resolution và conversion.** Thay wrapper bằng primitive, cast, generic hoặc kiểu số có thể đổi compile behavior và runtime exception.
3. **Ngoại lệ là một phần contract.** Catch rộng, null guard, finally và try-with-resources có thể thay loại, thời điểm và quan hệ primary/suppressed.
4. **Method call có thể có tác dụng phụ.** Không mặc định getter, supplier, callback hoặc phép đọc trạng thái là thuần và có thể lặp tùy ý.
5. **Số lần và thứ tự đánh giá rất quan trọng.** `&&`/`||` short-circuit; `&`/`|` trên boolean đánh giá cả hai vế; `orElse` eager còn `orElseGet` lazy.
6. **Stream lazy và có semantics riêng.** Không dựa vào `peek` cho side effect bắt buộc, không tái sử dụng stream đã tiêu thụ và thận trọng với parallel execution.
7. **Bản sửa có thể chủ động thay đổi contract**, nhưng phải chỉ ra thay đổi mong muốn, cập nhật tài liệu/caller và có test tương ứng.
8. **Test hồi quy cần đo hành vi quan sát được:** giá trị, exception, side effect, thứ tự, call count và trạng thái tài nguyên.
9. **Static analyzer và quick-fix là công cụ hỗ trợ review.** Chúng không tự biết mọi contract nghiệp vụ hoặc concurrency assumptions của ứng dụng.

Khi review một bản sửa Java, hãy tự hỏi: **“Compiler sẽ hiểu biểu thức mới thành kiểu gì, đường exception thay đổi ra sao, tác dụng phụ nào xảy ra và mỗi phần được đánh giá bao nhiêu lần?”**. Trả lời được bốn câu hỏi đó giúp phân biệt một bản sửa chỉ làm sạch cảnh báo với một bản sửa thực sự đáp ứng hợp đồng của chương trình.

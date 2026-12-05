# Lời gọi không có đối số, một đối số hoặc nhiều đối số

## 1. Varargs giải quyết vấn đề gì?

`Varargs` (*variable arity parameters*) là cú pháp tham số có số lượng đối số thay đổi, được đưa vào Java 5 và vẫn được dùng phổ biến trong Java hiện đại. Một phương thức có thể nhận **không có**, **một** hoặc **nhiều** giá trị ở vị trí tham số varargs mà người gọi không cần tự tạo mảng cho mỗi lần gọi.

Ví dụ, thay vì phải viết nhiều overload `log(String a)`, `log(String a, String b)`, `log(String a, String b, String c)`, ta có thể định nghĩa một phương thức nhận `String... messages`. Cách này đặc biệt phù hợp cho các thao tác gom nhiều phần tử cùng kiểu như ghi thông điệp, tạo tập hợp, tính tổng hoặc xây dựng câu truy vấn có số tham số biến đổi.

Bài học tập trung vào quy tắc lời gọi varargs khi số lượng đối số thay đổi. Sau khi học, bạn có thể:

- Phân biệt chính xác lời gọi có **0, 1, N** đối số varargs và số phần tử thực tế của mảng mà phương thức nhận.
- Nhận ra khác biệt giữa truyền **các phần tử riêng lẻ** và truyền **một mảng có sẵn**.
- Xử lý trường hợp `null`, mảng rỗng và mảng chứa một phần tử `null`.
- Hiểu cách compiler lựa chọn phương thức khi có overload varargs, tránh lời gọi mơ hồ.
- Thiết kế API varargs dễ gọi, an toàn và không dựa trên những hành vi lỗi thời.

## 2. Khai báo và quy tắc cú pháp

Tham số varargs có dạng `Kiểu... tênThamSố`, ví dụ:

```java
public static int sum(int... values) {
    int total = 0;
    for (int value : values) {
        total += value;
    }
    return total;
}
```

`int... values` cho phép phương thức được gọi với số lượng đối số nguyên thủy `int` thay đổi. Trong phần thân phương thức, `values` hoạt động như **mảng `int[]`**, vì vậy có thể dùng `values.length`, truy cập `values[index]` hoặc duyệt bằng `for-each`.

Quy tắc khai báo cần nhớ:

1. Mỗi phương thức/constructor có **tối đa một** tham số varargs.
2. Tham số varargs **phải nằm ở vị trí cuối cùng** trong danh sách tham số.
3. Các tham số cố định được khai báo trước varargs vẫn **bắt buộc** tại điểm gọi.
4. Varargs là cú pháp cho lời gọi phương thức; trong thân phương thức, nó vẫn là **mảng**.

Ví dụ hợp lệ:

```java
static void record(String category, long... ids) {
    System.out.println(category + ": " + ids.length);
}

record("orders");             // category + 0 phần tử varargs
record("orders", 100L);       // category + 1 phần tử varargs
record("orders", 100L, 200L); // category + 2 phần tử varargs
```

`record()` không hợp lệ vì thiếu đối số bắt buộc `category`.

Các khai báo dưới đây là **không hợp lệ**:

```java
// static void wrong(int... ids, String category) { }
// static void wrongAgain(int... ids, long... timestamps) { }
```

Trong cả hai trường hợp, varargs không tuân thủ quy tắc chỉ có một tham số biến thiên ở cuối danh sách.

## 3. Lời gọi có 0, 1 hoặc nhiều đối số

Đây là khác biệt trực quan nhất khi dùng varargs. Đoạn mã dưới có thể chạy độc lập:

```java
import java.util.Arrays;

public class VarargsCallDemo {
    static void inspect(String label, int... values) {
        System.out.println(
                label + ": length=" + values.length
                + ", values=" + Arrays.toString(values));
    }

    public static void main(String[] args) {
        inspect("zero");
        inspect("one", 7);
        inspect("many", 7, 8, 9);
    }
}
```

Kết quả:

```text
zero: length=0, values=[]
one: length=1, values=[7]
many: length=3, values=[7, 8, 9]
```

| Lời gọi | Đối số cung cấp cho `int... values` | `values.length` | Diễn giải |
| --- | --- | --- | --- |
| `inspect("zero")` | Không có | `0` | Mảng varargs rỗng |
| `inspect("one", 7)` | Một giá trị `int` | `1` | Mảng gồm một phần tử |
| `inspect("many", 7, 8, 9)` | Ba giá trị `int` | `3` | Mảng gồm ba phần tử |
| `inspect("array", new int[]{7, 8})` | Một mảng `int[]` | `2` | Truyền mảng ở dạng lời gọi có số đối số cố định |

Điểm dễ nhầm: trong `inspect("array", new int[]{7, 8})` có **một biểu thức đối số** sau `label`, nhưng biểu thức này là một **mảng có hai phần tử**; giá trị `values.length` bằng `2` chứ không phải `1`.

### 3.1. Không có đối số không đồng nghĩa với `null`

```java
static void printCount(String... items) {
    System.out.println(items.length);
}

printCount();                      // 0
printCount(new String[0]);         // 0
printCount("A");                   // 1
printCount("A", "B", "C");         // 3
```

Một lời gọi `printCount()` hợp lệ tạo tình huống trong đó phương thức nhận mảng rỗng **khác `null`**. Nếu phương thức đã có hợp đồng nhận được ít nhất một phần tử, phải kiểm tra `items.length == 0` và xử lý theo yêu cầu nghiệp vụ.

Ví dụ:

```java
static String firstOrDefault(String fallback, String... values) {
    return values.length == 0 ? fallback : values[0];
}

System.out.println(firstOrDefault("N/A"));               // N/A
System.out.println(firstOrDefault("N/A", "ready"));      // ready
```

Lời gọi rỗng có thể hợp lệ về ngôn ngữ, nhưng **ý nghĩa** của tập phần tử rỗng do API quyết định: tổng của tập rỗng có thể là `0`, còn thao tác “lấy phần tử đầu tiên” cần quy tắc fallback hoặc báo lỗi rõ ràng.

## 4. Compiler chuyển varargs thành mảng như thế nào?

Tham số varargs của Java **có kiểu mảng tại thời điểm chạy**. Có thể hình dung:

```java
static void addAll(int... numbers) {
    System.out.println(numbers.length);
}

addAll();       // tương ứng về mặt ngữ nghĩa với addAll(new int[0])
addAll(3);      // tương ứng với addAll(new int[]{3})
addAll(3, 4);   // tương ứng với addAll(new int[]{3, 4})
```

Khi compiler chọn **variable arity invocation**, nó chuẩn bị một mảng chứa các đối số ở phần varargs, có số phần tử bằng số biểu thức đối số varargs. Các biểu thức được đánh giá theo quy tắc lời gọi phương thức thông thường; nếu đối số cần chuyển kiểu, compiler áp dụng chuyển đổi thích hợp trước khi gán vào mảng.

Sơ đồ:

```text
addAll()            -> numbers: int[0]      -> length = 0
addAll(3)           -> numbers: int[]{3}     -> length = 1
addAll(3, 4)        -> numbers: int[]{3, 4}  -> length = 2
addAll(new int[]{3, 4})
                    -> numbers: int[]{3, 4}  -> length = 2
                       (mảng được truyền trực tiếp)
```

Đây là **mô hình ngữ nghĩa**, không phải cam kết JVM luôn tạo một đối tượng mảng mới trên heap; JIT có thể tối ưu trong những điều kiện thích hợp. Điều quan trọng cho lập trình viên là phương thức quan sát tham số varargs như một mảng.

### 4.1. Truyền mảng có sẵn khác với truyền các phần tử

```java
static void changeFirst(String... labels) {
    if (labels.length > 0) {
        labels[0] = "updated";
    }
}

String[] source = {"original", "next"};
changeFirst(source);
System.out.println(source[0]); // updated

changeFirst("original", "next"); // lời gọi dùng các giá trị riêng lẻ
```

Ở `changeFirst(source)`, kiểu `String[]` khớp trực tiếp với tham số mảng; phương thức nhận **cùng mảng** do người gọi đưa vào. Sửa phần tử sẽ làm thay đổi dữ liệu của người gọi. Với `changeFirst("original", "next")`, phương thức nhận mảng varargs tương ứng với các đối số được cung cấp; không có mảng `source` bên ngoài bị sửa.

**Nguyên tắc thiết kế:** phương thức varargs thông thường nên coi mảng đầu vào là dữ liệu chỉ đọc, trừ khi hợp đồng API nói rõ rằng nó sửa mảng. Nếu cần giữ mảng sau khi phương thức kết thúc hoặc đưa cho tác vụ bất đồng bộ, hãy cân nhắc sao chép phòng vệ.

```java
import java.util.Arrays;

static String[] retainedCopy(String... labels) {
    return Arrays.copyOf(labels, labels.length);
}
```

Hàm trên trả về mảng riêng, tránh lưu trực tiếp tham chiếu mảng của người gọi. `Arrays.copyOf` là API có từ Java 6 nhưng vẫn là lựa chọn hiện đại; việc hiểu varargs vẫn có hiệu lực từ Java 5. Với code cần biên dịch đúng Java 5, có thể dùng `labels.clone()` để sao chép mảng.

## 5. Một giá trị `null` và mảng `null` là hai trường hợp khác nhau

Với varargs kiểu tham chiếu, `null` đòi hỏi chú ý đặc biệt:

```java
static void describe(String... parts) {
    if (parts == null) {
        System.out.println("null array");
        return;
    }
    System.out.println("length=" + parts.length);
}

describe();                   // length=0
describe((String) null);      // length=1, mảng chứa một null
describe((String[]) null);    // null array
describe(new String[]{null}); // length=1
```

Khi truyền `(String) null`, biểu thức đối số có kiểu `String`, nên lời gọi varargs tạo một mảng một phần tử chứa `null`. Khi truyền `(String[]) null`, kiểu đối số đã là kiểu mảng, vì vậy lời gọi truyền **một tham chiếu mảng `null`**.

Với một phương thức duy nhất `describe(String... parts)`, lời gọi `describe(null)` cũng có thể được hiểu là truyền một mảng `String[]` bằng `null` trong pha xét lời gọi có số đối số cố định; trình biên dịch `javac` thường phát cảnh báo về lời gọi varargs không chính xác. Tránh cú pháp mơ hồ này: hãy viết `(String) null` hoặc `(String[]) null` để thể hiện chủ đích.

| Ý định | Cú pháp nên dùng | Trạng thái nhận được |
| --- | --- | --- |
| Không cung cấp phần tử | `describe()` | Mảng rỗng, `length == 0` |
| Cung cấp một phần tử `null` | `describe((String) null)` | Mảng một phần tử `null` |
| Cung cấp một mảng rỗng | `describe(new String[0])` | Mảng rỗng |
| Cố ý truyền mảng `null` | `describe((String[]) null)` | Tham số `parts == null` |

Nếu API không muốn hỗ trợ mảng `null`, hãy quy định rõ đầu vào không được `null` và kiểm tra ngay đầu phương thức, thay vì suy diễn rằng varargs luôn luôn khác `null`. Việc có **0 đối số varargs** không tự gây `NullPointerException`; lỗi chỉ xuất hiện nếu mã xử lý mảng hoặc phần tử `null` không đúng cách.

## 6. Overload: một đối số chưa chắc gọi phương thức varargs

Java lựa chọn phương thức overload dựa trên các pha xét tính áp dụng. Nói đơn giản, compiler ưu tiên tìm lời gọi phù hợp với tham số có số lượng cố định (bao gồm các chuyển đổi được phép) **trước khi** dùng quy tắc mở rộng varargs.

Ví dụ:

```java
public class OverloadDemo {
    static void publish(String message) {
        System.out.println("single: " + message);
    }

    static void publish(String... messages) {
        System.out.println("varargs: " + messages.length);
    }

    public static void main(String[] args) {
        publish("hello");                // single: hello
        publish();                       // varargs: 0
        publish("hello", "goodbye");     // varargs: 2
        publish(new String[]{"hello"}); // varargs: 1
    }
}
```

Ở `publish("hello")`, overload `publish(String)` khớp trực tiếp, nên Java chọn phương thức đó. Khi lời gọi có 0 hoặc 2 `String`, overload một tham số `String` không áp dụng, vì vậy compiler chọn `publish(String...)`.

Điểm cần nhớ: dấu `...` **không bảo đảm** phương thức varargs luôn được ưu tiên. Khi có nhiều overload, cần đọc chữ ký của cả nhóm.

### 6.1. Lời gọi overload mơ hồ

Đoạn sau cố ý minh họa **lỗi biên dịch**:

```java
static void printAll(String... values) { }
static void printAll(Integer... values) { }

// printAll(); // LỖI BIÊN DỊCH: hai overload đều phù hợp, không có lựa chọn duy nhất
```

Vì cả hai overload đều có thể nhận 0 phần tử và không kiểu mảng nào cụ thể hơn kiểu mảng còn lại, `printAll()` bị mơ hồ. Nếu thực sự cần hai overload trên, có thể xác định kiểu bằng mảng:

```java
printAll(new String[0]);  // chọn String...
printAll(new Integer[0]); // chọn Integer...
```

Tuy nhiên, cách thiết kế API dễ hiểu hơn thường là đặt hai tên phương thức khác nhau nếu chúng mang hai ý nghĩa nghiệp vụ khác nhau.

### 6.2. Không thể overload chỉ bằng `...` và `[]`

Hai chữ ký này là **trùng chữ ký** dưới góc nhìn hệ thống kiểu Java:

```java
// static void send(String... parts) { }
// static void send(String[] parts) { } // LỖI BIÊN DỊCH nếu khai báo cùng lớp
```

`String...` chỉ thay đổi cách gọi ở mã nguồn; kiểu tham số thực chất vẫn là `String[]`. Hai khai báo không tạo thành hai overload khác nhau.

## 7. Varargs kết hợp với primitive và boxing

Cả primitive lẫn kiểu tham chiếu đều có thể dùng làm kiểu phần tử varargs:

```java
static long total(long... values) {
    long result = 0L;
    for (long value : values) {
        result += value;
    }
    return result;
}

System.out.println(total());           // 0
System.out.println(total(5L));         // 5
System.out.println(total(5L, 10L));    // 15
```

Với `long...`, phương thức nhận mảng primitive `long[]`, không cần tạo một đối tượng wrapper `Long` cho mỗi phần tử chỉ vì dùng varargs. Ngược lại, `Long...` có kiểu `Long[]` và khi gọi với các biểu thức nguyên thủy, các chuyển đổi boxing thích hợp có thể diễn ra.

```java
static int countNonNull(Integer... numbers) {
    int count = 0;
    for (Integer number : numbers) {
        if (number != null) {
            count++;
        }
    }
    return count;
}

System.out.println(countNonNull());          // 0
System.out.println(countNonNull(10));        // 1, có boxing int -> Integer
System.out.println(countNonNull(10, null));  // 1, mảng có hai phần tử
```

Chọn kiểu phần tử phản ánh dữ liệu cần biểu diễn: `int...` hoặc `long...` khi xử lý các giá trị nguyên thủy; wrapper khi thực sự cần cho phép `null` hoặc tương tác API kiểu tham chiếu. Không dựa vào boxing/unboxing để âm thầm chấp nhận mọi loại đối số.

## 8. Thiết kế API varargs có thể dùng lâu dài

### 8.1. Xác định rõ hợp đồng với trường hợp 0 phần tử

Varargs làm cho lời gọi 0 phần tử trở thành hợp lệ về mặt cú pháp. Nếu logic yêu cầu ít nhất một phần tử, có hai cách phổ biến:

**Cách 1 — kiểm tra tại runtime:**

```java
static String joinNonEmpty(String... values) {
    if (values == null || values.length == 0) {
        throw new IllegalArgumentException("At least one value is required");
    }
    return String.join(",", values);
}
```

**Cách 2 — yêu cầu phần tử đầu tiên trong chữ ký:**

```java
static String joinNonEmpty(String first, String... rest) {
    StringBuilder builder = new StringBuilder(first);
    for (String value : rest) {
        builder.append(',').append(value);
    }
    return builder.toString();
}

joinNonEmpty("A");          // A
joinNonEmpty("A", "B", "C"); // A,B,C
// joinNonEmpty(); // LỖI BIÊN DỊCH: thiếu đối số first
```

Ở cách 2, lời gọi không thể bỏ qua tham số `first`, nhưng vẫn cần xác định chính sách `null`: `joinNonEmpty((String) null)` được Java cho phép ở mức kiểu tham chiếu. Dùng cách nào tùy hợp đồng API, không mặc định rằng varargs đã tự kiểm tra tính hợp lệ của dữ liệu.

### 8.2. Tránh API với quá nhiều overload varargs

Khi kết hợp nhiều overload với varargs, các lời gọi rỗng, `null` hoặc đối số kiểu chuyển đổi được có thể dẫn đến kết quả không trực quan hay lỗi mơ hồ tại thời điểm biên dịch. Đặt tên phương thức rõ mục đích, tách tham số cố định và tập phần tử tùy chọn là cách thiết kế dễ đọc hơn.

### 8.3. Không dựa vào suy đoán hiệu năng

Varargs mang lại cú pháp thuận tiện, nhưng phần đối số biến thiên được biểu diễn như một mảng. Trong đường chạy rất nóng, một số lời gọi có thể khiến chương trình cấp phát mảng trung gian; JIT có thể tối ưu tùy tình huống. Chỉ thay varargs bằng các overload hoặc đường xử lý chuyên biệt khi phép đo thực tế cho thấy đáng làm.

### 8.4. Cẩn trọng với varargs chứa kiểu generic

Ví dụ `List<String>... lists` có kiểu mảng ở thời điểm chạy với phần tử liên quan đến kiểu generic không tái hiện đầy đủ thông tin kiểu. Compiler có thể phát cảnh báo về *heap pollution*. Đây là một vấn đề khác với số lượng đối số, nhưng vẫn quan trọng khi thiết kế API. Hãy tránh ghi vào mảng varargs những giá trị không đúng kiểu và chỉ sử dụng `@SafeVarargs` khi phương thức thật sự đáp ứng điều kiện an toàn mà annotation cam kết. `@SafeVarargs` là API hiện đại (được thêm sau Java 5) và không phải công cụ để bỏ qua lỗi một cách tùy tiện.

## 9. Ví dụ tổng hợp: nhận danh sách ID linh hoạt

Chương trình dưới đây cho thấy một API có tham số cố định, lời gọi với 0, 1, nhiều đối số và mảng có sẵn:

```java
import java.util.Arrays;

public class BatchRequestDemo {
    static void submit(String batchName, long... ids) {
        if (ids == null) {
            throw new IllegalArgumentException("ids must not be null");
        }

        System.out.println(batchName + ": " + Arrays.toString(ids));
        if (ids.length == 0) {
            System.out.println("No items selected");
            return;
        }

        for (long id : ids) {
            if (id <= 0) {
                throw new IllegalArgumentException("Invalid id: " + id);
            }
        }
        System.out.println("Accepted " + ids.length + " items");
    }

    public static void main(String[] args) {
        submit("empty");
        submit("single", 101L);
        submit("multiple", 101L, 102L, 103L);

        long[] imported = {201L, 202L};
        submit("from-array", imported);
    }
}
```

Kết quả:

```text
empty: []
No items selected
single: [101]
Accepted 1 items
multiple: [101, 102, 103]
Accepted 3 items
from-array: [201, 202]
Accepted 2 items
```

Phương thức `submit` không cần ba phiên bản khác nhau cho từng số lượng ID. Tham số `batchName` luôn phải có; phần `ids` có thể rỗng hoặc nhận nhiều ID. Việc kiểm tra dữ liệu được thực hiện trên mảng thực tế, không dựa vào cách người gọi viết lời gọi.

Trong ứng dụng thật, thay `System.out.println` bằng xử lý nghiệp vụ, vẫn giữ nguyên nguyên tắc xác nhận hợp đồng đầu vào. Một phương thức xử lý hàng loạt cũng nên xác định rõ có chấp nhận trường hợp không có ID hay không.

## 10. Các nhầm lẫn thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Varargs bắt buộc có ít nhất một đối số.” | Phần varargs có thể nhận 0 phần tử. Chỉ tham số cố định nằm trước là bắt buộc. |
| “Không có đối số tức là mảng `null`.” | Lời gọi varargs rỗng cung cấp mảng độ dài 0. Mảng `null` là trường hợp truyền tường minh hoặc lời gọi cố định tương ứng. |
| “Một đối số dạng mảng nghĩa là một phần tử.” | Nếu đối số khớp kiểu mảng tham số, mảng được truyền trực tiếp, với số phần tử của chính nó. |
| “Varargs lúc chạy là danh sách linh hoạt đặc biệt.” | Tham số varargs được biểu diễn như một mảng. |
| “Truyền mảng vào varargs luôn được sao chép.” | Mảng có sẵn thường được truyền cùng tham chiếu; sửa phần tử trong phương thức có thể ảnh hưởng người gọi. |
| “Phương thức varargs luôn thắng overload thông thường.” | Compiler xét các phương thức áp dụng cho lời gọi số đối số cố định trước khi cần mở rộng varargs. |
| “Có thể overload `String[]` và `String...`.” | Hai khai báo có cùng kiểu tham số về mặt chữ ký, gây trùng phương thức. |
| “Dùng `Long...` và `long...` là như nhau.” | Mảng wrapper và mảng primitive có ngữ nghĩa khác nhau, kể cả boxing và khả năng chứa `null`. |

## Tài liệu tham khảo

- [Java Language Specification, Java SE 25 – §8.4.1 Formal Parameters](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.1) — cú pháp và vị trí tham số varargs.
- [Java Language Specification, Java SE 25 – §15.12.2 Compile-Time Step 2: Determine Method Signature](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.2) — các pha xét overload, bao gồm lời gọi có số đối số biến thiên.
- [Java Language Specification, Java SE 25 – §15.12.4.2 Evaluate Arguments](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.4.2) — đánh giá đối số và cách tạo mảng cho lời gọi varargs.
- [Java SE 25 API – `Arrays.copyOf`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Arrays.html) — sao chép phòng vệ khi cần giữ lại mảng đầu vào.

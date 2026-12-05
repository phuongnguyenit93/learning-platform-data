# Tham số số lượng thay đổi và ký hiệu ba dấu chấm

## 1. Varargs giải quyết vấn đề gì?

**Varargs** (variable arguments) là tính năng được giới thiệu từ **Java 5**, cho phép khai báo một phương thức hoặc constructor nhận **số lượng đối số thay đổi** của cùng một kiểu. Tính năng này vẫn hữu ích trong Java hiện đại khi viết các API gọn, dễ gọi như định dạng thông điệp, nối các giá trị hoặc nhận một nhóm tùy chọn.

Giả sử một phương thức cần cộng nhiều số nguyên. Nếu chỉ sử dụng các tham số cố định, ta phải viết nhiều phiên bản:

```java
static int sum2(int a, int b) {
    return a + b;
}

static int sum3(int a, int b, int c) {
    return a + b + c;
}
```

Cách đó không mở rộng tốt khi số lượng giá trị thay đổi. Với varargs, ta viết một phương thức:

```java
static int sum(int... numbers) {
    int result = 0;
    for (int number : numbers) {
        result += number;
    }
    return result;
}
```

Có thể gọi phương thức với nhiều số lượng đối số:

```java
System.out.println(sum());         // 0: không truyền phần tử nào
System.out.println(sum(7));        // 7: một phần tử
System.out.println(sum(2, 3, 5));  // 10: ba phần tử

int[] values = {4, 6, 8};
System.out.println(sum(values));   // 18: truyền trực tiếp một mảng int[]
```

Điều cốt lõi: **`int... numbers` cho phép cách gọi linh hoạt, còn bên trong phương thức `numbers` có kiểu `int[]`.** Varargs là cú pháp thuận tiện trên cơ sở mảng, không phải một kiểu dữ liệu mới.

## 2. Ý nghĩa chính xác của ký hiệu `...`

Cú pháp khai báo:

```java
returnType methodName(FixedType fixed, ElementType... elements) {
    // ...
}
```

Ba dấu chấm liền nhau `...` được viết **sau kiểu phần tử, trước tên tham số**. Ví dụ hợp lệ: `int... numbers`, `String... tags`, `Permission... permissions`. Cú pháp này xuất hiện ở **vị trí khai báo tham số của phương thức hoặc constructor**, không phải khi khai báo biến cục bộ hay trường dữ liệu.

Ví dụ:

```java
static void printTags(String title, String... tags) {
    System.out.println(title);
    for (String tag : tags) {
        System.out.println("- " + tag);
    }
}

printTags("Bài học", "generics", "enum", "varargs");
printTags("Chưa gắn thẻ"); // Hợp lệ: 0 đối số cho tags
```

`title` là tham số bắt buộc, còn `tags` nhận từ **0 đến nhiều** phần tử. Không có tham số nào được phép đứng sau `tags`.

### Những quy tắc khai báo bắt buộc

| Quy tắc | Hợp lệ | Không hợp lệ hoặc cần tránh |
| --- | --- | --- |
| Varargs phải là **tham số cuối cùng** | `void log(String prefix, Object... args)` | `void log(Object... args, String prefix)` |
| Mỗi khai báo chỉ có **một** tham số varargs | `void send(String to, String... cc)` | `void send(String... to, String... cc)` |
| Kiểu phần tử được khai báo rõ | `void record(long... ids)` | `void record(... ids)` |
| Không cần tối thiểu một đối số varargs | `record()` hợp lệ | Giả định `ids.length >= 1` mà không kiểm tra |
| Phần cố định vẫn bắt buộc | `log("INFO")` | `log()` nếu `prefix` là bắt buộc |

Mã ví dụ trong bảng chỉ minh họa các chữ ký riêng lẻ, không phải các phương thức cùng khai báo trong một lớp.

### Constructor cũng có thể dùng varargs

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

final class TaskBatch {
    private final String name;
    private final List<String> taskIds;

    TaskBatch(String name, String... taskIds) {
        this.name = Objects.requireNonNull(name, "name");
        Objects.requireNonNull(taskIds, "taskIds");
        this.taskIds = new ArrayList<>(Arrays.asList(taskIds));
    }

    public List<String> getTaskIds() {
        return new ArrayList<>(taskIds);
    }
}
```

Gọi `new TaskBatch("nightly", "T01", "T02")` hoặc `new TaskBatch("empty")` đều hợp lệ. Constructor sao chép dữ liệu vào danh sách riêng để tránh phụ thuộc vào những thay đổi sau này đối với mảng do mã gọi cung cấp.

## 3. Cách varargs hoạt động tại thời điểm gọi

Về mặt ngữ nghĩa, khi truyền từng phần tử, trình biên dịch tạo mảng phù hợp để chuyển cho phương thức. Ví dụ, hai cách gọi sau đưa đến cùng dãy giá trị:

```java
sum(10, 20, 30);
sum(new int[] {10, 20, 30});
```

Với lời gọi `sum(10, 20, 30)`, ta có thể **hình dung** trình biên dịch chuẩn bị một mảng như `new int[] {10, 20, 30}`. Với `sum()`, mảng có độ dài `0`.

Bên trong phương thức:

```java
static void inspect(String... words) {
    System.out.println(words.length);

    for (int i = 0; i < words.length; i++) {
        System.out.println(i + ": " + words[i]);
    }
}
```

Tham số `words` có đầy đủ khả năng thông thường của một `String[]`: có `length`, có chỉ số, dùng được vòng `for` hoặc `for-each`.

| Lời gọi | Mảng mà phương thức quan sát được |
| --- | --- |
| `inspect()` | Mảng `String[]` rỗng, `length == 0` |
| `inspect("A")` | Mảng gồm `"A"` |
| `inspect("A", "B")` | Mảng gồm `"A"`, `"B"` |
| `inspect(new String[] {"A", "B"})` | Mảng do người gọi cung cấp |

### Varargs và mảng có cùng kiểu tham số ở mức phương thức

Khai báo `void inspect(String... words)` và `void inspect(String[] words)` có cùng kiểu tham số ở mức chữ ký phương thức: `String[]`. Vì vậy, **không thể khai báo cả hai** như hai overload phân biệt trong cùng lớp:

```java
// Ví dụ KHÔNG biên dịch nếu khai báo chung trong một lớp:
static void inspect(String... words) { }
static void inspect(String[] words) { } // Trùng chữ ký phương thức
```

Điều khác biệt nằm ở cú pháp mà mã gọi được phép dùng: bản khai báo `String... words` chấp nhận `inspect("A", "B")`, còn bản khai báo `String[] words` chỉ chấp nhận truyền mảng phù hợp.

**Hệ quả đối với API:** Đổi một phương thức đang nhận `String[]` sang `String...` không thay đổi kiểu tham số ở mức bytecode, nhưng tạo thêm cách gọi ngắn gọn ở mã nguồn. Không cần duy trì cả hai overload để hỗ trợ lời gọi truyền mảng.

### Truyền mảng sẵn có không đồng nghĩa tự sao chép

```java
static void replaceFirst(String... names) {
    if (names.length > 0) {
        names[0] = "CHANGED";
    }
}

String[] original = {"Alice", "Bob"};
replaceFirst(original);
System.out.println(original[0]); // CHANGED
```

Ở trường hợp này, `original` được truyền như **một mảng sẵn có**; phương thức có thể thay đổi phần tử của mảng mà người gọi đang giữ. Vì thế, với API cần tránh tác dụng phụ, hãy **không sửa mảng đầu vào** hoặc chủ động sao chép bằng `Arrays.copyOf` trước khi cần thay đổi.

## 4. Trường hợp đặc biệt: không có đối số và `null`

Điểm dễ nhầm là **không truyền đối số** khác với **truyền mảng `null`**, và cả hai khác với **mảng chứa một phần tử `null`**.

```java
static void inspectNames(String... names) {
    if (names == null) {
        System.out.println("Mảng tham số là null");
        return;
    }

    System.out.println("Số phần tử: " + names.length);
}
```

Các lời gọi và kết quả:

```java
inspectNames();                        // Số phần tử: 0
inspectNames("Mai");                   // Số phần tử: 1
inspectNames((String) null);           // Số phần tử: 1
inspectNames(new String[] {null});     // Số phần tử: 1
inspectNames((String[]) null);         // Mảng tham số là null
```

Giải thích:

- `inspectNames()`: Java chuẩn bị mảng rỗng.
- `inspectNames((String) null)`: có **một** đối số kiểu `String` với giá trị `null`, được đưa vào mảng một phần tử.
- `inspectNames((String[]) null)`: truyền **chính tham chiếu mảng `null`**.
- `inspectNames(null)` khi viết không có ép kiểu có thể được hiểu là truyền một mảng `null`, kèm cảnh báo của trình biên dịch về lời gọi varargs không rõ ý; nên ép kiểu hoặc tạo mảng để thể hiện chủ đích.

Với varargs kiểu nguyên thủy như `int...`, không thể truyền một phần tử `null` vì `int` không nhận `null`, nhưng vẫn có thể truyền tham chiếu mảng `int[]` bằng `null`.

**Thiết kế khuyến nghị:** Chọn một hợp đồng nhất quán. Nếu phương thức yêu cầu mảng khác `null`, kiểm tra sớm bằng `Objects.requireNonNull(items, "items")`, rồi mới đọc `items.length`. Không âm thầm coi `null` là mảng rỗng nếu cần phân biệt dữ liệu thiếu với danh sách không có phần tử.

## 5. Varargs kết hợp với tham số cố định và nhiều loại phần tử

Varargs có thể dùng với kiểu nguyên thủy, kiểu tham chiếu, enum và kiểu generic. Ví dụ sau giả định một enum `Permission` với hai hằng `READ` và `WRITE`:

```java
enum Permission {
    READ, WRITE
}

static double average(double... samples) {
    if (samples.length == 0) {
        throw new IllegalArgumentException("Cần ít nhất một mẫu");
    }

    double total = 0.0;
    for (double sample : samples) {
        total += sample;
    }
    return total / samples.length;
}

static boolean hasAny(Permission requested, Permission... granted) {
    for (Permission permission : granted) {
        if (permission == requested) {
            return true;
        }
    }
    return false;
}
```

Ở ví dụ thứ hai, tham số `requested` là bắt buộc, còn `granted` có thể không có phần tử nào.

### Khi nào dùng `Object...`?

Các API định dạng như `System.out.printf` nhận nhiều giá trị khác kiểu nhờ `Object...`:

```java
String user = "An";
int count = 3;

System.out.printf("Người dùng %s có %d tác vụ%n", user, count);
```

Ở đây `count` thuộc kiểu `int` có thể được **autoboxing** thành `Integer` để đưa vào mảng `Object[]`.

`Object...` linh hoạt nhưng làm yếu kiểm tra kiểu tại nơi gọi. Khi các phần tử cùng mang một ý nghĩa nghiệp vụ, ưu tiên kiểu cụ thể như `Permission...`, `String...` hoặc `int...` thay vì dùng `Object...` rộng rãi.

## 6. Varargs và lựa chọn overload

Khi trong cùng lớp có overload nhận số lượng tham số cố định và overload varargs, Java giải quyết lời gọi theo các giai đoạn. Các phương thức áp dụng được **không cần mở rộng varargs** được xem xét trước phương thức cần mở rộng varargs.

```java
public class OverloadDemo {
    static String describe(int value) {
        return "Một số: " + value;
    }

    static String describe(int... values) {
        return "Danh sách: " + values.length;
    }

    public static void main(String[] args) {
        System.out.println(describe(7));       // Một số: 7
        System.out.println(describe());        // Danh sách: 0
        System.out.println(describe(7, 9));    // Danh sách: 2
    }
}
```

Ví dụ trên minh họa việc lựa chọn overload, nhưng không nên dùng overload một cách quá phức tạp chỉ để tiết kiệm vài ký tự. Các chữ ký varargs gần giống nhau dễ gây lời gọi **mơ hồ** khi truyền `null` hoặc không truyền đối số.

```java
// Hai overload độc lập có thể khai báo cùng nhau:
static void show(String... values) { }
static void show(Integer... values) { }

// show(); // Lỗi biên dịch: không thể quyết định overload nào
```

Đây là lý do nên thiết kế tên phương thức và nhóm tham số rõ ràng, đặc biệt với API công khai. Khi một overload nhận mảng cụ thể và một overload khác nhận varargs, cần kiểm tra cách trình biên dịch phân giải các lời gọi điển hình.

## 7. Generic varargs và cảnh báo về an toàn kiểu

Varargs dựa vào mảng, còn generic trong Java có **type erasure**. Khi kiểu phần tử varargs không thể xác định đầy đủ ở thời điểm chạy (ví dụ `T...` hoặc `List<String>...`), trình biên dịch có thể cảnh báo nguy cơ **heap pollution**: mảng ở thời điểm chạy chứa phần tử không đúng kiểu generic được mong đợi.

Ví dụ một phương thức generic chỉ đọc phần tử:

```java
@SafeVarargs
static <T> void printAll(T... items) {
    for (T item : items) {
        System.out.println(item);
    }
}
```

`@SafeVarargs` (Java 7+) có thể được sử dụng khi người viết phương thức đã **kiểm tra rằng phần thân an toàn**, không đưa phần tử sai kiểu vào mảng và không làm lộ mảng tới mã có thể phá vỡ tính an toàn kiểu. Nó là một cam kết của lập trình viên, không phải công cụ tự động sửa một phương thức không an toàn.

Theo Java hiện đại, annotation này hợp lệ trên phương thức `static`, `final`, constructor và phương thức `private` (khả năng dùng trên phương thức `private` được thêm từ Java 9). Không dùng `@SafeVarargs` chỉ để tắt cảnh báo nếu chưa hiểu cách dữ liệu được sử dụng.

Khi API chủ yếu xử lý các collection generic có sẵn, đôi khi nên nhận `Collection<T>` hoặc `List<T>` thay vì `List<T>...`:

```java
static int totalSize(List<List<String>> groups) {
    int total = 0;
    for (List<String> group : groups) {
        total += group.size();
    }
    return total;
}
```

Cách này phù hợp khi số lượng nhóm vốn đã là dữ liệu dạng collection, đồng thời tránh nhu cầu tạo mảng chứa kiểu generic. Varargs vẫn phù hợp nếu mục tiêu là API nhận vài đối số cùng kiểu một cách tự nhiên.

## 8. Chi phí và nguyên tắc thiết kế API

Mỗi lời gọi truyền các phần tử riêng lẻ vào varargs thường phải chuẩn bị một mảng để chứa chúng. Điều này có chi phí tạo đối tượng và thu gom rác trong một số trường hợp. Tuy nhiên, trình biên dịch JIT có thể tối ưu một số cách dùng và mức ảnh hưởng thực tế phụ thuộc workload.

Một vài nguyên tắc có ích:

1. **Ưu tiên dễ hiểu tại nơi gọi.** `log("Đơn hàng %s có %d sản phẩm", orderId, count)` phù hợp với API định dạng, còn dữ liệu đã ở trong danh sách có thể nên truyền dưới dạng `List` hoặc `Collection`.
2. **Công bố quy tắc về số lượng phần tử.** Varargs mặc định cho phép `0` phần tử; nếu yêu cầu ít nhất một, hãy dùng tham số đầu tiên bắt buộc hoặc kiểm tra `length`.
3. **Công bố quy tắc về `null`.** Quyết định có chấp nhận mảng `null` và phần tử `null` không, rồi kiểm tra sớm.
4. **Tránh lưu trực tiếp tham chiếu mảng do người gọi cung cấp.** Sao chép khi cần giữ dữ liệu lâu dài hoặc khi đối tượng phải bất biến.
5. **Đo hiệu năng trước khi tối ưu.** Trong đường chạy thực sự rất nóng, API nhận mảng sẵn có hoặc tham số cố định có thể giảm số lượng mảng phát sinh; cần đánh giá bằng số liệu thực tế.
6. **Giữ loại phần tử cụ thể.** Kiểu varargs như `String...` và `Permission...` dễ kiểm soát hơn một `Object...` dùng cho mọi mục đích.

Đặc biệt, không nên giả định một phương thức với tham số `Object...` luôn tạo một mảng mới. Nếu người gọi truyền một `Object[]` phù hợp, phương thức có thể nhận đúng mảng đó; đây cũng là lý do cần tránh sửa hoặc lưu trực tiếp mảng varargs khi hợp đồng không cho phép.

## 9. Ví dụ hoàn chỉnh: ghép các nhãn bằng varargs

Ví dụ sau chạy trên Java hiện đại, sử dụng varargs được giới thiệu ở Java 5 và `Objects.requireNonNull` có từ Java 7. Nó minh họa tham số bắt buộc, mảng rỗng, xử lý `null` và truyền mảng sẵn có.

```java
import java.util.Objects;

public class VarargsDemo {

    public static String join(String separator, String... parts) {
        Objects.requireNonNull(separator, "separator");
        Objects.requireNonNull(parts, "parts");

        StringBuilder result = new StringBuilder();
        for (int i = 0; i < parts.length; i++) {
            String part = Objects.requireNonNull(parts[i], "parts[" + i + "]");

            if (i > 0) {
                result.append(separator);
            }
            result.append(part);
        }
        return result.toString();
    }

    public static int sum(int... numbers) {
        Objects.requireNonNull(numbers, "numbers");

        int total = 0;
        for (int number : numbers) {
            total += number;
        }
        return total;
    }

    public static void main(String[] args) {
        System.out.println(join(", ", "Java 5", "enum", "varargs"));
        // Java 5, enum, varargs

        System.out.println(join(" / ", "A", "B"));
        // A / B

        System.out.println(join(" / "));
        // In một dòng rỗng: không có phần tử varargs

        String[] topics = {"generics", "annotation"};
        System.out.println(join(" + ", topics));
        // generics + annotation

        System.out.println(sum(1, 2, 3, 4)); // 10
        System.out.println(sum());          // 0

        // join(", ", (String[]) null);
        // Ném NullPointerException với thông điệp "parts".
    }
}
```

Trong phương thức `join`, điều kiện `if (i > 0)` bảo đảm dấu phân cách chỉ xuất hiện **giữa** các phần tử. Một danh sách rỗng trả về chuỗi rỗng, điều này là lựa chọn được quy định rõ trong ví dụ.

Trong `sum`, cộng kiểu `int` có thể tràn số nếu tổng vượt giới hạn của `int`. Với bài toán tiền, thống kê hoặc số lượng lớn, hãy chọn kiểu và quy tắc kiểm soát tràn số tương ứng với yêu cầu hệ thống; varargs không tự thay đổi giới hạn của kiểu số.

## 10. Các lỗi thường gặp

| Lỗi | Điều gì xảy ra? | Cách khắc phục |
| --- | --- | --- |
| Đặt tham số varargs trước tham số khác | Không biên dịch | Đặt `T... items` ở cuối danh sách |
| Khai báo hai tham số varargs | Không biên dịch | Chỉ dùng một tham số varargs |
| Viết hai overload `String[]` và `String...` | Trùng chữ ký phương thức | Giữ một khai báo `String...` nếu cần cách gọi linh hoạt |
| Cho rằng `method()` truyền mảng `null` | Xử lý sai trường hợp rỗng | Lời gọi không đối số tạo mảng rỗng; kiểm tra `length == 0` |
| Dùng `method((String[]) null)` rồi đọc `length` | `NullPointerException` | Kiểm tra tham chiếu mảng đầu vào |
| Sửa phần tử của mảng được truyền vào | Có thể làm thay đổi dữ liệu người gọi giữ | Chỉ đọc hoặc sao chép mảng |
| Tạo nhiều overload varargs tương tự | Lời gọi có thể mơ hồ | Thiết kế chữ ký rõ ràng, thử các lời gọi không đối số và `null` |
| Dùng generic varargs mà không xét tính an toàn | Cảnh báo heap pollution; có nguy cơ lỗi kiểu khi chạy | Chọn collection khi phù hợp; chỉ dùng `@SafeVarargs` cho phần thân đã kiểm tra an toàn |

## 11. Bài tập tự kiểm tra

**Bài tập 1 — Đếm phần tử.** Viết phương thức `count(String... tags)` trả về số thẻ. Gọi với `0`, `1`, `3` đối số và với một mảng `String[]`. Giải thích giá trị `length` trong từng trường hợp.

**Bài tập 2 — Tham số bắt buộc.** Viết `formatTitle(String prefix, String... words)` để nối `prefix` và các từ, cách nhau bằng dấu cách. Vì sao không thể đặt `prefix` sau `words`?

**Bài tập 3 — Truyền `null`.** Dự đoán đầu ra của đoạn mã:

```java
static void report(String... values) {
    System.out.println(values == null ? "null-array" : values.length);
}

report();
report((String) null);
report((String[]) null);
report(new String[] {"A", "B"});
```

Đáp án lần lượt: `0`, `1`, `null-array`, `2`.

**Bài tập 4 — Đọc lời gọi overload.** Với hai phương thức `describe(int)` và `describe(int...)` đã trình bày, phương thức nào được chọn cho `describe(5)`, `describe()` và `describe(5, 6)`? Giải thích vai trò của quy tắc lựa chọn overload.

**Bài tập 5 — Thiết kế an toàn.** Viết constructor `NotificationBatch(String channel, String... recipients)` sao chép mảng `recipients` vào một trường riêng. Thử truyền một mảng, sửa mảng đó sau khi tạo đối tượng rồi kiểm tra dữ liệu bên trong. Khi nào cần từ chối phần tử `null`?

## 12. Ghi nhớ

- **`Type... names`** là cú pháp varargs của Java 5, cho phép truyền từ **0 đến nhiều đối số cùng kiểu** vào một phương thức hoặc constructor.
- Chỉ có **một** tham số varargs và nó phải là **tham số cuối cùng**. Các tham số đứng trước vẫn là bắt buộc.
- **Bên trong phương thức, varargs là một mảng** (`T[]`); có thể duyệt bằng `for-each`, lấy `length`, truy cập theo chỉ số.
- Lời gọi không truyền phần tử tạo **mảng rỗng**, khác với truyền **mảng `null`** hoặc **mảng chứa phần tử `null`**.
- `T...` và `T[]` cho cùng chữ ký tham số; không dùng chúng làm hai overload riêng.
- Cẩn thận khi sửa, lưu trữ mảng được truyền vào, thiết kế overload hoặc dùng generic varargs; chủ động kiểm tra `null` và sao chép dữ liệu khi cần.


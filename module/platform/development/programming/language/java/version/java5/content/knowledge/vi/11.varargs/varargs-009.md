# Varargs generic, kiểu không reifiable và cảnh báo an toàn kiểu

## 1. Bài toán: vì sao `List<String>...` cần thận trọng?

Java 5 giới thiệu đồng thời **generics** và **varargs** (đối số có số lượng thay đổi). Hai tính năng vẫn được dùng rộng rãi trong Java hiện đại: generics giúp kiểm tra kiểu ở thời điểm biên dịch, còn varargs giúp API nhận một số lượng đối số linh hoạt.

Tuy nhiên, kết hợp chúng có một điểm dễ bị bỏ qua:

```java
static void printGroups(List<String>... groups) {
    for (List<String> group : groups) {
        System.out.println(group);
    }
}
```

Phương thức trên **được phép khai báo**, nhưng trình biên dịch thường đưa ra cảnh báo về kiểu phần tử varargs không *reifiable*. Lý do không nằm ở câu lệnh `println`, mà ở việc **varargs được biểu diễn bằng mảng** trong khi thông tin tham số kiểu generic không được giữ đầy đủ ở thời gian chạy. Một cách thao tác mảng sai có thể gây **heap pollution** và dẫn đến `ClassCastException` tại vị trí tưởng như an toàn.

Bài học tập trung vào quy tắc vẫn có giá trị trong Java hiện đại: hiểu cơ chế chuyển đổi varargs thành mảng, xác định kiểu không reifiable, đọc cảnh báo và chỉ sử dụng `@SafeVarargs` khi thân phương thức thật sự an toàn.

Sau bài học, bạn có thể:

- Giải thích sự khác biệt giữa `String...`, `T...`, `List<String>...` và `List<?>...`.
- Nhận biết cảnh báo tại **khai báo phương thức** và **vị trí gọi phương thức**.
- Chỉ ra đường đi từ alias kiểu `Object[]` đến heap pollution.
- Đánh giá điều kiện sử dụng `@SafeVarargs` và viết phương thức varargs generic an toàn.
- Chọn phương án thay thế bằng `Collection` hoặc `List` khi không cần cú pháp varargs.

## 2. Varargs là mảng ở bên trong

Một khai báo dạng `T...` cho phép người gọi cung cấp không đối số, một đối số hoặc nhiều đối số cùng kiểu. Trong thân phương thức, tham số có kiểu **mảng `T[]`**.

```java
public final class Numbers {
    static int sum(int... values) {
        int total = 0;
        for (int value : values) {
            total = Math.addExact(total, value);
        }
        return total;
    }

    public static void main(String[] args) {
        System.out.println(sum());         // 0
        System.out.println(sum(10));       // 10
        System.out.println(sum(10, 20));   // 30

        int[] existing = {3, 4};
        System.out.println(sum(existing)); // 7
    }
}
```

Tại thời gian chạy, tham số `values` là `int[]`. Khi gọi `sum(10, 20)`, trình biên dịch sử dụng một mảng để chuyển các đối số; khi gọi `sum(existing)`, có thể truyền trực tiếp mảng sẵn có. Điều này quan trọng nếu thân phương thức thay đổi nội dung mảng: người gọi truyền mảng của họ có thể quan sát tác dụng phụ.

Quy tắc cú pháp:

- Mỗi khai báo phương thức hoặc constructor chỉ có tối đa **một** tham số varargs, và tham số đó phải **đứng cuối**.
- Có thể truyền trực tiếp một mảng thích hợp như đối số cuối.
- `T... values` trong thân phương thức được xử lý như `T[] values`.
- `null` có thể mang nghĩa **mảng null** thay vì một phần tử null; khi cần phân biệt phải ép kiểu tường minh.

```java
static void show(String... names) {
    System.out.println(names == null ? "null array" : names.length);
}

show((String[]) null); // in "null array"
show((String) null);   // in 1: mảng gồm một phần tử null
show();                // in 0
```

Varargs đơn thuần không mang thêm bảo đảm an toàn khi giá trị đầu vào `null`; API cần quy định rõ có cho phép `null` hay không.

## 3. Kiểu reifiable và non-reifiable

**Reifiable type** là kiểu mà thông tin kiểu cần thiết vẫn có thể kiểm tra tại thời gian chạy. Ngược lại, **non-reifiable type** là kiểu không thể kiểm tra đầy đủ thông tin kiểu ở thời gian chạy, thường do **type erasure** (xóa kiểu generic khi biên dịch).

Xét:

```java
List<String> words = new ArrayList<>();
List<Integer> numbers = new ArrayList<>();
```

Trong bytecode và ở thời gian chạy, hai đối tượng danh sách đều thuộc họ `List`; JVM không giữ cách phân biệt đầy đủ `List<String>` với `List<Integer>`. Hệ thống generic kiểm tra phần lớn tính đúng đắn này **ở thời điểm biên dịch**.

| Ví dụ kiểu | Reifiable? | Lý do |
| --- | --- | --- |
| `int`, `long`, `boolean` | Có | Kiểu nguyên thủy được biết tại runtime |
| `String`, `Integer` | Có | Lớp không có tham số kiểu |
| `String[]` | Có | Thành phần `String` reifiable |
| `List` (raw type) | Có | Runtime nhận biết lớp/giao diện gốc, dù raw type có rủi ro riêng |
| `List<?>` | Có | Mọi tham số kiểu đều là unbounded wildcard |
| `List<?>[]` | Có | Thành phần `List<?>` reifiable |
| `List<String>` | Không | Đối số kiểu `String` bị xóa |
| `List<Integer>[]` | Không | Thành phần `List<Integer>` không reifiable |
| `T` trong phương thức generic | Thường không | Tham số kiểu bị erasure và không biết kiểu cụ thể tại runtime |

Vì vậy:

```java
String[] names = new String[2];   // hợp lệ
List<?>[] groups = new List<?>[2]; // hợp lệ

// List<String>[] invalid = new List<String>[2];
// Lỗi biên dịch: generic array creation
```

Mảng Java kiểm tra kiểu phần tử tại runtime (*array store check*), còn `List<String>` không thể được kiểm tra đầy đủ như vậy. Java hạn chế việc tự tạo mảng của kiểu generic không reifiable để tránh tạo ra cảm giác an toàn kiểu giả.

Một điểm dễ nhầm: `List<?>` không có nghĩa là mảng có thể tự do thêm mọi kiểu phần tử vào mỗi danh sách. Khi chỉ biết `List<?>`, bạn có thể đọc phần tử dưới kiểu `Object`, nhưng không thể thêm đối tượng tùy ý (ngoại trừ `null`) mà không có thêm thông tin kiểu.

## 4. Tại sao generic varargs lại được khai báo dù không thể tạo mảng tương ứng?

Java cho phép tham số varargs có thành phần generic, ví dụ `List<String>...` hoặc `T...`, nhằm hỗ trợ API linh hoạt. Tuy nhiên, phần varargs phải được chuyển thành mảng khi gọi theo dạng nhiều đối số.

```java
static void inspect(List<String>... groups) {
    System.out.println(groups.length);
}

inspect(List.of("a"), List.of("b"));
```

Ở lời gọi trên, trình biên dịch cần chuẩn bị một mảng mang các tham chiếu đến `List<String>`. Vì `List<String>` không reifiable, không thể dựa vào kiểm tra kiểu mảng để xác nhận phần tử thật sự chứa danh sách chuỗi. Trình biên dịch phát cảnh báo **unchecked** thay vì coi thao tác là an toàn tuyệt đối.

Khác biệt quan trọng:

| Khai báo | Tình trạng |
| --- | --- |
| `void print(String... values)` | Thành phần `String` reifiable; không có cảnh báo riêng do generic varargs |
| `<T> void print(T... values)` | `T` không reifiable; có thể xuất hiện cảnh báo tại khai báo hoặc lời gọi |
| `void print(List<String>... values)` | `List<String>` không reifiable; có thể xuất hiện cảnh báo |
| `void print(List<?>... values)` | `List<?>` reifiable; không có cảnh báo non-reifiable varargs chỉ vì kiểu này |

**Cảnh báo không có nghĩa phương thức chắc chắn sai.** Nó chỉ ra rằng trình biên dịch không thể kiểm tra đầy đủ tính an toàn của mảng varargs generic. Có những phương thức chỉ đọc mảng và dùng đúng kiểu, nhưng cũng có những phương thức tạo ra lỗi tại thời gian chạy.

### Cảnh báo phát sinh ở hai nơi

Với phương thức có tham số varargs không reifiable, có thể gặp:

1. **Ở khai báo**: ví dụ thông điệp về `Possible heap pollution from parameterized vararg type ...`.
2. **Ở lời gọi** theo dạng nhiều đối số: ví dụ thông điệp về `unchecked generic array creation for varargs parameter ...`.

Vị trí, câu chữ và mức hiển thị có thể khác nhau giữa phiên bản trình biên dịch và tùy chọn cảnh báo. Khi kiểm tra một dự án, có thể bật `javac -Xlint:unchecked -Xlint:varargs` để nhận thêm thông tin. Tên các tùy chọn này vẫn được hỗ trợ trong Java hiện đại.

## 5. Heap pollution: khi một tham chiếu generic không còn đúng kiểu dữ liệu thực

**Heap pollution** xảy ra khi một biến có kiểu generic tham số hóa tham chiếu tới giá trị không đúng với kiểu tham số hóa mà mã nguồn đang giả định. Trong trường hợp generic varargs, một **mảng alias** có thể đưa đối tượng không phù hợp vào vị trí vốn được hiểu là `List<String>`.

Ví dụ sau cố ý không an toàn để giải thích cơ chế:

```java
import java.util.List;

public final class UnsafeVarargsDemo {
    static void corrupt(List<String>... groups) {
        Object[] aliases = groups; // Hợp lệ: mảng tham chiếu là Object[]

        // Hợp lệ tại runtime vì đối tượng thực là một List.
        // Nhưng đó là List<Integer>, không phải List<String>.
        aliases[0] = List.of(42);

        // Trình biên dịch tin groups[0] chứa String.
        String text = groups[0].get(0); // ClassCastException tại runtime
        System.out.println(text);
    }

    public static void main(String[] args) {
        corrupt(List.of("hello"), List.of("world"));
    }
}
```

Phân tích từng bước:

1. Kiểu nguồn `groups` là `List<String>[]`, nhưng dạng mảng ở runtime chỉ kiểm tra được loại `List[]`.
2. Mảng tham chiếu có thể gán cho `Object[]` do tính **covariance** của mảng Java.
3. `aliases[0] = List.of(42)` vượt qua kiểm tra kiểu mảng, vì `List<Integer>` vẫn là một `List` tại runtime.
4. `groups[0].get(0)` mang kiểu khai báo `String`. Khi JVM ép giá trị thực `Integer` về `String`, `ClassCastException` xuất hiện.

Điểm nguy hiểm là lỗi có thể xảy ra **sau thao tác sai và tại một dòng đọc dữ liệu**, chứ không nhất thiết ở vị trí làm hỏng mảng. Vì thế không nên bỏ qua cảnh báo chỉ vì tất cả các lời gọi hiện tại đều truyền danh sách cùng kiểu.

Lưu ý: nội dung trên dùng `List.of` từ Java 9 cho dễ đọc; cơ chế heap pollution và vấn đề varargs generic đã tồn tại từ Java 5.

## 6. `@SafeVarargs`: lời cam kết của người viết API

Java cung cấp annotation `@SafeVarargs` (từ Java 7) để lập trình viên **khẳng định đã kiểm tra tính an toàn** của thân phương thức/constructor với tham số varargs không reifiable.

`@SafeVarargs` giúp trình biên dịch bỏ cảnh báo unchecked liên quan đến kiểu varargs không reifiable **ở khai báo** và **ở các lời gọi** phương thức đó. Annotation **không tự tạo cơ chế kiểm tra runtime** và không sửa một phần triển khai vốn gây heap pollution.

### 6.1. Ví dụ an toàn: chỉ đọc các nhóm và sao chép phần tử

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class GroupUtils {
    private GroupUtils() {
    }

    @SafeVarargs
    public static <T> List<T> flatten(List<? extends T>... groups) {
        Objects.requireNonNull(groups, "groups");

        List<T> result = new ArrayList<>();
        for (List<? extends T> group : groups) {
            Objects.requireNonNull(group, "group");
            result.addAll(group);
        }
        return result;
    }

    public static void main(String[] args) {
        List<Number> values = flatten(
            List.of(1, 2),
            List.of(3.5, 4.5)
        );
        System.out.println(values); // [1, 2, 3.5, 4.5]
    }
}
```

Phương thức này phù hợp với `@SafeVarargs` vì:

- Không ghi giá trị vào mảng `groups`, kể cả qua alias kiểu `Object[]`.
- Không trả về mảng `groups`, không lưu nó vào trường dữ liệu và không làm rò rỉ tham chiếu mảng cho mã bên ngoài.
- Không chuyển mảng sang một phương thức khác có thể sửa hoặc giữ lại mảng.
- Chỉ đọc từng `List<? extends T>` rồi **sao chép các phần tử** vào danh sách kết quả mới.

Việc thêm phần tử vào `result` không phải là sửa mảng varargs. Đây là thao tác an toàn theo hợp đồng generic `List<? extends T>`.

**Giới hạn của ví dụ:** các phần tử kiểu `T` có thể là đối tượng mutable; sao chép các tham chiếu vào danh sách mới không đồng nghĩa tạo bản sao sâu cho từng đối tượng.

### 6.2. `@SafeVarargs` được đặt ở đâu?

Trong Java hiện đại, annotation này chỉ hợp lệ với:

| Vị trí | Có thể dùng? | Ghi chú |
| --- | --- | --- |
| Phương thức `static` có varargs | Có | Ví dụ `GroupUtils.flatten` |
| Phương thức instance `final` có varargs | Có | Không thể bị override |
| Phương thức instance `private` có varargs | Có | Được cho phép từ Java 9 |
| Constructor có varargs | Có | Constructor không thể bị override |
| Phương thức instance có thể override | Không | Bị từ chối khi biên dịch |
| Phương thức không có tham số varargs | Không | Bị từ chối khi biên dịch |

Ví dụ:

```java
class MessageCollector {
    @SafeVarargs
    public final <T> void printAll(T... values) {
        for (T value : values) {
            System.out.println(value);
        }
    }

    // Không hợp lệ nếu bỏ final và vẫn giữ @SafeVarargs:
    // @SafeVarargs
    // public <T> void extensible(T... values) { }
}
```

Chú ý: **được phép gắn annotation** không đồng nghĩa **nội dung thật sự an toàn**. Trình biên dịch có thể cảnh báo thêm với một số thao tác nguy hiểm, nhưng không thể phát hiện mọi cách làm rò rỉ hoặc sửa mảng.

### 6.3. Ví dụ không được gắn `@SafeVarargs`

```java
import java.util.List;

// Cố ý không an toàn: KHÔNG thêm @SafeVarargs.
static void unsafe(List<String>... groups) {
    Object[] alias = groups;
    alias[0] = List.of(123);
}
```

Nếu gắn `@SafeVarargs` lên `unsafe`, cảnh báo liên quan đến generic varargs ở lời gọi có thể bị ẩn dù dữ liệu vẫn bị làm hỏng. Annotation là **cam kết API với người gọi**, nên chỉ dùng sau khi hiểu và kiểm tra đường đi của mảng varargs.

## 7. Phân biệt `@SafeVarargs` và `@SuppressWarnings("unchecked")`

Hai annotation có vai trò khác nhau:

| Tiêu chí | `@SafeVarargs` | `@SuppressWarnings("unchecked")` |
| --- | --- | --- |
| Ý nghĩa | Cam kết thân phương thức varargs an toàn với mảng không reifiable | Bỏ qua một nhóm cảnh báo unchecked trong phạm vi khai báo |
| Ảnh hưởng đến lời gọi | Có, các cảnh báo do tạo mảng varargs generic tại lời gọi có thể bị ẩn | Không cam kết an toàn cho lời gọi và không tự xử lý cảnh báo bên ngoài phạm vi |
| Điều kiện sử dụng | Chỉ constructor hoặc phương thức varargs không thể override | Áp dụng được cho các khai báo/đơn vị được hỗ trợ theo mục tiêu của annotation |
| Kiểm tra runtime | Không | Không |
| Khi nên dùng | Đã kiểm tra thân phương thức không gây heap pollution qua varargs | Một phép ép kiểu/đoạn mã cụ thể thực sự cần thiết và đã được chứng minh an toàn |

Không nên dùng `@SuppressWarnings("unchecked")` để che toàn bộ lớp chỉ vì một lời gọi gây cảnh báo. Cần truy ngược nguyên nhân và thu hẹp phạm vi xử lý.

Đặc biệt, các cảnh báo về **unchecked cast** ở đoạn mã khác vẫn cần giải quyết riêng. `@SafeVarargs` không phải công tắc vô hiệu hóa mọi cảnh báo generic.

## 8. Khi không cần varargs: dùng Collection rõ ràng hơn

Nếu API tự nhiên nhận **một tập các nhóm có sẵn**, một tham số `Collection` thường dễ kiểm tra hơn việc nhận `List<T>...`. Cách này tránh nhu cầu tạo mảng varargs generic:

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;

static <T> List<T> flattenCollection(
        Collection<? extends List<? extends T>> groups) {
    List<T> result = new ArrayList<>();
    for (List<? extends T> group : groups) {
        result.addAll(group);
    }
    return result;
}

List<List<String>> source = List.of(
    List.of("alpha", "beta"),
    List.of("gamma")
);

List<String> flattened = flattenCollection(source);
System.out.println(flattened); // [alpha, beta, gamma]
```

Trong ví dụ trên, người gọi cung cấp đúng một collection thay vì một chuỗi đối số. Không có bước tạo mảng `List<String>[]` ngầm tại lời gọi.

Đối với API thao tác trên các **phần tử đơn lẻ** thay vì các nhóm, có thể dùng `Collection<? extends T>` trực tiếp. Nếu việc gọi `flatten(list1, list2, list3)` rất thường xuyên và giúp mã dễ đọc, một phương thức varargs được kiểm tra cẩn thận và gắn `@SafeVarargs` là lựa chọn hợp lý.

Một trường hợp khác: khi chỉ muốn xem các nhóm mà không giả định kiểu phần tử cụ thể, khai báo `List<?>...` có **kiểu thành phần reifiable**, nên không có cảnh báo generic varargs chỉ vì thành phần của mảng.

```java
static int countAll(List<?>... groups) {
    int count = 0;
    for (List<?> group : groups) {
        count = Math.addExact(count, group.size());
    }
    return count;
}

int total = countAll(List.of("a", "b"), List.of(1, 2, 3)); // 5
```

Tuy nhiên, `List<?>` không đáp ứng các API cần biết hoặc trả về một kiểu phần tử `T` cụ thể. Chọn wildcard dựa trên hợp đồng kiểu, không chỉ nhằm bỏ cảnh báo.

## 9. Quy trình đánh giá an toàn cho một phương thức generic varargs

Khi đọc code hoặc viết thư viện, kiểm tra theo thứ tự:

1. **Xác định kiểu thành phần:** `T`, `List<String>`, `List<? extends T>` là non-reifiable; `String` và `List<?>` là reifiable.
2. **Tìm các điểm sửa mảng:** kiểm tra `args[index] = ...`, các phép ép mảng, hoặc alias `Object[]`.
3. **Tìm chỗ mảng thoát ra ngoài:** trả về mảng, lưu vào trường, đưa vào collection/view giữ tham chiếu mảng, hoặc chuyển cho phương thức khác có thể sửa/lưu.
4. **Kiểm tra kiểu phần tử khi đọc:** liệu một thao tác trước đó có thể đưa đối tượng khác kiểu vào mảng hay không?
5. **Kiểm tra lời gọi:** đối số có thể là mảng có sẵn và bị sửa qua alias; `null` có thể là mảng null; generic inference có phù hợp với API không?
6. **Chọn cách khai báo:** dùng `Collection` nếu phù hợp; chỉ gắn `@SafeVarargs` khi đã bảo đảm thân phương thức an toàn.
7. **Giữ cảnh báo có giá trị:** dùng `-Xlint:unchecked` và `-Xlint:varargs` để xem vị trí cần xem xét; tránh che cảnh báo trên diện rộng.

Ví dụ ngắn để phân biệt *đọc an toàn* và *giữ mảng có rủi ro*:

```java
// Có thể an toàn nếu không sửa/để lộ mảng.
@SafeVarargs
static <T> int countNonNull(T... elements) {
    int result = 0;
    for (T element : elements) {
        if (element != null) {
            result++;
        }
    }
    return result;
}

// Không nên khẳng định @SafeVarargs nếu trả mảng đầu vào ra ngoài:
static <T> T[] expose(T... elements) {
    return elements; // Mảng varargs thoát khỏi phương thức.
}
```

Không phải mọi phương thức trả về mảng đều ngay lập tức gây heap pollution, nhưng việc đưa mảng varargs generic ra ngoài khiến việc kiểm soát nơi sử dụng/sửa mảng trở nên khó khăn. Đây là điểm cần xem lại khi đánh giá an toàn của một API.

## 10. Tự kiểm tra

### Câu 1: Kiểu nào là reifiable?

Với các kiểu `String`, `List<?>`, `List<String>`, `T`, `List<?>[]`, kiểu nào reifiable?

**Đáp án:** `String`, `List<?>` và `List<?>[]` là reifiable. `List<String>` và tham số kiểu `T` thông thường không reifiable.

### Câu 2: Điều gì xảy ra khi chạy?

```java
static void broken(List<String>... values) {
    Object[] alias = values;
    alias[0] = List.of(10);
    System.out.println(values[0].get(0).length());
}

broken(List.of("hello"));
```

**Đáp án:** Đoạn khai báo có thể phát cảnh báo về non-reifiable varargs; lời gọi cũng có thể phát cảnh báo unchecked. Khi chạy, câu gán vào `alias` làm vị trí đầu chứa `List<Integer>`, nhưng biểu thức `values[0].get(0)` được coi là `String`. JVM thực hiện ép kiểu để gọi `length()` và ném `ClassCastException`. Lỗi không bị ngăn bởi generic type checking tại thời gian chạy.

### Câu 3: Có nên thêm `@SafeVarargs`?

```java
static <T> List<T> copy(T... values) {
    List<T> result = new ArrayList<>();
    for (T value : values) {
        result.add(value);
    }
    return result;
}
```

**Đáp án:** Có thể dùng `@SafeVarargs` cho phương thức `static` này sau khi kiểm tra rằng phần thân chỉ đọc phần tử từ mảng và đưa chúng vào danh sách mới; không sửa hay công bố tham chiếu mảng. Cần có import `java.util.ArrayList` và `java.util.List`.

### Câu 4: Vì sao không dùng `@SafeVarargs` cho mọi phương thức varargs?

**Đáp án:** Annotation có điều kiện áp dụng về khả năng override và phải phản ánh sự an toàn thực sự của thân phương thức. Nếu gắn vào mã có thao tác gây heap pollution, các cảnh báo ở người gọi có thể bị che mất mà lỗi runtime vẫn tồn tại.

## 11. Tài liệu chính thức để đối chiếu

- [Java Language Specification, mục 4.7 — Reifiable Types](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-4.html#jls-4.7): phạm vi kiểu còn có thể kiểm tra ở runtime.
- [Java Language Specification, mục 8.4.1 — Formal Parameters](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html#jls-8.4.1): khai báo và cảnh báo liên quan đến varargs.
- [Java Language Specification, mục 9.6.4.7 — @SafeVarargs](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html#jls-9.6.4.7): tác dụng, hạn chế và ý nghĩa của annotation.
- [Java SE 26 API — SafeVarargs](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/SafeVarargs.html): các loại phương thức/constructor được phép và cảnh báo đối với mã nguy hiểm.
- [Oracle — Non-Reifiable Types](https://docs.oracle.com/javase/tutorial/java/generics/nonReifiableVarargsType.html): ví dụ heap pollution và lý do generic varargs phát cảnh báo.

**Điều cần ghi nhớ:** generic varargs hợp lệ về mặt cú pháp nhưng việc biểu diễn chúng bằng mảng có thể làm suy yếu kiểm tra kiểu ở thời gian chạy. Giải pháp là thiết kế API không làm hỏng hoặc rò rỉ mảng, xem xét dùng collection khi phù hợp và chỉ dùng `@SafeVarargs` như một cam kết đã được kiểm chứng.

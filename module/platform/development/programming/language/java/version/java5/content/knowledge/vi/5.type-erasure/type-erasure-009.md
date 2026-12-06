# Giới hạn kiểm tra `instanceof` đối với đối số kiểu

> **Chương:** Xóa kiểu (*Type Erasure*) · **Module:** `JAVA_VERSION_JAVA5`  
> **Trọng tâm:** Nắm được điều `instanceof` thực sự kiểm tra khi làm việc với generic type, vì sao không thể dùng nó để xác thực trực tiếp đối số kiểu như `String` trong `List<String>`, và những cách kiểm tra an toàn đang áp dụng trong Java hiện đại. Generic và type erasure được đưa vào từ Java 5; bài cũng chú thích các cải tiến hữu ích ở các phiên bản mới hơn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **kiểu của đối tượng ở runtime** với **đối số kiểu generic được kiểm tra khi biên dịch**.
2. Giải thích được vì sao `obj instanceof List<?>` hợp lệ nhưng `obj instanceof List<String>` thường không hợp lệ khi `obj` chỉ có kiểu `Object`.
3. Phân biệt **reifiable type** (kiểu có thể được runtime biểu diễn đầy đủ ở mức cần kiểm tra) và **non-reifiable type**.
4. Hiểu hạn chế của `instanceof T` với type parameter `T`, kể cả khi có `T extends Bound`.
5. Sử dụng `Class<T>.isInstance` và `Class<T>.cast` để kiểm tra một **kiểu lớp cụ thể**.
6. Kiểm tra từng phần tử của collection và tạo bản sao có kiểu an toàn khi phải nhận dữ liệu từ nguồn chưa rõ kiểu.
7. Biết sự thay đổi về một số phép kiểm tra `instanceof` có thể xác minh tĩnh từ **Java 16**, nhưng không nhầm đó là kiểm tra đối số generic tại runtime.
8. Nhận diện rủi ro của raw type, unchecked cast và *heap pollution*.

**Nguyên tắc xuyên suốt:** `instanceof` dựa vào thông tin về **loại đối tượng tại runtime**. Đối số generic như `String` trong `List<String>` thường **không được lưu như một đặc điểm runtime riêng của từng đối tượng collection**. Compiler kiểm tra các quan hệ generic từ mã nguồn; JVM không thể tự suy ra chúng khi chỉ cầm một tham chiếu `Object`.

## 2. `instanceof` bình thường kiểm tra điều gì?

Với kiểu thông thường, `instanceof` trả về `true` nếu đối tượng ở bên trái tương thích với kiểu được kiểm tra ở bên phải. Giá trị `null` luôn cho kết quả `false`.

```java
Object item = "Java";

System.out.println(item instanceof String);       // true
System.out.println(item instanceof CharSequence); // true
System.out.println(item instanceof Number);       // false

Object nothing = null;
System.out.println(nothing instanceof String);    // false
```

Không có phép so sánh chuỗi tên class trong đoạn trên. Runtime kiểm tra quan hệ subtype/cài đặt interface của **đối tượng**.

Từ Java 16, *pattern matching for instanceof* cho phép gắn biến cục bộ đã kiểm tra kiểu:

```java
Object input = "Generics";

if (input instanceof String text) {
    // Biến text đã được compiler xác định là String.
    System.out.println(text.length());
}
```

Cơ chế này vẫn là kiểm tra runtime về `String`. Nó không bổ sung khả năng xác thực `List<String>` chỉ bằng việc kiểm tra một đối tượng `List`.

## 3. Vì sao type erasure làm phát sinh giới hạn?

Giả sử cùng một lớp `Box<T>` được dùng với nhiều đối số kiểu:

```java
final class Box<T> {
    private final T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}

Box<String> textBox = new Box<>("hello");
Box<Integer> numberBox = new Box<>(123);
```

Ở thời điểm biên dịch, `Box<String>` cho phép lấy ra `String` mà không cần viết ép kiểu tường minh; `Box<Integer>` cho phép lấy ra `Integer`.

Nhưng hai đối tượng này có **cùng class runtime**:

```java
boolean sameClass = textBox.getClass() == numberBox.getClass();
System.out.println(sameClass); // true
```

Không có hai class runtime độc lập tên là `Box<String>` và `Box<Integer>`. Thông qua **type erasure**, trình biên dịch xóa phần lớn đối số kiểu khỏi kiểu được dùng để thực thi. Với `T` không có bound tường minh, erasure của `T` là `Object`; compiler chèn các phép kiểm tra/ép kiểu phù hợp khi cần.

Mô hình khái niệm:

```text
Mã nguồn có generic                   Mã sau type erasure (minh họa)
--------------------                 --------------------------------
Box<String> textBox                  Box textBox
Box<Integer> numberBox               Box numberBox

T Box<T>.get()                        Object Box.get()

textBox.get() -> String               Lấy Object rồi kiểm tra/ép sang String
```

Bảng trên **không phải** bản dịch bytecode chính xác cho mọi trường hợp; nó giải thích vì sao JVM có thể dùng chung một định nghĩa class cho nhiều đối số kiểu.

**Hệ quả:** Nếu bạn chỉ nhận một `Object` chứa `List<String>`, runtime có thể kiểm tra nó là `List`, nhưng không có thông tin chung đáng tin cậy để khẳng định “mọi phần tử đều là `String`” chỉ bằng một phép `instanceof`.

## 4. Kiểu reifiable và non-reifiable

Java Language Specification dùng thuật ngữ **reifiable type** cho kiểu mà thông tin kiểu cần thiết có mặt đầy đủ tại runtime. Đối với generic, điều quan trọng nhất là: **kiểu tham số hóa với mọi đối số là wildcard không giới hạn** như `List<?>` vẫn reifiable, còn `List<String>` thì không.

| Kiểu Java | Có reifiable không? | Cách dùng liên quan đến `instanceof` |
| --- | --- | --- |
| `String`, `Number`, `CharSequence` | Có | `value instanceof String`, v.v. |
| `String[]` | Có | `value instanceof String[]` |
| `List` (raw type) | Có | Có thể kiểm tra runtime, nhưng không nên dùng raw type trong API mới |
| `List<?>` | Có | `value instanceof List<?>` |
| `Map<?, ?>` | Có | `value instanceof Map<?, ?>` |
| `List<String>` | Không | Không thể dùng để xác minh tham số kiểu trên một `Object` |
| `List<? extends Number>` | Không | Wildcard có bound không làm kiểu này reifiable |
| `T` trong `<T>` | Không | Không được viết `value instanceof T` |
| `T` trong `<T extends Number>` | Không | Bound không biến `T` thành kiểu có đầy đủ thông tin runtime |

**Lưu ý phiên bản:** Từ Java 16, một số biểu thức `instanceof` nhắm đến **kiểu tham số hóa không reifiable** được compiler chấp nhận **khi phép kiểm tra có thể bảo đảm an toàn tĩnh từ kiểu của biểu thức nguồn**. Điều này không làm `List<String>` trở thành reifiable và cũng không cho JVM khả năng đọc đối số kiểu của một collection tùy ý. Mục 8 trình bày ví dụ cụ thể.

## 5. Kiểm tra kiểu collection: `List<?>` hợp lệ, `List<String>` thường không

Khi nhận một giá trị không biết trước kiểu:

```java
Object candidate = java.util.List.of("An", "Bình");

if (candidate instanceof java.util.List<?>) {
    System.out.println("Đây là một List");
}
```

Tại đây, điều được kiểm tra là đối tượng thực sự triển khai `List`. Dấu `?` không yêu cầu runtime truy xuất loại phần tử.

Cú pháp hiện đại (Java 16+) gọn hơn nhờ pattern matching:

```java
Object candidate = java.util.List.of("An", "Bình");

if (candidate instanceof java.util.List<?> values) {
    System.out.println("Số phần tử: " + values.size());
    Object first = values.get(0);
    System.out.println(first);
}
```

Trong nhánh `if`:

- `values` có kiểu tĩnh `List<?>`.
- `values.get(0)` an toàn khi danh sách có phần tử, nhưng kiểu đọc được chỉ bảo đảm là `Object`.
- `values.add("Mai")` bị từ chối vì loại phần tử cụ thể chưa được biết.

Ngược lại:

```java
Object candidate = java.util.List.of("An", "Bình");

// if (candidate instanceof java.util.List<String>) { }
// LỖI BIÊN DỊCH: không thể xác minh đối số kiểu String qua Object.

// if (candidate instanceof java.util.List<? extends CharSequence>) { }
// LỖI BIÊN DỊCH trong ngữ cảnh này: kiểu đích không reifiable
// và không thể chứng minh phép kiểm tra generic an toàn.
```

Sẽ **sai** nếu thay bằng `candidate instanceof List<?>` rồi kết luận mọi phần tử là `String`. Danh sách có thể đang chứa `Integer`, `String`, hoặc nhiều loại cùng tồn tại nếu khai báo bằng `List<Object>`.

### 5.1. Bảng phân biệt ba câu hỏi

| Câu hỏi thực tế | Phép kiểm tra/cơ chế phù hợp | Điều thực sự xác nhận |
| --- | --- | --- |
| Giá trị có phải một `List`? | `candidate instanceof List<?>` | Kiểu container |
| Giá trị có phải một `String`? | `candidate instanceof String` | Kiểu của chính đối tượng |
| Mọi phần tử của `List` có phải `String`? | Kiểm tra từng phần tử, hoặc hợp đồng dữ liệu đã được kiểm chứng từ nguồn | Kiểu từng phần tử tại thời điểm kiểm tra |

Trong API đã được kiểm tra tĩnh từ đầu đến cuối, không phải lúc nào cũng cần kiểm tra các phần tử tại runtime. Kiểm tra runtime chủ yếu cần tại **ranh giới dữ liệu không đáng tin**: dữ liệu deserialization, reflection, mã cũ dùng raw type, hoặc đầu vào từ API trả `Object`.

## 6. Giới hạn của `instanceof T` với tham số kiểu

Xét generic method:

```java
static <T> boolean matches(Object value) {
    // return value instanceof T; // LỖI BIÊN DỊCH
    return value != null;
}
```

`T` là tham số kiểu và không biểu diễn thành một class runtime riêng tại điểm kiểm tra. Compiler không thể tạo phép kiểm tra runtime cho một `T` chưa biết. Đặt giới hạn trên cũng không thay đổi quy tắc đó:

```java
static <T extends Number> boolean isActualT(Object value) {
    // return value instanceof T; // VẪN LỖI
    return value instanceof Number; // Kiểm tra Number, không kiểm tra T
}
```

Đoạn thứ hai không chứng minh giá trị có kiểu `T`. Nếu `T` tại một lời gọi được suy luận là `Integer`, biểu thức `value instanceof Number` vẫn trả `true` cho một `Double`.

Tuy nhiên, có thể kiểm tra trực tiếp **một kiểu cụ thể** khi thao tác với giá trị generic:

```java
static <T> boolean isStringValue(T value) {
    return value instanceof String;
}
```

Đoạn này hợp lệ vì kiểu đích `String` tồn tại rõ ràng ở runtime. Nó hỏi “đối tượng hiện tại có phải String không?”, không hỏi “đối số kiểu `T` của phương thức có phải String không?”.

### 6.1. Vì sao `T extends SomeClass` chưa đủ?

Bound cung cấp một **ràng buộc khi biên dịch**: `T` phải là subtype của `SomeClass`. Nó không cung cấp một đối tượng `Class<T>` đại diện cho chính `T` ở runtime.

Ví dụ `<T extends Number>` cho phép gọi `doubleValue()` trên biến kiểu `T`, nhưng không cho phép kiểm tra `instanceof T`. Hai bài toán khác nhau:

- **Sử dụng hành vi do bound bảo đảm:** có thể kiểm tra tĩnh.
- **Xác định đối tượng bất kỳ có đúng kiểu `T` nào:** cần thêm thông tin runtime hoặc một hợp đồng dữ liệu cụ thể.

## 7. `Class<T>`: truyền thông tin lớp runtime một cách tường minh

Khi thật sự cần kiểm tra `T`, có thể nhận **class token** từ người gọi:

```java
import java.util.Objects;

public final class TypeChecks {
    private TypeChecks() {}

    public static <T> boolean isInstanceOf(Object value, Class<T> type) {
        Objects.requireNonNull(type, "type");
        return type.isInstance(value);
    }

    public static <T> T requireInstance(Object value, Class<T> type) {
        Objects.requireNonNull(type, "type");
        Objects.requireNonNull(value, "value");
        return type.cast(value);
    }
}
```

Sử dụng:

```java
boolean ok = TypeChecks.isInstanceOf("Java", String.class); // true
boolean no = TypeChecks.isInstanceOf(42, String.class);     // false

String text = TypeChecks.requireInstance("Java", String.class);

// String wrong = TypeChecks.requireInstance(42, String.class);
// Biên dịch có thể chấp nhận lời gọi, nhưng runtime ném ClassCastException.
```

**Ý nghĩa các API:**

- `Class<T>.isInstance(value)` trả `true` nếu `value` không `null` và là instance của class/interface được token đại diện.
- `Class<T>.cast(value)` trả giá trị được kiểm tra/ép theo token hoặc ném `ClassCastException` nếu không tương thích; bản thân `cast(null)` trả `null`, vì vậy ví dụ `requireInstance` kiểm tra `null` riêng.
- Không có lời gọi `new T()` hoặc `value instanceof T` trong triển khai.

### 7.1. Giới hạn của class token

`Class<T>` mô tả một lớp/interface runtime, **không tự lưu đối số generic lồng nhau**. Bạn có thể truyền `String.class`, `Integer.class`, `List.class`, nhưng **không có** class literal `List<String>.class`.

```java
Class<String> stringType = String.class;
Class<?> listType = java.util.List.class;

// Class<java.util.List<String>> nested = java.util.List<String>.class;
// LỖI: không tồn tại class literal cho đối số kiểu tham số hóa.
```

`List.class.isInstance(value)` kiểm tra được “có phải List hay không”, nhưng **không** kiểm tra từng phần tử có phải `String`. Để xác thực kiểu collection, cần logic bổ sung.

Nếu bài toán thật sự cần truyền thông tin kiểu lồng nhau (ví dụ `List<Map<String, Integer>>`), một thư viện có thể định nghĩa *type token* giữ cấu trúc `Type`, `ParameterizedType` hoặc schema. Tuy nhiên, **việc giữ mô tả kiểu** và **việc xác thực dữ liệu bên trong** vẫn là hai bước riêng; đừng cho rằng type token tự làm JVM thực hiện `instanceof List<String>`.

## 8. Sự thay đổi từ Java 16: một số phép kiểm tra có thể chứng minh tĩnh

Có một điểm cần hiểu chính xác khi đọc mã Java hiện đại:

Trước Java 16, toán hạng kiểu ở bên phải `instanceof` phải là kiểu *reifiable*. Từ Java 16, quy tắc được nới để cho phép **một số kiểu tham số hóa không reifiable** khi quan hệ kiểu của biểu thức nguồn cho phép compiler kiểm tra phép chuyển kiểu một cách an toàn.

Ví dụ hợp lệ từ **Java 16+**:

```java
import java.util.ArrayList;
import java.util.List;

List<String> words = new ArrayList<>();
boolean isArrayList = words instanceof ArrayList<String>;
System.out.println(isArrayList); // true
```

Vì `words` **đã có kiểu tĩnh `List<String>`**, compiler biết đối số `String` trong hợp đồng của biến. Phép `instanceof ArrayList<String>` ở đây chỉ còn xác nhận hình dạng runtime phù hợp với `ArrayList`; nó **không đọc `String` từ metadata runtime của đối tượng**.

Ngược lại, khi nguồn chỉ là `Object`, việc kiểm tra một loại generic cụ thể không được biện minh bằng quan hệ kiểu đã biết:

```java
Object unknown = new ArrayList<String>();

// boolean valid = unknown instanceof ArrayList<String>;
// LỖI BIÊN DỊCH: không có bảo đảm kiểu tĩnh phù hợp.

boolean isArrayList = unknown instanceof ArrayList<?>;
```

**Cách ghi nhớ chính xác:** Java 16+ có nới quy tắc `instanceof` về tính reifiable trong trường hợp **phép chuyển kiểu kiểm tra được ở thời điểm biên dịch**. Nó **không** thay đổi thực tế rằng một `ArrayList<String>` và một `ArrayList<Integer>` không có thông tin đối số kiểu riêng để phân biệt bằng `instanceof` từ một `Object` tùy ý.

Vì mục đích nhập liệu động, nhận dữ liệu bên ngoài hoặc reflection, vẫn dùng `instanceof List<?>` rồi kiểm tra phần tử theo hợp đồng dữ liệu.

## 9. Dùng pattern matching cùng `List<?>` để kiểm tra đầu vào

Đây là mẫu thực tế hữu ích khi nhận tham số `Object` mà chương trình kỳ vọng là danh sách:

```java
static void printListSize(Object input) {
    if (!(input instanceof java.util.List<?> elements)) {
        throw new IllegalArgumentException("Cần một List");
    }

    System.out.println("Số phần tử: " + elements.size());
}
```

Đoạn trên dùng **pattern matching `instanceof` (Java 16+)** và có *flow scoping*: sau nhánh `if` kết thúc bằng `throw`, biến `elements` vẫn nằm trong phạm vi an toàn của phần mã tiếp theo.

Nhưng kiểu của `elements` vẫn là `List<?>`:

```java
static void printStringsOnly(Object input) {
    if (!(input instanceof java.util.List<?> elements)) {
        throw new IllegalArgumentException("Cần một List");
    }

    for (Object element : elements) {
        if (!(element instanceof String text)) {
            throw new IllegalArgumentException("Phần tử không phải String");
        }
        System.out.println(text);
    }
}
```

Mỗi phần tử được kiểm tra độc lập. Không có phép ép kiểu toàn bộ `List<?>` thành `List<String>`.

**Điều cần cân nhắc:** Nếu danh sách được thay đổi bởi thành phần khác trong khi kiểm tra, trạng thái sau khi kiểm tra có thể khác. Khi cần dùng dữ liệu đã được xác thực lâu dài, nên tạo một **bản sao độc lập** trong quá trình kiểm tra và có chính sách đồng bộ phù hợp với nguồn dữ liệu.

## 10. Thiết kế helper nhận `Object` và trả `List<T>` đã kiểm tra

Một kỹ thuật có ích ở ranh giới dữ liệu là: kiểm tra **outer container**, kiểm tra **từng phần tử**, rồi tạo một danh sách mới có kiểu xác định.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class CheckedLists {
    private CheckedLists() {}

    public static <T> List<T> copyOfType(Object candidate, Class<T> elementType) {
        Objects.requireNonNull(elementType, "elementType");

        if (!(candidate instanceof List<?> input)) {
            throw new IllegalArgumentException("Giá trị đầu vào phải là List");
        }

        List<T> result = new ArrayList<>(input.size());
        for (int i = 0; i < input.size(); i++) {
            Object element = input.get(i);

            if (!elementType.isInstance(element)) {
                throw new IllegalArgumentException(
                    "Phần tử tại index " + i + " không thuộc kiểu "
                        + elementType.getName()
                );
            }

            result.add(elementType.cast(element));
        }

        return List.copyOf(result);
    }
}
```

Sử dụng:

```java
Object input = List.of("An", "Bình");
List<String> names = CheckedLists.copyOfType(input, String.class);

System.out.println(names);        // [An, Bình]
System.out.println(names.get(0).length()); // 2
```

Nếu `input` là `List.of("An", 42)` thì phép kiểm tra trên phần tử thứ hai sẽ ném `IllegalArgumentException`. Với `elementType = String.class`, `null` cũng bị từ chối vì `String.class.isInstance(null)` là `false`.

**Vì sao cách này an toàn hơn unchecked cast?**

- `instanceof List<?>` chỉ xác minh **hình dạng container**.
- `Class<T>.isInstance` xác minh **từng phần tử** bằng cơ chế runtime hợp lệ.
- `Class<T>.cast` chuyển phần tử đã kiểm tra thành `T`, không cần ép toàn bộ collection bằng unchecked cast.
- `List.copyOf` (Java 10+) cho danh sách **không cho phép sửa qua API danh sách đó** và có dữ liệu tách khỏi `input`. Đoạn mã không xác minh cấu trúc generic **bên trong một `T` đã là kiểu tham số hóa**, vì `Class<T>` chỉ biết class runtime.

Cấu hình này hữu ích cho dữ liệu đầu vào nhỏ hoặc vừa. Nếu đầu vào rất lớn, cần xét chi phí O(n) để duyệt và sao chép, giới hạn kích thước, chính sách báo lỗi, và cách đồng bộ nếu danh sách nguồn có thể thay đổi đồng thời.

## 11. Tại sao không nên ép `List<?>` thành `List<String>`?

Đoạn sau **không phải** cách xác thực dữ liệu:

```java
static List<String> unsafe(Object candidate) {
    if (!(candidate instanceof List<?>)) {
        throw new IllegalArgumentException("Cần List");
    }

    @SuppressWarnings("unchecked")
    List<String> result = (List<String>) candidate;
    return result;
}
```

Phép ép kiểu này bị **unchecked**: JVM không thể xác minh `String` trong `List<String>`. Việc đặt `@SuppressWarnings("unchecked")` chỉ ẩn cảnh báo; nó không tự làm dữ liệu an toàn.

Chẳng hạn:

```java
List<Integer> numbers = List.of(1, 2, 3);
List<String> wrong = unsafe(numbers);

// Đến lúc đọc phần tử qua kiểu String, có thể ném ClassCastException:
String first = wrong.get(0);
```

Do erasure, lỗi có thể xuất hiện **muộn hơn** thời điểm ép kiểu. Tương tự, raw type và thao tác ghi không kiểm tra có thể tạo *heap pollution*: một biến khai báo `List<String>` nhưng thực tế truy cập được phần tử không phải `String`.

**Quy tắc:** Chỉ dùng unchecked cast khi một lớp hạ tầng có hợp đồng riêng đã được kiểm chứng và quản lý chặt bất biến kiểu. Với dữ liệu đầu vào chưa tin cậy, hãy kiểm tra từng phần tử rồi xây dựng dữ liệu có kiểu.

## 12. Phân biệt ba loại “kiểm tra kiểu” thường bị nhầm

| Cơ chế | Thời điểm | Kiểm tra được gì | Không giải quyết được gì |
| --- | --- | --- | --- |
| `List<String>` và generic method | Biên dịch | Quan hệ kiểu được khai báo trong chương trình | Đối tượng bên ngoài được đưa vào dưới dạng `Object` có đúng cấu trúc dữ liệu không |
| `value instanceof List<?>` | Runtime | Đối tượng hiện tại là một `List` | `List` có phần tử `String` hay không |
| `String.class.isInstance(element)` | Runtime | Một phần tử là `String` | Kiểu của toàn bộ collection hay cấu trúc generic lồng nhau |
| Duyệt phần tử và tạo `List<T>` mới | Runtime + biên dịch | Các phần tử đã duyệt tuân một kiểu được kiểm tra | Tự xử lý mọi schema lồng nhau, dữ liệu biến đổi đồng thời hoặc bất biến nghiệp vụ |
| `getClass().getGenericSuperclass()` | Runtime reflection | Có thể đọc **khai báo generic của một class cha** | Không suy được đối số kiểu riêng của một instance `ArrayList<?>` tùy ý |

### Ví dụ về reflection cần hiểu đúng

```java
class StringList extends java.util.ArrayList<String> {}

System.out.println(StringList.class.getGenericSuperclass());
// Có thể nhận Type mô tả ArrayList<java.lang.String>
```

Ở đây generic type `String` được ghi **trong khai báo lớp `StringList`**. Đây là thông tin về **cấu trúc class**, khác hẳn đối số kiểu của một thể hiện tạo bằng `new ArrayList<String>()`.

Sự tồn tại của metadata generic trong reflection **không** làm `instanceof List<String>` trở thành phép xác minh nội dung collection.

## 13. Những bẫy phổ biến trong Java hiện đại

### 13.1. Nhầm `List<?>` và `List<Object>`

```java
List<String> names = new java.util.ArrayList<>();
List<?> any = names;               // Hợp lệ

// List<Object> objects = names;  // LỖI: generics bất biến
```

`List<?>` có thể **đọc** phần tử dưới kiểu `Object`, nhưng không mặc nhiên cho **ghi** một `Object` bất kỳ. `List<Object>` cho phép thêm các `Object` mà collection hỗ trợ, nên không thể thay thế nó bằng `List<String>`.

### 13.2. Nhầm `List<? extends Number>` là “có thể kiểm tra được số”

```java
Object input = List.of(1, 2, 3);

if (input instanceof List<?> numbers) {
    // Có thể có Number, String hoặc loại khác.
    // Cần kiểm tra từng phần tử trước khi dùng như Number.
}
```

Kiểu `List<? extends Number>` có ý nghĩa **ở thời điểm biên dịch** khi mã đã có một tham chiếu generic tuân hợp đồng. Nó không tạo metadata runtime cho phép `Object instanceof List<? extends Number>` xác nhận mọi phần tử.

### 13.3. Nhầm `instanceof Bound` với `instanceof T`

Trong `<T extends Number>`:

```java
static <T extends Number> void example(Object value) {
    boolean number = value instanceof Number; // Hợp lệ
    // boolean actualT = value instanceof T;  // Không hợp lệ
}
```

`number` chỉ phản ánh quan hệ runtime với `Number`, không phải với kiểu `T` cụ thể.

### 13.4. Nhầm pattern variable với kết quả tự suy luận kiểu phần tử

```java
Object input = List.of("a", "b");

if (input instanceof List<?> values) {
    Object first = values.get(0); // Đúng
    // String text = values.get(0); // Không đủ thông tin kiểu
}
```

Pattern matching gắn biến `values` với kiểu `List<?>` mà compiler đã chứng minh; không tự “phân tích” danh sách để suy ra `List<String>`.

### 13.5. Nhầm kiểu được suy luận trong generic method thành kiểm tra runtime

```java
static <T> T head(List<T> values) {
    return values.get(0);
}

List<String> names = List.of("An");
String text = head(names);
```

Compiler suy luận `T = String` từ **chữ ký khai báo** của `names`. Việc `head` trả `String` không có nghĩa JVM đã kiểm tra mọi phần tử tại runtime. Nếu một thành phần dùng raw type làm hỏng danh sách, vẫn có thể xảy ra `ClassCastException`.

## 14. Ví dụ hoàn chỉnh có thể biên dịch và chạy

Ví dụ dưới đây dùng **Java 17+** để kết hợp pattern matching (Java 16+) với `List.of` (Java 9+) và `List.copyOf` (Java 10+). Đây đều là kỹ thuật còn được sử dụng trong Java hiện đại.

Tạo tệp `InstanceofErasureDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class InstanceofErasureDemo {
    private InstanceofErasureDemo() {}

    static final class Box<T> {
        private final T value;

        Box(T value) {
            this.value = value;
        }

        T get() {
            return value;
        }
    }

    static <T> List<T> checkedCopy(Object candidate, Class<T> elementType) {
        Objects.requireNonNull(elementType, "elementType");

        if (!(candidate instanceof List<?> input)) {
            throw new IllegalArgumentException("Giá trị đầu vào phải là List");
        }

        List<T> output = new ArrayList<>(input.size());

        for (int i = 0; i < input.size(); i++) {
            Object element = input.get(i);

            if (!elementType.isInstance(element)) {
                throw new IllegalArgumentException(
                    "Sai kiểu ở index " + i + ": cần " + elementType.getSimpleName()
                );
            }

            output.add(elementType.cast(element));
        }

        return List.copyOf(output);
    }

    static <T> boolean isRuntimeType(Object value, Class<T> type) {
        return Objects.requireNonNull(type, "type").isInstance(value);
    }

    public static void main(String[] args) {
        // Hai lần chuyên biệt hóa generic chia sẻ cùng một class runtime.
        Box<String> box1 = new Box<>("Java");
        Box<Integer> box2 = new Box<>(5);
        System.out.println(box1.getClass() == box2.getClass()); // true

        Object input = List.of("An", "Bình");

        // Kiểm tra outer type mà không cố truy xuất type argument runtime.
        if (input instanceof List<?> values) {
            System.out.println("size=" + values.size()); // size=2
        }

        // Kiểm tra từng element trước khi tạo một List<String> độc lập.
        List<String> names = checkedCopy(input, String.class);
        System.out.println(names.get(0)); // An
        System.out.println(names.get(1).length()); // 4

        System.out.println(isRuntimeType("ok", String.class)); // true
        System.out.println(isRuntimeType(7, String.class));    // false

        // Runtime cho biết class ArrayList, không cho biết type argument.
        List<String> strings = new ArrayList<>();
        List<Integer> integers = new ArrayList<>();
        System.out.println(strings.getClass() == integers.getClass()); // true

        // Java 16+: phép thử hợp lệ vì List<String> đã biết ở compile-time.
        System.out.println(strings instanceof ArrayList<String>); // true

        try {
            checkedCopy(List.of("An", 42), String.class);
        } catch (IllegalArgumentException e) {
            System.out.println("invalid element detected");
        }
    }
}
```

Biên dịch và chạy từ thư mục chứa tệp:

```bash
javac InstanceofErasureDemo.java
java InstanceofErasureDemo
```

Kết quả dự kiến:

```text
true
size=2
An
4
true
false
true
true
invalid element detected
```

**Giải thích kết quả thứ tám:** `strings instanceof ArrayList<String>` hợp lệ trên Java 16+ trong ngữ cảnh được khai báo cụ thể, vì compiler đã biết `strings` là `List<String>`. Runtime vẫn chỉ kiểm tra đối tượng có là `ArrayList`; nó không phân biệt các instance theo `String` hay `Integer`.

## 15. Checklist khi phải kiểm tra dữ liệu generic tại runtime

Khi một API trả về `Object` nhưng bạn cần dữ liệu kiểu `List<T>`, hãy xét tuần tự:

1. **Kiểm tra container:** `value instanceof List<?>` có đúng không?
2. **Kiểm tra null và kích thước:** danh sách rỗng có hợp lệ không? phần tử `null` có được chấp nhận không?
3. **Xác định kiểu phần tử cần kiểm tra:** có `Class<T>` tương ứng không? kiểu có lồng generic không?
4. **Kiểm tra từng phần tử:** `elementType.isInstance(element)`; cần thêm kiểm tra miền giá trị hoặc schema không?
5. **Tạo bản sao có kiểu** nếu kết quả phải an toàn để dùng lâu dài; đừng trả về một tham chiếu có thể bị thay đổi ngoài ý muốn.
6. **Kiểm soát truy cập đồng thời:** danh sách nguồn có thể bị thay đổi trong lúc duyệt hay không?
7. **Duy trì hợp đồng kiểu trong code:** sau khi đã chuyển sang `List<T>` an toàn, tận dụng compile-time generics thay vì kiểm tra `instanceof` mọi nơi.
8. **Không dựa vào suppression để xác thực:** `@SuppressWarnings("unchecked")` chỉ ẩn cảnh báo, không kiểm chứng phần tử.

Trường hợp đầu vào là JSON hoặc cấu trúc lồng nhau, bạn còn cần một **schema/decoder** phù hợp. Một `Class<List>` không thể xác minh `List<Map<String, Integer>>` nếu chỉ kiểm tra đối tượng ngoài.

## 16. Bài tập tự kiểm tra

### Bài 1 — Phân biệt hai phép kiểm tra

Cho:

```java
Object a = List.of(1, 2, 3);
boolean x = a instanceof List<?>;
```

**Hỏi:** `x` bằng bao nhiêu? Sau kiểm tra, có thể chắc chắn mọi phần tử là `Integer` không?

**Đáp án:** `x` là `true`. Chỉ biết `a` là `List`; không có bảo đảm kiểu phần tử `Integer` chỉ từ phép kiểm tra này.

### Bài 2 — Vì sao kiểu `T` không dùng được?

```java
static <T extends CharSequence> boolean check(Object value) {
    // return value instanceof T;
    return value instanceof CharSequence;
}
```

**Hỏi:** Vì sao dòng chú thích không biên dịch? Dòng còn lại có thay thế đúng ý nghĩa `T` không?

**Đáp án:** `T` là type variable không reifiable. `value instanceof CharSequence` chỉ kiểm tra giá trị có thực hiện `CharSequence`, không xác định kiểu cụ thể `T`.

### Bài 3 — Class token có làm được `List<String>` không?

**Hỏi:** Dùng `List.class.isInstance(value)` có đủ để xác thực toàn bộ danh sách chuỗi không? Vì sao không thể truyền `List<String>.class`?

**Đáp án:** Không. `List.class` là thông tin class/interface runtime, không chứa đối số kiểu `String`. `List<String>.class` không tồn tại vì không có class runtime độc lập tương ứng với chuyên biệt hóa generic này.

### Bài 4 — Tìm lỗi trong mã

```java
static List<String> convert(Object input) {
    if (input instanceof List<?>) {
        return (List<String>) input;
    }
    throw new IllegalArgumentException("not a list");
}
```

**Hỏi:** Phần nào không được kiểm chứng? Làm sao sửa để trả `List<String>` thực sự an toàn?

**Đáp án:** Phần tử của danh sách chưa được kiểm tra, cast có cảnh báo unchecked. Sửa bằng cách duyệt `List<?>`, kiểm tra `String.class.isInstance(element)`, thêm từng `String.class.cast(element)` vào danh sách mới và trả bản sao.

### Bài 5 — Hiểu đúng Java 16+

```java
List<String> words = new ArrayList<>();
boolean x = words instanceof ArrayList<String>;
```

**Hỏi:** Trên Java 17, tại sao biểu thức có thể biên dịch, và nó có kiểm tra từng phần tử là `String` không?

**Đáp án:** Kiểu tĩnh `List<String>` của biến `words` đã bảo đảm quan hệ generic cần thiết, cho phép compiler xác định phép chuyển kiểu phù hợp. Runtime chỉ kiểm tra `ArrayList`, không kiểm tra nội dung hay đối số kiểu runtime của collection.

### Bài 6 — Tình huống thực tế

Một plugin trả về `Object response`. Nghiệp vụ yêu cầu danh sách **chuỗi không null, tối đa 1000 phần tử**, dùng tiếp trong ứng dụng. Bạn sẽ làm gì?

**Gợi ý đáp án:** Kiểm tra `response instanceof List<?>`, giới hạn kích thước, duyệt và từ chối phần tử không phải `String` (bao gồm `null`), áp quy tắc giá trị chuỗi nếu cần, tạo bản sao `List<String>` không sửa được và bảo đảm nguồn không bị chỉnh sửa đồng thời trong quá trình xác thực.

## 17. Những nguyên tắc cần nhớ

- `instanceof` xác định **kiểu của đối tượng**, không khám phá đối số generic của một collection bất kỳ.
- `List<?>` là kiểu đích **reifiable** để kiểm tra container; `List<String>` không reifiable.
- `instanceof T` không hợp lệ khi `T` là type parameter, kể cả có giới hạn trên.
- `Class<T>` có thể kiểm tra runtime **một class/interface cụ thể**; kiểm tra danh sách yêu cầu kiểm tra từng phần tử.
- Java 16+ cho phép **một số** kiểm tra `instanceof` nhắm kiểu tham số hóa cụ thể khi quan hệ kiểu **đã được chứng minh tĩnh**; tính chất type erasure vẫn giữ nguyên.
- Khi nhận dữ liệu chưa rõ kiểu, giữ an toàn bằng `List<?>`, kiểm tra nội dung và xây dựng bản sao có kiểu; tránh raw type và unchecked cast.

## Tài liệu chuẩn để tham khảo

- [Java Language Specification — §4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): quy tắc xóa kiểu trong generic.
- [Java Language Specification — §4.7 Reifiable Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.7): định nghĩa kiểu có thể được runtime biểu diễn đầy đủ.
- [Java Language Specification — §15.20.2 Type Comparison Operator `instanceof`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.20.2): quy tắc kiểm tra và điều kiện kiểu.
- [Java Language Specification — §14.30 Patterns](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.30): các pattern được sử dụng với `instanceof`.
- [Java SE API — `Class.isInstance` và `Class.cast`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html): kiểm tra kiểu bằng runtime class token.
- [Oracle Java Tutorials — Non-Reifiable Types](https://docs.oracle.com/javase/tutorial/java/generics/nonReifiableVarargsType.html): phân biệt những kiểu không reifiable và các hệ quả trong Java generics.

**Ghi nhớ:** Đối số generic là hợp đồng kiểu mạnh ở thời điểm biên dịch. Trong Java hiện đại, hãy dùng `instanceof List<?>` để nhận diện container, `Class<T>` và kiểm tra phần tử khi cần xác thực dữ liệu, đồng thời giữ kết quả dưới một kiểu generic an toàn. Đừng dùng `instanceof` như một cách suy đoán kiểu phần tử mà type erasure không cung cấp ở runtime.

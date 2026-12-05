# Trùng chữ ký phương thức sau khi xóa kiểu trong Java

## 1. Vấn đề cần hiểu

**Type erasure** (xóa kiểu) là cơ chế cốt lõi của **generics**, được đưa vào Java 5 và vẫn áp dụng trong Java hiện đại. Trình biên dịch dùng thông tin generic để kiểm tra an toàn kiểu ở mã nguồn, sau đó biên dịch các tham số kiểu và kiểu tham số hóa theo những quy tắc xóa kiểu. Vì vậy, hai phương thức trông như nhận hai kiểu generic khác nhau có thể trở thành **cùng tên và cùng danh sách kiểu tham số sau khi xóa kiểu**.

Ví dụ tưởng như hợp lý nhưng **không biên dịch**:

```java
import java.util.List;

public class InvalidOverloads {
    static void print(List<String> names) {
        for (String name : names) {
            System.out.println(name);
        }
    }

    // Không được phép khai báo cùng phương thức trên:
    static void print(List<Integer> ids) {
        for (Integer id : ids) {
            System.out.println(id);
        }
    }
}
```

Về mặt mã nguồn, `List<String>` và `List<Integer>` khác nhau. Nhưng cả hai tham số phương thức đều xóa thành `List`. Hai phương thức cùng tên `print`, cùng số tham số và cùng kiểu tham số sau xóa kiểu. Trình biên dịch từ chối với thông báo kiểu như *name clash: ... have the same erasure*.

**Bài học này tập trung vào cách nhận diện và sửa xung đột chữ ký phương thức do xóa kiểu**, bao gồm overload, giới hạn kiểu `extends`, kế thừa/override, bridge method và cách thiết kế API an toàn.

## 2. Chữ ký phương thức và thông tin bị xóa

Khi bàn về overload trong Java, thông tin trọng tâm để phân biệt phương thức là **tên và kiểu các tham số hình thức**. Trong Java Language Specification, khái niệm *method signature* còn xét các tham số kiểu ở khai báo; tuy nhiên, **kiểu trả về không đủ để tạo một overload hợp lệ**.

Ví dụ thông thường:

```java
void handle(String text) { }
void handle(Integer number) { }
```

Hai phương thức này hợp lệ vì có danh sách kiểu tham số khác nhau: `String` và `Integer`.

Ngược lại:

```java
// Không thể cùng tồn tại trong một lớp:
String find() { return "A"; }
Integer find() { return 1; }
```

Hai khai báo chỉ khác **kiểu trả về**, nên cũng không thể overload. Đây là **quy tắc chung của Java**, ngay cả khi không liên quan tới generics.

Đối với generic, cần thêm một bước: **so sánh chữ ký sau khi xóa kiểu**. Trình biên dịch có các quy tắc để phát hiện phương thức có erasure xung đột, kể cả những trường hợp nhìn từ source code các kiểu đối số có vẻ khác nhau.

### 2.1. Ba quy tắc xóa kiểu quan trọng

| Khai báo ở mã nguồn | Dạng sau type erasure | Giải thích |
| --- | --- | --- |
| `List<String>` | `List` | Các đối số kiểu của kiểu tham số hóa bị xóa. |
| `List<Integer>` | `List` | Cũng trở thành `List`, gây nguy cơ trùng chữ ký. |
| `List<? extends Number>` | `List` | Wildcard ở bên trong `List` không đổi kiểu tham số runtime thành `Number`. |
| `Map<String, Integer>` | `Map` | Cả hai đối số kiểu đều không còn trong kiểu tham số sau erasure. |
| Biến kiểu `T` không có bound | `Object` | Erasure của `T` là `Object`. |
| Biến kiểu `T extends Number` | `Number` | Erasure của `T` là giới hạn đầu tiên. |
| Biến kiểu `T extends Comparable<T> & java.io.Serializable` | `Comparable` | Giới hạn ngoài cùng bên trái được dùng khi xóa `T`. |

Ví dụ:

```java
static <T> void send(T value) { }
// Dạng tham số sau erasure: send(Object value).

static <T extends Number> void total(T value) { }
// Dạng tham số sau erasure: total(Number value).

static <T extends Comparable<T> & java.io.Serializable>
void compare(T value) { }
// Dạng tham số sau erasure: compare(Comparable value).
```

Trong ví dụ trên, các dòng chú thích diễn giải **kiểu tham số sau erasure**, không phải các overload bổ sung được phép đặt ngay dưới khai báo gốc.

### 2.2. Type erasure không đồng nghĩa với “mọi thứ thành Object”

Lỗi phổ biến là cho rằng mọi `T` đều trở thành `Object`. Quy tắc đúng là:

- `T` không bị giới hạn: xóa thành `Object`.
- `T extends Number`: xóa thành `Number`.
- `T extends FirstBound & SecondBound`: xóa thành **giới hạn đầu tiên** (`FirstBound`).
- Kiểu tham số hóa `List<T>` hoặc `List<String>`: xóa thành kiểu thô tương ứng `List`, cho dù `T` có bound là gì.

Điểm cuối cùng giải thích vì sao giới hạn kiểu có thể giúp phân biệt **tham số trực tiếp `T`**, nhưng không giúp phân biệt hai phương thức cùng nhận `List<...>`.

## 3. Trường hợp kinh điển: overload bằng `List<String>` và `List<Integer>`

Xem hai khai báo:

```java
static void process(List<String> values) { }
static void process(List<Integer> values) { }
```

Suy ra:

```text
Trước khi xóa kiểu:
    process(List<String>)
    process(List<Integer>)

Sau khi xóa kiểu:
    process(List)
    process(List)
               ^ cùng danh sách tham số
```

**Kết luận:** Không thể phân biệt hai overload này một cách hợp lệ trong Java; lỗi được phát hiện **khi biên dịch**. Không có cơ chế “chờ tới runtime rồi xem danh sách chứa String hay Integer” để quyết định gọi phương thức nào.

Điều tương tự xảy ra với:

```java
// Từng cặp dưới đây KHÔNG được khai báo cùng tên trong một lớp.

void read(Map<String, Long> data) { }
void read(Map<Integer, Long> data) { }
// Cả hai có tham số sau erasure là Map.

void show(List<? extends Number> numbers) { }
void show(List<? super Integer> numbers) { }
// Cả hai có tham số sau erasure là List.

void accept(List<String> names) { }
void accept(List<?> unknown) { }
// Cả hai có tham số sau erasure là List.
```

Các đoạn mã trong khối trên là **ví dụ lỗi có chủ đích**, vì mỗi cặp đã trùng kiểu tham số sau xóa. Wildcard không tạo kiểu runtime riêng cho `List`.

## 4. Generic method: xung đột khi `T` bị xóa

Không chỉ lớp generic mới gặp xung đột. **Phương thức generic** có tham số kiểu riêng cũng có thể đụng overload.

### 4.1. Không có bound: `T` bị xóa thành `Object`

```java
public class InvalidGenericMethod {
    static <T> void print(T value) {
        System.out.println(value);
    }

    // Không hợp lệ: trùng chữ ký sau xóa kiểu với print(T).
    static void print(Object value) {
        System.out.println(value);
    }
}
```

`print(T)` trở thành `print(Object)` sau erasure. Hai khai báo không thể cùng tồn tại dù cách viết ở source khác nhau.

### 4.2. Bound trực tiếp quyết định kiểu sau erasure

```java
public class InvalidBoundedMethod {
    static <T extends Number> void log(T value) { }

    // Không hợp lệ: log(T) xóa thành log(Number).
    static void log(Number value) { }
}
```

Nếu bound đầu tiên là một interface, erasure của biến kiểu đó là interface:

```java
static <T extends CharSequence> void inspect(T value) { }
// Erasure: inspect(CharSequence).

// static void inspect(CharSequence value) { }
// Nếu khai báo thêm dòng này, hai phương thức trùng erasure.
```

### 4.3. Cùng dùng `List<T>` thì bound không cứu được

```java
static <T extends Number> void record(List<T> items) { }

// Không hợp lệ:
static void record(List<String> items) { }
```

Khi tham số hình thức là **`List<T>`**, erasure của toàn bộ kiểu tham số hóa là `List`. Vì vậy, dù `T extends Number`, nó vẫn không tạo ra chữ ký `record(List<Number>)` hoặc một biến thể khác để phân biệt overload.

## 5. Khi nào hai overload generic vẫn hợp lệ?

Erasure **không cấm mọi overload có generic**. Hai phương thức vẫn có thể khác nhau ở **kiểu tham số sau erasure**.

### 5.1. Kiểu collection gốc khác nhau

```java
import java.util.List;
import java.util.Set;

public class DistinctErasureDemo {
    static void print(List<String> values) {
        System.out.println("List: " + values);
    }

    static void print(Set<String> values) {
        System.out.println("Set: " + values);
    }

    public static void main(String[] args) {
        print(List.of("An", "Bình"));
        print(Set.of("Java", "Generics"));
    }
}
```

Hai tham số sau erasure lần lượt là `List` và `Set`, nên hai overload hợp lệ. `List.of` và `Set.of` có từ Java 9; nếu dùng JDK 8, thay bằng các collection được tạo từ `Arrays.asList` và `HashSet`.

### 5.2. Giới hạn đầu tiên khác với kiểu tham số còn lại

```java
public class ValidBoundedOverload {
    static <T extends Number> String describe(T value) {
        return "Number: " + value;
    }

    static String describe(CharSequence value) {
        return "Text: " + value;
    }

    public static void main(String[] args) {
        System.out.println(describe(42));     // Number: 42
        System.out.println(describe("Hello")); // Text: Hello
    }
}
```

Erasure của overload generic là `describe(Number)`, còn overload thứ hai là `describe(CharSequence)`, nên không trùng. Điều này không có nghĩa mọi lời gọi đều tự động không nhập nhằng: ví dụ `describe(null)` có thể gây lỗi **ambiguous method call** vì `null` tương thích với cả hai kiểu không có quan hệ kế thừa trực tiếp.

### 5.3. Khác danh sách tham số sau erasure

```java
static void export(List<String> names, java.nio.file.Path path) { }
static void export(List<Integer> ids, java.io.OutputStream stream) { }
```

Chữ ký sau erasure lần lượt là:

```text
export(List, Path)
export(List, OutputStream)
```

Hai phương thức trên khác tham số thứ hai nên **không trùng**. Tuy nhiên, thêm tham số giả chỉ nhằm né lỗi thường tạo API khó hiểu; ở mục 9 sẽ có phương án thiết kế rõ ràng hơn.

## 6. Wildcard cũng bị xóa khỏi chữ ký tham số

Wildcard mang ý nghĩa lớn ở compile time:

- `? extends Number` cho phép đọc các phần tử dưới kiểu `Number` nhưng không thêm một `Number` tùy ý.
- `? super Integer` cho phép thêm `Integer` nhưng chỉ đọc chắc chắn dưới kiểu `Object`.
- `?` thể hiện kiểu phần tử chưa biết.

Nhưng khi một trong các wildcard nằm trong `List<...>`, **kiểu tham số sau erasure vẫn là `List`**.

```java
// Không hợp lệ: hai phương thức có cùng erasure "transfer(List)".
static void transfer(List<? extends Number> source) { }
static void transfer(List<? super Number> destination) { }
```

Hai vai trò **nguồn đọc** và **đích ghi** được mô tả khác nhau về an toàn kiểu, nhưng vẫn không đủ để tạo overload có cùng tên và một tham số `List`.

Thay vì overload:

```java
static double sumNumbers(List<? extends Number> source) {
    double sum = 0;
    for (Number value : source) {
        sum += value.doubleValue();
    }
    return sum;
}

static void appendNumbers(
        List<? super Number> destination,
        List<? extends Number> source) {
    destination.addAll(source);
}
```

Hai tên phương thức phản ánh hai công việc thực tế và không còn gây xung đột. Đoạn ví dụ ở mục này cần `import java.util.List;`.

## 7. Kế thừa: trùng erasure không có nghĩa là override hợp lệ

Xung đột sau erasure có thể xuất hiện **giữa phương thức được kế thừa và phương thức khai báo trong lớp con**, không chỉ giữa hai phương thức đặt trong cùng một lớp.

Xem ví dụ:

```java
class Parent {
    void consume(List<String> values) { }
}

class Child extends Parent {
    // Không hợp lệ:
    void consume(List<Integer> values) { }
}
```

Trong mã nguồn, phương thức của `Child` không override `Parent.consume(List<String>)` vì tham số `List<Integer>` khác `List<String>`. Nhưng sau erasure, cả hai có dạng `consume(List)`. Java phát hiện **name clash: same erasure, yet neither overrides the other**.

Điểm cần phân biệt:

| Tình huống | Java xử lý |
| --- | --- |
| Overload với hai chữ ký sau erasure khác nhau | Có thể hợp lệ; còn phụ thuộc các quy tắc overload khác. |
| Hai phương thức cùng erasure trong một lớp mà không hình thành khai báo hợp lệ | Lỗi biên dịch. |
| Phương thức lớp con **override hợp lệ** một phương thức generic ở lớp cha | Được phép; compiler có thể sinh **bridge method**. |
| Phương thức lớp con có cùng erasure với phương thức kế thừa nhưng **không override** | Lỗi *name clash*. |

Không nên giải quyết trường hợp kế thừa bằng ép kiểu, raw type hay xóa `@Override`: đây là xung đột trong **quan hệ chữ ký**, không phải lỗi ở câu lệnh trong thân phương thức.

## 8. Override hợp lệ và bridge method

Java vẫn phải bảo toàn tính đa hình khi lớp con cụ thể hóa tham số kiểu của lớp cha. Để thực hiện điều đó sau erasure, trình biên dịch có thể tạo **bridge method** (phương thức cầu nối).

Chương trình sau **hợp lệ**:

```java
public class BridgeMethodDemo {
    static class Holder<T> {
        void set(T value) {
            System.out.println("Base: " + value);
        }
    }

    static class TextHolder extends Holder<String> {
        @Override
        void set(String value) {
            System.out.println("Text: " + value);
        }
    }

    public static void main(String[] args) {
        Holder<String> holder = new TextHolder();
        holder.set("Java"); // Text: Java
    }
}
```

Giải thích từng bước:

1. Trong mã nguồn, `Holder<T>.set(T)` được chuyên biệt hóa thành thao tác nhận `String` khi nhìn từ `Holder<String>`.
2. `TextHolder.set(String)` là một **override hợp lệ**; có thể đánh dấu `@Override` để compiler kiểm tra.
3. Sau erasure, phương thức khai báo trong `Holder` có tham số `Object`, còn phương thức hiện thực ở `TextHolder` có tham số `String`.
4. Compiler tạo thêm một bridge method tổng hợp có dạng khái niệm `set(Object)` trong `TextHolder` để chuyển lời gọi đa hình tới `set(String)`, có kiểm tra kiểu phù hợp khi cần.

Minh họa dạng **giản lược của mã sinh ra**, không phải mã Java cần tự viết:

```java
// MÃ GIẢ nhằm giải thích bridge method:
void set(Object value) {
    set((String) value);
}
```

### 8.1. Bridge method khác overload thông thường

**Bridge method do compiler tạo**, là một phần của cách Java duy trì quan hệ override sau erasure. Người viết mã không nên tự thêm một `set(Object)` vào `TextHolder`:

```java
class Holder<T> {
    void set(T value) { }
}

class TextHolder extends Holder<String> {
    @Override
    void set(String value) { }

    // Không hợp lệ: xung đột với erasure của set(T) kế thừa.
    void set(Object value) { }
}
```

Khai báo `set(Object)` trong lớp con gây name clash: nó có cùng erasure với `set(T)` của lớp cha nhưng không phải override phù hợp theo hợp đồng generic. Việc bridge method được compiler tạo ra khi override hợp lệ **không cho phép** ta tự tuyên bố một overload trùng erasure như thế.

### 8.2. Reflection có thể thấy bridge method

Nếu cần khảo sát hành vi tại runtime, Java Reflection có `Method.isBridge()` và `Method.isSynthetic()`:

```java
import java.lang.reflect.Method;

for (Method method : TextHolder.class.getDeclaredMethods()) {
    if (method.isBridge()) {
        System.out.println(method.getName()
                + " is bridge: " + method.isBridge());
    }
}
```

Đoạn mã này minh họa cách kiểm tra bridge method sau khi lớp được biên dịch; trong ứng dụng thông thường không cần dựa vào bridge method để gọi phương thức. Khi dùng Reflection hoặc framework mapping, cần biết rằng compiler có thể tạo các phương thức tổng hợp như vậy.

## 9. Cách sửa lỗi trùng chữ ký đúng mục đích

Không có một cách sửa duy nhất cho mọi API. Chọn cách phản ánh tốt nhất **quan hệ dữ liệu**.

### Cách 1 — Đặt tên phương thức theo công việc

Khi hai cách xử lý thật sự khác nhau:

```java
static void printNames(List<String> names) {
    names.forEach(System.out::println);
}

static void printIds(List<Integer> ids) {
    ids.forEach(System.out::println);
}
```

`printNames` và `printIds` không đụng chữ ký. Tên riêng còn diễn đạt ý nghĩa rõ hơn khi đọc mã.

### Cách 2 — Hợp nhất thành một generic method

Nếu logic giống nhau cho mọi kiểu phần tử:

```java
static <T> void printAll(List<T> items) {
    for (T item : items) {
        System.out.println(item);
    }
}

printAll(Arrays.asList("An", "Bình"));
printAll(Arrays.asList(10, 20));
```

Trình biên dịch suy luận `T` từ lời gọi. Chỉ có **một** phương thức, nên không có hai overload trùng erasure. Trong trường hợp chỉ cần đọc để in, có thể đơn giản hơn bằng `List<?>`:

```java
static void printAll(List<?> items) {
    for (Object item : items) {
        System.out.println(item);
    }
}
```

Đây là **phương án thay thế** của `printAll(List<T>)` ở trên; không khai báo cả hai cùng tên trong một lớp vì chúng cũng sẽ có erasure `printAll(List)`.

### Cách 3 — Chuyển hành vi khác nhau thành đối số

Nếu cùng thao tác trên danh sách nhưng cách xử lý từng phần tử khác nhau, `Consumer` giúp truyền hành vi rõ ràng:

```java
import java.util.List;
import java.util.function.Consumer;

static <T> void forEachItem(
        List<T> items,
        Consumer<? super T> operation) {
    for (T item : items) {
        operation.accept(item);
    }
}

forEachItem(List.of("An", "Bình"),
        name -> System.out.println("Tên: " + name));
forEachItem(List.of(10, 20),
        id -> System.out.println("Mã: " + id));
```

API chỉ có một phương thức `forEachItem`, an toàn kiểu và có thể mở rộng cho nhiều kiểu phần tử khác nhau. `Consumer` được bổ sung trong Java 8; `List.of` từ Java 9. Các ví dụ mã rời ở mục 9 cần import `List`, `Arrays` và các kiểu thích hợp.

### Cách 4 — Dùng overload có tham số thực sự khác nhau

Nếu hai trường hợp thực sự đòi hỏi dữ liệu đầu vào khác nhau, có thể dùng kiểu tham số phân biệt được sau erasure:

```java
static void parse(List<String> lines, java.nio.charset.Charset charset) { }
static void parse(List<Integer> codes, int radix) { }
```

Erasure lần lượt là `parse(List, Charset)` và `parse(List, int)`, nên hợp lệ. Chỉ dùng cách này khi tham số bổ sung mang **ý nghĩa nghiệp vụ**, không thêm “tham số giả” để né compiler.

## 10. `Class<T>` không tự giải quyết việc overload trùng kiểu

Đôi khi ta muốn viết:

```java
// Không hợp lệ nếu cùng khai báo trong một lớp:
static void load(Class<String> type) { }
static void load(Class<Integer> type) { }
```

Cả hai tham số đều có erasure `Class`. Việc truyền `String.class` hay `Integer.class` khi gọi **không biến hai kiểu `Class<String>` và `Class<Integer>` thành hai chữ ký overload khác nhau**.

Nếu cần biểu diễn kiểu dữ liệu bằng đối số tại runtime, hãy thiết kế **một** phương thức generic:

```java
import java.util.List;

static <T> void validateElements(List<?> elements, Class<T> type) {
    for (Object element : elements) {
        if (!type.isInstance(element)) {
            throw new IllegalArgumentException(
                    "Phần tử không thuộc kiểu " + type.getName());
        }
    }
}

validateElements(List.of("An", "Bình"), String.class);
validateElements(List.of(10, 20), Integer.class);
```

`Class<T>` ở đây là **type token** chứa thông tin kiểu cụ thể của phần tử cần kiểm tra. Nó giúp kiểm tra từng phần tử bằng `isInstance`; không làm Java lưu lại đối số kiểu `T` trong chính đối tượng `List<?>`. Dù dùng token, **chỉ có một phương thức `validateElements(List<?>, Class<T>)`** nên không xảy ra name clash.

## 11. Vì sao overload resolution không “xét nội dung list”?

Hãy tưởng tượng một phương thức nhận `List<String>` và một phương thức khác nhận `List<Integer>`. Không thể quyết định hành vi ổn định dựa vào phần tử thực tế vì:

- Danh sách có thể **rỗng**, hoàn toàn không có phần tử để kiểm tra.
- Một collection generic được kiểm tra bằng **kiểu tĩnh của biến và biểu thức gọi**; đối số kiểu không được giữ như một thuộc tính runtime riêng của từng `ArrayList`.
- Lựa chọn overload trong Java về cơ bản được xác định **khi biên dịch**, không phải lúc chạy dựa trên kiểu phần tử trong collection.

```java
List<String> names = new ArrayList<>();
List<Integer> ids = new ArrayList<>();

System.out.println(names.getClass() == ids.getClass()); // true
```

Với `ArrayList` thông thường, hai biến đều tham chiếu đối tượng có lớp runtime là `ArrayList`, dù được kiểm tra bằng hai kiểu tham số hóa khác nhau ở mã nguồn. Điều này cho thấy vì sao Java cần phân biệt **generic compile time** với cơ chế gọi phương thức ở runtime.

Tuy vậy, **đừng suy diễn rằng mọi thông tin về generic đều biến mất khỏi file .class**. Một số khai báo generic còn có metadata `Signature` để Reflection đọc bằng `getGenericParameterTypes()`. Metadata mô tả *khai báo* này không biến một đối tượng `List<String>` thành một lớp runtime khác với `List<Integer>`, cũng không làm hai overload trùng erasure trở nên hợp lệ.

## 12. Phân biệt “trùng sau erasure” và “chỉ khác kiểu trả về”

Hai loại lỗi này dễ bị gọi chung là “trùng chữ ký” nhưng nguyên nhân khác nhau.

**Trường hợp A — Generic khiến tham số trùng sau erasure:**

```java
void save(List<String> data) { }
void save(List<Integer> data) { }
// Sai vì cả hai có erasure save(List).
```

**Trường hợp B — Chỉ khác kiểu trả về:**

```java
List<String> find() { return List.of(); }
List<Integer> find() { return List.of(); }
// Sai vì cùng tên và cùng danh sách tham số rỗng.
// Đổi riêng kiểu trả về không tạo overload trong Java.
```

Trường hợp B đã vi phạm quy tắc overload cơ bản, không cần dựa vào xóa kiểu để giải thích. Nếu thấy lỗi trong IDE, hãy kiểm tra có phải do **tham số sau erasure giống nhau** hay chỉ do **chữ ký mã nguồn đã trùng**.

### Ghi chú về JVM descriptor

Ở mức bytecode, *method descriptor* của JVM có chứa cả kiểu trả về. Nhưng điều đó **không thay đổi quy tắc overload của mã nguồn Java**. Compiler có thể phát sinh bridge method với descriptor cần thiết để bảo toàn đa hình, trong khi lập trình viên vẫn không được tự overload bằng cách chỉ đổi kiểu trả về hoặc khai báo hai phương thức bị name clash.

## 13. Checklist để chẩn đoán lỗi name clash

Khi IDE hoặc compiler báo *same erasure*, hãy thực hiện lần lượt:

1. **Kiểm tra tên phương thức** có trùng với overload khác trong cùng lớp hoặc phương thức kế thừa không.
2. **Viết lại kiểu tham số sau erasure**: `List<X>` thành `List`; `Map<K,V>` thành `Map`; `T` thành bound đầu tiên hoặc `Object`.
3. **Bỏ qua đối số generic trong so sánh erasure**, bao gồm `String`, `Integer`, `? extends T` và `? super T` nằm trong `List<...>`.
4. **So sánh toàn bộ danh sách tham số** sau erasure, gồm thứ tự và số lượng tham số. Hai chữ ký giống nhau là dấu hiệu name clash.
5. **Nếu có kế thừa**, xác định phương thức lớp con có **override hợp lệ** hay chỉ trùng erasure với phương thức cha.
6. **Chọn cách sửa theo chức năng**: đặt tên khác nhau, viết một generic method, dùng `List<?>` nếu chỉ đọc độc lập kiểu, hoặc dùng thêm tham số thực sự cần thiết.
7. **Đọc lại thông báo biên dịch** sau khi sửa; không dùng cast/raw type để che vấn đề ở khai báo phương thức.

### Bảng chẩn đoán nhanh

| Cặp khai báo | Dạng erasure của tham số | Kết luận |
| --- | --- | --- |
| `run(List<String>)` và `run(List<Integer>)` | `run(List)` / `run(List)` | Xung đột |
| `run(List<?>)` và `run(List<? extends Number>)` | `run(List)` / `run(List)` | Xung đột |
| `<T> run(T)` và `run(Object)` | `run(Object)` / `run(Object)` | Xung đột |
| `<T extends Number> run(T)` và `run(Number)` | `run(Number)` / `run(Number)` | Xung đột |
| `run(List<String>)` và `run(Set<Integer>)` | `run(List)` / `run(Set)` | Hợp lệ xét riêng vấn đề erasure |
| `run(List<String>, int)` và `run(List<Integer>, long)` | `run(List, int)` / `run(List, long)` | Hợp lệ xét riêng vấn đề erasure |
| `<T extends Number> run(T)` và `run(CharSequence)` | `run(Number)` / `run(CharSequence)` | Hợp lệ xét riêng vấn đề erasure; một số lời gọi như `run(null)` có thể nhập nhằng |

## 14. Ví dụ hoàn chỉnh: một API xử lý nhiều kiểu dữ liệu

Thay vì định nghĩa hai overload `report(List<String>)` và `report(List<Integer>)` bị trùng erasure, chương trình dưới đây dùng một phương thức generic và truyền hàm định dạng.

```java
import java.util.Arrays;
import java.util.List;
import java.util.function.Function;

public class ErasureSafeApiDemo {
    static <T> void report(
            List<T> values,
            Function<? super T, String> formatter) {
        for (T value : values) {
            System.out.println(formatter.apply(value));
        }
    }

    static void reportNames(List<String> names) {
        report(names, name -> "Tên: " + name);
    }

    static void reportIds(List<Integer> ids) {
        report(ids, id -> "Mã: " + id);
    }

    public static void main(String[] args) {
        reportNames(Arrays.asList("An", "Bình"));
        reportIds(Arrays.asList(10, 20));

        // Cùng một generic method vẫn nhận được loại dữ liệu khác:
        report(Arrays.asList(1.5, 2.5), value -> "Giá: " + value);
    }
}
```

Đầu ra:

```text
Tên: An
Tên: Bình
Mã: 10
Mã: 20
Giá: 1.5
Giá: 2.5
```

Lưu tệp `ErasureSafeApiDemo.java`, biên dịch và chạy bằng Java 8 hoặc phiên bản mới hơn:

```bash
javac ErasureSafeApiDemo.java
java ErasureSafeApiDemo
```

**Vì sao cách này không trùng erasure?**

- Chỉ có **một** phương thức `report(List<T>, Function<? super T, String>)`; erasure các tham số của nó là `(List, Function)`.
- Hai phương thức có tên riêng `reportNames` và `reportIds` nên không đụng chữ ký.
- `Function` giúp giữ an toàn kiểu cho hàm định dạng; trình biên dịch suy luận `T` khi gọi `report`.
- Việc sử dụng `Arrays.asList` và `Function` đều hợp lệ trong Java hiện đại; không cần raw type hay ép kiểu unchecked.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao hai phương thức `load(List<String>)` và `load(List<Long>)` không thể cùng tồn tại?

**Đáp án:** Cả hai tham số đều có erasure `List`, nên các khai báo đụng chữ ký sau xóa kiểu.

**Câu 2.** Vì sao `static <T extends Number> void show(T)` xung đột với `static void show(Number)` nhưng không xung đột với `static void show(String)`?

**Đáp án:** Erasure của `T` là `Number`. Vì vậy cặp đầu có cùng erasure `show(Number)`, còn `show(String)` có kiểu tham số khác.

**Câu 3.** Thay `List<String>` bằng `List<? extends CharSequence>` có làm biến mất lỗi trùng với `List<Integer>` không?

**Đáp án:** Không. Cả hai kiểu tham số hóa vẫn xóa thành `List`. Hơn nữa, bản thân việc `Integer` không thỏa `CharSequence` không tạo hai overload tách biệt.

**Câu 4.** Vì sao `TextHolder.set(String)` override được `Holder<String>.set(T)` dù erasure của phương thức cha là `set(Object)`?

**Đáp án:** Quan hệ override được xác định theo quy tắc Java cho generic ở compile time; compiler phát sinh bridge method cần thiết để bảo toàn đa hình sau erasure.

**Câu 5.** Nếu hai nhiệm vụ xử lý `List<String>` và `List<Integer>` gần giống nhau, nên sửa API thế nào?

**Đáp án:** Ưu tiên một phương thức generic `<T>` dùng chung hoặc truyền hàm xử lý qua `Function` / `Consumer`. Nếu hai nghiệp vụ khác nhau, đặt tên phương thức khác nhau để mô tả chính xác công việc.

## 16. Ghi nhớ

1. **Type erasure** làm `List<String>`, `List<Integer>`, `List<?>` và `List<? extends Number>` đều trở thành `List` trong kiểu tham số sau erasure.
2. `T` không giới hạn xóa thành `Object`; `T extends Number` xóa thành `Number`; nhiều bound dùng **bound đầu tiên**.
3. Hai overload có cùng tên và cùng danh sách kiểu tham số sau erasure thường **không thể cùng được khai báo**; compiler phát hiện *name clash* trước khi chương trình chạy.
4. **Đổi kiểu trả về không phải là overload**; đó là quy tắc độc lập với generics.
5. **Override hợp lệ** của phương thức generic có thể cần bridge method do compiler sinh; tự khai báo một overload trùng erasure với phương thức kế thừa lại có thể gây lỗi.
6. Để sửa, ưu tiên **tên phương thức rõ nghĩa**, **một generic method dùng chung**, hoặc **tham số chức năng** như `Function`, `Consumer`. Tránh raw type và cast unchecked để che xung đột khai báo.

### Tài liệu tham khảo

- [Java Language Specification — Type Erasure, mục 4.6](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6)
- [Java Language Specification — Method Signature, mục 8.4.2](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.2)
- [Java Language Specification — Requirements in Overriding and Hiding, mục 8.4.8.3](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.8.3)
- [Oracle Java Tutorials — Effects of Type Erasure and Bridge Methods](https://docs.oracle.com/javase/tutorial/java/generics/bridgeMethods.html)
- [Oracle Java Tutorials — Restrictions on Generics](https://docs.oracle.com/javase/tutorial/java/generics/restrictions.html)

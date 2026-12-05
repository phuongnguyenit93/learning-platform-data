# Cơ chế xóa kiểu và dạng kiểu sau biên dịch

> **Chương:** Xóa kiểu  
> **Phạm vi:** Type erasure là cơ chế cốt lõi của Java Generics từ Java 5 và vẫn được Java hiện đại sử dụng. Bài học tập trung vào cách trình biên dịch xử lý tham số kiểu, hình dạng kiểu trong mã đã biên dịch, các phép ép kiểu và bridge method, cùng những giới hạn có tác động trực tiếp đến thiết kế ứng dụng.

## 1. Vì sao cần hiểu type erasure?

Xét một lớp lưu một giá trị có kiểu:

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

Box<String> text = new Box<String>("Java");
Box<Integer> count = new Box<Integer>(5);

String name = text.get();
Integer number = count.get();
```

Tại thời điểm **biên dịch**, Java sử dụng `T`, `Box<String>` và `Box<Integer>` để kiểm tra kiểu. Nhờ đó, việc gán kết quả `text.get()` cho một biến `String` là hợp lệ; gán nó cho một biến `Integer` sẽ bị từ chối.

Tại thời điểm **chạy**, JVM không cần có hai lớp riêng biệt `Box<String>` và `Box<Integer>`. Thông thường, cả hai là đối tượng của cùng một lớp runtime `Box`.

Cơ chế giúp kết hợp hai điều này gọi là **type erasure** (*xóa kiểu*): trình biên dịch ánh xạ các tham số kiểu và những kiểu có chứa tham số kiểu sang dạng phù hợp để chạy trên JVM, chèn các phép chuyển kiểu khi cần và có thể sinh **bridge method** để bảo toàn đa hình.

Điểm mấu chốt:

- **Generics thực sự được trình biên dịch kiểm tra.** Xóa kiểu không có nghĩa generics chỉ là cách viết trang trí.
- **Thông tin đối số kiểu của một đối tượng thông thường không được lưu thành một lớp runtime riêng.** Không thể chỉ nhìn vào `getClass()` mà biết một `ArrayList` được tạo với `String` hay `Integer`.
- **Một phần metadata generic của khai báo vẫn có thể tồn tại trong class file.** Reflection có API đọc metadata đó; vì vậy không nên hiểu “xóa kiểu” là mọi dấu vết generic hoàn toàn biến mất.

## 2. Ba giai đoạn cần phân biệt

```text
Mã nguồn:
Box<String> words = new Box<String>("Java");
String result = words.get();
                       |
                       v
Trình biên dịch:
- Kiểm tra Box<String> và kiểu trả về String
- Xóa T không giới hạn thành Object
- Chèn kiểm tra ép kiểu khi cần
- Ghi metadata chữ ký generic của khai báo (nếu có)
                       |
                       v
Dạng chạy (minh họa tương đương về ý nghĩa):
Box words = new Box("Java");
String result = (String) words.get();
                       |
                       v
JVM:
- Làm việc với lớp Box và phương thức trả Object
- Thực hiện phép cast String tại vị trí sử dụng
```

Sơ đồ là **mô hình khái niệm**, không phải bản giải biên dịch bytecode chính xác. Trong bytecode, các phép chuyển kiểu có chỉ thị riêng như `checkcast`; generic signature có thể được biểu diễn bằng thuộc tính `Signature` của class file.

Việc kiểm tra kiểu ở compile time và kiểm tra ép kiểu ở runtime có vai trò khác nhau. Nếu mã chỉ dùng các tham chiếu generic đúng kiểu, trình biên dịch bảo đảm nhiều phép gán an toàn mà người viết không cần viết cast. Tuy nhiên, trong những tình huống có raw type hoặc phép ép kiểu unchecked, lỗi `ClassCastException` vẫn có thể xuất hiện khi giá trị được lấy ra.

## 3. Các quy tắc xóa kiểu nền tảng

### 3.1. Tham số kiểu không giới hạn: thành `Object`

Với `T` không có bound:

```java
class Box<T> {
    T value;

    T get() {
        return value;
    }

    void set(T value) {
        this.value = value;
    }
}
```

Dạng sau erasure có thể hình dung như:

```java
// Minh họa, không phải mã nguồn do Java tự ghi ra.
class Box {
    Object value;

    Object get() {
        return value;
    }

    void set(Object value) {
        this.value = value;
    }
}
```

Trong bytecode của lớp `Box`, kiểu của trường `value` và các kiểu tương ứng trong descriptor của phương thức là `Object`. Thông tin generic của khai báo `Box<T>` và phương thức có thể được giữ trong metadata, nhưng descriptor dùng để liên kết phương thức ở JVM vẫn dựa trên dạng đã xóa.

### 3.2. Tham số kiểu có bound: thành bound bên trái nhất

Nếu `T` có giới hạn trên, erasure của `T` là erasure của **bound đầu tiên**:

```java
class NumericBox<T extends Number> {
    private final T value;

    NumericBox(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }

    double doubleValue() {
        return value.doubleValue();
    }
}
```

Dạng tương đương sau xóa kiểu:

```java
// Minh họa:
class NumericBox {
    private final Number value;

    NumericBox(Number value) {
        this.value = value;
    }

    Number get() {
        return value;
    }

    double doubleValue() {
        return value.doubleValue();
    }
}
```

Việc dùng `Number` làm kiểu đại diện cho `T` vẫn cho phép gọi `doubleValue()` trên giá trị đó.

Khi có nhiều bound:

```java
interface Identifiable {
    String id();
}

class Indexed<T extends Number & Identifiable> {
    T current;
}
```

`T` xóa thành `Number` vì `Number` đứng đầu danh sách bound. Các bound bổ sung vẫn có ý nghĩa đối với kiểm tra kiểu của trình biên dịch, nhưng không khiến `T` biến thành một kiểu runtime kết hợp “`Number & Identifiable`”. Compiler có thể chèn chuyển kiểu khi truy cập những thành phần chỉ có ở bound khác.

Nếu bound đầu tiên là interface, erasure sẽ là interface ấy. Ví dụ `<T extends Comparable<T>>` có erasure là `Comparable`.

### 3.3. Kiểu tham số hóa: thành kiểu gốc tương ứng

Đối số kiểu được bỏ khỏi kiểu tham số hóa trong dạng xóa:

| Kiểu trong mã nguồn | Dạng kiểu sau erasure |
|---|---|
| `List<String>` | `List` |
| `List<Integer>` | `List` |
| `Map<String, Integer>` | `Map` |
| `List<? extends Number>` | `List` |
| `List<?>` | `List` |
| `Box<String>` | `Box` |
| `T` (không bound) | `Object` |
| `T extends Number` | `Number` |
| `T extends Comparable<T>` | `Comparable` |

Ở bảng này, `List`/`Map`/`Box` mô tả **erasure của kiểu**. Nó không phải lời khuyên khai báo biến bằng raw type trong mã Java hiện đại. Trong mã nguồn ứng dụng, vẫn nên viết `List<String>`, `Map<String, Integer>` và các đối số kiểu thích hợp để compiler kiểm tra.

Một ví dụ phương thức:

```java
static <T> void print(List<T> values) {
    for (T value : values) {
        System.out.println(value);
    }
}
```

Dạng tương đương sau erasure của chữ ký và những chỗ dùng `T`:

```java
// Minh họa:
static void print(List values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

Dấu `<T>` không tạo ra một phương thức runtime mới cho mỗi kiểu được truyền. Trình biên dịch có thể dùng cùng một dạng phương thức runtime cho nhiều lời gọi có đối số kiểu khác nhau.

## 4. Compiler chèn phép cast ở nơi dùng kết quả

Xét lời gọi:

```java
Box<String> box = new Box<String>("hello");
String message = box.get();
```

Trong mã nguồn, `box.get()` có kiểu `String`, nên không cần tự viết cast. Nhưng `get()` của `Box<T>` không bound có dạng trả về `Object` sau erasure. Vì vậy, trình biên dịch phát sinh một phép cast cần thiết ở phía nhận kết quả, có thể hiểu tương đương:

```java
// Minh họa ý tưởng tại vị trí sử dụng:
Box box = new Box("hello");
String message = (String) box.get();
```

Điều này giải thích vì sao **unchecked operation** là rủi ro:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
names.add("Lan");

// Cố ý dùng raw type để mô tả lỗi: không dùng cách này trong ứng dụng.
List unsafe = names;
unsafe.add(Integer.valueOf(9)); // Có thể phát sinh cảnh báo unchecked.

String name = names.get(1); // Có thể ném ClassCastException.
```

`ArrayList` vẫn chứa `Integer`, nhưng mã đọc qua `List<String>` giả định kết quả là `String`. Cast do compiler chèn thất bại tại runtime. Đây là ví dụ về **heap pollution**: một biến có kiểu tham số hóa đang tham chiếu đến dữ liệu không tuân thủ kiểu phần tử đã khai báo.

Cần lưu ý: erasure **không có nghĩa JVM tự động kiểm tra từng phần tử của `List<String>`** mỗi khi gọi `add`. Ở dạng runtime, chữ ký của `List.add(E)` có tham số kiểu bị xóa; an toàn kiểu được đảm bảo chủ yếu nhờ kiểm tra ở compiler và các phép cast liên quan.

## 5. Bridge method: giữ đa hình sau khi xóa kiểu

Type erasure có thể khiến chữ ký phương thức của lớp cha và lớp con không còn khớp trực tiếp ở mức bytecode. Compiler có thể sinh **bridge method** để lời gọi đa hình vẫn hoạt động đúng.

Xét hai lớp:

```java
class Processor<T> {
    public T process(T input) {
        return input;
    }
}

class UppercaseProcessor extends Processor<String> {
    @Override
    public String process(String input) {
        return input.toUpperCase();
    }
}
```

Trong mã nguồn, `UppercaseProcessor.process(String)` override `Processor<String>.process(String)`.

Nhưng sau erasure:

- `Processor<T>.process(T)` có dạng method descriptor nhận `Object`, trả `Object`.
- `UppercaseProcessor.process(String)` có dạng nhận `String`, trả `String`.

Nếu chỉ có hai descriptor này, cơ chế dispatch thông thường sẽ không tìm thấy đúng override theo chữ ký đã xóa của lớp cha. Compiler giải quyết bằng một phương thức bridge tổng hợp, có ý nghĩa tương đương:

```java
// Minh họa phương thức do compiler sinh trong UppercaseProcessor:
public Object process(Object input) {
    return process((String) input);
}
```

Phương thức bridge chuyển lời gọi qua chữ ký đã xóa tới implementation nhận `String`. Nó còn có thể giúp đảm bảo hành vi override đúng khi bytecode chạy qua các kiểu tham chiếu khác nhau.

```java
Processor<String> p = new UppercaseProcessor();
String result = p.process("java");

System.out.println(result); // JAVA
```

Không cần viết bridge method thủ công. Khi cần phân tích code reflection, có thể nhận diện phương thức này bằng `Method.isBridge()`; bridge method do compiler sinh thường cũng được đánh dấu `synthetic`.

**Đừng hiểu bridge method là mỗi `T` tạo ra một lớp hay một method overload.** Nó được sinh ở những trường hợp cần giữ tính tương thích của override sau erasure, không phải cho mọi phương thức generic.

## 6. Ví dụ tự chạy: erasure, reflection và bridge method

Tạo tệp `TypeErasureDemo.java` với nội dung sau. Mã dùng các API/cú pháp có từ Java 5 và tiếp tục hoạt động trên JDK hiện đại.

```java
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;

public final class TypeErasureDemo {

    private static final class Box<T> {
        private final T value;

        private Box(T value) {
            this.value = value;
        }

        T get() {
            return value;
        }
    }

    private static final class NumericBox<T extends Number> {
        private final T value;

        private NumericBox(T value) {
            this.value = value;
        }

        T get() {
            return value;
        }
    }

    private static class Processor<T> {
        public T process(T value) {
            return value;
        }
    }

    private static final class UppercaseProcessor extends Processor<String> {
        @Override
        public String process(String value) {
            return value.toUpperCase();
        }
    }

    private static final class Data {
        List<String> names;
    }

    public static void main(String[] args) throws NoSuchFieldException {
        Box<String> text = new Box<String>("Java");
        Box<Integer> number = new Box<Integer>(42);
        System.out.println("text = " + text.get());
        System.out.println("number = " + number.get());
        System.out.println(
                "same Box runtime class = "
                        + (text.getClass() == number.getClass()));

        NumericBox<Integer> numeric = new NumericBox<Integer>(7);
        System.out.println("bounded value = " + numeric.get());

        List<String> a = new ArrayList<String>();
        List<Integer> b = new ArrayList<Integer>();
        System.out.println(
                "same ArrayList runtime class = "
                        + (a.getClass() == b.getClass()));

        Field field = Data.class.getDeclaredField("names");
        System.out.println("raw field type = " + field.getType());
        System.out.println("generic field type = " + field.getGenericType());

        Processor<String> processor = new UppercaseProcessor();
        System.out.println("processed = " + processor.process("java"));

        boolean bridgeFound = false;
        for (Method method : UppercaseProcessor.class.getDeclaredMethods()) {
            if (method.isBridge()) {
                bridgeFound = true;
                System.out.println("bridge name = " + method.getName());
            }
        }
        System.out.println("bridge found = " + bridgeFound);
    }
}
```

Kết quả dự kiến:

```text
text = Java
number = 42
same Box runtime class = true
bounded value = 7
same ArrayList runtime class = true
raw field type = interface java.util.List
generic field type = java.util.List<java.lang.String>
processed = JAVA
bridge name = process
bridge found = true
```

Đọc kết quả:

1. `Box<String>` và `Box<Integer>` dùng cùng lớp runtime `Box`, cũng như hai `ArrayList` có đối số kiểu khác nhau.
2. `NumericBox<Integer>` là cách dùng `T extends Number`: tại dạng đã xóa, phần tử và chữ ký tương ứng dùng `Number` làm bound đại diện.
3. `field.getType()` trả kiểu thông thường của khai báo trường, ở đây là `List.class`; `field.getGenericType()` có thể trả thông tin `List<String>` từ metadata của **khai báo trường**.
4. `Processor<String>` gọi đúng logic ở `UppercaseProcessor`. Compiler sinh bridge method vì override cần giữ đa hình sau erasure.
5. `getDeclaredMethods()` chỉ đọc những phương thức được khai báo trên lớp `UppercaseProcessor`; `isBridge()` giúp nhận diện phương thức bridge. Không nên dựa vào thứ tự các phương thức reflection trả về.

Nếu chạy trong môi trường Java có cơ chế sửa đổi/instrumentation bytecode, nội dung reflection có thể khác. Trong một bản biên dịch Java thông thường, lớp con của ví dụ trên có bridge method.

## 7. Type erasure và chữ ký phương thức: vì sao một số overload bị cấm?

Java không cho phép hai phương thức có cùng **erasure của chữ ký** được overload chỉ bằng cách thay đổi đối số kiểu generic.

Đoạn sau **không biên dịch**:

```java
class Reporter {
    void report(List<String> names) {
        System.out.println("strings");
    }

    // Lỗi name clash: cùng erasure với report(List<String>).
    void report(List<Integer> scores) {
        System.out.println("integers");
    }
}
```

Cả hai tham số `List<String>` và `List<Integer>` đều xóa thành `List`, nên hai khai báo sẽ va chạm ở cấp chữ ký sau erasure. Kiểu trả về khác cũng không phải giải pháp cho một va chạm chữ ký.

Cách thiết kế phù hợp phụ thuộc mục đích:

- Nếu xử lý giống nhau với mọi kiểu phần tử, dùng một phương thức `report(List<?>)`.
- Nếu hai thao tác khác nhau về nghiệp vụ, đặt tên rõ: `reportNames(List<String>)` và `reportScores(List<Integer>)`.
- Nếu thực sự muốn overload, thay đổi những kiểu tham số được phân biệt ở runtime (không phụ thuộc riêng vào đối số generic) và chỉ làm khi API vẫn rõ ràng.

```java
static void printSize(List<?> data) {
    System.out.println(data.size());
}
```

Phương thức trên có thể nhận danh sách của nhiều kiểu mà không tạo các overload va chạm.

## 8. Những điều runtime có thể và không thể biết

### 8.1. `getClass()` không biết đối số kiểu của một thể hiện thông thường

```java
List<String> names = new ArrayList<String>();
List<Integer> ages = new ArrayList<Integer>();

System.out.println(names.getClass() == ages.getClass()); // true
```

Hai đối tượng đều là `ArrayList`. Điều này không có nghĩa mọi danh sách đều chung lớp runtime: `ArrayList<String>` và `LinkedList<Integer>` là hai lớp triển khai khác nhau.

Không có biểu thức `List<String>.class` để lấy riêng “đối tượng Class của List<String>”. `List.class` đại diện cho kiểu runtime `List`.

### 8.2. Reflection vẫn đọc được một số metadata generic của khai báo

Ví dụ:

```java
class UserRepository {
    List<String> userNames;
}
```

`getDeclaredField("userNames").getGenericType()` có thể trả về một `ParameterizedType` biểu diễn `List<String>`, do class file có thể lưu generic signature của **khai báo trường**.

Tương tự, reflection có:

- `Field.getGenericType()`: kiểu generic được khai báo cho trường.
- `Method.getGenericReturnType()`: kiểu trả về generic của phương thức.
- `Method.getGenericParameterTypes()`: các kiểu tham số generic.
- `Class.getGenericSuperclass()` và `Class.getGenericInterfaces()`: thông tin generic được khai báo trong quan hệ kế thừa/triển khai.

Những API này có thể tái tạo thông tin **khai báo đã được lưu lại**, nhưng không tự phát hiện kiểu phần tử của một `ArrayList` bất kỳ chỉ dựa vào nội dung hiện có. Có thể một lớp con khai báo cố định một kiểu, như `class StringList extends ArrayList<String>`, và reflection đọc được kiểu `String` trên khai báo lớp con; trường hợp đó vẫn là metadata của **quan hệ kế thừa đã viết trong mã**, không phải cách JVM chuyên biệt hóa từng đối tượng generic.

### 8.3. Những kiểu kiểm tra được bằng `instanceof`

Sau erasure, `List<String>` không có kiểm tra runtime đủ chính xác để phân biệt mọi phần tử là `String`. Vì vậy:

```java
Object candidate = new ArrayList<String>();

// if (candidate instanceof List<String>) { } // Không biên dịch

if (candidate instanceof List<?>) {
    List<?> list = (List<?>) candidate;
    System.out.println(list.size());
}
```

`List<?>` được phép trong kiểm tra `instanceof` vì đây là kiểu **reifiable** (một dạng generic mà các đối số đều là wildcard không giới hạn). Kiểm tra chỉ xác nhận đối tượng là `List`, **không** chứng minh danh sách chứa kiểu phần tử cụ thể.

### 8.4. Type token chỉ cung cấp một phần thông tin

Một cách thiết kế hữu ích là truyền `Class<T>` vào API cần biết kiểu runtime:

```java
final class TypedBox<T> {
    private final Class<T> type;

    TypedBox(Class<T> type) {
        this.type = type;
    }

    T parse(Object input) {
        return type.cast(input);
    }
}

TypedBox<String> box = new TypedBox<String>(String.class);
String text = box.parse("hello");
```

`Class<T>.cast` thực hiện kiểm tra runtime theo đối tượng `Class` đã truyền. Đây là cách hợp lệ để biết một **lớp cụ thể** như `String.class`. Nó không mang đầy đủ cấu trúc tham số hóa như `List<String>`: không tồn tại `List<String>.class`.

## 9. Các hạn chế liên quan trực tiếp đến type erasure

Một số biểu thức không thể dùng vì Java không có thông tin kiểu đủ cụ thể ở runtime hoặc phải bảo toàn an toàn kiểu:

| Biểu thức | Hợp lệ? | Giải thích |
|---|---:|---|
| `new T()` | Không | `T` không cho biết constructor cụ thể cần gọi |
| `T.class` | Không | Type variable không có class literal riêng |
| `new T[10]` | Không | Không thể tạo array với component type là type variable |
| `new List<String>[10]` | Không | Không được tạo array của kiểu tham số hóa không reifiable |
| `value instanceof T` | Không | `T` không là kiểu có thể kiểm tra chính xác ở runtime |
| `value instanceof List<String>` | Không | `List<String>` không reifiable |
| `value instanceof List<?>` | Có | Chỉ kiểm tra dạng List tại runtime |
| `new ArrayList<String>()` | Có | Khởi tạo lớp generic với type argument ở compile time |
| `Class<String> c = String.class` | Có | Token cho một lớp runtime cụ thể |

Một phương pháp tránh tạo `new T()` là nhận một factory hoặc đối tượng xây dựng từ bên gọi. Với Java hiện đại, `Supplier<T>` là giao diện phù hợp khi cần một hàm tạo giá trị không đối số; `Supplier` xuất hiện từ Java 8, trong khi nguyên tắc “không gọi `new T()`” đã áp dụng từ Java 5.

Ví dụ:

```java
import java.util.function.Supplier;

static <T> T create(Supplier<? extends T> factory) {
    return factory.get();
}
```

Nếu cần hỗ trợ các ràng buộc xây dựng phức tạp hơn, thiết kế factory nhận tham số rõ ràng sẽ dễ kiểm thử và an toàn kiểu hơn việc ép kiểu từ `Object`.

Với generic array, nhiều API có thể dùng `List<T>` thay cho mảng `T[]` khi không có yêu cầu kỹ thuật phải dùng mảng. Nếu phải tạo mảng theo kiểu runtime, cần một cách tiếp cận có kiểm soát như truyền `Class<T>` và sử dụng API reflection phù hợp, đồng thời hiểu giới hạn của thông tin generic lồng nhau.

## 10. Vì sao không nên viết raw type hoặc cast unchecked để né erasure?

Raw type như `List` vẫn tồn tại để tương thích nguồn mã, nhưng sử dụng nó trong mã ứng dụng mới làm suy yếu kiểm tra generic:

```java
List<String> safe = new ArrayList<String>();

// Ví dụ dưới đây cố ý không an toàn:
List raw = safe;
raw.add(Integer.valueOf(100)); // Có thể sinh cảnh báo unchecked.
```

Khi đọc, compiler tin rằng `safe.get(0)` có kiểu `String` và có thể chèn cast. Lỗi xuất hiện muộn hơn lúc chạy, ở vị trí xa dòng đã gây ô nhiễm kiểu.

**Giải pháp hiện đại:**

- Khai báo chính xác các tham số kiểu, chẳng hạn `List<String>` và `Map<String, Integer>`.
- Dùng `List<?>` khi chỉ cần đọc danh sách có kiểu phần tử bất kỳ.
- Dùng `<? extends T>` hoặc `<? super T>` khi API cần quan hệ đọc/ghi phù hợp.
- Dùng phương thức generic `<T>` khi cần liên kết kiểu giữa tham số và kết quả.
- Cô lập tương tác bắt buộc với API không định kiểu, kiểm tra giá trị tại ranh giới và tránh lan truyền cảnh báo unchecked vào toàn bộ hệ thống.

Type erasure là quy tắc biên dịch ổn định; một lời giải tốt thường tận dụng generics để tăng an toàn kiểu **trước** khi chạy, thay vì cố “khôi phục” mọi đối số kiểu từ đối tượng runtime.

## 11. Ba tình huống thực tế cần áp dụng

### 11.1. Thiết kế tiện ích xử lý collection

Một phương thức chỉ in hoặc đếm các phần tử không cần biết đối số kiểu chính xác:

```java
static int nonNullCount(List<?> values) {
    int count = 0;
    for (Object value : values) {
        if (value != null) {
            count++;
        }
    }
    return count;
}
```

`List<?>` vẫn được compiler kiểm tra an toàn kiểu. Việc runtime xóa đối số kiểu không làm wildcard thành raw type.

### 11.2. Giữ kiểu trả về của API

Nếu giá trị trả về phải mang đúng kiểu phần tử danh sách, dùng tham số kiểu có tên:

```java
static <T> T first(List<T> values) {
    if (values.isEmpty()) {
        throw new IllegalArgumentException("Danh sách rỗng");
    }
    return values.get(0);
}

String name = first(java.util.Arrays.asList("Lan", "Minh"));
```

Dù phương thức sẽ có erasure dựa trên `Object` và `List`, compiler vẫn biết rằng kết quả của `first(List<String>)` là `String` ở mã nguồn.

### 11.3. Viết framework đọc metadata generic

Khi cần kiểm tra kiểu trường của một lớp cấu hình, reflection có thể dùng `Field.getGenericType()` để đọc metadata khai báo và phân tích `ParameterizedType` nếu thích hợp. Tuy nhiên, nếu ứng dụng cần biết loại dữ liệu của từng giá trị runtime, thiết kế nên truyền type token hoặc metadata tường minh từ biên giới API. Không nên dựa vào `getClass()` của một instance generic để tự đoán đối số kiểu.

## 12. Câu hỏi kiểm tra và bài tập

### Bài 1: Dự đoán erasure

Cho:

```java
interface Keyed {
    String key();
}

class Cache<K, V extends Number> {
    K key;
    V value;

    V getValue() {
        return value;
    }
}

class Data<T extends Keyed & java.io.Serializable> {
    T entry;
}
```

Hãy dự đoán kiểu runtime trong descriptor tương ứng của `Cache.key`, `Cache.value`, `Cache.getValue()` và `Data.entry`.

**Gợi ý:** `K` không có bound; `V` có bound đầu tiên là `Number`; `T` của `Data` có bound đầu tiên là `Keyed`.

### Bài 2: Giải thích lỗi overload

Vì sao hai phương thức dưới đây không thể nằm cùng một lớp?

```java
void save(List<String> values) { }
void save(List<Integer> values) { }
```

Hãy viết lại thành một API duy nhất nếu cả hai thao tác chỉ cần đếm phần tử.

### Bài 3: Khi nào bridge method xuất hiện?

Cho:

```java
class Mapper<T> {
    T map(T value) {
        return value;
    }
}

class StringMapper extends Mapper<String> {
    @Override
    String map(String value) {
        return value.trim();
    }
}
```

Hãy xác định descriptor tương đương của `Mapper.map` sau erasure, rồi giải thích vì sao compiler cần bridge method trong `StringMapper` để bảo toàn override.

### Bài 4: Metadata nào đọc được?

Viết một lớp có trường `Map<String, Integer> totals`. Dùng reflection lấy `getType()` và `getGenericType()` cho trường này, rồi giải thích vì sao kết quả không chứng minh rằng *mọi instance `Map` bất kỳ* đều lưu được đúng cặp khóa/giá trị đó.

### Đáp án tham khảo ngắn

- **Bài 1:** `Cache.key` có dạng `Object`; `Cache.value` và `Cache.getValue()` có dạng `Number`; `Data.entry` có dạng `Keyed`.
- **Bài 2:** Cả hai phương thức cùng có erasure của tham số là `List`, gây va chạm chữ ký. Nếu chỉ cần số phần tử, dùng một phương thức nhận `List<?>`.
- **Bài 3:** `Mapper.map(T)` trở thành phương thức nhận và trả `Object`. Phương thức bridge có dạng nhận `Object`, chuyển nó thành `String` rồi gọi `StringMapper.map(String)`.
- **Bài 4:** `getType()` cho biết kiểu runtime `Map`, trong khi `getGenericType()` có thể cho biết `Map<String, Integer>` đã được khai báo trên trường; thông tin đó thuộc **khai báo trường**, không phải kết quả kiểm tra cấu trúc generic của từng object runtime.

## 13. Tóm tắt kiến thức áp dụng lâu dài

- **Erasure của type variable không bound là `Object`; có bound thì là erasure của bound đầu tiên.** Kiểu tham số hóa như `List<String>` xóa về kiểu gốc `List`.
- **Compiler kiểm tra generics ở nguồn**, sau đó sinh dạng bytecode tương thích, chèn cast khi cần và tạo bridge method cho trường hợp override cần bảo toàn đa hình.
- **Một lớp generic thường có một lớp runtime chung** cho các tham số hóa khác nhau. Không có `List<String>.class` và không dùng `instanceof List<String>` để kiểm tra từng phần tử.
- **Metadata về khai báo vẫn có thể được giữ**, đọc được bằng những phương thức reflection như `getGenericType()`. Đây không phải sự chuyên biệt hóa đối số kiểu của từng đối tượng.
- **Type erasure vẫn là nền tảng của generics trong Java hiện đại.** Thiết kế API tốt sử dụng kiểu generic đúng, wildcard và helper generic khi cần, đồng thời chỉ dùng type token/factory khi runtime thực sự cần thông tin bổ sung.

### Tài liệu tra cứu

- [Java Language Specification — Erasure of a Type (mục 4.6)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6).
- [Java Language Specification — Reifiable Types (mục 4.7)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.7).
- [Java Language Specification — Method Signature và Erasure (mục 8.4.2)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.2).
- [Java API — `Field.getGenericType()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Field.html#getGenericType()) và [`Method.isBridge()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html#isBridge()).

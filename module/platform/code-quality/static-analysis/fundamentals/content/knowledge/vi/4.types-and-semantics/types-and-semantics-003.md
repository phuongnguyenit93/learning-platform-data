# Phân giải overload, generic và lời gọi đa hình

## 1. Vì sao bộ phân tích tĩnh phải biết phương thức nào được gọi?

Trong Java, một tên phương thức có thể xuất hiện ở nhiều khai báo khác nhau. **Overloading (nạp chồng)** cho phép nhiều phương thức cùng tên nhưng khác danh sách tham số; **generics (kiểu tổng quát)** bổ sung tham số kiểu và các ràng buộc; **polymorphism (đa hình)** cho phép đối tượng thuộc lớp con thực thi một cách cài đặt khác với lớp cha. Vì vậy, khi đọc biểu thức `service.process(value)`, công cụ phân tích tĩnh không thể chỉ tìm chữ `process` rồi coi mọi phương thức cùng tên là một.

Bài học này thuộc chương **Kiểu và ngữ nghĩa** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Để phát hiện truy cập `null`, taint flow, việc dùng sai API hoặc vấn đề bảo mật, bộ phân tích Java phải xác định hoặc xấp xỉ **tập đích gọi (call targets)**. Điều này nối việc phân giải kiểu với đồ thị lời gọi (*call graph*), luồng điều khiển, luồng dữ liệu và diễn giải trừu tượng; đồng thời giúp hiểu vì sao một số cảnh báo là **false positive**.

Ví dụ mở đầu:

```java
class Parent {
    String process(Object input) { return "Parent:Object"; }
    String process(String input) { return "Parent:String"; }
}

class Child extends Parent {
    @Override
    String process(Object input) { return "Child:Object"; }
}

Parent service = new Child();
Object data = "hello";

System.out.println(service.process(data));     // Child:Object
System.out.println(service.process("hello"));  // Parent:String
```

Tại sao cả hai lời gọi đều có đối số chứa chuỗi nhưng nhận kết quả khác nhau? Câu trả lời gồm **hai quyết định riêng**:

1. **Lúc biên dịch:** Java chọn một *khai báo overload* dựa trên kiểu được biết ở điểm gọi. `data` có kiểu khai báo `Object`, còn literal `"hello"` có kiểu `String`.
2. **Lúc chạy:** nếu phương thức đã chọn có thể được ghi đè, JVM chọn *phần cài đặt override* phù hợp với lớp thực tế của đối tượng nhận (`Child`). `Child` chỉ ghi đè `process(Object)`; `process(String)` vẫn thừa kế từ `Parent`.

Sau bài này, bạn cần phân biệt rõ **chọn overload tĩnh**, **suy luận kiểu generic** và **phân phối lời gọi động**; biết cách chúng xuất hiện trong mã nguồn, bytecode và mô hình phân tích tĩnh.

## 2. Ba cơ chế dễ bị nhầm lẫn

| Cơ chế | Câu hỏi chính | Thời điểm xác định | Ví dụ |
| --- | --- | --- | --- |
| **Overloading** | Trong các khai báo cùng tên, chữ ký nào phù hợp với đối số? | Chủ yếu tại thời điểm biên dịch, theo kiểu tĩnh và các quy tắc áp dụng | `print(int)` so với `print(String)` |
| **Generics** | Tham số kiểu `T` đại diện cho kiểu nào và bị ràng buộc ra sao? | Kiểm tra/suy luận chủ yếu ở thời điểm biên dịch; nhiều tham số kiểu bị xóa ở bytecode | `<T> T identity(T x)` |
| **Overriding / dynamic dispatch** | Sau khi biết phương thức được gọi, triển khai nào chạy cho đối tượng thực tế? | Khi thực thi lời gọi ảo; phân tích tĩnh phải xấp xỉ những lớp có thể xảy ra | `Animal.speak()` → `Dog.speak()` |

Một vài thuật ngữ cần phân biệt:

- **Chữ ký phương thức** theo ngôn ngữ Java gắn với tên, tham số kiểu (nếu có) và kiểu tham số hình thức; chỉ khác **kiểu trả về** không tạo thành overload hợp lệ.
- **Kiểu tĩnh (static/compile-time type):** kiểu mà trình biên dịch biết cho một biểu thức tại điểm gọi.
- **Kiểu khi chạy (runtime class):** lớp thực tế của đối tượng nhận lời gọi; có thể là lớp con của kiểu khai báo.
- **Override:** lớp con cung cấp triển khai tương ứng với phương thức của lớp cha hoặc interface theo quy tắc Java.
- **Static method hiding:** phương thức `static` cùng tên/chữ ký ở lớp con che phương thức của lớp cha, **không** tham gia dynamic dispatch như instance method.

Sự khác nhau giữa overload và override là trọng tâm: **overload chọn từ các phương thức có danh sách tham số khác nhau**, còn **override thay phần thực thi của phương thức tương ứng khi đối tượng thực tế thuộc lớp con**.

## 3. Phân giải overload tại thời điểm biên dịch

### 3.1. Kiểu khai báo của đối số quyết định lựa chọn

```java
class Reporter {
    static String report(Object value) { return "Object"; }
    static String report(String value) { return "String"; }
}

Object a = "abc";
String b = "abc";

System.out.println(Reporter.report(a)); // Object
System.out.println(Reporter.report(b)); // String
System.out.println(Reporter.report((Object) b)); // Object
```

Dù `a` thực sự tham chiếu đến một `String`, biểu thức `a` **có kiểu tĩnh `Object`**. Java không đợi đến lúc chạy để chọn lại overload `report(String)`. Ép kiểu tường minh `(Object) b` cũng làm thay đổi overload được chọn mà không thay đổi đối tượng thực tế.

**Từ khóa:** tập *candidate methods* là các khai báo có tên thích hợp và có thể truy cập, trong khi phương thức *applicable* là phương thức phù hợp với số lượng/kiểu đối số theo quy tắc Java. Trình biên dịch chọn phương thức *most specific* trong các phương thức áp dụng được của giai đoạn thích hợp; nếu không có phương thức duy nhất, lời gọi có thể bị báo mơ hồ (*ambiguous*).

### 3.2. Ba giai đoạn xét khả năng áp dụng

Với lời gọi phương thức thông thường, Java xét theo thứ tự khái quát sau (được mô tả trong Java Language Specification về method invocation):

1. **Strict invocation, số tham số cố định:** xét những phương thức gọi được mà **chưa cần boxing/unboxing**; cho phép các chuyển đổi phù hợp như mở rộng số nguyên thủy (`int` → `long`) hoặc mở rộng tham chiếu (`String` → `Object`).
2. **Loose invocation, số tham số cố định:** nếu giai đoạn 1 không tìm được phương thức áp dụng, xét thêm các chuyển đổi như **boxing** (`int` → `Integer`) hoặc **unboxing** (`Integer` → `int`) kết hợp với một số phép mở rộng được cho phép.
3. **Variable arity (varargs):** nếu hai giai đoạn trước không tìm được kết quả, xét cách gọi với danh sách đối số được gom vào tham số biến thiên `T...`.

Sau khi tìm được **giai đoạn đầu tiên có phương thức áp dụng**, trình biên dịch chọn phương thức cụ thể nhất trong chính giai đoạn đó. Đây là mô hình đọc cơ bản; trường hợp generic, lambda, method reference và các dạng biểu thức có kiểu phụ thuộc ngữ cảnh có thêm quy tắc suy luận chi tiết.

```java
class Conversions {
    static String choose(long x) { return "long"; }
    static String choose(Integer x) { return "Integer"; }

    static String accept(Integer x) { return "Integer"; }
    static String accept(int... values) { return "varargs"; }
}

System.out.println(Conversions.choose(5)); // long: mở rộng int → long
System.out.println(Conversions.accept(5)); // Integer: boxing trước varargs
```

Ở lời gọi `choose(5)`, phương thức `choose(long)` áp dụng ngay trong giai đoạn *strict*; `choose(Integer)` cần boxing nên không được dùng để cạnh tranh với lựa chọn của giai đoạn trước. Ở `accept(5)`, `accept(Integer)` áp dụng trong giai đoạn *loose*; `accept(int...)` chỉ được xét với cách gom varargs ở giai đoạn cuối. Nếu có một lời gọi truyền sẵn đối số kiểu `int[]`, phương thức `int...` cũng có thể được xét như tham số mảng cố định, nên không nên hiểu nhầm rằng **mọi** lời gọi tới khai báo varargs chỉ được xét ở giai đoạn 3.

### 3.3. `null`, tính cụ thể và lời gọi mơ hồ

```java
class Printer {
    static void print(Object x) { System.out.println("Object"); }
    static void print(String x) { System.out.println("String"); }
}

Printer.print(null); // String: String cụ thể hơn Object
```

`null` có thể chuyển sang kiểu tham chiếu, nhưng **không** thể truyền trực tiếp cho tham số nguyên thủy như `int`. Khi có hai overload tham số tham chiếu không có quan hệ cụ thể hơn với nhau, kết quả có thể mơ hồ:

```java
class Ambiguous {
    static void put(String x) {}
    static void put(Integer x) {}
}

// Ambiguous.put(null);          // Lỗi biên dịch: ambiguous
Ambiguous.put((String) null);   // Chọn put(String)
Ambiguous.put((Integer) null);  // Chọn put(Integer)
```

Ép kiểu ở ví dụ trên làm rõ **overload định gọi**; nó không thay đổi giá trị `null` thành đối tượng hợp lệ. Nếu trong thân phương thức có truy cập thành viên mà không kiểm tra, `NullPointerException` vẫn có thể xảy ra.

### 3.4. Kiểu trả về không phải công cụ chọn overload

```java
// Không hợp lệ: hai phương thức chỉ khác kiểu trả về.
// int lookup(String key) { return 1; }
// String lookup(String key) { return "x"; }
```

Một khai báo generic có thể sử dụng **kiểu đích (target type)** để suy luận tham số kiểu, nhưng điều đó không có nghĩa có thể khai báo hai overload chỉ khác kiểu trả về. Phân biệt *suy luận kiểu từ ngữ cảnh* với *quy tắc xác định chữ ký phương thức* là rất quan trọng khi đọc mã lỗi biên dịch.

## 4. Generic: tham số kiểu và suy luận tại điểm gọi

### 4.1. Phương thức generic là gì?

```java
class GenericMethods {
    static <T> T identity(T value) {
        return value;
    }

    static <T extends Number> double twice(T value) {
        return value.doubleValue() * 2;
    }
}

String text = GenericMethods.identity("Java"); // T được suy luận là String
Integer number = GenericMethods.identity(42);   // int được boxing thành Integer
double result = GenericMethods.twice(3);         // T phù hợp với ràng buộc Number
```

`<T>` nằm **trước kiểu trả về** đánh dấu phương thức generic. Kiểu `T` liên kết nhiều vị trí trong chữ ký: kiểu tham số và kiểu trả về. Với `<T extends Number>`, trình biên dịch chỉ cho phép kiểu thỏa ràng buộc `Number` (hoặc kiểu con hợp lệ), đồng thời cho phép sử dụng những thành viên có trong `Number` như `doubleValue()`.

Kiểu generic có thể được xác định từ **đối số**, **kiểu đích** hoặc kết hợp các ràng buộc. Ví dụ:

```java
import java.util.Collections;
import java.util.List;

List<String> names = Collections.emptyList();
List<Integer> ids = Collections.emptyList();
```

Cùng một phương thức `emptyList()` được sử dụng với các kiểu đích khác nhau. Đây là **suy luận tham số kiểu**; không có hai overload `emptyList()` khác nhau cho `String` và `Integer`.

Đối với lambda và method reference, kiểu tham số cùng kiểu trả về của biểu thức có thể phụ thuộc vào **functional interface đích**. Vì vậy công cụ phân giải overload trong Java hiện đại phải xét cả *target typing*, không thể chỉ xét tên nút AST và số lượng đối số.

### 4.2. Generic kết hợp với overload

```java
class Selection {
    static <T> String pick(T value) { return "generic"; }
    static String pick(String value) { return "String"; }
}

System.out.println(Selection.pick("abc"));          // String
System.out.println(Selection.pick((Object) "abc")); // generic
```

Ở runtime, phương thức `<T> pick(T)` không trở thành một phiên bản mã riêng cho từng kiểu `T`. Khi phân tích lời gọi đầu tiên, `pick(String)` là phương thức cụ thể hơn so với `pick(T)` có biên tổng quát `Object`; lời gọi thứ hai cung cấp đối số có kiểu tĩnh `Object`, nên chỉ phương thức tổng quát phù hợp trong trường hợp này.

**Không nên coi generic là “một overload mới cho mỗi đối số kiểu”.** Generic làm tăng thông tin kiểm tra kiểu tại compile time, nhưng cơ chế tạo và chọn phương thức vẫn dựa trên các quy tắc Java cụ thể.

### 4.3. Type erasure: tham số kiểu thường không còn là kiểu runtime

Java triển khai generics chủ yếu bằng **xóa kiểu (type erasure)**. Biên dịch thay tham số kiểu bằng *erasure* của nó (thường là `Object`, hoặc cận trên thích hợp), thêm phép cast khi cần, và đôi khi tạo **bridge method** để giữ tương thích với override.

```java
class Store<T> {
    T keep(T value) { return value; }
}

Store<String> strings = new Store<>();
String saved = strings.keep("ok");
```

Ở bytecode, dạng descriptor của `Store.keep` về cơ bản sử dụng `Object` cho tham số và kiểu trả về, tức tương đương `keep(Object): Object` về phía JVM. Trình biên dịch có thể chèn `checkcast String` ở chỗ nhận kết quả. Classfile cũng có thể chứa thuộc tính `Signature` ghi thông tin generic để công cụ và reflection đọc lại, nhưng **descriptor dùng để gọi phương thức** vẫn chịu quy tắc erasure.

Hệ quả đáng chú ý:

```java
// Không thể overload như sau trong cùng một lớp:
// void send(List<String> values) {}
// void send(List<Integer> values) {}
// Hai khai báo có cùng erasure: send(List).

List<String> strings = List.of("a");
boolean isList = strings instanceof List<?>; // Hợp lệ
// boolean check = strings instanceof List<String>; // Không hợp lệ
```

`List<String>` và `List<Integer>` là các kiểu được phân biệt khi kiểm tra source, nhưng **không phải hai lớp runtime riêng biệt**. Một cảnh báo phân tích tĩnh cần phân biệt lỗi an toàn kiểu đã được trình biên dịch ngăn chặn và những nguy cơ còn lại từ raw type, unchecked cast hoặc heap pollution.

### 4.4. Wildcard, cận kiểu và sai lầm thường gặp

```java
import java.util.List;

static double total(List<? extends Number> numbers) {
    double sum = 0;
    for (Number number : numbers) {
        sum += number.doubleValue();
    }
    return sum;
}
```

`List<? extends Number>` cho phép **đọc** phần tử dưới dạng `Number`, nhưng không cho phép tùy ý thêm một `Integer` vì danh sách thực tế có thể là `List<Double>`. Ngược lại, với `List<? super Integer>`, có thể thêm `Integer` nhưng đọc phần tử nói chung chỉ an toàn ở kiểu `Object`. Đây thường được tóm tắt bằng quy tắc **PECS: Producer Extends, Consumer Super**.

Với một bộ phân tích tĩnh, tham số kiểu là **ràng buộc ngữ nghĩa**, không phải chỉ là văn bản sau dấu `<` và `>`. Thiếu classpath hoặc khả năng phân giải bound có thể khiến mô hình loại phương thức thiếu chính xác, sinh cảnh báo sai hoặc bỏ sót lời gọi.

## 5. Override và dynamic dispatch: một bước khác sau overload

### 5.1. Phương thức instance được chọn theo đối tượng nhận

```java
interface Notifier {
    void send(String message);
}

class EmailNotifier implements Notifier {
    @Override
    public void send(String message) {
        System.out.println("Email: " + message);
    }
}

class SmsNotifier implements Notifier {
    @Override
    public void send(String message) {
        System.out.println("SMS: " + message);
    }
}

static void notifyUser(Notifier notifier) {
    notifier.send("Hello");
}
```

Trong `notifyUser`, kiểu tĩnh của `notifier` là `Notifier`; tuy nhiên đối tượng thực tế có thể là `EmailNotifier` hoặc `SmsNotifier`. Lời gọi thông qua interface có thể chạy triển khai tương ứng ở runtime. Nếu đang phân tích mà chưa biết nguồn của `notifier`, công cụ cần **xét nhiều đích gọi khả dĩ**.

Đối tượng nhận tham gia vào dispatch của lời gọi ảo. **Kiểu runtime của các đối số không làm Java tự động chọn lại overload** đã được quyết định lúc biên dịch.

### 5.2. Overload và override trong cùng một biểu thức

Xem lại ví dụ đầu bài, lần này nêu rõ hai bước:

```java
class Parent {
    String process(Object input) { return "Parent:Object"; }
    String process(String input) { return "Parent:String"; }
}

class Child extends Parent {
    @Override
    String process(Object input) { return "Child:Object"; }
}

Parent service = new Child();
Object input = "hello";

service.process(input);       // Chọn overload process(Object), dispatch đến Child.process(Object)
service.process("hello");    // Chọn overload process(String), dùng Parent.process(String)
service.process(null);       // Chọn overload process(String), dùng Parent.process(String)
```

`service.process(null)` không tự động gây lỗi biên dịch trong ví dụ này: `String` là kiểu cụ thể hơn `Object`. Nhưng nếu một lớp có cả `process(String)` lẫn `process(Integer)`, lời gọi `process(null)` có thể mơ hồ. Cần kiểm tra overload **trước** khi lý giải tác động của đa hình.

```mermaid
flowchart TD
    A["Lời gọi: service.process(input)"] --> B["Tìm khai báo overload từ kiểu tĩnh"]
    B --> C["Chọn process(Object)"]
    C --> D["Xác định lớp đối tượng nhận ở runtime"]
    D --> E{"Đối tượng Child?"}
    E -- "Có" --> F["Child.process(Object)"]
    E -- "Không" --> G["Parent.process(Object) hoặc override phù hợp"]
```

Sơ đồ này chỉ minh họa thứ tự khái niệm, không có nghĩa JVM sẽ chạy lại thuật toán overload lúc thực thi. Thông tin về phương thức được chọn đã được ghi vào mã bytecode tại vị trí gọi; runtime chỉ thực hiện cơ chế dispatch tương ứng.

### 5.3. Trường hợp không dùng dispatch ảo thông thường

| Kiểu lời gọi | Điều kiện đáng chú ý | Ý nghĩa khi phân tích |
| --- | --- | --- |
| `static` | Thuộc lớp; có thể bị *hide*, không bị override đa hình | Chọn dựa trên khai báo/kiểu ở source; không theo lớp runtime của receiver. |
| `private` | Không bị ghi đè bởi lớp con theo quy tắc override | Đích thường xác định trực tiếp theo khai báo. |
| `final` instance method | Không cho phép override ở lớp con | Đích triển khai thường xác định hơn, dù vẫn cần xét receiver có thể `null`. |
| Lời gọi `super.method()` | Chỉ định cách tìm phương thức ở lớp cha theo ngữ nghĩa Java | Bytecode thường dùng cơ chế gọi đặc biệt thay vì virtual dispatch thông thường. |
| Interface method | Có thể được triển khai ở nhiều lớp, có cả `default method` | Cần xét lớp thực tế và các quy tắc kế thừa/ưu tiên default method. |

Ví dụ về **static hiding**:

```java
class Base {
    static String name() { return "Base"; }
}
class Derived extends Base {
    static String name() { return "Derived"; }
}

Base ref = new Derived();
System.out.println(ref.name()); // Base; nên viết Base.name() cho rõ
```

Cách gọi `ref.name()` với phương thức `static` hợp lệ nhưng dễ gây hiểu lầm; `Base.name()` diễn đạt rõ hơn. Bộ phân tích có thể khuyến nghị tránh truy cập static method qua instance.

## 6. Generics và đa hình gặp nhau ở bridge method

Xem hai lớp:

```java
class Box<T> {
    public T get() { return null; }
}

class StringBox extends Box<String> {
    @Override
    public String get() { return "ready"; }
}

Box<String> box = new StringBox();
String value = box.get(); // "ready"
```

Ở source, `StringBox.get()` là override hợp lệ của `Box<String>.get()` và trả kiểu cụ thể hơn `String`. Nhưng sau erasure, `Box.get()` có descriptor `()Ljava/lang/Object;`, trong khi `StringBox.get()` trả `String` có descriptor `()Ljava/lang/String;`.

Để giữ hành vi dispatch của phương thức đã bị erasure, `javac` thường tạo thêm một **bridge method** ở `StringBox` có descriptor tương ứng với `Object` và chuyển tiếp đến `StringBox.get()`:

```text
// Giả mã mức JVM, không phải source Java hợp lệ:
bridge get(): Object {
    return invoke StringBox.get(): String on this;
}
```

Điểm cốt lõi là **lời gọi chuyển tiếp phân biệt được descriptor trả về `String`** ở bytecode. Đây là **giả mã mô tả vai trò**, không phải hai phương thức source Java được phép khai báo thủ công cạnh nhau chỉ khác kiểu trả về. Nếu lưu hai lớp vào `Box.java` và `StringBox.java`, có thể quan sát classfile với:

```bash
javac Box.java StringBox.java
javap -c -p -v StringBox
```

Trong output, tìm các cờ như `ACC_BRIDGE` và `ACC_SYNTHETIC`. Nếu chỉ nhìn tên phương thức trong bytecode, công cụ phân tích có thể vô tình đếm hai lần hoặc hiểu nhầm bridge là một phương thức do lập trình viên chủ ý viết. Công cụ cần liên kết bridge với triển khai gốc để dựng call graph và báo lỗi có ý nghĩa.

**Lưu ý:** nhiều compiler có thể sinh bridge khác nhau tùy tình huống generics, kiểu trả về đồng biến (*covariant return*) và hệ phân cấp lớp. Không phải mọi phương thức generic đều cần bridge.

## 7. Phân giải tại mã nguồn và lời gọi ở bytecode JVM

Trong quá trình biên dịch, những quyết định về overload, tham số kiểu và lời gọi được mã hóa vào lệnh JVM. Một số chỉ dẫn thường gặp:

| Opcode JVM | Dạng lời gọi phổ biến | Điều nên nhớ |
| --- | --- | --- |
| `invokestatic` | Phương thức `static` | Không thực hiện virtual dispatch theo lớp đối tượng nhận. |
| `invokevirtual` | Phương thức instance trên lớp | Phương thức có thể được dispatch đến override theo lớp runtime. |
| `invokeinterface` | Lời gọi qua interface | Triển khai thực tế thường được chọn theo lớp runtime. |
| `invokespecial` | Constructor, `super` và một số lời gọi đặc biệt khác | Ngữ nghĩa gọi khác với dispatch ảo thông thường. |
| `invokedynamic` | Điểm liên kết động, thường dùng trong triển khai lambda/method reference và một số tính năng hiện đại | Không thể đồng nhất nó với một lời gọi instance thông thường; cần xét bootstrap/linkage. |

Một ví dụ:

```java
class Example {
    static void log(Object value) {}
    static void log(String value) {}

    static void run() {
        Object value = "hi";
        log(value);
        log("hi");
    }
}
```

Biên dịch Java thường tạo hai vị trí `invokestatic` trỏ tới **hai descriptor khác nhau**, tương ứng với `log(Object)` và `log(String)`. Lớp runtime của `value` không làm thay descriptor ở vị trí gọi đầu tiên.

Ở JVM, việc định danh lời gọi dựa vào **tên và descriptor của phương thức**, cùng thông tin lớp/interface tham chiếu, không dựa đơn thuần vào tên. Descriptor gồm kiểu tham số và kiểu trả về ở mức bytecode; điều này khác với quy tắc chữ ký overload trong Java source (nơi khác kiểu trả về không đủ để khai báo overload).

Khi chỉ có `.class`, công cụ như **SpotBugs** có thể đọc lệnh gọi và cấu trúc lớp để phân tích. Một công cụ phân tích source có thể bắt đầu từ AST, cần **symbol solver** và classpath để gắn từng invocation với method declaration. Hai loại công cụ có thể gặp giới hạn khác nhau do chú thích/source location, thông tin generic, synthetic bridge và dependency bị thiếu.

## 8. Phân giải đa hình và call graph trong phân tích tĩnh

Giả sử:

```java
interface Validator {
    boolean valid(String input);
}

class NonEmptyValidator implements Validator {
    public boolean valid(String input) { return input != null && !input.isEmpty(); }
}

class AlwaysTrueValidator implements Validator {
    public boolean valid(String input) { return true; }
}

static boolean check(Validator validator, String input) {
    return validator.valid(input);
}
```

Khi phân tích riêng thân `check`, công cụ biết khai báo `Validator.valid(String)` nhưng chưa biết chính xác `validator` chứa loại đối tượng nào. Nếu nó chỉ phân tích `NonEmptyValidator.valid` và bỏ qua `AlwaysTrueValidator.valid`, kết luận về giá trị trả về có thể sai. Nếu nó coi **mọi** lớp triển khai `Validator` là đích có thể gọi, cảnh báo có thể dư thừa trong chương trình thực tế chỉ khởi tạo một loại validator.

Một số kỹ thuật xây dựng hoặc thu hẹp tập đích gọi:

| Phương pháp | Ý tưởng | Giới hạn thường gặp |
| --- | --- | --- |
| **Class Hierarchy Analysis (CHA)** | Dựa trên quan hệ kế thừa/implement để liệt kê triển khai có thể được gọi. | Có thể bao gồm lớp không bao giờ được khởi tạo hoặc không thể chảy đến điểm gọi. |
| **Rapid Type Analysis (RTA)** | Dựa thêm trên các lớp được phát hiện là có thể được khởi tạo trong chương trình được phân tích. | Phụ thuộc phạm vi chương trình nhìn thấy; khó với reflection, plugin hoặc dependency động. |
| **Points-to / alias analysis** | Ước lượng những đối tượng hoặc vị trí cấp phát có thể được giữ trong receiver. | Độ chính xác phụ thuộc cách gộp ngữ cảnh, heap và luồng dữ liệu; tốn chi phí hơn. |
| **Context-sensitive analysis** | Phân biệt những ngữ cảnh gọi khác nhau của cùng một phương thức. | Giảm nhầm lẫn giữa các lần gọi nhưng tăng tài nguyên phân tích. |

Một **call graph** có thể có nhiều cạnh đi ra từ một điểm gọi đa hình:

```mermaid
flowchart TD
    A["check(Validator, String)"] --> B["validator.valid(input)"]
    B -. "đích có thể" .-> C["NonEmptyValidator.valid"]
    B -. "đích có thể" .-> D["AlwaysTrueValidator.valid"]
```

Các cạnh này biểu diễn **khả năng** theo mô hình công cụ; không phải cả hai triển khai đều chạy trong một lần gọi. Nếu một phân tích đặt mục tiêu an toàn bỏ sót, nó có thể ưu tiên giữ các đích chưa loại trừ được, dẫn đến false positive. Nếu mô hình không xét được reflection hoặc code chỉ được tải lúc chạy, nó có thể bỏ sót đích thực tế, dẫn đến false negative.

### Trường hợp khó: reflection, proxy, lambda và dependency

```java
Class<?> type = Class.forName(className);
Object service = type.getDeclaredConstructor().newInstance();
```

Tên lớp đến từ chuỗi có thể chỉ biết lúc chạy. Tương tự, dynamic proxy, dependency injection, plugin, lambda và method reference có thể tạo quan hệ gọi không nhìn thấy qua một phép dò `new`/`invokevirtual` đơn giản. Công cụ phân tích có thể sử dụng tóm tắt thư viện, cấu hình framework, mô hình `invokedynamic` hoặc các giả định bảo thủ; tuy nhiên phải **nêu rõ giới hạn** thay vì tuyên bố đã chứng minh toàn bộ các đích gọi.

## 9. Tác động đến phát hiện lỗi và nguy cơ bảo mật

Xét interface xử lý truy vấn và hai triển khai:

```java
import java.sql.*;

interface UserSearch {
    void find(String name) throws SQLException;
}

class UnsafeSearch implements UserSearch {
    private final Statement statement;

    UnsafeSearch(Statement statement) { this.statement = statement; }

    @Override
    public void find(String name) throws SQLException {
        statement.executeQuery("SELECT id FROM users WHERE name = '" + name + "'");
    }
}

class ParameterizedSearch implements UserSearch {
    private final Connection connection;

    ParameterizedSearch(Connection connection) { this.connection = connection; }

    @Override
    public void find(String name) throws SQLException {
        try (PreparedStatement query = connection.prepareStatement(
                "SELECT id FROM users WHERE name = ?")) {
            query.setString(1, name);
            try (ResultSet rows = query.executeQuery()) {
                while (rows.next()) {
                    // Xử lý kết quả.
                }
            }
        }
    }
}

static void search(UserSearch repository, String userInput) throws SQLException {
    repository.find(userInput);
}
```

Khi `userInput` không đáng tin cậy, `UnsafeSearch.find` ghép trực tiếp dữ liệu vào SQL và có nguy cơ **SQL injection**. `ParameterizedSearch.find` dùng tham số hóa `PreparedStatement` cho giá trị đầu vào. Nếu phân tích `search(...)` không phân giải được lời gọi đa hình, công cụ sẽ khó biết dữ liệu đi đến **sink** nào và liệu có nguy cơ hay không.

Một quy trình phân tích taint liên thủ tục có thể:

1. Đánh dấu `userInput` là **nguồn dữ liệu không tin cậy (source)** theo hợp đồng đầu vào của ứng dụng.
2. Theo dấu dữ liệu qua tham số `repository.find(userInput)`.
3. Xây các đích có thể gọi của `UserSearch.find(String)` tùy tập lớp thực tế.
4. Trong `UnsafeSearch.find`, nhận diện phép nối chuỗi rồi lời gọi `Statement.executeQuery(...)` như **sink** nhạy cảm.
5. Trong `ParameterizedSearch.find`, nhận diện giá trị được đưa qua `setString(...)` vào câu lệnh có placeholder; mô hình SQL injection thường xử lý trường hợp này khác với phép nối SQL động.
6. Đưa ra cảnh báo kèm đường đi có thể xảy ra, **không** khẳng định cả hai implementation đều được chạy.

Muốn đánh giá cảnh báo chính xác, cần xem **nguồn input, đích gọi, trạng thái sanitizer/parameterization và điều kiện đường đi**. Phân giải overload sai có thể dẫn công cụ tới overload xử lý dữ liệu khác; call graph thiếu một override có thể bỏ sót sink; call graph quá rộng có thể báo đường không khả thi.

### Các vấn đề không phải lúc nào công cụ cũng suy ra được

- Một phương thức override có thể **thay đổi trạng thái đối tượng**, khiến giả định về trường hoặc tính không `null` ở sau lời gọi không còn đúng.
- Thông tin generic tại source giúp phát hiện lỗi kiểu nhưng không thay thế được kiểm tra khả năng `null` hoặc độ an toàn của nội dung chuỗi.
- Khi classpath thiếu thư viện, tên đơn giản `executeQuery` không đủ để chứng minh đó là `java.sql.Statement.executeQuery`.
- Kết quả phân tích phụ thuộc rule đang bật và mô hình thư viện; một chương trình biên dịch thành công chưa chắc an toàn, còn một cảnh báo chưa chắc là lỗi thực tế.

## 10. Quy trình đọc cảnh báo liên quan đến method invocation

Giả sử IDE hoặc CI đánh dấu một lời gọi `handler.execute(data)`. Khi điều tra, có thể đặt các câu hỏi theo thứ tự sau:

| Bước | Cần xác minh | Bằng chứng nên tìm |
| --- | --- | --- |
| 1. Receiver | `handler` có kiểu tĩnh nào, có thể là `null` không? | Khai báo biến, phép gán, kiểm tra null, nullability annotation. |
| 2. Đối số | `data` có kiểu tĩnh gì tại đúng vị trí gọi? | Kiểu biểu thức, cast, boxing/unboxing, generic inference. |
| 3. Overload | Phương thức nào được chọn lúc compile time? | Signature đã phân giải, số và kiểu tham số, varargs, kết quả *most specific*. |
| 4. Generic | Kiểu `T`, bound, wildcard và erasure có ảnh hưởng gì? | Type substitutions, unchecked/raw conversions, bridge methods. |
| 5. Dispatch | Những override nào có thể chạy? | Kiểu runtime khả dĩ, dependency injection, call graph, points-to. |
| 6. Luồng dữ liệu | Dữ liệu hoặc trạng thái có thể truyền tới đâu? | Def-use, path condition, source/sink, tóm tắt tác dụng phụ. |
| 7. Kết luận | Cảnh báo có đường thực thi khả thi không? | Ví dụ đầu vào tối thiểu, cấu hình build/IDE/CI và giới hạn analyzer. |

Khi cần kiểm chứng, ưu tiên **chứng cứ về kiểu và khai báo đã phân giải** thay vì suy luận từ chữ giống nhau. Với cảnh báo lặp lại khác nhau giữa máy cá nhân và CI, kiểm tra JDK, `source`/`release` level, dependency/classpath, annotation processor và cấu hình analyzer: dữ liệu kiểu không đầy đủ có thể khiến những công cụ khác nhau suy luận tập đích gọi khác nhau.

Nếu cảnh báo là false positive, nên ghi lại **tại sao đường đi bị loại trừ** (ví dụ receiver luôn là một triển khai cụ thể, bảo đảm bởi cấu hình khởi tạo), rồi mới cân nhắc sửa rule, cung cấp annotation/model hoặc suppress có phạm vi hẹp. Một nhận xét kiểu “không thấy lỗi khi chạy thử” không đủ để loại trừ mọi khả năng.

## 11. Bài tập suy luận không cần chạy chương trình

Hãy xác định **overload được chọn**, **implementation được thực thi** và **thông tin nào có thể cần phân tích bổ sung**.

### Bài 1 — Kiểu tĩnh và overload

```java
class Show {
    static String f(Object x) { return "Object"; }
    static String f(String x) { return "String"; }
}

Object x = "hi";
System.out.println(Show.f(x));
System.out.println(Show.f((String) x));
```

Hai dòng in gì? Nếu cast là `(String) x` nhưng `x` chứa một đối tượng không phải `String`, điều gì xảy ra trước khi phương thức được gọi?

### Bài 2 — Widening, boxing và varargs

```java
class Pick {
    static String f(long x) { return "long"; }
    static String f(Integer x) { return "Integer"; }
    static String g(Integer x) { return "Integer"; }
    static String g(int... x) { return "varargs"; }
}

System.out.println(Pick.f(3));
System.out.println(Pick.g(3));
```

Giải thích bằng thứ tự ba giai đoạn phân giải overload.

### Bài 3 — Overload hay override?

```java
class Base {
    String run(Object x) { return "Base:Object"; }
    String run(String x) { return "Base:String"; }
}
class Sub extends Base {
    @Override String run(Object x) { return "Sub:Object"; }
}

Base b = new Sub();
Object o = "text";
System.out.println(b.run(o));
System.out.println(b.run("text"));
```

Hai dòng in gì? Đổi `Base b` thành `Sub b` có làm thay đổi kết quả ở ví dụ này không?

### Bài 4 — Erasure và overload không hợp lệ

```java
// void add(List<String> names) {}
// void add(List<Integer> ids) {}
```

Vì sao hai khai báo này không thể tồn tại cùng tên trong một lớp? Vì sao vẫn có thể khai báo `List<String>` và `List<Integer>` như hai biến có kiểu khác nhau?

### Bài 5 — `null` và ambiguity

```java
class Accept {
    static void take(String s) {}
    static void take(Integer i) {}
}

// Accept.take(null);
```

Lời gọi đang được comment có hợp lệ không? Đổi nó thành `Accept.take((String) null)` có giải quyết lỗi compile time không? Có bảo đảm không có lỗi runtime không?

### Bài 6 — An toàn theo đường đi và đa hình

```java
interface Reader { String read(); }

static int length(Reader reader) {
    String text = reader.read();
    if (text == null) return 0;
    return text.length();
}
```

Phân tích `length` cần xét các implementation của `Reader.read()` để phát hiện tác dụng phụ hoặc các vấn đề trong thân chúng. Riêng ở câu `text.length()`, có thể kết luận gì từ điều kiện `if`? Còn nguy cơ `NullPointerException` nào tại phương thức `length`?

<details>
<summary>Đáp án và diễn giải</summary>

1. Kết quả lần lượt là `Object` và `String`. Ở lời gọi thứ nhất, `x` có kiểu tĩnh `Object`. Ở lời gọi thứ hai, cast thành công nếu đối tượng thực tế là `String` (hoặc `null`); nếu không tương thích, `ClassCastException` phát sinh trước khi gọi `f(String)`.
2. `f(3)` trả `long` vì mở rộng nguyên thủy `int` → `long` được xét ở giai đoạn strict, trước boxing. `g(3)` trả `Integer` vì boxing áp dụng ở giai đoạn loose; cách gom varargs nằm ở giai đoạn cuối.
3. Kết quả là `Sub:Object`, sau đó `Base:String`. Đổi biến nhận sang kiểu `Sub` không đổi kết quả ở ví dụ này vì `Sub` vẫn có cùng hai overload khả dụng và chỉ override phiên bản `Object`.
4. Hai khai báo có cùng erasure `add(List)` nên gây *name clash*. Tuy nhiên generic vẫn phân biệt `List<String>` và `List<Integer>` ở bước kiểm tra kiểu nguồn, giúp ngăn việc thêm phần tử không đúng loại.
5. `take(null)` mơ hồ giữa hai overload có kiểu tham chiếu không có quan hệ cụ thể hơn. Cast `(String) null` chọn `take(String)` và làm lời gọi hợp lệ về mặt overload; bên trong phương thức vẫn cần xử lý `null` nếu có thao tác dereference.
6. Trên đường đến `text.length()`, `text != null` do nhánh `return 0`, nên phép đọc đó được bảo vệ. Tuy nhiên, `reader` có thể là `null` trước lời gọi `reader.read()`, và việc thực thi `read()` có thể ném ngoại lệ hoặc có tác dụng phụ. Để phân tích thân các override `read()` cần xây các đích gọi khả dĩ.

</details>

## 12. Tổng kết kiến thức cốt lõi

Khi Java gặp `receiver.method(arg)`, hãy tách thành ba câu hỏi: **(1) compile time chọn overload nào từ kiểu đối số? (2) tham số generic được suy luận/erasure như thế nào? (3) runtime dispatch tới override nào của đối tượng nhận?**. Với `static`, `private`, `super` và `final`, cơ chế gọi hoặc khả năng override có những giới hạn riêng. Khi xem bytecode, cần để ý tên cùng **descriptor**, opcode gọi và các bridge method do compiler sinh.

Trong phân tích tĩnh, **khai báo đích theo kiểu nguồn** không luôn đồng nghĩa với **chỉ một implementation có thể chạy**. Chất lượng call graph và mô hình thư viện quyết định độ tin cậy của suy luận nullability, luồng dữ liệu và taint flow. Từ những nguyên tắc này, người học có thể đọc cảnh báo của công cụ Java chính xác hơn, giải thích false positive và cấu hình phân tích phù hợp trong IDE, build và CI.

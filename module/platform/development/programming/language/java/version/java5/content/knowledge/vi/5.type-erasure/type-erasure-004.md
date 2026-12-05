# Phương thức cầu nối khi kế thừa và ghi đè kiểu generic

> **Chương:** Xóa kiểu (*Type Erasure*)  
> **Module:** `JAVA_VERSION_JAVA5` — nền tảng Java 5 vẫn được sử dụng trong Java hiện đại.  
> **Trọng tâm:** Hiểu vì sao compiler tạo **bridge method** (phương thức cầu nối) khi một lớp con ghi đè phương thức generic, cách bridge duy trì đa hình sau type erasure, và những hệ quả đối với thiết kế API, reflection và xử lý lỗi. Bài học chỉ sử dụng những kiến thức còn áp dụng hiện nay; ví dụ dùng cú pháp Java hiện đại được ghi chú khi cần.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích mối quan hệ giữa **generic**, **type erasure**, **overriding** và **dynamic dispatch**.
2. Chỉ ra sự khác nhau giữa chữ ký của phương thức generic trong mã nguồn và *method descriptor* ở cấp JVM sau erasure.
3. Phân tích lý do compiler sinh phương thức cầu nối, và mô tả cách bridge chuyển tiếp tới phương thức thực sự của lớp con.
4. Nhận biết bridge method bằng `Method.isBridge()`, `Method.isSynthetic()` hoặc thông tin bytecode từ `javap`.
5. Phân biệt ghi đè với nạp chồng, hiểu lỗi *name clash* do cùng erasure và tránh truy cập generic qua raw type.
6. Áp dụng kiến thức cho các kiểu Java hiện hành như `Comparable<T>`, `Comparator<T>` và các interface generic do ứng dụng định nghĩa.
7. Biết cách đọc stack trace, kiểm tra reflection và thiết kế API để bridge method hoạt động đúng mà không cần tự viết bridge.

## 2. Vấn đề cốt lõi: mã Java có generic, JVM thực thi theo descriptor

Generics được bổ sung trong Java 5 để compiler có thể kiểm tra các quan hệ kiểu lúc biên dịch:

~~~java
class Box<T> {
    private T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }

    void set(T value) {
        this.value = value;
    }
}

Box<String> text = new Box<>("hello");
String value = text.get();
~~~

Đây là **cú pháp generic còn được dùng đến hiện nay**. Toán tử diamond `<>` trong lời gọi constructor được bổ sung ở Java 7; cơ chế generic `Box<T>` xuất hiện từ Java 5.

Java triển khai generics chủ yếu bằng **type erasure**: compiler kiểm tra tham số kiểu rồi chuyển các vị trí chứa biến kiểu sang kiểu tương ứng sau erasure. Với biến kiểu `T` không có giới hạn trên tường minh, kiểu sau erasure là `Object`.

Diễn giải gần đúng cho các thành viên trong `Box<T>`:

| Mã nguồn trước erasure | Dạng đã erasure ở bytecode | Ý nghĩa |
|---|---|---|
| `T value` | `Object value` | Trường được lưu dưới kiểu tham chiếu đã xóa |
| `Box(T value)` | `Box(Object value)` | Constructor nhận `Object` ở JVM |
| `T get()` | `Object get()` | Giá trị trả về có kiểu `Object` ở descriptor |
| `void set(T value)` | `void set(Object value)` | Phương thức nhận `Object` ở descriptor |

Đây là **mô hình giải thích erasure**, không phải mã Java mới cần viết thủ công. Trình biên dịch cũng có thể thêm phép ép kiểu tại nơi lấy dữ liệu và lưu thông tin generic trong thuộc tính metadata của class file.

Ví dụ:

~~~java
Box<String> text = new Box<>("hello");
String value = text.get();
~~~

Ở cấp độ ý tưởng, lời gọi lấy dữ liệu có thể tương ứng với việc nhận `Object` rồi kiểm tra/ép sang `String` để đáp ứng kiểu mong đợi. Điều đó không có nghĩa JVM tạo một lớp `Box<String>` riêng biệt cho mỗi đối số kiểu.

**Vấn đề xuất hiện khi kế thừa:** Một phương thức lớp con như `set(Integer)` có thể là ghi đè hợp lệ của `set(T)` với `T = Integer` theo quy tắc Java, nhưng sau erasure phương thức ở lớp cha mang descriptor `set(Object)`. JVM cần một cơ chế để các lời gọi hướng đến descriptor của lớp cha vẫn chạy đúng phần cài đặt ở lớp con. Đó là công việc của **bridge method**.

## 3. Ví dụ cơ bản: `Node<T>` và `IntegerNode`

Xét một chương trình Java hoàn chỉnh:

~~~java
public class BridgeDemo {

    static class Node<T> {
        private T data;

        Node(T data) {
            this.data = data;
        }

        public void setData(T data) {
            this.data = data;
            System.out.println("Node.setData: " + data);
        }

        public T getData() {
            return data;
        }
    }

    static final class IntegerNode extends Node<Integer> {
        IntegerNode(Integer initial) {
            super(initial);
        }

        @Override
        public void setData(Integer data) {
            System.out.println("IntegerNode.setData: " + data);
            super.setData(data);
        }
    }

    public static void main(String[] args) {
        IntegerNode concrete = new IntegerNode(10);

        concrete.setData(20);

        Node<Integer> viaParent = concrete;
        viaParent.setData(30);

        System.out.println(viaParent.getData()); // 30
    }
}
~~~

Kết quả có thể quan sát:

~~~text
IntegerNode.setData: 20
Node.setData: 20
IntegerNode.setData: 30
Node.setData: 30
30
~~~

Điểm cần chú ý:

- `Node<T>` khai báo phương thức `setData(T)`.
- `IntegerNode extends Node<Integer>` chuyên biệt tham số kiểu của lớp cha thành `Integer`.
- `setData(Integer)` trong `IntegerNode` là một phương thức **ghi đè** hợp lệ; `@Override` giúp compiler kiểm tra ý định đó.
- Khi tham chiếu `Node<Integer>` trỏ đến đối tượng `IntegerNode`, lời gọi `viaParent.setData(30)` vẫn chạy phương thức ghi đè của `IntegerNode`.
- Các đối số ở đây đều hợp lệ theo generics, nên không có lý do để xảy ra lỗi ép kiểu.

Câu hỏi là: **vì sao dynamic dispatch vẫn chọn được `IntegerNode.setData(Integer)` khi phương thức lớp cha bị erasure thành `setData(Object)`?**

## 4. Phân tích chính xác ba lớp chữ ký

### 4.1. Ở mức mã nguồn Java

Khi xem lớp cha qua `Node<Integer>`, compiler hiểu phương thức là:

~~~java
void setData(Integer data)
~~~

Do đó, `IntegerNode.setData(Integer)` đáp ứng hợp đồng ghi đè. Ở mức mã nguồn, `@Override` là hợp lý và giúp phát hiện lỗi nếu khai báo sai.

### 4.2. Ở mức bytecode sau erasure

Mô hình descriptor gần đúng:

| Vị trí | Phương thức | JVM method descriptor |
|---|---|---|
| `Node<T>` | `void setData(T data)` | `(Ljava/lang/Object;)V` |
| `IntegerNode` viết trong source | `void setData(Integer data)` | `(Ljava/lang/Integer;)V` |

Trong cú pháp JVM, `(Ljava/lang/Object;)V` có nghĩa “nhận một tham số `Object`, trả về `void`”; `(Ljava/lang/Integer;)V` nhận `Integer`, trả về `void`.

Ở cấp JVM, hai descriptor này **khác nhau**. Nếu không có cơ chế bổ sung, lời gọi đến phương thức của lớp cha theo descriptor `setData(Object)` sẽ không được chuyển tới phương thức chuyên biệt `setData(Integer)` theo đúng quy tắc đa hình mà Java yêu cầu.

### 4.3. Compiler tạo phương thức cầu nối

Khi biên dịch `IntegerNode`, compiler Java như `javac` tạo thêm một phương thức gần với hình dung sau:

~~~java
// PSEUDOCODE: phương thức do compiler sinh,
// không phải phương thức có thể tự khai báo chung
// với setData(Integer) trong mã nguồn lớp con.

public void setData(Object value) {
    setData((Integer) value);
}
~~~

Phương thức này có **descriptor khớp với phương thức của lớp cha**. Nó:

1. Nhận `Object` tại entry point có chữ ký sau erasure.
2. Ép kiểu đối số thành `Integer`.
3. Gọi phần cài đặt `setData(Integer)` mà lập trình viên đã viết trong lớp con.

Bytecode tương ứng được đánh dấu là **bridge** và thường cũng là **synthetic**, tức do compiler sinh để phục vụ ngữ nghĩa của chương trình.

> **Không tự viết phương thức `setData(Object)` trong `IntegerNode`** để bắt chước bridge. Với lớp cha `Node<Integer>`, phương thức người dùng `setData(Object)` có thể gây lỗi *name clash* vì xung đột erasure. Hãy viết phương thức ghi đè đúng kiểu `Integer`; compiler sẽ tạo bridge khi cần.

## 5. Dòng thực thi: bridge giữ đúng đa hình

Xem lại dòng:

~~~java
Node<Integer> viaParent = new IntegerNode(10);
viaParent.setData(30);
~~~

Sơ đồ mô tả:

~~~mermaid
flowchart TD
    A["Mã nguồn: viaParent.setData(30)"]
    B["Compiler kiểm tra kiểu: Node<Integer> nhận Integer"]
    C["Bytecode gọi setData(Object) của Node (sau erasure)"]
    D["Dynamic dispatch đến bridge setData(Object) của IntegerNode"]
    E["Bridge ép Object sang Integer"]
    F["Chạy IntegerNode.setData(Integer)"]
    G["Trong ví dụ: gọi super.setData(Integer), cập nhật data"]

    A --> B --> C --> D --> E --> F --> G
~~~

Ba thành phần có vai trò khác nhau:

- **Generic:** compiler biết ở phía nguồn rằng `Node<Integer>` chỉ nhận giá trị tương thích với `Integer`.
- **Erasure:** descriptor mà JVM dùng cho `Node.setData` là dạng nhận `Object`.
- **Bridge:** kết nối descriptor sau erasure với phần cài đặt chuyên biệt của lớp con, giữ đúng ghi đè và dynamic dispatch.

Lời gọi `concrete.setData(20)` có thể được biên dịch hướng thẳng đến phương thức nhận `Integer`. Dù đi theo đường gọi nào, hành vi nguồn cần thấy vẫn là phương thức ghi đè của `IntegerNode`.

**Nhớ:** Bridge method không phải “một dạng overload mới mà người viết chủ động định nghĩa”. Nó là **chi tiết triển khai do compiler sinh** nhằm đáp ứng hợp đồng ngôn ngữ.

## 6. Vì sao qua raw type có thể xuất hiện `ClassCastException`?

Đường thực thi bình thường qua generics giữ đúng kiểu. Rủi ro đến từ mã bỏ qua hoặc phá vỡ kiểm tra kiểu, điển hình là **raw type**:

~~~java
Node<Integer> typed = new IntegerNode(1);

// Ví dụ chỉ để minh họa rủi ro; không dùng raw type trong mã mới.
Node raw = typed;       // Dùng raw type.
raw.setData("wrong");   // Cảnh báo unchecked khi biên dịch.
~~~

Phân tích từng bước:

1. `raw` có kiểu raw `Node`, nên compiler xử lý phương thức `setData` theo dạng erasure nhận `Object` và phát cảnh báo khi gọi.
2. Chuỗi `"wrong"` có kiểu `String`, vẫn là `Object`, nên lời gọi có thể biên dịch.
3. Ở runtime, đối tượng thực tế là `IntegerNode`; dynamic dispatch tìm bridge `setData(Object)` của lớp con.
4. Bridge thực hiện ép kiểu `(Integer) value`.
5. `String` không thể ép thành `Integer`, do đó ném `ClassCastException` **trước khi chạy nội dung `IntegerNode.setData(Integer)`**.

Đây là lỗi **giá trị sai kiểu được đưa vào qua raw type**, không phải lỗi của bridge method. Bridge chỉ thực thi kiểm tra kiểu cần thiết để bảo vệ phần cài đặt ghi đè.

Nếu giữ tham chiếu có kiểu:

~~~java
Node<Integer> typed = new IntegerNode(1);
typed.setData(2);       // Hợp lệ.
// typed.setData("wrong"); // Lỗi biên dịch, không chạy tới bridge.
~~~

Compiler phát hiện sai ngay từ lúc biên dịch. Vì thế nên tránh raw type và tránh ép kiểu unchecked nếu không có lý do tương thích đặc biệt đã được kiểm soát.

## 7. Bridge method trong interface generic

Cơ chế không chỉ áp dụng cho lớp cha. Nó còn rất phổ biến với **interface generic**:

~~~java
interface Transformer<T> {
    T transform(T input);
}

final class StringTransformer implements Transformer<String> {
    @Override
    public String transform(String input) {
        return input.trim();
    }
}

public class TransformerDemo {
    public static void main(String[] args) {
        Transformer<String> transformer = new StringTransformer();
        System.out.println(transformer.transform("  Java  ")); // Java
    }
}
~~~

Ở mức logic:

| Phương thức | Descriptor ở JVM |
|---|---|
| `Transformer<T>.transform(T)` sau erasure | `(Ljava/lang/Object;)Ljava/lang/Object;` |
| `StringTransformer.transform(String)` do tác giả viết | `(Ljava/lang/String;)Ljava/lang/String;` |
| Bridge trong `StringTransformer` | `(Ljava/lang/Object;)Ljava/lang/Object;` |

Bridge có hành vi tương đương:

~~~java
// Pseudocode cho bridge do compiler sinh.
public Object transform(Object input) {
    return transform((String) input);
}
~~~

Ở đây có **hai khác biệt** so với descriptor của interface: kiểu tham số và kiểu trả về. Bridge xử lý đầu vào bằng ép kiểu và trả kết quả `String` trong vị trí được JVM biểu diễn là `Object` (hoàn toàn hợp lệ vì `String` là subtype của `Object`).

Không cần lập trình viên biết bridge để dùng `Transformer<String>`. Nó chỉ trở nên đáng chú ý khi đọc bytecode, dùng reflection hoặc phân tích lỗi runtime.

## 8. Bridge cũng có thể xuất hiện khi chỉ có kiểu trả về thay đổi

Một interface generic có phương thức không nhận đối số:

~~~java
interface ResultSource<T> {
    T get();
}

final class NameSource implements ResultSource<String> {
    @Override
    public String get() {
        return "Minh";
    }
}
~~~

Sau erasure:

- `ResultSource<T>.get()` có descriptor `()Ljava/lang/Object;`.
- `NameSource.get()` thực tế có descriptor `()Ljava/lang/String;`.
- Compiler có thể sinh bridge `Object get()` để chuyển lời gọi theo hợp đồng interface tới `String get()`.

Pseudocode:

~~~java
// Pseudocode: do compiler sinh, không viết trong lớp.
public Object get() {
    return get(); // Gọi phiên bản có descriptor trả String.
}
~~~

Đoạn pseudocode này chỉ có ý nghĩa ở **cấp JVM**, nơi descriptor chứa cả kiểu trả về. Java source không cho phép tác giả khai báo hai phương thức chỉ khác **kiểu trả về**. Bytecode compiler sinh có thể phân biệt chúng bằng descriptor.

### 8.1. Covariant return cũng liên quan đến bridge, ngay cả không có generic

Java cho phép lớp con ghi đè phương thức bằng kiểu trả về **hẹp hơn** (covariant return):

~~~java
class Animal {
    Animal copy() {
        return new Animal();
    }
}

final class Dog extends Animal {
    @Override
    Dog copy() {
        return new Dog();
    }
}
~~~

`Animal.copy()` trả `Animal` còn `Dog.copy()` trả `Dog`. Java chấp nhận vì `Dog` là subtype của `Animal`. Compiler có thể sinh bridge mang descriptor trả `Animal` để các lời gọi theo hợp đồng lớp cha vẫn hoạt động.

Điểm cần phân biệt:

- **Bridge liên quan generics** thường phát sinh khi specialization của tham số kiểu làm descriptor thay đổi sau erasure.
- **Bridge liên quan covariant return** có thể phát sinh ngay cả khi không dùng generic.
- Cả hai cùng nhằm bảo toàn đúng ngữ nghĩa override/dynamic dispatch trước các descriptor mà JVM sử dụng.

Không nên kết luận rằng **mọi** phương thức generic hoặc **mọi** ghi đè đều sinh bridge.

## 9. Có phải mọi override phương thức generic đều cần bridge?

**Không.** Chỉ cần cầu nối khi hợp đồng ghi đè ở source và các descriptor thực tế sau erasure đòi hỏi một phương thức trung gian.

Ví dụ lớp con tiếp tục giữ cùng tham số kiểu:

~~~java
class Parent<T> {
    public void accept(T value) {
        System.out.println(value);
    }
}

class Child<T> extends Parent<T> {
    @Override
    public void accept(T value) {
        System.out.println("Child: " + value);
    }
}
~~~

Cả hai phương thức `accept(T)` đều có cùng dạng erasure `accept(Object)` trong trường hợp `T` không có giới hạn trên, nên **không cần bridge chỉ vì phương thức có generic**.

Ví dụ khác: phương thức tự khai báo biến kiểu riêng, khi được ghi đè vẫn giữ cùng chữ ký sau erasure:

~~~java
class GenericParent {
    public <T> T identity(T value) {
        return value;
    }
}

class GenericChild extends GenericParent {
    @Override
    public <T> T identity(T value) {
        return value;
    }
}
~~~

`identity(T)` của hai lớp đều có descriptor `(Object)Object` sau erasure. Không cần một bridge để đổi `Object` sang subtype chuyên biệt.

### 9.1. Bảng đối chiếu

| Tình huống | Ghi đè hợp lệ? | Bridge có cần trong trường hợp minh họa? |
|---|---|---|
| `Node<T>.setData(T)` → `IntegerNode.setData(Integer)` | Có | Có, do `Object` → `Integer` ở tham số |
| `Transformer<T>.transform(T)` → `transform(String)` | Có | Có, do kiểu tham số và kết quả |
| `ResultSource<T>.get()` → `get(): String` | Có | Có, do kiểu trả về |
| `Animal.copy(): Animal` → `Dog.copy(): Dog` | Có | Có thể cần bridge để giữ dispatch với kiểu trả về covariant |
| `Parent<T>.accept(T)` → `Child<T>.accept(T)` | Có | Không cần nếu descriptor đã trùng |
| `GenericParent.<T>identity(T)` → cùng chữ ký generic trong lớp con | Có | Không cần nếu descriptor đã trùng |

Đây là ví dụ minh họa cho cách `javac` thực hiện. Các compiler khác có thể tổ chức chi tiết bytecode khác nhau miễn vẫn bảo đảm đúng hợp đồng Java.

## 10. Giới hạn trên ảnh hưởng đến kiểu được dùng khi erasure

Biến kiểu không có bound tường minh erases thành `Object`. Nếu có bound, erasure của biến kiểu thường lấy **bound đầu tiên** theo quy tắc Java.

~~~java
interface Validator<T extends Number> {
    boolean isValid(T value);
}

final class IntegerValidator implements Validator<Integer> {
    @Override
    public boolean isValid(Integer value) {
        return value >= 0;
    }
}
~~~

Ở cấp JVM:

~~~text
Validator<T extends Number>.isValid(T)
    -> isValid(Number): boolean

IntegerValidator.isValid(Integer)
    -> isValid(Integer): boolean

Bridge do compiler sinh:
    -> isValid(Number): boolean
       ép Number thành Integer
       rồi gọi isValid(Integer)
~~~

Ví dụ mô hình bridge:

~~~java
// Pseudocode do compiler sinh.
public boolean isValid(Number value) {
    return isValid((Integer) value);
}
~~~

Ở đây compiler không dùng `Object` cho phương thức interface sau erasure vì `T` có giới hạn `extends Number`.

Với giới hạn giao nhau:

~~~java
<T extends Number & Comparable<T>>
~~~

erasure của `T` dựa trên giới hạn đầu tiên là `Number`. Các ràng buộc khác vẫn được kiểm tra khi biên dịch nhưng không khiến JVM tạo kiểu runtime mới là “Number và Comparable cùng lúc”.

**Mục đích học bound trong bài này:** nhận ra vì sao có bridge nhận `Number` thay vì `Object`. Việc viết bound đúng còn quan trọng cho an toàn kiểu và API công khai, nhưng không cần tự can thiệp vào bridge.

## 11. Quan sát bridge bằng reflection

Java Reflection API cho phép biết một `Method` có phải bridge hay không bằng `Method.isBridge()`. Có thể dùng trực tiếp lớp `IntegerNode` trong ví dụ `BridgeDemo`:

~~~java
import java.lang.reflect.Method;

public class InspectBridge {
    static class Node<T> {
        public void setData(T value) {
            // Cài đặt cơ sở.
        }
    }

    static class IntegerNode extends Node<Integer> {
        @Override
        public void setData(Integer value) {
            // Cài đặt chuyên biệt.
        }
    }

    public static void main(String[] args) {
        for (Method method : IntegerNode.class.getDeclaredMethods()) {
            if (method.getName().equals("setData")) {
                System.out.printf(
                        "%s | bridge=%s | synthetic=%s%n",
                        method.toGenericString(),
                        method.isBridge(),
                        method.isSynthetic()
                );
            }
        }
    }
}
~~~

Kết quả điển hình (thứ tự có thể khác):

~~~text
public void InspectBridge$IntegerNode.setData(java.lang.Integer) | bridge=false | synthetic=false
public void InspectBridge$IntegerNode.setData(java.lang.Object) | bridge=true | synthetic=true
~~~

Phương thức typed `setData(Integer)` là do lập trình viên viết. Phương thức `setData(Object)` do compiler sinh để nối lời gọi sau erasure.

### 11.1. `isBridge()` khác gì `isSynthetic()`?

- `isBridge()`: cho biết method được đánh dấu **bridge** trong class file.
- `isSynthetic()`: cho biết method được đánh dấu **synthetic**, nghĩa là không tương ứng trực tiếp với một khai báo thông thường trong mã nguồn.
- Bridge do `javac` sinh trong tình huống này thường có **cả hai** cờ.
- **Không phải mọi method synthetic đều là bridge.** Compiler có thể tạo các thành viên synthetic vì các mục đích khác.

Nếu viết công cụ quét “các phương thức nghiệp vụ người dùng khai báo”, có thể cần bỏ qua bridge để tránh xử lý trùng. Tuy nhiên, framework dựa trên reflection có thể cần **nhận diện và ánh xạ** bridge về phương thức gốc thay vì loại bỏ mọi bridge một cách máy móc, nhất là khi xét annotation, proxy hoặc quy tắc override.

### 11.2. Chú ý khi đọc kết quả reflection

`getDeclaredMethods()` có thể trả về cả phương thức do compiler sinh. Thứ tự các phương thức trong mảng trả về **không được cam kết**; đừng viết test phụ thuộc vị trí phần tử.

Khi kiểm tra metadata generic:

- Phương thức generic trong lớp cha/interface có thể chứa *generic signature metadata* để reflection đọc tham số kiểu.
- Bridge thường hiển thị chữ ký theo kiểu đã erasure, ví dụ `Object` hoặc `Number`.
- Không thể dùng `getClass()` trên một đối tượng `Node<Integer>` để yêu cầu JVM nhận diện một lớp runtime chuyên biệt `Node<Integer>`; các instantiation generic thông thường dùng chung lớp runtime.

Nếu gặp hai phương thức trùng tên trong reflection, hãy kiểm tra `isBridge()`, `isSynthetic()`, tham số và kiểu trả về trước khi kết luận mã nguồn có hai phương thức do tác giả khai báo.

## 12. Quan sát bytecode với `javap`

Khi cần gỡ lỗi, một công cụ chuẩn hữu ích là `javap` đi kèm JDK. Ví dụ, sau khi biên dịch `InspectBridge.java`, có thể xem bytecode của lớp con:

~~~text
javap -c -p -v 'InspectBridge$IntegerNode'
~~~

**Lưu ý:** dấu nháy quanh tên lớp lồng nhau giúp shell không diễn giải ký tự `$`. Cách trích dẫn đường dẫn/tên lớp có thể khác nhau giữa PowerShell, bash và các môi trường khác; trên Windows có thể chỉ cần chuyển đúng tên lớp cho `javap`.

Đầu ra dài hơn phần minh họa này; những điểm cần tìm là:

~~~text
public void setData(java.lang.Integer);
  descriptor: (Ljava/lang/Integer;)V

public void setData(java.lang.Object);
  descriptor: (Ljava/lang/Object;)V
  flags: ACC_PUBLIC, ACC_BRIDGE, ACC_SYNTHETIC
  ...
  checkcast java/lang/Integer
  ...
  invokevirtual ...setData:(Ljava/lang/Integer;)V
~~~

Ý nghĩa:

- `ACC_BRIDGE`: method đóng vai trò cầu nối.
- `ACC_SYNTHETIC`: method được sinh tự động.
- `checkcast`: kiểm tra/ép kiểu tham số từ `Object` sang `Integer`.
- `invokevirtual`: chuyển tiếp tới phương thức ghi đè có kiểu cụ thể.

Đây là **đầu ra rút gọn để học**, không phải bản chép nguyên vẹn một class file cụ thể. Số thứ tự constant pool, offset và một số chỉ dẫn có thể thay đổi tùy phiên bản/compiler; nên đối chiếu **descriptor và cờ method** thay vì phụ thuộc toàn bộ cách trình bày.

## 13. Overriding, overloading và lỗi *name clash*

### 13.1. Overriding là hợp đồng đa hình

Khi lớp con kế thừa từ generic class hoặc triển khai generic interface, compiler áp dụng quy tắc Java về method override sau khi thay thế tham số kiểu theo supertype.

~~~java
interface Handler<T> {
    void handle(T value);
}

final class StringHandler implements Handler<String> {
    @Override
    public void handle(String value) {
        System.out.println(value);
    }
}
~~~

`handle(String)` là phương thức **đáp ứng hợp đồng interface `Handler<String>`**. Bridge `handle(Object)` được compiler tạo nếu cần. Trong mã ứng dụng hiện đại, dùng `@Override` là thói quen tốt: nếu viết sai tham số hoặc tên phương thức, compiler sẽ báo lỗi.

### 13.2. Overloading không thay thế overriding

Giả sử ta viết:

~~~java
interface Handler<T> {
    void handle(T value);
}

class BrokenHandler implements Handler<String> {
    // Sai: không triển khai handle(String) theo hợp đồng Handler<String>.
    // public void handle(CharSequence value) { }
}
~~~

Nếu chỉ có `handle(CharSequence)`, lớp `BrokenHandler` không hoàn thành hợp đồng `Handler<String>`; compiler yêu cầu một implementation đúng. Một phương thức nhận `CharSequence`, dù `String` là subtype của `CharSequence`, không tự trở thành override của `handle(String)`.

**Lưu ý:** ví dụ trên cố ý để phương thức sai ở dạng comment; phần khai báo `BrokenHandler` vẫn sẽ không biên dịch nếu giữ nguyên `implements Handler<String>`. Đây là một **ví dụ lỗi biên dịch**, không phải mã chạy được.

### 13.3. Cùng erasure nhưng không override: lỗi *name clash*

Ví dụ:

~~~java
class Base<T> {
    public void accept(T value) {
    }
}

class BadChild extends Base<String> {
    // KHÔNG HỢP LỆ:
    // public void accept(Object value) { }
}
~~~

Nếu mở comment ở `BadChild.accept(Object)`, compiler có thể báo lỗi kiểu:

~~~text
name clash: accept(Object) in BadChild and accept(String) in Base
have the same erasure, yet neither overrides the other
~~~

Tại sao?

- Ở mức nhìn từ `Base<String>`, phương thức kế thừa mong đợi `accept(String)`.
- `accept(Object)` do lập trình viên viết không phải override hợp lệ của phương thức mong đợi đó.
- Sau erasure, cả hai lại có dạng nhận `Object`; JVM không thể phân biệt hai hành vi theo ý định của người viết ở cùng descriptor.
- Compiler từ chối thay vì tùy tiện coi phương thức sai này là bridge.

Cách đúng:

~~~java
class GoodChild extends Base<String> {
    @Override
    public void accept(String value) {
        System.out.println(value);
    }
}
~~~

Compiler sẽ tự tạo phương thức cầu nối khi cần thiết.

### 13.4. Không thể overload chỉ bằng đối số generic khác nhau

~~~java
import java.util.List;

class Example {
    // Không thể khai báo đồng thời hai phương thức dưới đây:
    //
    // void print(List<String> values) { }
    // void print(List<Integer> values) { }
}
~~~

Cả hai overload đều bị erasure thành `print(List)`, dẫn đến trùng chữ ký ở cấp runtime. Đây là vấn đề **name clash do erasure**, nhưng không phải trường hợp compiler có thể giải quyết bằng bridge. Nếu hành vi khác nhau, hãy chọn tên phương thức khác hoặc thiết kế một API có hợp đồng generic chung.

## 14. Bridge trong những API Java đang dùng hằng ngày

### 14.1. `Comparable<T>`

`Comparable<T>` được sử dụng để thể hiện thứ tự tự nhiên của một kiểu. Một lớp triển khai `Comparable<Task>` thường viết `compareTo(Task)`, trong khi chữ ký generic `Comparable<T>.compareTo(T)` sau erasure nhận `Object`.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

final class Task implements Comparable<Task> {
    private final String id;
    private final int priority;

    Task(String id, int priority) {
        this.id = id;
        this.priority = priority;
    }

    @Override
    public int compareTo(Task other) {
        return Integer.compare(priority, other.priority);
    }

    @Override
    public String toString() {
        return id + ":" + priority;
    }

    static void demo() {
        List<Task> tasks = new ArrayList<>();
        tasks.add(new Task("B", 2));
        tasks.add(new Task("A", 1));

        Collections.sort(tasks);
        System.out.println(tasks); // [A:1, B:2]
    }
}
~~~

`Integer.compare` được bổ sung ở Java 7; generics, `Comparable<T>` và cơ chế bridge vẫn là những nền tảng Java 5 được dùng trong mã hiện đại.

Về nguyên tắc, compiler có thể sinh bridge `compareTo(Object)` để chuyển lời gọi trên interface `Comparable` sang `compareTo(Task)`. Mã ứng dụng chỉ cần viết **`compareTo(Task)`** và duy trì hợp đồng so sánh nhất quán, chẳng hạn tính bắc cầu và việc trả kết quả đúng dấu.

### 14.2. `Comparator<T>`

Một lớp triển khai `Comparator<String>` cũng có thể dẫn đến bridge vì phương thức `compare(String, String)` chuyên biệt so với descriptor `compare(Object, Object)` sau erasure:

~~~java
import java.util.Comparator;

final class StringLengthComparator implements Comparator<String> {
    @Override
    public int compare(String left, String right) {
        return Integer.compare(left.length(), right.length());
    }
}
~~~

Trong Java hiện đại, có thể thay lớp nhỏ đó bằng lambda:

~~~java
Comparator<String> byLength =
        (left, right) -> Integer.compare(left.length(), right.length());
~~~

Lambda được giới thiệu ở Java 8. Nó không thay đổi ý nghĩa của `Comparator<String>` hay quy tắc type erasure: API generic vẫn được kiểm tra kiểu và chạy theo hợp đồng JVM tương ứng.

### 14.3. Interface tự xây cho nghiệp vụ

~~~java
interface Serializer<T> {
    byte[] serialize(T value);
}

final class TextSerializer implements Serializer<String> {
    @Override
    public byte[] serialize(String value) {
        return value.getBytes(java.nio.charset.StandardCharsets.UTF_8);
    }
}
~~~

Phương thức `serialize(T)` của interface sau erasure có descriptor nhận `Object`. Phương thức `serialize(String)` của lớp con nhận `String`. Compiler tạo bridge thích hợp để lời gọi qua `Serializer<String>` vẫn tới đúng `TextSerializer.serialize(String)`.

`StandardCharsets.UTF_8` có từ Java 7. Đây là một API mã hóa ký tự phổ biến hiện nay; phương thức `getBytes(Charset)` và ràng buộc generic không phụ thuộc vào việc lập trình viên thao tác trực tiếp với bridge.

## 15. Type erasure và tính tương thích nhị phân

Một động lực quan trọng của erasure là hỗ trợ **tương thích giữa mã Java đã tồn tại với mã được tham số hóa bằng generics**. Các API collection cũ như `List` và `Map` có thể bổ sung tham số kiểu mà vẫn giữ nhiều descriptor runtime tương thích với cách gọi trước đó.

Tuy nhiên, khi chuyên biệt hóa generic trong lớp con, cần duy trì hành vi override:

~~~text
Nguồn Java:
    class Parent<T> { void put(T value) }
    class Child extends Parent<String> { void put(String value) }

Sau erasure:
    Parent.put(Object)
    Child.put(String)

Compiler tạo bridge:
    Child.put(Object) -> Child.put(String)
~~~

Lời gọi theo descriptor của phương thức lớp cha vẫn được dispatch đến lớp con. Đây chính là vai trò của bridge trong việc duy trì **đa hình nguồn** qua các giới hạn của JVM và erasure.

Không nên suy rộng rằng type erasure đảm bảo **mọi** thay đổi API đều tương thích nhị phân. Nếu xóa hoặc đổi tên phương thức, thay đổi descriptor không tương thích, sửa hierachy theo cách phá hợp đồng, hoặc thay đổi behavior, chương trình đã biên dịch vẫn có thể cần biên dịch lại hoặc gặp lỗi liên kết. Bridge chỉ giải quyết nhóm tình huống mà compiler có thể tạo chuyển tiếp hợp lệ.

## 16. Bridge method ảnh hưởng gì đến reflection và framework?

Framework sử dụng reflection để tìm phương thức, annotation, handler, endpoint, bộ chuyển đổi dữ liệu hoặc quy tắc proxy có thể gặp phương thức bridge.

Giả sử công cụ liệt kê phương thức của `TextSerializer`:

~~~java
import java.lang.reflect.Method;

for (Method method : TextSerializer.class.getDeclaredMethods()) {
    if (!method.isBridge()) {
        System.out.println("Source-level method: " + method.getName());
    }
}
~~~

Nếu mục tiêu là liệt kê những phương thức do người lập trình khai báo, có thể loại bridge khỏi danh sách. Nhưng một framework thực sự **xử lý override** có thể cần xác định bridge tương ứng với phương thức typed để chọn đúng metadata và hành vi gọi.

Các lưu ý thực tế:

1. **Đừng giả định số lượng method bằng số khai báo trong source.** Reflection có thể trả về thêm bridge.
2. **Đừng phụ thuộc thứ tự `getDeclaredMethods()`.** Thứ tự không bảo đảm.
3. **Phân biệt bridge với synthetic khác.** `isSynthetic()` đúng không nhất thiết `isBridge()` đúng.
4. **Tìm phương thức logic, không chỉ tên.** So sánh tên, tham số, kiểu trả về, superclass/interface và `isBridge()` khi cần.
5. **Xử lý annotation có ý thức.** Không nên mặc định rằng mọi trình biên dịch và mọi framework biểu diễn hoặc sao chép annotation giữa phương thức typed và bridge theo cùng một cách. Khi viết thư viện reflection, hãy kiểm tra chính xác phương thức nguồn và cách framework ánh xạ bridge.
6. **Không gọi bridge bằng tay để thay thế API typed.** Các lời gọi thường qua kiểu/giao diện đã khai báo giúp compiler bảo vệ hợp đồng tốt hơn.

Đây vẫn là kiến thức thiết thực trong các hệ thống Java hiện đại sử dụng serialization, dependency injection, proxy, ORM, framework web hoặc thư viện xử lý annotation.

## 17. Khi gặp lỗi runtime liên quan bridge, kiểm tra điều gì?

Một stack trace có thể hiển thị `ClassCastException` ở phương thức do compiler sinh của lớp con, làm người đọc tưởng chương trình đã gọi một phương thức không tồn tại trong source.

Ví dụ:

~~~java
interface Converter<T> {
    T convert(T value);
}

final class IntegerConverter implements Converter<Integer> {
    @Override
    public Integer convert(Integer value) {
        return value + 1;
    }
}

class UseConverter {
    @SuppressWarnings({"rawtypes", "unchecked"})
    static void unsafeCall() {
        Converter raw = new IntegerConverter();
        raw.convert("not an integer"); // Lỗi runtime từ bridge cast.
    }
}
~~~

`@SuppressWarnings` trong ví dụ chỉ nhằm thể hiện rằng một chương trình **có thể cố tình bỏ qua cảnh báo**; nó **không** làm thao tác an toàn. Trong mã thật nên tránh cách gọi này.

Một trình tự chẩn đoán phù hợp:

1. **Kiểm tra kiểu thực tế của đối tượng.** Đối tượng nào đang được gọi? Nó triển khai generic interface/lớp cha nào?
2. **Kiểm tra kiểu tham chiếu tại nơi gọi.** Có dùng raw type, ép kiểu unchecked, generic bị khai báo quá rộng hoặc reflection không?
3. **Đối chiếu kiểu tham số.** Phương thức lớp cha sau erasure nhận `Object`/`Number` nhưng phần cài đặt lớp con thật sự yêu cầu kiểu nào?
4. **Quan sát method flags nếu cần.** Dùng `Method.isBridge()` hoặc `javap` để xác nhận phương thức gây lỗi do compiler sinh.
5. **Sửa lỗi tại nguồn.** Trả lại hợp đồng generics và dữ liệu đúng kiểu; không xóa bridge hay thêm bản overload `Object` nhằm che lỗi.
6. **Giữ test tập trung vào API typed.** Nếu phải hỗ trợ tích hợp mã raw/legacy, hãy đặt ranh giới chuyển đổi rõ ràng và xác thực kiểu trước khi gọi lõi nghiệp vụ.

Trong rất nhiều ứng dụng, lập trình viên không cần để ý bridge. Kiến thức này trở nên quan trọng khi phân tích bytecode, reflection, tương thích binary hoặc lỗi do dữ liệu không tuân thủ generic.

## 18. Những ngộ nhận thường gặp

| Ngộ nhận | Điều đúng |
|---|---|
| “Generics bị xóa nên overriding generic không thể hoạt động.” | Compiler tạo bridge khi descriptor khác nhau để giữ dynamic dispatch đúng. |
| “Bridge method là phương thức phải tự viết.” | Thông thường `javac` tự tạo; tác giả chỉ viết override đúng kiểu. |
| “Bridge chỉ xuất hiện với `List` hoặc collection.” | Nó xuất hiện với class/interface generic bất kỳ và cả một số ghi đè trả kiểu covariant. |
| “Mọi phương thức generic đều có bridge.” | Chỉ khi có nhu cầu bảo toàn hợp đồng override/descriptor tương ứng. |
| “Bridge là overload do tác giả viết.” | Nó là method do compiler sinh, thường đánh dấu `ACC_BRIDGE`/`ACC_SYNTHETIC`. |
| “Nếu bridge ném `ClassCastException` thì compiler bị lỗi.” | Thường do raw type, dữ liệu sai hợp đồng hoặc thao tác không an toàn; phép cast bảo vệ implementation typed. |
| “`getDeclaredMethods()` chỉ trả phương thức có trong source.” | Có thể gồm method bridge/synthetic do compiler sinh. |
| “`@Override` không quan trọng vì bridge sẽ tự tìm đúng method.” | `@Override` giúp compiler bắt lỗi khi định viết override nhưng khai báo không đúng. |
| “`isSynthetic()` và `isBridge()` đồng nghĩa.” | Bridge thường synthetic, nhưng synthetic còn bao gồm các method do compiler sinh vì lý do khác. |
| “Có thể giải quyết name clash bằng overload `Object`.” | Một số overload xung đột sau erasure bị compiler từ chối; cần sửa thiết kế/chữ ký. |
| “Generics luôn biết `T` chính xác ở runtime.” | Type erasure loại bỏ nhiều thông tin kiểu runtime; compiler và metadata mang phần lớn hợp đồng. |

## 19. Ví dụ tổng hợp: từ interface generic đến bridge và reflection

Ví dụ sau kết hợp triển khai generic, gọi qua interface typed, so sánh với raw type và quan sát bridge:

~~~java
import java.lang.reflect.Method;

public class BridgeWalkthrough {

    interface Formatter<T> {
        String format(T value);
    }

    static final class PriceFormatter implements Formatter<Integer> {
        @Override
        public String format(Integer value) {
            return "Giá: " + value;
        }
    }

    public static void main(String[] args) {
        Formatter<Integer> typed = new PriceFormatter();

        // Lời gọi an toàn. Type checking áp dụng ở nơi gọi.
        String price = typed.format(120);
        System.out.println(price); // Giá: 120

        // Có thể quan sát hai method cùng tên trong class:
        for (Method method : PriceFormatter.class.getDeclaredMethods()) {
            if (method.getName().equals("format")) {
                System.out.printf(
                        "%s, bridge=%s, synthetic=%s%n",
                        method.toGenericString(),
                        method.isBridge(),
                        method.isSynthetic()
                );
            }
        }

        // Thử riêng để thấy hậu quả của raw type:
        try {
            runUnsafeExample(typed);
        } catch (ClassCastException exception) {
            System.out.println("Raw call đã truyền sai kiểu");
        }
    }

    @SuppressWarnings({"rawtypes", "unchecked"})
    private static void runUnsafeExample(Formatter<Integer> typed) {
        Formatter raw = typed;
        raw.format("wrong"); // Bridge ép String sang Integer -> lỗi.
    }
}
~~~

Ở `Formatter<T>`, phương thức `format(T)` sau erasure có descriptor nhận `Object` và trả `String`. Ở `PriceFormatter`, phương thức do tác giả viết nhận `Integer`, trả `String`. Compiler cần bridge nhận `Object`, ép thành `Integer` rồi gọi `format(Integer)`. Kiểu trả về ở hai phương thức đều là `String`, nên sự khác biệt ở đây nằm tại **kiểu tham số**.

Điều có thể thấy khi chạy:

- Lời gọi typed in ra `Giá: 120`.
- Reflection tìm được phương thức do tác giả khai báo và bridge (thứ tự không cố định).
- Lời gọi raw cố tình truyền `String` không tương thích sẽ bị bridge chặn bằng `ClassCastException`.
- Hệ thống vẫn hoạt động bình thường khi dùng API generic đúng kiểu; không cần viết bridge thủ công.

Đây là ứng dụng trực tiếp của kiến thức Java 5 trong Java hiện đại: **cùng một lớp generic** có thể tham gia API đa hình, được compiler kiểm tra tại nguồn và vẫn có điểm vào runtime tương thích với JVM.

## 20. Bài tập vận dụng

### Bài tập 1 — Xác định bridge trong kế thừa

Cho đoạn code:

~~~java
class Store<T> {
    public void save(T item) {
        System.out.println(item);
    }
}

final class StringStore extends Store<String> {
    @Override
    public void save(String item) {
        System.out.println("StringStore: " + item);
    }
}
~~~

Hãy:

1. Viết descriptor của `Store.save(T)` sau erasure.
2. Viết descriptor của `StringStore.save(String)`.
3. Dự đoán bridge mà compiler cần tạo.
4. Giải thích luồng gọi nếu dùng `Store<String> store = new StringStore(); store.save("A");`.
5. Cho biết điều gì có thể xảy ra nếu ép tham chiếu thành raw `Store` rồi truyền `Integer`.

### Bài tập 2 — Kiểu trả về và bridge

Cho interface:

~~~java
interface Provider<T> {
    T provide();
}

final class MessageProvider implements Provider<String> {
    @Override
    public String provide() {
        return "ok";
    }
}
~~~

Hãy xác định bridge của `provide`, chỉ ra descriptor hai phiên bản trong class file và giải thích vì sao Java source không cho phép tự viết đồng thời `String provide()` và `Object provide()`.

### Bài tập 3 — Giới hạn trên

Viết `Validator<T extends Number>` có phương thức `boolean valid(T input)` và lớp `PositiveIntegerValidator implements Validator<Integer>`. Dự đoán kiểu tham số của bridge: `Object`, `Number` hay `Integer`? Giải thích dựa trên erasure của bound.

### Bài tập 4 — Chẩn đoán *name clash*

Cho:

~~~java
class GenericBase<T> {
    void accept(T value) { }
}

class StringChild extends GenericBase<String> {
    // void accept(Object value) { }
}
~~~

Vì sao mở comment ở phương thức lớp con có thể gây lỗi biên dịch? Sửa thành một override đúng bằng `@Override`, không dùng ép kiểu unchecked.

### Bài tập 5 — Reflection

Viết chương trình duyệt `getDeclaredMethods()` của `StringChild` sau khi sửa. In ra `toGenericString()`, `isBridge()` và `isSynthetic()`. So sánh phương thức do tác giả khai báo và phương thức compiler sinh. Đừng giả định thứ tự method trả về.

### Bài tập 6 — Tìm trường hợp không cần bridge

Viết lớp `GenericChild<T> extends GenericBase<T>` và ghi đè `accept(T)`. Giải thích vì sao phương thức của hai lớp có thể cùng descriptor sau erasure và compiler không cần tạo bridge kiểu `accept(Object)` thứ hai.

### Bài tập 7 — Quan hệ với API chuẩn

Tạo `Task implements Comparable<Task>` và phương thức `compareTo(Task)`. Dùng `Collections.sort` để sắp xếp `List<Task>`. Sau đó kiểm tra bằng reflection xem `Task` có method `compareTo(Object)` do compiler sinh hay không. Giải thích vai trò của nó.

## 21. Tự kiểm tra

1. Type erasure chuyển `T` không có bound thành kiểu nào?
2. Khi `T extends Number`, erasure của `T` thường dùng kiểu nào?
3. Vì sao `Node<Integer>.setData(Integer)` trong mã nguồn tương ứng với descriptor nhận `Object` ở định nghĩa `Node<T>`?
4. Compiler tạo bridge để giữ ngữ nghĩa nào của Java?
5. Bridge method khác một overload do tác giả viết như thế nào?
6. `Method.isBridge()` giúp ích gì trong công cụ reflection?
7. Vì sao gọi một generic API qua raw type có thể gây `ClassCastException` trong bridge?
8. Có phải mọi lớp con ghi đè phương thức generic đều cần bridge không?
9. Covariant return có liên quan gì đến bridge method?
10. Vì sao hai overload `print(List<String>)` và `print(List<Integer>)` không thể cùng tồn tại?
11. Có nên tự khai báo bridge hoặc dựa vào thứ tự `getDeclaredMethods()` khi xây framework không?
12. Khi debug một bridge method, phải kiểm tra hợp đồng kiểu ở đâu trước tiên?

## 22. Ghi nhớ

**Bridge method là mảnh ghép giúp Java duy trì đa hình sau type erasure.** Một lớp con có thể ghi đè phương thức generic bằng kiểu cụ thể trong source, nhưng JVM vẫn cần thấy descriptor tương thích với phương thức của supertype. Compiler tạo một phương thức **cầu nối** để nhận lời gọi theo descriptor đã erasure, thực hiện ép kiểu cần thiết và chuyển tiếp đến phương thức chuyên biệt.

Ba điểm cần giữ cùng nhau khi đọc mã Java:

1. **Generics kiểm tra hợp đồng ở thời điểm biên dịch.** Đối số kiểu giúp ngăn dữ liệu sai kiểu đi vào API.
2. **Type erasure định hình descriptor ở runtime.** Biến kiểu thường bị xóa về `Object` hoặc bound đầu tiên; JVM không tạo class mới cho mỗi `T`.
3. **Bridge method giữ hành vi overriding và dynamic dispatch.** Nó do compiler sinh, có thể thấy qua reflection/bytecode, và đôi khi phát hiện giá trị sai kiểu được truyền từ raw type bằng `ClassCastException`.

Đối với code ứng dụng ngày nay, hãy viết `@Override` chính xác, sử dụng generics thay raw type và để compiler quản lý bridge. Đối với công việc framework, reflection hoặc bytecode, hiểu bridge giúp phân biệt phương thức nguồn với phương thức synthetic, đọc lỗi đúng nguyên nhân và duy trì hợp đồng API khi kế thừa từ các kiểu generic.


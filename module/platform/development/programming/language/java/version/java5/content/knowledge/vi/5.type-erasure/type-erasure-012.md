# Phân biệt thông tin kiểu của đối tượng với chữ ký generic được lưu trong class file

## 1. Hai phát biểu tưởng mâu thuẫn nhưng đều đúng

Trong Java 5, generics được đưa vào để lập trình viên viết mã tái sử dụng và có **kiểm tra kiểu tại thời điểm biên dịch**. Cơ chế triển khai chủ đạo của Java là **type erasure** (xóa kiểu). Điều này dẫn đến hai thực tế rất dễ gây nhầm lẫn:

- Một đối tượng `ArrayList<String>` không tự mang “nhãn `String`” để JVM có thể kiểm tra kiểu mọi phần tử của nó tại runtime.
- Class file được trình biên dịch Java tạo ra **vẫn có thể chứa thông tin khai báo generic**, chẳng hạn trường `List<String> names` hoặc lớp `StringList extends ArrayList<String>`. Reflection có API để đọc những khai báo này.

Hai ý trên nói về **hai thứ khác nhau**: đối tượng hiện có trong bộ nhớ và metadata mô tả kiểu đã được khai báo trong mã nguồn.

Ví dụ:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<>();
List<Integer> scores = new ArrayList<>();

System.out.println(names.getClass() == scores.getClass()); // true
```

Hai biến có **kiểu tĩnh** khác nhau (`List<String>` và `List<Integer>`), nhưng hai đối tượng đều có **lớp runtime** là `java.util.ArrayList`. Java không tạo riêng một lớp runtime `ArrayList<String>` và một lớp `ArrayList<Integer>`.

Tuy vậy, nếu một lớp khai báo trường `List<String> names`, JVM có thể tải class file có ghi lại `String` trong *chữ ký generic* của trường đó. Thông tin này thuộc **khai báo của lớp**, không phải một thuộc tính được gắn riêng lên từng đối tượng `ArrayList`.

### Mục tiêu sau bài học

1. Phân biệt kiểu tĩnh, lớp runtime và chữ ký generic trong class file.
2. Giải thích vai trò của **descriptor** và thuộc tính **`Signature`** trong bytecode Java.
3. Dùng Reflection đọc khai báo kiểu qua `Field`, `Method` và quan hệ kế thừa generic.
4. Hiểu giới hạn của `getClass()`, `instanceof` và ép kiểu đối với `List<String>`.
5. Biết khi nào cần `Class<T>` hoặc một đối tượng `Type` để truyền thông tin kiểu cho thư viện.
6. Tránh suy luận sai rằng khai báo generic trong class file đồng nghĩa với việc phần tử dữ liệu đã được xác thực tại runtime.

## 2. Ba tầng thông tin kiểu phải phân biệt

| Tầng | Ví dụ | Thuộc về đâu? | Kiểm tra / khai thác bằng gì? |
| --- | --- | --- | --- |
| **Kiểu tĩnh ở mã nguồn** | `List<String> names` | Khai báo và biểu thức trong chương trình | Trình biên dịch Java kiểm tra phép gán, lời gọi, kiểu trả về. |
| **Lớp runtime của đối tượng** | Đối tượng cụ thể là `ArrayList` | Đối tượng đang tồn tại trên heap | `obj.getClass()`, `instanceof ArrayList`, `Class<?>`. |
| **Chữ ký generic của khai báo** | Trường khai báo `List<String>`; lớp khai báo `extends ArrayList<String>` | Metadata của field/method/class trong class file | `getGenericType()`, `getGenericReturnType()`, `getGenericSuperclass()` và các API Reflection khác. |

Một ví dụ minh họa:

```java
class ContactBook {
    List<String> names = new ArrayList<>();
}

ContactBook book = new ContactBook();
System.out.println(book.names.getClass()); // class java.util.ArrayList
```

Khi truy cập `book.names.getClass()`, ta hỏi **đối tượng được lưu trong trường đang là lớp gì**. Nếu dùng Reflection với `ContactBook.class.getDeclaredField("names").getGenericType()`, ta hỏi **trường `names` đã được khai báo kiểu gì**. Hai phép hỏi có thể cho thông tin khác nhau mà vẫn hoàn toàn đúng.

Đặc biệt, một biến có thể được gán một implementation khác:

```java
List<String> names = new java.util.LinkedList<>();
System.out.println(names.getClass()); // class java.util.LinkedList
```

Kiểu tĩnh `List<String>` không đổi; lớp runtime được phản ánh bởi `getClass()` thay đổi theo đối tượng cụ thể.

## 3. Type erasure làm gì với mã generic?

Trong Java, một khai báo như:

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
```

cho phép người gọi viết:

```java
Box<String> title = new Box<>("Java");
Box<Integer> count = new Box<>(10);
```

Tại thời điểm biên dịch, `Box<String>` chỉ cho phép thao tác phù hợp với `String`; `Box<Integer>` phù hợp với `Integer`. Nhưng trong bytecode, nếu `T` không có giới hạn, những vị trí dùng `T` thường được **xóa về `Object`**.

Mô hình khái niệm:

```java
// Minh họa kết quả xóa kiểu; không phải mã Java được dùng để khai báo
final class Box {
    private final Object value;

    Box(Object value) {
        this.value = value;
    }

    Object get() {
        return value;
    }
}
```

Trình biên dịch chèn phép chuyển kiểu cần thiết ở các vị trí sử dụng kết quả, ví dụ khi gán giá trị trả về cho `String`. Cơ chế xóa kiểu giúp mã generic và mã trước Java 5 tương tác ở mức bytecode trong nhiều trường hợp.

### Giới hạn có tên làm thay đổi kiểu sau erasure

Nếu tham số kiểu có giới hạn trên:

```java
class NumericBox<T extends Number> {
    private final T value;

    NumericBox(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}
```

thì `T` được xóa về **giới hạn đầu tiên**, ở đây là `Number`, thay vì `Object`:

```java
// Ý tưởng sau erasure
class NumericBox {
    private final Number value;
    Number get() { return value; }
}
```

Nếu có nhiều ràng buộc, thứ tự các giới hạn có ý nghĩa đối với erasure: giới hạn đầu tiên quyết định kiểu xóa của biến kiểu. Trong ví dụ có lớp và giao diện, lớp phải đứng trước giao diện trong danh sách giới hạn.

**Kết luận ở tầng runtime:** hai đối tượng `Box<String>` và `Box<Integer>` cùng được tạo từ một khai báo lớp `Box`. Kiểu đối số `String` hoặc `Integer` không tự trở thành một trường bí mật gắn vào từng instance của `Box`.

## 4. Descriptor và `Signature` trong class file phục vụ hai mục đích khác nhau

Để hiểu vì sao Reflection vẫn đọc được một số kiểu generic, cần biết class file có thể lưu **hai dạng thông tin mô tả kiểu**.

### 4.1. Descriptor: kiểu JVM cần để xác định trường và phương thức

*Field descriptor* và *method descriptor* biểu diễn kiểu theo quy tắc bytecode JVM. Descriptor dùng để mô tả các kiểu ở dạng đã xóa khi cần; ký pháp này **không chứa các đối số generic như `<String>`**.

Ví dụ:

```java
class Directory {
    List<String> names;

    List<String> getNames() {
        return names;
    }
}
```

Các descriptor có thể được hình dung như sau:

```text
Trường names:
  descriptor: Ljava/util/List;

Phương thức getNames():
  descriptor: ()Ljava/util/List;
```

Với descriptor, phương thức trả về một `java.util.List`; thông tin phần tử `String` không nằm trong ký pháp descriptor.

### 4.2. `Signature`: thông tin generic khai báo được lưu thêm

Trình biên dịch Java có thể ghi thuộc tính `Signature` ở những vị trí khai báo generic, ví dụ:

```text
Trường names:
  Signature: Ljava/util/List<Ljava/lang/String;>;

Phương thức getNames():
  Signature: ()Ljava/util/List<Ljava/lang/String;>;
```

Đây là cú pháp chữ ký generic ở mức class file. Phần `Ljava/lang/String;` bên trong cặp `<...>` mô tả **đối số kiểu đã khai báo**. Không nên nhầm nó với trường dữ liệu trong mỗi đối tượng danh sách.

| Đặc tính | Descriptor | Thuộc tính `Signature` |
| --- | --- | --- |
| Mục đích chính | Mô tả loại trường, tham số và kết quả theo biểu diễn JVM | Ghi lại cấu trúc generic của khai báo |
| `List<String>` thường được biểu diễn | `Ljava/util/List;` | `Ljava/util/List<Ljava/lang/String;>;` |
| Có giữ đối số kiểu `String`? | Không | Có thể có, với khai báo tương ứng |
| Có tự kiểm tra phần tử của đối tượng tại runtime? | Không | Không |
| Reflection generic đọc từ đâu? | API kiểu thông thường trả kiểu erasure | API `getGeneric...` khai thác metadata generic khi có |

Thuộc tính `Signature` **không phải một cơ chế mà JVM dùng để thực thi kiểm tra kiểu phần tử cho mọi collection**. Nó là metadata bổ sung cho công cụ và thư viện đọc kiểu khai báo. Theo định dạng class file, đây là thuộc tính có thể xuất hiện ở class, field hoặc method cần mô tả cấu trúc generic; không nên giả định mọi class file từ mọi nguồn đều có đủ metadata.

### 4.3. Minh họa với `javap`

Có thể khảo sát một class Java đã biên dịch bằng công cụ JDK:

```bash
javap -v Directory
```

Trong kết quả, dòng `descriptor` và `Signature`, nếu có, giúp phân biệt **kiểu JVM sử dụng** với **cấu trúc generic của khai báo**. Khi thấy một field có `Signature: Ljava/util/List<Ljava/lang/String;>;`, điều đó chỉ xác nhận lời khai báo field, không chứng minh một đối tượng được gán vào field luôn chỉ chứa chuỗi trong mọi tình huống.

## 5. Reflection: đọc kiểu khai báo của field và method

Các API Reflection Java cho phép hỏi cả kiểu đã xóa và kiểu generic khai báo.

```java
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Type;
import java.util.List;

class RepositoryView {
    List<String> labels;

    List<String> loadLabels() {
        return labels;
    }
}

Field field = RepositoryView.class.getDeclaredField("labels");
System.out.println(field.getType().getTypeName());
// java.util.List

System.out.println(field.getGenericType().getTypeName());
// java.util.List<java.lang.String>

Method method = RepositoryView.class.getDeclaredMethod("loadLabels");
System.out.println(method.getReturnType().getTypeName());
// java.util.List

System.out.println(method.getGenericReturnType().getTypeName());
// java.util.List<java.lang.String>
```

**Phân biệt:**

- `Field.getType()` trả về `Class<?>` của loại field theo erasure; ở đây là `List.class`.
- `Field.getGenericType()` trả về `Type` mô tả khai báo generic; ở đây là cấu trúc `List<String>`.
- `Method.getReturnType()` phản ánh kiểu trả về theo erasure.
- `Method.getGenericReturnType()` cho biết kiểu trả về generic đã khai báo, nếu metadata phù hợp có mặt.

Khi xem các **tham số của phương thức**, có cặp API tương tự:

```java
Method m = SomeClass.class.getDeclaredMethod("process", List.class);
Class<?>[] rawParams = m.getParameterTypes();
Type[] genericParams = m.getGenericParameterTypes();
```

Ví dụ này giả định `SomeClass` có phương thức `process(List<...>)`. Khi tìm phương thức bằng `getDeclaredMethod`, ta truyền `List.class` vì định danh phương thức ở tầng Reflection thông thường dựa trên kiểu tham số sau erasure, không truyền được biểu thức `List<String>.class`.

**Không thể suy ra nội dung dữ liệu** từ `getGenericType()`: Reflection đọc được loại được **khai báo cho trường**, dù trường hiện đang bằng `null`, chứa một collection rỗng, hoặc trỏ tới đối tượng có dữ liệu đã bị làm bẩn kiểu qua mã không an toàn.

## 6. `Type`: mô hình hóa nhiều dạng khai báo generic

Không phải kết quả `getGenericType()` nào cũng là `Class<?>`. Reflection sử dụng giao diện `java.lang.reflect.Type` để mô tả nhiều loại khai báo.

| Kiểu Reflection | Khai báo tương ứng | Ý nghĩa |
| --- | --- | --- |
| `Class<?>` | `String`, `int`, `String[]`, `List` | Một kiểu lớp, kiểu nguyên thủy hoặc kiểu mảng ở dạng có thể biểu diễn bằng `Class`. |
| `ParameterizedType` | `List<String>`, `Map<String, Integer>` | Kiểu có đối số generic cụ thể trong khai báo. |
| `TypeVariable<?>` | `T` trong `class Box<T>` | Biến kiểu khai báo bởi class hoặc method, có thể có giới hạn. |
| `WildcardType` | `?`, `? extends Number`, `? super Integer` | Kiểu wildcard cùng các giới hạn trên/dưới. |
| `GenericArrayType` | `T[]`, `List<String>[]` trong một chữ ký phù hợp | Kiểu mảng có thành phần là kiểu generic không thể biểu diễn trọn vẹn chỉ bằng `Class<?>`. |

Ví dụ trường phức tạp:

```java
import java.util.List;
import java.util.Map;

class Metrics {
    Map<String, List<Integer>> counts;
}
```

Nếu dùng:

```java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

Type declared = Metrics.class
        .getDeclaredField("counts")
        .getGenericType();

if (declared instanceof ParameterizedType) {
    ParameterizedType mapType = (ParameterizedType) declared;
    Type[] args = mapType.getActualTypeArguments();

    System.out.println(mapType.getRawType().getTypeName());
    // java.util.Map

    System.out.println(args[0].getTypeName());
    // java.lang.String

    System.out.println(args[1].getTypeName());
    // java.util.List<java.lang.Integer>
}
```

Đối số thứ hai của `Map` lại là một `ParameterizedType` khác. Khi xử lý kiểu lồng nhau, thư viện có thể duyệt nhiều cấp cấu trúc `Type`, thay vì giả định `getGenericType()` luôn trả về một `Class`.

### `TypeVariable` vẫn là biến kiểu, không phải kiểu cụ thể được suy ra từ object

```java
class Holder<T extends Number> {
    T value;
}
```

Reflection trên **khai báo class** cho biết:

```java
Field f = Holder.class.getDeclaredField("value");

System.out.println(f.getType().getTypeName());
// java.lang.Number  (erasure của T)

System.out.println(f.getGenericType().getTypeName());
// T  (biến kiểu trong khai báo Holder<T>)
```

Nếu người gọi tạo `new Holder<Integer>()`, `f.getGenericType()` vẫn là biến kiểu `T`. Bản thân `Field` không biết instance đó được khai báo với `Integer` ở một biến cục bộ nào. Để giải các biến kiểu theo ngữ cảnh một lớp con cụ thể, ta cần thêm thông tin từ **quan hệ kiểu được khai báo** ở lớp con hoặc một `Type` được truyền tường minh.

## 7. `getClass()` không đọc được đối số generic từ instance

Nhìn lại hai biến:

```java
ArrayList<String> names = new ArrayList<>();
ArrayList<Integer> ages = new ArrayList<>();

Class<?> namesClass = names.getClass();
Class<?> agesClass = ages.getClass();

System.out.println(namesClass == agesClass); // true
System.out.println(namesClass.getName());    // java.util.ArrayList
```

`getClass()` phản ánh **implementation runtime**. Các đối số kiểu ở biến nguồn không tạo ra các giá trị `Class` riêng biệt tương ứng:

```java
// Không có cú pháp class literal như sau:
// List<String>.class

Class<?> rawListClass = List.class; // Hợp lệ
```

Hơn nữa, khi một method nhận một đối tượng `List<?>`, không thể dùng `getClass()` để chứng minh rằng nó là `List<String>`. Phương thức chỉ biết đây là một đối tượng implement `List` và có thể kiểm tra phần tử ở runtime bằng thao tác riêng nếu thực sự cần.

### `instanceof` chỉ kiểm tra được kiểu reifiable ở đây

```java
Object input = new ArrayList<String>();

System.out.println(input instanceof List<?>); // true
System.out.println(input instanceof List);    // true, nhưng là raw type

// input instanceof List<String> // Không hợp lệ
```

`List<?>` có thể dùng với `instanceof` vì đây là dạng *reifiable* cho mục đích kiểm tra lớp runtime. `List<String>` nói chung không phải *reifiable*: thông tin `String` trong đối số generic không có sẵn để JVM kiểm tra cho một đối tượng danh sách bất kỳ.

Kết quả `true` với `instanceof List<?>` **không phải** chứng nhận các phần tử bên trong đều là `String`, `Integer` hay kiểu nào khác.

## 8. Vì sao lớp con cố định đối số generic có thể được Reflection nhận ra?

So sánh hai cách tạo đối tượng sau:

```java
ArrayList<String> direct = new ArrayList<>();

class StringList extends ArrayList<String> { }
StringList specializedSubclass = new StringList();
```

Trong trường hợp đầu, lớp runtime chỉ là `ArrayList`. Trong trường hợp thứ hai, lớp runtime là `StringList`; **khai báo của class `StringList`** chứa thông tin nó kế thừa `ArrayList<String>`.

```java
import java.lang.reflect.Type;

Type genericParent = StringList.class.getGenericSuperclass();
System.out.println(genericParent.getTypeName());
// java.util.ArrayList<java.lang.String>
```

Thông tin `String` được lấy từ **chữ ký generic của quan hệ kế thừa trên class `StringList`**, không phải suy ra bằng cách quét các phần tử trong `specializedSubclass`.

Ví dụ phản chứng: ngay cả một `StringList` rỗng cũng cho Reflection biết rằng lớp này được khai báo kế thừa `ArrayList<String>`. Ngược lại, `ArrayList` chứa rất nhiều chuỗi cũng không tự ghi lại rằng đối số generic của biến nguồn là `String`.

### Phân biệt `getSuperclass()` và `getGenericSuperclass()`

```java
System.out.println(StringList.class.getSuperclass().getTypeName());
// java.util.ArrayList

System.out.println(StringList.class.getGenericSuperclass().getTypeName());
// java.util.ArrayList<java.lang.String>
```

Các interface generic cũng có sự phân biệt tương tự qua `getInterfaces()` và `getGenericInterfaces()`.

Thông tin ở một subclass mang đối số cụ thể có thể hữu ích cho thư viện và framework. Tuy nhiên, từ `ArrayList<String> direct` thông thường không thể suy ra đối số kiểu bằng cách hỏi generic superclass của `ArrayList.class`: kết quả phản ánh **khai báo generic của chính `ArrayList`**, không phải kiểu đã được chọn tại biến `direct`.

## 9. `Class<T>` và `Type`: truyền thông tin kiểu khi runtime thật sự cần

Khi công việc cần kiểm tra hoặc chuyển đổi **dữ liệu đến từ bên ngoài**, chỉ dựa vào generics ở mã nguồn là chưa đủ. Thiết kế API thường cần thông tin kiểu được truyền vào một cách **tường minh**.

### 9.1. `Class<T>` phù hợp cho kiểu có thể biểu diễn bằng class literal

```java
import java.util.Objects;

static <T> T requireType(Object value, Class<T> expectedType) {
    Objects.requireNonNull(expectedType, "expectedType");
    return expectedType.cast(value);
}

Object input = "Java 5";
String text = requireType(input, String.class);
System.out.println(text); // Java 5
```

`String.class` cho phương thức biết lớp cần kiểm tra; `Class.cast` thực hiện phép kiểm tra lớp ở runtime và ném `ClassCastException` nếu đối tượng khác kiểu yêu cầu. `Class.cast(null)` trả về `null`: nếu không chấp nhận `null`, cần kiểm tra thêm.

Với generic có đối số kiểu:

```java
Class<?> listClass = List.class;
// Class<List<String>> exact = List<String>.class; // Không hợp lệ
```

`List.class` chỉ là đối tượng `Class` của lớp/giao diện `List`, không chứa đối số `String`. Không có class literal `List<String>.class`.

### 9.2. `Type` mô tả cấu trúc như `List<String>`

Nếu cần giữ lại cấu trúc tham số hóa, ta có thể đọc metadata từ một **khai báo đã biết**:

```java
import java.lang.reflect.Type;
import java.util.List;

class RequestSchema {
    List<String> tags;
}

Type tagType = RequestSchema.class
        .getDeclaredField("tags")
        .getGenericType();

System.out.println(tagType.getTypeName());
// java.util.List<java.lang.String>
```

Một cách khác là dùng *type reference* có khai báo lớp con giữ đối số generic:

```java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

abstract class TypeReference<T> {
    private final Type type;

    protected TypeReference() {
        Type parent = getClass().getGenericSuperclass();
        if (!(parent instanceof ParameterizedType)) {
            throw new IllegalStateException("Thiếu đối số generic");
        }
        this.type = ((ParameterizedType) parent)
                .getActualTypeArguments()[0];
    }

    public final Type getType() {
        return type;
    }
}

Type complexType = new TypeReference<List<String>>() { }
        .getType();
System.out.println(complexType.getTypeName());
// java.util.List<java.lang.String>
```

Đây là ví dụ tối giản về cách *anonymous subclass* giữ lại khai báo `TypeReference<List<String>>` trong metadata của lớp con. Trong thực tế, type reference có thể gặp trong thư viện xử lý JSON, ánh xạ dữ liệu hoặc dependency injection.

**Điều quan trọng:** `Type` này là **mô tả kiểu mà người gọi cung cấp qua một khai báo**, không phải bằng chứng rằng một `List<?>` bất kỳ đã được kiểm tra từng phần tử.

### 9.3. Thư viện có `Type` vẫn cần xác thực dữ liệu

Giả sử một API đọc JSON được yêu cầu tạo `List<String>`. Metadata `List<String>` có thể giúp thư viện biết kiểu đích và chọn bộ giải mã/kiểm tra phù hợp. Nhưng bản thân `Type` không đảm bảo dữ liệu ngoài có định dạng đúng; thư viện vẫn phải xử lý đầu vào, quy định chuyển đổi và phát sinh lỗi rõ ràng nếu giá trị không phù hợp.

Nếu đã có một `List<?>` và muốn bảo đảm từng phần tử là chuỗi, hãy kiểm tra trực tiếp:

```java
import java.util.ArrayList;
import java.util.List;

static List<String> requireStrings(List<?> input) {
    List<String> result = new ArrayList<>();
    for (Object element : input) {
        if (!(element instanceof String)) {
            throw new IllegalArgumentException("Phần tử phải là String");
        }
        result.add((String) element);
    }
    return result;
}
```

Phương thức này chủ động **xác thực từng phần tử và tạo danh sách kết quả**. Quy tắc ở đây không chấp nhận `null` vì `null instanceof String` là `false`; nếu nghiệp vụ cho phép `null`, cần quy định và triển khai riêng.

## 10. Metadata của method generic có thể chỉ nêu một biến kiểu

Một phương thức generic không nhất thiết nêu kiểu cụ thể tại nơi khai báo:

```java
class Conversion {
    public <T extends Number> T echo(T value) {
        return value;
    }
}
```

Nhìn từ Reflection:

```java
import java.lang.reflect.Method;
import java.lang.reflect.TypeVariable;

Method echo = Conversion.class.getDeclaredMethod("echo", Number.class);

System.out.println(echo.getReturnType().getTypeName());
// java.lang.Number

System.out.println(echo.getGenericReturnType().getTypeName());
// T

for (TypeVariable<Method> variable : echo.getTypeParameters()) {
    System.out.println(variable.getName()); // T
    System.out.println(variable.getBounds()[0].getTypeName());
    // java.lang.Number
}
```

Chữ ký generic lưu rằng **phương thức có biến kiểu `T extends Number`**. Nó không tự chứa câu trả lời “lời gọi vừa rồi đã chọn `Integer` hay `Double`?”. Khi các lời gọi khác nhau xuất hiện trong chương trình, method runtime được tải vẫn là cùng một method khai báo.

Vì vậy:

```java
Conversion conversion = new Conversion();
Integer a = conversion.echo(10);
Double b = conversion.echo(2.5);
```

Hai lời gọi được trình biên dịch kiểm tra và có thể chèn cast phù hợp ở nơi dùng kết quả. Metadata của `Conversion.echo` vẫn diễn tả `T extends Number`, không lưu “lời gọi gần nhất chọn kiểu gì”.

## 11. Bridge method: một dấu vết khác của erasure trong class file

Type erasure còn liên quan tới **bridge method** do trình biên dịch tự sinh khi cần giữ hành vi override và đa hình qua những chữ ký đã bị xóa kiểu.

Ví dụ:

```java
class Source<T> {
    T get() {
        return null;
    }
}

class StringSource extends Source<String> {
    @Override
    String get() {
        return "ok";
    }
}
```

Ở mã nguồn, `StringSource.get()` trả về `String`. Trong lớp cha, `Source<T>.get()` có kiểu trả về sau erasure là `Object`. Để duy trì việc ghi đè chính xác ở mức bytecode, trình biên dịch có thể sinh thêm một phương thức cầu nối trong `StringSource` với chữ ký trả về `Object`, gọi đến phương thức thực trả về `String`.

```java
for (java.lang.reflect.Method m : StringSource.class.getDeclaredMethods()) {
    System.out.println(
            m.getName() + " / " + m.getReturnType().getTypeName()
                    + " / bridge=" + m.isBridge());
}
```

Trong class file được biên dịch bằng `javac`, ta có thể quan sát một `get()` thực trả về `String` và một `get()` bridge trả về `Object`. Thứ tự Reflection trả các method không được bảo đảm.

**Không nhầm lẫn ba khái niệm:** method bridge là mã trung gian để bảo toàn đa hình; `Signature` là metadata mô tả generic; còn lớp runtime của một đối tượng không được chuyên biệt theo mọi đối số kiểu generic mà người gọi đã chọn.

## 12. Những giới hạn và trường hợp ngoại lệ cần biết

### 12.1. Không kiểm tra được `instanceof List<String>`

```java
Object value = new ArrayList<String>();
System.out.println(value instanceof List<?>); // true

// if (value instanceof List<String>) { ... } // Lỗi biên dịch
```

Trong trường hợp thông thường, Java không có đủ thông tin trên object để kiểm tra đối số `String` như một kiểu runtime thực tế.

### 12.2. Ép kiểu không kiểm tra không chứng minh phần tử đúng kiểu

```java
Object unknown = new ArrayList<Integer>();

@SuppressWarnings("unchecked")
List<String> assumed = (List<String>) unknown;

// Việc cast có thể thành công khi runtime chỉ kiểm tra lớp List.
// Nếu collection chứa Integer, đọc phần tử dưới dạng String
// có thể ném ClassCastException sau đó.
```

Chú thích trên minh họa nguy cơ, **không khuyến nghị** dùng `@SuppressWarnings("unchecked")` để bỏ qua kiểm tra. Hãy xác thực dữ liệu và chỉ dùng phép cast không kiểm tra khi đã chứng minh tiền điều kiện thật sự bảo đảm an toàn.

### 12.3. Không có `new T()` và `new T[10]` trực tiếp

```java
// class Factory<T> {
//     T create() { return new T(); }    // Không hợp lệ
//     T[] array() { return new T[10]; } // Không hợp lệ
// }
```

Giới hạn này là hệ quả của việc một biến kiểu không đủ để tự tạo ra đối tượng/mảng của kiểu thực tại runtime. Khi cần khởi tạo, có thể truyền `Supplier<T>` hoặc đối tượng `Class<T>` phù hợp; với mảng generic, cần thiết kế cẩn thận để bảo toàn kiểu thực của mảng.

```java
import java.util.function.Supplier;

static <T> T create(Supplier<T> factory) {
    return factory.get();
}

StringBuilder builder = create(StringBuilder::new);
```

`Supplier` và method reference có từ Java 8 và còn phù hợp. Ví dụ dùng cơ chế factory, không phụ thuộc giả định `T` có sẵn dưới dạng một `Class` khi chạy.

### 12.4. Metadata của biến cục bộ không giống metadata công khai qua Reflection

```java
void execute() {
    List<String> local = new ArrayList<>();
}
```

Một số công cụ biên dịch có thể ghi thêm metadata debug như `LocalVariableTypeTable` cho các biến cục bộ, tùy tùy chọn biên dịch. Điều đó khác với `Signature` dùng để mô tả khai báo generic của class/field/method và **không biến mọi biến cục bộ thành thông tin có thể lấy trực tiếp từ Reflection chuẩn**.

Vì thế không nên dựa vào việc đọc `List<String> local` qua `getClass()` hoặc một lời gọi Reflection phổ thông trên method.

### 12.5. `Signature` có thể không tồn tại hoặc không đầy đủ

Reflection có thể đọc chữ ký generic được lưu trong class file do `javac` sinh ra. Nhưng metadata generic không phải lúc nào cũng có trong mọi bytecode của mọi nguồn; một số công cụ biến đổi, rút gọn hoặc sinh bytecode có thể xử lý metadata khác nhau. Một `Signature` không hợp lệ hoặc tham chiếu tới kiểu không khả dụng có thể làm các thao tác Reflection generic phát sinh lỗi phù hợp.

Khi xây dựng thư viện dùng Reflection, cần thiết kế tình huống thiếu thông tin và **không mặc định thông tin kiểu phần tử luôn có thể suy ra**.

## 13. Ví dụ Java hoàn chỉnh: so sánh lớp runtime và chữ ký đã khai báo

Chương trình dưới đây tương thích với Java hiện đại (không cần các tính năng cú pháp mới hơn Java 8) và tự minh họa cả ba nguồn thông tin: kiểu runtime, generic field/method metadata và generic superclass.

```java
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.Type;
import java.util.ArrayList;
import java.util.List;

public class TypeErasureMetadataDemo {
    static class Catalog {
        List<String> names = new ArrayList<>();

        List<String> getNames() {
            return names;
        }
    }

    static class NumericHolder<T extends Number> {
        T number;
    }

    static final class StringList extends ArrayList<String> {
    }

    public static void main(String[] args) throws ReflectiveOperationException {
        ArrayList<String> words = new ArrayList<>();
        ArrayList<Integer> numbers = new ArrayList<>();

        // 1. Runtime class: cùng một ArrayList.
        System.out.println(words.getClass() == numbers.getClass()); // true
        System.out.println(words.getClass().getTypeName());
        // java.util.ArrayList

        // 2. Field declaration: erased type và generic type khác nhau.
        Field namesField = Catalog.class.getDeclaredField("names");
        System.out.println(namesField.getType().getTypeName());
        // java.util.List
        System.out.println(namesField.getGenericType().getTypeName());
        // java.util.List<java.lang.String>

        // 3. Method declaration: erased return type và generic return type.
        Method getNames = Catalog.class.getDeclaredMethod("getNames");
        System.out.println(getNames.getReturnType().getTypeName());
        // java.util.List
        System.out.println(getNames.getGenericReturnType().getTypeName());
        // java.util.List<java.lang.String>

        // 4. Biến T có erasure là giới hạn Number.
        Field numberField = NumericHolder.class.getDeclaredField("number");
        System.out.println(numberField.getType().getTypeName());
        // java.lang.Number
        System.out.println(numberField.getGenericType().getTypeName());
        // T

        // 5. Lớp con khai báo rõ đối số generic của lớp cha.
        Type parent = StringList.class.getGenericSuperclass();
        System.out.println(parent.getTypeName());
        // java.util.ArrayList<java.lang.String>
    }
}
```

Kết quả cần nhớ:

| Biểu thức | Thông tin trả về | Câu hỏi được trả lời |
| --- | --- | --- |
| `words.getClass()` | `ArrayList.class` | Đối tượng này thuộc lớp runtime nào? |
| `namesField.getType()` | `List.class` | Trường có kiểu gì sau erasure? |
| `namesField.getGenericType()` | `List<String>` dưới dạng `Type` | Trường đã được khai báo generic thế nào? |
| `getNames.getGenericReturnType()` | `List<String>` dưới dạng `Type` | Phương thức khai báo trả về kiểu generic nào? |
| `numberField.getType()` | `Number.class` | Giới hạn của `T` được xóa về kiểu nào? |
| `numberField.getGenericType()` | `T` dưới dạng `TypeVariable` | Trường được khai báo bằng biến kiểu nào? |
| `StringList.class.getGenericSuperclass()` | `ArrayList<String>` dưới dạng `Type` | Lớp con khai báo đối số generic nào cho lớp cha? |

Đoạn chương trình **không đọc phần tử của `words` để xác định `String`**, vì mục đích của `getClass()` hoàn toàn khác với khai thác `Signature` qua Reflection.

## 14. Những ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
| --- | --- |
| “Generics bị xóa nên class file tuyệt đối không có chữ `String` trong `List<String>`.” | Metadata `Signature` có thể giữ cấu trúc generic của khai báo field/method/class. |
| “`getGenericType()` đọc được `String` nên JVM chắc chắn biết từng phần tử object đều là `String`.” | `getGenericType()` đọc khai báo của field, không kiểm chứng giá trị trong collection. |
| “`new ArrayList<String>()` có class runtime khác `new ArrayList<Integer>()`.” | Cả hai có class runtime là `ArrayList`. |
| “Có thể gọi `List<String>.class` để lấy đối tượng lớp đầy đủ.” | Không có class literal tham số hóa như vậy; dùng `List.class` hoặc một `Type` mô tả khai báo khi cần. |
| “`getGenericSuperclass()` luôn cho biết đối số kiểu của biến cục bộ đã dùng để tạo object.” | Nó mô tả **quan hệ kế thừa của class runtime**; chỉ nêu kiểu cụ thể nếu khai báo kế thừa giữ kiểu cụ thể. |
| “`Class<T>` luôn biểu diễn được cả `Map<String, List<Integer>>`.” | `Class` chỉ biểu diễn loại lớp; kiểu generic lồng nhau cần `Type` / `ParameterizedType` hoặc cơ chế thích hợp. |
| “Ép kiểu sang `List<String>` thành công nghĩa là mọi phần tử đều là chuỗi.” | Ép kiểu unchecked có thể chỉ kiểm tra lớp `List`; lỗi có thể xảy ra khi đọc phần tử. |
| “Có `Signature` thì không cần kiểm tra dữ liệu JSON.” | `Signature` là metadata; xác thực đầu vào vẫn là trách nhiệm của thư viện/ứng dụng. |

### Câu hỏi tự kiểm tra

**1. Tại sao `new ArrayList<String>().getClass() == new ArrayList<Integer>().getClass()` cho `true`?**

Vì hai đối tượng có cùng lớp runtime `ArrayList`. Tham số generic `String` và `Integer` đã được trình biên dịch dùng để kiểm tra kiểu nhưng không tạo hai lớp runtime riêng biệt.

**2. Một trường khai báo `List<String>` có thể có `getType()` trả `List.class`, còn `getGenericType()` trả thông tin `List<String>` không?**

Có. Hai API phục vụ hai mức thông tin: kiểu erasure và cấu trúc khai báo generic được Reflection đọc từ metadata.

**3. Nếu `StringList extends ArrayList<String>`, vì sao `getGenericSuperclass()` biết `String`?**

Vì `StringList` có khai báo kế thừa cố định đối số kiểu `String` trong class file của chính nó. Đây không phải kết quả suy luận từ giá trị phần tử của một instance.

**4. Khi một phương thức `<T extends Number> T echo(T value)` được gọi bằng `Integer` rồi `Double`, metadata của method có đổi qua từng lời gọi không?**

Không. Khai báo method vẫn chứa biến kiểu `T` với giới hạn `Number`. Các lời gọi được kiểm tra độc lập tại thời điểm biên dịch.

**5. Muốn một thư viện đọc dữ liệu thành `List<String>`, có đủ nếu chỉ đưa `List.class`?**

Không đủ để diễn đạt đối số generic `String`. Cần truyền thêm một mô tả kiểu có cấu trúc, ví dụ `Type` lấy từ field hoặc type reference, và thư viện vẫn cần kiểm tra dữ liệu đầu vào.

**6. Có thể dùng `instanceof List<String>` để xác nhận object chứa toàn chuỗi không?**

Không. Dạng kiểm tra này không hợp lệ; có thể kiểm tra object là `List<?>`, rồi xác thực từng phần tử nếu nghiệp vụ yêu cầu.

## Ghi nhớ

**Type erasure không đồng nghĩa mọi dấu vết generics biến mất khỏi class file.** JVM làm việc với lớp runtime và descriptor đã xóa kiểu; class file vẫn có thể lưu `Signature` để mô tả **generic của khai báo**. Reflection khai thác metadata này nhưng không suy ra được đối số generic mà một biến nguồn đã chọn chỉ bằng `getClass()` trên đối tượng. Khi cần kiểu cụ thể ở runtime, hãy truyền `Class<T>` hoặc một `Type` thích hợp và kiểm chứng dữ liệu theo hợp đồng ứng dụng. Đây là cách hiểu vẫn đúng và thiết thực khi dùng Java generics trong những phiên bản hiện đại.

# Giới hạn suy ra đối số kiểu của một đối tượng bất kỳ

## 1. Câu hỏi tưởng đơn giản: đối tượng này có kiểu `List<String>` không?

Generics xuất hiện từ Java 5 và vẫn được dùng hằng ngày trong Java hiện đại: `List<String>`, `Map<Long, User>`, `Optional<Order>`, `Future<Result>`, các API collections và framework xử lý dữ liệu. Reflection cũng có những API đọc thông tin generic. Tuy nhiên, **đọc chữ ký generic của một khai báo** hoàn toàn khác với **suy ra đối số kiểu từ một đối tượng bất kỳ đang tồn tại**.

Ví dụ:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
List<Integer> counts = new ArrayList<Integer>();

System.out.println(names.getClass() == counts.getClass()); // true
```

Hai biến có kiểu generic khác nhau ở mã nguồn nhưng đều trỏ tới đối tượng có runtime class là `java.util.ArrayList`. Lời gọi `getClass()` **không** trả về `ArrayList<String>` hoặc `ArrayList<Integer>` dưới dạng hai đối tượng `Class` khác nhau.

Đây không phải một lỗi của reflection: đó là hệ quả có chủ đích của **type erasure**, cơ chế của Java generics từ khi được giới thiệu. Nó vẫn tồn tại trong Java hiện đại.

Sau bài này, người học có thể:

- Phân biệt **đối số kiểu tại chỗ khai báo** với **kiểu có thể quan sát trên instance ở runtime**.
- Giải thích vì sao không thể phục hồi chắc chắn `T` của mọi `Box<T>`, `List<T>` hoặc `Map<K,V>` chỉ từ một đối tượng.
- Hiểu các trường hợp có thêm metadata: trường/phương thức được khai báo rõ kiểu, lớp con xác định đối số kiểu, anonymous subclass và type token.
- Nhận diện giới hạn của `getGenericSuperclass()`, `ParameterizedType` và biến kiểu trong chuỗi kế thừa.
- Thiết kế API nhận `Class<T>` hoặc `Type` tường minh khi ứng dụng thực sự cần biết kiểu lúc chạy.

## 2. Type erasure giữ lại điều gì và loại bỏ điều gì?

Ở thời điểm biên dịch, Java kiểm tra các ràng buộc generic. Khi đưa mã vào mô hình thực thi trên JVM, các tham số kiểu thường được **xóa** theo JLS §4.6:

```java
class Box<T> {
    private T value;

    Box(T value) {
        this.value = value;
    }

    T get() {
        return value;
    }
}

Box<String> textBox = new Box<String>("hello");
Box<Integer> numberBox = new Box<Integer>(42);

System.out.println(textBox.getClass() == numberBox.getClass()); // true
```

Khi `T` không có giới hạn tường minh, kiểu erased của `T` là `Object`. Với `T extends Number`, erasure của `T` là `Number` (giới hạn đầu tiên sau các quy tắc erasure). Trình biên dịch sử dụng thông tin generic để kiểm tra và có thể chèn phép cast cần thiết tại những chỗ sử dụng.

Nhưng **mỗi instance thông thường không được gắn một đối tượng `Type` riêng mang đối số kiểu của biểu thức tạo ra nó**. Ví dụ, `new Box<String>("hello")` và `new Box<Integer>(42)` thường cùng có runtime class `Box.class`.

Điều này không có nghĩa mọi thông tin generic đều biến mất khỏi tệp `.class`. Java có thể lưu **chữ ký generic của các khai báo** (qua metadata như thuộc tính `Signature`) để reflection đọc lại. Ranh giới quan trọng là:

| Cần biết | Có thể biết chỉ từ đối tượng thông thường? | Nguồn thông tin phù hợp |
| --- | --- | --- |
| Runtime class là `ArrayList` hay `HashMap` | Có | `object.getClass()` |
| Một trường được khai báo `List<String>` | Có, khi biết trường khai báo | `Field.getGenericType()` |
| Một phương thức khai báo trả `Map<String, Integer>` | Có, khi biết phương thức | `Method.getGenericReturnType()` |
| `T` của instance tạo bằng `new Box<String>()` | **Không bảo đảm** | Cần metadata được truyền/lưu thêm hoặc khai báo lớp con cụ thể |
| Lớp con được khai báo `extends Box<String>` | Có thể đọc chữ ký lớp con | `Class.getGenericSuperclass()` |
| Kiểu thật của từng phần tử hiện có trong collection | Chỉ kiểm tra từng giá trị ở runtime | Duyệt phần tử, kiểm tra bằng `Class.isInstance()` hoặc `Class.cast()` |

**Kết luận kỹ thuật:** reflection phản ánh cấu trúc kiểu **được công bố trong khai báo**, không phải một bộ nhớ tự động ghi lại mọi lựa chọn đối số kiểu của từng lời gọi constructor.

## 3. Những suy luận không hợp lệ từ `getClass()`

### 3.1. `Class<?>` không chứa một bản chuyên biệt cho từng `List<T>`

```java
List<String> a = new ArrayList<String>();
List<Long> b = new ArrayList<Long>();

Class<?> aClass = a.getClass();
Class<?> bClass = b.getClass();

System.out.println(aClass == bClass); // true
System.out.println(aClass.getName()); // java.util.ArrayList
```

Không có cú pháp Java hợp lệ `List<String>.class` hoặc `ArrayList<Integer>.class`. Những class literal này không thể dùng để mô tả đầy đủ một kiểu tham số hóa.

`List.class` chỉ mô tả **raw class** `List`. `List<?>` có thể dùng trong kiểm tra `instanceof`, nhưng `List<String>` không thể được kiểm tra trực tiếp bằng `instanceof`:

```java
Object value = new ArrayList<String>();

System.out.println(value instanceof List<?>); // true

// if (value instanceof List<String>) { ... }
// LỖI BIÊN DỊCH: List<String> không phải kiểu reifiable thích hợp.
```

`instanceof List<?>` kiểm tra đối tượng có là một `List` hay không; nó không xác thực mọi phần tử đều có kiểu `String`.

### 3.2. `getTypeParameters()` trả về biến kiểu, không phải đối số của instance

```java
import java.lang.reflect.TypeVariable;
import java.util.ArrayList;

for (TypeVariable<?> parameter : ArrayList.class.getTypeParameters()) {
    System.out.println(parameter.getName()); // E
}
```

`E` là tên **tham số kiểu trong định nghĩa lớp `ArrayList<E>`**. Không có phép ánh xạ tự động từ `E` tới `String` chỉ vì bạn truyền một `ArrayList<String>` vào đoạn code này.

Tương tự:

```java
Box<String> box = new Box<String>("x");
System.out.println(box.getClass().getTypeParameters()[0].getName()); // T
```

Nếu lấy `getGenericSuperclass()` ngay trên `Box.class`, giá trị trả về là superclass trực tiếp (`Object`), **không** phải `Box<String>`. Một lần gọi `getClass()` không tạo thêm chữ ký generic cho một instance.

## 4. Khi nào reflection thực sự nhìn thấy đối số kiểu?

Reflection có thể đọc đối số kiểu **nếu chúng được ghi rõ trong khai báo mà runtime class trỏ tới**. Cần phân biệt trường hợp đó với một instance bình thường chỉ được tạo từ một biểu thức có tham số kiểu.

### 4.1. Lớp con khai báo cụ thể superclass

```java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

class Box<T> {
}

class StringBox extends Box<String> {
}

public class DeclaredSubclassDemo {
    public static void main(String[] args) {
        Type parent = StringBox.class.getGenericSuperclass();
        System.out.println(parent.getTypeName());
        // Có chứa Box<java.lang.String>

        ParameterizedType p = (ParameterizedType) parent;
        System.out.println(p.getRawType().getTypeName());
        // Box
        System.out.println(p.getActualTypeArguments()[0].getTypeName());
        // java.lang.String
    }
}
```

Lớp `StringBox` **khai báo** `extends Box<String>`. Do vậy, chữ ký superclass của `StringBox` có thể chứa đối số `String` và `getGenericSuperclass()` của `StringBox.class` có thể trả về `ParameterizedType` tương ứng.

Sự khác biệt:

```java
Box<String> direct = new Box<String>();
Box<String> subclass = new StringBox();

System.out.println(direct.getClass() == Box.class);     // true
System.out.println(subclass.getClass() == StringBox.class); // true
```

Ở biến `direct`, runtime class là `Box`, nên không có chữ ký `extends Box<String>` để đọc. Ở biến `subclass`, lớp thực tế là `StringBox`, vốn công bố `String` tại khai báo `extends`.

### 4.2. Anonymous subclass có thể mang chữ ký generic cụ thể

```java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.util.ArrayList;
import java.util.List;

List<String> ordinary = new ArrayList<String>();
List<String> anonymous = new ArrayList<String>() { };

System.out.println(ordinary.getClass().getName());
// java.util.ArrayList

Type parent = anonymous.getClass().getGenericSuperclass();
System.out.println(parent.getTypeName());
// Có chứa java.util.ArrayList<java.lang.String>

ParameterizedType p = (ParameterizedType) parent;
System.out.println(p.getActualTypeArguments()[0].getTypeName());
// java.lang.String
```

`new ArrayList<String>() { }` tạo **một lớp con ẩn danh**; lớp con này khai báo superclass là `ArrayList<String>`. Đó là lý do reflection có thể đọc được `String` trong ví dụ. Cơ chế này khác với `new ArrayList<String>()` không có phần thân lớp ẩn danh.

Không nên khuyên mọi API tự thêm lớp ẩn danh chỉ để truy vấn kiểu. Việc tạo subclass làm thay đổi runtime class, có thể ảnh hưởng đến `final` class, logic dựa trên class chính xác, framework hoặc tối ưu hóa. Sử dụng lớp con giữ kiểu có chủ đích khi thiết kế yêu cầu nó.

### 4.3. Đọc chữ ký generic của trường không phải suy luận từ giá trị trường

```java
import java.lang.reflect.Field;
import java.util.List;

class Container {
    List<String> names;
}

Field field = Container.class.getDeclaredField("names");
System.out.println(field.getType().getTypeName());
// java.util.List

System.out.println(field.getGenericType().getTypeName());
// java.util.List<java.lang.String>
```

Đoạn code trên là các câu lệnh minh họa đặt trong phương thức có xử lý `NoSuchFieldException`.

Thông tin `List<String>` tồn tại vì **trường được khai báo** như vậy. Nó không chứng minh giá trị thực tế của trường luôn là một collection chỉ chứa `String`: mã raw type, unchecked cast hoặc dữ liệu không được kiểm tra có thể làm dữ liệu hiện tại vi phạm kỳ vọng.

## 5. Chữ ký generic của lớp con cũng có giới hạn

Không phải `getGenericSuperclass()` luôn trả về một kiểu cụ thể. Nó có thể trả `Class<?>`, `ParameterizedType` chứa `TypeVariable` hoặc một cấu trúc khác, tùy **khai báo**.

### 5.1. Biến kiểu có thể vẫn chưa được ràng buộc

```java
import java.lang.reflect.Type;
import java.util.List;

class Parent<T> {
}

class Child<U> extends Parent<List<U>> {
}

Type parentOfChild = Child.class.getGenericSuperclass();
System.out.println(parentOfChild.getTypeName());
// Có chứa Parent<java.util.List<U>>
```

Chữ ký ở đây cho biết `Parent` nhận `List<U>`, nhưng chưa cho biết `U` là `String`, `Integer` hay một kiểu khác.

```java
Child<Integer> one = new Child<Integer>();
Child<String> two = new Child<String>();

System.out.println(one.getClass() == two.getClass()); // true
```

Một instance `Child<Integer>` không tự gắn thêm bản ánh xạ `U → Integer` vào `Child.class`.

### 5.2. Nhiều tầng kế thừa đòi hỏi thay thế biến kiểu theo từng tầng

```java
import java.util.List;

class Parent<T> {
}

class Middle<U> extends Parent<List<U>> {
}

class FinalChild extends Middle<Integer> {
}
```

Ở đây, khi phân tích:

1. `FinalChild.class.getGenericSuperclass()` mô tả `Middle<Integer>`.
2. `Middle.class.getGenericSuperclass()` mô tả `Parent<List<U>>`.
3. Muốn suy ra cách `FinalChild` chuyên biệt hóa `Parent<T>`, cần ghép ánh xạ `U → Integer`, từ đó suy ra `T → List<Integer>`.

**Không có lời gọi `getGenericSuperclass()` một lần nào tự thay thế toàn bộ biến kiểu qua mọi tầng kế thừa.** Một thư viện giải quyết generic xuyên qua nhiều cấp phải theo dõi `TypeVariable` theo từng lớp/interface và xử lý tình huống raw type, wildcard, owner type hoặc chu trình giới hạn kiểu.

Ngoài superclass, cần xét `getGenericInterfaces()` khi kiểu được công bố trong khai báo `implements`. Nhưng các chữ ký khai báo vẫn không chứng minh rằng mọi instance của một raw class đều mang một đối số kiểu cụ thể.

## 6. Không thể suy ra chắc chắn kiểu generic bằng cách xem phần tử hiện có

Một cách làm tưởng hợp lý là lấy phần tử đầu tiên rồi gọi `getClass()`:

```java
List<Number> values = new ArrayList<Number>();
values.add(Integer.valueOf(1));
values.add(Double.valueOf(2.5));

Class<?> firstClass = values.get(0).getClass();
System.out.println(firstClass == Integer.class); // true
```

Giá trị `Integer.class` chỉ cho biết **phần tử đầu tiên hiện là `Integer`**. Nó không chứng minh list được khai báo `List<Integer>`. Trong ví dụ, list có kiểu biên dịch `List<Number>` và còn chứa cả `Double`.

Những trường hợp cho thấy việc đoán từ nội dung không thể thay thế metadata:

- **Tập rỗng:** `new ArrayList<String>()` không có phần tử nào để quan sát.
- **Phần tử `null`:** không thể gọi `getClass()` trên `null`.
- **Kiểu cha/interface:** `List<Number>` hợp lệ khi chứa cả `Integer` và `Double`.
- **Wildcard:** `List<? extends Number>` biểu diễn một kiểu phần tử chưa biết, có giới hạn; nó không đồng nghĩa với `List<Number>`.
- **Raw/unchecked code:** giá trị thực tế có thể không tuân theo kiểu generic mà mã mới kỳ vọng.
- **Object proxy hoặc lớp sinh tự động:** runtime class có thể phản ánh cơ chế framework, không phải lựa chọn đối số kiểu mà caller muốn truyền.

Ngay cả khi duyệt **toàn bộ các phần tử hiện tại** và thấy chúng đều là `String`, bạn vẫn chỉ kiểm tra dữ liệu ở **thời điểm quan sát**, không phục hồi được chính xác khai báo generic ban đầu của biến hay bảo đảm list sẽ không thay đổi.

**Cần phân biệt hai nhiệm vụ:** suy ra kiểu được khai báo từ metadata và kiểm tra dữ liệu thực tế theo quy tắc kiểu mong muốn. Chúng có mục tiêu và API khác nhau.

## 7. Truyền thông tin kiểu rõ ràng qua `Class<T>`

Khi API cần **kiểm tra runtime class của từng phần tử**, có thể yêu cầu người gọi cung cấp `Class<T>` thay vì cố đoán từ `List<T>`.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class CheckedLists {
    private CheckedLists() {
    }

    public static <T> List<T> checkedCopy(
            List<?> source, Class<T> elementClass) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(elementClass, "elementClass");

        List<T> result = new ArrayList<T>();
        for (Object value : source) {
            if (value == null) {
                throw new IllegalArgumentException("Null element is not allowed");
            }
            result.add(elementClass.cast(value));
        }
        return result;
    }
}
```

Sử dụng:

```java
import java.util.Arrays;
import java.util.List;

List<?> rawInput = Arrays.asList("A", "B", "C");
List<String> names = CheckedLists.checkedCopy(rawInput, String.class);
System.out.println(names); // [A, B, C]
```

`Class.cast(...)` kiểm tra mỗi giá trị có tương thích với runtime class đã được truyền hay không. Nếu gặp một phần tử không phù hợp, nó ném `ClassCastException`; mã trên từ chối `null` theo hợp đồng minh họa.

Nhưng `Class<T>` chỉ mô tả **kiểu có thể biểu diễn bằng `Class`**, chẳng hạn `String.class` hay `Number.class`. Nó không biểu diễn đầy đủ `List<String>`, `Map<String, List<Integer>>` hay `Optional<Long>`. Không có `List<String>.class`.

Nếu cấu trúc lồng nhau quan trọng, cần mô hình kiểu phong phú hơn hoặc một bộ giải mã có schema và logic xác thực từng cấp. Truyền `List.class` chỉ cho phép kiểm tra một giá trị có là `List` hay không; không xác thực kiểu phần tử bên trong.

## 8. Khi cần lưu kiểu generic đầy đủ: truyền `Type` hoặc dùng type token

Java có giao diện `java.lang.reflect.Type` để biểu diễn khai báo kiểu phức tạp: `ParameterizedType`, `TypeVariable`, `WildcardType`, `GenericArrayType` và `Class`. Nếu chương trình biết khai báo generic tại điểm gọi, có thể **truyền Type tường minh** hoặc dùng một lớp con ẩn danh để lưu chữ ký kiểu.

Một cách tối giản không cần thư viện bên ngoài:

```java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

abstract class TypeRef<T> {
    private final Type capturedType;

    protected TypeRef() {
        Type parent = getClass().getGenericSuperclass();
        if (!(parent instanceof ParameterizedType)) {
            throw new IllegalStateException("Create a parameterized subclass");
        }
        ParameterizedType parameterized = (ParameterizedType) parent;
        capturedType = parameterized.getActualTypeArguments()[0];
    }

    public final Type type() {
        return capturedType;
    }
}
```

Sử dụng bằng một **lớp con ẩn danh khai báo cụ thể đối số kiểu**:

```java
import java.lang.reflect.Type;
import java.util.List;
import java.util.Map;

Type expectedType =
        new TypeRef<Map<String, List<Integer>>>() { }.type();

System.out.println(expectedType.getTypeName());
// java.util.Map<java.lang.String, java.util.List<java.lang.Integer>>
```

Vì lớp ẩn danh trực tiếp `extends TypeRef<Map<String, List<Integer>>>`, chữ ký generic của superclass của **lớp ẩn danh** cung cấp cấu trúc `Map<String, List<Integer>>`. Chương trình đọc cấu trúc đó qua reflection.

**Giới hạn của mẫu này:**

1. Nó ghi nhận **kiểu được viết trong khai báo lớp con**, không đọc “kiểu bí mật” từ đối tượng `Map` nào đó.
2. Đoạn `TypeRef` minh họa yêu cầu lớp con **trực tiếp** kế thừa `TypeRef<T>` và có tham số kiểu; nếu kế thừa gián tiếp, cần logic đi lên nhiều tầng và thay thế biến kiểu.
3. Một đối tượng `Type` mô tả generic **không tự động kiểm tra** giá trị runtime. Thư viện chuyển đổi dữ liệu vẫn phải xác thực/giải mã nội dung theo kiểu đã được công bố.
4. Type token giữ được phần khai báo đã được xác định tường minh. Nếu khai báo còn chứa biến kiểu chưa được ràng buộc, việc tạo type token không tự “khám phá” được đối số kiểu cụ thể của caller.

### 8.1. Lớp con dùng biến kiểu vẫn chỉ giữ biến kiểu

```java
import java.lang.reflect.Type;
import java.util.List;

static <E> Type captureInsideGenericMethod() {
    return new TypeRef<List<E>>() { }.type();
}
```

Đây là **phương thức minh họa đặt trong một lớp** có định nghĩa `TypeRef` phù hợp. Dù caller sử dụng `SomeClass.<String>captureInsideGenericMethod()`, chữ ký được ghi trên anonymous subclass ở đây chứa **biến kiểu `E`**, không phải tự biến thành `String` cho từng lời gọi runtime.

Vì vậy, API muốn biết chính xác kiểu phần tử phải nhận thêm `Class<E>` hoặc một `Type` đã được xây dựng/công bố cụ thể. Chỉ dùng một đối số kiểu trong lời gọi phương thức generic không đảm bảo nó xuất hiện như dữ liệu reified ở runtime.

### 8.2. Khi nào nên chọn token nào?

| Nhu cầu | Gợi ý thiết kế |
| --- | --- |
| Khởi tạo hoặc kiểm tra đối tượng của một lớp cụ thể | Truyền `Class<T>` như `String.class` |
| Biết đúng kiểu phần tử hiện có trong list | Kiểm tra từng phần tử với class/schema đã biết; xem xét `null`, subclass |
| Mô tả cấu trúc `List<String>`, `Map<String, List<Integer>>` | Truyền `Type` hoặc type token có chữ ký cụ thể |
| Đọc chữ ký generic của một trường/phương thức đã biết | Dùng `Field.getGenericType()`, `Method.getGenericReturnType()`, `getGenericParameterTypes()` |
| Phân tích generic qua nhiều tầng kế thừa | Dựng và áp dụng ánh xạ các `TypeVariable` theo từng tầng |
| Không có metadata và chỉ có một `Object` | Chấp nhận không thể xác định chắc chắn đối số kiểu gốc |

## 9. Ví dụ tổng hợp có thể chạy

Lưu chương trình dưới đây thành `GenericObjectLimitsDemo.java`. Nó đặt cạnh nhau các trường hợp **không suy được đối số kiểu** và **đọc được đối số kiểu từ một khai báo cụ thể**. Các API phản chiếu đều là cơ chế còn phù hợp trong Java hiện đại.

```java
import java.lang.reflect.Field;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public class GenericObjectLimitsDemo {
    static class Box<T> {
        private final T value;

        Box(T value) {
            this.value = value;
        }

        T value() {
            return value;
        }
    }

    static final class StringBox extends Box<String> {
        StringBox(String value) {
            super(value);
        }
    }

    static class Middle<U> extends Box<List<U>> {
        Middle(List<U> value) {
            super(value);
        }
    }

    static final class IntegerMiddle extends Middle<Integer> {
        IntegerMiddle(List<Integer> value) {
            super(value);
        }
    }

    static class DeclaredFields {
        List<String> names;
    }

    static abstract class TypeRef<T> {
        private final Type type;

        protected TypeRef() {
            Type parent = getClass().getGenericSuperclass();
            if (!(parent instanceof ParameterizedType)) {
                throw new IllegalStateException("Parameterized subclass required");
            }
            type = ((ParameterizedType) parent).getActualTypeArguments()[0];
        }

        final Type type() {
            return type;
        }
    }

    static <T> Type captureInGenericMethod() {
        return new TypeRef<List<T>>() { }.type();
    }

    public static void main(String[] args) throws NoSuchFieldException {
        List<String> names = new ArrayList<String>();
        List<Integer> numbers = new ArrayList<Integer>();
        System.out.println("Same runtime class: "
                + (names.getClass() == numbers.getClass()));
        // Same runtime class: true

        Box<String> direct = new Box<String>("hello");
        System.out.println("Direct type parameter: "
                + direct.getClass().getTypeParameters()[0].getName());
        // Direct type parameter: T

        Type subclassParent =
                new StringBox("x").getClass().getGenericSuperclass();
        System.out.println("Named subclass parent: "
                + subclassParent.getTypeName());
        // Chứa Box<java.lang.String>

        List<String> anonymous = new ArrayList<String>() { };
        System.out.println("Anonymous subclass parent: "
                + anonymous.getClass().getGenericSuperclass().getTypeName());
        // java.util.ArrayList<java.lang.String>

        Field field = DeclaredFields.class.getDeclaredField("names");
        System.out.println("Field declaration: "
                + field.getGenericType().getTypeName());
        // Field declaration: java.util.List<java.lang.String>

        IntegerMiddle specialized =
                new IntegerMiddle(new ArrayList<Integer>());
        System.out.println("Intermediate superclass: "
                + specialized.getClass().getGenericSuperclass().getTypeName());
        // Chứa Middle<java.lang.Integer>, chưa trực tiếp là Box<List<Integer>>

        Type token = new TypeRef<Map<String, List<Integer>>>() { }.type();
        System.out.println("Explicit type token: " + token.getTypeName());
        // java.util.Map<java.lang.String, java.util.List<java.lang.Integer>>

        Type genericToken =
                GenericObjectLimitsDemo.<String>captureInGenericMethod();
        System.out.println("Generic method token: " + genericToken.getTypeName());
        // java.util.List<T>: biến kiểu T chưa được ràng buộc trong chữ ký
    }
}
```

Đọc kết quả theo **nguồn gốc metadata**, không theo việc một đối tượng đang chứa dữ liệu gì:

- `names` và `numbers` đều là `ArrayList` ở runtime, nên không thể tách thành hai đối số kiểu qua `getClass()`.
- `direct.getClass().getTypeParameters()` cho `T` vì nó phản ánh khai báo `Box<T>`.
- `StringBox` và lớp con ẩn danh ghi `String` rõ ràng trong **chữ ký superclass**, nên reflection đọc được.
- `DeclaredFields.names` có chữ ký `List<String>`, độc lập với việc trường có đang giữ đối tượng hay đang `null`.
- `IntegerMiddle` công bố `Middle<Integer>`. Muốn suy ra kiểu của `Box<T>` phải phân tích cả tầng `Middle<U> extends Box<List<U>>`.
- Type token chứa cấu trúc `Map<String, List<Integer>>` vì caller **chủ động khai báo** nó. Token tạo trong phương thức generic vẫn còn `T`.

## 10. Những điều dễ nhầm và cách đánh giá

| Ngộ nhận | Điều Java thực sự bảo đảm |
| --- | --- |
| “Gọi `getClass()` của `List<String>` sẽ trả về kiểu mang `String`.” | Trả runtime class, ví dụ `ArrayList.class`, không giữ đối số kiểu của instance thông thường. |
| “`getTypeParameters()` của `ArrayList.class` cho biết `E = String`.” | Nó trả về khai báo biến kiểu `E` của lớp, không biết mỗi instance gán `E` bằng gì. |
| “`getGenericSuperclass()` lúc nào cũng lấy được đối số kiểu cụ thể.” | Kết quả có thể là `Class`, `ParameterizedType` chứa biến kiểu, hoặc thiếu thông tin cần thiết. |
| “Đọc phần tử đầu tiên có class `String` thì list là `List<String>`.” | Chỉ biết class của phần tử đó; list có thể là `List<Object>`, `List<CharSequence>`, tập rỗng hoặc bị thay đổi. |
| “Một type token có thể tự kiểm tra kiểu của mọi object.” | Type token chỉ lưu **mô tả kiểu**; cần bộ kiểm tra/giải mã dữ liệu riêng. |
| “Đưa `T` vào anonymous subclass trong phương thức generic sẽ giữ kiểu caller truyền.” | Chữ ký có thể vẫn chứa biến kiểu `T`; không tự biến thành loại cụ thể ở runtime. |
| “Dùng `instanceof List<String>` để xác nhận toàn bộ phần tử.” | Java không cho phép kiểm tra kiểu tham số hóa không reifiable này. |
| “`Class<List<String>>` có thể lấy bằng `List<String>.class`.” | Không có class literal cho kiểu tham số hóa. |
| “Chữ ký generic luôn chứng minh dữ liệu đang có đúng kiểu.” | Chữ ký mô tả khai báo; dữ liệu runtime vẫn cần xác thực. |

### 10.1. Giới hạn thêm khi viết thư viện reflection

Không phải tệp class nào cũng có đầy đủ chữ ký generic như kỳ vọng. Metadata có thể đến từ code raw, thư viện đã qua bước biến đổi bytecode hoặc phiên bản không tương thích. Các API đọc chữ ký có thể gặp `TypeNotPresentException`, `MalformedParameterizedTypeException` hoặc `GenericSignatureFormatError` trong trường hợp lỗi phù hợp.

Phần cấu trúc `Type` cũng có thể có giới hạn tự tham chiếu, chẳng hạn `T extends Comparable<T>`. Bộ duyệt kiểu tổng quát nên theo dõi những nút đã đi qua hoặc tránh mở rộng đệ quy vô hạn; không giả định mỗi `Type` là `Class<?>`.

Đối với dữ liệu nhận từ mạng, database hoặc tệp cấu hình, hãy coi chữ ký generic là **schema mong muốn**, còn việc chấp nhận dữ liệu phải dựa vào kiểm tra/giải mã thực tế. Nếu metadata là dữ liệu ảnh hưởng đến quyết định bảo mật, lỗi không tương thích cần được báo rõ ràng thay vì lặng lẽ coi kiểu là `Object`.

## 11. Bài tập thực hành

1. Tạo `List<String>` và `List<Integer>` bằng cùng lớp `ArrayList`. So sánh `getClass()`, sau đó giải thích vì sao hai đối tượng không chứa đối số kiểu ở runtime.
2. Viết `class ItemBox<T>` và `class StringItemBox extends ItemBox<String>`. Kiểm tra `getTypeParameters()` của `ItemBox.class` và `getGenericSuperclass()` của `StringItemBox.class`.
3. Tạo `new ArrayList<String>() { }`, đọc superclass bằng `ParameterizedType` và so sánh với `new ArrayList<String>()` bình thường. Giải thích nguồn gốc của đối số kiểu phản chiếu.
4. Tạo `class A<T>`, `class B<U> extends A<List<U>>`, `class C extends B<Long>`. Vẽ ánh xạ kiểu qua các tầng để xác định kiểu của `A<T>` tại lớp `C`.
5. Viết hàm `checkedCopy(List<?> source, Class<E> elementType)`; thử với phần tử `String` và `Integer` để quan sát chỗ xảy ra `ClassCastException`. Thêm chính sách xử lý phần tử `null`.
6. Dùng `TypeRef<Map<String, List<Integer>>>`; so sánh với `TypeRef<Map<String, List<T>>>` tạo trong một phương thức generic. Phân biệt đối số kiểu cụ thể và biến kiểu chưa ràng buộc.

## 12. Nguyên tắc áp dụng trong Java hiện đại

Khi cần biết kiểu generic, hãy hỏi **thông tin đó nằm ở đâu**. Nếu nó được công bố ở khai báo trường, phương thức, superclass hoặc interface, dùng reflection để đọc chữ ký thích hợp. Nếu chỉ có một đối tượng thông thường tạo từ kiểu generic đã bị xóa, không có giải pháp tổng quát nào khôi phục chắc chắn đối số kiểu của biểu thức tạo đối tượng.

Đối với API mới, hãy truyền `Class<T>` khi chỉ cần lớp runtime của từng phần tử, hoặc truyền `Type`/type token khi cần mô tả cấu trúc generic lồng nhau. Sau đó kiểm tra dữ liệu theo metadata đã được cung cấp. **Tách biệt metadata của khai báo, thông tin kiểu do caller truyền và kiểm chứng dữ liệu runtime** giúp code reflection chính xác, dễ bảo trì và tránh phụ thuộc vào giả định sai về type erasure.

## Tài liệu tham khảo

- [Java Language Specification, Java SE 25 – §4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6) — quy tắc erasure cho kiểu và biến kiểu.
- [Java Language Specification, Java SE 25 – §4.7 Reifiable Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.7) — những kiểu có thể được biểu diễn đầy đủ ở runtime, liên quan đến `instanceof` và mảng.
- [Java SE 25 API – `Class.getGenericSuperclass()` và `getTypeParameters()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html) — đọc chữ ký generic của superclass và biến kiểu của khai báo lớp.
- [Java SE 25 API – `ParameterizedType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/ParameterizedType.html), [`TypeVariable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/TypeVariable.html) — phân tích đối số kiểu được khai báo và biến kiểu chưa ràng buộc.
- [Java SE 25 API – `Field.getGenericType()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Field.html#getGenericType()) — đọc chữ ký trường; [`Class.cast()`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Class.html#cast(java.lang.Object)) — kiểm tra một giá trị theo runtime class đã cung cấp.

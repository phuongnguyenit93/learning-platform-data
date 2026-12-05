# ParameterizedType và các đối số kiểu thực tế trong Java Reflection

## 1. Bài toán: lấy thông tin generic mà Class<?> không diễn đạt đủ

Generic được đưa vào Java từ Java 5 và vẫn giữ vai trò nền tảng trong những API hiện đại như collections, `Optional`, `CompletableFuture` và các thư viện ánh xạ dữ liệu. Khi lập trình với reflection, câu hỏi thường không chỉ là “trường này có kiểu gì?” mà còn là “`List` này khai báo phần tử `String` hay `Long`?”.

Giả sử có một lớp cấu hình:

```java
import java.util.List;
import java.util.Map;

public class ReportDefinition {
    private List<String> tags;
    private Map<String, List<Integer>> scores;
}
```

Hai cách đọc thông tin kiểu của trường `tags` cho kết quả với mức độ chi tiết khác nhau:

```java
import java.lang.reflect.Field;
import java.lang.reflect.Type;

Field field = ReportDefinition.class.getDeclaredField("tags");

Class<?> erased = field.getType();
Type generic = field.getGenericType();

System.out.println(erased.getTypeName());
// java.util.List

System.out.println(generic.getTypeName());
// java.util.List<java.lang.String>
```

`getType()` trả về một đối tượng `Class<?>` biểu diễn kiểu sau khi xóa thông tin generic; `getGenericType()` trả về giao diện `Type` có thể giữ lại thông tin kiểu khai báo trong chữ ký generic của class file.

Với trường `List<String>`, đối tượng `Type` thường triển khai giao diện **`java.lang.reflect.ParameterizedType`**. Qua đó, ta đọc được kiểu gốc `List` và **đối số kiểu thực tế** `String`.

> **Phạm vi bài:** Tập trung vào `ParameterizedType`, `getActualTypeArguments()`, `getRawType()` và `getOwnerType()`; cách kết hợp với `Class`, `TypeVariable`, `WildcardType`, `GenericArrayType` và ứng dụng đọc metadata. Đây đều là cơ chế chuẩn vẫn có giá trị trong Java hiện đại. Các ví dụ ưu tiên cú pháp Java 17+ để mã dễ đọc; reflection về generic xuất hiện từ Java 5.

## 2. ParameterizedType là gì?

`ParameterizedType` là một giao diện trong package `java.lang.reflect`, đại diện cho một **lần dùng kiểu có tham số kiểu được điền đối số**, chẳng hạn:

- `List<String>`: kiểu khai báo `List<E>` được dùng với đối số `String`.
- `Map<String, Integer>`: kiểu `Map<K, V>` có hai đối số `String` và `Integer`.
- `Map<String, List<Integer>>`: đối số thứ hai lại là một kiểu có tham số.
- `List<? extends Number>`: đối số là wildcard có upper bound.
- `List<T>`: đối số có thể là biến kiểu, nếu `T` được khai báo trong class hay method bao quanh.

Cần phân biệt hai thuật ngữ:

| Thuật ngữ | Ví dụ | Ý nghĩa |
|---|---|---|
| Type parameter (tham số kiểu) | `E` trong `interface List<E>` | Biến khai báo trong định nghĩa kiểu |
| Actual type argument (đối số kiểu thực tế) | `String` trong `List<String>` | Đối số được ghi ở **một chỗ sử dụng kiểu** |
| Raw type (kiểu thô) | `List` của `List<String>` | Kiểu gốc được parameterize |
| Runtime element type | Một phần tử đang nằm trong danh sách | Không tự suy được chỉ từ `ParameterizedType` |

“Thực tế” ở đây nghĩa là **đối số kiểu xuất hiện trong mô tả kiểu**. Nó **không có nghĩa** đối tượng `List` tại runtime phải chứa toàn bộ phần tử đúng kiểu; reflection đọc chữ ký kiểu chứ không kiểm định nội dung collection.

### 2.1. Ba phương thức cốt lõi

```java
public interface ParameterizedType extends java.lang.reflect.Type {
    Type[] getActualTypeArguments();
    Type getRawType();
    Type getOwnerType();
}
```

Đây là biểu diễn rút gọn các chữ ký phương thức chính để học tập, không phải định nghĩa nguồn đầy đủ của JDK.

- `getActualTypeArguments()`: trả về `Type[]` theo thứ tự các đối số kiểu tại chỗ dùng kiểu.
- `getRawType()`: trả về `Type` biểu diễn kiểu đã được parameterize; trong các trường hợp thông thường là đối tượng `Class<?>`, ví dụ `List.class`.
- `getOwnerType()`: trả về kiểu bao ngoài đối với kiểu lồng nhau, hoặc `null` nếu không có owner theo biểu diễn này.

`getActualTypeArguments()` trả về **`Type[]`**, không phải `Class<?>[]`, vì đối số có thể là wildcard, type variable, generic array hoặc một `ParameterizedType` lồng nhau.

## 3. Ví dụ đầu tiên: lấy String từ List<String>

Ví dụ độc lập sau đọc field và phân nhánh an toàn:

```java
import java.lang.reflect.Field;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.util.List;

public class GenericFieldDemo {

    static class Document {
        List<String> labels;
    }

    public static void main(String[] args) throws NoSuchFieldException {
        Field field = Document.class.getDeclaredField("labels");
        Type genericType = field.getGenericType();

        if (genericType instanceof ParameterizedType parameterized) {
            Type rawType = parameterized.getRawType();
            Type[] arguments = parameterized.getActualTypeArguments();

            System.out.println(rawType.getTypeName());
            // java.util.List

            System.out.println(arguments.length);
            // 1

            System.out.println(arguments[0].getTypeName());
            // java.lang.String

            System.out.println(arguments[0] == String.class);
            // true
        }
    }
}
```

Điểm cần nắm:

1. `Field.getGenericType()` là API lấy metadata generic của **khai báo field**.
2. Kiểm tra `instanceof ParameterizedType` trước khi ép kiểu vì không phải field nào cũng parameterized.
3. `arguments[0]` ở đây là `String.class`, tức một đối tượng `Class<?>`, vì `String` không tự có đối số generic.
4. `getActualTypeArguments()` không đọc phần tử nào của một đối tượng `List`; ta có thể phân tích field ngay cả khi chưa tạo instance của `Document`.

Cú pháp `instanceof ... variable` là pattern matching của Java hiện đại (chính thức từ Java 16); nếu viết trên Java 5 có thể dùng `instanceof` rồi ép kiểu như cách truyền thống.

## 4. Đối số kiểu thực tế không nhất thiết là Class

Lỗi điển hình khi bắt đầu làm reflection generic là ép tất cả đối số của `getActualTypeArguments()` thành `Class<?>`:

```java
// Nguy hiểm: chỉ đúng nếu phần tử thực sự được biểu diễn bởi Class.
// Class<?> elementClass =
//         (Class<?>) parameterized.getActualTypeArguments()[0];
```

Với `List<String>`, cách ép này tình cờ hợp lệ. Với `List<List<String>>`, `List<? extends Number>` hoặc `List<T>`, nó có thể gây `ClassCastException`.

Các dạng thường gặp của giao diện `Type`:

| Kiểu khai báo ví dụ | Kiểu đối tượng reflection đặc trưng |
|---|---|
| `String`, `int` hoặc `String[]` | `Class<?>` |
| `List<String>` | `ParameterizedType` |
| `List<? extends Number>`: phần tử `? extends Number` | `WildcardType` |
| `List<T>`: phần tử `T` | `TypeVariable<?>` |
| `List<String>[]` | `GenericArrayType` cho kiểu mảng generic |
| `Map<String, List<Integer>>` | `ParameterizedType` chứa `ParameterizedType` khác |

Sơ đồ tư duy:

```mermaid
flowchart TD
    A["Type"] --> B["Class<?>"]
    A --> C["ParameterizedType"]
    A --> D["TypeVariable<?>"]
    A --> E["WildcardType"]
    A --> F["GenericArrayType"]
    C --> G["getActualTypeArguments(): Type[]"]
    G --> A
```

Đây là các nhánh biểu diễn `Type` thường cần xử lý khi duyệt chữ ký generic. Khi tự xây trình phân tích, hãy đi theo **cấu trúc cây** thay vì giả định mọi nút đều là `Class<?>`.

## 5. Đọc nested generic: Map<String, List<Integer>>

Ví dụ tự chứa:

```java
import java.lang.reflect.Field;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.util.List;
import java.util.Map;

public class NestedGenerics {
    Map<String, List<Integer>> results;

    public static void main(String[] args) throws NoSuchFieldException {
        Field field = NestedGenerics.class.getDeclaredField("results");
        Type type = field.getGenericType();

        if (!(type instanceof ParameterizedType mapType)) {
            throw new IllegalStateException("Expected a parameterized Map");
        }

        System.out.println(mapType.getRawType().getTypeName());
        // java.util.Map

        Type[] mapArgs = mapType.getActualTypeArguments();

        System.out.println(mapArgs[0].getTypeName());
        // java.lang.String

        if (!(mapArgs[1] instanceof ParameterizedType listType)) {
            throw new IllegalStateException("Expected List<Integer>");
        }

        System.out.println(listType.getRawType().getTypeName());
        // java.util.List

        Type[] listArgs = listType.getActualTypeArguments();
        System.out.println(listArgs[0].getTypeName());
        // java.lang.Integer
    }
}
```

Cấu trúc được quan sát:

```text
ParameterizedType: Map<String, List<Integer>>
├─ rawType: Map.class
├─ argument[0]: Class String.class
└─ argument[1]: ParameterizedType List<Integer>
   ├─ rawType: List.class
   └─ argument[0]: Class Integer.class
```

Nếu muốn xác định kiểu của giá trị trong `Map`, phải kiểm tra `mapArgs[1]`: đây là `ParameterizedType` cho `List<Integer>`, không phải `Class<?>`. Chỉ khi đi sâu vào đối số `Integer` mới tìm thấy `Integer.class`.

**Quy tắc:** một phương thức xử lý `Type` có thể cần gọi đệ quy trên các đối số kiểu, owner và component type; độ sâu tùy cấu trúc generic.

## 6. TypeVariable: vì sao List<T> không lập tức thành List<String>?

Xét một lớp generic và một lớp con chuyên biệt:

```java
import java.util.List;

class Box<T> {
    List<T> values;
}

class StringBox extends Box<String> {
}
```

Phân tích hai vị trí:

```java
import java.lang.reflect.Field;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

Field declaredField = Box.class.getDeclaredField("values");
ParameterizedType fieldType =
        (ParameterizedType) declaredField.getGenericType();

Type argument = fieldType.getActualTypeArguments()[0];
System.out.println(argument.getTypeName());
// T

Type parent = StringBox.class.getGenericSuperclass();
System.out.println(parent.getTypeName());
// Box<java.lang.String>
```

Tại **khai báo** `Box<T>`, đối số của `List<T>` vẫn là biến kiểu `T`. `Field.getGenericType()` chỉ phản ánh `List<T>`; nó **không tự thay** `T` bằng `String` vì bạn đang truy vấn field của `Box.class`.

Tại **cạnh kế thừa** `StringBox extends Box<String>`, `getGenericSuperclass()` mới mang thông tin `String`, dưới dạng `ParameterizedType` có raw type `Box` và một đối số `String.class`.

### 6.1. Đọc TypeVariable và giới hạn

```java
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;

Type typeArgument = fieldType.getActualTypeArguments()[0];

if (typeArgument instanceof TypeVariable<?> variable) {
    System.out.println(variable.getName()); // T
    System.out.println(variable.getGenericDeclaration());
    // class Box (theo cấu trúc ở trên)

    for (Type bound : variable.getBounds()) {
        System.out.println(bound.getTypeName());
        // java.lang.Object nếu T không khai báo bound riêng
    }
}
```

Nếu khai báo `class Box<T extends Number>` thì `T` sẽ có bound `Number`. Đây là **giới hạn được khai báo**, không phải giá trị đối số kiểu của một instance bất kỳ.

### 6.2. Muốn suy ra T = String phải giải ánh xạ theo ngữ cảnh

Một trình đọc metadata muốn xác định `List<T>` trong ngữ cảnh `StringBox` cần kết hợp hai mảnh thông tin:

- `Box.class.getTypeParameters()[0]` cho biến kiểu `T`.
- `StringBox.class.getGenericSuperclass()` cho đối số `String` tại cạnh `Box<String>`.

Từ đó xây dựng ánh xạ `T → String`, rồi thay `T` bên trong `List<T>` để thu được mô tả kiểu `List<String>` trong ngữ cảnh lớp con.

Với chuỗi kế thừa dài, nhiều interface, owner type hoặc bounds phức tạp, thuật toán sẽ phải truyền và hợp thành các ánh xạ kiểu qua từng cạnh. `ParameterizedType` **chỉ cung cấp nguyên liệu reflection**, không có một phương thức chuẩn duy nhất tự động giải toàn bộ generic trong mọi ngữ cảnh.

## 7. WildcardType: đối số kiểu là ? extends và ? super

Không phải generic nào cũng chỉ định class cụ thể:

```java
import java.util.List;

class BoundsHolder {
    List<? extends Number> numbers;
    List<? super Integer> consumers;
    List<?> anything;
}
```

Phân tích field `numbers`:

```java
import java.lang.reflect.Field;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.WildcardType;

Field field = BoundsHolder.class.getDeclaredField("numbers");
ParameterizedType list =
        (ParameterizedType) field.getGenericType();

Type argument = list.getActualTypeArguments()[0];

if (argument instanceof WildcardType wildcard) {
    System.out.println(wildcard.getUpperBounds()[0].getTypeName());
    // java.lang.Number
    System.out.println(wildcard.getLowerBounds().length);
    // 0
}
```

Với `List<? super Integer>`, `getLowerBounds()` chứa `Integer.class` và `getUpperBounds()` thông thường chứa `Object.class`. Với `List<?>`, upper bound là `Object.class` và không có lower bound tường minh.

**Không được ép wildcard thành một Class cụ thể.** `? extends Number` không khẳng định danh sách là `List<Number>`; nó mô tả một ràng buộc về kiểu phần tử. Reflection chỉ cho biết ràng buộc generic được khai báo.

## 8. GenericArrayType: khi chữ ký có mảng generic

`String[]` có thể được biểu diễn bằng `Class<?>`, nhưng mảng có kiểu thành phần là generic parameterized type hoặc type variable sẽ cần `GenericArrayType`.

```java
import java.util.List;

class ArrayHolder<T> {
    List<String>[] buckets;
    T[] items;
    String[] labels;
}
```

```java
import java.lang.reflect.Field;
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.Type;

Field buckets = ArrayHolder.class.getDeclaredField("buckets");
Type bucketsType = buckets.getGenericType();

if (bucketsType instanceof GenericArrayType genericArray) {
    Type component = genericArray.getGenericComponentType();
    System.out.println(component.getTypeName());
    // java.util.List<java.lang.String>
}

Field items = ArrayHolder.class.getDeclaredField("items");
System.out.println(items.getGenericType().getTypeName());
// T[]

Field labels = ArrayHolder.class.getDeclaredField("labels");
System.out.println(labels.getGenericType() instanceof Class<?>);
// true
```

Không thể tạo trực tiếp mảng generic bằng cú pháp `new List<String>[10]` trong Java, nhưng một **khai báo trường** có kiểu `List<String>[]` là hợp lệ. Khả năng mô tả kiểu trong reflection không đồng nghĩa mọi cú pháp tạo mảng đều được phép.

Nếu cần duyệt nhiều chiều, hãy phân tích liên tiếp `GenericArrayType.getGenericComponentType()` hoặc `Class.getComponentType()` với mảng reifiable.

## 9. getRawType: thông tin nào bị loại khỏi phần kiểu gốc?

Với `Map<String, List<Integer>>`:

```java
ParameterizedType type =
        (ParameterizedType) NestedGenerics.class
                .getDeclaredField("results")
                .getGenericType();

Type raw = type.getRawType();
Type[] arguments = type.getActualTypeArguments();

System.out.println(raw == Map.class); // true
System.out.println(arguments.length); // 2
```

`raw` biểu diễn `Map` **được parameterize**; các đối số `String` và `List<Integer>` nằm ở `arguments`. Trong trường hợp kiểu khai báo Java thông thường, raw type thường là `Class<?>`:

```java
if (raw instanceof Class<?> rawClass) {
    System.out.println(rawClass.getName()); // java.util.Map
}
```

Giao diện `getRawType()` có kiểu trả về `Type`, vì vậy khi viết tiện ích tổng quát vẫn nên kiểm tra biểu diễn thực tế trước khi sử dụng API đặc thù của `Class<?>`.

**Đừng lẫn “raw type” ở reflection với khuyến khích dùng raw generic trong code mới.** Code như `List list` bỏ mất kiểm tra generic của compiler và có thể gây cảnh báo unchecked. Reflection cần tham chiếu kiểu gốc để biểu diễn cấu trúc chữ ký; ứng dụng bình thường nên tiếp tục khai báo `List<String>` hoặc generic phù hợp.

## 10. getOwnerType: generic của lớp bao ngoài

`getOwnerType()` quan trọng khi xử lý một kiểu thành viên nằm bên trong một kiểu khác. Ví dụ:

```java
class Outer<T> {
    class Inner<U> {
    }

    class NonGenericInner {
    }
}

class NestedTypes {
    Outer<String>.Inner<Integer> nested;
    Outer<String>.NonGenericInner simpleNested;
}
```

Đọc metadata:

```java
import java.lang.reflect.Field;
import java.lang.reflect.ParameterizedType;

Field field = NestedTypes.class.getDeclaredField("nested");
ParameterizedType nestedType =
        (ParameterizedType) field.getGenericType();

System.out.println(nestedType.getRawType().getTypeName());
// Outer$Inner

System.out.println(nestedType.getActualTypeArguments()[0].getTypeName());
// java.lang.Integer

System.out.println(nestedType.getOwnerType().getTypeName());
// Outer<java.lang.String>
```

`nestedType.getActualTypeArguments()` chứa các đối số của `Inner<U>`. Trong khi đó, `getOwnerType()` chứa thông tin về `Outer<String>`. Nếu chỉ đọc mảng đối số của `Inner`, bạn **bỏ sót đối số kiểu của lớp bao ngoài**.

Một trường hợp tinh tế: `Outer<String>.NonGenericInner` không khai báo type parameter riêng, nhưng phần owner vẫn là generic. Trong trường hợp biểu diễn này, `ParameterizedType` của kiểu inner có thể có `getActualTypeArguments().length == 0`; thông tin `String` nằm trong `getOwnerType()`.

Không nên suy luận “`getActualTypeArguments()` rỗng thì toàn bộ cấu trúc không có generic”. Hãy xét cả owner nếu bạn xử lý kiểu lồng nhau.

## 11. Đọc ParameterizedType từ field, method và hệ kế thừa

`ParameterizedType` không chỉ xuất hiện trên field. Nhiều API reflection trả về `Type` hoặc `Type[]` để giữ chữ ký generic:

| Vị trí cần đọc | API có giữ generic | API trả về kiểu erasure |
|---|---|---|
| Field | `Field.getGenericType()` | `Field.getType()` |
| Kiểu trả về của method | `Method.getGenericReturnType()` | `Method.getReturnType()` |
| Tham số method | `Method.getGenericParameterTypes()` | `Method.getParameterTypes()` |
| Tham số constructor | `Constructor.getGenericParameterTypes()` | `Constructor.getParameterTypes()` |
| Superclass trực tiếp | `Class.getGenericSuperclass()` | `Class.getSuperclass()` |
| Interface trực tiếp | `Class.getGenericInterfaces()` | `Class.getInterfaces()` |
| Type parameters khai báo | `Class.getTypeParameters()` | Không có đối ứng tương đương chỉ dùng Class |

Ví dụ trên method:

```java
import java.util.List;
import java.util.Map;

class ReportApi {
    public Map<String, List<Long>> load(List<Integer> ids) {
        throw new UnsupportedOperationException();
    }
}
```

```java
import java.lang.reflect.Method;
import java.lang.reflect.Type;

Method method = ReportApi.class.getDeclaredMethod("load", List.class);

Type returnType = method.getGenericReturnType();
Type[] parameterTypes = method.getGenericParameterTypes();

System.out.println(returnType.getTypeName());
// java.util.Map<java.lang.String, java.util.List<java.lang.Long>>

System.out.println(parameterTypes[0].getTypeName());
// java.util.List<java.lang.Integer>
```

Chú ý `getDeclaredMethod("load", List.class)` vẫn tra theo **`Class<?>` của tham số sau erasure**; khi đã có `Method`, `getGenericParameterTypes()` mới trả về cấu trúc generic.

Ví dụ với interface:

```java
interface Store<T> {
    void save(T value);
}

class UserStore implements Store<String> {
    public void save(String value) {
    }
}
```

```java
Type[] interfaces = UserStore.class.getGenericInterfaces();
System.out.println(interfaces[0].getTypeName());
// Store<java.lang.String>
```

`UserStore.class.getInterfaces()[0]` chỉ cho `Store.class`. `getGenericInterfaces()[0]` có thể là `ParameterizedType` với đối số `String.class`.

## 12. Type erasure: giới hạn không thể vượt qua bằng reflection

Một trong những giới hạn quan trọng nhất là **generic type erasure**: Java thông thường không lưu đối số generic của từng instance collection để bạn hỏi lại bất kỳ lúc nào.

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<>();
List<Integer> counts = new ArrayList<>();

System.out.println(names.getClass() == counts.getClass());
// true

System.out.println(names.getClass().getTypeParameters()[0].getName());
// E — tên tham số kiểu trong khai báo ArrayList<E>
```

`names.getClass()` và `counts.getClass()` đều cho `ArrayList.class`, **không phải** `ArrayList<String>` hay `ArrayList<Integer>`. `getTypeParameters()` chỉ cho biến kiểu `E` được khai báo trong `ArrayList<E>`, không cho biết chỗ sử dụng đối tượng ban đầu điền kiểu gì.

Vì sao ví dụ field trước đó lại thấy `List<String>`? Bởi vì `List<String>` nằm **trong chữ ký field đã biên dịch**, không phải vì JVM phục hồi được kiểu tham số từ chính nội dung đối tượng `List`.

| Đầu vào quan sát | Có thể biết gì? |
|---|---|
| `new ArrayList<String>().getClass()` | Biết đối tượng là `ArrayList` |
| `Field` khai báo `List<String> tags` | Biết field khai báo `List<String>` |
| `Method` khai báo trả về `Map<String, Long>` | Biết chữ ký trả về `Map<String, Long>` |
| `class StringBox extends Box<String>` | Biết mối quan hệ superclass `Box<String>` |
| Danh sách được nhận dưới kiểu `Object` mà không kèm thông tin khác | Không tự khôi phục đối số generic đã bị xóa |

**Không dùng `getActualTypeArguments()` để kiểm định dữ liệu đang nằm trong collection.** Phần tử thực tế vẫn có thể sai khi dữ liệu bị đưa vào qua raw type, reflection hoặc đoạn code unchecked. Các thư viện ánh xạ JSON cần validation và cơ chế báo lỗi thích hợp nếu dữ liệu nguồn không đáng tin cậy.

## 13. Type token: giữ lại một chữ ký generic qua subclass

Trong các API như serializer hoặc HTTP client, đôi khi bạn cần truyền một `Type` mô tả `List<SomeDto>` cho hàm xử lý. Một kỹ thuật còn dùng trong Java hiện đại là tạo **anonymous subclass** của một lớp có type parameter để giữ lại chữ ký generic tại cạnh kế thừa.

Lớp tiện ích đơn giản:

```java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

public abstract class TypeRef<T> {
    private final Type type;

    protected TypeRef() {
        Type parent = getClass().getGenericSuperclass();

        if (!(parent instanceof ParameterizedType parameterized)) {
            throw new IllegalStateException(
                    "Create a direct subclass of TypeRef<T> "
                    + "with a concrete type argument");
        }

        Type[] arguments = parameterized.getActualTypeArguments();
        if (arguments.length != 1) {
            throw new IllegalStateException("Expected one type argument");
        }

        type = arguments[0];
    }

    public final Type type() {
        return type;
    }
}
```

Cách sử dụng:

```java
import java.lang.reflect.Type;
import java.util.List;
import java.util.Map;

Type first = new TypeRef<List<String>>() {}.type();
Type second =
        new TypeRef<Map<String, List<Integer>>>() {}.type();

System.out.println(first.getTypeName());
// java.util.List<java.lang.String>

System.out.println(second.getTypeName());
// java.util.Map<java.lang.String, java.util.List<java.lang.Integer>>
```

Điểm mấu chốt: anonymous subclass giữ thông tin `TypeRef<List<String>>` tại **generic superclass**, nên constructor của `TypeRef` có thể đọc `getGenericSuperclass()`.

Giới hạn của mẫu minh họa:

- Nó dựa vào **subclass trực tiếp** và đối số kiểu có trong chữ ký. Nếu có nhiều tầng kế thừa hoặc type variable chưa giải, cần thuật toán phân giải bổ sung.
- Nó **không** làm `List<String>` có reified generic runtime hay tự kiểm tra phần tử của một collection.
- Các thư viện đã có kiểu tương đương như *type reference/type token*; nên dùng API đã được kiểm thử của thư viện khi tích hợp, thay vì sao chép một utility thiếu xử lý edge case.

## 14. Một hàm duyệt Type an toàn theo từng nhánh

Khi công cụ cần hiển thị hoặc phân tích metadata tổng quát, nên xử lý tất cả biến thể của `Type`. Ví dụ sau sử dụng API Java chuẩn và cú pháp Java 17+.

```java
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;
import java.lang.reflect.WildcardType;

public final class TypePrinter {
    private TypePrinter() {
    }

    public static void print(Type type, int depth) {
        String pad = "  ".repeat(depth);

        if (type instanceof ParameterizedType p) {
            System.out.println(pad + "parameterized: " + p.getTypeName());
            System.out.println(pad + "raw: " + p.getRawType().getTypeName());

            if (p.getOwnerType() != null) {
                System.out.println(pad + "owner:");
                print(p.getOwnerType(), depth + 1);
            }

            for (Type argument : p.getActualTypeArguments()) {
                System.out.println(pad + "argument:");
                print(argument, depth + 1);
            }
        } else if (type instanceof WildcardType w) {
            System.out.println(pad + "wildcard: " + w.getTypeName());

            for (Type upper : w.getUpperBounds()) {
                System.out.println(pad + "upper bound:");
                print(upper, depth + 1);
            }

            for (Type lower : w.getLowerBounds()) {
                System.out.println(pad + "lower bound:");
                print(lower, depth + 1);
            }
        } else if (type instanceof TypeVariable<?> v) {
            System.out.println(pad + "variable: " + v.getName());
            for (Type bound : v.getBounds()) {
                System.out.println(pad + "bound:");
                print(bound, depth + 1);
            }
        } else if (type instanceof GenericArrayType a) {
            System.out.println(pad + "generic array:");
            print(a.getGenericComponentType(), depth + 1);
        } else if (type instanceof Class<?> c) {
            System.out.println(pad + "class: " + c.getTypeName());
            if (c.isArray()) {
                System.out.println(pad + "array component:");
                print(c.getComponentType(), depth + 1);
            }
        } else {
            System.out.println(pad + "other Type: " + type.getTypeName());
        }
    }
}
```

Dùng với một field:

```java
Type type = NestedGenerics.class
        .getDeclaredField("results")
        .getGenericType();

TypePrinter.print(type, 0);
```

Hàm này cho thấy cấu trúc của kiểu, nhưng **chưa thay thế** bước kiểm tra nghiệp vụ như giới hạn chiều sâu, phát hiện type variable chưa được giải, quy tắc ánh xạ DTO hay xử lý chữ ký không hợp lệ. Trong môi trường đọc metadata do plugin không đáng tin cung cấp, giới hạn chi phí phân tích cũng là một yêu cầu vận hành.

## 15. Những lỗi thường gặp và khả năng xử lý

| Vấn đề | Nguyên nhân | Cách xử lý |
|---|---|---|
| `ClassCastException` khi cast `Type` sang `Class<?>` | Đối số là `ParameterizedType`, `WildcardType` hoặc `TypeVariable` | Kiểm tra `instanceof` từng nhánh |
| `ClassCastException` khi cast `Field.getGenericType()` sang `ParameterizedType` | Field khai báo kiểu thường như `String` hoặc raw `List` | Kiểm tra kiểu trả về trước khi cast |
| Chỉ thấy `List` thay vì `List<String>` | Dùng `Field.getType()` thay vì `Field.getGenericType()` | Dùng API `getGeneric...` |
| Chỉ thấy `T`, không thấy `String` trong lớp con | Đọc field của lớp khai báo `Box<T>` mà chưa giải type variable qua subclass | Phân tích `getGenericSuperclass()` và lập ánh xạ type variables |
| Mất `String` trong `Outer<String>.Inner<Integer>` | Chỉ đọc `getActualTypeArguments()` của `Inner` | Xem thêm `getOwnerType()` |
| Không có kiểu phần tử từ `list.getClass()` | Type erasure | Lấy metadata từ field/method/subclass hoặc truyền `Type` tường minh |
| Lỗi khi đọc generic metadata | Class file, chữ ký generic hoặc dependency không còn phù hợp | Kiểm tra binary và chữ ký; xử lý lỗi reflection phù hợp |

Các API reflection đọc chữ ký generic có thể ném các lỗi như:

- `TypeNotPresentException`: chữ ký generic tham chiếu đến kiểu không còn khả dụng.
- `MalformedParameterizedTypeException`: không thể tạo đối tượng đại diện cho một kiểu parameterized không hợp lệ.
- `GenericSignatureFormatError`: thông tin generic signature trong class file không đúng định dạng.

Đây là những tình huống cần xem xét khi hệ thống tải bytecode từ nhiều bản thư viện, dùng plugin hoặc có bước sinh class file. Không nên bắt chung mọi `Error` và tiếp tục như thể metadata hợp lệ.

### 15.1. Hai cạm bẫy kỹ thuật khác

**So sánh đối tượng Type:** Khi so sánh hai mô tả kiểu, thường dùng `equals()` và hợp đồng của các giao diện `Type`, thay vì giả định hai lần reflection luôn trả về **cùng một instance**:

```java
Type left = NestedGenerics.class
        .getDeclaredField("results").getGenericType();

Type right = NestedGenerics.class
        .getDeclaredField("results").getGenericType();

System.out.println(left.equals(right)); // true
```

**Không “ép” mất thông tin generic:** Dạng `(Class<?>) parameterized.getRawType()` chỉ giữ kiểu gốc như `List.class`. Nếu cần tạo serializer hay validator cho `List<String>`, hãy mang theo **toàn bộ `Type`** và phân tích các đối số; không nên giữ duy nhất `Class<?>` rồi kỳ vọng phục hồi `String` về sau.

## 16. Khi nào nên dùng ParameterizedType trong ứng dụng thực tế?

`ParameterizedType` có ích khi ứng dụng cần hiểu **chữ ký generic được khai báo**:

- **Serializer/deserializer:** xác định kiểu đích như `List<OrderDto>` hoặc `Map<String, OrderDto>`.
- **Dependency injection:** phân biệt các điểm tiêm `Repository<User>` và `Repository<Order>` khi framework hỗ trợ khóa kiểu generic.
- **HTTP/client libraries:** giữ kiểu phản hồi `List<ItemDto>` để ánh xạ đúng.
- **Validation/schema tooling:** đọc khai báo generic trên field hay method để xây cấu trúc dữ liệu dự kiến.
- **Plugin discovery:** đọc các interface generic mà một implementation cung cấp và kiểm tra kiểu đối số.

Ngược lại, khi chỉ cần thao tác với một `List<T>` trong code ứng dụng thông thường, generic tại **compile time** đã đủ an toàn, không cần reflection. Reflection tăng độ phức tạp và có thể phát sinh lỗi khi thay đổi binary; hãy dùng khi thật sự cần metadata lúc chạy.

Trong các ứng dụng có framework, nên ưu tiên tiện ích đọc kiểu do framework cung cấp nếu nó đã có quy tắc đầy đủ cho type variable, owner và mối quan hệ nhiều tầng; `java.lang.reflect` là nền tảng chung để hiểu và chẩn đoán các công cụ đó.

## 17. Bài thực hành có đáp án định hướng

**Tình huống:** Bạn xây dựng một tiện ích đọc khai báo kiểu cho dữ liệu báo cáo.

```java
import java.util.List;
import java.util.Map;

class DataSchema<T extends Number> {
    List<String> names;
    Map<String, List<T>> metrics;
    List<? extends Number> values;
    List<String>[] groups;
}

class IntegerSchema extends DataSchema<Integer> {
}
```

Hãy thực hiện các bước sau:

1. Đọc `DataSchema.class.getDeclaredField("names").getGenericType()`. Kiểm tra nó có là `ParameterizedType`, in `getRawType()` và phần tử đầu của `getActualTypeArguments()`.
2. Đọc field `metrics` rồi duyệt hai cấp để xác định `Map`, `String`, `List` và đối số `T`. Vì sao bạn chưa thấy `Integer` tại bước này?
3. Đọc `IntegerSchema.class.getGenericSuperclass()`, lấy đối số kiểu đầu tiên và giải thích ánh xạ `T → Integer`. Nêu vì sao `Field.getGenericType()` không tự biến `List<T>` thành `List<Integer>`.
4. Đọc `values`, xác định phần tử là `WildcardType` và tìm upper/lower bounds.
5. Đọc `groups`, tìm `GenericArrayType` và kiểu component.
6. Viết thêm `Map<String, List<Integer>> table;`. In cây `Type` bằng `TypePrinter.print(...)` và xác minh không cast mù mọi đối số thành `Class<?>`.
7. Dùng `new TypeRef<List<String>>() {}.type()` và so sánh với `new java.util.ArrayList<String>().getClass()`. Giải thích vì sao một cách giữ được `List<String>` còn cách kia chỉ thấy `ArrayList`.

**Kết quả mong đợi:**

| Biểu thức | Loại `Type`/giá trị cốt lõi |
|---|---|
| Field `names` | `ParameterizedType` = `List<String>` |
| Đối số của `names` | `Class<?>` = `String.class` |
| Đối số thứ hai của `metrics` | `ParameterizedType` = `List<T>` |
| Đối số của `List<T>` | `TypeVariable<?>` = `T` |
| Generic superclass của `IntegerSchema` | `ParameterizedType` = `DataSchema<Integer>` |
| Đối số của field `values` | `WildcardType` với upper bound `Number` |
| Field `groups` | `GenericArrayType` với component `List<String>` |

Tiêu chí tự kiểm tra: sử dụng đúng `getGeneric...`, kiểm tra `instanceof` trước khi cast, truy xuất các đối số theo thứ tự, không nhầm `type parameter` với `actual type argument`, và giải thích được giới hạn của type erasure.

## 18. Ghi nhớ trọng tâm

- `ParameterizedType` biểu diễn **một chỗ sử dụng kiểu generic có đối số**, chẳng hạn `Map<String, List<Integer>>`.
- `getActualTypeArguments()` trả về **`Type[]`**, có thể chứa `Class`, `ParameterizedType`, `TypeVariable`, `WildcardType` hoặc `GenericArrayType`.
- `getRawType()` cho kiểu gốc; `getOwnerType()` giữ thông tin lớp bao ngoài khi biểu diễn kiểu lồng nhau.
- Muốn đọc generic của field, method, superclass, interface, hãy dùng nhóm API `getGeneric...` thay vì chỉ dùng các API trả về `Class<?>`.
- `Field` khai báo `List<T>` vẫn chứa `T` ngay cả khi có subclass `Box<String>`; phải tự phân giải ánh xạ type variable theo ngữ cảnh.
- **Type erasure** có nghĩa là `list.getClass()` thường không tiết lộ `List<String>` hay `List<Integer>` của đối tượng đang chạy.
- Khi cần giữ mô tả generic ở runtime, truyền `Type` tường minh hoặc dùng type token phù hợp. Đừng đồng nhất việc có metadata với việc tự kiểm tra dữ liệu.

### Tài liệu chuẩn để tham khảo

- [Java API — ParameterizedType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/ParameterizedType.html)
- [Java API — Type](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Type.html)
- [Java API — TypeVariable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/TypeVariable.html)
- [Java API — WildcardType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/WildcardType.html)
- [Java API — GenericArrayType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/GenericArrayType.html)
- [Java Language Specification — mục 4.5, Parameterized Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5)
- [Java Language Specification — mục 4.6, Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6)

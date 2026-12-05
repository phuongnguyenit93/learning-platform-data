# `GenericArrayType` và kiểu phần tử generic trong Java Reflection

## 1. Vì sao cần `GenericArrayType`?

Java 5 đưa vào **generics** cùng API reflection để mô tả các kiểu generic được khai báo trong mã nguồn. Khi phân tích class, phương thức hoặc trường ở runtime, chúng ta cần phân biệt hai câu hỏi:

- **JVM đang dùng kiểu gì để quản lý đối tượng/mảng?** Chẳng hạn một trường kiểu `List<String>[]` có dạng mảng `List[]` sau type erasure.
- **Khai báo Java ban đầu chứa thông tin generic nào?** Cũng trường đó có kiểu phần tử mảng là `List<String>`, không chỉ `List`.

`java.lang.reflect.GenericArrayType` giải quyết câu hỏi thứ hai cho **kiểu mảng có thành phần (component type) là một kiểu tham số hóa hoặc một type variable**. Đây là một nhánh của `java.lang.reflect.Type`; nó vẫn được sử dụng trong Java hiện đại, đặc biệt ở thư viện JSON/serialization, dependency injection, schema generation, data binding và các công cụ phân tích API.

Ví dụ khai báo:

```java
import java.util.List;

class Example<T> {
    List<String>[] groups;
    T[] items;
    String[] names;
}
```

Khi đọc `Field.getGenericType()`:

- `groups` trả về một `GenericArrayType` có component là `ParameterizedType` biểu diễn `List<String>`.
- `items` trả về một `GenericArrayType` có component là `TypeVariable` biểu diễn `T`.
- `names` trả về đối tượng `Class<?>` cho `String[].class`, vì component `String` không phải kiểu generic.

**Mục tiêu sau bài học:** biết nhận diện `GenericArrayType`, lấy đúng kiểu phần tử với `getGenericComponentType()`, duyệt các lớp `Type` lồng nhau, hiểu giới hạn của type erasure và áp dụng reflection mà không nhầm kiểu khai báo với khả năng kiểm chứng dữ liệu ở runtime.

## 2. Mô hình `Type`: không phải kiểu nào cũng là `Class`

API reflection Java phân loại thông tin kiểu khai báo bằng giao diện `Type` cùng những dạng biểu diễn thường gặp:

| Dạng của `Type` | Biểu diễn | Ví dụ |
| --- | --- | --- |
| `Class<?>` | Kiểu lớp, kiểu nguyên thủy hoặc mảng có component reifiable theo dạng `Class` | `String.class`, `int[].class`, `List[].class` |
| `ParameterizedType` | Kiểu có tham số hóa | `List<String>`, `Map<String, Integer>` |
| `TypeVariable<?>` | Biến kiểu khai báo trong class hoặc method generic | `T` trong `class Holder<T>` |
| `WildcardType` | Đối số kiểu wildcard | `? extends Number` trong `List<? extends Number>` |
| `GenericArrayType` | Mảng có component là kiểu tham số hóa, type variable hoặc một generic array lồng bên trong | `List<String>[]`, `T[]`, `List<String>[][]` |

Ví dụ một trường:

```java
List<String>[] groups;
```

có cấu trúc metadata:

```text
GenericArrayType: List<String>[]
└── component: ParameterizedType: List<String>
    ├── raw type: Class: java.util.List
    └── type argument: Class: java.lang.String
```

**Chú ý hai tầng phần tử:** `getGenericComponentType()` lấy **một phần tử của mảng** (ở đây là `List<String>`), còn `getActualTypeArguments()[0]` của `ParameterizedType` lấy **tham số kiểu bên trong List** (ở đây là `String`). Không nên gọi chung cả hai là “kiểu phần tử” mà bỏ qua cấp cấu trúc.

Trong khai báo `T[]`, component là biến kiểu `T`; reflection không mặc nhiên biết `T` sẽ là `String`, `Integer` hay một kiểu khác chỉ từ khai báo.

## 3. Khác nhau giữa `Field.getType()` và `Field.getGenericType()`

Một `Field` cung cấp hai cách nhìn:

- `getType()` trả về `Class<?>` của kiểu trường sau type erasure.
- `getGenericType()` trả về `Type`, có thể chứa cấu trúc generic được lưu trong chữ ký generic của class file.

Ví dụ đầy đủ:

```java
import java.lang.reflect.Field;
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.Type;
import java.util.List;

public final class ArrayFieldDemo {
    static class Holder<T extends Number> {
        List<String>[] names;
        T[] values;
        List<T>[] batches;
        List<?>[] unknownLists;
        List[] rawLists;
        String[] plainStrings;
        List<String>[][] matrix;
    }

    public static void main(String[] args) throws NoSuchFieldException {
        show("names");
        show("values");
        show("batches");
        show("unknownLists");
        show("rawLists");
        show("plainStrings");
        show("matrix");
    }

    private static void show(String fieldName) throws NoSuchFieldException {
        Field field = Holder.class.getDeclaredField(fieldName);
        Class<?> erasedType = field.getType();
        Type genericType = field.getGenericType();

        System.out.println(fieldName);
        System.out.println("  erased  = " + erasedType.getTypeName());
        System.out.println("  generic = " + genericType.getTypeName());
        System.out.println("  generic array = "
                + (genericType instanceof GenericArrayType));
    }
}
```

Một số kết quả đáng chú ý (tên kiểu được hiển thị theo `Type.getTypeName()`):

| Trường | `getType()` (kiểu bị xóa) | `getGenericType()` | Là `GenericArrayType`? |
| --- | --- | --- | --- |
| `names` | `java.util.List[]` | `java.util.List<java.lang.String>[]` | Có |
| `values` | `java.lang.Number[]` | `T[]` | Có |
| `batches` | `java.util.List[]` | `java.util.List<T>[]` | Có |
| `unknownLists` | `java.util.List[]` | `java.util.List<?>[]` | Có |
| `rawLists` | `java.util.List[]` | `java.util.List[]` | Không |
| `plainStrings` | `java.lang.String[]` | `java.lang.String[]` | Không |
| `matrix` | `java.util.List[][]` | `java.util.List<java.lang.String>[][]` | Có |

Vì `T extends Number`, biểu diễn runtime của `T[]` dùng bound bị xóa là `Number[]`. Nếu `T` không có bound cụ thể, erasure thường là `Object` và `T[]` có runtime type tương ứng `Object[]`.

**Không nên ép trực tiếp mọi `Type` sang `Class<?>`:**

```java
Field f = Holder.class.getDeclaredField("names");
Type type = f.getGenericType();

// Class<?> c = (Class<?>) type;
// Sai khi chạy: type biểu diễn GenericArrayType, không phải Class.
```

Hãy dùng `instanceof` để phân nhánh theo từng dạng `Type`.

### 3.1. `Class.getComponentType()` dùng khi nào?

Với mảng runtime có kiểu `Class<?>`:

```java
Class<?> arrayClass = String[].class;
System.out.println(arrayClass.isArray());                  // true
System.out.println(arrayClass.getComponentType());         // class java.lang.String

Class<?> rawListArray = List[].class;
System.out.println(rawListArray.getComponentType());       // interface java.util.List
```

`Class.getComponentType()` trả về **component theo lớp runtime**, nên `List[].class.getComponentType()` chỉ cho `List.class`; nó không khôi phục `String` của khai báo `List<String>[]`.

Ngược lại, `GenericArrayType.getGenericComponentType()` trả về **`Type`**, nhờ đó có thể tiếp tục đi sâu vào tham số generic của component.

## 4. `getGenericComponentType()` hoạt động ra sao?

`GenericArrayType` cung cấp phương thức chính:

```java
Type getGenericComponentType();
```

`Type` trả về phụ thuộc vào **một cấp thành phần** của mảng:

| Kiểu mảng khai báo | Kiểu phần tử mảng | Dạng reflection của component |
| --- | --- | --- |
| `List<String>[]` | `List<String>` | `ParameterizedType` |
| `T[]` | `T` | `TypeVariable<?>` |
| `List<?>[]` | `List<?>` | `ParameterizedType` (argument là `WildcardType`) |
| `List<? extends Number>[]` | `List<? extends Number>` | `ParameterizedType` (chứa `WildcardType`) |
| `List<String>[][]` | `List<String>[]` | `GenericArrayType` ở tầng mảng bên trong |

Các ví dụ này cho thấy một phép gọi `getGenericComponentType()` **chưa chắc đã đến kiểu cuối cùng**. Đối với mảng nhiều chiều phải tiếp tục truy cập từng cấp; đối với mảng `List<T>[]` phải đi vào tham số kiểu của `List<T>`.

### 4.1. Phân tích `List<String>[]`

```java
import java.lang.reflect.Field;
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.util.List;

final class RecordStore {
    List<String>[] buckets;
}

public final class ComponentTypeDemo {
    public static void main(String[] args) throws Exception {
        Field field = RecordStore.class.getDeclaredField("buckets");
        Type whole = field.getGenericType();

        if (whole instanceof GenericArrayType) {
            GenericArrayType arrayType = (GenericArrayType) whole;

            Type component = arrayType.getGenericComponentType();
            System.out.println(component.getTypeName());
            // java.util.List<java.lang.String>

            if (component instanceof ParameterizedType) {
                ParameterizedType listType = (ParameterizedType) component;
                System.out.println(listType.getRawType().getTypeName());
                // java.util.List

                Type actualItemType = listType.getActualTypeArguments()[0];
                System.out.println(actualItemType.getTypeName());
                // java.lang.String
            }
        }
    }
}
```

Để chạy, lưu cả hai lớp cùng file `ComponentTypeDemo.java`. `RecordStore` có quyền truy cập package-private và không cần khởi tạo đối tượng để đọc **khai báo trường**.

Các bước:

1. `Field.getGenericType()` cho `GenericArrayType` biểu diễn `List<String>[]`.
2. `getGenericComponentType()` cho `ParameterizedType` biểu diễn `List<String>`.
3. `getRawType()` cho `List.class`.
4. `getActualTypeArguments()[0]` cho `String.class`.

Không có bước nào ở trên đọc hoặc xác minh **các phần tử thực tế trong một List**. Đó là thao tác phân tích chữ ký generic, không phải kiểm thử tính an toàn kiểu của dữ liệu.

### 4.2. Phân tích `T[]`

```java
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;

class Sample<T extends Number> {
    T[] values;
}
```

Lấy kiểu của trường:

```java
Type type = Sample.class.getDeclaredField("values").getGenericType();
GenericArrayType genericArray = (GenericArrayType) type;

Type component = genericArray.getGenericComponentType();
System.out.println(component instanceof TypeVariable<?>); // true

TypeVariable<?> variable = (TypeVariable<?>) component;
System.out.println(variable.getName());                    // T
System.out.println(variable.getBounds()[0].getTypeName()); // java.lang.Number
```

`getBounds()` trả về giới hạn của **type variable**, không phải kiểu mà một đối tượng cụ thể đã chọn làm `T`.

Nếu `class IntegerSample extends Sample<Integer>`, việc gọi `Sample.class.getDeclaredField("values").getGenericType()` **vẫn trả `T[]`**. Để suy ra kiểu chuyên biệt `Integer[]` theo ngữ cảnh lớp con, phải đọc `IntegerSample.class.getGenericSuperclass()` rồi **ánh xạ `T` tới `Integer`** qua cấu trúc kế thừa. Reflection không tự thay thế mọi `TypeVariable` trong chữ ký của class cha theo đối tượng thực tế.

## 5. Mảng nhiều chiều: phải duyệt nhiều tầng

Xét:

```java
import java.util.List;

class MatrixHolder {
    List<String>[][] matrix;
}
```

Cây metadata:

```text
GenericArrayType                 // List<String>[][]
└── GenericArrayType             // List<String>[]
    └── ParameterizedType        // List<String>
        ├── rawType = List.class
        └── arguments[0] = String.class
```

Ví dụ duyệt từng cấp:

```java
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.Type;

Type type = MatrixHolder.class
        .getDeclaredField("matrix")
        .getGenericType();

int dimensions = 0;
while (type instanceof GenericArrayType) {
    dimensions++;
    type = ((GenericArrayType) type).getGenericComponentType();
}

System.out.println(dimensions);       // 2
System.out.println(type.getTypeName()); // java.util.List<java.lang.String>
```

Đối với mảng có component là `Class<?>`, không được chỉ dựa vào vòng lặp `GenericArrayType`:

```java
Type plain = String[][].class;
System.out.println(plain instanceof GenericArrayType); // false
System.out.println(plain instanceof Class<?>);          // true
```

Nếu viết công cụ tổng quát để đếm chiều mảng, phải hỗ trợ **cả `GenericArrayType` lẫn `Class` là kiểu mảng**. Nếu không, công cụ sẽ đếm đúng `List<String>[][]` nhưng bỏ qua `String[][]`.

## 6. Đọc cấu trúc `Type` an toàn bằng hàm đệ quy

Đây là ví dụ công cụ đọc cấu trúc kiểu, dùng các interface chuẩn thay vì dựa vào tên class triển khai nội bộ của JDK:

```java
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.TypeVariable;
import java.lang.reflect.WildcardType;

public final class TypeExplorer {
    private TypeExplorer() {}

    public static void inspect(Type type, String indent) {
        if (type instanceof GenericArrayType) {
            GenericArrayType array = (GenericArrayType) type;
            System.out.println(indent + "GenericArrayType");
            inspect(array.getGenericComponentType(), indent + "  ");
            return;
        }

        if (type instanceof ParameterizedType) {
            ParameterizedType p = (ParameterizedType) type;
            System.out.println(indent + "ParameterizedType: "
                    + p.getRawType().getTypeName());

            Type[] args = p.getActualTypeArguments();
            for (Type arg : args) {
                inspect(arg, indent + "  ");
            }
            return;
        }

        if (type instanceof TypeVariable<?>) {
            TypeVariable<?> t = (TypeVariable<?>) type;
            System.out.println(indent + "TypeVariable: " + t.getName());
            return;
        }

        if (type instanceof WildcardType) {
            WildcardType w = (WildcardType) type;
            System.out.println(indent + "WildcardType: " + w.getTypeName());
            return;
        }

        if (type instanceof Class<?>) {
            Class<?> c = (Class<?>) type;
            if (c.isArray()) {
                System.out.println(indent + "Class array: " + c.getTypeName());
                inspect(c.getComponentType(), indent + "  ");
            } else {
                System.out.println(indent + "Class: " + c.getTypeName());
            }
            return;
        }

        throw new IllegalArgumentException("Unsupported Type: " + type);
    }
}
```

Sử dụng với lớp `ArrayFieldDemo.Holder` ở phần 3 hoặc một class có những trường tương tự:

```java
java.lang.reflect.Field field =
        ArrayFieldDemo.Holder.class.getDeclaredField("batches");

TypeExplorer.inspect(field.getGenericType(), "");
```

Đầu ra minh họa:

```text
GenericArrayType
  ParameterizedType: java.util.List
    TypeVariable: T
```

Hàm không ép tất cả kiểu về `Class` và không coi `WildcardType` là một lớp cụ thể. Với công cụ phân tích thư viện thật, có thể cần xử lý thêm `ownerType` của `ParameterizedType`, giới hạn của wildcard/type variable, trường hợp type variable tự tham chiếu như `T extends Comparable<T>` và các lỗi chữ ký generic không hợp lệ. Khi đệ quy vào bound, phải tránh vòng lặp vô hạn.

**Lưu ý về ví dụ:** `getTypeName()` thuộc giao diện `Type` trong các JDK hiện đại. Định dạng văn bản chỉ giúp đọc kết quả; nên đưa ra quyết định dựa vào **loại `Type` và các thuộc tính của nó**, không phân tích chuỗi trả về để suy luận cấu trúc.

## 7. `GenericArrayType` xuất hiện trong chữ ký phương thức

Thông tin mảng generic không chỉ nằm ở trường; nó có thể nằm ở kiểu tham số hoặc kiểu trả về của phương thức.

```java
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.Method;
import java.lang.reflect.Type;

public final class GenericMethodDemo {
    public static <E> E[] echo(E[] input) {
        return input;
    }

    public static void main(String[] args) throws NoSuchMethodException {
        Method method = GenericMethodDemo.class
                .getDeclaredMethod("echo", Object[].class);

        Type genericReturn = method.getGenericReturnType();
        Type genericParameter = method.getGenericParameterTypes()[0];

        System.out.println(genericReturn.getTypeName());    // E[]
        System.out.println(genericParameter.getTypeName()); // E[]
        System.out.println(genericReturn instanceof GenericArrayType); // true
        System.out.println(genericParameter instanceof GenericArrayType); // true
        System.out.println(method.getReturnType() == Object[].class); // true
    }
}
```

Vì `E` không có bound tường minh, erasure của `E[]` là `Object[]`. Do đó `getDeclaredMethod("echo", Object[].class)` là cách tra chữ ký runtime đúng trong ví dụ này.

| API reflection | Trả về | Có thể thấy `GenericArrayType`? |
| --- | --- | --- |
| `Field.getGenericType()` | `Type` | Có |
| `Method.getGenericReturnType()` | `Type` | Có |
| `Method.getGenericParameterTypes()` | `Type[]` | Có, trong phần tử mảng kết quả |
| `Constructor.getGenericParameterTypes()` | `Type[]` | Có |
| `Method.getReturnType()` | `Class<?>` | Không; thông tin erased runtime |
| `Method.getParameterTypes()` | `Class<?>[]` | Không; chỉ kiểu erased runtime |

Đừng nhầm **mảng chứa các `Type` của nhiều tham số** do `getGenericParameterTypes()` trả về với **một tham số có kiểu mảng generic**. Cần xem từng phần tử `Type` để biết tham số nào có kiểu `E[]`, `List<String>[]` hoặc kiểu khác.

## 8. Vì sao đọc được `List<String>[]` nhưng không tạo được `new List<String>[n]`?

Java **không cho tạo trực tiếp mảng có component không reifiable** như `List<String>`:

```java
import java.util.List;

// List<String>[] values = new List<String>[3];
// Lỗi biên dịch: generic array creation.
```

Nguyên nhân chính là sự kết hợp giữa:

- **Mảng có kiểm tra loại phần tử ở runtime**; mảng là covariant, ví dụ `String[]` có thể được gán cho `Object[]`.
- **Generic có type erasure**; runtime không giữ được toàn bộ tham số kiểu `String` trong đối tượng `List<String>`.

Nếu Java cho tạo trực tiếp `new List<String>[3]`, kiểm tra runtime của mảng vẫn chỉ thấy component raw `List`, không chứng minh được phần tử `List<?>` thực sự chứa chuỗi.

Phân biệt ba việc:

| Mã nguồn | Hợp lệ? | Ghi chú |
| --- | --- | --- |
| `List<String>[] declared;` | Có | Khai báo biến/trường kiểu generic array là hợp lệ |
| `new List<String>[3]` | Không | Tạo mảng có component không reifiable bị cấm |
| `new List<?>[3]` | Có | `List<?>` là kiểu reifiable được Java cho phép tạo mảng |
| `new List[3]` | Có, nhưng là mảng raw type | Mất thông tin tham số kiểu; tránh dùng raw khi không cần |
| `new String[3]` | Có | Mảng phần tử `String` là kiểu runtime cụ thể |
| `new T[3]` trong `class Box<T>` | Không | Không thể tạo mảng trực tiếp từ biến kiểu `T` |

Reflection có thể mô tả một khai báo `List<String>[]` vì **metadata có cấu trúc kiểu**, nhưng nó không làm Java có khả năng kiểm tra mỗi `List` chứa `String` khi chạy. `GenericArrayType` không phải một cơ chế reification.

### 8.1. Ví dụ rủi ro khi cố ép mảng generic

Đoạn sau cố tình dùng cast chưa được kiểm chứng nhằm minh họa giới hạn, **không phải cách thiết kế được khuyến nghị**:

```java
import java.util.List;

public final class UnsafeArrayDemo {
    @SuppressWarnings("unchecked")
    static List<String>[] unsafeArray() {
        return (List<String>[]) new List<?>[1];
    }

    public static void main(String[] args) {
        List<String>[] declared = unsafeArray();

        Object[] objects = declared;
        objects[0] = List.of(123); // Hợp lệ ở runtime: đối tượng là một List.

        // Mảng runtime chỉ là List[], không kiểm chứng tham số String.
        String text = declared[0].get(0); // ClassCastException.
        System.out.println(text);
    }
}
```

`@SuppressWarnings("unchecked")` chỉ tắt warning cho cast có chủ đích; không khiến mảng bảo đảm chứa `List<String>`. Đường dẫn kiểu dữ liệu bị ô nhiễm (*heap pollution*) tồn tại và có thể bị phát hiện muộn khi dùng phần tử.

**Giải pháp thông dụng:** nếu cần một tập các danh sách generic có kích thước thay đổi, ưu tiên collection có kiểu đầy đủ, ví dụ `List<List<String>>` hoặc `List<List<T>>`, tùy hợp đồng. Điều này thường đơn giản và an toàn hơn so với tạo mảng generic với cast unchecked.

### 8.2. Reflection tạo được kiểu mảng runtime nào?

`java.lang.reflect.Array.newInstance(Class<?> componentType, int length)` tạo mảng từ **Class của component runtime**:

```java
import java.lang.reflect.Array;

String[] names = (String[]) Array.newInstance(String.class, 3);
System.out.println(names.length); // 3

Object lists = Array.newInstance(java.util.List.class, 3);
System.out.println(lists.getClass().getTypeName());
// java.util.List[]
```

Lời gọi với `List.class` tạo **`List[]`**, không phải mảng runtime mang tham số `String`. Không có `Class<List<String>>` được cung cấp theo cách reify generic để truyền vào `Array.newInstance`. Ngay cả khi đọc được component `ParameterizedType` qua `GenericArrayType`, bạn vẫn chỉ có thể tạo mảng runtime theo **raw class** tương ứng, nếu dùng cơ chế này.

## 9. Type variable và ngữ cảnh lớp con: chưa tự biến `T[]` thành `String[]`

Xét:

```java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

class Box<T> {
    T[] items;
}

class StringBox extends Box<String> {
}

public final class ContextDemo {
    public static void main(String[] args) throws Exception {
        Type declared = Box.class
                .getDeclaredField("items")
                .getGenericType();

        Type parent = StringBox.class.getGenericSuperclass();

        System.out.println(declared.getTypeName()); // T[]
        System.out.println(parent.getTypeName());   // Box<java.lang.String>

        ParameterizedType p = (ParameterizedType) parent;
        System.out.println(p.getActualTypeArguments()[0].getTypeName());
        // java.lang.String
    }
}
```

Thông tin đầy đủ để giải thích `items` trong ngữ cảnh `StringBox` nằm ở **hai nơi**:

1. Khai báo trường gốc là `T[]` trong `Box<T>`.
2. Khai báo kế thừa là `Box<String>`, cho phép thiết lập ánh xạ `T → String`.

Một thư viện muốn khôi phục loại phần tử theo ngữ cảnh phải tự áp dụng ánh xạ biến kiểu, kể cả khi có **nhiều tầng kế thừa** hoặc các kiểu lồng phức tạp. Chỉ gọi `getGenericComponentType()` sẽ trả `T` mà chưa giải quyết `T` thành `String`.

Nếu dùng helper hoặc thư viện type-token để xử lý việc này, phải hiểu rõ nó hỗ trợ những dạng generic nào và điều gì xảy ra khi kiểu chưa thể xác định.

**Khác biệt về runtime:** một instance của `Box<String>` không tự mang dữ liệu `String.class` cho `T` do Java erasure. Lớp con cụ thể như `StringBox extends Box<String>` để lại một dấu vết generic trong **khai báo kế thừa**; đây là nguồn metadata, không phải tham số runtime trên mỗi đối tượng `Box<T>`.

## 10. Cách xử lý wildcard và parameterized component

Không phải component nào cũng là `List<String>` với đối số kiểu `Class<?>`. Ví dụ:

```java
import java.util.List;

final class EventArrays<T> {
    List<? extends Number>[] numericGroups;
    List<T>[] genericGroups;
}
```

Với `numericGroups`:

- Toàn mảng: `GenericArrayType`.
- Component: `ParameterizedType` của `List<? extends Number>`.
- Đối số kiểu thứ nhất: `WildcardType`, có upper bound là `Number`.

Với `genericGroups`:

- Toàn mảng: `GenericArrayType`.
- Component: `ParameterizedType` của `List<T>`.
- Đối số kiểu thứ nhất: `TypeVariable` của `T`.

Ví dụ duyệt wildcard:

```java
import java.lang.reflect.*;

Type arrayType = EventArrays.class
        .getDeclaredField("numericGroups")
        .getGenericType();

GenericArrayType array = (GenericArrayType) arrayType;
ParameterizedType component =
        (ParameterizedType) array.getGenericComponentType();

Type argument = component.getActualTypeArguments()[0];
if (argument instanceof WildcardType) {
    WildcardType wildcard = (WildcardType) argument;

    for (Type upper : wildcard.getUpperBounds()) {
        System.out.println(upper.getTypeName()); // java.lang.Number
    }
}
```

Đừng nhầm `? extends Number` là chính kiểu `Number.class`. Đây là **wildcard có giới hạn**; có thể đại diện cho nhiều subtype của `Number`. Công cụ cần giữ được tính chất wildcard khi phân tích schema hoặc xác thực hợp đồng generic.

## 11. Cách triển khai tiện ích lấy component mà không mất thông tin

Một tiện ích phân tích có thể cung cấp phương thức lấy một cấp component cho **cả hai dạng mảng**:

```java
import java.lang.reflect.GenericArrayType;
import java.lang.reflect.Type;

public final class ArrayTypeUtils {
    private ArrayTypeUtils() {}

    public static Type componentOf(Type type) {
        if (type instanceof GenericArrayType) {
            return ((GenericArrayType) type).getGenericComponentType();
        }

        if (type instanceof Class<?> && ((Class<?>) type).isArray()) {
            return ((Class<?>) type).getComponentType();
        }

        throw new IllegalArgumentException(
                "Not an array type: " + type.getTypeName());
    }
}
```

Để thử, dùng trực tiếp với kiểu mảng sẵn có và trường `RecordStore.buckets` đã khai báo ở phần 4.1:

```java
Type stringComponent = ArrayTypeUtils.componentOf(String[].class);
System.out.println(stringComponent.getTypeName()); // java.lang.String

Type listArray = RecordStore.class
        .getDeclaredField("buckets")
        .getGenericType();
Type listComponent = ArrayTypeUtils.componentOf(listArray);
System.out.println(listComponent.getTypeName());
// java.util.List<java.lang.String>
```

`RecordStore` là lớp khai báo ở phần 4.1. Phương thức `componentOf` chỉ trả về **một tầng component**; với `List<String>[][]`, gọi hai lần để đến `List<String>`.

**Chú ý:** không dùng `type.getTypeName().endsWith("[]")` để phân tích kiểu vì chuỗi chỉ là dạng hiển thị. Dùng đúng `GenericArrayType` và `Class.isArray()` để giữ ngữ nghĩa.

## 12. Ứng dụng thực tế: xây descriptor cho thư viện xử lý dữ liệu

Một thư viện đọc annotation/metadata trường để xây schema có thể gặp:

```java
import java.util.List;

final class ImportRequest<T> {
    List<String>[] tagsByBatch;
    T[] payloads;
    String[] sourceNames;
}
```

Khi đọc những trường này:

| Trường | Dữ liệu cần lưu vào descriptor | Tại sao |
| --- | --- | --- |
| `tagsByBatch` | Array → Parameterized `List<String>` → `String` | Phân biệt danh sách chuỗi với danh sách object |
| `payloads` | Array → TypeVariable `T` | Cần biết ngữ cảnh kiểu ở class sử dụng |
| `sourceNames` | Array → Class `String` | Không có generic cần phân giải |

Quy trình xử lý có thể thiết kế:

1. Dùng `Field.getGenericType()` lấy `Type` của khai báo.
2. Nếu `GenericArrayType`, lấy component qua `getGenericComponentType()`; nếu `Class` là mảng, lấy `getComponentType()`.
3. Nếu component là `ParameterizedType`, đọc raw type và từng type argument.
4. Nếu là `TypeVariable`, tìm ánh xạ theo ngữ cảnh generic thực tế; không tự giả định mọi `T` là `Object` rồi kết luận đã hiểu schema.
5. Nếu là `WildcardType`, giữ thông tin upper/lower bounds; xử lý tùy hợp đồng serializer.
6. Trước khi chuyển dữ liệu ngoài thành object, **kiểm tra cấu trúc và nội dung** theo yêu cầu nghiệp vụ; metadata không thay thế validation.
7. Xây descriptor có kiểm soát và báo lỗi khi loại kiểu không được hỗ trợ thay vì ép `Type` bừa thành `Class`.

Mô hình này cũng hữu ích khi xây framework mapping giữa JSON và object. Ví dụ một trường khai báo `List<String>[]` có đủ chữ ký để công cụ biết kỳ vọng là mảng các danh sách chuỗi; nhưng với type erasure, một mảng `List[]` chứa phần tử không phải chuỗi **vẫn có thể tồn tại** nếu mã khác dùng raw type hoặc cast unchecked. Thư viện muốn tin cậy dữ liệu phải thực hiện validation hoặc conversion thích hợp.

### 12.1. Khi nào nên dùng `Class<?>[]`, khi nào cần `Type`?

- Nếu mục tiêu là **gọi reflection theo chữ ký method runtime** hoặc tạo mảng với `Array.newInstance`, `Class<?>` thường là thông tin cần thiết.
- Nếu mục tiêu là **hiểu khai báo generic** để xây schema, sinh tài liệu hoặc xử lý dữ liệu có cấu trúc, dùng `Type` và các subtype để không mất thông tin.
- Nếu cần **đọc annotation ở vị trí type-use** trên từng cấp mảng/component, ngoài `Type` còn cần các API `AnnotatedType` như `AnnotatedArrayType` và `getAnnotatedGenericComponentType()`.

Hai nhóm API phản ánh những lớp thông tin khác nhau; không nên trộn chúng vào một đối tượng `Class<?>` duy nhất.

## 13. Những lỗi thường gặp

| Nhận định hoặc cách làm sai | Cách hiểu đúng |
| --- | --- |
| Mọi `Type` đều có thể cast sang `Class<?>` | `GenericArrayType`, `ParameterizedType`, `TypeVariable` và `WildcardType` không phải `Class` |
| `getType()` đủ để biết `List<String>[]` | `getType()` chỉ trả `List[].class`; cần `getGenericType()` |
| `getGenericComponentType()` của `List<String>[]` trả `String.class` | Nó trả `List<String>`; phải đọc `ParameterizedType.getActualTypeArguments()` |
| `List<String>[]` là khai báo không hợp lệ | Khai báo hợp lệ; **tạo trực tiếp** `new List<String>[n]` mới bị cấm |
| `List<?>[]` luôn giống `List<String>[]` | `?` là wildcard không bảo đảm mọi phần tử List chứa String |
| `String[]` luôn là `GenericArrayType` | Reflection trả `Class<?>` cho mảng thông thường |
| `List<String>[][]` chỉ cần một lần lấy component | Một lần còn `List<String>[]`; phải đi thêm một chiều |
| `T[]` trên class generic tự hiện thành `String[]` khi có một instance `Box<String>` | Erasure không giữ tham số của instance; cần ngữ cảnh khai báo cụ thể để ánh xạ T |
| `Array.newInstance(List.class, n)` tạo `List<String>[]` | Nó tạo mảng runtime `List[]`, không có thông tin String |
| Cast unchecked sang `List<String>[]` bảo đảm an toàn | Vẫn có thể heap pollution và `ClassCastException` khi đọc phần tử |
| Tách chuỗi `getTypeName()` để đọc generic là đủ | Phải đi qua mô hình `Type`/các subtype để giữ cấu trúc và bounds |
| Có metadata generic thì dữ liệu runtime chắc chắn đúng kiểu | Metadata mô tả khai báo, không kiểm chứng nội dung đối tượng ngoài |

## 14. Bài tập tự đánh giá

Cho:

```java
import java.util.List;
import java.util.Map;

class GenericShapes<T extends CharSequence> {
    T[] texts;
    List<String>[] lists;
    Map<String, Integer>[][] tables;
    List<?>[] unknowns;
    String[][] plain;
}
```

Hãy thử dự đoán trước khi xem đáp án:

1. `getGenericType()` của `texts` thuộc dạng `Type` nào? Component là dạng nào?
2. `getType()` của `texts` là mảng `Object[]`, `CharSequence[]` hay `String[]`?
3. `getGenericType()` của `lists` thuộc dạng nào? Component thuộc dạng nào? Làm sao lấy được `String`?
4. Cần mấy lần gọi `getGenericComponentType()` để đi từ `tables` đến `Map<String, Integer>`?
5. `getGenericType()` của `plain` có phải `GenericArrayType` không? Dùng API gì để lấy kiểu component?
6. `unknowns` có thể dùng `new List<?>[3]` để tạo mảng tương ứng không? Có bảo đảm từng List là `List<String>` không?
7. Một thư viện ép `Type` của `lists` trực tiếp sang `Class<?>`. Điều gì xảy ra?
8. Một lớp con `class TextShape extends GenericShapes<String>` có khiến `GenericShapes.class.getDeclaredField("texts").getGenericType()` tự thành `String[]` không?
9. Tạo mảng runtime với `Array.newInstance(Map.class, 2)` có giữ `String` và `Integer` trong `Map<String, Integer>` không?
10. Nếu serializer chỉ đọc `Field.getType()` của `tables` thì nó đã biết schema phần tử `Map<String, Integer>` chưa?

**Đáp án tham khảo:**

1. Là `GenericArrayType`, component là `TypeVariable` `T`.
2. Là `CharSequence[]` vì `T` có bound `CharSequence`.
3. Toàn mảng là `GenericArrayType`; component là `ParameterizedType` của `List<String>`. Gọi `getActualTypeArguments()[0]` để lấy `String.class`.
4. Hai lần: `Map<String, Integer>[][]` → `Map<String, Integer>[]` → `Map<String, Integer>`.
5. Không; `String[][]` được biểu diễn bằng `Class<?>`. Dùng `Class.getComponentType()` cho từng chiều mảng.
6. Có thể tạo `new List<?>[3]`, nhưng wildcard không bảo đảm nội dung các List là String.
7. `ClassCastException` khi chạy vì `Type` là một instance của `GenericArrayType`, không phải `Class`.
8. Không. Trường được khai báo bằng `T[]`; cần kết hợp chữ ký lớp cha với ngữ cảnh kế thừa để ánh xạ `T`.
9. Không; đây là mảng runtime `Map[]`, không có kiểm chứng tham số kiểu.
10. Chưa. `getType()` chỉ thấy `Map[][]`; phải đọc `getGenericType()` rồi phân tích các tầng generic.

## 15. Checklist áp dụng trong dự án Java hiện đại

Khi viết công cụ reflection có xử lý kiểu mảng:

1. **Đọc đúng nguồn:** dùng `getGenericType()` / `getGenericReturnType()` / `getGenericParameterTypes()` khi cần chữ ký generic.
2. **Tách mảng:** phân biệt `GenericArrayType` với `Class.isArray()`.
3. **Đi từng cấp:** `getGenericComponentType()` chỉ bỏ một chiều; không bỏ qua mảng lồng nhau.
4. **Tách parameterized type:** lấy raw type, actual type arguments và bounds khi cần.
5. **Xử lý biến kiểu:** đặt `TypeVariable` trong ngữ cảnh khai báo/kế thừa; không mặc nhiên cho rằng đã biết kiểu thực tế.
6. **Giữ wildcard:** phân biệt `List<?>` với `List<String>` hoặc `List<? extends Number>`.
7. **Không dùng raw class để kết luận validation:** erasure không tự kiểm chứng phần tử bên trong generic collection.
8. **Không tạo generic array bằng cast unchecked trừ khi có bất biến rõ ràng:** ưu tiên collection typed nếu đáp ứng bài toán.
9. **Sử dụng API chuẩn:** dựa trên `Type` và subtype, không phụ thuộc lớp triển khai nội bộ của JDK.
10. **Kiểm thử tình huống biên:** mảng nguyên thủy, mảng class thông thường, mảng nhiều chiều, generic array có wildcard và type variable.

## 16. Tài liệu tham khảo

- [Java SE 25 — `java.lang.reflect.GenericArrayType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/GenericArrayType.html): định nghĩa generic array và `getGenericComponentType()`.
- [Java SE 25 — `java.lang.reflect.Type`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Type.html): giao diện chung cho các cách biểu diễn kiểu.
- [Java SE 25 — `ParameterizedType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/ParameterizedType.html), [`TypeVariable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/TypeVariable.html), [`WildcardType`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/WildcardType.html): phân tích component và đối số kiểu bên trong.
- [Java SE 25 — `Field`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Field.html) và [`Method`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): các API trả về chữ ký generic.
- [JLS `4.7 — Reifiable Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.7), [JLS `10.5 — Array Store Exception](https://docs.oracle.com/javase/specs/jls/se25/html/jls-10.html#jls-10.5): nền tảng của kiểm tra mảng runtime và giới hạn khi kết hợp với erasure.
- [Java SE 25 — `java.lang.reflect.Array`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Array.html): tạo mảng runtime từ `Class`.

**Ghi nhớ:** `GenericArrayType` giúp đọc **kiểu component generic trong chữ ký Java**, không biến generics thành kiểu kiểm chứng đầy đủ ở runtime. Với `List<String>[]`, component là `List<String>` rồi mới đi vào tham số kiểu `String`; với `T[]`, component là `TypeVariable` cần ngữ cảnh để giải thích. Luôn phân biệt metadata generic với `Class` sau erasure và với dữ liệu thật trong mảng.

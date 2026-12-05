# WildcardType và giới hạn trên, giới hạn dưới

## 1. Bài toán: đọc lại ký hiệu wildcard bằng reflection

Trong Java, generic cho phép diễn đạt các hợp đồng như `List<? extends Number>`, `List<? super Integer>` hoặc `List<?>`. Các ký hiệu wildcard giúp API chấp nhận nhiều kiểu danh sách hơn mà vẫn giữ kiểm tra kiểu ở thời điểm biên dịch.

Khi viết thư viện xử lý metadata, bộ đăng ký thành phần, công cụ tạo tài liệu hoặc framework ánh xạ kiểu, đôi lúc ta cần **xem khai báo generic của một trường, tham số hoặc kiểu trả về**. Reflection cung cấp giao diện `java.lang.reflect.WildcardType` để biểu diễn dấu `?` và các giới hạn của nó.

Ví dụ, từ khai báo:

```java
List<? extends Number> values;
```

Reflection có thể lần theo cấu trúc:

```text
Field: values
└── ParameterizedType: java.util.List<? extends java.lang.Number>
    ├── raw type: java.util.List
    └── type argument[0]: WildcardType
        ├── upper bounds: [java.lang.Number]
        └── lower bounds: []
```

`WildcardType` là **mô hình về kiểu được khai báo**. Nó không phải một danh sách, cũng không tự cho biết các đối tượng thực đang nằm trong danh sách ở runtime. Đây là điểm cốt lõi khi dùng reflection với generic sau *type erasure*.

Sau bài này, bạn cần:

- Phân biệt ý nghĩa của `? extends T`, `? super T` và `?` trong generic.
- Lấy một `WildcardType` từ `Field`, `Method` hoặc một `ParameterizedType` lồng nhau.
- Giải thích đúng kết quả của `getUpperBounds()` và `getLowerBounds()`.
- Xử lý giới hạn được biểu diễn bằng `Class`, `ParameterizedType` hoặc `TypeVariable`.
- Tránh suy luận sai về kiểu runtime và không dùng reflection như cách vượt qua bảo đảm an toàn kiểu.

## 2. Ôn lại ba dạng wildcard

### 2.1. Giới hạn trên: `? extends T`

`List<? extends Number>` mô tả một danh sách có kiểu phần tử là **một kiểu chưa biết nhưng là kiểu con của `Number` hoặc chính `Number`**.

```java
import java.util.List;

static double sum(List<? extends Number> numbers) {
    double result = 0.0;
    for (Number number : numbers) {
        result += number.doubleValue();
    }
    return result;
}

double a = sum(List.of(1, 2, 3));       // List<Integer>
double b = sum(List.of(1.5, 2.5));       // List<Double>
```

Đọc phần tử dưới kiểu `Number` là hợp lệ. Nhưng **không thể tự ý thêm một `Integer` hay `Double`** vào danh sách này: kiểu phần tử thực có thể là một kiểu con khác của `Number`.

```java
static void cannotInsert(List<? extends Number> numbers) {
    Number first = numbers.get(0); // được
    // numbers.add(42);           // lỗi biên dịch
    numbers.add(null);             // hợp lệ về mặt hệ thống kiểu
}
```

Wildcard giới hạn trên thường được gọi là vị trí **producer**, vì mã nhận có thể đọc các giá trị theo kiểu giới hạn trên.

### 2.2. Giới hạn dưới: `? super T`

`List<? super Integer>` mô tả một danh sách có kiểu phần tử là **một kiểu chưa biết nhưng là `Integer` hoặc kiểu cha của `Integer`**, chẳng hạn `Number` hay `Object`.

```java
static void appendDefaults(List<? super Integer> target) {
    target.add(10);  // hợp lệ
    target.add(20);  // hợp lệ

    Object element = target.get(0); // chỉ bảo đảm đọc dưới kiểu Object
    // Integer value = target.get(0); // lỗi biên dịch
}
```

Ta có thể ghi giá trị `Integer` vào một danh sách nhận `? super Integer`. Ngược lại, khi đọc, Java chỉ bảo đảm kết quả là `Object` vì danh sách có thể là `List<Object>` và chứa những giá trị không phải `Integer`.

Wildcard giới hạn dưới thường phù hợp với vị trí **consumer**.

### 2.3. Không ghi giới hạn: `?`

`List<?>` biểu diễn danh sách mà kiểu phần tử chưa xác định. Ta có thể đọc mỗi phần tử dưới kiểu `Object`, nhưng không thêm một giá trị khác `null` khi chưa biết kiểu phần tử thực.

```java
static void describe(List<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}

describe(List.of("A", "B"));
describe(List.of(100, 200));
```

Về khía cạnh giới hạn, `?` có giới hạn trên ngầm định là `Object` và không có giới hạn dưới được khai báo. Điều đó không làm nó tương đương với `List<Object>`: `List<String>` có thể truyền vào `List<?>`, nhưng không thể tự động gán cho `List<Object>`.

| Khai báo | Có thể đọc dưới kiểu | Có thể thêm phần tử non-null |
| --- | --- | --- |
| `List<? extends Number>` | `Number` | Không, trừ khi có thêm thông tin kiểu |
| `List<? super Integer>` | `Object` | `Integer` |
| `List<?>` | `Object` | Không |

Quy tắc ghi nhớ **PECS — Producer Extends, Consumer Super** hữu ích khi thiết kế chữ ký API. Đây là quy tắc về **kiểm tra kiểu lúc biên dịch**; còn `WildcardType` giúp chúng ta **quan sát chữ ký đó qua reflection**.

## 3. WildcardType nằm ở đâu trong hệ thống reflection?

Các khai báo generic có thể gồm nhiều dạng `Type`:

| Kiểu reflection | Biểu diễn thường gặp |
| --- | --- |
| `Class<?>` | Kiểu cụ thể như `String`, `Number` hoặc raw type `List` |
| `ParameterizedType` | Kiểu được tham số hóa như `List<String>`, `Map<String, Integer>` |
| `WildcardType` | Đối số wildcard như `? extends Number`, `? super Integer`, `?` |
| `TypeVariable<?>` | Tham số kiểu được đặt tên như `T` trong `class Box<T>` |
| `GenericArrayType` | Kiểu mảng có thành phần generic không reifiable như `T[]` |

Tất cả đều là các cách biểu diễn một `java.lang.reflect.Type`. Đáng chú ý, khi gặp một khai báo `List<? extends Number>`:

- **Cả khai báo `List<? extends Number>`** là một `ParameterizedType`.
- **Đối số `? extends Number` bên trong `List`** mới là `WildcardType`.
- **Giới hạn `Number`** thường là một `Class<?>`.

Vì vậy, không ép ngay kết quả `Field.getGenericType()` sang `WildcardType`. Trước tiên, cần xác định kiểu bên ngoài, rồi đi tới đối số generic phù hợp.

```java
Type declared = field.getGenericType();

if (declared instanceof ParameterizedType parameterized) {
    Type[] arguments = parameterized.getActualTypeArguments();
    if (arguments.length > 0 && arguments[0] instanceof WildcardType wildcard) {
        // Đã tìm được wildcard của đối số generic đầu tiên.
    }
}
```

Đoạn mã dùng *pattern matching for instanceof* (cú pháp chuẩn từ Java 16) để rõ ràng hơn. Khi dùng phiên bản Java thấp hơn, có thể kiểm tra bằng `instanceof` rồi ép kiểu theo cách thông thường. API `WildcardType` vẫn là cơ chế reflection hiện đại, dù bản thân nó đã có từ Java 5.

## 4. Hai phương thức quan trọng: getUpperBounds và getLowerBounds

`WildcardType` công bố hai phương thức:

```java
Type[] getUpperBounds();
Type[] getLowerBounds();
```

Mỗi phương thức trả về **mảng `Type[]`**, không phải `Class<?>[]`. Điều này quan trọng vì một giới hạn có thể là kiểu generic lồng nhau hoặc tham số kiểu.

| Ký hiệu wildcard | `getUpperBounds()` | `getLowerBounds()` |
| --- | --- | --- |
| `? extends Number` | `[Number]` | `[]` |
| `? super Integer` | `[Object]` | `[Integer]` |
| `?` | `[Object]` | `[]` |
| `? extends Comparable<?>` | `[Comparable<?>]` | `[]` |
| `? extends T` với `T extends Number` | `[T]` | `[]` |

Khi không có giới hạn trên được ghi tường minh, `getUpperBounds()` trả về giới hạn trên ngầm định là `Object`. Khi không có giới hạn dưới, `getLowerBounds()` trả về mảng rỗng.

**Đừng nhầm `? super Integer` với “giới hạn trên là Integer”.** Ở trường hợp này, `Integer` là **giới hạn dưới**, còn giới hạn trên ngầm định vẫn là `Object`.

Một API xử lý reflection tổng quát nên duyệt mảng `Type[]` thay vì mặc định phần tử đầu là `Class<?>`. Với những khai báo wildcard phổ biến trong Java, thường ta thấy một giới hạn trên và không hoặc một giới hạn dưới, nhưng API vẫn có dạng mảng để biểu diễn cấu trúc theo hợp đồng reflection.

## 5. Ví dụ hoàn chỉnh: đọc giới hạn từ trường và tham số phương thức

Tạo tệp `WildcardReflectionDemo.java`. Ví dụ dưới đây sử dụng API JDK thuần túy và cú pháp Java hiện đại.

```java
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.lang.reflect.WildcardType;
import java.util.Arrays;
import java.util.List;
import java.util.Map;

public class WildcardReflectionDemo {

    static final class Samples {
        List<? extends Number> upper;
        List<? super Integer> lower;
        List<?> unknown;
        Map<String, List<? super Integer>> nested;

        public void copy(
                List<? extends Integer> source,
                List<? super Integer> destination) {
            destination.addAll(source);
        }
    }

    private static String names(Type[] bounds) {
        return Arrays.toString(
                Arrays.stream(bounds)
                      .map(Type::getTypeName)
                      .toArray(String[]::new));
    }

    private static void inspectWildcard(Type argument) {
        if (!(argument instanceof WildcardType wildcard)) {
            System.out.println("Not a wildcard: " + argument.getTypeName());
            return;
        }

        System.out.println("  wildcard = " + wildcard.getTypeName());
        System.out.println("  upper = " + names(wildcard.getUpperBounds()));
        System.out.println("  lower = " + names(wildcard.getLowerBounds()));
    }

    public static void main(String[] args)
            throws NoSuchFieldException, NoSuchMethodException {

        // A. Các trường List với ba loại wildcard.
        for (String fieldName : List.of("upper", "lower", "unknown")) {
            Field field = Samples.class.getDeclaredField(fieldName);
            Type genericType = field.getGenericType();

            System.out.println(fieldName + ": " + genericType.getTypeName());
            if (genericType instanceof ParameterizedType listType) {
                Type argument = listType.getActualTypeArguments()[0];
                inspectWildcard(argument);
            }
        }

        // B. Bên trong Map<String, List<? super Integer>>.
        Field nestedField = Samples.class.getDeclaredField("nested");
        ParameterizedType mapType =
                (ParameterizedType) nestedField.getGenericType();
        Type secondArgument = mapType.getActualTypeArguments()[1];
        ParameterizedType nestedList = (ParameterizedType) secondArgument;

        System.out.println("nested list: " + nestedList.getTypeName());
        inspectWildcard(nestedList.getActualTypeArguments()[0]);

        // C. Tham số phương thức: phản chiếu theo kiểu đã bị xóa (List.class).
        Method method = Samples.class.getDeclaredMethod(
                "copy", List.class, List.class);
        Type[] parameters = method.getGenericParameterTypes();

        for (int index = 0; index < parameters.length; index++) {
            ParameterizedType listType = (ParameterizedType) parameters[index];
            System.out.println("parameter " + index);
            inspectWildcard(listType.getActualTypeArguments()[0]);
        }
    }
}
```

Đầu ra quan trọng (rút gọn):

```text
upper: java.util.List<? extends java.lang.Number>
  wildcard = ? extends java.lang.Number
  upper = [java.lang.Number]
  lower = []
lower: java.util.List<? super java.lang.Integer>
  wildcard = ? super java.lang.Integer
  upper = [java.lang.Object]
  lower = [java.lang.Integer]
unknown: java.util.List<?>
  wildcard = ?
  upper = [java.lang.Object]
  lower = []
nested list: java.util.List<? super java.lang.Integer>
  wildcard = ? super java.lang.Integer
  upper = [java.lang.Object]
  lower = [java.lang.Integer]
parameter 0
  wildcard = ? extends java.lang.Integer
  upper = [java.lang.Integer]
  lower = []
parameter 1
  wildcard = ? super java.lang.Integer
  upper = [java.lang.Object]
  lower = [java.lang.Integer]
```

Phương thức `getGenericParameterTypes()` cho biết **khai báo tham số generic**, trong khi `getParameterTypes()` cho biết **kiểu tham số đã xóa**. Bởi vậy `getDeclaredMethod("copy", List.class, List.class)` là cách tìm chữ ký phản chiếu phù hợp; không thể viết `List<Integer>.class` hay `List<? super Integer>.class`.

## 6. Đọc cấu trúc generic lồng nhau

Một trường khai báo:

```java
Map<String, List<? super Integer>> nested;
```

có cấu trúc:

```text
ParameterizedType Map<String, List<? super Integer>>
├── Class String
└── ParameterizedType List<? super Integer>
    └── WildcardType ? super Integer
        ├── upper bound: Class Object
        └── lower bound: Class Integer
```

Không thể lấy wildcard trực tiếp bằng cách ép `mapType.getActualTypeArguments()[1]` thành `WildcardType`: đối số thứ hai của `Map` là **`List<? super Integer>`**, thuộc loại `ParameterizedType`.

Trên thực tế, một bộ đọc chữ ký generic nên **duyệt đệ quy** các dạng `Type`:

1. Nếu là `Class<?>`, đọc tên kiểu hoặc thông tin lớp.
2. Nếu là `ParameterizedType`, lấy raw type, owner type nếu có và duyệt từng `getActualTypeArguments()`.
3. Nếu là `WildcardType`, duyệt `getUpperBounds()` và `getLowerBounds()`.
4. Nếu là `TypeVariable<?>`, xem tên tham số và `getBounds()`.
5. Nếu là `GenericArrayType`, tiếp tục với `getGenericComponentType()`.

Cách duyệt trên giúp thư viện không bị khóa vào giả định đơn giản như “mọi giới hạn đều là `Class<?>`” hoặc “wildcard luôn ở đối số đầu tiên”.

### Trường hợp giới hạn là ParameterizedType

```java
static final class NestedBound {
    List<? extends Comparable<?>> comparableValues;
}

Field field = NestedBound.class.getDeclaredField("comparableValues");
ParameterizedType list = (ParameterizedType) field.getGenericType();
WildcardType wildcard =
        (WildcardType) list.getActualTypeArguments()[0];
Type upper = wildcard.getUpperBounds()[0];

System.out.println(upper.getTypeName());
// java.lang.Comparable<?>

System.out.println(upper instanceof ParameterizedType); // true
```

Đoạn mã này minh họa việc **giới hạn trên không nhất thiết là `Class<?>`**. Ở đây nó là `Comparable<?>`, một kiểu có tham số và chứa tiếp một wildcard.

## 7. Khi giới hạn trên chứa TypeVariable

Xét một lớp generic:

```java
class NumberContainer<T extends Number> {
    List<? extends T> data;
}

class IntegerContainer extends NumberContainer<Integer> {
}
```

Đọc khai báo tại lớp gốc:

```java
Field field = NumberContainer.class.getDeclaredField("data");
ParameterizedType list = (ParameterizedType) field.getGenericType();
WildcardType wildcard =
        (WildcardType) list.getActualTypeArguments()[0];

Type upper = wildcard.getUpperBounds()[0];
System.out.println(upper.getTypeName());               // T
System.out.println(upper instanceof java.lang.reflect.TypeVariable<?>); // true

java.lang.reflect.TypeVariable<?> variable =
        (java.lang.reflect.TypeVariable<?>) upper;
System.out.println(variable.getName());                // T
System.out.println(variable.getBounds()[0].getTypeName()); // java.lang.Number
```

Điều này rất quan trọng:

- Wildcard trong trường `data` được khai báo là `? extends T`.
- `WildcardType.getUpperBounds()[0]` trả về **`TypeVariable` mang tên `T`**, không tự thay thế thành `Number` hay `Integer`.
- Giới hạn của chính `T` có thể được đọc bằng `TypeVariable.getBounds()`.

Mặc dù `IntegerContainer` mở rộng `NumberContainer<Integer>`, việc phản chiếu trực tiếp lên khai báo trường ở `NumberContainer` vẫn cho thấy chữ ký gốc chứa `T`. Muốn suy ra `T = Integer` ở ngữ cảnh lớp con, thư viện phải phân tích thêm `IntegerContainer.class.getGenericSuperclass()` và ánh xạ các tham số kiểu qua hệ phân cấp.

```java
Type parent = IntegerContainer.class.getGenericSuperclass();
System.out.println(parent.getTypeName());
// NumberContainer<java.lang.Integer>
```

Reflection cung cấp các mảnh dữ liệu để phân tích, nhưng không tự giải toàn bộ phép thay thế kiểu qua một hệ phân cấp tùy ý. Đây là một trong những lý do các thư viện xử lý generic phức tạp phải có bộ phân giải kiểu riêng.

## 8. Liên hệ với PECS qua một ví dụ API đúng kiểu

Wildcard không chỉ là dữ liệu để quan sát bằng reflection; nó là một phần quan trọng của **hợp đồng generic**.

Ví dụ phương thức sao chép các số nguyên:

```java
import java.util.ArrayList;
import java.util.List;

static void appendIntegers(
        List<? extends Integer> source,
        List<? super Integer> destination) {
    for (Integer value : source) {
        destination.add(value);
    }
}

List<Integer> input = List.of(2, 4, 6);
List<Number> output = new ArrayList<>();

appendIntegers(input, output);
System.out.println(output); // [2, 4, 6]
```

`source` là **producer**: đọc giá trị `Integer`. `destination` là **consumer**: có thể nhận `Integer` dù có thể là danh sách `Number` hoặc `Object`.

Với thư viện tổng quát hơn, có thể nâng thành một phương thức generic:

```java
static <T> void appendAll(
        List<? extends T> source,
        List<? super T> destination) {
    for (T value : source) {
        destination.add(value);
    }
}

List<Integer> source = List.of(1, 2);
List<Number> destination = new ArrayList<>();
appendAll(source, destination);
```

Nếu dùng reflection để đọc hai tham số của `appendAll`, giới hạn của wildcard không còn là một lớp cụ thể: `getUpperBounds()` của `? extends T` chứa `TypeVariable T`, còn `getLowerBounds()` của `? super T` cũng chứa `TypeVariable T`. Đó là kết quả **đúng với chữ ký nguồn**, không phải lỗi reflection.

## 9. Type erasure và giới hạn của thông tin runtime

**Type erasure** loại bỏ phần lớn thông tin về tham số generic khỏi kiểu đối tượng lúc chạy, nhưng **chữ ký generic được khai báo** có thể còn trong metadata của class file để reflection đọc.

Phân biệt hai truy vấn sau:

```java
Field field = Samples.class.getDeclaredField("upper");

System.out.println(field.getType());         // interface java.util.List
System.out.println(field.getGenericType());  // java.util.List<? extends java.lang.Number>
```

| Truy vấn | Cho biết |
| --- | --- |
| `field.getType()` | Kiểu trường sau erasure, ở đây là `List` |
| `field.getGenericType()` | Khai báo tham số hóa `List<? extends Number>` nếu metadata generic có sẵn |
| `method.getParameterTypes()` | Kiểu runtime của các tham số theo erasure |
| `method.getGenericParameterTypes()` | Chữ ký generic của các tham số |
| `method.getReturnType()` / `getGenericReturnType()` | Kiểu trả về theo erasure / kiểu trả về có khai báo generic |

Metadata này **không chứng minh phần tử thực trong một đối tượng `List` cụ thể phù hợp với chữ ký**. Ví dụ mã dùng raw type hoặc unchecked cast có thể làm xuất hiện dữ liệu không đúng kiểu và dẫn đến `ClassCastException` khi đọc.

```java
List<Integer> numbers = new ArrayList<>();
numbers.add(5);

Class<?> runtimeClass = numbers.getClass();
System.out.println(runtimeClass.getTypeParameters().length); // 1 đối với ArrayList
```

`getTypeParameters()` ở đây nói rằng **lớp `ArrayList` được khai báo có một tham số kiểu**, không nói rằng đối tượng `numbers` hiện tại mang đối số kiểu `Integer`. Đối tượng khác như `List<String>` cũng có thể được tạo từ cùng lớp `ArrayList`.

### Có cần dùng reflection để xác thực dữ liệu không?

Không nên lấy `WildcardType` làm bằng chứng rằng nội dung collection đã được kiểm tra. Nếu dữ liệu đến từ JSON, thông điệp mạng, plugin hoặc các nguồn không đáng tin cậy, cần kiểm tra và chuyển đổi giá trị theo hợp đồng thật sự. Reflection chủ yếu cung cấp **mô tả kiểu đã khai báo**, không thay thế xác thực dữ liệu.

## 10. Những sai lầm dễ gặp

| Sai lầm | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Ép trực tiếp `field.getGenericType()` sang `WildcardType` khi khai báo `List<?>` | Kiểu ngoài là `ParameterizedType` | Lấy `getActualTypeArguments()` rồi kiểm tra `WildcardType` |
| Tưởng `? super Integer` có upper bound là `Integer` | `Integer` là **lower bound** | Đọc riêng `getLowerBounds()`, upper mặc định là `Object` |
| Cho rằng `getUpperBounds()` luôn trả `Class<?>` | Có thể chứa `ParameterizedType` hoặc `TypeVariable` | Giữ giá trị là `Type` và phân nhánh theo dạng |
| Tưởng `?` và `? extends Object` có thể phân biệt chỉ bằng hai mảng bounds | Cả hai có upper `Object` và lower rỗng | Giữ thông tin từ `getTypeName()`/chữ ký nếu cần phân biệt cách ghi |
| Tin rằng kiểu generic của một đối tượng `ArrayList<Integer>` hiện rõ ở runtime | Generic arguments của instance thường bị erasure | Dựa vào khai báo có metadata hoặc thông tin kiểu truyền tường minh |
| Dùng `List<? extends Number>` như danh sách có thể thêm mọi `Number` | Kiểu phần tử cụ thể chưa biết | Chỉ đọc theo giới hạn trên hoặc thiết kế chữ ký phù hợp |
| Xem `List<? super Integer>` như danh sách luôn chỉ chứa `Integer` | Có thể là `List<Object>` | Khi đọc, xử lý theo kiểu `Object` |
| Quên generic có thể lồng nhau | Wildcard không nhất thiết là đối số của kiểu ngoài cùng | Duyệt `ParameterizedType` đệ quy |
| Giả định reflection tự suy ra `T = Integer` khi xem trường khai báo ở lớp cha | Thông tin thế chỗ thuộc ngữ cảnh kế thừa | Phân tích `getGenericSuperclass()` và ánh xạ biến kiểu |

Trong ứng dụng có Java Platform Module System (JPMS), **đọc metadata generic của trường** bằng `getGenericType()` không cần truy cập giá trị private của trường. Tránh gọi `setAccessible(true)` chỉ để xem chữ ký; các quy tắc `opens`/`exports` và khả năng truy cập khi thao tác trên thành viên vẫn cần được tôn trọng khi sử dụng reflection sâu hơn.

## 11. Bài tập tự kiểm tra

### Bài 1. Dự đoán giới hạn

Cho các trường:

```java
List<? extends CharSequence> a;
List<? super String> b;
List<?> c;
```

Hãy ghi kết quả `getUpperBounds()` và `getLowerBounds()` của wildcard trong từng trường.

**Đáp án:**

| Trường | Upper bounds | Lower bounds |
| --- | --- | --- |
| `a` | `[CharSequence]` | `[]` |
| `b` | `[Object]` | `[String]` |
| `c` | `[Object]` | `[]` |

### Bài 2. Tìm chỗ ép kiểu sai

```java
Field field = Samples.class.getDeclaredField("lower");
// WildcardType wildcard = (WildcardType) field.getGenericType();
```

Vì sao câu bị chú thích không đúng?

**Đáp án:** `getGenericType()` của trường `List<? super Integer>` trả về `ParameterizedType` của `List`, chưa phải wildcard. Cần lấy `((ParameterizedType) field.getGenericType()).getActualTypeArguments()[0]` rồi kiểm tra và ép sang `WildcardType`.

### Bài 3. Nhìn đúng kiểu lồng nhau

```java
Map<String, List<? extends Number>> values;
```

Hãy mô tả chuỗi kiểu reflection để đọc giới hạn `Number`.

**Đáp án:** `Map<...>` là `ParameterizedType`. Đối số thứ hai là `List<? extends Number>`, một `ParameterizedType` khác. Đối số đầu tiên của `List` là `WildcardType`; từ đó gọi `getUpperBounds()` sẽ thấy `Number`.

### Bài 4. Vì sao không đọc được Integer?

```java
class Holder<T extends Number> {
    List<? extends T> entries;
}

class IntHolder extends Holder<Integer> {
}
```

Khi xem khai báo `entries` từ `Holder.class`, vì sao giới hạn trên không trực tiếp là `Integer`?

**Đáp án:** Chữ ký gốc của `entries` là `? extends T`, nên giới hạn trả về là `TypeVariable T`. Muốn thay `T` bằng `Integer`, cần phân tích ngữ cảnh `IntHolder extends Holder<Integer>` và áp dụng ánh xạ tham số kiểu; reflection không tự làm việc đó khi xem riêng khai báo trường ở lớp gốc.

### Bài 5. Thiết kế API

Bạn cần hàm nhận dữ liệu từ `List<Integer>` và đưa vào `List<Number>` hoặc `List<Object>`. Phần tử đầu vào không bị sửa, còn danh sách đích được thêm phần tử. Nên dùng wildcard nào?

**Đáp án:** Dùng `List<? extends Integer>` cho nguồn và `List<? super Integer>` cho đích. Với phương thức tổng quát có thể dùng `<T> void copy(List<? extends T> source, List<? super T> destination)`.

## 12. Tài liệu đối chiếu

- [Java SE 25 API — WildcardType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/WildcardType.html): ý nghĩa `getUpperBounds()` và `getLowerBounds()`.
- [Java SE 25 API — ParameterizedType](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/ParameterizedType.html): `getActualTypeArguments()` và các đối số generic.
- [Java SE 25 API — TypeVariable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/TypeVariable.html): khai báo và giới hạn của biến kiểu.
- [Java SE 25 API — Field](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Field.html): `getType()` và `getGenericType()`.
- [Java SE 25 API — Method](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/reflect/Method.html): `getGenericParameterTypes()`, `getGenericReturnType()`.
- [Java Language Specification — `4.5.1 Type Arguments of Parameterized Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5.1): wildcard, giới hạn trên/dưới và quan hệ kiểu.
- [Java Language Specification — `4.6 Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): ý nghĩa của erasure với generic.

**Ghi nhớ:** `WildcardType` mô tả một đối số kiểu dạng `?` trong **chữ ký generic được khai báo**. `getUpperBounds()` cho biết các giới hạn trên, `getLowerBounds()` cho biết các giới hạn dưới; `? super T` vẫn có upper ngầm định là `Object`. Khi xử lý reflection, hãy đi qua `ParameterizedType` đúng cấp, giữ dữ liệu dưới dạng `Type` và phân biệt metadata của khai báo với kiểu thực tế của giá trị lúc chạy.

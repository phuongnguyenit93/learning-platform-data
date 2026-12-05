# Giữ tính an toàn kiểu tại ranh giới reflection

**Reflection** cho phép chương trình Java tìm lớp, trường, phương thức và hàm tạo khi đang chạy, sau đó đọc hoặc gọi chúng một cách linh hoạt. Trong khi đó, **generics** giúp trình biên dịch kiểm tra quan hệ kiểu giữa các tham số và giá trị trả về. Hai cơ chế này cùng tồn tại trong Java hiện đại nhưng hoạt động ở những thời điểm khác nhau: reflection thường trao cho ta `Object`, `Class<?>` hoặc `Type`; mã ứng dụng lại muốn các kiểu cụ thể như `String`, `List<Integer>` hay `Repository<Customer>`.

**Giữ tính an toàn kiểu tại ranh giới reflection** nghĩa là biến dữ liệu và thông tin kiểu động thành một hợp đồng rõ ràng, **kiểm tra trước khi sử dụng** và giới hạn những phép ép kiểu không thể kiểm chứng. Đây là kỹ năng quan trọng khi viết bộ nạp plugin, bộ ánh xạ dữ liệu, thư viện dependency injection, xử lý cấu hình, hệ thống serialization hoặc các API generic dựa trên metadata.

Bài học tập trung vào các nền tảng đã có từ Java 5 như generics, `Class<T>`, `Class.cast`, `Class.isInstance` và metadata generic trong reflection. Những khác biệt của môi trường Java hiện đại, đặc biệt việc kiểm soát truy cập theo module, cũng được giải thích ở đúng ngữ cảnh.

## 1. Ranh giới reflection nằm ở đâu?

Xem một phương thức có kiểu trả về rõ ràng:

```java
public final class Account {
    public String getCode() {
        return "A-101";
    }
}

Account account = new Account();
String direct = account.getCode(); // Trình biên dịch biết kết quả là String.
```

Nếu gọi cùng phương thức thông qua reflection:

```java
import java.lang.reflect.Method;

Method getter = Account.class.getMethod("getCode");
Object reflected = getter.invoke(account);
// String code = reflected; // Lỗi biên dịch: Object không tự thành String.
```

`Method.invoke(...)` có kiểu trả về tĩnh là `Object`. Reflection không tự tạo ra một lời gọi generic kiểu `Method<String>`. Trình biên dịch không thể suy ra an toàn rằng một chuỗi tên phương thức `"getCode"` sẽ luôn trả về `String`.

Ta có thể ép kiểu:

```java
String code = (String) reflected;
```

Nhưng ép kiểu này phụ thuộc vào một giả định tại runtime. Nếu cấu hình khiến ta gọi một phương thức trả về `Integer`, chương trình có thể ném `ClassCastException`. Với kiểu tham số hóa như `List<String>`, vấn đề còn sâu hơn: ép kiểu sang `List<String>` **không kiểm tra được** kiểu của từng phần tử do type erasure.

Mục tiêu thiết kế là **đặt việc kiểm tra và chuyển đổi ở một nơi xác định**, sau đó trả về một giá trị có kiểu rõ ràng cho phần còn lại của ứng dụng.

## 2. Ba lớp thông tin kiểu cần phân biệt

| Lớp thông tin | Ví dụ | Nó bảo đảm điều gì? |
| --- | --- | --- |
| **Kiểu tĩnh của mã nguồn** | `List<String>` | Trình biên dịch giới hạn thao tác đọc/ghi qua tham chiếu được khai báo đúng kiểu. |
| **Kiểu runtime của đối tượng** | `ArrayList.class`, `String.class` | Có thể kiểm tra bằng `instanceof`, `Class.isInstance` hoặc `Class.cast` đối với kiểu reifiable. |
| **Metadata kiểu được khai báo** | `Field.getGenericType()` trả về mô tả `List<String>` | Cho biết chữ ký generic của trường/phương thức đã khai báo, nhưng không xác thực mọi đối tượng bên trong collection ở runtime. |

Generics trong Java chủ yếu dùng **type erasure**: nhiều đối số kiểu như `String` và `Integer` không được duy trì trong kiểu của đối tượng `ArrayList` khi chạy. Vì vậy:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
List<Integer> numbers = new ArrayList<Integer>();

System.out.println(names.getClass() == numbers.getClass()); // true
```

Hai đối tượng có cùng lớp runtime `ArrayList`. Metadata generic của **khai báo** vẫn có thể được lưu trong class file và đọc bằng reflection, nhưng metadata đó không khiến đối tượng `ArrayList` trở thành một `ArrayList<String>` riêng biệt tại runtime.

Hệ quả trong thiết kế API:

- `Object` chỉ bảo đảm giá trị có thể được xử lý dưới dạng đối tượng; cần kiểm tra thêm trước khi xem nó là `String`.
- `Class<T>` diễn đạt một kiểu runtime cụ thể, nhưng không mô tả đầy đủ `List<String>`.
- `Type` và `ParameterizedType` diễn đạt được những chữ ký generic phong phú hơn, nhưng **chỉ đọc metadata không thay thế việc kiểm tra giá trị thực tế**.

## 3. Dùng `Class<T>` làm hợp đồng kiểu ở ranh giới

Một cách cơ bản để kết nối kiểu runtime với generics là **type token** `Class<T>`: người gọi truyền cả kiểu mong muốn lẫn dữ liệu, và phương thức dùng token để kiểm tra.

```java
public final class CheckedValues {
    private CheckedValues() {
    }

    public static <T> T requireType(Object raw, Class<T> expected) {
        if (raw == null) {
            throw new IllegalArgumentException("Giá trị không được null");
        }
        return expected.cast(raw);
    }
}

Object incoming = "Java";
String value = CheckedValues.requireType(incoming, String.class);
// Integer wrong = CheckedValues.requireType(incoming, Integer.class);
// Lệnh trên ném ClassCastException khi chạy.
```

Ở đây `<T>` liên kết hai vị trí trong API: `Class<T> expected` và giá trị trả về `T`. Người gọi không cần viết ép kiểu từ `Object` sang `String`. `expected.cast(raw)` thực hiện kiểm tra kiểu runtime trước khi trả về giá trị.

### 3.1. `isInstance` và `cast` khác nhau thế nào?

```java
Object raw = Integer.valueOf(42);

boolean number = Number.class.isInstance(raw); // true
Number checked = Number.class.cast(raw);        // Nhận Number.

boolean text = String.class.isInstance(raw);   // false
// String invalid = String.class.cast(raw);     // ClassCastException
```

| Phương thức | Giá trị trả về | Cách dùng |
| --- | --- | --- |
| `Class<T>.isInstance(Object)` | `boolean` | Hỏi một đối tượng có tương thích kiểu runtime hay không. |
| `Class<T>.cast(Object)` | `T` hoặc ném `ClassCastException` | Kiểm tra và trả về kết quả có kiểu tĩnh `T`. |
| `Class<T>.isAssignableFrom(Class<?>)` | `boolean` | Kiểm tra quan hệ gán được giữa **hai lớp runtime**. |
| `Class<T>.asSubclass(Class<U>)` | `Class<? extends U>` hoặc ném `ClassCastException` | Xác nhận một lớp động thuộc hệ phân cấp kiểu mong muốn. |

Hai quy tắc liên quan tới `null` cần nắm rõ: `type.isInstance(null)` trả về `false`, còn `type.cast(null)` trả về `null`. Nếu API không cho phép thiếu dữ liệu, phải kiểm tra `null` tường minh như `requireType` ở trên; bản thân `cast` **không cấm `null`**.

Ngoài ra, `Class<T>` thích hợp nhất cho kiểu tham chiếu có thể kiểm tra ở runtime như `String.class`, `Integer.class`. Tránh dùng token kiểu nguyên thủy như `int.class` rồi giả định `cast` sẽ tự unbox một `Integer`; hãy xác định hợp đồng wrapper/primitive phù hợp ở ranh giới reflection.

## 4. Bọc lời gọi `Method.invoke` bằng một phương thức generic có kiểm tra

Khi mã gọi reflection lặp đi lặp lại, hãy cung cấp một API thể hiện kiểu kết quả:

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;

public final class ReflectiveCalls {
    private ReflectiveCalls() {
    }

    public static <R> R invokePublicNoArg(
            Object target, String methodName, Class<R> expectedType)
            throws NoSuchMethodException,
                   IllegalAccessException,
                   InvocationTargetException {

        if (target == null || methodName == null || expectedType == null) {
            throw new IllegalArgumentException("Đối số không được null");
        }

        Method method = target.getClass().getMethod(methodName);
        Object rawResult = method.invoke(target);
        return expectedType.cast(rawResult);
    }
}
```

Sử dụng:

```java
Account account = new Account();

String code = ReflectiveCalls.invokePublicNoArg(
        account, "getCode", String.class);

System.out.println(code); // A-101
```

Tại ranh giới, `Method.invoke` vẫn trả về `Object`. Lớp `ReflectiveCalls` kiểm tra và đưa về kiểu `R` dựa trên `Class<R>` mà người gọi cung cấp. Nếu phương thức thật sự trả về kiểu không phù hợp, `Class.cast` sẽ ném `ClassCastException` ngay tại ranh giới.

Các giới hạn phải được ghi trong hợp đồng API:

1. `getMethod(name)` tìm phương thức **public**, không có tham số (vì không cung cấp danh sách kiểu tham số). Phương thức không tồn tại gây `NoSuchMethodException`.
2. `invoke` có thể gây `IllegalAccessException` hoặc `InvocationTargetException` nếu không truy cập được hoặc phương thức được gọi ném ngoại lệ; không nên biến mọi ngoại lệ thành `ClassCastException`.
3. Nếu phương thức phản chiếu trả về `void`, `invoke` trả về `null`. Tương tự, phương thức trả về một giá trị tham chiếu có thể trả về `null`. `expectedType.cast` không tự từ chối kết quả đó.
4. Nếu phương thức trả về kiểu nguyên thủy như `int`, reflection trả giá trị được boxing; lúc đó `Integer.class` có thể dùng để kiểm tra kết quả.
5. Kiểm tra `Class<R>` chỉ áp dụng cho kiểu runtime **của kết quả ngoài cùng**. Với giá trị trả về là `List<String>`, dùng `List.class` không xác nhận các phần tử đều là `String`.

Ví dụ này sử dụng `Method`, `Class.cast` và cú pháp generic có sẵn từ Java 5. Trong ứng dụng thực tế, nên định nghĩa rõ xử lý ngoại lệ, các trường hợp `null` và giới hạn phương thức mà người gọi được phép truy cập.

## 5. Khi kết quả là `List<T>`: kiểm tra cả kiểu phần tử

Giả sử một plugin trả về `Object` mà ứng dụng mong đợi là một danh sách chuỗi:

```java
Object incoming = java.util.Arrays.asList("A", "B");

// Không nên dùng ở ranh giới dữ liệu chưa được kiểm chứng:
// @SuppressWarnings("unchecked")
// List<String> titles = (List<String>) incoming;
```

Một phép ép kiểu không kiểm tra `(List<String>) incoming` chỉ xác nhận, ở runtime, rằng giá trị ngoài cùng phù hợp với `List`. Nó **không đọc và kiểm tra từng phần tử**. Nếu dữ liệu thực tế là `List<Integer>`, lỗi có thể xuất hiện muộn khi chương trình lấy một phần tử thành `String`.

### 5.1. Một hàm kiểm tra và sao chép danh sách

```java
import java.util.ArrayList;
import java.util.List;

public final class ListBoundary {
    private ListBoundary() {
    }

    public static <E> List<E> verifiedCopy(
            Object raw, Class<E> elementType) {

        if (elementType == null) {
            throw new IllegalArgumentException("Thiếu kiểu phần tử");
        }
        if (!(raw instanceof List<?>)) {
            throw new IllegalArgumentException("Dữ liệu phải là List");
        }

        List<?> source = (List<?>) raw;
        List<E> result = new ArrayList<E>(source.size());

        for (Object item : source) {
            if (item == null) {
                throw new IllegalArgumentException("Không nhận phần tử null");
            }
            result.add(elementType.cast(item));
        }
        return result;
    }
}
```

Sử dụng:

```java
Object good = java.util.Arrays.asList("An", "Bình");
List<String> names = ListBoundary.verifiedCopy(good, String.class);
System.out.println(names.get(1)); // Bình

Object bad = java.util.Arrays.asList("An", Integer.valueOf(10));
// ListBoundary.verifiedCopy(bad, String.class);
// ClassCastException ở phần tử Integer ngay trong hàm kiểm tra.
```

Mẫu này giữ an toàn kiểu bằng các bước có thể kiểm chứng:

1. Kiểm tra đối tượng đầu vào có thực sự là `List<?>`.
2. Đọc mỗi phần tử dưới dạng `Object`, sau đó kiểm tra bằng `Class<E>.cast`.
3. Đưa các giá trị đã được xác minh vào `List<E>` mới.
4. Trả về danh sách mới với kiểu `E` rõ ràng mà không cần ép kiểu unchecked.

Trong ví dụ, **`null` bị cấm theo chính sách của API**. Nếu nghiệp vụ cho phép phần tử `null`, có thể xử lý riêng; đừng quên `elementType.cast(null)` sẽ trả `null` chứ không báo lỗi.

Bản sao tạo bởi `verifiedCopy` giúp tránh việc một tham chiếu tới **danh sách nguồn** thêm phần tử sai kiểu sau thời điểm kiểm tra. Đây là bản sao **nông** (*shallow copy*): bản thân đối tượng phần tử có thể vẫn thay đổi nếu chúng có trạng thái mutable. Nếu dữ liệu cần bất biến hoàn toàn hoặc chịu truy cập đồng thời, phải có chiến lược riêng.

### 5.2. `Collections.checkedList` kiểm tra kiểu khi ghi

Từ Java 5, thư viện chuẩn đã có wrapper kiểm tra kiểu động:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> backing = new ArrayList<String>();
List<String> checked = Collections.checkedList(backing, String.class);

checked.add("hợp lệ");
System.out.println(checked.get(0)); // hợp lệ
```

`checkedList` bảo vệ các thao tác chèn hoặc thay thế phần tử **đi qua wrapper**, kể cả khi mã cũ truy cập wrapper thông qua raw type. Điều này hữu ích khi phải tương tác với mã chưa chuyển hoàn toàn sang generics.

Tuy vậy:

- Wrapper **không kiểm tra lại toàn bộ các phần tử đã tồn tại** trong collection khi được tạo. Nếu collection nguồn đã bị ô nhiễm kiểu (*heap pollution*), wrapper không tự sửa dữ liệu đó.
- Những thay đổi được thực hiện trực tiếp lên **backing collection**, ngoài wrapper, không được wrapper kiểm tra.
- Wrapper không biến collection thành immutable và không thay thế cơ chế đồng bộ.

Vì thế, khi dữ liệu đi từ reflection hoặc nguồn thiếu tin cậy vào ứng dụng, **kiểm tra toàn bộ và tạo bản sao có kiểu** thường là lựa chọn rõ ràng. `checkedList` phù hợp hơn khi cần **kiểm tra các phép ghi tiếp theo** qua một giao diện collection.

## 6. `Class<T>` không mô tả đầy đủ kiểu generic lồng nhau

Ta có thể viết `String.class` hoặc `Integer.class`, nhưng không có cú pháp:

```java
// List<String>.class          // Không hợp lệ
// Map<String, Integer>.class  // Không hợp lệ
```

`List.class` cho biết lớp/giao diện runtime của danh sách, **không cho biết** tham số kiểu `String`. Vì vậy API:

```java
static <T> T parse(Object raw, Class<T> expectedType) {
    return expectedType.cast(raw);
}
```

phù hợp để kiểm tra một `String` hoặc `Integer`, nhưng **không đủ một mình** để bảo đảm `List<String>` hay `Map<String, List<Integer>>`.

| Kiểu mong đợi | `Class<T>` có đủ để kiểm tra đầy đủ? | Lựa chọn phù hợp |
| --- | --- | --- |
| `String` | Có, với giá trị khác `null` | `String.class.cast(raw)` |
| `Integer` | Có, với giá trị khác `null` | `Integer.class.cast(raw)` |
| `List<String>` | Không | Kiểm tra `List<?>`, rồi kiểm tra từng phần tử `String`. |
| `Map<String, Integer>` | Không | Kiểm tra `Map<?, ?>`, rồi kiểm tra từng khóa và giá trị. |
| `List<List<String>>` | Không | Kiểm tra đệ quy từng tầng, với chính sách `null` rõ ràng. |

Với collection lồng nhau, mã xác thực cần hiểu toàn bộ cấu trúc dữ liệu. Một `Type` hoặc type token phức hợp có thể **mô tả** cấu trúc đó; công việc **kiểm tra các giá trị thực tế** vẫn phải do thư viện hoặc ứng dụng thực hiện.

## 7. Đọc metadata generic bằng `Type` và `ParameterizedType`

Reflection không xóa sạch mọi thông tin generics khỏi class file. Những khai báo generic thường có thể được truy cập qua `Field.getGenericType()`, `Method.getGenericReturnType()` hoặc `Method.getGenericParameterTypes()`.

```java
import java.lang.reflect.Field;
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;
import java.util.ArrayList;
import java.util.List;

public final class GenericMetadataDemo {
    public static final class Settings {
        public List<String> tags = new ArrayList<String>();
    }

    public static void main(String[] args) throws Exception {
        Field field = Settings.class.getField("tags");

        System.out.println(field.getType() == List.class); // true

        Type declared = field.getGenericType();
        if (declared instanceof ParameterizedType) {
            ParameterizedType parameterized = (ParameterizedType) declared;
            Type raw = parameterized.getRawType();
            Type element = parameterized.getActualTypeArguments()[0];

            System.out.println(raw);     // interface java.util.List
            System.out.println(element); // class java.lang.String
        }
    }
}
```

`getType()` cho kiểu runtime `List.class`, còn `getGenericType()` mô tả kiểu **đã khai báo** `List<String>`. Đây là thông tin hữu ích để xây mapper hoặc validator, nhưng không có nghĩa giá trị trong `tags` chắc chắn đang chứa toàn chuỗi nếu một tác nhân khác đã ghi dữ liệu không an toàn qua reflection hoặc raw type.

### 7.1. Một giá trị `Type` có thể mang nhiều dạng

| Dạng của `Type` | Ví dụ khai báo | Ý nghĩa |
| --- | --- | --- |
| `Class<?>` | `String` hoặc kiểu mảng reifiable | Một kiểu runtime cụ thể. |
| `ParameterizedType` | `List<String>` | Kiểu tham số hóa gồm raw type và đối số kiểu. |
| `TypeVariable<?>` | `T` trong `class Box<T>` | Biến kiểu do lớp/phương thức khai báo. |
| `WildcardType` | `? extends Number` | Wildcard với cận trên/dưới. |
| `GenericArrayType` | `T[]` khi `T` là biến kiểu | Kiểu mảng có thành phần không reifiable. |

Đừng ép mọi `Type` thành `Class<?>`:

```java
Type type = field.getGenericType();
// Class<?> cls = (Class<?>) type; // Có thể ném ClassCastException.

if (type instanceof ParameterizedType) {
    // Phân tích raw type và đối số kiểu có cấu trúc.
}
```

Khi viết mã phân tích metadata, cần kiểm tra dạng `Type` trước khi xử lý. Thông tin của một generic method có thể chứa `TypeVariable`; metadata wildcard có thể chứa các cận khác nhau. Không phải mọi kiểu metadata đều suy về được một `Class<?>` duy nhất.

### 7.2. Metadata không phải chứng cứ dữ liệu sạch

Giả sử trường được khai báo:

```java
class Configuration {
    public List<String> tags = new ArrayList<String>();
}
```

`Field.getGenericType()` có thể báo rằng `tags` được khai báo `List<String>`. Nhưng `Field.set(Object target, Object value)` kiểm tra kiểu trường ở runtime theo lớp thành phần được biểu diễn, về cơ bản là `List` đối với ví dụ này. Một `List<Integer>` cũng là một `List` runtime, nên việc đưa nó vào thông qua reflection có thể phá vỡ hợp đồng generic mà không bị chặn ở bước gán trường.

Vì vậy, khi nhận một giá trị qua `Field.get(...)`, mã an toàn phải xác nhận **hình dạng và nội dung** của dữ liệu (chẳng hạn với `verifiedCopy`), nhất là khi dữ liệu có thể đến từ plugin, mapping động hoặc mã cũ.

## 8. Thiết kế registry generic bằng khóa `Class<T>`

Một mẫu thiết kế thực tế là lưu nhiều loại dịch vụ/giá trị trong cùng một registry nhưng giữ giao diện đọc/ghi có kiểu:

```java
import java.util.HashMap;
import java.util.Map;

public final class TypedRegistry {
    private final Map<Class<?>, Object> values =
            new HashMap<Class<?>, Object>();

    public <T> void put(Class<T> key, T value) {
        if (key == null) {
            throw new IllegalArgumentException("Key không được null");
        }
        values.put(key, key.cast(value));
    }

    public <T> T get(Class<T> key) {
        if (key == null) {
            throw new IllegalArgumentException("Key không được null");
        }
        return key.cast(values.get(key));
    }
}
```

Sử dụng:

```java
TypedRegistry registry = new TypedRegistry();
registry.put(String.class, "ready");
registry.put(Integer.class, Integer.valueOf(2026));

String status = registry.get(String.class);
Integer year = registry.get(Integer.class);
```

`put` sử dụng `Class<T>` để ràng buộc kiểu giá trị với kiểu khóa ngay tại điểm ghi; `get` dùng lại token để kiểm tra giá trị trước khi trả về `T`. Cách triển khai này không cần ép kiểu unchecked trong lớp registry.

Giới hạn: `Map<Class<?>, Object>` chỉ phân biệt khóa theo **lớp runtime**. Không thể dùng một token `List<String>.class` và một token `List<Integer>.class` để lưu hai giá trị cùng raw type `List`: những class literal đó không tồn tại. Nếu cần khóa mang kiểu tham số hóa, API phải dùng một mô tả kiểu phong phú hơn `Class<T>`, đồng thời xác thực giá trị theo mô tả đó. Ví dụ trên cũng cho phép lưu `null` nếu không thêm quy tắc riêng.

## 9. Nạp lớp động: kiểm tra quan hệ kế thừa trước khi khởi tạo

Khi tên lớp đến từ cấu hình, `Class.forName(...)` trả về `Class<?>`. Thay vì ép kiểu trực tiếp, hãy dùng `asSubclass` để kiểm tra một lớp có thuộc hợp đồng plugin được yêu cầu hay không.

Giả sử ứng dụng có một giao diện:

```java
public interface Task {
    void run();
}
```

Một bộ nạp plugin có thể làm như sau:

```java
public static Task createTask(String className) throws Exception {
    Class<?> loaded = Class.forName(className);
    Class<? extends Task> taskType = loaded.asSubclass(Task.class);
    return taskType.getDeclaredConstructor().newInstance();
}
```

Ở bước `asSubclass(Task.class)`, runtime xác nhận lớp được nạp triển khai `Task`; nếu không, nó ném `ClassCastException` trước khi tạo đối tượng. `Class<? extends Task>` giúp phần mã sau giữ quan hệ kiểu với `Task`.

Trong thực tế, lớp plugin phải có constructor không tham số có thể truy cập, không phải lớp trừu tượng và được phép sử dụng trong phạm vi module của chương trình. `getDeclaredConstructor().newInstance()` có thể phát sinh các ngoại lệ reflection; đoạn mã để `throws Exception` nhằm tập trung vào kiểm tra kiểu. Hãy dùng xử lý ngoại lệ cụ thể hơn ở API sản phẩm.

**Chú ý về Java hiện đại:** từ khi có hệ thống module (Java 9+), reflection chịu những quy tắc truy cập mạnh hơn; các JDK hiện đại giới hạn truy cập sâu tới thành phần không được mở. Không nên mặc định `setAccessible(true)` luôn thành công. Ưu tiên giao diện public được thiết kế rõ ràng và cấu hình `exports`/`opens` phù hợp khi thật sự cần truy cập phản chiếu.

`asSubclass(Task.class)` chỉ kiểm tra quan hệ runtime với `Task`. Nếu hệ thống có `Handler<T>` và muốn bảo đảm đối tượng phù hợp `Handler<String>`, việc kiểm tra raw interface `Handler.class` vẫn **không chứng minh** tham số kiểu `String`. Cần một hợp đồng bổ sung hoặc cơ chế xác thực dữ liệu tại ranh giới.

## 10. Ví dụ hoàn chỉnh: đọc kết quả reflection và xác thực danh sách

Ví dụ sau sử dụng API có từ Java 5, đưa các quy tắc trên vào một chương trình chạy độc lập. Lưu nội dung thành `ReflectionBoundaryDemo.java`.

```java
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class ReflectionBoundaryDemo {
    private ReflectionBoundaryDemo() {
    }

    public static final class Catalog {
        public String title() {
            return "Java 5";
        }

        public List<String> tags() {
            return Arrays.asList("generics", "reflection");
        }
    }

    public static <R> R invokeNoArg(
            Object target, String name, Class<R> expectedType)
            throws NoSuchMethodException,
                   IllegalAccessException,
                   InvocationTargetException {

        if (target == null || name == null || expectedType == null) {
            throw new IllegalArgumentException("Đối số không được null");
        }

        Method method = target.getClass().getMethod(name);
        Object raw = method.invoke(target);
        return expectedType.cast(raw);
    }

    public static <E> List<E> verifiedCopy(
            Object raw, Class<E> elementType) {

        if (elementType == null || !(raw instanceof List<?>)) {
            throw new IllegalArgumentException("Sai kiểu danh sách");
        }

        List<?> input = (List<?>) raw;
        List<E> output = new ArrayList<E>(input.size());
        for (Object item : input) {
            if (item == null) {
                throw new IllegalArgumentException("Phần tử null");
            }
            output.add(elementType.cast(item));
        }
        return output;
    }

    public static void main(String[] args) throws Exception {
        Catalog catalog = new Catalog();

        // Ranh giới 1: phương thức trả Object -> String.
        String title = invokeNoArg(catalog, "title", String.class);

        // Ranh giới 2: phương thức trả Object -> kiểm tra List<String>.
        Object rawTags = catalog.getClass()
                .getMethod("tags").invoke(catalog);
        List<String> tags = verifiedCopy(rawTags, String.class);

        System.out.println(title); // Java 5
        System.out.println(tags);  // [generics, reflection]

        // Kiểm tra sai kiểu ngay ở điểm phản chiếu.
        try {
            invokeNoArg(catalog, "title", Integer.class);
        } catch (ClassCastException expected) {
            System.out.println("Đã phát hiện kiểu kết quả không phù hợp");
        }
    }
}
```

Kết quả:

```text
Java 5
[generics, reflection]
Đã phát hiện kiểu kết quả không phù hợp
```

Phân tích theo ranh giới:

1. `getMethod("title")` tìm một phương thức public không tham số; `invoke` trả về `Object`.
2. `invokeNoArg(..., String.class)` thực hiện `Class.cast` để trả một `String` có kiểm tra.
3. `getMethod("tags").invoke(...)` vẫn chỉ trả về `Object`, mặc dù khai báo của phương thức là `List<String>`.
4. `verifiedCopy(..., String.class)` kiểm tra lớp ngoài cùng, mỗi phần tử và tạo danh sách mới; vì thế phần còn lại của ứng dụng được sử dụng một `List<String>` đã xác thực.
5. Khi cố nhận `Integer` từ phương thức trả `String`, lỗi xuất hiện ngay trong wrapper reflection thay vì lan xa tới mã nghiệp vụ.

Ví dụ cố ý không dùng `@SuppressWarnings("unchecked")`: thiết kế dùng token cho giá trị đơn và xác thực phần tử cho collection. Một ứng dụng lớn có thể trừu tượng hóa thêm phần tạo validator, nhưng vẫn phải giữ cùng nguyên tắc **kiểm tra dữ liệu trước khi công bố kiểu**.

## 11. Những sai lầm phổ biến tại ranh giới reflection

| Tình huống | Vấn đề | Cách thiết kế phù hợp |
| --- | --- | --- |
| `(T) method.invoke(target)` trong phương thức generic | Ép kiểu sang `T` có thể phát cảnh báo unchecked do type erasure; không xác minh được `T` tại runtime. | Nhận `Class<T>` rồi dùng `type.cast(...)` nếu `T` reifiable. |
| `(List<String>) field.get(target)` | Chỉ kiểm tra raw `List`, không kiểm tra phần tử. | Đọc thành `Object`, kiểm tra `List<?>`, xác thực từng phần tử. |
| `List.class.cast(raw)` rồi coi kết quả là `List<Integer>` | `List.class` không mang đối số kiểu `Integer`. | Xác thực `Integer` ở từng phần tử hoặc dùng validator cho cấu trúc phức hợp. |
| `(Class<T>) Class.forName(className)` | Ép kiểu không kiểm tra có thể che giấu lớp sai hợp đồng. | Với quan hệ kế thừa runtime, dùng `asSubclass(Base.class)`. |
| `(Class<?>) field.getGenericType()` | `Type` có thể là `ParameterizedType`, `TypeVariable`, `WildcardType` hoặc `GenericArrayType`. | Kiểm tra dạng `Type` trước khi phân tích. |
| Tin rằng `getGenericReturnType()` xác nhận dữ liệu kết quả | Metadata mô tả khai báo, không tự kiểm tra dữ liệu do mã không an toàn tạo ra. | Xác thực giá trị trả về theo hợp đồng kỳ vọng. |
| Dùng `@SuppressWarnings("unchecked")` cho toàn lớp | Che khuất cả những cảnh báo mới, làm khó đánh giá rủi ro. | Thiết kế để tránh cast; nếu bất khả kháng, khoanh vùng và chứng minh bất biến. |
| Cho rằng `Class.cast(null)` ném lỗi | `cast(null)` trả `null`. | Đặt quy tắc xử lý `null` rõ ràng tại ranh giới. |
| Cho rằng `Collections.checkedList` làm sạch dữ liệu cũ | Wrapper chỉ kiểm tra thao tác ghi qua nó. | Kiểm tra toàn bộ dữ liệu nguồn và sao chép khi cần. |
| Giả định reflection luôn truy cập được trường private | Module và quyền truy cập có thể ngăn reflection. | Thiết kế API public hoặc mở quyền truy cập đúng chủ đích. |
| Sau khi kiểm tra danh sách, tiếp tục chia sẻ danh sách nguồn mutable | Một bên khác có thể thay đổi dữ liệu sau kiểm tra. | Tạo bản sao, xác định ownership và chiến lược đồng bộ. |

### Khi nào một ép kiểu unchecked có thể chấp nhận?

Một số thư viện cần biểu diễn các quan hệ kiểu mà runtime không thể kiểm tra đầy đủ. Khi đó, ép kiểu unchecked đôi khi là chi tiết triển khai khó tránh. Tuy nhiên, nó chỉ nên tồn tại ở **một nơi nhỏ, được kiểm soát**, với một bất biến có thể giải thích và kiểm tra được.

Ví dụ, một registry nội bộ chỉ lưu giá trị sau khi xác thực bằng token có thể giữ được một bất biến an toàn nếu không có đường ghi nào bỏ qua kiểm tra. Nhưng **chỉ viết annotation `@SuppressWarnings("unchecked")` không tạo ra bất biến đó**. Một API mới nên ưu tiên `Class.cast`, xác thực nội dung collection và cấu trúc dữ liệu có kiểu thay vì dùng cast để chuyển mọi rủi ro sang mã gọi.

## 12. Tự kiểm tra và vận dụng

### Câu 1. `Class.cast` có xác nhận `List<String>` không?

```java
Object raw = java.util.Arrays.asList(1, 2, 3);
java.util.List<?> list = java.util.List.class.cast(raw);
```

**Đáp án:** Không. `List.class.cast(raw)` chỉ chứng minh `raw` phù hợp với `List` tại runtime. Danh sách thực tế có thể chứa `Integer`. Muốn có `List<String>`, phải xác thực từng phần tử và xác định chính sách `null`.

### Câu 2. Metadata có thể nói `List<String>` nhưng dữ liệu sai không?

Một trường khai báo `public List<String> tags;` có metadata `List<String>`. Một thư viện dùng raw type hoặc reflection ghi một `List<Integer>` vào trường đó. Lúc đọc lại, liệu `Field.getGenericType()` phát hiện lỗi dữ liệu không?

**Đáp án:** Không. `getGenericType()` mô tả khai báo của trường. Nó không duyệt và xác minh giá trị bên trong danh sách. Cần xác thực dữ liệu thực tế tại ranh giới đọc.

### Câu 3. Phương thức nào giải quyết ranh giới `Object` tốt hơn?

```java
// Cách A
static <T> T castUnchecked(Object value) {
    return (T) value;
}

// Cách B
static <T> T checked(Object value, Class<T> type) {
    return type.cast(value);
}
```

**Đáp án:** Cách B cung cấp token kiểm tra kiểu runtime ngay trong phương thức và trả về `T`. Cách A phải dựa vào giả định về `T` đã bị erasure, phát cảnh báo unchecked và có thể chuyển lỗi tới một vị trí sử dụng sau đó. Cả hai đều cần hợp đồng riêng nếu cho phép hoặc cấm `null`.

### Câu 4. Kiểm tra `null` ở đâu?

```java
String text = String.class.cast(null);
```

**Đáp án:** Lệnh hợp lệ và `text` bằng `null`. Nếu dữ liệu đầu vào bắt buộc có giá trị, kiểm tra `raw == null` trước khi gọi `cast` và ném ngoại lệ phù hợp.

### Câu 5. Viết hàm nhận `Map<?, ?>` và kiểm tra thành `Map<String, Integer>`

Một hướng giải quyết an toàn là tạo `Map<String, Integer>` mới, duyệt từng cặp khóa/giá trị bằng `Map.Entry<?, ?>`, xác thực `String.class.cast(entry.getKey())` và `Integer.class.cast(entry.getValue())`, rồi mới chèn cặp đã xác minh. Cần quyết định rõ chính sách với `null` và với một bản đồ nguồn có thể bị thay đổi đồng thời. Ý tưởng này mở rộng trực tiếp từ `verifiedCopy` cho danh sách.

## 13. Ghi nhớ để áp dụng

Trong thiết kế generic API có reflection, hãy phân biệt **kiểu được khai báo**, **kiểu runtime có thể kiểm tra** và **nội dung thực tế của giá trị**. `Class<T>` và `Class.cast` giúp kiểm tra một đối tượng theo kiểu runtime; `Type` cùng `ParameterizedType` giúp mô tả chữ ký generic; validator theo cấu trúc giúp xác minh collection có đúng kiểu phần tử.

Đặt việc kiểm tra ở ranh giới, trả dữ liệu có kiểu rõ ràng cho phần còn lại của ứng dụng, xác định chính sách `null` và tránh để phép ép kiểu unchecked lan rộng. Những nguyên tắc đó kết nối generics và reflection từ Java 5 với các bài toán plugin, metadata, collections và API hiện đại mà vẫn giữ được tính an toàn kiểu trong phạm vi Java có thể bảo đảm.

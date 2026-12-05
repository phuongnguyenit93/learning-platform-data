# Thiết kế vùng lưu trữ phân biệt dữ liệu bằng `Class<T>`

Khi một ứng dụng cần lưu nhiều đối tượng thuộc **các kiểu khác nhau**, đôi khi ta muốn lấy chúng ra bằng chính kiểu dữ liệu thay vì bằng một khóa chuỗi. Chẳng hạn, một vùng lưu trữ chứa một đối tượng cấu hình, một bộ đếm và một tên hiển thị: người gọi chỉ cần yêu cầu `Configuration.class`, `Integer.class` hoặc `String.class` là nhận lại giá trị có kiểu phù hợp.

Trong Java, có thể xây dựng API như vậy bằng **`Class<T>` làm khóa kiểu** (*type token*) và phương thức generic. Kỹ thuật thường được gọi là **typesafe heterogeneous container** — vùng chứa nhiều kiểu, với quan hệ giữa kiểu khóa và kiểu giá trị được kiểm tra khi sử dụng. Đây là ứng dụng thực tế của generics và reflection đã có từ Java 5, vẫn hữu ích trong Java hiện đại cho registry, context, dependency lookup đơn giản và kho dữ liệu gắn với loại đối tượng.

Bài học thuộc phần **Thiết kế API generic**: mục tiêu là hiểu hợp đồng kiểu, cách triển khai một vùng lưu trữ có thể kiểm tra lúc chạy, những giới hạn của `Class<T>` và cách chọn thiết kế phù hợp. Các ví dụ chính dùng cú pháp Java 5; cú pháp mới hơn được ghi chú riêng khi cần.

## 1. Vấn đề: một vùng lưu trữ chứa nhiều kiểu

Giả sử ứng dụng có ba giá trị:

```java
String displayName = "Cua hang A";
Integer retryCount = Integer.valueOf(3);
Configuration configuration = new Configuration("production");
```

`Configuration` ở đây chỉ là lớp ứng dụng giả định, đại diện cho một đối tượng cấu hình. Nếu muốn gom các giá trị vào một kho chung, ta có thể bắt đầu bằng `Map<String, Object>`:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Object> data = new HashMap<String, Object>();
data.put("displayName", "Cua hang A");
data.put("retryCount", Integer.valueOf(3));

String name = (String) data.get("displayName");
```

Thiết kế này linh hoạt nhưng có một nhược điểm: **khóa chuỗi không mang theo quan hệ kiểu**. Trình biên dịch không thể phát hiện trường hợp đọc nhầm:

```java
// Biên dịch được, nhưng ném ClassCastException khi chạy:
// Integer count = (Integer) data.get("displayName");
```

Nếu trường hợp sử dụng thực sự là **mỗi kiểu có một giá trị được đăng ký**, ta có thể dùng đối tượng `Class<T>` làm khóa:

```java
registry.put(String.class, "Cua hang A");
registry.put(Integer.class, Integer.valueOf(3));

String name = registry.get(String.class);
Integer count = registry.get(Integer.class);
```

Hai lời gọi `get` có **kiểu trả về khác nhau** vì tham số `Class<T>` xác định `T`. Đoạn mã giả định đã có lớp `TypeRegistry` sẽ được triển khai đầy đủ ở phần sau.

## 2. `Class<T>` là một khóa mang thông tin kiểu

Mỗi đối tượng `Class` đại diện cho một lớp, interface, mảng hoặc kiểu nguyên thủy tại runtime. Với lớp tham chiếu thông thường, `String.class` có kiểu tĩnh `Class<String>`, còn `Integer.class` có kiểu tĩnh `Class<Integer>`.

```java
Class<String> stringType = String.class;
Class<Integer> integerType = Integer.class;
Class<?> someType = Number.class;
```

Trong `Class<T>`, `T` kết nối **kiểu được mô tả bởi khóa** với **kiểu giá trị mà API nhận hoặc trả về**. `Class<?>` phù hợp khi chỉ cần lưu một đối tượng `Class` bất kỳ mà không cần biết ngay kiểu cụ thể.

`Class<T>` còn cung cấp những phép kiểm tra runtime hữu ích:

| API | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `type.isInstance(value)` | Hỏi đối tượng có phải thể hiện của kiểu được mô tả hay không | `String.class.isInstance("A")` là `true` |
| `type.cast(value)` | Kiểm tra và trả giá trị với kiểu `T`; sai kiểu thì ném `ClassCastException` | `String.class.cast("A")` trả về `String` |
| `type.isAssignableFrom(other)` | Kiểm tra khả năng gán theo quan hệ lớp/interface runtime | `Number.class.isAssignableFrom(Integer.class)` là `true` |

`Class.cast(null)` trả về `null`. `Class.isInstance(null)` trả về `false`. Do đó, **chính API vùng lưu trữ phải quyết định có chấp nhận `null` hay không**.

## 3. Vì sao bản đồ bên trong có kiểu `Map<Class<?>, Object>`?

Một `Map<K, V>` thông thường quy định **một kiểu giá trị `V` chung cho mọi khóa**. Nhưng ở vùng lưu trữ theo kiểu, mỗi khóa lại gắn với một kiểu giá trị khác:

| Khóa | Kiểu giá trị tương ứng |
| --- | --- |
| `String.class` | `String` |
| `Integer.class` | `Integer` |
| `Configuration.class` | `Configuration` |

Java không biểu diễn trực tiếp được quy tắc “với từng khóa `Class<T>`, giá trị của khóa ấy luôn là `T`” trong tham số kiểu `V` của `Map<K, V>`. Vì vậy, **phần triển khai nội bộ** có thể dùng:

```java
private final Map<Class<?>, Object> values =
        new HashMap<Class<?>, Object>();
```

Vùng chứa này không tự bảo đảm quan hệ khóa–giá trị ở cấp độ `Map`. Sự an toàn kiểu đến từ **lớp bao đóng**: giữ bản đồ `private`, chỉ cung cấp các phương thức generic có kiểm tra nhất quán, và không cho người gọi sửa trực tiếp bản đồ.

Chữ ký quan trọng là:

```java
public <T> void put(Class<T> type, T value);
public <T> T get(Class<T> type);
```

Ở `put`, cùng tham số `T` xuất hiện trong `Class<T>` và `T value`: kiểu giá trị phải tương thích với kiểu được truyền làm khóa. Ở `get`, `T` xuất hiện trong `Class<T>` và kiểu trả về `T`: kiểu của khóa điều khiển kiểu tĩnh của kết quả.

Một chữ ký như `Object get(Class<?> type)` sẽ bỏ lỡ lợi ích này vì người gọi phải ép kiểu. Ngược lại, viết `<T> T get(Class<T> type)` giúp trình biên dịch gắn chặt đầu vào và đầu ra trong từng lời gọi.

## 4. Triển khai `TypeRegistry` an toàn kiểu

Đây là một triển khai hoàn chỉnh cho **một giá trị trên mỗi khóa `Class`**:

```java
import java.util.HashMap;
import java.util.Map;

public final class TypeRegistry {
    private final Map<Class<?>, Object> values =
            new HashMap<Class<?>, Object>();

    public <T> void put(Class<T> type, T value) {
        checkType(type);
        if (value == null) {
            throw new NullPointerException("value");
        }

        // Kiểm tra runtime trước khi ghi vào vùng lưu trữ.
        values.put(type, type.cast(value));
    }

    public <T> T get(Class<T> type) {
        checkType(type);
        return type.cast(values.get(type));
    }

    public boolean contains(Class<?> type) {
        checkType(type);
        return values.containsKey(type);
    }

    public <T> T remove(Class<T> type) {
        checkType(type);
        return type.cast(values.remove(type));
    }

    private static void checkType(Class<?> type) {
        if (type == null) {
            throw new NullPointerException("type");
        }
    }
}
```

Thiết kế có các quy ước rõ ràng:

1. **Khóa không được `null`**: `put`, `get`, `contains` và `remove` đều kiểm tra trước khi sử dụng.
2. **Giá trị đăng ký không được `null`**: `put` từ chối `null`; nhờ đó `get(type) == null` có nghĩa là chưa có giá trị cho khóa ấy trong điều kiện không có can thiệp ngoài API.
3. **Mỗi `Class` có tối đa một giá trị**: gọi `put` lần nữa với cùng khóa sẽ thay thế giá trị trước.
4. **Bản đồ không lộ ra ngoài**: người dùng không thể gán trực tiếp một `Object` tùy ý cho khóa `String.class` qua tham chiếu `Map`.
5. **Kiểm tra ở biên API**: `Class.cast` được dùng cả lúc lưu lẫn lúc đọc để tăng khả năng phát hiện sai kiểu nếu người gọi cố ý đi vòng qua kiểm tra generic.

Không cần dùng `@SuppressWarnings("unchecked")` hay viết phép ép kiểu `(T)` trong hai phương thức trên.

### 4.1. Dùng nhiều loại dữ liệu trong cùng một registry

```java
TypeRegistry registry = new TypeRegistry();

registry.put(String.class, "Cua hang A");
registry.put(Integer.class, Integer.valueOf(3));
registry.put(Boolean.class, Boolean.TRUE);

String name = registry.get(String.class);
Integer retries = registry.get(Integer.class);
Boolean enabled = registry.get(Boolean.class);

System.out.println(name);    // Cua hang A
System.out.println(retries); // 3
System.out.println(enabled); // true
```

Mỗi lời gọi `get` có kiểu trả về được suy ra từ khóa `Class<T>`. Nếu chỉ cần một giá trị cụ thể, người gọi không phải kiểm tra hoặc ép kiểu bằng tay.

### 4.2. Trình biên dịch ngăn lưu sai kiểu

```java
TypeRegistry registry = new TypeRegistry();

registry.put(Integer.class, Integer.valueOf(8)); // Hợp lệ

// Không biên dịch: String không phải Integer.
// registry.put(Integer.class, "eight");

// Không biên dịch: không thể nhận Integer từ khóa String.class.
// Integer invalid = registry.get(String.class);
```

Phép kiểm tra diễn ra ngay khi biên dịch vì kiểu `T` trong hai vị trí của chữ ký phải nhất quán.

## 5. Vì sao vẫn gọi `type.cast(value)` lúc lưu?

Với mã generic được sử dụng đúng cách, `put(Class<T>, T)` đã cung cấp an toàn kiểu tại thời điểm biên dịch. Tuy nhiên, Java vẫn cho phép tồn tại **raw type**, ép kiểu không kiểm tra và mã được biên dịch riêng. Chúng có thể phá vỡ các giả định của generics.

Ví dụ sau chỉ nhằm minh họa lỗi cần phòng tránh:

```java
TypeRegistry registry = new TypeRegistry();
Class rawType = Integer.class; // Raw type: nên tránh.

// Có cảnh báo unchecked tại lời gọi; type.cast sẽ ném
// ClassCastException thay vì đưa String vào khóa Integer.class.
// registry.put(rawType, "sai kieu");
```

Nếu triển khai chỉ viết `values.put(type, value)`, đối số sai kiểu đi qua raw type có thể được lưu vào `Map`; người đọc hợp lệ sau đó mới gặp lỗi. Kiểm tra `type.cast(value)` **trước khi đưa vào bản đồ** giúp từ chối giá trị không tương thích ngay tại biên ghi.

`Class.cast` dùng thông tin lớp runtime thực sự, không phục hồi được đối số generic đã bị xóa. Nó chỉ bảo đảm giá trị là thể hiện của lớp hoặc interface được dùng làm khóa (hoặc lớp con/kiểu triển khai tương ứng).

## 6. Lấy dữ liệu theo **đúng khóa kiểu**, không phải tự tìm kiểu cha

Một registry dựa trên `Map<Class<?>, Object>` thực hiện **tra cứu theo chính đối tượng `Class` làm khóa**:

```java
TypeRegistry registry = new TypeRegistry();
registry.put(Integer.class, Integer.valueOf(12));

Integer i = registry.get(Integer.class); // 12
Number n = registry.get(Number.class);   // null: chưa đăng ký Number.class
```

`Integer` là lớp con của `Number`, nhưng `Integer.class` và `Number.class` là **hai khóa khác nhau**. `Map.get(Number.class)` không tự tìm giá trị đã đăng ký dưới `Integer.class`.

Nếu người gọi muốn đăng ký giá trị như một `Number`, có thể chọn khóa `Number.class` một cách tường minh:

```java
registry.put(Number.class, Integer.valueOf(24));
Number asNumber = registry.get(Number.class); // 24

Integer original = registry.get(Integer.class); // Vẫn là 12
```

Điều này không mâu thuẫn với `Class.cast`: `Number.class.cast(Integer.valueOf(24))` hợp lệ, vì một `Integer` là một `Number`.

Nếu sản phẩm yêu cầu tra cứu **theo lớp cha/interface** (*assignable lookup*), cần thiết kế thuật toán riêng dùng `isAssignableFrom`, xác định thứ tự ưu tiên khi có nhiều ứng viên và xử lý trường hợp mơ hồ. Không nên âm thầm trộn tra cứu theo khóa chính xác với tra cứu theo quan hệ kế thừa: hai hợp đồng có kết quả khác nhau.

## 7. Giới hạn quan trọng: `Class<T>` không đại diện đầy đủ cho kiểu generic lồng nhau

Trong Java 5, các đối số kiểu của phần lớn kiểu generic bị **xóa kiểu** (*type erasure*) ở runtime. Chẳng hạn, `List<String>` và `List<Integer>` đều có cùng lớp runtime `ArrayList` khi được tạo bằng `new ArrayList<...>()`.

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<String>();
List<Integer> scores = new ArrayList<Integer>();

System.out.println(names.getClass() == scores.getClass()); // true
```

`List.class` là khóa cho kiểu raw `List`; không có cú pháp `List<String>.class`:

```java
Class<?> listType = List.class; // Hợp lệ

// Không biên dịch:
// Class<List<String>> typedList = List<String>.class;
```

Vì vậy, `Class.cast` có thể xác nhận một đối tượng là `List`, nhưng **không kiểm tra mọi phần tử trong đó có kiểu `String` hay `Integer`**. Với registry dùng `Class<T>`, `List.class` cũng chỉ là **một khóa**: không thể dùng nó để phân biệt độc lập “danh sách chuỗi” và “danh sách số nguyên” theo đối số kiểu.

Nếu cần lưu nhiều giá trị có cùng lớp runtime nhưng khác kiểu generic, hãy cân nhắc một **khóa có danh tính riêng và tham số kiểu** (`Key<T>`), hoặc dùng biểu diễn kiểu đầy đủ hơn cùng cơ chế kiểm tra dữ liệu phù hợp. Không nên ép `Class<T>` làm việc vượt quá khả năng biểu đạt của nó.

### 7.1. Phân biệt `Class<?>` và `Class<T>`

`Class<?>` thích hợp cho **nơi lưu nhiều khóa thuộc các lớp khác nhau**, như kiểu `Map<Class<?>, Object>`. `Class<T>` thích hợp cho **chữ ký method** khi cần ràng buộc kiểu đầu vào và đầu ra:

```java
public <T> T get(Class<T> type) {
    return type.cast(values.get(type));
}
```

Nếu thay bằng `Object get(Class<?> type)`, người gọi sẽ mất thông tin kiểu tĩnh và phải ép kiểu:

```java
// Chữ ký kém hữu ích cho use case này:
// public Object get(Class<?> type);
```

Hai vai trò này bổ sung nhau: **wildcard trong lưu trữ nội bộ**, **tham số kiểu có tên ở biên API**.

## 8. Những lựa chọn thiết kế cần quyết định rõ

### 8.1. Một hay nhiều giá trị cho mỗi kiểu?

Ví dụ `TypeRegistry` giữ **một giá trị theo mỗi `Class`**. Điều đó phù hợp khi đăng ký một instance cấu hình, một service hoặc một đối tượng context của từng kiểu. Nhưng một hệ thống có nhiều `String` khác nhau (tên người dùng, mã phiên, địa chỉ...) không nên cố phân biệt bằng cùng khóa `String.class`.

Khi cần nhiều giá trị của cùng kiểu, hãy dùng khóa phân biệt danh tính (ví dụ `Key<T>` có tên/ID), hoặc cấu trúc rõ nghĩa hơn như một đối tượng context có các trường được định nghĩa cụ thể. Nếu cần nhiều phần tử **cùng loại**, một `List<T>` thông thường có thể phù hợp hơn.

### 8.2. Vắng mặt và `null`

Triển khai trong bài từ chối `null` lúc `put`. Vì vậy `get(type) == null` có nghĩa là không có đăng ký; `contains(type)` cho biết sự tồn tại rõ hơn khi cần.

Nếu yêu cầu nghiệp vụ cho phép lưu `null`, phải thiết kế rõ cách phân biệt “không có khóa” với “có khóa nhưng giá trị `null`”, ví dụ dùng `containsKey` hoặc một kiểu kết quả chuyên biệt. Không thể dùng `Class.cast` để giải quyết sự vắng mặt: `type.cast(null)` cũng trả `null`.

### 8.3. Khả năng thay đổi và vòng đời dữ liệu

`put` hiện ghi đè giá trị khi trùng khóa; `remove` xóa giá trị; `get` trả lại **cùng tham chiếu** đang lưu. Nếu đối tượng được lưu có thể thay đổi trạng thái, bên nhận vẫn có thể sửa nội dung của nó. An toàn kiểu **không đồng nghĩa** với bất biến hay độc lập dữ liệu.

Ứng dụng nên tự xác định quy định về ghi đè, quyền sửa đối tượng được lưu và thời điểm giải phóng dữ liệu. Với registry có vòng đời dài, các đối tượng vẫn được giữ tham chiếu cho tới khi bị thay/xóa hoặc registry không còn được giữ nữa.

### 8.4. An toàn khi nhiều luồng truy cập

`HashMap` **không an toàn** cho các luồng đồng thời đọc và sửa mà không phối hợp. Nếu registry là trạng thái dùng chung cho nhiều luồng, cần cơ chế đồng bộ phù hợp; một lựa chọn trong thư viện Java từ Java 5 là `ConcurrentHashMap<Class<?>, Object>`.

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

private final ConcurrentMap<Class<?>, Object> values =
        new ConcurrentHashMap<Class<?>, Object>();
```

Đây là ví dụ về **kiểu trường thay thế bên trong lớp** khi có yêu cầu truy cập đồng thời. Các phép `get`, `put`, `remove` riêng lẻ có đặc tính đồng thời của `ConcurrentHashMap`; những chuỗi thao tác phức hợp như “nếu chưa có thì tạo rồi ghi” cần thêm thiết kế đúng về tính nguyên tử. Không nên tự kết luận rằng thay `HashMap` là đủ cho mọi bất biến nghiệp vụ.

### 8.5. Kiểu nguyên thủy và class loader

Khi lưu số nguyên, hãy dùng `Integer.class` và đối tượng `Integer`, không dùng `int.class` làm khóa cho một đối tượng kiểu `Integer`. `int.class` là một đối tượng `Class` đại diện cho **kiểu nguyên thủy**; không có thể hiện đối tượng của kiểu `int` để `Class.cast` kiểm tra như với lớp bao.

Đối tượng `Class` còn gắn với **lớp được nạp bởi class loader cụ thể**. Hai lớp có cùng tên đầy đủ nhưng do các class loader khác nhau nạp có thể tạo ra **hai khóa `Class` khác nhau**. Trong ứng dụng có plugin hoặc cơ chế nạp lớp động, sự khác biệt này có thể ảnh hưởng trực tiếp đến kết quả tra cứu.

## 9. Chương trình Java 5 hoàn chỉnh

Đặt mã sau vào `TypeRegistryDemo.java` để chạy ví dụ tự chứa. Lớp `TypeRegistry` được viết lồng bên trong để toàn bộ chương trình nằm trong một tệp. Các API và cú pháp sử dụng đều có trong Java 5.

```java
import java.util.HashMap;
import java.util.Map;

public class TypeRegistryDemo {
    public static final class TypeRegistry {
        private final Map<Class<?>, Object> values =
                new HashMap<Class<?>, Object>();

        public <T> void put(Class<T> type, T value) {
            if (type == null || value == null) {
                throw new NullPointerException("type/value");
            }
            values.put(type, type.cast(value));
        }

        public <T> T get(Class<T> type) {
            requireType(type);
            return type.cast(values.get(type));
        }

        public boolean contains(Class<?> type) {
            requireType(type);
            return values.containsKey(type);
        }

        public <T> T remove(Class<T> type) {
            requireType(type);
            return type.cast(values.remove(type));
        }

        private static void requireType(Class<?> type) {
            if (type == null) {
                throw new NullPointerException("type");
            }
        }
    }

    public static final class Configuration {
        private final String environment;

        public Configuration(String environment) {
            this.environment = environment;
        }

        public String getEnvironment() {
            return environment;
        }
    }

    public static void main(String[] args) {
        TypeRegistry registry = new TypeRegistry();

        registry.put(String.class, "Ung dung A");
        registry.put(Integer.class, Integer.valueOf(3));
        registry.put(Configuration.class,
                new Configuration("production"));

        String title = registry.get(String.class);
        Integer retries = registry.get(Integer.class);
        Configuration config = registry.get(Configuration.class);

        System.out.println(title);                   // Ung dung A
        System.out.println(retries);                 // 3
        System.out.println(config.getEnvironment()); // production
        System.out.println(registry.contains(Long.class)); // false

        // Khóa Number.class độc lập với khóa Integer.class.
        registry.put(Number.class, Integer.valueOf(8));
        Number number = registry.get(Number.class);
        System.out.println(number);                  // 8
        System.out.println(registry.get(Integer.class));   // 3

        registry.remove(String.class);
        System.out.println(registry.get(String.class) == null); // true

        // Không biên dịch nếu bỏ dấu //:
        // registry.put(Integer.class, "khong phai so");
        // Integer invalid = registry.get(String.class);
    }
}
```

Kết quả minh họa hai điều: người gọi sử dụng đúng kiểu trả về mà không ép kiểu, và các lớp có quan hệ kế thừa vẫn có **khóa độc lập** trừ khi người lập trình chủ động đăng ký thêm theo kiểu cha.

## 10. So sánh với các lựa chọn API khác

| Nhu cầu | Thiết kế phù hợp | Lý do |
| --- | --- | --- |
| Mỗi lớp/interface đăng ký tối đa một giá trị | `TypeRegistry` với `Class<T>` | Khóa kiểu xác định kiểu giá trị khi lấy ra |
| Có nhiều giá trị cùng một kiểu, cần tên/ID riêng | `Key<T>` có danh tính hoặc cấu trúc miền nghiệp vụ | `Class<T>` một mình không phân biệt được các vai trò cùng kiểu |
| Toàn bộ phần tử đều thuộc một kiểu | `List<T>` hoặc `Map<K, T>` | Không cần vùng chứa nhiều kiểu |
| Cần kiểm tra dữ liệu kiểu `List<String>` nhận từ nguồn ngoài | Kiểm tra từng phần tử và tạo bản sao kiểu rõ ràng | `Class<List<String>>` không có class literal phù hợp |
| Cần registry dùng chung giữa nhiều luồng | API generic với cơ chế đồng bộ/concurrent map | An toàn kiểu và an toàn luồng là hai yêu cầu độc lập |

Một API tốt chỉ nên dùng registry theo kiểu khi **kiểu của đối tượng thực sự là danh tính tra cứu**. Nếu nghiệp vụ vốn có trường rõ ràng như `orderId`, `customerName`, `amount`, một lớp dữ liệu có thuộc tính cụ thể thường giúp người đọc hiểu hợp đồng tốt hơn và dễ kiểm tra quy tắc miền nghiệp vụ.

## 11. Những lỗi thiết kế thường gặp

**Dùng `Object get(Class<?> type)` rồi ép kiểu ở khắp nơi:** Cách này không thể hiện mối liên hệ giữa đầu vào `Class<T>` và kết quả `T`. Hãy để generic method giữ quan hệ đó ngay trong chữ ký.

**Công khai `Map<Class<?>, Object>` cho mã bên ngoài sửa:** Người dùng có thể đặt `String` dưới khóa `Integer.class` mà trình biên dịch không phát hiện. Giữ bản đồ ở phạm vi `private`, đi qua API có kiểm tra.

**Chỉ ép kiểu `(T) value` trong phương thức generic:** Vì *type erasure*, ép kiểu về `T` có thể không kiểm tra đúng lớp cụ thể ngay lúc ghi. `type.cast(value)` thực hiện kiểm tra bằng đối tượng `Class` được cung cấp.

**Nghĩ rằng `get(Number.class)` sẽ lấy được bản ghi của `Integer.class`:** Đây là hai khóa khác nhau. Tra cứu theo kiểu cha cần chính sách riêng, kể cả khi có nhiều lớp con phù hợp.

**Dùng `List.class` để phân biệt `List<String>` và `List<Integer>`:** Đối số generic không được `Class` giữ đủ để kiểm tra; cả hai cùng có khóa `List.class`.

**Đồng nhất an toàn kiểu với an toàn luồng hoặc bất biến:** Registry có thể trả đúng lớp nhưng vẫn gặp cập nhật đồng thời không an toàn hoặc đối tượng bên trong bị sửa từ nơi khác.

## 12. Bài tập thực hành

1. Viết lại `TypeRegistry` với phương thức `<T> T getOrDefault(Class<T> type, T fallback)`. Giữ kiểm tra kiểu runtime đối với `fallback` theo khóa đã nhận, và chỉ trả giá trị dự phòng khi chưa có đăng ký.
2. Thêm `<T> boolean has(Class<T> type)` và phân tích lý do phương thức này không nhất thiết cần tham số kiểu `T` ở chữ ký nếu chỉ quan tâm sự tồn tại của khóa.
3. Đăng ký `Integer.class` và `Number.class` với hai giá trị khác nhau; dự đoán kết quả mỗi lời gọi `get`. Sau đó thay thế giá trị cho `Integer.class` và kiểm tra rằng `Number.class` không bị thay đổi.
4. Giải thích vì sao `registry.put(List.class, ...)` không xác minh được các phần tử thuộc `String`. Đề xuất cách lưu hai danh sách có vai trò khác nhau mà không ép kiểu unchecked.
5. Nếu nhiều luồng cùng gọi `put`/`get`, hãy thay bản đồ nội bộ bằng `ConcurrentHashMap` rồi xác định tình huống nào vẫn cần thao tác nguyên tử ở mức nghiệp vụ.

**Ghi nhớ:** `Class<T>` giúp biểu diễn **mối quan hệ giữa khóa kiểu và giá trị** trong chữ ký phương thức. Vùng chứa nội bộ thường là `Map<Class<?>, Object>`, còn an toàn kiểu được bảo đảm bằng việc **đóng gói, dùng generic method và kiểm tra `Class.cast` ở ranh giới API**. Thiết kế này thích hợp cho một giá trị trên mỗi lớp/interface; nếu cần phân biệt nhiều vai trò cùng lớp, kiểu generic lồng nhau hoặc tìm kiếm theo quan hệ kế thừa, phải mở rộng hợp đồng và mô hình khóa một cách tường minh.

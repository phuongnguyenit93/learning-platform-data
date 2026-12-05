# Kiểm tra lỗi kiểu tại thời điểm biên dịch với Generics

Generics được đưa vào Java 5 và vẫn là cơ chế chủ chốt để **phát hiện lỗi kiểu dữ liệu ngay khi biên dịch** trong Java hiện đại. Thay vì đợi chương trình chạy rồi mới gặp `ClassCastException`, lập trình viên khai báo trước kiểu phần tử, kiểu khóa/giá trị hoặc kiểu dữ liệu mà một lớp và phương thức xử lý. Trình biên dịch dựa vào các khai báo này để kiểm tra phép gán, lời gọi phương thức và giá trị trả về.

Bài học thuộc phần **Kiểu generic** của Java 5, chỉ tập trung vào các quy tắc còn áp dụng hiện nay: kiểm tra kiểu tĩnh, lỗi biên dịch, cảnh báo `unchecked`, tính bất biến của kiểu generic, wildcard và giới hạn của cơ chế *type erasure*.

## 1. Kiểm tra kiểu ở thời điểm biên dịch là gì?

*Thời điểm biên dịch* (*compile time*) là lúc trình biên dịch `javac` phân tích mã nguồn trước khi tạo bytecode. *Kiểm tra kiểu tĩnh* (*static type checking*) nghĩa là trình biên dịch quyết định một thao tác có phù hợp với **kiểu đã khai báo và có thể suy ra** của biểu thức hay không, trước khi thực thi chương trình.

Xét một danh sách tên người dùng:

```java
import java.util.ArrayList;
import java.util.List;

public class TypeCheckDemo {
    public static void main(String[] args) {
        List<String> names = new ArrayList<String>();
        names.add("An");
        names.add("Binh");

        String first = names.get(0);

        // Lỗi biên dịch nếu bỏ dấu //:
        // names.add(123);
        // Integer number = names.get(0);
    }
}
```

Với `List<String>`, trình biên dịch biết:

- `add(E)` của `List<E>` phải nhận một `String` trong trường hợp này.
- `get(int)` trả về một `String`, vì vậy có thể gán trực tiếp kết quả cho biến `String`.
- `names.add(123)` không hợp lệ: `123` là `int`, được boxing thành `Integer`, nhưng `Integer` không tương thích với `String`.
- `Integer number = names.get(0)` không hợp lệ vì kết quả có kiểu `String`, không phải `Integer`.

Những dòng sai đã được chú thích để chương trình ví dụ vẫn biên dịch được. Khi bỏ chú thích, `javac` thông báo lỗi và không tạo thành công chương trình từ nguồn sai đó.

**Điểm cốt lõi:** kiểu generic ràng buộc cách sử dụng dữ liệu **ngay tại nơi viết mã**. Giá trị cụ thể bên trong danh sách không cần được đọc lúc biên dịch để trình biên dịch phát hiện lời gọi sai kiểu.

## 2. Generics giúp phát hiện những lỗi nào?

### 2.1. Truyền sai kiểu phần tử

```java
List<Integer> scores = new ArrayList<Integer>();

scores.add(90);      // Hợp lệ: int được boxing thành Integer
scores.add(100);     // Hợp lệ

// Lỗi biên dịch:
// scores.add("95");
```

`List<Integer>` chỉ chấp nhận phần tử tương thích với `Integer`. Việc Java 5 hỗ trợ *autoboxing* giúp truyền `int` thuận tiện, nhưng không biến `String` thành `Integer`.

### 2.2. Nhận giá trị bằng biến không tương thích

```java
List<String> codes = new ArrayList<String>();
codes.add("P-001");

String code = codes.get(0); // Hợp lệ

// Lỗi biên dịch:
// Long id = codes.get(0);
```

Kiểu trả về của `get` phụ thuộc đối số kiểu `String` đã được khai báo. Trình biên dịch từ chối phép gán không tương thích mà không cần chạy `get(0)`.

### 2.3. Gán hai kiểu generic không tương thích

```java
List<String> titles = new ArrayList<String>();
List<Integer> quantities = new ArrayList<Integer>();

// Lỗi biên dịch:
// titles = quantities;
```

Cả hai biến đều có kiểu `List<...>`, nhưng đối số kiểu khác nhau. Java không cho phép xem danh sách số nguyên như danh sách chuỗi.

### 2.4. Gọi phương thức với tham số kiểu bị ràng buộc

Nếu khai báo một tham số kiểu có cận trên, trình biên dịch cũng kiểm tra đối số kiểu lúc tạo đối tượng:

```java
public final class NumberBox<T extends Number> {
    private final T value;

    public NumberBox(T value) {
        this.value = value;
    }

    public double asDouble() {
        return value.doubleValue();
    }
}
```

Sử dụng:

```java
NumberBox<Integer> a = new NumberBox<Integer>(10);
NumberBox<Double> b = new NumberBox<Double>(2.5);

// Lỗi biên dịch vì String không kế thừa Number:
// NumberBox<String> c = new NumberBox<String>("10");
```

Cận `T extends Number` vừa cho phép thân lớp gọi `doubleValue()`, vừa giới hạn những kiểu mà người dùng được phép truyền vào `NumberBox`.

## 3. Trình biên dịch kiểm tra cả lớp generic do chúng ta tự viết

Generics không chỉ có trong `List` và `Map`. Với lớp do chính ứng dụng khai báo, ràng buộc kiểu cũng được kiểm tra khi **viết phương thức bên trong lớp** và khi **gọi từ bên ngoài**.

```java
public final class Holder<T> {
    private T value;

    public Holder(T value) {
        this.value = value;
    }

    public void set(T value) {
        this.value = value;
    }

    public T get() {
        return value;
    }
}
```

```java
Holder<Long> orderId = new Holder<Long>(1001L);

orderId.set(1002L);       // Hợp lệ
Long id = orderId.get();  // Hợp lệ

// Lỗi biên dịch:
// orderId.set("1003");
// String text = orderId.get();
```

Trong `Holder<T>`, chữ `T` liên kết kiểu của constructor, tham số `set` và giá trị trả về của `get`. Khi sử dụng `Holder<Long>`, trình biên dịch kiểm tra tất cả các vị trí đó theo `Long`; cùng một lớp có thể được dùng với `Holder<String>` ở nơi khác.

Khi tự viết mã bên trong `Holder<T>`, trình biên dịch **không** giả định `T` là `String`, `Number` hay bất kỳ lớp cụ thể nào. Ví dụ, gọi `value.length()` sẽ không hợp lệ vì một `T` không ràng buộc không bảo đảm có phương thức `length()`.

## 4. Kiểm tra kiểu qua nhiều tham số `K`, `V`

Một lớp lưu trữ dữ liệu theo khóa có thể khai báo `K` cho kiểu khóa và `V` cho kiểu giá trị:

```java
import java.util.HashMap;
import java.util.Map;

public final class TypedStore<K, V> {
    private final Map<K, V> values = new HashMap<K, V>();

    public void save(K key, V value) {
        values.put(key, value);
    }

    public V find(K key) {
        return values.get(key);
    }
}
```

Sử dụng trong nghiệp vụ:

```java
TypedStore<String, Integer> inventory =
        new TypedStore<String, Integer>();

inventory.save("BOOK-001", 25);
Integer remaining = inventory.find("BOOK-001");

// Lỗi biên dịch nếu bỏ chú thích:
// inventory.save("BOOK-001", "25");
// inventory.save(1001L, 25);
// String wrongType = inventory.find("BOOK-001");
```

Các lỗi này được phát hiện từ chữ ký `save(K, V)` và `find(K)` sau khi thay `K` bằng `String`, `V` bằng `Integer`.

**Một chi tiết cần phân biệt:** `java.util.Map.get` trong thư viện chuẩn có chữ ký nhận `Object` làm khóa, nên `map.get(123)` vẫn có thể biên dịch dù `map` là `Map<String, Integer>`; truy vấn thường không tìm thấy phần tử tương ứng. Phương thức `TypedStore.find(K)` ở ví dụ trên chủ động yêu cầu khóa kiểu `K`, vì vậy cho phép kiểm tra chặt hơn tại điểm gọi. Không nên mặc định rằng mọi thao tác của một API generic đều ràng buộc kiểu theo cách giống nhau: phải xem **chữ ký thực tế của phương thức**.

## 5. Kiểu generic bất biến: không suy ra quan hệ kế thừa

Mặc dù `Integer` là một lớp con của `Number`, điều đó **không có nghĩa** `List<Integer>` là lớp con của `List<Number>`:

```java
List<Integer> integers = new ArrayList<Integer>();

// Lỗi biên dịch:
// List<Number> numbers = integers;
```

Nếu phép gán trên được cho phép, có thể thêm một `Double` qua `numbers` vào danh sách vốn được khai báo chỉ chứa `Integer`. Vì thế, các kiểu như `List<T>` và `Holder<T>` thường **bất biến** (*invariant*) theo tham số kiểu.

Khi muốn tiếp nhận nhiều kiểu danh sách có quan hệ kế thừa, Java cung cấp *wildcard*:

```java
List<Integer> integers = new ArrayList<Integer>();
integers.add(10);
integers.add(20);

List<? extends Number> numbers = integers;
Number first = numbers.get(0); // Đọc được như Number

// Lỗi biên dịch:
// numbers.add(30);
```

Với `? extends Number`, trình biên dịch biết mọi phần tử đọc ra đều là `Number`, nhưng không biết chính xác danh sách nắm giữ kiểu con nào. Do đó không thể thêm tùy ý một `Integer` hay `Double` (ngoại trừ `null`).

Ở chiều ghi dữ liệu, `? super Integer` cho phép thêm `Integer` vào danh sách có kiểu phần tử là `Integer` hoặc một kiểu cha của nó:

```java
List<Number> numbers = new ArrayList<Number>();
List<? super Integer> destination = numbers;

destination.add(10);     // Hợp lệ
Object value = destination.get(0); // Chỉ biết chắc là Object
```

Điểm cần nhớ là trình biên dịch kiểm tra quyền **đọc/ghi theo kiểu khai báo**, không dựa vào việc ta tình cờ biết danh sách đang chứa phần tử gì.

## 6. Phương thức generic cũng được kiểm tra theo kiểu suy ra

Một phương thức generic khai báo tham số kiểu ngay trước kiểu trả về:

```java
import java.util.List;

public final class ListUtil {
    private ListUtil() {
    }

    public static <T> T first(List<T> values) {
        return values.get(0);
    }
}
```

```java
List<String> names = new ArrayList<String>();
names.add("An");

String firstName = ListUtil.first(names); // Suy ra T = String

// Lỗi biên dịch:
// Integer firstNumber = ListUtil.first(names);
```

Trong lời gọi `first(names)`, trình biên dịch suy ra `T` dựa trên kiểu `List<String>` của đối số và kiểm tra kiểu kết quả. Không cần viết `ListUtil.<String>first(names)`, dù cách truyền tham số kiểu tường minh đó cũng hợp lệ.

Lưu ý rằng suy luận kiểu giúp giảm phần phải viết, **không loại bỏ** các quy tắc kiểm tra kiểu.

## 7. Phân biệt **lỗi biên dịch** với **cảnh báo unchecked**

Generics bảo vệ tốt nhất khi thông tin kiểu được giữ xuyên suốt mã nguồn. Các API dùng *raw type* (kiểu generic nhưng bỏ phần `<...>`) hoặc phép ép kiểu không được xác minh có thể làm suy yếu bảo đảm này.

| Tình huống | Phản hồi thường gặp từ trình biên dịch | Hệ quả |
| --- | --- | --- |
| `List<String>.add(123)` | Lỗi biên dịch | Không cho phép gọi sai kiểu |
| Gán `List<Integer>` cho `List<String>` | Lỗi biên dịch | Ngăn trộn các kiểu không tương thích |
| Gán `List` raw cho `List<String>` | Cảnh báo `unchecked conversion` | Trình biên dịch không thể xác minh các phần tử |
| Ép `Object` thành `List<String>` | Thường có cảnh báo `unchecked cast` | Kiểu phần tử thực tế chưa được bảo đảm |
| Đọc phần tử sai kiểu sau khi dữ liệu bị trộn bởi raw type | Có thể phát sinh `ClassCastException` khi chạy | Kiểm tra kiểu tĩnh đã bị vượt qua |

Ví dụ cho thấy vì sao cần chú ý cảnh báo:

```java
import java.util.ArrayList;
import java.util.List;

public class UncheckedExample {
    public static void main(String[] args) {
        List raw = new ArrayList();    // Raw type
        raw.add("An");                 // Có thể có cảnh báo unchecked
        raw.add(Integer.valueOf(42));  // Có thể có cảnh báo unchecked

        List<String> names = raw;      // Cảnh báo unchecked conversion

        String first = names.get(0);  // Chạy được
        String second = names.get(1); // ClassCastException lúc chạy
    }
}
```

Đoạn mã có thể biên dịch với cảnh báo, nhưng phần tử thứ hai thực tế là `Integer`. Khi lấy ra dưới dạng `String`, phép chuyển kiểu do mã biên dịch tạo ra không thành công.

**Cảnh báo không đồng nghĩa lỗi biên dịch.** Theo thiết lập thông thường của `javac`, các cảnh báo `unchecked` không ngăn tạo bytecode; tùy cấu hình dự án, có thể coi cảnh báo là lỗi khi xây dựng. Với mã mới, nên loại bỏ nguyên nhân gây cảnh báo thay vì bỏ qua chúng.

### Cách tránh làm mất thông tin kiểu

Ưu tiên:

```java
List<String> names = new ArrayList<String>();
names.add("An");
String name = names.get(0);
```

Tránh:

```java
List names = new ArrayList();
names.add("An");
String name = (String) names.get(0);
```

Nếu chỉ cần đọc một danh sách mà **không biết** kiểu phần tử, `List<?>` an toàn hơn `List` raw:

```java
List<?> unknown = names;
Object element = unknown.get(0);

// Không thể thêm một String tùy ý qua tham chiếu này:
// unknown.add("Binh");
```

`List<?>` giữ nguyên việc kiểm tra kiểu đối với các thao tác bị hạn chế: trình biên dịch không cho thêm phần tử không phải `null` khi chưa biết kiểu phần tử thực tế. Đây là lý do `List<?>` và `List<Object>` **không tương đương**.

Chỉ sử dụng `@SuppressWarnings("unchecked")` ở phạm vi nhỏ nhất khi có cơ sở xác minh tính an toàn mà trình biên dịch không thể tự chứng minh; annotation này **không thực hiện kiểm tra dữ liệu** và không sửa một phép ép kiểu không an toàn.

## 8. Vì sao đã có generics vẫn có thể xảy ra lỗi lúc chạy?

Generics của Java sử dụng cơ chế *type erasure* (xóa kiểu). Trình biên dịch kiểm tra các ràng buộc generic rồi tạo bytecode tương thích; phần lớn thông tin về đối số kiểu cụ thể không tồn tại dưới dạng một lớp runtime riêng.

Ví dụ:

```java
List<String> strings = new ArrayList<String>();
List<Integer> integers = new ArrayList<Integer>();

boolean sameClass = strings.getClass() == integers.getClass();
// true: cả hai đều là đối tượng ArrayList lúc chạy
```

Do đó:

```java
Object value = strings;

// Không hợp lệ: runtime không kiểm tra được List<String>
// boolean typed = value instanceof List<String>;

// Hợp lệ: kiểm tra có phải một List thuộc kiểu phần tử bất kỳ
boolean isList = value instanceof List<?>;
```

Thông tin về tham số kiểu trong **một số khai báo** vẫn có thể truy xuất qua reflection, nhưng không thể dựa vào `instanceof List<String>` để xác minh các phần tử của một đối tượng danh sách tại runtime.

Kiểm tra kiểu tĩnh cũng không thay thế bước xác thực dữ liệu bên ngoài: dữ liệu JSON, cấu hình, giá trị nhập từ người dùng hay dữ liệu từ thư viện dùng raw type vẫn cần được chuyển đổi và kiểm tra trước khi coi là đúng kiểu. Với ép kiểu không được bảo đảm, `ClassCastException` vẫn có thể xảy ra.

## 9. Kiểm tra bằng `javac` trong thực tế

Lưu chương trình ví dụ ở mục 1 vào `TypeCheckDemo.java` rồi biên dịch:

```shell
javac TypeCheckDemo.java
```

Để hiện rõ các cảnh báo liên quan đến thao tác kiểu không an toàn, có thể dùng:

```shell
javac -Xlint:unchecked UncheckedExample.java
```

Với ví dụ trong mục 7, lệnh này sẽ giúp thấy cảnh báo từ việc gọi phương thức trên raw type và phép gán `List` raw sang `List<String>`. Khi giải quyết cảnh báo, ưu tiên khai báo kiểu đầy đủ và kiểm tra dữ liệu ở ranh giới API.

Nếu dự án muốn coi mọi cảnh báo do trình biên dịch phát ra là lỗi, `javac` có tùy chọn `-Werror`. Thiết lập này cần được lựa chọn phù hợp với chính sách chất lượng mã của dự án, vì `-Werror` áp dụng cho **mọi** cảnh báo được báo ra, không chỉ riêng generics.

### Cú pháp Java 5 và Java mới

Các ví dụ chính dùng cú pháp hoạt động từ Java 5:

```java
List<String> names = new ArrayList<String>();
```

Từ **Java 7**, có thể thay đối số kiểu ở phía khởi tạo bằng toán tử kim cương:

```java
List<String> names = new ArrayList<>();
```

Toán tử `<>` làm mã ngắn hơn nhờ suy luận kiểu tại thời điểm biên dịch; nó không thay đổi nguyên tắc kiểm tra kiểu, và **không có trong Java 5**.

## 10. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu chính xác |
| --- | --- |
| “Có `List<String>` thì không bao giờ có `ClassCastException`.” | Raw type, phép ép kiểu `unchecked` hoặc dữ liệu không được xác minh vẫn có thể gây lỗi lúc chạy. |
| “`List<Integer>` gán được cho `List<Number>`.” | Không; tham số kiểu generic thường bất biến. Dùng wildcard nếu cần một API linh hoạt hơn. |
| “Trình biên dịch kiểm tra kiểu bằng cách xem các giá trị trong danh sách.” | Trình biên dịch kiểm tra dựa trên kiểu tĩnh và chữ ký phương thức, trước khi có dữ liệu runtime. |
| “Không khai báo `<String>` thì Java sẽ tự kiểm tra đúng kiểu.” | Raw type làm mất thông tin kiểu; thường chỉ có cảnh báo ở những thao tác không an toàn. |
| “`List<?>` và `List<Object>` có thể dùng thay nhau.” | `List<?>` nhận danh sách có kiểu phần tử bất kỳ nhưng hạn chế thêm dữ liệu; `List<Object>` cho phép thêm các tham chiếu `Object` vào chính danh sách đó. |
| “Mọi phương thức của `Map<K, V>` đều bắt buộc truyền `K`.” | Cần xem chữ ký: ví dụ `Map.get(Object)` nhận `Object`, dù `Map.put(K, V)` ràng buộc kiểu của khóa và giá trị. |

## 11. Checklist và bài tập tự luyện

Khi sử dụng hoặc xây dựng API generic, hãy tự kiểm tra:

1. Đã khai báo đối số kiểu rõ ràng, như `List<Order>`, `Map<String, Integer>` hay `Holder<Long>`, hay chưa?
2. Kiểu tham số phương thức, kiểu trả về và phép gán có tương thích với đối số kiểu không?
3. Nếu sử dụng quan hệ kế thừa, đã phân biệt `List<Number>` với `List<? extends Number>` chưa?
4. Có xuất hiện raw type hoặc cảnh báo `unchecked` không? Nếu có, dữ liệu được xác minh ở đâu?
5. Có kỳ vọng trình biên dịch hoặc `instanceof` phát hiện nội dung runtime mà generics không thể bảo đảm không?

**Bài tập 1:** Tạo `List<Long>` lưu các mã đơn hàng và thử lần lượt `add(1001L)`, `add("1002")`, `Long id = get(0)`, `String s = get(0)`. Dự đoán dòng nào không biên dịch trước khi chạy `javac`.

**Bài tập 2:** Viết lớp `Pair<K, V>` có constructor và hai phương thức `getKey()`, `getValue()`. Tạo `Pair<String, Integer>` và chủ động thử gán kết quả `getValue()` cho một biến `String` để quan sát lỗi từ trình biên dịch.

**Bài tập 3:** Tạo `List<Integer>`, truyền nó cho một phương thức nhận `List<? extends Number>` để đọc các giá trị; thử thêm một số qua tham chiếu wildcard và giải thích vì sao trình biên dịch từ chối.

**Bài tập 4:** Biên dịch ví dụ raw type trong mục 7 bằng `-Xlint:unchecked`, giải thích từng cảnh báo rồi sửa bằng khai báo kiểu đầy đủ.

**Kết luận:** Lợi ích trực tiếp của generics là đưa nhiều lỗi kiểu từ giai đoạn chạy về **giai đoạn biên dịch**. Điều này mạnh nhất khi thông tin kiểu được giữ xuyên suốt mã nguồn; các vị trí dùng raw type, ép kiểu `unchecked` hoặc xử lý dữ liệu bên ngoài vẫn phải được kiểm soát riêng.


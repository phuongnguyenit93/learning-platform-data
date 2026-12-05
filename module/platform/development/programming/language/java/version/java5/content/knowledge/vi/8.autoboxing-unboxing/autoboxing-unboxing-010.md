# Tính bất biến của lớp bao và phép tăng giảm

Trong Java, các lớp bao (*wrapper classes*) như `Integer`, `Long`, `Double`, `Character` giúp biểu diễn giá trị nguyên thủy dưới dạng đối tượng. Từ Java 5, **autoboxing** và **unboxing** cho phép chuyển đổi giữa kiểu nguyên thủy và lớp bao một cách tự động. Tính năng này vẫn được dùng thường xuyên với generics, collections và nhiều API Java hiện đại.

Điểm dễ nhầm là một biến kiểu `Integer` có thể viết `count++`, mặc dù **đối tượng `Integer` là bất biến**. Hiểu chính xác phép tăng giảm sẽ giúp tránh lỗi khi chia sẻ tham chiếu, so sánh đối tượng, xử lý `null` và cập nhật dữ liệu đồng thời.

## 1. Đối tượng bất biến và biến tham chiếu là hai khái niệm khác nhau

Các lớp bao của kiểu nguyên thủy gồm `Boolean`, `Byte`, `Short`, `Character`, `Integer`, `Long`, `Float` và `Double`. Chúng không cung cấp thao tác thay đổi giá trị được lưu bên trong một đối tượng đã tồn tại. Chẳng hạn, không có phương thức `setValue()` để biến một đối tượng `Integer` mang giá trị `10` thành chính đối tượng đó mang giá trị `11`.

Tuy nhiên, **biến tham chiếu** tới đối tượng có thể được gán sang một đối tượng khác, trừ khi chính biến đó được khai báo `final`:

```java
Integer first = 10;       // Autoboxing: tương đương Integer.valueOf(10)
Integer second = first;   // Cả hai cùng tham chiếu tới giá trị 10

first = 11;               // first được gán một tham chiếu biểu diễn giá trị 11

System.out.println(first);   // 11
System.out.println(second);  // 10
```

Không có đối tượng nào bị sửa giá trị. Chỉ có biến `first` được gán lại. Cách diễn đạt này cũng đúng với `Long`, `Double` và các lớp bao khác.

Có thể hình dung trạng thái trước và sau phép gán:

```text
Trước: first  ──┐
                ├──> Integer(10)
       second ──┘

Sau:   first  ─────> Integer(11)
       second ─────> Integer(10)
```

Sơ đồ mô tả **giá trị và quan hệ tham chiếu về mặt ngữ nghĩa**. Trong thực tế, JVM có thể tái sử dụng đối tượng đã lưu đệm hoặc tối ưu cấp phát; không nên suy ra rằng mỗi phép boxing đều tạo một đối tượng mới trên bộ nhớ heap.

### `final` bảo vệ biến tham chiếu, không tạo ra tính bất biến của đối tượng

```java
final Integer limit = 10;
// limit = 11; // Lỗi biên dịch: không được gán lại biến final
// limit++;   // Lỗi biên dịch: ++ cũng cần gán lại biến limit
```

`Integer` vẫn là kiểu bất biến kể cả khi biến không có `final`. Ngược lại, `final` đặt trên một tham chiếu tới đối tượng có thể thay đổi trạng thái cũng không tự làm đối tượng đó trở nên bất biến.

## 2. Vì sao `Integer` dùng được `++` và `--`?

Với kiểu nguyên thủy, `int count = 5; count++;` tăng giá trị của biến `count` lên một. Với lớp bao, Java thực hiện chuyển đổi kiểu tự động và **gán lại biến**:

```java
Integer count = 5;
count++;
System.out.println(count); // 6
```

Có thể hiểu thao tác trên tương đương về mặt kết quả với:

```java
Integer count = 5;
int oldValue = count.intValue(); // Unboxing
int newValue = oldValue + 1;     // Tính toán bằng kiểu nguyên thủy
count = Integer.valueOf(newValue); // Boxing rồi gán lại biến
```

Đây là mô hình giải thích hành vi của `count++`, **không phải cam kết về mã máy hoặc số đối tượng thực sự được cấp phát**. Trong biểu thức tăng giảm, Java áp dụng các quy tắc chuyển đổi số và phép gán của ngôn ngữ.

Tương tự, `count--` làm giảm một đơn vị; `++count` và `--count` cũng đều cần đọc giá trị nguyên thủy, tính toán, rồi cập nhật tham chiếu của biến.

### Tiền tố và hậu tố khác nhau ở giá trị của biểu thức

| Biểu thức | Giá trị trả về bởi biểu thức | Giá trị biến sau khi thực hiện |
| --- | --- | --- |
| `old = count++` với `count = 5` | `old` là `5` | `count` là `6` |
| `now = ++count` với `count = 5` | `now` là `6` | `count` là `6` |
| `old = count--` với `count = 5` | `old` là `5` | `count` là `4` |
| `now = --count` với `count = 5` | `now` là `4` | `count` là `4` |

```java
Integer number = 5;

Integer previous = number++;  // previous = 5, number = 6
Integer current = ++number;   // current = 7, number = 7

System.out.println(previous); // 5
System.out.println(current);  // 7
System.out.println(number);   // 7
```

Điều quan trọng là `previous` giữ giá trị cũ. Phép `++` **không sửa đối tượng** mà `previous` trỏ tới.

### Khi nhiều biến cùng giữ một tham chiếu

```java
Integer score = 40;
Integer snapshot = score;

score++;

System.out.println(score);    // 41
System.out.println(snapshot); // 40
```

Khi tăng `score`, giá trị mà `snapshot` quan sát không đổi. `score` và `snapshot` là hai biến độc lập sau phép gán lại; chúng không cùng cập nhật như hai cách gọi một bộ đếm có trạng thái thay đổi được.

Phép gán kết hợp cũng có đặc điểm tương tự:

```java
Integer total = 8;
Integer saved = total;
total += 3;

System.out.println(total); // 11
System.out.println(saved); // 8
```

`++`, `--` và `+=` hoạt động với các lớp bao kiểu số thích hợp. Với `Byte`, `Short` hoặc `Character`, kết quả còn chịu quy tắc chuyển đổi và thu hẹp về kiểu tương ứng. `Boolean` không phải kiểu số và không dùng được `++` hoặc `--`.

## 3. Ba lỗi thường gặp khi tăng giảm lớp bao

### 3.1. Unboxing từ `null` gây `NullPointerException`

```java
Integer count = null;
// count++; // NullPointerException khi chạy vì phải unbox null
```

`count++` cần giá trị `int` để cộng một, nhưng `null` không chứa giá trị để unbox. Lỗi cũng có thể xảy ra với `count + 1`, `++count` và nhiều phép so sánh pha trộn lớp bao với kiểu nguyên thủy.

Nếu `null` có nghĩa là “chưa có giá trị”, hãy xử lý trường hợp đó theo quy tắc nghiệp vụ trước khi tính toán:

```java
Integer storedCount = null;
int nextCount = (storedCount == null ? 0 : storedCount) + 1;
System.out.println(nextCount); // 1
```

Khi `null` là dữ liệu không hợp lệ, nên kiểm tra hoặc từ chối `null` rõ ràng tại ranh giới API, thay vì mặc định mọi giá trị thiếu đều bằng `0`.

### 3.2. Nhầm so sánh tham chiếu với so sánh giá trị

```java
Integer first = Integer.valueOf(200);
Integer second = Integer.valueOf(200);

System.out.println(first.equals(second)); // true
System.out.println(first == second);      // Không nên dựa vào kết quả này
```

Khi cả hai toán hạng đều là tham chiếu `Integer`, toán tử `==` kiểm tra **có cùng đối tượng hay không**. JVM có thể dùng lại đối tượng lớp bao cho một số giá trị (*wrapper caching*), nên `==` đôi khi cho kết quả `true` kể cả khi hai biến được boxing ở những biểu thức riêng biệt. Không được dùng kết quả đó làm quy tắc so sánh số.

Hãy dùng `equals()` nếu biết chắc cả hai đều khác `null`, hoặc `Objects.equals()` để so sánh an toàn với `null`:

```java
import java.util.Objects;

Integer a = 200;
Integer b = 200;
Integer unknown = null;

System.out.println(Objects.equals(a, b));       // true
System.out.println(Objects.equals(a, unknown)); // false
```

Chú ý trường hợp `Integer boxed = 42; int raw = 42;`: biểu thức `boxed == raw` thực hiện **unboxing** và so sánh số, do một toán hạng là kiểu nguyên thủy. Nếu `boxed == null`, phép so sánh đó sẽ gây `NullPointerException`.

Do lớp bao được xem là đối tượng mang giá trị, không dùng đối tượng `Integer` hoặc lớp bao khác làm khóa cho `synchronized`; tham chiếu có thể được lưu đệm hoặc tái sử dụng ngoài chủ đích của chương trình.

### 3.3. Nhầm tính bất biến với việc không bị tràn số

Tính bất biến của `Integer` không thay đổi giới hạn của kiểu `int`:

```java
Integer value = Integer.MAX_VALUE;
value++;

System.out.println(value); // -2147483648 (tràn số int)
```

Trong Java hiện đại, nếu nghiệp vụ không cho phép tràn số, có thể dùng `Math.incrementExact(int)` (có từ Java 8) để phát hiện bằng `ArithmeticException`:

```java
Integer value = Integer.MAX_VALUE;
// value = Math.incrementExact(value); // ArithmeticException khi chạy
```

## 4. Ứng dụng: khóa trong collection và bộ đếm

Tính bất biến hữu ích khi một đối tượng `Integer` được dùng làm khóa của `HashMap`: giá trị và `hashCode()` của khóa đã lưu không thay đổi trong suốt vòng đời đối tượng.

```java
import java.util.HashMap;
import java.util.Map;

Map<Integer, String> statuses = new HashMap<>();
Integer orderId = 1001;

statuses.put(orderId, "Đã xác nhận");
orderId++;

System.out.println(statuses.get(1001));    // Đã xác nhận
System.out.println(statuses.get(orderId)); // null: orderId hiện là 1002
```

Phép `orderId++` chỉ thay đổi biến `orderId`, không thay đổi khóa `1001` đã được đặt trong bản đồ. Lời gọi `get(1001)` tìm được khóa bằng so sánh giá trị, kể cả khi hai lần boxing không dùng cùng tham chiếu.

Ngược lại, dùng `Integer` làm **bộ đếm thay đổi liên tục** thường không cần thiết nếu chỉ cần số nguyên:

```java
int completedTasks = 0;
completedTasks++;
```

Dùng kiểu nguyên thủy giúp tránh các bước boxing/unboxing không cần thiết và nguy cơ `null`. Với các API bắt buộc đối tượng, như `List<Integer>` hoặc `Map<String, Integer>`, lớp bao vẫn là lựa chọn phù hợp.

### `Integer` bất biến không có nghĩa `count++` an toàn giữa các luồng

```java
class UnsafeCounter {
    private Integer count = 0;

    void increment() {
        count++; // Đọc, cộng và gán lại: không phải một thao tác nguyên tử
    }
}
```

Nếu nhiều luồng cùng gọi `increment()`, chúng có thể cùng đọc giá trị cũ rồi ghi đè kết quả của nhau. Tính bất biến chỉ bảo vệ **giá trị bên trong một đối tượng**, không làm cho phép cập nhật một biến tham chiếu trở thành thao tác nguyên tử.

Khi cần bộ đếm được cập nhật đồng thời, dùng `AtomicInteger` trong `java.util.concurrent.atomic` (được cung cấp từ Java 5):

```java
import java.util.concurrent.atomic.AtomicInteger;

class RequestCounter {
    private final AtomicInteger count = new AtomicInteger(0);

    void increment() {
        count.incrementAndGet();
    }

    int current() {
        return count.get();
    }
}
```

`AtomicInteger` là **một lớp có trạng thái thay đổi được**, khác về mục đích với lớp bao bất biến `Integer`. Phép `incrementAndGet()` thực hiện cập nhật nguyên tử; nếu nhiều luồng cùng tăng, các lần cập nhật không bị mất vì thao tác đọc–sửa–ghi thông thường. Trong trường hợp thống kê có mức tranh chấp cao, `LongAdder` (Java 8+) cũng là một lựa chọn hiện đại đáng cân nhắc.

## 5. Quy tắc áp dụng trong Java hiện đại

| Tình huống | Cách làm nên chọn | Lý do |
| --- | --- | --- |
| Tăng bộ đếm thông thường | `int count; count++;` | Đơn giản, không có `null` hoặc boxing không cần thiết |
| Lưu số trong `List<Integer>`, `Map<Integer, V>` | Dùng `Integer`, so sánh bằng `equals`/`Objects.equals` | Generics dùng kiểu tham chiếu; giá trị lớp bao bất biến |
| Giá trị lớp bao có thể `null` | Kiểm tra `null` trước khi tính toán | Unboxing từ `null` gây lỗi khi chạy |
| Muốn giữ lại giá trị trước khi tăng | Gán `Integer previous = count;` rồi `count++` | Biến cũ giữ giá trị cũ do đối tượng bất biến |
| Cần cập nhật bộ đếm từ nhiều luồng | `AtomicInteger.incrementAndGet()` | `Integer count++` không phải thao tác nguyên tử |
| Cần phát hiện tràn `int` | `Math.incrementExact(...)` | `++` theo số nguyên có thể tràn vòng |

**Ghi nhớ:** `Integer` và các lớp bao giữ **giá trị bất biến**; còn `++`, `--` và các phép gán kết hợp tác động lên **biến đang giữ tham chiếu**. Việc phân biệt hai điều này giải thích được cả hành vi của snapshot, caching, lỗi unboxing và giới hạn an toàn khi tăng giảm trong ứng dụng Java.

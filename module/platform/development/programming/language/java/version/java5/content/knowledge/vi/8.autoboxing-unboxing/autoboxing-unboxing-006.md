# Bộ nhớ đệm lớp bao và giới hạn bảo đảm về định danh

## 1. Bối cảnh và mục tiêu

Từ Java 5, **autoboxing** cho phép trình biên dịch chuyển giá trị nguyên thủy (primitive) sang đối tượng của lớp bao (wrapper) trong các ngữ cảnh thích hợp; **unboxing** thực hiện chiều ngược lại. Ví dụ, `int` có lớp bao `Integer`, `long` có `Long`, `boolean` có `Boolean`. Các cơ chế này vẫn xuất hiện thường xuyên trong Java hiện đại, đặc biệt khi làm việc với `List<Integer>`, `Map<Long, String>` và API dùng kiểu tham chiếu.

Một số lớp bao **tái sử dụng đối tượng đại diện cho các giá trị thông dụng**. Cơ chế thường được gọi là *wrapper cache* này giúp giảm số đối tượng cần tạo. Tuy nhiên, việc hai biến tham chiếu tới **cùng một đối tượng** không đồng nghĩa với việc chúng chỉ đơn thuần chứa **cùng giá trị**.

Sau bài này, người học có thể:

- Phân biệt so sánh định danh bằng `==` với so sánh giá trị bằng `equals()`.
- Xác định giới hạn được bảo đảm bởi Java Language Specification (JLS) và bởi hợp đồng API `valueOf()`.
- Nhận ra những phép so sánh có kết quả phụ thuộc vào cache hoặc vô tình thực hiện unboxing.
- Viết mã với lớp bao đúng về mặt ngữ nghĩa, an toàn trước `null` và phù hợp với Java hiện đại.

## 2. Định danh đối tượng khác với giá trị

Xét hai biến `Integer`:

```java
Integer first = Integer.valueOf(42);
Integer second = Integer.valueOf(42);

System.out.println(first.equals(second)); // true: cùng giá trị 42
System.out.println(first == second);      // true: valueOf(42) dùng đối tượng được cache
```

Khi **cả hai toán hạng đều là tham chiếu** `Integer`, toán tử `==` kiểm tra chúng có tham chiếu tới cùng đối tượng hay không. Ngược lại, `Integer.equals(Object)` kiểm tra giá trị số nguyên và yêu cầu đối tượng còn lại cũng là `Integer`. Cơ chế cache lý giải vì sao `first == second` ở ví dụ trên là `true`; nó **không biến `==` thành phép so sánh giá trị tổng quát**.

Với primitive, `==` có ý nghĩa khác:

```java
int a = 1000;
int b = 1000;
System.out.println(a == b); // true: so sánh hai giá trị int
```

Một nguyên tắc xuyên suốt: **giá trị nghiệp vụ dùng `equals()` hoặc phép so sánh primitive; định danh tham chiếu chỉ dùng khi thực sự cần phân biệt đối tượng**.

## 3. Những giá trị nào được dùng chung?

Cần phân biệt hai tầng cam kết:

1. **JLS §5.1.7 – boxing conversion:** theo đặc tả Java hiện hành, khi giá trị được boxing là kết quả của một **biểu thức hằng** (*constant expression*) có kiểu `boolean`, `byte`, `char`, `short`, `int` hoặc `long`, những giá trị trong phạm vi xác định bên dưới phải cho kết quả boxing có cùng định danh (`==`). Đây là bảo đảm ở cấp ngôn ngữ cho trường hợp nêu trong điều kiện, không phải lời hứa rằng mọi giá trị đều được cache.
2. **Java API – `valueOf(...)`:** một số lớp bao còn quy định rõ phạm vi cache của phương thức factory. Cam kết này áp dụng cả khi đối số là giá trị tính được ở thời điểm chạy, miễn nằm trong phạm vi mà API công bố.

| Lớp bao | Phạm vi thường dùng chung được bảo đảm với `valueOf` | Điều cần hiểu |
| --- | --- | --- |
| `Boolean` | `true`, `false` | `Boolean.valueOf(boolean)` dùng các giá trị đại diện cho hai trạng thái. |
| `Byte` | Toàn bộ miền `byte`: `-128` đến `127` | Không có giá trị `byte` nào nằm ngoài miền này. |
| `Short` | `-128` đến `127` | Ngoài khoảng này có thể được cache thêm, nhưng không được giả định. |
| `Integer` | `-128` đến `127` | Đây là khoảng được API `Integer.valueOf(int)` cam kết. |
| `Long` | `-128` đến `127` | Cam kết tương tự `Long.valueOf(long)`. |
| `Character` | `'\u0000'` đến `'\u007F'` (`0` đến `127`) | Ngoài khoảng này không có bảo đảm dùng chung. |
| `Float`, `Double` | Không có khoảng cache định danh tương đương được cam kết | Không suy diễn định danh từ việc hai giá trị số thực bằng nhau. |

> **Giới hạn quan trọng:** đoạn `-128..127` và `0..127` là **phạm vi được bảo đảm tối thiểu**, không phải giới hạn tối đa của mọi JVM. Một triển khai có thể cache thêm một số giá trị. Kết quả thực nghiệm trên máy của bạn không tạo thành bảo đảm để áp dụng cho JVM khác.

### 3.1. Boxing một biểu thức hằng

```java
Integer p = 127;
Integer q = 127;
System.out.println(p == q); // true

Long longP = 127L;
Long longQ = 127L;
System.out.println(longP == longQ); // true

Character charP = 'A';
Character charQ = 'A';
System.out.println(charP == charQ); // true

Integer outsideP = 128;
Integer outsideQ = 128;
System.out.println(outsideP == outsideQ); // Không được bảo đảm true/false
```

Ba cặp đầu nằm trong phạm vi bảo đảm cho boxing của biểu thức hằng theo JLS hiện hành. Riêng cặp `128`, đừng ghi chú cố định là `false`: JVM có thể dùng chung đối tượng hoặc không. Đó là điểm khiến cách viết `Integer x = 128; Integer y = 128; x == y` trở thành một bài kiểm tra kém cho logic ứng dụng.

### 3.2. Giá trị được tính ở thời điểm chạy

```java
int runtimeNumber = Integer.parseInt("127");

Integer x = Integer.valueOf(runtimeNumber);
Integer y = Integer.valueOf(runtimeNumber);
System.out.println(x == y); // true: hợp đồng Integer.valueOf(127)

int largerNumber = Integer.parseInt("1000");
Integer m = Integer.valueOf(largerNumber);
Integer n = Integer.valueOf(largerNumber);
System.out.println(m == n); // Không được bảo đảm
```

`runtimeNumber` không phải biểu thức hằng tại vị trí gọi `valueOf`. Kết quả `true` ở cặp `x/y` được giải thích bằng **hợp đồng API** `Integer.valueOf(int)`, vốn bảo đảm cache toàn bộ `-128..127`. Đây là một cơ sở khác với quy tắc JLS dành riêng cho boxing biểu thức hằng.

Với autoboxing thông thường, trình biên dịch Java thường phát sinh lời gọi `valueOf`. Dù vậy, khi thiết kế API hay nghiệp vụ, cách viết `x.equals(y)` vẫn chính xác và dễ hiểu hơn vì thể hiện trực tiếp chủ đích so sánh giá trị.

## 4. `==` có thể đổi ý nghĩa khi một vế là primitive

Xét cùng một giá trị số nhưng thay đổi kiểu biến:

```java
Integer objectA = Integer.valueOf(1000);
Integer objectB = Integer.valueOf(1000);
int primitive = 1000;

System.out.println(objectA.equals(objectB)); // true
System.out.println(objectA == objectB);      // Không được bảo đảm
System.out.println(objectA == primitive);    // true
```

Ở dòng cuối, `objectA` bị **unbox** thành `int`, sau đó hai giá trị số nguyên được so sánh. Dòng này có `true` vì phép so sánh primitive, **không liên quan đến cache**.

Unboxing cũng giải thích một lỗi nguy hiểm:

```java
Integer maybeCount = null;

// boolean enough = maybeCount > 0; // NullPointerException do unboxing
boolean enough = maybeCount != null && maybeCount.intValue() > 0;
```

Khi tham chiếu có thể `null`, cần kiểm tra trước khi unboxing. Trường hợp `null` mang ý nghĩa nghiệp vụ riêng, chẳng hạn “chưa có kết quả”, đừng âm thầm thay nó bằng `0` nếu chưa có quy tắc rõ ràng.

## 5. Cách so sánh đúng trong mã ứng dụng

### 5.1. So sánh hai lớp bao cùng kiểu

```java
Integer expected = Integer.valueOf(1000);
Integer actual = Integer.valueOf(1000);

boolean matches = expected.equals(actual); // true
```

Điều này hoạt động ổn định cả trong và ngoài cache. `equals()` của các lớp bao số nguyên cũng yêu cầu **cùng loại lớp bao**:

```java
Integer intValue = Integer.valueOf(42);
Long longValue = Long.valueOf(42L);

System.out.println(intValue.equals(longValue)); // false
```

Hai đối tượng có cùng trị số toán học nhưng khác kiểu (`Integer` và `Long`). Nếu ứng dụng cần so sánh chúng như các số nguyên cùng miền giá trị, hãy xác định rõ kiểu đích và chuyển về primitive thích hợp trước khi so sánh.

### 5.2. So sánh khi có thể `null`

Trong Java hiện đại, `Objects.equals(a, b)` so sánh an toàn khi một hoặc cả hai biến là `null`:

```java
import java.util.Objects;

Integer a = null;
Integer b = null;
Integer c = Integer.valueOf(42);

System.out.println(Objects.equals(a, b)); // true
System.out.println(Objects.equals(a, c)); // false
```

`Objects.equals` có từ Java 7, nhưng vẫn là lựa chọn phù hợp ngày nay. Khi đang viết thư viện tương thích đúng Java 5, có thể dùng `a == null ? b == null : a.equals(b)`.

### 5.3. Dùng lớp bao làm khóa `Map`

```java
import java.util.HashMap;
import java.util.Map;

Map<Integer, String> labels = new HashMap<Integer, String>();
labels.put(Integer.valueOf(1000), "Đã xử lý");

String label = labels.get(Integer.valueOf(1000));
System.out.println(label); // Đã xử lý
```

`HashMap` dựa vào `hashCode()` và `equals()` của khóa. Vì vậy, việc tra cứu không phụ thuộc hai lời gọi `Integer.valueOf(1000)` có trả về cùng tham chiếu hay không. Đây là cách mong muốn khi làm việc với mã định danh số, trạng thái hoặc thống kê.

## 6. Không dựa vào wrapper cache để quản lý đồng bộ hay định danh

Các lớp bao số và `Boolean` được tài liệu Java hiện đại xem là **value-based classes**: chương trình nên đối xử với hai đối tượng bằng nhau về giá trị như các giá trị có thể thay thế cho nhau. Chúng không phù hợp làm đối tượng khóa cho `synchronized` hoặc làm cơ sở cho thuật toán dựa trên định danh.

Ví dụ có vấn đề:

```java
Integer lock = Integer.valueOf(42);

// Không nên làm:
// synchronized (lock) {
//     updateSharedState();
// }
```

Cache có thể khiến hai phần mã tưởng dùng “khóa riêng” lại đồng bộ trên cùng đối tượng. Những thay đổi về cách biểu diễn lớp bao trong các phiên bản Java tương lai còn có thể làm giả định về định danh kém tin cậy hơn. Trình biên dịch Java hiện đại cũng cảnh báo việc đồng bộ trên nhiều kiểu value-based.

Hãy sở hữu một khóa rõ ràng cho trạng thái cần bảo vệ:

```java
public final class Counter {
    private final Object lock = new Object();
    private int count;

    public void increment() {
        synchronized (lock) {
            count++;
        }
    }

    public int get() {
        synchronized (lock) {
            return count;
        }
    }
}
```

Nếu chỉ cần bộ đếm nguyên tử, `AtomicInteger` (xuất hiện từ Java 5 và vẫn dùng rộng rãi) thường phù hợp hơn một bộ đếm với khóa tự quản:

```java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger count = new AtomicInteger();
int updated = count.incrementAndGet();
```

Tương tự, không dùng `System.identityHashCode(wrapper)`, `IdentityHashMap` hay phép `==` làm cơ chế nhận diện *giá trị* số. Những công cụ này có mục đích liên quan đến định danh đối tượng, khác với việc so sánh giá trị nghiệp vụ.

## 7. Hạn chế phát sinh đối tượng không cần thiết

Khi cần một đối tượng lớp bao, dùng autoboxing hoặc `valueOf()`:

```java
Integer viaBoxing = 250;
Integer viaFactory = Integer.valueOf(250);
```

Các constructor kiểu `new Integer(250)` đã bị đánh dấu deprecated và deprecated for removal trong Java hiện đại. Không dùng constructor để “ép” hai giá trị bằng nhau có định danh khác nhau; cách làm này vừa đi ngược mục đích của lớp bao, vừa kém phù hợp với hướng phát triển của nền tảng.

Cache cũng không có nghĩa autoboxing là miễn phí. Một vòng lặp tạo nhiều giá trị được boxing có thể phát sinh chi phí chuyển đổi và cấp phát khi giá trị không được tái sử dụng. Khi không cần tính chất của kiểu tham chiếu, giữ dữ liệu ở primitive (`int`, `long`, `double`...) là lựa chọn tự nhiên. Khi API yêu cầu wrapper, để mã nguồn thể hiện đúng giá trị trước; chỉ đánh giá tối ưu hóa sau khi đo đạc thực tế.

Đối với `Float` và `Double`, hãy chú ý thêm rằng phép `equals()` của lớp bao có quy tắc cho `NaN` và số `+0.0/-0.0` khác với `==` trên primitive. Vì vậy, chọn cách so sánh cần phù hợp cả kiểu dữ liệu lẫn ngữ nghĩa bài toán, không chỉ dựa vào cache.

## 8. Ví dụ tổng hợp có thể chạy

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class WrapperIdentityDemo {
    public static void main(String[] args) {
        Integer small1 = Integer.valueOf(127);
        Integer small2 = Integer.valueOf(127);
        System.out.println(small1 == small2);       // true

        Integer large1 = Integer.valueOf(1000);
        Integer large2 = Integer.valueOf(1000);
        System.out.println(large1.equals(large2));  // true
        // Không giả định large1 == large2 là true hay false.

        int primitive = 1000;
        System.out.println(large1 == primitive);    // true (unboxing)

        Map<Integer, String> names = new HashMap<Integer, String>();
        names.put(large1, "Mã đơn hàng");
        System.out.println(names.get(large2));      // Mã đơn hàng

        Integer missing = null;
        System.out.println(Objects.equals(missing, large1)); // false
    }
}
```

Ví dụ dùng `Objects.equals` nên biên dịch trên Java 7 trở lên; các quy tắc boxing, `valueOf`, `equals` và `Map` trong bài vẫn là kiến thức cốt lõi từ Java 5 còn áp dụng hiện nay.

## 9. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Hai `Integer` có cùng số thì `==` luôn `true`.” | `==` trên hai tham chiếu kiểm tra định danh; dùng `equals()` để so sánh giá trị. |
| “`Integer` ngoài `-128..127` thì `==` luôn `false`.” | Ngoài khoảng bảo đảm, việc tái sử dụng đối tượng có thể khác theo triển khai. |
| “JLS bảo đảm tất cả đối tượng `Integer` bằng nhau đều có cùng tham chiếu.” | JLS chỉ bảo đảm định danh trong điều kiện boxing cụ thể; `valueOf` có hợp đồng cache riêng. |
| “So sánh wrapper với primitive bằng `==` vẫn là so sánh tham chiếu.” | Wrapper thường bị unbox; phép so sánh trở thành so sánh giá trị primitive và có thể gây `NullPointerException`. |
| “Cache là cách tốt để tạo khóa dùng chung cho thread.” | Cache là chi tiết tái sử dụng giá trị. Dùng một đối tượng khóa do ứng dụng sở hữu hoặc công cụ đồng bộ chuyên dụng. |
| “Kết quả in ra trên một JVM là quy tắc chuẩn cho mọi JVM.” | Chỉ phụ thuộc vào những cam kết rõ ràng của JLS hoặc API; phần mở rộng cache có thể thay đổi. |

**Quy tắc áp dụng trong code review:** nếu mục đích là kiểm tra hai số hoặc hai trạng thái có **cùng giá trị**, tránh `==` giữa hai lớp bao. Kiểm tra `null` trước unboxing; dùng `equals()` hoặc `Objects.equals()` khi cần. Không dựa vào định danh của wrapper trong thuật toán, đồng bộ hay cấu trúc dữ liệu.

## Tài liệu tham khảo

- [Java Language Specification, Java SE 25, §5.1.7 Boxing Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.7) — điều kiện bảo đảm định danh khi boxing.
- [Java SE 25 API: Integer.valueOf(int)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Integer.html#valueOf(int)) — phạm vi cache được API cam kết.
- [Java SE 25 API: Long](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Long.html), [Short](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Short.html), [Character](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html) — các hợp đồng `valueOf` tương ứng.
- [JEP 390: Warnings for Value-Based Classes](https://openjdk.org/jeps/390) — vì sao nên tránh đồng bộ và dựa vào định danh của các lớp bao.

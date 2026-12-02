# `Instant.until(Instant)` trả về `Duration` từ Java 23

Java 23 bổ sung overload `Instant.until(Instant endExclusive)` để lấy trực tiếp khoảng thời gian giữa hai mốc thời gian dưới dạng `Duration`. Phương thức này tương đương chính xác với `Duration.between(start, end)`, nhưng cách gọi đặt thao tác tính khoảng thời gian ngay trên `Instant` bắt đầu và không cần chỉ định `TemporalUnit`.

```java
Instant start = Instant.parse("2026-11-29T09:00:00Z");
Instant end = Instant.parse("2026-11-29T09:02:30.250Z");

Duration elapsed = start.until(end);
System.out.println(elapsed); // PT2M30.25S
```

`Duration` giữ độ chính xác đến nanosecond và có thể biểu diễn khoảng thời gian dương, âm hoặc bằng không. Kết quả âm khi `endExclusive` nằm trước `start`; kết quả bằng không khi hai `Instant` bằng nhau.

## Trạng thái và phiên bản

Overload này được bổ sung trong Java 23 và tiếp tục có trong JDK hiện hành:

| Phiên bản | Trạng thái |
|---|---|
| Java 8–22 | Có `Duration.between(...)` và `Instant.until(Temporal, TemporalUnit)`; chưa có overload trả trực tiếp `Duration` |
| Java 23 | Bổ sung `Instant.until(Instant)` |
| Java 24–27 | API tiếp tục được hỗ trợ; không phải preview hay incubator |

Javadoc Java SE 27 ghi `Since: 23`. `Instant` và `Duration` nằm trong package `java.time`, module `java.base`; không cần `--enable-preview` hoặc thêm module để sử dụng.

## Chữ ký và ý nghĩa tham số

```java
public Duration until(Instant endExclusive)
```

- Đối tượng gọi phương thức (`this`) là mốc bắt đầu.
- `endExclusive` là mốc kết thúc, không được là `null`.
- Giá trị trả về là `Duration` từ mốc bắt đầu đến mốc kết thúc.
- `Instant` ban đầu không bị thay đổi; cả `Instant` và `Duration` đều là kiểu bất biến.

Javadoc xác nhận lời gọi:

```java
start.until(end)
```

tương đương:

```java
Duration.between(start, end)
```

Tên `endExclusive` nhấn mạnh đây là mốc cuối của khoảng. Phương thức tính độ dài giữa hai mốc trên timeline; nó không đếm số ngày lịch bao gồm cả ngày đầu và ngày cuối.

## Phân biệt hai overload `until()`

`Instant` có hai overload cùng tên nhưng trả về kiểu khác nhau:

| Cách gọi | Kiểu trả về | Ý nghĩa |
|---|---|---|
| `start.until(end, ChronoUnit.SECONDS)` | `long` | Số giây nguyên hoàn chỉnh giữa hai mốc |
| `start.until(end)` | `Duration` | Khoảng thời gian đầy đủ, giữ cả phần nano giây |

Overload nhận `TemporalUnit` đã tồn tại từ Java 8 thông qua interface `Temporal`. Overload nhận trực tiếp `Instant` được thêm ở Java 23 để trả về `Duration` mà không cần chọn đơn vị.

Ví dụ:

```java
import java.time.Duration;
import java.time.Instant;
import java.time.temporal.ChronoUnit;

Instant start = Instant.parse("2026-11-29T09:00:00Z");
Instant end = Instant.parse("2026-11-29T09:00:01.750Z");

Duration exact = start.until(end);
long wholeSeconds = start.until(end, ChronoUnit.SECONDS);

System.out.println(exact);       // PT1.75S
System.out.println(wholeSeconds); // 1
```

Chọn overload trả `Duration` khi cần khoảng thời gian chính xác. Chọn overload có `TemporalUnit` khi nghiệp vụ thật sự cần số lượng đơn vị nguyên, chẳng hạn số giờ hoặc số ngày hoàn chỉnh.

## Khoảng dương, âm và bằng không

Hướng của `Duration` được xác định bởi thứ tự hai mốc:

| Quan hệ giữa hai mốc | Kết quả | Kiểm tra |
|---|---|---|
| `end` sau `start` | Duration dương | `!duration.isNegative()` và `!duration.isZero()` |
| `end` bằng `start` | `Duration.ZERO` | `duration.isZero()` |
| `end` trước `start` | Duration âm | `duration.isNegative()` |

### Khoảng thời gian dương

```java
Instant start = Instant.parse("2026-11-29T09:00:00Z");
Instant end = Instant.parse("2026-11-29T09:00:05.125Z");

Duration elapsed = start.until(end);

System.out.println(elapsed);              // PT5.125S
System.out.println(elapsed.isNegative()); // false
System.out.println(elapsed.isZero());     // false
```

### Khoảng thời gian bằng không

```java
Instant point = Instant.parse("2026-11-29T09:00:00Z");

Duration elapsed = point.until(point);

System.out.println(elapsed);           // PT0S
System.out.println(elapsed.isZero());  // true
```

Không cần tự kiểm tra hai `Instant` bằng nhau trước khi gọi phương thức; API trả `Duration.ZERO`.

### Khoảng thời gian âm

```java
Instant later = Instant.parse("2026-11-29T09:00:05Z");
Instant earlier = Instant.parse("2026-11-29T09:00:02Z");

Duration elapsed = later.until(earlier);

System.out.println(elapsed);              // PT-3S
System.out.println(elapsed.isNegative()); // true
```

Phương thức không tự đảo hai mốc để tạo kết quả dương. Nếu nghiệp vụ cần độ lớn không dấu, hãy gọi `abs()` một cách có chủ đích:

```java
Duration magnitude = later.until(earlier).abs();
```

Với hai `Instant` hợp lệ, khoảng cách luôn nằm trong miền biểu diễn của `Duration`, nên thao tác `abs()` trên kết quả `until()` cũng không gặp trường hợp cực tiểu `Duration.MIN`.

## Độ chính xác nanosecond

`Instant` lưu epoch seconds và nanoseconds-of-second. `Duration` cũng lưu hai phần: giây kiểu `long` và nano giây kiểu `int` trong khoảng từ `0` đến `999_999_999`. `Instant.until(Instant)` giữ phần nano giây, không tự làm tròn về millisecond hoặc second.

```java
Instant start = Instant.parse("2026-11-29T09:00:00.100000000Z");
Instant end = Instant.parse("2026-11-29T09:00:01.123456789Z");

Duration elapsed = start.until(end);

System.out.println(elapsed);          // PT1.023456789S
System.out.println(elapsed.getSeconds()); // 1
System.out.println(elapsed.getNano());    // 23456789
```

`getSeconds()` và `getNano()` là hai thành phần lưu trữ đã chuẩn hóa, không phải hai phép chuyển đổi độc lập sang đơn vị khác. Với Duration âm, phần nano giây vẫn luôn không âm. Ví dụ khoảng `-1` nanosecond được lưu bằng `seconds = -1` và `nanos = 999_999_999`:

```java
Instant start = Instant.parse("2026-11-29T09:00:00Z");
Duration negativeNano = start.until(start.minusNanos(1));

System.out.println(negativeNano.isNegative()); // true
System.out.println(negativeNano.getSeconds()); // -1
System.out.println(negativeNano.getNano());    // 999999999
```

Khi kiểm tra dấu, dùng `isNegative()` hoặc `isZero()` thay vì chỉ nhìn `getSeconds()`. Một Duration âm nhỏ hơn một giây có thể có `getSeconds()` bằng `-1` và `getNano()` gần một tỷ.

## So sánh với `Duration.between()`

`Duration.between(start, end)` có từ Java 8 và nhận hai đối tượng `Temporal`. Java 23 bổ sung cách gọi chuyên biệt trên `Instant`:

```java
Duration a = start.until(end);
Duration b = Duration.between(start, end);

System.out.println(a.equals(b)); // true
```

| Tiêu chí | `Instant.until(Instant)` | `Duration.between(Temporal, Temporal)` |
|---|---|---|
| Có từ | Java 23 | Java 8 |
| Tham số | Hai mốc `Instant` theo receiver và argument | Hai `Temporal` |
| Kết quả | `Duration` | `Duration` |
| Ý nghĩa với Instant | Khoảng từ `this` đến `endExclusive` | Khoảng từ `startInclusive` đến `endExclusive` |
| Độ chính xác | Giữ nano giây | Giữ độ chính xác mà hai temporal hỗ trợ |
| Phạm vi sử dụng | Khi biến bắt đầu đã là `Instant` | Khi cần API tổng quát cho nhiều loại temporal |

Nên dùng `start.until(end)` khi cả hai giá trị là `Instant` và muốn thể hiện trực tiếp “từ mốc này đến mốc kia”. Dùng `Duration.between(start, end)` khi viết utility tổng quát hoặc khi đầu vào là các loại `Temporal` khác như `LocalTime`, `LocalDateTime` hay `ZonedDateTime`.

Với `Duration.between()`, kiểu của đối số đầu tiên quyết định cách tính; đối số thứ hai có thể được chuyển đổi về kiểu của đối số đầu. Nếu hai temporal không hỗ trợ giây hoặc không cung cấp đủ độ chính xác nano giây, phương thức tổng quát có thể ném exception. `Instant.until(Instant)` giới hạn kiểu đầu vào ngay ở chữ ký nên tránh được việc truyền nhầm một loại temporal khác.

## Giới hạn biểu diễn và overflow

### Khoảng giữa hai Instant hợp lệ vừa với Duration

`Instant` hỗ trợ timeline từ:

- `Instant.MIN`: `-1000000000-01-01T00:00:00Z`.
- `Instant.MAX`: `+1000000000-12-31T23:59:59.999999999Z`.

Khoảng lớn nhất giữa hai Instant vì vậy xấp xỉ hai tỷ năm. `Duration` lưu số giây bằng `long`, có miền lớn hơn nhiều (xấp xỉ 292 tỷ năm), cùng phần nano giây. Do đó, hiệu giữa bất kỳ hai `Instant` hợp lệ nào đều nằm trong miền biểu diễn của `Duration`.

Vì vậy, không có overflow chỉ do lấy `Instant.MIN.until(Instant.MAX)` hoặc chiều ngược lại. Đây là khác biệt quan trọng với việc chuyển Duration sang một số nguyên biểu diễn toàn bộ nano giây hoặc millisecond.

### Chuyển Duration sang millisecond hoặc nanosecond có thể overflow

`Duration.toMillis()` và `Duration.toNanos()` trả về `long`. Miền của `long` ở đơn vị millisecond/nanosecond nhỏ hơn rất nhiều so với miền Duration lưu bằng giây:

| Phép chuyển đổi | Giới hạn | Exception |
|---|---|---|
| `duration.getSeconds()` | Giây kiểu `long` | Không overflow với Duration hợp lệ |
| `duration.toSeconds()` | Số giây nguyên kiểu `long` | Không overflow với Duration hợp lệ |
| `duration.toMillis()` | Tổng millisecond kiểu `long` | `ArithmeticException` nếu quá lớn |
| `duration.toNanos()` | Tổng nanosecond kiểu `long` | `ArithmeticException` nếu quá lớn |

Ví dụ, khoảng cách giữa hai Instant có thể hợp lệ dưới dạng Duration nhưng không thể đổi thành một số nanosecond kiểu `long`:

```java
Duration veryLong = Instant.MIN.until(Instant.MAX);

System.out.println(veryLong.getSeconds());

try {
    long nanos = veryLong.toNanos();
    System.out.println(nanos);
} catch (ArithmeticException ex) {
    System.out.println("Duration quá lớn để biểu diễn bằng long nanoseconds");
}
```

Tương tự, `toMillis()` cũng có thể ném `ArithmeticException` nếu tổng millisecond vượt miền `long`. Không tự nhân `getSeconds()` với `1_000_000_000L` hoặc `1_000L` nếu chưa kiểm tra overflow; dùng API chuyển đổi và xử lý exception phù hợp.

### Null và exception

`endExclusive` phải khác `null`. Truyền `null` sẽ gây `NullPointerException`. Với hai Instant hợp lệ, overload này không có giới hạn `TemporalUnit` cần kiểm tra và Javadoc không khai báo `DateTimeException` hoặc `ArithmeticException` cho phép tính khoảng giữa chúng.

Các exception thường xuất hiện ở bước sau, khi chuyển Duration sang đơn vị có miền nhỏ hơn, hoặc khi dùng `Duration.between()` với một temporal tổng quát không hỗ trợ các trường cần thiết.

## Ví dụ thực tế: đo thời gian xử lý request

`Instant` phù hợp để ghi nhận mốc sự kiện trên timeline. Có thể dùng `until()` để tính thời gian từ lúc nhận request đến lúc hoàn tất:

```java
import java.time.Duration;
import java.time.Instant;

public class RequestTiming {
    public static void main(String[] args) {
        Instant receivedAt = Instant.now();

        handleRequest();

        Instant completedAt = Instant.now();
        Duration elapsed = receivedAt.until(completedAt);

        System.out.println("Request duration: " + elapsed);
        System.out.println("Milliseconds: " + elapsed.toMillis());
    }

    private static void handleRequest() {
        // Xử lý request
    }
}
```

Với request thông thường, `toMillis()` nằm trong miền `long`. Tuy nhiên, nếu dùng Duration cho khoảng thời gian tùy ý rất dài, hãy nhớ việc chuyển đơn vị có thể overflow.

Đối với đo thời gian thực thi cần đồng hồ đơn điệu (*monotonic clock*), chẳng hạn benchmark hoặc timeout nội bộ, nên dùng `System.nanoTime()` để đo hiệu giữa hai lần đọc. `Instant.now()` là đồng hồ thời gian thực (*wall clock*) có thể bị điều chỉnh; `Instant.until()` tính khoảng giữa hai timestamp nhưng không biến wall clock thành monotonic clock.

## Phân biệt Duration với khoảng thời gian theo lịch

`Duration` đo khoảng thời gian dựa trên giây và nano giây. Một ngày trong `Duration` luôn bằng chính xác 24 giờ. Nó không có khái niệm “ngày lịch” dài 23 hoặc 25 giờ khi chuyển đổi daylight saving time.

Nếu cần tính khoảng thời gian thực giữa hai thời điểm đã có múi giờ, chuyển chúng thành `Instant` rồi dùng `until()`:

```java
Duration elapsed = startZonedDateTime.toInstant()
        .until(endZonedDateTime.toInstant());
```

Nếu nghiệp vụ cần số ngày/tháng lịch giữa hai ngày, hãy dùng `LocalDate`, `Period` hoặc các phép tính trên `ZonedDateTime` tùy yêu cầu. Không thay thế phép tính lịch bằng `Duration.ofDays(1)` khi một ngày địa phương có thể không dài đúng 24 giờ.

## Cách chọn API

| Nhu cầu | API phù hợp |
|---|---|
| Tính Duration giữa hai Instant trên Java 23+ | `start.until(end)` |
| Cần API tổng quát cho hai Temporal | `Duration.between(start, end)` |
| Cần số giây nguyên hoàn chỉnh | `start.until(end, ChronoUnit.SECONDS)` hoặc `ChronoUnit.SECONDS.between(start, end)` |
| Cần số millisecond/nanosecond kiểu long | `toMillis()` / `toNanos()` và xử lý `ArithmeticException` |
| Cần đo thời gian thực thi đơn điệu | `System.nanoTime()` |
| Cần tính ngày/tháng theo lịch | `Period`, `LocalDate`, `ZonedDateTime` |

## Biên dịch và chạy

`Instant.until(Instant)` là API chính thức từ Java 23, không phải preview. Biên dịch bằng JDK 23 trở lên:

```bash
javac --release 23 InstantUntilDemo.java
java InstantUntilDemo
```

Không cần `--enable-preview` hoặc thêm module. Nếu dự án cần chạy trên JDK 22 trở xuống, dùng `Duration.between(start, end)` để đạt cùng kết quả.

## Tài liệu tham khảo

- [Instant — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Instant.html) — overload `until(Instant)`, kết quả âm khi end trước start và `Since: 23`.
- [Duration — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Duration.html) — miền seconds/nanos, giá trị âm, `between()`, `toMillis()` và `toNanos()`.
- [JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html) — ghi nhận bổ sung `Instant.until(Instant)` trong Java 23 và lý do giúp API dễ khám phá hơn.

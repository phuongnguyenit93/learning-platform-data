# Khoảng thời gian âm, bằng không và giới hạn biểu diễn

`Duration` biểu diễn một lượng thời gian có hướng: khoảng thời gian có thể dương, bằng không hoặc âm. `Instant` biểu diễn một điểm trên Java Time-Scale, với epoch `1970-01-01T00:00:00Z`. Khi tính thời gian giữa hai mốc, kết quả âm không phải lỗi tự động; nó thường có nghĩa mốc kết thúc đứng trước mốc bắt đầu. Ngược lại, khi cộng/trừ vượt phạm vi biểu diễn, API có thể ném `DateTimeException` hoặc `ArithmeticException`.

Trong các API tiện ích của Java hiện đại, cần phân biệt ba việc: kiểm tra dấu của `Duration`, so sánh hai thời điểm/khoảng thời gian mà không ép về đơn vị nhỏ hơn, và xử lý rõ ràng khi kết quả vượt giới hạn biểu diễn. Bài này sử dụng API chuẩn `java.time` theo tài liệu Java SE 27; không cần preview flag hoặc thư viện bên ngoài.

## 1. Duration là khoảng thời gian có hướng

`Duration` lưu lượng thời gian theo giây và nano giây. Nó không phải cặp ngày/giờ trên lịch mà là độ dài thời gian dựa trên các đơn vị cố định. `Duration.ofDays(1)` luôn bằng 24 giờ (86.400 giây), không phải “ngày lịch kế tiếp” trong một múi giờ.

Ba trạng thái dấu được kiểm tra trực tiếp:

| Trạng thái | Kiểm tra | Ý nghĩa |
| --- | --- | --- |
| Âm | `duration.isNegative()` | Độ dài nhỏ hơn 0 |
| Bằng không | `duration.isZero()` | Không có khoảng cách thời gian |
| Dương | `duration.isPositive()` | Độ dài lớn hơn 0 |

`isPositive()` có từ Java 18; cả ba method đều có trong JDK 27. Không nên suy luận dấu bằng cách chỉ nhìn `getNano()` hoặc chuyển đổi sang milliseconds.

```java
import java.time.Duration;

public class DurationSignDemo {
    public static void main(String[] args) {
        Duration negative = Duration.ofNanos(-1);
        Duration zero = Duration.ZERO;
        Duration positive = Duration.ofMillis(250);

        printSign("negative", negative);
        printSign("zero", zero);
        printSign("positive", positive);
    }

    private static void printSign(String name, Duration value) {
        System.out.printf(
                "%s: negative=%s, zero=%s, positive=%s%n",
                name,
                value.isNegative(),
                value.isZero(),
                value.isPositive());
    }
}
```

Kết quả:

```text
negative: negative=true, zero=false, positive=false
zero: negative=false, zero=true, positive=false
positive: negative=false, zero=false, positive=true
```

Không có một giá trị `Duration` vừa âm vừa bằng không. Hãy kiểm tra `isZero()` riêng nếu nghiệp vụ cần phân biệt timeout bằng 0 với timeout âm.

## 2. Cách lưu Duration âm dễ gây nhầm lẫn

`Duration` được lưu bằng một `long` seconds và một `int` nano-of-second. Thành phần nano luôn nằm trong khoảng `0..999_999_999`, kể cả khi tổng khoảng thời gian là âm. Dấu âm được biểu diễn ở thành phần giây.

Ví dụ một nano giây âm:

```java
Duration value = Duration.ofNanos(-1);

System.out.println(value);             // PT-0.000000001S
System.out.println(value.getSeconds()); // -1
System.out.println(value.getNano());    // 999999999
System.out.println(value.isNegative()); // true
```

Giá trị này được chuẩn hóa như sau:

<math block value="-1\\,\\text{ns} = -1\\,\\text{s} + 999\\,999\\,999\\,\\text{ns}" />

Vì vậy, `getNano()` không phải “phần lẻ có dấu”. Nó luôn là phần nano-of-second không âm. Đừng tự kiểm tra `getNano() < 0` để nhận biết Duration âm. Hãy dùng `isNegative()`.

`Duration.parse(...)` cũng chấp nhận biểu diễn ISO-8601 có dấu âm:

```java
Duration halfSecondBefore = Duration.parse("PT-0.5S");
Duration oneAndHalfSecondsBefore = Duration.parse("-PT1.5S");

System.out.println(halfSecondBefore.isNegative()); // true
System.out.println(oneAndHalfSecondsBefore);       // PT-1.5S
```

Một chuỗi có dấu ở cấp tổng thể khác với chuỗi có dấu ở từng thành phần. Ví dụ `PT-6H3M` có nghĩa `-6 giờ + 3 phút`, còn `-PT6H3M` có nghĩa `-6 giờ - 3 phút`. Khi nhận dữ liệu thời gian từ hệ thống khác, cần thống nhất định dạng thay vì tự tách chuỗi bằng dấu `-`.

## 3. Tính khoảng thời gian: kết quả âm và bằng không

`Duration.between(start, end)` trả về khoảng cách có hướng từ `start` đến `end`:

- `end` sau `start`: Duration dương.
- `end` bằng `start`: `Duration.ZERO`.
- `end` trước `start`: Duration âm.

Với hai `Instant` hợp lệ, toàn bộ khoảng cách trong phạm vi Instant có thể biểu diễn bằng Duration. Với `Temporal` tổng quát khác, `between` có thể ném `DateTimeException` nếu không lấy được số giây hoặc `ArithmeticException` nếu khoảng cách vượt phạm vi Duration.

```java
import java.time.Duration;
import java.time.Instant;

public class DurationBetweenDemo {
    public static void main(String[] args) {
        Instant start = Instant.parse("2026-11-29T10:00:00Z");
        Instant later = Instant.parse("2026-11-29T10:00:05.250Z");
        Instant earlier = Instant.parse("2026-11-29T09:59:59.750Z");

        Duration forward = Duration.between(start, later);
        Duration same = Duration.between(start, start);
        Duration backward = Duration.between(start, earlier);

        System.out.println(forward);  // PT5.25S
        System.out.println(same);     // PT0S
        System.out.println(backward); // PT-0.25S
    }
}
```

Đừng tự động gọi `abs()` cho mọi kết quả âm. Nếu đang tính “thời gian còn lại đến hạn”, một deadline đã qua nên cho kết quả âm để chương trình biết đã trễ. Nếu đang tính độ chênh không quan tâm hướng, khi đó mới cân nhắc `abs()` và xử lý trường hợp tràn của nó.

Ví dụ kiểm tra deadline:

Giả sử `deadline` đã được cung cấp bởi ứng dụng:

```java
Duration remaining = Duration.between(Instant.now(), deadline);

if (remaining.isNegative()) {
    System.out.println("Đã quá hạn");
} else if (remaining.isZero()) {
    System.out.println("Đến đúng thời điểm hạn");
} else {
    System.out.println("Còn " + remaining + " trước hạn");
}
```

## 4. So sánh Duration và Instant mà không làm mất độ chính xác

`Duration` và `Instant` đều triển khai `Comparable`. Dùng `compareTo`, `isBefore`, `isAfter`, `isNegative`, `isZero` thay vì đổi mọi giá trị sang milliseconds hoặc nanoseconds để so sánh.

```java
// Đoạn mã minh họa; khai báo các biến first/second trước khi so sánh.
Duration a = Duration.ofSeconds(3, 900_000_000);
Duration b = Duration.ofSeconds(4);

System.out.println(a.compareTo(b) < 0); // true

Instant first = Instant.parse("2026-11-29T10:00:00.000000001Z");
Instant second = Instant.parse("2026-11-29T10:00:00.000000002Z");

System.out.println(first.isBefore(second)); // true
System.out.println(first.compareTo(second)); // số âm
```

So sánh trực tiếp giữ được phần nano giây. Nếu chuyển hai Instant sang epoch milliseconds, hai mốc khác nhau một nano giây có thể trở thành cùng một millisecond.

Không dùng phép trừ hai `long` epoch values để tự so sánh nếu không kiểm soát overflow. `Instant.compareTo` đã so sánh theo vị trí trên timeline và nhất quán với `equals`.

## 5. Độ chính xác nanosecond không đồng nghĩa đồng hồ chính xác nanosecond

`Instant` lưu epoch seconds và nano-of-second. Phần nano nằm trong khoảng `0..999_999_999`; đây là độ phân giải biểu diễn của kiểu dữ liệu. Nó không cam kết đồng hồ hệ thống có độ chính xác hoặc độ phân giải thật đến một nano giây.

Tài liệu `Instant` nêu rõ implementation của clock không bắt buộc cung cấp đồng hồ chính xác dưới một giây, cũng không bắt buộc clock tiến đều hoặc đơn điệu. Do đó:

- Dùng `Instant` để biểu diễn mốc thời gian toàn cục, timestamp ghi nhận sự kiện hoặc deadline theo wall clock.
- Dùng `System.nanoTime()` để đo thời lượng trôi qua trong cùng một tiến trình; giá trị này có origin tùy ý, không phải epoch timestamp.
- Dùng `Clock` được truyền vào để có thể kiểm thử logic thời gian bằng `Clock.fixed(...)` hoặc clock giả lập.

Ví dụ đo thời gian thực thi:

```java
// Đoạn mã minh họa; doWork() là công việc của ứng dụng.
long started = System.nanoTime();

doWork();

long elapsedNanos = System.nanoTime() - started;
Duration elapsed = Duration.ofNanos(elapsedNanos);
System.out.println("Elapsed: " + elapsed);
```

Phép trừ `nanoTime` là cách được thiết kế để đo khoảng thời gian; không diễn giải riêng từng giá trị `nanoTime()` thành ngày giờ. Cách tính hiệu này phù hợp cho khoảng thời gian nhỏ hơn `2^63` nano giây (xấp xỉ 292 năm), là giới hạn cần giữ để hiệu có dấu không mơ hồ.

Để kiểm thử logic dùng `Instant.now()`, truyền `Clock` vào thay vì hard-code system clock:

```java
import java.time.Clock;
import java.time.Instant;

Clock testClock = Clock.fixed(
        Instant.parse("2026-11-29T10:00:00Z"),
        java.time.ZoneOffset.UTC);

Instant now = Instant.now(testClock);
```

## 6. Giới hạn biểu diễn của Duration

`Duration` có phạm vi rất lớn nhưng hữu hạn. Nó lưu seconds bằng `long` và nano-of-second bằng `int`:

| Hằng số | Giá trị |
| --- | --- |
| `Duration.MIN` | `Long.MIN_VALUE` giây, 0 nano giây |
| `Duration.MAX` | `Long.MAX_VALUE` giây, 999.999.999 nano giây |
| `Duration.ZERO` | 0 giây, 0 nano giây |

Các phép tính tạo Duration có thể vượt phạm vi này. Những phép toán như `plus`, `minus`, `multipliedBy`, `negated`, `abs`, hoặc factory nhân ngày/giờ thành giây có thể ném `ArithmeticException` khi kết quả không biểu diễn được.

```java
import java.time.Duration;

public class DurationOverflowDemo {
    public static void main(String[] args) {
        expectArithmetic("toNanos", () ->
                Duration.ofSeconds(Long.MAX_VALUE).toNanos());

        expectArithmetic("toMillis", () ->
                Duration.ofSeconds(Long.MAX_VALUE).toMillis());

        expectArithmetic("negated MIN", () ->
                Duration.MIN.negated());

        expectArithmetic("abs MIN", () ->
                Duration.MIN.abs());

        expectArithmetic("ofDays", () ->
                Duration.ofDays(Long.MAX_VALUE));
    }

    static void expectArithmetic(String label, Runnable action) {
        try {
            action.run();
            throw new AssertionError(label + " should overflow");
        } catch (ArithmeticException expected) {
            System.out.println(label + ": ArithmeticException");
        }
    }
}
```

### Vì sao `toNanos()` nguy hiểm với Duration dài?

Một `Duration` có thể chứa hàng trăm tỷ năm vì giây được lưu bằng `long`. Nhưng tổng nanosecond phải nằm trong một `long` khác nếu gọi `toNanos()`. Phạm vi `long` nanosecond chỉ tương đương khoảng 292 năm. Do đó một Duration hợp lệ vẫn có thể không chuyển được sang nanosecond `long`.

Các phép đổi sang đơn vị lớn hơn như `toDays()` chia tổng số giây cho 86.400 và bỏ phần lẻ. Vì phép chia số nguyên làm tròn về 0, `Duration.ofHours(-23).toDays()` trả `0` dù Duration vẫn âm. Không dùng giá trị `toDays()` để kết luận dấu của khoảng thời gian.

`toMillis()` có phạm vi lớn hơn `toNanos()` nhưng vẫn hữu hạn; Duration đủ dài vẫn có thể gây `ArithmeticException`. Đừng giả định `toMillis()` luôn an toàn chỉ vì giá trị nguồn là một `Duration` hợp lệ.

Khi cần so sánh hai khoảng thời gian, dùng `compareTo`. Khi cần tính thời gian còn lại, giữ kết quả ở kiểu `Duration`. Chỉ chuyển sang `long` milliseconds/nanoseconds tại biên API thật sự yêu cầu đơn vị đó, và xử lý `ArithmeticException`.

### `abs()` và `negated()` có một trường hợp biên đặc biệt

Với số nguyên có dấu, trị tuyệt đối của giá trị nhỏ nhất không biểu diễn được bằng cùng kiểu vì không có số dương tương ứng. `Duration.MIN` có cùng vấn đề: `Duration.MIN.abs()` và `Duration.MIN.negated()` ném `ArithmeticException`.

Nếu nghiệp vụ cần độ lớn không dấu của mọi Duration, không thể luôn trả về một `Duration` dương. Hãy giữ dấu và so sánh trực tiếp, hoặc dùng một biểu diễn số lớn hơn như `BigInteger` khi thật sự cần trị tuyệt đối vượt giới hạn.

## 7. Giới hạn biểu diễn của Instant

`Instant` biểu diễn một điểm trên timeline Java với epoch seconds và nano-of-second. JDK 27 định nghĩa giới hạn:

| Hằng số | Giá trị |
| --- | --- |
| `Instant.MIN` | `-1000000000-01-01T00:00:00Z` |
| `Instant.MAX` | `+1000000000-12-31T23:59:59.999999999Z` |
| `Instant.EPOCH` | `1970-01-01T00:00:00Z` |

Phạm vi này lớn hơn rất nhiều so với lịch sử và tương lai thường dùng trong ứng dụng, nhưng vẫn hữu hạn. `Instant.ofEpochSecond(long)` nhận tham số `long` không có nghĩa mọi giá trị `long` đều là Instant hợp lệ.

```java
import java.time.DateTimeException;
import java.time.Instant;

public class InstantRangeDemo {
    public static void main(String[] args) {
        System.out.println(Instant.MIN);
        System.out.println(Instant.MAX);

        expectDateTime("beyond MAX", () -> Instant.MAX.plusNanos(1));
        expectDateTime("before MIN", () -> Instant.MIN.minusNanos(1));
        expectDateTime("epoch second out of range", () ->
                Instant.ofEpochSecond(Long.MAX_VALUE));
    }

    static void expectDateTime(String label, Runnable action) {
        try {
            action.run();
            throw new AssertionError(label + " should fail");
        } catch (DateTimeException expected) {
            System.out.println(label + ": DateTimeException");
        }
    }
}
```

`Instant.ofEpochSecond(epochSecond, nanoAdjustment)` cho phép nano adjustment âm hoặc lớn hơn một giây và tự chuẩn hóa về seconds/nano hợp lệ. Tuy nhiên, nếu kết quả sau chuẩn hóa nằm ngoài `Instant.MIN..Instant.MAX`, API ném `DateTimeException`; nếu phép tính số học bên trong tràn, API có thể ném `ArithmeticException`.

## 8. Phân biệt DateTimeException và ArithmeticException

Hai exception biểu thị hai loại giới hạn khác nhau:

| Exception | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `DateTimeException` | Kết quả không phải một giá trị thời gian hợp lệ trong phạm vi kiểu | `Instant.MAX.plusNanos(1)` |
| `ArithmeticException` | Phép tính số học trung gian hoặc chuyển đổi số bị tràn | `Duration.toNanos()` với Duration quá lớn; `Duration.MIN.negated()` |
| `DateTimeParseException` | Chuỗi không thể parse thành biểu diễn thời gian | `Duration.parse("not-a-duration")` |

`Instant.plus(Duration)` và `minus(Duration)` có thể ném `DateTimeException` khi kết quả vượt MIN/MAX và `ArithmeticException` khi phép tính số học tràn. Hãy bắt exception theo chính sách nghiệp vụ; không bắt chung `RuntimeException` rồi âm thầm thay bằng zero vì sẽ che giấu dữ liệu đầu vào hoặc deadline sai.

```java
// Đoạn mã minh họa; base và amount là giá trị do caller cung cấp.
static Instant addStrictly(Instant base, Duration amount) {
    try {
        return base.plus(amount);
    } catch (java.time.DateTimeException ex) {
        throw new IllegalArgumentException(
                "Kết quả nằm ngoài phạm vi Instant", ex);
    } catch (ArithmeticException ex) {
        throw new IllegalArgumentException(
                "Phép tính thời gian bị tràn số", ex);
    }
}
```

Đoạn code trên chuyển exception thư viện thành exception của miền ứng dụng và giữ nguyên cause để chẩn đoán. Nếu caller cần phân biệt hai trường hợp, có thể để exception gốc đi qua hoặc định nghĩa hai loại exception riêng.

## 9. So sánh an toàn và không ép Duration sang đơn vị nhỏ hơn

Một lỗi phổ biến là dùng `toNanos()` để so sánh timeout:

```java
// Không an toàn với Duration rất lớn:
boolean expired = elapsed.toNanos() >= timeout.toNanos();
```

Hai phép chuyển đổi có thể ném `ArithmeticException`. Cách trực tiếp là:

```java
boolean expired = elapsed.compareTo(timeout) >= 0;
```

Tương tự, kiểm tra độ dài dương/âm bằng `isNegative`, `isZero`, `isPositive`; kiểm tra mốc thời gian bằng `isBefore`, `isAfter`, `compareTo`. Những API này làm việc trên biểu diễn nội bộ đã chuẩn hóa và không yêu cầu ép về một đơn vị có phạm vi hẹp hơn.

Nếu thật sự cần milliseconds cho giao thức bên ngoài, hãy xác định rõ chính sách:

- Từ chối giá trị quá lớn bằng exception.
- Giới hạn giá trị trong ngưỡng cho phép (clamp/saturate) nếu nghiệp vụ định nghĩa như vậy.
- Giữ đơn vị seconds + nanos nếu giao thức cho phép.

Không tự viết phép `seconds * 1_000_000_000 + nanos` bằng `long` mà không kiểm tra overflow. Nếu cần tổng số nanosecond vượt phạm vi `long`, có thể tính bằng `BigInteger`:

```java
import java.math.BigInteger;
import java.time.Duration;

static BigInteger toBigNanos(Duration duration) {
    return BigInteger.valueOf(duration.getSeconds())
            .multiply(BigInteger.valueOf(1_000_000_000L))
            .add(BigInteger.valueOf(duration.getNano()));
}
```

Biểu diễn này giữ được dấu và toàn bộ độ chính xác nano của Duration. Chỉ dùng khi hệ thống thực sự cần giá trị số nguyên tổng hợp; các thao tác thời gian thông thường nên tiếp tục dùng `Duration`.

## 10. Deadline và saturated arithmetic trong JDK 27

`Instant.plus(Duration)` ném exception nếu kết quả vượt phạm vi `Instant`. Từ Java 26, `Instant` có thêm `plusSaturating(Duration)`, do đó JDK 27 có thể dùng API này khi chính sách nghiệp vụ muốn giới hạn kết quả ở biên thay vì thất bại:

```java
Instant deadline = Instant.now().plusSaturating(timeout);
```

Nếu phép cộng vượt `Instant.MAX`, kết quả là `Instant.MAX`; nếu cộng Duration âm làm kết quả sớm hơn `Instant.MIN`, kết quả là `Instant.MIN`. Phương thức này không ném `DateTimeException` hoặc `ArithmeticException` do vượt phạm vi/overflow của phép cộng. Đây là lựa chọn phù hợp khi tạo deadline có thể đến từ cấu hình rất lớn và hệ thống định nghĩa “vượt quá phạm vi thì coi như vô hạn về phía đó”.

Lưu ý: JDK 27 có `Instant.plusSaturating(Duration)`; không có method đối xứng `minusSaturating(Duration)`. Nếu cần trừ theo kiểu saturating, phải định nghĩa chính sách và xử lý trường hợp `Duration.MIN` mà `negated()` không biểu diễn được. Ví dụ helper sau dùng quy tắc toán học rằng trừ `Duration.MIN` luôn vượt `Instant.MAX` vì độ lớn của nó lớn hơn toàn bộ phạm vi Instant:

```java
import java.time.Duration;
import java.time.Instant;

static Instant minusSaturating(Instant instant, Duration amount) {
    java.util.Objects.requireNonNull(instant, "instant");
    java.util.Objects.requireNonNull(amount, "amount");
    if (amount.equals(Duration.MIN)) {
        return Instant.MAX;
    }
    return instant.plusSaturating(amount.negated());
}
```

Đây là helper do ứng dụng định nghĩa, không phải method có sẵn trong `Instant`. Chỉ dùng khi chính sách nghiệp vụ thực sự yêu cầu saturation. Với deadline cần phát hiện cấu hình sai, `plus()` và xử lý exception thường phù hợp hơn vì không che giấu giá trị vượt giới hạn.

## 11. Duration ngày và ngày lịch không giống nhau

`Duration` là thời lượng cố định. Một ngày trong Duration luôn bằng 24 giờ. Một ngày lịch ở múi giờ có thể dài 23, 24 hoặc 25 giờ do quy tắc daylight saving time.

```java
import java.time.Duration;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZoneId zone = ZoneId.of("Europe/Paris");
ZonedDateTime beforeTransition = LocalDate.of(2026, 3, 28)
        .atTime(12, 0)
        .atZone(zone);

ZonedDateTime nextCalendarDay = beforeTransition.plusDays(1);
ZonedDateTime after24Hours = beforeTransition.plus(Duration.ofDays(1));

System.out.println(Duration.between(beforeTransition, nextCalendarDay));
System.out.println(Duration.between(beforeTransition, after24Hours));
```

Khi nghiệp vụ nói “ngày mai cùng giờ địa phương”, dùng phép toán trên `ZonedDateTime` hoặc `LocalDate`/`Period`. Khi nghiệp vụ nói “sau đúng 24 giờ”, dùng `Duration.ofHours(24)`. Không thay thế hai khái niệm cho nhau.

## 12. Checklist tính toán thời gian an toàn

1. **Xác định hướng:** `Duration.between(start, end)` âm có thể là dữ liệu hợp lệ; chỉ gọi `abs()` nếu không cần giữ hướng.
2. **Phân biệt zero với negative:** dùng `isZero()` và `isNegative()` riêng; không xem timeout 0 là timeout âm.
3. **So sánh trực tiếp:** dùng `Duration.compareTo()` và `Instant.compareTo()` thay vì chuyển sang nanos/millis.
4. **Giữ độ chính xác:** Instant lưu nano giây, nhưng clock thực tế có thể không đạt độ chính xác nano; đừng coi precision là accuracy.
5. **Kiểm tra phép chuyển đổi:** `Duration.toMillis()`/`toNanos()` và `Instant.toEpochMilli()` có thể làm mất precision hoặc ném `ArithmeticException` nếu vượt phạm vi đích.
6. **Xử lý biên Instant:** `plus`/`minus` có thể ném `DateTimeException` khi vượt `MIN`/`MAX`.
7. **Xử lý overflow Duration:** `plus`, `minus`, `multipliedBy`, `abs`, `negated` và factory có nhân đơn vị có thể ném `ArithmeticException`.
8. **Chọn strict hay saturating:** dùng `Instant.plus()` khi vượt biên là lỗi cần phát hiện; dùng `plusSaturating()` khi nghiệp vụ chủ động muốn chặn tại MIN/MAX.
9. **Đo thời gian trôi qua:** dùng hiệu `System.nanoTime()` thay vì trừ hai `Instant.now()` nếu cần đo elapsed time trong cùng tiến trình.
10. **Phân biệt thời lượng và lịch:** dùng `Duration` cho thời gian cố định; dùng `Period`/`ZonedDateTime` cho ngày tháng theo lịch.

## 13. Tài liệu tham khảo Java SE 27

- [Duration — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Duration.html) — dấu âm/zero/dương, biểu diễn seconds+nanos, MIN/MAX, phép tính và overflow khi chuyển đổi.
- [Instant — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Instant.html) — MIN/MAX, epoch seconds, nano precision, arithmetic, `plusSaturating` và giới hạn clock.
- [Clock — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/Clock.html) — time source có thể thay thế để kiểm thử.
- [System.nanoTime — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html#nanoTime()) — đo thời gian trôi qua, không phải timestamp wall-clock.
- [Temporal — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/temporal/Temporal.html) — phép toán plus/minus và exception contract.
- [ChronoUnit — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/time/temporal/ChronoUnit.html) — phân biệt unit thời gian cố định và unit ngày/tháng theo lịch.

Khi xử lý khoảng thời gian trong ứng dụng Java, hãy giữ nguyên `Duration` và `Instant` càng lâu càng tốt. Kiểm tra dấu bằng API chuyên dụng, so sánh trực tiếp, chọn rõ cách xử lý overflow và chỉ chuyển sang số milliseconds/nanoseconds khi hợp đồng bên ngoài yêu cầu. Cách này giữ được hướng thời gian, độ chính xác và khả năng phát hiện lỗi ở biên biểu diễn.

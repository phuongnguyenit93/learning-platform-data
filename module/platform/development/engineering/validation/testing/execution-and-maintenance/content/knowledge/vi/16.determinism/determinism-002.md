# Tiêm Clock để kiểm soát thời gian hiện tại

Các test liên quan tới thời gian thường khó tái lập nếu code gọi trực tiếp `Instant.now()`, `LocalDate.now()` hoặc `System.currentTimeMillis()`. Một test kiểm tra subscription hết hạn có thể pass hôm nay nhưng fail vào ngày mai; test tính ngày thanh toán có thể phụ thuộc timezone của máy CI; test kiểm tra token còn hiệu lực có thể chạy qua đúng thời điểm hết hạn trong lúc thực thi.

**Tiêm Clock (Clock injection)** là cách đưa nguồn thời gian hiện tại vào thành phần cần kiểm thử thông qua dependency, thay vì để logic nghiệp vụ tự đọc đồng hồ hệ thống. Trong Java, `java.time.Clock` cung cấp abstraction có sẵn để lấy thời điểm hiện tại và timezone. Khi chạy production, ứng dụng dùng clock hệ thống; trong test, có thể dùng `Clock.fixed(...)` để đóng băng thời gian hoặc một clock có thể điều chỉnh để tiến thời gian theo kịch bản.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, kiểm soát thời gian giúp test có kết quả xác định, đặc biệt với expiry, lịch thanh toán, ngày nghiệp vụ, retry window và quy tắc trước/sau một mốc. Cần phân biệt thời gian lịch (wall-clock time) với thời lượng đã trôi qua (elapsed time), chọn timezone rõ ràng và kiểm tra các giá trị biên thay vì dựa vào đồng hồ thật.

## 1. Vì sao đọc đồng hồ hệ thống trực tiếp làm test khó ổn định?

Giả sử một service quyết định subscription còn hoạt động hay không:

```java
boolean isActive(Instant expiresAt) {
    return Instant.now().isBefore(expiresAt);
}
```

Kết quả phụ thuộc vào thời điểm test thực sự chạy. Nếu `expiresAt` được tạo bằng `Instant.now().plusSeconds(1)`, test có thể pass hoặc fail tùy tốc độ máy, tải CI và thời gian scheduling. Khi test chạy qua đúng thời điểm expiry, kết quả thay đổi dù source code và input logic không đổi.

Những vấn đề thường gặp:

- **Không xác định được thời điểm:** test không thể đặt chính xác “hiện tại” vào trước, đúng tại hoặc sau một mốc.
- **Phụ thuộc ngày chạy:** logic ngày cuối tháng, năm nhuận hoặc đầu năm cho kết quả khác theo ngày thực thi.
- **Phụ thuộc timezone máy:** máy developer và CI có thể dùng timezone khác nhau.
- **Race tại ranh giới:** test tạo timestamp và kiểm tra sau đó có thể vượt qua thời điểm hết hạn.
- **Khó tái hiện lỗi:** một lỗi xảy ra vào một ngày/giờ cụ thể khó tái lập sau khi thời điểm đó đã qua.
- **Khó kiểm tra thời gian dài:** test chu kỳ 30 ngày, token 1 giờ hoặc retry window không nên phải chờ thời gian thật.

Đưa nguồn thời gian thành dependency cho phép test quyết định “hiện tại” là thời điểm nào. Cùng một input và cùng một clock sẽ tạo kết quả có thể lặp lại.

## 2. `java.time.Clock` cung cấp điều gì?

`Clock` là abstraction trong Java Time API, thuộc package `java.time`. Nó cung cấp thời điểm hiện tại dưới dạng `Instant`, timezone và các factory để tạo nguồn thời gian khác nhau.

Các phương thức thường dùng:

| API | Công dụng |
|---|---|
| `Clock.systemUTC()` | Clock hệ thống dùng UTC. |
| `Clock.system(ZoneId)` | Clock hệ thống với timezone được chỉ định. |
| `Clock.fixed(Instant, ZoneId)` | Clock luôn trả về một instant cố định. |
| `Clock.offset(Clock, Duration)` | Clock trả thời gian của clock gốc cộng/trừ một độ lệch. |
| `Clock.tick(Clock, Duration)` | Clock chỉ cập nhật theo bước tick và cắt thời điểm về ranh giới tick trước đó. |
| `clock.instant()` | Lấy thời điểm hiện tại theo clock dưới dạng `Instant`. |
| `clock.millis()` | Lấy epoch milliseconds theo clock. |
| `clock.getZone()` | Lấy timezone của clock. |
| `clock.withZone(ZoneId)` | Tạo clock tương ứng với timezone khác nhưng cùng nguồn thời gian. |

`Clock` không phải một timer hoặc scheduler tổng quát. Nó cung cấp nguồn thời gian lịch để code đọc “bây giờ”. Nó không tự điều khiển `Thread.sleep`, `ScheduledExecutorService`, timer của framework hoặc đồng hồ trong database.

## 3. Tiêm Clock qua constructor

Một cách đơn giản là nhận `Clock` trong constructor của service. Logic nghiệp vụ dùng clock được tiêm để lấy thời gian hiện tại.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class SubscriptionPolicy {
    private final Clock clock;

    public SubscriptionPolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public boolean isActive(Instant expiresAt) {
        return clock.instant().isBefore(expiresAt);
    }
}
```

Ở composition root của ứng dụng, cung cấp clock hệ thống:

```java
SubscriptionPolicy policy = new SubscriptionPolicy(Clock.systemUTC());
```

Trong test, cung cấp clock cố định. Code nghiệp vụ không cần biết clock đến từ hệ thống hay test; nó chỉ phụ thuộc vào abstraction `Clock`.

Constructor injection làm dependency hiển thị rõ ràng và tránh trạng thái global. Nếu dự án dùng Spring hoặc DI container khác, có thể đăng ký một bean `Clock` duy nhất ở cấu hình ứng dụng rồi inject vào service. Test có thể thay bean bằng clock cố định theo test context, nhưng cần tránh một mutable clock dùng chung giữa các test chạy song song.

## 4. Thay các lời gọi `now()` trực tiếp

Các API `now()` không có tham số thường tự đọc clock hệ thống. Khi cần kiểm soát thời gian, dùng overload nhận `Clock`:

```java
Instant createdAt = Instant.now(clock);
LocalDate businessDate = LocalDate.now(clock);
LocalDateTime localTimestamp = LocalDateTime.now(clock);
ZonedDateTime zonedTimestamp = ZonedDateTime.now(clock);
```

Một số kiểu dữ liệu như `OffsetDateTime` cũng có overload nhận clock. Hãy giữ kiểu thời gian phù hợp với ý nghĩa nghiệp vụ:

- Dùng `Instant` cho một thời điểm tuyệt đối trên timeline.
- Dùng `LocalDate` cho ngày nghiệp vụ không gắn giờ cụ thể, ví dụ ngày hóa đơn theo lịch địa phương.
- Dùng `ZonedDateTime` khi cần thời điểm kèm timezone/zone rules.
- Dùng `OffsetDateTime` khi cần giữ UTC offset tại thời điểm ghi nhận.
- Dùng `LocalDateTime` chỉ khi ngữ cảnh timezone được xác định ở nơi khác; bản thân nó không đại diện một thời điểm tuyệt đối.

Tránh trộn `Instant.now(clock)` với `LocalDate.now()` không tham số trong cùng một logic. Một phần code sẽ dùng thời gian giả, phần còn lại vẫn đọc đồng hồ thật và kết quả không còn xác định.

## 5. Dùng `Clock.fixed()` để đóng băng thời gian

`Clock.fixed()` là lựa chọn đơn giản nhất cho đa số test. Nó luôn trả cùng một `Instant`, bất kể test mất bao lâu để chạy.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
    Instant.parse("2026-06-15T10:30:00Z"),
    ZoneOffset.UTC
);
```

Mọi lời gọi `fixedClock.instant()` đều trả về `2026-06-15T10:30:00Z`. Test có thể dùng cùng clock để kiểm tra tạo timestamp, tính hạn hoặc chọn ngày nghiệp vụ.

Ví dụ kiểm tra subscription còn hoạt động:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

@Test
void subscriptionIsActiveBeforeExpiry() {
    Clock clock = Clock.fixed(
        Instant.parse("2026-06-15T10:30:00Z"),
        ZoneOffset.UTC
    );
    SubscriptionPolicy policy = new SubscriptionPolicy(clock);

    boolean active = policy.isActive(
        Instant.parse("2026-06-15T10:30:01Z")
    );

    assertTrue(active);
}
```

Không cần `Thread.sleep()` để đợi đồng hồ tới thời điểm mong muốn. Test xác định thời gian ngay từ lúc khởi tạo clock.

## 6. Kiểm tra ranh giới trước, đúng tại và sau thời điểm hết hạn

Các lỗi thời gian thường xuất hiện ở điều kiện so sánh. Cần xác định chính xác thời điểm hết hạn có còn hiệu lực hay không.

Ví dụ hợp đồng quy định subscription có hiệu lực khi `now < expiresAt`, nghĩa là hết hạn tại đúng `expiresAt`:

```java
public boolean isActive(Instant expiresAt) {
    return clock.instant().isBefore(expiresAt);
}
```

Test ba điểm biên:

```java
@Test
void checksExpiryBoundary() {
    Instant expiry = Instant.parse("2026-06-15T10:30:00Z");

    assertTrue(new SubscriptionPolicy(
        Clock.fixed(expiry.minusNanos(1), ZoneOffset.UTC)
    ).isActive(expiry));

    assertFalse(new SubscriptionPolicy(
        Clock.fixed(expiry, ZoneOffset.UTC)
    ).isActive(expiry));

    assertFalse(new SubscriptionPolicy(
        Clock.fixed(expiry.plusNanos(1), ZoneOffset.UTC)
    ).isActive(expiry));
}
```

Ví dụ này xác định rõ điều kiện là exclusive ở thời điểm hết hạn. Nếu nghiệp vụ quy định hiệu lực tới hết ngày hoặc bao gồm đúng mốc cuối, expected result và phép so sánh phải được điều chỉnh theo hợp đồng. Không tự mặc định `isBefore`, `isAfter` hay `equals` là đúng nếu chưa xác định ngữ nghĩa biên.

## 7. Dùng `Clock.offset()` cho các kịch bản lệch thời gian

`Clock.offset()` tạo một clock có thời gian bằng clock gốc cộng một `Duration`. Nó hữu ích khi cần mô phỏng clock chạy trước hoặc sau một khoảng mà không viết implementation riêng.

```java
Clock baseClock = Clock.fixed(
    Instant.parse("2026-06-15T10:30:00Z"),
    ZoneOffset.UTC
);

Clock oneDayLater = Clock.offset(baseClock, Duration.ofDays(1));
Clock oneHourEarlier = Clock.offset(baseClock, Duration.ofHours(-1));
```

`oneDayLater.instant()` trả thời điểm sau clock gốc 24 giờ. Đây là độ lệch theo duration, không phải quy tắc “ngày lịch kế tiếp” ở mọi timezone. Khi kiểm tra ngày nghiệp vụ, hãy dùng `LocalDate`/`ZonedDateTime` với zone phù hợp thay vì giả định một ngày lịch luôn bằng 24 giờ.

`Clock.offset()` phù hợp với test có một hoặc vài mốc cố định. Nếu cần tiến thời gian nhiều lần trong cùng test, một mutable test clock có thể dễ đọc hơn.

## 8. Tạo MutableClock để tiến thời gian trong test

`Clock.fixed()` không thể thay đổi sau khi tạo. Với test cần kiểm tra trước/sau nhiều mốc, có thể tạo implementation `Clock` chỉ dùng trong test. Ví dụ sau dùng `AtomicReference` để việc cập nhật instant an toàn hơn khi nhiều thread đọc clock trong một test.

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

final class MutableClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    MutableClock(Instant initial, ZoneId zone) {
        this(new AtomicReference<>(Objects.requireNonNull(initial)), zone);
    }

    private MutableClock(AtomicReference<Instant> current, ZoneId zone) {
        this.current = current;
        this.zone = Objects.requireNonNull(zone);
    }

    void setInstant(Instant instant) {
        current.set(Objects.requireNonNull(instant));
    }

    void advance(Duration duration) {
        current.updateAndGet(value -> value.plus(duration));
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId zone) {
        return new MutableClock(current, zone);
    }

    @Override
    public Instant instant() {
        return current.get();
    }
}
```

MutableClock là test utility, không nên dùng làm clock mặc định của production. `withZone()` giữ chung nguồn instant nhưng trả clock có zone khác; điều này phù hợp với contract của `Clock`, trong đó zone ảnh hưởng cách chuyển instant thành local date/time chứ không thay đổi instant tuyệt đối.

Ví dụ tiến thời gian qua hạn 30 ngày:

```java
@Test
void subscriptionExpiresAfterThirtyDays() {
    Instant start = Instant.parse("2026-01-01T00:00:00Z");
    MutableClock clock = new MutableClock(start, ZoneOffset.UTC);
    SubscriptionPolicy policy = new SubscriptionPolicy(clock);
    Instant expiry = start.plus(Duration.ofDays(30));

    assertTrue(policy.isActive(expiry));

    clock.advance(Duration.ofDays(30));

    assertFalse(policy.isActive(expiry));
}
```

Test chạy tức thời; không cần chờ 30 ngày thật. Nếu test chạy song song, tạo một MutableClock riêng cho mỗi test hoặc mỗi fixture. Không chia sẻ một clock mutable static giữa test vì một test có thể đẩy thời gian của test khác.

## 9. Đặt clock ở composition root và cấu hình production rõ ràng

Ứng dụng nên tạo clock tại điểm cấu hình dependency rồi truyền xuống service. Ví dụ:

```java
public final class Application {
    public static void main(String[] args) {
        Clock clock = Clock.systemUTC();
        SubscriptionPolicy subscriptionPolicy =
            new SubscriptionPolicy(clock);

        // Khởi tạo các thành phần còn lại với cùng nguồn thời gian phù hợp.
    }
}
```

Dùng `Clock.systemUTC()` thường thuận tiện cho timestamp tuyệt đối và lưu trữ. Nếu logic cần ngày địa phương, chuyển instant sang zone nghiệp vụ rõ ràng thay vì dựa vào timezone mặc định của máy.

Trong ứng dụng có nhiều service, có thể dùng một clock system immutable được chia sẻ. Với test, tạo clock riêng cho từng test context hoặc scope. Không cần inject clock vào mọi class; chỉ inject vào thành phần thực sự đọc thời gian. Các hàm thuần có thể nhận `Instant now` hoặc `LocalDate businessDate` như input nếu điều đó làm hợp đồng đơn giản hơn.

## 10. Phân biệt UTC, timezone và ngày nghiệp vụ

`Instant` biểu diễn một thời điểm tuyệt đối. `ZoneId` cung cấp quy tắc chuyển thời điểm đó thành giờ/ngày địa phương. `Clock` mang cả nguồn thời gian và zone được dùng khi tạo các kiểu local.

Ví dụ:

```java
Instant instant = Instant.parse("2026-06-15T17:00:00Z");
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
Clock clock = Clock.fixed(instant, businessZone);

LocalDate date = LocalDate.now(clock);
ZonedDateTime dateTime = ZonedDateTime.now(clock);
```

Với instant trên, ngày/giờ địa phương được tính theo quy tắc của `Asia/Ho_Chi_Minh`. Nếu máy CI chạy ở UTC nhưng code dùng `Clock.systemDefaultZone()`, `LocalDate.now()` có thể trả ngày khác với máy developer gần thời điểm nửa đêm.

Nguyên tắc:

- Lưu timestamp hệ thống dưới dạng `Instant` hoặc kiểu có offset/zone theo hợp đồng.
- Chọn `ZoneId` theo nghiệp vụ, ví dụ timezone của cửa hàng hoặc thị trường.
- Không dùng timezone mặc định của OS làm quy tắc nghiệp vụ ngầm.
- Chuyển instant sang local date/time tại ranh giới cần hiển thị hoặc tính lịch.
- Ghi timezone trong log/report khi giờ địa phương có ý nghĩa.

## 11. Kiểm tra DST và ngày lịch

Một ngày lịch tại một timezone không phải lúc nào cũng dài đúng 24 giờ. Khi chuyển sang/ra khỏi Daylight Saving Time (DST), một ngày địa phương có thể ngắn hơn hoặc dài hơn. Một số local time có thể không tồn tại hoặc xuất hiện hai lần trong ngày chuyển đổi.

Vì vậy, cần phân biệt:

- **Thời lượng:** “sau 24 giờ” thường được biểu diễn bằng `Duration.ofHours(24)` trên timeline.
- **Ngày lịch kế tiếp:** “ngày mai lúc cùng giờ địa phương” cần tính theo `LocalDate`/`ZonedDateTime` và `ZoneId`.
- **Đầu ngày nghiệp vụ:** dùng `LocalDate.atStartOfDay(zone)` để áp dụng quy tắc zone cho ngày đó.

Ví dụ:

```java
ZoneId zone = ZoneId.of("America/New_York");
ZonedDateTime start = ZonedDateTime.of(
    2026, 3, 7, 12, 0, 0, 0, zone
);

ZonedDateTime afterTwentyFourHours = start.plus(Duration.ofHours(24));
ZonedDateTime sameLocalTimeNextDay = start.plusDays(1);
```

Ở vùng có DST, hai kết quả có thể khác nhau về giờ địa phương. Ví dụ dùng ngày cụ thể chỉ minh họa cách phân biệt; test thực tế nên chọn transition theo `ZoneRules` của zone và JDK đang chạy. Không hard-code giả định rằng mọi ngày đều có 86.400 giây.

Test DST nên xác định expected khi local time nằm trong gap hoặc overlap. API `ZonedDateTime` có quy tắc xử lý mặc định, nhưng nghiệp vụ có thể cần chính sách khác, ví dụ chọn offset sớm/muộn hoặc từ chối giờ không tồn tại. Hãy ghi chính sách đó thành expected result.

## 12. Kiểm soát thời gian trong expiry, token và session

Các quy tắc hết hạn nên so sánh những giá trị tuyệt đối với một clock được tiêm. Ví dụ:

```java
public boolean isTokenValid(Instant expiresAt) {
    Instant now = clock.instant();
    return now.isBefore(expiresAt);
}
```

Các case nên có:

- Token còn hiệu lực trước expiry.
- Token hết hiệu lực đúng tại expiry theo quy tắc exclusive/inclusive đã định.
- Token hết hiệu lực sau expiry.
- Token chưa có `expiresAt` hoặc giá trị không hợp lệ theo hợp đồng.
- Clock có độ lệch được xử lý theo chính sách nếu hệ thống cho phép clock skew.
- Refresh token và access token có các mốc khác nhau.

Nếu hệ thống cho phép clock skew vài giây giữa các service, ngưỡng dung sai phải là một quy tắc có chủ đích và được test. Không tự thêm grace period chỉ để test pass. Với token do bên ngoài phát hành, thời gian xác minh còn phụ thuộc clock của issuer/resource server và cấu hình thư viện; một unit test dùng clock giả ở service không tự kiểm tra clock của provider.

## 13. Kiểm soát ngày thanh toán, billing và kỳ báo cáo

Logic billing thường nhạy với ngày cuối tháng, đầu tháng, năm nhuận và timezone của khách hàng/tổ chức.

Những case nên kiểm tra:

- Ngày đầu và ngày cuối kỳ.
- Tháng có 28, 29, 30 và 31 ngày.
- Ngày 29/02 trong năm nhuận và quy tắc khi cộng một năm từ ngày này.
- Thời điểm gần nửa đêm theo timezone nghiệp vụ.
- Kỳ thanh toán theo ngày lịch so với chu kỳ duration.
- Khoảng thời gian bắt đầu/kết thúc có inclusive hay exclusive.
- Thay đổi timezone hoặc daylight-saving rule nếu thị trường áp dụng DST.

Ví dụ, nếu một báo cáo lấy dữ liệu trong khoảng `[start, end)`, test nên xác minh record tại đúng `start` được tính và record tại đúng `end` không được tính. Cách dùng khoảng nửa mở giúp các kỳ liên tiếp không bị đếm trùng ở ranh giới.

Không dùng `Duration.ofDays(30)` thay cho “một tháng lịch” nếu nghiệp vụ yêu cầu tháng. Dùng `Period.ofMonths(1)` hoặc thao tác `LocalDate.plusMonths(1)` theo quy tắc ngày cuối tháng đã thống nhất. `Duration` biểu diễn thời lượng; `Period` biểu diễn lượng thời gian theo năm/tháng/ngày lịch.

## 14. Không dùng Clock để đo thời lượng thực thi

`Clock` mô tả thời gian lịch (wall-clock time), có thể bị điều chỉnh bởi NTP, quản trị viên hoặc thay đổi đồng hồ hệ thống. Nó không phải nguồn phù hợp để đo elapsed time hoặc timeout cần tính đơn điệu.

Để đo thời lượng trong JVM, dùng `System.nanoTime()`:

```java
long started = System.nanoTime();
performOperation();
long elapsedNanos = System.nanoTime() - started;
```

`nanoTime()` chỉ dùng để đo chênh lệch trong cùng process; không dùng giá trị tuyệt đối để lưu timestamp hoặc so sánh giữa máy. Nếu cần test logic timeout/duration một cách xác định, có thể inject một abstraction riêng như `Ticker`/monotonic time source và dùng fake ticker trong test.

Phân biệt rõ hai nhu cầu:

| Nhu cầu | Nguồn phù hợp |
|---|---|
| “Bây giờ là ngày nào?” | `Clock` và `LocalDate` |
| “Token hết hạn lúc nào?” | `Clock` và `Instant` |
| “Đã qua thời điểm deadline chưa?” | `Clock` so với `Instant` deadline |
| “Request mất bao lâu?” | `System.nanoTime()` hoặc monotonic ticker |
| “Đợi tối đa 2 giây để polling?” | Timeout dựa trên monotonic time hoặc cơ chế wait của framework |
| “Chạy tác vụ sau 5 phút?” | Scheduler/timer abstraction; `Clock` một mình không điều khiển scheduler |

Không thay `System.nanoTime()` bằng `Clock.instant()` để đo thời gian chạy. Nếu wall clock nhảy lùi hoặc tiến, phép trừ timestamp có thể sai hoặc âm.

## 15. Clock injection không tự điều khiển scheduler hoặc sleep

Một lỗi hiểu nhầm phổ biến là tiêm `Clock.fixed()` rồi kỳ vọng toàn bộ ứng dụng “du hành thời gian”. `Clock` chỉ ảnh hưởng code nào thực sự đọc clock đó.

Nó không tự động:

- Làm `Thread.sleep()` kết thúc ngay.
- Tiến `ScheduledExecutorService` tới thời điểm chạy task.
- Điều khiển timer nội bộ của framework hoặc thư viện bên thứ ba.
- Thay đồng hồ của database, message broker hoặc provider ngoài.
- Kích hoạt job scheduler chỉ vì instant trong clock đã tăng.
- Thay timestamp do hệ thống khác tự tạo.

Nếu test lịch chạy hoặc retry scheduler, cần inject scheduler abstraction hoặc dùng virtual-time scheduler của framework phù hợp. Nếu test consumer chờ message, dùng broker/test harness và polling có timeout; không giả định thay clock là message sẽ được giao ngay.

Với reactive stream hoặc framework có virtual scheduler, cần điều khiển cả clock và scheduler nếu logic dùng cả thời gian lịch lẫn timer. Hai khái niệm này liên quan nhưng có trách nhiệm khác nhau.

## 16. Tránh static mutable clock và global time override

Một số dự án tạo `static Clock` có thể thay đổi trong test hoặc dùng static mocking cho `Instant.now()`. Cách này dễ làm các test ảnh hưởng lẫn nhau khi chạy song song.

Rủi ro:

- Test A đặt clock sang tháng sau trong lúc test B đang kiểm tra ngày hiện tại.
- Test fail trước khi reset clock, làm test tiếp theo nhận thời gian giả.
- Parallel execution làm thứ tự thay đổi và tạo lỗi khó tái lập.
- Code production có thể vô tình phụ thuộc vào hook chỉ dành cho test.
- Một số thư viện hoặc class khác vẫn đọc clock hệ thống nên thời gian trong ứng dụng không đồng nhất.

Ưu tiên constructor injection hoặc scope dependency theo test. Nếu buộc phải thay global state trong test legacy, phải serialize các test đó, khôi phục trong `finally`/extension teardown và ghi rõ giới hạn. Đây nên là biện pháp chuyển tiếp, không phải thiết kế mặc định.

## 17. Kiểm tra clock skew giữa các service

Trong hệ thống phân tán, mỗi host có đồng hồ hệ thống riêng. NTP thường giúp đồng bộ nhưng không bảo đảm mọi máy luôn có cùng instant chính xác tuyệt đối. Một event có thể được tạo ở service A và xử lý ở service B với timestamp hơi lệch.

Test cần phân biệt:

- Timestamp nghiệp vụ do service nào làm nguồn có thẩm quyền?
- Hệ thống so sánh `Instant` tuyệt đối hay local time?
- Có dung sai clock skew không và áp dụng ở ranh giới nào?
- Thứ tự sự kiện dựa vào timestamp, sequence number hay broker offset?
- Có thể xảy ra timestamp trùng hoặc lùi không?

Không dùng timestamp từ hai host làm bằng chứng thứ tự tuyệt đối nếu hệ thống không có bảo đảm đồng bộ tương ứng. Với ordering nghiệp vụ, sequence/version hoặc broker offset thường đáng tin cậy hơn việc so sánh timestamp đơn thuần.

Clock injection ở unit test giúp kiểm tra logic của một service, nhưng không thay thế integration test về đồng bộ thời gian, cấu hình NTP, timestamp từ database hoặc clock của provider.

## 18. Đưa Clock vào fixture JUnit

Nếu nhiều test cần cùng một instant, có thể tạo factory hoặc fixture trả clock cố định. Mỗi test nên nhận clock riêng nếu có thể thay đổi.

```java
class SubscriptionPolicyTest {
    private static final Instant NOW =
        Instant.parse("2026-06-15T10:30:00Z");

    private Clock clock;
    private SubscriptionPolicy policy;

    @BeforeEach
    void setUp() {
        clock = Clock.fixed(NOW, ZoneOffset.UTC);
        policy = new SubscriptionPolicy(clock);
    }

    @Test
    void isActiveBeforeExpiry() {
        assertTrue(policy.isActive(NOW.plusSeconds(1)));
    }

    @Test
    void isInactiveAtExpiry() {
        assertFalse(policy.isActive(NOW));
    }
}
```

Clock fixed là immutable nên có thể chia sẻ an toàn, nhưng vẫn nên tạo dependency trong setup để mỗi test thể hiện rõ thời gian của nó. Với MutableClock, luôn reset hoặc tạo mới trong `@BeforeEach`; không để instant từ test trước tồn tại ngoài ý muốn.

## 19. Dùng parameterized test cho các mốc thời gian

Các giá trị biên có thể được kiểm tra bằng parameterized test để giảm lặp và làm rõ quy tắc:

```java
@ParameterizedTest
@CsvSource({
    "2026-06-15T10:29:59.999999999Z, true",
    "2026-06-15T10:30:00Z, false",
    "2026-06-15T10:30:00.000000001Z, false"
})
void validatesSubscriptionAtExpiryBoundary(String nowText, boolean expected) {
    Instant now = Instant.parse(nowText);
    Instant expiry = Instant.parse("2026-06-15T10:30:00Z");
    SubscriptionPolicy policy = new SubscriptionPolicy(
        Clock.fixed(now, ZoneOffset.UTC)
    );

    assertEquals(expected, policy.isActive(expiry));
}
```

Ví dụ cần các import JUnit Jupiter parameterized test tương ứng. Các giá trị minh họa kiểm tra một nanosecond trước và sau expiry. Nếu độ chính xác nghiệp vụ chỉ tới milliseconds hoặc seconds, nên kiểm tra theo precision của hệ thống và kiểu dữ liệu lưu trữ; không tạo expected ở độ chính xác cao hơn điều mà ứng dụng có thể bảo toàn.

## 20. Độ chính xác và cách làm tròn thời gian

Không phải clock hệ thống nào cũng cung cấp độ chính xác nanosecond dù API trả `Instant` có phần nanosecond. Độ chính xác thực tế phụ thuộc OS, JVM và nguồn thời gian. Database column cũng có thể lưu timestamp với precision thấp hơn.

Khi viết test:

- Xác định precision của timestamp trong database, API và domain model.
- So sánh theo precision được hợp đồng quy định.
- Tránh assertion equality giữa hai timestamp được tạo ở hai nơi đọc clock riêng biệt.
- Nếu cần một timestamp chung, đọc một lần rồi truyền giá trị đó xuống các thao tác.
- Không dùng `Clock.tick()` để giả định clock hệ thống có độ chính xác cao hơn; tick clock chỉ cắt thời điểm về ranh giới tick và giảm độ phân giải quan sát được.

Ví dụ, nếu database lưu milliseconds, test không nên yêu cầu round-trip giữ nguyên nanoseconds. Có thể chuẩn hóa expected về milliseconds hoặc so sánh trong sai số được đặc tả.

## 21. Clock trong API, persistence và audit

Clock injection cũng giúp tạo timestamp nhất quán cho nhiều bản ghi trong cùng một thao tác. Thay vì gọi `Instant.now()` nhiều lần, service đọc một lần:

```java
Instant occurredAt = clock.instant();

Order order = orderRepository.create(command, occurredAt);
OutboxEvent event = outboxRepository.append(
    "OrderPlaced",
    order.id(),
    occurredAt
);
```

Điều này giúp order và outbox event có timestamp cùng nguồn và tránh chênh lệch không cần thiết. Nếu cần timestamp database-generated, test phải xác định database là nguồn có thẩm quyền và kiểm tra bằng integration test; clock Java không điều khiển `CURRENT_TIMESTAMP` trong database.

Với audit log, ghi instant theo UTC và giữ metadata về actor, correlation ID, event ID và nguồn timestamp. Không lấy local date/time thiếu zone làm timestamp duy nhất cho audit phân tán.

## 22. Ví dụ xuyên suốt: subscription hết hạn theo ngày địa phương

Giả sử gói dịch vụ có hiệu lực đến đầu ngày kế tiếp theo timezone của khách hàng. Quy tắc này khác với “cộng đúng 24 giờ”.

**Thiết kế**

```java
public final class DailyAccessPolicy {
    private final Clock clock;
    private final ZoneId businessZone;

    public DailyAccessPolicy(Clock clock, ZoneId businessZone) {
        this.clock = clock;
        this.businessZone = businessZone;
    }

    public boolean isAllowedUntil(LocalDate validThrough) {
        LocalDate today = LocalDate.now(clock.withZone(businessZone));
        return !today.isAfter(validThrough);
    }
}
```

**Test**

```java
@Test
void allowsAccessOnLastValidBusinessDate() {
    Instant now = Instant.parse("2026-06-15T17:00:00Z");
    Clock clock = Clock.fixed(now, ZoneOffset.UTC);
    ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

    DailyAccessPolicy policy = new DailyAccessPolicy(clock, zone);

    assertTrue(policy.isAllowedUntil(LocalDate.of(2026, 6, 16)));
}
```

Ví dụ minh họa cách chuyển instant sang ngày địa phương. Trong thực tế, cần xác định rõ “có hiệu lực đến ngày” là bao gồm hết ngày đó hay hết hạn tại đầu ngày tiếp theo; nếu cần một instant expiry chính xác, hãy tính `validThrough.plusDays(1).atStartOfDay(zone).toInstant()` và so sánh với `clock.instant()`. Test cần bao gồm ngay trước và đúng tại instant expiry.

## 23. Những lỗi thường gặp khi tiêm Clock

- **Chỉ inject clock vào một lớp:** lớp khác vẫn gọi `Instant.now()` hoặc `LocalDate.now()` trực tiếp nên test chưa kiểm soát được toàn bộ logic.
- **Dùng `Clock.systemDefaultZone()` trong logic nghiệp vụ:** kết quả phụ thuộc cấu hình OS/runner.
- **Dùng `LocalDateTime` như timestamp tuyệt đối:** thiếu zone/offset khiến thời điểm có thể mơ hồ.
- **Dùng `Duration.ofDays(1)` thay cho ngày lịch:** sai khi timezone có DST hoặc nghiệp vụ dùng calendar day.
- **Dùng Clock để đo timeout:** wall clock có thể nhảy; elapsed time cần monotonic source.
- **Cho rằng fixed clock điều khiển scheduler:** timer và background task vẫn chạy theo scheduler riêng.
- **Chia sẻ mutable clock giữa test song song:** test khác có thể thay đổi “hiện tại”.
- **Mock static `now()` ở mọi nơi:** tạo global state, khó bảo trì và có thể bỏ sót thư viện ngoài.
- **Không kiểm tra đúng mốc expiry:** chỉ test một thời điểm ở xa ranh giới, bỏ sót lỗi `isBefore`/`isAfter`.
- **Không xác định precision:** test đòi nanosecond trong khi database/API chỉ lưu milliseconds.
- **Giả định clock các service đồng bộ tuyệt đối:** timestamp phân tán có thể lệch hoặc trùng.
- **Để client kiểm soát clock server:** request người dùng không nên được tin là nguồn thời gian có thẩm quyền cho logic bảo mật/nghiệp vụ.

## 24. Checklist kiểm soát thời gian trong test

**Thiết kế code**

- [ ] Thành phần cần biết thời gian nhận `Clock` qua constructor/DI hoặc nhận thời điểm như input.
- [ ] Không gọi `now()` không tham số trong logic cần kiểm soát.
- [ ] Dùng kiểu thời gian phù hợp: `Instant`, `LocalDate`, `ZonedDateTime` hoặc `OffsetDateTime`.
- [ ] Clock production được cấu hình rõ; timezone nghiệp vụ không phụ thuộc mặc định máy.
- [ ] Tách wall-clock time khỏi monotonic elapsed time và scheduler.

**Thiết kế test**

- [ ] Dùng `Clock.fixed()` cho test có một thời điểm xác định.
- [ ] Dùng MutableClock riêng cho test cần tiến thời gian.
- [ ] Kiểm tra trước, đúng tại và sau mốc expiry/deadline.
- [ ] Có case ngày cuối tháng, năm nhuận, timezone và DST khi nghiệp vụ liên quan.
- [ ] Precision của expected phù hợp với API/database.
- [ ] Không dùng sleep hoặc chờ thời gian thật để kiểm tra logic ngày/giờ.

**Vận hành và truy vết**

- [ ] Không chia sẻ mutable clock giữa test chạy song song.
- [ ] Ghi timezone, instant, run ID và build khi thời gian ảnh hưởng kết quả.
- [ ] Kiểm tra nguồn timestamp bên ngoài như database/provider nếu thuộc phạm vi tích hợp.
- [ ] Scheduler/virtual time được điều khiển riêng khi test job hoặc timer.
- [ ] Không để client hoặc dữ liệu không tin cậy quyết định thời gian hiện tại của server.

Tiêm `Clock` biến thời gian hiện tại từ một yếu tố bên ngoài thành dependency có thể kiểm soát. Dùng clock hệ thống ở composition root, clock cố định cho test đơn giản và mutable clock khi cần tiến qua nhiều mốc; chọn timezone theo nghiệp vụ và kiểm tra ranh giới thời gian một cách tường minh. Đồng thời, dùng monotonic time cho elapsed duration và scheduler abstraction cho tác vụ hẹn giờ. Cách tổ chức này giúp test thời gian chạy nhanh, xác định và có thể tái lập trong CI/CD.

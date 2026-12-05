# Phân biệt lịch theo khoảng thời gian với lịch theo ngày giờ nghiệp vụ

## 1. Hai loại thời gian phục vụ hai mục đích khác nhau

Một hệ thống Java có thể cần chạy tác vụ sau 15 phút kể từ lúc nhận yêu cầu, hoặc chạy lúc 09:00 mỗi ngày theo múi giờ của khách hàng. Hai yêu cầu nghe gần giống nhau nhưng biểu diễn **hai loại thời gian khác nhau**:

- **Khoảng thời gian (elapsed time / duration):** đo thời gian trôi qua từ một mốc tương đối, ví dụ sau 15 phút, sau 3 giây hoặc cứ mỗi 10 giây.
- **Ngày giờ nghiệp vụ (wall-clock / calendar time):** xác định một thời điểm trên lịch, gắn với ngày, giờ và thường cả múi giờ, ví dụ 09:00 ngày làm việc tiếp theo tại `Asia/Ho_Chi_Minh`.

Java cung cấp `ScheduledExecutorService` từ Java 5 để lập lịch theo **độ trễ tương đối** và chạy tác vụ định kỳ theo chu kỳ. API này không phải bộ lập lịch lịch nghiệp vụ có khả năng tự hiểu ngày lễ, múi giờ hay quy tắc giờ mùa hè.

Với lịch theo ngày giờ nghiệp vụ, ứng dụng cần chuyển thời điểm lịch thành một `Instant` cụ thể, tính độ trễ đến thời điểm đó rồi lập lịch một lần; hoặc sử dụng một hệ thống scheduler có hỗ trợ lịch và lưu trạng thái bền vững.

| Câu hỏi | Khoảng thời gian | Ngày giờ nghiệp vụ |
| --- | --- | --- |
| Ví dụ | Chạy sau 15 phút | Chạy lúc 09:00 ngày mai |
| Cách biểu diễn | `Duration`, số delay + `TimeUnit` | `LocalDateTime`, `ZonedDateTime`, `Instant`, `ZoneId` |
| Mốc tham chiếu | Thời điểm bắt đầu đo | Ngày, giờ và múi giờ trên lịch |
| API thường dùng | `schedule`, `scheduleAtFixedRate`, `scheduleWithFixedDelay` | Tính thời điểm đích rồi gọi `schedule`, hoặc calendar scheduler |
| Vấn đề cần chú ý | Thời gian xử lý, độ trễ, deadline | Múi giờ, DST, ngày lễ, đổi giờ hệ thống, lịch qua restart |

## 2. Khoảng thời gian: chạy sau một độ trễ

Khi yêu cầu là “chạy sau 30 giây kể từ lúc sự kiện xảy ra”, ứng dụng không cần biết hiện tại là mấy giờ theo lịch. Nó chỉ cần đo thời gian đã trôi qua.

`ScheduledExecutorService.schedule` nhận độ trễ và đơn vị thời gian:

```java
ScheduledFuture<?> future = scheduler.schedule(
        task,
        30,
        TimeUnit.SECONDS
);
```

Các đơn vị thường dùng là `NANOSECONDS`, `MICROSECONDS`, `MILLISECONDS`, `SECONDS`, `MINUTES`, `HOURS` và `DAYS`.

Độ trễ bằng 0 hoặc số âm được xem như yêu cầu thực thi ngay khi có thể. Độ trễ dương xác định thời điểm task **đủ điều kiện** chạy sau khoảng chờ đó.

Ví dụ nghiệp vụ phù hợp:

- Thử lại một thao tác sau 5 giây.
- Xóa một bản ghi tạm sau 30 phút.
- Gửi thông báo sau 10 phút kể từ khi người dùng bắt đầu quy trình.
- Thực hiện cleanup sau một khoảng idle.

Trong các trường hợp này, điều quan trọng là khoảng thời gian từ một sự kiện, không phải giờ trên đồng hồ lịch.

## 3. Đo thời gian trôi qua bằng đồng hồ monotonic

Khi cần đo thời lượng hoặc deadline tương đối, Java cung cấp `System.nanoTime()`. Đây là đồng hồ đơn điệu phù hợp để đo **khoảng thời gian đã trôi qua**; giá trị của nó không phải ngày giờ lịch và không dùng để hiển thị cho người dùng.

Ví dụ:

```java
long startedAt = System.nanoTime();

performOperation();

long elapsedNanos = System.nanoTime() - startedAt;
long elapsedMillis = TimeUnit.NANOSECONDS.toMillis(elapsedNanos);

System.out.println("Thời gian xử lý: " + elapsedMillis + " ms");
```

Nên tính hiệu giữa hai lần đọc `nanoTime()`, không diễn giải giá trị tuyệt đối thành ngày giờ. Cách này tránh phụ thuộc vào đồng hồ lịch có thể được điều chỉnh bởi hệ điều hành hoặc đồng bộ thời gian.

Nếu một quy trình có deadline tổng thể, hãy tạo một mốc monotonic rồi tính thời gian còn lại ở mỗi bước:

```java
long deadline = System.nanoTime()
        + TimeUnit.SECONDS.toNanos(5);

// Trước mỗi lần chờ:
long remaining = deadline - System.nanoTime();

if (remaining <= 0L) {
    throw new TimeoutException("Đã hết ngân sách thời gian");
}

future.get(remaining, TimeUnit.NANOSECONDS);
```

Đây là deadline theo **thời lượng**, không phải lịch như “đến 17:00 ngày hôm nay”. Không dùng `System.currentTimeMillis()` để thay thế `nanoTime()` khi đo thời gian trôi qua.

## 4. Ngày giờ nghiệp vụ: cần biết thời điểm và múi giờ

Một yêu cầu như “chạy lúc 09:00 ngày 12 tháng 6 tại Việt Nam” không thể chỉ biểu diễn bằng `LocalTime` hoặc `LocalDateTime` nếu chưa xác định múi giờ.

Các kiểu thời gian trong `java.time` (Java 8+) có vai trò khác nhau:

| Kiểu | Ý nghĩa | Dùng khi |
| --- | --- | --- |
| `LocalDate` | Ngày lịch, không có giờ/múi giờ | Ngày sinh, ngày làm việc, ngày đến hạn |
| `LocalTime` | Giờ trong ngày, không có ngày/múi giờ | Giờ mở cửa, giờ gửi báo cáo |
| `LocalDateTime` | Ngày và giờ địa phương, chưa có múi giờ | Thời gian nhập từ biểu mẫu nghiệp vụ |
| `ZoneId` | Múi giờ có quy tắc lịch sử và DST | Khu vực áp dụng lịch |
| `ZonedDateTime` | Ngày giờ địa phương cùng múi giờ/offset | Một thời điểm lịch cụ thể tại khu vực |
| `Instant` | Một điểm trên timeline UTC | Lưu trữ, so sánh và lập lịch thời điểm tuyệt đối |
| `Duration` | Khoảng thời gian theo giây/nano giây | Đo khoảng cách giữa hai thời điểm |

Ví dụ:

```java
import java.time.*;

LocalDate businessDate = LocalDate.of(2026, 6, 12);
LocalTime businessTime = LocalTime.of(9, 0);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime appointment =
        ZonedDateTime.of(businessDate, businessTime, zone);

Instant targetInstant = appointment.toInstant();
```

`targetInstant` xác định thời điểm tuyệt đối trên timeline. `ZonedDateTime` giữ ngữ nghĩa ngày giờ tại khu vực nghiệp vụ. Khi lưu lịch, thường cần giữ cả thông tin thời điểm và múi giờ/ý định lịch tùy yêu cầu hiển thị, chỉnh sửa và tái lập lịch.

Không dùng `LocalDateTime` một mình để so sánh thời điểm giữa các khu vực: 09:00 tại hai múi giờ khác nhau là hai thời điểm khác nhau.

## 5. Chuyển thời điểm lịch thành delay cho ScheduledExecutorService

`ScheduledExecutorService.schedule` nhận delay tương đối, trong khi lịch nghiệp vụ thường xác định một `Instant`. Có thể tính khoảng cách từ hiện tại đến thời điểm đích rồi truyền số nano giây cho scheduler.

Ví dụ Java 8+:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

static ScheduledFuture<?> scheduleAt(
        ScheduledExecutorService scheduler,
        Instant target,
        Clock clock,
        Runnable task
) {
    Duration remaining = Duration.between(clock.instant(), target);

    long delayNanos;
    try {
        delayNanos = Math.max(0L, remaining.toNanos());
    } catch (ArithmeticException ex) {
        throw new IllegalArgumentException(
                "Thời điểm đích quá xa để biểu diễn bằng nano giây",
                ex
        );
    }

    return scheduler.schedule(task, delayNanos, TimeUnit.NANOSECONDS);
}
```

Cách sử dụng:

```java
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
ZonedDateTime target = ZonedDateTime.of(
        LocalDate.of(2026, 6, 12),
        LocalTime.of(9, 0),
        zone
);

ScheduledFuture<?> future = scheduleAt(
        scheduler,
        target.toInstant(),
        Clock.systemUTC(),
        () -> sendBusinessReminder()
);
```

Trong ví dụ, `Clock`, `Instant`, `Duration` và lambda cần Java 8+. API `ScheduledExecutorService` và `schedule` có từ Java 5; có thể thay lambda bằng lớp ẩn danh `Runnable` nếu cần cú pháp cũ.

Hàm trên xử lý thời điểm đã qua bằng delay 0 để task chạy ngay khi có thể. Nó cũng kiểm tra trường hợp khoảng thời gian quá lớn không thể chuyển sang nano giây bằng `Duration.toNanos()`.

**Giới hạn quan trọng:** hàm tính delay tại thời điểm đăng ký. Sau khi đã gọi `schedule`, scheduler đếm độ trễ tương đối đã nhận; nó không tự đọc lại đồng hồ lịch để điều chỉnh task nếu giờ hệ thống thay đổi. Vì vậy đây là cách chuyển một thời điểm lịch thành một lần hẹn tương đối, không phải một calendar scheduler có khả năng tự hiệu chỉnh liên tục.

## 6. Vì sao thay đổi đồng hồ hệ thống có thể ảnh hưởng lịch nghiệp vụ?

Giả sử ứng dụng tính rằng còn 60 phút đến 09:00 rồi gọi `schedule(task, 60, MINUTES)`. Sau đó đồng hồ hệ thống được điều chỉnh:

- Nếu đồng hồ lịch nhảy **lùi**, thời điểm 09:00 theo đồng hồ mới có thể đến muộn hơn dự kiến; delay đã đăng ký không tự tăng theo.
- Nếu đồng hồ lịch nhảy **tiến**, thời điểm 09:00 mới có thể đến sớm hơn thời điểm scheduler dự kiến chạy; task có thể chạy muộn so với lịch mới.
- Nếu múi giờ hoặc quy tắc DST thay đổi, cách chuyển đổi từ giờ địa phương sang Instant trong tương lai có thể thay đổi.

Đối với tác vụ chỉ cần “sau 60 phút trôi qua”, đây không phải vấn đề: khoảng thời gian vẫn là 60 phút.

Đối với lịch nghiệp vụ, hãy xác định mức chính xác cần đạt:

- Lịch một lần, chấp nhận sai lệch nhỏ: tính delay rồi schedule có thể đủ.
- Lịch nhạy với thay đổi giờ hệ thống: cần cơ chế kiểm tra lại thời điểm đích và lập lịch lại khi cần.
- Lịch dài hạn, nhiều múi giờ, yêu cầu không mất khi restart: lưu lịch bền vững và dùng scheduler có khả năng phục hồi.

Không thể dùng một lần gọi `schedule` để bảo đảm một sự kiện luôn xảy ra đúng tuyệt đối tại giờ lịch trong mọi tình huống thay đổi đồng hồ hoặc hệ thống ngừng hoạt động.

## 7. Lịch theo ngày giờ địa phương và quy tắc DST

Một ngày theo lịch không luôn dài đúng 24 giờ ở mọi khu vực. Tại các vùng áp dụng daylight saving time (DST), đồng hồ địa phương có thể chuyển tiến hoặc lùi:

- Có ngày chỉ có 23 giờ địa phương.
- Có ngày có 25 giờ địa phương.
- Một số giờ địa phương có thể không tồn tại khi đồng hồ nhảy tiến.
- Một số giờ địa phương có thể xuất hiện hai lần khi đồng hồ lùi.

Vì vậy, yêu cầu “chạy lúc 09:00 mỗi ngày tại múi giờ X” phải được hiểu là **mỗi ngày lịch ở múi giờ X**, không phải cứ 24 giờ trôi qua kể từ lần chạy trước.

`ZoneId` mang theo quy tắc múi giờ để chuyển đổi ngày giờ địa phương thành thời điểm. Ví dụ:

```java
ZoneId zone = ZoneId.of("Europe/Paris");
LocalDate date = LocalDate.of(2026, 10, 25);
LocalTime time = LocalTime.of(2, 30);

ZonedDateTime resolved =
        ZonedDateTime.of(date, time, zone);

Instant target = resolved.toInstant();
```

Khi giờ địa phương nằm trong khoảng DST bị bỏ qua (gap), `ZonedDateTime.of` điều chỉnh thời gian tiến lên theo độ dài khoảng gap. Khi giờ địa phương xuất hiện hai lần (overlap), API mặc định chọn offset sớm hơn. Nếu nghiệp vụ yêu cầu cách xử lý khác, cần quy định rõ: bỏ lần chạy, chạy ở thời điểm hợp lệ gần nhất, chọn offset sớm hay offset muộn.

Có thể kiểm tra quy tắc bằng `ZoneRules.getValidOffsets(LocalDateTime)`:

- Danh sách rỗng: local date-time nằm trong DST gap.
- Một offset: thời điểm địa phương không mơ hồ.
- Hai offset: local date-time nằm trong DST overlap.

Đừng tự cộng/trừ offset cố định như `UTC+1` để tính lịch dài hạn. Dùng `ZoneId` theo tên khu vực để áp dụng quy tắc múi giờ.

## 8. “Mỗi 24 giờ” khác “mỗi ngày lúc 09:00”

Đây là một khác biệt nghiệp vụ quan trọng:

- **Mỗi 24 giờ:** chạy lại sau 24 giờ trôi qua kể từ mốc trước.
- **Mỗi ngày lúc 09:00:** chạy theo giờ địa phương 09:00 của từng ngày lịch.

Ở khu vực có DST, lịch 09:00 mỗi ngày có thể cách nhau 23 hoặc 25 giờ thực tế tại lần chuyển đổi DST. Ngược lại, một chu kỳ 24 giờ có thể khiến giờ địa phương lệch một giờ sau khi DST thay đổi.

Ví dụ về yêu cầu:

| Yêu cầu | Cách biểu diễn phù hợp |
| --- | --- |
| Retry sau 24 giờ kể từ lần thất bại | Duration 24 giờ |
| Đồng bộ dữ liệu sau mỗi 10 phút | Chu kỳ theo khoảng thời gian |
| Gửi báo cáo lúc 09:00 mỗi ngày tại Việt Nam | LocalTime + ZoneId, tính lần chạy kế tiếp |
| Đối soát lúc 00:30 ngày làm việc đầu tháng | Quy tắc lịch nghiệp vụ + lịch ngày làm việc |
| Hết hạn token sau 30 phút kể từ lúc cấp | Instant hết hạn hoặc duration 30 phút |
| Nhắc lịch họp lúc 14:00 theo múi giờ người tham dự | ZonedDateTime hoặc Instant cùng ZoneId hiển thị |

Khi thiết kế API, hãy đặt tên và kiểu dữ liệu thể hiện đúng ngữ nghĩa: `retryAfter`, `expiresAt`, `businessTimeZone`, `nextRunAt`. Tránh dùng một biến `delay` cho cả “sau 24 giờ” và “lúc 09:00 ngày mai”.

## 9. scheduleAtFixedRate và scheduleWithFixedDelay là lịch theo chu kỳ

`ScheduledExecutorService` còn có hai phương thức định kỳ:

- `scheduleAtFixedRate`: các lần chạy được lập kế hoạch theo chu kỳ cố định tính từ thời điểm bắt đầu dự kiến của lần đầu.
- `scheduleWithFixedDelay`: khoảng delay được tính từ lúc một lần chạy kết thúc đến lúc lần tiếp theo bắt đầu.

Ví dụ:

```java
scheduler.scheduleAtFixedRate(
        task,
        0,
        10,
        TimeUnit.MINUTES
);

scheduler.scheduleWithFixedDelay(
        anotherTask,
        0,
        10,
        TimeUnit.MINUTES
);
```

Cả hai đều là lịch theo **khoảng thời gian**, không phải lịch theo ngày giờ nghiệp vụ.

| Tiêu chí | Fixed rate | Fixed delay |
| --- | --- | --- |
| Mốc tính chu kỳ | Mốc bắt đầu dự kiến của lần trước | Thời điểm lần trước kết thúc |
| Nếu task chạy lâu | Lần tiếp theo có thể bắt đầu muộn sau khi lần trước kết thúc | Luôn chờ đủ delay sau khi lần trước kết thúc |
| Chồng lấn cùng một periodic task | Không chạy đồng thời hai lần của cùng periodic task | Không chồng lấn |
| Dùng phù hợp | Nhịp lấy mẫu hoặc đồng bộ theo chu kỳ | Cleanup hoặc polling cần nghỉ sau mỗi lần chạy |
| Giữ nguyên giờ địa phương qua DST | Không | Không |

Nếu một lần fixed-rate chạy lâu hơn chu kỳ, lần tiếp theo có thể bắt đầu muộn; các lần thực thi của cùng periodic task không chạy đồng thời. Nếu task ném exception, các lần chạy định kỳ tiếp theo của task đó bị ngăn thực thi và Future hoàn tất bất thường.

Không dùng `scheduleAtFixedRate(task, 0, 1, DAYS)` để thay thế “mỗi ngày lúc 09:00 tại múi giờ khách hàng”. Nó biểu diễn chu kỳ 24 giờ, không phải quy tắc giờ địa phương.

## 10. Tính lần chạy kế tiếp theo giờ địa phương

Với lịch kiểu “mỗi ngày lúc 09:00 theo múi giờ”, cách tiếp cận dễ hiểu là tính **lần xuất hiện tiếp theo trên lịch**, chuyển thành Instant rồi schedule one-shot. Sau khi task hoàn tất, tính lại lần tiếp theo thay vì cộng cố định 24 giờ.

Ví dụ Java 8+:

```java
import java.time.*;

static Instant nextDailyOccurrence(
        Clock clock,
        ZoneId zone,
        LocalTime businessTime
) {
    Instant nowInstant = clock.instant();
    ZonedDateTime now = nowInstant.atZone(zone);

    ZonedDateTime candidate = now.toLocalDate()
            .atTime(businessTime)
            .atZone(zone);

    if (!candidate.toInstant().isAfter(nowInstant)) {
        candidate = now.toLocalDate()
                .plusDays(1)
                .atTime(businessTime)
                .atZone(zone);
    }

    return candidate.toInstant();
}
```

Hàm này chọn lần xuất hiện gần nhất **sau thời điểm hiện tại**. Nó dùng quy tắc mặc định của `ZonedDateTime.atZone` cho DST gap/overlap. Nếu nghiệp vụ yêu cầu bỏ qua giờ không tồn tại hoặc chọn offset muộn trong overlap, hãy thay phần phân giải bằng chính sách rõ ràng dựa trên `ZoneRules`.

Sau đó có thể gọi `scheduleAt` ở phần trước với Instant được tính. Khi lần chạy hoàn tất, gọi lại `nextDailyOccurrence` để lập lịch cho ngày tiếp theo. Như vậy, mỗi lần chạy được neo vào giờ địa phương theo quy tắc múi giờ hiện hành.

Trong ứng dụng thực tế, cần bổ sung:

- Cơ chế ghi nhận lỗi và quyết định có tiếp tục lập lịch lần sau hay không.
- Trạng thái hủy và quản lý `ScheduledFuture` hiện tại.
- Xử lý việc ứng dụng shutdown hoặc restart.
- Chính sách nếu task trước chưa hoàn tất khi lịch kế tiếp đến hạn.
- Bảo đảm idempotency nếu task có thể được chạy lại sau lỗi hoặc phục hồi.

## 11. Clock giúp kiểm thử lịch nghiệp vụ

Mã lịch nghiệp vụ thường khó kiểm thử nếu gọi trực tiếp `Instant.now()` hoặc `ZonedDateTime.now()` ở nhiều nơi. Java 8+ cung cấp `java.time.Clock` để tách nguồn thời gian khỏi logic.

Ví dụ:

```java
Clock fixedClock = Clock.fixed(
        Instant.parse("2026-06-12T01:00:00Z"),
        ZoneOffset.UTC
);

Instant now = fixedClock.instant();
ZonedDateTime vietnamTime =
        now.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));

System.out.println(vietnamTime);
```

Với `Clock.fixed`, test có thể kiểm tra kết quả tính lịch tại một thời điểm cố định, không phụ thuộc giờ chạy test. Có thể dùng `Clock.offset` để mô phỏng đồng hồ dịch chuyển một khoảng thời gian.

Cần phân biệt:

- `Clock` giúp kiểm soát **thời gian lịch** trong logic tính thời điểm.
- `ScheduledExecutorService` vẫn chờ theo cơ chế delay thực của executor.
- Thay Clock trong test không tự làm thời gian chờ của scheduler trôi nhanh hơn hoặc chậm hơn.

Vì vậy, unit test nên tách hàm tính `Instant` kế tiếp khỏi phần thực thi scheduler. Nếu cần kiểm thử end-to-end thời gian ảo, phải có abstraction cho cả clock lẫn scheduler; không giả định `Clock.fixed` điều khiển được thread pool.

## 12. Lịch trong bộ nhớ và lịch bền vững qua restart

`ScheduledExecutorService` giữ các task đã lập lịch trong bộ nhớ của tiến trình. Nếu JVM dừng hoặc ứng dụng bị restart, các task đang chờ không tự được khôi phục.

Điều này có thể chấp nhận với tác vụ tạm thời, ví dụ debounce một thao tác giao diện hoặc cleanup cache có thể tính lại. Nhưng lịch nghiệp vụ như nhắc thanh toán, hạn nộp hồ sơ hoặc gửi báo cáo đã cam kết cần có khả năng phục hồi.

Một thiết kế bền vững thường lưu:

- ID công việc và trạng thái (pending, running, completed, cancelled).
- Thời điểm chạy tiếp theo dưới dạng Instant.
- Múi giờ nghiệp vụ nếu cần tái tạo lịch theo giờ địa phương.
- Quy tắc lặp hoặc quy tắc ngày làm việc nếu lịch có tính định kỳ.
- Số lần thử, thời điểm thử lại và thông tin lỗi.
- Khóa/lease hoặc cơ chế claim để nhiều instance không xử lý cùng một job ngoài ý muốn.

Khi ứng dụng khởi động, hệ thống đọc các job còn pending, tính thời điểm còn lại rồi đăng ký lại. Khi nhiều instance chạy song song, cần cơ chế phân phối/claim job ở tầng lưu trữ hoặc scheduler; một `ScheduledExecutorService` cục bộ không tự phối hợp giữa các JVM.

Đối với lịch cần độ tin cậy cao, cân nhắc một durable scheduler hoặc job queue được vận hành riêng. Không coi một task đã đăng ký trong bộ nhớ là cam kết sẽ chạy dù tiến trình bị dừng.

## 13. Lựa chọn cách lập lịch theo yêu cầu

| Yêu cầu nghiệp vụ | Thiết kế nên cân nhắc | Lý do |
| --- | --- | --- |
| Chạy sau một khoảng kể từ sự kiện | `schedule(task, delay, unit)` | Đúng ngữ nghĩa duration |
| Chạy sau 5 phút rồi kết thúc | One-shot `schedule` | Không cần periodic task |
| Lặp mỗi 10 phút kể từ mốc bắt đầu | `scheduleAtFixedRate` | Chu kỳ theo mốc dự kiến |
| Chờ 10 phút sau khi mỗi lần chạy xong | `scheduleWithFixedDelay` | Khoảng nghỉ tính từ khi kết thúc |
| Chạy 09:00 mỗi ngày theo múi giờ | Tính lần `ZonedDateTime` kế tiếp rồi schedule one-shot | Giữ giờ địa phương qua DST |
| Chạy ngày làm việc cuối tháng | Calendar/business-day rule + durable scheduler | Cần hiểu lịch nghỉ và lưu trạng thái |
| Chạy tại một Instant tuyệt đối | Tính delay từ `Clock.instant()` đến Instant đích | Instant biểu diễn mốc trên timeline |
| Lịch phải sống qua restart hoặc chạy trên nhiều node | Durable scheduler/job store | Có lưu trữ, phục hồi và phối hợp |

Hãy hỏi ba điều trước khi chọn API:

1. **Mốc nào quyết định thời điểm?** Sự kiện vừa xảy ra, thời lượng trôi qua hay giờ trên lịch?
2. **Múi giờ có ý nghĩa không?** Nếu có, múi giờ nào và DST gap/overlap được xử lý ra sao?
3. **Lịch có phải tồn tại qua restart không?** Nếu có, cần lưu trạng thái bền vững thay vì chỉ giữ task trong executor.

## 14. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng delay 24 giờ để diễn đạt 09:00 mỗi ngày | Giờ địa phương có thể lệch khi DST thay đổi | Tính lần chạy kế tiếp từ LocalDate, LocalTime và ZoneId |
| Dùng LocalDateTime mà không có ZoneId | Không xác định được Instant duy nhất | Gắn múi giờ nghiệp vụ trước khi chuyển thành Instant |
| Coi delay là thời điểm chạy chính xác | Worker bận hoặc JVM chịu tải làm task chạy muộn | Xem delay là thời điểm đủ điều kiện chạy |
| Nghĩ scheduler tự điều chỉnh khi đồng hồ hệ thống đổi | Delay đã đăng ký không tự tái tính theo wall clock | Kiểm tra lại và lập lịch lại hoặc dùng calendar scheduler |
| Dùng fixed rate cho ngày làm việc hoặc ngày đầu tháng | Không xử lý ngày lễ, tháng có độ dài khác nhau và DST | Tính lịch nghiệp vụ ở tầng calendar |
| Cộng 24 giờ để tìm ngày kế tiếp theo giờ địa phương | Có thể lệch giờ tại ngày chuyển DST | Tăng LocalDate một ngày rồi phân giải lại bằng ZoneId |
| Lưu offset cố định thay cho ZoneId | Không áp dụng đầy đủ quy tắc múi giờ tương lai | Lưu ZoneId theo khu vực |
| Bỏ qua giờ DST gap hoặc overlap | Có thể chạy sai, chạy hai lần hoặc không chạy theo ý muốn | Định nghĩa chính sách rõ và dùng ZoneRules |
| Chỉ giữ lịch trong ScheduledExecutorService cho job quan trọng | Lịch mất khi JVM restart | Lưu trạng thái bền vững và khôi phục |
| Nghĩ Clock.fixed làm scheduler chạy nhanh theo thời gian ảo | Scheduler vẫn chờ delay thực | Tách test tính lịch và test cơ chế thực thi |

## 15. Bài tập thực hành

**Bài tập 1 — Duration hay wall-clock?** Phân loại các yêu cầu: retry sau 10 phút, gửi báo cáo lúc 09:00 mỗi ngày, token hết hạn sau 30 phút, đối soát ngày làm việc cuối tháng. Giải thích mốc thời gian nào quyết định từng yêu cầu.

**Bài tập 2 — Đo thời lượng.** Dùng `System.nanoTime()` đo thời gian một phép tính. So sánh với cách dùng `System.currentTimeMillis()` và giải thích vì sao nanoTime phù hợp cho elapsed time.

**Bài tập 3 — Chuyển giờ lịch thành Instant.** Tạo `LocalDate`, `LocalTime`, `ZoneId` rồi chuyển thành `ZonedDateTime` và `Instant`. Thử hai múi giờ cho cùng local date-time và so sánh kết quả.

**Bài tập 4 — DST gap và overlap.** Dùng `ZoneRules.getValidOffsets` để kiểm tra một local date-time nằm trong gap, một thời điểm bình thường và một thời điểm overlap ở khu vực có DST. Đề xuất chính sách nghiệp vụ cho mỗi trường hợp.

**Bài tập 5 — Fixed rate và fixed delay.** Tạo hai periodic task có thời gian xử lý dài hơn chu kỳ. Quan sát sự khác nhau về thời điểm bắt đầu giữa `scheduleAtFixedRate` và `scheduleWithFixedDelay`. Giải thích vì sao cả hai không thay thế lịch 09:00 hằng ngày.

**Bài tập 6 — Kiểm thử Clock.** Viết hàm tính lần chạy tiếp theo nhận `Clock`, `ZoneId` và `LocalTime`. Dùng `Clock.fixed` để kiểm tra trước giờ, đúng giờ và sau giờ chạy mà không phụ thuộc đồng hồ máy.

**Bài tập 7 — Phục hồi lịch.** Thiết kế bản ghi job lưu `Instant`, `ZoneId`, trạng thái và số lần thử. Mô tả cách nạp job pending sau restart và ngăn hai instance xử lý trùng.

## 16. Ghi nhớ

- **Duration** trả lời câu hỏi “sau bao lâu”; **wall-clock/calendar time** trả lời câu hỏi “vào ngày giờ nào tại múi giờ nào”.
- `ScheduledExecutorService.schedule` nhận delay tương đối; delay là lúc task đủ điều kiện chạy, không bảo đảm thời điểm bắt đầu chính xác.
- Dùng `System.nanoTime()` để đo elapsed time/deadline tương đối; dùng `Instant`, `ZonedDateTime` và `ZoneId` để biểu diễn lịch nghiệp vụ.
- `scheduleAtFixedRate` và `scheduleWithFixedDelay` là chu kỳ theo khoảng thời gian; chúng không giữ một giờ địa phương cố định qua DST.
- Khi lập lịch theo ngày giờ địa phương, phải xác định chính sách cho DST gap/overlap và tính lần chạy tiếp theo từ quy tắc lịch.
- Chuyển một Instant thành delay chỉ tính đúng tại thời điểm đăng ký; thay đổi đồng hồ sau đó không tự điều chỉnh task đã schedule.
- `ScheduledExecutorService` lưu lịch trong bộ nhớ; công việc quan trọng cần trạng thái bền vững, phục hồi sau restart và phối hợp giữa nhiều instance.
- Dùng `Clock` để kiểm thử logic tính thời điểm lịch; nó không tự điều khiển thời gian chờ thực của scheduler.


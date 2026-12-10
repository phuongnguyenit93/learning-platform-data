# Chọn thời gian giả lập và Clock cho hành vi theo thời gian

Nhiều quy tắc nghiệp vụ phụ thuộc vào thời điểm: mã giảm giá hết hạn, phiên đăng nhập hết hiệu lực, đơn hàng chỉ được hủy trong một khoảng thời gian, lịch chạy tác vụ, thời gian chờ retry hoặc dữ liệu cache có thời hạn. Nếu code đọc trực tiếp đồng hồ hệ thống ở nhiều nơi, test sẽ khó tái hiện và dễ chập chờn. Một test có thể pass buổi sáng nhưng fail sau nửa đêm, khi chạy ở múi giờ khác hoặc khi máy CI bị điều chỉnh đồng hồ.

Trong Java, có thể kiểm soát thời điểm hiện tại bằng cách đưa **java.time.Clock** vào thành phần cần kiểm tra. Test dùng clock cố định để kiểm tra một thời điểm xác định hoặc clock có thể điều chỉnh để mô phỏng thời gian tiến lên. Với hành vi bất đồng bộ, cần kiểm soát thêm scheduler hoặc bộ hẹn giờ; chỉ thay Clock không tự làm cho một tác vụ đang chờ được chạy.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học này hướng dẫn lựa chọn mô hình thời gian, đưa Clock vào thiết kế, kiểm tra giá trị biên theo thời gian, xử lý múi giờ và DST, phân biệt thời gian lịch với thời gian trôi qua, và kiểm thử retry/timer mà không phụ thuộc vào sleep thực. Mục tiêu là biến quy tắc thời gian thành test case có thời điểm đầu vào, hành động, expected result và khả năng tái hiện rõ ràng.

## 1. Vì sao cần giả lập thời gian?

Một test phụ thuộc trực tiếp vào thời gian hệ thống có thể gặp các vấn đề:

- **Không xác định:** kết quả thay đổi theo ngày, giờ hoặc múi giờ của máy chạy.
- **Khó kiểm tra biên:** khó chạy đúng tại thời điểm hết hạn hoặc ngay trước/sau deadline.
- **Chậm:** test phải chờ nhiều giây, phút hoặc giờ để quan sát tác vụ.
- **Chập chờn:** test phụ thuộc tải CPU, lịch thread, GC hoặc độ trễ của hệ thống.
- **Khó tái hiện:** lỗi chỉ xuất hiện vào một ngày đặc biệt, ngày chuyển DST hoặc khi đồng hồ hệ thống bị điều chỉnh.
- **Khó cô lập:** test có thể vô tình gửi email, thu phí, xóa dữ liệu hoặc kích hoạt job thật khi thời gian chạy tới mốc.

Ví dụ, mã ưu đãi có trường expiresAt. Nếu logic gọi Instant.now() trực tiếp, test phải dựa vào đồng hồ thật và khó xác minh chính xác điều kiện tại expiresAt. Nếu logic nhận Clock từ bên ngoài, test có thể cố định thời điểm ngay trước, đúng tại và ngay sau mốc hết hạn.

Giả lập thời gian không có nghĩa là giả lập mọi cơ chế thời gian bằng một công cụ duy nhất. Cần xác định code đang dùng thời gian lịch, thời gian trôi qua, bộ hẹn giờ hay scheduler. Mỗi loại cần một điểm điều khiển phù hợp.

## 2. Phân biệt các khái niệm thời gian trong Java

Java Time API cung cấp nhiều kiểu dữ liệu có ý nghĩa khác nhau. Chọn sai kiểu có thể tạo ra test sai ngay cả khi Clock đã được kiểm soát.

| Kiểu | Ý nghĩa | Dùng khi |
|---|---|---|
| Instant | Một thời điểm tuyệt đối trên timeline UTC | Timestamp tạo/cập nhật, thời điểm hết hạn |
| LocalDate | Ngày lịch không kèm giờ và múi giờ | Ngày sinh, ngày làm việc, ngày hiệu lực |
| LocalTime | Giờ trong ngày không kèm ngày và múi giờ | Giờ mở cửa, giờ bắt đầu ca |
| LocalDateTime | Ngày giờ địa phương chưa gắn múi giờ | Dữ liệu lịch địa phương trước khi áp dụng ZoneId |
| ZonedDateTime | Ngày giờ cùng múi giờ và quy tắc vùng | Lịch theo khu vực, DST |
| OffsetDateTime | Ngày giờ cùng UTC offset cụ thể | Trao đổi timestamp có offset |
| Duration | Khoảng thời gian theo giây/nanosecond | Timeout, TTL, thời gian chờ |
| Period | Khoảng thời gian theo năm/tháng/ngày lịch | Hạn theo tháng, tuổi, kỳ thanh toán |
| ZoneId | Múi giờ theo vùng hoặc offset | Diễn giải ngày giờ địa phương |
| Clock | Nguồn cung cấp thời điểm hiện tại và zone | Tiêm thời gian vào code và test |

### Instant và LocalDateTime không thể thay thế nhau

Instant biểu diễn một thời điểm duy nhất. LocalDateTime chỉ là ngày giờ trên mặt đồng hồ địa phương, chưa xác định được thời điểm tuyệt đối nếu chưa có múi giờ hoặc offset.

Ví dụ 09:00 ngày 15 tháng 6 ở Thành phố Hồ Chí Minh và 09:00 cùng ngày ở London là hai thời điểm khác nhau. Nếu lưu lịch hẹn dưới dạng LocalDateTime mà không lưu ZoneId, hệ thống có thể không biết người dùng muốn nói đến múi giờ nào.

### Duration và Period

Duration biểu diễn khoảng thời gian theo thời lượng đã trôi qua. Period biểu diễn khoảng theo lịch như một tháng hoặc một ngày lịch. Một ngày lịch tại vùng có chuyển DST không nhất thiết dài đúng 24 giờ.

Ví dụ:

~~~java
Duration elapsed = Duration.ofHours(24);
Period calendarMonth = Period.ofMonths(1);
~~~

Không dùng Duration.ofDays(30) để thay cho “một tháng lịch” nếu quy tắc nghiệp vụ thực sự nói tới tháng. Cũng không dùng Period.ofDays(1) để đo timeout một ngày thực.

## 3. Clock là điểm trừu tượng hóa thời điểm hiện tại

java.time.Clock là một lớp trừu tượng cung cấp:

- instant(): thời điểm hiện tại.
- getZone(): múi giờ của clock.
- withZone(zone): clock biểu diễn cùng nguồn thời gian với múi giờ khác.

Các phương thức now() của Java Time API có overload nhận Clock, ví dụ Instant.now(clock), LocalDate.now(clock) và ZonedDateTime.now(clock). Nhờ đó, code có thể lấy thời gian từ một nguồn được truyền vào thay vì đọc đồng hồ hệ thống trực tiếp.

### Ví dụ thiết kế phụ thuộc Clock

~~~java
import java.time.Clock;
import java.time.Instant;

public final class CouponPolicy {
    private final Clock clock;

    public CouponPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
~~~

Quy tắc trong ví dụ xác định coupon hết hạn khi thời điểm hiện tại bằng hoặc sau expiresAt. Cách so sánh này làm rõ biên thời gian. Nếu hợp đồng quy định coupon còn hiệu lực tại đúng thời điểm expiresAt, điều kiện phải được định nghĩa khác và test phải phản ánh đúng chính sách.

### Tiêm Clock qua constructor

Constructor injection thường dễ hiểu và dễ kiểm tra:

~~~java
public final class SessionService {
    private final Clock clock;
    private final SessionRepository repository;

    public SessionService(Clock clock, SessionRepository repository) {
        this.clock = clock;
        this.repository = repository;
    }
}
~~~

Composition root của ứng dụng tạo Clock dùng thật rồi truyền vào các thành phần cần thời gian. Trong test, tạo Clock cố định hoặc có thể điều chỉnh. Cách này tránh việc mỗi lớp tự tạo một Clock khác nhau và làm test khó kiểm soát.

### Không tạo Clock hệ thống bên trong từng phương thức

Nếu code gọi Clock.systemUTC() hoặc Instant.now() bên trong logic nghiệp vụ, test vẫn phụ thuộc thời gian thật. Hãy tạo Clock ở tầng cấu hình và truyền vào. Với một ứng dụng nhỏ, có thể có một Clock singleton dùng chung.

Không cần đưa Clock vào mọi lớp. Chỉ các thành phần có hành vi phụ thuộc thời điểm mới cần nhận nó. Truyền Clock qua nhiều lớp không sử dụng thời gian sẽ làm API thiết kế phức tạp không cần thiết.

## 4. Clock hệ thống cho môi trường chạy thật

Clock.systemUTC() tạo clock theo đồng hồ hệ thống với UTC. Clock.system(zone) tạo clock theo đồng hồ hệ thống với ZoneId được chỉ định. Cả hai đều đọc thời gian thực.

~~~java
Clock utcClock = Clock.systemUTC();
Clock businessClock = Clock.system(ZoneId.of("Asia/Ho_Chi_Minh"));
~~~

Nên ưu tiên UTC cho timestamp tuyệt đối. Dùng ZoneId theo vùng nghiệp vụ khi cần chuyển thời điểm thành ngày hoặc giờ địa phương. Không nên phụ thuộc ngầm vào múi giờ mặc định của máy chạy bằng Clock.systemDefaultZone() nếu quy tắc nghiệp vụ cần một vùng cụ thể.

### Múi giờ của Clock không thay đổi Instant

Hai clock có cùng nguồn Instant nhưng zone khác nhau sẽ trả cùng một instant, còn các phép chuyển sang LocalDate hoặc ZonedDateTime có thể cho kết quả khác nhau.

~~~java
Instant moment = Instant.parse("2026-12-10T16:00:00Z");
Clock utc = Clock.fixed(moment, ZoneOffset.UTC);
Clock hcm = utc.withZone(ZoneId.of("Asia/Ho_Chi_Minh"));

Instant sameMoment = hcm.instant();
LocalDate hcmDate = LocalDate.now(hcm);
~~~

sameMoment vẫn là cùng thời điểm tuyệt đối. hcmDate được tính theo ngày tại múi giờ Thành phố Hồ Chí Minh.

## 5. Clock.fixed: cố định thời gian trong test

Clock.fixed(instant, zone) trả về clock luôn cung cấp cùng một Instant. Đây là lựa chọn đơn giản nhất cho test không cần thời gian tiến lên.

~~~java
Instant now = Instant.parse("2026-06-15T03:00:00Z");
Clock fixedClock = Clock.fixed(now, ZoneOffset.UTC);

CouponPolicy policy = new CouponPolicy(fixedClock);
~~~

### Khi nào dùng Clock.fixed?

- Kiểm tra mã giảm giá còn hạn/hết hạn.
- Kiểm tra timestamp được ghi vào entity.
- Kiểm tra ngày hiện tại theo múi giờ nghiệp vụ.
- Kiểm tra điều kiện ngày bắt đầu và ngày kết thúc.
- Kiểm tra logic chọn kỳ thanh toán.
- Kiểm tra tên tệp hoặc partition theo ngày.
- Kiểm tra phản hồi API có timestamp đúng.

### Ưu điểm

- Kết quả có thể tái hiện.
- Không cần chờ thời gian thật.
- Test biên có thể dùng chính xác một instant.
- Dễ đọc và ít mã setup.

### Giới hạn

Clock.fixed không tự tiến lên. Nếu code cần đo khoảng thời gian giữa hai lần đọc clock, hai lần đọc sẽ trả cùng instant. Vì vậy, test cho retry, timeout hoặc TTL có thể cần clock điều chỉnh được hoặc một abstraction riêng cho scheduler/ticker.

## 6. Clock.offset: mô phỏng thời gian lệch so với clock nền

Clock.offset(baseClock, duration) tạo clock có thời điểm bằng clock nền cộng một Duration. Nó hữu ích khi muốn mô phỏng thời gian ở tương lai hoặc quá khứ mà không thay đổi nguồn clock gốc.

~~~java
Clock base = Clock.fixed(
    Instant.parse("2026-06-15T03:00:00Z"),
    ZoneOffset.UTC
);

Clock oneHourLater = Clock.offset(base, Duration.ofHours(1));
Clock oneDayEarlier = Clock.offset(base, Duration.ofDays(-1));
~~~

Vì clock nền ở ví dụ là fixed, các clock offset cũng cố định. Nếu baseClock là clock hệ thống, offset clock vẫn trôi theo đồng hồ nền nhưng luôn cộng thêm khoảng lệch đã định.

### Khi nào dùng offset?

- Kiểm tra logic ở tương lai hoặc quá khứ với một khoảng lệch đơn giản.
- Tạo test dữ liệu có timestamp lệch so với hiện tại.
- Mô phỏng clock của một hệ thống phụ thuộc có độ lệch đã biết.

Không dùng offset để mô phỏng đồng hồ trôi nhanh/chậm theo tỷ lệ hoặc nhảy qua nhiều mốc có kiểm soát. Với các trường hợp đó, dùng clock có thể điều chỉnh hoặc mô hình thời gian chuyên biệt.

## 7. Clock.tick: làm tròn thời gian theo nhịp

Clock.tick(baseClock, tickDuration) tạo clock chỉ quan sát thời gian theo các nhịp. Giá trị trả về được làm tròn xuống theo tick. Ví dụ tick một giây thì các instant trong cùng giây có thể được quan sát như cùng một mốc giây.

Tick clock hữu ích khi ứng dụng chủ động gom thời gian theo độ phân giải nhất định. Nó không phải công cụ chính để điều khiển thời gian trong test:

- Không cho phép test tự đặt thời gian tới một instant tùy ý.
- Có thể gây nhầm lẫn tại biên do làm tròn.
- Một số implementation có thể cache giá trị tick.

Nếu cần test chính xác ngay trước, tại và sau một mốc, hãy dùng Clock.fixed hoặc clock điều chỉnh được. Chỉ dùng Clock.tick khi chính hành vi làm tròn theo nhịp là điều cần kiểm tra.

## 8. Xây dựng clock có thể điều chỉnh trong test

Một clock có thể điều chỉnh (*mutable/adjustable clock*) cho phép test đặt thời điểm và tiến thời gian mà không chờ đồng hồ thật. Java không cung cấp một MutableClock tiêu chuẩn trong java.time, nhưng có thể tạo lớp test riêng kế thừa Clock.

Ví dụ:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class AdjustableClock extends Clock {
    private final AtomicReference<Instant> current;
    private final ZoneId zone;

    public AdjustableClock(Instant initialInstant, ZoneId zone) {
        this(new AtomicReference<>(Objects.requireNonNull(initialInstant)),
             Objects.requireNonNull(zone));
    }

    private AdjustableClock(
            AtomicReference<Instant> current,
            ZoneId zone) {
        this.current = current;
        this.zone = zone;
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new AdjustableClock(current, Objects.requireNonNull(newZone));
    }

    @Override
    public Instant instant() {
        return current.get();
    }

    public void set(Instant instant) {
        current.set(Objects.requireNonNull(instant));
    }

    public void advance(Duration duration) {
        Objects.requireNonNull(duration);
        current.updateAndGet(value -> value.plus(duration));
    }
}
~~~

AtomicReference giúp việc đọc và cập nhật instant an toàn khi test có nhiều thread cùng truy cập. withZone trả về clock có zone khác nhưng chia sẻ cùng nguồn instant, phù hợp với ý nghĩa một clock được nhìn qua múi giờ khác.

### Cách sử dụng

~~~java
Instant start = Instant.parse("2026-06-15T03:00:00Z");
AdjustableClock clock =
    new AdjustableClock(start, ZoneOffset.UTC);

assertEquals(start, clock.instant());

clock.advance(Duration.ofMinutes(5));
assertEquals(start.plus(Duration.ofMinutes(5)), clock.instant());

clock.set(Instant.parse("2026-06-16T00:00:00Z"));
~~~

Clock điều chỉnh được phù hợp cho test cần đi qua nhiều mốc thời gian. Chỉ nên dùng nó trong test support; không dùng để thay đồng hồ production. Nếu cho phép set lùi thời gian, hãy kiểm tra xem hành vi lùi đó có thực sự cần thiết và có thể làm lộ lỗi của code không.

### Quy ước dùng chung

- Tạo một clock riêng cho mỗi test để tránh rò trạng thái.
- Đặt instant khởi tạo tường minh.
- Ghi zone tường minh.
- Chỉ advance khi test muốn mô phỏng thời gian trôi.
- Không dùng chung mutable clock giữa các test chạy song song.
- Không advance clock trong một thread trong khi assertion ở thread khác chưa đồng bộ.

## 9. Kiểm tra thời điểm hết hạn và giá trị biên

Với một mốc hết hạn expiresAt, các trường hợp cơ bản là:

1. Ngay trước expiresAt.
2. Đúng tại expiresAt.
3. Ngay sau expiresAt.

Ví dụ quy tắc “hết hạn tại hoặc sau mốc”:

~~~java
boolean expired(Instant now, Instant expiresAt) {
    return !now.isBefore(expiresAt);
}
~~~

Test phải xác minh điều kiện biên chính xác. Đừng chỉ kiểm tra một thời điểm cách mốc nhiều giờ vì test đó không phân biệt được phép so sánh > với >=.

| Test | now | Kỳ vọng với quy tắc hết hạn tại hoặc sau mốc |
|---|---|---|
| EXP-01 | expiresAt trừ 1 nanosecond | Còn hiệu lực |
| EXP-02 | Bằng expiresAt | Hết hạn |
| EXP-03 | expiresAt cộng 1 nanosecond | Hết hạn |

### Ví dụ JUnit 5 với Clock.fixed

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class CouponPolicyTest {
    private static final Instant EXPIRY =
        Instant.parse("2026-06-15T03:00:00Z");

    @Test
    void remainsValidImmediatelyBeforeExpiry() {
        Clock clock = Clock.fixed(
            EXPIRY.minusNanos(1), ZoneOffset.UTC);

        assertFalse(new CouponPolicy(clock).isExpired(EXPIRY));
    }

    @Test
    void expiresAtTheExactBoundary() {
        Clock clock = Clock.fixed(EXPIRY, ZoneOffset.UTC);

        assertTrue(new CouponPolicy(clock).isExpired(EXPIRY));
    }

    @Test
    void isExpiredImmediatelyAfterBoundary() {
        Clock clock = Clock.fixed(
            EXPIRY.plusNanos(1), ZoneOffset.UTC);

        assertTrue(new CouponPolicy(clock).isExpired(EXPIRY));
    }
}
~~~

### Biên bắt đầu hiệu lực

Với validFrom, hãy xác định điều kiện có hiệu lực từ đúng thời điểm hay chỉ sau thời điểm đó. Nếu quy tắc là thời điểm hiện tại bằng hoặc sau validFrom và trước expiresAt, khoảng hiệu lực có thể được biểu diễn là:

~~~java
boolean isActive(Instant now, Instant validFrom, Instant expiresAt) {
    return !now.isBefore(validFrom) && now.isBefore(expiresAt);
}
~~~

Trong ví dụ, khoảng hiệu lực bao gồm validFrom nhưng không bao gồm expiresAt. Test cần có bốn điểm: ngay trước validFrom, đúng validFrom, ngay trước expiresAt và đúng expiresAt.

### Không dùng sleep để đến biên

Không viết test kiểu chờ tới lúc hết hạn bằng Thread.sleep(). Thay vào đó, tạo clock tại mốc cần kiểm tra hoặc advance clock điều chỉnh được. Test nhanh hơn, chính xác hơn và không phụ thuộc lịch chạy của máy.

## 10. Thời gian lịch và múi giờ nghiệp vụ

Nhiều yêu cầu nói theo ngày hoặc giờ địa phương, không phải timestamp UTC. Ví dụ:

- Đơn hàng được hủy trước 17:00 theo giờ cửa hàng.
- Báo cáo tổng hợp theo ngày tại múi giờ của chi nhánh.
- Phiên làm việc bắt đầu vào 08:30 theo lịch địa phương.
- Hóa đơn đến hạn vào ngày cuối tháng.

Với các quy tắc này, phải xác định ZoneId. Dùng UTC cho tất cả phép tính có thể làm ngày nghiệp vụ lệch một ngày ở một số múi giờ.

### Tạo Clock theo múi giờ nghiệp vụ

~~~java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
Clock businessClock = Clock.fixed(
    Instant.parse("2026-06-15T17:30:00Z"),
    businessZone
);

LocalDate businessDate = LocalDate.now(businessClock);
ZonedDateTime businessTime = ZonedDateTime.now(businessClock);
~~~

Khi test ngày, hãy dùng Clock có zone rõ ràng và assertion trên LocalDate hoặc ZonedDateTime theo yêu cầu. Đừng dựa vào timezone mặc định của máy developer hoặc CI.

### ZoneId vùng và ZoneOffset cố định

ZoneOffset.UTC hoặc +07:00 biểu diễn offset cố định. ZoneId như Europe/Paris hoặc America/New_York bao gồm quy tắc vùng, có thể thay đổi theo lịch sử và DST.

Nếu nghiệp vụ nói “giờ địa phương tại chi nhánh Paris”, dùng ZoneId vùng. Nếu hợp đồng chỉ nói timestamp có offset cố định, OffsetDateTime có thể phù hợp. Không thay một ZoneId vùng bằng offset cố định nếu cần tuân theo DST.

## 11. Kiểm thử chuyển đổi giờ mùa hè (DST)

Ở các vùng có Daylight Saving Time, đồng hồ địa phương có thể:

- **Nhảy qua một khoảng giờ:** một số LocalDateTime không tồn tại vào lúc chuyển sang giờ mùa hè.
- **Lặp lại một khoảng giờ:** một số LocalDateTime xuất hiện hai lần khi quay lại giờ chuẩn.

ZoneRules có thể trả về số offset hợp lệ cho một LocalDateTime:

- 0 offset: thời điểm địa phương nằm trong khoảng bị bỏ qua (gap).
- 1 offset: thời điểm địa phương bình thường.
- 2 offset: thời điểm địa phương bị lặp (overlap).

### Vì sao test cần quan tâm?

Một lịch chạy lúc 02:30 có thể không tồn tại trong ngày chuyển DST ở một vùng. Một lịch lúc 01:30 có thể xảy ra hai lần trong ngày quay lại giờ chuẩn. Nếu hệ thống không có chính sách rõ, job có thể bị bỏ qua hoặc chạy hai lần.

### Xác định chính sách trước khi viết test

Với thời điểm nằm trong gap:

- Dời tới thời điểm hợp lệ tiếp theo?
- Bỏ lần chạy đó?
- Báo lỗi cấu hình?

Với thời điểm nằm trong overlap:

- Chạy ở lần xuất hiện đầu tiên?
- Chạy ở lần xuất hiện thứ hai?
- Chạy cả hai lần?

Không có một lựa chọn phù hợp cho mọi sản phẩm. Quy tắc phải được xác định bởi yêu cầu lịch và hậu quả nghiệp vụ.

### Ví dụ kiểm tra ZoneRules

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;

ZoneId zone = ZoneId.of("Europe/Paris");
LocalDateTime gapTime = LocalDateTime.of(2026, 3, 29, 2, 30);
LocalDateTime overlapTime = LocalDateTime.of(2026, 10, 25, 2, 30);

List<ZoneOffset> gapOffsets =
    zone.getRules().getValidOffsets(gapTime);
List<ZoneOffset> overlapOffsets =
    zone.getRules().getValidOffsets(overlapTime);

assertTrue(gapOffsets.isEmpty());
assertEquals(2, overlapOffsets.size());
~~~

Ví dụ dùng quy tắc DST của Europe/Paris trong năm 2026: 02:30 ngày 29 tháng 3 nằm trong gap; 02:30 ngày 25 tháng 10 nằm trong overlap. Trong test của dự án, hãy xác nhận ngày chuyển DST theo ZoneId và dữ liệu tzdb của runtime được hỗ trợ. Dữ liệu múi giờ có thể được cập nhật theo thay đổi chính sách của từng quốc gia.

### Ngày cuối tháng và năm nhuận

Các trường hợp lịch khác cần được kiểm tra:

- Ngày 28, 29, 30 và 31.
- Tháng có 28/29 ngày và tháng có 30/31 ngày.
- Ngày cuối tháng khi cộng một tháng.
- Ngày 29 tháng 2 trong năm nhuận và ngày tương ứng trong năm thường.
- Chuyển năm tại 31 tháng 12 và 1 tháng 1.
- Tuần bắt đầu vào thứ Hai hay Chủ nhật theo quy tắc nghiệp vụ.

Nếu dùng LocalDate.plusMonths(1) từ ngày cuối tháng, Java áp dụng quy tắc điều chỉnh tới ngày hợp lệ cuối cùng của tháng đích. Hãy xác minh hành vi này có khớp quy tắc thanh toán hoặc lịch của sản phẩm không.

## 12. Đồng hồ tường và đồng hồ đơn điệu

Clock biểu diễn thời điểm lịch (*wall-clock time*). Nó phù hợp cho timestamp, ngày hết hạn và lịch nghiệp vụ. Nhưng đồng hồ hệ thống có thể được điều chỉnh bởi NTP, quản trị viên, VM hoặc môi trường chạy. Vì vậy, chênh lệch giữa hai lần đọc Clock không phải lúc nào cũng là cách đáng tin cậy để đo thời gian thực thi.

Để đo thời lượng trôi qua hoặc timeout, Java cung cấp System.nanoTime(). Đây là nguồn thời gian đơn điệu (*monotonic time*), phù hợp để tính chênh lệch, không dùng để lấy ngày giờ lịch.

| Nhu cầu | Nguồn phù hợp |
|---|---|
| Ghi createdAt hoặc updatedAt | Clock/Instant |
| Kiểm tra token hết hạn tại một thời điểm | Clock/Instant |
| Tính ngày hiện tại theo múi giờ | Clock/LocalDate |
| Đo thời gian xử lý một request | System.nanoTime hoặc ticker đơn điệu |
| Timeout một thao tác | Monotonic ticker và cơ chế timeout |
| Chạy tác vụ sau 5 giây | Scheduler/timer |
| Chạy báo cáo lúc 08:00 mỗi ngày | Lịch theo ZoneId và scheduler |

### Tạo abstraction cho ticker

Nếu cần test logic đo thời lượng, có thể tiêm một ticker:

~~~java
@FunctionalInterface
public interface Ticker {
    long readNanos();
}
~~~

Trong production, dùng System::nanoTime. Trong test, dùng một bộ đếm có thể điều chỉnh. Điều này cho phép kiểm tra deadline mà không dùng Clock để mô phỏng monotonic time.

~~~java
AtomicLong nanos = new AtomicLong();
Ticker testTicker = nanos::get;

long startedAt = testTicker.readNanos();
nanos.addAndGet(Duration.ofMillis(250).toNanos());
long elapsed = testTicker.readNanos() - startedAt;

assertEquals(Duration.ofMillis(250).toNanos(), elapsed);
~~~

Khi dùng nanoTime, tính chênh lệch bằng phép trừ hai lần đọc. Không chuyển giá trị nanoTime tuyệt đối thành timestamp hoặc hiển thị như ngày giờ.

## 13. Clock không phải scheduler

Đây là điểm quan trọng khi kiểm thử bất đồng bộ: Clock trả lời “bây giờ là lúc nào?”, còn scheduler trả lời “khi nào tác vụ được chạy?”.

Nếu test advance Clock thêm một giờ, ScheduledExecutorService đang chờ một giờ thật không tự thức dậy. Tương tự, cố định Clock không ngăn một timer thực tiếp tục đếm theo thời gian của hệ thống.

Với hành vi bất đồng bộ, có thể cần kiểm soát riêng:

- Clock cho logic ngày giờ.
- Ticker cho thời gian trôi qua.
- Scheduler cho việc xếp và chạy tác vụ.
- Executor/thread pool cho cách thực thi.
- Cơ chế đồng bộ để quan sát kết quả.

### Tách logic quyết định khỏi cơ chế chờ

Một thiết kế dễ test thường có:

1. Hàm hoặc service quyết định thời điểm cần chạy tiếp.
2. Scheduler chịu trách nhiệm gọi lại sau khoảng chờ.
3. Clock/ticker cung cấp thời điểm hoặc thời lượng cho logic.

Không nên trộn việc đọc thời gian, tính backoff, sleep và gọi dịch vụ ngoài vào một phương thức khó kiểm soát nếu có thể tách chúng thành các trách nhiệm rõ ràng.

### Abstraction scheduler

Một interface nhỏ có thể làm ranh giới cho bộ hẹn giờ:

~~~java
import java.time.Duration;

public interface TaskScheduler {
    Cancellable schedule(Duration delay, Runnable task);

    interface Cancellable {
        boolean cancel();
    }
}
~~~

Production adapter có thể dùng ScheduledExecutorService. Test dùng scheduler giả lập, lưu các tác vụ đang chờ và chỉ chạy chúng khi test yêu cầu. Cần xác định rõ scheduler giả lập có chạy tác vụ đồng bộ, xử lý tác vụ lồng nhau và xử lý cancellation thế nào.

## 14. Kiểm thử bất đồng bộ mà không phụ thuộc Thread.sleep

Thread.sleep làm test chờ theo đồng hồ thật và không bảo đảm tác vụ đã hoàn tất khi hết thời gian ngủ. Nếu máy chạy chậm, test có thể fail; nếu máy chạy nhanh, test vẫn lãng phí thời gian.

Thay vào đó:

- Dùng future hoặc completion stage để chờ kết quả với timeout có giới hạn.
- Dùng latch, barrier hoặc queue để đồng bộ khi phù hợp.
- Dùng scheduler giả lập để kích hoạt tác vụ theo ý test.
- Dùng virtual time nếu framework reactive hỗ trợ.
- Kiểm tra điều kiện hoàn tất thay vì đoán bằng một khoảng sleep.

### Ví dụ với CompletableFuture

~~~java
CompletableFuture<Result> future = service.startAsync();

Result result = future.get(2, TimeUnit.SECONDS);
assertEquals(expected, result);
~~~

Timeout ở đây giới hạn thời gian chờ của test. Nó không tự làm cho logic thời gian bên trong service trở nên ảo hóa, và cũng không bảo đảm tác vụ đã bị hủy khi get ném TimeoutException. Nếu cần hủy, test phải xác minh cancellation được truyền tới tác vụ và tài nguyên được dọn dẹp.

### Virtual time trong framework bất đồng bộ

Một số framework cung cấp virtual scheduler hoặc virtual time để test timer, delay, retry và timeout mà không chờ thực. Ví dụ hệ sinh thái Reactor có công cụ StepVerifier với virtual time; các framework khác có cơ chế tương tự.

Virtual time chỉ điều khiển các scheduler được tích hợp với cơ chế đó. Nếu code gọi Thread.sleep(), System.currentTimeMillis() hoặc một scheduler thật ngoài phạm vi, thời gian ảo không kiểm soát được những lời gọi đó.

## 15. Kiểm thử retry và exponential backoff

Retry thường có quy tắc thời gian:

- Thử lại sau khoảng delay.
- Tăng delay theo số lần thất bại.
- Có giới hạn số lần thử.
- Có jitter để tránh nhiều client retry cùng lúc.
- Dừng retry sau deadline hoặc khi lỗi không thể khôi phục.

Ví dụ backoff không jitter:

~~~text
attempt 1: delay 100 ms
attempt 2: delay 200 ms
attempt 3: delay 400 ms
attempt 4: stop
~~~

Các con số là ví dụ, không phải mặc định cho mọi dịch vụ.

### Tách tính toán delay khỏi việc chờ

Hàm tính delay có thể là hàm thuần:

~~~java
Duration retryDelay(int failedAttempt) {
    long millis = 100L * (1L << (failedAttempt - 1));
    return Duration.ofMillis(millis);
}
~~~

Trong code thực tế cần giới hạn số lần shift và mức delay tối đa để tránh overflow. Nếu có jitter, truyền nguồn random có thể kiểm soát hoặc tách phần tính jitter để test theo seed.

### Test retry bằng scheduler giả lập

Một test có thể:

1. Cấu hình dependency thất bại hai lần rồi thành công.
2. Gọi thao tác retry.
3. Xác minh lần đầu xảy ra ngay.
4. Xác minh scheduler nhận delay đúng.
5. Tiến virtual scheduler tới mốc kế tiếp.
6. Xác minh lần hai được thực hiện.
7. Tiến tới mốc tiếp theo và xác minh lần ba thành công.
8. Xác minh không còn tác vụ retry đang chờ.

Không cần chờ 100, 200 và 400 mili giây thật. Scheduler giả lập cho phép kiểm tra thứ tự, delay và số lần gọi ngay lập tức.

### Các trường hợp cần có

- Thành công ngay lần đầu, không schedule retry.
- Lỗi tạm thời, retry theo delay.
- Lỗi không thể retry, dừng ngay.
- Hết số lần thử, trả lỗi cuối.
- Deadline đã hết, không schedule lần tiếp theo.
- Hủy tác vụ trong lúc đang chờ.
- Retry thành công nhưng callback không bị gọi nhiều lần.
- Nhiều request độc lập không dùng chung trạng thái retry.

### Jitter và tính tái hiện

Jitter giúp phân tán thời điểm retry trong hệ thống phân tán. Nếu test cần xác minh công thức jitter, kiểm soát random source hoặc seed. Nếu chỉ cần xác minh delay nằm trong khoảng hợp lệ, assertion trên khoảng có thể phù hợp hơn.

Không cố định jitter trong production chỉ để làm test dễ viết. Hãy đưa nguồn random vào như một dependency testable.

## 16. Kiểm thử timeout và deadline

Timeout là giới hạn chờ cho một thao tác. Deadline là thời điểm cuối cùng mà thao tác phải hoàn tất. Có thể biểu diễn deadline bằng Instant nếu đó là mốc lịch, hoặc bằng ticker đơn điệu nếu đó là giới hạn thời lượng của một tiến trình.

### Phân biệt hai loại yêu cầu

- “Yêu cầu phải hoàn tất trước 17:00 theo giờ địa phương” là deadline lịch.
- “Yêu cầu phải hoàn tất trong 2 giây kể từ lúc bắt đầu” là timeout theo thời lượng.

Đừng dùng cùng một nguồn thời gian cho cả hai mà không xem xét semantics.

### Kiểm tra biên deadline

Với timeout T, kiểm tra:

- Hoàn tất trước T.
- Hoàn tất đúng tại T theo quy tắc inclusive/exclusive.
- Hoàn tất sau T.
- Không hoàn tất và bị timeout.
- Được hủy trước khi hết T.

Định nghĩa chính xác “đúng tại T” có thể khó với thread thật. Dùng ticker/scheduler ảo để xác minh logic; thêm integration test có timeout rộng và môi trường được kiểm soát để xác minh việc nối các thành phần thật.

### Timeout không đồng nghĩa với cancellation

Một future hết thời gian chờ có thể chỉ làm caller ngừng chờ. Tác vụ nền có thể vẫn tiếp tục. Test nên xác minh:

- Tác vụ có nhận cancellation không.
- Tác vụ có ngừng thực thi không.
- Tài nguyên có được giải phóng không.
- Kết quả đến muộn có làm thay đổi trạng thái sau timeout không.
- Callback có bị gọi cả khi timeout và khi tác vụ hoàn tất muộn không.

## 17. Kiểm thử TTL của cache và dữ liệu tạm

TTL (time to live) xác định một giá trị có thể được dùng trong bao lâu. Cache thường lưu thời điểm tạo hoặc thời điểm hết hạn.

Giả sử entry hết hạn tại expiresAt:

~~~java
boolean isExpired(Instant now, Instant expiresAt) {
    return !now.isBefore(expiresAt);
}
~~~

Test nên xác minh:

- Entry vừa được tạo có thể đọc.
- Ngay trước expiresAt vẫn còn hiệu lực.
- Tại expiresAt hết hiệu lực nếu quy tắc dùng khoảng nửa mở.
- Sau expiresAt bị xem là hết hạn.
- Refresh cập nhật TTL theo chính sách.
- Xóa entry hết hạn không ảnh hưởng entry khác.
- Cache không trả dữ liệu hết hạn khi cleanup job chưa chạy.

Điểm cuối rất quan trọng: cleanup định kỳ và logic kiểm tra TTL là hai hành vi khác nhau. Dữ liệu hết hạn có thể vẫn nằm trong bộ nhớ nhưng không được trả cho client.

### Clock và cache scheduler

Nếu cache có job cleanup chạy theo scheduler, cần test riêng:

- Logic xác định entry hết hạn bằng Clock.
- Scheduler gọi cleanup đúng lịch.
- Cleanup xóa đúng entry và không xóa entry còn hạn.

Chỉ advance Clock có thể làm logic TTL nhận thấy entry đã hết hạn nhưng không tự kích hoạt job cleanup thật.

## 18. Kiểm thử token, session và thời hạn bảo mật

Token hoặc session thường có thời điểm phát hành (issuedAt), thời điểm bắt đầu hiệu lực (notBefore) và thời điểm hết hạn (expiresAt).

Các quy tắc cần xác minh:

- Token chưa tới notBefore bị từ chối.
- Token bắt đầu hiệu lực đúng tại biên theo chính sách.
- Token còn hạn ngay trước expiresAt.
- Token hết hạn đúng tại expiresAt nếu quy tắc là now >= expiresAt.
- Token đã hết hạn không được chấp nhận dù chữ ký hợp lệ.
- Clock skew tolerance được áp dụng đúng nếu hệ thống có hỗ trợ.
- Refresh token có chính sách thời hạn riêng.
- Logout hoặc revoke có hiệu lực theo quy tắc đã công bố.

### Clock skew

Trong hệ thống phân tán, clock của client, gateway và provider có thể lệch nhau. Một số giao thức cho phép dung sai thời gian nhỏ. Nếu có skew tolerance, test cần xác định:

- Dung sai áp dụng theo hướng nào.
- Giá trị tối đa.
- Có áp dụng cho notBefore, expiresAt hay cả hai.
- Thời gian được lấy từ node nào.
- Hành vi khi lệch vượt dung sai.

Không tự thêm dung sai trong test nếu hợp đồng không có. Dung sai quá lớn có thể kéo dài thời gian token được chấp nhận sau khi đã hết hạn.

## 19. Kiểm thử lịch chạy định kỳ

Lịch định kỳ có thể được mô tả bằng ngày trong tuần, giờ địa phương, ngày trong tháng hoặc biểu thức cron. Test cần tách việc tính lần chạy tiếp theo khỏi cơ chế scheduler thực thi.

Các câu hỏi:

- Lịch dùng múi giờ nào?
- Ngày bắt đầu và ngày kết thúc có được tính vào lịch không?
- Lịch chạy một lần hay lặp?
- Nếu hệ thống dừng đúng giờ chạy, khi khởi động lại có chạy bù không?
- Nếu lần trước chưa hoàn tất, có cho phép chạy chồng lấn không?
- Khi lịch rơi vào DST gap/overlap, xử lý thế nào?
- Nếu hai node cùng kích hoạt, có bảo đảm chỉ một job thực thi không?

### Test tính toán lịch

Với một hàm nextRunAfter(instant, schedule, zone), có thể kiểm tra:

- Trước thời điểm chạy.
- Đúng tại thời điểm chạy.
- Ngay sau thời điểm chạy.
- Cuối tuần và ngày nghỉ nếu có lịch nghiệp vụ.
- Ngày cuối tháng.
- DST gap/overlap.
- Lịch đã hết hiệu lực.

### Test thực thi lịch

Đây là phạm vi khác: xác minh scheduler thực sự kích hoạt job, xử lý lỗi, ghi trạng thái và không chạy trùng. Có thể dùng scheduler giả lập trong component test và một số integration test với scheduler thật trên môi trường test.

## 20. Đồng hồ lùi, nhảy và clock skew

Đồng hồ wall-clock có thể nhảy tiến hoặc lùi. Điều này có thể xảy ra do đồng bộ NTP, điều chỉnh hệ thống, VM resume hoặc sai lệch giữa các node.

Các rủi ro:

- Tính thời lượng bằng hai lần đọc Instant có thể ra số âm.
- Timestamp mới có thể nhỏ hơn timestamp đã lưu trước đó.
- Logic “đã quá hạn” có thể đảo chiều nếu thời gian lùi.
- Cache TTL có thể dài hơn hoặc ngắn hơn dự kiến.
- Hai node có thể đánh giá cùng token khác nhau.

### Thiết kế test cho clock lùi

Nếu hệ thống cần chịu được thời gian lùi:

- Dùng ticker đơn điệu cho elapsed duration.
- Xác định timestamp có cần đơn điệu hay không.
- Xác định cách xử lý khi clock lùi so với lần đọc trước.
- Kiểm tra không chạy lại job hoặc phát sinh giao dịch trùng.
- Kiểm tra trạng thái đã hết hạn không tự sống lại nếu đó là chính sách.

Không phải ứng dụng nào cũng cần mô phỏng clock lùi. Ưu tiên khu vực dùng thời gian để cấp quyền, tính tiền, deduplicate, timeout hoặc điều khiển tác vụ.

## 21. Kiểm thử đồng thời và chia sẻ Clock

Một Clock có thể được dùng bởi nhiều thành phần. Với Clock.fixed, trạng thái không thay đổi nên an toàn để dùng chung. Với clock điều chỉnh được, test cần kiểm soát đồng bộ.

Các lỗi có thể gặp:

- Một test thay đổi thời gian làm ảnh hưởng test khác.
- Một thread advance clock giữa hai assertion.
- Callback được chạy trước khi test cập nhật trạng thái.
- Nhiều request dùng cùng clock mutable và tạo thứ tự không xác định.
- Test song song dùng chung scheduler hoặc queue.

Thực hành:

- Mỗi test sở hữu clock và scheduler riêng.
- Không dùng static mutable clock.
- Đồng bộ giữa thread điều khiển thời gian và thread xử lý.
- Đặt timeout cho mọi thao tác chờ.
- Dọn tác vụ còn pending sau test.
- Không giả định thứ tự callback nếu scheduler không bảo đảm.

## 22. Ví dụ hoàn chỉnh: hủy đơn trong thời hạn cho phép

Giả sử quy tắc nghiệp vụ:

- Đơn được hủy trong vòng 30 phút kể từ khi tạo.
- Tại đúng mốc 30 phút, đơn không còn được hủy.
- Đơn đã giao không thể hủy dù chưa đủ 30 phút.

### Xác định hành vi

Given một đơn ở trạng thái CONFIRMED và createdAt đã biết.

When khách hàng yêu cầu hủy tại thời điểm hiện tại.

Then hệ thống chấp nhận nếu thời điểm hiện tại nhỏ hơn createdAt cộng 30 phút và đơn chưa được giao.

### Ví dụ service

~~~java
public final class CancellationPolicy {
    private final Clock clock;

    public CancellationPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean canCancel(Order order) {
        Instant deadline = order.createdAt().plus(Duration.ofMinutes(30));
        return order.status() == OrderStatus.CONFIRMED
            && clock.instant().isBefore(deadline);
    }
}
~~~

### Test case

| ID | Trạng thái đơn | Thời điểm hiện tại | Kỳ vọng |
|---|---|---|---|
| CANCEL-01 | CONFIRMED | createdAt + 29 phút 59 giây | Cho phép |
| CANCEL-02 | CONFIRMED | createdAt + 30 phút trừ 1 ns | Cho phép |
| CANCEL-03 | CONFIRMED | createdAt + 30 phút | Từ chối |
| CANCEL-04 | CONFIRMED | createdAt + 30 phút + 1 ns | Từ chối |
| CANCEL-05 | DELIVERED | createdAt + 5 phút | Từ chối |
| CANCEL-06 | CONFIRMED | createdAt - 1 phút | Kiểm tra dữ liệu thời gian bất thường theo hợp đồng |

Test CANCEL-06 không tự khẳng định phải chấp nhận hoặc từ chối; yêu cầu cần định nghĩa cách xử lý khi createdAt nằm trong tương lai so với Clock hiện tại. Đây có thể là lỗi dữ liệu, lệch clock hoặc trường hợp đồng bộ.

## 23. Ví dụ JUnit 5 với AdjustableClock

Clock có thể điều chỉnh giúp kiểm tra nhiều bước trong cùng một kịch bản:

~~~java
class CancellationPolicyTest {
    @Test
    void cancellationWindowClosesAtThirtyMinutes() {
        Instant createdAt =
            Instant.parse("2026-06-15T03:00:00Z");
        AdjustableClock clock =
            new AdjustableClock(createdAt, ZoneOffset.UTC);

        Order order = confirmedOrder(createdAt);
        CancellationPolicy policy = new CancellationPolicy(clock);

        assertTrue(policy.canCancel(order));

        clock.advance(Duration.ofMinutes(29));
        assertTrue(policy.canCancel(order));

        clock.advance(Duration.ofMinutes(1));
        assertFalse(policy.canCancel(order));
    }
}
~~~

Test không chờ 30 phút thật. Nó điều khiển nguồn thời gian mà policy đọc. Nếu service còn có scheduler tự động hủy đơn sau 30 phút, cần test scheduler riêng; clock điều chỉnh không tự kích hoạt tác vụ đó.

## 24. Kiểm thử property-based cho quy tắc thời gian

Property-based testing có thể sinh nhiều thời điểm quanh một mốc để kiểm tra tính nhất quán. Với thời điểm hết hạn E, một thuộc tính có thể là:

- Với mọi now nhỏ hơn E, coupon chưa hết hạn.
- Với mọi now bằng hoặc lớn hơn E, coupon đã hết hạn.

Generator cần giới hạn miền Instant để tránh lỗi tràn khi cộng/trừ Duration tại Instant.MIN hoặc Instant.MAX. Tạo dữ liệu quanh mốc giúp tập trung vào vùng có rủi ro.

Các thuộc tính có thể kiểm tra:

- Thời gian tăng lên không làm một token đã hết hạn trở lại còn hạn, nếu chính sách không cho phép.
- TTL sau khi refresh bằng thời điểm refresh cộng TTL mới.
- Một deadline cố định không thay đổi khi Clock được đọc nhiều lần.
- Thời gian retry không âm và không vượt maximum delay.
- Việc chuyển Instant sang ZoneId rồi lấy lại Instant giữ nguyên thời điểm tuyệt đối.

Không nên dùng random thời điểm toàn miền mà không có chiến lược. Generator nên tạo cả mốc biên, thời điểm trong miền, thời điểm ngoài miền và các trường hợp lịch đặc biệt.

## 25. Kiểm thử API có timestamp và thời gian

API thường trả createdAt, updatedAt, expiresAt hoặc nhận một thời điểm từ client.

Các câu hỏi cần xác minh:

- Format timestamp và timezone/offset.
- Độ chính xác: giây, mili giây hay nanosecond.
- Có chấp nhận Z và offset khác UTC không?
- Có chấp nhận LocalDateTime không có offset không?
- Timestamp thiếu, null hoặc sai format được xử lý thế nào?
- Server có dùng thời gian server hay tin timestamp client?
- Giá trị tương lai có được chấp nhận không?
- Timestamp response có được chuẩn hóa UTC không?

### So sánh timestamp

Nếu server lưu timestamp với độ chính xác mili giây, test không nên so sánh nanosecond tuyệt đối nếu hợp đồng không cam kết độ chính xác đó. Hãy chuẩn hóa theo độ phân giải được công bố hoặc kiểm tra trong khoảng cho phép.

Nếu timestamp được tạo từ Clock cố định, test có thể so sánh chính xác với instant mong đợi. Đây là cách tốt để kiểm tra createdAt/updatedAt mà không dùng khoảng thời gian rộng tùy tiện.

## 26. Kiểm tra timezone của database và serialization

Thời gian có thể bị thay đổi khi đi qua nhiều tầng:

- Java Instant hoặc ZonedDateTime.
- JDBC driver.
- Kiểu timestamp của database.
- JSON serializer.
- API gateway.
- Client chuyển đổi sang timezone địa phương.

Các test tích hợp nên xác minh:

- Timestamp tuyệt đối không bị lệch khi lưu và đọc lại.
- Offset hoặc ZoneId được lưu khi nghiệp vụ cần giữ thông tin vùng.
- LocalDate không bị chuyển thành ngày khác do timezone.
- DST không làm mất hoặc nhân đôi sự kiện ngoài chính sách.
- Serialization không cắt độ chính xác ngoài hợp đồng.

Không nên lưu LocalDateTime làm timestamp tuyệt đối nếu hệ thống cần xác định một thời điểm duy nhất. Nếu chỉ lưu ngày lịch, dùng kiểu ngày phù hợp và không tự gắn UTC.

## 27. Lựa chọn công cụ giả lập theo loại hành vi

| Hành vi | Công cụ/abstraction phù hợp | Lưu ý |
|---|---|---|
| Ngày giờ hiện tại | Clock.fixed | Đơn giản, không tiến thời gian |
| Mô phỏng lệch giờ | Clock.offset | Dựa trên clock nền |
| Clock theo vùng | Clock.withZone hoặc Clock.system(zone) | Instant không đổi, ngày/giờ địa phương thay đổi |
| Tiến thời gian từng bước | AdjustableClock trong test | Cần cô lập trạng thái |
| Đo elapsed time | Ticker dựa trên nanoTime | Không dùng như timestamp |
| Retry/backoff | Scheduler giả lập và nguồn random kiểm soát | Kiểm tra delay, số lần và cancellation |
| Timer reactive | Virtual scheduler của framework | Chỉ điều khiển scheduler tích hợp |
| Lịch định kỳ | Clock + lịch theo ZoneId + scheduler test | Kiểm tra DST và chạy trùng |
| Timeout I/O thật | Integration test có timeout và môi trường kiểm soát | Virtual time không mô phỏng network thật |

Không có một công cụ thay thế mọi nguồn thời gian. Hãy xác định code đang dùng loại thời gian nào rồi chọn điểm điều khiển tương ứng.

## 28. Mẫu test case cho hành vi theo thời gian

Một test case thời gian nên ghi rõ:

| Trường | Nội dung cần ghi |
|---|---|
| Test ID | Mã test duy nhất |
| Requirement ID | Quy tắc hoặc SLA nguồn |
| Time model | Instant, LocalDate, ZonedDateTime, Duration hay ticker |
| Clock zone | ZoneId được sử dụng |
| Initial time | Instant/thời điểm ban đầu |
| Time movement | Fixed, offset, advance, set hoặc virtual scheduler |
| Preconditions | Trạng thái và dữ liệu ban đầu |
| Action | Hành động được kiểm tra |
| Boundary | Trước, đúng tại hay sau mốc |
| Expected result | Trạng thái, response hoặc callback |
| Scheduler behavior | Tác vụ được xếp, chạy, hủy như thế nào |
| Cleanup | Tác vụ pending, executor và tài nguyên được dọn |
| Evidence | Timestamp, seed, event, log hoặc trạng thái cuối |

### Ví dụ truy vết

| Requirement ID | Quy tắc | Test ID | Bằng chứng |
|---|---|---|---|
| COUPON-EXP-01 | Coupon hết hạn tại expiresAt | COUPON-TIME-01/02/03 | Trạng thái còn hạn/hết hạn tại ba mốc |
| ORDER-CANCEL-01 | Hủy đơn trong 30 phút | CANCEL-01 đến CANCEL-06 | Kết quả policy và trạng thái đơn |
| SESSION-TTL-01 | Session hết hạn sau TTL | SESSION-TTL-01 | Trạng thái xác thực trước/tại/sau mốc |
| RETRY-01 | Retry theo backoff | RETRY-TIME-01 | Delay, số lần gọi và tác vụ pending |
| JOB-DST-01 | Lịch chạy theo múi giờ vùng | JOB-DST-01 | Lần chạy kế tiếp và số lần kích hoạt |

## 29. Sai lầm thường gặp

- **Gọi Instant.now() trực tiếp trong logic nghiệp vụ.** Test không điều khiển được thời điểm.
- **Dùng Clock.systemDefaultZone().** Kết quả phụ thuộc cấu hình máy chạy.
- **Dùng Clock.fixed cho test cần thời gian tiến lên.** Mọi lần đọc vẫn trả cùng Instant.
- **Nghĩ advance Clock sẽ chạy timer.** Scheduler thật không tự được điều khiển.
- **Dùng Clock để đo timeout.** Wall-clock có thể nhảy; elapsed time nên dùng ticker đơn điệu.
- **Dùng Duration thay cho tháng lịch.** Một tháng không phải số ngày cố định.
- **Dùng LocalDateTime làm thời điểm tuyệt đối.** Thiếu ZoneId/offset nên có thể mơ hồ.
- **Bỏ qua DST.** Giờ địa phương có thể không tồn tại hoặc xuất hiện hai lần.
- **Chỉ test trước và sau mốc.** Bỏ sót điều kiện bằng đúng mốc.
- **Dùng Thread.sleep để chờ hết hạn.** Test chậm và chập chờn.
- **Timeout nhưng không hủy tác vụ.** Công việc nền vẫn tiếp tục sau khi test fail.
- **Chia sẻ mutable clock giữa test song song.** Tạo rò trạng thái và race condition.
- **Không kiểm soát random jitter.** Test retry khó tái hiện.
- **So sánh timestamp với độ chính xác cao hơn hợp đồng.** Test fail do làm tròn hoặc serialization.
- **Giả định tất cả node có cùng giờ.** Bỏ qua clock skew trong hệ thống phân tán.
- **Không dọn scheduler/executor.** Test để lại thread hoặc callback chạy sau khi kết thúc.

## 30. Quy trình thiết kế test cho hành vi theo thời gian

1. **Đọc quy tắc nguồn.** Xác định mốc bắt đầu, mốc kết thúc, timeout, TTL, lịch và SLA.
2. **Chọn mô hình thời gian.** Instant, LocalDate, ZonedDateTime, Duration, Period hay monotonic ticker.
3. **Xác định múi giờ.** Dùng ZoneId rõ ràng nếu quy tắc phụ thuộc ngày/giờ địa phương.
4. **Định nghĩa biên.** Ngay trước, đúng tại và ngay sau mốc; ghi rõ inclusive/exclusive.
5. **Xác định nguồn thời gian.** Clock cho wall-clock, ticker cho elapsed time, scheduler cho việc chạy tác vụ.
6. **Đưa dependency vào code.** Tiêm Clock, ticker, scheduler hoặc random source qua constructor/interface phù hợp.
7. **Chọn loại giả lập.** Clock.fixed, Clock.offset, AdjustableClock hoặc virtual scheduler.
8. **Kiểm soát bất đồng bộ.** Dùng future, latch, fake scheduler hoặc virtual time; tránh sleep tùy ý.
9. **Xác minh side effect.** Kiểm tra callback, giao dịch, trạng thái và tác vụ pending.
10. **Kiểm tra múi giờ đặc biệt.** DST gap/overlap, cuối tháng, năm nhuận và chuyển năm khi liên quan.
11. **Lưu bằng chứng.** Instant, ZoneId, thời gian tiến, seed và cấu hình scheduler.
12. **Dọn tài nguyên.** Hủy task, đóng executor và cô lập trạng thái giữa test.
13. **Liên kết yêu cầu.** Gắn Test ID với rule ID hoặc SLA.

## 31. Checklist trước khi chấp nhận test thời gian

- Quy tắc thời gian có nguồn và semantics rõ.
- Đã chọn đúng kiểu dữ liệu: Instant, LocalDate, ZonedDateTime, Duration hoặc Period.
- Clock được tiêm thay vì đọc đồng hồ hệ thống trực tiếp trong logic cần test.
- ZoneId được khai báo rõ, không phụ thuộc timezone mặc định.
- Test bao gồm trước, đúng tại và sau mốc quan trọng.
- Inclusive/exclusive được xác định rõ.
- Clock.fixed được dùng cho test không cần tiến thời gian.
- Clock điều chỉnh được chỉ dùng trong test support và được cô lập.
- Elapsed time dùng ticker đơn điệu, không dựa vào wall-clock.
- Scheduler được điều khiển riêng khi test timer hoặc retry.
- Không dùng Thread.sleep để đoán tác vụ đã chạy.
- Timeout và cancellation được phân biệt.
- Test kiểm tra tác vụ muộn, callback trùng và cleanup nếu có rủi ro.
- DST, cuối tháng, năm nhuận và clock skew được xem xét khi có liên quan.
- Timestamp được so sánh theo độ chính xác của hợp đồng.
- Test có thể tái hiện bằng initial time, zone, seed và cấu hình rõ.
- Tác vụ pending và executor được dọn sau test.
- Test có ID và liên kết tới yêu cầu hoặc SLA.

Chọn đúng Clock giúp test kiểm soát thời điểm hiện tại; chọn đúng ticker giúp đo thời lượng; chọn đúng scheduler giúp điều khiển tác vụ bất đồng bộ. Khi ba trách nhiệm này được phân biệt và tiêm qua ranh giới rõ ràng, nhóm có thể kiểm tra chính xác các mốc hết hạn, lịch, retry và timeout mà không phải chờ thời gian thật. Mỗi test khi đó có thể tái hiện cùng đầu vào thời gian, cùng múi giờ và cùng kết quả mong đợi.

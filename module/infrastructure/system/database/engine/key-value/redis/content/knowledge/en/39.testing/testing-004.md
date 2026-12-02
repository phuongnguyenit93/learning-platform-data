# Kiểm thử TTL, đồng hồ và các điều kiện thời gian

## Mục tiêu và phạm vi

Trong chương **Kiểm thử**, bài này trình bày cách kiểm chứng thời hạn dữ liệu Redis mà không biến test thành chuỗi sleep khó đoán. Trọng tâm là phân biệt đồng hồ nào quyết định hành vi, chọn assertion phù hợp với độ trễ thực tế và thử các ranh giới của chính sách thời gian.

Sau bài học, bạn có thể:

- Phân biệt đồng hồ nghiệp vụ của Java, thời gian server Redis và thời gian đo chờ của test.
- Kiểm tra việc đặt TTL, giữ TTL, gia hạn và bỏ TTL như các hành vi khác nhau.
- Dùng clock cố định cho logic nghiệp vụ và Redis thật cho semantics hết hạn.
- Poll điều kiện với deadline mà không che lỗi kết nối hoặc tự làm mới key.
- Thiết kế test cho ranh giới bằng thời hạn, hết hạn, retry và đọc replica.
- Chẩn đoán test thời gian không ổn định dựa trên bằng chứng.

Ví dụ Java dùng Java 17 trở lên, JUnit Jupiter và Lettuce. Những phần có `PEXPIRETIME` hoặc tùy chọn `EXPIRE NX/XX/GT/LT` yêu cầu Redis 7.0 trở lên; các lệnh TTL cơ bản có phạm vi phiên bản rộng hơn. Bộ dependency client và hạ tầng test cần tương thích với bản Redis được chọn.

## 1. Trước tiên, định nghĩa hợp đồng thời gian

“Key hết hạn sau 5 phút” có thể mang nhiều nghĩa:

| Hợp đồng | Thời điểm bắt đầu hoặc kết thúc |
|---|---|
| TTL cố định sau ghi | Năm phút tính từ lần ghi được chấp nhận |
| Sliding expiration | Mỗi hoạt động hợp lệ gia hạn lại một khoảng |
| Hạn tuyệt đối | Không còn hợp lệ tại một Instant đã được xác định |
| Idle timeout | Hết hạn nếu không có hoạt động trong một khoảng |
| Giữ tối thiểu/tối đa | Có giới hạn về thời gian tồn tại theo policy |
| Cleanup dự phòng | Dọn dữ liệu không còn cần, không nhất thiết là điều kiện nghiệp vụ |

Một OTP có hạn tuyệt đối khác một cache được gia hạn khi truy cập. Một marker chống trùng không nên tự được kéo dài hoặc rút ngắn ngoài hợp đồng chỉ vì retry.

Trước khi viết test, cần quyết định ranh giới:

```text
now < expiresAt  -> còn hợp lệ
now >= expiresAt -> hết hạn
```

Đây là một quy tắc thiết kế ví dụ. Nếu nghiệp vụ chọn quy tắc khác, ghi rõ và test đúng quy tắc đó. Đừng để dấu `<` hay `<=` được quyết định ngẫu nhiên bởi lần đầu viết code.

## 2. Ba loại đồng hồ không thể thay thế nhau

```mermaid
flowchart TD
    A[Logic nghiệp vụ Java] --> B[Clock hoặc Instant do ứng dụng sử dụng]
    C[Redis TTL và timestamp hết hạn] --> D[Thời gian server Redis]
    E[Deadline và đo khoảng chờ test] --> F[Đồng hồ đơn điệu trong tiến trình]
    B --> G[Unit test bằng Clock.fixed hoặc clock điều khiển]
    D --> H[Integration test với Redis thật]
    F --> I[Polling và ngân sách chờ]
```

### 2.1. Clock nghiệp vụ

Một service quyết định token còn hợp lệ bằng `Instant.now(clock)`. Inject `Clock` cho phép thay thời gian trong unit test mà không chờ thật. Java cung cấp `Clock.fixed`, `Clock.offset` và các lựa chọn clock khác; xem [Java Clock](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Clock.html).

Thay clock của service không làm đồng hồ hệ điều hành hoặc Redis container thay đổi. Một key có TTL 10 giây vẫn có TTL theo server dù test dịch clock Java một giờ.

### 2.2. Đồng hồ Redis

Redis quản lý thông tin hết hạn dựa trên thời gian của server, với timestamp hết hạn được lưu theo semantics của hệ thống. Thời gian còn trôi khi Redis không hoạt động; việc tải dữ liệu cũ trở lại không mặc định bắt đầu TTL từ đầu. Xem [EXPIRE: thời gian và persistence](https://redis.io/docs/latest/commands/expire/).

Không chỉnh đồng hồ của máy dùng chung để ép test hết hạn. Hành động đó ảnh hưởng TLS, log, các dịch vụ khác và dữ liệu đang có. Nếu cần kiểm tra clock skew hoặc clock jump ở cấp hạ tầng, phải dùng môi trường riêng và một kế hoạch thử chuyên biệt.

### 2.3. Đồng hồ đo thời gian chờ

Dùng `System.nanoTime()` để đo khoảng thời gian hoặc deadline trong JVM. Nó không phải Unix timestamp và không được gửi trực tiếp vào EXPIREAT/PEXPIREAT. Dùng hiệu hai lần đọc để đo khoảng chờ, không chuyển nanoTime thành ngày giờ.

`System.currentTimeMillis()` và `Instant` phục vụ thời gian lịch/epoch; chúng có thể chịu điều chỉnh đồng hồ. Semantics của các phương thức được mô tả tại [Java System](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/System.html).

## 3. Tách unit test policy khỏi integration test Redis

| Lớp kiểm thử | Mục tiêu | Không chứng minh được |
|---|---|---|
| Unit test với Clock | Quy tắc trước/đúng/sau hạn, tính Duration, rounding | Redis có nhận đúng TTL hoặc xóa key không |
| Integration test với Redis | Lệnh, đơn vị, TTL retention và kết quả đọc hết hạn | Mọi policy của ứng dụng đúng với clock khác nhau |
| Test hệ thống/topology | Replica, restart, failover, nhiều tầng cache | Mọi lần chạy có cùng latency hoặc event timing |

Đừng bắt toàn bộ unit test chờ Redis thật chỉ để thử một dấu so sánh thời gian. Cũng đừng dùng mock Redis tự viết trả `null` sau một timer rồi kết luận đã kiểm chứng expiration của Redis.

Một test có thể pass vì mock đã mô phỏng đúng điều mà implementation đang giả định sai. Dùng mỗi lớp cho đúng câu hỏi.

## 4. Unit test ranh giới bằng Clock.fixed

### 4.1. Policy nhỏ có clock rõ ràng

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class ExpiryPolicy {
    private final Clock clock;

    public ExpiryPolicy(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    public boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }

    public Duration remaining(Instant expiresAt) {
        Duration value = Duration.between(clock.instant(), expiresAt);
        return value.isNegative() ? Duration.ZERO : value;
    }
}
```

Policy này coi đúng thời điểm bằng hạn là hết hạn. `remaining` không tự quyết định thao tác Redis: một Duration bằng zero cần được tầng gọi xử lý theo hợp đồng, không mặc định gửi sang mọi lệnh TTL với cùng ý nghĩa.

### 4.2. Ba điểm kiểm tra không cần sleep

```java
import org.junit.jupiter.api.Test;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

import static org.junit.jupiter.api.Assertions.*;

class ExpiryPolicyTest {
    private final Instant deadline = Instant.parse("2030-01-01T00:00:00Z");

    private ExpiryPolicy at(Instant now) {
        return new ExpiryPolicy(Clock.fixed(now, ZoneOffset.UTC));
    }

    @Test
    void beforeDeadlineIsValid() {
        ExpiryPolicy policy = at(deadline.minusNanos(1));
        assertFalse(policy.isExpired(deadline));
        assertEquals(Duration.ofNanos(1), policy.remaining(deadline));
    }

    @Test
    void atDeadlineIsExpired() {
        ExpiryPolicy policy = at(deadline);
        assertTrue(policy.isExpired(deadline));
        assertEquals(Duration.ZERO, policy.remaining(deadline));
    }

    @Test
    void afterDeadlineIsExpired() {
        ExpiryPolicy policy = at(deadline.plusNanos(1));
        assertTrue(policy.isExpired(deadline));
        assertEquals(Duration.ZERO, policy.remaining(deadline));
    }
}
```

Mốc năm 2030 chỉ là dữ liệu logic cố định, không được dùng làm hạn ghi Redis trong test thời gian thực. Kiểm tra nanosecond ở lớp Java không có nghĩa Redis cũng hỗ trợ đúng độ phân giải đó cho TTL.

### 4.3. Kiểm thử chuyển đổi đơn vị

Các trường hợp cần quyết định rõ khi đổi Duration thành TTL:

```text
Duration.ZERO
Duration âm
1 nanosecond hoặc 500 microsecond
999 milliseconds
1 second
thời hạn rất lớn gây overflow khi toMillis
```

`Duration.toSeconds()` có thể làm phần dưới một giây thành zero. Nếu code gửi giá trị đó vào EXPIRE, kết quả có thể khác hoàn toàn việc giữ key trong gần một giây.

Có thể chọn từ chối độ chính xác nhỏ hơn 1 ms, làm tròn theo một quy tắc công bố hoặc không cache nếu thời gian còn lại quá ngắn. Mỗi lựa chọn có hệ quả nghiệp vụ riêng. Với token không được sống quá hạn, làm tròn lên cũng cần được cân nhắc thay vì chỉ chọn cho test dễ pass.

## 5. TTL và PTTL trả lời điều gì?

| Kết quả | Ý nghĩa trong Redis hiện đại |
|---|---|
| `TTL >= 0` | Thời gian còn lại theo đơn vị giây của lệnh |
| `PTTL >= 0` | Thời gian còn lại theo mili giây |
| `-1` | Key tồn tại và không có expiration |
| `-2` | Key không tồn tại theo quan sát của lệnh |

Tham chiếu [TTL](https://redis.io/docs/latest/commands/ttl/) và [PTTL](https://redis.io/docs/latest/commands/pttl/).

Không gộp mọi số âm thành “hết hạn”: `-1` có thể chính là lỗi quên đặt TTL. Cũng không dùng TTL đơn vị giây để assert một khoảng vài mili giây. Một kết quả gần zero cần được hiểu theo độ phân giải lệnh và mốc lấy mẫu.

Một phép đo PTTL là một quan sát tại thời điểm Redis xử lý lệnh đó. Khi kết quả tới Java, nó đã chịu một phần độ trễ phản hồi. Không mặc định đó là số milliseconds còn lại tính từ đúng lúc dòng assertion chạy.

## 6. Kiểm tra TTL được gán đúng trước khi chờ hết hạn

### 6.1. Ghi giá trị và TTL cùng thao tác

```java
commands.set(key, "payload", SetArgs.Builder.px(30_000));
```

`commands` là Lettuce `RedisCommands<String, String>` đã kết nối. Lệnh SET có tùy chọn expiration để tránh cửa sổ ghi xong nhưng chưa kịp đặt TTL ở một lệnh riêng. Xem [SET](https://redis.io/docs/latest/commands/set/).

Nếu cần dữ liệu kiểu khác và không có lệnh đơn phù hợp, phải thiết kế script/transaction hoặc policy phục hồi theo bất biến tương ứng. Pipeline một lệnh ghi rồi EXPIRE chỉ tối ưu cách gửi; không tự bảo vệ mọi cửa sổ lỗi của một thao tác nghiệp vụ.

### 6.2. Assertion bằng khoảng và thời gian đã trôi

Một helper minh họa cho Redis thử nghiệm ổn định, không có writer cạnh tranh:

```java
long configuredMillis = 30_000;
long started = System.nanoTime();

commands.set(key, "payload", SetArgs.Builder.px(configuredMillis));
long observedMillis = commands.pttl(key);

long elapsedMillis = Duration.ofNanos(
    System.nanoTime() - started
).toMillis();
long lowerBound = Math.max(1, configuredMillis - elapsedMillis - 100);

assertTrue(observedMillis >= lowerBound,
    "TTL too short or key missing: " + observedMillis);
assertTrue(observedMillis <= configuredMillis,
    "TTL unexpectedly increased: " + observedMillis);
```

Khoảng đo bắt đầu trước SET và kết thúc sau PTTL, nên dùng nó làm biên thực dụng cho chi phí client/network trong ví dụ. Dư địa 100 ms chỉ minh họa; cần chốt theo mục tiêu test, độ chính xác và môi trường. Giả định đồng hồ server ổn định là một điều kiện của phép kiểm tra này.

Nếu JVM bị dừng lâu đến mức TTL đã hết, test có thể báo lỗi vì môi trường không còn đáp ứng cửa sổ quan sát. Cần ghi elapsed, command latency và PTTL để phân biệt với lỗi chuyển giây thành mili giây. Không âm thầm đổi kết quả đó thành PASS.

### 6.3. Vì sao kiểm tra gán TTL và kiểm tra biến mất nên tách?

Một test chỉ chờ `GET == null` có thể pass khi code không ghi gì hoặc ghi TTL quá ngắn. Vì vậy cần kiểm tra setup và giá trị ban đầu, đồng thời có test riêng cho TTL policy.

Ngược lại, PTTL đúng lúc đầu chưa chứng minh một thao tác cập nhật sau đó không xóa TTL. Bộ test cần theo dõi các trạng thái chuyển tiếp quan trọng.

## 7. Poll điều kiện, không đoán một lần sleep

### 7.1. Cách dễ không ổn định

```java
commands.set(key, "payload", SetArgs.Builder.px(200));
Thread.sleep(200);
assertNull(commands.get(key));
```

Một điểm lấy mẫu đúng biên rất nhạy với việc bắt đầu tính hạn, lập lịch và thời gian tới server. Tăng sleep lên nhiều giây khiến test chậm hơn nhưng chưa chỉ ra hợp đồng nó đang kiểm tra.

### 7.2. Awaitility với giới hạn rõ

Giả định test đã có namespace riêng, connection trực tiếp tới primary Redis thật, không có writer gia hạn và command timeout ngắn hơn ngân sách chờ phù hợp:

```java
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.sync.RedisCommands;

import java.time.Duration;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

static void assertEventuallyExpires(
        RedisCommands<String, String> commands,
        String key) {
    commands.set(key, "payload", SetArgs.Builder.px(2_000));
    assertEquals("payload", commands.get(key));
    assertTrue(commands.pttl(key) > 0);

    await("Redis key becomes logically absent")
        .pollDelay(Duration.ZERO)
        .pollInterval(Duration.ofMillis(50))
        .atMost(Duration.ofSeconds(10))
        .until(() -> commands.get(key) == null);

    assertEquals(-2L, commands.pttl(key).longValue());
}
```

Awaitility là test dependency riêng; sử dụng phiên bản phù hợp bộ dependency dự án. Các khả năng poll/deadline được mô tả tại [Awaitility Usage](https://github.com/awaitility/awaitility/wiki/Usage).

Điều test này chứng minh: key đã tồn tại, có hạn và trở nên không còn đọc được trong cửa sổ quan sát cho phép. Nó không chứng minh thời điểm xóa chính xác là 2.000 ms, cũng không tự kiểm chứng giới hạn “không mất trước hạn” ở mọi thời điểm.

### 7.3. Không nuốt lỗi thành kết quả mong muốn

Không viết predicate như:

```java
try {
    return commands.get(key) == null;
} catch (Exception ignored) {
    return true;
}
```

Redis mất kết nối không phải bằng chứng key hết hạn. Không dùng cấu hình ignore mọi exception để làm một test expiration xanh khi thực tế không đọc được dữ liệu.

Một lệnh trong predicate bị chặn lâu cũng tiêu tốn ngân sách. `atMost` không phải quyền rollback hoặc cơ chế chắc chắn dừng mọi I/O bên dưới; cần phối hợp command timeout và lifecycle test. Khi timeout, lưu quan sát cuối cùng và lý do lỗi thay vì chỉ báo “đợi quá lâu”.

## 8. Probe có thể làm thay đổi chính điều đang kiểm tra

### 8.1. Đọc qua service có time-to-idle

Nếu service dùng GETEX để đọc và gia hạn TTL, gọi service liên tục để “đợi hết hạn” lại làm thời hạn kéo dài:

```text
test poll readWithRefresh(key)
    -> mỗi poll đặt lại expiration
    -> key không hết hạn
```

Để quan sát policy không gia hạn, dùng một đường probe không đổi expiration như GET/PTTL trực tiếp theo mục tiêu. Nếu mục tiêu là kiểm tra gia hạn, ghi rõ hành động refresh và kiểm tra deadline mới.

GETEX có thể thay đổi expiration theo tùy chọn; nó không giống GET thuần về tác động. Xem [GETEX](https://redis.io/docs/latest/commands/getex/).

### 8.2. GET có thể kích hoạt passive expiration

Một GET tới key đã qua hạn có thể góp phần kích hoạt xử lý hết hạn thụ động. Điều đó phù hợp khi kiểm tra khả năng truy cập logic của key.

Nhưng nếu mục tiêu là đo active expiration hoặc event khi không có lượt đọc, polling GET/PTTL trên chính key làm thay đổi điều kiện thử nghiệm. Cần một thiết kế quan sát khác và mô tả đúng hành vi cần đo.

Redis có cả xử lý hết hạn khi truy cập và cơ chế nền. Xem phần expiration tại [EXPIRE](https://redis.io/docs/latest/commands/expire/).

## 9. Kiểm thử giữ, xóa và thay đổi expiration

### 9.1. Mỗi cập nhật có semantics riêng

Một ma trận cần xem xét:

| Thao tác | Điều cần kiểm chứng |
|---|---|
| SET thường ghi đè key | TTL trước đó có thể bị xóa theo semantics SET |
| SET với KEEPTTL | Giữ deadline thay vì bắt đầu lại TTL |
| SET kèm EX/PX mới | Đặt expiration mới cùng giá trị |
| HSET cập nhật field hoặc INCR | Không tự coi là một lần reset TTL toàn key |
| PERSIST | Bỏ expiration |
| EXPIRE/PEXPIRE mới | Đặt lại expiration theo policy |
| RENAME | Xem expiration theo key được chuyển/thay thế |

Không đoán rằng “bất kỳ ghi nào cũng gia hạn” hoặc “bất kỳ ghi nào cũng giữ TTL”. Xem [SET](https://redis.io/docs/latest/commands/set/), [PERSIST](https://redis.io/docs/latest/commands/persist/) và [EXPIRE](https://redis.io/docs/latest/commands/expire/).

### 9.2. PEXPIRETIME giúp kiểm tra deadline tuyệt đối

Trên Redis 7.0 trở lên:

```text
SET demo:ttl:keep v1 PX 30000
PEXPIRETIME demo:ttl:keep
SET demo:ttl:keep v2 KEEPTTL
PEXPIRETIME demo:ttl:keep
```

Ghi lại deadline đầu và so deadline sau. Khi key chưa hết hạn và không có writer khác, KEEPTTL cần giữ timestamp tương ứng; không cần sleep để kiểm tra “còn nguyên 30 giây”.

`PEXPIRETIME` trả timestamp hết hạn theo mili giây thay vì thời gian còn lại. Xem [PEXPIRETIME](https://redis.io/docs/latest/commands/pexpiretime/).

Nếu gọi SET thường, kiểm tra trạng thái không có expiration bằng `PTTL == -1` hoặc kết quả tương ứng, rồi cleanup key ngay theo ownership. Không để test no-TTL tạo dữ liệu rác vô hạn khi thất bại.

### 9.3. NX, XX, GT và LT của EXPIRE

Các tùy chọn này có từ Redis 7.0 cho họ lệnh tương ứng:

- NX: chỉ gán khi key chưa có expiration.
- XX: chỉ gán khi key đã có expiration.
- GT/LT: so deadline mới theo quy tắc greater/less tương ứng; key không có expiration có cách xử lý như thời hạn vô hạn theo tài liệu.

Test cần assert cả kết quả lệnh và expiration sau thao tác. Một kết quả false/0 không tự phân biệt mọi lý do nếu key đã biến mất trong lúc thử; dữ liệu ban đầu và phạm vi cạnh tranh phải rõ. Xem [PEXPIRE options](https://redis.io/docs/latest/commands/pexpire/).

## 10. Zero, số âm và thời hạn tuyệt đối

### 10.1. Không phải mọi lệnh có cùng cách xử lý zero

`EXPIRE` hoặc `PEXPIRE` với hạn không dương có semantics xóa theo lệnh; SET với một giá trị expiration không hợp lệ có thể trả lỗi. Vì vậy, không chuyển một Duration bằng zero vào mọi API rồi giả định “zero nghĩa không cache” sẽ được diễn giải nhất quán.

Test policy nên kiểm tra rằng ứng dụng chọn đúng đường: không ghi, xóa dữ liệu cũ, trả lỗi cấu hình hoặc một hành vi đã công bố. Sau đó integration test kiểm chứng lệnh được chọn có semantics đúng.

### 10.2. Relative TTL và absolute deadline

| Cách | Dữ liệu gửi tới Redis | Rủi ro cần thử |
|---|---|---|
| EX/PX | Khoảng thời gian từ lúc server thực hiện lệnh | Retry có thể bắt đầu lại hạn |
| EXAT/PXAT hoặc EXPIREAT/PEXPIREAT | Timestamp epoch | Clock skew, đơn vị và thời hạn đã qua |

Một token phải hết hạn ở `expiresAt` có thể không được phép sống thêm một khoảng đầy đủ ở mỗi lần retry. Nếu producer timeout rồi thử lại SET PX 5 phút, lần sau có thể kéo dài deadline so với ý định ban đầu.

Khi dùng thời hạn tuyệt đối, kiểm tra timestamp cùng đơn vị. Không đưa epoch seconds vào tham số milliseconds hoặc dùng LocalDateTime không có timezone làm một Instant ngầm định. Semantics lệnh tuyệt đối được mô tả tại [PEXPIREAT](https://redis.io/docs/latest/commands/pexpireat/).

### 10.3. Quan sát clock server khi cần

`TIME` trả thời gian server. Có thể dùng nó để hiểu chênh lệch môi trường hoặc xây dữ liệu thử dựa trên server, nhưng một lần network call không phải phép đo clock skew chính xác tuyệt đối: request/response cũng có độ trễ.

Không so `serverTime - Instant.now()` tại một điểm rồi kết luận mọi key đều hết hạn lệch đúng số đó. Xem [TIME](https://redis.io/docs/latest/commands/time/).

## 11. Các điều kiện thời gian ngoài TTL cơ bản

### 11.1. Replica và failover

Replication mặc định bất đồng bộ. Một bài test đọc replica có thể quan sát dữ liệu/TTL khác thời điểm với primary, đồng thời expiration có cơ chế phối hợp riêng trong replication.

Bắt đầu test TTL cơ bản với đường primary đã biết. Nếu mục tiêu là replica/failover, tách thành test topology, ghi rõ nơi ghi, nơi đọc và mức nhất quán được chấp nhận. Xem [Redis replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/).

Một GET replica thiếu dữ liệu ngay sau SET không tự chứng minh TTL quá ngắn; replica có thể chưa nhận lần tạo key.

### 11.2. Redis restart và persistence

Timestamp hết hạn không mặc định bắt đầu lại từ lúc Redis khởi động. Test khôi phục cần phân biệt key đã qua hạn trong lúc dừng với key mất vì không được lưu theo cấu hình.

Không dùng cùng một assertion “key không còn” để kết luận persistence đúng: cần có key có hạn đủ dài và key không hạn làm mẫu đối chứng theo mục tiêu. Môi trường restart phải chuyên dụng, tránh làm ảnh hưởng suite khác.

### 11.3. Cache nhiều tầng

Redis đã hết TTL nhưng JVM hoặc HTTP cache có thể vẫn trả dữ liệu. Nếu hợp đồng là độ mới người dùng nhìn thấy, cần test toàn đường đọc và policy của từng tầng.

Nếu chỉ kiểm tra expiration Redis, không gọi một service trả dữ liệu từ L1 cache mà không biết nguồn. Kết quả “vẫn còn” lúc đó chưa chỉ ra Redis không xóa key.

### 11.4. Lease và khóa có TTL

Một lease hết hạn cho phép worker khác có quyền, nhưng không tự dừng worker cũ. Test cần mô phỏng worker cũ tiếp tục sau deadline, không chỉ kiểm tra lock key biến mất.

Khi giải phóng lease, kiểm tra owner token; nếu TTL đã hết và owner mới tạo key, worker cũ không được DEL vô điều kiện. Tính đúng của tác động cần idempotency/version/fencing thích hợp tại đích, không được suy từ TTL một mình.

## 12. Expired event không phải timer chính xác

Có ba mốc khác nhau:

```text
key đã qua deadline logic
    -> Redis phát hiện/xử lý expiration
    -> subscriber nhận event
```

Event có thể tới sau mốc logic; kết nối subscriber còn có thể gián đoạn. Nếu test yêu cầu key không được đọc sau hạn, assert đường đọc. Nếu yêu cầu listener phản ứng, kiểm tra cả cấu hình notifications, kết nối và hành vi listener.

Không dùng EXPIRE 0 để thay cho mọi test expired event: lệnh với hạn không dương có thể gây sự kiện xóa thay vì expiration theo semantics lệnh. Xem [EXPIRE](https://redis.io/docs/latest/commands/expire/).

Keyspace notifications sử dụng cơ chế Pub/Sub và không phải nhật ký bền để giao lại mọi thông báo. Không coi event đến đúng mili giây là một cam kết cho workflow nghiệp vụ. Xem [Redis keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/).

Khi kiểm tra event trên Redis Cluster, cần hiểu node nào phát event và subscriber đang nghe node nào. Một connection duy nhất không tự chứng minh đã theo dõi mọi node.

## 13. Reactive virtual time và timeout không thay thời gian server

`StepVerifier.withVirtualTime` có thể kiểm tra các operator thời gian dùng scheduler thích hợp trong Reactor, chẳng hạn delay hoặc retry backoff được dựng đúng cách. Nó không tăng tốc clock của Redis thật.

```text
virtual time tiến thêm 1 giờ
    -> operator Java dùng virtual scheduler có thể tiến
    -> key Redis PX 60000 vẫn dựa vào thời gian thật của server
```

Nếu một test reactive kết hợp virtual delay với Redis thật rồi kỳ vọng key đã hết TTL, nó đang trộn hai miền thời gian. Tách policy/operator test bằng virtual time và TTL integration test bằng server thực. Xem [Reactor Testing](https://projectreactor.io/docs/core/release/reference/testing.html).

Tương tự, command timeout của client hoặc timeout request không phải TTL của key. Khi một SET timeout, kết quả ghi có thể chưa rõ; không suy từ caller hết thời gian rằng Redis không có key hoặc không có expiration.

## 14. Chẩn đoán test thời gian không ổn định

| Triệu chứng | Kiểm tra trước |
|---|---|
| PTTL bằng -1 | Có quên expiration, SET ghi đè hoặc PERSIST không? |
| PTTL bằng -2 ngay sau setup | Setup có thành công, TTL quá ngắn, sai route/key hay cleanup cạnh tranh? |
| TTL dài hơn expected | Sai đơn vị, retry/reset hoặc đọc đang gia hạn? |
| Key không hết hạn trong test | Có writer, GETEX, session access hoặc scheduler làm mới không? |
| Chỉ lỗi khi CI tải cao | Command latency, JVM pause, CPU, poll deadline và kích thước cửa sổ |
| Event đến trễ nhưng GET đã thiếu | Có đang nhầm mốc logic với thời điểm notification? |
| Virtual time tiến nhưng Redis chưa hết | Clock virtual chỉ tác động ở JVM/operator tương ứng |
| Chỉ lỗi sau restart | Persistence, timestamp tuyệt đối và clock môi trường |

Thông tin chẩn đoán nên gồm key namespace an toàn, TTL cấu hình, command thực, route, thời gian monotonic đã trôi, PTTL hoặc deadline quan sát cuối, lỗi kết nối và phiên bản Redis/client.

Không sửa flakiness chỉ bằng tăng sleep liên tục. Hãy tìm assertion đang đòi điều gì, clock nào làm chủ và khoảng trễ nào chưa được tính. Tăng deadline có thể phù hợp khi môi trường cần biên lớn hơn, nhưng phải giữ mục tiêu kiểm thử có ý nghĩa.

## 15. Bài thực hành và tiêu chí hoàn tất

Trên Redis thử nghiệm có namespace riêng:

1. Viết unit test trước/đúng/sau deadline bằng Clock.fixed, không sleep.
2. Thử chuyển các Duration dưới một giây sang giây/mili giây và công bố policy rounding.
3. Ghi key bằng SET PX, đo PTTL bằng khoảng có tính elapsed.
4. Chờ hết hạn bằng polling có deadline và giữ lỗi kết nối là lỗi.
5. Ghi đè bằng SET thường, SET KEEPTTL và SET PX; kiểm tra sự khác nhau.
6. Thử PERSIST và trạng thái key không có TTL, rồi cleanup đúng key.
7. Dùng GETEX để thấy một probe có thể tự làm mới hạn; đổi sang GET khi cần quan sát không refresh.
8. Với Redis 7+, dùng PEXPIRETIME để kiểm tra giữ deadline và EXPIRE conditions.
9. Mô tả một test expired event riêng, giải thích tại sao nó không đồng nghĩa test khả năng đọc sau hạn.
10. Ghi một kế hoạch topology test cho replica/restart nếu hợp đồng hệ thống cần.

Hồ sơ test thời gian nên trả lời:

```text
Hành vi cần kiểm tra và ranh giới bằng hạn?
Clock nghiệp vụ, clock Redis và clock đo chờ nằm ở đâu?
Đơn vị, độ phân giải và policy rounding?
Probe có làm đổi TTL hoặc kích hoạt expiration không?
Kết quả -1/-2 được phân biệt thế nào?
Deadline, poll interval và command timeout được phối hợp ra sao?
Có writer/refresh/replica/cache khác trong đường đọc không?
Cleanup và dữ liệu đối chứng nào bảo đảm kết luận có ý nghĩa?
```

Một test tốt không cần đoán Redis sẽ phản hồi đúng một mili giây đã chọn. Nó cần chứng minh policy thời gian đúng, lệnh được gửi với semantics đúng và kết quả quan sát nằm trong hợp đồng đã định, với các miền đồng hồ được phân biệt rõ.
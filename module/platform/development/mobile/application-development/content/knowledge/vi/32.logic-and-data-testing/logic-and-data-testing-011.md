# Đảm bảo test không phụ thuộc thời gian thật hoặc thứ tự chạy

## 1. Vấn đề: test đúng phải có thể lặp lại trên Android và iOS

Trong phát triển ứng dụng di động, test logic có thể xanh trên máy lập trình viên nhưng đỏ khi CI chạy lúc nửa đêm, test được xếp trước một test đăng nhập khác, máy chuyển múi giờ, hoặc coroutine/Swift Task hoàn tất sau khi assertion đã chạy. Cách “sửa” bằng `Thread.sleep(3000)` hay tắt chạy song song thường chỉ che nguyên nhân: **logic bị buộc vào đồng hồ thật hoặc test dùng chung trạng thái không được kiểm soát**.

Bài **“Đảm bảo test không phụ thuộc thời gian thật hoặc thứ tự chạy”** thuộc chương **“Kiểm thử logic và dữ liệu”** của module **MOBILE_APPLICATION_DEVELOPMENT**. Module đào tạo thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và lựa chọn công nghệ đa nền tảng. Ở đây ta tập trung **thiết kế những test dữ liệu, state, retry, expiration và concurrency có kết quả lặp lại**; không thay thế kiểm thử OS/device thật khi tính năng phụ thuộc vào hệ điều hành.

### 1.1. Tình huống xuyên suốt — Delivery

Ứng dụng Delivery phục vụ hai tài khoản trên thiết bị dùng chung:

- **A** (tenant `org-1`) có quyền với đơn hàng **73**, đã lưu chứng từ `proof-73`, kích thước **18 MiB = 18.874.368 byte**, trong bộ nhớ ngoại tuyến và tạo operation `op-73` để upload.
- **B** (tenant `org-2`) chỉ có quyền đơn **91**. B đăng nhập sau khi A đăng xuất; B không được đọc cache, ảnh, thông báo hoặc kết quả upload của A.
- Thời điểm chuẩn của **fixture riêng cho bài này** là `T0 = 2026-12-15T03:00:00Z` (10:00 tại Asia/Ho_Chi_Minh).
- Cache danh sách đơn của A được lưu lúc `T0`, **TTL = 180 giây**: còn tươi ở `T0+179 giây`; **hết hạn đúng `T0+180 giây`**. Khi đồng hồ thiết bị quay lùi, chính sách ví dụ xử lý dữ liệu cần refresh, không mặc định tươi vô hạn.
- Upload `op-73` thất bại tạm thời ở lần 1, thử lại sau **1.000 ms thời gian ảo**, rồi thành công; backend chỉ tạo một receipt `BB-73` cho cùng operation.
- Sau logout A, callback có `owner=A, epoch=7` tới khi B đã active `epoch=8` phải bị từ chối khỏi UI B.
- Các sự kiện test về cache, retry và account switch **là các nhánh độc lập trừ khi mô tả timeline**. Không cộng số dư/thời gian từ nhánh này sang nhánh khác.

Tất cả tên tài khoản, ID, kích thước, TTL, thời điểm và kết quả là **dữ kiện giảng dạy**. Chúng không phải dữ liệu người dùng hoặc lần test CI có thật.

### 1.2. Mục tiêu học tập

Kết thúc bài, người học có thể:

1. Phân biệt **thời gian lịch/wall clock**, **thời gian trôi đơn điệu/monotonic**, **scheduler** và **thứ tự nghiệp vụ**.
2. Thiết kế abstraction cho clock/delay trong Kotlin và Swift mà không đưa `now()`/`sleep` tùy ý vào domain.
3. Viết JUnit tests với `runTest`, `TestCoroutineScheduler`, `StandardTestDispatcher`, `advanceTimeBy`, `runCurrent`.
4. Viết XCTest/Swift Testing dùng ngày cố định, clock/delay injection, không dựa vào `Task.sleep` thực.
5. Test boundary TTL, retry, debounce, session epoch và calendar/DST độc lập ngày giờ CI.
6. Tổ chức fixture, DB, file, account, mock server và các task nền **độc lập từng test**.
7. Phát hiện phụ thuộc thứ tự qua hoán vị/chạy ngẫu nhiên, thử riêng từng ca và thử song song.
8. Biết trường hợp **thứ tự sự kiện nghiệp vụ là điều cần test**, khác với thứ tự chạy các bài test.
9. Phân biệt unit test deterministic với integration/OS tests vẫn cần thời gian thật có giới hạn.
10. Thiết lập release evidence cho các ca thử và hoàn thành bài thực hành có tự đối chiếu.

## 2. Thế nào là test độc lập thời gian thật và thứ tự chạy?

Một test logic nên trả cùng **verdict** khi đầu vào, dependencies giả lập và thứ tự sự kiện **đã chủ động lựa chọn** giống nhau, bất kể:
- laptop chạy hôm nay hay tháng sau;
- time zone của runner là UTC hay Asia/Ho_Chi_Minh;
- test `A` được gọi trước hay sau test `B`;
- Gradle/Xcode chạy các suite theo thứ tự khác;
- CPU của CI nhanh/chậm hoặc có animation;
- mock server được khởi tạo ở một process khác;
- scheduler thực có thể đổi luồng callback.

### 2.1. Hai dạng độc lập cần tách

| Đặc tính | Yêu cầu | Ví dụ đúng |
| --- | --- | --- |
| **Time-independent** | Clock/delay/expiration có input chủ động; không phải chạy “đúng 10:03 thực tế” | Test TTL 180s bằng clock fixed ở `T0+179/180` |
| **Test-order-independent** | Mỗi test có setup, teardown và fixture scope riêng; verdict không phụ thuộc bài test trước | Test B không thấy đơn A ngay cả khi test A vừa tạo dữ liệu |
| **Event-order-aware** | Nếu nghiệp vụ phụ thuộc thứ tự callback, test vẫn **phải thử các thứ tự xác định** | Callback A cũ đến sau khi B login phải bị chặn |
| **Schedule-controlled** | Async tasks/delays có scheduler kiểm soát hoặc test đợi event thật | Kotlin `runTest`, Swift injected delay |
| **External-condition-bound** | Test tích hợp máy thật không thể hoàn toàn deterministic, nhưng có setup/observability | WorkManager cuối cùng sync, không assert dispatch sau chính xác 5s |

**Không nên hiểu “không phụ thuộc thứ tự chạy” là mọi phép biến đổi nghiệp vụ giao hoán.** Ví dụ `createOrder` trước `deleteOrder` khác `deleteOrder` trước `createOrder`; một test đúng vẫn cần sắp xếp **bước Given → When → Then**. Điều cần loại bỏ là **test case B không chạy được nếu test case A chưa khởi tạo singleton/DB cho B**.

### 2.2. Định luật thực hành

> Cùng fixture + cùng các sự kiện được lập lịch + cùng chính sách + cùng build ⇒ cùng kết quả kỳ vọng. Những thứ khác phải được **cố định, cô lập hoặc đo rõ là yếu tố integration**.

Không cần giả vờ một bài test trên điện thoại thật có thể điều khiển radio, pin và OS scheduler tuyệt đối. Phần deterministic áp dụng chủ yếu cho **unit và component/integration với fake dependencies**; test môi trường thật cần đo theo contract.

## 3. Bốn loại thời gian thường bị trộn nhầm

| Loại | Ví dụ Kotlin | Ví dụ Swift | Dùng cho | Điều phải tránh |
| --- | --- | --- | --- | --- |
| **Wall clock (absolute instant)** | `java.time.Clock` / `Instant` | `Date` / nguồn `now` inject | TTL/expiry/server timestamp, audit | `System.currentTimeMillis()` rải rác trong domain |
| **Calendar time** | `ZoneId`, `ZonedDateTime`, `LocalDate` | `Calendar`, `TimeZone`, `DateComponents` | “9 giờ sáng theo vùng”, kết thúc ngày/tháng | Cộng 24h thay “ngày lịch” |
| **Monotonic elapsed time** | `SystemClock.elapsedRealtime()` trên Android | `ContinuousClock`/`SuspendingClock` theo mục đích | Timeout/duration trong phiên chạy | Dùng wall clock cho elapsed khi người dùng đổi giờ |
| **Scheduler / virtual time** | `TestCoroutineScheduler` + dispatcher | Controlled test delay/clock port | Chạy callback/retry tại thời điểm ảo | Nhầm sleep ảo với đồng hồ hệ thống được mock |

**Time zone không biến một `Instant` thành thời điểm khác.** `2026-12-15T03:00:00Z` là cùng một instant được hiển thị thành 10:00 ở Asia/Ho_Chi_Minh. **Duration 180 giây** khác “ba phút theo một lịch có DST”. Khi kiểm tra TTL tính theo duration, dùng instant/duration; khi kiểm tra lịch mở cửa/nhắc việc mỗi sáng, dùng calendar/timezone và test DST.

### 3.1. Wall clock có thể nhảy

Thời gian đồng hồ hệ thống thay đổi khi:
- người dùng sửa giờ thủ công;
- NTP đồng bộ/chỉnh thời gian;
- server và client lệch thời gian;
- thay timezone làm thay cách format/parse giờ địa phương (không làm đổi instant);
- đổi giờ mùa hè (DST) ở các múi giờ có áp dụng.

Nếu test đo **“đã trôi bao lâu?”** bằng `Date()` trước/sau thao tác, hệ thống chỉnh giờ giữa lúc thao tác có thể làm duration âm. Với timeout trong process, dùng **monotonic clock**. Với expiration dữ liệu lưu qua khởi động lại, cần thiết kế **server timestamps/absolute instant** và quy tắc xử lý clock skew rõ.

### 3.2. Monotonic không phải timestamp lưu DB

Một mốc `elapsedRealtime()` có gốc tham chiếu theo boot và **không phù hợp để đồng bộ giữa thiết bị/qua reboot**. Không ghi giá trị monotonic vào record server dưới tên `expiresAtUtc`. Với iOS, `ContinuousClock` và `SuspendingClock` có hành vi khác nhau khi máy ngủ; chọn theo nhu cầu đo khoảng thời gian, không coi mọi clock là một.

## 4. Nguồn không xác định: xác định điểm cắt phụ thuộc

~~~mermaid
flowchart TD
  A["Domain policy: TTL/retry/session state"]
  B["Injected WallClock"]
  C["Injected DelayScheduler"]
  D["Repository / file / DB ports"]
  E["Injected IDs & random seed"]
  F["Network / service ports"]
  G["Production adapters: OS clock, dispatchers, Room, URLSession"]
  H["Test adapters: fixed clock, virtual scheduler, in-memory DB, fake server"]
  A --> B
  A --> C
  A --> D
  A --> E
  A --> F
  B --> G
  C --> G
  D --> G
  F --> G
  B --> H
  C --> H
  D --> H
  F --> H
  E --> H
~~~

**Ý chính:** khi logic cần `now`, `delay`, random ID, network, DB hoặc current account, hãy truyền dependency có vòng đời rõ. Production adapter gọi API thật; test adapter điều khiển inputs. Nếu trong unit test bạn phải patch đồng hồ toàn OS hoặc chờ 180 giây thật mới kiểm được TTL, thiết kế domain có dấu hiệu khó kiểm thử.

### 4.1. Một số phụ thuộc ẩn ngoài đồng hồ

- `UUID.randomUUID()` tạo ID khác mỗi run, làm snapshot/dedup assertions không ổn định.
- `Random.Default` không truyền seed, làm thứ tự và value khác.
- Mutable `object SessionManager.currentUser` hoặc Swift `static var currentAccount` tồn tại xuyên test.
- Shared Room/DataStore/UserDefaults/Keychain giữa các test dù test đặt tên “unit”.
- HTTP server/sandbox có dữ liệu tích lũy; auto increment ID/ngày thay đổi.
- `Dispatchers.IO`, `Task.detached` hoặc thread executor khó điều khiển.
- OS locale/timezone mặc định, calendar cấu hình máy khác nhau.
- Firebase/Push/WorkManager/BGTaskScheduler không hứa lịch cố định.
- Thứ tự trả về của HashMap/Set/SQL query không có `ORDER BY`.
- Không dọn background jobs/URLSession transfers sau teardown.

**Test phải kiểm tra hành vi đã đặc tả, không khóa vào thứ tự vốn không có guarantee** (ví dụ thứ tự các keys map hoặc thời điểm notification mạng thật tới).

## 5. Thiết kế contract clock: tách “bây giờ” và “chờ”

Một interface `Clock.now()` để kiểm expiration **không** tự làm coroutine delay chạy nhanh. Ngược lại, TestDispatcher advance thời gian ảo **không** thay đổi `Instant.now()` trong logic nếu clock không được inject.

| Domain requirement | Dependency | Test điều khiển |
| --- | --- | --- |
| TTL cache chính xác 180s | `WallClock.nowInstant()` | Fixed/offset instant |
| Login OTP hết hạn sau 5 phút theo server | Trusted/server timestamp + skew policy | Chỉ định server time/response |
| HTTP request timeout trong cùng process | Monotonic timer/scheduler | Virtual scheduler |
| Retry sau backoff 1s/2s | Injected `pause(delay)` | TestScheduler advance |
| Debounce tìm kiếm 300ms | Coroutine scheduler / injected delay | Advance 299ms, rồi 1ms |
| Lịch nhắc việc 09:00 mỗi ngày | Calendar + timezone + scheduler | Chọn DST/nonexistent/ambiguous time |
| File upload chạy khi có mạng | OS scheduler constraints | Integration events + invariant, không đòi đúng giây |
| Session A→B callback cũ | Session epoch/account key | Control callback order, không sleep |
| Tạo ID operation | Injectable factory/sequence | Cố định `op-73` |
| Mua hàng/cấp quyền | Verified store event + backend ledger | Fake store/server events có thứ tự |

### 5.1. Ba sự thật cần ghi trong lesson/test

1. **Absolute instant**: dữ liệu được lưu vào lúc nào, theo UTC.
2. **Eventual ordering**: những sự kiện đã diễn ra theo thứ tự gì (do fake scheduler/callback buffer điều khiển).
3. **State ownership**: quyền/kho dữ liệu thuộc account/tenant nào và có được reset giữa test không.

Một test cache chỉ fake wall clock mà để repository singleton từ test trước sống lại vẫn không deterministic. Một test account chỉ reset DB mà để background callback thực chạy sau teardown vẫn có race. Hai nhóm vấn đề phải giải quyết cùng nhau.

## 6. Kiểm thử TTL cache tại ranh giới, không sleep 180 giây

Giả định Delivery lưu cache đơn của A lúc `T0 = 2026-12-15T03:00:00Z`, TTL **180s**. Business rule: **fresh khi** \(0 \le now - savedAt < 180s\); **stale** khi elapsed ≥180s, nếu timestamp ở tương lai hoặc metadata lỗi cũng coi cần refresh. Thời gian giả định này phục vụ tính toán, không là policy toàn ứng dụng.

| Thời gian test | Elapsed theo T0 | Kết quả kỳ vọng |
| --- | ---: | --- |
| `T0` | 0s | Fresh |
| `T0+179s` | 179s | Fresh |
| `T0+179.999s` | 179,999s | Fresh |
| `T0+180s` | 180s | **Stale** |
| `T0+181s` | 181s | Stale |
| `T0−1s` (clock rollback) | −1s | **Stale** theo policy bảo thủ |
| `savedAt=null` | — | Stale |
| `TTL=0` | 0s | Stale ngay |
| `TTL<0` | — | Configuration error; fail fast |

Lưu ý **cache stale không đồng nghĩa phải xóa UI**. Khi offline, app có thể hiển thị nội dung cũ cùng nhãn “dữ liệu chưa cập nhật”, nhưng không cho người dùng thực hiện thao tác server nhạy cảm dựa chỉ vào dữ liệu cũ. Test UI offline và test policy TTL là **hai tầng khác nhau**.

### 6.1. Tránh fake thời gian bằng cách sửa timestamp của bản ghi thật

Một phản ví dụ là thay `cachedAt` trong DB production-like rồi giả rằng app chạy 180s. Nó có thể kiểm pure TTL policy, nhưng không chứng minh scheduler refresh/backoff được gọi đúng. Nên tách test:
- **pure policy:** given `savedAt` và `now` -> stale/fresh;
- **repository:** port cache đọc metadata và quyết định refresh với injected clock;
- **scheduler:** delayed refresh/retry với virtual scheduler;
- **device integration:** OS thực và network thật theo điều kiện, chấp nhận dispatch không định giờ tuyệt đối.

## 7. Kotlin: dùng `java.time.Clock` kiểm absolute instant

Đoạn Kotlin thuần có thể chạy trong unit module Android sử dụng `java.time`. Khi app hỗ trợ Android API thấp, cần cấu hình **core library desugaring** theo API/Gradle setup nếu dùng các `java.time` APIs không sẵn trên phiên bản OS tương ứng; JUnit JVM unit test không tự chứng minh Android runtime thấp.

~~~kotlin
import java.time.Clock
import java.time.Duration
import java.time.Instant

data class CacheStamp(
    val savedAt: Instant?,
    val sourceRevision: Long
)

class CacheFreshnessPolicy(
    private val clock: Clock,
    private val ttl: Duration = Duration.ofSeconds(180)
) {
    init {
        require(!ttl.isNegative) { "TTL must not be negative" }
    }

    fun isFresh(stamp: CacheStamp): Boolean {
        val saved = stamp.savedAt ?: return false
        val now = clock.instant()
        val age = Duration.between(saved, now)

        // Conservative when device clock moves backward.
        return !age.isNegative && age < ttl
    }
}
~~~

**Vì sao dùng strict `age < ttl`?** Chính sách “hết hạn đúng 180s” yêu cầu `age=180` được coi stale, không phải đến 181s. Đừng chuyển `Duration` sang Int seconds rồi so `<=180` — thao tác làm tròn có thể biến 180,9s thành 180 và cấp quyền “fresh” quá thời điểm giới hạn.

### 7.1. JUnit kiểm boundaries bằng fixed Clock

~~~kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.Clock
import java.time.Duration
import java.time.Instant
import java.time.ZoneOffset

class CacheFreshnessPolicyTest {
    private val t0 =
        Instant.parse("2026-12-15T03:00:00Z")
    private val cached = CacheStamp(t0, sourceRevision = 7L)

    private fun at(instant: Instant): CacheFreshnessPolicy {
        return CacheFreshnessPolicy(
            Clock.fixed(instant, ZoneOffset.UTC),
            ttl = Duration.ofSeconds(180)
        )
    }

    @Test fun freshAtStartAndJustBeforeExpiry() {
        assertTrue(at(t0).isFresh(cached))
        assertTrue(at(t0.plusSeconds(179)).isFresh(cached))
        assertTrue(at(t0.plusMillis(179_999)).isFresh(cached))
    }

    @Test fun staleExactlyAtExpiry() {
        assertFalse(at(t0.plusSeconds(180)).isFresh(cached))
    }

    @Test fun staleAfterExpiry() {
        assertFalse(at(t0.plusSeconds(181)).isFresh(cached))
    }

    @Test fun clockRollbackIsNotTreatedAsFresh() {
        assertFalse(at(t0.minusSeconds(1)).isFresh(cached))
    }

    @Test fun missingTimestampIsStale() {
        assertFalse(
            at(t0).isFresh(CacheStamp(null, sourceRevision = 0))
        )
    }

    @Test fun zeroTtlIsImmediatelyStale() {
        val policy = CacheFreshnessPolicy(
            Clock.fixed(t0, ZoneOffset.UTC),
            Duration.ZERO
        )
        assertFalse(policy.isFresh(cached))
    }

    @Test(expected = IllegalArgumentException::class)
    fun negativeTtlIsRejected() {
        CacheFreshnessPolicy(
            Clock.fixed(t0, ZoneOffset.UTC),
            Duration.ofSeconds(-1)
        )
    }
}
~~~

Không có `Thread.sleep`, không cần test chạy đúng 10:00. Những phép thử này cho cùng kết quả vào bất kỳ ngày/múi giờ nào nếu `Instant.parse` và timezone được khai báo rõ. Code minh họa chính sách và có thể cần import dependency JUnit theo project; **không gọi Android OS**.

## 8. Phân biệt UTC instant với timezone và lịch theo ngày

Cùng một instant có thể format khác nhau, nhưng kết quả business cần xác định rõ:
- TTL **180 giây**: dựa vào `Instant`/`Duration`, không bị ảnh hưởng timezone.
- “Nhắc lúc 09:00 mỗi ngày trong vùng của user”: dùng `LocalTime`, `ZoneId`/`Calendar`, có chính sách giờ không tồn tại/trùng ở DST.
- “Expires at end of month”: dùng lịch/tháng theo timezone business, không phải `30 * 24h`.
- “Server lease expires at 10:03Z”: client clock có thể lệch; nên kiểm server source hoặc skew policy.

### 8.1. Ví dụ DST phải test bằng ngày/vùng cố định

Lấy múi giờ `America/New_York` khi chuyển sang giờ mùa hè (ví dụ năm 2026). Ngày `2026-03-08` có giờ địa phương từ 02:00 đến 02:59 không tồn tại ở New York khi đồng hồ nhảy. Một lịch “nhắc lúc 02:30 mỗi ngày” cần quyết định rõ: chuyển sang giờ hợp lệ kế tiếp, bỏ qua ngày, hay theo rule khác. Nếu test đơn giản lấy `LocalDateTime.now()` trên máy ở Việt Nam rồi chờ tới 02:30, nó không thể kiểm đúng DST.

Ví dụ Kotlin diễn giải khoảng lịch (không cần đợi thật):

~~~kotlin
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId

val ny = ZoneId.of("America/New_York")
val local = LocalDate.of(2026, 3, 8)
    .atTime(LocalTime.of(2, 30))
val resolved = local.atZone(ny)

// Java time gap resolution thường đẩy sang giờ hợp lệ.
// Đây là một lựa chọn API; sản phẩm phải chọn policy
// và test expected instant/timezone cụ thể.
~~~

**Không chuyển một `LocalDateTime` không có timezone thành UTC bằng cách tự thêm chữ Z**. Nếu người dùng chỉnh timezone, một “09:00 mỗi ngày theo nơi đang ở” có nghĩa khác “09:00 cố định tại văn phòng Hà Nội”; test phải định danh yêu cầu.

## 9. Đầu ra ngẫu nhiên và định danh: seed có kiểm soát nhưng không tạo false guarantee

Bên cạnh clock, test hay không ổn định vì random/UUID:
- `UUID.randomUUID()` khiến bản ghi tạo ra có key khác, snapshot/expected JSON thay đổi.
- Data generators sinh số lượng/giá trị không cố định, làm trang phân trang khác.
- Hash iteration order/SQL `SELECT` không `ORDER BY` không có thứ tự xác định.
- Network test chạy song song dùng cùng auto-increment sequence/id namespace.

Một lựa chọn tốt là **truyền ID factory** trong domain, dùng fake sequence khi test; đồng thời **assert properties thay vì hardcode thứ tự** khi thứ tự không là yêu cầu.

~~~kotlin
interface OperationIds {
    fun next(): String
}

class SequenceOperationIds(
    private val values: Iterator<String>
) : OperationIds {
    override fun next(): String {
        require(values.hasNext()) { "No more fixture IDs" }
        return values.next()
    }
}

data class UploadCommand(
    val operationId: String,
    val ownerAccount: String,
    val orderId: Long
)

fun createUpload(
    ids: OperationIds,
    ownerAccount: String,
    orderId: Long
): UploadCommand {
    require(ownerAccount.isNotBlank())
    return UploadCommand(
        operationId = ids.next(),
        ownerAccount = ownerAccount,
        orderId = orderId
    )
}

// Fixture:
// val ids = SequenceOperationIds(listOf("op-73").iterator())
// createUpload(ids, "A", 73L) -> operationId == "op-73"
~~~

**Đừng** dùng ID cố định `op-73` cho **mọi test chạy song song cùng backend**, vì lại tạo xung đột fixture. Trong một test replay **cùng nghiệp vụ**, phải giữ same operationId; giữa **hai tests độc lập**, cần namespace riêng/ID deterministically derived from runId + testId.

## 10. Kotlin Coroutines Test: `runTest` không làm mọi thứ tự động deterministic

`kotlinx-coroutines-test` cung cấp `runTest`, `TestScope`, `TestCoroutineScheduler` và các `TestDispatcher` để điều khiển coroutine do test quản lý. Theo tài liệu Android chính thức, `runTest` mặc định sử dụng cơ chế scheduling kiểu `StandardTestDispatcher`: các coroutine con có thể **được xếp hàng** và không chạy ngay đến khi test yield/advance time. Đây là điểm rất dễ khiến assertion thực hiện trước side effect mong muốn.

### 10.1. Những hàm cần phân biệt

| API | Ý nghĩa trong test | Khi dùng |
| --- | --- | --- |
| `runTest { ... }` | Tạo test scope, scheduler và quản lý hoàn tất coroutine test | Mỗi test coroutine có controlled scope |
| `StandardTestDispatcher(testScheduler)` | Queue coroutine, không tự chạy ngay | Test thứ tự/resume/race bằng chủ động advance |
| `UnconfinedTestDispatcher(testScheduler)` | Khởi động coroutine eagerly đến suspension đầu | Test logic đơn giản, **không giả lập scheduling production** |
| `runCurrent()` | Thực thi work được schedule tại virtual time **hiện tại** | Sau `launch/async` khi muốn quan sát pha hiện tại |
| `advanceTimeBy(999)` | Tiến virtual clock, thực thi work trước mốc mới | Kiểm boundary không trigger sớm |
| `advanceTimeBy(1); runCurrent()` | Thực thi work đúng tại mốc mới | Bắt sự kiện phát ở thời hạn |
| `advanceUntilIdle()` | Chạy các tasks đã lập lịch cho tới khi không còn scheduled work có thể thực hiện | Unit test finite tasks, **tránh infinite repeat** |
| `backgroundScope` | Chứa các job nền bị hủy khi test kết thúc | Long-lived collectors trong test |
| `TestCoroutineScheduler` | Nguồn virtual time dùng chung các TestDispatchers | **Tất cả dispatchers trong một test phải chia sẻ scheduler** |

Cảnh báo quan trọng: `advanceUntilIdle()` không nên dùng khi app tạo **vòng lặp retry vô hạn**, hoặc khi test chưa mock service sẽ kích hoạt tasks không ngừng. `runTest` cũng không tự chuyển `Dispatchers.IO`, `GlobalScope`, thread pool tùy ý, Android Handler hoặc HTTP socket thật sang scheduler ảo. Những dependency đó phải được inject/fake hoặc kiểm ở tầng integration.

### 10.2. Một lỗi mẫu và cách sửa

~~~kotlin
// Ví dụ minh họa; không chạy đoạn BAD trong release suite.
@Test
fun badTest() = runTest {
    val events = mutableListOf<String>()
    launch { events += "loaded" }
    assertEquals(listOf("loaded"), events)
    // Có thể FAIL: coroutine được queue nhưng chưa chạy.
}
~~~

~~~kotlin
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(kotlinx.coroutines.ExperimentalCoroutinesApi::class)
class ScheduledLaunchTest {
    @Test fun childRunsWhenSchedulerIsAdvanced() = runTest {
        val events = mutableListOf<String>()

        launch { events += "loaded" }
        assertEquals(emptyList<String>(), events)

        runCurrent()
        assertEquals(listOf("loaded"), events)
    }
}
~~~

Việc sau `launch` không có event **trước `runCurrent()`** là behavior của test scheduler trong ví dụ, không phải guarantee mọi coroutine production luôn như vậy. Test nên assert **state transitions** được định nghĩa, không assert vô tình vào thứ tự CPU thực.

## 11. Kotlin retry: kiểm 999 ms + 1 ms mà không ngủ thật

Một upload thất bại tạm thời cần retry sau **1.000 ms** theo policy giả định. Domain nhận `suspend (Long) -> Unit` làm delay port và gateway để tránh phụ thuộc network.

~~~kotlin
interface ReceiptGateway {
    suspend fun send(operationId: String): String
}

class TransientUploadFailure : RuntimeException()

suspend fun submitWithOneRetry(
    gateway: ReceiptGateway,
    operationId: String,
    pauseMillis: suspend (Long) -> Unit
): String {
    require(operationId.isNotBlank())

    return try {
        gateway.send(operationId)
    } catch (error: TransientUploadFailure) {
        pauseMillis(1_000)
        gateway.send(operationId) // REUSE same operationId
    }
}
~~~

**Chỉ retry lỗi transport được phân loại tạm thời**. Không bắt mọi `Exception` rồi retry, đặc biệt `CancellationException` sau logout, 401/403 unauthorized hoặc HTTP 400 invalid payload. Code minh họa một lần retry, không bao gồm backoff jitter, token refresh hay outbox transaction thực.

### 11.1. Kiểm thử với virtual scheduler

~~~kotlin
import kotlinx.coroutines.async
import kotlinx.coroutines.delay
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(kotlinx.coroutines.ExperimentalCoroutinesApi::class)
class RetryTimeTest {
    @Test
    fun retriesExactlyAtVirtualDeadline() = runTest {
        val calls = mutableListOf<String>()
        var attempts = 0

        val gateway = object : ReceiptGateway {
            override suspend fun send(
                operationId: String
            ): String {
                calls += operationId
                attempts++
                if (attempts == 1) {
                    throw TransientUploadFailure()
                }
                return "BB-73"
            }
        }

        val result = async {
            submitWithOneRetry(
                gateway = gateway,
                operationId = "op-73",
                pauseMillis = { millis -> delay(millis) }
            )
        }

        // Chạy coroutine đầu tiên, bắt lỗi, đăng ký delay.
        runCurrent()
        assertEquals(listOf("op-73"), calls)

        // 999 ms virtual: chưa retry.
        advanceTimeBy(999)
        runCurrent()
        assertEquals(1, calls.size)

        // Mốc đúng 1000 ms: retry bằng cùng id.
        advanceTimeBy(1)
        runCurrent()
        assertEquals(listOf("op-73", "op-73"), calls)
        assertEquals("BB-73", result.await())
    }
}
~~~

**Kỳ vọng:** lần gọi 1 ở t=0, không có lần gọi 2 ở t=999, lần gọi 2 tại t=1000. Test chạy nhanh dù policy đợi 1 giây vì delay nằm trong scheduler test. **Backend receipt uniqueness là một obligation khác:** request cùng `op-73` phải có idempotent server handling. Đây chỉ là test **client retries same ID**, không chứng minh DB server thực có đúng một `BB-73`.

### 11.2. Vì sao `advanceTimeBy` khác `advanceUntilIdle`?

Nếu viết `advanceUntilIdle(); assertEquals(2, calls.size)`, bạn chỉ biết “cuối cùng retry đã chạy”; test đó **không bảo vệ ranh giới 999/1000 ms**. Một bug retry ở 100 ms có thể vẫn cho cùng kết quả cuối. Khi policy có deadline, hãy đo **đúng trước ranh giới, đúng tại ranh giới và sau ranh giới**, rồi kiểm side effects/operation IDs.

## 12. Nhiều TestDispatchers phải dùng cùng scheduler

Một test có repository chạy trên `Dispatchers.Default`/`IO` do class tự khởi tạo có thể chạy trên thread thật, trong khi test dùng `runTest` cho caller. Khi CPU/CI khác nhau, callback có thể đến sau assertion.

### 12.1. Inject dispatcher vào component

~~~kotlin
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.withContext

class CacheReader(
    private val repository: CacheRepository,
    private val ioDispatcher: CoroutineDispatcher
) {
    suspend fun loadIds(accountId: String): List<Long> {
        return withContext(ioDispatcher) {
            repository.orderIds(accountId)
        }
    }
}

interface CacheRepository {
    suspend fun orderIds(accountId: String): List<Long>
}
~~~

~~~kotlin
import kotlinx.coroutines.async
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test

@OptIn(kotlinx.coroutines.ExperimentalCoroutinesApi::class)
class CacheReaderTest {
    @Test fun twoDispatchersShareVirtualClock() = runTest {
        val io = StandardTestDispatcher(testScheduler)
        val repository = object : CacheRepository {
            override suspend fun orderIds(
                accountId: String
            ): List<Long> {
                check(accountId == "A")
                return listOf(73L)
            }
        }

        val reader = CacheReader(repository, io)
        val loaded = async { reader.loadIds("A") }

        runCurrent() // chạy caller và IO trên cùng scheduler
        assertEquals(listOf(73L), loaded.await())
    }
}
~~~

**Bất biến:** cả scheduler của test và dispatcher IO injected sử dụng `testScheduler` cùng một instance. Đừng tạo `StandardTestDispatcher()` một cách độc lập ở mỗi dependency rồi mong `runCurrent()` trên test điều khiển tất cả. Với Room thật/native DB, test này phải được thay bằng repository integration và test dispatcher không đủ để fake I/O vốn diễn ra ngoài coroutine.

### 12.2. Những lỗi setup hay gặp

- Tạo `TestDispatcher` **trước** khi thay Main theo rule ở một số test setup, khiến scheduler khác runTest.
- Gọi `Dispatchers.setMain` trong test rồi quên `resetMain`, ảnh hưởng test sau.
- Dùng nhiều `TestScope` độc lập, mỗi cái có scheduler riêng nhưng assertion chỉ advance một cái.
- Có `viewModelScope` khởi chạy trên Main mà test không thay Main trên JVM.
- Tạo `GlobalScope.launch` trong class under test: task sống quá lifetime test.
- Dùng `Thread.sleep` trong suspend function; virtual scheduler không skip được ngủ blocking thread.
- Unit test tạo HTTP/SQLite/Looper thật mà không kiểm chờ/future completion.
- Worker có repeat interval vô hạn, `advanceUntilIdle()` bị kẹt hoặc vượt timeout.

## 13. JUnit `MainDispatcherRule` đúng vòng đời để không “nhiễm” test tiếp theo

Với Android JVM unit tests về ViewModel/`Dispatchers.Main`, có thể dùng rule đặt Main TestDispatcher trong `starting` và khôi phục `resetMain` trong `finished`. Cấu trúc minh họa:

~~~kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import org.junit.rules.TestWatcher
import org.junit.runner.Description

@OptIn(ExperimentalCoroutinesApi::class)
class MainDispatcherRule(
    val dispatcher: TestDispatcher = StandardTestDispatcher()
) : TestWatcher() {
    override fun starting(description: Description) {
        Dispatchers.setMain(dispatcher)
    }

    override fun finished(description: Description) {
        Dispatchers.resetMain()
    }
}
~~~

~~~kotlin
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class MainDispatcherRuleTest {
    @get:Rule val mainRule = MainDispatcherRule()

    @Test fun runTestUsesReplacedMainScheduler() = runTest {
        // runTest tạo scope liên quan tới Main test scheduler
        // khi Main đã được set trước, nếu setup đúng.
        val io = StandardTestDispatcher(testScheduler)
        assertEquals(mainRule.dispatcher.scheduler, io.scheduler)
    }
}
~~~

Trong project thực cần import `StandardTestDispatcher` và JUnit dependency đầy đủ; snippet rule là pattern phổ biến, nhưng **không copy nguyên xi vào multi-module test setup có nhiều test frameworks mà chưa kiểm lifecycle**. Tránh dùng một singleton `MainDispatcherRule` chia sẻ giữa classes chạy song song; phải có rule riêng per test class/instance. Nếu một test dùng Android instrumented runner có Main Looper thật, cách thay `Dispatchers.Main` có điều kiện khác JVM local tests.

### 13.1. Một correction về test scope

`runTest` sử dụng `TestCoroutineScheduler` và theo dõi coroutine được khởi tạo trong đúng scope/dispatcher. Nếu test launch một endless collector:
- dùng `backgroundScope.launch { flow.collect(...) }` để test có thể kết thúc;
- nếu vẫn yêu cầu collector nhận event trước assertion, dùng `runCurrent()`/yield đúng thời điểm;
- tránh để collector liên tục enqueue work vô hạn khi `advanceUntilIdle()`;
- cleanup fake server/callback observers ở `finally` hoặc teardown.

Thứ tự cleanup phải có nghĩa: **cancel scopes trước khi xóa fixtures** để callback cũ không tái ghi DB vừa reset.

## 14. Debounce, timeout và retry khác nhau về oracle

Cả ba đều sử dụng thời gian nhưng **điều phải assert khác nhau**:

| Cơ chế | Dữ kiện cố định | Oracle |
| --- | --- | --- |
| Debounce 300ms | User gõ `a` ở t0, `ab` ở t100 | Chỉ tìm `ab` khi kể từ ký tự cuối trôi đủ 300ms |
| Timeout 2s | Start request t0, không có response | Cancel/báo timeout tại ngưỡng được định nghĩa |
| Retry 1s | Attempt1 gặp 503 transient ở t0 | Attempt2 với cùng key tại t1000 |
| Exponential backoff | 1s→2s→4s (fixture) | Mỗi lần retry đúng schedule, có cap/stop |
| TTL 180s | Cache savedAt t0 | Fresh trước t180, stale tại t180 |
| Session token expiry | exp do server xác thực | Không phát request unauthorized sau expiry/epoch switch |

**Không được viết một test duy nhất “sau 10 giây đã có kết quả” cho mọi cơ chế.** Test đó không bảo vệ debounce không gọi sớm, timeout không nổ trước hạn, hay retry không bắn nhiều requests.

### 14.1. Kotlin debounce với Flow — ứng dụng dùng virtual time

~~~kotlin
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class DebounceTest {
    @Test fun lastQueryEmitsOnlyAfter300ms() = runTest {
        val inputs = MutableSharedFlow<String>(
            extraBufferCapacity = 2
        )
        val result = async {
            inputs.debounce(300).first()
        }

        runCurrent() // đảm bảo collector đã subscribe
        assertTrue(inputs.tryEmit("a"))
        runCurrent()

        advanceTimeBy(100)
        runCurrent()
        assertTrue(inputs.tryEmit("ab"))
        runCurrent()

        advanceTimeBy(299)
        runCurrent()
        assertFalse(result.isCompleted)

        advanceTimeBy(1)
        runCurrent()
        assertTrue(result.isCompleted)
        assertEquals("ab", result.await())
    }
}
~~~

**Ràng buộc giả định:** flow collector đã bắt đầu trước `tryEmit`; `MutableSharedFlow` không replay giá trị trước subscribe. `debounce(300)` sẽ phát value cuối sau thời gian yên lặng; boundary `299/300` được kiểm trong cùng test scheduler. Đây là unit test về scheduler/Flow behavior, **không** chứng minh API search hay UI keyboard hoạt động đúng trong instrumentation.

### 14.2. Tránh dữ liệu bị sắp lại ngoài domain

Nếu một HTTP search API trả response `a` sau response `ab`, debounce đúng vẫn có thể hiển thị kết quả cũ nếu UI không có **generation/cancellation guard**. Cần test riêng:
1. Query1 `a` được gửi và response bị giữ.
2. Query2 `ab` được gửi sau debounce, response2 về trước.
3. UI hiển thị kết quả `ab`.
4. Response1 về sau; UI vẫn là `ab`.

**Thứ tự callback được cố ý điều khiển** là dữ kiện trong test; **thứ tự chạy giữa test A và test B** phải độc lập.

## 15. Swift: truy cập thời gian qua protocol, không gọi `Date()` ở mọi lớp

Trong Swift/Foundation, `Date()` đại diện một instant gần với wall clock. Để test expiry/cache, dùng một abstraction nhỏ để fake giờ hiện tại. **Không cần dùng Swift Clock protocol quá phức tạp** nếu chỉ so sánh absolute timestamps; protocol riêng cho `now() -> Date` có thể đủ và dễ đọc.

~~~swift
import Foundation

protocol WallTimeProvider: Sendable {
    func now() -> Date
}

struct SystemWallTime: WallTimeProvider {
    func now() -> Date { Date() }
}

struct FixedWallTime: WallTimeProvider {
    let instant: Date
    func now() -> Date { instant }
}

struct CacheTimestamp {
    let savedAt: Date?
}

struct CachePolicy<C: WallTimeProvider> {
    let clock: C
    let ttl: TimeInterval

    init(clock: C, ttl: TimeInterval = 180) {
        precondition(ttl >= 0, "TTL cannot be negative")
        self.clock = clock
        self.ttl = ttl
    }

    func isFresh(_ entry: CacheTimestamp) -> Bool {
        guard let saved = entry.savedAt else { return false }
        let age = clock.now().timeIntervalSince(saved)
        return age >= 0 && age < ttl
    }
}
~~~

**Một điểm cần lưu ý:** `TimeInterval` là giây dạng `Double`. Không dùng equality chính xác cho phép tính thời gian bị biến đổi nhiều lần; dùng timestamp cố định và kiểm ở boundary phù hợp. Khi yêu cầu phải chính xác đến milliseconds, có thể dùng integer epoch milliseconds hoặc clock instant/duration type theo contract, tránh làm tròn vô ý.

### 15.1. XCTest kiểm 179/180 giây và rollback

~~~swift
import Foundation
import XCTest

final class CachePolicyTests: XCTestCase {
    private let t0 = Date(
        timeIntervalSince1970: 1_000
    )

    private func policy(at seconds: TimeInterval)
        -> CachePolicy<FixedWallTime> {
        CachePolicy(
            clock: FixedWallTime(
                instant: t0.addingTimeInterval(seconds)
            ),
            ttl: 180
        )
    }

    func testBeforeDeadlineIsFresh() {
        let entry = CacheTimestamp(savedAt: t0)
        XCTAssertTrue(policy(at: 0).isFresh(entry))
        XCTAssertTrue(policy(at: 179).isFresh(entry))
        XCTAssertTrue(policy(at: 179.5).isFresh(entry))
    }

    func testExactExpiryAndRollbackAreStale() {
        let entry = CacheTimestamp(savedAt: t0)
        XCTAssertFalse(policy(at: 180).isFresh(entry))
        XCTAssertFalse(policy(at: 181).isFresh(entry))
        XCTAssertFalse(policy(at: -1).isFresh(entry))
    }

    func testMissingTimestampIsStale() {
        XCTAssertFalse(
            policy(at: 0).isFresh(
                CacheTimestamp(savedAt: nil)
            )
        )
    }
}
~~~

Không cần `sleep(180)` hoặc chạy đúng ngày `2026-12-15`. Test trên iPhone Simulator/macOS CI không bị ảnh hưởng theo timezone của runner. Swift `Date` lưu absolute time, còn `Calendar`/`TimeZone` phục vụ logic ngày theo lịch — phải được inject riêng nếu domain cần tính “ngày mai lúc 9 giờ”.

## 16. Swift Scheduling: fake delay thay `Task.sleep` trong unit test

Swift hiện có `Clock` protocol, `ContinuousClock` và `SuspendingClock`; chúng phù hợp các phép đo elapsed/sleep trong production với semantics khác nhau. Khi test **business retry policy**, một port `pause` đơn giản giúp chạy ngay mà vẫn assert delay được yêu cầu. **Fake delay trả về lập tức không kiểm tra thứ tự mốc 999/1000 ms**, vì vậy dùng nó để test “đã yêu cầu delay 1s” — nếu muốn boundary scheduling cần controlled test clock/continuations.

### 16.1. Swift domain với delay injection

~~~swift
import Foundation

enum UploadError: Error {
    case temporary
    case unauthorized
}

struct RetryPorts {
    var send: (String) async throws -> String
    var pause: (TimeInterval) async throws -> Void
}

func sendOnceAndRetry(
    operationId: String,
    ports: RetryPorts
) async throws -> String {
    precondition(!operationId.isEmpty)

    do {
        return try await ports.send(operationId)
    } catch UploadError.temporary {
        try await ports.pause(1.0)
        return try await ports.send(operationId)
    }
}
~~~

### 16.2. XCTest actor fake: ghi calls và delay yêu cầu

~~~swift
import Foundation
import XCTest

actor RetrySpy {
    private(set) var operationIds: [String] = []
    private(set) var requestedDelays: [TimeInterval] = []
    private var attempts = 0

    func send(id: String) async throws -> String {
        operationIds.append(id)
        attempts += 1
        if attempts == 1 {
            throw UploadError.temporary
        }
        return "BB-73"
    }

    func pause(seconds: TimeInterval) {
        requestedDelays.append(seconds)
        // Không sleep thật: verify policy, không timing.
    }

    func snapshot() -> ([String], [TimeInterval]) {
        (operationIds, requestedDelays)
    }
}

final class RetrySpyTests: XCTestCase {
    func testRetryKeepsIdAndRequestsOneSecond() async throws {
        let spy = RetrySpy()

        let ports = RetryPorts(
            send: { id in try await spy.send(id: id) },
            pause: { seconds in
                await spy.pause(seconds: seconds)
            }
        )

        let receipt = try await sendOnceAndRetry(
            operationId: "op-73",
            ports: ports
        )
        let (ids, delays) = await spy.snapshot()

        XCTAssertEqual(receipt, "BB-73")
        XCTAssertEqual(ids, ["op-73", "op-73"])
        XCTAssertEqual(delays, [1.0])
    }
}
~~~

Đây là test **thời lượng yêu cầu và ID retry**, không phải “test sleep 1s đã trôi”. Nó có tính deterministic vì mọi calls tuần tự qua cùng actor; không có OS timer/network. Để test **deadline** trong Swift, có thể dùng controlled Clock test double (thực hiện `Clock` theo SDK cụ thể) hoặc timer scheduler port với pending continuations, rồi advance chủ động; xem mục 17.

### 16.3. Những nguồn timing khác phải kiểm

- `Task.detached` chạy ngoài lifecycle của ViewModel/SwiftUI view, dễ để test kết thúc khi task còn chạy.
- Timer/`DispatchQueue.asyncAfter` ở adapter không nhận scheduler/queue fake.
- Actor isolation đảm bảo state không bị race dữ liệu, **nhưng thứ tự scheduling giữa các task độc lập vẫn không bảo đảm**.
- `Task.sleep` có duration thực (nếu dùng system clock) làm suite phụ thuộc tải CI.
- UI animation/URLSession callback không được fake bằng việc chỉ cố định `Date()`.
- App UIKit/SwiftUI có thể cần `@MainActor` để mutate UI; test cần await đúng actor/task completion, không dùng “đợi nửa giây” làm barrier.

## 17. Swift Testing: tests song song theo mặc định và giới hạn `.serialized`

Theo tài liệu chính thức Apple, **Swift Testing** mặc định chạy tests song song theo task groups trong cùng process, và parameterized cases có thể chạy song song. Đây là điều tốt để phát hiện shared state và rút ngắn CI, nhưng dễ làm lộ test độc lập không đúng nếu cùng sửa `static var`, `UserDefaults.standard` hoặc file `tmp/data.json`. **XCTest truyền thống** có behavior/scheduling khác và có tùy chọn parallel test execution ở Xcode; không suy mọi XCTest luôn song song hay luôn tuần tự.

### 17.1. Ví dụ sai với static shared state

~~~swift
import Testing

enum FakeSession {
    static var currentAccount = ""
}

@Test func testA() {
    FakeSession.currentAccount = "A"
    #expect(FakeSession.currentAccount == "A")
}

@Test func testB() {
    FakeSession.currentAccount = "B"
    #expect(FakeSession.currentAccount == "B")
}

// Sai thiết kế nếu chạy song song: hai tests ghi chung global.
// Với Swift strict concurrency còn có thể bị compiler cảnh báo
// nonisolated mutable global state; không dùng pattern này.
~~~

### 17.2. Đúng hơn: mỗi test một fixture riêng

~~~swift
import Testing

struct SessionFixture {
    var currentAccount: String
}

@Test func independentA() {
    var fixture = SessionFixture(currentAccount: "")
    fixture.currentAccount = "A"
    #expect(fixture.currentAccount == "A")
}

@Test func independentB() {
    var fixture = SessionFixture(currentAccount: "")
    fixture.currentAccount = "B"
    #expect(fixture.currentAccount == "B")
}
~~~

**Không mặc định dùng `@Suite(.serialized)` để che mọi global-state bug.** Apple cung cấp `.serialized` cho suite/parameterized test, nhưng theo docs trait này **chỉ serialize bên trong phạm vi đó**, không khóa các test suites không liên quan. Nếu shared resource nằm ngoài suite, vẫn có thể tranh chấp. Ưu tiên tạo per-test fixtures, namespaced files/DB, actor isolation và clear dependency lifecycle. Chỉ serialize những test **bắt buộc** dùng resource độc quyền (ví dụ một thiết bị BLE vật lý), kèm lý do.

### 17.3. Ví dụ `.serialized` chỉ là fallback có chủ đích

~~~swift
import Testing

@Suite(.serialized)
struct ExclusiveHardwareTests {
    @Test func testDeviceConnectionA() async throws {
        // One physical accessory: acquire/reset/release explicitly.
    }

    @Test func testDeviceConnectionB() async throws {
        // Still isolate fixtures and release accessory.
    }
}
~~~

Ngay cả khi serialized, **không bảo đảm test A chạy trước B**; chỉ đảm bảo **không chạy đồng thời** trong suite. Test B vẫn phải chuẩn bị đủ Given của chính nó. Nếu cần kiểm business flow `connect → send → disconnect` theo thứ tự, viết **một test scenario** chứa đủ ba bước, không biến thành ba test methods nối tiếp nhau.

## 18. Test-order independence: mỗi test tự chuẩn bị Given/When/Then

Hai test được xem là **không phụ thuộc thứ tự chạy** khi thay đổi thứ tự **không làm thay đổi verdict** hoặc dữ kiện business của từng test, với điều kiện mỗi test tự chuẩn bị đầy đủ fixture. Ví dụ:
- `testA_canReadOrder73`: đăng nhập A, seed đơn 73 thuộc A và assert A thấy 73.
- `testB_cannotReadOrder73`: đăng nhập B, seed đơn 73 của A và assert B bị từ chối.

**Cả hai phải tự seed** dữ liệu và account. Không được viết B dựa vào việc test A vừa tạo order 73. Nếu nghiệp vụ cần thử hành trình **A logout → B login → callback A tới**, hãy viết **một scenario có đủ ba bước**, không chia thành ba test methods cần chạy liên tiếp.

### 18.1. BAD: phụ thuộc test chạy trước

~~~kotlin
// ANTI-PATTERN — không áp dụng cho test suite thật.
object SharedFixture {
    var activeAccount: String? = null
    val loadedOrders = mutableListOf<Long>()
}

@Test fun test01_prepareA() {
    SharedFixture.activeAccount = "A"
    SharedFixture.loadedOrders.add(73L)
}

@Test fun test02_verifyA() {
    // Sai: test02 chỉ pass nếu test01 chạy trước.
    assertEquals("A", SharedFixture.activeAccount)
    assertTrue(73L in SharedFixture.loadedOrders)
}
~~~

JUnit không bảo đảm mọi IDE, Gradle, shard hoặc runner sắp test methods theo thứ tự có nghĩa nghiệp vụ. Đặt tên `01/02` hay cưỡng ép runner chạy tuần tự chỉ che dependency, không sửa nó.

### 18.2. GOOD: per-test instance, một scenario để thử chuyển account

~~~kotlin
data class OrderFixture(
    var activeAccount: String,
    val ordersByOwner: Map<String, List<Long>>
) {
    fun visibleOrders(): List<Long> =
        ordersByOwner[activeAccount].orEmpty()
}

class OwnerIsolationUnitTest {
    private fun newFixture(account: String) = OrderFixture(
        activeAccount = account,
        ordersByOwner = mapOf(
            "A" to listOf(73L),
            "B" to listOf(91L)
        )
    )

    @Test fun accountASeesOnly73() {
        val fixture = newFixture("A")
        assertEquals(listOf(73L), fixture.visibleOrders())
    }

    @Test fun accountBSeesOnly91() {
        val fixture = newFixture("B")
        assertEquals(listOf(91L), fixture.visibleOrders())
    }

    @Test fun explicitAccountSwitchRecomputesVisibility() {
        val fixture = newFixture("A")
        assertEquals(listOf(73L), fixture.visibleOrders())

        fixture.activeAccount = "B"
        assertEquals(listOf(91L), fixture.visibleOrders())
    }
}
~~~

Đây là **unit fake in-memory**, chưa chứng minh backend 403, SQLite data isolation hoặc Android WorkManager callback. Nó chỉ minh họa đúng boundary: mỗi test method tự tạo state; **thứ tự event** trong test chuyển tài khoản là một phần Given/When riêng.

## 19. Fixture lifecycle: độc lập từ clock đến file và account

Một context test được tạo/thu hồi theo vòng đời:

~~~text
TestCase ID:
  setup ->
    fixed UTC wall clock
    virtual scheduler riêng trong test
    independent account SessionStore
    independent repository + HTTP fake
    unique DB/file directory
    deterministic fixture record IDs
    injected random seed/ID factory
    tracked jobs and observers
  Given -> When -> Then
  teardown ->
    cancel test-owned jobs
    await cleanup completion where needed
    close DB/file/network handles
    remove test-owned files
    release resources and verify no leaks
~~~

**Setup chuẩn hóa điểm xuất phát; teardown không để tài nguyên/task lọt sang test kế tiếp.** Thứ tự cleanup quan trọng: cancel coroutine và observers trước khi xóa cache/DB để callback cũ không tái tạo dữ liệu sau khi xóa.

### 19.1. Namespace cho backend integration tests

Trong **một test idempotency**, ba attempts của cùng `op-73` phải giữ **cùng operation ID** để server tạo tối đa một `BB-73`. Nhưng hai CI shards độc lập cùng gửi `op-73` lên staging DB có thể xung đột; hãy cấp `testNamespace` riêng, như `rc2-shard4-dt31`, rồi trong test dùng key `rc2-shard4-dt31/op-73`. Tất cả retries **trong test đó** dùng cùng key; giữa hai tests là namespace khác. Nếu production contract không cho tiền tố, tách tenant/schema staging hoặc test account thay vì làm sai format nghiệp vụ.

### 19.2. ID unique để cô lập resource khác nội dung random khó replay

Dùng UUID cho **temporary directory** để hai test không đè file vẫn hợp lý, nếu test không assert chính UUID ấy. Random data có thể dùng **fixed seed** và log seed khi fail; đừng dùng UUID không seed làm giá trị expected trong snapshot. Test không được phụ thuộc danh sách key trả về từ map nếu API không bảo đảm thứ tự; khi cần newest-first, query phải có `ORDER BY`.

## 20. Android Room/SQLite: dữ liệu và transaction trong phạm vi mỗi test

Một test ghi đơn 73 vào DB rồi test khác mong DB trống sẽ đỏ tùy thứ tự nếu dùng chung DB file. Có ba tầng cần tách:

- **Pure repository**: fake map riêng mỗi test.
- **Room integration**: in-memory DB hoặc file temp riêng; create/close trong lifecycle của test.
- **App/OS integration**: Room thật cộng auth/cache scopes, migration, outbox, process death, WorkManager.

### 20.1. Pattern Room setup/teardown (minh họa)

~~~kotlin
import android.content.Context
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import kotlinx.coroutines.test.runTest
import org.junit.After
import org.junit.Before
import org.junit.Test
import org.junit.Assert.assertEquals

// AppDatabase, OrderDao, OrderEntity là type của dự án.
// Đây là mẫu, cần khai báo Room entities/DAO thực khi dùng.
class OrderDaoIsolationTest {
    private lateinit var db: AppDatabase

    @Before fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()
        db = Room.inMemoryDatabaseBuilder(
            context, AppDatabase::class.java
        ).build()
    }

    @After fun tearDown() {
        db.close()
    }

    @Test fun accountBQueryExcludesAOrders() = runTest {
        db.orderDao().insert(
            OrderEntity(id = 73L, ownerAccount = "A")
        )
        db.orderDao().insert(
            OrderEntity(id = 91L, ownerAccount = "B")
        )
        val ids = db.orderDao().findByOwner("B")
            .map { it.id }.sorted()
        assertEquals(listOf(91L), ids)
    }
}
~~~

`inMemoryDatabaseBuilder` giúp DB riêng từng test khi tạo/close đúng. Nhưng test in-memory **không kiểm migration** giữa các schema versions; muốn kiểm migration cần database file test riêng và dữ liệu schema cũ. DB engine/transaction threads thực không nhất thiết được virtual scheduler điều khiển; nếu có I/O thật, integration test phải chờ completion đúng API, không cưỡng ép bằng `advanceUntilIdle` rồi khẳng định OS đã commit.

### 20.2. Nếu UI có yêu cầu thứ tự, SQL phải có tie-breaker

~~~sql
-- WRONG: không bảo đảm thứ tự trả về.
SELECT id, saved_at
FROM cached_orders
WHERE owner_account = :account_id;

-- BETTER: order rõ cả khi timestamp trùng nhau.
SELECT id, saved_at
FROM cached_orders
WHERE owner_account = :account_id
ORDER BY saved_at DESC, id ASC;
~~~

Clock cố định có thể làm nhiều bản ghi **cùng saved_at**, nên sort theo timestamp mà thiếu ID tie-break vẫn có thể không deterministic. Nếu domain **không quan tâm thứ tự**, assert tập hợp/sort trong test thay vì ép vào insertion order vốn không được bảo đảm.

## 21. Android Preferences, DataStore, WorkManager và singleton

Những trạng thái dễ rò giữa tests:
- `DataStore`/`SharedPreferences` lưu feature flag hoặc account ID.
- Room/file cache, outbox, ảnh staged chưa xóa.
- `WorkManager` unique jobs đang chờ network và retries.
- `Activity/ViewModel/SavedStateHandle` hoặc service singleton sống lâu.
- OS notification/permission/photo picker state.
- Fake HTTP server, observers, coroutine scopes chưa cancel.

### 21.1. Checklist lifecycle để tránh test contamination

1. Hủy test-owned tasks/observers/WorkManager jobs và **await cleanup** nếu asynchronous.
2. Close DB/DataStore/streams theo API phiên bản đang dùng.
3. Xóa **đúng test-owned directory**; không xóa data của shard khác.
4. Reset test-only dependency container hoặc tạo instance mới per test.
5. Dọn permission/test account state theo OS test harness, tránh dùng account thật.
6. Log teardown errors thay vì nuốt rồi làm test sau đỏ không rõ nguyên nhân.
7. Không tạo hai DataStore instances không đúng contract trỏ cùng file.
8. Đặc biệt: **không xóa DB giữa hai bước A logout và B login của cùng user-flow test**, nếu app thực không có hành vi xóa đó; làm vậy che bug rò dữ liệu thật.

Unit tests có thể mock WorkManager scheduling/constraints bằng port, nhưng kiểm OS background/Doze/quota thực cần device integration và **không hứa job chạy sau đúng 5 giây**. Cố định clock domain không đồng nghĩa OS scheduler chịu điều khiển.

## 22. iOS XCTest: reset file, UserDefaults, Keychain và Scene đúng phạm vi

Swift unit tests có thể dùng in-memory fake, nhưng iOS integration tests dễ bị lẫn dữ liệu vì `UserDefaults.standard`, Keychain, App Groups và background URLSession có thể sống lâu hơn một test method. Việc uninstall app **không phải phương pháp bảo đảm xóa mọi Keychain item** trong mọi test setup. Cần cấp scope riêng và dọn đúng dữ liệu test sở hữu.

| Resource | Nguồn phụ thuộc thứ tự | Giải pháp |
| --- | --- | --- |
| `UserDefaults.standard` | Test A đổi feature flag, test B đọc lại | Fake store hoặc `UserDefaults(suiteName:)` riêng |
| Keychain | Credential tồn tại sau clean app data/reinstall | Test-only service/account prefix và cleanup có kiểm |
| `FileManager.default.temporaryDirectory` | Hai tests ghi `proof.jpg` cùng path | UUID subdirectory per test |
| App Group container | Nhiều extension/targets cùng dùng | Isolated test namespace, explicit cleanup |
| Background URLSession | Callback tới sau test teardown | Cancel/reconcile test-owned task và owner epoch |
| Multi-scene iPadOS | Singleton account shared giữa scenes | Scenario cho scene/account riêng, actor/session rules |
| Swift Testing suites | Parallel tests có thể dùng cùng globals | Per-test fixture, tránh mutable shared static |
| XCTest runner | Simulator reset/relaunch khác physical | Record app/container/OS state thật |

### 22.1. XCTest temporary directory riêng từng method

~~~swift
import Foundation
import XCTest

final class ProofFileFixtureTests: XCTestCase {
    private var root: URL!

    override func setUpWithError() throws {
        try super.setUpWithError()
        root = FileManager.default.temporaryDirectory
            .appendingPathComponent(
                UUID().uuidString, isDirectory: true
            )
        try FileManager.default.createDirectory(
            at: root,
            withIntermediateDirectories: true
        )
    }

    override func tearDownWithError() throws {
        defer { root = nil }
        if let root {
            try FileManager.default.removeItem(at: root)
        }
        try super.tearDownWithError()
    }

    func testDataStaysInsideOwnTemporaryDirectory() throws {
        let file = root.appendingPathComponent("proof-test.bin")
        let bytes = Data(repeating: 0xAB, count: 4)
        try bytes.write(to: file, options: .atomic)

        XCTAssertEqual(try Data(contentsOf: file), bytes)
    }
}
~~~

UUID chỉ để **cách ly path** nên không ảnh hưởng kết quả expected. Test này dùng 4 byte để minh họa filesystem, **không phải proof 18 MiB thật**. Với test checksum 18 MiB, tạo synthetic bytes theo policy, tránh log ảnh khách thật hoặc đưa tệp PII vào artifacts.

### 22.2. Khác biệt lifecycle XCTest và Swift Testing

- XCTest chạy `setUp/tearDown` theo lifecycle của `XCTestCase` và test method, gồm async variants theo API.
- Swift Testing thường tạo **suite instance mới cho từng instance test function**; **các tests có thể song song** theo docs Apple.
- `@Suite(.serialized)` không biến tests thành một timeline có thứ tự xác định, và không serialize toàn bộ app/CI hay unrelated suites.
- Test framework có thể chạy XCTest và Swift Testing cùng project; cần kiểm **global resources** giữa frameworks.
- Kiểm behavior thật với Test Plans random Execution Order, independent/sandboxed test data và đúng devices.

## 23. Đảo thứ tự, random execution, parallel sharding để phát hiện state leak

Một suite có thể xanh hàng nghìn lượt vì runner **luôn gọi A trước B**, nhưng chạy riêng B sẽ đỏ. Do đó cần bài kiểm đặc biệt để phá giả định thứ tự mà vẫn lưu seed/đường đi tái hiện.

| Chế độ | Kiểm điều gì? | Kỳ vọng |
| --- | --- | --- |
| **Isolated test B** | B có đủ setup không? | PASS không cần A |
| **A→B** | A để lại dữ liệu gì? | B vẫn PASS sau cleanup đúng |
| **B→A** | Có giả định A luôn chạy đầu? | A vẫn PASS |
| **Random order (fixed seed)** | State leak phụ thuộc hoán vị | Có thể replay chính thứ tự FAIL |
| **Parallel execution** | Hai tests tranh file/DB/test account | Không dùng chung resource ID ngoài ý muốn |
| **Same process, intentional leak test** | Static/singleton/memoization còn state? | Phát hiện leak trong test harness |
| **Separate process** | Có dependency trên process-local singleton? | So sánh với same-process |
| **Release build integration** | Những callback task/OS thật có owner đúng? | Không mất/rò data dù scheduler khác |

Xcode Test Plans cho phép đổi **Execution Order** giữa alphabetical/random. Trong CI Android, runner/sharding/Gradle hoặc test orchestrator có thể đổi thứ tự tùy setup; đừng giả một flag tồn tại trong mọi plugin version. Quan trọng là **lưu thứ tự thực, seed và test revision** để tái hiện.

### 23.1. Không nhầm test-order với event-order

**Test B phụ thuộc test A để seed data là lỗi test.** Nhưng **sự kiện A logout rồi B login** có thứ tự nghiệp vụ, nên một test duy nhất phải chứa timeline đó. Khi kiểm networking response out of order, phải cố ý đưa ra cả `R1→R2` và `R2→R1`, mỗi case tự tạo repository sạch. Đổi thứ tự test methods không tự giúp bạn thử đủ callback permutations.

### 23.2. Property-based kiểm invariants với seed có thể replay

Dùng seed cố định khi cần replay và ghi seed khi phát hiện FAIL. Assertions nên dựa trên invariant:
- Danh sách đơn B không chứa đơn A=73.
- Mỗi operation key được backend commit tối đa một lần.
- TTL ở 179,999s fresh, tại 180s stale (theo policy).
- Mọi response mang session epoch cũ bị bỏ khỏi UI.
- Danh sách có thứ tự được xác định bằng version + tie-break; không theo hash iteration.
- Resource cleanup sau test trả file handle/DB và không làm mất state của shard khác.

**Một seed PASS không chứng minh mọi seed PASS.** Property tests có thể sinh nhiều seeds/inputs, nhưng phải log seed và dữ kiện fail để replay. Không sinh random input có chứa dữ liệu người dùng thật.

## 24. Event order có chủ đích: kiểm callback cũ không overwrite snapshot mới

Ví dụ A xem danh sách đơn. Response `R2` có revision 8 và đơn 73,74; `R1` là response cũ revision 7. R2 có thể đến trước R1 do mạng. UI phải **giữ revision mới**. Khi A logout, B login epoch 8, callback owner A epoch 7 phải bị từ chối khỏi B.

### 24.1. Reducer thuần cho revision và account

~~~kotlin
data class OrderSnapshot(
    val owner: String,
    val revision: Long,
    val ids: List<Long>
)

data class SessionIdentity(
    val account: String,
    val epoch: Long
)

class SnapshotReducer(
    private val session: SessionIdentity
) {
    private var current = OrderSnapshot(
        owner = session.account,
        revision = -1,
        ids = emptyList()
    )

    fun apply(
        callbackEpoch: Long,
        incoming: OrderSnapshot
    ): Boolean {
        if (incoming.owner != session.account) return false
        if (callbackEpoch != session.epoch) return false
        if (incoming.revision < current.revision) return false
        current = incoming
        return true
    }

    fun read(): OrderSnapshot = current
}
~~~

### 24.2. JUnit: hai event orders, mỗi test có reducer mới

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SnapshotReducerTest {
    private val session = SessionIdentity("A", 7)
    private val old = OrderSnapshot("A", 7, listOf(73L))
    private val newer = OrderSnapshot(
        "A", 8, listOf(73L, 74L)
    )

    @Test fun oldThenNewEndsAtRevision8() {
        val reducer = SnapshotReducer(session)
        assertTrue(reducer.apply(7, old))
        assertTrue(reducer.apply(7, newer))
        assertEquals(8L, reducer.read().revision)
    }

    @Test fun newThenOldStillEndsAtRevision8() {
        val reducer = SnapshotReducer(session)
        assertTrue(reducer.apply(7, newer))
        assertFalse(reducer.apply(7, old))
        assertEquals(8L, reducer.read().revision)
        assertEquals(listOf(73L, 74L), reducer.read().ids)
    }

    @Test fun resultOfAIsRejectedWhenActiveSessionIsB() {
        val reducer = SnapshotReducer(
            SessionIdentity("B", 8)
        )
        assertFalse(reducer.apply(7, newer))
        assertEquals(emptyList<Long>(), reducer.read().ids)
    }
}
~~~

**Giới hạn:** reducer đơn giản chấp nhận equal revision (ví dụ một server update cùng revision nhưng payload khác). Backend cần quy ước version **duy nhất/máy chủ** hoặc thêm request generation/session fence để xử lý equal revision ambiguity. Test này kiểm logic nhận callback, **không chứng minh** backend 403 hay Room/URLSession isolation; cần integration test riêng.

### 24.3. Kiểm hai callback cùng một virtual time

Khi fake scheduler có R1 và R2 cùng queued time, hãy chủ động deliver:
1. R2 (revision 8) trước, assert current revision 8;
2. R1 (revision 7) sau, assert no change;
3. đổi sang test **mới** với reducer sạch và deliver R1 trước R2, assert 8 cuối;
4. thêm scenario B active, callback A cũ đến, assert no UI leak.

Đây là **event-order testing có chủ đích**. Không dùng `sleep(random)` để “hy vọng” lịch thuận nghịch và không lẫn với yêu cầu **test-order-independent**.

## 25. Khi hai tests chạy song song: phân biệt fixture race và app race

### 25.1. Fixture collision — lỗi tổ chức test

Hai CI shards cùng dùng `/tmp/proof-73.jpg`, database `delivery-test.db` và operation `op-73`. Test1 dọn file trong teardown khi Test2 đang đọc. Test2 FAIL; nguyên nhân có thể là **fixture isolation** chứ chưa đủ bằng chứng app sai. Sửa bằng separate temp directories/DB/account/namespace và cleanup chỉ những gì test sở hữu.

### 25.2. Product race — lỗi nghiệp vụ thật

Trong **một user journey A→logout→B**, background callback của A (epoch7) đến sau B login (epoch8); UI B hiển thị `proof-73` hoặc backend dùng token B xử lý operation A. Đó là **lỗi data isolation nghiêm trọng**, dù chỉ xảy ra một lần. Không được sửa test bằng cách xóa DB giữa logout/login nếu app không thực hiện việc này trong thực tế.

### 25.3. Khi bắt buộc serialize hardware resource

Máy Bluetooth/NFC chuyên dụng hoặc một thiết bị camera thật có thể cần lock:
- Acquire/release bằng resource coordinator, có timeout và owner.
- Test không lấy được lock báo BLOCKED/INFRA, không giả PASS.
- Không dựa vào test A “chạy trước” để giữ thiết bị sẵn cho B.
- Nếu suite Swift Testing dùng `.serialized`, vẫn phải giải quyết tranh chấp với unrelated suites/resources.
- File/DB fixtures vẫn riêng ngay cả khi hardware phải serial.
- Sau crash có lease/recovery, tránh lock giữ vĩnh viễn.
- Giữ test unit/domain song song mặc định để sớm phát hiện state sharing sai.

### 25.4. Điều cần ghi khi phát hiện order-dependent failure

Lưu app/test revision, OS/device/runner, execution order, random seed, shard, namespace DB/file, account/epoch, virtual scheduler time, API response release order, expected/observed và test cleanup results. Nếu có retry, **giữ cả first failure và attempts sau**, không chỉ last green. Không đưa access token, email, ảnh khách thật hoặc receipt nhạy cảm lên log public.

## 26. CI/release pipeline: deterministic core và kiểm chứng thực tế là hai lớp khác nhau

Một chiến lược đáng tin cậy không cố dùng một loại test để kiểm tất cả:

| Tầng | Chạy khi nào? | Clock và state | Loại bằng chứng |
| --- | --- | --- | --- |
| **Pure domain/JVM/Swift unit** | Mỗi PR, chạy nhanh | Fixed clock, test scheduler, per-test fixture | TTL, retry, validation, session/epoch, reducer |
| **Repository/DB component** | PR hoặc daily | Fixed clock, isolated Room/SwiftData/Core Data DB | Query, transaction, migration, cache TTL/persistence |
| **Backend contract** | PR/daily trên staging isolated | Server time do test harness kiểm, namespace riêng | Auth, idempotency, duplicate requests, permission 403 |
| **Android UI instrumentation** | Daily/pre-release | Controlled data/permission, OS clock không sửa tùy tiện | Compose/View lifecycle, notifications, actual Room |
| **iOS XCTest/XCUITest** | Daily/pre-release | Mock launch env, independent user defaults/files | SwiftUI/UIKit, scene lifecycle, accessibility |
| **Background/OS physical** | Pre-release/risk triggered | OS/real elapsed, device/transport state ghi đầy đủ | Process death, WorkManager/BGTaskScheduler, camera |
| **Random test order/parallel stress** | Nightly, sau thay DI/DB | Fixed shuffle seed, isolated fixtures | Test-order/parallel leakage |
| **Post-release monitoring** | Canary/rollout | Real clock/prod, privacy-safe telemetry | Cạnh OS/OEM chưa thấy ở lab |

### 26.1. Gate quan trọng hơn số test xanh

- **P0:** B không thấy đơn/ảnh A, không upload bằng token sai account, backend một receipt cho `op-73`, không mất file staged trên điều kiện OS/app được cam kết. Nếu invariant sai trong bất kỳ execution đáng tin nào, **NO_GO** cho đến khi fix/verify.
- **P1:** TTL boundary, retry/backoff, cache scope, migration, cancellation, UI recovery và SDK integration theo profile yêu cầu.
- **P2:** Snapshot/secondary locales có thể waiver có hạn nếu product policy cho phép, không áp dụng cho privacy/data-loss.
- **Nghĩa vụ chưa chạy (NOT_RUN/BLOCKED)** không phải PASS. JUnit/Swift tests xanh không chứng minh physical camera/OS background.
- **Flaky:** chạy lại pass không xóa lần fail; giữ full history, điều tra nguyên nhân trước khi đóng gate.
- **Signed release candidate:** kết quả debug/rc1 không mặc nhiên là rc2; cần liên kết build, OS, device và fixture rõ.
- **Các code snippet trong bài chưa được compile/chạy trên dự án thực**; đưa vào app cần dependency/imports/project types và kiểm thử theo toolchain.

### 26.2. Execution manifest giúp replay

~~~json
{
  "testId": "DT-40",
  "runId": "fixture-rc2-15dec",
  "appBuild": "rc2",
  "testBuild": "example-test-revision",
  "platform": "android",
  "profile": "A-36P",
  "osApi": 36,
  "clock": {
    "wallInstant": "2026-12-15T03:00:00Z",
    "schedulerStartMillis": 0
  },
  "order": {
    "seed": 314159,
    "testCasePosition": 7,
    "networkResponseOrder": ["R2", "R1"]
  },
  "scope": {
    "fixtureNamespace": "rc2-DT40",
    "account": "B",
    "sessionEpoch": 8
  },
  "expected": "reject old owner A callback",
  "outcome": "NOT_RUN",
  "evidenceRef": null
}
~~~

**JSON là manifest giả định, không phải test execution thực tế.** Khi chạy CI phải thay `NOT_RUN` bằng verdict có evidence; log app/test SHA và device actual OS. `clock.wallInstant` là test fake trong unit/component; trên device OS thật chỉ ghi time source/config chứ không khẳng định có thể override toàn bộ hệ thống. Không đưa credentials/tokens/ảnh thật vào logs.

### 26.3. Runbook khi test chỉ đỏ sau một test khác

1. Lưu **first failure**, run ID, test execution order, random seed, app/test SHA, temp DB/file namespace, OS.
2. Chạy test bị fail **một mình với fixture sạch**.
3. Chạy test A trước B, sau đó B trước A; ghi kết quả đầy đủ.
4. Chạy song song với namespace riêng và với cố tình shared namespace (ở môi trường test) để xác nhận loại leak.
5. Kiểm fake clock/dispatcher có dùng một scheduler không, có uncontrolled background task không.
6. Kiểm SQLite/Keychain/Preferences/files/global state/observers có cleanup đúng không.
7. Nếu business scenario A→B thật sai, mở **product privacy bug**, đừng chỉ thay test setup.
8. Thêm test deterministic cho nguyên nhân và chạy lại trên môi trường/profile đã fail.
9. Giữ cả retries và final fix verification, không chỉ last-green.
10. Ghi rõ owner và phương thức hồi phục nếu test bắt buộc không có thiết bị phù hợp.

## 27. Ma trận 48 ca kiểm thử thời gian ảo và độc lập thứ tự

Các ca dưới đây **độc lập**, trừ khi mô tả dòng timeline trong một ca. Fixture dùng `T0=2026-12-15T03:00:00Z` (10:00 GMT+7), TTL cache 180s, retry 1000ms, debounce 300ms, A→đơn 73, B→đơn 91; `op-73` phải có tối đa một receipt `BB-73`. Mỗi dòng là **điều kiện/kỳ vọng cần được chạy**, không phải bằng chứng đã PASS.

| ID | Điều kiện/đầu vào độc lập | Expected và mục tiêu |
| --- | --- | --- |
| **DT-01** | Cache savedAt=T0, clock=T0 | Fresh |
| **DT-02** | Cache savedAt=T0, clock=T0+179s | Fresh |
| **DT-03** | Cache savedAt=T0, clock=T0+179.999s | Fresh; chưa làm tròn thành 180 |
| **DT-04** | Cache savedAt=T0, clock=T0+180s | **Stale đúng boundary** |
| **DT-05** | Cache savedAt=T0, clock=T0+181s | Stale |
| **DT-06** | Clock bị chỉnh lùi T0−1s | Stale theo policy bảo thủ |
| **DT-07** | Cache metadata savedAt=null | Stale, không crash |
| **DT-08** | TTL = 0s | Stale ngay |
| **DT-09** | TTL < 0s | Reject config, không chạy sleep |
| **DT-10** | Same UTC instant ở vi-VN và en-US | Instant bằng nhau, chỉ display format khác |
| **DT-11** | 2026-03-08 02:30 New York (DST gap) | Xác định policy calendar, không parse thành UTC tùy ý |
| **DT-12** | Đo elapsed qua chỉnh wall clock | Dùng monotonic/time port, không duration âm |
| **DT-13** | Kotlin `runTest`: launched coroutine chưa yield | Assert pre-run queue, sau `runCurrent` mới có event |
| **DT-14** | Kotlin retry delay 1000ms: virtual t=999ms | Chưa gọi lần 2 |
| **DT-15** | Kotlin retry delay 1000ms: virtual t=1000ms | Gọi lần 2 với **cùng op-73** |
| **DT-16** | Coroutine IO dùng TestDispatcher khác scheduler | Setup invalid; inject cùng TestCoroutineScheduler |
| **DT-17** | `MainDispatcherRule` sau test | `Dispatchers.resetMain`, không ảnh hưởng test kế |
| **DT-18** | Endless collector trong test | Quản bằng `backgroundScope`/cancel, suite kết thúc |
| **DT-19** | Debounce query `a` t0, `ab` t100, virtual t399 | Chưa emit `ab` |
| **DT-20** | Debounce cùng dữ liệu ở t400 | Emit **một `ab`** |
| **DT-21** | API response R2 mới về trước R1 cũ | Giữ revision 8, không overwrite bằng 7 |
| **DT-22** | API response R1 cũ về trước R2 mới | Cuối cùng revision 8 |
| **DT-23** | Kotlin retry gặp auth 403 hoặc cancellation | Không retry như transient 503 |
| **DT-24** | Android WorkManager không dispatch trong 5s offline | Không assert cố định thời gian; outbox vẫn bền |
| **DT-25** | Swift FixedWallTime T0+179s | Fresh không cần `Task.sleep` |
| **DT-26** | Swift FixedWallTime T0+180s | Stale đúng boundary |
| **DT-27** | Swift rollback T0−1s | Stale |
| **DT-28** | Swift injected pause (1.0s) trả ngay trong test | Assert delay được yêu cầu 1s, không claim timing thật |
| **DT-29** | Swift actor spy nhận transient fail rồi retry | Operation IDs đều `op-73` |
| **DT-30** | Swift Testing A/B chạy parallel, mỗi test có instance fixture | Cả hai PASS, không shared state |
| **DT-31** | Swift Testing `.serialized` suite chứa hai test | Không chạy đồng thời, **không giả thứ tự A trước B** |
| **DT-32** | XCTest test A và B dùng temp directories khác nhau | Teardown A không xóa file B |
| **DT-33** | Keychain credentials từ suite cũ còn | Isolate test service/account; không dùng production key |
| **DT-34** | UserDefaults flag test A thay, test B đọc | B dùng suite/fake riêng và có Given rõ |
| **DT-35** | iPadOS nhiều scenes callback A tới khi B active | Không hiển thị payload A cho B |
| **DT-36** | Swift Test Plans đổi order alphabetical→random | Tests vẫn tự setup và có verdict giống nhau |
| **DT-37** | JVM test B chạy riêng không có test A | B vẫn seed dữ liệu cần và PASS |
| **DT-38** | JVM test B→A thay vì A→B | Verdict của từng test không đổi |
| **DT-39** | Room in-memory DB per test chứa A73/B91 | B query chỉ đơn 91 |
| **DT-40** | Callback owner A epoch7 tới khi B epoch8 | Reject stale owner/epoch |
| **DT-41** | Backend retry cùng op-73 ba lần | **Chỉ một** BB-73, theo DB idempotency |
| **DT-42** | Hai CI shards dùng chung op-73 trên staging | Phát hiện fixture collision, tách namespace |
| **DT-43** | Hai bản ghi có cùng savedAt và query no ORDER BY | Không assert insertion order; sửa query/tie-break |
| **DT-44** | SDK/OS time fake nhưng real HTTP thread chưa kiểm soát | Unit test boundary sai; fake HTTP hoặc integration waits |
| **DT-45** | Test file 18 MiB chạy trên temp path test riêng | Size/checksum đúng, không đụng file tenant khác |
| **DT-46** | A logout→B login trong **một test** | Không xóa state bằng test setup giữa hai bước; assert isolation |
| **DT-47** | Test build từ rc1 còn PASS, rc2 mới build | Không dùng evidence rc1 chứng minh rc2 |
| **DT-48** | Test order seed314159 tạo FAIL, replay seed đó | Tái hiện/fix nguyên nhân; không che bằng run lần 2 xanh |

### 27.1. Trục test nào cần thiết bị thật?

- DT-01–09, DT-13–23, DT-25–29 có thể kiểm bằng **unit fakes**; không cần đợi thời gian thật.
- DT-39 là Room integration test; cần Android instrumentation/Room test environment phù hợp.
- DT-35 và DT-46 nên có **app/OS-level integration tests** trên iPad/iPhone/Android nếu sản phẩm hỗ trợ scene/account switch.
- DT-24 về WorkManager và DT-45 về file/low storage phải có tầng physical cho OS semantics nếu release gate yêu cầu.
- DT-41 là **backend contract/integration** với DB unique constraints; Kotlin retry test ở DT-15 không thay thế.
- DT-48 cần CI recorded seed/order/first failure; tự phát biểu “replay được” không phải evidence.

### 27.2. Case nào có thể xem là lỗi app, không chỉ test setup?

Nếu B thấy ảnh A (DT-35/40/46), đó là **privacy product defect** nếu tái hiện trong valid app scenario; không được sửa test bằng cleanup trước B. Nếu backend ghi hai receipts cho same operation ID (DT-41), đó là **backend/business logic defect**, dù có thể xảy ra do network retry timing. Ngược lại, DT-42 hai tests tranh staging namespace hoặc DT-32 dùng chung file temp là **test infrastructure/fixture defect** nếu bản thân sản phẩm giữ đúng contract. Phân biệt bằng server log + correct owner + independent fixtures, không suy từ việc CI thỉnh thoảng đỏ.

### 27.3. Không dùng “expected” trong bảng làm giả kết quả PASS

Mỗi execution cần ghi profile, OS, app/test SHA, fake clock instant, scheduler state, test order/seed, test namespace, Given, observed, verdict PASS/FAIL/BLOCKED và bằng chứng. Nếu chưa chạy, ghi `NOT_RUN`; nếu không có device/fixture, `BLOCKED`. Bài này **biên soạn tài liệu**; không tuyên bố đã compile Kotlin/Swift hay thực thi 48 ca trên thiết bị.

## 28. Bài thực hành: viết test không phụ thuộc đồng hồ hoặc thứ tự cho Delivery

### 28.1. Bộ dữ kiện thống nhất của bài

Giả định ứng dụng Delivery có các thành phần sau:

| Thành phần | Dữ kiện giả định | Cách dùng |
| --- | --- | --- |
| Module | `MOBILE_APPLICATION_DEVELOPMENT` | Android/iOS, logic/data/lifecycle |
| Chapter | `Kiểm thử logic và dữ liệu` | Kiểm thử deterministic domain và data |
| Cache A | Order 73, revision 7, savedAt=T0 | TTL=180 giây |
| Cache B | Order 91, account B | Không nhìn thấy data A |
| Fixed T0 | `2026-12-15T03:00:00Z` | Tương ứng 10:00 ICT, UTC+7 |
| Retry | Transient first failure; delay **1.000 ms ảo**, second succeeds | Same operationId |
| Debounce | 300 ms, user gõ `a` tại t0 và `ab` tại t100ms | Emit cuối tại t400ms |
| Upload file | `proof-73`, **18 MiB = 18.874.368 byte** | Không dùng ảnh thật |
| Operation/receipt | `op-73` / `BB-73` | Chỉ một commit nghiệp vụ |
| Session | A epoch7, B epoch8 | Reject old A callbacks |
| Response reorder | R1 revision7, R2 revision8 | State cuối phải giữ rev8 |
| Test environment | JVM fake clock/dispatcher, Swift fixed Date, staging namespace riêng | Không giả OS đã chạy |
| Deployment | Android minSdk26/target36, iOS minimum17 trong fixture | Device tests theo support policy |

**Mỗi nhánh Pxx bên dưới độc lập.** Thời gian t0 trong nhánh debounce/retry là **virtual elapsed time từ đầu nhánh**; nó **không nối tiếp** T0 UTC của cache trừ khi được nêu rõ. Không suy một callback đã xảy ra từ nhánh khác hoặc cộng số lần receipt giữa các nhánh. Nếu test cần clock mới, tạo fixed clock mới cho đúng scenario.

### 28.2. Hai mươi nhánh tình huống

| Nhánh | Đầu vào | Câu hỏi phải trả lời |
| --- | --- | --- |
| **P01 — Cache start** | T0 savedAt, now=T0 | Fresh hay stale? |
| **P02 — Boundary-1** | now=T0+179,999s | Fresh hay stale? |
| **P03 — Boundary** | now=T0+180s | Fresh hay stale? Đồng hồ ở Việt Nam hiển thị bao nhiêu? |
| **P04 — Clock rollback** | now=T0−1s | Policy bảo thủ xử lý thế nào? |
| **P05 — Zero TTL** | ttl=0s, now=T0 | Kết quả và lý do? |
| **P06 — Invalid TTL** | ttl=−1s | Nên fail fast hay âm thầm xử lý? |
| **P07 — Retry before** | Retry 1.000ms, now virtual t=999ms | Gateway đã gọi mấy lần? |
| **P08 — Retry exact** | Retry 1.000ms, virtual t=1.000ms | Gateway gọi lần 2 với ID nào? |
| **P09 — Debounce before** | Query `a` t0, `ab` t100, now virtual t399 | Đã emit `ab` chưa? |
| **P10 — Debounce exact** | Cùng input, virtual t400 | Kết quả emit và số lần? |
| **P11 — Same instant** | 03:00Z hiển thị ở ICT UTC+7 | Giờ địa phương là mấy giờ? |
| **P12 — DST gap** | New York `2026-03-08 02:30` | Đây có phải local time hợp lệ? |
| **P13 — Main dispatcher** | Test A setMain rồi quên resetMain | B có thể bị ảnh hưởng thế nào? |
| **P14 — Shared DB** | Test A và B cùng file DB và cleanup | Vì sao chạy song song có thể FAIL? |
| **P15 — Independent tests** | `testB` chạy trước `testA` | B cần setup gì? |
| **P16 — Event ordering** | R2 rev8 về trước R1 rev7 | State cuối là revision nào? |
| **P17 — A/B callback** | A epoch7 callback về khi B epoch8 active | Được cập nhật UI B không? |
| **P18 — Idempotency** | Same op-73 gửi 3 lần khi ACK mất | Backend commit bao nhiêu receipt? |
| **P19 — File staging** | `proof-73` là 18 MiB | Đổi ra byte và test dữ liệu nào cần kiểm? |
| **P20 — CI replay** | Seed314159 cho test order fail, run kế pass với seed khác | Có đủ kết luận bug đã hết không? |

### 28.3. Công việc người học phải nộp

1. Viết sơ đồ dependencies `WallClock`, `DelayScheduler`, repository, ID factory và account session cho app.
2. Viết Kotlin `CacheFreshnessPolicy`, JUnit tests ở `T0+179.999s/T0+180s` và rollback.
3. Viết Swift `CachePolicy<FixedWallTime>`, XCTest boundaries và no-real-wait assertion.
4. Viết Kotlin coroutine test retry ở t=999ms và t=1000ms với `runTest` và shared scheduler.
5. Viết Swift fake `pause` ghi delay được yêu cầu, assert hai lần gửi dùng cùng ID.
6. Viết test debounce `a`/`ab` với t399/t400, không sử dụng sleep thật.
7. Giải thích tại sao `runTest` không điều khiển `System.currentTimeMillis()` hoặc network thread nếu chưa inject.
8. Lập account A/B fixtures riêng từng test; vẽ vòng đời setup→test→teardown.
9. Viết một test **A→logout→B** có callback A đến sau B login mà **không xóa DB bằng test setup** giữa hai bước.
10. Viết hai tests `R1→R2` và `R2→R1` với reducers mới; assert state rev8.
11. Đề xuất cơ chế có thể chạy xen kẽ và song song cho Room/in-memory DB, test file và Keychain.
12. Thử một case với random-order seed có thể replay; ghi cả test order và run IDs.
13. Thiết kế backend contract check unique `op-73` theo test namespace khi gửi request ba lần.
14. Chỉ ra những case không thể chứng minh đầy đủ bằng fake clock, phải chạy trên Android/iOS OS thật.
15. Tạo báo cáo evidence cho **ít nhất 24/48 ca DT**, có trạng thái **NOT_RUN** trước khi chạy.
16. Lập điều kiện release P0 nếu backend duplicate receipt hoặc UI B lộ proof A.
17. Nêu ba ví dụ đòi `Calendar/TimeZone` thay vì epoch duration.
18. Nêu ba nguồn non-determinism **không liên quan clock** và cách cô lập.
19. Đề xuất cleanup khi coroutine vẫn chạy trong background và test kết thúc.
20. Kiểm lại mọi phép tính trong đáp án, không cộng các nhánh độc lập thành một timeline.

### 28.4. Đáp án định hướng để người học tự đối chiếu

| Nhánh | Kết luận |
| --- | --- |
| P01 | **Fresh** ở age=0 theo TTL>0 |
| P02 | **Fresh**, vì 179,999s < 180s; không làm tròn trước khi so |
| P03 | **Stale** đúng 180s; giờ Việt Nam `10:03:00` ngày 15-12-2026 |
| P04 | **Stale** theo policy ví dụ, vì wall clock đi lùi khiến age âm |
| P05 | **Stale** ngay vì điều kiện age < 0s không thỏa |
| P06 | **Reject invalid TTL** bằng validate/fail fast |
| P07 | Đã gọi **1 lần**, chưa retry ở t999 |
| P08 | Gọi **lần 2**, vẫn dùng `op-73` |
| P09 | **Chưa emit**, còn 1ms trước mốc yên lặng đủ 300ms |
| P10 | Emit **một `ab`** (từ input cuối tại t100 +300) |
| P11 | `2026-12-15 10:00:00 +07:00`, cùng instant với `03:00Z` |
| P12 | **Không tồn tại** tại thời điểm DST spring-forward New York, cần policy gap |
| P13 | Main dispatcher/scheduler của A có thể tồn tại trong B, tạo false timing/pass/fail |
| P14 | Test dọn DB của shard kia hoặc tranh file lock, phải có DB/temp scope riêng |
| P15 | B tự seed account B, A73, B91 và policy/auth; không dựa test A |
| P16 | **Revision 8**, R1 đến sau không hạ state |
| P17 | **Không**, reject owner/epoch cũ; B không thấy dữ liệu A |
| P18 | **Một** commit/receipt `BB-73`, không phải ba |
| P19 | **18.874.368 byte**, kiểm staged file size/checksum/path/owner/op association |
| P20 | **Không**, cần replay seed/order gây fail, root cause/fix và clean verification |

**Tiêu chí đạt:** người học viết được test có clock/scheduler/fixture được kiểm soát, phân biệt thứ tự giữa **test methods** và **domain events**, kiểm được t179/t180 và retry t999/t1000, không dùng time sleep thật và không lộ data A/B. Báo cáo nêu rõ **các mã minh họa chưa được chạy thật**, không tự đánh PASS cho test chưa thực thi.

## 29. Sai lầm phổ biến và checklist áp dụng thực tế

### 29.1. Ba mươi lỗi thiết kế test hay gặp

| Sai lầm | Hậu quả | Sửa bằng |
| --- | --- | --- |
| Gọi `Instant.now()` trong domain | Phụ thuộc ngày thực | Inject `Clock` |
| Gọi `Date()` từ nhiều lớp Swift | Khó freeze thời gian | `WallTimeProvider` |
| Sleep 180s để test TTL | Test chậm/flaky | Fixed instant + boundary |
| So TTL bằng seconds làm tròn | Trễ/mất boundary | `Duration`/fractional precision |
| Dùng `<=TTL` khi yêu cầu expire exact | Fresh quá thời điểm | `age < ttl` |
| Giả đồng hồ không thể quay lùi | Cache stale bị coi fresh | Clock-skew policy test |
| Lấy wall clock đo elapsed timeout | Sai nếu time sync | Monotonic/time port |
| Dùng monotonic timestamp làm server expiresAt | Không portable qua boot/devices | UTC instant/server truth |
| Cộng 24h thành “ngày theo lịch” | Sai DST | Calendar + timezone |
| Test DST bằng máy default locale | Không tái lập | Explicit ZoneId/TimeZone |
| `runTest` tự kiểm mọi IO/network | Background thread uncontrolled | Inject dispatcher/fake ports |
| Tạo hai TestDispatchers khác scheduler | `advanceTimeBy` không điều khiển hết | Shared TestCoroutineScheduler |
| Quên `Dispatchers.resetMain` | Test kế bị nhiễm | Per-test MainDispatcherRule |
| `advanceUntilIdle` vào infinite loop | Hang/timeout | backgroundScope/cancel |
| Assert ngay sau `launch` | Coroutine chưa run | runCurrent/await |
| Sleep trong suspend coroutine | Không virtualize | `delay` có TestDispatcher |
| Kiểm retry chỉ ở kết quả cuối | Không thấy retry quá sớm | Assert t999/t1000 |
| Swift fake pause và claim test thời gian thật | Oracle sai | Nói rõ kiểm requested delay, boundary cần controlled clock |
| `Task.detached` không scope | Callback sau teardown | Inject scope/track/cancel |
| Dùng `@Suite(.serialized)` thay fixture | Che shared state | Per-test fixture |
| Nghĩ serialized bảo đảm thứ tự A→B | Test B vẫn phụ thuộc A | Scenario A→B trong một test |
| Dùng Keychain/App Group thật ở unit test | State persistent/rò | Fake/test-only scope |
| Xóa production preferences trong CI | Mất data | Test-only container/account |
| Dùng một DB file cho parallel shards | File lock/state collision | Unique per-test DB |
| Reset DB giữa logout và B login trong user flow | Che privacy bug | Reset trước/giữa tests độc lập |
| Hash map/SQL insertion order thành expected | Random failures | ORDER BY/tie-break |
| UUID không seed xuất hiện trong snapshot expected | Diff mỗi lần | ID injection/ignore dynamic field |
| Fixed seed PASS ⇒ mọi seeds PASS | False confidence | Vary seeds và lưu fail seed |
| Retry CI xanh ⇒ lỗi hết | Che intermittent product bug | Preserve all attempts/triage |
| Unit tests pass ⇒ WorkManager/BGTask đúng giờ | Không kiểm OS quotas | Physical integration/invariants |

### 29.2. Checklist kỹ thuật

- [ ] Định nghĩa rõ wall, calendar, monotonic và virtual scheduler ở module/domain cần thời gian.
- [ ] Inject `Clock`/`Date provider` thay static/global time calls trong domain.
- [ ] TTL so ranh giới **trước, đúng và sau** ngưỡng, không làm tròn sai.
- [ ] Có clock rollback/future timestamp/missing metadata tests.
- [ ] Với lịch ngày/tháng, inject timezone/calendar và có DST cases.
- [ ] Mọi coroutine test sử dụng cùng `TestCoroutineScheduler` nơi cần kiểm soát.
- [ ] `Dispatchers.Main` được thay/reset đúng lifecycle cho JVM ViewModel tests.
- [ ] Infinite collectors nằm trong `backgroundScope` hoặc được cancel.
- [ ] Retry/debounce kiểm thời gian ảo ở boundary và side-effect count/id.
- [ ] Swift unit fake delay không giả là đã đo wall time; controlled clock nếu cần timing.
- [ ] Swift Testing suites tạo fixture riêng; không lạm dụng `.serialized`.
- [ ] XCTest `setUp/tearDown` reset đúng test data, không xóa resource của test khác.
- [ ] Room/SQLite/DataStore/preferences/Keychain/test files có scopes riêng.
- [ ] Test không đòi test khác tạo record hoặc login trước.
- [ ] Có isolated, A→B, B→A, randomized/parallel order execution ở CI.
- [ ] Có random seed/actual order trong log để replay failures.
- [ ] Các callback đảo R1/R2 được chủ động điều khiển, không nhờ sleep.
- [ ] A/B account session và tenant scope kiểm riêng tại UI/repository/backend.
- [ ] Operation retry giữ same idempotency key; hai tests khác dùng namespace riêng.
- [ ] Query có `ORDER BY`/tie-break khi UX yêu cầu sắp xếp.
- [ ] Không đưa OS permission, camera hay background scheduler thật vào logic unit giả mà kết luận đã test thiết bị.
- [ ] Test thực nếu OS/job/network chưa dispatch phải dùng invariants và environment evidence, không giả SLA.
- [ ] Không dùng production credentials, ảnh/PII/receipt thật trong fixture/log.
- [ ] Evidence gắn app/test SHA, OS/device, clock/seed, testId và execution verdict.
- [ ] FAIL lần đầu phải được lưu ngay cả khi CI retry PASS.
- [ ] Signed release build/physical requirements vẫn có riêng release gate.
- [ ] Nếu thiếu máy/profile/fixture, ghi BLOCKED/NOT_RUN, không tự PASS.
- [ ] Khi thêm thư viện async hoặc SDK native mới, review dependency injection và test scheduler.
- [ ] Không chạy STEP 6 Content QA/refactor học thuật trong bước viết Markdown này.

### 29.3. Mẫu báo cáo quyết định phát hành

~~~text
RELEASE: delivery-rc2 (fixture; chưa thực thi)
SUPPORT: Android minSdk26/target36; iOS deployment>=17
BUILD/TEST REVISION: verify from actual artifact
UNIT DETERMINISM:
  TTL 180s boundaries: EXPECTED PASS, ACTUAL NOT_RUN
  Retry 1000ms: EXPECTED PASS, ACTUAL NOT_RUN
  Swift fixed clock: EXPECTED PASS, ACTUAL NOT_RUN
ORDER INDEPENDENCE:
  isolated A/B, B->A, A->B and shuffled seeds: NOT_RUN
BACKEND P0:
  same op-73 -> exactly one receipt BB-73: NOT_RUN
  B cannot access A order73: NOT_RUN
PHYSICAL/OS TESTS:
  background/process death/camera as required: NOT_RUN
GO/NO_GO:
  NO_GO until mandatory evidence is available
RESPONSIBLE:
  Android, iOS, backend, QA and release owner sign off
~~~

**Mẫu này không biến nội dung bài thành bằng chứng release.** Khi chưa chạy, mọi điều kiện vẫn là `NOT_RUN`. Phát hành phải dùng kết quả của đúng build/toolchain/device thật, không dùng các phép tính fixture thay thế.

## 30. Tài liệu chính thức, câu hỏi ôn tập và kết luận

### 30.1. Android, Kotlin và dữ liệu

- Android — [Testing Kotlin coroutines](https://developer.android.com/kotlin/coroutines/test): `runTest`, `TestCoroutineScheduler`, `StandardTestDispatcher`, shared scheduler, `setMain/resetMain` và virtual time.
- Kotlin Coroutines — [kotlinx-coroutines-test API](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/): `TestScope`, `advanceTimeBy`, `runCurrent`, `advanceUntilIdle` và `backgroundScope`.
- Android — [Testing fundamentals](https://developer.android.com/training/testing/fundamentals): local unit/instrumented tests và isolation.
- Android — [Architecture testing and data layer](https://developer.android.com/topic/libraries/architecture/testing): data access patterns và test doubles.
- Android — [Room testing and migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions): migration path/testing và schema versioning.
- Android — [DataStore](https://developer.android.com/topic/libraries/architecture/datastore): DataStore files và instance constraints.
- Android — [Test Worker implementation](https://developer.android.com/develop/background-work/background-tasks/testing/persistent/worker-impl): WorkManager test tools/constraints.
- Android — [Compose test synchronization](https://developer.android.com/develop/ui/compose/testing/synchronization): UI idle, test clock và condition waits.
- Android — [Java 8+ API desugaring](https://developer.android.com/studio/write/java8-support): sử dụng `java.time` trên Android API thấp tùy Gradle config.
- Android — [Lifecycle and process death](https://developer.android.com/topic/libraries/architecture/saving-states): saved state, restore và lifecycle constraints.

### 30.2. Apple, Swift, XCTest và Swift Testing

- Apple — [Time, Duration and Clocks in Swift](https://developer.apple.com/documentation/swift/time-and-duration): `Clock`, `ContinuousClock`, `SuspendingClock` và Duration.
- Apple — [ContinuousClock](https://developer.apple.com/documentation/swift/continuousclock): monotonic/elapsed-time measurement.
- Apple — [Swift Testing parallelization](https://developer.apple.com/documentation/testing/parallelization): parallel default, `.serialized` scope.
- Apple — [ParallelizationTrait](https://developer.apple.com/documentation/testing/parallelizationtrait): suite/parameterized serialization semantics.
- Apple — [Swift Testing organizing tests](https://developer.apple.com/documentation/testing/organizingtests): instance-per-test và suite setup.
- Apple — [Migrating a test from XCTest](https://developer.apple.com/documentation/testing/migratingfromxctest): differences between XCTest and Swift Testing parallelism.
- Apple — [XCTest setUp and tearDown](https://developer.apple.com/documentation/xctest/set-up-and-tear-down-state-in-your-tests): setup/teardown per test.
- Apple — [Test Plans](https://developer.apple.com/documentation/xcode/organizing-tests-to-improve-feedback): execution order random/alphabetical, locale/test configurations.
- Apple — [Running tests and interpreting results](https://developer.apple.com/documentation/xcode/running-tests-and-interpreting-results): test results, repeat and debugging.
- Apple — [Foundation Calendar](https://developer.apple.com/documentation/foundation/calendar): date components, timezone và DST.
- Apple — [Testing release builds](https://developer.apple.com/documentation/xcode/testing-a-release-build): physical-device verification, release differences.

Các API và cách cấu hình test thay đổi theo Kotlin Coroutines, AGP, Xcode/Swift và iOS/Android versions. Đối chiếu link/docs với toolchain cụ thể khi sử dụng. **Code Kotlin/Swift trong bài là ví dụ học thuật, chưa được compile hoặc chạy bằng project thực.**

### 30.3. Câu hỏi tự kiểm tra

1. Vì sao `Thread.sleep(180_000)` không phải cách tốt để test TTL 180s?
2. `Instant`, `LocalDateTime` và `Duration` khác nhau ra sao?
3. Nguồn thời gian nào dùng cho retry timeout trong cùng process?
4. Vì sao `runTest` không tự fake `Instant.now()`?
5. `StandardTestDispatcher` xử lý coroutine mới trước `runCurrent()` như thế nào?
6. Vì sao nhiều TestDispatchers phải cùng `TestCoroutineScheduler`?
7. `advanceTimeBy(999); runCurrent()` bảo vệ điều gì?
8. Vì sao test retry phải assert **operation ID không đổi**?
9. Swift fixed `Date` có đủ để test `Task.sleep` timing không?
10. Swift Testing `.serialized` có bảo đảm test A trước B không?
11. Khi test B chỉ PASS sau test A, vấn đề nằm ở đâu?
12. Vì sao Room in-memory database cần được tạo/close mỗi test?
13. Có thể dùng Keychain/`UserDefaults.standard` chung trong tests chạy song song không?
14. Tại sao thay thứ tự callback R1/R2 là một test nghiệp vụ hợp lệ?
15. Cần xử lý callback A epoch7 đến khi B epoch8 đang active như thế nào?
16. Nếu hai tests dùng cùng `op-73` trên staging, nguy cơ gì?
17. Vì sao `SELECT` không `ORDER BY` không nên được assert thứ tự cố định?
18. Một test physical WorkManager không chạy sau 5s có chắc là app bug không?
19. Khi test random order FAIL, cần lưu thông tin gì để replay?
20. Test unit xanh có thay thế việc kiểm camera/permission/OS process death thật không?

**Hướng trả lời:** (1) tốn thời gian/flaky; (2) absolute instant, local calendar, elapsed duration; (3) monotonic/scheduler; (4) hai dependency khác; (5) được queue, chạy khi yield/advance; (6) virtual time nhất quán; (7) kiểm không retry trước deadline; (8) server dedup; (9) không; (10) không; (11) shared state/Given thiếu; (12) cô lập dữ liệu; (13) không nên, dùng suite/fake/namespace; (14) xác minh reducer chịu response out-of-order; (15) reject; (16) fixture collision; (17) DB không có guarantee; (18) không, phụ thuộc OS constraints; (19) build/seed/order/profile/namespace; (20) không.

**Kết luận:** để bảo đảm test không phụ thuộc thời gian thật hoặc thứ tự chạy, hãy thiết kế **clock và scheduler là dependencies**, truyền fixed instant/virtual time vào unit tests, kiểm các mốc ranh giới như **179/180 giây** và **999/1.000 ms** thay vì chờ giờ thật. Mỗi test cần **fixture/DB/file/account/scope riêng**, teardown đúng vòng đời và có thể chạy một mình hoặc theo mọi thứ tự. Đồng thời vẫn phải **cố ý thử các thứ tự sự kiện nghiệp vụ quan trọng** như R2 về trước R1 hay callback A đến sau B login. Các test deterministic giúp phát hiện sai logic sớm; các bài kiểm backend và thiết bị Android/iOS thật bổ sung bằng chứng cho những hành vi mà fake clock không thể mô phỏng đầy đủ.


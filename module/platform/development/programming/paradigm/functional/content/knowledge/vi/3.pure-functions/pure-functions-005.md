# Phụ thuộc ẩn từ đồng hồ, số ngẫu nhiên, cấu hình và biến toàn cục

Một hàm có thể trông rất đơn giản: nhận mã đơn hàng, tính khuyến mãi hoặc trả lời “đã hết hạn chưa”. Nhưng nếu trong thân hàm nó gọi đồng hồ hệ thống, lấy số ngẫu nhiên, đọc cấu hình đang thay đổi hoặc nhìn vào biến toàn cục, **chữ ký hàm chưa diễn đạt đầy đủ thông tin quyết định kết quả**.

Đây là vấn đề cơ bản của **tính thuần khiết** (*purity*): hai lời gọi với cùng tham số tường minh chưa chắc tương đương nếu còn đầu vào ẩn. Kiểm thử dễ phụ thuộc giờ chạy, máy chạy và thứ tự các test. Memoization có thể trả kết quả cũ sai nghĩa; chạy song song có thể làm kết quả đổi; hàm tưởng chỉ tính toán lại đọc trạng thái thế giới ngoài.

Bài thuộc chương **Tính thuần khiết** trong module **FUNCTIONAL_PROGRAMMING**, gắn với tư duy hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành và suy luận về tác dụng phụ. Bài tập trung vào bốn nguồn phụ thuộc ẩn: **đồng hồ, ngẫu nhiên, cấu hình, biến toàn cục**; chuyển chúng thành **đầu vào tường minh**, rồi đặt các thao tác truy cập thế giới ngoài tại ranh giới *functional core – imperative shell*. Ví dụ chính sử dụng Java 17, kèm một số minh họa TypeScript.

**Mục tiêu:** nhận diện phụ thuộc ẩn kể cả qua nhiều lời gọi; hiểu vì sao phá tính trong suốt tham chiếu; chọn thời điểm, seed, policy hoặc state làm đầu vào; biết sử dụng Clock/Random được inject đúng vai trò; kiểm thử những điều kiện biên bằng dữ liệu cố định; phân biệt các vấn đề concurrency, bảo mật và freshness khỏi purity.

> **Nguyên tắc:** Nếu một kết quả phụ thuộc vào thông tin nào, thông tin ấy nên được truyền vào **lõi thuần** dưới dạng dữ liệu hoặc lấy ở **lớp biên có hiệu ứng** trước khi gọi lõi. Inject Clock hay Random làm phụ thuộc dễ kiểm soát hơn, nhưng lời gọi đọc chúng vẫn là thao tác phụ thuộc trạng thái ngoài.

## 1. Hàm thuần được xác định theo hành vi, không theo cú pháp

Một hàm thuần lý tưởng thỏa hai điều:

1. **Cùng đầu vào cho cùng đầu ra** theo hợp đồng giá trị.
2. **Không có tác dụng phụ quan sát được**: không ghi file, cập nhật biến ngoài, gọi API gửi thư, thay đổi tham số mutable hay ghi log nghiệp vụ.

Ví dụ:

~~~java
static long subtotalCents(long unitPriceCents, int quantity) {
    if (unitPriceCents < 0 || quantity < 0) {
        throw new IllegalArgumentException("Đầu vào âm");
    }
    return Math.multiplyExact(unitPriceCents, (long) quantity);
}
~~~

Với `(12000,3)`, hàm trả `36000`. Không cần biết máy đang ở múi giờ nào hay cấu hình của request khác. Với cùng dữ liệu đầu vào hợp lệ, có thể **thay lời gọi bằng giá trị** mà không đổi các quan sát thuộc hợp đồng. Đó là ý tưởng *referential transparency*.

~~~text
subtotalCents(12000, 3)  ===  36000

Một biểu thức thuần có thể được suy luận và thay thế
bằng giá trị của nó, không cần đọc thế giới bên ngoài.
~~~

Tính thuần là thuộc tính **ngữ nghĩa**, không phải đặc điểm ngôn ngữ:

- Phương thức `static` vẫn có thể đọc global mutable state.
- Method trên object bất biến có thể thuần.
- Lambda `Function<T,R>` vẫn có thể gọi database.
- `record` hỗ trợ value modeling nhưng không tự bảo đảm bất biến sâu.
- Một hàm có thể ném lỗi tiền điều kiện **một cách xác định**; nên nêu rõ miền hợp lệ thay vì kết luận mọi phép throw đều giống I/O.

## 2. Phụ thuộc ẩn là tham số thực tế không xuất hiện trong chữ ký

Ví dụ:

~~~java
static boolean isExpired(java.time.Instant deadline) {
    return !java.time.Instant.now().isBefore(deadline);
}
~~~

Chữ ký chỉ nhận `deadline`, nhưng kết quả còn tùy `now`:

\[
\operatorname{isExpired}(deadline;now).
\]

Dấu chấm phẩy nhấn mạnh `now` đang bị giấu. Với cùng `deadline`, một lời gọi trước hạn và một lời gọi sau hạn có thể trả khác nhau.

| Phụ thuộc | Biểu hiện | Hệ quả |
| --- | --- | --- |
| Đồng hồ | `Instant.now()`, `Date.now()` | Lệ thuộc thời điểm chạy |
| Số ngẫu nhiên | `Math.random()`, `Random.nextInt()` | Lệ thuộc trạng thái RNG |
| Cấu hình | `System.getenv()`, remote flags | Lệ thuộc môi trường hoặc phiên bản rule |
| Biến toàn cục | `static` mutable, singleton, counter | Lệ thuộc thứ tự lời gọi và các thread khác |

Phụ thuộc có thể **truyền qua các lớp**:

~~~text
calculatePrice(order)
   -> discount(order)
        -> settings.currentPolicy()
             -> database / remote configuration
~~~

Dù `calculatePrice` không tự gọi database, output của nó vẫn có thể phụ thuộc I/O. Đổi tên phương thức không làm thay đổi hành vi thật. Khi rà soát purity, cần đi theo **đường gọi và đường đi dữ liệu**.

## 3. Đồng hồ: đưa thời điểm đánh giá thành dữ liệu

Phản ví dụ:

~~~java
import java.time.Instant;

static boolean expiredWrong(Instant expiresAt) {
    return !Instant.now().isBefore(expiresAt);
}
~~~

Nếu test chạy sát ranh giới `expiresAt`, kết quả thay đổi theo thời gian thực, gây flaky test.

Cách thuần:

~~~java
import java.time.Instant;
import java.util.Objects;

static boolean expired(
        Instant expiresAt,
        Instant evaluatedAt
) {
    Objects.requireNonNull(expiresAt);
    Objects.requireNonNull(evaluatedAt);

    return !evaluatedAt.isBefore(expiresAt);
}
~~~

Trong ví dụ, mã **hết hạn từ đúng mốc `expiresAt` trở đi**, tức `evaluatedAt >= expiresAt`. Nếu một nghiệp vụ muốn vẫn hợp lệ ở đúng thời điểm này, điều kiện phải khác; ranh giới phải được ghi trong hợp đồng.

~~~java
Instant expiry = Instant.parse("2026-12-07T12:00:00Z");

assert !expired(
        expiry, Instant.parse("2026-12-07T11:59:59Z")
);
assert expired(expiry, expiry);
assert expired(
        expiry, Instant.parse("2026-12-07T12:00:01Z")
);
~~~

Không cần ngủ hoặc đoán lịch CPU. Unit test điều kiện trước/đúng/sau hạn trở nên **xác định**.

~~~text
  RANH GIỚI CÓ HIỆU ỨNG         LÕI THUẦN

  Clock.instant()
         |
         v
     evaluatedAt ---------> expired(expiresAt, evaluatedAt)
                                      |
                                      v
                                   boolean
~~~

## 4. Dependency injection giúp thử nghiệm, nhưng không tự tạo purity

Java có `java.time.Clock`:

~~~java
import java.time.Clock;
import java.time.Instant;

final class ExpirationService {
    private final Clock clock;

    ExpirationService(Clock clock) {
        this.clock = clock;
    }

    boolean expired(Instant deadline) {
        return !clock.instant().isBefore(deadline);
    }
}
~~~

Test có thể inject clock cố định:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixed = Clock.fixed(
        Instant.parse("2026-12-07T11:00:00Z"),
        ZoneOffset.UTC
);

ExpirationService service = new ExpirationService(fixed);

assert !service.expired(
        Instant.parse("2026-12-07T12:00:00Z")
);
~~~

**Lợi ích:** dependency được mô tả rõ trong constructor và thay thế được khi test.

**Giới hạn:** `service.expired(deadline)` vẫn gọi `clock.instant()`, do đó với clock thực nó có thể đổi kết quả giữa hai lần gọi cùng `deadline`. Đó là một lớp **điều phối có phụ thuộc tường minh**, không phải một hàm thuần chỉ dựa trên các tham số giá trị.

Thiết kế kết hợp:

~~~java
final class ExpirationCoordinator {
    private final Clock clock;

    ExpirationCoordinator(Clock clock) {
        this.clock = clock;
    }

    boolean check(Instant deadline) {
        Instant now = clock.instant();
        return expired(deadline, now); // Gọi lõi thuần.
    }
}
~~~

Cách thực dụng: **inject Clock ở tầng biên, truyền Instant đã lấy vào phép tính thuần**.

## 5. Thời điểm, ngày địa phương và độ dài thời gian là ba nhu cầu khác nhau

| Cần tính | Kiểu thường phù hợp | Điều phải nêu rõ |
| --- | --- | --- |
| Thời điểm tuyệt đối | `Instant` | Hạn đóng/mở tại `<` hay `<=` |
| Ngày hiệu lực địa phương | `LocalDate` + `ZoneId` | Múi giờ của khách hay doanh nghiệp |
| Lịch hẹn theo giờ địa phương | `ZonedDateTime` | DST có giờ lặp/không tồn tại |
| Thời lượng đã trôi qua | Đồng hồ đơn điệu, ví dụ `System.nanoTime()` | Không phải timestamp UTC |
| “Một lần mỗi ngày” | Ngày/zone + trạng thái bền vững | Cần xử lý cập nhật và request trùng |

Ví dụ kiểm tra chính sách hiệu lực tới **hết ngày địa phương**:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

static boolean validThrough(
        LocalDate lastValidDate,
        Instant evaluatedAt,
        ZoneId zone
) {
    LocalDate today =
            evaluatedAt.atZone(zone).toLocalDate();

    return !today.isAfter(lastValidDate);
}
~~~

Cùng `Instant` có thể thuộc **hai ngày khác nhau** ở hai múi giờ. Nếu nghiệp vụ liên quan ngày địa phương, bỏ `ZoneId` là bỏ một đầu vào có ý nghĩa.

Một hàm thuần nhận ngày, thời điểm và múi giờ; nó không tự lấy default zone của hệ thống. Và không dùng chênh lệch giữa hai `System.currentTimeMillis()` như phép đo thời lượng có yêu cầu ổn định khi đồng hồ tường bị chỉnh. Phân biệt *wall-clock time* và *elapsed time* là quan trọng.

## 6. Ngẫu nhiên: rút mẫu và quyết định là hai việc

Phản ví dụ:

~~~java
static boolean chosenWrong(int rolloutPercent) {
    return Math.random() * 100 < rolloutPercent;
}
~~~

Cùng `rolloutPercent` nhưng giá trị thay đổi theo lần gọi. Ta có thể diễn đạt lại thành hai bước:

1. Bộ phối hợp tạo một **bucket** trong khoảng `[0,99]`.
2. Lõi thuần quyết định dựa trên bucket và tỷ lệ.

~~~java
static boolean chosen(
        int rolloutPercent,
        int bucket
) {
    if (rolloutPercent < 0 || rolloutPercent > 100) {
        throw new IllegalArgumentException("Tỷ lệ sai miền");
    }
    if (bucket < 0 || bucket >= 100) {
        throw new IllegalArgumentException("Bucket sai miền");
    }
    return bucket < rolloutPercent;
}
~~~

~~~java
assert !chosen(0, 0);
assert chosen(100, 99);
assert chosen(30, 29);
assert !chosen(30, 30);
~~~

Lớp biên dùng RNG:

~~~java
import java.util.Random;

Random random = new Random();
int bucket = random.nextInt(100);

boolean eligible = chosen(30, bucket);
~~~

Không dùng cách chọn ngẫu nhiên này cho **quyết định cấp quyền hoặc kiểm soát bảo mật**. Việc RNG có chất lượng bảo mật là trách nhiệm khác với việc biến một phép so sánh thành thuần.

## 7. Seed giúp tái hiện chuỗi nhưng Random vẫn stateful

~~~java
import java.util.Random;

Random random = new Random(123L);

int first = random.nextInt(100);
int second = random.nextInt(100);
~~~

Tạo `Random` với cùng seed và thực hiện **cùng chuỗi thao tác theo cùng thứ tự** giúp tái hiện các giá trị. Nhưng lời gọi `random.nextInt(100)` vẫn **thay đổi trạng thái bên trong** và lần gọi tiếp theo có thể trả giá trị khác.

Mô hình hóa một phép sinh giả ngẫu nhiên theo kiểu hàm: nhận **state cũ**, trả **giá trị** và **state mới**.

~~~java
record RngStep(int bucket, int nextState) {}

static RngStep nextBucket(int state) {
    // Linear congruential step minh họa cấu trúc.
    // Không dùng cho bảo mật hoặc thống kê nghiêm ngặt.
    int next = 1664525 * state + 1013904223;

    return new RngStep(
            Math.floorMod(next, 100),
            next
    );
}
~~~

~~~java
RngStep first = nextBucket(12345);
RngStep same = nextBucket(12345);

assert first.equals(same);

RngStep second = nextBucket(first.nextState());
~~~

Đây là một **hàm thuần** vì trạng thái là dữ liệu đầu vào, thay vì bị sửa ngầm. Java `int` có quy tắc tràn xác định với phép cộng/nhân thường, nhưng LCG và phép lấy modulo ở đây **không đủ tiêu chuẩn bảo mật hoặc phân bố đều nghiêm ngặt**.

Trong hệ thống thực tế:

- `Random` và `SplittableRandom` là các RNG stateful phục vụ mô phỏng/sampling theo hợp đồng.
- `SecureRandom` phù hợp với nhu cầu bí mật khó đoán; đừng thay bằng seed cố định chỉ để dễ test.
- Khi cần **phân nhóm người dùng ổn định** qua nhiều request, có thể dùng hàm bucket từ userId + experimentRevision với thiết kế hash phù hợp và lưu ý quyền riêng tư, thay vì rút một số mới mỗi lần.

Tách **chính sách quyết định** khỏi **cách tạo nguồn ngẫu nhiên** làm test rõ hơn mà không nhầm lẫn tính thuần với an toàn mật mã.

## 8. Cấu hình cũng là dữ liệu đầu vào nếu ảnh hưởng kết quả

Cấu hình có thể đến từ `System.getenv()`, `System.getProperty()`, file YAML/JSON, feature flag, database hoặc remote configuration. Dù nằm trong bộ nhớ của một singleton, nó vẫn có thể thay đổi khi deploy, reload hoặc khi admin cập nhật chính sách.

Phản ví dụ:

~~~java
static long shippingFeeWrong(long subtotalCents) {
    String raw = System.getProperty(
            "shipping.fee.cents", "3000"
    );
    long flatFee = Long.parseLong(raw);
    return subtotalCents >= 100_000L ? 0L : flatFee;
}
~~~

Với cùng `subtotalCents=50_000`, kết quả khác nếu property thay đổi. Việc parse cấu hình cũng có thể ném exception do giá trị không hợp lệ. Vì vậy đây không phải phép tính thuần trên một tham số như chữ ký thể hiện.

Tách **đọc/validate cấu hình** ở biên và **dùng snapshot quy tắc** ở lõi:

~~~java
record ShippingPolicy(
        long flatFeeCents,
        long freeShippingThresholdCents,
        long revision
) {
    ShippingPolicy {
        if (flatFeeCents < 0
                || freeShippingThresholdCents < 0
                || revision < 0) {
            throw new IllegalArgumentException(
                    "Chính sách vận chuyển sai miền"
            );
        }
    }
}

static long shippingFee(
        long subtotalCents,
        ShippingPolicy policy
) {
    if (subtotalCents < 0) {
        throw new IllegalArgumentException("Tổng âm");
    }
    return subtotalCents >= policy.freeShippingThresholdCents()
            ? 0L
            : policy.flatFeeCents();
}
~~~

~~~java
ShippingPolicy p = new ShippingPolicy(
        3_000L, 100_000L, 7L
);

assert shippingFee(50_000L, p) == 3_000L;
assert shippingFee(120_000L, p) == 0L;
~~~

Giờ quy tắc “đơn từ 100.000 cents được miễn phí vận chuyển” có thể test trực tiếp, không lệ thuộc cấu hình của máy CI.

## 9. Reload cấu hình giữa workflow và tính nhất quán snapshot

Giả sử một luồng đọc từng trường của chính sách:

~~~text
t=0: revision 7: threshold=100000, fee=3000
t=1: xử lý đọc threshold=100000
t=2: reload revision 8: threshold=80000, fee=5000
t=3: xử lý đọc fee=5000
~~~

Quyết định vừa dùng **ngưỡng của phiên bản 7** vừa dùng **phí của phiên bản 8**. Nếu ứng dụng cần một kết quả dựa trên một phiên bản nhất quán, đây là *torn snapshot* về mặt nghiệp vụ.

~~~java
// Port có hiệu ứng, chỉ minh họa chữ ký.
interface PolicyReader {
    ShippingPolicy snapshot();
}
~~~

Một lớp điều phối gọi `policyReader.snapshot()` một lần, nhận object bất biến rồi truyền object đó vào các phép tính trong cùng quyết định.

Điều này yêu cầu implementation của `snapshot()` thực sự trả **một bản chính sách nhất quán**: lấy từ một tham chiếu atomic tới snapshot bất biến, một phiên bản database đã commit hoặc một giao thức tương đương. Việc đọc nhiều field mutable rồi ghép vào record **không tự bảo đảm** mọi field từ cùng revision.

### Snapshot không phải lời bảo đảm quy tắc không đổi

Sau khi lấy snapshot, policy vẫn có thể được cập nhật. Lõi thuần chỉ quyết định **theo snapshot đã có**. Nếu quy tắc phải vẫn còn hiệu lực ở bước ghi, tầng transaction/commit cần xác minh revision hoặc chính sách thích hợp.

Đối với cache kết quả, một key bỏ `policyRevision` có thể khiến kết quả của chính sách cũ bị dùng cho chính sách mới. Vì vậy đưa phụ thuộc ẩn ra ngoài còn giúp thiết kế **khóa memoization chính xác**.

## 10. Biến toàn cục: đầu ra phụ thuộc lịch gọi

Một bộ đếm tĩnh:

~~~java
final class Sequence {
    static int nextId = 0;

    static int next() {
        return ++nextId;
    }
}
~~~

`next()` không nhận đối số nhưng mỗi lần trả một số khác. Khi nhiều thread cùng gọi, việc tăng `int` còn không nguyên tử, có thể mất cập nhật.

Đổi thành `AtomicInteger` sửa được vấn đề *atomic increment*, **không làm phương thức thuần**:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

final class AtomicSequence {
    static final AtomicInteger nextId =
            new AtomicInteger();

    static int next() {
        return nextId.incrementAndGet();
    }
}
~~~

`static final` cố định **tham chiếu tới AtomicInteger**, không cố định giá trị bên trong. Kết quả vẫn phụ thuộc số lời gọi trước và lịch thực thi.

Tách phép chuyển trạng thái:

~~~java
record Step(int issuedId, int nextState) {}

static Step nextFrom(int current) {
    int next = Math.addExact(current, 1);
    return new Step(next, next);
}
~~~

Cùng `current` cho cùng `Step`. Để phát số ID duy nhất giữa nhiều request, **bộ phối hợp vẫn phải quản lý cập nhật state bền vững/atomic**; pure transition không tự bảo đảm hai request không cùng đọc một trạng thái cũ.

## 11. Các dạng global state dễ bị bỏ sót

| Nguồn ngầm | Ví dụ | Cách giảm phụ thuộc ẩn ở lõi |
| --- | --- | --- |
| Mutable static field | `static Map`, `static int` | Truyền snapshot hoặc state |
| Singleton service | `Settings.getInstance()` | Biên đọc một snapshot có kiểu |
| ThreadLocal | `RequestContext.current()` | Đưa dữ liệu request thành tham số |
| Môi trường process | `System.getenv`, `System.getProperty` | Parse và validate cấu hình một lần |
| Default locale/timezone | `Locale.getDefault()` | Truyền `Locale`, `ZoneId` |
| Mutable object dùng chung | `Cart` bị cập nhật qua alias | Dùng value object bất biến/copy |
| Cache | `memo.get` trả value mutable/stale | Rõ vòng đời cache, key và value |
| Database session | Repository trong singleton | Gọi ở biên, đưa data vào lõi |
| Logger/metrics | `logger.info`, `counter.inc` | Đưa quan sát ra lớp điều phối |

Đây không phải kết luận **mọi** global state đều luôn sai. Những bảng hằng bất biến hoặc bảng chữ số không đổi có thể dùng như một phần định nghĩa thuật toán. Vấn đề là **giá trị có thể thay đổi hoặc phụ thuộc thế giới ngoài**, và output/effect không được thể hiện rõ.

Ví dụ `static final Map` **chưa chắc bất biến**, nếu Map được tạo mutable. Một `Map.copyOf` chỉ sao chép cấu trúc Map và không deep-copy các value mutable; nếu kết quả dựa vào nội dung mutable lồng bên trong thì vẫn có phụ thuộc ẩn.

## 12. Phụ thuộc gián tiếp và ảnh hưởng đến hợp thành hàm

Giả sử:

~~~java
// Phác họa:
static long finalPrice(Order order) {
    long subtotal = calculateSubtotal(order);
    return applyDiscount(subtotal);
}
~~~

Nếu `calculateSubtotal` thuần nhưng `applyDiscount` đọc `GlobalPolicy.current()`, thì **finalPrice không thuần**. Tính thuần của một phép hợp thành cần các bước thực sự không đọc/ghi trạng thái ẩn.

Sơ đồ:

~~~text
f(x) = g(h(x))

h: X -> Y           thuần
g: Y -> Z           đọc global config
------------------------------------
f: X -> Z           cũng có phụ thuộc ẩn
~~~

Một thiết kế thay thế:

~~~java
static long applyDiscount(
        long subtotalCents,
        int discountPercent
) {
    if (subtotalCents < 0
            || discountPercent < 0
            || discountPercent > 100) {
        throw new IllegalArgumentException("Sai miền");
    }

    long discount = Math.multiplyExact(
            subtotalCents, (long) discountPercent
    ) / 100L;

    return Math.subtractExact(subtotalCents, discount);
}
~~~

Tầng ngoài lấy `discountPercent`, rồi truyền tường minh vào từng phép quyết định. Sự hợp thành của các hàm thuần mới có thể được suy luận bằng thay thế biểu thức.

Lưu ý công thức này dùng phép chia nguyên **làm tròn xuống cho số dương** và có thể gặp overflow ở phép nhân lớn. Trong nghiệp vụ tiền tệ thật phải chọn quy tắc làm tròn/miền số có hợp đồng rõ, không lấy “thuần” làm lý do bỏ qua tính đúng.

## 13. State mutation có thể bị giấu trong chính tham số

Một hàm không đọc global có thể vẫn không thuần nếu sửa đầu vào:

~~~java
import java.util.List;

static int sumAndClear(List<Integer> values) {
    int total = values.stream()
            .mapToInt(Integer::intValue)
            .sum();

    values.clear(); // Tác dụng phụ lên caller.
    return total;
}
~~~

Nếu người gọi giữ tham chiếu `values`, họ quan sát được danh sách bị xóa. Đưa List vào chữ ký **không tự biến thao tác thành thuần**.

Hàm thuần:

~~~java
static int sum(List<Integer> values) {
    return values.stream()
            .mapToInt(Integer::intValue)
            .sum();
}
~~~

Hàm này không sửa list, nhưng nếu caller **sửa list đồng thời** khi đang tính, đầu vào hiệu dụng không còn ổn định. Trong test, nên truyền dữ liệu bất biến (ví dụ `List.copyOf`) để tránh aliasing; với phần tử mutable cần bất biến sâu hoặc copy phù hợp.

Một record có field `final` vẫn có thể chứa `ArrayList` hoặc `AtomicInteger`; những object đó là nguồn trạng thái mà phép tính có thể đọc qua tham số.

## 14. Bảng quyết định: truyền giá trị hay inject interface?

Không có một kiểu thiết kế bắt buộc cho mọi trường hợp.

| Bài toán | Ở lớp biên | Ở lõi tính toán |
| --- | --- | --- |
| Kiểm tra hạn | Inject `Clock`, gọi `instant()` | Nhận `Instant evaluatedAt` |
| Chọn xác suất | Sở hữu RNG, lấy bucket | Nhận `int bucket` |
| Định giá | Đọc/validate policy snapshot | Nhận `PricingPolicy` bất biến |
| Chuyển trạng thái | Đọc state, commit state mới | Nhận state cũ, trả state mới |
| Sinh UUID | Gọi `UUID.randomUUID()` nếu cần | Nhận UUID đã có khi tính decision |
| Chuẩn hóa văn bản | Đọc locale/rule version | Nhận dữ liệu locale/rule cần thiết |

**Dependency injection** giải quyết vấn đề *lấy năng lực từ đâu và thay thế được không*. **Truyền giá trị vào hàm thuần** giải quyết vấn đề *quyết định này phụ thuộc vào dữ liệu nào*. Hai cách bổ sung nhau, không mâu thuẫn.

Hệ thống có thể dùng dependency injection trong application service và truyền snapshot vào domain function; không cần “thuần hóa” tầng giao tiếp HTTP/DB bằng cách giả vờ nó không làm I/O.

## 15. Kiểm thử bốn nguồn phụ thuộc ẩn

Ví dụ các kiểm tra nên được thực hiện mà không cần đồng hồ thật hoặc RNG thật:

| Nguồn | Test cần có |
| --- | --- |
| Đồng hồ | Trước, đúng và sau hạn; timezone và DST nếu liên quan |
| Ngẫu nhiên | Bucket 0, 99, ngay trước/sau ngưỡng rollout |
| Cấu hình | Hai revision cho output khác; snapshot hợp lệ; lỗi parse ở biên |
| Global state | Hai lần với cùng input không đổi output; state không bị sửa ngầm |
| Tính hợp thành | Cùng dữ liệu qua nhiều bước cho kết quả tương đương |
| Concurrency | Không phụ thuộc thứ tự callback; cập nhật state được commit an toàn |

Property-based testing có thể sinh hàng trăm giá trị `bucket`, ngày tháng hoặc cấu hình trong miền, rồi kiểm tra invariants. Nhưng **chạy nhiều mẫu ngẫu nhiên không thay test cố định cho ngưỡng quan trọng**.

Ví dụ property đơn giản:

~~~java
for (int bucket = 0; bucket < 100; bucket++) {
    assert chosen(0, bucket) == false;
    assert chosen(100, bucket) == true;
}

for (int percent = 0; percent <= 100; percent++) {
    int accepted = 0;
    for (int bucket = 0; bucket < 100; bucket++) {
        if (chosen(percent, bucket)) {
            accepted++;
        }
    }
    assert accepted == percent;
}
~~~

Test này không thử RNG có phân phối đều; nó kiểm tra **hợp đồng quyết định** trên toàn bộ 100 bucket.

## 16. Lỗi thường gặp khi “cố định” nguồn phụ thuộc

- **Clock cố định:** test ổn định, nhưng service vẫn có lời gọi đọc Clock. Nếu muốn hàm thuần, cần chuyển `Instant` vào input.
- **Random có seed:** tái hiện chuỗi khi cùng thứ tự, nhưng RNG state vẫn thay đổi. Test đồng thời có thể phân phối giá trị cho các request khác nhau.
- **Config singleton không đổi trong test:** test dễ vượt qua nhưng production reload config. Đừng suy ra hàm thuần chỉ từ một môi trường bất biến.
- **Static final:** cố định tham chiếu, không cố định nội dung Map/List/Atomic.
- **Dùng mock cho mọi thứ:** mock cho biết cách orchestration gọi dependency, nhưng công thức nghiệp vụ có thể kiểm tra trực tiếp bằng dữ liệu.
- **Cache kết quả:** cache không loại bỏ phụ thuộc thời gian/cấu hình. Nếu key không chứa các chiều ảnh hưởng kết quả, có thể trả sai.
- **Gọi getCurrent... trong helper:** các helper tiện ích vẫn là nguồn hiệu ứng dù không có từ “I/O” trong tên.
- **Truyền object dịch vụ thay dữ liệu:** nếu lõi nhận `ConfigService` rồi tự gọi `current()`, phụ thuộc ẩn về thời điểm vẫn tồn tại trong phép quyết định.

Lựa chọn phù hợp là **làm rõ vị trí thao tác có hiệu ứng** chứ không chỉ đổi nơi lưu một instance Clock/Random.

## 17. Ví dụ Java 17 hoàn chỉnh: quyết định khuyến mãi không có phụ thuộc ẩn

Bài toán: một chương trình xét quyền nhận **ưu đãi thử nghiệm** từ bốn dữ kiện: mức chi tiêu, thời hạn chương trình, tỷ lệ rollout và một giá trị bucket từ 0 đến 99. Trong ứng dụng thật, đồng hồ, RNG và chính sách được lấy từ môi trường; phần quyết định nghiệp vụ không cần tự đọc những nguồn đó.

Lưu đoạn mã thành tệp `OfferDecisionDemo.java` để biên dịch và chạy với Java 17:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Objects;
import java.util.Random;
import java.util.function.Supplier;
import java.util.random.RandomGenerator;

public class OfferDecisionDemo {

    record Request(
            String userId,
            long spendCents,
            Instant expiresAt
    ) {
        Request {
            Objects.requireNonNull(userId, "userId");
            Objects.requireNonNull(expiresAt, "expiresAt");

            if (userId.isBlank() || spendCents < 0) {
                throw new IllegalArgumentException(
                        "Yêu cầu không hợp lệ");
            }
        }
    }

    record Rules(
            long minimumSpendCents,
            int rolloutPercent,
            long rewardCents,
            String revision
    ) {
        Rules {
            Objects.requireNonNull(revision, "revision");

            if (minimumSpendCents < 0
                    || rolloutPercent < 0
                    || rolloutPercent > 100
                    || rewardCents < 0
                    || revision.isBlank()) {
                throw new IllegalArgumentException(
                        "Quy tắc không hợp lệ");
            }
        }
    }

    record Facts(
            Request request,
            Rules rules,
            Instant evaluatedAt,
            int bucket
    ) {
        Facts {
            Objects.requireNonNull(request, "request");
            Objects.requireNonNull(rules, "rules");
            Objects.requireNonNull(evaluatedAt, "evaluatedAt");

            if (bucket < 0 || bucket >= 100) {
                throw new IllegalArgumentException(
                        "Bucket ngoài [0,99]");
            }
        }
    }

    enum Rejection {
        EXPIRED,
        BELOW_MINIMUM,
        NOT_SELECTED
    }

    sealed interface Decision permits Granted, Rejected {}

    record Granted(
            String userId,
            long rewardCents,
            String ruleRevision
    ) implements Decision {}

    record Rejected(Rejection reason)
            implements Decision {}

    // LÕI THUẦN: chỉ quyết định từ Facts có sẵn.
    static Decision decide(Facts facts) {
        Objects.requireNonNull(facts, "facts");

        if (!facts.evaluatedAt()
                .isBefore(facts.request().expiresAt())) {
            return new Rejected(Rejection.EXPIRED);
        }

        if (facts.request().spendCents()
                < facts.rules().minimumSpendCents()) {
            return new Rejected(Rejection.BELOW_MINIMUM);
        }

        if (facts.bucket()
                >= facts.rules().rolloutPercent()) {
            return new Rejected(Rejection.NOT_SELECTED);
        }

        return new Granted(
                facts.request().userId(),
                facts.rules().rewardCents(),
                facts.rules().revision()
        );
    }

    // BỘ PHỐI HỢP: sở hữu nguồn có hiệu ứng.
    static final class OfferCoordinator {
        private final Clock clock;
        private final RandomGenerator random;
        private final Supplier<Rules> rulesSource;

        OfferCoordinator(
                Clock clock,
                RandomGenerator random,
                Supplier<Rules> rulesSource
        ) {
            this.clock = Objects.requireNonNull(clock);
            this.random = Objects.requireNonNull(random);
            this.rulesSource =
                    Objects.requireNonNull(rulesSource);
        }

        Decision evaluate(Request request) {
            Objects.requireNonNull(request);

            // Chụp từng đầu vào một lần ở ranh giới.
            Rules rules = Objects.requireNonNull(
                    rulesSource.get()
            );
            Instant now = clock.instant();
            int bucket = random.nextInt(100);

            Facts facts = new Facts(
                    request,
                    rules,
                    now,
                    bucket
            );

            return decide(facts);
        }
    }

    public static void main(String[] args) {
        Clock fixedClock = Clock.fixed(
                Instant.parse("2026-12-07T11:00:00Z"),
                ZoneOffset.UTC
        );

        Rules snapshot = new Rules(
                50_000L,
                100,
                5_000L,
                "policy-v7"
        );

        OfferCoordinator service = new OfferCoordinator(
                fixedClock,
                new Random(12345L),
                () -> snapshot
        );

        Request eligible = new Request(
                "user-001",
                80_000L,
                Instant.parse("2026-12-08T00:00:00Z")
        );

        Request tooSmall = new Request(
                "user-002",
                10_000L,
                Instant.parse("2026-12-08T00:00:00Z")
        );

        System.out.println(service.evaluate(eligible));
        // Granted[userId=user-001, rewardCents=5000,
        //         ruleRevision=policy-v7]

        System.out.println(service.evaluate(tooSmall));
        // Rejected[reason=BELOW_MINIMUM]

        // Kiểm tra trực tiếp lõi không cần Clock/Random thật:
        Facts pureInput = new Facts(
                eligible,
                snapshot,
                fixedClock.instant(),
                99
        );

        Decision first = decide(pureInput);
        Decision second = decide(pureInput);
        System.out.println(first.equals(second)); // true
    }
}
~~~

### Điểm thiết kế cần chú ý

| Thành phần | Vai trò | Thuần? |
| --- | --- | --- |
| `Request` | Dữ liệu yêu cầu, kiểm tra điều kiện miền | Là value object bất biến |
| `Rules` | Snapshot quy tắc và revision | Là value object bất biến |
| `Facts` | Đầu vào đầy đủ cho phép quyết định | Là value object bất biến |
| `decide(Facts)` | Kiểm tra hết hạn, chi tiêu và bucket | **Có**, trên input hợp lệ |
| `Clock.instant()` | Lấy thời gian hiện tại | **Không** với clock môi trường |
| `RandomGenerator.nextInt(100)` | Tiến trạng thái RNG hoặc lấy entropy | **Không** |
| `rulesSource.get()` | Đọc nguồn quy tắc hiện hành | **Không được giả định thuần** |
| `OfferCoordinator.evaluate` | Gọi các nguồn rồi chuyển dữ liệu cho core | **Không** |

Trong `main`, tỷ lệ rollout là 100%, nên mọi bucket hợp lệ được chọn nếu qua hai điều kiện đầu. Nhờ vậy, output của lời gọi minh họa không phụ thuộc giá trị ngẫu nhiên cụ thể. **Đây không phải cơ chế cấp quyền**; các quyết định bảo mật phải có chính sách khác, không lấy RNG tùy tiện.

### Điều gì xảy ra nếu chính sách thay đổi?

Nếu `rulesSource.get()` đọc chính sách từ nguồn có reload, lần evaluate sau có thể dùng một `Rules` khác. Điều này phù hợp với vai trò của *orchestrator*, nhưng không làm `decide(Facts)` đổi kết quả trên **cùng giá trị Facts**.

Nếu một quy trình yêu cầu nhiều bước cùng nhìn một bản Rules, hãy lấy snapshot **một lần** ở ranh giới rồi truyền tới các bước. Nếu cần tính đúng ở thời điểm ghi, tầng ghi phải kiểm tra lại điều kiện/version phù hợp; snapshot không khóa thế giới lại.

## 18. Kiểm thử phần lõi mà không cần mock framework

Với `decide(Facts)`, các trường hợp biên trở thành giá trị đầu vào.

~~~java
// Đặt những đoạn này trong cùng lớp OfferDecisionDemo
// hoặc trong test có quyền truy cập vào các kiểu.

Instant deadline = Instant.parse("2026-12-07T12:00:00Z");

Rules rules = new Rules(50_000L, 50, 5_000L, "v1");

Request request = new Request(
        "u-1", 80_000L, deadline
);

Facts before = new Facts(
        request,
        rules,
        Instant.parse("2026-12-07T11:59:59Z"),
        49
);

Facts atDeadline = new Facts(
        request, rules, deadline, 49
);

Facts notSelected = new Facts(
        request,
        rules,
        Instant.parse("2026-12-07T11:59:59Z"),
        50
);

assert decide(before).equals(
        new Granted("u-1", 5_000L, "v1")
);

assert decide(atDeadline).equals(
        new Rejected(Rejection.EXPIRED)
);

assert decide(notSelected).equals(
        new Rejected(Rejection.NOT_SELECTED)
);
~~~

Các test không cần chờ một giây thật, không cần kiểm soát seed của RNG, không cần sửa environment variable và không phụ thuộc một singleton toàn cục.

Nên kiểm tra đủ:

1. **Thời gian:** trước hạn, đúng hạn, sau hạn.
2. **Chi tiêu:** dưới, đúng và trên ngưỡng.
3. **Bucket:** 0, 99, đúng ngưỡng rollout và ngay trước ngưỡng.
4. **Cấu hình:** revision thay đổi, rollout 0%, rollout 100%.
5. **Tiền điều kiện:** bucket -1 hoặc 100 bị từ chối; dữ liệu thiếu không qua constructor.
6. **Tính xác định:** cùng Facts cho hai Decision bằng nhau theo `equals`.

Trong Java, từ khóa `assert` chỉ chạy khi bật `-ea`. Với project thật có thể dùng JUnit assertions để không phụ thuộc cờ runtime.

## 19. Kiểm thử bộ phối hợp khác với kiểm thử lõi

`OfferCoordinator` không thuần, nhưng **có thể kiểm thử xác định** nhờ inject fake dependency.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Random;

Clock fixed = Clock.fixed(
        Instant.parse("2026-12-07T11:00:00Z"),
        ZoneOffset.UTC
);

Rules rules = new Rules(0L, 100, 1_000L, "test-v1");

OfferCoordinator coordinator = new OfferCoordinator(
        fixed,
        new Random(111L),
        () -> rules
);
~~~

Với `rolloutPercent=100` và request hợp lệ trước hạn, việc seed RNG giúp tái hiện luồng thực thi, nhưng bản thân policy không phụ thuộc bucket trong trường hợp này.

Muốn kiểm tra **lớp biên thực sự lấy đúng một snapshot**, có thể dùng fake `Supplier<Rules>` đếm số lời gọi. Đó là một **side effect bên trong fixture test**, không có nghĩa ta nên đưa counter vào lõi miền:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

AtomicInteger reads = new AtomicInteger();

Supplier<Rules> source = () -> {
    reads.incrementAndGet();
    return rules;
};

// Khi truyền source vào coordinator và gọi evaluate một lần,
// có thể xác nhận reads.get() == 1.
~~~

Nên giữ các test riêng cho hai mục tiêu:

- **Core tests:** xác minh quy tắc giá trị, không cần mock/Clock/Random.
- **Coordinator tests:** xác minh lấy đúng dữ liệu, thứ tự gọi, xử lý lỗi gateway, mapping response và các thao tác I/O.

Một mock không thể chứng minh công thức nghiệp vụ đúng cho mọi trường hợp; một core property cũng không thể chứng minh cổng database hoặc việc gửi thông báo đã hoạt động.

## 20. Hình thức TypeScript tương đương

Nguyên lý không phụ thuộc Java. Trong TypeScript, nguồn ẩn thường là `Date.now()`, `Math.random()` hoặc biến module-level.

Phản ví dụ:

~~~ts
function shouldOfferWrong(expiresAtMs: number): boolean {
  return Date.now() < expiresAtMs && Math.random() < 0.3;
}
~~~

Cùng tham số `expiresAtMs` có thể cho hai kết quả khác nhau vì thời gian và RNG.

Phiên bản có đầu vào rõ:

~~~ts
type OfferFacts = Readonly<{
  expiresAtMs: number;
  evaluatedAtMs: number;
  random01: number;
  rollout: number;
}>;

function shouldOffer(facts: OfferFacts): boolean {
  const { expiresAtMs, evaluatedAtMs, random01, rollout } = facts;

  if (
    !Number.isFinite(expiresAtMs) ||
    !Number.isFinite(evaluatedAtMs) ||
    !Number.isFinite(random01) ||
    !Number.isFinite(rollout) ||
    random01 < 0 ||
    random01 >= 1 ||
    rollout < 0 ||
    rollout > 1
  ) {
    throw new RangeError("Đầu vào ngoài miền");
  }

  return evaluatedAtMs < expiresAtMs && random01 < rollout;
}

const facts: OfferFacts = {
  expiresAtMs: 1_000,
  evaluatedAtMs: 999,
  random01: 0.2,
  rollout: 0.3
};

console.log(shouldOffer(facts)); // true
console.log(shouldOffer(facts)); // true
~~~

Từ khóa `Readonly` trong TypeScript hạn chế việc gán lại thuộc tính **ở mức kiểu tĩnh**; nó không tự đóng băng object lúc chạy và không bảo đảm bất biến sâu. Với input gồm mảng hoặc object lồng, cần có chính sách bất biến runtime nếu muốn một lời gọi thuần có đầu vào ổn định.

Phần điều phối bên ngoài có thể xây `OfferFacts` bằng `Date.now()` và `Math.random()`. Chính sự phân ranh đó khiến core có thể test độc lập trên các giá trị tự tạo.

## 21. Retry, concurrency và tính nhất quán: purity giúp suy luận, không thay thế cơ chế điều phối

Một lỗi thường bị bỏ sót là **lấy dữ liệu “hiện tại” nhiều lần** trong cùng một workflow:

~~~text
Request bắt đầu
  |
  +--> Clock.now() tại bước A
  |
  +--> Config.current() tại bước B
  |
  +--> Random.next() tại bước C
  |
  +--> Config.current() tại bước D (có thể khác B)
  |
  '--> Ghi quyết định dựa trên dữ kiện pha trộn
~~~

Thiết kế tốt hơn khi hợp đồng cần một snapshot:

~~~text
Request
  |
  +--> lấy now một lần
  +--> lấy Rules snapshot một lần
  +--> lấy random bucket theo chính sách một lần
  |
  v
Facts bất biến
  |
  v
decide(Facts)        <-- thuần, có thể gọi lại để so sánh
  |
  v
Decision
  |
  v
commit / response    <-- quản lý I/O, timeout, retry riêng
~~~

Lấy snapshot giúp tính nhất quán **trong phép quyết định**, nhưng không tự bảo đảm rằng:

- Số lượng hàng còn đủ khi commit.
- Một mã khuyến mãi chưa bị vô hiệu hóa ở database.
- Hai request không dùng cùng một mã duy nhất.
- Một email chỉ gửi đúng một lần.
- Một retry không tạo giao dịch trùng.

Các vấn đề này cần ranh giới transaction, optimistic locking, idempotency hoặc outbox theo nghiệp vụ. Lõi thuần giúp ta tách phần **đúng về quy tắc** khỏi phần **an toàn của việc thực thi hiệu ứng**.

### Biến toàn cục và lịch thực thi

`AtomicInteger.incrementAndGet()` tránh mất cập nhật cho bộ đếm, nhưng **không bảo đảm giá trị gắn với một request không phụ thuộc thứ tự các thread**. Nếu cần ID ổn định theo request, có thể lấy ID ở biên hoặc dùng cơ chế bền vững trước khi quyết định; không giả định atomicity đồng nghĩa determinism.

## 22. Quan sát, log và thiết kế dữ liệu cho audit

Logging và metrics cũng là các hiệu ứng có thể quan sát. Nếu hàm lõi ghi log trong mỗi lần gọi:

~~~java
// Không nên đưa vào lõi thuần:
// logger.info("Đang tính ưu đãi cho " + userId);
~~~

việc gọi lại hàm để so sánh, shrink property-based test hoặc memoize có thể tạo số log khác nhau. Tốt hơn là:

1. Lõi trả `Decision` chứa mã lý do hoặc các dữ liệu giải thích **cần thiết**.
2. Bộ phối hợp quyết định log/audit theo chính sách.
3. Adapter xử lý correlation ID, định dạng, sampling và lọc dữ liệu nhạy cảm.

~~~text
Pure core:
  decide(Facts) -> Rejected(EXPIRED)

Imperative shell:
  audit.write(requestId, "EXPIRED")
~~~

**Không đưa mọi dữ liệu người dùng vào Decision chỉ để log tiện.** Cần kiểm soát quyền và giảm dữ liệu nhạy cảm.

Một sự kiện miền được **tạo dưới dạng dữ liệu** có thể là kết quả thuần; việc **publish sự kiện** là hiệu ứng riêng. Đừng dùng cache/memoization để quyết định có bỏ qua nghĩa vụ audit hay không.

## 23. Khi nào nên để phụ thuộc ở biên thay vì biến mọi thứ thành tham số?

Nếu một tác vụ chỉ đơn thuần trả thời gian hiện tại cho API, việc bọc `Instant.now()` thành một hàm chuyên biệt ở tầng adapter là hợp lý; không cần cố “thuần hóa” bản thân khái niệm hiện tại bằng thêm hàng loạt kiểu.

Tương tự, một phương thức gửi email vốn có hiệu ứng theo định nghĩa. Có thể tách **hàm tạo nội dung email** thành thuần, nhưng **gửi email** vẫn là một cổng I/O.

| Nhu cầu | Điều nên tách | Điều không cần giả vờ thuần |
| --- | --- | --- |
| Gửi email | Tạo subject/body thuần từ input | Kết nối mail gateway và gửi |
| Ghi database | Tính state mới từ state cũ | Transaction, commit, retry |
| Giá hiện tại | Tính giá từ snapshot policy | Lấy policy từ remote config |
| Mã ngẫu nhiên | Chọn quy tắc từ giá trị random | Sinh entropy/cấp phát ID |
| Báo cáo | Tính dữ liệu báo cáo | Ghi file hoặc HTTP response |

Mục tiêu là **giao diện có hợp đồng chính xác** và **ranh giới trách nhiệm rõ**, không phải giảm số lần nhìn thấy từ khóa `new`, `static` hay `void`.

## 24. Những sai lầm thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “Hàm static là hàm thuần.” | Static vẫn có thể đọc Clock, global config hay mutation. |
| “Nhận một Clock qua constructor thì method đã thuần.” | Lời gọi `clock.instant()` vẫn phụ thuộc trạng thái nguồn. |
| “Cùng seed nghĩa mọi lần `Random.nextInt` cho cùng số.” | Cùng seed tái hiện **chuỗi**, RNG vẫn có state thay đổi. |
| “Fixed seed phù hợp để tạo token bảo mật.” | Không; cần nguồn mật mã phù hợp và thiết kế bảo mật riêng. |
| “Config là hằng vì lúc test không đổi.” | Production có thể reload; phụ thuộc vẫn cần thể hiện. |
| “`static final Map` luôn bất biến.” | Final giữ tham chiếu, Map có thể mutable. |
| “Đưa List vào tham số làm phép tính thuần.” | Hàm còn có thể sửa List hoặc đọc List đang bị sửa đồng thời. |
| “AtomicInteger làm giá trị xuất ra độc lập thứ tự luồng.” | Atomicity không bảo đảm ánh xạ request → số cố định. |
| “Lõi có snapshot là hệ thống đã nhất quán tuyệt đối.” | Snapshot chỉ cho một quyết định; commit vẫn có thể xung đột. |
| “Inject mock làm mọi kiểm thử đầy đủ.” | Cần test quy tắc độc lập và test hiệu ứng/tích hợp. |
| “Đọc cấu hình trong helper không phải phụ thuộc ẩn.” | Phụ thuộc ẩn có thể đi qua nhiều tầng gọi. |
| “Memoize giải quyết tính không xác định.” | Cache theo key thiếu thời gian/rule còn có thể trả sai. |
| “Log trong map/decide không ảnh hưởng purity.” | Log là tác dụng phụ có thể quan sát. |
| “Mọi hàm có tác dụng phụ đều phải bị cấm.” | Hệ thống cần hiệu ứng; vấn đề là ranh giới và hợp đồng. |

## 25. Checklist khi phát hiện một hàm khó kiểm thử

1. **Cùng input có thể cho output khác không?** Nếu có, tìm nguồn phụ thuộc ẩn.
2. **Hàm có sửa state bên ngoài hoặc tham số không?** Nhìn cả object mutable lồng bên trong.
3. **Có đồng hồ/locale/timezone mặc định không?** Đưa thời điểm và zone đúng nghĩa miền vào input.
4. **Có RNG stateful không?** Tách nguồn random khỏi phép quyết định, bảo vệ nhu cầu mật mã.
5. **Có config bị đọc lặp không?** Dùng snapshot nhất quán, version và validation ở biên.
6. **Có static/singleton/ThreadLocal không?** Phân biệt hằng bất biến với trạng thái thay đổi.
7. **Có phụ thuộc qua helper không?** Truy dấu call graph tới nguồn cuối.
8. **Hàm có thực sự thuần khi nhận value object không?** Kiểm tra aliasing và deep immutability.
9. **Đã có test trước/đúng/sau ngưỡng chưa?** Không phụ thuộc sleep hoặc random may rủi.
10. **Bộ phối hợp có lỗi/tác dụng phụ riêng cần test không?** Bao gồm retry, concurrency và transaction.
11. **Có dữ liệu nào thuộc quyền/ngữ cảnh người dùng không?** Tránh trộn tenant, locale, policy khi cache/ghi log.
12. **Đã nêu rõ ranh giới điều kiện đúng chưa?** Purity không thay thế correctness của nghiệp vụ.

## 26. Bài tập vận dụng

**Bài 1 — nhận diện phụ thuộc.** Hàm `isLate(deadline)` gọi `Instant.now()`. Nêu tham số ẩn và viết lại chữ ký để hàm thuần.

**Bài 2 — ngưỡng thời gian.** Với hạn `2026-12-07T12:00:00Z`, viết test cho trước, đúng và sau hạn. Tại sao test không nên gọi `Thread.sleep`?

**Bài 3 — Clock injection.** Phân biệt hai phương thức: `expired(deadline, now)` và `service.expired(deadline)` với injected Clock. Phương thức nào thuần theo tham số giá trị?

**Bài 4 — ngày địa phương.** Vì sao cần `ZoneId` khi tính “hết hạn vào cuối ngày 07/12”? Chọn kiểu Java phù hợp.

**Bài 5 — RNG.** Viết hàm `chosen(percent, bucket)` và kiểm tra ngưỡng 0%, 30%, 100% trên toàn bộ bucket 0..99.

**Bài 6 — seeded random.** Dùng `new Random(123L)` hai lần để tạo hai chuỗi; điều kiện nào giúp chuỗi khớp? Điều gì xảy ra nếu hai thread gọi chung một RNG theo thứ tự khác?

**Bài 7 — chuyển trạng thái RNG.** Giải thích vì sao `nextBucket(state) -> (bucket, nextState)` thuần nhưng `rng.nextInt(100)` không thuần theo kiểu giá trị.

**Bài 8 — cấu hình.** Refactor hàm `shippingFeeWrong` đang đọc `System.getProperty` để nhận `ShippingPolicy`. Nêu test cho dưới/đúng/trên ngưỡng.

**Bài 9 — torn snapshot.** Một service đọc mức phí v7 và ngưỡng v8. Vì sao có thể sai nghiệp vụ? Thiết kế cách lấy một snapshot nhất quán.

**Bài 10 — global counter.** Chỉ ra hai vấn đề riêng của `static int counter++`: thay đổi trạng thái và race. `AtomicInteger` giải quyết vấn đề nào?

**Bài 11 — object mutable.** `record Key(List<String> items)` có tự bảo đảm List bất biến không? Nếu một hàm nhận Key nhưng caller sửa List bên ngoài thì điều gì xảy ra?

**Bài 12 — hợp thành.** `f(x)=g(h(x))`, `h` thuần nhưng `g` đọc remote flag. `f` có thuần không? Refactor để chuyển flag thành tham số.

**Bài 13 — kiểm thử core.** Với `OfferDecisionDemo.decide`, viết test cho `EXPIRED`, `BELOW_MINIMUM`, `NOT_SELECTED` và `Granted`. Vì sao không cần RNG thật?

**Bài 14 — kiểm thử shell.** Inject fixed Clock, seeded Random và Supplier đếm số lần gọi. Phân biệt điều test này chứng minh với test luật nghiệp vụ của core.

**Bài 15 — TypeScript.** Refactor hàm dùng `Date.now()` và `Math.random()` thành hàm nhận `evaluatedAtMs` và `random01`; kiểm tra điều kiện biên.

**Bài 16 — purity và I/O.** Một hàm tạo nội dung email thuần, còn một hàm gửi email gọi network. Hãy đặt chúng vào functional core/imperative shell.

**Bài 17 — cache.** Vì sao memoization theo `orderId` có thể sai nếu phép tính còn phụ thuộc policy revision, thời gian và tenant? Đề xuất khóa đầy đủ.

**Bài 18 — concurrency.** Hai request cùng quyết định hợp lệ trên một snapshot tồn kho cũ. Purity của hàm quyết định đã đủ để tránh bán vượt kho chưa? Cần gì ở bước ghi?

### Gợi ý đối chiếu

1. `now` là input ẩn; nhận `Instant evaluatedAt`.
2. Dùng ba `Instant` cố định và điều kiện so sánh theo hợp đồng; tránh sleep gây flaky test.
3. Hàm nhận hai `Instant` là pure; method đọc Clock vẫn là lớp biên dù inject được.
4. Ngày là `LocalDate`, chuyển `Instant` theo `ZoneId`; giờ địa phương có thể khác nhau.
5. Bucket hợp lệ 0..99, chọn khi `bucket < percent`, bảo đảm biên 0/100.
6. Cùng seed + cùng chuỗi lời gọi/thứ tự; RNG có state, thứ tự đồng thời có thể khác.
7. State là input/output của hàm, không thay đổi ngoài; object Random tự tiến state.
8. Tạo policy bất biến, test giá dưới/đúng/trên threshold bằng dữ liệu cố định.
9. Phải chụp một policy version nhất quán tại biên, không ghép field từ hai revision.
10. AtomicInteger tránh một số race cập nhật, nhưng output vẫn phụ thuộc lịch gọi.
11. Record chỉ giữ final reference; cần defensive copy và bảo vệ phần tử mutable.
12. Không; đưa flag/policy snapshot vào input của `g` và `f`.
13. Dùng Facts với bucket/thời điểm cố định; kiểm tra Decision bằng `equals`.
14. Xác minh orchestration gọi dependency đúng; không chứng minh mọi quy tắc của lõi.
15. Truyền thời gian và random như số, validate miền, kiểm tra ngưỡng chính xác.
16. Core tính subject/body; shell gọi mail gateway và xử lý lỗi/retry.
17. Key cần đủ những chiều làm output đổi, bảo vệ phân quyền và version.
18. Chưa; cần transaction, kiểm tra version/tồn kho hoặc cơ chế ghi có điều kiện.

---

**Ghi nhớ:** Một hàm đọc **đồng hồ, RNG, cấu hình đang thay đổi hoặc biến toàn cục** đang nhận các đầu vào ẩn, ngay cả khi chữ ký của nó không nói tới chúng. Để suy luận theo phong cách hàm, hãy **đưa các dữ kiện ảnh hưởng kết quả thành giá trị tường minh**, giữ chúng bất biến trong một phép quyết định và tách phần lấy dữ liệu khỏi phần tính toán. `Clock`, `Random`, `ConfigGateway` và các port khác có thể được inject để dễ kiểm thử **bộ phối hợp**; lõi thuần nên nhận `Instant`, bucket, snapshot policy và state đã có. Tính thuần làm quy tắc dễ kiểm thử và hợp thành hơn, nhưng không thay thế các yêu cầu bảo mật, giao dịch, concurrency và quản lý hiệu ứng của hệ thống thật.




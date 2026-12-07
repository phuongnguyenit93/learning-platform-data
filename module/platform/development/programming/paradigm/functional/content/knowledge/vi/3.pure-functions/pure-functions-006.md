# Đưa phụ thuộc ẩn thành tham số để kiểm soát hành vi

Một hàm nhìn có vẻ chỉ nhận **giá trị đơn hàng** nhưng mỗi lần chạy lại cho kết quả khác nhau. Nguyên nhân có thể không nằm ở tham số đơn hàng: hàm lén đọc **đồng hồ hệ thống**, **biến cấu hình toàn cục**, **ngôn ngữ mặc định**, **người dùng đang đăng nhập**, **bộ sinh số ngẫu nhiên** hoặc **cơ sở dữ liệu**. Những dữ liệu bên ngoài chữ ký được gọi là **phụ thuộc ẩn** (*hidden dependencies*). Khi chúng thay đổi mà người gọi không biết, hành vi của hàm khó dự đoán, tái hiện và kiểm thử.

Trong lập trình hàm (Functional Programming), một hướng thiết kế quan trọng là **đưa các yếu tố quyết định kết quả vào danh sách tham số một cách tường minh**. Chẳng hạn, thay vì để hàm tính giá tự hỏi “bây giờ là mấy giờ?”, tầng điều phối lấy thời điểm rồi truyền vào hàm. Thay vì đọc tỷ lệ thuế từ singleton, hàm nhận **chính sách tính thuế** đã được xác định. Thay vì gọi một API trong lúc tính quyết định, hàm nhận dữ liệu đã tải và trả lại quyết định cần thực thi.

Tư duy này liên quan trực tiếp tới **pure function**, **dữ liệu bất biến**, **referential transparency** và **kiểm soát tác dụng phụ** trong module **FUNCTIONAL_PROGRAMMING**. Mục tiêu không phải thêm một tham số vào mọi hàm bằng mọi giá. Mục tiêu là phân biệt rõ **dữ liệu đầu vào**, **năng lực thực hiện hiệu ứng** và **ranh giới chịu trách nhiệm lấy dữ liệu từ thế giới bên ngoài**.

Các ví dụ chính dùng **Java 8+**; một số đoạn TypeScript minh họa cách áp dụng tư duy tương tự trong môi trường JavaScript. Ví dụ ghi rõ khi nào là chương trình hoàn chỉnh và khi nào chỉ là phác thảo API.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện các dạng phụ thuộc ẩn: thời gian, random, cấu hình, locale, timezone, environment, global mutable state, ThreadLocal, database, network và security context.
2. Phân biệt **tham số hóa một giá trị đã được lấy** với **tiêm một nhà cung cấp/năng lực có thể tạo tác dụng phụ**.
3. Chuyển một hàm phụ thuộc đồng hồ hoặc cấu hình toàn cục thành hàm tính toán **xác định theo tham số**.
4. Phân biệt **sự tái lập trong kiểm thử** với **tính thuần túy thật sự**.
5. Dùng mô hình **functional core / imperative shell** để tách đọc I/O khỏi ra quyết định và thực thi tác dụng phụ.
6. Thiết kế context bất biến hợp lý, tránh đối tượng context khổng lồ hoặc service locator ẩn.
7. Kiểm thử tình huống biên mà không chỉnh đồng hồ hệ thống, đổi locale toàn tiến trình hoặc khởi động database.
8. Phân tích tác động của cách làm này đến đồng thời, cache, độ tin cậy, quyền truy cập và hiệu năng.

## 1. Một hàm thực sự phụ thuộc vào những gì?

Xét cách viết:

~~~java
static boolean canUseCoupon(Coupon coupon) {
    return System.currentTimeMillis() <
        coupon.getExpirationEpochMillis();
}
~~~

Chữ ký chỉ cho thấy **Coupon**. Nhưng kết quả còn phụ thuộc vào **thời điểm gọi**. Với cùng một coupon, lời gọi trước lúc hết hạn trả true; lời gọi sau đó trả false.

Có thể mô tả chính xác hơn:

~~~text
Chữ ký đang công bố:
  canUseCoupon(coupon) -> boolean

Sự phụ thuộc thực tế:
  canUseCoupon(coupon, thời_điểm_hệ_thống) -> boolean
~~~

Nếu đưa thời điểm thành giá trị đầu vào, việc tính toán trở nên rõ:

~~~java
import java.time.Instant;
import java.util.Objects;

static boolean canUseCoupon(
        Instant expiresAt, Instant now) {
    Objects.requireNonNull(expiresAt, "expiresAt");
    Objects.requireNonNull(now, "now");
    return now.isBefore(expiresAt);
}
~~~

Ở đây chính sách được công bố là **hết hạn tại đúng thời điểm expiresAt**, tức khoảng hiệu lực không bao gồm điểm kết thúc. Nếu nghiệp vụ muốn khuyến mại vẫn hợp lệ tại thời điểm bằng expiresAt, điều kiện phải đổi và được kiểm thử. Điểm quan trọng là **ranh giới thời gian là một quy tắc nghiệp vụ, không phải chi tiết ngẫu nhiên của đồng hồ**.

~~~java
Instant expiresAt =
    Instant.parse("2026-12-07T09:00:00Z");

boolean before = canUseCoupon(
    expiresAt, Instant.parse("2026-12-07T08:59:59Z")
);
boolean atBoundary = canUseCoupon(
    expiresAt, Instant.parse("2026-12-07T09:00:00Z")
);

System.out.println(before);     // true
System.out.println(atBoundary); // false
~~~

**Giờ kiểm thử không bị ảnh hưởng** bởi thời gian thực, đồng hồ máy, timezone mặc định hoặc tốc độ chạy test.

### 1.1. Mô hình đầu vào hiển thị và đầu vào thực tế

~~~mermaid
flowchart LR
    A["Đầu vào công bố: Coupon"] --> F["Hàm tính"]
    B["Đồng hồ ẩn"] --> F
    C["Cấu hình toàn cục"] --> F
    D["Ngữ cảnh người dùng"] --> F
    F --> R["Kết quả khó tái hiện"]
~~~

Tham số hóa sẽ thay đổi ranh giới:

~~~mermaid
flowchart LR
    A["Shell: đọc giờ / config / identity"] --> B["Context bất biến"]
    C["Dữ liệu domain"] --> D["Pure core"]
    B --> D
    D --> E["Kết quả / quyết định"]
~~~

Hàm trong core không cần biết **dữ liệu đến từ đâu**; nó chỉ biết **cần những giá trị gì** để đưa ra quyết định.

### 1.2. Hai câu hỏi để tìm phụ thuộc ẩn

Hãy hỏi:

1. Nếu gọi **cùng chữ ký với cùng giá trị đầu vào** ở hai máy, hai thời điểm hoặc hai user khác nhau, kết quả có thể đổi không?
2. Hàm có thể **đọc hoặc sửa thứ gì ngoài các giá trị tham số được phép** mà người gọi không nhìn thấy qua hợp đồng không?

Nếu có, hãy điều tra. Không phải mọi biến đổi đều là lỗi: ghi log và gọi mạng có thể là công việc chính của một chức năng. Nhưng đó là **hiệu ứng cần có ranh giới rõ**, thay vì bị giấu dưới tên một hàm tưởng như chỉ tính toán.

## 2. Những nguồn phụ thuộc ẩn hay gặp

| Nguồn | Ví dụ Java | Thông tin hoặc hiệu ứng bị che | Cách làm rõ |
| --- | --- | --- | --- |
| Đồng hồ | System.currentTimeMillis(), Instant.now() | Thời điểm hiện tại | Truyền Instant hoặc LocalDate đã chốt |
| Random | Math.random(), new Random() bên trong | Trạng thái/bits ngẫu nhiên | Truyền kết quả rút thăm hoặc random source có giao thức |
| Cấu hình | System.getProperty(), singleton Config | Tham số runtime đổi theo môi trường | Truyền policy/config snapshot bất biến |
| Environment | System.getenv() | Biến môi trường tiến trình | Đọc ở entrypoint, truyền giá trị đã validate |
| Locale | Locale.getDefault() | Quy tắc format/so sánh ký tự | Truyền Locale/collation policy |
| Timezone | ZoneId.systemDefault() | Cách diễn giải ngày giờ địa phương | Truyền ZoneId |
| Ngữ cảnh user | ThreadLocal, SecurityContextHolder | Danh tính và quyền hiện tại | Xác thực tại biên, truyền actor/permissions có kiểm soát |
| Feature flag | FlagClient.isEnabled() | Phiên bản, tỷ lệ rollout, trạng thái remote | Chốt flag snapshot / truyền quyết định đã đánh giá |
| Database | Repository.findById() trong phép tính | I/O, dữ liệu ngoài, lỗi kết nối | Tải trước tại shell, truyền domain snapshot |
| HTTP | api.getRate() | Network, latency, lỗi và timeout | Adapter tải tỷ giá, core nhận tỷ giá cụ thể |
| Biến static mutable | GlobalState.currentTaxRate | Trạng thái thay đổi bởi phần khác | Tham số bất biến, loại bỏ global mutable |
| Dữ liệu mutable được chia sẻ | List/Map truyền vào nhưng bị sửa qua alias | Trạng thái tại thời điểm đọc | Snapshot/ownership/defensive copy |

Không nên giải quyết tất cả các hàng bằng cùng một mẫu “thêm interface”. **Giá trị dữ liệu**, **quy tắc tính toán**, **đồng hồ** và **cổng I/O** có bản chất khác nhau. Bảng chỉ giúp xác định **đâu là đầu vào thật sự** để chọn ranh giới thích hợp.

### 2.1. Phụ thuộc trực tiếp và phụ thuộc gián tiếp

Một hàm không trực tiếp gọi Instant.now vẫn có thể phụ thuộc vào thời gian thông qua hàm khác:

~~~java
static boolean eligible(Order order) {
    return policyService.isEligible(order);
}

// Nếu policyService.isEligible đọc Clock hoặc database,
// eligible vẫn có phụ thuộc gián tiếp.
~~~

Không có một phép kiểm tra cú pháp đơn giản nào chứng minh hàm là pure. Cần xem **toàn bộ đồ thị lời gọi được dùng trong phép tính** hoặc thiết kế một hợp đồng rõ về tác dụng phụ.

### 2.2. Thế nào là một hàm thuần túy?

Trong mô hình lý tưởng, hàm thuần túy có hai thuộc tính:

- **Kết quả phụ thuộc chỉ vào giá trị đầu vào**: cùng đầu vào luôn cho cùng kết quả quan sát được.
- **Không có tác dụng phụ quan sát được ra bên ngoài**: không sửa shared state, không ghi file, không gửi yêu cầu mạng, không đọc trạng thái tiến triển từ môi trường.

Một hàm có thể sử dụng **biến mutable cục bộ** trong implementation mà vẫn thuần túy về mặt quan sát nếu nó không làm thay đổi gì bên ngoài và kết quả chỉ phụ thuộc đầu vào bất biến.

~~~java
static long sum(long[] numbers) {
    long result = 0L;
    for (long value : numbers) {
        result = Math.addExact(result, value);
    }
    return result;
}
~~~

Hàm này **chỉ có thể được coi là xác định theo dữ liệu đầu vào** khi nội dung mảng không bị bên khác sửa đồng thời trong quá trình gọi. Tham số tên numbers không tự bảo đảm bất biến sâu. Nếu có quyền sửa mảng ở nơi khác, phải quản lý ownership hoặc copy dữ liệu.

### 2.3. Referential transparency là tiêu chí mạnh hơn “test dễ”

Giả sử một biểu thức f(x) có thể được thay bằng giá trị đã tính mà không đổi hành vi quan sát được. Đó là trực giác của **referential transparency**. Ví dụ:

~~~java
static int doubleOf(int x) {
    return x * 2;
}

int a = doubleOf(7) + doubleOf(7); // 28
int b = 14 + 14;                   // 28
~~~

Với hàm đọc đồng hồ, hai lời gọi có thể lấy hai thời điểm khác nhau. Thay một lời gọi bằng giá trị của lời gọi kia có thể đổi kết quả. Tính **tái lập được với một mock** hữu ích, nhưng **không tự động chứng minh** hàm production đã đạt referential transparency.

## 3. Đưa thời gian thành dữ liệu đầu vào

Thời gian là ví dụ điển hình vì nó thay đổi ngay cả khi không ai sửa dữ liệu nghiệp vụ.

### 3.1. Cách viết phụ thuộc đồng hồ toàn cục

~~~java
import java.time.LocalDate;

static boolean isLate(LocalDate dueDate) {
    LocalDate today = LocalDate.now();
    return today.isAfter(dueDate);
}
~~~

Hàm không nhận giá trị today, nhưng lại dùng nó để quyết định trả về. Kiểm thử ngày cuối năm, qua năm mới hoặc ngày đặc biệt dễ trở nên giòn nếu dựa vào đồng hồ thực.

### 3.2. Đưa giá trị ngày đã chốt vào hàm

~~~java
import java.time.LocalDate;
import java.util.Objects;

static boolean isLate(
        LocalDate dueDate, LocalDate today) {
    Objects.requireNonNull(dueDate, "dueDate");
    Objects.requireNonNull(today, "today");
    return today.isAfter(dueDate);
}
~~~

~~~java
LocalDate dueDate = LocalDate.of(2026, 12, 7);

System.out.println(isLate(
    dueDate, LocalDate.of(2026, 12, 7)
)); // false

System.out.println(isLate(
    dueDate, LocalDate.of(2026, 12, 8)
)); // true
~~~

Hàm chỉ so sánh hai giá trị bất biến. Test không đợi tới ngày mai hay sửa thời gian hệ điều hành.

### 3.3. Ai chịu trách nhiệm lấy thời điểm?

Một adapter ở ranh giới ứng dụng lấy thời điểm một lần:

~~~java
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;

final class DueDateApplicationService {
    private final Clock clock;
    private final ZoneId businessZone;

    DueDateApplicationService(
            Clock clock, ZoneId businessZone) {
        this.clock = clock;
        this.businessZone = businessZone;
    }

    boolean isInvoiceLate(LocalDate dueDate) {
        LocalDate today = LocalDate.now(
            clock.withZone(businessZone)
        );
        return DueDateRules.isLate(dueDate, today);
    }
}

// Giả định DueDateRules là class chứa phương thức
// isLate(LocalDate, LocalDate) ở ví dụ trước.
~~~

**Application service không thuần túy**, vì đọc clock. **DueDateRules.isLate** có thể thuần túy vì chỉ nhận hai ngày đã biết. Hai tầng có trách nhiệm khác nhau, được hiển thị ngay trong sơ đồ phụ thuộc.

### 3.4. Tiêm Clock khác với tiêm Instant

~~~java
import java.time.Clock;
import java.time.Instant;

static boolean expiredWithClock(
        Instant deadline, Clock clock) {
    return !Instant.now(clock).isBefore(deadline);
}

static boolean expiredWithValue(
        Instant deadline, Instant now) {
    return !now.isBefore(deadline);
}
~~~

**expiredWithClock** dễ kiểm thử hơn khi dùng Clock.fixed, nhưng về nguyên tắc nó vẫn **đọc một nguồn trạng thái thời gian**. Nếu truyền Clock.systemUTC, hai lời gọi cùng deadline/clock object có thể trả khác nhau.

**expiredWithValue** nhận Instant bất biến. Với cùng deadline và now, kết quả xác định. Vì vậy:

| Cách | Tăng khả năng kiểm thử? | Pure theo tham số? | Dùng ở đâu? |
| --- | --- | --- | --- |
| Instant.now() bên trong core | Khó | Không | Nên tránh trong core quyết định |
| Truyền Clock rồi gọi Instant.now(clock) | Có | Không nói chung | Adapter/orchestrator, mã cần đọc thời gian |
| Truyền Instant now đã đọc trước | Có | Có nếu phần logic còn lại thuần túy | Core xử lý quy tắc thời gian |

Một **Clock.fixed** là cách rất tốt để kiểm thử adapter. Nhưng bản chất của **Clock abstraction** là quyền truy cập thời gian, không phải một giá trị thời gian cụ thể.

### 3.5. Thời gian tức thời và ngày nghiệp vụ

**Instant** là một thời điểm trên dòng thời gian UTC; **LocalDate** là ngày theo một lịch, không mang timezone; **ZoneId** giúp xác định ngày hoặc giờ địa phương ứng với một Instant.

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

Instant instant = Instant.parse(
    "2026-12-31T18:00:00Z"
);

LocalDate utcDate = instant.atZone(
    ZoneId.of("UTC")
).toLocalDate();

LocalDate vietnamDate = instant.atZone(
    ZoneId.of("Asia/Ho_Chi_Minh")
).toLocalDate();

System.out.println(utcDate);     // 2026-12-31
System.out.println(vietnamDate); // 2027-01-01
~~~

Nếu **hết hạn theo ngày địa phương**, hàm nghiệp vụ phải biết zone hoặc nhận LocalDate đã được suy ra theo zone nghiệp vụ. Không phụ thuộc vào ZoneId.systemDefault của máy chạy service vì service khác có thể đặt timezone khác.

### 3.6. Chốt thời gian một lần hay đọc lại nhiều lần?

Trong một quy trình tính báo giá, đọc now ở mỗi dòng sản phẩm có thể khiến hai dòng sử dụng hai thời điểm và hai chính sách ưu đãi khác nhau gần thời khắc hết hạn.

~~~java
Instant pricingTime = clock.instant();

for (OrderLine line : lines) {
    decisions.add(
        pricingRules.quote(line, pricingTime)
    );
}
~~~

Mã trên là **phác thảo**: OrderLine, pricingRules và decisions do ứng dụng định nghĩa. Chốt pricingTime giúp cùng một yêu cầu có **một điểm tham chiếu thời gian**. Tuy nhiên, giao dịch thật phải chỉ rõ **thời điểm nào có hiệu lực pháp lý/nghiệp vụ**. Thời gian lấy lúc nhận request không nhất thiết phù hợp cho bước xác nhận thanh toán diễn ra vài phút sau.

### 3.7. Đồng hồ không bảo đảm tính nhất quán giao dịch

Ngay cả khi logic dùng Instant tường minh, dữ liệu ở database có thể thay đổi giữa lúc kiểm tra và lúc ghi. Đây là vấn đề **time-of-check/time-of-use**, transaction hoặc versioning. Việc tham số hóa now giải quyết **khả năng xác định phép tính**, không tự giải quyết **giao dịch và tính mới của dữ liệu**.

## 4. Cấu hình, chính sách và feature flag phải có ranh giới

### 4.1. Đọc cấu hình động bên trong phép tính

~~~java
static long applyDiscount(long amountMinor) {
    int percent = Integer.parseInt(
        System.getProperty("discount.percent", "0")
    );
    return amountMinor * (100 - percent) / 100;
}
~~~

Hàm này có nhiều vấn đề: phần trăm được lấy từ **system properties**, có thể thay đổi giữa các lần gọi, không xác thực miền 0..100, và phép nhân long có thể overflow.

### 4.2. Chuyển chính sách thành giá trị bất biến

~~~java
final class DiscountPolicy {
    private final int percent;

    DiscountPolicy(int percent) {
        if (percent < 0 || percent > 100) {
            throw new IllegalArgumentException(
                "Percent phải từ 0 đến 100"
            );
        }
        this.percent = percent;
    }

    int percent() {
        return percent;
    }
}

static long discountAmount(
        long amountMinor, DiscountPolicy policy) {
    if (amountMinor < 0L) {
        throw new IllegalArgumentException(
            "Amount âm"
        );
    }
    long numerator = Math.multiplyExact(
        amountMinor, policy.percent()
    );
    return numerator / 100L; // Làm tròn xuống đơn vị nhỏ nhất.
}
~~~

**Làm tròn xuống** ở đây là lựa chọn nghiệp vụ của ví dụ với amount không âm. Hệ thống tiền tệ thực cần quy định rõ đơn vị nhỏ nhất, cách xử lý số âm, thuế/phí và trường hợp phép nhân tràn.

### 4.3. Chốt cấu hình thành snapshot

Tầng ứng dụng có thể nạp Config từ file, environment hoặc remote service, kiểm tra tính hợp lệ, chuyển thành **DiscountPolicy** rồi truyền tới core. Nếu cấu hình có thể được cập nhật trong thời gian chạy, phải công bố **phiên bản/snapshot nào** được dùng cho từng request hoặc phép tính.

~~~text
Config nguồn (mutable / remote)
   |
   | đọc + validate ở adapter
   v
DiscountPolicy(percent=15) bất biến
   |
   | truyền như dữ liệu
   v
Pure discountAmount(amount, policy)
~~~

Điều này cũng giúp tái hiện sự cố: log **policyVersion hoặc ruleId** trong event/audit (không cần log bí mật), sau đó kiểm thử lại cùng input và rule version. Không nên chỉ biết “sử dụng cấu hình hiện hành” khi cần đối chiếu một phép tính cũ.

### 4.4. Feature flag có thể phụ thuộc user và thời điểm

~~~java
// Tránh nếu muốn pure decision:
// if (globalFlags.isEnabled("new-pricing")) {
//     return computeNewPrice(order);
// }
~~~

Flag có thể khác theo user, tenant, percentage rollout, ứng dụng hoặc thời điểm. Đánh giá flag ở **shell**, rồi truyền một quyết định hoặc một policy bất biến:

~~~java
static long calculate(
        OrderInput order, boolean newPricingEnabled) {
    return newPricingEnabled
        ? newPricing(order)
        : legacyPricing(order);
}
~~~

Các hàm và OrderInput trong ví dụ là phác thảo, chưa khai báo class. Một boolean có thể đủ cho một quyết định đơn giản; nếu cần nhiều flag và phiên bản, dùng **kiểu policy rõ tên** thay vì boolean không có ý nghĩa.

### 4.5. Không biến môi trường thành tham số khổng lồ

Một hàm tính tiền không cần cả **ApplicationConfig** chứa thông tin SMTP, token API, tên database và flags không liên quan. Chỉ truyền **những dữ liệu có ý nghĩa với phép tính**: DiscountPolicy, TaxPolicy, CurrencyPolicy… và giữ bí mật ở tầng I/O.

Một context tham số quá lớn là một dạng **phụ thuộc ẩn trong một chiếc hộp**: chữ ký có một biến context nhưng từ đó code có thể gọi tới bất kỳ service nào. Tính rõ ràng đến từ **phạm vi và kiểu dữ liệu**, không chỉ từ số tham số.

## 5. Randomness: truyền kết quả ngẫu nhiên hay truyền nguồn sinh số?

Ngẫu nhiên cũng là một loại dữ liệu đến từ bên ngoài hàm. Một trò chơi, cơ chế phân chia thử nghiệm A/B hoặc mô phỏng Monte Carlo có thể cần random; không nhất thiết coi random là xấu. Điều cần xác định là **ngẫu nhiên xuất hiện tại đâu** và **lần chạy có thể tái hiện theo hợp đồng nào**.

### 5.1. Gọi Math.random bên trong hàm quyết định

~~~java
static boolean winsLottery() {
    return Math.random() < 0.05;
}
~~~

Hàm không có tham số, nhưng kết quả phụ thuộc vào nguồn ngẫu nhiên dùng chung. Không thể kiểm tra chắc chắn nhánh thắng/thua bằng một bộ dữ liệu đầu vào.

### 5.2. Đưa mẫu random thành một giá trị

~~~java
static boolean winsLottery(double draw) {
    if (!Double.isFinite(draw) ||
        draw < 0.0 || draw >= 1.0) {
        throw new IllegalArgumentException(
            "draw phải thuộc [0,1)"
        );
    }
    return draw < 0.05;
}

System.out.println(winsLottery(0.01)); // true
System.out.println(winsLottery(0.50)); // false
~~~

Giờ đây **quy tắc trúng thưởng** là một hàm thuần túy: với draw cụ thể, kết quả rõ ràng. Tầng I/O hoặc orchestration chịu trách nhiệm tạo draw từ bộ sinh số được chọn và ghi lại những thông tin cần thiết để tái hiện khi nghiệp vụ cho phép.

### 5.3. Truyền Random object khác với truyền draw

~~~java
import java.util.Random;

static boolean winsLottery(Random random) {
    return random.nextDouble() < 0.05;
}
~~~

Đây là kiểu **dependency injection**: không còn khởi tạo Random ẩn bên trong và test có thể truyền một nguồn tùy biến. Tuy nhiên, Random **có trạng thái tiến triển**. Gọi hai lần với cùng object Random có thể cho hai kết quả khác nhau. Vì vậy hàm này **dễ kiểm thử hơn nhưng không thuần túy theo ý nghĩa cùng tham số object luôn cùng kết quả**.

Ngay cả khi Random được tạo với một seed cố định:

~~~java
Random random = new Random(42L);
boolean first = winsLottery(random);
boolean second = winsLottery(random);
~~~

Chuỗi kết quả có thể tái hiện nếu điều kiện sử dụng như nhau, nhưng trạng thái bộ sinh vẫn tiến triển. Với concurrent access, lịch gọi còn có thể ảnh hưởng thứ tự mẫu mà mỗi tác vụ nhận được.

### 5.4. Threading random state như dữ liệu

Trong các ngôn ngữ hoặc thư viện FP, có thể biểu diễn việc rút số theo dạng:

~~~text
drawRandom(seed) -> (draw, nextSeed)

gameRule(player, draw) -> Decision
~~~

Ví dụ TypeScript thuần túy về mặt cấu trúc:

~~~typescript
type RngState = Readonly<{ seed: number }>;
type DrawResult = Readonly<{
  value: number;
  next: RngState;
}>;

// Bộ sinh đồng dư tuyến tính đơn giản chỉ minh họa state threading.
// KHÔNG dùng cho mật mã, token bảo mật hoặc xổ số có giá trị thật.
function nextDraw(state: RngState): DrawResult {
  const nextSeed =
    (Math.imul(state.seed, 1664525) + 1013904223) >>> 0;
  return {
    value: nextSeed / 4294967296,
    next: { seed: nextSeed }
  };
}

const first = nextDraw({ seed: 42 });
const second = nextDraw(first.next);
console.log(first.value, second.value);
~~~

Khi seed/state là giá trị đầu vào tường minh, quá trình chuyển state có thể **xác định**, không dựa vào biến toàn cục. Đây là ví dụ **mô hình hóa trạng thái**, không phải đề xuất dùng thuật toán đồng dư này cho bảo mật hay fairness tài chính.

### 5.5. Yêu cầu bảo mật của randomness là một vấn đề riêng

**SecureRandom** và nguồn entropy mật mã cần cho token, khóa và secret. Đừng chuyển sang một PRNG seed cố định trong production chỉ để đạt tính tái lập, vì có thể khiến kết quả dự đoán được. Một thiết kế an toàn tách:

- **Shell bảo mật** tạo token bằng nguồn entropy phù hợp.
- **Pure core** xác thực các thuộc tính của token hoặc quyết định dựa trên giá trị đã tạo.
- **Test** thay thế adapter tạo token bằng nguồn giả có kiểm soát.

Tính thuần túy và khả năng kiểm thử **không được đánh đổi an toàn của nguồn ngẫu nhiên**.

## 6. Locale, timezone và cách diễn giải dữ liệu

Một phụ thuộc ẩn có thể không xuất hiện như API mạng hay đồng hồ; nó nằm trong **quy ước ngôn ngữ**. Hàm format tiền hoặc chuẩn hóa chuỗi có thể cho kết quả khác nhau theo locale mặc định của tiến trình.

### 6.1. toLowerCase không truyền Locale

~~~java
static String normalizeKey(String text) {
    return text.toLowerCase();
}
~~~

Trong Java, String.toLowerCase() không có tham số sử dụng **default locale**, nên hàm có thể cho các kết quả khác nhau với một số chữ cái ở các locale khác nhau. Ví dụ nổi tiếng là chữ **I** trong tiếng Thổ Nhĩ Kỳ.

Nếu xử lý **mã kỹ thuật độc lập ngôn ngữ**:

~~~java
import java.util.Locale;
import java.util.Objects;

static String normalizeTechnicalCode(String raw) {
    Objects.requireNonNull(raw, "raw");
    return raw.trim().toLowerCase(Locale.ROOT);
}
~~~

**Locale.ROOT** làm rõ lựa chọn ngôn ngữ-trung tính. Nó không tự biến mọi phép chuẩn hóa Unicode thành hoàn hảo; nếu mã domain có yêu cầu ASCII, chuẩn hóa NFC hoặc so khớp case-folding phức tạp, cần quy tắc riêng.

### 6.2. Chuỗi phục vụ người dùng cần locale thật

~~~java
import java.text.NumberFormat;
import java.util.Locale;

static String formatAmount(
        long amount, Locale locale) {
    NumberFormat formatter =
        NumberFormat.getNumberInstance(locale);
    return formatter.format(amount);
}
~~~

**Locale là một giá trị đầu vào** quyết định định dạng. NumberFormat tạo mới bên trong hàm và không thoát ra ngoài; với cùng các tham số trong cùng cấu hình thư viện dữ liệu locale, kết quả thường xác định. Tuy nhiên, kết quả định dạng có thể thay đổi **giữa các phiên bản JDK/CLDR**; tính thuần túy lý tưởng và **tính tái lập qua mọi phiên bản runtime** không phải cùng một bảo đảm.

### 6.3. Locale không phải timezone

Locale giải quyết **quy ước ngôn ngữ/vùng**, còn ZoneId giải quyết **múi giờ và quy tắc chuyển đổi thời điểm**. Một ứng dụng có người dùng ngôn ngữ tiếng Anh nhưng hoạt động theo giờ Việt Nam có thể dùng:

~~~java
Locale displayLocale = Locale.ENGLISH;
ZoneId businessZone =
    ZoneId.of("Asia/Ho_Chi_Minh");
~~~

Không suy timezone từ locale một cách tùy tiện. Hãy đưa mỗi giá trị vào đúng phép tính cần nó.

### 6.4. Tác động tới cache và chữ ký hàm

Nếu cache kết quả **formatAmount(amount, locale)** mà cache key chỉ gồm amount, người dùng locale khác có thể nhận định dạng sai. Khi biến phụ thuộc ẩn thành tham số, ta thấy rõ **mọi yếu tố ảnh hưởng kết quả phải nằm trong khóa cache**.

## 7. Ngữ cảnh người dùng và quyền hạn: đưa vào tham số nhưng không đánh mất niềm tin

User ID, tenant ID, role hay quyền truy cập có thể bị ẩn trong ThreadLocal, session toàn cục hoặc SecurityContext.

### 7.1. Ngữ cảnh ambient khiến logic khó hiểu

~~~java
// Phác thảo phụ thuộc ngữ cảnh ẩn:
static boolean canApprove(Invoice invoice) {
    String role = RequestContext.currentUserRole();
    return role.equals("MANAGER") &&
        invoice.getAmountMinor() <= 10_000_000L;
}
~~~

Một test muốn gọi canApprove phải cài RequestContext ẩn. Một async callback chạy ở thread khác có thể không kế thừa ThreadLocal như dự kiến. Cùng invoice trả về khác nhau theo ambient context.

### 7.2. Quyết định thuần túy nhận actor và policy

~~~java
import java.util.Objects;

final class ApprovalActor {
    final String userId;
    final boolean canApproveInvoices;

    ApprovalActor(
            String userId, boolean canApproveInvoices) {
        this.userId = Objects.requireNonNull(userId);
        this.canApproveInvoices = canApproveInvoices;
    }
}

static boolean canApprove(
        long invoiceMinor,
        ApprovalActor actor,
        long approvalLimitMinor) {
    Objects.requireNonNull(actor, "actor");
    if (invoiceMinor < 0L || approvalLimitMinor < 0L) {
        throw new IllegalArgumentException("Amount/limit âm");
    }
    return actor.canApproveInvoices &&
        invoiceMinor <= approvalLimitMinor;
}
~~~

Hàm này có đầu vào đủ để quyết định. Không đọc ThreadLocal hay database. Nhưng **ai tạo ApprovalActor là vấn đề bảo mật**.

### 7.3. Phụ thuộc tường minh không có nghĩa tin vào dữ liệu người gửi

Không nên để client tự gửi boolean canApproveInvoices=true rồi truyền thẳng vào core. Shell phải:

1. Xác thực danh tính bằng cơ chế đáng tin cậy.
2. Xác định quyền thực tế/giới hạn từ nguồn ủy quyền phù hợp.
3. Tạo **actor snapshot** hoặc quyết định quyền có provenance rõ.
4. Thực hiện kiểm soát quyền tại thời điểm hành động và ranh giới giao dịch cần thiết.

Một hàm thuần túy có thể trả về **Decision.ALLOW**, nhưng nó **không tự chứng minh actor snapshot còn mới** hoặc hành động đã được ủy quyền tại thời điểm ghi dữ liệu. Các yêu cầu như thu hồi quyền tức thời, tenant isolation hay chống race vẫn cần tầng bảo mật và persistence.

### 7.4. Multi-tenancy và data isolation

Truyền tenantId vào hàm giúp lựa chọn policy rõ ràng, nhưng truy vấn repository vẫn phải **áp dụng giới hạn tenant ở ranh giới dữ liệu**. Không được coi một tham số tenantId do người dùng gửi là biện pháp cách ly đủ mạnh.

### 7.5. Dữ liệu trace không phải đầu vào quyết định nghiệp vụ

CorrelationId, traceId hoặc span có thể cần để log/observability. Nếu chúng chỉ phục vụ giám sát, nên đưa vào **effectful shell** thay vì khiến phép tính giá phụ thuộc vào traceId vô nghĩa. Truyền mọi metadata qua mọi hàm có thể làm chữ ký phình to mà không tăng độ rõ.

## 8. I/O là năng lực gây hiệu ứng, không phải chỉ là một tham số khác

Hàm cần đọc dữ liệu từ database hoặc gọi HTTP không thể trở thành thuần túy **chỉ nhờ nhận Repository qua constructor**. Repository là **một năng lực truy cập thế giới bên ngoài**, có thể trả dữ liệu khác ở hai lần gọi, ném lỗi kết nối, block, ghi log hoặc thực hiện transaction.

### 8.1. Cách thiết kế giấu I/O trong hàm tính toán

~~~java
// Phác thảo API: repository là phụ thuộc bên ngoài.
static long calculateFinalPrice(String productId) {
    Product product = GlobalRepositories.products()
        .findById(productId);
    int taxPercent = GlobalConfig.taxPercent();
    return product.getPriceMinor()
        * (100L + taxPercent) / 100L;
}
~~~

Chữ ký chỉ có productId, nhưng thực tế cần một truy vấn database và một cấu hình. Những yếu tố này còn làm phát sinh lỗi: product không tồn tại, timeout, taxPercent ngoài miền, overflow.

### 8.2. Dependency injection làm phụ thuộc rõ hơn nhưng chưa tạo pure function

~~~java
interface ProductRepository {
    Product findById(String productId);
}

final class PriceService {
    private final ProductRepository repository;

    PriceService(ProductRepository repository) {
        this.repository = repository;
    }

    long calculate(String productId) {
        Product product = repository.findById(productId);
        return product.getPriceMinor();
    }
}
~~~

Ưu điểm: phụ thuộc repository đã lộ ra ở constructor; test có thể cung cấp fake. Tuy nhiên, **calculate** vẫn phụ thuộc vào nội dung database ở thời điểm gọi. Một fake ổn định chỉ giúp test deterministic, **không đổi bản chất I/O** của implementation production.

### 8.3. Tách đọc dữ liệu và quyết định nghiệp vụ

~~~java
// Phác thảo: OrderSnapshot và TaxPolicy là các giá trị
// bất biến đã được kiểm tra.
//
// Shell:
// OrderSnapshot order = repository.load(orderId);
// TaxPolicy policy = configLoader.taxPolicyFor(order);
// Quote quote = PricingRules.calculate(order, policy);
// repository.storeQuote(quote);
~~~

Hàm PricingRules.calculate không phải tự kết nối database hay biết URL cấu hình. Nó nhận các giá trị cần thiết, trả Quote. Shell chịu trách nhiệm **lỗi I/O, timeout, transaction, retry và side effects**.

### 8.4. Functional core / imperative shell

~~~mermaid
flowchart TB
    A["HTTP / CLI / Message"] --> B["Imperative shell"]
    B --> C["Đọc Clock / Config / Repo / Identity"]
    C --> D["Snapshot input bất biến"]
    D --> E["Functional core: Pure rules"]
    E --> F["Decision / Quote / Command"]
    F --> G["Imperative shell: ghi DB / gửi event"]
    G --> H["Response hoặc lỗi"]
~~~

Đây không có nghĩa core phải là một file duy nhất hoặc shell chỉ có vài dòng. **Ranh giới trách nhiệm** mới là điều cốt lõi:

- Shell có **quyền thực hiện hiệu ứng** và xử lý thất bại.
- Core chủ yếu **xử lý giá trị**, không tự đi tìm dữ liệu ẩn.
- Dữ liệu băng qua ranh giới nên có **kiểu, invariant, phiên bản và chính sách rõ ràng**.

### 8.5. Command hoặc decision thay vì thực thi ngay trong hàm

Trong hệ thống gửi thông báo, core có thể trả một mô tả hành động:

~~~java
final class NotificationDecision {
    final boolean shouldSend;
    final String messageTemplateId;

    NotificationDecision(boolean shouldSend, String template) {
        this.shouldSend = shouldSend;
        this.messageTemplateId = template;
    }
}

static NotificationDecision decideNotification(
        boolean customerOptedIn,
        boolean shipmentDelivered) {
    boolean send = customerOptedIn && shipmentDelivered;
    return new NotificationDecision(
        send,
        send ? "DELIVERED_NOTICE" : "NONE"
    );
}
~~~

Hàm **decideNotification** chỉ mô tả quyết định, không gửi email. Shell kiểm tra shouldSend rồi gọi adapter gửi thông báo, có idempotency key và retry policy nếu cần. Một phép tính thuần túy không tự bảo đảm mỗi email chỉ được gửi một lần: đó là hợp đồng của phần thực thi.

### 8.6. Đọc sớm chưa chắc là thiết kế đúng cho mọi nguồn

Đọc toàn bộ database vào RAM chỉ để core không gọi repository có thể rất tốn bộ nhớ. Cần áp dụng **ranh giới hiệu ứng ở đơn vị phù hợp**: nạp một Order aggregate, đọc theo batch, hoặc truyền từng immutable snapshot vào một pure transform trong streaming pipeline. Không phải “pure” đồng nghĩa “nạp tất cả dữ liệu trước”.

## 9. Tham số hóa giá trị khác với tiêm provider

Hai cách thường dùng:

~~~java
import java.time.Instant;
import java.util.function.Supplier;

static boolean expiredValue(
        Instant expiresAt, Instant now) {
    return !now.isBefore(expiresAt);
}

static boolean expiredProvider(
        Instant expiresAt, Supplier<Instant> clock) {
    return !clock.get().isBefore(expiresAt);
}
~~~

Với **expiredValue**, tất cả các đầu vào quyết định kết quả đều là giá trị bất biến. Với **expiredProvider**, kết quả phụ thuộc hành vi của Supplier. Một Supplier có thể trả cùng một Instant mãi mãi, nhưng cũng có thể đọc đồng hồ thực hoặc ném ngoại lệ.

### 9.1. Khi nào chọn tham số giá trị?

Chọn **giá trị** khi:

- Hàm cần **một snapshot** để đưa ra một quyết định.
- Muốn bảo đảm tất cả bước trong một lượt xử lý dùng chung thời điểm/policy.
- Cần cache và tái hiện kết quả theo input rõ.
- Không cần hỏi lại nguồn trong khi đang tính.

### 9.2. Khi nào chọn provider hoặc interface?

Chọn **provider/capability** khi:

- Một tác vụ có trách nhiệm **thực sự đọc thời gian nhiều lần** theo tiến trình.
- Cần truy cập database, HTTP, random hoặc I/O.
- Cần lazy loading ở đúng tầng điều phối.
- Cần fake hoặc stub để kiểm thử **vòng điều phối có hiệu ứng**.

Khi dùng provider, hãy gọi phần code đó là **effectful component** theo hợp đồng thay vì tuyên bố pure chỉ vì đã inject dependency.

### 9.3. “Dependency injection” là kỹ thuật tổ chức, không phải định nghĩa FP

Constructor injection, interface-based design hay service locator thường được dùng trong OO. Chúng có thể giúp phụ thuộc lộ ra, thay thế implementation và test dễ hơn. Nhưng:

~~~text
Inject DatabaseClient rồi query  -> Vẫn I/O.
Inject Clock rồi gọi instant()   -> Vẫn đọc thời gian.
Inject Random rồi nextInt()      -> Vẫn phụ thuộc state.
Truyền Instant đã biết           -> Có thể là pure.
Truyền Immutable PricingPolicy  -> Có thể là pure.
~~~

**Có thể là pure** vì còn phụ thuộc phần logic khác: nếu hàm sửa static field, ghi log hoặc thay đổi object đầu vào, việc đã truyền now/policy chưa đủ.

## 10. Thiết kế context vừa đủ rõ, vừa đủ gọn

Thêm từng phụ thuộc vào tham số giúp rõ nghĩa, nhưng hàm có 15 tham số nguyên thủy dễ gây nhầm vị trí. Giải pháp không nhất thiết là một đối tượng “chứa cả thế giới”.

### 10.1. Tạo context theo mục đích nghiệp vụ

~~~java
import java.time.Instant;
import java.util.Objects;

final class PricingContext {
    final Instant evaluatedAt;
    final DiscountPolicy discountPolicy;
    final String policyVersion;

    PricingContext(
            Instant evaluatedAt,
            DiscountPolicy discountPolicy,
            String policyVersion) {
        this.evaluatedAt = Objects.requireNonNull(evaluatedAt);
        this.discountPolicy =
            Objects.requireNonNull(discountPolicy);
        this.policyVersion =
            Objects.requireNonNull(policyVersion);
    }
}
~~~

Với cùng **Order** và **PricingContext bất biến**, kết quả của một pure pricing function có thể được tái hiện. **policyVersion** giúp truy vết. Nhưng chỉ chứa một mã version không đủ nếu nội dung policy đã thay đổi và không được lưu hoặc tái tạo.

### 10.2. Tránh biến context thành service locator

~~~java
// Anti-pattern phác thảo:
// long quote(Order order, ApplicationContext ctx) {
//     return ctx.database().query(...)
//         + ctx.clock().instant().toEpochMilli();
// }
~~~

Một tham số tên context có vẻ tường minh nhưng lại chứa **đầy quyền truy cập I/O và mutable state**. Hàm quote vẫn khó kiểm thử và không thể hiểu chỉ qua chữ ký. Hãy giới hạn context theo nhu cầu **dữ liệu cho quyết định**.

### 10.3. Tránh primitive obsession

~~~java
// Chữ ký khó đọc, dễ đảo vị trí:
// long quote(long amount, long expires, long now,
//            int percent, int tax, int zoneOffset);
~~~

Ưu tiên kiểu có ý nghĩa: **Money, Instant, DiscountPolicy, TaxPolicy, ZoneId**. Tạo value object khi nó bảo vệ một invariant hoặc làm rõ đơn vị; không cần bọc mọi số nguyên thành một class nếu không có lợi ích miền.

### 10.4. Context snapshot cần bất biến sâu

~~~java
import java.util.List;

final class UnsafeContext {
    final List<String> flags;

    UnsafeContext(List<String> flags) {
        this.flags = flags; // Alias mutable.
    }
}
~~~

Field final chỉ ngăn gán lại tham chiếu, không ngăn caller sửa List. Để một context có thể dùng cho phép tính pure theo nội dung, cần **sao chép phòng thủ**, và khi phần tử chứa mutable object cũng phải quản lý bất biến sâu:

~~~java
this.flags = java.util.Collections.unmodifiableList(
    new java.util.ArrayList<>(flags)
);
~~~

Khi các phần tử là String bất biến, bản sao và view không sửa được đáp ứng nhu cầu ở mức cấu trúc. Khi phần tử là Date hoặc object mutable, copy danh sách **chưa đủ**.

### 10.5. Context có thể mang phiên bản để chống nhầm cache

Một policy snapshot có thể mang policyVersion và nội dung chính sách bất biến. Khi memoize, khóa cache phải bao gồm mọi giá trị thật sự ảnh hưởng tới kết quả, không chỉ Order ID. Nếu flag, tax policy hay thời điểm khác mà cache key không đổi, kết quả có thể **sai do ẩn yếu tố quyết định**.

## 11. Chương trình Java 8 hoàn chỉnh: báo giá với thời điểm và chính sách tường minh

Ví dụ này kết hợp hai phụ thuộc ẩn thường gặp: **thời gian hiện tại** và **tỷ lệ giảm giá từ cấu hình**. Thay vì gọi đồng hồ hoặc đọc config trong phép tính, chúng ta tạo các giá trị đầu vào bất biến và truyền vào một hàm báo giá.

**Quy ước bài toán**:

- Giá và tổng là **số nguyên đơn vị tiền nhỏ nhất** của một loại tiền đã thống nhất trong ứng dụng.
- Số lượng và đơn giá không âm; số tiền sau giảm không âm.
- Mã khuyến mại có phần trăm nguyên từ 0 đến 100.
- Khuyến mại có hiệu lực **trước** expiresAt, **không bao gồm** expiresAt.
- Số tiền giảm làm tròn xuống đơn vị nhỏ nhất sau phép chia cho 100.
- Tràn số nguyên long là lỗi xác định, không âm thầm wraparound.
- Bài học không minh họa quy đổi ngoại tệ, thuế lũy tiến hoặc giao dịch thanh toán.

Đặt toàn bộ chương trình dưới đây trong file **ExplicitInputsDemo.java** nếu muốn biên dịch riêng bằng Java 8.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class ExplicitInputsDemo {
    static final class OrderDraft {
        final String id;
        final long unitPriceMinor;
        final int quantity;
        final Instant couponExpiresAt;

        OrderDraft(String id,
                   long unitPriceMinor,
                   int quantity,
                   Instant couponExpiresAt) {
            if (id == null || id.trim().isEmpty()) {
                throw new IllegalArgumentException("Order ID rỗng");
            }
            if (unitPriceMinor < 0L || quantity < 0) {
                throw new IllegalArgumentException(
                    "Giá hoặc số lượng âm"
                );
            }
            this.id = id;
            this.unitPriceMinor = unitPriceMinor;
            this.quantity = quantity;
            this.couponExpiresAt =
                Objects.requireNonNull(
                    couponExpiresAt, "couponExpiresAt"
                );
        }
    }

    static final class PricingPolicy {
        final int discountPercent;
        final String version;

        PricingPolicy(int discountPercent, String version) {
            if (discountPercent < 0 ||
                discountPercent > 100) {
                throw new IllegalArgumentException(
                    "Phần trăm không hợp lệ"
                );
            }
            if (version == null || version.trim().isEmpty()) {
                throw new IllegalArgumentException(
                    "Policy version rỗng"
                );
            }
            this.discountPercent = discountPercent;
            this.version = version;
        }
    }

    static final class PriceQuote {
        final String orderId;
        final String policyVersion;
        final long subtotalMinor;
        final long discountMinor;
        final long payableMinor;
        final boolean couponApplied;

        PriceQuote(String orderId, String policyVersion,
                   long subtotalMinor, long discountMinor,
                   long payableMinor, boolean couponApplied) {
            this.orderId = Objects.requireNonNull(orderId);
            this.policyVersion =
                Objects.requireNonNull(policyVersion);
            this.subtotalMinor = subtotalMinor;
            this.discountMinor = discountMinor;
            this.payableMinor = payableMinor;
            this.couponApplied = couponApplied;
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof PriceQuote)) return false;
            PriceQuote that = (PriceQuote) other;
            return subtotalMinor == that.subtotalMinor
                && discountMinor == that.discountMinor
                && payableMinor == that.payableMinor
                && couponApplied == that.couponApplied
                && orderId.equals(that.orderId)
                && policyVersion.equals(that.policyVersion);
        }

        @Override
        public int hashCode() {
            return Objects.hash(
                orderId, policyVersion, subtotalMinor,
                discountMinor, payableMinor, couponApplied
            );
        }
    }

    // Functional core: không gọi đồng hồ hoặc đọc config.
    static PriceQuote quote(
            OrderDraft order,
            PricingPolicy policy,
            Instant evaluatedAt) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(policy, "policy");
        Objects.requireNonNull(evaluatedAt, "evaluatedAt");

        long subtotal = Math.multiplyExact(
            order.unitPriceMinor, order.quantity
        );
        boolean active =
            evaluatedAt.isBefore(order.couponExpiresAt);
        long discount = active
            ? Math.multiplyExact(
                subtotal, policy.discountPercent
            ) / 100L
            : 0L;
        long payable = Math.subtractExact(
            subtotal, discount
        );

        return new PriceQuote(
            order.id,
            policy.version,
            subtotal,
            discount,
            payable,
            active
        );
    }

    // Imperative shell: Clock có thể tiến triển theo thời gian.
    static final class QuoteService {
        private final Clock clock;
        private final PricingPolicy policy;

        QuoteService(Clock clock, PricingPolicy policy) {
            this.clock = Objects.requireNonNull(clock);
            this.policy = Objects.requireNonNull(policy);
        }

        PriceQuote evaluate(OrderDraft order) {
            Instant now = clock.instant(); // Đọc đúng một lần.
            return quote(order, policy, now);
        }
    }

    public static void main(String[] args) {
        Instant expiry =
            Instant.parse("2026-12-07T10:00:00Z");
        Instant before =
            Instant.parse("2026-12-07T09:59:59Z");
        Instant atExpiry =
            Instant.parse("2026-12-07T10:00:00Z");

        OrderDraft order = new OrderDraft(
            "ORD-17", 1_250L, 3, expiry
        );
        PricingPolicy policy =
            new PricingPolicy(20, "discount-v3");

        PriceQuote first = quote(order, policy, before);
        PriceQuote repeated = quote(order, policy, before);
        PriceQuote expired =
            quote(order, policy, atExpiry);

        if (!first.equals(repeated)) {
            throw new AssertionError("Pure result không ổn định");
        }
        if (first.subtotalMinor != 3_750L ||
            first.discountMinor != 750L ||
            first.payableMinor != 3_000L ||
            !first.couponApplied) {
            throw new AssertionError("Giá ưu đãi sai");
        }
        if (expired.payableMinor != 3_750L ||
            expired.couponApplied) {
            throw new AssertionError(
                "Điều kiện ngày hết hạn sai"
            );
        }

        // Test shell bằng Clock.fixed, không đổi đồng hồ máy.
        Clock fixed = Clock.fixed(
            before, java.time.ZoneOffset.UTC
        );
        QuoteService service = new QuoteService(fixed, policy);
        if (!first.equals(service.evaluate(order))) {
            throw new AssertionError("Shell không đúng");
        }

        System.out.println(
            "PASS: đầu vào tường minh và phép tính ổn định"
        );
    }
}
~~~

### 11.1. Vì sao đây là một pure core?

**quote(order, policy, evaluatedAt)**:

1. Không gọi Instant.now, System.getenv, HTTP hay database.
2. Không ghi vào bất kỳ static field hoặc tham số nào.
3. Chỉ đọc các object input bất biến trong phạm vi ví dụ.
4. Với cùng ba giá trị, trả một PriceQuote **bằng giá trị**.
5. Có thể ném exception xác định đối với null, overflow hoặc invariant sai; để các lỗi dự kiến thành dữ liệu, có thể dùng Result ở cấp API khác.

**QuoteService.evaluate** không thuần túy vì đọc clock; nó là adapter có trách nhiệm cố định nơi lấy thời gian rồi gọi core. Nhờ ranh giới này, test của core không cần fake clock; test của shell có thể dùng Clock.fixed.

### 11.2. Chính sách rounding cũng phải tường minh

Phép chia nguyên trong ví dụ làm tròn xuống vì subtotal và percent không âm. Nếu ngân hàng, thuế hoặc tiền chiết khấu yêu cầu kiểu làm tròn khác, chính sách rounding cần được mô hình hóa và kiểm thử, có thể bằng BigDecimal với scale, RoundingMode và đơn vị tiền rõ ràng. Việc truyền policy mà bỏ qua rounding cũng có thể là một **phụ thuộc nghiệp vụ ngầm định** nếu yêu cầu không được công bố.

### 11.3. Có thể memoize quote không?

Có thể **nếu** input bất biến và khóa cache chứa đầy đủ nội dung quyết định: các trường của OrderDraft, các trường của PricingPolicy và evaluatedAt. Vì OrderDraft và PricingPolicy trong demo chưa override equals/hashCode, **không được mặc định dùng trực tiếp hai object đó làm khóa cache theo giá trị**; cần một key bất biến có equality đúng. Ngoài ra, dùng thời điểm now chi tiết đến nanosecond làm cache key có cardinality rất lớn; trước khi cache, cần quyết định phép tính có thể dựa vào **ngày hoặc khoảng thời gian hiệu lực** thay vì một Instant chính xác không. Không được làm tròn thời điểm tùy tiện nếu điều đó đổi ranh giới hết hạn.

### 11.4. Demo không thay thế transaction

Nếu policy bị thay giữa lúc báo giá và lúc thanh toán, service cần chính sách **giữ phiên bản quote**, thời gian hiệu lực và kiểm tra lại tại transaction. Demo chỉ mô tả **phép tính quyết định ở một thời điểm**, không giải quyết nguyên vẹn quy trình đặt hàng.

## 12. TypeScript: biến globals thành input rõ

Trong JavaScript/TypeScript, Date.now, Math.random, process.env, globalThis hoặc các singleton module có thể là phụ thuộc ẩn tương tự.

### 12.1. Trước và sau khi tham số hóa

~~~typescript
type Coupon = Readonly<{ expiresAtMs: number }>;

// Đọc đồng hồ ẩn:
function activeImplicit(coupon: Coupon): boolean {
  return Date.now() < coupon.expiresAtMs;
}

// Tính quyết định theo hai giá trị đã biết:
function activeExplicit(
  coupon: Coupon,
  nowMs: number
): boolean {
  if (!Number.isFinite(nowMs) ||
      !Number.isFinite(coupon.expiresAtMs)) {
    throw new Error("Thời gian không hợp lệ");
  }
  return nowMs < coupon.expiresAtMs;
}

const coupon: Coupon = { expiresAtMs: 2000 };
console.log(activeExplicit(coupon, 1999)); // true
console.log(activeExplicit(coupon, 2000)); // false
~~~

Readonly trong TypeScript là ràng buộc ở cấp **type checking**, không phải bảo đảm object bị đóng băng ở runtime. Nếu object bị mã JS khác sửa, hàm vẫn có nguy cơ quan sát giá trị thay đổi. Với dữ liệu ở biên, phải có **validation và ownership** rõ.

### 12.2. Đọc môi trường ở bootstrap

~~~typescript
type FeaturePolicy = Readonly<{
  enableNewPricing: boolean;
}>;

function price(
  subtotalMinor: number,
  policy: FeaturePolicy
): number {
  return policy.enableNewPricing
    ? subtotalMinor - 100
    : subtotalMinor;
}

// Shell đọc env/config, kiểm tra và dựng FeaturePolicy.
// Core chỉ nhận policy và subtotal.
~~~

Đoạn minh họa dùng number để tập trung vào dependencies. Khi xử lý **tiền hoặc số lớn**, phải xét giới hạn Number.MAX_SAFE_INTEGER và chính sách số học; TypeScript không tự có kiểu Money bất biến và chính xác.

### 12.3. Async function và pure transformation

~~~typescript
type User = Readonly<{
  id: string;
  points: number;
}>;

function eligibility(user: User, minPoints: number): boolean {
  return user.points >= minPoints;
}

async function checkEligibility(
  id: string,
  loadUser: (id: string) => Promise<User>,
  minPoints: number
): Promise<boolean> {
  const user = await loadUser(id);
  return eligibility(user, minPoints);
}
~~~

**eligibility** có thể pure. **checkEligibility** inject nguồn dữ liệu và chờ kết quả Promise, nhưng vẫn là thành phần có hiệu ứng vì loadUser có thể truy cập mạng, thay đổi hoặc thất bại. Việc viết async/await hoặc truyền hàm bậc cao không tự tạo referential transparency.

## 13. Kiểm thử hành vi quyết định mà không điều khiển môi trường thật

Một lợi ích trực tiếp của việc đưa phụ thuộc thành tham số là **test có thể chọn đầu vào**, thay vì phải thay đổi thế giới bên ngoài cho vừa tình huống.

### 13.1. Test thời điểm biên

~~~java
import java.time.Instant;

Instant deadline =
    Instant.parse("2026-12-07T10:00:00Z");

assert canUseCoupon(
    deadline, Instant.parse("2026-12-07T09:59:59Z")
);
assert !canUseCoupon(deadline, deadline);
assert !canUseCoupon(
    deadline, Instant.parse("2026-12-07T10:00:01Z")
);
~~~

Đây là các assert Java chỉ minh họa luật đã học; Java assertion có thể bị tắt nếu không bật cờ -ea. Trong test suite, dùng assertion của JUnit hoặc một cơ chế kiểm tra **không phụ thuộc JVM assertion flag**.

### 13.2. Property-based thinking

Với quy tắc expiresAt và now:

- Nếu **now1 < now2 < expiresAt**, cả hai phải được chấp nhận.
- Nếu **now1 >= expiresAt** và **now2 >= now1**, cả hai phải bị từ chối.
- Nếu **now == expiresAt**, coupon không hợp lệ theo chính sách trong bài.

Hãy diễn đạt quan hệ đầu vào–đầu ra rồi tạo nhiều trường hợp có giá trị biên. Việc tham số hóa giúp test tìm sai logic thay vì bị ảnh hưởng bởi thời gian chạy.

### 13.3. Test chính sách và phiên bản

~~~java
// Phác thảo bên trong class ExplicitInputsDemo:
PricingPolicy p10 =
    new PricingPolicy(10, "v10");
PricingPolicy p20 =
    new PricingPolicy(20, "v20");

PriceQuote a = quote(order, p10, before);
PriceQuote b = quote(order, p20, before);

// Với cùng Order và cùng thời điểm,
// khác policy có thể cho số tiền khác.
~~~

Đoạn này là phác thảo nằm trong ngữ cảnh class demo: các kiểu và biến order/before đã được khai báo ở mục 11. Không thể chạy độc lập chỉ bằng cách copy đoạn này ra ngoài class. Mục tiêu là thử **cấu hình là một phần input**, không phải reset biến cấu hình toàn cục giữa hai test.

### 13.4. Test adapter đọc đồng hồ bằng Clock.fixed

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock frozen = Clock.fixed(
    Instant.parse("2026-12-07T09:00:00Z"),
    ZoneOffset.UTC
);

// QuoteService nhận frozen, để test đường điều phối.
~~~

Test adapter cần kiểm tra rằng **Clock được lấy ở đúng ranh giới** và policy được truyền đúng. Test pure core không cần Clock, chỉ cần giá trị Instant.

### 13.5. Tách test logic và test integration

| Loại kiểm thử | Đối tượng | Những gì được điều khiển |
| --- | --- | --- |
| Pure unit test | Rule + immutable input | Input thường, biên, lỗi, output |
| Orchestrator unit test | Service nhận Clock/Repository | Fake clock/repository, thứ tự gọi, lỗi |
| Integration test | Adapter database/HTTP/clock thật | Kết nối, timeout, serialization, transaction |
| End-to-end | Toàn luồng nghiệp vụ | Nhất quán nhiều tầng, retries, quan sát lỗi |

Đừng thay tất cả integration test bằng unit test của pure core: mapping dữ liệu, thời gian giao dịch và bảo mật vẫn có thể sai ở shell.

### 13.6. Stub/Fake không có nghĩa mọi thứ đều trở nên pure

~~~java
interface RateGateway {
    long loadRateBasisPoints(String pair);
}

final class FixedRateGateway implements RateGateway {
    public long loadRateBasisPoints(String pair) {
        return 250L;
    }
}
~~~

Trong test, một fake gateway trả 250 ổn định. Nhưng service production gọi rate gateway thực vẫn có I/O và kết quả thay đổi theo thời gian. Đưa kết quả **250 basis points** thành input cho core mới cho phép phép tính dựa hoàn toàn vào giá trị cụ thể, còn lịch lấy tỷ giá thuộc orchestrator.

### 13.7. Test tác dụng phụ ở ranh giới

Nếu nghiệp vụ cần gửi email hoặc ghi audit, hãy tạo một **fake adapter ghi lại lệnh** rồi xác nhận chính xác lệnh nào được gửi. Core có thể được test bằng quyết định dữ liệu, còn shell được test bằng **tương tác với port** và policy retry. Không cần gửi email thật cho mỗi lần kiểm thử một phép so sánh điều kiện.

## 14. Đồng thời, bất đồng bộ và tính nhất quán của input snapshot

Tách phụ thuộc ẩn còn giúp đánh giá **chuyện gì xảy ra khi nhiều tác vụ xử lý cùng lúc**.

### 14.1. ThreadLocal không phải tham số có thể tin cậy qua mọi task

~~~java
// Phác thảo:
// String userId = SecurityContext.currentUser();
// executor.submit(() -> audit(userId));
~~~

Nếu callback đọc ThreadLocal **bên trong thread của executor**, có thể thấy context khác hoặc không có context, tùy framework và cơ chế propagation. **Chốt danh tính phù hợp ở request boundary**, rồi truyền một context bất biến/có provenance rõ, giúp tránh phụ thuộc lịch chạy. Nhưng thao tác audit vẫn cần kiểm tra bảo mật và transaction khi áp dụng.

### 14.2. Chốt input một lần cho một quyết định

~~~text
Đọc config 10%
   |
   | task A tính giá
   v
Config đổi sang 20%
   |
   | task B tính giá
   v
Cùng một đơn nhưng hai dòng dùng hai policy
~~~

Khi mỗi request cần một chính sách nhất quán, tạo **PricingContext** một lần rồi truyền cho cả các tác vụ con. Điều này giảm bất định do thay đổi global config giữa chừng.

### 14.3. Bất biến phải đi qua thành phần lồng

Một context có field final chứa HashMap mutable vẫn có thể bị thay đổi từ thread khác. Để phép tính dựa trên snapshot thực sự ổn định, cần:

- Dùng kiểu immutable cho thành phần như Instant, String, enum.
- Tạo defensive copy cho List/Map/array mutable.
- Không trả tham chiếu nội bộ có thể sửa.
- Công bố object đúng quy tắc đồng thời của nền tảng.

**final** trên field không tự biến toàn bộ object graph thành immutable.

### 14.4. Phiên bản dữ liệu đầu vào có thể là một phụ thuộc thực tế

Nếu một định mức thuế/tỷ giá thay đổi trong ngày, chỉ truyền rate=5% có thể đủ để **tính toán hiện tại**, nhưng chưa đủ để giải thích lại một giao dịch sau nhiều tháng. Với báo giá cần audit, có thể lưu **rate source, policy version, effectiveAt, currency pair và snapshot rate** theo quy tắc nghiệp vụ.

Không nên gọi lại rate API hiện tại khi tái hiện một phép tính cũ rồi kỳ vọng cùng kết quả.

### 14.5. Capture timestamp ở request và timestamp lúc commit là khác nhau

Một Order có thể bắt đầu xử lý lúc 09:59:59 nhưng commit vào 10:00:02. Nếu chương trình xác thực khuyến mại tại request-time hay commit-time, kết quả sẽ khác. Đây là **quyết định chính sách nghiệp vụ và nhất quán giao dịch**. Pure core giúp thể hiện rõ lựa chọn thời điểm, nhưng shell phải đảm bảo chọn đúng thời điểm và thực hiện kiểm tra phù hợp.

### 14.6. Không giữ capability quyền cao trong pure context

Nếu PricingContext chỉ cần discountPercent và evaluatedAt, đừng truyền cả object DatabaseAdminClient hoặc SecretManager rồi để core có quyền gọi. Điều này vừa tăng rủi ro tác dụng phụ, vừa mở rộng bề mặt quyền (*ambient authority*). **Dữ liệu cần cho quyết định** nên nhỏ và không mang nhiều khả năng thực thi hiệu ứng ngoài nhu cầu.

## 15. Cache, hiệu năng và khả năng quan sát

### 15.1. Pure function dễ memoize, nhưng cần đầy đủ tham số

~~~java
// Phác thảo: cache sai nếu chỉ khóa theo orderId
// trong khi giá còn phụ thuộc policy và thời điểm.
//
// cache.get(orderId) -> quote(order, policy, now)
~~~

Nếu dùng cache, khóa phải phản ánh tất cả những giá trị thực sự quyết định kết quả. Có thể chọn **policyVersion và khoảng hiệu lực đã được xác định**, nếu đó thật sự là ngữ nghĩa của bài toán. Không tùy tiện bỏ yếu tố thời gian để tăng tỷ lệ cache hit.

### 15.2. Truyền tham số không phải overhead chính của mọi ứng dụng

Việc truyền thêm Instant/DiscountPolicy là một chi phí thiết kế và có thể có chi phí runtime nhỏ, nhưng thường không phải nút thắt so với network/database. Việc **đọc Clock một lần** thay vì nhiều lần đôi khi còn giúp tránh thao tác dư. Chỉ nên tối ưu hiệu năng khi có profiler/benchmark trên workload thật, không đoán dựa số tham số.

### 15.3. Quy tắc rõ cho phép log đúng nơi

~~~text
Shell log:
  requestId, orderId, policyVersion, evaluatedAt,
  outcome, reasonCode

Core:
  quote(order, policy, evaluatedAt) -> PriceQuote
~~~

Giữ log tại shell giúp pure core không ghi I/O. Tuy nhiên, log **không nên chứa secret, token, PII không cần thiết**. Khi cần tái hiện sự cố, có thể lưu ID/phiên bản và các dữ liệu được phép, thay vì sao chép mọi tham số nhạy cảm vào log.

### 15.4. Lỗi trở nên dễ phân loại hơn

Trong pure core, lỗi có thể là **input vi phạm invariant, chia cho 0, overflow hoặc rule không áp dụng**. Trong shell, lỗi có thể là **timeout, mất kết nối, xác thực, rate limit hoặc transaction conflict**.

Hai nhóm lỗi có **chính sách xử lý khác nhau**. Không nên retry một phép tính pure thất bại vì input sai như thể đó là sự cố mạng tạm thời; cũng không nên che lỗi database bằng việc tính ra một giá trị nghiệp vụ giả thành công.

### 15.5. Tính xác định không có nghĩa không có exception

Một hàm Math.addExact(a,b) có thể ném ArithmeticException khi overflow; với cùng giá trị a/b và cùng ngữ nghĩa số học, việc ném lỗi cũng là hành vi xác định. Muốn lỗi trở thành **giá trị có thể hợp thành**, có thể dùng Result/Either hoặc một kiểu domain validation riêng.

### 15.6. Tránh quá tải chữ ký và số bản sao không cần thiết

Không cần biến mọi biến cục bộ thành tham số. Không cần copy mọi String/Instant bất biến. Không cần truyền cả config toàn ứng dụng khi hàm chỉ dùng một discountPercent. Thiết kế tốt cân bằng **độ rõ ngữ nghĩa, số lượng tham số, khả năng kiểm thử và chi phí truyền dữ liệu**.

## 16. Những nhầm lẫn và anti-pattern phổ biến

### 16.1. Giấu phụ thuộc dưới một tên hàm nghe có vẻ thuần túy

~~~java
// Hàm có vẻ chỉ trả dữ liệu:
// long getPrice(String sku) {
//     return remoteGateway.fetchPrice(sku);
// }
~~~

Tên getPrice không nói rõ I/O, lỗi network hoặc tính không ổn định của giá. Tùy hợp đồng API, có thể đặt tên **fetchPrice**, trả kiểu thể hiện thất bại/async và cô lập thao tác ở adapter; core nhận PriceSnapshot đã được nạp.

### 16.2. Đưa Clock vào hàm rồi tuyên bố nó pure

~~~java
static long remainingMillis(
        Instant expiry, Clock clock) {
    return expiry.toEpochMilli() -
        clock.millis();
}
~~~

Dependency đã lộ ở tham số và dễ fake, nhưng kết quả có thể khác theo thời gian khi truyền Clock.systemUTC. Muốn thuần túy theo dữ liệu, truyền **Instant now hoặc epoch millis** đã chốt và dùng số học có kiểm tra overflow nếu yêu cầu.

### 16.3. Dùng Random seed nhưng quên trạng thái tiến triển

~~~java
Random random = new Random(7L);
int first = random.nextInt();
int second = random.nextInt();
~~~

Với cùng tham chiếu random, first và second không bị buộc phải bằng nhau. Seed chỉ giúp **tái lập chuỗi mẫu** dưới các điều kiện nhất định. Nếu muốn pure state transition, mang state mới ra như một giá trị kết quả.

### 16.4. Truyền object mutable rồi ngầm coi là input bất biến

~~~java
static int countEnabled(
        java.util.Map<String, Boolean> flags) {
    int count = 0;
    for (Boolean enabled : flags.values()) {
        if (Boolean.TRUE.equals(enabled)) {
            count++;
        }
    }
    return count;
}
~~~

Hàm không trực tiếp sửa Map, nhưng nếu thread khác thay đổi flags đồng thời thì kết quả có thể không ổn định, thậm chí iteration có thể thất bại tùy loại Map. Dùng snapshot bất biến hoặc quản lý ownership để bảo vệ giả định của phép tính.

### 16.5. Đọc ThreadLocal trong callback bất đồng bộ

~~~java
// Không nên mặc định context sẽ theo sang thread khác:
// CompletableFuture.supplyAsync(
//     () -> UserContext.current().getUserId()
// );
~~~

Context propagation phụ thuộc framework và executor. Truyền một **định danh đã xác thực hoặc context bất biến phù hợp** đến tác vụ, và kiểm tra quyền/tenant tại ranh giới cần thiết.

### 16.6. Đưa mọi quyền vào ApplicationContext

~~~java
// Không đạt mục tiêu pure core:
// static Quote quote(Order o, ApplicationContext ctx) {
//     return ctx.services().pricing().fetch(o);
// }
~~~

Đó là service locator dưới tên tham số. Hợp đồng vẫn che I/O và quyền truy cập. Tham số tường minh nên là **dữ liệu cần thiết cho quy tắc**.

### 16.7. Tin rằng mock = pure

Mock database có thể cho cùng kết quả mọi lần nhưng code thật vẫn truy vấn database. Testability là một thuộc tính hữu ích, không phải định nghĩa của hàm thuần túy.

### 16.8. Đẩy mọi I/O ra ngoài bằng cách load toàn bộ dữ liệu

Muốn giảm hiệu ứng ẩn không có nghĩa phải tải mọi bản ghi lớn vào một List. Có thể xử lý theo batch, tạo các snapshot bất biến nhỏ, cho chúng đi qua core rồi commit output. Tách hiệu ứng và thiết kế streaming là hai quyết định có thể phối hợp.

### 16.9. Chỉ parameterize thời gian mà quên timezone

Nếu nghiệp vụ hỏi “ngày địa phương đã qua hạn chưa?”, truyền một Instant không đủ nếu ngày còn phụ thuộc ZoneId. Cần xác định zone ngay ở ranh giới hoặc truyền LocalDate đúng policy.

### 16.10. Ghi log toàn bộ context để debug

Context có thể chứa thông tin cá nhân, quyền, tenant hoặc secret. Không log mù quáng mọi tham số chỉ vì đã chuyển thành input tường minh; chỉ ghi thông tin được phép và đủ để truy vết.

### 16.11. Để caller quyết định quyền truy cập

Tham số actor hoặc allowed không chứng minh đó là thông tin được hệ thống tin cậy. Shell phải xác thực, ủy quyền và áp dụng isolation; core có thể tính một quyết định thuần túy nhưng **không thay hệ thống phân quyền**.

### 16.12. Tái tính chính sách bằng cấu hình hiện tại khi audit

Nếu đã phát hành một Quote theo policyVersion v3, tái tính với “config hiện tại” v7 có thể không khôi phục kết quả lịch sử. Lưu snapshot hoặc tham chiếu phiên bản có thể truy xuất chính xác, cùng những input cần thiết theo quy định.

### 16.13. Lấy thời gian khác nhau ở các bước cần nhất quán

Đọc now độc lập trong mỗi rule có thể khiến một Order cùng lúc vừa còn ưu đãi ở bước A vừa hết ưu đãi ở bước B gần ranh giới. Chốt thời điểm cho một quyết định liên quan, nhưng vẫn phân biệt với **thời điểm commit thực sự** nếu yêu cầu luật nghiệp vụ cần kiểm tra lại.

### 16.14. Cache chỉ theo ID trong khi có policy và thời gian

~~~text
Input thật:
  (order, policy, evaluatedAt)

Cache key sai:
  order.id

Nguy cơ:
  trả báo giá theo phiên bản policy cũ
  hoặc theo thời điểm khuyến mại khác
~~~

Cache key phải phản ánh các yếu tố ảnh hưởng kết quả và chính sách invalidation; một tham số phụ thuộc ẩn chính là ứng viên rất dễ bị quên trong khóa.

### 16.15. Đánh đồng phép quyết định với việc thực thi thành công

Hàm thuần túy trả **shouldSend=true** không chứng minh email đã gửi. Hàm trả **authorized=true** không chứng minh transaction đã hoàn tất. Hãy giữ **quyết định**, **thực thi**, **phát hiện thất bại** và **ghi nhận kết quả** ở các tầng có hợp đồng riêng.

## 17. Bài tập thực hành

### Bài 1 — Phát hiện phụ thuộc ẩn

Cho hàm:

~~~java
static boolean freeShipping(long subtotal) {
    long minimum = Long.parseLong(
        System.getenv("FREE_SHIPPING_MINIMUM")
    );
    return subtotal >= minimum;
}
~~~

Hãy liệt kê phụ thuộc ẩn, lỗi tiềm tàng, và viết lại hàm phần lõi sao cho kết quả chỉ phụ thuộc hai giá trị đầu vào đã xác thực.

### Bài 2 — Thời điểm hết hạn

Viết **isExpired(expiresAt, now)** với quy tắc coupon hết hạn khi now **bằng hoặc sau** expiresAt. Tạo ba test trước, đúng lúc và sau hạn. Vì sao test không nên dựa vào Instant.now?

### Bài 3 — Clock injection

So sánh:

~~~java
boolean expired(Instant expiry, Clock clock);
boolean expired(Instant expiry, Instant now);
~~~

Hàm nào **có thể thuần túy hơn về hợp đồng** khi implementation chỉ dùng đầu vào? Clock.fixed giúp ích gì, và vì sao không tự biến mọi hàm nhận Clock thành pure?

### Bài 4 — Ngày nghiệp vụ và timezone

Instant bằng **2026-12-31T18:00:00Z** tương ứng ngày nào theo UTC và Asia/Ho_Chi_Minh? Nếu nghiệp vụ áp dụng theo ngày Việt Nam, nên đưa những đầu vào nào vào phép tính?

### Bài 5 — Locale và mã kỹ thuật

Cho normalizeKey(s) = s.toLowerCase() trong Java. Vì sao output có thể khác ở các máy có default Locale khác nhau? Hãy viết lại để phục vụ mã kỹ thuật không phụ thuộc ngôn ngữ.

### Bài 6 — Random supplier

Hàm pickPrize(Random random) gọi nextInt rồi quyết định phần thưởng. Có thể tái lập test bằng seed không? Có phải pure function không? Hãy thiết kế **pickPrize(draw)** với draw là số nguyên đã được lấy.

### Bài 7 — Security context

Một hàm canApprove(invoice) đọc role từ ThreadLocal. Nếu chạy trong CompletableFuture trên executor khác, có rủi ro gì? Viết lại chữ ký hàm quyết định có đầu vào actor/limit và nêu ranh giới kiểm tra nguồn tin cậy.

### Bài 8 — Cấu hình hot reload

Policy giảm giá thay từ 10% sang 20% trong lúc tính đơn hàng 100 dòng. Điều gì có thể xảy ra nếu mỗi dòng đọc singleton Config mới? Thiết kế một snapshot nhất quán cho một lượt báo giá.

### Bài 9 — Ranh giới database

Một hàm quote(productId) tự lấy Product và tax policy từ database. Hãy tách thành:

1. Adapter lấy ProductSnapshot/TaxPolicy.
2. Hàm pure tính Quote.
3. Shell lưu Quote và xử lý lỗi.

Đâu là thành phần có tác dụng phụ?

### Bài 10 — Provider không phải giá trị

Với cùng một Supplier<Instant> trỏ tới đồng hồ hệ thống, hai lời gọi expiredProvider(expires, supplier) có bắt buộc cùng kết quả không? Việc truyền Supplier giúp ích ở mức nào?

### Bài 11 — Giá trị mutable làm input

Một hàm tính tổng nhận List<Integer> và không sửa List. Thread khác thêm phần tử trong lúc hàm chạy. Vì sao không thể mặc định kết quả xác định? Nêu hai cách xử lý ownership/snapshot.

### Bài 12 — Cache key

Kết quả tính phí vận chuyển phụ thuộc **destination, weight, carrierPolicyVersion và evaluatedAt**. Cache chỉ theo destination có lỗi gì? Trong trường hợp nào có thể thay evaluatedAt bằng một khóa phiên bản của bảng giá?

### Bài 13 — Function vs capability injection

Một constructor nhận UserRepository qua interface và một hàm gọi repository.findUser(id). Nó đã thoát khỏi phụ thuộc ẩn kiểu service locator chưa? Nó có phải pure function không? Muốn có pure rule, nên truyền gì?

### Bài 14 — Fixed random seed và concurrency

Một Random được khởi tạo seed 123 và chia sẻ qua nhiều task. Kết quả các task có bảo đảm giống nhau giữa các lần chạy không? Nếu cần simulation tái lập độc lập lịch thread, nên phân phối seed/state theo cách nào?

### Bài 15 — Feature flags và A/B

Một quyết định giá phụ thuộc flag được đánh giá theo user/tenant. Có nên gọi flag service trực tiếp trong mỗi dòng sản phẩm không? Hãy mô tả cách đánh giá ở shell và truyền vào core.

### Bài 16 — Tính thuần túy của phương thức format

Hàm String.format hoặc NumberFormat dùng Locale mặc định có thể gây phụ thuộc gì? Viết chữ ký hàm formatAmount(amount, locale). Locale có bảo đảm kết quả bytewise giống nhau trên mọi phiên bản JDK không?

### Bài 17 — Context object

Một hàm tính tiền nhận ApplicationContext chứa database, logger, clock, smtp, secrets, tax config. Hãy đề xuất một **PricingContext** chỉ chứa đầu vào thực sự dùng cho quyết định. Có cần chép lại toàn bộ config không?

### Bài 18 — Báo giá tại ranh giới thời gian

Một request đến trước khi mã giảm giá hết hạn 1 giây nhưng được commit sau khi hết hạn 3 giây. Hàm quote nhận Instant đã chốt vẫn có thể chạy xác định. Vì sao chưa đủ để quyết định transaction được hưởng ưu đãi? Policy nào cần làm rõ?

### Bài 19 — Kiểm thử adapter và core

Với chương trình ExplicitInputsDemo, hãy nêu ba test cho pure quote và hai test cho QuoteService. Test nào cần Clock.fixed? Vì sao không cần chỉnh đồng hồ hệ điều hành?

### Bài 20 — Refactor mã có phụ thuộc ẩn

Cho pseudo-code:

~~~text
approvePayment(orderId):
  user = CurrentSession.user()
  policy = GlobalPolicy.load()
  now = Clock.systemUTC().instant()
  order = Database.load(orderId)
  if isEligible(user, order, policy, now):
      PaymentGateway.charge(order)
      Database.markPaid(orderId)
~~~

Hãy thiết kế lại theo **functional core / imperative shell**. Đầu vào của pure decision gồm những gì? Đâu cần transaction/idempotency để không thanh toán hai lần?

## 18. Gợi ý đáp án và tiêu chí đối chiếu

**Bài 1.** Phụ thuộc ẩn là **environment variable**; có thể vắng mặt, không parse được số, bị đặt âm hoặc bị thay đổi theo môi trường chạy. Tách bootstrap và core:

~~~java
static boolean freeShipping(
        long subtotalMinor, long minimumMinor) {
    if (subtotalMinor < 0L || minimumMinor < 0L) {
        throw new IllegalArgumentException("Amount âm");
    }
    return subtotalMinor >= minimumMinor;
}
~~~

Shell đọc FREE_SHIPPING_MINIMUM, parse và validate, sau đó truyền giá trị vào core. Với cùng hai số hợp lệ, kết quả không phụ thuộc environment.

**Bài 2.** Dùng:

~~~java
static boolean isExpired(
        Instant expiresAt, Instant now) {
    return !now.isBefore(expiresAt);
}
~~~

Test trước hạn phải false; đúng hạn true; sau hạn true. Với Instant cụ thể, test luôn tái lập được. Dùng Instant.now trong test khiến kết quả phụ thuộc thời điểm và tốc độ chạy test.

**Bài 3.** Chữ ký nhận **Instant now** gần với pure calculation hơn vì Instant là giá trị bất biến. Clock giúp đặt nguồn thời gian ở boundary và dùng Clock.fixed để test orchestrator. Clock.systemUTC vẫn tiến triển; hai lời gọi với cùng object Clock có thể cho kết quả khác.

**Bài 4.** Theo UTC là **2026-12-31**; theo Asia/Ho_Chi_Minh (UTC+07 trong ví dụ) là **2027-01-01**. Nếu nghiệp vụ dùng ngày Việt Nam, có thể nhận Instant + ZoneId rồi chuyển thành LocalDate, hoặc để shell tạo LocalDate theo timezone nghiệp vụ và truyền ngày ấy vào pure rule.

**Bài 5.** toLowerCase() không truyền Locale sử dụng default locale; quy tắc chữ có thể khác, ví dụ với chữ I ở locale Thổ Nhĩ Kỳ. Với mã kỹ thuật được định nghĩa không phụ thuộc ngôn ngữ:

~~~java
static String normalizeKey(String raw) {
    return raw.toLowerCase(
        java.util.Locale.ROOT
    );
}
~~~

Nếu mã domain yêu cầu ASCII hoặc chuẩn hóa Unicode cụ thể, cần validate/normalize thêm; Locale.ROOT không phải giải pháp cho mọi tên người hoặc nội dung ngôn ngữ.

**Bài 6.** Seed có thể giúp tái lập chuỗi nếu lịch gọi giống nhau, nhưng Random là object mutable. Đưa draw thành tham số:

~~~java
static String pickPrize(int draw) {
    if (draw < 0 || draw >= 100) {
        throw new IllegalArgumentException("Draw ngoài [0,100)");
    }
    return draw < 5 ? "GOLD" : "NONE";
}
~~~

Shell chịu trách nhiệm lấy draw từ nguồn phù hợp. Đây là rule thuần túy theo draw, không phải một bộ sinh số bảo mật.

**Bài 7.** ThreadLocal có thể không được propagate qua executor hoặc có nguy cơ bị lưu sai giữa các request nếu quản lý context kém. Chữ ký pure rule có thể là **canApprove(invoiceAmount, verifiedActor, approvalLimit)**. Shell phải xác thực actor và quyền từ nguồn tin cậy, áp dụng tenant isolation và kiểm soát thay đổi quyền tại thời điểm thao tác.

**Bài 8.** Nếu mỗi dòng gọi GlobalConfig, có thể có 50 dòng theo 10%, 50 dòng theo 20% tùy thời điểm reload. Tạo một **DiscountPolicy snapshot** và evaluatedAt cho toàn bộ lượt báo giá; lưu policyVersion để tái hiện. Nếu nghiệp vụ yêu cầu mỗi dòng có policy khác, cần biểu diễn quy tắc đó rõ thay vì dựa ngẫu nhiên vào lúc đọc config.

**Bài 9.** Adapter đọc product và tax policy có I/O; pure core nhận ProductSnapshot/TaxPolicy và trả Quote; shell ghi Quote có I/O, transaction và lỗi kết nối. Không phải chuyển repository thành tham số của quote rồi gọi findById bên trong core.

**Bài 10.** Hai lời gọi dùng cùng Supplier<Instant> có thể khác vì Supplier đọc thời gian động. Injection giúp thay implementation cho test và giảm phụ thuộc global không nhìn thấy, nhưng không bảo đảm pure. Truyền Instant đã lấy mới cố định input của phép tính.

**Bài 11.** List mutable có alias ngoài, nên thread khác sửa dữ liệu có thể làm kết quả khác hoặc khiến iteration lỗi. Hai hướng: **copy List thành snapshot** trước khi xử lý (và xử lý phần tử mutable nếu có); hoặc **quản lý ownership/đồng bộ** sao cho không ai sửa khi phép tính đang đọc. Một unmodifiable view không copy chưa đủ nếu nguồn còn alias.

**Bài 12.** Cache theo destination bỏ weight, version và thời gian nên có thể trả giá phí sai. Nếu carrier policy có phiên bản cố định cho cả khoảng thời gian hiệu lực và giá chỉ phụ thuộc version + các input khác, có thể cache theo version/interval **được quy định rõ**. Không bỏ evaluatedAt nếu giá thay ngay tại ranh giới mà version chưa biểu diễn đủ.

**Bài 13.** Constructor injection làm repository tường minh ở cấp service, hữu ích cho test; service vẫn gọi I/O nên **không thuần túy**. Để có pure rule, shell lấy **UserSnapshot hoặc những thuộc tính quyền cần thiết**, rồi truyền snapshot vào hàm quyết định.

**Bài 14.** Nếu nhiều task cùng dùng một Random mutable, thứ tự lời gọi và việc task nào nhận mẫu nào có thể thay đổi theo lịch thread; không tự bảo đảm kết quả từng task giống nhau qua nhiều lần chạy. Với mô phỏng tái lập, phân phối **seed/substream riêng theo ID công việc cố định**, hoặc dùng hàm chuyển state thuần túy được chia theo phân vùng ổn định. Không dùng PRNG mô phỏng cho bí mật mật mã.

**Bài 15.** Nếu mỗi dòng tự hỏi flag service, kết quả có thể đổi giữa các dòng hoặc tạo nhiều network calls. Shell đánh giá flag theo user/tenant đã xác thực rồi tạo **FeaturePolicy** bất biến cho một lần xử lý. Core nhận policy và xử lý quy tắc; nếu rollout bắt buộc thay đổi theo từng dòng, mô hình input phải nêu rõ lý do.

**Bài 16.** Nếu dùng locale mặc định, kết quả có thể khác theo cài đặt của tiến trình. Chữ ký:

~~~java
static String formatAmount(
        long amount,
        java.util.Locale locale) {
    return java.text.NumberFormat
        .getNumberInstance(locale)
        .format(amount);
}
~~~

Với cùng amount/locale trong một runtime nhất định, kết quả có thể ổn định; không nên cam kết **chuỗi bytewise giống nhau trên mọi JDK/CLDR**, vì dữ liệu locale có thể được cập nhật.

**Bài 17.** Một PricingContext hợp lý chứa **evaluatedAt, DiscountPolicy, TaxPolicy, currency/rounding policy** và policyVersion nếu cần audit. Không truyền database, SMTP, secrets hay logger vào pure core. Chỉ chụp các field cần thiết, không sao chép cả global config.

**Bài 18.** Quy tắc có thể là: khuyến mại được giữ nếu hợp lệ lúc request được chấp nhận; hoặc chỉ hợp lệ nếu còn hiệu lực khi commit; hoặc có quote reservation thời hạn. Core có thể tính chính xác với bất kỳ Instant được chọn, nhưng **shell và transaction phải xác định thời điểm được quyền chốt** để không xảy ra TOCTOU hay áp dụng rule cũ ngoài chính sách.

**Bài 19.** Ba test core: (1) trước hết hạn có giảm đúng; (2) đúng thời điểm expiresAt không giảm; (3) đầu vào giống nhau trả PriceQuote equals nhau hoặc overflow ném lỗi được dự kiến. Hai test shell: (1) Clock.fixed trước hết hạn cho kết quả tương đương pure quote; (2) Clock.fixed sau hạn không áp dụng coupon. Không cần đổi thời gian hệ điều hành: Clock là dependency của shell, Instant là dữ liệu của core.

**Bài 20.** Một phác thảo hợp lý:

~~~text
Application shell:
  actor = authenticateAndAuthorizeRequest()
  policy = loadValidatedPolicySnapshot()
  order = repository.loadForUpdate(orderId)
  now = clock.instant()

Pure core:
  decision = decidePayment(
    actor, order, policy, now
  )

Shell:
  if decision.allowed:
    begin/coordinate transaction
    use idempotency key for payment operation
    handle gateway result, unknown outcome and retry
    persist state/version with concurrency guard
    emit durable event/outbox as needed
  else:
    return rejected reason
~~~

Đầu vào pure decision là **actor đã được xác thực/ủy quyền, Order snapshot, policy snapshot và thời điểm**. Shell chịu trách nhiệm gateway, transaction, optimistic locking, xử lý retry/idempotency và audit. Phải thiết kế cả trường hợp gateway đã thu tiền nhưng response bị mất; một pure decision không thể tự rollback tiền hay đảm bảo exactly-once.

## 19. Tổng kết và quy tắc áp dụng

### 19.1. Bản đồ chuyển đổi phụ thuộc ẩn thành đầu vào rõ

| Trước: nguồn phụ thuộc ẩn | Sau: đầu vào pure core | Nơi đọc/tạo giá trị |
| --- | --- | --- |
| Instant.now() | Instant evaluatedAt | Shell/Clock adapter |
| LocalDate.now() mặc định | LocalDate businessDate | Shell theo ZoneId đã chọn |
| System.getProperty("tax") | TaxPolicy snapshot | Config loader |
| Math.random() | draw hoặc rng state có biểu diễn rõ | Random adapter/state transition |
| Locale.getDefault() | Locale | User preference/application policy |
| SecurityContext.getCurrentUser() | VerifiedActor/permissions | Authentication/authorization boundary |
| Database.load(id) | EntitySnapshot | Repository adapter |
| ExchangeRateApi.fetch() | RateSnapshot + effectiveAt/version | Gateway adapter |
| GlobalFlagService | FeaturePolicy snapshot | Feature flag adapter |
| Singleton mutable settings | Immutable domain context | Bootstrap/request scope |

### 19.2. Checklist khi refactor một hàm

1. **Liệt kê toàn bộ nguồn dữ liệu thực tế**: tham số, global, clock, random, locale, I/O, shared state.
2. **Phân loại cái nào là giá trị và cái nào là năng lực gây hiệu ứng**: không lẫn Instant với Clock hay ProductSnapshot với Repository.
3. **Đặt điểm lấy dữ liệu có trách nhiệm**: bootstrap, request shell, transaction boundary hoặc adapter.
4. **Chốt những đầu vào cần nhất quán**: policy snapshot, thời điểm, actor, version.
5. **Đặt tên và kiểu rõ**: Money, Instant, ZoneId, PricingPolicy thay vì long/string không đơn vị.
6. **Giữ input bất biến/ownership rõ**: không để alias mutable làm kết quả thay đổi ngoài ý muốn.
7. **Viết pure core trả quyết định hoặc giá trị mới**: không giấu I/O, logger, HTTP hay mutable global state.
8. **Kiểm thử các giá trị biên trực tiếp**: ngày hết hạn, policy đổi, random draw, locale, quyền user.
9. **Kiểm thử shell riêng**: clock, repository, cancellation, timeout, retry, version conflict và transaction.
10. **Kiểm tra bảo mật và quan sát**: nguồn identity tin cậy, không log secrets, không cache thiếu key.

### 19.3. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Một hàm cho kết quả khó dự đoán"] --> B{"Nó đọc gì ngoài tham số?"}
    B -->|"Clock / Config / Locale / Random"| C["Shell lấy snapshot"]
    B -->|"Repository / HTTP"| D["Shell gọi adapter I/O"]
    B -->|"Global mutable / ThreadLocal"| E["Xác định ownership và provenance"]
    C --> F["Truyền giá trị bất biến cần thiết"]
    D --> F
    E --> F
    F --> G["Pure core tính Decision/Result"]
    G --> H["Test deterministic bằng input biên"]
    G --> I["Shell thực hiện tác dụng phụ có kiểm soát"]
    I --> J["Timeout / transaction / idempotency / log"]
~~~

### 19.4. Những điều không được đồng nhất

- **Tiêm dependency không tự tạo purity.** Inject Clock, Random hay Repository giúp test và quản lý phụ thuộc nhưng việc gọi chúng vẫn có thể là hiệu ứng.
- **Dữ liệu tường minh không tự bảo đảm bất biến sâu.** Map/List truyền vào vẫn có thể bị sửa nếu còn alias.
- **Một quyết định thuần túy không chứng minh hành động I/O đã thành công.** Cần giao thức transaction, retry và idempotency.
- **Cùng input cho cùng output không có nghĩa output giống nhau qua mọi runtime.** Locale data, library version, floating-point policy và môi trường triển khai cần được xét khi tái lập bitwise.
- **Đưa now vào hàm không tự giải quyết tính mới của dữ liệu.** Hợp đồng chọn thời điểm và version/transaction vẫn quan trọng.

**Kết luận:** Cách hiệu quả để thuần hóa một phần logic thường không phải giấu thế giới bên ngoài sau một interface lớn, mà là **lấy những gì cần biết tại ranh giới rõ ràng, truyền chúng dưới dạng các giá trị đủ nghĩa vào phép tính, và trả kết quả/quyết định để tầng điều phối thực thi**. Khi phụ thuộc ẩn trở thành đầu vào tường minh, ta dễ hiểu tại sao hàm trả kết quả đó, dễ kiểm tra quy tắc biên, dễ tái hiện lỗi và dễ quản lý tác dụng phụ hơn. Đây là một kỹ thuật thực tế để đưa tinh thần **pure function, bất biến và hợp thành hàm** vào cả hệ thống hướng đối tượng lẫn ứng dụng bất đồng bộ.

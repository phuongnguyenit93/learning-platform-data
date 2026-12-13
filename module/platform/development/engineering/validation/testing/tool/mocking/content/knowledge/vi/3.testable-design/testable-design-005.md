# Đóng gói đồng hồ, bộ sinh ID và bộ sinh số ngẫu nhiên

## Mục tiêu học tập

Thời gian hiện tại, ID ngẫu nhiên và số ngẫu nhiên là những đầu vào khó kiểm soát trong unit test. Nếu một lớp tự gọi `Instant.now()`, `UUID.randomUUID()` hoặc `new Random()` ở sâu bên trong logic nghiệp vụ, cùng một test có thể cho kết quả khác nhau giữa các lần chạy hoặc phụ thuộc vào thời điểm thực tế.

Thiết kế dễ kiểm thử bằng cách biến các nguồn đầu vào đó thành **phụ thuộc tường minh** và truyền chúng vào đối tượng cần kiểm thử. Sau bài này, bạn có thể:

- Đóng gói thời gian bằng `java.time.Clock` và cố định thời gian trong test.
- Đưa việc sinh ID qua một interface hoặc `Supplier` để test dùng ID xác định.
- Truyền bộ sinh số ngẫu nhiên vào logic, dùng seed hoặc stub để kiểm soát kết quả.
- Chọn đúng công cụ cho dữ liệu ngẫu nhiên thông thường và dữ liệu có yêu cầu bảo mật.
- Kiểm tra hành vi nghiệp vụ mà không phải chờ đồng hồ thật, phụ thuộc vào ID mới hay dựa vào may rủi.

## 1. Vì sao cần đóng gói các nguồn không xác định?

Một lớp nghiệp vụ thường cần biết “bây giờ là lúc nào?”, “đơn hàng này có ID gì?” hoặc “chọn ngẫu nhiên một phần tử nào?”. Những câu hỏi này có câu trả lời thay đổi theo môi trường hoặc lần chạy.

```java
final class CouponService {
    Coupon create(String customerId) {
        Instant createdAt = Instant.now();
        UUID id = UUID.randomUUID();
        int suffix = new Random().nextInt(1_000);
        return new Coupon(id, customerId, createdAt, suffix);
    }
}
```

Đoạn code trên gắn logic tạo coupon với đồng hồ hệ thống, nguồn ID và bộ sinh số ngẫu nhiên cụ thể. Test khó kiểm soát thời điểm tạo, không thể chọn trước ID, và không thể chủ động buộc nhánh xử lý một giá trị ngẫu nhiên cụ thể. Test có thể phải so sánh khoảng thời gian, kiểm tra định dạng ID hoặc chạy lặp nhiều lần để hy vọng gặp một trường hợp biên.

Nguyên tắc thiết kế là **để lớp nghiệp vụ sử dụng một nguồn thời gian, ID hoặc ngẫu nhiên được cung cấp từ bên ngoài**. Nơi khởi tạo ứng dụng sẽ nối các implementation dùng trong production; test sẽ truyền implementation xác định.

```mermaid
flowchart LR
    A[Composition root] --> B[CouponService]
    C[Clock] --> B
    D[IdGenerator] --> B
    E[RandomGenerator] --> B
    F[Test: fixed clock, fixed ID, stub random] -. thay thế trong test .-> B
```

Không cần tạo một framework riêng cho từng nguồn. Java đã cung cấp abstraction phù hợp cho thời gian và số ngẫu nhiên; với ID, một functional interface nhỏ hoặc `Supplier<UUID>` thường là đủ.

## 2. Đưa đồng hồ vào đối tượng bằng `java.time.Clock`

Thay vì gọi `Instant.now()` trực tiếp, hãy gọi `Instant.now(clock)` với một `Clock` được truyền qua constructor.

```java
import java.time.Clock;
import java.time.Instant;

final class ExpirationService {
    private final Clock clock;

    ExpirationService(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !Instant.now(clock).isBefore(expiresAt);
    }
}
```

Trong production, ứng dụng cung cấp đồng hồ hệ thống:

```java
ExpirationService service = new ExpirationService(Clock.systemUTC());
```

Trong test, `Clock.fixed(...)` trả về thời gian không đổi:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class ExpirationServiceTest {
    @Test
    void checksExpirationAtTheProvidedInstant() {
        Instant now = Instant.parse("2025-04-10T10:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        ExpirationService service = new ExpirationService(clock);

        assertFalse(service.isExpired(now.plusSeconds(60)));
        assertTrue(service.isExpired(now));
        assertTrue(service.isExpired(now.minusSeconds(60)));
    }
}
```

Test không cần `Thread.sleep(...)`, không bị chậm vì phải đợi thời gian trôi qua và không phụ thuộc vào thời điểm chạy trên máy. Các trường hợp trước hạn, đúng hạn và quá hạn đều có thể kiểm tra chính xác.

### Chọn múi giờ có chủ đích

`Instant` biểu diễn một thời điểm tuyệt đối theo UTC. Khi nghiệp vụ phụ thuộc vào ngày hoặc giờ địa phương, múi giờ phải được xác định rõ:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
Clock businessClock = Clock.system(businessZone);
LocalDate businessDate = LocalDate.now(businessClock);
```

Ví dụ, hạn mức “mỗi ngày” cần được tính theo múi giờ của nghiệp vụ, không nhất thiết theo múi giờ mặc định của máy chủ. Trong test, tạo `Clock.fixed(instant, businessZone)` để xác minh đúng ranh giới chuyển ngày. Nếu lưu dấu thời gian, thường lưu `Instant`; chỉ chuyển sang múi giờ nghiệp vụ khi áp dụng quy tắc lịch.

`Clock.offset(...)` có thể tạo một clock lệch một khoảng so với clock khác, hữu ích cho một số tình huống kiểm thử. Tuy nhiên, `Clock.fixed(...)` thường là lựa chọn đơn giản nhất cho unit test. Chỉ viết mutable clock riêng khi logic thật sự cần mô phỏng thời gian tiến lên trong cùng một test.

## 3. Đưa bộ sinh ID vào đối tượng

ID thường được sinh tại thời điểm tạo entity. Nếu gọi `UUID.randomUUID()` bên trong service, test không thể chọn ID cụ thể để so sánh hoặc liên kết với các dữ liệu khác. Ta có thể đặt một interface nhỏ làm ranh giới:

```java
import java.util.UUID;

@FunctionalInterface
interface ReservationIdGenerator {
    UUID nextId();
}
```

Service chỉ biết abstraction này:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

record Reservation(UUID id, Instant createdAt) {}

final class ReservationService {
    private final Clock clock;
    private final ReservationIdGenerator idGenerator;

    ReservationService(Clock clock, ReservationIdGenerator idGenerator) {
        this.clock = clock;
        this.idGenerator = idGenerator;
    }

    Reservation create() {
        return new Reservation(idGenerator.nextId(), Instant.now(clock));
    }
}
```

Production có thể nối với UUID ngẫu nhiên:

```java
ReservationService service = new ReservationService(
    Clock.systemUTC(),
    UUID::randomUUID
);
```

Test cung cấp một ID cố định:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class ReservationServiceTest {
    @Test
    void createsReservationWithKnownIdAndTime() {
        UUID expectedId = UUID.fromString("123e4567-e89b-12d3-a456-426614174000");
        Instant expectedTime = Instant.parse("2025-04-10T10:00:00Z");
        Clock clock = Clock.fixed(expectedTime, ZoneOffset.UTC);
        ReservationIdGenerator ids = () -> expectedId;
        ReservationService service = new ReservationService(clock, ids);

        Reservation result = service.create();

        assertEquals(new Reservation(expectedId, expectedTime), result);
    }
}
```

Vì interface chỉ có một phương thức, test có thể dùng lambda thay cho Mockito. Đây là một **stub đơn giản**: mỗi lần được gọi, nó trả về ID đã biết. Nếu test cần nhiều ID, có thể dùng một danh sách và iterator để cấp ID theo thứ tự; hãy khởi tạo iterator riêng trong từng test để tránh chia sẻ trạng thái giữa các test chạy song song.

Với trường hợp không cần tên miền riêng, `Supplier<UUID>` từ `java.util.function` cũng phù hợp:

```java
import java.util.UUID;
import java.util.function.Supplier;

Supplier<UUID> idGenerator = UUID::randomUUID; // production
Supplier<UUID> fixedId = () -> expectedId;     // test
```

Ưu tiên interface có tên theo nghiệp vụ khi dự án có nhiều loại ID, ID có kiểu riêng như `OrderId`/`CustomerId`, hoặc việc sinh ID có quy tắc cần diễn đạt. Tránh dùng một `Supplier<String>` chung cho nhiều mục đích vì kiểu dữ liệu quá rộng dễ truyền nhầm dependency.

## 4. Đưa bộ sinh số ngẫu nhiên vào đối tượng

Số ngẫu nhiên thường được dùng để chọn phần tử, chia nhóm thử nghiệm, tạo jitter cho retry hoặc mô phỏng dữ liệu. Trong Java 17 trở lên, `java.util.random.RandomGenerator` cung cấp một abstraction chung cho các bộ sinh số ngẫu nhiên.

Ví dụ service chọn một ghế trong số ghế hiện có:

```java
import java.util.random.RandomGenerator;

final class SeatPicker {
    private final RandomGenerator random;

    SeatPicker(RandomGenerator random) {
        this.random = random;
    }

    int chooseSeat(int seatCount) {
        if (seatCount <= 0) {
            throw new IllegalArgumentException("seatCount must be positive");
        }
        // nextInt(bound) trả về giá trị từ 0 (bao gồm) đến bound (không bao gồm).
        return random.nextInt(seatCount) + 1;
    }
}
```

Production có thể dùng implementation mặc định:

```java
SeatPicker picker = new SeatPicker(RandomGenerator.getDefault());
```

Trong test, dùng Mockito để buộc kết quả ở một vị trí cụ thể:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import java.util.random.RandomGenerator;
import org.junit.jupiter.api.Test;

class SeatPickerTest {
    @Test
    void convertsZeroBasedRandomIndexToSeatNumber() {
        RandomGenerator random = mock(RandomGenerator.class);
        when(random.nextInt(5)).thenReturn(2);
        SeatPicker picker = new SeatPicker(random);

        assertEquals(3, picker.chooseSeat(5));
    }
}
```

Stub này làm test xác định: với năm ghế và chỉ số ngẫu nhiên là `2`, service phải trả về ghế số `3`. Test có thể chủ động kiểm tra giá trị biên bằng cách stub `0` hoặc `seatCount - 1`. Không phải chờ một bộ sinh thật tình cờ trả về giá trị cần kiểm tra.

### Khi nào dùng seed thay cho mock?

`java.util.Random` là một implementation của `RandomGenerator`. Có thể tạo bộ sinh với seed cố định:

```java
RandomGenerator random = new java.util.Random(42L);
SeatPicker picker = new SeatPicker(random);
```

Cùng seed và cùng chuỗi lời gọi sẽ tạo ra cùng chuỗi kết quả, phù hợp với mô phỏng hoặc test muốn tái hiện một chuỗi ngẫu nhiên. Tuy nhiên, một test chỉ cần ép một nhánh cụ thể thường rõ ràng hơn khi dùng stub trả về đúng giá trị mong muốn. Nếu test dựa vào chuỗi số sinh ra, thay đổi thứ tự gọi random có thể làm test thay đổi theo dù logic nghiệp vụ vẫn đúng.

Không nên viết test yêu cầu “chạy nhiều lần đến khi gặp kết quả mong muốn”. Cách đó làm test chậm, khó tái hiện và có thể thất bại ngẫu nhiên. Hãy kiểm tra quy tắc xử lý từng giá trị bằng stub hoặc dữ liệu đầu vào xác định.

## 5. Kết hợp clock, ID generator và random generator

Ba phụ thuộc có thể được truyền cùng lúc qua constructor. Ví dụ sau tạo một lượt đặt chỗ với ID, thời điểm và số ghế được kiểm soát:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import java.util.random.RandomGenerator;

record Booking(UUID id, Instant createdAt, int seatNumber) {}

final class BookingService {
    private final Clock clock;
    private final ReservationIdGenerator ids;
    private final RandomGenerator random;

    BookingService(Clock clock, ReservationIdGenerator ids,
                   RandomGenerator random) {
        this.clock = clock;
        this.ids = ids;
        this.random = random;
    }

    Booking createBooking(int seatCount) {
        if (seatCount <= 0) {
            throw new IllegalArgumentException("seatCount must be positive");
        }
        return new Booking(
            ids.nextId(),
            Instant.now(clock),
            random.nextInt(seatCount) + 1
        );
    }
}
```

Điểm quan trọng là `BookingService` không tự quyết định lấy thời gian từ hệ điều hành, sinh UUID bằng thuật toán nào hay dùng implementation random nào. Những quyết định đó thuộc nơi lắp ráp ứng dụng:

```java
BookingService service = new BookingService(
    Clock.systemUTC(),
    UUID::randomUUID,
    RandomGenerator.getDefault()
);
```

Test thay cả ba dependency bằng giá trị kiểm soát được:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import java.util.random.RandomGenerator;
import org.junit.jupiter.api.Test;

class BookingServiceTest {
    @Test
    void createsBookingFromControlledDependencies() {
        UUID id = UUID.fromString("123e4567-e89b-12d3-a456-426614174000");
        Instant now = Instant.parse("2025-04-10T10:00:00Z");
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        ReservationIdGenerator ids = () -> id;
        RandomGenerator random = mock(RandomGenerator.class);
        when(random.nextInt(4)).thenReturn(1);
        BookingService service = new BookingService(clock, ids, random);

        Booking result = service.createBooking(4);

        assertEquals(new Booking(id, now, 2), result);
    }
}
```

Test không cần so sánh timestamp với một khoảng cho phép, không cần bỏ qua UUID được sinh mới và không phải thử nhiều lần để đạt số ghế mong muốn. Mọi giá trị liên quan đều được khai báo ngay trong test.

## 6. Lưu ý về random và bảo mật

Không phải mọi bộ sinh số ngẫu nhiên đều phù hợp cho mọi mục đích:

| Nhu cầu | Lựa chọn thường phù hợp | Lưu ý |
|---|---|---|
| Chọn phần tử, mô phỏng, jitter thông thường | `RandomGenerator` hoặc `Random` | Có thể dùng seed để tái hiện kết quả trong test |
| Sinh ID UUID thông thường | `UUID.randomUUID()` sau một `ReservationIdGenerator` | Test nên cấp ID cố định; không kiểm tra tính ngẫu nhiên bằng cách đoán UUID |
| Token xác thực, mã bí mật, nonce bảo mật | `SecureRandom` | Không dùng `Random` hoặc `RandomGenerator.getDefault()` làm nguồn bí mật |

`SecureRandom` là lựa chọn cho dữ liệu cần tính khó đoán. Có thể inject một instance `SecureRandom` tại composition root và truyền nó qua abstraction phù hợp; trong Java hiện đại, `SecureRandom` cũng có thể được dùng ở nơi nhận `RandomGenerator`. Không thay `SecureRandom` bằng bộ sinh có seed công khai để test “cho tiện” trong cấu hình production.

Ngoài ra, không nên mặc định mọi implementation của `RandomGenerator` đều an toàn khi chia sẻ giữa nhiều luồng. Nếu đối tượng được dùng đồng thời, hãy chọn implementation có đặc tính concurrency phù hợp hoặc quản lý generator theo phạm vi sử dụng. Test nên tạo dependency riêng cho từng test để tránh các lần chạy ảnh hưởng trạng thái lẫn nhau.

## 7. Những cách làm khiến test khó bảo trì

| Cách làm dễ gây vấn đề | Cách thiết kế dễ kiểm thử hơn |
|---|---|
| Gọi `Instant.now()` trực tiếp trong logic nghiệp vụ | Inject `Clock`, gọi `Instant.now(clock)` |
| Gọi `UUID.randomUUID()` rải rác trong service | Inject ID generator hoặc `Supplier<UUID>` |
| Tạo `new Random()` mỗi lần cần một số | Inject `RandomGenerator` dùng trong phạm vi phù hợp |
| Dùng `Thread.sleep(...)` để chờ hết hạn | Dùng `Clock.fixed(...)` để kiểm tra các mốc thời gian |
| Chờ random tự sinh ra giá trị biên | Stub giá trị cụ thể hoặc dùng seed có chủ đích |
| Dùng một static mutable clock chung cho mọi test | Tạo clock riêng trong từng test và truyền qua constructor |
| Dùng bộ sinh pseudo-random thường để tạo token bí mật | Dùng `SecureRandom` cho mục đích bảo mật |

Không cần mock mọi dependency. `Clock.fixed(...)` đã là một implementation hữu ích cho test; ID generator có thể là lambda; chỉ dùng Mockito cho dependency khi cần stub hoặc xác minh tương tác. Cách đơn giản nhất thường dễ đọc và ít bảo trì nhất.

## 8. Quy trình áp dụng vào một lớp hiện có

1. Tìm các điểm gọi trực tiếp `Instant.now()`, `LocalDate.now()`, `UUID.randomUUID()`, `Math.random()` hoặc khởi tạo bộ sinh số ngẫu nhiên.
2. Xác định lớp nào thực sự cần những giá trị đó; không truyền dependency qua các lớp không sử dụng.
3. Chọn abstraction hẹp: `Clock` cho thời gian, interface tên theo miền hoặc `Supplier` cho ID, `RandomGenerator` cho random thông thường.
4. Thêm constructor injection và cập nhật nơi khởi tạo production để cung cấp implementation thật.
5. Trong unit test, dùng clock cố định, ID cố định và random đã stub hoặc seed.
6. Kiểm tra kết quả nghiệp vụ và các trường hợp biên; chỉ `verify` lời gọi khi bản thân tương tác là một phần hợp đồng cần bảo vệ.

Khi refactor code cũ, có thể giữ constructor tiện dụng để tạo dependency production nếu phù hợp với cấu trúc dự án, nhưng logic nghiệp vụ vẫn nên đi qua các dependency đã inject. Tránh tạo static setter để test thay clock hoặc generator toàn cục vì các test chạy song song có thể ghi đè trạng thái của nhau.

## 9. Tự kiểm tra kiến thức

**Tình huống A:** Một coupon hết hạn đúng vào một thời điểm xác định. Bạn nên dùng gì để kiểm tra trước hạn, đúng hạn và quá hạn mà không chờ thời gian thật?

**Đáp án:** Inject `Clock` và dùng `Clock.fixed(...)` với các `Instant` khác nhau cho từng trường hợp.

**Tình huống B:** Test cần xác nhận reservation được tạo với ID đã biết. Có cần mock `UUID` hoặc kiểm tra UUID có vẻ ngẫu nhiên không?

**Đáp án:** Không. Inject `ReservationIdGenerator` hoặc `Supplier<UUID>` và dùng lambda trả về UUID cố định.

**Tình huống C:** Một nhánh chỉ chạy khi bộ sinh số trả về chỉ số cuối cùng. Làm thế nào để test nhánh đó ổn định?

**Đáp án:** Stub `RandomGenerator.nextInt(bound)` trả về `bound - 1`, rồi kiểm tra kết quả. Không lặp test để chờ random tình cờ sinh ra giá trị đó.

**Tình huống D:** Hệ thống cần sinh token dùng để xác thực. Có nên dùng `RandomGenerator.getDefault()` vì có thể inject và seed dễ dàng không?

**Đáp án:** Không. Dùng `SecureRandom` cho giá trị cần khó đoán; việc test có thể thay dependency bằng stub hoặc fake riêng mà không thay cấu hình bảo mật của production.

### Ghi nhớ

- Thời gian, ID và randomness là đầu vào; hãy làm cho chúng thành dependency tường minh.
- `Clock.fixed(...)` giúp test thời gian chính xác, không cần `sleep` hay so sánh khoảng thời gian mong manh.
- ID generator có thể là interface theo miền hoặc `Supplier`; test dùng ID cố định.
- `RandomGenerator` cho phép chọn implementation, dùng seed hoặc stub giá trị để kiểm tra nhánh cụ thể.
- Chọn `SecureRandom` cho dữ liệu cần tính khó đoán và quản lý generator theo đặc tính concurrency của ứng dụng.
- Giữ test tập trung vào kết quả nghiệp vụ; chỉ kiểm tra tương tác khi nó thuộc hợp đồng cần bảo vệ.

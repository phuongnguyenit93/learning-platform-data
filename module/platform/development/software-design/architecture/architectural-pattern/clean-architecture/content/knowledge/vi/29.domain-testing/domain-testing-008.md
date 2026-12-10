# Giữ bộ kiểm thử miền nhanh, cô lập và không phụ thuộc dữ liệu môi trường

Kiểm thử miền xác minh các quy tắc mà doanh nghiệp dựa vào: invariant của entity, chuyển trạng thái hợp lệ, giới hạn giá trị và quyết định của domain policy. Những kiểm thử này nên chạy nhanh, lặp lại cho cùng kết quả và không cần database, network, file cấu hình hay dữ liệu trên máy developer.

Trong Clean Architecture, domain nằm ở vòng trong và không phụ thuộc framework/hạ tầng. Vì vậy, phần lớn domain test có thể chạy như **unit test Java thuần**: tạo object bằng dữ liệu xác định, gọi hành vi và kiểm tra kết quả/trạng thái. Nếu test cần khởi động Spring, kết nối database hoặc gọi dịch vụ bên ngoài, nhiều khả năng nó đang kiểm tra adapter hoặc integration thay vì quy tắc miền.

Bài thuộc chương **Kiểm thử miền** của module Clean Architecture. Mục tiêu là giữ bộ kiểm thử miền nhanh, cô lập và không phụ thuộc dữ liệu môi trường; xây fixture xác định; kiểm tra invariant và state transition; kiểm soát thời gian, randomness, locale và timezone; và phân biệt domain unit test với integration test.

## 1. Ba thuộc tính của một domain test tốt

**Nhanh:** Test chạy trong tiến trình JVM, không khởi động container ứng dụng, không mở kết nối mạng và không đợi dịch vụ bên ngoài. Một test domain thường chỉ tạo vài object, thực thi một hành vi và assert kết quả.

**Cô lập:** Mỗi test tự chuẩn bị dữ liệu và trạng thái của nó. Test không phụ thuộc thứ tự chạy, không chia sẻ mutable singleton và không cần test khác chạy trước để tạo dữ liệu.

**Độc lập môi trường:** Cùng một commit phải cho cùng kết quả trên laptop, CI và máy developer khác. Test không dựa vào biến môi trường, file cấu hình local, dữ liệu database local, giờ hệ thống, timezone mặc định, locale mặc định hoặc giá trị ngẫu nhiên không kiểm soát.

| Thuộc tính | Dấu hiệu đạt | Dấu hiệu vi phạm |
| --- | --- | --- |
| Nhanh | Chạy bằng JUnit, không có I/O | SpringBootTest, Docker, HTTP, database cho một quy tắc entity |
| Cô lập | Mỗi test có fixture riêng | Test phụ thuộc thứ tự hoặc sửa chung một object static |
| Độc lập môi trường | Dữ liệu và thời gian được khai báo tường minh | Đọc biến môi trường, ngày hiện tại hoặc file trên máy |

## 2. Domain test kiểm tra hành vi và invariant

Không viết test chỉ để xác nhận getter trả lại field vừa gán. Hãy kiểm tra điều domain phải bảo đảm dù caller nào sử dụng object.

Ví dụ, một reservation:

- Phải có mã định danh, số lượng dương và thời điểm hết hạn.
- Chỉ được xác nhận khi còn hiệu lực.
- Không được xác nhận sau thời hạn.
- Không được chuyển từ trạng thái cuối sang trạng thái khác bằng cùng hành động.

Mô hình domain nhỏ:

```java
package com.example.booking.domain;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public final class Reservation {
    public enum Status {
        PENDING, CONFIRMED, EXPIRED
    }

    public enum ConfirmationOutcome {
        CONFIRMED, EXPIRED, ALREADY_FINALIZED
    }

    private final UUID id;
    private final int quantity;
    private final Instant expiresAt;
    private Status status;

    public Reservation(UUID id, int quantity, Instant expiresAt) {
        this.id = Objects.requireNonNull(id, "id");
        this.expiresAt = Objects.requireNonNull(expiresAt, "expiresAt");

        if (quantity <= 0) {
            throw new IllegalArgumentException("QUANTITY_MUST_BE_POSITIVE");
        }

        this.quantity = quantity;
        this.status = Status.PENDING;
    }

    public ConfirmationOutcome confirm(Instant now) {
        Objects.requireNonNull(now, "now");

        if (status != Status.PENDING) {
            return ConfirmationOutcome.ALREADY_FINALIZED;
        }

        if (!now.isBefore(expiresAt)) {
            status = Status.EXPIRED;
            return ConfirmationOutcome.EXPIRED;
        }

        status = Status.CONFIRMED;
        return ConfirmationOutcome.CONFIRMED;
    }

    public UUID id() { return id; }
    public int quantity() { return quantity; }
    public Instant expiresAt() { return expiresAt; }
    public Status status() { return status; }
}
```

Domain nhận thời điểm hiện tại từ caller thay vì tự gọi đồng hồ hệ thống. Nhờ vậy, quy tắc hết hạn có thể được kiểm tra với thời điểm cố định. Domain không cần biết thời gian đó đến từ Clock, scheduler hay request.

### 2.1. Kiểm tra các mốc biên

Với thời hạn expiresAt, ba trường hợp có ý nghĩa khác nhau:

- now trước thời hạn: xác nhận thành công.
- now đúng bằng thời hạn: đã hết hạn nếu contract quy định hiệu lực là khoảng thời gian trước expiresAt.
- now sau thời hạn: hết hạn.

Test phải ghi rõ semantics ở đúng mốc bằng nhau. Lỗi off-by-one ở thời gian thường xuất hiện khi chỉ test một giá trị ở giữa khoảng.

## 3. Dùng dữ liệu xác định thay vì dữ liệu môi trường

Một fixture nên khai báo các giá trị có ý nghĩa với test. Dùng hằng số bất biến và factory nhỏ để tạo trạng thái ban đầu:

```java
package com.example.booking.domain;

import java.time.Instant;
import java.util.UUID;

final class ReservationFixtures {
    static final UUID RESERVATION_ID =
            UUID.fromString("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");

    static final Instant EXPIRES_AT =
            Instant.parse("2030-05-10T10:00:00Z");

    private ReservationFixtures() {}

    static Reservation pending() {
        return new Reservation(RESERVATION_ID, 2, EXPIRES_AT);
    }

}
```

Factory chỉ nên cung cấp default hợp lệ và dễ đọc. Khi một test quan tâm đến quantity hoặc expiry, hãy truyền giá trị đó trực tiếp để người đọc thấy điều kiện đang được kiểm tra. Không tạo một builder lớn cho object chỉ có hai hoặc ba field.

### 3.1. Tránh các nguồn không xác định

Không dùng những nguồn sau trong domain test:

- Instant.now() hoặc LocalDate.now(): kết quả phụ thuộc thời điểm chạy.
- UUID.randomUUID(): khó tái tạo input khi cần so sánh.
- ZoneId.systemDefault() và Locale.getDefault(): phụ thuộc máy chạy test.
- System.getenv() hoặc system properties: máy developer và CI có thể khác cấu hình.
- File bên ngoài repository: path và nội dung khác giữa máy.

Thay bằng giá trị tường minh:

```java
var now = Instant.parse("2030-05-10T09:59:59Z");
var id = UUID.fromString(
        "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa");
var zone = ZoneOffset.UTC;
var locale = Locale.ROOT;
```

Nếu domain cần mã định danh được sinh tự động, hãy đưa trách nhiệm sinh ID ra application qua một port/factory hoặc truyền ID vào constructor. Domain test có thể dùng ID cố định mà không phải mock UUID generator.

### 3.2. Dữ liệu test không lấy từ database local

Một domain test không nên yêu cầu developer import SQL dump hoặc seed dữ liệu trước khi chạy. Nếu cần dữ liệu để kiểm tra quy tắc, tạo object bằng constructor/factory domain hoặc test fixture trong source test.

Dữ liệu môi trường thường thay đổi theo tenant, tài khoản, ngày chạy hoặc trạng thái hệ thống. Đưa nó vào domain test làm kết quả test khó tái tạo và khiến lỗi khó phân biệt giữa bug code với dữ liệu máy.

## 4. Kiểm soát thời gian mà không phụ thuộc đồng hồ hệ thống

Các quy tắc như hết hạn, thời gian gia hạn, ngày bắt đầu và khoảng hiệu lực thường dễ bị test flaky nếu gọi now() bên trong domain.

Cách ưu tiên là truyền thời điểm vào hành vi domain:

```java
var result = reservation.confirm(
        Instant.parse("2030-05-10T09:59:59Z"));
```

Nếu application use case cần lấy thời điểm hiện tại, inject Clock ở application boundary:

```java
package com.example.booking.application;

import com.example.booking.domain.Reservation;
import java.time.Clock;

public final class ConfirmReservation {
    private final Clock clock;

    public ConfirmReservation(Clock clock) {
        this.clock = clock;
    }

    public Reservation.ConfirmationOutcome execute(
            Reservation reservation) {
        return reservation.confirm(clock.instant());
    }
}
```

Production có thể dùng Clock.systemUTC(). Test dùng Clock.fixed():

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
        Instant.parse("2030-05-10T09:59:59Z"),
        ZoneOffset.UTC);
```

Không dùng Thread.sleep() để chờ thời gian trôi qua. Test thời hạn bằng cách đưa một Instant khác vào, giúp test chạy nhanh và không phụ thuộc scheduler.

### 4.1. Timezone và ngày địa phương

Instant biểu diễn một thời điểm toàn cục. Nếu policy thực sự phụ thuộc ngày địa phương, truyền ZoneId theo quy tắc đã chọn thay vì dùng ZoneId.systemDefault().

Ví dụ, hạn thanh toán kết thúc lúc nửa đêm theo múi giờ của chi nhánh. Múi giờ đó là dữ liệu nghiệp vụ/configuration có chủ đích; test phải chỉ rõ Asia/Ho_Chi_Minh hoặc zone tương ứng. Không để timezone máy developer quyết định ngày nào là hết hạn.

## 5. Viết test cho state transition và invariant

Một test nên thể hiện một quy tắc và kiểm tra cả outcome lẫn trạng thái sau hành động.

```java
package com.example.booking.domain;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class ReservationTest {
    private static final Instant EXPIRES_AT =
            Instant.parse("2030-05-10T10:00:00Z");

    private Reservation pendingReservation() {
        return new Reservation(
                ReservationFixtures.RESERVATION_ID,
                2,
                EXPIRES_AT);
    }

    @Test
    void confirmsBeforeExpiry() {
        var reservation = pendingReservation();

        var outcome = reservation.confirm(
                Instant.parse("2030-05-10T09:59:59Z"));

        assertEquals(
                Reservation.ConfirmationOutcome.CONFIRMED, outcome);
        assertEquals(Reservation.Status.CONFIRMED, reservation.status());
    }

    @Test
    void expiresAtExactDeadline() {
        var reservation = pendingReservation();

        var outcome = reservation.confirm(EXPIRES_AT);

        assertEquals(Reservation.ConfirmationOutcome.EXPIRED, outcome);
        assertEquals(Reservation.Status.EXPIRED, reservation.status());
    }

    @Test
    void finalizedReservationCannotBeConfirmedAgain() {
        var reservation = pendingReservation();
        reservation.confirm(EXPIRES_AT.minusSeconds(1));

        var outcome = reservation.confirm(EXPIRES_AT.minusSeconds(2));

        assertEquals(
                Reservation.ConfirmationOutcome.ALREADY_FINALIZED,
                outcome);
        assertEquals(Reservation.Status.CONFIRMED, reservation.status());
    }

    @Test
    void rejectsNonPositiveQuantity() {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Reservation(
                        ReservationFixtures.RESERVATION_ID,
                        0,
                        EXPIRES_AT));
    }
}
```

Test thứ ba xác minh hành động lặp không làm thay đổi trạng thái cuối. Test không cần database, Spring context hoặc mock repository vì quy tắc này thuộc entity.

### 5.1. Test các giá trị biên có chủ đích

Với số lượng, tiền, tỷ lệ hoặc giới hạn, test các giá trị:

- Nhỏ nhất hợp lệ;
- Lớn nhất hợp lệ;
- Ngay dưới và ngay trên biên;
- Giá trị rỗng/âm/zero nếu contract không cho phép;
- Giá trị cực lớn có nguy cơ overflow.

Không cần thử mọi số nguyên. Chọn giá trị thể hiện ranh giới và invariant. Với logic tính toán phức tạp, có thể bổ sung property-based test với seed cố định để tái tạo lỗi.

### 5.2. Kiểm tra value object

Value object thường có thể test độc lập:

- Constructor/factory từ chối giá trị không hợp lệ.
- Hai object có cùng giá trị được xem là bằng nhau.
- Phép toán giữ invariant.
- Không làm lộ mutable collection nội bộ.

Ví dụ với Money, test cộng tiền phải từ chối currency khác nhau nếu domain không định nghĩa quy tắc quy đổi. Không dùng double cho phép tính tiền; dùng số nguyên minor units hoặc BigDecimal với scale/rounding policy rõ ràng.

## 6. Fixture tốt giúp test cô lập mà vẫn dễ đọc

Fixture là dữ liệu được chuẩn bị cho test. Nên tổ chức theo mức độ phức tạp:

| Cách tạo fixture | Khi phù hợp | Lưu ý |
| --- | --- | --- |
| Constructor/factory trực tiếp | Entity ít field, test chỉ cần vài giá trị | Dễ thấy input |
| Fixture factory nhỏ | Nhiều test cần cùng trạng thái mặc định hợp lệ | Chỉ cung cấp default có ý nghĩa |
| Test data builder | Aggregate có nhiều field bắt buộc và biến thể | Builder phải tạo object hợp lệ mặc định |
| Object Mother | Có vài kịch bản nghiệp vụ dùng lại, tên thể hiện trạng thái | Tránh một factory khổng lồ cho mọi test |

Ví dụ một builder nhỏ:

```java
package com.example.booking.domain;

import java.time.Instant;
import java.util.UUID;

final class ReservationBuilder {
    private UUID id = ReservationFixtures.RESERVATION_ID;
    private int quantity = 2;
    private Instant expiresAt = ReservationFixtures.EXPIRES_AT;

    ReservationBuilder withQuantity(int value) {
        quantity = value;
        return this;
    }

    ReservationBuilder expiringAt(Instant value) {
        expiresAt = value;
        return this;
    }

    Reservation build() {
        return new Reservation(id, quantity, expiresAt);
    }
}
```

Dùng builder khi nó làm test dễ hiểu hơn. Nếu chỉ một test cần quantity bằng 0, gọi constructor trực tiếp sẽ rõ ràng hơn tạo builder rồi chain nhiều method.

### 6.1. Không chia sẻ mutable fixture giữa test

Tránh giữ một Reservation mutable trong static field. Nếu một test gọi confirm(), test khác có thể bắt đầu với trạng thái đã thay đổi. Hãy giữ constant bất biến và tạo object mới cho mỗi test. JUnit tạo test instance mới theo mặc định, nhưng static mutable state vẫn được chia sẻ.

## 7. Không mock domain object để kiểm tra domain

Domain test nên gọi entity/value object thật. Mock một entity thường chỉ kiểm tra tương tác với mock, không kiểm tra invariant hoặc state transition thực tế.

Mock/fake phù hợp hơn ở ranh giới mà domain không sở hữu, ví dụ khi kiểm thử application use case cần output port. Còn domain service thuần có thể được kiểm tra bằng input và output thật.

| Thành phần | Cách kiểm thử ưu tiên |
| --- | --- |
| Entity/aggregate | Tạo object thật, gọi hành vi, assert state/outcome |
| Value object | Test validation, equality và phép toán |
| Domain service | Test quy tắc với input xác định |
| Domain policy thuần | Test các nhánh và biên |
| Repository adapter | Integration test với persistence phù hợp |
| Use case | Unit test với fake output ports |
| Wiring/framework | Context/integration test ở vòng ngoài |

Nếu entity cần repository hoặc HTTP client để hoạt động, xem lại thiết kế: có thể hành vi đó thuộc use case/domain service điều phối qua port, không phải entity tự gọi hạ tầng.

## 8. Tách domain unit test khỏi integration test

Một test kết nối database có thể rất quan trọng, nhưng nó kiểm tra mapping, transaction hoặc query của adapter. Không nên đưa nó vào nhóm domain unit test rồi mong cả suite vẫn nhanh và chạy ở mọi môi trường.

```text
Domain unit tests
  - Entity invariants
  - Value object rules
  - Domain service/policy
  - State transitions
        |
        v
Application unit tests
  - Use case orchestration
  - Port outcomes
        |
        v
Adapter integration tests
  - ORM mapping
  - SQL constraints
  - Provider/API behavior
        |
        v
End-to-end tests
  - Full application wiring
  - User workflows
```

Có thể tổ chức source set/package riêng:

```text
src/
  main/java/com/example/booking/domain/
  test/java/com/example/booking/domain/
  test/java/com/example/booking/application/
  integrationTest/java/com/example/booking/adapters/
```

Tên folder/configuration phụ thuộc build tool. Mục tiêu là có thể chạy domain tests riêng mà không cần khởi động infrastructure.

## 9. Những nguồn gây flaky test cần loại bỏ

| Nguồn không ổn định | Vì sao gây lỗi ngẫu nhiên | Cách kiểm soát |
| --- | --- | --- |
| Đồng hồ hệ thống | Kết quả phụ thuộc thời điểm chạy | Truyền Instant hoặc inject Clock.fixed() |
| Timezone mặc định | Máy/CI có timezone khác nhau | Chọn zone tường minh |
| Locale mặc định | Format/parse phụ thuộc locale máy | Dùng Locale.ROOT hoặc locale yêu cầu |
| UUID ngẫu nhiên | Khó tái tạo input khi cần so sánh | Dùng ID cố định hoặc seed |
| Environment/system properties | Máy developer và CI khác cấu hình | Truyền config rõ trong test; domain không đọc environment |
| File ngoài repository | Path và nội dung khác giữa máy | Fixture trong test source; file test riêng cho integration |
| Database/API đang chạy | Trạng thái thay đổi, mạng không ổn định | Fake cho unit test; integration test có môi trường riêng |
| Sleep/chờ scheduler | Chậm và nhạy với scheduler | Điều khiển thời gian bằng clock/input |
| Shared mutable static | Test ảnh hưởng lẫn nhau | Tạo fixture mới cho mỗi test |
| Thứ tự test | Một test âm thầm chuẩn bị state cho test khác | Mỗi test tự arrange đầy đủ |

Một test đôi khi vẫn cần kiểm tra parser/serializer theo locale hoặc timezone. Khi đó hãy truyền locale/zone cụ thể như một input của test, không dựa vào default của máy.

## 10. Property-based test và test theo bảng

Với một số invariant, kiểm tra nhiều input có thể tìm được trường hợp biên mà ví dụ thủ công bỏ sót. Property-based test sinh dữ liệu theo generator; cần cố định seed hoặc ghi lại seed khi thất bại để tái tạo.

Ví dụ property cần giữ cho reservation: nếu quantity được chấp nhận thì luôn dương. Có thể dùng jqwik hoặc QuickTheories, nhưng đây là dependency test tùy chọn; không cần thêm thư viện nếu test theo bảng đã đủ.

JUnit parameterized test phù hợp với các trường hợp biên hữu hạn:

```java
package com.example.booking.domain;

import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class ReservationQuantityTest {
    @ParameterizedTest
    @ValueSource(ints = {0, -1, -100})
    void rejectsNonPositiveQuantities(int quantity) {
        assertThrows(
                IllegalArgumentException.class,
                () -> new Reservation(
                        ReservationFixtures.RESERVATION_ID,
                        quantity,
                        ReservationFixtures.EXPIRES_AT));
    }
}
```

Với property-based test, không dùng randomness không seed và không giấu seed lỗi. Nếu thư viện sinh dữ liệu chạy song song, bảo đảm generator không dùng shared mutable state.

## 11. Giữ suite nhanh trong CI

Một quy trình đơn giản:

1. Chạy domain unit tests trong mỗi lần build.
2. Chạy application unit tests độc lập với database/network.
3. Chạy adapter integration tests trong stage có infrastructure cần thiết.
4. Chạy end-to-end tests ít thường xuyên hơn nếu chúng tốn thời gian.
5. Theo dõi thời gian suite và test chậm, nhưng không đặt assertion thời gian cứng trong từng domain test.

Ví dụ Gradle:

```kotlin
tasks.test {
    useJUnitPlatform()
}

// integrationTest có thể là source set/task riêng,
// chỉ cấu hình khi dự án thực sự có adapter integration tests.
```

Ví dụ Maven:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>3.5.2</version>
</plugin>
```

Surefire chạy unit tests theo naming/configuration của dự án. Integration tests thường được cấu hình riêng bằng Failsafe hoặc profile tương ứng. Không cần biến một domain test thành Spring context test để “giống production”; mục tiêu của nó là xác minh quy tắc domain nhanh và độc lập.

## 12. Checklist review domain test

- Test có khởi động Spring, database, network hoặc filesystem không cần thiết không?
- Mỗi test có tự tạo fixture và trạng thái riêng không?
- Test có đọc environment, giờ hệ thống, locale/timezone mặc định hoặc dữ liệu máy không?
- Có dùng sleep hoặc chờ scheduler không?
- Các mốc biên và transition quan trọng đã được kiểm tra chưa?
- Test gọi entity/value object thật hay mock chính domain behavior?
- Test có assert kết quả và state sau hành động không?
- Dữ liệu fixture có hợp lệ theo invariant mặc định không?
- Nếu dùng randomness, có seed để tái tạo lỗi không?
- Integration tests có được phân nhóm riêng để domain suite chạy độc lập không?
- Test có kiểm tra hành vi công khai thay vì private field/implementation detail không?

## 13. Bài tập thực hành

**Bài tập A — Làm test xác định:** Một test dùng ngày hiện tại để kiểm tra subscription còn hiệu lực. Chuyển logic sang nhận thời điểm tường minh và viết test trước hạn, đúng hạn và sau hạn.

**Bài tập B — Cô lập fixture:** Ba test dùng chung một aggregate static và lần lượt confirm/cancel. Giải thích vì sao test phụ thuộc nhau; thay bằng fixture factory tạo object mới.

**Bài tập C — Tách tầng:** Một test domain khởi động Spring và truy vấn repository để kiểm tra quy tắc không cho đặt số lượng âm. Chuyển validation vào domain và giữ test thuần; xác định phần nào cần integration test.

**Bài tập D — Environment:** Một test format ngày theo timezone mặc định và thất bại trên CI. Viết lại với timezone được chọn rõ và giải thích khi timezone là dữ liệu nghiệp vụ.

**Bài tập E — Test biên:** Với quy tắc reservation hết hạn tại expiresAt, viết test trước thời hạn một nanosecond, đúng thời điểm và sau thời điểm một nanosecond.

**Bài tập F — Property:** Xác định ba invariant của Money hoặc Quantity có thể kiểm tra bằng property-based testing. Chọn seed cố định và cách ghi nhận input gây lỗi.

### Câu hỏi tự kiểm tra

1. Vì sao domain unit test thường không cần Spring context?
2. “Nhanh”, “cô lập” và “độc lập môi trường” khác nhau thế nào?
3. Vì sao không nên gọi đồng hồ hệ thống trực tiếp trong domain test?
4. Khi nào truyền Instant, khi nào inject Clock?
5. Vì sao test nên tạo entity thật thay vì mock entity?
6. Fixture factory nên có trách nhiệm gì?
7. Shared mutable static fixture gây rủi ro nào?
8. Vì sao not found phải được phân biệt với lỗi database?
9. Những test nào thuộc adapter integration thay vì domain unit?
10. Làm sao kiểm tra timezone/locale mà không dựa vào máy chạy test?
11. Khi dùng property-based test, vì sao cần seed có thể tái tạo?
12. Nên kiểm tra mốc bằng nhau của deadline như thế nào?
13. Vì sao không nên dùng sleep để test expiry?
14. Có nên đặt assertion cứng rằng mọi test phải chạy dưới một số mili giây không?
15. Những dấu hiệu nào cho thấy domain model đang phụ thuộc hạ tầng?

## 14. Kết luận

**Giữ bộ kiểm thử miền nhanh, cô lập và không phụ thuộc dữ liệu môi trường** bắt đầu bằng việc giữ domain thuần: test entity, value object và policy bằng object thật cùng input xác định. Truyền thời điểm vào hành vi hoặc inject Clock ở application boundary; dùng ID, locale, timezone và fixture tường minh; tạo trạng thái mới cho từng test.

Domain unit tests không cần database, Spring context hay dịch vụ ngoài. Những kiểm tra ORM, transaction, API và wiring thuộc adapter integration/end-to-end tests riêng. Khi phân chia đúng tầng và loại bỏ phụ thuộc vào máy chạy, bộ test trở nên dễ tái tạo, chạy nhanh trong CI và phát hiện vi phạm invariant mà không bị nhiễu bởi dữ liệu môi trường.

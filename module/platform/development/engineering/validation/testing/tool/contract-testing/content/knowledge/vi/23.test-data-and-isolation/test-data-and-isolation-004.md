# Kiểm soát thời gian, định danh và nguồn ngẫu nhiên

Contract test thường được xem là kiểm tra request, response hoặc message có khớp giao ước hay không. Nhưng kết quả có thể **lúc xanh lúc đỏ dù contract và code không đổi** nếu test phụ thuộc vào đồng hồ hệ thống, ID được sinh ngẫu nhiên hoặc dữ liệu dùng chung giữa các lần chạy. Một response chứa timestamp khác nhau mỗi lần, một UUID mới làm provider state không tìm đúng bản ghi, hoặc hai test song song cùng sửa một đơn hàng đều có thể làm mất tính tái lập.

Trong Java/Spring, cần coi **thời gian, định danh và randomness là các dependency của ứng dụng**. Đưa chúng qua những điểm có thể cấu hình, kiểm soát chúng trong fixture, và cô lập dữ liệu của từng scenario. Khi đó Pact provider verification và Spring Cloud Contract generated tests có thể chạy lặp lại với cùng điều kiện, trên máy lập trình viên lẫn CI.

Bài học thuộc chương **Dữ liệu và cô lập** của module thực hành kiểm thử hợp đồng trong Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract. Trọng tâm là sử dụng `Clock`, ID generator và random source có thể thay thế; xử lý timezone/precision; xây provider state độc lập; tránh shared mutable state; và kiểm tra contract với dữ liệu ổn định nhưng vẫn đủ đại diện cho hành vi thực.

## 1. Vì sao thời gian và randomness làm contract test không ổn định?

Giả sử endpoint trả thông tin đơn hàng:

```json
{
  "orderId": "O-700",
  "status": "CREATED",
  "createdAt": "2026-12-12T10:15:30.123456Z",
  "expiresAt": "2026-12-12T10:30:30.123456Z"
}
```

Nếu implementation gọi trực tiếp `Instant.now()` ở nhiều nơi, timestamp có thể đổi giữa lần chạy. Nếu ID được tạo bằng `UUID.randomUUID()`, dữ liệu fixture có thể không biết trước ID nào để gọi endpoint. Nếu test dùng `new Random()` không có seed cố định, nội dung sinh ra có thể khác sau mỗi lần chạy.

Các nguồn không ổn định thường gặp:

| Nguồn | Ví dụ | Lỗi có thể xuất hiện |
|---|---|---|
| **System clock** | `Instant.now()`, `LocalDate.now()` | Timestamp thay đổi theo thời điểm chạy; test sát ranh giới ngày/tháng thất thường |
| **Timezone mặc định** | `ZoneId.systemDefault()` | CI và máy cá nhân tạo ngày/giờ khác nhau |
| **Độ chính xác thời gian** | Database chỉ lưu milliseconds nhưng Java giữ nanoseconds | Expected và actual khác nhau ở phần lẻ |
| **ID generator** | UUID ngẫu nhiên, sequence database | Provider state không biết ID, dữ liệu khó truy vết |
| **Random number** | `new Random()` không seed | Giá trị test thay đổi, khó tái hiện failure |
| **Thứ tự collection** | `HashMap` hoặc truy vấn không có `ORDER BY` | Response array đổi thứ tự giữa các lần chạy |
| **Shared fixture** | Nhiều test sửa cùng một row | Test song song ảnh hưởng lẫn nhau |

Một contract matcher quá rộng có thể che sự không ổn định, nhưng đó không phải cách giải quyết nguồn gốc. Mục tiêu là **đầu vào có thể kiểm soát, dữ liệu cô lập và output ổn định theo đúng phần contract cần xác minh**.

## 2. Phân biệt giá trị cố định trong test và hành vi động của production

Một test tái lập không có nghĩa production phải luôn trả cùng một timestamp hoặc ID. Nó có nghĩa **test kiểm soát được điều kiện tạo ra giá trị**.

| Thành phần | Production | Contract test |
|---|---|---|
| Thời gian hiện tại | Đồng hồ thực của ứng dụng/host, thường chuẩn hóa UTC | Đồng hồ cố định hoặc đồng hồ điều khiển được |
| ID đơn hàng | UUID/sequence/ID service theo chính sách production | ID fixture xác định hoặc generator giả lập có thể lặp lại |
| Randomness nghiệp vụ | Nguồn ngẫu nhiên phù hợp mục đích | Seed cố định hoặc fake source cho scenario |
| Timezone | Quy ước rõ, thường UTC cho timestamp | Zone tường minh và được kiểm thử riêng |
| Dữ liệu database | Dữ liệu production | Database/schema/container dành riêng cho test |
| Ordering | Theo contract hoặc semantics đã công bố | Sắp xếp rõ nếu thứ tự là một phần contract |

**Không hard-code timestamp và UUID vào implementation production chỉ để làm test xanh.** Hãy đưa dependency vào constructor hoặc Spring bean để production dùng implementation thật còn test dùng implementation xác định.

## 3. Tiêm Clock thay cho gọi Instant.now() trực tiếp

Java cung cấp `java.time.Clock` để tách khái niệm “thời điểm hiện tại” khỏi logic nghiệp vụ. Thay vì:

```java
public class OrderService {
    public Order create(CreateOrder command) {
        Instant createdAt = Instant.now();
        Instant expiresAt = createdAt.plus(Duration.ofMinutes(15));
        // persist order
        return new Order(command.orderId(), createdAt, expiresAt);
    }
}
```

hãy nhận `Clock` qua constructor:

```java
public class OrderService {
    private final Clock clock;

    public OrderService(Clock clock) {
        this.clock = clock;
    }

    public Order create(CreateOrder command) {
        Instant createdAt = Instant.now(clock);
        Instant expiresAt = createdAt.plus(Duration.ofMinutes(15));
        return new Order(command.orderId(), createdAt, expiresAt);
    }
}
```

Trong production, Spring có thể cung cấp đồng hồ UTC:

```java
@Configuration
class TimeConfiguration {
    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

Trong test, thay bằng `Clock.fixed`:

```java
@TestConfiguration
class FixedTimeTestConfiguration {
    static final Instant NOW =
        Instant.parse("2026-12-12T10:15:30Z");

    @Bean
    @Primary
    Clock testClock() {
        return Clock.fixed(NOW, ZoneOffset.UTC);
    }
}
```

Khi gọi `Instant.now(clock)`, mọi service dùng cùng bean sẽ thấy cùng thời điểm. Contract test có thể dự đoán chính xác `createdAt` và `expiresAt`, không phụ thuộc thời điểm thực tế test chạy.

**Lưu ý Spring:** chỉ có một bean `Clock` phù hợp cho injection, hoặc đánh dấu rõ bean test thay thế bean production. Không để hai bean cùng kiểu gây ambiguous injection. Cấu hình test cần được áp dụng vào đúng context của generated provider test; không tạo một Clock riêng trong một unit test rồi cho rằng toàn bộ ứng dụng Spring đã dùng nó.

## 4. Clock cố định, Clock có thể dịch chuyển và Clock theo timezone

`Clock.fixed` phù hợp khi một scenario cần thời gian bất biến. Một số scenario cần kiểm tra thời gian trôi qua, chẳng hạn đơn hết hạn sau 15 phút. Khi đó có thể dùng `Clock.offset` hoặc một clock mutable do test tự quản lý.

Ví dụ dịch đồng hồ:

```java
Clock base = Clock.fixed(
    Instant.parse("2026-12-12T10:15:30Z"),
    ZoneOffset.UTC
);

Clock fifteenMinutesLater =
    Clock.offset(base, Duration.ofMinutes(15));

Instant before = Instant.now(base);
Instant after = Instant.now(fifteenMinutesLater);
```

`Clock.offset` tạo một clock khác có thời điểm lệch so với clock nền; nó không tự làm clock nền tiến theo thời gian. Nếu cần tiến/lùi nhiều lần trong cùng test, có thể định nghĩa một `MutableClock` thread-safe hoặc tạo các clock mới theo từng mốc.

Ví dụ đơn giản về clock mutable cho test đơn luồng:

```java
final class MutableClock extends Clock {
    private Instant current;
    private final ZoneId zone;

    MutableClock(Instant initial, ZoneId zone) {
        this.current = initial;
        this.zone = zone;
    }

    void advance(Duration duration) {
        current = current.plus(duration);
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new MutableClock(current, newZone);
    }

    @Override
    public Instant instant() {
        return current;
    }
}
```

Đây là implementation tối giản cho test tuần tự; nếu cùng một instance được truy cập từ nhiều thread, việc đọc/ghi `current` cần đồng bộ hoặc dùng `AtomicReference`. Tốt hơn, mỗi scenario có một clock riêng thay vì chia sẻ clock mutable giữa test song song.

### Kiểm thử ngày địa phương và timezone

`Instant` đại diện một thời điểm trên timeline UTC. `LocalDateTime` không có timezone/offset; `LocalDate` là ngày lịch. Khi logic nghiệp vụ phụ thuộc múi giờ của cửa hàng hoặc khách hàng, truyền `ZoneId` rõ ràng:

```java
LocalDate businessDate =
    LocalDate.now(clock.withZone(ZoneId.of("Asia/Ho_Chi_Minh")));
```

Không dựa vào `ZoneId.systemDefault()` trong logic contract quan trọng. Máy developer ở Việt Nam và runner CI ở UTC có thể tạo `LocalDate` khác nhau quanh nửa đêm.

### Daylight saving time và ranh giới lịch

Nếu dịch vụ phục vụ nhiều múi giờ, không nên cộng một số giờ cố định để biểu diễn “ngày mai” hoặc “9 giờ sáng ngày kế tiếp”. Một ngày lịch ở vùng có daylight saving có thể dài 23 hoặc 25 giờ. Với lịch nghiệp vụ, dùng `ZonedDateTime`/`LocalDate` cùng `ZoneId` của miền nghiệp vụ; với thời điểm xảy ra sự kiện, dùng `Instant`.

Test cần có trường hợp sát nửa đêm, đầu/cuối tháng, năm nhuận và chuyển DST nếu vùng hỗ trợ. Các mốc nên được cố định, không đợi test tình cờ chạy đúng ngày ranh giới.

## 5. Kiểm soát độ chính xác timestamp và cách serialize

Java `Instant` có độ chính xác nanosecond; database hoặc hệ thống bên ngoài có thể chỉ lưu microsecond/millisecond. Nếu contract đòi timestamp chính xác đến nanosecond nhưng database cắt phần lẻ, generated provider test có thể thất bại dù hành vi nghiệp vụ đúng.

Ví dụ:

```text
Expected: 2026-12-12T10:15:30.123456789Z
Stored:   2026-12-12T10:15:30.123Z
Actual:   2026-12-12T10:15:30.123Z
```

Chọn một quy ước rõ:

- Nếu API cam kết chính xác milliseconds, chuẩn hóa trước khi persist hoặc serialize.
- Nếu chỉ cần timestamp hợp lệ, dùng matcher định dạng/thời gian phù hợp thay vì exact equality.
- Nếu cần kiểm tra thời điểm nghiệp vụ chính xác, so sánh sau khi áp dụng cùng quy tắc rounding/truncation.
- Luôn dùng ISO-8601 và offset/UTC rõ ràng cho instant; không bỏ timezone rồi giả định mọi consumer hiểu cùng một múi giờ.

Một helper chuẩn hóa millisecond:

```java
static Instant toMillis(Instant instant) {
    return instant.truncatedTo(ChronoUnit.MILLIS);
}
```

Đừng cắt độ chính xác chỉ để làm test qua nếu API thực sự cam kết độ chính xác cao hơn. Quy tắc làm tròn là một phần của giao ước nếu consumer dựa vào nó.

### Matcher timestamp trong contract

Nếu consumer chỉ cần trường có định dạng timestamp ISO-8601, contract có thể dùng matcher kiểu string/regex hoặc matcher ngày giờ phù hợp với toolchain. Nếu consumer cần đúng một mốc nghiệp vụ cụ thể, contract có thể dùng example chính xác và provider state cố định thời gian. Không nên dùng matcher quá rộng như “bất kỳ chuỗi nào” nếu consumer phụ thuộc vào định dạng có offset hoặc độ chính xác cụ thể.

Pact provider verification so sánh dữ liệu provider trả với matching rules đã công bố; nó không tự đồng bộ clock của consumer và provider. Spring Cloud Contract cũng cần example/matcher phù hợp và test fixture điều khiển clock để response tái lập.

## 6. Định danh ổn định: không để test phụ thuộc UUID ngẫu nhiên

Một endpoint đọc đơn thường nhận ID từ path:

```http
GET /orders/9f63b6a2-2c67-4a1d-9b84-a9d7c0e1a001
```

Nếu provider state sinh UUID mới mỗi lần nhưng Pact interaction vẫn gọi ID cố định, test có thể trả 404. Nếu test lấy UUID vừa sinh rồi cập nhật Pact request động theo một cách không được hỗ trợ, contract cũng trở nên khó đọc và khó tái lập.

Có ba chiến lược thường dùng:

1. **ID cố định cho fixture:** đơn giản, dễ đọc, phù hợp khi mỗi test có database/schema riêng.
2. **ID có namespace theo scenario/run:** giảm va chạm khi nhiều test dùng chung hạ tầng; namespace được truyền rõ ràng, không phụ thuộc random không kiểm soát.
3. **Inject ID generator:** production dùng UUID/sequence thật, test dùng generator xác định hoặc fake.

Ví dụ tách generator:

```java
public interface OrderIdGenerator {
    UUID nextId();
}

@Component
class UuidOrderIdGenerator implements OrderIdGenerator {
    @Override
    public UUID nextId() {
        return UUID.randomUUID();
    }
}

@Service
class OrderCreationService {
    private final OrderIdGenerator idGenerator;
    private final Clock clock;

    OrderCreationService(OrderIdGenerator idGenerator, Clock clock) {
        this.idGenerator = idGenerator;
        this.clock = clock;
    }

    Order create() {
        return new Order(idGenerator.nextId(), Instant.now(clock));
    }
}
```

Trong test có thể dùng generator cố định:

```java
class FixedOrderIdGenerator implements OrderIdGenerator {
    private final UUID id;

    FixedOrderIdGenerator(UUID id) {
        this.id = id;
    }

    @Override
    public UUID nextId() {
        return id;
    }
}
```

Không dùng cùng một fixed ID trong database dùng chung giữa nhiều test song song. Nếu fixture ID cố định, hãy bảo đảm mỗi test có database/schema/container riêng hoặc cleanup an toàn trước/sau scenario.

### ID xác định từ tên scenario

Trong một số test, có thể tạo ID xác định bằng namespace và tên scenario:

```java
UUID id = UUID.nameUUIDFromBytes(
    "contract-test:order-created:scenario-01"
        .getBytes(StandardCharsets.UTF_8)
);
```

Đây là ID dựa trên tên đầu vào nên cùng scenario tạo cùng ID. Nếu nhiều worker hoặc test run chia sẻ database, thêm namespace run/worker được CI cấp để tránh va chạm giữa các lần chạy. Cần chọn encoding rõ ràng và không dùng dữ liệu nhạy cảm làm namespace.

## 7. Khi nào nên dùng ID cố định, UUID ngẫu nhiên hoặc sequence?

| Nguồn ID | Điểm mạnh | Rủi ro | Cách dùng trong contract test |
|---|---|---|---|
| ID cố định trong fixture | Dễ đọc, dễ đối chiếu request/response | Va chạm khi test chia sẻ DB | Dùng database/schema cô lập theo test |
| UUID ngẫu nhiên production | Xác suất trùng rất thấp, không cần sequence tập trung | Khó dự đoán và khó tái hiện nếu test không điều khiển | Inject generator; test dùng UUID cố định |
| Sequence/identity database | Tự tăng, thuận tiện với DB | Giá trị phụ thuộc lịch sử DB, thứ tự chạy | Không assert ID tuyệt đối nếu ID không thuộc contract |
| UUID xác định theo scenario | Tái lập và có thể tạo lại | Trùng nếu namespace scenario không duy nhất | Dùng namespace rõ và storage cô lập |
| ID service bên ngoài | Quản lý tập trung | Tăng phụ thuộc mạng/hạ tầng | Fake adapter trong contract test nếu ID service ngoài phạm vi contract |

**Chỉ đưa ID vào contract nếu consumer thực sự cần hoặc tương tác phụ thuộc vào ID đó.** Nếu ID chỉ là implementation detail và consumer không dùng, provider test không nên khóa cứng giá trị sinh ra. Ngược lại, nếu consumer gửi ID trong URL hoặc dùng ID để gọi endpoint tiếp theo, nó là một phần tương tác và phải được mô tả rõ.

## 8. Kiểm soát random source và seed

Randomness có thể xuất hiện trong nghiệp vụ: chọn mã tham chiếu, phân bổ thử nghiệm, lấy mẫu, tạo token hoặc sinh dữ liệu giả. Không phải mọi nguồn random đều nên bị loại bỏ; cần **inject nguồn random theo đúng mục đích**.

Ví dụ service chọn một mức ưu đãi ngẫu nhiên:

```java
public class PromotionService {
    private final RandomGenerator random;

    public PromotionService(RandomGenerator random) {
        this.random = random;
    }

    public int chooseDiscountPercent() {
        return random.nextInt(5, 16);
    }
}
```

Production có thể dùng generator phù hợp:

```java
RandomGenerator productionRandom =
    RandomGenerator.getDefault();
```

Test có thể dùng seed cố định:

```java
RandomGenerator testRandom = new Random(123456L);
```

Với cùng implementation và cùng chuỗi lời gọi, seed cố định giúp tạo chuỗi pseudo-random có thể tái lập. Tuy nhiên, thêm/bớt một lần gọi random có thể làm các giá trị tiếp theo dịch chuyển. Nếu test cần một giá trị cụ thể cho từng scenario, **fake source trả về giá trị được định trước** thường rõ hơn seed.

### Random seed không phải cơ chế bảo mật

`java.util.Random` hoặc generator seeded phù hợp cho test và randomness không nhạy cảm; không dùng nó để tạo session token, reset password token, API key hay nonce bảo mật. Production cần `SecureRandom` hoặc cơ chế bảo mật chuyên dụng. Trong test, có thể inject một fake token provider nhưng không được để fake đó đi vào cấu hình production.

### Tránh shared random generator giữa các test song song

Một generator dùng chung có trạng thái nội bộ. Nếu hai test cùng gọi, thứ tự lời gọi có thể thay đổi chuỗi kết quả và làm test phụ thuộc lịch scheduler. Tạo generator riêng cho từng scenario hoặc inject fake độc lập. Không dùng một seed toàn cục cho toàn bộ suite nếu thứ tự test không cố định.

## 9. Phân biệt dữ liệu ngẫu nhiên với dữ liệu đại diện

Sinh dữ liệu ngẫu nhiên không tự động làm test tốt hơn. Contract test cần dữ liệu có ý nghĩa với tương tác:

- ID đúng định dạng mà consumer gửi.
- Timestamp đúng quy ước API.
- Enum thuộc giá trị consumer yêu cầu.
- Số tiền trong miền hợp lệ.
- Trạng thái provider phù hợp với interaction.

Một bộ dữ liệu random có thể vô tình không tạo ra các trường hợp biên như số tiền bằng 0, thời điểm hết hạn, Unicode, chuỗi rỗng hoặc giá trị enum mới. Vì vậy:

1. Dùng **fixture tường minh** cho các scenario quan trọng.
2. Dùng property-based/randomized test khi cần khám phá nhiều đầu vào, nhưng ghi seed để tái hiện.
3. Khi randomized test thất bại, log seed và input tối thiểu để chạy lại.
4. Giữ Pact examples dễ hiểu; không sinh một Pact mới khác nhau mỗi lần CI chỉ vì ID/timestamp random.

**Contract examples nên ổn định và dễ review.** Randomized testing bổ sung cho việc khám phá miền đầu vào, không thay thế một giao ước có thể đọc và so sánh trong code review.

## 10. Cô lập provider state và database fixture

Provider verification cần chuẩn bị state trước mỗi interaction. Với Pact, state thường được liên kết với `@State`; với Spring Cloud Contract, generated tests sử dụng base class/fixture và cơ chế setup tương ứng. Dù công cụ nào, nguyên tắc là **mỗi scenario tự tạo dữ liệu mình cần và không phụ thuộc thứ tự test**.

Ví dụ fixture:

```java
@Component
class OrderContractFixture {
    private final OrderRepository orders;

    OrderContractFixture(OrderRepository orders) {
        this.orders = orders;
    }

    void resetScenario(String orderId) {
        orders.deleteById(orderId);
    }

    void insertOrder(String orderId, OrderStatus status, Instant createdAt) {
        orders.save(new Order(orderId, status, createdAt));
    }
}
```

Provider state có thể dùng fixture:

```java
@State("order O-700 exists")
void orderExists() {
    fixture.resetScenario("O-700");
    fixture.insertOrder(
        "O-700",
        OrderStatus.CREATED,
        Instant.parse("2026-12-12T10:15:30Z")
    );
}
```

Đây là ví dụ minh họa Pact JUnit provider state. Cần đăng ký fixture trong Spring context, bảo đảm transaction đã commit nếu request được gửi qua server thread khác, và cleanup đúng dữ liệu thuộc scenario. Không xóa toàn bộ bảng nếu test khác hoặc worker khác đang dùng chung database.

### Một scenario, một vùng dữ liệu

Có thể cô lập theo một trong các cách:

- **Database/container riêng cho test suite:** phù hợp khi cần kiểm tra database engine thực tế.
- **Schema riêng theo test run/worker:** hữu ích khi nhiều job chạy song song trên cùng DB server.
- **Transaction rollback:** phù hợp với test chạy trong cùng transaction boundary; không phải lúc nào áp dụng được với random-port HTTP server hoặc message listener ở thread khác.
- **Namespace ID theo scenario:** hữu ích khi fixture cần chia sẻ một database nhưng phải tránh va chạm.

Chọn cơ chế theo topology thật. Một test có annotation `@Transactional` không tự bảo đảm dữ liệu do HTTP server thread ghi sẽ rollback cùng transaction của test method.

## 11. Dữ liệu test song song và race condition

Hai test cùng dùng `O-700` có thể gây lỗi:

```text
Test A: delete O-700
Test B: insert O-700 with status PAID
Test A: insert O-700 with status CREATED
Test B: GET O-700 -> receives CREATED (unexpected)
```

Từng thao tác có thể hợp lệ khi chạy riêng, nhưng khi chạy song song chúng can thiệp lẫn nhau. Các triệu chứng thường thấy:

- Test chỉ fail khi chạy toàn bộ suite.
- Kết quả phụ thuộc thứ tự hoặc tốc độ test.
- Có lỗi unique constraint ngẫu nhiên.
- Một Pact interaction nhận provider state của interaction khác.
- Cleanup của test này xóa dữ liệu test kia vừa tạo.

Biện pháp:

1. Tạo namespace duy nhất theo scenario hoặc worker.
2. Không dùng shared mutable fixture/static map.
3. Dùng transaction/locking/unique constraint phù hợp.
4. Chỉ cleanup dữ liệu có namespace của test hiện tại.
5. Nếu không thể cô lập, tạm chạy tuần tự và ghi rõ giới hạn; không coi đó là giải pháp lâu dài.

## 12. Cô lập state của Pact và Spring Cloud Contract

### Pact provider verification

Với Pact JVM JUnit 5, mỗi interaction có thể khai báo provider state và method `@State` chuẩn bị fixture. Nếu state nhận tham số, hãy dùng tham số để định danh scenario, không dùng dữ liệu random không truy vết. Ví dụ:

```java
@State("an order exists")
void orderExists(Map<String, Object> params) {
    String orderId = (String) params.get("orderId");
    fixture.resetScenario(orderId);
    fixture.insertOrder(
        orderId,
        OrderStatus.CREATED,
        FIXED_NOW
    );
}
```

Chi tiết chữ ký method, kiểu tham số và mapping provider-state parameters phụ thuộc phiên bản Pact JVM; ví dụ thể hiện ý tưởng. Consumer Pact có thể khai báo state parameters để provider setup biết cần tạo dữ liệu nào. Giá trị `orderId` phải thuộc contract/example và được validate trước khi đưa vào fixture.

### Spring Cloud Contract

Generated provider tests có thể dùng base class để khởi tạo dữ liệu theo contract. Contract DSL có thể cung cấp metadata/state hook theo cơ chế mà SCC version hỗ trợ; base class cần triển khai convention tương ứng. Không mặc định một method tùy ý trong base class sẽ tự chạy trước từng contract nếu plugin chưa được cấu hình để gọi nó.

Dù dùng Pact hay SCC, **không chia sẻ cùng fixture state mutable giữa các interaction**. Nếu framework chạy test song song, dùng database/schema riêng hoặc namespace độc lập; nếu không, cấu hình chạy tuần tự cho nhóm test stateful và ghi rõ vì sao.

## 13. Timestamp và ID trong Pact/SCC matcher

Một response có timestamp hoặc ID động cần quyết định consumer phụ thuộc vào điều gì:

| Field | Consumer cần gì? | Cách mô tả contract phù hợp |
|---|---|---|
| `orderId` | Dùng ID trả về để gọi endpoint khác | Kiểu/định dạng ID được kiểm tra; provider state dùng ID ổn định |
| `createdAt` | Chỉ hiển thị thời điểm | Matcher định dạng ISO-8601; không khóa exact timestamp nếu không cần |
| `expiresAt` | So sánh với thời điểm hiện tại để bật/tắt thao tác | Đảm bảo quan hệ nghiệp vụ; test clock cố định và test biên |
| `requestId` | Chỉ dùng tracing | Matcher theo định dạng, không cần example production cố định |
| `amount` | Tính toán tiền | Kiểu/scale/currency chính xác; không dùng matcher quá rộng |

Ví dụ Pact DSL cho timestamp là string theo định dạng:

```java
PactDslJsonBody body = new PactDslJsonBody()
    .stringValue("orderId", "O-700")
    .datetime(
        "createdAt",
        "yyyy-MM-dd'T'HH:mm:ssXXX",
        "2026-12-12T10:15:30Z"
    );
```

API builder cụ thể và format matcher có thể khác theo Pact JVM version; đây là minh họa ý tưởng. Nếu consumer cần chính xác milliseconds, dùng format có phần lẻ và timezone phù hợp. Matcher datetime chỉ xác nhận định dạng/giá trị theo rule; **không tự xác minh `expiresAt` lớn hơn `createdAt` 15 phút**. Quan hệ đó cần test nghiệp vụ với clock cố định.

Trong Spring Cloud Contract, có thể dùng example và matcher cho timestamp/UUID; generated test vẫn cần fixture kiểm soát Clock và ID để provider trả kết quả ổn định. Không hard-code một timestamp trong stub nhưng để provider test dùng `Instant.now()` không kiểm soát, nếu không stub và provider behavior có thể lệch nhau.

## 14. Ví dụ tích hợp: tạo đơn có thời gian hết hạn và ID xác định

Service:

```java
public record Order(
    UUID id,
    Instant createdAt,
    Instant expiresAt,
    String status
) {}

public class OrderService {
    private final Clock clock;
    private final OrderIdGenerator ids;
    private final OrderRepository repository;

    public OrderService(
            Clock clock,
            OrderIdGenerator ids,
            OrderRepository repository) {
        this.clock = clock;
        this.ids = ids;
        this.repository = repository;
    }

    public Order create() {
        Instant createdAt = Instant.now(clock);
        Order order = new Order(
            ids.nextId(),
            createdAt,
            createdAt.plus(Duration.ofMinutes(15)),
            "CREATED"
        );
        return repository.save(order);
    }
}
```

Test cấu hình các dependency:

```java
@TestConfiguration
class OrderContractTestConfig {
    static final Instant FIXED_NOW =
        Instant.parse("2026-12-12T10:15:30Z");

    static final UUID FIXED_ID =
        UUID.fromString("9f63b6a2-2c67-4a1d-9b84-a9d7c0e1a001");

    @Bean
    @Primary
    Clock contractClock() {
        return Clock.fixed(FIXED_NOW, ZoneOffset.UTC);
    }

    @Bean
    @Primary
    OrderIdGenerator contractIdGenerator() {
        return () -> FIXED_ID;
    }
}
```

Với cấu hình này, cùng một scenario tạo cùng ID và timestamp. Test có thể assert:

```java
assertEquals(FIXED_ID, order.id());
assertEquals(FIXED_NOW, order.createdAt());
assertEquals(
    FIXED_NOW.plus(Duration.ofMinutes(15)),
    order.expiresAt()
);
```

Nếu test lưu vào database dùng chung, cần reset fixture theo ID hoặc dùng database/schema riêng. Nếu nhiều test cùng dùng `FIXED_ID`, chúng không được ghi đè lên nhau; ID cố định chỉ an toàn khi **phạm vi lưu trữ cũng được cô lập**.

## 15. Cấu hình Spring test để thay dependency có kiểm soát

Một ứng dụng có thể có bean production cho Clock và ID generator. Test cần thay chúng trong **test ApplicationContext** bằng cấu hình tường minh:

```java
@SpringBootTest
@Import(OrderContractTestConfig.class)
class OrderProviderContractTest {
    @Autowired
    OrderService orderService;
}
```

Nếu cấu hình test được import vào đúng context, service được Spring tạo sẽ nhận Clock và generator thay thế. Cần chú ý:

- `@Primary` giải quyết lựa chọn khi có nhiều bean cùng kiểu, nhưng không thay thế việc hiểu bean nào đang được inject.
- `@MockBean` hoặc cơ chế thay bean tùy phiên bản Spring Boot có thể thay dependency, nhưng fake cụ thể thường dễ đọc và ít phụ thuộc framework hơn.
- Spring TestContext có thể cache ApplicationContext. Không mutate một bean singleton dùng chung giữa test classes nếu các test kỳ vọng thời gian/ID khác nhau.
- Nếu mỗi scenario cần một thời điểm khác nhau, dùng fixture/context phù hợp hoặc truyền Clock vào service test scope; tránh thay đổi global singleton giữa lúc test song song.

### Test configuration không được đi vào production

Đặt test bean trong source set test hoặc cấu hình chỉ được import bởi test. Không đặt Clock cố định hay ID generator fake trong component scan production. Nếu dùng profile, bảo đảm profile test chỉ được bật ở test runner và không bị đóng gói thành cấu hình production ngoài ý muốn.

## 16. Kiểm thử ranh giới thời gian thay vì chỉ kiểm tra một timestamp

Clock cố định giúp tái lập, nhưng test cần bao phủ logic thời gian ở các ranh giới quan trọng:

| Scenario | Mốc cố định | Điều cần xác minh |
|---|---|---|
| Đơn còn hiệu lực | Trước expiresAt một giây | Thao tác được phép |
| Đúng thời điểm hết hạn | Bằng expiresAt | Quy tắc inclusive/exclusive được thực thi rõ |
| Đã hết hạn | Sau expiresAt một nano/millisecond theo precision API | Thao tác bị từ chối |
| Qua nửa đêm | Trước/sau 00:00 theo business zone | Ngày nghiệp vụ đổi đúng |
| Cuối tháng/năm | 31/12 hoặc ngày cuối tháng | Tính chu kỳ không phụ thuộc số ngày cố định |
| Năm nhuận | 29/02 | Quy tắc lịch xử lý đúng |
| DST | Mốc chuyển giờ ở zone có DST | Không cộng giờ cố định để thay cho ngày lịch |

Ví dụ:

```java
@Test
void orderExpiresAtTheBoundary() {
    Instant expiresAt =
        Instant.parse("2026-12-12T10:30:30Z");

    Clock beforeExpiry = Clock.fixed(
        expiresAt.minusSeconds(1), ZoneOffset.UTC);
    Clock atExpiry = Clock.fixed(expiresAt, ZoneOffset.UTC);
    Clock afterExpiry = Clock.fixed(
        expiresAt.plusMillis(1), ZoneOffset.UTC);

    assertTrue(policy.isActive(beforeExpiry, expiresAt));
    assertFalse(policy.isActive(atExpiry, expiresAt));
    assertFalse(policy.isActive(afterExpiry, expiresAt));
}
```

Ví dụ giả định quy tắc hết hạn là exclusive: tại expiresAt thì đơn đã hết hạn. Nếu nghiệp vụ định nghĩa khác, thay assertion theo quy tắc đã thống nhất. Điều quan trọng là test **nêu rõ boundary**, không để một phép so sánh ngầm định khiến consumer và provider hiểu khác nhau.

## 17. Giữ thứ tự response ổn định khi contract có array

Randomness và dữ liệu test còn ảnh hưởng thứ tự collection. Nếu provider trả danh sách đơn từ database mà không có `ORDER BY`, thứ tự có thể khác tùy query plan hoặc dữ liệu. Nếu consumer contract cần một thứ tự cụ thể, provider phải đảm bảo thứ tự đó hoặc contract phải mô tả đúng rằng thứ tự không quan trọng.

Ví dụ truy vấn:

```java
List<Order> findByCustomerIdOrderByCreatedAtAscIdAsc(
    String customerId
);
```

Thêm tie-breaker ID giúp kết quả xác định khi hai đơn có cùng createdAt. Nếu thứ tự không thuộc contract, consumer test không nên assert thứ tự tùy tiện; có thể so tập phần tử theo khóa. Nhưng nếu API cam kết sắp xếp mới nhất trước, provider implementation phải có sort tương ứng và contract/consumer tests cần bảo vệ hành vi đó.

Không dựa vào thứ tự iteration của `HashMap` hoặc dữ liệu seed theo thứ tự insert để thay cho một quy tắc API.

## 18. Tái hiện failure từ CI

Khi randomized hoặc time-dependent test thất bại trên CI, cần lưu đủ thông tin để chạy lại:

- **Clock instant** và ZoneId dùng trong scenario.
- **ID namespace** hoặc ID fixture.
- **Random seed** nếu có randomized input.
- Consumer/provider version và contract interaction đang chạy.
- Test run/worker identifier nếu dữ liệu được namespace theo run.
- Các tham số provider state đã dùng, tránh ghi dữ liệu nhạy cảm.

Một báo cáo lỗi có thể ghi:

```text
scenario = order-expiry-boundary
clockInstant = 2026-12-12T10:30:30Z
zone = UTC
orderId = O-700
randomSeed = 123456
interaction = get-an-expired-order
```

Không ghi access token, thông tin cá nhân, payment data hoặc toàn bộ payload nhạy cảm vào log. Nếu seed không đủ để tái tạo vì generator phụ thuộc thứ tự lời gọi, cần ghi input đã sinh hoặc thiết kế fake source có thể phát lại.

### Randomized test phải báo seed

Nếu dùng property-based testing, cấu hình framework để in seed khi failure và cho phép chạy lại bằng seed đó. Sau khi tìm được lỗi, rút gọn thành một example/fixture xác định và thêm regression test. Không để contract provider test phụ thuộc vào một random seed khác nhau ở mỗi CI run mà không có cách replay.

## 19. Các anti-pattern làm mất tính cô lập

| Anti-pattern | Hậu quả | Thay bằng |
|---|---|---|
| Gọi `Instant.now()` rải rác trong service | Không điều khiển được thời gian trong test | Inject `Clock` |
| Dùng `ZoneId.systemDefault()` | Kết quả lệch theo host/runner | ZoneId tường minh |
| Assert timestamp nanosecond trong khi DB lưu millisecond | Test fail vì precision mismatch | Quy ước precision và normalize đúng hợp đồng |
| Dùng UUID random nhưng contract gọi ID cố định | Provider state không tạo đúng resource | Inject ID generator hoặc fixture ID |
| Seed random toàn cục cho suite | Thứ tự test làm chuỗi random thay đổi | Generator riêng theo scenario |
| Dùng `SecureRandom` fake hoặc seed trong production | Làm suy yếu bảo mật | Tách adapter test và production |
| Dùng chung database row giữa test song song | Race condition và dữ liệu rò giữa scenario | Database/schema/namespace riêng |
| Cleanup toàn bảng sau mỗi test | Xóa dữ liệu của test khác | Cleanup theo namespace |
| Dựa vào test chạy trước để seed dữ liệu | Chạy riêng thất bại, chạy suite mới xanh | Setup độc lập trong provider state |
| Dùng matcher quá rộng để che timestamp/ID thay đổi | Contract mất khả năng phát hiện lỗi định dạng | Matcher theo đúng nhu cầu consumer |
| Dùng thời gian hiện tại thật để kiểm tra expiresAt | Test phụ thuộc giờ chạy | Fixed/mutable clock và boundary tests |
| Dùng thứ tự HashMap làm thứ tự API | Response không ổn định | Sort theo quy tắc công khai hoặc không assert order |

## 20. Checklist thiết kế test data ổn định cho contract testing

- [ ] Mọi logic nghiệp vụ cần thời điểm hiện tại đều nhận `Clock` qua dependency injection.
- [ ] Production dùng clock thật; contract test dùng fixed hoặc controllable clock.
- [ ] Timezone được khai báo tường minh; không phụ thuộc timezone mặc định của máy.
- [ ] Quy ước timestamp format và precision khớp API, database và consumer.
- [ ] Các ranh giới hết hạn, nửa đêm, cuối tháng/năm và DST được kiểm thử bằng mốc cố định khi có liên quan.
- [ ] ID generator là dependency; fixture dùng ID xác định khi contract cần ID cụ thể.
- [ ] ID cố định chỉ được dùng trong vùng storage cô lập hoặc có namespace an toàn.
- [ ] Random source được inject; seed/fake được quản lý theo scenario, không dùng chung mutable generator giữa test song song.
- [ ] Randomness dùng cho bảo mật không bị thay bằng generator yếu trong production.
- [ ] Provider state tự chuẩn bị và cleanup dữ liệu của chính scenario; không phụ thuộc test khác.
- [ ] Database/container/schema hoặc namespace được thiết kế để tránh collision giữa worker.
- [ ] Transaction boundary được hiểu đúng; không giả định rollback của test bao trùm HTTP/message thread khác.
- [ ] Array ordering là một phần contract thì provider có sort xác định; nếu không, consumer test không assert thứ tự ngẫu nhiên.
- [ ] Pact/SCC matcher kiểm tra đúng định dạng và ngữ nghĩa consumer cần, không quá chặt hoặc quá rộng.
- [ ] Failure từ CI lưu clock, zone, seed, ID namespace và interaction đủ để replay mà không lộ dữ liệu nhạy cảm.
- [ ] Test configuration và fake dependencies chỉ tồn tại trong test context, không lọt vào production.

**Ghi nhớ:** contract test ổn định khi những yếu tố có thể thay đổi được đưa thành dependency có thể điều khiển và dữ liệu của từng interaction được cô lập. Dùng `Clock` để kiểm soát thời gian, ID generator để định danh resource, random source có seed/fake để tái lập, và provider fixture riêng để tránh state rò giữa test. Khi các nguồn này được quản lý rõ, Pact provider verification và Spring Cloud Contract generated tests có thể phát hiện thay đổi giao ước thực sự thay vì thất bại vì đồng hồ, UUID hoặc thứ tự chạy test.


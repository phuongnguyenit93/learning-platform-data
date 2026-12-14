# Tổ chức phép kiểm thử theo Arrange–Act–Assert

> **Mục tiêu học tập:** Sau bài này, người học có thể (1) giải thích Arrange–Act–Assert (AAA) và mục đích của từng pha; (2) chuẩn bị fixture, tiền điều kiện và dependency mà không che giấu hành vi đang kiểm; (3) đặt một hành động chính trong pha Act và xác minh kết quả ở pha Assert; (4) phân biệt assertion về return value, state và side effect; (5) tổ chức setup/teardown bằng JUnit 5 sao cho test độc lập và cleanup an toàn; (6) viết assertion rõ ràng, có thông báo chẩn đoán và gắn với contract; (7) chia test theo một behavior hoặc một quy tắc có ý nghĩa; (8) dùng parameterized test cho các trường hợp cùng cấu trúc; (9) kiểm thử bất đồng bộ bằng condition và deadline thay vì sleep tùy tiện; (10) refactor một test dài, khó đọc thành các test AAA có tên mô tả; và (11) nhận diện anti-pattern làm test khó hiểu, flaky hoặc tạo false confidence.

Bài thuộc chương **Thực hành tổng hợp** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Mô-đun xây dựng nền tảng kiểm thử phần mềm từ phân biệt *error – defect – failure*, *verification – validation*, cấp độ và loại kiểm thử đến thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro. Bài này dùng một cấu trúc đơn giản để tổ chức test case sao cho người đọc nhanh chóng nhận ra điều kiện ban đầu, hành vi được thực hiện và bằng chứng chứng minh kết quả.

## 1. Arrange–Act–Assert là gì?

**Arrange–Act–Assert (AAA)** là cách tổ chức một phép kiểm thử thành ba pha:

1. **Arrange:** chuẩn bị đối tượng, dependency, dữ liệu và trạng thái ban đầu.
2. **Act:** thực hiện hành vi đang được kiểm tra.
3. **Assert:** xác minh kết quả quan sát được so với expected result.

Mẫu cơ bản:

~~~java
@Test
void waivesShippingFeeAtThreshold() {
    // Arrange
    ShippingFeeCalculator calculator =
        new ShippingFeeCalculator(500_000, 30_000);
    int orderTotal = 500_000;

    // Act
    int actualFee = calculator.calculate(orderTotal);

    // Assert
    assertEquals(0, actualFee);
}
~~~

Pha Arrange tạo calculator với ngưỡng miễn phí 500.000 VND và chuẩn bị tổng đơn đúng bằng ngưỡng. Pha Act gọi hành vi tính phí một lần. Pha Assert xác minh kết quả là 0 theo quy tắc đã nêu.

AAA không phải cú pháp bắt buộc của JUnit hay một framework. Đây là quy ước tư duy giúp test có cấu trúc, dễ đọc, dễ chẩn đoán và dễ review.

### 1.1. Vì sao chia thành ba pha?

Khi một test fail, người đọc cần trả lời nhanh:
- Điều kiện ban đầu là gì?
- Hành vi nào vừa được thực hiện?
- Expected result là gì và actual result khác ở đâu?

Nếu setup, hành động, assertion và cleanup trộn lẫn, người đọc phải lần theo nhiều dòng để hiểu test. AAA tạo ranh giới nhận thức, nhờ đó giảm thời gian đọc và điều tra.

### 1.2. AAA không yêu cầu mỗi pha chỉ có một dòng

Arrange có thể gồm nhiều bước nếu một behavior cần nhiều tiền điều kiện. Assert có thể có nhiều assertion nếu chúng cùng xác minh một kết quả hoặc invariant.

Điểm quan trọng:
- Arrange không nên âm thầm thực hiện behavior chính đang kiểm;
- Act nên làm nổi bật hành động mục tiêu;
- Assert nên xác minh đúng contract và side effect liên quan;
- test không nên chứa nhiều kịch bản độc lập nối tiếp nhau.

## 2. Arrange: chuẩn bị điều kiện và fixture

Arrange tạo trạng thái đầu vào mà test cần để thực hiện một hành vi. Đây là nơi đặt:
- object hoặc service đang kiểm;
- input;
- fixture và test data;
- dependency giả hoặc thật theo test level;
- clock, random source hoặc ID generator có thể điều khiển;
- trạng thái ban đầu trong repository/database;
- cấu hình và quyền cần thiết.

### 2.1. Chuẩn bị tiền điều kiện tường minh

Một test tốt cho biết tại sao input dẫn đến kết quả mong đợi.

Ví dụ quy tắc:
- đơn từ 500.000 VND trở lên được miễn phí giao hàng;
- đơn thấp hơn ngưỡng chịu phí 30.000 VND.

~~~java
@Test
void chargesShippingBelowFreeShippingThreshold() {
    // Arrange
    ShippingFeeCalculator calculator =
        new ShippingFeeCalculator(500_000, 30_000);
    int orderTotal = 499_999;

    // Act
    int actualFee = calculator.calculate(orderTotal);

    // Assert
    assertEquals(30_000, actualFee);
}
~~~

Tên test, dữ liệu và assertion cùng nói về một behavior: đơn thấp hơn ngưỡng phải trả phí. Người đọc không cần đoán tại sao con số 499.999 được chọn.

### 2.2. Test data phải phù hợp với mục tiêu

Không dùng một bộ dữ liệu lớn và phức tạp nếu test chỉ cần một điều kiện đơn giản. Dữ liệu thừa làm tăng:
- số tiền điều tra khi failure;
- phụ thuộc không cần thiết;
- khả năng setup sai;
- độ khó hiểu của expected result.

Ngược lại, dữ liệu phải đủ để tái hiện điều kiện thực tế. Nếu test kiểm transaction giữa order và payment, một object trong bộ nhớ không thể thay thế hoàn toàn database integration.

### 2.3. Fixture là gì?

**Fixture** là dữ liệu, object, dependency hoặc trạng thái được chuẩn bị để test có thể chạy. Fixture có thể là:
- object tạo trực tiếp trong test;
- builder hoặc factory;
- fake repository;
- test database record;
- file tạm;
- container database/broker;
- test account;
- clock giả;
- message đã seed vào queue.

Fixture nên có ownership rõ. Test cần biết ai tạo, ai sử dụng và ai dọn dẹp tài nguyên đó.

### 2.4. Dùng fixture nhỏ và có ý nghĩa

Ví dụ builder cho một booking:

~~~java
final class BookingFixture {
    static Booking pending(String id, String slotId) {
        return new Booking(
            id,
            slotId,
            BookingStatus.PENDING
        );
    }
}
~~~

Trong test:

~~~java
@Test
void confirmsPendingBooking() {
    // Arrange
    Booking booking = BookingFixture.pending("B-101", "S-9");
    InMemoryBookingRepository repository =
        new InMemoryBookingRepository();
    repository.save(booking);

    // Act
    Booking result = service.confirm("B-101");

    // Assert
    assertEquals(BookingStatus.CONFIRMED, result.status());
}
~~~

Ví dụ minh họa giả định service và fixture được cấu hình trong lớp test. Factory chỉ nên chứa các giá trị mặc định phổ biến; trường quan trọng của test vẫn cần được thể hiện tại nơi gọi để không che tiền điều kiện.

### 2.5. Tránh fixture quá thông minh

Một fixture trở nên khó hiểu nếu:
- tự gọi nhiều service;
- tạo side effect ngoài ý muốn;
- có nhiều cờ boolean không rõ ý nghĩa;
- tự suy ra dữ liệu từ trạng thái toàn cục;
- có logic nghiệp vụ riêng;
- phụ thuộc thứ tự test khác.

Fixture nên giúp tạo trạng thái, không thay thế behavior đang được kiểm.

## 3. Act: thực hiện hành vi đang kiểm

Act là bước kích hoạt behavior mà test muốn xác minh. Thông thường, nên làm rõ một lời gọi hoặc một thao tác chính.

Ví dụ:

~~~java
// Act
PaymentResult result = paymentService.charge(command);
~~~

Người đọc biết chính xác điều gì đang được kiểm: hành vi charge theo command đó.

### 3.1. Một hành động chính giúp test có trọng tâm

Nếu một test lần lượt:
1. tạo account;
2. đăng nhập;
3. tạo order;
4. thanh toán;
5. hủy order;
6. hoàn tiền;

thì khi test fail, không rõ test đang bảo vệ behavior nào. Có thể đây là một E2E workflow hợp lệ, nhưng cần đặt tên và assertion theo mục tiêu workflow. Với unit test hoặc service test, nên tách các behavior thành các test độc lập.

### 3.2. Act có thể bất đồng bộ

Một hành động có thể trả về:
- Future;
- CompletableFuture;
- CompletionStage;
- publisher/stream;
- job ID để xử lý nền;
- HTTP response báo đã nhận yêu cầu.

Khi đó, Act gồm thao tác khởi tạo hành vi và lấy handle/reference cần thiết. Assert phải chờ đúng điều kiện hoàn tất theo contract, không giả định rằng lời gọi trả về nghĩa là mọi side effect đã xong.

### 3.3. Đừng đưa assertion vào giữa Act

Một số test gọi behavior rồi kiểm từng bước trước khi gọi tiếp behavior khác. Điều đó có thể hợp lệ với một workflow nhiều bước, nhưng làm mờ ranh giới AAA.

Nếu workflow gồm nhiều hành động có ý nghĩa độc lập, cân nhắc:
- chia thành các test;
- dùng một test workflow có tên mô tả;
- hoặc kiểm từng transition qua một abstraction có mục tiêu rõ.

Không nên biến test thành script dài chỉ để kiểm nhiều chức năng trong một lần chạy.

## 4. Assert: xác minh kết quả và bằng chứng

Assert so sánh actual result với expected result dựa trên requirement, contract, invariant hoặc test basis.

Có thể xác minh:
- return value;
- exception hoặc error code;
- state sau hành động;
- record đã lưu;
- event đã phát;
- dependency được gọi với tham số đúng;
- side effect không xảy ra;
- số lượng hoặc thứ tự theo contract;
- thời gian hoàn tất trong deadline;
- invariant giữa nhiều object.

### 4.1. Assertion phải nói đúng điều cần bảo vệ

Ví dụ yếu:

~~~java
assertTrue(result != null);
~~~

Assertion này chỉ chứng minh object không null. Nó không chứng minh thanh toán được duyệt, đúng số tiền hoặc liên kết đúng order.

Assertion rõ hơn:

~~~java
assertEquals(PaymentStatus.APPROVED, result.status());
assertEquals(500_000, result.amount());
assertEquals("O-100", result.orderId());
~~~

Chỉ thêm các assertion thuộc cùng behavior và contract. Không kiểm mọi field không liên quan vì điều đó làm test mong manh.

### 4.2. Assert return value và state

Một method có thể trả kết quả đúng nhưng không lưu state đúng. Nếu behavior contract yêu cầu cả hai, cần kiểm cả hai.

Ví dụ:

~~~java
// Act
Booking result = service.confirm("B-101");

// Assert
assertEquals(BookingStatus.CONFIRMED, result.status());
assertEquals(
    BookingStatus.CONFIRMED,
    repository.findById("B-101").orElseThrow().status()
);
~~~

Đây là hai quan sát của cùng behavior xác nhận booking: response và state persisted. Nếu test chỉ kiểm return value, bug không ghi database có thể bị bỏ sót.

### 4.3. Assert side effect

Side effect là thay đổi hoặc tương tác bên ngoài giá trị trả về:
- ghi database;
- phát event;
- gửi notification;
- gọi payment provider;
- tạo file;
- cập nhật cache;
- ghi audit record.

Ví dụ nếu xác nhận booking phải phát một event:

~~~java
assertEquals(1, publisher.publishedEvents().size());
assertEquals("B-101", publisher.publishedEvents().get(0).bookingId());
~~~

Cần kiểm side effect có ý nghĩa theo contract. Không nên assert mọi lời gọi private helper hoặc thứ tự nội bộ không được cam kết.

### 4.4. Assert rằng side effect không xảy ra

Một số behavior quan trọng là ngăn hành động:
- payment bị từ chối thì không charge;
- user không có quyền thì không đọc dữ liệu;
- validation fail thì không ghi record;
- duplicate request không tạo giao dịch thứ hai.

Ví dụ:

~~~java
assertEquals(PaymentStatus.DECLINED, result.status());
assertEquals(0, gateway.chargeCount());
assertTrue(repository.findByOrderId("O-100").isEmpty());
~~~

Không chỉ kiểm message lỗi. Hãy kiểm invariant và side effect bị cấm nếu chúng thuộc rủi ro đang bảo vệ.

### 4.5. Assert phải có oracle độc lập

Expected không nên được lấy từ chính implementation đang kiểm theo cách làm test lặp lại cùng bug.

Ví dụ không nên gọi lại hàm tính expected fee nếu đó là cùng logic đã dùng trong production. Hãy tính expected từ rule được xác nhận hoặc bảng quyết định độc lập.

## 5. JUnit 5: các assertion thường dùng

JUnit Jupiter cung cấp nhiều assertion phù hợp cho các dạng kết quả.

### 5.1. Giá trị bằng nhau

~~~java
assertEquals(expected, actual);
assertEquals(expected, actual, "Mô tả điều kiện mong đợi");
~~~

Với số tiền, cần thống nhất kiểu biểu diễn và rounding. Nếu dùng integer minor units hoặc decimal, assertion phải theo contract tiền tệ.

### 5.2. Nhiều assertion cùng một kết quả với assertAll

~~~java
assertAll(
    () -> assertEquals("O-100", result.orderId()),
    () -> assertEquals(PaymentStatus.APPROVED, result.status()),
    () -> assertEquals(500_000, result.amount())
);
~~~

assertAll chạy các assertion trong nhóm và báo nhiều failure cùng lúc. Chỉ gom assertion cùng một behavior hoặc cùng một object result. Không dùng assertAll để gom các kịch bản không liên quan.

### 5.3. Kiểm tra exception

~~~java
@Test
void rejectsNegativeAmount() {
    // Arrange
    PaymentService service = new PaymentService(fakeGateway);
    PaymentCommand command =
        new PaymentCommand("O-100", -1);

    // Act + Assert
    InvalidAmountException error = assertThrows(
        InvalidAmountException.class,
        () -> service.charge(command)
    );

    assertEquals("AMOUNT_MUST_BE_NON_NEGATIVE", error.code());
}
~~~

Trong trường hợp exception chính là kết quả mong đợi, hành động và assertion có thể nằm cùng một biểu thức assertThrows. Vẫn cần chuẩn bị input rõ ràng ở Arrange và kiểm loại/mã lỗi có ý nghĩa ở Assert.

### 5.4. Kiểm tra collection

~~~java
assertEquals(2, results.size());
assertIterableEquals(expectedIds, actualIds);
assertTrue(results.stream().allMatch(Order::isValid));
~~~

Chọn assertion phản ánh contract:
- nếu thứ tự có ý nghĩa, so sánh thứ tự;
- nếu contract chỉ yêu cầu tập phần tử, so sánh set;
- nếu không có bảo đảm thứ tự, đừng ép một thứ tự tùy ý.

### 5.5. Thông báo failure

Một assertion tốt giúp người đọc biết expected, actual, test case hoặc business rule và ID dữ liệu liên quan.

~~~java
assertEquals(
    30_000,
    actualFee,
    () -> "Phí giao hàng của đơn dưới ngưỡng phải là 30.000 VND"
);
~~~

Không nhồi toàn bộ log hoặc dữ liệu nhạy cảm vào message.

## 6. One behavior per test: một test, một hành vi có ý nghĩa

Nguyên tắc “one behavior per test” giúp mỗi test trả lời một câu hỏi rõ ràng. Nó không có nghĩa mỗi test chỉ được có một assertion.

Ví dụ một behavior “từ chối thanh toán khi số tiền âm” có thể cần kiểm:
- exception type;
- error code;
- gateway không bị gọi;
- order không đổi trạng thái.

Các assertion này cùng chứng minh một behavior và một invariant.

### 6.1. Tách test theo điều kiện hoặc quy tắc khác nhau

Không nên viết một test như sau:

~~~java
@Test
void paymentScenarios() {
    assertEquals(PaymentStatus.APPROVED, service.charge(validCommand()).status());
    assertEquals(PaymentStatus.DECLINED, service.charge(declinedCommand()).status());
    assertThrows(InvalidAmountException.class,
        () -> service.charge(negativeCommand()));
}
~~~

Test này kiểm nhiều scenario. Nếu assertion thứ hai fail, trường hợp âm không được chạy. Tên test cũng không cho biết scenario nào đang được bảo vệ.

Tách thành:
- approves a valid payment;
- returns declined for a declined provider response;
- rejects a negative amount without calling the gateway.

### 6.2. Một test có thể kiểm nhiều kết quả liên quan

Ví dụ sau một lệnh confirm:
- booking chuyển sang confirmed;
- một event BookingConfirmed được phát;
- event mang đúng booking ID.

Đây là các hậu quả liên quan của cùng một command. Có thể đặt trong một test vì chúng cùng xác minh behavior confirm.

### 6.3. Không chia quá nhỏ một cách máy móc

Nếu một test chỉ có một assertion trivial nhưng phải dựng một hệ thống lớn, việc chia thêm có thể làm fixture lặp lại và khó duy trì. Dùng fixture hoặc parameterized tests để giữ cấu trúc mà không hy sinh trọng tâm.

## 7. Setup, fixture và teardown trong JUnit 5

JUnit 5 cung cấp lifecycle annotations để tổ chức phần chuẩn bị và dọn dẹp.

### 7.1. @BeforeEach và @AfterEach

- @BeforeEach: chạy trước mỗi test method.
- @AfterEach: chạy sau mỗi test method, kể cả khi test fail.
- Thích hợp tạo fixture mới và cleanup tài nguyên theo từng test.

~~~java
class BookingServiceTest {
    private InMemoryBookingRepository repository;
    private RecordingEventPublisher publisher;
    private BookingService service;

    @BeforeEach
    void setUp() {
        repository = new InMemoryBookingRepository();
        publisher = new RecordingEventPublisher();
        service = new BookingService(repository, publisher);
    }

    @AfterEach
    void tearDown() {
        repository.clear();
        publisher.clear();
    }
}
~~~

Ví dụ này dùng in-memory fixture có thể reset. Với tài nguyên có vòng đời riêng như file, socket hoặc container, ưu tiên try-with-resources, JUnit extension hoặc API quản lý tài nguyên phù hợp.

### 7.2. @BeforeAll và @AfterAll

- @BeforeAll: chạy một lần trước các test trong class.
- @AfterAll: chạy một lần sau cùng.

Theo mặc định, method này thường cần static. Có thể dùng @TestInstance(TestInstance.Lifecycle.PER_CLASS) để dùng instance method, nhưng cần hiểu vòng đời instance và trạng thái chia sẻ.

Dùng cho tài nguyên khởi tạo đắt đỏ nhưng bất biến hoặc có thể chia sẻ an toàn, ví dụ một container database dùng chung. Không đặt mutable test data dùng chung nếu các test có thể ảnh hưởng lẫn nhau.

### 7.3. @TestInstance và trạng thái chia sẻ

Với lifecycle mặc định PER_METHOD, JUnit tạo instance test class mới cho mỗi test method. Với PER_CLASS, cùng một instance được dùng cho nhiều test method.

Nếu dùng PER_CLASS:
- tránh giữ state mutable giữa test;
- reset fixture rõ ràng;
- không phụ thuộc thứ tự chạy;
- bảo đảm test chạy song song không tranh chấp dữ liệu.

Không dùng trạng thái class-level để truyền kết quả từ test này sang test khác.

### 7.4. @TempDir và tài nguyên tạm

JUnit 5 hỗ trợ @TempDir để tạo thư mục tạm cho test:

~~~java
@Test
void writesReportToTemporaryDirectory(@TempDir Path tempDir) throws IOException {
    // Arrange
    Path report = tempDir.resolve("report.txt");
    ReportWriter writer = new ReportWriter();

    // Act
    writer.write(report, "daily-summary");

    // Assert
    assertTrue(Files.exists(report));
    assertEquals("daily-summary", Files.readString(report));
}
~~~

Thư mục tạm được JUnit quản lý theo lifecycle. Cách này giúp test độc lập và không ghi đè file trong workspace chung.

### 7.5. Teardown không được che failure gốc

Nếu test fail trong Assert và cleanup cũng fail, thông tin cleanup có thể làm log khó hiểu. Cleanup nên:
- chỉ dọn resource do test sở hữu;
- có thể chạy nhiều lần an toàn nếu cần;
- không xóa dữ liệu của run khác;
- ghi rõ resource nào không dọn được;
- không che exception gốc nếu framework hỗ trợ quản lý exception.

Với database dùng chung, cleanup theo namespace hoặc transaction phù hợp; không xóa toàn bảng để làm sạch test.

## 8. Fixture, factory và helper: đặt ở đâu?

Có ba mức tổ chức phổ biến.

### 8.1. Fixture ngay trong test

Phù hợp khi dữ liệu nhỏ và đặc thù:

~~~java
@Test
void rejectsExpiredCoupon() {
    // Arrange
    Coupon coupon = new Coupon(
        "SAVE10",
        LocalDate.of(2030, 1, 1),
        LocalDate.of(2030, 1, 31)
    );
    LocalDate today = LocalDate.of(2030, 2, 1);
    CouponValidator validator = new CouponValidator();

    // Act
    ValidationResult result = validator.validate(coupon, today);

    // Assert
    assertEquals(ValidationCode.EXPIRED, result.code());
}
~~~

Ngày được cố định để test không phụ thuộc ngày chạy. Nếu logic lấy clock từ hệ thống, hãy đưa Clock vào dependency và dùng Clock.fixed.

### 8.2. Factory hoặc builder

Dùng khi object có nhiều field nhưng phần lớn có default hợp lệ:

~~~java
final class OrderBuilder {
    private String id = "O-100";
    private int total = 300_000;
    private OrderStatus status = OrderStatus.DRAFT;

    OrderBuilder withId(String value) {
        id = value;
        return this;
    }

    OrderBuilder withTotal(int value) {
        total = value;
        return this;
    }

    OrderBuilder withStatus(OrderStatus value) {
        status = value;
        return this;
    }

    Order build() {
        return new Order(id, total, status);
    }
}
~~~

Trong test, chỉ override thuộc tính có ý nghĩa:

~~~java
Order order = new OrderBuilder()
    .withTotal(500_000)
    .build();
~~~

Không nên builder có hàng chục tùy chọn mặc định khó hiểu. Field ảnh hưởng expected cần được nêu rõ trong test.

### 8.3. Helper method

Helper hữu ích khi:
- một đoạn setup lặp lại nhiều lần;
- tên helper mô tả trạng thái tạo ra;
- helper không giấu behavior chính;
- thay đổi helper không làm test khác đổi nghĩa ngoài ý muốn.

Ví dụ tên rõ:
- aPendingBooking();
- anActiveMember();
- aPaymentProviderReturningTimeout();
- anOrderWithTotal(500_000).

Tên mơ hồ như prepare(), setupData() hoặc doStuff() không giúp người đọc hiểu fixture.

## 9. Parameterized tests: nhiều input, cùng một behavior

Parameterized test cho phép chạy cùng cấu trúc test với nhiều bộ dữ liệu. Đây là lựa chọn tốt khi nhiều trường hợp kiểm cùng một quy tắc.

JUnit 5 cung cấp @ParameterizedTest và các source như @ValueSource, @CsvSource, @MethodSource, @EnumSource.

### 9.1. @CsvSource cho bảng input/output nhỏ

~~~java
@ParameterizedTest
@CsvSource({
    "0, 30000",
    "499999, 30000",
    "500000, 0",
    "500001, 0"
})
void calculatesShippingFeeAtBoundaries(int total, int expectedFee) {
    // Arrange
    ShippingFeeCalculator calculator =
        new ShippingFeeCalculator(500_000, 30_000);

    // Act
    int actualFee = calculator.calculate(total);

    // Assert
    assertEquals(expectedFee, actualFee);
}
~~~

Mỗi hàng là một trường hợp của cùng behavior: tính phí theo ngưỡng. Tên test và tham số giúp phân biệt input.

### 9.2. @MethodSource cho object hoặc dữ liệu phức tạp

~~~java
static Stream<Arguments> invalidAmounts() {
    return Stream.of(
        Arguments.of(-1, "AMOUNT_NEGATIVE"),
        Arguments.of(Integer.MIN_VALUE, "AMOUNT_NEGATIVE")
    );
}

@ParameterizedTest
@MethodSource("invalidAmounts")
void rejectsInvalidAmounts(int amount, String expectedCode) {
    // Arrange
    PaymentService service = new PaymentService(fakeGateway);

    // Act + Assert
    InvalidAmountException error = assertThrows(
        InvalidAmountException.class,
        () -> service.charge(new PaymentCommand("O-100", amount))
    );

    assertEquals(expectedCode, error.code());
}
~~~

Method source phù hợp khi dữ liệu cần object builder hoặc nhiều field. Nên đặt tên argument hoặc display name để báo cáo test dễ đọc.

### 9.3. Khi nào không nên dùng parameterized test?

Không dùng parameterized chỉ để gom các behavior khác nhau vào một method. Nếu mỗi trường hợp cần setup, action hoặc assertion khác hẳn, các test riêng sẽ dễ hiểu hơn.

Parameterized test cũng không nên tạo hàng trăm trường hợp khó đọc từ một CSV dài. Khi dữ liệu phức tạp, dùng named arguments hoặc test factory có cấu trúc rõ.

### 9.4. Dữ liệu biên và decision table

Parameterized test rất phù hợp với:
- dưới ngưỡng;
- đúng ngưỡng;
- trên ngưỡng;
- input rỗng;
- input lớn nhất;
- trạng thái hợp lệ/không hợp lệ;
- kết hợp các điều kiện logic.

Tuy nhiên, số trường hợp phải xuất phát từ requirement và risk, không phải thêm input ngẫu nhiên cho đủ số lượng.

## 10. Kiểm thử bất đồng bộ theo condition và deadline

Một hành động bất đồng bộ có thể hoàn tất sau khi method khởi tạo đã trả về. Test phải đợi điều kiện có ý nghĩa, đồng thời có giới hạn thời gian để không treo vô hạn.

### 10.1. Với CompletableFuture

~~~java
@Test
void completesPaymentWithinDeadline() throws Exception {
    // Arrange
    PaymentService service = new PaymentService(fakeGateway);
    PaymentCommand command = new PaymentCommand("O-100", 500_000);

    // Act
    CompletableFuture<PaymentResult> future =
        service.chargeAsync(command);

    // Assert
    PaymentResult result = future.get(2, TimeUnit.SECONDS);
    assertEquals(PaymentStatus.APPROVED, result.status());
}
~~~

get với timeout giúp test kết thúc trong thời hạn xác định. Nếu quá hạn, test nhận TimeoutException. Cần phân biệt timeout của test với timeout được contract cho phép ở dependency.

### 10.2. Với eventual consistency

Nếu command phát event và read model cập nhật sau, không nên dùng sleep cố định rồi đọc một lần:

~~~java
Thread.sleep(1000);
assertEquals(expectedStatus, repository.findStatus(id));
~~~

Test có thể fail khi môi trường chậm hơn một giây hoặc lãng phí thời gian khi cập nhật xong sớm.

Thay vào đó, chờ condition với deadline:

~~~java
await()
    .atMost(Duration.ofSeconds(5))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() ->
        assertEquals(
            BookingStatus.CONFIRMED,
            repository.findStatus("B-101")
        )
    );
~~~

Ví dụ này dùng thư viện Awaitility, cần thêm dependency vào test project. Nếu không dùng thư viện đó, có thể viết polling helper có deadline dựa trên monotonic clock. Dù dùng cách nào, timeout phải xuất phát từ contract hoặc giới hạn môi trường đã xác định.

### 10.3. Chờ đúng điều kiện, không chờ tùy tiện

Condition có thể là:
- future hoàn tất;
- job đạt trạng thái completed;
- event có correlation ID xuất hiện;
- record đạt trạng thái mong đợi;
- queue có số lượng message phù hợp;
- callback được nhận.

Không chờ một điều kiện chung như “có dữ liệu” nếu test cần xác minh đúng operation ID hoặc đúng trạng thái.

### 10.4. Kiểm side effect bất đồng bộ

Khi kiểm email/event/job:
- liên kết bằng correlation ID;
- chờ đúng message hoặc record;
- kiểm số lượng side effect;
- kiểm duplicate theo contract;
- giới hạn deadline;
- cleanup resource sau khi thu evidence.

Nếu test runner retry toàn bộ test sau timeout, side effect attempt đầu có thể vẫn tồn tại. Cần idempotency hoặc namespace riêng trước khi retry scenario.

## 11. Refactor một test dài thành cấu trúc AAA

### 11.1. Trước refactor: nhiều hành vi trộn lẫn

~~~java
@Test
void bookingFlow() throws Exception {
    var repository = new InMemoryBookingRepository();
    var publisher = new RecordingEventPublisher();
    var service = new BookingService(repository, publisher);

    repository.save(new Booking("B-101", "S-9", BookingStatus.PENDING));

    var result = service.confirm("B-101");
    assertNotNull(result);
    assertEquals(BookingStatus.CONFIRMED, result.status());

    var events = publisher.publishedEvents();
    assertEquals(1, events.size());
    assertEquals("B-101", events.get(0).bookingId());

    repository.save(new Booking("B-102", "S-10", BookingStatus.PENDING));
    var second = service.cancel("B-102");
    assertEquals(BookingStatus.CANCELLED, second.status());

    assertEquals(2, repository.count());
}
~~~

Test này kiểm ít nhất hai behavior: confirm và cancel. Tên bookingFlow không nói rõ mục tiêu. Khi assertion về event fail, scenario cancel không chạy. Assertion cuối count bằng 2 cũng không làm rõ invariant cần bảo vệ.

### 11.2. Sau refactor: mỗi test có một behavior

~~~java
class BookingServiceTest {
    private InMemoryBookingRepository repository;
    private RecordingEventPublisher publisher;
    private BookingService service;

    @BeforeEach
    void setUp() {
        repository = new InMemoryBookingRepository();
        publisher = new RecordingEventPublisher();
        service = new BookingService(repository, publisher);
    }

    @Test
    void confirmsPendingBookingAndPublishesEvent() {
        // Arrange
        Booking booking =
            new Booking("B-101", "S-9", BookingStatus.PENDING);
        repository.save(booking);

        // Act
        Booking result = service.confirm("B-101");

        // Assert
        assertAll(
            () -> assertEquals(
                BookingStatus.CONFIRMED,
                result.status()
            ),
            () -> assertEquals(
                BookingStatus.CONFIRMED,
                repository.findById("B-101").orElseThrow().status()
            ),
            () -> assertEquals(1, publisher.publishedEvents().size()),
            () -> assertEquals(
                "B-101",
                publisher.publishedEvents().get(0).bookingId()
            )
        );
    }

    @Test
    void cancelsPendingBooking() {
        // Arrange
        repository.save(
            new Booking("B-102", "S-10", BookingStatus.PENDING)
        );

        // Act
        Booking result = service.cancel("B-102");

        // Assert
        assertEquals(BookingStatus.CANCELLED, result.status());
    }
}
~~~

Sau refactor:
- tên test mô tả behavior;
- Arrange chỉ tạo booking cần thiết;
- Act có một command chính;
- Assert kiểm kết quả và side effect liên quan;
- failure của confirm không ngăn test cancel chạy;
- fixture chung chỉ chứa dependency, còn tiền điều kiện quan trọng nằm ngay trong test.

### 11.3. Không refactor chỉ để có ba comment

AAA là công cụ làm rõ ý nghĩa. Nếu thêm comment Arrange, Act, Assert nhưng vẫn có nhiều behavior, hidden side effect và helper mơ hồ, test chưa thực sự tốt hơn.

Có thể dùng blank line hoặc helper rõ nghĩa thay cho comment. Điều quan trọng là cấu trúc đọc được.

## 12. Những anti-pattern thường gặp

| Anti-pattern | Vì sao có vấn đề | Cách cải thiện |
|---|---|---|
| Test có nhiều behavior không liên quan | Failure che các scenario sau, tên test mơ hồ | Tách test theo behavior |
| Arrange quá nhiều logic | Setup khó hiểu và có thể tự chứa defect | Dùng fixture nhỏ, factory rõ |
| Act có nhiều command độc lập | Không biết command nào gây failure | Một hành động chính hoặc workflow có tên rõ |
| Assertion yếu như not-null | Không bảo vệ contract | Assert value, state và invariant |
| Expected lấy từ cùng implementation | Test lặp lại cùng lỗi | Expected độc lập theo rule |
| Assert mọi field nội bộ | Test mong manh khi refactor | Chỉ assert behavior được cam kết |
| Sleep cố định | Flaky và lãng phí thời gian | Chờ condition với deadline |
| Shared mutable fixture | Test phụ thuộc thứ tự hoặc song song | Fixture mới/namespace riêng |
| Teardown xóa dữ liệu toàn cục | Có thể ảnh hưởng test khác | Cleanup theo resource owner |
| Helper tên mơ hồ | Che tiền điều kiện | Tên mô tả trạng thái được tạo |
| Test tự bắt exception rồi pass | Che failure thật | Dùng assertThrows hoặc để exception fail |
| Retry đến khi pass | Che flaky/product defect | Giữ attempt đầu và phân loại |
| Một test kiểm quá nhiều layer | Chậm và khó định vị | Phân chia bằng chứng theo test level |
| Parameterized cho behavior khác nhau | Setup/assertion rối | Test riêng hoặc nguồn dữ liệu có cấu trúc |
| Assertion phụ thuộc thứ tự không được bảo đảm | Fail ngẫu nhiên | Kiểm set hoặc contract ordering |
| Cleanup trong Assert | Trộn verify với teardown | Dùng lifecycle/resource management |

## 13. Checklist review một test theo AAA

**Arrange**
- [ ] Test objective và tiền điều kiện có rõ?
- [ ] Input có đại diện đúng trường hợp cần kiểm?
- [ ] Fixture có tối thiểu và có ownership?
- [ ] Dependency được chọn đúng (real/fake/stub)?
- [ ] Clock/random/state được kiểm soát khi cần?
- [ ] Setup có side effect nào cần được ghi nhận?

**Act**
- [ ] Hành động chính có nổi bật?
- [ ] Test gọi đúng behavior cần kiểm?
- [ ] Không có nhiều scenario độc lập trong một test?
- [ ] Async operation có handle hoặc correlation ID để quan sát?

**Assert**
- [ ] Expected có nguồn độc lập?
- [ ] Assertion kiểm đúng contract?
- [ ] Có kiểm state hoặc side effect cần thiết?
- [ ] Có kiểm side effect bị cấm khi đó là rủi ro?
- [ ] Failure message đủ chẩn đoán?
- [ ] Không assert implementation detail không được cam kết?

**Lifecycle và độ ổn định**
- [ ] Fixture được tạo mới hoặc reset an toàn?
- [ ] Teardown chỉ dọn resource của test?
- [ ] Test chạy riêng và chạy song song có ổn định?
- [ ] Async test dùng condition và deadline?
- [ ] Không dùng sleep tùy tiện hoặc retry che failure?
- [ ] Test có thể đọc hiểu mà không phải lần theo nhiều helper?

## 14. Bài thực hành: viết test cho quy trình xác nhận booking

### Bối cảnh

Một BookingService có các behavior:
- chỉ booking ở trạng thái PENDING mới được confirm;
- khi confirm thành công, booking chuyển sang CONFIRMED;
- service phát đúng một BookingConfirmed event;
- booking đã CANCELLED không được confirm;
- nếu booking không tồn tại, service ném BookingNotFoundException;
- xử lý event có thể bất đồng bộ trong integration test.

### 14.1. Nhiệm vụ

1. Viết test AAA cho confirm thành công.
2. Xác định fixture cần có trong Arrange.
3. Viết assertion cho return value, persisted state và event.
4. Viết test riêng cho booking đã hủy.
5. Viết test riêng cho booking không tồn tại bằng assertThrows.
6. Xác định test nào có thể dùng parameterized test.
7. Nếu event được consumer xử lý bất đồng bộ, chọn condition và deadline cần chờ.
8. Xác định cleanup an toàn cho booking và event.
9. Nêu những assertion nào là implementation detail không nên kiểm.
10. Giải thích vì sao không gộp confirm và cancel vào một test.

### 14.2. Gợi ý thiết kế

**Test confirm thành công**
- Arrange: tạo repository mới, publisher ghi nhận event, lưu booking PENDING.
- Act: gọi service.confirm(id).
- Assert: result CONFIRMED, repository lưu CONFIRMED, đúng một event với booking ID tương ứng.

**Test booking đã hủy**
- Arrange: lưu booking CANCELLED.
- Act + Assert: assertThrows(InvalidBookingStateException.class, ...); xác minh không phát BookingConfirmed event.

**Test không tìm thấy**
- Arrange: repository rỗng.
- Act + Assert: xác minh BookingNotFoundException và error code phù hợp.

**Parameterized**
- Có thể dùng cho nhiều trạng thái đầu vào cùng quy tắc “không được confirm”, nếu tất cả có cùng expected exception và side effect.
- Không gom trường hợp thành công và không tìm thấy nếu setup/assertion khác biệt đáng kể.

**Async event**
- Chờ event có đúng correlation/booking ID đến trong deadline theo contract.
- Không dùng Thread.sleep cố định.
- Kiểm số lượng event logical và duplicate semantics.

**Cleanup**
- Dùng repository/test namespace riêng.
- Xóa đúng booking và event do test tạo.
- Không purge queue hoặc database dùng chung.

### Câu hỏi tự kiểm tra

1. Ba pha của AAA là gì?
2. Vì sao Arrange phải thể hiện tiền điều kiện?
3. Fixture khác test data đơn lẻ như thế nào?
4. Act nên có đặc điểm gì?
5. Assert return value có đủ khi behavior tạo side effect không?
6. Một test có thể có nhiều assertion mà vẫn theo one behavior per test không?
7. Khi nào dùng BeforeEach thay vì tạo fixture trong từng test?
8. BeforeAll và AfterAll có rủi ro gì với mutable shared state?
9. TempDir giúp ích gì?
10. Khi nào dùng assertAll?
11. assertThrows xác minh được những gì?
12. Khi nào parameterized test phù hợp?
13. Vì sao sleep cố định gây flaky test?
14. Async test nên chờ điều kiện nào và giới hạn ra sao?
15. Vì sao teardown phải theo ownership?
16. Khi nào nên tách một test dài thành nhiều test?
17. Vì sao expected không nên được tính bằng cùng implementation?
18. Assertion nào có thể làm test mong manh?

**Định hướng trả lời:** (1) Arrange chuẩn bị, Act thực hiện, Assert xác minh. (2) Để người đọc biết input/state nào tạo nên expected. (3) Fixture là tập dữ liệu/dependency/state hỗ trợ test; test data là phần dữ liệu cụ thể trong đó. (4) Làm nổi bật một hành vi chính. (5) Không nếu contract còn yêu cầu persistence/event/side effect. (6) Có, nếu các assertion cùng chứng minh một behavior hoặc invariant. (7) Dùng BeforeEach cho dependency/baseline chung; dữ liệu đặc thù để gần test. (8) Test có thể ảnh hưởng nhau qua state và thứ tự. (9) Tạo thư mục tạm được quản lý lifecycle. (10) Khi nhiều assertion cùng mô tả một kết quả. (11) Exception type và nội dung/code nếu kiểm thêm. (12) Khi cùng một behavior có nhiều input/output cases. (13) Vì thời gian thực thi biến động và test chờ lâu hơn cần thiết. (14) Chờ state/event/future đúng contract với deadline. (15) Tránh xóa tài nguyên của test khác hoặc môi trường chung. (16) Khi test kiểm nhiều behavior độc lập hoặc tên không mô tả được mục tiêu. (17) Vì test có thể lặp lại cùng defect. (18) Assertion vào private call, thứ tự không cam kết hoặc field không thuộc contract.

## 15. Checklist cuối: một test có thể được review nhanh không?

- [ ] Tên test nói rõ behavior và điều kiện quan trọng?
- [ ] Người đọc nhận ra Arrange, Act và Assert ngay?
- [ ] Setup không che hành động chính?
- [ ] Test data có lý do và có thể tái tạo?
- [ ] Fixture/helper có tên mô tả?
- [ ] Act tập trung vào một command hoặc workflow được đặt tên?
- [ ] Assertion kiểm expected độc lập và side effect cần thiết?
- [ ] Test fail có thông tin actual/expected và resource ID?
- [ ] Test độc lập với thứ tự và test khác?
- [ ] Cleanup không phá dữ liệu ngoài ownership?
- [ ] Parameterized cases vẫn dễ đọc?
- [ ] Async wait có condition và deadline?
- [ ] Không có sleep, retry hoặc catch-all che failure?
- [ ] Test đang kiểm behavior, không khóa implementation?
- [ ] Người khác có thể hiểu test mà không phải đọc toàn bộ production code?

---

**Ghi nhớ:** Arrange–Act–Assert giúp người đọc thấy rõ điều kiện ban đầu, hành vi được thực hiện và bằng chứng kết quả. Arrange chuẩn bị fixture và tiền điều kiện; Act làm nổi bật một behavior chính; Assert kiểm output, state và side effect theo contract. Setup/teardown phải quản lý lifecycle và ownership an toàn; assertion cần đủ mạnh nhưng không khóa implementation detail. Dùng parameterized test cho nhiều input của cùng quy tắc, và dùng condition cùng deadline cho hành vi bất đồng bộ. **Một test tốt không chỉ chạy được: người đọc phải hiểu nó đang bảo vệ behavior nào, vì sao expected đúng và failure sẽ chỉ ra điều gì cần điều tra.**

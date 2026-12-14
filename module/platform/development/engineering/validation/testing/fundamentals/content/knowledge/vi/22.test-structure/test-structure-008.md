# Hàm hỗ trợ và cân bằng tái sử dụng với khả năng đọc

Một nhóm phát triển hệ thống đặt vé có hàng trăm test cho luồng đặt chỗ. Nhiều test cần tạo khách hàng, chuyến đi, ghế còn trống, booking và payment giả lập. Để tránh lặp, nhóm gom toàn bộ setup vào một hàm tên `prepareEverything()`. Hàm này tạo tài khoản, đăng nhập, sinh chuyến, thêm ghế, tạo coupon, cấu hình payment, gửi event và trả về một object lớn. Khi đọc một test chỉ có ba dòng, người review không biết dữ liệu ban đầu có những trạng thái nào, hành động nào đang được kiểm tra và vì sao assertion lại đúng.

Ở một test khác, developer không dùng helper nào cả. Mỗi test lặp lại 25 dòng để tạo cùng một khách hàng và chuyến đi. Khi schema khách hàng thay đổi, hàng chục test phải được sửa. Cả hai cách đều làm tăng chi phí bảo trì: một bên che giấu câu chuyện của test, bên kia lặp lại chi tiết setup.

**Hàm hỗ trợ tốt giúp người đọc nhìn thấy ý định của test và giấu đi chi tiết không quan trọng.** Hàm hỗ trợ kém làm mất tiền điều kiện, che giấu hành động hoặc tạo ra một lớp trừu tượng khó hiểu hơn đoạn code ban đầu. Mục tiêu là tìm mức tái sử dụng vừa đủ để test vẫn kể được câu chuyện: trạng thái ban đầu là gì, hành động nào xảy ra và kết quả nào chứng minh hành vi đúng.

Bài học thuộc chương **Cấu trúc phép kiểm thử** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Nội dung tập trung vào cách tổ chức test theo Arrange–Act–Assert, cách thiết kế helper, fixture, factory và builder, khi nào nên trích xuất logic dùng chung, cách tránh helper quá tổng quát và cách giữ test dễ đọc khi bộ test phát triển.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao cấu trúc test ảnh hưởng đến khả năng đọc, review và bảo trì.
2. Tổ chức một test theo Arrange–Act–Assert hoặc Given–When–Then.
3. Phân biệt setup trực tiếp, fixture, factory, builder, object mother và helper assertion.
4. Quyết định khi nào nên trích xuất đoạn lặp thành hàm hỗ trợ và khi nào nên giữ code tại chỗ.
5. Đặt tên helper theo ý định nghiệp vụ, thiết kế tham số rõ và tránh cờ boolean khó hiểu.
6. Giữ tiền điều kiện, hành động chính và expected result hiển thị trong test.
7. Tổ chức setup/teardown, dữ liệu dùng chung và trạng thái giữa các test an toàn.
8. Dùng parameterized test khi nhiều trường hợp kiểm tra cùng một quy tắc.
9. Nhận diện over-abstraction, helper quá lớn, helper có side effect ẩn và các test khó chẩn đoán.
10. Refactor test theo từng bước mà không thay đổi ý nghĩa kiểm chứng.

## 2. Vì sao cấu trúc test quan trọng?

Test là mã thực thi, nhưng đồng thời cũng là tài liệu mô tả hành vi được mong đợi. Một test tốt giúp người đọc trả lời nhanh:

- Điều kiện ban đầu là gì?
- Hành động nào đang được kiểm tra?
- Hành vi nào được mong đợi?
- Bằng chứng nào cho thấy hành vi đúng?
- Nếu test fail, cần nhìn vào dữ liệu hoặc bước nào trước?

Nếu phải mở nhiều helper, lần theo nhiều lớp setup hoặc đọc tên biến chung chung mới hiểu được test, chi phí review và sửa đổi sẽ tăng.

### 2.1. Test dễ đọc giúp giảm rủi ro bảo trì

Khi requirement thay đổi, người phát triển cần tìm những test đang mô tả hành vi liên quan. Test có tên rõ, setup có chủ đích và assertion cụ thể giúp:

- Tìm đúng phạm vi bị ảnh hưởng.
- Nhận ra test nào đang dùng trạng thái hoặc quy tắc cũ.
- Sửa dữ liệu mà không phá test không liên quan.
- Hiểu failure mà không cần tái dựng toàn bộ lịch sử code.
- Phát hiện test đang kiểm tra chi tiết implementation thay vì hành vi.

### 2.2. Tái sử dụng không phải mục tiêu duy nhất

Giảm số dòng code không đồng nghĩa với tăng chất lượng. Một helper ngắn nhưng tên mơ hồ có thể làm test khó hiểu hơn. Ngược lại, lặp lại một vài dòng dữ liệu đơn giản có thể khiến mỗi test tự giải thích được ý định.

Hãy đánh giá helper theo ba câu hỏi:

1. Nó có diễn đạt một ý định ổn định, có tên gọi rõ không?
2. Nó có loại bỏ chi tiết lặp mà không giấu thông tin quan trọng không?
3. Người đọc có thể hiểu test mà không phải mở quá nhiều định nghĩa khác không?

Nếu câu trả lời chủ yếu là không, chưa nên trích xuất.

## 3. Cấu trúc Arrange–Act–Assert

**Arrange–Act–Assert (AAA)** chia test thành ba phần:

1. **Arrange:** chuẩn bị đối tượng, dữ liệu và trạng thái ban đầu.
2. **Act:** thực hiện hành động đang được kiểm tra.
3. **Assert:** kiểm tra kết quả hoặc side effect theo expected.

Ví dụ:

~~~java
@Test
void confirmsBookingWhenPaymentIsApproved() {
    // Arrange
    BookingRepository repository = new InMemoryBookingRepository();
    PaymentGateway payment = new ApprovedPaymentStub();
    BookingService service = new BookingService(repository, payment);
    Booking booking = aPendingBooking();

    // Act
    BookingResult result = service.confirm(booking.id());

    // Assert
    assertEquals(BookingStatus.CONFIRMED, result.status());
    assertEquals(
        BookingStatus.CONFIRMED,
        repository.findById(booking.id()).orElseThrow().status()
    );
}
~~~

Ba phần tách biệt giúp người đọc hiểu setup không phải hành động chính, và assertion đang kiểm tra kết quả nào. Không bắt buộc phải viết comment Arrange, Act, Assert trong mọi test; nếu khoảng trắng và tên biến đã làm cấu trúc rõ, comment có thể thừa.

### 3.1. Given–When–Then

Given–When–Then là cách diễn đạt gần với ngôn ngữ nghiệp vụ:

- **Given:** trong điều kiện...
- **When:** khi người dùng hoặc hệ thống thực hiện...
- **Then:** kết quả mong đợi là...

Ví dụ:

~~~text
Given một booking đang PENDING và payment được chấp nhận
When dịch vụ xác nhận booking
Then booking chuyển sang CONFIRMED và phát hành mã vé
~~~

AAA và Given–When–Then có thể dùng cùng nhau. Given tương ứng phần Arrange, When tương ứng Act, Then tương ứng Assert. Given–When–Then thường hữu ích khi tên test và dữ liệu mô tả trực tiếp quy tắc nghiệp vụ.

### 3.2. Mỗi test nên có một hành động chính

Một test có thể kiểm tra nhiều kết quả liên quan, nhưng nên có một hành động chính dễ nhận diện. Nếu test vừa tạo booking, vừa thanh toán, vừa hủy, vừa hoàn tiền, vừa gửi lại thông báo, failure sẽ khó chỉ ra hành vi nào sai.

Có thể tách thành các test theo từng quy tắc:

- Xác nhận booking khi payment thành công.
- Không xác nhận booking khi payment bị từ chối.
- Hủy booking theo chính sách.
- Hoàn tiền khi hủy đủ điều kiện.

Các test có thể dùng chung fixture hoặc factory cho dữ liệu nền.

## 4. Test method nên kể một câu chuyện

Tên test và phần thân cần bổ trợ cho nhau. Tên nói rõ hành vi, phần thân thể hiện tiền điều kiện, hành động và bằng chứng.

### 4.1. Đặt tên theo hành vi

Tên mơ hồ:

~~~java
@Test
void testBooking() { ... }

@Test
void test2() { ... }
~~~

Tên thể hiện hành vi:

~~~java
@Test
void rejectsConfirmationWhenPaymentIsDeclined() { ... }

@Test
void doesNotIssueTwoTicketsForTheSameSeat() { ... }
~~~

Một quy ước tên thường dùng là `methodUnderTest_condition_expectedOutcome`, nhưng không cần ép tên theo một khuôn cứng nếu tên câu tự nhiên dễ hiểu hơn.

### 4.2. Dùng tên biến thể hiện trạng thái

Tên biến như `x`, `data`, `obj` hoặc `result2` làm người đọc phải lần ngược định nghĩa. Ưu tiên tên diễn đạt vai trò:

~~~java
Booking pendingBooking = aPendingBooking();
PaymentResult approvedPayment = anApprovedPayment();
BookingResult confirmation = bookingService.confirm(pendingBooking.id());
~~~

Tên dài hơn một chút thường có lợi nếu nó làm rõ trạng thái và ý nghĩa nghiệp vụ.

### 4.3. Tránh comment thay cho cấu trúc rõ ràng

Comment có ích khi giải thích vì sao một điều kiện đặc biệt cần thiết. Nếu mỗi test cần nhiều comment để giải thích một helper mơ hồ, nên xem lại tên helper và cách tổ chức test.

Comment không nên lặp lại điều mà code đã thể hiện rõ:

~~~java
// Create a booking.
Booking booking = aPendingBooking();
~~~

Nếu helper tên rõ, comment này không thêm thông tin.

## 5. Hàm hỗ trợ trong test là gì?

**Test helper** là hàm hoặc phương thức hỗ trợ việc chuẩn bị dữ liệu, tạo trạng thái, thực hiện một thao tác lặp lại hoặc kiểm tra một khái niệm có ý nghĩa trong test.

Helper có thể:

- Tạo khách hàng ở trạng thái ACTIVE.
- Tạo booking PENDING với chuyến và ghế hợp lệ.
- Tạo payment response đã được phê duyệt.
- Đăng nhập bằng một vai trò thử nghiệm.
- Chờ một điều kiện bất đồng bộ.
- Xác minh một booking đã được xác nhận theo các thuộc tính domain.

Helper nên phục vụ ý định kiểm thử. Không nên biến test helper thành một lớp điều phối toàn bộ hệ thống với nhiều hành động không nhìn thấy từ test.

### 5.1. Helper che giấu chi tiết không quan trọng

Ví dụ, nếu hầu hết test không quan tâm cách tạo một khách hàng hợp lệ, helper có thể gom phần đó:

~~~java
Customer customer = anActiveCustomer();
~~~

Người đọc có thể tập trung vào trạng thái ACTIVE. Nếu test đang kiểm tra cách chuẩn hóa email hoặc xác thực số điện thoại, các trường đó cần được viết rõ tại test thay vì ẩn trong helper.

### 5.2. Helper phải giữ lại thông tin quan trọng

Một helper như `prepareBookingScenario()` có thể tạo nhiều trạng thái và side effect. Người đọc không biết booking đang PENDING hay CONFIRMED, ghế còn trống hay đã giữ, payment đã được gọi hay chưa.

Có thể thay bằng các hàm nhỏ và có tên theo trạng thái:

~~~java
Customer customer = anActiveCustomer();
Trip trip = aTripWithAvailableSeat("A12");
Booking booking = aPendingBooking(customer, trip, "A12");
~~~

Mỗi lời gọi nói rõ một phần của tiền điều kiện. Nếu test cần một trạng thái phức tạp, có thể dùng builder để thể hiện các thuộc tính quan trọng tại chỗ.

## 6. Khi nào nên trích xuất helper?

Trích xuất helper khi đoạn code lặp thể hiện một ý định ổn định và việc đặt tên làm test rõ hơn.

### 6.1. Dấu hiệu nên trích xuất

- Cùng một tiền điều kiện xuất hiện ở nhiều test.
- Một quy tắc tạo dữ liệu cần được giữ nhất quán.
- Một thao tác có nhiều bước kỹ thuật nhưng chỉ một ý nghĩa nghiệp vụ.
- Một assertion domain lặp lại và có cách diễn đạt thống nhất.
- Thay đổi schema sẽ buộc sửa cùng một setup ở nhiều nơi.
- Một đoạn code dài làm che hành động chính.

### 6.2. Dấu hiệu nên giữ code tại chỗ

- Đoạn code chỉ có một hoặc hai dòng và rất dễ hiểu.
- Nó chỉ xuất hiện trong một test.
- Giá trị cụ thể là trọng tâm của test.
- Helper cần nhiều tham số để phục vụ các trường hợp khác nhau.
- Tên helper phải giải thích dài hơn đoạn code.
- Người đọc phải mở nhiều helper mới hiểu một test đơn giản.

### 6.3. Không cần chờ duplication nhiều lần

Không có con số tuyệt đối về số lần lặp trước khi trích xuất. Hai đoạn setup phức tạp giống nhau có thể đáng tạo helper ngay. Ngược lại, ba dòng gán biến đơn giản xuất hiện ở nhiều test vẫn có thể dễ đọc hơn nếu giữ tại chỗ.

Quyết định dựa trên ý nghĩa chung và chi phí hiểu code, không chỉ dựa vào số dòng hoặc số lần xuất hiện.

## 7. Thiết kế helper có tên thể hiện ý định

Tên helper là giao diện mà người đọc test nhìn thấy. Tên tốt trả lời helper tạo gì hoặc kiểm tra điều gì.

### 7.1. Tên theo domain và trạng thái

Tên yếu:

~~~java
createData();
setup();
doBooking();
check();
~~~

Tên rõ:

~~~java
anActiveCustomer();
aTripWithAvailableSeat("A12");
aPendingBooking(customer, trip, "A12");
assertBookingIsConfirmed(booking);
~~~

Tên không nhất thiết phải dài. Nó cần phân biệt được trạng thái và ý định quan trọng.

### 7.2. Phân biệt helper tạo dữ liệu và helper thực hiện hành động

Tên helper tạo dữ liệu nên thể hiện việc tạo:

- `aPendingBooking()`
- `aLockedCustomer()`
- `aTripWithAvailableSeat()`

Tên helper thực hiện hành động nên dùng động từ:

- `confirmBooking()`
- `signInAs()`
- `publishBookingEvent()`

Tên helper kiểm tra nên thể hiện điều được xác minh:

- `assertBookingIsConfirmed()`
- `assertNoTicketWasIssued()`

Không đặt tên một hàm tạo dữ liệu là `bookTrip()` nếu nó thực sự tạo sẵn một booking đã tồn tại; người đọc có thể hiểu nhầm đây là hành động đang được kiểm thử.

### 7.3. Tránh tên chung chung

Các tên `common()`, `helper()`, `data()` hoặc `prepare()` không diễn đạt ý định. Nếu helper chỉ có thể được hiểu khi mở thân hàm, tên chưa làm tốt vai trò giao diện.

## 8. Thiết kế tham số và giá trị mặc định

Helper có quá nhiều tham số hoặc cờ boolean thường khó đọc và khó dùng đúng.

### 8.1. Tránh danh sách tham số dài

Khó đọc:

~~~java
Booking booking = createBooking(
    customer, trip, "A12", true, false, true, 750000, "VND"
);
~~~

Người đọc khó biết ba giá trị boolean có nghĩa gì. Có thể dùng builder với tên thuộc tính:

~~~java
Booking booking = aBooking()
    .forCustomer(customer)
    .forTrip(trip)
    .withSeat("A12")
    .withStatus(BookingStatus.PENDING)
    .withTotal(750_000, Currency.getInstance("VND"))
    .build();
~~~

Builder thể hiện rõ những thuộc tính được thay đổi. Chỉ dùng builder khi số trường hoặc tổ hợp trạng thái đủ phức tạp để mang lại lợi ích.

### 8.2. Tránh boolean flag làm thay đổi ý nghĩa helper

Không rõ:

~~~java
createCustomer(true, false);
~~~

Rõ hơn:

~~~java
anActiveCustomer();
aLockedCustomer();
~~~

Nếu hai biến thể có ý nghĩa nghiệp vụ khác nhau, tên riêng giúp người đọc nhận ra ngay. Một boolean có tên như `sendEmail = false` đôi khi chấp nhận được trong cấu hình, nhưng nếu helper có nhiều cờ, hãy cân nhắc object cấu hình hoặc các hàm chuyên biệt.

### 8.3. Giá trị mặc định phải an toàn và dễ đoán

Factory có thể cung cấp giá trị mặc định hợp lệ:

~~~java
Customer customer = aCustomer()
    .withStatus(CustomerStatus.ACTIVE)
    .build();
~~~

Nhưng mặc định không được âm thầm quyết định một điều quan trọng mà test cần kiểm tra. Nếu test phụ thuộc vào role ADMIN, trạng thái PAID hoặc quyền hoàn tiền, hãy thể hiện rõ trong test.

### 8.4. Không dùng null làm tín hiệu mơ hồ

Một helper nhận nhiều tham số tùy chọn có thể dùng null để nói “giữ mặc định”, “không tạo” hoặc “không áp dụng”. Cách này làm ý nghĩa khó đoán.

Ưu tiên:

- Overload có tên rõ.
- Builder có phương thức cụ thể.
- Object cấu hình với default được ghi rõ.
- Optional chỉ khi semantics thực sự là có/không có giá trị.

## 9. Fixture, factory, builder và object mother

Các kỹ thuật này hỗ trợ chuẩn bị dữ liệu nhưng có phạm vi khác nhau.

### 9.1. Fixture

**Fixture** là dữ liệu hoặc trạng thái chuẩn bị để test sử dụng. Fixture có thể được tạo trong code, tải từ file hoặc dựng qua setup.

Ví dụ:

~~~java
class BookingServiceTest {
    private InMemoryBookingRepository repository;
    private BookingService service;

    @BeforeEach
    void setUp() {
        repository = new InMemoryBookingRepository();
        service = new BookingService(repository, new ApprovedPaymentStub());
    }
}
~~~

Fixture có thể dùng chung trong một test class nếu trạng thái được khởi tạo mới cho mỗi test. Cần hiểu lifecycle của framework để tránh chia sẻ dữ liệu mutable ngoài ý muốn.

### 9.2. Factory

**Factory** tạo object hợp lệ với một bộ giá trị mặc định. Test có thể ghi đè các thuộc tính cần thiết:

~~~java
final class CustomerFactory {
    static Customer anActiveCustomer() {
        return new Customer(
            uniqueCustomerId(),
            "buyer@example.test",
            CustomerStatus.ACTIVE
        );
    }

    static Customer aLockedCustomer() {
        return new Customer(
            uniqueCustomerId(),
            "locked@example.test",
            CustomerStatus.LOCKED
        );
    }
}
~~~

Factory nên tạo dữ liệu có quan hệ hợp lệ và có thể tái tạo khi cần. Nếu dùng ID ngẫu nhiên, test phải không phụ thuộc vào giá trị cụ thể hoặc cần lưu giá trị đó khi điều tra.

### 9.3. Builder

**Builder** hỗ trợ tạo object có nhiều trường hoặc tổ hợp tùy chọn:

~~~java
Booking booking = BookingBuilder.aBooking()
    .forCustomer(customer)
    .forTrip(trip)
    .withSeat("A12")
    .withStatus(BookingStatus.PENDING)
    .build();
~~~

Builder có ích khi test cần thể hiện một vài trường quan trọng và để các trường còn lại ở default hợp lệ. Nếu chỉ có hai trường, constructor hoặc factory đơn giản có thể đủ.

### 9.4. Object mother

**Object mother** cung cấp một số đối tượng được tạo sẵn theo kịch bản có tên:

- `aPendingBooking()`
- `aPaidBooking()`
- `aBookingReadyForRefund()`

Đây là cách thuận tiện cho các trạng thái domain phổ biến. Tuy nhiên, một object mother có thể phình to thành tập hợp hàng chục scenario khó duy trì. Khi cần kết hợp nhiều biến thể, builder hoặc factory có tham số rõ thường linh hoạt hơn.

### 9.5. Chọn công cụ theo độ phức tạp

| Nhu cầu | Cách thường phù hợp |
|---|---|
| Dữ liệu đơn giản, một vài trường | Khởi tạo trực tiếp |
| Một trạng thái phổ biến, tên có ý nghĩa | Factory hoặc object mother |
| Nhiều trường tùy chỉnh | Builder |
| Trạng thái nền cho test class | Fixture/setup |
| Cùng hành vi với nhiều input | Parameterized test |
| Assertion domain lặp lại | Assertion helper |

Không cần sử dụng tất cả các mẫu trong cùng một test suite. Chọn cách ít phức tạp nhất đáp ứng nhu cầu.

## 10. Helper cho assertion và quan sát

Assertion helper có thể gom một nhóm kiểm tra cùng diễn đạt một khái niệm domain. Ví dụ:

~~~java
static void assertBookingIsConfirmed(Booking booking) {
    assertAll("confirmed booking",
        () -> assertEquals(BookingStatus.CONFIRMED, booking.status()),
        () -> assertNotNull(booking.ticketId()),
        () -> assertNotNull(booking.confirmedAt())
    );
}
~~~

Helper này hữu ích khi nhiều test cần cùng xác minh một định nghĩa “booking đã xác nhận”. Nếu mỗi test chỉ cần kiểm tra một trường riêng, gọi helper có thể kiểm tra thừa hoặc che khuất mục tiêu.

### 10.1. Assertion helper phải có thông báo hữu ích

Khi helper fail, thông tin lỗi cần chỉ ra object nào và điều kiện nào sai. Có thể thêm ID không nhạy cảm hoặc mô tả:

~~~java
static void assertBookingIsConfirmed(Booking booking) {
    assertAll("booking " + booking.id(),
        () -> assertEquals(
            BookingStatus.CONFIRMED,
            booking.status(),
            "booking status"
        ),
        () -> assertNotNull(booking.ticketId(), "ticket id")
    );
}
~~~

Không đưa access token, thông tin cá nhân hoặc dữ liệu bí mật vào message.

### 10.2. Không giấu hành động trong helper assertion

Tránh một hàm tên `assertBookingIsConfirmed()` tự gọi service để xác nhận booking rồi mới kiểm tra trạng thái. Tên assert khiến người đọc nghĩ nó chỉ quan sát. Hành động và assertion nên tách:

~~~java
BookingResult result = service.confirm(booking.id());
assertBookingIsConfirmed(repository.findById(booking.id()).orElseThrow());
~~~

Nếu helper vừa thực hiện hành động vừa xác minh, tên cần thể hiện rõ cả hai, nhưng thường tách ra sẽ dễ hiểu hơn.

## 11. Tái sử dụng và khả năng đọc: tìm điểm cân bằng

Không có quy tắc rằng mọi đoạn code lặp đều phải thành helper. Tái sử dụng tốt cần giảm chi phí thay đổi mà không tăng chi phí hiểu.

### 11.1. Lặp lại có thể tốt hơn trừu tượng hóa

Hai test:

~~~java
Customer customer = new Customer("C-01", "a@example.test", ACTIVE);
~~~

Nếu dòng này ngắn, rõ và dữ liệu cụ thể có ý nghĩa với test, lặp lại có thể hợp lý. Một helper tổng quát có 8 tham số có thể làm test khó hiểu hơn.

### 11.2. Trích xuất khi có một khái niệm chung

Nếu nhiều test cùng cần một khách hàng ACTIVE với các bất biến giống nhau, factory có tên rõ giúp tập trung quy tắc:

~~~java
Customer customer = anActiveCustomer();
~~~

Khi schema thay đổi, factory có thể được cập nhật một lần. Test vẫn cho biết trạng thái quan trọng.

### 11.3. Không trích xuất chỉ vì code giống nhau

Hai đoạn code giống nhau về cú pháp có thể mang ý nghĩa khác nhau. Ví dụ tạo account cho test phân quyền và tạo account cho test onboarding có thể có tiền điều kiện khác nhau. Nếu gom vào một helper chung, ý nghĩa nghiệp vụ có thể bị mất.

Hãy trích xuất theo **ý định chung**, không chỉ theo số dòng giống nhau.

### 11.4. Giữ chi tiết trọng tâm ở test

Nếu test kiểm tra rằng booking ở trạng thái PENDING bị từ chối thanh toán, hãy để trạng thái PENDING hiển thị:

~~~java
Booking booking = aBooking().withStatus(PENDING).build();
PaymentResult result = service.pay(booking.id());
assertEquals(PAYMENT_REJECTED, result.status());
~~~

Đừng ẩn trạng thái quan trọng bên trong một helper tên chung như `prepareInvalidData()`.

## 12. Parameterized test thay cho helper lặp

Khi nhiều test chỉ khác input và expected nhưng cùng một quy tắc, parameterized test có thể diễn đạt ý định rõ hơn.

~~~java
@ParameterizedTest
@CsvSource({
    "1, 1000, 1000",
    "2, 1000, 2000",
    "3, 1000, 3000"
})
void calculatesLineTotal(int quantity, int unitPrice, int expected) {
    assertEquals(expected, calculator.lineTotal(quantity, unitPrice));
}
~~~

Mỗi dòng là một trường hợp của cùng quy tắc. Cách này giảm việc tạo nhiều test method gần giống nhau.

### 12.1. Khi parameterized test phù hợp

- Cùng một hành vi được kiểm tra với nhiều input.
- Expected có thể biểu diễn theo bảng dữ liệu.
- Tên test chung vẫn mô tả đúng mục tiêu.
- Mỗi trường hợp độc lập và có thể chẩn đoán qua tham số.

### 12.2. Khi nên dùng test riêng

- Mỗi trường hợp có tiền điều kiện hoặc hành động khác nhau.
- Mỗi trường hợp kiểm tra một quy tắc nghiệp vụ riêng.
- Setup và expected quá khác nhau.
- Tên riêng giúp người đọc hiểu rủi ro rõ hơn.

Không biến một test phức tạp thành bảng dữ liệu khổng lồ chỉ để tránh lặp. Parameterized test cần giúp người đọc nhận ra cùng một quy tắc đang được kiểm tra.

## 13. Setup và teardown có kiểm soát

Setup/teardown là cơ chế lifecycle của test framework để chuẩn bị và giải phóng tài nguyên.

### 13.1. Dùng setup cho trạng thái thật sự chung

Ví dụ:

~~~java
@BeforeEach
void setUp() {
    repository = new InMemoryBookingRepository();
    paymentGateway = new ApprovedPaymentStub();
    service = new BookingService(repository, paymentGateway);
}
~~~

Đây là setup hợp lý nếu mọi test trong class đều cần các dependency này. Nếu một test cần payment bị từ chối, hãy cấu hình rõ trong test đó thay vì làm setup chung trở nên khó đoán.

### 13.2. Không giấu tiền điều kiện riêng trong @BeforeEach

Nếu chỉ một test cần customer LOCKED hoặc booking EXPIRED, đặt trạng thái đó trong test tương ứng. Setup chung chỉ nên tạo nền tảng cần thiết cho tất cả test.

### 13.3. Teardown và tài nguyên

Với database container, server, file hoặc message broker:

- Tạo tài nguyên trong lifecycle phù hợp.
- Đóng kết nối và dừng process sau test/suite.
- Xóa dữ liệu thuộc run hiện tại.
- Không xóa tài nguyên dùng chung mà test khác đang sử dụng.
- Bảo đảm cleanup vẫn chạy khi assertion fail hoặc exception xảy ra.

### 13.4. Tránh phụ thuộc thứ tự

Mỗi test nên tạo trạng thái cần thiết và có thể chạy độc lập. Test B không được giả định test A đã tạo dữ liệu hoặc thay đổi một biến static. Chạy test theo thứ tự khác hoặc song song không nên làm thay đổi kết quả nếu contract không yêu cầu thứ tự.

## 14. Trạng thái dùng chung, dữ liệu ngẫu nhiên và thời gian

Helper dễ tạo ra trạng thái ẩn nếu nó dùng global variable, singleton mutable, clock thật hoặc random generator dùng chung.

### 14.1. Tránh mutable static state

Không nên lưu danh sách booking test vào một biến static rồi để nhiều test cùng thêm/xóa mà không reset. Điều này dễ gây phụ thuộc thứ tự và lỗi chạy song song.

Ưu tiên object mới theo test hoặc namespace riêng theo run ID.

### 14.2. Kiểm soát thời gian

Nếu helper tạo booking với thời hạn mặc định dựa vào thời gian hiện tại, test có thể thay đổi kết quả khi chạy ở thời điểm khác. Truyền clock hoặc thời điểm cố định khi thời gian là một phần của test basis.

~~~java
Instant now = Instant.parse("2026-12-14T10:00:00Z");
Booking booking = aBooking().createdAt(now).build();
~~~

### 14.3. Kiểm soát dữ liệu ngẫu nhiên

Nếu factory sinh ID hoặc dữ liệu ngẫu nhiên:

- Đảm bảo test không phụ thuộc giá trị cụ thể trừ khi mục tiêu yêu cầu.
- Lưu seed/input khi random có thể làm lộ defect.
- Không chia sẻ random generator mutable giữa test chạy song song.
- Dùng giá trị cố định khi cần expected dễ đọc.

### 14.4. Helper không được âm thầm gọi dịch vụ ngoài

Một factory có tên `aCustomer()` không nên tự gọi production API, gửi email hoặc tạo thanh toán thật. Nếu helper tạo dữ liệu qua HTTP hoặc database, tên và tài liệu cần làm rõ side effect, môi trường và cách cleanup.

## 15. Tổ chức helper trong dự án

Vị trí helper nên phản ánh phạm vi tái sử dụng.

### 15.1. Helper cục bộ trong test class

Nếu chỉ một test class sử dụng, đặt helper private trong class giúp người đọc tìm được định nghĩa nhanh và tránh tạo abstraction toàn dự án.

### 15.2. Helper dùng chung trong test package

Nếu nhiều test class cùng dùng một factory hoặc assertion domain, đặt trong test support package có tên rõ:

~~~text
src/
  main/
    java/
      ...
  test/
    java/
      booking/
        BookingServiceTest.java
        BookingCancellationTest.java
      support/
        CustomerFactory.java
        BookingBuilder.java
        InMemoryBookingRepository.java
~~~

Đây là cấu trúc minh họa. Tổ chức thực tế nên theo module và ranh giới test của dự án.

### 15.3. Giữ test helper khỏi production source

Helper chỉ phục vụ test thường thuộc test source set. Không đưa test factory, fake repository hoặc test-only assertion vào production artifact nếu ứng dụng không có nhu cầu runtime thực sự.

### 15.4. Tránh một thư mục helpers khổng lồ

Một package chứa hàng trăm class tên chung chung khiến việc tìm kiếm khó khăn. Có thể chia theo domain hoặc vai trò:

- `booking.testdata`
- `payment.testdoubles`
- `assertions`
- `fixtures`

Không cần tạo nhiều package nếu dự án nhỏ. Tổ chức theo cách giúp developer tìm helper từ nơi sử dụng.

## 16. Ví dụ refactor: từ helper che giấu đến test dễ đọc

Giả sử test ban đầu:

~~~java
@Test
void test1() {
    Scenario scenario = prepareEverything(true, false, true);
    scenario.execute();
    assertTrue(scenario.isOkay());
}
~~~

Vấn đề:

- Tên test không nêu hành vi.
- `prepareEverything` không cho biết trạng thái.
- Các boolean không có ý nghĩa tại nơi gọi.
- `execute` không thể hiện hành động nghiệp vụ.
- `isOkay` không cho biết expected nào được kiểm tra.

### 16.1. Refactor thành helper có ý định rõ

~~~java
@Test
void rejectsPaymentForAnExpiredBooking() {
    Customer customer = anActiveCustomer();
    Trip trip = aTripWithAvailableSeat("A12");
    Booking expiredBooking = aBooking()
        .forCustomer(customer)
        .forTrip(trip)
        .withSeat("A12")
        .withStatus(BookingStatus.EXPIRED)
        .build();
    PaymentGateway payment = new ApprovedPaymentStub();
    BookingService service = new BookingService(
        new InMemoryBookingRepository(expiredBooking),
        payment
    );

    BookingResult result = service.pay(expiredBooking.id());

    assertEquals(BookingResultStatus.REJECTED, result.status());
    assertEquals(BookingStatus.EXPIRED, expiredBooking.status());
}
~~~

Giờ đây, người đọc thấy booking EXPIRED là tiền điều kiện, hành động là pay, expected là REJECTED và trạng thái vẫn EXPIRED. Các factory che giấu chi tiết tạo customer/trip hợp lệ, còn trạng thái quan trọng vẫn hiển thị tại test.

### 16.2. Khi nào nên tách thêm?

Nếu nhiều test dùng cùng cách tạo booking EXPIRED, có thể thêm:

~~~java
Booking anExpiredBooking(Customer customer, Trip trip, String seat) {
    return aBooking()
        .forCustomer(customer)
        .forTrip(trip)
        .withSeat(seat)
        .withStatus(BookingStatus.EXPIRED)
        .build();
}
~~~

Nhưng nếu chỉ một test dùng và các trường quan trọng cần được nhìn thấy, giữ builder tại chỗ có thể tốt hơn. Không trích xuất chỉ để làm test ngắn hơn vài dòng.

## 17. Những dấu hiệu cấu trúc test đang có vấn đề

| Dấu hiệu | Vì sao gây khó khăn | Hướng xử lý |
|---|---|---|
| Tên test như test1/test2 | Không nói rõ hành vi | Đặt tên theo điều kiện và expected |
| Helper tên prepareEverything | Che giấu tiền điều kiện và side effect | Chia theo trạng thái/ý định |
| Nhiều boolean trong lời gọi | Không biết mỗi cờ có nghĩa gì | Tên hàm riêng hoặc builder |
| Helper có quá nhiều tham số | Khó dùng và dễ truyền nhầm | Object cấu hình hoặc API nhỏ |
| Test cần mở nhiều lớp helper | Luồng chính bị phân tán | Giữ chi tiết trọng tâm ở test |
| Một helper vừa setup, act và assert | Khó biết test đang kiểm tra điều gì | Tách ba phần |
| @BeforeEach tạo trạng thái đặc biệt cho một test | Tiền điều kiện bị ẩn | Chuyển setup riêng vào test |
| Global mutable fixture | Test phụ thuộc thứ tự | Tạo trạng thái mới theo test |
| Factory có side effect ngoài | Tên không phản ánh hành động | Làm rõ tên và tách bước tạo dữ liệu |
| Object mother có quá nhiều scenario | Khó tìm và khó kết hợp | Builder/factory theo domain |
| Parameterized test có nhiều logic rẽ nhánh | Bảng dữ liệu không còn diễn đạt một quy tắc | Tách test theo hành vi |
| Assertion helper kiểm tra quá nhiều điều | Test fail khó định vị | Chia assertion theo khái niệm nhỏ |
| Dữ liệu mặc định quyết định điều đang kiểm tra | Test che giấu tiền điều kiện | Thể hiện thuộc tính quan trọng tại test |

## 18. Quy trình refactor test an toàn

Khi một test khó đọc, hãy refactor từng bước để giữ nguyên ý nghĩa kiểm chứng.

1. **Xác định hành vi:** viết lại bằng một câu, nêu điều kiện và expected.
2. **Nhận diện AAA:** đánh dấu phần setup, hành động và assertion hiện tại.
3. **Đặt tên rõ:** đổi tên test, biến và helper theo domain.
4. **Làm lộ tiền điều kiện:** đưa trạng thái quan trọng ra nơi gọi.
5. **Tách helper theo ý định:** chỉ trích xuất đoạn lặp có ý nghĩa chung.
6. **Đơn giản hóa tham số:** loại bỏ cờ boolean và giá trị mặc định khó đoán.
7. **Kiểm tra lifecycle:** xác minh setup/teardown không tạo trạng thái dùng chung.
8. **Giữ expected độc lập:** không thay assertion bằng kiểm tra mơ hồ để test dễ pass.
9. **Chạy lại test liên quan:** xác nhận refactor không đổi hành vi.
10. **Review từ góc nhìn người mới:** thử đọc test mà không mở helper trước; nếu chưa hiểu, xem lại tên và mức trừu tượng.

### 18.1. Refactor không đồng nghĩa với viết lại toàn bộ

Thường chỉ cần đổi tên, tách một helper hoặc đưa một tiền điều kiện ra test là đủ. Thay đổi cấu trúc lớn làm tăng rủi ro và có thể che giấu việc test đã đổi ý nghĩa.

### 18.2. Kiểm tra bằng chứng sau refactor

So sánh:

- Test vẫn được discover và chạy.
- Cùng dữ liệu và expected được dùng.
- Assertion vẫn kiểm tra hành vi cũ.
- Không phát sinh phụ thuộc thứ tự.
- Failure message vẫn có thể chẩn đoán.

Nếu thay đổi chỉ là tổ chức code, không cần tạo thêm test mới chỉ để kiểm tra helper vừa viết; hãy chạy các test hành vi vốn đang bảo vệ quy tắc.

## 19. Bài tập thực hành

### Bài 1 – Nhận diện cấu trúc AAA

Một test tạo customer, tạo booking, gọi confirm và kiểm tra trạng thái. Hãy phân loại từng thao tác vào Arrange, Act hoặc Assert.

**Đáp án gợi ý:** Tạo customer và booking thuộc Arrange; gọi confirm thuộc Act; kiểm tra trạng thái và ticket ID thuộc Assert.

### Bài 2 – Đặt tên helper

Đổi tên `setup()` đang tạo một khách hàng ACTIVE có email hợp lệ.

**Gợi ý:** `anActiveCustomer()` hoặc `anActiveCustomerWithVerifiedEmail()` nếu trạng thái email đã xác minh là điều quan trọng.

### Bài 3 – Có nên trích xuất?

Ba test lặp hai dòng tạo một số tiền và phí giao. Cả hai dòng đều rõ và không có logic phức tạp. Có cần helper không?

**Đáp án:** Không nhất thiết. Nếu giá trị là trọng tâm của từng test, giữ tại chỗ có thể giúp người đọc hiểu nhanh hơn.

### Bài 4 – Sửa helper có boolean

Lời gọi `createCustomer(true, false, true)` không cho biết các cờ có nghĩa gì. Đề xuất cách sửa.

**Gợi ý:** Dùng các factory có tên như `anActiveCustomer()`, `aLockedCustomer()` hoặc builder có phương thức `withStatus` và `withVerifiedEmail`.

### Bài 5 – Phát hiện setup ẩn

Một @BeforeEach tạo booking EXPIRED, nhưng chỉ một test cần trạng thái này. Điều gì nên thay đổi?

**Đáp án:** Đưa việc tạo booking EXPIRED vào Arrange của test đó. Setup chung chỉ tạo dependency hoặc trạng thái cần cho mọi test.

### Bài 6 – Chọn factory hay builder

Một Customer chỉ có ba trường bắt buộc, nhưng Booking có nhiều quan hệ và trạng thái tùy chọn. Nên chọn gì?

**Gợi ý:** Factory đơn giản cho Customer; builder cho Booking nếu nó giúp thể hiện quan hệ và trạng thái cần thiết.

### Bài 7 – Parameterized test

Bạn cần kiểm tra cùng quy tắc tính line total với nhiều quantity và unit price. Nên tạo nhiều method hay một parameterized test?

**Đáp án:** Nếu tất cả trường hợp cùng kiểm tra một quy tắc và khác nhau chủ yếu ở input/expected, parameterized test phù hợp. Nếu hành vi hoặc tiền điều kiện khác nhau, tách test riêng.

### Bài 8 – Refactor helper quá lớn

`prepareEverything()` tạo customer, trip, booking, payment, gửi email và trả một scenario object. Hãy nêu cách làm cho test rõ hơn.

**Gợi ý:** Chia factory cho customer/trip/booking, tạo payment double riêng, gọi hành động nghiệp vụ trong Act và đặt assertion trực tiếp trong test. Không để helper setup thực hiện hành động đang được kiểm thử.

### Bài 9 – Tìm tiền điều kiện bị che giấu

Một test tên `rejectsPayment()` gọi `aReadyToPayBooking()`. Bạn cần biết booking có trạng thái nào và payment method ra sao. Nên xử lý thế nào?

**Gợi ý:** Đổi tên helper hoặc đưa trạng thái trọng tâm ra builder tại test. Tên và dữ liệu cần làm rõ booking đang ở trạng thái được phép thanh toán và payment method phù hợp.

## 20. Checklist review cấu trúc phép kiểm thử

- [ ] Tên test mô tả điều kiện và hành vi mong đợi.
- [ ] Người đọc nhận ra Arrange, Act và Assert.
- [ ] Test có một hành động chính dễ nhận diện.
- [ ] Tiền điều kiện quan trọng hiển thị tại nơi gọi.
- [ ] Helper có tên theo ý định nghiệp vụ.
- [ ] Helper chỉ gom logic có ý nghĩa chung, không chỉ gom dòng code giống nhau.
- [ ] Tham số ít, có tên rõ và không dùng boolean flag mơ hồ.
- [ ] Giá trị mặc định hợp lệ, an toàn và không che giấu điều kiện đang kiểm tra.
- [ ] Fixture/factory/builder/object mother được chọn theo độ phức tạp.
- [ ] Assertion helper có phạm vi rõ và thông báo có ích.
- [ ] Helper không âm thầm thực hiện hành động hoặc side effect ngoài tên gọi.
- [ ] Setup chung chỉ chứa trạng thái cần cho mọi test.
- [ ] Test không phụ thuộc thứ tự hoặc mutable global state.
- [ ] Dữ liệu ngẫu nhiên và thời gian được kiểm soát khi ảnh hưởng kết quả.
- [ ] Parameterized test chỉ dùng cho các trường hợp cùng một quy tắc.
- [ ] Test helper nằm trong test source set và được tổ chức theo phạm vi sử dụng.
- [ ] Refactor giữ nguyên expected, hành vi và bằng chứng kiểm thử.
- [ ] Test vẫn được discover, chạy độc lập và có thể chẩn đoán khi fail.

## 21. Ghi nhớ

**Một test dễ bảo trì phải cho người đọc thấy trạng thái ban đầu, hành động chính và kết quả mong đợi.** Arrange–Act–Assert hoặc Given–When–Then giúp giữ câu chuyện đó rõ ràng. Helper, fixture, factory và builder chỉ nên che đi chi tiết không quan trọng, đồng thời giữ lại những điều kiện quyết định ý nghĩa của test.

Hãy trích xuất theo ý định chung thay vì chỉ theo số dòng lặp. Đặt tên helper theo domain, tránh danh sách tham số dài và cờ boolean mơ hồ, giữ setup riêng tại test khi nó là trọng tâm, và dùng parameterized test khi nhiều input kiểm tra cùng một quy tắc. Một vài dòng lặp rõ ràng thường tốt hơn một abstraction khó hiểu.

Khi refactor, ưu tiên thay đổi nhỏ, giữ expected độc lập và chạy lại các test hành vi liên quan. Tái sử dụng có giá trị khi nó giảm chi phí thay đổi mà vẫn giúp người đọc hiểu test nhanh hơn. Cấu trúc tốt không làm test ngắn bằng mọi giá; nó làm cho ý định và bằng chứng kiểm thử trở nên rõ ràng.

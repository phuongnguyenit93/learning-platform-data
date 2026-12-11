# Cải tổ từng bước và giữ nguyên giá trị kiểm tra

Mã kiểm thử cũng cần được bảo trì như mã sản phẩm. Theo thời gian, test có thể lặp lại nhiều đoạn chuẩn bị dữ liệu, dùng tên khó hiểu, phụ thuộc vào thứ tự chạy hoặc chứa helper che khuất điều kiện và kết quả cần xác minh. Những vấn đề này làm test khó đọc, khó sửa và dễ trở nên không đáng tin cậy. Tuy nhiên, refactor test có một yêu cầu đặc biệt: cấu trúc có thể thay đổi, nhưng giá trị kiểm tra phải được giữ nguyên.

Giá trị kiểm tra (verification value) là khả năng test phát hiện hành vi sai mà nó được thiết kế để bảo vệ. Một test sau refactor vẫn chạy xanh chưa đủ chứng minh giá trị này được giữ lại. Assertion có thể đã bị xóa, dữ liệu có thể không còn kích hoạt điều kiện lỗi, mock có thể bỏ qua dependency quan trọng hoặc test có thể không còn được CI chọn chạy.

Trong dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, cải tổ test code từng bước giúp test suite dễ đọc, ổn định và truy vết mà vẫn bảo vệ các contract, invariant và luồng nghiệp vụ hiện có. Bài học này trình bày cách xác định điều cần giữ, lập baseline, thực hiện thay đổi nhỏ, kiểm tra tính tương đương và tránh những kiểu refactor làm yếu bằng chứng kiểm thử.

## 1. Mục tiêu của refactor test code

Refactor test code là thay đổi cấu trúc nội bộ của mã kiểm thử để cải thiện khả năng đọc, bảo trì, tái sử dụng và chẩn đoán, trong khi ý nghĩa kiểm tra vẫn được giữ nguyên.

Các mục tiêu thường gặp:

- Làm rõ test đang kiểm tra hành vi nào.
- Loại bỏ setup trùng lặp nhưng vẫn giữ dữ liệu và điều kiện quan trọng.
- Đặt tên test, fixture và helper theo ý nghĩa nghiệp vụ.
- Giảm phụ thuộc giữa các test.
- Tách phần chuẩn bị, hành động và assertion.
- Làm failure dễ chẩn đoán hơn.
- Giảm độ phức tạp của test mà không che giấu logic cần kiểm tra.
- Giữ test được discovery, selection và thực thi trong CI.

Refactor không phải dịp để thay đổi expected behavior, xóa assertion khó chịu hoặc làm test pass bằng cách nới điều kiện. Nếu yêu cầu sản phẩm thay đổi, đó là một thay đổi hành vi cần được review riêng và có bằng chứng chấp nhận.

## 2. Giá trị kiểm tra cần được bảo toàn

Trước khi sửa test, xác định những yếu tố làm test có giá trị:

1. **Mục tiêu:** test bảo vệ requirement, contract hoặc invariant nào?
2. **Điều kiện:** trạng thái và dữ liệu nào làm hành vi được kiểm tra xuất hiện?
3. **Hành động:** test gọi API, command hoặc tương tác nào?
4. **Expected result:** kết quả nào phải đúng?
5. **Assertion:** test kiểm tra những phần nào của kết quả và side effect?
6. **Phạm vi:** test chạy ở layer nào và phụ thuộc thành phần nào?
7. **Độ nhạy:** nếu hành vi bị lỗi trở lại, test có thất bại không?
8. **Khả năng thực thi:** CI có còn phát hiện và chọn test không?

Không chỉ đếm số assertion trước và sau. Một assertion tổng quát có thể thay thế nhiều assertion chi tiết nếu nó kiểm tra đúng cùng invariant; ngược lại, một assertion duy nhất có thể yếu hơn nhiều assertion cụ thể. Cần so sánh ý nghĩa của bằng chứng, không chỉ số dòng code.

## 3. Phân biệt refactor test với thay đổi yêu cầu

Có ba loại thay đổi cần được phân biệt:

| Loại thay đổi | Ví dụ | Cách xử lý |
|---|---|---|
| Refactor cấu trúc test | Trích xuất fixture, đổi tên test, tách helper | Giữ nguyên hành vi và assertion |
| Thay đổi phạm vi kiểm tra | Thêm boundary case, thêm assertion cho side effect | Ghi mục tiêu và bằng chứng mới |
| Thay đổi expected behavior | API đổi contract, quy tắc tính giá thay đổi | Cập nhật requirement và expected result theo review |

Nếu một PR vừa đổi production behavior vừa tái cấu trúc toàn bộ test suite, rất khó biết failure hoặc pass mới đến từ nguyên nhân nào. Khi có thể, tách thay đổi hành vi và thay đổi cấu trúc thành các bước review riêng.

Nếu buộc phải kết hợp, ghi rõ assertion nào thay đổi vì contract mới và assertion nào chỉ được di chuyển hoặc viết lại.

## 4. Lập baseline trước khi chỉnh sửa

Baseline là bằng chứng về trạng thái test trước refactor. Nó giúp phát hiện thay đổi ngoài dự kiến và xác định test vốn đã flaky hoặc không ổn định.

Ghi lại:

- Commit SHA và test suite revision.
- Test inventory và selection policy.
- Số test planned, selected, discovered và executed.
- Kết quả pass, fail, skipped, blocked và interrupted.
- First-attempt pass rate và retry rate nếu có.
- Thời gian chạy theo suite hoặc shard.
- Artifact của failure đang tồn tại.
- Coverage hoặc mutation result nếu dự án đang dùng các chỉ số đó.
- Các test quarantined và ngoại lệ hiện hành.

Chạy baseline trong môi trường phù hợp và lưu run ID. Nếu test vốn đã fail, điều tra hoặc ghi nhận trạng thái đó trước khi refactor. Không dùng một baseline không ổn định làm bằng chứng rằng thay đổi mới đã làm suite xấu đi hoặc tốt lên.

## 5. Chọn phạm vi nhỏ và có thể review

Bắt đầu từ một nhóm test có chung vấn đề, chẳng hạn setup trùng lặp trong một class hoặc fixture dùng chung trong một module.

Một phạm vi nhỏ nên có:

- Một mục tiêu cấu trúc cụ thể.
- Một nhóm test có ownership rõ.
- Một cách xác minh trước và sau.
- Một thay đổi có thể review độc lập.
- Một rollback đơn giản nếu phát hiện giá trị kiểm tra bị giảm.

Không bắt đầu bằng việc đổi tên, di chuyển thư mục, viết lại fixture và thay framework cùng lúc. Thay đổi quá rộng khiến diff khó đọc và che mất sự thay đổi trong semantics.

## 6. Quy trình refactor theo từng bước

Một chu trình an toàn:

1. Chọn một test hoặc nhóm test.
2. Đọc requirement, defect link và assertion hiện tại.
3. Chạy test trước refactor và lưu kết quả.
4. Xác định phần trùng lặp hoặc khó đọc.
5. Thực hiện một thay đổi cấu trúc nhỏ.
6. Đọc lại test như một người chưa biết implementation.
7. Chạy test vừa thay đổi.
8. Chạy các test liên quan.
9. Kiểm tra diff để xác nhận assertion và dữ liệu quan trọng còn nguyên.
10. Chạy selection/discovery check và suite theo policy.
11. Ghi nhận kết quả rồi mới chuyển sang nhóm tiếp theo.

Nếu một bước làm test fail, xác định failure đến từ refactor, môi trường hay defect đã tồn tại. Không sửa expected result ngay để làm test xanh.

## 7. Giữ cấu trúc Arrange–Act–Assert rõ ràng

Arrange–Act–Assert (AAA) chia test thành ba phần:

- **Arrange:** tạo trạng thái và dữ liệu ban đầu.
- **Act:** thực hiện hành động đang kiểm tra.
- **Assert:** xác minh kết quả và side effect.

Ví dụ:

~~~java
@Test
void rejectsOrderWithoutShippingAddress() {
    // Arrange
    Customer customer = CustomerFixtures.activeCustomer();
    OrderRequest request = OrderFixtures.withoutShippingAddress();

    // Act
    ApiResponse response = orderApi.createOrder(customer, request);

    // Assert
    assertEquals(400, response.statusCode());
    assertEquals("SHIPPING_ADDRESS_REQUIRED", response.errorCode());
}
~~~

Cấu trúc này giúp người đọc nhận ra điều kiện lỗi và kết quả mong đợi. Nếu setup quá dài, có thể trích xuất fixture hoặc builder, nhưng vẫn phải làm cho điều kiện quan trọng dễ nhìn thấy ở test.

Tránh helper vừa tạo dữ liệu, gọi service, bắt exception và thực hiện assertion ẩn. Khi đó người đọc khó biết test đang kiểm tra điều gì và failure xảy ra ở bước nào.

## 8. Đặt tên test theo hành vi được bảo vệ

Tên test tốt mô tả điều kiện và kết quả, thay vì mô tả implementation hoặc ticket.

Ví dụ:

- rejectsOrderWhenShippingAddressIsMissing
- returnsExistingOrderForRepeatedIdempotencyKey
- deniesReadAcrossTenantBoundary
- preservesCommittedDataAfterWorkerRestart

Tên kém hữu ích:

- testOrder2
- testBug4821
- shouldWork
- testServiceMethod

Một quy ước phổ biến là: method hoặc scenario + điều kiện + expected behavior. Không cần ép mọi test vào một tên dài; mục tiêu là giúp failure report tự giải thích được test đang bảo vệ điều gì.

Khi đổi tên, kiểm tra test selector, tag, dashboard, test management mapping và impact analysis. Một test vẫn tồn tại trong source nhưng bị filter cũ loại khỏi CI sẽ làm mất giá trị kiểm tra.

## 9. Loại bỏ duplication nhưng không tạo abstraction quá mức

Duplication trong test có thể làm thay đổi một quy tắc phải sửa ở nhiều nơi. Tuy nhiên, không phải đoạn code giống nhau nào cũng nên được trích xuất thành một abstraction dùng chung.

Nên trích xuất khi:

- Các test tạo cùng một trạng thái nghiệp vụ.
- Dữ liệu và hành vi setup có cùng ý nghĩa.
- Helper có tên mô tả rõ mục đích.
- Thay đổi helper không làm nhiều suite không liên quan bị ảnh hưởng.
- Người đọc vẫn thấy điều kiện đặc biệt của từng test.

Nên giữ riêng khi:

- Hai đoạn code trông giống nhau nhưng đại diện cho hai contract khác nhau.
- Tham số hóa helper làm mất ý nghĩa nghiệp vụ.
- Helper cần quá nhiều boolean hoặc nullable argument.
- Người đọc phải mở nhiều lớp helper mới hiểu test.
- Thay đổi một fixture có thể làm hàng chục test đổi semantics cùng lúc.

Test code ưu tiên tính minh bạch. Một chút duplication có thể tốt hơn một framework test nội bộ quá phức tạp.

## 10. Trích xuất fixture có tên theo ý nghĩa nghiệp vụ

Fixture là dữ liệu hoặc trạng thái được chuẩn bị để test chạy trong điều kiện xác định.

Tên fixture nên diễn đạt vai trò:

- activeCustomer
- customerWithoutVerifiedEmail
- orderAwaitingPayment
- cartEligibleForPromotion
- accountAtCreditLimit

Tên chung chung như data1, defaultObject hoặc validEntity không cho biết dữ liệu đó hợp lệ theo quy tắc nào.

Nếu một test phụ thuộc vào trạng thái đặc biệt, tên fixture cần làm rõ trạng thái đó. Không để một helper tên createValidOrder âm thầm tạo order đã thanh toán trong khi test đang kiểm tra transition từ pending sang paid.

## 11. Dùng Object Mother và Test Data Builder đúng lúc

Object Mother cung cấp các fixture dựng sẵn cho những trạng thái thường dùng. Test Data Builder cho phép tạo dữ liệu với một số thuộc tính tùy chỉnh.

Ví dụ builder:

~~~java
public final class CustomerBuilder {
    private String id = "customer-test-1";
    private boolean active = true;
    private boolean emailVerified = true;

    public CustomerBuilder inactive() {
        this.active = false;
        return this;
    }

    public CustomerBuilder withUnverifiedEmail() {
        this.emailVerified = false;
        return this;
    }

    public Customer build() {
        return new Customer(id, active, emailVerified);
    }
}
~~~

Sử dụng:

~~~java
@Test
void rejectsInactiveCustomer() {
    Customer customer = new CustomerBuilder()
        .inactive()
        .build();

    ApiResponse response = customerApi.createOrder(customer);

    assertEquals("CUSTOMER_INACTIVE", response.errorCode());
}
~~~

Builder cần có default hợp lý, ít trạng thái ẩn và không tự tạo dependency ngoài ý muốn. Nếu một test cần dữ liệu khác biệt, hãy biểu đạt khác biệt ngay trong test thay vì tạo một builder khổng lồ với hàng chục tùy chọn.

## 12. Giữ assertion ở test case

Assertion là bằng chứng trực tiếp về hành vi. Đặt assertion quan trọng trong test case để người đọc nhìn thấy expected result.

Có thể trích xuất assertion lặp lại khi nó biểu đạt một invariant rõ ràng và tên helper mô tả chính xác điều được kiểm tra. Nhưng tránh helper chung như verifyEverything hoặc assertValid làm người đọc không biết điều kiện nào được xác minh.

Một helper assertion tốt có thể là:

~~~java
static void assertOrderIsConfirmed(Order order) {
    assertEquals(OrderStatus.CONFIRMED, order.status());
    assertNotNull(order.confirmedAt());
}
~~~

Test sử dụng:

~~~java
@Test
void confirmsPendingOrder() {
    Order order = orderService.confirm(pendingOrder());

    assertOrderIsConfirmed(order);
}
~~~

Nếu defect liên quan tới timestamp, test nên có thể đọc được rằng confirmedAt được kiểm tra. Đừng để assertion trọng yếu bị ẩn sâu trong helper không có tên cụ thể.

## 13. Không làm yếu assertion trong quá trình dọn dẹp

Một số thay đổi có thể làm test pass dễ hơn nhưng giảm khả năng phát hiện lỗi:

- Đổi assertEquals giá trị cụ thể thành assertNotNull.
- Bỏ kiểm tra side effect vì setup phức tạp.
- Chỉ kiểm tra HTTP 2xx thay vì response contract.
- Dùng contains thay vì so sánh đầy đủ khi contract yêu cầu exact value.
- Thay exception cụ thể bằng assertThrows(Exception.class).
- Bỏ assertion về số lượng record hoặc event.
- Nới tolerance mà không có căn cứ từ requirement.

Trước khi thay assertion, ghi rõ invariant ban đầu và invariant mới. Nếu invariant không đổi, test sau refactor phải có sức phân biệt tương đương hoặc mạnh hơn.

Không lấy code đang test để tự tính expected value rồi so sánh với kết quả của chính code đó. Expected result nên đến từ requirement, ví dụ độc lập hoặc phép tính được kiểm chứng riêng.

## 14. Sắp xếp test theo nhóm hành vi

Một class test có thể được nhóm theo capability, state transition hoặc contract. Với JUnit 5, @Nested giúp gom các scenario liên quan:

~~~java
class OrderConfirmationTests {

    @Nested
    class WhenOrderIsPending {

        @Test
        void confirmsOrderWithValidPayment() {
            // scenario and assertions
        }

        @Test
        void rejectsConfirmationWithoutPayment() {
            // scenario and assertions
        }
    }

    @Nested
    class WhenOrderIsAlreadyConfirmed {

        @Test
        void repeatedConfirmationDoesNotDuplicateEvent() {
            // scenario and assertions
        }
    }
}
~~~

Nhóm theo hành vi giúp tìm test dễ hơn. Không tạo quá nhiều tầng nested hoặc lớp chỉ chứa một test nếu cấu trúc đó không tăng khả năng hiểu. Tên nhóm cần mô tả điều kiện chung, còn tên test mô tả kết quả riêng.

## 15. Dùng parameterized test khi các scenario cùng một quy tắc

Parameterized test phù hợp khi nhiều input kiểm tra cùng một invariant. Ví dụ kiểm tra các giá trị không hợp lệ:

~~~java
@ParameterizedTest
@ValueSource(ints = {0, -1, -100})
void rejectsNonPositiveQuantity(int quantity) {
    ApiResponse response = orderApi.createOrder(
        OrderFixtures.requestWithQuantity(quantity)
    );

    assertEquals("QUANTITY_MUST_BE_POSITIVE", response.errorCode());
}
~~~

Mỗi parameter cần có ý nghĩa rõ và report phải chỉ ra giá trị gây fail. Nếu các scenario có precondition, expected result hoặc side effect khác nhau đáng kể, hãy dùng test riêng hoặc method source có tên mô tả.

Không gộp các case không liên quan vào một parameterized test chỉ để giảm số method. Test report khó đọc hơn nếu một parameter đại diện cho một luồng nghiệp vụ hoàn toàn khác.

## 16. Giữ rõ kiểm tra exception và error path

Test exception thường bị làm yếu khi refactor bằng cách gom nhiều thao tác vào một lambda quá rộng.

Ví dụ:

~~~java
@Test
void rejectsExpiredToken() {
    Token expiredToken = TokenFixtures.expiredToken();

    AuthenticationException exception = assertThrows(
        AuthenticationException.class,
        () -> authenticationService.authenticate(expiredToken)
    );

    assertEquals("TOKEN_EXPIRED", exception.code());
}
~~~

Chỉ đặt hành động có thể phát sinh exception vào lambda. Nếu đưa cả setup và assertion vào lambda, test có thể pass vì một thao tác chuẩn bị lỗi ngoài dự kiến.

Giữ assertion về loại exception và error code khi đó là một phần contract. Không thay bằng kiểm tra “có exception bất kỳ” nếu hệ thống phải trả về lỗi xác định.

## 17. Trích xuất helper nhưng giữ ranh giới rõ

Helper nên làm một việc có tên rõ ràng:

- Tạo một customer ở trạng thái xác định.
- Khởi tạo service với dependency test.
- Gửi request đã xác thực.
- Đợi operation hoàn tất.
- Tạo một namespace riêng cho test.

Tránh helper làm quá nhiều việc như tạo dữ liệu, start server, gửi request, đợi event, assert database và cleanup trong một lời gọi. Nếu helper phức tạp, chia thành các bước có thể quan sát và để test điều khiển trình tự.

Không để helper bắt exception rồi bỏ qua. Không để helper trả giá trị mặc định khi setup thất bại. Setup failure phải làm test fail với thông tin đủ để điều tra.

## 18. Quản lý fixture lifecycle và trạng thái dùng chung

Refactor fixture có thể vô tình chuyển dữ liệu từ scope mỗi test sang scope cả class hoặc cả suite. Điều này làm test phụ thuộc thứ tự và có thể fail khi chạy song song.

Cần kiểm tra:

- Fixture được tạo mới ở scope nào.
- Object nào mutable và được nhiều test chia sẻ.
- Database/schema/queue có namespace riêng không.
- Reset/cleanup có chạy khi assertion fail không.
- Test có dựa vào record do test khác tạo không.
- Parallel execution có thể ghi cùng key hoặc file không.

Dữ liệu bất biến có thể chia sẻ an toàn nếu không có trạng thái mutable. Database record, mock invocation, clock và queue thường cần được reset hoặc cô lập. Không tối ưu thời gian setup bằng cách dùng chung state nếu điều đó làm giảm tính độc lập.

## 19. Giữ test deterministic

Test deterministic cho cùng input và điều kiện kiểm soát sẽ tạo kết quả nhất quán. Refactor không nên đưa thêm nguồn ngẫu nhiên hoặc thời gian thực vào test.

Các nguồn gây nondeterminism:

- Random seed không được lưu.
- Current time và timezone.
- Sleep cố định.
- Thứ tự iteration không được bảo đảm.
- Shared mutable state.
- Network/service ngoài.
- Race condition và concurrency.
- Test data trùng giữa run.
- Cache hoặc filesystem tồn tại từ lần chạy trước.

Dùng fixed clock, seed có thể tái tạo, namespace theo run, polling có deadline và dependency test có thể kiểm soát. Nếu randomness là một phần mục tiêu test, ghi seed và giới hạn không gian đầu vào.

## 20. Refactor kiểm thử bất đồng bộ

Test asynchronous thường có các đoạn wait lặp lại. Có thể trích xuất một helper polling, nhưng phải giữ điều kiện hoàn tất và deadline rõ ràng.

Ví dụ:

~~~java
static <T> T awaitValue(
    Supplier<T> read,
    Predicate<T> isComplete,
    Duration timeout
) throws InterruptedException {
    long deadline = System.nanoTime() + timeout.toNanos();

    while (System.nanoTime() < deadline) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Wait interrupted");
        }
        T value = read.get();
        if (isComplete.test(value)) {
            return value;
        }
        LockSupport.parkNanos(Duration.ofMillis(100).toNanos());
    }

    throw new AssertionError("Condition was not met before timeout");
}
~~~

Helper trên chỉ là minh họa; triển khai thực tế cần bảo đảm mỗi lần gọi read có timeout riêng để không vượt deadline tổng, đồng thời bổ sung diagnostics cho giá trị cuối cùng đã quan sát. Điều kiện isComplete phải được truyền rõ từ test. Hàm giữ trạng thái interrupt và báo InterruptedException để caller quyết định cách dừng. Không thay một assertion chờ operation COMPLETED bằng việc chỉ đợi một khoảng thời gian cố định.

Nếu refactor wait helper, kiểm tra timeout, failure message và hành vi khi thread bị interrupt. Helper chờ không được nuốt lỗi từ dependency hoặc biến lỗi thành timeout chung chung.

## 21. Dùng mock và test double đúng ranh giới

Mock có thể giúp test cô lập một đơn vị, nhưng mock quá nhiều làm test kiểm tra cách implementation gọi nhau thay vì hành vi.

Khi refactor mock:

- Giữ lại các tương tác thuộc contract cần xác minh.
- Xóa stub không được sử dụng nếu chúng không ảnh hưởng scenario.
- Không mock thành phần đang là nguyên nhân của defect cần kiểm tra.
- Không xác minh thứ tự gọi nội bộ nếu thứ tự đó không phải contract.
- Kiểm tra side effect qua boundary phù hợp.
- Dùng fake/in-memory implementation khi cần mô phỏng state thật đơn giản.

Nếu test integration đang kiểm tra transaction hoặc unique constraint, thay database thật bằng mock có thể làm mất giá trị kiểm tra. Mọi thay đổi test double cần được đánh giá theo dependency mà test phải bảo vệ.

## 22. Refactor page object và helper cho UI test

Với UI automation, Page Object có thể gom selector và thao tác lặp lại. Khi refactor:

- Giữ locator gắn với phần tử đúng.
- Đặt tên method theo hành động người dùng.
- Không để Page Object tự quyết định pass/fail của scenario.
- Chờ điều kiện UI có deadline và thông báo rõ.
- Không ẩn nhiều thao tác điều hướng trong một method chung chung.
- Giữ assertion về nội dung hoặc trạng thái ở test hoặc assertion helper có tên cụ thể.

Ví dụ method clickSubmit nên thực hiện hành động submit; test vẫn xác minh confirmation message và trạng thái đơn. Nếu Page Object vừa click vừa assert thành công, test có thể khó thể hiện expected behavior và tái sử dụng.

## 23. Giữ test discovery, ID và selection sau khi đổi cấu trúc

Di chuyển file, đổi package, class hoặc method name có thể làm thay đổi test identity. CI selector, tag, test management mapping và impact analysis có thể dựa vào những thông tin đó.

Sau refactor cần kiểm tra:

- Test class/method có còn được discovery không.
- Tag và category có được giữ không.
- Include/exclude pattern có còn khớp không.
- Test ID hoặc mapping tới requirement/defect có còn đúng không.
- Selection manifest có chọn đúng test không.
- Shard assignment có thay đổi ngoài dự kiến không.
- Report vẫn liên kết với test identity mới.

Nếu đổi tên test, cập nhật mapping có kiểm soát. Không để test bị mất khỏi CI chỉ vì thay đổi package hoặc tên method.

## 24. Dùng coverage và mutation testing làm tín hiệu hỗ trợ

Code coverage cho biết phần code nào được thực thi trong một lần test. Nó không chứng minh assertion có thể phát hiện hành vi sai.

Mutation testing thay đổi nhỏ logic production để xem test có thất bại hay không. Nếu mutation liên quan đến invariant mà test vẫn pass, có thể test chưa đủ nhạy.

Các chỉ số này hữu ích khi so sánh trước và sau refactor:

- Line/branch coverage trên phạm vi liên quan.
- Mutation score và các mutant sống sót.
- Số test được discovery/execution.
- First-attempt pass rate và flaky rate.
- Thời gian chạy và chi phí setup.
- Số assertion hoặc invariant quan trọng được giữ.

Không tối ưu số coverage bằng cách chạy code mà không assert kết quả. Không xem mutation score là bằng chứng tuyệt đối; mutant tương đương hoặc thay đổi không liên quan có thể làm kết quả khó diễn giải.

## 25. Dùng characterization test cho hệ thống legacy

Khi hành vi hiện tại chưa được mô tả đầy đủ, characterization test ghi lại những kết quả đang quan sát được trước khi refactor. Chúng giúp phát hiện thay đổi vô tình trong hệ thống cũ.

Quy trình:

1. Chọn một luồng có rủi ro.
2. Thu thập input đại diện và boundary.
3. Ghi output, side effect và trạng thái dữ liệu.
4. Xác minh kết quả có thể tái hiện.
5. Tạo test mô tả hành vi hiện tại.
6. Review với người hiểu nghiệp vụ để phân biệt behavior hợp lệ với defect đã biết.
7. Chỉ sau đó mới refactor cấu trúc test hoặc production code.

Characterization test không tự chứng minh hành vi hiện tại là đúng. Nếu test ghi lại một defect đã biết, gắn nhãn và defect link để không biến hành vi sai thành contract được chấp nhận.

## 26. Xử lý test flaky trước và trong refactor

Một test đã flaky sẽ làm khó việc xác minh tính tương đương. Trước khi refactor, phân loại:

- Product defect không ổn định.
- Race hoặc shared state trong test.
- Dependency/hạ tầng tạm thời.
- Test data hoặc fixture không xác định.
- Timeout hoặc async wait không phù hợp.

Nếu chưa thể sửa flaky ngay, ghi baseline attempt history và giữ trạng thái riêng. Không coi một lần pass sau retry là baseline ổn định.

Khi refactor, tránh thay đổi đồng thời fixture lifecycle, timeout, concurrency và assertion. Nếu thay đổi nhiều yếu tố, không thể xác định nguyên nhân khiến test bắt đầu ổn định hoặc trở nên flaky.

## 27. Ví dụ trước và sau: loại bỏ setup trùng lặp

Hai test có cùng setup khách hàng và giỏ hàng nhưng kiểm tra hai hành vi khác nhau.

Trước refactor:

~~~java
@Test
void appliesPromotionToEligibleCustomer() {
    Customer customer = new Customer("C-100", true, true);
    Cart cart = new Cart();
    cart.add(new Item("SKU-1", 100));

    PricingService service = new PricingService();
    PriceResult result = service.calculate(cart, customer);

    assertEquals(90, result.total());
    assertEquals("PROMO10", result.promotionCode());
}

@Test
void doesNotApplyPromotionToInactiveCustomer() {
    Customer customer = new Customer("C-200", false, true);
    Cart cart = new Cart();
    cart.add(new Item("SKU-1", 100));

    PricingService service = new PricingService();
    PriceResult result = service.calculate(cart, customer);

    assertEquals(100, result.total());
    assertNull(result.promotionCode());
}
~~~

Sau refactor, chỉ phần setup chung được trích xuất:

~~~java
private Cart cartWithSubtotal(int amount) {
    Cart cart = new Cart();
    cart.add(new Item("SKU-1", amount));
    return cart;
}

private PricingService pricingService() {
    return new PricingService();
}

@Test
void appliesPromotionToEligibleCustomer() {
    Customer customer = new Customer("C-100", true, true);
    PriceResult result = pricingService().calculate(
        cartWithSubtotal(100),
        customer
    );

    assertAll(
        () -> assertEquals(90, result.total()),
        () -> assertEquals("PROMO10", result.promotionCode())
    );
}

@Test
void doesNotApplyPromotionToInactiveCustomer() {
    Customer customer = new Customer("C-200", false, true);
    PriceResult result = pricingService().calculate(
        cartWithSubtotal(100),
        customer
    );

    assertAll(
        () -> assertEquals(100, result.total()),
        () -> assertNull(result.promotionCode())
    );
}
~~~

Ví dụ giả định constructor và fixture đơn giản để minh họa. Hai test vẫn giữ customer state, subtotal, expected total và promotion code. Helper chỉ loại bỏ phần setup lặp lại; nó không ẩn assertion hoặc tự thay đổi expected result.

Nếu sau refactor test không còn phát hiện trường hợp promotion được áp dụng sai cho customer inactive, cần xem lại dữ liệu và assertion trước khi chấp nhận thay đổi.

## 28. Review diff để xác minh tính tương đương

Code review cho test refactor cần đọc cả diff và kết quả chạy.

Các câu hỏi:

- Assertion nào đã di chuyển, thay đổi hoặc bị xóa?
- Expected value có còn độc lập với implementation không?
- Fixture có giữ đúng precondition không?
- Mock có thay thế dependency thật ở layer quan trọng không?
- Helper có che giấu hành động hoặc assertion không?
- Test có còn độc lập và deterministic không?
- Test identity, tag và mapping có thay đổi không?
- Có test nào không còn được discovery hoặc selection không?
- Failure report có còn đủ thông tin chẩn đoán không?
- Test mới có thực sự phát hiện mutation/defect liên quan không?

Diff chỉ gồm di chuyển code vẫn cần kiểm tra vì việc trích xuất helper có thể thay đổi thứ tự setup, scope fixture hoặc exception handling.

## 29. Xác minh sau refactor

Mức xác minh nên tương ứng với phạm vi thay đổi:

1. Chạy test vừa refactor.
2. Chạy toàn bộ test class hoặc module liên quan.
3. Chạy suite phụ thuộc fixture/helper vừa thay đổi.
4. Chạy discovery/selection check để bảo đảm test vẫn được CI chọn.
5. Chạy regression scope theo policy.
6. So sánh failure, skip, retry và duration với baseline.
7. Kiểm tra coverage/mutation nếu có thay đổi đáng kể về assertion hoặc test boundary.
8. Lưu run ID, commit và artifact để review.

Nếu thay đổi chỉ là tên hoặc cấu trúc cục bộ, có thể dùng test liên quan và discovery check. Nếu thay đổi shared fixture hoặc base class được nhiều suite dùng, cần mở rộng phạm vi kiểm tra tương ứng.

## 30. Các dấu hiệu refactor làm giảm giá trị test

Cần review lại khi thấy:

- Số test giảm mạnh mà không có lý do.
- Assertion cụ thể biến thành kiểm tra null/non-null chung chung.
- Nhiều test chuyển sang dùng cùng một fixture mutable.
- Mock thay thế database/broker cần thiết cho scenario.
- Helper mới chứa nhiều nhánh điều kiện.
- Test không còn thể hiện expected behavior trong tên hoặc body.
- Test bị chuyển sang tag không được CI chọn.
- Nhiều test bắt đầu pass sau khi xóa assertion.
- Retry hoặc timeout tăng để che failure.
- Failure report không còn chỉ ra input và expected/actual result.

Những dấu hiệu này không tự động chứng minh refactor sai, nhưng cần bằng chứng và giải thích trước khi merge.

## 31. Những lỗi thường gặp

**Refactor quá nhiều cùng lúc:** khó tìm nguyên nhân khi test đổi kết quả. Chia thành thay đổi nhỏ.

**Trích xuất helper quá tổng quát:** test khó hiểu hơn trước. Dùng helper theo ý nghĩa nghiệp vụ.

**Ẩn assertion trong helper:** người đọc không thấy điều kiện được bảo vệ. Giữ assertion quan trọng trong test hoặc dùng assertion helper có tên cụ thể.

**Nới expected result:** test pass dễ hơn nhưng mất độ nhạy. Giữ invariant và expected value độc lập.

**Dùng fixture dùng chung mutable:** test phụ thuộc thứ tự và chạy song song bị lỗi. Cô lập state theo test.

**Mock dependency quan trọng:** test không còn tái hiện defect. Chọn đúng test layer và dependency thật khi cần.

**Đổi tên làm hỏng selector:** test biến mất khỏi pipeline. Kiểm tra discovery, tags và selection manifest.

**Chỉ chạy test mới sửa:** bỏ sót suite dùng chung helper. Chạy theo dependency và ownership.

**Coi coverage tăng là test tốt hơn:** code được chạy nhưng không có assertion hữu ích. Review mutation và verification intent.

**Dọn flaky bằng tăng timeout/retry:** che nguyên nhân thay vì sửa. Phân loại failure và giữ attempt history.

**Cập nhật characterization test để hợp thức hóa defect:** hành vi sai trở thành expected. Liên kết defect và review với owner nghiệp vụ.

## 32. Checklist cải tổ test code an toàn

**Trước refactor**

- [ ] Xác định mục tiêu và phạm vi nhỏ.
- [ ] Ghi requirement, contract, defect và invariant liên quan.
- [ ] Lưu baseline run, revision và test selection.
- [ ] Xác định test đang flaky hoặc có failure tồn tại.
- [ ] Liệt kê assertion, fixture và dependency cần giữ.

**Trong refactor**

- [ ] Thay đổi từng bước nhỏ.
- [ ] Giữ cấu trúc Arrange–Act–Assert dễ đọc.
- [ ] Đặt tên theo hành vi và điều kiện.
- [ ] Trích xuất fixture/helper có mục đích cụ thể.
- [ ] Giữ assertion và expected value độc lập.
- [ ] Không làm mất dependency cần kiểm tra.
- [ ] Giữ test data và lifecycle độc lập.
- [ ] Không thay đổi contract nếu không có yêu cầu riêng.

**Sau refactor**

- [ ] Chạy test vừa sửa và suite liên quan.
- [ ] So sánh kết quả với baseline.
- [ ] Kiểm tra discovery, tags và CI selection.
- [ ] Review diff của assertion và fixture.
- [ ] Kiểm tra failure diagnostics, duration và retry.
- [ ] Lưu run ID và artifact.
- [ ] Ghi rõ mọi thay đổi verification scope.

## 33. Nguyên tắc vận hành

Cải tổ từng bước và giữ nguyên giá trị kiểm tra cần tuân thủ các nguyên tắc sau:

1. **Bảo toàn mục tiêu:** biết test bảo vệ requirement, contract hoặc invariant nào.
2. **Có baseline:** lưu kết quả và cấu hình trước khi thay đổi.
3. **Thay đổi nhỏ:** refactor từng phần để dễ review và quy nguyên nhân.
4. **Giữ điều kiện:** fixture và precondition vẫn phải kích hoạt đúng scenario.
5. **Giữ sức mạnh assertion:** không nới expected result hoặc xóa side effect quan trọng.
6. **Helper minh bạch:** trích xuất phần lặp lại nhưng không che hành vi cần kiểm tra.
7. **Test độc lập:** tránh shared mutable state và phụ thuộc thứ tự.
8. **Giữ deterministic:** kiểm soát thời gian, random, async và dependency.
9. **Giữ CI traceability:** test vẫn được discovery, selection và thực thi.
10. **Xác minh tương đương:** đọc diff, chạy suite liên quan và so sánh bằng chứng với baseline.

Một lần refactor test thành công làm cho test dễ hiểu và dễ bảo trì hơn trong khi vẫn phát hiện được những hành vi sai mà test từng bảo vệ. Khi từng bước có baseline, mục tiêu rõ và bằng chứng sau thay đổi, nhóm có thể cải thiện test suite mà không đánh đổi khả năng phát hiện regression.

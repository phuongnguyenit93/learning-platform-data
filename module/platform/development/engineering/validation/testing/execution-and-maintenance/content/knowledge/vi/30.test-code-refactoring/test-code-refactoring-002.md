# Tách hành vi kiểm tra để lỗi báo về đúng nguyên nhân

Một test thất bại chỉ hữu ích khi người đọc nhanh chóng biết hành vi nào không đạt và vì sao. Nếu một test vừa tạo tài khoản, cấp quyền, tạo đơn, thanh toán, gửi thông báo rồi kiểm tra nhiều trạng thái không liên quan, lỗi ở assertion cuối có thể bắt nguồn từ bất kỳ bước nào trước đó. Người bảo trì phải đọc log, chạy debug và lần theo toàn bộ kịch bản mới biết lỗi nằm ở đâu. Test càng dài và càng nhiều trách nhiệm, thông tin chẩn đoán càng kém chính xác.

Cải tổ mã kiểm thử cần tách hành vi và điều kiện kiểm tra theo ranh giới có ý nghĩa. Mỗi test nên tập trung vào một hành vi hoặc một contract có thể mô tả bằng tên rõ ràng; assertion nên kiểm tra đúng kết quả của hành vi đó; helper nên che chi tiết lặp lại nhưng không che mất nguyên nhân thất bại. Một test có thể có nhiều assertion nếu chúng cùng xác minh một kết quả nhất quán. Mục tiêu không phải ép mỗi test chỉ có một dòng assert, mà là để mỗi failure chỉ ra một lý do có thể hành động.

## 1. Vì sao test cần báo lỗi đúng nguyên nhân?

Test suite là một công cụ chẩn đoán bên cạnh vai trò xác nhận chất lượng. Khi một test fail, nhóm cần trả lời nhanh:

- Hành vi nào đang được kiểm tra?
- Điều kiện đầu vào nào được dùng?
- Kết quả mong đợi và thực tế khác nhau ở đâu?
- Failure thuộc sản phẩm, test setup, fixture, môi trường hay assertion?
- Test có thể chạy riêng và tái hiện lỗi không?

Một test chứa nhiều hành vi độc lập làm tăng số nguyên nhân có thể dẫn tới cùng một failure. Nó cũng khiến người đọc khó biết test đang bảo vệ contract nào. Khi một assertion fail sớm, các hành vi phía sau có thể chưa được chạy; khi dùng soft assertion không kiểm soát, một số bước có thể tiếp tục trên trạng thái đã sai và tạo thêm lỗi nhiễu.

Ví dụ test quá rộng:

```java
@Test
void customerCanShopAndReceiveNotifications() {
    Customer customer = customerService.register(validCustomer());
    assertEquals(CustomerStatus.ACTIVE, customer.status());

    permissionService.grant(customer.id(), Permission.PURCHASE);
    assertTrue(permissionService.canPurchase(customer.id()));

    Order order = checkoutService.placeOrder(customer.id(), validCart());
    assertEquals(OrderStatus.CONFIRMED, order.status());

    paymentService.capture(order.id());
    assertEquals(PaymentStatus.CAPTURED, paymentService.status(order.id()));

    notificationService.sendOrderConfirmation(order.id());
    assertTrue(notificationRepository.existsFor(order.id()));
}
```

Nếu test fail ở payment hoặc notification, tên test và report chỉ cho biết toàn bộ hành trình không hoàn tất. Không rõ contract nào bị vi phạm và failure có phải do bước trước đó để lại trạng thái sai hay không.

## 2. Một test nên tập trung vào một hành vi có thể diễn đạt rõ

Một test tốt thường có thể tóm tắt bằng câu: “Khi [điều kiện], [đối tượng] thực hiện [hành động] thì [kết quả]”. Nếu mô tả cần nối nhiều hành động nghiệp vụ độc lập bằng “và sau đó”, hãy xem xét tách thành nhiều test.

Ví dụ tách theo hành vi:

```java
@Test
void registeringValidCustomerCreatesActiveAccount() {
    Customer customer = customerService.register(validCustomer());

    assertEquals(CustomerStatus.ACTIVE, customer.status());
}

@Test
void customerWithPurchasePermissionCanStartCheckout() {
    Customer customer = customerFixtures.activeCustomerWithPurchasePermission();

    assertTrue(permissionService.canPurchase(customer.id()));
}

@Test
void placingValidOrderCreatesConfirmedOrder() {
    Customer customer = customerFixtures.eligibleForPurchase();

    Order order = checkoutService.placeOrder(customer.id(), validCart());

    assertEquals(OrderStatus.CONFIRMED, order.status());
}

@Test
void capturingPaymentChangesPaymentStateToCaptured() {
    Order order = orderFixtures.confirmedOrder();

    paymentService.capture(order.id());

    assertEquals(PaymentStatus.CAPTURED, paymentService.status(order.id()));
}
```

Các fixture tạo trạng thái ban đầu đã biết, giúp mỗi test kiểm tra đúng một contract. Nếu cần kiểm tra toàn bộ hành trình mua hàng, vẫn có thể giữ một end-to-end test riêng với tên mô tả rõ mục tiêu journey; không dùng journey test để thay thế các test nhỏ hơn cho từng quy tắc quan trọng.

### 2.1. Một hành vi có thể cần nhiều assertion

Không nên hiểu “một test, một hành vi” thành “một test, một assertion”. Khi hành vi tạo đơn hàng, các field `status`, `total`, `currency` và `customerId` có thể cùng là một contract đầu ra. Kiểm tra chúng cùng nhau giúp bảo đảm đối tượng được tạo đúng.

```java
@Test
void placingOrderReturnsConfirmedOrderWithExpectedTotals() {
    Order order = checkoutService.placeOrder(customer.id(), cartWithTwoItems());

    assertAll(
        () -> assertEquals(OrderStatus.CONFIRMED, order.status()),
        () -> assertEquals(customer.id(), order.customerId()),
        () -> assertEquals(new BigDecimal("125.00"), order.total()),
        () -> assertEquals("USD", order.currency())
    );
}
```

Các assertion cùng xác minh một kết quả: đơn hàng được tạo đúng theo contract. Nếu cần kiểm tra payment capture, notification hoặc inventory reservation, đó thường là hành vi khác và nên có test riêng.

### 2.2. Tách theo contract, không tách máy móc theo từng dòng code

Không cần tạo một test riêng cho mỗi getter hoặc mỗi dòng implementation. Hãy tách khi có thể xác định một hành vi, một quy tắc hoặc một failure cause độc lập. Quá nhiều test quá nhỏ có thể làm suite khó đọc nếu chúng chỉ xác nhận chi tiết nội bộ không có ý nghĩa với người dùng.

## 3. Đặt tên test thể hiện điều kiện và kết quả

Tên test là dòng chẩn đoán đầu tiên trong CI report. Tên như `test1`, `shouldWork`, `checkoutTest` hoặc `testCustomer` không nói được điều gì đã được xác nhận.

Một số cấu trúc tên có ích:

- `method_condition_expectedResult`
- `when_condition_then_expectedBehavior`
- `action_returnsOutcome_forScenario`

Ví dụ:

| Tên mơ hồ | Tên mô tả rõ |
|---|---|
| `testCheckout` | `placingOrderWithExpiredVoucherRejectsVoucher` |
| `testPayment2` | `capturingAlreadyCapturedPaymentDoesNotChargeAgain` |
| `testUser` | `lockedCustomerCannotStartNewSession` |
| `shouldFail` | `negativeQuantityIsRejectedBeforeInventoryReservation` |
| `testNotification` | `orderConfirmationIsPublishedAfterOrderCommit` |

Tên nên mô tả behavior và condition, không nên gắn với tên class/method implementation nếu contract có thể tồn tại lâu hơn code. Tránh tên dài liệt kê từng bước; hãy chọn điều kiện phân biệt quan trọng nhất.

## 4. Giữ cấu trúc Arrange – Act – Assert rõ ràng

AAA giúp người đọc phân biệt setup, hành động đang kiểm tra và kết quả. Nếu setup quá dài hoặc lẫn vào hành động, failure khó được diễn giải.

```java
@Test
void expiredVoucherIsRejectedDuringCheckout() {
    // Arrange
    Customer customer = customerFixtures.eligibleCustomer();
    Voucher voucher = voucherFixtures.expiredVoucher();
    Cart cart = cartFixtures.withVoucher(customer, voucher);

    // Act
    CheckoutResult result = checkoutService.checkout(customer.id(), cart);

    // Assert
    assertEquals(CheckoutStatus.REJECTED, result.status());
    assertEquals("VOUCHER_EXPIRED", result.rejectionCode());
}
```

### 4.1. Arrange chỉ tạo điều kiện cần thiết

Setup nên chỉ chứa dữ liệu và trạng thái cần để kích hoạt hành vi. Nếu setup phải gọi nhiều service để tạo account, subscription, payment, invoice và notification, cân nhắc dùng fixture builder hoặc factory tạo trạng thái đã biết. Fixture không nên thực hiện ngầm chính hành vi mà test đang kiểm tra.

### 4.2. Act nên có một điểm hành động chính

Một test có thể gọi nhiều bước kỹ thuật để chuẩn bị, nhưng nên có một hành động chính đang được xác minh. Nếu có hai command nghiệp vụ độc lập và mỗi command có kết quả riêng, cân nhắc tách test.

### 4.3. Assert nên nêu kết quả nghiệp vụ

Ưu tiên assert trạng thái hoặc contract công khai thay vì chi tiết nội bộ như method private đã được gọi bao nhiêu lần, trừ khi tương tác đó chính là contract của collaborator. Assert vào implementation detail làm test dễ gãy khi refactor code mà behavior không đổi.

## 5. Assertion cụ thể giúp failure message có ích

Assertion tổng quát như `assertTrue(result != null)` chỉ xác nhận object tồn tại, không xác nhận behavior. Nếu kỳ vọng `status=REJECTED` nhưng chỉ kiểm tra object không null, test có thể pass dù hệ thống chấp nhận giao dịch sai.

Ưu tiên assertion trực tiếp:

```java
assertEquals(PaymentStatus.DECLINED, result.status());
assertEquals("INSUFFICIENT_FUNDS", result.reasonCode());
```

Thay vì:

```java
assertTrue(result != null);
assertTrue(result.toString().contains("DECLINED"));
```

### 5.1. Kiểm tra giá trị cụ thể và đơn vị

Với tiền, thời gian, kích thước và tỷ lệ, assertion cần nêu đơn vị/scale rõ ràng. Tránh so sánh số thực bằng equality tuyệt đối khi kết quả có sai số biểu diễn; dùng tolerance phù hợp với contract.

```java
assertEquals(12.5, quote.taxRate(), 0.0001);
assertEquals(new BigDecimal("125.00"), quote.total());
```

Với `BigDecimal`, scale có thể ảnh hưởng equality tùy cách so sánh; chọn matcher/compare phù hợp với quy tắc tiền tệ. Không tự round kết quả trong test nếu rounding chính là behavior đang cần kiểm tra.

### 5.2. Assertion message nên thêm ngữ cảnh có giá trị

Thông điệp nên giải thích điều kiện hoặc ID đang được kiểm tra, không lặp lại câu “assertion failed”.

```java
assertEquals(
    OrderStatus.CONFIRMED,
    actual.status(),
    () -> "Order " + orderId + " should be confirmed after inventory reservation"
);
```

Không đưa token, dữ liệu cá nhân hoặc payload nhạy cảm vào assertion message. ID nội bộ cần thiết cho truy vết có thể dùng nếu được phép log.

## 6. Chọn assertion theo cấu trúc kết quả

Assertion library như AssertJ có thể làm failure message rõ hơn và giảm boilerplate. Chọn cách diễn đạt gần với contract đang kiểm tra.

```java
assertThat(result)
    .isNotNull()
    .extracting(CheckoutResult::status)
    .isEqualTo(CheckoutStatus.REJECTED);
```

Với collection:

```java
assertThat(response.items())
    .extracting(OrderItem::sku)
    .containsExactly("SKU-101", "SKU-205");
```

`containsExactly` xác nhận cả nội dung và thứ tự. Nếu thứ tự không thuộc contract, dùng assertion không phụ thuộc thứ tự như `containsExactlyInAnyOrder`. Chọn matcher phù hợp với semantics; đừng ép test kiểm tra thứ tự nội bộ không được đảm bảo.

### 6.1. Tránh assertion quá rộng

```java
assertTrue(response.toString().contains("success"));
```

Kiểu kiểm tra chuỗi này có thể pass khi field khác sai hoặc fail do format thay đổi. Hãy parse response thành object/schema và assert đúng field.

### 6.2. Tránh kiểm tra quá nhiều chi tiết không thuộc contract

Nếu test xác nhận API trả invoice hợp lệ, có thể cần kiểm tra status, total và currency. Không nhất thiết assert thứ tự property JSON, tên biến nội bộ hoặc toàn bộ timestamp nếu chúng không phải contract. Assertion thừa khiến refactor hợp lệ trở thành test failure.

## 7. Tách các nhánh thành test độc lập hoặc parameterized test

Khi cùng một hành vi có nhiều input, parameterized test giúp tránh sao chép mà vẫn tạo một invocation/report riêng cho từng case.

```java
@ParameterizedTest(name = "quantity {0} is rejected")
@ValueSource(ints = {0, -1, -10})
void nonPositiveQuantityIsRejected(int quantity) {
    assertThrows(
        InvalidQuantityException.class,
        () -> cartService.addItem(validSku(), quantity)
    );
}
```

Mỗi giá trị là một trường hợp đầu vào cho cùng contract. Khi một giá trị fail, report có thể chỉ ra parameter gây lỗi.

Nếu mỗi nhánh có setup, expected behavior hoặc lý do nghiệp vụ khác nhau đáng kể, dùng test riêng với tên riêng thay vì nhồi mọi trường hợp vào một vòng lặp và một assertion chung.

### 7.1. Không dừng vòng lặp ở assertion đầu tiên khi cần báo từng case

Đoạn code tự viết vòng lặp qua nhiều case rồi assert bên trong thường chỉ báo case đầu tiên thất bại. Parameterized test giúp runner lưu kết quả riêng cho từng input, dễ retry và thống kê hơn.

### 7.2. Mỗi parameter phải có ý nghĩa độc lập

Đặt tên parameter và hiển thị giá trị trong test display name. Tránh tạo danh sách input khó hiểu như `{1, 2, 3, 4}` mà không nói giá trị đại diện cho boundary nào. Có thể dùng `@MethodSource` với record có tên field rõ ràng cho case phức tạp.

## 8. Kiểm tra exception đúng nguyên nhân

Test exception cần xác nhận đúng loại lỗi và điều kiện gây lỗi. Chỉ assert “có exception” có thể che một lỗi không liên quan như `NullPointerException`.

```java
@Test
void expiredVoucherIsRejectedWithSpecificReason() {
    Voucher expired = voucherFixtures.expiredVoucher();

    VoucherExpiredException error = assertThrows(
        VoucherExpiredException.class,
        () -> voucherService.validate(expired)
    );

    assertEquals("VOUCHER_EXPIRED", error.code());
}
```

Nếu dùng AssertJ:

```java
assertThatThrownBy(() -> voucherService.validate(expired))
    .isInstanceOf(VoucherExpiredException.class)
    .hasMessageContaining("expired");
```

Ưu tiên error code ổn định nếu message có thể thay đổi hoặc được bản địa hóa. Không bắt `Exception` quá rộng rồi assert message chung, vì điều đó làm failure báo sai nguyên nhân.

### 8.1. Phân biệt exception từ setup và exception từ hành động

Đặt lời gọi cần kiểm tra trực tiếp trong lambda của `assertThrows`. Không bao quanh cả setup lẫn act trong cùng lambda nếu setup có thể ném exception khác; khi đó test có thể pass vì lỗi ở bước chuẩn bị.

## 9. Helper nên giảm lặp lại nhưng giữ nguyên ngữ nghĩa

Helper test hữu ích khi nó gom thao tác lặp lại và có tên thể hiện mục đích. Helper gây hại khi che mất hành động hoặc assertion khiến người đọc không biết test đang kiểm tra gì.

Helper tốt:

```java
private Customer activeCustomer() {
    return customerFixtures.create(CustomerStatus.ACTIVE);
}

private void assertOrderRejectedForExpiredVoucher(CheckoutResult result) {
    assertEquals(CheckoutStatus.REJECTED, result.status());
    assertEquals("VOUCHER_EXPIRED", result.rejectionCode());
}
```

Helper khó chẩn đoán:

```java
private void verifyEverything(Object value) {
    assertNotNull(value);
    assertTrue(value.toString().contains("OK"));
    // Nhiều kiểm tra không rõ contract.
}
```

### 9.1. Tên helper phải nói nó tạo gì hoặc xác nhận gì

Tên `setup()`, `process()`, `check()` hoặc `verify()` quá chung. Tên `createCustomerWithExpiredVoucher()` hoặc `assertRejectedForExpiredVoucher()` diễn đạt rõ fixture/contract.

### 9.2. Helper không nên tự nuốt failure

Không bắt assertion exception rồi log và tiếp tục như thể test vẫn hợp lệ. Nếu helper chuyển exception, giữ cause và bổ sung context. Một helper không được biến failure thành warning trừ khi test chủ động dùng soft assertion với mục tiêu rõ.

### 9.3. Tránh abstraction chỉ dùng một lần

Không tạo framework helper phức tạp cho một assertion đơn giản. Abstraction tốt giúp nhiều test đọc rõ hơn; abstraction không cần thiết chỉ thêm indirection và khiến failure stack trace khó theo dõi.

## 10. Dùng soft assertions có chọn lọc

Soft assertion thu thập nhiều failure trước khi kết thúc test. Nó phù hợp khi các field độc lập của cùng một response cần được kiểm tra cùng lúc để reviewer thấy toàn bộ sai lệch.

```java
SoftAssertions.assertSoftly(softly -> {
    softly.assertThat(response.status()).isEqualTo("REJECTED");
    softly.assertThat(response.reasonCode()).isEqualTo("VOUCHER_EXPIRED");
    softly.assertThat(response.currency()).isEqualTo("USD");
});
```

Không dùng soft assertion để tiếp tục một workflow sau khi precondition cốt yếu đã sai. Ví dụ nếu customer chưa được tạo, không nên tiếp tục gọi payment và notification rồi thu thập thêm failure nhiễu. Kiểm tra precondition quan trọng bằng hard assertion trước; chỉ gom các assertion độc lập trên kết quả đã có.

### 10.1. Không gộp nhiều hành vi bằng soft assertion

Soft assertion không biến một test nhiều hành vi thành test tốt. Nếu test vừa đăng ký user, vừa cấp quyền, vừa tạo đơn và thanh toán, việc thu thập tất cả failure không làm rõ contract. Hãy tách behavior trước rồi mới quyết định có cần soft assertion cho từng kết quả không.

## 11. Tổ chức fixture để setup không che nguyên nhân

Setup quá dài thường là dấu hiệu test phải biết quá nhiều về cách tạo trạng thái hệ thống. Fixture factory có thể cung cấp trạng thái ban đầu có ý nghĩa, nhưng phải minh bạch và không tạo side effect ngoài tên gọi.

Ví dụ:

```java
Order confirmedOrder = orderFixtures.confirmedOrderFor(customer);
Payment capturedPayment = paymentFixtures.capturedFor(confirmedOrder);
```

Đây là các trạng thái đã biết để test một hành vi downstream. Không nên gọi `placeOrderAndCapturePaymentAndSendEmail()` làm fixture cho test payment nếu helper đó âm thầm thực hiện luôn payment đang được kiểm tra.

### 11.1. Fixture có tên theo trạng thái

Tên như `eligibleCustomer()`, `expiredVoucher()` hoặc `orderAwaitingPayment()` cho biết precondition. Tránh `testData1()` hoặc `defaultObject()`.

### 11.2. Setup thất bại phải chỉ ra bước nào

Nếu fixture factory tạo nhiều resource, khi một bước lỗi cần nêu resource/step cụ thể và cleanup phần đã tạo. Đừng bọc mọi exception thành `RuntimeException("setup failed")` mà bỏ mất nguyên nhân gốc.

### 11.3. Fixture phải cô lập test

Dữ liệu mutable nên có namespace theo test/run. Fixture dùng chung chỉ an toàn nếu bất biến hoặc có cơ chế đồng bộ/lease rõ ràng. Một test không được dọn dữ liệu của test khác.

## 12. Tách kiểm tra đồng bộ và bất đồng bộ

Với hành vi async, test cần xác định rõ điều kiện kết thúc và chỉ kiểm tra kết quả thuộc invocation của nó.

Không nên:

```java
service.submit(command);
Thread.sleep(2_000);
assertTrue(repository.findAll().stream()
    .anyMatch(item -> item.status() == Status.COMPLETED));
```

Nên:

```java
Job job = service.submit(command);

await()
    .atMost(Duration.ofSeconds(8))
    .untilAsserted(() ->
        assertThat(jobRepository.findStatus(job.id()))
            .hasValue(JobStatus.COMPLETED)
    );
```

Hành vi được kiểm tra là “job này hoàn tất”, không phải “có một job bất kỳ hoàn tất”. Nếu cần xác nhận publish event, consumer ack hoặc side effect khác, viết test riêng hoặc assertion thuộc cùng contract đã mô tả rõ.

### 12.1. Tách nguyên nhân timeout và assertion failure

Nếu chờ job hết hạn, report nên nói job chưa đạt terminal state trong deadline và đính kèm job ID. Không biến timeout thành `assertTrue(false)` chung chung. Nếu job đạt `FAILED`, test nên assert failure state/reason riêng thay vì tiếp tục chờ `COMPLETED` cho tới timeout.

## 13. Refactor test an toàn mà không thay đổi behavior sản phẩm

Refactor test có thể vô tình đổi fixture, thứ tự setup, assertion hoặc dữ liệu. Cần bảo đảm thay đổi cấu trúc không làm thay đổi điều test đang xác nhận.

Quy trình đề xuất:

1. Chạy test hiện tại và lưu kết quả baseline.
2. Xác định test chứa nhiều behavior hoặc assertion mơ hồ.
3. Viết tên test mới thể hiện từng behavior.
4. Tách setup thành fixture có tên rõ nhưng giữ nguyên precondition.
5. Tách act và assertion theo contract.
6. Chạy test mới trên cùng code và cùng dữ liệu baseline.
7. So sánh coverage hành vi trước/sau; bảo đảm không bỏ mất nhánh hoặc assertion quan trọng.
8. Chạy suite liên quan để phát hiện test order/shared state.
9. Xóa test cũ chỉ sau khi test mới thay thế đầy đủ contract.

### 13.1. Không đổi assertion chỉ để làm test pass

Khi refactor, không nới expected value, bỏ assertion khó hoặc đổi exception thành warning chỉ để suite xanh. Nếu assertion cũ sai với contract, cần có lý do nghiệp vụ/thiết kế và review riêng.

### 13.2. Giữ mapping từ test cũ sang test mới

Trong PR, ghi test cũ được tách thành những test nào và contract nào được bảo vệ. Mapping giúp reviewer xác nhận không bị mất coverage và giúp tra lịch sử defect.

### 13.3. Kiểm tra failure message sau refactor

Cố tình chạy một case với input sai trong môi trường local/test fixture để xem report có chỉ ra đúng test, parameter, expected và actual không. Không cần đưa test cố tình fail vào suite chính; mục tiêu là review khả năng chẩn đoán của assertion.

## 14. Ví dụ trước và sau khi tách test

Giả sử một test đang kiểm tra chức năng đăng nhập:

```java
@Test
void loginWorks() {
    User user = userService.register(validUser());
    assertTrue(user.active());

    authService.login(user.email(), "correct-password");
    assertTrue(sessionRepository.existsFor(user.id()));

    authService.logout(user.id());
    assertFalse(sessionRepository.existsFor(user.id()));

    assertThrows(
        InvalidCredentialsException.class,
        () -> authService.login(user.email(), "wrong-password")
    );
}
```

Test này kiểm tra ít nhất bốn behavior: đăng ký, login thành công, logout và login thất bại. Có thể tách:

```java
@Test
void registeringValidUserActivatesAccount() {
    User user = userService.register(validUser());

    assertTrue(user.active());
}

@Test
void validCredentialsCreateAnAuthenticatedSession() {
    User user = userFixtures.activeUser();

    Session session = authService.login(user.email(), TEST_PASSWORD);

    assertEquals(user.id(), session.userId());
    assertTrue(session.isAuthenticated());
}

@Test
void logoutRevokesTheActiveSession() {
    User user = userFixtures.activeUser();
    Session session = sessionFixtures.activeSessionFor(user);

    authService.logout(session.id());

    assertFalse(sessionRepository.existsById(session.id()));
}

@Test
void wrongPasswordIsRejectedWithoutCreatingSession() {
    User user = userFixtures.activeUser();

    assertThrows(
        InvalidCredentialsException.class,
        () -> authService.login(user.email(), "wrong-password")
    );

    assertFalse(sessionRepository.existsActiveFor(user.id()));
}
```

Các fixture phải tạo user/session ở trạng thái đã biết. Test login sai kiểm tra cả exception và invariant không có session active vì cả hai cùng thuộc contract “từ chối credential sai mà không tạo phiên”.

## 15. Đọc failure report như một công cụ chẩn đoán

Một test được tổ chức tốt giúp report trả lời nhanh các câu hỏi:

- Tên test có chỉ ra behavior và condition không?
- Parameter/fixture ID nào được dùng?
- Assertion nào fail?
- Expected và actual là gì?
- Failure xảy ra trong Arrange, Act hay Assert?
- Có trace/log/evidence ID để truy vết không?

| Failure report | Khả năng chẩn đoán |
|---|---|
| `testCheckout failed: expected true` | Thấp; không biết điều kiện nào sai. |
| `placingOrderWithExpiredVoucherRejectsVoucher: expected REJECTED but was ACCEPTED` | Cao; biết behavior và sai lệch. |
| `quantity -10 is rejected: expected InvalidQuantityException` | Cao; biết parameter cụ thể. |
| `job job-1842 did not reach COMPLETED within 8s; last state=PROCESSING` | Cao; có object ID, deadline và trạng thái cuối. |

Nếu stack trace chỉ trỏ vào helper assertion chung, cần cân nhắc bổ sung tên behavior hoặc context tại call site để xác định test nào gọi helper.

## 16. Chẩn đoán test khó đọc và failure mơ hồ

| Triệu chứng | Nguyên nhân thường gặp | Cách cải tổ |
|---|---|---|
| Một test fail làm nhiều behavior không chạy | Test chứa nhiều hành động độc lập. | Tách test theo contract. |
| Tên test không cho biết lỗi | Tên chung hoặc chỉ lặp tên method. | Đặt tên theo condition và expected behavior. |
| Failure message chỉ là `expected true` | Assertion boolean tổng quát. | Assert field/enum/value cụ thể và thêm context. |
| Test pass dù response sai | Assertion chỉ kiểm tra non-null hoặc chuỗi con. | Assert schema và field thuộc contract. |
| Exception test pass vì lỗi setup | Lambda bao cả setup và act. | Đặt đúng hành động cần kiểm tra trong `assertThrows`. |
| Test có hàng chục soft failures | Soft assertion dùng cho nhiều behavior. | Tách test; chỉ gom field cùng contract. |
| Helper che mất nguyên nhân | Tên chung, catch exception hoặc assert mơ hồ. | Đặt tên theo hành vi, giữ cause và context. |
| Test phụ thuộc thứ tự | Fixture/shared state hoặc cleanup thiếu. | Tạo fixture riêng, namespace và teardown rõ. |
| Parameterized report khó hiểu | Input không có tên/ý nghĩa. | Display name và case object có nhãn. |
| Refactor làm giảm coverage hành vi | Xóa assertion/test cũ quá sớm. | Mapping test cũ–mới và review contract coverage. |

## 17. Anti-pattern cần tránh

| Anti-pattern | Hệ quả | Cách thay thế |
|---|---|---|
| Một test bao trùm toàn bộ journey dù không cần | Failure có nhiều nguyên nhân và report mơ hồ. | Test nhỏ theo behavior; giữ journey test cho mục tiêu end-to-end. |
| Ép mỗi test chỉ có một assert | Bỏ sót invariant cùng contract hoặc tạo test vụn. | Cho phép nhiều assertion liên quan cùng một kết quả. |
| Assertion chỉ kiểm tra `not null` | Không xác nhận behavior thực sự. | Assert trạng thái, value, code và invariant. |
| Assert `toString()` hoặc substring | Dễ false positive và phụ thuộc format. | Assert field có kiểu dữ liệu. |
| Bắt mọi exception | Che lỗi không đúng loại. | Assert exception cụ thể và error code. |
| Helper tên `verifyEverything()` | Che contract và stack trace. | Helper theo hành vi, giữ assertion rõ. |
| Soft assert toàn bộ workflow | Tạo failure nhiễu sau precondition sai. | Hard assert precondition, soft assert field độc lập. |
| Fixture thực hiện luôn hành vi đang test | Test không còn kiểm tra đúng boundary. | Fixture chỉ tạo trạng thái ban đầu. |
| Test phụ thuộc test khác | Failure theo order và parallel run. | Setup độc lập và data namespace riêng. |
| Xóa test cũ trước khi chứng minh thay thế | Mất coverage hành vi. | Mapping contract và chạy cả bộ sau refactor. |

## 18. Checklist review một thay đổi test code

### Hành vi và cấu trúc

- [ ] Tên test mô tả điều kiện và kết quả mong đợi.
- [ ] Test tập trung vào một behavior/contract có thể giải thích.
- [ ] Arrange, Act và Assert có ranh giới rõ.
- [ ] Setup không thực hiện ngầm hành vi đang kiểm tra.
- [ ] Các hành vi độc lập đã được tách hoặc giải thích vì sao cần giữ cùng scenario.

### Assertion và failure report

- [ ] Assertion kiểm tra đúng field/value/exception theo contract.
- [ ] Expected và actual đủ cụ thể.
- [ ] Assertion message có context hữu ích, không chứa secret.
- [ ] Nhiều assertion trong test cùng xác minh một kết quả.
- [ ] Soft assertion chỉ dùng cho kết quả độc lập, không tiếp tục sau precondition sai.
- [ ] Parameterized case có tên/giá trị dễ nhận diện.

### Helper và fixture

- [ ] Helper có tên nói rõ nó tạo hoặc xác nhận gì.
- [ ] Helper không nuốt exception/failure.
- [ ] Fixture tạo trạng thái ban đầu có thể hiểu và tái sử dụng.
- [ ] Dữ liệu mutable được cô lập theo test.
- [ ] Cleanup không ảnh hưởng test khác.

### Refactor và CI

- [ ] Có baseline trước refactor.
- [ ] Test cũ được ánh xạ sang test mới theo contract.
- [ ] Không bỏ assertion quan trọng để làm suite pass.
- [ ] Test chạy riêng và trong suite liên quan.
- [ ] Failure report đã được kiểm tra về khả năng chẩn đoán.
- [ ] Attempt, test ID và evidence vẫn được lưu theo convention của dự án.

## 19. Duy trì chất lượng test code trong CI/CD

Đặt convention về tên test, cấu trúc AAA, assertion library, fixture factory và error message trong hướng dẫn của nhóm. Dùng review checklist để phát hiện test quá dài, helper chung chung, assertion yếu và setup có nhiều side effect. Khi refactor một suite lớn, chia thay đổi thành nhóm behavior có thể review và giữ mapping tới defect/requirement.

Theo dõi các tín hiệu như thời gian trung bình để xác định root cause sau test failure, tỷ lệ test flaky, số test có tên chung chung, số assertion boolean mơ hồ và số test phụ thuộc thứ tự. Không dùng độ dài test hoặc số assertion làm KPI chất lượng đơn lẻ; chúng chỉ là tín hiệu để review.

Khi test fail trong CI, report cần giữ test display name, parameter, assertion location, expected/actual, run/attempt ID và evidence liên quan. Khi helper hoặc fixture dùng chung thay đổi, chạy các suite tiêu biểu để bảo đảm thông điệp lỗi vẫn rõ và không làm thay đổi precondition.

Một test được cải tổ tốt giúp người đọc hiểu ngay hành vi được bảo vệ và nguyên nhân khi hành vi đó không đạt. Tách đúng contract, giữ assertion cụ thể và dùng helper có chủ đích sẽ làm failure dễ chẩn đoán, giảm thời gian điều tra và giúp test suite tiếp tục phát triển mà không trở thành một khối kịch bản khó bảo trì.

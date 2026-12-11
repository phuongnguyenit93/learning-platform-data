# Nhận diện test dài, assertion mơ hồ và fixture quá lớn

Test code cũng cần được bảo trì như production code. Khi test dài, assertion khó hiểu hoặc fixture dựng quá nhiều trạng thái, người đọc mất thời gian tìm điều kiện quan trọng và khó biết test đang bảo vệ hành vi nào. Những test như vậy thường tốn công sửa mỗi khi sản phẩm thay đổi, dễ che giấu lỗi và có thể tạo cảm giác an toàn giả vì có nhiều dòng code nhưng ít kiểm tra có ý nghĩa.

Ba dấu hiệu thường gặp là test dài chứa nhiều hành động hoặc nhiều kịch bản; assertion mơ hồ không chỉ ra chính xác điều gì phải đúng; và fixture quá lớn chuẩn bị nhiều dependency, dữ liệu hoặc trạng thái mà test không sử dụng. Chúng có thể xuất hiện riêng lẻ hoặc cùng lúc. Một test dài có thể dùng fixture khổng lồ và kết thúc bằng một assertion tổng quát; một fixture lớn cũng có thể khiến test trông ngắn nhưng vẫn khó hiểu.

Nhận diện các mùi này không phải là đếm dòng rồi áp dụng một ngưỡng cứng. Cần xem cấu trúc, ý định, phạm vi hành vi và chi phí hiểu test. Refactor tốt làm rõ điều kiện, hành động và kết quả; giảm phụ thuộc không cần thiết; đồng thời giữ nguyên khả năng phát hiện defect.

## Kết quả học tập

Sau bài học, người học có thể:

- Nhận diện test dài do nhiều hành vi, nhiều giai đoạn hoặc nhiều lý do thất bại.
- Phân biệt độ dài cần thiết của một scenario với độ dài do cấu trúc kém.
- Nhận biết assertion mơ hồ, assertion quá rộng và thông báo lỗi thiếu ngữ cảnh.
- Phân biệt fixture hữu ích với fixture quá lớn hoặc có nhiều side effect.
- Đánh giá mức độ rõ ràng qua arrange, act và assert.
- Chọn kỹ thuật refactor phù hợp như extract helper, parameterized test, builder, factory và custom assertion.
- Giữ dữ liệu test tối thiểu và chỉ dựng dependency mà test thực sự cần.
- Tránh helper tổng quát che giấu ý định hoặc tạo abstraction quá mức.
- Xác minh refactor không làm thay đổi hành vi và sức phát hiện của test.

## 1. Vì sao cần nhận diện mùi mã kiểm thử?

Test suite là tài liệu sống mô tả cách hệ thống được kỳ vọng hoạt động. Khi test dễ đọc, người phát triển có thể dùng nó để hiểu contract, phát hiện regression và thay đổi code an toàn hơn. Khi test khó đọc, mỗi lần sửa sản phẩm đều phải giải mã test trước khi biết nó đang bảo vệ điều gì.

Một test có thể pass thường xuyên nhưng vẫn có chất lượng thấp nếu:

- Nó chỉ kiểm tra một giá trị chung chung, không nói rõ quy tắc nghiệp vụ.
- Setup dựng nhiều service hoặc record nhưng test chỉ dùng một phần nhỏ.
- Nhiều hành động được xâu chuỗi khiến failure ở bước nào cũng khó nhận diện.
- Assertion phụ thuộc toàn bộ object hoặc snapshot lớn, làm lỗi nhỏ tạo ra diff khó đọc.
- Helper có tên chung chung như setupEverything hoặc verifyResult, che giấu hành vi thật.
- Test cần hiểu nhiều file hoặc nhiều fixture mới biết đầu vào và kết quả.

Mùi mã kiểm thử không tự động chứng minh test sai. Một integration test có thể cần nhiều bước setup vì đang xác minh một luồng xuyên service. Một assertion trên toàn bộ response có thể hợp lý nếu contract của endpoint là điều đang được kiểm tra. Cần đánh giá theo mục đích và mức độ rõ ràng.

### 1.1. Test tốt giúp người đọc trả lời nhanh ba câu hỏi

1. **Arrange:** test tạo điều kiện ban đầu nào?
2. **Act:** test thực hiện hành động nào?
3. **Assert:** kết quả nào chứng minh hành vi đúng?

Nếu người đọc không thể trả lời ba câu hỏi này mà không lần theo nhiều helper, test có thể đang che giấu ý định.

### 1.2. Ba mùi thường đi cùng nhau

| Mùi | Dấu hiệu | Chi phí gây ra |
|---|---|---|
| Test dài | Nhiều hành động, nhiều scenario hoặc nhiều nhánh kiểm tra | Khó biết test đang xác minh hành vi nào |
| Assertion mơ hồ | Assert tổng quát, thông báo lỗi không có ngữ cảnh | Khó hiểu điều kiện nào thất bại |
| Fixture quá lớn | Nhiều dependency, dữ liệu và setup không liên quan | Test chậm, coupling cao và khó tái sử dụng an toàn |

Refactor cần xử lý nguyên nhân của sự khó hiểu. Chỉ tách dòng thành helper hoặc giảm số dòng không đảm bảo test tốt hơn.

## 2. Nhận diện test dài

Test dài là test mà người đọc phải giữ quá nhiều chi tiết trong đầu để hiểu một hành vi. Độ dài có thể đến từ nhiều loại công việc: setup, thao tác, kiểm tra, cleanup, xử lý nhiều scenario hoặc logic điều khiển.

### 2.1. Dấu hiệu cấu trúc

Quan sát các dấu hiệu:

- Có nhiều hơn một hành động nghiệp vụ chính.
- Một test kiểm tra nhiều kết quả độc lập.
- Có nhiều nhánh if/else hoặc vòng lặp để tạo và xác minh dữ liệu.
- Setup, act và assert đan xen.
- Cùng một test chứa nhiều trạng thái trước/sau khác nhau.
- Có nhiều assertion không cùng bảo vệ một quy tắc.
- Phần setup dài hơn nhiều so với phần hành động và kiểm tra, nhưng không có lý do rõ ràng.
- Một test cần nhiều comment để giải thích trình tự.

### 2.2. Nhiều hành động trong một test

Ví dụ test sau tạo khách hàng, tạo đơn, thanh toán, hủy đơn và kiểm tra hoàn tiền:

~~~java
@Test
void orderLifecycleWorks() {
    Customer customer = customerRepository.save(
        new Customer("linh@example.test")
    );

    Product product = productRepository.save(
        new Product("Keyboard", 1200)
    );

    Order order = orderService.create(customer.getId(), product.getId());
    paymentService.pay(order.getId(), "test-card");
    assertEquals(OrderStatus.PAID, orderService.get(order.getId()).status());

    orderService.cancel(order.getId());
    assertEquals(OrderStatus.CANCELLED, orderService.get(order.getId()).status());
    assertEquals(RefundStatus.COMPLETED,
        refundService.getForOrder(order.getId()).status());
}
~~~

Test này có thể hợp lệ nếu mục tiêu là xác minh toàn bộ vòng đời đơn hàng. Nhưng nếu mục tiêu chỉ là kiểm tra thanh toán thành công, phần hủy và hoàn tiền làm test dài hơn và khiến failure có nhiều nguyên nhân.

Trước khi tách, hãy xác định mục tiêu:

- Nếu cần kiểm tra toàn bộ lifecycle, giữ scenario nhưng đặt tên rõ và tách các bước bằng helper có ý nghĩa.
- Nếu cần kiểm tra từng quy tắc độc lập, tách thành test tạo đơn, thanh toán, hủy và hoàn tiền; mỗi test có setup tối thiểu.
- Nếu cần kiểm tra tương tác xuyên bước, giữ một integration scenario riêng, không dùng nó thay cho các test nhỏ hơn.

### 2.3. Nhiều lý do thất bại

Một test nên có một lý do chính khiến nó fail. Điều này không có nghĩa chỉ được có một assertion. Nhiều assertion có thể cùng xác minh một contract, ví dụ response status, order ID và trạng thái đơn hàng sau khi tạo.

Test trở nên khó chẩn đoán khi một phần đầu kiểm tra tạo khách hàng, phần giữa kiểm tra thanh toán, phần cuối kiểm tra email và báo cáo tồn kho. Nếu email fail, người đọc phải xác định đó là lỗi của luồng thanh toán hay một hành vi phụ.

### 2.4. Nhiều nhánh điều khiển

Test có logic riêng như chọn dữ liệu theo điều kiện, lặp qua nhiều loại trạng thái rồi tự quyết định expected result có thể đang tái hiện logic production trong test. Khi test chứa cùng thuật toán với code được kiểm tra, hai bên có thể cùng sai theo một cách.

Thay vì viết một vòng lặp phức tạp, dùng parameterized test cho các input độc lập hoặc tạo test riêng cho các nhánh có ý nghĩa khác nhau.

### 2.5. Độ dài không phải tiêu chí duy nhất

Một test 80 dòng có thể rõ ràng nếu nó là một scenario tích hợp cần nhiều bước và có tên helper tốt. Một test 12 dòng vẫn có thể khó hiểu nếu mỗi dòng gọi một helper mơ hồ. Hãy đánh giá số ý tưởng, số lý do thất bại, độ sâu điều hướng và mức độ cần biết implementation detail.

## 3. Nhận diện assertion mơ hồ

Assertion là nơi test diễn đạt điều gì phải đúng. Assertion mơ hồ làm người đọc không biết kỳ vọng nào đang được kiểm tra hoặc vì sao kết quả hiện tại sai.

### 3.1. Assertion boolean thiếu ngữ cảnh

Ví dụ:

~~~java
assertTrue(result);
assertFalse(response.isEmpty());
assertNotNull(value);
~~~

Những assertion này có thể đúng về kỹ thuật nhưng không diễn đạt ý nghĩa nghiệp vụ. Nếu test fail, người đọc phải tìm ngược lại xem result, response hay value đại diện cho điều gì.

Nên diễn đạt điều kiện cụ thể:

~~~java
assertTrue(order.isEligibleForShipment(),
    "A paid order with available stock should be eligible for shipment");
~~~

Nếu thư viện assertion hỗ trợ, dùng assertion có tên thuộc tính và expected/actual rõ ràng.

### 3.2. Assert trên object lớn

Ví dụ:

~~~java
assertEquals(expectedOrder, actualOrder);
~~~

So sánh toàn bộ object có thể phù hợp nếu equality là contract cần kiểm tra. Nhưng với entity có ID sinh tự động, timestamp, audit field hoặc thuộc tính không liên quan, diff có thể dài và làm test nhạy với chi tiết không cần thiết.

Nếu test chỉ quan tâm trạng thái và tổng tiền, assert hai thuộc tính đó:

~~~java
assertThat(actualOrder.status()).isEqualTo(OrderStatus.CONFIRMED);
assertThat(actualOrder.total()).isEqualByComparingTo("1200.00");
~~~

Nếu toàn bộ response là API contract, dùng recursive comparison hoặc contract assertion có thông báo diff rõ thay vì bỏ kiểm tra những field quan trọng.

### 3.3. Assertion nhiều điều kiện trong một biểu thức

Ví dụ:

~~~java
assertTrue(order != null && order.isPaid() && order.total() > 0);
~~~

Khi fail, không biết điều kiện nào sai. Chia thành các assertion có tên:

~~~java
assertThat(order).as("created order").isNotNull();
assertThat(order.status()).isEqualTo(OrderStatus.PAID);
assertThat(order.total()).isPositive();
~~~

Không cần tách mọi toán tử boolean thành assertion riêng nếu chúng tạo thành một điều kiện logic duy nhất. Nhưng failure message phải chỉ rõ điều kiện quan trọng.

### 3.4. Assertion không có expected rõ ràng

Các test kiểu “không ném exception”, “không null” hoặc “list không rỗng” có thể chỉ kiểm tra một phần rất nhỏ của hành vi. Hỏi xem test cần bảo vệ contract nào:

- Danh sách không rỗng vì phải có ít nhất một sản phẩm đủ điều kiện?
- Response không null vì endpoint phải trả body?
- Không có exception vì thao tác phải thành công, hay vì exception cụ thể phải được chuyển thành lỗi nghiệp vụ?

Chuyển điều kiện kỹ thuật thành expected nghiệp vụ khi phù hợp.

### 3.5. Assertion dựa trên message hoặc implementation detail

So sánh nguyên văn exception message có thể dễ vỡ nếu wording, locale hoặc thư viện thay đổi. Nếu message là contract công khai, kiểm tra nó rõ ràng. Nếu không, ưu tiên exception type, error code hoặc structured error field.

Tương tự, tránh assert vào thứ tự collection nếu API không cam kết thứ tự, CSS class nội bộ hoặc tên thread không thuộc contract.

### 3.6. Assertion lặp lại và copy-paste

Nếu nhiều test lặp lại cùng một nhóm assertion, có thể tạo custom assertion có tên diễn đạt quy tắc:

~~~java
assertThatOrderIsReadyForShipment(order);
~~~

Custom assertion cần cho biết field nào fail và expected/actual là gì. Tránh tạo helper kiểu assertEverything khi người đọc không thể biết helper kiểm tra những gì.

## 4. Nhận diện fixture quá lớn

Fixture là dữ liệu và tài nguyên chuẩn bị cho test: object, record database, mock, container, browser, file, service hoặc cấu hình. Fixture tốt làm test tập trung vào hành vi. Fixture quá lớn tạo nhiều trạng thái không cần thiết và làm test phụ thuộc vào nhiều thành phần.

### 4.1. Dấu hiệu fixture quá lớn

- Test chỉ cần một đối tượng nhưng fixture dựng cả graph nhiều entity.
- Nhiều dependency được khởi tạo dù test không gọi đến.
- Setup gọi nhiều service hoặc repository không liên quan.
- Dữ liệu mặc định có nhiều thuộc tính ngẫu nhiên, khó nhìn thấy giá trị quan trọng.
- Fixture tự ghi database, gửi message hoặc gọi API khi chỉ được yêu cầu tạo object.
- Một thay đổi nhỏ ở model buộc sửa nhiều test không liên quan.
- Người đọc phải mở nhiều file để biết object thực tế có giá trị gì.
- Fixture có nhiều flag boolean để chọn hành vi, ví dụ createOrder(true, false, true).
- Setup và teardown có side effect khó dự đoán.

### 4.2. Fixture dựng quá nhiều dependency

Ví dụ test chỉ kiểm tra phép tính thuế nhưng fixture khởi tạo cả application context, database, message broker và HTTP client. Nếu logic thuế là hàm thuần hoặc service có dependency nhỏ, fixture đó làm test chậm và khó phân biệt lỗi tính toán với lỗi hạ tầng.

Chọn mức fixture theo hành vi:

- Unit test: object và collaborator tối thiểu.
- Integration test: các thành phần thật cần thiết cho ranh giới tích hợp.
- End-to-end test: hệ thống gần thực tế, nhưng số lượng nên có mục đích rõ.

Không thay dependency thật bằng mock một cách máy móc. Nếu test đang xác minh transaction hoặc serialization, cần giữ thành phần thật ở đúng ranh giới.

### 4.3. Fixture có side effect ẩn

Một hàm tên createCustomer có thể chỉ tạo object trong bộ nhớ hoặc có thể ghi database, gọi API và gửi email. Nếu side effect không rõ, test khó biết trạng thái nào đã được tạo.

Đặt tên theo hành vi:

- buildCustomer: tạo object, không lưu.
- persistCustomer: lưu vào repository.
- registerCustomer: gọi luồng nghiệp vụ đăng ký.

Tên cần phản ánh contract thật của helper. Không dùng naming convention nếu helper không tuân theo nó.

### 4.4. Fixture có quá nhiều tham số

Ví dụ:

~~~java
createOrder(true, false, true, false, 3);
~~~

Các boolean và số nguyên không cho biết test đang tạo trạng thái gì. Thay bằng builder có tên field:

~~~java
Order order = anOrder()
    .withStatus(OrderStatus.PAID)
    .withAvailableStock(3)
    .withShippingAddress(validAddress())
    .build();
~~~

Builder nên có default hợp lệ và chỉ yêu cầu test chỉ định những giá trị quan trọng đối với scenario. Đừng tạo một builder có hàng chục option hiếm dùng; có thể chia thành fixture chuyên biệt theo domain.

## 5. Dùng Arrange–Act–Assert để đánh giá cấu trúc

Arrange–Act–Assert (AAA) là cách tổ chức test theo ba phần: chuẩn bị, thực hiện và xác minh. Đây là công cụ đọc cấu trúc, không phải quy tắc bắt buộc phải có comment cho mọi test.

~~~java
@Test
void confirmsPaidOrderWhenPaymentSucceeds() {
    // Arrange
    Order order = anOrder().withStatus(OrderStatus.PENDING).build();
    when(paymentGateway.charge(order.total())).thenReturn(PaymentResult.approved());

    // Act
    OrderResult result = orderService.confirmPayment(order);

    // Assert
    assertThat(result.status()).isEqualTo(OrderStatus.PAID);
}
~~~

Người đọc thấy được trạng thái đầu vào, hành động và kết quả. Nếu phần arrange quá dài, xem xét fixture hoặc builder. Nếu act có nhiều hành động nghiệp vụ độc lập, xem xét tách test hoặc mô hình hóa scenario. Nếu assert chỉ là một boolean tổng quát, làm rõ expected.

### 5.1. Một hành động chính, nhiều assertion liên quan

Một test có thể có nhiều assertion nếu chúng cùng kiểm tra một kết quả. Ví dụ sau khi tạo đơn hàng, có thể kiểm tra status, total và order ID. Đây vẫn là một hành động chính.

Không tách test chỉ để mỗi test có đúng một assertion. Việc tách có thể làm setup lặp lại và khiến các test không còn mô tả cùng một contract. Hãy tách khi các assertion thuộc những hành vi hoặc lý do thất bại độc lập.

### 5.2. Khi nào cần tách test?

Tách khi:

- Một test xác minh nhiều scenario khác nhau.
- Mỗi phần có điều kiện đầu vào hoặc expected riêng.
- Failure ở phần sau không liên quan đến mục tiêu phần trước.
- Test cần nhiều nhánh để quyết định expected.
- Một phần có thể kiểm tra độc lập ở tầng thấp hơn.

Giữ cùng một test khi:

- Các bước là một workflow không thể tách về mặt nghiệp vụ.
- Kết quả bước trước là đầu vào bắt buộc của bước sau.
- Mục tiêu là xác minh integration flow xuyên suốt.

### 5.3. Dùng tên test diễn đạt hành vi

Tên test tốt thường nêu điều kiện và kết quả:

- confirmsPaidOrderWhenPaymentIsApproved
- rejectsShipmentWhenStockIsUnavailable
- returnsConflictWhenVersionIsStale
- doesNotCreateDuplicatePaymentForRepeatedRequest

Tránh tên chung như testOrder, testSuccess hoặc testScenario1.

## 6. Refactor test dài

Refactor test dài bắt đầu bằng việc tách ý định, không phải tách từng nhóm dòng một cách cơ học.

### 6.1. Extract helper có tên theo domain

Trước:

~~~java
@Test
void rejectsShipmentWhenStockIsUnavailable() {
    Customer customer = customerRepository.save(
        new Customer("mai@example.test")
    );
    Product product = productRepository.save(
        new Product("Monitor", 5000, 0)
    );
    Order order = orderRepository.save(
        new Order(customer.getId(), product.getId(), 1, OrderStatus.PAID)
    );

    ShipmentResult result = shipmentService.ship(order.getId());

    assertEquals(ShipmentStatus.REJECTED, result.status());
    assertEquals("INSUFFICIENT_STOCK", result.errorCode());
    assertEquals(OrderStatus.PAID,
        orderRepository.findById(order.getId()).orElseThrow().getStatus());
}
~~~

Sau:

~~~java
@Test
void rejectsShipmentWhenStockIsUnavailable() {
    Order paidOrder = aPaidOrderWithStock(0);

    ShipmentResult result = shipmentService.ship(paidOrder.getId());

    assertThat(result.status()).isEqualTo(ShipmentStatus.REJECTED);
    assertThat(result.errorCode()).isEqualTo("INSUFFICIENT_STOCK");
    assertThat(orderRepository.findById(paidOrder.getId()).orElseThrow().getStatus())
        .isEqualTo(OrderStatus.PAID);
}
~~~

Helper aPaidOrderWithStock(0) cần thể hiện rõ các default quan trọng và chỉ lưu dữ liệu cần cho scenario. Nếu helper tự tạo nhiều thứ không nhìn thấy, cần cung cấp một builder hoặc tên mô tả rõ hơn.

### 6.2. Tách scenario bằng parameterized test

Khi nhiều test khác nhau ở input và expected nhưng cùng hành vi, dùng parameterized test:

~~~java
@ParameterizedTest
@CsvSource({
    "0, REJECTED",
    "1, ACCEPTED",
    "5, ACCEPTED"
})
void shipmentDecisionDependsOnAvailableStock(
    int availableStock,
    ShipmentStatus expected
) {
    Order order = aPaidOrderWithStock(availableStock);

    ShipmentResult result = shipmentService.ship(order.getId());

    assertThat(result.status()).isEqualTo(expected);
}
~~~

Mỗi dòng dữ liệu phải có ý nghĩa dễ hiểu. Nếu input phức tạp hoặc có nhiều field, dùng MethodSource hoặc ArgumentsProvider với record có tên field thay vì một bảng CSV khó đọc.

### 6.3. Tách workflow thành test scenario

Nếu một test dài là một workflow thật sự, dùng helper có tên theo bước nghiệp vụ:

~~~java
Order order = customerPlacesOrder();
paymentIsApprovedFor(order);
shipmentIsCreatedFor(order);
assertOrderIsReadyForDelivery(order);
~~~

Các helper nên giữ abstraction nhất quán. Không trộn helper cấp thấp như repository.save với helper cấp nghiệp vụ như customerPlacesOrder trong cùng một test nếu làm người đọc khó theo dõi.

### 6.4. Tránh helper chỉ chuyển chỗ phức tạp

Extract method không tự động làm test dễ đọc. Một helper dài 40 dòng với tên prepareData chỉ chuyển vấn đề sang file khác. Helper tốt có tên nói rõ mục đích, đầu vào tối thiểu, side effect rõ và có thể hiểu mà không phải đọc implementation trong mọi lần sử dụng.

## 7. Refactor assertion mơ hồ

Mục tiêu là làm expected và actual rõ ràng, đồng thời giữ assertion ở đúng contract.

### 7.1. Dùng assertion theo domain

Trước:

~~~java
assertTrue(response.getStatusCode() == 201);
assertTrue(response.getBody() != null);
assertTrue(response.getBody().getStatus().equals("PAID"));
~~~

Sau:

~~~java
assertThat(response.getStatusCode()).isEqualTo(201);
assertThat(response.getBody()).isNotNull();
assertThat(response.getBody().getStatus()).isEqualTo("PAID");
~~~

Nếu có helper domain:

~~~java
assertThat(response).isCreated();
assertThat(response).containsPaidOrder();
~~~

Helper domain chỉ hữu ích khi nó cung cấp message rõ và không che các field cần thiết.

### 7.2. Thêm mô tả cho assertion

Thông điệp tốt cho biết đối tượng hoặc điều kiện đang được kiểm tra:

~~~java
assertThat(order.total())
    .as("total for an order with one monitor")
    .isEqualByComparingTo("5000.00");
~~~

Không cần lặp lại nguyên expected trong message nếu framework đã hiển thị expected/actual. Thêm ngữ cảnh mà framework không biết.

### 7.3. Assert exception theo loại và contract

Thay vì bắt Exception tổng quát:

~~~java
assertThrows(Exception.class, () -> paymentService.pay(orderId));
~~~

Kiểm tra loại exception và thông tin nghiệp vụ:

~~~java
PaymentRejectedException error = assertThrows(
    PaymentRejectedException.class,
    () -> paymentService.pay(orderId)
);

assertThat(error.code()).isEqualTo("CARD_DECLINED");
~~~

Nếu exception message là một phần contract công khai, kiểm tra message; nếu không, ưu tiên type/code ổn định.

### 7.4. Kiểm tra collection rõ ràng

Thay vì chỉ kiểm tra list không rỗng, nêu điều kiện:

~~~java
assertThat(results)
    .extracting(SearchResult::productId)
    .containsExactly(expectedProductId);
~~~

Nếu thứ tự không phải contract:

~~~java
assertThat(results)
    .extracting(SearchResult::productId)
    .containsExactlyInAnyOrder(expectedProductId, anotherProductId);
~~~

Không dùng containsExactlyInAnyOrder nếu thứ tự có ý nghĩa nghiệp vụ. Assertion phải phản ánh contract, không làm lỏng kiểm tra chỉ để test pass.

## 8. Refactor fixture quá lớn

Fixture nên tạo trạng thái tối thiểu, dễ đọc và có thể điều chỉnh theo scenario.

### 8.1. Builder với default hợp lệ

~~~java
final class OrderBuilder {
    private OrderStatus status = OrderStatus.PENDING;
    private BigDecimal total = new BigDecimal("100.00");
    private int itemCount = 1;

    OrderBuilder withStatus(OrderStatus value) {
        this.status = value;
        return this;
    }

    OrderBuilder withTotal(String value) {
        this.total = new BigDecimal(value);
        return this;
    }

    OrderBuilder withItemCount(int value) {
        this.itemCount = value;
        return this;
    }

    Order build() {
        return new Order(status, total, itemCount);
    }
}

OrderBuilder anOrder() {
    return new OrderBuilder();
}
~~~

Builder giúp test chỉ khai báo khác biệt quan trọng. Default phải là trạng thái hợp lệ và được tài liệu hóa. Không nên để builder mặc định tạo một trạng thái bất hợp lệ mà test không biết.

### 8.2. Builder và Object Mother

Builder phù hợp khi test cần tùy chỉnh nhiều thuộc tính. Object Mother phù hợp khi có một số trạng thái domain thường dùng, ví dụ aPaidOrder hoặc anExpiredSubscription.

Có thể kết hợp:

~~~java
Order order = anOrder()
    .withStatus(OrderStatus.PAID)
    .withCustomer(aVerifiedCustomer())
    .build();
~~~

Trong ví dụ builder đầy đủ, cần khai báo field customer và phương thức withCustomer tương ứng; đoạn trên minh họa cách gọi API sau khi builder đã cung cấp các thuộc tính domain mà test cần.

Không tạo quá nhiều factory tên gần giống nhau cho mọi tổ hợp. Hãy tạo các trạng thái có ý nghĩa nghiệp vụ và để builder xử lý biến thể.

### 8.3. Fixture thuần và fixture có persistence

Phân biệt helper chỉ tạo object với helper ghi vào hệ thống:

~~~java
Order draftOrder() {
    return anOrder().withStatus(OrderStatus.DRAFT).build();
}

Order persistedPaidOrder() {
    Order order = anOrder().withStatus(OrderStatus.PAID).build();
    return orderRepository.save(order);
}
~~~

Tên giúp người đọc biết helper có side effect hay không. Nếu helper gọi nhiều repository hoặc service, hãy cân nhắc tách factory thuần và bước persist rõ ràng.

### 8.4. Chỉ dựng dependency cần thiết

Với unit test, dùng mock/fake cho collaborator ngoài phạm vi cần xác minh. Với integration test, khởi tạo các thành phần thật thuộc ranh giới đang kiểm tra. Không dựng cả application context nếu chỉ cần một class thuần.

Ngược lại, đừng mock database trong test có mục tiêu kiểm tra transaction hoặc query mapping. Fixture nhỏ không có nghĩa là luôn dùng mock; nó có nghĩa là chỉ dùng đúng thành phần cần thiết.

### 8.5. Tránh fixture toàn cục có thể thay đổi

Fixture dùng chung giữa test có thể bị mutate và gây phụ thuộc thứ tự. Tạo instance mới cho mỗi test hoặc mỗi invocation khi state có thể thay đổi. Chỉ chia sẻ object bất biến và tài nguyên an toàn khi framework bảo đảm lifecycle.

### 8.6. Cleanup có ownership rõ

Fixture tạo tài nguyên cần sở hữu cleanup tương ứng: database record, temporary file, container, browser, executor hoặc message subscription. Cleanup phải chạy khi test fail và không được xóa tài nguyên của test khác.

## 9. Khi nào nên tạo custom assertion hoặc fixture API?

Tạo abstraction khi nó làm domain intent rõ hơn và giảm lặp lại có ý nghĩa. Không tạo abstraction chỉ vì hai đoạn code có vài dòng giống nhau.

### 9.1. Custom assertion phù hợp khi

- Một quy tắc domain được kiểm tra ở nhiều test.
- Failure message cần hiển thị nhiều field liên quan.
- Cách so sánh phức tạp nhưng ổn định.
- Assertion có tên ngắn, rõ và phản ánh contract.

Ví dụ:

~~~java
assertThat(payment).isApprovedFor(order);
~~~

Message khi fail nên nêu order ID, payment status và expected relationship. Không nên in dữ liệu nhạy cảm.

### 9.2. Fixture API phù hợp khi

- Một trạng thái domain được dùng lặp lại.
- Setup có nhiều chi tiết kỹ thuật nhưng một ý nghĩa nghiệp vụ.
- Side effect và ownership có thể được diễn đạt rõ.
- Thay đổi schema có thể được cô lập trong builder/factory.

### 9.3. Khi không nên trừu tượng hóa

- Đoạn code chỉ xuất hiện một lần và đã dễ hiểu.
- Helper cần nhiều tham số boolean để điều khiển.
- Tên helper quá chung chung.
- Helper che mất hành động hoặc side effect quan trọng.
- Abstraction phải có nhiều nhánh để phục vụ các test không liên quan.

Một ít lặp lại có chủ đích đôi khi dễ đọc và dễ sửa hơn một framework fixture phức tạp.

## 10. Phân biệt refactor với thay đổi hành vi test

Refactor test cần giữ nguyên ý nghĩa kiểm tra. Khi sửa assertion hoặc fixture, có nguy cơ vô tình làm test yếu đi.

### 10.1. Trước khi sửa

- Chạy test hiện tại và lưu kết quả.
- Xác định expected behavior và defect mà test cần phát hiện.
- Ghi nhận dữ liệu, dependency và side effect.
- Kiểm tra test có đang fail vì lỗi thật hay không.

### 10.2. Trong khi sửa

- Thay đổi từng nhóm cấu trúc nhỏ.
- Giữ nguyên input và expected.
- Không xóa assertion chỉ vì nó khó đọc.
- Không đổi test từ integration sang mock nếu làm mất ranh giới cần kiểm tra.
- Không nới điều kiện để test pass.
- Đảm bảo helper không thay đổi thứ tự hoặc số lần gọi dependency.

### 10.3. Sau khi sửa

- Chạy test được refactor.
- Chạy test lân cận có dùng chung fixture/helper.
- So sánh kết quả và side effect quan trọng.
- Kiểm tra failure message bằng cách cố ý tạo expected sai trong môi trường local nếu cần.
- Với regression quan trọng, xác minh test vẫn fail khi defect được mô phỏng.

### 10.4. Mutation testing có chọn lọc

Mutation testing có thể kiểm tra assertion có khả năng phát hiện thay đổi sai hay không. Ví dụ, đổi điều kiện status hoặc bỏ một nhánh xử lý trong môi trường kiểm thử để xác minh test thất bại.

Không cần chạy mutation testing cho mọi test. Dùng có mục tiêu cho assertion quan trọng, test bảo vệ invariant và các trường hợp từng bị làm yếu trong refactor.

## 11. Ví dụ refactor hoàn chỉnh

Giả sử test xác minh khách hàng không thể thanh toán đơn đã hết hạn. Bản đầu chứa setup dài, fixture tạo nhiều dependency và assertion tổng quát.

### 11.1. Trước refactor

~~~java
@Test
void testPayment() {
    Customer customer = new Customer();
    customer.setName("An");
    customer.setEmail("an@example.test");
    customer.setVerified(true);
    customerRepository.save(customer);

    Product product = new Product();
    product.setName("Desk");
    product.setPrice(new BigDecimal("250.00"));
    product.setStock(10);
    productRepository.save(product);

    Order order = new Order();
    order.setCustomerId(customer.getId());
    order.setProductId(product.getId());
    order.setStatus(OrderStatus.EXPIRED);
    order.setTotal(new BigDecimal("250.00"));
    orderRepository.save(order);

    PaymentRequest request = new PaymentRequest();
    request.setOrderId(order.getId());
    request.setPaymentToken("test-payment-token");

    PaymentResult result = paymentService.pay(request);

    assertTrue(result != null && !result.isApproved()
        && result.getErrorCode() != null);
}
~~~

Vấn đề:

- Tên test không nói rõ điều kiện hoặc expected.
- Setup thủ công lặp lại và chứa dữ liệu không cần thiết.
- Request được dựng thủ công dù có thể dùng factory dữ liệu thanh toán test.
- Assertion chỉ kiểm tra result không null, không approved và có error code; không xác minh code cụ thể.
- Người đọc không biết trạng thái đơn hết hạn là nguyên nhân bị từ chối hay chỉ là dữ liệu ngẫu nhiên.

### 11.2. Sau refactor

~~~java
@Test
void rejectsPaymentForExpiredOrder() {
    Order expiredOrder = orderRepository.save(anOrder()
        .withStatus(OrderStatus.EXPIRED)
        .withTotal("250.00")
        .build());

    PaymentResult result = paymentService.pay(
        aPaymentRequestFor(expiredOrder)
    );

    assertThat(result.isApproved()).isFalse();
    assertThat(result.errorCode()).isEqualTo("ORDER_EXPIRED");
}
~~~

Bản mới cho thấy rõ điều kiện, hành động và expected. Builder chỉ tạo object; lệnh repository.save thể hiện rõ thời điểm persist. Request factory dùng token test được kiểm soát. Nếu payment service có side effect hoặc cần xác minh không phát sinh charge, bổ sung assertion về gateway invocation hoặc payment record theo contract.

### 11.3. Xác minh sau refactor

- Kiểm tra builder không tạo thêm dependency không cần thiết.
- Xác minh order được persist đúng một lần và ở trạng thái EXPIRED.
- Xác minh payment service từ chối với error code ORDER_EXPIRED.
- Xác minh gateway không thực hiện charge nếu contract yêu cầu.
- Chạy các test khác dùng persistedPaidOrder hoặc builder chung để phát hiện thay đổi default ngoài ý muốn.

## 12. Những sai lầm thường gặp khi refactor test

- **Chỉ đếm dòng:** test ngắn hơn chưa chắc rõ hơn.
- **Tách mọi assertion thành test riêng:** tạo setup lặp và làm mất bối cảnh chung.
- **Extract helper quá chung:** prepareData hoặc verifyResult che giấu ý định.
- **Builder có quá nhiều option:** tạo một API fixture khó hiểu hơn constructor ban đầu.
- **Fixture mặc định quá nhiều state:** test vô tình phụ thuộc vào dữ liệu không khai báo.
- **Dùng mock cho mọi thứ:** có thể bỏ qua transaction, serialization hoặc integration behavior.
- **So sánh toàn bộ object một cách máy móc:** test nhạy với field không liên quan.
- **Nới assertion để hết fail:** làm mất khả năng phát hiện defect.
- **Dùng sleep thay cho wait condition:** che vấn đề đồng bộ và làm test chậm.
- **Helper có side effect ẩn:** người đọc không biết dữ liệu nào đã được ghi.
- **Shared fixture bị mutate:** tạo coupling giữa test.
- **Cleanup xóa quá rộng:** ảnh hưởng worker hoặc test khác.
- **Refactor nhiều test cùng lúc:** khó xác định thay đổi nào làm suite fail.
- **Không chạy test dùng chung helper:** lỗi có thể lan sang nhiều suite.
- **Không kiểm tra sức phát hiện:** test có thể pass ngay cả khi defect cũ quay lại.

## Checklist nhận diện và refactor

- [ ] Test có tên mô tả điều kiện và kết quả.
- [ ] Người đọc nhận diện được Arrange, Act và Assert.
- [ ] Test có một mục tiêu chính hoặc một workflow được xác định rõ.
- [ ] Nhiều hành động độc lập đã được tách hoặc giải thích.
- [ ] Nhánh điều khiển trong test không lặp lại logic production.
- [ ] Assertion nêu expected cụ thể và failure message có ngữ cảnh.
- [ ] Assertion chỉ kiểm tra thuộc tính thuộc contract của scenario.
- [ ] Fixture chỉ tạo dependency và dữ liệu cần thiết.
- [ ] Helper có tên thể hiện side effect và ý nghĩa nghiệp vụ.
- [ ] Builder có default hợp lệ và không có quá nhiều flag mơ hồ.
- [ ] Test không phụ thuộc shared mutable fixture ngoài chủ đích.
- [ ] Cleanup có ownership và chạy khi fail.
- [ ] Refactor giữ nguyên input, expected behavior và sức phát hiện.
- [ ] Test được refactor và các test dùng chung helper đều chạy lại.
- [ ] Regression quan trọng vẫn fail khi defect được mô phỏng.

## Kết luận

Test dài, assertion mơ hồ và fixture quá lớn đều làm tăng chi phí hiểu và bảo trì test suite. Hãy nhận diện chúng qua số lượng ý tưởng, lý do thất bại, độ rõ của expected và lượng trạng thái không cần thiết thay vì chỉ đếm dòng. Dùng AAA để làm rõ cấu trúc, helper theo domain để tách hành vi, assertion có expected cụ thể và fixture tối thiểu có ownership rõ. Sau refactor, xác minh test vẫn bảo vệ đúng contract và vẫn phát hiện defect cũ. Mục tiêu là test dễ đọc, có lý do fail rõ ràng và đủ sức bảo vệ hành vi sản phẩm.

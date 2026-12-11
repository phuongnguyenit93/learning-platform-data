# Cải thiện assertion để thông báo chênh lệch hữu ích

Khi một test thất bại, thông báo assertion là điểm bắt đầu của việc điều tra. Một thông báo như “expected true but was false” chỉ cho biết điều kiện boolean không đạt; người đọc vẫn phải lần ngược qua test, helper và log để tìm xem đối tượng nào sai, giá trị nào được mong đợi và điều kiện nghiệp vụ nào bị vi phạm. Một assertion tốt cần làm rõ expected, actual và ngữ cảnh đủ để người đọc hiểu chênh lệch ngay tại nơi test thất bại.

Cải thiện assertion không có nghĩa là thêm thật nhiều câu chữ vào mọi thông báo. Hãy chọn phép so sánh phù hợp với kiểu dữ liệu, để framework trình bày diff có cấu trúc, thêm mô tả domain khi cần và giữ nguyên contract đang được kiểm tra. Với collection, object, JSON, số thập phân hoặc thời gian, một phép so sánh chuyên biệt thường hữu ích hơn việc chuyển mọi thứ thành chuỗi rồi so sánh.

Bài học này trình bày cách thiết kế assertion có tính chẩn đoán cao bằng JUnit Jupiter và AssertJ, cách xử lý nhiều assertion liên quan, xây dựng custom assertion, tránh thông báo gây nhiễu và bảo vệ dữ liệu nhạy cảm trong failure output.

Các đoạn code bên dưới lược bỏ package và import để tập trung vào cách dùng assertion; cần thêm static import tương ứng của JUnit, AssertJ, Awaitility hoặc JsonUnit trong dự án thực tế.

## Kết quả học tập

Sau bài học, người học có thể:

- Giải thích vai trò của expected, actual và context trong một assertion.
- Chọn assertion theo kiểu dữ liệu để framework hiển thị diff dễ hiểu.
- Viết thông báo có tên domain, ID và trạng thái liên quan mà không lộ dữ liệu nhạy cảm.
- Cải thiện assertion cho primitive, string, object, collection, map và JSON.
- So sánh số thực, BigDecimal và thời gian theo đúng contract.
- Dùng JUnit assertAll và AssertJ SoftAssertions cho các điều kiện độc lập.
- Viết custom assertion có failure message rõ ràng.
- Tránh assertion boolean mơ hồ, so sánh chuỗi tự ghép và message lặp lại expected/actual.
- Kiểm tra chất lượng failure message bằng cách chủ động tạo một failure có kiểm soát.

## 1. Một assertion hữu ích cần cho biết điều gì?

Một assertion thường có ba thành phần:

1. **Expected:** giá trị hoặc điều kiện được mong đợi theo contract.
2. **Actual:** giá trị thực tế lấy từ hệ thống hoặc kết quả thực thi.
3. **Context:** thông tin giúp định vị đối tượng và điều kiện đang được kiểm tra.

Ví dụ:

~~~java
assertEquals(OrderStatus.PAID, order.status());
~~~

Assertion này có expected và actual, nhưng chưa cho biết đơn hàng nào đang được kiểm tra. Khi suite có nhiều đơn hàng, thêm context sẽ giúp xác định failure:

~~~java
assertEquals(
    OrderStatus.PAID,
    order.status(),
    () -> "Order " + order.id() + " should be paid after an approved payment"
);
~~~

JUnit chỉ đánh giá message supplier khi assertion thất bại, nhờ đó tránh tạo chuỗi message không cần thiết ở lần pass.

Với AssertJ:

~~~java
assertThat(order.status())
    .as("status of order %s after approved payment", order.id())
    .isEqualTo(OrderStatus.PAID);
~~~

AssertJ thường tự trình bày expected và actual. Phần as(...) bổ sung ngữ cảnh mà phép so sánh không tự biết.

### 1.1. Expected và actual phải đúng chiều

JUnit assertEquals nhận expected trước, actual sau:

~~~java
assertEquals(expectedStatus, actualStatus);
~~~

Nếu đảo hai đối số, test vẫn có thể fail nhưng message khiến người đọc hiểu sai điều kiện. Giữ quy ước nhất quán và dùng tên biến expected.../actual... khi biểu thức phức tạp.

### 1.2. Context nên giúp định vị failure

Context hữu ích thường gồm:

- Entity hoặc request ID.
- Test scenario hoặc trạng thái đầu vào.
- Tên field/thuộc tính đang được kiểm tra.
- Điều kiện nghiệp vụ có liên quan.
- Index hoặc key của phần tử khi so sánh cấu trúc.

Không cần nhúng toàn bộ fixture hoặc object vào message. Thông tin dư thừa làm output dài, khó đọc và có thể lộ dữ liệu nhạy cảm.

### 1.3. Để framework tạo diff

Ưu tiên assertion chuyên biệt của JUnit/AssertJ thay vì tự tạo message kiểu:

~~~java
assertTrue(expected.toString().equals(actual.toString()),
    "Expected " + expected + " but got " + actual);
~~~

So sánh toString() có thể bỏ qua ngữ nghĩa equality, tạo message không có cấu trúc và phụ thuộc định dạng debug. Dùng phép so sánh đúng kiểu để framework có thể chỉ ra field hoặc phần tử khác nhau.

## 2. Chọn assertion rõ ràng thay cho boolean mơ hồ

Một điều kiện boolean thường nén nhiều ý nghĩa thành một kết quả true/false.

### 2.1. Từ boolean tổng quát sang điều kiện có tên

Không rõ:

~~~java
assertTrue(result);
assertFalse(response.isEmpty());
assertNotNull(value);
~~~

Rõ hơn:

~~~java
assertThat(result)
    .as("payment authorization result")
    .isNotNull();

assertThat(response.items())
    .as("items returned for customer %s", customerId)
    .isNotEmpty();
~~~

Nếu điều kiện là quy tắc domain, có thể đặt tên helper:

~~~java
assertThat(order).isEligibleForShipment();
~~~

Helper chỉ nên được dùng nếu message cho biết vì sao order không đủ điều kiện và hiển thị các field cần thiết.

### 2.2. Tránh ghép nhiều điều kiện vào một boolean

Khó chẩn đoán:

~~~java
assertTrue(order != null && order.isPaid() && order.total().signum() > 0);
~~~

Người đọc không biết điều kiện nào sai. Nếu các điều kiện độc lập và đều quan trọng:

~~~java
assertThat(order).as("created order").isNotNull();
assertThat(order.status()).isEqualTo(OrderStatus.PAID);
assertThat(order.total()).isPositive();
~~~

Nếu order có thể null, assertion đầu tiên sẽ dừng test và tránh dereference null ở các assertion sau. Nếu muốn thu thập nhiều lỗi cùng lúc, cần bảo đảm các assertion sau không dereference một giá trị null.

### 2.3. Không dùng message để thay thế assertion đúng

Message dài không làm một phép so sánh yếu trở nên mạnh. assertTrue(actual != null, "Order should be valid") vẫn chỉ kiểm tra khác null. Hãy xác định contract cụ thể trước, sau đó bổ sung message.

## 3. Assertion cho primitive, enum và giá trị đơn

Với giá trị đơn, dùng phép so sánh trực tiếp và để framework hiển thị expected/actual.

### 3.1. Primitive và wrapper

~~~java
assertEquals(3, actualRetryCount, "retry count after one transient failure");
assertThat(actualEnabled).isTrue();
assertThat(actualName).isEqualTo("checkout-api");
~~~

Với wrapper có thể null, kiểm tra null trước khi unbox. Tránh actualCount == expectedCount nếu hai biến là object wrapper và có nguy cơ so sánh identity thay vì value.

### 3.2. Enum

~~~java
assertThat(actualStatus)
    .as("order status for order %s", orderId)
    .isEqualTo(OrderStatus.CONFIRMED);
~~~

Enum thường phù hợp để so sánh chính xác. Nếu test kiểm tra trạng thái chuyển đổi, message nên nêu trạng thái trước và hành động gây chuyển đổi.

### 3.3. String

~~~java
assertThat(actualErrorCode)
    .as("error code returned for expired order %s", orderId)
    .isEqualTo("ORDER_EXPIRED");
~~~

Nếu chỉ một phần string thuộc contract, dùng contains, startsWith hoặc regex có chủ đích. Đừng dùng kiểm tra substring quá rộng nếu có thể khiến nhiều message khác nhau cùng pass.

Với nội dung nhiều dòng, assertion equality thường cung cấp diff tốt hơn message tự ghép. Chỉ chuẩn hóa line ending hoặc whitespace nếu contract cho phép các khác biệt đó.

## 4. Assertion cho object và domain model

So sánh object có thể rất hữu ích, nhưng cần hiểu equality của class đang so sánh điều gì.

### 4.1. Khi nào so sánh toàn bộ object?

Dùng assertEquals(expected, actual) hoặc AssertJ isEqualTo khi:

- Equality được định nghĩa rõ theo domain.
- Tất cả field thuộc contract cần kiểm tra.
- Object không chứa giá trị thay đổi ngoài mục tiêu như timestamp tạo tự động hoặc internal ID.
- Failure output cho biết khác biệt đủ rõ.

Nếu equals() chỉ so sánh ID nhưng test cần kiểm tra status và total, assertion equality có thể quá yếu. Nếu equals() so sánh mọi audit field, nó có thể quá chặt.

### 4.2. So sánh thuộc tính quan trọng

~~~java
assertThat(actualOrder.status()).isEqualTo(OrderStatus.PAID);
assertThat(actualOrder.total()).isEqualByComparingTo("125.00");
assertThat(actualOrder.customerId()).isEqualTo(expectedCustomerId);
~~~

Các assertion này nêu rõ contract mà test đang bảo vệ. Có thể thêm context cho từng field hoặc nhóm các assertion liên quan trong một scope.

### 4.3. Recursive comparison

AssertJ hỗ trợ so sánh đệ quy object graph:

~~~java
assertThat(actualOrder)
    .usingRecursiveComparison()
    .ignoringFields("createdAt", "updatedAt")
    .isEqualTo(expectedOrder);
~~~

Chỉ bỏ qua field khi nó thực sự nằm ngoài contract của test. Nếu status, total hoặc customerId bị ignore, test có thể pass dù hành vi nghiệp vụ sai. Ghi rõ lý do bỏ qua field và tránh cấu hình ignore toàn cục dùng chung cho mọi test.

### 4.4. Không dựa vào toString của object

toString() thường phục vụ debug, không phải contract so sánh. Nội dung có thể đổi khi thêm field hoặc thay thư viện. Không dùng toString() để thay equality hoặc serialize object nhằm kiểm tra nếu định dạng đó không phải đầu ra công khai.

## 5. Assertion cho collection, array và map

Collection cần chỉ ra phần tử nào thiếu, thừa, sai giá trị hoặc sai thứ tự. Assertion chỉ kiểm tra size hoặc không rỗng thường không đủ.

### 5.1. So sánh theo thứ tự

~~~java
assertThat(actualIds)
    .as("product IDs in the featured list")
    .containsExactly("P-10", "P-20", "P-30");
~~~

containsExactly kiểm tra cả nội dung và thứ tự. Nếu thứ tự không thuộc contract:

~~~java
assertThat(actualIds)
    .containsExactlyInAnyOrder("P-10", "P-20", "P-30");
~~~

Không đổi sang so sánh không thứ tự chỉ để làm test pass. Hãy xác định API hoặc nghiệp vụ có cam kết thứ tự hay không.

### 5.2. Kiểm tra phần tử theo thuộc tính

~~~java
assertThat(actualOrders)
    .extracting(Order::status)
    .containsOnly(OrderStatus.PAID);
~~~

Khi cần biết phần tử nào sai, dùng filteredOn, singleElement, element(index) hoặc trích xuất tuple phù hợp. Context có thể bổ sung customer ID, order ID hoặc index.

### 5.3. Kiểm tra map theo key/value

~~~java
assertThat(actualHeaders)
    .containsEntry("content-type", "application/json")
    .containsKey("x-request-id");
~~~

Nếu map chứa token hoặc secret, không in toàn bộ map vào message. Chỉ assert các key không nhạy cảm và redact giá trị cần thiết.

### 5.4. Array

Với array, dùng assertArrayEquals của JUnit hoặc assertion array của AssertJ để hiển thị index khác nhau:

~~~java
assertArrayEquals(expectedBytes, actualBytes, "serialized payload bytes");
~~~

Nếu array chứa dữ liệu nhị phân lớn, message nên chỉ rõ loại payload, độ dài và checksum thay vì in toàn bộ byte.

### 5.5. Phân biệt list và set

Nếu contract là tập hợp không có thứ tự, dùng set hoặc assertion không thứ tự. Nếu contract là danh sách có thứ tự, giữ list và assert order. Không chuyển collection sang set một cách tùy tiện vì có thể làm mất duplicate và che lỗi.

## 6. Assertion cho JSON và API response

JSON thường có object lồng nhau, array và field tùy chọn. So sánh toàn bộ chuỗi JSON dễ tạo diff nhiễu do thứ tự field, whitespace hoặc formatting.

### 6.1. Parse rồi so sánh cấu trúc

Nếu thứ tự key không thuộc contract, parse JSON thành tree/object rồi so sánh cấu trúc. Ví dụ với JsonUnit:

~~~java
assertThatJson(actualJson)
    .when(Option.IGNORING_ARRAY_ORDER)
    .isEqualTo(expectedJson);
~~~

Chỉ dùng tùy chọn bỏ qua thứ tự array nếu thứ tự không phải contract. Object key order thường không mang ý nghĩa JSON, nhưng array order có thể có.

### 6.2. Assert field quan trọng

~~~java
assertThatJson(actualJson)
    .inPath("$.status")
    .isEqualTo("PAID");

assertThatJson(actualJson)
    .inPath("$.payment.errorCode")
    .isAbsent();
~~~

Kiểm tra field cụ thể giúp failure tập trung vào contract đang quan tâm. Nếu test xác minh toàn bộ schema, vẫn cần schema validation hoặc comparison đủ phạm vi; không chỉ assert một field rồi kết luận response hợp lệ.

### 6.3. Tách status, header và body

API assertion thường nên kiểm tra riêng:

- HTTP status.
- Content-Type hoặc header thuộc contract.
- Body field quan trọng.
- Error code và cấu trúc lỗi.
- Side effect nghiệp vụ nếu scenario yêu cầu.

Ví dụ:

~~~java
assertThat(response.statusCode()).isEqualTo(201);
assertThat(response.header("Content-Type"))
    .contains("application/json");
assertThat(response.jsonPath().getString("status"))
    .isEqualTo("CREATED");
~~~

Mỗi assertion nên có context đủ để phân biệt endpoint hoặc request khi suite chạy song song.

## 7. Assertion cho số và độ chính xác

Số học máy tính có thể tạo sai khác do biểu diễn nhị phân, scale hoặc rounding. Assertion phải phản ánh quy tắc số học của domain.

### 7.1. Floating point

Không nên so sánh double bằng equality chính xác khi giá trị đến từ phép tính có sai số biểu diễn:

~~~java
assertEquals(0.3, actual, 0.000001);
~~~

Delta phải được chọn theo độ chính xác được phép của nghiệp vụ, không chọn tùy ý để test pass. Với AssertJ:

~~~java
assertThat(actualRate)
    .isCloseTo(expectedRate, within(0.000001));
~~~

Nếu contract yêu cầu chính xác tuyệt đối, hãy dùng kiểu biểu diễn phù hợp hoặc kiểm tra cách rounding được quy định.

### 7.2. BigDecimal

BigDecimal.equals xét cả giá trị và scale; new BigDecimal("10.0") không equal với new BigDecimal("10.00"). Nếu nghiệp vụ chỉ quan tâm giá trị số:

~~~java
assertThat(actualTotal).isEqualByComparingTo("10.00");
~~~

Nếu scale là một phần contract, dùng equality chính xác và ghi rõ expected scale. Không bỏ qua scale khi định dạng tiền tệ hoặc quy tắc lưu trữ yêu cầu scale cụ thể.

### 7.3. Làm rõ đơn vị

Một assertion assertEquals(5000, actual) không nói giá trị là đồng, mili giây hay số lượng. Dùng tên biến và context có đơn vị:

~~~java
assertThat(actualDurationMs)
    .as("payment request duration in milliseconds")
    .isLessThanOrEqualTo(2_000);
~~~

## 8. Assertion cho thời gian và ngày tháng

Thời gian thường gây failure khó hiểu do timezone, clock khác nhau và độ chính xác của hệ thống.

### 8.1. Tránh so sánh timestamp chính xác nếu không cần

Không nên yêu cầu hai timestamp được tạo ở hai tầng phải bằng nhau đến nanosecond nếu hệ thống chỉ bảo đảm độ chính xác mili giây. Xác định tolerance hoặc quan hệ thời gian phù hợp:

~~~java
assertThat(actualCreatedAt)
    .isAfterOrEqualTo(requestStartedAt)
    .isBeforeOrEqualTo(requestFinishedAt);
~~~

### 8.2. Dùng Clock cố định trong unit test

~~~java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-12-11T08:00:00Z"),
    ZoneOffset.UTC
);
~~~

Inject clock vào code nghiệp vụ để test không phụ thuộc thời điểm chạy. Test integration vẫn nên có một số kiểm tra với clock thật ở ranh giới hệ thống.

### 8.3. Kiểm tra timezone và loại dữ liệu

Phân biệt Instant, LocalDate, LocalDateTime và ZonedDateTime. Nếu contract là một thời điểm tuyệt đối, ưu tiên Instant hoặc offset-aware timestamp. Nếu contract là ngày nghiệp vụ theo múi giờ, kiểm tra với ZoneId đã quy định.

Không chuyển timestamp sang string rồi so sánh nếu định dạng không phải contract. Assertion trên kiểu thời gian giúp diễn đạt quan hệ trước/sau rõ hơn.

## 9. Nhiều assertion liên quan: assertAll và soft assertions

Đôi khi một test cần kiểm tra nhiều thuộc tính độc lập của cùng kết quả. Nếu assertion đầu fail làm các assertion sau không chạy, người đọc chỉ thấy lỗi đầu tiên.

### 9.1. JUnit assertAll

~~~java
assertAll(
    "created order response",
    () -> assertEquals(expectedOrderId, response.orderId(),
        "order ID"),
    () -> assertEquals(OrderStatus.CREATED, response.status(),
        "order status"),
    () -> assertEquals(new BigDecimal("125.00"), response.total(),
        "order total")
);
~~~

JUnit assertAll thực thi các assertion trong nhóm và báo cáo các failure cùng nhau. Dùng cho những điều kiện độc lập có thể đánh giá an toàn. Không đặt assertion phụ thuộc vào giá trị có thể null trước đó trong cùng nhóm nếu nó sẽ gây exception thay vì failure dễ hiểu.

### 9.2. AssertJ SoftAssertions

~~~java
SoftAssertions.assertSoftly(softly -> {
    softly.assertThat(response.status())
        .as("HTTP status")
        .isEqualTo(201);
    softly.assertThat(response.body().status())
        .as("business status")
        .isEqualTo("CREATED");
    softly.assertThat(response.body().items())
        .as("created items")
        .hasSize(2);
});
~~~

Soft assertions gom nhiều failure vào cuối scope. Cần bảo đảm các truy cập như response.body().status() an toàn; nếu body null, kiểm tra null trước hoặc tách nhóm để tránh một exception làm mất các chẩn đoán khác.

### 9.3. Không gom mọi thứ vào một assertAll

Chỉ nhóm các assertion cùng một mục tiêu. Nếu một test xác minh nhiều workflow độc lập, assertAll không thay thế việc tách test. Nhóm quá nhiều điều kiện không liên quan sẽ làm output dài và khó biết failure nào quan trọng.

## 10. Custom assertion có thông báo theo domain

Khi cùng một quy tắc được kiểm tra ở nhiều nơi, custom assertion có thể cung cấp tên domain và message thống nhất.

Ví dụ helper:

~~~java
static void assertPaymentApproved(Payment payment, String orderId) {
    assertNotNull(payment, "payment for order " + orderId);
    assertEquals(
        PaymentStatus.APPROVED,
        payment.status(),
        () -> "Payment " + payment.id()
            + " for order " + orderId
            + " should be APPROVED"
    );
}
~~~

Helper này ngắn và có mục đích rõ. Nếu cần kiểm tra thêm amount, currency và provider reference, có thể tạo assertion object hoặc method riêng, nhưng message phải nêu field gây khác biệt.

### 10.1. Tiêu chí cho custom assertion

- Tên diễn đạt một quy tắc domain.
- Expected/actual được giữ rõ.
- Message cho biết entity hoặc request liên quan.
- Failure chỉ ra field hoặc invariant bị vi phạm.
- Không in secret hoặc payload nhạy cảm.
- Không có side effect.
- Không bắt và nuốt AssertionError.

### 10.2. Không che mất diff gốc

Custom assertion không nên bắt mọi lỗi rồi ném AssertionError("something failed"). Hãy để assertion framework tạo diff hoặc chuyển tiếp cause/message có ích. Nếu custom comparator có logic phức tạp, cung cấp mô tả field và expected/actual ở mức an toàn.

### 10.3. Khi nào không cần custom assertion?

Nếu chỉ có một assertion đơn giản xuất hiện một lần, dùng API framework trực tiếp. Abstraction mới chỉ đáng tạo khi giúp domain rõ hơn, giảm lặp lại có ý nghĩa hoặc cải thiện message một cách nhất quán.

## 11. Failure message cho exception và asynchronous operation

### 11.1. Kiểm tra exception cụ thể

JUnit:

~~~java
PaymentRejectedException error = assertThrows(
    PaymentRejectedException.class,
    () -> paymentService.pay(orderId)
);

assertEquals("CARD_DECLINED", error.code(),
    "payment rejection code");
~~~

AssertJ:

~~~java
assertThatThrownBy(() -> paymentService.pay(orderId))
    .isInstanceOf(PaymentRejectedException.class)
    .hasMessageContaining("CARD_DECLINED");
~~~

Chỉ kiểm tra message khi nội dung đó thuộc contract hoặc có giá trị chẩn đoán ổn định. Với API, error code thường ổn định hơn câu văn hiển thị cho người dùng.

### 11.2. Timeout cần nêu điều kiện chờ

Một thông báo "condition was not met" không đủ nếu test có nhiều wait. Nêu rõ trạng thái, ID và deadline:

~~~java
await()
    .alias("order " + orderId + " to reach SHIPPED status")
    .atMost(Duration.ofSeconds(10))
    .until(() -> orderRepository.statusOf(orderId) == OrderStatus.SHIPPED);
~~~

Nếu framework không hỗ trợ alias, bọc wait trong helper có message rõ và giữ exception gốc.

### 11.3. Phân biệt timeout của test và timeout của hệ thống

Test runner timeout có thể xảy ra trước timeout của HTTP client hoặc service. Ghi rõ layer và giá trị timeout. Không dùng một message chung như "operation timed out" nếu có thể chỉ ra test deadline, HTTP read timeout hay database connection timeout.

## 12. Bảo mật và độ dài của failure output

Thông báo assertion được in vào console, report và artifact CI. Vì vậy, context phải đủ để điều tra nhưng không được tiết lộ dữ liệu nhạy cảm.

Không đưa vào message:

- Password, access token, refresh token hoặc API key.
- Cookie, session ID hoặc authorization header.
- Số thẻ thanh toán hoặc dữ liệu cá nhân thật.
- Toàn bộ request/response body nếu có secret.
- Database record chứa thông tin không cần thiết.

Ưu tiên ID giả lập, error code, field không nhạy cảm và dữ liệu đã redact. Nếu cần debug payload lớn, lưu artifact được kiểm soát quyền truy cập thay vì nhúng tất cả vào assertion message.

### 12.1. Tránh message quá dài

Một message tốt thường trả lời:

- Đối tượng nào?
- Field/điều kiện nào?
- Expected và actual là gì?
- Scenario hoặc request nào?

Không cần in toàn bộ object graph, stack trace lặp lại hoặc tất cả fixture. Để framework cung cấp diff và dùng link/ID đến artifact chi tiết khi cần.

### 12.2. Không dùng message phụ thuộc locale

Nếu assertion kiểm tra error message hiển thị, xác định locale của test. Nếu contract là error code hoặc status, ưu tiên kiểm tra field ổn định thay vì câu chữ đã dịch.

## 13. Anti-pattern trong assertion

| Anti-pattern | Vấn đề | Cách cải thiện |
|---|---|---|
| assertTrue(result) | Không rõ result biểu diễn gì | Assert thuộc tính hoặc quy tắc domain |
| So sánh toString() | Phụ thuộc định dạng debug | Dùng equality/comparator đúng kiểu |
| Ghép expected và actual thành một chuỗi | Mất diff có cấu trúc | Truyền expected/actual riêng |
| Một boolean chứa nhiều điều kiện | Không biết nhánh nào sai | Tách assertion có ý nghĩa |
| Assert toàn object không cần thiết | Nhạy với field ngoài contract | So sánh field quan trọng hoặc recursive comparison có kiểm soát |
| Bỏ qua field quá rộng | Có thể che defect | Ignore field có lý do và phạm vi nhỏ |
| Dùng delta quá lớn | Assertion cho phép sai lệch không hợp lý | Chọn tolerance theo contract |
| So sánh double chính xác | Sai số biểu diễn gây false failure | Dùng tolerance phù hợp |
| So sánh BigDecimal bằng equals khi scale không quan trọng | 10.0 khác 10.00 | isEqualByComparingTo |
| Chỉ assert collection không rỗng | Không kiểm tra phần tử mong đợi | Assert content, key, size và order theo contract |
| Soft assert trên object có thể null | Exception che các failure khác | Kiểm tra null trước hoặc chia nhóm |
| Custom assertion nuốt cause | Mất diff gốc | Giữ cause và mô tả field cụ thể |
| Message in toàn bộ payload | Output nhiễu và có thể lộ dữ liệu | Chỉ ghi context tối thiểu đã redact |

## 14. Quy trình cải thiện assertion trong một test hiện có

1. Đọc test và xác định contract đang được bảo vệ.
2. Tạo một failure có kiểm soát hoặc xem failure hiện có.
3. Kiểm tra message hiện tại có expected, actual và context chưa.
4. Chọn assertion đúng kiểu dữ liệu.
5. Tách boolean mơ hồ thành điều kiện có tên.
6. Thêm domain context như entity ID hoặc request ID.
7. Dùng diff cấu trúc cho object, collection và JSON.
8. Chọn tolerance, timezone hoặc order theo contract.
9. Gom assertion độc lập bằng assertAll/SoftAssertions nếu giúp chẩn đoán.
10. Redact dữ liệu nhạy cảm và giới hạn kích thước message.
11. Chạy test pass để xác nhận không đổi hành vi.
12. Cố ý tạo mismatch để đọc lại failure output.
13. Chạy các test dùng chung custom assertion/helper để phát hiện ảnh hưởng.

Sơ đồ:

~~~mermaid
flowchart TD
    A["Test failure hoặc assertion khó hiểu"] --> B["Xác định contract"]
    B --> C["Kiểm tra expected, actual và context"]
    C --> D["Chọn assertion theo kiểu dữ liệu"]
    D --> E["Thêm domain context và diff"]
    E --> F["Kiểm tra redaction và độ dài"]
    F --> G["Chạy test pass"]
    G --> H["Tạo mismatch có kiểm soát"]
    H --> I{"Failure message có chỉ rõ chênh lệch?"}
    I -->|Không| D
    I -->|Có| J["Chạy test liên quan và hoàn tất"]
~~~

## 15. Ví dụ tổng hợp: cải thiện assertion cho API tạo đơn

Giả sử endpoint tạo đơn trả response JSON. Test cũ chỉ kiểm tra một boolean:

~~~java
assertTrue(response.statusCode() == 201
    && response.jsonPath().getString("status").equals("CREATED")
    && response.jsonPath().getList("items").size() == 2);
~~~

Nếu fail, người đọc không biết status code, business status hay số item sai.

Có thể refactor:

~~~java
assertThat(response.statusCode())
    .as("HTTP status for create order request %s", requestId)
    .isEqualTo(201);

assertThat(response.jsonPath().getString("status"))
    .as("business status for create order request %s", requestId)
    .isEqualTo("CREATED");

assertThat(response.jsonPath().getList("items"))
    .as("items returned for create order request %s", requestId)
    .hasSize(2);
~~~

Nếu các assertion độc lập và response body có thể không hợp lệ, có thể dùng assertAll nhưng phải kiểm tra null an toàn trước. Nếu test cần xác minh nội dung hai item, trích xuất ID hoặc SKU và so sánh theo thứ tự contract quy định.

### 15.1. Khi failure xảy ra

Output hữu ích cần cho biết:

- Request ID để tìm log/trace.
- HTTP status expected và actual.
- Business status expected và actual.
- Item count expected và actual.

Không cần in toàn bộ request body hoặc access token. Request ID và artifact link đủ để tìm dữ liệu chi tiết trong hệ thống lưu bằng chứng.

## 16. Những sai lầm thường gặp khi cải thiện assertion

- **Chỉ thêm message nhưng vẫn giữ boolean mơ hồ:** expected/actual không rõ hơn.
- **Tự ghép object thành string:** mất diff có cấu trúc.
- **Đảo expected và actual:** message khiến người đọc hiểu ngược.
- **Assert quá nhiều chi tiết ngoài contract:** test dễ vỡ khi implementation thay đổi.
- **Ignore quá nhiều field:** test có thể bỏ sót lỗi nghiệp vụ.
- **Nới tolerance để hết fail:** có thể chấp nhận sai số vượt giới hạn cho phép.
- **Bỏ qua order của collection:** che lỗi thứ tự nếu thứ tự là contract.
- **Dùng soft assertion không an toàn với null:** tạo exception thay vì thu thập failure.
- **Custom assertion quá tổng quát:** che mất field khác nhau.
- **Message chứa dữ liệu nhạy cảm:** làm lộ thông tin trong CI artifact.
- **Message quá dài:** khó đọc và tăng noise.
- **Không tạo failure thử nghiệm:** không biết message thực tế có hữu ích không.
- **Không chạy test dùng chung helper:** thay đổi assertion có thể làm hỏng nhiều test khác.

## Checklist cải thiện assertion

- [ ] Expected và actual được truyền đúng thứ tự.
- [ ] Assertion thể hiện đúng contract nghiệp vụ.
- [ ] Message có context đủ định vị entity/request/test khi cần.
- [ ] Framework có thể tạo diff thay vì so sánh chuỗi tự ghép.
- [ ] Boolean nhiều điều kiện đã được tách thành assertion rõ.
- [ ] Object comparison phù hợp với định nghĩa equality.
- [ ] Collection/map assertion kiểm tra đúng nội dung và order theo contract.
- [ ] JSON được so sánh theo cấu trúc khi phù hợp.
- [ ] Numeric tolerance và BigDecimal scale phản ánh quy tắc domain.
- [ ] Temporal assertion xét timezone, precision và clock.
- [ ] assertAll/SoftAssertions chỉ gom điều kiện độc lập và an toàn.
- [ ] Custom assertion giữ expected/actual và cause.
- [ ] Message không chứa secret hoặc dữ liệu cá nhân.
- [ ] Message đủ ngắn để đọc nhanh và không lặp diff.
- [ ] Đã xem failure output bằng một mismatch có kiểm soát.
- [ ] Các test dùng chung helper/assertion đã được chạy lại.

## Kết luận

Assertion tốt giúp người đọc biết điều gì được mong đợi, điều gì thực tế xảy ra và chênh lệch nằm ở đâu. Hãy dùng phép so sánh đúng kiểu dữ liệu để framework tạo diff, bổ sung context domain vừa đủ và chia các điều kiện độc lập thành assertion có tên. Với object, collection, JSON, số và thời gian, chọn semantics phù hợp contract thay vì nới lỏng phép so sánh để test pass. Cuối cùng, tạo một failure có kiểm soát để đọc message thật, kiểm tra redaction và xác minh các test liên quan. Khi failure output rõ ràng, nhóm giảm thời gian điều tra mà vẫn giữ được sức bảo vệ của test suite.

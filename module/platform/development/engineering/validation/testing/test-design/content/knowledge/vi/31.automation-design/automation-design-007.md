# Assertion cụ thể với thông báo giúp chẩn đoán thất bại

Trong **VALIDATION_TESTING_TEST_DESIGN**, test case chỉ tạo ra bằng chứng khi nó xác minh đúng điều kiện cần bảo vệ. Một assertion quá rộng có thể báo lỗi nhưng không chỉ ra điều gì sai; assertion kiểm tra chi tiết nội bộ có thể thất bại dù hành vi người dùng vẫn đúng. Khi test tự động chạy trong CI, thông báo thất bại cần giúp người đọc nhanh chóng hiểu expected result, actual result và ngữ cảnh của thao tác.

Assertion tốt có ba đặc điểm: kiểm tra một hành vi hoặc invariant có ý nghĩa; so sánh kết quả thực tế với expected result rõ ràng; và cung cấp đủ thông tin để tái hiện, khoanh vùng lỗi. Thông báo không thay thế assertion. Một thông báo dễ đọc nhưng điều kiện kiểm tra sai vẫn tạo ra test không đáng tin cậy.

Bài học này trình bày cách thiết kế assertion cụ thể, thông báo chẩn đoán có thể hành động, cách kiểm tra scalar/object/collection/API/database/UI và hành vi bất đồng bộ, cách viết custom matcher, cùng những lỗi thường làm test khó đọc hoặc dễ vỡ.

## 1. Assertion làm nhiệm vụ gì?

Assertion là điểm trong test xác nhận một điều kiện quan sát được có đúng hay không. Khi điều kiện sai, test phải dừng hoặc ghi nhận thất bại theo cơ chế của framework.

Một test thường có ba phần:

1. **Arrange:** chuẩn bị dữ liệu và trạng thái ban đầu.
2. **Act:** thực hiện hành động cần kiểm tra.
3. **Assert:** xác minh kết quả và các invariant liên quan.

Ví dụ:

~~~ts
const order = await createOrder({ quantity: 2 });
await capturePayment(order.id);
const savedOrder = await orderRepository.findById(order.id);

assert.equal(
  savedOrder.status,
  "PAID",
  "Order " + order.id + " should be PAID after payment capture"
);
~~~

Assertion kiểm tra trạng thái đơn sau hành động capture payment. Thông báo cung cấp mã đơn và điều kiện mong đợi. Nếu test thất bại, người đọc biết đối tượng và chuyển tiếp nghiệp vụ đang được xác minh.

## 2. Bắt đầu từ expected result

Trước khi chọn hàm assert, hãy viết expected result bằng ngôn ngữ nghiệp vụ:

- Sau khi thanh toán được xác nhận, đơn hàng chuyển sang PAID.
- Một request không hợp lệ không tạo bản ghi.
- Một event duplicate không tạo thêm giao dịch.
- Người dùng không có quyền không xem được tài nguyên.
- Tổng các dòng hàng bằng tổng đơn theo quy tắc tính tiền.

Sau đó xác định điểm quan sát phù hợp và biểu diễn expected result bằng assertion.

Không nên viết test chỉ vì framework có một matcher tiện dụng. Ví dụ, kiểm tra một method nội bộ đã được gọi có thể không chứng minh hành vi người dùng mong đợi. Chọn assertion từ yêu cầu, quy tắc nghiệp vụ và hợp đồng của thành phần.

## 3. Kiểm tra hành vi quan sát được

Assertion nên tập trung vào kết quả mà caller, người dùng hoặc thành phần phụ thuộc có thể quan sát:

- Giá trị trả về hoặc response.
- Trạng thái đã lưu.
- Tác dụng phụ được cam kết.
- Sự kiện được phát.
- Quyền truy cập được áp dụng.
- Trạng thái cuối của workflow.

Tránh phụ thuộc vào:
- Tên biến nội bộ.
- Số lần gọi một helper không thuộc hợp đồng.
- Thứ tự gọi các hàm nội bộ không có ý nghĩa nghiệp vụ.
- Cấu trúc object riêng của implementation nếu không được công bố.
- Nội dung log hoặc câu chữ exception không ổn định.

Nếu một tương tác là hợp đồng, ví dụ gửi đúng một lệnh capture tới payment provider, assertion về tương tác là phù hợp. Nếu đó chỉ là chi tiết triển khai, ưu tiên kiểm tra kết quả cuối.

## 4. Một assertion nên nói rõ một điều

Assertion cụ thể giúp xác định chính xác điều kiện bị vi phạm. Tránh gom nhiều điều kiện không liên quan vào một biểu thức khó đọc.

~~~ts
// Khó chẩn đoán: chỉ biết một trong nhiều điều kiện sai.
assert(
  order.status === "PAID" &&
  order.paymentId !== null &&
  order.total === 25000 &&
  order.lines.length === 2
);
~~~

Tách ra:

~~~ts
assert.equal(order.status, "PAID", "Order should be PAID after capture");
assert.ok(order.paymentId, "A captured order should reference its payment");
assert.equal(order.total, 25000, "Order total should match the two priced lines");
assert.equal(order.lines.length, 2, "Both requested order lines should be saved");
~~~

Khi framework dừng ở assertion đầu tiên, lỗi đầu tiên sẽ chỉ ra điều kiện cụ thể. Nếu muốn thu thập nhiều lỗi trong một lần chạy, dùng soft assertion có chủ đích và bảo đảm các assertion sau vẫn có ý nghĩa khi điều kiện trước sai.

Không cần tách một assertion cho mọi field vô nghĩa. Chỉ kiểm tra những điều kiện có liên quan tới yêu cầu hoặc có khả năng phát hiện lỗi quan trọng.

## 5. Chọn đúng kiểu so sánh

| Assertion | Điều được kiểm tra | Ví dụ |
|---|---|---|
| Strict equality | Giá trị và kiểu theo semantics của ngôn ngữ/framework | status bằng PAID |
| Deep equality | Cấu trúc và giá trị của object/array | response có các field mong đợi |
| Identity/reference | Hai biến cùng tham chiếu một object | cache trả đúng instance khi contract yêu cầu |
| Containment | Có phần tử hoặc chuỗi con cần thiết | response có error code |
| Membership | Giá trị thuộc tập cho phép | trạng thái nằm trong enum |
| Numeric tolerance | Sai số nằm trong ngưỡng | kết quả tính toán gần expected |
| Predicate | Một điều kiện domain cụ thể | thời điểm hết hạn sau thời điểm tạo |

Không dùng deep equality cho mọi object. Nó có thể làm test phụ thuộc vào timestamp, metadata, thứ tự key hoặc field nội bộ không thuộc hợp đồng.

## 6. So sánh số thực và giá trị có sai số

Số thực dấu phẩy động có thể không biểu diễn chính xác một số thập phân. Với kết quả tính toán, chọn một trong các cách:

- So sánh trong tolerance tuyệt đối.
- So sánh theo tolerance tương đối khi độ lớn thay đổi nhiều.
- Dùng decimal/integer minor units cho tiền nếu domain yêu cầu chính xác.
- Xác định quy tắc làm tròn rồi so sánh kết quả sau làm tròn.

Ví dụ:

~~~ts
const actual = calculateRatio(1, 3);
const expected = 1 / 3;
const tolerance = 1e-10;
const difference = Math.abs(actual - expected);

assert.ok(
  difference <= tolerance,
  "Ratio difference should be <= " + tolerance +
    "; expected=" + expected + ", actual=" + actual + ", difference=" + difference
);
~~~

Không chọn tolerance lớn chỉ để test qua. Ngưỡng phải đến từ độ chính xác được yêu cầu và đặc tính phép tính. Với tiền, không nên dùng tolerance tùy tiện để che sai số một đơn vị nhỏ nhất.

## 7. So sánh thời gian và khoảng thời gian

Assertion về thời gian cần xác định:
- Clock/timezone được dùng.
- Độ chính xác mong đợi.
- Khoảng biên inclusive hay exclusive.
- Có cho phép sai số do xử lý bất đồng bộ không.
- Thời điểm được tạo ở client, server hay database.

Thay vì so sánh với thời gian hệ thống không kiểm soát, inject clock hoặc dùng timestamp cố định.

~~~ts
assert.equal(
  reservation.expiresAt.toISOString(),
  "2026-12-10T10:15:00.000Z",
  "Reservation " + reservation.id + " should expire at the configured UTC deadline"
);
~~~

Nếu yêu cầu chỉ là “hết hạn sau 15 phút”, test có thể kiểm tra hiệu giữa hai mốc với clock cố định. Không dùng một cửa sổ rộng khiến lỗi timezone hoặc làm tròn bị bỏ qua.

## 8. Cấu trúc của một thông báo thất bại tốt

Một failure message hữu ích thường trả lời:

1. **Đối tượng nào?** Order ID, user ID giả lập, event ID, test case ID.
2. **Điều gì được mong đợi?** Expected value hoặc invariant.
3. **Điều gì thực tế xảy ra?** Actual value.
4. **Trong ngữ cảnh nào?** Hành động, trạng thái trước, phiên bản hoặc cấu hình liên quan.
5. **Có thể điều tra tiếp ở đâu?** Correlation ID, request ID, fixture key hoặc log reference.

Mẫu:

~~~text
<subject>:
  expected <expected condition>
  but observed <actual condition>
  after <action/context>
  correlation=<safe identifier>
~~~

Không phải framework nào cũng cho truyền message tùy chỉnh cho mọi matcher. Khi không hỗ trợ, đặt tên test rõ ràng, dùng helper có message hoặc thêm assertion ở boundary phù hợp. Không bọc toàn bộ test trong try/catch chỉ để tạo một thông báo chung.

## 9. Expected và actual phải có thể phân biệt

Thông báo “Assertion failed” gần như không có giá trị chẩn đoán. Thông báo “Expected true but got false” cũng thiếu ngữ cảnh.

So sánh:

~~~text
Không tốt:
  Expected true, got false.

Tốt hơn:
  Order ord-104 should transition to PAID after PaymentCaptured.
  Expected status: PAID
  Actual status:   PENDING_PAYMENT
  Payment ID:      pay-test-18
  Event ID:        evt-test-42
~~~

Với object lớn, hiển thị phần khác biệt thay vì dump toàn bộ object. Với collection, nêu phần tử thiếu, thừa hoặc trùng. Với dữ liệu nhạy cảm, chỉ hiển thị ID giả lập hoặc giá trị đã che.

## 10. Thông báo phải chỉ ra hành động và điểm quan sát

Một message tốt mô tả vì sao assertion được thực hiện:

- “Order phải ở PAID sau khi nhận PaymentCaptured” hữu ích hơn “status mismatch”.
- “Không được tạo reservation khi tồn kho bằng 0” hữu ích hơn “expected count 0”.
- “User không có role billing không được đọc invoice” hữu ích hơn “response was not 403”.

Nếu hành động có nhiều bước, ghi bước quan trọng nhất. Tránh message chung như “workflow failed” khi test có thể nêu rõ “inventory reservation remained HELD after payment was declined”.

## 11. Thêm context nhưng không làm message quá dài

Context nên giúp tìm đúng lần chạy và dữ liệu:
- Test ID hoặc requirement ID.
- Entity ID.
- Event/request/correlation ID.
- Trạng thái trước và sau.
- Tên cấu hình quan trọng.
- Phiên bản môi trường khi lỗi phụ thuộc nền tảng.

Không cần đưa toàn bộ fixture, response hoặc stack trace vào message. Framework thường đã cung cấp stack trace và diff. Message nên bổ sung thông tin domain mà stack trace không thể hiện.

Một message quá dài khiến phần quan trọng bị chìm. Đưa các trường cần thiết lên đầu và dùng cấu trúc nhiều dòng khi so sánh phức tạp.

## 12. Assertion cho collection: số lượng, thành viên và thứ tự

Collection có nhiều thuộc tính có thể kiểm tra:
- Số lượng phần tử.
- Có/không có một phần tử.
- Tập phần tử.
- Thứ tự phần tử.
- Không có phần tử trùng.
- Mỗi phần tử thỏa predicate.

Phải xác định thứ tự có thuộc hợp đồng hay không. Nếu API trả một tập kết quả không cam kết thứ tự, so sánh array theo vị trí sẽ tạo test brittle.

~~~ts
const actualIds = results.map(item => item.id).sort();
const expectedIds = ["item-a", "item-b"].sort();

assert.deepEqual(
  actualIds,
  expectedIds,
  "Search should return exactly item-a and item-b; actual IDs: " + actualIds.join(", ")
);
~~~

Nếu thứ tự là một phần của hợp đồng, hãy assert thứ tự và giải thích tiêu chí:

~~~ts
assert.deepEqual(
  results.map(item => item.id),
  ["item-b", "item-a"],
  "Search results should be ordered by newest creation time first"
);
~~~

Không sort collection trước assertion khi thứ tự thực sự là điều cần kiểm tra.

## 13. Báo cáo phần tử thiếu, thừa và trùng

Với collection, một thông báo hữu ích có thể hiển thị:

~~~text
Expected IDs: [A, B, C]
Actual IDs:   [A, C, D]
Missing:      [B]
Unexpected:   [D]
Duplicates:   []
~~~

Điều này nhanh hơn nhiều so với một lỗi deep equality dài. Có thể tạo helper so sánh tập ID và trả về diff có cấu trúc.

Nếu collection lớn, chỉ hiển thị một số phần tử đầu và tổng số lượng. Giữ dữ liệu đầy đủ trong artifact/report nếu cần điều tra, nhưng không in hàng nghìn bản ghi vào log CI.

## 14. Assertion cho object và response

Khi kiểm tra object, xác định rõ:
- Field bắt buộc.
- Field có thể null.
- Field có default.
- Field được phép bỏ qua.
- Field nào là metadata không thuộc hợp đồng.
- Field nào có semantics quan trọng hơn hình thức.

Ví dụ:

~~~ts
assert.equal(response.status, 201, "Create order should return HTTP 201");
assert.equal(response.body.status, "PENDING_PAYMENT", "New order should await payment");
assert.ok(response.body.id, "Create order response should include an order ID");
assert.equal(response.body.currency, "VND", "Order currency should match the request");
~~~

Nếu API thêm một field telemetry hoặc internal metadata không ảnh hưởng contract, test không nên thất bại chỉ vì field đó xuất hiện. Dùng partial/object-specific assertions khi chỉ một phần cấu trúc thuộc cam kết.

## 15. Assertion cho API response

Một API test có thể kiểm tra nhiều lớp:

1. HTTP status.
2. Content type và header quan trọng.
3. Error/success code.
4. Body schema và field semantics.
5. Persistence hoặc side effect nếu endpoint cam kết.
6. Authorization và data isolation.

Ví dụ lỗi validation:

~~~ts
assert.equal(response.status, 422, "Invalid order input should be rejected");
assert.equal(response.body.error.code, "INVALID_QUANTITY", "API should identify the quantity rule");
assert.equal(response.body.error.field, "quantity", "Validation error should point to quantity");
assert.equal(await orderRepository.count(), 0, "Invalid input must not create an order");
~~~

Status code đơn lẻ không chứng minh API đã tuân thủ contract. Ngược lại, không cần assert mọi header nếu chúng không liên quan tới yêu cầu.

## 16. Assertion cho database và persistence

Test persistence nên xác minh dữ liệu đã được lưu đúng tại điểm quan sát phù hợp:
- Đọc lại qua connection hoặc transaction mới khi cần kiểm tra commit.
- So sánh field quan trọng.
- Kiểm tra quan hệ và foreign key.
- Kiểm tra số lượng bản ghi và uniqueness.
- Kiểm tra invariant trên nhiều hàng.
- Kiểm tra dữ liệu không liên quan vẫn được giữ nguyên.

Ví dụ:

~~~ts
const saved = await repository.findById(orderId);

assert.equal(saved.status, "PAID", "Order " + orderId + " should be persisted as PAID");
assert.equal(saved.paymentId, paymentId, "Order " + orderId + " should reference payment " + paymentId);

const paymentCount = await paymentRepository.countByOrderId(orderId);
assert.equal(
  paymentCount,
  1,
  "Order " + orderId + " should have exactly one payment record; actual count=" + paymentCount
);
~~~

Không chỉ assert object trong memory sau khi gọi service. Object đó có thể đã thay đổi dù transaction rollback hoặc persistence thất bại.

## 17. Assertion cho UI

UI test nên xác minh điều người dùng nhìn thấy và có thể thao tác:
- Phần tử có vai trò và tên truy cập đúng.
- Nội dung hoặc trạng thái hiển thị đúng.
- Nút bị disable khi điều kiện không cho phép.
- Thông báo lỗi gắn với trường tương ứng.
- Điều hướng đưa người dùng tới đúng màn hình.
- Dữ liệu nhạy cảm không hiển thị cho người không có quyền.

Ưu tiên locator theo role, label hoặc accessible name nếu framework hỗ trợ. Locator theo CSS class nội bộ dễ gãy khi giao diện được refactor.

Thông báo lỗi nên nêu màn hình, thao tác và nội dung mong đợi:

~~~text
Checkout page should show an error associated with the quantity field
after submitting quantity 0; no order confirmation should be visible.
~~~

Không chỉ assert text có mặt ở đâu đó trên trang. Xác minh nó gắn đúng control và trạng thái form phù hợp.

## 18. Assertion cho bất đồng bộ và eventual consistency

Với tác vụ bất đồng bộ, kết quả có thể chưa xuất hiện ngay sau lệnh kích hoạt. Test cần định nghĩa:
- Điều kiện cuối cần đạt.
- Thời gian tối đa được phép.
- Tần suất polling hoặc cơ chế chờ sự kiện.
- Trạng thái trung gian có hợp lệ không.
- Điều gì xảy ra khi hết deadline.

Ví dụ:

~~~ts
await expect.poll(
  () => readOrderStatus(orderId),
  {
    message: "Order " + orderId + " should become PAID after capture event",
    timeout: 5000,
    intervals: [100, 250, 500]
  }
).toBe("PAID");
~~~

Đây là ví dụ theo kiểu API của Playwright Test. Với framework khác, dùng cơ chế eventual assertion tương đương.

Không dùng sleep cố định rồi đọc trạng thái một lần. Sleep có thể quá ngắn trên CI chậm và quá dài trên máy nhanh. Polling cần có deadline rõ ràng và thông báo khi hết thời gian.

## 19. Phân biệt trạng thái trung gian hợp lệ và trạng thái cuối

Một workflow có thể đi qua PENDING, PROCESSING rồi SUCCEEDED. Nếu yêu cầu là eventual success, không assert SUCCEEDED ngay sau khi enqueue.

Test cần xác định:
- State nào được phép trong lúc xử lý.
- State nào là terminal.
- Deadline hoàn tất.
- Trạng thái lỗi hoặc timeout.
- Side effect được phép trong mỗi state.

Nếu deadline hết mà trạng thái vẫn PROCESSING, message nên nêu trạng thái cuối quan sát được, thời gian chờ và ID của workflow. Điều này giúp phân biệt consumer chậm với consumer không chạy.

## 20. Assertion cho exception và lỗi

Khi test lỗi, kiểm tra:
- Loại lỗi hoặc error code ổn định.
- Category/domain code.
- Field/resource liên quan.
- Retryability nếu là một phần của contract.
- Trạng thái dữ liệu sau lỗi.
- Side effect không được phép đã không xảy ra.

Không chỉ assert “có exception”. Bất kỳ exception nào cũng có thể làm test qua dù nguyên nhân sai.

~~~ts
let caughtError;
try {
  await cancelOrder(deliveredOrder.id);
} catch (error) {
  caughtError = error;
}

assert.ok(caughtError, "Cancelling a delivered order should be rejected");
assert.equal(caughtError.code, "ORDER_ALREADY_DELIVERED", "Cancellation should return the delivered-order error");

const savedOrder = await orderRepository.findById(deliveredOrder.id);
assert.equal(savedOrder.status, "DELIVERED", "Rejected cancellation must preserve the delivered state");
~~~

Nếu framework có matcher chuyên biệt cho exception, dùng matcher đó để kiểm tra loại và code. Không bắt mọi exception rồi bỏ qua để test không fail.

## 21. Assertion cho side effect và tương tác

Một số hợp đồng yêu cầu side effect cụ thể:
- Gửi đúng một email.
- Phát một event.
- Gọi payment provider với amount/currency đúng.
- Giải phóng một reservation.
- Không gọi dependency khi validation thất bại.

Trong trường hợp đó, spy/mock có thể giúp kiểm tra tương tác. Nhưng assertion nên tập trung vào nội dung có ý nghĩa và số lần cần thiết.

~~~ts
assert.equal(
  paymentGateway.captureCalls.length,
  1,
  "Order " + orderId + " should trigger exactly one payment capture"
);

assert.deepEqual(
  paymentGateway.captureCalls[0],
  { orderId, amountMinor: 250000, currency: "VND" },
  "Payment capture for order " + orderId + " should use the approved amount and currency"
);
~~~

Không assert thứ tự gọi mọi helper hoặc số lần gọi một method nội bộ nếu nó không phải hợp đồng. Nếu một request có thể retry, xác định tương tác nào được phép lặp và tương tác nào phải idempotent.

## 22. Soft assertions và thu thập nhiều lỗi

Soft assertion cho phép test tiếp tục sau một số lỗi để báo cáo nhiều sai lệch trong cùng một lượt. Dùng khi các điều kiện độc lập và việc tiếp tục vẫn an toàn.

Phù hợp:
- Kiểm tra nhiều field độc lập trong một response.
- Kiểm tra nhiều cột của một bản ghi đã được đọc thành công.
- Kiểm tra nhiều thành phần hiển thị độc lập trên một trang.

Không phù hợp:
- Tiếp tục nếu fixture hoặc trạng thái ban đầu không hợp lệ.
- Dùng giá trị từ assertion thất bại làm đầu vào cho bước sau.
- Tiếp tục gửi side effect sau khi điều kiện bảo vệ đã sai.

Thông báo của từng soft assertion vẫn phải có context riêng. Một báo cáo gồm mười lần “expected true” không dễ chẩn đoán hơn một assertion đầu tiên.

## 23. Custom matcher cho ngôn ngữ nghiệp vụ

Custom matcher có thể làm test dễ đọc nếu nó diễn đạt một khái niệm domain được dùng nhiều lần.

Ví dụ:

~~~ts
expect(order).toBePaid();
expect(reservation).toBeReleased();
expect(account).toHaveNonNegativeBalance();
~~~

Một matcher tốt cần:
- Tên mô tả điều kiện nghiệp vụ.
- Kiểm tra một khái niệm rõ ràng.
- Failure message có expected, actual và subject.
- Không che giấu assertion bên trong.
- Không phụ thuộc trạng thái toàn cục khó tái lập.
- Có test riêng cho chính matcher.

Ví dụ message:

~~~text
Expected reservation res-17 to be RELEASED after payment rejection.
Actual status: HELD.
Order: ord-104.
~~~

Không tạo matcher quá tổng quát như toBeCorrect hoặc toWork. Tên mơ hồ làm mất thông tin mà test cần truyền đạt.

## 24. Helper assertion và nguy cơ che mất stack trace

Helper dùng chung có thể chuẩn hóa thông báo và giảm lặp:

~~~ts
function assertOrderStatus(order, expectedStatus, context) {
  assert.equal(
    order.status,
    expectedStatus,
    "Order " + order.id + ": expected " + expectedStatus +
      ", got " + order.status + ". Context: " + context
  );
}
~~~

Helper cần giữ stack trace trỏ về test gọi nó nếu framework cho phép. Tránh catch assertion error rồi ném một error chung làm mất dòng test thất bại.

Đưa vào helper những quy tắc lặp lại và ổn định. Không tạo abstraction chỉ để rút ngắn một assertion đơn giản.

## 25. Dùng tên test và test ID làm một phần chẩn đoán

Failure message không phải nơi duy nhất mang ngữ cảnh. Tên test nên mô tả điều kiện và kết quả:

~~~text
Không tốt:
  should work
  test order

Tốt:
  rejects cancellation when the order is already delivered
  keeps one payment record when the capture event is redelivered
  returns validation details when quantity is outside the allowed range
~~~

Nếu dự án có requirement ID hoặc test case ID, giữ ID trong tên hoặc metadata report. Khi CI chạy song song, ID giúp liên kết failure tới yêu cầu và dữ liệu test.

Không nhồi toàn bộ expected result vào tên test. Tên cần ngắn đủ để đọc trong report; message bổ sung actual/context.

## 26. Parameterized test cần message nhận diện từng trường hợp

Khi chạy một test với nhiều input, mỗi case phải có nhãn rõ. Nếu không, CI có thể chỉ báo test template thất bại mà không cho biết bộ dữ liệu nào gây lỗi.

~~~ts
const cases = [
  { label: "zero quantity", quantity: 0, expected: "INVALID_QUANTITY" },
  { label: "negative quantity", quantity: -1, expected: "INVALID_QUANTITY" },
  { label: "valid quantity", quantity: 2, expected: null }
];

for (const testCase of cases) {
  test("create order: " + testCase.label, async () => {
    const result = await tryCreateOrder({ quantity: testCase.quantity });
    assert.equal(
      result.errorCode ?? null,
      testCase.expected,
      "Case " + testCase.label + ": quantity=" + testCase.quantity
    );
  });
}
~~~

Nhãn nên diễn đạt lớp tương đương hoặc biên được kiểm tra. Tránh chỉ dùng chỉ số 0, 1, 2 mà không cho biết ý nghĩa.

## 27. Property-based test và thông báo tái hiện

Property-based testing có thể sinh nhiều đầu vào. Khi một property thất bại, báo cáo cần giữ:
- Seed hoặc thông tin tái lập.
- Input đã shrink về trường hợp nhỏ nhất.
- Property bị vi phạm.
- Phiên bản generator/configuration nếu liên quan.

Ví dụ property: tổng các khoản phân bổ không vượt tổng hạn mức. Khi thất bại, message nên hiển thị danh sách giá trị nhỏ nhất đã shrink và tổng thực tế.

Không chỉ in “property failed”. Cần lưu seed và cách chạy lại để developer có thể tái hiện đúng trường hợp.

## 28. Snapshot assertion và khi nào nên tránh

Snapshot có ích khi cấu trúc lớn và thay đổi có chủ đích cần được review. Nhưng snapshot có thể che mất ý nghĩa của expected result nếu reviewer chỉ cập nhật snapshot để làm test xanh.

Nên dùng snapshot khi:
- Output có cấu trúc ổn định.
- Diff dễ đọc.
- Snapshot được review như thay đổi sản phẩm.
- Có assertion riêng cho invariant quan trọng.

Tránh snapshot khi:
- Object chứa timestamp, random ID hoặc metadata biến động.
- Output rất lớn và khó review.
- Chỉ một vài field có ý nghĩa nghiệp vụ.
- Snapshot dễ được cập nhật máy móc sau regression.

Với response lớn, có thể assert field quan trọng bằng matcher cụ thể và dùng snapshot cho phần còn lại nếu thực sự cần.

## 29. Tránh assertion brittle và over-specification

Test brittle thường thất bại vì chi tiết không thuộc hợp đồng:
- Assert toàn bộ object có nhiều metadata.
- Assert thứ tự collection không được cam kết.
- Assert câu chữ UI đã bản địa hóa.
- Assert timestamp chính xác từ system clock.
- Assert số lần gọi helper nội bộ.
- Assert CSS class hoặc DOM structure không ổn định.
- Assert log message thay vì error code.

Hãy hỏi: nếu implementation được refactor nhưng người dùng vẫn nhận đúng hành vi, test có nên tiếp tục pass không? Nếu câu trả lời là có, assertion đang kiểm tra quá sâu vào nội bộ.

Không làm assertion lỏng đến mức bỏ qua lỗi. Mục tiêu là kiểm tra chính xác phần thuộc hợp đồng, bỏ qua phần không có ý nghĩa.

## 30. Kiểm tra localization và error message

Nếu sản phẩm hỗ trợ nhiều ngôn ngữ, câu chữ hiển thị có thể khác nhau nhưng mã lỗi hoặc semantics vẫn giữ nguyên.

Test API nên ưu tiên error code và field path ổn định. UI localization test có thể kiểm tra text theo locale cụ thể, nhưng cần nêu locale trong tên test và context.

Ví dụ:
- API trả code INVALID_QUANTITY ở mọi locale.
- UI tiếng Việt hiển thị thông điệp tiếng Việt đã được phê duyệt.
- UI tiếng Anh hiển thị thông điệp tiếng Anh tương ứng.

Không assert một câu tiếng Việt trong test chạy trên locale tiếng Anh. Không dùng substring quá chung có thể khớp nhầm thông báo khác.

## 31. Assertion bảo mật và quyền truy cập

Test authorization cần kiểm tra cả điều được phép và điều bị cấm:
- User có role phù hợp đọc được resource.
- User không có quyền nhận lỗi phù hợp.
- Response không chứa dữ liệu bị cấm.
- Không có side effect khi request bị từ chối.
- Resource của tenant khác không bị lộ qua error message.

Ví dụ:

~~~ts
assert.equal(response.status, 403, "User without billing permission must be denied");
assert.equal(response.body.invoice, undefined, "Denied response must not expose invoice data");

const exportCount = await auditRepository.countByAction("INVOICE_EXPORTED");
assert.equal(exportCount, 0, "Denied export must not create an export audit event");
~~~

Thông báo chẩn đoán trong CI có thể dùng fixture ID giả lập. Không đưa dữ liệu cá nhân hoặc token thật vào message.

## 32. Chẩn đoán test bất đồng bộ và race condition

Khi assertion thất bại trong workflow bất đồng bộ, context quan trọng gồm:
- Entity ID.
- Event/request ID.
- Sequence/version hoặc offset.
- Trạng thái trước và sau.
- Deadline đã chờ.
- Số lần polling/retry.
- Consumer hoặc worker liên quan.

Ví dụ:

~~~text
Order ord-test-8 did not reach PAID before the 5s deadline.
Last observed status: PAYMENT_PENDING
Expected status:      PAID
Payment event:        evt-test-19
Last poll:            20
~~~

Không ghi payload nhạy cảm hoặc token. Nếu cần thêm dữ liệu, lưu trace/artifact có kiểm soát và đưa reference vào failure report.

## 33. Tách lỗi assertion khỏi lỗi setup

Một assertion chỉ có ý nghĩa khi Arrange và Act đã hoàn thành đúng. Nếu không tạo được fixture, không kết nối được database hoặc không đăng nhập được test user, đừng biến lỗi setup thành một kết quả nghiệp vụ.

Phân loại:
- Setup failure: môi trường hoặc fixture không sẵn sàng.
- Action failure: hành động không hoàn tất theo contract.
- Assertion failure: kết quả khác expected.
- Teardown failure: cleanup không hoàn tất.

Report nên giữ loại lỗi và stack trace tương ứng. Không bắt lỗi setup rồi tiếp tục assertion trên giá trị null vì điều đó tạo ra lỗi thứ cấp gây nhiễu.

## 34. Quy tắc viết message cho các tình huống phổ biến

| Tình huống | Message cần có |
|---|---|
| Scalar mismatch | Subject, expected, actual |
| Object mismatch | Field khác biệt và giá trị hai phía |
| Collection mismatch | Missing, unexpected, duplicate, count |
| API error | Method/path, status, error code, request ID |
| Database state | Entity ID, expected state, actual state, transaction context |
| UI mismatch | Page/role/label, action, expected visible state |
| Async timeout | Entity/event ID, deadline, last observed state, attempt count |
| Permission failure | Role/context giả lập, expected access, actual response |
| Compatibility failure | Combination ID, version/config fingerprint |

Thông báo nên dùng thuật ngữ thống nhất với domain và test report. Không dùng những từ chung như “wrong”, “bad” hoặc “failed” mà thiếu điều kiện cụ thể.

## 35. Ví dụ tổng hợp: test thanh toán một đơn hàng

Yêu cầu: khi payment capture thành công, order chuyển sang PAID, có đúng một payment record và phát một OrderPaid event. Khi cùng event được giao lại, trạng thái và side effect không thay đổi thêm.

~~~ts
test("redelivered capture event does not duplicate payment effects", async () => {
  const order = await createPendingOrder({ totalMinor: 250000 });
  const event = paymentCapturedEvent({
    eventId: "evt-test-42",
    orderId: order.id,
    paymentId: "pay-test-18",
    amountMinor: 250000
  });

  await consumer.handle(event);
  await consumer.handle(event);

  const savedOrder = await orderRepository.findById(order.id);
  const payments = await paymentRepository.findByOrderId(order.id);
  const paidEvents = await eventRecorder.findByTypeAndAggregate("OrderPaid", order.id);

  assert.equal(
    savedOrder.status,
    "PAID",
    "Order " + order.id + " should remain PAID after duplicate PaymentCaptured delivery"
  );
  assert.equal(
    payments.length,
    1,
    "Order " + order.id + " should have one payment record; actual count=" + payments.length
  );
  assert.equal(
    paidEvents.length,
    1,
    "Order " + order.id + " should emit OrderPaid once; actual count=" + paidEvents.length
  );
});
~~~

Test này có ba assertion độc lập: trạng thái order, số payment record và số event. Nếu một assertion thất bại, message chỉ ra invariant cụ thể. Test cũng đọc dữ liệu sau consumer xử lý thay vì chỉ kiểm tra return value.

## 36. Những lỗi thường gặp khi thiết kế assertion

1. **Message chỉ nói assertion failed.** Không có expected/actual/context.
2. **Assert một biểu thức boolean lớn.** Không biết điều kiện con nào sai.
3. **Assert chi tiết nội bộ.** Test gãy khi refactor dù hành vi vẫn đúng.
4. **Deep equality toàn object.** Metadata không thuộc hợp đồng gây false failure.
5. **Bỏ qua thứ tự có ý nghĩa.** Sort collection dù ordering là yêu cầu.
6. **Assert thứ tự không được cam kết.** Test brittle giữa các lần chạy.
7. **Dùng tolerance tùy tiện.** Che sai số vượt mức cho phép.
8. **Dùng system clock trực tiếp.** Test phụ thuộc thời gian thực.
9. **Chỉ assert có exception.** Bỏ qua loại lỗi và trạng thái sau lỗi.
10. **Chỉ assert HTTP status.** Bỏ qua error code, field và side effect.
11. **Chỉ assert object trong memory.** Không chứng minh dữ liệu đã commit.
12. **Dùng sleep cho eventual assertion.** Không xác định và khó chẩn đoán.
13. **Soft assert sau khi setup đã hỏng.** Tạo nhiều lỗi thứ cấp.
14. **Helper nuốt stack trace.** Report không trỏ tới test thật.
15. **Message chứa secret hoặc dữ liệu nhạy cảm.** Log CI trở thành nguồn rò rỉ.
16. **Parameterized test không có case label.** Khó tìm input gây lỗi.
17. **Snapshot khổng lồ không được review.** Regression có thể bị cập nhật qua loa.
18. **Không lưu seed của property test.** Không tái hiện được input đã làm lỗi.

## 37. Checklist assertion cụ thể và thông báo chẩn đoán

- [ ] Expected result xuất phát từ requirement hoặc business rule.
- [ ] Assertion kiểm tra hành vi quan sát được.
- [ ] Mỗi assertion mô tả một điều kiện có ý nghĩa.
- [ ] Phép so sánh phù hợp với kiểu dữ liệu.
- [ ] Numeric tolerance và time boundary có căn cứ.
- [ ] Failure message có subject, expected và actual.
- [ ] Context gồm ID hoặc action cần thiết để tái hiện.
- [ ] Collection diff chỉ ra phần tử thiếu/thừa/trùng.
- [ ] Object assertion chỉ kiểm tra field thuộc contract.
- [ ] API assertion kiểm tra status, error code và semantics cần thiết.
- [ ] Database assertion đọc dữ liệu đã lưu tại boundary phù hợp.
- [ ] UI assertion dùng trạng thái người dùng quan sát được.
- [ ] Async assertion có deadline và last observed state.
- [ ] Exception assertion kiểm tra loại/mã lỗi và state sau lỗi.
- [ ] Side effect được kiểm tra khi thuộc hợp đồng.
- [ ] Soft assertion chỉ dùng khi các điều kiện độc lập.
- [ ] Custom matcher có message và test riêng.
- [ ] Parameterized/property test giữ nhãn và seed tái lập.
- [ ] Message không chứa secret hoặc dữ liệu nhạy cảm.
- [ ] Setup, action, assertion và teardown failure được phân biệt.

## 38. Bài tập áp dụng

Một dịch vụ tạo đơn hàng có yêu cầu:
- Request hợp lệ tạo order ở trạng thái PENDING_PAYMENT.
- Quantity phải lớn hơn 0.
- Tổng tiền bằng tổng các dòng hàng cộng phí giao hàng trừ giảm giá.
- PaymentCaptured chuyển order sang PAID.
- Event duplicate không tạo payment record hoặc OrderPaid event thứ hai.
- Người không có quyền không được xem invoice.

Hãy thiết kế assertion cho các trường hợp:

1. Quantity bằng 0.
2. Request thiếu customer ID.
3. Tạo đơn thành công với hai dòng hàng.
4. Tổng tiền bị tính sai một đơn vị nhỏ nhất.
5. Payment capture thành công.
6. PaymentCaptured được giao lại.
7. Consumer không hoàn tất trước deadline.
8. User không có quyền đọc invoice.

Với mỗi test, ghi:
- Requirement/test ID.
- Expected result.
- Điểm quan sát.
- Assertion cụ thể.
- Failure message có expected, actual và context.
- Dữ liệu nào được phép hiển thị trong CI report.

**Tiêu chí tự đánh giá:** Assertion kiểm tra đúng contract; thông báo chỉ ra subject và sai lệch; không phụ thuộc implementation không ổn định; test async có deadline; side effect và trạng thái lưu được xác minh; lỗi có thể truy vết và tái hiện.

Assertion là phần kết luận của một test case. Khi điều kiện kiểm tra cụ thể, điểm quan sát đúng và failure message chỉ rõ expected, actual cùng context, kết quả CI không chỉ cho biết test đỏ mà còn cung cấp bằng chứng để xác định hành vi nào đã sai và bắt đầu điều tra ở đâu.

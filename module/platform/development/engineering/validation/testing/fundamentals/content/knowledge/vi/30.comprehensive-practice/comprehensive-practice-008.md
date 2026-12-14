# Tạo tình huống báo lỗi sai hoặc bỏ sót lỗi để xem lại assertion

**Chương:** Thực hành tổng hợp  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt test báo lỗi sai dù hành vi đáp ứng đặc tả với test PASS nhưng bỏ sót defect.
2. Giải thích vai trò của assertion và test oracle trong việc đánh giá kết quả.
3. Nhận diện assertion yếu, assertion quá đặc thù và oracle sai.
4. Thiết kế negative checks để xác minh hành vi bị cấm và side effect không được xảy ra.
5. Viết exception assertion kiểm tra đúng loại lỗi, mã lỗi và trạng thái sau lỗi.
6. Đánh giá độ nhạy của test bằng mutation testing và các thay đổi hành vi có chủ đích.
7. Chẩn đoán một test FAIL bằng cách kiểm tra expected, actual, fixture, contract và môi trường.
8. Cải thiện test theo hướng kiểm tra hành vi quan sát được thay vì chi tiết triển khai không ổn định.
9. Chuyển một tình huống test báo sai hoặc bỏ sót lỗi thành bộ assertion có giá trị.

## 1. Khi test báo lỗi sai hoặc bỏ sót lỗi

Một test có giá trị không chỉ chạy được mà còn phải phân biệt được hành vi đúng và hành vi sai theo yêu cầu.

Có hai tình huống đối lập:

- **Báo lỗi sai (false failure):** test báo FAIL dù hành vi sản phẩm đáp ứng đặc tả. Nguyên nhân có thể nằm ở expected lỗi thời, oracle sai, fixture không đúng hoặc assertion kiểm tra chi tiết không thuộc hợp đồng.
- **Bỏ sót lỗi (missed defect):** sản phẩm có defect nhưng test vẫn PASS. Nguyên nhân thường là assertion quá yếu, không kiểm tra negative behavior, dùng oracle cùng sai lầm với implementation hoặc không quan sát side effect quan trọng.

Ví dụ, API hủy đơn trả về trạng thái chấp nhận yêu cầu hủy, tạo một yêu cầu hoàn tiền đang chờ xử lý. Test có thể báo FAIL chỉ vì câu thông báo được đổi từ “Đã hủy đơn thành công” thành “Yêu cầu hủy đã được tiếp nhận”, dù mã kết quả và trạng thái nghiệp vụ vẫn đúng. Đây là false failure do assertion quá đặc thù.

Ở chiều ngược lại, test chỉ kiểm tra HTTP status thuộc nhóm 2xx. API trả 202 nhưng không tạo refund request. Test vẫn PASS dù một side effect bắt buộc bị thiếu. Đây là missed defect do assertion yếu.

### 1.1. Hai câu hỏi phải trả lời

Khi test FAIL:

1. Expected có đúng với requirement/contract hiện hành không?
2. Actual có thực sự vi phạm expected đó không?

Khi test PASS:

1. Test đã kiểm tra mọi hậu điều kiện quan trọng chưa?
2. Nếu cố ý loại bỏ một hành vi bắt buộc, assertion có làm test FAIL không?

Hai câu hỏi này giúp đánh giá cả tính đúng đắn lẫn độ nhạy của test.

## 2. Assertion, expected, actual và test oracle

### 2.1. Assertion là gì?

Assertion là phép kiểm tra một điều kiện về kết quả, trạng thái hoặc tương tác. Assertion so sánh điều quan sát được với điều test mong đợi.

Một assertion có thể kiểm tra:

- Giá trị trả về của hàm.
- HTTP status, response code hoặc response schema.
- Trạng thái dữ liệu sau thao tác.
- Sự hiện diện hoặc vắng mặt của một bản ghi.
- Một side effect có xảy ra đúng số lần hay không.
- Một exception có đúng loại và đúng điều kiện hay không.
- Một bất biến có còn đúng sau thao tác hay không.

Ví dụ:

~~~typescript
expect(shippingFee(500000, false)).toBe(0);
~~~

Assertion chỉ có ý nghĩa khi expected là đúng và đầu vào tạo ra điều kiện cần kiểm tra.

### 2.2. Expected và actual

- **Expected:** kết quả được suy ra từ requirement, acceptance criteria, contract hoặc quy tắc nghiệp vụ đã được xác nhận.
- **Actual:** kết quả thật được thu từ lần thực thi test.

Test thất bại khi actual không thỏa expected. Nhưng nếu expected sai, test có thể báo lỗi sai dù actual hợp lệ.

### 2.3. Test oracle là gì?

Test oracle là nguồn hoặc phương pháp dùng để quyết định kết quả nào được xem là đúng. Oracle có thể là:

- Acceptance criteria đã được xác nhận.
- API/schema contract.
- Bảng quyết định nghiệp vụ.
- Công thức độc lập được suy ra từ quy tắc.
- Bất biến hoặc thuộc tính tổng quát.
- Kết quả chuẩn đã được chuyên gia xác minh.

Oracle yếu hoặc sai có thể làm test báo sai hoặc bỏ sót defect. Một expected được sao chép từ chính implementation đang kiểm tra không phải oracle độc lập đáng tin cậy.

### 2.4. Assertion không thay thế requirement

Việc viết một dòng assertion không làm expected trở thành đúng. Trước khi thêm assertion, cần xác định:

1. Quy tắc nào đang được kiểm tra?
2. Nguồn nào xác nhận quy tắc đó?
3. Giá trị hoặc trạng thái nào quan sát được?
4. Điều gì phải không xảy ra?
5. Điều kiện biên nào có thể đổi kết quả?

## 3. Tình huống xuyên suốt: hủy đơn và hoàn tiền

Giả sử đặc tả đã được xác nhận:

- Chủ đơn được gửi yêu cầu hủy khi đơn chưa chuyển sang SHIPPED.
- Nếu đơn đã thanh toán, hệ thống tạo refund request.
- Khi refund chưa được provider xác nhận, đơn có trạng thái CANCELLED_REFUND_PENDING.
- Cùng một yêu cầu hủy được gửi lại với cùng idempotency key không tạo refund thứ hai.
- Đơn SHIPPED không được hủy và không được tạo refund từ thao tác này.
- Response trả mã kết quả ổn định; nội dung thông báo dành cho người dùng có thể được bản địa hóa hoặc điều chỉnh.

API có thể trả một response như:

~~~json
{
  "code": "CANCELLATION_ACCEPTED",
  "orderStatus": "CANCELLED_REFUND_PENDING",
  "refundStatus": "PENDING",
  "message": "Yêu cầu hủy đã được tiếp nhận"
}
~~~

Các trường code và trạng thái là phần contract trong ví dụ. Message có thể thay đổi theo ngôn ngữ hoặc cách diễn đạt nếu đặc tả không cam kết chuỗi chính xác.

Tình huống này có đủ điều kiện để minh họa:

- Test FAIL giả vì so sánh nguyên văn message.
- Test PASS giả vì chỉ kiểm tra response có tồn tại.
- Test dùng oracle sai khi tự gọi lại hàm tính expected của production.
- Test thiếu negative checks cho đơn chưa thanh toán hoặc đã giao.
- Test không xác minh exception và hậu điều kiện khi thao tác bị từ chối.

## 4. Assertion yếu: test chạy nhưng không bảo vệ hành vi

Assertion yếu chấp nhận quá nhiều kết quả. Nó có thể PASS trong khi hành vi quan trọng bị sai hoặc thiếu.

### 4.1. Chỉ kiểm tra response tồn tại

~~~typescript
const response = await cancelOrder(orderId);
expect(response).toBeTruthy();
~~~

Test này chỉ chứng minh hàm trả về một giá trị truthy. Nó không chứng minh:

- Request được chấp nhận đúng hay bị từ chối.
- Đơn chuyển sang trạng thái nào.
- Refund request có được tạo không.
- Refund có bị tạo trùng không.
- Người không có quyền có bị từ chối không.

### 4.2. Chỉ kiểm tra status thuộc nhóm thành công

~~~typescript
const response = await api.cancelOrder(orderId);
expect(response.status).toBeGreaterThanOrEqual(200);
expect(response.status).toBeLessThan(300);
~~~

Một response 200 hoặc 202 đều có thể thỏa assertion, nhưng test chưa xác minh ý nghĩa của kết quả. Nếu contract yêu cầu 202 cho xử lý bất đồng bộ, test nên kiểm tra chính xác status và nội dung ổn định theo contract.

### 4.3. Chỉ kiểm tra số lượng lớn hơn không

~~~typescript
expect(await refundRepository.count()).toBeGreaterThan(0);
~~~

Nếu database đã có refund từ test trước, assertion vẫn PASS dù lần hủy hiện tại không tạo refund. Nếu hệ thống tạo hai refund, assertion cũng PASS.

Nên cô lập dữ liệu và kiểm tra đúng refund liên quan đến order, đúng trạng thái và đúng số lượng.

### 4.4. Chỉ kiểm tra không ném lỗi

~~~typescript
await expect(cancelOrder(orderId)).resolves.not.toThrow();
~~~

Với một hàm async trả response, assertion này không xác minh status, state hay side effect. Hơn nữa, một số matcher chỉ có ý nghĩa với Promise rejection hoặc hàm đồng bộ; cần dùng đúng matcher cho API của framework.

### 4.5. Dấu hiệu nhận biết assertion yếu

- Chỉ kiểm tra object tồn tại.
- Chỉ kiểm tra một status chung như 2xx.
- Chỉ kiểm tra mảng không rỗng.
- Chỉ kiểm tra số lượng lớn hơn 0 mà không cô lập dữ liệu.
- Chỉ kiểm tra một field trong khi requirement có nhiều hậu điều kiện.
- Không kiểm tra trạng thái cuối.
- Không kiểm tra side effect bắt buộc.
- Không kiểm tra điều gì không được xảy ra.

## 5. Assertion quá đặc thù: test FAIL vì chi tiết không thuộc hợp đồng

Assertion quá đặc thù ràng buộc test vào cách triển khai hoặc cách trình bày không được requirement cam kết. Khi chi tiết đó thay đổi nhưng hành vi nghiệp vụ vẫn đúng, test báo FAIL giả.

### 5.1. So sánh nguyên văn thông báo

~~~typescript
expect(response.body.message).toBe("Đã hủy đơn thành công");
~~~

Nếu message được đổi thành “Yêu cầu hủy đã được tiếp nhận” để phản ánh refund bất đồng bộ, test FAIL dù code và trạng thái nghiệp vụ đúng.

Nếu contract chỉ cam kết code và state, hãy kiểm tra các field đó:

~~~typescript
expect(response.body).toMatchObject({
  code: "CANCELLATION_ACCEPTED",
  orderStatus: "CANCELLED_REFUND_PENDING",
  refundStatus: "PENDING"
});
~~~

Nếu nội dung thông báo là yêu cầu pháp lý hoặc acceptance criterion, khi đó cần assertion nội dung tương ứng. Mức độ cụ thể phải xuất phát từ contract, không phải sở thích của người viết test.

### 5.2. So sánh ID được sinh tự động

~~~typescript
expect(response.body.refundId).toBe("refund-1001");
~~~

Nếu ID là giá trị được sinh ngẫu nhiên hoặc theo sequence, việc hardcode có thể làm test mong manh. Thay vào đó, xác minh ID có định dạng hợp lệ, được trả về và liên kết tới đúng order/refund record.

### 5.3. So sánh timestamp chính xác

~~~typescript
expect(response.body.createdAt).toBe("2026-12-14T00:00:00.000Z");
~~~

Nếu thời gian không được cố định qua clock injection, assertion này phụ thuộc đồng hồ, timezone và độ chính xác. Có thể kiểm tra timestamp parse được, nằm trong khoảng cho phép hoặc đúng với fixed clock của test.

### 5.4. Kiểm tra thứ tự nội bộ không có ý nghĩa

Một test có thể yêu cầu logger được gọi trước repository hoặc một private helper chạy đúng số lần. Nếu thứ tự đó không thuộc hành vi công khai, refactor có thể làm test FAIL mà không thay đổi chức năng.

Chỉ kiểm tra thứ tự tương tác khi thứ tự là một phần của hợp đồng, ví dụ:

- Phải kiểm tra quyền trước khi thực hiện side effect.
- Phải reserve inventory trước khi xác nhận order.
- Không được capture payment trước khi xác minh điều kiện bắt buộc.

### 5.5. Khi nào assertion cụ thể là cần thiết?

Assertion chính xác không phải lúc nào cũng xấu. Nó cần thiết khi đặc tả cam kết:

- Mã lỗi cụ thể.
- Thứ tự ưu tiên cụ thể.
- Định dạng dữ liệu hoặc schema.
- Thời hạn tối đa.
- Số lần side effect.
- Nội dung thông báo bắt buộc.

Nguyên tắc là kiểm tra đúng mức độ mà hợp đồng cam kết.

## 6. Wrong oracle: expected được tính sai

Wrong oracle xảy ra khi test dùng nguồn expected không đúng, không độc lập hoặc không còn phù hợp với đặc tả.

### 6.1. Dùng lại chính hàm production để tính expected

~~~typescript
const expected = calculateRefundAmount(order);
const actual = await refundService.createRefund(order);
expect(actual.amount).toBe(expected);
~~~

Nếu calculateRefundAmount có defect, test có thể lặp lại cùng lỗi và vẫn PASS. Expected và actual không độc lập.

### 6.2. Sửa oracle theo actual để test xanh

Một anti-pattern là thấy test FAIL rồi sửa expected bằng đúng giá trị actual mà không xác minh requirement. Điều này có thể biến defect thành hành vi được chấp nhận trên giấy.

Trước khi đổi expected, phải xác định:

- Requirement có thay đổi không?
- Test setup có đúng không?
- Actual có phù hợp contract không?
- Có bằng chứng độc lập nào xác nhận kết quả?

### 6.3. Tạo oracle độc lập

Có thể dùng:

- Bảng quyết định được Product Owner xác nhận.
- Công thức tính độc lập từ requirement.
- Fixture đã được review.
- Ví dụ tính tay với số nhỏ.
- Một implementation tham chiếu đơn giản nhưng độc lập.
- Bất biến không phụ thuộc chi tiết code.

Ví dụ:

~~~typescript
// Quy tắc đã xác nhận: refund bằng tổng số tiền đã capture.
// Fixture dùng số nhỏ để expected có thể kiểm tra độc lập.
const expectedRefundAmount = 125000;

const result = await refundService.createRefund(paidOrderFixture);

expect(result.amount).toBe(expectedRefundAmount);
~~~

### 6.4. Oracle dựa trên dữ liệu tham chiếu

Với phép tính phức tạp, có thể dùng bảng ví dụ đã được nghiệp vụ xác nhận. Cần version hóa dữ liệu tham chiếu và ghi nguồn. Nếu bảng expected được sinh bằng cùng code đang test, nó không còn độc lập.

## 7. Thiếu negative checks: không kiểm tra điều không được xảy ra

Nhiều test chỉ xác minh hành động thành công. Nhưng một phần quan trọng của hành vi đúng là hệ thống phải từ chối hoặc không tạo side effect trong điều kiện không hợp lệ.

### 7.1. Negative check là gì?

Negative check xác minh một hành vi không xảy ra hoặc một điều kiện bị từ chối:

- Người không có quyền không đọc được dữ liệu.
- Đơn đã giao không bị hủy.
- Refund không được tạo cho đơn chưa thanh toán.
- Retry không tạo giao dịch thứ hai.
- Request invalid không ghi dữ liệu.
- Dependency lỗi không làm trạng thái chuyển sang thành công.

### 7.2. Kiểm tra trạng thái không đổi

~~~typescript
const before = await orderRepository.findById(shippedOrder.id);

await expect(
  cancelService.cancel(shippedOrder.id, ownerId)
).rejects.toBeInstanceOf(OrderNotCancellableError);

const after = await orderRepository.findById(shippedOrder.id);
expect(after.status).toBe(before.status);
~~~

Chỉ kiểm tra exception chưa đủ nếu hệ thống có thể thay đổi dữ liệu trước khi ném lỗi. Hậu điều kiện cần xác minh trạng thái không bị biến đổi ngoài ý muốn.

### 7.3. Kiểm tra side effect không xảy ra

~~~typescript
const refundCountBefore = await refundRepository.countForOrder(unpaidOrder.id);

await cancelService.cancel(unpaidOrder.id, ownerId);

const refundCountAfter = await refundRepository.countForOrder(unpaidOrder.id);
expect(refundCountAfter).toBe(refundCountBefore);
~~~

Nếu contract yêu cầu không tạo refund cho đơn chưa thanh toán, assertion này trực tiếp kiểm tra hậu điều kiện.

### 7.4. Kiểm tra request lặp

~~~typescript
await cancelService.cancel(paidOrder.id, ownerId, idempotencyKey);
await cancelService.cancel(paidOrder.id, ownerId, idempotencyKey);

expect(await refundRepository.countForOrder(paidOrder.id)).toBe(1);
~~~

Trong test thật, cần cô lập dữ liệu cho order và xác minh cả hai response phù hợp contract. Không chỉ kiểm tra số lần gọi một private method.

### 7.5. Negative check cần đúng phạm vi

Không nên kiểm tra mọi method nội bộ đều không được gọi. Chỉ kiểm tra side effect có ý nghĩa với người dùng hoặc contract, chẳng hạn không tạo refund, không thay đổi order, không phát event thanh toán thành công.

## 8. Exception assertions: kiểm tra lỗi chính xác

Một exception assertion tốt xác minh hệ thống từ chối đúng loại thao tác, trả lỗi theo contract và giữ trạng thái an toàn.

### 8.1. Kiểm tra loại exception

Với hàm đồng bộ:

~~~typescript
expect(() => parseOrderId("")).toThrow(InvalidOrderIdError);
~~~

Với hàm bất đồng bộ:

~~~typescript
await expect(
  cancelService.cancel(shippedOrder.id, ownerId)
).rejects.toBeInstanceOf(OrderNotCancellableError);
~~~

Phải await Promise assertion. Nếu bỏ await, test runner có thể kết thúc trước khi kiểm tra rejection.

### 8.2. Kiểm tra error code thay vì message không ổn định

~~~typescript
await expect(
  cancelService.cancel(shippedOrder.id, ownerId)
).rejects.toMatchObject({
  code: "ORDER_NOT_CANCELLABLE"
});
~~~

Nếu contract cam kết message chính xác, có thể kiểm tra message. Nếu message có thể được bản địa hóa hoặc điều chỉnh, ưu tiên error code, type và dữ liệu có ý nghĩa.

### 8.3. Tránh try/catch nuốt lỗi

Test sau có thể PASS sai nếu không có exception:

~~~typescript
try {
  await cancelService.cancel(shippedOrder.id, ownerId);
} catch (error) {
  expect(error).toBeInstanceOf(OrderNotCancellableError);
}
~~~

Nếu hàm không ném lỗi, khối catch không chạy và test có thể kết thúc mà không có assertion nào. Nếu cần dùng try/catch, phải fail rõ khi không có exception:

~~~typescript
let caught: unknown;
try {
  await cancelService.cancel(shippedOrder.id, ownerId);
} catch (error) {
  caught = error;
}

expect(caught).toBeInstanceOf(OrderNotCancellableError);
~~~

Ưu tiên matcher rejects của framework khi phù hợp vì nó diễn đạt ý định rõ hơn.

### 8.4. Kiểm tra cả trạng thái sau exception

Đối với thao tác có side effect, cần xác minh:

- Order vẫn ở trạng thái cũ nếu bị từ chối.
- Không có refund record mới.
- Không có event thành công.
- Không có inventory adjustment trái phép.
- Audit log ghi nhận hành động bị từ chối nếu đặc tả yêu cầu.

### 8.5. Không chấp nhận bất kỳ exception nào

~~~typescript
await expect(action()).rejects.toThrow();
~~~

Assertion này chỉ kiểm tra có lỗi xảy ra. Nó có thể PASS vì NullReferenceError, timeout hoặc lỗi cấu hình dù test đang mong ForbiddenError. Hãy kiểm tra loại lỗi hoặc mã lỗi cụ thể theo contract.

## 9. Before/after: test báo lỗi sai do assertion quá chặt

### 9.1. Test ban đầu

~~~typescript
test("hủy đơn đã thanh toán", async () => {
  const response = await api.cancelOrder(paidOrder.id);

  expect(response.status).toBe(202);
  expect(response.body.message).toBe("Đã hủy đơn thành công");
  expect(response.body.refundId).toBe("refund-1001");
});
~~~

Test FAIL sau khi đội sản phẩm thay message thành “Yêu cầu hủy đã được tiếp nhận” và ID được sinh theo sequence khác. Tuy nhiên:

- Status vẫn là 202.
- Code vẫn là CANCELLATION_ACCEPTED.
- Order vẫn là CANCELLED_REFUND_PENDING.
- Refund request vẫn được tạo đúng một lần.

Nếu message và ID không được contract cố định, đây là false failure.

### 9.2. Test sau khi cải thiện

~~~typescript
test("chấp nhận hủy đơn đã thanh toán và tạo refund pending", async () => {
  const response = await api.cancelOrder(paidOrder.id);

  expect(response.status).toBe(202);
  expect(response.body).toMatchObject({
    code: "CANCELLATION_ACCEPTED",
    orderStatus: "CANCELLED_REFUND_PENDING",
    refundStatus: "PENDING"
  });

  const refunds = await refundRepository.findByOrderId(paidOrder.id);
  expect(refunds).toHaveLength(1);
  expect(refunds[0].amount).toBe(125000);
  expect(refunds[0].status).toBe("PENDING");
});
~~~

Test mới kiểm tra response contract và trạng thái refund thực tế. Nó không phụ thuộc message hoặc ID được sinh nếu các chi tiết đó không thuộc hợp đồng. Fixture và repository phải được cô lập theo test để số lượng refund không bị ảnh hưởng bởi lần chạy trước.

## 10. Before/after: test bỏ sót defect do assertion yếu

### 10.1. Defect giả định

Một thay đổi trong service cập nhật order thành CANCELLED_REFUND_PENDING nhưng quên tạo refund request. API vẫn trả 202 và code CANCELLATION_ACCEPTED.

### 10.2. Test ban đầu

~~~typescript
test("hủy đơn đã thanh toán", async () => {
  const response = await api.cancelOrder(paidOrder.id);

  expect(response.status).toBeGreaterThanOrEqual(200);
  expect(response.status).toBeLessThan(300);
  expect(response.body).toBeTruthy();
});
~~~

Test PASS dù refund bị thiếu. Assertion không kiểm tra điều kiện cốt lõi.

### 10.3. Test sau khi cải thiện

~~~typescript
test("hủy đơn đã thanh toán phải tạo đúng một refund request", async () => {
  const response = await api.cancelOrder(paidOrder.id);

  expect(response.status).toBe(202);
  expect(response.body.code).toBe("CANCELLATION_ACCEPTED");

  const updatedOrder = await orderRepository.findById(paidOrder.id);
  expect(updatedOrder.status).toBe("CANCELLED_REFUND_PENDING");

  const refunds = await refundRepository.findByOrderId(paidOrder.id);
  expect(refunds).toHaveLength(1);
  expect(refunds[0]).toMatchObject({
    orderId: paidOrder.id,
    amount: 125000,
    status: "PENDING"
  });
});
~~~

Nếu service bỏ tạo refund request, assertion về số lượng refund hoặc record sẽ FAIL. Test đã trở nên nhạy hơn với defect thực sự.

## 11. Bộ negative checks cho tình huống hủy đơn

Happy path chỉ kiểm tra một phần hành vi. Cần bổ sung các trường hợp bị từ chối hoặc không được tạo side effect.

| Tình huống | Expected response/error | Trạng thái order | Refund side effect |
|---|---|---|---|
| Chủ đơn hủy đơn đã thanh toán, chưa giao | Accepted | CANCELLED_REFUND_PENDING | Tạo đúng một refund request |
| Chủ đơn hủy đơn chưa thanh toán | Accepted theo contract | CANCELLED | Không tạo refund |
| Chủ đơn hủy đơn đã SHIPPED | ORDER_NOT_CANCELLABLE | Giữ SHIPPED | Không tạo refund |
| Người khác hủy đơn | FORBIDDEN | Không đổi | Không tạo refund |
| Gửi lại cùng idempotency key | Kết quả nhất quán | Không tạo chuyển trạng thái lặp | Vẫn chỉ một refund |
| Provider trả lỗi sau khi request refund | Trạng thái lỗi/chờ theo contract | Không giả vờ hoàn tiền thành công | Có record để retry/đối soát nếu được quy định |

Mỗi expected cần được xác nhận từ đặc tả. Bảng này là cấu trúc kiểm tra, không tự thay thế quyết định nghiệp vụ.

## 12. Mutation testing và độ nhạy của test

Mutation testing đánh giá khả năng test phát hiện thay đổi nhỏ nhưng có chủ đích trong mã nguồn. Công cụ tạo các phiên bản biến đổi (mutants), chạy test và xem test có phát hiện sự thay đổi đó hay không.

### 12.1. Mutation là gì?

Ví dụ code:

~~~typescript
function canCancel(order: Order): boolean {
  return order.status !== "SHIPPED";
}
~~~

Một mutant có thể thay đổi toán tử:

~~~typescript
function canCancel(order: Order): boolean {
  return order.status === "SHIPPED";
}
~~~

Mutant đã đảo điều kiện. Nếu test cho SHIPPED vẫn PASS, bộ test có thể thiếu assertion hoặc chưa có negative case.

### 12.2. Killed và survived mutants

- **Killed mutant:** test FAIL khi chạy trên mã đã bị biến đổi. Bộ test đã phát hiện thay đổi đó.
- **Survived mutant:** test vẫn PASS. Có thể test thiếu assertion, thiếu input hoặc thay đổi không ảnh hưởng hành vi được quan sát.
- **Equivalent mutant:** thay đổi mã nhưng không làm thay đổi hành vi có thể quan sát trong miền liên quan. Mutant này không thể bị test hợp lệ phát hiện.
- **Invalid mutant:** phiên bản biến đổi không thể build hoặc chạy vì lý do không liên quan đến hành vi cần kiểm tra.

Không nên coi mọi survived mutant là bằng chứng test kém mà chưa xem thay đổi có ý nghĩa hay tương đương.

### 12.3. Mutation score

Một cách tính phổ biến:

\[
\text{Mutation Score} =
\frac{\text{Killed Mutants}}
{\text{Valid Mutants} - \text{Equivalent Mutants}}
\times 100\%
\]

Định nghĩa chính xác có thể khác theo công cụ, đặc biệt cách xử lý timeout, no-coverage và mutant không hợp lệ. Cần dùng quy ước của công cụ khi đọc báo cáo.

### 12.4. Mutation giúp tìm assertion yếu

Nếu xóa dòng tạo refund mà test vẫn PASS, có thể:

- Test không kiểm tra refund record.
- Test đang đọc dữ liệu từ fixture cũ.
- Test không cô lập database.
- Assertion chỉ kiểm tra response chung.

Mutation làm lộ khoảng trống trong khả năng phát hiện lỗi. Sau đó cần cải thiện test dựa trên contract, không viết assertion chỉ để giết một mutant cụ thể mà không có ý nghĩa nghiệp vụ.

### 12.5. Mutation testing không chứng minh không còn defect

Mutation score cao chỉ cho biết test phát hiện được nhiều biến đổi mà công cụ tạo. Nó không chứng minh requirement đầy đủ, oracle đúng hoặc mọi loại defect đều được mô phỏng. Cần kết hợp review đặc tả, test design, coverage và điều tra defect thực tế.

## 13. Đánh giá độ nhạy của assertion

Một assertion có độ nhạy phù hợp khi:

- FAIL nếu hành vi bắt buộc bị loại bỏ hoặc thay đổi sai.
- PASS khi implementation thay đổi nội bộ nhưng vẫn tuân thủ contract.
- Kiểm tra đủ hậu điều kiện quan trọng.
- Không phụ thuộc dữ liệu hoặc trạng thái của test khác.
- Có thông báo failure giúp chẩn đoán.

### 13.1. Câu hỏi sensitivity

Với mỗi test, thử hỏi:

1. Nếu xóa hành vi chính, test có FAIL không?
2. Nếu đảo điều kiện, test có FAIL không?
3. Nếu tạo side effect hai lần, test có FAIL không?
4. Nếu trả lỗi thay vì thành công, test có FAIL không?
5. Nếu đổi private method nhưng giữ contract, test có vẫn PASS không?
6. Nếu thay message không thuộc contract, test có báo FAIL không?

### 13.2. Bảng kiểm tra độ nhạy

| Thay đổi có chủ đích | Assertion mong đợi | Nếu test vẫn PASS |
|---|---|---|
| Bỏ tạo refund | Refund count/record assertion FAIL | Thiếu kiểm tra side effect |
| Cho phép hủy đơn SHIPPED | Negative state assertion FAIL | Thiếu negative test |
| Tạo refund hai lần | Count chính xác assertion FAIL | Chưa kiểm tra idempotency |
| Đổi message nhưng giữ code/state | Test vẫn PASS nếu message không thuộc contract | Assertion có thể đang quá đặc thù |
| Trả sai error code | Error code assertion FAIL | Assertion exception quá rộng |
| Thay private helper nhưng giữ kết quả | Test vẫn PASS | Đúng nếu helper không phải contract |

## 14. Chẩn đoán một test FAIL

Khi test đỏ, không nên lập tức sửa assertion hoặc sửa production code. Hãy phân tích theo thứ tự:

1. **Đọc failure message:** assertion nào FAIL, expected và actual là gì?
2. **Kiểm tra oracle:** expected có nguồn từ requirement/contract hiện hành không?
3. **Kiểm tra fixture:** dữ liệu và precondition có đúng không?
4. **Kiểm tra phạm vi assertion:** test đang kiểm tra contract hay chi tiết triển khai?
5. **Tái hiện:** chạy lại cùng build, input, clock và dependency nếu cần.
6. **Quan sát trạng thái:** kiểm tra response, database và side effect.
7. **Đối chiếu đặc tả:** actual có vi phạm quy tắc đã xác nhận không?
8. **Phân loại:** defect sản phẩm, test defect, oracle mismatch, environment/tool failure hay flaky.
9. **Sửa đúng lớp:** cập nhật test khi test sai; sửa sản phẩm khi hành vi sai.
10. **Thêm regression:** bảo đảm trường hợp đã xác nhận không tái diễn.

### 14.1. Không sửa expected để làm xanh trước khi hiểu nguyên nhân

Nếu actual khác expected, việc thay expected ngay có thể hợp thức hóa defect. Trước khi sửa:

- Tìm nguồn expected.
- Kiểm tra phiên bản requirement.
- Kiểm tra dữ liệu đầu vào.
- Xem actual có đúng contract không.
- Ghi lại quyết định nếu requirement thay đổi.

### 14.2. Phân biệt test defect và product defect

| Dấu hiệu | Khả năng cần xem xét |
|---|---|
| Message khác nhưng code/state đúng | Assertion quá đặc thù |
| Expected được tính bằng cùng hàm production | Wrong oracle |
| Test PASS dù side effect bắt buộc bị xóa | Assertion yếu |
| Test FAIL trước khi action được gọi | Setup/environment/tool |
| Test chỉ FAIL khi chạy song song | Shared state, race hoặc test isolation |
| Exception bất kỳ đều làm test PASS | Exception assertion quá rộng |

### 14.3. Lưu bằng chứng

Giữ:

- Test ID và tên test.
- Build/commit.
- Expected và actual.
- Input và fixture.
- Log/trace hoặc response.
- Trạng thái dữ liệu trước/sau.
- Seed nếu dữ liệu được sinh ngẫu nhiên.
- Số lần chạy và điều kiện retry.

Không ghi secret hoặc dữ liệu cá nhân không cần thiết vào report.

## 15. Các lỗi thường gặp khi viết assertion

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ dùng truthy/falsy | Nhiều hành vi sai vẫn PASS | Kiểm tra giá trị và hậu điều kiện cụ thể |
| Chỉ kiểm tra 2xx | Không phân biệt kết quả nghiệp vụ | Kiểm tra status và code theo contract |
| So sánh message nguyên văn không cần thiết | False failure khi nội dung được đổi | Kiểm tra code/state ổn định |
| Hardcode ID/time sinh tự động | Test phụ thuộc môi trường | Dùng fixed clock hoặc kiểm tra quan hệ/định dạng |
| Expected dùng lại production helper | Lặp lại cùng defect | Tạo oracle độc lập |
| Chỉ test happy path | Bỏ sót hành vi từ chối | Thêm negative checks |
| Chỉ kiểm tra exception có xảy ra | Exception sai vẫn PASS | Kiểm tra type/code và hậu điều kiện |
| Quên await Promise assertion | Test có thể kết thúc trước khi kiểm tra | Await hoặc return Promise |
| Try/catch không fail khi không có exception | Test PASS sai | Dùng rejects matcher hoặc assertion bắt buộc |
| Không kiểm tra side effect | Dữ liệu có thể bị thay đổi sai | Kiểm tra trạng thái và record liên quan |
| Kiểm tra private call/order quá mức | Test dễ vỡ khi refactor | Kiểm tra contract và side effect quan sát được |
| Không cô lập fixture | Kết quả phụ thuộc test khác | Tạo dữ liệu riêng và cleanup đúng phạm vi |

## 16. Quy trình review assertion trước khi chấp nhận test

Với mỗi test case:

1. Ghi requirement hoặc contract mà test bảo vệ.
2. Xác định test oracle và nguồn expected.
3. Kiểm tra input có tạo đúng precondition.
4. Xác định hành vi chính cần quan sát.
5. Liệt kê hậu điều kiện và side effect bắt buộc.
6. Liệt kê điều không được xảy ra.
7. Chọn assertion ổn định theo contract.
8. Loại assertion gắn với chi tiết triển khai không cần thiết.
9. Kiểm tra exception type/code và trạng thái sau lỗi.
10. Thử thay đổi hành vi có chủ đích hoặc mutation phù hợp.
11. Đọc failure output để bảo đảm người khác có thể chẩn đoán.
12. Liên kết test với requirement và defect nếu có.

### 16.1. Mẫu review ngắn

~~~text
TEST ASSERTION REVIEW

Test ID:
Requirement / Contract:
Test oracle and source:
Precondition / Fixture:
Action:

Positive assertions:
Negative assertions:
Exception assertions:
State and side-effect checks:

Potential over-specific assertions:
Potential weak assertions:
Mutation/sensitivity question:
Expected diagnostic evidence:
Review result: ACCEPT / UPDATE / BLOCKED
Reviewer:
~~~

## 17. Bài tập vận dụng

### Bài tập 1 — Tìm assertion gây false failure

**Tình huống:** API trả status 202, code CANCELLATION_ACCEPTED và trạng thái CANCELLED_REFUND_PENDING. Message được đổi theo locale nhưng test so sánh một chuỗi tiếng Việt cố định.

Assertion nào nên giữ và assertion nào cần xem lại?

**Gợi ý đáp án:**

Giữ kiểm tra status, code và trạng thái theo contract. Chỉ kiểm tra message chính xác nếu nội dung đó là acceptance criterion hoặc contract. Nếu message được bản địa hóa, kiểm tra key/locale hoặc nội dung theo test locale đã cố định, không ràng buộc một chuỗi khi không cần.

### Bài tập 2 — Phát hiện assertion yếu

**Tình huống:** Test hủy đơn chỉ kiểm tra response không null. Production bị sửa để không tạo refund nhưng test vẫn PASS.

Hãy đề xuất ít nhất ba assertion bổ sung.

**Gợi ý đáp án:**

- Kiểm tra response code và trạng thái order.
- Kiểm tra có đúng một refund record cho order.
- Kiểm tra amount và refund status.
- Kiểm tra retry cùng idempotency key không tạo refund thứ hai.

### Bài tập 3 — Tìm wrong oracle

**Tình huống:** Test tính expected bằng hàm calculateDiscount trong production, rồi so sánh với kết quả API cũng gọi calculateDiscount.

Vì sao test có thể bỏ sót defect? Hãy đề xuất oracle thay thế.

**Gợi ý đáp án:**

Nếu hàm production tính sai, expected và actual cùng sai nên test vẫn PASS. Dùng bảng quyết định được xác nhận, ví dụ tính tay độc lập, fixture có expected đã review hoặc property được suy ra từ requirement.

### Bài tập 4 — Viết exception và negative checks

**Tình huống:** Đơn ở trạng thái SHIPPED không được hủy. Hãy viết kiểm tra exception và hậu điều kiện.

**Gợi ý đáp án:**

~~~typescript
await expect(
  cancelService.cancel(shippedOrder.id, ownerId)
).rejects.toMatchObject({
  code: "ORDER_NOT_CANCELLABLE"
});

const after = await orderRepository.findById(shippedOrder.id);
expect(after.status).toBe("SHIPPED");
expect(await refundRepository.countForOrder(shippedOrder.id)).toBe(0);
~~~

Fixture phải được cô lập và trạng thái trước thao tác cần được xác minh.

### Bài tập 5 — Đánh giá độ nhạy

**Tình huống:** Test vẫn PASS sau khi xóa dòng tạo refund request.

Hãy nêu nguyên nhân có thể và bước điều tra.

**Gợi ý đáp án:**

- Test chưa assertion refund record.
- Test đang đọc fixture cũ hoặc dữ liệu dùng chung.
- Assertion chỉ kiểm tra response.
- Repository query đang lọc sai order ID.
- Test chưa chạy đúng code build vừa sửa.

Thêm assertion về đúng refund liên kết với order, xác minh database/fixture cô lập và chạy lại test trên build có mutation.

### Bài tập 6 — Mutation và equivalent mutant

**Tình huống:** Công cụ thay đổi thứ tự hai lệnh log nội bộ nhưng mọi hành vi công khai không đổi. Test không FAIL.

Đây có phải test yếu không?

**Gợi ý đáp án:**

Không nhất thiết. Nếu thứ tự log không thuộc contract hoặc không ảnh hưởng side effect quan sát được, mutant có thể tương đương trong phạm vi kiểm tra. Không nên thêm assertion vào chi tiết nội bộ chỉ để giết mutant.

## 18. Câu hỏi tự kiểm tra

**Câu 1.** False failure là gì?  
**Đáp án:** Test báo FAIL dù hành vi thực tế đáp ứng đặc tả, thường do expected, oracle, fixture hoặc assertion không phù hợp.

**Câu 2.** Missed defect là gì?  
**Đáp án:** Sản phẩm có defect nhưng test vẫn PASS vì không kiểm tra đủ hành vi hoặc dùng oracle sai.

**Câu 3.** Vì sao assertion truthy thường yếu?  
**Đáp án:** Nó chỉ kiểm tra giá trị tồn tại/truthy, không xác minh nội dung, trạng thái hoặc side effect quan trọng.

**Câu 4.** Khi nào so sánh message chính xác là phù hợp?  
**Đáp án:** Khi message đó được đặc tả cam kết chính xác, chẳng hạn nội dung pháp lý hoặc acceptance criterion cụ thể.

**Câu 5.** Vì sao expected không nên dùng cùng hàm production đang kiểm tra?  
**Đáp án:** Cùng một defect có thể ảnh hưởng cả expected và actual, khiến test PASS sai.

**Câu 6.** Negative check xác minh điều gì?  
**Đáp án:** Hành vi bị cấm hoặc side effect không được xảy ra, như không tạo refund khi đơn không đủ điều kiện.

**Câu 7.** Mutation testing giúp đánh giá điều gì?  
**Đáp án:** Khả năng test phát hiện một số thay đổi có chủ đích trong implementation; nó không chứng minh không còn defect.

## Ghi nhớ

Assertion là nơi test biến requirement thành phép kiểm tra có thể thực thi. Assertion yếu chấp nhận quá nhiều kết quả và bỏ sót defect; assertion quá đặc thù có thể báo lỗi dù hành vi đúng; oracle sai có thể khiến expected và actual cùng sai. Một test tốt cần kiểm tra đúng hợp đồng, trạng thái cuối, side effect bắt buộc, negative behavior và exception có ý nghĩa.

Khi test FAIL, xác minh expected, oracle, fixture và actual trước khi sửa. Khi test PASS, thử hỏi liệu việc bỏ một hành vi quan trọng có làm test FAIL hay không. Mutation testing và các thay đổi có chủ đích giúp đánh giá độ nhạy, còn review assertion giúp loại bỏ sự phụ thuộc không cần thiết vào chi tiết triển khai. Mục tiêu là một bộ test vừa bắt được thay đổi sai có ý nghĩa, vừa không vỡ vì những thay đổi nội bộ được phép.

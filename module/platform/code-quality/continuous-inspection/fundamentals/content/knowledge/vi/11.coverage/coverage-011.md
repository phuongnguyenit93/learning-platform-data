# Bổ sung kiểm thử có khẳng định ý nghĩa thay vì chỉ tăng tỷ lệ

Coverage cho biết những phần nào của mã đã được thực thi trong một lần chạy test. Nhưng để phát hiện lỗi, test còn phải kiểm tra kết quả bằng những khẳng định (assertion) có ý nghĩa. Một test gọi được hàm và làm mọi dòng chuyển sang trạng thái đã chạy vẫn có thể không phát hiện lỗi nếu không xác minh giá trị trả về, trạng thái dữ liệu, ngoại lệ hoặc tác dụng phụ mà hệ thống tạo ra.

Trong quy trình continuous inspection, mục tiêu của việc bổ sung test là tạo bằng chứng rằng hành vi quan trọng đang đúng và sẽ được phát hiện nếu bị thay đổi ngoài ý muốn. Coverage giúp chỉ ra vùng mã chưa được thực thi; assertion xác định điều gì phải đúng sau khi thực thi. Hai yếu tố cần đi cùng nhau, nhưng assertion phải bắt nguồn từ yêu cầu và hợp đồng hành vi, không được viết chỉ để làm cho báo cáo coverage đẹp hơn.

Bài học này trình bày cách chọn hành vi cần xác minh, viết assertion đủ mạnh và độc lập, kiểm tra cả kết quả lẫn tác dụng phụ, xử lý lỗi và trường hợp biên, đồng thời dùng mutation testing và CI để đánh giá chất lượng bộ test.

## 1. Assertion có ý nghĩa là gì?

Assertion là một khẳng định mà test dùng để so sánh hành vi thực tế với kết quả mong đợi. Nếu điều kiện không đúng, test phải thất bại và chỉ ra sự khác biệt.

Một assertion có ý nghĩa cần đáp ứng ba điểm:

1. **Kiểm tra điều quan trọng:** khẳng định liên quan trực tiếp đến yêu cầu, hợp đồng hoặc invariant của hệ thống.
2. **Có khả năng phát hiện lỗi:** nếu hành vi bị thay đổi theo cách sai, assertion phải có khả năng làm test thất bại.
3. **Độc lập với cách triển khai:** kết quả mong đợi không được tính bằng cách lặp lại chính logic đang được kiểm tra.

Ví dụ, hàm tính phí trả về số tiền sau giảm giá:

~~~javascript
function finalPrice(amount, discountPercent) {
  return amount - amount * discountPercent / 100;
}
~~~

Test chỉ gọi hàm:

~~~javascript
test("calculates final price", () => {
  finalPrice(100, 20);
});
~~~

Test này có thể làm dòng tính toán được thực thi, nhưng không kiểm tra kết quả. Nếu hàm bị đổi thành return amount, test vẫn có thể thành công.

Assertion có ý nghĩa:

~~~javascript
test("applies a 20 percent discount", () => {
  assert.equal(finalPrice(100, 20), 80);
});
~~~

Nếu logic giảm giá bị xóa hoặc tính sai, test sẽ thất bại. Giá trị mong đợi 80 được xác định từ phép tính nghiệp vụ đơn giản, không được tạo bằng cách gọi lại hàm finalPrice.

## 2. Bắt đầu từ hành vi và hợp đồng cần bảo vệ

Trước khi viết test, cần hiểu chức năng phải làm gì, trong điều kiện nào và hệ thống cam kết điều gì với thành phần gọi nó.

### 2.1. Chuyển yêu cầu thành khẳng định kiểm thử

Một yêu cầu thường mô tả mục tiêu ở mức nghiệp vụ. Người viết test cần chuyển nó thành hành vi quan sát được.

Ví dụ yêu cầu: "Thành viên chỉ được xem đơn hàng thuộc tổ chức của mình."

Có thể chuyển thành các khẳng định:

- Thành viên thuộc tổ chức A xem được đơn hàng của tổ chức A.
- Thành viên thuộc tổ chức A không xem được đơn hàng của tổ chức B.
- Request bị từ chối không làm lộ dữ liệu đơn hàng.
- Quyền truy cập được xác định từ danh tính và membership đã xác thực, không tin organization ID do client tự khai báo.

Các khẳng định này mô tả kết quả bên ngoài có thể quan sát, thay vì yêu cầu test phải gọi một hàm nội bộ cụ thể.

### 2.2. Phân biệt hành vi chính và chi tiết triển khai

Test nên tập trung vào hợp đồng ổn định của module:

- Giá trị trả về hoặc response.
- Thay đổi trạng thái được công bố.
- Dữ liệu được lưu hoặc không được lưu.
- Ngoại lệ hoặc mã lỗi theo hợp đồng.
- Tương tác với hệ thống ngoài khi tương tác đó là một phần hành vi cần bảo vệ.

Tránh phụ thuộc vào chi tiết không thuộc hợp đồng, chẳng hạn tên biến nội bộ, số lần một hàm private được gọi hoặc thứ tự gọi những hàm không có ý nghĩa với người dùng. Khi refactor mà hành vi không đổi, test nên tiếp tục thành công.

### 2.3. Viết bảng hành vi trước khi viết test

Với một chức năng có nhiều điều kiện, bảng tình huống giúp không bỏ sót trường hợp quan trọng.

Ví dụ chức năng áp dụng giảm giá:

| Tình huống | Đầu vào | Hành vi mong đợi |
|---|---|---|
| Không giảm giá | amount = 100, discount = 0 | Trả về 100 |
| Giảm giá thông thường | amount = 100, discount = 20 | Trả về 80 |
| Giảm giá tối đa | amount = 100, discount = 100 | Trả về 0 |
| Phần trăm âm | discount = -1 | Từ chối đầu vào |
| Phần trăm vượt giới hạn | discount = 101 | Từ chối đầu vào |
| Số tiền âm | amount = -1 | Từ chối đầu vào |

Bảng này thể hiện cả kết quả thành công và điều kiện đầu vào không hợp lệ. Sau đó có thể chọn test theo phân vùng tương đương và giá trị biên.

## 3. Assertion phải có oracle độc lập

Test oracle là nguồn xác định kết quả nào là đúng. Nếu expected value được tạo từ cùng logic đang kiểm tra, test có thể lặp lại cùng một sai lầm và vẫn xanh.

### 3.1. Không tính expected bằng chính hàm đang kiểm tra

Ví dụ yếu:

~~~javascript
test("calculates discount", () => {
  const amount = 100;
  const discount = 20;

  const expected = amount - amount * discount / 100;
  assert.equal(finalPrice(amount, discount), expected);
});
~~~

Nếu hàm finalPrice và biểu thức expected cùng bị thay đổi sai theo một cách, test có thể không phát hiện. Với phép tính đơn giản, hãy ghi rõ kết quả được xác định độc lập:

~~~javascript
test("calculates discount", () => {
  assert.equal(finalPrice(100, 20), 80);
});
~~~

Với logic phức tạp hơn, oracle có thể đến từ:

- Quy tắc nghiệp vụ đã được chủ sản phẩm xác nhận.
- Ví dụ dữ liệu được kiểm tra độc lập.
- Một triển khai tham chiếu đơn giản đã được xác minh.
- Định luật toán học hoặc invariant đã biết.
- Hợp đồng API hoặc tiêu chuẩn định dạng.
- Kết quả từ hệ thống tham chiếu có thẩm quyền.

### 3.2. Cẩn thận khi dùng snapshot làm expected

Snapshot hữu ích để phát hiện thay đổi trong cấu trúc đầu ra lớn, chẳng hạn một tài liệu hoặc cây component. Nhưng nếu snapshot được cập nhật chỉ để test xanh, nó có thể hợp thức hóa thay đổi sai.

Khi dùng snapshot:

- Xác định phần nào của đầu ra có ý nghĩa hợp đồng.
- Tránh đưa dữ liệu biến động như timestamp, ID ngẫu nhiên hoặc đường dẫn máy cá nhân vào snapshot nếu chúng không liên quan.
- Review nội dung snapshot mới thay vì chấp nhận cập nhật tự động.
- Bổ sung assertion cụ thể cho các trường nghiệp vụ quan trọng.
- Không dùng snapshot thay cho kiểm tra quyền, dữ liệu nhạy cảm hoặc invariant.

Một snapshot lớn có thể báo rất nhiều khác biệt nhưng không giải thích rõ hành vi nào bị sai. Assertion theo trường thường dễ chẩn đoán hơn.

### 3.3. Đối chiếu với ví dụ nghiệp vụ đã xác nhận

Với phép tính tiền, thuế hoặc phân loại mức độ, có thể tạo một bảng expected được nghiệp vụ xác nhận:

~~~javascript
const cases = [
  { amount: 100, discount: 0, expected: 100 },
  { amount: 100, discount: 10, expected: 90 },
  { amount: 100, discount: 25, expected: 75 },
  { amount: 80, discount: 50, expected: 40 }
];

for (const item of cases) {
  assert.equal(
    finalPrice(item.amount, item.discount),
    item.expected
  );
}
~~~

Các expected value cần được xem xét như dữ liệu kiểm thử. Nếu quy tắc nghiệp vụ thay đổi, người có trách nhiệm phải xác nhận bảng expected mới.

## 4. Kiểm tra kết quả, trạng thái và tác dụng phụ

Không phải mọi chức năng đều trả về một giá trị. Nhiều thao tác thay đổi dữ liệu, phát sự kiện, gọi dịch vụ ngoài hoặc cập nhật trạng thái. Assertion cần kiểm tra phần hành vi mà hợp đồng yêu cầu.

### 4.1. Giá trị trả về

Với hàm thuần hoặc hàm tính toán, kiểm tra giá trị trả về là cách trực tiếp nhất:

~~~javascript
assert.equal(finalPrice(100, 20), 80);
assert.deepEqual(
  classifyScore(85),
  { level: "high", reviewRequired: true }
);
~~~

Khi so sánh object, cần chọn phép so sánh theo cấu trúc và ngữ nghĩa của dữ liệu. Tránh chỉ kiểm tra object tồn tại nếu các trường bên trong mới là điều quan trọng.

### 4.2. Trạng thái sau thao tác

Với thao tác ghi dữ liệu, kiểm tra trạng thái lưu cuối cùng:

~~~javascript
test("creates an order with pending status", async () => {
  const order = await orderService.create({
    customerId: "customer-17",
    items: [{ sku: "BOOK-1", quantity: 2 }]
  });

  assert.equal(order.status, "pending");
  assert.equal(order.items.length, 1);
  assert.equal(order.items[0].quantity, 2);

  const saved = await orderRepository.findById(order.id);
  assert.equal(saved.status, "pending");
  assert.equal(saved.customerId, "customer-17");
});
~~~

Test này xác minh cả response lẫn dữ liệu đã lưu. Với hệ thống dùng transaction hoặc event-driven architecture, có thể cần chờ điều kiện hoàn tất theo cơ chế test phù hợp thay vì giả định dữ liệu đã xuất hiện ngay lập tức.

### 4.3. Tác dụng phụ và tương tác

Nếu một hành động phải gửi email, phát event hoặc gọi dịch vụ thanh toán, cần kiểm tra tác dụng phụ có ý nghĩa.

~~~javascript
test("publishes an order-created event", async () => {
  const eventBus = createTestEventBus();
  const service = createOrderService({ eventBus });

  await service.createOrder(validOrderInput);

  const events = eventBus.publishedEvents();
  assert.equal(events.length, 1);
  assert.equal(events[0].type, "OrderCreated");
  assert.equal(events[0].payload.orderId, "order-123");
});
~~~

Không nhất thiết phải kiểm tra mọi lời gọi nội bộ. Chỉ kiểm tra tương tác khi nó thuộc hợp đồng, chẳng hạn phải phát đúng event, không được gửi thanh toán hai lần hoặc phải gọi dịch vụ với dữ liệu đã chuẩn hóa.

### 4.4. Xác minh không xảy ra tác dụng phụ khi bị từ chối

Đôi khi điều quan trọng nhất là thao tác không được làm gì khi đầu vào hoặc quyền không hợp lệ.

~~~javascript
test("does not persist an order for an unauthorized user", async () => {
  await assert.rejects(
    () => orderService.createForUser(otherTenantUser, validOrderInput),
    { code: "FORBIDDEN" }
  );

  assert.equal(await orderRepository.count(), 0);
  assert.equal(paymentGateway.requests.length, 0);
});
~~~

Test kiểm tra mã lỗi, trạng thái lưu và việc không gọi cổng thanh toán. Điều này bảo vệ invariant rằng request bị từ chối không được tạo đơn hoặc phát sinh giao dịch.

## 5. Kiểm tra lỗi và điều kiện biên

Một bộ test chỉ kiểm tra đường thành công thường bỏ qua những hành vi có tác động lớn khi đầu vào sai hoặc hệ thống gặp sự cố.

### 5.1. Kiểm tra ngoại lệ đúng loại và đúng ngữ nghĩa

Một assertion yếu chỉ kiểm tra "có lỗi":

~~~javascript
assert.throws(() => finalPrice(-1, 10));
~~~

Nếu hàm ném một lỗi bất kỳ, test vẫn có thể thành công dù hợp đồng yêu cầu RangeError.

Assertion chặt hơn:

~~~javascript
assert.throws(
  () => finalPrice(-1, 10),
  RangeError
);
~~~

Nếu API trả lỗi có cấu trúc, kiểm tra mã lỗi và các trường liên quan:

~~~javascript
await assert.rejects(
  () => api.createOrder(invalidInput),
  error => {
    assert.equal(error.statusCode, 400);
    assert.equal(error.code, "INVALID_AMOUNT");
    return true;
  }
);
~~~

Không nên kiểm tra toàn bộ thông điệp lỗi nếu thông điệp có thể thay đổi theo ngôn ngữ hoặc cách diễn đạt. Hãy kiểm tra mã lỗi hoặc trường ổn định thuộc hợp đồng.

### 5.2. Kiểm tra ranh giới

Với điều kiện amount > 0, cần xem xét ít nhất các giá trị:

- Nhỏ hơn 0.
- Bằng 0.
- Lớn hơn 0.

Với giới hạn discountPercent từ 0 đến 100, kiểm tra:

- Giá trị ngay dưới 0.
- 0.
- Một giá trị hợp lệ ở giữa.
- 100.
- Giá trị ngay trên 100.

Nếu đầu vào là số thực, cần xem xét độ chính xác và quy tắc làm tròn. Với tiền tệ, nên xác định đơn vị lưu trữ và chính sách rounding trước khi viết expected value.

### 5.3. Kiểm tra dữ liệu rỗng, thiếu và sai kiểu

Các trường hợp thường bị bỏ sót:

- null hoặc undefined.
- Chuỗi rỗng hoặc chỉ có khoảng trắng.
- Mảng rỗng.
- Object thiếu trường bắt buộc.
- Số không hữu hạn như NaN hoặc Infinity.
- Giá trị sai kiểu do dữ liệu bên ngoài.
- Chuỗi vượt độ dài cho phép.
- Dữ liệu Unicode hoặc ký tự đặc biệt.

Không phải mọi trường đều cần test mọi trường hợp. Chọn theo schema, hợp đồng và rủi ro của chức năng.

### 5.4. Kiểm tra lỗi hệ thống ngoài

Khi gọi database, queue hoặc API bên ngoài, nên kiểm tra các hành vi như:

- Timeout.
- Connection reset.
- Response không hợp lệ.
- Rate limit.
- Retry và giới hạn số lần thử.
- Idempotency khi gửi lại yêu cầu.
- Rollback khi một bước trong transaction thất bại.

Assertion cần xác minh hệ thống giữ invariant sau lỗi. Ví dụ, nếu thanh toán thất bại thì đơn hàng không được chuyển sang trạng thái đã thanh toán.

## 6. Assertion cho invariant và tính chất tổng quát

Một số yêu cầu không chỉ mô tả một đầu vào và một kết quả. Chúng mô tả tính chất phải luôn đúng trên nhiều đầu vào hoặc trạng thái.

### 6.1. Invariant

Invariant là điều kiện phải được duy trì trong suốt vòng đời hoặc sau mỗi thao tác.

Ví dụ:

- Số dư tài khoản không được âm nếu sản phẩm không cho phép thấu chi.
- Tổng số lượng hàng tồn không được giảm dưới 0.
- Đơn hàng đã hủy không được chuyển thành đã giao.
- Người dùng không được đọc tài nguyên ngoài tenant của mình.
- Một idempotency key không tạo nhiều giao dịch logic.
- Một quality gate chưa có đủ check bắt buộc không được chuyển sang PASSED.

Test có thể thực hiện nhiều thao tác rồi kiểm tra invariant sau mỗi bước hoặc ở trạng thái cuối.

### 6.2. Property-based testing

Property-based testing kiểm tra một tính chất trên nhiều dữ liệu do bộ sinh tạo ra, thay vì chỉ định một vài ví dụ cố định.

Ví dụ với hàm chuẩn hóa chuỗi:

~~~javascript
test("normalization is idempotent", () => {
  for (const input of generatedStrings()) {
    const once = normalize(input);
    const twice = normalize(once);

    assert.equal(twice, once);
  }
});
~~~

Tính chất idempotent nói rằng chuẩn hóa một lần rồi chuẩn hóa lại không làm thay đổi kết quả. Bộ sinh dữ liệu có thể tạo chuỗi rỗng, khoảng trắng, Unicode và ký tự đặc biệt.

Property-based testing phù hợp khi có invariant rõ ràng. Nếu property được định nghĩa sai, test có thể xác nhận một tính chất không có ý nghĩa nghiệp vụ. Cần review property giống như review expected value của test thông thường.

### 6.3. Metamorphic testing

Trong một số bài toán khó có oracle trực tiếp, metamorphic testing kiểm tra quan hệ giữa nhiều lần chạy.

Ví dụ:

- Sắp xếp danh sách rồi sắp xếp lại không làm thay đổi kết quả.
- Thêm một phần tử trùng vào tập hợp không làm thay đổi số phần tử duy nhất.
- Mã hóa rồi giải mã dữ liệu hợp lệ phải khôi phục dữ liệu ban đầu.
- Chuyển đổi đơn vị sang một đơn vị khác rồi chuyển ngược phải giữ giá trị trong sai số cho phép.

Test xác minh mối quan hệ phải được xây dựng dựa trên tính chất đúng của bài toán, không chỉ vì quan hệ đó dễ lập trình.

## 7. Viết test rõ ràng, dễ chẩn đoán

Một test tốt không chỉ phát hiện lỗi mà còn giúp người đọc hiểu điều gì bị sai.

### 7.1. Cấu trúc Arrange – Act – Assert

Có thể tổ chức test thành ba phần:

1. **Arrange:** chuẩn bị dữ liệu, trạng thái và dependency.
2. **Act:** thực hiện hành động đang kiểm tra.
3. **Assert:** xác minh kết quả và tác dụng phụ.

Ví dụ:

~~~javascript
test("rejects a discount above the allowed maximum", () => {
  // Arrange
  const amount = 100;
  const discountPercent = 101;

  // Act and Assert
  assert.throws(
    () => finalPrice(amount, discountPercent),
    RangeError
  );
});
~~~

Cấu trúc này giúp test dễ đọc và giảm setup không liên quan.

### 7.2. Tên test mô tả hành vi

Tên test nên nói điều kiện và kết quả mong đợi:

- rejects_negative_amount
- applies_discount_at_maximum_rate
- does_not_charge_twice_for_same_idempotency_key
- denies_access_to_another_tenant_order

Tránh tên chung như test1, works, should pass. Tên rõ giúp báo cáo CI trở thành tài liệu về các hành vi đang được bảo vệ.

### 7.3. Một test nên có một mục đích chính

Một test có thể có nhiều assertion nếu chúng cùng xác minh một hành vi. Nhưng nếu test kiểm tra quá nhiều kịch bản độc lập, khi thất bại sẽ khó xác định nguyên nhân và có thể bỏ qua các assertion sau.

Nên tách những trường hợp có điều kiện hoặc kết quả khác nhau. Với bảng dữ liệu, dùng parameterized test để giữ cấu trúc gọn mà vẫn hiển thị rõ từng trường hợp thất bại.

### 7.4. Thông điệp thất bại hữu ích

Khi framework hỗ trợ, cung cấp expected và actual rõ ràng. Với cấu trúc lớn, chỉ ra trường quan trọng thay vì in toàn bộ object có thể chứa dữ liệu nhạy cảm.

Không ghi token, mật khẩu hoặc thông tin cá nhân vào thông điệp assertion hay log test. Dữ liệu test nên là dữ liệu giả lập, không phải dữ liệu production.

## 8. Tránh những assertion yếu và test dễ vượt qua sai

Một số kiểu test có thể làm coverage tăng nhưng khả năng phát hiện lỗi thấp.

| Kiểu test yếu | Vì sao yếu | Cách cải thiện |
|---|---|---|
| Chỉ gọi hàm, không assert | Không kiểm tra kết quả | Xác minh giá trị, trạng thái hoặc lỗi |
| Chỉ assert object tồn tại | Trường dữ liệu có thể sai | Kiểm tra các trường thuộc hợp đồng |
| Assert luôn đúng hoặc điều kiện quá rộng | Nhiều hành vi sai vẫn vượt qua | Viết điều kiện chính xác và có expected độc lập |
| Expected được tính bằng cùng logic | Lặp lại cùng lỗi trong test | Dùng ví dụ đã xác nhận hoặc oracle độc lập |
| Chỉ kiểm tra status code | Response hoặc dữ liệu lưu vẫn có thể sai | Kiểm tra nội dung và tác dụng phụ quan trọng |
| Mock mọi dependency | Không kiểm tra tích hợp thực tế | Giữ một số integration/contract test cho ranh giới quan trọng |
| Snapshot được cập nhật vô điều kiện | Có thể hợp thức hóa thay đổi sai | Review snapshot và assert riêng các trường quan trọng |
| Chỉ kiểm tra đường thành công | Không bảo vệ hành vi lỗi | Bổ sung test lỗi, biên và từ chối |
| Test phụ thuộc thứ tự hoặc thời gian | Dễ flaky và khó tái lập | Dùng clock, fixture và isolation có kiểm soát |
| Chỉ test implementation detail | Refactor hành vi không đổi vẫn làm test hỏng | Kiểm tra hợp đồng và kết quả quan sát được |

### 8.1. Cẩn thận với mock và spy

Mock hữu ích để cô lập hệ thống ngoài, tạo lỗi có kiểm soát hoặc xác minh một tương tác thuộc hợp đồng. Nhưng nếu mock quá sâu, test có thể chỉ xác nhận các hàm mock được gọi theo cách mà chính test đã định nghĩa.

Ví dụ, nếu test mock repository để trả về đúng kết quả dự kiến rồi chỉ assert service trả lại kết quả đó, test có thể không kiểm tra cách repository thực sự truy vấn dữ liệu.

Nên kết hợp:

- Unit test với mock cho logic cô lập.
- Integration test với database hoặc adapter thật trong môi trường kiểm thử.
- Contract test cho giao tiếp giữa các dịch vụ.
- End-to-end test cho một số luồng nghiệp vụ quan trọng.

### 8.2. Không assert số lần gọi nếu số lần không thuộc hợp đồng

Một test có thể thất bại khi refactor chỉ vì một hàm nội bộ được gọi một lần thay vì hai lần, dù kết quả và tác dụng phụ vẫn đúng. Chỉ assert số lần gọi khi nó có ý nghĩa, chẳng hạn bảo đảm không gửi thanh toán hai lần hoặc không phát event trùng.

## 9. Mutation testing: kiểm tra assertion có phát hiện thay đổi sai không

Coverage cho biết mã đã chạy; mutation testing kiểm tra test có phát hiện một số thay đổi sai có chủ ý hay không.

### 9.1. Cách hoạt động

Mutation tool tạo các biến thể nhỏ (mutant) trong mã, ví dụ:

- Thay > bằng >=.
- Đổi && thành ||.
- Đổi giá trị trả về.
- Xóa một câu lệnh.
- Đảo một điều kiện.
- Thay một hằng số.

Sau đó, công cụ chạy test. Nếu test thất bại, mutant được xem là đã bị phát hiện (killed). Nếu test vẫn thành công, mutant còn sống (survived) và có thể cho thấy assertion chưa đủ mạnh hoặc mutant không ảnh hưởng đến hành vi trong phạm vi test.

### 9.2. Mutation score

Một cách tính thường gặp:

\[
\text{Mutation score} =
\frac{\text{Số mutant bị phát hiện}}
{\text{Tổng mutant có thể đánh giá}}
\times 100\%
\]

Cần xác định rõ mẫu số có loại trừ mutant tương đương hoặc không thể thực thi hay không. Các công cụ có thể định nghĩa mutation score khác nhau.

Mutation score cao cho thấy test phát hiện được nhiều biến thể mà công cụ tạo ra. Nó không chứng minh test phát hiện mọi lỗi thực tế; chất lượng mutation phụ thuộc vào toán tử mutation, phạm vi và khả năng xác định mutant tương đương.

### 9.3. Ví dụ về test bắt được mutation

Mã ban đầu:

~~~javascript
function isEligible(age) {
  return age >= 18;
}
~~~

Test:

~~~javascript
assert.equal(isEligible(17), false);
assert.equal(isEligible(18), true);
~~~

Nếu mutation đổi >= thành >, test với age bằng 18 sẽ thất bại. Nếu chỉ test age bằng 17, mutation có thể sống vì cả hai phiên bản đều trả false.

Ví dụ cho thấy test tại ranh giới có giá trị phát hiện lỗi cao hơn việc chỉ chọn một giá trị thông thường.

### 9.4. Dùng mutation testing đúng chỗ

Mutation testing có thể tốn tài nguyên. Có thể ưu tiên:

- Module xử lý tiền, quyền truy cập hoặc dữ liệu quan trọng.
- Hàm có nhiều điều kiện và lịch sử lỗi.
- Thay đổi làm tăng rủi ro nhưng coverage không phản ánh đủ chất lượng assertion.
- Bộ test nền cần được đánh giá định kỳ.

Không cần chạy mutation trên mọi PR nếu thời gian CI quá lớn. Có thể chạy theo lịch, trên module được chọn hoặc trên một tập mutation giới hạn.

## 10. Tích hợp assertion có ý nghĩa vào commit, PR và CI

Một quy trình hiệu quả đưa việc kiểm tra assertion vào review hằng ngày và dùng CI để xác minh lặp lại.

### 10.1. Khi phát triển

Khi sửa một nhánh hoặc thêm chức năng:

1. Xác định hành vi và điều kiện cần bảo vệ.
2. Viết test trước hoặc cùng lúc với thay đổi.
3. Dùng expected value độc lập.
4. Kiểm tra kết quả, lỗi và tác dụng phụ.
5. Chạy test mục tiêu.
6. Xem coverage để phát hiện nhánh chưa chạy.
7. Bổ sung test cho trường hợp biên có ý nghĩa.

Coverage nên giúp tìm khoảng trống sau khi đã xác định hành vi, không quyết định rằng cần thêm assertion bất kỳ để tăng phần trăm.

### 10.2. Trong pull request

Reviewer có thể xem xét:

- Test có xác minh yêu cầu được thay đổi không?
- Expected value có độc lập với implementation không?
- Test có kiểm tra cả đường thành công và thất bại quan trọng không?
- Có assertion cho dữ liệu lưu hoặc tác dụng phụ cần thiết không?
- Có kiểm tra quyền và tenant boundary nếu thay đổi liên quan?
- Test có thể vượt qua dù chức năng trả kết quả sai không?
- Coverage có phản ánh đúng diff và commit SHA không?

Một PR có coverage tăng vẫn cần review chất lượng assertion. Một PR có coverage không tăng nhưng bổ sung test tốt cho nhánh quan trọng cũng có thể cải thiện độ tin cậy.

### 10.3. Trong CI và quality gate

CI có thể kết hợp:

- Test pass/fail.
- Coverage của mã mới.
- Kết quả mutation testing ở module được chọn.
- Contract và integration test.
- Static analysis và security scan.

Quality gate nên phân biệt test thất bại, coverage không đạt, artifact coverage bị thiếu và lỗi hạ tầng. Không nên tự chuyển một báo cáo bị thiếu thành coverage 0% hoặc coi thiếu dữ liệu là đạt.

### 10.4. Luồng cải thiện test

~~~mermaid
flowchart TD
    A[Đọc yêu cầu và diff] --> B[Xác định hành vi cần bảo vệ]
    B --> C[Viết test với expected độc lập]
    C --> D[Assert kết quả, lỗi và tác dụng phụ]
    D --> E[Chạy test và thu coverage]
    E --> F{Có nhánh quan trọng chưa được kiểm tra?}
    F -- Có --> G[Bổ sung test có mục đích]
    G --> E
    F -- Không --> H[Review assertion và invariant]
    H --> I[Chạy CI và quality gate]
    I --> J[Theo dõi lỗi và cải thiện test]
~~~

## 11. Ví dụ đầy đủ: test chức năng chuyển trạng thái đơn hàng

Giả sử đơn hàng chỉ được chuyển từ pending sang confirmed khi thanh toán đã được xác nhận. Nếu thanh toán thất bại, trạng thái phải giữ nguyên và không được phát event OrderConfirmed.

### 11.1. Hợp đồng hành vi

- Khi thanh toán thành công, đơn hàng chuyển sang confirmed.
- Khi thanh toán thất bại, thao tác trả lỗi phù hợp.
- Không phát event xác nhận khi thanh toán thất bại.
- Gọi lại cùng một yêu cầu idempotent không tạo giao dịch hoặc event trùng.
- Đơn hàng đã hủy không được xác nhận.

### 11.2. Test đường thành công

~~~javascript
test("confirms an order after successful payment", async () => {
  const fixture = createOrderFixture({
    status: "pending",
    paymentResult: "approved"
  });

  const result = await fixture.service.confirm(fixture.order.id);

  assert.equal(result.status, "confirmed");

  const saved = await fixture.repository.findById(fixture.order.id);
  assert.equal(saved.status, "confirmed");

  assert.equal(fixture.events.count("OrderConfirmed"), 1);
});
~~~

Các assertion kiểm tra response, trạng thái đã lưu và event thuộc hợp đồng.

### 11.3. Test đường thất bại

~~~javascript
test("keeps an order pending when payment is declined", async () => {
  const fixture = createOrderFixture({
    status: "pending",
    paymentResult: "declined"
  });

  await assert.rejects(
    () => fixture.service.confirm(fixture.order.id),
    { code: "PAYMENT_DECLINED" }
  );

  const saved = await fixture.repository.findById(fixture.order.id);
  assert.equal(saved.status, "pending");

  assert.equal(fixture.events.count("OrderConfirmed"), 0);
});
~~~

Test không chỉ kiểm tra có lỗi mà còn xác minh trạng thái không đổi và không phát event xác nhận.

### 11.4. Test idempotency

~~~javascript
test("does not confirm or charge twice for a repeated request", async () => {
  const fixture = createOrderFixture({
    status: "pending",
    paymentResult: "approved"
  });

  const key = "confirm-order-request-1";

  await fixture.service.confirm(fixture.order.id, key);
  await fixture.service.confirm(fixture.order.id, key);

  assert.equal(fixture.paymentGateway.chargeCount, 1);
  assert.equal(fixture.events.count("OrderConfirmed"), 1);
});
~~~

Assertion về số lần charge và số event có ý nghĩa vì chúng bảo vệ hợp đồng không tạo tác dụng phụ trùng. Trong hệ thống thực tế, test tích hợp cần xác minh idempotency được bảo đảm ở nơi lưu trạng thái hoặc cổng thanh toán phù hợp, không chỉ trong mock.

### 11.5. Test chuyển trạng thái không hợp lệ

~~~javascript
test("does not confirm a cancelled order", async () => {
  const fixture = createOrderFixture({
    status: "cancelled",
    paymentResult: "approved"
  });

  await assert.rejects(
    () => fixture.service.confirm(fixture.order.id),
    { code: "INVALID_ORDER_STATE" }
  );

  const saved = await fixture.repository.findById(fixture.order.id);
  assert.equal(saved.status, "cancelled");
  assert.equal(fixture.paymentGateway.chargeCount, 0);
});
~~~

Test xác minh invariant về state transition và bảo đảm không phát sinh charge trước khi kiểm tra trạng thái hợp lệ.

Ví dụ này cho thấy một bộ test có ý nghĩa không chỉ tìm cách đi qua các nhánh. Nó xác định những kết quả, trạng thái và tác dụng phụ phải đúng sau từng hành động.

## 12. Đánh giá chất lượng assertion trong review

Reviewer có thể tự hỏi:

1. Nếu implementation trả sai kết quả, assertion nào sẽ thất bại?
2. Expected value có được xác định độc lập không?
3. Test có kiểm tra đúng điều kiện biên của nghiệp vụ không?
4. Nếu thao tác thất bại, dữ liệu và tác dụng phụ có giữ invariant không?
5. Test có phụ thuộc vào chi tiết triển khai không cần thiết không?
6. Mock có đang che mất hành vi tích hợp quan trọng không?
7. Thông điệp thất bại có đủ rõ để chẩn đoán không?
8. Test có ổn định và chạy độc lập được không?

Một kỹ thuật thực tế là thử đọc test mà không xem implementation. Nếu không thể hiểu hành vi được bảo vệ hoặc expected value đến từ đâu, test cần được làm rõ.

## 13. Những dấu hiệu cho thấy test đang tối ưu coverage thay vì chất lượng

| Dấu hiệu | Rủi ro | Hành động |
|---|---|---|
| Test chỉ gọi hàm để chạy dòng mã | Không xác minh hành vi | Bổ sung assertion theo hợp đồng |
| Nhiều assertion chỉ kiểm tra giá trị truthy | Chấp nhận nhiều kết quả sai | So sánh giá trị hoặc cấu trúc chính xác |
| Expected được tính bằng cùng thuật toán | Test lặp lại lỗi implementation | Dùng oracle độc lập |
| Test không có trường hợp lỗi | Không bảo vệ hành vi từ chối | Bổ sung negative test và kiểm tra invariant |
| Coverage cao nhưng mutation sống nhiều | Assertion có thể không phát hiện thay đổi sai | Xem mutant sống và bổ sung test có mục đích |
| Snapshot thay đổi liên tục không review | Test trở thành thủ tục chấp nhận mọi thay đổi | Review diff snapshot và assert trường quan trọng |
| Test phụ thuộc mock quá sâu | Không phát hiện lỗi tích hợp | Thêm integration/contract test |
| Test rất dài và kiểm tra nhiều hành vi | Khó chẩn đoán khi thất bại | Tách test theo hành vi |
| Test flaky bị retry cho đến khi xanh | Che giấu lỗi thực tế | Sửa nguồn không ổn định và ghi nhận flaky test |

## 14. Checklist bổ sung kiểm thử có khẳng định ý nghĩa

- [ ] Test bắt nguồn từ yêu cầu hoặc hợp đồng hành vi rõ ràng.
- [ ] Mỗi test có một mục đích chính và tên mô tả hành vi.
- [ ] Expected value được xác định độc lập với logic đang kiểm tra.
- [ ] Assertion kiểm tra kết quả có ý nghĩa, không chỉ xác nhận hàm đã chạy.
- [ ] Trạng thái dữ liệu sau thao tác được xác minh khi cần.
- [ ] Tác dụng phụ quan trọng được kiểm tra.
- [ ] Trường hợp bị từ chối không tạo tác dụng phụ trái phép.
- [ ] Ngoại lệ được kiểm tra theo loại hoặc mã lỗi thuộc hợp đồng.
- [ ] Trường hợp biên, dữ liệu rỗng và dữ liệu sai được xem xét theo rủi ro.
- [ ] Invariant được kiểm tra sau chuỗi thao tác liên quan.
- [ ] Mock chỉ dùng để cô lập ranh giới phù hợp; có test tích hợp cho tương tác quan trọng.
- [ ] Snapshot được review và không thay thế assertion cụ thể.
- [ ] Coverage được dùng để tìm khoảng trống, không phải mục tiêu duy nhất.
- [ ] Mutation testing được cân nhắc cho module có rủi ro cao.
- [ ] Test ổn định, độc lập và không để lộ dữ liệu nhạy cảm trong log.
- [ ] CI lưu kết quả test và coverage gắn với đúng commit.
- [ ] Reviewer có thể giải thích test sẽ phát hiện loại lỗi nào.

Bổ sung kiểm thử có khẳng định ý nghĩa nghĩa là xác minh hành vi theo hợp đồng, dùng expected value độc lập và kiểm tra cả kết quả, trạng thái, lỗi lẫn tác dụng phụ quan trọng. Coverage cho biết test đã đi qua đâu; assertion cho biết điều gì phải đúng; mutation testing giúp đánh giá test có phát hiện một số thay đổi sai hay không. Khi các bằng chứng này được kết hợp trong review và CI, nhóm có thể cải thiện độ tin cậy của mã thay vì chỉ làm tăng tỷ lệ coverage.


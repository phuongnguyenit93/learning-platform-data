# Phân biệt dependency thật, dummy, stub, fake, spy và mock

Một thành phần phần mềm hiếm khi hoạt động độc lập. Dịch vụ đặt hàng có thể gọi kho dữ liệu, cổng thanh toán, dịch vụ gửi email, đồng hồ hệ thống hoặc API bên ngoài. Khi kiểm thử, các dependency này có thể làm test chậm, khó tái lập, tốn chi phí hoặc phụ thuộc môi trường. Nhóm cần quyết định khi nào dùng dependency thật và khi nào thay bằng một đối tượng hỗ trợ kiểm thử.

Các đối tượng thay thế thường được gọi chung là **test double**. Tuy nhiên, dummy, stub, fake, spy và mock có vai trò khác nhau. Nếu dùng lẫn lộn, test có thể xác minh nhầm điều không quan trọng, trở nên mong manh hoặc không còn kiểm tra được hợp đồng thực tế giữa các thành phần.

Bài học này phân biệt dependency thật với năm loại test double, giải thích cách chúng hoạt động ở ranh giới giữa các thành phần, đưa ví dụ cụ thể và hướng dẫn chọn loại phù hợp với mục tiêu kiểm thử.

Sau bài học, người học có thể:

- Xác định dependency thật và ranh giới cần kiểm soát trong một test.
- Phân biệt mục đích của dummy, stub, fake, spy và mock.
- Chọn test double theo nhu cầu cung cấp dữ liệu, ghi nhận tương tác hoặc thay thế một dịch vụ.
- Phân biệt kiểm tra trạng thái (state verification) và kiểm tra tương tác (interaction verification).
- Tránh mock quá mức và hiểu giới hạn của test dùng fake hoặc stub.
- Kết hợp test đơn vị, test tích hợp và contract test để xác minh cả logic lẫn kết nối thật.
- Viết test dễ đọc, ổn định và có expected result gắn với hành vi cần bảo vệ.

## 1. Dependency và ranh giới trong kiểm thử

Dependency (phụ thuộc) là thành phần mà một thành phần khác cần dùng để thực hiện công việc. Dependency có thể là đối tượng trong cùng tiến trình, module nội bộ, cơ sở dữ liệu, hệ thống tệp, đồng hồ, hàng đợi hoặc dịch vụ mạng.

Ví dụ, `OrderService` có thể phụ thuộc vào:

- `OrderRepository` để đọc và lưu đơn hàng.
- `PaymentGateway` để thu tiền.
- `EmailSender` để gửi xác nhận.
- `Clock` để xác định thời điểm tạo đơn.
- `InventoryService` để giữ hoặc trừ tồn kho.

Ranh giới (boundary) là điểm mà thành phần đang kiểm thử tương tác với dependency. Ranh giới có thể nằm ở lời gọi phương thức, interface, API, kết nối mạng, thao tác file hoặc truy vấn dữ liệu.

### 1.1. Sơ đồ phụ thuộc đơn giản

```mermaid
flowchart TD
    A[OrderService - thành phần được kiểm thử]
    A --> B[OrderRepository]
    A --> C[PaymentGateway]
    A --> D[EmailSender]
    A --> E[Clock]
    B --> F[(Database)]
    C --> G[Payment Provider]
    D --> H[Email Provider]
```

Trong một unit test cho `OrderService`, có thể thay một số dependency ở ranh giới để tập trung vào logic đặt hàng. Trong một integration test, có thể giữ `OrderRepository` và cơ sở dữ liệu thật của môi trường test để xác minh mapping và truy vấn. Trong end-to-end test, có thể đi qua nhiều thành phần thật hoặc sandbox được kiểm soát.

### 1.2. Vì sao không phải lúc nào cũng dùng dependency thật?

Dependency thật đem lại bằng chứng gần với cách hệ thống hoạt động trong môi trường thực, nhưng có thể:

- Chậm hoặc không ổn định do mạng và hệ thống bên ngoài.
- Tạo chi phí, gửi email thật hoặc phát sinh giao dịch thật.
- Cần tài khoản, dữ liệu hoặc cấu hình phức tạp.
- Khó tạo các tình huống hiếm như timeout, lỗi xác thực hoặc phản hồi sai định dạng.
- Làm test phụ thuộc thứ tự chạy hoặc trạng thái dùng chung.

Test double giúp kiểm soát những yếu tố này. Tuy nhiên, test double không tự chứng minh dependency thật có cùng hành vi. Vì vậy cần chọn ranh giới hợp lý và vẫn có test tích hợp hoặc contract test cho các kết nối quan trọng.

## 2. Dependency thật (real dependency)

Dependency thật là triển khai thực tế của thành phần mà hệ thống sẽ dùng, hoặc một instance thực của thành phần đó trong môi trường kiểm thử.

Ví dụ:

- Dùng cơ sở dữ liệu PostgreSQL chạy trong container test.
- Dùng implementation thật của `TaxCalculator` trong unit test.
- Dùng hệ thống tệp tạm để kiểm tra thao tác đọc/ghi.
- Dùng SDK thật kết nối đến sandbox của nhà cung cấp thanh toán.
- Dùng đồng hồ hệ thống thật khi thời gian không cần được kiểm soát.

### 2.1. Khi nào nên giữ dependency thật?

Giữ dependency thật khi chính hành vi của nó là điều cần xác minh hoặc khi thay thế sẽ làm mất bằng chứng quan trọng.

Ví dụ:

- Muốn kiểm tra câu truy vấn, transaction, constraint và mapping của repository: cần database thật trong integration test.
- Muốn kiểm tra serializer có tương thích với format thư viện đang dùng: dùng serializer thật.
- Muốn kiểm tra việc hệ thống tích hợp với sandbox nhà cung cấp: cần gửi request thực tới sandbox.
- Muốn kiểm tra logic tính thuế thuần, không có I/O: dùng implementation thật của bộ tính thuế, không cần fake.

### 2.2. Khi nào dependency thật gây khó khăn?

Nếu test chỉ nhằm kiểm tra `OrderService` xử lý kết quả thanh toán thành công hay thất bại, gọi nhà cung cấp thật trong từng test có thể không cần thiết. Một stub hoặc fake tại ranh giới `PaymentGateway` cho phép tạo kết quả xác định, nhanh và không phát sinh giao dịch ngoài ý muốn.

Không có quy tắc “dependency thật luôn tốt hơn” hoặc “mọi dependency đều phải mock”. Câu hỏi cần trả lời là: test đang cần bằng chứng gì, và dependency nào phải thật để tạo ra bằng chứng đó?

## 3. Test double là gì?

Test double là một đối tượng hoặc thành phần thay thế được đưa vào test để đóng vai dependency. Nó có thể cung cấp dữ liệu, thực hiện hành vi đơn giản, ghi lại lời gọi hoặc xác minh tương tác.

Năm vai trò thường được phân biệt:

| Loại | Vai trò chính | Câu hỏi mà nó hỗ trợ |
|---|---|---|
| Dummy | Được truyền vào nhưng không được dùng | Hàm có cần tham số này để đúng kiểu gọi không? |
| Stub | Trả lời theo dữ liệu đã cấu hình | Thành phần được kiểm thử xử lý thế nào khi dependency trả kết quả X? |
| Fake | Có triển khai hoạt động đơn giản thay dependency thật | Logic có hoạt động với một implementation nhẹ nhưng có hành vi không? |
| Spy | Ghi nhận các lời gọi thực tế để kiểm tra sau | Dependency đã được gọi với dữ liệu gì và bao nhiêu lần? |
| Mock | Đặt kỳ vọng tương tác và xác minh chúng | Thành phần có thực hiện đúng giao tiếp đã quy định không? |

Các loại này mô tả **vai trò trong test**, không nhất thiết là năm lớp riêng trong thư viện. Một framework có thể cung cấp một object vừa cấu hình được kết quả, vừa ghi nhận lời gọi. Khi mô tả test, hãy gọi tên theo cách test đang sử dụng object đó.

## 4. Dummy – đối tượng không được sử dụng

Dummy là một giá trị được truyền vào để thỏa chữ ký hàm hoặc interface, nhưng test không kỳ vọng thành phần được kiểm thử sẽ đọc hoặc gọi nó.

Ví dụ:

```javascript
function formatReceipt(order, logger) {
  return `Receipt for ${order.id}`;
}

test("format receipt from order id", () => {
  const order = { id: "ORD-101" };
  const unusedLogger = {};

  const result = formatReceipt(order, unusedLogger);

  expect(result).toBe("Receipt for ORD-101");
});
```

`unusedLogger` chỉ có mặt vì hàm nhận tham số logger; trong test này nó không cung cấp hành vi và không được sử dụng.

### 4.1. Đặc điểm của dummy

- Không cung cấp câu trả lời cần thiết cho logic.
- Không cần triển khai hành vi thực.
- Thường là `null`, object rỗng, giá trị mặc định hoặc một instance đơn giản.
- Nếu thành phần bắt đầu sử dụng dummy, test có thể lỗi hoặc cần thay bằng stub/fake phù hợp.

### 4.2. Khi nào dùng dummy?

Dùng khi tham số bắt buộc theo API nhưng không liên quan đến hành vi đang kiểm tra. Nếu test cần xác minh logger được gọi, object rỗng không còn phù hợp; khi đó có thể dùng spy.

Không nên truyền dummy cho một dependency mà thành phần thực sự cần dùng. Điều đó chỉ tạo lỗi runtime hoặc làm test không kiểm tra đúng mục tiêu.

## 5. Stub – cung cấp câu trả lời đã định trước

Stub là một test double trả về dữ liệu hoặc kết quả đã được cấu hình trước. Nó giúp điều khiển tình huống mà dependency cung cấp cho thành phần được kiểm thử.

Ví dụ, kiểm tra `OrderService` xử lý khi thanh toán thành công:

```javascript
const paymentGatewayStub = {
  charge: async () => ({
    status: "APPROVED",
    transactionId: "TX-9001"
  })
};

test("marks order paid when payment is approved", async () => {
  const repository = new InMemoryOrderRepository();
  const service = new OrderService(repository, paymentGatewayStub);

  const result = await service.placeOrder({
    customerId: "C-10",
    amount: 250000
  });

  expect(result.status).toBe("PAID");
  expect(result.transactionId).toBe("TX-9001");
});
```

Stub trả một phản hồi xác định để test tập trung vào cách `OrderService` xử lý trạng thái thanh toán.

### 5.1. Stub theo từng kịch bản

Có thể cấu hình stub trả về:

- Thanh toán được chấp nhận.
- Thanh toán bị từ chối.
- Timeout hoặc lỗi kết nối.
- Dữ liệu không tìm thấy.
- Danh sách rỗng.
- Phản hồi có trường tùy chọn bị thiếu.
- Lỗi tạm thời ở lần gọi đầu và thành công ở lần gọi sau.

Ví dụ stub lỗi:

```javascript
const paymentDeclinedStub = {
  charge: async () => ({
    status: "DECLINED",
    reason: "INSUFFICIENT_FUNDS"
  })
};
```

### 5.2. Stub không nhất thiết xác minh tương tác

Mục tiêu chính của stub là cung cấp câu trả lời. Nếu test chỉ dùng stub, nó không tự chứng minh dependency đã được gọi đúng số lần hoặc đúng tham số. Nếu điều đó là yêu cầu, kết hợp spy hoặc mock.

Ví dụ, stub trả `APPROVED` nhưng test không kiểm tra amount truyền vào. Service có thể gửi sai số tiền mà vẫn nhận kết quả thành công. Cần thêm assertion tương tác hoặc kiểm tra giao dịch ở một tầng phù hợp.

### 5.3. Tránh stub quá rộng

Một stub trả cùng kết quả cho mọi đầu vào có thể che lỗi ánh xạ tham số. Nếu hành vi phụ thuộc amount, currency hoặc customer ID, cấu hình stub theo các trường đó hoặc dùng fake có logic đơn giản. Đừng tạo stub phức tạp đến mức nó trở thành bản sao của hệ thống thật.

## 6. Fake – triển khai nhẹ nhưng có hành vi

Fake là một implementation hoạt động được, nhưng đơn giản hơn hoặc không phù hợp cho production. Fake mô phỏng một phần hợp đồng của dependency thật để test chạy nhanh và độc lập.

Ví dụ `InMemoryOrderRepository` lưu đơn hàng trong bộ nhớ thay vì database:

```javascript
class InMemoryOrderRepository {
  constructor() {
    this.orders = new Map();
  }

  async save(order) {
    this.orders.set(order.id, structuredClone(order));
  }

  async findById(id) {
    const order = this.orders.get(id);
    return order ? structuredClone(order) : null;
  }
}
```

Fake repository có hành vi lưu và đọc thật trong phạm vi bộ nhớ, nhưng không thực hiện transaction, constraint, isolation hoặc truy vấn SQL như database thật.

### 6.1. Fake khác stub như thế nào?

| Stub | Fake |
|---|---|
| Trả lời đã cấu hình trước | Thực hiện logic đơn giản để tạo kết quả |
| Thường không mô phỏng toàn bộ hành vi | Có một phần hành vi hoạt động |
| Dùng để kiểm soát phản hồi dependency | Dùng để thay dependency bằng implementation nhẹ |
| Ví dụ: luôn trả `APPROVED` | Ví dụ: repository bộ nhớ có thể lưu và truy vấn nhiều đơn |

Một stub có thể có nhiều nhánh trả lời, nhưng nó vẫn được xem là stub nếu vai trò chính là cung cấp phản hồi định trước. Một fake cần thực hiện hành vi dựa trên trạng thái hoặc dữ liệu đầu vào.

### 6.2. Ví dụ fake đồng hồ

Một `FakeClock` hoặc `FixedClock` có thể trả thời điểm do test kiểm soát:

```javascript
class FakeClock {
  constructor(now) {
    this.current = new Date(now);
  }

  now() {
    return new Date(this.current);
  }

  advance(milliseconds) {
    this.current = new Date(this.current.getTime() + milliseconds);
  }
}
```

Test có thể tiến thời gian để kiểm tra hết hạn mà không phải chờ thật. Fake clock có hành vi trạng thái đơn giản: thời gian hiện tại thay đổi theo lệnh `advance`.

### 6.3. Rủi ro của fake

Fake có thể không phản ánh các chi tiết quan trọng của dependency thật:

- Database thật có constraint, transaction và isolation khác.
- Hệ thống tệp thật có quyền, encoding và hành vi khóa file.
- Message broker thật có retry, ordering và delivery semantics.
- Fake clock không mô phỏng mọi đặc điểm của timezone hoặc clock hệ điều hành.

Vì vậy, fake hữu ích cho test nhanh nhưng cần integration test hoặc contract test để kiểm tra các khác biệt quan trọng với dependency thật.

## 7. Spy – ghi nhận tương tác đã xảy ra

Spy là một đối tượng ghi lại cách nó được gọi để test có thể kiểm tra tương tác sau khi thực thi. Spy thường không quyết định trước rằng một lời gọi bắt buộc phải xảy ra; nó ghi nhận những gì thực sự xảy ra.

Ví dụ:

```javascript
function createEmailSpy() {
  const calls = [];

  return {
    calls,
    async send(message) {
      calls.push(structuredClone(message));
      return { accepted: true };
    }
  };
}

test("sends confirmation to the order customer", async () => {
  const emailSpy = createEmailSpy();
  const service = new OrderService(repository, paymentStub, emailSpy);

  await service.confirmPaidOrder("ORD-101");

  expect(emailSpy.calls).toHaveLength(1);
  expect(emailSpy.calls[0].to).toBe("buyer@example.test");
  expect(emailSpy.calls[0].template).toBe("ORDER_PAID");
});
```

Spy trong ví dụ vừa ghi nhận lời gọi vừa trả kết quả đơn giản. Test xác minh số lần gửi và nội dung gửi.

### 7.1. Spy có thể bọc dependency thật

Một số framework cho phép spy lên một phương thức thật: lời gọi vẫn chạy implementation gốc, đồng thời framework ghi lại số lần và tham số. Đây thường được gọi là spy-on hoặc partial spy.

Ví dụ, spy có thể quan sát `logger.info` trong khi vẫn gọi logger thật. Cần chú ý side effect: nếu phương thức thật gửi log ra hệ thống ngoài hoặc ghi file, test vẫn có tác động đó.

### 7.2. Khi nào dùng spy?

- Kiểm tra email hoặc event được gửi với dữ liệu đúng.
- Kiểm tra repository được gọi để lưu một đối tượng cụ thể.
- Kiểm tra số lần retry.
- Kiểm tra dependency không được gọi khi thao tác bị từ chối.
- Ghi nhận thứ tự các lời gọi khi thứ tự là một phần của hợp đồng.

Spy phù hợp khi muốn quan sát tương tác thực tế mà không cần đặt một tập kỳ vọng nghiêm ngặt từ trước.

## 8. Mock – đặt kỳ vọng tương tác

Mock là test double được cấu hình với các kỳ vọng về cách thành phần được kiểm thử phải tương tác với nó. Sau khi chạy, mock xác minh các kỳ vọng đó có được đáp ứng hay không.

Ví dụ, khi đặt đơn hàng thành công, service phải gọi cổng thanh toán đúng một lần với đúng số tiền:

```javascript
const paymentMock = createMock();
paymentMock.expect("charge")
  .once()
  .withArgs({ amount: 250000, currency: "VND" })
  .returns({ status: "APPROVED", transactionId: "TX-9001" });

const service = new OrderService(repository, paymentMock);
await service.placeOrder({ amount: 250000, currency: "VND" });

paymentMock.verify();
```

Đây là pseudocode minh họa; API thực tế phụ thuộc framework. Điểm cốt lõi là kỳ vọng được thiết lập trước và được xác minh sau khi chạy.

### 8.1. Mock khác spy như thế nào?

| Spy | Mock |
|---|---|
| Ghi nhận lời gọi đã xảy ra | Định nghĩa kỳ vọng về lời gọi cần xảy ra |
| Thường kiểm tra sau khi hành động hoàn tất | Có thể kiểm tra kỳ vọng trong hoặc sau test |
| Có thể cho phép lời gọi ngoài dự kiến nếu test không kiểm tra | Framework thường có thể fail khi kỳ vọng không được đáp ứng hoặc có tương tác bị cấm |
| Hữu ích để quan sát | Hữu ích khi giao tiếp là một phần quan trọng của hợp đồng |

Ranh giới thuật ngữ có thể khác giữa framework. Một object được tạo bằng API `mock` có thể được dùng như stub hoặc spy. Hãy phân loại theo vai trò: nó cung cấp câu trả lời, ghi nhận lời gọi hay xác minh kỳ vọng?

### 8.2. Khi nào nên dùng mock?

- Một yêu cầu phải gửi đúng một lệnh thanh toán.
- Khi từ chối quyền, service không được gọi thao tác ghi dữ liệu.
- Khi retry, dependency phải được gọi tối đa số lần theo chính sách.
- Một event phải được phát sau khi giao dịch commit.
- Thứ tự lời gọi là quan trọng và được quy định rõ.

Không nên mock mọi lời gọi nội bộ. Nếu test kỳ vọng từng chi tiết triển khai không phải hợp đồng, thay đổi refactor nhỏ có thể làm test fail dù hành vi bên ngoài vẫn đúng.

## 9. So sánh sáu loại dependency và test double

| Loại | Có hành vi hoạt động? | Có ghi nhận tương tác? | Có xác minh kỳ vọng tự động? | Ví dụ |
|---|---|---|---|---|
| Dependency thật | Có, implementation thực | Tùy công cụ quan sát | Không mặc định | PostgreSQL test instance |
| Dummy | Không cần | Không | Không | Object rỗng chỉ để truyền tham số |
| Stub | Trả kết quả định trước | Không nhất thiết | Không mặc định | Gateway trả `DECLINED` |
| Fake | Có, nhưng đơn giản hóa | Có thể | Không mặc định | Repository trong bộ nhớ |
| Spy | Có thể có hoặc bọc hành vi thật | Có | Thường assertion được viết trong test | Email sender ghi lại message |
| Mock | Có thể cung cấp response giả | Có | Có kỳ vọng được xác minh | Gateway phải nhận đúng amount đúng một lần |

Điểm khác biệt quan trọng nhất nằm ở mục đích của test double, không phải tên lớp hoặc API của thư viện.

## 10. State verification và interaction verification

Hai cách kiểm tra phổ biến bổ sung cho nhau.

### 10.1. State verification – kiểm tra trạng thái

State verification kiểm tra trạng thái hoặc kết quả sau hành động.

Ví dụ:

```javascript
await service.addItem(cartId, "SKU-01", 2);

const cart = await repository.findCart(cartId);
expect(cart.items["SKU-01"].quantity).toBe(2);
expect(cart.total).toBe(200000);
```

Test kiểm tra dữ liệu cuối cùng. Nó không nhất thiết quan tâm repository đã được gọi bao nhiêu lần nếu trạng thái cuối đúng và số lần gọi không thuộc hợp đồng.

### 10.2. Interaction verification – kiểm tra tương tác

Interaction verification kiểm tra cách thành phần giao tiếp với dependency: lời gọi, tham số, số lần hoặc thứ tự.

Ví dụ:

```javascript
await service.addItem(cartId, "SKU-01", 2);

expect(repository.save).toHaveBeenCalledTimes(1);
expect(repository.save).toHaveBeenCalledWith(
  expect.objectContaining({ id: cartId })
);
```

Đây là bằng chứng về tương tác, không tự chứng minh dữ liệu được database lưu đúng. Muốn kiểm tra tính bền vững, cần test phù hợp với repository thật hoặc integration test.

### 10.3. Chọn cách xác minh theo hợp đồng

| Câu hỏi | Cách kiểm tra phù hợp |
|---|---|
| Đơn hàng có chuyển sang PAID không? | State verification |
| Số dư có giảm đúng không? | State verification |
| Gateway có nhận đúng amount không? | Spy/mock interaction verification |
| Khi bị từ chối có tránh gọi repository.save không? | Spy/mock để kiểm tra không gọi, kèm state verification |
| SQL/transaction có lưu đúng và rollback đúng không? | Integration test với database thật |

Không chọn interaction verification chỉ vì dễ mock. Nếu hành vi được định nghĩa bằng kết quả cuối, ưu tiên kiểm tra kết quả đó. Dùng interaction assertion khi giao tiếp với dependency là một phần quan trọng của hợp đồng.

## 11. Ví dụ tổng hợp: kiểm thử OrderService

Giả sử `OrderService` thực hiện:

1. Kiểm tra dữ liệu đơn hàng.
2. Lưu đơn ở trạng thái `PENDING_PAYMENT`.
3. Gọi `PaymentGateway`.
4. Nếu được duyệt, cập nhật đơn thành `PAID`.
5. Gửi email xác nhận.

### 11.1. Chọn test double cho unit test

| Dependency | Lựa chọn | Lý do |
|---|---|---|
| OrderRepository | Fake | Cần lưu/đọc trạng thái đơn trong bộ nhớ |
| PaymentGateway | Stub hoặc mock | Điều khiển kết quả thanh toán; kiểm tra amount nếu cần |
| EmailSender | Spy | Xác minh email được gửi đúng nội dung sau khi thanh toán |
| Clock | Fake | Kiểm soát thời điểm tạo đơn |
| TaxCalculator thuần | Dependency thật | Logic tính thuế là phần đang cần kiểm thử |

### 11.2. Test thanh toán thành công

- Stub gateway trả `APPROVED`.
- Fake repository lưu trạng thái.
- Spy email ghi nhận nội dung gửi.
- Fake clock trả thời điểm xác định.

Expected result:

- Đơn hàng được lưu với trạng thái `PAID`.
- Transaction ID được liên kết đúng.
- Email xác nhận được gửi đúng một lần tới người mua.
- Tổng tiền và timestamp đúng theo dữ liệu đầu vào và clock.

### 11.3. Test thanh toán bị từ chối

- Stub gateway trả `DECLINED`.
- Fake repository lưu trạng thái từ chối hoặc trạng thái chờ xử lý theo hợp đồng.
- Spy email xác nhận thành công không ghi nhận lời gọi.

Expected result:

- Đơn hàng không ở trạng thái `PAID`.
- Không gửi email xác nhận thanh toán thành công.
- Không ghi nhận transaction thành công.
- Thông tin lỗi được xử lý theo hợp đồng.

### 11.4. Test tích hợp với dependency thật

Một integration test riêng nên kiểm tra:

- `OrderRepository` thật lưu và đọc đơn đúng.
- Transaction và rollback hoạt động đúng.
- Mapping dữ liệu và constraint được áp dụng.
- Adapter `PaymentGateway` tạo request đúng định dạng và xử lý response từ sandbox.

Unit test dùng double giúp kiểm tra logic nhanh; integration test giúp xác minh các ranh giới thật. Hai loại test trả lời các câu hỏi khác nhau.

## 12. Contract test giữa fake và dependency thật

Fake có nguy cơ lệch khỏi hành vi dependency thật. Contract test giúp xác minh nhiều implementation cùng tuân theo một hợp đồng quan sát được.

Ví dụ, `OrderRepository` có hai implementation:

- `InMemoryOrderRepository` dùng trong unit test.
- `SqlOrderRepository` dùng trong ứng dụng thật.

Có thể định nghĩa một bộ contract test chung:

1. Lưu đơn hàng rồi đọc lại theo ID.
2. Không tìm thấy ID phải trả `null` hoặc kết quả theo hợp đồng.
3. Lưu lại cùng ID tuân theo chính sách cập nhật.
4. Trường bắt buộc và kiểu dữ liệu được bảo toàn.
5. Transaction rollback không để lại bản ghi một phần nếu hợp đồng yêu cầu nguyên tử.

Chạy phần hợp đồng phù hợp trên cả fake và implementation thật. Không phải mọi đặc điểm nội bộ đều cần giống nhau; điều cần thống nhất là hành vi được công bố qua interface.

### 12.1. Contract test không thay thế integration test đầy đủ

Contract test có thể xác minh một tập hành vi đã chọn. Nó không tự chứng minh hiệu năng, concurrency, isolation hoặc mọi đặc điểm của database thật. Với ranh giới có rủi ro cao, vẫn cần integration test theo phạm vi phù hợp.

## 13. Chọn test double theo mục tiêu

Hãy bắt đầu từ câu hỏi cần kiểm chứng:

| Mục tiêu | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Chỉ cần tham số để hàm chạy, không dùng đến | Dummy | Không cần hành vi |
| Cần dependency trả một kết quả xác định | Stub | Kiểm soát tình huống đầu vào |
| Cần implementation nhẹ có thể lưu/đọc hoặc tính toán đơn giản | Fake | Hành vi thực thi được nhưng đơn giản |
| Cần biết lời gọi thực tế và tham số | Spy | Quan sát sau khi chạy |
| Cần buộc một tương tác cụ thể phải xảy ra hoặc không được xảy ra | Mock | Xác minh kỳ vọng tương tác |
| Cần xác minh tích hợp thật | Dependency thật | Giữ ranh giới thật trong test tích hợp |

### 13.1. Một số câu hỏi quyết định

- Nếu dependency không được gọi, test có còn đúng mục tiêu không?
- Test cần điều khiển response hay cần kiểm tra lời gọi?
- Hành vi dependency có đơn giản để fake mà không sao chép implementation không?
- Có thể kiểm tra trạng thái cuối thay vì kiểm tra từng lời gọi nội bộ không?
- Ranh giới này có cần contract/integration test để xác minh tương thích không?
- Test double có thể tạo side effect hoặc trạng thái dùng chung không?

## 14. Các lỗi thường gặp khi dùng test double

**Mock mọi thứ.** Test bị khóa vào chi tiết triển khai và fail khi refactor dù hành vi không đổi. Chỉ mock những tương tác có ý nghĩa theo hợp đồng.

**Dùng stub nhưng tưởng đã xác minh lời gọi.** Stub cung cấp response; nó không tự chứng minh tham số hoặc số lần gọi. Dùng spy/mock nếu cần kiểm tra tương tác.

**Dùng fake quá giống production.** Fake phức tạp có thể tạo ra một implementation thứ hai cần bảo trì và cũng có thể chứa lỗi. Giữ fake nhỏ, tập trung vào hợp đồng cần thiết.

**Dùng fake để kết luận database thật đúng.** Fake trong bộ nhớ không mô phỏng transaction, constraint, locking hoặc SQL. Cần integration test.

**Mock implementation nội bộ thay vì ranh giới.** Test biết quá nhiều về thứ tự gọi private helper hoặc tên phương thức nội bộ. Ưu tiên kiểm tra hành vi công khai và collaborator ở ranh giới có ý nghĩa.

**Spy trên dependency thật nhưng quên side effect.** Phương thức vẫn chạy implementation gốc, có thể gửi email, ghi file hoặc gọi mạng. Cần hiểu spy đang wrap hay thay thế hành vi.

**Mock quá chặt thứ tự lời gọi.** Nếu thứ tự không phải một phần của hợp đồng, assertion thứ tự làm test mong manh. Chỉ kiểm tra thứ tự khi nghiệp vụ yêu cầu.

**Không xác minh trạng thái cuối.** Một mock xác nhận `save()` được gọi không chứng minh dữ liệu lưu đúng. Bổ sung state assertion hoặc integration test phù hợp.

**Không kiểm tra contract của test double.** Stub/fake có thể lệch khỏi dependency thật và khiến unit test xanh trong khi tích hợp thất bại. Dùng contract test và test tích hợp.

## 15. Checklist review test có sử dụng double

Trước khi chấp nhận test, hãy kiểm tra:

- Dependency và ranh giới đang kiểm tra đã được xác định chưa?
- Có lý do rõ ràng để giữ dependency thật hoặc thay bằng double không?
- Vai trò double được gọi đúng theo cách nó đang được dùng không?
- Dummy có thực sự không được sử dụng không?
- Stub có trả đúng kịch bản cần kiểm tra không?
- Fake có đơn giản, có hành vi cần thiết và không sao chép quá nhiều logic production không?
- Spy có ghi nhận đúng lời gọi và có chạy side effect thật hay không?
- Mock có kỳ vọng gắn với hợp đồng, không khóa vào chi tiết nội bộ không?
- Test có kiểm tra state khi state là kết quả quan trọng không?
- Test có kiểm tra interaction khi giao tiếp là một phần của hợp đồng không?
- Các trường hợp thành công, từ chối, lỗi và retry có được kiểm tra phù hợp không?
- Ranh giới quan trọng có integration/contract test bổ sung không?
- Test double có được tạo mới hoặc reset giữa các test không?
- Test có thể chạy độc lập, ổn định và không phụ thuộc thứ tự không?

## 16. Tự kiểm tra kiến thức

1. Dummy khác stub ở điểm nào?
2. Vì sao fake repository không chứng minh SQL repository thật hoạt động đúng?
3. Một spy ghi nhận lời gọi khác mock đặt kỳ vọng tương tác như thế nào?
4. Khi nào nên giữ dependency thật trong test?
5. Nếu test cần xác minh `PaymentGateway` nhận đúng số tiền và được gọi đúng một lần, nên dùng loại double nào?
6. Vì sao mock mọi phương thức nội bộ có thể làm test mong manh?
7. Contract test giúp giải quyết rủi ro nào khi dùng fake?
8. Kiểm tra `repository.save` đã được gọi có chứng minh dữ liệu đã lưu thành công không?

**Gợi ý trả lời:**

1. Dummy chỉ được truyền vào và không được dùng; stub cung cấp câu trả lời định trước cho dependency.
2. Fake thường chỉ lưu trong bộ nhớ, không mô phỏng SQL, transaction, constraint, isolation hoặc locking của database thật.
3. Spy ghi nhận tương tác đã xảy ra để assertion sau; mock định nghĩa kỳ vọng và xác minh tương tác đó có được đáp ứng.
4. Khi hành vi dependency thật là mục tiêu kiểm tra hoặc việc thay thế làm mất bằng chứng quan trọng, chẳng hạn truy vấn, transaction hoặc adapter tích hợp.
5. Mock, hoặc spy có assertion về số lần và tham số. Lựa chọn phụ thuộc framework và cách test xác minh tương tác.
6. Vì test phụ thuộc cấu trúc triển khai; refactor đổi cách tổ chức nhưng giữ hành vi có thể làm test fail.
7. Nó xác minh fake và implementation thật cùng tuân theo các hành vi được công bố qua interface.
8. Không. Cần kiểm tra trạng thái lưu qua repository thật hoặc integration test; lời gọi chỉ chứng minh phương thức đã được gọi.

## 17. Ghi nhớ về dependency và test double

- Dependency thật là implementation thực; test double là đối tượng thay thế được dùng có chủ đích tại ranh giới.
- Dummy chỉ thỏa tham số và không được dùng; stub trả kết quả định trước.
- Fake có hành vi hoạt động đơn giản; spy ghi nhận lời gọi; mock xác minh kỳ vọng tương tác.
- Tên framework không quyết định vai trò; hãy phân loại theo mục đích sử dụng trong test.
- State verification kiểm tra kết quả/trạng thái; interaction verification kiểm tra cách giao tiếp với dependency.
- Không mock mọi thứ và không xem fake là bằng chứng cho dependency thật.
- Dùng contract test và integration test để kiểm tra các ranh giới quan trọng.
- Chọn double theo câu hỏi cần kiểm chứng, giữ test dễ hiểu và assertion gắn với hợp đồng.

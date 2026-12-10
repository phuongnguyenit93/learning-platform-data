# Đánh giá độ sâu assertion bên cạnh độ rộng coverage

Một bộ test có thể chạy qua rất nhiều dòng code, nhiều endpoint và nhiều kịch bản nhưng vẫn bỏ lọt lỗi nếu assertion quá nông. Ví dụ test gọi API tạo đơn, nhận HTTP 200 rồi kết luận thành công; trong khi đơn có thể thiếu dòng hàng, tổng tiền sai, payment chưa được ghi nhận hoặc event xác nhận bị phát hai lần. Ngược lại, một test có nhiều assertion chi tiết nhưng chỉ kiểm tra một happy path cũng không chứng minh được các nhánh lỗi, quyền truy cập, giá trị biên hay trạng thái cạnh tranh đã được bao phủ.

**Độ rộng coverage** cho biết phạm vi yêu cầu, hành vi, dữ liệu, nhánh hoặc rủi ro đã được test chạm tới. **Độ sâu assertion** cho biết mỗi test xác minh kết quả đến mức nào: có kiểm tra đúng contract, trạng thái cuối, side effect, invariant và các điều kiện không được xảy ra hay chỉ kiểm tra một tín hiệu bề mặt.

Hai chiều này bổ sung cho nhau. Bộ test có chất lượng cần chạm đủ những vùng rủi ro quan trọng và có oracle đủ mạnh để chứng minh hành vi đúng. Trong module **VALIDATION_TESTING_TEST_DESIGN**, việc đánh giá cả breadth lẫn depth giúp biến yêu cầu thành test case có đầu vào, expected result và khả năng truy vết rõ ràng.

## 1. Phân biệt độ rộng coverage và độ sâu assertion

Coverage thường trả lời câu hỏi “đã kiểm tra những gì?”. Assertion depth trả lời “đã xác minh điều gì về mỗi thứ đã kiểm tra?”.

| Chiều đánh giá | Câu hỏi chính | Ví dụ |
|---|---|---|
| Độ rộng coverage | Những requirement, scenario, branch, state và data class nào đã được chạm tới? | Có test tạo đơn, hủy đơn, retry, hết tồn kho và không đủ quyền |
| Độ sâu assertion | Mỗi test có kiểm tra đúng kết quả và invariant liên quan không? | Test tạo đơn kiểm tra response, order record, tổng tiền, ledger và event |
| Traceability | Bằng chứng test liên kết với yêu cầu và rủi ro nào? | Test ID gắn Requirement ID, Risk ID và execution result |
| Độ tin cậy | Kết quả pass có thực sự chứng minh điều cần chứng minh không? | Assertion phát hiện được một thay đổi sai trong logic |

### 1.1. Ví dụ coverage rộng nhưng assertion nông

Giả sử một API quản lý đơn hàng có các tình huống:

- Tạo đơn hợp lệ.
- Tạo đơn khi hết tồn kho.
- Hủy đơn.
- Retry cùng yêu cầu.
- Cập nhật trạng thái khi không có quyền.
- Cập nhật đơn đã giao.

Bộ test có sáu test tương ứng, nhưng tất cả chỉ kiểm tra response có status nằm trong nhóm 2xx hoặc 4xx. Bộ test có vẻ rộng vì đã chạy sáu tình huống, nhưng chưa kiểm tra:

- Đơn có được tạo đúng một lần không.
- Tồn kho có bị trừ đúng không.
- Đơn bị từ chối có để lại dữ liệu dở dang không.
- Retry có tạo payment hoặc event trùng không.
- Người không có quyền có làm thay đổi dữ liệu không.
- Đơn đã giao có giữ nguyên trạng thái khi request bị từ chối không.

Breadth có thể tốt nhưng depth còn yếu.

### 1.2. Assertion sâu nhưng coverage hẹp

Một test tạo đơn có thể kiểm tra rất chi tiết:

- HTTP status.
- Response body.
- Order ID.
- Từng dòng hàng.
- Tổng tiền và phí.
- Trạng thái đơn.
- Inventory ledger.
- Payment record.
- Event outbox.
- Audit record.

Đây là assertion depth tốt cho một scenario. Nhưng nếu chỉ có test này, bộ test vẫn chưa bao phủ hết trường hợp hết tồn, retry, quyền truy cập, hủy đơn hoặc cập nhật trạng thái không hợp lệ.

### 1.3. Mục tiêu là cân bằng theo rủi ro

Không cần mọi test đều có hàng chục assertion. Độ sâu phù hợp phụ thuộc vào:

- Hậu quả nếu hành vi sai.
- Contract mà test đang xác minh.
- Số thành phần và side effect liên quan.
- Khả năng quan sát trạng thái.
- Tầng test.
- Chi phí và độ ổn định của assertion.

Một unit test cho hàm chuẩn hóa chuỗi có thể chỉ cần kiểm tra giá trị trả về. Một integration test cho thanh toán có thể cần kiểm tra response, transaction, ledger và idempotency. Đánh giá depth phải theo mục tiêu test, không theo số lượng assertion đơn thuần.

## 2. Coverage có nhiều loại và nhiều mẫu số

Từ “coverage” thường được dùng cho nhiều phép đo khác nhau. Cần nêu rõ đang đo loại nào, phạm vi nào và mẫu số được xác định ra sao.

| Loại coverage | Đo lường | Giới hạn |
|---|---|---|
| Requirement coverage | Yêu cầu có ít nhất một test liên kết | Không nói test có assertion đủ mạnh không |
| Risk coverage | Rủi ro có biện pháp kiểm thử | Không chứng minh rủi ro đã được giảm đủ |
| Scenario coverage | Các tình huống nghiệp vụ đã được kiểm tra | Có thể bỏ sót dữ liệu biên hoặc nhánh nội bộ |
| Data coverage | Lớp dữ liệu, giá trị biên và tổ hợp đã được dùng | Không chứng minh mọi đường xử lý đúng |
| State coverage | Trạng thái và chuyển trạng thái đã được kiểm tra | Không nhất thiết bao phủ mọi chuỗi chuyển trạng thái |
| Branch coverage | Nhánh điều kiện đã được thực thi | Không chứng minh kết quả nhánh được assertion đúng |
| Condition coverage | Các điều kiện Boolean nhận cả true và false | Không nhất thiết bao phủ mọi tương tác điều kiện |
| Statement/line coverage | Dòng lệnh đã được thực thi | Dòng chạy qua có thể không có assertion hữu ích |
| API/contract coverage | Endpoint, operation hoặc contract được test | Không chứng minh mọi quy tắc nghiệp vụ phía sau |
| Mutation score | Tỷ lệ mutant bị test phát hiện | Phụ thuộc tập mutation và mutant được chọn |

### 2.1. Code coverage không đồng nghĩa behavioral coverage

Một dòng code có thể được thực thi mà test không kiểm tra tác động của nó. Ví dụ:

~~~python
def apply_discount(total, percent):
    discounted = total - total * percent / 100
    return discounted
~~~

Test gọi hàm và chỉ kiểm tra kết quả không phải None có thể đạt statement coverage, nhưng không xác minh mức giảm đúng. Nếu công thức bị đổi từ trừ sang cộng, test vẫn pass.

Code coverage hữu ích để tìm code chưa được thực thi, nhưng không đủ để chứng minh hành vi đúng. Cần kết hợp coverage với assertion review, requirement traceability và kiểm tra rủi ro.

### 2.2. Mẫu số phải rõ

Requirement coverage có thể được tính:

\[
\text{Requirement coverage} =
\frac{\text{Số requirement có test liên kết}}
{\text{Tổng requirement trong phạm vi}}
\times 100\%
\]

Nhưng nếu một requirement chỉ có test kiểm tra HTTP 200, nó vẫn được tính là “có test” theo công thức đơn giản. Vì vậy nên phân biệt:

- Requirement được liên kết với test.
- Requirement có test đã thực thi.
- Requirement có bằng chứng assertion đạt yêu cầu.
- Requirement có rủi ro residual đã được review.

Không nên gộp tất cả thành một tỷ lệ duy nhất mà không nói rõ định nghĩa.

### 2.3. Coverage không phải danh sách số lượng test

Một trăm test có thể lặp lại cùng một happy path với dữ liệu hơi khác. Mười test được thiết kế theo requirement, decision table, boundary, state transition và risk có thể bao phủ nhiều hành vi hơn.

Khi review, hãy hỏi mỗi test bổ sung một vùng hành vi hoặc một bằng chứng mới nào. Nếu hai test có cùng đầu vào, cùng đường đi và cùng oracle, cần xem liệu chúng có thật sự tạo thêm coverage.

## 3. Độ sâu assertion là gì?

Assertion là điều kiện mà test dùng để xác minh kết quả thực tế so với expected result. Assertion depth là mức độ đầy đủ và có ý nghĩa của các điều kiện đó đối với mục tiêu test.

Có thể xem xét các lớp assertion:

1. **Tín hiệu hoàn tất:** thao tác kết thúc hoặc response được trả về.
2. **Contract:** status, schema, header và cấu trúc response đúng.
3. **Giá trị nghiệp vụ:** các trường và phép tính có giá trị đúng.
4. **Trạng thái lưu trữ:** dữ liệu được commit hoặc không bị thay đổi ngoài ý muốn.
5. **Side effect:** event, ledger, notification hoặc tác động ngoài được phát đúng.
6. **Invariant:** các quy tắc phải luôn đúng sau thao tác.
7. **Negative guarantee:** điều không được xảy ra đã không xảy ra.
8. **Traceability:** bằng chứng đủ để liên kết kết quả với requirement và risk.

Không phải test nào cũng cần tất cả lớp. Hãy chọn các lớp cần thiết để chứng minh mục tiêu và không tạo assertion thừa, mong manh hoặc phụ thuộc chi tiết triển khai.

### 3.1. Assertion kiểm tra tín hiệu bề mặt

Ví dụ:

~~~javascript
const response = await createOrder(payload);
expect(response.status).toBe(200);
~~~

Assertion này chứng minh API trả status 200. Nó không chứng minh đơn được lưu đúng hoặc không có side effect trùng.

### 3.2. Assertion kiểm tra contract

~~~javascript
expect(response.status).toBe(201);
expect(response.body).toMatchObject({
  status: "PENDING",
  currency: "VND"
});
expect(response.body.orderId).toBeTruthy();
~~~

Test đã kiểm tra thêm contract và một số trường quan trọng. Tuy nhiên, nếu yêu cầu bao gồm tổng tiền và tồn kho, vẫn cần assertion tương ứng.

### 3.3. Assertion kiểm tra trạng thái nghiệp vụ

~~~javascript
const order = await orderRepository.findById(response.body.orderId);

expect(order.status).toBe("PENDING");
expect(order.totalAmount).toBe(375000);
expect(order.items).toHaveLength(2);
expect(order.items[0].quantity).toBe(2);
~~~

Các assertion này kiểm tra dữ liệu đã lưu. Cần lấy trạng thái từ nguồn dữ liệu có thẩm quyền và tránh đọc qua cùng một code path có thể chứa chính lỗi đang kiểm tra.

### 3.4. Assertion kiểm tra side effect và invariant

~~~javascript
expect(await inventoryLedger.totalReserved("SKU-01")).toBe(2);
expect(await outbox.countByOperationId(operationId)).toBe(1);
expect(await orders.countByOperationId(operationId)).toBe(1);
~~~

Các assertion này kiểm tra reservation, event outbox và uniqueness theo operation ID. Chúng hữu ích khi mục tiêu là bảo vệ tác động xuyên nhiều thành phần.

## 4. Thiết kế oracle trước khi viết assertion

Oracle là cơ sở để quyết định kết quả thực tế đúng hay sai. Assertion chỉ mạnh khi oracle phản ánh đúng yêu cầu.

Trước khi viết test, hãy xác định:

- Điều kiện đầu vào và trạng thái ban đầu.
- Hành động được thực hiện.
- Response hoặc output mong đợi.
- Trạng thái nào phải thay đổi.
- Trạng thái nào phải giữ nguyên.
- Side effect nào phải phát sinh.
- Side effect nào không được phát sinh.
- Invariant nào phải đúng sau khi thao tác kết thúc.
- Thời điểm và nguồn dữ liệu dùng để quan sát.

### 4.1. Oracle từ nhiều nguồn

Một workflow có thể cần nhiều nguồn bằng chứng:

| Nguồn | Có thể chứng minh |
|---|---|
| API response | Contract và kết quả đồng bộ |
| Database | Trạng thái đã commit |
| Ledger | Tác động tài chính hoặc số lượng |
| Event outbox/broker | Event được tạo hoặc gửi theo contract |
| Audit log | Actor, thời điểm và thay đổi |
| Cache | Trạng thái cache theo consistency policy |
| External provider sandbox | Kết quả tích hợp bên ngoài |
| Metrics/trace | Thời gian, số lần gọi và đường đi xử lý |

Không nhất thiết đọc trực tiếp database cho mọi test. Có thể dùng API hoặc event nếu đó là contract công khai. Nhưng với rủi ro dữ liệu quan trọng, cần một nguồn độc lập đủ tin cậy để xác minh.

### 4.2. Tránh oracle kiểm tra chính implementation

Nếu test dùng cùng hàm tính tổng để tạo expected result và thực thi actual result, cùng một lỗi có thể khiến cả hai cùng sai nhưng test vẫn pass.

Ví dụ không tốt:

~~~javascript
const expected = calculateTotal(input);
const actual = await checkout(input);
expect(actual.total).toBe(expected);
~~~

Nếu calculateTotal chính là hàm đang được kiểm tra, expected không độc lập. Nên dùng ví dụ đã tính trước, bảng quyết định được review hoặc một model độc lập.

### 4.3. Expected result phải đủ cụ thể

“Đơn được tạo thành công” chưa đủ nếu yêu cầu có nhiều trường và side effect. Có thể cụ thể hóa:

- Một order tồn tại với operation ID.
- Trạng thái là PENDING.
- Có đúng hai dòng hàng.
- Tổng tiền là 375.000 VND.
- Tồn kho được reserve theo quantity.
- Một event OrderCreated được ghi nhận.
- Không có payment capture khi đơn chưa thanh toán.

Mức chi tiết phụ thuộc test objective. Mỗi assertion cần có lý do từ contract hoặc risk.

## 5. Độ sâu assertion theo mục tiêu test

Không phải lúc nào càng nhiều assertion càng tốt. Hãy xác định depth theo phạm vi và tầng test.

| Loại test | Assertion thường cần |
|---|---|
| Unit cho hàm thuần | Giá trị trả về, exception và các biên liên quan |
| Unit cho state machine | Trạng thái mới, event phát ra và chuyển trạng thái bị cấm |
| API contract | Status, schema, header, error body và semantics |
| Integration database | Commit/rollback, record, constraint và invariant |
| Concurrency | Response từng thao tác, trạng thái cuối, ledger và uniqueness |
| E2E workflow | Mục tiêu người dùng, trạng thái cuối và side effect cốt lõi |
| Performance | Percentile, throughput, error rate, queue và resource budget |
| Security | Quyền được phép, quyền bị từ chối và không rò rỉ dữ liệu |

### 5.1. Không kiểm tra chi tiết không thuộc contract

Assertion có thể quá sâu theo hướng sai nếu kiểm tra:

- Thứ tự gọi private method không có ý nghĩa nghiệp vụ.
- Tên biến hoặc cấu trúc nội bộ dễ thay đổi.
- Exact log message không phải contract.
- Số câu SQL thay vì kết quả dữ liệu.
- Chi tiết layout không liên quan yêu cầu.

Những assertion này có thể làm test fail khi refactor hợp lệ. Assertion tốt kiểm tra hành vi quan sát được ở ranh giới phù hợp.

### 5.2. Một test có thể có nhiều oracle độc lập

Với một thao tác thanh toán, có thể kiểm tra:

- Response cho client.
- Payment state trong hệ thống.
- Ledger debit/credit.
- Idempotency record.
- Event được phát.

Các oracle độc lập giúp phát hiện trường hợp response thành công nhưng dữ liệu không commit, hoặc dữ liệu commit nhưng event bị lặp.

## 6. Assertion dương tính và âm tính

Assertion dương tính kiểm tra điều phải xảy ra. Assertion âm tính kiểm tra điều không được xảy ra.

Ví dụ:

- Dương tính: user có quyền xem hóa đơn thì API trả hóa đơn đúng.
- Âm tính: user không có quyền thì API không trả dữ liệu hóa đơn.
- Dương tính: đơn hợp lệ tạo reservation.
- Âm tính: đơn bị từ chối không tạo reservation hoặc payment.

Negative assertion đặc biệt quan trọng với authorization, transaction rollback, retry và concurrency.

### 6.1. Không có dữ liệu rò rỉ

Chỉ kiểm tra status 403 chưa đủ nếu response vẫn chứa dữ liệu nhạy cảm trong body. Test cần xác minh:

- Status và error contract đúng.
- Không trả trường dữ liệu bị cấm.
- Không tạo thay đổi dữ liệu.
- Không phát side effect.
- Audit ghi nhận từ chối nếu contract yêu cầu.

### 6.2. Không có side effect sau thất bại

Một thao tác bị từ chối có thể vẫn để lại side effect nếu transaction boundary sai.

Ví dụ đặt hàng không đủ tồn kho:

- API trả lỗi insufficient stock.
- Không có order ở trạng thái đã xác nhận.
- Không có reservation mới.
- Không có payment capture.
- Không có event OrderConfirmed.

Negative assertion cần xác định chính xác những side effect nào bị cấm. Một event từ chối hoặc audit failure vẫn có thể được phép.

### 6.3. Phân biệt absence với eventual consistency

Nếu event được xử lý bất đồng bộ, kiểm tra ngay lập tức rằng record chưa tồn tại có thể tạo false failure. Cần xác định consistency model và chờ điều kiện phù hợp.

Ví dụ nếu contract quy định event sẽ được xử lý trong vòng 5 giây, test có thể chờ trạng thái cuối trong giới hạn đó. Nếu hết hạn, ghi nhận timeout và bằng chứng. Không dùng sleep cố định rồi giả định mọi hệ thống đã ổn định.

## 7. Độ sâu assertion cho các loại kết quả

### 7.1. Kiểm tra response

Nên xác minh:

- Status code.
- Content type.
- Schema.
- Trường bắt buộc.
- Kiểu dữ liệu.
- Error code và thông điệp theo contract.
- Header như ETag, Location hoặc correlation ID nếu có ý nghĩa.
- Không trả trường nhạy cảm ngoài phạm vi.

Không nên chỉ kiểm tra status nếu response body là một phần contract.

### 7.2. Kiểm tra trạng thái lưu trữ

Với dữ liệu được commit, có thể kiểm tra:

- Record tồn tại hoặc không tồn tại.
- Các field quan trọng.
- Quan hệ và foreign key.
- Version.
- Unique key.
- Tổng hợp dữ liệu.
- Transaction boundary.

Không nhất thiết assert mọi cột. Tập trung vào field có ý nghĩa với requirement và risk.

### 7.3. Kiểm tra side effect

Side effect có thể là:

- Event.
- Notification.
- Ledger entry.
- Payment provider request.
- Reservation.
- Audit record.
- Cache invalidation.
- File hoặc object được tạo.

Test cần phân biệt “được tạo”, “được gửi”, “được consumer xử lý” và “được xác nhận”. Những trạng thái này có thể xảy ra ở các thời điểm khác nhau.

### 7.4. Kiểm tra invariant

Invariant là điều kiện phải giữ sau thao tác hoặc trong toàn bộ vòng đời:

- Tổng debit không vượt hạn mức.
- Quantity không âm.
- Một operation ID chỉ tạo một đơn.
- Một user không đọc được dữ liệu tenant khác.
- Số chỗ xác nhận không vượt capacity.
- Version không quay lùi.
- Không có hai owner hợp lệ cùng giữ một lease.

Invariant thường có giá trị hơn việc assert một trường đơn lẻ vì nó bảo vệ quy tắc ở cấp hệ thống.

## 8. Ví dụ: test tạo đơn có assertion nông và sâu

Giả sử yêu cầu:

> Khi khách hàng tạo đơn hợp lệ, hệ thống tạo một đơn PENDING, giữ đúng số lượng tồn kho, tính đúng tổng tiền và ghi một event OrderCreated. Retry cùng operation ID không tạo thêm đơn hoặc reservation.

### 8.1. Test nông

~~~javascript
const response = await createOrder(payload);
expect(response.status).toBe(201);
~~~

Test chứng minh endpoint trả 201. Nếu hệ thống tạo hai đơn hoặc trừ kho sai nhưng vẫn trả 201, test không phát hiện.

### 8.2. Test sâu theo mục tiêu

~~~javascript
const response = await createOrder(payload);

expect(response.status).toBe(201);
expect(response.body.status).toBe("PENDING");
expect(response.body.totalAmount).toBe(375000);

const orders = await orderRepository.findByOperationId(operationId);
expect(orders).toHaveLength(1);
expect(orders[0].items).toHaveLength(2);

const reserved = await inventoryLedger.totalReserved("SKU-01");
expect(reserved).toBe(2);

const events = await outbox.findByOperationId(operationId);
expect(events.filter(event => event.type === "OrderCreated")).toHaveLength(1);
~~~

Các assertion ở đây kiểm tra response, dữ liệu, reservation và event. Cần điều chỉnh theo transaction và consistency contract thực tế.

### 8.3. Test retry

~~~javascript
const first = await createOrder(payload, { idempotencyKey });
const retry = await createOrder(payload, { idempotencyKey });

expect(retry.status).toBe(first.status);
expect(retry.body.orderId).toBe(first.body.orderId);
expect(await orderRepository.countByOperationId(operationId)).toBe(1);
expect(await inventoryLedger.countByOperationId(operationId)).toBe(1);
expect(await outbox.countByOperationId(operationId)).toBe(1);
~~~

Test này kiểm tra retry theo cùng logical operation. Nếu contract trả response khác nhau cho lần đầu và lần retry, assertion cần theo contract; điều quan trọng là không tạo hiệu ứng nghiệp vụ lần hai.

## 9. Coverage matrix và assertion matrix

Coverage matrix giúp nhìn độ rộng. Assertion matrix giúp nhìn độ sâu. Có thể dùng hai ma trận cùng nhau.

### 9.1. Coverage matrix theo scenario

| Scenario | Happy path | Validation | Permission | Retry | Concurrency | Recovery |
|---|---:|---:|---:|---:|---:|---:|
| Tạo đơn | Có | Có | Có | Có | Có | Có |
| Hủy đơn | Có | Có | Có | Có | Có | Có |
| Thanh toán | Có | Có | Có | Có | Có | Có |

Ô “Có” chỉ có nghĩa phạm vi đó có test liên kết. Cần đọc assertion matrix để biết test đã kiểm tra sâu đến đâu.

### 9.2. Assertion matrix cho một scenario

| Oracle | Tạo đơn thành công | Hết tồn kho | Retry cùng key |
|---|---|---|---|
| Response contract | 201, PENDING | Error insufficient stock | Response theo idempotency contract |
| Order record | Đúng một record | Không có order xác nhận | Vẫn một record |
| Inventory | Reserve đúng quantity | Không reserve vượt tồn | Không reserve lần hai |
| Payment | Chưa capture nếu chưa thanh toán | Không capture | Không capture lặp |
| Event | Một OrderCreated | Không có OrderConfirmed | Không phát trùng |
| Audit | Actor và operation đúng | Ghi từ chối nếu yêu cầu | Có thể ghi retry theo policy |
| Invariant | Quantity và tổng tiền đúng | Không âm, không oversell | Operation duy nhất |

Ma trận này giúp review xem test có chạm các oracle cần thiết hay chỉ dừng ở response.

## 10. Độ sâu assertion theo risk

Không phải mọi rủi ro cần cùng một mức assertion. Có thể phân loại theo hậu quả và khả năng xảy ra.

| Mức rủi ro | Ví dụ | Depth thường cần |
|---|---|---|
| Rất cao | Thanh toán, phân quyền, mất dữ liệu | Response, persisted state, side effect, negative guarantee và invariant |
| Cao | Đặt chỗ, tồn kho, workflow cốt lõi | State, ledger, concurrency và side effect liên quan |
| Trung bình | Tìm kiếm, lọc, cấu hình | Contract, giá trị trả về, pagination và trạng thái cần thiết |
| Thấp | Nội dung ít tác động | Kiểm tra phần thay đổi và tiêu chí liên quan |

Đây là hướng dẫn ưu tiên. Một test rủi ro thấp vẫn có thể cần assertion sâu nếu hành vi có nhiều side effect hoặc test đang bảo vệ một contract quan trọng.

### 10.1. Risk-based assertion selection

Với mỗi risk, ghi:

- Failure mode.
- Tác động.
- Điều kiện kích hoạt.
- Hành vi cần bảo vệ.
- Oracle cần quan sát.
- Side effect liên quan.
- Điều không được xảy ra.

Ví dụ risk “người dùng tenant A xem được hóa đơn tenant B”:

- Failure mode: API bỏ qua tenant scope.
- Tác động: rò rỉ dữ liệu.
- Điều kiện: token tenant A gọi invoice ID thuộc tenant B.
- Expected: 403 hoặc 404 theo contract.
- Negative assertion: body không chứa invoice data; không có audit success; không có side effect.
- Oracle: response, database read audit hoặc access log theo policy.

## 11. Assertion cho negative path và rollback

Negative path thường cần assertion sâu vì việc trả lỗi không chứng minh trạng thái đã được giữ nguyên.

Ví dụ transaction tạo đơn:

1. Tạo order header.
2. Ghi order items.
3. Reserve inventory.
4. Một bước validation cuối phát sinh lỗi.

Nếu transaction không atomic, API có thể trả lỗi nhưng order header hoặc reservation vẫn tồn tại.

Test cần kiểm tra:

- Response error đúng.
- Không có order ở trạng thái xác nhận.
- Không có reservation còn hiệu lực.
- Không có payment capture.
- Event success không được phát.
- Audit hoặc failure event chỉ xuất hiện theo contract.

### 11.1. So sánh trạng thái trước và sau

Có thể snapshot các giá trị có ý nghĩa:

~~~text
Before:
  order_count(operation_id) = 0
  reserved_quantity(SKU-01) = 5
  payment_capture_count(operation_id) = 0

Action:
  Create order, fail during final validation

After:
  order_count(operation_id) = 0
  reserved_quantity(SKU-01) = 5
  payment_capture_count(operation_id) = 0
~~~

Không cần so sánh toàn bộ database snapshot. Chỉ cần các trạng thái liên quan tới invariant và risk.

## 12. Assertion cho quyền truy cập và bảo mật

Một test authorization không nên chỉ kiểm tra status. Cần kiểm tra không có dữ liệu hoặc side effect trái phép.

Các trường hợp:

- User có quyền đọc.
- User không có quyền đọc.
- User có quyền trong tenant của mình.
- User cố truy cập tenant khác.
- Role thay đổi trong lúc session còn hiệu lực.
- Token hết hạn hoặc bị thu hồi.
- Quyền chỉ áp dụng cho một resource cụ thể.

### 12.1. Test case mẫu

| Trường | Nội dung |
|---|---|
| Test ID | TC-AUTH-DEPTH-001 |
| Requirement | REQ-TENANT-ISOLATION-01 |
| Tiền điều kiện | User A thuộc tenant A; invoice I-02 thuộc tenant B |
| Đầu vào | Token hợp lệ của user A, request đọc invoice I-02 |
| Expected response | 403 hoặc 404 theo contract |
| Negative assertion | Không trả invoice number, amount hoặc customer data |
| State assertion | Không có dữ liệu bị sửa; không có access success record |
| Oracle | Response, audit/security event và dữ liệu kiểm tra |

Không nên kiểm tra nội dung nhạy cảm bằng cách in toàn bộ response vào log test. Bằng chứng cần tuân thủ chính sách bảo vệ dữ liệu.

## 13. Assertion cho state transition

Với state machine, coverage có thể gồm trạng thái và transition. Assertion depth cần kiểm tra trạng thái mới, event và transition bị cấm.

Ví dụ đơn hàng:

~~~text
PENDING -> CONFIRMED -> SHIPPED -> DELIVERED
    |
    +----> CANCELLED
~~~

Test cần kiểm tra:

- Transition hợp lệ chuyển đến trạng thái đúng.
- Transition không hợp lệ bị từ chối.
- Trạng thái cũ được giữ khi transition thất bại.
- Event phát ra đúng một lần.
- Audit thể hiện actor và trạng thái trước/sau.
- Các side effect theo trạng thái được thực hiện đúng.

### 13.1. Test transition hợp lệ

| Trường | Nội dung |
|---|---|
| Test ID | TC-STATE-DEPTH-002 |
| Initial state | CONFIRMED |
| Action | Mark as SHIPPED |
| Expected state | SHIPPED |
| Response | Thành công theo contract |
| Event | Một OrderShipped |
| Audit | Trạng thái trước/sau và actor đúng |

### 13.2. Test transition không hợp lệ

| Trường | Nội dung |
|---|---|
| Test ID | TC-STATE-DEPTH-003 |
| Initial state | DELIVERED |
| Action | Mark as PENDING |
| Expected | Conflict hoặc validation error theo contract |
| Negative assertion | Trạng thái vẫn DELIVERED; không phát OrderPending |
| Oracle | Response, order state và event log |

## 14. Assertion cho concurrency

Concurrency test cần kiểm tra kết quả của từng thao tác và trạng thái cuối của tài nguyên chung.

Ví dụ tồn kho có 10 sản phẩm, hai request đồng thời đặt 6 và 5:

- Không được xác nhận tổng reservation vượt 10.
- Một request có thể thành công và request còn lại conflict hoặc hết hàng.
- Nếu cả hai được chấp nhận theo chính sách khác, ledger phải phản ánh đúng.
- Không có side effect trùng.
- Retry không làm thay đổi tổng reservation lần thứ hai.

Một assertion chỉ kiểm tra response 200 của cả hai request có thể bỏ sót oversell hoặc lost update.

### 14.1. Oracle theo invariant

~~~text
available >= 0
reserved <= on_hand
sum(accepted_order_quantity) == sum(committed_reservations)
one active reservation per operation item
~~~

Các biểu thức phải được điều chỉnh theo mô hình tồn kho thực tế, bao gồm backorder, reservation expiry và cancellation.

## 15. Đánh giá assertion bằng mutation testing

Mutation testing thay đổi nhỏ logic chương trình để xem test có phát hiện sai khác không. Một mutant có thể đổi toán tử, bỏ điều kiện, đổi ngưỡng hoặc loại bỏ một side effect.

Ví dụ logic giảm giá:

~~~python
def final_price(price, discount_percent):
    return price - price * discount_percent / 100
~~~

Các mutant có thể là:

- Dùng dấu cộng thay vì dấu trừ.
- Bỏ phép chia cho 100.
- Dùng discount_percent + 1.
- Trả về giá gốc.

Nếu test vẫn pass với mutant, assertion có thể chưa đủ nhạy với lỗi đó.

### 15.1. Mutation score

Một cách tính phổ biến:

\[
\text{Mutation score} =
\frac{\text{Số mutant bị kill}}
{\text{Tổng mutant có thể đánh giá}}
\times 100\%
\]

Mutant bị kill khi test phát hiện kết quả khác và fail. Mutant sống có thể chỉ ra assertion yếu, nhưng cũng có thể tương đương về hành vi hoặc không được kích hoạt bởi input.

### 15.2. Phân loại mutant sống

- **Unreached:** test không đi qua đoạn code bị thay đổi.
- **Reached but not infected:** đoạn code chạy nhưng trạng thái không khác.
- **Infected but not propagated:** trạng thái khác nhưng không ảnh hưởng output được quan sát.
- **Propagated but not detected:** kết quả khác nhưng assertion không phát hiện.
- **Equivalent mutant:** thay đổi code nhưng hành vi quan sát được không đổi trong miền liên quan.

Phân loại giúp quyết định cần mở rộng coverage hay tăng depth assertion.

### 15.3. Mutation testing không phải mục tiêu duy nhất

Mutation score cao không chứng minh requirement coverage đầy đủ. Mutant chỉ phản ánh tập thay đổi được tạo ra và có thể bỏ qua lỗi thiết kế, lỗi tích hợp hoặc requirement chưa được mô hình hóa.

Hãy dùng mutation testing như một cách kiểm tra độ nhạy của assertion, kết hợp với review requirement, scenario, risk và dữ liệu.

## 16. Phân biệt assertion mạnh và assertion mong manh

Assertion mạnh kiểm tra hành vi quan trọng và có khả năng phát hiện lỗi thực. Assertion mong manh có thể fail do thay đổi hợp lệ hoặc chi tiết không thuộc contract.

| Assertion | Đánh giá |
|---|---|
| HTTP status đúng theo API contract | Thường có giá trị |
| Tổng tiền bằng expected độc lập | Có giá trị cao |
| Private method được gọi đúng 3 lần | Chỉ hữu ích nếu số lần gọi là contract |
| Log message khớp từng ký tự | Dễ mong manh nếu message không phải contract |
| Không có payment capture khi validation fail | Bảo vệ invariant quan trọng |
| Screenshot pixel phải giống tuyệt đối | Có thể mong manh với font, thời gian và layout động |
| Version tăng đúng theo quy tắc | Có giá trị nếu version thuộc contract |
| SQL query phải có đúng chuỗi cụ thể | Thường phụ thuộc triển khai |

### 16.1. Assertion quá rộng

Ví dụ kiểm tra response body chứa một chuỗi chung như “success” có thể pass dù nhiều trường khác sai. Nên kiểm tra các field quan trọng và kiểu dữ liệu theo contract.

### 16.2. Assertion quá chặt

Ví dụ so sánh toàn bộ JSON khi thứ tự field không có ý nghĩa có thể tạo false failure. Nên so sánh cấu trúc và giá trị có ý nghĩa, bỏ qua metadata biến động nếu contract cho phép.

### 16.3. Assertion phụ thuộc thời gian

Không so sánh timestamp chính xác đến millisecond nếu contract chỉ yêu cầu trong một khoảng. Dùng clock giả hoặc assertion theo khoảng thời gian để kiểm tra đúng semantics.

## 17. Assertion theo tầng test

Độ sâu phù hợp còn phụ thuộc tầng kiểm thử.

### 17.1. Unit test

Tập trung:

- Output và exception.
- Boundary và equivalence class.
- State change trong đối tượng.
- Invariant của hàm hoặc domain model.

Không cần truy vấn database thật nếu mục tiêu là quy tắc thuần.

### 17.2. API test

Tập trung:

- Status và schema.
- Authorization.
- Validation.
- Error contract.
- Response semantics.
- Một số persisted state hoặc event nếu API contract yêu cầu.

### 17.3. Integration test

Tập trung:

- Transaction và constraint.
- Tương tác database, queue, cache.
- Retry và idempotency.
- Side effect.
- Consistency giữa thành phần.

### 17.4. End-to-end test

Tập trung:

- Mục tiêu người dùng.
- Kết quả workflow.
- Trạng thái cuối quan trọng.
- Side effect cốt lõi.
- Một số negative guarantee.

Không nên đưa mọi assertion nội bộ vào E2E. Nếu test fail, cần đủ evidence để định vị nhưng không gắn quá chặt với implementation.

## 18. Đo lường coverage và assertion quality

Một dashboard hữu ích nên tách các chỉ số thay vì tạo một tỷ lệ tổng hợp không giải thích được.

| Chỉ số | Câu hỏi được trả lời |
|---|---|
| Requirement coverage | Bao nhiêu requirement có test liên kết? |
| Risk coverage | Bao nhiêu risk quan trọng có test và bằng chứng? |
| Scenario coverage | Bao nhiêu scenario được thực thi? |
| Branch/condition coverage | Code path nào đã được chạy? |
| Assertion review coverage | Bao nhiêu test đã được review oracle và assertion? |
| Mutation score | Test có phát hiện các thay đổi logic nhỏ không? |
| Flaky rate | Kết quả có ổn định không? |
| Defect detection | Test có phát hiện lỗi thực không? |
| Escaped defects | Lỗi nào đã lọt qua các lớp test? |

### 18.1. Đánh giá depth theo checklist

Có thể review mỗi test bằng các câu hỏi:

1. Assertion có kiểm tra expected result theo requirement không?
2. Oracle có độc lập và đáng tin cậy không?
3. Có kiểm tra trạng thái cuối cần thiết không?
4. Có kiểm tra side effect liên quan không?
5. Có kiểm tra điều không được xảy ra không?
6. Có xác minh invariant không?
7. Assertion có mong manh hoặc gắn vào implementation không?
8. Khi fail có đủ bằng chứng để điều tra không?

Có thể phân loại:

- Depth đủ: assertion chứng minh mục tiêu và risk chính.
- Depth một phần: còn thiếu oracle hoặc invariant quan trọng.
- Depth nông: chỉ kiểm tra tín hiệu bề mặt.
- Không phù hợp: assertion sai contract hoặc tạo false confidence.

Không nên chỉ cộng số assertion. Một assertion tổng hợp có thể kiểm tra nhiều invariant; mười assertion trùng lặp vẫn có thể không phát hiện lỗi.

## 19. Traceability giữa requirement, test và assertion

Traceability giúp biết mỗi assertion tồn tại để bảo vệ quy tắc nào và test nào cung cấp bằng chứng.

Mô hình liên kết:

~~~text
Requirement
   |
   v
Risk / Failure mode
   |
   v
Scenario / Test case
   |
   v
Assertion / Oracle
   |
   v
Execution evidence
   |
   v
Result / Finding
~~~

### 19.1. Một requirement có thể cần nhiều test

Requirement “không tạo giao dịch trùng khi retry” có thể cần:

- Retry tuần tự với cùng key.
- Retry đồng thời.
- Retry sau timeout khi kết quả đầu tiên chưa rõ.
- Cùng key nhưng payload khác.
- Key hết hạn theo retention policy.
- Retry sau khi worker crash.

Mỗi test bao phủ một failure mode khác nhau. Assertion có thể kiểm tra order count, payment count, ledger, response và event theo từng tình huống.

### 19.2. Một test có thể hỗ trợ nhiều requirement

Một test end-to-end có thể kiểm tra tạo đơn, tính tiền và phân quyền. Tuy nhiên traceability cần ghi rõ assertion nào liên quan requirement nào. Nếu chỉ liên kết toàn bộ test với nhiều requirement mà không chỉ ra bằng chứng, việc phân tích coverage sẽ khó chính xác.

### 19.3. Traceability đến assertion

Ví dụ:

| Requirement | Risk | Test ID | Assertion ID | Bằng chứng |
|---|---|---|---|---|
| REQ-ORDER-01 | Tạo đơn thiếu dữ liệu | TC-ORDER-001 | AS-01 | Order state |
| REQ-PRICE-02 | Tính sai tổng tiền | TC-ORDER-001 | AS-02 | Expected total |
| REQ-STOCK-03 | Reserve vượt tồn | TC-ORDER-001 | AS-03 | Inventory ledger |
| REQ-EVENT-04 | Event bị phát trùng | TC-ORDER-001 | AS-04 | Outbox count |

Nếu một assertion bị bỏ hoặc thay đổi, có thể xác định requirement và risk bị ảnh hưởng.

## 20. Ưu tiên tăng breadth hay depth?

Khi phát hiện thiếu sót, nhóm cần quyết định nên thêm scenario hay tăng assertion cho test hiện có.

| Dấu hiệu | Hướng cải thiện |
|---|---|
| Requirement quan trọng chưa có test | Tăng breadth |
| Có happy path nhưng thiếu negative path | Tăng breadth |
| Nhiều test chỉ kiểm tra status | Tăng depth |
| Test pass dù dữ liệu lưu sai | Tăng depth và cải thiện oracle |
| Code branch chưa được thực thi | Tăng breadth ở branch/data path |
| Mutant sống vì không có input kích hoạt | Tăng breadth hoặc data coverage |
| Mutant sống vì output sai không được assert | Tăng depth |
| Có nhiều assertion nhưng không trace về requirement | Cải thiện traceability và loại bỏ assertion không có mục tiêu |
| E2E fail khó chẩn đoán | Tách tầng, tăng evidence và giảm assertion phụ thuộc implementation |

### 20.1. Quy trình quyết định

1. Xác định failure mode hoặc requirement chưa được bảo vệ.
2. Kiểm tra test hiện tại có thực sự đi qua điều kiện đó không.
3. Nếu chưa đi qua, thêm scenario hoặc dữ liệu.
4. Nếu đã đi qua nhưng không phát hiện sai lệch, cải thiện oracle/assertion.
5. Nếu assertion kiểm tra sai contract, sửa expected result.
6. Chạy lại test và review traceability.

Không nên thêm test chỉ để tăng coverage percentage nếu chưa biết khoảng trống nào đang được lấp.

## 21. Ví dụ đánh giá breadth và depth cho thanh toán

Yêu cầu:

> Khi thanh toán thành công, hệ thống ghi nhận đúng một payment cho order, cập nhật trạng thái đơn và ghi ledger. Nếu provider timeout với kết quả chưa rõ, retry không được tạo charge thứ hai.

### 21.1. Breadth cần có

- Thanh toán thành công.
- Provider từ chối.
- Provider timeout trước khi xử lý.
- Provider xử lý thành công nhưng response bị mất.
- Retry cùng idempotency key.
- Retry đồng thời.
- Callback đến trễ hoặc lặp.
- Order bị hủy trong khi payment đang xử lý.

### 21.2. Depth cho scenario thành công

- Response báo trạng thái đúng.
- Payment record có provider reference.
- Order chuyển sang trạng thái đã thanh toán.
- Ledger ghi đúng debit/credit.
- Một event PaymentSucceeded được ghi nhận.
- Audit liên kết actor và operation ID.

### 21.3. Depth cho timeout không rõ kết quả

- Client nhận trạng thái pending hoặc kết quả chưa xác định theo contract.
- Không tạo charge thứ hai khi retry.
- Hệ thống tra cứu provider bằng operation reference.
- Payment state được đối soát.
- Ledger không ghi duplicate.
- Order không chuyển sai trạng thái.
- Event success chỉ được phát khi xác nhận thành công.

### 21.4. Ma trận tổng hợp

| Scenario | Response | Payment state | Ledger | Event | No duplicate |
|---|---|---|---|---|---|
| Success | Success | Captured | Một entry hợp lệ | Một event | Có |
| Declined | Declined | Failed | Không debit | Không success event | Có |
| Timeout unknown | Pending/unknown | Pending/reconcile | Chưa debit lần hai | Chưa success event | Có |
| Retry same key | Theo contract | Một payment | Một giao dịch | Không phát trùng | Có |
| Duplicate callback | ACK hoặc no-op | Không đổi sai | Không ghi lặp | Không phát lặp | Có |

## 22. Ví dụ đánh giá breadth và depth cho phân quyền

Yêu cầu:

> User chỉ được đọc tài nguyên thuộc tenant của mình và chỉ khi có quyền đọc tương ứng.

Breadth:

- Role có quyền và đúng tenant.
- Role không có quyền và đúng tenant.
- Role có quyền nhưng khác tenant.
- Role không có quyền và khác tenant.
- Resource không tồn tại.
- Token hết hạn.
- Permission bị thu hồi.

Depth cho trường hợp bị từ chối:

- Status đúng theo contract.
- Body không chứa dữ liệu tài nguyên.
- Không có dữ liệu nhạy cảm trong header hoặc metadata.
- Không có mutation hoặc side effect.
- Audit/security event phản ánh kết quả từ chối theo policy.
- Request không làm lộ sự tồn tại của resource nếu contract yêu cầu che giấu.

Nếu chỉ có một test 403, breadth và depth đều chưa đủ.

## 23. Những sai lầm thường gặp

- **Đồng nhất code coverage với behavioral coverage:** code chạy qua nhưng kết quả không được xác minh.
- **Đếm test thay cho đo phạm vi:** nhiều test có thể trùng cùng một scenario.
- **Chỉ kiểm tra HTTP status:** bỏ qua dữ liệu, side effect và invariant.
- **Chỉ assert response:** không phát hiện trạng thái lưu trữ sai khi requirement yêu cầu commit.
- **Assert mọi field:** tạo test mong manh và khó bảo trì.
- **Không có negative assertion:** bỏ sót side effect hoặc rò rỉ dữ liệu bị cấm.
- **Expected được tính bằng chính implementation:** cùng lỗi xuất hiện ở cả expected và actual.
- **Không phân biệt eventual consistency:** kiểm tra quá sớm tạo false failure.
- **Không kiểm tra rollback:** API báo lỗi nhưng dữ liệu dở dang còn tồn tại.
- **Không review mutation sống:** assertion có thể không nhạy với lỗi logic.
- **Chỉ chạy happy path:** thiếu nhánh lỗi, quyền, retry và trạng thái biên.
- **Không truy vết đến assertion:** khó biết requirement nào được chứng minh.
- **Tăng số assertion không mục tiêu:** số lượng tăng nhưng chất lượng không tăng.
- **Không xét risk:** dành effort ngang nhau cho rủi ro rất khác nhau.

## 24. Checklist review breadth và depth

| Nhóm | Câu hỏi |
|---|---|
| Requirement | Requirement trong phạm vi đã có test liên kết chưa? |
| Risk | Failure mode quan trọng có scenario riêng không? |
| Scenario | Có happy path, negative path, retry và recovery cần thiết không? |
| Data | Có equivalence class, boundary và tổ hợp quan trọng không? |
| State | Có trạng thái và transition hợp lệ/không hợp lệ không? |
| Code coverage | Branch quan trọng đã được thực thi chưa? |
| Oracle | Expected result có độc lập và đáng tin cậy không? |
| Response | Contract, schema và error semantics có được kiểm tra không? |
| Persisted state | Dữ liệu sau thao tác có đúng không? |
| Side effect | Event, ledger, notification và provider call có đúng không? |
| Negative guarantee | Điều không được xảy ra đã được assert chưa? |
| Invariant | Quy tắc cấp hệ thống có được kiểm tra không? |
| Mutation | Mutant sống có chỉ ra lỗ hổng breadth hoặc depth không? |
| Stability | Assertion có phụ thuộc chi tiết triển khai không cần thiết không? |
| Traceability | Requirement, risk, test và assertion có liên kết không? |
| Evidence | Khi fail có đủ thông tin để điều tra không? |

## 25. Quy trình thực hành

Khi đánh giá độ sâu assertion bên cạnh độ rộng coverage:

1. Liệt kê requirement và risk trong phạm vi.
2. Phân rã từng requirement thành scenario, state, data class và failure mode.
3. Xác định breadth cần có theo risk thay vì chỉ đếm test.
4. Viết expected result và oracle độc lập cho từng scenario.
5. Chọn các lớp assertion cần thiết: response, state, side effect, invariant và negative guarantee.
6. Kiểm tra assertion có bám contract hay phụ thuộc implementation.
7. Liên kết assertion với requirement và risk cụ thể.
8. Review test có thực sự đi qua điều kiện cần kiểm tra không.
9. Dùng mutation hoặc fault injection phù hợp để đánh giá độ nhạy assertion.
10. Phân loại khoảng trống: thiếu scenario, thiếu dữ liệu, thiếu oracle hay assertion nông.
11. Ưu tiên cải thiện theo hậu quả và khả năng xảy ra của lỗi.
12. Chạy lại test, đọc evidence và cập nhật traceability.
13. Theo dõi riêng requirement coverage, risk coverage, code coverage, mutation score và flaky rate.

Độ rộng coverage cho biết bộ test đã chạm tới những vùng hành vi nào; độ sâu assertion cho biết bằng chứng trong từng vùng có đủ mạnh để phát hiện sai lệch hay không. Một bộ test đáng tin cậy cần cả hai: chọn đúng scenario theo requirement và risk, rồi kiểm tra đúng contract, trạng thái, side effect, invariant và điều không được xảy ra. Khi traceability đi đến từng assertion quan trọng, nhóm có thể giải thích chính xác test nào bảo vệ quy tắc nào, khoảng trống nằm ở breadth hay depth và cần cải thiện ở đâu.

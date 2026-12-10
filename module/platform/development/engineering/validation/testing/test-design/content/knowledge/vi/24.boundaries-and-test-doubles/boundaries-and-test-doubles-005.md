# Tránh mô phỏng quá nhiều khiến test không kiểm tra hành vi thực

Trong **VALIDATION_TESTING_TEST_DESIGN**, test double giúp cô lập một thành phần khỏi dependency bên ngoài hoặc khó kiểm soát. Tuy nhiên, nếu thay gần như mọi dependency bằng mock, test có thể chỉ xác minh rằng các mock được gọi theo đúng kịch bản mà người viết đã dựng. Test vẫn PASS dù tích hợp thật sai, cấu hình sai, dữ liệu không được lưu hoặc các thành phần không tương thích.

Mục tiêu của test là cung cấp bằng chứng về hành vi mà hệ thống cam kết. Vì vậy, cần chọn ranh giới mô phỏng có chủ đích: giữ lại đủ thành phần thật để kiểm tra logic và tích hợp quan trọng; thay thế những dependency cần kiểm soát, tốn kém, không ổn định hoặc nằm ngoài phạm vi của test. Bài học này giải thích các loại test double, cách chọn điểm thay thế, dấu hiệu over-mocking và cách kết hợp unit test, integration test cùng contract test.

## 1. Test double là gì?

Test double là một đối tượng hoặc thành phần thay thế được dùng trong test để đóng vai một dependency. Nó có thể cung cấp dữ liệu, ghi nhận lời gọi, mô phỏng phản hồi hoặc thực hiện một phần hành vi giống dependency thật.

Ví dụ, một OrderService cần gọi PaymentGateway. Khi kiểm tra quy tắc tính tổng và chuyển trạng thái đơn, test có thể thay PaymentGateway bằng một test double để không gửi giao dịch thật. Nhưng nếu thay cả OrderService, repository, mapper, validator và mọi collaborator bằng mock, test sẽ không còn chạy phần lớn hành vi mà nó định kiểm tra.

Test double thường được dùng để:
- Cô lập thành phần đang kiểm thử.
- Kiểm soát phản hồi thành công, lỗi và timeout.
- Tránh gọi dịch vụ ngoài hoặc thực hiện tác dụng phụ thật.
- Tạo dữ liệu đầu vào khó hoặc tốn kém để chuẩn bị.
- Kiểm tra tương tác có ý nghĩa tại ranh giới.
- Làm test nhanh và ổn định hơn.

Test double không phải mục tiêu của test. Nó là công cụ hỗ trợ để kiểm tra hành vi của thành phần thật trong phạm vi đã chọn.

## 2. Các loại test double phổ biến

Tên gọi có thể khác nhau giữa framework và tài liệu, nhưng các vai trò thường gặp gồm:

| Loại | Vai trò chính | Khi phù hợp |
|---|---|---|
| Dummy | Đối tượng được truyền vào nhưng test không dùng đến | Đáp ứng chữ ký hàm hoặc tham số không liên quan |
| Stub | Trả dữ liệu đã định trước | Kiểm soát phản hồi của dependency |
| Fake | Có triển khai đơn giản nhưng hoạt động thực tế ở mức giới hạn | Thay database hoặc dịch vụ bằng phiên bản nhẹ trong test |
| Spy | Ghi nhận lời gọi hoặc đối số để kiểm tra sau | Xác minh một tương tác quan trọng |
| Mock | Có kỳ vọng tương tác được khai báo trước và test thất bại nếu kỳ vọng không đúng | Kiểm tra giao tiếp có ý nghĩa tại ranh giới |

Một số thư viện gọi mọi đối tượng thay thế là mock, dù về vai trò nó chỉ là stub hoặc fake. Khi thiết kế test, hãy quan tâm đối tượng đang làm gì hơn là tên lớp mà framework đặt.

### Dummy

Dummy chỉ tồn tại để truyền vào hàm. Test không đọc kết quả hoặc xác minh tương tác của nó.

~~~ts
const unusedLogger = {} as Logger;
const result = calculateTax(invoice, unusedLogger);
~~~

Dummy phù hợp khi logger không liên quan đến hành vi đang kiểm tra. Nếu logger là một phần của yêu cầu kiểm toán, không thể dùng dummy rồi tuyên bố hành vi audit đã được xác minh.

### Stub

Stub trả phản hồi đã định trước:

~~~ts
const exchangeRateStub = {
  getRate: async () => 25000
};
~~~

Stub giúp test kiểm tra cách thành phần xử lý tỷ giá cụ thể. Nó không chứng minh client giao tiếp đúng với dịch vụ tỷ giá thật.

### Fake

Fake có hành vi đơn giản nhưng thực thi được. Ví dụ, InMemoryOrderRepository lưu đơn trong một map thay vì database thật. Fake có thể kiểm tra luồng tạo, đọc và cập nhật dữ liệu trong bộ nhớ, nhưng không chứng minh transaction, index, constraint hoặc câu truy vấn của database thật hoạt động đúng.

### Spy

Spy ghi nhận cách dependency được gọi:

~~~ts
const calls: string[] = [];
const notifierSpy = {
  send: async (message: string) => {
    calls.push(message);
  }
};
~~~

Spy hữu ích khi số lần gọi hoặc đối số là một phần của hành vi cần kiểm tra, chẳng hạn không gửi thông báo khi đơn bị từ chối. Không nên xác minh mọi lời gọi helper nội bộ nếu đó chỉ là chi tiết triển khai.

### Mock

Mock thường khai báo kỳ vọng tương tác trước khi chạy test:

~~~ts
paymentGatewayMock
  .expects("charge")
  .once()
  .withArgs(expectedPaymentRequest)
  .returns(approvedPayment);
~~~

Mock có thể kiểm tra hợp đồng giao tiếp tại ranh giới, nhưng kỳ vọng quá chi tiết khiến test gắn chặt vào thứ tự gọi hoặc cấu trúc nội bộ. Một thay đổi refactor không làm đổi hành vi có thể khiến nhiều test mock thất bại.

## 3. Ranh giới hệ thống là nơi cần cân nhắc mô phỏng

Ranh giới (boundary) là nơi thành phần đang kiểm thử giao tiếp với một thành phần khác hoặc với thế giới bên ngoài. Ví dụ:
- HTTP API hoặc dịch vụ của nhà cung cấp.
- Database, message broker và object storage.
- Hệ thống gửi email hoặc SMS.
- Đồng hồ hệ thống, timezone và nguồn random.
- File system hoặc thiết bị.
- Payment gateway, identity provider hoặc dịch vụ định danh.
- Một service khác có vòng đời triển khai độc lập.

Đây thường là nơi phù hợp để dùng test double vì test không nên gửi giao dịch thật, phụ thuộc mạng công cộng hoặc làm thay đổi dữ liệu bên ngoài.

Tuy vậy, không phải mọi collaborator đều cần mock. Một lớp tính toán thuần, value object hoặc validator đơn giản thường có thể chạy thật. Nếu mock tất cả, test chỉ xác minh cách các mock được ghép lại, không kiểm tra logic thật của thành phần.

### Sơ đồ ranh giới

~~~mermaid
flowchart LR
    A[Test] --> B[Real application service]
    B --> C[Real domain logic]
    B --> D[Test double at external boundary]
    D --> E[Simulated external provider]
    B --> F[Real local adapter or repository]
    F --> G[Test database or local infrastructure]
~~~

Sơ đồ minh họa một lựa chọn: giữ service và domain logic thật, thay provider bên ngoài, còn repository có thể dùng database kiểm thử hoặc fake tùy mục tiêu. Không có một cấu hình duy nhất phù hợp mọi test.

## 4. Xác định mục tiêu trước khi chọn mock

Trước khi thay một dependency, hãy trả lời:
1. Test này cần chứng minh hành vi nào?
2. Thành phần nào chịu trách nhiệm cho hành vi đó?
3. Dependency nào có thể làm test chậm, không ổn định, tốn kém hoặc gây tác dụng phụ?
4. Nếu thay dependency bằng mock, phần nào của hợp đồng sẽ không còn được kiểm tra?
5. Có fake hoặc môi trường test thật nào phù hợp hơn không?
6. Có cần một integration test riêng để xác minh ranh giới đã mô phỏng không?

Ví dụ, khi test OrderService, mục tiêu có thể là:
- Tính tổng đơn đúng.
- Không tạo đơn nếu tồn kho không đủ.
- Chỉ gửi yêu cầu thanh toán khi đơn hợp lệ.
- Ghi trạng thái đơn theo phản hồi thanh toán.
- Không gửi thanh toán hai lần khi request được retry.

PaymentGateway thường là ranh giới hợp lý để stub phản hồi hoặc mô phỏng lỗi. Domain calculation và quy tắc chuyển trạng thái nên chạy thật. Repository có thể là fake trong unit test, nhưng cần integration test với database thực để kiểm tra lưu trữ và transaction.

## 5. Dấu hiệu mô phỏng quá nhiều (over-mocking)

Một test có thể đang mô phỏng quá nhiều khi:
- Hầu hết dependency đều là mock, kể cả các lớp thuần hoặc đơn giản.
- Test xác minh hàng loạt lời gọi nội bộ thay vì kết quả nghiệp vụ.
- Mọi phương thức của collaborator đều được stub theo đúng luồng implementation hiện tại.
- Test phải thay đổi mỗi khi đổi tên hoặc tách một private helper.
- Không có test nào chạy qua adapter hoặc tích hợp thật.
- Mock trả kết quả hoàn hảo, không phản ánh schema, lỗi hoặc ngữ nghĩa thật.
- Test PASS nhưng ứng dụng vẫn lỗi khi kết nối database hoặc provider.
- Setup mock dài hơn phần hành động và assertion.
- Test kiểm tra một đối tượng mock đã gọi mock khác, thay vì kiểm tra hành vi người dùng nhận được.

Không phải số lượng mock lớn tự động là sai. Một test điều phối nhiều hệ thống bên ngoài có thể cần nhiều double. Vấn đề là liệu test có còn thực thi logic quan trọng và cung cấp bằng chứng đúng với mục tiêu hay không.

## 6. Rủi ro khi chỉ kiểm tra tương tác

Tương tác (interaction) là việc một thành phần gọi dependency với phương thức, đối số hoặc số lần nhất định. Đây là bằng chứng hữu ích khi tương tác có ý nghĩa nghiệp vụ, nhưng không thay thế assertion về kết quả.

Ví dụ:

~~~ts
expect(paymentGateway.charge).toHaveBeenCalledTimes(1);
~~~

Assertion này chỉ cho biết phương thức đã được gọi. Nó chưa chứng minh:
- Số tiền gửi đi chính xác.
- Đơn được chuyển sang trạng thái phù hợp.
- Giao dịch được liên kết đúng order ID.
- Kết quả từ provider được xử lý đúng.
- Request retry không tạo khoản charge thứ hai.

Một test mạnh hơn kết hợp các assertion cần thiết:

~~~text
- Charge được gọi đúng một lần với order ID và số tiền theo hợp đồng.
- Order được lưu ở trạng thái PENDING_PAYMENT hoặc PAID theo phản hồi.
- Payment reference được lưu và liên kết với đúng đơn.
- Không tạo giao dịch thứ hai khi xử lý cùng idempotency key.
~~~

Chỉ kiểm tra lời gọi khi chính lời gọi đó là điều cần bảo vệ, chẳng hạn không gửi email khi đơn chưa được xác nhận. Với phần còn lại, ưu tiên kiểm tra kết quả và trạng thái quan sát được.

## 7. Ví dụ over-mocking trong OrderService

Giả sử service có luồng:
1. Kiểm tra giỏ hàng.
2. Tính tổng.
3. Kiểm tra tồn kho.
4. Tạo đơn.
5. Gửi yêu cầu thanh toán.
6. Cập nhật trạng thái.

Một test over-mocked có thể thay tất cả thành phần bằng mock:
- CartService trả giỏ đã hợp lệ.
- PriceCalculator trả tổng cố định.
- InventoryService trả đủ hàng.
- OrderRepository giả vờ lưu thành công.
- PaymentGateway trả approved.
- OrderStateManager giả vờ trả PAID.

Test sau đó chỉ xác minh các mock được gọi theo một chuỗi. Nó không chạy phép tính, kiểm tra tồn kho, lưu đơn hoặc chuyển trạng thái thật. Nếu PriceCalculator có lỗi hoặc StateManager cho phép chuyển từ CANCELLED sang PAID, test vẫn có thể PASS.

### Cách chọn lại

| Thành phần | Lựa chọn trong unit test service | Lý do |
|---|---|---|
| OrderService | Real | Đối tượng đang kiểm thử |
| PriceCalculator | Real | Quy tắc tính giá cần được thực thi |
| OrderState logic | Real | Quy tắc chuyển trạng thái cần được kiểm tra |
| Inventory boundary | Stub/fake | Kiểm soát phản hồi tồn kho |
| PaymentGateway | Stub/mock | Tránh charge thật và mô phỏng kết quả |
| Repository | Fake hoặc test database | Tùy test cần kiểm tra logic hay persistence |

Với cấu hình này, test vẫn thực thi phần lớn logic nghiệp vụ. Một integration test riêng sẽ xác minh adapter, repository và hợp đồng provider.

## 8. Stub phản hồi, mock tương tác và fake trạng thái

Chọn loại double theo nhu cầu:
- Cần một giá trị trả về cố định để đi qua nhánh: dùng stub.
- Cần kiểm tra dependency không được gọi hoặc chỉ gọi đúng một lần: dùng spy/mock.
- Cần lưu và đọc dữ liệu qua nhiều thao tác: cân nhắc fake.
- Tham số không liên quan đến test: dummy.
- Cần xác minh tích hợp thực: dùng thành phần thật trong môi trường kiểm thử.

Ví dụ:
- Stub PaymentGateway trả approved, declined hoặc timeout.
- Spy NotificationSender xác minh không gửi thông báo khi đơn bị từ chối.
- Fake repository lưu đơn để kiểm tra luồng cập nhật.
- Test database kiểm tra unique constraint và transaction.
- Contract test kiểm tra request/response giữa adapter và provider theo hợp đồng.

Không chọn mock chỉ vì framework cung cấp API thuận tiện. Chọn dựa trên bằng chứng mà test cần tạo ra.

## 9. Khi nào nên dùng dependency thật?

Dùng dependency thật khi:
- Nó chạy cục bộ hoặc trong môi trường kiểm thử ổn định.
- Chi phí khởi tạo thấp.
- Không tạo tác dụng phụ ngoài ý muốn.
- Hành vi của nó là một phần quan trọng của mục tiêu test.
- Có thể reset trạng thái sau mỗi test.
- Test cần phát hiện lỗi cấu hình, mapping, query hoặc transaction.

Ví dụ, khi kiểm tra repository, database trong container kiểm thử có thể cung cấp bằng chứng tốt hơn một mock trả object đã định sẵn. Nó có thể phát hiện:
- Sai câu query hoặc mapping.
- Thiếu migration.
- Constraint không được khai báo.
- Transaction rollback không hoạt động.
- Kiểu dữ liệu hoặc precision bị mất.

Không nhất thiết dùng production database. Một database test cùng engine hoặc phiên bản tương thích thường phù hợp hơn fake nếu mục tiêu là xác minh hành vi persistence thật.

## 10. Khi nào nên dùng fake?

Fake hữu ích khi cần một dependency có trạng thái nhưng muốn tránh hạ tầng nặng. Ví dụ InMemoryRepository có thể:
- Lưu object theo ID.
- Tìm object.
- Cập nhật trạng thái.
- Trả về bản sao để tránh chia sẻ mutable state.
- Hỗ trợ reset giữa các test.

Fake nên mô phỏng đúng phần hợp đồng mà test sử dụng. Nếu fake không thực hiện transaction, concurrency hoặc constraint như database, hãy ghi rõ giới hạn và có integration test tương ứng.

Tránh tạo fake quá phức tạp đến mức trở thành một bản sao database hoặc provider. Khi fake phải tái hiện nhiều chi tiết triển khai, chi phí bảo trì có thể cao hơn việc dùng hạ tầng test thật.

## 11. Mock không nên tái tạo toàn bộ implementation

Một lỗi phổ biến là mock từng phương thức nội bộ của đối tượng đang kiểm thử. Ví dụ, test mock từng hàm validateCart, calculateTotal, reserveStock và persistOrder, sau đó gọi một hàm điều phối. Khi tất cả hành vi quan trọng đã bị thay, test không còn kiểm tra service.

Nên mock dependency ở ranh giới mà service cần giao tiếp, còn để các phương thức nội bộ và domain logic chạy thật.

Nếu một lớp quá khó test nếu không mock chính các phương thức nội bộ, đó có thể là dấu hiệu trách nhiệm bị gộp hoặc dependency chưa được tách rõ. Có thể cải thiện thiết kế bằng cách:
- Tách domain logic thuần thành component có thể gọi trực tiếp.
- Tiêm dependency qua constructor hoặc interface.
- Tạo adapter cho dịch vụ ngoài.
- Tách orchestration khỏi tính toán.
- Giảm trạng thái chia sẻ và tác dụng phụ ẩn.

Không cần refactor chỉ để làm mọi thứ mock được. Hãy ưu tiên thiết kế dễ kiểm tra hành vi thật.

## 12. Tránh kiểm tra thứ tự gọi không thuộc hợp đồng

Mock framework thường cho phép xác minh thứ tự gọi. Điều này cần thiết khi thứ tự có ý nghĩa, ví dụ phải xác thực quyền trước khi đọc dữ liệu nhạy cảm, hoặc phải giữ hàng trước khi xác nhận đơn theo hợp đồng.

Nhưng không nên assert thứ tự của các helper nội bộ nếu người dùng không quan sát được khác biệt và đặc tả không yêu cầu thứ tự đó.

Ví dụ:
- Có ý nghĩa: không gọi PaymentGateway khi validation thất bại.
- Có ý nghĩa: chỉ phát OrderConfirmed sau khi thanh toán được xác nhận.
- Thường không có ý nghĩa: helper formatAddress được gọi trước hay sau helper buildLabel, nếu kết quả không đổi.

Assertion về thứ tự không cần thiết làm test dễ vỡ khi refactor mà không tăng bằng chứng về hành vi.

## 13. Test double phải phản ánh hợp đồng thực

Stub hoặc fake có thể làm test quá dễ nếu chỉ mô phỏng đường thành công. Dependency thật có thể:
- Trả lỗi với schema khác.
- Timeout sau khi đã xử lý request.
- Trả dữ liệu thiếu hoặc trường mới.
- Từ chối do quyền hoặc hạn mức.
- Có độ trễ và xử lý bất đồng bộ.
- Áp dụng idempotency.
- Giới hạn số lần gọi.
- Thực hiện rollback hoặc trả trạng thái chưa xác định.

Test double nên mô phỏng các kết quả quan trọng theo hợp đồng, không chỉ các kết quả thuận tiện.

Ví dụ PaymentGateway cần có kịch bản:
- Approved.
- Declined.
- Timeout trước khi provider nhận request.
- Timeout sau khi provider có thể đã xử lý.
- Lỗi xác thực hoặc cấu hình.
- Phản hồi không hợp lệ nếu adapter phải xử lý trường hợp đó.

Không tự giả định mọi timeout có nghĩa giao dịch chưa được thực hiện. Hợp đồng tích hợp cần xác định cách truy vấn trạng thái hoặc đối soát trước khi retry.

## 14. Contract test giúp phát hiện test double bị lệch

Test double có thể khác dependency thật theo thời gian. API provider thay đổi field, quy tắc lỗi hoặc semantics nhưng stub/fake vẫn giữ hành vi cũ. Unit test tiếp tục PASS vì nó chỉ chạy với double.

Contract test kiểm tra hai phía có tuân theo một hợp đồng giao tiếp chung hay không:
- Request dùng đúng method, path, header và payload.
- Response có schema và kiểu dữ liệu mong đợi.
- Mã lỗi và cách phân loại lỗi đúng.
- Quy tắc idempotency, retry hoặc correlation được giữ.
- Provider và consumer tương thích với phiên bản hợp đồng.

Contract test có thể dùng provider sandbox, stub server được sinh từ hợp đồng hoặc kiểm tra provider thật trong môi trường test. Cách triển khai phụ thuộc kiến trúc. Điều quan trọng là hợp đồng không chỉ được giả định từ mock của consumer.

### Phân biệt các lớp bằng chứng

| Loại test | Thành phần chạy thật | Thành phần có thể thay thế |
|---|---|---|
| Unit test | Logic đang kiểm thử | Dependency ngoài |
| Integration test | Nhiều thành phần cùng tích hợp | Dịch vụ xa có thể được stub |
| Contract test | Consumer/provider hoặc adapter theo hợp đồng | Có thể dùng provider sandbox hoặc contract verifier |
| End-to-end test | Luồng người dùng và tích hợp chính | Chỉ thay những hệ thống ngoài không thuộc môi trường test |

Không một loại test nào thay thế hoàn toàn các loại còn lại.

## 15. Ví dụ: kiểm tra từ chối thanh toán mà không over-mock

Mục tiêu: khi provider từ chối thanh toán, đơn không được đánh dấu PAID và không phát sự kiện OrderPaid.

Setup:
- OrderService thật.
- Quy tắc trạng thái đơn thật.
- Repository fake hoặc test database.
- PaymentGateway stub trả kết quả declined.
- EventPublisher spy nếu việc phát event là tác dụng phụ cần xác minh.

Kịch bản:
1. Tạo đơn ở PENDING_PAYMENT.
2. Gọi thao tác xác nhận thanh toán.
3. Gateway trả declined.
4. Đọc lại đơn.
5. Xác minh trạng thái vẫn theo chính sách từ chối.
6. Xác minh không có OrderPaid event.
7. Xác minh không tạo payment record thành công.

Điểm quan trọng: test chạy logic chuyển trạng thái và lưu dữ liệu thật trong phạm vi đã chọn. Chỉ gateway được thay vì đó là ranh giới bên ngoài. Event spy kiểm tra một tương tác có ý nghĩa nghiệp vụ.

## 16. Ví dụ: kiểm tra repository bằng database thật trong test

Giả sử yêu cầu là mỗi đơn có một idempotency key duy nhất. Một mock repository có thể được cấu hình để trả lỗi duplicate, nhưng điều đó không chứng minh database thực sự có unique constraint.

Integration test nên:
1. Khởi tạo database kiểm thử với migration thật.
2. Ghi một đơn với key K.
3. Thử ghi một đơn khác với cùng key K.
4. Xác minh database từ chối theo hợp đồng.
5. Xác minh chỉ có một đơn hợp lệ.
6. Xác minh lỗi được adapter ánh xạ đúng.

Mock vẫn có thể được dùng trong unit test để kiểm tra service phản ứng với duplicate error. Nhưng database test mới xác minh constraint thực sự tồn tại.

## 17. Kiểm soát clock, random và môi trường mà không mock mọi thứ

Một số dependency khó kiểm soát nhưng có thể thay bằng abstraction nhỏ:
- Clock interface để cấp thời gian cố định.
- Random provider để cấp chuỗi giá trị xác định.
- File storage interface để dùng thư mục tạm.
- HTTP client interface để dùng test server.
- Message publisher interface để dùng broker kiểm thử hoặc recorder.

Không nên mock toàn bộ framework hoặc runtime. Chỉ tạo seam ở nơi hệ thống có nhu cầu kiểm soát thực sự.

Ví dụ, thay SystemClock.now() bằng Clock được tiêm vào service giúp test hạn thanh toán tại đúng biên thời gian mà không phải thay mọi lớp khác.

## 18. Chọn test double theo rủi ro và chi phí

Có thể đánh giá từng dependency theo các câu hỏi:
- Có gây tác dụng phụ thật không?
- Có phụ thuộc mạng hoặc dịch vụ ngoài không?
- Có chậm hoặc tốn kém không?
- Có thể reset trạng thái không?
- Hành vi của dependency có phải một phần của yêu cầu cần xác minh không?
- Nếu thay bằng double, rủi ro nào không còn được phát hiện?

Ma trận tham khảo:

| Dependency | Rủi ro khi dùng thật trong unit test | Rủi ro khi mock | Lựa chọn thường phù hợp |
|---|---|---|---|
| Pure calculator | Thấp | Che giấu lỗi logic | Dùng thật |
| Value object | Thấp | Test không còn kiểm tra quy tắc của object | Dùng thật |
| Payment provider | Charge thật, mạng và trạng thái ngoài | Mock có thể lệch hợp đồng | Stub ở unit; contract/sandbox test riêng |
| Database repository | Chậm và cần setup | Không phát hiện query/constraint/transaction | Fake cho unit; database test cho integration |
| Clock | Không xác định theo thời gian | Mock quá rộng gây phức tạp | Clock abstraction nhỏ |
| Message broker | Hạ tầng và async | Không phát hiện serialization/delivery | Fake hoặc stub cho unit; broker test cho integration |
| Logger | Thường ít rủi ro | Assertion log dễ gắn chặt implementation | Dummy nếu không thuộc mục tiêu; spy khi audit là yêu cầu |

Đây là hướng dẫn khởi đầu, không phải quy tắc tuyệt đối. Quyết định phụ thuộc vào mục tiêu của từng test.

## 19. Dấu hiệu test đang kiểm tra implementation thay vì behavior

Một test thường quá gắn với implementation khi:
- Đổi tên private method làm test thất bại.
- Tách một lớp nội bộ thành hai lớp làm phải sửa nhiều mock expectation.
- Test assert số lần gọi helper thuần dù số lần không thuộc hợp đồng.
- Test cần biết thứ tự gọi từng repository method để xác minh kết quả đơn giản.
- Refactor giữ nguyên output và side effect nhưng hàng loạt test fail.

Để cải thiện:
- Đặt assertion ở ranh giới quan sát được.
- Kiểm tra kết quả nghiệp vụ và trạng thái sau thao tác.
- Chỉ xác minh interaction khi nó có ý nghĩa.
- Giữ test nhỏ theo hành vi thay vì cấu trúc lớp.
- Tách test tích hợp để kiểm tra kết nối thật.
- Không expose private method chỉ để viết test.

## 20. Tách test theo câu hỏi cần trả lời

Một bộ test cân bằng có thể gồm:
- Unit test cho quy tắc nghiệp vụ và nhánh điều kiện.
- Service test dùng stub/fake cho các dependency ngoài.
- Repository integration test với database.
- Contract test cho giao tiếp giữa các service.
- End-to-end test cho hành trình người dùng quan trọng.

Ví dụ cho chức năng đặt hàng:

| Câu hỏi | Test phù hợp |
|---|---|
| Tính tổng và giảm giá đúng không? | Unit test dùng calculator thật |
| Không đủ tồn kho có từ chối không? | Service test với inventory stub |
| Đơn có được lưu và transaction rollback đúng không? | Repository integration test |
| Payment request/response có đúng hợp đồng không? | Contract test hoặc sandbox integration |
| Người dùng có thể đặt hàng xuyên suốt không? | End-to-end test |

Không cần biến mọi test thành end-to-end. Mục tiêu là đặt mỗi câu hỏi ở cấp test có thể cung cấp bằng chứng phù hợp với chi phí hợp lý.

## 21. Ví dụ so sánh: test quá mock và test giữ hành vi thật

### Cách dễ gây over-mocking

~~~ts
const calculator = mock<PriceCalculator>();
calculator.total.returns(210000);

const inventory = mock<InventoryService>();
inventory.reserve.resolves(true);

const repository = mock<OrderRepository>();
repository.save.resolves(order);

const gateway = mock<PaymentGateway>();
gateway.charge.resolves(approved);

const stateManager = mock<OrderStateManager>();
stateManager.markPaid.returns(paidOrder);

await service.placeOrder(command);

expect(calculator.total).toHaveBeenCalled();
expect(inventory.reserve).toHaveBeenCalled();
expect(repository.save).toHaveBeenCalled();
expect(gateway.charge).toHaveBeenCalled();
expect(stateManager.markPaid).toHaveBeenCalled();
~~~

Đoạn test này chủ yếu kiểm tra một chuỗi lời gọi. Nó không thực thi cách tính tổng, cách giữ hàng, cách lưu hoặc quy tắc chuyển trạng thái.

### Cách giữ logic cần kiểm tra

~~~ts
const repository = new InMemoryOrderRepository();
const inventory = new InventoryStub({ available: true });
const gateway = new PaymentGatewayStub({ result: approved });

const service = new OrderService(
  repository,
  new RealPriceCalculator(),
  inventory,
  gateway
);

const result = await service.placeOrder(command);

expect(result.status).toBe("PAID");
expect(result.total).toBe(expectedTotal);

const saved = await repository.findById(result.orderId);
expect(saved.status).toBe("PAID");
expect(saved.lines).toEqual(expectedLines);
expect(gateway.requests).toHaveLength(1);
~~~

Đây vẫn là ví dụ minh họa. Test thật cần khớp API của dự án và chọn fake/stub phù hợp. Nếu mục tiêu bao gồm database transaction, thay InMemoryRepository bằng database kiểm thử trong integration test.

## 22. Tránh fake không phản ánh semantics của dependency

Một fake có thể tạo cảm giác giống thật nhưng thiếu những quy tắc quan trọng:
- Database thật có isolation và transaction, fake không có.
- Broker thật có retry và redelivery, fake chỉ ghi vào list.
- Provider thật có idempotency, fake luôn trả approved.
- File system thật có permission và locking, fake chỉ lưu object trong memory.
- Clock thật có timezone và daylight saving, fake trả một timestamp đơn giản.

Hãy ghi rõ fake mô phỏng phần nào và không mô phỏng phần nào. Không dùng kết quả từ fake để kết luận về semantics mà fake không thực hiện.

Một cách kiểm soát là chạy cùng bộ contract test trên fake và adapter thật nếu thiết kế cho phép. Với repository, có thể định nghĩa test contract gồm save, find, update, uniqueness và transaction semantics. Fake nào không đáp ứng contract thì không phù hợp cho mục tiêu đó.

## 23. Quản lý test double để tránh lệch theo thời gian

Test double cần được bảo trì:
- Đặt tên thể hiện vai trò như PaymentGatewayStub hoặc InMemoryOrderRepository.
- Giữ interface nhỏ, chỉ chứa hành vi cần cho test.
- Không sao chép toàn bộ implementation của dependency thật.
- Có contract test cho fake quan trọng.
- Cập nhật khi hợp đồng giao tiếp thay đổi.
- Loại bỏ stub không còn được dùng.
- Tránh một mock dùng chung toàn cục với trạng thái rò giữa test.
- Reset spy/mock sau mỗi test.

Nếu nhiều test phải lặp lại cấu hình mock phức tạp, hãy xem xét một fixture builder hoặc fake có trạng thái đơn giản. Nhưng không tạo một abstraction chung quá lớn chỉ để giảm vài dòng setup.

## 24. Checklist chọn mô phỏng vừa đủ

- [ ] Mục tiêu test và hành vi cần chứng minh được viết rõ.
- [ ] Thành phần đang kiểm thử chạy thật.
- [ ] Domain logic, calculator và value object quan trọng không bị mock vô tình.
- [ ] Dependency ngoài hoặc không ổn định được thay ở ranh giới hợp lý.
- [ ] Mỗi test double có vai trò rõ: dummy, stub, fake, spy hoặc mock.
- [ ] Mock expectation chỉ kiểm tra tương tác có ý nghĩa.
- [ ] Assertion kiểm tra kết quả và trạng thái, không chỉ lời gọi.
- [ ] Fake không được dùng để kết luận về transaction hoặc semantics mà nó không mô phỏng.
- [ ] Có integration test cho database, broker hoặc adapter quan trọng.
- [ ] Có contract test khi consumer và provider phát triển độc lập.
- [ ] Các kịch bản lỗi, timeout, retry và idempotency quan trọng được kiểm tra.
- [ ] Test không phụ thuộc chi tiết private hoặc thứ tự helper nội bộ.
- [ ] Test double được reset và không chia sẻ mutable state ngoài ý muốn.
- [ ] Hạn chế và phạm vi mô phỏng được ghi rõ.

## 25. Bài tập áp dụng

Một chức năng hoàn tất đơn hàng phụ thuộc vào PriceCalculator, InventoryRepository, OrderRepository, PaymentGateway và NotificationSender.

Hãy thiết kế ba nhóm test:

1. Unit/service test kiểm tra tính tổng, từ chối khi tồn kho thiếu và xử lý payment declined.
2. Integration test kiểm tra repository với database, gồm lưu đơn, unique idempotency key và rollback.
3. Contract hoặc sandbox test kiểm tra request/response của PaymentGateway.

Với mỗi nhóm:
- Chỉ rõ thành phần nào chạy thật.
- Chọn dependency nào dùng stub, fake, spy hoặc mock.
- Viết ít nhất ba assertion về kết quả hoặc trạng thái.
- Chỉ ra một tương tác cần xác minh vì có ý nghĩa nghiệp vụ.
- Nêu một lỗi mà nhóm test đó có thể phát hiện và một lỗi nó không thể phát hiện.
- Giải thích test nào sẽ phát hiện fake hoặc mock bị lệch khỏi hợp đồng thật.

**Tiêu chí tự đánh giá:** Test thực thi logic thuộc phạm vi; chỉ mô phỏng dependency cần kiểm soát; assertion gắn với hành vi quan sát được; có lớp test bổ sung cho ranh giới tích hợp; refactor nội bộ không làm test thất bại nếu hành vi không đổi.

Tránh mô phỏng quá nhiều không có nghĩa là loại bỏ mock khỏi mọi test. Điều quan trọng là giữ lại hành vi thật cần kiểm tra và dùng test double đúng tại ranh giới. Khi unit test, integration test và contract test bổ sung cho nhau, nhóm có thể kiểm tra logic, trạng thái và giao tiếp thực tế mà vẫn kiểm soát được chi phí và tính ổn định của bộ test.


# Chọn điểm vào và điểm quan sát ổn định cho test

## Mục tiêu

Một test tự động cần có cách bắt đầu hành động và cách xác nhận kết quả. Nếu điểm vào thay đổi theo cấu trúc nội bộ, test dễ hỏng khi refactor. Nếu điểm quan sát chỉ phản ánh chi tiết triển khai, test có thể fail dù hành vi người dùng vẫn đúng hoặc pass dù kết quả nghiệp vụ sai.

Thiết kế test automation vì vậy cần chọn hai boundary có chủ đích:

- **Điểm vào (entry point):** nơi test đưa hành động hoặc dữ liệu vào hệ thống theo một contract đủ ổn định.
- **Điểm quan sát (observation point):** nơi test xác nhận kết quả có ý nghĩa theo contract, state hoặc hành vi được công bố.

Hai điểm này không nhất thiết nằm cùng một lớp. Test có thể gọi API công khai, theo dõi trạng thái qua API truy vấn, xác minh event đã phát hoặc quan sát giao diện người dùng. Điều quan trọng là lựa chọn phù hợp với mục tiêu test và mức độ tin cậy cần có.

Trong phạm vi VALIDATION_TESTING_TEST_DESIGN, bài học này hướng dẫn chọn entry point và observation point ổn định; phân biệt contract bên ngoài với chi tiết nội bộ; chọn boundary theo cấp độ unit, component, API, integration và UI; thiết kế fixture và test data; quan sát kết quả đồng bộ hoặc bất đồng bộ; dùng selector bền vững; và tránh các kỹ thuật làm test phụ thuộc vào thời gian, thứ tự hoặc cấu trúc triển khai. Mục tiêu là tạo test có thể đọc, tái lập, bảo trì và truy vết tới yêu cầu.

## 1. Entry point và observation point là gì?

Entry point là điểm mà test bắt đầu một hành động. Observation point là điểm mà test đọc bằng chứng để quyết định hành động có tạo ra kết quả mong đợi hay không.

Ví dụ với chức năng tạo đơn hàng:

1. Test gửi lệnh tạo đơn qua API.
2. Ứng dụng xác thực, tính giá và lưu đơn.
3. Hệ thống phát sự kiện OrderCreated.
4. Giao diện hiển thị đơn mới.
5. Test truy vấn API đọc đơn và xác nhận trạng thái.

Trong ví dụ này, API tạo đơn là entry point. API đọc đơn là observation point chính. Event và giao diện có thể là observation point bổ sung nếu requirement yêu cầu xác minh việc phát sự kiện hoặc hiển thị cho người dùng.

### 1.1. Một hành động có thể có nhiều điểm quan sát

Kết quả có thể được quan sát ở nhiều lớp:

- Response của API.
- State nghiệp vụ qua API truy vấn.
- Record hoặc transaction ở persistence boundary.
- Message/event được phát.
- Metric hoặc audit event.
- Nội dung hiển thị trên UI.

Không phải test nào cũng cần kiểm tra tất cả. Chọn điểm quan sát trực tiếp chứng minh requirement, sau đó bổ sung bằng chứng ở lớp thấp hơn khi cần chẩn đoán hoặc kiểm tra invariant.

### 1.2. Độ ổn định của boundary

Một boundary ổn định thường có:

- Contract được công bố và có chủ sở hữu.
- Input/output có ý nghĩa nghiệp vụ.
- Semantics rõ về lỗi, trạng thái và side effect.
- Khả năng gọi và quan sát không phụ thuộc cấu trúc private.
- Dữ liệu test có thể cô lập và tái lập.
- Thay đổi được quản lý qua versioning hoặc compatibility policy.

Một hàm private, CSS class tự sinh hoặc tên thread thường không phải boundary ổn định. Chúng có thể thay đổi khi triển khai được refactor mà không làm thay đổi hành vi sản phẩm.

## 2. Chọn boundary theo câu hỏi test

Không có một entry point tốt nhất cho mọi loại test. Hãy bắt đầu từ câu hỏi cần trả lời.

### 2.1. Test logic nghiệp vụ

Nếu câu hỏi là một quy tắc tính giá, phân quyền hoặc chuyển trạng thái có đúng không, entry point ở domain service hoặc public application interface có thể đủ. Observation point là kết quả nghiệp vụ và state được trả về.

Không cần mở browser hoặc khởi động toàn bộ hạ tầng nếu mục tiêu chỉ là một quy tắc thuần.

### 2.2. Test contract API

Nếu câu hỏi là API có nhận input, xác thực, trả status/body/header và tạo side effect theo contract không, entry point nên là HTTP endpoint hoặc client contract được công bố. Observation point là response và state/event mà contract yêu cầu.

### 2.3. Test tích hợp

Nếu câu hỏi là service phối hợp với database, queue hoặc provider ra sao, entry point nằm ở boundary tích hợp. Observation point cần xác nhận cả kết quả nghiệp vụ lẫn tương tác quan trọng ở boundary đó.

### 2.4. Test hành trình người dùng

Nếu câu hỏi là người dùng có hoàn thành được một hành trình quan trọng qua giao diện không, entry point là UI control mà người dùng thao tác. Observation point là nội dung hoặc trạng thái có thể nhìn thấy và hiểu được.

### 2.5. Test vận hành và khả năng quan sát

Nếu requirement nói về audit, metric, alert hoặc trace, observation point có thể là telemetry contract. Tuy nhiên, telemetry không nên thay thế assertion về kết quả nghiệp vụ nếu mục tiêu chính là hành vi người dùng.

### 2.6. Bảng chọn boundary

| Câu hỏi cần trả lời | Entry point phù hợp | Observation point chính |
|---|---|---|
| Công thức tính giá đúng không? | Domain/application interface | Giá và breakdown được trả về |
| API từ chối input không hợp lệ? | HTTP endpoint | Status, error code và state không đổi |
| Giao dịch được commit đúng một lần? | Command/API boundary | Transaction state và idempotency outcome |
| Event được phát sau khi đơn commit? | Application/service boundary | Event contract và trạng thái đơn |
| Người dùng nhìn thấy thông báo thành công? | UI control | Accessible role/name hoặc nội dung trạng thái |
| Worker hoàn tất job? | Queue/job submission boundary | Job status qua public query hoặc event |

## 3. Ưu tiên contract thay vì chi tiết triển khai

Test nên mô tả điều hệ thống cam kết. Nó không nên đóng đinh cách code hiện thực cam kết đó.

### 3.1. Contract có ý nghĩa

Contract có thể bao gồm:

- Input được chấp nhận hoặc từ chối.
- Output, status code và error code.
- State transition.
- Side effect có hiệu lực.
- Event hoặc message được công bố.
- Quyền truy cập.
- Thời hạn và điều kiện xử lý.
- Quy tắc idempotency.

### 3.2. Chi tiết triển khai dễ thay đổi

Ví dụ:

- Tên private method.
- Thứ tự gọi các helper nội bộ không có contract.
- CSS class do framework sinh.
- Số lần một hàm nội bộ được gọi khi không ảnh hưởng semantics.
- Thread name hoặc thứ tự scheduling không được bảo đảm.
- Cấu trúc bảng hoặc tên cột khi test không nhằm xác minh schema.

Nếu test assert những chi tiết này, refactor vô hại có thể làm test fail.

### 3.3. State verification và interaction verification

**State verification** kiểm tra trạng thái sau hành động, ví dụ đơn có trạng thái Confirmed.

**Interaction verification** kiểm tra một tương tác ở boundary, ví dụ payment gateway nhận đúng amount và idempotency key.

Chọn state verification khi kết quả nghiệp vụ là điều quan trọng. Dùng interaction verification khi lời gọi tới dependency chính là contract cần kiểm tra hoặc state cuối không đủ chứng minh hành vi.

Không assert mọi lời gọi nội bộ. Một test xác nhận đơn đã được tạo đúng và một test contract xác nhận adapter gửi đúng request thường bền hơn một test kiểm tra toàn bộ chuỗi helper.

### 3.4. Tránh overspecification

Test không nên yêu cầu:

- Một thứ tự gọi nội bộ không có cam kết.
- Một số lần gọi helper chỉ vì code hiện tại gọi như vậy.
- Một cấu trúc JSON nội bộ không phải response contract.
- Một selector dựa trên vị trí DOM nếu không có ý nghĩa với người dùng.

Giữ assertion tập trung vào outcome, invariant và boundary có ý nghĩa.

## 4. Chọn entry point cho từng cấp độ test

### 4.1. Unit test

Entry point thường là public method của đơn vị nhỏ hoặc interface domain. Dependency được thay bằng test double khi cần kiểm soát input và side effect.

Observation point là return value, exception, state của object hoặc lời gọi tới collaborator ở boundary.

Unit test nên nhanh, cô lập và có số lượng đủ để bao phủ nhiều nhánh quy tắc. Tránh dùng reflection hoặc gọi private method chỉ để test implementation.

### 4.2. Component test

Component test chạy một component tương đối đầy đủ với dependency được kiểm soát. Entry point là interface mà component cung cấp. Observation point là response, state hoặc message mà component chịu trách nhiệm.

Ví dụ, test service tạo đơn với database test instance và message broker giả lập. Nó kiểm tra transaction và event contract mà không cần toàn bộ UI.

### 4.3. API test

API test gọi endpoint qua HTTP hoặc transport contract. Nó kiểm tra routing, authentication, validation, serialization, response và side effect tích hợp.

Dùng API công khai để setup hoặc truy vấn dữ liệu nếu đó là contract ổn định. Tránh gọi trực tiếp database để kiểm tra mọi điều nếu mục tiêu là xác minh hành vi API; database access có thể bỏ qua logic hoặc che lỗi mapping.

### 4.4. Integration test

Integration test dùng dependency thật hoặc tương đương để kiểm tra boundary như database transaction, broker delivery, cache semantics và external adapter.

Entry point nên ở phía ứng dụng hoặc adapter được công bố. Observation point cần phản ánh semantics thật của dependency, ví dụ record đã commit, message đã được consume hoặc contract request/response.

### 4.5. End-to-end/UI test

UI test đi qua hành trình quan trọng của người dùng. Giữ số lượng hợp lý vì test này thường chậm và dễ chịu ảnh hưởng bởi môi trường.

Entry point là control có ý nghĩa với người dùng: button, link, textbox, menu item. Observation point là nội dung accessible, trạng thái trang hoặc dữ liệu được công bố trên giao diện.

### 4.6. Test pyramid và boundary

Một chiến lược thường dùng:

- Nhiều unit/domain test để kiểm tra quy tắc.
- Một lượng vừa component/API/integration test để kiểm tra contract và phối hợp.
- Ít UI/end-to-end test cho hành trình có giá trị cao.

Đây là hướng tổ chức, không phải tỷ lệ cứng. Số lượng phụ thuộc rủi ro, kiến trúc và khả năng kiểm thử của sản phẩm.

## 5. Chọn observation point chứng minh đúng kết quả

Observation point phải đủ gần với requirement để chứng minh điều cần biết.

### 5.1. Response không luôn chứng minh side effect

API trả 202 Accepted chỉ có thể xác nhận request được tiếp nhận. Nó không chứng minh job đã hoàn tất. Nếu requirement là job tạo báo cáo thành công, cần quan sát job status hoặc artifact sau xử lý.

Tương tự, response 200 OK không chứng minh payment đã capture nếu contract chỉ xác nhận request được ghi nhận.

### 5.2. State không luôn chứng minh event

Đơn có thể ở trạng thái Confirmed nhưng event OrderConfirmed chưa được phát. Nếu downstream phụ thuộc event, cần kiểm tra event contract riêng.

### 5.3. Event không luôn chứng minh trạng thái cuối

Một event có thể đã được publish trước khi consumer cập nhật read model. Nếu requirement là người dùng nhìn thấy trạng thái mới, cần quan sát read model hoặc UI sau khi consumer xử lý.

### 5.4. Telemetry là bằng chứng bổ trợ

Log, metric và trace giúp giải thích luồng xử lý. Chúng hữu ích để chẩn đoán, nhưng có thể đến trễ, sampling hoặc bị cấu hình sai. Không dùng một log message nội bộ làm assertion duy nhất cho hành vi nghiệp vụ nếu có contract state rõ hơn.

### 5.5. Chọn một primary assertion

Mỗi test nên có một kết quả chính thể hiện mục tiêu. Có thể thêm assertion phụ để bảo vệ side effect hoặc invariant. Nếu test có quá nhiều assertion không liên quan, khi fail sẽ khó biết requirement nào bị vi phạm.

## 6. Thiết kế test data và fixture ổn định

Một test đáng tin cần kiểm soát trạng thái ban đầu và dữ liệu nó tạo ra.

### 6.1. Arrange, Act, Assert

Tổ chức test thành ba phần:

1. **Arrange:** tạo fixture, cấu hình dependency và trạng thái ban đầu.
2. **Act:** gọi entry point một lần hoặc theo kịch bản đã định.
3. **Assert:** đọc observation point và kiểm tra expected result.

Ví dụ:

~~~text
test "customer can place an order":
    customer = fixture.customer(status = Active)
    product = fixture.product(stock = 3, price = 120)

    response = api.createOrder(customer, product, quantity = 2)

    assert response.status == 201
    order = api.getOrder(response.orderId)
    assert order.status == Confirmed
    assert order.total == 240
~~~

Fixture phải tạo trạng thái đủ cho scenario và không phụ thuộc dữ liệu tồn tại từ lần chạy trước.

### 6.2. Dùng dữ liệu có tên theo ý nghĩa

Ưu tiên activeCustomer, expiredSubscription hoặc productWithLimitedStock hơn những biến chung chung như data1 và recordA. Tên fixture giúp người đọc hiểu điều kiện nghiệp vụ ngay trong test.

### 6.3. Cô lập dữ liệu giữa test

Dùng ID riêng, tenant riêng, schema riêng hoặc namespace theo test run. Nếu test chạy song song, tránh dùng key cố định có thể bị test khác ghi đè hoặc xóa.

### 6.4. Setup qua API, factory hay database?

- Dùng factory/domain builder để tạo object cho unit test.
- Dùng API setup khi cần kiểm tra luồng tạo dữ liệu qua contract.
- Dùng database fixture hoặc migration seed khi test phụ thuộc schema/transaction.
- Dùng helper test được quản lý khi setup nhiều bước quá tốn kém, nhưng helper phải có contract rõ.

Không dùng một cách setup duy nhất cho mọi cấp độ test. Setup nên phù hợp với boundary đang được kiểm tra.

### 6.5. Teardown và dữ liệu còn sót

Cleanup phải xóa đúng dữ liệu của test hoặc dùng database/schema riêng có thể hủy sau run. Với công việc bất đồng bộ, chờ worker kết thúc trước khi dọn fixture để tránh task cũ ghi vào dữ liệu đã xóa.

## 7. Entry point ổn định cho API và service

### 7.1. API endpoint

Gọi API theo contract đã công bố:

~~~text
POST /orders
Authorization: test-user-token
Idempotency-Key: test-run-order-001

{
  "productId": "product-123",
  "quantity": 2
}
~~~

Test cần biết endpoint, authentication, schema và semantics của response. Không dựa vào route private chỉ tồn tại trong test environment nếu route đó không phải contract được hỗ trợ.

### 7.2. Domain/application interface

Với service nội bộ, cung cấp interface ổn định như placeOrder(command) hoặc calculateQuote(input). Interface này giúp test không cần gọi private method hay khởi động framework.

### 7.3. Dependency injection

Inject clock, repository, payment gateway hoặc message publisher qua interface để test điều khiển dependency. Seam này giúp tạo scenario lỗi và kiểm tra side effect ở boundary.

Không thêm hook vào production chỉ để test thay đổi state tùy ý nếu có thể dùng dependency injection hoặc fixture được quản lý.

### 7.4. Contract versioning

Nếu API thay đổi, dùng versioning hoặc compatibility rule. Test cần xác định đang kiểm tra contract version nào. Không dựa vào một field không được cam kết chỉ vì response hiện tại có field đó.

## 8. Entry point ổn định cho UI

UI automation dễ brittle khi selector gắn với cấu trúc DOM hoặc style.

### 8.1. Ưu tiên locator theo ngữ nghĩa

Ưu tiên tìm control theo:

- Accessible role.
- Accessible name.
- Label của form control.
- Nội dung hiển thị có ý nghĩa và duy nhất.

Ví dụ:

~~~text
getByRole("button", name = "Place order")
getByLabel("Email address")
getByRole("heading", name = "Order confirmation")
~~~

Locator theo ngữ nghĩa phản ánh cách người dùng hoặc công nghệ hỗ trợ nhận biết control.

### 8.2. Test ID khi cần

Nếu một control không có tên accessible phù hợp hoặc nội dung thay đổi theo localization, có thể cung cấp test ID ổn định như data-testid="order-submit".

Test ID nên:

- Có tên mô tả chức năng.
- Được xem là một phần của automation contract.
- Không mã hóa vị trí DOM hoặc CSS layout.
- Chỉ thêm ở nơi locator ngữ nghĩa không đủ rõ.

### 8.3. Tránh selector dễ hỏng

Tránh phụ thuộc vào:

- CSS class do build tool hoặc framework sinh.
- XPath dài dựa trên nhiều tầng ancestor.
- div:nth-child(4).
- Vị trí phần tử trong danh sách khi không có ý nghĩa.
- Text ngẫu nhiên hoặc timestamp.
- Một selector khớp nhiều element nhưng test chỉ mong một.

Nếu UI thay đổi layout mà chức năng vẫn giữ nguyên, test nên tiếp tục hoạt động.

### 8.4. Kiểm tra uniqueness và visibility

Locator cần xác định đúng một element trong ngữ cảnh. Trước khi thao tác, xác minh element hiển thị, enabled và có thể tương tác theo contract. Không chọn phần tử đầu tiên chỉ để bỏ qua trường hợp selector khớp nhiều kết quả.

### 8.5. Accessibility cải thiện khả năng automation

Accessible label và role giúp người dùng dùng screen reader, đồng thời tạo locator rõ ràng cho test. Nếu control không có tên truy cập, đó có thể là vấn đề usability/accessibility chứ không chỉ là khó khăn của automation.

## 9. Observation point ổn định cho UI

Quan sát UI nên dựa trên trạng thái người dùng có thể hiểu.

### 9.1. Xác nhận trạng thái thay vì hiệu ứng trình bày

Ví dụ, sau khi đặt hàng:

- Heading hoặc status báo đơn đã được xác nhận.
- Order number được hiển thị.
- Tổng tiền đúng.

Không assert màu pixel hoặc class CSS nếu requirement không liên quan tới visual design.

### 9.2. Loading và completion

Nếu hành động bất đồng bộ:

- Xác minh loading state xuất hiện nếu đó là yêu cầu.
- Chờ loading state biến mất hoặc kết quả cuối xuất hiện.
- Xác minh thông báo lỗi khi operation thất bại.
- Kiểm tra button không cho gửi trùng khi request đang chạy nếu contract yêu cầu.

Không dùng sleep cố định để chờ UI. Dùng wait theo condition với timeout hữu hạn.

### 9.3. UI và backend state

UI có thể hiển thị optimistic state trước khi backend commit. Nếu test cần xác minh giao dịch đã commit, kiểm tra qua API/state boundary bổ sung. Nếu mục tiêu chỉ là trải nghiệm phản hồi tức thời, UI state có thể là primary observation point.

### 9.4. Localization

Nếu test chạy nhiều locale, text locator có thể thay đổi. Có thể dùng role/name theo locale fixture hoặc test ID ổn định cho phần tử cần thao tác. Với nội dung dịch, vẫn cần test riêng rằng bản dịch và nội dung hiển thị đúng.

## 10. Quan sát API, database và event

### 10.1. API response

Kiểm tra status, schema, error code và header có ý nghĩa. Không assert toàn bộ JSON nếu nhiều field là metadata không ổn định như request ID hoặc timestamp sinh tự động.

### 10.2. Database state

Đọc database trực tiếp có thể là observation point phù hợp trong repository/integration test. Với API contract test, ưu tiên API đọc hoặc public query để kiểm tra kết quả mà consumer nhìn thấy.

Khi phải query database:

- Dùng key của record do test tạo.
- Chỉ đọc field liên quan tới invariant.
- Không phụ thuộc thứ tự record nếu không có ORDER BY contract.
- Chờ transaction commit hoặc visibility theo isolation level.
- Không sửa dữ liệu sau test theo cách che lỗi transaction.

### 10.3. Event/message

Quan sát event ở broker hoặc test consumer để kiểm tra:

- Event type và schema.
- Aggregate/entity ID.
- Correlation ID.
- Event version.
- Nội dung nghiệp vụ.
- Quy tắc duplicate và ordering nếu có contract.

Không chỉ assert message count. Hai event cùng loại có thể thuộc hai entity khác nhau; cần ghép theo key và correlation.

### 10.4. Outbox và publish semantics

Nếu hệ thống dùng transactional outbox, test có thể kiểm tra record outbox được commit cùng state. Integration test khác kiểm tra publisher chuyển record thành message. Tách hai boundary giúp xác định lỗi ở transaction hay delivery.

### 10.5. Log, metric và trace

Telemetry hỗ trợ chẩn đoán và kiểm tra requirement observability. Dùng correlation ID để liên kết request, event và worker. Tránh assert chính xác câu log nội bộ nếu message không phải contract ổn định.

## 11. Quan sát kết quả bất đồng bộ và eventual consistency

Một entry point có thể trả về trước khi kết quả cuối sẵn sàng.

### 11.1. Phân biệt accepted và completed

202 Accepted hoặc job ID thường biểu thị công việc được tiếp nhận. Test cần truy vấn job status hoặc chờ event hoàn tất để xác minh outcome.

### 11.2. Polling theo condition

Dùng polling có giới hạn thời gian:

~~~text
deadline = now + 30 seconds

repeat:
    state = api.getJob(jobId)
    if state == Completed:
        break
    if state == Failed:
        fail("job failed")
    waitBriefly()

assert state == Completed
~~~

Khoảng polling nên tránh tạo tải quá lớn. Timeout phải phản ánh contract và môi trường. Khi hết hạn, báo state cuối và các ID liên quan để điều tra.

### 11.3. Không dùng sleep cố định

Sleep 5 giây có thể quá dài khi job hoàn tất nhanh hoặc quá ngắn khi môi trường chậm. Poll theo condition vừa giảm thời gian chờ vừa cho expected result rõ hơn.

### 11.4. Eventual consistency

Nếu read model cập nhật trễ, test phải chờ trạng thái mong đợi trong consistency window được quy định. Nếu hết window mà chưa cập nhật, fail với bằng chứng về command ID, event ID, consumer position và observed state.

Không chấp nhận “cuối cùng chắc sẽ đúng” nếu không có giới hạn thời gian.

### 11.5. Duplicate và out-of-order event

Observation point cần kiểm tra invariant cuối cùng và event semantics. Nếu broker cho phép redelivery, message count có thể lớn hơn một; điều cần bảo vệ có thể là chỉ một business effect có hiệu lực.

## 12. Tạo test seam mà không làm sai hành vi sản phẩm

Test seam là vị trí có thể thay dependency hoặc điều khiển hành vi để kiểm tra một component.

### 12.1. Các seam hữu ích

- Clock/time provider.
- Random number generator.
- Repository hoặc storage interface.
- HTTP client/provider adapter.
- Message publisher/consumer.
- File system abstraction.
- Scheduler hoặc executor.
- Feature/configuration provider.

### 12.2. Điều kiện của seam tốt

- Nằm ở boundary có ý nghĩa.
- Có interface nhỏ và contract rõ.
- Được dùng trong production theo cùng semantics.
- Test có thể thay thế dependency mà không sửa logic nghiệp vụ.
- Không mở quyền truy cập tùy ý vào state private.

### 12.3. Test-only endpoint

Endpoint chỉ dành cho test có thể hữu ích để seed hoặc quan sát trạng thái trong môi trường cô lập. Nhưng cần kiểm soát:

- Không được vô tình bật trong production.
- Có authentication và authorization phù hợp.
- Không bỏ qua business validation mà test cần xác minh.
- Được phân biệt với public product contract.
- Có owner và vòng đời bảo trì.

Ưu tiên fixture API hoặc test support layer có kiểm soát. Không tạo backdoor làm thay đổi semantics của production.

### 12.4. Test hook không được thay thế đường đi thật

Nếu hook cho phép set trực tiếp state Paid, nó không chứng minh luồng payment có thể chuyển từ Pending sang Paid đúng. Hook chỉ phù hợp để setup một test khác cần trạng thái ban đầu đã có.

## 13. Chọn observation point cho lỗi và trường hợp âm

Test âm cần xác minh hệ thống từ chối đúng và không tạo side effect ngoài ý muốn.

### 13.1. Response lỗi

Kiểm tra status, error code, field path hoặc message contract. Tránh phụ thuộc câu chữ đầy đủ nếu nội dung có thể thay đổi hoặc được localization.

### 13.2. State không đổi

Với request không hợp lệ, xác minh state nghiệp vụ không bị thay đổi. Ví dụ số dư, inventory hoặc order status phải giữ nguyên.

### 13.3. Không phát event hoặc side effect

Nếu request bị từ chối, xác minh không phát event thành công, không charge và không tạo record hiệu lực. Có thể cần kiểm tra audit rejection nếu requirement yêu cầu.

### 13.4. Không assert “không có gì” quá sớm

Với hệ thống bất đồng bộ, kiểm tra queue ngay sau request có thể chưa thấy message vì publisher chạy trễ. Dùng observation point có khả năng xác định transaction hoặc chờ hết cửa sổ xử lý phù hợp. Nếu không thể chứng minh absence bằng một lần đọc, thiết kế test ở boundary nơi side effect được commit.

## 14. Chọn điểm quan sát cho security và authorization

Security test cần kiểm tra quyết định quyền tại boundary được bảo vệ.

### 14.1. Entry point là resource/action được bảo vệ

Gọi API hoặc thao tác UI như actor thật. Cung cấp identity/role phù hợp để xác minh authorization.

### 14.2. Observation point

- Response 401/403 hoặc redirect theo contract.
- Resource không bị thay đổi.
- Không lộ dữ liệu ngoài quyền.
- Không phát side effect được bảo vệ.
- Audit/security event được ghi nếu requirement quy định.

### 14.3. Không bỏ qua lớp cần kiểm tra

Nếu test authorization ở UI nhưng gọi backend bằng token admin, test không chứng minh backend từ chối actor thiếu quyền. Nếu test gọi domain service trực tiếp, nó có thể bỏ qua middleware hoặc policy ở API gateway.

Chọn entry point tại đúng boundary nơi enforcement được yêu cầu.

## 15. Làm test dễ chẩn đoán

Một test tốt không chỉ pass/fail mà còn cung cấp bằng chứng khi fail.

### 15.1. Gắn định danh

Dùng test run ID, entity ID, request ID, correlation ID và idempotency key có thể truy vết. Không dùng cùng một ID cố định giữa các run song song.

### 15.2. Assertion message có ngữ cảnh

Khi fail, báo:

- Test scenario và requirement ID.
- Entry point đã gọi.
- Input hoặc fixture key không nhạy cảm.
- Expected và observed result.
- Entity/request/correlation ID.
- Deadline hoặc consistency window nếu có.

Không in secret, access token hoặc dữ liệu cá nhân vào log.

### 15.3. Giữ artifact hữu ích

UI test có thể lưu screenshot, DOM snapshot hoặc browser console khi fail. API/integration test có thể lưu request/response đã loại dữ liệu nhạy cảm, event ID và state snapshot.

Artifact phải đủ để chẩn đoán nhưng không làm lộ credential hoặc payload nhạy cảm.

### 15.4. Phân biệt assertion failure và infrastructure failure

Test runner không khởi động được database là infrastructure failure. API trả status sai là assertion failure. Phân loại riêng giúp nhóm không quy mọi test đỏ thành product defect.

## 16. Ví dụ hoàn chỉnh: tạo đơn và xác minh kết quả

### 16.1. Requirement

Khách hàng đang hoạt động có thể tạo đơn nếu sản phẩm còn đủ hàng. Khi đơn được xác nhận, tổng tiền đúng, inventory được giữ và event OrderConfirmed được phát.

### 16.2. Entry point và observation point

| Thành phần | Lựa chọn | Lý do |
|---|---|---|
| Entry point | POST /orders | Contract tạo đơn công khai |
| Primary observation | GET /orders/{id} | Xác minh state và total |
| Secondary observation | Inventory query | Xác minh số lượng đã giữ |
| Event observation | Test consumer trên topic | Xác minh event contract |

### 16.3. Test case thành công

**Arrange**

- Tạo customer Active.
- Tạo product có stock 3 và price 120.
- Cấp token cho customer.
- Tạo correlation ID riêng.

**Act**

- Gửi lệnh tạo đơn với quantity 2.

**Assert**

- Response trả trạng thái tiếp nhận/tạo thành công theo API contract.
- Order query trả Confirmed.
- Total bằng 240.
- Inventory available giảm đúng 2 hoặc reservation tăng đúng 2 theo mô hình dữ liệu.
- Có một event OrderConfirmed gắn đúng order ID.

### 16.4. Test case hết hàng

- Tạo product có stock 1.
- Gửi request quantity 2.
- Xác minh API trả lỗi nghiệp vụ đã quy định.
- Xác minh không có order Confirmed.
- Xác minh inventory không âm và không bị giảm.
- Xác minh không phát event OrderConfirmed.

### 16.5. Phân tách test

Một API test kiểm tra response và order state. Một integration test kiểm tra transaction/inventory. Một contract test kiểm tra event schema. Một UI test nhỏ xác minh người dùng thấy order confirmation. Cách tách này giúp mỗi test có một mục tiêu chính và failure dễ định vị.

## 17. Ví dụ hoàn chỉnh: job tạo báo cáo bất đồng bộ

### 17.1. Requirement

Người dùng yêu cầu tạo báo cáo. API tiếp nhận và trả job ID. Worker xử lý nền. Người dùng có thể xem trạng thái và tải artifact khi job hoàn tất.

### 17.2. Entry point

POST /reports là điểm bắt đầu. Response 202 Accepted chứa job ID.

### 17.3. Observation points

- GET /jobs/{jobId} cho trạng thái.
- Event ReportCompleted nếu downstream cần.
- Download endpoint cho artifact.
- UI hiển thị trạng thái và liên kết tải.

### 17.4. Test flow

1. Tạo dữ liệu đầu vào và user có quyền.
2. Gọi API tạo report.
3. Xác minh job ID và trạng thái ban đầu.
4. Poll job status đến Completed hoặc Failed trong deadline.
5. Nếu Completed, tải artifact và kiểm tra metadata/nội dung cốt lõi.
6. Xác minh event nếu event là requirement.
7. Cleanup job và artifact sau khi worker kết thúc.

Không assert job đã hoàn tất ngay sau response 202. Cũng không coi event đã phát là bằng chứng artifact đã sẵn sàng nếu contract tách hai bước.

## 18. Ma trận lựa chọn entry point và observation point

| Loại test | Entry point | Observation point | Điều cần tránh |
|---|---|---|---|
| Domain rule | Public domain/application method | Result và state | Gọi private method |
| API contract | HTTP endpoint | Response contract | Bỏ qua middleware bằng gọi service trực tiếp |
| Repository integration | Repository interface | Database state/transaction | Fake database không mô phỏng semantics cần kiểm tra |
| Message contract | Publisher/consumer boundary | Schema, key, event content | Chỉ đếm invocation |
| Async job | Job submission API | Job status và artifact | Coi Accepted là Completed |
| UI journey | Accessible control | Visible/accessibility state | CSS class và DOM position |
| Authorization | Protected endpoint/action | Denial và absence of side effect | Dùng actor quyền cao hơn |
| Observability | Operation được đo | Metric/log/trace contract | Assert câu log nội bộ dễ đổi |

## 19. Anti-pattern cần tránh

| Anti-pattern | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Test gọi private method | Khóa test vào implementation | Dùng public boundary có ý nghĩa |
| Assert toàn bộ internal call sequence | Refactor vô hại làm test fail | Assert state và contract |
| UI selector theo CSS class sinh tự động | Locator dễ vỡ | Role, accessible name hoặc test ID ổn định |
| Dùng nth-child làm locator chính | Layout đổi làm chọn sai element | Locator theo ngữ nghĩa và uniqueness |
| Chỉ assert response 202 | Không xác minh job hoàn tất | Quan sát job state/artifact |
| Chỉ assert database record | Bỏ qua response hoặc event contract | Chọn observation theo requirement |
| Chỉ assert event count | Không xác minh đúng entity/payload | Kiểm tra key, schema và correlation |
| Sleep cố định để chờ | Chậm và flaky | Wait theo condition có deadline |
| Dùng fixture dùng chung | Test ảnh hưởng lẫn nhau | Namespace và cleanup riêng |
| Test-only hook bỏ qua business rule | Che đường đi thật | Dùng hook chỉ cho setup, test flow qua entry point thật |
| Log nội bộ làm assertion duy nhất | Logging đổi làm test fail | Dùng state/contract, telemetry để chẩn đoán |
| Dùng admin token cho test authorization | Không kiểm tra quyền actor thật | Tạo identity và role đúng scenario |

## 20. Quy trình thiết kế automation boundary

1. **Đọc requirement:** xác định hành động, actor, điều kiện và outcome.
2. **Chọn cấp độ test:** unit, component, API, integration hay UI.
3. **Chọn entry point:** boundary công khai, ổn định và đủ bao phủ hành vi.
4. **Chọn primary observation:** nơi chứng minh trực tiếp requirement.
5. **Bổ sung observation phụ:** state, event, side effect hoặc telemetry khi cần.
6. **Xác định contract:** input/output, lỗi, state transition và side effect.
7. **Chuẩn bị fixture:** dữ liệu cô lập, có tên rõ và có cleanup.
8. **Tạo seam:** inject clock, random, repository, provider hoặc scheduler khi cần điều khiển.
9. **Viết assertion theo semantics:** không khóa vào private implementation.
10. **Xử lý bất đồng bộ:** poll condition, event correlation và deadline hữu hạn.
11. **Kiểm tra tính ổn định:** chạy lặp, chạy song song và xác minh selector/fixture.
12. **Thêm bằng chứng:** request ID, entity ID, trace và artifact khi fail.
13. **Truy vết:** liên kết test với requirement, risk và boundary được kiểm tra.

## 21. Checklist trước khi chốt test automation

- [ ] Requirement và outcome có thể quan sát được.
- [ ] Entry point nằm ở boundary phù hợp với câu hỏi test.
- [ ] Entry point có contract rõ và ổn định.
- [ ] Observation point chứng minh đúng outcome, không chỉ một bước trung gian.
- [ ] Đã phân biệt accepted, committed và completed.
- [ ] State verification và interaction verification được chọn có chủ đích.
- [ ] Assertion không phụ thuộc private method hoặc call sequence nội bộ.
- [ ] Test level phù hợp với rủi ro và semantics cần kiểm tra.
- [ ] Fixture có tên nghiệp vụ, dữ liệu riêng và cleanup đáng tin.
- [ ] UI locator ưu tiên role, accessible name và label.
- [ ] Test ID chỉ dùng khi locator ngữ nghĩa chưa đủ.
- [ ] API assertion kiểm tra contract, không khóa vào metadata ngẫu nhiên.
- [ ] Database/event observation kiểm tra đúng boundary và correlation.
- [ ] Async test chờ condition với deadline, không dùng sleep cố định.
- [ ] Negative test kiểm tra cả response và absence of side effect.
- [ ] Authorization test dùng đúng actor và boundary được bảo vệ.
- [ ] Test seam không làm thay đổi semantics production.
- [ ] Test-only endpoint/hook được kiểm soát và chỉ dùng đúng mục đích.
- [ ] Failure output có ID và ngữ cảnh đủ để điều tra.
- [ ] Secret và dữ liệu nhạy cảm không xuất hiện trong artifact.
- [ ] Test được truy vết tới requirement và risk.

Chọn đúng entry point giúp test bắt đầu từ một hành động có ý nghĩa và ổn định. Chọn đúng observation point giúp kết luận dựa trên kết quả mà contract thực sự cam kết. Khi hai boundary này được thiết kế theo mục tiêu, test có thể chịu được refactor, chỉ rõ lỗi ở đúng lớp và cung cấp bằng chứng đủ để nhóm bảo trì lâu dài.

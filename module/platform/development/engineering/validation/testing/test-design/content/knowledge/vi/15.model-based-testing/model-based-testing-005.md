# Ánh xạ thao tác trừu tượng sang thao tác có thể thực thi

Trong **VALIDATION_TESTING_TEST_DESIGN**, kiểm thử theo mô hình mô tả hành vi hệ thống bằng trạng thái, điều kiện và thao tác ở mức khái niệm. Mô hình có thể nói “thêm sản phẩm vào giỏ”, “đặt đơn”, “xác nhận thanh toán” hoặc “hủy đơn”. Nhưng bộ kiểm thử cần tương tác với sản phẩm thật qua giao diện, API, giao thức tích hợp hoặc một kênh điều khiển được hỗ trợ. Vì vậy, cần có bước ánh xạ thao tác trừu tượng sang các thao tác cụ thể mà môi trường kiểm thử có thể thực hiện.

Ánh xạ tốt giữ được ý nghĩa của mô hình trong khi xử lý các chi tiết thực thi như endpoint, locator giao diện, dữ liệu định danh, xác thực, chờ bất đồng bộ và cách quan sát kết quả. Nếu ánh xạ sai, mô hình có thể sinh ra một chuỗi thao tác chạy được nhưng không còn kiểm tra đúng quy tắc nghiệp vụ. Nếu ánh xạ quá phụ thuộc vào một giao diện hoặc môi trường, test sẽ khó bảo trì và khó tái sử dụng.

## 1. Thao tác trừu tượng và thao tác cụ thể

**Thao tác trừu tượng (abstract action)** mô tả một hành động có ý nghĩa trong mô hình, độc lập với cách sản phẩm triển khai. Nó thường có:

- Tên hành động thể hiện ý nghĩa nghiệp vụ.
- Tham số ở mức miền dữ liệu.
- Guard hoặc điều kiện trước để hành động được phép.
- Hiệu ứng kỳ vọng lên trạng thái mô hình.
- Kết quả hoặc sự kiện có thể quan sát.

**Thao tác cụ thể (concrete operation)** là bước tương tác thực tế với hệ thống để thực hiện hoặc kích hoạt hành động trừu tượng. Nó có thể là:

- Gọi API với phương thức, đường dẫn, header và payload.
- Nhập dữ liệu, nhấn nút hoặc chọn mục trên giao diện.
- Gửi thông điệp hoặc sự kiện qua broker/test harness.
- Chạy lệnh hoặc gọi giao thức của thành phần được kiểm thử.
- Tạo dữ liệu hoặc trạng thái qua cơ chế setup được phép.

Ví dụ:

| Mức trừu tượng | Ví dụ |
|---|---|
| Abstract action | Đặt đơn với giỏ hàng hiện tại |
| Concrete operation qua API | Gửi yêu cầu tạo đơn với mã giỏ hàng và thông tin idempotency |
| Concrete operation qua UI | Mở giỏ hàng, xác nhận địa chỉ, chọn thanh toán và nhấn Đặt hàng |
| Observation | Tra cứu đơn và xác minh trạng thái cùng các dòng hàng |

Mô hình nên mô tả “đặt đơn” thay vì mô tả chi tiết nút bấm, selector CSS hay URL của một phiên bản giao diện. Những chi tiết này thuộc lớp thực thi.

## 2. Vì sao cần một lớp ánh xạ?

Lớp ánh xạ nối mô hình với sản phẩm. Nó cho phép giữ cùng ý nghĩa nghiệp vụ trong khi thay đổi cách tương tác theo cấp kiểm thử hoặc môi trường.

Một abstract action có thể được thực hiện theo nhiều cách:

- Unit/integration test gọi trực tiếp hàm hoặc API nội bộ phù hợp với phạm vi.
- API test gửi yêu cầu qua hợp đồng công khai.
- UI test thao tác như người dùng.
- Test tích hợp phát một sự kiện qua cổng thử nghiệm hoặc mô phỏng nhà cung cấp.

Ngược lại, một abstract action có thể cần nhiều concrete operation. Ví dụ, “đặt đơn” qua UI có thể gồm mở giỏ hàng, chọn địa chỉ, xác nhận điều khoản và nhấn nút gửi. Những bước này là chi tiết thực thi của cùng một hành động nghiệp vụ nếu mô hình không cần quan sát từng bước.

Không nên gộp nhiều hành động nghiệp vụ khác nhau thành một concrete operation mơ hồ nếu điều đó làm mất khả năng kiểm tra thứ tự, trạng thái trung gian hoặc lỗi riêng của từng hành động.

## 3. Kiến trúc tổng quát: mô hình, ánh xạ và quan sát

Một thiết kế thường có ba phần:

1. **Model:** định nghĩa trạng thái, tham số, guard, abstract action và hiệu ứng dự kiến.
2. **Adapter hoặc mapping layer:** chuyển abstract action thành lệnh tương tác với hệ thống; chuyển kết quả thực tế thành thông tin mà test có thể quan sát.
3. **System under test (SUT):** sản phẩm đang được kiểm thử.

Sơ đồ:

~~~mermaid
flowchart TD
    A[Test generator / model runner] --> B[Abstract model]
    B --> C[Abstract action + parameters]
    C --> D[Mapping / adapter]
    D --> E[Concrete operation]
    E --> F[System under test]
    F --> G[Actual response / events / state]
    G --> H[Observation adapter]
    H --> I[Compare actual with model oracle]
    I --> J[Pass, fail or mapping error]
~~~

Adapter có thể chứa các phần:

- **Action adapter:** thực thi hành động.
- **Data adapter:** chuyển dữ liệu mô hình thành ID, payload hoặc fixture thực tế.
- **Authentication adapter:** cấp phiên, token hoặc thông tin xác thực thử nghiệm.
- **Observation adapter:** đọc trạng thái, sự kiện và tác dụng phụ qua kênh được hỗ trợ.
- **Clock/wait adapter:** điều khiển thời gian hoặc chờ điều kiện bất đồng bộ khi môi trường cho phép.

Không bắt buộc phải tạo nhiều lớp hoặc nhiều module phần mềm riêng. Với bộ test nhỏ, các chức năng có thể nằm trong một adapter. Điều quan trọng là ranh giới trách nhiệm được hiểu rõ và không để chi tiết giao diện lẫn vào quy tắc nghiệp vụ của model.

## 4. Thiết kế abstract action có thể ánh xạ

Một abstract action nên mô tả đủ thông tin để biết khi nào được gọi, cần tham số gì và trạng thái mô hình thay đổi ra sao.

Ví dụ định nghĩa ở mức khái niệm:

~~~text
Action: AddItem
Parameters:
  product: Product
  quantity: PositiveInteger
Guard:
  cart.status == OPEN
  product.isSellable == true
  quantity <= product.maxOrderQuantity
Model effect:
  cart.items[product] += quantity
Observable result:
  cart contains the product with the expected quantity
~~~

Định nghĩa này không chứa endpoint, selector hoặc tên bảng dữ liệu. Nó mô tả điều kiện và hiệu ứng mà mô hình quan tâm.

Một abstract action tốt cần:

- Có tên và ý nghĩa không nhập nhằng.
- Có tham số với kiểu và miền giá trị rõ.
- Có guard phản ánh điều kiện được đặc tả.
- Có hiệu ứng mô hình xác định.
- Có thể liên kết với một hoặc nhiều yêu cầu.
- Có cách quan sát để so sánh trạng thái thực tế với trạng thái mô hình.

Nếu hành động không có guard, cần xác định đó là hành động luôn được phép hay guard được kiểm tra ở nơi khác. Không bỏ guard chỉ để generator tạo được nhiều chuỗi hơn.

## 5. Viết hợp đồng ánh xạ cho từng hành động

Hợp đồng ánh xạ mô tả cách thực thi một abstract action và cách xác minh nó. Có thể dùng cấu trúc:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Abstract action | Mô hình đang yêu cầu hành động nghiệp vụ nào? |
| Guard | Trạng thái hiện tại có cho phép hành động không? |
| Input binding | Tham số mô hình được chuyển thành dữ liệu thực tế nào? |
| Concrete operation | Gọi API, thao tác UI hay phát sự kiện nào? |
| Execution precondition | Phiên, dữ liệu, môi trường và dịch vụ nào cần sẵn sàng? |
| Expected effect | Trạng thái mô hình dự kiến thay đổi thế nào? |
| Observation | Đọc kết quả thực tế từ đâu? |
| Error mapping | Lỗi thực thi được phân loại như thế nào? |
| Cleanup | Dữ liệu hoặc tài nguyên nào cần dọn sau test? |

Ví dụ hợp đồng cho AddItem:

~~~text
Abstract action: AddItem(product, quantity)

Input binding:
  product.modelKey -> fixture SKU / product ID
  quantity -> request quantity

Concrete operation:
  POST /carts/{cartId}/items
  Body: { productId, quantity }

Execution precondition:
  - Có access token của người dùng thử nghiệm.
  - Giỏ hàng thuộc người dùng và đang OPEN.
  - Sản phẩm có thể được bán trong môi trường test.

Observation:
  - Đọc giỏ hàng qua API đọc được hỗ trợ.
  - Xác minh đúng productId và quantity.

Model effect:
  cart.items[product] += quantity
~~~

Tên endpoint và cấu trúc payload trong ví dụ chỉ minh họa. Dự án thật phải dùng hợp đồng API thực tế.

## 6. Ánh xạ tham số mô hình sang dữ liệu thực tế

Mô hình thường dùng các giá trị trừu tượng để generator có thể tạo nhiều trường hợp. Adapter cần chuyển các giá trị đó thành dữ liệu mà SUT hiểu.

Ví dụ:

| Giá trị mô hình | Dữ liệu thực thi | Lưu ý |
|---|---|---|
| Product A | SKU, product ID hoặc fixture ID | Phải ánh xạ đúng sản phẩm và trạng thái |
| Customer | Account ID, session hoặc token | Quyền và chủ sở hữu phải khớp |
| Money(100000, VND) | Số tiền và mã tiền tệ trong payload | Không làm mất đơn vị hoặc độ chính xác |
| Quantity(2) | Trường quantity của API hoặc số lần thao tác UI | Kiểm tra giới hạn và đơn vị |
| CurrentTime | Clock được kiểm soát hoặc timestamp theo hợp đồng | Không dùng thời gian máy tùy tiện |
| NewOrder | ID sinh từ response hoặc correlation ID | Lưu lại để truy vết các hành động sau |

### Binding ổn định và binding động

**Binding ổn định** dùng fixture hoặc dữ liệu định danh cố định trong môi trường riêng. Cách này dễ đọc và tái hiện nhưng cần reset hoặc namespace để tránh xung đột.

**Binding động** tạo dữ liệu mới trong lúc chạy, chẳng hạn tạo người dùng hoặc giỏ hàng riêng. Adapter phải lưu ID thực tế vào context để các abstract action sau dùng đúng đối tượng.

Ví dụ:

~~~text
CreateCart(user)
  -> gọi API tạo giỏ
  -> lưu cartId thực tế vào model context

AddItem(cart, product, quantity)
  -> tra cartId từ context
  -> tra productId từ fixture mapping
  -> gửi thao tác thêm sản phẩm
~~~

Không để test phụ thuộc vào một ID được sinh ngẫu nhiên nhưng không ghi lại. Cần lưu dữ liệu binding trong log an toàn hoặc artifact để tái hiện lỗi.

### Dữ liệu mô hình và dữ liệu kiểm thử

Model có thể dùng một miền nhỏ như Product A, Product B hoặc Customer Active. Adapter chịu trách nhiệm ánh xạ chúng sang fixture cụ thể. Không đưa mọi chi tiết seed database vào model vì điều đó làm mô hình phụ thuộc vào cách chuẩn bị dữ liệu.

Ngược lại, không để adapter tự ý thay đổi ý nghĩa dữ liệu. Nếu model yêu cầu sản phẩm còn bán nhưng fixture mapping trỏ tới sản phẩm đã ngừng bán, cần báo lỗi setup/mapping thay vì âm thầm chọn một sản phẩm khác.

## 7. Ánh xạ cùng hành động qua API và UI

Một model có thể được dùng cho nhiều adapter nếu mỗi adapter thực hiện cùng một hợp đồng nghiệp vụ.

### Qua API

Abstract action PlaceOrder có thể được ánh xạ thành:

1. Lấy cart ID và token từ context.
2. Gửi yêu cầu tạo đơn theo hợp đồng.
3. Lưu order ID và correlation ID từ phản hồi.
4. Tra cứu đơn qua API đọc.
5. Xác minh trạng thái và dòng hàng.

API adapter thường nhanh và cho phép kiểm tra dữ liệu chi tiết. Tuy nhiên, nó không chứng minh giao diện người dùng có hiển thị hoặc điều hướng đúng.

### Qua UI

Cùng abstract action PlaceOrder có thể được ánh xạ thành:

1. Mở trang giỏ hàng của người dùng test.
2. Xác minh giỏ hàng có đúng sản phẩm và số lượng.
3. Chọn địa chỉ và phương thức thanh toán theo kịch bản.
4. Nhấn nút xác nhận đặt hàng.
5. Chờ trang kết quả hoặc thông báo theo điều kiện.
6. Lấy mã đơn và xác minh trạng thái qua giao diện hoặc kênh quan sát được phép.

UI adapter phản ánh luồng người dùng nhưng dễ bị ảnh hưởng bởi thay đổi giao diện, thời gian tải, locator và trạng thái trình duyệt.

### Giữ đúng phạm vi test

Nếu mục tiêu là kiểm tra logic nghiệp vụ, API adapter có thể giúp giảm nhiễu giao diện. Nếu mục tiêu là kiểm tra hành trình người dùng, phải thực hiện các bước UI thuộc phạm vi. Không dùng API để bỏ qua bước UI mà test cần xác minh.

Một mô hình chung không có nghĩa mọi adapter phải có cùng mức bao phủ. Cần ghi rõ mỗi adapter đang chứng minh phần nào của yêu cầu.

## 8. Ánh xạ hành động nhiều bước và hành động nguyên tử

Một abstract action có thể tương ứng với:

- **Một concrete operation:** một lệnh API hoặc một thao tác giao thức.
- **Nhiều concrete operation:** một chuỗi bước UI hoặc một quy trình tích hợp.
- **Một concrete operation có nhiều hiệu ứng:** một lệnh tạo đơn đồng thời tạo bản ghi, giữ hàng và phát sự kiện theo hợp đồng.

Khi ánh xạ một hành động thành nhiều bước, hãy quyết định bước nào thuộc nội dung hành động và bước nào là setup hoặc observation.

Ví dụ:

| Bước | Vai trò |
|---|---|
| Đăng nhập bằng tài khoản test | Setup nếu test không kiểm tra đăng nhập |
| Mở giỏ hàng | Điều hướng UI |
| Chọn địa chỉ | Concrete step thuộc luồng đặt hàng nếu yêu cầu có bước này |
| Nhấn Đặt hàng | Điểm kích hoạt abstract action |
| Tra cứu trạng thái đơn | Observation |

Không gộp các abstract action riêng như ReserveStock và ChargePayment thành một PlaceOrder nếu mô hình cần kiểm tra thứ tự, lỗi hoặc trạng thái trung gian của từng hành động. Có thể tạo abstract action cấp cao gọi các action con, nhưng cần giữ khả năng quan sát các chuyển tiếp quan trọng.

## 9. Guard của mô hình và precondition thực thi

Hai điều kiện này cần được phân biệt:

- **Model guard:** điều kiện nghiệp vụ quyết định abstract action có hợp lệ trong trạng thái mô hình hay không.
- **Execution precondition:** điều kiện kỹ thuật để adapter có thể thực hiện thao tác trong môi trường test.

Ví dụ với PayOrder:

| Loại | Điều kiện |
|---|---|
| Model guard | Đơn ở PENDING_PAYMENT và chưa hết hạn |
| Execution precondition | Có token hợp lệ, cổng thanh toán sandbox sẵn sàng, dữ liệu thẻ test được cấp |

Nếu model guard không đạt, generator không nên chọn action đó như một chuyển tiếp hợp lệ. Nếu model guard đạt nhưng execution precondition không đạt, đây có thể là lỗi setup hoặc môi trường, không phải lỗi nghiệp vụ của SUT.

Nếu test cần kiểm tra hành động không hợp lệ, hãy mô hình hóa riêng negative action hoặc thử gửi thao tác bị cấm để xác minh SUT từ chối đúng. Không bỏ qua guard trong generator rồi coi đó là một chuyển tiếp hợp lệ.

## 10. Observation và oracle sau khi thực thi

Gửi lệnh thành công không chứng minh hành động nghiệp vụ đã hoàn tất. Adapter cần quan sát trạng thái thực tế và so sánh với hiệu ứng của model.

Các kênh quan sát có thể gồm:

- Phản hồi đồng bộ của API.
- API đọc trạng thái hoặc truy vấn tài nguyên.
- Giao diện người dùng.
- Sự kiện phát ra hoặc nhận được trong môi trường test.
- Kết quả từ dịch vụ ngoài sandbox.
- Nhật ký kiểm toán hoặc số dư/tài nguyên qua kênh được hỗ trợ.

Không dùng cùng một nguồn thiếu độc lập để vừa tạo expected result vừa xác minh actual result. Ví dụ, không lấy giá trị tính tiền từ chính hàm của SUT làm oracle rồi so sánh với đầu ra của hàm đó.

### So sánh trạng thái mô hình với trạng thái thực tế

Sau mỗi abstract action:

1. Model áp dụng hiệu ứng dự kiến.
2. Adapter thực thi concrete operation.
3. Observation adapter đọc kết quả thực tế.
4. Bộ so sánh xác minh các thuộc tính thuộc phạm vi.
5. Nếu khác biệt, lưu action, tham số, trạng thái trước/sau, phản hồi và bằng chứng.

Có thể chỉ quan sát sau mỗi hành động hoặc sau một nhóm hành động. Quan sát thường xuyên giúp xác định chính xác bước gây sai lệch; quan sát theo nhóm có thể giảm chi phí nhưng khó định vị lỗi hơn. Với hành động tài chính, trạng thái hoặc tác dụng phụ có rủi ro cao, nên quan sát tại các ranh giới quan trọng.

## 11. Đồng bộ và xử lý bất đồng bộ

Một abstract action có thể kích hoạt xử lý nền. Adapter cần phân biệt:

- Hệ thống đã tiếp nhận yêu cầu.
- Hành động đã hoàn tất.
- Trạng thái cuối đã được cập nhật.
- Tác dụng phụ đã được phát hoặc xác nhận.

Ví dụ PlaceOrder có thể trả mã đơn ngay, trong khi giữ hàng hoặc phát sự kiện được xử lý bất đồng bộ. Hợp đồng mapping phải quy định điều kiện chờ và giới hạn thời gian theo yêu cầu.

Nên chờ điều kiện thay vì chờ một khoảng cố định:

~~~text
result = execute(PlaceOrder)
orderId = result.orderId

waitUntil(
  condition = orderStatus(orderId) == PENDING_PAYMENT,
  timeout = requirementDefinedTimeout
)

assert orderLines(orderId) == modelExpectedLines
~~~

Đây là pseudocode minh họa. Trong test thật, cần dùng cơ chế chờ phù hợp với framework và môi trường. Khi hết timeout, ghi rõ đó là timeout của bước quan sát; không tự kết luận giao dịch nghiệp vụ đã thất bại nếu trạng thái ngoài chưa được xác định.

## 12. Phân loại lỗi ánh xạ và lỗi sản phẩm

Không phải mọi lần thực thi thất bại đều là lỗi sản phẩm. Nên phân loại ít nhất:

| Loại kết quả | Ví dụ | Hướng xử lý |
|---|---|---|
| Model action không hợp lệ | Guard không đạt | Không sinh action hợp lệ; với negative test thì kiểm tra phản hồi từ chối |
| Mapping error | Không tìm được fixture cho Product A | Sửa cấu hình ánh xạ hoặc báo setup failure |
| Execution error | Không có token, locator không tồn tại, môi trường không truy cập được | Điều tra setup, adapter hoặc môi trường |
| Product failure | Concrete operation được gửi hợp lệ nhưng SUT vi phạm hợp đồng | Ghi nhận lỗi sản phẩm với bằng chứng |
| Observation failure | Không đọc được trạng thái hoặc sự kiện cần xác minh | Phân biệt lỗi kênh quan sát với kết quả nghiệp vụ |
| Model/oracle defect | Hiệu ứng dự kiến không đúng yêu cầu | Xác minh mô hình và sửa theo nguồn có thẩm quyền |

Không tự động chuyển mọi exception thành PASS, SKIP hoặc lỗi sản phẩm. Bộ chạy cần giữ thông tin loại lỗi để báo cáo có ý nghĩa.

### Mapping failure không được che giấu

Nếu abstract action yêu cầu một sản phẩm có thể bán nhưng adapter không tìm thấy sản phẩm fixture, test chưa thực sự kiểm tra hành vi đặt hàng. Ghi SETUP_FAILED hoặc trạng thái tương đương, kèm tên binding và nguyên nhân. Không đổi sang một sản phẩm bất kỳ để test tiếp tục.

## 13. Quản lý trạng thái và dữ liệu qua nhiều hành động

Trong một chuỗi model-based test, các action sau thường phụ thuộc ID và kết quả của action trước. Adapter cần giữ context có cấu trúc:

~~~text
Execution context:
  userId
  accessToken
  cartId
  orderId
  paymentReference
  correlationId
  fixtureBindings
~~~

Context nên:

- Được tạo mới hoặc reset cho mỗi chuỗi test.
- Lưu ID trả về từ SUT thay vì đoán trước.
- Không chia sẻ mutable state giữa các test song song nếu không có cơ chế cô lập.
- Ghi lại dữ liệu cần thiết để tái hiện lỗi.
- Không lưu bí mật thật hoặc ghi token nhạy cảm vào log.

Nếu một action tạo đối tượng mới, hiệu ứng mô hình và context thực thi phải cùng tham chiếu đến đối tượng đó. Nếu API trả một order ID nhưng model lại cập nhật một order khác, chuỗi test sau có thể tiếp tục trên sai đối tượng mà không phát hiện ngay.

## 14. Ví dụ ánh xạ chuỗi thao tác đặt hàng

Giả sử mô hình đơn hàng có các abstract action:

- CreateCart(user)
- AddItem(cart, product, quantity)
- PlaceOrder(cart)
- ConfirmPayment(order, payment)
- CancelOrder(order)

Bảng ánh xạ minh họa:

| Abstract action | Concrete operation qua API | Observation |
|---|---|---|
| CreateCart | Gọi API tạo giỏ | Lưu cart ID; đọc giỏ và xác minh chủ sở hữu |
| AddItem | Gọi API thêm dòng hàng | Đọc giỏ và kiểm tra sản phẩm/số lượng |
| PlaceOrder | Gọi API tạo đơn | Lưu order ID; kiểm tra trạng thái và dòng hàng |
| ConfirmPayment | Gửi xác nhận qua sandbox hoặc cổng test được hỗ trợ | Đọc trạng thái thanh toán và đơn |
| CancelOrder | Gọi API yêu cầu hủy | Đọc trạng thái hủy và xác minh tác động phụ |

### Chuỗi thực thi mẫu

~~~text
1. Model chọn CreateCart(userA).
2. Adapter tạo giỏ qua API và lưu cartId.
3. Observation xác minh giỏ thuộc userA.
4. Model chọn AddItem(cart, productA, 2).
5. Adapter ánh xạ productA sang fixture SKU-A và thêm 2 đơn vị.
6. Observation xác minh số lượng trong giỏ.
7. Model chọn PlaceOrder(cart).
8. Adapter gửi yêu cầu tạo đơn, lưu orderId.
9. Observation xác minh đơn ở PENDING_PAYMENT.
10. Model chọn ConfirmPayment(order, validPayment).
11. Adapter gửi giao dịch qua sandbox được hỗ trợ.
12. Observation chờ trạng thái PAID và xác minh chỉ có một giao dịch.
~~~

Nếu mục tiêu test là kiểm tra UI, các action có thể được ánh xạ sang thao tác trình duyệt. Nếu mục tiêu là kiểm tra tích hợp thanh toán, xác nhận thanh toán phải đi qua cơ chế tích hợp phù hợp với phạm vi. Không giả lập một webhook trực tiếp nếu điều đó bỏ qua thành phần đang cần kiểm thử.

## 15. Ví dụ pseudocode cho adapter

Một adapter có thể cung cấp phương thức thực thi abstract action:

~~~js
class OrderAdapter {
  constructor(apiClient, fixtures, observer) {
    this.api = apiClient;
    this.fixtures = fixtures;
    this.observer = observer;
  }

  async execute(action, context) {
    switch (action.type) {
      case "AddItem": {
        const productId = this.fixtures.productId(action.product);
        if (!productId) {
          throw new MappingError("Missing product binding");
        }

        await this.api.addCartItem(context.cartId, {
          productId,
          quantity: action.quantity
        });

        const cart = await this.observer.getCart(context.cartId);
        return this.assertCartEffect(cart, action);
      }

      case "PlaceOrder": {
        const response = await this.api.createOrder(context.cartId);
        context.orderId = response.orderId;

        const order = await this.observer.waitForOrder(
          context.orderId,
          "PENDING_PAYMENT"
        );
        return order;
      }

      default:
        throw new MappingError("Unsupported abstract action");
    }
  }
}
~~~

Đây là cấu trúc minh họa, không phải API của một framework cụ thể. Trong triển khai thực tế, cần định nghĩa timeout, xử lý response lỗi, kiểu dữ liệu, cleanup và cách ghi bằng chứng. Adapter không nên tự quyết định quy tắc nghiệp vụ thay cho model.

## 16. Xác minh chất lượng của ánh xạ

Ánh xạ cần được kiểm tra độc lập trước khi dựa vào nó để đánh giá SUT. Một adapter sai có thể làm bộ test báo lỗi giả hoặc bỏ sót lỗi.

Các kiểm tra nên có:

- Mọi abstract action thuộc phạm vi đều có mapping hoặc được đánh dấu không hỗ trợ có chủ đích.
- Tham số mô hình được binding đúng kiểu, đơn vị và định danh.
- Guard và precondition được kiểm tra đúng lớp.
- Concrete operation thực hiện đúng hành động theo hợp đồng.
- Mapping không bỏ qua bước thuộc phạm vi test.
- Observation đọc đúng đối tượng được tạo hoặc cập nhật.
- Lỗi mapping và lỗi SUT được phân biệt.
- Adapter có thể chạy lại và dọn dữ liệu an toàn.
- Log có action, tham số đã khử nhạy cảm, correlation ID và kết quả.

### Kiểm tra mapping bằng ví dụ chuẩn

Với mỗi abstract action, chuẩn bị ít nhất một kịch bản mapping đã biết:

1. Trạng thái đầu vào đáp ứng guard.
2. Binding trỏ đến fixture hợp lệ.
3. Concrete operation được gọi đúng.
4. Actual effect khớp với model effect.
5. Observation có thể phát hiện một kết quả sai được đưa vào có chủ đích.

Nếu adapter có nhiều cách thực thi như API và UI, xác minh từng adapter theo phạm vi riêng. Không mặc định một adapter đúng thì adapter khác cũng đúng.

## 17. Sinh chuỗi thao tác và kiểm soát khả năng thực thi

Model-based testing có thể sinh nhiều chuỗi action. Không phải chuỗi nào hợp lệ về mô hình cũng có thể thực thi ngay trong môi trường.

Cần kiểm soát:

- **Guard:** chỉ chọn action hợp lệ theo trạng thái mô hình.
- **Fixture availability:** dữ liệu cần thiết có sẵn hoặc có thể tạo.
- **Environment capability:** adapter hỗ trợ hành động và kênh quan sát.
- **Sequence length:** giới hạn độ dài để tránh chuỗi quá lớn hoặc khó chẩn đoán.
- **Reset strategy:** khởi tạo lại SUT hoặc tạo namespace riêng giữa các chuỗi.
- **Reproducibility:** lưu seed, chuỗi action và binding thực tế nếu generator có ngẫu nhiên.

Nếu một action hợp lệ về mô hình nhưng adapter không hỗ trợ, có thể loại nó khỏi cấu hình sinh chuỗi của adapter đó hoặc báo rõ giới hạn. Không âm thầm thay bằng một action khác vì điều đó làm thay đổi ý nghĩa của test.

## 18. Bao phủ và truy vết từ model đến thao tác thực tế

Theo dõi ít nhất ba loại bao phủ:

| Loại bao phủ | Câu hỏi |
|---|---|
| Model coverage | Trạng thái, action, guard và chuyển tiếp nào của mô hình đã được sinh? |
| Mapping coverage | Abstract action nào đã có mapping và mapping nào đã thực thi? |
| SUT observation coverage | Kết quả thực tế nào đã được quan sát và so sánh? |

Một action có mapping nhưng chưa được thực thi không được tính là đã kiểm thử. Một action đã thực thi nhưng không có observation đủ mạnh cũng chưa chứng minh hiệu ứng mô hình.

Chuỗi truy vết:

**Requirement → Model state/transition → Abstract action → Mapping rule → Concrete operation → Observation → Evidence**

Ví dụ:

| Requirement | Transition | Abstract action | Mapping | Bằng chứng |
|---|---|---|---|---|
| REQ-CART-01 | Cart OPEN giữ dòng hàng | AddItem | API thêm dòng hàng | Giỏ đọc lại có SKU và quantity đúng |
| REQ-ORDER-02 | Cart OPEN tạo đơn chờ thanh toán | PlaceOrder | API/UI tạo đơn | Đơn tra cứu được ở trạng thái yêu cầu |
| REQ-PAY-03 | PENDING_PAYMENT sang PAID | ConfirmPayment | Payment sandbox | Mã giao dịch và trạng thái PAID |
| REQ-CANCEL-04 | Đơn được phép hủy | CancelOrder | API/UI yêu cầu hủy | Trạng thái và tài nguyên liên quan đúng |

Khi yêu cầu đổi, có thể xác định abstract action, mapping và test nào cần cập nhật thay vì sửa mọi bước thực thi một cách thủ công.

## 19. Những lỗi thường gặp khi ánh xạ

1. **Đưa chi tiết UI/API vào model.** Mô hình bị phụ thuộc endpoint hoặc selector, khó tái sử dụng.
2. **Mapping không giữ ý nghĩa nghiệp vụ.** Một abstract action được thay bằng thao tác khác chỉ vì dễ gọi.
3. **Bỏ qua guard.** Generator tạo chuỗi không hợp lệ hoặc adapter tự sửa trạng thái để lệnh chạy được.
4. **Binding sai dữ liệu.** Product A ánh xạ sang fixture không đúng trạng thái hoặc người dùng không sở hữu giỏ hàng.
5. **Dùng response làm bằng chứng duy nhất.** Phản hồi thành công không chứng minh trạng thái và tác dụng phụ đã hoàn tất.
6. **Gộp nhiều action có ý nghĩa riêng.** Không thể xác định chuyển tiếp nào gây lỗi.
7. **Không phân biệt setup với action.** Test vô tình bỏ qua chính hành vi cần kiểm tra.
8. **Không xử lý bất đồng bộ.** Test đọc trạng thái quá sớm hoặc chờ cố định gây flaky.
9. **Không lưu context.** ID thực tế bị mất khiến các action sau thao tác lên sai đối tượng.
10. **Nuốt lỗi mapping.** Test tiếp tục với dữ liệu thay thế và đưa ra kết luận sai.
11. **Chia sẻ dữ liệu giữa chuỗi chạy.** Test song song làm thay đổi trạng thái của nhau.
12. **Không kiểm tra adapter độc lập.** Lỗi ở mapping bị hiểu nhầm thành lỗi sản phẩm hoặc ngược lại.

## 20. Checklist trước khi chạy model-based test

- [ ] Abstract action mô tả ý nghĩa nghiệp vụ, không chứa chi tiết triển khai không cần thiết.
- [ ] Tham số có kiểu, miền giá trị và binding rõ.
- [ ] Guard phản ánh đúng điều kiện chuyển tiếp của mô hình.
- [ ] Execution precondition được phân biệt với model guard.
- [ ] Mỗi abstract action có mapping hoặc giới hạn hỗ trợ được khai báo.
- [ ] Concrete operation đúng với cấp kiểm thử và phạm vi yêu cầu.
- [ ] Setup không bỏ qua hành vi mà test cần kiểm tra.
- [ ] Observation xác minh trạng thái, dữ liệu và tác dụng phụ thuộc phạm vi.
- [ ] Xử lý bất đồng bộ có điều kiện chờ và timeout có căn cứ.
- [ ] Lỗi mapping, execution, observation và lỗi sản phẩm được phân loại riêng.
- [ ] Context lưu ID và dữ liệu cần cho các action tiếp theo.
- [ ] Có chiến lược reset, cô lập và cleanup.
- [ ] Chuỗi action, seed và binding có thể tái hiện khi cần.
- [ ] Requirement, transition, action, mapping và evidence có liên kết truy vết.

## 21. Bài tập áp dụng

Một ứng dụng đặt vé có mô hình trừu tượng gồm các thao tác:

- SearchTrip(origin, destination, date)
- SelectTrip(trip)
- EnterPassenger(passenger)
- PayBooking(booking, paymentMethod)
- CancelBooking(booking)

Hãy thực hiện:

1. Viết guard và hiệu ứng mô hình cho từng abstract action.
2. Chọn một action để ánh xạ qua API và một action để ánh xạ qua UI; giải thích lựa chọn theo mục tiêu test.
3. Xác định cách ánh xạ Trip, Passenger, Booking và PaymentMethod sang fixture hoặc dữ liệu thực tế.
4. Viết hợp đồng mapping cho PayBooking gồm precondition, concrete operation, observation và xử lý timeout.
5. Xác định ID nào cần lưu trong execution context để các action sau tiếp tục đúng booking.
6. Viết cách phân loại khi model guard không đạt, fixture không tồn tại, API timeout và trạng thái thanh toán sai.
7. Đề xuất một test kiểm tra adapter để chứng minh mapping không làm mất ý nghĩa của abstract action.
8. Tạo ma trận truy vết từ yêu cầu đến transition, abstract action, concrete operation và bằng chứng.

**Tiêu chí tự đánh giá:** Model không phụ thuộc chi tiết triển khai; mapping thực hiện đúng ý nghĩa action; dữ liệu và ID được binding chính xác; setup và observation rõ; lỗi mapping không bị báo nhầm thành lỗi sản phẩm; chuỗi test có thể tái hiện và truy vết.

Ánh xạ thao tác trừu tượng sang thao tác có thể thực thi là cầu nối để mô hình kiểm thử tác động được lên sản phẩm thật. Khi abstract action, guard, binding, concrete operation và observation có hợp đồng rõ, nhóm có thể thay đổi cách tương tác theo cấp kiểm thử mà vẫn giữ ý nghĩa nghiệp vụ, đồng thời tạo bằng chứng đáng tin cậy cho từng chuyển tiếp.

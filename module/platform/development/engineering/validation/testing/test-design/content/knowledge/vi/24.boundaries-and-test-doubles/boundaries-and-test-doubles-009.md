# Giữ khả năng thay đổi cấu trúc bên trong mà test vẫn có ý nghĩa

## Mục tiêu

Một bộ test tốt phải giúp nhóm thay đổi cách triển khai mà vẫn giữ được niềm tin rằng hành vi sản phẩm không bị sai. Nếu test phụ thuộc quá chặt vào tên hàm private, số lần gọi một collaborator nội bộ, thứ tự các bước tính toán hoặc cấu trúc object tạm, một refactor không đổi hành vi vẫn có thể làm hàng loạt test thất bại. Khi đó, nhóm phải sửa test chỉ để phản ánh cấu trúc mới và dần mất khả năng phân biệt thay đổi an toàn với lỗi thật.

Muốn test bền vững, hãy đặt trọng tâm vào hành vi quan sát được tại ranh giới có ý nghĩa: đầu vào, kết quả, trạng thái được lưu, thông điệp được phát, lỗi được trả về và các cam kết với hệ thống bên ngoài. Test double giúp cô lập dependency tại những ranh giới này, nhưng dùng sai có thể biến test thành bản sao của implementation và làm chúng luôn pass dù hành vi thực tế sai.

Trong phạm vi VALIDATION_TESTING_TEST_DESIGN, bài học này trình bày cách chọn ranh giới kiểm thử, phân biệt hành vi với chi tiết triển khai, thiết kế test seam, chọn stub/fake/mock/spy phù hợp, kiểm tra trạng thái và tương tác, bảo vệ contract của dependency, cùng ví dụ refactor mà test vẫn giữ giá trị. Mục tiêu là tạo test có assertion rõ, truy vết được đến yêu cầu và đủ ổn định để hỗ trợ thay đổi cấu trúc bên trong.

## 1. Vì sao test thường bị vỡ khi refactor?

Test có thể thất bại vì hai lý do khác nhau:

- **Regression:** hành vi quan sát được thay đổi và không còn đáp ứng yêu cầu.
- **Test brittleness:** implementation thay đổi nhưng hành vi vẫn đúng; test thất bại vì đang phụ thuộc vào chi tiết nội bộ.

Hai tình huống cần được phân biệt trước khi sửa test. Nếu mọi test fail đều được cập nhật để pass mà không xem xét assertion, nhóm có thể vô tình che một regression. Nếu mọi test fail đều bị xem là lỗi sản phẩm, chi phí refactor tăng và test trở thành rào cản thay đổi.

### 1.1. Ví dụ test phụ thuộc implementation

Giả sử một dịch vụ tính tổng đơn hàng. Phiên bản đầu tiên gọi ba hàm nội bộ:

~~~text
calculateSubtotal()
applyDiscount()
calculateShipping()
~~~

Test có thể kiểm tra rằng mỗi hàm được gọi đúng một lần và theo đúng thứ tự. Sau refactor, nhóm thay ba hàm bằng một hàm tối ưu hoặc một pipeline khác. Nếu kết quả cuối, dữ liệu lưu và sự kiện phát ra vẫn đúng, test kiểm tra thứ tự lời gọi cũ không còn thể hiện yêu cầu nghiệp vụ.

Test nên tập trung vào những điều người sử dụng hoặc hệ thống phụ thuộc thực sự quan sát được: tổng tiền đúng, ưu đãi được áp dụng theo rule, phí giao hàng đúng và không tạo giao dịch ngoài ý muốn.

### 1.2. Dấu hiệu test đang quá gắn với cấu trúc

- Test thất bại khi đổi tên hoặc tách/gộp hàm private.
- Test kiểm tra số lần gọi một helper không có cam kết bên ngoài.
- Test mock gần như mọi class trong cùng module.
- Assertion kiểm tra thứ tự gọi nội bộ thay vì kết quả hoặc side effect có ý nghĩa.
- Test yêu cầu object tạm có đúng số field hoặc đúng cấu trúc dù cấu trúc đó không phải contract.
- Một refactor nhỏ yêu cầu sửa rất nhiều fixture và expectation không liên quan đến hành vi.
- Test pass khi mock trả kết quả mong muốn, dù adapter thật không thể tạo ra kết quả đó.

Một dấu hiệu đơn lẻ chưa đủ kết luận test sai. Có những tương tác hoặc cấu trúc là một phần của contract, chẳng hạn gửi đúng một lệnh thanh toán hoặc phát event sau khi commit. Cần xác định điều gì thực sự có ý nghĩa đối với caller và hệ thống tích hợp.

## 2. Bắt đầu từ hành vi và contract

Contract mô tả điều một thành phần cam kết với bên sử dụng. Nó có thể là API công khai, interface, schema, quy tắc nghiệp vụ, sự kiện, định dạng dữ liệu hoặc quy ước lỗi.

### 2.1. Hành vi quan sát được

Một test có thể quan sát nhiều loại kết quả:

- Giá trị trả về hoặc response.
- Trạng thái được tạo, cập nhật hoặc xóa.
- Dữ liệu được ghi vào kho lưu trữ.
- Event hoặc message được phát ra.
- Request được gửi tới dịch vụ ngoài.
- Mã lỗi, loại lỗi hoặc thông báo theo contract.
- Quyền truy cập và tác động lên tài nguyên.
- Tính bất biến, chẳng hạn tổng tiền hoặc số dư.
- Tính chất thời gian, thứ tự hoặc idempotency nếu đó là yêu cầu.

Không phải mọi chi tiết đều cần được kiểm tra trong một test. Chọn đúng quan sát giúp test vừa đủ tập trung và dễ hiểu.

### 2.2. Contract khác với implementation

Ví dụ, contract của hàm calculateTotal có thể quy định tổng phải bằng subtotal cộng phí trừ ưu đãi, theo quy tắc làm tròn của currency. Contract không nhất thiết quy định hệ thống phải dùng ba hàm riêng, một vòng lặp cụ thể hay một thư viện decimal cụ thể.

Nếu implementation đổi từ một phép tính tuần tự sang một bảng quy tắc hoặc một service khác, test contract vẫn có thể giữ nguyên.

### 2.3. Đặt assertion ở đúng mức

Assertion quá yếu có thể bỏ lọt lỗi; assertion quá chi tiết có thể khóa chặt implementation. Hãy hỏi:

1. Nếu giá trị này sai, người dùng hoặc hệ thống tích hợp có nhận thấy không?
2. Yêu cầu có quy định chính xác giá trị, kiểu, thứ tự hoặc số lần xảy ra không?
3. Đây là contract công khai hay chi tiết được chọn để triển khai?
4. Có thể kiểm tra cùng cam kết bằng output hoặc trạng thái cuối rõ ràng hơn không?

Ví dụ, nếu yêu cầu quy định chỉ được tạo một giao dịch thanh toán, số lần gọi cổng thanh toán là một phần của contract. Nếu yêu cầu chỉ quy định tổng tiền cuối cùng, số lần gọi một hàm tính nội bộ thường không phải contract.

## 3. Chọn ranh giới kiểm thử có ý nghĩa

Ranh giới kiểm thử là điểm nơi một thành phần giao tiếp với thành phần khác hoặc nơi dữ liệu đi qua một contract. Ranh giới giúp xác định phạm vi test và vị trí thích hợp để thay dependency bằng test double.

### 3.1. Các loại ranh giới

- **Public API:** HTTP endpoint, RPC, command hoặc hàm public.
- **Module boundary:** interface giữa các module hoặc package.
- **Persistence boundary:** repository, database hoặc object storage.
- **Network boundary:** HTTP client, message broker hoặc external service.
- **Time boundary:** clock, scheduler, timeout hoặc ngày hết hạn.
- **Filesystem boundary:** đọc, ghi, rename hoặc xóa file.
- **Process boundary:** command line, subprocess hoặc worker.
- **UI boundary:** thao tác người dùng và nội dung hiển thị.

Ranh giới tốt thường có contract tương đối ổn định và đại diện cho thứ caller cần. Nó cũng là nơi dependency có thể được thay bằng fake, stub hoặc adapter trong test.

### 3.2. Kiểm tra một thành phần qua interface

Giả sử OrderService cần lưu đơn và gửi yêu cầu thanh toán. Có thể biểu diễn dependency bằng các interface:

~~~text
OrderRepository.save(order)
PaymentGateway.charge(request)
Clock.now()
~~~

Test cho OrderService có thể dùng repository fake, payment stub và clock cố định. Assertion tập trung vào:

- Đơn được lưu với trạng thái và tổng tiền đúng.
- Payment request có số tiền và currency đúng.
- Nếu thanh toán thất bại, trạng thái đơn tuân theo quy tắc.
- Thời điểm tạo được lấy từ clock được cung cấp.

Test không cần biết OrderService gọi một helper nội bộ bao nhiêu lần.

### 3.3. Ranh giới không nhất thiết là class hoặc service riêng

Một ranh giới có thể là function parameter, interface, module export, adapter, message schema hoặc transaction. Không cần tạo abstraction cho mọi hàm chỉ để dễ mock. Chỉ tạo seam khi có một dependency hoặc một contract đáng cô lập, thay thế hay kiểm tra.

### 3.4. Ranh giới trong kiến trúc nhiều lớp

Với kiến trúc phân lớp hoặc ports-and-adapters, có thể kiểm tra:

- Domain logic với dependency thuần hoặc fake.
- Adapter riêng với contract của database, HTTP hoặc message broker.
- API/controller qua request và response.
- Toàn luồng qua một số integration hoặc end-to-end test.

Test ở mỗi lớp trả lời một câu hỏi khác nhau. Test domain kiểm tra quy tắc; contract test kiểm tra adapter tuân theo giao kèo; end-to-end test xác nhận các phần phối hợp được trong môi trường gần thực tế.

## 4. Thiết kế test seam và dependency injection

Test seam là vị trí có thể thay đổi cách một thành phần được kết nối hoặc thực thi để test kiểm soát dependency. Dependency injection là một cách phổ biến để đưa dependency vào từ bên ngoài.

### 4.1. Constructor injection

~~~text
class InvoiceService:
    constructor(repository, taxPolicy, clock)
~~~

Test có thể truyền fake repository, tax policy cố định và clock giả. Production truyền adapter thật. Cách này làm dependency rõ ràng và tránh test phải sửa global state.

### 4.2. Function parameter

Với logic nhỏ, truyền dependency qua tham số có thể đủ:

~~~text
createExpiry(now, duration)
~~~

Thay vì đọc trực tiếp đồng hồ hệ thống bên trong, hàm nhận now làm đầu vào. Test kiểm tra chính xác thời điểm biên mà không phụ thuộc thời gian chạy.

### 4.3. Interface hoặc port

Khi cần thay adapter, định nghĩa contract nhỏ:

~~~text
interface PaymentGateway:
    charge(amount, currency, idempotencyKey)
~~~

Implementation thật gọi nhà cung cấp thanh toán; test fake hoặc stub đáp ứng interface. Contract nên mô tả kiểu dữ liệu, kết quả, lỗi, timeout và idempotency cần thiết.

### 4.4. Tránh abstraction chỉ để mock

Không cần tạo interface một-một cho mọi class nếu không có ranh giới thay thế hoặc contract hữu ích. Abstraction thừa làm code khó điều hướng và có thể che quan hệ thật. Ưu tiên dependency có tác động bên ngoài, thay đổi độc lập hoặc cần kiểm soát trong test.

### 4.5. Không dùng global mutable state làm seam chính

Thay global clock, singleton hoặc environment variable trong test có thể tạo phụ thuộc thứ tự và race condition. Nếu phải thay, luôn khôi phục trạng thái trong teardown và cô lập test. Tốt hơn là truyền dependency qua constructor hoặc tham số.

## 5. Các loại test double

Test double là đối tượng thay thế một dependency trong test. Mỗi loại có mục tiêu riêng. Tên gọi đôi khi được các framework dùng khác nhau; điều quan trọng là nhóm thống nhất định nghĩa và cách sử dụng.

### 5.1. Dummy

Dummy được truyền vào để đáp ứng chữ ký nhưng test không sử dụng hành vi của nó. Ví dụ một context rỗng được truyền vào hàm mà nhánh đang kiểm tra không đọc context.

Dummy không nên được dùng khi hành vi của dependency có ảnh hưởng đến kết quả, vì nó không cung cấp bằng chứng cho contract đó.

### 5.2. Stub

Stub trả về dữ liệu hoặc lỗi được cấu hình trước. Nó giúp kiểm soát đầu vào từ dependency.

Ví dụ:

~~~text
paymentGateway.charge(...) -> Approved(transactionId="TX-1")
~~~

Hoặc:

~~~text
paymentGateway.charge(...) -> Declined(reason="insufficient_funds")
~~~

Stub phù hợp khi test cần kiểm tra cách component phản ứng với một kết quả cụ thể. Nó không tự xác minh rằng component gọi đúng dependency, trừ khi có thêm cơ chế ghi nhận tương tác.

### 5.3. Fake

Fake là implementation đơn giản nhưng có hành vi hoạt động, thường giữ dữ liệu trong bộ nhớ hoặc mô phỏng một phần dependency.

Ví dụ InMemoryOrderRepository hỗ trợ save/find và có thể kiểm tra trạng thái đơn sau khi service chạy. Fake hữu ích khi test cần nhiều thao tác liên tiếp hoặc cần kiểm tra trạng thái cuối mà không khởi động database thật.

Fake phải tuân theo contract quan trọng của implementation thật. Nếu fake không mô phỏng transaction, unique constraint hoặc isolation mà logic phụ thuộc, cần integration test với database thật.

### 5.4. Spy

Spy ghi nhận các tương tác xảy ra trong khi vẫn có thể thực hiện hành vi thật hoặc delegate tới implementation khác. Test có thể xem request đã gửi, argument hoặc số lần gọi.

Spy phù hợp khi tương tác là một phần của contract, chẳng hạn xác minh đúng một payment request được gửi. Tránh kiểm tra mọi lời gọi helper nội bộ.

### 5.5. Mock

Mock là test double có expectation về tương tác. Test định nghĩa phương thức nào phải được gọi, với argument nào và đôi khi theo thứ tự nào. Khi expectation không được đáp ứng, test thất bại.

Mock phù hợp với side effect hoặc protocol tương tác có ý nghĩa, ví dụ gửi đúng một lệnh hoàn tiền sau khi xác minh điều kiện. Mock quá sâu vào collaborator nội bộ dễ tạo test brittle.

### 5.6. Bảng so sánh

| Loại | Vai trò chính | Ví dụ sử dụng |
|---|---|---|
| Dummy | Đáp ứng tham số không được dùng | Context không liên quan tới nhánh test |
| Stub | Trả kết quả định trước | Gateway trả Approved hoặc Declined |
| Fake | Cung cấp implementation đơn giản có trạng thái | Repository in-memory |
| Spy | Ghi nhận tương tác | Kiểm tra payment request đã gửi |
| Mock | Xác minh expectation tương tác | Đảm bảo gửi một lệnh refund theo contract |

Một đối tượng có thể kết hợp đặc điểm của nhiều loại, tùy framework. Hãy mô tả vai trò trong test thay vì phụ thuộc tên class.

## 6. Chọn giữa dependency thật và test double

Không phải dependency nào cũng nên mock. Chọn dựa trên ranh giới, độ tin cậy cần có và chi phí môi trường.

### 6.1. Khi dùng dependency thật

Ưu tiên dependency thật khi:

- Thành phần nhẹ, xác định và chạy nhanh.
- Hành vi của nó là một phần quan trọng của điều đang kiểm tra.
- Fake khó mô phỏng đúng hoặc có nguy cơ che lỗi.
- Cần kiểm tra tích hợp thực như query, transaction, serialization hoặc adapter.

Ví dụ, với logic ánh xạ collection thuần, dùng list/map thật. Với repository phụ thuộc transaction hoặc query cụ thể, cần một số integration test với database tương thích production.

### 6.2. Khi dùng stub hoặc fake

Dùng test double khi dependency:

- Nằm ngoài quyền kiểm soát của test, như payment provider.
- Không ổn định, chậm hoặc tính phí khi gọi.
- Có thời gian hoặc trạng thái khó kiểm soát.
- Cần mô phỏng kết quả hiếm như timeout, decline hoặc service unavailable.
- Là ranh giới cần cô lập để kiểm tra logic của component.

### 6.3. Đừng mock mọi thứ

Mock tất cả dependency có thể khiến test chỉ xác nhận các object gọi nhau như code được viết. Nếu production wiring sai, serialization sai hoặc query database sai, test vẫn có thể pass vì mọi mock trả đúng dữ liệu được định trước.

Giữ một tập test tích hợp ở các ranh giới quan trọng để kiểm tra adapter và cấu hình thật.

### 6.4. Ma trận chọn lựa

| Tình huống | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Hàm thuần, không I/O | Dependency thật | Đơn giản và có tính xác thực cao |
| Thời gian hiện tại | Clock fake/fixed | Kiểm soát ngưỡng và tính tái lập |
| Database repository | Fake cho domain test; database thật cho integration | Mỗi loại test xác minh một contract khác nhau |
| Payment provider | Stub/mock ở unit test; sandbox/contract test riêng | Không gọi giao dịch thật trong unit test |
| Message broker | Fake publisher cho logic; broker hoặc contract test cho adapter | Kiểm tra cả logic và protocol |
| File system | Temp directory thật hoặc fake tùy hành vi | Temp directory kiểm tra semantics file thực |
| Random generator | Seed hoặc generator deterministic | Tái lập trường hợp lỗi |

## 7. Kiểm tra trạng thái và kiểm tra tương tác

Hai phong cách assertion thường được dùng là state verification và interaction verification. Chọn theo điều contract yêu cầu.

### 7.1. State verification

Kiểm tra trạng thái sau khi hành động xảy ra. Ví dụ, gọi cancelOrder rồi xác minh đơn chuyển sang Cancelled, tồn kho được hoàn lại và không còn khoản thanh toán chờ.

State verification thường bền vững vì không cần biết các bước nội bộ tạo ra trạng thái đó.

### 7.2. Interaction verification

Kiểm tra tương tác với dependency. Ví dụ, khi hoàn tiền được chấp thuận, hệ thống gửi đúng một request tới payment gateway với số tiền và idempotency key đúng.

Interaction verification cần thiết khi lời gọi có ý nghĩa độc lập, chẳng hạn gửi tiền, phát message, ghi audit hoặc không được gọi một API nhạy cảm trong trường hợp bị từ chối.

### 7.3. Khi nào kiểm tra số lần gọi?

Chỉ kiểm tra số lần gọi khi số lần là một phần của contract hoặc có tác động quan sát được:

- Không được thu tiền hai lần.
- Không được phát trùng event không idempotent.
- Chỉ gửi một email xác nhận cho một giao dịch đã commit.
- Không gọi payment provider khi validation thất bại.

Không kiểm tra số lần gọi một helper chỉ vì implementation hiện tại gọi một lần. Refactor có thể tính trước, cache hoặc chia nhỏ logic mà không đổi hành vi.

### 7.4. Khi nào kiểm tra thứ tự?

Thứ tự cần được kiểm tra nếu contract yêu cầu, ví dụ xác thực trước khi truy cập tài nguyên, commit trước khi phát event hoặc gửi request sau khi có idempotency key. Thứ tự của các hàm nội bộ không có ý nghĩa bên ngoài thường không cần assertion.

### 7.5. Kiểm tra không xảy ra tương tác

Negative interaction là hữu ích khi nó thể hiện một cam kết: không gọi gateway nếu request bị từ chối, không phát event nếu transaction rollback, không đọc dữ liệu tenant khác. Hãy kiểm tra tại ranh giới thích hợp và ghi rõ vì sao việc không gọi có ý nghĩa.

## 8. Tránh overspecification và overmocking

Overspecification là kiểm tra nhiều chi tiết hơn contract cần thiết. Overmocking là thay quá nhiều dependency bằng mock, thường khiến test phụ thuộc vào sơ đồ tương tác nội bộ.

### 8.1. Ví dụ overspecification

Test có thể yêu cầu:

- loadCustomer gọi trước loadCart.
- calculateTax được gọi đúng một lần.
- formatAddress được gọi với một object có đúng năm field.
- save được gọi trước publish dù transaction và outbox bảo đảm contract theo cách khác.

Nếu các điều này không được quy định, test đang khóa implementation. Hãy chuyển assertion sang tổng tiền, trạng thái đơn, event đã commit hoặc contract của adapter.

### 8.2. Mock nội bộ tạo test trùng implementation

Khi test mock từng collaborator của một class, test thường phải biết chính xác class phối hợp chúng như thế nào. Nếu code được tách thành hai class hoặc chuyển một phép tính vào domain object, test cần sửa dù hành vi không đổi.

Hãy mock ở ranh giới ra ngoài component đang kiểm tra. Giữ các object thuần trong cùng domain chạy thật khi có thể.

### 8.3. Assert kết quả có ý nghĩa

Thay vì chỉ kiểm tra calculator được gọi một lần, hãy ưu tiên:

~~~text
expect(order.total).toEqual(expectedTotal)
expect(order.discountApplied).toBe(true)
~~~

Nếu việc gọi calculator là contract của một adapter hoặc có chi phí/tác động cần giới hạn, assertion tương tác có thể bổ sung. Không có một quy tắc cấm mock; cần chứng minh assertion đang bảo vệ điều gì.

### 8.4. Dùng object mother hoặc builder có mục đích

Fixture builder giúp tạo dữ liệu hợp lệ mà không lặp lại cấu trúc object trong mọi test. Tuy nhiên, builder nên có default rõ, hỗ trợ override field quan trọng và không tự tạo quá nhiều trạng thái ngầm. Test cần đọc được dữ liệu quyết định kết quả.

## 9. Giữ test ổn định qua refactor

Một test bền không phải test bỏ qua mọi khác biệt. Nó là test kiểm tra đúng contract và chỉ thay đổi khi contract thay đổi.

### 9.1. Kiểm tra qua public behavior

Ưu tiên gọi API public hoặc interface của component. Đọc kết quả qua response, public state, repository boundary hoặc event contract. Tránh truy cập private field hoặc gọi private method chỉ để làm test dễ hơn.

Có thể dùng test ở mức thấp hơn cho thuật toán phức tạp, nhưng nếu test chỉ có thể hoạt động bằng cách xuyên qua encapsulation, hãy cân nhắc liệu logic đó nên được tách thành một đơn vị có contract riêng hay không.

### 9.2. Giữ assertion theo yêu cầu

Mỗi assertion quan trọng nên trả lời một điều kiện chấp nhận hoặc invariant. Nếu không liên kết được assertion với một hành vi cần bảo vệ, xem xét bỏ hoặc chuyển nó thành kiểm tra nội bộ phù hợp.

### 9.3. Không kiểm tra mọi field một cách máy móc

Kiểm tra toàn bộ object có thể hữu ích khi object đó là payload contract. Nhưng với entity giàu hành vi, so sánh toàn bộ object có thể khóa các field nội bộ như cache, version, timestamp kỹ thuật hoặc metadata không liên quan.

Chọn field có ý nghĩa theo yêu cầu và kiểm tra các field nhạy cảm hoặc bất biến riêng.

### 9.4. Test tên theo hành vi

Tên như returnsFreeShippingAtThreshold hoặc doesNotChargeWhenPaymentIsDeclined mô tả cam kết. Tên như callsHelperBAfterHelperA mô tả cách triển khai và dễ lỗi thời khi cấu trúc đổi.

### 9.5. Refactor test cùng với code có kiểm soát

Khi refactor làm test thất bại:

1. Đọc assertion thất bại và xác định điều nó đang kiểm tra.
2. So sánh hành vi trước/sau tại boundary.
3. Xác định contract có thay đổi không.
4. Nếu hành vi đúng và contract giữ nguyên, sửa test để kiểm tra contract.
5. Nếu hành vi thay đổi, điều tra regression hoặc cập nhật requirement qua quy trình phù hợp.
6. Chạy lại test liên quan và test tích hợp tại ranh giới bị tác động.

Không sửa expectation chỉ để làm pipeline xanh mà không giải thích sự khác biệt.

## 10. Ví dụ: refactor dịch vụ tính phí mà test vẫn có ý nghĩa

Giả sử yêu cầu:

- Đơn đạt ngưỡng và ở khu vực hỗ trợ được miễn phí giao hàng.
- Mã giảm giá chỉ được áp dụng khi còn hạn và khách hàng đủ điều kiện.
- Tổng thanh toán được tính theo quy tắc tiền tệ.
- Nếu lưu đơn thất bại, không được gửi yêu cầu thanh toán.

### 10.1. Test phụ thuộc cấu trúc

Một test dễ vỡ có thể mock subtotalCalculator, discountHelper, shippingHelper và roundingUtil, sau đó kiểm tra từng lời gọi và thứ tự. Nó chứng minh service đang phối hợp các mock theo kịch bản test viết ra, nhưng chưa chắc chứng minh công thức tổng hoặc adapter thật đúng.

### 10.2. Test tập trung vào contract

Sử dụng dữ liệu đầu vào, policy và repository fake để kiểm tra:

- Tổng tiền chính xác ở ngay dưới, đúng tại và ngay trên ngưỡng.
- Khu vực không hỗ trợ không được miễn phí.
- Mã hết hạn không được áp dụng.
- Đơn lưu thành công có trạng thái và tổng đúng.
- Lưu thất bại không tạo payment request.

### 10.3. Test tương tác ở boundary

Payment gateway là hệ thống bên ngoài có side effect tài chính. Có thể dùng spy/mock để xác minh request được gửi đúng một lần sau khi đơn đã được chấp nhận, với amount, currency và idempotency key chính xác.

Test không cần biết service dùng một hàm hay nhiều hàm để tính subtotal. Nếu implementation chuyển sang pricing engine khác nhưng request và trạng thái vẫn đúng, test tiếp tục có giá trị.

### 10.4. Ví dụ pseudocode

~~~text
test "does not request payment when saving the order fails":
    repository = FakeOrderRepository(saveResult = Failure)
    gateway = SpyPaymentGateway(result = Approved)
    service = OrderService(repository, gateway, fixedClock)

    result = service.placeOrder(validOrderRequest)

    assert result is Failure
    assert gateway.requests is empty
    assert repository.savedOrders is empty
~~~

Test này kiểm tra một cam kết có ý nghĩa: không thanh toán cho đơn chưa được lưu thành công. Nó không cần kiểm tra số lần gọi các helper tính giá.

### 10.5. Khi refactor

Nếu nhóm thay các helper bằng một PricingPolicy hoặc một pipeline, test vẫn gọi placeOrder và quan sát cùng kết quả. Nếu contract của payment thay đổi, test boundary liên quan mới cần cập nhật.

## 11. Ví dụ: thay database mà test domain vẫn giữ giá trị

Một service ban đầu dùng ORM trực tiếp, sau đó chuyển sang repository hoặc đổi từ database quan hệ sang một storage khác. Nếu test domain kiểm tra SQL query, tên bảng hoặc thứ tự gọi ORM, refactor sẽ làm test vỡ.

### 11.1. Phân chia test

- Domain/service test dùng fake repository để kiểm tra quy tắc và trạng thái.
- Repository integration test dùng database thật để kiểm tra mapping, query, transaction và constraint.
- Contract test xác minh repository adapter đáp ứng interface mà service sử dụng.
- Một số end-to-end test kiểm tra đường đi chính qua API và storage.

### 11.2. Ví dụ contract repository

Contract có thể quy định:

- save tạo hoặc cập nhật đúng entity theo identity.
- findById trả entity đã lưu với các field được hỗ trợ.
- Unique constraint được ánh xạ thành lỗi miền phù hợp.
- Transaction rollback không để lại dữ liệu một phần.
- Thứ tự hoặc isolation được giữ nếu nghiệp vụ phụ thuộc.

Mọi implementation repository nên chạy cùng contract test suite. Khi đổi database, domain test có thể giữ nguyên; adapter test được chạy để xác nhận mapping mới.

### 11.3. Giới hạn của fake repository

Fake có thể không mô phỏng được isolation, lock, constraint, query planner hoặc collation của database. Vì vậy, fake hỗ trợ kiểm tra logic nhưng không thay thế integration test cho các semantics đó.

## 12. Ví dụ: kiểm soát thời gian và dependency không xác định

Thời gian, random, network và filesystem thường khiến test khó tái lập nếu truy cập trực tiếp.

### 12.1. Clock seam

Thay vì gọi now() trực tiếp ở nhiều nơi, truyền clock vào component. Test có thể đặt thời điểm ngay trước, đúng tại hoặc ngay sau hạn.

~~~text
clock = FixedClock("2026-12-10T10:00:00Z")
service = CouponService(repository, clock)
~~~

Khi test chạy lại, cùng clock và input tạo kết quả xác định. Contract về hết hạn vẫn được kiểm tra qua kết quả của service.

### 12.2. Random seam

Nếu logic cần random, truyền generator hoặc seed được kiểm soát. Test có thể kiểm tra miền, tính duy nhất hoặc phân phối ở mức phù hợp. Không assert một chuỗi kết quả ngẫu nhiên cụ thể nếu contract không quy định seed đó.

### 12.3. Network seam

Stub response cho timeout, lỗi 5xx, decline hoặc response không hợp lệ. Contract test hoặc sandbox test xác minh adapter thật xử lý protocol, authentication, serialization và retry theo cam kết.

### 12.4. Filesystem seam

Với thao tác file, temporary directory thật thường đơn giản và đáng tin hơn một mock giả lập mọi semantics của filesystem. Dùng fake khi cần mô phỏng lỗi hiếm hoặc khi interface file storage đã được xác định rõ.

## 13. Contract test cho test double và adapter

Test double có ích khi nó phản ánh đúng contract. Nếu fake và mock có hành vi tùy tiện, unit test có thể pass trong khi implementation thật vi phạm giao kèo.

### 13.1. Chia sẻ contract test

Có thể viết một bộ test chung cho interface repository hoặc gateway, sau đó chạy với:

- Fake dùng trong unit test.
- Adapter thật dùng trong integration test.
- Stub server hoặc sandbox dùng trong contract test.

Không phải contract nào cũng có thể chạy giống hệt trên mọi implementation. Khi có khác biệt có chủ đích, tách test hoặc ghi rõ capability.

### 13.2. Ví dụ contract cho PaymentGateway

- Request chứa amount dương, currency được hỗ trợ và idempotency key.
- Approved trả transaction reference.
- Declined không được biểu diễn thành Approved.
- Timeout có trạng thái không chắc chắn được xử lý theo policy, tránh charge lặp.
- Retry dùng cùng idempotency key nếu contract yêu cầu.
- Response không hợp lệ được ánh xạ thành lỗi tích hợp, không tạo thành thành công giả.

Stub có thể mô phỏng các kết quả này; adapter thật cần test với server giả lập hoặc sandbox để xác minh HTTP, serialization và authentication.

### 13.3. Không để fake thành nguồn sự thật thứ hai

Fake cần đơn giản và bám contract. Nếu fake có quá nhiều nhánh và quy tắc giống production, nó có thể chứa bug riêng hoặc lặp lại cùng implementation. Giữ fake nhỏ, có contract test và dùng integration test cho các semantics khó mô phỏng.

## 14. Kiểm tra lỗi và side effect qua boundary

Lỗi thường bộc lộ rõ ở ranh giới. Test cần xác định component chịu trách nhiệm xử lý, trạng thái sau lỗi và hành động nào được phép xảy ra.

### 14.1. Phân loại lỗi

- Lỗi validation trước khi gọi dependency.
- Lỗi domain như không đủ tồn kho hoặc không đủ quyền.
- Lỗi tích hợp như timeout, connection reset hoặc response sai schema.
- Lỗi persistence như constraint violation hoặc transaction failure.
- Lỗi không dự kiến cần được ghi nhận và chuyển thành kết quả an toàn.

### 14.2. Kiểm tra trạng thái sau lỗi

Với từng lỗi, xác minh:

- Tài nguyên có được tạo hoặc cập nhật không?
- Transaction có rollback không?
- Event có được phát không?
- Payment hoặc email có được gửi không?
- Retry có thể tạo side effect trùng không?
- Người gọi nhận mã lỗi phù hợp không?
- Log hoặc audit có đủ thông tin nhưng không lộ dữ liệu nhạy cảm không?

### 14.3. Kiểm tra thứ tự ở boundary khi cần

Nếu yêu cầu là commit dữ liệu trước khi phát event, test cần quan sát thứ tự có ý nghĩa đó. Nếu hệ thống dùng transactional outbox, assertion có thể kiểm tra record outbox được commit cùng transaction thay vì mock thứ tự gọi nội bộ.

## 15. Test asynchronous và message-driven component

Với event, queue và background worker, kiểm tra đúng contract message và kết quả cuối. Tránh phụ thuộc vào thời gian sleep hoặc thứ tự nội bộ không được bảo đảm.

### 15.1. Kiểm tra message

Assertion có thể kiểm tra:

- Event type và schema version.
- Aggregate/entity ID.
- Các field nghiệp vụ cần thiết.
- Correlation ID hoặc causation ID nếu contract yêu cầu.
- Idempotency hoặc deduplication key.
- Event chỉ được phát khi điều kiện thành công.

### 15.2. Kiểm tra eventual consistency

Nếu cập nhật được xử lý bất đồng bộ, dùng polling có deadline hoặc await condition. Không dùng sleep cố định dài vì có thể chậm và flaky. Xác định trạng thái cuối và thời gian tối đa theo yêu cầu.

### 15.3. Không khóa test vào số worker

Nếu contract không yêu cầu một worker cụ thể, không assert số lần một handler nội bộ được schedule. Hãy kiểm tra event được xử lý đúng, trạng thái cuối chính xác và không có side effect trùng.

### 15.4. Retry và duplicate delivery

Nếu message broker có thể giao lặp, test cần xác minh consumer idempotent hoặc xử lý duplicate theo policy. Đây là contract quan trọng, nên kiểm tra số side effect cuối cùng thay vì chỉ kiểm tra handler được gọi một lần trong một process.

## 16. Traceability: liên kết test với hành vi và ranh giới

Test bền vẫn cần truy vết rõ. Truy vết giúp biết vì sao test tồn tại và khi contract thay đổi, test nào cần review.

### 16.1. Thông tin nên có

- Requirement hoặc business rule ID.
- Component và public contract được kiểm tra.
- Ranh giới và dependency liên quan.
- Scenario, điều kiện và dữ liệu.
- Expected result hoặc invariant.
- Side effect cần có hoặc không được phép xảy ra.
- Test double được sử dụng và lý do chọn.
- Contract test hoặc integration test bổ sung.
- Bằng chứng và kết quả thực thi.

### 16.2. Ví dụ traceability

| Requirement | Boundary | Test | Double | Expected behavior |
|---|---|---|---|---|
| ORD-12: không thanh toán khi lưu đơn thất bại | Repository / PaymentGateway | doesNotRequestPaymentWhenSaveFails | Fake repository, spy gateway | Không có payment request; không lưu đơn |
| PAY-08: không charge lặp khi retry | PaymentGateway | reusesIdempotencyKeyOnRetry | Stub gateway | Cùng key; chỉ một charge có hiệu lực |
| AUTH-04: chỉ chủ sở hữu hoặc support cùng tenant được xem đơn | API / authorization policy | deniesUserFromAnotherTenant | Fake identity provider | Từ chối và không lộ dữ liệu |
| EXP-03: coupon hết hạn không được áp dụng | Clock / CouponRepository | rejectsCouponAtExpiryBoundary | Fixed clock, fake repository | Không giảm tổng sau thời điểm hết hạn |

Bảng là ví dụ minh họa. ID và contract thật cần lấy từ yêu cầu của dự án.

### 16.3. Test double cũng cần truy vết

Ghi lý do dùng double: kiểm soát thời gian, mô phỏng lỗi hiếm, cô lập nhà cung cấp ngoài hay xác minh side effect. Nếu không có lý do rõ, xem xét dùng dependency thật hoặc fake đơn giản hơn.

## 17. Khi nào cần test ở nhiều cấp độ?

Không có một cấp test duy nhất có thể chứng minh mọi thứ. Cân bằng test theo chi phí và rủi ro.

### 17.1. Unit test

Kiểm tra logic nhỏ qua public function hoặc interface, thường dùng dependency nhẹ hoặc fake. Phù hợp với phân lớp, giá trị biên, bảng quyết định và invariant.

### 17.2. Component/service test

Kiểm tra một component cùng các collaborator trong phạm vi hợp lý. Có thể thay các dependency ngoài bằng test double và kiểm tra trạng thái cùng tương tác ở boundary.

### 17.3. Contract test

Kiểm tra hai phía hiểu cùng schema, protocol và semantics. Hữu ích khi adapter hoặc service có thể thay đổi độc lập.

### 17.4. Integration test

Kiểm tra database, broker, filesystem hoặc adapter thật. Dùng để phát hiện khác biệt mà fake không thể mô phỏng.

### 17.5. End-to-end test

Kiểm tra một số hành trình quan trọng qua nhiều boundary. Chi phí cao hơn và khó chẩn đoán hơn, vì vậy chọn theo rủi ro thay vì nhân bản mọi scenario.

## 18. Các anti-pattern cần tránh

| Anti-pattern | Vấn đề | Hướng điều chỉnh |
|---|---|---|
| Test private method trực tiếp | Khóa cấu trúc nội bộ | Kiểm tra public behavior hoặc tách contract có ý nghĩa |
| Mock mọi collaborator | Test chỉ xác nhận mock phối hợp như implementation | Giữ domain object thật; mock ở boundary ngoài |
| Assert mọi lời gọi và thứ tự | Refactor không đổi hành vi vẫn làm test vỡ | Chỉ kiểm tra interaction thuộc contract |
| Fake không tuân contract | Unit test pass nhưng adapter thật sai | Chạy contract test trên fake và adapter |
| Dùng mock thay database cho mọi mục tiêu | Bỏ sót query, transaction và constraint | Bổ sung integration test với database thật |
| Dùng sleep cố định | Test chậm và flaky | Await condition với deadline |
| Thay global state mà không khôi phục | Test phụ thuộc thứ tự | Dependency injection và cleanup |
| Assert toàn bộ object kỹ thuật | Khóa field nội bộ không liên quan | So sánh field có ý nghĩa theo contract |
| Cập nhật expectation để test pass | Có thể che regression | So sánh hành vi với requirement trước khi sửa |
| Chỉ test happy path qua fake | Bỏ sót timeout, decline và lỗi tích hợp | Tạo stub scenario và integration test |
| Dùng fake phức tạp như production | Tạo implementation thứ hai khó tin cậy | Giữ fake nhỏ và kiểm tra contract |

## 19. Quy trình thiết kế test bền vững trước thay đổi cấu trúc

1. **Đọc yêu cầu:** xác định hành vi, dữ liệu, điều kiện, kết quả và ngoại lệ.
2. **Xác định contract:** chọn public API, module interface, schema, event hoặc persistence boundary.
3. **Liệt kê quan sát:** output, state, error, event và side effect có ý nghĩa.
4. **Phân loại dependency:** thuần, deterministic, external, stateful, time-based hoặc asynchronous.
5. **Chọn seam:** constructor, function parameter, port/adapter hoặc test fixture.
6. **Chọn dependency thật hay double:** dùng đúng loại dummy, stub, fake, spy hoặc mock theo mục tiêu.
7. **Thiết kế assertion:** state verification cho kết quả; interaction verification cho contract tương tác.
8. **Bổ sung test tại boundary:** contract và integration test cho semantics mà double không chứng minh được.
9. **Gắn truy vết:** liên kết requirement, risk, test, boundary và expected behavior.
10. **Thử thay đổi cấu trúc:** refactor một collaborator hoặc thay adapter trong khi giữ contract để đánh giá test có còn phù hợp.
11. **Phân tích test fail:** phân biệt regression với test brittleness; không sửa expectation khi chưa xác minh.
12. **Duy trì:** cập nhật test khi contract thay đổi, giữ test khi chỉ implementation thay đổi.

## 20. Checklist trước khi chốt test suite

- [ ] Test được viết từ requirement, business rule hoặc contract xác định.
- [ ] Ranh giới kiểm thử đại diện cho hành vi caller hoặc hệ thống tích hợp cần.
- [ ] Assertion tập trung vào output, state, error hoặc side effect có ý nghĩa.
- [ ] Test không phụ thuộc private method hoặc cấu trúc tạm không thuộc contract.
- [ ] Mỗi test double có mục đích rõ và được chọn đúng vai trò.
- [ ] Fake được giữ đơn giản và có contract test khi cần.
- [ ] Mock/spy chỉ xác minh tương tác có ý nghĩa bên ngoài component.
- [ ] Số lần gọi và thứ tự chỉ được assert khi contract yêu cầu.
- [ ] Dependency có semantics quan trọng được kiểm tra bằng integration hoặc contract test.
- [ ] Clock, random, network và filesystem được kiểm soát để test tái lập.
- [ ] Lỗi và side effect được kiểm tra cả ở nhánh từ chối và nhánh thành công.
- [ ] Test asynchronous dùng điều kiện chờ và deadline xác định.
- [ ] Fixture dễ đọc, không che dữ liệu quyết định kết quả.
- [ ] Test có thể truy vết đến requirement, boundary và expected behavior.
- [ ] Khi refactor, nhóm có quy trình phân biệt regression với test brittle.
- [ ] Contract test được chạy cho adapter hoặc implementation có thể thay thế.
- [ ] Test suite có đủ bằng chứng ở unit, component, contract và integration theo rủi ro.

Test có ý nghĩa khi nó bảo vệ một cam kết có thể quan sát và truy vết được. Hãy đặt test tại ranh giới phù hợp, dùng test double để kiểm soát dependency cần thiết và giữ các assertion gắn với hành vi. Khi implementation đổi cách tổ chức nhưng contract không đổi, test nên tiếp tục xác nhận cùng một kết quả. Khi contract thay đổi, test cần thay đổi có chủ đích để phản ánh yêu cầu mới. Cách thiết kế này giúp bộ test hỗ trợ refactor, phát hiện regression và duy trì niềm tin vào chất lượng mà không khóa nhóm vào một cấu trúc code cụ thể.

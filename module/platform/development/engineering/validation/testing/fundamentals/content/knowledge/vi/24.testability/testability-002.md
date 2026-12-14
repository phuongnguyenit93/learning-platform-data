# Khả năng kiểm soát đầu vào, thời gian và trạng thái

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích khả năng kiểm thử (testability) và vai trò của khả năng kiểm soát (controllability) trong việc tạo ra các tình huống cần kiểm tra.
2. Xác định những yếu tố khó kiểm soát như đầu vào, thời gian, trạng thái, dữ liệu ngẫu nhiên, phụ thuộc và tác vụ bất đồng bộ.
3. Thiết kế điểm điều khiển qua tham số, dependency injection, clock abstraction, seed ngẫu nhiên và cơ chế chuẩn bị trạng thái.
4. Phân biệt điều khiển test hợp lệ với việc sửa hành vi sản phẩm để làm test dễ PASS.
5. Tạo test có thể tái lập, chạy độc lập và kiểm tra được các trạng thái hiếm hoặc khó xảy ra.
6. Chọn mock, stub, fake, simulator hoặc dịch vụ thật theo mục tiêu và rủi ro.
7. Đánh giá tác động của khả năng kiểm soát tới chất lượng test và đề xuất cải thiện thiết kế sản phẩm.

## 1. Khả năng kiểm thử và khả năng kiểm soát là gì?

Một phần mềm dễ kiểm thử khi nhóm có thể thiết lập điều kiện cần thiết, thực hiện hành vi, quan sát kết quả và lặp lại phép kiểm tra một cách đáng tin cậy. Khả năng kiểm thử (testability) là đặc tính của sản phẩm và môi trường giúp việc đánh giá chất lượng trở nên hiệu quả.

Một khía cạnh quan trọng của testability là **controllability — khả năng kiểm soát**: mức độ mà người kiểm thử có thể chủ động đưa hệ thống vào trạng thái cần thiết và cung cấp đầu vào xác định.

Ví dụ, cần kiểm tra chức năng tự động khóa phiên đăng nhập sau 30 phút không hoạt động. Nếu test phải chờ đồng hồ thật chạy đủ 30 phút, việc kiểm tra rất chậm và dễ bị ảnh hưởng bởi môi trường. Nếu hệ thống cho phép sử dụng một clock abstraction có thể điều khiển trong test, người kiểm thử có thể đặt thời gian giả lập tới sát ngưỡng, vượt ngưỡng và kiểm tra kết quả trong vài mili giây.

Khả năng kiểm soát thường liên quan đến:

- **Đầu vào:** có thể cung cấp dữ liệu hợp lệ, không hợp lệ, biên và hiếm hay không?
- **Thời gian:** có thể kiểm soát clock, deadline, lịch chạy và thời điểm sự kiện không?
- **Trạng thái:** có thể tạo, quan sát và khôi phục trạng thái ban đầu không?
- **Phụ thuộc:** có thể thay thế, mô phỏng hoặc kiểm soát dịch vụ bên ngoài không?
- **Ngẫu nhiên:** có thể tái lập chuỗi random và dữ liệu sinh tự động không?
- **Tương tranh:** có thể tạo lịch thực thi hoặc điểm đồng bộ để tái hiện race condition không?

Khả năng kiểm soát đi cùng khả năng quan sát (observability). Nếu tạo được một trạng thái nhưng không biết hệ thống đang ở trạng thái nào, test vẫn khó kết luận. Một thiết kế dễ kiểm thử cần cả khả năng đưa hệ thống vào tình huống và khả năng thu thập bằng chứng về phản ứng của nó.

## 2. Khả năng kiểm soát khác gì với việc bỏ qua hành vi thật?

Mục tiêu của controllability là tạo điều kiện xác định để kiểm tra hành vi. Nó không có nghĩa cho phép test thay đổi kết quả hoặc bỏ qua quy tắc của sản phẩm.

Ví dụ:

- Hợp lệ: truyền clock giả lập vào bộ tính hạn dùng để kiểm tra ngày hết hạn.
- Hợp lệ: thay cổng gửi email bằng một fake mailbox để xác minh nội dung email được tạo.
- Hợp lệ: seed bộ sinh số ngẫu nhiên để tái hiện cùng một trường hợp.
- Không hợp lệ: thêm cờ test để bỏ qua kiểm tra quyền rồi dùng kết quả đó kết luận chức năng phân quyền đúng.
- Không hợp lệ: sửa trực tiếp trạng thái sau khi Act để assertion luôn thấy kết quả mong đợi.
- Không hợp lệ: mock chính logic đang được kiểm tra rồi chỉ xác minh mock đã được gọi.

Một test double có thể giúp cô lập phụ thuộc, nhưng nếu thay thế luôn thành phần mục tiêu thì test không còn đánh giá thành phần đó. Hãy xác định rõ phần nào là subject under test và phần nào được kiểm soát như phụ thuộc.

## 3. Kiểm soát đầu vào

Đầu vào không chỉ là tham số của một hàm. Nó có thể là request, dữ liệu lưu trữ, cấu hình, thông điệp, trạng thái người dùng hoặc tín hiệu từ một hệ thống khác.

### 3.1. Làm rõ điểm nhận đầu vào

Trước khi thiết kế test, xác định đầu vào đi vào hệ thống qua đâu:

- Tham số hàm hoặc constructor.
- HTTP API, GraphQL hoặc giao thức khác.
- Form hoặc thao tác trên giao diện.
- Message queue, webhook hoặc event.
- File, stream hoặc dữ liệu import.
- Biến môi trường, feature flag và cấu hình.
- Database, cache hoặc kho dữ liệu.

Một điểm nhận đầu vào rõ ràng giúp test gửi dữ liệu có chủ đích. Nếu logic phụ thuộc trực tiếp vào biến toàn cục, file cấu hình cố định hoặc dịch vụ singleton, việc thay đổi điều kiện test có thể khó hơn.

### 3.2. Kiểm soát đầu vào bằng tham số tường minh

Ví dụ hàm tính phí:

~~~python
def calculate_shipping_fee(distance_km, service_type, is_remote):
    base_fee = 5000
    rate = 2000 if service_type == "STANDARD" else 3500
    distance = math.ceil(distance_km)
    surcharge = 3000 if is_remote else 0
    return base_fee + rate * distance + surcharge
~~~

Hàm nhận các đầu vào cần thiết qua tham số. Test có thể kiểm soát khoảng cách, loại dịch vụ và khu vực mà không phải sửa biến toàn cục.

~~~python
def test_standard_delivery_fee_for_ten_kilometers():
    # Arrange
    distance_km = 10
    service_type = "STANDARD"
    is_remote = False
    expected_total = 25000

    # Act
    actual = calculate_shipping_fee(
        distance_km, service_type, is_remote
    )

    # Assert
    assert actual == expected_total
~~~

Expected 25.000 đồng ở đây phải xuất phát từ quy tắc đã xác nhận. Test không được sao chép tùy tiện thuật toán implementation rồi dùng chính thuật toán đó làm oracle.

### 3.3. Phân biệt đầu vào với dữ liệu môi trường

Một request có thể giống nhau nhưng kết quả khác vì:

- Locale hoặc timezone khác nhau.
- Feature flag khác nhau.
- Tài khoản có vai trò khác nhau.
- Cấu hình thuế hoặc phí khác nhau.
- Phiên bản dữ liệu tham chiếu khác nhau.

Hãy ghi lại những yếu tố này như một phần test context. Nếu chúng ảnh hưởng hành vi, cần có cách thiết lập và quan sát chúng.

### 3.4. Kiểm soát dữ liệu biên và bất thường

Thiết kế điểm điều khiển tốt giúp cung cấp:

- Giá trị nhỏ nhất và lớn nhất.
- Giá trị ngay dưới, tại và ngay trên biên.
- Chuỗi rỗng, ký tự Unicode, độ dài tối đa.
- Giá trị null hoặc trường bị thiếu.
- Số âm, số rất lớn và định dạng sai.
- Tổ hợp trường xung đột hoặc phụ thuộc lẫn nhau.

Không phải mọi đầu vào bất thường đều hợp lệ với mọi lớp. Ví dụ, API có thể từ chối chuỗi quá dài trước khi dữ liệu đi tới tầng tính toán. Hãy chọn điểm kiểm tra theo mục tiêu và hợp đồng của thành phần.

## 4. Kiểm soát phụ thuộc bằng dependency injection

Một thành phần thường phụ thuộc vào clock, database, email sender, payment gateway, random generator hoặc API ngoài. Nếu phụ thuộc được tạo trực tiếp bên trong logic, test khó thay đổi hoặc mô phỏng chúng.

**Dependency injection (DI)** là cách cung cấp phụ thuộc từ bên ngoài cho thành phần thay vì để thành phần tự tạo hoặc truy cập một phụ thuộc toàn cục. DI giúp thay đổi implementation của phụ thuộc trong test mà không phải thay đổi logic đang kiểm tra.

### 4.1. Phụ thuộc bị ẩn

~~~python
class SubscriptionService:
    def renew(self, subscription):
        now = datetime.now()
        payment = StripeClient().charge(subscription.amount)
        if payment.success:
            subscription.renewed_at = now
        return payment
~~~

Đoạn mã trực tiếp lấy thời gian hiện tại và tạo client thanh toán. Test khó:

- Đặt thời gian cố định.
- Mô phỏng timeout hoặc lỗi thanh toán.
- Xác minh cách xử lý phản hồi cụ thể.
- Tránh gọi dịch vụ bên ngoài ngoài ý muốn.

### 4.2. Tiêm phụ thuộc rõ ràng

~~~python
class SubscriptionService:
    def __init__(self, clock, payment_gateway):
        self.clock = clock
        self.payment_gateway = payment_gateway

    def renew(self, subscription):
        now = self.clock.now()
        payment = self.payment_gateway.charge(subscription.amount)
        if payment.success:
            subscription.renewed_at = now
        return payment
~~~

Trong production, có thể tiêm system clock và payment gateway thật. Trong test, có thể tiêm fake clock và fake gateway. Logic renew vẫn là logic cần kiểm tra.

### 4.3. Chọn mức thay thế phù hợp

| Cách thay thế | Mục đích | Ví dụ |
| --- | --- | --- |
| Stub | Trả về kết quả định trước | Payment gateway trả success=True. |
| Mock | Ghi nhận tương tác để kiểm tra lời gọi | Xác minh gateway nhận đúng amount và idempotency key. |
| Fake | Implementation đơn giản nhưng hoạt động được | In-memory repository thay database trong unit test. |
| Simulator | Mô phỏng hành vi hoặc điều kiện của phụ thuộc | Payment sandbox simulator tạo timeout hoặc decline. |
| Dịch vụ thật | Kiểm tra tích hợp thực tế | Gọi sandbox payment provider trong integration test. |

Không dùng mock ở mọi cấp độ. Unit test có thể cần fake hoặc mock để cô lập logic; integration test cần kiểm tra tương tác thật giữa các thành phần; end-to-end test cần xác minh hành trình qua môi trường gần thực tế.

### 4.4. Tránh mock chính đối tượng đang kiểm tra

Nếu test thay thế phương thức renew bằng mock rồi xác minh renew được gọi, test không chứng minh logic gia hạn hoạt động. Chỉ thay thế các phụ thuộc bên ngoài subject under test, trừ khi mục tiêu là kiểm tra cách điều phối ở một lớp khác.

## 5. Kiểm soát thời gian

Thời gian là nguồn gây khó tái lập phổ biến. Hành vi có thể phụ thuộc ngày hiện tại, thời hạn, giờ mở cửa, lịch chạy, timeout, token expiration hoặc thời điểm sự kiện đến.

### 5.1. Tránh gọi system clock rải rác

Nếu nhiều nơi trong ứng dụng tự gọi API đồng hồ hệ điều hành, test khó tạo cùng một thời điểm cho toàn bộ hành động. Hai lần đọc clock có thể khác nhau vài mili giây và khiến test rơi vào hai nhánh khác nhau.

Đưa clock thành một phụ thuộc có giao diện rõ:

~~~python
class SystemClock:
    def now(self):
        return datetime.now(timezone.utc)


class FakeClock:
    def __init__(self, initial_time):
        self.current_time = initial_time

    def now(self):
        return self.current_time

    def advance(self, delta):
        self.current_time += delta
~~~

Test có thể đặt thời điểm và chủ động tiến clock:

~~~python
def test_session_expires_after_thirty_minutes():
    # Arrange
    start = datetime(2026, 12, 14, 9, 0, tzinfo=timezone.utc)
    clock = FakeClock(start)
    session = SessionService(clock=clock).create_session()

    # Act
    clock.advance(timedelta(minutes=31))
    result = SessionService(clock=clock).is_valid(session.id)

    # Assert
    assert result is False
~~~

Ví dụ này giả định session service dùng cùng clock được tiêm vào. Trong triển khai thực tế, nên tạo service một lần với clock và dùng instance đó xuyên suốt test.

### 5.2. Kiểm tra thời điểm biên

Nếu phiên hết hạn sau 30 phút, cần làm rõ quy tắc:

- Hợp lệ khi thời điểm hiện tại nhỏ hơn expires_at?
- Hết hạn khi bằng đúng expires_at?
- Có grace period hay không?

Sau khi quy tắc được xác nhận, kiểm tra:

| Thời điểm | Expected nếu hết hạn tại expires_at |
| --- | --- |
| 1 giây trước expires_at | Hợp lệ |
| Đúng expires_at | Hết hạn |
| 1 giây sau expires_at | Hết hạn |

Không tự giả định dấu nhỏ hơn hay nhỏ hơn hoặc bằng. Đây là quy tắc nghiệp vụ cần oracle.

### 5.3. Wall clock và monotonic clock

- **Wall clock** biểu diễn thời gian lịch như ngày giờ UTC. Dùng cho timestamp, ngày hết hạn, lịch nghiệp vụ và ghi nhận thời điểm.
- **Monotonic clock** chỉ bảo đảm tiến về phía trước và phù hợp đo khoảng thời gian, timeout, deadline. Nó không đại diện cho ngày giờ lịch.

Không nên đo elapsed time bằng cách trừ hai wall-clock timestamp nếu đồng hồ hệ thống có thể bị chỉnh lùi hoặc nhảy tới. Với timeout, dùng monotonic clock hoặc cơ chế deadline của runtime.

### 5.4. Timezone và daylight saving time

Test ngày giờ cần xác định:

- Timestamp lưu dưới UTC hay local time.
- Múi giờ nghiệp vụ nào được áp dụng.
- Ngày bắt đầu/kết thúc có tính bao gồm hay không.
- Cách xử lý thời điểm mơ hồ hoặc không tồn tại khi chuyển daylight saving time ở khu vực có áp dụng.
- Lịch chạy dùng timezone cố định hay theo timezone người dùng.

Đừng dùng đồng hồ của máy runner làm nguồn expected nếu máy có timezone khác. Ghi rõ timezone và dùng thời điểm có offset.

### 5.5. Test timeout mà không phải chờ thật lâu

Nếu logic dùng clock abstraction, có thể điều khiển thời gian giả lập. Tuy nhiên, timeout mạng hoặc timeout của runtime có thể phụ thuộc clock nội bộ không thể thay thế bằng fake clock. Với các trường hợp này, dùng dependency simulator hoặc cấu hình timeout nhỏ trong môi trường test nếu hợp đồng cho phép.

Không rút ngắn timeout của sản phẩm trong test rồi kết luận sản phẩm đáp ứng SLA production. Phải phân biệt timeout được thay đổi để kiểm tra đường lỗi và timeout thực tế cần đo.

## 6. Kiểm soát dữ liệu ngẫu nhiên

Randomness xuất hiện trong mã tạo ID, token, phân bổ, thuật toán chọn mẫu, mô phỏng hoặc kiểm thử property-based. Nếu không kiểm soát, lỗi khó tái hiện.

### 6.1. Seed cho bộ sinh số ngẫu nhiên

~~~python
import random

def test_randomized_allocation_is_repeatable():
    # Arrange
    rng = random.Random(4815)

    # Act
    allocation = allocate_items([10, 20, 30], rng=rng)

    # Assert
    assert sum(allocation) == 60
~~~

Dùng một instance random riêng giúp test không làm thay đổi trạng thái random toàn cục. Khi test FAIL, ghi seed và dữ liệu đầu vào để tái hiện.

### 6.2. Seed không thay thế assertion có ý nghĩa

Seed cố định làm chuỗi random có thể tái lập, nhưng test vẫn cần kiểm tra thuộc tính đúng. Nếu test chỉ so sánh kết quả với một chuỗi hard-code mà không có oracle, seed không tự chứng minh thuật toán đúng.

Với property-based testing, nên lưu seed, ví dụ sinh dữ liệu và trường hợp đã thu nhỏ khi tìm thấy lỗi. Điều này giúp tái hiện mà không phải giữ toàn bộ hàng nghìn đầu vào đã thử.

### 6.3. Kiểm soát UUID và ID sinh tự động

Nếu mục tiêu là kiểm tra logic gắn ID, có thể tiêm ID generator:

~~~python
class FixedIdGenerator:
    def __init__(self, value):
        self.value = value

    def new_id(self):
        return self.value
~~~

Nếu mục tiêu là kiểm tra tính duy nhất hoặc khả năng chống va chạm, không dùng một generator luôn trả cùng ID làm phụ thuộc duy nhất. Khi đó cần test generator thật hoặc mô phỏng xác suất/va chạm có chủ đích.

## 7. Kiểm soát trạng thái ban đầu và trạng thái chuyển tiếp

Nhiều defect chỉ xuất hiện khi hệ thống ở một trạng thái cụ thể: tài khoản bị khóa, đơn đã thanh toán, tồn kho thấp, token hết hạn hoặc phiên đã bị thu hồi.

### 7.1. Tạo trạng thái qua giao diện công khai

Ưu tiên tạo trạng thái qua API, command hoặc quy trình setup được hỗ trợ. Cách này giúp test đi qua các bất biến và validation của hệ thống.

Ví dụ, để kiểm tra hủy đơn:

1. Tạo đơn ở trạng thái PENDING_PAYMENT.
2. Xác minh đơn được tạo đúng.
3. Gọi hành động hủy.
4. Xác minh trạng thái CANCELLED và các side effect liên quan.

Nếu mục tiêu là kiểm tra chuyển từ PAID sang CANCELLED, phải tạo trạng thái PAID theo một cách hợp lệ hoặc dùng fixture đã được xác nhận.

### 7.2. Khi nào dùng fixture hoặc seed trạng thái?

Một số trạng thái khó tạo qua luồng công khai, ví dụ:

- Dữ liệu lịch sử rất cũ.
- Trạng thái hiếm chỉ tồn tại sau một chuỗi sự kiện dài.
- Bản ghi bị hỏng để kiểm tra xử lý dữ liệu lỗi.
- Trạng thái phục hồi sau migration.

Có thể dùng fixture, snapshot hoặc công cụ setup chuyên dụng nếu:

- Dữ liệu có nguồn gốc và phiên bản rõ.
- Setup không phá vỡ bất biến ngoài phạm vi mục tiêu.
- Người đọc biết trạng thái đã được tạo bằng cách nào.
- Test vẫn xác minh được hành vi cần kiểm tra.

Không sửa trực tiếp database để tạo trạng thái rồi kết luận toàn bộ quy trình nghiệp vụ tạo trạng thái hoạt động đúng. Nếu mục tiêu là kiểm tra quy trình chuyển trạng thái, phải thực hiện qua hành vi đó.

### 7.3. Reset và isolation

Test nên bắt đầu từ trạng thái đã biết. Có thể dùng:

- Transaction rollback trong phạm vi hỗ trợ.
- Tạo dữ liệu riêng theo test/run.
- Snapshot hoặc database/schema riêng.
- Reset fixture bằng API quản trị.
- Xóa tài nguyên thuộc namespace test sau khi chạy.

Không reset dữ liệu dùng chung trong lúc test khác đang chạy. Cleanup phải có phạm vi, owner và xác minh để tránh xóa nhầm.

## 8. Kiểm soát bất đồng bộ và thứ tự sự kiện

Hệ thống event-driven có thể xử lý message theo thời điểm và thứ tự khác nhau. Test cần kiểm soát điểm đồng bộ để tái lập các trường hợp quan trọng.

### 8.1. Chờ theo điều kiện thay vì sleep cố định

~~~python
deadline = monotonic() + 10
while monotonic() < deadline:
    status = order_repository.get_status(order_id)
    if status == "CONFIRMED":
        break
    sleep(0.1)
else:
    raise AssertionError("Order did not become CONFIRMED")
~~~

Ví dụ này chờ trạng thái trong một deadline. Thời hạn phải dựa trên yêu cầu hoặc SLO; test cần ghi lại thời gian và trạng thái cuối khi hết hạn.

### 8.2. Điều khiển lịch thực thi

Trong unit test, có thể dùng fake scheduler hoặc controllable executor để:

- Chạy callback khi test yêu cầu.
- Tạm dừng giữa hai bước.
- Phát event theo thứ tự xác định.
- Kiểm tra hành vi khi callback đến muộn.

Trong integration test, có thể dùng barrier, latch hoặc test hook để đồng bộ các worker. Tránh dùng sleep ngẫu nhiên để hy vọng race condition xảy ra.

### 8.3. Tạo race condition có chủ đích

Ví dụ hai request cùng đọc tồn kho là 1 rồi cùng đặt 1 sản phẩm. Nếu cả hai đọc trước khi một request cập nhật, có thể xảy ra bán vượt tồn.

Một test concurrency cần kiểm soát:

1. Tạo tồn kho ban đầu là 1.
2. Chuẩn bị hai request độc lập.
3. Đồng bộ để cả hai bắt đầu gần như cùng thời điểm hoặc tại một barrier đã định.
4. Cho cả hai thực hiện giữ hàng.
5. Kiểm tra chỉ một request thành công nếu quy tắc yêu cầu không bán vượt tồn.
6. Kiểm tra tồn kho và trạng thái đơn cuối cùng nhất quán.

Không dùng một test tuần tự để tuyên bố đã kiểm tra race condition. Cần xác định rõ điểm tranh chấp và cơ chế đồng bộ tạo điều kiện cạnh tranh.

## 9. Mock, stub, fake và simulator: chọn đúng ranh giới

Các test double giúp kiểm soát phụ thuộc, nhưng mỗi loại có mục đích khác nhau.

| Loại | Đặc điểm | Khi phù hợp |
| --- | --- | --- |
| Stub | Trả dữ liệu đã định trước | Kiểm tra nhánh xử lý một phản hồi cụ thể. |
| Mock | Ghi nhận lời gọi và tham số | Kiểm tra giao tiếp hoặc số lần tương tác là một phần yêu cầu. |
| Fake | Implementation đơn giản có trạng thái | Kiểm tra logic với repository hoặc queue giả lập trong unit test. |
| Simulator | Mô phỏng nhiều hành vi và lỗi của hệ thống | Kiểm tra timeout, decline, latency, mất kết nối. |
| Sandbox thật | Dịch vụ thử do nhà cung cấp cung cấp | Kiểm tra tích hợp với provider trong điều kiện được phép. |

### 9.1. Khi nào mock là quá nhiều?

Nếu test mock mọi repository, service, clock và validator rồi chỉ xác minh các mock được gọi, nó có thể không kiểm tra logic nghiệp vụ thật. Test cần giữ subject under test thật và thay thế những phụ thuộc không thuộc mục tiêu.

### 9.2. Khi nào cần integration test?

Unit test với fake repository có thể chứng minh logic chọn nhánh. Nó không chứng minh SQL, transaction, serialization hoặc cấu hình kết nối thực tế đúng. Cần integration test cho các ranh giới quan trọng.

Tương tự, mock payment gateway có thể kiểm tra cách ứng dụng phản ứng với timeout. Nó không chứng minh tích hợp sandbox thật hoạt động đúng. Chọn cấp độ test theo rủi ro cần xác minh.

## 10. Test hook và khả năng kiểm soát có giới hạn

Một số hệ thống cung cấp test hook hoặc endpoint quản trị để:

- Đặt clock của môi trường test.
- Seed trạng thái.
- Kích hoạt callback hoặc job.
- Làm giả phản hồi phụ thuộc.
- Quan sát trạng thái nội bộ phục vụ chẩn đoán.

Test hook có thể tăng controllability nhưng phải được thiết kế cẩn thận:

- Chỉ hoạt động trong môi trường và cấu hình được phép.
- Có xác thực và phân quyền.
- Không mở đường tắt vào production.
- Không cho phép người dùng bỏ qua quy tắc nghiệp vụ.
- Có log và audit.
- Có thể tắt hoặc không được triển khai ở production theo thiết kế.

Không thêm một tham số như skip_validation=true chỉ để test dễ chạy rồi dùng test đó làm bằng chứng rằng validation đúng. Nếu có test hook, cần kiểm tra cả hành vi bình thường và cơ chế bảo vệ hook.

## 11. Ví dụ hoàn chỉnh: kiểm tra hạn dùng của phiên đăng nhập

### 11.1. Quy tắc minh họa

- Phiên hợp lệ trong 30 phút kể từ thời điểm tạo.
- Phiên hết hạn tại hoặc sau expires_at.
- Một phiên đã bị thu hồi luôn không hợp lệ, kể cả khi chưa hết hạn.

### 11.2. Thiết kế thành phần có thể kiểm soát

~~~python
class SessionService:
    def __init__(self, clock, repository):
        self.clock = clock
        self.repository = repository

    def is_valid(self, session_id):
        session = self.repository.get(session_id)
        if session is None:
            return False
        if session.revoked:
            return False
        return self.clock.now() < session.expires_at
~~~

Thành phần nhận clock và repository từ bên ngoài. Test có thể kiểm soát thời điểm và trạng thái lưu trữ mà không phải chờ đồng hồ thật hoặc kết nối database thật.

### 11.3. Các trường hợp cần kiểm tra

| Test ID | Thời điểm hiện tại | Trạng thái phiên | Expected |
| --- | --- | --- | --- |
| SES-01 | Trước expires_at 1 giây | Chưa thu hồi | Hợp lệ |
| SES-02 | Đúng expires_at | Chưa thu hồi | Không hợp lệ |
| SES-03 | Sau expires_at 1 giây | Chưa thu hồi | Không hợp lệ |
| SES-04 | Trước expires_at | Đã thu hồi | Không hợp lệ |
| SES-05 | Bất kỳ | Không tìm thấy phiên | Không hợp lệ |

### 11.4. Ví dụ test có fake clock

~~~python
def test_session_is_invalid_at_expiration_time():
    # Arrange
    expires_at = datetime(
        2026, 12, 14, 10, 30, tzinfo=timezone.utc
    )
    clock = FakeClock(expires_at)
    repository = InMemorySessionRepository()
    repository.save(
        Session(
            id="SESSION-001",
            expires_at=expires_at,
            revoked=False,
        )
    )
    service = SessionService(clock, repository)

    # Act
    actual = service.is_valid("SESSION-001")

    # Assert
    assert actual is False
~~~

Test đặt clock đúng tại thời điểm hết hạn và xác minh quy tắc biên. Nó chạy nhanh, không phụ thuộc đồng hồ hệ điều hành và có thể tái lập.

## 12. Đánh giá một test có kiểm soát tốt hay không

Hãy xem xét các câu hỏi:

| Khía cạnh | Câu hỏi |
| --- | --- |
| Input | Có thể tạo đầu vào hợp lệ, không hợp lệ và biên một cách có chủ đích không? |
| Time | Có thể cố định hoặc mô phỏng thời gian khi cần không? |
| State | Có thể tạo và reset trạng thái ban đầu không? |
| Dependencies | Có thể thay thế hoặc mô phỏng phụ thuộc ngoài không? |
| Randomness | Có thể ghi seed hoặc tái lập dữ liệu sinh ra không? |
| Concurrency | Có thể tạo điểm đồng bộ và tái hiện tranh chấp không? |
| Isolation | Test có độc lập với dữ liệu và thứ tự test khác không? |
| Observability | Có thể quan sát trạng thái và bằng chứng sau Act không? |
| Safety | Cơ chế điều khiển có giới hạn và không mở đường tắt production không? |

Một test không nhất thiết phải kiểm soát mọi yếu tố. Điều quan trọng là yếu tố nào có thể ảnh hưởng expected result phải được xác định, kiểm soát hoặc ghi nhận.

## 13. Những sai lầm thường gặp

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Gọi clock hệ thống ở nhiều nơi | Test phụ thuộc thời điểm chạy | Tiêm clock và dùng UTC cho thời gian lịch. |
| Dùng sleep dài để kiểm tra timeout | Test chậm và không ổn định | Điều khiển clock hoặc dùng simulator/deadline. |
| Dùng random toàn cục không ghi seed | Lỗi khó tái hiện | Dùng generator riêng và lưu seed. |
| Phụ thuộc tạo bên trong constructor | Khó thay thế và cô lập | Dùng dependency injection hoặc factory. |
| Mock mọi thành phần | Test không kiểm tra logic tích hợp thực | Giữ subject thật, thay thế đúng ranh giới. |
| Sửa trực tiếp trạng thái sau Act | Assertion không phản ánh hành vi thật | Chuẩn bị trạng thái trước Act hoặc dùng quy trình setup rõ. |
| Tạo trạng thái không hợp lệ nhưng không ghi rõ | Test khó hiểu và có thể phá bất biến | Fixture có phiên bản và mô tả nguồn gốc. |
| Dùng test hook trong production | Tạo đường tắt hoặc rủi ro bảo mật | Giới hạn môi trường, xác thực, audit và vô hiệu hóa đúng cách. |
| Không kiểm soát dữ liệu song song | Race và kết quả ngẫu nhiên | Namespace, owner ID, barrier hoặc lock phù hợp. |
| Chỉ kiểm tra unit test với fake | Bỏ sót lỗi tích hợp thật | Bổ sung integration test ở ranh giới rủi ro. |

## 14. Checklist thiết kế khả năng kiểm soát

### Đầu vào và dữ liệu

- [ ] Điểm nhận đầu vào được xác định rõ.
- [ ] Có thể cung cấp dữ liệu biên và dữ liệu bất thường cần thiết.
- [ ] Cấu hình, vai trò và feature flag ảnh hưởng hành vi được ghi nhận.
- [ ] Dữ liệu test có phạm vi cô lập và có thể tái lập.

### Thời gian và ngẫu nhiên

- [ ] Logic thời gian dùng clock abstraction khi cần điều khiển.
- [ ] Timeout dùng monotonic clock hoặc deadline phù hợp.
- [ ] Timezone và quy tắc thời điểm biên được xác định.
- [ ] Random generator có seed hoặc cơ chế tái hiện.

### Trạng thái và phụ thuộc

- [ ] Có cách tạo trạng thái ban đầu rõ ràng.
- [ ] Có cách reset/cleanup an toàn.
- [ ] Phụ thuộc ngoài có thể được stub, fake, simulator hoặc sandbox khi phù hợp.
- [ ] Subject under test không bị mock thay thế.
- [ ] Tác vụ bất đồng bộ có điểm đồng bộ và deadline.
- [ ] Test song song không ghi đè dữ liệu dùng chung.

### Bằng chứng và an toàn

- [ ] Actual result được quan sát từ nguồn phù hợp.
- [ ] Có log/ID/trace để tái hiện.
- [ ] Test hook bị giới hạn và bảo vệ.
- [ ] Không có đường tắt làm bỏ qua validation cần kiểm tra.
- [ ] Kết luận chỉ phản ánh phạm vi đã được kiểm soát và quan sát.

## 15. Bài tập thực hành

### Bài tập 1 — Kiểm soát thời gian

Một test kiểm tra token hết hạn sau 15 phút nhưng phải chờ 15 phút thật. Hãy đề xuất thay đổi thiết kế để test chạy nhanh và tái lập.

**Gợi ý tự đối chiếu:** Đưa clock thành phụ thuộc; dùng fake clock; đặt thời điểm tạo và thời điểm hết hạn xác định; kiểm tra trước, đúng tại và sau thời điểm hết hạn. Nếu mục tiêu là kiểm tra timeout của hạ tầng thật, cần một test riêng với deadline thực tế.

### Bài tập 2 — Kiểm soát randomness

Một test property-based thỉnh thoảng tìm thấy lỗi nhưng không tái hiện được ở máy developer. Cần lưu những thông tin nào?

**Gợi ý tự đối chiếu:** Seed, phiên bản generator/framework, input đã thu nhỏ, test ID, build, cấu hình và môi trường. Dùng generator riêng để tránh trạng thái random toàn cục bị test khác làm thay đổi.

### Bài tập 3 — Chọn test double

Test kiểm tra cách SubscriptionService xử lý khi payment gateway timeout. Nên thay thế phụ thuộc bằng loại nào? Khi nào cần sandbox thật?

**Gợi ý tự đối chiếu:** Stub/mock hoặc simulator có thể tạo timeout có chủ đích cho unit/integration test. Dùng sandbox thật khi cần xác minh giao thức và tích hợp thực tế với provider; không thay thế subject under test.

### Bài tập 4 — Tạo trạng thái ban đầu

Bạn cần kiểm tra hành vi hủy đơn đã thanh toán. Có nên cập nhật trực tiếp database để đổi status thành PAID không?

**Gợi ý tự đối chiếu:** Nếu mục tiêu chỉ là logic hủy đơn và fixture PAID đã được xác nhận, có thể dùng fixture/setup chuyên dụng với nguồn gốc rõ. Nếu mục tiêu bao gồm quy trình thanh toán chuyển đơn sang PAID, phải tạo trạng thái qua hành vi thanh toán hoặc integration flow tương ứng. Không dùng cập nhật trực tiếp để tuyên bố đã kiểm tra quy trình thanh toán.

### Bài tập 5 — Tái hiện race condition

Tồn kho là 1 nhưng hai request đồng thời đều đặt thành công. Hãy mô tả cách kiểm soát test để tái hiện có chủ đích.

**Gợi ý tự đối chiếu:** Tạo dữ liệu tồn kho 1; chuẩn bị hai request riêng; dùng barrier hoặc hook đồng bộ để cả hai cùng qua điểm đọc/kiểm tra trước khi ghi; thực hiện cạnh tranh; xác minh chỉ một request được chấp nhận và trạng thái tồn kho/đơn nhất quán. Lưu trace và lịch thực thi.

## Ghi nhớ để áp dụng

Khả năng kiểm soát giúp người kiểm thử tạo đúng đầu vào, thời điểm, trạng thái và điều kiện phụ thuộc để đánh giá hành vi. Hãy làm các yếu tố ảnh hưởng kết quả trở nên tường minh qua tham số, dependency injection, clock abstraction, seed ngẫu nhiên, fixture và cơ chế đồng bộ.

Điều khiển test không được làm biến dạng hành vi cần kiểm tra. Giữ subject under test thật, thay thế phụ thuộc đúng ranh giới, xác minh trạng thái ban đầu và quan sát kết quả qua điểm phù hợp. Khi một tình huống có thể được tạo lại và kiểm tra có chủ đích, nhóm sẽ tìm được lỗi hiếm nhanh hơn và có bằng chứng đáng tin cậy hơn.

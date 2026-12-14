# Kiểm thử thành phần (unit/component testing) và ranh giới đơn vị

## 1. Vì sao cần xác định đúng ranh giới đơn vị?

Một ứng dụng bán hàng có chức năng tính tổng tiền đơn. Khi khách thêm sản phẩm, hệ thống lấy giá, áp dụng voucher, tính thuế và phí giao hàng rồi hiển thị tổng tiền. Một lập trình viên viết test cho hàm tính giảm giá, nhưng test lại khởi động cả ứng dụng, gọi API, kết nối cơ sở dữ liệu và gửi request đến dịch vụ voucher bên ngoài. Khi dịch vụ voucher chậm, test cũng chậm và lúc chạy được lúc không. Khi test fail, nhóm khó biết lỗi nằm ở công thức giảm giá, API, dữ liệu hay mạng.

Một thành viên khác tách phần tính giảm giá thành một đơn vị có đầu vào/đầu ra rõ ràng và kiểm tra nó độc lập. Các trường hợp giá trị biên, voucher hợp lệ và không hợp lệ chạy nhanh, ổn định. Sau đó, nhóm viết thêm test cho toàn bộ thành phần pricing để kiểm tra cách các quy tắc giảm giá, thuế và phí tương tác với nhau.

Hai lớp kiểm thử này trả lời hai câu hỏi khác nhau:

- **Unit testing (kiểm thử đơn vị):** một đơn vị nhỏ, có thể kiểm tra độc lập, thực hiện đúng hành vi được giao trong điều kiện xác định không?
- **Component testing (kiểm thử thành phần):** một thành phần có ranh giới rõ, gồm các phần bên trong phối hợp với nhau, đáp ứng hợp đồng và hành vi của thành phần không?

Ranh giới đơn vị không nhất thiết là một method, class hay file. Nó được xác định theo **hành vi cần kiểm tra, mức độ độc lập, trách nhiệm của mã và ranh giới kiến trúc**. Nếu không xác định rõ ranh giới, nhóm có thể viết test quá rộng, quá phụ thuộc vào implementation hoặc bỏ sót tương tác quan trọng.

Trong module **VALIDATION_TESTING_FUNDAMENTALS**, người học xây dựng nền tảng về error, defect, failure, verification, validation, cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu/môi trường, chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá coverage theo rủi ro. Bài thuộc chương **Cấp độ và phạm vi**, tập trung vào unit/component testing và cách lựa chọn ranh giới phù hợp để có bằng chứng nhanh, rõ và đáng tin cậy.

Sau bài học, bạn có thể:

- Giải thích mục tiêu và phạm vi của unit testing và component testing.
- Xác định một đơn vị kiểm thử theo hành vi, hợp đồng và ranh giới phụ thuộc.
- Phân biệt test đơn vị với test tích hợp chỉ dựa vào tên gọi hoặc số lượng thành phần.
- Dùng stub, fake, mock và spy đúng mục đích; tránh mock quá mức.
- Thiết kế test theo phân vùng tương đương, giá trị biên, bảng quyết định và trạng thái.
- Viết test dễ đọc, độc lập, lặp lại được và có assertion gắn với hành vi.
- Đánh giá coverage, test brittleness và giới hạn của unit/component test.
- Kết hợp test đơn vị và test thành phần trong chiến lược kiểm thử theo rủi ro.

## 2. Unit testing là gì?

**Unit testing** kiểm tra một đơn vị phần mềm nhỏ trong phạm vi được xác định, thường tập trung vào một hành vi hoặc trách nhiệm. Đơn vị có thể là:

- Một hàm tính toán hoặc một quy tắc nghiệp vụ.
- Một class hoặc module có trách nhiệm rõ.
- Một bộ chuyển đổi dữ liệu (mapper/parser).
- Một bộ kiểm tra điều kiện hoặc state transition.
- Một thuật toán, validator hoặc bộ xử lý độc lập.

Không có kích thước đơn vị cố định áp dụng cho mọi ngôn ngữ và kiến trúc. Một function có thể chứa quá nhiều trách nhiệm và không phải đơn vị tốt; ngược lại, một hành vi cần phối hợp một vài class nội bộ có thể vẫn được kiểm tra như một unit nếu ranh giới được xác định hợp lý.

### 2.1. Mục tiêu của unit test

Unit test hữu ích để:

1. Phát hiện lỗi logic gần nơi phát sinh, giúp khoanh vùng nhanh.
2. Kiểm tra các giá trị biên và nhánh điều kiện với chi phí thấp.
3. Làm rõ hợp đồng đầu vào/đầu ra và bất biến nghiệp vụ.
4. Bảo vệ hành vi khi refactor hoặc thay đổi implementation.
5. Cung cấp phản hồi nhanh trong lúc phát triển và trên CI.
6. Tạo ví dụ thực thi cho cách sử dụng một đơn vị.

Ví dụ, nếu hàm tính phí giao hàng nhận tổng tiền hàng và ngưỡng miễn phí, unit test có thể kiểm tra số tiền ngay dưới ngưỡng, đúng ngưỡng và ngay trên ngưỡng mà không cần tạo đơn thật.

### 2.2. Đặc điểm thường mong muốn

| Đặc điểm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Tập trung** | Kiểm tra một hành vi hoặc một nhóm hành vi liên quan | Chỉ kiểm tra quy tắc miễn phí giao hàng |
| **Nhanh** | Có thể chạy thường xuyên trong vòng phản hồi phát triển | Không khởi động dịch vụ bên ngoài |
| **Lặp lại được** | Cùng đầu vào, trạng thái và môi trường cho kết quả nhất quán | Đồng hồ và dữ liệu được kiểm soát |
| **Độc lập** | Không phụ thuộc thứ tự chạy hoặc dữ liệu của test khác | Mỗi test tự tạo dữ liệu cần thiết |
| **Có oracle rõ** | Expected result đến từ hợp đồng hoặc quy tắc đã xác nhận | Tổng tiền và phí mong đợi được tính theo chính sách |
| **Dễ chẩn đoán** | Khi fail, thông báo chỉ ra hành vi sai | Assertion nói rõ phí mong đợi và phí thực tế |

Đây là mục tiêu thiết kế, không phải định nghĩa rằng mọi unit test bắt buộc phải có một assertion hoặc chỉ được chạy trong vài mili giây. Điều quan trọng là test có phạm vi và chi phí phù hợp với mục đích.

## 3. Component testing là gì?

**Component testing** đánh giá một thành phần phần mềm trong ranh giới đã xác định, tập trung vào hành vi, giao diện và sự phối hợp của các phần bên trong thành phần đó. Một component có thể là:

- Dịch vụ pricing gồm bộ quy tắc, validator, calculator và mapper.
- Module quản lý tồn kho gồm logic giữ chỗ và cập nhật trạng thái.
- Một service có API, business logic và repository được cấu hình cho kiểm thử.
- Một thư viện xử lý file gồm parser, validator và formatter.
- Một thành phần giao diện có state và các hành vi tương tác riêng.

Trong component test, nhóm thường kiểm tra thành phần như một đơn vị có hợp đồng quan sát được. Các phần bên trong có thể chạy thật cùng nhau; phụ thuộc nằm ngoài ranh giới có thể được thay bằng test double hoặc được cung cấp bởi môi trường kiểm thử có kiểm soát.

### 3.1. Ví dụ ranh giới component

Giả sử thành phần **Order Pricing** có cấu trúc:

~~~text
Order Pricing Component
  ├── Request Validator
  ├── Membership Rule
  ├── Discount Calculator
  ├── Tax Calculator
  ├── Shipping Rule
  └── Price Response Mapper

External dependencies
  ├── Customer Profile API
  ├── Promotion Service
  └── Persistent Storage
~~~

Unit test có thể kiểm tra riêng Discount Calculator hoặc Shipping Rule. Component test có thể chạy Validator, Membership Rule, Discount Calculator, Tax Calculator, Shipping Rule và Mapper cùng nhau, rồi kiểm tra response pricing. Customer Profile API hoặc Promotion Service có thể được thay bằng stub/fake, hoặc dùng sandbox phù hợp nếu mục tiêu là kiểm tra hợp đồng tích hợp.

Ranh giới chính xác phụ thuộc kiến trúc. Nếu Promotion Service được xem là một phần của component pricing trong một hệ thống modular monolith, nhóm có thể đưa nó vào ranh giới. Nếu đó là dịch vụ bên ngoài do đội khác sở hữu, có thể cần kiểm tra qua contract/integration test riêng.

### 3.2. Component test không có một định nghĩa kích thước tuyệt đối

Một số đội dùng “component test” cho kiểm thử module/service ở mức lớn hơn unit; một số framework hoặc tài liệu dùng thuật ngữ này theo cách gần với unit test. Vì vậy, trong dự án cần ghi rõ:

- Component nào đang được kiểm tra?
- Ranh giới gồm những module nào?
- Phụ thuộc nào chạy thật, phụ thuộc nào được thay thế?
- Giao diện/hợp đồng nào được quan sát?
- Những điều gì nằm ngoài phạm vi?

**Tên test không đủ để xác định cấp độ.** Một test mang tên \`unit\` nhưng khởi động database và gọi mạng thật có thể có đặc điểm của integration test. Một test mang tên \`component\` nhưng chỉ gọi một hàm thuần có thể thực chất là unit test.

## 4. So sánh unit testing và component testing

| Tiêu chí | Unit testing | Component testing |
| --- | --- | --- |
| **Đối tượng** | Đơn vị nhỏ theo hành vi/trách nhiệm | Thành phần gồm một hoặc nhiều đơn vị phối hợp |
| **Mục tiêu** | Kiểm tra logic cục bộ và hợp đồng nhỏ | Kiểm tra hành vi/hợp đồng của thành phần |
| **Phạm vi** | Hẹp, tập trung | Rộng hơn, bao gồm tương tác nội bộ |
| **Phụ thuộc** | Thường thay thế hoặc kiểm soát collaborator bên ngoài đơn vị | Cho phép nhiều phần nội bộ chạy thật; kiểm soát phụ thuộc ngoài component |
| **Tốc độ** | Thường nhanh hơn | Có thể chậm hơn do setup và nhiều phần chạy cùng nhau |
| **Lỗi thường phát hiện** | Điều kiện sai, phép tính sai, xử lý dữ liệu sai, state transition sai | Sai phối hợp nội bộ, mapping, cấu hình, contract và luồng trong component |
| **Bằng chứng** | Kết quả của đơn vị với input/state cụ thể | Response, trạng thái và tác dụng phụ của component |
| **Giới hạn** | Không chứng minh tích hợp giữa component và hệ thống thật | Không chứng minh toàn bộ hệ thống hoặc mọi phụ thuộc production |

### 4.1. Quan hệ với integration testing

Các thuật ngữ unit, component, integration và system testing mô tả phạm vi/đối tượng kiểm thử, nhưng cách phân loại có thể khác giữa tổ chức. Một cách phân biệt thực dụng:

- **Unit test:** kiểm tra logic trong một đơn vị nhỏ.
- **Component test:** kiểm tra hành vi một thành phần với các phần nội bộ cần thiết.
- **Integration test:** kiểm tra giao tiếp và tương tác giữa các thành phần hoặc với phụ thuộc.
- **System test:** kiểm tra hệ thống tích hợp như một sản phẩm hoàn chỉnh theo yêu cầu.
- **Acceptance test:** cung cấp bằng chứng cho tiêu chí chấp nhận và mục tiêu người dùng/nghiệp vụ.

Ranh giới component và integration có thể chồng lấn. Ví dụ, nếu component pricing gọi một service promotion chạy thật qua HTTP, test có thể đồng thời kiểm tra component và một ranh giới tích hợp. Hãy mô tả chính xác mục tiêu và cấu hình thay vì tranh luận chỉ dựa trên nhãn.

## 5. Xác định ranh giới đơn vị trước khi viết test

Một ranh giới tốt nên phản ánh trách nhiệm có ý nghĩa và tạo được phép kiểm tra rõ ràng. Có thể sử dụng các câu hỏi sau:

1. **Hành vi nào đang cần kiểm tra?** Mô tả bằng động từ và kết quả quan sát được.
2. **Đầu vào và đầu ra là gì?** Có thể xác định contract mà không cần biết implementation không?
3. **Trạng thái nào ảnh hưởng kết quả?** Có cần database, clock, cache hoặc state machine không?
4. **Phụ thuộc nào nằm bên trong đơn vị?** Phần nào thuộc component và phần nào là collaborator bên ngoài?
5. **Có thể kiểm soát điều kiện không?** Dữ liệu, thời gian, random, mạng và thứ tự chạy có được cô lập?
6. **Nếu test fail, phạm vi nguyên nhân có đủ hẹp để điều tra không?**
7. **Test đang kiểm tra hành vi hay đang kiểm tra chi tiết implementation dễ thay đổi?**

### 5.1. Ví dụ ranh giới tốt và ranh giới kém

| Mục tiêu | Ranh giới kém | Ranh giới phù hợp hơn |
| --- | --- | --- |
| Tính phí giao hàng | Chạy toàn bộ ứng dụng, đăng nhập, tạo giỏ, gọi API và truy vấn DB chỉ để kiểm tra một điều kiện | Unit test hàm tính phí với input rõ; component test pricing khi cần kiểm tra tương tác quy tắc |
| Kiểm tra quyền xem đơn | Mock mọi thứ và chỉ assert hàm \`hasAccess()\` trả true | Unit test policy; component/integration test API để xác minh user context và truy cập tài nguyên |
| Kiểm tra retry thanh toán | Test một hàm tạo chuỗi log | Component test payment handler cùng transaction/idempotency store; integration test với queue/DB khi cần |
| Kiểm tra giao diện | Chỉ assert một helper format text | Component test UI kiểm tra state, event và render; E2E cho hành trình quan trọng |

### 5.2. Đơn vị nên được xác định theo hành vi, không theo số dòng

Không cần tạo test cho từng getter/setter hoặc từng method chỉ để tăng số lượng. Một test có thể kiểm tra nhiều nhánh nội bộ nếu tất cả phục vụ một hành vi có ý nghĩa. Ngược lại, một method lớn có thể cần nhiều test case vì có nhiều quy tắc và phân vùng đầu vào.

Mục tiêu là test thể hiện **hợp đồng quan sát được**. Nếu implementation được refactor nhưng hành vi không đổi, test tốt vẫn pass mà không cần sửa hàng loạt.

## 6. Cô lập phụ thuộc và test doubles

Unit/component test thường cần kiểm soát các phụ thuộc như database, network, đồng hồ, random number generator, message broker hoặc dịch vụ bên thứ ba. **Test double** là đối tượng thay thế được dùng trong test để kiểm soát hành vi của một phụ thuộc.

### 6.1. Các loại test double phổ biến

| Loại | Mục đích | Ví dụ |
| --- | --- | --- |
| **Dummy** | Giá trị được truyền vào nhưng không được sử dụng | Một context rỗng để thỏa interface trong test không gọi tới context |
| **Stub** | Trả kết quả định trước để điều khiển tình huống | Promotion API luôn trả voucher hợp lệ |
| **Fake** | Cài đặt đơn giản nhưng hoạt động thật trong phạm vi nhỏ | In-memory repository hỗ trợ lưu và truy vấn dữ liệu |
| **Mock** | Đặt kỳ vọng về tương tác và xác minh lời gọi | Xác minh payment gateway được gọi đúng một lần với amount đã tính |
| **Spy** | Ghi nhận lời gọi/tham số để kiểm tra sau | Ghi lại event đã phát ra và nội dung payload |

Các thuật ngữ có thể được dùng hơi khác giữa framework. Điều quan trọng là biết test double đang thay thế điều gì và bằng chứng nó cung cấp.

### 6.2. Ví dụ stub và fake

Một đơn vị tính phí giao hàng cần biết hạng thành viên và voucher. Trong unit test, có thể truyền dữ liệu trực tiếp hoặc dùng stub cho collaborator:

~~~python
class StubMembership:
    def get_tier(self, customer_id):
        return "Gold"

class StubPromotion:
    def get_discount(self, cart_id):
        return 10_000
~~~

Hai stub này luôn trả kết quả định trước. Chúng hữu ích để kiểm tra logic khi hạng là Gold và discount là 10.000 VND, nhưng **không** chứng minh API thành viên hoặc dịch vụ voucher thật trả dữ liệu đúng.

Một fake repository có thể giữ dữ liệu trong bộ nhớ:

~~~python
class FakeOrderRepository:
    def __init__(self):
        self.orders = {}

    def save(self, order):
        self.orders[order.id] = order

    def get(self, order_id):
        return self.orders.get(order_id)
~~~

Fake giúp kiểm tra logic component mà không cần database thật. Nhưng nó có thể không mô phỏng transaction, isolation level, unique constraint hoặc lỗi kết nối của DB thật. Khi những điều đó là rủi ro, cần integration test với DB phù hợp.

### 6.3. Khi nào dùng mock?

Mock phù hợp khi tương tác với collaborator là một phần của hợp đồng cần xác minh, ví dụ:

- Payment gateway chỉ được gọi một lần cho một giao dịch.
- Không phát thông báo khi đơn chưa được xác nhận.
- Gửi đúng idempotency key tới dịch vụ ngoài.

Không nên mock mọi lời gọi nội bộ rồi kiểm tra thứ tự method. Test có thể pass khi implementation gọi đúng chuỗi hàm nhưng kết quả nghiệp vụ sai; hoặc fail khi refactor nội bộ dù hành vi bên ngoài không đổi.

**Ưu tiên kiểm tra đầu ra và tác dụng phụ có ý nghĩa.** Chỉ kiểm tra tương tác khi số lần gọi, thứ tự hoặc tham số là một phần của hợp đồng quan trọng.

### 6.4. Over-mocking và rủi ro

Mock quá mức có thể:

- Tạo test phụ thuộc chặt vào cấu trúc class/method.
- Che lỗi mapping, serialization, transaction hoặc contract.
- Làm test phản ánh implementation thay vì hành vi.
- Khiến mock trả kết quả không thể xảy ra trong hệ thống thật.
- Tạo cảm giác an toàn giả vì tất cả collaborator đều “hoạt động đúng” theo kịch bản do test tự đặt.

Hãy dùng test double ở ranh giới cần cô lập, và giữ đủ các phần bên trong để kiểm tra hành vi thực sự của đơn vị/component.

## 7. Thiết kế unit test theo hành vi

Một test case thường có ba phần:

- **Arrange:** chuẩn bị đối tượng, trạng thái, dữ liệu và phụ thuộc.
- **Act:** thực hiện hành động cần kiểm tra.
- **Assert:** xác minh kết quả và tác dụng phụ quan trọng.

Mô hình này thường gọi là **AAA**. Một số đội dùng Given–When–Then để diễn đạt tương tự ở cấp hành vi.

### 7.1. Ví dụ: quy tắc miễn phí giao hàng

Giả sử yêu cầu minh họa:

- Khách Standard được miễn phí giao hàng khi tổng sau giảm giá từ 500.000 VND trở lên.
- Khách Gold được miễn phí khi tổng sau giảm giá từ 400.000 VND trở lên.
- Nếu không đạt ngưỡng, phí giao hàng là 30.000 VND.
- Tổng sau giảm giá không được âm; dữ liệu tiền đầu vào phải là số nguyên VND không âm.

Đây là quy tắc ví dụ, không phải chính sách chung cho mọi cửa hàng. Test oracle cần đến từ requirement đã được phê duyệt.

~~~python
def shipping_fee(tier: str, net_amount_vnd: int) -> int:
    if isinstance(net_amount_vnd, bool) or not isinstance(net_amount_vnd, int):
        raise TypeError("net_amount_vnd must be an integer")
    if net_amount_vnd < 0:
        raise ValueError("net_amount_vnd must not be negative")

    thresholds = {
        "Standard": 500_000,
        "Gold": 400_000,
    }
    if tier not in thresholds:
        raise ValueError("unsupported membership tier")

    return 0 if net_amount_vnd >= thresholds[tier] else 30_000
~~~

Unit test theo bảng dữ liệu:

~~~python
import pytest

@pytest.mark.parametrize(
    "tier,net,expected",
    [
        ("Standard", 499_999, 30_000),
        ("Standard", 500_000, 0),
        ("Standard", 500_001, 0),
        ("Gold", 399_999, 30_000),
        ("Gold", 400_000, 0),
        ("Gold", 400_001, 0),
    ],
)
def test_shipping_fee_at_threshold(tier, net, expected):
    assert shipping_fee(tier, net) == expected

def test_shipping_fee_rejects_negative_amount():
    with pytest.raises(ValueError):
        shipping_fee("Gold", -1)

def test_shipping_fee_rejects_boolean_amount():
    with pytest.raises(TypeError):
        shipping_fee("Gold", True)
~~~

Test kiểm tra các biên và kiểu dữ liệu có liên quan. Nó không kiểm tra voucher được tính đúng, membership được truy vấn đúng hoặc phí được lưu vào đơn hàng. Các hành vi đó nằm ở phạm vi khác.

### 7.2. Một test tốt có expected độc lập

Tránh tạo expected bằng cách gọi lại cùng hàm production:

~~~python
# Không hữu ích: expected và actual dùng cùng logic đang được kiểm tra
expected = shipping_fee("Gold", 400_000)
actual = shipping_fee("Gold", 400_000)
assert actual == expected
~~~

Test như vậy có thể pass ngay cả khi hàm sai. Expected nên được lấy từ requirement, bảng quyết định hoặc một oracle độc lập đã xác nhận.

### 7.3. Mỗi test nên có một lý do rõ ràng để fail

Nếu một test kiểm tra 12 hành vi không liên quan, failure có thể khó chẩn đoán. Có thể kiểm tra nhiều assertion trong cùng test khi chúng cùng chứng minh một kết quả/hợp đồng, nhưng tránh gộp nhiều tình huống độc lập chỉ để giảm số test.

Thông báo assertion nên giúp người đọc hiểu:

- Dữ liệu đầu vào là gì?
- Kết quả mong đợi là gì?
- Kết quả thực tế là gì?
- Quy tắc nào đang được kiểm tra?

## 8. Các kỹ thuật chọn test case cho đơn vị

Unit test nhanh vẫn cần thiết kế có phương pháp. Các kỹ thuật sau giúp chọn dữ liệu có giá trị:

### 8.1. Phân vùng tương đương

Chia miền đầu vào thành các nhóm được kỳ vọng có hành vi tương tự, sau đó chọn đại diện từ từng nhóm.

Ví dụ với \`net_amount_vnd\`:

| Phân vùng | Ví dụ | Kỳ vọng |
| --- | ---: | --- |
| Standard dưới ngưỡng | 450.000 | Phí 30.000 |
| Standard đạt/vượt ngưỡng | 500.000, 550.000 | Phí 0 |
| Gold dưới ngưỡng | 350.000 | Phí 30.000 |
| Gold đạt/vượt ngưỡng | 400.000, 450.000 | Phí 0 |
| Giá trị âm | -1 | Từ chối |
| Sai kiểu dữ liệu | \`None\`, \`"400000"\`, \`True\` | Từ chối theo contract |
| Hạng không hỗ trợ | \`"Silver"\` nếu chưa có trong policy | Từ chối hoặc xử lý theo quy tắc đã định |

Không nên mặc định mọi chuỗi hoặc giá trị null đều phải bị từ chối nếu hợp đồng có quy tắc chuyển đổi. Cần lấy expected từ contract.

### 8.2. Phân tích giá trị biên

Lỗi thường xuất hiện ở ranh giới điều kiện: \`>\` thay vì \`>=\`, làm tròn, lệch một đơn vị hoặc xử lý sai mốc thời gian.

Với ngưỡng Gold 400.000 VND, ba giá trị quan trọng là:

- 399.999: ngay dưới.
- 400.000: đúng mốc.
- 400.001: ngay trên.

Nên áp dụng tương tự cho thời gian, kích thước file, số lượng, giới hạn retry và capacity.

### 8.3. Bảng quyết định

Khi kết quả phụ thuộc nhiều điều kiện, dùng bảng quyết định để tránh bỏ sót tổ hợp quan trọng.

Ví dụ chính sách voucher:

| Hạng | Voucher hợp lệ? | Net đạt ngưỡng? | Kết quả |
| --- | --- | --- | --- |
| Standard | Có | Có | Miễn phí |
| Standard | Có | Không | Tính phí |
| Gold | Có | Có | Miễn phí |
| Gold | Có | Không | Tính phí |
| Bất kỳ hạng hợp lệ | Không | Theo quy tắc sau khi loại voucher | Tính theo net hợp lệ còn lại |
| Hạng không hợp lệ | Bất kỳ | Bất kỳ | Từ chối theo contract |

Bảng cần bổ sung điều kiện cụ thể nếu voucher hết hạn, bị thu hồi, áp dụng cho sản phẩm riêng hoặc có nhiều voucher kết hợp.

### 8.4. Kiểm thử chuyển trạng thái

Với một đơn hàng, unit test cho state machine hoặc transition function có thể kiểm tra:

~~~text
PENDING_PAYMENT -> PAID
PENDING_PAYMENT -> CANCELLED
PAID -> REFUND_PENDING
REFUND_PENDING -> REFUNDED
~~~

Các transition không hợp lệ cần được định nghĩa rõ. Ví dụ, nếu yêu cầu không cho chuyển \`CANCELLED -> PAID\`, test phải xác minh hệ thống từ chối callback muộn hoặc đưa vào quy trình đối soát theo chính sách. Không nên tự suy ra mọi transition chỉ từ tên trạng thái.

### 8.5. Property-based testing

Thay vì chỉ liệt kê vài input, property-based testing tạo nhiều input theo chiến lược và kiểm tra một thuộc tính tổng quát.

Ví dụ các thuộc tính có thể áp dụng cho phí:

- Phí chỉ có thể là 0 hoặc 30.000 theo chính sách.
- Với cùng hạng hợp lệ, khi net tăng qua ngưỡng thì phí không tăng.
- Không có đầu vào âm hoặc sai kiểu được chấp nhận nếu contract cấm.

Pseudocode:

~~~python
def property_fee_is_allowed(tier, net):
    fee = shipping_fee(tier, net)
    assert fee in (0, 30_000)
~~~

Đây là minh họa đơn giản. Trong thực tế cần dùng generator, giới hạn miền dữ liệu, seed và lưu lại ví dụ tối giản khi phát hiện failure. Property phải đúng với chính sách; một thuộc tính tổng quát nhưng sai nghiệp vụ sẽ tạo test sai.

## 9. Thiết kế component test theo hợp đồng thành phần

Unit test cho Shipping Rule không chứng minh toàn bộ Pricing Component phối hợp đúng. Component test nên kiểm tra contract quan sát được qua ranh giới component.

### 9.1. Ví dụ component pricing

Component nhận request gồm:

~~~json
{
  "customer_id": "cust-test-01",
  "tier": "Gold",
  "gross_amount_vnd": 410000,
  "discount_vnd": 10000
}
~~~

Giả sử component có các phần nội bộ:

1. Validate request và dữ liệu tiền.
2. Xác định ngưỡng theo hạng.
3. Tính net sau giảm giá.
4. Tính phí giao hàng.
5. Tạo response có breakdown rõ.

Component test có thể kiểm tra toàn bộ luồng nội bộ và dùng fake/stub cho nguồn dữ liệu bên ngoài. Expected response theo chính sách ví dụ:

~~~json
{
  "net_amount_vnd": 400000,
  "shipping_fee_vnd": 0,
  "total_before_shipping_vnd": 400000
}
~~~

Nếu component còn tính thuế hoặc các loại phí khác, response và oracle phải bao gồm những quy tắc đã được xác nhận tương ứng. Không nên bỏ qua một trường quan trọng chỉ vì test hiện tại không quan sát nó.

### 9.2. Component test nên kiểm tra gì?

- Contract đầu vào: trường bắt buộc, kiểu, giá trị và mã lỗi.
- Quy tắc nghiệp vụ qua nhiều phần nội bộ.
- Mapping và serialization của response.
- Trạng thái hoặc tác dụng phụ thuộc phạm vi component.
- Cách component xử lý lỗi từ dependency đã được mô phỏng.
- Logging/metric/event quan trọng nếu chúng thuộc contract vận hành.

Không nên kiểm tra mọi chi tiết nội bộ. Nếu component đổi từ ba class thành một class nhưng contract không đổi, test nên tiếp tục pass.

### 9.3. Ví dụ test component với dependency được thay thế

Pseudocode:

~~~python
def test_pricing_component_uses_verified_membership_and_discount():
    membership = StubMembership(tier="Gold")
    promotions = StubPromotion(discount_vnd=10_000)
    component = PricingComponent(
        membership=membership,
        promotions=promotions,
    )

    response = component.quote(
        customer_id="cust-test-01",
        gross_amount_vnd=410_000,
        voucher_code="VOUCHER-TEST",
    )

    assert response.net_amount_vnd == 400_000
    assert response.shipping_fee_vnd == 0
~~~

Test này kiểm tra các phần nội bộ pricing phối hợp với kết quả từ collaborator đã kiểm soát. Nó **không** chứng minh membership service thật trả đúng tier, voucher service thật xác minh đúng voucher hoặc API serialization/HTTP contract hoạt động đúng. Những ranh giới đó cần test phù hợp khác.

### 9.4. Khi nào dùng dependency thật?

Nếu rủi ro nằm ở SQL query, transaction, constraint hoặc serialization, fake in-memory có thể không đủ. Component test có thể dùng database riêng cho test, container hoặc service local để kiểm tra contract thực tế. Khi đó cần:

- Khởi tạo dữ liệu cô lập và cleanup an toàn.
- Kiểm soát phiên bản schema/migration.
- Tránh phụ thuộc thứ tự test.
- Không dùng dữ liệu production thật nếu không cần.
- Ghi rõ đây là component test có phụ thuộc thật hay integration test theo phân loại của đội.

## 10. Cấu trúc test dễ đọc và dễ bảo trì

### 10.1. Arrange – Act – Assert

~~~python
def test_gold_customer_at_free_shipping_threshold():
    # Arrange
    tier = "Gold"
    net_amount = 400_000

    # Act
    actual_fee = shipping_fee(tier, net_amount)

    # Assert
    assert actual_fee == 0
~~~

Mỗi phần có mục đích rõ. Tránh chuẩn bị quá nhiều dữ liệu không liên quan hoặc thực hiện nhiều hành động trong cùng một test khiến failure khó đọc.

### 10.2. Given – When – Then

~~~gherkin
Scenario: Gold được miễn phí tại đúng ngưỡng
  Given khách có hạng Gold hợp lệ
  And tổng tiền sau giảm giá là 400000 VND
  When hệ thống tính phí giao hàng
  Then phí giao hàng bằng 0 VND
~~~

BDD hữu ích khi muốn chia sẻ ngôn ngữ giữa nghiệp vụ, developer và QA. Không phải mọi unit test đều cần viết bằng Gherkin; chọn cách biểu đạt giúp người đọc hiểu hành vi.

### 10.3. Tên test nên mô tả hành vi

| Tên kém rõ | Tên rõ hơn |
| --- | --- |
| \`test_shipping_1\` | \`test_gold_customer_gets_free_shipping_at_threshold\` |
| \`test_invalid\` | \`test_negative_net_amount_is_rejected\` |
| \`test_payment\` | \`test_duplicate_callback_does_not_create_second_payment\` |

Tên test nên giúp người đọc biết điều kiện và kết quả mong đợi. Không cần đưa mọi chi tiết dữ liệu vào tên nếu bảng tham số đã thể hiện rõ.

## 11. Những nguyên nhân khiến unit/component test không đáng tin

### 11.1. Test phụ thuộc vào thời gian thực

Test dùng \`datetime.now()\` hoặc \`sleep(5)\` có thể fail theo thời điểm chạy, timezone hoặc tải. Nên tiêm clock hoặc dùng time provider có thể kiểm soát:

~~~python
class FixedClock:
    def now(self):
        return "2026-12-14T10:00:00Z"
~~~

Đây là pseudocode. Hãy dùng kiểu thời gian và API phù hợp của dự án, thống nhất timezone và định nghĩa mốc thời gian.

### 11.2. Test dùng dữ liệu chung hoặc phụ thuộc thứ tự

Nếu một test thay đổi dữ liệu mà test sau sử dụng, kết quả có thể phụ thuộc thứ tự. Mỗi test nên tự chuẩn bị trạng thái, cleanup và tránh dùng chung tài nguyên có thể bị thay đổi đồng thời.

### 11.3. Assertion yếu

Chỉ kiểm tra response có tồn tại hoặc status code là 200 có thể bỏ qua sai lệch quan trọng. Hãy xác minh giá trị, trạng thái, invariant và tác dụng phụ theo requirement.

### 11.4. Mock phản ánh mong muốn thay vì contract thật

Stub có thể trả tier Gold ngay cả khi API thật trả Standard. Nếu không có contract/integration test, lỗi mapping có thể lọt qua. Hãy kiểm tra ranh giới với phụ thuộc thật ở cấp phù hợp.

### 11.5. Test quá phụ thuộc implementation

Nếu test xác minh một private method cụ thể được gọi theo thứ tự, refactor nội bộ có thể làm test fail dù hành vi không đổi. Ưu tiên assertion trên contract và kết quả quan sát được.

### 11.6. Test không ổn định (flaky)

Flaky test có kết quả thay đổi khi điều kiện được cho là tương đương. Nguyên nhân có thể là:

- Race condition trong sản phẩm.
- Dữ liệu dùng chung.
- Thời gian chờ cố định.
- Phụ thuộc mạng/dịch vụ ngoài.
- Random không kiểm soát.
- Môi trường thiếu tài nguyên.
- Assertion dựa vào thứ tự không được đảm bảo.

Không tự động gắn nhãn “test lỗi” rồi bỏ qua. Một failure chỉ xuất hiện khi chạy song song có thể là defect concurrency thật. Cần lưu seed, trace, build và điều kiện thực thi để điều tra.

## 12. Đánh giá coverage của unit/component test

Coverage cho biết phạm vi mã hoặc hành vi đã được kiểm tra theo một thước đo, nhưng không trực tiếp đo chất lượng test.

### 12.1. Các thước đo code coverage

| Thước đo | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Statement/line coverage** | Dòng/câu lệnh nào đã được thực thi? | Các dòng trong hàm shipping_fee |
| **Branch coverage** | Các nhánh quyết định đã được đi qua chưa? | Nhánh miễn phí và nhánh tính phí |
| **Condition coverage** | Các điều kiện Boolean đã nhận cả true/false chưa? | \`tier == Gold\` và \`net >= threshold\` |
| **Path coverage** | Các đường đi kết hợp nào đã được kiểm tra? | Tổ hợp hạng, voucher, trạng thái và lỗi |

Path coverage đầy đủ thường không khả thi với hệ thống có nhiều nhánh và vòng lặp. Hãy chọn theo rủi ro và giới hạn kỹ thuật.

### 12.2. 100% coverage không chứng minh không còn defect

Một test có thể chạy qua mọi dòng code nhưng không assert kết quả đúng. Ví dụ, hàm tính phí được gọi với mọi nhánh nhưng test chỉ kiểm tra không phát sinh exception. Line coverage cao vẫn có thể bỏ sót sai toán tử hoặc sai giá trị.

Nên kết hợp:

- Coverage mã (statement/branch/condition).
- Coverage requirement/risk.
- Coverage dữ liệu biên và phân vùng.
- Coverage trạng thái và lỗi.
- Chất lượng oracle/assertion.
- Defect được phát hiện và rủi ro còn lại.

### 12.3. Mutation testing

Mutation testing tạo thay đổi nhỏ có chủ ý trong code để xem test có phát hiện được không. Ví dụ đổi:

~~~python
net_amount >= threshold
~~~

thành:

~~~python
net_amount > threshold
~~~

Nếu bộ test vẫn PASS, có thể chưa có ca tại đúng ngưỡng. Mutation score là tín hiệu về khả năng phát hiện thay đổi lỗi giả định, không phải chứng nhận rằng test suite hoàn hảo. Cần xem xét mutant tương đương hoặc không thể kích hoạt.

## 13. Kết hợp unit/component testing trong chiến lược kiểm thử

Một chiến lược hợp lý thường có nhiều lớp kiểm thử với mục tiêu bổ sung nhau. Unit test thường nhiều và nhanh; component test ít hơn nhưng kiểm tra hành vi của thành phần; integration/system/acceptance test kiểm tra các ranh giới và mục tiêu rộng hơn.

### 13.1. Mô hình phân tầng tham khảo

~~~text
                 Acceptance / UAT
              System / end-to-end
           Integration / contract tests
             Component tests
                Unit tests
~~~

Hình kim tự tháp là cách hình dung phổ biến, không phải tỷ lệ cứng cho mọi dự án. Một hệ thống event-driven có thể cần nhiều contract/integration test; một thư viện thuật toán có thể dựa nhiều vào unit/property-based test. Cơ cấu phụ thuộc rủi ro, kiến trúc và chi phí chẩn đoán.

### 13.2. Ví dụ phân bổ kiểm thử cho tính phí

| Rủi ro | Unit | Component | Integration / System |
| --- | --- | --- | --- |
| Sai ngưỡng miễn phí | Kiểm tra 399.999/400.000/400.001 | Pricing component tính tổng và phí | Checkout hiển thị và lưu đúng tổng |
| Voucher không hợp lệ | Kiểm tra validator | Pricing component xử lý voucher + hạng | API gọi promotion service đúng contract |
| Sai mapping tiền tệ | Kiểm tra converter | Component tạo breakdown | API, DB và hóa đơn dùng cùng đơn vị |
| Thành viên bị giả mạo | Kiểm tra policy logic | Component nhận customer context | API xác minh danh tính/role thật |

Không cần lặp lại cùng một assertion ở mọi cấp độ nếu không bổ sung bằng chứng. Nhưng nếu rủi ro nằm ở ranh giới tích hợp, unit test không thể thay thế integration test.

### 13.3. Chọn phạm vi theo rủi ro

Ưu tiên unit/component test sâu cho:

- Quy tắc tiền, thuế, quyền và điều kiện có hậu quả lớn.
- Logic có nhiều nhánh, biên hoặc trạng thái.
- Mã có lịch sử defect hoặc thường xuyên thay đổi.
- Thuật toán, parser và chuyển đổi dữ liệu.
- Thành phần có nhiều caller và tác động lan truyền.

Ưu tiên component/integration test khi:

- Hành vi phụ thuộc phối hợp giữa nhiều module.
- Transaction, serialization, schema hoặc event là rủi ro.
- Test double có thể che lỗi hợp đồng.
- Cấu hình hoặc wiring giữa các phần có thể sai.

## 14. Quy trình xây dựng một bộ unit/component test

1. **Đọc căn cứ:** requirement, acceptance criteria, API/contract, state model và risk.
2. **Chọn ranh giới:** xác định đơn vị/component, collaborator bên trong và bên ngoài.
3. **Liệt kê test condition:** hành vi bình thường, biên, lỗi, trạng thái, dữ liệu không hợp lệ.
4. **Chọn oracle:** xác định expected result từ nguồn đã xác nhận.
5. **Thiết kế fixture và test double:** cô lập thời gian, dữ liệu và phụ thuộc cần kiểm soát.
6. **Viết test rõ ràng:** AAA hoặc Given–When–Then, tên mô tả hành vi, assertion đủ mạnh.
7. **Chạy test và xem failure:** xác định lỗi sản phẩm, test, dữ liệu hay môi trường.
8. **Review và đưa vào CI:** bảo đảm test ổn định, có liên kết và thời gian chạy phù hợp.
9. **Cập nhật theo thay đổi:** khi contract, ranh giới, requirement hoặc risk đổi, xem lại test liên quan.

### 14.1. Checklist review một unit/component test

- [ ] Ranh giới và mục tiêu test được mô tả rõ.
- [ ] Expected result có nguồn oracle độc lập.
- [ ] Dữ liệu bao phủ phân vùng/biên có rủi ro.
- [ ] Test không phụ thuộc thứ tự hoặc trạng thái test khác.
- [ ] Thời gian, random, network và dependency được kiểm soát phù hợp.
- [ ] Test double không che phần hành vi đang cần kiểm tra.
- [ ] Assertion kiểm tra kết quả/tác dụng phụ có ý nghĩa.
- [ ] Tên test và failure message dễ hiểu.
- [ ] Test có thể chạy lại ổn định và được liên kết với requirement/risk.
- [ ] Giới hạn của test được hiểu; ranh giới tích hợp cần test ở cấp phù hợp.

## 15. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| Coi mỗi method là một unit bắt buộc phải có test riêng | Test vụn, trùng lặp và khó bảo trì | Chọn ranh giới theo hành vi và trách nhiệm |
| Gọi test có DB/network thật là unit test | Nhầm phạm vi, khó hiểu tốc độ và failure | Ghi rõ component/integration và dependency |
| Mock tất cả collaborator | Che lỗi tích hợp và contract | Mock ở ranh giới cần cô lập, giữ phần nội bộ thật |
| Assert chi tiết private implementation | Test dễ vỡ khi refactor | Kiểm tra hành vi và hợp đồng quan sát được |
| Expected được tính bằng cùng logic production | Test có thể lặp lại cùng defect | Dùng oracle độc lập từ requirement |
| Chỉ kiểm tra happy path | Bỏ sót biên, dữ liệu lỗi và trạng thái | Dùng phân vùng, biên, bảng quyết định và state transition |
| Coverage cao được coi là chất lượng cao | Có thể chạy code mà không kiểm tra đúng kết quả | Xem assertion, risk coverage và mutation |
| Bỏ qua flaky test bằng rerun | Có thể che race condition hoặc defect thật | Điều tra nguồn bất định và lưu bằng chứng |
| Dùng fake DB để kết luận transaction thật đúng | Fake không mô phỏng đầy đủ DB semantics | Thêm integration test với DB phù hợp |
| Cố xây test pyramid theo tỷ lệ cứng | Không phù hợp kiến trúc và rủi ro | Phân tầng theo chi phí, mục tiêu và bằng chứng |

## 16. Bài tập thực hành

### Bài 1 — Chọn ranh giới kiểm thử

Một hàm áp dụng voucher gọi trực tiếp API khách hàng, API voucher và database. Bạn sẽ xác định unit test và component test như thế nào?

**Gợi ý:** Tách quy tắc tính toán/validation thành đơn vị có đầu vào và đầu ra rõ để unit test. Component test có thể chạy validator, calculator, mapper cùng nhau và dùng stub/fake cho nguồn khách hàng/voucher. Contract/integration test riêng xác minh API và database thật.

### Bài 2 — Thiết kế giá trị biên

Gold được miễn phí vận chuyển khi net amount từ 400.000 VND. Hãy viết ba test case tại biên, gồm dữ liệu và expected result.

**Gợi ý:** 399.999 → 30.000; 400.000 → 0; 400.001 → 0. Bảo đảm đơn vị là VND và oracle đã được phê duyệt.

### Bài 3 — Chọn test double

Bạn cần kiểm tra:

1. Hàm tính phí với tier Gold.
2. Component phải gọi payment gateway đúng một lần.
3. Logic lưu đơn cần một repository đơn giản trong bộ nhớ.
4. Một test không dùng giá trị context nhưng interface bắt buộc nhận tham số đó.

**Gợi ý:** (1) stub hoặc truyền dữ liệu trực tiếp; (2) mock nếu số lần gọi là hợp đồng; (3) fake; (4) dummy. Cần xác định test đang chứng minh điều gì trước khi chọn double.

### Bài 4 — Phát hiện over-mocking

Một test mock tất cả method trong PricingComponent, sau đó assert từng method được gọi theo đúng thứ tự. Test pass nhưng khách vẫn thấy tổng tiền sai. Giải thích vì sao và đề xuất test khác.

**Gợi ý:** Test đang xác minh cấu trúc gọi hàm chứ không xác minh kết quả pricing. Nên chạy các phần nội bộ thật, dùng dữ liệu đầu vào/discount đã kiểm soát, assert breakdown và thêm component/integration test cho contract liên quan.

### Bài 5 — Phân loại test theo cấp độ

Gắn nhãn phù hợp nhất: **UNIT**, **COMPONENT**, **INTEGRATION** hoặc **SYSTEM/E2E**:

1. Test hàm parse tiền từ chuỗi theo contract.
2. Test Pricing Component gồm validator, discount, tax và shipping với fake promotion provider.
3. Test service lưu đơn với database test thật và transaction.
4. Test khách hoàn tất đặt hàng từ giao diện đến thanh toán sandbox.

**Gợi ý:** (1) UNIT; (2) COMPONENT; (3) INTEGRATION theo cách phân loại của đội; (4) SYSTEM/E2E. Ranh giới có thể khác giữa tổ chức; hãy ghi rõ cấu hình và mục tiêu.

### Bài 6 — Đánh giá coverage

Một module có 100% line coverage nhưng test chỉ kiểm tra hàm không ném exception. Bạn có thể kết luận gì? Cần bổ sung bằng chứng nào?

**Gợi ý:** Chỉ kết luận các dòng được thực thi theo công cụ đo. Chưa chứng minh expected result, branch/condition, biên, trạng thái hay rủi ro. Bổ sung assertion theo oracle, branch/condition coverage và test theo phân vùng/biên.

## 17. Ghi nhớ

**Unit testing kiểm tra hành vi của một đơn vị nhỏ; component testing kiểm tra hành vi và hợp đồng của một thành phần gồm các phần phối hợp trong ranh giới xác định.** Ranh giới không được quyết định chỉ bởi tên class, số dòng hoặc nhãn trong framework, mà bởi mục tiêu, trách nhiệm, phụ thuộc và điều cần quan sát.

Hãy chọn ranh giới đủ hẹp để test nhanh và chẩn đoán rõ, nhưng đủ thực để không mock mất chính hành vi cần kiểm tra. Dùng oracle độc lập, dữ liệu có chủ đích, test doubles đúng chỗ và coverage theo rủi ro. Unit/component test tạo nền tảng phản hồi nhanh; integration, system và acceptance test tiếp tục kiểm tra những ranh giới và mục tiêu rộng hơn.

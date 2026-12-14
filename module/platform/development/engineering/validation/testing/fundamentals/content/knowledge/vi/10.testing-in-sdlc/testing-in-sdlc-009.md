# Chu kỳ viết mã, nhận phản hồi và cải tiến thiết kế

**Chương:** Kiểm thử trong SDLC  
**Học phần:** VALIDATION_TESTING_FUNDAMENTALS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao nhóm phát triển nên tạo vòng phản hồi ngắn giữa việc viết mã, thực thi kiểm thử và cải tiến thiết kế.
2. Mô tả chu kỳ **Red–Green–Refactor** trong Test-Driven Development (TDD) và phân biệt TDD với kiểm thử sau khi viết mã.
3. Chọn mức kiểm thử phù hợp để nhận phản hồi nhanh nhưng vẫn có bằng chứng ở ranh giới tích hợp và luồng nghiệp vụ.
4. Viết một test nhỏ, có expected rõ ràng, quan sát được hành vi bên ngoài và đủ độc lập để hỗ trợ thay đổi thiết kế.
5. Dùng kết quả kiểm thử để khoanh vùng vấn đề, sửa nguyên nhân và refactor mà không làm thay đổi hành vi đã thống nhất.
6. Tích hợp vòng phản hồi vào review, continuous integration (CI) và làm việc nhóm; nhận diện các cách dùng test khiến thiết kế trở nên khó thay đổi.

## 1. Viết mã không nên là một bước dài không có phản hồi

Hãy hình dung một lập trình viên dành ba ngày xây dựng chức năng tính khuyến mãi. Đến khi hoàn tất, nhóm mới chạy bộ kiểm thử tổng thể và phát hiện hệ thống tính sai ở đúng ngưỡng áp dụng mã, đồng thời một API khác không còn tương thích. Khi ấy, nhiều thay đổi đã chồng lên nhau; khó xác định dòng thay đổi nào gây ra lỗi, và chi phí điều tra tăng lên.

Một cách làm khác là chia công việc thành các thay đổi nhỏ:

1. Làm rõ một quy tắc nghiệp vụ cụ thể.
2. Tạo một phép kiểm tra thể hiện hành vi mong đợi.
3. Chạy test và quan sát kết quả.
4. Viết lượng mã tối thiểu để đáp ứng hành vi.
5. Chạy lại test để nhận phản hồi.
6. Cải thiện cấu trúc mã khi đã có bằng chứng bảo vệ hành vi.
7. Chạy lại các kiểm thử liên quan và tích hợp thay đổi.

Mỗi vòng ngắn tạo ra thông tin mới trong khi phạm vi thay đổi còn nhỏ. Nếu test thất bại, người phát triển có ít mã mới cần xem xét hơn. Nếu test đạt, nhóm có bằng chứng rằng một hành vi cụ thể đã được đáp ứng trong điều kiện kiểm tra.

**Chu kỳ viết mã – nhận phản hồi – cải tiến thiết kế** là nhịp làm việc lặp lại: xác định hành vi, tạo kiểm tra, thực hiện thay đổi nhỏ, quan sát kết quả và cải thiện cấu trúc với sự bảo vệ của kiểm thử. Đây là cách đưa kiểm thử vào hoạt động phát triển hằng ngày thay vì chỉ xem kiểm thử là một cổng ở cuối dự án.

## 2. Vòng phản hồi ngắn gồm những gì?

Một vòng làm việc hiệu quả thường có bốn hoạt động gắn liền nhau:

| Hoạt động | Câu hỏi | Kết quả |
|---|---|---|
| Hiểu hành vi | Sản phẩm cần làm gì trong điều kiện cụ thể? | Quy tắc, ví dụ, expected và phạm vi |
| Kiểm tra | Làm sao biết hành vi đó đúng hoặc sai? | Test có thể chạy và quan sát được |
| Viết mã | Thay đổi nhỏ nhất nào làm test đạt? | Mã thực hiện hành vi |
| Cải tiến thiết kế | Có thể làm cấu trúc dễ hiểu, dễ thay đổi và dễ kiểm thử hơn không? | Mã sạch hơn, test tiếp tục bảo vệ hành vi |

~~~mermaid
flowchart TD
    A["Làm rõ một hành vi"] --> B["Viết test cho hành vi"]
    B --> C["Chạy test: RED"]
    C --> D["Viết mã tối thiểu"]
    D --> E["Chạy test: GREEN"]
    E --> F["Refactor thiết kế"]
    F --> G["Chạy lại test và kiểm tra liên quan"]
    G --> H{"Hành vi và cấu trúc đã ổn?"}
    H -- "Chưa" --> A
    H -- "Đã ổn" --> I["Commit / CI / tích hợp"]
    I --> A
~~~

Sơ đồ này mô tả một vòng điển hình theo hướng test-first. Trong công việc thực tế, nhóm có thể bắt đầu từ một defect đã được tái hiện, một tiêu chí chấp nhận mới hoặc một phần thiết kế cần làm rõ. Điều quan trọng là không để thay đổi lớn tích tụ quá lâu mà không có phản hồi.

### 2.1. Phản hồi có nhiều tầng

Không phải mọi kiểm thử đều cần chạy sau mỗi lần gõ một dòng. Chọn tầng phù hợp với tốc độ và rủi ro:

| Tầng phản hồi | Ví dụ | Thời điểm thường chạy | Giá trị |
|---|---|---|---|
| Tĩnh | Compiler, formatter, linter, type checker, review | Khi lưu mã hoặc trước commit | Phát hiện lỗi cú pháp, kiểu, quy ước và một số vấn đề cấu trúc |
| Unit | Hàm tính tiền, quy tắc quyền, bộ chuyển trạng thái | Sau thay đổi nhỏ | Phản hồi nhanh về logic cô lập |
| Component | Một module với dependency giả lập | Trong vòng phát triển | Kiểm tra hành vi của thành phần và cách nó dùng phụ thuộc |
| Integration/contract | API, DB, message broker, adapter | Sau thay đổi ảnh hưởng ranh giới | Phát hiện sai hợp đồng và tương tác |
| System/end-to-end | Hành trình người dùng xuyên hệ thống | Trước tích hợp/phát hành và theo lịch CI | Xác nhận luồng nghiệp vụ quan trọng |
| Vận hành | Smoke check, metric, cảnh báo, canary | Sau triển khai và trong production | Phát hiện vấn đề trong điều kiện thực tế |

Unit test thường là phản hồi nhanh nhất; E2E test thường tốn thời gian và phụ thuộc môi trường hơn. Vì vậy, nhóm nên có nhiều test nhỏ ở cấp thấp và một tập hợp có chọn lọc các kịch bản tích hợp/đầu-cuối rủi ro cao.

## 3. Test-Driven Development: Red – Green – Refactor

**Test-Driven Development (TDD)** là cách phát triển trong đó người viết mã tạo một test mô tả hành vi mong đợi trước, rồi viết mã để làm test đó đạt và sau đó cải thiện cấu trúc. TDD thường được mô tả bằng ba bước:

### 3.1. Red — tạo test thất bại

Viết một test nhỏ thể hiện một quy tắc chưa được thực hiện. Chạy test và xác nhận nó thất bại vì đúng lý do mong đợi.

RED có giá trị vì:

- Chứng minh test thực sự có khả năng phát hiện thiếu hành vi.
- Cho biết expected đang được kiểm tra có ý nghĩa.
- Tạo một ví dụ cụ thể để người phát triển và người phân tích cùng thảo luận.

Nếu test thất bại vì import sai, môi trường không khởi động hoặc dữ liệu chưa chuẩn bị, đó chưa phải RED hữu ích. Cần sửa lỗi thiết lập trước khi tiếp tục.

### 3.2. Green — viết mã tối thiểu để test đạt

Viết lượng mã nhỏ nhất đáp ứng hành vi vừa mô tả. Chạy lại test và xác nhận kết quả đạt.

GREEN không phải lời mời viết mã tùy tiện hoặc hard-code để vượt qua một ví dụ. Mã cần thực hiện đúng quy tắc trong phạm vi đã xác định và không phá vỡ các test liên quan đang có.

### 3.3. Refactor — cải thiện cấu trúc

Khi test đã đạt, xem xét cách tổ chức mã:

- Loại bỏ trùng lặp.
- Đặt tên biến, hàm và kiểu dữ liệu rõ ý nghĩa.
- Tách trách nhiệm và giảm phụ thuộc không cần thiết.
- Làm rõ ranh giới giữa quy tắc nghiệp vụ và hạ tầng.
- Giảm trạng thái dùng chung và side effect khó kiểm soát.

Refactor nhằm cải thiện cấu trúc **mà không đổi hành vi đã được xác nhận**. Sau mỗi thay đổi cấu trúc, chạy lại test để phát hiện regression. Nếu yêu cầu nghiệp vụ thay đổi, đó là thay đổi hành vi và cần cập nhật căn cứ/test một cách có chủ đích, không gọi nó là refactor đơn thuần.

## 4. Ví dụ TDD: quy tắc tính giảm giá

### 4.1. Làm rõ căn cứ trước khi viết test

Giả sử quy tắc đã được xác nhận:

- Mã GIAM10 áp dụng khi tiền hàng từ **200.000 đồng trở lên**.
- Mức giảm là 10% tiền hàng.
- Mức giảm tối đa là **50.000 đồng**.
- Phí giao hàng không tham gia tính giảm giá.
- Ví dụ này giả định tiền giảm được tính bằng số nguyên đồng theo quy tắc làm tròn đã thống nhất; không bàn tới thuế hoặc khuyến mãi kết hợp.

Các ví dụ kiểm tra:

| Tiền hàng | Tiền giảm mong đợi | Lý do |
|---:|---:|---|
| 199.999đ | 0đ | Ngay dưới ngưỡng |
| 200.000đ | 20.000đ | Đúng ngưỡng |
| 250.000đ | 25.000đ | Trong miền hợp lệ |
| 600.000đ | 50.000đ | Chạm giới hạn giảm tối đa |
| 800.000đ | 50.000đ | Vượt mức giảm tối đa |

### 4.2. Red — viết test trước

Ví dụ bằng Python và pytest:

~~~python
from discount import discount_for


def test_no_discount_below_minimum():
    assert discount_for(199_999) == 0


def test_discount_applies_at_minimum():
    assert discount_for(200_000) == 20_000


def test_discount_is_capped():
    assert discount_for(800_000) == 50_000
~~~

Khi module hoặc hàm chưa tồn tại, test có thể chưa chạy do lỗi import. Sau khi tạo khung tối thiểu cho module và hàm, chạy test để quan sát failure do kết quả chưa đúng. Một test tốt cần thất bại vì hành vi chưa được triển khai, không phải vì môi trường kiểm thử bị hỏng.

### 4.3. Green — triển khai hành vi tối thiểu

Một hiện thực đơn giản:

~~~python
MINIMUM_SUBTOTAL = 200_000
DISCOUNT_RATE_PERCENT = 10
MAX_DISCOUNT = 50_000


def discount_for(subtotal: int) -> int:
    if subtotal < 0:
        raise ValueError("subtotal must not be negative")

    if subtotal < MINIMUM_SUBTOTAL:
        return 0

    discount = subtotal * DISCOUNT_RATE_PERCENT // 100
    return min(discount, MAX_DISCOUNT)
~~~

Sau khi chạy lại, ba test trên phải đạt. Có thể bổ sung test cho đầu vào âm, kiểu dữ liệu không hợp lệ và các quy tắc khác nếu chúng thuộc căn cứ đã thống nhất.

### 4.4. Refactor — cải thiện mà vẫn giữ hành vi

Khi logic phát triển, có thể tách việc xác định điều kiện áp dụng khỏi tính số tiền giảm, hoặc gom quy tắc khuyến mãi thành một đối tượng có trách nhiệm rõ. Không cần tạo abstraction chỉ để làm mã trông phức tạp hơn.

Ví dụ, nếu nhiều loại mã dùng cùng quy tắc giới hạn, nhóm có thể trích một hàm tính giảm tối đa. Sau refactor, các test biên và test giới hạn vẫn phải đạt. Nếu test thất bại, hãy xem lại thay đổi cấu trúc trước khi sửa expected.

### 4.5. Vì sao ví dụ này có phản hồi tốt?

- Test đúng ngưỡng sẽ thất bại nếu dùng toán tử lớn hơn thay vì lớn hơn hoặc bằng.
- Test giới hạn tối đa phát hiện trường hợp tính phần trăm đúng nhưng bỏ quên cap.
- Expected được suy ra từ quy tắc đã xác nhận, không từ kết quả hiện tại của hàm.
- Hàm thuần không gọi mạng, DB hay đồng hồ hệ thống nên test nhanh và lặp lại ổn định.

Ví dụ không chứng minh toàn bộ chức năng thanh toán đúng. Nó chỉ kiểm tra một phần logic giảm giá; các tích hợp, hiển thị, dữ liệu lưu và giao dịch vẫn cần test ở tầng phù hợp.

## 5. Test-first, TDD, ATDD và BDD khác nhau thế nào?

Các cách tiếp cận này đều dùng ví dụ và kiểm thử để tạo sự rõ ràng, nhưng khác nhau về trọng tâm và người tham gia.

| Cách tiếp cận | Trọng tâm | Khi nào tạo ví dụ/test? | Vai trò thường tham gia |
|---|---|---|---|
| **Test-last** | Viết mã rồi mới viết test | Sau khi triển khai | Developer/tester |
| **Test-first** | Xác định kiểm tra trước khi viết mã | Trước thay đổi mã | Developer/tester, đôi khi BA |
| **TDD** | Chu kỳ Red–Green–Refactor ở bước phát triển nhỏ | Trước mỗi phần mã cần thêm | Chủ yếu developer, có thể pair |
| **ATDD (Acceptance Test-Driven Development)** | Thống nhất tiêu chí chấp nhận bằng ví dụ trước khi xây dựng | Trước khi phát triển story | Product/BA, tester, developer |
| **BDD (Behavior-Driven Development)** | Mô tả hành vi bằng ngôn ngữ chung, thường dùng Given–When–Then | Trong trao đổi và trước/đồng thời phát triển | Product/BA, tester, developer |

ATDD và BDD giúp nhóm thống nhất hành vi nghiệp vụ; TDD thường làm việc ở mức thiết kế mã và đơn vị nhỏ. Chúng có thể bổ trợ nhau:

1. Nhóm sản phẩm, tester và developer thống nhất ví dụ chấp nhận.
2. Developer chuyển từng quy tắc thành unit test.
3. Viết mã theo Red–Green–Refactor.
4. CI chạy unit, contract và các test tích hợp phù hợp.
5. Nhóm kiểm tra kịch bản chấp nhận trên bản tích hợp.

### 5.1. Ví dụ Given–When–Then

~~~gherkin
Feature: Áp dụng mã giảm giá

  Scenario: Áp dụng mã ở đúng ngưỡng tối thiểu
    Given giỏ hàng có tiền hàng là 200000 đồng
      And mã GIAM10 còn hiệu lực
    When người mua áp dụng mã GIAM10
    Then tiền giảm là 20000 đồng
      And tổng tiền không bao gồm phí giao hàng trong cơ sở tính giảm
~~~

Scenario giúp mô tả ngôn ngữ nghiệp vụ. Developer có thể triển khai nhiều unit test chi tiết bên dưới; không nhất thiết mọi câu Given–When–Then đều phải trở thành một E2E test chậm.

## 6. Thiết kế test để nhận phản hồi hữu ích

Một test có thể chạy rất nhanh nhưng vẫn không tạo ra phản hồi đáng tin cậy. Chất lượng test phụ thuộc vào expected, tính cô lập, dữ liệu, độ ổn định và khả năng giải thích failure.

### 6.1. Test phải kiểm tra hành vi có ý nghĩa

Ưu tiên kiểm tra kết quả mà người dùng hoặc thành phần khác phụ thuộc:

- Giá trị trả về hoặc trạng thái công khai.
- Dữ liệu được lưu theo hợp đồng.
- Sự kiện được phát với nội dung đúng.
- Quyền truy cập được cho phép hoặc từ chối.
- Side effect xảy ra đúng số lần.

Tránh phụ thuộc quá mức vào chi tiết triển khai như tên biến nội bộ, số lần gọi một helper không có ý nghĩa hợp đồng hoặc cấu trúc lớp có thể thay đổi khi refactor. Test gắn chặt vào cấu trúc nội bộ sẽ thất bại dù hành vi không đổi, làm nhóm ngại cải tiến thiết kế.

### 6.2. Test nhỏ, độc lập và có thể lặp

Một test tốt thường:

- Có mục tiêu rõ, kiểm tra một hành vi hoặc một nhóm điều kiện liên quan.
- Chuẩn bị dữ liệu riêng, không phụ thuộc thứ tự test khác.
- Không dựa vào thời gian chờ tùy tiện hoặc dịch vụ không ổn định nếu không cần.
- Dọn trạng thái sau khi chạy.
- Có expected rõ và thông báo failure dễ hiểu.
- Có thể chạy lại với cùng dữ liệu và cho kết quả nhất quán.

Ví dụ, thay vì chờ cố định 10 giây để một event xuất hiện, test có thể chờ theo điều kiện với deadline xác định, ghi nhận timeout và trace nếu quá hạn. Không dùng sleep dài để che giấu race condition.

### 6.3. Kiểm soát test data và test oracle

Test data cần phản ánh điều kiện thực tế và có thể tái tạo. Test oracle phải độc lập với logic đang kiểm tra. Với quy tắc giảm giá, expected đến từ đặc tả đã duyệt; không nên gọi chính hàm discount để tính expected rồi so sánh với kết quả của hàm đó.

Nếu dùng dữ liệu tiền, ngày giờ hoặc số thập phân, thống nhất đơn vị, độ chính xác, múi giờ và quy tắc làm tròn. Nếu dùng ID, tạo định danh riêng để test chạy song song không ghi đè dữ liệu nhau.

## 7. Cải tiến thiết kế nhờ phản hồi kiểm thử

Test không chỉ phát hiện lỗi. Những khó khăn khi viết hoặc chạy test có thể cho thấy thiết kế đang có vấn đề.

### 7.1. Dấu hiệu thiết kế khó kiểm thử

- Một hàm vừa đọc DB, gọi API, tính quy tắc và gửi email.
- Kết quả phụ thuộc đồng hồ hệ thống hoặc biến môi trường khó kiểm soát.
- Không thể thay dependency bên ngoài bằng adapter/test double.
- Nhiều test phải dùng chung một DB hoặc tài khoản với trạng thái khó dọn.
- Một thay đổi nhỏ buộc phải sửa hàng loạt test vì test biết quá nhiều chi tiết nội bộ.
- Không có điểm quan sát để xác minh side effect hoặc trạng thái.
- Logic nghiệp vụ bị trộn với giao tiếp HTTP, truy vấn DB và định dạng UI.

Các dấu hiệu này không tự động chứng minh mã sai, nhưng gợi ý rằng chi phí thay đổi và điều tra có thể cao.

### 7.2. Cải thiện bằng cách tách trách nhiệm

Ví dụ một hàm xử lý thanh toán lớn có thể được chia thành:

- **Payment policy:** xác định quy tắc nghiệp vụ và trạng thái hợp lệ.
- **Payment service:** điều phối quy trình và giao dịch.
- **Gateway adapter:** giao tiếp với nhà cung cấp bên ngoài.
- **Repository:** lưu và đọc trạng thái.
- **Notification publisher:** phát thông báo hoặc sự kiện sau khi trạng thái phù hợp.

Các ranh giới rõ giúp test logic nghiệp vụ bằng dữ liệu trực tiếp, thay thế gateway bằng fake/mock khi cần và dùng integration test để kiểm tra adapter với sandbox.

### 7.3. Dependency injection và test seam

Dependency injection cho phép cung cấp dependency từ bên ngoài thay vì tạo cứng bên trong hàm. Điều này tạo một điểm thay thế có kiểm soát cho test.

~~~python
class CheckoutService:
    def __init__(self, payment_gateway, order_repository):
        self.payment_gateway = payment_gateway
        self.order_repository = order_repository

    def pay(self, order_id, amount):
        result = self.payment_gateway.charge(order_id, amount)

        if result.status == "APPROVED":
            self.order_repository.mark_paid(order_id, result.transaction_id)

        return result.status
~~~

Trong unit/component test, có thể truyền fake gateway và fake repository để mô phỏng APPROVED, DECLINED hoặc timeout, rồi kiểm tra trạng thái được cập nhật đúng. Integration test riêng sẽ xác minh adapter thật và repository thật.

Không nên tạo abstraction chỉ để mock mọi thứ. Một dependency ổn định, thuần và rẻ có thể dùng trực tiếp. Chỉ tạo seam khi nó giúp tách trách nhiệm, kiểm soát điều kiện hoặc giảm phụ thuộc thực sự.

### 7.4. Refactor có kiểm soát

Một quy trình refactor an toàn:

1. Bảo đảm test hiện tại đang xanh và expected có căn cứ.
2. Chọn một thay đổi cấu trúc nhỏ, ví dụ đổi tên, tách hàm hoặc di chuyển trách nhiệm.
3. Thực hiện thay đổi.
4. Chạy lại test gần nhất.
5. Chạy test liên quan rộng hơn nếu thay đổi ảnh hưởng nhiều thành phần.
6. Review diff để xác nhận không có thay đổi nghiệp vụ ngoài ý muốn.
7. Lặp lại từng bước thay vì thực hiện một đợt tái cấu trúc lớn không có điểm kiểm tra.

Nếu test thất bại trong lúc refactor, dừng mở rộng thay đổi và tìm nguyên nhân. Có thể refactor đã làm đổi hành vi, test phụ thuộc chi tiết nội bộ hoặc môi trường không ổn định.

## 8. Phản hồi ở cấp nhóm: review và Continuous Integration

Vòng lặp tại máy lập trình viên cần kết nối với phản hồi của cả nhóm.

### 8.1. Trước khi commit

Người phát triển có thể chạy:

- Format và lint.
- Type check/compile.
- Unit test liên quan.
- Test component hoặc contract phù hợp.
- Kiểm tra secret và các quy tắc bảo mật tự động nếu dự án có.

Mục tiêu là phát hiện vấn đề sớm trong khi người viết còn nhớ rõ thay đổi. Ghi lại test đã chạy và kết quả nếu thay đổi có rủi ro cao.

### 8.2. Pull request và code review

Một pull request dễ review thường:

- Có phạm vi nhỏ và giải thích hành vi thay đổi.
- Liên kết yêu cầu hoặc defect.
- Có test mới cho hành vi mới và test hồi quy cho defect đã sửa.
- Nêu những test đã chạy, môi trường và giới hạn.
- Không trộn refactor lớn với thay đổi nghiệp vụ không liên quan nếu có thể tách.

Reviewer nên xem cả chất lượng test: expected có đúng căn cứ không, test có thể thất bại khi hành vi sai không, có phụ thuộc dữ liệu hoặc thứ tự không, và có kiểm tra quá sâu chi tiết triển khai không.

### 8.3. Continuous Integration (CI)

CI tự động tích hợp thay đổi và chạy các kiểm tra được cấu hình. Một pipeline minh họa:

~~~mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Build và kiểm tra tĩnh"]
    B --> C["Unit tests"]
    C --> D["Component / contract tests"]
    D --> E["Integration tests"]
    E --> F["E2E trọng yếu / kiểm tra phi chức năng phù hợp"]
    F --> G{"Các điều kiện bắt buộc đạt?"}
    G -- "Không" --> H["Phản hồi failure, sửa và chạy lại"]
    H --> A
    G -- "Có" --> I["Review / merge theo quy trình"]
~~~

Không phải mọi pipeline cần chạy toàn bộ test ở mọi commit. Có thể phân tầng theo thời gian và rủi ro: unit test chạy thường xuyên; integration/E2E chạy khi cần hoặc theo lịch. Tuy nhiên, tiêu chí bắt buộc phải rõ và không được bỏ qua failure quan trọng chỉ để pipeline xanh.

### 8.4. Giữ phản hồi nhanh và đáng tin

Nếu pipeline mất hàng giờ hoặc test flaky, nhóm có thể bắt đầu bỏ qua kết quả. Cải thiện bằng cách:

- Chạy test nhanh và ổn định trước, test tốn kém sau.
- Chạy song song khi dữ liệu và môi trường đã được cô lập.
- Dùng cache/build artifact đúng cách, không làm sai lệch kết quả.
- Đánh dấu test flaky, giao owner và xử lý trong thời hạn; không để quarantine vô hạn.
- Cung cấp log, test ID và artifact để developer biết test nào thất bại và vì sao.
- Theo dõi thời gian phản hồi, tỷ lệ flaky và thời gian phục hồi pipeline.

## 9. TDD không phù hợp giống nhau cho mọi loại công việc

TDD đặc biệt hữu ích khi quy tắc có thể mô tả bằng đầu vào và đầu ra rõ ràng, chẳng hạn tính toán, validation, chuyển trạng thái và xử lý dữ liệu. Nhưng có những phần cần cách tiếp cận khác hoặc phối hợp nhiều phương pháp.

| Loại công việc | Cách tiếp cận phù hợp | Lý do |
|---|---|---|
| Hàm tính toán, quy tắc nghiệp vụ ổn định | Unit TDD | Expected rõ, phản hồi nhanh |
| API/adapter tích hợp | Test-first + contract/integration test | Cần kiểm tra hợp đồng và giao tiếp thật |
| Giao diện và trải nghiệm người dùng | Prototype, usability test, acceptance example | Nhiều kỳ vọng cần quan sát và phản hồi từ người dùng |
| Khám phá yêu cầu chưa rõ | Example mapping, exploratory testing, trao đổi nghiệp vụ | Chưa đủ căn cứ để viết test chi tiết ngay |
| Hiệu năng và tải | Thiết lập mục tiêu đo, workload model, performance test | Cần môi trường và tải đại diện |
| Hệ thống phụ thuộc thiết bị/phần cứng | Simulation, hardware-in-the-loop, kiểm tra thực tế | Test đơn vị không mô phỏng đủ hành vi vật lý |
| Nghiên cứu kỹ thuật hoặc spike | Thử nghiệm có kiểm soát, prototype, tiêu chí học hỏi | Mục tiêu ban đầu có thể là giảm bất định |

Không nên ép TDD vào một bài toán chưa có expected rõ. Có thể bắt đầu bằng làm rõ yêu cầu, prototype hoặc test khám phá; sau khi hành vi được thống nhất, chuyển thành test tự động ở tầng thích hợp.

## 10. Những anti-pattern làm vòng phản hồi kém hiệu quả

| Anti-pattern | Vấn đề | Cách cải thiện |
|---|---|---|
| Viết test chỉ để đạt coverage | Có thể chạy qua mã mà không kiểm tra hành vi đúng | Viết assertion gắn với yêu cầu và rủi ro |
| Test luôn xanh ngay cả khi không có implementation | Test không chứng minh được khả năng phát hiện thiếu hành vi | Xác nhận test có thể thất bại đúng lý do trước khi viết mã |
| Chỉ test happy path | Bỏ sót biên, lỗi và trạng thái bất thường | Phân tích điều kiện, giá trị biên, decision table và failure path |
| Mock mọi dependency | Test có thể phản ánh giả định của mock thay vì hợp đồng thật | Bổ sung contract và integration test |
| Test phụ thuộc vào private method | Refactor đổi cấu trúc làm test hỏng dù hành vi giữ nguyên | Kiểm tra hành vi qua giao diện có ý nghĩa |
| Một test kiểm tra quá nhiều việc | Failure khó khoanh vùng, setup phức tạp | Chia thành test nhỏ theo điều kiện hoặc hành vi |
| Sửa expected để test xanh mà không xác minh căn cứ | Có thể che giấu defect bằng cách hợp thức hóa hành vi sai | Đối chiếu yêu cầu và ghi quyết định thay đổi |
| Bỏ qua test flaky | Mất tín hiệu cảnh báo và giảm niềm tin vào CI | Điều tra nguyên nhân, cô lập dữ liệu, đặt owner và thời hạn |
| Refactor quá lớn giữa các điểm kiểm tra | Khi lỗi xuất hiện khó xác định thay đổi gây ra | Chia refactor thành các bước nhỏ và chạy test sau mỗi bước |
| Chỉ chạy test ở máy cá nhân | Không kiểm tra tích hợp, cấu hình và môi trường chung | Dùng CI và các tầng test theo rủi ro |

## 11. Đo lường hiệu quả vòng phản hồi

Không có một chỉ số đơn lẻ cho biết nhóm đã áp dụng vòng phản hồi tốt. Có thể theo dõi nhiều góc nhìn:

| Chỉ số | Câu hỏi nó giúp trả lời | Giới hạn |
|---|---|---|
| Thời gian từ thay đổi đến kết quả test | Developer nhận phản hồi nhanh không? | Nhanh không có nghĩa test có chất lượng |
| Tỷ lệ test flaky | Bao nhiêu lần chạy không ổn định? | Cần phân biệt lỗi test, môi trường và sản phẩm |
| Thời gian khắc phục CI failure | Nhóm phục hồi tín hiệu kiểm thử nhanh không? | Không nên đóng test chỉ để giảm số liệu |
| Defect leakage | Vấn đề có lọt tới giai đoạn sau hoặc production không? | Phụ thuộc cách định nghĩa và nguồn phát hiện |
| Thời gian từ phát hiện đến xác minh bản sửa | Vòng xử lý defect có thông suốt không? | Có thể chịu ảnh hưởng bởi môi trường và ưu tiên |
| Tỷ lệ regression sau thay đổi | Thay đổi có thường phá vỡ hành vi đã có không? | Cần phân tích loại thay đổi và phạm vi test |

Mục tiêu không phải tối đa hóa số test hoặc ép mọi vòng lặp đạt một thời gian cố định. Mục tiêu là cung cấp phản hồi đủ nhanh, đủ tin cậy và đủ gần với thay đổi để nhóm có thể xử lý trước khi vấn đề lan rộng.

## 12. Bài tập thực hành

### Bài tập 1 — Hoàn thành vòng Red–Green–Refactor

**Tình huống:** Hàm xác định phí giao hàng. Quy tắc giả định đã được xác nhận:

- Đơn hàng có tiền hàng từ 300.000 đồng trở lên được miễn phí giao hàng.
- Dưới 300.000 đồng, phí giao hàng là 20.000 đồng.
- Tiền hàng không được âm.

Hãy:

1. Viết ba test cho dưới ngưỡng, đúng ngưỡng và đầu vào âm.
2. Mô tả kết quả RED cần quan sát.
3. Viết hiện thực tối thiểu để GREEN.
4. Nêu một refactor hợp lý và test cần chạy lại.

**Gợi ý đáp án:**

~~~python
def test_shipping_fee_below_threshold():
    assert shipping_fee_for(299_999) == 20_000


def test_shipping_fee_at_threshold():
    assert shipping_fee_for(300_000) == 0


def test_negative_subtotal_is_rejected():
    with pytest.raises(ValueError):
        shipping_fee_for(-1)


def shipping_fee_for(subtotal):
    if subtotal < 0:
        raise ValueError("subtotal must not be negative")
    if subtotal >= 300_000:
        return 0
    return 20_000
~~~

RED: test đầu tiên thất bại vì hàm chưa có hoặc chưa thực hiện quy tắc. GREEN: cả ba test đạt. Refactor có thể đặt ngưỡng và phí thành hằng số, hoặc đổi tên hàm rõ hơn; chạy lại toàn bộ test để xác nhận hành vi không đổi. Trong code thực tế cần import pytest và đặt test/implementation trong module phù hợp.

### Bài tập 2 — Chẩn đoán phản hồi không hữu ích

**Tình huống:** Một test tự động thất bại sau khi refactor. Assertion kiểm tra một private method không còn tồn tại, nhưng luồng người dùng vẫn trả đúng kết quả.

Hãy xác định:

1. Test đang bảo vệ hành vi hay chi tiết triển khai?
2. Có nên xóa test ngay không?
3. Cách viết lại để vẫn bảo vệ yêu cầu?

**Gợi ý đáp án:**

Test đang phụ thuộc vào chi tiết triển khai. Không nên xóa ngay; trước hết xác định yêu cầu mà test ban đầu muốn bảo vệ. Viết test qua giao diện công khai hoặc kết quả có ý nghĩa, ví dụ gọi dịch vụ với dữ liệu đầu vào và kiểm tra kết quả/side effect. Nếu private method thực hiện logic độc lập có rủi ro cao, có thể tách thành module/hàm có trách nhiệm rõ rồi kiểm tra qua giao diện phù hợp.

### Bài tập 3 — Chọn tầng phản hồi

**Tình huống:** Nhóm thêm chức năng gửi email xác nhận đơn hàng. Hãy đề xuất test nào chạy trong vòng phát triển nhanh, test nào chạy ở CI và test nào cần chạy trên sandbox.

**Gợi ý đáp án:**

- Unit: nội dung template, quy tắc chọn người nhận, điều kiện gửi.
- Component: service nhận sự kiện đơn hàng và quyết định gửi đúng một lần với fake provider.
- Contract: request, auth, mapping và phản hồi của email provider.
- Integration/sandbox: gửi thư thử, callback, quota và lỗi provider.
- E2E trọng yếu: tạo đơn thử và xác minh trạng thái gửi thông báo theo luồng.

Không cần gửi email thật cho khách trong test; dùng sandbox, địa chỉ thử và cơ chế kiểm soát dữ liệu.

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Ba bước của Red–Green–Refactor là gì?  
**Đáp án:** Viết test thất bại vì hành vi chưa có; viết mã tối thiểu để test đạt; cải thiện cấu trúc và chạy lại test để bảo vệ hành vi.

**Câu 2.** Vì sao cần xác nhận test thất bại vì đúng lý do ở bước RED?  
**Đáp án:** Nếu test thất bại do import, môi trường hoặc setup, nó chưa chứng minh khả năng phát hiện hành vi thiếu.

**Câu 3.** Refactor có được thay đổi expected không?  
**Đáp án:** Refactor giữ nguyên hành vi. Nếu expected thay đổi, cần căn cứ cho thay đổi yêu cầu và cập nhật test có chủ đích.

**Câu 4.** TDD có thay thế integration và end-to-end testing không?  
**Đáp án:** Không. TDD giúp phát triển logic ở vòng nhỏ; hợp đồng, tích hợp và luồng đầu-cuối vẫn cần bằng chứng ở các tầng phù hợp.

**Câu 5.** Vì sao test gắn chặt vào private method làm giảm khả năng cải tiến thiết kế?  
**Đáp án:** Test có thể thất bại khi cấu trúc nội bộ đổi dù hành vi bên ngoài không đổi, khiến refactor tốn công và tạo cảnh báo sai.

**Câu 6.** Khi test flaky, có nên bỏ qua kết quả để CI xanh không?  
**Đáp án:** Không. Cần xác định nguyên nhân, ghi nhận owner và thời hạn xử lý; flaky test làm giảm độ tin cậy của phản hồi.

## Ghi nhớ

Chu kỳ viết mã, nhận phản hồi và cải tiến thiết kế giúp nhóm làm việc với thay đổi nhỏ, phát hiện sai lệch sớm và giữ cấu trúc mã dễ phát triển. Trong TDD, **Red** chứng minh test có thể phát hiện hành vi còn thiếu, **Green** thực hiện hành vi tối thiểu, và **Refactor** cải thiện cấu trúc trong khi giữ hành vi đã xác nhận.

Vòng phản hồi hiệu quả cần test có expected đáng tin cậy, dữ liệu tái lập, phạm vi phù hợp và kết quả dễ giải thích. Unit test nhanh hỗ trợ vòng phát triển; contract, integration, E2E và CI bổ sung bằng chứng ở ranh giới rộng hơn. Khi test cho thấy thiết kế khó kiểm thử, hãy xem đó là tín hiệu để tách trách nhiệm và quản lý phụ thuộc. Kiểm thử không chỉ kiểm tra mã đã viết mà còn giúp định hình thiết kế tốt hơn qua từng thay đổi nhỏ.

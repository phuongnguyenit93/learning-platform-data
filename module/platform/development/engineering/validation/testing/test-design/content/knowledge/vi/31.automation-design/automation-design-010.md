# Giữ mục đích nghiệp vụ khi chuyển test case sang mã

Tự động hóa test case không đơn thuần là viết lại các bước kiểm thử bằng một ngôn ngữ lập trình. Khi chuyển test case sang mã, người viết cần giữ nguyên điều mà test được thiết kế để chứng minh: quy tắc nghiệp vụ nào đang được kiểm tra, điều kiện đầu vào nào làm quy tắc có hiệu lực, kết quả nào được xem là đúng và bằng chứng nào đủ để kết luận. Nếu chỉ tự động hóa thao tác mà bỏ mất ý định ban đầu, test có thể chạy ổn định nhưng không còn bảo vệ yêu cầu.

Ví dụ, test case quy định thành viên được giảm giá khi tổng tiền đạt ngưỡng tối thiểu. Một script chỉ mở trang checkout, bấm nút và xác minh trang hiển thị thông báo thành công chưa chứng minh quy tắc giảm giá đúng. Script cần tạo đúng loại khách hàng, tổng tiền tại ngưỡng, thực hiện checkout và kiểm tra số tiền hoặc discount được áp dụng. Khi implementation thay đổi từ một hàm tính giá sang service hoặc database query khác, test vẫn phải xác minh cùng quy tắc nghiệp vụ.

Trong **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, expected result và khả năng truy vết. Bài viết này hướng dẫn cách bảo toàn mục đích đó khi chuyển test case thành mã tự động: duy trì liên kết requirement, dữ liệu, điều kiện, oracle và kết quả; chọn đúng mức kiểm thử; viết assertion có ý nghĩa; và tổ chức test để có thể bảo trì qua các lần thay đổi implementation.

## 1. Mục đích nghiệp vụ phải tồn tại xuyên suốt quá trình chuyển đổi

Một test case được tạo ra để kiểm tra một điều cụ thể. Khi tự động hóa, điều đó cần được giữ trong tên test, dữ liệu chuẩn bị, hành động thực hiện và assertion.

Chuỗi chuyển đổi nên được nhìn như sau:

~~~text
Requirement / business rule
        |
        v
Risk and test condition
        |
        v
Test case: precondition + input + steps + expected result
        |
        v
Automation: fixture + action + oracle/assertions
        |
        v
Execution evidence + traceability
~~~

Mỗi bước có thể làm mất thông tin nếu không được ghi rõ. Ví dụ:
- Requirement nói tổng tiền từ một ngưỡng trở lên, nhưng test case chỉ ghi “đơn hàng đủ điều kiện”.
- Test case ghi expected discount là 10%, nhưng script chỉ kiểm tra response HTTP 200.
- Script tạo khách hàng mặc định nhưng không xác minh khách đó là thành viên.
- Test pass vì mock trả sẵn kết quả mong muốn, dù production logic không hề tính đúng.
- Test được đổi tên hoặc di chuyển nhưng mất liên kết tới requirement gốc.

Để tránh các vấn đề này, hãy bảo toàn ít nhất năm thành phần: **ý định nghiệp vụ, điều kiện kích hoạt, dữ liệu phân biệt, hành động và oracle**.

## 2. Phân biệt business intent với implementation detail

Business intent mô tả kết quả mà người dùng hoặc hệ thống cần nhận được. Implementation detail mô tả cách mã hiện thực kết quả đó. Test tự động nên ưu tiên xác minh intent ở boundary phù hợp, trừ khi mục tiêu của test là kiểm tra một chi tiết kỹ thuật cụ thể.

Ví dụ quy tắc: “Một đơn của thành viên được giảm 10% khi tổng tiền hàng trước giảm giá từ 500.000 đồng trở lên.”

Business intent:
- Người mua phải là thành viên đang hoạt động.
- Tổng tiền được dùng để xét điều kiện là tổng tiền hàng trước giảm giá.
- Ngưỡng 500.000 đồng được tính bao gồm.
- Mức giảm là 10% theo quy tắc làm tròn đã định.
- Khách không đủ điều kiện không nhận giảm giá.

Implementation detail có thể là:
- Hàm tên calculateMemberDiscount.
- Một bảng membership_tier.
- Một cache chứa trạng thái thành viên.
- Một service riêng tính giá.
- Một biểu thức SQL hoặc một đoạn code cụ thể.

Nếu test chỉ xác minh hàm calculateMemberDiscount được gọi, test phụ thuộc vào cách triển khai và có thể fail khi refactor dù hành vi vẫn đúng. Nếu yêu cầu thực sự là hàm đó phải được gọi vì đó là integration contract, hãy ghi rõ lý do. Còn với test nghiệp vụ, hãy xác minh kết quả quan sát được như discount amount, final total hoặc trạng thái đơn.

### 2.1. Những gì nên kiểm tra ở từng mức

| Mức kiểm thử | Bằng chứng phù hợp | Điều không nên suy diễn |
|---|---|---|
| Unit | Kết quả của logic nghiệp vụ với input đã kiểm soát | Toàn bộ API hoặc database tích hợp đúng |
| Component / service | Hành vi của component qua public interface | Provider thật có cùng contract |
| API integration | Request, response, persisted state và boundary contract | Giao diện người dùng hoạt động đúng |
| UI / end-to-end | Luồng người dùng và kết quả hiển thị cuối | Mọi nhánh logic nội bộ đều được bao phủ |
| Contract | Hai phía tuân thủ schema và quy tắc giao tiếp | Mọi đặc tính vận hành của dependency đều đúng |
| Performance / reliability | Metric trong workload và môi trường đã định nghĩa | Business result đúng nếu không có assertion correctness |

Chọn mức kiểm thử theo điều cần chứng minh. Không đẩy mọi quy tắc vào UI test, cũng không dùng unit test để kết luận về transaction của database thật.

## 3. Giữ nguyên cấu trúc của test case khi viết mã

Một test case nên được chuyển thành các phần tương ứng trong automation:

| Thành phần test case | Biểu hiện trong mã tự động |
|---|---|
| Test ID | ID trong tên test, tag hoặc metadata |
| Requirement ID | Link, annotation, tag hoặc trường traceability |
| Objective | Tên test mô tả hành vi được xác minh |
| Preconditions | Fixture, setup hoặc trạng thái ban đầu |
| Input data | Factory, builder, data table hoặc parameter |
| Execution steps | Lời gọi API, thao tác UI hoặc hành động domain |
| Expected result | Assertion và oracle |
| Cleanup | Teardown hoặc fixture finalizer |
| Evidence | Report, log, trace, artifact và test result |

Không nhất thiết phải mã hóa tất cả metadata vào tên hàm. Có thể lưu requirement ID trong test management tool hoặc annotation. Điều quan trọng là từ một test thất bại có thể tìm được yêu cầu và từ một yêu cầu có thể tìm được test đang bảo vệ nó.

### 3.1. Tên test nói rõ mục đích

Tên test tốt mô tả điều kiện và kết quả mong đợi. Ví dụ:

- member_order_at_minimum_threshold_receives_discount
- guest_order_at_same_threshold_receives_no_member_discount
- expired_coupon_is_rejected_without_changing_order_total
- duplicate_payment_request_does_not_create_second_charge

Tránh tên chung chung như:
- test_checkout
- test_api_success
- test_discount
- test_case_01

Tên test không thay thế requirement, nhưng giúp người đọc hiểu test đang bảo vệ hành vi nào mà không phải đọc toàn bộ implementation.

## 4. Bảo toàn điều kiện và dữ liệu phân biệt

Dữ liệu trong test phải làm cho quy tắc được kiểm tra có thể phân biệt được. Nếu dữ liệu không kích hoạt nhánh nghiệp vụ, test có thể pass mà không kiểm tra điều gì có ý nghĩa.

Với ví dụ giảm giá thành viên, cần phân biệt:
- Thành viên và khách vãng lai.
- Tổng tiền ngay dưới ngưỡng.
- Tổng tiền đúng ngưỡng.
- Tổng tiền ngay trên ngưỡng.
- Thành viên hết hạn hoặc không hoạt động nếu quy tắc có xét trạng thái.
- Trường hợp nhiều coupon hoặc ưu đãi được kết hợp nếu thuộc phạm vi.

Bảng dữ liệu:

| Test ID | Customer type | Membership | Eligible subtotal | Expected discount |
|---|---|---|---:|---:|
| DISC-01 | Member | Active | 499.999 | 0 |
| DISC-02 | Member | Active | 500.000 | 10% |
| DISC-03 | Member | Active | 500.001 | 10% |
| DISC-04 | Guest | None | 500.000 | 0 |
| DISC-05 | Member | Expired | 500.000 | 0 |

Bộ dữ liệu này giúp phân biệt biên, actor và trạng thái. Nếu mọi test đều dùng member active với tổng tiền 600.000 đồng, test không phát hiện được lỗi đổi toán tử từ lớn hơn hoặc bằng sang lớn hơn.

### 4.1. Không để fixture âm thầm thay đổi điều kiện

Fixture hoặc factory cần tạo trạng thái đúng theo test. Nếu một factory tự áp dụng membership mặc định, test dành cho guest có thể vô tình trở thành test member. Nếu factory tự sinh ngày hết hạn theo clock hiện tại, kết quả có thể đổi theo ngày chạy.

Nên:
- Khai báo rõ các thuộc tính quyết định hành vi.
- Dùng giá trị mặc định chỉ cho dữ liệu không liên quan tới mục tiêu.
- Cho phép override các trường biên.
- Dùng clock cố định cho quy tắc thời gian.
- Ghi rõ dữ liệu được tạo ở đâu và cleanup thế nào.
- Tránh chia sẻ mutable fixture giữa các test song song nếu không có cô lập.

## 5. Viết assertion kiểm tra kết quả nghiệp vụ

Assertion là nơi automation chứng minh test case đạt hay không. Assertion yếu có thể khiến test pass dù quy tắc bị vi phạm.

Ví dụ assertion yếu:
- Response có status 200.
- Trang có chữ “Success”.
- Hàm không ném exception.
- Có ít nhất một bản ghi trong database.

Những kiểm tra này có thể cần thiết nhưng chưa đủ để chứng minh quy tắc giảm giá. Assertion mạnh hơn:
- Discount amount bằng giá trị được tính theo quy tắc.
- Final total bằng subtotal trừ discount và các khoản phí theo contract.
- Đơn được gắn đúng customer và membership.
- Guest không nhận discount thành viên.
- Không tạo discount record khi điều kiện không đạt.

### 5.1. Ví dụ chuyển từ test case sang mã

Test case:
- ID: DISC-02
- Requirement: REQ-PRICE-014
- Precondition: khách là thành viên active.
- Input: subtotal 500.000 đồng.
- Action: tính giá hoặc tạo đơn.
- Expected: discount 10%; final total phản ánh discount theo quy tắc làm tròn.

Pseudocode:

~~~python
from decimal import Decimal

def test_active_member_receives_discount_at_minimum_threshold():
    customer = customer_factory(membership="ACTIVE")
    cart = cart_factory(customer=customer, subtotal=500_000)

    result = pricing_service.calculate(cart)

    assert result.discount_rate == Decimal("0.10")
    assert result.discount_amount == 50_000
    assert result.final_total == expected_total(
        subtotal=500_000,
        discount=50_000,
        fees=result.fees,
    )
~~~

Tên hàm, factory và service chỉ minh họa. Test cần dùng public interface phù hợp với tầng đang kiểm tra. Điểm quan trọng là dữ liệu làm rõ điều kiện và assertion xác minh kết quả có ý nghĩa nghiệp vụ.

Với tiền tệ và tỷ lệ tính toán, tránh dùng số thực nhị phân để so sánh chính xác. Có thể lưu tiền bằng số nguyên theo đơn vị nhỏ nhất của currency hoặc dùng kiểu decimal với precision được quy định. Expected value phải được tính độc lập theo quy tắc làm tròn của yêu cầu; không gọi lại chính hàm production để tạo expected result.

### 5.2. Assertion theo invariant

Một số test cần kiểm tra nhiều hơn response:
- Một idempotency key chỉ tạo một payment.
- Tổng debit bằng tổng credit.
- Số reservation không vượt capacity.
- Job SUCCEEDED phải có result truy cập được.
- Một bản ghi cập nhật thành công phải tăng version theo contract.

Khi đó, test nên kiểm tra state hoặc ledger ở nguồn dữ liệu phù hợp. Tránh chỉ kiểm tra mock invocation nếu invariant nằm ở persistence hoặc side effect thật.

## 6. Tránh test chỉ lặp lại implementation

Test quá gắn với nội bộ thường được gọi là brittle hoặc implementation-coupled. Chúng có thể thất bại khi đổi tên hàm, thay cấu trúc lớp hoặc chuyển thuật toán mà hành vi bên ngoài không đổi.

Dấu hiệu:
- Assert thứ tự gọi private method mà không có contract yêu cầu.
- Kiểm tra biến nội bộ hoặc cấu trúc object không được công bố.
- Mock gần như mọi collaborator, khiến test không chạy logic thực cần xác minh.
- Xác minh một hàm được gọi thay vì kết quả nghiệp vụ.
- Dùng snapshot toàn bộ response mà không phân biệt field contract và metadata biến động.
- Kiểm tra câu SQL cụ thể dù mục tiêu là quy tắc nghiệp vụ.

Không phải mọi interaction assertion đều sai. Với adapter, event publisher hoặc boundary, việc xác minh request/command được gửi đúng có thể là mục tiêu hợp lệ. Hãy hỏi: nếu implementation được refactor nhưng contract và hành vi không đổi, test có nên tiếp tục pass không? Nếu câu trả lời là có, assertion nên tập trung vào contract hoặc observable outcome.

### 6.1. Ví dụ trước và sau

Test phụ thuộc implementation:

~~~python
def test_discount_uses_member_helper():
    cart = eligible_cart()
    pricing_service.calculate(cart)

    member_helper.apply_discount.assert_called_once()
~~~

Test bảo vệ business intent:

~~~python
def test_eligible_member_order_has_ten_percent_discount():
    cart = eligible_member_cart(subtotal=500_000)

    result = pricing_service.calculate(cart)

    assert result.discount_amount == 50_000
    assert result.final_total == 450_000
~~~

Ví dụ sau vẫn có thể pass nếu implementation chuyển sang rule engine, query hoặc hàm thuần khác mà kết quả đúng. Nếu phí hoặc quy tắc làm tròn tồn tại, expected final total cần tính theo đầy đủ contract, không được bỏ qua chúng như trong ví dụ tối giản.

## 7. Dùng test double nhưng không làm mất ý nghĩa

Stub, mock và fake giúp cô lập test, nhưng chúng có thể làm test tự xác nhận giả định của chính nó. Nếu mock payment provider luôn trả SUCCESS, test có thể chứng minh service xử lý response SUCCESS; nó không chứng minh request gửi đi đúng contract hoặc provider thật sẽ chấp nhận.

Nên phân chia:
- Unit test: double dependency để kiểm tra logic với các kết quả đã điều khiển.
- Contract test: xác minh schema, request/response hoặc event contract.
- Integration test: dùng dependency thật hoặc môi trường tương thích để xác minh semantics cần thiết.
- End-to-end test: xác minh một số luồng nghiệp vụ quan trọng qua nhiều boundary.

### 7.1. Khi nào mock phù hợp?

Mock phù hợp khi:
- Cần xác minh component xử lý một lỗi hiếm có thể tái lập.
- Dependency tốn kém hoặc không ổn định và mục tiêu chỉ là logic nội bộ.
- Cần điều khiển thời điểm hoặc kết quả để kiểm tra một nhánh.
- Muốn xác minh một interaction contract rõ ràng.

Mock không đủ khi cần chứng minh:
- Transaction, lock hoặc constraint của database thật.
- Redelivery và acknowledgement semantics của broker.
- Authentication hoặc serialization với provider thật.
- Idempotency xuyên nhiều hệ thống.
- Tính nhất quán và side effect thực tế.

### 7.2. Không mock cả oracle

Nếu test case yêu cầu kiểm tra số dư cuối trong database, không nên mock repository trả về đúng số dư mong đợi rồi assert lại chính giá trị đó. Test sẽ không xác minh hệ thống đã lưu đúng. Oracle phải độc lập với logic đang được kiểm tra ở mức phù hợp.

## 8. Chọn đúng tầng tự động hóa

Mỗi tầng có chi phí, tốc độ và phạm vi bằng chứng khác nhau.

| Tầng | Mục tiêu phù hợp | Ví dụ |
|---|---|---|
| Unit | Quy tắc thuần, phân lớp, biên, quyết định | Tính discount tại ngưỡng |
| Component/service | Hành vi của service với collaborator được kiểm soát | Coupon hết hạn được từ chối |
| API integration | Contract, validation, auth, persistence | Tạo order và đọc lại trạng thái |
| UI | Luồng tương tác người dùng quan trọng | Khách checkout và thấy tổng tiền đúng |
| E2E | Một số hành trình xuyên hệ thống có giá trị cao | Đặt hàng, thanh toán sandbox và nhận xác nhận |
| Performance | NFR dưới workload | p95 và throughput ở tải mục tiêu |

Không cần tự động hóa mọi tổ hợp qua UI. Quy tắc có nhiều lớp dữ liệu nên được kiểm tra ở unit/service/API; UI tập trung vào hành trình và điểm tích hợp quan trọng. Một test E2E có thể phát hiện vấn đề xuyên hệ thống, nhưng khó thay thế hàng chục test nhỏ có oracle cụ thể.

## 9. Giữ test độc lập, xác định và tái lập

Test tự động cần có kết quả ổn định khi chạy lại trong cùng điều kiện. Test phụ thuộc dữ liệu chung, clock thật, thứ tự chạy hoặc dịch vụ không kiểm soát dễ trở thành flaky.

Các nguyên tắc:
- Mỗi test tự chuẩn bị trạng thái cần thiết.
- Không phụ thuộc test khác chạy trước.
- Dùng dữ liệu định danh duy nhất hoặc namespace riêng.
- Reset hoặc cleanup dữ liệu sau test.
- Cố định clock khi kiểm tra ngày hết hạn, deadline hoặc lịch.
- Điều khiển concurrency bằng barrier/hook thay vì sleep.
- Chờ condition có deadline thay vì chờ một khoảng thời gian tùy ý.
- Giới hạn retry trong test để lỗi không bị che giấu.
- Tách test có side effect ngoài khỏi suite chạy thường xuyên nếu cần.

### 9.1. Không che giấu lỗi bằng retry của test runner

Một test flaky có thể được cấu hình retry để giảm false alarm, nhưng retry không làm cho test trở nên đáng tin cậy. Nếu test pass ở lần thứ hai, cần ghi nhận lần đầu fail và điều tra nguyên nhân. Đặc biệt, retry test có side effect có thể tạo duplicate dữ liệu hoặc giao dịch.

## 10. Tự động hóa các kỹ thuật thiết kế test

Các kỹ thuật thiết kế test cần được giữ nguyên ý nghĩa khi chuyển thành parameterized hoặc data-driven tests.

### 10.1. Equivalence partitioning

Mỗi lớp tương đương cần có đại diện phù hợp. Không tạo nhiều test gần giống nhau nếu chúng không bổ sung coverage; nhưng cũng không gộp các lớp có expected result khác nhau.

Ví dụ:
- Member active.
- Guest.
- Member expired.
- Customer bị khóa.

Có thể dùng data table nhưng mỗi dòng cần có tên hoặc ID để khi fail biết lớp nào bị ảnh hưởng.

### 10.2. Boundary value analysis

Giữ các giá trị ngay dưới, tại và ngay trên biên. Không làm tròn hoặc cast dữ liệu trong factory đến mức các giá trị phân biệt trở thành giống nhau.

Ví dụ với ngưỡng 500.000:
- 499.999.
- 500.000.
- 500.001.

Nếu currency precision hoặc rounding rule khác, dùng đơn vị nhỏ nhất hợp lệ và xác định expected result theo contract.

### 10.3. Decision table

Mỗi rule combination cần được chuyển thành test row có conditions và action rõ ràng. Không chỉ tạo test theo tên rule mà bỏ mất tổ hợp điều kiện.

### 10.4. State transition

Mỗi transition cần pre-state, event, guard và post-state. Test automation phải xác minh trạng thái bền vững hoặc trạng thái quan sát được sau event, không chỉ xác minh handler được gọi.

### 10.5. Risk-based testing

Giữ thông tin rủi ro để ưu tiên test:
- Impact nếu rule sai.
- Likelihood của điều kiện.
- Exposure và detectability.
- Tầng kiểm thử phù hợp.
- Tần suất chạy trong CI/release.

Không nên xóa test có rủi ro cao chỉ vì chúng chậm hoặc khó tự động hóa; cần tìm tầng phù hợp và ghi rõ phần bằng chứng còn thiếu.

## 11. Dữ liệu kiểm thử và fixture phải phản ánh ý định

Test data là một phần của test specification. Nếu fixture không thể hiện điều kiện quan trọng, người đọc khó hiểu test đang kiểm tra gì và test có thể pass sai.

Nên dùng:
- Builder/factory có tham số rõ cho thuộc tính quyết định.
- Object mother hoặc fixture mẫu cho trường hợp phổ biến, nhưng cho phép override.
- Data table cho tập giá trị có expected result riêng.
- Seed cố định cho test ngẫu nhiên hoặc property-based test.
- ID liên kết với requirement/test case.
- Cleanup theo scope để tránh ảnh hưởng giữa test.

Tránh:
- Một fixture khổng lồ chứa nhiều trạng thái không liên quan.
- Giá trị mặc định ngầm ảnh hưởng nhánh nghiệp vụ.
- Dữ liệu production nhạy cảm.
- Dùng timestamp hiện tại cho test cần kiểm tra biên thời gian.
- Chia sẻ cùng một bản ghi mutable giữa test chạy song song.

### 11.1. Ví dụ builder thể hiện intent

~~~python
cart = CartBuilder()
    .for_active_member(customer_id="C-100")
    .with_subtotal(500_000)
    .with_currency("VND")
    .build()
~~~

Tên builder làm rõ điều kiện. Nếu dùng factory chung chung với nhiều tham số boolean như create_cart(True, False, True), ý nghĩa dữ liệu khó đọc và dễ truyền nhầm.

## 12. Traceability từ requirement đến kết quả tự động

Traceability giúp biết yêu cầu nào đã được tự động hóa, test nào bảo vệ yêu cầu và kết quả chạy nào cung cấp bằng chứng.

Một bản đồ đơn giản:

| Requirement | Business rule | Test case | Automated test | Evidence |
|---|---|---|---|---|
| REQ-PRICE-014 | Member active, subtotal từ 500.000 được giảm 10% | DISC-02 | test_active_member_receives_discount_at_minimum_threshold | CI run, assertion output |
| REQ-PRICE-015 | Guest không nhận member discount | DISC-04 | test_guest_does_not_receive_member_discount | CI run, response/result |
| REQ-PAY-009 | Một idempotency key không tạo payment thứ hai | PAY-03 | test_duplicate_payment_key_replays_result | payment reference, DB state |
| REQ-ORDER-021 | Đơn đã hủy không chuyển sang delivered | STATE-08 | test_cancelled_order_rejects_delivery_transition | state history |

Có thể lưu liên kết bằng:
- Tag hoặc annotation trong test.
- Metadata trong test management tool.
- Link tới requirement trong tên hoặc mô tả test.
- Report có test ID và requirement ID.
- CI artifact gắn với commit/build.

Không nên chỉ dựa vào tên file hoặc vị trí thư mục vì cấu trúc code có thể thay đổi. ID cần ổn định và được quản lý.

## 13. Tổ chức automation để dễ bảo trì

Mục tiêu của cấu trúc automation là làm cho test dễ đọc theo ngôn ngữ nghiệp vụ, đồng thời tránh lặp code kỹ thuật.

Có thể phân tách:
- **Test intent:** tên test, precondition, action và assertion.
- **Domain fixture/builders:** tạo dữ liệu có ý nghĩa.
- **Client/adapter:** gọi API, database hoặc UI.
- **Assertions/oracles:** kiểm tra kết quả nghiệp vụ và contract.
- **Environment/config:** endpoint, credential test, timeout và feature flag.
- **Evidence helpers:** lưu trace, response, screenshot hoặc query result khi fail.

Ví dụ một test có thể đọc như:
1. Tạo cart của member active với subtotal tại ngưỡng.
2. Tính giá.
3. Xác minh discount 10%.
4. Xác minh final total.

Người đọc không cần thấy toàn bộ chi tiết HTTP client, SQL fixture hoặc browser selector trong phần thân test. Các helper nên che chi tiết kỹ thuật nhưng không che mất điều kiện nghiệp vụ.

### 13.1. Page Object và helper không được che giấu oracle

Trong UI automation, Page Object có thể gom selector và thao tác trang. Nhưng helper kiểu checkoutAndAssertSuccess() có thể làm test mất khả năng cho biết đang xác minh điều gì. Tách hành động và assertion:
- checkoutPage.submitOrder()
- orderPage.expectStatus("CONFIRMED")
- orderPage.expectTotal(expectedTotal)

Tên phương thức nên thể hiện hành động hoặc kết quả, tránh một helper lớn thực hiện quá nhiều bước và assertion ngầm.

## 14. Kiểm tra chất lượng của chính test tự động

Test code cũng cần được review. Một test có thể chạy pass nhưng không có khả năng phát hiện sai lệch mà nó được tạo ra để bắt.

Các câu hỏi:
- Nếu rule bị đổi, test có fail không?
- Nếu một trường quan trọng bị bỏ qua, test có phát hiện không?
- Nếu expected result sai, có nguồn độc lập để xác minh không?
- Nếu implementation được refactor nhưng hành vi giữ nguyên, test có tiếp tục pass không?
- Nếu fixture tạo sai trạng thái, test có nhận ra không?
- Nếu test chạy song song, dữ liệu có bị chia sẻ hoặc va chạm không?
- Nếu dependency trả response khác contract, test có phát hiện không?

Mutation testing có thể cung cấp một dạng bằng chứng về sức mạnh assertion: nếu thay đổi logic nhỏ mà test vẫn pass, cần xem lại dữ liệu hoặc oracle. Nhưng mutation score không thay thế requirement coverage và không chứng minh mọi quy tắc đã được tự động hóa.

## 15. Ví dụ chuyển đổi đầy đủ từ test case sang automation

Yêu cầu:
> Một đơn của thành viên đang hoạt động được giảm 10% khi subtotal trước giảm giá lớn hơn hoặc bằng 500.000 đồng. Khách vãng lai và thành viên hết hạn không nhận ưu đãi này.

### 15.1. Phân tích test condition

- Actor: member active, guest, member expired.
- Input: subtotal.
- Boundary: 500.000 đồng.
- Rule: subtotal >= 500.000 và membership active.
- Expected: discount 10% nếu đủ điều kiện, ngược lại 0%.
- Rounding: theo currency rule của hệ thống.
- Scope: discount thành viên; coupon khác không thuộc ví dụ này.

### 15.2. Test case

| Test ID | Actor | Subtotal | Expected discount |
|---|---|---:|---:|
| DISC-01 | Member active | 499.999 | 0 |
| DISC-02 | Member active | 500.000 | 10% |
| DISC-03 | Member active | 500.001 | 10% |
| DISC-04 | Guest | 500.000 | 0 |
| DISC-05 | Member expired | 500.000 | 0 |

### 15.3. Automation minh họa

~~~python
from decimal import Decimal

@pytest.mark.parametrize(
    "membership, subtotal, expected_rate",
    [
        ("ACTIVE", 499_999, Decimal("0.00")),
        ("ACTIVE", 500_000, Decimal("0.10")),
        ("ACTIVE", 500_001, Decimal("0.10")),
        ("GUEST", 500_000, Decimal("0.00")),
        ("EXPIRED", 500_000, Decimal("0.00")),
    ],
)
def test_member_discount_rule(membership, subtotal, expected_rate):
    customer = customer_factory(membership=membership)
    cart = cart_factory(customer=customer, subtotal=subtotal)

    result = pricing_service.calculate(cart)

    assert result.discount_rate == expected_rate
~~~

Trong dự án thực tế, có thể tách từng row thành test ID riêng để report và traceability rõ hơn. Nếu chỉ dùng một parameterized test, runner cần hiển thị đầy đủ parameter để biết trường hợp nào fail. Assertion nên bổ sung discount amount, final total và trạng thái áp dụng rule nếu các trường đó thuộc contract.

### 15.4. Kiểm tra một test có giữ đúng mục đích không

- Nếu thay ngưỡng 500.000 thành 600.000, DISC-02 phải fail.
- Nếu đổi điều kiện >= thành >, DISC-02 phải fail.
- Nếu guest được áp dụng discount, DISC-04 phải fail.
- Nếu member expired vẫn được giảm, DISC-05 phải fail.
- Nếu implementation đổi cách tính nhưng kết quả theo contract không đổi, các test vẫn pass.

Đây là cách đánh giá test có thực sự bảo vệ rule thay vì chỉ thực thi code.

## 16. Tự động hóa test bất đồng bộ và có side effect

Với job, payment, message hoặc callback, test cần giữ mục đích qua nhiều bước và không nhầm trạng thái trung gian với kết quả cuối.

Ví dụ job export:
- Requirement: job accepted phải có job ID và có thể theo dõi.
- Test case: gửi request hợp lệ, nhận 202, poll status.
- Expected: status chuyển tới terminal; result chỉ sẵn sàng khi SUCCEEDED.
- Oracle: status resource, result resource, dữ liệu file và correlation ID.

Automation nên:
- Poll theo deadline với khoảng chờ hợp lý.
- Dừng khi terminal state.
- Không dùng sleep cố định làm bằng chứng hoàn tất.
- Kiểm tra result content chứ không chỉ status.
- Dọn job/file sau test.
- Dùng idempotency key nếu request có thể retry.
- Ghi lại transition history khi fail.

Với payment hoặc message, test cần kiểm tra side effect thật trong sandbox/integration environment nếu mục tiêu là idempotency xuyên boundary. Mock chỉ đủ cho logic phản ứng với response đã điều khiển.

## 17. Khi nào không nên tự động hóa một test case ngay?

Không phải test case nào cũng phù hợp để tự động hóa ngay. Trước tiên cần làm rõ:
- Requirement còn mơ hồ hoặc expected result chưa thống nhất.
- Dữ liệu không thể tạo ổn định.
- Oracle chưa có cách quan sát.
- Môi trường hoặc dependency chưa có sandbox.
- Test đòi hỏi đánh giá chủ quan của con người, ví dụ một số khía cạnh usability.
- Chi phí bảo trì cao hơn giá trị phát hiện lỗi.
- Tác vụ có side effect thật không thể đảo ngược.

Trong các trường hợp này, có thể giữ test manual, exploratory hoặc bổ sung instrumentation/contract trước. Không tự động hóa một expected result chưa được xác nhận vì test sẽ biến giả định thành “đặc tả” ngoài ý muốn.

## 18. Review và duy trì test khi requirement thay đổi

Khi requirement thay đổi, cần xem xét đồng thời:
- Test condition và equivalence class.
- Boundary values.
- Expected result và rounding.
- Fixture, factory và test data.
- API contract hoặc state transition.
- Requirement/test mapping.
- Automation assertion.
- CI selection và test frequency.

Nếu một test bị sửa để pass sau thay đổi, hãy ghi rõ requirement nào thay đổi và vì sao expected result mới đúng. Tránh chỉ cập nhật con số trong assertion mà không cập nhật nguồn requirement và traceability.

Một test cũ có thể không còn áp dụng; khi đó cần đánh dấu deprecated hoặc thay thế theo quy trình, không để test lỗi thời tiếp tục truyền tải quy tắc sai.

## 19. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chuyển thao tác test case thành script nhưng bỏ mất expected result | Test chạy nhưng không chứng minh hành vi | Viết oracle trước khi code |
| Chỉ assert HTTP 200 hoặc thông báo Success | Bỏ sót kết quả nghiệp vụ sai | Assert data, state và side effect |
| Kiểm tra private method hoặc thứ tự gọi nội bộ | Test brittle khi refactor | Ưu tiên public contract và outcome |
| Mock toàn bộ dependency | Test có thể chỉ xác minh mock setup | Chọn integration/contract test cho boundary quan trọng |
| Fixture có default ngầm | Test không tạo đúng điều kiện | Khai báo rõ thuộc tính quyết định |
| Gộp nhiều lớp tương đương vào một test khó đọc | Khó biết lớp nào fail | Dùng parameter có tên hoặc test ID riêng |
| Dùng sleep cố định cho async | Test flaky | Poll condition có deadline |
| Retry test runner để che flaky | Lỗi thật có thể bị bỏ qua | Điều tra nguyên nhân và ghi nhận lần fail |
| Không lưu requirement ID | Không truy vết được test bảo vệ rule nào | Tag hoặc metadata traceability |
| Sửa assertion mà không cập nhật requirement | Test và đặc tả lệch nhau | Review requirement-to-test mapping |
| Chỉ dùng E2E cho mọi rule | Suite chậm và khó chẩn đoán | Chọn đúng tầng theo mục tiêu |
| Dùng mutation score thay cho coverage yêu cầu | Bỏ sót rule chưa được mô hình hóa | Theo dõi requirement coverage riêng |

## 20. Quy trình chuyển test case sang mã

1. **Đọc requirement và business rule:** xác định actor, điều kiện, hành động, expected result và ngoại lệ.
2. **Xác định test objective:** viết một câu mô tả hành vi cần bảo vệ.
3. **Chọn dữ liệu phân biệt:** equivalence class, boundary, tổ hợp điều kiện và trạng thái.
4. **Chọn tầng kiểm thử:** unit, component, API, UI, integration hoặc E2E.
5. **Xác định oracle:** response, state, invariant, side effect hoặc metric.
6. **Thiết kế fixture:** tạo trạng thái rõ ràng, độc lập và tái lập.
7. **Viết automation:** giữ tên test và cấu trúc Arrange/Act/Assert dễ đọc.
8. **Kiểm tra assertion:** bảo đảm test fail khi rule bị thay đổi theo hướng sai.
9. **Thêm traceability:** liên kết requirement, test case, code và execution evidence.
10. **Chạy và review:** kiểm tra baseline, isolation, cleanup và khả năng chạy song song.
11. **Duy trì:** cập nhật test cùng requirement, không chỉ sửa script để pass.

### 20.1. Checklist review

- Tên test có diễn đạt hành vi nghiệp vụ không?
- Requirement ID có được liên kết không?
- Preconditions và dữ liệu có tái tạo đúng điều kiện không?
- Test có dùng dữ liệu phân biệt được các lớp và biên không?
- Action có đi qua boundary phù hợp với mục tiêu không?
- Oracle có kiểm tra kết quả nghiệp vụ thay vì chỉ thao tác kỹ thuật không?
- Assertion có độc lập với implementation detail không?
- Test double có mô phỏng quá nhiều khiến test tự xác nhận giả định không?
- Có integration/contract test cho semantics của dependency thật không?
- Test có độc lập, xác định và cleanup được không?
- Async test có deadline và điều kiện terminal rõ không?
- Test có thể chỉ ra requirement nào bị ảnh hưởng khi fail không?
- Có lưu execution evidence và build/commit liên quan không?

## 21. Kết luận

Chuyển test case sang mã là quá trình bảo toàn ý định nghiệp vụ qua dữ liệu, hành động, oracle và bằng chứng. Tên test cần nói rõ hành vi; fixture phải tạo đúng điều kiện; assertion phải kiểm tra kết quả có ý nghĩa; traceability phải nối requirement với test và lần chạy. Automation không nên trở thành bản sao của implementation, vì khi code thay đổi, test cần tiếp tục bảo vệ cùng một contract.

Hãy chọn tầng kiểm thử phù hợp, dùng test double có mục đích, xác minh boundary thật khi cần, và giữ test độc lập, tái lập. Một test tự động có giá trị khi nó sẽ phát hiện được sai lệch mà test case ban đầu được thiết kế để tìm, đồng thời vẫn chấp nhận những refactor không làm thay đổi hành vi nghiệp vụ.

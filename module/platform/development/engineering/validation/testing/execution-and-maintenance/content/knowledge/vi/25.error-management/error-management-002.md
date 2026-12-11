# Gắn expected result với yêu cầu hoặc hành vi đã được thống nhất

Một test chỉ có thể kết luận pass hoặc fail khi biết kết quả nào được xem là đúng. Nếu expected result được viết theo trí nhớ của người tạo test, suy ra từ giao diện hiện tại hoặc sao chép từ một lần chạy trước, test có thể xác nhận nhầm một lỗi thành hành vi chuẩn. Khi yêu cầu thay đổi, test cũng có thể tiếp tục ép sản phẩm tuân theo quy tắc cũ dù nhóm đã thống nhất cách xử lý mới.

**Gắn expected result với yêu cầu hoặc hành vi đã được thống nhất** là việc xác định nguồn có thẩm quyền cho kết quả mong đợi, diễn đạt kết quả đó thành điều kiện kiểm chứng được và liên kết nó với test case, dữ liệu, bằng chứng cùng phiên bản yêu cầu. Expected result phải phản ánh điều sản phẩm cần làm trong một điều kiện cụ thể, không chỉ mô tả điều implementation đang làm.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, expected result là cơ sở để thực thi, phân tích failure, ghi nhận defect và chọn regression test. Khi mỗi kết quả mong đợi có nguồn tham chiếu rõ, nhóm có thể giải thích vì sao test fail, xác định yêu cầu nào bị ảnh hưởng và tránh sửa test chỉ để làm pipeline xanh.

## 1. Expected result là gì?

Expected result là trạng thái, giá trị, phản hồi hoặc side effect mà test dự kiến quan sát được sau một hành động trong những điều kiện đã xác định. Nó có thể là:

- Giá trị trả về từ function hoặc API.
- Trạng thái của một entity sau thao tác.
- Nội dung và cấu trúc response.
- Thông báo lỗi hoặc mã lỗi.
- Sự kiện được phát ra hoặc không được phát ra.
- Quyền truy cập được cho phép hoặc từ chối.
- Hành vi giao diện, focus, thông báo và điều hướng.
- Thời gian phản hồi hoặc giới hạn tài nguyên.
- Trạng thái dữ liệu trước và sau transaction.
- Hành vi khi dependency lỗi, timeout hoặc mất kết nối.

Expected result không chỉ là một chuỗi text. Với một thao tác tạo đơn hàng, kết quả mong đợi có thể gồm HTTP status, order status, record được lưu, event được phát và quyền truy cập sau khi tạo. Mỗi điều kiện cần được xác định theo yêu cầu hoặc contract có liên quan.

Một expected result tốt trả lời được:

1. Trong điều kiện nào hành vi được kiểm tra?
2. Hành động hoặc sự kiện nào kích hoạt hành vi?
3. Kết quả nào phải xảy ra?
4. Kết quả được quan sát ở đâu và bằng cách nào?
5. Khi nào kết quả phải xuất hiện?
6. Quy tắc nào là nguồn chuẩn?
7. Phiên bản yêu cầu hoặc contract nào đang áp dụng?

Nếu thiếu các thông tin quan trọng này, hai người có thể đọc cùng một test nhưng đưa ra expected khác nhau.

## 2. Expected result phải có nguồn chuẩn

Nguồn chuẩn (source of truth) là tài liệu hoặc quyết định được tổ chức công nhận có thẩm quyền xác định hành vi sản phẩm. Tùy loại chức năng, nguồn có thể là:

| Nguồn | Thường xác định điều gì | Thông tin cần tham chiếu |
|---|---|---|
| Product requirement | Mục tiêu và hành vi sản phẩm | Requirement ID, version, trạng thái phê duyệt |
| User story và acceptance criteria | Hành vi theo góc nhìn người dùng | Story ID, AC ID, revision |
| Business rule | Quy tắc nghiệp vụ, điều kiện và giới hạn | Rule ID, owner, effective date |
| API/schema contract | Request, response, error và compatibility | Contract version, operation, schema |
| Domain model/state machine | Trạng thái hợp lệ và chuyển trạng thái | Entity, state, transition ID |
| UX/content specification | Nội dung, điều hướng và tương tác giao diện | Design/spec ID, revision |
| Non-functional requirement | Performance, availability, accessibility, security | NFR ID, threshold, measurement method |
| Architecture/technical decision | Hành vi kỹ thuật đã được quyết định | ADR/decision ID, status |
| Regulation/policy | Nghĩa vụ pháp lý hoặc chính sách nội bộ | Policy ID, scope, effective version |
| Approved defect/change decision | Hành vi được điều chỉnh sau khi phát hiện vấn đề | Defect/change ID, approval và release |

Không phải tài liệu nào cũng có cùng thẩm quyền. Một mockup có thể giúp làm rõ bố cục nhưng không nhất thiết là nguồn chuẩn cho business rule. Một log production cho thấy hệ thống hiện đang trả mã 500, nhưng điều đó không chứng minh mã 500 là expected behavior.

Trước khi viết test, xác định nguồn có thẩm quyền cho từng loại kết quả. Nếu hai nguồn mâu thuẫn, cần đưa ra quyết định và ghi lại quyết định đó; không tự chọn nguồn thuận tiện hơn.

## 3. Thứ tự xử lý khi các nguồn mâu thuẫn

Trong dự án, yêu cầu, tài liệu thiết kế, API contract, implementation và hành vi production có thể không đồng nhất. Ví dụ acceptance criteria nói đơn hàng phải chuyển sang CONFIRMED, nhưng API hiện tại trả PENDING; hoặc design mới thay đổi nhãn nút nhưng tài liệu nghiệp vụ chưa cập nhật.

Hãy xử lý theo quy trình:

1. Xác định các nguồn đang mâu thuẫn và phiên bản của từng nguồn.
2. Kiểm tra trạng thái phê duyệt, ngày hiệu lực và phạm vi áp dụng.
3. Xác định owner có quyền quyết định: product owner, business owner, API owner, architect hoặc policy owner.
4. Ghi câu hỏi cụ thể và tác động nếu chưa có quyết định.
5. Nhận quyết định có thể truy vết, ví dụ requirement revision, decision record hoặc change request.
6. Cập nhật expected result và test mapping theo quyết định.

Không mặc định implementation hiện tại là đúng vì nó đang chạy. Cũng không mặc định tài liệu cũ còn hiệu lực khi đã có quyết định mới được phê duyệt.

Nếu chưa giải quyết được mâu thuẫn, đánh dấu test là blocked, pending clarification hoặc inconclusive theo quy ước dự án. Không tự tạo expected để tiếp tục và không báo pass dựa trên một hành vi chưa được thống nhất.

## 4. Phân biệt requirement, acceptance criteria và expected result

Ba thành phần liên kết với nhau nhưng có vai trò khác nhau:

- **Requirement:** điều sản phẩm hoặc hệ thống cần đáp ứng.
- **Acceptance criteria:** điều kiện cụ thể để xác nhận requirement hoặc story được chấp nhận.
- **Expected result:** kết quả quan sát được mà một test case dùng để kiểm chứng một hoặc nhiều điều kiện.

Ví dụ:

| Thành phần | Ví dụ |
|---|---|
| Requirement | Người mua có thể xác nhận đơn hàng đã thanh toán |
| Acceptance criterion | Khi payment được xác nhận hợp lệ, order chuyển sang CONFIRMED và hệ thống phát OrderConfirmed |
| Expected result của test | API trả trạng thái theo contract; order record là CONFIRMED; có đúng một event OrderConfirmed cho order đó |

Requirement có thể ở mức mục tiêu rộng, trong khi expected result phải đủ cụ thể để test có thể xác minh. Không nên sao chép nguyên văn một câu requirement mơ hồ vào ô expected rồi coi test đã có oracle.

## 5. Chuyển yêu cầu thành kết quả có thể kiểm chứng

Một yêu cầu thường mô tả ý định bằng ngôn ngữ tự nhiên. Để biến nó thành expected result:

1. Xác định actor, role hoặc thành phần thực hiện hành động.
2. Xác định điều kiện ban đầu và dữ liệu liên quan.
3. Xác định hành động hoặc trigger.
4. Xác định kết quả chính.
5. Xác định side effect hoặc trạng thái liên quan.
6. Xác định giới hạn, ngoại lệ và điều kiện biên.
7. Xác định thời gian hoặc thứ tự nếu yêu cầu có tính thời gian.
8. Xác định cách quan sát và tiêu chí pass/fail.
9. Liên kết kết quả với requirement/AC ID và revision.

Ví dụ yêu cầu ban đầu:

> Người dùng có thể tìm đơn hàng theo mã.

Câu này chưa nói rõ tìm theo mã chính xác hay một phần, không phân biệt hoa thường hay không, xử lý mã không tồn tại ra sao và người dùng có được xem đơn của người khác không.

Sau khi làm rõ, tiêu chí có thể là:

- Người dùng đã xác thực chỉ xem được đơn hàng thuộc account của mình.
- Tìm kiếm dùng exact match theo order reference.
- Nếu có đơn phù hợp, trả đúng một kết quả với trạng thái hiện tại.
- Nếu không có đơn phù hợp, trả danh sách rỗng theo API contract.
- Mã không hợp lệ được xử lý theo validation rule đã thống nhất.

Mỗi tiêu chí có thể trở thành một hoặc nhiều test case. Không gộp mọi điều kiện vào một test duy nhất nếu điều đó làm khó xác định nguyên nhân khi fail.

## 6. Viết acceptance criteria rõ ràng

Acceptance criteria nên mô tả hành vi có thể quan sát, có điều kiện và kết quả xác định. Một mẫu phổ biến:

~~~text
Given <initial context>
When <action or event>
Then <observable expected result>
And <additional required outcome>
~~~

Ví dụ:

~~~gherkin
Feature: Confirm a paid order

  Scenario: A valid payment confirms the order
    Given order ORD-TEST-42 has status PENDING_PAYMENT
    And payment PAY-TEST-42 is verified as successful
    When the payment confirmation is processed
    Then order ORD-TEST-42 has status CONFIRMED
    And one OrderConfirmed event is recorded for the order
~~~

Đây là ví dụ minh họa. Trong test thật, tên trạng thái, quy tắc event và điều kiện “one” phải lấy từ business rule hoặc contract đã phê duyệt. Nếu hệ thống xử lý bất đồng bộ, cần bổ sung deadline hoặc quy tắc eventual consistency đã được thống nhất.

Tránh tiêu chí như “hệ thống xử lý nhanh”, “giao diện thân thiện”, “kết quả hợp lý” nếu chưa có cách đo hoặc tiêu chuẩn đánh giá. Những cụm từ đó cần được chuyển thành tiêu chí cụ thể hoặc được xác nhận là đánh giá định tính.

## 7. Dùng requirement ID và acceptance criterion ID

Mỗi yêu cầu hoặc tiêu chí nên có định danh ổn định. Ví dụ:

- REQ-ORD-017: yêu cầu nghiệp vụ về xác nhận đơn.
- AC-ORD-017-01: payment hợp lệ làm đơn chuyển trạng thái.
- AC-ORD-017-02: payment thất bại không được xác nhận đơn.
- AC-ORD-017-03: event xác nhận không bị phát trùng theo quy tắc idempotency.

Định danh nên:

- Duy nhất trong phạm vi dự án hoặc hệ thống quản lý yêu cầu.
- Không phụ thuộc vào câu chữ có thể được chỉnh sửa.
- Có revision/version hoặc lịch sử thay đổi.
- Có owner và trạng thái phê duyệt.
- Được dùng thống nhất trong test case, defect và report.

Không dùng số dòng trong tài liệu hoặc vị trí heading làm định danh duy nhất vì cấu trúc tài liệu có thể thay đổi. Nếu công cụ quản lý yêu cầu đã cấp ID, hãy dùng ID đó thay vì tạo ID trùng lặp trong test suite.

## 8. Liên kết expected result với test case

Một test case nên thể hiện rõ nguồn của expected:

| Trường | Nội dung |
|---|---|
| Test ID | TC-ORD-042 |
| Requirement | REQ-ORD-017, revision 4 |
| Acceptance criteria | AC-ORD-017-01 |
| Preconditions | Order đang PENDING_PAYMENT; payment được xác minh thành công |
| Action | Xử lý payment confirmation |
| Expected result | Order chuyển CONFIRMED; một event xác nhận được ghi nhận |
| Observation point | Order API, database test view và event test sink |
| Evidence | Response, state snapshot, event record |
| Owner/approval | Product owner hoặc business owner đã phê duyệt AC |

Test case có thể tham chiếu nhiều AC nếu một scenario kiểm tra một luồng xuyên suốt, nhưng phải chỉ rõ assertion nào chứng minh AC nào. Nếu một AC cần nhiều điều kiện độc lập, tách thành nhiều test hoặc nhiều assertion có nhãn riêng để failure có thể được định vị.

## 9. Traceability từ yêu cầu đến kết quả thực thi

Traceability (truy vết) nối yêu cầu với tiêu chí chấp nhận, test case, lần chạy, bằng chứng và defect. Nó giúp trả lời:

- Yêu cầu nào đã được kiểm thử?
- Test nào chứng minh tiêu chí cụ thể?
- Test được chạy trên build và môi trường nào?
- Bằng chứng nào hỗ trợ kết quả?
- Defect nào đang ảnh hưởng tới yêu cầu?
- Khi requirement đổi, test nào cần xem xét?

Ma trận đơn giản:

| Requirement/AC | Test case | Run/build | Kết quả | Evidence/defect |
|---|---|---|---|---|
| AC-ORD-017-01 | TC-ORD-042 | run-8421 / build 4.8.2 | PASS | report-042 |
| AC-ORD-017-02 | TC-ORD-043 | run-8421 / build 4.8.2 | FAIL | report-043 / BUG-214 |
| AC-ORD-017-03 | TC-ORD-044 | run-8421 / build 4.8.2 | BLOCKED | dependency unavailable |

Các giá trị trên chỉ minh họa. Một AC không có test liên kết có thể là coverage gap; một test không có requirement hoặc rationale có thể là test legacy cần xem xét. Traceability không chỉ dùng để chứng minh coverage mà còn để quản lý tác động khi thay đổi.

## 10. Expected result phải đo được hoặc quan sát được

Một expected result tốt tránh từ ngữ không thể đánh giá. So sánh:

| Mơ hồ | Cụ thể hơn |
|---|---|
| Trang tải nhanh | Trang hiển thị nội dung chính trong ngưỡng đã được phê duyệt, đo theo percentile và điều kiện tải xác định |
| Kết quả đúng | Các trường và quy tắc tính toán khớp với công thức/business rule có ID |
| Thông báo rõ ràng | Hiển thị thông báo cụ thể, gắn với lỗi và có thể được công nghệ hỗ trợ nhận biết |
| Không mất dữ liệu | Sau thao tác được xác nhận, dữ liệu đã commit vẫn tồn tại qua lần đọc lại theo consistency guarantee |
| Chỉ người có quyền mới xem | Role không có quyền nhận response bị từ chối theo contract và không đọc được dữ liệu bảo vệ |
| Không gửi trùng | Với cùng idempotency key trong phạm vi quy định, chỉ một business operation được ghi nhận |

Đối với tiêu chí định tính như “dễ hiểu”, có thể dùng task completion, lỗi thao tác, thang đánh giá hoặc quan sát moderator. Cần ghi rõ phương pháp, đối tượng và ngưỡng chấp nhận; không giả vờ biến nhận định chủ quan thành số liệu khách quan.

## 11. Xác định oracle và cách quan sát kết quả

Test oracle là cơ chế hoặc nguồn dùng để quyết định actual có đúng expected hay không. Một oracle có thể là:

- Assertion trên return value.
- Schema/contract validator.
- Database state được đọc qua test interface.
- Event record trong message sink.
- State machine hoặc domain invariant.
- UI state/accessibility tree.
- Metric hoặc timing measurement.
- Security policy decision.
- Human evaluation theo rubric đã thống nhất.

Chọn oracle độc lập với implementation khi có thể. Ví dụ, nếu code sản phẩm và test cùng gọi một hàm tính giá bị lỗi, test có thể lặp lại chính sai sót đó. Dùng bảng dữ liệu chuẩn, công thức độc lập đã phê duyệt hoặc contract làm oracle.

Ghi cả **expected value** và **observation method**. Một test có expected đúng nhưng quan sát sai tầng có thể tạo false failure. Ví dụ, test đọc database replica ngay lập tức trong khi requirement chỉ bảo đảm eventual consistency qua API.

## 12. Expected result cho API contract

Với API, expected result thường bao gồm nhiều thuộc tính:

- HTTP status hoặc protocol result.
- Response schema và field bắt buộc.
- Data type, format và nullability.
- Business value và state transition.
- Error code/message theo contract.
- Header như content type, cache control hoặc correlation ID nếu được yêu cầu.
- Authorization và data isolation.
- Side effect và idempotency.
- Timing/timeout nếu có SLA.

Ví dụ contract:

~~~yaml
operation: POST /orders/{orderId}/confirm
requirement: REQ-ORD-017
acceptance_criteria:
  - AC-ORD-017-01
expected:
  success:
    http_status: 200
    body:
      order_id: same_as_path_parameter
      status: CONFIRMED
  forbidden:
    http_status: 403
  not_found:
    http_status: 404
~~~

Đây là cấu trúc minh họa, không phải contract tiêu chuẩn cho mọi API. Mã trạng thái, body và error semantics phải khớp API specification đã được duyệt. Nếu contract quy định response 202 cho thao tác bất đồng bộ, test không được tự đòi 200 chỉ vì implementation hiện tại đang trả như vậy.

## 13. Expected result cho business rule và phép tính

Với business rule, ghi rõ:

- Input và kiểu dữ liệu.
- Điều kiện áp dụng.
- Công thức hoặc quy tắc quyết định.
- Làm tròn, precision và currency.
- Boundary và inclusive/exclusive.
- Thứ tự ưu tiên nếu nhiều rule cùng áp dụng.
- Kết quả khi input thiếu hoặc không hợp lệ.
- Effective date/time nếu rule có hiệu lực theo thời gian.

Ví dụ tính chiết khấu:

~~~text
Rule: BR-PRICE-008, revision 3
Condition: subtotal >= 1,000,000 VND
Discount: 5% of eligible subtotal
Rounding: nearest whole VND according to approved pricing policy
Expected for subtotal 1,200,000 VND: discount 60,000 VND
~~~

Không hard-code một kết quả tính toán vào test nếu không biết nó xuất phát từ rule nào. Với phép tính phức tạp, lưu bộ test vector độc lập đã được business owner xác nhận.

## 14. Expected result cho state transition

Nhiều lỗi xuất hiện khi entity chuyển trạng thái sai hoặc side effect không đồng bộ với state. Hãy dùng state machine hoặc transition table nếu domain có trạng thái.

Ví dụ:

| Trạng thái hiện tại | Sự kiện | Điều kiện | Trạng thái mong đợi |
|---|---|---|---|
| PENDING_PAYMENT | PaymentSucceeded | Payment hợp lệ | CONFIRMED |
| PENDING_PAYMENT | PaymentFailed | Payment bị từ chối | PAYMENT_FAILED |
| CONFIRMED | CancelRequested | Chính sách cho phép hủy | CANCELLED |
| CANCELLED | PaymentSucceeded | Sự kiện đến muộn | Không tự chuyển lại CONFIRMED; xử lý theo late-event rule |

Transition cuối cùng cần có quyết định nghiệp vụ cụ thể. Không tự đoán cách xử lý late event hoặc race condition.

Expected result có thể bao gồm:

- State mới.
- Transition history.
- Event được phát hoặc không được phát.
- Audit record.
- Side effect với service khác.
- Quyền được phép thực hiện transition.
- Hành vi khi event trùng hoặc đến sai thứ tự.

Nếu chỉ assertion state cuối, test có thể bỏ sót event phát trùng hoặc side effect không hợp lệ.

## 15. Expected result cho thao tác bất đồng bộ

Với queue, event, background job hoặc eventual consistency, không phải kết quả xuất hiện ngay sau khi action trả về. Expected result phải xác định:

- Hành động đồng bộ trả về gì.
- Trạng thái cuối mong đợi.
- Deadline hoặc SLA được thống nhất.
- Điều kiện polling/wait.
- Số lần xử lý hoặc idempotency behavior.
- Hành vi khi message trễ, trùng hoặc sai thứ tự.
- Side effect cần quan sát.

Ví dụ:

~~~text
AC-ASYNC-012:
After a valid event is accepted, the projection must reflect the new order state
within the agreed 5-second processing window under the defined test load.

Expected:
- Event acceptance is acknowledged according to the API contract.
- Read model reaches CONFIRMED within 5 seconds.
- Replaying the same event does not create a duplicate confirmation record.
~~~

Con số 5 giây chỉ là ví dụ. Chỉ dùng deadline khi nó được xác định trong SLA/requirement hoặc được owner phê duyệt. Không thêm timeout tùy ý rồi xem mọi lần chậm hơn là defect sản phẩm.

## 16. Expected result cho negative và error path

Yêu cầu cần xác định cả hành vi khi điều kiện không hợp lệ:

- Input sai định dạng.
- Thiếu trường bắt buộc.
- Người dùng không đủ quyền.
- Entity không tồn tại.
- Entity đang ở trạng thái không cho phép thao tác.
- Dependency trả lỗi hoặc không phản hồi.
- Request trùng.
- Resource đã bị xóa hoặc hết hạn.

Expected result không chỉ là “request fail”. Cần xác định:

1. Error status/code.
2. Error body hoặc thông báo người dùng.
3. Dữ liệu có bị thay đổi hay không.
4. Event/notification có được phát hay không.
5. Audit/security log có được tạo theo policy không.
6. Có retry hoặc compensation hay không.

Ví dụ, một request bị từ chối do thiếu quyền có thể phải trả 403, không thay đổi dữ liệu và tạo audit event. Các chi tiết này phải xuất phát từ API/security requirement, không suy ra từ status code tình cờ của implementation.

## 17. Expected result cho boundary và equivalence classes

Test nên bao phủ các lớp dữ liệu tương đương và giá trị biên được yêu cầu. Với một giới hạn tối đa N:

- Giá trị nhỏ hơn N.
- Chính xác N.
- Lớn hơn N.
- Giá trị rỗng/null nếu có ý nghĩa.
- Kiểu dữ liệu không hợp lệ.
- Giá trị ở đơn vị hoặc format khác.

Expected result phải thể hiện rõ boundary inclusive hay exclusive. Ví dụ “tối đa 100 ký tự” thường có nghĩa 100 được chấp nhận và 101 bị từ chối, nhưng cần xác minh quy tắc này trong requirement.

Không tự tạo boundary dựa trên phỏng đoán kỹ thuật. Nếu UI giới hạn 100 ký tự nhưng API contract cho phép 200, cần làm rõ liệu hai giới hạn đó là chủ ý hay defect.

## 18. Expected result cho dữ liệu và persistence

Với test liên quan dữ liệu, xác định:

- Dataset/fixture ID và version.
- Trạng thái ban đầu.
- Record thuộc tenant/account nào.
- Field nào được phép thay đổi.
- Field nào phải giữ nguyên.
- Transaction commit/rollback behavior.
- Audit history hoặc event history.
- Cleanup và dữ liệu còn lại sau test.

Ví dụ:

~~~text
Requirement: REQ-INV-022, revision 2
Action: reserve 3 units of SKU-TEST-17
Expected:
- available_quantity decreases by 3
- reserved_quantity increases by 3
- total stock remains unchanged
- reservation belongs to the requesting tenant
- invalid quantity causes no inventory mutation
~~~

Đây là ví dụ minh họa. Các phép tính và invariant phải được lấy từ domain rule. Test cần đọc dữ liệu ở nơi có consistency guarantee phù hợp; không kết luận transaction thất bại chỉ vì replica cập nhật chậm hơn primary.

## 19. Expected result cho UI và accessibility

Với giao diện, expected result nên mô tả hành vi và trạng thái quan sát được:

- Nội dung/label được hiển thị.
- Control có thể tương tác bằng phương thức được hỗ trợ.
- Focus order và focus indicator.
- Accessible name, role, state và relationship.
- Error message được gắn với field.
- Status message được công bố khi nội dung thay đổi.
- Layout/reflow ở viewport và zoom đã xác định.
- Reduced motion, contrast hoặc text scaling được tôn trọng.

Ví dụ:

~~~text
AC-UI-031-02:
When the form submission is rejected because the email format is invalid:
- the email field exposes an invalid state
- the error text is associated with that field
- keyboard focus remains in a predictable location
- the error is available to the supported screen reader combination
~~~

Expected này cần liên kết với UX/accessibility specification và tiêu chuẩn mà sản phẩm cam kết. Không chỉ assert rằng một chuỗi lỗi xuất hiện trên màn hình; cần kiểm tra mối liên kết và semantics nếu đó là yêu cầu.

## 20. Expected result cho security và authorization

Security test cần expected rõ cho cả allow và deny:

- Actor/role/tenant.
- Resource và operation.
- Policy hoặc permission được áp dụng.
- Kết quả cho phép/từ chối.
- Không tiết lộ dữ liệu ngoài phạm vi.
- Không thay đổi state khi request bị từ chối.
- Audit event theo policy.

Ví dụ:

~~~text
Requirement: SEC-DATA-009
Actor: user from tenant A
Resource: order owned by tenant B
Action: GET order details
Expected:
- access is denied according to the API contract
- no order details are returned
- no state change occurs
- security audit records the denied access without storing secrets
~~~

Không chỉ kiểm tra status 403 nếu response body vẫn rò rỉ dữ liệu. Expected phải bao phủ data confidentiality và side effect theo threat model/security policy.

## 21. Expected result cho non-functional requirement

NFR cũng cần expected có nguồn và cách đo:

| Loại | Expected result cần định nghĩa |
|---|---|
| Performance | Percentile, workload, warm/cold state, environment, measurement window |
| Availability | Uptime/error budget, health criteria, time window |
| Reliability | Failure rate, recovery behavior, retry/duplicate semantics |
| Scalability | Throughput/latency theo tải và giới hạn tài nguyên |
| Accessibility | Tiêu chí, nền tảng, AT combination và phương pháp xác minh |
| Security | Policy, threat scenario, expected allow/deny và data handling |
| Compatibility | Version/platform matrix và behavior cần giữ |
| Observability | Log/metric/trace fields, alert behavior và retention |

Ví dụ “API phải nhanh” không phải expected đủ dùng. Nếu requirement quy định p95 dưới 300 ms ở 200 requests/second trong môi trường xác định, test phải ghi đúng workload, percentile, sample window và điều kiện loại bỏ warm-up. Không tự dùng một threshold do tester đặt ra mà không có sự đồng ý.

## 22. Expected result cho thời gian và timezone

Các hành vi thời gian cần làm rõ:

- Timezone nguồn và timezone hiển thị.
- Inclusive/exclusive của mốc bắt đầu/kết thúc.
- Clock source và độ chính xác cần thiết.
- DST hoặc chuyển đổi giờ mùa hè nếu áp dụng.
- Leap day, cuối tháng, cuối năm.
- Expiration và grace period.
- Scheduled job và deadline.
- Event đến muộn hoặc out-of-order.

Test nên dùng fixed clock hoặc injectable time source khi cần deterministic behavior. Expected result cần tham chiếu quy tắc thời gian đã thống nhất, không dựa vào thời điểm thực thi khiến kết quả thay đổi giữa các lần chạy.

## 23. Expected result cho random, recommendation và AI behavior

Không phải mọi hệ thống đều có một output duy nhất. Với kết quả ngẫu nhiên, recommendation hoặc model-based behavior, expected có thể là:

- Tập điều kiện bắt buộc.
- Invariant luôn phải đúng.
- Khoảng giá trị được chấp nhận.
- Phân phối hoặc metric thống kê trong sample đủ lớn.
- Ranking constraints hoặc rule ưu tiên.
- Schema và safety constraint.
- Golden dataset hoặc benchmark đã được phê duyệt.
- Human rubric cho chất lượng định tính.

Ví dụ recommendation có thể không cần trả cùng một danh sách cố định ở mọi lần chạy, nhưng phải không đề xuất item bị cấm, phải tôn trọng quyền và phải đáp ứng constraint đã thống nhất.

Không viết test yêu cầu output ngẫu nhiên phải giống hệt một lần chạy nếu specification không bảo đảm điều đó. Cũng không dùng “AI có vẻ hợp lý” làm oracle. Xác định tiêu chí, dataset, sampling, threshold và cách xử lý variance trước khi đánh giá.

## 24. Ghi rõ điều kiện tiền đề và test data

Expected result chỉ đúng khi preconditions được thỏa mãn. Một test xác nhận payment có thể cho kết quả khác nếu account bị khóa, currency không hỗ trợ hoặc payment method đã hết hạn.

Mỗi test case nên ghi:

- Actor/role và trạng thái xác thực.
- Entity state ban đầu.
- Dữ liệu input và nguồn tạo dữ liệu.
- Feature flags/configuration.
- Dependency state hoặc mock response.
- Locale/timezone.
- Permissions và tenant context.
- Điều kiện môi trường có ảnh hưởng.

Dùng fixture hoặc dataset có ID/version thay vì mô tả chung như “một đơn hàng hợp lệ”. Điều đó giúp người khác tạo đúng điều kiện và hiểu vì sao expected áp dụng.

## 25. Phân biệt expected result với test implementation

Expected result mô tả hành vi cần đạt. Assertion là cách test kiểm tra hành vi đó. Hai thứ không nên bị đồng nhất.

Ví dụ requirement nói “người dùng chỉ xem được hồ sơ thuộc tenant của mình”. Một test có thể kiểm tra HTTP 404, một test khác kiểm tra 403, tùy contract đã thống nhất. Requirement chính là ranh giới dữ liệu; assertion cần kiểm tra đúng response semantics được phê duyệt.

Không để test helper tự định nghĩa expected rồi được nhiều test dùng lại mà không có traceability. Nếu helper chứa business rule, liên kết helper với rule ID và đảm bảo có bộ test độc lập kiểm tra rule đó.

Tránh dùng cùng một implementation function để tạo expected và actual. Điều này có thể khiến lỗi trong function bị lặp lại ở cả hai phía và test vẫn pass.

## 26. Xử lý requirement mơ hồ hoặc thiếu

Các từ như “nhanh”, “thân thiện”, “hợp lệ”, “gần đây”, “đủ lớn”, “thông thường” hoặc “không quá lâu” cần được làm rõ khi chúng ảnh hưởng đến pass/fail.

Khi gặp mơ hồ:

1. Trích đúng câu yêu cầu và ID.
2. Chỉ ra cách diễn giải có thể có.
3. Nêu test case hoặc quyết định bị ảnh hưởng.
4. Đặt câu hỏi cụ thể cho owner.
5. Ghi câu trả lời và người phê duyệt.
6. Cập nhật requirement/AC hoặc decision record.
7. Chỉ sau đó chốt expected và test.

Ví dụ câu hỏi tốt:

> Khi người dùng tìm mã đơn hàng không tồn tại, API cần trả 404 hay trả 200 với danh sách rỗng? Hành vi nào là contract chính thức cho client?

Không hỏi chung chung “yêu cầu này có rõ không?”. Hãy đưa ra lựa chọn và tác động để owner quyết định nhanh.

Trong lúc chờ, đánh dấu test blocked hoặc expected pending clarification. Nếu vẫn cần test kỹ thuật, ghi rõ đó là exploratory check hoặc assumption-based test và không dùng nó làm bằng chứng acceptance chính thức.

## 27. Quản lý assumption và quyết định tạm thời

Đôi khi dự án phải tiếp tục trước khi mọi chi tiết được chốt. Assumption có thể dùng để chuẩn bị test, nhưng phải được quản lý:

- Assumption ID.
- Nội dung giả định.
- Lý do và nguồn gợi ý.
- Người chịu trách nhiệm xác nhận.
- Ngày cần xác nhận.
- Test case bị ảnh hưởng.
- Rủi ro nếu assumption sai.
- Trạng thái: pending, confirmed, rejected hoặc expired.

Ví dụ:

~~~text
ASM-ORD-004
Assumption: duplicate payment callback is idempotent.
Reason: integration design describes a retrying payment provider.
Owner: payment domain owner
Affected tests: TC-ORD-044, TC-ORD-045
Risk if wrong: duplicate order confirmation or ledger entry
Status: pending confirmation
~~~

Không để assumption pending tồn tại mãi như requirement chính thức. Khi owner xác nhận, chuyển thành business rule/AC; khi bác bỏ, cập nhật test và lưu decision history.

## 28. Xử lý nhiều nguồn hành vi trong cùng một luồng

Một luồng end-to-end có thể đi qua UI, API gateway, service, database, queue và notification provider. Không phải tất cả kết quả đều do một requirement duy nhất quy định.

Tách expected theo boundary:

| Boundary | Nguồn chuẩn | Expected |
|---|---|---|
| UI | UX spec/AC | Thông báo và trạng thái hiển thị |
| API | OpenAPI/contract | Status, response schema và error |
| Domain service | Business rule | State transition và invariant |
| Database | Data model/transaction requirement | Persistence, uniqueness, rollback |
| Event broker | Event contract | Schema, key, delivery semantics |
| Notification | Notification policy | Kênh, nội dung, thời điểm và recipient |

Một test end-to-end có thể xác nhận luồng tổng thể, nhưng khi fail nên biết boundary nào không đạt expected. Contract test hoặc component test có thể kiểm tra từng boundary với độ chính xác cao hơn.

Không dùng expected của UI để suy ra expected của database nếu hai lớp có consistency hoặc mapping khác nhau.

## 29. Version hóa expected result

Expected result phải gắn với phiên bản nguồn chuẩn:

- Requirement ID và revision.
- Acceptance criteria revision.
- Contract/schema version.
- Business rule effective date.
- UX spec/design revision.
- Test case revision.
- Product build/commit.

Khi requirement đổi, không sửa expected cũ mà không lưu lịch sử. Ghi thay đổi nào làm expected thay đổi, test nào bị ảnh hưởng và từ build nào quy tắc mới có hiệu lực.

Nếu hai release phải hỗ trợ behavior khác nhau, expected có thể phụ thuộc API version, feature flag hoặc effective date. Ghi điều kiện đó rõ ràng thay vì làm một test có expected không xác định theo môi trường.

## 30. Quản lý change impact

Khi requirement hoặc hành vi đã thống nhất thay đổi:

1. Xác định requirement/AC/rule/contract revision cũ và mới.
2. Tìm các test case liên kết trực tiếp và gián tiếp.
3. Xác định fixture, helper, mock và oracle bị ảnh hưởng.
4. Xác định report/defect mở đang dựa trên expected cũ.
5. Cập nhật expected result và test data.
6. Review test mới với requirement owner.
7. Chạy regression liên quan.
8. Ghi build/release mà behavior mới có hiệu lực.
9. Lưu traceability và quyết định đóng/mở defect.

Không chỉ sửa một assertion đang fail. Có thể nhiều test dùng chung rule và cần cập nhật đồng bộ; cũng có thể chỉ một phiên bản API thay đổi.

## 31. Expected result trong defect report

Khi ghi defect, expected phải chỉ ra hành vi được thống nhất ở đâu:

~~~text
Defect: BUG-214
Summary: Duplicate confirmation event is emitted for one payment callback

Requirement: REQ-ORD-017, revision 4
Acceptance criterion: AC-ORD-017-03
Test case: TC-ORD-044

Precondition:
- Order ORD-TEST-44 is PENDING_PAYMENT.
- Payment callback PAY-TEST-44 is valid.

Action:
- Deliver the same callback twice with the same provider event ID.

Expected:
- One confirmation transition is recorded.
- No duplicate OrderConfirmed business event is emitted.

Actual:
- Two OrderConfirmed records are observed.

Evidence:
- run-8421 / attempt-1
- trace-payment-441
- event-diff-441.json
~~~

Đây là ví dụ minh họa. Expected trong defect phải lấy từ rule idempotency đã được xác nhận. Nếu behavior chưa được quy định, defect nên được ghi là requirement clarification hoặc product decision cần xử lý, không tự khẳng định implementation là sai.

## 32. Expected result và regression test

Regression test bảo vệ hành vi đã được thống nhất qua các thay đổi. Để test có giá trị lâu dài:

- Liên kết với requirement/AC/rule có owner.
- Ghi version và điều kiện áp dụng.
- Có expected độc lập, không phụ thuộc implementation hiện tại.
- Có dữ liệu xác định và reset được.
- Assertion chỉ kiểm tra behavior cần bảo vệ.
- Có evidence khi fail.
- Được review khi requirement thay đổi.

Nếu test không còn requirement hoặc decision nào hỗ trợ, cần tìm hiểu lịch sử và mục đích trước khi xóa. Có thể test đang bảo vệ behavior quan trọng chưa được tài liệu hóa; cần đưa behavior đó về nguồn chuẩn trước khi quyết định.

## 33. Expected result và flaky test

Expected không ổn định hoặc thiếu điều kiện có thể tạo flaky test:

- Dùng thời gian thực thay vì fixed clock.
- Dùng random data nhưng expected cố định.
- Không xác định thứ tự khi collection không có ordering guarantee.
- Chờ event theo thời gian tùy tiện.
- Đọc replica trước khi consistency window kết thúc.
- Dùng dữ liệu chung bị test khác thay đổi.
- Dựa vào locale/timezone của runner.

Để giảm flaky behavior:

1. Xác định guarantee thực tế của hệ thống.
2. Dùng fixed seed/clock hoặc data fixture khi phù hợp.
3. Assert invariant thay vì thứ tự không được đảm bảo.
4. Poll theo điều kiện có deadline được phê duyệt.
5. Cô lập dữ liệu và resource.
6. Ghi attempt và môi trường khi failure.
7. Không tăng timeout chỉ để che một behavior chưa rõ.

Nếu requirement cho phép kết quả nằm trong một khoảng hoặc eventual consistency, expected phải mô tả khoảng đó. Test không nên áp một giá trị duy nhất khi contract không bảo đảm.

## 34. Expected result cho test dựa trên dữ liệu chuẩn

Với báo cáo, tính toán, migration hoặc phân tích dữ liệu, cần quản lý oracle/data set:

- Dataset ID và version.
- Nguồn dữ liệu và quyền sử dụng.
- Expected output hoặc checksum nếu phù hợp.
- Quy tắc transform và rounding.
- Cách xử lý null, duplicate và missing data.
- Mức sai số cho phép.
- Cách tạo lại dataset.

Golden file có thể hữu ích nhưng phải có nguồn chuẩn và quy trình review. Không cập nhật golden file tự động chỉ vì actual thay đổi; phải xác minh thay đổi đó phù hợp với requirement trước khi chấp nhận.

Với số thực, xác định tolerance tuyệt đối hoặc tương đối theo domain. Với dữ liệu thời gian, xác định timezone/precision. Với output không deterministic, so sánh invariant hoặc schema thay vì byte-for-byte nếu specification cho phép.

## 35. Expected result cho test manual và exploratory

Manual test không có nghĩa expected có thể chỉ dựa trên cảm nhận. Trước khi thực hiện, ghi:

- Mục tiêu và requirement/AC liên quan.
- Preconditions và dữ liệu.
- Hành động.
- Expected behavior hoặc rubric.
- Điều quan sát được.
- Bằng chứng.
- Người xác nhận khi cần đánh giá định tính.

Exploratory testing có thể chưa có expected chi tiết trước khi bắt đầu. Trong trường hợp đó, ghi charter, giả thuyết và tiêu chí dừng; khi phát hiện behavior quan trọng, xác minh với owner rồi chuyển thành requirement hoặc decision có thể truy vết. Không biến mọi bất ngờ trong exploratory session thành defect nếu chưa biết behavior được mong đợi.

## 36. Vai trò và trách nhiệm xác nhận expected

Expected result có thể cần nhiều vai trò:

| Vai trò | Trách nhiệm thường gặp |
|---|---|
| Product owner | Xác nhận behavior sản phẩm và acceptance |
| Business/domain owner | Xác nhận rule, state và ngoại lệ |
| UX/content owner | Xác nhận nội dung, interaction và accessibility intent |
| API/service owner | Xác nhận contract và error semantics |
| Architect | Xác nhận quyết định kỹ thuật và boundary |
| Security/privacy owner | Xác nhận allow/deny, data handling và policy |
| QA/test analyst | Chuyển nguồn chuẩn thành testable expected, traceability và evidence |
| Developer | Xác nhận implementation detail và cách quan sát, đề xuất clarification |

Người viết test có thể đề xuất cách đo và chỉ ra mâu thuẫn, nhưng không tự phê duyệt business behavior ngoài quyền hạn của mình. Ghi người quyết định và thời điểm xác nhận để các nhóm sau hiểu cơ sở của expected.

## 37. Mẫu ghi expected result có traceability

Mẫu sau có thể dùng trong test management hoặc YAML/JSON metadata:

~~~yaml
test_case:
  id: TC-ORD-042
  title: Confirm order after successful payment
  requirement:
    id: REQ-ORD-017
    revision: 4
    status: approved
  acceptance_criteria:
    - id: AC-ORD-017-01
      revision: 2
  decision:
    id: DEC-PAY-006
    revision: 1
  preconditions:
    - order_status: PENDING_PAYMENT
    - payment_status: VERIFIED
  action:
    event: process_payment_confirmation
  expected:
    - observation: order_status
      operator: equals
      value: CONFIRMED
    - observation: confirmation_event_count
      operator: equals
      value: 1
  oracle:
    source: approved_domain_contract
    observation_points:
      - order_test_api
      - event_test_sink
  evidence:
    required:
      - api_response
      - order_state_snapshot
      - event_record
~~~

Đây là cấu trúc tham khảo. Tên field, enum và revision phải theo công cụ quản lý test/requirement của tổ chức. Không dùng mẫu YAML thay cho nguồn chuẩn; trường requirement và decision vẫn cần trỏ tới record có thẩm quyền.

## 38. Quy trình review expected result trước khi chạy

Trước khi đưa test vào suite hoặc quality gate, review:

1. Có requirement/AC/rule/contract ID không?
2. Nguồn có trạng thái approved và còn hiệu lực không?
3. Expected có điều kiện ban đầu rõ không?
4. Expected có thể quan sát/đo được không?
5. Oracle có độc lập và đúng boundary không?
6. Có negative, boundary và side effect cần kiểm tra không?
7. Thời gian, tolerance và ordering có nguồn xác nhận không?
8. Test data có tái tạo được không?
9. Có link tới evidence khi fail không?
10. Ai chịu trách nhiệm xác nhận khi có ambiguity?

Review không chỉ kiểm tra câu chữ. Hãy thử mô phỏng một lần fail: người khác có thể xác định expected lấy từ đâu, actual lấy ở đâu và tại sao hai giá trị khác nhau không?

## 39. Troubleshooting khi expected không khớp

| Triệu chứng | Nguyên nhân có thể | Hành động |
|---|---|---|
| Test fail nhưng product owner nói behavior đúng | Expected dựa trên tài liệu cũ | Kiểm tra revision và decision mới |
| Hai test có expected khác nhau cho cùng behavior | Nguồn hoặc interpretation không thống nhất | So sánh traceability, thống nhất AC/rule |
| Test pass dù defect tồn tại | Oracle dùng cùng logic lỗi với product | Tạo oracle độc lập hoặc test invariant |
| Test flaky ở thời gian xử lý | Expected không mô tả consistency/deadline | Xác minh SLA và wait condition |
| Test fail trên một môi trường | Preconditions/configuration khác | So sánh environment và feature flags |
| Defect không được chấp nhận | Expected không có nguồn chuẩn | Bổ sung requirement/AC/decision reference |
| Golden file thay đổi liên tục | Chưa xác định biến thể được phép | Xác minh output contract và tolerance |
| Regression fail sau change request | Test vẫn tham chiếu revision cũ | Phân tích change impact và cập nhật mapping |
| Không biết ai quyết định behavior | Thiếu owner/approval record | Ghi decision owner và trạng thái phê duyệt |
| Actual đúng nhưng assertion sai | Observation point hoặc mapping sai | Kiểm tra oracle và test implementation |

Không sửa assertion ngay khi test fail. Trước hết xác định requirement còn hiệu lực, actual có đáng tin và test đang quan sát đúng boundary hay không.

## 40. Những anti-pattern cần tránh

- **Lấy implementation hiện tại làm expected:** test sẽ hợp thức hóa cả defect.
- **Dùng câu requirement mơ hồ làm assertion:** không có tiêu chí pass/fail rõ.
- **Expected không có requirement/decision ID:** khó giải thích khi triage.
- **Sao chép expected từ test khác:** có thể mang theo assumption sai.
- **Dùng cùng function để tạo expected và actual:** lỗi chung có thể làm test vẫn pass.
- **Tự thêm threshold hoặc timeout:** biến giả định của tester thành tiêu chí sản phẩm.
- **Bỏ qua negative path:** chỉ xác nhận happy path, không kiểm tra từ chối và side effect.
- **Không ghi precondition/test data:** kết quả không thể tái hiện.
- **Gộp nhiều AC vào một assertion khó định vị:** failure không cho biết tiêu chí nào vi phạm.
- **Cập nhật golden file không review:** chấp nhận thay đổi chưa được xác nhận.
- **Coi deepest exception là root cause:** nhầm tín hiệu kỹ thuật với nguyên nhân nghiệp vụ.
- **Để assumption pending thành expected chính thức:** hành vi chưa được phê duyệt trở thành chuẩn ngầm.
- **Không version hóa expected:** regression không biết quy tắc nào áp dụng cho build nào.
- **Sửa test để pipeline xanh:** làm mất bằng chứng về behavior cần điều tra.

## 41. Checklist gắn expected result với nguồn chuẩn

**Nguồn và thẩm quyền**

- [ ] Expected trỏ tới requirement, acceptance criterion, business rule, contract hoặc decision có ID.
- [ ] Nguồn có revision/version, owner và trạng thái phê duyệt.
- [ ] Đã kiểm tra các nguồn liên quan có mâu thuẫn hay không.
- [ ] Assumption và clarification được ghi riêng, có owner và deadline.

**Khả năng kiểm chứng**

- [ ] Preconditions, action và expected outcome rõ ràng.
- [ ] Expected có thể quan sát/đo được hoặc có rubric định tính được thống nhất.
- [ ] Expected bao gồm side effect, error path và boundary cần thiết.
- [ ] Tolerance, timeout, ordering và consistency có nguồn xác nhận.
- [ ] Oracle không chỉ lặp lại implementation logic.

**Traceability và vận hành**

- [ ] Requirement/AC liên kết với test case và assertion tương ứng.
- [ ] Run/build/commit và evidence được ghi lại.
- [ ] Defect chỉ ra expected, actual và nguồn chuẩn.
- [ ] Mỗi attempt giữ kết quả và bằng chứng riêng.
- [ ] Requirement change có impact analysis và regression update.
- [ ] Expected cũ được lưu lịch sử, không bị ghi đè không dấu vết.

Gắn expected result với yêu cầu hoặc hành vi đã thống nhất giúp test suite đo đúng điều sản phẩm cam kết. Hãy xác định nguồn chuẩn và revision trước khi viết assertion, chuyển yêu cầu thành điều kiện quan sát được, liên kết từng tiêu chí với test và evidence, đồng thời xử lý ambiguity qua owner có thẩm quyền. Khi requirement thay đổi, cập nhật expected có kiểm soát và giữ lịch sử truy vết; như vậy failure report mới chỉ ra được khoảng cách giữa hành vi thực tế và điều tổ chức đã thống nhất.

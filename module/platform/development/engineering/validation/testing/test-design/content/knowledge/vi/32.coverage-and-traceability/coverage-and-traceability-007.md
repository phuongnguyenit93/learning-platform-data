# Nhận diện test không liên kết với nhu cầu hoặc rủi ro rõ ràng

Một bộ test có thể có hàng nghìn test case và tỷ lệ pass cao nhưng vẫn bỏ sót những điều quan trọng. Một số test không còn gắn với yêu cầu nào; một số chỉ kiểm tra chi tiết implementation; một số được giữ lại sau khi tính năng đã thay đổi; trong khi các rủi ro lớn như thanh toán trùng, phân quyền sai hoặc mất dữ liệu lại chưa có test bảo vệ.

Vấn đề này không thể giải quyết chỉ bằng cách đếm số lượng test hoặc đo code coverage. Cần biết mỗi test tồn tại để bảo vệ nhu cầu, quy tắc, hợp đồng hoặc rủi ro nào; và ngược lại, mỗi nhu cầu hoặc rủi ro quan trọng có bằng chứng kiểm thử nào.

**Test không liên kết** là test không thể giải thích được mục đích của nó bằng một yêu cầu, quy tắc nghiệp vụ, tiêu chí chất lượng, hợp đồng kỹ thuật hoặc rủi ro có liên quan. Test cũng có thể mất liên kết theo thời gian khi requirement bị thay đổi, xóa, thay thế hoặc khi test được sao chép mà không cập nhật traceability.

Trong **VALIDATION_TESTING_TEST_DESIGN**, mục tiêu là biến yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, kỳ vọng và khả năng truy vết rõ ràng. Bài viết này hướng dẫn cách phát hiện test mồ côi, test trùng lặp hoặc chỉ kiểm tra implementation; đối chiếu test với requirement và risk; tìm khoảng trống kiểm thử; rồi quyết định cách xử lý dựa trên bằng chứng.

## 1. Vì sao cần liên kết test với nhu cầu và rủi ro?

Test tồn tại để cung cấp bằng chứng về một điều cần được bảo vệ. Nếu không biết điều đó là gì, nhóm khó đánh giá:
- Test còn phù hợp với sản phẩm hiện tại không.
- Test có đang kiểm tra đúng quy tắc hoặc điều kiện không.
- Một test khác đã bảo vệ cùng mục tiêu chưa.
- Rủi ro quan trọng nào chưa được kiểm tra.
- Khi requirement thay đổi, test nào cần xem xét lại.
- Một test fail có ảnh hưởng tới người dùng hoặc hoạt động vận hành nào.

Liên kết có ý nghĩa giúp trả lời hai chiều:

1. **Từ test tới nhu cầu/rủi ro:** vì sao test này cần tồn tại và nó cung cấp bằng chứng gì?
2. **Từ nhu cầu/rủi ro tới test:** có test nào bảo vệ điều này, ở mức nào và kết quả gần nhất ra sao?

~~~text
Requirement / business rule / NFR
                 |
                 v
          Risk and impact
                 |
                 v
       Test condition / test case
                 |
                 v
         Automated or manual test
                 |
                 v
       Execution result and evidence
                 |
                 +------> Risk decision / release decision
~~~

Không phải mọi test đều phải liên kết trực tiếp với một user story. Một test có thể bảo vệ yêu cầu bảo mật, vận hành, kiến trúc, hợp đồng API hoặc một rủi ro kỹ thuật. Điều quan trọng là phải xác định được nguồn mục đích và giải thích mối liên hệ.

## 2. Phân biệt test không có liên kết với test có liên kết yếu

Có ba tình huống thường bị nhầm lẫn:

- **Không có liên kết:** không tìm được requirement, quy tắc, NFR, contract hoặc risk phù hợp.
- **Có liên kết nhưng yếu:** test trỏ tới một epic hoặc tài liệu quá rộng, không cho biết điều kiện hay tiêu chí nào được bảo vệ.
- **Có liên kết nhưng đã lỗi thời:** requirement từng đúng nhưng hiện đã bị thay thế, hủy hoặc thay đổi mà test chưa được cập nhật.

Ví dụ:

| Test | Liên kết hiện có | Vấn đề |
|---|---|---|
| test_checkout | Không có | Không biết hành vi nào được xác minh |
| test_order_api_returns_200 | Story “Cải thiện đơn hàng” | Link quá rộng; không nêu contract hay rule |
| test_discount_for_member | Requirement giảm giá phiên bản cũ | Requirement đã đổi ngưỡng nhưng test vẫn dùng dữ liệu cũ |
| test_database_index_exists | Không có story nghiệp vụ | Có thể vẫn có giá trị nếu liên kết được với NFR hiệu năng hoặc quyết định kiến trúc |
| test_payment_is_not_duplicated | Requirement idempotency và risk thanh toán trùng | Liên kết có mục tiêu và hậu quả rõ |

Một test không có link trong hệ thống quản lý requirement chưa đủ để kết luận nó không có giá trị. Cần tìm nguồn mục đích thực tế trước khi quyết định xóa hoặc bỏ qua.

## 3. Các dấu hiệu nhận diện test không liên kết

### 3.1. Không giải thích được test bảo vệ điều gì

Tên test chung chung, mô tả rỗng hoặc assertion không thể hiện mục đích là dấu hiệu đầu tiên.

Ví dụ:
- test_01
- test_success
- test_api
- should_work
- test_repository_method

Các tên này không nói rõ actor, điều kiện, hành vi hoặc kết quả mong đợi. Tuy nhiên, chỉ đổi tên test cũng không tạo ra traceability nếu chưa xác định requirement hoặc risk.

### 3.2. Test chỉ kiểm tra chi tiết nội bộ

Một test có thể assert:
- Một private method được gọi.
- Một biến nội bộ có giá trị cụ thể.
- Một câu SQL được tạo đúng chuỗi.
- Một class cụ thể được khởi tạo.
- Một thứ tự gọi hàm không được công bố trong contract.

Những assertion đó có thể hợp lệ khi mục tiêu là kiểm tra một adapter hoặc giao thức nội bộ có hợp đồng rõ. Nhưng nếu không có mục tiêu kỹ thuật tương ứng, test có thể đang khóa implementation mà không bảo vệ nhu cầu nào.

Câu hỏi review hữu ích:

> Nếu implementation được refactor nhưng hành vi và contract vẫn giữ nguyên, test có nên tiếp tục pass không?

Nếu câu trả lời là có nhưng test lại fail vì tên hàm hoặc cấu trúc class thay đổi, cần xem lại mức assertion và mục tiêu của test.

### 3.3. Test còn tồn tại sau khi requirement bị thay đổi

Dấu hiệu:
- Story hoặc requirement đã đóng, hủy hoặc thay thế.
- Ngưỡng nghiệp vụ trong test khác tài liệu hiện tại.
- Test vẫn kiểm tra field đã bị loại bỏ.
- Test dùng trạng thái không còn tồn tại.
- Test mô phỏng workflow cũ không còn được sản phẩm hỗ trợ.
- Test liên kết tới requirement đã chuyển trạng thái deprecated.

Không nên xóa test ngay chỉ vì requirement cũ đã đóng. Requirement có thể đã được hoàn thành và test vẫn cần bảo vệ hành vi. Cần phân biệt requirement đã hoàn thành với requirement đã bị hủy hoặc thay thế.

### 3.4. Test trùng lặp hoặc có phạm vi không rõ

Hai test có tên khác nhau nhưng cùng input, cùng action, cùng oracle và cùng risk có thể đang kiểm tra cùng một điều. Ngược lại, hai test có vẻ giống nhau có thể bảo vệ các boundary khác nhau.

Hãy so sánh:
- Requirement và rule.
- Preconditions và dữ liệu.
- Boundary hoặc state transition.
- Oracle và side effect.
- Tầng kiểm thử.
- Failure mode được phát hiện.

Không kết luận trùng lặp chỉ dựa trên tên test hoặc cùng một endpoint.

### 3.5. Test pass nhưng không thể phát hiện lỗi liên quan

Một test có thể có link requirement nhưng assertion quá yếu. Ví dụ requirement yêu cầu tổng tiền đơn hàng phải tính đúng discount, tax và shipping, trong khi test chỉ assert response status là 200. Link tồn tại nhưng test không cung cấp bằng chứng cho quy tắc đó.

Đây là **liên kết hình thức**: test có metadata nhưng không thực sự kiểm chứng nội dung được liên kết.

## 4. Phân loại test thiếu liên kết

Phân loại giúp chọn cách điều tra và xử lý phù hợp.

| Loại | Đặc điểm | Hành động cần xem xét |
|---|---|---|
| Orphan test | Không có nguồn requirement hoặc risk | Tìm tác giả, lịch sử và mục đích |
| Stale test | Liên kết trỏ tới yêu cầu đã thay đổi hoặc thay thế | Cập nhật mapping hoặc retire |
| Weakly linked test | Link quá rộng hoặc không chỉ ra criterion | Bổ sung rule/acceptance criterion cụ thể |
| Implementation-only test | Chỉ kiểm tra nội bộ mà không có contract hoặc risk rõ | Xác định mục tiêu kỹ thuật hoặc thiết kế lại |
| Duplicate test | Trùng mục tiêu, dữ liệu và oracle với test khác | So sánh evidence rồi hợp nhất nếu an toàn |
| Mis-scoped test | Test ở tầng không phù hợp hoặc bao phủ quá rộng | Tách test theo mục tiêu và boundary |
| False-confidence test | Có link nhưng assertion không đủ mạnh | Cải thiện oracle và dữ liệu |
| Uncovered requirement | Có requirement nhưng chưa có test phù hợp | Thiết kế test hoặc ghi nhận quyết định chấp nhận rủi ro |
| Uncovered risk | Có risk nhưng chưa có bằng chứng kiểm tra hoặc kiểm soát | Bổ sung test, monitoring hoặc mitigation phù hợp |

Một test có thể thuộc nhiều loại. Ví dụ test cũ vừa stale vừa implementation-only. Ghi nhận các vấn đề riêng giúp tránh một quyết định xử lý quá đơn giản.

## 5. Liên kết requirement, test condition và risk

Một test nên có đường truy vết đủ cụ thể để người review hiểu mối quan hệ.

### 5.1. Từ requirement tới test

Requirement cần được phân rã thành các điều kiện có thể kiểm tra:
- Actor hoặc hệ thống nào thực hiện.
- Trạng thái ban đầu.
- Input và dữ liệu tham chiếu.
- Điều kiện hoặc guard.
- Hành động.
- Expected response hoặc state.
- Invariant và side effect.
- Ngoại lệ và giới hạn.

Ví dụ requirement:

> Thành viên đang hoạt động được giảm 10% khi subtotal trước giảm giá từ 500.000 đồng trở lên.

Có thể phân rã:
- BR-PRICE-01: membership phải ACTIVE.
- BR-PRICE-02: subtotal phải lớn hơn hoặc bằng 500.000 đồng.
- BR-PRICE-03: discount rate bằng 10%.
- BR-PRICE-04: khách không đủ điều kiện không nhận member discount.

Từ các rule này, tạo test cho member active dưới ngưỡng, đúng ngưỡng, trên ngưỡng, guest và member expired. Mỗi test cần assertion xác minh discount amount hoặc final total theo quy tắc làm tròn.

### 5.2. Từ risk tới test

Risk mô tả một sự kiện không mong muốn, nguyên nhân và hậu quả. Test cần xác định failure mode nào có thể phát hiện hoặc ngăn chặn rủi ro đó.

Ví dụ:
- Risk: payment request bị retry sau timeout và provider đã xử lý giao dịch.
- Hậu quả: khách bị thu tiền hai lần.
- Control: idempotency key và khả năng tra cứu kết quả.
- Test: provider xử lý thành công nhưng response bị mất; retry cùng key; xác minh chỉ có một giao dịch.

Không phải mọi risk đều được giải quyết bằng test. Một số risk cần thiết kế kiểm soát, monitoring, backup, quy trình vận hành hoặc chấp nhận rủi ro có chủ đích. Khi đó, traceability cần trỏ tới mitigation và bằng chứng phù hợp.

## 6. Xây dựng ma trận truy vết hai chiều

Ma trận truy vết giúp nhìn ra test không có mục đích và requirement/risk chưa được bảo vệ. Có thể bắt đầu bằng các cột sau:

| Trường | Mô tả |
|---|---|
| Requirement ID | ID requirement, rule, NFR hoặc contract |
| Risk ID | ID rủi ro liên quan |
| Test Case ID | Định danh test case |
| Automated Test ID | Tên test hoặc định danh trong framework |
| Test level | Unit, component, API, integration, UI, E2E... |
| Test objective | Điều test cần chứng minh |
| Oracle | Response, state, invariant, metric hoặc side effect |
| Priority | Mức ưu tiên theo risk |
| Status | Active, deprecated, blocked, manual, automated... |
| Evidence | Lần chạy, report, log, trace hoặc artifact |

Ví dụ:

| Requirement / Risk | Test ID | Mục tiêu | Oracle |
|---|---|---|---|
| BR-PRICE-02 | DISC-01 | Member active dưới ngưỡng không được giảm | Discount = 0 |
| BR-PRICE-02 | DISC-02 | Member active đúng ngưỡng được giảm | Discount = 10% |
| BR-PRICE-04 | DISC-04 | Guest không được nhận member discount | Discount = 0 |
| RISK-PAY-01 | PAY-07 | Retry sau response loss không thu tiền trùng | Một provider transaction |
| RISK-ORDER-03 | ORD-12 | Event không mất sau DB commit khi broker lỗi | Outbox được phát lại |
| NFR-API-01 | PERF-02 | API đáp ứng latency ở tải quy định | p95/p99 và error rate |

Ma trận cần cho phép đi cả hai chiều:
- Requirement không có test nào liên kết.
- Test không có requirement hoặc risk nào liên kết.
- Risk quan trọng chỉ được liên kết với test yếu.
- Test có liên kết nhưng không có lần chạy hoặc evidence.
- Requirement được test ở một tầng nhưng boundary cần thiết chưa được xác minh.

## 7. Phát hiện test mồ côi bằng cách review

Có thể thực hiện theo từng bước, bắt đầu từ danh sách test hiện có và metadata sẵn có.

### 7.1. Thu thập danh sách test

Với mỗi test, ghi:
- Test ID hoặc fully qualified name.
- File và suite.
- Tầng kiểm thử.
- Mô tả, tag hoặc link requirement hiện có.
- Dữ liệu và precondition.
- Assertion chính.
- Lịch sử pass/fail hoặc lần chạy gần nhất.
- Owner nếu có.

Không nên chỉ dựa vào tên test. Cần đọc setup, action và assertion để hiểu mục tiêu thật.

### 7.2. Kiểm tra link có tồn tại và còn hợp lệ

Xác minh:
- Requirement ID có tồn tại không.
- Requirement có bị hủy, thay thế hoặc deprecated không.
- Test có đúng với acceptance criteria hiện tại không.
- Link có trỏ tới đúng phiên bản hoặc revision không.
- Risk ID có mô tả hậu quả và mitigation liên quan không.

Một link bị hỏng có thể do đổi ID hoặc di chuyển tài liệu. Tìm nguồn thay thế trước khi kết luận test không còn mục đích.

### 7.3. Đọc test như một reviewer độc lập

Đặt các câu hỏi:
- Test này mô phỏng actor hoặc hệ thống nào?
- Điều kiện nào làm nhánh được thực thi?
- Expected result cụ thể là gì?
- Nếu quy tắc bị vi phạm, assertion nào sẽ fail?
- Test phát hiện failure mode hoặc risk nào?
- Kết quả có thể quan sát ở boundary nào?
- Test đang kiểm tra behavior hay chỉ implementation detail?

Nếu không trả lời được, đánh dấu cần điều tra thay vì tự gán một requirement gần giống.

### 7.4. Kiểm tra test trùng

So sánh test theo objective, precondition, input class, action, oracle và risk. Có thể nhóm các test cùng endpoint hoặc cùng feature để review, nhưng cùng endpoint không có nghĩa là cùng mục tiêu.

Ví dụ hai test đều gọi POST /orders:
- Một test kiểm tra customer không thể đặt đơn cho tenant khác.
- Một test kiểm tra request trùng idempotency key không tạo đơn thứ hai.

Hai test này bảo vệ hai risk khác nhau và không nên gộp chỉ vì cùng endpoint.

## 8. Nhận diện requirement và risk chưa được bao phủ

Traceability không chỉ tìm test thừa. Nó còn phát hiện test thiếu.

### 8.1. Requirement chưa có test

Một requirement có thể chưa được kiểm tra nếu:
- Không có Test Case ID liên kết.
- Chỉ có test ở happy path nhưng thiếu negative path.
- Không có test cho boundary hoặc tổ hợp điều kiện.
- Test chỉ kiểm tra response mà không xác minh state.
- Test không đi qua dependency boundary cần thiết.
- Acceptance criterion quan trọng chưa có oracle.

### 8.2. Risk chưa có bằng chứng

Ví dụ risk và khoảng trống:

| Risk | Bằng chứng đang có | Khoảng trống cần xem xét |
|---|---|---|
| Thanh toán trùng | Unit test mock provider | Integration test cho idempotency xuyên boundary |
| Oversell | Test tuần tự | Test concurrency với nhiều request cùng lúc |
| Mất event | Test publish thành công | Fault test sau DB commit khi broker unavailable |
| Lộ dữ liệu tenant | Test role thông thường | Test truy cập chéo tenant và object ID |
| Job bị mất khi worker restart | Test happy path | Restart tại checkpoint và kiểm tra recovery |
| API chậm khi tải cao | Unit test logic | Load test với workload và percentile đã định nghĩa |

Không nên kết luận risk được bảo vệ chỉ vì một test có tên tương tự. Cần xác minh test thật sự tạo điều kiện và quan sát hậu quả mà risk mô tả.

## 9. Coverage metric không thay thế traceability

Code coverage, requirement coverage và risk coverage đo các khía cạnh khác nhau.

| Loại coverage | Câu hỏi trả lời | Giới hạn |
|---|---|---|
| Line coverage | Dòng code nào đã được thực thi? | Không chứng minh assertion đúng |
| Branch coverage | Nhánh điều kiện nào đã chạy? | Không chứng minh mọi business rule được bảo vệ |
| Function coverage | Hàm nào đã được gọi? | Không nói được test có oracle hữu ích |
| Requirement coverage | Requirement/criterion nào có test liên quan? | Link có thể yếu hoặc test không đủ mạnh |
| Risk coverage | Risk nào có bằng chứng kiểm thử hoặc mitigation? | Chất lượng evidence và mức residual risk vẫn cần review |
| Test result coverage | Test nào có kết quả chạy trong build/release? | Test pass không chứng minh test có liên quan |

Ví dụ:
- 95% line coverage vẫn có thể bỏ sót rule phân quyền.
- 100% requirement có link test vẫn có thể tạo cảm giác an toàn giả nếu tất cả test chỉ assert status 200.
- 80% risk được liên kết với test không có nghĩa 80% tổng rủi ro đã được kiểm soát.

### 9.1. Định nghĩa mẫu số rõ ràng

Khi báo cáo requirement coverage, cần nói rõ:
- Requirement nào thuộc phạm vi đo.
- Requirement đã hủy hoặc ngoài phạm vi có được loại không.
- Một requirement cần một hay nhiều test để được coi là covered.
- Test manual có được tính không.
- Test bị blocked hoặc chưa chạy có được tính là có liên kết nhưng chưa có evidence không.
- Một test có thể bảo vệ nhiều requirement trong trường hợp nào.

Có thể dùng các trạng thái:
- **Unlinked:** chưa có test liên kết.
- **Linked:** có test được mapping.
- **Verified:** test đã chạy và oracle phù hợp đã pass.
- **Failed:** test đã chạy và phát hiện vi phạm.
- **Blocked:** chưa thể thu bằng chứng.
- **Accepted risk:** chưa có test/mitigation đủ, nhưng có quyết định chấp nhận rủi ro được ghi nhận.

Không gộp Linked và Verified thành một tỷ lệ duy nhất.

## 10. Phân biệt traceability với test coverage

Traceability là khả năng lần theo quan hệ giữa requirement, risk, test case, automation và evidence. Coverage là mức độ các phần tử thuộc phạm vi được kiểm tra hoặc được thực thi theo một định nghĩa.

Một test có thể có traceability tốt nhưng coverage vẫn thiếu vì chỉ kiểm tra một lớp tương đương. Một suite có code coverage cao nhưng traceability yếu vì không biết các nhánh code đang bảo vệ quy tắc nào.

Ví dụ:
- Requirement: chỉ chủ sở hữu đơn được hủy đơn ở trạng thái PENDING.
- Test A: chủ sở hữu hủy đơn PENDING thành công.
- Test B: người khác không thể hủy đơn.
- Test C: chủ sở hữu không thể hủy đơn đã SHIPPED.

Nếu chỉ có Test A, requirement có link nhưng các điều kiện quyền và trạng thái chưa được bao phủ. Cần liên kết từng test condition hoặc nhóm test với criterion tương ứng.

## 11. Đánh giá chất lượng của một liên kết

Không phải link nào cũng có giá trị như nhau. Có thể dùng các câu hỏi sau để review:

1. **Specificity:** link có chỉ ra requirement, rule, criterion hoặc risk cụ thể không?
2. **Relevance:** test có thực sự kiểm tra điều được liên kết không?
3. **Completeness:** test có kiểm tra đủ điều kiện và expected result quan trọng không?
4. **Independence:** oracle có đủ độc lập với logic đang kiểm tra không?
5. **Currency:** link còn đúng với phiên bản requirement hiện tại không?
6. **Evidence:** có kết quả chạy và artifact hỗ trợ kết luận không?
7. **Ownership:** có người hoặc nhóm chịu trách nhiệm duy trì test không?

Có thể ghi nhận mức liên kết:

| Mức | Mô tả | Ví dụ |
|---|---|---|
| Strong | Test xác minh criterion cụ thể bằng oracle phù hợp | Kiểm tra member tại đúng ngưỡng và discount amount |
| Partial | Có liên quan nhưng thiếu một số điều kiện hoặc oracle | Chỉ kiểm tra response có field discount |
| Weak | Link rộng hoặc gián tiếp, khó chứng minh | Link tới epic checkout |
| Stale | Requirement hoặc risk đã thay đổi | Test dùng ngưỡng cũ |
| None | Không xác định được nguồn mục đích | Test tên test_17 |

Đây là thang đánh giá nội bộ có thể tùy chỉnh, không phải chuẩn bắt buộc. Điều quan trọng là tiêu chí phải nhất quán giữa reviewer.

## 12. Ví dụ phân tích một bộ test checkout

Giả sử luồng checkout có các nhu cầu và risk sau:

- BR-01: Thành viên active đủ điều kiện nhận discount khi subtotal đạt ngưỡng.
- BR-02: Guest không nhận member discount.
- BR-03: Đơn không được xác nhận nếu thanh toán chưa thành công.
- RISK-01: Retry sau timeout có thể thu tiền trùng.
- RISK-02: Hai request đồng thời có thể vượt tồn kho.
- RISK-03: Event OrderPaid có thể mất sau khi database commit.

Danh sách test hiện có:

| Test ID | Nội dung hiện tại | Nhận định ban đầu |
|---|---|---|
| T-01 | POST order trả 201 | Link yếu nếu chỉ kiểm tra status |
| T-02 | Member subtotal 500.000 nhận discount | Có thể bảo vệ BR-01 nếu kiểm tra đúng rate/amount |
| T-03 | Gọi hàm applyDiscount | Có thể implementation-only |
| T-04 | Guest subtotal 500.000 không nhận discount | Bảo vệ BR-02 nếu fixture là guest thật |
| T-05 | Payment mock trả SUCCESS | Chỉ kiểm tra nhánh xử lý mock; chưa chứng minh idempotency |
| T-06 | Test timeout payment, retry cùng key | Có thể bảo vệ RISK-01 nếu xác minh một provider transaction |
| T-07 | Tạo đơn tuần tự với tồn kho 1 | Không chứng minh chống oversell đồng thời |
| T-08 | Broker publish thành công | Không kiểm tra RISK-03 khi broker unavailable |
| T-09 | test_helper_returns_value | Chưa xác định được mục đích |

Ma trận liên kết:

| Test | Requirement/risk | Mức liên kết | Khoảng trống |
|---|---|---|---|
| T-01 | Chưa xác định | Weak | Cần xác minh body, state và criterion |
| T-02 | BR-01 | Strong nếu oracle đúng | Kiểm tra thêm dưới/trên ngưỡng nếu chưa có |
| T-03 | Chưa xác định | None/Weak | Tìm contract nội bộ hoặc retire |
| T-04 | BR-02 | Strong nếu fixture và assertion đúng | Xác minh guest không có membership |
| T-05 | BR-03 | Partial | Cần kiểm tra order state và payment boundary |
| T-06 | RISK-01 | Strong nếu provider reference được kiểm tra | Kiểm tra cả response loss sau provider commit |
| T-07 | RISK-02 | Partial | Thiếu concurrent requests |
| T-08 | RISK-03 | Partial | Thiếu broker failure sau DB commit |
| T-09 | Chưa xác định | None | Điều tra lịch sử và tác dụng |

Kết quả review không phải là xóa ngay T-03 và T-09. Cần xác minh liệu chúng có bảo vệ contract, invariant hoặc risk kỹ thuật nào không. Đồng thời, T-07 và T-08 cho thấy các test có tên liên quan risk nhưng chưa đủ điều kiện để chứng minh risk được kiểm soát.

## 13. Quyết định xử lý test không liên kết

Sau khi điều tra, mỗi test nên có một quyết định rõ ràng.

| Quyết định | Khi nào dùng | Việc cần làm |
|---|---|---|
| Link | Test hợp lệ nhưng thiếu metadata | Bổ sung requirement/risk ID và mô tả mục tiêu |
| Clarify | Mục tiêu có vẻ hợp lý nhưng chưa rõ | Trao đổi owner, xác định contract hoặc risk |
| Strengthen | Có liên kết nhưng assertion yếu | Bổ sung dữ liệu, oracle hoặc integration evidence |
| Split | Một test kiểm tra nhiều mục tiêu không liên quan | Tách test để mỗi mục tiêu có kết quả rõ |
| Merge | Test thực sự trùng objective và oracle | Hợp nhất sau khi xác nhận không mất coverage |
| Move | Test đang ở tầng không phù hợp | Chuyển hoặc bổ sung test ở tầng phù hợp |
| Retire | Hành vi không còn được hỗ trợ và không còn risk cần bảo vệ | Xóa theo quy trình, cập nhật traceability |
| Keep as technical test | Test bảo vệ contract/invariant kỹ thuật | Gắn với architecture, API, operational hoặc technical risk |
| Manual / exploratory | Oracle cần phán đoán hoặc chưa tự động hóa ổn định | Ghi rõ test procedure và evidence |

### 13.1. Khi nào được retire?

Chỉ nên retire khi đã xác minh:
- Requirement đã bị hủy hoặc thay thế.
- Hành vi không còn nằm trong phạm vi sản phẩm.
- Risk liên quan đã được loại bỏ hoặc có mitigation khác.
- Không có test khác phụ thuộc vào fixture hoặc side effect của test này.
- Việc loại bỏ không làm mất coverage quan trọng.
- Quyết định có owner và lịch sử.

Không retire test chỉ vì nó thường xuyên fail, chậm hoặc khó bảo trì. Có thể test đang phát hiện một vấn đề thật hoặc đang kiểm tra một risk quan trọng.

## 14. Phát hiện test không liên kết trong CI và quy trình review

Có thể tự động phát hiện một số vấn đề bằng metadata và quy tắc repository:

- Test không có tag hoặc requirement ID.
- Requirement ID trong tag không tồn tại.
- Test liên kết tới requirement đã deprecated.
- Test không có owner hoặc mô tả.
- Test mới được thêm mà không có mapping.
- Requirement mới được merge nhưng chưa có test condition hoặc quyết định manual.
- Test bị skip quá lâu.
- Test có tên giống nhau hoặc nội dung gần trùng cần review.

CI có thể tạo báo cáo orphan test và broken links. Tuy nhiên, công cụ chỉ phát hiện thiếu metadata hoặc dấu hiệu cấu trúc; nó không thể tự kết luận test không có giá trị nghiệp vụ. Reviewer vẫn phải đọc objective, fixture và oracle.

### 14.1. Quy tắc kiểm tra metadata

Một test có thể khai báo:

~~~python
@pytest.mark.requirement("BR-PRICE-02")
@pytest.mark.risk("RISK-DISCOUNT-01")
def test_active_member_at_threshold_receives_discount():
    ...
~~~

Một bước CI có thể kiểm tra:
- Tag có đúng định dạng không.
- ID có tồn tại trong nguồn quản lý requirement/risk không.
- Link có trỏ tới trạng thái hợp lệ không.
- Test có bị thiếu metadata bắt buộc theo policy không.

Đoạn mã chỉ minh họa cách biểu diễn. Framework và hệ thống quản lý requirement của từng dự án có thể khác nhau.

## 15. Theo dõi thay đổi để tránh mất liên kết theo thời gian

Traceability không phải công việc chỉ làm một lần. Khi requirement, risk hoặc implementation thay đổi, mapping có thể bị lỗi thời.

Các trigger cần review:
- Requirement được sửa acceptance criteria.
- Feature được đổi tên, tách hoặc gộp.
- API contract thay đổi.
- NFR hoặc SLA thay đổi.
- Threat model hoặc risk register được cập nhật.
- Test được di chuyển, đổi tên hoặc hợp nhất.
- Một test bị disable hoặc quarantine.
- Thay đổi kiến trúc làm mất boundary cũ hoặc tạo boundary mới.

Trong review thay đổi, cần hỏi:
- Test nào đang bảo vệ requirement này?
- Dữ liệu và oracle còn phù hợp không?
- Có risk mới phát sinh không?
- Test nào không còn mục đích?
- Có bằng chứng nào phải được chạy lại?
- Requirement có cần test mới hoặc mitigation khác không?

## 16. Báo cáo coverage và orphan test có trách nhiệm

Một báo cáo hữu ích không chỉ đưa ra một phần trăm duy nhất. Nên trình bày:
- Tổng số requirement/criterion thuộc phạm vi.
- Số requirement có test liên kết.
- Số requirement có test đã chạy và pass.
- Số requirement chỉ có test manual.
- Số requirement chưa có test.
- Số risk cao chưa có bằng chứng đủ mạnh.
- Số orphan test cần điều tra.
- Số stale hoặc broken links.
- Số test duplicate được xác nhận.
- Số test đã được retire hoặc liên kết lại trong kỳ.

Ví dụ báo cáo minh họa:

| Chỉ số | Giá trị giả định | Diễn giải |
|---|---:|---|
| Requirement trong phạm vi | 120 | Mẫu số của báo cáo |
| Có test liên kết | 102 | 85% linked |
| Đã verified bằng test pass | 88 | 73,3% verified |
| Chỉ có test manual | 8 | Cần xem xét theo risk |
| Chưa có test | 10 | Gap cần quyết định |
| Orphan test | 14 | Chưa tìm được nguồn mục đích |
| Stale link | 6 | Mapping cần cập nhật |
| High risk chưa có evidence | 3 | Ưu tiên xử lý |

Các số liệu trên chỉ minh họa. Cần công bố định nghĩa và mẫu số để người đọc không nhầm linked coverage với verified coverage.

### 16.1. Không tối ưu tỷ lệ bằng cách xóa test

Nếu nhóm retire hàng loạt test mồ côi, tỷ lệ orphan sẽ giảm nhưng chất lượng không nhất thiết tăng. Nếu loại requirement khó kiểm tra khỏi mẫu số, requirement coverage có thể tăng giả tạo. Báo cáo cần lưu lý do loại khỏi phạm vi và lịch sử quyết định để tránh thao túng chỉ số.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi test không có link là vô dụng | Có thể xóa nhầm test kỹ thuật quan trọng | Điều tra contract, invariant và risk |
| Chỉ link tới epic hoặc feature | Không biết test bảo vệ criterion nào | Link tới rule/acceptance criterion cụ thể |
| Coi có link là đã covered | Test có thể chỉ assert yếu | Review precondition, action và oracle |
| Dùng code coverage thay requirement coverage | Không thấy nhu cầu nghiệp vụ bị bỏ sót | Theo dõi các loại coverage riêng |
| Gộp mọi test cùng endpoint | Mất các risk và nhánh độc lập | So sánh objective, condition và oracle |
| Xóa test cũ vì requirement đã đóng | Có thể mất regression protection | Phân biệt completed với obsolete |
| Giữ test implementation-only vô thời hạn | Tăng chi phí bảo trì | Xác định contract kỹ thuật hoặc retire |
| Chỉ đo số orphan test | Không thấy risk chưa có test | Báo cáo cả orphan và uncovered risk |
| Gán requirement gần giống để làm đủ metadata | Traceability sai lệch | Đánh dấu cần điều tra, không tự gán |
| Không review link khi requirement đổi | Test stale nhưng vẫn pass | Tạo change trigger và ownership |
| Coi test pass là risk đã được loại bỏ | Bằng chứng bị diễn giải quá mức | Đánh giá residual risk và mitigation |

## 18. Quy trình review test liên kết với nhu cầu và rủi ro

1. **Xác định phạm vi:** chọn feature, service, release hoặc suite cần review.
2. **Lập danh sách test:** lấy test ID, tên, tầng, fixture, assertion và metadata.
3. **Lập danh sách nguồn mục đích:** requirement, business rule, NFR, contract, architecture decision và risk.
4. **Kiểm tra link:** xác minh ID tồn tại, còn hiệu lực và đủ cụ thể.
5. **Đọc test:** hiểu precondition, input, action, oracle và failure mode.
6. **Phân loại:** orphan, stale, weakly linked, duplicate, implementation-only hoặc false-confidence.
7. **Đối chiếu chiều ngược:** tìm requirement/risk không có test phù hợp.
8. **Đánh giá chất lượng evidence:** xác định test level, kết quả chạy, giới hạn và residual risk.
9. **Ra quyết định:** link, clarify, strengthen, split, merge, move, retire hoặc giữ như technical test.
10. **Cập nhật mapping:** ghi owner, lý do và trạng thái mới.
11. **Báo cáo:** công bố linked, verified, uncovered, orphan và high-risk gap với mẫu số rõ ràng.
12. **Duy trì:** đưa traceability check vào review requirement, code và release.

### 18.1. Checklist cho từng test

- Test có tên và objective diễn đạt được hành vi cần bảo vệ không?
- Có requirement, rule, NFR, contract hoặc risk ID phù hợp không?
- Link có cụ thể và còn hiệu lực không?
- Preconditions và input có kích hoạt đúng điều kiện không?
- Assertion có xác minh expected result và invariant không?
- Test có phát hiện failure mode mà risk mô tả không?
- Tầng kiểm thử có phù hợp với boundary cần chứng minh không?
- Có test trùng objective, input và oracle không?
- Có execution evidence đủ mới và có thể truy vết không?
- Có owner chịu trách nhiệm cập nhật không?
- Nếu test không có link, đã điều tra nguồn mục đích chưa?
- Nếu retire, đã xác minh không làm mất protection quan trọng chưa?

### 18.2. Checklist cho từng requirement hoặc risk

- Requirement có test condition cụ thể không?
- Các actor, equivalence class, boundary và state quan trọng có test không?
- Negative path và unauthorized path có được xem xét không?
- Risk có failure mode và hậu quả rõ không?
- Test có tạo được điều kiện rủi ro cần kiểm tra không?
- Oracle có xác minh hậu quả hoặc invariant không?
- Có cần integration, concurrency, fault injection hoặc NFR evidence không?
- Test đã chạy trong build/release liên quan chưa?
- Gap chưa được kiểm tra có owner và quyết định chấp nhận rủi ro không?

## 19. Kết luận

Nhận diện test không liên kết là việc kiểm tra xem mỗi test có một mục đích có thể giải thích và một nguồn yêu cầu hoặc rủi ro còn hiệu lực hay không. Một test không có link có thể là test mồ côi, nhưng cũng có thể đang bảo vệ một contract hoặc invariant kỹ thuật chưa được ghi nhận. Vì vậy, cần đọc điều kiện, hành động và oracle trước khi quyết định.

Review theo hai chiều: từ test tìm về nhu cầu/rủi ro và từ nhu cầu/rủi ro tìm tới bằng chứng kiểm thử. Tách rõ linked, verified, uncovered và accepted risk; không dùng code coverage hoặc số lượng test thay cho traceability. Khi test được liên kết với mục tiêu cụ thể, còn requirement và risk đều có bằng chứng phù hợp, nhóm có thể ưu tiên đúng khoảng trống, giảm test thừa và duy trì khả năng truy vết khi sản phẩm thay đổi.

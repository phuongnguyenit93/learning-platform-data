# Bao phủ yêu cầu, quy tắc nghiệp vụ và vùng rủi ro

Một hệ thống quản lý học tập có chức năng đăng ký lớp. Nhóm đã viết 80 test case và báo cáo 95% statement coverage. Tuy nhiên, sau khi phát hành, một học viên vẫn đăng ký được lớp đã đầy; một người thuộc tenant khác xem được danh sách học viên; báo cáo doanh thu tháng bỏ sót giao dịch ở ranh giới ngày. Số lượng test và code coverage cao không chứng minh những hành vi quan trọng đã được kiểm tra.

Để đánh giá mức độ kiểm thử có ý nghĩa, cần nhìn từ ba góc độ:

- **Bao phủ yêu cầu:** những yêu cầu, acceptance criteria và hành vi đã cam kết nào có test tương ứng?
- **Bao phủ quy tắc nghiệp vụ:** những điều kiện, nhánh quyết định, giới hạn, trạng thái và bất biến nào đã được kiểm tra?
- **Bao phủ vùng rủi ro:** những tình huống có thể gây hậu quả đáng kể nào đã được kiểm tra với mức độ phù hợp?

Ba góc độ liên hệ với nhau nhưng không thay thế nhau. Một yêu cầu có thể được liên kết với test nhưng test chưa chạy. Một quy tắc có thể có test cho trường hợp hợp lệ nhưng thiếu trường hợp biên. Một vùng rủi ro có thể có nhiều test kỹ thuật nhưng chưa có bằng chứng cho tình huống gây thiệt hại lớn nhất.

**Coverage (độ bao phủ)** là phép đo phạm vi đã được xem xét hoặc kiểm tra theo một mô hình và phạm vi xác định. Coverage luôn cần có mẫu số rõ ràng: bao phủ những đối tượng nào, trong phiên bản nào, ở cấp độ nào và theo tiêu chí nào được tính là đã bao phủ. Một con số phần trăm đứng riêng không đủ để kết luận chất lượng.

Bài học thuộc chương **Độ bao phủ và số liệu** của module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; người học thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Bài này hướng dẫn chuyển test basis thành mô hình coverage có thể truy vết, đo lường và dùng để ra quyết định.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích coverage và nêu rõ phạm vi, mẫu số, tiêu chí tính coverage.
2. Phân biệt bao phủ yêu cầu, quy tắc nghiệp vụ và vùng rủi ro.
3. Xây dựng liên kết hai chiều giữa requirement, rule, risk, test condition, test case và evidence.
4. Chuyển yêu cầu thành điều kiện kiểm thử có thể xác minh.
5. Chọn kỹ thuật thiết kế test phù hợp để bao phủ nhánh, boundary, state transition và exception.
6. Xác định risk item theo khả năng xảy ra, tác động và bối cảnh sử dụng.
7. Tính requirement coverage, rule coverage và risk-weighted coverage với mẫu số minh bạch.
8. Phân biệt coverage được thiết kế, coverage đã thực thi và coverage có kết quả đạt.
9. Nhận diện khoảng trống, coverage giả và các chỉ số dễ gây hiểu nhầm.
10. Lập báo cáo coverage hỗ trợ triage, regression và quyết định phát hành.

## 1. Coverage là gì và dùng để trả lời câu hỏi nào?

Coverage cho biết một tập đối tượng đã được xem xét đến mức nào theo tiêu chí đã chọn. Đối tượng có thể là:

- Requirement hoặc acceptance criterion.
- Business rule.
- Decision outcome hoặc branch.
- State transition.
- Risk scenario.
- Test condition hoặc test case.
- Statement/branch trong mã nguồn.
- API endpoint, role/action hoặc cấu hình được hỗ trợ.

Coverage không có ý nghĩa nếu không xác định:

1. **Đối tượng:** đang đo cái gì?
2. **Phạm vi:** module, release, feature, phiên bản hoặc môi trường nào?
3. **Mẫu số:** tổng số đối tượng nào được tính?
4. **Tử số:** điều kiện nào làm một đối tượng được xem là covered?
5. **Nguồn dữ liệu:** test management, requirement repository, execution report hay coverage tool?
6. **Thời điểm:** số liệu được tổng hợp ở build/run nào?

Ví dụ, “90% coverage” có thể có nghĩa 90% requirement đã có test, 90% test đã chạy, 90% branch được thực thi hoặc 90% risk weight có ít nhất một test. Những cách đo này trả lời các câu hỏi khác nhau.

### 1.1. Coverage không phải bằng chứng chất lượng tuyệt đối

Coverage cao có thể vẫn đi cùng test yếu:

- Test được liên kết với requirement nhưng chỉ kiểm tra status code.
- Rule có test cho happy path nhưng không có negative path.
- Risk item được đánh dấu covered vì có một test liên quan, dù test chưa chạy.
- Test đã chạy nhưng assertion không phát hiện sai lệch.
- Mẫu số loại bỏ những requirement khó kiểm tra mà không ghi lý do.

Coverage là một góc nhìn để tìm khoảng trống. Chất lượng còn phụ thuộc test oracle, dữ liệu, tính độc lập, mức độ đại diện, khả năng phát hiện defect và cách xử lý failure.

### 1.2. Coverage khác với số lượng test

Một requirement có thể cần một test hoặc nhiều test. Một test có thể cung cấp evidence cho nhiều requirement/risk nếu nó thực sự kiểm tra các điều kiện đó. Vì vậy:

- 100 test không đồng nghĩa 100 requirement được bao phủ.
- 1 test có thể bao phủ nhiều condition, nhưng phải có assertion và evidence cho từng condition.
- 10 test tương tự nhau có thể chỉ bao phủ một nhánh.
- Một test thất bại vẫn có thể chứng minh condition đã được thực thi, nhưng không chứng minh yêu cầu đã đạt.

## 2. Ba chiều bao phủ chính

| Chiều coverage | Đối tượng được đo | Câu hỏi trọng tâm |
| --- | --- | --- |
| Requirement coverage | Requirement, acceptance criterion | Cam kết nào đã có test? |
| Business rule coverage | Rule, branch, boundary, state/invariant | Quy tắc nào đã được kiểm tra ở các điều kiện cần thiết? |
| Risk coverage | Risk scenario, impact, exposure | Rủi ro nào đã được kiểm tra và bằng chứng có đủ mạnh không? |

### 2.1. Bao phủ yêu cầu

Requirement coverage tập trung vào những điều sản phẩm phải làm theo tài liệu, hợp đồng hoặc thỏa thuận.

Ví dụ requirement:

- Người học ACTIVE có thể đăng ký lớp OPEN còn chỗ.
- Học viên không được đăng ký lớp đã đầy.
- Người không thuộc lớp không được xem bài nộp.
- Báo cáo tháng dùng timezone của tổ chức.

Một requirement chỉ được tính covered theo tiêu chí đã định. Có thể tách thành:

- **Linked/designed:** có test condition hoặc test case được liên kết.
- **Executed:** test liên quan đã chạy trên build trong phạm vi.
- **Passed:** test đã chạy và đạt expected.
- **Failed:** test đã chạy nhưng actual khác expected.
- **Blocked:** không thể kết luận vì môi trường, dependency hoặc dữ liệu.

Không gộp các trạng thái này thành một nhãn “covered” duy nhất nếu báo cáo dùng để ra quyết định.

### 2.2. Bao phủ quy tắc nghiệp vụ

Business rule coverage đi sâu hơn tên requirement. Một yêu cầu thường chứa nhiều rule:

- Điều kiện eligibility.
- Giới hạn capacity.
- Quy tắc duy nhất.
- Thứ tự ưu tiên.
- Công thức tính.
- Chuyển trạng thái.
- Ngoại lệ và xử lý lỗi.

Ví dụ “đăng ký lớp hợp lệ” có thể cần kiểm tra ACTIVE/INACTIVE, OPEN/CLOSED, còn chỗ/đầy, đăng ký trùng/không trùng, deadline và retry. Một test happy path không thể đại diện tất cả rule này.

### 2.3. Bao phủ vùng rủi ro

Risk coverage tập trung vào những điều có thể gây hậu quả đáng kể nếu xảy ra sai lệch:

- Sai lệch tiền hoặc giao dịch.
- Lộ dữ liệu cá nhân hoặc dữ liệu tenant khác.
- Mất, trùng hoặc hỏng dữ liệu.
- Vượt quyền.
- Gián đoạn chức năng cốt lõi.
- Bỏ lỡ deadline hoặc xử lý lịch sai.
- Không đáp ứng yêu cầu tuân thủ.

Risk coverage không chỉ đếm số risk có test. Cần xem test có kiểm tra đúng kịch bản, đúng điều kiện, đúng impact và có evidence đáng tin hay không.

## 3. Xác định test basis và phạm vi coverage

Test basis là nguồn thông tin làm căn cứ thiết kế test. Có thể gồm:

- Business requirement.
- Acceptance criteria.
- User story.
- API/event contract.
- Business policy.
- State machine.
- Architecture/design.
- Regulatory/control requirement.
- Incident và defect lịch sử.
- Operational SLO hoặc risk register.

### 3.1. Xác định phạm vi trước khi đếm

Trước khi tính coverage, ghi:

- Feature/module/release.
- Các requirement in-scope.
- Các requirement out-of-scope và lý do.
- Phiên bản tài liệu hoặc commit.
- Các platform/configuration cần hỗ trợ.
- Test level được tính.
- Trạng thái thực thi được xem xét.

Nếu requirement bị loại khỏi mẫu số, cần lưu lý do và người phê duyệt. Không âm thầm bỏ requirement khó test để làm tỷ lệ tăng.

### 3.2. Tách requirement thành condition

Requirement thường quá rộng để gắn một test duy nhất. Ví dụ:

> Học viên có thể nộp bài trước deadline.

Có thể tách thành condition:

1. Học viên có quyền nộp.
2. Assignment đang OPEN.
3. Thời điểm gửi nằm trong khoảng được chấp nhận.
4. File đáp ứng định dạng và kích thước.
5. Submission được lưu cho đúng học viên và assignment.
6. Retry không tạo bản ghi trùng nếu contract quy định idempotency.

Mỗi condition cần expected và evidence phù hợp.

### 3.3. Quản lý thay đổi test basis

Requirement có thể thay đổi trong khi test đang thiết kế hoặc thực thi. Ghi version và trạng thái:

- Mới.
- Được sửa.
- Bị thay thế.
- Bị loại khỏi scope.
- Chưa rõ, chờ xác nhận.

Khi requirement thay đổi, phân tích test liên kết, rule, risk và evidence bị ảnh hưởng. Không giữ coverage cũ như thể nó vẫn đại diện cho requirement mới.

## 4. Bao phủ yêu cầu: traceability từ requirement đến evidence

### 4.1. Requirement Traceability Matrix (RTM)

RTM là bảng liên kết requirement với test condition, test case và kết quả. RTM giúp:

- Tìm requirement chưa có test.
- Tìm test không có căn cứ rõ.
- Xác định test cần chạy lại khi requirement thay đổi.
- Chứng minh phạm vi kiểm tra trong release.
- Hỗ trợ audit và review.

Một RTM đơn giản:

| Requirement ID | Test condition | Test case | Execution | Evidence |
| --- | --- | --- | --- | --- |
| REQ-REG-01 | ACTIVE + lớp OPEN + còn chỗ | REG-01 | PASS | RUN-101 |
| REQ-REG-02 | Lớp đầy thì từ chối | REG-02 | PASS | RUN-102 |
| REQ-REG-03 | Học viên khác không xem được | SEC-04 | NOT RUN | — |
| REQ-REG-04 | Retry cùng key không tạo trùng | REG-07 | FAIL | RUN-109 |

Trong bảng này, bốn requirement đều có test liên kết, nhưng chỉ hai test PASS; một test chưa chạy và một test FAIL. Nếu chỉ báo “100% requirement coverage” thì dễ tạo ấn tượng sai.

### 4.2. Liên kết hai chiều

Từ requirement phải tìm được test và evidence. Từ test cũng phải biết nó kiểm tra requirement/risk nào. Liên kết hai chiều giúp nhận diện:

- Requirement không có test.
- Test không có test basis.
- Test trùng lặp hoặc lỗi thời.
- Requirement đã đổi nhưng test chưa cập nhật.
- Evidence không còn thuộc build đang đánh giá.

### 4.3. Một requirement có nhiều test

Một requirement có thể cần nhiều test do:

- Các role khác nhau.
- Nhiều trạng thái đầu vào.
- Positive và negative paths.
- Boundary values.
- Nhiều platform hoặc integration.
- Các risk khác nhau.

Không cần một test case cho từng câu chữ. Hãy tạo test condition đủ phân biệt các hành vi và risk.

### 4.4. Một test có thể liên kết nhiều requirement

Một E2E test tạo đơn hàng có thể cung cấp evidence cho việc tạo order, tính total và ghi nhận payment reference. Nhưng chỉ liên kết test với requirement nếu test thực sự có assertion/evidence cho condition đó. Việc một field xuất hiện trong response chưa chắc đã chứng minh toàn bộ requirement liên quan.

## 5. Bao phủ quy tắc nghiệp vụ

### 5.1. Liệt kê rule trước khi thiết kế test

Từ requirement, tìm:

- Điều kiện đầu vào.
- Điều kiện từ chối.
- Công thức và giới hạn.
- Quy tắc ưu tiên.
- Trạng thái trước/sau.
- Quyền của actor.
- Side effect.
- Ngoại lệ.
- Invariant phải luôn đúng.

Viết rule thành câu có thể kiểm tra, tránh chỉ ghi tên tính năng.

### 5.2. Decision table coverage

Khi kết quả phụ thuộc nhiều điều kiện, decision table giúp thấy tổ hợp:

| Học viên ACTIVE | Lớp OPEN | Còn chỗ | Đã đăng ký | Expected |
| --- | --- | --- | --- | --- |
| Có | Có | Có | Không | Cho đăng ký |
| Không | Có | Có | Không | Từ chối |
| Có | Không | Có | Không | Từ chối |
| Có | Có | Không | Không | Từ chối |
| Có | Có | Có | Có | Từ chối hoặc trả operation cũ theo contract |

Bảng cần được hoàn thiện theo rule thực tế. Không mặc định mọi tổ hợp là độc lập; có thể có điều kiện ưu tiên khiến một số nhánh không thể xảy ra.

### 5.3. Equivalence partitioning

Chia input thành các lớp tương đương dự kiến có hành vi giống nhau:

- Quantity hợp lệ.
- Quantity bằng 0 hoặc âm.
- Quantity vượt giới hạn.
- Role có quyền.
- Role không có quyền.
- Token còn hiệu lực.
- Token hết hạn.

Chọn đại diện từ mỗi partition, sau đó bổ sung boundary và risk cao. Một test đại diện chỉ bao phủ partition nếu assumption về hành vi tương đương có căn cứ.

### 5.4. Boundary value analysis

Lỗi thường tập trung ở ranh giới:

- 0, 1, max-1, max, max+1.
- Trước, tại và sau deadline.
- File size ngay dưới, bằng và trên giới hạn.
- Số tiền tối thiểu/tối đa.
- Trang đầu/trang cuối.
- Ngày cuối tháng, năm nhuận.

Coverage của rule giới hạn nên nêu rõ các điểm biên đã kiểm tra, không chỉ ghi “đã test field”.

### 5.5. State transition coverage

Với entity có state machine, liệt kê:

- State hợp lệ.
- Transition được phép.
- Transition bị cấm.
- Transition lặp.
- Transition do timeout/retry.
- Trạng thái cuối và side effect.

Ví dụ submission:

~~~text
DRAFT -> SUBMITTED -> UNDER_REVIEW -> GRADED
   |          |
   +-> DELETED (nếu policy cho phép)
              +-> RESUBMITTED (nếu còn hạn)
~~~

Sơ đồ chỉ minh họa. State machine thực tế phải theo nghiệp vụ đã duyệt. Có thể đo state coverage (state đã thăm), transition coverage (transition đã thực thi) và transition-pair coverage (cặp transition liên tiếp) riêng biệt.

### 5.6. Invariant coverage

Invariant là điều kiện phải luôn đúng, ví dụ:

- Một student/class chỉ có tối đa một registration CONFIRMED.
- Tổng refund không vượt tổng payment.
- Capacity không vượt giới hạn.
- Người không có quyền không đọc được dữ liệu.
- Tổng dòng hàng và phí khớp order total.

Thiết kế test cho invariant qua nhiều thao tác, retry, concurrency và failure recovery khi phù hợp. Một test happy path đơn lẻ có thể không đủ để chứng minh invariant.

### 5.7. Negative và exception coverage

Bao phủ quy tắc cần kiểm tra cả khi điều kiện không hợp lệ:

- Thiếu field bắt buộc.
- Sai kiểu dữ liệu.
- Giá trị ngoài miền.
- Quyền bị từ chối.
- Dependency timeout.
- Trạng thái không cho phép transition.
- Dữ liệu tham chiếu không tồn tại.

Kiểm tra cả response/error code và việc không xảy ra side effect không mong muốn.

## 6. Bao phủ vùng rủi ro

### 6.1. Risk-based testing

Risk-based testing ưu tiên nỗ lực theo khả năng và hậu quả của failure. Một mô hình đơn giản:

Risk score = Likelihood × Impact.

Có thể dùng thang ordinal, ví dụ 1–5 cho likelihood và impact. Điểm số dùng để sắp xếp tương đối, không phải xác suất chính xác. Tổ chức có thể bổ sung detectability, exposure, regulatory sensitivity hoặc business criticality.

### 6.2. Xác định risk item

Mỗi risk item nên mô tả:

- Điều gì có thể sai?
- Điều kiện nào có thể kích hoạt?
- Hậu quả đối với ai hoặc dữ liệu nào?
- Có thể phát hiện bằng cách nào?
- Có biện pháp giảm thiểu nào?
- Test nào cung cấp evidence?

Ví dụ:

| Risk ID | Failure scenario | Impact | Likelihood | Mức ưu tiên kiểm tra |
| --- | --- | --- | --- | --- |
| R-01 | Hai request đồng thời vượt capacity | Cao | Trung bình | Cao |
| R-02 | User tenant khác đọc bài nộp | Rất cao | Thấp | Cao |
| R-03 | Retry tạo payment/registration trùng | Cao | Trung bình | Cao |
| R-04 | Nhãn giao diện sai chính tả | Thấp | Trung bình | Thấp |
| R-05 | Báo cáo tháng sai do timezone | Cao | Trung bình | Cao |

Mức ưu tiên cuối cùng phải theo risk policy. Một sự kiện có likelihood thấp vẫn cần ưu tiên cao nếu impact rất lớn.

### 6.3. Vùng rủi ro thường gặp

- **Security/authorization:** vượt quyền, truy cập chéo tenant, lộ secret.
- **Data integrity:** mất, trùng, sai liên kết hoặc ghi đè dữ liệu.
- **Financial:** tính sai giá, thu/hoàn tiền trùng, sai currency.
- **Availability/performance:** quá tải, timeout, queue backlog.
- **Time-dependent behavior:** deadline, expiry, timezone, lịch.
- **Privacy/compliance:** lưu trữ, retention, audit, consent.
- **Core workflow:** đăng ký, thanh toán, nộp bài, chấm điểm.
- **Compatibility/accessibility:** nền tảng hoặc nhóm người dùng bị loại trừ.

Không cần dùng một danh sách cố định cho mọi sản phẩm. Hãy xuất phát từ cách sản phẩm được sử dụng và hậu quả thực tế.

### 6.4. Risk scenario cần test cụ thể

Một risk như “security risk cao” quá chung. Hãy viết thành scenario:

> Khi học viên thuộc tenant A thay submission ID trong URL thành ID của tenant B, API không trả nội dung, file hoặc metadata của submission B và không tạo side effect truy cập thành công.

Scenario này chỉ rõ actor, điều kiện, hành động và expected. Từ đó mới thiết kế test case và evidence.

## 7. Kết hợp requirement, rule và risk

Ba chiều coverage nên được liên kết thay vì báo cáo tách rời.

| Requirement | Business rule | Risk | Test condition |
| --- | --- | --- | --- |
| REQ-REG-01 Đăng ký lớp | ACTIVE + OPEN + còn chỗ | R-01 vượt capacity | Đăng ký khi còn đúng một chỗ |
| REQ-REG-02 Không đăng ký trùng | Unique student/class | R-03 duplicate sau retry | Retry cùng idempotency key |
| REQ-SEC-01 Giới hạn truy cập | Actor phải thuộc lớp | R-02 lộ dữ liệu chéo tenant | Đổi resource ID sang tenant khác |
| REQ-REPORT-04 Báo cáo theo tháng | Khoảng [start,end) theo timezone tổ chức | R-05 bỏ sót/trùng giao dịch | Record ở hai ranh giới tháng |

Một test condition có thể gắn với nhiều chiều:

- Nó đáp ứng một acceptance criterion.
- Nó thực thi một business rule.
- Nó giảm một risk.

Nhưng cần giữ các liên kết riêng. Không nên suy ra risk covered chỉ vì requirement có test, hoặc suy ra rule covered chỉ vì code branch được chạy.

### 7.1. Traceability graph

Quan hệ thường là nhiều-nhiều:

~~~text
Requirement ---- Test condition ---- Test case ---- Execution ---- Evidence
      |                 |                 |
      v                 v                 v
Business rule -------- Risk scenario ---- Risk control
~~~

Mỗi node có ID/version; mỗi liên kết có lý do. Khi requirement hoặc risk đổi, graph giúp tìm test và evidence cần xem xét lại.

## 8. Định nghĩa trạng thái coverage

Một mô hình rõ nên phân biệt các trạng thái:

| Trạng thái | Ý nghĩa | Có được tính là đã thực thi? |
| --- | --- | --- |
| Not mapped | Chưa có test liên kết | Không |
| Designed | Đã có test condition/case | Không |
| Ready | Có test và fixture, sẵn sàng chạy | Không |
| Executed | Test đã chạy, có result | Có |
| Passed | Test đã chạy và đạt expected | Có |
| Failed | Test đã chạy nhưng actual không đạt | Có |
| Blocked | Không hoàn thành do dependency/setup | Không nên tính là executed đầy đủ |
| Not applicable | Được loại khỏi scope với lý do được duyệt | Theo dõi riêng |
| Obsolete | Requirement/test đã thay thế | Không tính vào scope hiện hành |

### 8.1. Design coverage

Tỷ lệ requirement có ít nhất một test condition được liên kết trên tổng requirement in-scope.

### 8.2. Execution coverage

Tỷ lệ requirement có ít nhất một test liên quan đã thực thi trên tổng requirement in-scope. Nếu một requirement cần nhiều condition bắt buộc, cần định nghĩa rõ liệu chỉ một test chạy có đủ để tính executed hay phải hoàn thành toàn bộ bộ test tối thiểu.

### 8.3. Passing coverage

Tỷ lệ requirement có các test bắt buộc đã chạy và đạt trên tổng requirement in-scope. Có thể tính theo requirement hoặc condition; phải ghi rõ đơn vị.

Không gọi requirement có test FAIL là “passed covered”. Nó đã được thực thi và có evidence về failure, nhưng chưa đáp ứng expected.

### 8.4. Blocked và not applicable

Blocked cần được hiển thị riêng vì đó là khoảng trống bằng chứng. Not applicable chỉ được loại khỏi mẫu số khi có lý do, phạm vi và người phê duyệt. Không dùng N/A để che test chưa làm.

## 9. Các công thức coverage và cách diễn giải

### 9.1. Requirement design coverage

Requirement design coverage:

Coverage = (Số requirement in-scope có test liên kết / Tổng requirement in-scope) × 100%.

Ví dụ: có 20 requirement in-scope, 18 requirement có test condition được liên kết:

18 / 20 × 100% = 90%.

Con số này chỉ nói 90% requirement đã có thiết kế test. Nó không nói test đã chạy hoặc PASS.

### 9.2. Requirement execution coverage

Execution coverage = (Số requirement có test bắt buộc đã thực thi / Tổng requirement in-scope) × 100%.

Nếu 16/20 requirement đã có đủ test thực thi, execution coverage là 80%. Một test bị blocked không được tính như đã thực thi đầy đủ.

### 9.3. Requirement passing coverage

Passing coverage = (Số requirement có bộ test bắt buộc PASS / Tổng requirement in-scope) × 100%.

Nếu 14/20 requirement có bộ test bắt buộc PASS, passing coverage là 70%. Requirement có test FAIL vẫn cần hiển thị riêng vì đó là thông tin quan trọng cho release.

### 9.4. Business rule coverage

Có thể đo theo rule hoặc theo outcome/condition của rule. Ví dụ:

- Rule-level: số rule có test / tổng rule in-scope.
- Outcome-level: số outcome đã thực thi / tổng outcome cần kiểm tra.
- Boundary-level: số boundary bắt buộc đã kiểm tra / tổng boundary đã xác định.

Không gộp ba loại này thành một con số nếu chúng có mẫu số khác nhau.

### 9.5. Risk coverage có trọng số

Gán weight cho mỗi risk theo policy, ví dụ:

- Critical: 5.
- High: 4.
- Medium: 2.
- Low: 1.

Risk-weighted execution coverage:

Tổng weight của risk item đã có test evidence thực thi / Tổng weight của risk item in-scope × 100%.

Risk-weighted passing coverage:

Tổng weight của risk item có các test kiểm soát bắt buộc PASS / Tổng weight của risk item in-scope × 100%.

Weight là quy ước ưu tiên, không phải xác suất failure. Báo cáo phải nêu cách gán weight và tiêu chí risk được tính covered.

### 9.6. Ví dụ tính risk-weighted coverage

Giả sử có năm risk:

| Risk | Weight | Execution evidence |
| --- | ---: | --- |
| R-01 vượt capacity | 5 | Đã chạy |
| R-02 lộ dữ liệu tenant | 5 | Đã chạy |
| R-03 giao dịch trùng | 4 | Chưa chạy |
| R-04 báo cáo sai timezone | 3 | Đã chạy |
| R-05 lỗi hiển thị phụ | 1 | Đã chạy |

Tổng weight = 5 + 5 + 4 + 3 + 1 = 18.

Weight đã thực thi = 5 + 5 + 3 + 1 = 14.

Execution risk coverage = 14 / 18 × 100% ≈ 77,8%.

Nếu test R-02 đã chạy nhưng FAIL, R-02 vẫn thuộc execution coverage, nhưng không được tính vào passing risk coverage. Giả sử R-01, R-04 và R-05 PASS, passing weight là 5 + 3 + 1 = 9; passing risk coverage = 9/18 = 50%.

Kết quả cho thấy cần báo cả execution và passing. Chỉ báo 77,8% có thể che việc một risk rất cao chưa đạt.

## 10. Code coverage liên quan thế nào?

Code coverage đo phần mã nguồn được thực thi bởi test. Các dạng phổ biến:

- Statement coverage: statement đã được thực thi.
- Branch coverage: nhánh quyết định đã được đi qua.
- Condition coverage: từng điều kiện Boolean đã nhận giá trị cần thiết.
- Function/method coverage: hàm hoặc method đã được gọi.
- Path coverage: đường đi qua các nhánh; số path có thể tăng rất nhanh.

Code coverage hữu ích để phát hiện code chưa được chạy, nhưng không chứng minh requirement hoặc risk được kiểm tra đúng.

Ví dụ:

~~~python
def can_enroll(student, course):
    if student.active and course.open:
        return course.used_seats < course.capacity
    return False
~~~

Test có thể thực thi mọi statement nhưng vẫn bỏ sót trường hợp:

- Lớp còn đúng một chỗ.
- Hai request cùng lúc tranh chỗ cuối.
- Student ACTIVE nhưng thuộc tenant không được phép.
- Course chuyển sang CLOSED giữa lúc kiểm tra và ghi dữ liệu.

Vì vậy, nên xem code coverage là tín hiệu bổ sung cho requirement/rule/risk coverage. Không dùng statement coverage thay thế bằng chứng nghiệp vụ.

## 11. Tìm khoảng trống coverage

### 11.1. Requirement không có test

Đây là khoảng trống traceability trực tiếp. Cần xác định:

- Requirement bị bỏ sót?
- Requirement quá rộng hoặc mơ hồ?
- Chưa có test level phù hợp?
- Requirement không còn in-scope?

Gán owner và thời hạn xử lý hoặc ghi quyết định chấp nhận risk.

### 11.2. Có test nhưng chưa thực thi

Nguyên nhân có thể:

- Thiếu môi trường hoặc fixture.
- Test bị quarantine.
- Pipeline không chạy test.
- Dependency không sẵn sàng.
- Thiếu thời gian hoặc owner.

Đây là khoảng trống evidence. Đừng tính test được viết nhưng chưa chạy là đã xác minh.

### 11.3. Có test PASS nhưng rule vẫn thiếu outcome

Ví dụ rule capacity có test lớp còn chỗ nhưng không có test đúng ngưỡng capacity, lớp đầy hoặc concurrency. Test PASS cho một trường hợp không bao phủ mọi outcome.

### 11.4. Risk cao chỉ có test yếu

Ví dụ authorization risk chỉ được kiểm tra bằng UI ẩn nút. Người dùng vẫn có thể gọi API trực tiếp. Cần test API/server-side authorization và kiểm tra dữ liệu không bị trả về.

### 11.5. Test không có oracle độc lập

Nếu expected được tạo bằng cùng logic đang kiểm tra, test có thể lặp lại defect. Cần expected độc lập, invariant, golden data được duyệt hoặc nguồn tham chiếu có thẩm quyền.

### 11.6. Coverage trùng lặp

Nhiều test có thể lặp cùng happy path mà không tăng phạm vi. Hãy nhóm theo condition/outcome/risk, không chỉ theo số test case.

## 12. Phân tích coverage theo thay đổi

Coverage phải gắn với phiên bản. Khi requirement, code hoặc dependency thay đổi:

1. Xác định requirement/rule/risk bị ảnh hưởng.
2. Tìm test condition và test case liên kết.
3. Kiểm tra test còn đúng với contract mới không.
4. Xác định test cần thiết kế lại hoặc bổ sung.
5. Chọn regression theo risk và dependency.
6. Chạy test trên đúng build.
7. Lưu evidence và cập nhật coverage snapshot.

### 12.1. Impact analysis

Một thay đổi ở capacity rule có thể ảnh hưởng:

- Đăng ký lớp.
- Waitlist.
- Hủy đăng ký.
- Báo cáo số chỗ.
- Concurrency.
- API và UI hiển thị capacity.

Không chỉ chạy test file vừa sửa. Hãy theo dependency và business rule liên quan.

### 12.2. Coverage theo release

Snapshot coverage nên ghi:

- Release/build ID.
- Requirement baseline/version.
- Risk register version.
- Test suite version.
- Environment.
- Execution run IDs.
- Ngày giờ tổng hợp.
- Các item blocked, excluded và lý do.

Nếu không có snapshot, báo cáo coverage của hai release có thể dùng mẫu số khác nhau và không thể so sánh trực tiếp.

## 13. Thiết kế dashboard và báo cáo coverage

Một báo cáo hữu ích nên trả lời:

- Phạm vi nào đang được đánh giá?
- Bao nhiêu requirement/rule/risk in-scope?
- Bao nhiêu đã có test?
- Bao nhiêu đã chạy?
- Bao nhiêu PASS, FAIL, BLOCKED hoặc NOT RUN?
- Risk cao nào chưa có evidence hoặc chưa PASS?
- Khoảng trống nào cần xử lý trước release?
- Số liệu được lấy từ build và run nào?

### 13.1. Bảng tổng hợp mẫu

| Dimension | In-scope | Designed | Executed | Passed | Failed | Blocked |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Requirement | 20 | 18 | 16 | 14 | 2 | 1 |
| Business rule | 32 | 27 | 23 | 20 | 3 | 2 |
| Risk item | 12 | 11 | 9 | 7 | 2 | 1 |

Các cột có thể không cộng thành tổng in-scope vì một item có nhiều test, hoặc một trạng thái được tổng hợp ở cấp item. Định nghĩa cách tính phải đi kèm dashboard.

### 13.2. Hiển thị risk gap riêng

Không để trung bình toàn module che một risk critical. Báo cáo nên có danh sách riêng:

- Risk critical/high chưa có test.
- Risk critical/high chưa chạy.
- Risk critical/high đang FAIL.
- Risk critical/high bị BLOCKED.
- Risk được chấp nhận hoặc miễn kiểm tra, kèm người phê duyệt và lý do.

### 13.3. Xu hướng theo thời gian

So sánh coverage qua release cần cùng:

- Taxonomy và định nghĩa coverage.
- Cách tính weight.
- Phạm vi requirement/risk tương đương.
- Test status semantics.

Nếu mẫu số thay đổi, giải thích thay đổi thay vì trình bày một đường xu hướng như thể so sánh trực tiếp.

## 14. Các sai lầm thường gặp khi đo coverage

| Sai lầm | Vì sao gây hiểu nhầm | Cách khắc phục |
| --- | --- | --- |
| Chỉ báo một phần trăm tổng | Không biết đo đối tượng nào | Báo theo dimension và mẫu số |
| Coi test được viết là test đã chạy | Thiếu execution evidence | Tách designed/executed/passed |
| Coi test FAIL là requirement PASS | Nhầm thực thi với đạt expected | Báo riêng failed coverage |
| Một test liên kết mọi requirement | Traceability không có ý nghĩa | Chỉ liên kết khi có assertion/evidence |
| Dùng code coverage thay business coverage | Code chạy không chứng minh rule đúng | Kết hợp code, requirement, rule, risk |
| Bỏ requirement khó khỏi mẫu số | Tăng tỷ lệ giả | Ghi scope/exclusion và phê duyệt |
| Đếm test thay vì condition | Nhiều test trùng vẫn có coverage thấp | Đo outcome, boundary, transition và risk |
| Risk weight không có policy | Số liệu tùy ý | Công bố cách chấm và owner |
| Không cập nhật sau thay đổi | Báo cáo lỗi thời | Version hóa test basis và snapshot |
| Chỉ nhìn trung bình | Che risk critical chưa đạt | Hiển thị gap theo risk |
| Coi BLOCKED là PASS hoặc EXECUTED | Thiếu bằng chứng | Theo dõi blocked riêng |
| Không kiểm tra oracle | Test có thể xác nhận sai | Review expected và evidence độc lập |

## 15. Ví dụ xuyên suốt: bao phủ đăng ký lớp

### 15.1. Phạm vi và requirement

Giả sử feature đăng ký lớp có các requirement:

- REQ-01: Học viên ACTIVE đăng ký lớp OPEN còn chỗ.
- REQ-02: Không cho đăng ký khi lớp đầy.
- REQ-03: Không tạo registration CONFIRMED trùng cho cùng học viên/lớp.
- REQ-04: Người ngoài lớp không xem được danh sách học viên.
- REQ-05: Báo cáo capacity phản ánh số đăng ký chính xác.

### 15.2. Rule và risk

| Rule ID | Rule | Risk liên quan |
| --- | --- | --- |
| BR-01 | Actor phải ACTIVE | R-06 đăng ký trái quyền |
| BR-02 | Course phải OPEN | R-07 ghi danh vào lớp đóng |
| BR-03 | Used seats nhỏ hơn capacity | R-01 vượt capacity |
| BR-04 | Student/course unique | R-03 duplicate |
| BR-05 | Chỉ member được xem danh sách | R-02 lộ dữ liệu |
| BR-06 | Báo cáo dùng đúng registration state | R-08 sai số liệu |

### 15.3. Test condition và evidence

| Test ID | Condition | Requirement/rule | Risk | Evidence cần có |
| --- | --- | --- | --- | --- |
| REG-01 | ACTIVE + OPEN + còn chỗ | REQ-01, BR-01/02/03 | R-01 | Response và registration record |
| REG-02 | Lớp vừa đạt capacity | REQ-02, BR-03 | R-01 | Không có registration mới, capacity không vượt |
| REG-03 | Hai request tranh chỗ cuối | REQ-02, BR-03 | R-01 | Chỉ một request thành công |
| REG-04 | Retry cùng idempotency key | REQ-03, BR-04 | R-03 | Một record và một event |
| SEC-01 | User ngoài lớp truy cập danh sách | REQ-04, BR-05 | R-02 | Denied response, không lộ body |
| REP-01 | Báo cáo theo registration state | REQ-05, BR-06 | R-08 | Query/result đối chiếu fixture |

### 15.4. Đánh giá coverage

Giả sử:

- Cả 5 requirement có test liên kết.
- 4 requirement đã thực thi đủ test bắt buộc.
- 3 requirement có tất cả test bắt buộc PASS.
- REQ-03 có test retry FAIL.
- REQ-04 đã chạy PASS.
- REQ-05 bị BLOCKED do dataset báo cáo chưa sẵn sàng.

Kết luận:

- Requirement design coverage: 5/5 = 100%.
- Requirement execution coverage: 4/5 = 80%.
- Requirement passing coverage: 3/5 = 60%.

Nếu chỉ báo “100% coverage”, người đọc có thể tưởng feature đã sẵn sàng. Báo cáo đúng phải chỉ rõ duplicate registration đang FAIL và báo cáo capacity đang BLOCKED.

### 15.5. Ưu tiên xử lý

R-02 lộ dữ liệu có impact rất cao; R-03 tạo bản ghi trùng và R-01 vượt capacity cũng có hậu quả đáng kể. Dù tổng coverage đạt 80%, release decision cần xem từng risk item. Một risk critical chưa PASS có thể là release blocker theo policy.

## 16. Bài tập thực hành: xây coverage matrix

Một hệ thống nộp bài có các quy tắc:

1. Chỉ học viên ACTIVE được nộp.
2. Assignment phải OPEN.
3. Nộp trước hoặc đúng deadline theo policy.
4. File phải thuộc loại cho phép và không vượt giới hạn.
5. Retry cùng operation key không tạo submission trùng.
6. Học viên khác không xem được nội dung bài nộp.

Risk register ban đầu:

| Risk | Weight |
| --- | ---: |
| R-01 Nộp bài trái quyền | 5 |
| R-02 Nộp sau deadline | 3 |
| R-03 File độc hại/không hợp lệ được chấp nhận | 5 |
| R-04 Submission bị tạo trùng | 4 |
| R-05 Lộ nội dung bài nộp | 5 |

Test hiện có:

- T-01: Học viên ACTIVE nộp PDF hợp lệ trước deadline – PASS.
- T-02: Học viên INACTIVE nộp bài – PASS.
- T-03: File lớn hơn giới hạn – PASS.
- T-04: Retry cùng operation key – FAIL, tạo hai record.
- T-05: Học viên khác mở URL bài nộp – NOT RUN.

### Câu hỏi

1. Tạo liên kết requirement/rule/risk cho từng test.
2. Những rule/outcome nào chưa có test?
3. Tính requirement design coverage nếu có 6 rule và 5 rule đã có ít nhất một test.
4. Tính execution coverage nếu 4/6 rule có test bắt buộc đã chạy.
5. Tính risk-weighted execution coverage nếu R-01, R-02, R-03 và R-04 đã có evidence thực thi, còn R-05 chưa chạy.
6. Risk nào cần được xử lý trước khi phát hành?
7. Vì sao T-04 không được tính là passing coverage?

### Lời giải định hướng

**1. Liên kết:**

- T-01: rule ACTIVE, assignment OPEN, deadline, file hợp lệ; risk về nộp bài thành công và lưu đúng.
- T-02: rule ACTIVE; R-01.
- T-03: rule file size; R-03.
- T-04: rule idempotency/uniqueness; R-04.
- T-05: rule authorization; R-05.

T-05 chưa chạy nên có thiết kế/traceability nhưng chưa có execution evidence.

**2. Khoảng trống:** cần test assignment CLOSED, deadline đúng và sau deadline, file type không cho phép, boundary đúng giới hạn, quyền truy cập ở API/server-side và các trạng thái/side effect liên quan. Tùy test basis, sáu rule có thể cần nhiều hơn sáu condition.

**3. Requirement design coverage:** 5/6 × 100% ≈ 83,3%.

**4. Execution coverage:** 4/6 × 100% ≈ 66,7%.

**5. Risk-weighted execution coverage:** tổng weight = 5 + 3 + 5 + 4 + 5 = 22. Weight đã thực thi = 5 + 3 + 5 + 4 = 17. Coverage = 17/22 × 100% ≈ 77,3%.

**6. Ưu tiên:** R-01, R-03 và R-05 có weight 5; R-04 đang FAIL với weight 4. Tất cả cần được đánh giá theo policy. Đặc biệt, lỗi duplicate đang có evidence failure và R-05 chưa chạy là khoảng trống bảo mật; không nên chỉ dựa vào phần trăm tổng để quyết định release.

**7. T-04:** test đã thực thi nhưng actual không đạt expected. Nó thuộc execution coverage và failed coverage, không thuộc passing coverage.

## 17. Checklist xây dựng và đọc báo cáo coverage

### Phạm vi và test basis

- [ ] Requirement, rule và risk có ID/version?
- [ ] In-scope và out-of-scope được xác định, có lý do?
- [ ] Test basis và release/build snapshot rõ?
- [ ] Requirement đã được tách thành condition có thể kiểm chứng?

### Traceability

- [ ] Requirement liên kết tới test condition/case?
- [ ] Test liên kết ngược tới requirement/rule/risk?
- [ ] Mỗi liên kết có assertion hoặc evidence tương ứng?
- [ ] Test không có basis và requirement không có test được nhận diện?
- [ ] Thay đổi requirement có impact analysis?

### Rule và risk

- [ ] Positive, negative và boundary conditions đã được xem xét?
- [ ] Decision outcomes và state transitions quan trọng có test?
- [ ] Invariant và side effect được kiểm tra?
- [ ] Risk scenario mô tả actor, trigger và impact?
- [ ] Risk weight có policy và owner?
- [ ] Risk critical/high chưa test, chưa chạy hoặc FAIL được hiển thị riêng?

### Metrics và diễn giải

- [ ] Mẫu số và tử số được định nghĩa?
- [ ] Design, execution và passing coverage được tách?
- [ ] Failed và blocked không bị gộp thành PASS?
- [ ] Not applicable có lý do và phê duyệt?
- [ ] Code coverage không bị dùng thay business coverage?
- [ ] Snapshot có build, requirement version, test run và thời điểm?

### Quyết định

- [ ] Khoảng trống coverage có owner và hành động?
- [ ] Risk chưa được kiểm tra có biện pháp giảm thiểu hoặc chấp nhận chính thức?
- [ ] Release decision xem xét failure và blocked ở risk cao?
- [ ] Báo cáo nêu giới hạn và giả định?

**Ghi nhớ:** bao phủ yêu cầu cho biết cam kết nào có test; bao phủ quy tắc cho biết nhánh, giới hạn, trạng thái và invariant nào đã được kiểm tra; bao phủ rủi ro cho biết những hậu quả quan trọng nào có evidence. Luôn công bố phạm vi, mẫu số và tiêu chí tính. Tách thiết kế, thực thi và kết quả PASS; hiển thị riêng FAIL/BLOCKED và risk cao. Dùng traceability hai chiều để tìm khoảng trống và phân tích tác động thay đổi. Coverage là công cụ hỗ trợ quyết định dựa trên bằng chứng, không phải lời bảo đảm rằng sản phẩm không còn defect.

# Phân biệt thiết kế đủ test với test đã được thực thi

## Mục tiêu và phạm vi

Một bộ test có thể được thiết kế rất đầy đủ: các yêu cầu đã được phân rã, điều kiện kiểm thử đã xác định, test case có dữ liệu đầu vào và kết quả mong đợi, các rủi ro quan trọng đã được bao phủ, và mỗi test đều truy vết được về requirement. Tuy nhiên, nếu chưa chạy test, nhóm chưa có bằng chứng cho biết hệ thống thực tế có đáp ứng các yêu cầu đó hay không. Ngược lại, một báo cáo có hàng nghìn lượt chạy cũng chưa chứng minh phạm vi kiểm thử đủ tốt nếu các test chỉ lặp lại một vài trường hợp dễ hoặc bỏ sót điều kiện rủi ro cao.

Vì vậy, cần phân biệt rõ hai câu hỏi:

- **Thiết kế đã đủ chưa?** Câu hỏi này đánh giá mức độ đầy đủ, đúng đắn, khả thi và có thể truy vết của test design so với yêu cầu, quy tắc, rủi ro và phạm vi hệ thống.
- **Test đã được thực thi chưa và kết quả ra sao?** Câu hỏi này đánh giá những test nào đã thực sự chạy trên một build, môi trường và dữ liệu cụ thể; kết quả có bằng chứng nào; các trường hợp còn lại đang ở trạng thái nào.

Hai câu hỏi liên quan nhưng không thể thay thế nhau. Test case được viết hoặc được review không đồng nghĩa test đã chạy. Một test run thành công cũng không tự chứng minh bộ test được thiết kế đầy đủ. Báo cáo coverage cần thể hiện riêng độ bao phủ của thiết kế, độ bao phủ thực thi, kết quả chạy và những khoảng trống còn lại.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học tập trung vào việc chuyển yêu cầu và quy tắc nghiệp vụ thành test case có đầu vào, expected result và khả năng truy vết rõ ràng. Nội dung hướng dẫn cách xác định test design adequacy, theo dõi trạng thái thực thi, tính coverage với mẫu số minh bạch, xây dựng traceability hai chiều và đánh giá các khoảng trống theo rủi ro. Các kỹ thuật phân lớp tương đương, giá trị biên, bảng quyết định, chuyển trạng thái, tổ hợp tham số và kiểm thử theo rủi ro được dùng để đánh giá thiết kế có bao phủ những điều kiện cần thiết hay chưa.

Sau bài học, người học có thể:

- Phân biệt requirement coverage, test design coverage, execution coverage và pass rate.
- Xác định điều kiện để một test case được coi là đã thiết kế hoàn chỉnh và sẵn sàng chạy.
- Phân biệt test case, test procedure, test run, test result và test evidence.
- Quản lý trạng thái của test từ lúc đề xuất đến lúc thực thi.
- Xây dựng ma trận truy vết từ requirement tới test và từ test ngược về requirement.
- Xác định mẫu số hợp lệ trước khi tính phần trăm coverage.
- Đánh giá coverage theo requirement, condition, boundary, state, risk và platform.
- Nhận diện test bị thiếu, test mồ côi, requirement chưa có test và test chưa chạy.
- Phân biệt PASS, FAIL, BLOCKED, SKIPPED, NOT RUN và INCONCLUSIVE.
- Đánh giá mức độ hoàn tất của một test suite mà không che giấu khoảng trống.
- Ưu tiên thực thi theo rủi ro và mức độ quan trọng của requirement.
- Lập báo cáo có thể kiểm chứng từ test design đến kết quả thực tế.

## 1. Hai lớp bằng chứng: thiết kế và thực thi

### 1.1. Bằng chứng về thiết kế

Bằng chứng thiết kế cho thấy nhóm đã xác định cách kiểm tra yêu cầu. Một test case được thiết kế tốt thường có:
- Test ID ổn định.
- Requirement ID hoặc nguồn quy tắc.
- Mục tiêu và phạm vi.
- Điều kiện tiên quyết.
- Dữ liệu đầu vào.
- Các bước hoặc hành động.
- Expected result có thể quan sát.
- Điều kiện hậu kiểm và side effect cần xác minh.
- Môi trường hoặc dependency cần thiết.
- Mức ưu tiên hoặc rủi ro.
- Liên kết tới test data, fixture hoặc tài liệu hỗ trợ.

Ví dụ, test đăng nhập với mật khẩu sai có thể đã mô tả đầy đủ dữ liệu, hành động, response mong đợi, số lần thử còn lại và trạng thái khóa tài khoản. Đây là bằng chứng rằng tình huống đã được thiết kế. Nó chưa chứng minh phiên bản phần mềm hiện tại thực sự xử lý đúng tình huống đó.

### 1.2. Bằng chứng về thực thi

Bằng chứng thực thi cho thấy test đã được chạy trong một lần kiểm thử cụ thể. Một test result đáng tin cậy cần liên kết được với:
- Test ID và phiên bản test case.
- Run ID hoặc execution ID.
- Build, commit hoặc release được kiểm tra.
- Môi trường và cấu hình.
- Test data hoặc fixture version.
- Người hoặc automation thực hiện.
- Thời điểm chạy.
- Actual result.
- Trạng thái PASS/FAIL hoặc trạng thái ngoại lệ.
- Log, screenshot, trace, report hoặc artifact hỗ trợ.

Nếu không biết test chạy trên build nào, một kết quả PASS có thể không còn giá trị cho build đang được đánh giá. Nếu không lưu actual result hoặc evidence, người review khó xác minh vì sao test được đánh dấu PASS.

### 1.3. Bảng phân biệt

| Khía cạnh | Test design | Test execution |
|---|---|---|
| Câu hỏi | Cần kiểm tra những điều kiện nào và kiểm tra ra sao? | Test đã chạy trong điều kiện nào và quan sát được gì? |
| Đầu vào | Requirement, rule, risk, model, dữ liệu thiết kế | Test case đã sẵn sàng, build, môi trường, dữ liệu chạy |
| Sản phẩm đầu ra | Test condition, test case, procedure, expected result | Actual result, status, execution log, evidence |
| Coverage | Phạm vi điều kiện đã có test thiết kế | Phạm vi test đã thực sự chạy |
| Rủi ro | Bỏ sót requirement hoặc điều kiện quan trọng | Test chưa chạy, chạy sai môi trường hoặc thiếu bằng chứng |
| Kết luận hợp lệ | Thiết kế bao phủ những phạm vi đã định | Các test đã chạy đạt/không đạt trong phạm vi run |

### 1.4. Vì sao không được gộp hai loại coverage?

Giả sử một requirement có 10 test case được thiết kế và review. Tất cả 10 test đều có expected result rõ ràng, nhưng chỉ 4 test đã chạy:
- Test design coverage có thể đạt 100% đối với tập test condition đã xác định.
- Execution coverage mới đạt 40% theo số test case.
- Kết quả của 4 test đã chạy có thể là 3 PASS và 1 FAIL.
- Không thể tuyên bố requirement đã được xác minh đầy đủ chỉ từ 3 test PASS.

Nếu cả 10 test đã chạy nhưng chỉ kiểm tra một nhánh điều kiện, execution coverage theo số test có thể đạt 100%, trong khi condition coverage vẫn thấp. Do đó, cần báo cáo nhiều chiều thay vì một phần trăm duy nhất.

### 1.5. Một test có thể có nhiều lần thực thi

Test case là định nghĩa có thể tái sử dụng. Test run là một lần thực hiện test case trên build và môi trường cụ thể. Một test case có thể:
- Chạy trên nhiều build.
- Chạy lại sau khi sửa defect.
- Chạy trên nhiều browser hoặc OS.
- Chạy với nhiều bộ dữ liệu.
- Chạy trong smoke, regression hoặc release verification.

Không đếm mỗi lần rerun như một test case mới khi tính design coverage. Ngược lại, khi tính execution coverage cho một build, phải xác định rõ đơn vị đếm là test case duy nhất hay các execution instance theo môi trường.

## 2. Vòng đời của test case

### 2.1. Trạng thái thiết kế

Một quy trình có thể dùng các trạng thái sau:

| Trạng thái | Ý nghĩa | Điều kiện chuyển tiếp |
|---|---|---|
| PROPOSED | Tình huống mới được đề xuất | Có mục tiêu và nguồn yêu cầu |
| DRAFT | Đang soạn test case | Đang bổ sung dữ liệu, bước và expected result |
| IN_REVIEW | Chờ review | Nội dung đủ để người khác đánh giá |
| NEEDS_UPDATE | Review phát hiện thiếu hoặc mơ hồ | Có nhận xét cần xử lý |
| APPROVED | Thiết kế được chấp thuận | Đáp ứng tiêu chí chất lượng test design |
| READY | Đã chuẩn bị được môi trường và dữ liệu cần thiết | Có thể đưa vào execution |
| RETIRED | Test không còn phù hợp hoặc đã được thay thế | Có lý do và liên kết thay thế nếu có |

Tên trạng thái có thể khác theo công cụ hoặc quy trình. Điều quan trọng là phân biệt trạng thái soạn thảo, được duyệt và sẵn sàng chạy.

### 2.2. Trạng thái thực thi

Trạng thái thực thi phải được gắn với một run cụ thể:

| Trạng thái | Ý nghĩa | Có tính là đã thực thi? |
|---|---|---|
| NOT RUN | Chưa có execution result cho run đang xét | Không |
| QUEUED | Được lên lịch hoặc chờ worker | Chưa |
| RUNNING | Đang thực thi | Đang thực hiện, chưa có kết quả cuối |
| PASS | Actual result thỏa expected result | Có |
| FAIL | Actual result vi phạm expected result | Có |
| BLOCKED | Không thể tiếp tục do dependency, môi trường hoặc prerequisite | Có attempt, nhưng chưa xác minh được kết quả |
| SKIPPED | Chủ động bỏ qua theo quyết định hoặc điều kiện đã ghi | Không xác minh hành vi |
| INCONCLUSIVE | Có chạy nhưng bằng chứng không đủ để kết luận | Có attempt, không có verdict chắc chắn |
| ABORTED | Bị dừng trước khi hoàn thành | Có attempt, chưa hoàn tất |

Không dùng một trạng thái chung như DONE cho mọi trường hợp. DONE có thể có nghĩa test đã được viết, đã được review hoặc đã chạy; nếu không có định nghĩa, báo cáo sẽ dễ gây hiểu nhầm.

### 2.3. APPROVED không có nghĩa PASS

Một test case ở trạng thái APPROVED chứng minh thiết kế đã được review. Nó không chứng minh phần mềm đạt expected result. PASS chỉ được ghi nhận sau một lần thực thi hợp lệ với bằng chứng phù hợp.

### 2.4. FAIL không làm giảm design coverage

Nếu test đã được thiết kế đúng và chạy ra FAIL, thiết kế vẫn tồn tại và đã được thực thi. Kết quả FAIL là bằng chứng phát hiện vấn đề trong sản phẩm hoặc test oracle cần xem xét. Không loại test FAIL khỏi mẫu số execution coverage để làm phần trăm trông cao hơn.

### 2.5. BLOCKED và SKIPPED phải có lý do

BLOCKED có thể do:
- Environment không sẵn sàng.
- Dependency ngoài phạm vi bị gián đoạn.
- Test data không thể tạo.
- Credential hoặc quyền truy cập chưa có.
- Một defect khác ngăn test tiếp tục.

SKIPPED có thể do:
- Tính năng không nằm trong cấu hình release.
- Test không áp dụng cho platform đang xét.
- Rủi ro đã được chấp nhận và có phê duyệt.
- Test được thay bằng một test khác có bằng chứng tương đương.

Mỗi trạng thái cần reason, owner hoặc quyết định liên quan. Không tự động coi BLOCKED/SKIPPED là PASS.

## 3. Test design adequacy: thế nào là thiết kế đủ?

### 3.1. Đầy đủ so với phạm vi yêu cầu

Thiết kế đủ không có nghĩa phải viết số lượng test case lớn nhất. Nó có nghĩa là các điều kiện quan trọng trong phạm vi đã được chuyển thành test có thể thực hiện và đánh giá. Trước khi đánh giá, cần xác định:
- Requirement nào thuộc phạm vi.
- Phiên bản và trạng thái requirement.
- Các business rule và constraint.
- Các điều kiện, ngoại lệ và negative path.
- Risk và mức độ ảnh hưởng.
- Platform, role, tenant hoặc cấu hình cần hỗ trợ.
- Những phần được loại khỏi phạm vi và lý do.

Nếu phạm vi không được định nghĩa, không có mẫu số ổn định để kết luận thiết kế đã đủ.

### 3.2. Tiêu chí chất lượng của một test case

Một test case thường cần đáp ứng các tiêu chí:

1. **Traceable:** có liên kết đến requirement, rule, risk hoặc lý do kiểm thử.
2. **Specific:** mục tiêu và điều kiện được mô tả đủ rõ.
3. **Executable:** người khác có thể chuẩn bị dữ liệu và thực hiện theo hướng dẫn.
4. **Deterministic enough:** có thể xác định kết quả mong đợi; các yếu tố ngẫu nhiên hoặc bất đồng bộ có cách quan sát phù hợp.
5. **Observable:** expected result có thể kiểm tra bằng response, state, event, record hoặc metric.
6. **Independent where practical:** không phụ thuộc ngầm vào thứ tự test khác, trừ khi phụ thuộc đó là một phần của scenario.
7. **Maintainable:** thay đổi requirement có thể xác định test nào bị ảnh hưởng.
8. **Risk-aware:** mức chi tiết và ưu tiên phù hợp với hậu quả nếu lỗi xảy ra.

### 3.3. Expected result phải có thể đánh giá

Expected result như “hệ thống hoạt động bình thường” hoặc “hiển thị thông báo phù hợp” thường chưa đủ. Nên mô tả:
- Status code hoặc response schema nếu là API.
- Giá trị field quan trọng.
- Trạng thái trước và sau.
- Record hoặc event cần tạo.
- Record hoặc side effect không được tạo.
- Thông báo hoặc lỗi theo contract.
- Deadline nếu kết quả bất đồng bộ.
- Invariant cần giữ.

Ví dụ: sau khi nhập sai mật khẩu lần thứ năm theo policy, hệ thống trả lỗi xác thực theo contract, tài khoản chuyển sang LOCKED, không tạo session mới và ghi audit event tương ứng. Đây là expected result có thể kiểm tra nhiều boundary.

### 3.4. Test condition và test case không giống nhau

Test condition là điều kiện hoặc khía cạnh cần xác minh, ví dụ “tài khoản bị khóa sau ngưỡng đăng nhập sai”. Test case là cách cụ thể để kiểm tra condition đó, với dữ liệu, bước và expected result. Một condition có thể cần nhiều test case:
- Lần sai ngay trước ngưỡng.
- Lần sai đúng tại ngưỡng.
- Lần sai vượt ngưỡng.
- Đăng nhập đúng sau khi đã khóa.
- Hết thời gian khóa.
- Reset counter theo policy.

Đếm condition và đếm test case cho biết hai loại thông tin khác nhau. Không dùng số test case làm đại diện duy nhất cho coverage của requirement.

### 3.5. Đủ test không đồng nghĩa mọi tổ hợp đều được liệt kê

Một requirement có nhiều tham số có thể tạo ra hàng nghìn tổ hợp. Thiết kế đủ cần chọn phương pháp phù hợp:
- Phân lớp tương đương để đại diện các nhóm đầu vào có hành vi tương tự.
- Giá trị biên để kiểm tra vùng dễ sai.
- Bảng quyết định để bao phủ tổ hợp điều kiện và hành động.
- State transition để bao phủ trạng thái và sự kiện.
- Pairwise hoặc combinatorial testing để giảm số tổ hợp nhưng vẫn kiểm tra tương tác tham số quan trọng.
- Risk-based testing để ưu tiên failure mode có hậu quả cao.

Phải ghi rõ tiêu chí lựa chọn và các tổ hợp bị loại hoặc chưa kiểm tra.

## 4. Các chiều coverage cần theo dõi riêng

### 4.1. Requirement coverage

Cho biết bao nhiêu requirement trong phạm vi có ít nhất một test được liên kết.

Một công thức đơn giản:

~~~text
Requirement coverage =
  Số requirement trong phạm vi có ít nhất một test liên kết
  / Tổng số requirement trong phạm vi
  x 100%
~~~

Chỉ số này không nói test liên kết có tốt hay không, có chạy hay không hoặc có bao phủ tất cả rule con hay không.

### 4.2. Test design coverage

Cho biết bao nhiêu test condition hoặc coverage objective đã được chuyển thành test case đủ điều kiện theo tiêu chí đã thống nhất.

~~~text
Test design coverage =
  Số coverage objective có test case được duyệt
  / Tổng số coverage objective trong phạm vi
  x 100%
~~~

Đơn vị đếm có thể là requirement, condition, decision rule, transition, equivalence class hoặc risk scenario. Phải nêu rõ đơn vị được chọn và cách xác định objective.

### 4.3. Execution coverage

Cho biết bao nhiêu test case được yêu cầu chạy đã có một execution attempt hợp lệ hoặc đã có kết quả cuối, tùy định nghĩa báo cáo.

~~~text
Execution coverage =
  Số test case có execution result hợp lệ trong run
  / Tổng số test case được chọn cho run
  x 100%
~~~

Cần nói rõ “execution result hợp lệ” có bao gồm FAIL hay không. Thông thường PASS và FAIL đều là kết quả cuối hợp lệ; BLOCKED, ABORTED hoặc INCONCLUSIVE cần được báo riêng thay vì âm thầm tính như đã xác minh.

Một biến thể hữu ích là completion rate:

~~~text
Execution completion rate =
  Số test case có verdict cuối PASS hoặc FAIL
  / Tổng số test case được chọn cho run
  x 100%
~~~

Hai công thức phải được ghi nhãn rõ; không tráo đổi trong cùng một báo cáo.

### 4.4. Pass rate

Pass rate cho biết tỷ lệ PASS trong số test có verdict PASS hoặc FAIL:

~~~text
Pass rate =
  Số test case PASS
  / (Số PASS + Số FAIL)
  x 100%
~~~

Pass rate không đo mức độ bao phủ. Nếu chỉ chạy 2 test dễ và cả hai PASS, pass rate là 100% nhưng execution coverage có thể rất thấp.

### 4.5. Risk-weighted coverage

Khi các requirement có mức rủi ro khác nhau, có thể tính tỷ trọng risk đã được thiết kế hoặc thực thi:

~~~text
Risk-weighted coverage =
  Tổng trọng số risk của objective đã được bao phủ
  / Tổng trọng số risk của objective trong phạm vi
  x 100%
~~~

Trọng số phải có quy tắc nhất quán, ví dụ dựa trên impact, likelihood và exposure. Không tự thay đổi trọng số sau khi xem kết quả để làm coverage tăng lên. Nên báo cả số liệu coverage thô và risk-weighted.

### 4.6. Các chiều coverage bổ sung

| Chiều coverage | Đơn vị cần theo dõi | Câu hỏi |
|---|---|---|
| Requirement | Requirement ID | Mỗi yêu cầu có test liên kết chưa? |
| Condition/rule | Điều kiện hoặc business rule | Các nhánh quy tắc có được kiểm tra? |
| Equivalence class | Lớp hợp lệ/không hợp lệ | Mỗi lớp quan trọng có đại diện? |
| Boundary | Biên dưới/trên và giá trị lân cận | Có kiểm tra điểm sát biên? |
| Decision | Rule/decision-table row | Các tổ hợp điều kiện cần thiết đã được xét? |
| State transition | Cặp state-event hoặc transition | Chuyển trạng thái hợp lệ và không hợp lệ đã có test? |
| Parameter combination | Pair hoặc combination objective | Tương tác tham số quan trọng đã được bao phủ? |
| Risk | Failure scenario/risk ID | Rủi ro cao đã có test và execution evidence? |
| Platform/configuration | Browser, OS, role, tenant, feature flag | Môi trường được hỗ trợ đã được kiểm tra? |
| Execution | Test ID và run ID | Test nào thực sự có kết quả trong run? |

Không cộng các chiều coverage thành một phần trăm chung nếu không có mô hình và trọng số được giải thích. Mỗi chiều trả lời một câu hỏi khác nhau.

## 5. Xác định mẫu số trước khi tính coverage

### 5.1. Mẫu số phải được đóng phạm vi

Trước khi tính phần trăm, xác định:
- Requirement baseline hoặc version nào.
- Test scope của release/build nào.
- Test suite hoặc test selection nào.
- Platform/environment nào.
- Các test loại trừ và lý do.
- Test case duplicate hoặc retired được xử lý ra sao.
- Thời điểm snapshot của báo cáo.

Nếu requirement được thêm sau khi test plan đã chốt, phải xác định nó có nằm trong mẫu số hiện tại hay thuộc change scope tiếp theo.

### 5.2. Không trộn requirement ngoài phạm vi

Ví dụ release chỉ hỗ trợ browser A và B. Không đưa browser C chưa được hỗ trợ vào mẫu số coverage của release đó. Tuy nhiên, phải ghi rõ browser C nằm ngoài support scope; không được âm thầm bỏ qua để che khoảng trống.

### 5.3. Requirement thay đổi cần versioning

Khi requirement thay đổi:
- Tăng version hoặc ghi revision.
- Xác định test nào bị ảnh hưởng.
- Xác định expected result cũ còn đúng không.
- Thêm hoặc sửa coverage objective.
- Đánh giá execution evidence cũ còn áp dụng không.

Một test PASS trên requirement revision cũ không tự động chứng minh revision mới.

### 5.4. Test bị retire

Test bị retire cần:
- Lý do retire.
- Requirement hoặc risk liên quan.
- Test thay thế nếu có.
- Phiên bản có hiệu lực.
- Ảnh hưởng tới coverage objective.

Không xóa lịch sử execution của test đã retire. Báo cáo lịch sử và báo cáo hiện tại cần dùng đúng baseline.

### 5.5. Test mồ côi và requirement mồ côi

- **Orphan test:** test không có requirement, risk, rule hoặc lý do kiểm thử được ghi nhận.
- **Untested requirement:** requirement trong scope chưa có test liên kết.
- **Uncovered objective:** requirement có test liên kết nhưng condition/rule quan trọng vẫn thiếu.
- **Unexecuted test:** test đã được duyệt nhưng chưa có execution result trong run.

Các loại khoảng trống này cần được phân loại riêng để biết nên sửa thiết kế, bổ sung truy vết hay tổ chức thực thi.

## 6. Truy vết hai chiều từ requirement đến test

### 6.1. Forward traceability

Forward traceability trả lời: mỗi requirement được kiểm tra bằng test nào?

Ví dụ:
- REQ-AUTH-01 → TC-AUTH-001, TC-AUTH-002.
- REQ-AUTH-02 → TC-AUTH-003, TC-AUTH-004, TC-AUTH-005.
- REQ-LOCK-01 → TC-LOCK-001 đến TC-LOCK-004.

Một requirement có thể liên kết nhiều test để bao phủ positive, negative, boundary và state transition.

### 6.2. Backward traceability

Backward traceability trả lời: mỗi test tồn tại để xác minh requirement, risk hoặc quy tắc nào?

Điều này giúp phát hiện test mồ côi, test duplicate và test không còn phù hợp. Nếu một test không có nguồn yêu cầu, nhóm cần ghi lý do rõ, ví dụ exploratory test, regression test cho defect đã biết, security control hoặc compatibility requirement.

### 6.3. Ma trận truy vết

| Requirement | Coverage objective | Test ID | Design status | Execution status | Evidence |
|---|---|---|---|---|---|
| REQ-LOGIN-01 | Credential hợp lệ | TC-LOGIN-001 | APPROVED | PASS | RUN-2026-01 |
| REQ-LOGIN-01 | Password sai | TC-LOGIN-002 | APPROVED | FAIL | RUN-2026-01 |
| REQ-LOCK-01 | Sai đúng ngưỡng khóa | TC-LOCK-001 | APPROVED | NOT RUN | — |
| REQ-LOCK-01 | Đăng nhập khi đang khóa | TC-LOCK-002 | READY | BLOCKED | RUN-2026-01 |
| REQ-RESET-01 | Token hết hạn | — | GAP | NOT RUN | — |

Ma trận cho thấy requirement LOGIN có test và đã chạy nhưng một test FAIL. Requirement LOCK có test nhưng còn NOT RUN/BLOCKED. Requirement RESET chưa có test. Nếu chỉ nhìn tổng số test hoặc pass rate, các khoảng trống này dễ bị bỏ sót.

### 6.4. Quan hệ nhiều-nhiều

Một requirement có thể được kiểm tra bởi nhiều test. Một test cũng có thể xác minh nhiều requirement nếu các expected result độc lập và truy vết rõ ràng. Tuy nhiên, tránh gắn một test vào quá nhiều requirement chỉ để tăng coverage. Mỗi liên kết cần có assertion cụ thể chứng minh test thực sự kiểm tra requirement đó.

### 6.5. Truy vết qua risk và defect

Một chuỗi truy vết có thể là:

~~~text
Requirement
   |
   v
Business rule / risk
   |
   v
Coverage objective
   |
   v
Test condition
   |
   v
Test case
   |
   v
Test run
   |
   v
Actual result + evidence
   |
   v
Defect / release decision
~~~

Defect có thể liên kết ngược về test run, test case, requirement và risk. Khi defect được sửa, test hồi quy cần giữ liên kết tới defect để chứng minh lỗi đã được xác minh lại.

## 7. Đánh giá coverage bằng kỹ thuật thiết kế test

### 7.1. Phân lớp tương đương

Phân lớp tương đương chia miền đầu vào thành các nhóm được kỳ vọng có hành vi tương tự. Để đánh giá design coverage:
1. Xác định input domain.
2. Chia lớp hợp lệ và không hợp lệ.
3. Nêu giả định vì sao các giá trị trong một lớp có hành vi tương đương.
4. Chọn đại diện cho mỗi lớp quan trọng.
5. Liên kết từng lớp với test case.
6. Ghi lớp chưa được kiểm tra và lý do.

Ví dụ tuổi đăng ký hợp lệ từ 18 đến 65:
- Dưới 18: lớp không hợp lệ.
- Từ 18 đến 65: lớp hợp lệ.
- Trên 65: lớp không hợp lệ.
- Giá trị không phải số hoặc bị thiếu: lớp dữ liệu không hợp lệ khác nếu contract phân biệt.

Một test cho tuổi 30 không tự bao phủ lớp dưới 18 hoặc trên 65.

### 7.2. Giá trị biên

Với miền từ 18 đến 65, các giá trị cần xem xét:
- 17, 18, 19.
- 64, 65, 66.

Coverage phải ghi rõ biên nào có test. Một test tại 30 không chứng minh boundary coverage. Nếu giới hạn bao gồm thời gian, kích thước file, số lần retry hoặc số tiền, cần xác định đơn vị và cách làm tròn trước khi chọn giá trị biên.

### 7.3. Bảng quyết định

Với rule có nhiều điều kiện, liệt kê điều kiện và hành động để xác định các rule cần test. Ví dụ quyền truy cập báo cáo phụ thuộc role, tenant match và trạng thái tài khoản. Design review cần xác minh:
- Mỗi rule có kết quả rõ.
- Tổ hợp không thể xảy ra được đánh dấu.
- Rule ưu tiên hoặc conflict được mô tả.
- Test case liên kết với từng rule cần bao phủ.
- Các rule chưa có test được nêu rõ.

Đếm số test case không thay thế số rule được bao phủ.

### 7.4. Chuyển trạng thái

Với state machine, coverage có thể đo theo:
- State coverage: mỗi trạng thái cần thiết có được đi tới?
- Transition coverage: mỗi transition hợp lệ có test?
- Invalid transition coverage: các chuyển trạng thái bị cấm quan trọng có test?
- Event coverage: các sự kiện kích hoạt đã được kiểm tra?
- Transition pair/path coverage: chuỗi chuyển trạng thái quan trọng có test?

Một test chỉ đi CREATED → PAID không chứng minh CANCELLED, REFUNDED hoặc transition không hợp lệ đã được bao phủ.

### 7.5. Tổ hợp tham số

Khi nhiều tham số tạo ra nhiều tổ hợp, có thể dùng:
- Pairwise testing để mỗi cặp giá trị được kết hợp ít nhất một lần.
- t-way testing cho tương tác nhiều tham số quan trọng.
- Orthogonal array hoặc covering array khi phù hợp.
- Risk-based selection để bổ sung tổ hợp đặc biệt.

Báo cáo cần ghi mức kết hợp được chọn, tập giá trị và constraint loại trừ. Pairwise không chứng minh mọi tổ hợp đã được kiểm tra; các interaction có rủi ro cao vẫn cần test riêng.

### 7.6. Kiểm thử theo rủi ro

Với mỗi risk scenario, ghi:
- Failure mode.
- Nguyên nhân hoặc điều kiện kích hoạt.
- Impact.
- Likelihood hoặc exposure.
- Control hiện có.
- Test objective.
- Test ID.
- Execution evidence.
- Residual risk.

Rủi ro cao có thể cần nhiều test ở nhiều tầng và nhiều lần thực thi. Một test được thiết kế cho risk cao nhưng chưa chạy không phải bằng chứng rằng risk đã được kiểm soát.

## 8. Đánh giá trạng thái sẵn sàng trước execution

### 8.1. Readiness criteria

Một test case chỉ nên chuyển READY khi:
- Design đã được review hoặc approve theo quy trình.
- Requirement và expected result không còn mơ hồ trọng yếu.
- Precondition có thể thiết lập.
- Test data có thể tạo hoặc khôi phục.
- Environment và dependency sẵn sàng.
- Steps có thể thực hiện.
- Expected result có cách quan sát.
- Automation hoặc manual procedure đã sẵn sàng.
- Người thực hiện biết cách thu evidence.
- Không có blocker đã biết ngăn test chạy.

READY là trạng thái sẵn sàng, không phải trạng thái đã chạy.

### 8.2. Test data readiness

Kiểm tra:
- Dữ liệu đúng loại và phân bố.
- ID hoặc key không xung đột.
- Quyền truy cập đủ.
- Dữ liệu có thể reset hoặc tái tạo.
- Fixture version được ghi.
- Dữ liệu nhạy cảm được xử lý theo policy.
- Test không phụ thuộc vào dữ liệu do test khác tạo ngầm.

### 8.3. Environment readiness

Kiểm tra:
- Build đúng.
- Feature flag đúng.
- Service/dependency hoạt động.
- Network và credential sẵn sàng.
- Clock/timezone phù hợp.
- Queue hoặc database ở trạng thái dự kiến.
- Monitoring và log có thể truy cập.
- Môi trường không bị test khác làm nhiễu.

Nếu readiness chưa đạt, ghi BLOCKED và nguyên nhân. Không đánh dấu test PASS chỉ vì chưa thể chạy.

### 8.4. Automation readiness

Một test automation có thể được thiết kế nhưng chưa chạy được vì:
- Script chưa hoàn thành.
- Locator hoặc API client không ổn định.
- Fixture thiếu.
- Secret/config chưa được cấp.
- Test runner chưa hỗ trợ môi trường.
- Assertion chưa đáng tin.

Theo dõi automation implementation riêng với test design status và execution status. Test case thủ công vẫn có thể READY nếu quy trình thực hiện rõ.

## 9. Đánh giá execution evidence

### 9.1. Evidence tối thiểu

Một kết quả thực thi nên có:
- Test ID và version.
- Run ID.
- Build/commit.
- Environment.
- Timestamp.
- Actor hoặc automation runner.
- Input/test data reference.
- Actual result.
- Expected result hoặc assertion outcome.
- Status.
- Artifact/log nếu cần.

### 9.2. PASS cần có actual result

Không đánh dấu PASS chỉ vì:
- Script exit code bằng 0 nhưng assertion không chạy.
- Test runner báo “completed” nhưng không ghi nhận assertion.
- Không có exception nhưng không kiểm tra expected state.
- Test bị skip do condition.
- Test không tìm thấy dữ liệu và không có assertion kiểm tra.
- Report chỉ hiển thị tổng số test mà không có test-level result.

PASS phải có bằng chứng cho expected result của test case.

### 9.3. FAIL cần được phân loại

FAIL có thể do:
- Product defect.
- Test data sai.
- Test script defect.
- Environment failure.
- Requirement/expected result không đúng.
- Timing hoặc synchronization issue.

Không sửa test để biến FAIL thành PASS nếu chưa xác định nguyên nhân. Nếu expected result sai do requirement thay đổi, cập nhật thiết kế có version và review phù hợp.

### 9.4. BLOCKED, SKIPPED và INCONCLUSIVE

| Trạng thái | Điều cần ghi |
|---|---|
| BLOCKED | Blocker, owner, dependency và điều kiện gỡ |
| SKIPPED | Lý do, người phê duyệt, phạm vi ảnh hưởng |
| INCONCLUSIVE | Bằng chứng thiếu, nguyên nhân và bước xác minh tiếp |
| ABORTED | Mốc dừng, lý do, trạng thái dữ liệu sau khi dừng |
| NOT RUN | Lý do chưa chạy, ưu tiên và kế hoạch |

Các trạng thái này không phải PASS. Nếu dùng trong execution coverage, phải nói rõ cách tính và báo số lượng riêng.

### 9.5. Rerun và retest

Khi chạy lại:
- Giữ execution history cũ.
- Tạo execution ID mới.
- Ghi build và môi trường mới.
- Liên kết defect nếu có.
- Phân biệt retest xác minh fix với regression test kiểm tra ảnh hưởng phụ.
- Không ghi đè kết quả FAIL cũ bằng PASS mới mà không lưu lịch sử.

Một test case có thể có nhiều execution result. Báo cáo release cần xác định kết quả nào được dùng, ví dụ lần chạy cuối trên candidate build hoặc lần chạy trên đúng environment mục tiêu.

## 10. Ví dụ: coverage của chức năng khóa tài khoản

Giả sử requirement:
- Tài khoản bị khóa sau 5 lần đăng nhập sai liên tiếp.
- Đăng nhập đúng trước lần sai thứ năm reset bộ đếm.
- Trong thời gian khóa, đăng nhập không tạo session.
- Sau 15 phút, tài khoản được mở khóa tự động theo policy.

### 10.1. Coverage objectives

| Objective | Kỹ thuật | Test ID |
|---|---|---|
| Đăng nhập đúng | Positive class | TC-LOCK-001 |
| Sai 4 lần, chưa khóa | Boundary trước ngưỡng | TC-LOCK-002 |
| Sai lần thứ 5 | Boundary tại ngưỡng | TC-LOCK-003 |
| Sai lần thứ 6 sau khi khóa | Negative/state | TC-LOCK-004 |
| Đăng nhập đúng trước ngưỡng reset counter | State transition | TC-LOCK-005 |
| Đăng nhập khi đang khóa | Invalid transition | TC-LOCK-006 |
| Mở khóa sau 15 phút | Time boundary | TC-LOCK-007 |
| Đăng nhập đúng sau khi mở khóa | Recovery/positive | TC-LOCK-008 |

Nếu có yêu cầu cho lockout theo tenant, IP hoặc MFA, cần thêm objective riêng. Danh sách trên chỉ bao phủ phạm vi rule đã nêu.

### 10.2. Trạng thái thiết kế

Giả sử 8 test case đã được viết và review:
- 8/8 objective có test được approve.
- Design coverage của tập objective này là 100%.
- Test data và môi trường đã sẵn sàng cho 6 test.
- Hai test đang chờ clock control và account reset fixture.

Không thể nói toàn bộ 8 test đã READY chỉ vì design coverage đạt 100%.

### 10.3. Trạng thái thực thi

Trong một run:
- TC-LOCK-001: PASS.
- TC-LOCK-002: PASS.
- TC-LOCK-003: FAIL.
- TC-LOCK-004: NOT RUN.
- TC-LOCK-005: PASS.
- TC-LOCK-006: BLOCKED.
- TC-LOCK-007: NOT RUN.
- TC-LOCK-008: NOT RUN.

Khi đó:
- 8 test case đã thiết kế.
- 8 test case đã được approve.
- 5 test có execution attempt nếu tính cả BLOCKED.
- 4 test có verdict cuối PASS/FAIL.
- 3 PASS và 1 FAIL.
- 3 NOT RUN.
- 1 BLOCKED.

Pass rate trong số verdict cuối là 3/(3+1) = 75%. Completion rate theo verdict cuối là 4/8 = 50%. Nếu định nghĩa execution attempt coverage gồm cả BLOCKED thì là 5/8 = 62,5%. Báo cáo phải nêu rõ công thức; không được gọi cả ba chỉ số bằng một tên “coverage”.

### 10.4. Kết luận đúng

Có thể kết luận:
- Thiết kế cho 8 objective trong phạm vi đã được approve.
- Chỉ một phần test đã có verdict.
- Có một failure cần điều tra.
- Một số test chưa chạy và một test đang bị block.
- Chưa đủ bằng chứng để xác nhận toàn bộ rule khóa tài khoản hoạt động đúng.

Không được kết luận requirement đã PASS chỉ vì design coverage đạt 100%.

## 11. Ví dụ: traceability của API phân quyền

Giả sử một API đọc hồ sơ có các requirement:
- Người dùng chỉ đọc hồ sơ thuộc tenant của mình.
- Admin có quyền đọc hồ sơ theo phạm vi được cấp.
- User bị khóa không thể truy cập.
- Response không để lộ trường nhạy cảm.

Ma trận:

| Requirement | Test case | Expected assertion | Execution |
|---|---|---|---|
| AUTH-TENANT-01 | TC-AUTH-001 | Tenant A đọc hồ sơ A thành công | PASS |
| AUTH-TENANT-01 | TC-AUTH-002 | Tenant A đọc hồ sơ B bị từ chối | PASS |
| AUTH-ADMIN-02 | TC-AUTH-003 | Admin đúng scope đọc được | NOT RUN |
| AUTH-ADMIN-02 | TC-AUTH-004 | Admin ngoài scope bị từ chối | NOT RUN |
| AUTH-USER-03 | TC-AUTH-005 | User bị khóa không truy cập được | BLOCKED |
| DATA-MASK-04 | TC-DATA-001 | Field nhạy cảm không xuất hiện | FAIL |

Requirement DATA-MASK-04 có test và đã chạy nhưng FAIL. Requirement AUTH-ADMIN-02 có test design nhưng chưa chạy. AUTH-USER-03 có execution attempt nhưng bị block. Báo cáo cần nêu các tình trạng khác nhau để team biết cần sửa product, gỡ blocker hay tổ chức thêm execution.

## 12. Risk-based coverage và ưu tiên thực thi

### 12.1. Không phải test nào cũng có cùng mức ưu tiên

Ưu tiên có thể dựa trên:
- Impact nếu lỗi xảy ra.
- Likelihood.
- Exposure hoặc số người dùng bị ảnh hưởng.
- Khả năng phát hiện lỗi.
- Mức độ khó phục hồi.
- Quy định pháp lý hoặc cam kết khách hàng.
- Mức thay đổi của component.
- Lịch sử defect.

Có thể dùng thang điểm risk đơn giản, nhưng phải ghi quy tắc. Không để điểm tổng che giấu một failure mode nghiêm trọng.

### 12.2. Ưu tiên execution theo risk

Một thứ tự hợp lý có thể là:
1. Safety/security/financial/data integrity scenarios có impact cao.
2. Luồng business critical.
3. Thay đổi lớn hoặc component có defect history.
4. Boundary và negative path có khả năng gây hậu quả đáng kể.
5. Các compatibility/platform được hỗ trợ.
6. Scenario ít rủi ro hoặc ít sử dụng hơn.

Thứ tự thực tế phụ thuộc release objective và thời gian. Nếu test risk cao bị BLOCKED hoặc NOT RUN, phải đưa thành risk còn tồn tại trong release decision.

### 12.3. Risk coverage và execution coverage là hai chỉ số khác

Một risk có thể có test được thiết kế nhưng chưa chạy. Khi đó:
- Risk design coverage: có kế hoạch kiểm tra.
- Risk execution coverage: có test đã chạy với evidence.
- Risk outcome: kết quả và residual risk.

Không đánh dấu risk đã mitigated chỉ vì test case đã được viết.

### 12.4. Chấp nhận residual risk

Nếu không thể chạy một test trước release:
- Ghi risk và tác động.
- Ghi lý do không chạy.
- Ghi workaround hoặc control bù.
- Ghi người có thẩm quyền chấp nhận.
- Ghi thời hạn hoặc điều kiện xử lý tiếp.
- Ghi test nào sẽ chạy sau release nếu được phép.

Quyết định chấp nhận risk là quyết định quản trị có chủ sở hữu; tester không tự chuyển NOT RUN thành PASS.

## 13. Coverage theo tầng và môi trường

### 13.1. Unit, integration, system và acceptance

Một requirement có thể được kiểm tra ở nhiều tầng:
- Unit test xác minh logic cục bộ.
- Integration test xác minh phối hợp giữa các thành phần.
- System test xác minh hành vi qua nhiều boundary.
- Acceptance test xác minh mục tiêu nghiệp vụ với stakeholder.

Một requirement có unit test PASS không tự chứng minh tích hợp hoặc end-to-end hoạt động đúng. Ma trận cần ghi tầng nào cung cấp bằng chứng cho từng phần của requirement.

### 13.2. Platform và configuration coverage

Nếu sản phẩm hỗ trợ nhiều browser, OS, role, tenant hoặc feature flag:
- Xác định tập cấu hình được hỗ trợ.
- Chọn tổ hợp theo usage và risk.
- Liên kết test với từng tổ hợp.
- Ghi cấu hình đã thực thi.
- Ghi phần chưa chạy.

Một test PASS trên Chrome không chứng minh Firefox hoặc Safari đạt yêu cầu nếu các browser đó nằm trong support scope.

### 13.3. Environment coverage

Có thể có:
- Local.
- CI.
- Test integration.
- Staging.
- Production-like.
- Production synthetic/monitoring.

Không phải test nào cũng cần chạy trên mọi môi trường. Chọn theo rủi ro và mục tiêu. Bằng chứng cần ghi đúng môi trường, tránh dùng kết quả local để đại diện production khi điều kiện khác biệt đáng kể.

## 14. Quản lý test suite khi requirement thay đổi

### 14.1. Impact analysis

Khi requirement hoặc business rule thay đổi:
1. Xác định requirement ID và revision.
2. Tìm các test liên kết trực tiếp.
3. Tìm test liên kết qua rule, state, data model hoặc dependency.
4. Đánh giá expected result và test data.
5. Đánh giá automation và fixture.
6. Xác định execution evidence cũ còn áp dụng không.
7. Cập nhật coverage objective và báo cáo.

### 14.2. Không để test cũ tạo cảm giác coverage giả

Một test có thể vẫn PASS nhưng không còn kiểm tra requirement mới. Ví dụ rule đổi ngưỡng khóa tài khoản từ 5 lên 3 lần, test cũ vẫn kiểm tra lần thứ năm. Test chạy thành công nhưng đã lỗi thời so với requirement.

Cần version hóa requirement và test design, đánh dấu test cần review khi source thay đổi.

### 14.3. Regression selection

Chọn regression test dựa trên:
- Component thay đổi.
- Dependency và integration boundary.
- Requirement liên quan.
- Risk và lịch sử defect.
- Coverage objective bị ảnh hưởng.
- Test có khả năng phát hiện regression.

Không chỉ chọn test vì chúng chạy nhanh hoặc từng PASS.

## 15. Báo cáo coverage rõ ràng

### 15.1. Báo cáo nên có nhiều chỉ số

Một báo cáo hữu ích có thể bao gồm:

| Chỉ số | Giá trị ví dụ | Diễn giải |
|---|---:|---|
| Requirements in scope | 20 | Mẫu số requirement |
| Requirements linked to tests | 18 | 2 requirement chưa có test |
| Coverage objectives | 50 | Condition/rule/boundary đã xác định |
| Objectives with approved tests | 45 | 5 objective còn gap |
| Approved test cases | 62 | Test design được duyệt |
| Ready test cases | 55 | Có thể thực thi |
| Selected for run | 50 | Tập được chọn cho run |
| PASS | 35 | Verdict đạt |
| FAIL | 5 | Verdict không đạt |
| BLOCKED | 4 | Attempt bị chặn |
| NOT RUN | 6 | Chưa có attempt |
| Pass rate | 87,5% | 35/(35+5) |
| Execution completion | 80% | (35+5)/50 |
| Design objective coverage | 90% | 45/50 |

Các con số minh họa. Luôn hiển thị tử số/mẫu số, định nghĩa và snapshot time. Không lấy 35 PASS chia cho 62 test được duyệt rồi gọi đó là pass rate của run nếu chỉ 50 test được chọn.

### 15.2. Phân biệt dashboard thiết kế và dashboard thực thi

Dashboard thiết kế có thể thể hiện:
- Requirement có test liên kết.
- Objective có test.
- Test ở DRAFT/IN_REVIEW/APPROVED/READY.
- Test mồ côi.
- Coverage gap.
- Risk chưa có test.

Dashboard thực thi có thể thể hiện:
- Test được chọn.
- PASS/FAIL.
- BLOCKED/SKIPPED/INCONCLUSIVE/NOT RUN.
- Completion rate.
- Pass rate.
- Defect và rerun.
- Build/environment/run ID.

Không trộn các status vào cùng một biểu đồ nếu người xem không thể phân biệt design status với execution status.

### 15.3. Hiển thị khoảng trống thay vì che chúng

Báo cáo nên làm rõ:
- Requirement chưa có test.
- Objective chưa có test.
- Test chưa approve.
- Test chưa READY.
- Test NOT RUN.
- Test BLOCKED.
- Test INCONCLUSIVE.
- Test FAIL.
- Risk chưa có execution evidence.
- Platform chưa được kiểm tra.

Một báo cáo tốt giúp người đọc thấy phần nào đã được chứng minh và phần nào còn chưa biết.

## 16. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Coi test đã viết là test đã chạy | Coverage thực thi bị phóng đại | Tách design status và execution status |
| Coi APPROVED là PASS | Nhầm chất lượng thiết kế với kết quả sản phẩm | PASS chỉ sau execution hợp lệ |
| Chỉ đếm số test case | Bỏ sót condition hoặc rule chưa bao phủ | Theo dõi coverage objectives |
| Không xác định mẫu số | Phần trăm coverage không có ý nghĩa | Chốt scope và snapshot |
| Loại test FAIL khỏi execution denominator | Làm đẹp báo cáo | PASS và FAIL đều là verdict |
| Coi BLOCKED/SKIPPED là PASS | Che rủi ro chưa được xác minh | Báo riêng và ghi lý do |
| Chỉ truy vết một chiều | Có test mồ côi hoặc requirement chưa được kiểm tra | Dùng forward/backward traceability |
| Gắn một test vào nhiều requirement không có assertion | Tăng coverage giả | Mỗi link cần assertion cụ thể |
| Chỉ test một giá trị đại diện | Bỏ sót boundary và invalid class | Dùng EP và boundary analysis |
| Chỉ kiểm tra state cuối | Bỏ sót transition hoặc event không hợp lệ | Thiết kế state/transition coverage |
| Dùng pairwise cho mọi rủi ro | Bỏ sót interaction nhiều chiều | Bổ sung t-way/risk-specific cases |
| Dùng risk score để loại hết test impact cao | Che giấu rủi ro nghiêm trọng | Review risk riêng và phê duyệt |
| Ghi đè FAIL bằng PASS khi rerun | Mất lịch sử defect | Lưu execution instance riêng |
| Không version requirement/test | Test cũ có thể không còn đúng | Version và impact analysis |
| Dùng unit PASS làm bằng chứng E2E | Bỏ sót integration failure | Theo dõi coverage theo test level |
| Không ghi môi trường | Kết quả không thể tái hiện | Liên kết build/config/environment |
| Không lưu actual result | PASS không thể xác minh | Lưu evidence và assertion outcome |
| Gộp mọi trạng thái thành DONE | Không biết test đã được duyệt hay chạy | Dùng lifecycle status riêng |

## 17. Quy trình đánh giá thiết kế và thực thi

1. **Chốt baseline yêu cầu:** xác định requirement, revision, business rule và scope.
2. **Phân rã coverage objective:** condition, decision, equivalence class, boundary, transition, parameter và risk.
3. **Xác định test condition:** mô tả điều kiện cần xác minh.
4. **Viết test case:** input, precondition, action, expected result và hậu kiểm.
5. **Liên kết traceability:** requirement/risk/rule ↔ objective ↔ test ID.
6. **Review design adequacy:** kiểm tra tính đúng, đủ, rõ và khả thi.
7. **Đánh dấu trạng thái design:** DRAFT, IN_REVIEW, APPROVED, READY hoặc trạng thái quy trình.
8. **Chuẩn bị execution:** build, environment, test data, credentials và automation.
9. **Chọn test run:** xác định test suite, platform và risk priority.
10. **Thực thi:** tạo execution record riêng cho mỗi test/run.
11. **Thu evidence:** actual result, logs, trace, screenshot và artifact.
12. **Phân loại kết quả:** PASS, FAIL, BLOCKED, SKIPPED, INCONCLUSIVE hoặc ABORTED.
13. **Tính coverage:** công bố rõ numerator, denominator, scope và công thức.
14. **Phân tích gap:** requirement/objective chưa có test, test chưa chạy và risk chưa có evidence.
15. **Quyết định tiếp theo:** bổ sung design, gỡ blocker, chạy test, sửa defect hoặc chấp nhận residual risk có phê duyệt.
16. **Cập nhật traceability:** liên kết defect, retest, release và requirement revision.

## 18. Mẫu biểu dùng trong thực tế

### 18.1. Mẫu coverage objective

| Field | Nội dung |
|---|---|
| Objective ID | COV-LOGIN-001 |
| Requirement ID | REQ-LOGIN-01 |
| Rule/condition | Sai mật khẩu tại ngưỡng khóa |
| Technique | Boundary value / state transition |
| Expected behavior | Account chuyển LOCKED, không tạo session |
| Risk | High |
| Required platform | API / Web |
| Test IDs | TC-LOCK-003, TC-LOCK-006 |
| Design status | APPROVED |
| Execution status | Một phần đã chạy |

### 18.2. Mẫu test case

| Field | Nội dung |
|---|---|
| Test ID | TC-LOCK-003 |
| Requirement ID | REQ-LOCK-01 |
| Objective ID | COV-LOGIN-001 |
| Title | Khóa tài khoản tại lần đăng nhập sai thứ năm |
| Preconditions | Account active, counter = 4 |
| Input | Credential sai |
| Steps | Gửi request đăng nhập |
| Expected response | Authentication rejected theo contract |
| Expected state | Account = LOCKED |
| Negative assertion | Không tạo session |
| Evidence | API response, account state, audit event |
| Design status | APPROVED |
| Execution status | NOT RUN |

### 18.3. Mẫu execution record

| Field | Nội dung |
|---|---|
| Execution ID | EX-2026-001 |
| Test ID/version | TC-LOCK-003/v2 |
| Run ID | RUN-2026-01 |
| Build | Commit/build identifier |
| Environment | Staging |
| Test data | Fixture version/reference |
| Executor | Tester/automation runner |
| Start/end | Timestamp |
| Actual result | Mô tả quan sát |
| Status | PASS / FAIL / BLOCKED / ... |
| Evidence | Log, trace, screenshot, report |
| Defect ID | Nếu FAIL do product defect |

### 18.4. Mẫu traceability matrix

| Requirement | Objective | Test IDs | Design state | Run state | Gap/defect |
|---|---|---|---|---|---|
| REQ-01 | OBJ-01 | TC-001, TC-002 | APPROVED | PASS, FAIL | DEF-101 |
| REQ-02 | OBJ-02 | TC-003 | READY | NOT RUN | Chờ execution |
| REQ-03 | OBJ-03 | — | GAP | NOT RUN | Thiếu test design |

### 18.5. Mẫu coverage summary

| Coverage dimension | Numerator | Denominator | Result |
|---|---:|---:|---:|
| Requirement linked | 18 | 20 | 90% |
| Objective designed | 45 | 50 | 90% |
| Test approved | 62 | 70 | 88,6% |
| Execution verdict | 40 | 50 | 80% |
| PASS among verdicts | 35 | 40 | 87,5% |
| High-risk objectives executed | 8 | 10 | 80% |

Luôn kèm định nghĩa từng cột và lý do loại trừ. Các số ở đây chỉ là ví dụ để minh họa cách báo cáo.

## 19. Checklist trước khi bàn giao

### Thiết kế

- [ ] Requirement baseline và phạm vi được xác định.
- [ ] Mỗi requirement có coverage objective phù hợp.
- [ ] Điều kiện, rule và ngoại lệ quan trọng đã được phân rã.
- [ ] Phân lớp tương đương có lớp hợp lệ và không hợp lệ.
- [ ] Giá trị biên có điểm sát biên cần kiểm tra.
- [ ] Bảng quyết định bao phủ các rule quan trọng.
- [ ] State transition có state và transition objective.
- [ ] Tổ hợp tham số có phương pháp chọn và constraint rõ.
- [ ] Risk cao có test objective.
- [ ] Test case có input, precondition, steps và expected result.
- [ ] Expected result có thể quan sát và đánh giá.
- [ ] Test có liên kết requirement/rule/risk.
- [ ] Test mồ côi và requirement mồ côi đã được xem xét.
- [ ] Design status và readiness status được phân biệt.

### Thực thi

- [ ] Build, environment và test data được ghi.
- [ ] Test run có ID và thời điểm.
- [ ] Mỗi test có execution record riêng.
- [ ] PASS có actual result và evidence.
- [ ] FAIL được phân loại và liên kết defect khi phù hợp.
- [ ] BLOCKED/SKIPPED/INCONCLUSIVE có lý do.
- [ ] NOT RUN được giữ rõ trong báo cáo.
- [ ] Rerun không ghi đè lịch sử.
- [ ] Requirement revision được đối chiếu với test version.
- [ ] Test được chạy trên platform/configuration cần thiết.

### Coverage và báo cáo

- [ ] Mẫu số và phạm vi snapshot được xác định.
- [ ] Requirement coverage tách khỏi execution coverage.
- [ ] Design coverage tách khỏi pass rate.
- [ ] PASS và FAIL được tính là verdict khi tính completion.
- [ ] BLOCKED và SKIPPED được báo riêng.
- [ ] Coverage theo condition, boundary, transition và risk được xem xét.
- [ ] Risk-weighted coverage có quy tắc trọng số.
- [ ] Forward và backward traceability đều có thể kiểm tra.
- [ ] Các gap và residual risk được hiển thị.
- [ ] Kết luận không đánh đồng test đã thiết kế với test đã chạy.

## Kết luận

Thiết kế đủ test và thực thi test là hai lớp bằng chứng khác nhau. Thiết kế cho biết nhóm đã xác định cách kiểm tra requirement, rule, boundary, state và risk. Thực thi cho biết hệ thống thực tế phản hồi ra sao trên một build, môi trường và dữ liệu cụ thể. Một test được approve chưa phải PASS; một bộ test chạy hết cũng chưa chắc bao phủ đúng những điều kiện quan trọng.

Hãy xác định baseline và coverage objective trước khi tính phần trăm. Theo dõi riêng requirement coverage, test design coverage, execution coverage, completion rate và pass rate; công bố tử số, mẫu số và trạng thái BLOCKED/SKIPPED/NOT RUN. Duy trì traceability hai chiều từ requirement tới objective, test case, execution record và evidence. Khi có thay đổi, defect hoặc test chưa chạy, cập nhật liên kết và residual risk để báo cáo thể hiện chính xác điều đã được thiết kế, điều đã được xác minh và điều vẫn còn chưa biết.


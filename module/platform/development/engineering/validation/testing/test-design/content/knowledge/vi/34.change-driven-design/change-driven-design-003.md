# Giữ lịch sử thay đổi kết quả mong đợi và lý do

## Mục tiêu và phạm vi

Expected result là căn cứ để quyết định một hành vi của hệ thống có đúng hay không. Khi requirement, quy tắc nghiệp vụ, API contract hoặc quyết định sản phẩm thay đổi, expected result cũng có thể thay đổi. Nếu nhóm sửa trực tiếp test cũ để phản ánh hành vi mới mà không lưu lịch sử, những bằng chứng trước đây sẽ mất ngữ cảnh: người review không còn biết phiên bản phần mềm cũ đã được đánh giá theo quy tắc nào, vì sao kết quả được chấp nhận lúc đó, ai phê duyệt thay đổi và từ thời điểm nào kỳ vọng mới có hiệu lực.

Trong thiết kế kiểm thử theo thay đổi, mỗi expected result cần có nguồn gốc và lịch sử. Một lần thực thi phải gắn với đúng phiên bản requirement, test case, dữ liệu và oracle đã dùng tại thời điểm chạy. Khi kỳ vọng thay đổi, nhóm cần tạo revision mới hoặc một bản kế thừa có liên kết, ghi lý do, tác động, ngày hiệu lực và phê duyệt. Kết quả PASS của lần chạy cũ vẫn phải được hiểu theo expected result cũ; không được diễn giải lại bằng kỳ vọng mới.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học tập trung vào cách giữ lịch sử thay đổi của expected result và lý do thay đổi. Người học sẽ xem xét baseline, versioning, decision log, traceability, test oracle, golden data, snapshot, API contract, dữ liệu kiểm thử, approval và audit. Mục tiêu là bảo đảm thay đổi có thể được giải thích, kiểm tra và truy vết từ yêu cầu đến test, execution result và quyết định phát hành.

Sau bài học, người học có thể:

- Giải thích vì sao expected result cần được quản lý theo phiên bản.
- Phân biệt thay đổi requirement với thay đổi test oracle hoặc test implementation.
- Giữ nguyên bằng chứng của các lần chạy trước khi kỳ vọng thay đổi.
- Ghi lại lý do nghiệp vụ, nguồn quyết định, người phê duyệt và ngày hiệu lực.
- Liên kết revision của requirement, test case, test data và expected result.
- Phân tích tác động của thay đổi tới test suite và coverage objective.
- Xử lý thay đổi có hiệu lực theo thời điểm, tenant, phiên bản API hoặc feature flag.
- Quản lý snapshot, golden file và dữ liệu chuẩn mà không làm mất lịch sử.
- Phân biệt intentional behavior change với regression.
- Thiết kế migration và compatibility test cho hành vi cũ/mới.
- Truy vết defect, waiver, release decision và retest.
- Xây dựng quy trình review để lịch sử thay đổi đầy đủ, dễ kiểm tra và có thể kiểm toán.

## 1. Vì sao cần giữ lịch sử expected result?

### 1.1. Expected result là một phần của hợp đồng kiểm thử

Một test case không chỉ gồm input và steps. Expected result thể hiện điều hệ thống phải làm theo requirement đang có hiệu lực. Ví dụ, khi khách hàng hủy đơn:
- Trước đây, phí hủy được tính cố định.
- Sau một quyết định sản phẩm, phí được tính theo thời điểm hủy.
- Sau một thay đổi pháp lý, một nhóm khách hàng được miễn phí.

Nếu test chỉ giữ kỳ vọng cuối cùng, nhóm không còn biết tại sao một bản build trước đó bị đánh giá FAIL hoặc PASS. Nếu sửa lịch sử execution để thay expected result cũ bằng giá trị mới, bằng chứng đã được tạo tại thời điểm trước sẽ mất tính toàn vẹn.

### 1.2. Thay đổi kỳ vọng không nhất thiết là sửa test sai

Expected result có thể thay đổi vì:
- Business rule thay đổi.
- Requirement được làm rõ.
- API contract đổi schema hoặc semantics.
- Chính sách giá, thuế hoặc quyền truy cập thay đổi.
- Quy định pháp lý hoặc tiêu chuẩn được cập nhật.
- Product owner chấp thuận một ngoại lệ.
- Defect được xác nhận và expected result ban đầu thực ra đã sai.
- Test oracle hoặc dữ liệu chuẩn có lỗi.
- Hệ thống chuyển sang một phiên bản hoặc cấu hình khác.

Cần phân biệt nguyên nhân. Một behavior change được phê duyệt có thể là thay đổi đúng; một expected result được sửa để che một defect là thay đổi sai.

### 1.3. Lịch sử hỗ trợ quyết định release

Khi đánh giá một release, nhóm có thể cần trả lời:
- Build trước được kiểm tra theo rule nào?
- Build hiện tại được kiểm tra theo rule nào?
- Kỳ vọng thay đổi theo quyết định nào?
- Những test nào đã được chạy lại?
- Test nào chưa chạy theo revision mới?
- Có customer hoặc tenant nào còn dùng rule cũ?
- Có rủi ro tương thích ngược không?
- Ai chấp nhận phần chưa được xác minh?

Nếu không có lịch sử, các câu trả lời phụ thuộc vào trí nhớ hoặc trao đổi rời rạc, làm giảm khả năng giải thích và kiểm toán.

### 1.4. Không được viết lại quá khứ

Một nguyên tắc quan trọng là giữ nguyên execution record đã hoàn tất. Nếu test TC-ORDER-014 version 1 chạy trên build B100 với expected result ER-1 và PASS, record đó tiếp tục ghi:
- Test version: 1.
- Expected result version: ER-1.
- Requirement revision: R3.
- Build: B100.
- Actual result và evidence tại thời điểm đó.

Khi rule đổi, tạo test version 2 hoặc revision mới với expected result ER-2. Lần chạy mới tham chiếu phiên bản mới. Không cập nhật record cũ để hiển thị như thể build B100 đã được đánh giá theo ER-2.

### 1.5. Lịch sử phải có ý nghĩa, không chỉ có timestamp

Một dòng “updated at 10:32” không giải thích:
- Điều gì thay đổi?
- Vì sao thay đổi?
- Kết quả cũ nào bị ảnh hưởng?
- Thay đổi có hiệu lực từ khi nào?
- Ai phê duyệt?
- Test nào phải chạy lại?

Lịch sử hữu ích cần nội dung thay đổi và quan hệ giữa các phiên bản, không chỉ thời gian sửa file.

## 2. Phân biệt requirement, test case, oracle và actual result

### 2.1. Requirement revision

Requirement mô tả hành vi hoặc giới hạn được yêu cầu. Mỗi revision cần định danh ổn định và lịch sử:
- Requirement ID.
- Revision/version.
- Nội dung hoặc rule.
- Trạng thái: proposed, approved, superseded.
- Ngày hiệu lực.
- Nguồn quyết định.
- Người sở hữu và người phê duyệt.
- Các requirement thay thế hoặc liên quan.

Không dùng cùng một ID và âm thầm thay nghĩa nếu quy trình cần truy vết phiên bản. Có thể giữ ID ổn định và tăng revision.

### 2.2. Test case revision

Test case mô tả cách xác minh một hoặc nhiều requirement. Revision có thể thay đổi khi:
- Input hoặc precondition thay đổi.
- Steps thay đổi.
- Expected result thay đổi.
- Test data hoặc setup thay đổi.
- Phạm vi platform thay đổi.
- Oracle hoặc assertion được sửa.

Một thay đổi nhỏ về wording không nhất thiết làm thay đổi semantics. Quy trình cần phân loại editorial update và behavioral update để quyết định có tăng revision hay không.

### 2.3. Test oracle revision

Test oracle là cơ chế hoặc nguồn dùng để xác định kết quả đúng. Ví dụ:
- Một rule tính phí.
- Một bảng thuế có version.
- Một golden file.
- Một schema contract.
- Một model/reference implementation.
- Một bộ expected response.
- Một invariant kiểm tra database.

Oracle có thể thay đổi độc lập với test steps. Nếu oracle đổi mà test case không đổi, vẫn cần lưu version của oracle để hiểu kết quả execution.

### 2.4. Actual result

Actual result là điều quan sát được khi chạy. Nó không được thay đổi chỉ vì expected result mới xuất hiện. Nếu actual result cũ là 100.000 đồng, kỳ vọng mới là 95.000 đồng, record cũ vẫn lưu actual 100.000 đồng cùng expected 100.000 đồng của revision cũ. Lần chạy theo revision mới sẽ so sánh với expected 95.000 đồng.

### 2.5. Evidence và verdict

Evidence là dữ liệu hỗ trợ verdict:
- Request/response.
- Database snapshot.
- Event hoặc audit record.
- Log và trace.
- Screenshot hoặc video.
- Metric.
- Hash của artifact.
- Kết quả từ external provider.

Verdict PASS/FAIL được xác định theo expected result và oracle cụ thể. Khi oracle bị xác nhận sai, cần tạo một quyết định sửa test, đánh giá lại các kết quả liên quan và giữ lịch sử verdict ban đầu.

## 3. Mô hình versioning cho expected result

### 3.1. Dùng revision rõ ràng

Một mô hình đơn giản:
- Requirement REQ-FEE-01 revision 3.
- Test TC-FEE-014 revision 2.
- Oracle OR-FEE-2026-04.
- Test data set DATA-FEE-07.
- Execution RUN-2026-0421-03.

Execution record lưu tham chiếu đến tất cả phiên bản liên quan. ID có thể được tổ chức đặt theo convention riêng; điều quan trọng là không nhập nhằng giữa revision của requirement, test và oracle.

### 3.2. Khi nào cần tạo revision mới?

Nên tạo revision mới nếu thay đổi làm thay đổi:
- Hành vi được xác minh.
- Input domain hoặc equivalence class.
- Expected value, status hoặc side effect.
- Điều kiện pass/fail.
- Phạm vi role, tenant, platform hoặc API version.
- Ngưỡng, đơn vị hoặc cách tính metric.
- Nguồn dữ liệu chuẩn.
- Điều kiện hậu kiểm hoặc invariant.

Có thể chỉ ghi lịch sử chỉnh sửa nếu thay đổi không ảnh hưởng semantics, ví dụ sửa lỗi chính tả hoặc cải thiện cách diễn đạt nhưng không thay đổi hành động và kết quả mong đợi. Nếu không chắc, cần review để xác định ảnh hưởng.

### 3.3. Immutable execution reference

Mỗi run nên lưu snapshot hoặc tham chiếu bất biến tới:
- Test case revision.
- Expected result/oracle revision.
- Requirement revision.
- Test data version.
- Build artifact.
- Environment/configuration.
- Automation script version.
- Dependency/provider contract version nếu liên quan.

Nếu hệ thống quản lý test chỉ lưu link tới “latest”, link đó không đủ để tái hiện kết quả lịch sử. Cần lưu revision ID, artifact ID hoặc snapshot hash.

### 3.4. Version number và semantic change

Có thể dùng:
- Major revision: thay đổi semantics hoặc phạm vi ảnh hưởng lớn.
- Minor revision: bổ sung condition hoặc test scenario tương thích.
- Patch revision: sửa mô tả không thay đổi semantics.

Đây chỉ là convention. Nếu công cụ chỉ hỗ trợ số revision tăng dần, hãy ghi loại thay đổi trong change log. Không dùng semantic versioning nếu nó gây thêm độ phức tạp mà nhóm không cần.

### 3.5. Superseded thay vì xóa

Khi test hoặc expected result không còn áp dụng:
- Đánh dấu superseded/retired.
- Ghi revision thay thế.
- Ghi ngày ngừng hiệu lực.
- Giữ lịch sử execution.
- Giữ liên kết requirement và defect.
- Nêu lý do loại bỏ.

Xóa hẳn có thể phá traceability, đặc biệt khi cần điều tra release hoặc sự cố cũ.

## 4. Ghi lý do thay đổi một cách có thể kiểm chứng

### 4.1. Một change rationale tốt trả lời những câu hỏi nào?

Mỗi thay đổi semantics cần ghi:
1. Điều gì thay đổi?
2. Hành vi cũ là gì?
3. Hành vi mới là gì?
4. Vì sao cần thay đổi?
5. Nguồn yêu cầu hoặc bằng chứng nào hỗ trợ?
6. Ai đề xuất và ai phê duyệt?
7. Thời điểm hiệu lực là khi nào?
8. Thành phần, tenant, API version hoặc release nào bị ảnh hưởng?
9. Test và evidence nào cần cập nhật?
10. Có rủi ro hoặc ngoại lệ nào được chấp nhận?

Lý do “theo yêu cầu mới” chưa đủ nếu không có requirement ID, decision record hoặc nguồn có thể truy cập.

### 4.2. Phân biệt nguyên nhân và giải pháp

Ví dụ:
- Nguyên nhân: chính sách miễn phí hủy đơn được mở rộng cho đơn chưa được xác nhận.
- Quyết định: phí hủy bằng 0 cho trạng thái CREATED và PENDING.
- Thay đổi expected result: từ 20.000 đồng sang 0 đồng cho hai trạng thái đó.
- Phạm vi: đơn mới từ ngày hiệu lực, theo region đã xác định.
- Test cần bổ sung: boundary theo state, region và thời điểm.

Không ghi rationale chỉ là “đổi expected fee thành 0”. Đó là mô tả sửa test, không phải lý do nghiệp vụ.

### 4.3. Decision log

Một decision log có thể chứa:
- Decision ID.
- Ngày tạo và ngày hiệu lực.
- Bối cảnh.
- Vấn đề cần quyết định.
- Các phương án đã xem xét.
- Quyết định được chọn.
- Lý do và trade-off.
- Người phê duyệt.
- Requirement và test bị ảnh hưởng.
- Kế hoạch migration/rollback.

Decision log giúp người khác hiểu vì sao phương án được chọn, kể cả khi người ra quyết định không còn tham gia dự án.

### 4.4. Phân biệt change request, defect và clarification

- **Change request:** yêu cầu thay đổi behavior đã được chấp nhận trước đó.
- **Defect:** behavior hiện tại không đáp ứng requirement có hiệu lực.
- **Clarification:** làm rõ ý nghĩa của requirement còn mơ hồ, có thể xác nhận behavior vốn đã được dự định.
- **Test correction:** test oracle hoặc test implementation ban đầu sai.
- **Environment/data correction:** test setup không đúng điều kiện đã định.

Các loại này có thể dẫn đến sửa expected result, nhưng lý do và tác động khác nhau. Phân loại đúng giúp tránh ghi defect thành feature change hoặc ngược lại.

### 4.5. Không dùng rationale để hợp thức hóa kết quả

Nếu test FAIL, không sửa expected result chỉ để làm nó PASS. Trước khi thay đổi cần chứng minh một trong các điều kiện:
- Requirement chính thức đã thay đổi.
- Requirement ban đầu được hiểu sai và đã có quyết định làm rõ.
- Oracle có lỗi được xác nhận.
- Test setup không phản ánh điều kiện yêu cầu.

Nếu không có bằng chứng, giữ FAIL và mở defect hoặc requirement question.

## 5. Phân tích tác động khi expected result thay đổi

### 5.1. Bắt đầu từ nguồn thay đổi

Xác định:
- Requirement ID và revision.
- Rule hoặc decision bị thay đổi.
- Thành phần và API bị ảnh hưởng.
- Effective date.
- Release/version.
- Tenant, region, role hoặc feature flag.
- Dữ liệu hiện hữu có bị ảnh hưởng không.

Đừng chỉ tìm chuỗi expected value trong test file; một rule có thể được dùng ở nhiều test, service và test data fixture.

### 5.2. Tìm test phụ thuộc trực tiếp và gián tiếp

Một thay đổi có thể ảnh hưởng:
- Test case liên kết trực tiếp.
- Test dùng chung oracle.
- Test dùng fixture hoặc golden data.
- Regression test cho behavior liên quan.
- API contract test.
- State transition test.
- Report/export test.
- Integration test với downstream consumer.
- Test trên các platform hoặc configuration khác.

Traceability phải cho phép tìm cả quan hệ trực tiếp và phụ thuộc qua dữ liệu hoặc component.

### 5.3. Đánh giá coverage objective

Sau khi rule đổi, có thể xuất hiện objective mới:
- Lớp đầu vào mới.
- Boundary mới.
- Decision rule mới.
- State transition mới.
- Effective-date boundary.
- Compatibility path cho dữ liệu cũ.
- Rollback behavior.
- Tenant-specific exception.

Không chỉ sửa expected value của một test hiện có nếu thay đổi tạo thêm condition cần kiểm tra.

### 5.4. Phân loại test bị ảnh hưởng

| Mức ảnh hưởng | Ý nghĩa | Hành động |
|---|---|---|
| Direct | Expected result hoặc bước test thay đổi | Tạo revision và review lại |
| Indirect | Dùng chung rule/data/component bị ảnh hưởng | Phân tích và chọn regression |
| Compatibility | Behavior cũ vẫn phải hỗ trợ trong một scope | Thêm test theo version/tenant/date |
| Unaffected | Có bằng chứng không phụ thuộc thay đổi | Giữ nguyên, ghi lý do nếu cần |
| Unknown | Chưa xác định dependency | Không tuyên bố unaffected; cần điều tra |

### 5.5. Ưu tiên theo risk

Ưu tiên test lại dựa trên:
- Impact nếu behavior sai.
- Likelihood regression.
- Mức độ lan truyền của rule.
- Khối lượng dữ liệu hoặc người dùng bị ảnh hưởng.
- Khả năng rollback.
- Tính nhạy cảm tài chính, bảo mật hoặc pháp lý.
- Độ lớn và độ phức tạp của thay đổi.

Một thay đổi một dòng có thể có risk cao nếu nằm trong rule tính tiền hoặc authorization. Số dòng code không phải thước đo đầy đủ cho phạm vi regression.

## 6. Thay đổi có hiệu lực theo thời điểm và phạm vi

### 6.1. Effective date

Một rule mới có thể chỉ áp dụng từ một thời điểm. Test cần phân biệt:
- Request ngay trước effective time.
- Request đúng tại effective time.
- Request ngay sau effective time.
- Dữ liệu tạo trước nhưng xử lý sau thời điểm đó.
- Retry của operation cũ sau ngày hiệu lực.
- Batch chạy qua ranh giới thời gian.

Expected result phải chỉ rõ dùng ngày tạo, ngày giao dịch, ngày xử lý hay thời điểm commit để chọn policy.

### 6.2. Timezone và clock

Nếu effective time được quy định theo giờ địa phương:
- Ghi timezone có thẩm quyền.
- Xác định inclusive/exclusive boundary.
- Kiểm tra daylight saving nếu vùng có áp dụng.
- Dùng clock có thể điều khiển trong test.
- Ghi instant và local representation.
- Không dựa vào clock máy chạy test.

Test oracle cần lưu version của policy và timezone rule nếu chúng ảnh hưởng kết quả.

### 6.3. Tenant, region và customer segment

Thay đổi có thể áp dụng cho:
- Một tenant.
- Một quốc gia/region.
- Một nhóm khách hàng.
- Một subscription plan.
- Một loại giao dịch.
- Một API version.

Test phải xác minh cả nhóm được áp dụng và nhóm không được áp dụng. Nếu chỉ kiểm tra tenant mới, có thể bỏ sót việc rule mới lan sang tenant cũ.

### 6.4. Feature flag và staged rollout

Nếu behavior mới được bật theo feature flag:
- Flag OFF giữ behavior cũ.
- Flag ON dùng behavior mới.
- Flag bật cho một nhóm tenant phải cô lập đúng scope.
- Flag thay đổi trong lúc session hoặc workflow đang chạy cần semantics rõ.
- Rollback flag phải có expected behavior.
- Test data và run phải ghi flag configuration.

Không kết luận behavior mới đã được kiểm tra nếu test run thực tế dùng flag OFF.

### 6.5. API version và compatibility

Nếu API v1 giữ behavior cũ còn v2 áp dụng behavior mới:
- Test v1 với expected result cũ.
- Test v2 với expected result mới.
- Test consumer tương thích.
- Kiểm tra response schema và error semantics.
- Kiểm tra dữ liệu chia sẻ giữa hai phiên bản.
- Xác định ngày sunset hoặc support policy.

Một thay đổi nội bộ không được âm thầm làm thay đổi contract đã công bố nếu compatibility là requirement.

## 7. Quản lý test oracle và dữ liệu chuẩn

### 7.1. Oracle có thể nằm ngoài test case

Expected result có thể lấy từ:
- Bảng decision được phê duyệt.
- Pricing/tax catalog.
- API schema.
- Reference implementation.
- Golden file.
- Snapshot database.
- Rule engine.
- Tiêu chuẩn hoặc tài liệu chính sách.

Mỗi nguồn cần version, owner và ngày hiệu lực. Nếu test lấy “latest policy” ở thời điểm chạy mà không lưu version, kết quả lịch sử có thể không tái hiện được.

### 7.2. Golden file và snapshot

Khi dùng golden file:
- Lưu version hoặc immutable artifact ID.
- Ghi nguồn tạo.
- Ghi lý do cập nhật.
- Review diff trước khi chấp nhận.
- Phân biệt thay đổi có chủ đích với output drift.
- Giữ file cũ và execution reference.

Không tự động cập nhật snapshot chỉ vì test hiện tại khác snapshot. Snapshot có thể là oracle; việc chấp nhận snapshot mới cần review.

### 7.3. Tạo expected data độc lập

Nếu test và production code dùng cùng một hàm tính expected value, cùng một defect có thể xuất hiện ở cả hai và test vẫn PASS. Khi có thể:
- Dùng bảng decision hoặc dữ liệu chuẩn độc lập.
- Dùng phép tính tham chiếu khác implementation.
- Kiểm tra invariant bổ sung.
- Review sample thủ công cho logic quan trọng.
- Lưu source và version của expected data.

### 7.4. Version test data

Test data cũng có thể thay đổi:
- Schema mới.
- Giá trị mặc định mới.
- Record seed được sửa.
- Danh sách reference data cập nhật.
- Fixture cleanup thay đổi.
- Data masking hoặc synthetic generation đổi.

Run cần ghi dataset/fixture version. Nếu dữ liệu thay đổi, expected result có thể thay đổi dù code và requirement không đổi.

### 7.5. Data migration và historical record

Khi rule mới áp dụng cho dữ liệu cũ, cần làm rõ:
- Có migrate dữ liệu lịch sử không?
- Có giữ nguyên giá trị đã tính trước đây không?
- Recompute có được phép không?
- Audit history phải giữ gì?
- Report cũ có cần tái lập đúng như thời điểm phát hành không?

Test phải kiểm tra dữ liệu trước/sau migration và khả năng truy vết giá trị được tạo theo rule revision nào.

## 8. Ví dụ: thay đổi quy tắc tính phí hủy đơn

### 8.1. Rule cũ và rule mới

Giả sử rule cũ:
- Mọi đơn đã xác nhận nhưng chưa giao bị tính phí hủy 20.000 đồng.

Rule mới:
- Đơn ở CREATED hoặc PENDING được hủy miễn phí.
- Đơn CONFIRMED nhưng chưa SHIPPED chịu phí 10.000 đồng.
- Đơn SHIPPED không thể hủy qua luồng tự phục vụ.
- Rule mới áp dụng từ ngày 1 tháng 7 theo timezone được quy định.

Không nên chỉ thay expected fee 20.000 thành 10.000 trong một test. Rule mới tạo thêm các trạng thái, boundary thời gian và hành vi từ chối.

### 8.2. Decision log mẫu

| Field | Nội dung |
|---|---|
| Decision ID | DEC-CANCEL-FEE-004 |
| Requirement | REQ-CANCEL-01 |
| Previous revision | R2 |
| New revision | R3 |
| Previous behavior | Phí cố định 20.000 đồng |
| New behavior | Miễn phí CREATED/PENDING; 10.000 đồng CONFIRMED chưa giao; SHIPPED không cho tự hủy |
| Reason | Điều chỉnh chính sách chăm sóc khách hàng |
| Effective time | 1/7, timezone được phê duyệt |
| Scope | Các đơn thuộc policy mới |
| Approver | Product owner và business owner |
| Impacted tests | TC-CANCEL-001 đến TC-CANCEL-008 |
| Rollback | Quay lại policy revision R2 theo release procedure |

Các tên ID và số liệu chỉ minh họa cách ghi. Trong dự án thực tế, lấy từ quyết định đã phê duyệt.

### 8.3. Test objectives mới

| Objective | Input/state/time | Expected result |
|---|---|---|
| OBJ-01 | CREATED, trước hiệu lực | Phí 0 theo rule đang có hiệu lực |
| OBJ-02 | PENDING, sau hiệu lực | Phí 0 |
| OBJ-03 | CONFIRMED, chưa SHIPPED | Phí 10.000 đồng |
| OBJ-04 | SHIPPED | Từ chối hủy tự phục vụ |
| OBJ-05 | Ngay trước effective time | Áp dụng rule cũ |
| OBJ-06 | Đúng effective boundary | Theo quy tắc inclusive/exclusive đã chốt |
| OBJ-07 | Ngay sau effective time | Áp dụng rule mới |
| OBJ-08 | Retry request cũ | Không tính phí hoặc tạo cancellation effect trùng |

### 8.4. Giữ kết quả lịch sử

Một run trước ngày hiệu lực:
- Requirement revision R2.
- Test revision v2.
- Oracle policy R2.
- Actual fee: 20.000 đồng.
- Expected fee: 20.000 đồng.
- Verdict: PASS.

Một run sau ngày hiệu lực:
- Requirement revision R3.
- Test revision v3.
- Oracle policy R3.
- Actual fee: 10.000 đồng cho đơn CONFIRMED chưa giao.
- Expected fee: 10.000 đồng.
- Verdict: PASS.

Không cập nhật run cũ để hiển thị expected fee 10.000 đồng. Build cũ đã được đánh giá theo R2.

## 9. Ví dụ: thay đổi expected result do phát hiện oracle sai

### 9.1. Phân biệt defect sản phẩm với defect oracle

Giả sử test tính thuế kỳ vọng 8%, nhưng nguồn chính sách có hiệu lực quy định 10%. Test chạy và sản phẩm trả 10%. Nếu chỉ nhìn expected result, test sẽ FAIL. Sau khi xác minh nguồn chính thức, nhóm phát hiện oracle trong test bị lỗi.

Cách xử lý:
1. Giữ nguyên execution cũ với expected 8%, actual 10%, verdict FAIL.
2. Tạo defect hoặc test correction record cho oracle.
3. Xác minh nguồn chính sách và phạm vi hiệu lực.
4. Tạo oracle revision mới với 10%.
5. Review các test dùng chung oracle.
6. Chạy lại test trên build được đánh giá.
7. Liên kết run mới với oracle revision mới.
8. Ghi chú rằng FAIL cũ do oracle sai, không phải bằng chứng sản phẩm sai theo rule có hiệu lực.

### 9.2. Không xóa defect history

Nếu defect đã được tạo do test FAIL, có thể đóng với classification “test oracle incorrect” sau khi có bằng chứng. Giữ defect và quyết định đóng để người review hiểu vì sao verdict được xử lý. Không xóa ticket hoặc đổi actual result.

### 9.3. Đánh giá phạm vi ảnh hưởng

Tìm mọi test sử dụng:
- Cùng bảng thuế.
- Cùng helper tính expected tax.
- Cùng golden response.
- Cùng report fixture.
- Cùng API contract.

Chạy lại các test có risk và dependency phù hợp. Không chỉ sửa test đầu tiên phát hiện sai oracle.

## 10. Quy trình quản lý thay đổi expected result

### 10.1. Tiếp nhận change

Ghi nhận:
- Change ID.
- Nguồn yêu cầu.
- Requirement/rule bị ảnh hưởng.
- Lý do.
- Người đề xuất.
- Ngày đề xuất.
- Mức độ khẩn cấp.
- Ngày hiệu lực dự kiến.

Không sửa test trước khi biết thay đổi đã được chấp nhận hay chỉ là đề xuất.

### 10.2. Xác minh và phê duyệt

Kiểm tra:
- Nguồn quyết định có thẩm quyền.
- Nội dung cũ và mới.
- Phạm vi áp dụng.
- Ngoại lệ.
- Effective date/time.
- Compatibility.
- Migration/rollback.
- Risk.
- Người chịu trách nhiệm.

Nếu requirement mơ hồ, ghi clarification request. Không tự chọn expected result thay cho business owner.

### 10.3. Phân tích impact

Tìm:
- Test case.
- Coverage objective.
- Oracle.
- Test data.
- Automation.
- API contract.
- Consumer/downstream.
- Platform/configuration.
- Existing execution evidence.
- Release đang dùng rule cũ.

Đánh dấu direct, indirect, compatibility, unaffected hoặc unknown.

### 10.4. Tạo revision và cập nhật traceability

- Tạo requirement revision mới.
- Tạo test revision mới nếu semantics thay đổi.
- Tạo oracle/data version mới nếu nguồn expected thay đổi.
- Giữ link tới revision cũ.
- Ghi change rationale.
- Cập nhật coverage objectives.
- Gắn defect/change decision nếu có.

### 10.5. Review test design

Reviewer xác minh:
- Expected result mới khớp requirement.
- Test cũ có còn áp dụng trong scope khác không.
- Boundary và negative path đã được cập nhật.
- Test data phù hợp với effective time.
- Oracle độc lập và có version.
- Các test không bị duplicate hoặc mất liên kết.
- Run lịch sử vẫn giữ reference cũ.

### 10.6. Thực thi và lưu bằng chứng

Chạy test theo risk:
- Test trực tiếp bị ảnh hưởng.
- Test dùng chung oracle.
- Regression test của flow quan trọng.
- Compatibility test cho scope cũ/mới.
- Migration/rollback test.
- Platform/tenant test.

Mỗi run ghi build, environment, test revision, requirement revision, oracle revision và dataset version.

### 10.7. Đóng change

Change chỉ được đóng khi:
- Quyết định được phê duyệt.
- Test design cập nhật.
- Impact review hoàn tất.
- Test bắt buộc có execution result hoặc risk waiver.
- Defect liên quan được xử lý.
- Traceability đầy đủ.
- Residual risk có owner.
- Release note hoặc audit record được cập nhật nếu cần.

## 11. Xử lý rollback và nhiều phiên bản cùng tồn tại

### 11.1. Rollback không xóa lịch sử mới

Nếu policy mới gây lỗi và cần rollback:
- Giữ revision mới với trạng thái superseded/rolled back.
- Ghi decision rollback và lý do.
- Xác định version nào có hiệu lực lại.
- Tạo hoặc khôi phục test revision phù hợp.
- Kiểm tra dữ liệu đã được tạo dưới policy mới.
- Xác minh migration ngược hoặc compatibility behavior.

Không xóa revision mới vì nó đã từng có hiệu lực trong một khoảng thời gian.

### 11.2. Nhiều policy cùng tồn tại

Có thể có:
- Tenant A dùng rule R2.
- Tenant B dùng rule R3.
- API v1 giữ contract cũ.
- API v2 dùng contract mới.
- Giao dịch trước ngày hiệu lực giữ policy tại thời điểm tạo.

Test phải định danh policy selection key và xác minh đúng rule được chọn. Không dùng một expected result toàn cục nếu behavior phụ thuộc tenant, version hoặc thời gian.

### 11.3. Data migration

Nếu record cũ cần migrate:
- Xác định source revision và target revision.
- Lưu migration ID/version.
- Kiểm tra số record đọc/ghi/bỏ qua.
- Kiểm tra idempotency khi chạy lại migration.
- Kiểm tra rollback hoặc recovery.
- Giữ audit mapping từ record cũ sang record mới.
- Xác minh report và downstream consumer.

Một migration thành công về số lượng record chưa chứng minh giá trị nghiệp vụ đã đúng.

### 11.4. Backward compatibility

Khi consumer cũ và mới cùng hoạt động:
- Consumer cũ vẫn nhận response theo contract cũ.
- Consumer mới xử lý contract mới.
- Field mới có default hoặc optional semantics rõ.
- Enum mới không làm consumer cũ crash.
- Error mapping ổn định theo version.
- Data store hỗ trợ cả hai behavior trong giai đoạn chuyển tiếp.

Test phải xác minh các tổ hợp version thực sự được support, không giả định compatibility tự động.

## 12. Lịch sử trong test automation và snapshot testing

### 12.1. Version script và assertion

Automation script thay đổi có thể ảnh hưởng kết quả:
- Assertion được thêm hoặc bỏ.
- Tolerance được nới.
- Retry wrapper thay đổi.
- Selector thay đổi.
- Data setup thay đổi.
- Comparison normalization thay đổi.

Mỗi run nên lưu commit hoặc version của script. Nếu assertion được nới từ sai số 0,1% lên 1%, rationale phải giải thích vì sao giới hạn mới đúng theo requirement.

### 12.2. Snapshot update

Quy trình cập nhật snapshot:
1. Chạy test và thu diff.
2. Xác định khác biệt có phải intentional behavior change.
3. So sánh với requirement revision.
4. Review từng phần thay đổi.
5. Ghi rationale và approver.
6. Tạo snapshot version mới.
7. Giữ snapshot cũ.
8. Chạy lại test và lưu evidence.

Không chấp nhận toàn bộ snapshot diff tự động khi có thay đổi không liên quan hoặc bất ngờ.

### 12.3. Tolerance và rounding

Nếu expected result là giá trị gần đúng:
- Ghi tolerance.
- Ghi đơn vị và precision.
- Ghi rounding mode.
- Ghi phạm vi so sánh.
- Ghi nguồn của tolerance.
- Version tolerance cùng oracle.

Không thay tolerance chỉ để giảm flaky failure. Nếu môi trường có nhiễu, phân biệt measurement tolerance với business tolerance.

### 12.4. Nondeterministic behavior

Với output có timestamp, random ID hoặc thứ tự không đảm bảo:
- Xác định field nào cần normalize.
- Giữ lại field có ý nghĩa nghiệp vụ.
- Ghi normalization rule version.
- Kiểm tra không loại bỏ khác biệt quan trọng.
- Lưu raw output khi cần điều tra.

Normalization quá rộng có thể khiến test bỏ qua defect. Mọi thay đổi rule normalization cần review và lịch sử.

## 13. Chất lượng và tính toàn vẹn của lịch sử

### 13.1. Audit fields

Một record thay đổi nên có:
- Entity ID.
- Revision cũ/mới.
- Changed fields.
- Old value/new value hoặc reference tới diff.
- Reason.
- Change/decision ID.
- Actor.
- Reviewer/approver.
- Timestamp.
- Effective date.
- Related requirement/test/oracle IDs.

Tùy chính sách bảo mật, có thể không lưu raw value nhạy cảm; dùng hash hoặc reference có kiểm soát.

### 13.2. Phân quyền thay đổi

Không phải ai cũng được sửa expected result hoặc approve behavior change. Có thể phân tách:
- Người đề xuất.
- Người viết test.
- Người review test.
- Business owner phê duyệt rule.
- Release owner chấp nhận residual risk.

Với rule quan trọng, người tạo thay đổi không nên tự phê duyệt nếu quy trình yêu cầu separation of duties.

### 13.3. Bảo vệ record lịch sử

Cân nhắc:
- Append-only history.
- Audit log có access control.
- Artifact checksum.
- Retention policy.
- Backup.
- Không cho sửa execution result đã chốt.
- Correction record thay vì overwrite.
- Export/report có version.

Nếu cần sửa lỗi metadata của execution cũ, ghi correction event và giữ giá trị trước đó.

### 13.4. Thời gian và thứ tự sự kiện

Dùng timestamp có timezone/offset rõ hoặc lưu instant chuẩn. Không dựa vào thứ tự hiển thị trong UI nếu event đến bất đồng bộ. Khi cần thứ tự nhân quả, dùng revision number, sequence hoặc event ID. Clock skew có thể làm timestamp không phản ánh thứ tự thực tế.

### 13.5. Retention và khả năng truy cập

Lịch sử cần được giữ đủ lâu theo:
- Yêu cầu audit.
- Hợp đồng khách hàng.
- Vòng đời release.
- Quy định pháp lý.
- Thời gian điều tra incident.
- Retention của dữ liệu nghiệp vụ.

Không giữ dữ liệu nhạy cảm vô thời hạn nếu không có cơ sở. Lưu reference và metadata tối thiểu khi phù hợp, đồng thời bảo đảm người có thẩm quyền truy cập được khi cần.

## 14. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Ghi đè expected result cũ | Mất căn cứ đánh giá run lịch sử | Tạo revision mới |
| Chỉ lưu timestamp sửa | Không biết thay đổi gì và vì sao | Ghi diff, rationale và decision ID |
| Coi mọi FAIL là defect sản phẩm | Bỏ qua oracle/test data sai | Phân loại product, oracle, data, environment |
| Sửa expected result để test PASS | Che giấu regression | Yêu cầu nguồn quyết định và review |
| Không version oracle | Không tái hiện được verdict | Lưu oracle revision/hash |
| Dùng link latest trong execution record | Run cũ trỏ sang expected mới | Lưu immutable reference |
| Không ghi effective date | Áp dụng nhầm rule theo thời gian | Test boundary và policy time |
| Chỉ test tenant được thay đổi | Rule mới có thể lan sang tenant khác | Test cả in-scope và out-of-scope |
| Chấp nhận snapshot tự động | Golden file có thể chứa defect | Review diff và rationale |
| Không cập nhật test data | Expected result sai dù code đúng | Version fixture và dataset |
| Xóa test cũ khi retire | Mất traceability | Mark superseded, giữ history |
| Rollback bằng cách xóa revision mới | Không giải thích được release đã xảy ra | Ghi rollback decision |
| Không chạy compatibility test | Consumer cũ có thể hỏng | Test version matrix |
| Không phân biệt change và clarification | Sai phân loại defect và feature | Ghi loại thay đổi |
| Chỉ cập nhật một test trực tiếp | Bỏ sót test dùng chung oracle | Impact analysis qua dependency |
| Nới tolerance không có lý do | Che lỗi precision | Version và phê duyệt tolerance |
| Sửa script nhưng không version | Kết quả run không tái lập | Lưu commit/script version |
| Chỉnh sửa execution record đã chốt | Mất tính toàn vẹn bằng chứng | Correction event append-only |

## 15. Quy trình review thay đổi expected result

1. **Tiếp nhận:** tạo change ID và lưu nguồn yêu cầu.
2. **Phân loại:** change request, defect, clarification, oracle correction hay data/environment correction.
3. **So sánh:** ghi behavior cũ, behavior mới và khác biệt semantics.
4. **Xác minh:** xác nhận nguồn, scope, effective date và authority.
5. **Phê duyệt:** lưu decision ID, người phê duyệt và trade-off.
6. **Phân tích impact:** tìm test, oracle, fixture, automation, platform và run liên quan.
7. **Tạo revision:** cập nhật requirement/test/oracle/data version phù hợp.
8. **Thiết kế bổ sung:** thêm boundary, state, decision và compatibility objective.
9. **Review:** kiểm tra expected result, rationale và traceability.
10. **Thực thi:** chạy test theo risk trên build và môi trường xác định.
11. **Lưu bằng chứng:** actual result, verdict, logs, artifacts và version references.
12. **Đóng change:** ghi residual risk, waiver, release và lịch sử supersede.

## 16. Mẫu biểu dùng trong thực tế

### 16.1. Mẫu expected result revision

| Field | Nội dung |
|---|---|
| Expected Result ID | ER-ORDER-014 |
| Revision | 3 |
| Test ID/version | TC-ORDER-014/v2 |
| Requirement revision | REQ-ORDER-02/R5 |
| Previous expected | Hành vi trước thay đổi |
| New expected | Hành vi sau thay đổi |
| Change type | Business change / Clarification / Oracle fix |
| Rationale | Lý do nghiệp vụ |
| Source decision | DEC-ORDER-004 |
| Effective time | Ngày/giờ và timezone |
| Scope | Tenant/API version/region |
| Approver | Người có thẩm quyền |
| Supersedes | ER revision trước |
| Impacted tests | Danh sách test liên quan |

### 16.2. Mẫu change rationale

| Field | Nội dung |
|---|---|
| Change ID | CHG-001 |
| Context | Bối cảnh nghiệp vụ |
| Problem | Vấn đề cần giải quyết |
| Previous behavior | Hành vi cũ |
| Proposed behavior | Hành vi mới |
| Reason/evidence | Nguồn và lý do |
| Alternatives | Phương án đã xem xét |
| Trade-offs | Tác động và rủi ro |
| Scope | Thành phần/tenant/version |
| Effective date | Thời điểm hiệu lực |
| Approver | Người phê duyệt |
| Rollback plan | Cách quay lại |

### 16.3. Mẫu decision log

| Field | Nội dung |
|---|---|
| Decision ID | DEC-001 |
| Decision date | Ngày quyết định |
| Requirement IDs | Các requirement liên quan |
| Decision owner | Người chịu trách nhiệm |
| Options | Các phương án |
| Selected option | Phương án chọn |
| Rationale | Lý do |
| Rejected options | Phương án không chọn và lý do |
| Impact | Test/system/customer impact |
| Effective revision | Revision có hiệu lực |
| Review date | Ngày xem xét lại nếu cần |

### 16.4. Mẫu execution reference

| Field | Nội dung |
|---|---|
| Run ID | RUN-001 |
| Test ID/version | TC-001/v3 |
| Requirement revision | REQ-001/R5 |
| Expected result revision | ER-001/R3 |
| Oracle version/hash | OR-001/v4 |
| Test data version | DATA-001/v2 |
| Automation commit | Commit/script version |
| Build | Build/commit |
| Environment | Staging/configuration |
| Actual result | Kết quả quan sát |
| Verdict | PASS/FAIL |
| Evidence | Log, trace, snapshot |
| Timestamp | Instant và timezone |

### 16.5. Mẫu impact analysis

| Dependency | Revision hiện tại | Ảnh hưởng | Hành động |
|---|---|---|---|
| Requirement | R4 | Direct | Tạo R5 |
| Test case | v2 | Expected result đổi | Tạo v3 |
| Oracle | v1 | Rule data đổi | Tạo v2 |
| Fixture | v5 | Giá trị seed cũ | Tạo v6 |
| API consumer | v1 | Compatibility risk | Contract test |
| Regression suite | Set A | Indirect | Chọn test theo risk |
| Historical run | RUN-001 | Không sửa | Giữ reference R4/v2 |

### 16.6. Mẫu review checklist

| Câu hỏi | Kết quả |
|---|---|
| Có nguồn quyết định có thẩm quyền? | Yes / No |
| Behavior cũ và mới được mô tả? | Yes / No |
| Rationale có thể truy vết? | Yes / No |
| Effective date/scope rõ? | Yes / No |
| Requirement revision được tạo? | Yes / No |
| Test/oracle/data version được cập nhật? | Yes / No / N/A |
| Impact analysis đầy đủ? | Yes / No |
| Boundary và compatibility được xem xét? | Yes / No |
| Historical execution được giữ nguyên? | Yes / No |
| Approver và residual risk được ghi? | Yes / No |

## 17. Checklist trước khi bàn giao

- [ ] Expected result có định danh hoặc revision rõ.
- [ ] Requirement revision được liên kết với test revision.
- [ ] Oracle và test data có version hoặc immutable reference.
- [ ] Execution record giữ nguyên expected result tại thời điểm chạy.
- [ ] Actual result và verdict cũ không bị ghi đè.
- [ ] Thay đổi semantics có rationale và decision source.
- [ ] Phân biệt change request, defect, clarification và oracle correction.
- [ ] Người phê duyệt và ngày hiệu lực được ghi.
- [ ] Scope theo tenant, region, role, API version hoặc feature flag rõ.
- [ ] Boundary thời gian và timezone được kiểm tra nếu liên quan.
- [ ] Impact analysis tìm cả dependency trực tiếp và gián tiếp.
- [ ] Coverage objective mới được bổ sung khi rule tạo condition mới.
- [ ] Test cũ được supersede thay vì xóa lịch sử.
- [ ] Golden file/snapshot diff được review trước khi chấp nhận.
- [ ] Tolerance, rounding và normalization có lý do/version.
- [ ] Migration và rollback có test phù hợp.
- [ ] Compatibility của consumer cũ/mới được xác minh.
- [ ] Rerun tạo execution record mới.
- [ ] Defect, waiver và release decision có traceability.
- [ ] Residual risk có owner và quyết định chấp nhận.
- [ ] Người review có thể tái dựng expected result của một run lịch sử.

## Kết luận

Expected result cần được quản lý như một phần có phiên bản của hợp đồng kiểm thử. Khi behavior thay đổi, hãy giữ nguyên kỳ vọng và execution evidence cũ, tạo revision mới cho requirement, test hoặc oracle phù hợp, đồng thời ghi lý do nghiệp vụ, nguồn quyết định, phạm vi và thời điểm hiệu lực. Một lần chạy chỉ có ý nghĩa khi có thể xác định chính xác nó đã dùng phiên bản nào.

Quy trình tốt kết nối change request, decision log, impact analysis, test revision, oracle, dữ liệu chuẩn và execution record. Nó giúp phân biệt thay đổi được phê duyệt với regression, phát hiện test bị ảnh hưởng, kiểm tra compatibility và giữ được khả năng tái dựng lịch sử. Không sửa expected result chỉ để làm test PASS; mọi thay đổi semantics cần bằng chứng, review và traceability để kết quả kiểm thử luôn có thể giải thích.


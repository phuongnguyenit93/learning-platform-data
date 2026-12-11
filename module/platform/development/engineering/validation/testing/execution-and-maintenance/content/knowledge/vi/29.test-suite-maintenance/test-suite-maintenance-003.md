# Rà soát test trùng, lỗi thời hoặc không còn kiểm tra hành vi cần thiết

Một test suite lâu ngày thường tích lũy nhiều test có tên gần giống nhau, kiểm tra cùng một kết quả ở nhiều nơi, phụ thuộc vào API hoặc màn hình đã thay đổi, hoặc vẫn chạy nhưng không còn phát hiện được lỗi có ý nghĩa. Những test này làm tăng thời gian CI, chi phí bảo trì và độ nhiễu khi phân tích kết quả. Khi số lượng test tăng, nhóm cũng khó nhận ra phần hành vi quan trọng đang thiếu kiểm tra.

Rà soát test suite là hoạt động đánh giá có bằng chứng để quyết định test nào cần giữ, gộp, sửa, cách ly hoặc loại bỏ. Mục tiêu là giữ khả năng phát hiện defect và truy vết yêu cầu, đồng thời giảm sự trùng lặp và công việc bảo trì không tạo thêm giá trị. Một test chỉ nên bị loại khi nhóm hiểu rõ hành vi mà nó bảo vệ, biết nơi khác đang kiểm tra hành vi đó và có thể chứng minh việc loại bỏ không làm giảm mức bảo vệ cần thiết.

## 1. Mục tiêu và phạm vi rà soát

Một đợt rà soát nên trả lời các câu hỏi:

- Có test nào kiểm tra cùng một hành vi, cùng điều kiện và cùng oracle mà không bổ sung trường hợp rủi ro mới không?
- Có test nào mô tả contract, màn hình, API, dữ liệu hoặc quy trình đã bị thay thế không?
- Test có thực sự thất bại khi hành vi cần bảo vệ bị phá vỡ không?
- Assertion có đủ mạnh và gắn với kết quả nghiệp vụ cần kiểm tra không?
- Có yêu cầu, defect, risk hoặc component nào không còn test đại diện không?
- Nếu gộp hoặc loại test, nhóm có giữ được coverage và khả năng chẩn đoán cần thiết không?

Phạm vi có thể gồm unit test, component test, integration test, API test, UI test, end-to-end test, contract test, performance test và các test chạy trong CI/CD. Mỗi tầng có mục tiêu khác nhau; không thể chỉ nhìn hai test cùng kiểm tra một kết quả rồi kết luận chúng dư thừa.

## 2. Phân biệt các loại test cần rà soát

| Nhóm | Dấu hiệu | Câu hỏi xác minh |
| --- | --- | --- |
| Test trùng chính xác | Cùng setup, input, hành động và assertion; chỉ khác tên hoặc file | Có tạo ra bằng chứng độc lập nào không? |
| Test trùng ngữ nghĩa | Cách viết khác nhưng cùng kiểm tra một hành vi và cùng điều kiện | Có khác biệt về boundary, role, state hoặc failure mode không? |
| Test bổ sung | Cùng feature nhưng kiểm tra tầng, dữ liệu hoặc rủi ro khác | Mỗi test có phát hiện một nhóm lỗi riêng không? |
| Test lỗi thời | Dựa trên contract, UI, schema hoặc policy đã thay đổi | Hành vi trong test còn được hỗ trợ không? |
| Test vô hiệu | Luôn pass, assertion yếu, không quan sát kết quả quan trọng hoặc mock loại bỏ lỗi cần tìm | Nếu hành vi sai, test có fail không? |
| Test flaky | Kết quả thay đổi giữa các lần chạy trong điều kiện tương đương | Biến thiên đến từ sản phẩm, test, dữ liệu hay môi trường? |
| Test không còn được gọi | Bị loại khỏi pipeline, tag sai hoặc nằm ngoài test discovery | Test có còn nằm trong phạm vi bảo vệ thực tế không? |

Test trùng và test bổ sung cần được phân biệt cẩn thận. Hai test đăng nhập có thể cùng đi qua màn hình login nhưng một test kiểm tra mật khẩu sai, test kia kiểm tra khóa tài khoản sau nhiều lần thử. Chúng cùng feature nhưng bảo vệ hai quy tắc khác nhau.

## 3. Thế nào là trùng lặp thực sự?

Một test được xem là ứng viên trùng khi phần lớn các thuộc tính quan trọng giống nhau:

- Mục tiêu hành vi hoặc requirement được kiểm tra.
- Tiền điều kiện và trạng thái ban đầu.
- Input, data partition và boundary condition.
- Hành động hoặc request được thực hiện.
- Oracle và assertion dùng để xác định pass/fail.
- Tầng kiểm thử và dependency được kiểm soát.
- Failure mode mà test có khả năng phát hiện.

Tên test, vị trí file hoặc số dòng giống nhau không đủ để chứng minh trùng. Ngược lại, hai test có tên khác nhau vẫn có thể lặp lại cùng một kịch bản mà không tăng độ bao phủ.

### Trùng lặp không đồng nghĩa cùng assertion

Hai test có thể cùng xác nhận HTTP 200 nhưng một test kiểm tra quyền truy cập của admin, test kia kiểm tra quyền của user thường. Nếu chỉ so sánh status code, nhóm có thể bỏ qua sự khác nhau về role và authorization. Cần xem cả dữ liệu, quyền, trạng thái, response body và side effect.

### Test ở các tầng khác nhau có thể bổ sung cho nhau

Một unit test xác nhận quy tắc tính phí; một API integration test xác nhận dữ liệu được lưu đúng; một end-to-end test xác nhận người dùng nhìn thấy tổng phí đúng trên giao diện. Ba test cùng liên quan đến một kết quả nhưng phát hiện lỗi ở các lớp khác nhau. Chỉ gộp khi có bằng chứng rằng một test khác vẫn bảo vệ rủi ro cần thiết và chẩn đoán vẫn đủ.

## 4. Nhận diện test lỗi thời

Test có thể lỗi thời khi sản phẩm, requirement hoặc kiến trúc đã thay đổi. Một số dấu hiệu:

- Test tham chiếu endpoint, field, event, schema hoặc API version đã ngừng hỗ trợ.
- UI locator dựa trên nhãn, cấu trúc DOM hoặc luồng điều hướng cũ.
- Expected value phản ánh business rule đã được thay đổi có phê duyệt.
- Test kiểm tra feature flag hoặc feature đã bị loại bỏ.
- Fixture, factory hoặc dataset tạo trạng thái không còn hợp lệ.
- Test luôn bị skip vì platform, tag hoặc điều kiện môi trường không còn tồn tại.
- Test không còn được gọi bởi build tool hoặc CI pipeline.
- Test phụ thuộc vào service giả lập đã thay đổi contract.
- Tên và mô tả test nói về hành vi cũ, không còn khớp assertion hiện tại.

Không xóa test chỉ vì nó fail lâu ngày hoặc không ai nhớ lý do tồn tại. Trước tiên phải xác minh requirement hiện hành, lịch sử thay đổi, owner và nơi khác đang kiểm tra cùng hành vi. Một test lỗi thời có thể đang phát hiện regression của một contract vẫn được hỗ trợ nhưng implementation đã thay đổi ngoài dự kiến.

## 5. Nhận diện test không còn kiểm tra hành vi cần thiết

Test có thể chạy thành công nhưng không còn bảo vệ được hành vi. Đây là dạng nguy hiểm vì pipeline vẫn xanh.

Các dấu hiệu thường gặp:

- Không có assertion có ý nghĩa; test chỉ thực hiện thao tác rồi kết thúc.
- Assertion chỉ kiểm tra object khác null hoặc response không rỗng trong khi cần xác nhận nội dung cụ thể.
- Assertion kiểm tra implementation detail dễ đổi nhưng bỏ qua business outcome.
- Test mock chính thành phần hoặc nhánh logic cần được kiểm tra.
- Setup luôn tạo điều kiện khiến nhánh lỗi không thể xảy ra.
- Expected result được tạo từ cùng logic với actual result nên cùng sai.
- Assertion bị bỏ qua, disable hoặc đặt trong nhánh không bao giờ chạy.
- Test chỉ kiểm tra một happy path trong khi requirement có nhiều boundary hoặc failure mode.
- Test được gắn tag nhưng không nằm trong pipeline nào.
- Test vẫn pass khi cố ý đưa một lỗi đại diện vào implementation.

Câu hỏi hữu ích khi review là: “Nếu hành vi được kiểm tra bị phá vỡ theo cách mà requirement cấm, test này có thất bại không?” Nếu không thể chỉ ra một tình huống cụ thể khiến test fail, test cần được xem xét lại.

## 6. Thu thập bằng chứng trước khi quyết định

Không quyết định gộp hoặc xóa chỉ dựa trên cảm giác rằng hai test giống nhau. Thu thập tối thiểu:

- Test ID, tên, file, suite, tag và owner.
- Requirement, user story, defect hoặc risk liên quan.
- Setup, fixture, input, action và assertion.
- Tầng test và dependency thực tế.
- Lịch sử chạy, pass/fail, skip, retry và flaky rate.
- Test discovery và pipeline/job đang gọi test.
- Coverage mapping hoặc traceability matrix nếu có.
- Thay đổi gần đây của code, contract, schema và UI.
- Artifact của lần chạy đại diện, đặc biệt khi nghi ngờ test vô hiệu.

Lịch sử chạy không đủ để chứng minh một test có giá trị: test có thể luôn pass vì không còn được gọi hoặc assertion không đủ mạnh. Coverage code cũng không đủ: dòng code được thực thi không có nghĩa requirement được xác minh đúng. Cần kết hợp nhiều nguồn bằng chứng.

## 7. Phương pháp tìm ứng viên trùng

Có thể dùng nhiều kỹ thuật, từ đơn giản đến chuyên sâu:

1. Tìm test có tên, tag hoặc requirement ID tương tự.
2. So sánh setup, fixture, data builder và helper được gọi.
3. So sánh assertion, expected value và oracle.
4. So sánh test ID trong report của các suite khác nhau.
5. Kiểm tra test nào chạy cùng một request hoặc cùng luồng UI.
6. Dùng AST, diff hoặc công cụ clone detection để tìm cấu trúc code gần giống.
7. Dùng traceability mapping để phát hiện nhiều test cùng ánh xạ một requirement.
8. Review thủ công các ứng viên để xác nhận mục tiêu và failure mode có thực sự giống nhau.

Công cụ clone detection chỉ tạo danh sách ứng viên. Nó không hiểu đầy đủ ý nghĩa nghiệp vụ, dữ liệu, quyền hoặc rủi ro. Kết luận cuối cần người hiểu requirement và test design xác nhận.
 

## 8. Đánh giá test bằng nhiều chiều

Không nên dùng một chỉ số duy nhất để xếp hạng test. Có thể đánh giá từng test theo các chiều:

| Chiều đánh giá | Mức cần xem xét | Bằng chứng |
| --- | --- | --- |
| Giá trị hành vi | Test bảo vệ requirement hoặc risk nào? | Requirement, defect, risk register |
| Tính phân biệt | Có input, state hoặc failure mode riêng không? | Test data, boundary, assertion |
| Độ nhạy | Test có fail khi hành vi bị phá vỡ không? | Mutation test, negative test, defect history |
| Độ ổn định | Kết quả có lặp lại trong điều kiện tương đương không? | Run history, retry, flaky report |
| Khả năng chẩn đoán | Khi fail, thông tin có giúp tìm nguyên nhân không? | Failure message, log, artifact |
| Chi phí | Thời gian chạy và chi phí setup/bảo trì là bao nhiêu? | Duration, resource usage, maintenance history |
| Mức sử dụng | Test có được discovery và chạy trong pipeline phù hợp không? | CI config, test report, tag |

Một test chạy lâu chưa chắc nên xóa nếu nó bảo vệ một luồng rủi ro cao mà test nhanh không bao phủ. Một test chạy nhanh cũng không có giá trị nếu assertion không phát hiện được hành vi sai.

### Mutation testing như một nguồn bằng chứng

Mutation testing tạo ra các thay đổi nhỏ có chủ đích trong code, ví dụ đảo điều kiện, thay toán tử hoặc bỏ một lời gọi. Nếu test liên quan vẫn pass, có thể assertion chưa đủ nhạy với thay đổi đó. Mutation score hữu ích để tìm vùng test yếu, nhưng không phải thước đo tuyệt đối: mutation có thể không tương đương về hành vi, một số mutant không thể kích hoạt hoặc không có ý nghĩa nghiệp vụ.

Dùng mutation testing để chọn test cần cải thiện và kiểm tra assertion. Không loại một test chỉ vì mutant không bị kill nếu mutant đó không liên quan đến requirement mà test bảo vệ.

## 9. Quyết định: giữ, gộp, cập nhật, cách ly hay loại bỏ

Sau khi review, mỗi ứng viên nên có quyết định và lý do được ghi lại.

| Quyết định | Khi áp dụng | Việc cần làm |
| --- | --- | --- |
| KEEP | Test bảo vệ hành vi/risk riêng, ổn định và có assertion phù hợp | Giữ test, cập nhật owner và mapping |
| MERGE | Các test có cùng mục tiêu, điều kiện và oracle; một test có thể giữ đầy đủ các trường hợp cần thiết | Gộp có kiểm soát, giữ lại data partition và assertion quan trọng |
| UPDATE | Requirement còn hiệu lực nhưng setup, data, locator, assertion hoặc contract đã thay đổi | Sửa test và chạy xác minh |
| QUARANTINE | Test đang flaky hoặc gây nhiễu, nhưng chưa đủ bằng chứng để xóa | Tách khỏi gate theo policy, ghi owner và thời hạn xử lý |
| RETIRE | Hành vi không còn được hỗ trợ hoặc test đã được thay thế có bằng chứng | Gỡ khỏi suite, cập nhật traceability và lưu quyết định |
| REPLACE | Test hiện tại yếu hoặc sai mục tiêu, cần test mới bảo vệ hành vi đúng | Viết test thay thế, chứng minh coverage trước khi retire test cũ |

Quarantine không phải nơi lưu test vô thời hạn. Mỗi test cách ly cần có owner, lý do, thời điểm bắt đầu, mức ảnh hưởng, issue theo dõi và hạn xem xét lại. Test bảo vệ hành vi quan trọng không nên bị cách ly mà không có đánh giá rủi ro và phương án kiểm soát.

## 10. Khi nào có thể gộp hai test?

Trước khi gộp, kiểm tra tất cả điều kiện sau:

- Cùng requirement hoặc cùng hành vi cần bảo vệ.
- Cùng tiền điều kiện hoặc có thể biểu diễn rõ các biến thể trong một test parameterized.
- Các input partition và boundary cần thiết vẫn được giữ.
- Assertion sau gộp không yếu hơn assertion ban đầu.
- Không làm mất sự cô lập cần thiết hoặc tạo phụ thuộc thứ tự.
- Failure report vẫn cho biết trường hợp dữ liệu nào thất bại.
- Test sau gộp có thời gian và độ ổn định chấp nhận được.
- Mapping tới requirement và defect vẫn đầy đủ.

Không gộp chỉ để giảm số lượng test. Một test parameterized có thể gom nhiều input nhưng cần hiển thị rõ từng case; nếu một case fail, report phải chỉ ra input, expected và actual. Nếu gộp khiến failure khó chẩn đoán hoặc một setup chung làm các case ảnh hưởng nhau, giữ test riêng có thể tốt hơn.

### Ví dụ: test đăng nhập

Hai test sau có thể trông giống nhau:

| Test | Input | Hành vi cần xác nhận |
| --- | --- | --- |
| LOGIN-101 | Tài khoản hợp lệ, mật khẩu đúng | Người dùng đăng nhập thành công |
| LOGIN-102 | Tài khoản hợp lệ, mật khẩu sai | Hệ thống từ chối và không tạo session |

Hai test không trùng vì kiểm tra hai kết quả đối lập. Có thể đặt chung trong một parameterized suite, nhưng cần giữ hai case độc lập và báo kết quả riêng. Nếu hai test cùng dùng mật khẩu sai, cùng account state và cùng assertion từ chối đăng nhập, một test có thể là ứng viên trùng; vẫn cần kiểm tra liệu chúng có khác rate limit, lockout hoặc audit event không.

## 11. Ví dụ: nhận diện test lỗi thời

Giả sử hệ thống chuyển từ API phiên bản cũ sang endpoint mới. Test cũ vẫn gọi endpoint đã ngừng hỗ trợ và luôn nhận phản hồi 410. Có ba khả năng:

1. Contract cũ đã bị loại bỏ có phê duyệt: test cần retire sau khi xác nhận test mới bao phủ contract thay thế.
2. Contract cũ vẫn phải được hỗ trợ trong giai đoạn tương thích: test đang phát hiện một lỗi thật và cần được giữ hoặc cập nhật.
3. Test chạy trên môi trường đã tắt route cũ trong khi môi trường production vẫn hỗ trợ: cần sửa môi trường hoặc cấu hình test trước khi kết luận test lỗi thời.

Cùng một dấu hiệu “test fail vì endpoint không tồn tại” có thể dẫn tới ba quyết định khác nhau. Cần xác minh version policy, release note, contract và môi trường.

## 12. Ví dụ: test chạy nhưng không còn hữu ích

Một test UI mở trang chi tiết đơn hàng rồi chỉ assert rằng phần tử container tồn tại. Sau khi UI được refactor, container vẫn hiện diện ngay cả khi tổng tiền, trạng thái thanh toán hoặc quyền xem đơn hàng sai. Test vẫn xanh nhưng không kiểm tra hành vi cần thiết.

Cách xử lý:

1. Xác định requirement: người dùng được phép xem đơn và tổng tiền phải khớp dữ liệu.
2. Xác định oracle: so sánh tổng tiền hiển thị với dữ liệu đơn hàng đã chuẩn bị; kiểm tra role được phép và role bị từ chối.
3. Bổ sung test cho trạng thái thanh toán và quyền truy cập nếu thuộc phạm vi requirement.
4. Chạy test trên candidate và xác minh assertion fail khi tạo ra một sai lệch đại diện.
5. Chỉ sau đó mới retire assertion yếu hoặc test cũ nếu coverage đã được thay thế.

## 13. Quy trình audit test suite

Một đợt audit có thể chia thành các bước:

1. Chốt phạm vi suite, branch, commit và thời gian rà soát.
2. Lập inventory test với ID, owner, requirement, tầng và pipeline.
3. Thu thập run history, duration, retry, skip, failure và artifact.
4. Tìm ứng viên trùng bằng metadata, code similarity và traceability.
5. Tìm test lỗi thời bằng thay đổi contract, schema, feature, UI và requirement.
6. Kiểm tra test vô hiệu bằng review assertion, mutation hoặc defect replay phù hợp.
7. Đánh giá rủi ro nếu gộp, cập nhật, cách ly hoặc retire.
8. Ghi quyết định, owner, lý do và bằng chứng.
9. Thực hiện thay đổi theo nhóm nhỏ, dễ review.
10. Chạy test liên quan, suite cần thiết và xác minh không mất coverage.
11. Cập nhật test catalog, traceability và tài liệu vận hành.
12. Theo dõi kết quả sau khi thay đổi được đưa vào CI.

Không nên gộp hoặc retire hàng loạt trước khi có inventory và mapping. Thay đổi nhỏ theo từng nhóm giúp dễ tìm nguyên nhân nếu số liệu hoặc kết quả CI thay đổi.

## 14. Quản lý rủi ro khi retire test

Trước khi loại bỏ test, hãy đánh giá:

- Mức nghiêm trọng của hành vi nếu bị lỗi.
- Khả năng xảy ra và phạm vi người dùng bị ảnh hưởng.
- Test thay thế có thực sự bao phủ cùng requirement và failure mode không.
- Test thay thế chạy ở tầng nào và có phát hiện lỗi đủ sớm không.
- Hệ thống có yêu cầu audit hoặc bằng chứng tuân thủ không.
- Có release, migration hoặc compatibility window nào còn cần test cũ không.

Với hành vi rủi ro cao, cần có reviewer phù hợp và bằng chứng test thay thế trước khi retire. Nếu chưa chắc, chọn UPDATE hoặc QUARANTINE có thời hạn thay vì xóa ngay. Khi retire, lưu lại quyết định và mapping để sau này có thể hiểu vì sao test biến mất.

## 15. Theo dõi sức khỏe test suite

Một dashboard bảo trì có thể theo dõi:

| Chỉ số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| Suite duration | Thời gian chạy suite và xu hướng | Phân tích theo tầng và shard |
| Flaky rate | Tỷ lệ test có kết quả không ổn định | Phân biệt retry do hạ tầng |
| Failure diagnosis time | Thời gian từ fail đến phân loại nguyên nhân | Phản ánh chất lượng log và report |
| Quarantine age | Thời gian test nằm trong quarantine | Test quá hạn cần escalation |
| Duplicate candidates | Số cặp/nhóm test đang chờ review | Đây là backlog, chưa phải số test chắc chắn dư |
| Requirement traceability | Tỷ lệ requirement/risk có test liên kết | Không đồng nghĩa mọi requirement đã được kiểm tra đủ |
| Mutation results | Mutant bị test phát hiện theo phạm vi đã chọn | Xem cả mutant tương đương và mutant không hợp lệ |
| Unused tests | Test không được discovery hoặc pipeline gọi | Xác minh test có chạy thủ công hoặc theo lịch khác không |

Không đặt mục tiêu giảm số lượng test bằng mọi giá. Mục tiêu là giảm chi phí và nhiễu trong khi duy trì hoặc cải thiện khả năng phát hiện defect.

## 16. Tích hợp bảo trì vào CI/CD

CI có thể cung cấp dữ liệu và kiểm soát để suite không tích lũy test lỗi thời:

- Thu thập test ID, suite, tag, owner, duration và outcome mỗi lần chạy.
- Cảnh báo test không được discovery hoặc không chạy trong pipeline dự kiến.
- Theo dõi test flaky và retry history.
- Yêu cầu review khi xóa test đang liên kết với requirement/risk.
- Yêu cầu test thay thế trước khi retire test quan trọng.
- Kiểm tra test catalog và traceability khi thay đổi contract hoặc feature.
- Giới hạn thời gian quarantine và tạo backlog có owner.
- Lưu report và artifact đủ lâu theo nhu cầu điều tra và audit.

Không nên làm CI fail chỉ vì một test được đánh dấu là ứng viên trùng. Việc phát hiện ứng viên là tín hiệu cần review; gate chỉ nên áp dụng cho policy đã được thống nhất, chẳng hạn test quan trọng bị xóa mà không có mapping thay thế hoặc test mới không có owner.

## 17. Mẫu ghi nhận quyết định audit

Có thể lưu kết quả audit dưới dạng record có cấu trúc. Ví dụ:

~~~yaml
review_id: suite-audit-2026-12
test_id: ORDER-UI-042
suite: order-regression
owner: team-orders
requirement_refs:
  - ORDER-DISPLAY-07
baseline:
  status: PASSED
  last_run: ci-run-1842
finding:
  type: INEFFECTIVE_ASSERTION
  evidence:
    - assertion only checks container visibility
    - total amount is not compared with expected order data
decision:
  action: UPDATE
  rationale: preserve order display coverage and strengthen business assertion
  replacement_test: null
  reviewer: qa-owner
  due_date: 2026-12-20
~~~

Ví dụ trên minh họa cấu trúc, không phải dữ liệu của một hệ thống cụ thể. Trong record thực tế, reference phải trỏ tới requirement, run, artifact và issue tồn tại.

## 18. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Xóa test vì tên giống nhau | Mất coverage cho boundary hoặc role khác | So sánh input, state, oracle và failure mode |
| Gộp unit và end-to-end test | Mất tín hiệu lỗi ở một tầng | Giữ test theo mục tiêu của từng tầng |
| Retire test fail lâu ngày | Có thể xóa test đang phát hiện defect thật | Kiểm tra requirement và môi trường |
| Giữ test luôn pass vì sợ giảm coverage | Suite nặng nhưng không tăng khả năng phát hiện lỗi | Review assertion và mutation evidence |
| Chỉ dựa vào code coverage | Bỏ sót assertion yếu | Kết hợp requirement mapping và test sensitivity |
| Quarantine không có hạn | Test quan trọng bị loại khỏi gate vô thời hạn | Gắn owner, issue và review date |
| Gộp quá nhiều case vào một test | Failure khó định vị, case phụ thuộc nhau | Giữ case độc lập và report theo parameter |
| Xóa test trước khi viết test thay thế | Khoảng trống bảo vệ trong CI | Viết và xác minh replacement trước khi retire |
| Chỉ tối ưu suite duration | Loại nhầm test chậm nhưng quan trọng | Cân bằng chi phí với risk coverage |

## 19. Checklist rà soát test trùng, lỗi thời và vô hiệu

- [ ] Đã chốt phạm vi suite, commit và thời gian audit.
- [ ] Mỗi test có ID, owner, suite, tầng và requirement/risk liên quan.
- [ ] Ứng viên trùng được so sánh theo setup, input, state, action, oracle và failure mode.
- [ ] Test ở các tầng khác nhau được đánh giá theo vai trò riêng.
- [ ] Test lỗi thời được đối chiếu với contract, schema, UI, feature và requirement hiện hành.
- [ ] Test vô hiệu được review assertion và khả năng phát hiện hành vi sai.
- [ ] Run history, retry, skip, flaky và artifact được xem xét.
- [ ] Mỗi test có quyết định KEEP, MERGE, UPDATE, QUARANTINE, RETIRE hoặc REPLACE.
- [ ] Quyết định retire có đánh giá rủi ro và mapping test thay thế.
- [ ] Test parameterized vẫn báo lỗi theo từng input case.
- [ ] Quarantine có owner, issue và hạn xem xét.
- [ ] Các thay đổi được thực hiện theo nhóm nhỏ và review được.
- [ ] Test liên quan và CI pipeline được chạy lại sau thay đổi.
- [ ] Requirement traceability và test catalog được cập nhật.
- [ ] Suite không mất khả năng phát hiện defect quan trọng sau khi tối ưu.

Rà soát test suite cần dựa trên hành vi được bảo vệ và bằng chứng thực thi. Test trùng là test không bổ sung điều kiện, oracle hoặc failure mode có ý nghĩa; test lỗi thời là test không còn phản ánh contract được hỗ trợ; test vô hiệu là test không phát hiện được hành vi sai mà nó được giao bảo vệ. Khi inventory, phân loại, quyết định và xác minh được thực hiện có kiểm soát, nhóm có thể giảm test dư thừa, làm rõ trách nhiệm và giữ một suite nhanh, ổn định, có khả năng phát hiện lỗi và truy vết được.


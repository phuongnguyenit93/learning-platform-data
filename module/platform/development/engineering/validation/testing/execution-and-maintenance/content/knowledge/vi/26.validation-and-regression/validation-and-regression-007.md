# Đối chiếu kết quả trước và sau bản sửa

Sau khi sửa một defect, nhóm cần xác minh lỗi mục tiêu đã được khắc phục và thay đổi không tạo ra lỗi mới. Đối chiếu kết quả trước và sau bản sửa giúp trả lời hai câu hỏi này bằng dữ liệu có thể truy vết.


Phép so sánh có giá trị khi hai lần chạy có phạm vi và điều kiện đủ tương đồng. Baseline là kết quả trước bản sửa; candidate là kết quả sau bản sửa. Nhóm cần giữ định danh test, commit, cấu hình, dữ liệu, môi trường và lịch sử attempt để giải thích mọi thay đổi. Kết luận cần dựa trên chuyển trạng thái của từng test case, không chỉ dựa vào tổng số pass hoặc một tỷ lệ chung.

## 1. Mục tiêu của việc đối chiếu

Đối chiếu trước/sau bản sửa phục vụ bốn mục tiêu:

- Xác nhận defect mục tiêu: test tái hiện lỗi trước sửa phải kiểm tra đúng hành vi đã được sửa và cho kết quả mong đợi sau sửa.
- Phát hiện regression: test trước đây pass nhưng sau sửa fail hoặc error cần được điều tra.
- Đánh giá độ ổn định: phân biệt thay đổi thực sự với flaky test, lỗi môi trường hoặc dữ liệu không đồng nhất.
- Bảo toàn bằng chứng: liên kết kết quả với commit, build, test version, cấu hình và artifact để có thể tái lập.

Một bản sửa chỉ được xem là đã xác minh khi có bằng chứng phù hợp với phạm vi rủi ro. Một test mục tiêu pass là tín hiệu cần thiết, nhưng chưa đủ để kết luận toàn bộ thay đổi an toàn.

## 2. Thuật ngữ và vai trò

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| Baseline | Kết quả kiểm thử trên phiên bản trước khi áp dụng bản sửa |
| Candidate | Kết quả kiểm thử trên phiên bản chứa bản sửa đang được đánh giá |
| Targeted verification | Test tập trung xác nhận defect cụ thể đã được sửa |
| Regression suite | Nhóm test kiểm tra các hành vi hiện có có còn đúng sau thay đổi hay không |
| Test identity | Định danh ổn định của test case để ghép kết quả giữa hai lần chạy |
| Attempt | Một lần thực thi của test case; có thể có nhiều attempt do retry |
| Environment fingerprint | Dấu vân tay môi trường gồm các phiên bản và cấu hình ảnh hưởng kết quả |
| Outcome transition | Sự chuyển trạng thái của cùng một test từ baseline sang candidate |

Baseline và candidate là hai lần chạy riêng. Không nên lấy một report cũ bất kỳ làm baseline nếu không biết nó được tạo từ commit, test selection và môi trường nào.

## 3. Điều kiện để phép so sánh công bằng

Trước khi chạy, xác định các điều kiện cần giữ giống nhau. Lý tưởng nhất là chỉ thay đổi phần code chứa bản sửa; các yếu tố khác cần được giữ ổn định hoặc ghi nhận là khác biệt có chủ đích.

| Yếu tố | Cần đối chiếu | Rủi ro nếu khác nhau |
| --- | --- | --- |
| Test selection | Cùng test ID và cùng phạm vi bắt buộc | Mẫu số khác nhau làm sai tỷ lệ |
| Test version | Cùng định nghĩa test, assertion và fixture | Test thay đổi có thể làm kết quả khác dù sản phẩm không đổi |
| Commit/build | Ghi base commit và candidate commit | Không xác định được thay đổi nào được đánh giá |
| Environment | OS, runtime, container image, browser, driver, database | Khác biệt nền có thể tạo lỗi hoặc che lỗi |
| Configuration | Feature flag, locale, timezone, endpoint, timeout | Behavior có thể đổi do cấu hình |
| Test data | Dataset, seed, tenant, record và trạng thái ban đầu | Test đọc dữ liệu khác nhau |
| Dependencies | Service version, mock, queue và API contract | Kết quả chịu ảnh hưởng ngoài bản sửa |
| Execution policy | Parallelism, timeout, retry và order | Thay đổi lịch chạy có thể làm lộ hoặc che race condition |

Nếu không thể giữ nguyên một yếu tố, ghi rõ giá trị baseline và candidate, lý do thay đổi và ảnh hưởng dự kiến. Không gọi hai lần chạy là so sánh trực tiếp khi test scope hoặc điều kiện nền khác nhau mà chưa xử lý khác biệt đó.


## 4. Thiết lập baseline trước khi sửa

Baseline tốt cần được tạo trước khi bản sửa được áp dụng hoặc lấy từ một lần chạy đã lưu đủ metadata. Quy trình tham khảo:

1. Chốt commit nền và phiên bản test suite.
2. Chọn test tái hiện defect và nhóm regression liên quan.
3. Chuẩn bị môi trường, dữ liệu và cấu hình xác định.
4. Chạy test và lưu kết quả thô cùng artifact.
5. Xác nhận test mục tiêu thực sự tái hiện lỗi.
6. Ghi lại test pass, fail, error, skipped và test chưa chạy.
7. Lưu environment fingerprint, thời gian và run ID.

Nếu test mục tiêu không tái hiện được lỗi trên baseline, chưa có cơ sở mạnh để dùng test đó chứng minh bản sửa. Cần điều tra điều kiện tái hiện: dữ liệu, timing, feature flag, dependency, thứ tự thao tác hoặc môi trường. Không tự gán baseline là FAIL chỉ vì defect đã được ghi nhận trong tracker.

Nếu baseline lấy từ lịch sử CI, kiểm tra report gốc và commit tương ứng. Một ảnh chụp dashboard chỉ có tổng pass/fail thường không đủ để ghép test case hoặc đánh giá attempt.

## 5. Chọn phạm vi test sau bản sửa

Phạm vi nên bao gồm cả test mục tiêu và test có nguy cơ bị ảnh hưởng:

- Test tái hiện trực tiếp defect và các biến thể đầu vào của lỗi.
- Test cho hành vi bình thường của cùng chức năng.
- Test biên, dữ liệu rỗng, giới hạn, giá trị không hợp lệ và điều kiện lỗi.
- Test của module hoặc component dùng chung mà bản sửa thay đổi.
- Test của luồng nghiệp vụ đi qua component bị sửa.
- Test tích hợp với API, database, queue hoặc service phụ thuộc nếu thay đổi chạm tới các điểm đó.
- Smoke/regression suite phù hợp với mức độ ảnh hưởng và rủi ro phát hành.

Dùng dependency graph, danh sách file thay đổi, call path, contract và lịch sử defect để xác định vùng ảnh hưởng. Nếu bản sửa thay đổi một hàm dùng chung, không chỉ chạy test của một caller; hãy xem xét các caller khác.

Ghi rõ test nào thuộc phạm vi bắt buộc, test nào chạy bổ sung và test nào không chạy. Không mở rộng hoặc thu hẹp mẫu số sau khi đã thấy kết quả chỉ để làm tỷ lệ tốt hơn.

## 6. Quy trình đối chiếu trước và sau

Một quy trình có thể thực hiện theo thứ tự sau:

1. Tạo baseline trên commit trước sửa và lưu report gốc.
2. Xác nhận baseline có thể tái hiện defect mục tiêu.
3. Áp dụng bản sửa và ghi candidate commit/build.
4. Chạy targeted verification trên candidate.
5. Chạy regression suite theo phạm vi ảnh hưởng.
6. Thu thập outcome và artifact của từng test/attempt.
7. Ghép baseline với candidate bằng test identity ổn định.
8. Phân loại từng outcome transition.
9. Điều tra test mới fail, error, flaky hoặc không có dữ liệu.
10. Đưa ra kết luận PASS, FAIL, INCOMPLETE hoặc NEEDS_REVIEW theo policy.

Nếu targeted verification fail, không nên tiếp tục diễn giải các kết quả regression như bằng chứng bản sửa đã hoàn tất. Vẫn có thể dùng regression report để tìm thêm vấn đề, nhưng defect mục tiêu chưa được xác nhận là đã khắc phục.

## 7. Ghép kết quả bằng test identity

So sánh phải ghép cùng một test case ở hai lần chạy. Ưu tiên test ID ổn định được quản lý trong test framework hoặc test catalog. Tên hiển thị, thứ tự chạy hay vị trí trong report có thể thay đổi và không phải khóa ghép đáng tin cậy.

Khi test được đổi tên hoặc di chuyển:

- Giữ test ID nếu ý nghĩa và phạm vi kiểm tra vẫn giống nhau.
- Ghi mapping cũ/mới nếu hệ thống buộc phải đổi ID.
- Đánh dấu test mới được thêm và test đã bị loại riêng.
- Không ghép hai test chỉ vì tên gần giống nếu assertion hoặc mục tiêu đã thay đổi.
- Nếu một test được tách thành nhiều test, thể hiện quan hệ một-nhiều thay vì tạo một transition giả.

Một phép so sánh chỉ có thể tính trên tập test tương đồng. Test mới và test bị loại cần được báo cáo riêng để người đọc hiểu phạm vi thay đổi.

## 8. Ma trận chuyển trạng thái

| Baseline | Candidate | Diễn giải | Hành động |
| --- | --- | --- | --- |
| FAILED | PASSED | Có dấu hiệu defect đã được sửa | Xác minh assertion và bằng chứng |
| FAILED | FAILED | Lỗi vẫn tái hiện | Điều tra bản sửa hoặc điều kiện test |
| FAILED | ERROR | Test không đi tới assertion cuối | Điều tra harness/môi trường; chưa kết luận đã sửa |
| PASSED | PASSED | Hành vi tiếp tục ổn định | Ghi nhận không có thay đổi outcome |
| PASSED | FAILED | Regression tiềm ẩn | Ưu tiên điều tra và liên kết với diff |
| PASSED | ERROR | Có lỗi thực thi mới hoặc hạ tầng | Xác định lỗi thuộc code hay môi trường |
| ERROR | PASSED | Lỗi thực thi trước đó không còn xuất hiện | Không tự động coi là defect được sửa |
| ERROR | ERROR | Chưa có outcome đáng tin cậy | Điều tra nguyên nhân error |
| SKIPPED | PASSED/FAILED | Điều kiện thực thi hoặc policy đã thay đổi | Kiểm tra khả năng so sánh |
| NOT_RUN | PASSED/FAILED | Chỉ candidate có kết quả | Báo test mới được thực thi, không tính transition đầy đủ |

FAILED sang PASSED là tín hiệu tích cực nhưng cần xác nhận test vẫn kiểm tra đúng defect. PASSED sang FAILED là tín hiệu regression cần điều tra. ERROR không tương đương FAILED vì test có thể chưa thực hiện được assertion. SKIPPED hoặc NOT_RUN không cung cấp bằng chứng pass/fail.


## 9. Xác nhận defect mục tiêu

Với test xác nhận defect, cần kiểm tra:

- Baseline có tái hiện đúng hành vi sai đã mô tả trong defect.
- Candidate chạy cùng test ID, cùng dữ liệu và cùng điều kiện cần thiết.
- Assertion kiểm tra kết quả nghiệp vụ hoặc kỹ thuật mong đợi, không chỉ kiểm tra code path đã chạy.
- Test có thể phát hiện lại defect nếu lỗi cũ xuất hiện.
- Các trường hợp biên liên quan được kiểm tra.
- Không có mock hoặc fixture vô tình loại bỏ chính nguyên nhân gây lỗi.
- Bằng chứng candidate liên kết được với commit chứa bản sửa.

Nếu test chỉ pass vì assertion bị xóa, nới lỏng hoặc bỏ qua, đó không phải bằng chứng defect đã được sửa. Khi test thay đổi, cần review cả phần code sản phẩm và phần test để xác nhận mức kiểm tra vẫn đủ.

## 10. Phát hiện regression mới

Một regression là hành vi trước đây hoạt động đúng nhưng bị ảnh hưởng bởi thay đổi mới. Khi thấy PASSED ở baseline chuyển thành FAILED hoặc ERROR ở candidate, hãy điều tra theo thứ tự:

1. Xác minh hai report ghép đúng test ID và cùng test definition.
2. Kiểm tra commit, environment fingerprint, config và test data.
3. Đọc assertion failure, stack trace, log và artifact của candidate.
4. Xác định test fail có nằm trong vùng code hoặc dependency bị thay đổi không.
5. Chạy test riêng để xác định tính tái hiện.
6. Chạy lại nhóm liên quan trong điều kiện có kiểm soát nếu nghi ngờ flaky hoặc lỗi hạ tầng.
7. Ghi nhận regression mới hoặc phân loại nguyên nhân khác nếu có bằng chứng.

Không tự động quy mọi test mới fail cho bản sửa. Nhưng cũng không được bỏ qua chỉ vì test pass lại sau retry. Cần lưu transition và lý do cuối cùng cho từng trường hợp.

## 11. Đối chiếu số liệu tổng hợp

Số liệu tổng hợp giúp nhận diện xu hướng nhưng không thay thế việc đối chiếu từng test.

Các chỉ số nên báo: planned tests, comparable tests, added/removed tests, passed/failed/error/skipped/not run của từng run, fixed transitions, regressions, unresolved, incomplete và retry/flaky.

Pass rate cần có mẫu số rõ. Có thể tính trên PASSED + FAILED hoặc bao gồm ERROR theo policy của nhóm. Dù dùng công thức nào, phải dùng cùng công thức và cùng tập test so sánh cho baseline và candidate. Báo riêng execution coverage để tránh tỷ lệ pass cao che đi test chưa chạy.

~~~text
Execution coverage = tests with final outcome / planned in-scope tests * 100

Pass rate = passed / (passed + failed) * 100

Fixed count = count of comparable tests with FAILED -> PASSED

Regression count = count of comparable tests with PASSED -> FAILED
~~~

Nếu test selection hoặc test definition thay đổi, báo cáo hai nhóm riêng và giải thích tại sao không thể so sánh trực tiếp. Không lấy chênh lệch tổng pass count làm số defect đã sửa.

## 12. Ví dụ đối chiếu một lần sửa

Giả sử hai lần chạy có cùng 50 test ID và cùng test definition. Kết quả tổng hợp:

| Transition | Số test | Ý nghĩa |
| --- | ---: | --- |
| PASSED -> PASSED | 43 | Hành vi ổn định |
| PASSED -> FAILED | 1 | Regression cần điều tra |
| FAILED -> PASSED | 3 | Ba test lỗi trước sửa nay pass |
| FAILED -> FAILED | 1 | Một lỗi vẫn tồn tại |
| ERROR -> PASSED | 1 | Lỗi thực thi trước đó không còn xuất hiện |
| ERROR -> ERROR | 1 | Vẫn thiếu outcome đáng tin cậy |
| **Tổng** | **50** | |

Baseline có 44 PASSED, 4 FAILED và 2 ERROR. Candidate có 47 PASSED, 2 FAILED và 1 ERROR. Dù tổng số pass tăng từ 44 lên 47, kết luận không thể chỉ là bản sửa thành công: có ba test FAILED sang PASSED, một test FAILED vẫn còn, một test PASSED chuyển thành FAILED và một test ERROR vẫn chưa giải quyết.

Cần xác minh ba test mục tiêu nằm trong nhóm FAILED sang PASSED hay không. Test PASSED sang FAILED là regression cần ưu tiên. Test ERROR sang PASSED chỉ cho thấy lần thực thi mới có outcome pass; cần xem nguyên nhân error cũ trước khi ghi nhận tác động của bản sửa.

## 13. Xử lý flaky test khi so sánh

Flaky test có thể pass ở một attempt và fail ở attempt khác dù code và điều kiện không đổi. Một lần pass sau sửa không đủ chứng minh lỗi đã được khắc phục nếu baseline hoặc candidate vốn không ổn định.

Khi nghi ngờ flaky:

- Giữ tất cả attempt và timestamp, không chỉ lưu kết quả cuối.
- So sánh log, worker, thread, test order, seed và môi trường giữa các attempt.
- Chạy lặp có kiểm soát trên baseline và candidate nếu cần xác định mức ổn định.
- Phân biệt retry do lỗi hạ tầng với retry sau assertion failure.
- Không xóa lần fail đầu khi retry pass.
- Đánh dấu NEEDS_REVIEW hoặc FLAKY theo policy nếu chưa đủ bằng chứng.
- Tách flaky rate khỏi regression count để không gán nhầm nguyên nhân.

Không dùng retry vô hạn để làm xanh pipeline. Retry là dữ liệu chẩn đoán; nó không thay thế việc tìm nguyên nhân không ổn định.







## 14. Kiểm soát dữ liệu và môi trường

So sánh trước/sau thường sai lệch vì dữ liệu hoặc môi trường khác nhau. Để giảm rủi ro:

- Khôi phục database từ cùng snapshot hoặc seed version.
- Tạo namespace riêng theo run và test, tránh record dùng chung.
- Reset cache, queue và state của test account theo policy.
- Ghi phiên bản runtime, OS/container, browser/driver và database.
- Ghi feature flag, locale, timezone, timeout và endpoint.
- Dùng mock/fake xác định cho dependency ngoài khi mục tiêu test cho phép.
- Với integration test cần service thật, kiểm tra version và health trước cả hai lần chạy.
- Không để một lần chạy làm thay đổi dữ liệu nền của lần chạy còn lại.

Nếu candidate cần migration hoặc thay đổi cấu trúc dữ liệu, baseline và candidate có thể cần snapshot tương ứng với schema version riêng. Báo cáo phải nói rõ khác biệt này và cách đảm bảo phép so sánh vẫn hợp lệ.

## 15. Bằng chứng cần lưu

Mỗi baseline và candidate nên có run ID, build ID, commit SHA, branch, test suite version, test ID, test selection manifest, environment fingerprint, cấu hình thực tế, dataset/seed/snapshot version, namespace, thời gian, worker ID, attempt ID, outcome, failure message, stack trace, raw report, log, screenshot/trace phù hợp, retry history và liên kết defect/change record.

Bằng chứng phải gắn đúng test và attempt. Một screenshot không có test ID, timestamp hoặc run reference có thể khó xác định nó thuộc baseline hay candidate.

## 16. Cấu trúc báo cáo đối chiếu

Báo cáo nên có phần tóm tắt và phần chi tiết theo test. Ví dụ YAML minh họa:

~~~yaml
comparison_id: defect-4821-fix-check
baseline:
  run_id: regression-before-4821
  commit: base-commit-sha
  environment_fingerprint: env-linux-jdk21-db16
  suite_version: suite-v12
candidate:
  run_id: regression-after-4821
  commit: fix-commit-sha
  environment_fingerprint: env-linux-jdk21-db16
  suite_version: suite-v12
scope:
  planned_tests: 50
  comparable_tests: 50
  added_tests: 0
  removed_tests: 0
transitions:
  passed_to_passed: 43
  passed_to_failed: 1
  failed_to_passed: 3
  failed_to_failed: 1
  error_to_passed: 1
  error_to_error: 1
assessment:
  targeted_defect: NEEDS_CONFIRMATION
  regression_detected: true
  comparison_status: NEEDS_REVIEW
~~~

Các giá trị trên chỉ là ví dụ minh họa. Báo cáo thực tế cần dẫn tới report gốc và artifact đã tồn tại; không sao chép giá trị ví dụ thành dữ liệu thật.

## 17. Quyết định CI gate

| Điều kiện | Kết luận tham khảo |
| --- | --- |
| Test mục tiêu pass, phạm vi regression hoàn tất, không có regression mới | PASS |
| Test mục tiêu vẫn fail | FAIL |
| Có test baseline pass chuyển candidate fail | FAIL hoặc NEEDS_REVIEW theo mức độ và policy |
| Có test error/timeout hoặc thiếu coverage quan trọng | INCOMPLETE |
| Kết quả dao động qua attempt và chưa xác định nguyên nhân | NEEDS_REVIEW |
| Baseline và candidate khác test scope hoặc môi trường không kiểm soát được | NOT_COMPARABLE |

Gate phải phản ánh cả defect mục tiêu và regression. Nếu phát hiện regression mới, không để test mục tiêu pass làm lu mờ lỗi mới. Nếu dữ liệu không đủ để so sánh, dùng INCOMPLETE/NOT_COMPARABLE thay vì PASS.

## 18. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ so sánh tổng số pass | Bỏ sót test cũ pass nhưng nay fail | Đối chiếu theo test ID |
| Dùng baseline không rõ commit | Không biết thay đổi nào được so sánh | Lưu run ID và commit SHA |
| Thay đổi test selection giữa hai lần | Mẫu số không tương đồng | Ghi test manifest và nhóm added/removed |
| Coi ERROR là FAILED | Nhầm lỗi hạ tầng với lỗi sản phẩm | Tách execution status và outcome |
| Retry pass rồi xóa attempt fail | Che dấu flaky test | Giữ toàn bộ attempt history |
| Nới assertion để test pass | Mất khả năng phát hiện defect | Review ý nghĩa và độ nhạy của assertion |
| Bỏ qua test PASSED -> FAILED | Để regression lọt qua | Điều tra mọi transition xấu |
| Chạy trên dữ liệu khác nhau | Kết quả không so sánh trực tiếp | Khôi phục seed/snapshot và ghi fingerprint |
| Dùng tỷ lệ pass không có mẫu số | Tạo ấn tượng sai về chất lượng | Công bố công thức và coverage |

## 19. Checklist đối chiếu trước và sau bản sửa

- [ ] Baseline gắn với commit, build và test suite version xác định.
- [ ] Baseline tái hiện được defect mục tiêu hoặc ghi rõ lý do chưa tái hiện.
- [ ] Candidate chứa đúng commit bản sửa đang được đánh giá.
- [ ] Test selection và test identity được đối chiếu.
- [ ] Môi trường, cấu hình và dữ liệu giống nhau hoặc khác biệt đã được ghi rõ.
- [ ] Test mục tiêu kiểm tra đúng hành vi và assertion chưa bị nới lỏng.
- [ ] Regression suite bao phủ các component và luồng có nguy cơ ảnh hưởng.
- [ ] Mọi transition PASSED -> FAILED/ERROR được điều tra.
- [ ] Mọi transition FAILED -> PASSED có bằng chứng xác nhận defect đã sửa.
- [ ] ERROR, SKIPPED, NOT_RUN và flaky được phân biệt.
- [ ] Retry history và raw artifact được giữ lại.
- [ ] Coverage, pass rate và mẫu số được công bố.
- [ ] Test mới, test bị loại và test không thể so sánh được báo riêng.
- [ ] CI gate phản ánh cả defect mục tiêu, regression và mức độ đầy đủ của dữ liệu.

Đối chiếu trước và sau bản sửa chỉ đáng tin cậy khi baseline và candidate có test identity, phạm vi và điều kiện thực thi có thể giải thích. Hãy xác nhận defect bằng test có assertion phù hợp, điều tra mọi transition từ pass sang fail, giữ lịch sử retry và công bố coverage cùng mẫu số. Khi dữ liệu hoặc môi trường không tương đồng, báo cáo cần nêu rõ giới hạn và tránh kết luận PASS cho phần chưa được xác minh.

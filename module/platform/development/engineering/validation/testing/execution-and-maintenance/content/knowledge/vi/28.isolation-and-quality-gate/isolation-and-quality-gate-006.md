# Ngăn pipeline xanh khi toàn bộ test bị skip hoặc không được phát hiện

Một pipeline có thể kết thúc với trạng thái thành công dù không có test nào thực sự được thực thi. Điều này xảy ra khi test bị skip hàng loạt, bộ lọc không khớp với tên test, test discovery không tìm thấy file, hoặc bước chạy test không được gọi. Nếu quality gate chỉ dựa vào exit code cuối cùng, hệ thống có thể báo xanh trong khi thay đổi chưa được kiểm tra.

Quality gate cần xác minh rằng đúng tập test dự kiến đã được chọn, runner đã phát hiện chúng, các test bắt buộc thực sự được thực thi và báo cáo kết quả hợp lệ. Trạng thái pass chỉ có ý nghĩa khi có bằng chứng cho thấy test đã chạy và assertion đạt. Trường hợp không cần chạy test có thể được chấp nhận theo một ngoại lệ rõ ràng, có lý do và dấu vết phê duyệt; nó không được trình bày như một lần kiểm thử thành công.

Trong dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, ngăn pipeline xanh giả giúp bảo vệ độ tin cậy của CI/CD, tránh bỏ lọt thay đổi chưa được xác minh và duy trì khả năng truy vết. Bài học này trình bày cách phân biệt các trạng thái test, thiết kế hợp đồng discovery/execution, kiểm tra báo cáo, quản lý ngoại lệ và kiểm thử chính quality gate.

## 1. Mục tiêu của quality gate

Quality gate là tập hợp điều kiện quyết định một thay đổi có đủ bằng chứng để đi tiếp trong pipeline hay không. Với test execution, gate cần xác minh ít nhất bốn điều:

1. Tập test cần chạy đã được xác định theo test plan hoặc selection policy.
2. Runner đã phát hiện đúng các test thuộc tập được chọn.
3. Các test bắt buộc đã thực sự được thực thi và có kết quả.
4. Báo cáo test có thể đọc, đối soát và liên kết với đúng run/revision.

Gate không chỉ hỏi “lệnh test có trả exit code 0 không?”. Nó phải trả lời “đúng test cần chạy có chạy và tạo ra bằng chứng hợp lệ không?”.

Một pipeline xanh khi không có test nào chạy chỉ được chấp nhận nếu chính sách cho phép trường hợp không cần test, ví dụ thay đổi chỉ gồm tài liệu và impact analysis đã xác nhận. Khi đó trạng thái cần diễn đạt là “không có test được yêu cầu theo policy”, không phải “test đã pass”.

## 2. Phân biệt planned, selected, discovered và executed

Các tập test ở những giai đoạn khác nhau cần được ghi riêng:

| Khái niệm | Ý nghĩa | Nguồn dữ liệu |
|---|---|---|
| Planned | Test thuộc inventory/phạm vi dự kiến của suite hoặc test plan | Test catalog, test plan |
| Selected | Test được selection policy chọn cho run hiện tại | Impact analysis, tag/filter policy, selection manifest |
| Discovered | Runner thực sự tìm thấy và đăng ký test trước khi thực thi | Test framework discovery report |
| Started | Test đã bắt đầu chạy | Runner event/report |
| Executed | Test đã bắt đầu và đi tới kết quả kiểm thử terminal như pass, fail hoặc error | Test result |
| Skipped | Test đã được phát hiện nhưng framework không thực thi do condition/assumption/disable | Test report |
| Not discovered | Test dự kiến hoặc được chọn nhưng runner không tìm thấy | So sánh manifest và discovery report |
| Not selected | Test có trong inventory nhưng policy không chọn chạy | Selection manifest |
| Blocked | Test được chọn nhưng không thể bắt đầu do prerequisite | Execution record |
| Interrupted | Test đã bắt đầu nhưng bị dừng trước kết quả cuối | Runner/CI event |

Một test bị skip thường đã được phát hiện nhưng bị framework bỏ qua. Một test không được phát hiện có thể do sai đường dẫn, naming convention, module, profile hoặc filter. Một test không được chọn có thể hoàn toàn hợp lệ nếu selection policy chủ động loại nó khỏi run. Ba trạng thái này cần được phân biệt trong báo cáo.

## 3. Các cách pipeline có thể xanh giả

Những nguyên nhân phổ biến gồm:

- Bộ lọc test không khớp với tên hoặc tag hiện tại.
- Đường dẫn test source hoặc test task bị cấu hình sai.
- Build chỉ chạy compile/package mà không gọi test task.
- Profile hoặc environment condition vô tình vô hiệu hóa toàn bộ test.
- Tất cả test bị đánh dấu disabled, ignored hoặc skipped.
- Test discovery không quét module hoặc thư mục mới.
- Một shard không nhận test nào nhưng vẫn trả success.
- Script bọc lệnh test bỏ qua exit code lỗi.
- CI step dùng continue-on-error hoặc allow-failure không phù hợp.
- Report không được tạo nhưng pipeline chỉ kiểm tra exit code.
- Job test bị conditionally skipped trong khi required check vẫn được đánh dấu thành công.
- Test report parser chỉ đọc một phần report hoặc bỏ qua suite rỗng.

Mỗi trường hợp có nguyên nhân khác nhau, nhưng điểm chung là gate không xác minh được mối liên hệ giữa test dự kiến và bằng chứng thực thi.

## 4. Xây dựng test inventory làm nguồn đối chiếu

Để phát hiện test bị bỏ sót, cần có một nguồn mô tả test nào tồn tại và test nào cần chạy. Nguồn đó có thể là test catalog, test plan, suite manifest hoặc metadata do build tạo ra.

Inventory nên chứa:

- Test ID ổn định.
- Suite/module sở hữu test.
- Capability hoặc requirement được bảo vệ.
- Loại test và mức độ quan trọng.
- Tag hoặc selection group.
- Trạng thái active/retired.
- Điều kiện nền tảng hoặc cấu hình cần thiết.
- Owner chịu trách nhiệm duy trì.

Không dùng số lượng test cố định làm chuẩn lâu dài nếu suite thay đổi thường xuyên. Một danh sách ID/versioned manifest giúp phát hiện test bị mất khỏi discovery dù tổng số test tình cờ vẫn bằng nhau.

Inventory cũng cần phân biệt test đang hoạt động với test đã retired. Test đã retired phải có lý do và thay đổi được review; không âm thầm xóa khỏi mẫu số để làm gate pass.

## 5. Ghi lại selection manifest cho từng run

Planned inventory không đồng nghĩa mọi test đều phải chạy trong mọi pipeline. Một selection policy có thể chọn test theo module thay đổi, tag, loại pipeline, risk hoặc thời gian chạy.

Mỗi run cần lưu selection manifest gồm:

- Run ID và commit SHA.
- Test plan/inventory revision.
- Selection policy version.
- Danh sách test ID được chọn.
- Danh sách test không được chọn và lý do.
- Các suite hoặc tag được yêu cầu.
- Ngoại lệ đã được duyệt.
- Thời điểm và nguồn tạo selection.

Nếu policy chọn 42 test từ inventory 300 test, gate cần kiểm tra đủ 42 test đã chọn. Không được yêu cầu cả 300 test chạy trong mọi pull request nếu chính sách không quy định như vậy; đồng thời không được để 42 test biến thành 0 mà vẫn báo xanh.

## 6. Định nghĩa các invariant của gate

Gate cần có các điều kiện có thể kiểm tra bằng máy. Ví dụ:

- Selection manifest tồn tại và hợp lệ.
- Discovery report tồn tại và có thể parse.
- Mọi test ID bắt buộc trong selection manifest đều được discovery.
- Mọi test critical đã chọn đều có kết quả thực thi terminal.
- Không có test critical bị skip nếu chưa có ngoại lệ được duyệt.
- Không có test được chọn bị mất khỏi report.
- Không có test fail chưa được xử lý theo release policy.
- Report gắn đúng run ID, commit SHA và suite revision.
- Tổng số test trong report đối soát được với selection/discovery.
- Không có shard bắt buộc bị thiếu.

Một biểu thức khái quát:

~~~text
selected_required_ids ⊆ discovered_ids

critical_selected_ids ⊆ terminal_result_ids

discovery_report_valid = true
execution_report_valid = true

gate_pass =
    selection_valid
    AND discovery_valid
    AND execution_valid
    AND failure_policy_satisfied
    AND skip_policy_satisfied
    AND shard_policy_satisfied
~~~

Các điều kiện thực tế có thể khác theo suite. Điểm quan trọng là gate phải kiểm tra danh tính và trạng thái của test, không chỉ đếm số dòng report.

## 7. Kiểm tra discovery completeness

Discovery completeness đo xem runner có tìm thấy toàn bộ test đã được chọn hay không.

Cách kiểm tra đáng tin cậy nhất là so sánh ID:

~~~text
missing_ids = selected_required_ids - discovered_ids
unexpected_ids = discovered_ids - selected_ids
~~~

missing_ids phải rỗng, trừ khi có ngoại lệ rõ ràng. unexpected_ids có thể được cho phép trong một số suite, nhưng cần xác định vì sao test ngoài selection lại xuất hiện.

Nếu framework không cung cấp test ID ổn định, có thể dùng fully qualified test name hoặc composite key gồm module, class, method và parameter identity. Không dùng tên hiển thị dễ thay đổi làm định danh duy nhất nếu có lựa chọn tốt hơn.

Đếm tổng số test là kiểm tra phụ. Hai danh sách khác nhau vẫn có thể có cùng số lượng, vì vậy count bằng nhau không chứng minh discovery đúng.

## 8. Xử lý trường hợp không phát hiện test nào

Nếu selection manifest có test bắt buộc nhưng discovery report có 0 test, gate phải fail hoặc chuyển sang trạng thái inconclusive theo policy. Không được coi đó là một suite pass.

Các bước điều tra:

1. Xác minh test task có thực sự được gọi.
2. Kiểm tra working directory và module/project được build.
3. Kiểm tra source set hoặc test source root.
4. Kiểm tra naming convention và file extension.
5. Kiểm tra include/exclude pattern.
6. Kiểm tra tag, group, category và method filter.
7. Kiểm tra profile, feature flag và environment condition.
8. Kiểm tra framework/plugin version và test engine.
9. Kiểm tra discovery log và report được tạo từ đúng task.
10. Đối chiếu test ID dự kiến với test runner đã tìm thấy.

Nếu không thể xác định nguyên nhân, giữ gate ở trạng thái fail/inconclusive và giao owner điều tra. Không thêm cờ cho phép suite rỗng chỉ để pipeline tiếp tục.

## 9. Xử lý trường hợp tất cả test bị skip

Khi test đã được discovery nhưng toàn bộ đều skipped, cần xác minh vì sao:

- Test bị disable/ignored ở cấp class hoặc method.
- JUnit assumption hoặc condition không thỏa mãn.
- Pytest skip marker hoặc runtime skip được kích hoạt.
- Test phụ thuộc environment variable hoặc feature flag không có.
- Browser/device/platform không được cấp.
- Dependency hoặc fixture không sẵn sàng.
- Test bị skip theo policy do thiếu credential hoặc license.
- Test selection vô tình chỉ giữ lại test có điều kiện skip.

Gate nên xem xét cả số lượng và danh sách test skipped, cùng skip reason. Nếu toàn bộ test critical bị skip, gate phải fail trừ khi có ngoại lệ được phê duyệt và risk được chấp nhận đúng thẩm quyền.

Nếu một số test được skip có chủ đích, mỗi trường hợp cần lý do, owner, thời hạn và phạm vi ảnh hưởng. Không để thông báo “skipped” chung chung trở thành lý do tự động chấp nhận.

## 10. Phân biệt skip có chủ đích và skip ngoài dự kiến

Skip có thể hợp lệ trong một số điều kiện, nhưng phải minh bạch.

Ví dụ skip có chủ đích:

- Test chỉ áp dụng cho hệ điều hành khác với runner hiện tại.
- Test phần cứng không có thiết bị tương ứng trong job này.
- Một scenario được loại khỏi pipeline pull request theo policy và có suite khác thực thi trước release.
- Test được tạm quarantine theo quyết định có owner và thời hạn.

Skip ngoài dự kiến:

- Biến môi trường bắt buộc bị thiếu.
- Feature flag test bị tắt do cấu hình sai.
- Test account không được tạo.
- Assumption kiểm tra dependency sai.
- Test suite bị disable nhầm.
- Điều kiện skip được viết quá rộng và bao trùm mọi test.

Báo cáo nên lưu skip_reason, skip_source, owner, approved_by và expires_at nếu có ngoại lệ. Nếu framework chỉ cung cấp message, cần chuẩn hóa message hoặc bổ sung listener để thu thập metadata.

## 11. Không nhầm test không được chọn với test bị skip

Test không được chọn thường không đi vào runner discovery hoặc bị loại bởi selector trước khi execution. Test bị skip đã được runner phát hiện rồi mới bỏ qua khi thực thi.

Ví dụ:

- Tag filter chỉ chọn smoke; test regression là not selected.
- Runner tìm thấy test smoke, nhưng assumption về browser không thỏa mãn nên test bị skipped.
- Selection manifest yêu cầu TC-LOGIN-001, nhưng tên method đổi khiến runner không discovery được: not discovered.
- Test bắt đầu rồi runner bị kill: interrupted.

Nếu report chỉ có tổng tests, skipped và failures, có thể chưa đủ để phân biệt tất cả trường hợp. Cần bổ sung selection manifest và discovery event.

## 12. Kiểm tra lệnh và filter của test runner

Các bộ lọc thường gây ra zero discovery hoặc loại nhầm suite:

- Include/exclude pattern.
- Tag, group hoặc category.
- Test class/method selector.
- Module/project path.
- Build profile hoặc task name.
- OS/browser matrix.
- Environment variable.
- Test naming convention.
- Package/source set.
- Generated test location.

Khi thay đổi filter, cần kiểm tra cả trường hợp dương và âm: một test dự kiến phải được chọn, một test ngoài scope không được chọn. Lưu câu lệnh thực tế và effective configuration vào run metadata.

Với pytest, exit code 5 được dùng cho trường hợp không thu thập được test nào; tránh cấu hình hoặc wrapper làm mất tín hiệu này. Với Jest, tùy chọn --passWithNoTests cho phép lệnh thành công khi không có test; chỉ dùng khi chính sách cho phép và có gate khác xác minh selection. Các framework khác có quy tắc riêng, vì vậy cần xác minh semantics theo phiên bản đang dùng.

## 13. Ví dụ JUnit: phân biệt discovered và skipped

Trong JUnit 5, một test có thể được phát hiện nhưng bị bỏ qua do annotation hoặc điều kiện. Ví dụ:

~~~java
import org.junit.jupiter.api.Disabled;
import org.junit.jupiter.api.Test;

class PaymentTests {

    @Test
    void processesValidPayment() {
        // assertions
    }

    @Disabled("Waiting for sandbox credentials")
    @Test
    void validatesProviderCallback() {
        // assertions
    }
}
~~~

Test validatesProviderCallback vẫn có thể xuất hiện trong report như một test skipped, tùy reporter. Nó không phải test pass. Lý do skip trong ví dụ có thể đúng trong ngắn hạn, nhưng cần owner, ticket và thời hạn xem xét để credential không trở thành lý do skip vô thời hạn.

Một quality gate có thể cho phép test không critical bị skip khi đã có waiver, nhưng phải fail nếu test critical bị skip ngoài policy.

## 14. Đọc test report thay vì chỉ tin exit code

Test report thường chứa số test được phát hiện, bắt đầu hoặc hoàn tất, cùng các nhóm failure/skip. Tùy framework và reporter, tên field và cách đếm có thể khác.

Khi parse report, kiểm tra:

- File report có tồn tại không?
- File có phải report của đúng run/task/shard không?
- XML/JSON có parse hợp lệ không?
- Có suite rỗng không?
- Có test count bằng 0 không?
- Có skipped count bằng total count không?
- Có failure/error không?
- Có test ID trùng hoặc thiếu không?
- Có report cũ từ run trước bị đọc nhầm không?
- Report có phản ánh test task đã chạy hay không?

Không chỉ kiểm tra file tồn tại. Một report rỗng hoặc report cũ vẫn có thể tồn tại và khiến gate hiểu sai. Dùng output directory sạch theo run hoặc manifest có timestamp/run ID để phân biệt artifact mới.

## 15. Kiểm tra JUnit XML và phép đối soát count

JUnit XML là định dạng trao đổi phổ biến, nhưng các runner có thể khác nhau về cách biểu diễn suite, test case, skip và error. Cần chuẩn hóa parser theo reporter thực tế.

Một phép đối soát cơ bản:

~~~text
discovered = passed + failed + errors + skipped
~~~

Công thức này chỉ áp dụng khi report của framework định nghĩa các nhóm loại trừ lẫn nhau và không có trạng thái khác. Nếu report có aborted, disabled, flaky hoặc rerun element riêng, cần xử lý đúng semantics thay vì ép vào công thức trên.

Ví dụ một suite report có tests=12, failures=0, errors=0, skipped=12. Exit code có thể là 0, nhưng không có test nào xác minh hành vi. Gate cần áp dụng skip policy và có thể từ chối pipeline.

Nếu tests=0, cần đối chiếu selected manifest. Nếu manifest yêu cầu 12 test thì đây là discovery/execution gap. Nếu manifest hợp lệ cho biết không có test nào cần chạy theo change policy, cần ghi explicit no-tests-required decision.

## 16. Kiểm tra wrapper script và CI status masking

Một số script có thể vô tình biến test failure thành success:

- Dùng || true sau lệnh test.
- Bắt exception nhưng không trả exit code khác 0.
- Dùng continue-on-error hoặc allow-failure cho job bắt buộc.
- Chỉ lấy exit code của lệnh cuối trong chuỗi pipeline.
- Dùng tee nhưng không giữ exit code của process test.
- Chạy report upload thành công rồi quên kiểm tra kết quả test.
- Job test bị skipped do condition nhưng aggregate job vẫn thành công.
- Dùng if: always() cho bước tổng hợp nhưng không kiểm tra trạng thái bước test trước đó.

always() phù hợp để thu report hoặc upload artifact sau failure. Nó không tự chứng minh test đã chạy và cũng không nên được dùng để ghi đè trạng thái gate. Nếu wrapper cần tiếp tục để thu bằng chứng, phải giữ lại exit code gốc và trả trạng thái cuối phù hợp.

Không đặt continue-on-error cho test gate bắt buộc trừ khi một policy rõ ràng xử lý failure và vẫn tạo check riêng không thể bị bỏ qua.

## 17. Thiết kế gate nhiều bước

Một gate dễ vận hành có thể chia thành các bước:

1. Validate plan: kiểm tra test plan và selection manifest.
2. Run discovery: yêu cầu runner liệt kê test trước hoặc trong khi chạy.
3. Compare inventory: so sánh selected IDs với discovered IDs.
4. Execute: chạy test và giữ exit code.
5. Parse results: kiểm tra report, count và trạng thái.
6. Apply skip policy: xác minh skip reason và waiver.
7. Aggregate shards: xác nhận mọi shard bắt buộc có kết quả.
8. Evaluate failures: áp dụng defect/release policy.
9. Publish gate result: tạo một required check có status rõ ràng.
10. Upload evidence: lưu manifest, report, log và diagnostics.

Gate nên fail closed khi thiếu bằng chứng bắt buộc. Nếu report không thể đọc hoặc không biết test nào đã chạy, trạng thái nên là fail/inconclusive theo policy, không được mặc định pass.

## 18. Ví dụ policy quality gate

Một policy minh họa:

~~~yaml
quality_gate:
  required_selection_manifest: true
  require_discovery_report: true
  fail_on_missing_selected_tests: true
  fail_on_invalid_report: true
  fail_on_zero_discovered_when_selection_nonempty: true
  fail_on_zero_executed_when_selection_nonempty: true

  skip_policy:
    allow_skips: true
    require_reason: true
    require_owner: true
    require_expiry: true
    fail_if_critical_test_skipped: true
    max_unapproved_skips: 0

  result_policy:
    fail_on_test_failure: true
    fail_on_interrupted_critical_tests: true
    require_all_shards: true

  no_tests_expected:
    allow_only_with_approved_selection_decision: true
    require_reason: true
    require_change_scope_evidence: true
~~~

Policy thực tế cần được version hóa và review. Không cho phép allow_skips: true trở thành một ngoại lệ toàn cục; mỗi skip cần đáp ứng điều kiện và phạm vi cho phép.

## 19. Ngoại lệ hợp lệ khi không cần chạy test

Một số thay đổi có thể không cần chạy test suite, ví dụ sửa typo trong tài liệu hoặc thay đổi metadata không ảnh hưởng code. Tuy nhiên, không nên để runner tự kết luận rằng “không có test” nghĩa là “không cần test”.

Một ngoại lệ hợp lệ cần:

- Change scope được xác định.
- Selection policy có rule rõ ràng.
- Có bằng chứng thay đổi không ảnh hưởng executable behavior.
- Có manifest ghi selected set rỗng.
- Có reason code như DOCS_ONLY hoặc NO_AFFECTED_COMPONENT.
- Có owner hoặc approver theo policy.
- Có record rằng test gate được bỏ qua có chủ đích.
- Không được dùng ngoại lệ để bỏ qua test critical hoặc thay đổi rủi ro cao.

Trạng thái nên là NO_TESTS_REQUIRED hoặc tương đương. Nó không nên bị ghi thành TESTS_PASSED, vì không có test nào được thực thi.

## 20. Quản lý skip waiver có thời hạn

Nếu một test không thể chạy do dependency, license, thiết bị hoặc môi trường, có thể cần waiver tạm thời. Waiver phải có:

- Test ID hoặc nhóm test cụ thể.
- Lý do và bằng chứng blocker.
- Risk/requirement bị ảnh hưởng.
- Owner chịu trách nhiệm.
- Người phê duyệt.
- Ngày tạo và ngày hết hạn.
- Mitigation hoặc test thay thế.
- Điều kiện gỡ waiver.

Waiver hết hạn phải khiến gate xem xét lại và fail nếu điều kiện chưa được giải quyết. Không chấp nhận waiver vô thời hạn hoặc wildcard bao trùm toàn bộ suite.

## 21. Xử lý test selection động

Impact-based testing có thể thay đổi tập test theo từng commit. Điều đó hợp lệ nếu selection algorithm có thể giải thích và lưu lại.

Cần lưu:

- Input change set.
- Dependency graph hoặc ownership map version.
- Selection algorithm/version.
- Danh sách test được chọn.
- Danh sách test bị loại và reason code.
- Critical tests luôn chạy dù không nằm trong impact set.
- Fallback behavior khi impact analysis thất bại.

Nếu impact analysis không tạo được kết quả, không nên coi selected set là rỗng một cách tự động. Fallback có thể chạy suite rộng hơn hoặc fail gate và yêu cầu điều tra. Không được để lỗi của chính selection engine biến thành no-tests-required.

## 22. Tổng hợp kết quả từ parallel shards và matrix jobs

Khi suite chạy song song, mỗi shard có thể nhận một phần test. Một shard rỗng không nhất thiết là lỗi nếu selection manifest không yêu cầu test cho shard đó. Nhưng shard bắt buộc bị thiếu hoặc không upload report phải làm gate fail/inconclusive.

Cần kiểm tra:

- Tổng selected IDs trên tất cả shard có khớp selection manifest không.
- Test ID có bị lặp giữa shard ngoài policy không.
- Mỗi shard bắt buộc có report đúng run ID không.
- Shard nào bị skipped, cancelled hoặc lost.
- Report tổng hợp có chờ đủ shard không.
- Một shard pass có che shard khác không chạy không.

Không dùng max hoặc chỉ lấy report đầu tiên để tổng hợp. Merge kết quả theo test ID và attempt identity, rồi kiểm tra tập hợp sau khi merge.

## 23. Đảm bảo report thuộc đúng run và revision

Một report cũ còn nằm trong workspace có thể khiến pipeline mới đọc nhầm kết quả. Trước mỗi run:

- Dùng output directory riêng hoặc xóa report cũ theo cách an toàn.
- Ghi run ID, commit SHA và test suite revision vào report metadata.
- Kiểm tra timestamp và artifact manifest.
- Không dùng glob quá rộng có thể gom report từ module/run khác.
- Xác minh số report mong đợi theo shard.
- Kiểm tra checksum hoặc artifact ID khi yêu cầu audit.

Nếu report không chứa metadata revision, tạo sidecar manifest do runner sinh cùng run. Không suy ra revision từ branch HEAD sau khi job đã chạy.

## 24. Quan sát và cảnh báo khi suite đột ngột rỗng

Một suite đang có hàng trăm test bỗng chỉ discovery được vài test là dấu hiệu cần điều tra, ngay cả khi số lượng không bằng 0.

Theo dõi:

- Planned count và selected count.
- Discovered count.
- Started/executed count.
- Skipped count và skip ratio.
- Missing selected test count.
- Report file count.
- Số shard có kết quả.
- Thay đổi so với baseline gần đây.

Có thể đặt threshold theo suite, nhưng threshold count không thay thế ID reconciliation. Nếu suite thường xuyên thay đổi, so sánh theo inventory revision và selection manifest để tránh cảnh báo sai do test mới được thêm hoặc retire có chủ đích.

## 25. Kiểm thử chính quality gate

Gate cũng là phần mềm và có thể có lỗi. Cần tạo negative test để chứng minh gate từ chối các tình huống không có bằng chứng:

1. Selection manifest yêu cầu test nhưng discovery trả về 0.
2. Một test critical bị skipped.
3. Tất cả test đều skipped.
4. Report file bị thiếu.
5. Report XML/JSON không parse được.
6. Report thuộc run hoặc commit cũ.
7. Một selected test ID không xuất hiện trong report.
8. Một shard bắt buộc không upload kết quả.
9. Test command fail nhưng wrapper trả exit code 0.
10. Selection engine lỗi và trả tập rỗng.
11. Waiver đã hết hạn.
12. No-tests-required decision không có approval hoặc evidence.

Cũng cần positive test: tập test hợp lệ được discovery, thực thi và pass; một skip được duyệt đúng phạm vi; một change docs-only được policy xác nhận không cần test. Gate phải phân biệt đúng từng trường hợp.

## 26. Kiểm tra framework-specific behavior

Mỗi framework có semantics riêng cho discovery, skip và exit code. Khi nâng version runner hoặc plugin, kiểm tra lại các hành vi đó.

Ví dụ:

- **JUnit 5:** phân biệt test được đăng ký với test bị disabled hoặc aborted do assumption/condition; kiểm tra XML reporter có giữ trạng thái skipped và reason không.
- **pytest:** exit code 5 biểu thị không thu thập được test; kiểm tra testpaths, python_files, -k, -m, --ignore và plugin.
- **Jest:** tùy chọn --passWithNoTests có thể làm lệnh thành công khi không tìm thấy test; chỉ dùng nếu gate khác xác minh selection và lý do.
- **Build tools:** xác minh task test thực sự được gọi, đúng module và đúng source set; không suy ra test đã chạy từ việc compile thành công.

Các ví dụ này phụ thuộc phiên bản và cấu hình. Lưu effective command, plugin version và discovery report để điều tra khi hành vi thay đổi.

## 27. Báo cáo kết quả gate rõ ràng

Một quality gate nên đưa ra kết luận có thể hành động, không chỉ ghi failed.

Ví dụ:

~~~text
Gate: integration-test-discovery
Run: RUN-18420
Revision: 8f31a2c
Selection manifest: 42 required tests
Discovered: 42
Started: 38
Passed: 36
Failed: 2
Skipped: 4
Missing selected IDs: 0
Critical skipped: 1
Waived skipped: 0

Decision: FAIL
Reason: critical test TC-PAYMENT-009 was skipped without an approved waiver
Evidence:
- reports/integration/junit.xml
- manifests/selection.json
- manifests/discovery.json
Next action:
- restore required sandbox dependency or approve a time-bound mitigation
Owner: payment-integration
~~~

Báo cáo này cho biết discovery đã đủ nhưng execution gate vẫn fail vì test critical bị skip. Điều đó chính xác hơn câu “42 test passed” hoặc “pipeline failed”.

## 28. Metrics theo dõi chất lượng discovery và gate

Một số metrics hữu ích:

| Metric | Ý nghĩa |
|---|---|
| Discovery completeness | Tỷ lệ selected test ID được runner phát hiện |
| Execution coverage | Tỷ lệ selected test đã thực sự bắt đầu thực thi |
| Skip rate | Tỷ lệ discovered test bị skip |
| Critical skip count | Số test critical bị skip |
| Zero-test run count | Số run có selected set hoặc discovered set rỗng |
| Missing report rate | Tỷ lệ run thiếu report bắt buộc |
| Shard completeness | Tỷ lệ shard bắt buộc có kết quả |
| Stale report rejection count | Số report cũ bị gate từ chối |
| No-tests-required rate | Tỷ lệ run dùng ngoại lệ không cần test |
| Gate false-green incidents | Số lần phát hiện pipeline xanh khi không đủ test evidence |

Định nghĩa mẫu số nhất quán và phân nhóm theo suite, pipeline, branch policy và selection mode. Không tối ưu metrics bằng cách hạ expected count hoặc tăng skip allowance mà không có review.

## 29. Những lỗi thường gặp

**Chỉ kiểm tra exit code:** runner có thể trả 0 khi không có test. Kiểm tra selection, discovery và report.

**Coi skipped là passed:** làm tăng giả tạo pass rate. Giữ skipped riêng và áp dụng skip policy.

**Không có test inventory:** không biết test nào đã biến mất. Dùng manifest có version và ID ổn định.

**Chỉ so sánh tổng count:** danh sách test có thể sai dù count bằng nhau. Đối chiếu test ID.

**Dùng filter quá rộng hoặc quá hẹp:** bỏ test cần thiết hoặc chọn nhầm suite. Lưu effective filter và kiểm tra discovery.

**Cho phép suite rỗng toàn cục:** lỗi cấu hình có thể đi qua pipeline. Chỉ cho phép no-tests-required theo quyết định có bằng chứng.

**Bỏ qua report thiếu hoặc cũ:** kết quả không thuộc run hiện tại vẫn được chấp nhận. Kiểm tra run ID, revision và artifact freshness.

**Dùng always() để biến job thành xanh:** bước thu report không thay thế gate. Giữ exit code và trạng thái test gốc.

**Không kiểm tra shard:** một phần suite mất nhưng tổng job vẫn thành công. Đối chiếu mọi shard bắt buộc.

**Waiver không hết hạn:** test bị skip vĩnh viễn. Gắn owner, expiry và mitigation.

**Không kiểm thử gate:** chính gate có thể chứa lỗi logic. Tạo negative test cho zero discovery, all skipped và report thiếu.

## 30. Checklist ngăn pipeline xanh giả

**Trước khi chạy**

- [ ] Có test inventory hoặc test plan revision.
- [ ] Tạo selection manifest và ghi policy version.
- [ ] Xác định test critical và điều kiện ngoại lệ.
- [ ] Lưu command, module, filter, tag và profile hiệu lực.

**Trong discovery và execution**

- [ ] Runner được gọi đúng task và đúng module.
- [ ] Discovery report tồn tại và có thể parse.
- [ ] So sánh selected IDs với discovered IDs.
- [ ] Phân biệt not selected, not discovered và skipped.
- [ ] Kiểm tra test critical thực sự được thực thi.
- [ ] Giữ exit code gốc và trạng thái từng shard.

**Khi tổng hợp**

- [ ] Report thuộc đúng run ID, commit và suite revision.
- [ ] Count và test ID được đối soát.
- [ ] Tất cả skipped có reason và policy phù hợp.
- [ ] Zero-test case có quyết định no-tests-required được duyệt.
- [ ] Report thiếu, cũ hoặc không hợp lệ làm gate fail/inconclusive.
- [ ] Không có wrapper hoặc CI condition che failure.

**Định kỳ**

- [ ] Chạy negative test cho chính quality gate.
- [ ] Rà soát waiver hết hạn và test quarantined.
- [ ] Theo dõi discovery completeness và skip rate.
- [ ] Kiểm tra lại framework behavior sau khi nâng version.
- [ ] Review thay đổi inventory, selector và impact analysis.

## 31. Nguyên tắc vận hành

Ngăn pipeline xanh khi toàn bộ test bị skip hoặc không được phát hiện cần duy trì các nguyên tắc sau:

1. **Có tập test dự kiến:** planned và selected inventory phải có nguồn và revision.
2. **Đối chiếu bằng ID:** xác minh test được chọn có thực sự được discovery.
3. **Tách trạng thái:** not selected, not discovered, skipped, blocked và interrupted không phải pass.
4. **Fail closed khi thiếu bằng chứng:** report rỗng, thiếu hoặc sai revision không được mặc định thành công.
5. **Giữ exit code gốc:** wrapper và CI step không được che failure.
6. **Skip có kiểm soát:** reason, owner, approval và expiry phải rõ.
7. **Ngoại lệ có dấu vết:** no-tests-required là quyết định riêng, không phải test pass.
8. **Tổng hợp đủ shard:** không để một shard rỗng hoặc mất report bị che khuất.
9. **Kiểm thử gate:** chứng minh gate fail với zero discovery, all skipped và report lỗi.
10. **Báo cáo minh bạch:** công bố planned, selected, discovered, executed, skipped và lý do.

Một pipeline chỉ có thể đưa ra tín hiệu xanh đáng tin cậy khi bằng chứng cho thấy đúng test cần chạy đã được phát hiện và thực thi theo policy. Nếu không có test nào chạy, hệ thống phải giải thích được vì sao; nếu không có lý do hợp lệ và được duyệt, quality gate cần chặn pipeline.

# Nhận diện retry pass đang che khuất tín hiệu thất bại

Một test fail ở lần chạy đầu nhưng pass sau khi retry thường làm pipeline kết thúc màu xanh. Nếu báo cáo chỉ lưu kết quả cuối, nhóm có thể hiểu rằng test đã ổn định và thay đổi được xác minh thành công. Thực tế, lần chạy đầu đã phát hiện một tín hiệu cần điều tra: lỗi sản phẩm có thể xuất hiện không ổn định, test có thể phụ thuộc timing hoặc trạng thái dùng chung, hoặc hạ tầng kiểm thử có thể đã gặp sự cố.

Retry là cơ chế hữu ích để xử lý một số lỗi tạm thời và thu thập thêm bằng chứng. Tuy nhiên, retry pass không xóa failure trước đó. Cần giữ kết quả ở cấp attempt, tổng hợp trạng thái ở cấp logical test và công bố cả tỷ lệ pass lần đầu lẫn kết quả sau retry. Nhờ vậy, pipeline vẫn có thể tiếp tục theo policy nhưng người chịu trách nhiệm chất lượng không mất tín hiệu về độ ổn định.

Trong dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, nhận diện retry pass giúp nhóm phát hiện flaky test, lỗi môi trường và defect có tính thời điểm. Bài học này trình bày cách ghi nhận attempt, phân loại failure, thiết kế retry policy, tính metrics, tích hợp CI/CD và điều tra trường hợp kết quả cuối pass nhưng lần chạy đầu thất bại.

## 1. Retry pass là gì?

Retry pass xảy ra khi một logical test có ít nhất một attempt không đạt, sau đó một attempt tiếp theo đạt. Ví dụ, test đăng nhập timeout ở lần đầu nhưng pass ở lần thứ hai.

Kết quả đó khác với test pass ổn định ngay lần đầu:

| Logical test | Attempt 1 | Attempt 2 | Kết quả tổng hợp |
|---|---|---|---|
| TC-AUTH-001 | Passed | Không có | Passed on first attempt |
| TC-AUTH-004 | Failed: timeout | Passed | Passed after retry |
| TC-ORDER-009 | Failed: assertion | Failed: assertion | Failed after retry |
| TC-ASYNC-002 | Interrupted | Không chạy lại | Inconclusive/interrupted |

Một test chỉ pass sau retry vẫn có thể đang phản ánh vấn đề thật. Lỗi có thể phụ thuộc tải, thứ tự request, cache, race condition hoặc trạng thái dữ liệu. Nếu chỉ lưu trạng thái cuối cùng, khác biệt giữa pass ổn định và pass sau failure sẽ biến mất.

## 2. Phân biệt attempt với logical test

Một logical test là một trường hợp kiểm thử có mục tiêu và input scenario xác định. Mỗi lần thực thi lại tạo một attempt riêng.

Cần giữ các định danh:

- Test case ID: định danh test trong suite.
- Logical execution ID: một lần test được chọn trong run.
- Attempt ID hoặc attempt number: lần thực thi cụ thể.
- Run ID: đợt CI/test execution bao quanh logical test.
- Commit/build revision: mã nguồn được kiểm tra.
- Worker/shard: nơi attempt chạy.

Ví dụ, TC-ORDER-009 trong RUN-18420 có attempt 1 trên worker-02 và attempt 2 trên worker-05. Đây vẫn là một logical test trong một run, không phải hai test case độc lập. Báo cáo tổng số test không được cộng cả hai attempt thành hai test.

Nếu retry tạo một run mới hoặc chạy lại toàn pipeline, đó có thể là rerun thay vì retry của cùng logical execution. Cần lưu quan hệ giữa các run để phân biệt.

## 3. Vì sao retry pass có thể che khuất failure?

Khi CI chỉ quan tâm exit code cuối, một attempt pass có thể làm job xanh dù attempt trước đã phát hiện lỗi. Điều này tạo ra một số rủi ro:

- Defect không ổn định có thể đi qua release gate.
- Test flaky tiếp tục tồn tại và làm giảm độ tin cậy của suite.
- Lỗi môi trường lặp lại không được phát hiện vì retry che mất pattern.
- Tỷ lệ pass bị thổi phồng nếu chỉ tính kết quả cuối.
- Người điều tra không còn artifact của attempt đầu.
- Nhóm quen với retry và bỏ qua cảnh báo thay vì tìm nguyên nhân.

Một failure đầu tiên không nhất thiết chứng minh sản phẩm có defect. Nhưng nó là một sự kiện thực thi đã xảy ra và cần được giữ lại, phân loại và giải thích. Retry pass là bằng chứng bổ sung, không phải lý do xóa failure.

## 4. Phân biệt flaky test, lỗi tạm thời và defect không ổn định

Các trường hợp có thể trông giống nhau nhưng nguyên nhân khác nhau:

| Nhóm | Đặc điểm | Ví dụ |
|---|---|---|
| Flaky test | Cùng revision và điều kiện tương đương nhưng kết quả không ổn định do test hoặc hệ thống | Test phụ thuộc thứ tự, race trong fixture |
| Transient infrastructure failure | Một dependency hoặc runner gặp sự cố tạm thời | Broker sandbox mất kết nối trong thời gian ngắn |
| Product defect không ổn định | Hành vi sản phẩm sai chỉ dưới một số timing/tải/trạng thái | Hai request đồng thời tạo record trùng |
| Test setup failure | Test không tới được bước assertion do chuẩn bị sai | Fixture seed thất bại, service chưa ready |
| External dependency instability | Hệ thống ngoài test thay đổi hoặc không đáp ứng ổn định | Sandbox nhà cung cấp timeout |

Không gắn nhãn flaky chỉ vì một test fail rồi pass khi retry. Cần điều tra failure signature, môi trường, dữ liệu và lịch sử tương đương. Một defect sản phẩm có thể không tái hiện ở lần thứ hai nhưng vẫn là defect.

## 5. Giữ kết quả ở hai cấp

Nên lưu riêng attempt result và logical test result.

**Attempt result** mô tả chính xác một lần chạy: passed, failed, timed out, cancelled, interrupted hoặc setup error.

**Logical test result** tổng hợp lịch sử attempt theo policy: passed on first attempt, passed after retry, failed after retry, blocked, interrupted hoặc inconclusive.

Ví dụ:

~~~json
{
  "test_id": "TC-ORDER-009",
  "logical_execution_id": "LEX-18420-009",
  "run_id": "RUN-18420",
  "final_status": "PASSED_AFTER_RETRY",
  "first_attempt_status": "FAILED",
  "attempts": [
    {
      "attempt": 1,
      "status": "FAILED",
      "failure_category": "TRANSIENT_TIMEOUT",
      "worker": "worker-02",
      "artifact_ref": "RUN-18420/TC-ORDER-009/attempt-1"
    },
    {
      "attempt": 2,
      "status": "PASSED",
      "failure_category": null,
      "worker": "worker-05",
      "artifact_ref": "RUN-18420/TC-ORDER-009/attempt-2"
    }
  ]
}
~~~

Đây là cấu trúc minh họa. Schema thực tế cần giữ timestamp, duration, revision, fixture/seed, environment và retry reason. Không ghi đè trạng thái attempt đầu bằng final_status.

## 6. Không xóa failure đầu tiên

Mỗi attempt cần giữ:

- Start/end timestamp và duration.
- Worker, shard, container hoặc runner identity.
- Commit/build và test suite revision.
- Input, fixture version, random seed và namespace.
- Failure category, exception và assertion message.
- Log, trace, screenshot, report và diagnostics.
- Retry decision, policy version và lý do retry.
- Quan hệ với logical execution và attempt trước.

Nếu attempt đầu không upload được artifact do runner mất, ghi evidence status là missing hoặc partial. Không tạo artifact giả hoặc suy đoán failure reason từ kết quả attempt sau.

Artifact nên có đường dẫn riêng theo run, test và attempt. Ví dụ:

~~~text
RUN-18420/
  TC-ORDER-009/
    attempt-1/
      result.json
      test-report.xml
      application.log
      trace.json
    attempt-2/
      result.json
      test-report.xml
      application.log
    logical-summary.json
~~~

Retention policy nên giữ attempt đầu đủ lâu để điều tra trend và defect. Không xóa attempt fail ngay khi attempt sau pass.

## 7. Tính first-attempt pass rate và final pass rate riêng

Một dashboard chỉ hiển thị final pass rate có thể khiến suite trông khỏe hơn thực tế. Cần báo cáo ít nhất hai tỷ lệ.

- First-attempt pass rate = số logical test có kết quả kiểm thử pass ngay attempt đầu / số logical test có kết quả kiểm thử terminal (pass hoặc fail) ở attempt đầu.
- Final pass rate = số logical test có kết quả tổng hợp pass / số logical test có kết quả kiểm thử terminal theo policy (passed first, passed after retry hoặc failed cuối cùng).
- Retry rate = số logical test có từ hai attempt trở lên / số logical test đã bắt đầu.
- Retry recovery rate = số logical test fail ở attempt đầu nhưng pass ở attempt sau / số logical test fail ở attempt đầu và có được retry.
- Retry exhaustion rate = số logical test vẫn fail sau khi dùng hết retry allowance / số logical test đã retry.

Cần công bố định nghĩa và mẫu số. Test bị blocked trước attempt đầu không thuộc mẫu số first-attempt pass rate. Lỗi setup/runner xảy ra trước khi test thực sự chạy cần được thống kê thành infrastructure/setup failure riêng, không được tính như assertion failure. Test interrupted không có kết quả terminal cũng không nên âm thầm tính là pass hoặc fail. Final pass rate không bao gồm blocked, not run, interrupted hoặc inconclusive; các nhóm này phải xuất hiện riêng trong execution summary.

## 8. Ví dụ tính metrics

Giả sử một run có 100 logical test được chọn:

- 90 test pass ngay attempt đầu.
- 10 test fail attempt đầu.
- Trong 10 test fail, policy retry 7 test.
- 5 trong 7 test retry pass; 2 test retry vẫn fail.
- 3 test fail còn lại không retry vì failure category không được phép retry.

Kết quả:

| Metric | Cách tính | Giá trị |
|---|---:|---:|
| First-attempt pass rate | 90 / 100 | 90% |
| Retry rate | 7 / 100 | 7% |
| Retry recovery rate | 5 / 7 | 71,4% |
| Final pass rate | 95 / 100 | 95% |
| Final failed logical tests | 5 / 100 | 5% |

Final pass rate là 95%, nhưng chỉ 90% test pass ngay lần đầu. Năm test pass sau retry vẫn cần xuất hiện trong báo cáo riêng. Ba test không retry được giữ là failure cuối cùng vì policy đã từ chối retry chúng; không được loại khỏi thống kê.

Nếu có test bị blocked hoặc interrupted, phải bổ sung các nhóm đó và điều chỉnh mẫu số theo định nghĩa đã công bố. Không so sánh hai run nếu cách tính metrics khác nhau.

## 9. Failure category phải quyết định retry

Không nên retry mọi failure. Phân loại trước khi quyết định:

| Failure category | Retry tự động? | Lý do |
|---|---|---|
| Assertion/product behavior mismatch | Thường không | Retry có thể che defect |
| Deterministic validation error | Không | Cùng input sẽ tiếp tục sai |
| Known transient runner/network error | Có điều kiện | Có thể phục hồi nếu môi trường ổn định lại |
| Dependency unavailable | Có điều kiện | Chỉ retry sau khi xác minh dependency đã ready |
| Test setup/fixture failure | Không retry mù quáng | Cần sửa setup hoặc phân loại infra |
| Timeout | Tùy phase và evidence | Có thể là tải, deadlock hoặc dependency failure |
| Worker lost | Có điều kiện | Phải xác định attempt cũ đã dừng và side effect ra sao |
| Unknown | Không tự retry vô hạn | Thu diagnostics và cần triage |

Retry chỉ nên áp dụng cho nhóm lỗi đã được định nghĩa và có hành động khắc phục phù hợp. Nếu assertion fail vì kết quả sai, retry không biến kết quả đó thành bằng chứng pass ổn định.

## 10. Thiết kế retry policy có giới hạn

Một retry policy cần định nghĩa:

- Failure category nào được retry.
- Số attempt tối đa, tính cả attempt đầu.
- Deadline tổng cho logical test.
- Backoff và jitter nếu nhiều worker có thể retry cùng lúc.
- Điều kiện readiness trước attempt tiếp theo.
- Cách tạo hoặc phục hồi fixture.
- Điều kiện dừng ngay.
- Cách ghi attempt và artifact.
- Trạng thái tổng hợp khi retry pass hoặc hết lượt.

Ví dụ policy minh họa:

~~~yaml
retry_policy:
  max_attempts: 2
  retryable_categories:
    - TRANSIENT_NETWORK
    - RUNNER_INTERRUPTED_BEFORE_ASSERTION
  non_retryable_categories:
    - ASSERTION_FAILURE
    - DATA_INTEGRITY_FAILURE
    - AUTHORIZATION_FAILURE
  backoff:
    initial_ms: 500
    multiplier: 2
    max_ms: 2000
    jitter: true
  total_deadline_seconds: 90
  preserve_all_attempts: true
~~~

Max attempts ở đây là tổng số lần chạy, bao gồm lần đầu. Policy phải phù hợp với thời gian test và SLA pipeline. Không tăng số lần retry chỉ để làm tỷ lệ xanh cao hơn.

## 11. Retry cần kiểm tra điều kiện trước khi chạy lại

Trước attempt tiếp theo, xác minh:

1. Attempt cũ đã kết thúc hoặc được xác nhận không còn hoạt động.
2. Failure category nằm trong danh sách được retry.
3. Deadline tổng vẫn còn.
4. Dependency đã phục hồi hoặc nguyên nhân tạm thời đã được xử lý.
5. Fixture và resource ở trạng thái có thể tái sử dụng an toàn.
6. Không còn side effect chưa rõ từ attempt trước.
7. Artifact của attempt trước đã được flush hoặc đánh dấu thiếu.
8. Retry decision và reason đã được ghi.

Nếu runner mất kết nối, không giả định process cũ đã dừng. Cần kiểm tra run state và resource owner để tránh hai attempt cùng thao tác trên một dữ liệu hoặc environment.

## 12. Tránh retry tạo side effect trùng

Một test có thể gửi lệnh tạo đơn, thanh toán, publish event hoặc xóa dữ liệu. Nếu attempt đầu timeout sau khi server đã xử lý request, retry có thể thực hiện side effect lần thứ hai.

Trước khi retry test có side effect:

- Dùng namespace dữ liệu riêng theo logical execution.
- Kiểm tra trạng thái operation của attempt trước.
- Dùng idempotency key khi contract hỗ trợ.
- Xác minh transaction/event đã commit hay chưa.
- Cleanup hoặc restore fixture theo quy trình có thể kiểm chứng.
- Không khởi chạy attempt mới khi attempt cũ còn chạy.
- Ghi rõ request/operation ID giữa các attempt.

Không reset dữ liệu một cách mù quáng nếu thao tác reset có thể xóa bằng chứng hoặc ảnh hưởng run khác. Với outcome chưa xác định, cần reconcile trạng thái trước khi quyết định retry.

## 13. Phân biệt retry test với rerun pipeline

Retry thường là attempt mới của cùng logical test trong cùng run, theo policy đã định. Rerun pipeline tạo một run mới, có thể chọn lại toàn bộ hoặc một phần test.

| Đặc điểm | Retry test | Rerun pipeline |
|---|---|---|
| Run ID | Thường giữ nguyên | Run ID mới |
| Logical test | Giữ nguyên | Có thể tạo logical execution mới |
| Attempt history | Nối vào cùng logical execution | Lưu trong run mới, có liên kết tới run trước |
| Mục đích | Xử lý failure được phép retry | Xác minh lại một revision/run hoặc sau thay đổi môi trường |
| Metrics | Tính retry rate | Tính rerun rate riêng |

Không cộng rerun pipeline vào retry attempts nếu chúng là các run độc lập. Nếu rerun dùng cùng commit, ghi rõ lý do và quan hệ parent/trigger để trend không bị sai.

## 14. Đặt trạng thái tổng hợp phản ánh retry pass

Một bộ trạng thái hữu ích:

| Logical result | Điều kiện |
|---|---|
| PASSED_FIRST_ATTEMPT | Attempt đầu pass |
| PASSED_AFTER_RETRY | Có attempt trước fail/interrupted, attempt sau pass |
| FAILED_FINAL | Không có attempt nào đạt trong retry policy |
| BLOCKED | Không thể bắt đầu do prerequisite |
| INTERRUPTED | Đã bắt đầu nhưng không có kết quả cuối |
| INCONCLUSIVE | Evidence không đủ để kết luận |
| QUARANTINED | Test tạm thời không chặn pipeline theo policy, nhưng vẫn được theo dõi |

Quarantine là trạng thái quản lý suite, không phải test result. Một test quarantined vẫn cần kết quả attempt và defect/owner. Không biến quarantine thành pass.

Nếu hệ thống CI chỉ hỗ trợ pass/fail, có thể giữ job exit code theo policy nhưng xuất thêm report hoặc check riêng cho retry-pass. Ví dụ, pipeline có thể tiếp tục nhưng đặt cảnh báo unstable hoặc yêu cầu review khi first-attempt failure vượt ngưỡng.

## 15. Quyết định pipeline có được xanh sau retry hay không

Đây là policy của tổ chức, không nên để framework mặc định quyết định.

Một số cách:

- **Strict first-attempt gate:** bất kỳ test critical nào fail lần đầu đều làm gate fail, dù retry pass.
- **Conditional retry gate:** chỉ failure infra được xác minh mới được retry và cho phép job pass với cảnh báo.
- **Final-result gate with instability signal:** job có thể pass sau retry, nhưng check riêng báo số lượng retry-pass và ngưỡng chấp nhận.
- **Quarantine gate:** test được quarantine không chặn gate trong thời gian có hạn, nhưng risk owner và follow-up phải rõ.

Với test bảo vệ dữ liệu, thanh toán, authorization hoặc invariant quan trọng, cân nhắc gate nghiêm ngặt hơn. Không để một final green status làm người review tưởng rằng không có failure.

## 16. Phân tích failure đầu tiên trước khi retry

Khi attempt đầu fail, lưu failure signature và phân tích tối thiểu trước khi chạy lại:

- Assertion hay exception nào xuất hiện?
- Failure xảy ra trước hay sau khi request được gửi?
- Service và dependency có healthy không?
- Có timeout ở client, server hay runner?
- Test đã thay đổi dữ liệu hoặc tạo side effect chưa?
- Các test chạy song song có dùng chung resource không?
- Seed, worker, shard hoặc timing nào khác với run ổn định?
- Có log/trace đủ để liên kết request với operation không?

Nếu failure cho thấy product assertion sai, mở hoặc liên kết defect và giữ kết quả fail. Có thể chạy thêm attempt để điều tra độ tái hiện, nhưng không đổi aggregate result thành stable pass chỉ vì lần sau đạt.

## 17. Điều tra flaky test theo lịch sử

Một flaky candidate cần được phân tích qua nhiều run tương đương. Theo dõi:

- First-attempt failure rate theo test ID.
- Tỷ lệ passed-after-retry.
- Failure category theo attempt.
- Worker, shard, OS, browser và environment.
- Seed, test data version và concurrency.
- Duration và timeout phase.
- Quan hệ với commit, dependency upgrade hoặc config change.

Nếu test chỉ fail trên một worker, điều tra runner image, resource pressure hoặc cấu hình worker. Nếu test fail khi chạy song song nhưng pass tuần tự, kiểm tra shared state và namespace. Nếu test fail sau dependency upgrade, kiểm tra contract và timing thay đổi.

Không dùng một ngưỡng số lần cứng để kết luận mọi test là flaky. Ghi confidence và điều kiện quan sát. Lịch sử nhiều run tương đương có giá trị hơn một lần retry đơn lẻ.

## 18. Ví dụ: retry pass do race condition

Một test tạo hai request cập nhật cùng một resource. Attempt đầu quan sát một request trả 409 đúng contract nhưng database lại lưu hai version. Retry lần sau pass vì hai request tình cờ được xử lý tuần tự.

Nếu báo cáo chỉ ghi pass cuối, lỗi concurrency có thể bị bỏ qua. Cần:

1. Giữ trace và database snapshot của attempt đầu.
2. Xác định hai request có thực sự chạy đồng thời hay không.
3. Kiểm tra lock/version/transaction behavior.
4. Tạo barrier để điều phối hai request tới critical section.
5. Assert invariant cuối, ví dụ chỉ một version transition được commit.
6. Chạy trên revision còn lỗi để xác nhận red.
7. Chạy sau fix và lặp đủ số lần có giới hạn để đánh giá ổn định.

Trong trường hợp này, retry pass không phải bằng chứng lỗi đã biến mất. Nó có thể chỉ cho thấy race không xảy ra ở attempt thứ hai.

## 19. Ví dụ: retry pass do hạ tầng tạm thời

Một integration test fail vì broker test cluster từ chối kết nối trong lúc broker restart. Attempt thứ hai bắt đầu sau khi readiness gate pass và test hoàn tất.

Để phân loại đây là transient infrastructure failure, cần có bằng chứng:

- Broker health/availability event trùng thời điểm attempt đầu.
- Failure xảy ra trước khi test assertion nghiệp vụ chạy.
- Attempt thứ hai dùng cùng revision và scenario.
- Broker đã trở lại ready trước retry.
- Không có side effect chưa rõ từ attempt đầu.
- Log và test report của cả hai attempt được lưu.

Có thể ghi logical result là PASSED_AFTER_RETRY với failure category TRANSIENT_INFRASTRUCTURE. Không nên đưa sự kiện này vào flaky product test count, nhưng cần theo dõi availability của test environment riêng.

## 20. Quản lý quarantine có thời hạn

Quarantine có thể giúp pipeline tiếp tục khi test đã được xác định là không ổn định, nhưng phải có kiểm soát:

- Lý do và evidence của quarantine.
- Defect hoặc investigation ID.
- Owner chịu trách nhiệm.
- Ngày bắt đầu và thời hạn review.
- Suite/pipeline vẫn chạy test ở chế độ non-blocking nếu có thể.
- Cảnh báo khi test fail hoặc pass trở lại.
- Điều kiện gỡ quarantine.
- Risk acceptance nếu test bảo vệ luồng quan trọng.

Không xóa test khỏi suite hoặc bỏ chọn vĩnh viễn mà không có dấu vết. Quarantine không phải cách xử lý cuối cùng; cần sửa nguyên nhân, khôi phục gate và xác nhận ổn định.

## 21. Báo cáo retry pass cho QA và người review

Báo cáo cần hiển thị ít nhất:

- Tổng logical tests và tổng attempts.
- Số test pass lần đầu.
- Số test fail lần đầu.
- Số test pass sau retry.
- Số test fail cuối cùng.
- Số test không retry và lý do.
- Failure category của attempt đầu.
- Retry policy/version và max attempts.
- Artifact của mỗi attempt.
- Test quarantined và owner.
- First-attempt pass rate và final pass rate.

Một summary nên có câu diễn giải, ví dụ: “Suite có 98% final pass rate; 6% logical tests cần retry, trong đó 4 test pass sau retry. First-attempt pass rate là 92%; các failure đầu tiên đang được phân loại.” Điều này giúp người đọc hiểu pipeline xanh vẫn có instability.

## 22. Tích hợp metrics vào CI/CD

Có thể phát hành các metrics theo run và theo thời gian:

| Metric | Cách dùng |
|---|---|
| First-attempt pass rate | Tín hiệu ổn định trước retry |
| Retry rate | Mức độ suite phải dựa vào retry |
| Retry recovery rate | Tỷ lệ failure đầu được attempt sau phục hồi |
| Retry exhaustion rate | Tỷ lệ test vẫn fail sau retry allowance |
| Retry attempts per logical test | Mức độ lặp lại của từng test |
| Failure category distribution | Phân biệt product/test/infra |
| Quarantined test count | Quy mô test không chặn gate |
| Retry-induced duration | Chi phí thời gian do retry |
| Artifact completeness | Khả năng điều tra failure đầu |

Đặt threshold theo suite và mức critical. Theo dõi trend theo commit/release, không chỉ run riêng lẻ. Một retry rate tăng đột ngột sau dependency upgrade là tín hiệu cần điều tra ngay cả khi final pass rate không đổi.

## 23. Không để retry làm sai test selection và coverage

Retry chỉ thực thi lại test đã được chọn. Nó không bù được phần test chưa chạy do impact analysis, selection rule hoặc thiếu môi trường.

Báo cáo nên tách:

- Planned tests.
- Selected tests.
- Not selected tests và lý do.
- Blocked/interrupted tests.
- Logical tests có retry.
- Total attempts.

Không tính retry attempts vào coverage như thể chúng là test case mới. Nếu một test được chạy ba lần, coverage của logical test đó vẫn là một test, còn số attempt là ba.

## 24. Bảo toàn kết quả khi job bị cancel hoặc runner mất

Job có thể bị supersede, timeout hoặc runner mất sau attempt đầu. Cần ghi rõ:

- Attempt đầu đã có kết quả terminal chưa?
- Retry đã được schedule chưa?
- Attempt cũ còn process hoặc side effect không?
- Artifact nào đã upload, artifact nào partial/missing?
- Logical execution có thể resume an toàn không?
- Kết quả cuối là interrupted hay inconclusive?

Không bắt đầu retry khi attempt cũ chưa được xác nhận dừng. Nếu outcome của request hoặc transaction chưa rõ, reconcile trạng thái trước khi gửi lại. Giữ event cancellation và run metadata cùng artifact đã có.

## 25. Kiểm tra retry policy bằng các kịch bản có chủ đích

Retry policy cũng cần được kiểm tra:

1. Test fail assertion lần đầu: không được retry tự động theo policy non-retryable.
2. Runner/network transient trước assertion: retry chỉ sau khi runner/dependency được xác minh.
3. Test pass lần đầu: không tạo attempt thừa.
4. Retry pass: aggregate result phải là PASSED_AFTER_RETRY.
5. Retry fail hết lượt: aggregate result là FAILED_FINAL.
6. Hết deadline: không bắt đầu attempt mới.
7. Attempt cũ còn chạy: không cho attempt mới chạy chồng.
8. Side effect chưa rõ: yêu cầu reconcile trước retry.
9. Artifact upload fail: manifest ghi missing/partial.
10. Job bị cancel: giữ attempt history và trạng thái chưa hoàn tất.

Xác minh cả exit code lẫn report. Pipeline xanh nhưng report không thể phân biệt pass lần đầu với pass sau retry là một thiếu sót của hệ thống báo cáo.

## 26. Những lỗi thường gặp

**Chỉ lưu final status:** failure đầu biến mất. Lưu attempt history và first-attempt result.

**Coi retry pass là stable pass:** che khuất flaky behavior hoặc defect. Dùng trạng thái PASSED_AFTER_RETRY.

**Retry mọi assertion failure:** có thể làm lỗi sản phẩm lọt qua gate. Chỉ retry failure category được phép.

**Retry không giới hạn:** kéo dài pipeline và tạo nhiễu. Đặt max attempts và deadline tổng.

**Không lưu artifact attempt đầu:** mất bằng chứng để điều tra. Upload log/report liên tục và gắn attempt ID.

**Không kiểm tra attempt cũ đã dừng:** hai lần chạy thao tác cùng dữ liệu. Xác minh process và resource ownership.

**Retry side effect không idempotent:** tạo record/giao dịch trùng. Reconcile operation và cô lập dữ liệu.

**Gộp retry với rerun:** metrics sai và mất quan hệ run. Ghi run ID và logical execution riêng.

**Quarantine không owner/thời hạn:** test bị bỏ quên. Ghi defect, owner và review date.

**Chỉ nhìn final pass rate:** không nhận ra chất lượng đang giảm. Hiển thị first-attempt pass rate và retry rate.

**Cộng attempts vào test count:** làm sai coverage. Thống kê logical test và attempts riêng.

## 27. Checklist nhận diện retry pass đang che khuất failure

**Khi một test fail**

- [ ] Ghi attempt ID, run ID, revision và worker.
- [ ] Lưu assertion, exception, log, trace và test report.
- [ ] Xác định failure xảy ra ở setup, dependency, assertion hay teardown.
- [ ] Kiểm tra side effect và outcome của request trước khi retry.
- [ ] Kiểm tra failure category có được retry không.

**Trước khi retry**

- [ ] Attempt cũ đã dừng hoặc được xác nhận terminal.
- [ ] Deadline tổng còn đủ.
- [ ] Dependency/readiness đã được xác minh.
- [ ] Fixture/resource có thể tái sử dụng an toàn.
- [ ] Retry reason và policy version đã được ghi.
- [ ] Không có side effect chưa reconcile.

**Sau retry**

- [ ] Giữ kết quả và artifact của mọi attempt.
- [ ] Ghi logical result là PASSED_AFTER_RETRY nếu phù hợp.
- [ ] Không đổi failure đầu thành pass ổn định.
- [ ] Tính first-attempt pass rate và final pass rate riêng.
- [ ] Mở investigation/defect nếu failure có thể là product behavior.
- [ ] Theo dõi test qua các run tương đương.

**Định kỳ**

- [ ] Xem trend retry rate và failure category.
- [ ] Rà soát test quarantined, owner và hạn review.
- [ ] Kiểm tra pipeline có thực thi các test được chọn.
- [ ] Xác minh artifact retention và report schema.
- [ ] Đánh giá lại retry policy khi suite hoặc dependency thay đổi.

## 28. Nguyên tắc vận hành

Nhận diện retry pass đang che khuất tín hiệu thất bại cần duy trì các nguyên tắc sau:

1. **Giữ attempt đầu:** failure đã xảy ra phải còn trong lịch sử.
2. **Tách hai cấp kết quả:** attempt result và logical test result không thay thế nhau.
3. **Phân loại trước retry:** chỉ retry failure category được policy cho phép.
4. **Giới hạn retry:** có max attempts, deadline và điều kiện dừng.
5. **Kiểm tra an toàn:** xác nhận attempt cũ dừng và side effect đã rõ.
6. **Bảo toàn artifact:** mỗi attempt có log, report và metadata riêng.
7. **Công bố cả hai tỷ lệ:** first-attempt pass và final pass phải được xem cùng nhau.
8. **Không vội gắn nhãn flaky:** cần lịch sử và điều kiện tái hiện tương đương.
9. **Quarantine có trách nhiệm:** có owner, deadline và risk control.
10. **CI không che tín hiệu:** final green không được xóa cảnh báo instability.

Một retry pass có thể giúp pipeline hoàn tất, nhưng không làm cho failure đầu tiên chưa từng xảy ra. Khi mọi attempt được lưu, failure được phân loại và metrics phản ánh cả kết quả đầu lẫn kết quả cuối, nhóm có thể phân biệt test ổn định với test đang dựa vào retry, điều tra nguyên nhân đúng và bảo vệ chất lượng của các đợt kiểm thử tiếp theo.

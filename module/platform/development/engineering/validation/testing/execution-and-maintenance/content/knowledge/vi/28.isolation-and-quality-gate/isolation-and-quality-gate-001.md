# Khi nào tạm cách ly test và bằng chứng cần có

Trong một test suite, đôi khi có test cho kết quả không ổn định, phụ thuộc môi trường đang lỗi hoặc có vấn đề ở chính test harness. Khi đó, việc để test tiếp tục chặn mọi pipeline có thể làm nhóm mất tín hiệu chất lượng của các test còn lại. **Tạm cách ly test (test quarantine)** là biện pháp quản lý có thời hạn: tách test khỏi điều kiện chặn quality gate trong lúc điều tra và sửa nguyên nhân, đồng thời vẫn giữ test trong tầm quan sát.

Cách ly không có nghĩa là xác nhận test không quan trọng hoặc lỗi đã được chấp nhận. Test bị cách ly vẫn cần được thực thi ở một luồng phù hợp nếu có thể, giữ lại kết quả, có người chịu trách nhiệm, có bằng chứng cho quyết định và có hạn xem xét. Nếu test đang phát hiện một defect sản phẩm có thể tái hiện, cách ly để pipeline xanh sẽ che rủi ro thay vì xử lý nó.

Bài này giải thích khi nào nên cách ly, khi nào không nên, bằng chứng tối thiểu cần có, cách giới hạn phạm vi và thời gian, ảnh hưởng đến quality gate, cách vận hành trong CI/CD và tiêu chí đưa test trở lại gate chặn.

## 1. Test quarantine là gì?

Test quarantine là trạng thái tạm thời trong đó một test hoặc nhóm test được tách khỏi quyết định PASS/FAIL chặn pipeline chính, trong khi vẫn được ghi nhận và quản lý riêng.

Một cách triển khai phổ biến:

- Test bình thường chạy trong blocking lane và kết quả ảnh hưởng trực tiếp đến quality gate.
- Test bị cách ly vẫn chạy trong non-blocking lane, scheduled job hoặc diagnostic job.
- Kết quả của test cách ly được lưu riêng và hiển thị rõ trên report/dashboard.
- Mỗi test có lý do, owner, thời điểm bắt đầu, thời hạn review và điều kiện phục hồi.
- Hết thời hạn mà chưa xử lý, test phải được review/escalate theo policy; không tự động biến thành test bị bỏ quên.

Quarantine là một trạng thái quản trị test. Nó không phải một assertion, không phải cơ chế retry và cũng không phải kết luận rằng test đó vô dụng.

## 2. Vì sao cần cách ly tạm thời?

Một test không ổn định có thể tạo nhiều pipeline đỏ giả, làm nhóm mất niềm tin vào quality gate và khiến failure sản phẩm bị chìm trong nhiễu. Mặt khác, loại test khỏi gate mà không giữ giám sát sẽ làm giảm coverage thực tế.

Quarantine có thể giúp:

- Giữ tín hiệu của blocking suite rõ ràng trong lúc xử lý test harness hoặc môi trường.
- Ngăn một test đã được xác nhận là lỗi ở setup/fixture chặn mọi thay đổi không liên quan.
- Tiếp tục thu thập dữ liệu về tần suất và điều kiện failure.
- Giữ test, lịch sử và defect link để phục hồi sau khi sửa.
- Công khai phần coverage đang không còn được bảo vệ bởi gate chặn.

Quarantine chỉ hợp lý khi lợi ích vận hành được cân bằng bằng giám sát, bù đắp rủi ro và kế hoạch xử lý có thời hạn.

## 3. Phân biệt quarantine với skip, disable và delete

| Trạng thái | Ý nghĩa | Khả năng quan sát | Tác động đến gate |
|---|---|---|---|
| Quarantined | Tạm tách khỏi blocking gate, vẫn theo dõi riêng | Phải giữ kết quả, owner và lý do | Không chặn gate chính; được báo riêng |
| Skipped | Không chạy trong lần run cụ thể theo điều kiện/selection | Có thể chỉ có lý do skip | Không cung cấp bằng chứng thực thi |
| Disabled | Test bị tắt ở cấu hình hoặc code | Dễ bị quên nếu không có policy | Không chạy và thường không có tín hiệu mới |
| Deleted | Test bị xóa khỏi suite | Không còn coverage | Mất test trừ khi được thay thế |
| Non-blocking | Vẫn chạy nhưng failure không làm pipeline thất bại | Có kết quả trong report | Không chặn gate, nhưng cần phân biệt với quarantine |

Một test quarantine nên vẫn có đường chạy và trạng thái dễ nhận diện. Nếu chỉ gắn annotation skip và không chạy nữa, nhóm không thu được evidence để biết test đã ổn định hay chưa.

## 4. Khi nào có thể tạm cách ly test?

Các tình huống thường có thể xem xét:

- **Flakiness có bằng chứng:** cùng build và điều kiện tương đương nhưng test lúc pass lúc fail, đã có dữ liệu attempt và giả thuyết điều tra.
- **Lỗi test harness:** assertion, fixture, cleanup, selector hoặc đồng bộ trong test sai, không phản ánh behavior sản phẩm.
- **Môi trường test không ổn định:** service sandbox, browser grid, runner, network hoặc dependency test đang có incident đã được xác nhận.
- **Dữ liệu test bị nhiễm:** shared state, dataset hoặc namespace bị thay đổi khiến test không còn chạy trong precondition đã định.
- **Dependency ngoài bị gián đoạn:** sandbox/provider không sẵn sàng và test không thể đánh giá sản phẩm trong thời điểm đó.
- **Test đã lỗi thời:** contract hoặc flow đã thay đổi hợp lệ, test cần được cập nhật trước khi tiếp tục chặn gate.
- **Resource contention có thể chứng minh:** test phụ thuộc tài nguyên độc quyền và bị ảnh hưởng bởi lịch chạy song song, trong khi chưa thể sửa ngay.

Các trường hợp này vẫn cần phân loại. Ví dụ, “flaky” là mô tả tính không ổn định, chưa phải root cause. Một race condition trong sản phẩm cũng có thể chỉ xuất hiện một số lần; không được mặc định mọi failure không lặp lại đều là lỗi test.

## 5. Khi nào không nên cách ly?

Không cách ly chỉ để làm pipeline xanh nếu:

- Failure tái hiện ổn định trên build và môi trường được hỗ trợ.
- Test phát hiện vi phạm requirement, security boundary hoặc data integrity.
- Test cho thấy regression ở critical user journey.
- Chưa kiểm tra xem lỗi là product defect hay test harness issue.
- Không có owner, evidence hoặc hạn review.
- Test là kiểm soát bắt buộc cho release/compliance và chưa có biện pháp thay thế được phê duyệt.
- Quarantine làm mất toàn bộ coverage của một rủi ro quan trọng mà không có chấp thuận.

Nếu test đang phát hiện defect sản phẩm, xử lý theo defect workflow. Có thể tách một test harness lỗi ra khỏi gate trong khi vẫn giữ một test khác kiểm tra behavior sản phẩm, nhưng cần ghi rõ phạm vi và lý do.

## 6. Phân loại nguyên nhân trước khi quyết định

| Nhóm nguyên nhân | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Product defect | Behavior vi phạm expected, có thể tái hiện hoặc có evidence nhất quán | Tạo/triage defect; giữ gate theo severity |
| Test defect | Setup/assertion/selector/cleanup sai | Sửa test; quarantine tạm thời nếu đủ điều kiện |
| Infrastructure failure | Runner, browser grid, network hoặc sandbox có incident | Gắn incident, kiểm tra môi trường; chạy lại khi phục hồi |
| Data contamination | Fixture/shared state sai hoặc bị test khác thay đổi | Cô lập/reset data; điều tra ownership |
| External dependency | Provider/sandbox không khả dụng hoặc thay đổi ngoài kiểm soát | Dùng sandbox ổn định/mock theo contract hoặc quarantine có giám sát |
| Nondeterminism chưa rõ | Kết quả thay đổi, chưa biết nguyên nhân | Điều tra; quarantine chỉ tạm thời và giữ diagnostic run |

Nếu chưa biết nguyên nhân, ghi là `UNKNOWN` hoặc `UNDER_INVESTIGATION`. Không đổi nhãn thành `TEST_FLAKY` như thể đã xác định root cause.

## 7. Phân biệt flaky test với defect sản phẩm không ổn định

Một test pass/fail xen kẽ có thể do:

- Timing hoặc race condition trong ứng dụng.
- Eventual consistency hoặc asynchronous processing.
- Shared fixture hoặc test order.
- Clock/timezone/random seed.
- Network/service dependency.
- Resource contention trên runner.
- Assertion chờ sai điều kiện hoặc dùng sleep cố định.
- Product bug phụ thuộc tải hoặc lịch thực thi.

Điều tra bằng cách giữ lại từng attempt, cùng commit/build, seed, test order, runner, parallelism và log/trace. Thử tái hiện trên môi trường cô lập. Nếu failure tương quan với concurrency hoặc load thực tế, coi đó là tín hiệu defect tiềm năng, không loại bỏ chỉ vì chạy lại có lần PASS.

## 8. Ngưỡng bằng chứng trước khi quarantine

Không có một ngưỡng số lần chạy đúng cho mọi tổ chức. Policy có thể yêu cầu một số attempt tối thiểu, nhưng quyết định còn phụ thuộc severity, criticality và mức độ tin cậy của evidence.

Một bộ bằng chứng hữu ích nên trả lời:

- Failure đã xảy ra bao nhiêu lần trong bao nhiêu attempt?
- Có lần PASS và FAIL trên cùng build/điều kiện không?
- Failure có tập trung ở runner, shard, browser hoặc thời điểm nào?
- Có thể tái hiện khi chạy riêng không?
- Có tái hiện khi chạy song song không?
- Có bằng chứng cho thấy test harness hoặc môi trường là nguyên nhân không?
- Có dấu hiệu product defect hay không?
- Test bảo vệ requirement/risk nào?
- Nếu bỏ khỏi blocking gate, rủi ro nào không còn được phát hiện?

Ví dụ, policy nội bộ có thể yêu cầu tối thiểu 10 attempt có lưu metadata trước khi gọi một test là flaky. Đây chỉ là ví dụ về ngưỡng chính sách; với security hoặc data integrity test, một failure duy nhất có thể đủ để giữ gate và điều tra.

## 9. Evidence tối thiểu cho quyết định quarantine

Một quyết định có thể review cần ít nhất các nhóm bằng chứng sau:

| Nhóm | Thông tin cần lưu |
|---|---|
| Định danh | Test ID, suite, module, owner, defect/incident link |
| Build | Commit SHA, build ID, artifact version/checksum |
| Lịch sử | Run ID, thời điểm, attempt, pass/fail, retry history |
| Điều kiện | Runner, OS, runtime, browser, environment, parallelism |
| Dữ liệu | Fixture/dataset version, seed, namespace và precondition |
| Failure | Assertion/exception, normalized message, stacktrace |
| Tương quan | Request ID, trace ID, log/metric và dependency status |
| Phân tích | Root cause đã biết/chưa biết, giả thuyết và confidence |
| Tác động | Requirement/risk/coverage bị ảnh hưởng nếu cách ly |
| Kiểm soát | Owner, approver, ngày bắt đầu, expiry/review date, remediation plan |

Evidence phải được sanitize trước khi chia sẻ. Không lưu token, cookie, password hoặc dữ liệu cá nhân không cần thiết trong ticket hay report.

## 10. Evidence về tính không ổn định

Với flaky test, lưu toàn bộ lịch sử attempt thay vì chỉ lưu lần cuối:

- Tổng số lần chạy và số lần pass/fail.
- Tỷ lệ fail theo cửa sổ thời gian.
- Commit/build và artifact giống hay khác nhau.
- Runner, shard, browser và runtime.
- Test order, parallelism và random seed.
- Duration, timeout và resource metrics.
- Log/trace quanh thời điểm failure.
- Kết quả chạy riêng so với chạy trong suite.
- Kết quả retry và trạng thái attempt đầu tiên.

Tỷ lệ fail chỉ có ý nghĩa khi biết mẫu số và điều kiện chạy. “Fail 2 lần” không đủ để so sánh nếu một test chạy 2 lần còn test khác chạy 500 lần.

Không dùng retry thành công cuối cùng để ghi đè attempt fail ban đầu. Report cần giữ cả hai.

## 11. Evidence về lỗi môi trường hoặc dependency

Nếu lý do quarantine là infrastructure/external dependency, lưu:

- Incident ID hoặc thông báo sự cố.
- Service/provider và environment bị ảnh hưởng.
- Health check, status page hoặc metric có timestamp.
- Runner/node/browser grid liên quan.
- Network/DNS/connectivity error đã sanitize.
- Các suite khác có cùng failure pattern hay không.
- Thời điểm dependency phục hồi.
- Kết quả chạy lại sau phục hồi.

Nếu chỉ một test fail còn các test dùng chung dependency đều pass, giả thuyết môi trường cần được kiểm tra kỹ. Không gán lỗi cho provider nếu chưa có bằng chứng liên quan.

## 12. Evidence về lỗi test harness hoặc test data

Nếu test bị lỗi do chính test:

- Test source và line liên quan.
- Fixture setup/teardown.
- Assertion và expected/actual.
- Selector, wait condition hoặc synchronization logic.
- Shared resource và test order.
- Data version/seed/namespace.
- Reproduction khi chạy riêng.
- Kết quả sau khi sửa test harness.
- Regression test bảo vệ nguyên nhân đã sửa.

Nếu dataset bị nhiễm, chứng minh trạng thái trước/sau và xác định test hoặc process đã thay đổi nó. Một test không nên bị cách ly lâu dài chỉ vì fixture dùng chung không được reset đúng cách.

## 13. Đánh giá criticality và coverage trước khi cách ly

Trước khi gỡ test khỏi blocking gate, đánh giá:

- Test có bảo vệ security, privacy, financial hoặc data integrity không?
- Test có phải kiểm soát release bắt buộc không?
- Test có phải test duy nhất bao phủ requirement quan trọng không?
- Có test khác bao phủ cùng behavior ở tầng phù hợp không?
- Test thay thế có cùng oracle và mức độ phát hiện không?
- Có thể chạy test cách ly trong blocking gate riêng hoặc pre-release gate không?
- Rủi ro còn lại có người có thẩm quyền chấp nhận không?

Một test trùng lặp ở suite smoke có thể có cách xử lý khác với test duy nhất xác minh quyền truy cập tenant. Mức độ quan trọng phải dựa trên risk/requirement, không dựa vào thời gian chạy hoặc số lần test fail.

## 14. Chọn phạm vi quarantine nhỏ nhất

Chỉ cách ly đúng phần không đáng tin:

- Một test case thay vì cả class.
- Một browser/version thay vì mọi browser.
- Một runner pool thay vì toàn bộ pipeline.
- Một test data profile thay vì toàn bộ suite.
- Một integration scenario thay vì toàn bộ integration tests.

Nếu nguyên nhân chung thực sự ảnh hưởng cả nhóm, có thể cách ly nhóm đó nhưng phải ghi rõ bằng chứng về phạm vi. Tránh tag toàn bộ package hoặc tắt toàn suite chỉ vì một case fail.

Phạm vi nhỏ giúp giữ tối đa coverage và giảm số behavior bị loại khỏi gate.

## 15. Cách ly không đồng nghĩa với ngừng chạy test

Ưu tiên cấu hình quarantine để test vẫn chạy ở một lane không chặn:

- Chạy sau blocking suite hoặc trên diagnostic runner.
- Giữ nguyên test data isolation.
- Thu thập report, log và trace như test bình thường.
- Chạy theo lịch đủ để đo xu hướng.
- Cảnh báo owner khi failure tăng hoặc điều kiện thay đổi.
- Hiển thị rõ test đang quarantined trên dashboard.

Nếu không thể chạy mỗi pull request, có thể chạy nightly hoặc theo lịch khác đã được phê duyệt. Report cần cho biết lần chạy gần nhất và khoảng thời gian chưa có evidence.

## 16. Quarantine và quality gate

Quality gate phải thể hiện phần test bị cách ly như một giới hạn của bằng chứng:

- `PASS`: tất cả kiểm soát blocking trong scope đạt.
- `PASS_WITH_QUARANTINE`: blocking tests đạt nhưng có test tạm cách ly; residual risk được công khai và chấp thuận theo policy.
- `FAIL`: có failure sản phẩm hoặc vi phạm gate.
- `BLOCKED`: không đủ điều kiện để đánh giá đáng tin cậy.
- `NOT_EVALUATED`: gate chưa chạy hoặc chưa có evidence.

Tên trạng thái tùy CI system. Điều quan trọng là không tự chuyển `PASS_WITH_QUARANTINE` thành PASS thuần khi còn test bị loại khỏi gate.

Dashboard cần hiển thị số lượng test quarantine, criticality, tuổi quarantine, owner, expiry, lần chạy gần nhất và risk bị ảnh hưởng. Không chỉ hiển thị tổng số test PASS.

## 17. Bù đắp coverage khi cách ly test

Nếu test bị cách ly bảo vệ một requirement quan trọng, cần đánh giá biện pháp bù đắp:

- Một test khác cùng kiểm tra requirement ở tầng khác.
- Contract test hoặc component test có oracle tương đương.
- Manual verification có checklist và evidence.
- Một test nhỏ, deterministic thay thế test lớn đang lỗi.
- Gate bổ sung cho release hoặc môi trường mục tiêu.
- Giảm phạm vi release hoặc hoãn phát hành nếu không có kiểm soát thay thế.

Biện pháp bù đắp phải kiểm tra đúng risk. Một health check không thay thế được security authorization test. Một unit test không luôn thay thế được integration test xác minh transaction hoặc message delivery.

Ghi rõ biện pháp, owner, thời hạn và evidence. Nếu không có biện pháp tương đương, residual risk phải được chấp nhận bởi người có thẩm quyền hoặc gate vẫn phải BLOCKED.

## 18. Owner, approver và thời hạn quarantine

Mỗi test quarantine cần:

- Owner chịu trách nhiệm điều tra và sửa.
- Approver có quyền chấp nhận thay đổi gate.
- Ngày bắt đầu quarantine.
- Ngày review/expiry.
- Defect hoặc incident liên kết.
- Remediation plan và bước tiếp theo.
- Risk/coverage bị ảnh hưởng.
- Điều kiện đưa test trở lại.

Không để owner là một team chung chung nếu không ai chịu trách nhiệm cụ thể. Nếu owner thay đổi, cập nhật record. Quarantine không có expiry hoặc review date sẽ dễ trở thành trạng thái vĩnh viễn.

Thời hạn cụ thể phải theo policy của tổ chức và mức criticality. Ví dụ, test suite quan trọng có thể được review hàng ngày; test ít rủi ro có thể review theo sprint. Khi hết hạn, yêu cầu quyết định gia hạn có lý do, sửa xong hoặc giữ gate ở trạng thái cảnh báo/blocked theo policy.

## 19. Theo dõi tuổi và số lần gia hạn

Các metric nên có:

- Số test quarantine hiện tại.
- Số test mới được cách ly trong kỳ.
- Số test được phục hồi.
- Tuổi quarantine trung vị và lớn nhất.
- Số lần gia hạn.
- Tỷ lệ attempt pass/fail trong quarantine lane.
- Số test quá hạn review.
- Requirement/criticality bị ảnh hưởng.
- Số defect sản phẩm được phát hiện trong lane không chặn.

Gia hạn lặp lại là dấu hiệu remediation không tiến triển. Mỗi lần gia hạn cần lý do mới, evidence cập nhật và người phê duyệt. Có thể đặt ngưỡng escalations theo policy để test quá hạn được đưa vào release review.

## 20. Quy trình quyết định quarantine

Một workflow có thể áp dụng:

1. Phát hiện failure và giữ nguyên evidence của attempt đầu.
2. Xác minh đúng build, environment và test data.
3. Phân loại sơ bộ: product, test harness, infrastructure, data, dependency hoặc unknown.
4. Tái hiện có kiểm soát và đối chiếu với các test liên quan.
5. Đánh giá criticality và coverage.
6. Chọn phạm vi quarantine nhỏ nhất nếu đủ điều kiện.
7. Tạo record có owner, approver, expiry và remediation plan.
8. Chuyển test sang non-blocking lane nhưng vẫn chạy/quan sát.
9. Cập nhật quality gate và residual risk.
10. Review định kỳ và đưa test trở lại khi đạt exit criteria.

Nếu evidence cho thấy product defect, đi theo defect workflow và giữ gate theo policy. Không dùng quarantine để thay thế triage.

## 21. Ví dụ record quarantine

~~~yaml
quarantine:
  test_id: CASE-UI-042
  suite_id: SUITE-CHECKOUT-E2E
  status: QUARANTINED
  reason_category: TEST_HARNESS
  reason: "Element wait condition relies on fixed sleep"
  defect_id: TEST-1842
  owner: checkout-test-owner
  approver: qa-lead
  created_at: "2026-12-11T05:00:00Z"
  review_by: "2026-12-14"
  expiry: "2026-12-18"
  execution:
    lane: non_blocking_diagnostic
    schedule: nightly
    retain_all_attempts: true
  evidence:
    failing_runs:
      - RUN-2026-041
      - RUN-2026-042
    passing_runs:
      - RUN-2026-043
    environment: staging-chrome
    build: app-build-4.8.2
    failure_signature: ELEMENT_NOT_INTERACTABLE
  impact:
    requirement_ids:
      - REQ-CHECKOUT-12
    criticality: HIGH
    coverage_gap: "Checkout keyboard interaction lacks equivalent blocking E2E"
  mitigation:
    action: "Run component-level checkout validation in blocking lane"
  exit_criteria:
    - "Replace fixed sleep with state-based wait"
    - "Pass repeated runs on supported runner pool"
    - "Review evidence and remove quarantine tag"
~~~

Đây là ví dụ minh họa. Các field, enum và ngày thực tế cần theo schema và policy của tổ chức. Không đưa secret hoặc dữ liệu cá nhân vào record.

## 22. Ví dụ quyết định: test UI không ổn định

Một UI test thỉnh thoảng fail với `ELEMENT_NOT_INTERACTABLE`.

Điều tra cho thấy:

- Test dùng sleep cố định.
- Element xuất hiện trước khi animation hoàn tất.
- Chạy riêng thường pass, chạy song song dễ fail.
- Không có evidence cho thấy user flow sản phẩm bị lỗi.
- Một component test độc lập vẫn kiểm tra logic nghiệp vụ.

Có thể cách ly riêng UI test này trong thời gian thay fixed sleep bằng wait theo trạng thái element. Test vẫn chạy nightly non-blocking và lưu mọi attempt. Blocking gate giữ component test và các E2E critical khác. Khi sửa xong, chạy lại trên runner pool hỗ trợ, kiểm tra cả parallel execution và đưa test trở lại gate.

Nếu điều tra phát hiện người dùng thật cũng không thể tương tác với element trong điều kiện tương tự, đó là product defect và không được loại bỏ như test harness issue.

## 23. Ví dụ quyết định: test API fail do dependency ngoài

Một contract test gọi sandbox của payment provider. Sandbox trả 503 trong một khoảng thời gian và nhiều test cùng thất bại.

Bằng chứng nên có:

- Incident ID hoặc thông báo/provider status có timestamp.
- Các test dùng chung sandbox có failure pattern tương tự.
- Request ID và response đã sanitize.
- Build và environment không thay đổi.
- Kết quả khi sandbox phục hồi.
- Test contract local hoặc stub có thể tiếp tục kiểm tra mapping nội bộ.

Có thể cách ly phần kiểm tra availability của sandbox khỏi blocking gate trong incident, nhưng vẫn giữ contract test nội bộ. Khi provider phục hồi, chạy lại test end-to-end và đóng quarantine. Không suy ra payment integration an toàn chỉ từ test stub PASS.

## 24. Ví dụ không được quarantine: defect sản phẩm có thể tái hiện

Một test authorization luôn cho thấy user của tenant A đọc được record thuộc tenant B sau bản sửa.

Đây là vi phạm security boundary có thể tái hiện. Không cách ly test để pipeline xanh. Cần:

- Giữ gate theo security/release policy.
- Tạo hoặc cập nhật defect có severity phù hợp.
- Lưu evidence đã sanitize.
- Xác minh scope và affected tenant/resource.
- Chạy confirmation sau fix.
- Chạy regression cho role, object-level permission và tenant boundary.

Ngay cả khi test chỉ fail trên một môi trường, vẫn cần xác minh liệu cấu hình môi trường có làm lộ defect thực tế hay không trước khi quyết định.

## 25. Đưa test trở lại blocking gate

Test chỉ nên được phục hồi khi:

- Nguyên nhân quarantine đã được xử lý hoặc có bằng chứng rằng điều kiện gây lỗi không còn.
- Test chạy trên đúng build/environment được hỗ trợ.
- Precondition và fixture được cô lập.
- Assertion/oracle vẫn đúng với requirement hiện tại.
- Kết quả lặp lại ổn định theo tiêu chí của policy.
- Đã kiểm tra trên runner, shard hoặc browser liên quan.
- Không còn failure chưa giải thích.
- Evidence sau sửa được lưu.
- Owner/reviewer xác nhận.
- Quarantine record được đóng và tag/manifest được cập nhật.

Một lần PASS sau khi sửa chưa đủ với test từng flaky. Số lần chạy và phạm vi môi trường cần dựa trên criticality, rủi ro và policy; không dùng một con số cố định cho mọi suite.

## 26. Xử lý khi test vẫn fail trong quarantine lane

Quarantine lane không phải nơi bỏ qua failure. Khi test tiếp tục fail:

- Ghi attempt và failure signature mới.
- Kiểm tra root cause hypothesis có còn phù hợp.
- Xem failure có chuyển từ test harness sang product behavior không.
- Cập nhật owner/defect và remediation plan.
- Đánh giá lại risk và biện pháp bù đắp.
- Gia hạn chỉ khi có lý do, evidence và approval.
- Escalate nếu quá hạn hoặc test bảo vệ requirement critical.

Nếu failure cho thấy defect sản phẩm, tạo defect phù hợp và đánh giá lại gate ngay. Không chờ hết hạn quarantine mới xử lý.

## 27. Cách triển khai quarantine trong test framework

Có thể dùng tag hoặc metadata để phân loại, ví dụ JUnit 5:

~~~java
@Tag("quarantined")
@Test
void checkoutButtonBecomesAvailableAfterLoading() {
    // Test vẫn được thực thi ở diagnostic lane.
}
~~~

Pipeline có thể chạy các tag theo lane riêng:

~~~text
Blocking lane:
  include normal tests
  exclude quarantined tests

Diagnostic lane:
  include quarantined tests
  retain reports and all attempts
~~~

Đây là mô hình khái niệm. Cú pháp filter cụ thể phụ thuộc JUnit Platform, Maven Surefire/Failsafe, Gradle hoặc CI provider. Cần bảo đảm filter không vô tình loại test khỏi mọi lane. Có thể dùng manifest trung tâm thay annotation nếu cần owner, expiry và evidence metadata.

## 28. Quản lý manifest quarantine

Một manifest tập trung giúp kiểm soát expiry và owner:

~~~yaml
quarantined_tests:
  - test_id: CASE-UI-042
    suite: SUITE-CHECKOUT-E2E
    owner: checkout-test-owner
    reason_category: TEST_HARNESS
    defect: TEST-1842
    created_at: "2026-12-11"
    review_by: "2026-12-14"
    expires_at: "2026-12-18"
    lane: nightly_non_blocking

  - test_id: CASE-API-109
    suite: SUITE-PAYMENT-CONTRACT
    owner: payment-test-owner
    reason_category: EXTERNAL_DEPENDENCY
    incident: INC-502
    created_at: "2026-12-11"
    review_by: "2026-12-12"
    expires_at: "2026-12-13"
    lane: scheduled_diagnostic
~~~

Pipeline nên kiểm tra manifest trước khi chạy:

- Test ID có tồn tại không?
- Owner và reason có hợp lệ không?
- Expiry đã quá hạn chưa?
- Có defect/incident reference không?
- Test có lane thực thi không?
- Có trùng lặp hoặc entry không còn dùng không?

Entry quá hạn cần tạo cảnh báo hoặc làm gate cần review theo policy. Không âm thầm bỏ qua entry lỗi.

## 29. Ngăn quarantine trở thành nơi che giấu chất lượng

Một số anti-pattern cần tránh:

- Gắn tag quarantine ngay sau lần fail đầu tiên mà không triage.
- Quarantine toàn suite vì một test.
- Không giữ test chạy ở lane khác.
- Không có owner hoặc expiry.
- Gia hạn tự động mà không review evidence.
- Chỉ báo số test PASS, không báo số test quarantine.
- Không ghi requirement/coverage bị ảnh hưởng.
- Dùng retry để biến failure thành PASS.
- Đóng defect khi test còn bị cách ly.
- Coi quarantine lâu ngày là trạng thái bình thường.

Quarantine phải là một quyết định có thể kiểm tra lại. Dashboard và release report cần làm rõ test nào bị cách ly, vì sao, từ khi nào và ai chấp nhận risk.

## 30. Quan sát hiệu quả của quarantine

Các chỉ số nên theo dõi:

- Số test quarantine hiện tại.
- Tỷ lệ quarantine trên tổng test trong scope.
- Thời gian trung bình và lớn nhất ở quarantine.
- Số test quá hạn review.
- Số lần gia hạn theo test/owner.
- Tỷ lệ PASS/FAIL của diagnostic lane.
- Số test được phục hồi mỗi kỳ.
- Số failure được phân loại lại thành product defect.
- Requirement critical đang thiếu blocking coverage.
- Tỷ lệ pipeline gate có `PASS_WITH_QUARANTINE`.

Không đặt mục tiêu giảm số test quarantine bằng cách xóa test. Mục tiêu là giảm thời gian test ở trạng thái không đáng tin, phục hồi coverage và giảm nguyên nhân gây flaky/infrastructure failure.

## 31. Security và integrity của evidence quarantine

Evidence có thể chứa token, cookie, dữ liệu cá nhân hoặc payload khách hàng. Trước khi gắn vào ticket hoặc dashboard:

- Redact secret và PII.
- Dùng request ID/trace ID đã được phép chia sẻ.
- Giữ raw evidence trong vùng hạn chế nếu cần điều tra.
- Liên kết sanitized derivative bằng Evidence ID.
- Ghi build/run/attempt và hash khi cần.
- Hạn chế quyền truy cập theo owner/reviewer.
- Áp dụng retention cho cả raw và sanitized evidence.

Không đưa raw HAR, database dump hoặc screenshot chưa kiểm tra vào ticket có audience rộng. Evidence cần đủ để review nhưng không làm lộ dữ liệu ngoài mục đích.

## 32. Quy trình review định kỳ

Trong mỗi kỳ review, owner và approver cần xem:

1. Test còn tồn tại và còn thuộc scope không?
2. Root cause đã rõ hơn chưa?
3. Defect/incident liên quan đang ở trạng thái nào?
4. Test có còn chạy trong diagnostic lane không?
5. Tỷ lệ failure thay đổi thế nào?
6. Coverage gap còn được chấp nhận không?
7. Có biện pháp bù đắp mới không?
8. Có thể đưa test trở lại gate chưa?
9. Nếu gia hạn, lý do và thời hạn mới là gì?
10. Có cần escalate hoặc block release không?

Ghi kết quả review trong record hoặc defect tool. Không chỉ thay ngày expiry mà không ghi quyết định.

## 33. Checklist quyết định và quản lý quarantine

~~~markdown
# Test quarantine checklist

## Triage before quarantine
- [ ] Đã giữ evidence của attempt đầu tiên
- [ ] Đã xác minh build, environment và test data
- [ ] Đã phân loại product/test/infra/data/dependency/unknown
- [ ] Đã kiểm tra khả năng tái hiện riêng và trong suite
- [ ] Không dùng quarantine để che product defect

## Decision and approval
- [ ] Phạm vi quarantine nhỏ nhất đã được chọn
- [ ] Criticality và coverage gap đã được đánh giá
- [ ] Có mitigation hoặc residual risk được chấp nhận
- [ ] Có owner và approver
- [ ] Có defect/incident reference
- [ ] Có created date, review date và expiry

## Execution and monitoring
- [ ] Test vẫn chạy trong non-blocking/diagnostic lane nếu có thể
- [ ] Mọi attempt được lưu, kể cả retry failure
- [ ] Dashboard phân biệt quarantined với skipped/disabled
- [ ] Quality gate công khai PASS_WITH_QUARANTINE hoặc trạng thái tương đương
- [ ] Evidence được sanitize và có access control
- [ ] Expiry và escalation được tự động kiểm tra

## Return to gate
- [ ] Root cause đã được xử lý hoặc điều kiện đã được xác minh
- [ ] Oracle/precondition vẫn đúng
- [ ] Test ổn định theo tiêu chí policy
- [ ] Runner/browser/shard liên quan đã được kiểm tra
- [ ] Owner/reviewer phê duyệt phục hồi
- [ ] Quarantine record/tag/manifest đã được đóng
~~~

Checklist cần điều chỉnh theo mức criticality, CI provider và defect workflow của tổ chức. Các mục không áp dụng cần ghi lý do.

## 34. Nguyên tắc kết luận

Tạm cách ly test khi có bằng chứng rằng kết quả của test hiện không đủ tin cậy để làm điều kiện chặn pipeline, và việc tách tạm thời có owner, thời hạn, giám sát cùng biện pháp kiểm soát rủi ro. Không cách ly một test chỉ vì nó đang phát hiện defect sản phẩm hoặc làm gate thất bại.

Một quyết định hợp lệ phải nêu rõ test nào bị cách ly, lý do và mức độ chắc chắn, evidence của các lần chạy, build/môi trường/dữ liệu, requirement bị ảnh hưởng, coverage gap, biện pháp bù đắp, owner, approver và ngày review/expiry. Test nên tiếp tục chạy trong diagnostic lane và mọi attempt phải được lưu.

Quality gate phải công khai phần coverage bị giảm. Test chỉ trở lại blocking lane khi nguyên nhân đã được xử lý, oracle và precondition còn đúng, kết quả ổn định theo policy và evidence được review. Chuỗi quản lý nên duy trì từ **failure evidence → triage/classification → quarantine decision → owner/expiry → diagnostic execution → risk/coverage reporting → remediation → requalification → return to gate**. Nhờ vậy quarantine là biện pháp tạm thời có kiểm soát, không trở thành nơi che giấu chất lượng.


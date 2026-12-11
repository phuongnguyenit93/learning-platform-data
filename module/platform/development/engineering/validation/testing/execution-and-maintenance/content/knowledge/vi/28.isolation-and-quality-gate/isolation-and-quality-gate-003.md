# Tách kết quả cách ly khỏi bộ test chặn phát hành

Một test không ổn định có thể làm pipeline thất bại dù thay đổi sản phẩm không phải nguyên nhân. Nếu nhóm lập tức loại test đó khỏi mọi hoạt động kiểm thử, rủi ro lại chuyển sang hướng khác: một regression thật có thể bị bỏ qua và nhóm mất tín hiệu về chất lượng suite. Cách xử lý phù hợp là quản lý test được cách ly (quarantine) trong một luồng riêng, tiếp tục thực thi và điều tra chúng, đồng thời xác định rõ test nào thuộc bộ chặn phát hành (release-blocking suite).

Điều quan trọng là tách **trạng thái quản lý của test**, **kết quả mỗi lần thực thi** và **quyết định quality gate**. Một test ở trạng thái quarantined vẫn có thể Pass, Fail, Timeout hoặc không chạy được. Kết quả đó phải được lưu và báo cáo riêng; nó không được tính như Pass, không được xóa khỏi lịch sử và cũng không tự động làm xanh bộ test chặn phát hành. Release gate được đánh giá dựa trên tập test bắt buộc cùng các điều kiện release đã công bố, còn quarantine lane cung cấp tín hiệu về flakiness, defect và sức khỏe của test suite.

Bài viết trình bày cách thiết kế hai luồng, tiêu chí đưa test vào và ra khỏi quarantine, cách giữ nguyên bằng chứng, tổ chức CI/CD, báo cáo, ownership, thời hạn cách ly và quy tắc xử lý khi một test quarantined phát hiện rủi ro nghiêm trọng.

## 1. Vì sao cần tách quarantine khỏi release gate?

Release-blocking suite có nhiệm vụ đưa ra tín hiệu đáng tin cậy về việc thay đổi có đáp ứng các điều kiện phát hành hay không. Mỗi test trong suite này cần có kết quả đủ ổn định, assertion có giá trị và môi trường thực thi được kiểm soát.

Một số test có thể tạm thời không đáp ứng điều kiện đó vì:

- Timing hoặc race khiến kết quả thay đổi giữa các lần chạy.
- Fixture hoặc dữ liệu dùng chung gây xung đột.
- Dependency bên ngoài không ổn định.
- Runner, browser hoặc môi trường có vấn đề.
- Test harness, synchronization hoặc cleanup bị lỗi.
- Defect sản phẩm chỉ xuất hiện trong một số điều kiện và cần điều tra thêm.

Nếu các test này vẫn nằm trong gate chính, chúng có thể tạo false failure và làm nhóm mất niềm tin vào pipeline. Nếu disable hoàn toàn, nhóm mất khả năng phát hiện regression ở đúng vùng behavior đó.

Quarantine tạo một luồng theo dõi riêng: test tiếp tục chạy với chính sách thực thi phù hợp, kết quả được lưu riêng và có owner xử lý. Bộ gate chính giữ các test đã được xác nhận là đủ tin cậy để quyết định release.

### 1.1. Mục tiêu của quarantine

- Giảm false failure trong release gate.
- Tiếp tục quan sát behavior mà test đang kiểm tra.
- Bảo toàn lịch sử Pass/Fail và bằng chứng.
- Tạo thời hạn và trách nhiệm sửa test hoặc sản phẩm.
- Theo dõi khi nào test đủ ổn định để quay lại gate.
- Giữ minh bạch về coverage và rủi ro còn lại.

### 1.2. Quarantine không phải là xóa test

Một test bị cách ly vẫn là một phần của tài sản kiểm thử. Nó cần có ID, owner, lý do, issue liên quan, ngày bắt đầu, ngày review và điều kiện quay lại. Test không nên biến mất khỏi inventory hoặc báo cáo chỉ vì nó không còn chặn phát hành.

### 1.3. Quarantine không phải là kết luận lỗi test

Một test flaky có thể đang phát hiện race condition hoặc defect thật trong sản phẩm. Quarantine mô tả cách quản lý kết quả trong giai đoạn điều tra; nó không kết luận root cause thuộc test hay infrastructure.

## 2. Phân biệt test state, execution outcome và gate decision

Ba khái niệm này phải được lưu độc lập. Nếu gộp chúng thành một trạng thái, báo cáo sẽ dễ diễn giải sai.

| Chiều thông tin | Câu hỏi | Ví dụ |
|---|---|---|
| Test management state | Test thuộc luồng nào? | ACTIVE, QUARANTINED, DISABLED, RETIRED. |
| Execution outcome | Lần chạy này kết thúc thế nào? | PASSED, FAILED, TIMEOUT, SKIPPED, NOT_RUN. |
| Gate decision | Run có đáp ứng policy phát hành không? | PASS, FAIL, BLOCKED, INCOMPLETE. |

Ví dụ, một test có management state QUARANTINED nhưng execution outcome PASSED ở attempt này. Điều đó không tự động đưa test về ACTIVE. Ngược lại, test ACTIVE có thể Fail và làm release gate thất bại.

### 2.1. Trạng thái test không thay đổi theo từng lần chạy

QUARANTINED là trạng thái quản lý có hiệu lực trong một khoảng thời gian. Nó chỉ thay đổi khi có quyết định review và cập nhật policy. Một lần Pass không đủ để tự chuyển test trở lại release gate.

### 2.2. Outcome phải giữ nguyên từng attempt

Nếu test Fail lần đầu và Pass ở lần retry, lưu cả hai attempt. Có thể tổng hợp thành FLAKY_PASSED hoặc PASSED_AFTER_RETRY theo taxonomy, nhưng không ghi đè failure đầu tiên.

### 2.3. Gate chỉ đánh giá tập được policy xác định

Gate chính đánh giá release-blocking suite cùng các điều kiện toàn cục như environment health, mandatory artifact và security policy. Quarantine report là một nguồn thông tin riêng để đánh giá rủi ro, không phải một kết quả Pass thay thế cho gate.

## 3. Thiết kế hai luồng kiểm thử

Tách hai luồng ở mức selection, execution, reporting và gate evaluation. Cả hai vẫn dùng chung test identity, run metadata và evidence store để có thể truy vết.

### 3.1. Release-blocking lane

Luồng này gồm:

- Mandatory smoke và critical workflow tests.
- Test đang ACTIVE và được policy yêu cầu.
- Contract, integration, security và regression tests bắt buộc theo policy.
- Regression tests đã được xác minh sau khi sửa defect.
- Test theo target configuration nằm trong support matrix.

Failure của test trong lane này được đánh giá theo release gate policy. Một failure hợp lệ có thể chặn phát hành.

### 3.2. Quarantine lane

Luồng này gồm test có trạng thái QUARANTINED. Chúng vẫn được thực thi trong job riêng hoặc stage riêng, có timeout, retry và resource policy được kiểm soát.

Quarantine lane cần:

- Chạy đủ các test đã được lên lịch.
- Ghi outcome của từng attempt.
- Lưu log, trace, screenshot và environment metadata.
- Theo dõi failure signature và first-attempt failure rate.
- Xuất report riêng có owner và issue.
- Không gộp kết quả thành Pass của release-blocking suite.

### 3.3. Hai lane có thể chạy song song

Có thể chạy quarantine lane cùng pipeline hoặc theo lịch riêng. Nếu chạy song song, cần resource isolation để quarantine test không chiếm hết database, browser hoặc worker capacity của gate chính.

Nếu quarantine lane bị lỗi hạ tầng, ghi trạng thái lane là BLOCKED/INCOMPLETE. Không chuyển test thành Pass hoặc xóa chúng khỏi báo cáo.

### 3.4. Không để quarantine lane làm nhiễu gate chính

Dùng test tag, manifest hoặc suite membership rõ ràng. Không dựa vào tên test, package hoặc regex mơ hồ để phân luồng. Mỗi execution unit phải có một policy state tại thời điểm lập kế hoạch.

## 4. Xác định test nào đủ điều kiện vào quarantine

Quarantine nên là quyết định có căn cứ, không phải thao tác mặc định khi một test làm pipeline đỏ.

### 4.1. Các điều kiện thường gặp

- Test có failure không ổn định trên cùng commit, input và environment được kiểm soát.
- Có evidence cho thấy test phụ thuộc timing, thứ tự hoặc shared state.
- Dependency test hoặc môi trường ngoài quyền kiểm soát không ổn định.
- Test harness có defect đã xác định và cần thời gian sửa.
- Test có thể tạo false failure lặp lại và đang ảnh hưởng nghiêm trọng đến khả năng sử dụng release gate.
- Có issue theo dõi, owner và kế hoạch khắc phục.

### 4.2. Không quarantine chỉ vì test Fail một lần

Một failure ổn định có thể là product defect. Trước khi cách ly, cần kiểm tra precondition, expected/actual, fixture, environment và evidence. Nếu sản phẩm vi phạm requirement trong điều kiện hợp lệ, tạo defect và giữ test trong gate nếu nó là test bắt buộc và đáng tin cậy.

### 4.3. Không dùng quarantine để né release policy

Không đưa test vào quarantine chỉ vì:

- Test phát hiện regression nghiêm trọng.
- Team muốn đạt release deadline.
- Test mất nhiều thời gian nhưng vẫn ổn định.
- Failure chưa có owner.
- Không muốn xử lý security hoặc data integrity issue.
- Test bắt buộc chưa có replacement.

Nếu cần ngoại lệ release, phải có risk acceptance theo quy trình phê duyệt; quarantine tự nó không phải là waiver.

### 4.4. Xác minh phạm vi ảnh hưởng trước khi chuyển

Xác định test đang bảo vệ requirement nào, workflow nào và có test khác thay thế coverage đó hay không. Nếu đây là test duy nhất bảo vệ một behavior critical, chuyển nó khỏi gate có thể làm mất kiểm soát phát hành. Cần bổ sung blocking test ổn định hoặc áp dụng gate khác bảo vệ cùng invariant.

## 5. Quy trình quarantine có kiểm soát

Một quy trình thống nhất giúp quyết định cách ly có thể review và audit.

1. Ghi nhận failure cùng run, test, attempt và evidence.
2. Xác minh test có thể tái hiện và phân loại sơ bộ nguyên nhân.
3. Xác định requirement/behavior mà test bảo vệ.
4. Đánh giá test có thuộc mandatory release gate hay không.
5. Kiểm tra có test thay thế đủ tin cậy hay không.
6. Tạo defect/maintenance issue và chỉ định owner.
7. Ghi lý do, ngày bắt đầu, thời hạn review và điều kiện quay lại.
8. Chuyển test sang QUARANTINED trong manifest/policy.
9. Đưa test vào quarantine lane và xác nhận nó vẫn được thực thi.
10. Theo dõi kết quả, cập nhật issue và review định kỳ.

### 5.1. Quyết định cần có người chịu trách nhiệm

Người đề xuất quarantine cung cấp evidence và phạm vi. Test owner hoặc test platform owner đánh giá nguyên nhân và kế hoạch sửa. Release owner/security owner tham gia khi test bảo vệ requirement critical hoặc có rủi ro compliance.

### 5.2. Ghi lại thay đổi trạng thái

Lưu actor, timestamp, lý do, issue ID, policy revision và trạng thái trước/sau. Không sửa tag thủ công mà không lưu audit trail.

### 5.3. Quarantine khẩn cấp

Nếu test gây false blocker diện rộng, có thể áp dụng quarantine khẩn cấp theo policy. Cần ghi approver, thời hạn ngắn, risk assessment và kế hoạch review ngay sau đó. Không để emergency exception trở thành trạng thái vĩnh viễn.

## 6. Metadata bắt buộc cho một quarantine entry

Mỗi test được cách ly cần có record đủ để quản lý vòng đời.

| Field | Ý nghĩa |
|---|---|
| testId | Identity ổn định của test hoặc execution family. |
| owner | Người/nhóm chịu trách nhiệm khắc phục. |
| reasonCode | Flaky, test-harness, environment, dependency hoặc nguyên nhân đang điều tra. |
| issueId | Defect hoặc maintenance ticket. |
| quarantinedAt | Thời điểm bắt đầu cách ly. |
| reviewAt | Ngày phải review lại. |
| expiresAt | Thời điểm trạng thái hết hiệu lực nếu policy dùng expiry. |
| affectedRequirement | Behavior hoặc invariant test đang bảo vệ. |
| replacementTest | Test thay thế nếu có. |
| entryPolicyVersion | Phiên bản policy tạo quarantine. |
| approval | Người/phạm vi phê duyệt khi cần. |

Không nên chỉ ghi một nhãn quarantine=true. Thiếu owner, issue hoặc thời hạn sẽ khiến test bị bỏ quên.

### 6.1. Reason code có cấu trúc

Dùng reason code ổn định để thống kê, ví dụ:

- FLAKY_TIMING.
- SHARED_STATE.
- TEST_HARNESS_DEFECT.
- EXTERNAL_DEPENDENCY.
- ENVIRONMENT_UNSTABLE.
- DATA_ISOLATION.
- INVESTIGATION_PENDING.

Reason code mô tả tình trạng quản lý hiện tại; root cause vẫn có thể thay đổi khi điều tra tiến triển.

### 6.2. Ví dụ record

~~~yaml
testId: checkout.payment.submit
state: QUARANTINED
reasonCode: FLAKY_TIMING
owner: checkout-test-team
issueId: QA-1842
quarantinedAt: 2026-12-10
reviewAt: 2026-12-17
expiresAt: 2026-12-24
affectedRequirement: payment-submit-once
replacementTest: checkout.payment.api-contract
policyVersion: 3
~~~

Đây là ví dụ minh họa. Schema thật cần tuân theo công cụ quản lý test của tổ chức; ngày và owner phải lấy từ issue thực tế.

## 7. Chính sách thực thi trong quarantine lane

Mục tiêu là tiếp tục thu thập tín hiệu có ích mà không để một test không ổn định làm sai quyết định của gate chính.

### 7.1. Chọn lịch chạy

Tùy thời gian và mức độ rủi ro, quarantine tests có thể chạy:

- Mỗi pull request nhưng không chặn merge.
- Sau khi release-blocking lane hoàn tất.
- Theo lịch nightly.
- Khi component hoặc dependency liên quan thay đổi.
- Khi owner yêu cầu điều tra.

Test critical hoặc có dấu hiệu product defect nên được chạy thường xuyên hơn test chỉ có vấn đề về report hoặc UI selector.

### 7.2. Giới hạn retry

Retry có thể giúp đo flakiness nhưng không nên vô hạn. Đặt số attempt, timeout tổng và resource budget. Lưu từng attempt và outcome; không chỉ ghi kết quả cuối.

Nếu retry làm thay đổi state hoặc gây side effect, dùng fixture namespace riêng và idempotency để tránh attempt chồng lấn.

### 7.3. Giữ nguyên điều kiện tái hiện

Ghi commit, build, runner image, browser/runtime, seed, fixture version và concurrency. Khi so sánh giữa các lần chạy, biết được yếu tố nào đã thay đổi.

### 7.4. Không để quarantine lane gây ảnh hưởng suite chính

Cân nhắc worker pool, database namespace, browser capacity, rate limit và external test account riêng. Nếu test quarantine cần môi trường không ổn định hoặc tài nguyên đặc biệt, đưa vào isolated environment phù hợp.

### 7.5. Chạy test bị quarantine không đồng nghĩa với chấp nhận rủi ro

Kết quả quarantine giúp biết test đang Pass/Fail, nhưng quyết định release phải dựa trên requirement coverage, defect severity và policy. Nếu quarantine test phát hiện product defect nghiêm trọng, cần escalation theo quy trình.

## 8. Tách báo cáo và thống kê của hai lane

Dashboard phải cho thấy cả hai luồng để người đọc không hiểu nhầm release gate xanh đồng nghĩa toàn bộ suite đều xanh.

### 8.1. Báo cáo release-blocking lane

Hiển thị:

- Expected và executed test count.
- Pass, fail, skipped, blocked và missing result.
- Mandatory suite completion.
- Gate decision.
- Failure và evidence của test chặn phát hành.
- Commit/build/environment/manifest identity.

### 8.2. Báo cáo quarantine lane

Hiển thị:

- Số test đang quarantined.
- Kết quả từng test và từng attempt.
- First-attempt failure rate.
- Pass-after-retry rate.
- Failure signature và xu hướng.
- Owner, issue, review date và expiry.
- Test chưa chạy hoặc artifact bị thiếu.
- Test có dấu hiệu ổn định trở lại.

### 8.3. Báo cáo tổng quan

Có thể có một dashboard tổng hợp nhưng phải tách các vùng dữ liệu. Ví dụ:

| Chỉ số | Release-blocking | Quarantine |
|---|---:|---:|
| Expected tests | 240 | 12 |
| Passed | 236 | 7 |
| Failed | 2 | 4 |
| Skipped/blocked | 2 | 1 |
| Gate effect | Có | Không trực tiếp |
| Follow-up | Release triage | Owner/expiry review |

Các số liệu chỉ là ví dụ. Không cộng hai cột thành một tỷ lệ Pass duy nhất vì chúng có chính sách và ý nghĩa khác nhau.

### 8.4. Không che số lượng quarantine

Dashboard cần hiển thị số test bị cách ly và xu hướng tăng/giảm. Nếu chỉ hiện kết quả release gate, tổ chức có thể mất dần chất lượng suite mà vẫn thấy pipeline xanh.

### 8.5. Báo cáo missing result riêng

Test đã được lên lịch nhưng không có outcome phải là NOT_RUN, LOST hoặc INCOMPLETE. Không đưa chúng vào số Pass của bất kỳ lane nào.

## 9. Quy tắc đánh giá release gate

Release gate cần có policy rõ ràng về tập test chặn phát hành và các điều kiện toàn cục.

### 9.1. Tập blocking

Tập blocking thường là hợp của:

- Mandatory tests.
- Test ACTIVE được policy yêu cầu.
- Contract/security/migration/compatibility gates bắt buộc.
- Regression tests cần thiết theo change risk.
- Test thay thế cho behavior mà một quarantine test critical không còn bảo vệ.

Quarantine tests được theo dõi riêng và không tự động thuộc tập blocking.

### 9.2. Điều kiện gate pass

Gate chỉ Pass khi mọi test bắt buộc đã có outcome được chấp nhận, không có blocking failure và các điều kiện toàn cục như artifact, environment, security và approval đều đạt.

Không coi skipped hoặc missing là Pass. Nếu test mandatory bị skip hoặc run chưa hoàn tất, gate có thể là BLOCKED/INCOMPLETE.

### 9.3. Quarantine không thể vô hiệu hóa escalation

Nếu quarantine lane phát hiện một defect được xác nhận có impact nghiêm trọng, release policy có thể yêu cầu block hoặc risk review. Ví dụ test security cách ly vì flaky nhưng lần chạy hiện tại phát hiện unauthorized access có bằng chứng đáng tin cậy; phải escalation ngay.

Quyết định này dựa trên defect/risk policy, không phải vì mọi failure của quarantine lane đều tự động làm gate đỏ.

### 9.4. Risk acceptance có thời hạn

Nếu behavior critical chưa có test thay thế, release owner có thể phải phê duyệt risk acceptance theo quy trình. Record cần ghi phạm vi, rủi ro, mitigation, approver, expiry và kế hoạch bổ sung coverage. Quarantine không tự tạo quyền miễn trừ.

### 9.5. Không tính quarantine là coverage đã đạt

Trong coverage report, ghi riêng behavior chỉ được bảo vệ bởi test quarantined. Nếu chưa có replacement, đánh dấu coverage gap hoặc risk accepted; không cộng nó vào verified blocking coverage.

## 10. Tiêu chí đưa test trở lại release-blocking suite

Test chỉ nên rời quarantine khi có bằng chứng rằng nguyên nhân đã được xử lý và test đủ ổn định.

### 10.1. Điều kiện kỹ thuật

- Root cause đã được xác định hoặc nguyên nhân không ổn định đã được khắc phục.
- Assertion kiểm tra đúng requirement.
- Test data và fixture deterministic, có namespace phù hợp.
- Synchronization dùng condition/deadline thay vì timing tùy tiện.
- Cleanup và isolation hoạt động trong suite và khi chạy song song.
- Environment dependency có readiness và timeout rõ.
- Artifact và report được thu thập đầy đủ.

### 10.2. Chạy thử ổn định

Định nghĩa trước số lần chạy và môi trường cần kiểm tra. Ví dụ policy có thể yêu cầu một số lượt liên tiếp trên nhiều worker hoặc nightly run trong một khoảng thời gian. Ngưỡng cụ thể phụ thuộc criticality và lịch sử test; không có một số lần phù hợp cho mọi test.

Cần xem first-attempt outcome, không chỉ kết quả sau retry.

### 10.3. Kiểm tra trong điều kiện từng gây lỗi

Nếu test từng fail khi chạy parallel, phải kiểm tra parallel. Nếu từng fail trên browser cụ thể, cần chạy đúng browser/version được hỗ trợ. Một lần Pass trên local không chứng minh đã xử lý được điều kiện gây flakiness.

### 10.4. Review và cập nhật policy

Owner đề xuất re-entry, reviewer xác minh evidence, rồi cập nhật test state và manifest revision. Lưu ngày quay lại, build, run IDs và người phê duyệt.

### 10.5. Theo dõi sau khi quay lại

Sau re-entry, tiếp tục theo dõi failure rate trong release-blocking lane. Nếu test tái phát flakiness, mở issue mới hoặc re-quarantine theo policy, giữ lịch sử trước và sau lần thay đổi.

## 11. Quản lý thời hạn và tránh quarantine vĩnh viễn

Quarantine không có expiry hoặc review date thường trở thành nơi cất test lỗi.

### 11.1. Review date và expiry

Mỗi entry cần có ngày review. Expiry có thể yêu cầu test được re-enter, gia hạn có phê duyệt hoặc chuyển sang trạng thái retired nếu behavior không còn được hỗ trợ.

Không tự động đưa test trở lại gate chỉ vì đến expiry; cần xác minh ổn định. Nếu chưa sửa, trạng thái phải được review và rủi ro được ghi nhận.

### 11.2. Gia hạn cần lý do

Gia hạn phải có owner, issue progress, nguyên nhân chậm, risk impact, approver và ngày review mới. Không gia hạn vô hạn mà không có thay đổi hoặc quyết định.

### 11.3. Escalation khi quá hạn

Nếu entry quá hạn:

- Thông báo owner và test platform owner.
- Đưa vào quality review.
- Đánh giá coverage gap và release risk.
- Yêu cầu kế hoạch sửa hoặc replacement test.
- Escalate nếu test bảo vệ behavior critical.

### 11.4. Retire khi test không còn phù hợp

Nếu requirement đã bị loại bỏ hoặc scenario không còn được hỗ trợ, retire test theo thay đổi policy và giữ lịch sử. Không dùng quarantine như trạng thái thay thế cho việc quản lý test lifecycle.

## 12. Xử lý test quarantine phát hiện defect thật

Một test được cách ly có thể tìm ra product defect. Kết quả đó phải được xử lý theo mức độ đáng tin của evidence và mức độ ảnh hưởng.

### 12.1. Xác minh failure

Kiểm tra:

- Input và precondition có hợp lệ không?
- Failure có tái hiện hoặc có trace hỗ trợ không?
- Assertion có đúng requirement không?
- Có lỗi hạ tầng hoặc dữ liệu làm sai kết quả không?
- Attempt khác có cùng failure signature không?

### 12.2. Tạo defect riêng

Nếu behavior vi phạm requirement, tạo product defect và liên kết với quarantine entry. Không ghi đè reason code ban đầu nếu root cause đã thay đổi; lưu history.

### 12.3. Escalation theo severity

Security, data corruption, duplicate financial operation hoặc critical workflow failure cần được đưa vào release risk review ngay. Nếu evidence đáng tin cậy, release policy có thể block dù test nằm trong quarantine lane.

### 12.4. Không bỏ qua failure chỉ vì test đang cách ly

Quarantine làm thay đổi gate membership, không làm giảm giá trị của một failure có bằng chứng. Owner cần xem xét mọi failure mới và phân loại theo cùng quy trình triage như test active.

## 13. Phân biệt quarantine, disable, skip và retry

Các trạng thái này có ý nghĩa khác nhau và phải được thể hiện riêng trong báo cáo.

| Khái niệm | Có thực thi không? | Ý nghĩa |
|---|---|---|
| Quarantined | Có, trong lane riêng theo policy. | Test được theo dõi nhưng không trực tiếp chặn gate chính. |
| Disabled | Không. | Test bị vô hiệu hóa bởi code hoặc config. |
| Skipped | Không hoàn tất execution. | Runner bỏ qua do điều kiện runtime hoặc assumption. |
| Retry | Có attempt tiếp theo. | Thực thi lại cùng execution unit theo retry policy. |
| Rerun | Có run/attempt mới. | Chạy lại theo yêu cầu riêng, cần liên kết run gốc. |
| Retired | Không còn được lên lịch. | Test bị loại khỏi inventory theo lifecycle policy. |

### 13.1. Quarantine không đồng nghĩa disable

Nếu test bị disable, nhóm không còn tín hiệu mới về behavior. Quarantine lane giữ test chạy để tiếp tục quan sát và đo độ ổn định.

### 13.2. Retry không tự thay đổi membership

Một test ACTIVE có thể retry mà vẫn thuộc blocking lane. Một test QUARANTINED có thể retry trong quarantine lane. Retry policy và membership policy là hai cấu hình riêng.

### 13.3. Skip phải có reason

Một test quarantined không chạy vì lane bị block cần được ghi NOT_RUN/BLOCKED. Không được ghi outcome là QUARANTINED vì đó là management state, không phải execution outcome.

## 14. Isolation của dữ liệu và tài nguyên giữa hai lane

Tách báo cáo chưa đủ nếu hai lane vẫn gây ảnh hưởng lẫn nhau khi chạy song song.

### 14.1. Namespace theo run và attempt

Tách database schema/tenant, object prefix, queue, account, file path và browser profile theo run/execution/attempt. Quarantine test không được ghi đè dữ liệu của blocking test.

### 14.2. Tách worker pool khi cần

Nếu quarantine tests có thời gian dài hoặc tiêu thụ nhiều browser/database connections, dùng worker pool riêng hoặc concurrency cap. Release-blocking lane cần capacity dự đoán được.

### 14.3. Shared dependency có thể tạo nhiễu

Hai lane cùng dùng một staging service hoặc external sandbox có thể gây rate limit, queue backlog hoặc data collision. Dùng test tenant riêng, quota riêng hoặc schedule tuần tự cho resource không thể cô lập.

### 14.4. Test độc quyền

Test migration, reset shared schema hoặc thay global configuration cần exclusive lock hoặc environment riêng. Không để test quarantine có quyền reset resource đang được release gate sử dụng.

### 14.5. Quan sát resource contention

Theo dõi CPU, memory, connection pool, queue lag và API rate limit theo lane. Nếu quarantine lane làm gate chính chậm hoặc flaky hơn, điều chỉnh isolation/concurrency.

## 15. Tổ chức CI/CD và selection manifest

CI cần biết rõ test nào thuộc lane nào tại thời điểm lập kế hoạch.

### 15.1. Manifest riêng cho mỗi lane

Manifest cần ghi:

- Run ID và commit/build.
- Test ID và execution ID.
- Management state và policy revision.
- Lane name.
- Target configuration.
- Owner/issue cho quarantined test.
- Expected count.
- Retry/timeout policy.
- Shard/worker assignment.
- Evidence destination.

Không để mỗi worker tự quyết định test có thuộc quarantine hay không bằng cách đọc tag thay đổi giữa run.

### 15.2. Quy trình CI tham khảo

~~~text
Discover test inventory
        |
        v
Load versioned quarantine policy
        |
        v
Build immutable lane manifests
        |
        +-----------------------------+
        |                             |
        v                             v
Release-blocking lane            Quarantine lane
        |                             |
        v                             v
Execute mandatory/active        Execute quarantined tests
        |                             |
        v                             v
Blocking result aggregation     Quarantine result aggregation
        |                             |
        v                             v
Evaluate release gate           Update owner/issues/metrics
        |                             |
        +-------------+---------------+
                      |
                      v
             Publish split reports
~~~

Hai lane có thể chạy song song hoặc tuần tự tùy resource. Gate chính không chờ quarantine lane hoàn tất trừ khi policy có điều kiện escalation cụ thể.

### 15.3. Snapshot policy

Lưu quarantine policy revision vào manifest. Nếu test được re-enter trong lúc run đang chạy, run hiện tại vẫn dùng snapshot ban đầu; thay đổi membership áp dụng cho run tiếp theo.

### 15.4. Reconciliation

Đối chiếu expected, assigned, started, completed, skipped, cancelled và missing cho từng lane. Không gộp kết quả từ hai lane trước khi đã đánh giá policy riêng.

### 15.5. Pipeline failure không được làm mất quarantine report

Nếu release gate Fail sớm, quarantine job vẫn nên chạy hoặc được schedule riêng theo policy. Nếu pipeline bị cancel, ghi lane chưa chạy và tạo follow-up theo lịch.

## 16. Metrics và quality dashboard

Một hệ thống quarantine tốt phải giúp giảm số test bị cách ly theo thời gian và cải thiện độ tin cậy của release gate.

### 16.1. Metrics quarantine

- Tổng số test quarantined.
- Số entry mới trong kỳ.
- Số entry quá hạn.
- Tuổi trung bình và percentile của quarantine.
- Tỷ lệ có owner và issue hợp lệ.
- Tỷ lệ review đúng hạn.
- First-attempt failure rate.
- Pass-after-retry rate.
- Tỷ lệ re-entry thành công.
- Số test được retire theo policy.

### 16.2. Metrics release gate

- Blocking test expected/executed.
- Gate pass/fail/blocked rate.
- Mandatory test completion.
- Failure rate theo component.
- Escaped defect sau release.
- Thời gian feedback và thời gian xử lý failure.
- Số lần waiver/risk acceptance.

### 16.3. Không tối ưu số quarantine bằng cách disable test

Số test quarantined giảm có thể là tín hiệu tốt nếu test được sửa và re-enter. Nhưng nếu test bị disable hoặc xóa, chất lượng không được cải thiện. Theo dõi cả test disabled/retired và coverage gap.

### 16.4. Dashboard phải hiển thị coverage gap

Nếu một requirement chỉ được bảo vệ bởi quarantined test, hiển thị gap hoặc risk accepted. Không để release gate Pass tạo cảm giác toàn bộ behavior đã được kiểm chứng ổn định.

### 16.5. Review theo xu hướng

Trong quality review, xem test quarantine lâu nhất, component có nhiều entry, reason code phổ biến, owner quá hạn và test tái phát sau re-entry. Chuyển metric thành action có owner và deadline.

## 17. Ví dụ vận hành từ quarantine đến re-entry

Giả sử test checkout.payment.submit fail ngẫu nhiên khi chạy parallel. Nó bảo vệ invariant “một lần submit chỉ tạo một payment”.

### 17.1. Triage ban đầu

- Lưu run, attempt, worker, trace và screenshot.
- Chạy riêng và parallel để xác định điều kiện.
- Kiểm tra fixture, payment account và idempotency key.
- Xác minh failure có phải duplicate payment thật hay chỉ UI timeout.

Nếu có duplicate payment được xác nhận, tạo product defect và escalation. Không cách ly để bỏ qua rủi ro này.

### 17.2. Quyết định quarantine

Giả sử điều tra xác định test harness dùng chung browser session và assertion timing không ổn định; một API contract test ổn định khác đang bảo vệ invariant payment submit. Nhóm có thể cách ly UI test với owner, issue, review date và replacement test được liên kết.

UI test vẫn chạy trong quarantine lane và tiếp tục thu video/DOM evidence.

### 17.3. Sửa nguyên nhân

- Tách browser context theo execution.
- Đăng ký observer trước action.
- Chờ điều kiện enabled bằng deadline.
- Cô lập payment fixture theo attempt.
- Cleanup context và dữ liệu sau mỗi execution.

### 17.4. Xác minh re-entry

Chạy test trên cùng browser/runner từng gây lỗi, cả tuần tự và parallel. Đánh giá first-attempt results trong số lượt chạy đã quy định. Reviewer kiểm tra evidence và cập nhật state về ACTIVE.

### 17.5. Theo dõi sau re-entry

Trong các run tiếp theo, theo dõi first-attempt failure và duplicate side effect. Nếu flakiness tái diễn, mở issue mới và xem xét re-quarantine theo policy, giữ lịch sử lần trước.

## 18. Checklist và decision matrix

### 18.1. Khi đề xuất quarantine

- [ ] Có run/test/attempt identity và evidence.
- [ ] Failure đã được triage sơ bộ.
- [ ] Đã xem xét product defect, data và infrastructure.
- [ ] Requirement/behavior mà test bảo vệ được xác định.
- [ ] Đã đánh giá test có phải mandatory gate hay không.
- [ ] Replacement coverage được xác định nếu behavior critical.
- [ ] Có reason code, owner và issue ID.
- [ ] Có quarantinedAt, reviewAt và expiry.
- [ ] Có approver khi policy yêu cầu.
- [ ] Lane và manifest được cập nhật có version.

### 18.2. Decision matrix

| Tình huống | Hành động |
|---|---|
| Test Fail ổn định, evidence cho thấy product behavior vi phạm contract | Giữ hoặc tạo blocking defect theo policy; không quarantine chỉ để xanh gate. |
| Test flaky, root cause thuộc harness, có replacement cho behavior critical | Quarantine có thời hạn, chạy trong lane riêng. |
| Test flaky nhưng là coverage duy nhất cho security/data-critical invariant | Escalate và bổ sung blocking replacement hoặc risk acceptance được duyệt. |
| Test bị disable, không có execution mới | Ghi coverage gap; không coi là quarantine đang được theo dõi. |
| Quarantine test Pass một lần | Giữ trạng thái QUARANTINED cho đến khi đủ điều kiện re-entry. |
| Quarantine test phát hiện defect nghiêm trọng | Tạo defect và escalation theo release risk policy. |
| Entry quá hạn, chưa có owner hoặc issue | Escalate quality review; không gia hạn tự động. |
| Quarantine lane bị hạ tầng chặn | Ghi BLOCKED/INCOMPLETE và lên lịch chạy bù. |

### 18.3. Khi chạy CI

- [ ] Release-blocking và quarantine manifests được tách.
- [ ] Membership dùng policy snapshot.
- [ ] Hai lane có resource isolation phù hợp.
- [ ] Mỗi attempt có outcome và artifact riêng.
- [ ] Retry không ghi đè failure đầu.
- [ ] Missing result được thể hiện rõ.
- [ ] Release gate chỉ dùng tập blocking và điều kiện policy.
- [ ] Quarantine failure nghiêm trọng có escalation path.

### 18.4. Khi review và re-entry

- [ ] Mọi entry có owner và issue còn hiệu lực.
- [ ] Review/expiry không bị quá hạn.
- [ ] Root cause hoặc mitigation đã được xác minh.
- [ ] Test chạy ổn định trong điều kiện từng gây lỗi.
- [ ] First-attempt outcome đạt ngưỡng policy.
- [ ] Replacement coverage được đánh giá.
- [ ] Re-entry có reviewer và policy revision mới.
- [ ] Dashboard cập nhật coverage và lịch sử.

## Kết luận

Tách kết quả quarantine khỏi release-blocking suite giúp pipeline giữ được tín hiệu phát hành ổn định mà vẫn tiếp tục theo dõi những test chưa đáng tin cậy. Cần phân biệt management state, execution outcome và gate decision; test quarantined vẫn phải chạy, giữ lịch sử attempt, evidence, owner, issue và thời hạn review.

Quarantine chỉ là biện pháp quản lý tạm thời. Nó không chứng minh sản phẩm an toàn, không biến failure thành Pass và không thay thế coverage bắt buộc. Khi test bảo vệ behavior critical, cần replacement test hoặc risk acceptance được phê duyệt. Khi nguyên nhân được sửa và test ổn định trong điều kiện từng gây lỗi, đưa test trở lại release gate có kiểm soát. Dashboard tách biệt hai lane, reconciliation đầy đủ và review entry quá hạn giúp nhóm vừa duy trì quyết định release đáng tin cậy vừa cải thiện chất lượng test suite theo thời gian.

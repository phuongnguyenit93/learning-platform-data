# Viết bản tổng kết phần đã kiểm tra, phần chưa chạy và rủi ro còn lại

Bản tổng kết kiểm thử là tài liệu giúp người đọc quyết định có thể tiếp tục phát hành, tích hợp hoặc triển khai hay cần thêm bằng chứng. Một báo cáo đáng tin cậy phải cho biết phạm vi nào đã được kiểm tra, kết quả của từng phần, phần nào chưa chạy hoặc bị gián đoạn, và rủi ro nào vẫn còn sau khi hoàn tất đợt kiểm thử.

Báo cáo chỉ ghi “passed” hoặc “failed” thường không đủ để đưa ra quyết định. Một đợt chạy có thể có nhiều test pass, một số test fail, một nhóm test bị blocked và một số kịch bản quan trọng chưa được chọn chạy. Nếu chỉ hiển thị tỷ lệ pass của những test đã chạy, người đọc có thể hiểu nhầm rằng toàn bộ phạm vi đã được xác minh. Ngược lại, nếu gộp mọi test không có kết quả thành failed, báo cáo sẽ làm sai bản chất của sự cố.

Trong dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, bản tổng kết cần liên kết kế hoạch kiểm thử, execution record, artifact, defect và đánh giá rủi ro. Bài học này trình bày cách lập báo cáo có thể truy vết, cách phân biệt kết quả và trạng thái chưa chạy, cách mô tả rủi ro còn lại và cách đưa ra kết luận có giới hạn theo bằng chứng.

## 1. Mục đích của bản tổng kết kiểm thử

Bản tổng kết trả lời những câu hỏi mà người ra quyết định cần biết:

- Đợt kiểm thử này được thực hiện để xác minh yêu cầu hoặc thay đổi nào?
- Build, commit, cấu hình và môi trường nào đã được kiểm tra?
- Phạm vi nào đã chạy và kết quả ra sao?
- Phạm vi nào chưa chạy, bị chặn, bị hủy hoặc chưa có kết quả cuối?
- Defect nào được phát hiện và mức độ ảnh hưởng của chúng?
- Rủi ro nào vẫn tồn tại, ai sở hữu và cần hành động gì?
- Các tiêu chí exit/entry có đạt không?
- Có đủ bằng chứng để đề xuất tiếp tục, giữ lại hay dừng phát hành không?

Báo cáo là bản tổng hợp có cấu trúc, không phải bản sao toàn bộ log. Log, trace, screenshot và test report chi tiết được lưu thành artifact và liên kết từ báo cáo. Phần tổng kết nêu điều gì đã xảy ra, bằng chứng ở đâu và kết luận nào có thể rút ra.

## 2. Phân biệt test result và execution status

Một test case có kết quả kiểm thử; một job hoặc logical execution có trạng thái vận hành. Hai loại thông tin liên quan nhưng không đồng nghĩa.

| Giá trị | Ý nghĩa | Cách báo cáo |
|---|---|---|
| Passed | Test đã chạy và assertion đạt | Ghi pass cùng bằng chứng |
| Failed | Test đã chạy và có assertion hoặc lỗi chức năng | Ghi failure, phân loại và defect nếu phù hợp |
| Passed after retry | Lần đầu không đạt, một lần chạy sau đạt | Giữ cả hai attempt; không tính như stable pass |
| Flaky candidate | Có kết quả không ổn định nhưng nguyên nhân chưa xác nhận | Ghi lịch sử và trạng thái điều tra |
| Blocked | Không thể bắt đầu hoặc tiếp tục do dependency, quyền, dữ liệu hoặc môi trường | Nêu điều kiện chặn và phạm vi bị ảnh hưởng |
| Not run | Test không được đưa vào thực thi | Nêu lý do lựa chọn hoặc loại trừ |
| Skipped | Framework hoặc điều kiện runtime chủ động bỏ qua test | Ghi điều kiện skip |
| Cancelled | Người vận hành hoặc CI dừng execution | Ghi actor/reason và test nào đã hoàn tất |
| Interrupted | Test đang chạy bị ngắt trước khi có kết quả cuối | Ghi checkpoint và outcome chưa xác định |
| Inconclusive | Bằng chứng không đủ để kết luận pass hoặc fail | Nêu phần chưa thể xác minh |

Không tự gán Passed cho test không có record. Không coi Blocked hoặc Not run là Failed nếu test chưa thực thi. Nếu một test đã chạy một phần rồi bị hủy, ghi trạng thái interrupted và số bước đã hoàn tất thay vì tạo kết quả cuối không có căn cứ.

## 3. Xác định identity của đợt kiểm thử

Mọi báo cáo cần định danh rõ đợt chạy và revision được kiểm tra. Một báo cáo chỉ ghi tên branch hoặc tên build có thể không đủ để tái hiện chính xác.

Thông tin nên có:

- Run ID hoặc execution ID.
- Repository/project và workflow/pipeline.
- Commit SHA hoặc revision bất biến.
- Build number, package version hoặc image digest.
- Test suite revision và phiên bản test data.
- Environment, region, topology và cấu hình liên quan.
- Thời điểm bắt đầu/kết thúc và timezone.
- Runner/worker, concurrency setting và test shard.
- Người hoặc hệ thống yêu cầu chạy và người chịu trách nhiệm báo cáo.

Nếu test chạy trên merge commit, ghi rõ đó là merge revision hay head commit của pull request. Nếu cùng một commit được chạy lại, mỗi run vẫn cần ID riêng để phân biệt bằng chứng và cấu hình.

## 4. Chốt phạm vi dự kiến trước khi chạy

Muốn báo cáo phần đã kiểm tra và chưa chạy chính xác, cần có danh sách phạm vi dự kiến làm mẫu số. Nguồn có thể là test plan, test selection manifest, requirement mapping hoặc pipeline configuration đã được chốt trước execution.

Phạm vi dự kiến nên mô tả:

- Requirement, feature, risk hoặc change request được kiểm tra.
- Test suite, test case, scenario và test data.
- Platform/browser/device/API version nếu có.
- Các cấu hình, role, tenant và điều kiện dữ liệu.
- Loại kiểm thử: unit, integration, contract, system, regression, performance, security hoặc reliability.
- Phần được loại trừ và lý do loại trừ.
- Exit criteria và người phê duyệt ngoại lệ.

Không xây dựng danh sách dự kiến sau khi đã biết kết quả rồi dùng nó làm mẫu số. Việc đó có thể khiến các test bị bỏ qua biến mất khỏi báo cáo. Nếu phạm vi thay đổi giữa đợt chạy, lưu phiên bản kế hoạch trước và sau, cùng lý do thay đổi.

## 5. Mô tả phần đã kiểm tra

Phần đã kiểm tra phải cụ thể đến mức người đọc hiểu được điều gì đã được thực thi. Tránh câu chung như “đã kiểm tra API” nếu không có endpoint, method, role, scenario hoặc điều kiện.

Một mô tả hữu ích gồm:

- Thành phần hoặc luồng nghiệp vụ.
- Test case/scenario ID.
- Điều kiện đầu vào và dữ liệu quan trọng.
- Môi trường và cấu hình thực tế.
- Hành động được thực hiện.
- Expected result và observed result.
- Kết quả cuối của từng test.
- Artifact tham chiếu.

Ví dụ:

~~~text
Phạm vi: API tạo đơn hàng
Revision: commit 8f31a2c, build 4.8.0-rc2
Environment: integration, PostgreSQL 16, broker test cluster
Đã chạy:
- TC-ORDER-001: tạo đơn hợp lệ với customer đang active
- TC-ORDER-004: từ chối đơn khi thiếu địa chỉ giao hàng
- TC-ORDER-011: retry request với cùng idempotency key
Kết quả:
- 3 test hoàn tất, 2 passed, 1 failed
Bằng chứng:
- run-18420/order-api/attempt-1/test-report.xml
- run-18420/order-api/attempt-1/application.log
~~~

Nếu chỉ kiểm tra một phần của luồng, ghi rõ ranh giới. Ví dụ đã xác minh API trả 202 và tạo operation record, nhưng chưa xác minh worker hoàn tất xử lý bất đồng bộ.

## 6. Mô tả phần chưa chạy và lý do

Phần chưa chạy có thể xuất hiện vì nhiều lý do khác nhau. Báo cáo nên phân loại để người đọc biết cần hành động gì.

| Lý do | Ý nghĩa | Thông tin cần ghi |
|---|---|---|
| Out of scope | Không thuộc phạm vi đã duyệt | Lý do và người phê duyệt |
| Not selected | Không được chọn trong test selection | Quy tắc selection và phần bị ảnh hưởng |
| Blocked by dependency | Dependency không sẵn sàng | Dependency, thời gian và phạm vi chặn |
| Environment unavailable | Môi trường không cấp được hoặc lỗi | Environment, ticket và ảnh hưởng |
| Missing test data | Dữ liệu cần thiết chưa có | Dataset, owner và bước khắc phục |
| Access denied | Thiếu quyền hoặc credential | Resource/role và người cần cấp quyền |
| Cancelled by supersession | Commit mới thay thế job | Commit/run cũ, commit mới và kết quả đã lưu |
| Interrupted by timeout | Hết deadline khi test đang chạy | Phase, checkpoint và outcome chưa xác định |
| Deferred by decision | Người có thẩm quyền hoãn test | Người quyết định, lý do và thời điểm chạy lại |

Ghi test ID hoặc nhóm test, số lượng, lý do, thời điểm và ảnh hưởng đến requirement/risk. Không dùng một dòng “một số test chưa chạy” nếu số lượng và phạm vi có thể xác định.

Nếu test không chạy vì đã được loại khỏi kế hoạch trước execution, không gọi đó là blocked. Nếu test được chọn nhưng không thể chạy vì môi trường, ghi blocked. Nếu job bị hủy giữa chừng, phân biệt test đã hoàn tất, đang chạy và chưa bắt đầu.

## 7. Phân biệt excluded, skipped, blocked và interrupted

Các từ này thường bị dùng thay thế cho nhau nhưng mang ý nghĩa khác:

- **Excluded:** được loại khỏi phạm vi trước hoặc theo một quyết định đã ghi nhận.
- **Not selected:** thuộc tập test có thể chạy nhưng thuật toán chọn không đưa vào run hiện tại.
- **Skipped:** test framework không thực thi test do condition, assumption hoặc annotation.
- **Blocked:** có ý định chạy nhưng thiếu điều kiện cần thiết.
- **Interrupted:** execution đã bắt đầu nhưng dừng trước kết quả cuối.
- **Cancelled:** có tín hiệu dừng có chủ đích; có thể một số test đang chạy bị interrupted.
- **Inconclusive:** kết quả không thể xác định từ dữ liệu hiện có.

Một test có thể vừa có event Cancelled ở job level vừa có kết quả Passed ở các test đã hoàn tất và Interrupted ở test đang chạy. Báo cáo cần giữ cả hai cấp trạng thái thay vì ép tất cả test vào một status duy nhất.

## 8. Tính số liệu với mẫu số rõ ràng

Các tỷ lệ chỉ có ý nghĩa khi nêu rõ mẫu số. Đặc biệt, tỷ lệ pass của test đã chạy không cho biết toàn bộ phạm vi dự kiến đã được xác minh.

Định nghĩa cơ bản:

- Planned = tổng số test case trong phạm vi đã chốt.
- Completed = số logical test đã thực thi và có kết quả terminal: passed on first attempt, passed after retry hoặc failed cuối cùng.
- Passed on first attempt = số test pass ngay lần đầu và không cần retry.
- Passed after retry = số test có attempt đầu không đạt nhưng một attempt sau pass.
- Failed = số test có kết quả cuối là fail sau khi áp dụng retry policy.
- Blocked = số test được chọn chạy nhưng không thể bắt đầu vì prerequisite, quyền, dữ liệu hoặc môi trường.
- Not run = số test trong planned scope không được schedule/selection vào run hoặc được hoãn theo quyết định.
- Interrupted = số test bắt đầu nhưng không có kết quả cuối.
- Inconclusive = số test đã thực thi nhưng evidence không đủ để kết luận; phân loại riêng với interrupted.

Có thể báo cáo hai tỷ lệ khác nhau:

~~~text
First-run pass rate = Passed on first attempt / Tests with a completed first attempt

Execution completion rate = Tests with terminal test result / Planned tests
~~~

Nếu có retry, tính thêm passed-after-retry riêng. Không cộng mọi attempt vào số test case vì một logical test có thể tạo nhiều attempt. Nêu rõ có tính skipped vào completed hay không; khuyến nghị tách skipped thành nhóm riêng để không che khuất test không thực sự được thực thi.

## 9. Kiểm tra tính nhất quán của số liệu

Trước khi phát hành báo cáo, đối chiếu các tổng số. Với một test selection cố định, có thể dùng phép đối soát:

~~~text
Planned =
    Passed on first attempt
  + Passed after retry
  + Failed
  + Blocked
  + Not run
  + Skipped
  + Interrupted
  + Inconclusive
~~~

Các nhóm phải loại trừ lẫn nhau ở cùng cấp thống kê. Nếu một test đã có attempt đầu fail rồi attempt sau pass, nó thuộc nhóm Passed after retry, không đồng thời tính vào Passed on first attempt hoặc Failed cuối cùng. Đây vẫn là một logical test execution; số attempt được báo cáo riêng. Skipped là test không thực thi do điều kiện framework và cần được giữ thành nhóm riêng.

Nếu có test bị xóa khỏi plan hoặc plan thay đổi sau khi đã chốt, cần nêu reconciliation: số lượng ban đầu, số được thêm, số được loại, người phê duyệt và lý do. Test được loại trước khi đóng planned inventory không nằm trong mẫu số; test bị loại sau thời điểm chốt phải được thể hiện như một thay đổi phạm vi riêng. Không cố ép tổng số bằng nhau bằng cách đổi trạng thái cho đẹp.

## 10. Báo cáo retry và flaky test

Retry có thể giúp xác định lỗi tạm thời, nhưng không xóa failure ban đầu. Báo cáo cần hiển thị first attempt, các lần retry và aggregate result.

Ví dụ:

| Test | Attempt 1 | Attempt 2 | Aggregate | Nhận xét |
|---|---|---|---|---|
| TC-LOGIN-001 | Passed | — | Stable pass | Không retry |
| TC-ORDER-014 | Timed out | Passed | Passed after retry | Cần điều tra dependency timeout |
| TC-PAYMENT-006 | Failed | Failed | Failed | Có defect đang mở |
| TC-ASYNC-009 | Interrupted | — | Inconclusive | Runner bị mất |

Không tự động gọi mọi test pass sau retry là flaky đã xác nhận. Có thể dùng nhãn passed-after-retry hoặc flaky-candidate cho tới khi có đủ lịch sử và phân tích nguyên nhân. Giữ attempt ID, failure category, seed, worker và artifact của từng lần.

Nếu retry chạy với dữ liệu, build hoặc cấu hình khác, ghi rõ khác biệt. Kết quả đó không phải replay tương đương của attempt đầu.

## 11. Báo cáo phần kiểm thử theo requirement và risk

Test case count không thể thay thế requirement coverage. Một requirement có thể có nhiều test, và một test có thể kiểm tra nhiều requirement.

Duy trì mapping:

~~~text
REQ-ORDER-01
  -> TC-ORDER-001 (Passed)
  -> TC-ORDER-004 (Failed)
  -> TC-ORDER-011 (Not run: test data unavailable)

RISK-PAYMENT-02
  -> TC-PAYMENT-006 (Failed)
  -> TC-PAYMENT-009 (Blocked)
~~~

Báo cáo cần nêu requirement nào đã có bằng chứng, requirement nào mới được kiểm tra một phần và requirement nào chưa được kiểm tra. Nếu một requirement có nhiều scenario nhưng chỉ một scenario pass, không ghi requirement là fully verified nếu tiêu chí yêu cầu toàn bộ scenario.

Có thể thêm risk-based coverage để chỉ ra các rủi ro cao đã được kiểm tra đến đâu. Phần này hữu ích khi phạm vi phải ưu tiên do thời gian hoặc tài nguyên giới hạn.

## 12. Ghi nhận cấu hình và sai lệch môi trường

Kết quả test chỉ có ý nghĩa trong bối cảnh cấu hình cụ thể. Báo cáo nên ghi những yếu tố có thể ảnh hưởng tới hành vi:

- OS, runtime, browser và driver version.
- Database, broker, cache và service dependency version.
- Feature flag, config profile và environment variable đã làm sạch.
- Region, topology, node count và resource limits.
- Test data version, fixture seed và namespace.
- Network condition hoặc fault profile.
- Timezone, locale và clock synchronization nếu liên quan.

Nếu môi trường thực tế khác test plan, ghi deviation và đánh giá ảnh hưởng. Ví dụ test plan yêu cầu ba worker nhưng run chỉ có một worker do giới hạn runner. Kết quả vẫn có thể xác minh chức năng tuần tự, nhưng chưa chứng minh hành vi concurrency ở cấu hình dự kiến.

Không ghi secret hoặc giá trị credential trong báo cáo. Dùng config fingerprint, secret version hoặc alias đã được phê duyệt.

## 13. Phân loại failure và liên kết defect

Một test fail chưa chắc là defect sản phẩm. Nguyên nhân có thể thuộc application, test code, dữ liệu, môi trường, dependency hoặc runner.

Các nhóm phổ biến:

- Product defect: hành vi ứng dụng không đúng yêu cầu.
- Test defect: assertion, fixture hoặc automation script sai.
- Environment failure: cấu hình, capacity hoặc service môi trường lỗi.
- Dependency failure: hệ thống ngoài không sẵn sàng.
- Data issue: fixture thiếu, trùng hoặc sai trạng thái.
- Infrastructure/runner failure: process mất, disk đầy, network hoặc CI agent lỗi.
- Unknown: chưa đủ bằng chứng để phân loại.

Mỗi failure cần có test ID, attempt ID, timestamp, failure category, summary, artifact và defect ID nếu đã tạo. Nếu nguyên nhân chưa xác định, ghi unknown hoặc under investigation; không gán product defect chỉ dựa trên stack trace.

Defect nên liên kết tới execution cụ thể. Khi defect đã tồn tại, thêm bằng chứng run mới vào defect thay vì tạo ticket trùng lặp.

## 14. Viết defect summary có thể hành động

Một defect summary hữu ích mô tả:

1. Điều kiện và revision xảy ra lỗi.
2. Hành động/test step đã thực hiện.
3. Expected result.
4. Actual result.
5. Tần suất và khả năng tái hiện.
6. Mức ảnh hưởng nghiệp vụ hoặc kỹ thuật.
7. Artifact và log liên quan.
8. Workaround nếu đã xác nhận.
9. Owner, trạng thái và bước tiếp theo.

Ví dụ:

~~~text
Defect: DEF-4821
Test: TC-ORDER-014
Revision: 8f31a2c
Environment: integration, worker-02
Expected: retry cùng idempotency key trả lại cùng order
Actual: lần retry tạo thêm một order record
Reproduction: 3/3 lần với cùng fixture
Impact: nguy cơ tạo đơn trùng khi client retry sau timeout
Evidence: run-18420/TC-ORDER-014/attempt-1/
Next action: kiểm tra transaction boundary và unique constraint
~~~

Không đưa thông tin nhạy cảm của khách hàng hoặc secret vào defect. Dùng dữ liệu test đã làm sạch và artifact được phân quyền.

## 15. Đánh giá mức độ nghiêm trọng và ưu tiên

Severity phản ánh mức độ ảnh hưởng của defect; priority phản ánh thứ tự cần xử lý. Hai giá trị này liên quan nhưng không giống nhau.

Khi đánh giá, xem xét:

- Mức độ ảnh hưởng tới người dùng hoặc nghiệp vụ.
- Phạm vi thành phần và số lượng luồng bị ảnh hưởng.
- Khả năng khai thác hoặc gây mất dữ liệu.
- Tần suất và khả năng tái hiện.
- Có workaround an toàn hay không.
- Mức độ ảnh hưởng tới tiêu chí phát hành.
- Khả năng lan sang môi trường khác.

Không tự gán severity chỉ từ loại exception. Timeout có thể là lỗi nhỏ trong một test phụ hoặc sự cố nghiêm trọng trong luồng thanh toán. Ghi lý do phân loại và người xác nhận nếu severity còn tranh luận.

## 16. Mô tả rủi ro còn lại

Rủi ro còn lại (residual risk) là rủi ro vẫn tồn tại sau khi đã thực hiện các biện pháp kiểm soát và kiểm thử. Rủi ro có thể xuất phát từ test fail, phần chưa chạy, giới hạn môi trường, thiếu dữ liệu hoặc phạm vi kiểm thử không bao phủ hết tình huống.

Một risk statement nên có cấu trúc:

~~~text
Do [điều kiện hoặc nguyên nhân],
[có thể xảy ra sự kiện],
dẫn đến [hậu quả cụ thể].
~~~

Ví dụ:

~~~text
Do kịch bản failover dưới tải cao chưa được chạy,
database có thể không chuyển leader trong RTO khi tải đạt đỉnh,
dẫn đến API ghi đơn hàng gián đoạn lâu hơn mục tiêu.
~~~

Một câu như “còn rủi ro về performance” quá chung. Nêu điều kiện chưa được xác minh, sự kiện có thể xảy ra và hậu quả để owner biết phải làm gì.

## 17. Đánh giá likelihood, impact và mức rủi ro

Có thể dùng thang định tính hoặc ma trận định lượng theo quy ước của tổ chức. Ví dụ thang 1–5:

| Mức | Likelihood | Impact |
|---|---|---|
| 1 | Hiếm | Ảnh hưởng không đáng kể |
| 2 | Ít khả năng | Ảnh hưởng nhỏ, có workaround |
| 3 | Có thể xảy ra | Ảnh hưởng một luồng hoặc nhóm người dùng |
| 4 | Có khả năng cao | Ảnh hưởng lớn hoặc gián đoạn đáng kể |
| 5 | Gần như chắc chắn | Ảnh hưởng nghiêm trọng, mất dữ liệu hoặc vi phạm nghĩa vụ |

Nếu dùng Risk Score = Likelihood × Impact, ghi rõ ngưỡng low/medium/high/critical. Đây là công cụ ưu tiên, không phải xác suất thống kê chính xác. Đánh giá phải dựa trên kiến thức hệ thống, lịch sử sự cố và mức độ phơi nhiễm.

Khi thiếu dữ liệu để ước lượng likelihood, ghi uncertainty hoặc confidence thấp. Không tạo con số chính xác giả tạo chỉ để điền vào bảng.

## 18. Tách risk, issue và defect

Ba khái niệm này có thể liên kết nhưng không nên dùng thay nhau:

- **Defect:** sai lệch đã quan sát được so với yêu cầu hoặc hành vi mong đợi.
- **Issue:** vấn đề đang cản trở công việc hoặc execution, ví dụ môi trường không cấp được.
- **Risk:** sự kiện chưa chắc xảy ra nhưng có thể gây hậu quả trong tương lai.

Ví dụ, test fail vì API trả duplicate order là defect. Môi trường test không truy cập được là issue. Luồng idempotency chưa được kiểm tra trên nhiều instance là risk.

Một risk có thể được phát hiện từ một issue hoặc defect. Khi đó báo cáo nên liên kết ID giữa chúng thay vì sao chép nội dung và làm mất nguồn gốc.

## 19. Ghi nhận phần chưa kiểm tra như một risk

Mỗi phần chưa chạy cần được đánh giá xem có tạo ra khoảng trống đáng kể hay không.

Ví dụ:

| Phần chưa chạy | Lý do | Rủi ro có thể còn lại | Hành động |
|---|---|---|---|
| Failover dưới tải đỉnh | Không đủ runner capacity | RTO thực tế có thể vượt mục tiêu | Đặt lịch performance/reliability run |
| Browser Safari | Device farm không sẵn sàng | Lỗi tương thích Safari chưa được phát hiện | Chạy trên farm trước release |
| Migration từ schema cũ | Thiếu snapshot dữ liệu đại diện | Có thể lỗi khi nâng cấp khách hàng hiện hữu | Tạo fixture upgrade và chạy migration test |
| Retry khi broker reconnect | Dependency sandbox lỗi | Duplicate hoặc message loss chưa được xác minh | Chạy lại contract/integration test |

Không phải mọi test chưa chạy đều tạo risk lớn. Đánh giá dựa trên mức quan trọng của requirement, khả năng có workaround và các bằng chứng thay thế. Nếu một phần được loại trừ có phê duyệt, ghi người phê duyệt và phạm vi chấp nhận.

## 20. Nêu rõ giới hạn và mức độ tin cậy của kết luận

Báo cáo cần nói rõ điều gì kết quả không chứng minh được.

Ví dụ giới hạn:

- Chỉ chạy một region, chưa xác minh multi-region failover.
- Test data nhỏ hơn dữ liệu production.
- Chạy một worker, chưa đánh giá race condition khi concurrency cao.
- Mock provider thay cho hệ thống đối tác thật.
- Chỉ test happy path, chưa chạy các boundary case.
- Test performance diễn ra ngoài giờ tải cao.
- Artifact thiếu do runner mất kết nối.
- Test chạy trên build khác với build dự kiến phát hành.

Mức độ tin cậy có thể mô tả định tính: high, medium, low, kèm lý do. Độ tin cậy không thay thế kết quả pass/fail; nó cho biết bằng chứng có đại diện và đầy đủ đến đâu.

Không kết luận “hệ thống an toàn” hoặc “không còn lỗi” từ một đợt test hữu hạn. Dùng phát biểu có giới hạn như “các scenario liệt kê trong phạm vi này đã đạt trên build và môi trường được ghi nhận”.

## 21. Xác định exit criteria và quyết định

Exit criteria phải được xác định trước hoặc có thay đổi được phê duyệt. Ví dụ:

- Tất cả test critical trong scope đã có kết quả terminal.
- Không còn defect blocker/critical chưa được chấp nhận.
- Các requirement rủi ro cao có bằng chứng đạt.
- Tỷ lệ test hoàn tất đạt ngưỡng đã định.
- Các test blocked/not run có owner và kế hoạch xử lý.
- Artifact bắt buộc đã được lưu và truy cập được.
- Rủi ro còn lại được owner và người có thẩm quyền chấp nhận.

Các quyết định phổ biến:

| Quyết định | Điều kiện tham khảo |
|---|---|
| Go | Exit criteria đạt, không còn risk vượt ngưỡng chấp nhận |
| Go with conditions | Có risk hoặc test gap được chấp nhận có thời hạn, owner và mitigation |
| Hold | Thiếu bằng chứng quan trọng hoặc còn blocker cần xử lý |
| No-go | Defect/risk vượt ngưỡng hoặc tiêu chí bắt buộc không đạt |
| Inconclusive | Dữ liệu execution không đủ để đưa ra quyết định |

Người viết báo cáo có thể đưa ra recommendation dựa trên bằng chứng, nhưng quyền chấp nhận residual risk phải thuộc vai trò được tổ chức chỉ định. Ghi người quyết định, thời điểm và điều kiện kèm theo.

## 22. Theo dõi risk owner và hành động tiếp theo

Một risk chưa có owner hoặc thời hạn xử lý rất dễ bị quên sau khi pipeline kết thúc.

Mỗi risk/action nên có:

- Risk ID và mô tả.
- Likelihood, impact, score hoặc rating.
- Requirement/feature liên quan.
- Bằng chứng đã có và khoảng trống còn lại.
- Owner chịu trách nhiệm.
- Mitigation hoặc test bổ sung.
- Due date hoặc trigger cần xem xét lại.
- Acceptance authority nếu risk được chấp nhận.
- Trạng thái: open, mitigated, accepted, transferred hoặc closed.

Nếu risk được chấp nhận, ghi phạm vi chấp nhận và ngày hết hiệu lực hoặc điều kiện xem xét lại. Không coi accepted là closed nếu điều kiện chấp nhận có thời hạn.

## 23. Liên kết artifact và bảo đảm truy vết

Mọi kết luận quan trọng nên có đường dẫn tới bằng chứng cụ thể. Một artifact manifest có thể chứa:

~~~yaml
run_id: RUN-18420
commit_sha: 8f31a2c
test_suite_revision: qa-suite-2026.12
artifacts:
  - id: ART-001
    type: junit-report
    path: reports/integration/test-report.xml
    test_scope: TC-ORDER-*
    captured_at: 2026-12-11T09:20:00Z
    status: uploaded
  - id: ART-002
    type: application-log
    path: logs/application.log
    test_scope: TC-ORDER-014
    captured_at: 2026-12-11T09:20:05Z
    status: uploaded
~~~

Báo cáo nên liên kết artifact ID hoặc storage reference có quyền truy cập. Không đưa URL ký tạm thời hoặc credential vào tài liệu có retention dài.

Nếu artifact không tồn tại, hết hạn hoặc upload thất bại, ghi trạng thái rõ. Không dẫn link tới file chỉ vì dự kiến nó sẽ được tạo.

## 24. Giữ bằng chứng theo attempt

Nếu test có retry, mỗi attempt cần artifact riêng. Báo cáo tổng kết có thể chỉ ra attempt đầu và attempt cuối, nhưng phải giữ report gốc, log, screenshot và diagnostics của mọi lần.

Ví dụ:

~~~text
RUN-18420/
  TC-ORDER-014/
    attempt-01/
      result.json
      test-report.xml
      application.log
      request-trace.json
    attempt-02/
      result.json
      test-report.xml
      application.log
    execution-summary.json
~~~

Kết quả tổng hợp phải nêu test passed after retry nếu lần đầu fail. Không gộp artifact vào một file mới rồi bỏ mất nguồn gốc của từng attempt. Lịch sử này giúp phân biệt failure sản phẩm, flaky behavior và sự cố hạ tầng.

## 25. Báo cáo xu hướng so với các lần chạy trước

Một run đơn lẻ cho biết trạng thái tại thời điểm kiểm thử. So sánh nhiều run giúp nhận ra xu hướng:

- First-attempt pass rate tăng hay giảm.
- Số test blocked/not run có tăng không.
- Defect mới và defect tái mở.
- Retry rate và retry exhaustion.
- Thời gian chạy theo suite/shard.
- Failure category thay đổi theo build.
- Coverage của requirement rủi ro cao.
- Artifact completeness và cleanup failure.

Khi so sánh, bảo đảm cùng định nghĩa metric và mẫu số. Nếu test plan, suite hoặc selection rule thay đổi, ghi rõ phiên bản để người đọc không so sánh hai tập dữ liệu khác nhau như thể chúng tương đương.

Không dùng tỷ lệ pass tổng để che xu hướng xấu ở một nhóm test critical. Báo cáo nên cho phép lọc theo component, requirement, platform và risk.

## 26. Cấu trúc báo cáo phù hợp với người đọc

Một bản tổng kết có thể có hai tầng:

**Tóm tắt điều hành:** một trang hoặc một màn hình, nêu mục tiêu, revision, phạm vi, kết quả chính, test chưa chạy, defect/risk lớn và recommendation.

**Chi tiết kỹ thuật:** test inventory, kết quả theo suite, attempt history, defect list, artifact manifest, môi trường, deviation và risk register.

Người quản lý cần hiểu quyết định và rủi ro. QA lead cần thấy coverage, trạng thái test và blocker. Developer cần test ID, failure detail và artifact. Một báo cáo tốt hỗ trợ các vai trò này bằng phần tổng kết ngắn và phần chi tiết có thể truy vết.

Không đưa toàn bộ stack trace vào phần điều hành. Đặt stack trace trong artifact và hiển thị failure summary cùng link.

## 27. Mẫu bản tổng kết có thể sử dụng

Mẫu sau có thể dùng làm khung cho một test execution report:

~~~markdown
# Test Execution Summary

## 1. Overview
- Report ID:
- Run ID:
- Test cycle:
- Build / commit SHA:
- Environment:
- Execution window:
- Report owner:

## 2. Objective and scope
- Objective:
- Requirements / risks:
- Planned suites:
- Platforms / configurations:
- Exclusions and approvals:

## 3. Result summary
- Planned tests:
- Passed:
- Failed:
- Passed after retry:
- Blocked:
- Not run:
- Skipped:
- Interrupted:
- Inconclusive:
- First-attempt pass rate:
- Execution completion rate:

## 4. Executed scope
| Suite / requirement | Test IDs | Result | Evidence |
|---|---|---|---|

## 5. Not executed or incomplete
| Test IDs / scope | Status | Reason | Impact | Next action / owner |
|---|---|---|---|---|

## 6. Defects
| Defect ID | Severity | Summary | Status | Owner |
|---|---|---|---|---|

## 7. Residual risks
| Risk ID | Condition / event / impact | Rating | Mitigation | Owner | Due date |
|---|---|---|---|---|---|

## 8. Environment and deviations
- Actual configuration:
- Deviations from plan:
- Impact on confidence:

## 9. Evidence
- Test reports:
- Logs / traces:
- Screenshots:
- Artifact manifest:

## 10. Exit criteria and recommendation
- Criteria met:
- Criteria not met:
- Recommendation: Go / Go with conditions / Hold / No-go / Inconclusive
- Risk acceptance:
- Decision owner:
- Decision date:
~~~

Mẫu phải được điều chỉnh theo quy trình và công cụ của tổ chức. Giữ những trường cần thiết; nếu trường không áp dụng, ghi N/A cùng lý do thay vì bỏ qua một cách khó hiểu.

## 28. Ví dụ tổng kết một đợt kiểm thử

Ví dụ dưới đây sử dụng số liệu giả định để minh họa cách diễn đạt kết quả có cả phần đã chạy và chưa chạy.

~~~text
Test cycle: REL-2026-120
Build: 4.8.0-rc2
Commit: 8f31a2c
Environment: integration, 2 application workers
Planned: 120 logical test cases

Results:
- Passed on first attempt: 96
- Passed after retry: 4
- Failed: 5
- Blocked: 6
- Not run: 4
- Skipped by condition: 2
- Interrupted: 3

Reconciliation:
120 = 96 + 4 + 5 + 6 + 4 + 2 + 3

Executed with terminal results:
105 tests
First-attempt pass rate:
96 / 105 first attempts with terminal result = 91.4%
Execution completion rate:
105 / 120 planned tests = 87.5%

Notable findings:
- DEF-4821: duplicate order on retry, severity High, open.
- Six payment integration tests blocked by unavailable sandbox.
- Four browser compatibility tests not selected in this cycle.
- Three reliability tests interrupted when runner capacity was reclaimed.

Residual risks:
- Payment provider contract behavior remains unverified in this run.
- Browser compatibility on Safari remains unverified.
- Recovery behavior under full concurrency remains unverified.

Recommendation:
HOLD until the duplicate-order defect is resolved or formally accepted,
and the payment integration gap has an approved mitigation and owner.
~~~

Trong ví dụ, 105 test có first attempt kết thúc với kết quả: 96 pass ngay lần đầu, 4 fail ở attempt đầu rồi pass sau retry, và 5 fail. Vì vậy, first-attempt pass rate là 96/105 = 91,4%. Ba test interrupted chưa có kết quả cuối; blocked, not run và skipped được thống kê riêng. Số liệu minh họa chỉ dùng để trình bày cách phân nhóm; khi áp dụng cần thay bằng số liệu được truy xuất từ execution store.

## 29. Tự động hóa việc tạo báo cáo

Báo cáo có thể được tổng hợp từ test runner, CI, defect tracker, artifact store và test management system. Nên dùng schema ổn định để giảm nhập tay và tránh sai số.

Một pipeline tạo báo cáo có thể gồm:

1. Đọc run metadata và test plan revision.
2. Thu thập test result theo logical execution và attempt.
3. Đối soát planned test inventory với execution records.
4. Tính metrics theo định nghĩa đã version hóa.
5. Liên kết defect ID và trạng thái hiện tại.
6. Thu thập artifact manifest và trạng thái upload.
7. Nạp risk register hoặc tạo risk từ test gap theo quy trình.
8. Kiểm tra consistency của số liệu và link.
9. Tạo report draft.
10. Người có trách nhiệm review và phê duyệt recommendation.

Không để script tự kết luận Go/No-go chỉ dựa trên tỷ lệ pass nếu còn tiêu chí critical, risk acceptance hoặc ngoại lệ cần người có thẩm quyền quyết định.

## 30. Kiểm tra chất lượng báo cáo trước khi phát hành

Trước khi chia sẻ báo cáo, kiểm tra:

- Revision và environment đúng với run thực tế.
- Test plan revision được ghi và phạm vi dự kiến có nguồn.
- Tổng số test reconcile được.
- Retry không bị đếm thành test case mới.
- Test chưa chạy có lý do và owner/next action.
- Test interrupted không bị đổi thành pass hoặc fail không có bằng chứng.
- Defect ID, severity và status còn đúng.
- Residual risk có điều kiện, sự kiện, hậu quả và owner.
- Mọi kết luận quan trọng có artifact reference.
- Link artifact truy cập được theo quyền phù hợp.
- Secret và dữ liệu nhạy cảm đã được redact.
- Exit criteria và recommendation nhất quán.
- Người quyết định chấp nhận risk được xác định.
- Thời điểm tạo report và phiên bản dữ liệu được ghi.

Nếu dữ liệu được cập nhật sau khi report tạo, tạo report revision mới hoặc correction note. Không sửa âm thầm một báo cáo đã được dùng làm căn cứ quyết định.

## 31. Những lỗi thường gặp

**Chỉ báo cáo pass rate:** che khuất test chưa chạy. Luôn kèm planned count, completion và trạng thái từng nhóm.

**Dùng planned count làm mẫu số nhưng bỏ test bị loại:** số liệu không nhất quán. Chốt plan revision và ghi mọi thay đổi.

**Gộp blocked với failed:** sai bản chất lỗi. Phân biệt test không thực thi với test đã thực thi và fail.

**Gộp skipped với passed:** tạo cảm giác coverage cao hơn thực tế. Giữ skipped riêng.

**Ghi “đã kiểm tra API” quá chung:** không biết endpoint hoặc scenario nào đã chạy. Liệt kê test ID và boundary.

**Chỉ giữ kết quả cuối sau retry:** mất failure đầu tiên. Giữ attempt history và artifact riêng.

**Gọi mọi pass sau retry là flaky confirmed:** kết luận quá mức. Dùng passed-after-retry hoặc flaky-candidate cho tới khi điều tra xong.

**Nêu risk chung chung:** không biết điều kiện và hậu quả. Viết risk statement theo nguyên nhân, sự kiện và tác động.

**Không gắn owner cho risk:** không ai chịu trách nhiệm theo dõi. Ghi owner, due date và trigger.

**Khẳng định không còn lỗi:** vượt quá bằng chứng của test hữu hạn. Giới hạn kết luận theo revision, môi trường và scope.

**Dẫn link artifact không tồn tại:** người đọc không thể xác minh. Kiểm tra manifest và trạng thái upload trước khi phát hành.

**Để report tự động quyết định release:** bỏ qua ngoại lệ và risk acceptance. Đưa recommendation, để đúng authority phê duyệt.

## 32. Checklist viết bản tổng kết

**Trước khi tổng hợp**

- [ ] Chốt test plan revision và planned inventory.
- [ ] Xác định run ID, commit/build và environment.
- [ ] Lấy kết quả theo logical execution và từng attempt.
- [ ] Xác định exit criteria và risk acceptance authority.

**Phần đã kiểm tra**

- [ ] Liệt kê suite, test ID, requirement và scenario.
- [ ] Ghi expected/observed result cho finding quan trọng.
- [ ] Nêu cấu hình thực tế và deviation.
- [ ] Liên kết artifact có thể truy cập.
- [ ] Tách stable pass, failed và passed-after-retry.

**Phần chưa chạy**

- [ ] Liệt kê test blocked, not run, skipped và interrupted riêng.
- [ ] Ghi nguyên nhân, số lượng và requirement bị ảnh hưởng.
- [ ] Đánh giá khoảng trống có tạo residual risk không.
- [ ] Ghi next action, owner và thời hạn.

**Rủi ro và quyết định**

- [ ] Viết risk statement cụ thể.
- [ ] Đánh giá likelihood, impact và uncertainty.
- [ ] Liên kết defect/issue/risk ID.
- [ ] Ghi mitigation, owner và acceptance authority.
- [ ] Đối chiếu exit criteria.
- [ ] Đưa recommendation có giới hạn theo bằng chứng.

**Trước khi phát hành**

- [ ] Reconcile mọi số liệu và mẫu số.
- [ ] Kiểm tra artifact manifest và link.
- [ ] Redact dữ liệu nhạy cảm.
- [ ] Ghi report version, timestamp và reviewer.
- [ ] Lưu quyết định và ngoại lệ đã phê duyệt.

## 33. Nguyên tắc vận hành

Viết bản tổng kết phần đã kiểm tra, phần chưa chạy và rủi ro còn lại cần tuân thủ các nguyên tắc sau:

1. **Định danh revision:** báo cáo phải chỉ rõ build, commit, suite và môi trường được kiểm tra.
2. **Giữ phạm vi dự kiến:** dùng test plan đã chốt làm mẫu số và ghi mọi thay đổi.
3. **Mô tả phần đã chạy:** nêu test ID, requirement, điều kiện và kết quả quan sát.
4. **Phân loại phần chưa chạy:** tách excluded, not selected, skipped, blocked, cancelled và interrupted.
5. **Tính metrics minh bạch:** định nghĩa mẫu số, logical execution và attempt.
6. **Bảo toàn lịch sử retry:** không xóa failure đầu hoặc artifact của attempt trước.
7. **Nối defect với bằng chứng:** giữ ID, severity, owner và trạng thái điều tra.
8. **Mô tả residual risk cụ thể:** ghi điều kiện, sự kiện có thể xảy ra, hậu quả và hành động.
9. **Giới hạn kết luận:** chỉ khẳng định những gì scope và evidence thực sự chứng minh.
10. **Quản lý quyết định:** ghi exit criteria, recommendation, người chấp nhận risk và thời điểm.

Một bản tổng kết tốt giúp người đọc thấy cả phần hệ thống đã được xác minh lẫn khoảng trống còn lại. Khi số liệu có mẫu số rõ, attempt history được giữ nguyên, artifact truy cập được và risk có owner, quyết định tiếp theo có thể dựa trên bằng chứng thay vì cảm giác rằng pipeline xanh đồng nghĩa mọi thứ đã an toàn.

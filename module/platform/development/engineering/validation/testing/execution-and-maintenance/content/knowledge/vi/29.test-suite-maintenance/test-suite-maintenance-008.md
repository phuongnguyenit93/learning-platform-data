# Quản lý nợ kiểm thử với tác động và kế hoạch xử lý

Nợ kiểm thử (test debt) là những thiếu sót hoặc lựa chọn kỹ thuật trong test suite khiến việc xác minh phần mềm ngày càng tốn kém, kém tin cậy hoặc khó thay đổi. Ví dụ gồm test flaky bị retry liên tục, test chậm, fixture dùng chung gây nhiễu, test trùng lặp, test bị bỏ qua lâu ngày, assertion yếu và luồng quan trọng chưa có kiểm thử phù hợp.

Nợ kiểm thử không chỉ là danh sách test cần refactor. Nó là rủi ro tích lũy làm giảm khả năng phát hiện regression và tăng chi phí phát triển, CI/CD, điều tra failure và phát hành. Muốn quản lý hiệu quả, nhóm cần ghi nhận nợ bằng bằng chứng, đánh giá tác động, ưu tiên theo rủi ro, lập kế hoạch xử lý có owner và xác nhận kết quả sau khi sửa.

## 1. Nợ kiểm thử là gì?

Nợ kiểm thử xuất hiện khi test suite hoặc hệ thống hỗ trợ kiểm thử không còn đáp ứng tốt mục tiêu xác minh. Nhóm có thể đã chọn giải pháp nhanh để giao tính năng, thêm retry để giữ pipeline xanh, sao chép fixture để tránh sửa cấu trúc cũ hoặc trì hoãn việc xóa test lỗi thời. Mỗi quyết định riêng lẻ có thể hợp lý trong ngắn hạn, nhưng nếu không được theo dõi, chi phí tích lũy sẽ tăng.

Nợ kiểm thử thường biểu hiện qua:
- Test không ổn định, cùng đầu vào nhưng kết quả lúc pass lúc fail.
- Test chạy quá lâu hoặc thời gian tăng qua từng release.
- Assertion yếu, chỉ kiểm tra trạng thái bề ngoài và bỏ sót lỗi nghiệp vụ.
- Test trùng lặp, khó biết test nào là nguồn xác minh chính.
- Fixture và test data phụ thuộc thứ tự hoặc môi trường dùng chung.
- Test bị skip, disabled hoặc quarantine mà không có kế hoạch phục hồi.
- Test phụ thuộc implementation nội bộ nên dễ vỡ khi refactor.
- Test không được cập nhật sau khi API, schema hoặc behavior thay đổi.
- Test quan trọng thiếu coverage hoặc không có mapping tới requirement.
- Pipeline, plugin, runner hoặc script test khó bảo trì và không còn được hỗ trợ.
- Evidence không đầy đủ khiến failure mất nhiều thời gian để phân tích.

Nợ kiểm thử khác với defect sản phẩm. Defect là hành vi sản phẩm sai; nợ kiểm thử là vấn đề trong cách xác minh, tự động hóa hoặc vận hành kiểm thử. Hai loại có thể liên quan: test yếu có thể để defect lọt qua, còn một defect lặp lại có thể làm lộ khoảng trống trong test suite.

## 2. Vì sao cần quản lý nợ kiểm thử?

Nợ kiểm thử tác động tới cả chất lượng sản phẩm lẫn tốc độ phát triển.

**Độ tin cậy giảm:** Khi test flaky hoặc assertion yếu, kết quả xanh không còn là bằng chứng mạnh rằng thay đổi an toàn.

**Chi phí CI tăng:** Test chậm, suite trùng lặp và retry nhiều làm tăng worker-minutes, queue time và thời gian chờ phản hồi.

**Điều tra lâu hơn:** Failure không có log, seed, test data hoặc correlation ID khiến kỹ sư phải tái tạo thủ công.

**Rủi ro release tăng:** Test bị skip hoặc không bao phủ dependency quan trọng có thể để regression đi qua quality gate.

**Tốc độ thay đổi giảm:** Test phụ thuộc chi tiết implementation khiến refactor nhỏ cũng kéo theo nhiều sửa chữa không liên quan.

**Kiến thức bị mất:** Test không có owner, tài liệu hoặc fixture rõ ràng khiến nhóm mới khó hiểu mục đích và điều kiện chạy.

Một suite lớn không nhất thiết có chất lượng cao. Số lượng test, line coverage hoặc thời gian chạy đơn lẻ không phản ánh đầy đủ khả năng phát hiện lỗi. Quản lý nợ cần nhìn cả tín hiệu chất lượng, chi phí vận hành và khả năng bảo trì.

## 3. Phân loại nợ kiểm thử

Phân loại giúp nhóm chọn cách xử lý phù hợp. Một test flaky cần điều tra timing hoặc isolation; một test lỗi thời có thể cần xóa; một khoảng trống coverage cần thiết kế test mới.

| Loại nợ | Biểu hiện | Hướng xử lý thường gặp |
|---|---|---|
| Flakiness debt | Kết quả không ổn định, retry hoặc quarantine kéo dài | Tái hiện, cô lập dependency, sửa synchronization và data isolation |
| Runtime debt | Test chậm, suite tăng thời gian, setup tốn kém | Profile, loại bỏ công việc trùng, phân tầng và chạy song song an toàn |
| Assertion debt | Assertion yếu, chỉ kiểm tra status hoặc snapshot quá rộng | Xác định behavior, thêm boundary/negative assertion |
| Coverage debt | Luồng quan trọng không có test hoặc test không chạm tới contract | Phân tích tác động và bổ sung test theo rủi ro |
| Duplication debt | Nhiều test xác minh cùng hành vi với fixture riêng | Hợp nhất, dùng shared abstraction có kiểm soát |
| Obsolete-test debt | Test xác minh behavior đã bỏ hoặc contract cũ | Cập nhật hoặc xóa sau khi xác nhận không còn consumer |
| Fixture/data debt | Fixture dùng chung, dữ liệu không reset, test phụ thuộc thứ tự | Namespace, factory, snapshot và teardown rõ ràng |
| Environment debt | Test phụ thuộc máy, secret, tool hoặc service không ổn định | Pin version, chuẩn hóa environment và health check |
| Architecture debt | Suite phụ thuộc implementation, cấu trúc test khó mở rộng | Tách layer, contract boundary và test helper |
| Evidence debt | Thiếu report, log, seed, trace hoặc run metadata | Chuẩn hóa artifact và manifest |
| Tooling debt | Plugin, script, runner hoặc framework lỗi thời | Nâng cấp có kiểm soát, loại bỏ path cũ và chuẩn hóa pipeline |
| Ownership debt | Không rõ ai duy trì test hoặc xử lý failure | Gán owner, SLA và review định kỳ |

Một hạng mục có thể thuộc nhiều loại. Ví dụ test UI flaky vì fixture dùng chung vừa là flakiness debt vừa là fixture/data debt. Chọn một loại chính để báo cáo, đồng thời gắn nhãn phụ để không mất nguyên nhân liên quan.

## 4. Nguồn phát hiện nợ kiểm thử

Không nên chỉ phát hiện nợ khi pipeline đỏ. Có thể chủ động tìm từ nhiều nguồn:
- Test report và lịch sử first-attempt failure.
- Retry count, quarantine list và skipped/disabled test.
- CI duration, queue time, worker utilization và timeout.
- Defect escape, incident và bug được phát hiện sau release.
- Coverage trend, mutation testing và test-to-requirement mapping.
- Pull request có nhiều thay đổi chỉ để sửa test.
- Test data cleanup, database reset và fixture setup failure.
- Version cảnh báo deprecated hoặc end-of-life của test framework/plugin.
- Phản hồi từ người phát triển về test khó đọc hoặc khó chạy local.
- Chi phí bảo trì theo component và lịch sử flaky failure.
- Audit về artifact, evidence và khả năng tái hiện.

### 4.1. Dùng dữ liệu lịch sử thay vì cảm nhận

Một test chạy chậm không nhất thiết là nợ nếu nó kiểm tra luồng end-to-end quan trọng và thời gian ổn định. Một test chạy nhanh nhưng assertion yếu có thể gây rủi ro lớn hơn. Cần xem xu hướng và mục đích.

Khi so sánh thời gian chạy:
- P50 thể hiện thời gian điển hình.
- P90/P95 cho thấy tail latency và biến động.
- Maximum giúp phát hiện outlier nhưng dễ bị một lần hạ tầng bất thường chi phối.
- First-attempt failure rate cho biết test có đáng tin trước retry không.
- Retry rate cho biết pipeline đang phải chạy thêm bao nhiêu lần.
- Test age hoặc thời gian từ lần cuối được review cho biết nợ có thể bị bỏ quên.

Không dùng một ngưỡng phổ quát cho mọi repository. Xác định baseline theo suite, loại runner và mục tiêu CI của tổ chức.

## 5. Tạo inventory nợ kiểm thử

Mỗi hạng mục cần có record đủ để người khác hiểu vấn đề, đánh giá tác động và lập kế hoạch.

Các trường nên lưu:
- Debt ID ổn định.
- Test ID, suite, module hoặc pipeline liên quan.
- Loại nợ chính và nhãn phụ.
- Mô tả hiện tượng quan sát được.
- Evidence: run ID, report, log, metric hoặc defect.
- Tần suất và điều kiện xuất hiện.
- Tác động tới chất lượng, thời gian và chi phí.
- Rủi ro nếu trì hoãn.
- Owner và team chịu trách nhiệm.
- Effort ước lượng và dependency xử lý.
- Hành động dự kiến, acceptance criteria và deadline.
- Trạng thái, ngày tạo và ngày review gần nhất.

### 5.1. Ví dụ inventory

| Debt ID | Hạng mục | Loại | Tác động chính | Owner | Hướng xử lý |
|---|---|---|---|---|---|
| TD-014 | Checkout UI timeout không ổn định | Flakiness/fixture | Retry làm chậm PR và giảm niềm tin | Checkout QA | Tách browser session, thay sleep bằng wait condition |
| TD-021 | Order integration suite mất 18 phút | Runtime | Tăng feedback time | Order team | Profile setup, loại fixture trùng |
| TD-032 | Payment test chỉ assert HTTP 200 | Assertion | Có thể bỏ sót trạng thái giao dịch sai | Payment team | Assert persisted state và idempotency |
| TD-045 | Migration test không chạy trên DB version hiện tại | Environment | Rủi ro deploy schema | Data platform | Chuẩn hóa container image và migration fixture |
| TD-051 | Test legacy cho endpoint đã xóa | Obsolete | Tăng maintenance noise | API owner | Xác minh consumer rồi loại bỏ |

Các giá trị trên là ví dụ minh họa. Inventory thực tế phải liên kết tới bằng chứng quan sát được và người chịu trách nhiệm cụ thể.

## 6. Đánh giá tác động và mức rủi ro

Ưu tiên nợ kiểm thử theo hậu quả nếu không xử lý, không chỉ theo độ khó hoặc số lượng test bị ảnh hưởng.

Các chiều đánh giá:
1. **Impact severity:** nếu test không phát hiện lỗi, hậu quả nghiệp vụ hoặc vận hành nghiêm trọng tới đâu?
2. **Likelihood/frequency:** vấn đề xảy ra thường xuyên đến mức nào?
3. **Blast radius:** bao nhiêu module, consumer, release hoặc team bị ảnh hưởng?
4. **Detection gap:** có test hoặc kiểm soát khác phát hiện được cùng rủi ro không?
5. **Change frequency:** component có thường xuyên thay đổi không?
6. **Evidence confidence:** mức chắc chắn của dữ liệu và nguyên nhân.
7. **Cost of delay:** chi phí CI, điều tra và sửa chữa tăng bao nhiêu nếu trì hoãn?

Ví dụ, một test payment có assertion yếu có thể ít tạo ra pipeline failure, nhưng impact severity và detection gap rất cao. Nó có thể được ưu tiên hơn một test UI chậm nhưng chỉ ảnh hưởng một luồng phụ.

### 6.1. Ma trận tác động và khả năng xảy ra

| Tác động | Khả năng thấp | Khả năng vừa | Khả năng cao |
|---|---|---|---|
| Cao | Ưu tiên cao nếu không có kiểm soát thay thế | Ưu tiên rất cao | Xử lý khẩn cấp |
| Vừa | Lên kế hoạch | Ưu tiên trung bình | Ưu tiên cao |
| Thấp | Theo dõi hoặc gộp đợt | Lên backlog | Xử lý theo chi phí và ảnh hưởng CI |

Đây là ma trận định hướng, không phải công thức xác suất chính xác. Quy tắc bắt buộc của security, dữ liệu hoặc release policy vẫn được áp dụng riêng.

### 6.2. Chấm điểm để sắp xếp backlog

Nhóm có thể dùng thang 1–5 cho các chiều impact, likelihood, blast radius và detection gap. Một điểm ưu tiên minh họa:

```text
priority_score =
    impact * likelihood * blast_radius * detection_gap
```

Điểm này dùng để sắp xếp tương đối trong cùng một nhóm, không phải xác suất defect. Effort nên được ghi riêng để nhóm cân nhắc giá trị so với chi phí.

Có thể thêm cost of delay hoặc change frequency nếu dữ liệu đủ tốt. Tránh thêm quá nhiều trọng số khiến điểm số khó giải thích. Ghi rõ thang đo và ví dụ cho mỗi mức để các team chấm nhất quán.

### 6.3. Tách rủi ro khỏi effort

Một hạng mục có effort cao vẫn có thể cần xử lý sớm nếu nó tạo ra rủi ro release nghiêm trọng. Một hạng mục effort thấp có thể được giải quyết ngay nếu giúp giảm nhiều retry hoặc thời gian CI.

Dùng hai trục:
- **Risk/impact:** hậu quả nếu tiếp tục để nợ tồn tại.
- **Remediation effort:** thời gian, kỹ năng và dependency cần để sửa.

Sau đó xem xét quick wins, việc bắt buộc và công việc cần dự án riêng. Không để điểm effort thấp làm trì hoãn một lỗ hổng kiểm thử có impact cao.

## 7. Ước lượng chi phí của nợ kiểm thử

Chi phí không chỉ là thời gian viết lại test. Có thể gồm:
- Worker-minutes bị tiêu tốn bởi test chậm và retry.
- Thời gian developer chờ pipeline.
- Thời gian triage và phân loại false failure.
- Thời gian sửa test sau thay đổi không liên quan.
- Chi phí duy trì fixture, environment và plugin.
- Chi phí defect escape và hotfix do test không phát hiện lỗi.
- Chi phí onboarding vì test khó hiểu hoặc không có owner.

Một ước lượng đơn giản cho chi phí CI của retry:

```text
extra_worker_minutes =
    failed_attempts * average_attempt_duration
```

Chi phí thời gian chờ của nhóm có thể ước lượng riêng:

```text
team_wait_hours =
    affected_runs * average_wait_minutes * affected_people
    / 60
```

Các công thức chỉ là mô hình gần đúng. Với pipeline song song, worker-minutes khác wall-clock time; thời gian chờ của nhiều người cũng không nhất thiết là chi phí lao động có thể cộng thẳng. Ghi rõ đơn vị và giả định khi báo cáo.

### 7.1. Ví dụ ước lượng

Giả sử một test suite có 200 lần chạy trong tháng, mỗi lần retry thêm trung bình 3 phút worker time. Phần worker time tăng thêm là 600 worker-minutes trong tháng. Nếu nhiều test có cùng vấn đề, tổng chi phí có thể đáng kể.

Đây là cách lượng hóa để so sánh xu hướng, không phải lý do duy nhất để xóa test. Cần cân nhắc giá trị phát hiện lỗi của test và chi phí xây dựng kiểm soát thay thế.

## 8. Ưu tiên xử lý nợ kiểm thử

Một cách phân nhóm thực dụng:
- **P0 — rủi ro bắt buộc:** test không bảo vệ được luồng có hậu quả nghiêm trọng, policy bắt buộc bị vi phạm hoặc pipeline cho kết quả xanh giả.
- **P1 — tác động cao:** flakiness thường xuyên, coverage gap ở luồng quan trọng, test chậm làm nghẽn merge/release.
- **P2 — tác động trung bình:** duplication, fixture khó bảo trì, runtime tăng nhưng chưa ảnh hưởng lớn.
- **P3 — cải thiện:** readability, naming, tài liệu hoặc helper nhỏ chưa gây ảnh hưởng đáng kể.

P0/P1 cần có quyết định rõ trong kế hoạch release và người chịu trách nhiệm. P2/P3 có thể được gộp vào maintenance sprint hoặc xử lý khi chạm tới component.

Không gắn P0 chỉ để thu hút chú ý. Severity phải dựa trên impact và policy, không dựa vào mức khó chịu của người báo cáo.

## 9. Chọn chiến lược xử lý phù hợp

Không phải mọi khoản nợ đều cần refactor. Có thể chọn một trong các hành động:

| Hành động | Khi phù hợp | Điều cần xác minh |
|---|---|---|
| Fix | Test có lỗi rõ, fixture sai hoặc synchronization thiếu | Failure được tái hiện và biến mất sau sửa |
| Refactor | Cấu trúc test khó hiểu, coupling cao hoặc helper trùng | Behavior và coverage vẫn được bảo toàn |
| Split | Một test lớn kiểm tra quá nhiều hành vi | Mỗi test có mục tiêu và failure diagnosis rõ |
| Merge | Nhiều test trùng lặp cùng setup/assertion | Không mất scenario độc lập |
| Replace | Công nghệ/test approach cũ không còn phù hợp | Test mới bao phủ contract và rủi ro cần thiết |
| Delete | Behavior đã bỏ, test không còn giá trị hoặc duplicate đã được chứng minh | Không còn consumer/requirement cần xác minh |
| Isolate | Shared state, resource hoặc data gây interference | Mỗi test có namespace/lifecycle riêng |
| Quarantine tạm thời | Flaky test đã xác nhận và cần thời gian sửa | Owner, expiry, observation lane và mitigation |
| Document | Rủi ro/behavior đặc thù chưa thể tự động hóa | Tài liệu có owner, review date và evidence |

### 9.1. Khi nào nên xóa test?

Xóa test có thể giảm maintenance cost nhưng cũng làm giảm khả năng phát hiện lỗi. Trước khi xóa, xác minh:
- Behavior được test đã bị loại bỏ hoặc chuyển sang contract mới.
- Test không phải kiểm soát bắt buộc.
- Không có scenario độc lập chỉ test đó bao phủ.
- Có test thay thế đủ mạnh nếu behavior vẫn quan trọng.
- Lịch sử failure/defect không cho thấy test từng bắt được lỗi có giá trị.
- Owner của component xác nhận.

Không xóa test chỉ vì nó fail nhiều lần. Nếu test flaky nhưng đang bảo vệ luồng quan trọng, cần sửa hoặc thay thế có kiểm chứng.

### 9.2. Khi nào nên refactor?

Refactor phù hợp khi:
- Test có nhiều setup lặp lại và khó hiểu.
- Helper che giấu hành vi quan trọng.
- Assertion phụ thuộc thứ tự hoặc nội dung snapshot không ổn định.
- Test gọi quá nhiều layer khiến failure khó phân loại.
- Fixture có side effect hoặc lifecycle không rõ.
- Test cần sửa mỗi lần implementation thay đổi dù contract không đổi.

Sau refactor, so sánh test selection, assertion và coverage trước/sau. Một refactor làm số test giảm mạnh cần giải thích test nào được hợp nhất và scenario nào vẫn được xác minh.

## 10. Lập kế hoạch xử lý có owner và tiêu chí hoàn thành

Mỗi debt item cần chuyển thành công việc có thể thực hiện:
- Mô tả hiện trạng và evidence.
- Hành động được chọn.
- Owner chịu trách nhiệm.
- Effort và dependency.
- Deadline hoặc sprint mục tiêu.
- Acceptance criteria.
- Cách xác minh và artifact cần lưu.
- Điều kiện đóng hoặc chuyển trạng thái.

Acceptance criteria nên đo được. Ví dụ:
- Test chạy theo protocol lặp đã định, không có first-attempt failure trong tập điều kiện đã chọn.
- Test không còn dùng shared account; mỗi worker có namespace riêng.
- P95 suite duration giảm so với baseline mà không bỏ test quan trọng.
- Assertion xác minh persisted transaction state, không chỉ HTTP status.
- Test bị quarantine đã được gỡ và gate bình thường chạy lại thành công.
- Test legacy được xóa sau khi mapping xác nhận không còn requirement hoặc consumer.

Không dùng tiêu chí chung chung như “test ổn định hơn” hoặc “refactor xong”.

### 10.1. Ví dụ remediation plan

| Debt ID | Hành động | Owner | Effort | Mốc | Tiêu chí hoàn thành |
|---|---|---|---|---|---|
| TD-014 | Cô lập browser session và fixture | Checkout QA | 3 ngày | Sprint 12 | Repeated run theo concurrency mục tiêu không có failure |
| TD-021 | Profile và tách setup dùng chung | Order team | 5 ngày | Sprint 13 | P95 duration giảm, test selection giữ nguyên |
| TD-032 | Thêm assertion trạng thái giao dịch | Payment team | 2 ngày | Sprint 12 | Test bắt được invalid state trong negative scenario |
| TD-045 | Chuẩn hóa DB container version | Data platform | 4 ngày | Sprint 14 | Migration suite chạy trên version được hỗ trợ |
| TD-051 | Xác minh consumer rồi xóa test cũ | API owner | 1 ngày | Sprint 12 | Requirement mapping cập nhật, không mất coverage |

Các owner, effort và mốc trên chỉ minh họa. Kế hoạch thật cần được thống nhất với team và gắn vào work item có thể theo dõi.

## 11. Đưa nợ kiểm thử vào backlog và sprint planning

Nợ kiểm thử nên được quản lý như công việc kỹ thuật có giá trị rõ ràng, không phải danh sách “nice to have” không bao giờ được làm.

Cách tổ chức:
1. Dùng một loại issue hoặc label thống nhất cho test debt.
2. Liên kết debt item với defect, CI run, test ID và module.
3. Review và sắp xếp theo risk/impact.
4. Chọn capacity định kỳ cho maintenance.
5. Đưa remediation vào sprint cùng feature work khi thay đổi chạm đúng component.
6. Tách project riêng cho khoản nợ lớn có dependency nhiều team.
7. Theo dõi debt age, overdue và số hạng mục mới phát sinh.
8. Xác nhận acceptance criteria trước khi đóng.

Có thể dành một phần capacity cho maintenance theo chính sách của team. Tỷ lệ cụ thể nên dựa trên mức nợ, tốc độ phát sinh và mục tiêu delivery; không áp một phần trăm cố định cho mọi tổ chức.

### 11.1. Gắn debt vào thay đổi đang diễn ra

Nếu team đang sửa một component, đây thường là thời điểm phù hợp để xử lý fixture hoặc test coupling của chính component đó. Cách này giảm chi phí context switching và tránh tiếp tục nhân bản pattern cũ.

Tuy nhiên, không mở rộng PR thành một đợt refactor lớn ngoài mục tiêu nếu làm tăng rủi ro review. Có thể tách debt item độc lập và liên kết với PR hiện tại để giữ tiến độ và ownership rõ.

## 12. Quản lý nợ flaky test

Flaky test là một nguồn nợ phổ biến vì nó làm giảm niềm tin vào quality gate. Quản lý cần dựa trên first-attempt result và evidence từng lần.

Ghi:
- Test ID và failure signature.
- Số lần chạy, số lần fail và pass.
- Retry count và quarantine age.
- Seed, order, worker, runner và dependency.
- Điều kiện tái hiện.
- Root cause đã xác nhận hoặc giả thuyết.
- Owner, fix ticket, expiry và mitigation.

Không tính test fail-then-pass là pass sạch. Retry có thể giúp pipeline tiếp tục, nhưng không được xóa dữ liệu về failure đầu tiên.

### 12.1. Xử lý theo nguyên nhân

| Nguyên nhân | Hướng khắc phục |
|---|---|
| Sleep cố định | Chờ condition hoặc event có deadline |
| Shared test data | Namespace riêng và reset rõ ràng |
| Race condition | Synchronization đúng và loại bỏ shared mutable state |
| Dependency chậm | Timeout theo từng tầng, health check và stub phù hợp |
| Test order dependency | Fixture độc lập và teardown đầy đủ |
| Clock/timezone | Fixed clock hoặc timezone được kiểm soát |
| Browser instability | Chờ condition, quản lý session và version driver |
| Resource leak | Đóng executor, connection, browser và listener |
| Retry che lỗi | Giữ first attempt và giới hạn retry |

### 12.2. Điều kiện gỡ quarantine

Không gỡ quarantine chỉ vì test pass một lần. Chọn số lần và điều kiện xác minh dựa trên failure history, mức criticality và cách test chạy trong CI. Sau khi gỡ, bật lại quality gate bình thường và theo dõi failure rate trong giai đoạn đầu.

Quarantine phải có expiry, owner, issue sửa chữa và test/biện pháp bù. Nếu ngoại lệ hết hạn mà chưa sửa, cần review lại và áp dụng chính sách gate mặc định.

## 13. Giảm runtime mà không làm mất khả năng phát hiện lỗi

Test chậm có thể là nợ, nhưng tối ưu chỉ theo thời gian có thể làm mất coverage. Trước khi thay đổi, profile để biết thời gian nằm ở đâu:
- Build/compile.
- Test discovery.
- Fixture setup.
- Database reset và seed.
- External dependency.
- Test body.
- Teardown và cleanup.
- Artifact collection.

Các hướng xử lý:
- Loại bỏ setup trùng lặp nhưng giữ isolation.
- Dùng fixture nhỏ và dữ liệu tối thiểu đủ kiểm tra.
- Chuyển test phù hợp từ end-to-end xuống component/contract layer.
- Chạy song song các test độc lập với resource riêng.
- Cache artifact/build output khi tính đúng đắn được bảo đảm.
- Tách suite nhanh và suite rộng theo mục tiêu feedback.
- Loại bỏ polling hoặc sleep không cần thiết.
- Giảm số request phụ và dữ liệu không liên quan.
- Sửa test teardown để không làm chậm cả worker.

### 13.1. Không dùng shared fixture để tối ưu một cách mù quáng

Chia sẻ fixture có thể giảm setup time nhưng tạo coupling và race. Nếu dùng chung resource, phải xác định ownership, reset policy và concurrency safety. Đo cả thời gian lẫn failure rate trước/sau để biết tối ưu có làm test kém tin cậy không.

### 13.2. Theo dõi phân vị thời gian

Dùng P50/P90/P95 theo suite và test class để phát hiện:
- Test có tail latency cao.
- Setup thỉnh thoảng chậm.
- Dependency bị nghẽn.
- Worker mất cân bằng.
- Teardown kéo dài.

So sánh trên runner tương đương và ghi rõ số lần quan sát. Một lần chạy nhanh hơn không đủ chứng minh cải thiện.

## 14. Nâng chất lượng assertion và khả năng phát hiện lỗi

Test có thể pass đều nhưng vẫn tạo nợ nếu assertion không kiểm tra behavior quan trọng.

Ví dụ assertion yếu:
- Chỉ xác nhận HTTP 200.
- Chỉ xác nhận object không null.
- Chỉ kiểm tra page có tiêu đề.
- Chỉ so sánh snapshot lớn mà không nêu ý nghĩa.
- Chỉ xác nhận event được publish nhưng không xác minh consumer effect.

Assertion mạnh hơn có thể kiểm tra:
- State persisted và transaction outcome.
- Business invariant và boundary.
- Side effect mong đợi, side effect không được phép.
- Idempotency và duplicate handling.
- Permission positive/negative path.
- Contract schema và semantic compatibility.
- Error code và failure behavior.

Mutation testing có thể giúp tìm assertion yếu bằng cách thay đổi code có chủ đích và xem test có phát hiện không. Mutation score không phải thước đo duy nhất; cần review mutant sống sót và kiểm tra xem mutation có đại diện cho lỗi nghiệp vụ thực tế hay không.

## 15. Quản lý test obsolete và test trùng lặp

Test obsolete có thể giữ contract cũ, phụ thuộc endpoint đã xóa hoặc kiểm tra behavior không còn yêu cầu. Test trùng lặp có thể làm suite chậm và tạo nhiều failure noise.

Trước khi xóa hoặc hợp nhất:
- Xem requirement và consumer hiện tại.
- Kiểm tra test selection/coverage mapping.
- Xem lịch sử defect mà test từng phát hiện.
- Xác định scenario độc lập có bị mất không.
- Chọn test còn lại làm nguồn xác minh chính.
- Cập nhật tag, tài liệu và ownership.
- Chạy regression liên quan sau khi xóa.

Không xóa hai test chỉ vì tên giống nhau. Chúng có thể kiểm tra hai contract khác nhau hoặc hai trạng thái dữ liệu khác nhau.

## 16. Quản lý fixture, test data và environment debt

Fixture debt thường xuất hiện khi test dùng dữ liệu chung, phụ thuộc trạng thái còn sót lại hoặc cần setup thủ công.

Nguyên tắc:
- Mỗi test có dữ liệu đầu vào xác định.
- Dữ liệu được namespace theo run/worker khi chạy song song.
- Setup có thể lặp lại theo quy tắc đã định.
- Teardown chỉ xóa dữ liệu do test sở hữu.
- Snapshot/seed script có version.
- Test không phụ thuộc thứ tự ngoài trường hợp được khai báo rõ.
- Environment và tool version được pin.
- Secret lấy qua secret manager, không ghi vào fixture.
- Dependency health được kiểm tra trước khi chạy.

Nếu test cần snapshot lớn, lưu reference và version thay vì sao chép file không kiểm soát. Có retention và cleanup cho snapshot cũ để tránh nợ vận hành mới.

## 17. Theo dõi hiệu quả bằng metric

Một dashboard nợ kiểm thử nên kết hợp chất lượng, chi phí và tiến độ xử lý.

| Metric | Cách đo | Ý nghĩa |
|---|---|---|
| First-attempt failure rate | Test fail lần đầu / tổng attempt đầu | Độ tin cậy trước retry |
| Flaky rate | Test có kết quả không ổn định / test được theo dõi | Phạm vi test không ổn định |
| Retry amplification | Tổng attempt / first attempt | Chi phí do retry |
| P95 suite duration | Phân vị 95 thời gian suite | Tail latency của CI |
| Quarantine age | Thời gian từ khi quarantine tới hiện tại | Nợ bị trì hoãn |
| Skipped/disabled count | Số test không chạy | Coverage bị loại khỏi gate |
| Assertion effectiveness | Mutation result hoặc defect caught theo test | Khả năng phát hiện lỗi |
| Debt backlog age | Tuổi các debt item còn mở | Mức trì trệ remediation |
| Remediation throughput | Số debt item đóng trong kỳ | Tốc độ trả nợ |
| Escaped defect linkage | Defect sau release liên kết với gap test | Hiệu quả của test selection |

Định nghĩa metric nhất quán. Ví dụ flaky rate có thể tính theo test ID có ít nhất một cặp kết quả khác nhau trong cửa sổ quan sát; first-attempt failure rate tính theo execution. Hai metric này không giống nhau.

### 17.1. Theo dõi xu hướng thay vì một snapshot

Review theo tuần hoặc release:
- Nợ mới phát sinh.
- Nợ được đóng.
- Nợ quá hạn.
- Test quarantined lâu nhất.
- Runtime và retry cost.
- Defect escape có liên quan.
- Thay đổi trong coverage và mutation findings.

Nếu số debt item tăng, kiểm tra cả chất lượng ghi nhận. Việc inventory tốt hơn có thể làm số nợ được nhìn thấy tăng dù hệ thống không xấu đi.

## 18. Governance và ownership

Quản lý nợ cần quy tắc chung nhưng ownership phải gần với component/test thực tế.

Vai trò gợi ý:
- **Test owner:** hiểu mục đích, fixture và assertion của test.
- **Component owner:** chịu trách nhiệm behavior và dependency.
- **QA/test lead:** đánh giá coverage, risk và test strategy.
- **CI/platform owner:** xử lý runtime, runner, plugin và pipeline.
- **Engineering lead:** ưu tiên capacity và xử lý dependency liên team.
- **Release owner:** xem xét rủi ro còn lại khi nợ ảnh hưởng gate/release.

Mỗi debt item cần một owner chịu trách nhiệm cập nhật trạng thái. Có thể có nhiều contributor nhưng không để ownership là một nhóm chung chung.

### 18.1. Review định kỳ

Một buổi review backlog nên trả lời:
1. Hạng mục nào đang gây nhiều chi phí CI hoặc triage nhất?
2. Có nợ nào đã làm defect lọt qua không?
3. Test quarantine/skip nào sắp hết hạn?
4. Nợ nào có thể xử lý khi component đang thay đổi?
5. Hạng mục nào bị block bởi dependency hoặc thiếu owner?
6. Remediation nào đã đạt acceptance criteria?
7. Có pattern nợ mới cần thay đổi guideline hoặc tooling không?

Review không chỉ cập nhật trạng thái. Cần quyết định thứ tự, capacity và người chịu trách nhiệm.

## 19. Ví dụ: xử lý nợ của một integration suite

Một integration suite cho Order Service mất nhiều thời gian, thỉnh thoảng fail và cần retry. Nhóm phân tích thấy:
- Một phần thời gian nằm ở việc tạo database schema cho từng test.
- Nhiều test dùng chung customer ID.
- Một số assertion chỉ kiểm tra HTTP status.
- Một test đã quarantine nhưng chưa có expiry.
- CI chỉ lưu report cuối sau retry.

### 19.1. Tạo debt items

| Debt | Tác động | Ưu tiên |
|---|---|---|
| Shared customer fixture | Race và order dependency | Cao |
| Schema setup lặp lại | Runtime tăng | Trung bình |
| Assertion chỉ kiểm tra status | Có thể bỏ sót lỗi nghiệp vụ | Cao |
| Quarantine không expiry | Gate mất coverage lâu dài | Cao |
| Artifact chỉ lưu attempt cuối | Khó điều tra | Cao |

### 19.2. Kế hoạch xử lý

1. Tạo namespace customer theo worker và attempt.
2. Tách schema setup theo suite nếu isolation vẫn được bảo đảm.
3. Thêm assertion cho persisted order state và inventory update.
4. Đặt expiry, owner và observation lane cho test quarantined.
5. Cấu hình lưu raw report của mọi attempt.
6. Chạy baseline và repeated execution sau thay đổi.
7. So sánh P95 duration, first-attempt failure rate và số retry.
8. Đóng debt item khi evidence đạt acceptance criteria.

Không nên xử lý tất cả trong một thay đổi lớn nếu làm khó xác định cải thiện đến từ đâu. Chia thành các hạng mục có thể review và đo riêng.

## 20. Mẫu record và remediation plan

Một record có thể lưu dưới dạng YAML hoặc issue fields:

```yaml
test_debt:
  id: TD-014
  title: Checkout UI test intermittently times out
  category:
    primary: flakiness
    secondary:
      - fixture-isolation
  target:
    test_id: UI-CHK-142
    suite: checkout-ui
    component: checkout
  evidence:
    first_attempt_failure_rate: "6/40"
    failure_signature: browser-action-timeout
    runs:
      - run-1042
      - run-1051
  impact:
    severity: high
    likelihood: medium
    blast_radius: medium
    detection_gap: high
    priority: P1
  remediation:
    action: isolate-browser-session-and-fixture
    owner: team-checkout
    effort: 3d
    target_sprint: 12
    acceptance_criteria:
      - no-shared-browser-session-between-workers
      - repeated-run-protocol-passes
      - first-attempt-results-retained
  status: planned
  review_date: "2026-12-18"
```

Đây là schema minh họa. Dùng giá trị quan sát được trong hệ thống thật; không điền tỷ lệ, severity hoặc owner theo phỏng đoán. Record cần liên kết ticket và lưu lịch sử thay đổi.

### 20.1. Tiêu chí đóng debt item

Một hạng mục chỉ nên đóng khi:
- Hành động remediation đã hoàn tất.
- Acceptance criteria được kiểm chứng bằng evidence.
- Test selection và coverage quan trọng vẫn được bảo toàn.
- Metric trước/sau đã được so sánh nếu mục tiêu là runtime hoặc flakiness.
- Quarantine/skip/waiver liên quan đã được gỡ hoặc cập nhật.
- Owner xác nhận và tài liệu/metadata đã cập nhật.
- Không còn follow-up chưa được gán owner.

Nếu xử lý một phần, tách phần còn lại thành debt item mới hoặc ghi rõ trạng thái partial. Không đóng chỉ vì code đã merge.

## 21. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ đo số lượng test | Không thấy test yếu hoặc flaky | Kết hợp failure, coverage, assertion và runtime |
| Xem mọi test chậm là vô ích | Có thể bỏ test bảo vệ luồng quan trọng | Profile và đánh giá giá trị phát hiện |
| Xóa test flaky ngay | Mất coverage và lịch sử failure | Tái hiện, sửa hoặc thay thế có kiểm chứng |
| Chỉ retry để pipeline xanh | Che first-attempt failure | Lưu từng attempt và triage |
| Không có owner | Debt backlog không được xử lý | Gán owner cá nhân/nhóm chịu trách nhiệm |
| Không có acceptance criteria | Không biết khi nào trả nợ xong | Đặt tiêu chí đo được |
| Chỉ refactor helper | Không cải thiện assertion hoặc isolation | Xác định nguyên nhân và mục tiêu chất lượng |
| Dồn mọi debt vào sprint cuối | Nợ tích lũy và release risk | Gắn debt với component và review định kỳ |
| Dùng điểm số như sự thật tuyệt đối | Ưu tiên sai do dữ liệu kém | Ghi giả định và review định tính |
| Đóng issue sau khi merge | Chưa xác minh behavior | Chỉ đóng sau readback/test evidence |
| Quarantine không expiry | Test bị loại khỏi gate lâu dài | Owner, deadline và observation lane |

## 22. Checklist quản lý nợ kiểm thử

**Inventory và evidence**
- [ ] Mỗi debt item có ID, test/component và loại nợ.
- [ ] Có report, run ID, metric hoặc defect liên quan.
- [ ] Có mô tả hiện tượng quan sát được và điều kiện xuất hiện.
- [ ] Đã phân biệt test debt với product defect.
- [ ] Có owner và ngày review.

**Tác động và ưu tiên**
- [ ] Đã đánh giá impact severity và likelihood.
- [ ] Đã xem blast radius và detection gap.
- [ ] Đã xem change frequency và cost of delay.
- [ ] Effort được ghi riêng với risk.
- [ ] Các policy bắt buộc/non-waivable được xử lý riêng.

**Kế hoạch xử lý**
- [ ] Đã chọn fix, refactor, split, merge, replace, delete, isolate hoặc quarantine.
- [ ] Có owner, effort, dependency và mốc mục tiêu.
- [ ] Có acceptance criteria đo được.
- [ ] Có biện pháp bù và expiry nếu quarantine/waiver.
- [ ] Có capacity trong backlog/sprint.

**Xác minh và đóng**
- [ ] Có evidence trước/sau.
- [ ] First-attempt failure và retry được phân biệt.
- [ ] Runtime/flake/coverage metric được so sánh khi phù hợp.
- [ ] Test quan trọng không bị mất coverage.
- [ ] Quarantine/skip/waiver liên quan đã được gỡ hoặc review.
- [ ] Owner xác nhận và debt record được cập nhật.
- [ ] Follow-up còn lại có owner riêng.

Quản lý nợ kiểm thử là quá trình liên tục: phát hiện từ dữ liệu CI và defect, ghi inventory có bằng chứng, đánh giá tác động và chi phí, ưu tiên theo rủi ro rồi lập remediation plan có owner và acceptance criteria. Nhóm cần đo cả độ tin cậy, thời gian chạy, chi phí retry, khoảng trống phát hiện và tuổi backlog. Chỉ đóng khoản nợ sau khi xác minh rằng test suite đã tốt hơn mà vẫn bảo vệ được hành vi quan trọng.

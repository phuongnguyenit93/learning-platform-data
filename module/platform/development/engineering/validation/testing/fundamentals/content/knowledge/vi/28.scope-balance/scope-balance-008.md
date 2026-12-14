# Tiêu chí bắt đầu, tiêu chí kết thúc và quyết định chấp nhận rủi ro

> **Chương:** Cân bằng phạm vi  
> **Module:** VALIDATION_TESTING_FUNDAMENTALS — xây dựng nền tảng kiểm thử phần mềm từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận lỗi và đánh giá mức bao phủ theo rủi ro.

## 1. Vì sao cần tiêu chí bắt đầu và kết thúc rõ ràng?

Một nhóm chuẩn bị phát hành tính năng đặt vé mới. Test case đã được viết, nhưng môi trường QA đang dùng nhầm phiên bản payment adapter, dữ liệu ghế đã bị một nhóm khác thay đổi và tài khoản kiểm thử không có quyền hoàn tiền. Nếu bắt đầu chạy toàn bộ suite ngay, nhiều kết quả fail hoặc blocked sẽ không phản ánh chất lượng của build cần phát hành.

Sau vài ngày, nhóm có 96% test đã chạy và 98% test đã chạy là PASS. Tuy nhiên, hai test còn lại kiểm tra hoàn tiền và quyền truy cập giữa tenant; một test đang BLOCKED vì thiếu sandbox, test còn lại NOT RUN. Có một defect mức cao chưa sửa, nhưng chỉ ảnh hưởng một luồng ít dùng. Release có nên được phép tiếp tục không?

Không thể trả lời chỉ bằng phần trăm pass. Nhóm cần biết:
- Điều kiện nào phải sẵn sàng trước khi bắt đầu kiểm thử?
- Kết quả nào phải đạt trước khi kết thúc một vòng kiểm thử?
- Bằng chứng nào chứng minh các điều kiện đó?
- Những rủi ro còn lại là gì?
- Ai có thẩm quyền quyết định chấp nhận rủi ro và phát hành?

**Entry criteria (tiêu chí bắt đầu)** là các điều kiện tối thiểu phải được đáp ứng trước khi một hoạt động kiểm thử hoặc một giai đoạn kiểm thử được bắt đầu. Chúng giúp bảo đảm nhóm có đủ test basis, build, môi trường, dữ liệu, quyền truy cập và khả năng quan sát để tạo ra kết quả có ý nghĩa.

**Exit criteria (tiêu chí kết thúc)** là các điều kiện được thống nhất trước để xác định khi nào một hoạt động kiểm thử hoặc giai đoạn kiểm thử có thể được xem là hoàn tất. Chúng thường bao gồm phạm vi test đã thực hiện, kết quả, defect còn mở, coverage, evidence và các rủi ro tồn dư.

**Risk acceptance (chấp nhận rủi ro)** là quyết định có chủ đích của người hoặc vai trò có thẩm quyền rằng tổ chức sẽ tiếp tục trong khi biết một rủi ro cụ thể vẫn còn tồn tại, với phạm vi, lý do, biện pháp giảm thiểu và trách nhiệm được ghi nhận.

Ba khái niệm liên kết với nhau nhưng có chức năng khác nhau:
- Entry criteria trả lời: “Đã đủ điều kiện để bắt đầu tạo bằng chứng chưa?”
- Exit criteria trả lời: “Đã có đủ bằng chứng để kết thúc giai đoạn này chưa?”
- Risk acceptance trả lời: “Với phần rủi ro còn lại, ai quyết định có thể tiếp tục và chịu trách nhiệm?”

### Mục tiêu học tập

Sau bài này, người học có thể:
- Phân biệt entry criteria, exit criteria, release criteria và risk acceptance.
- Xác định readiness của build, test basis, môi trường, dữ liệu và con người.
- Đặt blocker threshold và điều kiện dừng/tiếp tục kiểm thử.
- Xác định exit evidence thay vì chỉ dựa vào tỷ lệ test pass.
- Đánh giá defect còn mở, test chưa chạy, coverage và residual risk.
- Phân biệt việc ghi nhận rủi ro với quyết định chấp nhận rủi ro.
- Xác định decision owner và vai trò cung cấp khuyến nghị.
- Ghi lại quyết định go/no-go, ngoại lệ, mitigation, rollback và thời hạn xem xét.
- Áp dụng release gate cho một tình huống có test blocked và defect còn mở.

## 2. Phân biệt các loại tiêu chí và quyết định

Những thuật ngữ này đôi khi được dùng lẫn nhau, nhưng phạm vi của chúng khác nhau.

| Khái niệm | Câu hỏi chính | Thời điểm sử dụng | Ví dụ |
|---|---|---|---|
| Entry criteria | Đã sẵn sàng bắt đầu chưa? | Trước hoạt động/giai đoạn test | Build deploy được, test basis được duyệt, dữ liệu sẵn sàng. |
| Exit criteria | Đã hoàn tất giai đoạn test chưa? | Trong hoặc cuối giai đoạn | Critical tests PASS, blocker được xử lý, evidence đầy đủ. |
| Release criteria | Có đủ điều kiện phát hành không? | Trước quyết định release | Không còn defect cấm phát hành, rollback sẵn sàng. |
| Acceptance criteria | Tính năng phải đáp ứng điều gì? | Khi xác định requirement và nghiệm thu | Khách chỉ có một hold ACTIVE cho một ghế. |
| Risk acceptance | Có chấp nhận rủi ro còn lại không? | Khi quyết định tiếp tục/ngoại lệ | Chấp nhận defect mức trung bình trong phạm vi có workaround. |
| Stop criteria | Khi nào phải dừng hoặc tạm ngưng test? | Trong quá trình thực hiện | Môi trường sai build, dữ liệu bị hỏng, test có thể tác động hệ thống ngoài phạm vi. |

Entry và exit criteria có thể được đặt ở nhiều cấp:
- Một test case.
- Một test suite.
- Một cấp độ kiểm thử.
- Một chu kỳ regression.
- Một đợt UAT.
- Một release candidate.
- Một đợt phát hành production.

Không dùng tiêu chí của một cấp thay cho cấp khác. Ví dụ unit test đạt exit criteria không đồng nghĩa system test hoặc release đã đạt điều kiện.

## 3. Entry criteria là điều kiện sẵn sàng, không phải lời hứa chất lượng

Entry criteria giúp tránh bắt đầu một hoạt động khi các yếu tố cần thiết chưa sẵn sàng. Chúng không chứng minh sản phẩm không có defect.

Một bộ entry criteria thường xét sáu nhóm:

1. **Test basis:** requirement, acceptance criteria, API contract và scope đủ rõ.
2. **Build:** phiên bản xác định, triển khai được và có thể truy xuất.
3. **Environment:** hệ thống, dependency, config và observability sẵn sàng.
4. **Test data:** dữ liệu đúng trạng thái, an toàn và có thể tái tạo.
5. **People/access:** người thực hiện có quyền và hiểu phạm vi.
6. **Execution control:** test procedure, tooling, logging và defect workflow hoạt động.

### 3.1. Ví dụ entry criteria cho system testing

| Điều kiện | Bằng chứng cần có | Nếu chưa đạt |
|---|---|---|
| Scope và requirement được xác nhận | Requirement version, acceptance criteria | Làm rõ hoặc ghi assumption được duyệt. |
| Build đúng được triển khai | Build ID, commit, deployment record | Không bắt đầu test trên build không xác định. |
| Smoke test nền tảng PASS | Smoke report | Điều tra lỗi khởi động hoặc dependency. |
| Môi trường ổn định | Health check, config/version | Sửa môi trường hoặc hoãn. |
| Test data sẵn sàng | Fixture inventory, setup result | Chuẩn bị lại dữ liệu. |
| Account/role phù hợp | Access check | Cấp đúng quyền test. |
| Test case ưu tiên được review | Test plan/review record | Hoàn thiện oracle và steps. |
| Defect workflow sẵn sàng | Tracker/project/triage owner | Thiết lập cách ghi nhận và xử lý. |

### 3.2. Không đặt entry criteria quá cứng hoặc quá lỏng

Quá cứng:
- Đòi hỏi mọi test case đều hoàn thiện trước khi exploratory testing bắt đầu.
- Yêu cầu mọi dependency bên ngoài hoàn hảo dù test có thể dùng sandbox.
- Không cho bắt đầu bất kỳ test nào khi còn một lỗi nhỏ không liên quan.

Quá lỏng:
- Bắt đầu trên build không rõ phiên bản.
- Dùng dữ liệu sai tenant hoặc sai trạng thái.
- Không có expected result.
- Không có quyền xem log/evidence.
- Không biết ai xử lý blocker.

Tiêu chí cần tương xứng với mục tiêu và rủi ro của hoạt động.

## 4. Readiness của test basis và phạm vi

Trước khi bắt đầu, nhóm phải biết đang kiểm thử điều gì và dựa trên căn cứ nào.

Kiểm tra:
- Requirement và acceptance criteria có phiên bản.
- Phạm vi in-scope/out-of-scope được thống nhất.
- Business rules và error behavior đủ rõ.
- API/event contract phù hợp với build.
- Các dependency và integration points được xác định.
- Rủi ro trọng yếu đã được ghi nhận.
- Test case có expected result/oracle.
- Thay đổi mới nhất đã được phản ánh vào test design.

Nếu requirement chưa rõ, có thể thực hiện exploratory hoặc discovery testing với mục tiêu học hỏi được ghi rõ. Không nên giả vờ rằng một test có expected result chưa được thống nhất đã xác minh requirement.

### 4.1. Assumption cần được quản lý

Nếu nhóm phải dùng giả định:
- Ghi rõ giả định.
- Nêu nguồn hoặc người xác nhận.
- Đánh giá ảnh hưởng nếu giả định sai.
- Đặt người chịu trách nhiệm xác minh.
- Không biến giả định thành requirement chính thức một cách âm thầm.

## 5. Readiness của build và deployment

Một build có thể cài đặt được nhưng chưa chắc đủ điều kiện để kiểm thử.

Entry checks nên xác nhận:
- Build ID/commit/tag.
- Các service version tương thích.
- Migration cần thiết đã áp dụng.
- Feature flag đúng.
- Config và endpoint đúng environment.
- Artifact checksum hoặc nguồn build khi cần.
- Deployment hoàn tất.
- Health/readiness check của dependency.
- Không có deployment khác đang ghi đè trong lúc test.

### 5.1. Build thay đổi trong lúc test

Nếu build được cập nhật giữa chừng:
- Xác định test nào đã chạy trên build cũ.
- Đánh giá thay đổi ảnh hưởng đến test basis.
- Chạy lại smoke và test bị ảnh hưởng.
- Tạo execution record mới hoặc liên kết build rõ.
- Không gộp kết quả từ nhiều build thành một báo cáo mà không phân biệt.

## 6. Readiness của môi trường và dependency

Môi trường kiểm thử cần đủ gần với mục tiêu để kết quả có ý nghĩa, đồng thời đủ an toàn để test có thể chạy lặp lại.

### 6.1. Checklist môi trường

- Base URL và service endpoint đúng.
- Database/schema/migration đúng version.
- Queue/topic/subscription hoạt động.
- Payment/email/SMS sandbox được cấu hình.
- Identity provider và test accounts sẵn sàng.
- DNS/TLS/network policy phù hợp.
- Feature flags và secrets được cấp an toàn.
- Log, metric, trace và dashboard có thể truy cập.
- Clock/timezone/locale được xác định.
- Backup/restore hoặc reset strategy sẵn sàng khi cần.

### 6.2. Phân biệt dependency unavailable với product defect

Nếu payment sandbox ngừng hoạt động:
- Test thanh toán thật có thể BLOCKED.
- Các test unit/API không phụ thuộc sandbox vẫn có thể chạy.
- Nhóm phải ghi rõ test nào bị ảnh hưởng và phần nào vẫn có evidence.

Không ghi FAIL cho sản phẩm nếu test chưa thực thi được hành vi mục tiêu do dependency ngoài phạm vi. Cũng không ghi PASS chỉ vì bỏ qua dependency đó.

## 7. Readiness của test data và account

Dữ liệu sai có thể làm test cho kết quả sai hoặc gây ảnh hưởng tới người dùng khác.

Entry criteria về data nên xác định:
- Dữ liệu synthetic hay đã được mask.
- Tenant, role và ownership.
- State ban đầu.
- Mốc thời gian/expiry.
- Quan hệ giữa các record.
- Khả năng tạo lại dữ liệu.
- Cleanup/TTL.
- Quyền truy cập.
- Cách tránh xung đột khi chạy song song.

Ví dụ kiểm thử giữ ghế:
- Show phải ở trạng thái OPEN.
- Ghế A12 phải AVAILABLE.
- Không có hold ACTIVE.
- Hai account H1/H2 có quyền đặt.
- Clock hoặc thời hạn hold được kiểm soát.
- Mỗi test có namespace hoặc fixture riêng.

### 7.1. Không dùng dữ liệu production tùy tiện

Dùng synthetic hoặc dữ liệu đã được xử lý theo policy. Nếu cần production-like data, phải có quyền, biện pháp bảo vệ, masking, retention và giới hạn truy cập phù hợp. Không đưa secret hoặc dữ liệu cá nhân không cần thiết vào log và evidence.

## 8. Readiness của con người, công cụ và quy trình

Một giai đoạn test không sẵn sàng nếu không ai biết:
- Ai chạy test?
- Ai phân tích failure?
- Ai nhận blocker?
- Ai có thể sửa environment?
- Ai triage defect?
- Ai ra quyết định kết thúc hoặc phát hành?

Ngoài ra, cần:
- Công cụ test hoạt động.
- License/runner/agent sẵn sàng.
- Test account và role được cấp.
- Hướng dẫn chạy và báo lỗi có thể truy cập.
- Kênh liên lạc/triage có owner.
- Lịch chạy phù hợp với dependency và stakeholder.

Không cần mọi người có mặt cùng lúc, nhưng ownership và cách escalation phải rõ.

## 9. Stop criteria và blocker threshold

Entry criteria trả lời có nên bắt đầu. Trong khi thực hiện, nhóm cũng cần điều kiện dừng hoặc tạm ngưng khi test không còn tạo bằng chứng đáng tin hoặc có thể gây hại.

**Blocker** là vấn đề ngăn một hoạt động quan trọng tiếp tục hoặc khiến kết quả hiện tại không thể được tin cậy. **Blocker threshold** là ngưỡng đã thống nhất để xác định vấn đề nào buộc phải dừng, hoãn hoặc escalated.

### 9.1. Ví dụ blocker threshold

| Tình huống | Hành động thường phù hợp | Lý do |
|---|---|---|
| Build sai hoặc không xác định | Stop test trên build đó | Kết quả không gắn với candidate cần đánh giá. |
| Database bị hỏng hoặc fixture lẫn tenant | Pause phạm vi bị ảnh hưởng | Test có thể tạo kết luận sai hoặc tác động dữ liệu. |
| Authentication test account mất quyền | Block các test cần role đó | Không thể xác minh authorization đúng. |
| Payment sandbox unavailable | Block payment integration; tiếp tục phần độc lập | Dependency cần thiết chưa sẵn sàng. |
| P0 security/data integrity defect | Stop release assessment, escalate | Rủi ro nghiêm trọng cần xử lý/decision chính thức. |
| Một test visual nhỏ flaky | Ghi nhận, cô lập và đánh giá | Không nhất thiết chặn toàn bộ test suite. |
| Log chứa secret thật | Dừng thu thập/chia sẻ artifact bị ảnh hưởng, xử lý theo incident policy | Evidence không an toàn. |

Các ví dụ không phải severity policy chung. Tổ chức cần định nghĩa ngưỡng theo sản phẩm, compliance và mức hậu quả.

### 9.2. Blocker có phạm vi

Một blocker có thể chặn:
- Một test case.
- Một nhóm test.
- Một môi trường.
- Một integration.
- Một release gate.

Không tự động suy ra một test blocked nghĩa toàn bộ chương trình phải dừng. Ngược lại, không thu hẹp blocker nghiêm trọng để tránh ảnh hưởng tiến độ.

## 10. Đặt ngưỡng severity và điều kiện không thể miễn trừ

Một release gate có thể đặt các điều kiện không được miễn trừ theo quy trình thông thường, ví dụ:
- Không có defect đã xác nhận gây mất dữ liệu nghiêm trọng.
- Không có lỗ hổng bảo mật vượt ngưỡng chính sách.
- Không vi phạm yêu cầu pháp lý hoặc compliance bắt buộc.
- Không có lỗi làm sai giao dịch tài chính theo phạm vi critical.
- Không có failure trong luồng sống còn mà chưa có biện pháp bảo vệ được phê duyệt.

Những điều kiện này cần được định nghĩa trước, có owner và escalation path. Nếu tổ chức có emergency exception, phải chỉ rõ ai có quyền phê duyệt, căn cứ nào cho phép ngoại lệ và nghĩa vụ kiểm soát sau phát hành.

### 10.1. Severity không tự quyết định release

Severity đo mức tác động; release decision cần thêm:
- Khả năng xảy ra.
- Phạm vi người dùng.
- Mức phơi nhiễm.
- Workaround.
- Khả năng phát hiện.
- Residual risk.
- Biện pháp rollback/mitigation.
- Cam kết pháp lý và vận hành.

Không giảm severity để làm cho gate trông như đã đạt. Ghi severity đúng, sau đó decision owner đánh giá rủi ro còn lại theo governance.

## 11. Exit criteria phải được định nghĩa trước khi chạy

Exit criteria giúp nhóm biết bằng chứng nào là đủ. Chúng cần được thống nhất trước test execution để tránh thay đổi mục tiêu sau khi thấy kết quả.

Một exit criteria tốt:
- Cụ thể và có thể kiểm chứng.
- Gắn với scope, risk và release.
- Có nguồn dữ liệu/evidence.
- Nêu mẫu số và trạng thái.
- Có owner xác nhận.
- Có cách xử lý ngoại lệ.
- Không tạo động cơ che giấu failure.

### 11.1. Các nhóm exit criteria

1. **Execution:** test trong scope đã chạy hoặc trạng thái còn lại được giải thích.
2. **Results:** test critical đạt kết quả yêu cầu.
3. **Defects:** defect còn mở nằm trong ngưỡng chấp nhận hoặc được xử lý.
4. **Coverage:** requirement/risk quan trọng có bằng chứng.
5. **Environment:** không có vấn đề môi trường làm sai lệch kết luận.
6. **Evidence:** report, log, trace và decision record đầy đủ.
7. **Residual risk:** rủi ro chưa xử lý được công bố.
8. **Decision:** người có thẩm quyền xác nhận kết thúc/release.

### 11.2. Ví dụ exit criteria cho regression

- Tất cả test critical trong release scope đã chạy.
- Tất cả test critical PASS; mọi exception được ghi và escalated.
- Không còn P0/P1 defect chưa được xử lý theo policy.
- Defect P2 còn mở có impact, workaround và owner.
- Requirement/risk coverage có trạng thái PASS/FAIL/BLOCKED/NOT RUN.
- Các test blocked có lý do và kế hoạch.
- Flaky tests được phân loại; không tính lần retry PASS để xóa lần fail đầu.
- Build/config/test data được ghi rõ.
- Regression result được review và ký xác nhận.

Ngưỡng cụ thể phải được thống nhất trước. “Tất cả critical test PASS” không có nghĩa mọi test đều PASS nếu test không critical còn blocked; các ngoại lệ vẫn phải được công bố.

## 12. Exit evidence: bằng chứng nào chứng minh đã kết thúc?

Exit criteria chỉ có giá trị khi có evidence hỗ trợ.

Một evidence pack có thể gồm:

| Evidence | Nội dung | Câu hỏi được trả lời |
|---|---|---|
| Test execution summary | Pass/fail/blocked/not run và mẫu số | Đã chạy những gì? |
| Build/deployment record | Version, commit, environment | Đã kiểm tra build nào? |
| Requirements traceability | Requirement ↔ test ↔ result | Yêu cầu nào đã được kiểm tra? |
| Risk register | Risk, control, residual risk | Rủi ro nào còn lại? |
| Defect summary | Severity, status, owner, workaround | Lỗi nào chưa được giải quyết? |
| Coverage report | Metric, scope, numerator/denominator | Độ bao phủ được đo ra sao? |
| Environment readiness | Dependency, config, data, health | Kết quả có đáng tin không? |
| Regression evidence | Test liên quan tới thay đổi | Fix có gây tác động ngoài dự kiến? |
| Security/compliance evidence | Scan, review, approval theo policy | Gate bắt buộc có đạt? |
| Decision record | Go/no-go, owner, exception | Ai quyết định và dựa trên gì? |
| Rollback/monitoring plan | Trigger, owner, runbook | Có thể giảm tác động sau release không? |

Không cần đính kèm mọi log thô vào báo cáo tổng hợp. Cần liên kết đến evidence có quyền truy cập, retention và khả năng truy xuất phù hợp.

## 13. PASS, FAIL, BLOCKED và NOT RUN không thể gộp

Một báo cáo trung thực phải tách trạng thái test:

| Trạng thái | Ý nghĩa | Cách diễn giải |
|---|---|---|
| PASS | Test chạy và đáp ứng expected result | Có evidence cho phạm vi test đó. |
| FAIL | Test chạy và phát hiện sai lệch | Cần defect/triage hoặc điều tra. |
| BLOCKED | Không thể chạy/kết luận vì điều kiện | Chưa có bằng chứng về behavior mục tiêu. |
| NOT RUN | Chưa thực hiện | Khoảng trống phạm vi. |
| INCONCLUSIVE | Evidence không đủ để kết luận | Cần làm rõ hoặc chạy lại có kiểm soát. |
| SKIPPED | Chủ động bỏ qua theo điều kiện đã định | Phải ghi lý do và người phê duyệt khi liên quan gate. |

Không tính BLOCKED, NOT RUN hoặc SKIPPED thành PASS. Không xóa FAIL ban đầu chỉ vì lần chạy lại pass; cần phân loại flaky và lưu lịch sử.

### 13.1. Tỷ lệ pass có mẫu số rõ

Ví dụ:
- 180 test PASS.
- 8 test FAIL.
- 7 test BLOCKED.
- 5 test NOT RUN.
- Tổng scope: 200 test.

Tỷ lệ pass trên tổng số test là 180/200 = 90%. Tỷ lệ pass trên test đã thực thi có kết quả là 180/188 ≈ 95,7% nếu loại riêng blocked/not run theo định nghĩa báo cáo. Cả hai cách tính đều cần nêu rõ mẫu số; không chọn cách làm đẹp số liệu.

## 14. Defect còn mở và exit decision

Một defect còn mở không tự động có nghĩa không thể release. Nhưng cũng không thể coi defect đã được chấp nhận chỉ vì đã có ticket.

Đối với mỗi defect còn mở, cần biết:
- Defect ID và trạng thái.
- Severity và priority.
- Hành vi/requirement bị ảnh hưởng.
- Người dùng/dữ liệu/tenant bị ảnh hưởng.
- Tần suất và khả năng khai thác.
- Workaround có an toàn và khả thi không.
- Có test hoặc monitoring để phát hiện không.
- Fix có thể triển khai ngay hay cần thêm thời gian.
- Risk owner và decision owner.
- Thời hạn xử lý hoặc xem xét lại.

### 14.1. Defect critical và defect có workaround

Một lỗi UI nhỏ có workaround rõ có thể được đánh giá khác lỗi có thể gây mất tiền hoặc lộ dữ liệu. Tuy nhiên, workaround phải:
- Được kiểm chứng.
- Có hướng dẫn và owner.
- Không tạo rủi ro lớn hơn.
- Có khả năng thực hiện trong thực tế.
- Được thông báo tới nhóm liên quan khi cần.

Workaround không tự động xóa defect hoặc residual risk.

## 15. Residual risk: phần rủi ro còn lại sau kiểm thử

**Residual risk (rủi ro tồn dư)** là rủi ro còn lại sau khi đã áp dụng biện pháp kiểm soát, kiểm thử, sửa lỗi hoặc giảm thiểu hiện có.

Ví dụ:
- Một browser cũ chưa được kiểm tra vì không còn môi trường.
- Payment sandbox không tái hiện đầy đủ behavior production.
- Một defect P2 còn mở nhưng có workaround.
- Một test concurrency bị blocked do hạ tầng không ổn định.
- Một vùng code critical có coverage thấp nhưng được bảo vệ bằng integration/monitoring khác.

### 15.1. Ghi residual risk đủ cụ thể

Mỗi risk nên có:
- Mô tả sự kiện có thể xảy ra.
- Điều kiện kích hoạt.
- Hậu quả và phạm vi.
- Khả năng/độ không chắc chắn.
- Bằng chứng đã có.
- Phần chưa được kiểm tra.
- Mitigation/workaround.
- Monitoring và trigger.
- Owner.
- Decision/expiry date.

Không ghi “còn vài rủi ro nhỏ” vì không thể hành động hoặc kiểm tra.

### 15.2. Risk register mẫu

| ID | Residual risk | Bằng chứng/giới hạn | Mitigation | Owner | Trạng thái |
|---|---|---|---|---|---|
| RR-01 | Một browser version ít dùng chưa được xác minh | Test environment unavailable | Giới hạn hỗ trợ/monitor lỗi client | Product + QA | Chờ quyết định |
| RR-02 | Payment callback duplicate ở tải cao chưa được chạy trên sandbox | Concurrency test blocked | Idempotency key, DB constraint, alert | Payment owner | Chấp nhận có điều kiện |
| RR-03 | Defect P2 ở export CSV | Có workaround dùng export async | Hướng dẫn workaround, fix ở patch kế tiếp | Product owner | Theo dõi |

Bảng chỉ minh họa. Mức chấp nhận phải theo policy và quyền của tổ chức.

## 16. Chấp nhận rủi ro phải là quyết định tường minh

Ghi nhận risk không có nghĩa risk đã được chấp nhận. Việc một nhóm tiếp tục công việc hoặc một release được lên lịch cũng không tự động là phê duyệt.

Một quyết định risk acceptance cần nêu:
1. **Risk:** chính xác điều gì có thể xảy ra?
2. **Impact:** ai hoặc điều gì bị ảnh hưởng?
3. **Evidence:** điều gì đã được kiểm tra và chưa được kiểm tra?
4. **Mitigation:** đang có biện pháp nào?
5. **Residual risk:** phần rủi ro còn lại là gì?
6. **Decision:** chấp nhận, từ chối, hoãn hay yêu cầu thêm bằng chứng?
7. **Owner:** ai có thẩm quyền và chịu trách nhiệm?
8. **Validity:** quyết định áp dụng cho release/scope/thời hạn nào?
9. **Review trigger:** sự kiện nào buộc đánh giá lại?
10. **Communication:** ai cần được thông báo?

### 16.1. Một risk acceptance tốt có phạm vi và thời hạn

Ví dụ:
- Chỉ áp dụng cho release 2.8.2.
- Chỉ ảnh hưởng browser phiên bản cũ không còn nằm trong support policy.
- Có workaround đã được kiểm chứng.
- Có monitoring metric và ngưỡng rollback.
- Hết hạn khi release 2.8.3 hoặc sau 14 ngày.
- Product/release owner có thẩm quyền phê duyệt theo policy.

Không chấp nhận rủi ro chung chung, vô thời hạn hoặc không xác định owner.

## 17. Ai có quyền quyết định?

Vai trò cụ thể tùy governance, nhưng cần phân biệt người cung cấp evidence, người sở hữu risk và người có quyền quyết định release.

| Vai trò | Trách nhiệm thường gặp |
|---|---|
| Tester/QA | Thực hiện test, báo cáo evidence, defect, coverage và giới hạn; đưa ra khuyến nghị. |
| Test lead/QA lead | Đánh giá test readiness, execution status, exit evidence và residual test risk. |
| Developer/engineering owner | Đánh giá nguyên nhân, kỹ thuật, khả năng sửa, workaround và rollback kỹ thuật. |
| Product owner/business owner | Đánh giá tác động nghiệp vụ và mức chấp nhận trade-off trong phạm vi được ủy quyền. |
| Security/privacy/compliance owner | Đánh giá rủi ro thuộc lĩnh vực và áp dụng quyền phê duyệt/veto theo policy. |
| Operations/SRE | Xác nhận monitoring, capacity, runbook, deployment và recovery readiness. |
| Release owner/change authority | Điều phối hoặc đưa ra quyết định go/no-go theo thẩm quyền chính thức. |

QA có thể khuyến nghị NO-GO khi evidence chưa đủ hoặc rủi ro vượt ngưỡng. QA không tự động là người có quyền chấp nhận mọi rủi ro nghiệp vụ, tài chính, bảo mật hoặc compliance. Người quyết định phải được chỉ định trong governance.

### 17.1. Không dùng im lặng làm approval

- Không phản hồi không có nghĩa đồng ý.
- Một ticket được assign không có nghĩa risk được chấp nhận.
- Một cuộc họp không có decision record không tạo approval rõ.
- Một lời nói “cứ release đi” cần được ghi lại theo quy trình chính thức và xác định người có thẩm quyền.

### 17.2. Non-waivable gates

Một số yêu cầu pháp lý, bảo mật, an toàn hoặc chính sách nội bộ có thể không được miễn trừ bởi release owner thông thường. Khi đó phải dùng authority/exception process được quy định; không tự giả định một vai trò có thể override mọi gate.

## 18. Go/No-Go: quyết định dựa trên bằng chứng và ngưỡng

Một quyết định release nên kết hợp:
- Entry readiness đã đạt.
- Exit criteria đã được đánh giá.
- Critical tests và critical risks.
- Defect còn mở.
- Blocked/not run.
- Residual risk.
- Security/compliance constraints.
- Rollback, monitoring và support readiness.
- Risk acceptance hợp lệ nếu có ngoại lệ.

### 18.1. Ma trận quyết định minh họa

| Điều kiện | Go | Conditional go | No-go |
|---|---|---|---|
| Critical test | PASS | Có ngoại lệ được phép, có evidence thay thế | FAIL/BLOCKED vượt ngưỡng |
| Critical defect | Không còn | Không áp dụng nếu policy cấm waiver | Còn defect không được miễn |
| Defect mức thấp hơn | Trong ngưỡng | Có owner/workaround/deadline | Tác động vượt ngưỡng |
| Coverage | Critical risks có evidence | Có gap được chấp nhận tường minh | Gap critical không có quyết định |
| Environment | Đã xác minh | Có giới hạn được đánh giá | Không tin cậy |
| Rollback/monitoring | Sẵn sàng | Có biện pháp thay thế được duyệt | Không thể giảm thiểu hậu quả |
| Approval | Đủ owner | Có risk acceptance hợp lệ | Thiếu người có thẩm quyền |

“Conditional go” chỉ có ý nghĩa nếu tổ chức định nghĩa điều kiện và người phê duyệt. Nếu không, hãy dùng go/no-go rõ ràng và ghi các hành động còn lại.

### 18.2. Không bù trừ gate bắt buộc bằng điểm coverage cao

Một release có 99% line coverage vẫn không được tự động qua gate nếu còn lỗ hổng critical, sai dữ liệu tài chính hoặc test bắt buộc chưa chạy. Coverage cao ở vùng ít rủi ro không bù được bằng chứng thiếu ở vùng critical.

## 19. Ví dụ thực tế: release tính năng đặt vé

### 19.1. Entry criteria

Trước system/regression testing:
- Build web và booking-service đúng version.
- Database migration hoàn tất.
- Payment sandbox hoạt động.
- Test account cho customer, support và tenant admin sẵn sàng.
- Show/seat fixtures có thể tạo lại.
- Acceptance criteria về hold, payment, refund và ticket đã được xác nhận.
- Smoke test PASS.
- Logs/traces có thể truy xuất.
- Test case critical đã review.

Nếu payment sandbox chưa sẵn sàng, có thể bắt đầu unit/API tests không phụ thuộc sandbox. Nhưng không thể tuyên bố payment integration đã được xác minh.

### 19.2. Exit criteria

Trước release:
- 100% test critical đã chạy và PASS.
- Không có P0/P1 defect mở theo policy.
- Concurrency test chứng minh tối đa một hold ACTIVE cho mỗi show/seat.
- Callback duplicate không tạo payment/ticket logic trùng.
- Authorization tenant boundary PASS.
- Regression cho checkout, cancel và ticket retrieval PASS.
- Các test blocked/not run có lý do và residual risk.
- Monitoring, rollback và support runbook sẵn sàng.
- Decision record được owner có thẩm quyền ký.

Các con số và điều kiện là ví dụ. Nhóm phải định nghĩa ngưỡng thật trước khi bắt đầu test.

### 19.3. Một defect còn mở

Giả sử có defect P2: trên một browser cũ, nhãn phụ của trang lịch sử đơn bị cắt. Browser đó không còn thuộc support policy, nhưng vẫn có một số khách sử dụng.

Nhóm cần:
- Xác minh browser version và tỷ lệ người dùng.
- Xác định thông tin nào bị che và có ảnh hưởng hoàn thành tác vụ không.
- Kiểm tra workaround.
- Xem xét support policy và nghĩa vụ thông báo.
- Ghi residual risk, monitoring và owner.
- Để product/release owner quyết định trong phạm vi thẩm quyền.

Không tự đóng defect hoặc ghi “accepted” chỉ vì đã quyết định release.

### 19.4. Trường hợp phải No-Go

Giả sử payment callback duplicate tạo hai vé và có thể thu tiền hai lần. Nếu policy cấm phát hành khi có nguy cơ duplicate financial side effect, release phải No-Go cho tới khi:
- Fix được triển khai.
- Retest và integration/concurrency evidence PASS.
- Idempotency/invariant được xác minh.
- Monitoring và recovery được kiểm tra.

Không dùng risk acceptance thông thường để bỏ qua một gate bắt buộc.

## 20. Ghi nhận quyết định release

Một decision record tối thiểu nên gồm:

~~~text
RELEASE:
Build / commit:
Environment:
Decision date/time:
Decision owner:
Contributors:

ENTRY CRITERIA:
- Passed:
- Not met:
- Exceptions:

EXIT CRITERIA:
- Critical test results:
- Overall execution status:
- Requirement/risk coverage:
- Defect summary:
- Blocked / not run:
- Evidence links:

RESIDUAL RISKS:
- Risk ID:
- Impact / likelihood:
- Mitigation / workaround:
- Monitoring / rollback trigger:
- Risk owner:
- Expiry / review date:

RISK ACCEPTANCE:
- Explicit decision:
- Scope:
- Rationale:
- Authorized approver:
- Conditions:
- Expiration / review trigger:

RELEASE DECISION:
GO / CONDITIONAL GO / NO-GO

ACTIONS:
- Action:
- Owner:
- Due date:
~~~

Không cần mọi decision record có đúng định dạng này, nhưng các thông tin cốt lõi phải có thể truy xuất.

## 21. Rollback, monitoring và điều kiện xem xét lại

Chấp nhận rủi ro không có nghĩa ngừng kiểm soát. Với release có residual risk, phải xác định cách phát hiện và giảm thiểu khi rủi ro xảy ra.

### 21.1. Monitoring

Có thể theo dõi:
- Error rate và failure rate.
- Payment mismatch/duplicate.
- Booking conflict.
- Queue lag và task failure.
- Latency theo percentile.
- Support ticket/complaint.
- Security alert.
- Browser/device-specific failure.

Metric phải có baseline, ngưỡng và người theo dõi. Một dashboard không có owner hoặc alert threshold không phải mitigation đủ mạnh.

### 21.2. Rollback trigger

Nêu rõ:
- Điều kiện kích hoạt rollback.
- Ngưỡng metric.
- Người có quyền kích hoạt.
- Runbook và thứ tự thao tác.
- Dữ liệu cần bảo toàn.
- Cách xử lý transaction/side effect đã xảy ra.
- Kênh thông báo.
- Điều kiện cho phép deploy lại.

Rollback code không nhất thiết hoàn tác được payment, email, event hoặc dữ liệu đã phát sinh. Với side effect không thể đảo ngược, cần compensation và recovery plan.

## 22. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm tốt hơn |
|---|---|---|
| Bắt đầu test khi chưa xác định build | Kết quả không gắn với release candidate. | Xác minh build/deployment trước. |
| Entry criteria yêu cầu mọi thứ hoàn hảo | Làm chậm hoạt động độc lập có thể bắt đầu. | Đặt readiness theo scope và dependency. |
| Bỏ qua test blocked | Tạo ảo giác coverage đầy đủ. | Ghi blocked, impact và kế hoạch. |
| Chỉ dùng tỷ lệ pass làm exit criteria | Bỏ sót test critical và risk. | Kết hợp critical tests, defect, coverage và evidence. |
| Thay exit criteria sau khi thấy kết quả | Tạo gate tùy tiện. | Thống nhất trước, thay đổi có approval và lịch sử. |
| Coi defect có ticket là đã chấp nhận | Không có quyết định hoặc owner. | Risk acceptance tường minh. |
| QA tự nhận mọi rủi ro release | Sai quyền hạn và trách nhiệm. | Chỉ định decision owner theo governance. |
| Im lặng được xem là đồng ý | Không có approval có thể kiểm chứng. | Ghi quyết định và người phê duyệt. |
| Workaround không được xác minh | Mitigation có thể không hoạt động. | Test workaround và ghi giới hạn. |
| Rollback chỉ nghĩ tới code | Không xử lý side effect/dữ liệu. | Có recovery/compensation plan. |
| Gộp BLOCKED vào PASS | Báo cáo sai trạng thái evidence. | Giữ trạng thái riêng và nêu mẫu số. |
| Risk acceptance không có thời hạn | Ngoại lệ trở thành vĩnh viễn. | Đặt expiry và review trigger. |

## 23. Bài tập thực hành: quyết định release có điều kiện hay không

### Tình huống

Nhóm chuẩn bị release phiên bản 3.4 của nền tảng đặt vé. Báo cáo cuối đợt test cho biết:
- 240 test case trong scope.
- 220 PASS.
- 5 FAIL.
- 10 BLOCKED do payment sandbox không ổn định.
- 5 NOT RUN do thiếu thiết bị browser cũ.
- Một defect P1: callback thanh toán có thể bị xử lý lặp trong một cửa sổ retry hiếm.
- Một defect P2: nội dung hướng dẫn trên màn hình nhỏ bị cắt.
- Unit và API tests cho giá vé PASS.
- Concurrency test giữ ghế PASS trên database test.
- Security test tenant isolation PASS.
- Chưa có integration test callback với sandbox ổn định.
- Rollback code đã diễn tập; chưa diễn tập compensation cho giao dịch thanh toán đã thành công.
- Product owner đề nghị release vì lịch chiến dịch đã công bố.

### Yêu cầu

1. Xác định các entry criteria quan trọng đã đạt và chưa đạt.
2. Phân loại 5 FAIL, 10 BLOCKED và 5 NOT RUN theo mức ảnh hưởng; nêu thông tin còn thiếu.
3. Đề xuất exit criteria cần được đáp ứng trước release.
4. Đánh giá P1 callback duplicate và P2 UI defect theo rủi ro.
5. Xác định residual risk do thiếu integration test payment.
6. Nêu ai cung cấp đánh giá, ai sở hữu risk và ai có quyền quyết định.
7. Đề xuất điều kiện để GO, CONDITIONAL GO hoặc NO-GO theo policy.
8. Nếu risk acceptance được phép, ghi rõ scope, mitigation, monitoring, expiry và approver.
9. Nêu điều kiện rollback/compensation.
10. Viết decision record ngắn với bằng chứng và hành động còn lại.

### Gợi ý lời giải

- Không thể kết luận release chỉ từ 220/240 PASS. Cần biết 5 FAIL thuộc test nào, severity nào và có ảnh hưởng critical path không.
- 10 BLOCKED payment test là khoảng trống đáng kể nếu payment là luồng critical. Không tính chúng thành PASS.
- 5 NOT RUN browser cũ cần đối chiếu support policy và tỷ lệ người dùng; không mặc nhiên là blocker nếu browser không còn được hỗ trợ, nhưng residual risk cần ghi.
- P1 callback duplicate có thể tạo side effect tài chính/vé trùng. Nếu policy không cho phép waiver hoặc compensation chưa sẵn sàng, đây là NO-GO.
- Thiếu integration test payment làm giảm bằng chứng về provider/adapter và callback thực. Cần khôi phục sandbox hoặc có evidence thay thế được owner có thẩm quyền chấp nhận.
- QA/test lead báo cáo evidence và khuyến nghị; engineering/payment owner đánh giá kỹ thuật; product/business owner sở hữu tác động nghiệp vụ trong phạm vi được ủy quyền; release authority quyết định theo governance; security/compliance owner tham gia nếu có gate liên quan.
- Conditional go chỉ phù hợp nếu P1 được giải quyết hoặc có exception hợp lệ theo policy, mitigation được kiểm chứng, monitoring/rollback/compensation sẵn sàng và decision được ghi rõ.
- Nếu policy cấm waiver cho duplicate payment hoặc không thể giảm hậu quả, quyết định phải là NO-GO.
- Risk acceptance phải có release/build cụ thể, risk ID, rationale, approver, owner, mitigation, expiry và trigger xem xét lại.

Không có một đáp án duy nhất nếu thiếu policy của tổ chức. Điều quan trọng là người học phải nêu rõ dữ kiện còn thiếu, gate bắt buộc và quyền quyết định.

## 24. Checklist trước khi bắt đầu, kết thúc và phát hành

### Entry readiness

- [ ] Scope, requirement và acceptance criteria có phiên bản?
- [ ] Test basis và oracle đủ rõ?
- [ ] Build/commit/deployment xác định?
- [ ] Smoke/health checks đạt?
- [ ] Environment/config/dependency phù hợp?
- [ ] Test data/account/role sẵn sàng và an toàn?
- [ ] Tooling, log, trace và defect workflow hoạt động?
- [ ] Owner cho test, blocker và triage được chỉ định?

### Exit evidence

- [ ] Critical tests đã chạy và đạt theo ngưỡng?
- [ ] PASS/FAIL/BLOCKED/NOT RUN được tách riêng?
- [ ] Defect còn mở có severity, impact, owner và disposition?
- [ ] Requirement/risk coverage có mẫu số và trạng thái?
- [ ] Test blocked/not run có lý do và residual risk?
- [ ] Regression và security/compliance evidence phù hợp?
- [ ] Build/environment/evidence links đầy đủ?
- [ ] Monitoring, support và rollback/recovery sẵn sàng?

### Explicit risk acceptance

- [ ] Risk cụ thể và impact được ghi?
- [ ] Residual risk và phần chưa được kiểm tra được nêu?
- [ ] Mitigation/workaround đã được kiểm chứng?
- [ ] Risk owner và decision owner đúng thẩm quyền?
- [ ] Approval được ghi rõ, không dựa vào im lặng?
- [ ] Scope, release và thời hạn được giới hạn?
- [ ] Expiry/review trigger và monitoring owner được chỉ định?
- [ ] Gate không thể miễn trừ đã được kiểm tra?

### Release decision

- [ ] Go/no-go dựa trên exit criteria đã thống nhất?
- [ ] Các ngoại lệ có decision record?
- [ ] Rollback/compensation trigger và runbook sẵn sàng?
- [ ] Hành động còn lại có owner và deadline?
- [ ] Các bên cần thiết đã nhận thông tin?

## 25. Ghi nhớ

**Entry criteria xác nhận sự sẵn sàng để bắt đầu; exit criteria xác nhận bằng chứng cần có để kết thúc; risk acceptance ghi nhận quyết định có thẩm quyền đối với rủi ro còn lại.** Ba việc không thể thay thế nhau. Một môi trường sẵn sàng không chứng minh sản phẩm đúng; một tỷ lệ test pass cao không chứng minh critical risk đã được kiểm tra; một defect được ghi nhận không có nghĩa rủi ro đã được chấp nhận.

Hãy định nghĩa tiêu chí trước khi chạy, gắn mỗi tiêu chí với evidence và owner, phân biệt PASS/FAIL/BLOCKED/NOT RUN, ghi rõ defect và residual risk, rồi để đúng decision owner quyết định theo governance. Nếu có ngoại lệ, nêu phạm vi, lý do, mitigation, monitoring, rollback/compensation, thời hạn và trigger xem xét lại. Những gate về an toàn, bảo mật, pháp lý hoặc policy không được miễn trừ bởi người không có thẩm quyền.

Trước khi cho phép một release tiếp tục, hãy hỏi: **“Điều kiện bắt đầu có đủ để tin kết quả không, bằng chứng kết thúc có bao phủ rủi ro trọng yếu không, và ai đã chấp nhận tường minh phần rủi ro còn lại?”**

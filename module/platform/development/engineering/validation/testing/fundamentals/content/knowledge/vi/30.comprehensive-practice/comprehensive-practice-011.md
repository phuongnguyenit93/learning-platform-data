# Giải thích phạm vi, rủi ro còn lại và giới hạn của bộ kiểm thử đã xây

Một nhóm chuẩn bị phát hành phiên bản mới của nền tảng học tập. Bộ kiểm thử có 420 test case; 398 test PASS, 8 test FAIL và 14 test BLOCKED. Dashboard hiển thị 94,8% pass rate. Nhóm phát triển cho rằng các lỗi còn lại chỉ liên quan giao diện phụ, nhưng trong danh sách BLOCKED có test kiểm tra quyền truy cập bài nộp giữa hai tenant. Một test payment retry đang FAIL; test migration trên bản sao dữ liệu lớn chưa chạy; một số test end-to-end được retry tự động và chỉ lần chạy cuối được hiển thị là PASS.

Nếu báo cáo chỉ ghi “94,8% test PASS, sẵn sàng phát hành”, người ra quyết định có thể hiểu nhầm rằng mọi rủi ro quan trọng đã được kiểm tra. Một báo cáo có trách nhiệm phải giải thích **đã kiểm tra điều gì, bằng chứng mạnh đến đâu, điều gì chưa được kiểm tra, rủi ro nào còn lại và giới hạn nào khiến kết luận không thể mở rộng hơn**.

Kết quả kiểm thử là bằng chứng hỗ trợ quyết định. Nó không chứng minh tuyệt đối rằng sản phẩm không còn defect. Một test PASS chỉ cho biết test đó đạt expected trong điều kiện, dữ liệu, phiên bản và môi trường cụ thể. Một test chưa chạy hoặc BLOCKED không cung cấp bằng chứng đạt; một test FAIL là tín hiệu cần đánh giá; một risk chưa được kiểm tra vẫn còn tồn tại dù pass rate tổng thể cao.

Bài học thuộc chương **Thực hành tổng hợp** của module **VALIDATION_TESTING_FUNDAMENTALS**. Module xây dựng nền tảng kiểm thử từ phân biệt error, defect, failure đến verification, validation, cấp độ và loại kiểm thử; người học thiết kế test case, chuẩn bị dữ liệu và môi trường, lựa chọn kiểm thử thủ công hoặc tự động, ghi nhận defect và đánh giá mức bao phủ theo rủi ro. Bài này hướng dẫn chuyển kết quả kỹ thuật thành báo cáo rõ ràng, cân bằng và có thể dùng để quyết định phát hành.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định và mô tả phạm vi đã kiểm thử theo feature, build, environment, test level và dữ liệu.
2. Phân biệt test được thiết kế, đã thực thi, PASS, FAIL, BLOCKED, SKIPPED và chưa chạy.
3. Đánh giá sức mạnh evidence dựa trên độ liên quan, tính đầy đủ, tính lặp lại và khả năng truy vết.
4. Nhận diện known gaps, exclusions, assumptions và giới hạn của test suite.
5. Phân tích residual risk sau khi đã thực hiện kiểm thử và biện pháp giảm thiểu.
6. Phân biệt kết luận có căn cứ với tuyên bố vượt quá bằng chứng.
7. Trình bày kết quả theo nhu cầu của developer, QA, product owner, vận hành và người ra quyết định.
8. Viết báo cáo có phạm vi, số liệu, defect, evidence, gap và risk owner rõ ràng.
9. Đưa ra khuyến nghị GO, CONDITIONAL GO hoặc NO-GO kèm điều kiện và người chịu trách nhiệm.
10. Tránh các lỗi overclaiming như gọi pass rate là chất lượng, coi test chưa chạy là covered hoặc tuyên bố không còn lỗi.
11. Chuẩn bị thông tin cần thiết cho release review và quyết định chấp nhận residual risk.

## 1. Vì sao phải báo cáo phạm vi và giới hạn?

Một bộ test có thể chạy hàng nghìn lần nhưng chỉ kiểm tra một phần hành vi. Người đọc cần biết phần nào nằm trong phạm vi và phần nào chưa được xác minh.

Ví dụ, câu “đã kiểm thử chức năng đăng ký lớp” quá rộng. Nó không cho biết:

- Chỉ test API hay cả UI?
- Có kiểm tra học viên không đủ quyền không?
- Có test lớp vừa hết chỗ không?
- Có test hai request cạnh tranh chỗ cuối không?
- Có test retry sau timeout không?
- Có test database migration từ phiên bản trước không?
- Có test trên mobile/browser được hỗ trợ không?
- Có test với dữ liệu lịch sử hoặc dữ liệu lớn không?

Một báo cáo tốt thu hẹp câu kết luận vào đúng phạm vi có evidence. Nếu chỉ test happy path qua API trên một build, báo cáo phải nói rõ điều đó. Không mở rộng kết luận thành “đăng ký lớp hoạt động đúng trong mọi tình huống”.

### 1.1. Báo cáo là một phần của test deliverable

Test execution tạo ra kết quả; báo cáo giúp người khác hiểu kết quả và đưa ra quyết định. Một báo cáo hữu ích cần:

- Có thể truy ngược tới requirement, risk và test case.
- Gắn với build, environment và thời điểm cụ thể.
- Phân biệt kết quả đã quan sát với suy luận.
- Nêu rõ khoảng trống và lý do.
- Đưa ra hành động tiếp theo, owner và deadline.
- Ghi điều kiện làm thay đổi khuyến nghị.

### 1.2. Kết quả không đồng nghĩa với quyết định phát hành

Tester cung cấp evidence và đánh giá risk. Quyền quyết định phát hành thuộc vai trò được tổ chức chỉ định. Khuyến nghị của QA nên nêu căn cứ và điều kiện, để người có thẩm quyền có thể chấp nhận hoặc từ chối residual risk một cách có thông tin.

## 2. Xác định tested scope

Tested scope là phần sản phẩm, requirement, risk, cấu hình và hành vi thực sự được đưa vào kiểm thử trong một đợt đánh giá.

### 2.1. Phạm vi chức năng

Ghi feature hoặc capability đã kiểm tra:

- Đăng nhập và quản lý session.
- Đăng ký lớp.
- Nộp bài và tải file.
- Chấm điểm.
- Thanh toán và hoàn tiền.
- Báo cáo và xuất dữ liệu.
- Phân quyền theo role/tenant.

Không chỉ liệt kê tên module. Nêu condition hoặc workflow cụ thể đã kiểm tra.

### 2.2. Phạm vi requirement và risk

Liên kết:

- Requirement ID và version.
- Acceptance criteria.
- Business rule.
- Risk ID và mức ưu tiên.
- Test condition/test case.
- Execution run và evidence.

Ví dụ:

| Requirement/risk | Phạm vi test | Kết quả |
| --- | --- | --- |
| REQ-REG-01 | Học viên ACTIVE đăng ký lớp OPEN còn chỗ qua API | PASS |
| REQ-REG-02 | Lớp đã đầy thì API từ chối | PASS |
| R-REG-03 | Retry cùng operation key không tạo đăng ký trùng | FAIL |
| R-SEC-02 | Học viên tenant khác không xem được bài nộp | BLOCKED |
| R-DB-01 | Migration trên bản sao dữ liệu lớn | NOT RUN |

Bảng cho thấy một feature có thể có nhiều mức evidence. Không nên tóm tắt tất cả thành một trạng thái “đã test”.

### 2.3. Phạm vi test level và kỹ thuật

Ghi loại test đã thực hiện:

- Unit và component/service tests.
- API và contract tests.
- Integration tests với database, broker, storage hoặc identity provider.
- UI và end-to-end journeys.
- Security, accessibility, compatibility.
- Performance, load, stress hoặc resilience.
- Migration, backup/restore và recovery.
- Manual exploratory testing.

Nếu không chạy một loại test, nêu rõ khi loại đó có liên quan tới risk hoặc release criteria. Không cần liệt kê mọi loại test không liên quan.

### 2.4. Phạm vi build và artifact

Một kết luận phải gắn với phiên bản:

- Product version.
- Build ID/pipeline run.
- Commit hoặc artifact digest.
- Deployment ID.
- Service versions liên quan.
- Database schema/migration version.
- Test suite revision.

Trong hệ thống nhiều service, ghi version của từng component có ảnh hưởng. Nếu API và worker đang chạy hai version khác nhau, báo cáo cần nêu điều đó thay vì chỉ ghi version của frontend.

### 2.5. Phạm vi environment và configuration

Ghi:

- Environment ID: integration, staging, UAT hoặc môi trường khác.
- Region, cluster, namespace.
- OS, browser, device hoặc client version.
- Database, broker, cache và storage version.
- Locale/timezone.
- Feature flags và config snapshot/version.
- Network profile hoặc proxy khi có liên quan.

Không suy rộng kết quả từ một môi trường sang mọi môi trường. Nếu chỉ test trên staging với một cấu hình, ghi rõ giới hạn đó.

### 2.6. Phạm vi dữ liệu

Mô tả:

- Dataset/fixture version.
- Số lượng và loại record.
- Tenant hoặc namespace.
- Trạng thái dữ liệu ban đầu.
- Dữ liệu biên đã thử.
- Dữ liệu lịch sử hoặc dữ liệu giả lập.
- Seed cho test ngẫu nhiên.
- Cleanup và tính cô lập.

Test với 100 record không chứng minh pipeline xử lý đúng 100 triệu record. Test với dữ liệu giả không chứng minh toàn bộ đặc điểm của dữ liệu production.

### 2.7. In-scope, out-of-scope và not applicable

Ba khái niệm cần phân biệt:

- **In-scope:** được đưa vào kế hoạch và có tiêu chí đánh giá.
- **Out-of-scope:** được loại khỏi đợt kiểm thử theo quyết định có lý do.
- **Not applicable:** không áp dụng cho sản phẩm hoặc release trong điều kiện đã xác định.

Out-of-scope không có nghĩa là đã PASS. Not applicable cần căn cứ và người xác nhận nếu ảnh hưởng tới risk/release. Không loại một test khỏi mẫu số chỉ vì test khó chạy hoặc đang FAIL.

## 3. Phân biệt trạng thái test và ý nghĩa bằng chứng

| Trạng thái | Ý nghĩa | Có evidence thực thi? | Có thể kết luận đạt? |
| --- | --- | --- | --- |
| Designed | Đã có test condition/case | Chưa nhất thiết | Không |
| Ready | Có dữ liệu và môi trường, sẵn sàng chạy | Chưa | Không |
| PASS | Đã chạy và actual đạt expected | Có | Có, trong phạm vi test |
| FAIL | Đã chạy và actual không đạt expected | Có | Không |
| BLOCKED | Không thể hoàn thành do điều kiện cản trở | Có thể có một phần | Không |
| SKIPPED | Bị bỏ qua theo cấu hình hoặc quyết định | Thường không | Không |
| NOT RUN | Chưa thực thi | Không | Không |
| FLAKY | Kết quả không ổn định giữa các lần chạy tương đương | Có, nhưng mâu thuẫn | Chưa thể kết luận ổn định |
| N/A | Được xác nhận không áp dụng | Không cần nếu hợp lệ | Không phải PASS; loại khỏi scope theo policy |

### 3.1. Designed không phải verified

Một test case có thể được viết và review nhưng chưa chạy. Nó chứng minh nhóm đã thiết kế cách kiểm tra, không chứng minh sản phẩm đáp ứng requirement.

### 3.2. Executed không phải passed

Test FAIL đã cung cấp evidence về sai lệch. Nó thuộc phạm vi đã thực thi nhưng không đạt expected. Khi báo cáo, cần tách execution coverage khỏi passing coverage.

### 3.3. BLOCKED là một khoảng trống

Test bị BLOCKED có thể do:

- Environment không sẵn sàng.
- Thiếu account hoặc permission.
- Dependency không hoạt động.
- Dataset chưa được tạo.
- Build không deploy được.
- Test harness hoặc công cụ lỗi.

Nếu test kiểm tra risk cao, BLOCKED có thể là lý do ngăn release. Không đổi BLOCKED thành PASS chỉ vì test không tìm thấy defect.

### 3.4. Retry và flaky result

Nếu test FAIL ở lần đầu và PASS khi retry, cần báo cả hai. Retry có thể che:

- Race condition.
- Timeout.
- Shared data contamination.
- Clock/timing dependency.
- Resource contention.

Một lần PASS sau retry không xóa failure ban đầu. Cần có flaky policy, owner và evidence.

## 4. Đánh giá sức mạnh evidence

Evidence strength mô tả mức độ mà bằng chứng hỗ trợ một kết luận cụ thể. Không có thang điểm chung cho mọi tổ chức; có thể dùng phân loại định tính để làm rõ mức tin cậy.

### 4.1. Bốn chiều đánh giá

**Relevance – tính liên quan:** Evidence có trực tiếp kiểm tra requirement hoặc risk đang được nói tới không?

**Completeness – tính đầy đủ:** Có precondition, input, expected/actual, build, environment và kết quả cần thiết không?

**Reliability – độ tin cậy:** Test có deterministic, oracle độc lập, dữ liệu ổn định và assertion phù hợp không?

**Traceability – khả năng truy vết:** Có thể nối evidence tới test case, run, build, requirement, defect và artifact không?

Evidence mạnh cần đủ cả bốn chiều ở mức phù hợp. Một screenshot có thể liên quan đến lỗi hiển thị nhưng không chứng minh database đã lưu đúng. Một unit test PASS có thể mạnh cho business logic nhưng yếu cho transaction ở database thật.

### 4.2. Mô hình phân loại evidence

| Mức | Mô tả | Cách diễn giải |
| --- | --- | --- |
| Strong | Test trực tiếp, điều kiện kiểm soát, oracle rõ, build/environment xác định và artifact truy vết được | Hỗ trợ kết luận trong phạm vi đã test |
| Moderate | Test liên quan nhưng còn một số giả định, dependency được thay hoặc phạm vi hạn chế | Hỗ trợ kết luận có điều kiện |
| Weak | Evidence gián tiếp, thiếu metadata, test không ổn định hoặc oracle chưa rõ | Chỉ là tín hiệu, cần xác minh thêm |
| None | Chưa chạy hoặc không có evidence liên quan | Không thể kết luận đã xác minh |

Phân loại này không phải điểm chất lượng tuyệt đối. Hãy nêu vì sao evidence được xếp mức đó và nó hỗ trợ kết luận nào.

### 4.3. Ví dụ về evidence theo tầng

Requirement: không tạo đăng ký trùng khi client retry cùng operation key.

- Unit test PASS với fake repository: evidence tốt cho logic quyết định trong service; chưa chứng minh database constraint hoặc concurrency.
- Service test PASS với recording repository: evidence cho orchestration và event intent; chưa chứng minh persistence thật.
- Integration test PASS với database thật và hai request đồng thời: evidence mạnh hơn cho transaction/uniqueness trong môi trường đó.
- E2E test PASS một lần: chứng minh một journey hoạt động; chưa đủ để chứng minh mọi race/retry condition.

Các tầng bổ sung nhau. Không xếp evidence chỉ theo tên loại test; xem test objective và dependency thật.

### 4.4. Oracle ảnh hưởng sức mạnh evidence

Test có thể chạy ổn định nhưng expected sai hoặc quá yếu. Ví dụ test chỉ assert API trả HTTP 200 trong khi response body, database state hoặc quyền truy cập sai. Evidence của test đó không hỗ trợ kết luận nghiệp vụ.

Hãy xác định nguồn expected:

- Requirement/acceptance criteria.
- API/event contract.
- Business rule đã duyệt.
- Invariant.
- Golden dataset được review.
- Oracle độc lập hoặc phép tính đối chiếu.

Nếu expected chưa rõ, ghi ambiguity và không tuyên bố requirement đã được xác minh.

## 5. Known gaps: những gì chưa được xác minh

Known gap là phần cần kiểm tra nhưng chưa có bằng chứng đủ mạnh, hoặc đã được loại khỏi phạm vi với lý do. Báo cáo cần liệt kê gap theo risk và trạng thái.

### 5.1. Các loại gap

- Requirement chưa có test.
- Test đã thiết kế nhưng chưa chạy.
- Test BLOCKED do môi trường/dữ liệu.
- Test FAIL chưa được sửa hoặc xác minh.
- Platform/browser/locale chưa được thử.
- Boundary hoặc negative condition chưa có test.
- Integration dependency chưa được kiểm tra thật.
- Volume/performance chưa đại diện.
- Security/accessibility chưa đánh giá.
- Migration/rollback/recovery chưa có evidence.
- Test bị quarantine hoặc flaky.

### 5.2. Phân biệt gap và exclusion

Gap là thiếu bằng chứng hoặc phần chưa đáp ứng tiêu chí. Exclusion là quyết định loại khỏi scope. Một exclusion vẫn có thể tạo residual risk và cần người có thẩm quyền chấp nhận.

Ví dụ:

| Item | Trạng thái | Lý do | Risk/next action |
| --- | --- | --- | --- |
| Browser Safari | Out-of-scope | Chưa nằm trong platform support của release này | Product owner xác nhận scope |
| Migration dữ liệu lớn | BLOCKED | Chưa có bản sao dữ liệu đủ kích thước | Tạo dataset và chạy trước rollout |
| Retry payment | FAIL | Có thể tạo transaction trùng | Block release cho payment flow |
| Accessibility keyboard flow | NOT RUN | Thiếu thời gian test trong sprint | Ghi risk và lên lịch xác minh |

### 5.3. Không che gap bằng cách đổi mẫu số

Nếu test bị bỏ khỏi scope, ghi:

- Item nào bị loại.
- Lý do.
- Người phê duyệt.
- Risk còn lại.
- Điều kiện để đưa lại vào scope.

Không âm thầm loại FAIL/BLOCKED khỏi dashboard để tăng pass rate.

## 6. Residual risk sau kiểm thử

Residual risk là rủi ro còn lại sau các biện pháp phòng ngừa, kiểm soát và kiểm thử đã thực hiện. Kiểm thử có thể giảm uncertainty và phát hiện defect, nhưng không loại bỏ mọi rủi ro.

### 6.1. Vì sao risk còn lại?

- Không thể kiểm tra mọi input, trạng thái và tổ hợp.
- Test environment không giống production hoàn toàn.
- Một số dependency ngoài phạm vi kiểm soát.
- Dữ liệu production lớn hoặc đa dạng hơn fixture.
- Race/timing hiếm khó tái hiện.
- Một số test chưa chạy hoặc bị blocked.
- Requirement chưa rõ hoặc thay đổi.
- Defect có thể tồn tại ở đường đi chưa được chọn.
- Test oracle có thể không phát hiện mọi sai lệch.

### 6.2. Ghi residual risk cụ thể

Mỗi risk còn lại nên có:

- Risk ID và mô tả scenario.
- Điều kiện kích hoạt.
- Tác động có thể xảy ra.
- Likelihood/impact hoặc risk rating theo policy.
- Evidence đã có.
- Gap/assumption còn lại.
- Mitigation hiện có.
- Contingency/rollback/monitoring.
- Owner chấp nhận risk.
- Thời hạn xem xét lại.

Tránh ghi “còn một số rủi ro nhỏ” mà không chỉ ra scenario và impact.

### 6.3. Risk score là công cụ ưu tiên

Một mô hình thường dùng là:

Risk score = Likelihood × Impact.

Có thể chấm likelihood và impact theo thang ordinal. Điểm số giúp so sánh tương đối; nó không phải xác suất chính xác và không thay thế đánh giá chuyên môn. Security, privacy, safety, financial hoặc regulatory risk có thể cần quy tắc escalation riêng.

### 6.4. Mitigation không đồng nghĩa đã loại bỏ risk

Ví dụ:

- Rate limit giảm khả năng abuse nhưng không chứng minh không còn lỗ hổng authorization.
- Monitoring phát hiện lỗi sớm nhưng không ngăn lỗi xảy ra.
- Rollback giảm thời gian ảnh hưởng nhưng không khôi phục dữ liệu đã mất nếu không có recovery plan.
- Manual review giảm risk dữ liệu sai nhưng phụ thuộc người thực hiện và quy trình.

Báo cáo cần phân biệt preventive control, detective control và recovery control.

### 6.5. Risk acceptance

Risk acceptance là quyết định có chủ đích của người có thẩm quyền rằng tổ chức chấp nhận residual risk trong điều kiện xác định. Một acceptance record nên nêu:

- Risk và impact.
- Lý do chấp nhận.
- Phạm vi và thời hạn.
- Mitigation/monitoring.
- Owner.
- Điều kiện kích hoạt review hoặc rollback.

Tester không tự chấp nhận risk thay cho product owner, security owner hoặc release authority.

## 7. Giới hạn của test suite

Test suite là tập test được thiết kế và duy trì trong một phạm vi. Nó có giới hạn do thiết kế, dữ liệu, môi trường, oracle, công cụ và cách thực thi.

### 7.1. Giới hạn về phạm vi

- Chỉ cover requirement được xác định.
- Không tự động kiểm tra requirement chưa được ghi nhận.
- Không bao quát mọi platform hoặc cấu hình.
- Có thể không kiểm tra mọi role, tenant hoặc dữ liệu lịch sử.

### 7.2. Giới hạn về dữ liệu

- Fixture có thể không phản ánh phân phối production.
- Dataset nhỏ không đại diện volume lớn.
- Dữ liệu giả có thể bỏ qua encoding, corruption hoặc legacy anomalies.
- Seed và generator có thể không tạo đủ trường hợp hiếm.

### 7.3. Giới hạn về môi trường

- Test environment có topology khác production.
- Dependency có thể là mock hoặc sandbox.
- Network, latency, quota và resource khác thực tế.
- Một số feature flag hoặc replica chưa được thử.
- Browser/device matrix có thể chưa đầy đủ.

### 7.4. Giới hạn về oracle và assertion

- Expected có thể thiếu hoặc mơ hồ.
- Assertion chỉ kiểm tra một phần response.
- Test dùng cùng logic với production để tính expected.
- Test không kiểm tra side effect hoặc state cuối.
- Snapshot/golden data có thể lỗi thời.

### 7.5. Giới hạn về thời gian và concurrency

- Test race hiếm có thể không tái hiện trong số lần chạy hữu hạn.
- Performance test chỉ đo trong duration/load profile đã chọn.
- Deadline/scheduler test có thể mô phỏng clock thay vì chờ thời gian thật.
- Test async có thể không kiểm tra mọi delivery order.

### 7.6. Giới hạn của automation

- Automation chỉ thực hiện những condition được lập trình.
- UI automation có thể không phản ánh đầy đủ usability.
- Test script cũng có defect.
- Retry/quarantine có thể che failure.
- Test automation không thay thế exploratory testing hoặc review requirement.

### 7.7. Giới hạn thống kê

Nếu một test không fail trong 100 lần chạy, điều đó không chứng minh failure probability bằng 0. Với test ngẫu nhiên, cần ghi số lần chạy, seed, phân phối input và cách chọn mẫu. Không chuyển tỷ lệ quan sát thành xác suất tổng quát nếu không có mô hình thống kê phù hợp.

## 8. Phân biệt claim có căn cứ và claim vượt quá bằng chứng

Một claim tốt nêu rõ chủ thể, phạm vi, điều kiện, thời điểm và evidence.

| Claim có căn cứ | Vì sao có thể nói | Claim không được hỗ trợ | Vấn đề |
| --- | --- | --- | --- |
| “Các test API cho REQ-01 đến REQ-04 PASS trên build 3.6.1 tại integration-qa-02.” | Có scope/build/environment/run rõ | “API hoàn toàn không có lỗi.” | Không thể suy rộng sang mọi behavior |
| “Hai request retry với cùng operation key tạo một record trong 50 lần chạy test integration.” | Nêu condition và số lần quan sát | “Hệ thống không bao giờ tạo duplicate.” | Hữu hạn lần chạy không chứng minh tuyệt đối |
| “Không phát hiện truy cập chéo tenant trong 12 test case đã thực thi.” | Claim gắn với test set cụ thể | “Dữ liệu tenant được bảo vệ tuyệt đối.” | Chưa bao phủ mọi path và role |
| “Migration đã PASS trên snapshot 10 GB với schema version X.” | Có dataset và version cụ thể | “Migration an toàn cho mọi database production.” | Chưa bao phủ mọi volume/shape |
| “Performance đạt p95 dưới 500 ms ở 300 virtual users trong 20 phút.” | Có workload và thời gian đo | “Hệ thống luôn nhanh.” | Không áp dụng cho mọi tải |
| “Test chưa chạy cho Safari được ghi nhận là gap.” | Trạng thái minh bạch | “Safari tương thích vì Chrome PASS.” | Browser engine và behavior khác nhau |
| “Test payment retry đang FAIL và cần xử lý trước release.” | Có failure evidence | “Chỉ là lỗi test vì lần retry sau PASS.” | Retry không xóa failure đầu |

### 8.1. Ngôn ngữ có mức độ

Ưu tiên:

- “Trong phạm vi đã kiểm thử…”
- “Trên build/environment được nêu…”
- “Không phát hiện failure trong các test đã thực thi…”
- “Evidence hiện có hỗ trợ kết luận rằng…”
- “Chưa có bằng chứng cho…”
- “Risk còn lại là…”
- “Khuyến nghị có điều kiện nếu…”

Tránh:

- “Hoàn toàn an toàn.”
- “Không còn bug.”
- “Đã kiểm thử mọi thứ.”
- “Chắc chắn không xảy ra.”
- “Production sẽ hoạt động giống staging.”
- “100% quality.”

### 8.2. Nêu rõ mức chắc chắn

Có thể phân biệt:

- **Observed:** điều trực tiếp quan sát.
- **Verified:** điều đã được xác minh theo test basis.
- **Inferred:** suy luận từ evidence.
- **Assumed:** giả định chưa xác minh.
- **Unknown:** chưa có đủ thông tin.

Ví dụ: “Observed: worker nhận event. Verified: database update timeout trong trace. Inferred: trạng thái PENDING có thể do persistence failure. Unknown: liệu retry tiếp theo có hoàn tất hay message đã vào dead-letter.” Cách viết này giúp người đọc không nhầm giả thuyết với sự thật.

## 9. Cách trình bày số liệu mà không gây hiểu nhầm

### 9.1. Pass rate

Pass rate thường được tính:

Số test PASS / số test có kết quả thực thi × 100%.

Phải công bố mẫu số và cách xử lý retry, skipped, blocked, flaky. Nếu 398 PASS, 8 FAIL và 14 BLOCKED trong tổng 420:

- Executed có kết quả: 406 nếu chỉ tính PASS + FAIL.
- Pass rate trên executed: 398/406 ≈ 98,0%.
- Blocked: 14/420 ≈ 3,3% tổng suite.

Nếu dashboard báo 94,8% (398/420), đó là tỷ lệ PASS trên tổng planned tests, không phải pass rate trên executed tests. Cả hai có thể hữu ích nhưng phải đặt tên chính xác.

### 9.2. Coverage

Requirement coverage, rule coverage, risk coverage và code coverage có mẫu số khác nhau. Báo cáo phải nêu:

- Tổng item in-scope.
- Item có test liên kết.
- Item đã thực thi.
- Item PASS/FAIL/BLOCKED/NOT RUN.
- Item bị loại và lý do.

Không báo một phần trăm duy nhất nếu nó che mất risk critical chưa được kiểm tra.

### 9.3. Defect metrics

Có thể báo:

- Số defect theo severity.
- Defect mới/mở/đóng.
- Defect reopen.
- Defect ảnh hưởng release blocker.
- Defect theo feature/risk.

Số defect ít không tự động có nghĩa chất lượng cao. Nó có thể phản ánh coverage thấp hoặc reporting chưa hiệu quả.

### 9.4. Performance metrics

Ghi:

- Workload và concurrency.
- Duration và warm-up.
- Dataset và environment.
- p50/p95/p99 hoặc throughput.
- Error rate và resource.
- SLO/threshold dùng để đánh giá.

Không chỉ nêu một con số trung bình nếu tail latency hoặc error rate là risk.

### 9.5. Trend và baseline

So sánh giữa hai release chỉ có ý nghĩa khi scope, cách tính và điều kiện tương đương. Nếu thay đổi test suite, requirement baseline hoặc risk weight, ghi chú để người đọc hiểu trend.

## 10. Cấu trúc báo cáo kết quả kiểm thử

Một báo cáo release/testing summary nên có các phần:

1. Executive summary.
2. Recommendation và điều kiện.
3. Build/release/environment.
4. Tested scope và exclusions.
5. Test strategy và test levels.
6. Execution summary.
7. Evidence strength và traceability.
8. Defects và trạng thái.
9. Known gaps.
10. Residual risks và mitigation.
11. Test suite limitations.
12. Decision owner, actions và due dates.
13. Artifact references.

### 10.1. Executive summary

Tóm tắt ngắn:

- Đợt test này đánh giá build nào?
- Phạm vi chính là gì?
- Có blocker hoặc risk critical nào?
- Evidence chính mạnh đến đâu?
- Khuyến nghị gì và điều kiện nào?

Không dùng executive summary để lặp mọi con số. Nêu điều có ảnh hưởng tới quyết định.

### 10.2. Test execution summary

| Trạng thái | Số lượng | Ghi chú |
| --- | ---: | --- |
| PASS | 398 | Đạt expected trong run đã ghi |
| FAIL | 8 | Có defect hoặc test issue cần phân loại |
| BLOCKED | 14 | Không thể kết luận |
| SKIPPED/NOT RUN | Theo dõi riêng | Không có evidence đạt |

Nếu tổng trạng thái không cộng bằng planned total, giải thích retry, quarantine, duplicate test hoặc trạng thái khác.

### 10.3. Evidence summary

Nêu:

- Các risk critical/high đã có evidence.
- Test level và dependency thực tế.
- Traceability completeness.
- Evidence yếu hoặc gián tiếp.
- Test run/build/environment references.

### 10.4. Gap và residual risk

Mỗi gap/risk có owner, impact, mitigation và due date. Nếu không có owner hoặc kế hoạch, báo cáo chưa hỗ trợ quản trị risk tốt.

## 11. Mẫu báo cáo có thể sử dụng

Mẫu dưới đây có thể điều chỉnh theo công cụ và quy trình của tổ chức.

~~~markdown
# Test Summary / Release Readiness Report

## 1. Executive summary
- Release/build:
- Environment:
- Test window:
- Overall recommendation:
- Main reason:

## 2. Decision and conditions
- GO / CONDITIONAL GO / NO-GO:
- Conditions to satisfy:
- Decision owner:
- Risk acceptance owner:
- Review/expiry date:

## 3. Tested scope
- Features/workflows:
- Requirement baseline:
- Business rules:
- Risk IDs:
- Test levels/types:
- Platforms/configurations:
- Data volume and fixtures:

## 4. Exclusions
| Item | Reason | Approver | Residual risk |
|---|---|---|---|

## 5. Build and environment
- Application/service versions:
- Commit/artifact digest:
- Deployment ID:
- Schema/migration:
- Environment/config:
- Dependencies:

## 6. Execution results
| Status | Count | Interpretation |
|---|---:|---|
| PASS | | |
| FAIL | | |
| BLOCKED | | |
| SKIPPED/NOT RUN | | |
| FLAKY/QUARANTINED | | |
- Pass-rate denominator:
- Retry policy:
- Coverage definitions:

## 7. Evidence strength
| Requirement/risk | Evidence | Strength | Limitation |
|---|---|---|---|

## 8. Defects
| ID | Severity | Status | Impact | Release effect |
|---|---|---|---|---|

## 9. Known gaps
| Item | Status | Why untested | Owner | Due date |
|---|---|---|---|---|

## 10. Residual risks
| Risk | Likelihood/impact | Mitigation | Owner | Acceptance |
|---|---|---|---|---|

## 11. Test suite limitations
- Scope limitations:
- Data limitations:
- Environment/dependency limitations:
- Oracle/assertion limitations:
- Timing/concurrency limitations:
- Automation/tool limitations:

## 12. Recommendation
- Recommendation:
- Conditions:
- Rollback/monitoring:
- Trigger for re-evaluation:

## 13. Evidence references
- Test run:
- Reports:
- Logs/traces:
- Defects:
- Requirement/risk baseline:
~~~

### 11.1. Hướng dẫn điền mẫu

- Điền metadata từ nguồn thực tế, không suy đoán build hoặc environment.
- Mỗi số liệu phải có mẫu số và định nghĩa.
- Ghi PASS/FAIL/BLOCKED riêng.
- Mỗi exclusion có approver và residual risk.
- Evidence strength phải nêu lý do.
- Recommendation phải gắn với điều kiện kiểm chứng được.
- Link artifact cần có quyền truy cập và retention phù hợp.

## 12. Điều chỉnh thông điệp theo stakeholder

Một báo cáo có thể có cùng evidence nhưng cách trình bày khác nhau tùy người nhận. Không thay đổi sự thật; chỉ thay đổi mức chi tiết và câu hỏi cần trả lời.

### 12.1. Developer/engineering

Quan tâm:

- Test case và assertion fail.
- Request/operation IDs.
- Stack trace, logs và trace.
- Build, config và dependency versions.
- Steps tái hiện.
- Expected/actual.
- Owner và cách xác minh fix.

Ví dụ:

“SUB-IDEMP-07 FAIL trên submission-api 3.6.1. Hai request cùng operation key tạo sub-501 và sub-502. Trace cho thấy request đầu đã commit trước khi response bị đóng; request retry thực hiện insert lần nữa. Cần kiểm tra idempotency lookup và unique constraint. Artifact RUN-1042 đính kèm request IDs, trace và database evidence.”

### 12.2. QA/test lead

Quan tâm:

- Requirement/risk coverage.
- Test level và test basis.
- PASS/FAIL/BLOCKED.
- Flaky/quarantine.
- Gap, defect và evidence strength.
- Regression scope.

Ví dụ:

“Design coverage đạt 100% cho 24 requirement in-scope; execution coverage đạt 22/24. Một risk authorization BLOCKED và một rule retry đang FAIL. Không tính hai item này là passing coverage. Cần chạy lại security test sau khi environment được khôi phục và xác minh fix retry trước release.”

### 12.3. Product owner/business stakeholder

Quan tâm:

- Workflow người dùng có được kiểm tra không?
- Tác động tới khách hàng và dữ liệu?
- Workaround có không?
- Gap có ảnh hưởng acceptance criteria?
- Điều kiện để phát hành?

Ví dụ:

“Luồng đăng ký bình thường và từ chối khi lớp đầy đã PASS. Tuy nhiên, retry sau timeout có thể tạo hai lượt đăng ký; điều này có thể làm sai capacity. Khuyến nghị chưa phát hành phần đăng ký cho tới khi fix được xác minh. Các test UI trên browser hỗ trợ hiện tại đã PASS, nhưng chưa thay thế kiểm tra retry.”

### 12.4. Operations/SRE

Quan tâm:

- Deployment và migration.
- Observability/alert.
- Performance và capacity.
- Backup/restore, rollback.
- Dependency health.
- Monitoring sau release.

Ví dụ:

“Smoke test trên staging PASS. Migration đã chạy trên fixture nhỏ nhưng chưa chạy trên bản sao dữ liệu production-scale. Cần rehearsal migration và rollback trên snapshot đại diện, xác nhận backup và dashboard theo dõi queue lag trước rollout.”

### 12.5. Security/privacy stakeholder

Quan tâm:

- Threat scenario.
- Role/tenant boundaries.
- Data exposure.
- Authentication/authorization.
- Evidence và phạm vi test.
- Residual risk và mitigation.

Ví dụ:

“Các API authorization tests cho role học viên và giảng viên PASS. Tuy nhiên, test truy cập chéo tenant đang BLOCKED do identity fixture lỗi. Chưa có đủ evidence để kết luận tenant isolation đã được xác minh. Đề nghị hoàn thành test này trước khi mở rộng rollout.”

### 12.6. Executive/release authority

Quan tâm:

- Khuyến nghị.
- Risk có thể ảnh hưởng khách hàng/kinh doanh.
- Blocker.
- Điều kiện phát hành.
- Người chịu trách nhiệm và thời hạn.

Ví dụ:

“Khuyến nghị CONDITIONAL GO cho rollout nội bộ giới hạn sau khi payment retry được fix và xác minh, tenant-isolation test PASS, và rollback rehearsal hoàn tất. Nếu một trong các điều kiện không đạt, giữ release ở trạng thái NO-GO. Risk owner và release authority cần xác nhận các điều kiện trước khi mở rộng rollout.”

## 13. Claim nào được phép nói và claim nào không?

### 13.1. Claim có căn cứ

Có thể nói:

- “Các test đã thực thi trong scope được liệt kê có 398 PASS và 8 FAIL.”
- “Hai request retry cùng operation key tạo hai submission trong test integration cụ thể.”
- “Test authorization chéo tenant chưa chạy vì fixture identity bị lỗi.”
- “Migration PASS trên snapshot dữ liệu 10 GB với schema version được ghi trong report.”
- “p95 đạt 480 ms trong workload 300 virtual users trong 20 phút trên staging.”
- “Không phát hiện lỗi trong 25 test case đã thực thi cho workflow này.”
- “Evidence hiện tại hỗ trợ kết luận API contract đáp ứng các case đã liệt kê.”

Mỗi câu đều giới hạn phạm vi, điều kiện hoặc số lượng quan sát.

### 13.2. Claim không được hỗ trợ

Không nên nói:

- “Sản phẩm không còn bug.”
- “Đã kiểm thử toàn bộ hệ thống.”
- “Bảo mật tuyệt đối.”
- “Không thể tạo đăng ký trùng.”
- “Migration an toàn với mọi dữ liệu.”
- “Hệ thống luôn đáp ứng dưới 500 ms.”
- “Tất cả test đều xanh” khi có blocked, skipped hoặc retry failure.
- “Risk đã được giải quyết” khi chỉ có monitoring hoặc workaround.

### 13.3. Thay claim tuyệt đối bằng claim có giới hạn

| Tránh nói | Nên nói |
| --- | --- |
| Không còn lỗi | Không phát hiện failure trong test set và build được nêu |
| Đã test toàn bộ | Đã test các requirement/risk trong scope được liệt kê |
| Hoàn toàn an toàn | Các threat scenario cụ thể đã PASS; các gap còn lại được nêu riêng |
| Không thể duplicate | Không tái hiện duplicate trong N lần test dưới điều kiện đã mô tả |
| Performance luôn tốt | p95/p99 đạt threshold với workload, duration và environment đã ghi |
| Migration chắc chắn an toàn | Migration PASS trên dataset/version được mô tả; dữ liệu khác vẫn cần đánh giá |
| Tất cả đều PASS | X test PASS, Y FAIL, Z BLOCKED và W NOT RUN |

### 13.4. Phân biệt absence of evidence và evidence of absence

Không thấy failure có thể do:

- Test không chạy đúng condition.
- Assertion không quan sát đúng state.
- Evidence không được thu thập.
- Failure hiếm chưa xuất hiện trong số lần thử.
- Defect nằm ngoài scope.

Vì vậy, “không phát hiện” chỉ mô tả kết quả quan sát trong test scope. Nó không chứng minh hiện tượng không thể xảy ra.

## 14. Khuyến nghị phát hành có điều kiện

Khuyến nghị release cần trả lời: phát hành phiên bản nào, cho nhóm người dùng nào, trong điều kiện gì, với risk nào được chấp nhận và khi nào phải dừng hoặc rollback?

### 14.1. GO

GO có thể phù hợp khi:

- Release criteria bắt buộc đã đạt.
- Không còn blocker theo policy.
- Risk critical/high có evidence đủ mạnh hoặc đã được xử lý/chấp nhận đúng thẩm quyền.
- Known gaps được ghi nhận và có owner.
- Monitoring, support và rollback readiness phù hợp.

GO không có nghĩa sản phẩm không còn defect. Nó có nghĩa evidence và residual risk nằm trong ngưỡng được chấp nhận theo quy trình.

### 14.2. CONDITIONAL GO

Conditional GO phù hợp khi release có thể tiến hành trong phạm vi giới hạn nếu các điều kiện được kiểm chứng trước hoặc trong rollout:

- Chỉ mở cho internal users hoặc một cohort nhỏ.
- Feature flag tắt capability có risk.
- Payment retry phải được fix và retest PASS trước khi bật.
- Tenant-isolation test phải PASS trước khi mở rộng.
- Migration rehearsal và backup verification phải hoàn tất.
- Monitoring/alert và rollback owner phải sẵn sàng.

Điều kiện phải cụ thể, có owner, deadline và tiêu chí PASS/FAIL. Không dùng “theo dõi thêm” làm điều kiện mơ hồ.

### 14.3. NO-GO

NO-GO phù hợp khi:

- Defect có impact nghiêm trọng chưa được xử lý.
- Security/privacy risk chưa có evidence cần thiết.
- Release gate bắt buộc chưa đạt.
- Migration/rollback chưa an toàn.
- Test critical bị BLOCKED hoặc NOT RUN.
- Residual risk vượt ngưỡng chấp nhận.

Nêu điều kiện để đánh giá lại: defect nào cần fix, test nào cần chạy, evidence nào cần thu và ai xác nhận.

### 14.4. Điều kiện release phải kiểm chứng được

Một điều kiện tốt có:

- Action: việc cần hoàn thành.
- Owner: người chịu trách nhiệm.
- Deadline: thời điểm cần xong.
- Evidence: artifact hoặc kết quả cần cung cấp.
- Acceptance criterion: điều kiện PASS rõ.
- Failure action: nếu không đạt thì dừng, rollback hoặc giữ feature flag.

Ví dụ:

“Trước 16:00 ngày 15/12, nhóm Enrollment triển khai build có fix idempotency lên staging; QA chạy REG-07 và concurrency regression trên 20 lần với cùng fixture; yêu cầu đúng một registration và một event cho mỗi operation. Nếu bất kỳ lần nào tạo duplicate, không bật registration retry ở production.”

### 14.5. Rollout không xóa residual risk

Canary hoặc phased rollout giúp giới hạn blast radius và thu thập tín hiệu thực tế. Nó là mitigation, không thay thế test còn thiếu. Xác định:

- Cohort và tỷ lệ rollout.
- Metrics và alert.
- Error budget/threshold.
- Người theo dõi.
- Stop condition.
- Rollback procedure.
- Data repair nếu có sai lệch.

## 15. Common overclaiming mistakes

| Sai lầm | Vì sao sai | Cách diễn đạt đúng |
| --- | --- | --- |
| Dùng pass rate làm release verdict | Pass rate không phản ánh severity/risk | Nêu defect và risk critical riêng |
| Tính BLOCKED như PASS | Không có bằng chứng đạt | Theo dõi blocked riêng |
| Bỏ lần fail khi retry PASS | Che flaky/race | Báo tất cả attempt |
| Nói 100% coverage mà không có mẫu số | Không biết đối tượng được đo | Công bố scope và denominator |
| Dùng code coverage thay requirement coverage | Code execution không chứng minh business behavior | Báo từng loại coverage |
| Nói “đã test trên staging” | Thiếu build, config, data và environment | Ghi deployment/build/config cụ thể |
| Gọi mock test là integration test thật | Dependency thật chưa được xác minh | Khai báo test doubles và boundary |
| Nói “security PASS” từ vài case | Threat surface lớn hơn test set | Nêu threat scenario đã test và gap |
| Nói “không có defect” khi không có ticket | Có thể chưa phát hiện hoặc chưa report | Nêu test scope và defect process |
| Loại test khó khỏi mẫu số | Làm số liệu đẹp giả tạo | Ghi exclusion và residual risk |
| Coi monitoring là prevention | Chỉ phát hiện sau khi xảy ra | Ghi detective mitigation |
| Coi rollback là khôi phục dữ liệu | Rollback app không tự đảo side effect | Có data recovery/reconciliation plan |
| So sánh trend khác scope | Mẫu số và test basis không tương đương | Giải thích thay đổi baseline |
| Dùng từ “chắc chắn” | Evidence hữu hạn không chứng minh tuyệt đối | Dùng ngôn ngữ có phạm vi |

## 16. Worked example: báo cáo readiness cho release nền tảng học tập

### 16.1. Bối cảnh

Release R-2026.12 bổ sung đăng ký lớp, nộp bài và dashboard cho giảng viên.

Test plan:

- 420 test case planned.
- 398 PASS.
- 8 FAIL.
- 14 BLOCKED.
- 24 requirement in-scope.
- 22 requirement đã có đủ execution evidence.
- 20 requirement có bộ test bắt buộc PASS.

Defect:

- DEF-101: retry payment có thể tạo transaction trùng, severity High, đang Open.
- DEF-102: dashboard hiển thị sai một nhãn trạng thái, severity Low, fix đã có nhưng chưa retest.
- DEF-103: test upload file thất bại do scanner sandbox unavailable; chưa xác định product defect hay environment issue.

Gaps:

- Tenant-isolation test bị BLOCKED do identity fixture.
- Migration test trên snapshot production-scale chưa chạy.
- Safari browser chưa nằm trong test matrix của đợt này.
- Một test performance chỉ chạy 20 phút ở 300 virtual users.

### 16.2. Tính số liệu đúng

PASS + FAIL = 398 + 8 = 406 test có kết quả thực thi.

Pass rate trên executed = 398/406 ≈ 98,0%.

BLOCKED = 14/420 ≈ 3,3% tổng planned suite.

Requirement design coverage không được suy ra từ số test case. Nếu 24/24 requirement có test liên kết thì design coverage là 100%.

Requirement execution coverage = 22/24 ≈ 91,7%.

Requirement passing coverage = 20/24 ≈ 83,3%.

Các tỷ lệ trên trả lời các câu hỏi khác nhau. Không thể dùng 98,0% pass rate để thay cho 83,3% passing requirement coverage.

### 16.3. Evidence strength

| Area | Evidence | Strength | Limitation |
| --- | --- | --- | --- |
| Đăng ký lớp cơ bản | API + integration tests trên staging build cụ thể | Strong trong scope | Chưa bao gồm mọi concurrency pattern |
| Payment retry | Test integration FAIL, trace và DB evidence | Strong evidence của failure | Fix chưa có |
| Tenant isolation | Test BLOCKED | None cho kết luận đạt | Identity fixture chưa hoạt động |
| Migration | Unit/schema checks PASS | Moderate | Chưa rehearsal trên snapshot lớn |
| Performance | 300 virtual users trong 20 phút | Moderate | Chưa test peak load và soak dài |
| Dashboard label | Fix đã triển khai, chưa retest | None cho fix | Cần retest |

### 16.4. Residual risk

- Payment duplicate: có thể gây thu tiền trùng và sai đối soát. Mitigation tạm thời là tắt retry flow qua feature flag; owner Payment; cần fix và retest.
- Tenant isolation: chưa có evidence; không mở rộng cho tenant ngoài nhóm pilot cho tới khi test PASS.
- Migration: có nguy cơ thời gian downtime hoặc lỗi dữ liệu trên volume lớn; cần rehearsal, backup và rollback verification.
- Safari: chỉ chấp nhận nếu product scope chính thức không hỗ trợ Safari trong release này; nếu có cam kết hỗ trợ, đây là gap phải đóng.
- Performance: theo dõi latency/error rate trong rollout giới hạn; không tuyên bố đạt peak-load readiness.

### 16.5. Khuyến nghị

Khuyến nghị **CONDITIONAL GO cho pilot nội bộ**, với điều kiện:

1. Tắt payment retry qua feature flag cho tới khi DEF-101 được fix và test retry/concurrency PASS.
2. Chỉ dùng dữ liệu pilot không nhạy cảm và tenant được phê duyệt cho tới khi tenant-isolation test PASS.
3. Hoàn tất migration rehearsal trên snapshot đại diện, xác minh backup và rollback.
4. Retest DEF-102 trên đúng build.
5. Bật dashboard monitoring cho error rate, queue lag và latency; chỉ mở rộng cohort nếu các threshold được giữ trong thời gian quan sát đã thống nhất.

Nếu release không thể tắt payment retry hoặc không thể giới hạn tenant exposure, khuyến nghị chuyển thành NO-GO cho tới khi các risk tương ứng được xử lý. Quyết định cuối cùng cần release authority và risk owners xác nhận.

## 17. Bài tập thực hành: viết báo cáo cho một release có gap

Một hệ thống quản lý bài tập chuẩn bị release tính năng nộp bài mới.

Kết quả:

- 120 test planned.
- 105 PASS.
- 5 FAIL.
- 10 BLOCKED.
- 15 requirement in-scope; 15 có test liên kết.
- 13 requirement đã thực thi đủ test bắt buộc.
- 11 requirement có tất cả test bắt buộc PASS.

Defect và gap:

- DEF-A: file upload đôi khi tạo hai submission sau retry; severity High; tái hiện 2/10 lần trên integration.
- DEF-B: màu badge trạng thái sai trên một viewport; severity Low.
- SEC-GAP: test học viên tenant B truy cập file của tenant A bị BLOCKED do test identity provider không cấp token.
- DATA-GAP: chưa chạy migration trên dataset lớn hơn 5 GB.
- PERF: test 100 virtual users trong 15 phút đạt p95 420 ms; target là p95 dưới 500 ms.
- Browser matrix chỉ có Chrome và Firefox.

### Câu hỏi

1. Tính executed pass rate theo PASS/(PASS+FAIL).
2. Tính requirement design, execution và passing coverage.
3. Nêu ít nhất bốn known gaps hoặc limitations.
4. Claim nào có thể đưa vào executive summary?
5. Claim nào không được phép đưa ra?
6. Đề xuất GO, CONDITIONAL GO hay NO-GO và giải thích điều kiện.
7. Ai cần chấp nhận residual risk và bằng chứng nào phải được lưu?

### Lời giải định hướng

**1. Executed pass rate:**

105/(105+5) = 105/110 ≈ 95,5%.

10 test BLOCKED không nằm trong mẫu số executed pass rate, nhưng phải được báo riêng. Nếu dùng planned suite làm mẫu số thì 105/120 = 87,5%; cần gọi đúng tên là tỷ lệ PASS trên planned tests.

**2. Coverage:**

- Design coverage = 15/15 = 100%.
- Execution coverage = 13/15 ≈ 86,7%.
- Passing coverage = 11/15 ≈ 73,3%.

Không dùng 95,5% pass rate để nói 95,5% requirement đã đạt.

**3. Known gaps/limitations:**

- Tenant isolation chưa có evidence vì test BLOCKED.
- Migration chưa thử trên dataset lớn hơn 5 GB.
- Chỉ kiểm tra Chrome và Firefox; Safari/thiết bị khác chưa nằm trong scope.
- Performance chỉ đo 100 virtual users trong 15 phút; chưa chứng minh peak/soak behavior.
- DEF-A là failure intermittent có thể gây duplicate submission.
- DEF-B chưa retest sau fix nếu trạng thái fix đã được triển khai.

**4. Claim có căn cứ:**

“Trong 110 test có kết quả thực thi, 105 PASS và 5 FAIL; 10 test BLOCKED. Design coverage đạt 100%, execution coverage 86,7% và passing requirement coverage 73,3%. Upload retry có defect tái hiện 2/10 lần; tenant-isolation test chưa có evidence.”

**5. Claim không được phép:**

- “Tính năng nộp bài không còn lỗi.”
- “Security đã PASS.”
- “Performance luôn dưới 500 ms.”
- “Tương thích mọi browser.”
- “Migration an toàn cho dữ liệu production.”

Các câu này vượt quá scope và evidence.

**6. Khuyến nghị:** CONDITIONAL GO chỉ nếu có thể giới hạn pilot, tắt hoặc kiểm soát retry gây duplicate, không mở rộng dữ liệu/tenant cho tới khi security test PASS, và có kế hoạch migration rehearsal. Nếu duplicate có thể làm hỏng dữ liệu không thể khôi phục hoặc tenant isolation không được kiểm soát, chọn NO-GO cho tới khi đóng risk.

**7. Risk acceptance:** Product/release authority và security/data owner theo trách nhiệm tổ chức phải chấp nhận risk tương ứng. Lưu report, build/environment, test run, request/trace IDs, defect records, test matrix, migration evidence, performance workload, feature flag state, monitoring threshold, rollback plan và người phê duyệt.

## 18. Checklist trước release review

### Scope

- [ ] Release/build/commit/artifact được xác định?
- [ ] Environment, config và dependency versions được ghi?
- [ ] Requirement/rule/risk in-scope có ID và version?
- [ ] Test level, platform, browser và dataset được nêu?
- [ ] Out-of-scope và N/A có lý do, approver?

### Execution và evidence

- [ ] PASS, FAIL, BLOCKED, SKIPPED, NOT RUN và FLAKY được tách?
- [ ] Mẫu số của mọi tỷ lệ được công bố?
- [ ] Expected/actual và test oracle rõ?
- [ ] Evidence có thể truy vết tới run/build/test case?
- [ ] Test doubles và dependency thật được phân biệt?
- [ ] Retry failure không bị che?

### Gaps và residual risk

- [ ] Known gaps được liệt kê theo risk?
- [ ] Risk có impact, likelihood hoặc rating theo policy?
- [ ] Mitigation, contingency và monitoring được ghi?
- [ ] Owner và due date rõ?
- [ ] Risk acceptance có đúng thẩm quyền?
- [ ] Điều kiện mở lại review được xác định?

### Claims và recommendation

- [ ] Mỗi claim có evidence tương ứng?
- [ ] Phạm vi và giới hạn được nói rõ?
- [ ] Không tuyên bố không còn bug hoặc an toàn tuyệt đối?
- [ ] GO/CONDITIONAL GO/NO-GO có căn cứ?
- [ ] Điều kiện release có owner, deadline và acceptance criteria?
- [ ] Rollback/stop conditions có thể thực hiện?

## 19. Kết luận

Một báo cáo kiểm thử có giá trị không cố làm cho kết quả trông đẹp; nó giúp người đọc hiểu chính xác điều gì đã được xác minh và điều gì vẫn chưa biết. Hãy mô tả tested scope theo requirement, risk, test level, build, environment và dữ liệu. Phân biệt test được thiết kế với test đã chạy, PASS, FAIL, BLOCKED và NOT RUN. Đánh giá evidence theo tính liên quan, đầy đủ, tin cậy và khả năng truy vết.

Known gaps và residual risks cần được nêu cụ thể, có impact, mitigation, owner và thời hạn. Giới hạn của test suite phải được nói rõ để tránh suy rộng từ fixture nhỏ, môi trường staging, một số lần chạy hoặc một browser sang toàn bộ production. Khi viết cho stakeholder, điều chỉnh mức chi tiết nhưng giữ nguyên sự thật và mức chắc chắn. Khuyến nghị phát hành cần có điều kiện kiểm chứng được, risk owner, monitoring và hành động nếu điều kiện không đạt.

**Ghi nhớ:** kiểm thử cung cấp bằng chứng có giới hạn, không phải bảo đảm tuyệt đối. Một kết luận đáng tin là kết luận nói đúng phạm vi, dựa trên evidence, công khai khoảng trống và nêu rõ residual risk mà người có thẩm quyền cần chấp nhận.

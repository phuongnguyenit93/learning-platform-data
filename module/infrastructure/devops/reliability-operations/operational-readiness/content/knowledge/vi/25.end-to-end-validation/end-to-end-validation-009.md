# Ghi nhận kết quả, sai lệch, giới hạn kiểm thử và hành động tiếp theo

Kiểm chứng end-to-end (E2E) chỉ có giá trị khi kết quả được ghi nhận đủ rõ để người khác hiểu hệ thống đã được kiểm tra trong điều kiện nào, luồng nghiệp vụ nào đạt, sai lệch nào còn tồn tại và quyết định tiếp theo dựa trên bằng chứng gì. Một dòng “test passed” không cho biết phiên bản nào được kiểm thử, dữ liệu đầu vào ra sao, dependency nào đang được mô phỏng hay chức năng nào chưa được bao phủ. Ngược lại, một báo cáo chỉ liệt kê lỗi mà không nêu mức ảnh hưởng, khả năng tái hiện và owner cũng không giúp nhóm quyết định readiness.

Trong Operational Readiness, E2E validation cần kiểm tra luồng nghiệp vụ đi qua các thành phần thật sự phối hợp với nhau: client, API, identity, database, queue, worker, provider và kênh thông báo. Kết quả phải phản ánh cả hành vi thành công, lỗi, phục hồi, tính toàn vẹn dữ liệu và khả năng quan sát. Bài kiểm chứng cần kết thúc bằng một hồ sơ có thể truy vết: mục tiêu, phạm vi, môi trường, build/config, test data, bằng chứng, sai lệch, giới hạn, rủi ro còn lại và hành động tiếp theo.

Ghi nhận kết quả không phải thủ tục hành chính sau khi chạy test. Đây là cơ sở để quyết định go/no-go, chấp nhận rủi ro có điều kiện, yêu cầu sửa lỗi hoặc lên kế hoạch kiểm thử bổ sung. Trong Operational Readiness Review (ORR), người review phải có thể lần từ một kết luận tới test case, lần chạy, log/trace, dữ liệu và người chịu trách nhiệm.

## 1. Mục đích của hồ sơ E2E validation

Hồ sơ kiểm chứng cần trả lời năm câu hỏi:

1. **Đã kiểm tra điều gì?** Luồng nghiệp vụ, yêu cầu, service, dependency và điều kiện được bao phủ.
2. **Đã kiểm tra trong điều kiện nào?** Build, cấu hình, môi trường, dữ liệu, tải, thời gian và trạng thái dependency.
3. **Kết quả thực tế ra sao?** Expected result so với observed result, trạng thái từng test và bằng chứng.
4. **Điều gì chưa được xác minh?** Giới hạn phạm vi, dữ liệu, môi trường, công cụ, mô phỏng và test bị bỏ qua.
5. **Cần làm gì tiếp theo?** Defect, risk, owner, deadline, retest, regression và quyết định readiness.

Hồ sơ nên đủ chi tiết cho người không tham gia lần chạy ban đầu có thể hiểu và kiểm tra kết luận. Đồng thời, cần ngắn gọn ở phần tổng quan để người ra quyết định nắm được trạng thái và các rủi ro quan trọng.

## 2. Phân biệt test result, defect, limitation và risk

Các khái niệm này có quan hệ nhưng không thể thay thế nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Test result | Kết quả quan sát được của một lần chạy test | E2E checkout passed trên build 1.8.4 |
| Defect | Hành vi thực tế khác yêu cầu hoặc tiêu chí chấp nhận | Đơn hàng được tạo hai lần khi client retry |
| Test limitation | Điều kiện làm giảm phạm vi hoặc độ tin cậy của kết quả kiểm thử | Provider sandbox không hỗ trợ webhook retry giống production |
| Risk | Khả năng xảy ra và hậu quả của một trạng thái chưa được loại bỏ | Có thể nhận webhook trùng khi provider gửi lại event |
| Assumption | Điều được giả định đúng nhưng chưa có bằng chứng đầy đủ | Provider production giữ nguyên semantics như sandbox |
| Follow-up action | Công việc cần làm để sửa, xác minh hoặc giảm rủi ro | Bổ sung test idempotency trên môi trường staging |

Một limitation không tự động là defect. Ví dụ, không thể kiểm thử failover sang region thứ hai trong môi trường test là giới hạn kiểm thử. Nhưng nếu dịch vụ production cần khả năng failover đó, limitation có thể tạo ra risk cần được xử lý hoặc chấp nhận.

Một test pass cũng không chứng minh mọi rủi ro đã được loại bỏ. Kết quả chỉ hỗ trợ phạm vi, build, cấu hình và điều kiện đã thực sự kiểm tra.

## 3. Xác định phạm vi và mục tiêu trước khi chạy

Mỗi đợt E2E validation cần có mục tiêu rõ, liên kết với yêu cầu và tiêu chí readiness. Trước khi chạy, ghi:

- Service, product capability và business workflow được kiểm tra.
- Yêu cầu, acceptance criteria hoặc risk cần xác minh.
- Các thành phần và dependency nằm trong phạm vi.
- Các luồng chính, luồng lỗi và recovery path.
- Môi trường và loại test data.
- Build, artifact digest, config revision và feature flags.
- Điều kiện bắt đầu và điều kiện dừng.
- Test nào chạy thật, test nào dùng mock/simulation.
- Tiêu chí pass/fail và exit criteria.
- Người chịu trách nhiệm chạy, review và phê duyệt.

Không mở rộng kết luận vượt khỏi phạm vi. Nếu chỉ kiểm tra checkout với một payment provider sandbox, không kết luận toàn bộ payment integration đã sẵn sàng cho production traffic hoặc provider failover.

## 4. Liên kết yêu cầu, test case và bằng chứng

Traceability giúp biết yêu cầu nào đã được kiểm chứng và yêu cầu nào còn khoảng trống.

Một chuỗi truy vết thường gồm:

Requirement/risk → E2E scenario → Test case → Test run → Evidence → Result → Defect/action.

Mỗi test case cần có ID ổn định. Mỗi lần chạy có run ID riêng để phân biệt các lần thực hiện trên build hoặc môi trường khác nhau.

| Trường | Nội dung |
|---|---|
| Requirement ID | Yêu cầu hoặc tiêu chí readiness |
| Risk ID | Rủi ro mà test nhằm xác minh |
| Scenario ID | Luồng nghiệp vụ hoặc failure scenario |
| Test case ID | Định danh test case |
| Run ID | Định danh một lần chạy cụ thể |
| Build/config | Phiên bản và cấu hình được kiểm tra |
| Result | Pass, fail, blocked, skipped, inconclusive hoặc trạng thái quy định |
| Evidence reference | Link tới log, trace, screenshot, report hoặc query |
| Defect/action ID | Công việc phát sinh từ kết quả |

Một yêu cầu có thể cần nhiều test case; một test case có thể cung cấp bằng chứng cho nhiều yêu cầu. Tuy nhiên, không gắn một test pass vào requirement nếu test chỉ xác minh một phần hành vi của yêu cầu đó.

## 5. Chụp lại context của lần kiểm thử

Kết quả chỉ có thể tái hiện và so sánh khi context được ghi đầy đủ.

Thông tin tối thiểu:

- Ngày giờ bắt đầu/kết thúc và timezone.
- Người hoặc pipeline khởi chạy.
- Môi trường, region, namespace và tenant.
- Application build, image digest hoặc artifact version.
- Schema/migration version.
- Config revision và feature flag state.
- Test suite, test data version và seed.
- Dependency endpoint và provider environment.
- Mock/stub/service virtualization được bật.
- Browser, device, runtime hoặc client version nếu liên quan.
- Load profile và concurrency nếu có.
- Commit, pipeline run và change ID liên quan.

Không chỉ ghi tên môi trường như staging. Hai lần chạy cùng tên có thể khác config, database snapshot hoặc dependency version. Ghi revision hoặc identifier đủ để xác định chính xác trạng thái đã kiểm tra.

Không đưa secret, token, mật khẩu hoặc dữ liệu cá nhân không cần thiết vào báo cáo. Dùng reference tới secret manager hoặc evidence store có kiểm soát quyền.

## 6. Xác định expected result và observed result

Mỗi test case phải mô tả kết quả mong đợi trước khi chạy. Nếu chỉ ghi observed result sau khi thấy hệ thống hoạt động, nhóm có thể vô tình điều chỉnh kỳ vọng để hợp thức hóa hành vi sai.

Một test case nên có:

- Mục tiêu và requirement/risk liên quan.
- Preconditions và trạng thái ban đầu.
- Test data và cách tạo dữ liệu.
- Các bước hoặc hành động.
- Expected result có thể kiểm chứng.
- Observed result.
- Evidence reference.
- Result status.
- Defect hoặc deviation nếu có.

Expected result nên bao gồm cả trạng thái kỹ thuật và kết quả nghiệp vụ. Ví dụ, HTTP 200 chưa đủ chứng minh thanh toán thành công; cần kiểm tra payment state, order state, ledger entry và notification theo semantics của luồng.

### Ví dụ so sánh expected và observed

| Hạng mục | Expected | Observed |
|---|---|---|
| Submit order | Một order được tạo cho idempotency key | Hai order được tạo |
| Payment state | AUTHORIZED một lần | Hai authorization reference |
| Inventory | Một lần reserve số lượng | Hai lần reserve |
| Event | Một event order-created | Hai event cùng business reference |
| Customer response | Trả một order ID ổn định | Client timeout rồi nhận hai ID khi retry |

Trong ví dụ này, API có thể trả HTTP 201 ở cả hai request nhưng luồng nghiệp vụ vẫn fail do duplicate side effect. Báo cáo cần ghi sai lệch ở cấp business invariant.

## 7. Chuẩn hóa trạng thái kết quả

Nên thống nhất trạng thái để các báo cáo có thể tổng hợp và so sánh:

| Trạng thái | Khi sử dụng | Ý nghĩa khi tổng hợp |
|---|---|---|
| Passed | Actual đáp ứng toàn bộ expected criteria | Có bằng chứng đạt trong phạm vi test |
| Failed | Actual vi phạm expected criteria | Có deviation cần phân loại |
| Blocked | Không thể chạy hoặc hoàn tất do prerequisite/hệ thống ngoài phạm vi | Chưa có kết luận về hành vi cần kiểm tra |
| Skipped | Test không được thực hiện theo quyết định có ghi nhận | Tạo coverage gap nếu yêu cầu cần kiểm chứng |
| Inconclusive | Có chạy nhưng bằng chứng không đủ hoặc kết quả không ổn định để kết luận | Cần điều tra hoặc chạy lại có kiểm soát |
| Not applicable | Test không áp dụng theo phạm vi đã được phê duyệt | Cần ghi lý do và người xác nhận |

Không gộp Blocked, Skipped hoặc Inconclusive vào Passed. Khi tính tỷ lệ pass, phải công bố mẫu số và cách xử lý test bị bỏ qua để tránh tạo cảm giác coverage cao hơn thực tế.

Nếu tổ chức dùng trạng thái khác như Warning hoặc Conditional Pass, cần định nghĩa tiêu chí, quyền phê duyệt và tác động tới go/no-go.

## 8. Phân loại sai lệch (deviation)

Deviation là khác biệt giữa expected result và observed result, hoặc khác biệt giữa điều kiện kiểm thử với kế hoạch đã phê duyệt.

Các nhóm thường gặp:

- **Functional deviation:** nghiệp vụ hoặc quy tắc xử lý sai.
- **Data deviation:** dữ liệu thiếu, trùng, sai trạng thái hoặc không nhất quán.
- **Integration deviation:** API contract, timeout, retry, webhook hoặc dependency behavior không đúng.
- **Performance deviation:** latency, throughput, concurrency hoặc resource usage không đạt.
- **Resilience deviation:** failover, retry, recovery hoặc graceful degradation không đạt.
- **Security deviation:** authentication, authorization, secret handling hoặc audit không đúng.
- **Operational deviation:** alert, runbook, log, metric hoặc handover thiếu.
- **Environment deviation:** môi trường test khác cấu hình mục tiêu hoặc dependency thực tế.
- **Process deviation:** bước kiểm thử, approval hoặc change control không được thực hiện như kế hoạch.

Một deviation có thể thuộc nhiều nhóm. Chọn category chính để thống kê, đồng thời ghi các ảnh hưởng liên quan.

## 9. Phân biệt defect với test/environment issue

Không phải test fail nào cũng là lỗi sản phẩm. Cần điều tra để phân biệt:

- Product defect: logic hoặc hành vi của ứng dụng sai.
- Test defect: test script, assertion hoặc test data sai.
- Environment issue: môi trường không sẵn sàng hoặc cấu hình lệch.
- Dependency issue: provider hoặc service ngoài phạm vi không hoạt động.
- Intermittent/flaky behavior: kết quả thay đổi giữa các lần chạy.
- Requirement ambiguity: expected result chưa đủ rõ.

Không đóng một failure là “test issue” chỉ vì chưa tái hiện được. Cần lưu bằng chứng, thử lại có kiểm soát và xác định nguyên nhân hoặc ghi trạng thái inconclusive.

Nếu environment issue làm test không thể chạy, kết quả của test case là Blocked. Nếu test đã chạy và phát hiện ứng dụng xử lý lỗi môi trường sai, đó có thể là product defect.

## 10. Ghi nhận defect đủ để tái hiện

Một defect tốt giúp nhóm khác tái hiện và xác minh sửa lỗi mà không cần hỏi lại nhiều lần.

Thông tin nên có:

- Defect ID, title và trạng thái.
- Test case ID, run ID và requirement/risk liên quan.
- Severity/priority theo policy.
- Build, config, environment và dependency version.
- Preconditions, test data reference và bước tái hiện.
- Expected result và observed result.
- Tần suất tái hiện và điều kiện xuất hiện.
- Log, trace, screenshot, request/correlation ID.
- Business impact và blast radius.
- Workaround nếu có.
- Owner, target date và fix version.
- Retest scope và regression scope.

Không gắn payload nhạy cảm hoặc dữ liệu khách hàng thật vào defect nếu không có kiểm soát. Dùng dữ liệu đã mask và link tới evidence store có quyền truy cập phù hợp.

## 11. Đánh giá severity và priority của defect

Severity mô tả mức độ tác động của lỗi; priority mô tả thứ tự cần xử lý. Hai khái niệm không nhất thiết giống nhau.

Ví dụ:

| Mức severity | Tác động | Ví dụ |
|---|---|---|
| Critical | Mất dữ liệu, giao dịch sai diện rộng, lỗ hổng nghiêm trọng hoặc luồng cốt lõi không thể dùng | Một request thanh toán tạo nhiều giao dịch |
| High | Chức năng quan trọng không hoạt động hoặc workaround hạn chế | Không thể xác nhận đơn hàng cho một nhóm lớn |
| Medium | Chức năng suy giảm có workaround hoặc phạm vi giới hạn | Báo cáo chậm nhưng dữ liệu giao dịch vẫn đúng |
| Low | Tác động nhỏ, chủ yếu hiển thị hoặc tiện ích | Nhãn trạng thái sai nhưng trạng thái backend chính xác |

Priority còn phụ thuộc release deadline, số khách hàng, dependency, khả năng workaround và chi phí trì hoãn. Defect severity thấp có thể được ưu tiên cao nếu ảnh hưởng tới một mốc pháp lý hoặc ngày chốt sổ.

Không tự động chấp nhận defect Critical/High chỉ vì có workaround. Workaround phải được đánh giá về an toàn, năng lực, thời gian duy trì và owner.

## 12. Ghi nhận giới hạn kiểm thử

Giới hạn kiểm thử cần được ghi rõ thay vì ẩn trong phần ghi chú. Các giới hạn thường gặp:

- Chỉ kiểm tra một region hoặc một tenant.
- Provider sandbox khác production về quota, latency hoặc semantics.
- Không có dữ liệu tải tương đương production.
- Không thể mô phỏng mất toàn bộ region hoặc account.
- Không kiểm tra được provider failover.
- Test data không bao phủ dữ liệu biên hoặc dữ liệu lịch sử.
- Không thể kiểm tra thời gian dài hoặc chu kỳ batch.
- Một số alert hoặc notification không route ra kênh thật.
- Security test chỉ thực hiện một phần.
- Một dependency được mock thay vì gọi thật.
- Một test bị skip do prerequisite hoặc thời gian.

Mỗi limitation nên có:

1. Mô tả cụ thể.
2. Lý do tồn tại.
3. Test case/requirement bị ảnh hưởng.
4. Điều gì vẫn được xác minh.
5. Điều gì chưa thể kết luận.
6. Tác động/risk nếu điều kiện production khác.
7. Biện pháp giảm thiểu hoặc test thay thế.
8. Owner và thời điểm review lại.

Ví dụ, “provider sandbox không gửi duplicate webhook” là giới hạn cụ thể. Kết luận hợp lệ có thể là “đã xác minh xử lý webhook đơn lẻ trong sandbox; chưa xác minh delivery trùng và thứ tự event như production”. Không kết luận chung rằng webhook integration đã được kiểm chứng đầy đủ.

## 13. Đánh giá độ đại diện của môi trường kiểm thử

Môi trường test không cần giống production ở mọi chi tiết, nhưng khác biệt phải được hiểu và đánh giá.

So sánh:

- Application build và runtime.
- Infrastructure topology và resource limits.
- Network route, DNS, TLS và identity.
- Database engine, version, schema và data volume.
- Queue/broker configuration và retention.
- Provider plan, quota và support endpoint.
- Feature flags và config source.
- Observability pipeline và alert routing.
- Access control và secret rotation.
- Autoscaling, failover và backup policy.

Nên duy trì environment parity cho các yếu tố ảnh hưởng tới hành vi. Nếu không thể parity, mô tả khác biệt và bổ sung kiểm thử hoặc monitoring sau triển khai.

Không dùng kết quả staging để khẳng định production behavior nếu production có quota, policy hoặc dependency khác biệt đáng kể.

## 14. Ghi nhận dữ liệu test và tính toàn vẹn

E2E test thường tạo nhiều thực thể liên kết: user, order, payment, inventory, message, invoice hoặc audit event. Nếu chỉ kiểm tra response API, có thể bỏ sót sai lệch ở các thành phần sau.

Hồ sơ nên nêu:

- Nguồn và phiên bản test data.
- Cách tạo hoặc seed dữ liệu.
- Test entity IDs và correlation IDs.
- Dữ liệu đã mask/anonymize ra sao.
- Trạng thái ban đầu và trạng thái cuối.
- Số lượng bản ghi/event dự kiến và thực tế.
- Cách đối chiếu giữa các hệ thống.
- Cleanup hoặc retention policy.

Đối với giao dịch tài chính hoặc dữ liệu quan trọng, cần kiểm tra invariant như tổng debit/credit, trạng thái giao dịch, idempotency và reconciliation. Không xóa dữ liệu test trước khi lưu evidence đủ để điều tra.

## 15. Thu thập evidence có thể kiểm tra

Evidence cần hỗ trợ kết luận, không chỉ minh họa rằng test đã chạy.

Các loại evidence:

- Test runner output và report.
- Request/response đã mask.
- Log có timestamp và correlation ID.
- Distributed trace qua các service.
- Metric/dashboard snapshot.
- Database query hoặc reconciliation result.
- Queue offset, event ID và dead-letter record.
- Screenshot/video khi cần chứng minh UI behavior.
- Deployment/build/config identifier.
- Approval, change và incident reference.

Mỗi evidence cần có:

- Reference hoặc URI ổn định.
- Thời điểm tạo.
- Run ID/test case liên quan.
- Nguồn hệ thống.
- Mô tả ngắn.
- Owner hoặc nơi lưu.
- Quyền truy cập và retention.
- Hash/checksum nếu cần bảo đảm tính toàn vẹn.

Không dựa vào screenshot duy nhất nếu log, trace hoặc query có thể cung cấp bằng chứng mạnh hơn. Screenshot hữu ích cho UI state nhưng không chứng minh backend đã commit đúng dữ liệu.

## 16. Bảo đảm evidence có thể truy vết và an toàn

Evidence phải đủ để review nhưng vẫn tuân thủ bảo mật:

- Mask token, password, API key, session cookie và secret.
- Hạn chế dữ liệu cá nhân và thông tin khách hàng.
- Dùng test account và dữ liệu tổng hợp khi có thể.
- Lưu trong hệ thống có RBAC, audit và retention phù hợp.
- Không chỉnh sửa log gốc; nếu cần trích xuất, ghi rõ nguồn và thời điểm.
- Liên kết artifact với run ID và build.
- Ghi timezone nhất quán hoặc lưu timestamp UTC.
- Không dùng link tạm hết hạn trước khi review.

Nếu evidence phải được redacted, lưu bản gốc theo policy và cung cấp bản đã mask cho người review. Ghi rõ phần nào đã bị che để tránh hiểu nhầm là dữ liệu không tồn tại.

## 17. Đánh giá coverage thay vì chỉ nhìn pass rate

Pass rate cao không đồng nghĩa coverage tốt. Nếu chỉ chạy các happy path đơn giản, hệ thống có thể đạt 100% pass nhưng chưa kiểm tra timeout, duplicate, permission, recovery hoặc data integrity.

Coverage nên được xem theo:

- Business workflow.
- Requirement và acceptance criteria.
- Service/dependency.
- Success path và failure path.
- Role/permission.
- Data boundary và data state.
- Region/tenant.
- Performance/load profile.
- Resilience/recovery scenario.
- Security/operational control.

Một coverage matrix có thể dùng:

| Workflow | Success | Error handling | Data integrity | Dependency | Recovery | Evidence |
|---|---|---|---|---|---|---|
| Checkout | Pass | Pass | Fail | Pass | Not run | RUN-104 |
| Refund | Pass | Blocked | Pass | Partial | Not run | RUN-108 |
| User provisioning | Pass | Pass | Pass | Pass | Pass | RUN-111 |

Các trạng thái trong bảng phải liên kết tới test run cụ thể. Partial, Not run hoặc Blocked cần được giải thích, không tính như pass.

## 18. Xử lý test flaky và kết quả không ổn định

Flaky test cho kết quả khác nhau dù không có thay đổi đáng kể trong sản phẩm hoặc test. Nguyên nhân có thể là race condition, timing assumption, dữ liệu dùng chung, dependency không ổn định hoặc assertion không chính xác.

Khi gặp flaky test:

1. Ghi tất cả lần chạy, không chỉ lần cuối pass.
2. Lưu timestamp, environment, build và correlation ID.
3. Xác định pattern theo thời điểm, worker, tenant hoặc dependency.
4. Kiểm tra test isolation, cleanup và concurrency.
5. Phân biệt product race condition với test synchronization issue.
6. Đặt owner và thời hạn xử lý.
7. Chỉ quarantine test theo policy và ghi rõ coverage gap.

Không rerun nhiều lần cho tới khi có một lần pass rồi báo Passed. Nếu có ba lần fail và một lần pass, kết quả cần phản ánh sự không ổn định; có thể là Inconclusive hoặc Failed theo tiêu chí đã định.

Một lỗi chỉ xuất hiện dưới concurrency vẫn có thể là defect production quan trọng. Không gắn nhãn flaky để giảm mức độ nghiêm trọng khi chưa hiểu nguyên nhân.

## 19. Phân biệt retest và regression test

Sau khi defect được sửa, cần xác minh cả lỗi cụ thể và ảnh hưởng ngoài dự kiến:

- **Retest:** chạy lại test case đã fail để xác nhận defect được sửa.
- **Regression test:** chạy các test liên quan để bảo đảm thay đổi không làm hỏng hành vi đã hoạt động.
- **Targeted verification:** kiểm tra thêm vùng có liên quan trực tiếp tới code/config thay đổi.
- **Full E2E rerun:** chạy lại toàn bộ suite hoặc tập suite đã định khi mức rủi ro yêu cầu.

Retest pass không tự động chứng minh regression pass. Ví dụ, sửa logic retry có thể làm test duplicate pass nhưng ảnh hưởng timeout behavior hoặc queue throughput.

Mỗi fix cần liên kết defect ID, fix version, retest run và regression scope. Nếu không chạy full regression, ghi rõ phần đã chạy và phần còn lại.

## 20. Đánh giá giới hạn và risk còn lại

Không phải mọi giới hạn đều có thể khắc phục trước khi release. Tuy nhiên, quyết định cần dựa trên mức risk có thể hiểu và có người chấp nhận.

Với mỗi risk còn lại, ghi:

- Mô tả điều chưa được xác minh.
- Nguyên nhân và điều kiện có thể kích hoạt.
- Khả năng xảy ra hoặc mức bất định.
- Tác động nếu xảy ra.
- Phạm vi khách hàng/dữ liệu/dịch vụ.
- Biện pháp giảm thiểu hiện có.
- Cách phát hiện sau production.
- Contingency hoặc rollback path.
- Risk owner và người chấp nhận.
- Ngày hết hạn hoặc thời điểm review.

Risk acceptance phải có thẩm quyền phù hợp. Một nhóm kỹ thuật không tự chấp nhận rủi ro hợp đồng hoặc nghiệp vụ nếu không được giao quyền.

Nếu risk vượt tolerance, cần no-go hoặc yêu cầu mitigation trước release. Không dùng câu “sẽ theo dõi thêm” nếu không có metric, alert, owner và hành động khi ngưỡng bị vượt.

## 21. Xác định hành động tiếp theo

Action item cần chuyển phát hiện thành công việc có thể theo dõi và đóng.

Một action tốt có:

- ID và mô tả hành động bắt đầu bằng động từ cụ thể.
- Loại: defect fix, additional test, environment fix, documentation, monitoring, mitigation hoặc risk review.
- Liên kết test run, defect, requirement hoặc risk.
- Owner cá nhân/nhóm.
- Priority và due date.
- Acceptance criteria để đóng.
- Dependency/blocker.
- Evidence cần cung cấp khi hoàn tất.
- Người review/accept kết quả.

Ví dụ:

| Phát hiện | Hành động tiếp theo | Tiêu chí đóng |
|---|---|---|
| Duplicate webhook chưa được kiểm thử | Thêm test gửi lại cùng event ID và đảo thứ tự event | Consumer xử lý idempotent, trạng thái nghiệp vụ đúng |
| Provider sandbox không mô phỏng quota production | Xác minh quota production và test adapter bằng mock 429 | Retry-After/backoff được chứng minh; quota owner xác nhận limit |
| Alert không route tới on-call | Sửa routing và chạy notification test | Page được acknowledge bởi primary và backup |
| Migration test dùng dataset nhỏ | Chạy rehearsal với volume đại diện | Lock time, replication lag và rollback đạt ngưỡng |

Không đóng action chỉ vì code đã merge. Cần kiểm tra acceptance criteria và evidence đã được cung cấp.

## 22. Đặt tiêu chí exit và readiness gate

Trước khi bắt đầu validation, xác định điều kiện hoàn tất để tránh thay đổi tiêu chí sau khi thấy kết quả.

Exit criteria có thể gồm:

- Các workflow critical đã được thực hiện.
- Không còn defect Critical/High chưa được xử lý hoặc chấp nhận đúng thẩm quyền.
- Data integrity và business invariant đạt.
- Các dependency quan trọng đã được kiểm tra hoặc có risk treatment.
- Performance và resilience test đạt ngưỡng đã duyệt.
- Alert, log, trace và runbook có thể hỗ trợ vận hành.
- Các limitation và skipped test được công khai.
- Risk còn lại có owner và acceptance.
- Action item bắt buộc trước release đã đóng.
- Bằng chứng đủ để người review độc lập kiểm tra.

Không đặt một ngưỡng pass rate duy nhất thay cho tiêu chí nghiệp vụ. Một defect duy nhất có thể là blocker nếu nó tạo giao dịch sai hoặc mất dữ liệu; nhiều test UI ít quan trọng có thể không phải blocker nếu có risk acceptance rõ.

## 23. Tổng hợp kết quả ở cấp đợt kiểm thử

Executive summary nên cho thấy:

- Overall status: Pass, Conditional, Fail hoặc Inconclusive theo định nghĩa tổ chức.
- Build/config/environment đã kiểm tra.
- Số test theo Passed, Failed, Blocked, Skipped, Inconclusive.
- Workflow critical đã bao phủ.
- Defect theo severity.
- Limitation và risk đáng chú ý.
- Action bắt buộc trước release.
- Recommendation và người ra quyết định.

Ví dụ bảng tổng hợp:

| Chỉ số | Kết quả |
|---|---:|
| Total test cases | 120 |
| Passed | 108 |
| Failed | 4 |
| Blocked | 3 |
| Skipped | 2 |
| Inconclusive | 3 |
| Critical defects open | 0 |
| High defects open | 1 |

Các số liệu trên chỉ minh họa cách trình bày. Cần giải thích mẫu số, test bị skip và test chạy lại. Không tính số lần retry test như các test case độc lập nếu mục tiêu là coverage.

## 24. Mẫu báo cáo E2E validation

Một báo cáo có thể dùng cấu trúc:

~~~yaml
validation:
  id: E2E-VAL-2026-014
  service: checkout-service
  scope:
    workflows:
      - checkout
      - payment-confirmation
    environment: staging
    region: ap-southeast
  execution:
    started_at: "2026-12-01T02:00:00Z"
    completed_at: "2026-12-01T02:42:00Z"
    run_id: RUN-2026-884
    build: "checkout:2.7.1"
    artifact_digest: "sha256:example"
    config_revision: "cfg-219"
  summary:
    status: conditional
    passed: 42
    failed: 1
    blocked: 2
    skipped: 1
    inconclusive: 0
  findings:
    - id: DEF-431
      severity: high
      summary: "Duplicate callback creates duplicate notification"
      owner: integration-team
      due: "2026-12-03"
  limitations:
    - "Provider sandbox does not reproduce production quota"
  residual_risks:
    - id: RISK-219
      owner: service-owner
      treatment: "Validate production quota and enable throttling alerts"
  decision:
    recommendation: "no-go-until-required-actions-close"
    approver: service-owner
  evidence:
    report: "evidence://e2e/RUN-2026-884/report"
    dashboard: "evidence://e2e/RUN-2026-884/dashboard"
~~~

Đây là ví dụ về cấu trúc thông tin, không phải schema bắt buộc. Không đưa URI giả vào báo cáo thực; thay bằng reference thực từ hệ thống lưu evidence. Trạng thái conditional hoặc no-go-until-required-actions-close cần được ánh xạ theo decision policy của tổ chức.

## 25. Ví dụ: kết quả E2E của luồng đặt hàng

Một đợt E2E kiểm tra luồng từ tạo đơn, thanh toán, giữ hàng, phát event tới gửi thông báo.

Kết quả:

- Happy path tạo đơn và thanh toán thành công.
- Khi payment provider timeout, client retry tạo hai authorization.
- Inventory chỉ reserve một lần nhưng order service lưu hai payment reference.
- Webhook thứ hai đến sau khi order đã chuyển trạng thái.
- Alert duplicate payment chưa route tới on-call.

Hồ sơ cần tách các kết luận:

1. Happy path: Passed trong build và môi trường đã ghi nhận.
2. Retry/idempotency: Failed do duplicate side effect.
3. Webhook ordering: Inconclusive nếu test chưa kiểm tra đủ biến thể.
4. Alert routing: Failed hoặc Blocked tùy alert test đã chạy và quan sát thế nào.
5. Limitation: provider sandbox có thể không mô phỏng đúng timeout/duplicate của production.

Action tiếp theo có thể gồm sửa idempotency, bổ sung reconciliation, kiểm thử webhook duplicate/out-of-order, sửa alert route và xác minh provider behavior. Vì lỗi có thể gây giao dịch tài chính trùng, đây thường là blocker readiness cho luồng payment cho tới khi được sửa và retest.

Không tổng hợp toàn bộ đợt thành “95% pass” rồi bỏ qua lỗi critical. Quyết định cần dựa trên severity và business invariant.

## 26. Ví dụ: kết quả E2E của backup và restore

Một bài restore rehearsal khôi phục database thành công nhưng ứng dụng không thể xử lý giao dịch do secret và certificate trong môi trường recovery đã hết hạn.

Kết quả cần ghi:

- Database restore: Passed theo tiêu chí thời gian và checksum đã định.
- Application startup: Failed do certificate/secret dependency.
- End-to-end business flow: Blocked vì ứng dụng không thể kết nối dependency.
- RPO: Đạt hoặc không đạt dựa trên timestamp dữ liệu thực tế.
- RTO: Không đạt nếu tổng thời gian restore và xử lý dependency vượt mục tiêu.
- Limitation: bài test chưa bao gồm kiểm tra credential lifecycle trong recovery environment.

Action tiếp theo là bổ sung secret/certificate recovery, kiểm tra quyền break-glass, chạy lại full workflow và đo RTO từ lúc kích hoạt đến khi business transaction thành công. Không báo DR test pass chỉ vì database đã restore.

## 27. Báo cáo khi test bị gián đoạn hoặc dừng giữa chừng

Nếu test run dừng do môi trường, dependency hoặc quyết định an toàn:

- Ghi thời điểm dừng và ai quyết định.
- Nêu test case đã hoàn tất và test case chưa chạy.
- Ghi trạng thái hệ thống tại thời điểm dừng.
- Lưu evidence trước khi cleanup.
- Nêu nguyên nhân đã xác minh và phần còn chưa rõ.
- Xác định test nào cần chạy lại.
- Xác định dữ liệu hoặc tài nguyên cần reset.
- Đánh giá có incident hoặc change record liên quan không.

Không đánh dấu các test chưa chạy là Passed. Nếu test dừng sau khi đã tạo side effect, cần xác minh dữ liệu và trạng thái hệ thống trước khi chạy lại.

## 28. Xử lý action item và retest theo vòng đời

Luồng theo dõi sau validation:

1. Ghi nhận finding và phân loại defect/limitation/risk.
2. Đánh giá severity, priority và readiness impact.
3. Chỉ định owner, deadline và acceptance criteria.
4. Sửa lỗi hoặc bổ sung kiểm thử/mitigation.
5. Cập nhật build/config nếu có thay đổi.
6. Chạy retest cho test case liên quan.
7. Chạy regression theo risk và dependency.
8. Lưu evidence mới và liên kết với finding gốc.
9. Review trạng thái action và risk còn lại.
10. Cập nhật readiness recommendation và xin sign-off.

Giữ lịch sử các lần chạy. Không ghi đè kết quả fail trước đó bằng kết quả pass mới; cần liên kết cả hai để thể hiện defect đã được xử lý.

## 29. Quy tắc kết luận và sign-off

Kết luận nên tách ba phần:

- **Technical result:** test nào pass/fail/blocked và evidence tương ứng.
- **Operational readiness:** alert, runbook, support, backup, recovery và ownership đã sẵn sàng đến đâu.
- **Release decision:** go, conditional go hoặc no-go theo policy và người có thẩm quyền.

Người viết báo cáo có thể đưa ra recommendation nhưng không tự thay thế approver. Sign-off cần ghi:

- Người quyết định và vai trò.
- Quyết định và phạm vi áp dụng.
- Build/config/environment được chấp thuận.
- Defect/risk được chấp nhận hoặc điều kiện phải hoàn tất.
- Thời hạn của exception.
- Điều kiện tự động dừng hoặc review lại.
- Ngày giờ và link tới evidence.

Conditional go phải có điều kiện kiểm chứng được, owner và deadline. Không dùng conditional go để trì hoãn việc xử lý một blocker critical không có mitigation an toàn.

## 30. Những lỗi thường gặp khi ghi nhận kết quả

- **Chỉ báo pass rate:** che khuất lỗi nghiêm trọng và coverage gap.
- **Không ghi build/config:** không biết chính xác trạng thái đã kiểm thử.
- **Không lưu expected result:** không thể đánh giá observed result có đúng hay không.
- **Gộp Blocked vào Passed:** làm sai lệch kết luận.
- **Không phân biệt defect và limitation:** action xử lý không đúng bản chất.
- **Không ghi test data/correlation ID:** khó đối chiếu nhiều hệ thống.
- **Chỉ lưu screenshot:** thiếu bằng chứng backend và data integrity.
- **Rerun tới khi pass:** che giấu flaky behavior.
- **Đóng defect sau khi merge:** chưa có retest/regression evidence.
- **Không công khai mock/sandbox:** người review tưởng đã kiểm tra provider thật.
- **Không có owner/deadline:** finding tồn tại qua nhiều release.
- **Không ghi risk acceptance:** không rõ ai chịu trách nhiệm cho giới hạn còn lại.
- **Kết luận vượt scope:** một happy path được dùng để tuyên bố toàn hệ thống ready.
- **Không giữ lịch sử:** mất khả năng so sánh trước và sau fix.

## 31. Đưa kết quả validation vào Operational Readiness Review

ORR cần kiểm tra hồ sơ E2E có đủ bằng chứng để hỗ trợ quyết định triển khai và bàn giao.

| Miền review | Câu hỏi cần trả lời | Bằng chứng phù hợp |
|---|---|---|
| Scope/traceability | Yêu cầu và risk quan trọng đã liên kết tới test chưa? | Requirement-to-test matrix |
| Test context | Build, config, environment và test data có xác định được không? | Run metadata và artifact digest |
| Result quality | Expected và observed result có rõ không? | Test report và evidence |
| Coverage | Happy path, error, data, dependency và recovery đã được bao phủ đến đâu? | Coverage matrix |
| Defects | Defect có severity, impact, owner và fix/retest plan không? | Defect register |
| Limitations | Mock, sandbox, skipped test và environment gap có được công khai không? | Limitation register |
| Evidence integrity | Log, trace, query và report có thể truy vết và truy cập an toàn không? | Evidence index, RBAC và retention |
| Flaky/blocked | Kết quả không ổn định hoặc bị chặn được xử lý thế nào? | Run history và blocker record |
| Retest/regression | Fix đã được xác minh và regression scope có hợp lý không? | Retest/regression report |
| Residual risk | Rủi ro còn lại có owner và acceptance đúng thẩm quyền không? | Risk register và approval |
| Actions | Action item có owner, deadline và acceptance criteria không? | Action tracker |
| Decision | Go/no-go gắn với build, scope và người phê duyệt chưa? | Sign-off record |

Trước buổi review, Test Lead nên chuẩn bị summary, traceability matrix, test run metadata, coverage matrix, defect/limitation/risk register, evidence index, retest history và recommendation. Service Owner cần xem các blocker và residual risk; người phê duyệt phải biết rõ quyết định áp dụng cho build và phạm vi nào.

Nếu test report không thể truy ngược tới bằng chứng hoặc có test critical bị skipped/blocked, ORR cần ghi nhận khoảng trống. Có thể yêu cầu kiểm thử bổ sung hoặc risk acceptance theo thẩm quyền trước khi quyết định release.

## 32. Checklist hoàn tất E2E validation

1. Mục tiêu, scope và tiêu chí pass/fail được xác định trước.
2. Requirement, risk, scenario, test case và run ID có liên kết.
3. Build, artifact, config, schema và environment được ghi nhận.
4. Test data, tenant và correlation ID có thể truy vết.
5. Expected result và observed result được ghi cho từng test quan trọng.
6. Result status phân biệt Passed, Failed, Blocked, Skipped, Inconclusive và Not applicable.
7. Deviation được phân loại và đánh giá business impact.
8. Defect có severity, priority, owner, due date và reproduction evidence.
9. Limitation nêu rõ phần đã xác minh và phần chưa thể kết luận.
10. Mock, sandbox, provider behavior và environment gap được công khai.
11. Log, trace, metric, query và report có reference ổn định.
12. Evidence được mask, bảo vệ quyền truy cập và lưu theo retention.
13. Coverage được đánh giá theo workflow, error, data, dependency và recovery.
14. Flaky test giữ lại lịch sử và có owner xử lý.
15. Fix có retest và regression evidence.
16. Risk còn lại có mitigation, owner và risk acceptance nếu cần.
17. Action item có acceptance criteria và deadline.
18. Exit criteria và readiness gate được đánh giá.
19. Recommendation nêu rõ blocker, limitation và residual risk.
20. Sign-off gắn với build, scope, người quyết định và thời điểm.
21. Change, incident và action record liên quan được liên kết.
22. Hồ sơ đủ để người review độc lập tái kiểm tra kết luận.

Ghi nhận đầy đủ kết quả, sai lệch, giới hạn và hành động tiếp theo giúp E2E validation trở thành bằng chứng có thể truy vết cho quyết định production. Khi test context rõ, expected và observed được so sánh, limitation được công khai, defect có owner và risk được chấp nhận đúng thẩm quyền, nhóm có thể xác định chính xác điều gì đã sẵn sàng, điều gì cần xử lý và điều kiện nào cho phép tiếp tục.

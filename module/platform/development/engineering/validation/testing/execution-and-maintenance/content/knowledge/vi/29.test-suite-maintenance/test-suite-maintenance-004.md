# Cân nhắc giá trị bảo vệ khi xóa hoặc gộp test

Test suite lớn dần theo thời gian. Mỗi defect được phát hiện có thể dẫn tới một test mới; mỗi thay đổi sản phẩm có thể bổ sung thêm scenario, fixture hoặc assertion. Sau nhiều release, suite có thể chứa các test kiểm tra cùng một hành vi, test không còn phản ánh requirement hiện tại, test chậm hoặc flaky, và những test mà không ai còn biết chúng đang bảo vệ rủi ro nào. Khi đó, nhóm thường cân nhắc xóa hoặc gộp test để giảm thời gian chạy và chi phí bảo trì.

Xóa hoặc gộp test có thể làm suite gọn hơn, nhưng cũng có thể loại bỏ lớp bảo vệ duy nhất cho một điều kiện biên, một role, một state transition hoặc một regression từng xảy ra. Hai test trông giống nhau ở tên hoặc assertion chưa chắc có giá trị giống nhau. Một test có thể kiểm tra cùng kết quả với test khác nhưng chạy trong điều kiện khác, dùng oracle độc lập hơn hoặc phát hiện lỗi ở boundary khác.

**Giá trị bảo vệ của test** là mức đóng góp của test vào khả năng phát hiện lỗi có ý nghĩa trước khi lỗi ảnh hưởng tới người dùng hoặc hệ thống. Khi cân nhắc xóa hoặc gộp, cần so sánh phần bảo vệ duy nhất mà test cung cấp với chi phí thực thi, độ flaky, độ khó bảo trì và khả năng chẩn đoán. Quyết định phải dựa trên requirement, risk, evidence và lịch sử suite; không dựa riêng vào số lượng test hoặc độ giống nhau của code.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, bảo trì test suite là hoạt động giữ cho bộ kiểm thử nhỏ gọn, đáng tin và có khả năng phát hiện regression. Một thay đổi chỉ được xem là an toàn khi nhóm chứng minh được các hành vi quan trọng vẫn được bảo vệ sau khi xóa, gộp hoặc chuyển test sang cách tổ chức khác.

## 1. Vì sao cần cân nhắc giá trị bảo vệ?

Một suite quá lớn có thể làm pipeline chậm, tăng chi phí runner, tạo nhiều failure khó triage và làm developer mất niềm tin vào kết quả. Nhưng xóa test thiếu phân tích có thể khiến defect cũ quay lại mà không còn test nào phát hiện.

Việc đánh giá giá trị bảo vệ giúp:

1. Giữ test bảo vệ requirement, business rule và rủi ro quan trọng.
2. Phát hiện test trùng lặp thực sự, không nhầm overlap với redundancy.
3. Giảm runtime và chi phí bảo trì mà không tạo coverage gap.
4. Giữ lại test có khả năng bắt regression đã từng xảy ra.
5. Chọn đúng test nên parameterize, refactor, merge, quarantine hoặc delete.
6. Cải thiện khả năng định vị lỗi bằng failure message và test boundary rõ.
7. Làm rõ vì sao một test tồn tại và ai chịu trách nhiệm cho nó.

Mục tiêu không phải đạt số test ít nhất. Mục tiêu là mỗi test còn lại có lý do tồn tại, oracle đáng tin và đóng góp rõ cho việc phát hiện lỗi.

## 2. Phân biệt xóa, gộp và refactor test

Ba hành động này có tác động khác nhau:

| Hành động | Thay đổi | Khi phù hợp |
|---|---|---|
| Delete | Loại bỏ test case hoặc assertion khỏi suite | Hành vi đã hết hiệu lực, test trùng đã được chứng minh hoặc không còn giá trị bảo vệ |
| Merge | Kết hợp các scenario vào một test có cấu trúc chung | Các trường hợp có cùng mục tiêu, setup và oracle, chỉ khác dữ liệu hoặc biến thể |
| Parameterize | Giữ nhiều trường hợp dữ liệu trong một test template | Cùng hành vi cần xác minh trên nhiều input/role/boundary |
| Refactor | Đổi cách tổ chức hoặc helper nhưng giữ nguyên coverage hành vi | Test khó bảo trì, lặp code hoặc cấu trúc không rõ |
| Split | Tách một test lớn thành nhiều test độc lập | Một test chứa nhiều hành vi, failure khó định vị hoặc setup quá phức tạp |
| Quarantine | Tạm đưa test ra khỏi blocking path theo policy | Test có vấn đề ổn định nhưng vẫn có giá trị cần giữ trong khi điều tra |

Gộp test không đồng nghĩa giảm số scenario được kiểm tra. Có thể dùng một parameterized test để kiểm tra nhiều input, nhưng từng case vẫn cần kết quả riêng, tên/ID rõ và báo cáo được dòng dữ liệu gây fail.

Refactor cũng không phải xóa test. Nếu thay đổi helper, fixture hoặc test framework, cần giữ các assertion và scenario được bảo vệ. Trong review, phân biệt rõ thay đổi cấu trúc với thay đổi coverage.

## 3. Giá trị bảo vệ không đồng nghĩa với code coverage

Code coverage cho biết phần code nào được thực thi; nó không chứng minh test có assertion đủ mạnh hoặc kiểm tra đúng behavior.

Ví dụ:

- Hai test cùng chạy qua một method nhưng kiểm tra hai role có quyền khác nhau.
- Một test chạy qua nhánh lỗi nhưng chỉ assert response không null.
- Một test không tăng line coverage nhưng xác nhận dữ liệu không bị rò giữa hai tenant.
- Một test integration bảo vệ contract giữa service và queue, dù unit test đã cover từng class.
- Một test regression bắt được lỗi từng xảy ra sau khi đổi timezone, dù line coverage của nó giống test khác.

Không xóa test chỉ vì báo cáo coverage cho thấy nó không thêm line hoặc branch coverage. Cũng không giữ test chỉ vì nó làm coverage tăng nếu oracle yếu hoặc không gắn với hành vi cần bảo vệ.

## 4. Những chiều tạo nên giá trị bảo vệ

Khi đánh giá một test, xem xét các chiều sau:

| Chiều | Câu hỏi cần trả lời |
|---|---|
| Requirement coverage | Test bảo vệ requirement, acceptance criteria hoặc business rule nào? |
| Risk coverage | Nếu bỏ test, lỗi nào có thể lọt qua và hậu quả ra sao? |
| Unique scenario | Test có kiểm tra điều kiện, state, role hoặc boundary mà test khác không có? |
| Oracle quality | Expected có đúng nguồn chuẩn và assertion có phát hiện actual sai? |
| Defect history | Test có từng phát hiện defect thực tế hoặc bảo vệ lỗi đã sửa? |
| Mutation sensitivity | Test có phát hiện được một số thay đổi sai có ý nghĩa không? |
| Layer and integration | Test có kiểm tra contract hoặc tương tác không được test khác bao phủ? |
| Diagnostic value | Khi fail, test có chỉ rõ hành vi và vị trí lỗi không? |
| Reliability | Test có ổn định, deterministic và có isolation không? |
| Cost | Runtime, setup, data, maintenance và triage tốn bao nhiêu? |
| Replaceability | Nếu xóa, test nào khác sẽ bảo vệ cùng behavior với độ tin cậy tương đương? |

Không phải test nào cũng phải mạnh ở mọi chiều. Một test smoke có thể đơn giản nhưng bảo vệ luồng chính nhanh sau deploy. Một test migration có thể chạy ít thường xuyên nhưng có giá trị cao trước release có thay đổi schema.

## 5. Xác định test đang bảo vệ hành vi nào

Trước khi quyết định, xác định mục đích của test từ nguồn có thể truy vết:

- Requirement ID và revision.
- Acceptance criteria.
- Business rule hoặc domain invariant.
- API/event contract.
- Security/privacy policy.
- Defect ID đã được sửa.
- NFR hoặc SLA.
- Architecture/technical decision.
- Test charter hoặc risk scenario đã được phê duyệt.

Đọc test name và code chỉ là bước đầu. Tên có thể lỗi thời, assertion có thể đã bị thay đổi và comment có thể không còn đúng. Kiểm tra cả lịch sử commit, defect liên quan, fixture, helper và caller nếu cần.

Nếu không tìm thấy nguồn chuẩn, ghi rõ mục đích chưa xác định. Đừng xóa ngay một test cũ có thể đang bảo vệ behavior chưa được tài liệu hóa. Hãy hỏi owner hoặc tìm lịch sử defect trước khi quyết định.

## 6. Xác định phần bảo vệ duy nhất của test

Một test có giá trị duy nhất nếu nó kiểm tra ít nhất một điều kiện mà các test còn lại không kiểm tra với độ tin cậy tương đương.

Các điều kiện dễ bị bỏ sót:

- Role khác nhau hoặc quyền truy cập khác nhau.
- Tenant hoặc data ownership khác nhau.
- Input null, empty, malformed, Unicode hoặc boundary.
- State ban đầu khác nhau.
- Transition hợp lệ và không hợp lệ.
- Retry, duplicate request hoặc idempotency.
- Concurrency, ordering và race condition.
- Timeout, cancellation hoặc dependency unavailable.
- Transaction commit/rollback.
- Cache invalidation và stale data.
- Locale, timezone và daylight saving.
- Browser, OS, device hoặc assistive technology.
- Schema version và backward compatibility.
- Security deny path và không rò dữ liệu.
- Side effect như event, audit, email hoặc notification.

Hai test có thể gọi cùng endpoint và assert cùng HTTP status, nhưng một test dùng tenant owner còn test kia dùng tenant khác. Nếu gộp mà bỏ mất tenant boundary, suite đã mất một lớp bảo vệ quan trọng.

## 7. Phân biệt duplicate thật với overlap

**Duplicate thật** là hai test kiểm tra cùng behavior, cùng precondition có ý nghĩa, cùng expected và cùng oracle, trong khi không có khác biệt rủi ro hoặc diagnostic đáng kể.

**Overlap** là hai test cùng chạm một phần behavior nhưng khác điều kiện, boundary, layer hoặc failure mode. Overlap có thể là chủ ý để bảo vệ cùng một invariant ở nhiều lớp.

| Test A | Test B | Nhận định |
|---|---|---|
| Cùng input, cùng role, cùng API contract, cùng assertion | Lặp lại chính scenario đó ở cùng layer | Có thể là duplicate |
| User cùng tenant xem record | User tenant khác cố xem record | Overlap ở API, nhưng kiểm tra quyền khác nhau |
| Unit test kiểm tra business calculation | Integration test kiểm tra dữ liệu thực được persist đúng | Cùng domain rule nhưng khác failure mode |
| UI test kiểm tra message hiển thị | Accessibility test kiểm tra message được công bố | Cùng thông báo, khác behavior cần bảo vệ |
| Test happy path | Test retry với cùng idempotency key | Cùng operation, khác risk scenario |

Không quyết định duplicate bằng cách so sánh tên test, số assertion hoặc dòng code được gọi. Phải so sánh mục tiêu, precondition, oracle, failure mode và risk.

## 8. Lập bản đồ test trước khi xóa hoặc gộp

Một inventory đơn giản giúp nhìn ra overlap:

| Test ID | Requirement/AC | Scenario | Layer | Risk | Defect history |
|---|---|---|---|---|---|
| TC-ORD-010 | AC-ORD-01 | Tạo đơn hợp lệ | API integration | High | BUG-104 |
| TC-ORD-011 | AC-ORD-01 | Tạo đơn hợp lệ với dữ liệu chuẩn | API integration | Medium | Không có |
| TC-ORD-012 | AC-ORD-02 | Chặn đơn của tenant khác | API security | Critical | BUG-119 |
| TC-ORD-013 | AC-ORD-03 | Event được phát sau commit | Integration | High | BUG-127 |

Ví dụ này cho thấy TC-ORD-010 và TC-ORD-011 có thể cần so sánh sâu hơn; TC-ORD-012 và TC-ORD-013 có mục tiêu khác. Không thể kết luận chỉ từ việc cả bốn đều liên quan đến order.

Inventory nên có các trường tối thiểu:

- Test ID/name và suite.
- Requirement/AC/risk tag.
- Preconditions và dữ liệu chính.
- Expected result/oracle.
- Layer và dependency.
- Runtime/frequency.
- Flaky history.
- Defect history.
- Owner.
- Candidate action: keep, refactor, merge, split, quarantine hoặc delete.

## 9. Dùng ma trận scenario để tìm coverage gap

Với một behavior quan trọng, liệt kê các chiều cần bảo vệ trước khi so sánh test:

| Chiều | Scenario cần có | Test hiện tại | Trạng thái |
|---|---|---|---|
| Actor | Owner, non-owner, admin | TC-01, TC-02 | Có/thiếu |
| Input | Valid, empty, malformed, boundary | TC-03, TC-04 | Có/thiếu |
| State | Initial, completed, cancelled | TC-05 | Có/thiếu |
| Timing | Immediate, delayed, timeout | TC-06 | Có/thiếu |
| Retry | Single, duplicate, concurrent | TC-07 | Có/thiếu |
| Side effect | DB state, event, audit | TC-08 | Có/thiếu |

Khi xóa hoặc gộp, cập nhật ma trận để chứng minh mọi scenario cần thiết vẫn được test. Nếu một ô chỉ được bảo vệ bởi test đang xóa, phải bổ sung test thay thế trước hoặc trong cùng thay đổi.

Ma trận không cần liệt kê mọi tổ hợp có thể có. Chọn chiều dựa trên requirement, threat/risk model, defect history và dependency behavior. Tránh tạo hàng trăm tổ hợp không có ý nghĩa chỉ để làm ma trận đầy đủ về mặt hình thức.

## 10. Đánh giá giá trị theo rủi ro

Một test bảo vệ luồng có tác động lớn thường đáng giữ hơn một test kiểm tra chi tiết hiển thị ít ảnh hưởng, dù cả hai có cùng runtime.

Đánh giá:

- Impact nếu behavior sai.
- Likelihood regression khi vùng code thay đổi.
- Exposure: số người dùng, tenant hoặc transaction.
- Detectability: lỗi có dễ phát hiện qua monitoring hoặc test khác không?
- Reversibility: có thể rollback hoặc phục hồi dữ liệu không?
- Compliance/security obligation.
- Defect history và tần suất thay đổi.

Có thể dùng risk tier Low, Medium, High, Critical. Test critical cần có lớp bảo vệ rõ và không nên bị xóa chỉ vì trùng code với một test low-risk. Nếu nhiều test cùng bảo vệ một invariant critical, cân nhắc giữ một test ở layer phù hợp và các test bổ trợ cho failure mode riêng.

Không dùng điểm rủi ro như con số chính xác nếu rubric chưa được thống nhất. Ghi rationale và người chịu trách nhiệm cho phân loại.

## 11. Đánh giá chất lượng oracle

Một test có thể thực thi thành công nhưng không phát hiện lỗi vì oracle quá yếu:

- Chỉ assert response không null.
- Chỉ kiểm tra status 200 mà không kiểm tra body hoặc side effect bắt buộc.
- Dùng dữ liệu expected được tính bằng cùng function với production.
- Chỉ kiểm tra UI text mà không kiểm tra accessibility semantics khi đó là requirement.
- So sánh collection không xác định thứ tự trong khi order không được contract bảo đảm.
- Assert một giá trị hard-code không có nguồn chuẩn.

Khi so sánh hai test, test có oracle mạnh và độc lập hơn có thể có giá trị bảo vệ cao hơn. Tuy nhiên, không tự động giữ test dài hoặc nhiều assertion; nhiều assertion yếu không tạo thành oracle tốt.

Trước khi xóa test, xác minh test còn lại có thể phát hiện cùng lỗi bằng một assertion có ý nghĩa. Nếu test còn lại chỉ kiểm tra một phần kết quả, test bị xóa có thể đang bổ sung lớp xác nhận quan trọng.

## 12. Dùng mutation testing để kiểm tra sức phát hiện

Mutation testing tạo các thay đổi nhỏ có chủ ý trong code, ví dụ đổi điều kiện so sánh, bỏ một nhánh, thay giá trị trả về hoặc đảo logic. Nếu test không phát hiện thay đổi sai đó, mutation có thể sống sót.

Mutation testing có thể giúp trả lời:

- Test nào phát hiện một mutation có ý nghĩa?
- Hai test có cùng phát hiện một tập mutation không?
- Khi xóa một test, mutation nào không còn bị phát hiện?
- Test có assertion đủ mạnh cho logic được thay đổi không?

Nhưng mutation score không phải thước đo đầy đủ của giá trị test:

- Mutation operator có thể không đại diện cho lỗi thực tế.
- Một số mutation tương đương về behavior nên không thể bị kill.
- Mutation không nhất thiết mô phỏng lỗi cấu hình, dữ liệu, concurrency hoặc integration.
- Test có thể phát hiện mutation nhưng không kiểm tra requirement quan trọng.
- Mutation tool có thể không hỗ trợ đầy đủ language/framework.

Dùng mutation testing như một nguồn bằng chứng bổ sung, kết hợp requirement mapping, defect history và risk analysis. Không xóa test chỉ vì mutation score không thay đổi nếu test đó bảo vệ một scenario độc lập mà mutation set chưa mô phỏng.

## 13. Dùng lịch sử defect để đánh giá test

Test từng phát hiện defect thực tế có giá trị lịch sử. Hãy kiểm tra:

- Defect ID và symptom.
- Root cause và component.
- Test có bắt được lỗi trước release hay chỉ phát hiện sau đó?
- Defect có tái xuất hiện trong các lần thay đổi sau không?
- Test có bảo vệ behavior đã sửa hay chỉ vô tình fail?
- Có test khác hiện đang bảo vệ cùng invariant không?

Một test bắt được defect nghiêm trọng không mặc nhiên phải tồn tại mãi nếu behavior đã bị loại bỏ hợp lệ hoặc có test khác thay thế tốt hơn. Nhưng việc xóa cần có lý do rõ, mapping mới và bằng chứng lớp bảo vệ tương đương.

Đặc biệt thận trọng với test hồi quy cho security, data integrity, payment, permission và migration. Một defect xảy ra hiếm nhưng hậu quả lớn có thể đáng giữ test dù runtime cao.

## 14. Giá trị chẩn đoán khi test fail

Hai test có thể cùng phát hiện một defect nhưng một test cho biết chính xác boundary bị lỗi, test kia chỉ báo end-to-end flow thất bại.

Diagnostic value gồm:

- Test name nói rõ behavior.
- Failure message có expected/actual.
- Assertion chỉ ra field, state hoặc action.
- Evidence có request/trace/resource ID.
- Test xác định được component hoặc boundary.
- Failure không phụ thuộc vào một test khác chạy trước.

Một test end-to-end có thể bảo vệ trải nghiệm tổng thể, còn unit/component test giúp định vị lỗi nhanh. Gộp chúng thành một test duy nhất có thể làm mất diagnostic value hoặc khiến test chậm hơn.

Không nên xóa một test nhanh và chính xác chỉ vì một test end-to-end cũng có thể phát hiện symptom cuối cùng. Hãy cân nhắc chi phí điều tra khi failure xảy ra.

## 15. Chi phí của test

Giá trị bảo vệ cần được cân đối với chi phí:

| Chi phí | Câu hỏi |
|---|---|
| Runtime | Test chạy bao lâu và chạy thường xuyên đến mức nào? |
| Setup | Cần service, container, data seed hoặc account riêng không? |
| Cleanup | Có thể giải phóng resource an toàn và nhanh không? |
| Flakiness | Tần suất false failure và thời gian triage? |
| Maintenance | Test phải đổi theo UI/API/schema đến mức nào? |
| Debug | Khi fail, cần bao lâu để tìm nguyên nhân? |
| Infrastructure | Tốn runner, browser, database, sandbox hoặc quota nào? |
| Ownership | Có owner hiểu test và chịu trách nhiệm không? |

Một test có runtime cao không nhất thiết nên xóa. Có thể chuyển nó sang nightly hoặc release gate nếu không cần chạy ở mọi pull request. Một test flaky cũng không tự động là test vô giá trị; có thể cần sửa isolation, timing hoặc test oracle.

## 16. Không nhầm chi phí cao với giá trị thấp

Một số test chậm vì kiểm tra migration, backup/restore, cross-service contract hoặc concurrency. Chúng có thể là lớp bảo vệ duy nhất cho rủi ro lớn.

Trước khi xóa test tốn kém, xem xét:

- Chạy ít thường xuyên hơn nhưng vẫn giữ ở release gate.
- Chạy dataset nhỏ ở PR và dataset đầy đủ nightly.
- Tách setup chung nhưng giữ scenario độc lập.
- Dùng service virtualization có kiểm soát cho test nhanh.
- Chạy song song nếu isolation cho phép.
- Tối ưu fixture, polling và cleanup.
- Giữ test end-to-end ở một số luồng critical, dùng component tests cho biến thể rộng.

Không thay test integration bằng mock chỉ để giảm runtime nếu điều đó bỏ qua contract hoặc failure mode thực tế cần bảo vệ.

## 17. Tiêu chí có thể dùng để xóa test

Một test có thể là ứng viên delete khi có bằng chứng rằng:

1. Requirement hoặc behavior đã bị loại bỏ, thay thế hoặc hết hiệu lực.
2. Test trùng hoàn toàn với test khác có oracle và phạm vi tương đương.
3. Scenario không còn có thể xảy ra trong kiến trúc/sản phẩm được hỗ trợ.
4. Test kiểm tra implementation detail không còn là contract và cản trở refactor hợp lệ.
5. Test không có assertion có ý nghĩa hoặc oracle sai, và không còn lớp bảo vệ cần thiết.
6. Test chỉ lặp lại một kiểm tra đã được thay thế bằng test đáng tin hơn.
7. Test không thể duy trì và rủi ro đã được chuyển sang một kiểm soát khác được phê duyệt.

Mỗi lý do cần evidence. Ví dụ “không chạy gần đây” hoặc “không ai biết test này” không đủ để xóa. Có thể đó là test cho một luồng ít dùng nhưng hậu quả lớn.

## 18. Điều kiện nên giữ test

Nên giữ test nếu:

- Nó là test duy nhất cho một requirement hoặc risk scenario.
- Nó bảo vệ defect lịch sử nghiêm trọng.
- Nó kiểm tra boundary hoặc negative path riêng.
- Nó kiểm tra security, tenant isolation hoặc data integrity.
- Nó xác minh contract giữa các thành phần.
- Nó kiểm tra side effect mà test khác không quan sát.
- Nó phát hiện mutation hoặc regression có ý nghĩa.
- Nó giúp định vị failure nhanh.
- Test thay thế chưa có hoặc chưa được xác minh.
- Requirement chưa được owner xác nhận là hết hiệu lực.

Nếu test đang flaky hoặc chậm, ưu tiên sửa, refactor hoặc đổi lịch chạy trước khi xóa một lớp bảo vệ quan trọng.

## 19. Khi nào nên gộp thành parameterized test?

Parameterized test phù hợp khi các trường hợp:

- Cùng mục tiêu và business rule.
- Cùng precondition về mặt ý nghĩa.
- Cùng thao tác.
- Cùng oracle và cấu trúc assertion.
- Khác nhau chủ yếu ở dữ liệu hoặc một biến thể rõ.
- Có thể báo kết quả riêng cho từng tham số.

Ví dụ kiểm tra validation của order reference:

~~~java
@ParameterizedTest
@CsvSource({
    "ORD-123, true",
    "ORD-ABC, true",
    "'', false",
    "' ', false"
})
void validatesOrderReference(String reference, boolean expectedValid) {
    assertEquals(expectedValid, validator.isValid(reference));
}
~~~

Ví dụ chỉ minh họa cấu trúc. Dữ liệu và expected phải khớp rule đã được phê duyệt. Nếu mỗi trường hợp có precondition, role, state hoặc side effect khác nhau, parameterization có thể che mất sự khác biệt và làm failure khó đọc.

Nên đặt tên hiển thị theo tham số hoặc case ID. Khi một dòng fail, report phải cho biết input nào thất bại, không chỉ báo method chung.

## 20. Khi nào không nên gộp?

Không gộp chỉ vì test gọi cùng một API hoặc cùng helper. Giữ tách biệt khi:

- Preconditions khác nhau đáng kể.
- Một test kiểm tra allow, test kia kiểm tra deny.
- Expected result khác nhau.
- Root cause hoặc owner khác nhau.
- Test chạy ở layer khác và bảo vệ failure mode riêng.
- Setup/cleanup khác nhau hoặc cần isolation khác.
- Một test cần timeout/performance profile riêng.
- Test có risk tier hoặc release stage khác.
- Việc gộp khiến một failure che khuất các assertion khác.

Một test lớn có nhiều assertion không nhất thiết tương đương nhiều test nhỏ. Nếu assertion đầu fail và dừng execution, các assertion sau có thể không chạy. Gộp có thể làm giảm coverage thực tế dù số assertion trong file không giảm.

## 21. Giữ tính độc lập khi gộp

Nếu parameterize hoặc gộp scenario, bảo đảm:

- Mỗi case có input độc lập.
- Mỗi case có expected riêng.
- Test không phụ thuộc thứ tự case.
- Setup/teardown không để lại state cho case tiếp theo.
- Failure được gắn với case ID.
- Một case fail không làm mất thông tin các case khác nếu framework cho phép.
- Case có thể chạy riêng để tái hiện.

Không dùng một test method để chạy lần lượt nhiều trạng thái trên cùng một record nếu state trước làm thay đổi kết quả sau. Nếu cần test state transition, mô tả rõ chuỗi hành động là một scenario có chủ đích.

## 22. Gộp test ở cùng layer và khác layer

Hai test ở cùng layer có thể trùng thật nếu chúng dùng cùng precondition và oracle. Nhưng test ở hai layer khác nhau thường bảo vệ failure mode khác:

| Layer | Điều test xác minh | Failure có thể phát hiện |
|---|---|---|
| Unit | Logic trong class/function | Điều kiện, phép tính, nhánh logic |
| Component | Component và adapter của nó | Wiring, serialization, configuration |
| Contract | Interface giữa producer/consumer | Schema, status, compatibility |
| Integration | Nhiều thành phần và dependency | Persistence, transaction, messaging |
| End-to-end | Luồng người dùng qua hệ thống | Routing, deployment config, integration thật |
| Production smoke/monitor | Hành vi sau deploy | Runtime configuration, traffic, dependency thực |

Không xóa unit test chỉ vì end-to-end test cũng đi qua cùng logic. End-to-end test thường chậm và failure có thể khó định vị. Ngược lại, không giữ nhiều test end-to-end giống nhau nếu chúng không thêm coverage hành vi.

## 23. Đánh giá test theo lịch sử thay đổi

Một test ít fail trong lịch sử không nhất thiết vô dụng. Có thể behavior ổn định hoặc ít khi thay đổi. Một test thường xuyên fail cũng không nhất thiết có giá trị cao; có thể nó flaky do thiết kế.

Phân tích:

- Tần suất code/requirement thay đổi.
- Số lần test chạy và số lần fail.
- Failure là product defect, test defect hay infrastructure.
- Test có phát hiện defect trước khi release không?
- Defect severity và escaped impact.
- Test có còn đại diện cho behavior hiện hành không?
- Test có bị thay thế bởi contract hoặc control mới không?

Không dùng số lần fail làm thước đo duy nhất. Một test critical có thể chạy hàng nghìn lần pass và chưa từng gặp defect; nó vẫn có giá trị như hàng rào bảo vệ.

## 24. Thử nghiệm tác động trước khi xóa

Với test có giá trị chưa rõ, có thể đánh giá bằng thử nghiệm có kiểm soát:

1. Tạo nhánh hoặc change riêng cho candidate removal.
2. Ghi baseline test inventory và kết quả hiện tại.
3. Xác định scenario, requirement và risk mà test đang bảo vệ.
4. Chạy mutation testing hoặc bộ regression lịch sử phù hợp.
5. Tạm loại test trong môi trường thử nghiệm và quan sát coverage/defect signal.
6. Kiểm tra test thay thế có phát hiện được cùng các lỗi đại diện không.
7. Review kết quả với owner trước khi merge.
8. Giữ khả năng revert nếu phát hiện coverage gap.

Không cần đưa thay đổi xóa test lên production để thử. Thực hiện trên branch hoặc pipeline thử nghiệm. Không tạo mutation nguy hiểm trên dữ liệu production.

Một thử nghiệm không phát hiện khác biệt trong vài lần chạy không chứng minh test không có giá trị. Nó chỉ cung cấp một phần bằng chứng trong phạm vi mutation/scenario đã thử.

## 25. Dùng historical regression test để kiểm chứng

Nếu test được thêm sau một defect, hãy xem có thể tái tạo defect đó trên phiên bản code cũ và xác nhận test fail hay không:

- Tìm defect ID và commit sửa.
- Xác định test được thêm để bắt symptom nào.
- Chạy test trên revision trước fix nếu môi trường cho phép.
- Xác nhận test fail theo expected.
- Chạy trên revision đã sửa và xác nhận pass.
- Kiểm tra test có thực sự bắt đúng defect hay chỉ fail do setup khác.

Nếu một test candidate bị coi là duplicate nhưng là test duy nhất bắt được historical regression, không xóa cho tới khi có test thay thế chứng minh được cùng behavior.

## 26. Đánh giá test flaky trước khi delete

Flaky test làm giảm niềm tin vào suite, nhưng xóa test có thể bỏ mất coverage. Trước khi quyết định:

- Xác định tỷ lệ fail theo số attempt và thời gian.
- Phân loại product, test, environment và data race.
- Kiểm tra isolation và shared resource.
- Xem test có giá trị bảo vệ duy nhất không.
- Thử fixed clock, seed, namespace hoặc explicit wait nếu phù hợp.
- Chuyển test sang stage ít thường xuyên hơn nếu chi phí là vấn đề.
- Dùng quarantine tạm thời có owner và expiry nếu policy cho phép.

Chỉ delete khi behavior không còn hiệu lực hoặc đã có lớp bảo vệ thay thế đủ tin cậy. Flaky không đồng nghĩa redundant.

## 27. Đánh giá test không còn phù hợp với requirement

Requirement có thể thay đổi hoặc feature bị loại bỏ. Trước khi xóa:

1. Xác minh requirement revision mới đã được phê duyệt.
2. Kiểm tra feature có còn được hỗ trợ trong release hoặc API version nào không.
3. Xác định test có đang bảo vệ backward compatibility không.
4. Kiểm tra client hoặc tenant cũ còn phụ thuộc behavior không.
5. Xác định dữ liệu lịch sử hoặc migration còn cần behavior cũ không.
6. Cập nhật traceability và test inventory.
7. Lưu lý do xóa và release áp dụng.

Một feature bị ẩn khỏi UI không nhất thiết đã bị loại khỏi API hoặc data model. Không xóa test chỉ dựa trên việc không còn thấy control trên giao diện.

## 28. Kiểm tra dependency và caller trước khi xóa

Test có thể được gọi gián tiếp qua:

- Test suite aggregate.
- Build profile hoặc CI job.
- Test tag/annotation selection.
- Shared test helper hoặc parameter source.
- Test plan trong release pipeline.
- Contract verification job.
- Script tạo test data.
- Dashboard hoặc quality gate policy.

Trước khi xóa hoặc đổi tên, tìm mọi reference trong repository và cấu hình build liên quan. Nếu test ID được tham chiếu ngoài code, cập nhật mapping có kiểm soát.

Không xóa helper dùng chung khi chỉ một test bị xóa. Kiểm tra caller khác và giữ helper nếu còn được sử dụng.

## 29. Đánh giá ảnh hưởng tới test selection và quality gate

Test suite có thể được chọn theo tag, path, requirement hoặc risk tier. Xóa/gộp test có thể làm thay đổi tập test được chọn trong CI:

- Test ID mới có giữ đúng tag không?
- Required test group có còn đủ số scenario?
- Release gate có tham chiếu test cũ không?
- Quarantine list có ID cũ không?
- Test selection theo changed component có còn chọn test mới?
- Dashboard và report có mất lịch sử do đổi tên không?

Một test gộp có thể chứa các case thuộc risk tier khác nhau. Nếu pipeline không thể chọn từng case, việc gộp có thể khiến test critical bị chạy sai lịch hoặc bị loại khỏi gate. Khi cần, giữ các test riêng hoặc gắn metadata cho từng parameter row.

## 30. Quy trình ra quyết định giữ, refactor, merge hoặc delete

1. **Inventory:** xác định test candidate và các test liên quan.
2. **Trace:** nối test với requirement, risk, defect và owner.
3. **Compare:** so sánh precondition, action, expected, oracle và layer.
4. **Measure:** xem runtime, flaky rate, maintenance và diagnostic value.
5. **Assess risk:** xác định phần bảo vệ sẽ mất nếu xóa/gộp.
6. **Find replacement:** chỉ rõ test hoặc control thay thế từng scenario.
7. **Experiment:** chạy mutation/historical regression hoặc branch thử nghiệm nếu cần.
8. **Decide:** chọn keep, refactor, merge, split, quarantine hoặc delete.
9. **Review:** nhờ owner QA/domain/component xác nhận theo risk.
10. **Update:** sửa inventory, traceability, test selection và documentation.
11. **Verify:** chạy suite liên quan và kiểm tra gate.
12. **Record:** lưu decision, evidence và khả năng revert.

Không cần chạy tất cả bước chuyên sâu cho một test rõ ràng đã obsolete, nhưng mọi quyết định xóa test quan trọng cần có rationale và bằng chứng tương ứng.

## 31. Ma trận quyết định tham khảo

| Giá trị bảo vệ | Chi phí | Hành động thường phù hợp |
|---|---|---|
| Cao, duy nhất | Thấp | Giữ |
| Cao, duy nhất | Cao | Giữ và tối ưu/refactor hoặc chuyển stage |
| Cao nhưng trùng một phần | Trung bình | Giữ scenario riêng; có thể parameterize |
| Thấp, duplicate đã chứng minh | Cao | Gộp hoặc xóa sau khi xác minh coverage |
| Chưa rõ, có lịch sử defect | Bất kỳ | Giữ tạm và điều tra |
| Thấp vì behavior obsolete đã xác nhận | Trung bình/cao | Xóa có traceability |
| Giá trị cao nhưng flaky | Cao | Sửa isolation/oracle, quarantine tạm có owner |
| Oracle yếu nhưng requirement quan trọng | Bất kỳ | Sửa test, không xóa requirement coverage |

Ma trận là hướng dẫn thảo luận, không phải quyết định tự động. Người chịu trách nhiệm cần xem cả risk, evidence và phạm vi release.

## 32. Ví dụ: hai test validation có vẻ giống nhau

Hai test kiểm tra mã khách hàng:

- Test A nhập mã hợp lệ gồm chữ và số, xác nhận API chấp nhận.
- Test B nhập mã hợp lệ có chữ thường, xác nhận matching không phân biệt hoa thường.

Cả hai cùng gọi validator và assert true. Nếu chỉ so sánh assertion, chúng có vẻ trùng. Nhưng nếu requirement có quy tắc case-insensitive, test B bảo vệ một điều kiện riêng. Có thể parameterize hai dữ liệu trong cùng test method nếu mỗi row được báo cáo riêng. Không được xóa row chữ thường.

## 33. Ví dụ: test UI và test API cùng kiểm tra quyền

Một test UI xác nhận nút Edit không xuất hiện với user chỉ có quyền read. Một test API gửi request update trực tiếp và xác nhận bị từ chối.

Hai test không duplicate:

- UI test kiểm tra khả năng khám phá và hiển thị affordance.
- API test kiểm tra enforcement ở server.

Nếu chỉ giữ UI test, người dùng có thể gọi API trực tiếp. Nếu chỉ giữ API test, giao diện vẫn có thể gây nhầm lẫn hoặc hiển thị hành động không được phép. Giữ cả hai nếu cả hai behavior nằm trong requirement.

## 34. Ví dụ: nhiều test end-to-end cho cùng luồng đăng nhập

Suite có năm test end-to-end tạo account mới, đăng nhập và mở dashboard; khác nhau ở dữ liệu profile nhưng không có requirement khác nhau. Chúng cùng setup browser, gọi cùng API và assert cùng dashboard title.

Có thể:

- Giữ một test smoke end-to-end cho luồng chính.
- Chuyển biến thể profile thành component/API tests nếu đó là behavior dữ liệu.
- Parameterize các input thực sự cần kiểm tra.
- Giữ riêng các scenario MFA, locked account, password expired và unauthorized.

Việc giảm số test end-to-end có thể làm pipeline nhanh hơn mà vẫn giữ các risk scenario. Không xóa test MFA hoặc locked account chỉ vì chúng cũng đi qua login flow.

## 35. Ví dụ: test cũ từng bắt lỗi concurrency

Một test concurrency chạy lâu và thỉnh thoảng fail. Nó được thêm sau defect tạo hai reservation cho cùng một inventory unit.

Trước khi xóa:

- Xác minh requirement vẫn yêu cầu không oversell.
- Kiểm tra test có tạo request đồng thời thực sự hay chỉ gọi tuần tự.
- Xác minh test có từng bắt defect trên revision cũ.
- Kiểm tra test có isolation và deterministic coordination.
- Cân nhắc thay bằng integration test concurrency có barrier và assertion invariant rõ hơn.
- Giữ lớp bảo vệ tương đương trước khi bỏ test cũ.

Nếu test cũ flaky do dùng sleep tùy ý, sửa synchronization thay vì bỏ scenario concurrency. Một test không ổn định có thể là test quan trọng được triển khai chưa tốt.

## 36. Ghi decision record cho việc xóa hoặc gộp

Một decision record nên lưu:

- Candidate test ID và tên.
- Hành động đề xuất.
- Requirement/risk/defect liên quan.
- Các test khác được so sánh.
- Scenario unique và overlap.
- Evidence từ mutation/historical regression nếu có.
- Chi phí runtime/maintenance/flaky.
- Coverage thay thế sau khi thay đổi.
- Người review và phê duyệt.
- Commit/release áp dụng.
- Kế hoạch revert nếu phát hiện coverage gap.

Ví dụ:

~~~yaml
test_suite_change:
  decision_id: TSM-042
  action: MERGE
  candidates:
    - TC-CUST-014
    - TC-CUST-015
  target_test: TC-CUST-014
  rationale:
    - Both cases verify the same approved normalization rule.
    - Preconditions and oracle are equivalent.
    - The input variants remain separate parameter rows.
  preserved_scenarios:
    - uppercase_reference
    - lowercase_reference
  requirement:
    id: REQ-CUST-008
    revision: 3
  evidence:
    - mutation-run-204
    - regression-run-8421
  reviewed_by:
    - qa-owner
    - domain-owner
  rollback_plan: revert the suite change if either parameter row is lost
~~~

Đây là ví dụ schema minh họa. Tên field, ID và approval flow cần theo công cụ nội bộ. Chỉ ghi coverage được giữ lại khi đã lập bản đồ và xác minh các scenario tương ứng.

## 37. Review thay đổi test suite

Review nên tập trung vào behavior được giữ lại:

- Test nào bị xóa/gộp và lý do?
- Requirement nào được bảo vệ trước và sau?
- Scenario nào đã chuyển sang test khác?
- Expected và oracle có tương đương không?
- Có mất role, boundary, negative path hoặc side effect không?
- Test selection/quality gate có còn chạy case bắt buộc?
- Test report có còn phân biệt được case fail?
- Có lịch sử defect nào cần giữ?
- Có owner phê duyệt cho risk cao?

Một pull request xóa nhiều test cần có inventory hoặc decision record, không chỉ một mô tả “remove duplicate tests”. Reviewer phải hiểu lớp bảo vệ thay thế nằm ở đâu.

## 38. Triển khai xóa test an toàn

Khi đã quyết định delete:

1. Xác nhận requirement/feature hết hiệu lực hoặc coverage thay thế đã được chứng minh.
2. Cập nhật test selection, tag, release gate và traceability.
3. Xóa đúng test case hoặc assertion đã được review.
4. Không xóa helper/fixture dùng chung nếu còn caller.
5. Chạy suite gần nhất và required regression.
6. Kiểm tra test count/coverage thay đổi có đúng dự kiến.
7. Kiểm tra report và dashboard không còn reference hỏng.
8. Lưu commit và decision record.

Nếu thay đổi tạo coverage gap hoặc quality gate bỏ sót test required, revert hoặc bổ sung test thay thế trước khi hoàn tất.

## 39. Triển khai gộp/parameterize an toàn

Khi merge:

- Giữ tất cả input scenario cần thiết.
- Gắn case ID hoặc display name riêng.
- Giữ expected result riêng cho từng row.
- Không chia sẻ mutable state ngoài ý muốn.
- Xác minh thứ tự thực thi không ảnh hưởng.
- Đảm bảo một row fail không làm mất thông tin các row khác.
- Giữ tag/risk metadata nếu từng case thuộc gate khác nhau.
- Kiểm tra test selection có thể chọn đúng case.

Sau merge, so sánh số scenario trước/sau, không chỉ số method. Nếu 10 test method được gộp thành một parameterized method có 10 row, số scenario vẫn là 10.

## 40. Theo dõi kết quả sau khi xóa hoặc gộp

Sau khi thay đổi, theo dõi trong một khoảng release phù hợp:

- Runtime và pipeline duration.
- Flaky rate.
- Failure localization và triage time.
- Required scenario coverage.
- Mutation score trên vùng logic liên quan.
- Defect escape và regression reopen.
- Test selection và gate verdict.
- Chi phí bảo trì fixture/helper.

Nếu phát hiện defect ở scenario đã xóa, xem lại decision record và khôi phục test hoặc bổ sung test mới. Không đổ lỗi cho quyết định cũ; dùng dữ liệu mới để cải tiến tiêu chí đánh giá.

## 41. Những anti-pattern cần tránh

- **Xóa vì test trông giống nhau:** bỏ qua precondition và failure mode khác.
- **Xóa vì ít khi fail:** nhầm sự ổn định của sản phẩm với giá trị bảo vệ thấp.
- **Xóa vì runtime cao:** bỏ lớp bảo vệ critical thay vì tối ưu hoặc đổi lịch chạy.
- **Dựa duy nhất vào code coverage:** bỏ qua requirement, security và integration risk.
- **Gộp mọi scenario vào một test lớn:** làm failure khó định vị và state phụ thuộc.
- **Xem parameterized method là một scenario:** bỏ sót từng row và risk metadata.
- **Xóa test flaky thay vì điều tra:** che race condition hoặc isolation defect.
- **Xóa historical regression test không có thay thế:** để defect cũ tái xuất.
- **Dùng cùng implementation để tạo expected:** oracle có thể lặp lại bug.
- **Không kiểm tra test selection:** test mới không được quality gate chạy.
- **Không ghi decision record:** không giải thích được vì sao coverage thay đổi.
- **Giữ test chỉ vì đã tồn tại lâu:** duy trì assertion lỗi thời và chi phí vô ích.
- **Xóa helper không kiểm tra caller:** làm hỏng test khác ngoài phạm vi.
- **Đếm test method thay vì scenario:** đánh giá sai tác động của merge.

## 42. Checklist cân nhắc xóa hoặc gộp test

**Hiểu giá trị bảo vệ**

- [ ] Test được liên kết với requirement, risk, defect hoặc rationale rõ ràng.
- [ ] Preconditions, action, expected và oracle đã được so sánh.
- [ ] Unique scenario, boundary, role, state và side effect được liệt kê.
- [ ] Lịch sử defect và regression được kiểm tra.
- [ ] Diagnostic value và failure mode được đánh giá.

**So sánh chi phí và redundancy**

- [ ] Duplicate thật được phân biệt với overlap có chủ đích.
- [ ] Runtime, flaky rate, setup, cleanup và maintenance được xem xét.
- [ ] Code coverage không được dùng làm tiêu chí duy nhất.
- [ ] Mutation/historical regression được dùng khi phù hợp.
- [ ] Test thay thế có thể bảo vệ cùng behavior với độ tin cậy tương đương.

**Thực hiện thay đổi**

- [ ] Quyết định keep/refactor/merge/split/quarantine/delete có rationale.
- [ ] Scenario được giữ lại và case ID được bảo toàn.
- [ ] Test selection, tag, gate và traceability được cập nhật.
- [ ] Helper/fixture và caller được kiểm tra.
- [ ] Regression suite được chạy trên đúng build.
- [ ] Decision record có owner, reviewer và rollback plan.

**Theo dõi sau thay đổi**

- [ ] Runtime và reliability được so sánh với baseline.
- [ ] Không có required coverage bị mất.
- [ ] Failure report vẫn chỉ rõ case/parameter gây lỗi.
- [ ] Defect escape và reopen được theo dõi.
- [ ] Có thể revert hoặc bổ sung test khi phát hiện gap.

Cân nhắc giá trị bảo vệ trước khi xóa hoặc gộp test giúp suite giảm chi phí mà vẫn giữ khả năng phát hiện regression. Hãy xác định test đang bảo vệ requirement và risk nào, phân biệt duplicate thật với overlap, đánh giá oracle, defect history và diagnostic value, rồi chứng minh test còn lại hoặc test thay thế vẫn bao phủ các scenario cần thiết. Khi quyết định được review, ghi traceability và theo dõi sau thay đổi, việc bảo trì suite trở thành một hoạt động quản lý chất lượng có bằng chứng thay vì chỉ giảm số lượng test.

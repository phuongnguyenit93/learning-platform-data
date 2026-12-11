# Định nghĩa quality gate từ trạng thái thực thi và rủi ro

Một pipeline có thể hiển thị màu xanh dù một số test quan trọng chưa chạy, test bị retry sau khi fail, môi trường dùng chung bị nhiễm dữ liệu hoặc report thiếu bằng chứng. Ngược lại, pipeline có thể đỏ vì runner mất kết nối dù không có bằng chứng sản phẩm sai. Nếu quality gate chỉ nhìn vào tỷ lệ pass hoặc exit code cuối cùng, nhóm dễ đưa ra quyết định phát hành dựa trên tín hiệu không đầy đủ.

**Quality gate** là tập hợp điều kiện có thể kiểm chứng để quyết định một thay đổi, build hoặc release được tiếp tục, bị chặn, cần cảnh báo hay phải chờ thêm bằng chứng. Gate cần xét cả trạng thái thực thi của test và mức rủi ro của phần thay đổi. Trạng thái cho biết kết quả có đáng tin và đủ coverage hay không; rủi ro cho biết hậu quả nếu một lỗi lọt qua và mức kiểm soát cần thiết.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, quality gate là điểm quyết định nối test execution, test isolation, regression, defect management và CI/CD. Gate có chất lượng phải phân biệt pass với skipped, blocked, flaky và inconclusive; kiểm tra tính hợp lệ của môi trường và bằng chứng; áp dụng ngưỡng theo rủi ro; đồng thời lưu lý do và người chịu trách nhiệm cho quyết định cuối cùng.

## 1. Quality gate giải quyết vấn đề gì?

Test suite tạo ra nhiều tín hiệu: assertion pass/fail, exception, timeout, report, coverage, security finding, performance metric và trạng thái hạ tầng. Một pipeline cần quy tắc để diễn giải các tín hiệu đó thành quyết định nhất quán.

Quality gate giúp:

1. Chặn thay đổi khi có lỗi nghiêm trọng hoặc tiêu chí bắt buộc chưa đạt.
2. Không coi test chưa chạy hoặc không đáng tin là test pass.
3. Điều chỉnh độ sâu kiểm tra theo tác động và rủi ro của thay đổi.
4. Đảm bảo test quan trọng thực sự được thực thi trên build và môi trường đúng.
5. Đưa ra cảnh báo hoặc yêu cầu phê duyệt khi còn rủi ro có kiểm soát.
6. Ghi lại bằng chứng để có thể giải thích vì sao pipeline cho phép hoặc chặn release.
7. Phát hiện chất lượng của chính hệ thống kiểm thử: flaky test, môi trường không cô lập và artifact thiếu.

Gate không thay thế test case, review code, threat modeling hoặc quyết định phát hành. Nó thực thi những điều kiện đã được nhóm và owner có thẩm quyền thống nhất.

## 2. Phân biệt trạng thái thực thi với quyết định của gate

Đây là hai lớp thông tin khác nhau:

- **Execution status** mô tả điều đã xảy ra với một test, suite hoặc job.
- **Gate verdict** mô tả pipeline được phép tiếp tục hay phải dừng dựa trên trạng thái, coverage, evidence và risk policy.

Ví dụ, một test có trạng thái FAILED; gate có thể trả BLOCK nếu test thuộc luồng thanh toán quan trọng. Một test có trạng thái BLOCKED vì database test không sẵn sàng; gate không thể coi đó là pass, mà có thể trả INCONCLUSIVE hoặc BLOCK tùy policy của stage. Một test PASSED nhưng chạy trên commit khác build cần phát hành thì kết quả không hợp lệ để làm bằng chứng cho build đó.

Không nên dùng một trường status duy nhất để biểu diễn cả kết quả test và quyết định release. Giữ hai trường riêng giúp biết pipeline dừng vì test fail, thiếu coverage, môi trường lỗi hay policy không cho phép.

## 3. Chuẩn hóa trạng thái thực thi

Mỗi test hoặc test group cần có tập trạng thái nhất quán. Tên enum có thể khác theo công cụ, nhưng ý nghĩa nên được chuẩn hóa:

| Trạng thái | Ý nghĩa | Cách gate nên hiểu |
|---|---|---|
| PASSED | Test chạy đầy đủ và actual đáp ứng expected | Có thể tính vào pass nếu run hợp lệ |
| FAILED | Assertion hoặc hành vi sản phẩm không đạt expected | Xét severity/risk; thường chặn nếu thuộc tiêu chí bắt buộc |
| ERROR | Test/runtime ném lỗi ngoài assertion hoặc không hoàn tất đúng quy trình | Cần phân loại; không tính là pass |
| TIMED_OUT | Vượt deadline đã cấu hình hoặc được yêu cầu | Xét timeout có thuộc product behavior hay infrastructure |
| SKIPPED | Test chủ động không chạy do điều kiện hoặc annotation | Không tính là pass; kiểm tra lý do và policy |
| NOT_RUN | Test nằm trong scope nhưng chưa được thực thi | Là coverage gap; chặn nếu test bắt buộc |
| BLOCKED | Không thể chạy do dependency, quyền, môi trường hoặc prerequisite | Gate cần chờ, retry có kiểm soát hoặc block |
| INCONCLUSIVE | Có chạy nhưng bằng chứng không đủ để kết luận | Không được diễn giải thành pass |
| FLAKY | Kết quả không ổn định giữa các attempt hoặc lần chạy | Giữ lịch sử; áp dụng policy theo risk |
| CANCELLED | Run bị hủy trước khi hoàn tất | Không phải pass; xác định lý do hủy |
| QUARANTINED | Test được đặt ngoài blocking suite theo quy trình quản lý; đây là disposition của test, không phải kết quả attempt | Vẫn giữ execution status và coverage debt riêng; áp dụng waiver/mitigation đã duyệt |

Quarantine là trạng thái quản trị của test hoặc test group, không thay thế kết quả từng lần chạy. Một test quarantined vẫn có thể có attempt FAILED, PASSED hoặc ERROR; gate cần giữ các kết quả đó cùng ticket, owner và thời hạn xử lý.

Một số framework chỉ trả SUCCESS, FAILURE, ABORTED, UNSTABLE hoặc SKIPPED. Adapter của pipeline nên ánh xạ các giá trị đó sang taxonomy nội bộ và giữ raw status để truy vết.

Không gộp SKIPPED, NOT_RUN, BLOCKED và INCONCLUSIVE thành PASSED. Chúng thể hiện những lý do khác nhau khiến nhóm chưa có bằng chứng xác nhận hành vi.

## 4. Định nghĩa verdict của quality gate

Một bộ verdict đơn giản có thể gồm:

| Verdict | Ý nghĩa | Hành động |
|---|---|---|
| PASS | Tất cả điều kiện bắt buộc đạt, evidence hợp lệ và residual risk nằm trong ngưỡng | Cho phép stage tiếp tục |
| WARN | Có vấn đề không chặn theo policy nhưng cần người nhận biết | Tiếp tục có ghi nhận/cảnh báo |
| BLOCK | Có điều kiện bắt buộc không đạt hoặc rủi ro vượt ngưỡng | Dừng stage/release |
| INCONCLUSIVE | Thiếu bằng chứng đáng tin để quyết định | Chờ chạy lại, khôi phục môi trường hoặc đánh giá |
| WAIVED | Một điều kiện được miễn có phê duyệt, phạm vi và thời hạn rõ | Tiếp tục theo waiver policy |

WAIVED không có nghĩa điều kiện đã pass. Nó cho biết người có thẩm quyền chấp nhận một ngoại lệ có kiểm soát. Báo cáo cuối vẫn cần giữ verdict gốc, waiver ID, lý do, owner và thời điểm hết hạn.

Nếu hệ thống chỉ hỗ trợ pass/fail, có thể ánh xạ BLOCK thành fail và WARN thành pass-with-warning, nhưng vẫn nên lưu verdict chi tiết trong report metadata.

## 5. Đầu vào của một quality gate

Gate nên đánh giá một snapshot đầu vào có thể truy vết:

| Nhóm | Ví dụ dữ liệu | Câu hỏi |
|---|---|---|
| Source identity | Commit SHA, branch/tag, PR ID | Đang đánh giá đúng thay đổi nào? |
| Build identity | Build ID, image digest, artifact checksum | Artifact nào sẽ được promote? |
| Test scope | Test IDs, suites, required labels | Những test nào bắt buộc phải chạy? |
| Execution state | Pass/fail/error/skip/blocked/flaky | Kết quả thực tế là gì? |
| Coverage | Requirement, changed component, risk area | Có bỏ sót phần quan trọng không? |
| Environment | Runner, OS, service version, config | Run có dùng môi trường hợp lệ không? |
| Isolation | Namespace, tenant, database/schema, resource IDs | Test có bị nhiễm chéo không? |
| Evidence | Report, trace, log, screenshot, manifest | Có đủ bằng chứng để xác minh không? |
| Risk | Impact, likelihood, exposure, detectability | Hậu quả nếu lỗi lọt qua là gì? |
| Policy | Gate version, thresholds, required approvals | Quy tắc nào đã tạo ra verdict? |

Gate phải dùng dữ liệu gắn với cùng commit/build hoặc chứng minh được artifact đã kiểm tra chính là artifact được phát hành. Không kết hợp pass result từ một commit với release artifact của commit khác mà không có cơ chế provenance hợp lệ.

## 6. Đánh giá rủi ro để chọn ngưỡng gate

Rủi ro không chỉ là số lượng test fail. Nó phụ thuộc khả năng xảy ra lỗi và hậu quả khi lỗi xuất hiện:

- **Impact:** mức ảnh hưởng tới người dùng, dữ liệu, hoạt động kinh doanh hoặc hệ thống.
- **Likelihood:** khả năng thay đổi gây lỗi dựa trên độ phức tạp, lịch sử và loại thay đổi.
- **Exposure:** số người dùng, tenant, transaction hoặc thành phần bị ảnh hưởng.
- **Detectability:** khả năng phát hiện lỗi trước khi gây hậu quả.
- **Change scope:** phạm vi code, schema, config, dependency và service bị tác động.
- **Reversibility:** khả năng rollback hoặc khôi phục dữ liệu.
- **Security/privacy/regulatory:** mức nhạy cảm và nghĩa vụ tuân thủ.
- **Operational criticality:** mức quan trọng của luồng hoặc service.

Có thể dùng thang định tính Low, Medium, High, Critical, hoặc thang điểm có hướng dẫn. Không có một công thức duy nhất phù hợp cho mọi tổ chức.

Một cách ước lượng đơn giản là:

\[
Risk\ score = Impact \times Likelihood
\]

Trong đó mỗi yếu tố có thể được chấm từ 1 đến 5 theo rubric đã định nghĩa. Điểm này hỗ trợ phân nhóm và ưu tiên, không phải xác suất toán học chính xác. Với dữ liệu nhạy cảm, an toàn, thanh toán hoặc tính toàn vẹn dữ liệu, có thể cần hard-stop rule bất kể điểm tổng.

Đánh giá cả **inherent risk** trước kiểm soát và **residual risk** sau khi có test, review, monitoring, rollback hoặc biện pháp giảm thiểu. Gate quyết định dựa trên residual risk cùng các điều kiện bắt buộc.

## 7. Ví dụ ma trận mức rủi ro

Ma trận minh họa dưới đây giúp thống nhất cách phân nhóm:

| Impact / Likelihood | 1 - Hiếm | 2 - Thấp | 3 - Có thể | 4 - Cao | 5 - Rất cao |
|---|---:|---:|---:|---:|---:|
| 5 - Critical | 5 | 10 | 15 | 20 | 25 |
| 4 - Major | 4 | 8 | 12 | 16 | 20 |
| 3 - Moderate | 3 | 6 | 9 | 12 | 15 |
| 2 - Minor | 2 | 4 | 6 | 8 | 10 |
| 1 - Negligible | 1 | 2 | 3 | 4 | 5 |

Ví dụ phân nhóm nội bộ có thể là 1–4 thấp, 5–9 trung bình, 10–16 cao và 17–25 nghiêm trọng. Đây chỉ là ví dụ; tổ chức phải định nghĩa tiêu chí Impact/Likelihood, ngưỡng và người phê duyệt.

Không dùng phép nhân để làm mất các trường hợp đặc biệt. Một lỗi có likelihood thấp nhưng có thể làm lộ dữ liệu hoặc gây mất dữ liệu không thể phục hồi có thể vẫn cần hard block.

## 8. Phân loại thay đổi theo rủi ro

Một change risk profile có thể gồm:

| Mức | Ví dụ thay đổi | Kiểm soát thường cần |
|---|---|---|
| Low | Sửa nội dung tĩnh, thay đổi không ảnh hưởng logic | Lint, unit/smoke phù hợp, review |
| Medium | Thay đổi một service hoặc business rule giới hạn | Unit, component, contract và regression liên quan |
| High | Thay đổi auth, payment, data model, concurrency hoặc API dùng chung | Regression rộng, integration, security/performance theo phạm vi, approval |
| Critical | Migration dữ liệu lớn, cryptography, quyền truy cập nhạy cảm hoặc luồng không thể rollback dễ dàng | Hard gates, kiểm tra chuyên sâu, rollout có kiểm soát và phê duyệt risk owner |

Mức rủi ro không nên được gán chỉ từ số file thay đổi. Một dòng code trong authorization policy có thể có rủi ro cao hơn hàng trăm dòng tài liệu. Xem xét domain, dependency graph, data sensitivity và blast radius.

## 9. Hard gate và soft gate

**Hard gate** là điều kiện bắt buộc; không đạt thì không tiếp tục. Ví dụ:

- Test bảo vệ luồng thanh toán hoặc quyền truy cập bị fail.
- Có critical security finding chưa xử lý.
- Migration hoặc data integrity check không đạt.
- Required test chưa chạy.
- Artifact không đúng commit hoặc checksum.
- Môi trường bị nhiễm chéo khiến kết quả không đáng tin.
- Không có approval bắt buộc cho production.

**Soft gate** là điều kiện tạo cảnh báo hoặc yêu cầu theo dõi nhưng không tự động chặn theo policy. Ví dụ:

- Coverage giảm nhẹ nhưng vẫn trên ngưỡng đã phê duyệt.
- Một warning không ảnh hưởng luồng quan trọng.
- Test không critical bị flaky nhưng đã có mitigation được duyệt và thời hạn xử lý.
- Performance metric có biến động nhỏ trong dải cho phép.

Không biến mọi metric thành hard gate. Quá nhiều hard gate không có phân cấp sẽ tạo tiếng ồn, khuyến khích bypass và làm mất ý nghĩa của cảnh báo nghiêm trọng.

## 10. Quy tắc ưu tiên khi tổng hợp kết quả

Không nên chỉ lấy phần trăm pass rồi kết luận. Một quy tắc tổng hợp an toàn thường theo thứ tự:

1. Kiểm tra tính hợp lệ của build, test run và evidence.
2. Kiểm tra test bắt buộc có thực sự được chạy không.
3. Kiểm tra hard-stop condition như security/data integrity/critical behavior.
4. Kiểm tra các test fail/error theo risk tier.
5. Kiểm tra blocked, inconclusive, skipped và flaky.
6. Kiểm tra coverage của change impact và required scenarios.
7. Đánh giá residual risk và waiver/approval hợp lệ.
8. Tạo verdict cùng reason code.

Nếu bất kỳ hard gate nào fail, không để tỷ lệ pass cao của test khác ghi đè kết quả đó. Nếu thiếu test bắt buộc hoặc run không hợp lệ, verdict không thể là PASS.

## 11. Gate dựa trên trạng thái thực thi

Một policy mẫu:

| Execution state | Test rủi ro thấp | Test rủi ro cao/critical |
|---|---|---|
| PASSED | Có thể đạt | Có thể đạt nếu evidence và environment hợp lệ |
| FAILED | Warning hoặc block theo policy | Block |
| ERROR | Inconclusive hoặc block nếu test required | Block/inconclusive; không cho release |
| TIMED_OUT | Phân loại product vs infrastructure | Block nếu thuộc critical behavior hoặc không xác định |
| SKIPPED | Chỉ chấp nhận nếu policy cho phép và có lý do | Block nếu là required test |
| NOT_RUN | Coverage gap; block nếu scope yêu cầu | Block |
| BLOCKED | Chờ/khôi phục/retry có giới hạn | Block hoặc giữ stage chờ |
| INCONCLUSIVE | Không tính pass; đánh giá thêm | Block cho tới khi có bằng chứng |
| FLAKY | Warning/quarantine có kiểm soát | Thường block hoặc yêu cầu risk owner chấp nhận rõ |
| CANCELLED | Không có kết quả hoàn chỉnh | Block nếu stage bắt buộc hoàn tất |

Đây là khung tham khảo. Policy phải nêu test nào bắt buộc, điều kiện nào được phép waiver và ai có quyền quyết định. Không cho một test tự chuyển thành non-blocking chỉ vì nó thường fail.

## 12. Test pass nhưng run không hợp lệ

Một test có thể pass nhưng bằng chứng không đủ tin cậy. Ví dụ:

- Test chạy trên commit khác commit phát hành.
- Test dùng fixture cũ hoặc dữ liệu không đúng version.
- Hai worker cùng sửa một account hoặc record.
- Test dùng shared queue và nhận message từ test khác.
- Browser/runner được reuse nhưng session cũ chưa được cleanup.
- Artifact bị thiếu hoặc report không khớp attempt.
- Test chạy với feature flag khác production.
- Test bị skip một assertion quan trọng nhưng framework vẫn trả pass.

Gate nên kiểm tra run validity riêng với test outcome. Nếu isolation hoặc provenance không đảm bảo, chuyển kết quả thành INCONCLUSIVE/INVALID_RUN theo taxonomy của tổ chức, rồi chạy lại trong môi trường hợp lệ.

Không dùng kết quả pass của một run bị nhiễm chéo để chứng minh quality gate đạt. Cũng không tự động gán product defect khi nguyên nhân là test environment không cô lập.

## 13. Vai trò của test isolation trong quality gate

Isolation làm cho mỗi test có thể chạy mà không bị ảnh hưởng bởi trạng thái hoặc tài nguyên của test khác. Khi thiếu isolation, kết quả pass/fail có thể phụ thuộc thứ tự, worker hoặc timing.

Những tài nguyên thường cần cô lập:

- Test data, account, tenant và record namespace.
- Database schema, transaction hoặc database instance.
- Queue, topic, consumer group và message key.
- File path, object storage bucket/prefix.
- Port, process, container và network endpoint.
- Cache key, session và browser profile.
- Clock, random seed và feature flag.
- External sandbox account hoặc quota.

Gate có thể yêu cầu isolation manifest hoặc kiểm tra uniqueness của namespace/resource ID. Nếu phát hiện hai test dùng chung tài nguyên mutable ngoài policy, run có thể bị coi là invalid.

## 14. Phát hiện nhiễm chéo và race condition

Các dấu hiệu:

- Test pass khi chạy riêng nhưng fail khi chạy parallel.
- Kết quả phụ thuộc thứ tự suite.
- Một test nhìn thấy record do test khác tạo.
- Queue consumer xử lý nhầm message.
- Cleanup của worker này xóa dữ liệu worker khác.
- Test dùng cùng account và ghi đè trạng thái.
- Shared cache làm test đọc giá trị cũ hoặc dữ liệu của tenant khác.

Biện pháp:

1. Gắn worker/run/test ID vào tên resource.
2. Dùng namespace riêng cho mỗi test hoặc worker.
3. Dùng fixture factory tạo dữ liệu độc lập.
4. Cleanup theo ownership và kiểm tra resource trước khi xóa.
5. Tránh dùng global mutable state.
6. Kiểm tra parallel run và single-test run.
7. Thu log resource access và correlation ID.

Gate nên coi failure có dấu hiệu contamination là cần điều tra. Không tăng retry hoặc chuyển test sang quarantine mà không xử lý nguyên nhân isolation.

## 15. Chọn test scope theo change impact và risk

Chạy toàn bộ test suite cho mọi thay đổi có thể tốn thời gian; chạy quá ít test lại bỏ sót rủi ro. Chọn scope dựa trên:

- File/module/service thay đổi.
- Dependency graph và caller/callee.
- Requirement/AC liên quan.
- Data model, schema và migration.
- Security boundary và permission.
- Public API/event contract.
- Luồng người dùng quan trọng.
- Lịch sử defect/flaky trong vùng code.
- Mức độ rollback và khả năng phát hiện sau deploy.

Một bộ test selection có thể gồm:

1. Unit/component tests cho vùng code thay đổi.
2. Contract tests cho interface liên quan.
3. Integration tests cho dependency và persistence.
4. Regression tests cho requirement bị ảnh hưởng.
5. End-to-end smoke cho luồng trọng yếu.
6. Security/performance/accessibility tests theo risk.

Nếu impact analysis không đầy đủ hoặc dependency không rõ, mở rộng test scope hoặc yêu cầu review thay vì giảm scope một cách mặc định.

## 16. Quality gate theo từng giai đoạn CI/CD

Không phải mọi stage cần cùng một bộ test hoặc ngưỡng:

| Stage | Mục tiêu | Ví dụ gate |
|---|---|---|
| Pull request | Phản hồi nhanh và ngăn lỗi rõ ràng | Lint, unit, type check, secret/static scan, required tests |
| Merge/protected branch | Xác nhận tích hợp | Component, contract, regression chọn theo impact |
| Nightly/scheduled | Phát hiện vấn đề rộng và drift | Full regression, compatibility, extended integration |
| Release candidate | Đánh giá mức sẵn sàng phát hành | Full required regression, migration, security, performance, accessibility theo risk |
| Deployment | Kiểm soát rollout | Artifact provenance, approval, smoke, health check |
| Post-deploy/canary | Phát hiện tác động thực tế | Error rate, latency, business metrics, rollback trigger |

PR gate ưu tiên tốc độ và tín hiệu gần với thay đổi. Release gate có thể cần bộ test rộng và kiểm tra môi trường gần production. Post-deploy gate cần metric và hành vi thực tế vì test trước deploy không thể bao phủ mọi điều kiện production.

## 17. Đặt ngưỡng pass rate có ý nghĩa

Pass rate có thể hữu ích để theo dõi xu hướng, nhưng không nên là tiêu chí duy nhất. Ví dụ 99% test pass vẫn có thể che một test duy nhất bảo vệ quyền truy cập dữ liệu bị fail.

Nếu dùng pass rate, cần định nghĩa:

- Mẫu số gồm những test nào?
- Skipped, blocked, quarantined và flaky được tính ra sao?
- Test nào là required và hard block?
- Có minimum test count không?
- Có phân nhóm theo risk tier không?
- Dùng kết quả attempt đầu hay final attempt?
- Khoảng thời gian/commit nào được tính?

Nên dùng pass rate như một điều kiện bổ sung sau khi kiểm tra hard gate. Tách tỷ lệ theo risk tier và test type để metric phản ánh chất lượng thực tế.

Ví dụ policy có thể yêu cầu 100% critical tests pass, tất cả required tests đã chạy, và non-critical regression pass rate không thấp hơn ngưỡng đã phê duyệt. Ngưỡng cụ thể cần dựa trên baseline và risk appetite của tổ chức.

## 18. Quản lý flaky test trong gate

Flaky test có thể pass ở attempt sau nhưng vẫn cho thấy một rủi ro về test hoặc sản phẩm. Gate cần giữ trạng thái unstable thay vì chỉ lấy lần pass cuối.

Một policy flaky test nên quy định:

- Test nào được phép retry và tối đa bao nhiêu attempt.
- Attempt đầu fail có được tính vào final outcome không.
- Critical test flaky có chặn release không.
- Điều kiện đưa test vào quarantine.
- Owner và thời hạn khắc phục.
- Test thay thế hoặc compensating control.
- Điều kiện bỏ quarantine và đưa lại vào blocking suite.

Không cho phép quarantine vô thời hạn. Một test critical không nên bị loại khỏi gate nếu không có biện pháp thay thế được risk owner phê duyệt.

Gate có thể trả WARN cho một flaky test rủi ro thấp theo policy, nhưng phải hiển thị lịch sử attempt và ticket theo dõi. Với hành vi bảo mật, dữ liệu hoặc thanh toán, intermittent failure có thể là tín hiệu rủi ro thật và cần block.

## 19. Gate cho test bị skip, blocked hoặc chưa chạy

Mỗi test bắt buộc nên có trạng thái giải thích:

- SKIPPED_BY_DESIGN: bỏ qua theo điều kiện được định nghĩa.
- BLOCKED_DEPENDENCY: dependency chưa sẵn sàng.
- BLOCKED_ENVIRONMENT: môi trường hoặc runner không hợp lệ.
- NOT_SELECTED: không nằm trong scope được chọn.
- NOT_RUN_BUDGET: chưa chạy do giới hạn thời gian/tài nguyên.
- CANCELLED: bị hủy.

Gate cần so sánh danh sách required tests với danh sách test thực tế đã hoàn thành. Nếu test bị skip vì assumption sai hoặc do annotation vô tình, phải phát hiện qua policy/coverage check.

Không cho phép SKIPPED trở thành pass bằng cách tính nó ra khỏi mẫu số nếu test đó được đánh dấu required. Nếu test không bắt buộc cho stage hiện tại, ghi rõ lý do không nằm trong scope.

## 20. Điều kiện hợp lệ của bằng chứng

Trước khi gate chấp nhận test result, cần xác minh:

- Test report tồn tại và parse được.
- Run ID, commit SHA, build ID và attempt khớp.
- Test list thực tế khớp với scope yêu cầu.
- Timestamp và environment metadata có thể truy vết.
- Artifact cần thiết đã upload thành công.
- Evidence không bị ghi đè giữa worker/attempt.
- Log/trace/screenshot có redaction phù hợp.
- Isolation namespace và cleanup state được ghi nhận.
- Không có dấu hiệu report bị cắt hoặc mất dữ liệu.

Nếu một required artifact bị thiếu, policy có thể trả INCONCLUSIVE hoặc BLOCK. Không coi test pass là đủ nếu requirement yêu cầu evidence cụ thể, ví dụ screenshot/accessibility snapshot hoặc migration verification.

## 21. Gate cho coverage và traceability

Coverage không chỉ là code coverage. Tùy stage, gate có thể kiểm tra:

- Requirement/acceptance criteria coverage.
- Changed-code coverage.
- Branch/condition coverage.
- API/contract coverage.
- Risk scenario coverage.
- Platform/browser/device coverage.
- Security control coverage.
- Data migration coverage.

Một coverage percentage cao vẫn có thể bỏ sót scenario quan trọng. Kết hợp metric với danh sách required scenarios và traceability từ change tới test.

Ví dụ: thay đổi authorization policy cần có test cho allow, deny, tenant boundary và privilege escalation. Code coverage đạt ngưỡng nhưng thiếu tenant isolation test thì gate vẫn chưa đủ điều kiện.

## 22. Gate cho security, privacy và data integrity

Một số finding cần hard-stop:

- Critical vulnerability hoặc secret leak chưa được xử lý.
- Authorization bypass hoặc tenant data exposure.
- Migration làm mất hoặc nhân đôi dữ liệu.
- Transaction invariant bị vi phạm.
- Audit/security event bắt buộc không được tạo.
- Credential hoặc artifact provenance không xác minh được.

Ngưỡng cụ thể phải dựa trên security policy, data classification và risk owner. Không dùng điểm trung bình để bù cho một lỗi có hậu quả nghiêm trọng.

Với finding chưa được xác nhận, gate có thể cần trạng thái inconclusive hoặc yêu cầu security review. Không tự động bỏ qua finding chỉ vì scanner có thể false positive; cần triage và lưu rationale.

## 23. Gate cho performance và reliability

Performance gate cần xác định workload và cách đo:

- Request mix và concurrency.
- Dataset size và cache state.
- Warm-up và measurement window.
- p50/p95/p99 latency.
- Throughput và error rate.
- CPU/memory/connection pool.
- Baseline và mức regression cho phép.

Reliability gate có thể kiểm tra:

- Retry và backoff behavior.
- Idempotency.
- Recovery sau dependency failure.
- Queue backlog và processing lag.
- Circuit breaker/fallback.
- Graceful shutdown và restart.
- Data consistency sau recovery.

Không so sánh hai performance run nếu workload, runner size hoặc data volume khác đáng kể. Gate cần xác minh measurement validity trước khi áp dụng threshold.

## 24. Gate cho migration và thay đổi dữ liệu

Migration thường có rủi ro cao vì ảnh hưởng dữ liệu lâu dài và có thể khó rollback. Gate nên yêu cầu:

- Migration script/version đã được review.
- Backup/restore hoặc recovery strategy đã được xác minh.
- Schema compatibility với phiên bản service đang chạy.
- Test trên dataset đại diện và volume phù hợp.
- Row count, checksum hoặc invariant trước/sau.
- Lock duration và downtime impact nếu liên quan.
- Backward/forward compatibility trong rollout nhiều bước.
- Kế hoạch rollback/roll-forward được phê duyệt.

Nếu migration test bị blocked hoặc dữ liệu sau migration chưa được kiểm tra, gate không nên trả PASS cho release có migration bắt buộc. Một unit test của migration function không thay thế verification trên database phù hợp.

## 25. Gate cho deployment và canary

Sau khi artifact đã qua pre-deploy gate, deployment gate cần xác minh đúng artifact và môi trường:

- Artifact digest đúng với build đã kiểm tra.
- Deployment target và configuration đúng.
- Environment approval đã hoàn tất.
- Health check và smoke test đạt.
- Error rate/latency/business metric nằm trong ngưỡng.
- Canary sample đủ để đánh giá theo policy.
- Rollback trigger và người trực vận hành đã sẵn sàng.

Canary gate nên đánh giá theo cửa sổ thời gian và số lượng request tối thiểu. Một vài request thành công ngay sau deploy chưa đủ chứng minh ổn định. Nếu telemetry thiếu hoặc traffic chưa đủ, verdict có thể là INCONCLUSIVE và giữ rollout ở trạng thái chờ.

## 26. Định nghĩa quality gate dưới dạng policy

Một policy nên có:

- Gate ID và version.
- Stage áp dụng.
- Change/risk scope.
- Required test groups.
- Hard-stop conditions.
- Threshold và aggregation rules.
- Xử lý từng execution status.
- Evidence requirements.
- Waiver/approval policy.
- Owner và effective date.
- Reason code cho từng verdict.

Ví dụ policy YAML:

~~~yaml
gate:
  id: release-candidate-quality
  version: 3
  stage: release_candidate
  owner: quality-engineering

scope:
  required_groups:
    - critical-regression
    - api-contract
    - migration-validation
  require_same_commit: true
  require_valid_isolation_manifest: true
  require_evidence_upload: true

rules:
  hard_block:
    - critical_test_failed
    - required_test_not_run
    - invalid_or_contaminated_environment
    - critical_security_finding
    - data_integrity_check_failed
  inconclusive:
    - required_test_blocked
    - required_evidence_missing
    - run_commit_mismatch
  flaky:
    critical: block
    high: block
    medium: warn_with_owner_and_expiry
    low: warn

waiver:
  require_risk_owner: true
  require_reason: true
  require_expiry: true
  require_compensating_control: true
~~~

Đây là schema minh họa, không phải cú pháp native của một CI provider. Tên rule, enum, owner và threshold phải được chuẩn hóa trong hệ thống thực tế. Không dùng YAML này trực tiếp nếu evaluator chưa hỗ trợ schema tương ứng.

## 27. Ví dụ logic đánh giá gate

Pseudocode:

~~~text
function evaluateGate(run, policy, risk):
    if run.commit != run.releaseArtifact.commit:
        return INCONCLUSIVE("RUN_ARTIFACT_MISMATCH")

    if not run.isolationManifest.valid:
        return BLOCK("INVALID_TEST_ISOLATION")

    if not run.requiredEvidence.complete:
        return INCONCLUSIVE("REQUIRED_EVIDENCE_MISSING")

    if run.hasCriticalSecurityFinding:
        return BLOCK("CRITICAL_SECURITY_FINDING")

    if run.hasDataIntegrityFailure:
        return BLOCK("DATA_INTEGRITY_FAILURE")

    if run.requiredTestsNotRun:
        return BLOCK("REQUIRED_TEST_NOT_RUN")

    if run.requiredCriticalTestsFailed:
        return BLOCK("CRITICAL_TEST_FAILED")

    if run.requiredTestsBlocked:
        return INCONCLUSIVE("REQUIRED_TEST_BLOCKED")

    if run.hasRiskRelevantFlakyTests:
        return applyFlakyPolicy(run, policy, risk)

    if risk.residualRisk > policy.maxResidualRisk:
        return BLOCK("RESIDUAL_RISK_TOO_HIGH")

    return PASS("ALL_REQUIRED_CONDITIONS_MET")
~~~

Thứ tự đánh giá có chủ đích: xác minh run và evidence trước khi tin kết quả; kiểm tra hard stop trước metric tổng hợp; sau đó mới xem xét residual risk. Trong implementation thật, cần xác định precedence khi nhiều reason cùng xuất hiện và lưu toàn bộ reason code, không chỉ reason đầu tiên.

## 28. Fail-open và fail-closed

Gate cần quy định hành vi khi không thể đánh giá:

- **Fail-closed:** không cho tiếp tục nếu thiếu tín hiệu bắt buộc hoặc hệ thống kiểm tra không đáng tin.
- **Fail-open:** cho tiếp tục khi gate service không sẵn sàng hoặc không có dữ liệu, thường chỉ phù hợp với một số kiểm tra advisory đã được phê duyệt.

Với production, security, data integrity hoặc migration gate, fail-closed thường phù hợp hơn. Với một cảnh báo chất lượng không critical, policy có thể cho phép tiếp tục kèm cảnh báo.

Không đồng nhất fail-closed với việc gán product test là FAILED. Nếu runner hoặc gate service mất kết nối, kết quả có thể là BLOCKED/INCONCLUSIVE; nguyên nhân cần được phân loại đúng để không tạo defect sản phẩm sai.

Nếu có emergency override, cần người có thẩm quyền, lý do, scope, thời hạn, compensating control và audit trail. Không dùng một biến môi trường bypass không được quản lý để vô hiệu hóa gate.

## 29. Waiver và exception có kiểm soát

Waiver là chấp nhận tạm thời một điều kiện chưa đạt. Một waiver hợp lệ nên ghi:

- Gate/test/rule được miễn.
- Release, commit hoặc environment áp dụng.
- Lý do và bằng chứng.
- Residual risk và tác động.
- Risk owner phê duyệt.
- Compensating control.
- Expiry date hoặc điều kiện hết hiệu lực.
- Kế hoạch xử lý và ticket theo dõi.

Waiver không được áp dụng rộng hơn phạm vi đã duyệt. Một waiver cho staging không tự động áp dụng production; một waiver cho test không critical không được dùng cho security gate.

Không để waiver không có ngày hết hạn hoặc không có owner. Khi release mới được tạo, gate phải kiểm tra waiver còn hiệu lực và có áp dụng đúng artifact/commit không.

## 30. Manual approval trong quality gate

Manual approval phù hợp khi cần chấp nhận residual risk hoặc xác nhận một điều kiện không thể tự động đo đầy đủ. Người phê duyệt cần thấy:

- Gate verdict và reason codes.
- Required test status và coverage.
- Failure/waiver list.
- Risk assessment.
- Evidence links.
- Deployment/rollback plan.
- Thời hạn và phạm vi approval.

Approval không biến test fail thành pass. Nó ghi nhận người có thẩm quyền cho phép tiếp tục dù còn một rủi ro cụ thể. Tách người tạo thay đổi, người review và người chấp nhận risk khi policy yêu cầu separation of duties.

## 31. Gate decision cần giải thích được

Một kết quả gate nên có cấu trúc:

~~~yaml
decision:
  gate_id: release-candidate-quality
  gate_version: 3
  verdict: BLOCK
  evaluated_at: "2026-12-11T05:00:00Z"
  source:
    commit: a1b2c3d4
    build_id: build-8421
    artifact_digest: sha256:example
  reasons:
    - code: CRITICAL_TEST_FAILED
      test_id: payment.authorization.denies_other_tenant
      risk: critical
    - code: REQUIRED_EVIDENCE_MISSING
      test_id: migration.verify_data_integrity
  summary: Required critical behavior failed and migration evidence is incomplete.
  policy_owner: quality-engineering
~~~

Ví dụ chỉ minh họa cấu trúc. Giá trị example không phải digest thật. Report thực cần liên kết test result, evidence manifest, risk record và policy revision. Không chỉ lưu verdict BLOCK mà bỏ lý do; người nhận phải biết điều kiện nào cần giải quyết để chạy lại.

## 32. Quản lý gate khi test được chạy song song

Parallel execution có thể rút ngắn pipeline nhưng làm phức tạp việc tổng hợp:

- Mỗi shard cần run/shard/attempt ID.
- Gate phải chờ tất cả shard bắt buộc hoàn tất hoặc timeout theo policy.
- Không coi shard bị mất kết nối là pass.
- Test được retry phải giữ kết quả attempt đầu.
- Resource namespace cần tách theo shard/worker.
- Aggregator phải phát hiện report trùng hoặc thiếu.
- Evidence phải liên kết với đúng shard và attempt.

Nếu một shard chưa gửi report, verdict không thể là PASS chỉ vì các shard khác đều xanh. Phân biệt shard không có test do selection policy với shard mất report ngoài ý muốn.

Với test suite phân tán, cần xác định test nào có thể chạy song song và test nào phụ thuộc thứ tự hoặc shared fixture. Isolation policy là đầu vào của gate, không chỉ là chi tiết runner.

## 33. Gate khi môi trường hoặc dependency gặp lỗi

Infrastructure failure cần được phân loại trước khi quyết định:

| Sự cố | Tác động tới kết quả | Hành động gate |
|---|---|---|
| Runner bị terminate | Test chưa hoàn tất | Block/inconclusive; chạy lại trên runner hợp lệ |
| Database test không sẵn sàng | Required integration test không chạy | Block/inconclusive |
| External sandbox trả 503 | Chưa biết product behavior hay dependency issue | Thu trace, phân loại và retry có giới hạn |
| Shared namespace bị nhiễm | Kết quả có thể sai | Invalidate run, sửa isolation rồi chạy lại |
| Artifact upload thất bại | Thiếu evidence bắt buộc | Inconclusive/block theo policy |
| Test report parse lỗi | Không xác định được execution status | Block/inconclusive |
| Clock drift lớn | Timing assertion có thể không đáng tin | Invalidate timing result hoặc chạy lại |

Không gán product failure khi môi trường không đáp ứng prerequisite. Cũng không cho release đi qua chỉ vì failure có vẻ là infrastructure nếu test critical chưa có kết quả hợp lệ.

## 34. Gate sau khi test được retry

Retry policy phải được công khai:

- Số lần retry tối đa.
- Lý do được phép retry.
- Có reset data/resource giữa attempt không.
- Attempt đầu có còn được lưu không.
- Điều kiện xác định FLAKY.
- Risk tier nào không cho phép retry để pass gate.
- Người có quyền chấp nhận unstable result.

Ví dụ:

| Lịch sử attempt | Execution summary | Gate xử lý có thể áp dụng |
|---|---|---|
| Pass ngay lần đầu | PASSED | Xét các điều kiện khác |
| Fail rồi pass, test low risk | FLAKY | Warn nếu policy cho phép |
| Fail rồi pass, test critical | FLAKY | Block hoặc yêu cầu risk owner review |
| Tất cả attempt fail cùng symptom | FAILED | Block nếu required |
| Attempt bị block do environment | BLOCKED | Inconclusive; khôi phục môi trường |
| Retry chạy trên data bị nhiễm | INVALID_RUN | Không dùng kết quả để quyết định |

Không chỉ lấy exit code cuối cùng. Gate cần xem toàn bộ attempt history và reason của retry.

## 35. Gate cho quarantine

Quarantine có thể giúp một test flaky không làm dừng mọi pipeline, nhưng tạo ra coverage debt. Mỗi test quarantined cần:

- Defect/ticket liên quan.
- Owner cụ thể.
- Risk tier và lý do.
- Ngày bắt đầu và expiry.
- Test hoặc control thay thế.
- Phạm vi pipeline được miễn.
- Kế hoạch khôi phục vào blocking suite.

Gate phải cảnh báo khi quarantine hết hạn hoặc vượt số lượng được cho phép. Không dùng quarantine để giấu test fail lâu dài, đặc biệt với test bảo vệ security, privacy, data integrity hoặc business-critical flow.

## 36. Gate theo risk tier và test portfolio

Một cách tổ chức:

| Risk tier | Test bắt buộc | Hành động khi fail | Bằng chứng |
|---|---|---|---|
| Critical | Critical path, security/data integrity, required contract | Hard block | Full report, trace/log, owner review |
| High | Regression và integration của vùng thay đổi | Block theo policy; waiver hạn chế | Test report, environment và impact map |
| Medium | Component, API, UI và compatibility liên quan | Block nếu acceptance fail; warning cho metric phụ | Report và evidence cần thiết |
| Low | Smoke, lint hoặc kiểm tra hỗ trợ | Warning/soft gate nếu policy cho phép | Summary và ticket khi cần |

Không gán risk tier cho cả suite rồi áp cùng một hành động cho mọi test. Trong một suite có thể có test critical và test low risk; gate cần giữ classification ở cấp test/scenario hoặc nhóm có ý nghĩa.

## 37. Ví dụ: PR thay đổi validation trong một form

Thay đổi chỉ tác động tới form nhập thông tin:

- Unit test cho validation rule.
- Component test cho error state.
- Accessibility test cho label, error association và keyboard focus.
- Regression test cho form submit hợp lệ.
- Security check nếu input được đưa vào query hoặc log.

Nếu unit test pass nhưng accessibility test required bị NOT_RUN, gate không nên trả PASS cho PR nếu policy yêu cầu kiểm tra đó. Nếu test accessibility bị block vì runner không hỗ trợ browser/AT, trả INCONCLUSIVE và yêu cầu chạy trên môi trường phù hợp.

## 38. Ví dụ: release thay đổi authorization và tenant isolation

Thay đổi authorization có impact lớn vì có thể làm lộ dữ liệu:

- Required allow/deny tests theo role.
- Cross-tenant isolation tests.
- API contract và negative tests.
- Regression cho luồng người dùng hợp lệ.
- Security scan và review policy.
- Evidence có request ID, principal/tenant alias và response đã redact.

Một test critical cross-tenant fail phải hard block dù 99.9% test khác pass. Nếu test bị quarantine, cần risk owner và compensating control được phê duyệt; không tự động bỏ qua do test flaky.

## 39. Ví dụ: migration thay đổi schema và dữ liệu

Release có migration cần gate riêng:

- Migration chạy thành công trên snapshot dữ liệu đại diện.
- Invariant và row count đạt.
- Old/new service version tương thích trong rollout.
- Rollback/roll-forward được thử theo kế hoạch.
- Lock/downtime nằm trong giới hạn đã duyệt.
- Evidence manifest và checksum được lưu.

Nếu integration test pass nhưng migration verification chưa chạy, gate release vẫn phải block hoặc inconclusive. Unit test cho migration code không chứng minh dữ liệu production-like được chuyển đổi đúng.

## 40. Ví dụ: performance gate có measurement không hợp lệ

Một benchmark báo latency tăng 40%, nhưng runner mới có CPU thấp hơn và workload khác baseline. Không nên kết luận ngay product regression.

Gate nên kiểm tra:

- Runner class và resource limits.
- Workload mix, concurrency và dataset.
- Warm-up và measurement window.
- Cache state và dependency version.
- p95/p99, throughput và error rate.
- Baseline tương ứng.

Nếu điều kiện đo không tương đương, kết quả là inconclusive cho performance comparison. Chạy lại trong điều kiện hợp lệ trước khi block do performance regression, trừ khi có tín hiệu độc lập cho thấy lỗi thực.

## 41. Ví dụ: canary gate sau deployment

Sau khi triển khai một phần traffic:

- Theo dõi error rate và latency theo service/version.
- So sánh canary với control/baseline cùng thời điểm.
- Theo dõi business metric như checkout completion hoặc payment success.
- Xác định sample size và time window tối thiểu.
- Dừng rollout hoặc rollback nếu hard threshold vượt.
- Giữ rollout ở trạng thái chờ nếu telemetry thiếu hoặc sample chưa đủ.

Không dùng một request thành công để kết luận canary ổn định. Cũng không tự động rollback chỉ vì một metric dao động ngắn nếu policy đã quy định smoothing/window và không có hard safety signal.

## 42. Theo dõi chất lượng của chính quality gate

Gate có thể quá nhạy hoặc quá lỏng. Theo dõi:

- False block rate: gate chặn nhưng sau điều tra không có product defect.
- Escaped defect rate: lỗi nghiêm trọng lọt qua gate.
- Inconclusive rate: tỷ lệ run thiếu bằng chứng hoặc môi trường.
- Flaky rate theo risk tier và test owner.
- Gate duration và thời gian chờ dependency.
- Waiver count, tuổi waiver và tỷ lệ waiver quá hạn.
- Required test coverage theo changed component.
- Tỷ lệ run invalid do isolation hoặc artifact issue.
- Tỷ lệ reopen/rollback sau release.

Không tối ưu gate chỉ để giảm pipeline duration hoặc số lần đỏ. Mục tiêu là quyết định đúng với độ trễ hợp lý. Nếu gate thường xuyên bị bypass, tìm nguyên nhân như test không ổn định, môi trường thiếu tài nguyên hoặc policy không phù hợp.

## 43. Quản lý thay đổi policy

Quality gate là policy kỹ thuật và nghiệp vụ, cần version hóa:

- Gate ID/version.
- Người sở hữu và approver.
- Ngày hiệu lực.
- Stage và repository/service áp dụng.
- Threshold và hard-stop rule.
- Mapping execution status.
- Waiver rule.
- Lịch sử thay đổi và rationale.

Khi sửa threshold, cần phân tích tác động tới pipeline hiện tại và release đang chạy. Không thay đổi ngưỡng giữa một run mà không ghi policy version. Một verdict phải cho biết chính xác policy revision đã được áp dụng.

Thử policy mới ở chế độ observe/report-only trước khi biến thành hard block nếu có thể. So sánh verdict dự kiến với kết quả thực tế, review false positive/negative và được owner phê duyệt trước khi áp dụng rộng.

## 44. Quy trình thiết kế quality gate

1. Xác định quyết định cần bảo vệ: merge, promote, deploy hay rollout.
2. Xác định scope thay đổi và các asset/luồng bị ảnh hưởng.
3. Đánh giá inherent risk và residual risk.
4. Chọn required tests và coverage theo impact analysis.
5. Chuẩn hóa execution status và điều kiện run hợp lệ.
6. Định nghĩa hard gate, soft gate và inconclusive conditions.
7. Định nghĩa threshold, aggregation và retry policy.
8. Định nghĩa evidence, isolation và provenance requirements.
9. Định nghĩa waiver, approval, owner và expiry.
10. Kiểm thử policy bằng các scenario pass/fail/blocked/flaky.
11. Triển khai, ghi policy version và monitor verdict.
12. Review định kỳ theo defect escape, false block và thay đổi risk.

Trước khi bật gate, thử các tình huống biên: test required bị skip, một shard mất report, critical test fail nhưng pass rate cao, run dùng commit khác, artifact thiếu, environment nhiễm chéo và waiver hết hạn. Nếu policy không xử lý rõ các tình huống này, gate chưa sẵn sàng.

## 45. Troubleshooting quality gate

| Triệu chứng | Nguyên nhân có thể | Hành động |
|---|---|---|
| Gate xanh dù test critical fail | Aggregator chỉ dùng pass rate hoặc final retry | Thêm hard-stop theo test ID/risk tier và giữ attempt history |
| Gate đỏ khi product không có lỗi | Infrastructure failure bị gán thành product failure | Tách ERROR/BLOCKED/INCONCLUSIVE và phân loại nguồn |
| Test pass nhưng kết quả không tái hiện | Shared state hoặc resource contamination | Kiểm tra isolation manifest và namespace |
| Gate chờ vô hạn | Required shard/job không kết thúc hoặc không có timeout | Đặt deadline, terminal state và reason code |
| Quá nhiều waiver | Policy quá chặt hoặc test suite không ổn định | Phân tích nguyên nhân, owner và expiry; sửa nguồn |
| Flaky test luôn được pass sau retry | Chỉ lấy final attempt | Tổng hợp toàn bộ attempt và áp policy theo risk |
| Coverage cao nhưng defect lọt qua | Thiếu risk scenario/requirement mapping | Bổ sung traceability và required scenario |
| Performance gate dao động | Measurement conditions không đồng nhất | Chuẩn hóa runner, workload, baseline và window |
| Release bị block do thiếu artifact | Upload/retention/permission lỗi | Sửa evidence pipeline và xác minh link |
| Gate khác nhau giữa các nhánh | Policy version/configuration không đồng nhất | Pin policy revision và audit config |
| Test bị skip nhưng không ai nhận ra | Skip không có reason hoặc bị loại khỏi mẫu số | Kiểm tra required test inventory và skip reason |
| Manual override không truy vết | Bypass ngoài workflow | Bắt buộc waiver record, owner, expiry và audit |

## 46. Những anti-pattern cần tránh

- **Chỉ gate theo pass percentage:** một critical failure có thể bị che bởi hàng nghìn test pass.
- **Coi skipped là passed:** tạo coverage giả.
- **Chỉ lấy lần retry cuối:** xóa dấu hiệu flaky.
- **Không kiểm tra commit/build identity:** dùng bằng chứng cho artifact khác.
- **Coi run bị nhiễm chéo là hợp lệ:** false pass hoặc false fail.
- **Gộp mọi error thành product defect:** làm sai triage và số liệu.
- **Dùng một gate cho mọi stage:** chậm PR hoặc thiếu kiểm soát release.
- **Không phân loại risk:** mọi test có cùng mức quan trọng.
- **Cho quarantine vô thời hạn:** tạo lỗ hổng coverage kéo dài.
- **Waive không owner/expiry:** ngoại lệ trở thành quy tắc ngầm.
- **Hard gate mọi warning:** tạo tiếng ồn và khuyến khích bypass.
- **Fail-open khi thiếu tín hiệu critical:** release không có bằng chứng.
- **Không lưu reason code/policy version:** không giải thích được verdict.
- **Đo performance trên điều kiện khác baseline:** kết luận sai regression.
- **Tự động đóng gate khi một shard chưa báo cáo:** bỏ qua test chưa hoàn tất.

## 47. Checklist định nghĩa quality gate

**Scope và risk**

- [ ] Gate xác định stage và quyết định cần bảo vệ.
- [ ] Change impact và risk tier được ghi rõ.
- [ ] Required tests được chọn theo requirement, dependency và risk.
- [ ] Critical behavior có hard-stop rule riêng.

**Execution và isolation**

- [ ] Execution status được chuẩn hóa và phân biệt với gate verdict.
- [ ] Skipped, not run, blocked, inconclusive và flaky không bị tính là pass.
- [ ] Run gắn với đúng commit, build và artifact.
- [ ] Isolation manifest/resource namespace hợp lệ.
- [ ] Parallel shard và retry giữ lịch sử từng attempt.

**Evidence và policy**

- [ ] Required report/artifact đã upload và có quyền truy cập phù hợp.
- [ ] Gate có hard gate, soft gate và điều kiện inconclusive.
- [ ] Threshold và aggregation rule có owner phê duyệt.
- [ ] Waiver có lý do, risk owner, expiry và compensating control.
- [ ] Verdict có reason code, policy version và input snapshot.
- [ ] Manual approval được audit.

**Vận hành và cải tiến**

- [ ] Gate có timeout và xử lý khi dependency mất kết nối.
- [ ] Có theo dõi false block, escaped defect, flaky và waiver.
- [ ] Policy được version hóa và review định kỳ.
- [ ] Có scenario kiểm tra gate trước khi bật hard block.
- [ ] Regression, post-deploy và rollback conditions được liên kết.

Định nghĩa quality gate từ trạng thái thực thi và rủi ro giúp pipeline đưa ra quyết định dựa trên bằng chứng đáng tin thay vì một màu xanh/đỏ đơn giản. Hãy xác minh run và isolation trước, phân biệt mọi execution status, áp dụng hard-stop cho hành vi critical, chọn test scope theo change impact và đánh giá residual risk theo policy có version. Khi verdict có reason code, evidence, owner và waiver được kiểm soát, nhóm biết chính xác vì sao thay đổi được tiếp tục hoặc bị chặn và có thể cải tiến gate dựa trên defect thực tế.

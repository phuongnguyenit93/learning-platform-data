# Tiếp nhận điều kiện thực thi từ kế hoạch kiểm thử của từng loại

Một kế hoạch kiểm thử (test plan) mô tả mục tiêu, phạm vi, rủi ro, nguồn lực, lịch và tiêu chí đánh giá. Tuy nhiên, test plan thường chưa đủ chi tiết để người vận hành có thể bắt đầu chạy một suite cụ thể. Trước khi thực thi, nhóm cần chuyển các yêu cầu trong kế hoạch thành điều kiện chạy có thể kiểm tra, cấu hình và truy vết.

Điều kiện thực thi phụ thuộc vào loại kiểm thử. Performance test cần workload, tải mục tiêu, dữ liệu đại diện và cách đo. Security test cần phạm vi được phép, tài khoản theo vai trò, quy tắc xử lý phát hiện và giới hạn tác động. Compatibility test cần ma trận nền tảng, phiên bản và browser. Recovery test cần failure scenario, điểm khôi phục và tiêu chí xác minh dữ liệu. Dùng một bộ điều kiện chung cho mọi suite có thể làm test thiếu đầu vào hoặc chạy vượt phạm vi.

Bài này hướng dẫn tiếp nhận test plan, làm rõ điểm chưa đủ, chuyển yêu cầu thành execution contract, thiết lập môi trường/dữ liệu/cấu hình, xác định oracle và bằng chứng, rồi kiểm tra entry/exit criteria trước khi bàn giao suite cho người thực thi. Mục tiêu là để mỗi lần chạy có thể giải thích được đã chạy điều gì, theo điều kiện nào và kết quả được đánh giá ra sao.

## 1. Phân biệt test plan, test suite và execution contract

Ba tài liệu này có vai trò khác nhau:

| Thành phần | Trả lời câu hỏi | Ví dụ nội dung |
|---|---|---|
| Test plan | Vì sao, cái gì, khi nào và ai chịu trách nhiệm kiểm thử? | Mục tiêu, phạm vi, rủi ro, lịch, nguồn lực, tiêu chí hoàn tất |
| Test suite | Những test case nào được nhóm lại để kiểm tra một mục tiêu? | Case ID, nhóm chức năng, thứ tự hoặc dependency |
| Execution contract | Suite phải chạy trong điều kiện cụ thể nào và kết quả được đánh giá thế nào? | Environment, build, data, profile, account, limit, oracle, evidence, entry/exit criteria |

Execution contract là phần chuyển tiếp giữa kế hoạch và vận hành. Nó làm rõ các điều kiện có thể ảnh hưởng đến kết quả và giúp người khác tái tạo lần chạy.

Ví dụ, test plan ghi “đánh giá khả năng chịu tải của API”. Suite performance có thể gồm smoke, baseline, load, stress và soak test. Mỗi suite cần một profile riêng: request mix, concurrency, arrival rate, duration, warm-up, dataset, threshold và giới hạn dừng. Không nên diễn giải một câu mục tiêu rộng thành một cấu hình tải tùy ý.

## 2. Quy trình tiếp nhận điều kiện từ test plan

Quy trình đề xuất:

1. Xác nhận đúng phiên bản test plan và phạm vi được phê duyệt.
2. Trích xuất mục tiêu, requirement, risk, test type và acceptance criteria.
3. Xác định suite/case nào đáp ứng từng mục tiêu.
4. Liệt kê điều kiện môi trường, dữ liệu, cấu hình, tài khoản và dependency.
5. Xác định oracle, metric, threshold và cách thu thập evidence.
6. Làm rõ assumption, constraint, dependency và điểm chưa xác định.
7. Chuyển các điều kiện thành execution contract có owner.
8. Kiểm tra entry criteria và readiness trước khi chạy.
9. Chạy thử hoặc preflight theo mức rủi ro.
10. Ghi nhận deviation, thay đổi và kết quả bàn giao.

Không tự suy ra một giá trị kỹ thuật quan trọng khi test plan chưa quy định. Ví dụ, không tự chọn tải mục tiêu, security scope, browser support hay RPO chỉ để suite có thể bắt đầu. Ghi rõ câu hỏi cần quyết định, owner và ảnh hưởng nếu chưa có câu trả lời.

## 3. Trích xuất thông tin cốt lõi từ test plan

Khi đọc test plan, cần xác định ít nhất các trường sau:

| Trường | Câu hỏi cần trả lời |
|---|---|
| Objective | Suite cần chứng minh điều gì? |
| Requirement/risk | Yêu cầu hoặc rủi ro nào được bao phủ? |
| Scope | Hệ thống, endpoint, component, tenant hoặc vùng dữ liệu nào nằm trong phạm vi? |
| Out of scope | Thành phần nào không được kiểm tra hoặc thay đổi? |
| Test type | Functional, performance, security, compatibility, recovery hay loại khác? |
| Build/version | Artifact và cấu hình sản phẩm nào cần được kiểm tra? |
| Environment | Môi trường, topology và dependency nào được sử dụng? |
| Data | Dataset, seed, trạng thái ban đầu và dữ liệu nhạy cảm ra sao? |
| Configuration | Feature flag, profile, limits, credentials và runtime parameters? |
| Oracle | Kết quả đúng được xác định bằng rule, metric hay reference nào? |
| Acceptance criteria | Điều kiện PASS/FAIL/BLOCKED cụ thể? |
| Evidence | Log, report, trace, screenshot, metric hoặc record nào phải lưu? |
| Owner | Ai cung cấp, phê duyệt và xác nhận từng điều kiện? |
| Schedule | Thời điểm, duration, window và dependency trước/sau? |

Một trường chưa có thông tin không mặc nhiên là “không áp dụng”. Cần đánh dấu một trong các trạng thái: đã xác nhận, chưa xác định, không áp dụng có lý do, hoặc đang chờ phê duyệt.

## 4. Traceability từ requirement đến lần chạy

Mỗi điều kiện thực thi cần liên kết ngược về mục tiêu hoặc requirement trong test plan. Điều này giúp tránh suite chạy nhiều test nhưng không chứng minh được rủi ro nào đã được kiểm tra.

Chuỗi truy vết có thể là:

~~~text
Test Plan
   |
   +--> Requirement / Risk
             |
             v
       Test Objective
             |
             v
         Test Suite
             |
             v
       Execution Contract
             |
             v
        Test Run ID
             |
             v
       Result / Evidence
             |
             v
      Defect / Sign-off
~~~

Nên dùng ID ổn định cho plan, requirement, suite, case và run. Không chỉ dựa vào tên file hoặc tên suite vì tên có thể thay đổi.

Ví dụ:

| ID | Ý nghĩa |
|---|---|
| PLAN-VAL-014 | Kế hoạch kiểm thử |
| RISK-PERF-03 | Rủi ro hiệu năng |
| SUITE-PERF-API-01 | Suite đo tải API |
| CASE-PERF-017 | Case kiểm tra p95 latency |
| RUN-2026-042 | Lần thực thi cụ thể |
| DEF-2381 | Defect phát hiện từ run |

Một requirement có thể được kiểm tra bởi nhiều suite; một suite cũng có thể hỗ trợ nhiều requirement. Traceability nên thể hiện quan hệ nhiều-nhiều thay vì ép một suite chỉ gắn một requirement.

## 5. Phân loại điều kiện thực thi

Có thể chia điều kiện thành các nhóm để tiếp nhận có hệ thống:

- **Scope:** hệ thống, phiên bản, endpoint, dữ liệu và hành động được phép.
- **Environment:** topology, OS, runtime, browser, database, broker, network và tài nguyên.
- **Build:** commit, artifact, schema version, feature flag và deployment ID.
- **Data:** nguồn dữ liệu, seed, volume, distribution, sensitivity và reset strategy.
- **Configuration:** tham số test, profile, credentials, timeout, concurrency và limits.
- **Dependencies:** service ngoài, mock, sandbox, queue, email gateway hoặc provider.
- **Execution control:** thứ tự, parallelism, duration, ramp-up, retry và stop condition.
- **Oracle:** expected result, invariant, threshold, baseline và cách so sánh.
- **Evidence:** log, trace, report, screenshot, metric và retention.
- **Governance:** owner, approval, change control, access và cleanup responsibility.

Một điều kiện có thể thuộc nhiều nhóm. Ví dụ rate limit vừa là cấu hình hệ thống vừa là oracle khi test API throttling.

## 6. Điều kiện môi trường phải phù hợp với loại test

Không có một môi trường “đủ tốt” cho mọi suite.

| Loại test | Điều kiện môi trường cần làm rõ |
|---|---|
| Unit/component | Runtime, framework, fixture, fake clock, mock và isolation |
| Integration | Phiên bản database/broker/service, network, schema và credentials |
| End-to-end | Build được deploy, browser/device, account, test data và service dependency |
| Performance/load | Topology, instance size, autoscaling, network path, monitoring và tải nền |
| Security | Target scope, allowlist, test account, network boundary và giới hạn tác động |
| Compatibility | OS/browser/device/runtime/version matrix |
| Accessibility | Browser, assistive technology, viewport, keyboard và tiêu chí đánh giá |
| Recovery/DR | Backup, replica, failure injection, restore target và data validation |
| Migration/upgrade | Source version, target version, migration path, snapshot và rollback/forward-fix plan |
| Localization | Locale, timezone, encoding, font, currency và sample content |

Nếu môi trường không đại diện cho mục tiêu, kết quả phải nêu rõ giới hạn. Ví dụ performance test trên một máy developer không thể được diễn giải như capacity của production topology.

## 7. Tiếp nhận điều kiện cho functional và regression suite

Với functional/regression test, cần xác định:

- Requirement và business rule cần xác minh.
- Build và feature flag.
- User role, permission và tenant.
- Dữ liệu trước test và expected state.
- API/UI entry point.
- Dependency được giả lập hay chạy thật.
- Test order và isolation.
- Assertion/oracle.
- Cleanup và side effect.
- Regression scope và test selection rationale.

Ví dụ test chuyển trạng thái đơn hàng cần có state ban đầu, role được phép, thao tác, state đích, event phát sinh và các invariant liên quan. Nếu chỉ kiểm tra HTTP 200 mà không kiểm tra order state, suite chưa chứng minh nghiệp vụ hoàn tất.

Regression suite nên chỉ rõ vì sao một case nằm trong scope: thay đổi code, dependency graph, defect history hoặc risk. Khi bỏ qua một nhóm test, ghi lý do và người chấp thuận.

## 8. Tiếp nhận điều kiện cho performance suite

Performance test cần một workload profile đủ cụ thể:

- Endpoint hoặc transaction mix.
- Tỷ lệ request theo loại.
- Concurrency hoặc arrival rate.
- Ramp-up, steady-state và ramp-down.
- Warm-up duration.
- Test duration.
- Dataset size và phân bố dữ liệu.
- Cache state: cold, warm hoặc điều kiện khác.
- Load generator location và resource limit.
- Background traffic.
- Autoscaling policy.
- Metrics: throughput, latency percentile, error rate, saturation.
- Threshold và stop condition.

Không dùng concurrency và request rate như hai đại lượng có thể thay thế nhau. Với arrival-rate model, số request đến mỗi đơn vị thời gian được điều khiển độc lập; với closed-loop virtual users, tốc độ gửi phụ thuộc response time. Test plan cần nêu mô hình tải phù hợp mục tiêu.

Threshold phải gắn với metric và cửa sổ đo. Ví dụ p95 latency dưới ngưỡng trong steady-state, error rate dưới giới hạn và không có resource saturation kéo dài. Không tự chọn ngưỡng nếu kế hoạch chưa có baseline hoặc SLA.

## 9. Tiếp nhận điều kiện cho security suite

Security test cần phạm vi và giới hạn được phê duyệt trước khi chạy:

- Target hostname, IP, application, API hoặc tenant.
- Environment và time window.
- Test account theo role.
- Loại kiểm tra được phép.
- Giới hạn request rate và concurrency.
- Data handling và masking.
- Điều kiện dừng khẩn cấp.
- Cách xử lý finding nghiêm trọng.
- Quy tắc không tác động hệ thống ngoài scope.
- Owner tiếp nhận và phân loại finding.

Không tự mở rộng target từ một domain sang toàn bộ network hoặc từ staging sang production. Nếu test plan chưa ghi rõ phạm vi, phải dừng phần test cần scope đó và yêu cầu owner xác nhận.

Security suite cũng cần xác định oracle: finding được đánh giá theo severity model nào, false positive được xác minh ra sao, evidence nào đủ để tái hiện và thông tin nhạy cảm nào phải che.

## 10. Tiếp nhận điều kiện cho compatibility suite

Compatibility test cần ma trận tổ hợp rõ ràng:

- OS và version.
- Browser và version.
- Device class, viewport và resolution.
- Runtime/framework version.
- Database/driver version.
- Locale, timezone và input method nếu liên quan.
- Feature support và known limitation.
- Priority của từng tổ hợp.

Không cần kiểm tra mọi tổ hợp nếu số lượng quá lớn. Dùng risk-based selection hoặc pairwise coverage theo kế hoạch, nhưng ghi rõ tổ hợp nào được chọn, tổ hợp nào bị loại và rủi ro còn lại.

Kết quả phải chỉ ra chính xác build, browser, OS và device. “Pass trên Chrome” là chưa đủ nếu không ghi version và environment.

## 11. Tiếp nhận điều kiện cho accessibility suite

Accessibility test có thể kết hợp automated scan và manual evaluation. Execution contract cần xác định:

- Tiêu chuẩn/phiên bản và mức conformance mục tiêu.
- Page, component và user flow trong scope.
- Browser và assistive technology.
- Keyboard-only flow và focus order.
- Screen reader/voice control khi thuộc phạm vi.
- Viewport, zoom và responsive state.
- Automated rule set và version.
- Manual test procedure.
- Evidence: screenshot, DOM snapshot, recording hoặc finding reference.

Automated scan không chứng minh toàn bộ trải nghiệm accessible. Những tiêu chí như thứ tự focus, ngữ nghĩa nội dung, thông báo lỗi và khả năng hoàn thành task có thể cần đánh giá thủ công. Report phải tách automated finding với manual finding.

## 12. Tiếp nhận điều kiện cho reliability và resilience suite

Reliability/resilience test kiểm tra hành vi khi hệ thống gặp lỗi, suy giảm hoặc mất dependency.

Cần làm rõ:

- Failure scenario: process crash, node loss, network delay, dependency unavailable, disk pressure hoặc queue backlog.
- Target và blast radius được phép.
- Tỷ lệ hoặc phạm vi fault injection.
- Thời gian fault tồn tại.
- Monitoring và alert cần quan sát.
- Recovery expectation.
- Data consistency/invariant.
- Retry, circuit breaker, failover và compensation behavior.
- Abort/rollback procedure.
- Người có quyền dừng test.

Không chạy fault injection khi chưa có approval, phạm vi và phương án dừng rõ ràng. Với mỗi scenario, định nghĩa trước điều kiện bắt đầu, tín hiệu quan sát và điều kiện kết thúc. Không lấy “service đã lên lại” làm bằng chứng duy nhất rằng dữ liệu và workflow đã phục hồi.

## 13. Tiếp nhận điều kiện cho recovery và disaster recovery suite

Recovery test cần định nghĩa mục tiêu phục hồi:

- RTO: thời gian mục tiêu để khôi phục dịch vụ.
- RPO: mức mất dữ liệu tối đa được chấp nhận theo kế hoạch.
- Backup/snapshot cần dùng.
- Restore point và restore procedure.
- Source/target environment.
- Dependency order.
- Data validation sau restore.
- DNS/traffic cutover nếu thuộc scope.
- Tiêu chí kết thúc và rollback.
- Owner phê duyệt.

Test plan phải chỉ rõ RTO/RPO áp dụng cho service hoặc dataset nào. Không suy ra một con số chung cho toàn hệ thống. Sau restore, cần xác minh count, checksum, referential integrity, transaction consistency và khả năng xử lý nghiệp vụ đại diện.

## 14. Tiếp nhận điều kiện cho migration và upgrade suite

Migration/upgrade test cần ghi:

- Source version và target version.
- Upgrade path được hỗ trợ.
- Schema version ban đầu.
- Migration scripts và ordering.
- Dataset volume/distribution.
- Pre-migration backup/snapshot.
- Compatibility giữa application version và schema version.
- Downtime hoặc rolling deployment constraints.
- Rollback hoặc forward-fix strategy.
- Data validation và post-upgrade smoke criteria.

Nếu migration không hỗ trợ downgrade, không ghi rollback là hành động chắc chắn có thể thực hiện. Test plan cần xác định recovery path thực tế, ví dụ restore backup hoặc forward-fix.

Test dữ liệu cần bao gồm boundary và dữ liệu legacy nếu có. Một migration chạy xong exit code 0 chưa chứng minh dữ liệu không mất hoặc không biến đổi sai.

## 15. Tiếp nhận điều kiện cho localization và internationalization suite

Localization test cần xác định:

- Locale và language.
- Timezone và calendar.
- Currency và number format.
- Date/time format.
- Text expansion và truncation.
- Unicode normalization và encoding.
- Font/script support.
- Right-to-left layout nếu có.
- Sorting/collation.
- Input method và validation.
- Fallback locale.
- Translation catalog/version.

Dữ liệu test nên có ký tự có dấu, ký tự kết hợp, chuỗi dài, số thập phân, ngày qua timezone boundary và nội dung có direction khác nhau. Không chỉ kiểm tra bản dịch; cần kiểm tra layout, parsing, sorting và persistence.

## 16. Tiếp nhận điều kiện cho data quality và data migration suite

Data-oriented test cần xác định chất lượng và tính toàn vẹn của dữ liệu:

- Schema và version.
- Source/target dataset.
- Volume và phân bố.
- Nullability, uniqueness và referential integrity.
- Completeness/accuracy rule.
- Deduplication rule.
- Transformation mapping.
- Sampling strategy.
- Reconciliation tolerance.
- Data masking/privacy requirement.
- Expected count/hash hoặc invariant.

Khi đối chiếu dữ liệu lớn, cần ghi phương pháp sampling và giới hạn của kết luận. Nếu test dùng sample, không báo cáo như đã xác minh toàn bộ dataset. Với dữ liệu nhạy cảm, dùng synthetic hoặc masked data theo policy.

## 17. Xác định test data và trạng thái ban đầu

Mọi suite cần mô tả dữ liệu đầu vào đủ để tái tạo:

- Dataset ID/version và content hash.
- Nguồn fixture hoặc generator.
- Seed nếu có random.
- Số lượng và phân bố record.
- Schema/migration version.
- Trạng thái nghiệp vụ ban đầu.
- Tenant/namespace.
- Account/role.
- Cleanup owner và retention.
- Cách xử lý dữ liệu nhạy cảm.

Phân biệt immutable source fixture với working copy. Nếu test có thể thay đổi dữ liệu, tạo namespace riêng theo Run ID. Không dùng chung working data giữa các suite chạy song song.

Với performance test, dữ liệu cần đủ lớn và phân bố đại diện. Với functional test, fixture có thể nhỏ nhưng cần phủ boundary. Với migration test, cần cả dữ liệu legacy và dữ liệu có edge case theo plan.

## 18. Xác định configuration và secret handling

Execution contract cần liệt kê cấu hình có ảnh hưởng kết quả:

- Environment variables.
- System properties.
- Feature flags.
- Runtime arguments.
- Browser capabilities.
- Timeout/retry policy.
- Concurrency/parallelism.
- Queue/topic/database schema.
- API base URL.
- Rate limit và quota.
- Proxy/network route.
- Credentials và role.

Secret chỉ nên được tham chiếu bằng tên secret store hoặc variable name; không ghi giá trị vào Markdown, YAML evidence, command log hoặc report. Ghi ai có quyền cấp, thời điểm hết hạn và cách rotate nếu cần.

Cần xác minh cấu hình thực tế sau khi inject. Không chỉ dựa vào file cấu hình vì environment variable hoặc secret override có thể làm runtime nhận giá trị khác.

## 19. Entry criteria và readiness gate

Trước khi bắt đầu, kiểm tra entry criteria:

- Test plan và execution contract có version đã được chấp thuận.
- Build/artifact đúng version và có checksum hoặc ID.
- Environment sẵn sàng, health check đạt.
- Dependency và network route hoạt động.
- Dataset/fixture đúng version, reset hoàn tất.
- Account/permission đủ và còn hiệu lực.
- Configuration đã review.
- Monitoring/logging/evidence collection sẵn sàng.
- Threshold, stop condition và escalation contact rõ.
- Approval/scope có hiệu lực cho loại test cần phê duyệt.

Readiness gate có thể dùng PASS, BLOCKED hoặc WAIVED. WAIVED cần lý do, owner và người phê duyệt. Không biến thiếu điều kiện bắt buộc thành PASS chỉ để kịp lịch.

## 20. Exit criteria và điều kiện kết thúc suite

Exit criteria phải được xác định trước khi chạy. Ví dụ:

- Tất cả test trong scope có trạng thái cuối.
- Acceptance criteria đạt hoặc deviation được phê duyệt.
- Không còn defect blocker theo release policy.
- Metric và evidence đã thu thập đầy đủ.
- Environment đã được cleanup hoặc bàn giao.
- Data state được reset/giữ theo retention.
- Defect có owner và liên kết run evidence.
- Kết quả được review và sign-off đúng thẩm quyền.

Một suite có thể kết thúc với FAIL hoặc BLOCKED; exit criteria không đồng nghĩa tất cả test phải PASS. Điều quan trọng là trạng thái cuối phản ánh chính xác mức đáp ứng mục tiêu và rủi ro còn lại.

## 21. Phân biệt PASS, FAIL, BLOCKED, SKIPPED và WAIVED

Dùng trạng thái nhất quán:

| Trạng thái | Ý nghĩa |
|---|---|
| PASS | Điều kiện và oracle được thực thi, kết quả đạt |
| FAIL | Test đã thực thi và kết quả vi phạm acceptance criteria |
| BLOCKED | Không thể thực thi hoặc đánh giá vì thiếu điều kiện/dependency |
| SKIPPED | Test không được chọn/chạy theo scope hoặc selection policy |
| WAIVED | Có ngoại lệ được phê duyệt với lý do và owner |
| INCONCLUSIVE | Evidence không đủ để kết luận hoặc kết quả không xác định |

Không chuyển BLOCKED thành PASS chỉ vì suite không ghi nhận lỗi. Không gộp SKIPPED và WAIVED: skipped là quyết định chọn phạm vi, waived là chấp nhận ngoại lệ có phê duyệt. INCONCLUSIVE có thể cần chạy lại hoặc bổ sung evidence.

## 22. Xác định oracle và tiêu chí đánh giá

Oracle là cơ sở để xác định kết quả đúng. Tùy loại suite, oracle có thể là:

- Expected value hoặc business invariant.
- API contract/schema.
- Golden file hoặc snapshot đã review.
- Metric threshold và baseline.
- Security policy/rule set.
- Compatibility matrix.
- Accessibility criteria.
- Data reconciliation rule.
- Recovery objective.
- Visual reference hoặc manual rubric.

Oracle cần có version, owner và cách áp dụng. Golden file thay đổi phải có review. Threshold performance cần chỉ rõ percentile, measurement window, warm-up exclusion và aggregation. Security finding cần severity model và validation rule. Không dùng “trông có vẻ ổn” làm oracle nếu mục tiêu có thể đo hoặc kiểm tra rõ hơn.

## 23. Bằng chứng cần thu thập theo loại test

| Loại suite | Evidence điển hình |
|---|---|
| Functional/regression | Request/response, assertion report, DB state reference, defect link |
| Performance | Load profile, raw metrics, percentile, resource utilization, generator log |
| Security | Target scope, tool/rule version, finding, sanitized request/response, validation note |
| Compatibility | Browser/OS/device matrix, screenshot, console, test result |
| Accessibility | Automated scan, manual checklist, DOM/screenshot/recording phù hợp |
| Reliability | Fault event, timeline, health/metric, recovery trace, data invariant |
| Recovery/DR | Backup ID, restore log, RTO/RPO measurement, reconciliation report |
| Migration | Source/target version, migration log, row count/checksum, data validation |
| Localization | Locale configuration, screenshots, input/output sample, encoding evidence |

Evidence phải liên kết với Run ID, suite/case ID, build và môi trường. Lưu đúng retention và access policy. Không nhúng secret, token hoặc dữ liệu cá nhân không cần thiết.

## 24. Điều kiện dừng và xử lý deviation

Execution contract cần quy định khi nào phải dừng hoặc tạm hoãn:

- Environment không ổn định hoặc sai build.
- Dataset không đúng version hoặc có nguy cơ ảnh hưởng dữ liệu ngoài scope.
- Security test phát hiện tác động vượt phạm vi.
- Performance test gây saturation ngoài giới hạn.
- Recovery test không còn an toàn.
- Monitoring/evidence collection bị mất.
- Dependency quan trọng không khả dụng.
- Stop threshold bị vượt.
- Có chỉ thị dừng từ owner có thẩm quyền.

Mọi deviation cần ghi thời điểm, điều kiện dự kiến, điều kiện thực tế, tác động đến kết quả, quyết định tiếp tục/dừng, người phê duyệt và test cần chạy lại. Không âm thầm thay đổi profile hoặc threshold giữa run rồi gộp kết quả như cùng điều kiện.

## 25. Quản lý dependency và thứ tự thực thi

Một suite chuyên biệt có thể phụ thuộc vào suite hoặc bước chuẩn bị khác:

- Build/deploy phải hoàn tất trước E2E.
- Migration phải hoàn tất trước data validation.
- Baseline cần có trước comparison test.
- Snapshot/backup phải có trước recovery test.
- Fixture phải được nạp trước integration test.
- Account/permission phải sẵn sàng trước security/authorization test.

Mô tả dependency bằng ID và điều kiện hoàn tất, không chỉ ghi “chạy sau bước trước”. Nếu một prerequisite fail, test phụ thuộc cần chuyển BLOCKED hoặc được đánh giá theo policy, không tiếp tục với trạng thái đầu vào không hợp lệ.

Khi nhiều suite chạy song song, xác định tài nguyên có thể chia sẻ và tài nguyên cần độc quyền. Tránh để performance test làm sai số đo của suite khác hoặc migration test thay đổi schema trong lúc integration suite đang chạy.

## 26. Execution contract mẫu

Mẫu dưới đây có thể được điều chỉnh theo test type:

~~~yaml
execution_contract:
  plan_id: PLAN-VAL-014
  plan_version: 3
  suite_id: SUITE-PERF-API-01
  suite_version: 2
  objective: Verify API latency under the approved workload
  requirement_ids:
    - RISK-PERF-03

  scope:
    environment: performance
    target: api-gateway-staging
    out_of_scope:
      - production-tenant-data

  build:
    artifact_id: api-service-4.8.2
    commit: 4a81d9c

  environment:
    runner_pool: perf-runner
    topology_version: perf-topology-v5
    database_version: postgres-16

  data:
    dataset_id: orders-load-v7
    dataset_hash: sha256:example
    namespace: RUN-2026-042

  configuration:
    profile: steady-load
    arrival_rate_per_second: 250
    warmup_seconds: 300
    measurement_seconds: 900

  oracle:
    p95_latency_ms_max: 300
    error_rate_percent_max: 0.5
    measurement_window: steady-state

  controls:
    stop_on_error_rate_percent: 5
    owner: performance-test-lead

  evidence:
    - load-generator-report
    - latency-metrics
    - resource-utilization
    - application-trace

  criteria:
    entry: environment-and-data-ready
    exit: metrics-reviewed-and-evidence-published
~~~

Các giá trị chỉ là ví dụ, không phải ngưỡng khuyến nghị chung. Giá trị thực phải lấy từ test plan, SLA, baseline hoặc quyết định của owner. Secret chỉ nên tham chiếu qua secret name, không ghi plaintext.

## 27. Bảng tiếp nhận điều kiện theo loại suite

Bảng sau giúp người vận hành kiểm tra nhanh các trường đặc thù:

| Loại suite | Tham số bắt buộc cần làm rõ | Oracle/evidence |
|---|---|---|
| Functional | Role, initial state, action, expected state | Assertion và business state |
| Regression | Change scope, risk, selection rationale | Requirement coverage và defect history |
| Performance | Workload model, duration, data volume, topology | Latency/throughput/error/saturation |
| Security | Target scope, allowed checks, account, stop rules | Finding, severity, validation evidence |
| Compatibility | OS/browser/device/runtime matrix | Result theo từng tổ hợp |
| Accessibility | Standard/version, pages, assistive tech, manual steps | Automated và manual findings |
| Reliability | Fault scenario, blast radius, duration, recovery | Timeline, health, invariant |
| Recovery/DR | Backup, restore point, RTO/RPO, validation | Restore evidence và data reconciliation |
| Migration | Source/target, path, schema, snapshot, data volume | Migration log và data validation |
| Localization | Locale, timezone, encoding, font, direction | Screenshot và parsing/format assertions |

Nếu một test type không xuất hiện trong bảng, bổ sung một profile tương ứng thay vì ép nó vào loại gần giống nhất.

## 28. Kiểm tra chất lượng execution contract

Trước khi bàn giao, review contract bằng các câu hỏi:

1. Mục tiêu có thể kiểm chứng được không?
2. Mỗi điều kiện có nguồn từ plan, requirement, risk hoặc quyết định được ghi không?
3. Scope và out-of-scope có rõ không?
4. Build, environment, data và config có định danh được không?
5. Có thể tạo lại trạng thái ban đầu không?
6. Oracle có thể phân biệt PASS với FAIL không?
7. Threshold có đơn vị, cửa sổ đo và owner không?
8. Evidence có đủ để tái hiện và điều tra không?
9. Entry/exit criteria có trạng thái rõ không?
10. Stop condition và escalation có khả thi không?
11. Dependency và thứ tự có được ghi không?
12. Mọi assumption và waiver có owner/phê duyệt không?

Một contract thiếu điều kiện quan trọng nên được trả lại để làm rõ. Không biến assumption thành sự thật bằng cách lặp lại nó trong nhiều file.

## 29. Bàn giao suite cho người thực thi

Gói bàn giao nên có:

- Test plan ID/version.
- Suite/case list và traceability.
- Execution contract đã được review.
- Build/artifact identifier.
- Environment access và readiness result.
- Dataset/fixture version và setup procedure.
- Configuration profile và secret reference.
- Run instructions và expected duration.
- Oracle/threshold và stop condition.
- Evidence location và naming convention.
- Defect/reporting path.
- Owner, escalation contact và approval.
- Cleanup/retention procedure.

Người thực thi cần xác nhận đã nhận đúng phiên bản contract. Nếu có thay đổi sau bàn giao, tạo revision mới và đánh giá run nào cần chạy lại. Không sửa cấu hình tại chỗ mà không ghi version/deviation.

## 30. Duy trì điều kiện thực thi trong CI/CD

Trong CI/CD, execution contract có thể được biểu diễn thành pipeline parameters, environment manifest, test profile và policy gate.

Các nguyên tắc:

- Pipeline đọc profile đã version hóa thay vì dùng giá trị hard-code rải rác.
- Mỗi run ghi plan ID, suite ID, build ID và Run ID.
- Dataset được tạo/cô lập theo run.
- Secret được lấy từ secret manager.
- Environment preflight chạy trước suite.
- Test selection có traceability tới requirement/risk.
- Metric threshold và stop condition được kiểm tra tự động khi phù hợp.
- Evidence được publish với metadata.
- Deviation/waiver cần approval và audit trail.
- Cleanup được thực hiện theo ownership và retention.
- Thay đổi contract được review như thay đổi test scope/config.

Không phải mọi test chuyên biệt đều phù hợp chạy ở mỗi pull request. Có thể chia smoke, per-commit, nightly, pre-release và scheduled suite theo chi phí/rủi ro. Nhưng lịch chạy phải được ghi trong test plan, và dashboard phải phân biệt chưa chạy, skipped, blocked, failed và cached/reused result.

## 31. Checklist tiếp nhận điều kiện trước khi chạy

~~~markdown
# Specialized test suite execution readiness

## Plan and traceability
- [ ] Đã xác nhận test plan ID/version
- [ ] Objective và requirement/risk được liên kết với suite/case
- [ ] Scope và out-of-scope được xác nhận
- [ ] Owner và approval cần thiết đã rõ

## Build, environment and dependencies
- [ ] Build/artifact/version đúng kế hoạch
- [ ] Environment topology và runtime được xác nhận
- [ ] Dependency/network/service health đạt
- [ ] Resource quota và execution window sẵn sàng

## Data and configuration
- [ ] Dataset/fixture version và trạng thái ban đầu đúng
- [ ] Data được cô lập theo Run ID khi cần
- [ ] Configuration profile đã review
- [ ] Secret được tham chiếu an toàn, không ghi plaintext
- [ ] Account/role/permission hợp lệ

## Oracle, controls and evidence
- [ ] Expected result/metric/threshold có định nghĩa
- [ ] Entry và exit criteria rõ
- [ ] Stop condition và escalation contact sẵn sàng
- [ ] Evidence collection và retention đã cấu hình
- [ ] Deviation/waiver có owner và approval

## Handoff
- [ ] Run instruction và duration được bàn giao
- [ ] Test report/defect path được xác định
- [ ] Cleanup và resource ownership được xác định
- [ ] Contract version được ghi trong Run ID/report
~~~

Checklist cần điều chỉnh theo từng loại test và mức rủi ro. Những điều kiện không áp dụng cần được ghi rõ lý do thay vì để trống khiến người vận hành không biết đã được xem xét hay chưa.

## 32. Nguyên tắc kết luận

Tiếp nhận điều kiện thực thi là bước chuyển mục tiêu và ràng buộc trong test plan thành một hợp đồng vận hành cụ thể cho từng suite. Contract cần xác định scope, build, environment, data, configuration, dependency, execution control, oracle, evidence, owner và entry/exit criteria. Các điều kiện này phải có nguồn, version và trạng thái xác nhận.

Mỗi loại test cần profile riêng. Performance cần workload và measurement; security cần target scope và stop rule; compatibility cần matrix; accessibility cần tiêu chí và manual coverage; reliability/recovery cần fault scenario và recovery objective; migration/localization/data quality cần source-target, schema và dữ liệu đại diện. Không tự điền các giá trị rủi ro khi test plan chưa quyết định.

Chuỗi truy vết cần duy trì từ **test plan → requirement/risk → suite/case → execution contract → environment/data/config → Run ID → oracle/result → evidence/deviation/sign-off**. Khi chuỗi này đầy đủ, người vận hành có thể chạy đúng điều kiện, nhóm có thể giải thích kết quả và lần chạy sau có thể được tái tạo với cùng phạm vi đã phê duyệt.


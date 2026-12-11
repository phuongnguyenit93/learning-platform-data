# Lập danh mục test theo mục đích, người phụ trách và chi phí

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, test suite thường phát triển cùng sản phẩm: test mới được thêm sau mỗi defect, luồng nghiệp vụ thay đổi, dependency được nâng cấp và pipeline mở rộng sang nhiều môi trường. Nếu nhóm chỉ quản lý test bằng thư mục hoặc tên file, rất khó trả lời những câu hỏi vận hành quan trọng: test này bảo vệ rủi ro nào, ai chịu trách nhiệm khi nó hỏng, chạy ở pipeline nào, tốn bao nhiêu tài nguyên và có còn đáng giữ hay không.

Danh mục test (test inventory/catalog) là nguồn thông tin có cấu trúc mô tả từng test hoặc nhóm test ở mức đủ để lập kế hoạch, vận hành, tối ưu và bảo trì. Một danh mục tốt liên kết **mục đích**, **owner**, **phạm vi chạy**, **dependency**, **bằng chứng**, **độ tin cậy** và **chi phí**. Nó giúp nhóm chọn test phù hợp cho pull request, nhánh chính, lịch chạy và release; phân công xử lý khi có lỗi; đồng thời nhận diện test trùng lặp, quá chậm, không ổn định hoặc không còn giá trị.

## 1. Vì sao cần danh mục test?

Khi suite còn nhỏ, người viết test có thể nhớ test nào chạy ở đâu và kiểm tra điều gì. Khi số lượng test tăng, thông tin nằm rải rác trong mã nguồn, CI configuration, ticket, report và trí nhớ của từng thành viên. Điều này gây ra một số vấn đề:

- Test bị bỏ quên sau khi người viết chuyển nhóm hoặc rời dự án.
- Không rõ test nào bảo vệ luồng nghiệp vụ hoặc yêu cầu quan trọng.
- Nhiều test kiểm tra cùng một hành vi trong khi một số rủi ro chưa có test.
- Không biết test nào chạy trong pull request, nightly suite hay release gate.
- Một test fail không có owner rõ ràng nên việc điều tra bị trì hoãn.
- Test chậm hoặc flaky làm pipeline tốn kém nhưng không có dữ liệu để quyết định tối ưu.
- Nhóm không thể ước lượng tác động khi thay đổi môi trường, dependency hoặc cách phân shard.

Danh mục tạo ra một bản đồ vận hành của test suite. Nó không thay thế test code, report hay hệ thống quản lý defect; nó liên kết các nguồn đó bằng định danh ổn định để người dùng có thể tìm đúng thông tin.

## 2. Xác định đơn vị được lập danh mục

Không phải lúc nào mỗi dòng trong danh mục cũng tương ứng với một hàm test. Chọn mức hạt phù hợp với cách nhóm phân công và ra quyết định.

| Đơn vị | Khi phù hợp | Ví dụ |
|---|---|---|
| Test case | Cần owner, chi phí và lịch sử riêng cho từng tình huống | `orders.rejects_expired_coupon` |
| Test suite/file | Các test cùng mục đích, owner và cách chạy | `payments/refund_api.spec.ts` |
| Test group/capability | Nhiều suite tạo thành một năng lực kiểm thử | `checkout-critical-regression` |
| Job/pipeline stage | Muốn quản lý thời gian, tài nguyên và gate ở cấp CI | `pull-request-fast-checks` |

Một cách thực tế là lưu danh mục ở hai mức: **test group** để lập kế hoạch và **test case** cho các test có rủi ro, chi phí hoặc độ tin cậy khác biệt đáng kể. Các test đơn giản có thể được quản lý theo suite; test trọng yếu hoặc flaky cần định danh riêng. Tránh tạo một mục cho từng assertion nếu việc đó không giúp quyết định vận hành tốt hơn.

Mỗi mục cần một `test_id` ổn định, không phụ thuộc hoàn toàn vào tên file hoặc dòng code. Khi test được đổi tên hoặc di chuyển, giữ ID và cập nhật đường dẫn. Nếu test bị chia hoặc hợp nhất, ghi quan hệ thay thế để lịch sử không bị đứt.

## 3. Phân loại test theo mục đích

Mục đích mô tả rủi ro hoặc câu hỏi mà test giúp xác minh. Một test có thể có một mục đích chính và nhiều mục đích phụ, nhưng nên chọn mục đích chính để báo cáo nhất quán.

| Mục đích | Câu hỏi cần trả lời | Ví dụ test |
|---|---|---|
| Xác minh logic | Quy tắc hoặc phép tính có đúng không? | Tính thuế, áp dụng discount, kiểm tra điều kiện biên |
| Xác minh tích hợp | Các thành phần có phối hợp đúng không? | Service ghi database và phát event |
| Xác minh contract/tương thích | Producer và consumer có tuân thủ giao diện không? | API schema, event version, backward compatibility |
| Hồi quy nghiệp vụ | Thay đổi mới có làm hỏng hành vi đã có không? | Checkout, refund, fulfillment |
| Smoke/health | Hệ thống có khởi động và thực hiện được luồng tối thiểu không? | Health endpoint, đăng nhập, tạo bản ghi thử |
| Bảo mật | Quyền và biên tin cậy có được thực thi đúng không? | Authorization, input validation, secret handling |
| Hiệu năng/tải | Hệ thống đáp ứng thời gian và thông lượng yêu cầu không? | Latency p95, throughput, tải đồng thời |
| Khả năng phục hồi | Hệ thống phản ứng ra sao khi dependency lỗi? | Retry, timeout, circuit breaker, failover |
| Tương thích môi trường | Hành vi có đúng trên nền tảng hỗ trợ không? | OS, runtime, browser, database matrix |
| Dữ liệu/toàn vẹn | Dữ liệu được lưu, chuyển đổi và đối soát đúng không? | Migration, constraint, reconciliation |
| Vận hành/triển khai | Artifact và cấu hình có thể triển khai an toàn không? | Deploy smoke, rollback, config validation |

Không dùng loại test (unit, integration, end-to-end) thay cho mục đích. “Integration” mô tả tầng/kỹ thuật thực thi; “xác minh contract” hoặc “bảo vệ thanh toán” mô tả lý do tồn tại. Hai chiều này bổ sung cho nhau.

## 4. Phân loại theo tầng và cách thực thi

Nên có trường riêng cho test level hoặc test type:

- **Unit:** kiểm tra logic nhỏ với dependency được kiểm soát.
- **Component:** kiểm tra một thành phần cùng dependency cục bộ hoặc giả lập.
- **Contract:** kiểm tra giao diện giữa producer và consumer.
- **Integration:** kiểm tra phối hợp với database, queue, API hoặc dịch vụ phụ trợ.
- **End-to-end:** kiểm tra luồng qua nhiều thành phần từ góc nhìn người dùng hoặc hệ thống.
- **Non-functional:** kiểm tra hiệu năng, tải, bảo mật, khả năng phục hồi, tương thích hoặc khả năng truy cập.
- **Operational:** kiểm tra deploy, health, rollback, migration và quan sát hệ thống.

Một test có thể vừa là integration test vừa phục vụ mục đích hồi quy dữ liệu. Danh mục nên ghi cả hai thay vì buộc chọn một nhãn duy nhất. Việc phân loại giúp nhóm dự đoán chi phí và xác định tầng phù hợp khi có defect.

## 5. Các trường thông tin cốt lõi của danh mục

Danh mục cần đủ thông tin để người khác hiểu test mà không phải lần theo nhiều hệ thống. Có thể chia metadata thành các nhóm sau:

| Nhóm | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | `test_id`, `name`, `suite_id`, `module_id`, `source_path` | Tìm đúng test và chủ sở hữu chức năng |
| Mục đích | `primary_purpose`, `secondary_purposes`, `test_level`, `risk_covered` | Hiểu test bảo vệ điều gì |
| Ownership | `primary_owner`, `owning_team`, `backup_owner`, `component_owner` | Phân công điều tra và bảo trì |
| Phạm vi chạy | `triggers`, `required_environments`, `shard_group`, `release_gate` | Biết test chạy khi nào và ở đâu |
| Dependency | `services`, `datasets`, `secrets_ref`, `external_dependencies` | Chuẩn bị và cô lập môi trường |
| Chi phí | `duration_p50`, `duration_p95`, `frequency`, `runner_class`, `resource_profile` | Ước lượng thời gian và tài nguyên |
| Độ tin cậy | `first_pass_rate`, `retry_rate`, `flake_history`, `last_failure` | Đánh giá tín hiệu test |
| Bằng chứng | `report_ref`, `dashboard_ref`, `defect_refs`, `runbook_ref` | Truy vết kết quả và cách xử lý |
| Trạng thái | `lifecycle_status`, `quarantine_until`, `last_reviewed` | Quản lý vòng đời |
| Quản trị | `created_at`, `updated_at`, `review_due`, `metadata_version` | Theo dõi tính mới và chất lượng metadata |

Không nhất thiết phải điền mọi trường cho mọi test ngay từ đầu. Hãy xác định tập trường bắt buộc tối thiểu và trường bắt buộc bổ sung theo loại test. Ví dụ, test end-to-end phụ thuộc dịch vụ ngoài cần khai báo dependency và cách cấp credential; test unit thuần có thể không cần thông tin môi trường phụ trợ.

## 6. Gắn người phụ trách rõ ràng

Owner là người hoặc vai trò chịu trách nhiệm giữ test có giá trị và có thể vận hành. Owner không nhất thiết là người viết test ban đầu. Khi có defect hoặc test fail, owner điều phối điều tra, xác định phạm vi ảnh hưởng, cập nhật test và bảo đảm bằng chứng được lưu.

Nên phân biệt:

- **Primary owner:** đầu mối chịu trách nhiệm chính cho test hoặc suite.
- **Owning team:** nhóm sở hữu module/nghiệp vụ mà test bảo vệ.
- **Backup owner:** người có thể tiếp nhận khi primary owner vắng mặt.
- **Component owner:** người/nhóm sở hữu thành phần sản phẩm mà test tương tác.
- **Platform owner:** đầu mối cho runner, CI, môi trường hoặc dịch vụ kiểm thử khi cần.

Một test có thể do QA viết nhưng thuộc nghiệp vụ của nhóm Payments. Khi đó, QA có thể quản lý chất lượng test, còn Payments chịu trách nhiệm về yêu cầu và hành vi sản phẩm. Phân vai rõ giúp tránh tình trạng test fail bị chuyển qua lại giữa các nhóm.

| Hoạt động | Test owner | Owning team | Platform/CI | QA/Test lead |
|---|---|---|---|---|
| Xác định mục đích và phạm vi | Thực hiện | Xác nhận nghiệp vụ | Tham vấn | Review |
| Sửa assertion/fixture | Thực hiện | Hỗ trợ | Khi liên quan môi trường | Theo dõi |
| Sửa defect sản phẩm | Cung cấp bằng chứng | Chịu trách nhiệm | Hỗ trợ nếu liên quan | Điều phối xác minh |
| Sửa runner/pipeline | Cung cấp run ID và triệu chứng | Tham vấn | Chịu trách nhiệm | Theo dõi tác động |
| Review chi phí và độ tin cậy | Cung cấp dữ liệu | Ưu tiên | Cung cấp tài nguyên | Tổng hợp và đề xuất |
| Xóa/thay thế test | Đề xuất và chuẩn bị bằng chứng | Phê duyệt rủi ro nghiệp vụ | Tham vấn | Review theo chính sách |

Với suite trọng yếu, tránh để chỉ một cá nhân nắm toàn bộ cách chạy và xử lý. Có tài liệu runbook và backup owner để bảo đảm khả năng vận hành liên tục.

## 7. Ghi mục đích và rủi ro được bảo vệ

Mục đích không nên chỉ ghi “test regression” hoặc “test API”. Hãy mô tả hành vi hoặc rủi ro cụ thể.

Ví dụ:

- Chưa rõ: “Kiểm tra thanh toán”.
- Rõ hơn: “Xác minh webhook thanh toán trùng không tạo hai giao dịch ghi nhận cho cùng một order”.
- Chưa rõ: “Test database”.
- Rõ hơn: “Xác minh migration thêm constraint không làm mất các đơn hàng lịch sử có trạng thái đã hủy”.
- Chưa rõ: “UI test”.
- Rõ hơn: “Xác minh người dùng không có quyền quản trị không thể truy cập trang quản lý tài khoản”.

Liên kết test với requirement, risk ID, user story, API contract hoặc control bảo mật nếu có. Một test có thể bảo vệ nhiều yêu cầu; ghi quan hệ này để khi yêu cầu thay đổi, nhóm biết test nào cần review.

## 8. Ghi rõ lịch và điều kiện chạy

Danh mục nên mô tả trigger thay vì chỉ ghi “chạy tự động”:

| Trigger | Ví dụ phạm vi |
|---|---|
| Pull request | Fast unit, lint, contract quan trọng và test lân cận |
| Merge vào nhánh chính | Integration, migration và regression cốt lõi |
| Nightly/scheduled | Full regression, compatibility matrix, test chậm hoặc tải nhẹ |
| Trước release | Test bắt buộc, security, compatibility và end-to-end trọng yếu |
| Sau deploy | Smoke, health, synthetic và kiểm tra migration |
| On demand | Điều tra defect, benchmark hoặc kiểm tra chuyên biệt |

Ghi cả điều kiện không chạy, ví dụ chỉ áp dụng cho Linux, chỉ chạy khi schema thay đổi hoặc cần dịch vụ sandbox. Nếu test không chạy do điều kiện, report phải thể hiện `not applicable` hoặc `not run` theo đúng nghĩa, không tự động tính là pass.

Nếu test chạy trên nhiều môi trường, liệt kê các tổ hợp bắt buộc và mức độ quan trọng. Tránh ghi một nhãn chung như `all platforms` nếu không có manifest hoặc ma trận xác định được nền tảng thực tế.

## 9. Đo chi phí thực thi

Chi phí của test không chỉ là thời lượng. Một test chạy 30 giây trên runner nhỏ có thể rẻ hơn test chạy 10 giây trên runner lớn, hoặc test nhanh nhưng khởi động dịch vụ tốn kém.

Các thành phần cần xem xét:

- **Runner time:** thời gian CPU/runner được giữ, bao gồm setup và teardown nếu được tính phí.
- **Concurrency cost:** số worker đồng thời và năng lực bị chiếm dụng trong khoảng thời gian đó.
- **Service cost:** database, container, sandbox, browser grid hoặc môi trường tạm được cấp.
- **Storage and artifact:** dung lượng log, video, trace, report và thời gian lưu.
- **Network/API usage:** request đến dịch vụ có quota hoặc tính phí.
- **Maintenance effort:** thời gian viết, cập nhật, điều tra, sửa flaky và chăm sóc fixture.
- **Opportunity cost:** thời gian pipeline dài làm chậm review, merge hoặc phản hồi của developer.

Nên đo p50 và p95 duration thay vì chỉ lấy trung bình. p50 mô tả lần chạy điển hình; p95 giúp phát hiện đuôi thời gian dài và các lần chạy bất thường. Ghi rõ khoảng thời gian đo và số lượng mẫu.

## 10. Ước lượng chi phí CI

Với một test hoặc nhóm test, có thể ước lượng runner cost theo công thức:

\[
\text{Runner cost} = \text{Runs per period} \times \text{Runner time per run} \times \text{Unit rate}
\]

Nếu có nhiều loại runner hoặc job, tính riêng từng loại rồi cộng lại. Runner time cần dùng đơn vị nhất quán, ví dụ phút runner hoặc core-minute; unit rate lấy từ bảng giá hoặc cơ chế phân bổ chi phí nội bộ.

Ví dụ minh họa: một suite chạy 200 lần mỗi tháng, mỗi lần chiếm 8 phút trên runner có đơn giá nội bộ 0,04 đơn vị tiền/phút:

\[
200 \times 8 \times 0.04 = 64
\]

Chi phí runner ước tính là 64 đơn vị tiền mỗi tháng, chưa tính database, artifact, network và công bảo trì. Nếu suite chạy trên bốn runner song song trong 8 phút, thời gian wall-clock có thể vẫn là 8 phút nhưng tổng runner time có thể gần 32 phút. Phải dùng cách tính mà nền tảng CI thực sự tính phí.

Với dịch vụ dùng chung, phân bổ theo mức sử dụng có thể không chính xác tuyệt đối. Ghi rõ đây là số đo trực tiếp hay ước lượng theo tỷ lệ để tránh so sánh các con số có phương pháp khác nhau.

## 11. Đo chi phí bảo trì và chi phí của độ không ổn định

Một test có thể rẻ khi chạy nhưng đắt khi bảo trì. Theo dõi:

- Số lần test cần sửa sau thay đổi sản phẩm.
- Thời gian điều tra mỗi lần fail.
- Số lần retry và số lần quarantine.
- Thời gian cập nhật fixture, mock, test data và môi trường.
- Số defect lọt qua vì test thiếu hoặc không đáng tin.
- Thời gian owner dành cho việc chăm sóc test trong mỗi chu kỳ.

Có thể dùng một mô hình ước lượng:

\[
\text{Total cost} = \text{Execution cost} + \text{Service/storage cost} + \text{Maintenance cost}
\]

Maintenance cost có thể ước lượng bằng số giờ công nhân với đơn giá nội bộ hoặc quy đổi thành effort points theo cách tổ chức đang dùng. Không nên trộn chi phí tiền tệ với giờ công mà không ghi cách quy đổi.

Flaky test tạo thêm chi phí do retry, điều tra false alarm và giảm niềm tin vào pipeline. Đo riêng retry-pass rate, số incident do test, thời gian triage và tuổi quarantine. Không dùng tỷ lệ pass cuối cùng làm chỉ số duy nhất vì retry có thể làm một suite trông ổn định hơn thực tế.

## 12. So sánh chi phí với giá trị bảo vệ

Chi phí cao không tự động có nghĩa test nên bị xóa. Một test end-to-end tốn kém có thể bảo vệ luồng thanh toán trọng yếu; một unit test rẻ nhưng trùng lặp có thể ít giá trị bổ sung. Quyết định cần xét cả rủi ro được bao phủ và khả năng phát hiện.

| Giá trị bảo vệ | Chi phí thấp | Chi phí cao |
|---|---|---|
| Cao | Giữ và đưa vào gate phù hợp; ưu tiên bảo trì | Tối ưu hoặc phân tầng nhưng giữ bằng chứng cho luồng trọng yếu |
| Trung bình | Duy trì nếu có giá trị phát hiện rõ | Xem xét giảm tần suất, rút gọn setup hoặc thay tầng test |
| Thấp/trùng lặp | Hợp nhất hoặc loại bỏ sau review | Ưu tiên thay thế bằng test rẻ hơn hoặc xóa có căn cứ |

Đánh giá giá trị dựa trên requirement, risk coverage, defect history, mức độ độc lập của test và khả năng phát hiện lỗi. Không lấy code coverage làm thước đo duy nhất. Một test có thể chạy qua nhiều dòng code nhưng không có assertion có ý nghĩa; ngược lại, một contract test ngắn có thể bảo vệ một ranh giới quan trọng.

## 13. Ví dụ một mục trong test catalog

Một bản ghi minh họa dạng YAML:

```yaml
test_id: payments.refund.idempotent_webhook
name: Duplicate refund webhook is processed once
module_id: payments
suite_id: payment-regression
source_path: tests/payments/refund-webhook.spec.ts

classification:
  primary_purpose: business_regression
  secondary_purposes: [data_integrity, resilience]
  test_level: integration
  risk_covered: duplicate webhook must not create duplicate refunds

ownership:
  primary_owner: qa-payments-owner
  owning_team: payments
  backup_owner: qa-platform-backup
  component_owner: payments-service-owner

execution:
  triggers: [pull_request_when_payments_changes, main, nightly]
  required_environments: [linux-node22-postgres16]
  dependencies: [postgres, message-broker, payment-sandbox-stub]
  parallel_safe: true
  data_strategy: isolated_order_per_run

cost:
  duration_p50_seconds: 18
  duration_p95_seconds: 31
  runs_per_month: 180
  runner_class: medium
  estimated_runner_minutes_per_month: 54
  maintenance_effort: medium

reliability:
  first_pass_rate_30d: 0.99
  retry_pass_count_30d: 1
  quarantine_status: QUARANTINED

references:
  requirement: PAY-REQ-142
  runbook: docs/testing/payments.md
  report_dashboard: internal-test-dashboard/payments
  defect_refs: [QA-1842]

lifecycle:
  status: active
  last_reviewed: 2026-12-01
  review_due: 2027-01-01
```

Đây là ví dụ cấu trúc, không phải schema bắt buộc. Giá trị `estimated_runner_minutes_per_month` phải được tính từ dữ liệu thật và cần thống nhất việc có tính setup/teardown hay không. `quarantine_status` trong ví dụ cho thấy trạng thái cần được phản ánh riêng; nếu test đang quarantine, manifest quản lý quarantine phải cung cấp owner, lý do, deadline, mitigation và exit criteria đầy đủ.

## 14. Tạo danh mục theo từng bước

Không cần dừng phát triển để lập danh mục toàn bộ repository trong một lần. Có thể triển khai theo từng đợt:

1. **Xác định phạm vi:** chọn module hoặc pipeline có chi phí, rủi ro hoặc số lượng test lớn.
2. **Khám phá test:** quét framework, file test, annotation, tag, CI job và report để tạo danh sách ban đầu.
3. **Chuẩn hóa định danh:** gán test ID, module, suite và đường dẫn nguồn ổn định.
4. **Phân loại mục đích/tầng:** ghi rủi ro được bảo vệ và cách thực thi.
5. **Gắn ownership:** xác định primary owner, owning team và backup.
6. **Thu thập dữ liệu chạy:** lấy trigger, môi trường, dependency, thời lượng, tần suất, retry và lịch sử fail.
7. **Ước lượng chi phí:** dùng runner usage, service usage, storage và effort bảo trì.
8. **Review chất lượng danh mục:** kiểm tra trường thiếu, owner không còn hoạt động, test trùng hoặc metadata mâu thuẫn.
9. **Tích hợp vào quy trình:** yêu cầu cập nhật catalog khi thêm, đổi, chuyển hoặc xóa test.
10. **Theo dõi và cải tiến:** review định kỳ theo chi phí, rủi ro, độ tin cậy và thay đổi sản phẩm.

Nguồn tự động có thể lấy được đường dẫn, thời lượng, trạng thái và lịch chạy; mục đích, rủi ro, owner và giá trị bảo vệ thường cần nhóm xác nhận. Không tự suy ra owner chỉ từ người commit gần nhất vì người đó có thể chỉ thực hiện một thay đổi tình cờ.

## 15. Duy trì chất lượng metadata

Danh mục chỉ hữu ích nếu dữ liệu còn đúng. Đặt quy tắc validation cho các trường bắt buộc và rà soát định kỳ:

- `test_id` phải duy nhất và ổn định.
- `primary_purpose`, `test_level`, `module_id` phải thuộc taxonomy được thống nhất.
- Test đang active phải có owner và đường dẫn nguồn hợp lệ.
- Test thuộc release gate phải khai báo trigger và môi trường bắt buộc.
- Test có dependency ngoài phải mô tả cách chuẩn bị và cách xử lý khi dependency lỗi.
- Test quarantine phải liên kết manifest quarantine có deadline và phê duyệt.
- Chi phí phải ghi đơn vị, khoảng thời gian và nguồn đo.
- Metadata cũ phải có ngày review hoặc cảnh báo stale.

Khi test được đổi tên hoặc di chuyển, cập nhật catalog cùng pull request. Khi owner đổi nhóm, chuyển giao cả runbook và ticket đang mở. Khi test bị xóa, ghi trạng thái retired và test thay thế nếu có; không để một ID biến mất khỏi lịch sử mà không có dấu vết.

## 16. Quy trình review test mới và thay đổi test

Mỗi test mới hoặc thay đổi quan trọng nên cập nhật danh mục cùng với mã nguồn. Review có thể hỏi:

- Test bảo vệ requirement hoặc rủi ro nào?
- Vì sao chọn tầng test này thay vì tầng khác?
- Test có độc lập, deterministic và an toàn khi chạy song song không?
- Dependency, dữ liệu, seed và cleanup đã được mô tả chưa?
- Test chạy ở pipeline và môi trường nào?
- Owner và backup owner là ai?
- Thời lượng dự kiến và chi phí tài nguyên là bao nhiêu?
- Report và bằng chứng được lưu ở đâu?
- Điều kiện nào khiến test cần được review hoặc retire?

Không cần bắt buộc mọi test unit phải có phân tích chi phí chi tiết. Có thể dùng mức metadata theo rủi ro: test trọng yếu, chậm, flaky, phụ thuộc nhiều dịch vụ hoặc nằm trong release gate cần thông tin đầy đủ hơn.

## 17. Dùng danh mục để tối ưu test suite

Khi có dữ liệu, nhóm có thể tìm các cơ hội:

- **Test trùng lặp:** nhiều test cùng xác minh một hành vi ở cùng tầng nhưng không tăng độ bao phủ đáng kể.
- **Test quá đắt:** thời gian p95, runner time hoặc service cost cao bất thường.
- **Test không ổn định:** retry-pass, flaky history hoặc quarantine kéo dài.
- **Test không có owner:** không rõ ai xử lý khi fail.
- **Test không có mục đích rõ:** không liên kết requirement/risk hoặc không còn phản ánh hành vi hiện tại.
- **Khoảng trống kiểm thử:** rủi ro quan trọng không có test hoặc chỉ có test ở tầng không phù hợp.
- **Lịch chạy không hợp lý:** test dài chạy trên mọi pull request dù chỉ cần nightly, hoặc test trọng yếu chỉ chạy theo lịch quá thưa.

Biện pháp tối ưu có thể gồm hợp nhất test trùng, chuyển kiểm tra xuống tầng rẻ hơn, chia suite, cải thiện fixture, dùng dữ liệu riêng, cache hợp lý, thay dependency không cần thiết bằng stub ở tầng phù hợp hoặc điều chỉnh tần suất. Không bỏ test chỉ vì chậm trước khi đánh giá rủi ro mà test đang bảo vệ.

## 18. Quyết định giữ, sửa, chuyển tầng hoặc retire

Danh mục giúp đưa ra quyết định có căn cứ theo vòng đời:

| Quyết định | Khi phù hợp | Điều kiện cần ghi nhận |
|---|---|---|
| Giữ nguyên | Test có giá trị, ổn định và chi phí hợp lý | Owner, mục đích, trigger và review date |
| Sửa/ổn định hóa | Test flaky, phụ thuộc thứ tự hoặc dữ liệu không độc lập | Nguyên nhân, defect, exit criteria và bằng chứng sau sửa |
| Tối ưu | Test có setup, thời gian hoặc tài nguyên cao | Baseline trước/sau và bảo đảm độ bao phủ không giảm |
| Chuyển tầng | Test đang xác minh hành vi ở tầng quá đắt hoặc quá giòn | Lý do, test thay thế và phạm vi rủi ro |
| Thay thế | Có test khác rõ ràng hơn hoặc ổn định hơn | Mapping từ test cũ sang test mới và bằng chứng tương đương |
| Retire | Requirement đã bỏ, chức năng không còn hoặc test không còn giá trị | Phê duyệt owner, liên kết thay đổi yêu cầu và ngày retire |

Trước khi retire, xác minh test không còn là gate bắt buộc, không phải bằng chứng duy nhất cho một yêu cầu hoặc kiểm soát bảo mật, và không được job khác gọi gián tiếp. Xóa test là thay đổi phạm vi bảo vệ; cần review tương ứng.

## 19. Chỉ số quản lý danh mục

Dashboard nên hỗ trợ theo dõi cả chất lượng metadata và chất lượng test:

| Chỉ số | Ý nghĩa | Câu hỏi quản lý |
|---|---|---|
| Catalog completeness | Tỷ lệ mục có đủ trường bắt buộc | Có test nào không có owner, mục đích hoặc trigger? |
| Owner coverage | Tỷ lệ test active có primary và backup owner phù hợp | Ai sẽ xử lý khi test fail hoặc owner vắng mặt? |
| Purpose coverage | Tỷ lệ rủi ro/requirement trọng yếu có test liên kết | Có khoảng trống kiểm thử nào? |
| Execution cost | Runner/service/storage cost theo suite hoặc module | Suite nào tiêu thụ nhiều tài nguyên nhất? |
| Maintenance effort | Thời gian chăm sóc và triage | Test nào tốn công bảo trì vượt giá trị? |
| First-pass rate | Tỷ lệ execution pass ở lần đầu | Tín hiệu của suite có đáng tin không? |
| Retry/quarantine rate | Tỷ lệ test cần retry hoặc cách ly | Flaky test có đang tích lũy không? |
| p50/p95 duration | Thời gian điển hình và đuôi thời gian | Job nào làm chậm pipeline? |
| Stale metadata | Mục quá hạn review hoặc tham chiếu hỏng | Danh mục có còn phản ánh thực tế? |
| Retired/replaced traceability | Tỷ lệ test nghỉ có liên kết thay thế hoặc lý do | Có mất lịch sử bảo vệ yêu cầu không? |

Không tối ưu một chỉ số riêng lẻ. Tăng first-pass rate bằng cách bỏ test khó có thể làm giảm coverage; giảm runner cost bằng cách chuyển mọi test sang nightly có thể làm lỗi được phát hiện muộn. Đọc số liệu cùng mục đích, rủi ro và chất lượng phát hiện.

## 20. Ví dụ lập kế hoạch bảo trì theo danh mục

Giả sử module Payments có 420 test: 260 unit, 80 component/integration, 55 contract và 25 end-to-end. Danh mục cho thấy 18 test không có owner backup, 12 test có p95 duration cao, 9 test có retry-pass trong 30 ngày và 4 test đang quarantine.

Nhóm có thể ưu tiên theo thứ tự:

1. Review bốn test quarantine để xác nhận owner, deadline, mitigation và tác động release gate.
2. Gắn backup owner cho 18 test, ưu tiên test thuộc thanh toán và dữ liệu giao dịch.
3. Phân tích 9 test retry-pass theo run, môi trường và dependency để tìm flaky behavior.
4. Đo 12 test chậm theo setup, service wait và thời gian thực thi; tối ưu nhóm có chi phí cao và giá trị phát hiện thấp.
5. So sánh coverage với risk register để phát hiện luồng thanh toán quan trọng chưa có test phù hợp.
6. Cập nhật catalog và chạy lại baseline sau mỗi thay đổi.

Các con số trên chỉ là ví dụ. Nhóm không nên ưu tiên test chỉ dựa trên thời gian dài hoặc số lần fail; cần xét mức độ quan trọng, khả năng phát hiện defect và rủi ro nếu bỏ kiểm tra.

## 21. Checklist xây dựng và duy trì test catalog

- [ ] Mỗi test hoặc nhóm test có định danh ổn định và đường dẫn nguồn.
- [ ] Mục đích chính, mục đích phụ và risk/requirement được ghi rõ.
- [ ] Tầng test và cách thực thi được phân loại riêng với mục đích.
- [ ] Có primary owner, owning team và backup phù hợp.
- [ ] Trigger, pipeline, môi trường và điều kiện không áp dụng được mô tả.
- [ ] Dependency, dữ liệu, seed, isolation và cleanup được ghi nhận khi cần.
- [ ] Có p50/p95 duration, tần suất chạy và nguồn đo chi phí.
- [ ] Retry, flaky history, quarantine và report được liên kết.
- [ ] Đơn vị chi phí, kỳ đo và phương pháp ước lượng được nêu rõ.
- [ ] Test mới hoặc thay đổi quan trọng cập nhật catalog trong cùng review.
- [ ] Metadata bắt buộc được kiểm tra tự động và mục stale được cảnh báo.
- [ ] Có lịch review theo mức rủi ro và chi phí.
- [ ] Quyết định giữ, sửa, tối ưu, chuyển tầng, thay thế hoặc retire có bằng chứng.
- [ ] Test retire vẫn có lịch sử và liên kết tới thay đổi hoặc test thay thế.

Danh mục test biến test suite từ một tập file khó quản lý thành tài sản có mục đích, chủ sở hữu và chi phí có thể nhìn thấy. Khi mỗi test được liên kết với rủi ro cần bảo vệ, người chịu trách nhiệm, điều kiện chạy và dữ liệu vận hành, nhóm có thể chọn đúng test cho từng pipeline, xử lý lỗi nhanh hơn và đầu tư bảo trì vào những kiểm tra mang lại giá trị cao nhất.

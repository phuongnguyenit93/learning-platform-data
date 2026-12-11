# Đưa test bị cách ly hoặc chạy lại vào báo cáo một cách rõ ràng

Một test flaky có thể fail ở lần chạy đầu rồi pass khi chạy lại. Một test khác có thể được đưa vào quarantine vì đang có lỗi đã biết và không còn được phép chặn pipeline chính. Nếu báo cáo chỉ hiển thị trạng thái cuối là `PASSED`, người đọc sẽ không biết test đã fail trước đó. Nếu bỏ test quarantined khỏi report, nhóm phát triển mất khả năng theo dõi rủi ro còn tồn tại. Nếu đánh dấu mọi test quarantine là `SKIPPED`, báo cáo lại không phân biệt được test đã được chạy để quan sát với test thực sự không chạy.

Báo cáo cần giữ riêng **kết quả thực thi**, **lịch sử attempt** và **quyết định policy**. Một test có thể được chạy, fail rồi pass sau retry; đồng thời nó có thể đang ở trạng thái quarantined và không chặn release gate. Ba thông tin đó cùng đúng và cần được thể hiện cùng lúc.

## 1. Phân biệt test result, attempt và quarantine

Các khái niệm có liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Test case | Kịch bản kiểm thử logic trong suite. | `checkout.payment.declined-card` |
| Invocation | Một lần gọi test case với bộ dữ liệu/tham số cụ thể trong một run. | Test thẻ bị từ chối với `case_key=visa-07`. |
| Attempt | Một lần thực thi invocation. | Lần đầu timeout, lần hai pass. |
| Retry | Quyết định thực thi thêm attempt sau một kết quả/lỗi trước đó. | Tự động chạy lại sau lỗi hạ tầng tạm thời. |
| Rerun | Yêu cầu chạy lại test hoặc run; có thể là retry trong cùng run hoặc một run mới. | Người dùng chọn “rerun failed tests” sau khi pipeline kết thúc. |
| Quarantine | Disposition/policy tạm thời làm thay đổi cách test tham gia quality gate. | Test vẫn chạy để thu thập dữ liệu nhưng không chặn pipeline chính. |
| Disabled | Test bị tắt có chủ đích và không được lập lịch thực thi. | Tạm ngưng một test không còn phù hợp với feature đã bỏ. |
| Skipped | Test được phát hiện nhưng không chạy do điều kiện skip. | Thiếu capability hoặc điều kiện tiền đề. |
| Not run | Invocation dự kiến nhưng không có attempt thực thi. | Worker mất trước khi nhận work item. |

Điểm quan trọng: **quarantine không phải là một execution result**. Quarantine mô tả cách tổ chức xử lý test trong pipeline. Test quarantined vẫn có thể `PASSED`, `FAILED`, `ERROR`, `TIMEOUT` hoặc `NOT_RUN` tùy lần chạy thực tế.

Tương tự, retry không phải một test case mới. Các attempt của cùng invocation cần được liên kết để report có thể cho biết lần đầu đã xảy ra điều gì và kết quả cuối được xác định ra sao.

## 2. Mô hình báo cáo nhiều chiều

Thay vì dùng một field `status` cho tất cả ý nghĩa, nên tách ít nhất ba chiều:

1. **Execution status:** điều gì xảy ra trong lần thực thi hoặc invocation.
2. **Disposition:** test đang thuộc nhóm policy nào, ví dụ bình thường, quarantined hoặc disabled.
3. **Gate effect:** kết quả đó có ảnh hưởng tới gate nào và theo quy tắc nào.

Một mô hình có thể dùng các giá trị sau:

| Field | Giá trị ví dụ | Ý nghĩa |
|---|---|---|
| `execution_status` | `PASSED`, `FAILED`, `ERROR`, `TIMEOUT`, `SKIPPED`, `NOT_RUN` | Kết quả thực thi quan sát được. |
| `disposition` | `NORMAL`, `QUARANTINED`, `DISABLED` | Cách test được quản lý trong suite. |
| `gate_effect` | `BLOCKING`, `NON_BLOCKING`, `NOT_EVALUATED` | Ảnh hưởng của kết quả tới gate cụ thể. |
| `resolution` | `PASSED_FIRST_ATTEMPT`, `PASSED_AFTER_RETRY`, `FAILED_AFTER_RETRIES`, `INCOMPLETE` | Kết quả invocation sau khi xét lịch sử attempt. |
| `flaky_signal` | `true`, `false`, `unknown` | Có dấu hiệu kết quả không ổn định hay chưa đủ dữ liệu. |

`gate_effect` phải được tính từ disposition, suite policy và loại gate. Không nên ghi cứng `NON_BLOCKING` vào execution result vì một test có thể không chặn gate release nhưng vẫn chặn gate quarantine-health hoặc gate nightly.

### 2.1. Ví dụ cùng một kết quả, nhiều chiều

| Test | Execution | Disposition | Gate effect | Resolution |
|---|---|---|---|---|
| Payment happy path | `PASSED` | `NORMAL` | `BLOCKING` | `PASSED_FIRST_ATTEMPT` |
| Legacy export | `FAILED` | `QUARANTINED` | `NON_BLOCKING` cho release gate | `FAILED_AFTER_RETRIES` |
| Search with no index | `NOT_RUN` | `QUARANTINED` | `NOT_EVALUATED` | `INCOMPLETE` |
| Mobile viewport | `SKIPPED` | `NORMAL` | Theo skip policy | `SKIPPED` |
| Retry payment | `PASSED` | `NORMAL` | `BLOCKING` | `PASSED_AFTER_RETRY` |

Nhờ tách chiều, báo cáo không phải biến test quarantined thành pass hoặc skip để pipeline xanh. Người đọc vẫn thấy lỗi thực tế và hiểu tại sao lỗi đó không chặn gate cụ thể.

## 3. Quy định rõ trạng thái execution

Nên có danh mục trạng thái thống nhất giữa test runner, reporter và aggregator:

| Trạng thái | Khi nào dùng | Có phải test đã chạy? |
|---|---|---|
| `PASSED` | Assertion và bước kiểm tra hoàn tất thành công. | Có |
| `FAILED` | Assertion hoặc expected behavior không đạt. | Có |
| `ERROR` | Exception/setup/harness error khiến invocation không hoàn tất bình thường. | Có thể có |
| `TIMEOUT` | Attempt vượt deadline được cấu hình. | Có |
| `SKIPPED` | Framework xác định điều kiện skip và không chạy test body. | Không |
| `NOT_RUN` | Invocation nằm trong manifest nhưng chưa có attempt. | Không |
| `CANCELLED` | Attempt bị hủy bởi người dùng/orchestrator/CI. | Có thể đã bắt đầu |
| `INFRA_ERROR` | Hạ tầng làm kết quả không thể kết luận. | Có thể có |

Không dùng `SKIPPED` cho test bị loại khỏi selection do quarantine nếu hệ thống có thể biểu diễn `NOT_RUN` và disposition riêng. Nếu framework chỉ phát `skipped`, cần thêm reason rõ như `QUARANTINE_EXCLUDED` để report không nhầm với skip do điều kiện test.

## 4. Quarantine là policy có chủ sở hữu và thời hạn

Quarantine là biện pháp vận hành tạm thời để test không ổn định không làm pipeline chính bị tắc trong khi nhóm vẫn điều tra. Nó không phải cách đóng defect hoặc xóa test khỏi phạm vi chất lượng.

Một mục quarantine nên có tối thiểu:

- `test_case_id` hoặc pattern có phạm vi giới hạn.
- Lý do quarantine và phân loại nguyên nhân hiện biết.
- Link defect/issue để theo dõi sửa chữa.
- Owner chịu trách nhiệm xử lý.
- Người phê duyệt nếu policy yêu cầu.
- `created_at`, `expires_at` và thời điểm review gần nhất.
- Scope áp dụng: branch, suite, environment hoặc pipeline nào.
- Hành vi thực thi: vẫn chạy non-blocking hay tạm không lập lịch.
- Tiêu chí đưa test trở lại gate bình thường.

Không quarantine cả class hoặc cả suite nếu chỉ một invocation có vấn đề, trừ khi có bằng chứng cho thấy phạm vi lỗi bao trùm toàn bộ nhóm.

### 4.1. Phân biệt các cách xử lý

| Cách xử lý | Test có được chạy? | Có xuất hiện trong report? | Gate chính |
|---|---|---|---|
| Quarantine nhưng vẫn chạy | Có | Có, với disposition `QUARANTINED` | Thường non-blocking; có gate theo dõi riêng. |
| Quarantine và tách sang lane riêng | Có, ở lane riêng | Có trong report quarantine và release roll-up | Không chặn gate release chính; có thể chặn gate health của quarantine lane. |
| Quarantine và tạm không chạy | Không | Vẫn phải xuất hiện từ manifest với `NOT_RUN`/reason | Non-blocking nhưng làm tăng missing/quarantine count. |
| Disabled | Không | Có trong inventory hoặc report với disposition `DISABLED` | Không được tính như test đã pass. |
| Skip theo điều kiện | Không | Có với `SKIPPED` và reason | Theo chính sách skip của suite. |

Nếu quarantine test vẫn chạy, hãy giữ kết quả thật. Nếu không chạy, ghi rõ `NOT_RUN` và lý do. Hai trường hợp không được gộp thành một số “quarantined pass”.

### 4.2. Entry criteria

Chỉ đưa test vào quarantine khi có bằng chứng và owner:

- Test tái hiện được flaky behavior hoặc có defect cụ thể ảnh hưởng khả năng chạy ổn định.
- Có lịch sử attempt/log/evidence đủ để mô tả vấn đề.
- Có issue được tạo hoặc defect hiện có được liên kết.
- Xác định chính xác test ID và môi trường chịu ảnh hưởng.
- Đánh giá rủi ro nếu bỏ test khỏi blocking gate.
- Có owner, expiry và tiêu chí review.
- Đã cân nhắc sửa fixture/test data/environment trước khi quarantine.

Một test fail một lần do regression xác định không tự động trở thành ứng viên quarantine. Quarantine không được dùng để làm giảm số failure hiển thị.

### 4.3. Exit criteria

Đưa test ra khỏi quarantine khi:

- Root cause đã được xử lý hoặc test được viết lại đúng semantics.
- Test pass ổn định qua số lần chạy và môi trường đã quy định.
- Không còn phụ thuộc không kiểm soát vào thứ tự, thời gian, dữ liệu hoặc tài nguyên dùng chung.
- Owner/QA xác nhận evidence và cập nhật issue.
- Quarantine registry được cập nhật, giữ lại lịch sử thời gian cách ly.

Không tự động bỏ quarantine chỉ vì một lần rerun pass. Một lần pass sau failure có thể là tín hiệu flaky chứ chưa chứng minh đã sửa xong.

## 5. Registry quarantine cần được quản lý như dữ liệu có vòng đời

Có thể quản lý quarantine trong file cấu hình version control hoặc service quản lý test metadata. Dù dùng cách nào, dữ liệu phải review được và có lịch sử thay đổi.

Ví dụ YAML:

```yaml
quarantine_version: 2
entries:
  - test_case_id: checkout.export.large-file
    disposition: QUARANTINED
    mode: RUN_NON_BLOCKING
    reason_code: FLAKY_EXTERNAL_DEPENDENCY
    issue: QA-1842
    owner: team-checkout
    created_at: "2026-12-01T09:00:00Z"
    expires_at: "2026-12-18T09:00:00Z"
    review_interval_days: 7
    exit_criteria:
      - dependency-fixture-isolated
      - stable-pass-in-ci

  - test_case_id: legacy.invoice.pdf-layout
    disposition: QUARANTINED
    mode: EXCLUDE_FROM_MAIN_LANE
    reason_code: KNOWN_PRODUCT_DEFECT
    issue: QA-1910
    owner: team-billing
    created_at: "2026-12-05T10:00:00Z"
    expires_at: "2026-12-19T10:00:00Z"
    review_interval_days: 7
    exit_criteria:
      - invoice-layout-fix-merged
      - compatibility-matrix-pass
```

Tên team, issue và ngày trong ví dụ chỉ minh họa. Registry thực tế cần schema validation, quy tắc timezone, owner hợp lệ và kiểm tra ngày hết hạn.

### 5.1. Không dùng wildcard quá rộng

Pattern như `**/*Payment*` có thể vô tình cách ly nhiều test mới. Nếu cần pattern, giới hạn theo module/tag, hiển thị danh sách test được match trong CI và yêu cầu review khi phạm vi match thay đổi.

### 5.2. Hết hạn không có nghĩa tự động pass

Khi `expires_at` tới hạn, entry cần chuyển thành `REVIEW_REQUIRED` hoặc làm quarantine gate fail theo policy. Không tự chuyển test về blocking nếu chưa xác nhận nguyên nhân đã xử lý; cũng không gia hạn vô thời hạn mà thiếu lý do và phê duyệt.

### 5.3. Theo dõi tuổi quarantine

Dashboard nên hiển thị số test đang quarantine, tuổi trung vị/lớn nhất, entry sắp hết hạn, entry quá hạn, owner và issue chưa đóng. Chỉ số tuổi giúp phát hiện quarantine tích tụ thành nợ kiểm thử.

## 6. Retry và rerun: giữ nguyên lịch sử attempt

Một invocation có thể có nhiều attempt. Không ghi đè kết quả attempt đầu bằng kết quả lần chạy lại.

Ví dụ:

| Attempt | Kết quả | Thời gian | Ghi chú |
|---:|---|---:|---|
| 1 | `FAILED` | 1.2 s | Assertion `expected=PAID`, `actual=PENDING`. |
| 2 | `PASSED` | 1.0 s | Chạy lại sau 2 giây. |

Kết quả invocation có thể được tổng hợp là `PASSED_AFTER_RETRY`, kèm `flaky_signal=true`. Báo cáo vẫn phải giữ attempt 1 là failed.

### 6.1. Phân biệt retry trong cùng run và rerun tạo run mới

| Hành động | Run ID | Invocation ID | Attempt ID | Cách thể hiện |
|---|---|---|---|---|
| Retry tự động trong cùng run | Giữ nguyên | Giữ nguyên | Tạo mới | Tăng attempt number. |
| Rerun một test sau khi job đã kết thúc, tạo run mới | Tạo mới | Tạo theo run mới, liên kết test gốc | Tạo mới | Ghi `rerun_of` hoặc `parent_run_id`. |
| Rerun toàn bộ suite | Tạo mới | Tạo lại manifest | Tạo mới | Một run mới, không sửa report cũ. |
| Gửi lại report do mất ACK | Giữ nguyên | Giữ nguyên | Giữ nguyên | Cùng event/result ID; aggregator deduplicate. |

Rerun sau khi sửa code là một run mới vì source revision có thể khác. Không trộn kết quả hai commit vào một run summary.

### 6.2. Ghi rõ lý do retry

Mỗi lần retry nên có `retry_reason`, ví dụ:

- `ASSERTION_FAILURE`: test assertion không đạt.
- `TRANSIENT_INFRA`: lỗi hạ tầng tạm thời được policy cho phép retry.
- `TIMEOUT`: attempt vượt deadline.
- `WORKER_LOST`: worker bị mất trước khi hoàn tất.
- `USER_REQUESTED`: người dùng chủ động yêu cầu rerun.
- `FLAKY_TRIAGE`: chạy lại để thu thập thêm bằng chứng.

Lý do retry phải đến từ quyết định orchestrator hoặc phân loại lỗi có thể kiểm chứng. Không đổi `FAILED` thành `TRANSIENT_INFRA` chỉ để cho phép retry.

### 6.3. Chỉ retry lỗi được policy cho phép

Không phải failure nào cũng nên retry:

- Assertion failure xác định có thể là regression; retry có thể che lỗi.
- `401`, `403`, `400` thường không phải lỗi transient.
- Lỗi mạng hoặc worker mất có thể retry nếu operation an toàn và policy cho phép.
- Timeout sau command có side effect cần idempotency key hoặc reconciliation trước khi chạy lại.
- Test bị deadlock cần thu diagnostics và có thể phải recycle worker trước retry.

Giới hạn số attempt và tổng retry budget. Retry vô hạn vừa che flaky behavior vừa làm suite kéo dài không kiểm soát.

## 7. Tính kết quả cuối của invocation

Aggregator nên tính final outcome từ attempt history theo policy được version hóa.

Một ví dụ policy:

| Lịch sử attempt | Final resolution | Flaky signal |
|---|---|---|
| Một attempt pass | `PASSED_FIRST_ATTEMPT` | `false` |
| Fail, sau đó pass | `PASSED_AFTER_RETRY` | `true` |
| Timeout, sau đó pass | `PASSED_AFTER_RETRY` | `true` |
| Tất cả attempt fail | `FAILED_AFTER_RETRIES` | Theo nguyên nhân/lịch sử |
| Tất cả attempt lỗi hạ tầng | `INFRA_INCONCLUSIVE` | `unknown` hoặc theo policy |
| Bị hủy trước khi có kết quả cuối | `CANCELLED`/`INCOMPLETE` | `unknown` |
| Không có attempt dù invocation được plan | `NOT_RUN`/`MISSING_RESULT` | `unknown` |

Không có một công thức duy nhất phù hợp mọi tổ chức. Cần định nghĩa precedence giữa assertion failure, infra error, timeout, cancellation và retry exhaustion. Ví dụ nếu attempt 1 fail assertion, attempt 2 fail do worker mất, không nên chỉ ghi “infra error” rồi làm mất assertion failure ban đầu.

### 7.1. Giữ first result, final result và history

Mỗi invocation nên có:

- `first_attempt_status`.
- `final_execution_status`.
- `resolution`.
- `attempt_count`.
- `retry_count`.
- `flaky_signal`.
- Danh sách attempt ID và evidence.

Final status phục vụ gate; first status và attempt history phục vụ phân tích. Không dùng một field status duy nhất cho cả hai mục tiêu.

### 7.2. Định nghĩa flaky rate rõ ràng

Một định nghĩa thường dùng:

\[
Flaky\ rate = \frac{\text{Invocations có kết quả khác nhau giữa các attempt}}{\text{Invocations được thực thi từ 2 attempt trở lên}}
\]

Định nghĩa khác có thể tính invocation fail lần đầu nhưng pass sau retry. Dù chọn cách nào, phải ghi rõ denominator, cửa sổ thời gian và cách xử lý infra retry. Không tính invocation chỉ chạy một lần vào mẫu số của flaky rate.

### 7.3. Không gọi mọi retry thành flaky

Một worker bị mất do runner shutdown có thể tạo infra retry nhưng không chứng minh test logic flaky. Report nên phân biệt:

- Test flakiness: cùng test/input cho kết quả khác nhau.
- Infrastructure retry: attempt không thể kết luận do worker/environment.
- Product nondeterminism: sản phẩm có hành vi biến thiên thực sự.
- Test harness instability: fixture, test data hoặc synchronization không ổn định.

Phân loại giúp nhóm xử lý đúng nguyên nhân thay vì chỉ nhìn retry count.

## 8. Định danh và schema cho quarantine/rerun report

Result envelope cần liên kết run, invocation, attempt và disposition. Ví dụ:

```json
{
  "schema_version": 1,
  "run_id": "run-2026-1842",
  "parent_run_id": null,
  "test_case_id": "checkout.export.large-file",
  "invocation_id": "run-2026-1842:checkout.export.large-file:case-01",
  "disposition": {
    "value": "QUARANTINED",
    "mode": "RUN_NON_BLOCKING",
    "issue": "QA-1842",
    "owner": "team-checkout",
    "expires_at": "2026-12-18T09:00:00Z"
  },
  "attempts": [
    {
      "attempt_no": 1,
      "attempt_id": "attempt-a1",
      "execution_status": "FAILED",
      "retry_reason": null,
      "duration_ms": 1200,
      "evidence_ref": "artifacts/run-2026-1842/attempt-a1/"
    },
    {
      "attempt_no": 2,
      "attempt_id": "attempt-a2",
      "execution_status": "PASSED",
      "retry_reason": "FLAKY_TRIAGE",
      "duration_ms": 1000,
      "evidence_ref": "artifacts/run-2026-1842/attempt-a2/"
    }
  ],
  "resolution": "PASSED_AFTER_RETRY",
  "flaky_signal": true,
  "gate_effect": "NON_BLOCKING"
}
```

Ví dụ chỉ minh họa cấu trúc. Trong hệ thống thật, `gate_effect` nên được tính theo policy version và gate name; không nên chỉ lưu một giá trị chung nếu run có nhiều gate. Nếu report được tạo trong run mới, điền `parent_run_id` hoặc `rerun_of` để liên kết run gốc.

### 8.1. Tách policy snapshot khỏi trạng thái hiện tại

Khi run bắt đầu, lưu snapshot quarantine registry/policy version đã áp dụng. Nếu registry thay đổi giữa lúc run đang chạy, report cũ vẫn cần phản ánh policy tại thời điểm lập lịch. Không tính lại lịch sử bằng registry hiện tại vì test có thể đã được đưa ra khỏi quarantine hoặc ngược lại.

### 8.2. Giữ event idempotent

Mỗi attempt result/event cần ID ổn định. Khi reporter gửi lại cùng report vì mất acknowledgement, aggregator phải nhận diện duplicate và không tăng attempt count. Chỉ một lần thực thi mới mới tạo attempt ID mới.

## 9. Báo cáo tổng hợp: không giấu test quarantine và retry

Một report hữu ích nên có phần summary, sau đó là các bảng chi tiết theo disposition và execution result.

Ví dụ summary:

```text
Run: run-2026-1842
Source: 8f1a2d7

Planned invocations: 1,000
Normal/blocking: 970
Quarantined: 25
Disabled by policy: 5

Normal/blocking final results:
  Passed first attempt: 955
  Passed after retry: 8
  Failed after retries: 4
  Error/timeout: 2
  Missing/incomplete: 1

Quarantined results:
  Passed first attempt: 10
  Passed after retry: 5
  Failed: 6
  Error/timeout: 2
  Not run: 2

Release gate: FAIL
Quarantine health gate: FAIL (8 unresolved failures/timeouts)
```

Các con số chỉ là ví dụ. Summary phải ghi rõ mẫu số và quy tắc đếm; không cộng `attempts` vào `planned invocations`.

### 9.1. Tách blocking pass rate và quarantine health

Blocking pass rate nên chỉ dùng invocation thuộc blocking scope theo policy, với denominator công bố. Quarantine được báo cáo riêng bằng:

- Tổng số invocation đang quarantine.
- Số invocation đã chạy và chưa chạy.
- Pass lần đầu, pass sau retry, fail/error/timeout.
- Số entry quá hạn hoặc thiếu owner/issue.
- Số entry mới thêm và số entry được gỡ trong kỳ.

Không ghi “100% pass” nếu chỉ tính test không quarantine mà không nói rõ phạm vi. Cách diễn đạt phù hợp hơn là “Blocking suite: 100% pass (970 invocation); quarantined: 25 invocation, trong đó 8 chưa đạt hoặc chưa có kết quả”.

### 9.2. Hiển thị test pass sau retry

Trong summary, tách:

- Pass ngay lần đầu.
- Pass sau retry.
- Fail sau khi hết retry budget.
- Infra inconclusive.

Nếu gộp tất cả vào `PASSED`, flaky rate và độ ổn định của suite sẽ bị che khuất.

### 9.3. Không đếm attempt như invocation

Một test chạy ba attempt vẫn là một invocation và ba attempts. Dashboard có thể hiển thị cả hai chỉ số nhưng không cộng chúng vào cùng một tổng.

## 10. Ảnh hưởng của quarantine tới quality gate

Quarantine policy phải nói rõ test được loại khỏi gate nào. Một test không chặn release gate vẫn có thể chặn quarantine-health gate hoặc nightly stability gate.

Ví dụ:

| Gate | Test normal | Test quarantined | Mục đích |
|---|---|---|---|
| Pull request/release gate | Blocking | Non-blocking nhưng vẫn report | Bảo vệ luồng phát hành. |
| Quarantine health gate | Theo policy | Có ngưỡng failure/age riêng | Bảo đảm quarantine không bị bỏ quên. |
| Nightly full suite | Blocking hoặc theo suite policy | Vẫn chạy để thu thập evidence | Theo dõi độ ổn định toàn bộ suite. |
| Test inventory gate | Kiểm tra metadata | Owner/issue/expiry bắt buộc | Ngăn quarantine không có trách nhiệm. |

Không dùng quarantine để vô hiệu hóa mọi quality gate. Nếu test được miễn gate release, nó vẫn phải xuất hiện trong báo cáo và có kế hoạch xử lý.

### 10.1. Missing report phải được xử lý rõ

Nếu manifest có test quarantined nhưng worker không gửi report, trạng thái là `NOT_RUN`/`MISSING_RESULT`. Không mặc định test đó “không ảnh hưởng” rồi bỏ qua. Report cần ghi nguyên nhân thiếu kết quả: không được lập lịch, worker mất, run bị cancel hay artifact không nhận được.

### 10.2. Expired quarantine là gate riêng

Quarantine entry quá hạn hoặc không có owner/issue nên làm quarantine-health gate cảnh báo hoặc fail theo policy. Điều này tạo động lực xử lý nợ kỹ thuật mà không làm biến mất kết quả thực thi.

## 11. Ví dụ đánh dấu test trong framework

Framework thường có cơ chế tag/marker, nhưng tag chỉ là metadata. Việc tag có tự động thay đổi gate hay không phụ thuộc runner và plugin tích hợp.

### 11.1. JUnit 5

Có thể gắn tag để chọn test quarantine trong một lane riêng:

```java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class ExportTest {
    @Test
    @Tag("quarantined")
    void exportsLargeFile() {
        // Test vẫn chạy nếu launcher không loại tag này.
    }
}
```

JUnit tag tự nó không có nghĩa “non-blocking”. Build configuration hoặc test orchestration phải quyết định test nào được chọn, test nào tạo gate và report cần giữ disposition ra sao. Nếu loại tag khỏi lane chính, hãy chạy nó ở lane quarantine hoặc ghi `NOT_RUN` từ manifest.

### 11.2. pytest

Đăng ký marker để tránh marker tùy ý và giúp chọn lane:

```ini
[pytest]
markers =
    quarantined: test đang được cách ly và theo dõi riêng
```

Gắn marker:

```python
import pytest

@pytest.mark.quarantined
def test_large_export():
    # Test vẫn thực thi khi được chọn vào collection.
    ...
```

Runner có thể chọn riêng lane quarantine bằng `-m quarantined` hoặc loại khỏi lane blocking bằng `-m "not quarantined"`. Cần tạo hai báo cáo/manifest liên kết cùng release run; nếu chỉ loại marker khỏi selection và không ghi inventory, test sẽ biến mất khỏi report.

### 11.3. Giữ raw framework result

JUnit XML, pytest JUnit report hoặc report framework khác có thể không có field chuẩn chung cho disposition, quarantine expiry và retry history. Giữ raw result của framework rồi bổ sung metadata bằng sidecar JSON, test report service hoặc CI annotations. Không sửa failure thành skipped/pass trong XML chỉ để làm gate xanh.

## 12. Ví dụ pipeline có lane blocking và lane quarantine

Một pipeline có thể chạy hai lane:

```text
Commit / pull request
       |
       v
Lập manifest + snapshot quarantine policy
       |
       +-----------------------------+
       |                             |
       v                             v
Blocking lane                  Quarantine lane
Chạy test normal               Chạy test quarantined
       |                             |
       v                             v
Lưu attempt results            Lưu attempt results
       |                             |
       +--------------+--------------+
                      |
                      v
               Result aggregator
                      |
          +-----------+-----------+
          |                       |
          v                       v
    Release gate            Quarantine health gate
          |                       |
          +-----------+-----------+
                      |
                      v
              Release summary
```

Hai lane có thể chạy song song hoặc theo lịch khác nhau. Nếu quarantine lane chạy nightly sau release run, report cần ghi `related_run_id`/commit để người đọc biết đó là bằng chứng cùng source revision hay một revision mới. Không gộp hai run khác commit thành một kết quả phát hành.

## 13. Quy tắc báo cáo khi rerun thủ công

Rerun thủ công thường xảy ra sau khi pipeline fail. Cần lưu ai yêu cầu, lý do, phạm vi và commit được chạy.

Các field nên có:

- `rerun_of_run_id`: run gốc được yêu cầu chạy lại.
- `rerun_scope`: failed tests, một test cụ thể hoặc toàn bộ suite.
- `requested_by` và `requested_at`.
- `rerun_reason`: xác minh flaky, kiểm tra sau fix, infra recovery hoặc điều tra.
- `source_revision`: commit thực tế của run mới.
- `policy_snapshot`: quarantine/retry policy được áp dụng.

Nếu source revision thay đổi, đây là run xác minh sau sửa code, không phải attempt tiếp theo của cùng execution. Dashboard có thể liên kết hai run nhưng cần giữ chúng riêng.

### 13.1. Rerun failed tests không được xóa kết quả gốc

Kết quả run đầu tiên vẫn là bằng chứng cho thấy pipeline đã fail. Rerun pass không thay đổi trạng thái lịch sử. Có thể có một status tổng hợp mới như `RECOVERED_ON_RERUN`, nhưng release policy phải xác định rõ liệu run mới có đủ điều kiện thay thế run cũ hay cần pipeline mới hoàn chỉnh.

### 13.2. Phân biệt xác minh flaky và xác minh fix

- Xác minh flaky: giữ nguyên source revision, chạy lặp lại có kiểm soát để đo ổn định.
- Xác minh fix: source revision mới sau khi thay đổi code/test/fixture.
- Infra recovery: chạy lại sau khi môi trường được khôi phục.

Không gộp các mục đích này thành một retry count duy nhất.

## 14. Trend và chỉ số cần theo dõi

Dashboard quarantine/rerun nên có xu hướng theo thời gian, không chỉ snapshot hiện tại.

| Chỉ số | Cách hiểu | Dùng để |
|---|---|---|
| Quarantine inventory | Số test case/invocation đang quarantine theo policy | Đo quy mô nợ test stability. |
| Quarantine age | Tuổi entry từ `created_at` tới hiện tại | Tìm entry kéo dài. |
| Expired entries | Entry đã quá `expires_at` | Theo dõi việc review bị bỏ lỡ. |
| First-attempt failure rate | Invocation fail ở attempt đầu / invocation có attempt đầu | Phát hiện suite không ổn định hoặc regression. |
| Pass-after-retry rate | Invocation pass sau một hay nhiều lần retry / invocation được retry | Đo mức phụ thuộc vào retry. |
| Retry frequency | Số retry / invocation hoặc / run theo định nghĩa | Phát hiện retry tăng bất thường. |
| Quarantine failure rate | Quarantined invocation fail/error/timeout / invocation quarantined đã chạy | Theo dõi rủi ro đang cách ly. |
| Missing quarantine results | Quarantined invocation không có attempt result | Phát hiện test biến mất khỏi lane. |
| Time to unquarantine | Thời gian từ lúc cách ly tới khi trở lại blocking | Đo tốc độ xử lý flaky test. |

Mỗi rate phải hiển thị denominator và cửa sổ thời gian. Không so sánh tỷ lệ giữa các kỳ nếu số test được chọn hoặc retry policy đã thay đổi mà không ghi chú.

### 14.1. Theo dõi thay đổi registry

Ghi nhận ai thêm/gỡ quarantine, test nào bị ảnh hưởng, issue liên quan, lý do và thời điểm. Khi một pattern bắt đầu match thêm test mới, CI nên cảnh báo để review phạm vi.

### 14.2. Theo dõi retry không che regression

Theo dõi cả first-attempt pass rate và final pass rate. Nếu final pass cao nhưng first-attempt pass giảm, suite đang phụ thuộc retry nhiều hơn dù pipeline vẫn xanh.

## 15. Chẩn đoán các tình huống thường gặp

| Triệu chứng | Nguyên nhân có thể có | Cách kiểm tra |
|---|---|---|
| Report hiển thị pass nhưng test từng fail | Aggregator chỉ giữ final status. | Xem attempt history và `first_attempt_status`. |
| Quarantine count tăng nhưng không có kết quả | Test bị loại khỏi lane và không có manifest result. | Đối chiếu quarantine registry với planned invocation. |
| Test quarantine hiển thị skipped dù đã chạy | Reporter gán disposition vào execution status. | Tách `execution_status` và `disposition`. |
| Test biến mất sau khi thêm marker | Lane filter loại test khỏi mọi job. | Kiểm tra selection của blocking và quarantine lane. |
| Retry làm tăng tổng số test | Attempt được đếm như invocation mới. | Dùng `invocation_id` chung và `attempt_id` riêng. |
| Rerun pass bị dùng để thay run fail | Hai run bị gộp hoặc report cũ bị overwrite. | Kiểm tra `run_id`, `rerun_of_run_id` và source revision. |
| Quarantine kéo dài không ai xử lý | Thiếu owner, expiry hoặc review gate. | Kiểm tra registry và expired-entry report. |
| Infra retry bị tính là flaky test | Không phân biệt retry reason. | Phân loại assertion, infra, timeout và worker loss. |
| Một test được cách ly ngoài ý muốn | Pattern/tag quá rộng. | Liệt kê toàn bộ test match pattern trước khi áp dụng. |

Khi điều tra, giữ raw report, attempt ID, worker, source revision, policy snapshot và evidence. Không chỉ nhìn dashboard summary vì summary có thể đã áp dụng retry/quarantine policy.

## 16. Bảo vệ tính toàn vẹn của báo cáo

Báo cáo về quarantine và rerun ảnh hưởng trực tiếp tới quyết định release. Cần bảo đảm:

- Không sửa hoặc xóa attempt result gốc sau khi đã ghi nhận.
- Mọi rerun có run ID hoặc attempt ID mới đúng phạm vi.
- Duplicate delivery không tạo thêm attempt.
- Policy snapshot được lưu theo run.
- Quarantine entry có owner, issue, lý do và expiry.
- Kết quả non-blocking vẫn hiển thị trong roll-up.
- Missing result không tự chuyển thành pass hoặc skip.
- Raw framework report và artifact có checksum/retention.
- Report hiển thị source revision và thời điểm chạy.
- Các thay đổi policy có audit trail.

Không ghi secret, token, cookie hoặc dữ liệu cá nhân vào quarantine reason, test ID hay report. Artifact chứa dữ liệu nhạy cảm cần được redact và kiểm soát quyền truy cập.

## 17. Checklist review report quarantine và rerun

### Quarantine

- [ ] Quarantine được biểu diễn bằng disposition riêng.
- [ ] Execution status vẫn phản ánh kết quả thực tế.
- [ ] Có test ID, lý do, issue, owner, ngày tạo và expiry.
- [ ] Có scope, mode thực thi và gate effect rõ ràng.
- [ ] Test quarantine vẫn xuất hiện trong manifest/report.
- [ ] Có entry/exit criteria và review quá hạn.
- [ ] Pattern/tag được kiểm tra phạm vi match.

### Retry và rerun

- [ ] Mỗi attempt có ID và số thứ tự riêng.
- [ ] Retry reason được lưu.
- [ ] Attempt đầu không bị ghi đè.
- [ ] Final resolution và flaky signal được tính theo policy version.
- [ ] Message delivery retry không tạo attempt mới.
- [ ] Rerun tạo run mới có liên kết run gốc.
- [ ] Source revision và rerun scope được ghi rõ.
- [ ] Retry budget và idempotency được kiểm soát.

### Báo cáo và gate

- [ ] Blocking và quarantine health gate được hiển thị riêng.
- [ ] Pass lần đầu và pass sau retry được phân biệt.
- [ ] Denominator của các tỷ lệ được công bố.
- [ ] Quarantined/disabled/skipped/not-run được phân biệt.
- [ ] Missing result không bị xem là pass.
- [ ] Raw report, evidence và policy snapshot có thể truy vết.
- [ ] Release summary nêu rõ test nào không chặn gate và vì sao.

## 18. Duy trì trong CI/CD

Đưa quarantine registry, retry policy và report schema vào quản lý version. Orchestrator tạo manifest và policy snapshot; worker phát attempt result; reporter giữ raw framework output; aggregator tính resolution và gate effect; CI hiển thị blocking summary cùng quarantine health summary.

Thiết lập job định kỳ để review entry sắp hết hạn, test quarantine không có kết quả, retry rate tăng và test pass ổn định đủ điều kiện trở lại suite chính. Việc gỡ quarantine cần cập nhật registry và chạy xác minh trên source revision rõ ràng.

Khi thay đổi framework hoặc CI plugin, kiểm tra xem trạng thái `skipped`, `retried`, `failed` và metadata custom có còn được xuất đúng không. Đảm bảo report parser không bỏ mất attempt history hoặc quarantine disposition khi nâng version.

Một báo cáo đáng tin không che giấu test lỗi bằng cách đổi status, cũng không để retry xóa lịch sử. Nó cho biết test đã chạy thế nào, đang được quản lý theo policy nào, lần chạy lại có thay đổi kết quả không và quyết định gate dựa trên quy tắc nào. Nhờ vậy, nhóm có thể giữ pipeline vận hành trong khi vẫn theo dõi đầy đủ nợ flaky test và rủi ro còn lại.

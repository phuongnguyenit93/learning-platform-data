# Ngăn việc bỏ qua lỗi kiểm tra nhưng vẫn trả trạng thái thành công

Trong `DEVSECOPS_PIPELINE_SECURITY`, trạng thái thành công của pipeline phải chứng minh rằng mọi kiểm tra bắt buộc đã chạy và đáp ứng chính sách. Một workflow có thể hiển thị màu xanh dù scanner thất bại, test bị bỏ qua hoặc báo cáo không được tạo nếu script nuốt exit code, bước được cấu hình cho phép lỗi, điều kiện job đánh giá sai hoặc bộ tổng hợp kết quả chỉ kiểm tra một phần dữ liệu. Đây là lỗi fail-open: hệ thống tiếp tục hành động như thể đã có bằng chứng an toàn trong khi thực tế không có.

Mục tiêu của cấu hình an toàn là **truyền chính xác trạng thái lỗi từ bước kiểm tra tới security gate và hành động phát hành**. Với kiểm tra bắt buộc, chỉ kết quả đạt chính sách mới được mở đường cho job có đặc quyền. Thất bại, lỗi vận hành, bị hủy, hết thời gian, không chạy hoặc thiếu báo cáo phải có trạng thái riêng và được xử lý rõ ràng. Không được tự chuyển những trạng thái này thành thành công chỉ để pipeline tiếp tục.

## 1. Phân biệt kết quả kiểm tra và trạng thái pipeline

Một bước kiểm tra có thể tạo ra nhiều loại kết quả. Cần phân biệt kết quả nghiệp vụ của scanner/test với trạng thái thực thi của job và trạng thái tổng thể của workflow.

| Trạng thái | Ý nghĩa | Xử lý đối với gate bắt buộc |
|---|---|---|
| `PASS` | Kiểm tra đã chạy đầy đủ và đáp ứng chính sách | Có thể được tính là đạt nếu báo cáo và nguồn kết quả hợp lệ. |
| `FAIL` | Kiểm tra phát hiện vi phạm hoặc test không đạt | Chặn merge/publish/deploy theo chính sách; chỉ tiếp tục khi có ngoại lệ hợp lệ. |
| `ERROR` | Scanner, runner, dịch vụ phụ trợ hoặc bộ phân tích gặp lỗi | Không coi là đạt; retry có giới hạn hoặc chặn để xử lý. |
| `TIMEOUT` | Kiểm tra không hoàn thành trong thời gian cho phép | Không coi là đạt; ghi nhận timeout và xử lý theo chính sách. |
| `CANCELLED` | Công việc bị hủy bởi người dùng, điều phối hoặc hệ thống | Không coi là đạt nếu gate chưa có kết quả đầy đủ. |
| `SKIPPED` | Bước không được lập lịch hoặc điều kiện không cho chạy | Chỉ hợp lệ khi policy xác định rõ trường hợp không áp dụng; nếu bắt buộc thì phải chặn. |
| `MISSING` | Không có kết quả hoặc báo cáo cần thiết | Không coi là không có phát hiện; xem là thiếu bằng chứng. |
| `UNKNOWN` | Không thể xác định trạng thái đáng tin cậy | Chặn hành động đặc quyền hoặc yêu cầu xử lý ngoại lệ có kiểm soát. |

Không nên gộp mọi trạng thái thành hai giá trị `success/failure` quá sớm. Việc phân loại riêng giúp xác định đúng nguyên nhân, tránh nhầm “scanner không chạy” với “scanner chạy và không phát hiện vấn đề”. Chỉ khi đã kiểm tra tính đầy đủ, nguồn tạo và chính sách của kết quả thì gate mới có thể đưa ra quyết định cuối cùng.

## 2. Các đường khiến lỗi bị nuốt

Lỗi có thể bị che ở nhiều lớp: câu lệnh shell, script wrapper, step runner, job dependency, điều kiện workflow, bộ tổng hợp báo cáo hoặc status check gửi về hệ thống quản lý mã nguồn.

| Mẫu cấu hình | Cách lỗi bị che | Cách kiểm soát |
|---|---|---|
| `scanner || true` | Bất kể scanner trả mã lỗi nào, câu lệnh tổng thể có thể trả thành công. | Không ép exit code về 0; ghi nhận lỗi và để gate quyết định. |
| `continue-on-error` / `allow_failure` | Runner cho phép job tiếp tục và có thể đánh dấu bước/job không chặn workflow. | Chỉ dùng cho bước không bắt buộc; gate riêng phải đọc kết quả thật và chặn hành động đặc quyền. |
| `exit 0` trong nhánh lỗi | Script kết thúc thành công dù bước trước thất bại. | Dùng exit code khác 0 cho lỗi; chỉ trả 0 khi đã xác minh kết quả đạt. |
| Pipeline shell không kiểm tra toàn chuỗi | `scan-command | tee report.log` có thể phản ánh exit code của `tee` thay vì scanner nếu shell không bật chế độ phù hợp. | Dùng `pipefail` khi shell hỗ trợ và kiểm tra mã thoát của lệnh chính. |
| Điều kiện `always` hoặc `finally` | Job cleanup hoặc báo cáo chạy sau thất bại nhưng vô tình làm trạng thái tổng thể thành công. | Tách cleanup khỏi quyết định gate; lưu trạng thái gốc và kết quả cleanup riêng. |
| Điều kiện job quá rộng | Job publish chạy dù scan bị bỏ qua, bị hủy hoặc không có báo cáo. | Điều kiện publish phải yêu cầu kết quả `PASS` hợp lệ của mọi gate bắt buộc. |
| Tổng hợp báo cáo thiếu kiểm tra | Bộ tổng hợp chỉ đếm finding, nhưng không xác minh file báo cáo tồn tại, đúng lần chạy và đầy đủ. | Xác minh schema, nguồn, commit/run ID, thời gian, phạm vi và trạng thái hoàn tất. |
| Retry sai cách | Sau nhiều lần lỗi, wrapper dùng kết quả cũ hoặc trả thành công để tránh làm pipeline đỏ. | Retry hữu hạn; khi hết lượt mà chưa có kết quả hợp lệ, trả `ERROR` hoặc `TIMEOUT`. |

### Lỗi shell và exit code

Exit code là một tín hiệu quan trọng nhưng chỉ có ý nghĩa nếu được truyền đúng qua mọi lớp. Ví dụ, trong một shell hỗ trợ Bash, `set -e` có thể giúp dừng khi một số lệnh thất bại, nhưng không phải cơ chế bảo đảm duy nhất. Cách xử lý của nó có ngoại lệ trong biểu thức điều kiện, danh sách lệnh, function, command substitution và một số ngữ cảnh pipeline. Vì vậy, script bảo mật cần kiểm tra exit code ở điểm quan trọng và có cấu trúc điều khiển rõ ràng.

Ví dụ dưới đây minh họa cách giữ lại lỗi của scanner khi đồng thời lưu output. Cú pháp áp dụng cho Bash; shell khác cần dùng cơ chế tương đương và được kiểm thử riêng.

```bash
set -o pipefail

if scanner --format json | tee scanner-report.json; then
  echo "Scanner completed"
else
  scan_status=$?
  echo "Scanner failed with status ${scan_status}" >&2
  exit "${scan_status}"
fi
```

Nếu scanner trả exit code khác 0 khi phát hiện finding, script phải giữ nguyên ý nghĩa đó để policy gate đánh giá. Nếu scanner dùng một mã thoát riêng cho “có finding” và một mã khác cho “lỗi thực thi”, cần đọc tài liệu và ánh xạ rõ ràng thay vì xem mọi mã khác 0 là cùng một loại. Việc chuyển kết quả sang JSON hoặc status nội bộ phải bảo toàn phân biệt giữa `FAIL` và `ERROR`.

### `continue-on-error` và bước không chặn

Một số bước được phép không chặn workflow, ví dụ tạo báo cáo bổ sung hoặc kiểm tra thử nghiệm chưa phải gate bắt buộc. Tuy nhiên, nếu dùng cơ chế cho phép lỗi cho scanner bắt buộc, pipeline có thể báo thành công dù scanner đã lỗi. Cần ghi rõ từng bước là bắt buộc hay thông tin, ai phê duyệt phân loại đó và job nào được phép sử dụng kết quả.

Không để job publish suy luận rằng “job verify đã kết thúc” đồng nghĩa với “mọi kiểm tra đã đạt”. Job publish phải tiêu thụ một quyết định gate có cấu trúc, gắn với đúng commit, workflow run và artifact digest.

## 3. Fail-closed cho hành động đặc quyền

Fail-closed nghĩa là khi hệ thống không thể xác minh một điều kiện bắt buộc, hành động được bảo vệ sẽ không được thực hiện. Đối với pipeline, publish, ký release hoặc deploy cần bị chặn nếu thiếu kết quả scan/test, báo cáo không hợp lệ, scanner lỗi hoặc policy không thể tải.

Điều này không có nghĩa mọi bước phụ trợ đều phải dừng ngay. Pipeline có thể tiếp tục thu thập log, gửi thông báo hoặc dọn dẹp sau thất bại. Nhưng các bước đó không được ghi đè trạng thái gate hoặc làm cho job phát hành hiểu nhầm rằng kiểm tra đã đạt.

| Tình huống | Hành động xử lý | Hành động publish/deploy |
|---|---|---|
| Scanner chạy và không có vi phạm theo policy | Ghi nhận `PASS` cùng báo cáo hợp lệ | Có thể tiếp tục nếu các gate khác cũng đạt. |
| Scanner tìm thấy vi phạm vượt ngưỡng | Ghi nhận `FAIL`, lưu finding và policy version | Chặn; chỉ ngoại lệ có phê duyệt mới được tiếp tục. |
| Scanner không khởi chạy hoặc lỗi | Ghi nhận `ERROR`; retry trong giới hạn nếu phù hợp | Chặn khi chưa có kết quả hợp lệ. |
| Scanner timeout hoặc bị hủy | Ghi nhận `TIMEOUT`/`CANCELLED` | Chặn; không tái sử dụng báo cáo cũ như kết quả hiện tại. |
| Báo cáo thiếu, sai schema hoặc sai run ID | Ghi nhận `MISSING`/`UNKNOWN` | Chặn và yêu cầu tạo lại báo cáo. |
| Policy service không truy cập được | Ghi nhận lỗi đánh giá policy | Chặn hành động đặc quyền cho tới khi đánh giá được policy. |
| Gate không áp dụng theo quy tắc đã định | Ghi nhận `SKIPPED` và lý do/điều kiện không áp dụng | Chỉ tiếp tục nếu policy xác nhận trường hợp này không bắt buộc. |

Một số hệ thống có thể cho phép fail-open trong trường hợp đặc biệt để duy trì hoạt động. Ngoại lệ như vậy phải được quyết định ngoài job đang thất bại, có người chịu trách nhiệm, phạm vi, thời hạn, biện pháp bù và audit. Không để script tự động bật chế độ fail-open khi gặp lỗi.

## 4. Kiểm tra báo cáo: có file chưa đủ, phải đúng và đầy đủ

Một scanner có thể trả exit code 0 nhưng không tạo báo cáo do cấu hình sai, chạy trên phạm vi rỗng hoặc kết thúc trước khi hoàn tất. Ngược lại, báo cáo có thể tồn tại từ lần chạy trước và bị nhầm là kết quả mới. Vì vậy, gate cần xác minh cả trạng thái lệnh lẫn tính hợp lệ của báo cáo.

Các kiểm tra tối thiểu:

- Báo cáo tồn tại tại đường dẫn dự kiến và có kích thước hợp lý; file rỗng không được mặc định là sạch.
- Định dạng và schema đúng phiên bản mà bộ tổng hợp hỗ trợ.
- Metadata khớp repository, commit SHA, workflow/run ID, scanner identity và thời điểm hiện tại.
- Phạm vi quét đúng: thư mục, image, dependency manifest hoặc artifact cần kiểm tra đã được đưa vào.
- Báo cáo có trường thể hiện scan hoàn tất và không bị cắt ngắn hoặc đánh dấu partial.
- Số lượng mục được xử lý hoặc chỉ số coverage đáp ứng ngưỡng tối thiểu khi scanner cung cấp thông tin đó.
- Không có lỗi phân tích, lỗi tải database, lỗi xác thực hoặc lỗi truy cập nguồn bị bỏ qua.
- Báo cáo được lấy từ output của đúng job/run và được bảo vệ khỏi việc thay thế bởi job khác.

Nếu scanner không cung cấp đủ metadata, có thể tạo manifest kết quả do wrapper đáng tin cậy ghi nhận, bao gồm mã lần chạy, commit, digest đầu vào, phiên bản scanner, tham số và exit code. Manifest phải được tạo sau khi xác minh scanner đã hoàn thành; không tự ghi `PASS` chỉ vì tiến trình wrapper kết thúc.

## 5. Điều kiện job và bước cleanup

Điều kiện workflow có thể vô tình che lỗi. Ví dụ, một job cleanup được cấu hình chạy luôn sau thất bại là hợp lý, nhưng nếu workflow dùng trạng thái của job cleanup để quyết định publish thì lỗi ban đầu có thể bị bỏ qua. Cần tách rõ ba vai trò: kiểm tra, quyết định gate và dọn dẹp.

```mermaid
flowchart TD
    Run[Chạy scanner và test] --> Result{Kết quả có đầy đủ và hợp lệ?}
    Result -->|Không| Error[ERROR / TIMEOUT / MISSING]
    Result -->|Có| Policy{Đạt policy?}
    Policy -->|Không| Fail[FAIL]
    Policy -->|Có| Pass[PASS]
    Error --> Cleanup[Cleanup và lưu log]
    Fail --> Cleanup
    Pass --> Cleanup
    Pass --> Release[Cho phép publish/deploy nếu các gate khác đạt]
    Error --> Block[Chặn hành động đặc quyền]
    Fail --> Block
    Cleanup -.-> Audit[Audit trạng thái gốc và cleanup]
    Release -.-> Audit
    Block -.-> Audit
```

Cleanup có thể chạy với điều kiện luôn thực thi để xóa workspace, thu hồi tài nguyên tạm hoặc lưu log. Tuy nhiên, trạng thái cuối của workflow phải giữ lại kết quả gate ban đầu. Nếu cleanup cũng thất bại, ghi nhận thêm lỗi cleanup; không dùng lỗi cleanup để xóa dấu vết lỗi scanner và cũng không dùng cleanup thành công để biến gate thất bại thành đạt.

Điều kiện publish nên tham chiếu trực tiếp tới kết quả gate đã được xác minh. Không chỉ dựa vào điều kiện tổng quát như “mọi job đã kết thúc” hoặc “workflow không bị hủy”. Với nhiều gate, yêu cầu tất cả gate bắt buộc có trạng thái `PASS` hoặc ngoại lệ còn hiệu lực được cấp bởi quy trình độc lập.

## 6. Retry và xử lý lỗi tạm thời

Retry có thể hữu ích khi scanner phụ thuộc dịch vụ ngoài hoặc gặp lỗi mạng tạm thời. Nhưng retry không được trở thành cách biến lỗi thành thành công.

Một chính sách retry tốt cần:

1. Xác định loại lỗi có thể thử lại, ví dụ lỗi kết nối tạm thời hoặc giới hạn tốc độ.
2. Giới hạn số lần thử và thời gian tổng; dùng backoff phù hợp để tránh gây quá tải.
3. Bảo đảm thao tác retry an toàn, không tạo artifact hoặc side effect trùng ngoài ý muốn.
4. Ghi lại từng lần thử, exit code, thời gian và nguyên nhân.
5. Chỉ trả `PASS` khi một lần chạy hoàn chỉnh tạo ra kết quả hợp lệ đáp ứng policy.
6. Khi hết lượt thử mà chưa có kết quả, trả `ERROR` hoặc `TIMEOUT` và chặn hành động đặc quyền.

Không dùng kết quả cache hoặc báo cáo từ commit/run trước để thay cho lần kiểm tra hiện tại, trừ khi policy có cơ chế chứng minh đầu vào không thay đổi và kết quả vẫn còn hiệu lực. Với scan phụ thuộc artifact, digest phải khớp chính xác; với scan phụ thuộc source, commit và cấu hình scanner phải được xác định.

## 7. Tổng hợp nhiều gate mà không làm mất lỗi

Một pipeline thường có nhiều gate: unit test, integration test, SAST, dependency scan, secret scan, license policy, image scan và kiểm tra provenance. Bộ tổng hợp phải biết gate nào bắt buộc, gate nào không áp dụng và gate nào đã có ngoại lệ.

Ví dụ mô hình dữ liệu kết quả:

```json
{
  "subject": {
    "repository": "org/service",
    "commit": "<commit-sha>",
    "run_id": "<workflow-run-id>",
    "artifact_digest": "sha256:<digest>"
  },
  "policy_version": "pipeline-security-v3",
  "gates": [
    {"name": "unit-tests", "required": true, "status": "PASS"},
    {"name": "sast", "required": true, "status": "PASS"},
    {"name": "dependency-scan", "required": true, "status": "ERROR"},
    {"name": "license-review", "required": true, "status": "PASS"}
  ],
  "decision": "BLOCK"
}
```

Trong ví dụ, unit test, SAST và license review đạt nhưng dependency scan lỗi. Quyết định tổng thể vẫn phải là `BLOCK`, bởi gate bắt buộc chưa có kết quả hợp lệ. Bộ tổng hợp không được chỉ đếm số gate thành công hoặc bỏ qua gate không có finding.

Quy tắc tổng hợp nên rõ ràng:

- Mọi gate bắt buộc phải có kết quả hợp lệ.
- `PASS` chỉ hợp lệ khi subject, run ID, nguồn tạo và policy version khớp.
- `FAIL`, `ERROR`, `TIMEOUT`, `CANCELLED`, `MISSING` hoặc `UNKNOWN` ở gate bắt buộc đều chặn.
- `SKIPPED` chỉ được chấp nhận khi policy xác nhận gate không áp dụng và ghi lý do.
- Ngoại lệ phải gắn với gate cụ thể, finding hoặc phạm vi cụ thể, người duyệt và thời hạn.
- Quyết định cuối phải gắn với commit và artifact digest, không chỉ với tên workflow.

## 8. Ví dụ cấu hình khái niệm

Đoạn YAML sau mô tả ý tưởng phân biệt gate bắt buộc, cleanup và hành động publish. Đây không phải cú pháp của một nền tảng cụ thể; cần chuyển thành cấu hình thực tế và xác minh ngữ nghĩa của runner.

```yaml
jobs:
  security_scan:
    required: true
    continue_on_error: false
    timeout_minutes: 20
    steps:
      - run: scanner --format json --output scan-report.json
      - run: validate_report --file scan-report.json --require-complete
      - run: evaluate_policy --report scan-report.json

  gate_decision:
    needs: [security_scan, unit_tests, dependency_scan]
    required: true
    decision_rule: all_required_gates_must_pass
    missing_or_error: block

  cleanup:
    needs: [security_scan, gate_decision]
    run_even_if_failed: true
    purpose: cleanup_and_preserve_logs
    may_override_gate_result: false

  publish:
    needs: [gate_decision]
    condition: gate_decision == "PASS"
    permissions:
      package: write
    input: verified_artifact_digest
```

Trong triển khai thực tế, cần kiểm tra rằng `continue_on_error: false` hoặc thiết lập tương đương thật sự làm thất bại job khi scanner lỗi; `validate_report` kiểm tra báo cáo đúng lần chạy; và publish không thể chạy dựa trên output giả hoặc trạng thái cũ. Nếu nền tảng cho phép job cleanup chạy sau thất bại, hãy bảo đảm cleanup không thay đổi kết quả của gate.

## 9. Ngoại lệ có kiểm soát

Có trường hợp tổ chức chấp nhận tạm thời một finding hoặc một gate không thể chạy do sự cố dịch vụ. Ngoại lệ cần là một quyết định có trách nhiệm, không phải một dòng `|| true` hay `continue-on-error` được thêm vào workflow.

Một ngoại lệ hợp lệ nên ghi:

- Gate, finding hoặc phạm vi được miễn cụ thể.
- Artifact digest, commit hoặc release mà ngoại lệ áp dụng.
- Lý do nghiệp vụ và đánh giá rủi ro còn lại.
- Người phê duyệt có thẩm quyền và thời điểm quyết định.
- Biện pháp bù, ví dụ kiểm tra thủ công hoặc giới hạn triển khai.
- Thời hạn hết hiệu lực và điều kiện đóng ngoại lệ.
- Bằng chứng audit và người chịu trách nhiệm khắc phục.

Job kiểm tra không nên tự cấp ngoại lệ cho chính nó. Quyết định ngoại lệ phải đến từ hệ thống hoặc người có thẩm quyền độc lập, được xác minh tại phía job publish/deploy và gắn với đúng artifact/commit. Khi hết hạn, ngoại lệ không còn được tính; pipeline phải chạy lại gate hoặc chặn hành động.

## 10. Kiểm thử khả năng phát hiện lỗi bị nuốt

Không chỉ kiểm thử trường hợp scanner thành công. Cần tạo các tình huống âm tính có kiểm soát trong môi trường thử nghiệm để chứng minh pipeline thực sự chặn khi kiểm tra thất bại hoặc thiếu bằng chứng.

| Tình huống thử | Kết quả mong đợi |
|---|---|
| Scanner trả exit code khác 0 | Job scan thất bại hoặc trả trạng thái `FAIL`/`ERROR` đúng quy ước; publish bị chặn. |
| Scanner timeout | Trạng thái `TIMEOUT`; không tái sử dụng báo cáo cũ; publish bị chặn. |
| Scanner không tạo file báo cáo | Gate trả `MISSING`; workflow không coi là sạch. |
| Báo cáo rỗng hoặc sai schema | Gate từ chối báo cáo và ghi lỗi xác thực. |
| Báo cáo mang commit/run ID khác | Gate từ chối vì subject không khớp. |
| Một gate bắt buộc bị skip | Quyết định tổng hợp là block trừ khi policy xác nhận không áp dụng. |
| Bước được đánh dấu continue-on-error | Kết quả lỗi vẫn được truyền tới gate; publish không chạy. |
| Lệnh cleanup thành công sau scanner thất bại | Trạng thái gate vẫn thất bại; cleanup chỉ ghi kết quả dọn dẹp. |
| Retry hết số lần cho phép | Kết quả là `ERROR`/`TIMEOUT`, không trả thành công. |
| Required check không có hoặc nguồn check không đáng tin | Merge/publish bị chặn. |
| Ngoại lệ hết hạn | Gate trở lại trạng thái cần đạt; hành động đặc quyền bị chặn nếu chưa có kết quả mới. |

Các thử nghiệm cần kiểm tra cả trạng thái hiển thị trong CI, status check gửi về repository và khả năng job publish/deploy thực sự bị chặn. Một workflow có thể hiển thị thất bại nhưng status check bảo vệ nhánh vẫn bị ghi thành công do integration sai; cần xác minh toàn bộ chuỗi.

## 11. Giám sát và bằng chứng kiểm toán

Mỗi gate nên tạo bản ghi có thể truy vết. Bản ghi cần liên kết:

| Trường | Ý nghĩa |
|---|---|
| Repository và commit SHA | Xác định mã nguồn được kiểm tra. |
| Workflow/run ID và job ID | Xác định lần thực thi và job tạo kết quả. |
| Scanner/test identity và phiên bản | Xác định công cụ và nguồn tạo kết quả. |
| Input/artifact digest | Xác định đúng nội dung đã được kiểm tra. |
| Start/end time và trạng thái | Phân biệt hoàn tất, thất bại, timeout, hủy hoặc không chạy. |
| Report URI/digest và schema | Chứng minh báo cáo tồn tại, đúng phiên bản và không bị thay đổi. |
| Policy version và decision | Xác định quy tắc và kết luận gate đã áp dụng. |
| Exception ID/approver/expiry | Truy vết quyết định miễn trừ nếu có. |
| Publish/deploy reference | Liên kết gate với artifact và hành động phát hành thực tế. |

Log và báo cáo cần được lưu ở hệ thống có quyền truy cập hạn chế. Job không tin cậy không được ghi đè kết quả của gate; job publish không được tự tạo lại status `PASS` nếu không có nguồn bằng chứng hợp lệ. Nên cảnh báo khi gate bị skip, scanner không tạo báo cáo, tỷ lệ lỗi tăng bất thường hoặc status check khác với trạng thái job thực tế.

## 12. Checklist cấu hình

- [ ] Mọi kiểm tra bắt buộc có trạng thái riêng và được xác định rõ trong policy.
- [ ] Exit code của scanner/test được truyền tới job tổng hợp mà không bị nuốt.
- [ ] Không có `|| true`, `exit 0`, `continue-on-error` hoặc `allow_failure` làm mất lỗi ở gate bắt buộc.
- [ ] Shell pipeline kiểm tra lỗi của lệnh chính và các lệnh trong chuỗi.
- [ ] Timeout, cancel, skip, missing report và lỗi dịch vụ không bị coi là pass.
- [ ] Báo cáo được xác minh về schema, độ đầy đủ, commit, run ID, input digest và scanner version.
- [ ] Gate tổng hợp yêu cầu tất cả gate bắt buộc đạt hoặc có ngoại lệ hợp lệ.
- [ ] Cleanup/notification chạy sau lỗi không ghi đè trạng thái gate.
- [ ] Retry có giới hạn; hết lượt mà chưa có kết quả hợp lệ thì chặn hành động đặc quyền.
- [ ] Publish/deploy chỉ tham chiếu quyết định gate và artifact digest đã xác minh.
- [ ] Ngoại lệ có người duyệt độc lập, phạm vi, lý do, biện pháp bù và thời hạn.
- [ ] Kiểm thử âm tính chứng minh pipeline chặn khi scanner lỗi, timeout hoặc thiếu báo cáo.
- [ ] Log có thể truy vết commit, run ID, scanner, policy, report, exception và artifact.

Pipeline chỉ nên báo thành công khi các kiểm tra bắt buộc thực sự hoàn tất và đáp ứng chính sách. Bảo toàn trạng thái lỗi, xác minh báo cáo và buộc job đặc quyền kiểm tra quyết định gate giúp ngăn một lỗi kỹ thuật bị biến thành tín hiệu an toàn giả cho toàn bộ quy trình phát hành.

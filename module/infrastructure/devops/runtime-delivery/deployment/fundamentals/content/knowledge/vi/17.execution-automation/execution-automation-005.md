# Mã thoát, thời gian chờ và việc theo dõi tác vụ bất đồng bộ

Pipeline triển khai thường gọi nhiều lệnh và hệ thống bên ngoài: build artifact, chạy migration, cập nhật hạ tầng, tạo workload, chờ health check hoặc chuyển traffic. Một lệnh trả về prompt không đồng nghĩa công việc đã thành công; một request tạo job trả HTTP 202 cũng không có nghĩa job đã hoàn tất. Nếu automation chỉ kiểm tra rằng lệnh đã chạy hoặc API đã phản hồi, pipeline có thể mở bước tiếp theo khi tác vụ thực tế vẫn đang chạy hoặc đã thất bại.

Để điều phối đáng tin cậy, cần phân biệt **mã thoát của tiến trình**, **trạng thái của tác vụ**, **thời gian chờ** và **kết quả đã được xác minh**. Mã thoát cho biết tiến trình kết thúc như thế nào theo hợp đồng của nó. Timeout cho biết một giới hạn thời gian đã bị vượt qua. Tác vụ bất đồng bộ cần định danh và trạng thái riêng để theo dõi sau khi request khởi tạo đã kết thúc.

## 1. Mã thoát cho biết điều gì?

Mã thoát (exit code hoặc exit status) là giá trị mà một tiến trình trả về khi kết thúc. Shell, runner hoặc tiến trình gọi có thể đọc giá trị này để quyết định bước tiếp theo.

Quy ước phổ biến trên Unix-like systems là:

- Mã 0: tiến trình báo hoàn tất thành công.
- Mã khác 0: tiến trình báo có lỗi hoặc một kết quả đặc biệt cần caller xử lý.

Tuy nhiên, ý nghĩa của từng mã khác 0 phụ thuộc chương trình. Một công cụ có thể dùng 1 cho lỗi tổng quát, 2 cho cú pháp sai, 3 cho trạng thái không có thay đổi hoặc một mã riêng cho lỗi validation. Không nên giả định mọi chương trình đều dùng cùng bảng mã.

Mã thoát cần được xem như một phần của giao diện giữa automation và công cụ được gọi. Tài liệu hoặc wrapper phải định nghĩa:

- Giá trị nào có nghĩa là thành công.
- Giá trị nào biểu thị lỗi có thể thử lại.
- Giá trị nào biểu thị lỗi cấu hình hoặc lỗi không thể tự phục hồi.
- Có mã nào biểu thị “đã chạy nhưng không có thay đổi” hay “đã có trạng thái mong muốn” không.
- Khi process bị signal hoặc bị hệ điều hành kết thúc, mã được biểu diễn thế nào.
- Caller cần đọc thêm output hoặc trạng thái từ hệ thống bên ngoài nào.

Ví dụ, một lệnh triển khai có thể trả mã 0 sau khi đã gửi yêu cầu tạo deployment đến orchestrator. Nếu công cụ chỉ xác nhận request được tiếp nhận, mã 0 chứng minh thao tác submit thành công; nó chưa chứng minh tất cả replica đã Ready. Cần xem rõ hợp đồng của lệnh để biết “success” đang nói về bước nào.

## 2. Phân biệt kết quả của process với kết quả của công việc

Có ít nhất ba lớp kết quả trong automation:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Process result | Lệnh hoặc tiến trình có kết thúc theo hợp đồng không? | Exit code bằng 0 |
| Task result | Công việc được khởi tạo có hoàn tất không? | Deployment job ở trạng thái Succeeded |
| Outcome verification | Hệ thống sau công việc có đạt trạng thái mong muốn không? | Replica Ready, smoke test đạt, dữ liệu nhất quán |

Ba lớp này không thay thế nhau.

Một lệnh kubectl apply có thể trả mã 0 vì manifest đã được API server chấp nhận. Điều đó chưa đảm bảo Pod khởi động thành công. Một API tạo backup có thể trả job ID và mã 0, nhưng backup có thể thất bại vài phút sau đó. Một migration runner có thể báo thành công, nhưng ứng dụng vẫn không tương thích với schema mới nếu migration đã áp dụng sai phiên bản.

Pipeline nên đặt gate ở đúng lớp:

1. Kiểm tra process result để biết lệnh khởi tạo hoặc thao tác đã được tiếp nhận.
2. Theo dõi task result nếu công việc tiếp tục chạy bất đồng bộ.
3. Xác minh outcome bằng trạng thái runtime và kiểm thử cần thiết trước khi promotion.

Không nên dùng một exit code duy nhất để đại diện cho toàn bộ vòng đời triển khai nếu lệnh thực tế chỉ khởi tạo một tác vụ từ xa.

## 3. Bảo toàn mã thoát qua shell và wrapper

Một lỗi thường gặp là wrapper che mất mã thoát của lệnh chính. Ví dụ, script chạy lệnh deploy thất bại rồi chạy thêm lệnh echo hoặc lệnh ghi log thành công. Nếu wrapper trả mã của lệnh cuối cùng, pipeline có thể nhận 0 dù deploy đã lỗi.

Ví dụ shell cần bảo toàn mã thoát:

~~~bash
#!/usr/bin/env bash

deploy-command
rc=$?

if [ "$rc" -ne 0 ]; then
  echo "Deployment command failed with exit code $rc" >&2
  exit "$rc"
fi

echo "Deployment command completed"
exit 0
~~~

Có thể dùng set -e để yêu cầu shell dừng khi một lệnh thất bại, nhưng semantics của nó có ngoại lệ trong điều kiện if, while, &&, ||, pipeline và function. Khi script có nhiều nhánh hoặc pipeline, nên xử lý mã thoát rõ ràng và cân nhắc set -o pipefail để lỗi từ một lệnh ở giữa pipeline không bị lệnh cuối che mất.

Ví dụ:

~~~bash
set -o pipefail
build-command 2>&1 | tee build.log
rc=$?
exit "$rc"
~~~

Trong PowerShell, cần phân biệt trạng thái của cmdlet với exit code của chương trình native. Biến tự động $? cho biết câu lệnh gần nhất có thành công hay không; biến $LASTEXITCODE lưu mã thoát của chương trình native gần nhất. Wrapper gọi công cụ native nên kiểm tra và truyền tiếp $LASTEXITCODE một cách có chủ đích.

~~~powershell
& deploy-tool apply
$rc = $LASTEXITCODE

if ($rc -ne 0) {
    Write-Error "Deployment failed with exit code $rc"
    exit $rc
}

exit 0
~~~

Không nên giả định một shell hoặc runner tự động truyền đúng mã thoát qua mọi lớp. Hãy kiểm tra hợp đồng của shell, task runner, container entrypoint và pipeline action đang sử dụng.

## 4. Pipeline, lệnh và mã thoát nhiều trạng thái

Một số công cụ dùng mã thoát khác nhau để biểu thị nhiều kết quả. Ví dụ, lệnh kiểm tra có thể trả một mã khi tìm thấy khác biệt, mã khác khi không có khác biệt và mã khác nữa khi không thể truy cập hệ thống.

Đây không nhất thiết là lỗi. Điều quan trọng là pipeline diễn giải đúng hợp đồng.

Có thể định nghĩa một bảng kết quả cho từng công cụ:

| Kết quả | Ý nghĩa | Hành động của pipeline |
|---|---|---|
| Success | Thao tác hoàn tất theo yêu cầu | Chuyển bước sau khi đủ gate |
| No-op | Trạng thái đã đúng, không cần thay đổi | Xem là thành công nếu đó là kết quả mong muốn |
| Retryable failure | Lỗi tạm thời, có thể thử lại an toàn | Retry theo budget và backoff |
| Permanent failure | Cấu hình, quyền hoặc đầu vào sai | Dừng và yêu cầu sửa |
| Partial/unknown | Không rõ thao tác đã áp dụng đến đâu | Chặn bước tiếp theo và đối soát |
| Cancelled | Công việc đã được hủy theo hợp đồng | Không xem là thành công |

Đừng gom mọi mã khác 0 thành “có thể retry”. Một lỗi cú pháp hoặc quyền truy cập sẽ không tự hết khi thử lại. Ngược lại, một mã đặc biệt có thể chỉ báo “không có thay đổi” và nên được xem là trạng thái hợp lệ.

Với công cụ không có hợp đồng mã thoát rõ, hãy tạo wrapper kiểm tra thêm output có cấu trúc, trạng thái API hoặc kết quả truy vấn. Tránh phân tích log văn bản tự do bằng cách tìm từ error hoặc success nếu công cụ có định dạng JSON hoặc trường trạng thái ổn định.

## 5. Timeout là giới hạn chờ, không phải bằng chứng công việc đã dừng

Timeout xảy ra khi một hoạt động không hoàn tất trong khoảng thời gian được cấp. Nhưng hành động timeout có thể chỉ dừng việc chờ ở caller, không dừng process hoặc tác vụ từ xa.

Ví dụ:

1. Pipeline gửi request tạo deployment.
2. Control plane tiếp nhận và bắt đầu xử lý.
3. Pipeline chờ 60 giây rồi timeout.
4. Runner đóng kết nối hoặc đánh dấu step thất bại.
5. Deployment vẫn tiếp tục chạy trong cluster.

Nếu pipeline tự động gửi lại request tạo deployment, có thể tạo job hoặc operation trùng. Vì vậy, sau timeout cần xác định thao tác đã được tiếp nhận chưa và công việc có đang tiếp tục không.

Cần phân biệt:

- **Connect timeout:** không thiết lập được kết nối đến đích trong thời hạn.
- **Request timeout:** request không được gửi hoặc xử lý xong trong thời hạn.
- **Read/response timeout:** caller không nhận được phản hồi đúng hạn.
- **Execution timeout:** tiến trình hoặc hệ thống thực thi giới hạn thời gian chạy.
- **Idle timeout:** không có hoạt động trong khoảng thời gian quy định.
- **Overall deadline:** tổng thời gian tối đa cho toàn bộ chuỗi bước, kể cả retry và polling.
- **Task TTL:** thời gian một tác vụ được phép tồn tại trước khi bị hệ thống thu hồi hoặc hết hạn theo policy.

Tên gọi và semantics khác nhau theo công cụ. Tài liệu vận hành cần chỉ rõ timeout nào đang được cấu hình và thành phần nào thực thi nó.

## 6. Thiết kế timeout theo từng tầng

Một workflow triển khai có thể đi qua pipeline runner, API gateway, deployment controller, orchestrator, process trong container và dependency. Mỗi tầng cần giới hạn thời gian phù hợp.

Ví dụ, tổng deadline của bước triển khai là 15 phút. Pipeline cần dành một phần cho việc submit job, một phần cho quá trình rollout và phần còn lại cho smoke test. Không nên để mỗi lần polling có timeout 15 phút, vì nhiều lần polling có thể làm tổng thời gian vượt xa deadline của workflow.

Nên thiết kế:

- Timeout kết nối đủ ngắn để phát hiện endpoint không truy cập được.
- Timeout của request phù hợp với thao tác đồng bộ thực sự.
- Deadline tổng thể bao phủ cả submit, theo dõi và xác minh.
- Poll interval không tạo tải không cần thiết lên API.
- Timeout riêng cho startup, readiness, migration, drain và smoke test.
- Một khoảng thời gian dự phòng để lưu trạng thái, thu thập log và cleanup.

Timeout phải dựa trên số liệu vận hành. Ví dụ, nếu 99% deployment thường đạt Ready trong 4 phút nhưng một số workload cần warm-up 8 phút, deadline có thể đặt dựa trên mục tiêu dịch vụ và phân phối thực tế, kèm điều kiện dừng rõ. Không tăng timeout vô hạn để che giấu rollout bị treo.

Khi một bước vượt deadline, pipeline cần chuyển sang trạng thái phù hợp: dừng chờ, yêu cầu hủy nếu có thể, truy vấn trạng thái từ xa, giữ lại log và chặn bước promotion. Không nên mặc định timeout đồng nghĩa rollback đã diễn ra.

## 7. Theo dõi tác vụ bất đồng bộ bằng task ID

Một API bất đồng bộ thường phản hồi ngay sau khi tiếp nhận công việc, trước khi công việc hoàn tất. Phản hồi có thể chứa task ID, operation ID hoặc URL trạng thái.

Ví dụ:

~~~http
POST /deployments
Content-Type: application/json

{
  "release": "orders-api-4.8.0",
  "environment": "staging"
}
~~~

Phản hồi minh họa:

~~~http
HTTP/1.1 202 Accepted
Location: /operations/op-8421
Content-Type: application/json

{
  "operationId": "op-8421",
  "state": "queued"
}
~~~

Mã 202 Accepted cho biết request đã được tiếp nhận để xử lý. Caller cần lưu operation ID và theo dõi trạng thái tại endpoint hoặc cơ chế sự kiện được cung cấp.

Một state machine có thể gồm:

~~~text
QUEUED -> RUNNING -> SUCCEEDED
                  -> FAILED
                  -> CANCELLATION_REQUESTED -> CANCELLED
                  -> TIMED_OUT
                  -> UNKNOWN / NEEDS_RECONCILIATION
~~~

Các trạng thái cụ thể tùy nền tảng. Một số hệ thống có thêm PENDING, RETRYING, PARTIALLY_SUCCEEDED hoặc CANCELLED_WITH_SIDE_EFFECTS.

Mỗi tác vụ cần có định danh ổn định và metadata đủ để truy xuất:

- Task/operation ID.
- Release ID hoặc pipeline run ID.
- Artifact digest và config revision.
- Môi trường, service và scope.
- Thời điểm tạo, bắt đầu, cập nhật và kết thúc.
- Trạng thái hiện tại và trạng thái cuối.
- Lý do thất bại hoặc thông tin lỗi có thể chia sẻ an toàn.
- Link đến log, event hoặc execution detail.

Không dựa vào tên hiển thị của job nếu tên có thể được tái sử dụng. ID duy nhất giúp phân biệt lần chạy mới với tác vụ cũ hoặc lần retry.

## 8. Theo dõi bằng polling, callback và event

Có ba cách phổ biến để nhận biết tác vụ bất đồng bộ đã thay đổi trạng thái.

### Polling

Caller định kỳ truy vấn operation ID:

~~~text
submit task
save operation ID

repeat until deadline:
    read task state
    if succeeded: verify outcome
    if failed: stop with failure
    if cancelled: stop with cancelled state
    wait before next poll
~~~

Polling đơn giản và dễ tích hợp với pipeline. Tuy nhiên, poll quá thường xuyên có thể gây tải lên control plane, đặc biệt khi có nhiều release chạy đồng thời. Nên dùng interval có giới hạn, backoff và jitter; tôn trọng Retry-After nếu API cung cấp.

### Callback hoặc webhook

Hệ thống thực thi gửi callback khi tác vụ chuyển trạng thái. Cách này giảm nhu cầu truy vấn liên tục nhưng cần endpoint nhận sự kiện đáng tin cậy, xác thực nguồn gửi, xử lý retry và chống sự kiện trùng.

Webhook có thể được gửi lại nếu receiver không phản hồi. Receiver nên idempotent và lưu event ID đã xử lý. Không tin payload chỉ vì nó đến đúng URL; cần xác minh chữ ký, identity hoặc cơ chế xác thực theo nền tảng.

### Event stream hoặc message

Một hệ thống có thể phát sự kiện vào queue hoặc event stream. Consumer theo dõi event theo operation ID và cập nhật trạng thái. Cách này phù hợp với hệ thống có nhiều workflow hoặc cần audit, nhưng phải xử lý event trễ, trùng và sai thứ tự.

Dù dùng polling, callback hay event, cần có một nguồn trạng thái chuẩn để reconciliation. Không nên để pipeline chỉ dựa vào callback duy nhất; callback có thể bị mất hoặc đến sau khi pipeline đã timeout.

## 9. Xử lý trạng thái trùng, trễ và sai thứ tự

Hệ thống bất đồng bộ có thể gửi một event nhiều lần hoặc gửi event cũ sau event mới. Ví dụ, receiver đã xử lý SUCCEEDED nhưng sau đó nhận callback RUNNING do mạng hoặc queue trễ.

Cần quy định:

- Event ID để nhận diện sự kiện trùng.
- Operation ID để gắn event với tác vụ.
- Version hoặc sequence number để biết trạng thái nào mới hơn.
- Timestamp do nguồn trạng thái đáng tin cậy cấp.
- Quy tắc chuyển trạng thái hợp lệ.
- Cách xử lý event không biết hoặc không thể xác minh.

Không nên chỉ dựa vào timestamp của máy gửi vì clock skew có thể làm sai thứ tự. Nếu hệ thống cung cấp revision hoặc sequence number, ưu tiên dùng nó.

State machine nên ngăn chuyển ngược từ trạng thái cuối sang trạng thái đang chạy. Nếu nhận sự kiện mâu thuẫn, truy vấn trạng thái chuẩn của operation thay vì tự đoán. Một tác vụ đã SUCCEEDED không nên bị đánh dấu FAILED chỉ vì nhận một callback cũ, trừ khi nền tảng định nghĩa rõ trạng thái hậu xử lý có thể thay đổi.

## 10. Timeout, cancellation và task vẫn chạy

Timeout và cancellation là hai khái niệm khác nhau:

- Timeout là caller hoặc hệ thống đã hết thời gian chờ.
- Cancellation là yêu cầu dừng tác vụ được gửi đến thành phần thực thi.
- Cancelled là trạng thái xác nhận tác vụ đã dừng theo semantics của hệ thống.
- Cancellation requested chỉ cho biết yêu cầu hủy đã được tiếp nhận, chưa chứng minh công việc đã dừng.

Khi pipeline timeout, cần quyết định có gửi cancellation hay không. Một số tác vụ không thể hủy giữa chừng, chẳng hạn DDL đã commit, thao tác tạo tài nguyên ở cloud hoặc giao dịch đã được provider chấp nhận. Hệ thống có thể chỉ đánh dấu cancellation requested và để tác vụ hoàn tất bước an toàn hiện tại.

Quy trình xử lý:

1. Ghi nhận operation ID và thời điểm timeout.
2. Truy vấn trạng thái tác vụ từ nguồn chuẩn.
3. Nếu còn chạy và có hỗ trợ cancellation, gửi yêu cầu hủy có định danh.
4. Theo dõi trạng thái cancellation đến khi xác nhận hoặc hết deadline.
5. Nếu không thể xác nhận, đánh dấu unknown/needs reconciliation.
6. Không khởi chạy lại thao tác tạo tài nguyên hoặc side effect cho đến khi xác định trạng thái lần đầu.
7. Sau khi task kết thúc, xác minh tài nguyên và dữ liệu thực tế.

Không xóa job hoặc operation record ngay sau timeout. Record là bằng chứng cần thiết để biết công việc đã đi đến đâu và hỗ trợ điều tra.

## 11. Retry tác vụ bất đồng bộ một cách an toàn

Retry một request tạo task có thể tạo nhiều operation nếu API không hỗ trợ idempotency. Ví dụ, pipeline gửi POST /deployments, nhận timeout trước khi thấy operation ID rồi gửi lại. Server có thể đã tạo operation đầu tiên; request thứ hai tạo operation khác.

Có thể giảm rủi ro bằng idempotency key hoặc client request ID:

- Caller tạo một ID duy nhất cho ý định triển khai.
- Gửi ID cùng request khởi tạo.
- Server bảo đảm request lặp cùng ID trả lại operation hiện có hoặc kết quả tương đương.
- Cùng ID nhưng payload khác phải bị từ chối hoặc xử lý theo hợp đồng rõ.
- Caller lưu operation ID ngay khi nhận được.

Nếu API không hỗ trợ idempotency, sau timeout cần truy vấn theo release ID, request correlation ID hoặc metadata trước khi gửi lại. Không dùng retry tự động khi trạng thái operation đầu tiên chưa xác định.

Retry polling khác với retry submit. Polling là đọc trạng thái và thường an toàn hơn, nhưng vẫn cần backoff và deadline. Submit có thể tạo side effect nên cần idempotency hoặc reconciliation.

## 12. Orchestration gate cho các tác vụ dài

Một workflow triển khai có thể gồm nhiều bước đồng bộ và bất đồng bộ:

~~~mermaid
flowchart TD
    A["Validate release inputs"] --> B["Submit migration operation"]
    B --> C["Lưu operation ID"]
    C --> D["Theo dõi migration"]
    D --> E{"Migration succeeded?"}
    E -- "No" --> X["Block deployment và điều tra"]
    E -- "Yes" --> F["Submit application rollout"]
    F --> G["Theo dõi rollout operation"]
    G --> H{"Rollout succeeded?"}
    H -- "No" --> Y["Dừng hoặc phục hồi theo policy"]
    H -- "Yes" --> I["Smoke test và outcome verification"]
    I --> J{"Outcome đạt?"}
    J -- "No" --> Y
    J -- "Yes" --> K["Cho phép promotion"]
~~~

Mỗi gate cần xác định:

- Điều kiện đầu vào.
- Tác vụ được gọi và định danh trả về.
- Deadline và polling policy.
- Các trạng thái được phép chuyển tiếp.
- Hành động khi failed, cancelled, timed out hoặc unknown.
- Bằng chứng cần lưu.
- Người hoặc hệ thống có quyền tiếp tục workflow.

Không cho bước sau chạy chỉ vì bước trước đã submit thành công. Ví dụ, migration operation cần ở trạng thái terminal thành công và schema verification đạt trước khi application rollout bắt đầu. Application rollout cần hoàn tất và smoke test đạt trước khi traffic được mở rộng.

Với workflow dài, lưu trạng thái ở nơi bền vững để pipeline có thể resume sau khi runner restart. Không giữ toàn bộ trạng thái chỉ trong biến môi trường hoặc bộ nhớ process.

## 13. Giữ trạng thái và khả năng tiếp tục sau khi runner bị mất

Pipeline runner có thể bị restart, worker bị thu hồi hoặc session CI/CD hết hạn trong khi tác vụ từ xa vẫn tiếp tục. Vì vậy, workflow cần lưu operation ID và các metadata cần thiết trước khi chờ.

Một bản ghi workflow có thể gồm:

~~~yaml
workflow_id: release-orders-staging-842
release_id: orders-api-4.8.0
environment: staging
steps:
  migration:
    operation_id: op-migrate-842
    state: succeeded
  rollout:
    operation_id: op-rollout-842
    state: running
deadline: "2026-12-02T10:00:00Z"
~~~

Đây là dữ liệu minh họa, không phải định dạng bắt buộc. Trong hệ thống thực tế, cần lưu timestamp theo chuẩn, timezone rõ ràng, trạng thái chuẩn hóa và đường dẫn đến log/bằng chứng. Không lưu secret trong workflow record.

Khi runner mới tiếp quản:

1. Đọc workflow record.
2. Truy vấn trạng thái operation hiện tại từ control plane.
3. So sánh với trạng thái đã lưu.
4. Cập nhật record theo nguồn trạng thái chuẩn.
5. Tiếp tục polling hoặc chạy bước tiếp theo nếu gate đạt.
6. Không submit lại operation chỉ vì runner cũ đã biến mất.

Cần có quy tắc cho record bị bỏ dở quá lâu, operation không còn truy vấn được hoặc nguồn trạng thái đã hết retention. Khi không thể xác minh, chuyển sang needs reconciliation và yêu cầu đối soát thay vì tự động xem là thành công.

## 14. Phân loại lỗi và chính sách retry

Một workflow tốt phân loại lỗi trước khi quyết định retry:

| Loại lỗi | Ví dụ | Hành động |
|---|---|---|
| Input/configuration | Manifest sai, thiếu biến bắt buộc | Dừng; sửa đầu vào |
| Authentication/authorization | Token hết hạn, thiếu quyền | Dừng hoặc làm mới credential theo policy |
| Transient infrastructure | API tạm 503, network reset | Retry có giới hạn nếu thao tác an toàn |
| Capacity/quota | Hết quota, không schedule được Pod | Chờ hoặc điều chỉnh capacity theo policy |
| Application failure | Crash loop, health check fail | Dừng rollout và điều tra |
| Deadline exceeded | Vượt thời gian chờ | Truy vấn task, cancel nếu an toàn, reconcile |
| Unknown outcome | Caller mất kết nối sau submit | Tìm operation hiện có trước khi retry |
| Partial completion | Một số tài nguyên đã thay đổi | Đối soát trạng thái và chạy recovery có kiểm soát |

Retry policy nên có số lần tối đa, backoff, jitter và tổng deadline. Với thao tác tạo tài nguyên hoặc side effect, retry cần idempotency key hoặc cơ chế phát hiện operation đã tồn tại. Không retry một migration hoặc một lệnh thanh toán không idempotent chỉ vì pipeline thấy timeout.

## 15. Quan sát và audit tác vụ tự động

Để điều tra workflow, cần nối được pipeline run, command, operation, resource và release. Một task record nên cho biết:

- Workflow ID và pipeline run ID.
- Command/action đã gọi cùng version của công cụ.
- Exit code và stdout/stderr location.
- Operation ID và state transitions.
- Deadline, timeout, cancellation request và kết quả.
- Artifact digest, config revision và target environment.
- Tài nguyên được tạo hoặc thay đổi.
- Retry count, lý do retry và idempotency key reference.
- Smoke test, health và outcome verification.
- Actor hoặc service identity thực hiện.

Một số metric nên theo dõi:

| Metric | Mục đích |
|---|---|
| Command failure rate | Phát hiện lệnh hoặc wrapper thường xuyên thất bại |
| Exit code distribution | Nhận biết mã lỗi tăng bất thường |
| Operation duration | Đo thời gian tác vụ bất đồng bộ |
| Queue wait duration | Phân biệt chờ tài nguyên với thời gian thực thi |
| Timeout count | Phát hiện deadline không phù hợp hoặc hệ thống chậm |
| Cancellation completion time | Đo thời gian từ yêu cầu hủy đến khi dừng |
| Unknown operation count | Theo dõi tác vụ cần reconciliation |
| Retry count per workflow | Phát hiện retry storm hoặc thao tác không ổn định |

Stdout và stderr nên được lưu riêng hoặc gắn nhãn rõ ràng. Không ghi token, mật khẩu, private key hoặc payload nhạy cảm. Dùng correlation ID để nối log giữa pipeline và hệ thống thực thi.

## 16. Ví dụ: pipeline chờ migration và rollout bất đồng bộ

Giả sử một pipeline phát hành Orders API cần chạy migration job rồi mới triển khai application. Migration API trả operation ID và xử lý trong vài phút.

Quy trình:

1. Pipeline gửi yêu cầu migration với release ID và idempotency key ổn định.
2. API trả operation ID op-migrate-842.
3. Pipeline lưu ID vào workflow record.
4. Pipeline polling trạng thái theo interval tăng dần, có jitter và deadline tổng thể.
5. Khi trạng thái SUCCEEDED, pipeline đọc migration ledger và kiểm tra schema.
6. Nếu trạng thái FAILED, pipeline lưu lỗi và chặn rollout.
7. Nếu timeout, pipeline truy vấn operation ID. Nếu vẫn RUNNING, có thể tiếp tục chờ trong giới hạn hoặc gửi cancellation nếu policy cho phép; không submit migration mới.
8. Khi migration gate đạt, pipeline submit rollout và lưu operation ID riêng.
9. Pipeline chờ rollout hoàn tất, sau đó kiểm tra replica Ready, đúng image digest và smoke test.
10. Chỉ khi outcome verification đạt, pipeline mới cho phép promotion.

Nếu runner CI bị restart sau bước 4, runner mới đọc workflow record và tiếp tục theo dõi op-migrate-842. Nó không tạo migration thứ hai. Đây là lý do operation ID và trạng thái workflow phải được lưu bền vững.

## 17. Checklist mã thoát, timeout và tác vụ bất đồng bộ

Trước khi tự động hóa một bước triển khai, hãy xác nhận:

- [ ] Exit code success và các mã đặc biệt được định nghĩa theo hợp đồng của công cụ.
- [ ] Wrapper, shell, pipeline action và container entrypoint bảo toàn mã thoát của lệnh chính.
- [ ] Stdout và stderr được thu thập, phân biệt và bảo vệ dữ liệu nhạy cảm.
- [ ] Process result được phân biệt với task result và outcome verification.
- [ ] Các loại timeout và thành phần thực thi từng timeout được xác định.
- [ ] Overall deadline bao phủ submit, polling, retry và xác minh.
- [ ] Timeout không bị hiểu nhầm là tác vụ từ xa đã dừng.
- [ ] Tác vụ bất đồng bộ có operation ID và state machine rõ ràng.
- [ ] Polling có backoff, jitter, giới hạn và tôn trọng Retry-After.
- [ ] Callback/event được xác thực và xử lý trùng hoặc sai thứ tự.
- [ ] Cancellation requested được phân biệt với cancelled.
- [ ] Submit retry có idempotency hoặc bước tìm operation hiện có.
- [ ] Workflow state được lưu bền vững để resume sau khi runner mất.
- [ ] Trạng thái unknown hoặc partial completion dẫn đến reconciliation.
- [ ] Release gate chỉ mở khi task terminal thành công và outcome verification đạt.
- [ ] Log, metric, audit và operation record có thể truy xuất theo release ID.

Mã thoát cho biết tiến trình báo kết quả gì; timeout cho biết caller đã hết thời gian chờ; task ID và state machine cho phép theo dõi công việc tiếp tục chạy sau khi request khởi tạo kết thúc. Khi automation bảo toàn mã thoát, lưu operation ID, phân biệt timeout với cancellation và xác minh trạng thái cuối cùng, pipeline có thể điều phối các bước dài mà không nhầm việc được tiếp nhận với việc đã hoàn tất.


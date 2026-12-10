# Bù trừ, khôi phục và tiếp tục công việc bị ngắt

## Mục tiêu học tập

Sau bài học, bạn có thể phân biệt retry, resume, rollback, compensation và reconciliation; xác định trạng thái cần lưu để một công việc có thể tiếp tục sau khi tiến trình bị dừng; thiết kế checkpoint và idempotency để tránh lặp tác động; xây dựng chính sách retry theo loại lỗi, thời hạn và ngân sách; mô hình hóa quy trình nhiều bước có bù trừ; xử lý message được giao lại, worker chết và kết quả bên ngoài chưa rõ; và thiết kế test chứng minh công việc được khôi phục đúng, không bỏ sót hoặc nhân đôi tác động.

## 1. Công việc bị ngắt cần khôi phục điều gì?

Một công việc có thể kéo dài qua nhiều bước và phụ thuộc vào database, message queue, dịch vụ bên ngoài hoặc người dùng. Ví dụ, xử lý một đơn hàng có thể gồm:

1. Kiểm tra đơn và địa chỉ.
2. Giữ tồn kho.
3. Thu tiền qua payment provider.
4. Tạo yêu cầu giao hàng.
5. Gửi thông báo xác nhận.
6. Đánh dấu quy trình hoàn tất.

Nếu tiến trình dừng sau bước 3, khi khởi động lại hệ thống cần biết:
- Công việc nào đang được xử lý.
- Bước nào đã hoàn tất bền vững.
- Bước nào đang chạy hoặc có kết quả chưa rõ.
- Những tác động nào đã xảy ra ở hệ thống khác.
- Có thể tiếp tục từ đâu mà không làm lặp tác động.
- Nếu không thể tiếp tục, cần bù trừ hay chuyển sang xử lý thủ công.

**Khôi phục và tiếp tục công việc bị ngắt** là quá trình đưa một workflow hoặc tác vụ đang dở về trạng thái nhất quán, rồi tiếp tục từ một điểm an toàn hoặc kết thúc theo chính sách đã định.

Một hệ thống đáng tin cậy không phụ thuộc vào việc một worker chạy liên tục từ đầu tới cuối. Nó lưu đủ trạng thái để một worker khác có thể tiếp quản sau crash, restart, timeout, deployment hoặc mất kết nối.

## 2. Phân biệt retry, resume, rollback, compensation và reconciliation

Các khái niệm này thường được dùng cùng nhau nhưng giải quyết những vấn đề khác nhau.

| Cơ chế | Mục đích | Ví dụ |
|---|---|---|
| Retry | Thử lại một thao tác có khả năng thành công sau lỗi tạm thời | Gọi lại dịch vụ sau lỗi 503 |
| Resume | Tiếp tục workflow từ checkpoint hoặc bước chưa hoàn tất | Tiếp tục tạo báo cáo từ phân đoạn thứ 4 |
| Rollback | Hủy các thay đổi chưa commit trong một transaction cục bộ | Database rollback khi ghi ledger thất bại |
| Compensation | Thực hiện hành động nghiệp vụ bù cho tác động đã xảy ra | Refund sau khi payment đã capture |
| Replay | Phát lại một input hoặc message để xử lý lại | Đọc lại event từ offset đã lưu |
| Reconciliation | Đối chiếu trạng thái giữa các hệ thống để xác định kết quả thực tế | Tra cứu payment provider sau timeout |

### 2.1. Retry không đồng nghĩa với resume

Retry thường lặp lại một thao tác hoặc một lần thực thi. Resume tiếp tục một quy trình từ trạng thái đã lưu. Nếu workflow có 10 bước và 8 bước đã hoàn tất, retry toàn bộ workflow có thể lặp 8 tác động trước đó. Resume đúng cách sẽ bỏ qua các bước đã hoàn tất và xử lý phần còn lại.

Một workflow có thể vừa resume vừa retry:
- Resume từ bước thanh toán.
- Bước thanh toán trước đó có kết quả chưa rõ.
- Hệ thống tra cứu hoặc retry thao tác thanh toán bằng cùng idempotency key.
- Khi biết kết quả, workflow tiếp tục bước giao hàng.

### 2.2. Rollback không thay thế compensation

Rollback chỉ áp dụng cho thay đổi nằm trong ranh giới transaction có thể rollback. Nếu một dịch vụ bên ngoài đã gửi tiền, tạo vận đơn hoặc phát thông báo, database rollback không thể xóa hành động đó.

Compensation là một hành động mới nhằm đưa nghiệp vụ về trạng thái được chấp nhận. Refund không làm cho payment capture chưa từng xảy ra; nó tạo một giao dịch hoàn tiền có liên kết với giao dịch gốc.

### 2.3. Reconciliation cần thiết khi kết quả chưa rõ

Timeout không chứng minh thao tác thất bại. Server có thể đã xử lý request nhưng response bị mất. Khi đó, retry mù có thể tạo tác động thứ hai.

Reconciliation tra cứu nguồn có thẩm quyền, ví dụ payment provider, để xác định:
- Giao dịch chưa được tạo.
- Giao dịch đã thành công.
- Giao dịch bị từ chối.
- Giao dịch đang xử lý.
- Không thể xác định và cần chờ hoặc can thiệp.

Không chuyển một trạng thái UNKNOWN thành FAILED chỉ vì client hết thời gian chờ.

## 3. Mô hình trạng thái của công việc

Một workflow bền vững cần có trạng thái được lưu rõ ràng. Ví dụ:

| Trạng thái | Ý nghĩa | Hành động có thể thực hiện |
|---|---|---|
| PENDING | Đã tạo, chưa bắt đầu | Worker có thể nhận |
| RUNNING | Đang được worker sở hữu | Tiếp tục bước hiện tại |
| WAITING_RETRY | Gặp lỗi tạm thời, chờ thời điểm thử lại | Retry khi đến hạn |
| WAITING_EXTERNAL | Đang chờ hệ thống ngoài hoặc callback | Poll hoặc nhận callback |
| COMPENSATING | Đang thực hiện các hành động bù | Tiếp tục bù từ checkpoint |
| COMPENSATION_RETRY | Hành động bù gặp lỗi tạm thời | Thử lại khi đến hạn |
| COMPENSATION_FAILED | Không thể hoàn tất bù tự động theo retry policy | Chuyển MANUAL_REVIEW hoặc xử lý theo chính sách |
| COMPENSATED | Các hành động bù bắt buộc đã được xác nhận | Giữ trạng thái cuối và audit trail |
| COMPLETED | Tất cả bước bắt buộc đã hoàn tất | Không chạy lại |
| FAILED | Thất bại cuối cùng theo chính sách | Báo lỗi hoặc chuyển xử lý |
| MANUAL_REVIEW | Kết quả không rõ hoặc cần quyết định nghiệp vụ | Điều tra và xử lý thủ công |
| CANCELLED | Đã được hủy theo hợp đồng | Dọn hoặc bù các tác động cần thiết |

Trạng thái nên phản ánh tiến độ nghiệp vụ, không chỉ trạng thái của process hoặc thread. Một worker có thể chết trong khi workflow vẫn ở RUNNING; hệ thống cần cơ chế lease hoặc heartbeat để xác định khi nào worker khác được phép tiếp quản.

### 3.1. Trạng thái workflow và trạng thái từng bước

Một workflow có thể có trạng thái tổng thể RUNNING nhưng từng bước có trạng thái riêng:

| Bước | Trạng thái ví dụ |
|---|---|
| ValidateOrder | SUCCEEDED |
| ReserveInventory | SUCCEEDED |
| CapturePayment | UNKNOWN |
| CreateShipment | NOT_STARTED |
| NotifyCustomer | NOT_STARTED |

Không nên chỉ lưu một số thứ tự bước nếu workflow có nhánh, retry hoặc compensation. Cần ghi nhận trạng thái từng bước và quan hệ phụ thuộc để biết bước nào có thể chạy tiếp.

### 3.2. Trạng thái không được nhảy tùy tiện

Định nghĩa các chuyển trạng thái hợp lệ. Ví dụ:
- PENDING → RUNNING.
- RUNNING → WAITING_RETRY.
- WAITING_RETRY → RUNNING.
- RUNNING → WAITING_EXTERNAL.
- WAITING_EXTERNAL → RUNNING.
- RUNNING → COMPLETED.
- RUNNING → COMPENSATING.
- COMPENSATING → COMPENSATION_RETRY.
- COMPENSATION_RETRY → COMPENSATING.
- COMPENSATING → COMPENSATION_FAILED hoặc COMPENSATED.
- COMPENSATION_FAILED → MANUAL_REVIEW.
- RUNNING → FAILED nếu lỗi đã được xác định là cuối cùng.

Cần ngăn một worker cũ ghi đè trạng thái do worker mới đã tiếp quản. Điều này liên quan đến optimistic locking, lease và fencing token.

## 4. Checkpoint: lưu tiến độ tại điểm có thể tiếp tục

**Checkpoint** là bản ghi trạng thái bền vững mô tả tiến độ của công việc tại một điểm đã xác định. Khi worker bị dừng, worker mới đọc checkpoint để biết việc gì đã hoàn tất và cần tiếp tục ở đâu.

Một checkpoint có thể chứa:
- workflow_id hoặc job_id.
- step_id hiện tại.
- trạng thái của bước.
- input reference hoặc phiên bản input.
- output reference đã lưu.
- idempotency key của tác động.
- số lần thử.
- thời điểm retry tiếp theo.
- phiên bản workflow.
- lease owner và lease expiry.
- thời điểm cập nhật.
- mã lỗi và thông tin chẩn đoán phù hợp.

Không nên lưu toàn bộ payload lớn hoặc dữ liệu nhạy cảm vào checkpoint nếu có thể lưu tham chiếu tới nơi lưu trữ an toàn. Hãy áp dụng chính sách phân quyền, mã hóa và thời hạn lưu.

### 4.1. Chọn ranh giới checkpoint

Checkpoint nên được ghi tại ranh giới mà trạng thái có thể được diễn giải rõ. Ví dụ:
- Sau khi một bước hoàn tất và kết quả đã được lưu bền vững.
- Sau khi outbox record được commit cùng thay đổi nghiệp vụ.
- Sau khi provider xác nhận và kết quả đã được lưu.
- Sau khi một phân đoạn dữ liệu đã được ghi và có thể nhận diện duy nhất.

Không checkpoint ở giữa một thao tác mà không biết thao tác đã có hiệu lực hay chưa. Nếu crash xảy ra đúng thời điểm đó, hệ thống phải có cách xác định kết quả hoặc thực hiện lại an toàn.

### 4.2. Cập nhật tác động và checkpoint một cách nhất quán

Với thay đổi nằm trong cùng database, nên ghi dữ liệu nghiệp vụ và trạng thái bước trong cùng transaction khi có thể.

Ví dụ:
1. Cập nhật trạng thái đơn.
2. Ghi ledger.
3. Ghi outbox event.
4. Cập nhật step status thành SUCCEEDED.
5. Commit tất cả trong cùng transaction.

Nếu transaction rollback, cả thay đổi nghiệp vụ và checkpoint tương ứng đều rollback. Nếu commit thành công, worker tiếp quản thấy cả hai.

Một lỗi thiết kế là ghi checkpoint trước khi thực hiện side effect:
- Checkpoint ghi bước đã xong.
- Worker crash trước khi ghi dữ liệu.
- Worker mới bỏ qua bước.
- Tác động bị mất.

Một lỗi khác là thực hiện side effect trước, rồi crash trước khi ghi checkpoint:
- Side effect đã xảy ra.
- Checkpoint vẫn cho thấy chưa hoàn tất.
- Worker mới chạy lại và có thể tạo tác động trùng.

Với external side effect, cần idempotency key, tra cứu trạng thái hoặc cơ chế inbox/outbox để xử lý khoảng trống giữa hai hệ thống.

### 4.3. Ví dụ cấu trúc checkpoint

~~~json
{
  "workflowId": "ORDER-2026-1008",
  "workflowVersion": 3,
  "currentStep": "CapturePayment",
  "status": "WAITING_EXTERNAL",
  "steps": {
    "ValidateOrder": {
      "status": "SUCCEEDED"
    },
    "ReserveInventory": {
      "status": "SUCCEEDED",
      "reservationId": "RES-501"
    },
    "CapturePayment": {
      "status": "UNKNOWN",
      "idempotencyKey": "ORDER-2026-1008-PAYMENT"
    },
    "CreateShipment": {
      "status": "NOT_STARTED"
    }
  },
  "attempt": 2,
  "updatedAt": "2026-12-10T10:15:00Z"
}
~~~

Đây là ví dụ minh họa. Cần tránh lưu thông tin thẻ hoặc bí mật thanh toán vào checkpoint. Các ID nhạy cảm nên được lưu theo chính sách bảo mật và chỉ giữ dữ liệu cần thiết để tiếp tục.

## 5. Tiếp tục workflow từ checkpoint

Một thuật toán resume cơ bản:

1. Tìm workflow chưa ở trạng thái cuối.
2. Nhận quyền xử lý bằng lease hoặc cơ chế khóa phù hợp.
3. Đọc checkpoint mới nhất.
4. Xác minh phiên bản workflow và dữ liệu đầu vào.
5. Tải trạng thái từng bước.
6. Bỏ qua các bước đã hoàn tất bền vững.
7. Với bước UNKNOWN, tra cứu hệ thống có thẩm quyền trước khi retry.
8. Với bước có lỗi tạm thời, kiểm tra retry policy và thời hạn.
9. Tiếp tục bước tiếp theo có thể chạy.
10. Ghi checkpoint sau từng ranh giới thành công.
11. Khi hoàn tất, chuyển workflow sang trạng thái cuối.
12. Giải phóng lease.

Pseudocode:

~~~python
def resume_workflow(workflow_id):
    lease = acquire_lease(workflow_id)
    if lease is None:
        return "OWNED_BY_ANOTHER_WORKER"

    try:
        state = load_checkpoint(workflow_id)

        validate_workflow_version(state)
        validate_input_reference(state)

        for step in ordered_steps(state):
            if step.status == "SUCCEEDED":
                continue

            if step.status == "UNKNOWN":
                outcome = reconcile(step)

                if outcome == "SUCCEEDED":
                    persist_step_success(step, outcome)
                    continue

                if outcome == "FAILED":
                    transition_to_failure_or_compensation(step)
                    return "FAILURE_POLICY_APPLIED"

                return mark_waiting_external(step)

            result = execute_or_retry(step)
            if result == "RETRY_LATER":
                return mark_waiting_retry(step)
            if result == "FAILED":
                transition_to_failure_or_compensation(step)
                return "FAILURE_POLICY_APPLIED"
            persist_step_success(step, result)

        mark_workflow_completed(workflow_id)
        return "COMPLETED"
    finally:
        release_lease_if_owned(lease.owner_id, lease.fencing_token)
~~~

Đây là pseudocode khái quát. Trong triển khai thực tế, các thao tác ghi trạng thái cần kiểm tra lease/fencing token và dùng transaction phù hợp. Không để worker cũ tiếp tục ghi sau khi lease đã hết hạn và worker mới tiếp quản.

## 6. Idempotency: điều kiện để có thể chạy lại an toàn

**Idempotency (tính lặp an toàn)** nghĩa là thực hiện cùng một thao tác logic nhiều lần tạo ra cùng kết quả nghiệp vụ như thực hiện một lần, theo phạm vi và thời hạn được quy định.

Ví dụ:
- Gửi lại yêu cầu thanh toán với cùng key không capture tiền lần thứ hai.
- Xử lý lại cùng message không tạo thêm một ledger entry.
- Tiếp tục tạo báo cáo không thêm lại các dòng đã ghi.
- Gửi lại lệnh giữ tồn kho không giữ thêm một lần.

### 6.1. Idempotency key

Một key nên:
- Đại diện cho một thao tác nghiệp vụ logic.
- Có phạm vi duy nhất được xác định, ví dụ theo merchant, tenant hoặc workflow.
- Được giữ ổn định qua retry và resume.
- Được lưu cùng fingerprint của payload.
- Có thời hạn lưu đủ dài so với cửa sổ retry và replay.
- Không chứa bí mật hoặc thông tin cá nhân không cần thiết.

Nếu cùng key được gửi với payload khác, hệ thống cần xử lý theo hợp đồng, thường là từ chối xung đột thay vì âm thầm dùng kết quả cũ cho request mới.

### 6.2. Idempotency không chỉ là lưu response

Lưu response theo key có thể giúp trả lại kết quả cũ, nhưng cần bảo vệ cả side effect:
- Tạo một transaction.
- Ghi một bộ ledger entry.
- Phát một logical event.
- Áp dụng một lần cập nhật trạng thái.

Việc kiểm tra key và ghi tác động phải được thực hiện nguyên tử hoặc có cơ chế chống race. Nếu hai worker cùng kiểm tra “key chưa tồn tại” rồi cùng tạo tác động, idempotency vẫn bị phá vỡ.

### 6.3. At-least-once và hiệu ứng exactly-once

Trong hệ thống phân tán, message hoặc request thường có thể được giao lại. Thay vì giả định một message chỉ được xử lý đúng một lần, hãy thiết kế consumer an toàn khi nhận nhiều lần.

Một mô hình phổ biến:
- Broker giao message theo at-least-once.
- Consumer lưu message ID hoặc idempotency key trong inbox/dedup table.
- Việc áp dụng thay đổi nghiệp vụ và đánh dấu message đã xử lý nằm trong cùng transaction.
- Lần giao lại chỉ đọc kết quả đã xử lý và không áp dụng side effect lần nữa.

Đây là cách tạo hiệu ứng nghiệp vụ như exactly-once trong phạm vi được kiểm soát. Nó không có nghĩa mọi thành phần mạng hoặc hệ thống ngoài chỉ nhận message đúng một lần.

## 7. Retry theo loại lỗi

Không phải lỗi nào cũng nên retry. Retry lỗi không thể phục hồi chỉ làm tăng tải và kéo dài thời gian thất bại.

### 7.1. Phân loại lỗi

| Loại lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Transient | 503, kết nối tạm mất, lock contention | Retry có giới hạn |
| Permanent | Dữ liệu sai, không đủ quyền, vi phạm quy tắc | Không retry tự động |
| Conflict | Version không khớp, idempotency key dùng payload khác | Đọc trạng thái hoặc yêu cầu xử lý phù hợp |
| Unknown outcome | Timeout sau khi gửi request, mất response | Reconcile trước khi retry |
| Cancelled | Người dùng hoặc hệ thống hủy | Dừng theo chính sách và bù nếu cần |
| Poison input | Message luôn gây lỗi do payload hoặc code | Cách ly, DLQ hoặc xử lý thủ công |

Lỗi có thể được phân loại khác nhau tùy dịch vụ. Ví dụ, HTTP 429 có thể retry sau Retry-After; HTTP 409 có thể là conflict không nên retry ngay; một số 5xx có kết quả chưa rõ nếu server đã thực hiện side effect trước khi trả lỗi.

### 7.2. Exponential backoff

Một retry policy phổ biến tăng khoảng chờ theo cấp số nhân:

\[
delay_n = min(maxDelay,\ baseDelay \times 2^{n-1})
\]

Ví dụ base delay 1 giây và max delay 16 giây:

| Lần retry | Thời gian chờ cơ sở |
|---|---:|
| 1 | 1 giây |
| 2 | 2 giây |
| 3 | 4 giây |
| 4 | 8 giây |
| 5 trở đi | Tối đa 16 giây |

Không phải mọi lỗi đều nên dùng cùng một lịch. Hãy tôn trọng Retry-After nếu hợp đồng cung cấp và đặt giới hạn tổng thời gian.

### 7.3. Jitter

Nếu nhiều worker cùng retry theo một lịch cố định, chúng có thể tạo tải dồn vào cùng thời điểm. Jitter thêm biến thiên ngẫu nhiên vào thời gian chờ để phân tán request.

Ví dụ full jitter:
- Tính backoff cap cho lần thử.
- Chọn delay ngẫu nhiên từ 0 đến cap.
- Không vượt deadline còn lại.

Khi test, không assert một delay ngẫu nhiên chính xác. Tiêm clock và random source giả để xác minh giới hạn, số lần thử và deadline một cách xác định.

### 7.4. Retry budget và deadline

Một policy nên giới hạn:
- Số lần thử tối đa.
- Tổng thời gian được phép.
- Số lần retry toàn hệ thống hoặc theo dependency.
- Mức tải phát sinh do retry.
- Thời điểm dừng trước deadline của workflow.

Nếu mỗi bước có 5 lần retry và workflow có 10 bước, tổng số lần gọi có thể tăng rất lớn. Cần có retry budget ở cấp workflow hoặc dependency.

### 7.5. Retry chỉ khi thao tác an toàn

Trước khi retry, hỏi:
- Thao tác có idempotent không?
- Kết quả lần trước đã rõ chưa?
- Có idempotency key ổn định không?
- Có thể tra cứu trạng thái trước không?
- Có side effect nào đã xảy ra chưa?
- Deadline và retry budget còn không?

Không tự động retry một lệnh thu tiền hoặc gửi email nếu không có cách chống tác động trùng.

## 8. Compensation trong workflow nhiều bước

Một workflow nhiều hệ thống thường không thể dùng một database transaction duy nhất. Mỗi bước có thể commit riêng. Khi một bước sau thất bại, hệ thống dùng **saga** hoặc quy trình bù trừ để đưa nghiệp vụ về trạng thái được chấp nhận.

Ví dụ đặt hàng:
1. ReserveInventory.
2. CapturePayment.
3. CreateShipment.
4. ConfirmOrder.

Nếu CreateShipment thất bại sau khi payment đã capture, quy trình có thể:
- Giải phóng tồn kho.
- Refund payment.
- Đánh dấu order là CANCELLED hoặc COMPENSATION_PENDING.
- Ghi audit trail liên kết các hành động.

### 8.1. Compensation không nhất thiết là phép đảo chính xác

Một số hành động không thể đảo ngược hoàn toàn:
- Email đã gửi không thể thu hồi.
- Event đã được consumer xử lý không thể xóa lịch sử.
- Hàng đã giao cần quy trình trả hàng.
- Payment capture cần refund, có thể mất thời gian và phí.
- Một reservation hết hạn có thể cần tạo reservation mới.

Compensation là hành động nghiệp vụ mới có ý nghĩa riêng, không phải xóa dấu vết của hành động trước.

### 8.2. Bù theo thứ tự ngược

Nếu các bước được thực hiện tuần tự và phụ thuộc nhau, compensation thường được thực hiện theo thứ tự ngược. Quy tắc nghiệp vụ có thể yêu cầu thứ tự khác để bảo đảm an toàn, nhưng phải xác định rõ quan hệ phụ thuộc và điều kiện trước/sau:

| Bước đã hoàn tất | Compensation có thể có |
|---|---|
| ConfirmOrder | CancelOrder hoặc chuyển trạng thái điều chỉnh |
| CreateShipment | CancelShipment hoặc RequestReturn |
| CapturePayment | RefundPayment |
| ReserveInventory | ReleaseReservation |

Không phải mọi bước đều có compensation. Có thể chỉ cần ghi nhận và thông báo nếu hành động không thể đảo ngược.

### 8.3. Compensation cũng có thể thất bại

Refund có thể timeout, provider có thể từ chối hoặc service có thể không khả dụng. Khi đó workflow không được đánh dấu COMPENSATED chỉ vì đã gửi request refund.

Cần trạng thái riêng:
- COMPENSATING.
- COMPENSATION_RETRY.
- COMPENSATED.
- COMPENSATION_FAILED.
- MANUAL_REVIEW.

Lưu từng compensation step, attempt, kết quả provider và liên kết tới hành động gốc. Retry compensation phải idempotent.

## 9. Tiếp tục công việc xử lý message

Với message queue, một worker thường:
1. Nhận message.
2. Xử lý nghiệp vụ.
3. Ghi kết quả.
4. Acknowledge message.

Nếu worker acknowledge trước khi ghi kết quả bền vững rồi crash, message có thể mất. Nếu worker ghi kết quả xong nhưng crash trước acknowledge, message có thể được giao lại.

### 9.1. Acknowledge sau khi kết quả đã bền vững

Quy tắc thường dùng:
- Chỉ acknowledge sau khi thay đổi nghiệp vụ và trạng thái xử lý đã commit.
- Nếu crash trước commit, message có thể được giao lại.
- Nếu crash sau commit nhưng trước ack, lần giao lại phải được nhận diện bằng inbox/dedup key.
- Không đánh dấu message thành công khi side effect chưa được xác nhận.

### 9.2. Offset trong log-based broker

Với broker lưu message theo partition và offset, consumer cần commit offset theo thứ tự phù hợp với mức song song. Nếu commit offset vượt qua message chưa xử lý xong, restart có thể bỏ qua message đó.

Nếu xử lý song song:
- Theo dõi các offset đã hoàn tất.
- Chỉ commit offset kế tiếp sau dãy offset liên tục cao nhất đã hoàn tất, theo semantics của broker.
- Hoặc dùng mô hình consumer/partition phù hợp để giữ thứ tự.
- Bảo đảm việc ghi kết quả và commit offset có chiến lược nhất quán.

Offset là tiến độ đọc, không tự chứng minh tác động nghiệp vụ đã commit. Cần phối hợp với transaction hoặc inbox/outbox.

### 9.3. Visibility timeout và lease của message

Một số queue ẩn message trong khoảng visibility timeout sau khi worker nhận. Nếu worker chạy lâu hơn thời hạn, message có thể được giao cho worker khác trong khi worker cũ vẫn đang xử lý.

Có thể:
- Gia hạn visibility/lease khi còn làm việc.
- Dùng idempotency để chống xử lý trùng.
- Dùng fencing token hoặc version để ngăn worker cũ ghi.
- Đặt deadline và giới hạn thời gian xử lý.
- Chia công việc dài thành các bước có checkpoint.

### 9.4. Dead-letter queue

Message bị lỗi liên tục có thể được chuyển vào dead-letter queue (DLQ). DLQ giúp cách ly poison message và ngăn retry vô hạn.

Khi đưa vào DLQ, cần lưu:
- Message ID và correlation ID.
- Số lần thử.
- Lỗi cuối cùng.
- Consumer/version đã xử lý.
- Thời điểm và nguyên nhân cách ly.
- Cách replay hoặc xử lý thủ công.

Replay từ DLQ phải giữ idempotency và kiểm tra xem tác động trước đó có xảy ra một phần hay chưa.

## 10. Lease, heartbeat và fencing token khi worker tiếp quản

Một workflow có thể bị bỏ lại ở RUNNING khi worker chết hoặc mất mạng. Worker mới cần biết khi nào có thể tiếp quản.

### 10.1. Lease

Lease là quyền sở hữu có thời hạn. Worker nhận lease đến một thời điểm. Nếu worker không gia hạn và lease hết hạn, worker khác có thể tiếp quản.

Lease cần:
- workflow/job ID.
- owner ID.
- expiration time.
- heartbeat hoặc renew interval.
- cơ chế lấy lease nguyên tử.
- giới hạn thời gian xử lý.

Lease không bảo đảm worker cũ đã dừng. Worker có thể bị pause lâu, mất kết nối rồi hoạt động trở lại sau khi worker mới nhận lease.

### 10.2. Fencing token

Fencing token là số phiên bản tăng dần mỗi lần quyền sở hữu được cấp mới. Mọi lần ghi cần gửi token. Database hoặc tài nguyên đích chỉ chấp nhận token mới nhất.

Ví dụ:
- Worker A nhận token 41.
- Lease A hết hạn.
- Worker B tiếp quản và nhận token 42.
- Worker A hoạt động lại và thử ghi với token 41.
- Hệ thống từ chối ghi cũ.

Fencing token ngăn worker cũ ghi đè trạng thái do worker mới đã xử lý. Chỉ kiểm tra lease ở phía client là chưa đủ; nơi nhận cập nhật cần xác minh token hoặc version.

### 10.3. Heartbeat không thay thế checkpoint

Heartbeat cho biết worker còn sống hoặc còn giữ lease. Nó không chứng minh bước nghiệp vụ đã hoàn tất. Cần tách:
- Liveness: worker còn hoạt động.
- Ownership: worker có quyền xử lý hiện tại.
- Progress: workflow đã hoàn thành bước nào.
- Durability: kết quả bước đã được lưu bền vững.

## 11. Hủy công việc và graceful shutdown

Một công việc có thể bị hủy do người dùng yêu cầu, deadline hết hạn, deployment hoặc hệ thống cần dừng worker.

Cần phân biệt:
- **Cancellation request:** yêu cầu dừng.
- **Cancellation accepted:** hệ thống xác nhận có thể dừng theo trạng thái hiện tại.
- **Cancellation completed:** workflow đã dừng và các tác động cần thiết đã được bù hoặc ghi nhận.
- **Cancellation rejected/deferred:** không thể hủy ngay vì đang ở bước không thể đảo ngược hoặc kết quả chưa rõ.

### 11.1. Điểm dừng an toàn

Worker nên kiểm tra tín hiệu hủy tại các ranh giới an toàn:
- Trước khi bắt đầu bước mới.
- Sau khi hoàn thành một bước và checkpoint.
- Trước một side effect không thể đảo ngược.
- Sau khi đã xác định kết quả bên ngoài.

Không ngắt ngang một đoạn cập nhật dữ liệu không nguyên tử. Nếu cần dừng giữa bước, phải có cơ chế phục hồi hoặc bù trừ.

### 11.2. Graceful shutdown

Khi nhận tín hiệu shutdown:
1. Ngừng nhận công việc mới.
2. Cho công việc đang chạy hoàn tất trong thời gian cho phép hoặc dừng tại checkpoint.
3. Lưu trạng thái và kết quả đã xác nhận.
4. Gia hạn hoặc giải phóng lease theo chính sách.
5. Không acknowledge message chưa được xử lý bền vững.
6. Để worker mới tiếp tục sau restart.

Nếu không thể hoàn tất trước deadline shutdown, để message được giao lại hoặc workflow ở trạng thái có thể resume. Không đánh dấu COMPLETED chỉ để kết thúc process sạch sẽ.

## 12. Reconciliation cho kết quả bên ngoài chưa rõ

Một thao tác có thể đã thành công ở provider nhưng hệ thống nội bộ chưa nhận được phản hồi. Đây là tình huống phổ biến với payment, shipment, identity provider và webhook.

Quy trình reconciliation:
1. Giữ bước ở trạng thái UNKNOWN hoặc WAITING_EXTERNAL.
2. Không tạo request mới với key khác.
3. Tra cứu provider bằng idempotency key hoặc external reference.
4. Nếu provider xác nhận thành công, lưu kết quả và tiếp tục workflow.
5. Nếu provider xác nhận thất bại, áp dụng failure policy hoặc compensation.
6. Nếu provider vẫn xử lý, chờ hoặc poll theo giới hạn.
7. Nếu không thể xác định sau deadline, chuyển MANUAL_REVIEW.
8. Ghi lại mọi lần tra cứu và quyết định.

Không suy ra trạng thái chỉ từ HTTP timeout hoặc lỗi mạng. Nguồn có thẩm quyền là provider hoặc hệ thống sở hữu tác động.

### 12.1. Callback và webhook đến muộn

Callback có thể:
- Đến trùng.
- Đến sai thứ tự.
- Đến sau khi workflow đã timeout.
- Đến sau khi người dùng hủy.
- Mang trạng thái cũ hơn trạng thái hiện tại.

Handler cần xác thực chữ ký, kiểm tra event ID, so sánh version hoặc transition hợp lệ, rồi áp dụng idempotently. Không để callback cũ chuyển workflow từ COMPLETED hoặc CANCELLED về trạng thái trước đó nếu hợp đồng không cho phép.

### 12.2. Reconciliation định kỳ

Ngoài xử lý ngay khi timeout, hệ thống có thể chạy reconciliation định kỳ:
- Tìm workflow ở UNKNOWN quá lâu.
- So sánh transaction nội bộ với provider.
- Phát hiện payment capture không có order tương ứng.
- Phát hiện order đã hoàn tất nhưng shipment chưa tạo.
- Phát hiện outbox message bị kẹt.
- Tìm compensation chưa hoàn tất.

Kết quả reconciliation cần được ghi thành audit trail và có cơ chế cảnh báo khi cần can thiệp.

## 13. Thay đổi phiên bản workflow khi đang chạy

Workflow có thể tồn tại nhiều giờ hoặc nhiều ngày trong khi code được deploy phiên bản mới. Checkpoint cũ có thể không tương thích với logic mới.

Cần lưu workflow_version hoặc schema_version. Khi worker mới đọc checkpoint:
- Xác định phiên bản đã tạo checkpoint.
- Kiểm tra worker hiện tại có hỗ trợ phiên bản đó không.
- Áp dụng migration có kiểm soát nếu được thiết kế.
- Giữ ý nghĩa của các step đã hoàn tất.
- Không chạy lại side effect chỉ vì tên hoặc thứ tự step thay đổi.
- Nếu không thể chuyển đổi an toàn, giữ workflow và yêu cầu xử lý có kiểm soát.

Không sửa checkpoint thủ công hoặc đổi step ID mà không hiểu tác động tới idempotency và compensation history.

## 14. Ví dụ đầy đủ: tiếp tục đơn hàng sau khi worker bị dừng

Giả sử workflow đặt hàng có các bước:
1. ValidateOrder.
2. ReserveInventory.
3. CapturePayment.
4. CreateShipment.
5. NotifyCustomer.
6. CompleteOrder.

Tình huống:
- ValidateOrder thành công.
- ReserveInventory tạo reservation RES-501.
- CapturePayment thành công tại provider với key ORDER-1008-PAYMENT.
- Worker bị dừng trước khi lưu kết quả capture vào checkpoint.
- Worker mới tiếp quản workflow.

### 14.1. Không chạy lại từ đầu một cách mù quáng

Nếu worker mới chạy lại CapturePayment với key mới, khách hàng có thể bị thu tiền lần thứ hai. Nếu bỏ qua payment vì checkpoint chưa đánh dấu thành công, đơn có thể được giao mà chưa biết trạng thái thanh toán.

Cách xử lý:
1. Nhận lease mới cho workflow.
2. Đọc checkpoint: reservation đã thành công; payment có kết quả UNKNOWN.
3. Tra cứu provider bằng key ORDER-1008-PAYMENT.
4. Provider xác nhận capture đã thành công, trả transaction ID PAY-9001.
5. Lưu kết quả payment và đánh dấu step SUCCEEDED.
6. Tiếp tục CreateShipment.
7. Nếu shipment thành công, lưu shipment ID.
8. Gửi notification theo idempotency key riêng.
9. Đánh dấu workflow COMPLETED.

### 14.2. Nếu tra cứu xác nhận payment chưa xảy ra

Nếu provider xác nhận chưa tạo giao dịch:
- Thử capture lại bằng cùng idempotency key nếu hợp đồng provider hỗ trợ.
- Lưu kết quả và tiếp tục khi đã xác nhận.
- Nếu provider trả DECLINED, giải phóng reservation và kết thúc theo failure policy.
- Nếu provider vẫn UNKNOWN, giữ WAITING_EXTERNAL và lên lịch reconciliation.

### 14.3. Nếu CreateShipment thất bại sau payment

Nếu payment đã capture nhưng shipment không tạo được:
- Retry shipment nếu lỗi tạm thời và thao tác idempotent.
- Nếu lỗi cuối cùng, bắt đầu compensation theo chính sách.
- Refund payment bằng key gắn với payment gốc.
- Release inventory nếu reservation còn hiệu lực.
- Chỉ đánh dấu COMPENSATED sau khi mọi compensation bắt buộc được xác nhận.
- Nếu refund chưa rõ, giữ trạng thái chờ hoặc MANUAL_REVIEW.

### 14.4. Bảng trạng thái ví dụ

| Bước | Trước khi worker dừng | Sau khi khôi phục |
|---|---|---|
| ValidateOrder | SUCCEEDED | Giữ SUCCEEDED |
| ReserveInventory | SUCCEEDED, RES-501 | Giữ SUCCEEDED |
| CapturePayment | UNKNOWN | Reconcile thành SUCCEEDED, PAY-9001 |
| CreateShipment | NOT_STARTED | Thực thi |
| NotifyCustomer | NOT_STARTED | Thực thi sau khi các điều kiện hoàn tất |
| CompleteOrder | NOT_STARTED | Đánh dấu khi mọi bước bắt buộc xong |

## 15. Thiết kế test cho recovery và resume

Test recovery nên chủ động tạo điểm dừng tại từng ranh giới quan trọng. Không chỉ test “worker khởi động lại” mà cần chứng minh workflow tiếp tục đúng và không nhân đôi side effect.

### 15.1. Ma trận điểm crash

| Điểm crash | Trạng thái có thể quan sát | Expected khi resume |
|---|---|---|
| Trước side effect | Step chưa bắt đầu | Thực hiện step một lần |
| Sau side effect, trước checkpoint | Kết quả có thể UNKNOWN | Reconcile hoặc retry cùng key |
| Sau checkpoint thành công | Step SUCCEEDED | Bỏ qua step đã xong |
| Sau commit, trước message ack | Business state đã lưu | Nhận message lại nhưng không áp dụng lần hai |
| Trong compensation | Compensation step đang dở | Tiếp tục bù từ trạng thái đã lưu |
| Sau provider capture, mất response | Provider có thể đã capture | Tra cứu theo key, không capture trùng |
| Sau lease hết hạn | Worker cũ có thể còn chạy | Worker mới dùng fencing token; ghi cũ bị từ chối |

### 15.2. Fault injection tại ranh giới

Có thể tạo lỗi:
- Trước khi ghi side effect.
- Sau khi ghi side effect nhưng trước checkpoint.
- Sau commit nhưng trước ack.
- Sau khi gửi request external nhưng trước khi nhận response.
- Sau khi nhận response nhưng trước khi lưu kết quả.
- Trong compensation.
- Khi lease hết hạn và worker mới tiếp quản.

Fault injection cần có điểm hook rõ ràng, chỉ bật trong test và không thay đổi semantics production.

### 15.3. Assertion quan trọng

Với mỗi kịch bản, kiểm tra:
- Workflow state cuối cùng.
- Trạng thái từng step.
- Số lần side effect thực tế.
- Idempotency key và external reference.
- Checkpoint được lưu bền vững.
- Không bỏ qua step bắt buộc.
- Không chạy lại step đã hoàn tất nếu không có chính sách replay.
- Compensation và audit trail đúng.
- Lease owner và fencing token hợp lệ.
- Retry count và deadline không vượt giới hạn.

### 15.4. Test duplicate delivery

Gửi cùng message nhiều lần:
- Lần đầu xử lý và commit.
- Lần thứ hai nhận cùng message ID.
- Consumer đọc inbox/dedup record.
- Không tạo thêm tác động.
- Response hoặc ack phản ánh message đã xử lý.

Cần kiểm tra trường hợp hai worker nhận cùng message đồng thời, không chỉ xử lý tuần tự. Dedup check và ghi side effect cần được bảo vệ nguyên tử.

### 15.5. Test compensation retry

Tạo tình huống:
- Payment capture thành công.
- Shipment thất bại.
- Refund lần đầu timeout.
- Worker restart.
- Reconciliation xác nhận refund đã thành công hoặc retry cùng key.

Expected:
- Không refund hai lần.
- Workflow chỉ đánh dấu COMPENSATED khi provider xác nhận.
- Payment và refund liên kết đúng.
- Audit trail giữ lịch sử hành động gốc và bù.

## 16. Bảng test case mẫu có truy vết

| Test ID | Failure point | Input/Precondition | Expected result | Invariant |
|---|---|---|---|---|
| REC-01 | Worker dừng trước step đầu | Workflow PENDING | Step đầu được chạy một lần | Không mất workflow |
| REC-02 | Crash sau side effect trước checkpoint | Provider đã xử lý key K | Reconcile và lưu kết quả cũ | Không có side effect trùng |
| REC-03 | Crash sau checkpoint | Step A SUCCEEDED | Resume từ step B | Step A không chạy lại |
| REC-04 | Message redelivery | Cùng message ID hai lần | Lần sau được deduplicate | Một business effect |
| REC-05 | Retry transient | Provider trả 503 rồi 200 | Thành công trong retry budget | Không vượt deadline |
| REC-06 | Permanent failure | Payload vi phạm quy tắc | Không retry tự động | Không tạo side effect |
| REC-07 | Compensation timeout | Refund outcome UNKNOWN | Reconcile trước khi retry | Không refund trùng |
| REC-08 | Lease takeover | Worker A token 10, worker B token 11 | Ghi của A bị từ chối | Worker cũ không ghi đè |
| REC-09 | Callback trùng | Cùng event ID nhiều lần | Áp dụng một lần | State transition hợp lệ |
| REC-10 | Workflow version cũ | Checkpoint version 2 | Migration hoặc giữ chờ có kiểm soát | Không đổi ý nghĩa step |

Mỗi test case cần liên kết tới requirement ID, workflow definition version, dữ liệu fixture và nguồn expected result. Với lỗi đã phát hiện, lưu checkpoint, message ID, external reference, correlation ID và log có liên quan.

## 17. Kiểm tra tính nhất quán của checkpoint

Checkpoint có thể bị hỏng hoặc không còn phù hợp với dữ liệu hiện tại. Test cần bao gồm:
- Checkpoint thiếu trường bắt buộc.
- Step ID không còn trong workflow version.
- Output reference đã bị xóa.
- Workflow version không được hỗ trợ.
- Hai checkpoint cạnh tranh được ghi đồng thời.
- Worker cũ ghi sau khi lease hết hạn.
- Trạng thái step không khớp với side effect đã xác nhận.
- Retry count hoặc timestamp không hợp lệ.

Hệ thống nên fail safe: giữ workflow ở trạng thái có thể điều tra, không tự đoán rằng step đã hoàn tất. Có thể dùng schema validation cho checkpoint và semantic validation để kiểm tra quan hệ giữa trạng thái step, external reference và workflow version.

## 18. Giới hạn và rủi ro khi khôi phục

- **Checkpoint quá thưa:** nhiều công việc phải chạy lại sau crash.
- **Checkpoint quá dày:** tăng I/O, lock contention và chi phí lưu trữ.
- **Checkpoint không nguyên tử:** tiến độ có thể không khớp với tác động thực tế.
- **Retry vô hạn:** tạo tải, phí và tác động trùng.
- **Không phân biệt UNKNOWN:** timeout có thể dẫn tới capture hoặc gửi lệnh hai lần.
- **Compensation không idempotent:** retry refund hoặc release có thể gây sai trạng thái.
- **Worker cũ tiếp tục chạy:** lease đơn thuần không ngăn ghi cũ; cần fencing hoặc version check.
- **Workflow version không tương thích:** worker mới có thể diễn giải checkpoint cũ sai.
- **Replay không kiểm soát:** event cũ có thể làm trạng thái quay lùi hoặc tạo tác động lặp.
- **Dữ liệu checkpoint nhạy cảm:** có thể lộ token, thông tin thanh toán hoặc dữ liệu cá nhân.
- **Không có reconciliation:** trạng thái bên ngoài chưa rõ có thể tồn tại vô thời hạn.
- **Không có manual review path:** lỗi không thể tự phục hồi có thể bị retry mãi.

Thiết kế recovery cần cân bằng giữa tự động hóa, độ bền vững, chi phí và khả năng điều tra.

## 19. Checklist trước khi bàn giao workflow có recovery

### Trạng thái và checkpoint
- Workflow và từng step có trạng thái rõ ràng.
- Checkpoint được ghi tại ranh giới an toàn.
- Side effect nội bộ và checkpoint được commit nhất quán khi có thể.
- Input, output reference và workflow version được lưu phù hợp.
- Dữ liệu nhạy cảm không bị lưu quá mức.

### Retry và idempotency
- Lỗi transient, permanent và unknown được phân loại.
- Retry có giới hạn số lần, deadline và budget.
- Backoff/jitter được cấu hình phù hợp.
- Side effect có idempotency key ổn định.
- Payload khác dùng cùng key được xử lý theo hợp đồng.
- Duplicate message không tạo business effect thứ hai.

### Compensation và reconciliation
- Mỗi side effect quan trọng có failure policy.
- Compensation được định nghĩa cho bước có thể bù.
- Compensation có trạng thái và idempotency riêng.
- Kết quả UNKNOWN được reconcile trước khi retry.
- Có đường MANUAL_REVIEW cho trường hợp không thể tự xác định.
- Audit trail liên kết hành động gốc, retry và compensation.

### Worker và message
- Lease/heartbeat có thời hạn.
- Worker cũ không thể ghi sau khi bị fencing.
- Acknowledge chỉ sau khi kết quả bền vững.
- Offset được commit theo semantics của broker.
- DLQ có metadata và quy trình replay.
- Graceful shutdown dừng tại điểm an toàn.

### Kiểm thử
- Có test crash trước và sau side effect.
- Có test crash trước và sau checkpoint.
- Có test duplicate delivery và retry đồng thời.
- Có test external outcome UNKNOWN.
- Có test compensation thất bại và retry.
- Có test lease takeover và fencing.
- Có test workflow version cũ.
- Assertion kiểm tra cả trạng thái cuối và số tác động.
- Test case truy vết tới requirement và workflow definition.

## 20. Nguyên tắc thực hành

Hãy thiết kế công việc như một quy trình có trạng thái bền vững, không phải một đoạn code chỉ có thể chạy liên tục trong một process. Ghi checkpoint sau những bước có kết quả được xác nhận; dùng idempotency để chạy lại an toàn; phân loại lỗi trước khi retry; và reconcile khi không biết hệ thống bên ngoài đã thực hiện thao tác hay chưa.

Khi một bước không thể tiếp tục, xác định tác động nào đã xảy ra và compensation nào được phép. Không coi rollback database là cách hoàn tác mọi hệ thống ngoài. Dùng lease và fencing để worker mới tiếp quản an toàn, giữ workflow version để đọc checkpoint cũ đúng cách và chuyển trường hợp không thể tự xác định sang manual review.

Một chiến lược test tốt chủ động dừng worker tại các ranh giới quan trọng, khởi động lại và xác minh workflow tiếp tục đúng từ trạng thái đã lưu. Hãy kiểm tra số lần tác động, trạng thái từng bước, external reference, retry budget và lịch sử bù trừ. Mục tiêu là khôi phục công việc mà không mất tiến độ, không lặp tác động và không che giấu trạng thái chưa rõ.

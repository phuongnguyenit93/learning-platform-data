# Thay phiên bản trong khi có yêu cầu và tác vụ đang thực hiện

Một ứng dụng production không chỉ xử lý những request bắt đầu đúng lúc triển khai. Khi một phiên bản mới được đưa vào, phiên bản cũ có thể vẫn đang xử lý HTTP request dài, WebSocket, gRPC stream, tác vụ nền hoặc message đã nhận từ queue. Nếu Pod cũ bị kết thúc ngay khi Pod mới sẵn sàng, người dùng có thể nhận timeout, job có thể chạy dở, message có thể bị mất hoặc xử lý trùng. Một deployment an toàn cần chuyển traffic và công việc đang thực hiện theo cách có kiểm soát.

Capstone này mô phỏng việc thay orders API từ v1 sang v2 trong khi hệ thống vẫn nhận yêu cầu đặt hàng, xử lý thanh toán và chạy worker nền. Người học thiết kế rollout, kiểm tra tương thích giữa hai phiên bản, drain request đang chạy, bàn giao job và xác minh khả năng rollback. Bài thực hành kết hợp artifact, orchestration, health check, queue, database migration, observability và incident recovery.

## 1. Mục tiêu thực hành

Sau bài thực hành, người học có thể:

- Giải thích vì sao Pod mới Ready chưa đủ để kết thúc Pod cũ an toàn.
- Thiết kế readiness và graceful shutdown để ngừng nhận việc mới nhưng hoàn tất việc đang chạy.
- Xử lý HTTP request dài, streaming connection và background job trong lúc rollout.
- Bảo đảm message được acknowledge, requeue hoặc retry đúng cách khi worker bị dừng.
- Duy trì tương thích giữa v1 và v2 trong giai đoạn hai phiên bản cùng tồn tại.
- Lập kế hoạch database migration theo expand–migrate–contract.
- Theo dõi drain, in-flight work, error rate và queue backlog.
- Chọn rollback hoặc roll-forward dựa trên side effect và trạng thái dữ liệu.
- Đưa ra bằng chứng nghiệm thu cho một lần thay phiên bản không làm gián đoạn công việc đang chạy.

## 2. Bối cảnh hệ thống

Orders API chạy trên Kubernetes. Client gửi request qua gateway đến nhiều Pod. Một số request chỉ đọc dữ liệu và hoàn tất trong vài trăm mili giây; một số request tạo đơn hàng có thể kéo dài vài giây do gọi inventory và payment provider. Ngoài ra, API publish message để worker xử lý xác nhận đơn, gửi thông báo và đồng bộ dữ liệu.

Trong bài thực hành:

- v1 đang chạy và phục vụ production traffic.
- v2 bổ sung trường fulfillmentMode và thay đổi một phần logic xử lý đơn.
- Deployment dùng rolling update, không chủ động dừng toàn bộ dịch vụ.
- HTTP request có thể đang chạy khi Pod nhận tín hiệu kết thúc.
- Worker có thể đang xử lý message khi Pod bị terminate.
- v1 và v2 phải cùng đọc/ghi database trong giai đoạn rollout.
- Queue có thể chứa message được tạo bởi cả hai phiên bản.

~~~mermaid
flowchart LR
    U["Client / partner"] --> G["Gateway / load balancer"]
    G --> V1["Orders API v1"]
    G --> V2["Orders API v2"]
    V1 --> DB[("Orders database")]
    V2 --> DB
    V1 --> Q[["Orders queue"]]
    V2 --> Q
    Q --> W1["Worker v1"]
    Q --> W2["Worker v2"]
    W1 --> EXT["Inventory / payment / notification"]
    W2 --> EXT
~~~

Sơ đồ thể hiện giai đoạn chuyển tiếp: hai phiên bản API và worker có thể cùng tồn tại. Điều này chỉ an toàn khi database schema, message contract và side effect tương thích trong suốt khoảng thời gian đó.

## 3. Kịch bản thay phiên bản

Release v2 có các thay đổi:

1. API thêm trường tùy chọn fulfillmentMode vào response và request tạo đơn.
2. Database có thêm column fulfillment_mode, ban đầu cho phép NULL.
3. Event OrderCreated có thêm field tùy chọn cùng tên.
4. Worker v2 hiểu field mới nhưng vẫn đọc message cũ không có field này.
5. Một số request xác nhận đơn có thể mất 20–40 giây do dependency bên ngoài.
6. Worker xử lý message có thể mất 1–2 phút.

Mục tiêu là deploy v2 trong khi v1 vẫn xử lý request và job đang chạy, sau đó dừng v1 khi không còn công việc cần giữ lại. Không được giả định mọi request đều hoàn tất trước khi Pod bị xóa.

### Các ràng buộc

- Không mất order đã được xác nhận.
- Không tạo payment hoặc shipment trùng khi retry.
- Không bỏ message chưa xử lý.
- Không để v1 đọc schema hoặc event mà nó không hiểu.
- Không kết thúc Pod cũ trước khi drain hoặc bàn giao công việc theo chính sách.
- Có thể dừng rollout và khôi phục khi guardrail thất bại.

## 4. Vì sao rolling update vẫn có thể làm gián đoạn?

Rolling update thay thế Pod theo từng phần, nhưng quá trình thay Pod không tự bảo đảm mọi request và job đang chạy sẽ hoàn tất.

Các tình huống có thể xảy ra:

- Pod cũ bị loại khỏi endpoint list nhưng connection đang mở vẫn tồn tại.
- Client gửi request vào đúng lúc endpoint propagation chưa hoàn tất.
- Container nhận SIGTERM trong khi handler đang xử lý request.
- Process kết thúc trước khi response được gửi xong.
- Worker bị dừng sau khi nhận message nhưng trước khi acknowledge.
- Visibility timeout hết hạn và message được giao cho worker khác trong khi worker cũ vẫn chạy.
- WebSocket hoặc gRPC stream bị đóng giữa chừng.
- Job nền bị terminate sau khi đã tạo side effect ở provider nhưng chưa ghi kết quả local.

Do đó, cần xử lý riêng ba việc:

1. **Ngừng nhận công việc mới:** readiness, endpoint removal và ngừng accept connection/message.
2. **Hoàn tất hoặc bàn giao công việc đang chạy:** graceful drain, deadline, ack/requeue và idempotency.
3. **Kết thúc process đúng hạn:** shutdown deadline và force termination nếu vượt giới hạn.

## 5. Readiness không đồng nghĩa với shutdown

Readiness cho biết Pod có thể nhận traffic mới hay không. Khi bắt đầu drain, ứng dụng cần chuyển sang trạng thái không Ready để hệ thống định tuyến ngừng gửi request mới đến Pod. Tuy nhiên, việc cập nhật EndpointSlice và load balancer có độ trễ; các connection đang tồn tại cũng có thể tiếp tục gửi request.

Ứng dụng cần có cơ chế lifecycle riêng:

- Chuyển trạng thái nội bộ sang draining.
- Readiness endpoint trả trạng thái không sẵn sàng.
- Ngừng accept connection mới hoặc từ chối request mới theo cách có kiểm soát.
- Cho request đang chạy hoàn tất trong giới hạn thời gian.
- Nếu còn request quá hạn, áp dụng chính sách cancel/terminate đã định.
- Đóng connection và resource khi drain xong.

Không nên chỉ đổi readiness sang false rồi giả định process sẽ tự ngừng nhận request. Cần xác minh server framework, gateway và connection pool thực sự hành xử như mong đợi.

## 6. Graceful shutdown cho HTTP request

Một ứng dụng HTTP server có thể theo dõi số request đang hoạt động. Khi nhận tín hiệu shutdown:

1. Đánh dấu instance đang draining.
2. Readiness chuyển sang false.
3. Ngừng nhận connection mới hoặc ngừng dispatch request mới.
4. Cho request đang chạy hoàn tất đến deadline.
5. Nếu còn request quá hạn, áp dụng chính sách cancel/terminate đã định.
6. Đóng server, connection pool và telemetry exporter.

Ví dụ pseudo-code:

~~~text
onShutdownSignal():
    draining = true
    readiness = false
    stopAcceptingNewConnections()
    waitForInflightRequests(until = shutdownDeadline)
    cancelOrAbortRemainingRequests()
    closeDependencies()
~~~

Đây là mô hình minh họa, không phải API của một framework cụ thể. Trong thực tế, cần dùng cơ chế graceful shutdown của runtime/server đang triển khai và kiểm tra thứ tự callback.

### Request dài hơn shutdown deadline

Không thể giữ Pod sống vô hạn để chờ một request bị treo. Cần xác định:

- Timeout tối đa của request.
- Shutdown grace period.
- Deadline nghiệp vụ của thao tác.
- Cách client xử lý response bị ngắt.
- Cách tra cứu kết quả nếu client không biết thao tác đã commit hay chưa.

Với thao tác tạo đơn hàng hoặc thanh toán, client timeout không có nghĩa server chưa commit. API cần operation ID/idempotency key và endpoint tra cứu trạng thái để tránh client gửi lại một giao dịch mới.

## 7. Connection draining cho streaming và kết nối dài

HTTP request ngắn thường có thể hoàn tất trong vài giây, nhưng WebSocket, server-sent events và gRPC stream có thể tồn tại lâu hơn.

Các lựa chọn:

- Ngừng nhận connection mới nhưng cho connection hiện tại sống trong một khoảng grace period.
- Gửi tín hiệu reconnect/retry có kiểm soát nếu giao thức hỗ trợ.
- Gửi close frame hoặc gRPC status phù hợp để client kết nối lại.
- Lưu trạng thái phiên ở nơi dùng chung thay vì chỉ trong memory của Pod.
- Dùng resume token, cursor hoặc sequence number để client tiếp tục từ vị trí an toàn.
- Đặt giới hạn thời gian tối đa cho connection nếu nghiệp vụ cho phép.

Session affinity có thể giữ client ở một Pod, nhưng không thay thế graceful draining. Nếu Pod bị xóa, client vẫn cần reconnect và khôi phục phiên.

## 8. Background worker và message queue

Worker cần một quy trình shutdown khác HTTP server. Khi nhận tín hiệu kết thúc:

1. Ngừng nhận/claim message mới.
2. Theo dõi message đang xử lý.
3. Hoàn tất message nếu còn trong deadline và trạng thái có thể commit an toàn.
4. Acknowledge message sau khi side effect và kết quả được lưu bền vững.
5. Nếu không thể hoàn tất, không acknowledge; để message được redeliver hoặc chủ động release theo semantics của broker.
6. Đóng consumer và connection sau khi trạng thái đã rõ.

Không acknowledge message trước khi công việc quan trọng đã commit. Nếu worker ack rồi mới ghi database và bị crash, message có thể mất khỏi queue trong khi công việc chưa hoàn tất.

### Visibility timeout và lease

Một số queue ẩn message trong thời gian worker xử lý. Nếu tác vụ dài hơn visibility timeout, broker có thể giao lại message cho worker khác. Có thể cần gia hạn visibility timeout/lease theo heartbeat. Worker vẫn phải idempotent vì lease có thể hết hạn hoặc response gia hạn bị mất.

Nếu shutdown xảy ra khi lease gần hết:

- Hoàn tất và ack nếu chắc chắn đã commit.
- Nếu chưa thể hoàn tất, dừng xử lý an toàn và để message được giao lại.
- Không để hai worker cùng thực hiện side effect mà không có idempotency hoặc fencing.

## 9. Idempotency cho request và job đang chạy

Trong rollout, request có thể được retry bởi client, gateway hoặc worker. Cùng một thao tác có thể được thực hiện bởi phiên bản cũ rồi được gửi lại cho phiên bản mới.

Một thiết kế idempotent nên:

- Dùng idempotency key ổn định theo business operation.
- Lưu trạng thái và kết quả thao tác một cách nguyên tử phù hợp.
- Trả lại kết quả đã biết khi nhận request trùng key.
- Không tạo side effect lần hai nếu thao tác đã hoàn tất.
- Có thời hạn lưu key đủ dài cho retry window.
- Liên kết key với user/tenant và payload hash để tránh dùng lại sai mục đích.

Ví dụ:

~~~http
POST /v1/orders
Idempotency-Key: checkout-9032-submit
Content-Type: application/json

{
  "customerId": "test-customer-01",
  "items": [{"sku": "SKU-01", "quantity": 1}]
}
~~~

v1 và v2 cần cùng hiểu semantics của key. Nếu mỗi phiên bản dùng một kho idempotency riêng, request retry qua phiên bản khác có thể tạo đơn trùng. Trạng thái idempotency cần được chia sẻ hoặc có cơ chế tương thích trong suốt rollout.

## 10. Tương thích giữa hai phiên bản

Trong rolling deployment, v1 và v2 có thể cùng chạy trong một khoảng thời gian. Vì vậy, mọi thay đổi giao tiếp phải tương thích ngược và tương thích xuôi trong giai đoạn chuyển tiếp.

Kiểm tra:

- v2 có đọc được record do v1 tạo không?
- v1 có đọc được schema đã expand không?
- v1 có bỏ qua field event mới hay parser sẽ lỗi?
- v2 có phát message mà worker v1 không hiểu không?
- Client cũ có gửi request thiếu field mới không?
- Retry có thể chuyển request từ v1 sang v2 mà vẫn giữ kết quả không?
- Rollback v2 về v1 có đọc được dữ liệu mà v2 đã ghi không?

Một quy tắc an toàn là chỉ phát dữ liệu mới khi mọi consumer còn hoạt động đều có thể bỏ qua hoặc xử lý field đó. Chỉ xóa field cũ sau khi xác minh không còn consumer cần nó.

## 11. Database migration theo expand–migrate–contract

Không nên triển khai code v2 yêu cầu column mới trước khi database có column đó. Cũng không nên xóa column cũ khi v1 vẫn có thể đọc hoặc ghi.

Một quy trình thường dùng:

1. **Expand:** thêm column mới nullable/default phù hợp, giữ column cũ.
2. **Deploy compatible code:** v1 tiếp tục hoạt động; v2 đọc được cả dữ liệu cũ và mới.
3. **Migrate:** backfill dữ liệu theo batch có checkpoint.
4. **Dual-read/dual-write nếu cần:** có quy tắc rõ về nguồn dữ liệu chính và cách đối soát.
5. **Verify:** xác nhận dữ liệu đã được chuyển và không còn consumer cũ.
6. **Contract:** loại bỏ column/field cũ trong một release riêng sau khi có bằng chứng.

Nếu v2 ghi fulfillment_mode nhưng v1 không hiểu field mới, phải bảo đảm v1 không bị buộc đọc dữ liệu mới theo cách gây lỗi. Một số hệ thống cần ghi cả field cũ và mới trong giai đoạn chuyển tiếp; khi đó phải xác định thứ tự cập nhật và cơ chế đối soát.

Rollback code không tự rollback schema. Migration cần có phương án tương thích, roll-forward hoặc restore riêng.

## 12. Kubernetes termination lifecycle

Trong Kubernetes, khi Pod bị xóa hoặc thay thế, kubelet thực hiện quy trình termination. terminationGracePeriodSeconds đặt giới hạn thời gian cho quá trình kết thúc. Nếu container có preStop hook, hook được chạy trong thời gian grace period trước khi container nhận tín hiệu kết thúc theo lifecycle của kubelet. Nếu quá thời hạn, container có thể bị kết thúc cưỡng bức.

Các điểm cần nhớ:

- preStop không thay thế xử lý SIGTERM trong ứng dụng.
- Thời gian chạy hook được tính vào termination grace period.
- Endpoint removal và cập nhật load balancer không phải lúc nào cũng tức thời.
- Ứng dụng nên chủ động ngừng nhận việc mới và theo dõi in-flight work.
- Grace period phải đủ dài cho drain dự kiến nhưng không kéo dài vô hạn.

Ví dụ cấu hình rút gọn:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 6
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 0
  template:
    spec:
      terminationGracePeriodSeconds: 75
      containers:
        - name: orders-api
          image: registry.example.com/orders-api@sha256:4d3f...full-digest
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 3
            failureThreshold: 1
~~~

Ví dụ giả định ứng dụng có endpoint drain được bảo vệ và có semantics rõ. Endpoint này cần đặt instance vào trạng thái draining, readiness false và ngừng nhận công việc mới. Không để endpoint nội bộ này truy cập công khai. Giá trị grace period phải dựa trên thời gian request/job thực tế, không sao chép máy móc.

### Chọn termination grace period

Grace period cần bao gồm:

- Thời gian endpoint/load balancer ngừng gửi traffic mới.
- Thời gian tối đa chờ in-flight request.
- Thời gian hoàn tất hoặc release job đang chạy.
- Thời gian đóng connection và flush telemetry.
- Buffer cho scheduling và shutdown overhead.

Nếu request tối đa 40 giây, worker job có thể dài 2 phút, không thể dùng một grace period ngắn rồi mong mọi tác vụ hoàn tất. Có thể tách API và worker thành Deployment riêng với lifecycle/deadline khác nhau, hoặc thiết kế job có checkpoint và bàn giao.

## 13. Rolling update và lựa chọn rollout strategy

Rolling update tạo Pod mới theo từng đợt và thay Pod cũ dần. Các tham số maxSurge và maxUnavailable điều khiển số Pod thêm mới và số Pod có thể unavailable trong quá trình rollout.

Một cấu hình maxUnavailable bằng 0 giúp giữ số Pod available theo desired replicas trong điều kiện cluster đủ capacity, nhưng không tự bảo đảm không có request lỗi. Cần readiness đúng, capacity dự phòng, compatibility và graceful shutdown.

Canary có thể giảm blast radius:

1. Deploy v2 với một Pod hoặc một tỷ lệ traffic nhỏ.
2. Xác minh request mới và cũ cùng hoạt động.
3. Quan sát in-flight request, lỗi, latency và job completion.
4. Tăng traffic theo từng bước khi guardrail đạt.
5. Chỉ kết thúc v1 sau khi traffic và công việc đang chạy đã được drain.

Blue/green có thể chuyển traffic nhanh giữa hai nhóm phiên bản, nhưng vẫn cần xử lý connection dài và job đã nhận ở nhóm cũ. Chuyển routing không làm connection đang mở biến mất ngay.

## 14. Theo dõi drain và tiến độ rollout

Chỉ theo dõi Pod Ready là chưa đủ. Cần metric phản ánh công việc đang chạy và việc kết thúc Pod:

| Metric | Ý nghĩa |
| --- | --- |
| http_inflight_requests | Số request đang được xử lý |
| http_request_duration_seconds | Phân phối thời gian xử lý request |
| active_stream_connections | Số connection streaming đang mở |
| worker_active_jobs | Số job worker đang xử lý |
| worker_message_ack_total | Số message đã acknowledge |
| worker_message_redelivery_total | Số message được giao lại |
| queue_oldest_message_age_seconds | Tuổi message lâu nhất trong queue |
| pod_shutdown_duration_seconds | Thời gian từ khi bắt đầu drain đến khi process kết thúc |
| pod_forced_termination_total | Số lần process bị kết thúc cưỡng bức |
| deployment_revision | Phiên bản đang phục vụ request/job |

Gắn release ID, Pod UID, request ID, job ID và trace ID để liên kết metric với log. Theo dõi cả v1 và v2 trong giai đoạn cùng tồn tại để phát hiện phiên bản nào tạo lỗi.

### Điều kiện v1 có thể kết thúc

Không chỉ dựa vào việc v2 đã Ready. Cần xác minh:

- Traffic mới đã được định tuyến đến v2.
- v1 không còn nhận request mới ngoài các connection được phép drain.
- In-flight request v1 đã hoàn tất hoặc được xử lý theo deadline.
- Worker v1 không còn claim message mới.
- Active job đã hoàn tất, checkpoint hoặc được requeue an toàn.
- Không có side effect ở trạng thái unknown chưa được reconcile.
- Các chỉ số lỗi và queue ổn định.

## 15. Quy trình thực hành theo từng giai đoạn

### Giai đoạn A – Chuẩn bị

1. Ghi release ID, image digest và config revision của v1/v2.
2. Kiểm tra v2 tương thích schema hiện tại.
3. Kiểm tra v1 có thể đọc schema sau expand.
4. Kiểm tra event/message contract giữa worker v1 và v2.
5. Xác minh idempotency store được chia sẻ.
6. Xác định timeout tối đa cho HTTP, stream và job.
7. Chọn readiness, drain endpoint và termination grace period.
8. Đặt dashboard và alert cho in-flight request, active job, redelivery và forced termination.
9. Chuẩn bị rollback/roll-forward plan và owner.

### Giai đoạn B – Expand schema

1. Thêm column fulfillment_mode theo cách không phá vỡ v1.
2. Xác minh migration hoàn tất.
3. Không xóa hoặc đổi nghĩa column cũ.
4. Kiểm tra query và index không làm tăng latency ngoài ngưỡng.

### Giai đoạn C – Deploy v2 canary

1. Deploy một phần Pod v2 với digest đã xác minh.
2. Chờ readiness và xác minh release ID.
3. Chuyển một tỷ lệ traffic nhỏ.
4. Gửi request thử có idempotency key.
5. Theo dõi request v1 đang chạy và v2 mới nhận.
6. Xác minh worker v1/v2 cùng đọc message tương thích.
7. Dừng rollout nếu guardrail vượt ngưỡng.

### Giai đoạn D – Mở rộng và drain v1

1. Tăng traffic v2 theo từng bước.
2. Khi một Pod v1 được chọn kết thúc, chuyển nó sang draining.
3. Readiness v1 trả false và server ngừng nhận request mới.
4. Cho request đang chạy hoàn tất đến deadline.
5. Worker v1 ngừng claim message mới.
6. Worker hoàn tất job hoặc để broker redeliver theo semantics đã kiểm thử.
7. Xác minh không còn operation ở trạng thái unknown.
8. Kết thúc Pod v1 sau khi drain đạt điều kiện.

### Giai đoạn E – Xác minh

1. Xác minh mọi request mới đi đến v2.
2. Kiểm tra order tạo trong thời gian chuyển phiên bản.
3. Đối chiếu payment/inventory operation ID để phát hiện trùng.
4. Kiểm tra queue backlog, redelivery và DLQ.
5. Xác minh event consumer xử lý message từ cả hai phiên bản.
6. Theo dõi latency, error rate và user journey.
7. Lưu evidence vào release record.

### Giai đoạn F – Kết thúc chuyển đổi

1. Chỉ sau khi không còn consumer cần v1 mới lên kế hoạch contract schema.
2. Backfill và đối soát dữ liệu nếu còn.
3. Xóa field/event cũ trong một change riêng.
4. Giữ artifact v1 và config cũ trong thời hạn rollback policy.
5. Ghi nhận bài học và cập nhật runbook.

## 16. Xử lý lỗi trong khi drain

Một số tình huống cần có quyết định trước:

| Tình huống | Cách xử lý gợi ý |
| --- | --- |
| Request hoàn tất trước deadline | Gửi response, ghi kết quả và đóng connection |
| Request vượt deadline | Hủy theo chính sách; client tra cứu bằng operation ID trước khi retry |
| Worker job hoàn tất | Commit kết quả rồi acknowledge message |
| Worker job chưa hoàn tất | Checkpoint/release/requeue; không ack khi chưa commit |
| Provider đã xử lý nhưng response timeout | Reconcile bằng operation ID/idempotency key |
| Stream còn mở | Thông báo reconnect hoặc kết thúc có kiểm soát |
| Pod vượt grace period | Ghi forced termination, đánh giá job/request có thể bị gián đoạn |
| Queue redelivery tăng | Kiểm tra lease, visibility timeout, idempotency và worker health |

Không kéo dài grace period vô hạn để tránh mọi lỗi. Nếu một job có thể chạy hàng giờ, cần checkpoint, lease và cơ chế resume thay vì giữ Pod cũ sống vô thời hạn.

## 17. Rollback khi v2 đã xử lý công việc

Rollback cần xét dữ liệu và side effect mà v2 đã tạo:

- v2 có ghi column mới mà v1 không đọc được không?
- v2 có phát event mới mà worker v1 không parse được không?
- v2 có thay đổi idempotency key format không?
- v2 có gọi payment/shipping provider theo semantics mới không?
- Có request/job đang chạy trên v2 khi quyết định rollback không?

Nếu v2 chỉ thêm dữ liệu tương thích, có thể đưa traffic về v1 nhưng vẫn giữ schema expand. Nếu v2 đã ghi dữ liệu mà v1 không hiểu, rollback code có thể làm lỗi nghiệp vụ. Khi đó cần roll-forward để sửa lỗi, hoặc giữ compatibility layer/adapter.

Trước khi rollback:

1. Dừng mở rộng traffic và ngăn v2 claim job mới.
2. Drain request/job v2 hoặc bàn giao theo cơ chế đã thiết kế.
3. Đối chiếu side effect ngoài ứng dụng.
4. Kiểm tra schema và event tương thích với v1.
5. Khôi phục traffic về v1 nếu an toàn.
6. Theo dõi retry, queue và dữ liệu.
7. Chỉ contract schema sau khi đã hết nhu cầu rollback và có bằng chứng.

Rollback image không tự hoàn tác payment, shipment hoặc message đã publish. Dùng compensation hoặc reconciliation cho các tác động đó.

## 18. Thử nghiệm lỗi có kiểm soát

Thực hiện trong staging hoặc môi trường được cô lập:

- Tạo HTTP request kéo dài rồi bắt đầu rollout.
- Mở WebSocket/gRPC stream và quan sát cách kết thúc.
- Gửi message vào queue, dừng worker giữa xử lý và kiểm tra redelivery.
- Làm provider trả timeout sau khi đã nhận operation để kiểm tra reconciliation.
- Rút ngắn termination grace period để quan sát forced termination.
- Gửi request retry cùng idempotency key qua cả v1 và v2.
- Deploy v2 rồi rollback khi database có dữ liệu mới.
- Giả lập queue backlog và kiểm tra worker drain.

Mỗi thử nghiệm cần ghi giả thuyết, trạng thái trước, thao tác, kết quả mong đợi và bằng chứng. Không inject lỗi hoặc tạo giao dịch thật trên production chỉ để hoàn thành bài lab.

## 19. Tiêu chí nghiệm thu capstone

Capstone được xem là đạt khi có bằng chứng cho các điều kiện:

- [ ] v2 được triển khai bằng artifact digest bất biến.
- [ ] v1 và v2 có thể cùng tồn tại trong giai đoạn rollout.
- [ ] Database schema mới không làm v1 lỗi.
- [ ] Readiness chuyển false khi Pod bắt đầu drain.
- [ ] Server ngừng nhận request mới sau khi vào draining.
- [ ] Request đang chạy hoàn tất hoặc bị xử lý theo deadline có kiểm soát.
- [ ] Worker ngừng claim message mới trước khi shutdown.
- [ ] Message chưa commit không bị acknowledge và có thể redeliver.
- [ ] Job và request retry không tạo side effect trùng.
- [ ] Queue backlog, active job và in-flight request được quan sát.
- [ ] Pod cũ không bị force terminate trong thử nghiệm bình thường.
- [ ] Rollback v2 về v1 không làm v1 đọc dữ liệu hoặc event không tương thích.
- [ ] Side effect payment/inventory được đối chiếu bằng operation ID.
- [ ] Có release record chứa digest, config revision, rollout timeline và evidence.

Nếu một tiêu chí không đạt, ghi rõ blocker và phạm vi ảnh hưởng. Không đánh dấu rollout thành công chỉ vì Deployment có đủ replica.

## 20. Deliverables cần nộp

Người học chuẩn bị:

1. Sơ đồ luồng request và background job trước, trong và sau rollout.
2. Bảng compatibility giữa v1/v2 cho API, database và message schema.
3. Deployment configuration có readiness, lifecycle và termination grace period.
4. Worker shutdown design với ack/requeue, checkpoint và idempotency.
5. Runbook rollout, drain, hold và rollback.
6. Dashboard/metric list để chứng minh in-flight work đã được xử lý.
7. Timeline của một lần thử nghiệm có request/job đang chạy.
8. Báo cáo kết quả và các tiêu chí nghiệm thu.

## 21. Câu hỏi tự đánh giá

1. Vì sao Pod v2 Ready không chứng minh Pod v1 có thể bị xóa ngay?
2. Readiness false có tự đóng các connection đang mở không?
3. preStop và SIGTERM có vai trò gì trong termination lifecycle?
4. Nếu HTTP request timeout ở client nhưng server đã commit order, client cần làm gì?
5. Vì sao worker phải ack message sau khi kết quả được lưu bền vững?
6. Làm thế nào tránh hai worker cùng xử lý một message khi visibility timeout hết hạn?
7. Vì sao v1 và v2 phải tương thích với cùng schema trong giai đoạn rollout?
8. Khi nào rollback code không an toàn và cần roll-forward?
9. Metric nào chứng minh drain đã hoàn tất?
10. Cần kiểm tra side effect nào trước khi kết luận một lần chuyển phiên bản không mất công việc?

## Kết luận

Thay phiên bản trong khi request và tác vụ đang chạy đòi hỏi phối hợp giữa routing, readiness, graceful shutdown, queue semantics, idempotency và tương thích dữ liệu. Pod mới sẵn sàng chỉ là một điều kiện của rollout; Pod cũ chỉ nên kết thúc sau khi ngừng nhận việc mới và đã hoàn tất hoặc bàn giao công việc đang chạy theo deadline. Khi v1/v2 cùng tương thích, side effect có thể đối chiếu, telemetry thể hiện được tiến độ drain và rollback đã được kiểm thử, đội triển khai có thể chuyển phiên bản mà vẫn bảo vệ tính liên tục của nghiệp vụ.

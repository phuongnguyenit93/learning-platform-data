# Phân biệt hết thời gian chờ theo dõi với việc triển khai đã dừng thực sự

Khi một lệnh triển khai chạy lâu hơn thời gian chờ của terminal, pipeline hoặc giao diện quản trị, người vận hành có thể chỉ nhìn thấy thông báo timeout. Thông báo này cho biết một bên đang chờ đã ngừng đợi hoặc không nhận được phản hồi đúng hạn. Nó không tự chứng minh rằng bộ điều phối đã dừng rollout, tiến trình triển khai đã kết thúc hay các tài nguyên đang được cập nhật đã trở về trạng thái ổn định.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, cần phân biệt rõ trạng thái theo dõi với trạng thái thực thi để tránh khởi chạy trùng, can thiệp sai vào rollout hoặc tuyên bố một bản phát hành đã dừng khi controller vẫn đang làm việc. Việc xác minh phải dựa trên trạng thái của operation/deployment tại hệ thống có thẩm quyền, cùng bằng chứng từ workload và tài nguyên liên quan.

## 1. Timeout nói lên điều gì?

Timeout là giới hạn thời gian mà một thao tác hoặc một bên quan sát chờ đợi một kết quả. Có nhiều loại timeout trong vòng đời triển khai:

- **Client/request timeout:** terminal, CLI, SDK hoặc giao diện chờ phản hồi từ API quá thời gian cấu hình.
- **Gateway/proxy timeout:** gateway hoặc load balancer ngừng chờ upstream trả lời, dù upstream có thể vẫn đang xử lý.
- **Polling/monitoring timeout:** pipeline hoặc script theo dõi operation đã chờ đến deadline của nó nhưng chưa thấy trạng thái cuối.
- **Rollout progress deadline:** bộ điều phối đánh giá rollout không đạt tiến độ mong đợi trong khoảng thời gian được cấu hình.
- **Workload execution timeout:** nền tảng thực thi áp giới hạn thời gian lên job, task, function hoặc tiến trình cụ thể.
- **Cancellation timeout:** bên gọi gửi yêu cầu hủy nhưng chưa xác minh được operation đã chuyển sang trạng thái kết thúc.

Các loại timeout này có ý nghĩa khác nhau. Ví dụ, polling timeout chỉ giới hạn thời gian pipeline theo dõi; execution timeout có thể khiến nền tảng kết thúc một workload; progress deadline có thể đánh dấu rollout là không tiến triển và kích hoạt hành vi xử lý lỗi tùy controller. Không thể suy luận hành vi của một loại timeout từ tên thông báo của loại khác.

Cần trả lời ba câu hỏi riêng:

1. Bên nào đã hết thời gian chờ?
2. Operation hoặc workload nào đang được theo dõi?
3. Hệ thống có thẩm quyền hiện báo operation ở trạng thái nào?

Nếu chỉ có dòng thông báo timeout từ terminal, câu trả lời thường mới có câu thứ nhất.

## 2. Vì sao client ngừng chờ nhưng deployment vẫn tiếp tục?

Nhiều API triển khai hoạt động bất đồng bộ. Client gửi yêu cầu tạo hoặc cập nhật deployment; control plane tiếp nhận yêu cầu, lưu operation và trả về mã chấp nhận cùng operation ID. Sau đó controller tiếp tục làm việc độc lập với kết nối ban đầu.

Một luồng phổ biến:

1. Pipeline gửi yêu cầu triển khai artifact phiên bản mới.
2. API tiếp nhận yêu cầu và tạo operation.
3. Client nhận operation ID hoặc mất kết nối trước khi nhận phản hồi.
4. Controller tạo tài nguyên, cập nhật cấu hình hoặc thay đổi workload.
5. Client hết timeout và kết thúc bước theo dõi.
6. Controller vẫn tiếp tục reconcile trạng thái mong muốn.
7. Operation sau đó có thể thành công, thất bại, bị hủy hoặc tiếp tục chạy.

Ngay cả khi client không nhận được phản hồi, yêu cầu có thể đã được xử lý. Một gateway trả về HTTP 504 cũng không chứng minh upstream chưa nhận hoặc đã dừng công việc. Vì vậy, timeout ở lớp giao tiếp có thể để lại kết quả không chắc chắn đối với client trong khi hệ thống phía sau vẫn có trạng thái rõ ràng.

~~~mermaid
sequenceDiagram
    participant CI as Pipeline / CLI
    participant API as Deployment API
    participant CTRL as Controller
    participant WL as Workload
    CI->>API: Gửi yêu cầu triển khai
    API-->>CI: Operation ID / phản hồi chấp nhận
    API->>CTRL: Ghi nhận trạng thái mong muốn
    CTRL->>WL: Cập nhật workload
    Note over CI: Client hết thời gian chờ theo dõi
    CI--xAPI: Ngừng chờ / đóng kết nối
    Note over CTRL,WL: Controller vẫn tiếp tục reconcile
    CTRL->>WL: Tiếp tục rollout và kiểm tra
    WL-->>CTRL: Trạng thái workload
    CTRL-->>API: Cập nhật trạng thái operation
    CI->>API: Truy vấn operation bằng ID
    API-->>CI: Trạng thái hiện tại hoặc trạng thái cuối
~~~

Một kết nối HTTP bị đóng không nhất thiết truyền lệnh hủy đến controller. Việc client thoát, pipeline bị timeout hoặc terminal mất phiên chỉ kết thúc phía quan sát nếu giao thức không định nghĩa rõ hành vi hủy.

## 3. Phân biệt các trạng thái của operation

Để xác định deployment đã dừng hay chưa, cần hiểu vòng đời trạng thái của operation. Tên trạng thái cụ thể phụ thuộc nền tảng, nhưng có thể quy về các nhóm sau:

| Nhóm trạng thái | Ví dụ | Ý nghĩa |
|---|---|---|
| Chưa bắt đầu | Pending, Queued | Yêu cầu đã được ghi nhận nhưng chưa thực thi |
| Đang thực thi | Provisioning, Deploying, Updating, Verifying, InProgress | Controller hoặc worker vẫn đang xử lý |
| Đang yêu cầu hủy | CancelRequested, Cancelling | Đã gửi yêu cầu hủy; hệ thống chưa xác nhận kết thúc |
| Thành công | Succeeded, Completed, Ready | Operation đã đạt điều kiện hoàn tất theo định nghĩa nền tảng |
| Thất bại | Failed, Error, Degraded | Operation kết thúc với lỗi hoặc rollout không đạt điều kiện |
| Đã hủy | Cancelled, Canceled, Aborted | Hệ thống xác nhận operation đã kết thúc do hủy |

Timeout không phải trạng thái cuối của deployment trừ khi nền tảng định nghĩa nó là một kết quả terminal của chính operation. Một số CLI in ra thông báo hết thời gian chờ điều kiện rollout nhưng deployment object vẫn tồn tại và controller vẫn tiếp tục xử lý.

Cần phân biệt thêm:

- **Yêu cầu đã được chấp nhận** không đồng nghĩa workload đã bắt đầu.
- **Yêu cầu hủy đã được chấp nhận** không đồng nghĩa workload đã dừng.
- **Một replica đã sẵn sàng** không đồng nghĩa toàn bộ rollout đã hoàn tất.
- **Endpoint trả về thành công** không đồng nghĩa mọi instance đang chạy cùng phiên bản.
- **Pipeline step kết thúc** không đồng nghĩa operation phía cloud đã kết thúc.

Trạng thái cuối phải được xác nhận từ operation hoặc deployment resource có thẩm quyền. Nếu trạng thái được cập nhật bất đồng bộ, cần chờ dữ liệu nhất quán và kiểm tra timestamp hoặc revision để tránh đọc một bản trạng thái cũ.

## 4. Xác định đúng operation cần theo dõi

Khi bắt đầu triển khai, cần lưu định danh để có thể tra cứu kể cả khi kết nối ban đầu bị mất. Định danh có thể là:

- Operation ID do API triển khai trả về.
- Deployment ID hoặc release ID.
- Revision, generation hoặc rollout ID.
- Pipeline run ID liên kết với commit và artifact digest.
- Correlation ID xuyên suốt API, controller và workload.

Không nên chỉ dựa vào tên ứng dụng hoặc thời điểm gần đúng. Một dịch vụ có thể có nhiều rollout nối tiếp nhau; một tên deployment có thể được cập nhật nhiều lần. Nếu truy vấn nhầm operation, người vận hành có thể kết luận nhầm rằng bản phát hành đã hoàn tất hoặc đã dừng.

Một release record nên lưu tối thiểu:

| Thông tin | Mục đích |
|---|---|
| Operation/deployment ID | Truy vấn đúng tiến trình |
| Service và môi trường đích | Xác định phạm vi thay đổi |
| Artifact version/digest | Biết chính xác nội dung được phát hành |
| Source commit | Liên kết về mã nguồn |
| Thời điểm gửi yêu cầu | Đối chiếu timeline |
| Người hoặc pipeline khởi chạy | Xác định nguồn thao tác |
| Desired revision/generation | So sánh trạng thái mong muốn với trạng thái hiện tại |
| Kết quả theo dõi | Ghi nhận timeout, lỗi hoặc xác nhận hoàn tất |

Nếu API trả về operation ID, hãy lưu nó ngay sau khi nhận. Nếu client timeout trước khi nhận ID, tra cứu bằng idempotency key, release ID hoặc metadata đã gửi kèm yêu cầu nếu API hỗ trợ. Không tự tạo một yêu cầu triển khai mới chỉ vì phản hồi đầu tiên bị mất.

## 5. Kiểm tra trạng thái thực tế thay vì chỉ xem thông báo terminal

Sau timeout, bước tiếp theo là truy vấn trạng thái tại control plane. Các nguồn thường cần kiểm tra:

1. **Operation status:** operation còn pending, đang chạy, đã thành công, thất bại hay đã hủy?
2. **Deployment/release status:** revision mong muốn đã được áp dụng chưa? Controller còn báo progressing hay degraded không?
3. **Workload status:** các pod, container, VM, function hoặc task đang ở trạng thái nào?
4. **Rollout status:** số replica mong muốn, số replica đã cập nhật, số replica sẵn sàng và số replica còn cũ.
5. **Events và controller logs:** có lỗi pull image, scheduling, quota, health check, permission hoặc kết nối phụ trợ không?
6. **Traffic routing:** lưu lượng đang đến revision nào? Alias, service selector hoặc load balancer đã chuyển chưa?
7. **Application telemetry:** log, metric, trace và kiểm tra nghiệp vụ có cho thấy phiên bản mới đang hoạt động không?

Cần đọc các dữ liệu này trong cùng một khoảng thời gian và gắn với đúng revision. Một workload có thể đang chạy tốt nhưng rollout vẫn chưa hoàn tất vì một nhóm replica chưa cập nhật. Ngược lại, deployment object có thể hiển thị trạng thái hoàn tất nhưng smoke test nghiệp vụ vẫn thất bại.

### Ví dụ với Kubernetes

Lệnh theo dõi rollout có thể được chạy với giới hạn thời gian:

~~~bash
kubectl rollout status deployment/api --timeout=120s
~~~

Nếu lệnh trả về timeout, điều đó cho biết lệnh theo dõi đã không quan sát được điều kiện rollout trong 120 giây. Nó không tự xóa Deployment và không tự chứng minh controller đã ngừng reconcile.

Có thể tiếp tục kiểm tra:

~~~bash
kubectl get deployment api
kubectl describe deployment api
kubectl get pods -l app=api
kubectl get events --sort-by=.lastTimestamp
~~~

Khi đọc kết quả, chú ý:

- generation của Deployment và observedGeneration do controller quan sát.
- Số replica mong muốn, đã cập nhật, sẵn sàng và available.
- Điều kiện Progressing, Available và lý do đi kèm.
- Pod đang Pending, ContainerCreating, ImagePullBackOff, CrashLoopBackOff hoặc Terminating.
- ReplicaSet nào thuộc revision mới và revision cũ.
- Sự kiện mới nhất có khớp thời điểm rollout hay không.

Tên field và điều kiện cụ thể có thể khác giữa các loại resource và phiên bản nền tảng. Cần dùng tài liệu và API của phiên bản đang vận hành làm nguồn chuẩn.

## 6. Khi nào có thể kết luận deployment đã dừng thực sự?

Một deployment chỉ nên được xem là đã dừng khi hệ thống quản lý operation xác nhận trạng thái terminal phù hợp và các hoạt động liên quan đã kết thúc hoặc được chuyển sang trạng thái ổn định được định nghĩa.

Tùy trường hợp, cần có các bằng chứng:

- Operation ở trạng thái Succeeded, Failed, Cancelled hoặc Aborted theo hợp đồng API.
- Controller không còn báo operation đang tiến triển.
- Không còn task/worker thuộc operation tiếp tục thực thi.
- Revision đang phục vụ đã được xác định rõ.
- Traffic routing đã ổn định ở revision được chọn.
- Các tài nguyên tạo dở đã được hoàn tất hoặc thu hồi theo chính sách.
- Không còn thao tác cập nhật cùng release đang chạy song song.

Không nhất thiết mọi tài nguyên của phiên bản cũ phải biến mất. Trong blue-green hoặc rolling deployment, phiên bản cũ có thể vẫn tồn tại để phục vụ rollback hoặc hoàn tất request đang mở. Điều cần xác minh là operation hiện tại đã kết thúc theo mục tiêu của nó và hệ thống không còn tiếp tục thay đổi ngoài dự kiến.

Nếu trạng thái là Failed, điều đó thường có nghĩa operation đã kết thúc thất bại, nhưng workload có thể vẫn đang chạy phiên bản cũ hoặc ở trạng thái một phần. Nếu trạng thái là Cancelled, cần kiểm tra thêm tài nguyên đã tạo và lưu lượng đã chuyển đến đâu. Terminal state của operation không tự chứng minh mọi side effect đã được đảo ngược.

## 7. Hủy deployment đúng cách

Nếu muốn dừng rollout, phải sử dụng cơ chế hủy được nền tảng hỗ trợ và xác minh kết quả. Đóng terminal hoặc dừng bước pipeline không phải lúc nào cũng hủy operation ở control plane.

Một quy trình hủy có kiểm soát:

1. Xác định đúng operation ID và revision.
2. Kiểm tra operation có hỗ trợ cancellation hay không.
3. Đánh giá tác động của việc dừng ở giai đoạn hiện tại.
4. Gửi yêu cầu cancel/abort đến API hoặc controller được hỗ trợ.
5. Ghi nhận phản hồi và trạng thái CancelRequested/Cancelling nếu có.
6. Tiếp tục truy vấn operation đến khi nhận trạng thái terminal.
7. Kiểm tra workload, traffic và tài nguyên tạo dở.
8. Nếu cần, chạy rollback hoặc cleanup theo quy trình riêng.
9. Ghi lại lý do, thời điểm và bằng chứng xác nhận.

Một phản hồi HTTP 200 hoặc 202 cho yêu cầu hủy có thể chỉ xác nhận rằng yêu cầu đã được tiếp nhận. Cần truy vấn lại trạng thái để biết operation đã chuyển thành Cancelled hay vẫn đang Cancelling.

Một số thao tác không thể dừng tức thời. Controller có thể cần chờ request đang xử lý, hoàn tất bước cleanup hoặc gửi tín hiệu dừng đến workload. Với tiến trình, việc gửi SIGTERM thường yêu cầu tiến trình tự kết thúc trong khoảng grace period; nếu không, runtime có thể gửi SIGKILL hoặc buộc kết thúc theo policy. Hành vi cụ thể phụ thuộc nền tảng. Vì vậy, cancellation có thể có độ trễ và không đồng nghĩa toàn bộ thay đổi đã được hoàn tác.

## 8. Phân biệt stop, cancel, rollback và cleanup

Các thao tác này có mục đích khác nhau:

| Thao tác | Mục tiêu | Điều cần xác minh |
|---|---|---|
| Stop | Ngừng một tiến trình hoặc workload đang chạy | Process/task thực sự kết thúc và không được tự khởi chạy lại |
| Cancel/Abort | Yêu cầu operation không tiếp tục các bước còn lại | Operation chuyển sang trạng thái hủy cuối cùng |
| Rollback | Đưa hệ thống về revision hoặc cấu hình ổn định trước | Traffic, workload và dữ liệu tương thích với phiên bản được chọn |
| Cleanup | Thu hồi tài nguyên không còn cần thiết | Tài nguyên tạo dở hoặc tài nguyên tạm đã được xử lý |
| Retry/Resume | Tiếp tục hoặc thực hiện lại công việc | Operation được xác định rõ, không tạo triển khai trùng |

Một deployment controller thường liên tục reconcile trạng thái mong muốn. Nếu chỉ xóa một pod hoặc dừng một container mà Deployment vẫn yêu cầu số replica đó, controller có thể tạo workload thay thế. Muốn dừng rollout, cần tác động vào đúng resource hoặc operation theo cơ chế được hỗ trợ.

Rollback cũng không phải lúc nào là cancel. Khi phiên bản mới đã được áp dụng một phần, rollback có thể là một operation mới triển khai lại revision cũ. Operation ban đầu có thể đã kết thúc thất bại hoặc vẫn đang ở trạng thái cần xử lý. Cần theo dõi riêng ID của thao tác rollback và xác minh kết quả của nó.

## 9. Tránh khởi chạy deployment trùng sau timeout

Một lỗi vận hành phổ biến là thấy CLI timeout rồi chạy lại lệnh deploy. Nếu lần đầu đã được API tiếp nhận, lần thứ hai có thể tạo một operation khác cùng cập nhật một service. Điều này có thể dẫn đến:

- Hai rollout cạnh tranh hoặc ghi đè desired revision.
- Hai migration chạy đồng thời.
- Tạo tài nguyên trùng hoặc tiêu tốn quota.
- Pipeline cũ hoàn tất sau pipeline mới và đưa môi trường về revision cũ.
- Khó xác định operation nào là nguồn của trạng thái hiện tại.

Trước khi retry, hãy kiểm tra operation cũ. Nếu API hỗ trợ idempotency key, gửi cùng khóa cho cùng một yêu cầu logic để API có thể trả lại operation hiện hữu thay vì tạo operation mới. Nếu không có idempotency key, cần tra cứu bằng release ID hoặc metadata và xác minh không còn operation đang chạy trước khi quyết định.

Không nên retry vô hạn. Dùng số lần thử giới hạn, exponential backoff và jitter cho các truy vấn trạng thái. Với yêu cầu thay đổi trạng thái, phải xem xét tính idempotent và điều kiện race trước khi gửi lại.

## 10. Thiết kế timeout theo từng lớp

Một workflow triển khai tốt không dùng một giá trị timeout duy nhất cho mọi việc. Nên xác định riêng:

- **Connection timeout:** thời gian tối đa để thiết lập kết nối đến API.
- **Request timeout:** thời gian tối đa chờ phản hồi của một request.
- **Polling interval:** khoảng cách giữa các lần truy vấn trạng thái.
- **Monitoring deadline:** tổng thời gian pipeline chờ operation đạt trạng thái cuối.
- **Progress deadline:** thời gian controller cho phép rollout không có tiến triển.
- **Workload timeout:** giới hạn thực thi của job hoặc task.
- **Grace period:** thời gian workload được phép kết thúc một cách an toàn sau khi nhận tín hiệu dừng.

Các giá trị cần dựa trên thời gian khởi động, kích thước artifact, số lượng replica, bước migration, thời gian health check và đặc tính nền tảng. Nếu monitoring deadline ngắn hơn thời gian triển khai thông thường, pipeline sẽ thường xuyên báo timeout dù rollout vẫn có thể hoàn thành.

Khi thiết kế, nên có một deadline tổng và thời gian request/poll ngắn hơn nó. Nếu hết deadline tổng, pipeline chuyển sang trạng thái cần điều tra và giữ lại operation ID để tiếp tục tra cứu. Không tự động diễn giải monitoring timeout thành cancellation.

## 11. Mẫu logic theo dõi operation an toàn

Ví dụ dưới đây minh họa cách một pipeline theo dõi operation bất đồng bộ. Đây là pseudocode độc lập với nhà cung cấp; tên API và trạng thái cần điều chỉnh theo nền tảng thực tế.

~~~python
import time

def wait_for_operation(api, operation_id, timeout_seconds):
    deadline = time.monotonic() + timeout_seconds
    delay = 2

    while time.monotonic() < deadline:
        operation = api.get_operation(operation_id)

        if operation.status == "SUCCEEDED":
            return operation

        if operation.status in ("FAILED", "CANCELLED", "ABORTED"):
            raise RuntimeError(
                f"Deployment ended with state: {operation.status}"
            )

        time.sleep(delay)
        delay = min(delay * 2, 15)

    # Hết thời gian theo dõi không gửi lệnh cancel.
    raise TimeoutError(
        f"Monitoring deadline reached; inspect operation {operation_id}"
    )
~~~

Điểm quan trọng là khi hết thời gian theo dõi, hàm ném timeout nhưng không gửi yêu cầu hủy. Pipeline lưu operation ID và chuyển sang bước tra cứu hoặc xử lý thủ công theo runbook. Nếu cần hủy, đó là một hành động riêng có xác nhận và readback trạng thái.

Trong triển khai thực tế, nên bổ sung jitter vào thời gian chờ, xử lý lỗi mạng tạm thời khi gọi API, xác minh schema phản hồi và ghi log mỗi lần chuyển trạng thái. Không log secret hoặc toàn bộ payload có dữ liệu nhạy cảm.

## 12. Ví dụ xử lý một lần rollout bị timeout

Giả sử pipeline triển khai API phiên bản mới. CLI chờ 180 giây rồi trả về timeout. Người vận hành cần xác định liệu rollout còn chạy hay đã dừng.

Quy trình:

1. Ghi lại pipeline run ID, service, môi trường, artifact digest và deployment ID nếu đã nhận.
2. Truy vấn deployment API để lấy trạng thái operation hiện tại.
3. Nếu trạng thái là Deploying hoặc Verifying, kiểm tra controller logs, pod events và replica status.
4. Nếu replica mới đang khởi động và chưa có lỗi terminal, tiếp tục theo dõi với deadline mới theo runbook; không tạo deployment thứ hai.
5. Nếu có ImagePullBackOff, quota hoặc readiness failure, xác định nguyên nhân và xem controller có tiếp tục retry hay đã đánh dấu Failed.
6. Nếu operation đã Failed, kiểm tra revision đang phục vụ và xác định cần rollback hay forward-fix.
7. Nếu yêu cầu hủy được gửi, tiếp tục truy vấn cho đến khi operation ở trạng thái Cancelled hoặc trạng thái terminal khác.
8. Kiểm tra routing và thực hiện smoke test để xác nhận phiên bản người dùng đang nhận.
9. Ghi lại kết quả và liên kết operation với incident hoặc release record.

Một lần timeout có thể dẫn đến nhiều kết quả khác nhau:

| Kết quả tra cứu | Diễn giải | Hành động tiếp theo |
|---|---|---|
| Vẫn Deploying | Controller còn thực thi | Tiếp tục theo dõi và tìm điểm nghẽn |
| Verifying | Workload đã triển khai, đang kiểm tra | Xem health check và tiêu chí rollout |
| Succeeded | Deployment đã hoàn tất dù client không nhận kết quả kịp | Xác minh artifact và hành vi sau phát hành |
| Failed | Operation kết thúc thất bại | Kiểm tra trạng thái một phần, rồi chọn rollback hoặc sửa lỗi |
| Cancelling | Yêu cầu hủy đang được xử lý | Chờ trạng thái cuối, không khởi chạy operation thay thế |
| Cancelled | Hệ thống xác nhận operation đã bị hủy | Kiểm tra tài nguyên, routing và cleanup |
| Không tìm thấy operation | Có thể sai ID, chưa được tạo hoặc API không còn lưu trạng thái | Tra cứu bằng release/correlation ID và audit log |

## 13. Kiểm tra sau khi operation kết thúc

Dù operation báo Succeeded, Failed hay Cancelled, cần xác minh trạng thái thực tế theo mục tiêu phát hành.

- **Artifact:** phiên bản hoặc digest đang được workload sử dụng có đúng với release record không?
- **Workload:** số instance sẵn sàng, phiên bản cũ/mới và task còn chạy có đúng dự kiến không?
- **Traffic:** request đang được định tuyến đến revision nào? Có instance chưa cập nhật nhận lưu lượng không?
- **Health:** readiness, liveness và smoke test có đạt không?
- **Business behavior:** thao tác nghiệp vụ quan trọng có hoạt động đúng không?
- **Data:** migration, message và dữ liệu được ghi trong quá trình rollout có nhất quán không?
- **Resources:** tài nguyên tạo dở, job, volume hoặc endpoint tạm có cần cleanup không?
- **Observability:** log, metric và trace có gắn với operation ID hoặc release ID không?

Một endpoint trả HTTP 200 chỉ là một tín hiệu. Cần kiểm tra phiên bản phản hồi và các luồng nghiệp vụ quan trọng. Đối với rollout nhiều replica, có thể cần xác minh nhiều instance hoặc dựa trên telemetry của bộ định tuyến để chắc rằng không còn traffic đến revision không mong muốn.

## 14. Checklist cho pipeline và người vận hành

Trước khi triển khai:

- [ ] Có deployment/release ID và correlation ID để tra cứu.
- [ ] Lưu artifact version/digest, source commit và môi trường đích.
- [ ] Biết timeout nào là request, polling, progress hay workload timeout.
- [ ] Có API hoặc nguồn dữ liệu có thẩm quyền để truy vấn trạng thái.
- [ ] Đã xác định cơ chế cancel, rollback và cleanup của nền tảng.
- [ ] Retry có giới hạn và có kiểm soát idempotency.

Khi gặp timeout:

- [ ] Ghi lại thông báo, thời điểm và bên phát sinh timeout.
- [ ] Giữ lại operation ID hoặc release ID.
- [ ] Truy vấn trạng thái operation hiện tại.
- [ ] Kiểm tra controller, workload, events và traffic.
- [ ] Không chạy lại deploy chỉ vì client ngừng chờ.
- [ ] Nếu gửi cancel, tiếp tục theo dõi đến trạng thái cuối.

Trước khi tuyên bố đã dừng:

- [ ] Có trạng thái terminal từ control plane.
- [ ] Controller không còn báo operation đang tiến triển.
- [ ] Workload và task liên quan đã ở trạng thái được xác định.
- [ ] Traffic routing đã được kiểm tra.
- [ ] Tài nguyên tạo dở và dữ liệu đã được đánh giá.
- [ ] Nếu rollback được thực hiện, operation rollback đã được xác minh riêng.
- [ ] Kết quả được ghi vào release record hoặc incident.

## Kết luận

Hết thời gian chờ theo dõi chỉ cho biết client, pipeline hoặc công cụ quan sát không nhận được kết quả trong thời hạn của nó. Deployment có thể vẫn đang chạy, đã thành công, đã thất bại hoặc đang xử lý yêu cầu hủy. Muốn kết luận chính xác, hãy lưu operation ID, truy vấn trạng thái tại control plane, đối chiếu workload và traffic, rồi xác minh trạng thái terminal. Hủy, rollback và cleanup là các hành động riêng cần được thực hiện và kiểm chứng theo đúng cơ chế của nền tảng. Cách làm này ngăn triển khai trùng, giữ lịch sử phát hành rõ ràng và giúp xử lý timeout an toàn trong toàn bộ vòng đời deployment.

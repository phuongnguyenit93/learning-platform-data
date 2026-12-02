# Dừng mềm (graceful shutdown) và dừng cưỡng bức

Khi triển khai phiên bản mới, hệ thống thường phải dừng các tiến trình đang chạy để thay thế chúng bằng tiến trình mới. Nếu chỉ kết thúc process ngay lập tức, request đang xử lý có thể bị ngắt, message có thể bị xử lý lặp, giao dịch chưa commit có thể thất bại và dữ liệu tạm có thể mất. Vì vậy, quy trình dừng cần xác định cách ứng dụng ngừng nhận công việc, hoàn tất hoặc bàn giao công việc đang xử lý và đóng tài nguyên trước khi tiến trình kết thúc.

**Dừng mềm (graceful shutdown)** cho ứng dụng một khoảng thời gian và tín hiệu phù hợp để tự đóng lại có trật tự. **Dừng cưỡng bức (forceful shutdown)** kết thúc tiến trình khi nó không dừng đúng hạn hoặc cần loại bỏ ngay một trạng thái nguy hiểm. Hai cách đều có vai trò trong vận hành, nhưng hậu quả và điều kiện sử dụng khác nhau.

## 1. Vì sao cần quy trình dừng có kiểm soát?

Một tiến trình đang phục vụ không chỉ là một PID. Nó có thể đang giữ kết nối, xử lý request, chạy transaction, tiêu thụ message, giữ lease hoặc ghi dữ liệu vào storage. Kết thúc process đột ngột có thể để lại công việc ở trạng thái không rõ ràng.

Các rủi ro thường gặp:

- Request đang xử lý bị ngắt trước khi trả response.
- Client không biết thao tác đã commit hay chưa và gửi lại yêu cầu, gây xử lý trùng.
- Worker đã nhận message nhưng chưa xác nhận hoàn tất; message được giao lại hoặc bị mất nếu cơ chế ack sai.
- Transaction bị rollback, hoặc một chuỗi thao tác nhiều bước dừng ở trạng thái trung gian.
- File, buffer, lock, socket và connection pool chưa được đóng đúng cách.
- Instance giữ leader lease hoặc distributed lock lâu hơn cần thiết, làm chậm việc thay thế.
- Log và telemetry cuối cùng chưa được flush, khiến điều tra sự cố thiếu bằng chứng.

Dừng có kiểm soát giúp giảm các tình huống này và tạo điều kiện thay thế instance mà người dùng ít nhận thấy gián đoạn. Tuy nhiên, graceful shutdown không bảo đảm mọi công việc đều hoàn tất: ứng dụng vẫn có thể hết thời gian chờ, máy chủ có thể mất điện hoặc tiến trình có thể crash. Vì vậy, công việc và dữ liệu vẫn cần được thiết kế để chịu được việc thực thi lại.

## 2. Dừng mềm và dừng cưỡng bức khác nhau thế nào?

| Khía cạnh | Graceful shutdown | Forceful shutdown |
|---|---|---|
| Cách kết thúc | Gửi tín hiệu/lệnh dừng để ứng dụng tự xử lý | Buộc hệ điều hành kết thúc process |
| Công việc mới | Ngừng nhận công việc mới | Có thể bị ngắt ngay khi process kết thúc |
| Công việc đang chạy | Có thời gian drain, hoàn tất hoặc bàn giao | Có thể bị cắt giữa chừng |
| Tài nguyên | Ứng dụng có cơ hội đóng kết nối và flush dữ liệu | Cleanup trong ứng dụng có thể không chạy |
| Thời gian | Có giới hạn chờ được cấu hình | Thường kết thúc nhanh |
| Rủi ro | Có thể treo nếu handler không kết thúc | Có nguy cơ mất trạng thái tạm và tạo công việc dở dang |
| Trường hợp dùng | Phát hành, scale-in, bảo trì và dừng bình thường | Process treo, vượt timeout hoặc cần cô lập khẩn cấp |

Dừng mềm là lựa chọn mặc định cho hoạt động triển khai thông thường. Dừng cưỡng bức là cơ chế cuối cùng khi tiến trình không thể tự kết thúc trong thời gian cho phép hoặc tiếp tục tồn tại gây nguy hiểm cho hệ thống.

Cần hiểu rằng “graceful” là hành vi do ứng dụng thực hiện khi nhận lệnh dừng. Chỉ gửi SIGTERM hoặc bấm Stop chưa đủ nếu ứng dụng bỏ qua tín hiệu, không ngừng nhận request mới hoặc không quản lý công việc đang chạy.

## 3. Ứng dụng cần làm gì khi nhận yêu cầu dừng?

Một shutdown handler nên thực hiện các bước theo thứ tự rõ ràng:

1. **Chuyển trạng thái sang stopping:** ghi nhận yêu cầu dừng và ngăn các thành phần nội bộ khởi tạo công việc mới.
2. **Ngừng nhận công việc mới:** từ chối request mới, ngừng poll queue, dừng scheduler hoặc không nhận thêm task.
3. **Rút khỏi luồng phân phối:** đánh dấu readiness là false và phối hợp với load balancer/service discovery để traffic mới không còn được gửi đến instance.
4. **Drain công việc đang chạy:** cho request, job hoặc message đang xử lý hoàn tất trong giới hạn thời gian.
5. **Lưu trạng thái cần thiết:** commit transaction, ghi checkpoint hoặc bàn giao công việc theo ngữ nghĩa của hệ thống.
6. **Đóng tài nguyên:** giải phóng connection pool, socket, file handle, thread pool, consumer và telemetry exporter.
7. **Ghi nhận kết quả và thoát:** log trạng thái dừng rồi kết thúc process với exit code phù hợp.

Thứ tự có thể thay đổi tùy loại workload. Ví dụ, một worker cần ngừng poll queue trước khi drain message hiện tại; một API cần đánh dấu readiness false và phối hợp loại khỏi backend pool trước khi chờ các request đang xử lý. Một batch job có thể cần lưu checkpoint trước khi thoát.

Shutdown handler phải có tính idempotent: nếu nhận lệnh dừng nhiều lần, nó không được đóng tài nguyên hai lần hoặc làm hỏng trạng thái. Các thao tác cleanup nên có timeout riêng để một kết nối bị treo không khiến toàn bộ shutdown vô hạn.

## 4. Tín hiệu dừng trên Linux và hành vi của service manager

Trên Linux/Unix, process thường nhận tín hiệu để bắt đầu dừng:

- **SIGTERM:** yêu cầu kết thúc có kiểm soát. Ứng dụng có thể bắt tín hiệu này, ngừng nhận việc và chạy cleanup.
- **SIGINT:** thường phát sinh khi người dùng ngắt chương trình từ terminal; ứng dụng có thể xử lý như một yêu cầu dừng.
- **SIGQUIT:** có hành vi mặc định kết thúc process và trên một số hệ thống tạo core dump; cách xử lý tùy ứng dụng.
- **SIGKILL:** buộc kernel kết thúc process. Ứng dụng không thể bắt, chặn hoặc xử lý cleanup khi nhận tín hiệu này.

Ví dụ gửi yêu cầu dừng mềm đến một process:

~~~bash
kill -TERM 2458
~~~

Ví dụ dừng một service systemd:

~~~bash
sudo systemctl stop orders-api.service
sudo systemctl status orders-api.service
~~~

systemd gửi tín hiệu dừng theo cấu hình của unit, thường là SIGTERM, rồi chờ trong khoảng `TimeoutStopSec`. Nếu process không kết thúc trước giới hạn, systemd có thể gửi SIGKILL theo chính sách kết thúc của unit. Cấu hình `KillSignal`, `TimeoutStopSec`, `SendSIGKILL` và `KillMode` ảnh hưởng đến cách dừng process và các process con.

Không nên dùng SIGKILL như thao tác dừng bình thường vì ứng dụng không có cơ hội flush dữ liệu hoặc đóng tài nguyên. Nếu cần dùng, hãy xác định process và phạm vi process group chính xác; tránh kết thúc nhầm tiến trình khác hoặc chỉ giết process cha trong khi process con còn tồn tại.

## 5. Dừng service trên Windows

Trên Windows, Service Control Manager (SCM) gửi lệnh điều khiển stop đến service. Service cần xử lý yêu cầu này, báo trạng thái đang dừng (STOP_PENDING) và hoàn tất việc đóng tài nguyên trước khi báo STOPPED.

Với service có thời gian dừng dài, implementation cần cập nhật trạng thái và checkpoint phù hợp để SCM cùng công cụ quản trị hiểu rằng service vẫn đang thực hiện shutdown. Nếu service không phản hồi hoặc vượt thời gian chờ, người vận hành cần kiểm tra trạng thái, log và quy trình phục hồi trước khi dùng biện pháp kết thúc process từ bên ngoài.

Ví dụ gửi yêu cầu stop:

~~~powershell
Stop-Service -Name "OrdersApi"
Get-Service -Name "OrdersApi"
~~~

Lệnh stop yêu cầu service thực hiện quy trình dừng theo hợp đồng của Windows Service. Nó không thay thế shutdown handler trong ứng dụng. Một chương trình console chạy như process thông thường cũng không tự động xử lý lệnh stop của SCM nếu chưa được xây dựng hoặc host đúng cách như Windows service.

Cần phân biệt trạng thái service với trạng thái process. SCM có thể báo STOP_PENDING trong lúc ứng dụng đang drain; người vận hành nên xem thêm log và thời gian chờ. Nếu buộc phải kết thúc process, cần theo quy trình vận hành có thẩm quyền và ghi nhận tác động có thể xảy ra đến request, job và dữ liệu đang xử lý.

## 6. Drain traffic và kết nối trước khi thay thế instance

Với ứng dụng nhận HTTP hoặc TCP traffic, dừng process ngay khi bắt đầu rollout có thể làm mất các kết nối đang hoạt động. Quy trình thay thế cần phối hợp readiness, load balancer và thời gian drain.

Một trình tự phổ biến:

1. Đánh dấu instance không còn sẵn sàng nhận request mới.
2. Cập nhật service discovery hoặc backend pool để ngừng gửi traffic mới.
3. Chờ thay đổi được truyền đến các lớp phân phối traffic.
4. Cho request đang chạy và kết nối cần thiết hoàn tất trong giới hạn.
5. Đóng listener và kết nối còn lại.
6. Kết thúc process.

Có thể cần giữ các kết nối keep-alive, WebSocket, streaming hoặc long polling trong một khoảng thời gian. Với kết nối dài hạn, cần chính sách giới hạn thời gian drain và thông báo cho client reconnect. Không nên giả định tất cả client sẽ ngắt kết nối ngay khi readiness chuyển false.

Load balancer deregistration delay, application request timeout và termination grace period phải được phối hợp. Nếu load balancer còn gửi traffic sau khi ứng dụng đã đóng listener, request sẽ thất bại. Nếu thời gian drain dài hơn thời gian orchestrator cho phép, process có thể bị kill giữa chừng.

## 7. Dừng worker và xử lý message an toàn

Worker tiêu thụ message có rủi ro riêng vì broker có thể giao lại message khi consumer mất kết nối hoặc không acknowledge trong thời hạn.

Khi nhận shutdown:

- Ngừng poll hoặc nhận message mới.
- Chờ message đang xử lý hoàn tất trong giới hạn thời gian.
- Chỉ acknowledge sau khi kết quả đã được ghi bền vững theo đúng ngữ nghĩa nghiệp vụ.
- Nếu không thể hoàn tất, để message được requeue hoặc hết visibility/lease theo chính sách broker.
- Đóng consumer và connection sau khi đã xử lý trạng thái message.

Không nên ack message ngay khi bắt đầu xử lý. Nếu process bị kill sau ack nhưng trước khi commit kết quả, message có thể biến mất khỏi queue trong khi công việc chưa hoàn tất. Ngược lại, nếu commit xong nhưng chưa ack, message có thể được giao lại. Vì vậy, handler cần idempotent hoặc có cơ chế deduplication để lần xử lý lại không tạo side effect trùng.

Với job dài, có thể lưu checkpoint để tiếp tục từ vị trí gần nhất. Checkpoint cần được ghi bền vững và nhất quán với dữ liệu đã commit. Nếu checkpoint được ghi trước khi kết quả được lưu, công việc có thể bị bỏ qua; nếu ghi sau, một phần công việc có thể lặp lại. Cần thiết kế transaction hoặc cơ chế bù trừ phù hợp.

## 8. Phối hợp thời gian chờ và termination grace period

Mỗi lớp có thể có một timeout riêng:

- Thời gian chờ request hoặc job.
- Thời gian drain của load balancer.
- Timeout đóng kết nối và flush telemetry của ứng dụng.
- `TimeoutStopSec` của systemd hoặc thời gian dừng service tương ứng.
- `terminationGracePeriodSeconds` của Kubernetes.
- Timeout của pipeline hoặc deployment controller.

Các timeout cần được thiết kế theo quan hệ, không cấu hình độc lập. Ứng dụng phải có đủ thời gian drain và cleanup trước khi service manager hoặc orchestrator buộc kết thúc process. Có thể dùng nguyên tắc:

```text
Thời gian drain + cleanup của ứng dụng
    < thời gian grace period của nền tảng
    - phần thời gian dành cho hook và các bước điều phối
```

Đây là quan hệ thiết kế khái quát; cần đo thời gian thực tế và chừa biên an toàn. Grace period quá ngắn khiến shutdown mềm bị biến thành dừng cưỡng bức. Grace period quá dài có thể làm rollout hoặc scale-in chậm và giữ tài nguyên không cần thiết.

Ví dụ, nếu ứng dụng cần tối đa 25 giây để drain request và 5 giây để đóng connection pool, nền tảng phải cấp thời gian lớn hơn tổng đó và tính thêm độ trễ deregistration hoặc hook. Không chọn timeout chỉ dựa trên thời gian khởi động; shutdown có đặc điểm và giới hạn riêng.

## 9. Thay thế instance trong rolling deployment

Trong rolling deployment, bộ điều phối thay instance cũ bằng instance mới theo từng đợt. Mục tiêu là duy trì đủ capacity trong khi phiên bản mới được khởi động và kiểm tra.

Một quy trình tổng quát:

~~~mermaid
flowchart TD
    A["Bắt đầu rollout"] --> B["Tạo instance mới"]
    B --> C["Startup và readiness đạt"]
    C --> D["Đưa instance mới vào traffic"]
    D --> E["Đánh dấu instance cũ không ready"]
    E --> F["Drain request và job đang chạy"]
    F --> G["Graceful shutdown instance cũ"]
    G --> H{"Dừng trong grace period?"}
    H -- "Có" --> I["Giải phóng instance cũ"]
    H -- "Không" --> J["Ghi nhận timeout và force stop theo policy"]
    J --> I
    I --> K{"Còn instance cần thay?"}
    K -- "Có" --> B
    K -- "Không" --> L["Xác minh rollout hoàn tất"]
~~~

Đưa instance mới vào trạng thái Ready trước khi loại instance cũ giúp duy trì capacity, nhưng chỉ an toàn nếu hệ thống có đủ tài nguyên và hai phiên bản có thể hoạt động đồng thời. Cần kiểm soát:

- **Max surge:** số instance bổ sung được phép tạo trong lúc rollout.
- **Max unavailable:** số instance tối đa có thể không phục vụ.
- **Readiness gate:** chỉ chuyển traffic đến instance mới khi đã sẵn sàng.
- **Drain policy:** cách rút instance cũ khỏi traffic và chờ công việc.
- **Shutdown timeout:** thời gian ứng dụng được phép kết thúc mềm.
- **Rollback condition:** điều kiện dừng rollout nếu instance mới không đạt health hoặc business guardrail.

Các giá trị phải dựa trên capacity, thời gian khởi động, thời gian xử lý request và yêu cầu availability. Nếu maxUnavailable quá lớn, rollout có thể làm thiếu capacity. Nếu maxSurge quá thấp, rollout có thể chậm hoặc không thể tiến triển khi instance mới cần thời gian warm-up.

## 10. Hook dừng trong Kubernetes và container

Trong Kubernetes, khi Pod bị xóa hoặc thay thế, kubelet phối hợp quá trình kết thúc container trong khoảng grace period đã cấu hình. Lifecycle hook như `preStop` có thể chạy trước khi container nhận tín hiệu dừng; sau đó runtime gửi tín hiệu kết thúc theo cấu hình, thường là SIGTERM. Nếu container không dừng trước khi grace period hết, runtime có thể buộc kết thúc bằng SIGKILL.

Ví dụ cấu hình:

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: orders-api
      image: registry.example.com/orders-api@sha256:...
      lifecycle:
        preStop:
          exec:
            command: ["/app/orders-api", "drain"]
~~~

Ví dụ chỉ minh họa cách khai báo. Lệnh `drain` phải thực sự được ứng dụng hỗ trợ, có timeout và idempotent. Không dùng một lệnh sleep cố định thay cho việc drain có kiểm soát. Thời gian chạy hook nằm trong grace period tổng thể; vì vậy, hook kéo dài sẽ làm giảm thời gian còn lại cho ứng dụng xử lý SIGTERM và cleanup.

Khi Pod kết thúc, EndpointSlice và các lớp routing được cập nhật để loại endpoint khỏi luồng phục vụ; việc cập nhật không nhất thiết diễn ra đồng thời trên mọi proxy hoặc load balancer. Ứng dụng vẫn nên xử lý request đang đến trong giai đoạn chuyển tiếp và hỗ trợ retry/reconnect ở client. Không dựa hoàn toàn vào hook để bảo đảm không có traffic mới.

Container nên chạy ứng dụng ở foreground làm tiến trình chính để runtime truyền tín hiệu dừng đến đúng process. Nếu entrypoint tạo shell hoặc process wrapper, cần bảo đảm tín hiệu được chuyển tiếp đúng và process con được thu dọn. Có thể dùng exec form của ENTRYPOINT/CMD hoặc init process phù hợp khi container có nhiều process con.

## 11. Dừng cưỡng bức: khi nào và cần làm gì sau đó?

Dừng cưỡng bức có thể cần thiết khi:

- Process bị deadlock và không thể xử lý tín hiệu dừng.
- Shutdown handler bị treo hoặc vượt timeout đã định.
- Process gây nguy cơ bảo mật hoặc tiếp tục làm hỏng dữ liệu.
- Instance phải được loại bỏ khẩn cấp để bảo vệ hệ thống.
- Máy chủ hoặc runtime cần giải phóng tài nguyên sau khi đã thử dừng mềm.

Trước khi buộc kết thúc, nếu tình huống cho phép, hãy ghi nhận PID/container, phiên bản, trạng thái readiness, request/job đang xử lý và log gần nhất. Sau khi dừng, cần kiểm tra:

- Có request nào bị client retry hoặc timeout không?
- Message nào chưa được acknowledge hoặc có thể được giao lại?
- Transaction và dữ liệu có ở trạng thái nhất quán không?
- Lock, lease hoặc leader ownership đã được giải phóng hay hết hạn chưa?
- Có process con hoặc tài nguyên bên ngoài còn tồn tại không?
- Instance thay thế đã Ready và có đủ capacity chưa?
- Có cần đối soát, replay, deduplicate hoặc chạy compensating action không?

Không được xem việc process biến mất là bằng chứng công việc đã hoàn tất. Force stop cần tạo một sự kiện vận hành để kiểm tra hậu quả và xác minh trạng thái hệ thống.

## 12. Các lỗi thường gặp khi shutdown và replacement

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Request thất bại trong rollout | Instance cũ dừng trước khi traffic được drain | Kiểm tra readiness, deregistration delay và shutdown sequence |
| Process luôn bị SIGKILL | Grace period ngắn hoặc handler không kết thúc | Đo thời gian drain, cleanup và xem log shutdown |
| Worker xử lý trùng message | Commit và ack không được phối hợp hoặc message được giao lại | Kiểm tra ack timing, idempotency và deduplication |
| Message bị mất | Ack trước khi kết quả được lưu bền vững | Kiểm tra thứ tự commit/ack và broker semantics |
| Rollout bị treo | Shutdown chờ request/job vô hạn | Đặt timeout cho công việc và giới hạn drain |
| Process cha dừng nhưng process con còn chạy | Tín hiệu không được truyền tiếp hoặc KillMode không phù hợp | Kiểm tra process tree, entrypoint và service manager |
| Kết nối WebSocket bị ngắt đột ngột | Chưa có chính sách reconnect hoặc drain cho kết nối dài | Kiểm tra client retry, connection lifetime và thông báo dừng |
| Instance mới và cũ cùng ghi dữ liệu gây lỗi | Hai phiên bản không tương thích hoặc migration chưa an toàn | Kiểm tra schema compatibility và thứ tự rollout |
| Lease/lock bị giữ sau khi process dừng | Lease không có TTL hoặc cleanup không hoàn tất | Kiểm tra expiration, fencing token và cơ chế takeover |

Khi phân tích lỗi, hãy xem timeline từ lúc bắt đầu rollout đến lúc process kết thúc. Ghi nhận thời điểm readiness false, thời điểm ngừng nhận traffic, tín hiệu stop, số request/job còn chạy, timeout và force kill. Timeline giúp xác định phần nào trong quá trình dừng đã không hoạt động như thiết kế.

## 13. Checklist graceful shutdown và thay thế

Trước khi phát hành hoặc scale-in, hãy xác nhận:

- [ ] Ứng dụng nhận và xử lý tín hiệu/lệnh dừng đúng cách.
- [ ] Shutdown handler có thể chạy lặp an toàn và có timeout.
- [ ] Readiness chuyển sang false trước khi instance dừng nhận công việc mới.
- [ ] Load balancer/service discovery có đủ thời gian loại instance khỏi luồng traffic.
- [ ] Request dài, streaming và kết nối keep-alive có chính sách drain hoặc reconnect.
- [ ] Worker ngừng nhận message mới và xử lý ack/requeue đúng ngữ nghĩa.
- [ ] Transaction, checkpoint và dữ liệu tạm được xử lý nhất quán.
- [ ] Connection pool, socket, thread, consumer và telemetry được đóng có trật tự.
- [ ] Timeout của ứng dụng, hook, service manager và orchestrator được phối hợp.
- [ ] Rolling replacement duy trì đủ capacity và chỉ đưa instance mới vào traffic khi Ready.
- [ ] Force stop có điều kiện kích hoạt, quyền thực hiện và quy trình kiểm tra hậu quả.
- [ ] Sau thay thế đã xác minh health, dữ liệu, queue và kết quả nghiệp vụ.

Graceful shutdown cho ứng dụng cơ hội ngừng nhận việc, drain công việc đang chạy và giải phóng tài nguyên trước khi process kết thúc. Forceful shutdown cần thiết khi tiến trình không thể dừng trong giới hạn hoặc phải được loại bỏ khẩn cấp, nhưng có thể để lại request và công việc dở dang. Phối hợp tín hiệu dừng, readiness, drain, timeout và cơ chế xử lý lại an toàn giúp thay thế instance có kiểm soát và giảm gián đoạn trong quá trình triển khai.


# Chẩn đoán tăng lỗi khi rút instance do drain và timeout không khớp

Trong một đợt Rolling Update, Blue-Green hoặc Canary, hệ thống thường rút Pod/VM cũ khỏi load balancer (LB) trước khi dừng hoặc cập nhật instance. Nếu thời gian drain, request timeout, idle timeout, graceful shutdown và termination grace period không được phối hợp, lỗi có thể tăng đúng vào thời điểm instance rời pool: request bị reset, gateway trả 502/504, client timeout, gRPC stream bị ngắt hoặc worker xử lý lại message.

Một dấu hiệu dễ gây hiểu nhầm là instance đã bị đánh dấu `draining` hoặc đã biến mất khỏi danh sách target, nhưng request vẫn lỗi trong vài giây tiếp theo. Điều này có thể xảy ra vì LB, proxy, client và ứng dụng quản lý các lớp connection khác nhau; endpoint removal không tự đóng connection đã mở, còn một process bị dừng trước khi các request đang chạy hoàn tất sẽ tạo lỗi dù health check trước đó vẫn xanh.

Bài học hướng dẫn chẩn đoán theo timeline, phân biệt các loại timeout, thu thập bằng chứng từ Kubernetes/cloud LB/application/client, khoanh vùng nguyên nhân và khôi phục an toàn. Mục tiêu là xác định chính xác lớp nào kết thúc request trước thời hạn, vì sao rollout tạo ra lỗi, và cách đặt lại drain/shutdown budget để không lặp lại sự cố.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện lỗi tăng đột biến có liên quan tới việc deregister/rút instance khỏi LB.
2. Phân biệt deregistration delay, connection drain, request timeout, idle timeout, client timeout và termination grace period.
3. Dựng timeline giữa LB, EndpointSlice, preStop, SIGTERM, application shutdown và client request.
4. Dùng status code, reset reason, request duration và in-flight metrics để khoanh vùng.
5. Chẩn đoán các trường hợp LB drain ngắn hơn request, process thoát sớm hoặc grace period bị tiêu hết.
6. Kiểm tra HTTP keep-alive, HTTP/2/gRPC, WebSocket và background worker trong lúc drain.
7. Khôi phục rollout bằng cách pause, giữ capacity và chuyển traffic về target ổn định.
8. Thiết kế timeout hierarchy, idempotent retry và graceful shutdown có deadline.
9. Viết post-incident evidence và kiểm thử lại trên Kubernetes hoặc cloud.

## 1. Nhận diện sự cố drain/timeout mismatch

### 1.1. Dấu hiệu thường gặp

Sự cố thường xuất hiện khi rollout, scale-in, node drain, thay instance group hoặc chuyển traffic giữa Blue và Green. Các dấu hiệu:

- 5xx hoặc timeout tăng đúng lúc target chuyển sang `draining`/`deregistering`.
- Request thành công ở instance còn lại nhưng lỗi trên instance vừa rút.
- Log ứng dụng ghi nhận client disconnect, broken pipe, connection reset hoặc request bị hủy.
- LB báo target unhealthy/unused trong khi application vẫn có in-flight request.
- Pod/VM bị dừng trước khi request dài hoàn tất.
- Container thoát với mã thường liên quan tới force kill; log không có `shutdown completed`.
- gRPC stream/WebSocket bị đóng khi target bị rút.
- Worker message bị redeliver hoặc side effect có dấu hiệu chạy trùng sau khi instance kết thúc.
- Error rate tăng theo từng batch, sau đó giảm khi rollout pause hoặc traffic quay về pool cũ.

Không phải mọi 502/504 đều do drain. Cần đối chiếu thời điểm, target identity, request trace và lifecycle event. Status code phụ thuộc sản phẩm/proxy; ví dụ 499 thường là mã do một số proxy dùng khi client đóng kết nối, không phải mã HTTP chuẩn được mọi LB phát ra.

### 1.2. Vì sao lỗi tập trung ở thời điểm rút instance?

Khi instance đang `IN_SERVICE`, LB chọn nó cho kết nối hoặc request mới. Khi deregister, LB ngừng chọn target theo semantics của sản phẩm, nhưng connection đã mở có thể vẫn tồn tại. Trong khi đó, rollout controller có thể gửi lệnh dừng service hoặc xóa Pod. Nếu application process thoát trước khi request hoàn tất, LB/client quan sát thấy upstream reset hoặc timeout.

Ngược lại, nếu LB tiếp tục gửi request mới trong lúc ứng dụng đã đóng listener, các request mới cũng có thể fail. Hai tình huống nhìn giống nhau trên dashboard nhưng nguyên nhân và cách sửa khác nhau.

### 1.3. Phân biệt lỗi mới phát sinh và lỗi được ghi muộn

Một request có thể bắt đầu trước thời điểm deregister, nhưng log error chỉ xuất hiện khi client timeout hoặc server đóng socket sau đó. Vì vậy, đừng chỉ so sánh timestamp của log lỗi với timestamp rollout. Cần xem:

- Request start time và end time.
- Target/instance được chọn ban đầu.
- Thời điểm target bắt đầu drain.
- Thời điểm server nhận SIGTERM hoặc đóng listener.
- Timeout phía LB, proxy và client.
- Trace/span hoặc request ID xuyên các lớp.

Nếu request bắt đầu trước khi target bị rút và kết thúc sau đó bằng reset, khả năng cao là connection drain/shutdown mismatch. Nếu request bắt đầu sau khi app đã ngừng accept nhưng LB vẫn route tới target, cần điều tra propagation hoặc routing state.

## 2. Hiểu đúng các loại timeout

### 2.1. Không có một timeout duy nhất

Các hệ thống thường có nhiều bộ đếm thời gian độc lập:

| Timeout | Thành phần sở hữu | Điều nó giới hạn |
| --- | --- | --- |
| Request/application deadline | Ứng dụng | Thời gian tối đa ứng dụng cho phép xử lý một request/operation |
| Upstream/proxy request timeout | Reverse proxy/API gateway | Thời gian chờ response từ backend theo semantics của proxy |
| LB idle timeout | Load balancer | Khoảng thời gian connection không có dữ liệu truyền qua |
| Client timeout/deadline | Client/SDK/browser | Thời gian caller chờ response trước khi hủy hoặc báo timeout |
| Deregistration delay/drain timeout | LB/target group | Khoảng thời gian xử lý connection/request hiện hữu sau khi target bị rút |
| Keep-alive timeout | Server/proxy/client | Thời gian giữ connection nhàn rỗi để tái sử dụng |
| Stream/session lifetime | Application/proxy | Thời gian tối đa cho stream/WebSocket/session dài hạn |
| `preStop` duration | Kubernetes lifecycle hook | Thời gian hook thực thi trước khi kubelet gửi tín hiệu kết thúc |
| `terminationGracePeriodSeconds` | Kubernetes Pod | Tổng thời gian graceful termination, bao gồm thời gian `preStop` |
| Service stop timeout | systemd/service supervisor | Thời gian chờ process dừng trước khi buộc kết thúc |

Tên gọi và semantics thay đổi theo nền tảng. Cần đọc cấu hình thực tế và kiểm tra behavior, không chỉ dựa vào tên field.

### 2.2. Request timeout khác idle timeout

Request timeout thường giới hạn thời gian chờ một response hoặc một request operation. Idle timeout giới hạn khoảng không có byte truyền qua connection. Một request streaming có thể chạy lâu nhưng vẫn hoạt động nếu thường xuyên gửi dữ liệu; ngược lại, một request bị treo không gửi byte có thể bị idle timeout đóng dù tổng thời gian chưa dài.

Đối với HTTP/2/gRPC, nhiều stream có thể dùng chung một TCP connection. Một idle/connection timeout có thể tác động tới nhiều stream; cần xem timeout ở cả connection và stream layer.

### 2.3. Deregistration delay không phải request deadline

Deregistration delay là khoảng LB cho target đã bị rút để xử lý connection hiện hữu theo chính sách của LB. Nó không tự đặt giới hạn xử lý nghiệp vụ trong ứng dụng, cũng không bảo đảm mọi request sẽ hoàn tất. Khi delay hết, LB có thể đóng connection hoặc chuyển target sang trạng thái khác tùy sản phẩm; ứng dụng vẫn phải có deadline và graceful shutdown riêng.

Nếu request hợp lệ có thể chạy 120 giây nhưng drain timeout chỉ 30 giây, request có nguy cơ bị cắt khi target bị rút. Nếu drain timeout là 300 giây nhưng Pod chỉ được phép graceful termination 30 giây, process vẫn có thể bị dừng trước khi LB hoàn tất drain.

### 2.4. Client timeout và server completion có thể lệch nhau

Client timeout không chứng minh server đã hủy operation. Server có thể đã commit side effect rồi nhưng response không tới được client. Client retry một thao tác không idempotent có thể tạo đơn hàng, thanh toán hoặc job trùng.

Với operation có side effect:

- Dùng idempotency key ổn định xuyên các lần retry.
- Lưu operation state để caller truy vấn kết quả sau timeout.
- Kiểm tra trạng thái commit trước khi retry.
- Không suy luận “thất bại” chỉ từ việc client không nhận response.

## 3. Timeline của một lần rút instance

### 3.1. Timeline tổng quát

Một lần rollout có thể tạo ra các mốc sau:

1. Rollout controller yêu cầu LB deregister target hoặc Kubernetes bắt đầu xóa Pod.
2. LB/EndpointSlice cập nhật routing state; các proxy cần thời gian nhận thay đổi.
3. Ứng dụng chuyển sang drain, readiness false và ngừng nhận công việc mới.
4. Connection hiện hữu tiếp tục xử lý trong giới hạn drain/request/session.
5. `preStop` hoàn tất; kubelet gửi SIGTERM cho process.
6. Application graceful shutdown chờ in-flight request/stream/task hoàn tất và đóng tài nguyên.
7. Process thoát; nếu grace deadline hết trước đó, process có thể bị force kill.
8. LB xác nhận target đã rút hoàn toàn; rollout controller cập nhật/cài artifact hoặc tiếp tục batch.

Các hoạt động này có thể song song, và thứ tự chính xác phụ thuộc tích hợp giữa controller, LB và runtime. Vì vậy cần ghi timeline thực tế thay vì giả định mọi bước tuần tự hoàn hảo.

```mermaid
sequenceDiagram
    participant R as Rollout Controller
    participant LB as Load Balancer
    participant K as Kubernetes / Host
    participant A as Application
    participant C as Client
    C->>LB: Request bắt đầu
    LB->>A: Forward tới target
    R->>LB: Deregister target
    LB->>LB: Ngừng chọn target cho luồng mới
    Note over LB,A: Connection hiện hữu có thể tiếp tục
    R->>K: Delete Pod / stop instance
    K->>A: preStop / drain signal
    A->>A: Readiness false, ngừng nhận work mới
    A-->>C: Hoàn tất response nếu còn trong deadline
    K->>A: SIGTERM
    A->>A: Drain in-flight và cleanup
    alt Thoát trước grace deadline
        A-->>K: Process exit
    else Grace deadline hết
        K->>A: Force termination
        A--xC: Connection có thể reset/timeout
    end
```

Sơ đồ chỉ minh họa một luồng. Trong thực tế, EndpointSlice propagation, LB deregistration và hook có thể diễn ra đồng thời. Grace countdown của Pod bắt đầu khi termination được yêu cầu và bao gồm thời gian `preStop`.

### 3.2. Timeline cần thu thập khi có incident

Ghi timestamp UTC cho ít nhất:

| Mốc | Nguồn | Dữ liệu cần lấy |
| --- | --- | --- |
| `t_release` | CI/CD/GitOps | Release ID, commit, artifact digest, stage/batch |
| `t_deregister_requested` | Rollout/LB API | Target ID, request ID, desired state |
| `t_target_draining` | LB | Health/target state thực tế |
| `t_endpoint_not_ready` | Kubernetes | Pod condition, EndpointSlice conditions |
| `t_prestop_start/end` | Kubelet/application | Hook duration và exit result |
| `t_sigterm` | Application/host | Signal received, shutdown started |
| `t_last_new_request` | App/proxy | Request mới cuối cùng tới target |
| `t_last_inflight_end` | Application | Request/stream/task cuối cùng kết thúc |
| `t_process_exit` | Runtime/systemd | Exit code, signal, duration |
| `t_drain_complete` | LB | Target state sau drain |
| `t_error_start/end` | LB/client/app | Error window và loại lỗi |

Không phải nền tảng nào cũng cung cấp đủ mốc. Ghi rõ nguồn nào thiếu và dùng log/trace tương quan để ước lượng; không tự điền timestamp giả định.

## 4. Các kiểu timeout mismatch thường gặp

### 4.1. LB drain ngắn hơn request đang chạy

**Triệu chứng:** request dài thường fail khi target rời pool; request ngắn vẫn thành công. Error xuất hiện gần thời điểm hết deregistration delay.

**Cơ chế:** LB chỉ cho connection hiện hữu một khoảng drain ngắn. Request hợp lệ vẫn đang chạy khi deadline drain hết; LB/proxy đóng connection hoặc ngừng duy trì target, khiến client nhận reset/5xx/timeout.

**Bằng chứng:** request duration vượt drain timeout; error timestamp trùng với drain deadline; active connection/in-flight count vẫn lớn khi target drain complete; log ứng dụng không ghi response hoàn tất.

**Khắc phục:** đặt request deadline hợp lý, tăng drain timeout nếu platform hỗ trợ và capacity cho phép, hoặc chuyển tác vụ dài sang async. Với streaming, định nghĩa heartbeat/max stream lifetime và reconnect/resume. Không tăng timeout vô hạn để giữ request không giới hạn.

### 4.2. Application dừng trước khi LB ngừng gửi request

**Triệu chứng:** request mới tới target sau khi listener đã đóng; app log `connection refused`, LB upstream reset hoặc health target dao động.

**Cơ chế:** app nhận SIGTERM/đóng listener trước khi deregistration/endpoint propagation hoàn tất. LB hoặc proxy vẫn có routing state cũ hoặc connection pool upstream còn chọn target.

**Bằng chứng:** `t_process_exit` hoặc `t_listener_closed` sớm hơn `t_last_new_request`; EndpointSlice/LB state đổi muộn; request start time sau khi app vào drain.

**Khắc phục:** bắt đầu deregister/mark unready đủ sớm; dùng `preStop`/drain endpoint để báo ứng dụng; chờ propagation buffer đã đo; giữ process sống trong lúc proxy ngừng gửi request mới. Kiểm tra integration giữa cloud LB, ingress/service mesh và Pod termination.

### 4.3. Pod grace period ngắn hơn tổng shutdown budget

**Triệu chứng:** container bị SIGKILL/exit 137, log shutdown bị cắt, worker task redelivery hoặc request reset sau một khoảng cố định.

**Cơ chế:** `terminationGracePeriodSeconds` là tổng thời gian từ lúc Pod bắt đầu terminate và bao gồm `preStop`. Nếu hook chờ 20 giây, app drain cần 30 giây và cleanup cần 5 giây nhưng grace chỉ 30 giây, app không có đủ thời gian.

**Bằng chứng:** hook duration chiếm phần lớn grace; `shutdown started` nhưng không có `shutdown completed`; Pod event ghi grace period expired hoặc container bị force killed.

**Khắc phục:** tính lại tổng budget, giới hạn hook, đặt deadline app thấp hơn Pod grace và giữ safety margin. Kiểm tra PID 1 có nhận/forward SIGTERM hay không.

### 4.4. LB drain dài hơn thời gian process được phép sống

**Triệu chứng:** LB vẫn báo target đang draining nhưng process đã thoát hoặc bị force kill; request còn lại bị reset gần thời điểm Pod/VM dừng.

**Cơ chế:** deregistration delay được cấu hình dài, nhưng Pod grace/systemd stop timeout ngắn hơn. LB chờ target drain; runtime không chờ LB và kết thúc process theo deadline riêng.

**Bằng chứng:** `t_process_exit` sớm hơn `t_drain_complete`; target state còn draining khi app log shutdown complete/connection reset; grace deadline hoặc `TimeoutStopSec` nhỏ hơn drain window.

**Khắc phục:** đồng bộ LB drain với application shutdown và host/Pod grace. Hoặc làm app chủ động hoàn tất/đóng protocol connection sớm hơn trong một budget đã định, rồi mới cho process thoát. Không chỉ tăng LB timeout nếu runtime vẫn force kill sớm.

### 4.5. Client timeout ngắn hơn server operation

**Triệu chứng:** client báo timeout, nhưng server log ghi operation hoàn tất sau đó; retry tạo giao dịch hoặc job trùng.

**Cơ chế:** client bỏ chờ trước khi application deadline kết thúc. Server tiếp tục xử lý side effect; lần retry thứ hai chạy song song hoặc sau đó.

**Bằng chứng:** cùng business key có nhiều request ID; server completion timestamp sau client timeout; provider/database ghi nhận operation thành công.

**Khắc phục:** thống nhất deadline hierarchy, propagate cancellation khi có thể, dùng idempotency key và operation status. Tác vụ dài nên trả 202 + operation ID thay vì giữ HTTP request.

### 4.6. Idle timeout cắt stream hoặc connection dài

**Triệu chứng:** WebSocket/gRPC stream hoặc request streaming bị đóng sau khoảng thời gian gần như cố định, dù application chưa hết request deadline.

**Cơ chế:** LB/proxy/client idle timeout ngắn hơn khoảng không có dữ liệu; stream không gửi heartbeat/keepalive hoặc timeout của các lớp không tương thích.

**Bằng chứng:** connection close sau khoảng idle gần cố định; app không có lỗi xử lý; proxy/LB log chỉ ra idle timeout/reset; các stream có khoảng im lặng dài bị ảnh hưởng nhiều hơn.

**Khắc phục:** đặt heartbeat/keepalive hợp lý, điều chỉnh idle timeout theo policy và giới hạn max stream/session lifetime. Kiểm tra cả hai chiều truyền dữ liệu và timeout ở mọi hop.

### 4.7. Keep-alive connection còn sống sau khi target bị rút

**Triệu chứng:** một số request mới vẫn tới instance đang drain, dù LB đã ngừng tạo connection mới.

**Cơ chế:** proxy/client tái sử dụng connection đã thiết lập; deregistration thường không tự hủy mọi connection hiện hữu. HTTP/2 còn có thể multiplex nhiều stream trên cùng connection.

**Bằng chứng:** request mới dùng connection ID/HTTP2 connection cũ; target state đã draining nhưng active connection còn; thời gian sống connection vượt thời điểm deregister.

**Khắc phục:** dùng protocol-aware drain, ngừng nhận stream mới/GOAWAY khi phù hợp, đặt keep-alive/max connection age và cho client reconnect. Kiểm tra semantics sticky session và upstream connection pool.

### 4.8. Retry storm làm lỗi tăng mạnh hơn nguyên nhân ban đầu

**Triệu chứng:** một tỷ lệ request reset nhỏ dẫn tới request rate tăng vọt, 429/5xx trên downstream và lỗi lan sang Stable.

**Cơ chế:** client, SDK, gateway và service đều retry độc lập; backoff thiếu jitter hoặc retry không giới hạn. Một request lỗi do drain được nhân thành nhiều attempt.

**Bằng chứng:** attempt count/request ID tăng; retry rate tăng cùng thời điểm drain; downstream QPS vượt baseline; nhiều request trùng business key.

**Khắc phục:** đặt retry budget tổng, exponential backoff + jitter, phân loại retryable error, deadline và idempotency. Tránh retry đồng thời ở mọi tầng nếu không có ngân sách chung.

### 4.9. Dấu hiệu khác nhau theo deployment strategy

| Chiến lược | Thời điểm dễ xuất hiện lỗi drain | Rủi ro đặc trưng | Evidence cần ưu tiên |
| --- | --- | --- | --- |
| **Recreate** | Khi toàn bộ pool cũ dừng và pool mới chưa sẵn sàng, hoặc khi failover/cutover kết thúc quá sớm | Có thể không còn target healthy; downtime và lỗi tập trung thành một khoảng rõ | Thời gian dừng/mở pool, healthy target count, startup/readiness, synthetic success và recovery duration |
| **Rolling Update** | Mỗi lần một Pod/VM bị rút khỏi pool hoặc khi batch kế tiếp bắt đầu | Nhiều đợt lỗi nhỏ lặp lại; batch quá lớn làm capacity còn lại quá tải | Error theo target/version/batch, EndpointSlice/LB state, drain duration, in-flight count và headroom |
| **Blue-Green** | Khi chuyển routing từ Blue sang Green hoặc giữ Blue trong rollback window | Connection cũ có thể còn ở Blue; Green có thể chưa warm/capacity đủ; rollback có thể không tương thích dữ liệu | Actual traffic distribution, sticky/keep-alive connection, health/capacity hai pool, cutover/cutback timeline và schema compatibility |
| **Canary** | Khi candidate weight tăng hoặc khi giảm weight/rút candidate sau khi gate fail | Candidate có traffic nhỏ nhưng shared dependency bị ảnh hưởng; retry có thể lan sang Stable | Candidate-vs-Stable error/latency, actual weight, sample count, shared dependency saturation và retry rate |

Recreate có thể dùng pool/failover dự phòng nên không nhất thiết luôn có downtime; Blue-Green và Canary cũng có thể có connection dài tồn tại sau khi routing đổi. Tên strategy không xác định timeout semantics: phải kiểm tra LB, proxy và application thực tế.

## 5. Quy trình chẩn đoán theo từng lớp

### 5.1. Bước 1 — Xác định phạm vi và dừng lan rộng

Trước khi điều tra sâu:

1. Xác định release ID, batch, strategy và target/Pod/VM liên quan.
2. Pause rollout hoặc ngừng tăng Canary weight.
3. Giữ đủ healthy capacity; nếu cần, scale up Stable hoặc thêm target đã kiểm chứng.
4. Không xóa log, restart hàng loạt hoặc force delete instance đang giữ state.
5. Nếu regression nghiêm trọng, chuyển traffic về pool/version ổn định theo runbook.
6. Lưu dashboard snapshot, event timeline và trace mẫu trước khi chúng hết retention.

Mục tiêu ban đầu là giảm impact và giữ bằng chứng. Không tiếp tục batch kế tiếp trong khi chưa biết batch hiện tại đã drain an toàn chưa.

### 5.2. Bước 2 — Phân loại lỗi theo nguồn

Phân nhóm các lỗi:

- **Client-side:** timeout, cancellation, connection reset, retry.
- **LB/proxy:** target reset, no healthy upstream, 502/503/504, idle timeout.
- **Application:** panic/crash, shutdown deadline, listener closed, request canceled.
- **Platform:** Pod termination, SIGKILL, OOM, node shutdown, endpoint propagation.
- **Dependency:** DB pool exhausted, downstream timeout, queue lag hoặc throttling.
- **Business:** duplicate operation, payment mismatch, incomplete workflow.

Một request có thể xuất hiện ở nhiều nhóm. Dùng trace/request ID và timestamp để tìm lớp đầu tiên phát sinh lỗi, không chỉ lớp cuối cùng trả status code.

### 5.3. Bước 3 — So sánh thời điểm lỗi với drain lifecycle

Tạo timeline cho ít nhất một request thành công và một request lỗi trên cùng target. Đánh dấu:

- Request start/end.
- Target deregister request/actual state.
- Pod readiness/EndpointSlice change.
- `preStop` start/end.
- SIGTERM/listener close.
- Grace/drain timeout expiry.
- Client timeout/retry.

Nếu lỗi tập trung ở một mốc deadline cố định, kiểm tra timeout tương ứng. Nếu lỗi bắt đầu ngay khi readiness false nhưng trước SIGTERM, kiểm tra routing/connection reuse. Nếu lỗi bắt đầu sau SIGTERM, kiểm tra application shutdown behavior.

### 5.4. Bước 4 — Kiểm tra LB và routing

Xác minh:

- Target deregistration được yêu cầu lúc nào và được xác nhận lúc nào?
- Target state thực tế là healthy, draining, unused hay unhealthy?
- Drain/deregistration delay được cấu hình ở đâu?
- LB có ngừng request mới nhưng giữ connection hiện hữu không?
- Sticky session, HTTP/2, WebSocket hoặc connection pool ảnh hưởng thế nào?
- Có health check fail trước khi rollout chủ động deregister không?
- Proxy/service mesh có timeout riêng khác với LB ngoài không?

Không coi response thành công từ API deregister là bằng chứng drain đã hoàn tất. Poll trạng thái và đối chiếu access log/active connection.

### 5.5. Bước 5 — Kiểm tra ứng dụng và runtime

Thu thập:

- `preStop` hook duration/result.
- Readiness/draining state transition.
- SIGTERM received timestamp.
- In-flight request/stream count khi shutdown.
- Listener close và graceful server shutdown logs.
- Process exit code/signal.
- Pod grace hoặc systemd `TimeoutStopSec`.
- Worker poll/lease/checkpoint/ack state.

Nếu ứng dụng không ghi nhận SIGTERM, kiểm tra PID 1, shell wrapper, process supervisor và container entrypoint. Nếu hook chờ dependency bên ngoài, kiểm tra timeout của hook và fallback path.

### 5.6. Bước 6 — Kiểm tra timeout hierarchy

Liệt kê timeout thực tế theo từng hop, không dùng giá trị dự kiến từ tài liệu cũ:

| Hop | Giá trị hiện tại | Nguồn xác minh | Có thể cắt request? |
| --- | --- | --- | --- |
| Client/SDK | Ghi số đo/config | Client config/log | Có |
| API gateway/edge proxy | Ghi số đo/config | Gateway config/log | Có |
| External LB | Drain, idle, request timeout | LB config/target log | Có |
| Ingress/service mesh | Upstream/read/stream timeout | Proxy config/access log | Có |
| Application server | Request/keep-alive/shutdown deadline | App config/log | Có |
| Pod/host supervisor | Grace/stop timeout | Pod spec/systemd event | Có |
| Dependency | DB/HTTP/queue timeout | Client library config | Có |

Nếu nhiều timeout cùng tồn tại, xác định deadline đầu tiên có thể kết thúc request/connection. Đó thường là điểm quyết định lỗi, nhưng cần xét retry và cancellation có thể tạo thêm request.

### 5.7. Bước 7 — Kiểm tra dependency và side effect

Drain mismatch có thể tạo retry storm làm quá tải database/cache/API ngoài. Kiểm tra:

- DB connection pool, lock wait, transaction timeout.
- Downstream latency, 429/5xx và retry count.
- Queue depth, visibility timeout, redelivery và DLQ.
- Idempotency record và business operation state.
- Payment/order/inventory reconciliation.
- Cache/session state sau khi instance bị rút.

Nếu client timeout nhưng server đã commit, cần reconciliation trước khi cho retry hàng loạt.

## 6. Công cụ và lệnh thu thập evidence

### 6.1. Kubernetes Pod lifecycle

Các lệnh read-only tham khảo:

```bash
kubectl -n production get pods -l app=orders-api -o wide
kubectl -n production describe pod <pod-name>
kubectl -n production get pod <pod-name> -o yaml
kubectl -n production get events --sort-by=.lastTimestamp
kubectl -n production logs <pod-name> -c api --since=30m
kubectl -n production logs <pod-name> -c api --previous
```

Kiểm tra:

- `deletionTimestamp` và `terminationGracePeriodSeconds`.
- Container state, exit code, reason và restart count.
- Lifecycle hook và event liên quan.
- Readiness/liveness/startup probe transition.
- Log `drain started`, `SIGTERM received`, `shutdown completed`.
- OOMKilled, Error hoặc exit do signal.

Lệnh `--previous` chỉ hữu ích nếu container đã restart và runtime còn lưu log của container trước. Không giả định log cũ luôn có sẵn.

### 6.2. EndpointSlice và Service routing

```bash
kubectl -n production get endpointslice \
  -l kubernetes.io/service-name=orders-api -o yaml

kubectl -n production get svc orders-api -o yaml
kubectl -n production get endpoints orders-api -o wide
```

Đối chiếu endpoint conditions như `ready`, `serving`, `terminating` cùng Pod label/target. EndpointSlice update không chứng minh ingress, service mesh hoặc cloud LB đã nhận thay đổi; cần xem log và target state ở các lớp đó.

### 6.3. Deployment rollout state

```bash
kubectl -n production rollout status deployment/orders-api
kubectl -n production rollout history deployment/orders-api
kubectl -n production get deployment,replicaset,pods -l app=orders-api -o wide
kubectl -n production describe deployment orders-api
```

Thu thập revision, desired/available replicas, `maxSurge`, `maxUnavailable`, Pod terminating và thời điểm batch bắt đầu. Rollout status `complete` không chứng minh không có request reset; phải đối chiếu SLI và trace.

### 6.4. Cloud load balancer

Với cloud LB, thu thập từ console/API/CLI chính thức của provider:

- Target ID, target group/backend pool và zone.
- Deregistration request/target state transitions.
- Deregistration delay/connection draining config.
- Health check result và unhealthy reason.
- Access log, connection log hoặc request trace nếu có.
- Idle timeout, backend request timeout và client-facing timeout.
- Sticky session, HTTP/2, WebSocket và slow-start settings.

Tên state và log field khác nhau giữa AWS, Azure, Google Cloud và LB tự quản lý. Không dùng một lệnh CLI chung hoặc giả định mọi provider có cùng semantics.

### 6.5. Application/proxy metrics

Các metric nên có:

| Metric | Dùng để chẩn đoán |
| --- | --- |
| `inflight_requests` | Request còn chạy khi drain bắt đầu |
| `active_connections` | Connection còn mở theo target |
| `request_duration_seconds` | Request dài có vượt drain/deadline không |
| `drain_duration_seconds` | Thời gian từ drain start tới complete |
| `shutdown_duration_seconds` | Thời gian từ SIGTERM tới process exit |
| `new_requests_during_drain_total` | Request mới còn tới sau khi bắt đầu drain |
| `connection_reset_total` | Reset theo direction/reason nếu instrument được |
| `client_disconnect_total` | Client đóng kết nối trước response |
| `forced_termination_total` | Process bị force kill/hết grace |
| `retry_attempts_total` | Retry tăng do request bị cắt |
| `queue_redelivery_total` | Message được giao lại sau worker shutdown |

Đặt label có cardinality kiểm soát như service, version, zone, target group và error class. Request ID, connection ID và Pod UID chi tiết nên nằm trong logs/traces thay vì metric label nếu cardinality tăng cao.

## 7. Phân tích lỗi theo protocol

### 7.1. HTTP/1.1 keep-alive

Một TCP connection có thể phục vụ nhiều request tuần tự. Khi target bắt đầu drain, request đang chạy có thể hoàn tất, nhưng request tiếp theo trên connection đã mở có thể vẫn tới nếu client/proxy tái sử dụng connection.

Kiểm tra:

- LB/proxy có ngừng tạo connection mới hay ngừng cả request trên connection cũ?
- Server có trả `Connection: close` hoặc giới hạn keep-alive khi drain không?
- Client có retry request sau reset không?
- Connection max age/idle timeout của mỗi hop có phù hợp không?

Đừng đóng socket ngay khi nhận SIGTERM nếu handler đang xử lý request có thể hoàn tất trong deadline. Cũng không giữ connection vô hạn; đặt giới hạn drain và retry semantics.

### 7.2. HTTP/2 và gRPC

HTTP/2 multiplex nhiều stream trên một connection. Khi server hoặc proxy đóng connection mà không graceful, nhiều RPC có thể bị ảnh hưởng đồng thời.

Kiểm tra:

- GOAWAY có được gửi khi server drain không?
- Client có dừng tạo stream mới và reconnect không?
- RPC đang chạy có deadline riêng không?
- Stream dài có checkpoint/resume không?
- Proxy có HTTP/2 upstream connection pool giữ connection tới target cũ không?

Dùng graceful stop API của framework nếu có; đặt max stream lifetime và deadline để không giữ Pod/VM mãi. Retry RPC có side effect cần idempotency.

### 7.3. WebSocket và TCP session dài

LB deregistration không nhất thiết đóng WebSocket/TCP session đang mở. Một session có thể tồn tại lâu hơn cả drain timeout nếu LB giữ connection, hoặc bị cắt đột ngột khi timeout hết.

Thiết kế nên có:

- Close frame/notification trước khi terminate.
- Client reconnect với backoff/jitter.
- Session state lưu bên ngoài instance nếu cần resume.
- Max session lifetime và heartbeat.
- Metrics số session còn lại khi drain.

### 7.4. Background worker/queue

Rút instance khỏi LB HTTP không dừng queue poller. Nếu worker bị terminate giữa lúc xử lý, broker có thể giao lại message sau visibility timeout/lease expiry.

Kiểm tra:

- Worker dừng poll message mới khi drain chưa?
- Task hiện tại có checkpoint/lease extension không?
- Ack có chỉ thực hiện sau khi commit side effect không?
- Visibility timeout có dài hơn processing budget hoặc được gia hạn không?
- Duplicate delivery có idempotent không?
- DLQ/redelivery tăng đúng thời điểm rollout không?

HTTP request error và worker redelivery có thể là hai biểu hiện của cùng một lifecycle mismatch, nhưng cần dashboard/trace riêng để chứng minh.

## 8. Khôi phục sự cố đang diễn ra

### 8.1. Pause và giữ capacity

Khi error spike xuất hiện trong rollout:

1. Pause batch hoặc Canary promotion ngay.
2. Ngăn automation tiếp tục deregister thêm target.
3. Xác định target lỗi và target ổn định còn lại.
4. Giữ/khôi phục đủ healthy capacity; scale up Stable nếu cần và có quota.
5. Kiểm tra LB target state và routing thực tế.
6. Không terminate instance đang giữ in-flight request/task nếu chưa có containment plan.

### 8.2. Chọn containment phù hợp

| Tình huống | Containment |
| --- | --- |
| Candidate mới gây lỗi | Đưa candidate weight về 0 hoặc rút candidate theo drain an toàn |
| Target cũ bị terminate quá sớm | Tạm dừng terminate, giữ thêm healthy target hoặc tăng surge capacity |
| LB vẫn route tới app đã đóng | Sửa routing/deregister state, xác minh propagation trước khi dừng process |
| Drain timeout quá ngắn | Pause rollout, điều chỉnh timeout sau khi kiểm tra capacity và platform semantics |
| Retry storm | Giảm retry/concurrency, bật backoff/jitter và bảo vệ downstream |
| Worker redelivery/duplicate side effect | Pause consumer/replay, giữ DLQ và chạy reconciliation |
| Data compatibility không rõ | Giữ trạng thái ổn định, không rollback destructive migration vội |

### 8.3. Rollback hay roll-forward?

Rollback code có thể an toàn nếu schema/config/message vẫn tương thích. Nếu candidate đã ghi dữ liệu theo format mới, publish event mới hoặc chạy migration destructive, quay lại code cũ có thể làm lỗi nặng hơn.

Trước khi rollback:

- Xác minh schema và data compatibility.
- Kiểm tra request timeout nhưng có thể đã commit.
- Đối soát payment/order/side effect.
- Kiểm tra queue message đã publish và consumer version.
- Chuyển routing theo đúng drain protocol.
- Đo thời gian tới khi SLO và business workflow phục hồi.

Nếu rollback không an toàn, dùng containment và roll-forward/adapter/reconciliation theo runbook.

### 8.4. Không force delete để che lỗi drain

Force delete Pod/VM có thể làm mất cơ hội graceful shutdown, để process cũ tiếp tục chạy trên node hoặc tạo split-brain với worker/stateful service. Chỉ dùng khi đã xác minh ownership/fencing và có lý do vận hành rõ. Lỗi drain cần được giải quyết bằng lifecycle/timeout/routing đúng, không bằng cách bỏ qua quá trình kết thúc.

## 9. Thiết lập timeout hierarchy đúng

### 9.1. Nguyên tắc thiết kế

Timeout phải được thiết kế theo từng loại request/connection, không sao chép một con số cho mọi lớp. Một quan hệ tham khảo cho request HTTP thông thường:

\[
T_{app\ deadline} < T_{proxy/LB\ request} < T_{client\ deadline}
\]

Ứng dụng kết thúc xử lý trước khi proxy/LB hết thời gian chờ; client chờ lâu hơn một khoảng truyền response hợp lý để nhận kết quả server. Đây là thứ tự tham khảo, không áp dụng máy móc cho mọi kiến trúc; cần tính gateway timeout, retry, streaming và deadline propagation.

Với drain/shutdown:

\[
T_{app\ drain} \ge T_{max\ allowed\ in-flight} + T_{cleanup}
\]

\[
T_{pod\ grace} \ge T_{preStop} + T_{app\ drain} + T_{safety}
\]

`T_preStop` đã bao gồm mọi propagation wait nằm trong hook. Không cộng trùng cùng một khoảng thời gian. Nếu LB cần giữ connection tới khi request hoàn tất, drain deadline phải đủ cho request hợp lệ hoặc ứng dụng/proxy phải chủ động kết thúc protocol connection có kiểm soát trước deadline.

### 9.2. Ví dụ tính shutdown budget

Giả sử:

- `preStop` gọi drain endpoint và chờ propagation: tối đa 8 giây.
- Request dài nhất được phép tiếp tục: 25 giây tính từ lúc application drain bắt đầu.
- Cleanup/flush telemetry: 4 giây.
- Safety margin: 8 giây.

Pod grace tối thiểu theo mô hình này:

\[
8 + 25 + 4 + 8 = 45\ giây
\]

Có thể chọn 55 hoặc 60 giây nếu rollout/capacity cho phép. Cần đo p95/p99 drain thực tế và kiểm tra deadline application không vượt thời gian còn lại sau hook.

### 9.3. Ví dụ hierarchy cho request

Một cấu hình giả định:

| Lớp | Timeout giả định | Vai trò |
| --- | ---: | --- |
| Application request deadline | 20 giây | Ngừng xử lý operation quá budget |
| Ingress/proxy upstream timeout | 25 giây | Chờ backend có giới hạn |
| External LB request timeout | 30 giây | Bao phủ proxy/backend response theo semantics sản phẩm |
| Client deadline | 35 giây | Cho phép nhận response và network margin |

Các con số chỉ minh họa thứ tự; idle timeout, keep-alive timeout và deregistration delay là các cấu hình riêng, không nằm trong bảng request deadline này. Cần xác minh gateway/LB thực tế có timeout kiểu request hay chỉ idle/connection timeout.

### 9.4. Drain timeout cho request dài

Nếu request dài hơn drain budget:

- Giới hạn request deadline nếu nghiệp vụ cho phép.
- Chuyển tác vụ dài sang async job và trả operation ID.
- Dùng chunk/checkpoint/resume cho upload/export/stream.
- Tách traffic dài hạn sang pool có lifecycle riêng nếu cần.
- Cấu hình LB drain đủ dài cho thời lượng cho phép và bảo đảm runtime grace đủ tương ứng.

Không đặt drain timeout vô hạn. Một connection treo có thể giữ tài nguyên và làm rollout không bao giờ hoàn tất.

### 9.5. Timeout cho worker

Với queue consumer, processing timeout, visibility timeout/lease, shutdown grace và retry policy phải tương thích. Nếu processing có thể dài, worker cần heartbeat/lease extension và checkpoint. Khi drain, dừng nhận task mới, hoàn tất hoặc lưu checkpoint task hiện tại, rồi ack/release đúng semantics. Không ack sớm để làm rollout nhanh.

## 10. Cấu hình tham khảo trên Kubernetes

### 10.1. Deployment với preStop và grace period

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/commerce/orders-api@sha256:<verified-digest>
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 1
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain?wait=5s
                port: http
```

Ví dụ giả định `/internal/drain` đặt readiness false, ngừng nhận work mới và chờ propagation có giới hạn. `terminationGracePeriodSeconds: 60` là tổng thời gian, bao gồm hook 5 giây; app còn khoảng thời gian còn lại để xử lý SIGTERM và cleanup. Giá trị thực tế phải dựa trên request duration, proxy propagation và rollout capacity.

### 10.2. Các lỗi cấu hình thường gặp

- `preStop` sleep lâu nhưng không thay readiness hoặc drain state.
- Hook chờ dependency không có timeout và tiêu hết grace period.
- App đóng listener ngay khi nhận SIGTERM trong khi LB vẫn route.
- Grace period ngắn hơn request/stream deadline.
- Readiness chỉ kiểm tra port mở, báo Ready trước khi init hoàn tất.
- Liveness fail trong lúc drain và restart container giữa request.
- `maxUnavailable` quá lớn khiến capacity còn lại không chịu được traffic.
- `maxSurge` thiếu quota nên candidate không thể Ready trước khi Pod cũ bị xóa.

### 10.3. Readiness và liveness có vai trò khác nhau

Readiness false rút Pod khỏi tập endpoint sẵn sàng cho traffic mới theo Service semantics, nhưng không đóng connection hiện hữu. Liveness chỉ nên đánh giá process có thể tiếp tục chạy hay không; không dùng liveness để phản ánh trạng thái drain. Ứng dụng vẫn cần protocol-aware graceful shutdown.

## 11. Ví dụ trên VM/cloud load balancer

### 11.1. Quy trình target group

Với LB có target group/backend pool, quy trình khái niệm:

1. Gửi deregister target và ghi request ID.
2. Poll target state tới khi LB xác nhận đang draining/đã ngừng chọn target mới.
3. Theo dõi active connection/in-flight request nếu nền tảng cung cấp.
4. Cho application hoàn tất request/task theo deadline.
5. Chỉ stop service/terminate VM sau khi drain hoàn tất hoặc policy timeout được kích hoạt.
6. Cập nhật artifact, start và kiểm tra local readiness.
7. Register target lại; chờ health check pass và warm-up nếu có.

API trả thành công có thể chỉ xác nhận yêu cầu đã nhận. State transition thực tế phải được poll/quan sát.

### 11.2. Cloud provider khác nhau

AWS, Azure, Google Cloud và LB tự quản lý có tên gọi và behavior khác nhau cho deregistration delay, connection draining, idle timeout, health check và target state. Khi điều tra, lưu config snapshot cùng thời điểm incident. Không suy ra timeout từ default của provider hoặc từ môi trường staging nếu production có cấu hình khác.

### 11.3. Nginx/HAProxy/service mesh

Nếu có nhiều lớp proxy, vẽ đầy đủ đường đi:

```text
Client -> Edge LB -> Ingress/Reverse Proxy -> Service Mesh -> Application
```

Mỗi lớp có thể có upstream timeout, idle timeout, keep-alive pool và graceful reload riêng. Một lớp ngừng route target không có nghĩa lớp phía sau đã đóng connection. Xác định lớp đầu tiên phát reset/timeout bằng access log, upstream timing và trace.

## 12. Kiểm thử tái hiện và xác minh bản sửa

### 12.1. Reproduce có kiểm soát

Trong staging hoặc môi trường test tương đồng:

1. Chạy ít nhất hai instance sau LB.
2. Tạo endpoint test có thời gian xử lý 10, 30 và 60 giây, có trace/request ID.
3. Gửi traffic đều và một số connection keep-alive/HTTP2.
4. Bắt đầu deregister một target trong khi request đang chạy.
5. Quan sát target state, app drain, SIGTERM và client response.
6. Thử nhiều drain/grace/request timeout để tái hiện failure.
7. Lưu log, metrics, traces và timeline UTC.

Không tạo endpoint test có side effect production hoặc dùng dữ liệu thật nhạy cảm.

### 12.2. Test matrix

| Test | Điều kiện | Kết quả cần xác minh |
| --- | --- | --- |
| D-01 | Request ngắn hơn drain timeout | Request hoàn tất, không reset |
| D-02 | Request gần bằng drain timeout | Kết quả đúng theo deadline, không bị cắt ngoài policy |
| D-03 | Request dài hơn drain timeout | Có cancellation/async/resume rõ, không side effect trùng |
| D-04 | App shutdown gần grace deadline | Process thoát graceful, không force kill |
| D-05 | LB vẫn route trong propagation window | App còn xử lý request theo policy hoặc từ chối có kiểm soát |
| D-06 | Keep-alive/HTTP2 stream đang mở | Drain/GOAWAY/reconnect hoạt động đúng |
| D-07 | WebSocket/TCP session dài | Client nhận close/reconnect/resume theo contract |
| D-08 | Worker đang xử lý message | Checkpoint/ack/lease và redelivery an toàn |
| D-09 | Client retry sau timeout | Idempotency ngăn duplicate side effect |
| D-10 | Telemetry bị stale | Rollout Hold/Unknown, không promote |

### 12.3. Điều kiện pass sau khi sửa

- Không có request mới ngoài policy tới target sau drain propagation.
- Request hợp lệ đang chạy được hoàn tất hoặc hủy có kiểm soát trước deadline.
- Không có SIGKILL/forced termination trong test bình thường.
- Error/timeout rate không tăng vượt budget trong rollout.
- Queue redelivery và duplicate side effect nằm trong policy, có reconciliation.
- Rollout dừng đúng lúc nếu health/telemetry không đáng tin.
- Rollback/recovery đạt RTO và business invariant.

## 13. Bảng đối chiếu triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân khả dĩ | Evidence phân biệt | Hướng xử lý |
| --- | --- | --- | --- |
| 502/reset ngay khi Pod terminate | App đóng listener trước khi LB ngừng route | New request tới sau SIGTERM | Mark unready/deregister sớm, propagation wait |
| Request dài fail sau khoảng cố định | Drain/request timeout quá ngắn | Request duration gần drain deadline | Align deadline hoặc async/chunk |
| Exit 137 khi drain | Pod grace hết trước shutdown | Hook/app drain duration vượt grace | Tăng budget hợp lý, rút ngắn hook, sửa PID 1 |
| Target draining lâu, Pod đã exit | LB drain dài hơn runtime grace | `t_process_exit` trước `t_drain_complete` | Đồng bộ LB và runtime lifecycle |
| Client timeout nhưng DB commit | Client deadline ngắn hơn operation | DB record có nhưng response thiếu | Idempotency/status/reconciliation |
| gRPC nhiều stream fail cùng lúc | HTTP/2 connection bị đóng đột ngột | Nhiều stream cùng connection ID | GOAWAY/graceful stop/reconnect |
| WebSocket ngắt theo chu kỳ | Idle/max connection timeout | Close time tương ứng timeout | Heartbeat, session lifetime/resume |
| Queue redelivery tăng | Worker chết trước ack/checkpoint | Visibility timeout và process exit trùng | Worker drain/idempotency/checkpoint |
| Lỗi lan sang Stable | Retry storm/shared dependency saturation | Retry QPS và DB/queue saturation tăng | Retry budget, backoff, concurrency limit |

## 14. Runbook incident drain/timeout mismatch

| Bước | Hành động | Evidence cần lưu |
| --- | --- | --- |
| 1. Detect | Xác định error spike có trùng rollout/rút target không | Release ID, target, error window |
| 2. Contain | Pause batch/Canary, giữ healthy capacity | Controller state, target list, traffic weight |
| 3. Preserve | Lưu dashboard, log, trace, LB config và Pod spec | Evidence snapshot, timestamp UTC |
| 4. Timeline | Đối chiếu deregister, endpoint, hook, SIGTERM, process exit và client timeout | Lifecycle timeline |
| 5. Classify | Xác định request reset, idle timeout, app crash, dependency hay retry storm | Status/reset reason, trace, metrics |
| 6. Compare | So timeout thực tế ở client/LB/proxy/app/runtime | Timeout matrix và config revision |
| 7. Recover | Chuyển traffic về Stable hoặc roll-forward/rollback an toàn | Recovery duration, SLO, data checks |
| 8. Verify | Chạy synthetic/long-request/worker tests | Test reports và reconciliation |
| 9. Prevent | Sửa timeout hierarchy, drain hook và rollout gate | Change record, review/approval |
| 10. Close | Ghi root cause, impact và action owner | Incident report và evidence bundle |

### 14.1. Điều kiện kết thúc incident

Chỉ đóng incident khi:

- Error rate và latency trở lại trong SLO qua observation window đã định.
- Healthy capacity đủ cho peak demand.
- Không còn target/Pod ở trạng thái drain bất thường.
- Request timeout nhưng có thể đã commit được đối soát.
- Queue redelivery/DLQ và duplicate side effect đã được xử lý.
- Timeout/drain fix đã được kiểm thử trong môi trường phù hợp.
- Có owner và deadline cho action item còn lại.

### 14.2. Evidence và kết luận root cause

Root cause report cần phân biệt:

- **Confirmed:** được chứng minh bằng timeline/log/config/trace.
- **Contributing factor:** làm sự cố nặng hơn nhưng không phải trigger đầu tiên.
- **Hypothesis:** cần thêm test/dữ liệu để xác nhận.
- **Unknown:** không có đủ telemetry hoặc retention đã hết.

Ví dụ kết luận: “Request export có p99 42 giây nhưng LB deregistration delay là 30 giây. Các trace lỗi kết thúc sát drain deadline trong khi app còn in-flight request. Pod grace 60 giây không phải trigger chính; retry không idempotent làm phát sinh duplicate job. Đã pause rollout, chuyển export sang async và bổ sung drain test.” Chỉ dùng kết luận tương tự khi dữ liệu thực tế chứng minh.

## 15. Checklist phòng ngừa

### Timeout và lifecycle

- [ ] Có inventory timeout theo client, gateway, LB, proxy, app, dependency và runtime.
- [ ] Phân biệt request timeout với idle timeout và deregistration delay.
- [ ] Application deadline nằm trong request budget đã thiết kế.
- [ ] Drain đủ cho request/stream hợp lệ hoặc có cancellation/resume.
- [ ] `preStop` bounded và grace period bao gồm hook + app drain + cleanup + margin.
- [ ] PID 1 nhận SIGTERM và shutdown handler có deadline.
- [ ] LB drain, Pod grace và systemd stop timeout đã được kiểm thử cùng nhau.

### Traffic và protocol

- [ ] Target state được xác minh sau deregister, không chỉ dựa vào API response.
- [ ] Endpoint/ingress/service mesh propagation được đo.
- [ ] HTTP keep-alive và HTTP/2/gRPC có graceful drain.
- [ ] WebSocket/TCP session có close/reconnect/resume policy.
- [ ] Sticky session và upstream connection pool được tính đến.
- [ ] Worker queue dừng poll, checkpoint và ack/release đúng semantics.

### Reliability và evidence

- [ ] Retry budget/backoff/jitter và idempotency được xác định.
- [ ] Metrics có in-flight, active connection, drain duration và forced termination.
- [ ] Logs/traces có release ID, target ID, request ID và timestamp UTC.
- [ ] Test long request, timeout mismatch và force termination trong staging.
- [ ] Rollback/roll-forward có data compatibility và reconciliation.
- [ ] Rollout Hold khi telemetry stale hoặc drain state chưa xác minh.

## 16. Bài tập thực hành

### Bài tập 1 — Tìm timeout cắt request

Một request export có thể chạy 50 giây. LB deregistration delay là 30 giây, app shutdown deadline là 45 giây và Pod grace period là 60 giây. Khi rollout, request thường reset gần giây thứ 30. Hãy xác định nguyên nhân có khả năng cao và đề xuất hai cách sửa.

**Gợi ý:** drain deadline của LB ngắn hơn request hợp lệ nên connection có thể bị kết thúc trước khi app hoàn tất. Có thể điều chỉnh drain/request budget nếu capacity cho phép, hoặc chuyển export sang async/chunk/resume. Kiểm tra semantics LB thực tế trước khi thay config.

### Bài tập 2 — Process exit trước LB drain complete

LB cần 90 giây để drain, nhưng Pod có `terminationGracePeriodSeconds: 40`. Log cho thấy SIGTERM ở giây 8 và process exit ở giây 40 trong khi target vẫn `draining`. Hãy giải thích timeline và đề xuất thay đổi.

**Gợi ý:** runtime kết thúc process trước khi LB hoàn tất drain. Tính lại `preStop + app drain + cleanup + margin`, đồng bộ Pod grace với drain behavior, hoặc làm app đóng connection/request có kiểm soát sớm hơn. Không chỉ tăng LB delay.

### Bài tập 3 — Client timeout nhưng operation đã commit

Client timeout sau 5 giây, server ghi đơn thành công ở giây thứ 7. Client retry với request ID mới và tạo đơn thứ hai. Hãy xác định thiếu sót và cách khắc phục.

**Gợi ý:** client deadline ngắn hơn operation và không có idempotency key ổn định. Dùng idempotency key/operation ID, status lookup và deadline hierarchy; không coi timeout là bằng chứng transaction thất bại.

### Bài tập 4 — Phân biệt request timeout và idle timeout

Một gRPC stream hoạt động 10 phút nhưng không gửi dữ liệu trong 60 giây đầu tiên thì bị đóng. Application request deadline là 15 phút. Hãy nêu loại timeout có khả năng gây lỗi và dữ liệu cần xác minh.

**Gợi ý:** idle timeout của LB/proxy/connection có thể ngắn hơn khoảng im lặng, dù request deadline dài. Kiểm tra idle timeout từng hop, keepalive/heartbeat, GOAWAY/close reason và stream behavior.

### Bài tập 5 — Retry storm sau drain

Khi một batch 2 Pod bị rút, reset rate chỉ tăng 1%, nhưng request rate tới database tăng 4 lần và Stable cũng bắt đầu timeout. Hãy xây dựng giả thuyết và evidence để xác minh.

**Gợi ý:** client/gateway/service retry nhiều tầng, thiếu backoff/jitter hoặc idempotency; request lặp tạo thêm DB load. So sánh attempt count, idempotency key, downstream QPS, connection pool, trace và timing. Pause rollout, giới hạn retry/concurrency và reconciliation side effect.

## Ghi nhớ

- Error spike lúc rút instance thường là vấn đề phối hợp giữa LB drain, connection hiện hữu, application shutdown và timeout ở nhiều hop.
- Deregistration delay, request timeout, idle timeout, client deadline và Pod grace là các bộ đếm khác nhau.
- Endpoint removal không tự đóng keep-alive, HTTP/2, gRPC, WebSocket hoặc TCP connection đang mở.
- `terminationGracePeriodSeconds` bao gồm thời gian `preStop`; hook chờ lâu có thể làm application không còn đủ thời gian xử lý SIGTERM.
- So sánh timeline UTC của deregister, EndpointSlice, preStop, SIGTERM, process exit và request error để tìm deadline đầu tiên cắt request.
- Pause rollout và giữ healthy capacity trước khi sửa timeout; không force delete để che lỗi drain.
- Client timeout không chứng minh side effect chưa commit; dùng idempotency, operation state và reconciliation.
- Worker queue cần drain poller, checkpoint/lease và ack đúng thời điểm; redelivery phải an toàn.
- Thiết kế timeout hierarchy theo request class, stream lifetime và platform semantics; không dùng một con số cho mọi lớp.
- Chỉ kết luận root cause khi evidence hỗ trợ; phân biệt confirmed, contributing factor, hypothesis và unknown.

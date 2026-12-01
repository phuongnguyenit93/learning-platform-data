# Graceful shutdown, stop timeout và xử lý yêu cầu đang dở

Trong chương **Vòng đời triển khai và cập nhật ứng dụng an toàn**, dừng container là một phần của quá trình triển khai, thay thế phiên bản và bảo trì. Nếu tiến trình kết thúc ngay khi nhận signal, request đang xử lý có thể bị ngắt, giao dịch chưa commit có thể thất bại, message đã nhận có thể bị mất hoặc được xử lý lặp lại. Graceful shutdown giúp ứng dụng ngừng nhận công việc mới, hoàn tất công việc đang dở trong một khoảng thời gian hữu hạn, đóng tài nguyên và kết thúc trước khi runtime buộc dừng tiến trình.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học tập trung vào signal dừng container, vai trò PID 1, stop timeout, drain request HTTP, xử lý job nền, bảo toàn trạng thái và phối hợp thời gian dừng với Docker hoặc hệ thống điều phối.

Sau bài học, người học có thể:

- Mô tả trình tự Docker dừng container và thời điểm gửi SIGKILL.
- Thiết kế handler cho SIGTERM hoặc stop signal được cấu hình.
- Đảm bảo signal đến đúng tiến trình ứng dụng qua exec form hoặc init process.
- Ngừng nhận request mới và drain request đang xử lý.
- Hoàn tất, checkpoint hoặc đưa job đang dở về hàng đợi an toàn.
- Chọn stop timeout phù hợp với thời gian drain và cleanup.
- Cấu hình STOPSIGNAL, stop_signal và stop_grace_period.
- Kiểm thử graceful shutdown trong điều kiện tải, deploy và restart.

## 1. Graceful shutdown là gì?

Graceful shutdown là quy trình kết thúc ứng dụng có kiểm soát. Khi nhận yêu cầu dừng, ứng dụng chuyển sang trạng thái ngừng nhận công việc mới, xử lý hoặc kết thúc an toàn các công việc đang thực hiện, giải phóng tài nguyên và thoát trong thời hạn được cấp.

Một quy trình điển hình:

1. Nhận signal dừng.
2. Đánh dấu instance không còn sẵn sàng nhận request mới.
3. Ngừng nhận kết nối hoặc công việc mới.
4. Chờ request, transaction và job đang dở hoàn tất trong giới hạn thời gian.
5. Hủy hoặc checkpoint công việc chưa thể hoàn tất.
6. Đóng connection pool, consumer, file và tài nguyên khác.
7. Flush log, metric và trace cần thiết.
8. Thoát với mã trạng thái phù hợp.

~~~mermaid
flowchart TD
    STOP["Docker / orchestrator yêu cầu dừng"] --> SIGNAL["Gửi stop signal, thường là SIGTERM"]
    SIGNAL --> HANDLER["Ứng dụng nhận signal"]
    HANDLER --> UNREADY["Đánh dấu không sẵn sàng"]
    UNREADY --> DRAIN["Ngừng nhận request/job mới"]
    DRAIN --> WAIT["Drain request, transaction và job đang dở"]
    WAIT --> DONE{"Hoàn tất trước deadline?"}
    DONE -->|Có| CLEANUP["Đóng kết nối, flush telemetry, cleanup"]
    CLEANUP --> EXIT["Thoát bình thường"]
    DONE -->|Không| DEADLINE["Đến stop timeout"]
    DEADLINE --> FORCE["Runtime gửi SIGKILL"]
~~~

Graceful shutdown không có nghĩa là chờ vô hạn. Quy trình luôn cần deadline để hệ thống có thể tiếp tục rollout, restart hoặc giải phóng tài nguyên.

## 2. Docker dừng container theo trình tự nào?

Với lệnh docker stop, Docker gửi stop signal tới tiến trình chính của container. Signal mặc định thường là SIGTERM, trừ khi image hoặc cấu hình container chỉ định signal khác.

Sau khi gửi signal, Docker chờ trong khoảng thời gian grace period. Nếu container chưa dừng khi hết thời gian này, Docker gửi SIGKILL để kết thúc tiến trình.

Ví dụ:

~~~bash
docker stop --time 30 api
~~~

Lệnh yêu cầu Docker chờ tối đa 30 giây cho container api dừng sau stop signal. Khi hết thời gian, runtime buộc kết thúc tiến trình bằng SIGKILL.

Trên Linux, timeout mặc định của docker stop thường là 10 giây nếu không chỉ định. Nền tảng và phiên bản có thể có mặc định khác; hãy cấu hình rõ ràng cho workload cần thời gian drain dài hơn.

### Phân biệt stop, kill và restart

| Lệnh | Hành vi |
|---|---|
| docker stop | Gửi stop signal, chờ timeout, sau đó có thể gửi SIGKILL |
| docker kill | Mặc định gửi SIGKILL ngay; có thể chỉ định signal khác |
| docker restart | Dừng rồi khởi động lại container theo timeout được cung cấp hoặc mặc định |
| docker compose stop | Dừng service container theo stop signal và grace period |
| docker compose down | Dừng rồi loại bỏ container/network thuộc project; volume không bị xóa nếu không dùng tùy chọn xóa volume |

Không dùng docker kill làm quy trình dừng bình thường nếu ứng dụng cần drain request hoặc lưu trạng thái. Nó phù hợp hơn cho trường hợp cần kết thúc cưỡng bức hoặc thử nghiệm hành vi signal.

## 3. Stop signal: SIGTERM, SIGINT và STOPSIGNAL

SIGTERM là signal thường được dùng để yêu cầu tiến trình kết thúc có kiểm soát. Ứng dụng có thể cài handler để bắt signal, ngừng nhận công việc mới và cleanup.

Một số signal thường gặp:

| Signal | Ý nghĩa thường dùng |
|---|---|
| SIGTERM | Yêu cầu kết thúc có kiểm soát |
| SIGINT | Ngắt tiến trình, thường phát sinh từ terminal hoặc cấu hình tương tác |
| SIGQUIT | Yêu cầu kết thúc; một số ứng dụng dùng để kích hoạt hành vi riêng như dump trạng thái |
| SIGKILL | Kết thúc cưỡng bức; tiến trình không thể bắt hoặc xử lý signal này |

Docker image có thể khai báo stop signal:

~~~dockerfile
STOPSIGNAL SIGTERM
ENTRYPOINT ["/app/server"]
~~~

STOPSIGNAL đặt signal mặc định mà runtime dùng khi dừng container từ image này. Có thể ghi đè khi tạo container bằng tùy chọn --stop-signal:

~~~bash
docker run -d \
  --name api \
  --stop-signal SIGQUIT \
  my-api:1.0
~~~

Chỉ chọn SIGQUIT hoặc signal khác nếu ứng dụng thực sự được thiết kế để xử lý signal đó như yêu cầu graceful shutdown. Không giả định mọi server đều hiểu SIGQUIT giống nhau.

Ứng dụng phải xử lý đúng signal đã cấu hình. Nếu image khai báo STOPSIGNAL SIGQUIT nhưng ứng dụng không có handler tương ứng, container có thể kết thúc ngay hoặc không thực hiện cleanup mong muốn.

## 4. Vai trò của PID 1 trong container

Trong container, tiến trình chính thường có PID 1 trong PID namespace của container. Runtime gửi stop signal tới tiến trình này.

PID 1 có một số đặc điểm quan trọng:

- Phải nhận và xử lý signal phù hợp với vai trò của nó.
- Cần quản lý tiến trình con và thu hồi tiến trình con đã kết thúc (reaping zombie).
- Nếu PID 1 là shell wrapper, shell phải chuyển tiếp signal tới ứng dụng.
- Nếu ứng dụng chạy nền rồi shell kết thúc, container có thể kết thúc dù workload chưa hoàn tất.

### Dùng exec form trong Dockerfile

Exec form giúp ứng dụng trở thành tiến trình được chạy trực tiếp:

~~~dockerfile
ENTRYPOINT ["/app/server"]
~~~

Với CMD:

~~~dockerfile
CMD ["/app/server", "--port", "8080"]
~~~

Shell form thường chạy qua shell, ví dụ:

~~~dockerfile
CMD /app/server --port 8080
~~~

Trong trường hợp này, shell có thể là tiến trình nhận signal trước. Nếu shell không chuyển tiếp signal đúng cách, ứng dụng có thể không nhận SIGTERM.

### Nếu cần shell script làm entrypoint

Script nên dùng exec để thay thế shell bằng tiến trình ứng dụng:

~~~sh
#!/bin/sh
set -e

prepare_runtime
load_runtime_configuration
exec /app/server
~~~

Lệnh exec thay thế process shell bằng ứng dụng, giúp ứng dụng nhận signal trực tiếp với vai trò tiến trình chính.

Nếu script cần quản lý nhiều process con, cân nhắc dùng init process chuyên dụng thay vì tự viết một supervisor không đầy đủ.

## 5. Dùng init process để quản lý process con

Một container có thể chạy ứng dụng tạo ra nhiều process con. Khi process con kết thúc, PID 1 phải thu hồi trạng thái của chúng để tránh zombie process tích tụ.

Docker hỗ trợ tùy chọn --init:

~~~bash
docker run -d \
  --init \
  --name worker \
  my-worker:1.0
~~~

Docker khởi chạy một init process nhỏ làm PID 1 để thực hiện một số nhiệm vụ như chuyển tiếp signal và reaping process con. Hành vi chi tiết phụ thuộc init implementation được Docker đóng gói.

Với Compose:

~~~yaml
services:
  worker:
    image: my-worker:1.0
    init: true
~~~

Init process hữu ích khi ứng dụng sinh nhiều process con hoặc không tự quản lý việc reaping. Tuy nhiên, nó không thay thế handler graceful shutdown bên trong ứng dụng. Ứng dụng vẫn cần dừng nhận việc mới và hoàn tất công việc đang dở.

## 6. Thứ tự graceful shutdown của một service HTTP

Với API server, chỉ nhận SIGTERM rồi đóng socket ngay có thể làm request đang xử lý bị ngắt. Quy trình nên tách thành các giai đoạn:

1. Đánh dấu instance không sẵn sàng (readiness false).
2. Chờ load balancer hoặc service discovery ngừng gửi request mới.
3. Ngừng accept kết nối mới hoặc từ chối request mới.
4. Cho request đang xử lý hoàn tất trong thời gian cho phép.
5. Đóng keep-alive connection và xử lý streaming/WebSocket theo chính sách.
6. Đóng dependency và flush telemetry.
7. Thoát trước stop deadline.

### Readiness và healthcheck

Readiness cho biết instance có nên nhận traffic mới hay không. Liveness thường cho biết process có còn hoạt động hay không. Hai khái niệm này không nên dùng thay thế nhau.

Docker healthcheck chỉ cập nhật trạng thái health của container. Docker Engine độc lập không tự động loại container unhealthy khỏi load balancer hoặc tự restart container chỉ vì healthcheck thất bại. Cần có proxy, service discovery, orchestrator hoặc automation tích hợp với trạng thái đó.

Khi shutdown bắt đầu, ứng dụng có thể:

- Đặt readiness endpoint trả trạng thái không sẵn sàng.
- Dừng đăng ký endpoint mới trong service discovery.
- Đóng listener sau khoảng chờ ngắn để hệ thống định tuyến cập nhật.
- Dùng deadline chung cho toàn bộ quá trình drain.

Không chờ quá lâu cho propagation của load balancer nếu stop timeout không đủ. Thời gian drain phải được thiết kế cùng hệ thống định tuyến.

## 7. Xử lý request đang dở

Một request đang dở có thể:

- Hoàn tất nhanh trong vài mili giây.
- Chờ database hoặc dịch vụ bên ngoài.
- Upload/download dữ liệu lớn.
- Duy trì kết nối streaming.
- Giữ transaction hoặc lock.

Ứng dụng nên có request deadline riêng. Khi shutdown bắt đầu, chỉ chờ các request còn lại trong một khoảng thời gian hữu hạn.

Ví dụ chính sách:

| Loại request | Cách xử lý |
|---|---|
| Request ngắn | Cho hoàn tất trong drain window |
| Request dài có deadline | Chờ tới deadline; hủy có kiểm soát nếu quá hạn |
| Upload đang nhận dữ liệu | Ngừng nhận upload mới; request hiện tại hoàn tất hoặc trả lỗi theo giao thức |
| Streaming | Gửi tín hiệu kết thúc nếu giao thức hỗ trợ; đóng kết nối trước hard deadline |
| WebSocket | Từ chối kết nối mới và gửi close frame cho kết nối hiện tại nếu có thể |
| Request giữ transaction | Hoàn tất commit/rollback trước khi đóng connection |

Không nên chấp nhận request mới chỉ vì listener vẫn mở trong lúc shutdown. Một request mới được nhận ngay trước khi SIGKILL có thể không có đủ thời gian hoàn tất.

### Mã minh họa với Go net/http

Go cung cấp phương thức Shutdown để ngừng nhận kết nối mới và chờ các request đang hoạt động kết thúc trong context deadline:

~~~go
ctx, stop := signal.NotifyContext(
    context.Background(),
    syscall.SIGTERM,
    syscall.SIGINT,
)
defer stop()

server := &http.Server{Addr: ":8080", Handler: handler}

go func() {
    if err := server.ListenAndServe(); err != nil &&
        err != http.ErrServerClosed {
        log.Printf("http server error: %v", err)
    }
}()

<-ctx.Done()

shutdownCtx, cancel := context.WithTimeout(
    context.Background(),
    25*time.Second,
)
defer cancel()

if err := server.Shutdown(shutdownCtx); err != nil {
    log.Printf("graceful shutdown deadline reached: %v", err)
    _ = server.Close()
}
~~~

Đoạn mã minh họa cần các import tương ứng và xử lý lỗi khởi động trong ứng dụng thật. Thời hạn 25 giây chỉ là ví dụ; phải nhỏ hơn stop timeout của container và chừa thời gian cho cleanup cuối.

Shutdown của HTTP server không tự động quản lý mọi background goroutine, queue consumer hoặc tác vụ ngoài request handler. Những thành phần đó cần cơ chế dừng riêng.

## 8. Xử lý transaction và dữ liệu đang ghi

Nếu request đang thực hiện transaction database, shutdown không nên đóng connection pool trước khi transaction được commit hoặc rollback.

Một trình tự an toàn:

1. Ngừng nhận transaction mới.
2. Cho transaction đang chạy hoàn tất trong deadline.
3. Nếu deadline hết, yêu cầu cancellation và rollback theo cơ chế database/client.
4. Đóng connection pool sau khi transaction đã kết thúc hoặc bị hủy.
5. Flush trạng thái ứng dụng cần thiết.

Không được giả định process bị SIGKILL sẽ chạy finally block, defer hoặc cleanup handler. SIGKILL không thể bị bắt. Dữ liệu quan trọng phải được ghi bền vững theo từng bước nghiệp vụ, dùng transaction và cơ chế phục hồi phù hợp.

Với thao tác ghi file:

- Ghi vào file tạm rồi rename nguyên tử khi phù hợp.
- Flush/fsync khi yêu cầu độ bền dữ liệu cần thiết.
- Không chỉ giữ trạng thái quan trọng trong memory tới cuối job.
- Dùng checkpoint để có thể tiếp tục sau khi process bị kill.

## 9. Xử lý queue consumer và job đang dở

Worker xử lý message hoặc job cần một quy trình riêng:

1. Dừng polling hoặc nhận message mới.
2. Giữ quyền xử lý (lease/visibility timeout) cho job hiện tại trong thời gian hoàn tất.
3. Hoàn tất công việc và ghi kết quả bền vững.
4. Chỉ ack message sau khi kết quả đã được commit theo semantics của hệ thống.
5. Nếu không thể hoàn tất trước deadline, checkpoint hoặc để message được retry/requeue.
6. Đóng consumer và connection tới broker.

Không ack message trước khi kết quả nghiệp vụ được ghi bền vững nếu hệ thống yêu cầu xử lý at-least-once. Nếu process bị kill sau ack nhưng trước khi commit, message có thể mất khỏi hàng đợi mà kết quả chưa tồn tại.

Với at-least-once delivery, retry có thể khiến một job được xử lý nhiều lần. Handler nên idempotent hoặc dùng idempotency key/unique constraint để tránh tạo tác dụng phụ lặp.

### Ví dụ shutdown worker

~~~text
on SIGTERM:
    stop_fetching_new_messages()
    set_worker_state("draining")
    wait_until(active_jobs == 0, deadline)

    if active_jobs remain:
        checkpoint_supported_jobs()
        cancel_or_release_remaining_leases()

    close_broker_consumer()
    flush_metrics_and_logs()
    exit
~~~

Đây là pseudocode mô tả luồng. Cách release lease, nack hoặc requeue phụ thuộc message broker và semantics của hệ thống.

### Visibility timeout và lease

Nếu job kéo dài hơn visibility timeout, broker có thể giao lại message cho worker khác trong khi worker cũ vẫn chạy. Trong quá trình shutdown, cần:

- Gia hạn lease khi job còn hoạt động nếu broker hỗ trợ.
- Ngừng nhận job mới trước khi lease hết hạn.
- Dùng idempotency để xử lý trường hợp job được giao lại.
- Không giữ lease vô hạn khi process đã chết.
- Ghi trạng thái job bền vững để worker khác có thể tiếp tục.

## 10. Stop timeout là ngân sách thời gian

Stop timeout là thời gian tối đa runtime chờ container tự kết thúc sau khi gửi stop signal. Nó phải bao phủ các giai đoạn drain và cleanup.

Có thể chia ngân sách:

| Giai đoạn | Ví dụ thời gian |
|---|---:|
| Readiness/service discovery propagation | 3 giây |
| Ngừng nhận request/job mới | 2 giây |
| Drain request và job đang dở | 20 giây |
| Đóng database, broker và connection | 5 giây |
| Flush telemetry và cleanup cuối | 3 giây |
| Buffer an toàn | 5 giây |
| **Tổng stop timeout đề xuất** | **38 giây** |

Đây là ví dụ lập ngân sách, không phải giá trị mặc định. Thời gian thực tế phải dựa trên latency phân vị cao, thời gian xử lý job, thời gian propagation và khả năng của dependency.

Quy tắc quan trọng:

- Application drain deadline phải ngắn hơn stop timeout.
- Cần chừa thời gian cho cleanup sau khi request/job đã dừng.
- Không đặt stop timeout dài vô hạn để che ứng dụng treo.
- Stop timeout của orchestrator, Docker và automation phải tương thích.
- Deadline nội bộ cần có margin để tiến trình thoát trước hard kill.

Ví dụ nếu Docker chờ 45 giây, ứng dụng có thể dành tối đa 35 giây cho drain và 5 giây cho cleanup, còn lại là buffer.

## 11. Cấu hình stop timeout bằng Docker CLI

Khi chạy container, có thể cấu hình thời gian chờ mặc định khi stop bằng tùy chọn --stop-timeout:

~~~bash
docker run -d \
  --name api \
  --stop-timeout 45 \
  my-api:1.0
~~~

Khi dừng, có thể chỉ định timeout cho lệnh:

~~~bash
docker stop --time 45 api
~~~

Nếu muốn dùng stop signal riêng:

~~~bash
docker run -d \
  --name api \
  --stop-signal SIGTERM \
  --stop-timeout 45 \
  my-api:1.0
~~~

Các tùy chọn này không làm ứng dụng tự động graceful shutdown. Ứng dụng vẫn phải có signal handler và logic drain.

## 12. Cấu hình stop timeout trong Docker Compose

Compose hỗ trợ stop_grace_period cho mỗi service:

~~~yaml
services:
  api:
    image: my-api:1.0
    stop_signal: SIGTERM
    stop_grace_period: 45s

  worker:
    image: my-worker:1.0
    stop_signal: SIGTERM
    stop_grace_period: 90s
~~~

Trong ví dụ, API có 45 giây để drain; worker có 90 giây do job nền có thể dài hơn. Các giá trị phải được kiểm chứng với thời gian xử lý thực tế và giới hạn của hệ thống triển khai.

Có thể dừng project với timeout cụ thể:

~~~bash
docker compose stop --timeout 45
~~~

Hoặc dừng và xóa container/network:

~~~bash
docker compose down --timeout 45
~~~

Không thêm tùy chọn xóa volume nếu không có chủ đích. Graceful shutdown không yêu cầu xóa dữ liệu volume.

## 13. Phối hợp với Kubernetes và orchestrator

Trong môi trường orchestrator, quá trình terminate có thể gồm nhiều bước ngoài việc gửi signal:

- Workload được đánh dấu đang terminate.
- Endpoint/service routing được cập nhật để ngừng gửi traffic mới.
- Lifecycle hook như preStop có thể chạy.
- Runtime gửi stop signal tới container.
- Hệ thống chờ termination grace period.
- Khi hết thời gian, tiến trình còn lại bị kết thúc cưỡng bức.

Trong Kubernetes, terminationGracePeriodSeconds đặt ngân sách thời gian kết thúc Pod. Hook preStop, nếu được cấu hình, chạy trong khoảng grace period này và tiêu thụ một phần ngân sách. Sau đó container nhận signal kết thúc theo hành vi runtime/image.

Ví dụ:

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: api
      image: example/api:1.0
      lifecycle:
        preStop:
          exec:
            command: ["/app/pre-stop"]
~~~

Đây là ví dụ Kubernetes để minh họa cách orchestrator bổ sung lifecycle hook. Bài học vẫn tập trung vào container runtime; cấu hình thực tế phải tuân theo nền tảng điều phối đang dùng.

Không giả định endpoint removal hoàn tất ngay khi bắt đầu terminate. Cần kiểm thử thời gian cập nhật routing, readiness và preStop trên nền tảng thực tế.

### Tránh cộng nhầm timeout

Nếu preStop chạy 15 giây và ứng dụng cần 30 giây để drain, termination grace period phải lớn hơn tổng thời gian đó cùng cleanup buffer. Không đặt grace period 30 giây rồi kỳ vọng preStop 15 giây và drain 30 giây đều có đủ thời gian.

## 14. Graceful shutdown trong rolling deployment

Khi thay phiên bản ứng dụng, hệ thống thường tạo instance mới rồi dừng instance cũ theo từng đợt. Mục tiêu là duy trì capacity và tránh ngắt request.

Một rolling replacement an toàn:

1. Khởi chạy instance mới.
2. Chờ instance mới healthy và ready.
3. Bắt đầu loại instance cũ khỏi traffic.
4. Gửi stop signal tới instance cũ.
5. Drain request và job đang dở.
6. Xác minh instance cũ đã thoát.
7. Tiếp tục với replica tiếp theo.

Nếu dừng instance cũ trước khi instance mới sẵn sàng, service có thể thiếu capacity hoặc mất khả năng phục vụ.

Với worker queue, cần đảm bảo số consumer còn lại đủ xử lý tải trong lúc một worker drain. Có thể giảm concurrency hoặc tạm dừng phân phối job mới tới worker sắp dừng.

## 15. Thiết kế deadline cho request và job

Stop timeout là deadline ngoài cùng. Mỗi request/job cần deadline nội bộ nhỏ hơn deadline đó.

Ví dụ:

| Deadline | Giá trị minh họa |
|---|---:|
| Docker stop timeout | 45 giây |
| Application shutdown deadline | 38 giây |
| Request drain deadline | 25 giây |
| Database cleanup | 5 giây |
| Telemetry flush | 3 giây |
| Buffer | 7 giây |

Deadline phải truyền tới dependency nếu có thể. Nếu handler chờ database vô hạn, server không thể đảm bảo shutdown đúng hạn.

### Hủy request có kiểm soát

Khi deadline sắp hết:

- Hủy context hoặc cancellation token của request.
- Dừng retry mới.
- Rollback transaction chưa commit.
- Đóng stream hoặc trả lỗi phù hợp nếu giao thức cho phép.
- Ghi log request bị hủy với request ID đã được làm sạch.

Không để một request đơn lẻ giữ toàn bộ container tới khi bị SIGKILL. Cần có request timeout và giới hạn thời gian xử lý ngay cả khi không có shutdown.

## 16. Tài nguyên và tác vụ cần đóng trước khi thoát

Danh sách cleanup phụ thuộc ứng dụng, nhưng thường gồm:

- HTTP listener và connection.
- Database connection pool.
- Message broker consumer và producer.
- File handle và temporary file.
- Background worker và scheduler.
- Distributed lock hoặc lease.
- Telemetry exporter, log buffer và trace processor.
- Cache hoặc trạng thái cần flush.
- Socket tới dependency.

Thứ tự đóng rất quan trọng. Ví dụ, không đóng database pool khi request còn cần commit transaction. Không dừng telemetry exporter trước khi ứng dụng ghi xong log cuối.

Một thứ tự phổ biến:

1. Ngừng nhận công việc mới.
2. Chờ request/job đang chạy.
3. Hoàn tất transaction và lưu trạng thái.
4. Dừng background worker.
5. Đóng dependency client và connection pool.
6. Flush telemetry.
7. Thoát process.

## 17. Xử lý khi deadline hết

Không phải mọi công việc đều có thể hoàn tất trước stop timeout. Ứng dụng cần định nghĩa hành vi cho phần việc còn lại:

- Request ngắn: hủy và trả lỗi hoặc để client retry.
- Transaction: rollback nếu chưa commit.
- Job có checkpoint: lưu checkpoint và cho worker khác tiếp tục.
- Message chưa ack: để broker giao lại theo semantics.
- Job không thể retry an toàn: ghi trạng thái cần can thiệp hoặc chuyển sang dead-letter queue theo chính sách.
- File đang ghi: dùng cơ chế ghi tạm và publish nguyên tử nếu phù hợp.

Không đánh dấu job hoàn tất trước khi kết quả đã được lưu bền vững. Không xóa message hoặc release lock trước khi trạng thái xử lý đã nhất quán.

Nếu ứng dụng không kịp hoàn tất, nó nên thoát theo deadline nội bộ và để cơ chế phục hồi tiếp tục xử lý. Runtime cuối cùng có thể gửi SIGKILL; vì vậy, thiết kế phải giả định cleanup handler có thể không chạy.

## 18. Đo thời gian shutdown

Để chọn timeout, cần đo:

- Thời gian từ khi nhận SIGTERM tới khi readiness chuyển false.
- Thời gian load balancer ngừng gửi traffic.
- Thời gian request đang dở hoàn tất.
- Thời gian job đang dở hoàn tất hoặc checkpoint.
- Thời gian đóng dependency.
- Thời gian flush log/metric/trace.
- Tỷ lệ shutdown vượt deadline.

Ghi nhận histogram hoặc metric:

| Metric | Mục đích |
|---|---|
| shutdown_duration_seconds | Tổng thời gian từ signal tới exit |
| shutdown_inflight_requests | Số request đang xử lý khi shutdown bắt đầu |
| shutdown_inflight_jobs | Số job đang chạy |
| shutdown_forced_cancellations_total | Số request/job bị hủy do deadline |
| shutdown_timeout_total | Số lần không hoàn tất trước stop timeout |
| shutdown_cleanup_errors_total | Số lỗi khi đóng dependency hoặc flush |

Metric phải tránh chứa payload, token hoặc dữ liệu cá nhân. Dùng nhãn có cardinality kiểm soát, chẳng hạn service và kết quả, không gắn request ID làm label.

## 19. Kiểm thử graceful shutdown

Không chỉ kiểm tra container có thoát hay không. Cần xác minh request và job đang dở được xử lý đúng.

### Kiểm thử HTTP request đang chạy

1. Tạo endpoint thử nghiệm xử lý trong vài giây.
2. Gửi request và chờ server bắt đầu xử lý.
3. Gửi docker stop với timeout đủ lớn.
4. Quan sát server ngừng nhận request mới.
5. Xác minh request hiện tại hoàn tất hoặc được hủy theo chính sách.
6. Xác minh process thoát trước deadline.
7. Kiểm tra log không có transaction bị bỏ dở hoặc cleanup error.

### Kiểm thử job nền

1. Đưa một job có thời gian xử lý dài vào queue.
2. Chờ worker nhận job.
3. Gửi SIGTERM hoặc docker stop.
4. Xác minh worker không nhận job mới.
5. Kiểm tra job hiện tại hoàn tất hoặc checkpoint/requeue đúng semantics.
6. Khởi động worker mới và xác minh job không mất.
7. Kiểm tra idempotency nếu job được giao lại.

### Kiểm thử timeout hết hạn

Chạy một request/job cố ý kéo dài hơn grace period trong môi trường thử nghiệm. Xác minh:

- Runtime gửi SIGKILL sau timeout.
- Ứng dụng không giả vờ ghi nhận công việc chưa hoàn tất là thành công.
- Job có thể được retry hoặc khôi phục.
- Không có dữ liệu bền vững bị hỏng.

Đây là bài kiểm thử quan trọng vì graceful shutdown phải an toàn cả khi không thể hoàn tất mọi công việc.

## 20. Ví dụ Docker Compose cho API và worker

Một cấu hình minh họa:

~~~yaml
services:
  api:
    image: example/api:1.4.2
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 45s
    restart: unless-stopped

  worker:
    image: example/worker:1.4.2
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 90s
    restart: unless-stopped
~~~

API có 45 giây để ngừng nhận traffic, drain request và cleanup. Worker có 90 giây để ngừng nhận message và xử lý job hiện tại. Hai giá trị là ví dụ và cần được đo theo workload.

Trong ứng dụng:

- API readiness chuyển false ngay khi bắt đầu shutdown.
- API ngừng accept request mới và drain request hiện tại.
- Worker dừng polling, xử lý job đang dở và ack sau khi commit.
- Cả hai đóng connection pool và flush telemetry.

Compose chỉ cấu hình hành vi runtime. Logic drain phải nằm trong ứng dụng hoặc init/supervisor được thiết kế phù hợp.

## 21. Chẩn đoán shutdown không graceful

Các dấu hiệu thường gặp:

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Container thoát gần như ngay sau stop | Ứng dụng không bắt signal hoặc signal mặc định kết thúc process | Stop signal, handler và log |
| Container luôn chờ tới timeout rồi bị kill | Request/job không drain hoặc cleanup bị treo | Shutdown duration, inflight work, dependency |
| Exit code 137 sau deploy | Timeout hết và runtime gửi SIGKILL, hoặc nguồn SIGKILL khác | OOMKilled, stop event, kernel log, deploy timeline |
| Request đang chạy bị reset | Listener đóng ngay hoặc process bị kill trước khi drain | Request lifecycle và proxy behavior |
| Message bị xử lý lặp | Worker chết trước ack hoặc job không idempotent | Queue visibility, ack timing và job state |
| Zombie process tăng | PID 1 không reaping process con | Process tree và init configuration |
| Log cuối bị mất | Buffer chưa flush trước khi exit | Logger flush/close và telemetry timeout |

### Kiểm tra container

~~~bash
docker inspect --format 'state={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}' CONTAINER
docker logs --since 10m --timestamps CONTAINER
docker events --since 10m --filter container=CONTAINER
~~~

Đối chiếu timestamp giữa signal, log shutdown bắt đầu, request/job drain, cleanup và container exit. Nếu chỉ có exit code mà không có log, cần kiểm tra logging driver và việc flush buffer.

## 22. Những lỗi thiết kế thường gặp

**Dùng shell form mà không chuyển tiếp signal.** Ứng dụng không nhận SIGTERM hoặc nhận quá muộn. Dùng exec form hoặc exec trong wrapper.

**Đặt timeout quá ngắn.** Request hợp lệ bị cắt trước khi hoàn tất. Đo thời gian drain và đặt timeout có margin.

**Đặt timeout quá dài để che ứng dụng treo.** Rollout bị chậm và node khó giải phóng. Dùng deadline hữu hạn trong ứng dụng và timeout ngoài phù hợp.

**Chỉ đóng listener mà không drain request.** Kết nối đang xử lý có thể bị đóng đột ngột. Cần theo dõi inflight requests và chờ trong deadline.

**Không dừng queue polling.** Worker tiếp tục nhận job trong khi đang shutdown, làm tăng số việc không thể hoàn tất.

**Ack message trước khi commit kết quả.** Nếu process bị kill sau ack, job có thể mất. Commit bền vững trước khi ack theo semantics của broker.

**Cleanup mọi thứ cùng lúc.** Đóng database pool trước khi request hoàn tất có thể gây lỗi transaction. Thiết kế thứ tự đóng theo dependency.

**Giả định SIGKILL chạy cleanup handler.** SIGKILL không thể bắt. Trạng thái quan trọng phải được lưu bền vững trong quá trình xử lý.

**Coi healthcheck là readiness tự động.** Docker health status không tự loại endpoint khỏi load balancer. Cần tích hợp routing hoặc orchestrator.

**Không kiểm thử trường hợp timeout hết hạn.** Hệ thống có thể mất job hoặc dữ liệu khi graceful path thất bại. Phải kiểm thử forced termination.

## 23. Thực hành tổng hợp: dừng API trong lúc có request đang chạy

Giả sử API xử lý request thanh toán và một số request có thể kéo dài 10 đến 20 giây. Khi deploy, container cũ phải dừng mà không làm mất transaction.

### Bước 1: Xác định deadline

Chọn stop timeout 45 giây. Dành tối đa 5 giây cho routing propagation, 25 giây cho request drain, 8 giây cho cleanup và 7 giây buffer.

### Bước 2: Cấu hình Compose

~~~yaml
services:
  api:
    image: example/payment-api:2.1
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 45s
    restart: unless-stopped
~~~

### Bước 3: Triển khai signal handler

Khi nhận SIGTERM:

- Đặt readiness false.
- Dừng nhận request mới.
- Chờ request đang xử lý tới deadline nội bộ.
- Commit hoặc rollback transaction theo kết quả nghiệp vụ.
- Đóng database pool.
- Flush log và metric.
- Thoát trước khi hết 45 giây.

### Bước 4: Chạy request thử nghiệm

Gửi request mô phỏng xử lý 15 giây, chờ request bắt đầu rồi thực hiện:

~~~bash
docker compose stop --timeout 45 api
~~~

### Bước 5: Kiểm tra kết quả

Xác minh:

- Request đã nhận được hoàn tất với kết quả hợp lệ.
- Không có transaction ở trạng thái không nhất quán.
- Readiness đã chuyển false trước khi ngừng nhận traffic.
- Container thoát trước stop timeout.
- Exit code không cho thấy forced kill ngoài dự kiến.
- Log ghi nhận đầy đủ các giai đoạn shutdown.

### Bước 6: Thử request vượt deadline

Tạo một request thử nghiệm kéo dài hơn deadline. Xác minh ứng dụng hủy request theo chính sách, transaction được rollback nếu chưa commit và container vẫn thoát trong stop timeout.

Không dùng dữ liệu thanh toán thật trong bài lab. Dùng môi trường thử nghiệm và transaction giả lập.

## 24. Thực hành tổng hợp: dừng worker khi job đang dở

Giả sử worker xử lý message có thể kéo dài 60 giây. Worker được cấp stop grace period 90 giây.

### Bước 1: Cấu hình service

~~~yaml
services:
  worker:
    image: example/order-worker:2.1
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 90s
    restart: unless-stopped
~~~

### Bước 2: Xây dựng shutdown handler

- Ngừng polling message mới ngay khi nhận signal.
- Tiếp tục xử lý job hiện tại trong giới hạn.
- Gia hạn lease nếu cần và broker hỗ trợ.
- Lưu kết quả bền vững rồi mới ack.
- Nếu deadline sắp hết, checkpoint hoặc release/requeue job theo semantics.
- Đóng consumer và connection.

### Bước 3: Kiểm thử

Khởi chạy job giả lập 60 giây, gửi docker stop sau khi worker nhận job. Xác minh job hoàn tất và chỉ được ack sau khi commit.

### Bước 4: Kiểm thử worker bị kill

Dùng docker kill trong môi trường lab để mô phỏng forced termination. Xác minh message được giao lại hoặc phục hồi từ checkpoint, và việc chạy lại không tạo tác dụng phụ trùng lặp.

## 25. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Docker stop gửi signal nào theo mặc định và điều gì xảy ra khi hết timeout?
2. Phân biệt docker stop với docker kill.
3. Vì sao shell form trong Dockerfile có thể làm ứng dụng không nhận SIGTERM?
4. Khi nào nên dùng init: true hoặc docker run --init?
5. Vì sao readiness cần chuyển false trước khi drain request?
6. Docker healthcheck unhealthy có tự động loại container khỏi load balancer không?
7. Một request đang giữ database transaction khi nhận SIGTERM. Nên đóng connection pool ở thời điểm nào?
8. Vì sao worker nên dừng polling trước khi hoàn tất job đang dở?
9. Với at-least-once delivery, cần làm gì để job retry không gây tác dụng phụ lặp?
10. Cách tính stop timeout khi có routing propagation, request drain và cleanup?
11. Vì sao preStop hook tiêu thụ một phần termination grace period trong Kubernetes?
12. Exit code 137 sau docker stop có đủ chứng minh OOM không?
13. Cần kiểm thử những gì khi request/job vượt quá graceful shutdown deadline?
14. Vì sao không được dựa vào cleanup handler để bảo toàn dữ liệu khi process có thể nhận SIGKILL?

## 26. Ghi nhớ

- Graceful shutdown là quy trình ngừng nhận việc mới, drain công việc đang dở, cleanup và thoát trong deadline hữu hạn.
- Docker stop gửi stop signal, thường là SIGTERM, rồi chờ timeout trước khi gửi SIGKILL.
- STOPSIGNAL và --stop-signal xác định signal dừng; ứng dụng phải có handler phù hợp.
- PID 1 phải nhận signal đúng cách; dùng exec form hoặc exec trong entrypoint để chuyển quyền điều khiển cho ứng dụng.
- Init process hỗ trợ chuyển tiếp signal và reaping process con, nhưng không thay thế logic drain.
- API cần readiness false, ngừng accept request mới và chờ inflight request trong giới hạn.
- Worker cần dừng polling, hoàn tất/checkpoint job và ack sau khi kết quả được lưu bền vững.
- Stop timeout phải lớn hơn tổng thời gian routing, drain và cleanup, đồng thời có buffer.
- Compose dùng stop_grace_period và stop_signal; orchestrator có thể thêm lifecycle hook và grace period riêng.
- SIGKILL không thể bắt hoặc xử lý; trạng thái quan trọng phải được lưu bền vững trong quá trình thực hiện.
- Kiểm thử cả graceful path và forced termination để bảo đảm request, transaction và job có thể phục hồi an toàn.

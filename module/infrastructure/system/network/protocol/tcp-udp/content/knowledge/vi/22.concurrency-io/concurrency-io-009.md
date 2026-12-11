# Dừng server có trật tự và hoàn tất dữ liệu đang xử lý

Một server mạng không chỉ cần khởi động đúng mà còn phải dừng đúng cách. Khi tiến trình bị tắt trong lúc đang nhận request, xử lý nghiệp vụ hoặc gửi response, việc đóng socket ngay lập tức có thể làm mất dữ liệu đang nằm trong hàng đợi, cắt ngang response và khiến client không biết thao tác đã được thực hiện hay chưa. **Graceful shutdown** là quy trình ngừng nhận công việc mới, cho công việc đang chạy cơ hội hoàn tất, gửi hết dữ liệu cần thiết và giải phóng tài nguyên trong một khoảng thời gian có giới hạn.

TCP và UDP cần cách dừng khác nhau. TCP có kết nối và trạng thái theo từng peer; server có thể ngừng accept kết nối mới rồi drain các kết nối đã accept. UDP không có accept hay kết nối vận chuyển riêng cho từng client; server cần ngừng nhận datagram mới, quản lý các datagram đã đưa vào hàng đợi và hoàn tất hoặc hủy công việc đang xử lý theo chính sách ứng dụng.

Bài học này trình bày vòng đời shutdown, cách phối hợp listener, worker và queue, cách dùng FIN/half-close, xử lý datagram UDP đang chờ, deadline dừng, tín hiệu hệ điều hành và cách kiểm tra để tránh mất dữ liệu hoặc treo tiến trình.

## 1. Vì sao cần graceful shutdown?

Server thường phải dừng vì deploy phiên bản mới, thay đổi cấu hình, bảo trì, autoscaling, di chuyển node hoặc xử lý lỗi. Nếu tiến trình bị kết thúc đột ngột, có thể xảy ra:

- Client đang gửi request thì kết nối bị reset hoặc đóng giữa chừng.
- Server đã thực hiện nghiệp vụ nhưng response chưa gửi hết; client không biết kết quả.
- Worker đã lấy một datagram khỏi socket nhưng chưa xử lý xong.
- Hàng đợi nội bộ còn công việc chưa được thực thi.
- Log, metric hoặc dữ liệu đang buffer chưa được flush.
- Connection pool, file descriptor, timer và thread chưa được giải phóng đúng cách.

Graceful shutdown đặt ra một khoảng thời gian để server hoàn tất những việc có thể hoàn tất. Quy trình vẫn cần một giới hạn cứng: nếu một request bị treo hoặc peer không phản hồi, server không thể chờ vô hạn. Khi hết deadline, nó chuyển sang forced shutdown và ghi nhận những công việc chưa hoàn tất.

### Hai mục tiêu cần cân bằng

1. **Tính toàn vẹn:** không nhận thêm công việc mới sau khi bắt đầu dừng; hoàn tất response và công việc đang xử lý trong khả năng cho phép.
2. **Tính kết thúc:** tiến trình phải dừng trước deadline của hệ thống quản lý, kể cả khi có client hoặc worker không hợp tác.

Graceful không có nghĩa mọi request đều chắc chắn thành công. Nó là một giao thức dừng có kiểm soát, với kết quả rõ ràng cho công việc hoàn tất, bị hủy hoặc vượt thời hạn.

## 2. Vòng đời shutdown tổng quát

Một trình tự phổ biến gồm các giai đoạn:

1. **Bắt đầu dừng:** nhận tín hiệu hoặc lệnh quản trị; chuyển trạng thái server sang DRAINING.
2. **Ngừng nhận công việc mới:** loại server khỏi service discovery/load balancer và đóng listener hoặc dừng vòng nhận datagram.
3. **Chặn admission mới:** từ chối request mới tại tầng ứng dụng, kể cả khi kết nối TCP cũ vẫn còn mở.
4. **Drain công việc đang chạy:** đợi request, handler, worker và queue hoàn tất trong ngân sách thời gian.
5. **Flush và đóng giao tiếp:** gửi response còn lại, hoàn tất giao thức ứng dụng và đóng socket theo quy tắc.
6. **Giải phóng tài nguyên:** dừng timer, scheduler, thread pool, client pool, log và các tài nguyên phụ thuộc.
7. **Kết thúc tiến trình:** nếu deadline hết hạn, hủy phần còn lại theo chính sách và ghi rõ số công việc chưa hoàn tất.

~~~text
                 RUNNING
                    |
             nhận lệnh shutdown
                    |
                    v
                 DRAINING
                    |
       +------------+-------------+
       |                          |
  ngừng nhận mới              gỡ readiness
       |                          |
       +------------+-------------+
                    |
                    v
          chờ request / worker / queue
                    |
          +---------+---------+
          |                   |
       hoàn tất            hết deadline
          |                   |
          v                   v
      FLUSH/CLOSE        FORCE STOP
          |                   |
          +---------+---------+
                    |
                    v
                 STOPPED
~~~

Các giai đoạn có thể chạy song song nếu có đồng bộ phù hợp. Ví dụ, gỡ readiness khỏi load balancer có thể diễn ra đồng thời với việc đóng listener cục bộ. Tuy nhiên, phải có một điểm chuyển trạng thái rõ ràng để request mới không lọt vào sau khi server đã bắt đầu drain.

## 3. Phân biệt readiness và liveness

Trong môi trường có orchestrator hoặc load balancer, readiness và liveness thường có vai trò khác nhau:

- **Readiness:** server có sẵn sàng nhận request mới hay không.
- **Liveness:** tiến trình có còn sống và có khả năng tiếp tục chạy hay không.

Khi bắt đầu graceful shutdown, server thường chuyển readiness sang false trước để hệ thống điều phối ngừng gửi request mới. Liveness có thể vẫn true trong lúc server drain, vì tiến trình vẫn hoạt động và đang hoàn tất request hiện tại.

Nếu liveness chuyển false quá sớm, orchestrator có thể restart hoặc kill tiến trình trước khi drain xong. Nếu readiness vẫn true quá lâu, load balancer tiếp tục gửi request mới trong khi server đang đóng listener hoặc giải phóng worker.

### Tránh race khi gỡ khỏi load balancer

Thay đổi readiness không có hiệu lực tức thời ở mọi nơi. Health checker, service discovery và load balancer có thể cần một khoảng thời gian để cập nhật. Vì vậy, server nên:

1. Đánh dấu readiness false.
2. Cho hệ thống điều phối một khoảng propagation/drain phù hợp nếu kiến trúc yêu cầu.
3. Ngừng nhận kết nối hoặc request mới tại server.
4. Vẫn xử lý đúng những request đã được gửi đến trước khi thay đổi có hiệu lực.

Khoảng chờ này phải nằm trong tổng shutdown budget. Không nên ngủ một khoảng cố định dài mà không quan sát trạng thái hoặc deadline.

## 4. Dừng TCP server: ngừng accept, giữ kết nối hiện có

TCP server thường có một listening socket và nhiều accepted socket:

~~~text
Client A ---- TCP connection A ----+
                                   |
Client B ---- TCP connection B ----+---- Server
                                   |       |
Client C ---- TCP connection C ----+   Listening socket
                                           |
                                      accept loop
~~~

Listening socket nhận yêu cầu kết nối mới. Mỗi lần accept tạo một socket riêng để trao đổi dữ liệu với client. Khi shutdown:

- Đóng hoặc hủy listening socket để không nhận kết nối mới.
- Dừng accept loop và không tạo handler mới.
- Giữ các accepted socket còn hợp lệ để request đang chạy có thể hoàn tất.
- Sau khi drain xong, đóng accepted socket theo giao thức.

Đóng listener không tự động đóng tất cả accepted socket đã tạo. Đây là điểm quan trọng để tránh làm gián đoạn toàn bộ client hiện tại chỉ vì server ngừng nhận kết nối mới.

### Listener và admission gate

Có thể xảy ra race giữa accept loop và tín hiệu shutdown: một kết nối vừa được accept đúng lúc server chuyển sang DRAINING. Vì vậy, không chỉ dựa vào việc đóng listener. Handler hoặc lớp điều phối cần kiểm tra trạng thái admission trước khi bắt đầu request mới.

Một mô hình đơn giản:

~~~text
on_accepted_connection(connection):
    if server_state != RUNNING:
        reject_or_close(connection)
        return

    register_active_connection(connection)
    start_connection_handler(connection)
~~~

Trong triển khai đa luồng, việc kiểm tra trạng thái và đăng ký connection phải đồng bộ với thao tác chuyển sang DRAINING. Nếu kiểm tra state rồi mới đăng ký mà không có khóa hoặc cơ chế atomic, shutdown có thể thấy active count bằng 0 và kết thúc trong khi một handler mới vừa được tạo.

Một cách an toàn là dùng admission gate: thao tác “kiểm tra còn nhận mới và tăng active count” phải nguyên tử với thao tác “đóng gate”. Sau khi gate đóng, không handler mới nào được tính là accepted work.

## 5. Drain request đang chạy trên TCP

Một TCP connection có thể tồn tại lâu và mang nhiều request. Với HTTP/1.1, một connection có thể được tái sử dụng cho nhiều request tuần tự; HTTP/2 có nhiều stream đồng thời trên một connection. Đóng connection ngay khi shutdown bắt đầu có thể làm gián đoạn nhiều request đang chạy.

Server cần biết đơn vị công việc đang drain là gì:

- Request đang xử lý.
- Stream đang hoạt động.
- Connection đang có request hoặc response.
- Tác vụ nền được tạo bởi request.

Đếm số connection không đủ nếu một connection có nhiều stream hoặc request. Với giao thức multiplexing, cần theo dõi số stream/request đang hoạt động và không nhận stream mới sau khi chuyển trạng thái.

### Ví dụ admission và active request counter

~~~text
begin_request():
    lock(admission)
    if state != RUNNING:
        unlock(admission)
        return REJECT

    active_requests += 1
    unlock(admission)
    return ACCEPT

finish_request():
    lock(admission)
    active_requests -= 1
    signal_if_zero(active_requests)
    unlock(admission)

begin_shutdown():
    lock(admission)
    state = DRAINING
    unlock(admission)
~~~

Đây là pseudocode mô tả nguyên tắc. Mã thực tế cần xử lý exception để finish_request luôn được gọi, ví dụ dùng finally/defer hoặc scope quản lý tài nguyên. Nếu handler bị hủy mà không giảm counter, server có thể chờ mãi dù request đã kết thúc.

### Request mới trên connection cũ

Khi server chuyển sang DRAINING, client có thể vẫn giữ TCP connection và gửi request tiếp theo. Server cần trả lời theo giao thức:

- Từ chối request mới bằng response phù hợp nếu giao thức hỗ trợ.
- Gửi tín hiệu “server đang shutdown” hoặc “retry elsewhere” nếu có định nghĩa.
- Với HTTP, có thể dùng response và header phù hợp để client không tái sử dụng connection.
- Sau khi response cuối cùng được gửi, đóng connection có trật tự.

Không nên âm thầm đọc request mới rồi bỏ nó, vì client có thể chờ response đến timeout.

## 6. FIN, half-close và đóng TCP có trật tự

TCP hỗ trợ đóng từng chiều độc lập. Khi một phía gửi FIN, nó báo rằng sẽ không gửi thêm byte ở chiều đó. Phía còn lại vẫn có thể gửi dữ liệu theo chiều ngược lại cho đến khi chiều đó cũng đóng.

~~~text
Server                                      Client
  |                                           |
  |----------- response bytes -------------->|
  |                                           |
  |---------------- FIN -------------------->|
  |                                           |
  |<--------------- ACK ---------------------|
  |                                           |
  |<----------- dữ liệu cuối (nếu có) --------|
  |<--------------- FIN ---------------------|
  |                                           |
  |---------------- ACK -------------------->|
  |                                           |
~~~

FIN không có nghĩa “xóa ngay mọi dữ liệu”. TCP giữ thứ tự byte; dữ liệu đã gửi trước FIN vẫn được xử lý theo sequence space. Ứng dụng cần hoàn tất việc ghi response và flush buffer tầng trên trước khi đóng chiều gửi.

Trong Java, Socket.shutdownOutput() có thể gửi EOF theo chiều gửi trong khi vẫn cho phép đọc dữ liệu từ peer. Trong các API POSIX, shutdown(fd, SHUT_WR) có vai trò tương tự. close() giải phóng socket và thường kết thúc cả hai chiều khi quá trình đóng hoàn tất; chi tiết thời điểm và xử lý dữ liệu còn lại phụ thuộc API và trạng thái socket.

### Thứ tự đóng gợi ý

1. Ngừng nhận request mới trên connection.
2. Hoàn tất request/response đang chạy.
3. Flush buffer ứng dụng, serializer và TLS nếu có.
4. Gửi FIN hoặc shutdown chiều gửi khi giao thức đã hoàn tất.
5. Nếu giao thức cần đọc dữ liệu cuối từ peer, tiếp tục đọc trong một khoảng giới hạn.
6. Đóng socket khi hoàn tất hoặc khi deadline kết thúc.

Không gọi shutdownOutput trước khi response cuối cùng được ghi xong. Nếu đóng output quá sớm, client có thể nhận EOF trước khi nhận đủ response.

### Lưu ý về TLS

Với TLS, đóng TCP socket không thay thế TLS close_notify. TLS có thông điệp đóng phiên riêng để báo dữ liệu ứng dụng đã kết thúc có trật tự. Thư viện TLS cần được yêu cầu đóng/flush theo API của nó trước khi đóng underlying TCP socket. Nếu chỉ đóng TCP đột ngột, peer có thể coi TLS stream bị truncate hoặc báo lỗi đọc.

## 7. Dừng UDP server: không có accept để drain

UDP không có listening connection và accepted socket theo từng client. Một socket UDP bind vào port có thể nhận datagram từ nhiều peer. Vì vậy, graceful shutdown UDP tập trung vào:

- Ngừng nhận datagram mới từ socket.
- Xác định datagram nào đã được nhận và đưa vào hàng đợi.
- Hoàn tất hoặc hủy các handler đang xử lý.
- Gửi response cho các request đã được chấp nhận nếu còn deadline.
- Dừng worker và đóng socket.

~~~text
Peer A ---- UDP datagram ----+
Peer B ---- UDP datagram ----+---- UDP socket
Peer C ---- UDP datagram ----+         |
                                      receive loop
                                          |
                                      work queue
                                          |
                                    worker pool
                                          |
                                      response
~~~

Vì không có trạng thái kết nối vận chuyển cho từng peer, server không thể đếm “kết nối UDP đang mở” theo cách TCP. Nếu ứng dụng có session UDP riêng, nó có thể theo dõi session ở tầng ứng dụng, nhưng đó là trạng thái do giao thức tự định nghĩa.

### Ngừng nhận và xử lý datagram đã xếp hàng

Khi shutdown bắt đầu, receive loop phải ngừng đưa datagram mới vào queue. Những datagram đã được nhận và queue đã nhận quyền sở hữu cần được xử lý theo chính sách:

- Hoàn tất các request đã được nhận nếu còn đủ thời gian.
- Bỏ các datagram telemetry đã cũ hoặc không còn giá trị.
- Từ chối/hủy công việc chưa bắt đầu nếu deadline không đủ.
- Ghi metric và log số datagram bị bỏ khi shutdown.

Đóng UDP socket có thể làm lời gọi receive đang block kết thúc bằng lỗi socket. Đây thường là cách đánh thức receive loop khi shutdown. Với NIO, có thể dùng Selector.wakeup() hoặc cơ chế cancellation tương ứng để event loop thoát có kiểm soát.

Không nên để worker tiếp tục lấy vô hạn công việc từ queue sau khi server đã chuyển sang DRAINING. Đóng admission trước, sau đó cho queue drain đến khi rỗng hoặc hết deadline.

### Response UDP có thể gửi sau khi nhận request

Nếu một datagram đã được nhận và handler đang tạo response, server có thể gửi response trước khi đóng socket. Tuy nhiên, UDP không bảo đảm response đến client. Nếu response quan trọng, giao thức ứng dụng cần ACK, request ID, retry và chống xử lý trùng. Graceful shutdown chỉ giúp server có cơ hội gửi datagram; nó không tạo ra bảo đảm giao hàng.

## 8. Hàng đợi và worker pool phải có quy tắc dừng

Nhiều server dùng queue giữa I/O loop và worker:

~~~text
Socket receive
      |
      v
Bounded work queue
      |
      +------> Worker 1
      +------> Worker 2
      +------> Worker 3
      |
      v
Response queue / socket send
~~~

Một shutdown đúng cần quyết định rõ:

1. Queue có nhận thêm công việc sau khi chuyển DRAINING không?
2. Công việc đã nằm trong queue có được hoàn tất không?
3. Worker đang xử lý có được chạy đến hết không?
4. Response đã tạo nhưng chưa gửi được giữ ở đâu?
5. Khi hết deadline, công việc chưa chạy bị bỏ, lưu bền vững hay chuyển sang hệ thống khác?

Queue nên có giới hạn dung lượng. Nếu queue không giới hạn, server có thể nhận quá nhiều request trước shutdown và không thể drain trong thời gian cho phép. Bounded queue giúp admission control và tạo giới hạn cho số công việc còn lại.

### Sentinel hoặc cancellation

Một số worker pool dùng sentinel item để báo worker dừng sau khi xử lý hết item trước sentinel. Cách này phù hợp khi queue được đóng và không có producer mới. Nếu nhiều producer vẫn có thể enqueue, sentinel không bảo đảm worker đã thấy hết công việc.

Một cách khác là cancellation token hoặc context dùng chung. Khi shutdown bắt đầu, worker không nhận công việc mới; công việc đang chạy có thể kiểm tra cancellation tại các điểm an toàn. Không phải mọi tác vụ đều có thể hủy ngay: một transaction đang commit hoặc thao tác ghi bền vững cần có quy tắc nhất quán riêng.

### Worker phải hoàn tất accounting

Nếu queue có bộ đếm unfinished tasks, mọi item được lấy ra phải được đánh dấu hoàn tất dù xử lý thành công hay thất bại. Nếu exception làm bỏ qua bước decrement, shutdown chờ queue rỗng có thể không bao giờ kết thúc.

Hãy dùng finally/defer hoặc API quản lý task để đảm bảo accounting được cập nhật. Ghi nhận kết quả task là completed, failed hoặc cancelled thay vì chỉ giảm bộ đếm mà không lưu trạng thái.

## 9. Shutdown deadline và hai giai đoạn dừng

Không nên chờ request vô hạn. Khi nhận shutdown signal, tạo một deadline tuyệt đối dựa trên monotonic clock:

~~~text
shutdown_deadline = monotonic_now() + grace_period
remaining = shutdown_deadline - monotonic_now()
~~~

Mọi bước drain đều dùng phần thời gian còn lại. Ví dụ, nếu tổng grace period là 30 giây và readiness propagation đã dùng 5 giây, chỉ còn 25 giây cho request và worker.

Một chiến lược phổ biến có hai giai đoạn:

**Graceful phase:** ngừng admission, drain request/queue, flush response và đóng kết nối trong thời gian cho phép.

**Forced phase:** khi deadline hết hạn, hủy tác vụ còn lại, đóng socket, dừng executor và kết thúc tiến trình. Ghi log/metric cho biết số request hoặc datagram chưa hoàn tất.

~~~text
shutdown()
    |
    v
close_admission()
    |
    v
stop_accepting_or_receiving()
    |
    v
wait_until_idle(deadline)
    |
    +---- idle before deadline ----> flush_and_close()
    |
    +---- deadline expires --------> cancel_remaining()
                                      close_resources()
    |
    v
exit
~~~

Grace period của ứng dụng phải ngắn hơn thời gian tối đa mà orchestrator hoặc process supervisor cho phép trước khi kill cưỡng bức. Nếu ứng dụng đặt grace period 60 giây nhưng orchestrator chỉ chờ 30 giây, phần 30 giây cuối sẽ không bao giờ được sử dụng.

### Nhiều tín hiệu shutdown

Ứng dụng nên xử lý tín hiệu lặp có quy tắc:

- Tín hiệu đầu tiên bắt đầu graceful shutdown.
- Tín hiệu tiếp theo có thể yêu cầu rút ngắn thời gian hoặc chuyển sang forced shutdown, tùy chính sách vận hành.
- Không khởi động nhiều luồng shutdown song song làm đóng tài nguyên hai lần.
- Hàm shutdown nên idempotent: gọi nhiều lần không làm trạng thái hoặc tài nguyên bị hỏng.

## 10. Ví dụ pseudocode cho server có TCP và UDP

Một tiến trình có thể phục vụ cả TCP và UDP. Hai đường I/O cần dừng riêng nhưng dùng chung deadline:

~~~text
begin_shutdown(grace_period):
    deadline = monotonic_now() + grace_period
    state = DRAINING
    readiness = false

    # TCP
    close_tcp_listener()
    stop_accept_loop()
    reject_new_requests_on_existing_connections()

    # UDP
    stop_udp_receive_loop()
    close_udp_admission()

    # Công việc đã được chấp nhận
    close_work_queue_for_new_items()
    while active_tasks > 0 or queue_not_empty():
        remaining = deadline - monotonic_now()
        if remaining <= 0:
            break
        wait_for_progress(min(remaining, short_interval))

    if active_tasks == 0 and queue_empty():
        flush_application_output()
        perform_protocol_close_for_tcp_connections()
        close_udp_socket()
        stop_workers()
        close_client_pools()
        state = STOPPED
        return

    cancel_remaining_tasks()
    close_all_tcp_connections()
    close_udp_socket()
    stop_workers_now()
    record_incomplete_work()
    state = STOPPED
~~~

Đây là cấu trúc minh họa. Trong mã thật, không đọc active_tasks và queue_not_empty mà không đồng bộ; không block event loop; không đóng socket đang được worker dùng mà chưa có quy tắc cancellation; và phải bảo đảm deadline được truyền đến các lời gọi I/O con.

## 11. Ví dụ Java: shutdown hook và ExecutorService

Java cho phép đăng ký shutdown hook để nhận cơ hội dừng tài nguyên khi JVM bắt đầu thoát bình thường:

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    server.beginDrain();
    server.closeListener();

    executor.shutdown();
    try {
        if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
            executor.shutdownNow();
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }

    server.closeRemainingConnections();
}));
~~~

Ví dụ chỉ minh họa cấu trúc. Trong ứng dụng thật:

- beginDrain phải đóng admission trước khi chờ worker.
- closeListener cần dừng accept loop và không tạo handler mới.
- ExecutorService.shutdown() ngừng nhận task mới nhưng cho task đã submit chạy tiếp.
- awaitTermination chờ trong giới hạn thời gian.
- shutdownNow() chỉ gửi interrupt cho task đang chạy và trả về task còn trong queue; nó không bảo đảm mọi task dừng ngay.
- closeRemainingConnections phải theo dõi socket đang hoạt động và đóng sau khi đã drain hoặc hết deadline.

Shutdown hook không chạy khi tiến trình bị kill cưỡng bức, máy mất điện hoặc runtime crash nghiêm trọng. Vì vậy, dữ liệu nghiệp vụ quan trọng phải có durability/transaction ở hệ thống lưu trữ, không dựa vào shutdown hook để bảo đảm ghi.

## 12. Ví dụ Go: signal và HTTP server

Trong Go, http.Server cung cấp Shutdown(ctx) để ngừng nhận kết nối mới và chờ các kết nối đang hoạt động xử lý xong trong thời hạn context. Ví dụ:

~~~go
srv := &http.Server{
    Addr:    ":8080",
    Handler: handler,
}

go func() {
    if err := srv.ListenAndServe(); err != nil &&
        err != http.ErrServerClosed {
        log.Printf("server error: %v", err)
    }
}()

sigCtx, stop := signal.NotifyContext(
    context.Background(),
    os.Interrupt,
    syscall.SIGTERM,
)
defer stop()

<-sigCtx.Done()

ctx, cancel := context.WithTimeout(
    context.Background(),
    25*time.Second,
)
defer cancel()

if err := srv.Shutdown(ctx); err != nil {
    log.Printf("graceful shutdown timed out: %v", err)
    _ = srv.Close()
}
~~~

Shutdown của HTTP server có semantics ở tầng HTTP và TCP: nó đóng listener, đóng idle connection và chờ active connection trở về idle. Nếu context hết hạn, ứng dụng có thể gọi Close để buộc đóng kết nối. Các handler đang chạy cũng nên quan sát request context để hủy công việc phụ thuộc khi phù hợp.

Nếu server dùng UDP socket riêng, cần tự quản lý receive loop, queue và worker. HTTP Server.Shutdown không dừng một UDP service độc lập trong cùng tiến trình.

## 13. Tín hiệu hệ điều hành và orchestrator

Trên Unix-like, SIGTERM thường được dùng để yêu cầu tiến trình kết thúc có trật tự. SIGINT thường đến từ thao tác dừng tương tác. SIGKILL không thể bị bắt hoặc xử lý; tiến trình không có cơ hội chạy cleanup.

Trên Windows, cơ chế dừng service hoặc console process khác Unix signal. Runtime/framework có thể chuyển SCM stop control hoặc console control event thành callback shutdown. Cần dùng API của nền tảng thay vì giả định SIGTERM có semantics giống nhau trên mọi hệ điều hành.

Trong Kubernetes hoặc hệ thống orchestrator tương tự, quy trình thường bao gồm:

- Pod/container được đánh dấu đang terminating.
- Hệ thống điều phối bắt đầu ngừng gửi traffic mới hoặc cập nhật endpoint.
- Có thể chạy preStop hook.
- Runtime gửi tín hiệu kết thúc, thường là SIGTERM trên Linux container.
- Tiến trình có một termination grace period trước khi bị kill cưỡng bức.

Ứng dụng cần tính cả thời gian preStop và thời gian propagation của endpoint vào ngân sách dừng. Đừng đợi đến khi nhận SIGTERM mới bắt đầu gỡ readiness nếu kiến trúc cần thời gian để load balancer cập nhật.

## 14. Các tình huống TCP/UDP cần xử lý riêng

| Tình huống | TCP server | UDP server |
|---|---|---|
| Ngừng nhận mới | Đóng listener, dừng accept và đóng admission request | Dừng receive loop và đóng admission datagram |
| Công việc đang chạy | Theo dõi request/stream trên accepted connection | Theo dõi handler của datagram đã nhận |
| Client còn gửi dữ liệu | Từ chối request mới hoặc đóng connection theo giao thức | Datagrams mới có thể bị drop hoặc không được xử lý sau khi ngừng nhận |
| Hoàn tất response | Flush stream, xử lý FIN/half-close và TLS close_notify nếu có | Gửi response datagram nếu còn deadline; không có bảo đảm giao hàng |
| Đếm hoạt động | Connection, request hoặc stream; cần đúng đơn vị | Task, queue item hoặc session ứng dụng; không đếm UDP connection |
| Dừng receive I/O | Đóng listener hoặc hủy accept; accepted socket vẫn quản lý riêng | Đóng socket hoặc đánh thức selector để thoát receive |
| Forced stop | Đóng accepted sockets còn lại | Bỏ queue/datagram chưa xử lý, đóng socket và ghi nhận mất mát |

Một ứng dụng UDP có session logic có thể gửi thông điệp SERVER_SHUTTING_DOWN hoặc yêu cầu client chuyển peer, nhưng đó là quy tắc riêng của giao thức. UDP không có FIN để thông báo đóng phiên cho tất cả client.

## 15. Quan sát tiến trình drain

Không nên chỉ log “shutdown started” và “shutdown complete”. Cần biết server đang chờ điều gì và có tiến triển hay không.

Metric hữu ích:

- Thời điểm shutdown bắt đầu và thời gian đã dùng.
- Readiness state và số listener đang mở.
- Số TCP connection, request hoặc stream đang hoạt động.
- Số UDP datagram đã nhận nhưng chưa xử lý.
- Độ dài queue và số worker đang bận.
- Số response đang chờ flush hoặc gửi.
- Số task completed, failed, cancelled và timed out.
- Thời gian drain theo percentile qua các lần deploy.

Log nên ghi lý do shutdown, deadline, số request còn lại theo từng giai đoạn và nguyên nhân chuyển sang forced shutdown. Tránh log payload nhạy cảm; chỉ cần request ID, trạng thái và loại lỗi.

### Chẩn đoán bằng công cụ hệ thống

Trên Linux:

~~~bash
ss -ltnp
ss -tan state established
ss -tan state close-wait
ss -tan state time-wait
ss -lunp
~~~

Các lệnh giúp quan sát listener TCP, kết nối đang hoạt động, trạng thái đóng và socket UDP đang bind. Số lượng CLOSE-WAIT kéo dài có thể gợi ý ứng dụng chưa đóng socket sau khi peer gửi FIN. TIME-WAIT tăng không tự động là lỗi; cần xét tốc độ tạo/đóng kết nối và phía chủ động đóng.

Trong Wireshark, các filter hữu ích:

~~~text
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.flags.syn == 1 && tcp.flags.ack == 0
udp.port == 9000
~~~

Đối chiếu packet capture với log ứng dụng:

- Server gửi FIN sau response cuối: dấu hiệu đóng TCP có trật tự.
- Server gửi RST trước khi response hoàn tất: có thể connection bị đóng đột ngột hoặc socket bị hủy.
- Client gửi request mới sau khi server đã vào DRAINING: kiểm tra admission gate và response từ chối.
- UDP datagram đến sau khi receive loop đã dừng: xác định packet bị drop ở kernel, firewall hay không còn socket nhận.

Packet capture không cho biết worker đã hoàn tất nghiệp vụ hay chưa. Cần metric và log ở tầng ứng dụng để xác nhận trạng thái xử lý.

## 16. Kiểm thử graceful shutdown

Một quy trình shutdown cần được kiểm thử như một luồng chức năng, không chỉ kiểm tra rằng tiến trình thoát mã 0.

Các kịch bản nên có:

1. Dừng khi server nhàn rỗi.
2. Dừng khi có TCP request ngắn đang chạy.
3. Dừng khi có TCP response lớn đang được ghi.
4. Dừng khi một TCP client giữ connection idle.
5. Dừng khi HTTP/2 có nhiều stream đang hoạt động.
6. Dừng khi UDP datagram đang nằm trong queue.
7. Dừng khi worker xử lý chậm hoặc bị treo.
8. Dừng khi peer mất mạng hoặc không đọc response.
9. Gửi hai tín hiệu shutdown liên tiếp.
10. Hết grace period và xác minh forced shutdown giải phóng tài nguyên.

Tiêu chí đạt:

- Không nhận công việc mới sau khi admission đóng.
- Công việc được chấp nhận có kết quả completed, failed hoặc cancelled rõ ràng.
- Response hoàn tất được flush trước khi TCP connection đóng.
- Socket và worker không bị giữ lại sau khi tiến trình dừng.
- Shutdown luôn kết thúc trong deadline đã cấu hình.
- Metric/log phản ánh đúng số request và datagram chưa hoàn tất.

Với thao tác có tác dụng phụ, cần kiểm thử trường hợp server commit thành công nhưng response chưa đến client. Client có thể retry sau khi reconnect; request ID hoặc idempotency key phải ngăn thao tác bị thực hiện hai lần.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Đóng mọi TCP socket ngay khi nhận SIGTERM | Request đang chạy bị cắt và client không biết kết quả | Ngừng accept trước, drain accepted connection rồi mới đóng |
| Chỉ đóng listener mà không chặn request mới trên connection cũ | Client vẫn gửi request mới qua persistent connection | Dùng admission gate ở tầng request/stream |
| Chờ active count bằng 0 nhưng không đồng bộ đăng ký handler | Race khiến handler mới xuất hiện sau khi server tưởng đã idle | Đóng admission và đăng ký công việc trong cùng cơ chế đồng bộ |
| Chờ worker vô hạn | Tiến trình không thoát khi task treo | Dùng deadline và forced phase |
| Đóng TLS socket mà không gửi TLS close_notify | Peer có thể coi stream bị truncate | Đóng TLS layer và flush trước underlying TCP socket |
| Xem UDP như TCP có nhiều connection | Theo dõi sai đơn vị hoạt động | Drain datagram queue, handler và session ứng dụng |
| Dừng UDP receive nhưng quên queue | Datagrams đã nhận không được xử lý hoặc bị bỏ không rõ ràng | Định nghĩa chính sách drain/cancel cho queue |
| Gọi shutdownNow và giả định mọi thread dừng ngay | Task không phản hồi interrupt vẫn tiếp tục chạy | Thiết kế cancellation cooperative và giới hạn thời gian |
| Dùng shutdown hook để bảo đảm dữ liệu nghiệp vụ được lưu | Hook không chạy khi crash hoặc kill cưỡng bức | Dùng transaction và durable storage trong luồng xử lý |
| Grace period dài hơn thời gian orchestrator cho phép | Tiến trình bị kill trước khi drain hoàn tất | Phối hợp deadline ứng dụng với termination grace period |

## 18. Quy trình triển khai

Khi bổ sung graceful shutdown cho một TCP/UDP server, thực hiện theo thứ tự:

1. **Định nghĩa trạng thái:** RUNNING, DRAINING và STOPPED; xác định hành vi với lệnh shutdown lặp.
2. **Tạo admission gate:** mọi request/stream/datagram mới phải đi qua gate trước khi được tính là công việc được chấp nhận.
3. **Gỡ readiness:** báo hệ thống điều phối ngừng gửi traffic mới và tính propagation vào shutdown budget.
4. **Dừng nguồn công việc:** đóng TCP listener, dừng UDP receive loop và ngừng producer đưa item mới vào queue.
5. **Theo dõi công việc đang chạy:** đếm request, stream, datagram handler và task nền; đảm bảo accounting trong finally/defer.
6. **Drain có deadline:** chờ queue và active work trong thời gian còn lại; hủy công việc không còn khả năng hoàn tất đúng hạn.
7. **Hoàn tất giao thức:** flush response, TLS close_notify, TCP FIN/half-close hoặc response UDP theo chính sách.
8. **Giải phóng tài nguyên:** đóng socket, channel, executor, timer, connection pool và logger theo thứ tự phụ thuộc.
9. **Forced phase:** khi hết deadline, đóng phần còn lại và ghi số công việc chưa hoàn tất.
10. **Kiểm thử và quan sát:** thử request đang chạy, peer mất kết nối, queue đầy, tín hiệu lặp và deadline hết hạn.

## 19. Ghi nhớ

- Graceful shutdown ngừng nhận công việc mới, drain công việc đã chấp nhận, flush dữ liệu và giải phóng tài nguyên trong deadline hữu hạn.
- Readiness nên chuyển false khi bắt đầu dừng; liveness có thể vẫn true trong lúc tiến trình drain.
- Với TCP, đóng listening socket ngừng accept mới nhưng không tự đóng accepted connection. Cần chặn request/stream mới trên connection đang mở.
- FIN kết thúc một chiều gửi; flush response và TLS close_notify trước khi đóng underlying TCP socket.
- Với UDP, không có accept hoặc FIN theo từng peer. Hãy dừng receive loop, drain hoặc hủy datagram queue và hoàn tất handler đang chạy theo chính sách.
- Queue và worker cần admission control, bounded capacity, cancellation và accounting đáng tin cậy.
- Mọi giai đoạn dùng chung shutdown deadline; khi hết hạn phải có forced phase rõ ràng.
- Shutdown hook và SIGTERM chỉ là cơ hội cleanup khi tiến trình kết thúc bình thường; không thay thế durability của dữ liệu.
- Đếm đúng request, stream, datagram handler và queue item; số connection không đủ để biểu diễn công việc đang chạy.
- Log/metric phải cho biết thời gian drain, số việc hoàn tất, bị hủy và lý do forced shutdown.

### Tự kiểm tra

1. Vì sao đóng TCP listening socket không nhất thiết làm gián đoạn các accepted connection hiện có?
2. Một client giữ HTTP persistent connection và gửi request mới sau khi server vào DRAINING. Admission gate cần xử lý trường hợp này ra sao?
3. FIN khác RST như thế nào và vì sao response cần được flush trước khi đóng chiều gửi?
4. Với TLS trên TCP, vì sao cần đóng TLS layer trước khi đóng socket TCP?
5. UDP server không có accepted connection. Khi shutdown, những loại công việc nào cần được drain hoặc hủy?
6. Vì sao đóng UDP socket có thể giúp đánh thức receive loop đang block?
7. Nếu worker queue có 20 item và 3 worker đang xử lý, server cần quyết định những gì khi grace period chỉ còn 2 giây?
8. Vì sao active request counter phải được đồng bộ với thao tác đóng admission?
9. Phân biệt readiness và liveness trong lúc server đang drain.
10. Nếu server commit một giao dịch nhưng shutdown xảy ra trước khi response đến client, cơ chế nào giúp client retry an toàn?

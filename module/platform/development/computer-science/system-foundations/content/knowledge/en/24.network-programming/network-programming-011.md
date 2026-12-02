# Đóng máy chủ có trật tự và hoàn tất các yêu cầu đang xử lý

Một máy chủ đang phục vụ người dùng không thể luôn tắt ngay khi nhận lệnh dừng. Nếu tiến trình kết thúc đột ngột, một yêu cầu đang ghi dữ liệu có thể bị cắt giữa chừng, giao dịch chưa hoàn tất có thể để lại trạng thái không nhất quán, còn máy khách có thể nhận lỗi kết nối dù máy chủ chỉ đang được triển khai phiên bản mới.

**Graceful shutdown** (đóng máy chủ có trật tự) là quá trình ngừng nhận công việc mới, cho các yêu cầu đang xử lý thời gian hoàn tất, giải phóng tài nguyên theo đúng thứ tự rồi mới kết thúc tiến trình. Đây là một phần quan trọng của lập trình mạng vì vòng đời kết nối, socket, luồng xử lý và tài nguyên phụ thuộc phải được phối hợp khi máy chủ dừng.

Bài học này trình bày cách thiết kế vòng đời dừng cho máy chủ TCP/HTTP, cách xử lý tín hiệu hệ điều hành, giới hạn thời gian chờ, các kết nối dài hạn và hàng đợi công việc. Mục tiêu là để máy chủ dừng có dự đoán được, đồng thời tránh nhận thêm công việc khi nó đang rút khỏi hệ thống.

## 1. Đóng ngay và đóng có trật tự

Khi tiến trình máy chủ bị kết thúc ngay, hệ điều hành thu hồi tài nguyên của tiến trình và đóng các socket. Những kết nối đang mở có thể bị reset hoặc đóng trước khi ứng dụng hoàn tất phản hồi. Hành vi cụ thể phụ thuộc trạng thái TCP, dữ liệu còn trong buffer và cách tiến trình kết thúc.

Đóng có trật tự chia việc dừng thành các bước có kiểm soát:

- Không nhận thêm kết nối hoặc yêu cầu mới.
- Báo cho hệ thống điều phối rằng máy chủ không còn sẵn sàng nhận traffic.
- Cho yêu cầu đang chạy hoàn tất trong một khoảng thời gian có giới hạn.
- Dừng worker, consumer và tác vụ nền theo thứ tự phù hợp.
- Đóng các kết nối còn lại nếu hết thời gian chờ.
- Giải phóng tài nguyên và kết thúc tiến trình.

| Đóng ngay (immediate shutdown) | Đóng có trật tự (graceful shutdown) |
|---|---|
| Kết thúc nhanh, ít bước phối hợp | Có giai đoạn drain để hoàn tất công việc |
| Có thể làm gián đoạn request đang chạy | Cho request đang chạy một khoảng thời gian hoàn tất |
| Máy khách có thể thấy lỗi hoặc phản hồi thiếu | Giảm lỗi khi triển khai, scale down hoặc bảo trì |
| Dễ để lại công việc chưa xác nhận | Có thể hoàn tất, retry hoặc từ chối công việc theo chính sách |
| Hữu ích khi cần dừng khẩn cấp | Phù hợp với dừng thông thường có kế hoạch |

Graceful shutdown không bảo đảm mọi yêu cầu đều thành công. Một request có thể chạy lâu hơn giới hạn cho phép, phụ thuộc bên ngoài có thể bị treo hoặc máy chủ có thể gặp lỗi nghiêm trọng. Vì vậy, quá trình dừng cần có deadline và một phương án cưỡng bức kết thúc sau deadline đó.

## 2. Vòng đời của một máy chủ mạng

Có thể mô hình hóa vòng đời máy chủ bằng bốn trạng thái:

```mermaid
stateDiagram-v2
  [*] --> RUNNING
  RUNNING --> DRAINING: Nhận tín hiệu dừng
  DRAINING --> STOPPING: Hết thời gian drain hoặc không còn request
  STOPPING --> STOPPED: Đóng socket và giải phóng tài nguyên
  STOPPED --> [*]
```

- **RUNNING:** socket lắng nghe hoạt động, máy chủ nhận kết nối và phân phối yêu cầu.
- **DRAINING:** máy chủ được đánh dấu không sẵn sàng; hệ thống ngừng gửi công việc mới đến nó. Các request đã được nhận tiếp tục chạy.
- **STOPPING:** hết thời gian chờ hoặc đã hoàn tất công việc; đóng các kết nối còn lại và dừng thành phần phụ thuộc.
- **STOPPED:** tiến trình đã giải phóng tài nguyên và kết thúc.

Điểm quan trọng là tách hai hành động: **ngừng nhận công việc mới** và **kết thúc các công việc đã nhận**. Nếu chỉ đóng listener, các kết nối đã thiết lập vẫn có thể gửi thêm request. Nếu chỉ đánh dấu không sẵn sàng nhưng vẫn tiếp tục nhận mọi request mới, quá trình drain có thể không bao giờ kết thúc.

## 3. Tín hiệu dừng từ hệ điều hành

Trên hệ điều hành Unix-like, trình quản lý dịch vụ hoặc người vận hành thường gửi `SIGTERM` để yêu cầu tiến trình kết thúc. Người dùng cũng có thể gửi `SIGINT` khi nhấn Ctrl+C trong terminal. Ứng dụng có thể đăng ký xử lý các tín hiệu này để bắt đầu graceful shutdown.

`SIGKILL` là khác biệt quan trọng: tiến trình không thể bắt hoặc trì hoãn tín hiệu này. Nếu hết thời gian dừng mà tiến trình vẫn chưa kết thúc, hệ thống quản lý có thể dùng tín hiệu cưỡng bức. Vì vậy, ứng dụng phải hoàn tất trong khoảng thời gian được cấp và không được dựa vào việc luôn có cơ hội chạy cleanup.

Một trình tự phổ biến:

1. Nhận `SIGTERM` hoặc `SIGINT`.
2. Chuyển trạng thái nội bộ sang draining.
3. Báo readiness không còn đạt để bộ cân bằng tải hoặc bộ điều phối ngừng gửi traffic mới.
4. Chờ khoảng thời gian ngắn để thay đổi trạng thái lan truyền qua các endpoint và bộ cân bằng tải.
5. Đóng listener và chờ các request đang chạy.
6. Dừng worker/consumer, flush dữ liệu cần thiết và đóng các dependency.
7. Nếu quá deadline, đóng cưỡng bức các kết nối còn lại rồi kết thúc.

Thứ tự giữa bước 5 và bước 6 phụ thuộc kiến trúc. Ví dụ, một consumer có thể cần ngừng lấy message mới trước khi chờ các handler đang xử lý hoàn tất. Một HTTP server có thể đóng listener trước, nhưng vẫn phải giữ database pool cho đến khi các handler cuối cùng kết thúc.

## 4. Readiness và draining traffic

Trong hệ thống có load balancer, reverse proxy hoặc orchestrator, một instance thường có endpoint kiểm tra readiness như `/readyz`. Khi máy chủ chuyển sang trạng thái draining, endpoint này trả về trạng thái không sẵn sàng. Bộ điều phối sau đó loại instance khỏi danh sách đích nhận traffic mới.

Readiness khác với liveness:

- **Readiness:** instance có nên nhận yêu cầu mới hay không.
- **Liveness:** tiến trình còn hoạt động và có cần khởi động lại hay không.

Khi shutdown bắt đầu, readiness thường phải chuyển sang false trong khi tiến trình vẫn còn sống để hoàn tất request. Nếu liveness cũng lập tức thất bại, orchestrator có thể khởi động lại hoặc giết tiến trình trước khi drain xong.

Việc cập nhật readiness không có hiệu lực tức thời ở mọi nơi. Load balancer, DNS cache, proxy, service discovery và client có thể cần thời gian để cập nhật. Vì thế, hệ thống thường có một khoảng drain propagation trước khi đóng listener. Khoảng thời gian này phải dựa trên hạ tầng thực tế, không nên chọn tùy tiện hoặc chờ vô hạn.

Ngay cả khi readiness đã false, vẫn có thể tồn tại:

- Kết nối TCP đã được thiết lập từ trước.
- HTTP keep-alive connection có thể gửi request tiếp theo.
- HTTP/2 connection có thể mở thêm stream.
- Client gọi trực tiếp vào địa chỉ instance hoặc dùng cache endpoint cũ.
- Request đã được proxy chuyển đến trước khi thay đổi readiness lan truyền.

Vì vậy, server nên có cơ chế từ chối hoặc đóng kết nối mới trong giai đoạn drain, đồng thời xử lý đúng các request đã được nhận.

## 5. Đóng listener và xử lý kết nối đang mở

Socket listening nhận yêu cầu kết nối mới. Khi đóng listener, hệ điều hành không cho ứng dụng tiếp tục accept kết nối trên socket đó. Tuy nhiên, việc đóng listener không đồng nghĩa mọi kết nối đã accept cũng tự động hoàn tất.

Máy chủ thường có ít nhất hai nhóm socket:

- **Listening socket:** chờ kết nối TCP mới.
- **Connected socket:** đại diện cho một kết nối đã được thiết lập với client.

Khi bước vào draining, server ngừng accept kết nối mới. Các connected socket tiếp tục được xử lý theo chính sách của giao thức và ứng dụng. Với HTTP, server có thể ngừng nhận request mới trên kết nối keep-alive, gửi response cho request đang chạy rồi đóng kết nối. Với giao thức tự định nghĩa, ứng dụng cần có thông điệp điều khiển hoặc quy ước để client biết server đang dừng.

Đóng một socket TCP là một hành động ở lớp vận chuyển. TCP có thể thực hiện quá trình đóng có trao đổi FIN/ACK, nhưng việc gửi FIN không thay thế quy tắc hoàn tất ở tầng ứng dụng. Nếu ứng dụng đóng kết nối khi vẫn còn dữ liệu chưa được xử lý hoặc chưa gửi xong, client có thể không nhận được kết quả mong muốn.

## 6. Hoàn tất request HTTP đang xử lý

Với HTTP/1.1, một kết nối có thể được tái sử dụng qua keep-alive. Server cần phân biệt request đang chạy với request mới đến trên cùng kết nối. Trong giai đoạn shutdown, server có thể hoàn tất request hiện tại rồi đóng kết nối để client mở kết nối mới đến instance khác.

Với HTTP/2, một kết nối TCP có thể mang nhiều stream đồng thời. Server cần ngừng nhận stream mới và cho stream đang hoạt động kết thúc theo cơ chế graceful của HTTP/2, thường liên quan đến frame GOAWAY. Đóng TCP đột ngột có thể làm gián đoạn nhiều stream cùng lúc.

Với WebSocket hoặc kết nối được ứng dụng giữ lâu, request HTTP ban đầu đã được nâng cấp (upgrade) thành giao thức hai chiều. Server cần quản lý riêng các kết nối này: gửi thông điệp báo đóng, chờ client phản hồi hoặc chờ tác vụ kết thúc trong thời hạn nhất định, rồi mới đóng socket. Một số API graceful shutdown HTTP không tự quản lý các kết nối đã được hijack hoặc nâng cấp theo cách riêng.

### Deadline cho request

Mỗi request nên có giới hạn thời gian phù hợp. Nếu một request được phép chạy vô hạn, graceful shutdown có thể bị giữ lại vô hạn. Có thể kết hợp:

- Deadline toàn cục cho giai đoạn shutdown.
- Timeout cho từng request hoặc từng dependency.
- Giới hạn thời gian chờ khi gửi response.
- Cơ chế hủy công việc an toàn sau khi deadline hết.

Không nên hủy context của tất cả request ngay khi nhận tín hiệu dừng nếu mục tiêu là cho chúng hoàn tất. Thay vào đó, giữ request đang chạy đến khi hoàn thành hoặc deadline chung hết hạn. Sau deadline, server mới chuyển sang phương án cưỡng bức theo chính sách.

## 7. Ví dụ graceful shutdown với Go net/http

Go cung cấp `http.Server.Shutdown(ctx)` để đóng listener, đóng các kết nối idle và chờ kết nối đang hoạt động trở về trạng thái idle. Nếu context hết hạn, phương thức trả về lỗi; ứng dụng có thể gọi `Close()` để đóng cưỡng bức các kết nối còn lại.

Ví dụ sau minh họa một máy chủ HTTP có endpoint readiness và xử lý `SIGTERM`/`SIGINT`:

```go
package main

import (
    "context"
    "errors"
    "log"
    "net/http"
    "os"
    "os/signal"
    "sync/atomic"
    "syscall"
    "time"
)

func main() {
    var ready atomic.Bool
    ready.Store(true)

    mux := http.NewServeMux()
    mux.HandleFunc("/readyz", func(w http.ResponseWriter, r *http.Request) {
        if !ready.Load() {
            http.Error(w, "draining", http.StatusServiceUnavailable)
            return
        }
        w.WriteHeader(http.StatusOK)
        _, _ = w.Write([]byte("ready"))
    })

    mux.HandleFunc("/work", func(w http.ResponseWriter, r *http.Request) {
        // Công việc minh họa; thực tế cần timeout và xử lý lỗi.
        time.Sleep(2 * time.Second)
        _, _ = w.Write([]byte("completed"))
    })

    srv := &http.Server{
        Addr:              ":8080",
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
    }

    serveErr := make(chan error, 1)
    go func() {
        serveErr <- srv.ListenAndServe()
    }()

    sigCtx, stopSignals := signal.NotifyContext(
        context.Background(),
        syscall.SIGINT,
        syscall.SIGTERM,
    )
    defer stopSignals()

    select {
    case err := <-serveErr:
        if err != nil && !errors.Is(err, http.ErrServerClosed) {
            log.Printf("server stopped: %v", err)
        }
        return
    case <-sigCtx.Done():
        log.Println("shutdown signal received")
    }

    // Không nhận traffic mới qua readiness.
    ready.Store(false)

    // Thay khoảng chờ này bằng thời gian propagation phù hợp
    // với load balancer/service discovery của môi trường triển khai.
    time.Sleep(2 * time.Second)

    ctx, cancel := context.WithTimeout(
        context.Background(),
        20*time.Second,
    )
    defer cancel()

    if err := srv.Shutdown(ctx); err != nil {
        log.Printf("graceful shutdown timed out: %v", err)
        if closeErr := srv.Close(); closeErr != nil {
            log.Printf("force close failed: %v", closeErr)
        }
    }

    if err := <-serveErr; err != nil &&
        !errors.Is(err, http.ErrServerClosed) {
        log.Printf("listen error: %v", err)
    }
}
```

Trong ví dụ:

- `ready.Store(false)` khiến health check readiness báo instance không còn nhận traffic mới.
- Khoảng chờ hai giây chỉ là giá trị minh họa; triển khai thực tế cần chọn theo thời gian cập nhật của hạ tầng.
- `Shutdown(ctx)` chờ request đang hoạt động trong thời hạn 20 giây.
- Nếu hết thời hạn, `Close()` đóng các kết nối còn lại theo cách cưỡng bức.
- Kênh `serveErr` giúp main goroutine nhận kết quả từ `ListenAndServe()`.

Trong ứng dụng thật, cần quản lý riêng WebSocket hoặc kết nối đã hijack, các goroutine nền và tài nguyên phụ thuộc. `Shutdown()` không thay thế logic đóng những thành phần đó. Cũng cần bảo đảm handler không phụ thuộc vào tài nguyên đã bị đóng trước khi request kết thúc.

## 8. Dừng worker pool và hàng đợi công việc

Nhiều server không xử lý request ngay trong goroutine nhận kết nối. Chúng đưa công việc vào worker pool, channel hoặc message broker. Khi shutdown, chỉ ngừng listener là chưa đủ: công việc có thể vẫn nằm trong queue hoặc consumer tiếp tục lấy thêm message.

Một trình tự hợp lý cho worker pool:

1. Ngừng nhận request mới từ mạng.
2. Ngừng enqueue công việc mới.
3. Đánh dấu queue đang drain và cho worker xử lý các mục đã nhận.
4. Chờ worker hoàn tất trong giới hạn thời gian.
5. Nếu hết hạn, hủy công việc còn lại theo chính sách và ghi nhận công việc chưa hoàn tất.
6. Đóng channel/queue và giải phóng tài nguyên.

Với message broker, consumer nên dừng lấy message mới trước, nhưng chỉ ACK những message đã xử lý thành công và đã lưu trạng thái cần thiết. Nếu tiến trình chết trước khi ACK, broker có thể giao lại message. Do đó, handler nên được thiết kế idempotent hoặc có cơ chế chống xử lý trùng. Không nên ACK ngay khi vừa nhận message nếu công việc chưa hoàn tất, vì broker sẽ nghĩ rằng message đã được xử lý.

Nếu hệ thống dùng hàng đợi trong bộ nhớ, cần quyết định công việc chưa xử lý sẽ bị bỏ, ghi ra nơi lưu bền vững hay chuyển lại cho một instance khác. Graceful shutdown chỉ có thể hoàn tất công việc mà ứng dụng còn giữ và có đủ thời gian để xử lý.

## 9. Thứ tự đóng các tài nguyên phụ thuộc

Máy chủ thường dùng nhiều tài nguyên ngoài socket: database pool, cache client, message broker, telemetry exporter, logger bất đồng bộ và worker pool. Đóng sai thứ tự có thể làm các request cuối cùng thất bại.

Một quy tắc thực tế là:

- Trước tiên ngừng nhận công việc mới.
- Giữ các dependency cần thiết trong khi request đang chạy hoàn tất.
- Dừng worker/consumer và chờ công việc của chúng kết thúc.
- Flush log, metric hoặc trace đang chờ gửi.
- Cuối cùng đóng database pool, broker client, cache client và các tài nguyên nền.

Ví dụ, nếu đóng database pool ngay sau khi nhận SIGTERM trong khi một HTTP handler vẫn đang chạy, handler có thể lỗi khi truy vấn ở bước cuối. Ngược lại, nếu giữ worker consumer tiếp tục nhận message sau khi database đã đóng, các message mới sẽ thất bại liên tục.

Thứ tự chính xác phụ thuộc đồ thị phụ thuộc của ứng dụng. Hãy xác định thành phần nào cần thành phần nào để hoàn thành một công việc, rồi đóng theo thứ tự ngược với quá trình khởi tạo hoặc theo thứ tự dependency phù hợp.

## 10. Deadline tổng và thời gian dừng của nền tảng

Graceful shutdown cần một deadline tổng. Nếu từng thành phần tự chờ timeout riêng mà không chia sẻ deadline, tổng thời gian dừng có thể vượt quá thời gian mà container runtime hoặc service manager cấp.

Ví dụ, một môi trường triển khai cho tiến trình 30 giây để dừng. Ứng dụng có thể phân bổ:

| Giai đoạn | Thời gian minh họa |
|---|---:|
| Cập nhật readiness và chờ traffic lan truyền | 5 giây |
| Hoàn tất request đang chạy | 18 giây |
| Dừng worker và flush telemetry | 4 giây |
| Dự phòng đóng tài nguyên | 3 giây |
| **Tổng** | **30 giây** |

Đây chỉ là ví dụ lập ngân sách thời gian. Cần đo thời gian request thực tế, thời gian cập nhật load balancer và thời gian đóng dependency để chọn giá trị phù hợp. Deadline của từng bước phải nằm trong deadline tổng, không nên mỗi bước bắt đầu một timeout đầy đủ mới.

Trong Kubernetes, khi Pod bị kết thúc, kubelet thực hiện lifecycle hook `preStop` nếu có rồi gửi tín hiệu kết thúc đến tiến trình trong container; khoảng thời gian grace period bắt đầu tính từ lúc bắt đầu quá trình termination. Endpoint readiness và EndpointSlice cũng được cập nhật để điều phối traffic. Vì các bước có thể diễn ra đồng thời và còn độ trễ lan truyền, ứng dụng cần xử lý SIGTERM đúng cách và đặt thời gian drain trong giới hạn `terminationGracePeriodSeconds`. Không nên giả định preStop luôn chạy sau khi tiến trình nhận SIGTERM hoặc có thể dùng toàn bộ grace period riêng cho từng bước.

Với systemd, cấu hình `TimeoutStopSec` quyết định thời gian service được phép dừng trước khi systemd chuyển sang cách kết thúc mạnh hơn theo cấu hình. Với container runtime khác, cần xem chính sách stop timeout tương ứng. Ứng dụng và nền tảng phải thống nhất cùng một ngân sách thời gian.

## 11. Các lỗi thường gặp khi shutdown

- **Chỉ đóng listener:** kết nối đã accept vẫn có thể gửi request mới hoặc còn request chưa hoàn tất.
- **Đánh dấu readiness quá muộn:** load balancer tiếp tục gửi request trong khi server đã đóng socket.
- **Dừng dependency quá sớm:** handler cuối cùng không thể ghi database, publish message hoặc flush log.
- **Không đặt deadline:** một client chậm hoặc handler bị treo giữ tiến trình sống vô hạn.
- **Dùng deadline ngắn hơn thời gian xử lý bình thường:** request hợp lệ thường xuyên bị cắt khi deploy.
- **Bỏ quên kết nối dài hạn:** WebSocket, HTTP/2 stream, tunnel và TCP connection tự định nghĩa cần logic drain riêng.
- **Hủy context quá sớm:** tất cả request đang chạy bị hủy ngay khi nhận tín hiệu, trái với mục tiêu hoàn tất.
- **ACK message quá sớm:** công việc chưa lưu bền vững đã bị đánh dấu hoàn tất và có thể mất khi tiến trình chết.
- **Không xử lý lần dừng thứ hai:** người vận hành gửi thêm tín hiệu nhưng ứng dụng vẫn chờ vô hạn. Có thể quy định tín hiệu thứ hai chuyển sang đóng cưỡng bức.
- **Không quan sát shutdown:** không biết request nào làm chậm việc dừng, worker nào còn chạy hoặc dependency nào đóng thất bại.

## 12. Quan sát và kiểm thử graceful shutdown

Nên xem shutdown là một luồng hoạt động có thể đo lường. Một số thông tin hữu ích:

- Thời điểm nhận tín hiệu và thời điểm tiến trình kết thúc.
- Số request đang hoạt động khi bắt đầu drain.
- Số request hoàn tất, thất bại hoặc bị hủy do deadline.
- Số kết nối TCP, HTTP keep-alive, HTTP/2 stream và WebSocket còn mở.
- Số message đang xử lý, message chưa ACK và worker còn hoạt động.
- Thời gian đóng từng dependency và lỗi khi flush dữ liệu.

Có thể kiểm thử theo các tình huống:

1. Gửi request ngắn rồi gửi SIGTERM; xác nhận response hoàn tất.
2. Gửi request kéo dài, gửi SIGTERM trong lúc request đang chạy; xác nhận request được hoàn tất trong deadline.
3. Tiếp tục gửi kết nối mới trong khi instance drain; xác nhận instance ngừng nhận hoặc từ chối theo chính sách.
4. Giữ một kết nối keep-alive hoặc WebSocket mở; xác nhận hành vi đóng đúng giao thức.
5. Làm một handler vượt deadline; xác nhận server chuyển sang force close và tiến trình kết thúc.
6. Mô phỏng database/broker chậm khi đóng; xác nhận tổng thời gian vẫn nằm trong ngân sách.
7. Gửi SIGTERM hai lần; xác nhận chính sách cho tín hiệu thứ hai được thực thi.

Trong môi trường Linux, có thể dùng `ss -tanp` để quan sát socket TCP và `journalctl` hoặc log ứng dụng để xem mốc thời gian dừng. Với HTTP, dùng client thử nghiệm để giữ request lâu hơn bình thường và kiểm tra response. Cần kiểm tra cả phía client vì server log ghi handler hoàn tất không nhất thiết chứng minh client đã nhận đủ response.

## 13. Bài toán minh họa

Một dịch vụ API chạy ba instance sau load balancer. Mỗi instance có HTTP server, worker pool và connection pool đến database. Một phiên bản mới cần thay thế lần lượt từng instance.

Nếu tiến trình bị kill ngay, request đang chạy trên instance bị thay thế có thể lỗi. Nếu instance tiếp tục nhận request mới đến sát lúc kết thúc, số request cần drain có thể tăng liên tục.

Một quy trình dừng phù hợp:

1. Instance chuyển readiness sang false.
2. Service discovery/load balancer bắt đầu loại instance khỏi tập đích mới.
3. Sau khoảng propagation đã đo, instance ngừng accept kết nối mới.
4. HTTP server chờ các request hiện tại hoàn tất trong deadline.
5. Worker pool ngừng nhận job mới và xử lý hết job đang chạy.
6. Khi HTTP handler và worker đã dừng, ứng dụng flush telemetry và đóng database pool.
7. Nếu deadline tổng hết, ứng dụng ghi nhận công việc còn lại, đóng kết nối cưỡng bức và kết thúc.

Để kiểm chứng, nhóm vận hành phát request có thời gian xử lý khác nhau trong lúc thay phiên bản. Họ theo dõi tỷ lệ lỗi, thời gian request, số request còn hoạt động và tổng thời gian shutdown. Nếu tỷ lệ lỗi tăng, cần xác định đó là request mới vẫn đến instance, request dài vượt deadline hay dependency bị đóng quá sớm.

## 14. Ghi nhớ

Graceful shutdown là quá trình phối hợp vòng đời của listener, kết nối, request, worker và dependency. Một máy chủ cần báo ngừng nhận traffic mới, cho công việc đã nhận thời gian hoàn tất, đóng tài nguyên theo đúng thứ tự và tuân thủ deadline tổng. TCP FIN hay thao tác đóng socket chỉ giải quyết một phần vòng đời kết nối; ứng dụng vẫn phải quyết định công việc nào đã hoàn tất, công việc nào cần retry và client cần được thông báo ra sao.

Thiết kế shutdown tốt bắt đầu từ việc quản lý rõ trạng thái máy chủ và deadline. Hãy kiểm thử trong lúc có tải thật, bao gồm request dài và kết nối lâu dài, để việc deploy hoặc scale down không biến thành sự cố gián đoạn dịch vụ.

## Câu hỏi tự kiểm tra

1. Graceful shutdown khác immediate shutdown ở những bước nào?
2. Vì sao đóng listening socket chưa đủ để hoàn tất mọi request đang xử lý?
3. Readiness và liveness có vai trò gì khác nhau trong quá trình drain?
4. Vì sao HTTP/2, WebSocket và keep-alive cần được xem xét khi dừng server?
5. `http.Server.Shutdown(ctx)` trong Go làm gì khi context hết hạn, và vì sao có thể cần gọi `Close()`?
6. Consumer message queue nên xử lý ACK như thế nào để tránh mất công việc?
7. Vì sao deadline của các bước con phải nằm trong deadline tổng do nền tảng cấp?


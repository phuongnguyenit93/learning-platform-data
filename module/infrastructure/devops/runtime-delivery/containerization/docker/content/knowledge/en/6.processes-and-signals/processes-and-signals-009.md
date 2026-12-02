# Thiết kế ứng dụng để xử lý dừng, khởi động lại và mất máy chủ

## 1. Vì sao ứng dụng chạy trong container phải biết cách kết thúc?

Container không phải một tiến trình được bảo đảm chạy mãi. Trong môi trường Docker, ứng dụng có thể bị dừng để cập nhật image, khởi động lại do lỗi, giải phóng tài nguyên, thay đổi cấu hình hoặc chuyển dịch vụ sang máy chủ khác. Đôi khi cả máy chủ mất điện, kernel gặp sự cố hoặc ổ đĩa bị lỗi. **Một ứng dụng vận hành tốt cần khởi động có kiểm soát, xử lý tín hiệu dừng và phục hồi được sau lần chạy bị gián đoạn**.

Ví dụ, API đang xử lý yêu cầu thanh toán thì người vận hành chạy `docker stop`. Nếu tiến trình bị kết thúc giữa chừng mà không kiểm soát, client có thể không nhận được phản hồi, giao dịch có thể chưa hoàn tất, hoặc hệ thống gửi sự kiện hai lần khi thử lại. Một worker đang tiêu thụ message cũng có thể mất tiến độ nếu chỉ giữ trạng thái trong RAM. Restart policy có thể chạy lại tiến trình, nhưng **không tự bảo đảm tính đúng đắn của dữ liệu hay xử lý nghiệp vụ**.

Bài này thuộc chương **Tiến trình và tín hiệu** trong module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Kiến thức ở đây liên kết với Docker Engine, Dockerfile/BuildKit, Compose, network, volume, giới hạn tài nguyên và bảo mật chuỗi cung ứng: container được đóng gói đúng vẫn phải **dừng an toàn và phục hồi có thể kiểm chứng** khi triển khai hay vận hành.

Sau bài học, bạn có thể:

- Mô tả những trường hợp dừng bình thường, crash, OOM, khởi động lại daemon và mất host.
- Giải thích đường đi `SIGTERM → ứng dụng → kết thúc có kiểm soát` và khi nào có `SIGKILL`.
- Thiết kế startup, readiness, graceful shutdown, worker drain và thời gian chờ phù hợp.
- Viết ứng dụng nhận tín hiệu đúng và đóng gói để tiến trình nhận được tín hiệu trong container.
- Phân biệt **restart cùng container trên cùng host** với **phục hồi sau khi mất máy chủ**.
- Lưu trạng thái bền vững, xử lý message có thể lặp và kiểm thử các kịch bản dừng đột ngột.

> **Phạm vi kỹ thuật:** Các ví dụ chủ yếu dành cho **Linux containers** chạy bằng Docker Engine hoặc Docker Desktop ở chế độ Linux containers. Windows containers có cơ chế tín hiệu và shutdown khác; không áp dụng nguyên xi ví dụ POSIX `SIGTERM`/`SIGKILL` cho Windows processes.

## 2. Phân loại sự kiện dừng trước khi thiết kế giải pháp

Không phải mọi lần container ngừng chạy đều đi qua cùng một đường dừng.

| Sự kiện | Cơ chế thường gặp | Ứng dụng có cơ hội dọn dẹp? | Điều cần chuẩn bị |
| --- | --- | --- | --- |
| Người vận hành gọi `docker stop` | Docker gửi stop signal, chờ grace period rồi buộc dừng khi cần | **Có**, nếu bắt và xử lý tín hiệu đúng hạn | Graceful shutdown, thời gian drain |
| Người vận hành gọi `docker restart` | Dừng có kiểm soát rồi khởi động lại cùng container | **Có**, cho pha dừng khi hệ thống còn hoạt động | Shutdown + startup idempotent |
| Triển khai lại container qua Compose/công cụ triển khai | Container cũ được yêu cầu dừng và có thể bị thay bằng container khác | **Có**, nếu công cụ cho thời gian hợp lý | Readiness, draining, volume, chuyển traffic |
| Tiến trình chính crash hoặc gọi exit đột ngột | PID 1 kết thúc, container chuyển trạng thái | **Không chắc**; có thể không vào handler | Error handling, log, recovery |
| Container bị OOM kill hoặc bị gửi `SIGKILL` | Kernel/runtime buộc kết thúc tiến trình | **Không** thể chạy handler cho `SIGKILL` | Dữ liệu bền vững, idempotency, tài nguyên dự phòng |
| Docker daemon/service khởi động lại | Tùy cấu hình daemon, live-restore và restart policy | **Phụ thuộc cơ chế dừng/khởi động** | Không giả định daemon restart luôn gửi stop signal |
| Cả host mất điện, kernel panic, mất ổ đĩa hoặc mất kết nối | Host không còn thực thi container bình thường | **Không** thể trông đợi handler chạy | Phục hồi từ external state, HA, backup, retry |

Từ bảng này có hai yêu cầu thiết kế riêng:

1. **Graceful shutdown** xử lý các lần dừng *có cơ hội báo trước*.
2. **Crash recovery** bảo đảm hệ thống vẫn đúng khi *không có bất kỳ thông báo trước nào*.

Chỉ đáp ứng yêu cầu thứ nhất sẽ không đủ khi host chết bất ngờ; chỉ dựa vào restart policy cũng không làm các request đang xử lý được hoàn tất một cách an toàn.

## 3. Đường đi của tín hiệu trong Docker

### 3.1. `docker stop` gửi gì?

Đối với Linux container thông thường, khi chạy:

```bash
docker stop --time 25 TEN_CONTAINER
```

Docker gửi **stop signal** cho tiến trình chính của container, thường là `SIGTERM` nếu image/container không chỉ định tín hiệu khác. Docker đợi tối đa khoảng thời gian đã cấu hình. Nếu tiến trình vẫn chưa thoát khi hết thời gian, Docker dùng cơ chế buộc kết thúc, thông thường là `SIGKILL`. Tùy chọn `--time` (có thể viết `-t`) cho biết thời gian chờ tính bằng giây; `-t -1` trong Docker CLI được dùng để chờ không giới hạn, không nên áp dụng bừa bãi khi cần giới hạn thời gian triển khai.

Nếu không chỉ định `--time`, Docker sử dụng grace period mặc định tương ứng với nền tảng và cấu hình; với Linux, giá trị thường được nhắc tới là **10 giây**, nhưng có thể thay đổi qua cấu hình container/Engine. Với ứng dụng có request hoặc job dài, hãy xác định **ngân sách thời gian** có chủ đích thay vì giả định mặc định đủ.

```mermaid
sequenceDiagram
    participant Operator as Người vận hành / Deploy
    participant Engine as Docker Engine
    participant App as PID 1: ứng dụng
    participant Storage as DB / Queue / Storage

    Operator->>Engine: docker stop --time 25
    Engine->>App: stop signal (thường SIGTERM)
    App->>App: Ngừng nhận việc mới
    App->>App: Hoàn tất hoặc hủy có kiểm soát việc đang chạy
    App->>Storage: Commit/checkpoint/ack an toàn
    App->>App: Đóng connection, flush log, exit
    alt Thoát trước deadline
        App-->>Engine: Process exit
        Engine-->>Operator: Stop hoàn tất
    else Quá hạn hoặc không xử lý tín hiệu
        Engine->>App: SIGKILL / buộc dừng
        Engine-->>Operator: Container đã ngừng
    end
```

Không thể chặn, bắt hoặc trì hoãn `SIGKILL` trong ứng dụng Linux. Bởi vậy, **mọi hành động dọn dẹp phải có thời hạn** và dữ liệu quan trọng cần được ghi bền vững *trong quá trình xử lý bình thường*, không chỉ ở shutdown hook.

### 3.2. SIGTERM, SIGINT, SIGKILL và stop signal

| Tín hiệu/sự kiện | Nguồn thường gặp | Hành vi ứng dụng nên có |
| --- | --- | --- |
| `SIGTERM` | `docker stop` mặc định, hệ thống yêu cầu kết thúc | Ngừng nhận việc mới, hoàn tất việc đang chạy, flush và thoát trong thời hạn |
| `SIGINT` | Ctrl+C ở một số cách chạy foreground, hoặc tín hiệu gửi rõ ràng | Thường kích hoạt cùng quy trình shutdown như SIGTERM |
| `SIGQUIT` | Một số runtime/công cụ dùng để yêu cầu dump hoặc dừng | Chỉ xử lý nếu có yêu cầu rõ của runtime; không đồng nhất tùy ý với SIGTERM |
| `SIGKILL` | `docker kill -s KILL`, hết grace period, cơ chế kill của kernel | Không thể bắt hoặc cleanup; hệ thống phải phục hồi được từ trạng thái đã ghi |
| OOM kill | Kernel buộc dừng vì thiếu bộ nhớ trong phạm vi liên quan | Không giả định có SIGTERM; xem OOMKilled và log/tài nguyên |

Có thể gửi tín hiệu để thử nghiệm:

```bash
# Chỉ dùng với container thử nghiệm được phép tác động.
docker kill --signal=TERM TEN_CONTAINER
```

Đây là lệnh gửi tín hiệu trực tiếp; **không giống hoàn toàn `docker stop`** vì không cung cấp cùng chuỗi quản lý thời gian chờ và cơ chế buộc dừng sau deadline. Nếu mục tiêu là shutdown bình thường, ưu tiên `docker stop`. Nếu cần kiểm tra crash recovery, có thể thử `docker kill --signal=KILL` trên container *lab* nhưng phải hiểu nó cắt ngang công việc và bỏ qua handler.

### 3.3. Grace period phải lớn hơn thời gian ứng dụng cần

Ước lượng sơ bộ:

```text
T_grace >= T_ngừng_nhận_việc_mới
         + T_xử_lý_việc_đang_chạy_tối_đa
         + T_flush_đóng_tài_nguyên
         + T_dự_phòng
```

Ví dụ, dịch vụ cần tối đa 2 giây để tách khỏi đường traffic, 12 giây cho request đang xử lý, 3 giây để đóng kết nối và 3 giây dự phòng: ngân sách khoảng **20 giây**. Hãy chọn grace period và timeout trong ứng dụng sao cho handler kết thúc *trước* thời hạn Docker buộc dừng.

Đây là **ước lượng phục vụ thiết kế**, không phải phép bảo đảm request sẽ kết thúc. Nếu có request không giới hạn thời gian, task treo, deadlock hoặc mạng ngắt, hệ thống cần timeout và cơ chế phục hồi tương ứng.

## 4. Thiết kế ứng dụng graceful shutdown theo trạng thái

Một ứng dụng dịch vụ nên có vòng đời rõ ràng:

```mermaid
stateDiagram-v2
    [*] --> Starting: Process bắt đầu
    Starting --> Ready: Đã kết nối dependency và khởi tạo
    Ready --> Draining: Nhận yêu cầu dừng
    Draining --> Closing: Không còn việc / hết deadline
    Closing --> Stopped: Đóng tài nguyên và exit
    Starting --> Failed: Lỗi khởi động
    Ready --> Failed: Crash / kill / host loss
    Draining --> Failed: Quá hạn hoặc bị kill
    Failed --> Recovering: Lần chạy sau
    Recovering --> Starting: Nạp trạng thái bền vững
```

### 4.1. Khởi động: chưa sẵn sàng thì chưa nhận traffic

Khi container `running`, tiến trình chính còn sống, nhưng ứng dụng có thể vẫn đang load cấu hình, chạy migration hoặc chờ database. Cần tách:

- **Liveness**: tiến trình có khả năng tiếp tục hoạt động hay đang bị treo?
- **Readiness**: dịch vụ *hiện tại* có thể nhận yêu cầu mới an toàn không?
- **Startup**: ứng dụng đã hoàn tất quá trình khởi tạo để bắt đầu phục vụ chưa?

Docker Engine có **HEALTHCHECK** và trường `healthcheck` của Compose để báo `starting`, `healthy` hoặc `unhealthy` tùy điều kiện. Healthcheck không tự cung cấp mọi ngữ nghĩa của readiness; một endpoint như `/readyz` là hợp đồng ở mức ứng dụng và tầng định tuyến cần đọc nó đúng cách.

> Docker Engine chỉ đặt container ở trạng thái `unhealthy` **không có nghĩa sẽ tự restart theo `--restart=always`**. Restart policy chủ yếu phản ứng với vòng đời tiến trình; nếu muốn điều phối lại dựa vào health/readiness, cần công cụ giám sát hoặc orchestrator hỗ trợ.

### 4.2. Nhận yêu cầu dừng: chuyển sang draining

Khi nhận SIGTERM, ứng dụng thường cần thực hiện các bước theo thứ tự:

1. Đặt cờ **shutting down** để từ chối công việc mới hoặc trả readiness `503`.
2. Dừng nhận request/message mới, tạm dừng poll từ queue hoặc ngừng cấp phát task.
3. Chờ các tác vụ đang xử lý hoàn thành trong deadline; nếu không thể xong, hủy có kiểm soát và để chúng được retry.
4. Ghi checkpoint, commit transaction, ack/nack theo nguyên tắc an toàn.
5. Đóng listener, kết nối DB/queue và flush những buffer có thể flush trong thời hạn.
6. Thoát tiến trình với exit code phản ánh kết quả dừng.

**Thứ tự rất quan trọng**: nếu tiếp tục nhận việc khi chuẩn bị đóng database, một request mới có thể bắt đầu và lập tức thất bại. Nếu ack message trước khi commit dữ liệu, công việc có thể bị mất sau crash. Nếu chờ vô hạn, Docker có thể buộc dừng trước khi ứng dụng cleanup.

### 4.3. Tín hiệu không tự ngắt mọi tác vụ

Một HTTP server có thể ngừng mở kết nối mới nhưng vẫn còn request đang chạy. Một worker có thể ngừng poll nhưng vẫn đang xử lý message đã nhận. Một thread hoặc goroutine có thể đang chờ I/O không có timeout. Handler nhận SIGTERM chỉ là **điểm bắt đầu** shutdown; mã ứng dụng phải truyền cancellation/deadline xuống các thành phần bên trong.

Với dịch vụ HTTP, dùng cơ chế graceful shutdown của framework để ngừng nhận kết nối mới và chờ request đang thực thi. Với job/worker, cần quyết định việc nào được hoàn thành, việc nào dừng và cách công việc quay trở lại queue.

### 4.4. Readiness và đường traffic cần cùng phối hợp

Đổi `/readyz` sang `503` không tự động chuyển traffic nếu bạn chạy Docker trên một host và publish cổng trực tiếp. Load balancer, reverse proxy hoặc orchestrator phải **thực sự sử dụng readiness** để ngừng gửi request mới. Có thể cần giai đoạn pre-drain hoặc chờ propagation trước khi đóng listener để những hệ thống này nhận ra thay đổi.

Trong Docker Compose đơn giản, `healthcheck` giúp quan sát tình trạng container nhưng không đồng nghĩa Compose sẽ tự xoay traffic qua replica khác theo readiness. Khi cần cập nhật không gián đoạn, phải thiết kế cả định tuyến, số replica, kết nối lâu, session và chiến lược rollout.

## 5. PID 1, entrypoint và chuyển tiếp tín hiệu

### 5.1. Vì sao Dockerfile ảnh hưởng đến SIGTERM?

Docker thường gửi stop signal đến **tiến trình chính của container (PID 1 trong PID namespace)**. Nếu đó không phải tiến trình ứng dụng và tiến trình cha không chuyển tiếp tín hiệu, ứng dụng có thể không biết rằng hệ thống đang yêu cầu dừng.

Ví dụ Dockerfile dễ gây vấn đề:

```dockerfile
# Shell-form khiến Docker chạy thông qua shell.
ENTRYPOINT /app/server
```

Tùy shell và cách chạy, tiến trình ứng dụng có thể trở thành **child process** của shell. Nếu shell PID 1 không forward stop signal cho child, thời gian dừng hết trước khi server nhận được cơ hội cleanup.

Ưu tiên **exec-form**:

```dockerfile
ENTRYPOINT ["/app/server"]
```

Trong trường hợp này, ứng dụng thường trở thành PID 1 và nhận stop signal trực tiếp. Khi cần wrapper script, sử dụng `exec` để thay thế shell bằng tiến trình chính:

```sh
#!/bin/sh
set -eu

# Các bước kiểm tra/chuẩn bị tối thiểu ở đây.
exec /app/server "$@"
```

Không chạy ứng dụng nền bằng `/app/server &` rồi để shell thoát nếu mục tiêu là cho Docker theo dõi trực tiếp vòng đời ứng dụng. Cũng không dùng `tail -f /dev/null` hoặc một vòng lặp vô hạn chỉ để “giữ container sống”: Docker cần theo dõi **tiến trình dịch vụ thật**.

### 5.2. PID 1 còn phải xử lý child process

Trong Linux, PID 1 có vai trò đặc biệt với tín hiệu và thu dọn child processes đã kết thúc. Nếu ứng dụng tự fork nhiều subprocess nhưng không `wait`/reap đúng cách, có thể phát sinh zombie processes.

Đối với workload có nhiều child process, cân nhắc:

- Sửa ứng dụng/wrapper để forward signal và thu dọn child đúng.
- Dùng `docker run --init` hoặc `init: true` trong Compose khi phù hợp. Docker sẽ đặt một init process nhỏ phía trước ứng dụng để hỗ trợ chuyển tiếp tín hiệu và reap orphaned children.
- Không giả định `--init` giải quyết lỗi nghiệp vụ hay thay thế graceful shutdown handler của server.

Nếu dùng init, container PID 1 có thể là init process thay vì binary ứng dụng; cần xác nhận đường forwarding tín hiệu và cách app nhận shutdown trên thực tế.

## 6. Ví dụ ứng dụng Go xử lý SIGTERM và HTTP drain

Ví dụ sau là một server nhỏ dùng **Go standard library**. Nó có `/readyz` để báo sẵn sàng, `/work` mô phỏng request kéo dài vài giây và bắt cả `SIGTERM` lẫn `SIGINT`. Khi nhận tín hiệu, server ngừng nhận request mới, chờ những request còn hoạt động tối đa 15 giây rồi thoát.

Tạo file `main.go` trong thư mục thử nghiệm **bên ngoài repository nội dung học tập** khi tự thực hành:

```go
package main

import (
    "context"
    "errors"
    "fmt"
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
        fmt.Fprintln(w, "ready")
    })

    mux.HandleFunc("/work", func(w http.ResponseWriter, r *http.Request) {
        select {
        case <-time.After(4 * time.Second):
            fmt.Fprintln(w, "work done")
        case <-r.Context().Done():
            log.Println("client cancelled request")
        }
    })

    srv := &http.Server{
        Addr:              ":8080",
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
    }

    // ListenAndServe chạy ở goroutine riêng; shutdown gọi từ main.
    serverErr := make(chan error, 1)
    go func() {
        log.Println("listening on :8080")
        serverErr <- srv.ListenAndServe()
    }()

    // SIGTERM là tín hiệu dừng mặc định trên Linux container.
    ctx, stop := signal.NotifyContext(
        context.Background(), os.Interrupt, syscall.SIGTERM,
    )
    defer stop()

    select {
    case <-ctx.Done():
        log.Println("shutdown requested")
        ready.Store(false)

        shutdownCtx, cancel := context.WithTimeout(
            context.Background(), 15*time.Second,
        )
        defer cancel()

        // Ngừng nhận connection mới và chờ request hiện tại.
        if err := srv.Shutdown(shutdownCtx); err != nil {
            log.Printf("graceful shutdown failed: %v", err)
            // Khi vượt deadline, đóng kết nối đang mở.
            _ = srv.Close()
        }
        log.Println("shutdown complete")
    case err := <-serverErr:
        if err != nil && !errors.Is(err, http.ErrServerClosed) {
            log.Fatalf("server error: %v", err)
        }
    }
}
```

**Cơ chế quan trọng của ví dụ:**

- `signal.NotifyContext` phát tín hiệu hủy khi ứng dụng nhận SIGTERM/SIGINT. Đây là signal của process; không phụ thuộc Docker SDK.
- `atomic.Bool` cho phép chuyển trạng thái readiness giữa các goroutine an toàn.
- `http.Server.Shutdown` ngừng tiếp nhận kết nối mới và đợi những HTTP request còn hoạt động. Nó **không tự đóng mọi kết nối nâng cấp** như WebSocket; ứng dụng dùng WebSocket, streaming, gRPC hoặc background worker phải thêm logic drain riêng.
- Request `/work` có thời lượng hữu hạn để thấy sự khác biệt giữa stop có kiểm soát và kill đột ngột.
- Nếu quá 15 giây, ứng dụng cưỡng bức đóng HTTP connections bằng `Close` trước khi thoát. Đây là giới hạn của chương trình, không phải lệnh Docker.
- Ví dụ phục vụ học tập, chưa có auth/TLS, tracing, rate limit hay cơ chế quản lý transaction của ứng dụng thật.

Có một điểm cần hiểu đúng: chương trình chuyển `ready=false` rồi gọi `Shutdown` gần như ngay sau đó. Trạng thái `503` vì vậy có thể chỉ tồn tại rất ngắn trước khi listener ngừng nhận request. Trong production, nếu dùng load balancer dựa trên readiness, nên triển khai **bước ngừng định tuyến/pre-drain riêng** trước khi đóng listener hoặc dùng lifecycle hook của orchestrator, không kỳ vọng ví dụ nhỏ này tự bảo đảm zero downtime.

### 6.1. Dockerfile để process Go nhận tín hiệu trực tiếp

Trong thư mục lab chứa `main.go`, tạo `Dockerfile`:

```dockerfile
# Chọn phiên bản Go/Alpine được tổ chức hỗ trợ khi sử dụng thực tế.
FROM golang:1.25-alpine AS build
WORKDIR /src
COPY main.go .
RUN CGO_ENABLED=0 go build -trimpath -o /out/server main.go

FROM alpine:3.21
RUN addgroup -S app && adduser -S -G app app
COPY --from=build /out/server /server
USER app
EXPOSE 8080
STOPSIGNAL SIGTERM
ENTRYPOINT ["/server"]
```

Giải thích:

- Multi-stage build giữ công cụ biên dịch khỏi image runtime.
- `CGO_ENABLED=0` tạo Go binary không phụ thuộc thư viện C cho ví dụ dùng standard library.
- `USER app` tránh chạy tiến trình ứng dụng với root trong container.
- `STOPSIGNAL SIGTERM` đặt rõ stop signal ở image, dù đây thường là giá trị mặc định cho Linux.
- Exec-form `ENTRYPOINT` giúp binary nhận stop signal trực tiếp.
- Image Alpine có BusyBox utilities, tiện kiểm thử healthcheck đơn giản; ứng dụng production cần pin/scan các base image theo quy trình chuỗi cung ứng.

Tag phiên bản trong ví dụ là **minh họa**. Khi thực hiện, chọn tag/build platform hợp lệ và được hỗ trợ trong môi trường của bạn; không dựa vào một tag mẫu như cam kết an toàn lâu dài.

Build và chạy trên **máy thử nghiệm đã cài Docker Engine**:

```bash
docker build -t signal-app:lab .

docker run -d \
  --name signal-app-lab \
  --stop-timeout 25 \
  --restart unless-stopped \
  -p 127.0.0.1:8080:8080 \
  signal-app:lab

docker logs signal-app-lab
curl http://127.0.0.1:8080/readyz
```

`--stop-timeout 25` đặt giới hạn Docker chờ khi dừng; code cho `Shutdown` tối đa 15 giây, để lại khoảng dự phòng trước khi Docker buộc dừng. Với dịch vụ thật, hãy điều chỉnh hai thời hạn dựa trên độ dài request và mục tiêu downtime, thay vì sao chép các con số minh họa.

### 6.2. Thử dừng khi một request đang chạy

Dùng **hai terminal** kết nối cùng Docker context.

Terminal A:

```bash
curl -v http://127.0.0.1:8080/work
```

Ngay khi request bắt đầu, tại terminal B:

```bash
docker stop --time 25 signal-app-lab

docker ps -a --filter name=signal-app-lab
docker logs --timestamps signal-app-lab
```

Nếu request `/work` còn thời gian trong giới hạn 15 giây, `Shutdown` có thể chờ handler trả response rồi tiến trình kết thúc. Nếu request đã xong trước khi bạn chạy `docker stop`, không thể quan sát tình huống “đang xử lý” từ lần thử đó; hãy chạy lại khi cần.

Trong trường hợp chương trình thoát bình thường, `docker inspect` thường cho biết exit code 0:

```bash
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}}' \
  signal-app-lab
```

Lần chạy tiếp theo có thể khởi động lại **cùng container**:

```bash
docker start signal-app-lab
curl http://127.0.0.1:8080/readyz
```

Không chạy `docker run --name signal-app-lab` thêm lần nữa khi tên này vẫn được container cũ sử dụng. Dọn môi trường khi hoàn tất:

```bash
docker stop signal-app-lab
docker rm signal-app-lab
```

### 6.3. Dùng Compose để khai báo grace period

Có thể diễn đạt cùng ý định trong `compose.yaml`:

```yaml
services:
  app:
    build: .
    image: signal-app:lab
    ports:
      - "127.0.0.1:8080:8080"
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 25s
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "wget", "-q", "-O", "/dev/null", "http://127.0.0.1:8080/readyz"]
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 5s
```

Ở đây `init: true` minh họa cách dùng init nhỏ để hỗ trợ signal forwarding và thu dọn child processes; ứng dụng Go đơn tiến trình vốn đã xử lý tín hiệu nên init không phải điều kiện bắt buộc. Healthcheck dùng `wget` từ Alpine/BusyBox **bên trong container**, do đó nếu thay image runtime bằng `scratch` hoặc image không chứa `wget`, cần đổi cách kiểm tra cho phù hợp.

```bash
docker compose config
docker compose up -d --build
docker compose ps
docker compose stop
docker compose down
```

Chỉ thực hiện các lệnh trên tại thư mục lab chứa đúng `compose.yaml`. `docker compose down` dừng và xóa container/network thuộc project Compose; các named volume có dữ liệu cần giữ phải được quản lý và backup riêng, không tùy tiện thêm `-v` để xóa volume.

**Giới hạn:** `stop_grace_period` cho thời gian dừng container; nó không tự thiết lập load balancer, replica khác, fencing hay chuyển dữ liệu sang host mới. Một Compose project một host vẫn có single point of failure.

## 7. Thiết kế worker/consumer dừng an toàn

HTTP server cần drain request, còn worker cần drain **công việc đã nhận**. Ví dụ một worker tiêu thụ message từ queue:

1. Poll message từ broker.
2. Thực hiện nghiệp vụ.
3. Lưu kết quả bền vững vào database.
4. Xác nhận đã xử lý (ack) với broker.

Nếu tiến trình chết sau bước 3 nhưng trước bước 4, broker có thể phát lại message. Nếu ack trước khi lưu kết quả và sau đó container chết, công việc có thể bị mất. Vì vậy, thiết kế phải gắn với **delivery semantics** của broker và trạng thái ứng dụng, không chỉ gọi `docker stop` đúng.

### 7.1. Tách ngừng nhận việc và xử lý việc đang chạy

Pseudo-code minh họa:

```text
on SIGTERM:
    stopping = true
    stop polling new messages
    set deadline for in-flight work

while application is running:
    if stopping:
        wait for in-flight jobs within deadline
        safely release/return unfinished jobs for retry
        close broker/database connections
        exit
    else:
        receive message with bounded timeout
        process message
        commit durable result
        ack message only after safe commit
```

Đây là **thuật toán khái niệm**, không phải một chương trình dùng trực tiếp cho mọi broker. Đối với Kafka, RabbitMQ, SQS hoặc queue do tổ chức xây dựng, cơ chế commit offset, ack, visibility timeout và redelivery khác nhau. Cần tuân thủ thứ tự và semantics của hệ thống đang dùng.

### 7.2. Idempotency: chạy lại không làm nhân đôi tác dụng

Giả sử message có `event_id=evt-001` yêu cầu cộng điểm thưởng cho khách hàng. Worker xử lý xong và commit điểm vào database nhưng crash trước khi ack; broker gửi lại message sau khi worker restart. Nếu cứ cộng điểm thêm lần nữa, số dư sai.

Thiết kế thường dùng:

- Gắn **event ID/idempotency key** ổn định cho mỗi tác vụ.
- Trong một transaction, kiểm tra/ghi nhận event ID đã xử lý và cập nhật dữ liệu nghiệp vụ; ràng buộc unique hoặc cơ chế đồng bộ của database tránh hai worker cùng xử lý trùng.
- Chỉ ack sau khi transaction thành công.
- Nếu message được phát lại, nhận diện ID đã hoàn tất và ack mà không lặp lại tác dụng.

Pseudo-code:

```text
for each message:
    begin database transaction
        if event_id not yet processed:
            update business data
            record processed_event(event_id) with UNIQUE constraint
    commit transaction
    acknowledge message
```

Cách kiểm tra/ghi cần có mức cô lập và ràng buộc phù hợp; chỉ làm `SELECT` rồi `INSERT` ở hai bước không bảo vệ concurrency có thể gặp race. Khi có tác dụng ngoài DB như gửi email/gọi API thanh toán, cần chiến lược **outbox**, idempotency key ở đối tác hoặc cơ chế đối soát. Không có `--restart` nào tự tạo bảo đảm exactly-once xuyên qua các hệ thống.

### 7.3. Job dài phải có checkpoint

Nếu một tác vụ batch xử lý 100.000 bản ghi và chỉ lưu tiến độ trong RAM, host mất ở bản ghi thứ 90.000 khiến job phải chạy lại từ đầu. Nên chia tác vụ thành đơn vị nhỏ, checkpoint ra cơ sở dữ liệu/object storage và bảo đảm lần chạy mới biết phần nào đã hoàn thành.

Checkpoint phải được commit đúng thời điểm, ví dụ cùng transaction với đầu ra nghiệp vụ nếu có thể. Nếu checkpoint đánh dấu hoàn thành **trước** khi dữ liệu chính bền vững, hệ thống có nguy cơ bỏ sót công việc sau crash.

## 8. Restart container và mất host là hai bài toán khác nhau

### 8.1. Restart policy giải quyết được gì?

Docker hỗ trợ các restart policy như `no`, `on-failure`, `always` và `unless-stopped`. Trong điều kiện phù hợp, daemon có thể thử chạy lại container đã kết thúc. Những policy này hữu ích cho lỗi tiến trình trên **cùng Docker host**, nhưng không đảm bảo phát hiện hoặc tự chuyển workload khi host đã biến mất.

| Cơ chế | Có thể làm | Không thể bảo đảm |
| --- | --- | --- |
| `docker restart TEN_CONTAINER` | Dừng rồi chạy lại cùng container theo lệnh người dùng | Cập nhật image/config hoặc chuyển sang host khác |
| `--restart=on-failure[:N]` | Thử lại khi PID 1 kết thúc với mã khác 0, theo giới hạn | Chạy lại khi hoàn thành mã 0, phục hồi mất host |
| `--restart=always` | Tự khởi chạy lại theo chính sách trên Engine, kể cả sau daemon restart | Tạo high availability đa host |
| `--restart=unless-stopped` | Tương tự always nhưng tôn trọng dừng thủ công qua daemon restart | Thay thế backup hoặc orchestration |
| Healthcheck | Báo trạng thái healthy/unhealthy cho hệ thống quan sát | Tự restart trên Docker Engine chỉ nhờ trạng thái unhealthy |

Các policy có quy tắc về thời điểm container được xem là đã chạy thành công và việc dừng thủ công. Không mặc định một container crash ngay khi khởi động sẽ được retry vô hạn như mong đợi. Khi cần xác định hành vi thật, kiểm tra `docker inspect`, `docker events`, log daemon và tài liệu của phiên bản Engine.

### 8.2. Host reboot có thể khác mất host hoàn toàn

Nếu host reboot có kiểm soát và quay trở lại, một số điều kiện phải đồng thời đúng để dịch vụ phục hồi:

1. Hệ điều hành và Docker daemon/VM được khởi động trở lại.
2. Image, volume, filesystem và network cần thiết vẫn truy cập được.
3. Restart policy hoặc công cụ triển khai khởi chạy lại container đúng ý định.
4. Ứng dụng khởi động, đọc trạng thái bền vững, kết nối dependency và đạt readiness.

Nếu host **mất vĩnh viễn**, hoặc disk chứa dữ liệu local không còn truy cập được, Docker Engine trên host đó không thể xử lý sự cố cho chính nó. Cần một host thay thế và cơ chế triển khai/điều phối phù hợp, ví dụ dịch vụ cluster orchestrator hoặc runbook failover. Chuyển container sang host khác còn phụ thuộc địa chỉ mạng, image, secrets, state, storage và dịch vụ bên ngoài.

### 8.3. Khi host chết, không có SIGTERM để chờ

Mất điện hoặc kernel panic có thể xảy ra mà ứng dụng không nhận bất kỳ tín hiệu nào. Mọi thiết kế chỉ ghi dữ liệu ở shutdown handler đều không đủ tin cậy. Để vượt qua tình huống này, cần:

- Ghi kết quả quan trọng vào durable storage **trong quá trình xử lý**, không đợi lúc dừng.
- Có transaction/ack/checkpoint đúng thứ tự.
- Thực hiện recovery, đối soát và xử lý lặp sau khi start.
- Thiết kế timeout và retry của client khi request đang xử lý bị cắt.
- Có backup và kịch bản phục hồi khi volume hoặc host không còn.

### 8.4. Volume không đồng nghĩa với high availability

Named volume giúp dữ liệu sống lâu hơn container trên cùng Docker host, nhưng **local Docker volume thường gắn với storage của host**. Khi container được chạy trên một host khác, volume cục bộ cũ không tự xuất hiện ở đó.

Đối với hệ thống cần failover nhiều host, cân nhắc dịch vụ lưu trữ ngoài/managed database, replicated storage hoặc network storage có đặc tính nhất quán và backup rõ ràng. Lựa chọn phải phù hợp với ứng dụng: việc cùng lúc mount một filesystem từ nhiều node không tự bảo đảm database có thể chạy an toàn đa writer.

## 9. Hợp đồng phục hồi của ứng dụng: startup, state, dependencies

### 9.1. Startup phải chịu được chạy lại

Một ứng dụng production có thể start nhiều lần qua deploy, restart policy hoặc failover. Startup nên:

- Đọc lại cấu hình và secret từ nguồn được quản lý.
- Thiết lập connection pools, kiểm tra dependency theo deadline và có retry/backoff phù hợp.
- Không thực hiện tác dụng nghiệp vụ không idempotent chỉ vì tiến trình start lại.
- Có cơ chế lock/leader election hoặc transaction nếu chỉ một worker được thực hiện một thao tác trên toàn hệ thống.
- Chỉ báo ready khi đã có thể xử lý request an toàn.

Ví dụ, việc tự động chạy migration database **ở mỗi replica khi start** có thể gây tranh chấp nếu migration không hỗ trợ chạy đồng thời. Nên xác định rõ cách tổ chức migration trong pipeline hoặc job chuyên biệt, với khóa và rollback phù hợp.

### 9.2. Ưu tiên giữ state ngoài vòng đời container

| Loại state | Nơi lưu phù hợp | Cần kiểm soát |
| --- | --- | --- |
| Request đang xử lý | RAM tạm thời + transaction/context | Deadline, retry client, idempotency key |
| Hồ sơ/tài khoản/đơn hàng | Database bền vững | Transaction, replication, backup, migration |
| File upload hoặc artifact | Object storage/volume được quản lý | Commit, quyền truy cập, checksum, backup |
| Job progress | DB/checkpoint store | Atomicity và khả năng tiếp tục |
| Queue message chưa ack | Message broker có durability phù hợp | Redelivery, visibility timeout, consumer group |
| Cache | Cache service hoặc bộ nhớ tái tạo được | TTL, eviction, warm-up; không coi cache là source of truth |
| Config/secret | Secret manager/config được quản lý | Không hardcode trong image, giới hạn quyền |

Docker writable layer chỉ phù hợp cho dữ liệu tạm chấp nhận mất khi container được thay. Những thông tin cần phục hồi phải có nơi lưu độc lập hơn vòng đời tiến trình/container; nếu đòi hỏi sống sót cả khi mất host, hãy kiểm tra rõ failure domain của nơi lưu.

### 9.3. Retry và timeout từ phía client

Trong lúc deploy hoặc failover, client có thể gặp `connection reset`, timeout hoặc HTTP 503. Retry có thể cải thiện khả năng phục hồi, nhưng chỉ an toàn với thao tác idempotent hoặc thao tác có cơ chế chống trùng. Với yêu cầu như thanh toán, không tự động POST lại vô điều kiện; sử dụng idempotency key và cơ chế truy vấn/truy vết kết quả.

Timeout quá dài khiến thread/connection bị giữ vô hạn; timeout quá ngắn gây thất bại giả khi ứng dụng đang hoàn tất công việc hợp lệ. Cần phối hợp deadline giữa client, gateway, service và database.

## 10. Thời gian dừng và cách triển khai phù hợp

### 10.1. Thiết kế budget theo lớp

Giả sử bạn cho Docker tối đa 30 giây để dừng ứng dụng:

| Giai đoạn | Ví dụ ngân sách | Ai chịu trách nhiệm? |
| --- | ---: | --- |
| Ngừng định tuyến công việc mới | 4 giây | Gateway/orchestrator + readiness |
| Drain request/job đang chạy | 18 giây | Ứng dụng/framework |
| Flush log, đóng connection/checkpoint | 4 giây | Ứng dụng và dependency |
| Dự phòng | 4 giây | Toàn bộ quy trình |
| **Tổng** | **30 giây** | Phải nhỏ hơn hoặc bằng grace period đã cấu hình |

Các con số chỉ minh họa. Nếu job có thể kéo dài hàng giờ, không hợp lý để tăng grace period lên hàng giờ mà không thiết kế checkpoint hoặc cơ chế tiếp tục từ tiến độ đã lưu. Nếu một request cần lâu hơn giới hạn shutdown, app phải có quy trình trả việc vào queue hoặc phát tín hiệu retry cho client.

### 10.2. Một instance không thể bảo đảm zero downtime

Ngay cả khi graceful shutdown đúng, nếu chỉ có **một container** phục vụ tất cả traffic, khi container dừng sẽ có khoảng không sẵn sàng cho request mới. Không thể dùng SIGTERM handler để tạo một replica thay thế chưa tồn tại.

Muốn giảm downtime khi deploy, thường cần nhiều instance, reverse proxy/load balancer biết readiness, rollout theo đợt, dữ liệu ngoài container và cơ chế chuyển traffic. Compose đơn lẻ không mặc nhiên cung cấp rolling update và rescheduling nhiều host như orchestrator.

### 10.3. Đừng dùng sleep cố định như cơ chế chính

Một script có `sleep 30` trước khi thoát có thể trì hoãn shutdown mà không bảo đảm request hoàn tất. Nên dùng signal handling, theo dõi in-flight requests và deadline thực tế. Khoảng chờ ngắn để load balancer nhận trạng thái readiness chỉ hữu ích khi đã hiểu healthcheck interval, propagation và định tuyến trong môi trường.

## 11. Quan sát và chẩn đoán khi container dừng bất thường

### 11.1. Các lệnh kiểm tra cơ bản

```bash
# Xem tất cả container, kể cả đã dừng.
docker ps -a

# Trạng thái, mã thoát, OOM và số lần restart.
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}' \
  TEN_CONTAINER

# Kiểm tra giới hạn thời gian dừng và stop signal đã cấu hình.
docker inspect --format \
  'stopTimeout={{.HostConfig.StopTimeout}} stopSignal={{.Config.StopSignal}}' \
  TEN_CONTAINER

# Log với timestamp.
docker logs --timestamps --tail 100 TEN_CONTAINER

# Theo dõi các sự kiện Docker cho container.
docker events --filter container=TEN_CONTAINER
```

`TEN_CONTAINER` là tên/ID thật. `docker events` theo dõi liên tục đến khi người dùng ngắt. Trường stop timeout/signal có thể rỗng hoặc cho giá trị mặc định tùy cấu hình image/Engine; cần kiểm tra đồng thời Dockerfile và tham số chạy.

Các dấu hiệu cần phân biệt:

- `exit=0` sau một lần stop có kiểm soát: có thể là ứng dụng cleanup rồi thoát bình thường.
- `exit=137`: thường liên quan bị kết thúc bởi `SIGKILL`, nhưng **không kết luận chắc là OOM** nếu chưa xem `OOMKilled` và ngữ cảnh.
- `OOMKilled=true`: kiểm tra memory limit, memory leak, số worker/concurrency và RAM/swap của host.
- `restarts` tăng liên tục: có thể crash loop hoặc ứng dụng thiếu dependency. Restart policy chỉ giúp thử lại, không sửa lỗi.
- Không thấy log shutdown: có thể do signal chưa đến ứng dụng, PID 1 xử lý sai, process bị kill tức thì hoặc host mất.

### 11.2. Bảng tình huống và cách xử lý

| Triệu chứng | Khả năng liên quan | Kiểm tra tiếp |
| --- | --- | --- |
| `docker stop` chờ đến hạn rồi container bị kill | Handler không nhận SIGTERM, request treo, grace period quá ngắn | Dockerfile exec-form, PID 1, ứng dụng logs, in-flight requests |
| Client thấy 502/503 lúc deploy | Traffic vẫn gửi đến instance đang drain hoặc không có replica sẵn | Readiness, LB, rollout order, connection draining |
| Container tự chạy lại nhưng job bị xử lý trùng | Crash sau commit trước ack hoặc retry không idempotent | Transaction, ack, event IDs, outbox |
| Sau restart mất file vừa ghi | File nằm ở writable layer bị thay/xóa hoặc chưa fsync/commit | Volume/DB/storage, backup, tính bền vững |
| Service không phục hồi sau khi host reboot | Docker daemon không tự chạy, policy/volume/network chưa phù hợp | Trạng thái daemon, restart policy, dependency |
| Host chết hoàn toàn và service không lên ở host mới | Không có orchestrator/failover; state gắn host cũ | HA plan, registry, secrets, replicated storage |
| `docker ps` báo Up nhưng HTTP không truy cập được | Tiến trình sống nhưng không ready, bind sai, firewall | Health/readiness, app log, port mapping |
| Container liên tục bị OOM kill | Bộ nhớ giới hạn quá thấp, leak hoặc tải vượt thiết kế | `OOMKilled`, `docker stats`, profiling/tài nguyên |

### 11.3. Log và tracing phải tồn tại qua sự cố

Khi host bị hỏng, log chỉ nằm trên host cũng có thể mất. Với workload cần điều tra sau sự cố, đưa log/metrics/traces về hệ thống tập trung và gắn request ID/job ID để đối chiếu. Khi shutdown, có thể flush bộ đệm telemetry trong deadline, nhưng vẫn thiết kế để chấp nhận một phần telemetry không được gửi khi `SIGKILL` hoặc mất host.

Tránh ghi secret, token hoặc dữ liệu nhạy cảm vào log. Việc triển khai log tập trung cũng cần giới hạn quyền và chính sách lưu giữ.

## 12. Kịch bản kiểm thử và tiêu chí nghiệm thu

Một thiết kế graceful shutdown chỉ nên được coi là đáng tin khi đã thử dưới các tình huống phù hợp. Thực hiện trên môi trường thử nghiệm được phép tác động; **không dừng Docker daemon hay host production** để thử nghiệm bài này.

| Kịch bản | Cách thử trong lab | Kỳ vọng |
| --- | --- | --- |
| Dừng khi không có request | `docker stop --time 25 signal-app-lab` | Có log shutdown và container thoát trong hạn |
| Dừng khi `/work` đang xử lý | Dùng hai terminal như mục 6.2 | Request có cơ hội hoàn tất trong deadline; server dừng nhận việc mới |
| Dừng với grace period rất ngắn | Tạo container lab riêng với timeout thấp | Nhìn được rủi ro bị buộc kill; không dùng kết quả để kết luận ứng dụng an toàn |
| Kill không báo trước | Trên container lab có `--restart=no`, gửi `SIGKILL` | Không có log cleanup; recovery dựa vào trạng thái bền vững |
| Container crash/restart | Cho một job test thoát nonzero, dùng policy phù hợp | Kiểm tra exit code, restart count, idempotency |
| Khởi động khi dependency chưa ready | Delay database/queue trong lab | Ứng dụng không báo ready sai; retry có giới hạn |
| Phát lại message sau crash | Commit DB rồi mô phỏng crash trước ack | Message phát lại nhưng không gây tác dụng nghiệp vụ trùng |
| Mất kết nối storage/network | Ngắt phụ thuộc trong môi trường thử | Có timeout, cảnh báo, retry/backoff và trạng thái nhất quán |
| Host reboot/mất host | Chỉ dùng VM/host lab riêng, có kế hoạch khôi phục | Biết khác biệt giữa restart cùng host và failover sang host khác |

### 12.1. Thử SIGKILL trên container lab riêng

Để thấy không phải lúc nào shutdown hook cũng được chạy, hãy dùng container **không tự restart** và không chứa dữ liệu quan trọng:

```bash
docker run -d \
  --name signal-kill-lab \
  --restart=no \
  -p 127.0.0.1:8081:8080 \
  signal-app:lab

# Đọc log trước khi kill.
docker logs --tail 10 signal-kill-lab

# Chỉ thực hiện trên container lab vừa tạo.
docker kill --signal=KILL signal-kill-lab

docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}}' \
  signal-kill-lab

docker logs --tail 20 signal-kill-lab
docker rm signal-kill-lab
```

Sau `SIGKILL`, Go server không có cơ hội ghi thông báo `shutdown requested` cho lần dừng đó. Đây là lý do không thể chỉ dựa vào callback nhận SIGTERM để bảo vệ state nghiệp vụ.

### 12.2. Kiểm thử mất host đòi hỏi môi trường độc lập

Trên một máy ảo lab riêng, có thể thiết kế bài thử:

1. Chạy container có trạng thái lưu ở durable database/queue bên ngoài VM.
2. Tạo công việc và ghi nhận mã định danh/tiến độ.
3. Giả lập VM bị mất đột ngột theo công cụ lab có quyền điều khiển; **không chạy lệnh dừng host thật**.
4. Đưa workload lên VM khác bằng quy trình đã chuẩn bị.
5. Kiểm tra phục hồi service, tính đúng dữ liệu, retry không trùng và thời gian gián đoạn.

Nếu không có host thứ hai hay cơ chế lưu trữ bên ngoài, bài thử có thể chứng minh hệ thống **chưa hỗ trợ failover**, không cần coi đó là lỗi riêng của Docker. Docker Engine một host không tự tạo hạ tầng dự phòng.

### 12.3. Tiêu chí hoàn thành đề xuất

Trước khi coi một ứng dụng sẵn sàng triển khai, có thể yêu cầu:

- Tiến trình chính thực sự nhận stop signal; không có shell wrapper nuốt SIGTERM.
- Có deadline shutdown nhỏ hơn grace period của Docker/Compose.
- Không nhận công việc mới khi draining; request/job đang thực thi được hoàn tất hoặc retry an toàn.
- Startup/readiness/healthcheck phản ánh trạng thái ứng dụng, không chỉ tồn tại PID.
- Dữ liệu cần phục hồi được ghi bền vững; hoạt động nghiệp vụ quan trọng idempotent.
- Trường hợp `SIGKILL`, OOM và mất host đã có cơ chế recovery, backup hoặc failover phù hợp mức yêu cầu.
- Có log, metrics, cảnh báo cho shutdown lâu, crash loop, OOM và phục hồi thất bại.

## 13. Câu hỏi tự kiểm tra và bài tập thiết kế

1. Tại sao chỉ dùng `docker stop` và SIGTERM handler chưa đủ để bảo vệ dữ liệu khi host mất điện?
2. Khi Docker hết thời hạn chờ, tín hiệu nào thường được dùng để buộc kết thúc Linux container? Ứng dụng có thể bắt tín hiệu đó không?
3. Vì sao `ENTRYPOINT ["/app/server"]` thường phù hợp hơn shell-form `ENTRYPOINT /app/server` khi cần forward SIGTERM?
4. Một API trả readiness 503 khi draining đã đủ đảm bảo không còn request gửi tới container chưa? Thành phần nào phải phối hợp?
5. Nếu request có thể kéo dài 45 giây nhưng grace period chỉ 20 giây, cần thay đổi thiết kế nào?
6. Vì sao `docker run --restart=always` không tạo high availability nếu host bị mất vĩnh viễn?
7. Named volume cục bộ tồn tại qua việc thay container có đồng nghĩa dữ liệu truy cập được từ host khác không?
8. Với worker xử lý message, vì sao ack phải đi sau commit trạng thái bền vững?
9. Nếu worker crash sau commit nhưng trước ack, điều gì có thể xảy ra và idempotency xử lý ra sao?
10. Vì sao một container `running` có thể vẫn không ready?
11. Nếu `docker inspect` báo exit code 137, cần kiểm tra thêm bằng chứng nào trước khi quy lỗi OOM?
12. Vì sao phải kiểm tra cả retry phía client và idempotency phía server khi thiết kế phục hồi request thanh toán?

**Bài tập vận dụng:** Giả sử có một API Java nhận đơn hàng, một worker đọc queue và PostgreSQL. Thiết kế kế hoạch dừng và phục hồi gồm: (a) tín hiệu/timeout cho API và worker; (b) cách ngừng nhận việc mới; (c) giao dịch và idempotency key; (d) nơi lưu dữ liệu/backup; (e) readiness; (f) trường hợp VM chứa Docker Engine mất vĩnh viễn; (g) các phép thử xác nhận không mất và không xử lý lặp đơn hàng. Giải thích những trách nhiệm thuộc **ứng dụng**, **Docker Engine** và **hạ tầng điều phối/lưu trữ**.

**Ghi nhớ:** Thiết kế cho SIGTERM giúp ứng dụng dừng có kiểm soát; thiết kế cho SIGKILL và mất host buộc ứng dụng lưu trạng thái bền vững, idempotent và có quy trình khôi phục. Docker restart policy có thể giúp khởi chạy lại tiến trình trên cùng host, còn tính sẵn sàng sau sự cố host phụ thuộc kiến trúc nhiều thành phần, storage, routing, backup và orchestration.

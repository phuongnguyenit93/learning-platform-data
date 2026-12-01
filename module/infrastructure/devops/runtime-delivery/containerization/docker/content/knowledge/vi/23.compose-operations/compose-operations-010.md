# Truyền tín hiệu, thời gian dừng và chính sách restart trong Compose

## 1. Tại sao dừng container không đơn giản là “tắt tiến trình”?

Trong Docker Compose, thao tác triển khai phiên bản mới, dừng một service, hạ toàn bộ project hoặc xử lý tiến trình lỗi đều ảnh hưởng tới **vòng đời process bên trong container**. Một API có thể đang phục vụ HTTP, một worker đang xử lý job, hoặc database đang flush dữ liệu. Nếu container bị chấm dứt đột ngột, request có thể dở dang, job có thể bị xử lý lại và dữ liệu có thể cần recovery.

Ba nhóm thiết lập thường bị nhầm với nhau:

1. **Tín hiệu dừng**: khi muốn dừng container, Docker gửi signal gì tới tiến trình chính? Trong Compose dùng `stop_signal`.
2. **Thời gian dừng**: sau signal đầu tiên, Docker đợi bao lâu trước khi buộc chấm dứt nếu process chưa thoát? Trong Compose dùng `stop_grace_period`.
3. **Chính sách restart**: sau khi process/container kết thúc, có cần tạo lại tiến trình container theo điều kiện nào? Trong Compose dùng `restart`.

Chúng phục vụ ba quyết định khác nhau. **Tăng `stop_grace_period` không làm container tự restart**; **đặt `restart: always` không bảo đảm ứng dụng có graceful shutdown**; **đổi `stop_signal` không thay thế việc ứng dụng xử lý tín hiệu đúng cách**.

```mermaid
flowchart TD
    U["Compose stop / down hoặc container termination"] --> S["Docker gửi stop signal tới PID 1"]
    S --> H{"Ứng dụng xử lý signal và thoát trước deadline?"}
    H -->|"Có"| G["Graceful exit; ghi log, đóng kết nối, dọn dẹp"]
    H -->|"Không"| K["Quá stop timeout: buộc dừng (SIGKILL trên Linux)"]
    E["Process tự lỗi, thoát bất thường"] --> R{"Restart policy có cho phép restart?"}
    R -->|"Có"| A["Docker Engine thử restart theo policy"]
    R -->|"Không"| X["Container ở trạng thái exited"]
    G -. "Dừng thủ công được xử lý theo policy riêng" .-> R
```

Sơ đồ mang tính khái niệm: đường đi của **lệnh dừng chủ động** không giống tình huống **process tự crash**. Khi người vận hành dừng container bằng Docker/Compose, Docker Engine có cơ chế ngăn restart ngay lập tức theo restart policy; không được coi thao tác stop là một lần crash cần tự phục hồi.

**Mục tiêu bài học:** giải thích signal và PID 1, định dạng YAML của `stop_signal`/`stop_grace_period`/`restart`, kiểm chứng bằng lab Python và Alpine, phân biệt restart tự động với lệnh `docker compose restart`, và xây runbook shutdown/recovery phù hợp với hệ thống Docker Engine, Dockerfile và Compose.

## 2. Tín hiệu trên Linux và tiến trình PID 1 của container

Trên Linux, tiến trình có thể nhận **signals** do kernel hoặc tiến trình khác gửi. Những tín hiệu cần biết khi vận hành Docker:

| Signal | Ý nghĩa thông dụng | Điều cần nhớ |
|---|---|---|
| `SIGTERM` | Yêu cầu tiến trình kết thúc một cách có kiểm soát | Có thể đăng ký handler để dừng nhận việc mới, flush và đóng kết nối |
| `SIGINT` | Ngắt tiến trình; thường gắn với Ctrl+C ở terminal | Ứng dụng có thể xử lý khác `SIGTERM` |
| `SIGQUIT` | Yêu cầu thoát; một số runtime dùng để tạo diagnostic dump | Semantics phụ thuộc ứng dụng; không đổi tùy tiện |
| `SIGHUP` | Theo truyền thống có thể báo terminal ngắt hoặc yêu cầu reload | Không phải runtime nào cũng dùng để reload config |
| `SIGUSR1`/`SIGUSR2` | Tín hiệu dành cho ứng dụng tự định nghĩa | Chỉ dùng khi tài liệu ứng dụng quy định |
| `SIGKILL` | Kernel chấm dứt ngay, process không bắt/ignore được | Không có cơ hội chạy cleanup handler |

Trong một container Linux điển hình, tiến trình khởi chạy chính là **PID 1 trong PID namespace của container**. Docker hướng tín hiệu dừng tới tiến trình chính của container (hoặc init/shim được cấu hình thích hợp).

### 2.1. Vì sao PID 1 đặc biệt?

Tiến trình PID 1 trong Linux có những đặc điểm xử lý signal mặc định khác tiến trình thường, và có trách nhiệm liên quan tới các tiến trình con. Một số chương trình chạy như PID 1 không xử lý `SIGTERM` theo cách mà tác giả kỳ vọng; một số ứng dụng tạo nhiều child processes nhưng không thu gom zombie processes hoặc không chuyển tiếp tín hiệu cho con.

Điều đó có thể khiến:

- `docker compose stop` đợi đủ timeout rồi container mới bị kill.
- Worker tiếp tục giữ job/connection dù đã nhận yêu cầu shutdown.
- Shell wrapper nhận signal nhưng tiến trình server con không biết cần dừng.
- Process con sống dở dang hoặc cleanup không chạy.

**Cơ chế Compose không tự sửa lỗi xử lý signal của ứng dụng.** Cần bảo đảm đúng tiến trình nhận signal và có shutdown handler phù hợp.

### 2.2. Exec form và shell form

Trong Dockerfile, dạng exec thường rõ ràng hơn cho process chính:

```dockerfile
# Thường nên dùng cho service chính:
CMD ["python", "-u", "/app/server.py"]

# Dạng shell cần hiểu ai là PID 1 và ai nhận tín hiệu:
# CMD python -u /app/server.py
```

Với shell wrapper, nếu cần setup trước khi chạy, dùng `exec` để thay thế shell bằng process ứng dụng:

```sh
#!/bin/sh
set -e
# Thực hiện chuẩn bị không phá hoại tại đây.
exec python -u /app/server.py
```

Nếu thiếu `exec`, shell có thể là PID 1 và không chuyển tiếp toàn bộ signal xuống process con. Với shell form trong Compose, hành vi phụ thuộc cách `command` và `entrypoint` thực sự được kết hợp; **Compose `command` dạng string không mặc nhiên được chạy qua Dockerfile `SHELL`** như nhiều người tưởng. Khi cần shell, hãy gọi tường minh `sh -c` và kiểm soát `exec`.

Ví dụ Compose:

```yaml
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-u", "/app/server.py"]

  prepared_api:
    image: python:3.13-alpine
    command:
      - sh
      - -c
      - "echo startup; exec python -u /app/server.py"
```

Đây là ví dụ về cách truyền command; cần có file `server.py` trong image hoặc mount đúng đường dẫn mới chạy được.

### 2.3. Khi nào cần một init process?

Compose hỗ trợ `init: true` để chạy một tiến trình init nhỏ bên trong container, khi nền tảng hỗ trợ:

```yaml
services:
  worker:
    image: example/worker:1
    init: true
```

Init giúp chuyển tiếp tín hiệu và thu gom một số tiến trình con theo khả năng triển khai. Nó **không tự biến một ứng dụng không hỗ trợ graceful shutdown thành ứng dụng graceful**. Process chính vẫn cần xử lý tín hiệu, đóng tài nguyên và ngừng nhận việc mới.

## 3. `stop_signal`: chọn tín hiệu yêu cầu dừng

Mặc định, Docker thường gửi `SIGTERM` khi dừng Linux container, trừ khi image hoặc cấu hình container có stop signal khác. Dockerfile có thể khai báo `STOPSIGNAL`; Compose có `stop_signal` ở cấp service để ghi đè signal dừng dùng cho container được tạo theo service đó.

```yaml
services:
  api:
    image: example/api:1
    stop_signal: SIGTERM
```

Ví dụ một ứng dụng có tài liệu yêu cầu `SIGQUIT` để graceful quit:

```yaml
services:
  api:
    image: example/api:1
    stop_signal: SIGQUIT
```

**Không sao chép `SIGQUIT` như mặc định an toàn cho mọi ngôn ngữ.** Với chương trình này, `SIGQUIT` có thể kích hoạt shutdown; với chương trình khác, nó có thể kết thúc bất thường hoặc tạo core dump. Hãy dựa vào contract và thử nghiệm của application runtime.

### 3.1. Luồng đi của signal

```mermaid
sequenceDiagram
    participant O as Operator / Compose
    participant E as Docker Engine
    participant P as PID 1 trong container
    participant W as Process/worker con
    O->>E: docker compose stop api
    E->>P: stop_signal (thường SIGTERM)
    P->>W: Ngừng nhận job mới / chuyển tiếp signal nếu cần
    W-->>P: Hoàn thành hoặc checkpoint công việc
    P->>P: Đóng pool, flush state, cleanup
    P-->>E: Exit
    E-->>O: Stop hoàn tất
```

Luồng lý tưởng là PID 1 xử lý signal, cho các tác vụ đang chạy đủ thời gian phù hợp, đóng kết nối và thoát. Nếu không thoát trong khoảng chờ, Docker chuyển sang bước buộc dừng theo cơ chế runtime.

### 3.2. `docker compose kill` có khác `stop` không?

Có:

- `docker compose stop` yêu cầu stop có kiểm soát và đợi quá trình dừng theo timeout.
- `docker compose kill` gửi tín hiệu trực tiếp tới container, mặc định thường là `SIGKILL`. Có thể chỉ rõ signal bằng tùy chọn `-s` khi ứng dụng hỗ trợ.

```bash
# Chỉ minh họa cú pháp trên container lab do bạn sở hữu:
docker compose stop api

# Gửi signal trực tiếp, không phải quy trình stop graceful có deadline:
# docker compose kill -s SIGUSR1 api
```

Không dùng `kill` để giả lập cleanup thông thường trong production. Một signal tùy chọn có thể gây tác dụng phụ hoặc làm process kết thúc bất ngờ. Với `SIGKILL`, process không thể chạy cleanup handler.

## 4. `stop_grace_period`: cho ứng dụng thời gian hoàn tất công việc

Compose có thể khai báo:

```yaml
services:
  api:
    image: example/api:1
    stop_signal: SIGTERM
    stop_grace_period: 30s
```

`stop_grace_period` là **khoảng chờ** giữa yêu cầu dừng lịch sự và việc buộc chấm dứt container nếu process chưa thoát. Trên Linux container, quy trình phổ biến là:

1. Docker gửi stop signal đã cấu hình tới tiến trình chính.
2. Docker đợi trong grace period.
3. Nếu process thoát kịp, quá trình dừng hoàn tất bình thường.
4. Nếu process chưa thoát, Docker buộc dừng (thường bằng `SIGKILL`), khiến cleanup đang chạy bị cắt ngang.

Theo Compose specification, giá trị mặc định của `stop_grace_period` thường là **10 giây** khi không khai báo. Giá trị mặc định thực tế cũng có thể chịu ảnh hưởng tùy nền tảng và cách CLI/Engine gọi thao tác stop; nên khai báo tường minh cho workload quan trọng.

```mermaid
flowchart LR
    A["T0: gửi SIGTERM"] --> B["Grace period"]
    B --> C{"Process đã thoát?"}
    C -->|"Có"| D["Stopped graceful"]
    C -->|"Chưa, hết timeout"| E["SIGKILL / force stop"]
```

### 4.1. Cách viết khoảng thời gian

```yaml
services:
  fast:
    image: example/fast:1
    stop_grace_period: 3s
  slow:
    image: example/slow:1
    stop_grace_period: 1m30s
```

Compose chấp nhận duration theo cú pháp được hỗ trợ; các giá trị `3s` và `1m30s` minh họa thời gian chờ. Giá trị cần dựa trên công việc thực: request timeout, thời gian hoàn tất job, transaction checkpoint, shutdown của connection pool và thời hạn hạ tầng cho phép.

**Đặt 120 giây không bảo đảm ứng dụng sẽ hoàn thành việc dở dang** nếu chương trình bỏ qua signal, mắc kẹt I/O hoặc không có chính sách drain. Đồng thời, đặt grace period quá dài có thể khiến rollout và dừng host kéo dài.

### 4.2. Thời hạn dừng ở các lớp khác nhau

Trong vận hành có thể tồn tại:

- `stop_grace_period` trong Compose service.
- Tùy chọn timeout của lệnh `docker compose stop -t ...` hoặc `docker compose down -t ...` khi phiên bản CLI hỗ trợ.
- Thời hạn dừng do Docker Engine, container runtime hoặc orchestrator áp dụng.
- Thời gian deregister khỏi reverse proxy/load balancer, thời hạn kết thúc job và external lease.

Không mặc định mọi lớp dùng cùng một timeout. Khi chỉ định timeout tường minh trên CLI, hãy kiểm tra cách phiên bản Compose đang sử dụng áp dụng nó thay vì dự đoán nó sẽ cộng thêm vào `stop_grace_period`.

### 4.3. Khác nhau giữa thời gian chờ và thời gian chạy shutdown handler

Nếu app cần tối đa 20 giây để flush dữ liệu mà Compose chỉ chờ 5 giây, handler có thể bắt đầu nhưng bị `SIGKILL` khi chưa hoàn thành. Ngược lại, app chỉ cần 2 giây nhưng được cấu hình grace 60 giây sẽ **không bị buộc phải chờ đủ 60 giây**: khi process tự thoát, lệnh stop có thể kết thúc sớm.

Đừng suy luận từ một lần `docker compose stop` nhanh rằng giá trị `stop_grace_period` đang sai. Đo thời gian shutdown thực tế qua log/timestamp và exit status.

## 5. `restart`: khi nào Engine tự khởi động lại container?

Compose service có thuộc tính `restart` để cấu hình **Docker container restart policy**:

```yaml
services:
  api:
    image: example/api:1
    restart: unless-stopped
```

Những giá trị phổ biến:

| Giá trị `restart` | Hành vi chính khi process thoát | Dùng khi nào |
|---|---|---|
| `"no"` | Không tự restart bởi policy này | Task chạy một lần, job/lab, hoặc nền tảng khác quản lý lifecycle |
| `always` | Tự restart container sau khi kết thúc, kể cả exit code 0 trong điều kiện policy áp dụng | Daemon dài hạn cần giữ container hoạt động |
| `on-failure` | Restart khi process thoát với mã khác 0, theo khả năng/điều kiện policy | Job/daemon cần thử phục hồi lỗi crash |
| `"on-failure:3"` | Giới hạn số lần restart do exit khác 0 theo chính sách Docker hỗ trợ | Tránh lặp lỗi vô hạn trong một số workload |
| `unless-stopped` | Tương tự `always` nhưng tôn trọng trạng thái dừng thủ công khi Docker daemon được khởi động lại | Dịch vụ nền với yêu cầu không tự bật lại sau stop chủ động |

**Chú ý YAML:** nên viết `restart: "no"` trong file mẫu để tránh việc một số parser YAML hiểu từ `no` thành boolean. Tương tự, `"on-failure:3"` nên được quote rõ ràng.

### 5.1. `always` và `unless-stopped` khác nhau ở lần khởi động lại daemon

Docker áp dụng quy tắc riêng cho container **bị dừng thủ công** bằng `docker stop` hoặc `docker compose stop`. Khi đã dừng thủ công, restart policy không được dùng để lập tức “đánh nhau” với thao tác stop. Sự khác biệt đáng quan tâm:

- `always`: khi Docker daemon khởi động lại, container đã dừng thủ công có thể được bật lại theo chính sách.
- `unless-stopped`: container đã dừng thủ công thường **giữ trạng thái stopped** cả khi daemon khởi động lại.
- `on-failure` không phải cơ chế tự khôi phục container do daemon restart như `always`; nó dựa trên lỗi exit theo policy.

Các hành vi trên phải được kiểm chứng trong hệ thống/Engine version thực tế, đặc biệt khi dùng Desktop VM, daemon remote hoặc các công cụ điều phối khác.

### 5.2. Manual stop không phải crash

Nếu bạn chạy:

```bash
docker compose stop api
```

thì Engine nhận biết đây là lệnh dừng chủ động. **Không nên kỳ vọng `restart: always` khiến container bật lại tức thì ngay sau `stop`**. Khi cần chạy lại:

```bash
docker compose start api
```

Để áp dụng **thay đổi cấu hình Compose**, `docker compose up -d` thường phù hợp hơn `start` vì `start` chỉ khởi động container đã được tạo.

### 5.3. Exit code, restart policy và restart loop

Một tiến trình có thể kết thúc:

| Kết quả | Ví dụ | Ảnh hưởng đến `on-failure` |
|---|---|---|
| Exit 0 | Job hoàn thành bình thường | Không restart theo `on-failure` |
| Exit 1 hoặc 42 | App crash hoặc phát hiện lỗi không xử lý được | Có thể restart theo policy |
| Exit do signal | Phụ thuộc tín hiệu, cơ chế stop và cách process xử lý | Phải phân biệt lệnh dừng chủ động với crash |
| Bị OOM killed | Kernel/container runtime kết thúc tiến trình do giới hạn memory | Có thể khiến container thoát bất thường, cần xem OOM và policy |

Không suy luận chỉ từ **mã exit** rằng nguyên nhân luôn là ứng dụng. Trên Linux, exit code kiểu **137** thường gắn với `SIGKILL` (128 + signal 9), nhưng có thể do stop timeout, lệnh kill, OOM hoặc tác động ngoài dự kiến. Dùng `docker inspect` và logs để phân biệt.

Docker Engine còn có quy tắc giám sát một container sau khi process đã chạy đủ lâu (thường nhắc tới ngưỡng khoảng 10 giây) trước khi restart policy có hiệu lực đầy đủ, nhằm tránh một số vòng lặp khởi động thất bại cực nhanh. Bài lab chủ động giữ process khoảng 12 giây trước khi thoát lỗi để dễ thấy cơ chế restart; kết quả vẫn phụ thuộc Engine/runtime thực.

### 5.4. Restart policy không phải self-healing hoàn chỉnh

`restart: always` **không** tự bảo đảm:

- Ứng dụng có thể phục vụ request (readiness) sau khi process chạy.
- Container sẽ restart khi healthcheck chuyển thành `unhealthy` nhưng process chưa thoát.
- Dependency đã sẵn sàng hoặc database schema phù hợp.
- Container đã bị `docker compose down` **xóa** sẽ được Engine tự tạo lại.
- Dữ liệu, job hoặc side effects sẽ được bảo toàn nếu process bị crash giữa chừng.

Muốn hệ thống sẵn sàng cao cần readiness/health probes, timeout/retry, idempotency, giám sát và chiến lược triển khai phù hợp.

## 6. Ma trận thao tác Compose và hiệu ứng lên process

| Thao tác | Tín hiệu/quy trình phổ biến | Container sau thao tác | Restart policy có tác dụng thế nào? |
|---|---|---|---|
| `docker compose stop api` | Gửi stop signal, chờ grace rồi force kill nếu cần | **Stopped**, vẫn còn metadata | Dừng thủ công; không lập tức tự bật lại |
| `docker compose start api` | Khởi động container đã tồn tại | Running nếu startup thành công | Policy vẫn áp dụng cho các lần process thoát sau đó |
| `docker compose restart api` | Stop và start lại container hiện có | Running nếu thành công | **Lệnh chủ động**, khác engine auto-restart sau crash |
| `docker compose down` | Dừng service, tháo và xóa container/network thuộc project | Container **không còn** | Policy không tự tạo lại container đã bị xóa |
| `docker compose kill api` | Mặc định force kill, không chờ cleanup như stop | Process bị kết thúc | Không dùng như biện pháp shutdown graceful |
| `docker compose up -d` | Tạo/khởi động hoặc recreate khi cấu hình thay đổi | Running theo cấu hình mới | Áp dụng `restart` của container mới |
| Process tự thoát lỗi | Kernel/Engine ghi nhận exit bất thường | Exited hoặc được restart | Áp dụng `on-failure`/`always`/... theo policy |
| Healthcheck báo unhealthy | Probe không đạt, process có thể vẫn chạy | Running nhưng unhealthy | Docker Engine thông thường **không** auto-restart chỉ vì unhealthy |

### 6.1. `docker compose restart` không áp dụng mọi thay đổi YAML

Sau khi sửa `restart`, `stop_signal`, `stop_grace_period`, environment hoặc command trong `compose.yaml`, chạy `docker compose restart` có thể **không tạo lại container để áp dụng đầy đủ cấu hình mới**.

Quy trình phù hợp hơn là:

```bash
docker compose config
docker compose up -d
docker compose ps -a
```

Compose có thể recreate các service có cấu hình hoặc image khác, tùy trạng thái và tùy chọn. Cần kiểm tra hiệu lực bằng `docker inspect`, không coi một lần restart process là rollout cấu hình mới.

### 6.2. Phân biệt `restart` service với `depends_on.restart`

Ví dụ:

```yaml
services:
  api:
    image: example/api:1
    depends_on:
      db:
        condition: service_healthy
        restart: true
  db:
    image: example/db:1
```

`depends_on: ... restart: true` là một tùy chọn riêng điều khiển cách Compose xử lý **service phụ thuộc** khi dependency bị cập nhật/khởi động lại thông qua thao tác Compose tường minh được hỗ trợ. Nó **không đồng nghĩa** `restart: always` ở cấp service và không tự bao trùm những lần Docker Engine tự restart container vì crash.

`service_healthy` cũng yêu cầu healthcheck thực sự có ý nghĩa ở dependency; đây là snippet minh họa cấu trúc, không phải stack chạy ngay.

### 6.3. `deploy.restart_policy` không mặc định giống service `restart`

Compose specification còn có cấu trúc:

```yaml
services:
  api:
    image: example/api:1
    deploy:
      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3
        window: 30s
```

Các thuộc tính thuộc **deploy specification**, tùy nền tảng triển khai (ví dụ cách một orchestrator xử lý task). Không giả định `docker compose up` trên Engine độc lập, Docker Swarm và một nền tảng chuyển đổi Compose sẽ có semantics giống hệt. Nếu dùng service-level `restart` đồng thời với `deploy.restart_policy`, phải kiểm tra quy tắc áp dụng thực tế và tránh policy mâu thuẫn.

Ở bài này, phần lab dùng **service-level `restart`** trên Docker Engine thông thường để minh họa restart khi process thoát lỗi.

## 7. Lab: so sánh graceful shutdown, bị buộc dừng và auto-restart

Phần thực hành dùng **Python standard library** và **Alpine shell**, không cần database, không cần quyền mạng bên ngoài khi container đã tải image. Ta chủ ý tạo ba service:

1. **`graceful`:** bắt `SIGTERM`, dọn dẹp trong 2 giây; Compose cho 8 giây.
2. **`slow`:** bắt `SIGTERM`, giả lập dọn dẹp 8 giây; Compose chỉ cho 3 giây, nên bị buộc dừng.
3. **`flaky`:** tự thoát mã lỗi 42 ở lần đầu sau khi chạy đủ lâu; Docker Engine restart theo `on-failure:3`, rồi lần tiếp theo thoát mã 0 và không tự restart nữa.

Lab giúp **tách bạch nguyên nhân**: hai service đầu được *operator dừng có chủ đích*; service thứ ba *tự thoát với exit code khác 0*.

Điều kiện:

- Docker Engine đang chạy và Docker Compose plugin hoạt động.
- Chạy Linux containers trên Docker Engine native hoặc Docker Desktop. Signal kiểu POSIX như `SIGTERM` trong bài áp dụng cho Linux containers; Windows containers có semantics riêng.
- Có thể pull image `python:3.13-alpine` và `alpine:3.20` nếu chúng chưa nằm trong image store.
- Dùng **thư mục lab mới**, không trùng tên Compose project/volume đang phục vụ ứng dụng khác.
- Không chạy trên Docker host production: lab tạo workload nghỉ/chờ và chủ động làm container exit/bị kill; dù ít tải, nó vẫn can thiệp vào Docker Engine.

### 7.1. Cấu trúc thư mục

```text
signal-restart-lab/
├── worker.py
└── compose.yaml
```

Ví dụ lệnh nhiều dòng bên dưới theo POSIX shell (Linux/macOS). Trên PowerShell, dùng cú pháp tương ứng hoặc viết lệnh Docker trên một dòng. Không có bước nào cần quyền xóa hàng loạt tài nguyên ngoài project.

### 7.2. Tạo `worker.py` — process chính thực sự xử lý `SIGTERM`

Nội dung file:

```python
import os
import signal
import sys
import time

name = os.environ.get("WORKER_NAME", "worker")
cleanup_seconds = float(os.environ.get("CLEANUP_SECONDS", "2"))
stop_requested = False


def on_sigterm(signum, frame):
    global stop_requested
    stop_requested = True
    print(
        f"[{name}] received SIGTERM; will stop accepting work",
        flush=True,
    )


signal.signal(signal.SIGTERM, on_sigterm)

print(
    f"[{name}] started as PID={os.getpid()}, "
    f"cleanup_seconds={cleanup_seconds}",
    flush=True,
)

while not stop_requested:
    # Giả lập worker đang rảnh, luôn có cơ hội kiểm tra cờ shutdown.
    time.sleep(0.2)

print(f"[{name}] cleanup started", flush=True)
time.sleep(cleanup_seconds)
print(f"[{name}] cleanup complete; exiting 0", flush=True)
sys.exit(0)
```

**Ý nghĩa:** Python được chạy trực tiếp làm tiến trình chính container bằng command dạng list, nhận `SIGTERM` và ghi log. Handler chỉ đặt một cờ và ghi thông tin đơn giản; vòng lặp chính quyết định dừng và thực hiện cleanup. Trong production, handler càng ngắn và an toàn càng tốt; công việc dọn dẹp có thể cần cancellation-aware I/O và deadline riêng.

Trong lab, `time.sleep(cleanup_seconds)` chỉ **giả lập** thao tác dọn dẹp tốn thời gian, không thực hiện ghi file hay transaction thật. Khi bị `SIGKILL`, chương trình có thể **không in dòng cleanup complete** vì process bị kernel chấm dứt ngay.

### 7.3. Tạo `compose.yaml` — ba service, ba hành vi

```yaml
name: signal-restart-lab

services:
  graceful:
    image: python:3.13-alpine
    command: ["python", "-u", "/app/worker.py"]
    volumes:
      - type: bind
        source: ./worker.py
        target: /app/worker.py
        read_only: true
    environment:
      WORKER_NAME: "graceful"
      CLEANUP_SECONDS: "2"
    stop_signal: SIGTERM
    stop_grace_period: 8s
    restart: "no"

  slow:
    image: python:3.13-alpine
    command: ["python", "-u", "/app/worker.py"]
    volumes:
      - type: bind
        source: ./worker.py
        target: /app/worker.py
        read_only: true
    environment:
      WORKER_NAME: "slow"
      CLEANUP_SECONDS: "8"
    stop_signal: SIGTERM
    stop_grace_period: 3s
    restart: "no"

  flaky:
    image: alpine:3.20
    command:
      - sh
      - -c
      - |
        if [ ! -e /state/failed_once ]; then
          touch /state/failed_once
          echo "flaky first run: will exit 42 after 12s"
          sleep 12
          exit 42
        fi
        echo "flaky restarted: will exit 0 after 12s"
        sleep 12
        exit 0
    volumes:
      - type: volume
        source: retry_state
        target: /state
    restart: "on-failure:3"

volumes:
  retry_state:
```

**Phân tích cấu hình:**

| Service | Signal | Grace | Restart | Dự kiến |
|---|---|---|---|---|
| `graceful` | `SIGTERM` | 8 giây | `no` | Dọn dẹp 2 giây, exit 0 khi stop |
| `slow` | `SIGTERM` | 3 giây | `no` | Đang cleanup 8 giây thì hết grace; bị buộc dừng |
| `flaky` | Mặc định theo image/Engine | Không phải trọng tâm lab | `on-failure:3` | Lần đầu exit 42; tự restart; lần sau exit 0 |

`retry_state` là **named volume của project** để giữ file đánh dấu `failed_once` khi container `flaky` được restart. Nếu không có state bền qua restart, shell sẽ luôn nghĩ đây là lần đầu và có thể lặp lỗi. Volume demo là dữ liệu *disposable*, **không** đại diện cho database hoặc trạng thái quan trọng.

Ở ví dụ, mỗi lần process `flaky` chạy đều có `sleep 12` trước khi thoát, để tránh các khác biệt về giai đoạn Engine bắt đầu áp dụng restart policy với những container chết ngay sau khi start. Đây là thiết kế phục vụ bài lab, không phải gợi ý thêm `sleep 12` vào ứng dụng production.

### 7.4. Preflight và chạy

Trong đúng thư mục `signal-restart-lab`:

```bash
docker compose version
docker context show
docker compose config
docker compose config --services
docker compose ls
docker volume ls
```

Xác nhận không có project `signal-restart-lab` của người khác; file `worker.py` phải thực sự tồn tại, không phải thư mục. Nếu bị trùng tên, đổi project name ở file hoặc dùng `-p` với tên không trùng và kiểm tra tên volume tương ứng.

Khởi động:

```bash
docker compose up -d
docker compose ps -a
docker compose logs --tail=40 --timestamps graceful slow flaky
```

Kỳ vọng sau khi process Python chạy:

- `graceful` và `slow` ở trạng thái `running`/`Up` vì mỗi service chỉ đợi tín hiệu.
- `flaky` in dòng `first run`, chờ khoảng 12 giây rồi tự exit với code 42.
- Nếu Docker Engine áp dụng restart policy, `flaky` được chạy lại, thấy `/state/failed_once`, in dòng `flaky restarted`, chờ thêm khoảng 12 giây rồi exit 0.
- Vì policy là `on-failure`, exit 0 sau lần chạy thứ hai **không yêu cầu restart tiếp**.

Để quan sát diễn biến:

```bash
docker compose logs --follow --timestamps flaky
```

Ngắt theo dõi bằng Ctrl+C khi đã thấy đủ log. **Với `up -d`, Ctrl+C ở `logs --follow` không dừng các container**.

Vì mỗi lần khởi chạy mất khoảng 12 giây, `docker compose ps -a` ở thời điểm đầu có thể cho thấy `flaky` vẫn `running`. Phải đọc log và trạng thái **sau khi vòng thí nghiệm diễn ra**, không đòi xuất hiện ngay kết quả ở mili-giây đầu tiên.

### 7.5. Test graceful: container thoát trước grace period

```bash
docker compose stop graceful
docker compose ps -a
docker compose logs --tail=30 --timestamps graceful
```

Kỳ vọng log:

```text
[graceful] started as PID=1, cleanup_seconds=2.0
[graceful] received SIGTERM; will stop accepting work
[graceful] cleanup started
[graceful] cleanup complete; exiting 0
```

Thời gian dừng có thể lớn hơn 2 giây một chút do scheduling/CLI overhead; điều quan trọng là process tự thoát **trước giới hạn 8 giây**, nên Docker không cần force kill.

### 7.6. Test quá grace: bị force stop

```bash
docker compose stop slow
docker compose ps -a
docker compose logs --tail=30 --timestamps slow
```

Kỳ vọng log có thể gồm:

```text
[slow] started as PID=1, cleanup_seconds=8.0
[slow] received SIGTERM; will stop accepting work
[slow] cleanup started
```

Nhưng **không có `cleanup complete`** do Compose/Engine chỉ chờ khoảng 3 giây trước khi buộc dừng. Trên Linux, exit code 137 thường gợi ý bị `SIGKILL`; phải đọc metadata để xác minh thay vì chỉ dựa vào mã.

Kết quả mô tả **một ứng dụng không kịp hoàn tất cleanup trong timeout**, không phải khuyến nghị dùng `SIGKILL` để tiết kiệm thời gian shutdown.

### 7.7. Kiểm tra process exit, stop config và restart count

Lấy ID của container, kể cả khi nó đã dừng, bằng `ps -a -q`:

```bash
docker compose ps -a -q graceful
docker compose ps -a -q slow
docker compose ps -a -q flaky

# Cú pháp POSIX shell; trên PowerShell lấy ID rồi inspect riêng.
docker inspect "$(docker compose ps -a -q graceful)" \
  --format 'Exit={{.State.ExitCode}} Signal={{.Config.StopSignal}} Timeout={{.HostConfig.StopTimeout}}'

docker inspect "$(docker compose ps -a -q slow)" \
  --format 'Exit={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}'

docker inspect "$(docker compose ps -a -q flaky)" \
  --format 'Exit={{.State.ExitCode}} Restarts={{.RestartCount}} Policy={{.HostConfig.RestartPolicy.Name}} MaxRetries={{.HostConfig.RestartPolicy.MaximumRetryCount}}'
```

Trong ví dụ:

- `graceful` dự kiến `Exit=0` và stop signal là `SIGTERM`.
- `slow` có thể `Exit=137` do bị buộc dừng sau grace; `OOMKilled=false` khi không có sự cố memory.
- `flaky` dự kiến `Restarts` tăng ít nhất một lần theo policy `on-failure:3`, và sau cùng có thể `Exit=0`.

Những giá trị thuộc tính có thể khác giữa Docker API/Engine versions, đặc biệt `StopTimeout` có thể là số giây hoặc null khi dựa vào default. Phải đối chiếu với `docker compose config`, logs và trạng thái thực thay vì cho rằng một field riêng lẻ luôn đủ chứng minh.

### 7.8. Dọn lab và tránh làm sai kết quả lần sau

Sau khi hoàn tất:

```bash
docker compose ps -a
docker compose down
docker volume ls
```

`docker compose down` dừng/xóa containers và project network, nhưng **thường giữ named volume `retry_state`**. Vì vậy lần `up` kế tiếp có thể thấy `failed_once` đã tồn tại, nên `flaky` không tái hiện lỗi đầu tiên.

Muốn làm sạch **riêng dữ liệu lab** để chạy lại thí nghiệm từ đầu, có thể xóa volume bằng bước có kiểm soát sau khi xác minh đây chỉ là project của bạn:

```bash
# CẢNH BÁO: lệnh này xóa cả named volume thuộc project.
# Chỉ chạy với project lab này và khi chấp nhận mất retry_state:
# docker compose down --volumes
```

Trong ví dụ, nếu đã chạy `down` một lần trước đó, một số tài nguyên/định danh do Compose theo dõi có thể đã được dọn; việc dùng `down --volumes` sau khi container không còn không nhất thiết thay thế được việc xác định và xóa riêng volume còn sót. Hãy kiểm tra:

```bash
docker volume ls
docker volume inspect signal-restart-lab_retry_state

# CHỈ khi chính bạn tạo volume lab và chắc chắn không cần dữ liệu:
# docker volume rm signal-restart-lab_retry_state
```

**Không chạy `prune`**, không xóa volume không thuộc bài và không coi việc mất dữ liệu trên một volume khác tên là lỗi cần “dọn lại” thủ công.

## 8. Thực hành tùy chọn: đổi timeout rồi áp dụng đúng cách

Giả sử muốn `slow` có đủ thời gian hoàn thành cleanup 8 giây. Chỉnh đúng một dòng trong file lab:

```yaml
services:
  slow:
    stop_grace_period: 12s
```

Đây là **đoạn thay đổi**, không phải toàn bộ Compose file có thể chạy riêng. Không thay các thuộc tính còn lại của service khi áp dụng.

Sau đó:

```bash
docker compose config
docker compose up -d
docker compose ps -a
docker compose stop slow
docker compose logs --tail=30 --timestamps slow
```

Khi container đã được **recreate với cấu hình mới**, `slow` có thể in `cleanup complete` trước timeout 12 giây và thoát code 0.

Nếu chỉ chạy `docker compose restart slow` sau khi sửa YAML, có thể container vẫn dùng stop configuration cũ. **Hãy kiểm tra container đã được tạo lại hay chưa và giá trị cấu hình thực trong `docker inspect`.**

Tăng timeout là một hướng điều chỉnh có cơ sở khi cleanup dài hợp lệ. Nếu worker treo vô hạn vì bug, chỉ tăng grace period sẽ làm deploy bị kẹt lâu hơn. Cần có application-level deadline, logs và xử lý tác vụ an toàn.

## 9. Graceful shutdown trong HTTP service và background worker

Thí nghiệm Python ở trên dùng `sleep` để thể hiện thời gian cleanup. Trong hệ thống thật, graceful shutdown phải được định nghĩa theo **kiểu công việc** và khả năng khôi phục khi dừng bất ngờ.

### 9.1. Với HTTP API hoặc web server

Một quy trình thường gồm:

1. Nhận `SIGTERM` và đánh dấu instance đang **shutting down**.
2. Chuyển readiness sang false hoặc thông báo tới bộ định tuyến để ngừng gửi **request mới**.
3. Ngừng chấp nhận kết nối/request mới sau thời gian drain phù hợp.
4. Cho các request đang xử lý hoàn tất trong giới hạn deadline; hủy/rollback an toàn những request vượt giới hạn.
5. Flush những dữ liệu cần thiết, đóng connection pool, metrics/logs và thoát.

```mermaid
sequenceDiagram
    participant D as Docker Engine
    participant A as HTTP application
    participant R as Reverse proxy / traffic controller
    participant Q as In-flight requests
    D->>A: SIGTERM
    A->>A: Mark not ready
    A->>R: Readiness changes / deregistration (if supported)
    R->>R: Stop sending new requests
    A->>Q: Allow completion until deadline
    Q-->>A: Completed or safely cancelled
    A->>A: Flush and close resources
    A-->>D: Exit 0 within grace period
```

**Giới hạn:** Docker Compose không tự cung cấp quy trình draining cho mọi reverse proxy/load balancer. Một HTTP server có thể bị signal đúng nhưng vẫn nhận traffic trong khoảng delay đồng bộ healthcheck hoặc khi client giữ kết nối cũ. Với production, cần thiết kế traffic handoff, connection draining và shutdown deadline phù hợp với cả proxy lẫn ứng dụng.

Không được mặc định rằng `stop_grace_period: 30s` khiến reverse proxy ngừng gửi request mới ngay từ giây đầu. Grace period là thời hạn chờ process kết thúc, không phải một protocol điều phối kết nối HTTP.

### 9.2. Với queue consumer hoặc worker xử lý job

Một worker thường cần:

- Ngừng nhận **job mới** sau signal.
- Cho job đang chạy hoàn tất hoặc checkpoint nếu còn đủ thời gian.
- Chỉ **acknowledge** message sau khi hoàn tất công việc theo contract của queue.
- Khi hết deadline, hủy hoặc trả job về queue theo cơ chế được hỗ trợ.
- Thiết kế công việc **idempotent** để tránh tác dụng phụ khi job bị chạy lại.

Ví dụ một worker mất 40 giây để xử lý job nhưng `stop_grace_period` chỉ 10 giây: nếu worker không checkpoint hoặc queue không hỗ trợ redelivery đúng cách, job có thể mất tiến độ hoặc tạo side effect lặp.

Ngược lại, một job mất 40 phút không nhất thiết nên đặt grace period 40 phút. Có thể cần chia job thành các bước có checkpoint, dùng lease/ack theo queue, bảo vệ transaction và giới hạn thời gian shutdown.

### 9.3. Với database

Database cần đúng quy trình shutdown mà sản phẩm hỗ trợ: ngừng kết nối ghi mới, flush WAL/log, bảo đảm transaction semantics và consistency. Không tự kết luận rằng gửi `SIGQUIT` hay `SIGTERM` là “graceful nhất” cho mọi database.

Trong Docker Compose:

- Dùng image/config chính thức với stop signal được nhà cung cấp hỗ trợ.
- Không chỉnh `STOPSIGNAL`/`stop_signal` nếu chưa hiểu runtime của database.
- Đặt `stop_grace_period` đủ cho tình huống shutdown được kiểm thử, cân nhắc workload I/O và checkpoint.
- Giữ dữ liệu trên volume/storage phù hợp và có backup/restore được kiểm chứng.
- Phân biệt **graceful shutdown** với **recovery sau `SIGKILL`/host crash**; khả năng crash recovery thuộc thiết kế database.

## 10. Restart policy theo mục tiêu service và loại lỗi

### 10.1. Web/API hoạt động liên tục

Một API dài hạn có thể dùng:

```yaml
services:
  api:
    image: example/api:1
    restart: unless-stopped
    stop_signal: SIGTERM
    stop_grace_period: 30s
```

Cấu hình chỉ minh họa; image phải tồn tại và ứng dụng cần có shutdown handler. `unless-stopped` phù hợp khi muốn service tự khởi động lại nếu process bất ngờ kết thúc, nhưng **tôn trọng stop thủ công** khi daemon khởi động lại.

Nếu API lỗi cấu hình và crash liên tục, policy này có thể tạo restart loop. Cần quan sát log, mã exit, backoff và sửa nguyên nhân thay vì chỉ hy vọng restart sẽ chữa lỗi.

### 10.2. Batch job kết thúc bình thường sau khi xử lý

Job hoàn tất và exit 0 không nên bị `always` khởi động lại vô hạn nếu mục tiêu chỉ là chạy một lần:

```yaml
services:
  nightly-export:
    image: example/exporter:1
    restart: "no"
```

Hoặc có thể chọn `on-failure` nếu ứng dụng và quy trình idempotency cho phép thử lại lỗi. Nhưng restart container **không thay scheduler**, không tự chạy “mỗi ngày một lần” và không bảo đảm không có tác dụng phụ lặp lại.

### 10.3. Worker có thể phục hồi sau lỗi tạm

```yaml
services:
  worker:
    image: example/worker:1
    restart: "on-failure:3"
    stop_grace_period: 1m
```

Đây là lựa chọn có giới hạn số lần thử lại. Với hệ thống cần chạy bền vững hàng tháng, giới hạn một vài lần có thể làm worker nằm ở trạng thái exited sau chuỗi lỗi ngắn. Khi đó cần xác định **ai chịu trách nhiệm phát hiện và khởi động lại**: Docker Engine, orchestrator hay bộ giám sát có runbook.

### 10.4. Bảng chọn nhanh

| Workload | Chính sách khởi đầu có thể cân nhắc | Điều quan trọng hơn một trường `restart` |
|---|---|---|
| Web API cần chạy liên tục | `unless-stopped` hoặc `always` tùy chính sách vận hành | Graceful drain, readiness, retries, auth, SLO |
| Worker dài hạn | `unless-stopped`/`on-failure` tùy lỗi và recovery | Idempotency, ack/checkpoint, queue lease |
| Job chạy một lần | `"no"` hoặc `on-failure` có giới hạn | Scheduler bên ngoài, exit code, duplicate prevention |
| Database stateful | Theo hướng dẫn image/database và hạ tầng | Crash recovery, backup, volume, failover |
| Container test dùng trong CI | Thường `"no"` | Test phải báo exit code và pipeline fail đúng |
| Dịch vụ đã được orchestrator quản lý task | Dùng policy của orchestrator | Không trộn nhiều tầng restart mâu thuẫn |

Một lựa chọn tốt phải phản ánh **mục tiêu phục vụ**. Không có giá trị `restart` tốt nhất cho mọi service.

## 11. Quan sát signal, exit code và restart count

### 11.1. Xác nhận cấu hình trước khi chạy

```bash
docker context show
docker compose config
docker compose ps -a
```

`docker compose config` cho cấu hình Compose cuối sau khi nội suy và merge, nhưng không bảo đảm container đang chạy đã được **recreate để áp dụng config mới**. Dùng inspect ở bước tiếp theo.

### 11.2. Kiểm tra Docker Engine metadata

```bash
# Trong lab, chọn một container thuộc project đang tồn tại.
docker compose ps -a -q graceful

# POSIX shell:
docker inspect "$(docker compose ps -a -q graceful)" \
  --format 'Restart={{.HostConfig.RestartPolicy.Name}} StopSignal={{.Config.StopSignal}} StopTimeout={{.HostConfig.StopTimeout}}'

docker inspect "$(docker compose ps -a -q flaky)" \
  --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} Restarts={{.RestartCount}}'
```

Nếu `ps -a -q` trả về rỗng thì container không còn tồn tại hoặc bạn đang chạy sai project/context; **không gọi inspect với ID rỗng rồi kết luận cấu hình đã mất**. Sau `docker compose down`, container đã bị xóa nên không thể inspect nó như trước.

### 11.3. Kiểm tra log theo thời gian

```bash
docker compose logs --timestamps --tail=80
docker compose logs --timestamps --tail=80 graceful
docker compose logs --timestamps --tail=80 slow
docker compose logs --timestamps --tail=80 flaky
```

Nếu một service bị `SIGKILL`, những log chưa kịp flush có thể bị mất. Đừng cho rằng không có dòng log `cleanup started` nghĩa là ứng dụng chưa từng nhận `SIGTERM`. Ghép timestamp, signal handler log, Docker state và external observability khi điều tra.

### 11.4. Tại sao exit 137 chưa đủ kết luận OOM?

Trên Linux, SIGKILL thường dẫn đến exit code 137. Nhưng nguyên nhân có thể:

- Container bị force stop sau khi quá `stop_grace_period`.
- Người vận hành gọi `docker kill`/`docker compose kill` với `SIGKILL`.
- Kernel/cgroup kết thúc process vì **out-of-memory**.
- Nền tảng bên ngoài buộc dừng do sự kiện khác.

Đọc:

```bash
docker inspect "$(docker compose ps -a -q slow)" \
  --format 'Exit={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}} Error={{.State.Error}}'
```

Kết hợp host/container memory metrics và log sự kiện liên quan nếu nghi OOM. `OOMKilled=false` không phải chứng cứ tuyệt đối loại trừ mọi tình huống memory pressure của toàn hệ thống; nhưng là chỉ báo quan trọng để tránh nhầm shutdown timeout với memory limit.

### 11.5. Phân biệt `docker compose wait` với `up --wait`

Tên lệnh dễ gây nhầm:

- `docker compose wait` thường chờ các container/service mục tiêu **dừng**, hữu ích cho các tác vụ có vòng đời kết thúc.
- `docker compose up --wait` (trên phiên bản hỗ trợ) chờ service đạt trạng thái **running/healthy** theo ngữ nghĩa của Compose.

Chúng không thay thế `stop_grace_period` và không bảo đảm shutdown handler đã thành công. Đặc biệt, **`docker compose wait` không phải lệnh chung để chờ dependency ready** trước khi chạy ứng dụng.

## 12. Các giới hạn khi chạy trên Docker Desktop hoặc remote Engine

### 12.1. Docker Desktop với Linux containers

Container vẫn dùng Linux signals và cgroups bên trong môi trường Linux do Docker Desktop quản lý. Tuy nhiên:

- Máy host macOS/Windows có thể có signal semantics khác tiến trình Linux.
- Khi VM hoặc Docker Desktop bị tắt đột ngột, container không chắc nhận đủ quá trình graceful shutdown.
- Tài nguyên CPU/RAM/IO của VM có thể khiến cleanup chậm hơn Linux server native.
- Các thao tác stop/down được Docker CLI gửi tới Engine trong môi trường Linux, không phải trực tiếp tới process macOS/Windows.

Vì vậy không dùng thành công của lab trên laptop làm bằng chứng production chắc chắn đạt deadline; cần thử trên nền tảng triển khai thật.

### 12.2. Docker context từ xa

Nếu lệnh `docker compose stop api` được chạy từ laptop nhưng Docker context đang trỏ tới server B, signal được Docker Engine trên **server B** gửi tới container của server đó. Đừng xem `ps` của laptop rồi tưởng process container không tồn tại.

```bash
docker context show
docker info --format 'Name={{.Name}} OS={{.OSType}}'
```

Trước mọi thao tác dừng hoặc dọn volume, xác định đúng **project name** và **Docker context**. Một file Compose giống nhau trên hai Engines có thể điều khiển hai tập container độc lập.

### 12.3. Windows containers và orchestrators

Các ví dụ `SIGTERM`/`SIGKILL` trong bài dành cho Linux containers. Windows containers và những orchestrators có cơ chế signal, termination timeout, health check và restart policy riêng. Không chuyển nguyên xi cài đặt Linux signal sang Windows hoặc Swarm/Kubernetes và kỳ vọng hành vi không đổi.

## 13. Những sai lầm thường gặp khi dừng hoặc tự restart

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra / hướng xử lý |
|---|---|---|
| `compose stop` đợi hết grace rồi bị force kill | PID 1 không nhận signal, handler kẹt hoặc cleanup quá dài | Kiểm tra command/entrypoint, logs, stop timeout, thử lại có kiểm soát |
| App dùng shell wrapper và không dừng gọn | Shell không forward signal xuống child | Dùng exec form hoặc `exec` trong wrapper; cân nhắc `init: true` |
| Có `stop_signal` nhưng cleanup không chạy | Signal app không xử lý hoặc chọn signal sai semantics | Đọc tài liệu runtime, kiểm tra PID 1 và handler |
| `stop_grace_period: 60s` nhưng stop nhanh | Process đã tự thoát trước 60 giây | Đây là hành vi bình thường; timeout là giới hạn chờ |
| Shutdown đang xử lý dở thì bị cắt | Cleanup vượt grace hoặc I/O treo | Đo drain duration, tăng deadline có cơ sở, hỗ trợ checkpoint |
| Exit 137 và operator tưởng OOM | Thực ra stop timeout dẫn tới SIGKILL | Đọc `OOMKilled`, logs, thời gian stop |
| `restart: always` nhưng container không bật lại ngay sau `compose stop` | Stop thủ công được Docker ghi nhận | Dùng `docker compose start` khi muốn chạy lại |
| `restart: unless-stopped` không tự bật sau daemon restart | Container đã được stop thủ công | Đúng semantics của unless-stopped |
| `on-failure` không restart sau exit 0 | Exit 0 nghĩa job thành công | Dùng policy đúng mục tiêu |
| Container crash liên tục dù `restart: always` | Restart không sửa lỗi config/credential/dependency | Kiểm tra logs, restart count và lỗi gốc |
| Healthcheck chuyển unhealthy nhưng container không restart | Docker Engine không tự restart chỉ vì unhealthy | Thiết kế alert/health-aware orchestration |
| `compose down` xong restart policy không chạy | Container đã bị **xóa** | Cần `compose up` hoặc nền tảng điều phối tạo container |
| Thay `stop_grace_period` rồi `compose restart` vẫn dùng timeout cũ | Container chưa recreate theo Compose config mới | `docker compose up -d`, inspect thực |
| `depends_on.restart: true` không restart app khi DB process crash | Chỉ áp dụng cho thao tác Compose được hỗ trợ | Application retry và restart policy riêng |
| Worker xử lý job trùng sau crash/restart | Job chưa ack/không idempotent | Thiết kế ack, dedupe, checkpoint |
| API có grace dài nhưng vẫn nhận request mới lúc shutdown | Không có readiness/draining hoặc proxy chưa deregister | Thực hiện pre-drain/health behavior, kiểm tra từ client |
| Dịch vụ chậm vì máy thiếu CPU trong lúc dừng | CPU quota/throttling hoặc host pressure | Đo CPU/memory/IO cùng shutdown latency |
| `docker compose ps -q` rỗng với container đã exited | Mặc định ps có thể không bao gồm exited | Dùng `docker compose ps -a -q` |
| Một số fields inspect không hiện như tài liệu | Docker API/Engine/OS khác | Xem `docker compose config`, status, logs và field được hỗ trợ |
| Process không kết thúc sau SIGTERM vì có child | Không chuyển tín hiệu/đợi đúng cách | PID 1 signal forwarding, init, child cancellation |

### 13.1. Trình tự điều tra shutdown timeout

```mermaid
flowchart TD
    A["Compose stop mất lâu / exit 137"] --> B{"Container tồn tại để inspect?"}
    B -->|"Không"| C["Kiểm tra logs/project/context; tái hiện trong lab"]
    B -->|"Có"| D{"OOMKilled true?"}
    D -->|"Có"| E["Điều tra memory limit và kernel OOM"]
    D -->|"Không"| F{"Stop signal tới đúng PID 1?"}
    F -->|"Không"| G["Sửa entrypoint/shell wrapper/init"]
    F -->|"Có"| H{"Cleanup hoàn thành trước grace?"}
    H -->|"Có"| I["Đối chiếu exit/status và nguồn kill khác"]
    H -->|"Không"| J["Đo thời gian, bounded drain, checkpoint/timeout"]
```

Không phải mọi exit 137 đều do thiếu `stop_grace_period`. Đây là lý do logs, PID 1, trạng thái OOM và thời hạn stop phải được xem **cùng nhau**.

## 14. Runbook dừng và triển khai lại một Compose service

| Pha | Hành động | Bằng chứng cần thu |
|---|---|---|
| **Preflight** | Xác định đúng Engine, project, service và trạng thái | `docker context show`, `docker compose config`, `ps -a` |
| **Đánh giá tác động** | Xác định request/job/transaction đang chạy và dependency | SLO, queue backlog, active connections |
| **Kiểm tra policy** | Xem `restart`, `stop_signal`, `stop_grace_period` | Compose config + Docker inspect |
| **Chuyển traffic** | Giảm/đóng nhận request mới, chuyển readiness khi cần | Probe và thông tin từ proxy |
| **Dừng** | `docker compose stop SERVICE` hoặc rollout có kiểm soát | Log signal và cleanup |
| **Xác minh** | Xem exited code, OOM, timeout, job/transaction còn dở | `ps -a`, `inspect`, logs, metrics |
| **Áp dụng cấu hình mới** | `docker compose up -d` nếu đổi image/config | Cấu hình container mới, startup/health |
| **Hậu kiểm** | Smoke test, latency, queue, dữ liệu, alert | Kết quả request và nghiệp vụ |
| **Rollback** | Khôi phục image/config tương thích, xử lý trạng thái chưa hoàn tất | Runbook rollback và dữ liệu được bảo vệ |

### 14.1. Vì sao restart không phải cách deploy phiên bản mới?

`docker compose restart SERVICE` thực hiện vòng stop/start container đang có, nhưng không phải bước thay image/build hoặc điều phối migration. Nếu file Compose đã thay đổi image, environment, mount hoặc stop policy, cần áp dụng lại cấu hình một cách chủ động, thường qua `docker compose up -d`. Các rollout không được mặc định là zero-downtime chỉ vì command thành công.

### 14.2. Cần giới hạn thời gian shutdown ở cả bên ngoài ứng dụng

Ứng dụng có thể dùng deadline riêng:

```text
Traffic drain budget:       2–5 giây (ví dụ, tùy proxy)
In-flight job budget:      20 giây (ví dụ, tùy workload)
Resource cleanup budget:    5 giây
Stop grace tổng:           lớn hơn ngân sách cần thiết nếu phù hợp
```

Các con số chỉ minh họa để tư duy, không phải cấu hình được khuyến nghị cho mọi ứng dụng. Phải đo thực tế và cộng overhead hợp lý. **Nếu hạ tầng có deadline ngắn hơn Compose**, ứng dụng vẫn có thể bị buộc dừng trước khi hoàn thành thời gian mà bạn đã khai báo.

## 15. Checklist thiết kế service có shutdown/restart an toàn

1. Kiểm tra entrypoint/command: process thực sự nhận signal là ai và có phải PID 1 phù hợp không?
2. Dùng exec form hoặc wrapper có `exec` khi thích hợp.
3. Nếu có nhiều child processes, xem xét signal forwarding và reaping; cân nhắc `init: true` theo nền tảng.
4. Định nghĩa hành vi khi nhận `SIGTERM`, không chỉ dựa vào default runtime.
5. Chỉ đổi `stop_signal` khi có tài liệu/kiểm thử về signal mới.
6. Chọn `stop_grace_period` dựa trên thời gian hoàn thành request/job/transaction và thời hạn hạ tầng.
7. Giới hạn chính cleanup logic bằng deadline, không chờ I/O vô hạn.
8. Dừng nhận việc mới và xử lý readiness/draining trước khi thoát nếu có traffic điều phối.
9. Với background job, bảo đảm ack/checkpoint và idempotency trong trường hợp bị kill.
10. Với database, tuân thủ signal/shutdown contract và backup/restore của sản phẩm.
11. Chọn `restart: "no"`, `always`, `on-failure` hoặc `unless-stopped` theo vòng đời service.
12. Đừng dùng `always` cho job chỉ được chạy một lần nếu không muốn lặp lại nhiệm vụ.
13. Hiểu manual stop khác crash; thử nghiệm sau daemon restart khi chính sách yêu cầu.
14. Đừng giả định unhealthy tự kích hoạt Docker restart.
15. Kiểm tra `deploy.restart_policy` và `depends_on.restart` riêng, không nhầm với service-level `restart`.
16. Dùng `docker compose config` và inspect để chứng minh thay đổi stop/restart policy đã áp dụng.
17. Quan sát exit code, restart count, OOM flag và log shutdown với timestamps.
18. Thử cả shutdown thành công và trường hợp timeout/SIGKILL trên môi trường dành riêng.
19. Không dùng `docker compose kill`/`down -v`/`prune` như thao tác dọn production mặc định.
20. Ghi runbook kiểm tra, rollback và xử lý dữ liệu/job còn dở trước rollout.

## 16. Câu hỏi tự kiểm tra

1. `stop_signal`, `stop_grace_period` và `restart` khác nhau về trách nhiệm nào?
2. Trong Linux container, process nào thường nhận tín hiệu dừng từ Docker?
3. Tại sao một `sh -c 'python server.py'` có thể khiến tín hiệu không đến Python như mong đợi?
4. `exec python server.py` trong shell wrapper giúp giải quyết vấn đề gì?
5. `init: true` có làm ứng dụng tự biết flush transaction trước khi thoát không?
6. Nếu đặt `stop_signal: SIGQUIT`, tại sao phải xác minh contract của ứng dụng trước?
7. Quy trình Docker thực hiện sau khi gửi stop signal nếu process không thoát trong grace period là gì?
8. Nếu cleanup chỉ mất 2 giây và grace là 30 giây, Docker có bắt buộc đợi đủ 30 giây không?
9. `restart: "no"`, `always`, `unless-stopped` và `on-failure` khác nhau thế nào?
10. Tại sao `restart: always` không khiến container bật lại ngay sau `docker compose stop`?
11. Điểm khác biệt quan trọng giữa `always` và `unless-stopped` khi daemon khởi động lại là gì?
12. Vì sao `on-failure` không tự restart sau khi job exit 0?
13. `restart: "on-failure:3"` có giúp sửa lỗi credential sai vĩnh viễn không?
14. Tại sao Docker Engine thông thường không tự restart chỉ vì healthcheck `unhealthy`?
15. Khi `docker compose down` đã xóa container, restart policy có tự tạo container mới không?
16. Vì sao `docker compose restart` không phải lệnh chắc chắn áp dụng config mới?
17. `depends_on.restart: true` có đồng nghĩa `restart: always` không?
18. Với worker đang xử lý message, phải làm gì để tránh job bị xử lý trùng sau force stop?
19. Vì sao exit code 137 chưa đủ để kết luận container bị OOM?
20. Trong lab, vì sao `graceful` thường exit 0 còn `slow` có thể exit 137?
21. Vì sao `flaky` cần volume giữ dấu lần chạy đầu khi minh họa restart?
22. Vì sao `docker compose ps -a -q` có ích khi container đã exited?
23. `docker compose wait` và `docker compose up --wait` khác nhau về mục tiêu gì?
24. Docker Desktop Linux containers khác Windows containers ở điểm nào khi áp dụng Linux signals?
25. Nếu API ngừng nhận traffic nhưng proxy còn gửi request mới, tăng `stop_grace_period` có giải quyết triệt để không?

### Gợi ý đối chiếu

- **Câu 1–5:** Signal hướng tới PID 1; ứng dụng cần handler và tiến trình đúng. Exec form giúp không giữ shell trung gian; init hỗ trợ forwarding/reaping, không tự thực hiện cleanup nghiệp vụ.
- **Câu 6–8:** Signal phải theo contract ứng dụng; nếu quá grace Docker force kill. Process thoát sớm thì không cần đợi đủ timeout.
- **Câu 9–13:** Restart policy quyết định phản ứng với exit và daemon lifecycle; manual stop được xử lý riêng. `on-failure` dựa vào exit khác 0, không tự chữa lỗi cấu hình.
- **Câu 14–17:** Healthcheck không tự kích hoạt restart ở Docker Engine thông thường; `down` xóa container. Compose restart, dependency restart và service restart là các cơ chế khác nhau.
- **Câu 18–22:** Job cần checkpoint/idempotency; 137 có thể từ nhiều nguồn SIGKILL. Lab đối chiếu grace và volume giữ state giữa các lần restart; `ps -a` bao gồm exited containers.
- **Câu 23–25:** `compose wait` thường chờ container dừng; `up --wait` kiểm tra running/healthy. Linux signals không áp dụng nguyên xi cho Windows containers; readiness/drain ở proxy vẫn cần thiết.

**Kết luận:** Vận hành Docker Compose an toàn cần tách rõ **tín hiệu yêu cầu dừng**, **ngân sách thời gian để process tự kết thúc**, và **chính sách khởi động lại sau khi process thoát**. `stop_signal` đưa yêu cầu đến tiến trình chính, `stop_grace_period` giới hạn thời gian cleanup, còn `restart` xác định điều kiện Docker Engine thử khôi phục process. Chỉ khi kết hợp chúng với entrypoint nhận signal đúng, graceful drain, idempotency, health/readiness, quan sát log và runbook triển khai, nhóm vận hành mới có thể dừng và khởi động lại dịch vụ Compose mà hạn chế gián đoạn và mất dữ liệu.

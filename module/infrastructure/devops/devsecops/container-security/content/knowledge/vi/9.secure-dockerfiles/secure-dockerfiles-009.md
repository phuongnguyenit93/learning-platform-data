# ENTRYPOINT, CMD và xử lý tín hiệu của tiến trình chính

## Mục tiêu học tập và bối cảnh

Trong chương **Dockerfile an toàn** của module `DEVSECOPS_CONTAINER_SECURITY`, bài học này phân tích cách **`ENTRYPOINT`, `CMD`, dạng `exec`/`shell` và tiến trình PID 1** quyết định container khởi động, nhận tín hiệu và dừng như thế nào. Viết đúng Dockerfile không chỉ giúp ứng dụng chạy: nó giúp `docker stop`, rolling update, scale down và Kubernetes Pod termination không vô tình cắt ngang yêu cầu, mất dữ liệu, bỏ lại child process, giữ kết nối cũ hoặc làm pipeline vận hành phải dùng `SIGKILL`/`--force` như giải pháp mặc định.

Module đặt bảo mật container trong toàn bộ vòng đời **thiết kế image → build, scan lỗ hổng và SBOM → registry/phát hành → đặc quyền Linux và secrets → chính sách Pod/Kubernetes → giám sát runtime và ứng phó sự cố**. Ở đây, trọng tâm là **lifecycle của tiến trình chính**: ai là PID 1, tín hiệu có đến ứng dụng hay không, ứng dụng có thể dừng trong ngân sách thời gian hay không và bằng chứng nào cho thấy không tạo ra rủi ro mới về tính sẵn sàng, tính toàn vẹn dữ liệu hoặc quyền điều khiển.

Sau bài học, người học có thể:

1. Phân biệt vai trò của `ENTRYPOINT`, `CMD`, `RUN`, `SHELL` và `STOPSIGNAL`; giải thích các dạng exec/shell và hành vi khi override command.
2. Xác định process PID 1 trong container, vì sao **signal forwarding**, **child reaping** và **foreground process** quan trọng.
3. Viết Dockerfile exec-form an toàn, shell entrypoint script dùng `exec "$@"` đúng cách và lựa chọn init tối giản khi ứng dụng sinh tiến trình con.
4. Thiết kế handler `SIGTERM`/`SIGINT` và **graceful shutdown** cho HTTP server, worker và những thao tác có dữ liệu trạng thái.
5. Phân biệt `docker stop`/`docker kill`, Docker Compose stop settings và chuỗi `preStop` → stop signal → grace period → `SIGKILL` của Kubernetes.
6. Thiết kế phép thử dương/âm xác nhận tín hiệu đến đúng process, yêu cầu đang chạy được kết thúc, child process được dọn, shutdown có giới hạn và restart/rollback an toàn.
7. Liên kết lifecycle với non-root, seccomp/LSM, secret handling, resource limits, runtime monitoring và incident response mà không coi shutdown handler là một ranh giới bảo mật tuyệt đối.

> **Nguyên tắc:** Một container thông thường nên có **một tiến trình chính chạy foreground**, là PID 1 hoặc được quản lý bởi **init/supervisor được chọn có chủ đích**. Khi cần dừng, hệ thống phải gửi được tín hiệu tới đúng tiến trình và ứng dụng phải có đường thoát **hữu hạn, quan sát được và có khả năng phục hồi**. Không thêm `sleep` hoặc `tail -f /dev/null` để giữ container sống khi ứng dụng đã chết.

## 1. Mô hình tiến trình container và vòng đời khởi động–dừng

### 1.1. Container không phải máy ảo có `systemd` mặc định

Trên Linux, container là một tập process chịu các giới hạn của namespaces, cgroups, filesystem và chính sách runtime. Một **PID namespace** riêng tạo góc nhìn process khác host. Process đầu tiên trong namespace thường có **PID 1 trong container**, dù host có thể thấy process đó bằng PID khác. Khi process chính kết thúc, runtime thông thường xem container đã dừng và quản lý các process còn lại theo lifecycle của container.

```mermaid
flowchart LR
    IMAGE[Image Config: Entrypoint / Cmd / StopSignal] --> RUNTIME[Docker / container runtime]
    RUNTIME --> MAIN[Process chính: PID 1 trong PID namespace]
    MAIN --> WORKER[Child process nếu có]
    STOP[Docker stop / kubelet Pod termination] -->|Tín hiệu stop + grace budget| MAIN
    MAIN -->|Đóng nhận việc, flush, đợi work, exit| RUNTIME
    RUNTIME -->|Grace hết mà chưa thoát| KILL[SIGKILL / kết thúc cưỡng bức]
```

Sơ đồ biểu thị **đường đi mong muốn**, không bảo đảm mỗi process con tự nhận tín hiệu khi PID 1 nhận `SIGTERM`. Process nào phải được thông báo, được đợi (`wait`) và được dọn dẹp là trách nhiệm của **ứng dụng, parent process hoặc init**. Nếu PID 1 chỉ là shell wrapper không chuyển tín hiệu, app có thể không biết hệ thống đang yêu cầu dừng.

### 1.2. Ba pha tách biệt

| Pha | Mục tiêu | Điều cần quan sát |
| --- | --- | --- |
| **Startup** | Runtime tạo process chính với executable/arguments/environment và quyền phù hợp | Có đúng binary, UID/GID, cwd, PID 1, logs, readiness hay không? |
| **Steady state** | Ứng dụng phục vụ request/job và theo dõi child processes | Không daemonize vô cớ, không sinh zombies, có resource limits và health metrics |
| **Shutdown** | Runtime yêu cầu dừng; app ngừng nhận việc, kết thúc việc đang xử lý, dọn tài nguyên rồi exit | Tín hiệu đến ai, tổng thời gian, dữ liệu/ack được commit đúng, exit code và có phải SIGKILL không? |

**Điểm bảo mật:** Một app không thoát đúng khi shutdown có thể bị ép `SIGKILL`, dẫn tới giao dịch chưa hoàn thành, message được xử lý trùng, ghi file dở dang, cache/lock/lease không được giải phóng hoặc rollout kéo dài. Đây chủ yếu là rủi ro **availability/integrity**, không tự đồng nghĩa với container escape. Cần threat modeling đúng phạm vi thay vì giải thích mọi lỗi terminate như sự cố xâm nhập kernel.

### 1.3. `RUN` khác `ENTRYPOINT` và `CMD`

- `RUN` thực thi **khi build image**, tạo layer/artefact, không định nghĩa tiến trình chạy lâu dài của container.
- `ENTRYPOINT` xác định **chương trình chính** mà runtime khởi chạy, đặc biệt phù hợp image đóng vai trò một executable/service.
- `CMD` cung cấp **lệnh mặc định** nếu không có `ENTRYPOINT`, hoặc **đối số mặc định** cho `ENTRYPOINT` ở dạng exec; có thể được thay khi khởi chạy.
- `SHELL` xác định shell dùng cho một số chỉ thị **shell-form** theo nền tảng; không khiến exec-form tự có interpolation của shell.
- `STOPSIGNAL` chỉ định **tín hiệu stop mặc định** theo Docker image config khi runtime hỗ trợ; không phải handler của ứng dụng và không tự thêm thời gian grace.

Một Dockerfile nên được review ở **final image config** sau mọi `FROM`, không chỉ tìm dòng `ENTRYPOINT` ở source. Base image có thể đã cung cấp `ENTRYPOINT`/`CMD`, user và working directory; định nghĩa lại `ENTRYPOINT` có thể làm giá trị `CMD` kế thừa thay đổi theo Dockerfile semantics.

## 2. ENTRYPOINT và CMD: phân chia executable với tham số mặc định

### 2.1. Mẫu exec-form khuyến nghị

```dockerfile
# Image ví dụ giả định có binary /opt/app/server.
WORKDIR /opt/app
USER 10001:10001
ENTRYPOINT ["/opt/app/server"]
CMD ["--listen", ":8080", "--log-format", "json"]
```

Khi chạy container không thêm đối số, process nhận **argv** tương đương:

```text
argv[0] = /opt/app/server
argv[1] = --listen
argv[2] = :8080
argv[3] = --log-format
argv[4] = json
```

Lệnh `docker run image --listen :9090` **thay thế `CMD` mặc định** bằng các đối số mới, nên executable vẫn là `/opt/app/server` nhưng port thành `9090` nếu ứng dụng hỗ trợ tham số đó. Muốn thay executable, dùng **đường override entrypoint** của runtime/CLI theo thẩm quyền. Người vận hành có quyền đầy đủ với Docker daemon vẫn có thể thay `ENTRYPOINT`, `CMD` hoặc `USER`: image config là **mặc định**, không phải lớp authorization. Hạn quyền deploy/API và admission policy phải xử lý điều này ở tầng hạ tầng.

### 2.2. Bảng tương tác điển hình

| Dockerfile cuối cùng | Chương trình khi không override | Khi chạy `docker run image EXTRA` | Lưu ý |
| --- | --- | --- | --- |
| `CMD ["/app/server", "--listen", ":8080"]` | `/app/server --listen :8080` | Runtime dùng `EXTRA` thay **toàn bộ CMD** | Phù hợp nếu image cho phép chọn command chính |
| `ENTRYPOINT ["/app/server"]` và `CMD ["--listen", ":8080"]` | `/app/server --listen :8080` | Giữ executable, dùng `EXTRA` thay args `CMD` | Mẫu service/executable có default args |
| `ENTRYPOINT ["/app/server", "--listen"]` và `CMD [":8080"]` | `/app/server --listen :8080` | `EXTRA` thay `:8080` | Cần hiểu mỗi arg là **một phần tử JSON** |
| `ENTRYPOINT /app/server` (shell form) | Shell chạy command theo shell semantics | Các đối số `CMD`/CLI **không được nối tới app như exec-form** | Dễ lỗi signal forwarding và command override |
| `CMD /app/server --listen :8080` (shell form) | Shell chạy command theo shell semantics | Lệnh CLI được dùng thay `CMD` | Có shell trung gian, tùy shell có thể không forward TERM |

**Quy tắc thiết kế:** Dùng `ENTRYPOINT` cho **executable ổn định** và `CMD` cho **đối số mặc định có thể thay**. Nếu image thật sự là công cụ dùng nhiều subcommands, có thể chọn `CMD` chỉ định lệnh mặc định, nhưng vẫn phải kiểm tra xử lý tín hiệu của lệnh chính ở runtime.

### 2.3. `ENTRYPOINT` không phải một danh sách lệnh khởi động nối tiếp

Chỉ thị này không tự là process manager. Đừng dùng `ENTRYPOINT` để vừa chạy database migration, vừa khởi động cron, vừa chạy HTTP server, vừa giữ shell chờ vô hạn mà không thiết kế vai trò process rõ ràng. Các bước init ngắn có thể được làm bởi **entrypoint wrapper dùng `exec`**; tác vụ dài hoặc độc lập nên được tách thành Job/container/service riêng với resource budget và quyền phù hợp.

### 2.4. Vì sao phải nhìn cả image kế thừa?

```dockerfile
# Mẫu cần kiểm tra: base image có thể đã có ENTRYPOINT hoặc CMD.
FROM vendor/runtime:approved-tag
COPY ./server /opt/app/server
ENTRYPOINT ["/opt/app/server"]
# Nếu muốn đối số mặc định thì khai CMD tường minh trong image này.
CMD ["--listen", ":8080"]
```

Dockerfile cần **xác minh final `Config.Entrypoint` và `Config.Cmd`** sau build. Khi khai `ENTRYPOINT` trong image mới, Dockerfile reference mô tả trường hợp `CMD` của base image bị reset; không đoán base `CMD` vẫn còn hoặc sẽ được truyền vào app. Việc thay base image trong supply chain có thể đổi user, executable path, stop signal và runtime behavior ngay cả khi phần Dockerfile của team giữ nguyên.

## 3. Exec form và shell form: khác biệt tác động tới signal

### 3.1. Exec form (mảng JSON)

```dockerfile
ENTRYPOINT ["/opt/app/server", "--foreground"]
CMD ["--listen", ":8080"]
```

Exec form chỉ rõ executable và **từng đối số**. Runtime không cần thêm `/bin/sh -c` chỉ để chạy ứng dụng. Nếu không có init wrapper khác, ứng dụng có cơ hội trở thành **PID 1 trong container** và nhận trực tiếp stop signal do runtime gửi tới process chính.

Exec form **không tự mở rộng** `$PORT`, `${HOME}`, wildcard `*`, pipe `|`, `&&` hoặc redirect `>` bằng shell. Chẳng hạn:

```dockerfile
# SAI nếu mong shell thay $PORT thành số cổng.
CMD ["--listen", "$PORT"]
```

Ứng dụng nhận chuỗi ký tự `$PORT`, trừ khi **chính ứng dụng** có logic riêng diễn giải biến môi trường. Để dùng environment, ưu tiên ứng dụng đọc biến trực tiếp, hoặc wrapper shell đơn giản có `exec`, test quoting và argument boundaries.

### 3.2. Shell form

```dockerfile
# CẦN REVIEW: thường chạy qua /bin/sh -c trên Linux.
ENTRYPOINT /opt/app/server --foreground
```

Shell form gọi command thông qua shell mặc định của image/nền tảng, điển hình `/bin/sh -c` trên Linux. Trong các tình huống thường gặp, **shell là PID 1 còn app là child**. Shell không mặc định chuyển tín hiệu stop đến child đúng cách; vì vậy app có thể không nhận `SIGTERM`, Docker phải chờ hết grace rồi gửi `SIGKILL`, khiến cleanup không chạy. Một số shell có tối ưu/behavior đặc thù, nên đừng khẳng định mọi `sh -c` luôn tạo thêm parent sau mọi trường hợp; hãy **xem cây tiến trình thực tế**.

```mermaid
flowchart TD
    A[Docker stop gửi SIGTERM tới PID 1] --> B{PID 1 là ai?}
    B -->|App trực tiếp, có handler| C[App drain / flush / exit]
    B -->|Shell wrapper không exec| D[Shell có thể không forward TERM]
    D --> E[Child app tiếp tục xử lý / không biết phải dừng]
    E --> F[Hết grace: SIGKILL]
    B -->|Init/supervisor đúng| G[Forward signal + reap children]
    G --> C
```

**Quan trọng:** Dùng exec-form `ENTRYPOINT ["sh", "-c", "... "]` **vẫn tạo shell**; chỉ thay đổi syntax Dockerfile, không loại bỏ vấn đề PID 1 nếu shell không `exec` hoặc không quản lý child. Muốn có shell để xử lý biến, cần thiết kế rõ bước cuối **`exec chương-trình`**.

### 3.3. `SHELL` và shell availability

```dockerfile
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
RUN some-build-command | another-build-command
```

`SHELL` có thể hữu ích cho **build-time shell RUN**, nhưng không biến executable exec-form thành chuỗi shell và không bảo đảm shutdown của một shell-form entrypoint đã đúng. Với image **distroless/scratch** không có `/bin/sh`, shell-form `ENTRYPOINT` hoặc wrapper có shebang `/bin/sh` có thể khiến container **không khởi động**; dùng trực tiếp binary hoặc copy một init đã được phê duyệt theo nhu cầu.

### 3.4. So sánh ba cấu hình khi cùng chạy một HTTP service

| Cấu hình | Process chính mong đợi | Signal handling | Đánh giá |
| --- | --- | --- | --- |
| `ENTRYPOINT ["/app/server"]` | Server là PID 1 | Nhận tín hiệu nếu runtime gửi, app phải có handler | **Ưu tiên** cho server đơn process |
| `ENTRYPOINT ["/entrypoint.sh"]`, file có `exec /app/server "$@"` | Shell được thay bằng server | App nhận tín hiệu trực tiếp sau exec | **Tốt** nếu cần khởi tạo ngắn và shell tồn tại |
| `ENTRYPOINT ["/entrypoint.sh"]`, file gọi `/app/server & wait` không có trap/supervision | Shell PID 1, app là child | Có thể không forward, không dọn children đúng | **Cần sửa** hoặc dùng init thực sự |

**Chưa nên đánh dấu PASS chỉ từ code review:** phải kiểm tra actual PID 1, signal nhận được, thời gian thoát và các child processes trong **image/container cuối cùng**.

## 4. PID 1 trong Linux PID namespace: tín hiệu và tiến trình mồ côi

### 4.1. PID 1 có những khác biệt gì?

Trong một PID namespace Linux, PID 1 có vai trò đặc biệt tương tự tiến trình init của namespace đó: là điểm neo vòng đời của các process, có trách nhiệm **thu hoạch child processes** (`wait`) khi chúng kết thúc và có **quy tắc xử lý tín hiệu đặc thù**. Với một số tín hiệu có hành vi mặc định là kết thúc process, kernel không áp hành vi đó cho PID 1 trong namespace như với process thường nếu PID 1 không thiết lập signal handler phù hợp. Vì vậy chương trình “tự thoát khi nhận TERM” ở chế độ bình thường **không nên được giả định** sẽ hoạt động y nguyên khi nó trở thành PID 1.

Một ứng dụng chạy trực tiếp làm PID 1 cần:

- **Đăng ký handler** cho stop signal mà runtime thực sự sử dụng (`SIGTERM` phổ biến) hoặc có hành vi shutdown được xác nhận khi là PID 1.
- **Ngừng nhận công việc mới**, đóng hoặc chuyển trạng thái kết nối phù hợp, xử lý công việc đang chạy trong thời hạn và exit với mã phù hợp.
- **Quản lý child processes** nếu tự spawn; thu hoạch chúng hoặc dùng init/supervisor đúng mục đích.
- **Không tự daemonize/fork ra background rồi cho PID 1 thoát**, vì container runtime có thể coi container đã hoàn thành, bất kể child xử lý còn việc.

`SIGKILL` **không thể bị bắt, bỏ qua hoặc trì hoãn bởi handler ứng dụng**. `SIGSTOP` cũng không thể bị bắt hoặc bỏ qua. Thiết kế shutdown không dựa vào việc xử lý `SIGKILL`; phải có rollback/recovery cho tình huống process/host bị dừng đột ngột.

### 4.2. Zombie process và orphan process

Khi một child process kết thúc, parent cần gọi cơ chế `wait` để thu exit status; nếu parent không reap, child có thể tồn tại dưới dạng **zombie** (không chạy CPU nhưng còn entry trong process table). Khi parent của một process mất đi, process mồ côi có thể được reparent về process init/subreaper liên quan trong PID namespace. Nếu PID 1 của container không thu hoạch children, số zombies có thể tăng và gây cạn tài nguyên PIDs trong các tình huống xấu.

```mermaid
flowchart TD
    PID1[PID 1: entrypoint / app / init] --> P[Child worker]
    P --> GC[Grandchild converter]
    GC -->|exit| Z[Zombie chờ parent wait]
    P -->|exit không quản lý child| ORPHAN[Grandchild/orphan có thể được reparent]
    ORPHAN --> PID1
    PID1 -->|wait/reap đúng| CLEAN[Thu exit status, giải phóng process table]
```

Sơ đồ minh họa một số tình huống; tiến trình con có sống đủ lâu để trở thành orphan hay không còn phụ thuộc lịch trình và cách app quản lý chúng. **Reaping khác với signal forwarding:** một init có thể được thiết kế để làm cả hai; một ứng dụng có thể forward TERM nhưng quên `wait`, hoặc `wait` tốt nhưng không chuyển TERM đến worker cần dừng.

### 4.3. Foreground process và exit code

Trong container, server nên giữ **foreground** (ví dụ Nginx dùng chế độ `daemon off;` khi phù hợp). Không dùng kiểu init script truyền thống tự fork thành daemon rồi thoát với `0`: runtime có thể dừng container ngay khi PID 1 kết thúc.

Exit code là tín hiệu vận hành: `0` thường thể hiện shutdown bình thường, non-zero thường thể hiện lỗi theo contract ứng dụng. Các giá trị **137** (`128+9`) hay **143** (`128+15`) thường gắn với các tín hiệu SIGKILL/SIGTERM trong shell/runtime conventions, nhưng **không phải bằng chứng duy nhất về nguyên nhân**. Ví dụ `OOMKilled` cần kiểm tra container state, kernel/cgroup logs và runtime events; một app có thể chủ động exit cùng số code. Dùng **nhiều nguồn dữ liệu** trước khi kết luận ai gửi tín hiệu.

### 4.4. Khi nào PID 1 thực sự là server?

Đừng kết luận từ mỗi dòng `ENTRYPOINT ["/app/server"]`: runtime có thể thêm init shim khi dùng `docker run --init`, một entrypoint script có shebang tạo interpreter process, một supervisor có thể là PID 1 hoặc Pod có cấu hình đặc thù. Hãy kiểm tra **image config, container create flags, process tree và logs của process thực tế**.

## 5. Tín hiệu thường gặp và cách Docker dừng container

### 5.1. Phân biệt các tín hiệu liên quan

| Tín hiệu / cơ chế | Ý nghĩa phổ biến | Hành vi nên thiết kế | Không nên suy ra |
| --- | --- | --- | --- |
| `SIGTERM` | Yêu cầu process kết thúc có trật tự; Docker Linux mặc định sử dụng khi chưa cấu hình khác | Bắt tín hiệu, từ chối việc mới, drain/flush và exit có giới hạn | Không mặc định đến tất cả child processes |
| `SIGINT` | Tín hiệu interrupt thường gặp qua terminal/Ctrl+C | Có thể cùng dùng graceful path với TERM khi phù hợp | Không phải stop signal của mọi orchestrator |
| `SIGQUIT` | Ý nghĩa tùy chương trình; có app dùng để shutdown graceful, app khác dump core hoặc kết thúc | Chỉ chọn nếu tài liệu và test của app xác nhận | Không thay TERM bằng QUIT tùy tiện cho Go/Python app |
| `SIGHUP` | Thường được một số daemon dùng reload config | Chỉ xử lý khi app hỗ trợ đúng semantics | Không phải tín hiệu restart thống nhất của mọi container |
| `SIGKILL` | Kernel cưỡng bức kết thúc, không có userspace cleanup | Thiết kế dữ liệu/khôi phục chịu được kill đột ngột | Không thể bắt bằng `trap` hoặc handler |
| `SIGCHLD` | Child đổi trạng thái/kết thúc | Parent/init có thể dùng để `wait`/reap | Chỉ nhận SIGCHLD không tự làm zombies biến mất |

**Windows containers** có cơ chế kết thúc và process APIs khác Linux; các quy tắc SIGTERM/PID namespaces trong bài này áp dụng trọng tâm cho **Linux containers**. Không bê nguyên mô hình này sang Windows hosts hoặc những runtime không dùng Linux PID namespace.

### 5.2. Luồng `docker stop`

Đối với Docker Engine Linux, `docker stop` gửi **stop signal đã được cấu hình** tới tiến trình chính, chờ **grace timeout**, sau đó gửi `SIGKILL` nếu process chưa dừng. Nếu không đặt `STOPSIGNAL` hay runtime override thì thường dùng `SIGTERM`. Mặc định daemon Docker hiện mô tả timeout thường là **10 giây cho Linux container** nếu không được cấu hình riêng; có thể điều chỉnh theo runtime/CLI. Không dùng con số đó như bảo đảm chung cho Kubernetes, Compose hoặc daemon với cấu hình khác.

```mermaid
sequenceDiagram
    participant O as Operator / orchestrator
    participant D as Docker daemon/runtime
    participant P as PID 1 trong container
    O->>D: docker stop / yêu cầu dừng
    D->>P: StopSignal (thường SIGTERM)
    Note over D,P: Grace timeout bắt đầu được tính
    alt App xử lý tín hiệu và thoát trong hạn
      P->>P: Dừng nhận việc, drain, flush, reap
      P-->>D: Exit code / process exited
      D-->>O: Stop hoàn tất
    else App không thoát trước deadline
      D->>P: SIGKILL (bất khả bắt)
      D-->>O: Forced stop
    end
```

Các tình huống `docker kill --signal=TERM` hoặc `docker kill --signal=KILL` **khác** với stop có grace period; tên lệnh “kill” có thể gửi tín hiệu do người dùng chọn, nhưng mặc định của `docker kill` thường là `SIGKILL`. Cần phân biệt trong bài test và không dùng `docker kill` mặc định để đo khả năng graceful shutdown.

### 5.3. `STOPSIGNAL` là default metadata, không phải cơ chế forwarding

```dockerfile
FROM example/runtime:approved-tag
COPY ./server /opt/app/server
USER 10001:10001
STOPSIGNAL SIGTERM
ENTRYPOINT ["/opt/app/server"]
```

`STOPSIGNAL` xác định signal Docker dùng khi dừng container; runtime có thể cho override bằng `--stop-signal` hoặc cấu hình orchestrator. **Đặt `STOPSIGNAL SIGTERM` không sửa được shell wrapper** đang là PID 1 và không forward tín hiệu. App vẫn phải có handler và shutdown logic tương ứng.

Với những server như Nginx có thể tài liệu hóa `SIGQUIT` cho graceful shutdown theo semantics của server, chỉ đặt `STOPSIGNAL SIGQUIT` sau khi đã xác minh **binary, config, runtime và endpoint behavior**. Không chọn tín hiệu khác TERM chỉ để tránh một lỗi đang do shell entrypoint gây ra.

### 5.4. Timeout phải lớn hơn ngân sách shutdown thực tế

Giả sử một HTTP service cần tối đa 3 giây cho traffic drain, 20 giây cho in-flight requests và 4 giây để flush telemetry/đóng tài nguyên. Tổng lý thuyết là **27 giây**, chưa tính độ trễ runtime, preStop hooks hoặc process scheduling. Nếu Docker stop timeout vẫn 10 giây, service có thể bị `SIGKILL` trước khi hoàn tất.

Ví dụ dùng trên **container lab đã được cấp quyền**:

```bash
# Thay secureapp:lab bằng image đã build trong lab.
# Gán stop budget riêng cho container khi tạo.
docker run -d --name secureapp-signal-lab \
  --stop-timeout 40 \
  -p 127.0.0.1:18080:8080 \
  secureapp:lab

# Gửi stop signal và chờ theo thời hạn đã cấu hình.
docker stop --timeout 40 secureapp-signal-lab

# Chỉ đọc kết quả sau stop (container chưa được xóa).
docker inspect secureapp-signal-lab \
  --format 'Exit={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}'
docker logs secureapp-signal-lab

# Chỉ xóa container kiểm thử thuộc quyền sở hữu lab.
docker rm secureapp-signal-lab
```

`--timeout` của Docker CLI là **số giây chờ trước khi cưỡng bức dừng**, không phải thời gian ứng dụng được bảo đảm tuyệt đối trong mọi hoàn cảnh. **Không chạy lệnh `docker stop` trên container production ngoài change window** chỉ để học về signal. Khi sử dụng Compose hoặc Kubernetes, budget và signal selection có cấu hình riêng; phải xác nhận trên deployment thực tế.

### 5.5. Shutdown bị ép do OOM và node failure

Ứng dụng có thể không nhận `SIGTERM` trước khi chết vì **OOM kill**, node power loss, kernel crash, runtime failure hoặc forceful deletion. Trong các trường hợp đó, `finally`, `defer`, signal handler và `preStop` **không được bảo đảm chạy**. Vì thế ứng dụng cần giao dịch atomic khi phù hợp, idempotency, message acknowledgements đúng thời điểm, WAL/backup/restore và cơ chế retry an toàn. Graceful shutdown **giảm rủi ro phổ biến** chứ không thay thế crash recovery.

## 6. Shell entrypoint script: dùng `exec` để giữ đường tín hiệu trực tiếp

### 6.1. Mẫu script đúng cho một ứng dụng foreground

Giả sử image có `/opt/app/server` hỗ trợ các cờ `--listen` và `--log-format`, cần đọc biến môi trường `APP_PORT`, nhưng chương trình chưa hỗ trợ đọc biến này trực tiếp. Một wrapper shell **rất ngắn**:

```sh
#!/bin/sh
set -eu

# Biến phải được cấp qua config runtime đã kiểm soát.
# Chỉ cho phép port theo policy của ứng dụng; đây là ví dụ về default.
port="${APP_PORT:-8080}"

# exec THAY shell bằng server; "$@" giữ nguyên ranh giới các đối số CMD.
exec /opt/app/server --listen ":${port}" "$@"
```

Dockerfile đi kèm:

```dockerfile
FROM example/runtime-with-sh:approved-tag
WORKDIR /opt/app
COPY --chown=0:0 --chmod=0555 ./server /opt/app/server
COPY --chown=0:0 --chmod=0555 ./entrypoint.sh /usr/local/bin/entrypoint.sh
USER 10001:10001
STOPSIGNAL SIGTERM
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["--log-format", "json"]
```

Sau khi wrapper chạy `exec`, **shell không còn là parent trung gian**; app trở thành process chính (giữ PID trong namespace), nhận `SIGTERM` theo runtime. `"$@"` truyền từng đối số chính xác kể cả khi có whitespace; khác với `$*`, `"$*"` hoặc `$@` không quote, vốn có thể gộp/tách args sai.

**Các điều kiện:** Image phải thực sự có `/bin/sh` phù hợp với shebang, script có executable bit, không dùng line endings làm shebang sai (`CRLF` có thể gây lỗi trên Linux) và server phải hỗ trợ những cờ trong mẫu. Nếu server tự đọc biến `APP_PORT`, **ưu tiên `ENTRYPOINT ["/opt/app/server"]` trực tiếp** và bỏ wrapper không cần thiết.

### 6.2. Những mẫu wrapper sai cần nhận diện

```sh
#!/bin/sh
# ANTI-PATTERN: shell không exec, có thể không forward TERM tới app.
/opt/app/server --listen :8080
```

```sh
#!/bin/sh
# ANTI-PATTERN: app nằm background, shell chỉ wait mà không có
# signal forwarding / child lifecycle contract được chứng minh.
/opt/app/server &
wait
```

```sh
#!/bin/sh
# ANTI-PATTERN: shell chạy một child rồi bị giữ sống dù child đã chết.
/opt/app/server &
tail -f /dev/null
```

Đặc biệt, `ENTRYPOINT ["/bin/sh", "-c", "/opt/app/server"]` **không tương đương** với `ENTRYPOINT ["/opt/app/server"]`. Nếu shell cần thực thi một chuỗi lệnh rồi `exec` app, kiểm tra cẩn thận **cách CMD/CLI arguments được truyền vào `sh -c`**: đối số đầu sau command string được dùng làm `$0` của shell, không tự nối giống pattern direct exec. Wrapper file có `"$@"` thường dễ hiểu và dễ test hơn.

### 6.3. Không chạy migration dài trong PID 1 wrapper

Một wrapper dạng `migrate-database && exec app` có thể hợp lý trong vài workflow nhưng cũng có rủi ro: migration kéo dài, schema thay đổi không tương thích khi scale nhiều replicas, thiếu quyền secret, lock lâu, khó rollback và signal handler chưa tồn tại trong lúc migration. Với Kubernetes, thường nên tách migration có control riêng thành **Job hoặc bước release có khóa/idempotency**, không biến mọi replica app thành schema migrator.

Nếu buộc có initialization trước `exec`, giữ **ngắn, có timeout, idempotent, ghi log và test tín hiệu trong giai đoạn init**. Không bật `sudo`, rootful socket hay privileged chỉ để thực thi lệnh mà runtime image không cần.

### 6.4. Khi script bắt buộc quản lý child, `exec` đơn thuần không đủ

Nếu yêu cầu có **nhiều process** cùng sống như app + converter + cron, `exec` vào một app không giúp tự supervise process còn lại. Viết handler `trap`, forward tín hiệu đến đúng process/group và `wait` có thể làm được nhưng dễ sai trong POSIX shell (signal arrival race, background children, `wait` bị interrupt, process group và exit code). Với môi trường production, cân nhắc **tách thành các container/workloads riêng** hoặc dùng init/supervisor được hỗ trợ với tests.

## 7. Khi nào cần init tối giản như Tini hoặc `--init`?

### 7.1. Ba kiến trúc vòng đời

| Kiến trúc | Ai là PID 1? | Khi phù hợp | Bẫy thường gặp |
| --- | --- | --- | --- |
| **App trực tiếp** | HTTP server/worker chính | App có handler tín hiệu và quản lý child của chính nó | Nếu spawn unmanaged/grandchild, có thể để zombie hoặc orphan |
| **Init tối giản + app** | Một init như Tini; app là child | App/SDK spawn process; cần forward signals và reap zombies | Init không thay app graceful shutdown hoặc cơ chế commit dữ liệu |
| **Supervisor nhiều service** | Supervisor/init đa chức năng | Image thực sự phải chạy nhiều daemon có lifecycle phụ thuộc nhau | Phức tạp, khó health/restart độc lập; không dùng để thay orchestration khi có thể |

Tini, `dumb-init` hoặc một init phù hợp có thể thực hiện các việc như **forward signal, reap children và quản lý exit status** theo tài liệu/flag đã xác minh. Với Docker Engine, có thể dùng `docker run --init` trong môi trường được hỗ trợ để chèn một init; đây là **tùy chọn runtime**, không tự là một Dockerfile instruction. Khi dùng trong image, binary init phải được lấy từ nguồn tin cậy, kiểm tra phiên bản/kiến trúc/digest và được chạy với quyền tối thiểu.

```bash
# Ví dụ trong LAB; chỉ khi Docker daemon hỗ trợ --init.
# Tránh dùng production chỉ để khảo sát process tree.
docker run -d --name lifecycle-init-lab \
  --init --stop-timeout 40 \
  secureapp:lab

# Đọc process tree phía container qua Docker, tùy runtime/OS support.
docker top lifecycle-init-lab

docker stop --timeout 40 lifecycle-init-lab
docker rm lifecycle-init-lab
```

Nếu image có binary init được kiểm soát, một pattern minh họa là:

```dockerfile
# Chỉ minh họa sau khi binary /sbin/tini đã được cung cấp tin cậy.
ENTRYPOINT ["/sbin/tini", "--", "/opt/app/server"]
CMD ["--listen", ":8080"]
```

Với Tini, tùy chọn **`-g`** có thể dùng khi cần forward signal đến **process group** theo tài liệu Tini, nhưng lựa chọn này phải cân nhắc: cả helper/child trong group có thể nhận tín hiệu cùng lúc, có thể phá cleanup orchestration riêng của app. Không bật tùy chọn theo “best practice” chung nếu chưa hiểu process tree. Tính năng *subreaper* cũng có điều kiện về process hierarchy; kiểm chứng từ tài liệu/version thực tế.

### 7.2. Init không tự bảo đảm graceful shutdown

Một init có thể truyền `SIGTERM` cho app đúng nhưng app **không đóng connection hoặc không commit transaction**. Khi hết grace, app vẫn có thể bị kill. Muốn chứng minh hợp lệ phải có **bằng chứng từ ứng dụng**: readiness chuyển trạng thái, ngừng nhận job mới, request đang chạy hoàn thành, không mất/duplicate dữ liệu ngoài semantics đã công bố và container exit đúng thời hạn.

### 7.3. Khác biệt giữa init bên trong image và Kubernetes `initContainers`

Kubernetes **`initContainers` thông thường** chạy công việc chuẩn bị **trước** containers chính; chúng **không phải** tiến trình PID 1 tiếp tục forward signals cho app trong suốt vòng đời. Cũng không nên giả định Kubernetes có trường PodSpec tương đương Docker `--init` cho mọi runtime. Nếu cần init trong Linux container của Kubernetes, thiết kế image có init binary, hoặc app tự quản lý child processes; lựa chọn nào hợp lệ phụ thuộc OCI/CRI/runtime và policy của cluster.

Một số sidecar native trong Kubernetes được biểu diễn bằng **restartable init containers** (`restartPolicy: Always`) và có quy tắc lifecycle riêng; không đồng nhất chúng với init process kiểu Tini. Tên giống nhau không có nghĩa vai trò signal forwarding giống nhau.

### 7.4. Một process chính là mục tiêu, không phải cấm mọi child process

Khuyến nghị “one process per container” là cách đơn giản hóa **lifecycle, health, scale và quyền**, không cấm ứng dụng dùng thread hoặc spawn process con phục vụ công việc (ví dụ ffmpeg, Chromium, worker subprocess). Khi có children, phải làm rõ:

1. Process chính đang chạy foreground và **biết thời điểm hệ thống yêu cầu dừng**.
2. Child process nào cần được dừng ngay, child nào có thể hoàn tất trong thời hạn?
3. Ai gửi signal/kill tới child và ai `wait` để giải phóng PID entry?
4. Nếu child không thoát trong deadline, ai terminate và ghi log kết quả?
5. Nếu parent crash, cơ chế recovery nào tránh job bị xử lý trùng hoặc orphan processes?

## 8. Graceful shutdown là giao thức ứng dụng, không chỉ là `signal.Notify`

### 8.1. Thứ tự ngừng có chủ đích

Một HTTP API có state/database nên có trình tự tổng quát:

1. **Nhận stop signal** và ghi nhận **thời điểm bắt đầu** cùng nguyên nhân nếu biết.
2. **Chuyển readiness sang không sẵn sàng** để hệ thống điều phối giảm gửi traffic mới. Sự thay đổi readiness/EndpointSlice **không xảy ra tức thì trên mọi dataplane**.
3. **Drain kết nối/không nhận công việc mới**; cân nhắc một khoảng chuyển tiếp nhỏ được cấu hình, thay vì `sleep` ngẫu nhiên vô hạn.
4. **Chờ công việc đang xử lý** với ngân sách cụ thể. Nếu không hoàn tất, dùng cơ chế cancel/rollback theo semantics ứng dụng.
5. **Commit/rollback giao dịch**, flush log/telemetry theo khả năng, đóng DB/network/consumer và giải phóng lock/lease hợp lệ.
6. **Reap children, exit** trước khi kubelet/Docker hết grace; ghi duration và số công việc chưa hoàn tất.

```mermaid
sequenceDiagram
    participant C as Client / queue
    participant O as Orchestrator
    participant A as App PID 1
    participant DB as Database / state store
    O->>A: SIGTERM / stop signal
    A->>A: readiness=false, record shutdown start
    Note over O,A: Cập nhật routing async; grace đang giảm
    A->>C: Ngừng lấy việc mới / drain connections
    A->>DB: Hoàn tất hoặc rollback công việc đang xử lý
    DB-->>A: Commit / rollback result
    A->>A: Close, wait children, flush bounded telemetry
    A-->>O: Exit trước deadline
```

Không có một khoảng `sleep 5` đúng cho mọi cluster. Cần đo **thời gian EndpointSlice/load balancer cập nhật**, loại kết nối (HTTP/1.1 keep-alive, HTTP/2, WebSocket/gRPC, TCP long-lived), thời gian xử lý request và ngân sách stop thực tế. `preStop sleep` chỉ là một công cụ chuyển tiếp có chi phí grace, không thay thế **app signal handler**.

### 8.2. Lập ngân sách shutdown trước khi cấu hình

Ví dụ **giả định** cho một API:

| Hạng mục | Ngân sách tối đa minh họa | Điều phải đo |
| --- | --- | --- |
| Routing/readiness transition | 3 giây | EndpointSlice / load balancer propagation thực tế |
| Hoàn tất in-flight requests/DB operations | 22 giây | P99 latency và longest accepted job |
| Đóng connection, flush/log, process reaping | 4 giây | Shutdown callbacks, log/event delivery |
| Runtime/network overhead + margin | 6 giây | Sai số scheduling và observability |
| **Tổng kế hoạch** | **35 giây** | Cần budget ít nhất 35 giây khi điều kiện test phù hợp |

Khi đặt Kubernetes `terminationGracePeriodSeconds: 40` hoặc Docker stop timeout 40 giây, **các công việc bên trong phải tự có deadline nhỏ hơn** để lại margin. Nếu `preStop` mất 15 giây, phần thời gian đó **đã lấy từ grace period**; đừng cộng `preStop` như một khoản thời gian ngoài ngân sách. Với một job hợp pháp có thể chạy 5 phút, không tự tăng grace vô hạn: có thể cần **job queue/checkpoint** và requeue an toàn thay vì giữ Pod đang terminate quá lâu.

### 8.3. Readiness khác với liveness và startup

| Cơ chế | Mục đích | Đánh giá khi shutdown |
| --- | --- | --- |
| **Readiness** | Cho service/router biết Pod hiện nên nhận traffic hay không | App có thể đổi readiness sang false khi vào drain, nhưng propagation có độ trễ |
| **Liveness** | Cho kubelet biết app có bị treo và cần restart không | Không coi việc app đang drain là lỗi liveness nếu app vẫn tiến triển bình thường |
| **Startup probe** | Cho app thời gian khởi tạo khi cần | Không giải quyết xử lý SIGTERM sau startup |
| **HEALTHCHECK Docker** | Báo tình trạng container theo command/test của image | Không tự là signal handler hoặc gửi TERM tới child process |

Trong Kubernetes, **Pod Terminating/EndpointSlice ready=false** và **application readiness endpoint** là các lớp có thể tương tác nhưng không hoàn toàn đồng bộ. Đối với rolling deployments có connection dài, cần quan sát cả khả năng kết thúc request đang chạy và liệu traffic mới có tiếp tục tới Pod trong thời gian ngắn khi endpoints cập nhật hay không.

### 8.4. Worker theo queue: commit và acknowledgment đúng thời điểm

Đối với worker tiêu thụ message, khi nhận TERM cần **dừng fetch message mới**, hoàn tất hoặc checkpoint công việc đang xử lý trong thời gian cho phép. Chỉ **ack** sau khi kết quả đã được ghi bền vững theo contract của queue/DB; nếu không kịp hoàn tất, để message được redeliver hoặc dùng cơ chế retry/requeue của hệ thống. Vì redelivery có thể xảy ra cả ngoài shutdown, handler phải **idempotent** hoặc có deduplication key.

| Tình huống | Rủi ro nếu kết thúc sai | Thiết kế phù hợp |
| --- | --- | --- |
| Ack trước khi commit DB | Mất message mà dữ liệu chưa ghi | Commit bền vững rồi ack theo semantics broker |
| Commit DB xong nhưng chưa ack thì bị kill | Message có thể redeliver, tạo tác động trùng | Idempotency key, dedupe hoặc transactional outbox |
| Worker tiếp tục nhận việc sau TERM | Grace bị quá tải, khó thoát đúng hạn | Ngừng polling/consumer, chờ bounded in-flight |
| File export đang ghi dở | File nửa chừng bị reader dùng | Ghi temp file, fsync/atomic rename khi FS phù hợp, checksum/commit marker |
| Child converter còn chạy | Orphan/zombie, output thiếu | Parent quản lý process group/child cancel + wait hoặc init phù hợp |

**Không đồng nhất `SIGTERM` với một database transaction rollback tự động.** Signal handler không nên trực tiếp sửa nhiều tài nguyên trong hoàn cảnh khó kiểm soát; ưu tiên thông báo shutdown cho main loop hoặc framework lifecycle hook, nơi các transaction/context/deadline được quản lý nhất quán.

### 8.5. Bảo vệ dữ liệu và secrets trong shutdown

Không log JWT, password, client private key hay SQL bind data trong callback shutdown. Tránh quá trình “flush debug” ghi sensitive env/heap dump ra disk mặc định. Với secrets đang được rotate, shutdown không được giả định token sẽ còn hiệu lực đến khi hoàn thành mọi request; app cần phản ứng phù hợp khi credential bị revoke. Với stateful service, kiểm tra crash consistency ngay cả khi không có TERM.

## 9. Ví dụ thực hành: HTTP server Go nhận SIGTERM và dừng hữu hạn

### 9.1. Mục đích ví dụ

Đoạn code sau là một HTTP server **đơn process**, có `/readyz`, request `/work` giả lập tác vụ đang chạy, handler TERM/INT, khoảng chuyển tiếp routing ngắn và shutdown deadline. Nó giúp học viên thấy `ENTRYPOINT ["/app/server"]` cần đi cùng **logic ứng dụng**, chứ không đủ chỉ có Dockerfile.

Đây là ví dụ **dành cho lab**: chưa có TLS, authorization, DB, queue hoặc tracing hệ thống thật; không dùng trực tiếp làm API công khai. Trong sản phẩm thực, readiness phải phản ánh cả phụ thuộc thiết yếu theo chiến lược của service, và timeouts phải được tính theo SLO.

```go
package main

import (
    "context"
    "errors"
    "flag"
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
    listen := flag.String("listen", ":8080", "HTTP listen address")
    flag.Parse()

    var ready atomic.Bool
    ready.Store(true)

    mux := http.NewServeMux()
    mux.HandleFunc("/healthz", func(w http.ResponseWriter, r *http.Request) {
        // Process vẫn sống khi đang drain, không đánh dấu liveness failure.
        _, _ = w.Write([]byte("alive"))
    })
    mux.HandleFunc("/readyz", func(w http.ResponseWriter, r *http.Request) {
        if !ready.Load() {
            http.Error(w, "draining", http.StatusServiceUnavailable)
            return
        }
        _, _ = w.Write([]byte("ready"))
    })
    mux.HandleFunc("/work", func(w http.ResponseWriter, r *http.Request) {
        // Tác vụ giả 3 giây; hủy khi client/request bị cancel.
        select {
        case <-time.After(3 * time.Second):
            _, _ = w.Write([]byte("work complete"))
        case <-r.Context().Done():
            return
        }
    })

    server := &http.Server{
        Addr:              *listen,
        Handler:           mux,
        ReadHeaderTimeout: 5 * time.Second,
        IdleTimeout:       30 * time.Second,
    }

    serveErr := make(chan error, 1)
    go func() { serveErr <- server.ListenAndServe() }()

    signalCtx, stopSignals := signal.NotifyContext(
        context.Background(), syscall.SIGTERM, syscall.SIGINT,
    )
    defer stopSignals()

    select {
    case err := <-serveErr:
        // Thất bại startup/listener là lỗi, không chờ SIGTERM vô hạn.
        if err != nil && !errors.Is(err, http.ErrServerClosed) {
            log.Fatalf("http server error: %v", err)
        }
        return
    case <-signalCtx.Done():
        log.Print("stop signal received")
    }
    stopSignals() // Khôi phục signal behavior; không nhận signal lặp mãi.

    // Cho readiness probe thời gian thấy trạng thái draining.
    ready.Store(false)
    time.Sleep(2 * time.Second) // Chỉ minh họa; đo và điều chỉnh ở staging.

    shutdownCtx, cancel := context.WithTimeout(context.Background(), 25*time.Second)
    defer cancel()

    if err := server.Shutdown(shutdownCtx); err != nil {
        log.Printf("graceful shutdown incomplete: %v", err)
        _ = server.Close() // Close cưỡng bức kết nối còn lại.
        os.Exit(1)
    }

    fmt.Println("graceful shutdown complete")
}
```

**Những điều cần hiểu khi dùng ví dụ:**

- `http.Server.Shutdown` đóng listener, chờ **active connections** thành idle theo ngữ nghĩa của thư viện Go, có deadline. Các **hijacked connections** (ví dụ một số WebSocket implementations) và những protocol/long-lived streams đặc thù cần shutdown riêng.
- `ready.Store(false)` làm `/readyz` trả `503`, nhưng **không tự thay đổi Kubernetes Pod EndpointSlice ngay lập tức**. Khoảng chuyển tiếp 2 giây chỉ để minh họa; khi deployment thật cần đo propagation và dự phòng trong grace budget.
- Request `/work` mô phỏng 3 giây và có `r.Context()`; app thật cần DB transactions, queue acknowledgments và cleanup theo nghiệp vụ, không chỉ một `time.After`.
- `os.Exit(1)` làm chương trình thoát ngay, **không chạy các `defer`**; trong nhánh hết hạn, ví dụ chọn thất bại rõ ràng sau `server.Close()`. Ứng dụng thật cần ghi metric/lưu evidence có giới hạn trước khi exit.
- `SIGKILL`, OOM hoặc node crash vẫn khiến code shutdown không được chạy. Tính toàn vẹn phải được thiết kế để chịu những tình huống đó.
- Vì code chưa xử lý signal lặp đặc biệt, mọi framework/SDK spawning child processes phải được quản lý riêng; ví dụ này chỉ minh họa một HTTP server tiêu chuẩn.

### 9.2. Dockerfile multi-stage cho Go server

```dockerfile
# syntax=docker/dockerfile:1
# Ví dụ minh họa; CI production phải pin base image digest đã duyệt.
FROM golang:1.25-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build \
    -trimpath -o /out/server ./cmd/server

FROM gcr.io/distroless/static-debian12:nonroot AS runtime
WORKDIR /opt/app
COPY --from=build --chown=0:0 --chmod=0555 /out/server /opt/app/server
USER 65532:65532
STOPSIGNAL SIGTERM
EXPOSE 8080
ENTRYPOINT ["/opt/app/server"]
CMD ["--listen", ":8080"]
```

Giả định repository có `go.mod`, `go.sum` và code ở `./cmd/server`. Image cuối **không chứa shell**, nên exec-form binary là phù hợp. Build cần có target architecture chính xác, dependency pinning, SBOM/scanning/provenance và base image digest theo policy; ví dụ dùng tag chỉ để người học thấy cấu trúc. `STOPSIGNAL SIGTERM` chọn signal, còn **handler Go mới thực sự tạo graceful shutdown**.

**Liên kết bảo mật:** Runtime dùng UID non-zero và mã thực thi owner root read-only. Dù vậy, điều này không bảo vệ một app có RCE khỏi đọc secret được mount hay gọi Kubernetes API với token quá quyền. Chạy trong cluster cần bổ sung seccomp, capabilities tối thiểu, network policy, service account/RBAC và runtime monitoring.

### 9.3. Phép thử ứng dụng với ngân sách stop đã chọn

Trong lab có Docker daemon được phép sử dụng và image Go đã build thành `go-lifecycle:lab`:

```bash
# Tạo container không tự xóa để có thể xem kết quả sau stop.
docker run -d --name go-lifecycle-lab \
  --stop-timeout 40 \
  --read-only --cap-drop ALL \
  --security-opt no-new-privileges:true \
  -p 127.0.0.1:18080:8080 \
  go-lifecycle:lab

# Kiểm tra ứng dụng đang ready.
curl --fail http://127.0.0.1:18080/readyz

# Từ một terminal khác, gọi /work trong lúc yêu cầu dừng được gửi.
curl --fail http://127.0.0.1:18080/work

# Gửi tín hiệu stop có grace rõ ràng.
docker stop --timeout 40 go-lifecycle-lab

# Đọc log, exit status và nguyên nhân do runtime quan sát.
docker logs go-lifecycle-lab
docker inspect go-lifecycle-lab \
  --format 'Exit={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}'

# Chỉ dọn container thử nghiệm của bài.
docker rm go-lifecycle-lab
```

Lệnh trên là **kịch bản có hai terminal**, không phải script shell tự động đồng thời gọi `/work` và stop; muốn đo tác vụ đang chạy phải phối hợp thời gian thực hoặc viết test harness. **Kỳ vọng**: signal tới app, log nhận shutdown, app dừng đúng hạn; nếu `/work` đang active và client không tự cắt kết nối, nó có thể hoàn tất trong grace. Kết quả còn phụ thuộc mạng và lịch gọi; chỉ kết luận sau khi có recorded timestamps, request results và container events. Không đánh dấu `PASS` dựa vào log `graceful shutdown complete` nếu chưa xác minh **yêu cầu thực tế không bị mất**.

## 10. Ứng dụng sinh nhiều process: subprocess, cron, conversion và jobs

### 10.1. Một tiến trình chính vẫn có thể có children

Các dịch vụ có thể spawn `ffmpeg`, trình duyệt headless, công cụ chuyển đổi PDF, `git`, thư viện native hoặc worker pool. Một Dockerfile exec-form trực tiếp chỉ bảo đảm **không có shell trung gian do Dockerfile tạo ra**; nó **không bảo đảm** ứng dụng đã kiểm soát mọi process được spawn bởi SDK hoặc script.

Khi thiết kế shutdown, phân loại child processes:

| Loại child | Nghĩa vụ khi dừng | Hậu quả nếu bỏ sót |
| --- | --- | --- |
| Child thực thi một request HTTP | Cho hoàn tất nếu còn trong budget; nếu không thì cancel và cleanup | Request lỗi, output/cấu trúc file dở dang |
| Batch job có checkpoint/queue | Ngừng nhận job mới, checkpoint/ack theo dữ liệu bền vững | Mất job hoặc xử lý trùng do ack sai |
| Process phụ trợ luôn chạy (proxy/converter pool) | Gửi tín hiệu theo thứ tự và đợi exit | Orphan, zombie, mất telemetry hoặc kết nối |
| Child ngắn hạn nhiều lần | Reap sau khi kết thúc; giới hạn số lượng đồng thời | Nhiều zombie hoặc cạn PIDs |
| Child của plugin/code không tin cậy | Hạn quyền/cgroup/syscall và kiểm soát process tree | Resource exhaustion, hành vi runtime ngoài dự kiến |

### 10.2. Tại sao chỉ `kill $(jobs -p)` thường chưa đủ?

Shell job control chỉ theo dõi những job của shell đó; grandchild process có thể daemonize, chuyển process group hoặc được reparent. `kill` group sai có thể vô tình tín hiệu cả tiến trình khác, hoặc bỏ sót worker đã đổi session. Process ID cũng có thể được tái sử dụng nếu script thiết kế kém. Một production supervisor phải hiểu **process hierarchy/group/session**, gửi signal có phạm vi và `wait` để reap, có timeout/failure handling; không sử dụng script `killall`/`pkill` không giới hạn pattern trên host.

**Đường đơn giản hơn:** Tách các dịch vụ độc lập thành **nhiều containers/Pods** với health/resource/scale riêng, hoặc dùng một init/supervisor tin cậy đã được kiểm thử. Nếu các subprocess là một phần nghiệp vụ của app, **ứng dụng nên quản lý lifecycle bằng API process của ngôn ngữ** (Go `exec.Cmd`, Python `subprocess.Popen`, Java `ProcessHandle` ...) và hủy theo context/deadline.

### 10.3. Child reaping và bảo vệ resource limit

Giới hạn PIDs/cgroups và resource quotas vẫn cần ngay cả khi app đã reap tốt, vì bug hoặc actor có quyền thực thi có thể tạo nhiều process trong lúc chạy. Với Kubernetes, `resources.limits` CPU/memory không tự đặt giới hạn PIDs trong mọi cluster; cần xem node/kubelet PIDs management theo policy nền tảng. Không dùng `--privileged` hoặc quyền PID host chỉ để theo dõi child processes; runtime observability có thể thu được process tree theo cơ chế được phê duyệt.

### 10.4. Nếu child xử lý dữ liệu nhạy cảm

Tín hiệu dừng không tự đảm bảo child xóa mọi temp file/credential. Dùng **per-request temp directory** có owner/group đúng, file mode hẹp, hạn chế secret trong command-line arguments (có thể lộ qua process listing) và cleanup có timeout. Đối với file export, ưu tiên **ghi vào file tạm cùng filesystem rồi đổi tên atomic khi hỗ trợ** sau khi checksum/commit; nếu bị kill trước rename, hệ thống phải nhận biết file chưa hoàn tất và dọn đúng policy.

## 11. Kubernetes Pod termination: phối hợp ứng dụng với kubelet và traffic

### 11.1. Chuỗi kết thúc bình thường

Khi một Pod được yêu cầu xóa theo cơ chế graceful, Kubernetes ghi nhận thời hạn và kubelet bắt đầu xử lý trên node. Thông thường:

1. Pod được đánh dấu **Terminating**; control plane và EndpointSlice phản ánh thông tin kết thúc theo cơ chế **bất đồng bộ**. Các endpoint đang terminate không được coi là ready cho traffic thông thường, nhưng có thể còn kết nối đang chạy hoặc độ trễ dataplane.
2. Nếu container khai **`preStop` hook** và grace period không bằng 0, kubelet chạy hook **trước** khi yêu cầu container runtime gửi stop signal. **Đồng hồ grace bắt đầu trước `preStop`**, không bắt đầu lại sau hook.
3. Runtime được yêu cầu gửi stop signal đến **process chính của mỗi container**, thông thường `SIGTERM`, nhưng runtime có thể tôn trọng `STOPSIGNAL` trong image và một số phiên bản cluster có thể hỗ trợ override qua container lifecycle feature.
4. Ứng dụng xử lý stop signal, chuyển sang drain, hoàn tất công việc và thoát. Các container thông thường không có thứ tự dừng tổng quát được bảo đảm; native sidecar kiểu **restartable init container** có cơ chế thứ tự dừng riêng khi được phiên bản hỗ trợ.
5. Khi hết grace, kubelet/runtime thực hiện **forced termination** đối với process còn sống bằng `SIGKILL` theo cơ chế triển khai; việc xóa Pod có thể diễn ra khi kết thúc được xác nhận.

**Mặc định thường gặp** của `terminationGracePeriodSeconds` là **30 giây**, trừ khi Pod/config/operation thay đổi. Không nhầm thời gian này với mặc định khoảng 10 giây của Docker Engine Linux. Hành vi kubelet có thể khác tùy kubelet/CRI, tình trạng node và version; cần đo trên đúng cluster.

```mermaid
sequenceDiagram
    participant API as Kubernetes API / controller
    participant K as Kubelet trên node
    participant H as preStop hook (nếu có)
    participant C as Container PID 1
    participant E as EndpointSlice / traffic dataplane
    API->>K: Pod deletion có grace budget
    API->>E: Mark terminating / ready=false (async)
    opt Container khai preStop
      K->>H: Chạy hook khi grace đã bắt đầu
      H-->>K: Hook hoàn tất
    end
    K->>C: Runtime gửi stop signal
    C->>C: App readiness=false, drain, cleanup
    C-->>K: Exit trong grace
    Note over K,C: Nếu quá hạn và còn process: SIGKILL
```

Không suy rằng `preStop` luôn chạy trước khi EndpointSlice cập nhật hoặc ngược lại theo thời điểm cố định; các thành phần này có **độ trễ và điều kiện thực thi riêng**. **Forced deletion** và node failure có những bảo đảm yếu hơn graceful path; app phải có crash recovery.

### 11.2. Manifest Kubernetes phù hợp với ví dụ Go

```yaml
# Manifest LAB; image digest placeholder phải thay bằng digest thực.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lifecycle-api
  namespace: security-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: lifecycle-api
  template:
    metadata:
      labels:
        app: lifecycle-api
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 40
      securityContext:
        runAsNonRoot: true
        runAsUser: 65532
        runAsGroup: 65532
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.com/security-lab/lifecycle-api@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - containerPort: 8080
              name: http
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 2
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
```

Manifest **không đặt `preStop`** vì app đã có handler và readiness. Trong môi trường mà connection draining cần bước phối hợp bổ sung, đội vận hành có thể thêm hook **nhẹ, idempotent, có quyền tối thiểu**, rồi **tính thời gian hook vào cùng `terminationGracePeriodSeconds`** và test lại. Với image distroless không có shell/curl, **không giả định** `preStop.exec: ["sh", "-c", "sleep 5"]` sẽ chạy được; cần executable tồn tại hoặc HTTP hook/service logic được thiết kế thích hợp.

`REPLACE_WITH_REAL_DIGEST` không phải digest hợp lệ; namespace `security-lab`, readiness/health routes và resource budget phải được điều chỉnh theo service thật. Kubernetes probes và process lifecycle **không thay thế** TLS, application authorization, NetworkPolicy và image provenance. Không triển khai manifest minh họa trước khi có cluster compatibility/policy tests.

### 11.3. `preStop` hữu ích khi nào, và dễ sai ở đâu?

**Hữu ích** khi một ứng dụng legacy cần một tín hiệu “bắt đầu drain” mà bản thân không có cơ chế phù hợp, hoặc cần thao tác chuyển trạng thái được thiết kế rõ trước khi runtime gửi TERM. Nhưng cần tránh:

- `preStop` gọi `sleep 30` với Pod grace 30 giây, không còn budget cho app flush/close.
- `preStop` phụ thuộc một service bên ngoài không ổn định, treo đến hết thời hạn.
- `preStop.exec` gọi `bash`/`curl` nhưng image distroless không có binary đó.
- Hook được khai ở một sidecar nhưng app chính mới cần drain, hoặc hook gọi API công khai không có auth và bị actor từ ngoài lợi dụng để gây DoS.
- Hook được cho là **bảo đảm chạy** ngay cả khi node power loss, process đã chết hoặc force termination.

Kubernetes document nêu `preStop` phải hoàn tất trước khi TERM được gửi trong graceful path, nhưng thời hạn Pod vẫn tính từ trước hook. Một số tình huống khi hook đang chạy đến sát hết grace có thể có extension ngắn theo implementation; **không thiết kế dựa vào extension đó**.

### 11.4. Readiness, EndpointSlice và drain connections

Khi Pod đang terminate, EndpointSlice có thể giữ endpoint trong trạng thái terminating nhưng **`ready` của endpoint sẽ là `false`** cho mục đích routing thông thường; trường `serving` có thể mô tả tình trạng vẫn phục vụ những kết nối đang có theo phiên bản/đường triển khai. Cập nhật EndpointSlice và load balancer/CNI/kube-proxy là **bất đồng bộ**. App nên chuẩn bị cho trường hợp nhận request trong một khoảng ngắn sau khi đã nhận TERM hoặc khi route cũ chưa hết hiệu lực.

Một chiến lược thường gặp:

- Handler TERM đặt app **không ready**, giữ listener một khoảng drain transition đã đo trong staging khi cần, rồi ngừng accept và chờ in-flight.
- Service/proxy thiết lập timeouts/keep-alive phù hợp; kiểm tra client retry/idempotency khi kết nối bị ngắt.
- Với gRPC streaming, WebSocket, consumer queue hoặc upload lớn, định nghĩa semantics riêng; không tự coi HTTP `Shutdown` là đủ.
- Đo **tỷ lệ 5xx/reset, in-flight request completion, P99 shutdown latency và forced termination rate** trong rollout.

Không chỉ thêm `sleep 10` vào container startup hoặc shutdown rồi tuyên bố zero-downtime. Chất lượng drain là thuộc tính **của cả ứng dụng, Service routing, load balancer, deployment strategy và client behavior**.

### 11.5. Sidecars: đừng dựa vào thứ tự dừng ngầm

Với các container thông thường trong một Pod, không nên phụ thuộc vào một **thứ tự gửi TERM ngầm**; nếu main app cần proxy/telemetry sidecar còn sống tới lúc flush xong, phải thiết kế lifecycle rõ và thử trên runtime target. Với **native sidecars** được cấu hình như restartable init containers theo tính năng Kubernetes hỗ trợ, kubelet có cơ chế trì hoãn dừng các sidecar đến sau main containers và dừng theo thứ tự ngược khai báo. **Không tự áp quy tắc này cho mọi container chỉ có tên `sidecar`**.

Nếu grace của main app kéo dài hết budget, sidecar vẫn có thể bị cưỡng bức dừng, làm mất telemetry hoặc cleanup. Cần bounded flushing, logs bên ngoài container và phương án bù khi app/node crash.

### 11.6. Custom stop signal trong Kubernetes cần kiểm tra feature support

Image `STOPSIGNAL` có thể được một số runtime Kubernetes tôn trọng; không mặc định nó luôn bị bỏ qua. Kubernetes cũng mô tả khả năng cấu hình `lifecycle.stopSignal` theo **feature `ContainerStopSignals` có điều kiện phiên bản/feature gate**, chẳng hạn từ giai đoạn alpha ban đầu với yêu cầu Pod OS metadata. **Đừng đưa trường này vào manifest production mà chưa xác minh API version, feature gate và OS/CRI support**. Với ứng dụng mới, chọn và xử lý `SIGTERM` nhất quán thường giảm phụ thuộc vào tính năng đặc thù.

### 11.7. Những trường hợp không có graceful termination đầy đủ

`kubectl delete pod --force --grace-period=0`, node mất điện, OOM, storage disconnect hoặc lỗi runtime có thể kết thúc process không theo đường có TERM/`preStop` bình thường. Force deleting Pod trong Kubernetes có thể gỡ đối tượng API trước khi xác nhận mọi process cũ trên node đã dừng. Với StatefulSets/database/leader election, cách này **đặc biệt nguy hiểm** nếu workload cũ vẫn giữ tài nguyên/lease hoặc ghi dữ liệu. Không dùng force delete để “sửa” một server không xử lý TERM trước khi có runbook đánh giá tính nhất quán.

## 12. Docker Compose và runtime overrides: hai nơi thường gây lệch lifecycle

### 12.1. Docker Compose có cấu hình stop riêng

Một service Compose có thể chọn `stop_signal`, `stop_grace_period` và `init` theo khả năng phiên bản/implementation. Ví dụ **chỉ dùng trong lab**:

```yaml
services:
  lifecycle-api:
    image: secureapp:lab
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 40s
    user: "65532:65532"
    read_only: true
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    ports:
      - "127.0.0.1:18080:8080"
    tmpfs:
      - /tmp:rw,nosuid,nodev,size=32m
```

`init: true` không phải yêu cầu cho mọi app. Nếu server đã nhận TERM và reap children đúng, thêm init có thể không đem lại lợi ích đáng kể; nếu có child processes cần quản lý, init có thể hữu ích. **Không để Dockerfile, Compose và Kubernetes đưa ra ba default stop signal khác nhau mà chưa được giải thích**. Nên ghi rõ lệnh, configuration source và kiểm thử trên đúng deployment.

Một phép kiểm tra cấu hình Compose:

```bash
# Chạy ở project lab có file compose.yaml tương ứng.
docker compose config

# Chỉ đọc container đang chạy, không đổi gì trên production.
docker compose ps
```

`docker compose config` giúp xem cấu hình Compose đã resolve, nhưng **không chứng minh** process nhận TERM hay app flush đúng. Kiểm tra runtime với `docker inspect`, `docker top`, logs và stop test. Không dùng `docker compose down -v` trong môi trường chứa dữ liệu quan trọng vì có thể xóa volumes thuộc project.

### 12.2. Override `ENTRYPOINT`, `CMD` và signal một cách có chủ đích

| Nguồn override | Có thể thay đổi | Rủi ro |
| --- | --- | --- |
| `docker run image ARGS` | `CMD` default arguments | App không nhận đối số như kỳ vọng; dùng port/config khác |
| `docker run --entrypoint ...` | Executable entrypoint | Bỏ qua app handler và thay PID 1 bằng shell hoặc debug command |
| `docker run --stop-signal` / `--stop-timeout` | Signal/deadline | App nhận loại tín hiệu không được xử lý hoặc budget quá ngắn |
| Compose `entrypoint`, `command`, `init`, `stop_*` | Lifecycle của service | Config effective khác Dockerfile; cần kiểm chứng sau merge/override |
| Kubernetes `command`, `args` | Tương ứng với entrypoint/args của container image theo CRI | Shell wrapper được đưa vào ngoài ý muốn hoặc app không chạy |
| Kubernetes `terminationGracePeriodSeconds` và lifecycle | Deadline/hook/signal path | App chưa có thời gian drain, hook kéo hết grace |

Trong Kubernetes, trường `command` dạng array thường override image `ENTRYPOINT`, còn `args` override image `CMD` theo semantics của container runtime. **Không giả định mọi string được truyền qua shell để expand `$VAR`**; nếu cần thay environment trong command, dùng cơ chế Kubernetes/ứng dụng hỗ trợ (ví dụ `$(VAR_NAME)` theo rules của Kubernetes, khác `$VAR` shell) và test. Cách ít lỗi nhất vẫn là **app đọc config qua env/file một cách tường minh**.

### 12.3. Không dùng restart policy để che lỗi signal

`restart: always`, restart policy của Docker hoặc `restartPolicy` Kubernetes có thể làm service chạy lại sau exit/crash, nhưng **không sửa** vấn đề PID 1 không nhận TERM, child zombie, lost acknowledgments hay transaction dở dang. Nếu app cứ restart sau SIGKILL/OOM, hệ thống có thể tạo crash loop và tăng áp lực lên database/queue. Một release gate tốt yêu cầu **graceful stop pass** trước khi chấp nhận restart strategy.

## 13. Quan sát, chẩn đoán và phân loại lỗi shutdown

### 13.1. Nguồn bằng chứng phải liên kết với nhau

| Nguồn | Ví dụ quan sát | Giới hạn |
| --- | --- | --- |
| Final image config | `Entrypoint`, `Cmd`, `StopSignal`, `User` | Không mô tả toàn bộ runtime override |
| Container metadata | `.Path`, `.Args`, `StopSignal`, `State.ExitCode`, `State.OOMKilled` | Exit code một mình không chỉ ra toàn bộ nguyên nhân |
| Process tree | PID/PPID, foreground process, children/zombies | Process có thể thay đổi nhanh; không tự chứng minh graceful cleanup |
| Application logs/metrics | `shutdown_started`, `inflight`, `drain_complete`, duration, error | Log có thể mất nếu SIGKILL/node crash hoặc exporter dừng sớm |
| Kubernetes events | Pod deletion, liveness fail, termination state, OOMKilled | Sự kiện có retention và ordering hạn chế, không thay trace ứng dụng |
| Network/queue/DB | Request completion, 5xx/reset, duplicate/lag/ack, transaction status | Cần correlation ID và cơ chế đo ở downstream |
| Runtime/host/cgroup | PIDs, OOM kill, resource pressure, kernel/CRI logs | Cần quyền đọc phù hợp, không nên cấp privileged cho app để debug |

### 13.2. Những lệnh kiểm tra chỉ đọc

Ví dụ trên **container lab do team sở hữu**:

```bash
# Kiểm tra default image config, không khởi động image.
docker image inspect secureapp:lab \
  --format 'User={{.Config.User}} Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} StopSignal={{.Config.StopSignal}}'

# Kiểm tra executable/arguments/runtime state của container đang tồn tại.
docker inspect secureapp-signal-lab \
  --format 'Path={{.Path}} Args={{json .Args}} Exit={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}'

# Liệt kê process thuộc container theo cơ chế Docker top.
docker top secureapp-signal-lab

# Xem logs ứng dụng; không trích credentials ra ticket công khai.
docker logs --timestamps secureapp-signal-lab
```

Một số image hoặc tool versions không hiển thị tất cả field như nhau; kiểm tra Docker version và tài liệu Engine API nếu format trả empty/error. **Không dùng `docker exec sh` làm điều kiện bắt buộc** trên image distroless hoặc rootless. Nếu cần process introspection sâu, dùng agent quan sát đã được platform cấp quyền trong môi trường cho phép.

Với Kubernetes:

```bash
# Chỉ đọc trên namespace và workload mà học viên được phân quyền.
kubectl -n security-lab get deployment lifecycle-api -o yaml
kubectl -n security-lab get pods -l app=lifecycle-api -o wide
kubectl -n security-lab get events --sort-by=.lastTimestamp

# Thay <pod-name> bằng Pod mục tiêu trong lab; container log có thể biến mất
# sau khi Pod bị xóa, cần pipeline log ngoài Pod để lưu bằng chứng.
kubectl -n security-lab logs <pod-name> -c api --timestamps=true
kubectl -n security-lab describe pod <pod-name>
```

`kubectl logs --previous` hữu ích khi container đã restart trong **cùng Pod** và vẫn còn logs trước theo runtime retention; nó không bảo đảm lấy lại logs của Pod đã bị xóa. Thiết kế observability phải **đưa logs/metrics ra ngoài lifecycle của container** khi cần điều tra sự cố.

### 13.3. Ma trận lỗi thường gặp

| Triệu chứng | Nguyên nhân **có thể** | Phân biệt thế nào? | Hướng sửa đúng lớp |
| --- | --- | --- | --- |
| Docker stop luôn đợi hết timeout | Shell PID 1 không forward TERM, app không có handler hoặc child kẹt | Process tree, stop signal, app logs và runtime events | Exec form/exec wrapper, handler, init nếu cần, bounded child cleanup |
| App mất request cuối khi rollout | Đóng listener ngay, EndpointSlice/LB cập nhật chậm, in-flight bị hủy | Trace client/request, readiness transitions, 5xx/reset metrics | Drain transition đo được, client retries, graceful server shutdown |
| Mã 137 thường xuyên | SIGKILL do stop timeout, OOM hoặc nguyên nhân khác | `OOMKilled`, cgroup metrics, stop events/timestamps | Sửa theo nguyên nhân, không chỉ tăng grace bừa bãi |
| Mã 143 mà không có `shutdown complete` | Process có thể bị TERM mà không có handler/cleanup phù hợp | App logs, signal handler path, exit code source | Register handler, flush bounded telemetry, test real termination |
| Zombies tăng qua thời gian | Parent không reap, SDK spawn grandchildren, init không phù hợp | PID/PPID/process states, `wait` behavior | App reaping hoặc init/supervisor phù hợp, PIDs limit |
| Container exit ngay khi start | Foreground parent đã exit, app daemonize; startup exception/binary missing | Entrypoint/CMD effective, logs, process exit reason | App foreground, dùng đúng binary, startup failure rõ ràng |
| App không nhận CMD args | Shell-form ENTRYPOINT, override sai hoặc `sh -c` `$0`/`$@` | Inspect argv, test CLI args | Dùng exec-form ENTRYPOINT và CMD JSON theo từng arg |
| `CMD ["$PORT"]` không expand | Exec form không có shell expansion | Inspect argv, app logs | App đọc env hoặc wrapper `exec` quote đúng |
| Distroless `preStop.exec` báo không có `sh` | Image không có interpreter | Pod events/hook failure, image filesystem | Handler trong app hoặc hook executable/API phù hợp |
| `preStop` chạy gần hết grace | Hook blocking hoặc sleep quá dài | Hook duration, Pod grace, app logs | Rút gọn hook/tăng budget hợp lý; không dựa vào extension |
| Scale down queue worker gây duplicate/mất job | Ack trước commit, retry không idempotent | Broker/DB audit và correlation ID | Commit/ack đúng order, idempotency, checkpoint |
| Shutdown không bao giờ kết thúc | App đợi job vô hạn, DB close treo, child không thoát | Thread/process dump và deadline logs trong lab | Timeout, cancellation, bounded force-close và retry recovery |
| Shutdown log bị mất | Sidecar/collector đã dừng, SIGKILL hoặc stdout flush chậm | Sidecar lifecycle, external logging, timestamps | Buffered logging phù hợp, native sidecar policy, external audit |
| Healthcheck còn xanh khi app không hoạt động | `tail -f`/shell PID1 còn sống, liveness sai | Process tree, actual service probe | Foreground app là main process; probe đo đúng service |
| Một rollout làm lệch cấu hình | Compose/K8s command override hoặc `STOPSIGNAL` khác image | Effective config, YAML, Docker inspect | Chốt lifecycle contract và gate trước release |

### 13.4. Phân biệt lỗi chức năng, cấu hình và dấu hiệu an ninh

Một API timeout khi Pod đang terminate **có thể** là lỗi drain hoặc cấu hình deadline, không tự chứng minh có attacker. Ngược lại, nếu image bất ngờ chuyển từ exec-form app sang shell chạy lệnh ngoài dự kiến, `ENTRYPOINT` bị override, process con xuất hiện bất thường và registry digest không trùng release, đó là **security drift cần điều tra**. Các bước hợp lý:

1. Đối chiếu image digest, Dockerfile/OCI config, Pod/Compose effective config và history deployment.
2. Kiểm tra actor đã sửa quyền deploy, CI pipeline, registry hoặc environment variables hay không.
3. Phân tích process tree, mount/UID/capabilities và data/secret access có thể bị ảnh hưởng.
4. Đưa rollout về trạng thái an toàn theo change control; lưu evidence không chứa secrets.
5. Nếu có bằng chứng xâm nhập, kích hoạt IR cho container/node/credential thay vì chỉ chỉnh `CMD` và restart.

## 14. Kiểm thử tín hiệu và shutdown đúng cách trong CI/staging

### 14.1. Không kiểm tra bằng lệnh `kill -9` duy nhất

`SIGKILL` giúp kiểm tra **crash recovery**, nhưng không thể kiểm tra handler `SIGTERM`: handler sẽ không được gọi. CI nên có **hai lớp test tách biệt**:

- **Graceful path:** gửi TERM qua cơ chế orchestrator (`docker stop`, Pod delete với grace), xác minh app nhận, ngừng nhận công việc, hoàn tất in-flight theo budget và exit.
- **Abrupt path:** mô phỏng kill/connection loss ở **lab** để kiểm tra idempotency, retry, storage recovery, không kỳ vọng cleanup handler đã chạy.

Không tạo OOM/fork bomb hoặc dừng node production để chứng minh recovery; dùng VM/lab cô lập, dữ liệu giả và bounded test harness. Mọi phép test có owner và rollback của chính môi trường test.

### 14.2. Ma trận positive/negative tests

| Test ID | Test dương (hành vi cần hoạt động) | Test âm / failure scenario | Evidence bắt buộc |
| --- | --- | --- | --- |
| `SIG-01` | Exec-form app nhận TERM và log shutdown | Shell-wrapper anti-pattern không đạt trong lab đối chứng | Process tree, signal timestamp, runtime events |
| `SIG-02` | `CMD` args được truyền nguyên vẹn khi không override | CLI args chứa space không bị shell wrapper tách sai | Effective argv và app output |
| `SIG-03` | App xử lý TERM khi chính nó là PID 1 | PID 1 thiếu handler/forwarding bị phát hiện và release gate fail | Image config, runtime PID mapping, stop result |
| `SIG-04` | Child spawned được signal/reap đúng | Child cố ý treo trong lab không giữ parent quá deadline | PID count, exit statuses, resource metrics |
| `SIG-05` | In-flight HTTP request hoàn tất trong grace | Request vượt budget bị cancel/rollback theo policy | Request ID, client result, logs, P99 duration |
| `SIG-06` | Worker ngừng fetch và ack đúng sau commit | Kill giữa commit/ack không tạo kết quả trùng ngoài contract | Queue redelivery, DB record, dedupe key |
| `SIG-07` | Readiness chuyển false khi drain | Endpoint nhận traffic lâu bất thường bị phát hiện | Pod/EndpointSlice state, 5xx/reset rate |
| `SIG-08` | Kubelet/Compose stop budget đủ cho app | Grace ngắn gây forced termination được nhận diện trong lab | Actual stop duration, forced term reason |
| `SIG-09` | Rootless/non-root app dừng không cần privileged | Test buộc quyền root mới shutdown bị từ chối theo policy | UID/GID/capabilities, no-new-privs, test output |
| `SIG-10` | Crash recovery hoạt động khi không có handler | Forceful termination không làm mất dữ liệu bền vững theo contract | Backup/transaction/queue reconciliation |
| `SIG-11` | Init phù hợp forward TERM và reap child | Init bị bỏ hoặc signal group sai làm test fail có lý do | Process tree, init version, child status |
| `SIG-12` | Log và metric cuối được thu ngoài container | App/sidecar dừng bất ngờ không làm mất toàn bộ audit | Central logs, timestamps và collector status |

**Negative test phải xác định đúng lý do không đạt.** Ví dụ thiếu image hoặc port không mở khiến request fail **không chứng minh** graceful drain; app thiếu `SIGTERM` handler và bị kill sau timeout là negative reference, nhưng không nên dựng một image cố ý lỗi trong production chỉ để so sánh.

### 14.3. Kiểm tra static Dockerfile và final image config

Docker/BuildKit có build check **`JSONArgsRecommended`** giúp phát hiện một số trường hợp `ENTRYPOINT`/`CMD` dùng shell form có thể gây vấn đề signal forwarding. Một linter Dockerfile như Hadolint cũng có thể hỗ trợ review các patterns liên quan. Tuy nhiên static lint **không đánh giá được** thư viện app có xử lý TERM, child processes có được reap, hoặc `preStop`/grace của deployment đã đúng.

```bash
# Kiểm tra metadata của image final đã build trong CI LAB.
docker image inspect secureapp:lab \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} StopSignal={{.Config.StopSignal}} User={{.Config.User}}'

# BuildKit build check (nếu Docker/Buildx đang dùng hỗ trợ cú pháp này).
docker build --check -f Dockerfile .
```

**Giới hạn:** `--check` phụ thuộc Docker/BuildKit version và Dockerfile frontend. Nếu CI dùng builder khác, chọn linter/validator tương thích; không coi lỗi “unknown flag” là phát hiện vi phạm ENTRYPOINT. Phải chạy test động mới xác nhận signal path thực tế.

### 14.4. Mẫu test acceptance không phụ thuộc shell của image

Với distroless, có thể quan sát qua **process/HTTP API và Docker/Kubernetes control plane** thay vì `docker exec sh`. Kịch bản thử theo thứ tự:

1. Build image lab và ghi **image digest + OCI config**.
2. Khởi chạy bằng user/capabilities/rootfs policy gần production, đặt stop budget cụ thể.
3. Gửi một request có ID `req-123` và giữ nó đang xử lý; kiểm tra readiness.
4. Gửi `docker stop --timeout` hoặc Pod termination trong lab; ghi thời điểm signal.
5. Theo dõi readiness, response của `req-123`, việc accept request mới, close connections, exit time và exit code.
6. Đối chiếu data store/queue: request có commit một lần đúng contract không?
7. Kiểm tra **không có orphan/zombie process còn kéo dài** và logs/metrics cuối được thu đúng nơi.
8. Lặp test dưới canary traffic, load vừa phải và edge cases (long request, queue backlog, DB timeout, credential rotation), không chỉ health check.

### 14.5. Bản ghi evidence mẫu

```yaml
# Hồ sơ kiểm thử minh họa; KHÔNG PHẢI cấu hình Kubernetes.
verification_id: SIG-LIFECYCLE-EXAMPLE-01
environment: staging-lab
service: lifecycle-api
image_digest: REPLACE_WITH_APPROVED_IMAGE_DIGEST
container_runtime: REPLACE_WITH_RUNTIME_VERSION
entrypoint_config: '["/opt/app/server"]'
stop_signal: SIGTERM
stop_budget_seconds: 40
app_shutdown_budget_seconds: 27
expected_main_process: /opt/app/server
tests:
  - id: SIG-01
    expected: APP_RECEIVES_SIGTERM
    observed: NOT_RUN
  - id: SIG-05
    expected: INFLIGHT_COMPLETES_WITHIN_BUDGET
    observed: NOT_RUN
  - id: SIG-07
    expected: READINESS_FALSE_DURING_DRAIN
    observed: NOT_RUN
  - id: SIG-10
    expected: RECOVERY_WITHOUT_UNAUTHORIZED_DATA_LOSS
    observed: NOT_RUN
decision: INCONCLUSIVE
owner: platform-sre
evidence_reference: REPLACE_WITH_SECURE_REPORT
```

**Đừng điền `PASS` trước khi chạy test.** Cần có `expected`, `observed`, timestamps, environment, image/version, stop budget, chính sách runtime và owner. Kết quả request cuối/DB commit/queue ack thường quan trọng hơn một dòng log `SIGTERM received`.

## 15. Threat model: lifecycle sai làm tăng rủi ro gì?

### 15.1. Tài sản, actor và ranh giới tin cậy

| Actor hoặc trạng thái ban đầu | Đường tác động tới lifecycle | Tài sản có thể bị ảnh hưởng | Điều kiện cần xác minh |
| --- | --- | --- | --- |
| **Người vận hành/rollout controller** | Gửi yêu cầu stop/restart/scale down hợp lệ | Request in-flight, trạng thái DB, queue jobs, SLO | Signal, deadline và app cleanup đúng không? |
| **Contributor thay Dockerfile/CI** | Sửa `ENTRYPOINT`/`CMD` sang shell hoặc binary không mong đợi | Image provenance, startup behavior, telemetry, deploy integrity | Review/CI gates và quyền merge/release có ngăn được thay đổi không? |
| **Actor đã chiếm ứng dụng** | Gây request lâu, fork child, tác động dữ liệu hoặc kích hoạt resource exhaustion | Availability, PIDs, volumes/secrets được cấp | cgroups/limits, child supervision, timeout và quyền app |
| **Client/job hợp lệ nhưng xử lý lỗi** | Lặp request/ack, gửi command không idempotent | Giao dịch, tiền/dữ liệu, file export và event streams | Idempotency, retry, rollback, ack ordering |
| **Actor có quyền thay Pod/Compose** | Đổi `command`, stop timeout hoặc cấu hình privileged | Quyền runtime và control plane integrity | RBAC/authorization/admission, audit và baseline drift |
| **Sự cố kernel/node/storage** | SIGKILL/OOM/power loss không có graceful path | Dữ liệu bền vững, recovery time, queue consistency | Crash-safe design và backup/restore drills |

### 15.2. Những kịch bản bảo mật/vận hành cụ thể

**T-LIFE-01 — Shell PID 1 nuốt TERM:** Image có shell-form `ENTRYPOINT`, app là child và shell không forward stop signal. Khi rollout, request đang chạy bị kill lúc hết grace. **Không mặc định dữ liệu chắc chắn hỏng**; hậu quả phụ thuộc transaction/file/queue semantics. Kiểm soát: exec-form, signal handler, stop budget và positive test với in-flight request.

**T-LIFE-02 — Child process không được reap:** App spawn converter cho mỗi request nhưng không wait; theo thời gian zombies hoặc child orphan tích lũy. Đến khi chạm PIDs limit/resource pressure, service có thể giảm khả năng phục vụ. Kiểm soát: API subprocess quản lý lifecycle, init/reaping khi cần, PID/cgroup limit, metrics và test dài hạn.

**T-LIFE-03 — Worker ack sai thời điểm:** Để shutdown nhanh, worker ack queue trước khi DB commit. Nếu bị kill giữa hai bước, broker cho là job hoàn tất nhưng dữ liệu chưa được ghi. Ngược lại commit xong chưa ack có thể redelivery. Kiểm soát: acknowledgment sau durable commit, idempotency key/transactional outbox, deadline hợp lý và crash recovery tests.

**T-LIFE-04 — Unauthorized override entrypoint:** Một actor có quyền sửa release manifest đổi `command` sang shell chạy lệnh ngoài dự kiến hoặc bỏ handler. Đây không chỉ là vấn đề chất lượng Dockerfile: là **đường thay đổi executable/privilege ở control plane** nếu quyền deploy quá rộng. Kiểm soát: RBAC, admission policy, image provenance/digest, change approval và runtime drift monitoring.

**T-LIFE-05 — Timeout thấp che sự cố:** App cần 25 giây để flush nhưng Docker stop timeout chỉ 10 giây. Các lần restart làm tăng duplicate jobs, rollback phức tạp. Kiểm soát: đo shutdown duration, stop budget đồng bộ theo Docker/Compose/K8s và định nghĩa giới hạn công việc tối đa.

**T-LIFE-06 — Graceful shutdown endpoint bị lạm dụng:** Đội xây endpoint `/drain` công khai để `preStop` gọi; actor Internet có thể gọi và khiến app tự ngừng nhận request. Kiểm soát: chỉ cho hook/service account hợp lệ kích hoạt state change, dùng channel nội bộ hoặc handler TERM trực tiếp, không public endpoint quản trị không xác thực.

**T-LIFE-07 — Phơi lộ bí mật trong log shutdown:** Callback dump toàn bộ environment/process args để debug. Credential được ghi vào log tập trung/CI artefact và có thể bị truy cập. Kiểm soát: redaction/secret lifecycle, logging scope, không đưa token vào argv/env nếu có phương án tốt hơn và tránh dump nhạy cảm.

**T-LIFE-08 — Forced Pod deletion gây split-brain:** Một stateful workload đang terminate chậm bị `--force --grace-period=0`, đối tượng API mất trước khi node xác nhận process cũ đã dừng. Một replica mới có thể hoạt động trong khi actor cũ vẫn có tác động. Kiểm soát: application-level leases/fencing, database consistency, stateful runbook và tránh force deletion không được phê duyệt.

### 15.3. Ma trận rủi ro minh họa

| Rủi ro | Xác suất ban đầu (định tính) | Tác động hợp lý | Kiểm soát đúng boundary | Bằng chứng hiệu lực |
| --- | --- | --- | --- | --- |
| Không nhận TERM vì shell PID 1 | Tăng ở image có shell-form/opaque wrapper | Grace timeout, mất công việc đang chạy | Exec form, direct PID 1 hoặc init có forwarding | Process tree + signal receipt + stop duration |
| SIGKILL trong khi ghi dữ liệu | Tùy grace, độ dài request và platform | Dữ liệu không nhất quán/retry | Atomic commit, transactional app logic, budget | In-flight, crash recovery, DB/queue reconciliation |
| Zombie/cạn PIDs | Tăng với frequent unmanaged subprocesses | DoS/availability | Reap, PIDs limit, child lifecycle | Child metrics, bounded process test |
| ENTRYPOINT bị thay ngoài release | Tùy RBAC/CI/registry trust | Chạy command không được duyệt, mất integrity | Image digest, signed provenance, admission/authorization | Effective OCI config + audit event |
| `/drain` công khai bị gọi sai | Khi endpoint quản trị reachable không auth | DoS/từ chối traffic | Không public, authn/authz, hook nội bộ | Network/API negative access test |
| Sidecar log dừng sớm | Tùy Pod lifecycle và logging topology | Mất audit/telemetry trong giai đoạn kết thúc | Native sidecar theo support, central log collector, buffer limit | Signal ordering, log correlation, forced-stop test |

Một risk register phải ghi rõ **Confirmed**, **Assumed** hoặc **Unknown**. Một lệnh `docker stop` chậm chưa đủ chứng minh app shell PID 1; một log `SIGTERM received` chưa đủ chứng minh queue commit an toàn. Không tự giảm residual risk chỉ vì Dockerfile có cú pháp JSON mà **chưa kiểm tra hành vi chạy thực tế**.

### 15.4. Liên kết với các lớp DevSecOps khác

- **Image design:** file entrypoint phải executable, không writable bởi app khi không cần; user non-root và `WORKDIR` đúng path; không chứa secrets trong layers.
- **Build/SBOM/provenance:** kiểm tra image digest cuối cùng, nguồn của `tini`/runtime library, linter Dockerfile và không cho command override ngoài review.
- **Registry security:** không push image ngoài quy trình release, không cho untrusted PR sửa final image config hoặc ký image production.
- **Runtime privileges:** không bật `privileged` hay hostPID chỉ để có process signals; một process thông thường có thể xử lý TERM gửi tới **chính nó**.
- **Secrets/RBAC:** shutdown không xuất credential, service account chỉ có API quyền cần, release identity bị hạn sửa PodSpec/containers.
- **Kubernetes/monitoring:** probes, EndpointSlice, grace, child/PIDs metrics, OOM, exit reason và alert đều cần owner.
- **Incident response:** nếu có bằng chứng image/entrypoint bị thay hoặc process không mong đợi, thu audit và điều tra theo phạm vi; không coi mọi SIGKILL là security breach.

## 16. Bài thực hành tổng hợp: sửa Dockerfile và lifecycle của `billing-worker`

### 16.1. Bối cảnh giả định

Một hệ thống thanh toán có `billing-worker` đọc các event `invoice.created` từ message broker, gọi service nội bộ, ghi DB rồi ack message. Worker có một chức năng hiếm sử dụng CLI converter để tạo file PDF trong `/tmp`. CI build image, tạo SBOM, scan dependency, ký image và phát hành qua registry. Runtime có các Linux containers trên Kubernetes, mỗi Pod chạy một worker, có resource limits và các đợt rolling update hằng tuần.

Dockerfile cũ **cố ý chứa anti-pattern để học viên phân tích**:

```dockerfile
# KHÔNG DÙNG CHO PRODUCTION — minh họa cấu hình rủi ro.
FROM python:3.13-slim
WORKDIR /app
COPY . .

# Shell-form ENTRYPOINT chạy worker ở background, giữ tail sống.
ENTRYPOINT python /app/worker.py & tail -f /dev/null

# Nhóm dev kỳ vọng args này được truyền đến worker, nhưng không có bảo đảm.
CMD ["--queue", "billing"]
```

Pod tương ứng khai `terminationGracePeriodSeconds: 30`. Một lần deploy gần đây quan sát các dấu hiệu sau, nhưng **chưa có bằng chứng xác định nguyên nhân**:

| Mã | Quan sát | Thông tin còn thiếu |
| --- | --- | --- |
| `F1` | Pod thường ở Terminating gần 30 giây | PID 1 là ai? Worker có nhận TERM không? Hook nào đang chạy? |
| `F2` | Log không thấy `shutdown started` | App có handler? Logger đã flush? Sidecar/collector có giữ logs không? |
| `F3` | Đôi khi có invoice trùng | Message ack trước/sau DB commit? Có idempotency key? |
| `F4` | Runtime xuất hiện child converter | Ai reap, ai cancel, child có dùng temp/credential gì? |
| `F5` | Một kỹ sư đề xuất `terminationGracePeriodSeconds: 300` | Vì sao cần 5 phút? Có bounded work/checkpoint hay không? |
| `F6` | Một kỹ sư khác đề xuất `kubectl delete --force` khi Pod bị kẹt | Có bảo đảm worker cũ đã dừng và DB/lease an toàn chưa? |
| `F7` | Image chưa khai `USER`, runtime image còn shell | Có thể chạy worker non-root, dùng init/shim và filesystem permissions tối thiểu không? |
| `F8` | Worker logs đôi khi chứa message headers | Có thông tin nhạy cảm/credential cần redaction không? |

**Nhiệm vụ học tập:** Chọn một thiết kế lifecycle **đúng và có bằng chứng**, không mặc định mọi invoice trùng do lỗi TERM. Không tạo giao dịch thật, không force-delete production Pod và không cần khai thác bất kỳ hệ thống nào.

### 16.2. Các nhiệm vụ phải hoàn thành

1. **Vẽ process tree giả định** từ Dockerfile cũ; phân biệt điều suy ra từ syntax và điều cần `docker top`/logs mới biết. Nêu vì sao `tail -f /dev/null` làm health/lifecycle dễ bị hiểu sai.
2. **Sửa Dockerfile** thành exec-form với `ENTRYPOINT` chạy foreground, `CMD` giữ default queue args; khai `USER` non-zero và runtime working directory/path phù hợp. Nếu dùng Python worker, giải thích vì sao không nên giữ shell PID 1.
3. Thiết kế handler `SIGTERM`/`SIGINT`: ngừng poll, từ chối việc mới, hoàn tất/checkpoint work đang chạy, ack **sau durable commit**, đóng resources và exit trong hạn.
4. Viết policy cho **child converter**: spawn dưới UID nào, temp path/mode, timeout, signal/cancel và `wait`. Quyết định có cần init tối giản hay app đã reap đủ.
5. Chọn và biện minh **shutdown budget** gồm thời gian message processing tối đa, queue/DB commit, drain, flush và margin. Không tăng từ 30 lên 300 giây chỉ để che worker không thoát.
6. Soạn Kubernetes Deployment với `terminationGracePeriodSeconds` phù hợp, securityContext non-root, seccomp, cap drop, resource limits và logging. Nếu dùng hook, ghi rõ hook chiếm bao nhiêu trong grace.
7. Thiết kế **positive tests**: TERM nhận được, worker không fetch job mới, job hoàn tất/ack đúng, converter được dọn, log/event đầy đủ.
8. Thiết kế **negative tests** trên lab: child không phản hồi, broker timeout, SIGKILL/runner crash sau commit trước ack, lỗi volume/temp và image command bị override; nêu expected behavior.
9. Đưa ra tiêu chí rollout/rollback và alert nếu forced termination, duplicate invoices, queue lag, zombie PIDs hoặc 5xx tăng.
10. Viết playbook ngắn khi phát hiện image được ký nhưng `ENTRYPOINT` bất ngờ đổi sang shell command chưa review; liên kết registry, CI và deploy audit.

### 16.3. Sửa Dockerfile: phương án tham khảo

Giả sử app Python có module `billing_worker`, xử lý `--queue`, được build từ dependency lock đã kiểm soát và có writable `/tmp` do runtime cấp. Dockerfile minh họa phần lifecycle:

```dockerfile
# Mẫu THAM KHẢO — chưa build/test, cần pin base digest trong CI thực tế.
FROM python:3.13-slim
WORKDIR /opt/app

# Package dependencies và owner/mode theo quy trình build được duyệt.
COPY --chown=0:0 --chmod=0644 requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY --chown=0:0 src/ /opt/app/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
USER 10001:10001
STOPSIGNAL SIGTERM
ENTRYPOINT ["python", "-m", "billing_worker"]
CMD ["--queue", "billing"]
```

**Điều kiện:** Module `billing_worker` phải tồn tại trong `/opt/app`, được Python import qua current working directory/Python path, có parser CLI đúng, ghi state/cache/temp vào path được cho phép, không giả định UID 0 và **cài signal handler thật**. `USER 10001:10001` không tự tạo user database/home tương ứng; các thư viện cần home/username phải có thiết kế riêng. Code `COPY` mặc định permission tùy build context; kiểm tra code file/parent permissions, không cho app ghi source. Trong production phải dùng base image digest đã review và test bảo vệ secrets.

Mẫu handler Python theo **pseudocode có chủ đích**, vì broker và DB API khác nhau:

```python
# PSEUDOCODE: không thể chạy độc lập nếu chưa có broker/db implementation.
import signal
import threading

stop_requested = threading.Event()

def request_shutdown(signum, frame):
    # Handler chỉ thông báo shutdown; business logic ở main loop.
    stop_requested.set()

signal.signal(signal.SIGTERM, request_shutdown)
signal.signal(signal.SIGINT, request_shutdown)

while not stop_requested.is_set():
    message = broker.poll(timeout_seconds=1)  # timeout để vòng lặp thấy TERM
    if message is None:
        continue

    # Transaction/retry phải có deadline hữu hạn và idempotency key.
    outcome = process_and_commit_idempotently(message)
    if outcome.durable:
        broker.ack(message)
    else:
        broker.release_or_retry(message)

broker.close_with_deadline()
database.close_with_deadline()
```

**Pseudocode không bao phủ** tín hiệu đến giữa `poll` và `process`, mất kết nối giữa commit và ack hoặc process con đang chạy; đó chính là các đường học viên phải làm rõ bằng contract/idempotency và test. Đừng ack trong signal handler, đừng đặt network calls chặn vô hạn trực tiếp trong handler.

### 16.4. Mẫu ma trận quyết định của nhóm

| Câu hỏi | Câu trả lời có bằng chứng | Trạng thái ban đầu |
| --- | --- | --- |
| PID 1 trong container thật là ai? | `docker top`/runtime process tree + final image config | `NOT_VERIFIED` |
| CMD args có đến worker không? | App log/test parser với `--queue` đã thay | `NOT_VERIFIED` |
| Worker có nhận TERM và ngừng poll? | Signal timestamp + broker polling/consumer state | `NOT_RUN` |
| Durable commit và ack đúng thứ tự? | DB/queue audit, test kill giữa 2 bước | `NOT_RUN` |
| Child converter được dừng/reap? | PID/PPID logs, bounded converter test | `NOT_RUN` |
| Kubelet grace đủ cho max legitimate work? | Shutdown P99/p99.9, deadline, overhead | `INCONCLUSIVE` |
| Thay đổi image đã qua supply chain policy? | Image digest/SBOM/signature/config CI gate | `NOT_VERIFIED` |
| Có đường rollback giữ dữ liệu an toàn? | Canary + replay/duplicate reconciliation plan | `NOT_VERIFIED` |

### 16.5. Đáp án định hướng cho các quyết định sai

**Đề xuất `sleep 300`:** Không giải quyết được việc TERM không tới worker. Nếu 300 giây chưa có hạn công việc và không có idempotency, Pod chỉ ở Terminating lâu hơn, giữ tài nguyên lâu hơn và vẫn có thể bị kill. Sửa **process tree/signal path** trước; sau đó chọn grace theo workload thực tế.

**Đề xuất `--force --grace-period=0`:** Có thể gây rủi ro nghiêm trọng khi worker cũ chưa dừng và vẫn giữ lease/đang ghi DB. Chỉ dùng theo **runbook có đánh giá state/leader election/idempotency/fencing**, không dùng làm thao tác mặc định để cải thiện rollout metrics.

**Đề xuất chuyển `ENTRYPOINT ["sh","-c","python worker.py"]`:** Chỉ đổi shell form thành exec-form của **shell**, không bảo đảm worker thành PID 1. Cần trực tiếp `ENTRYPOINT ["python","-m","billing_worker"]` hoặc wrapper cuối `exec ...` để loại bỏ parent shell không cần.

**Đề xuất dùng `docker run --init` để sửa mọi lỗi:** Init giúp forward/reap theo cấu hình, nhưng không tự xử lý durable commit, duplicate invoices, readiness hay shutdown deadline của Python code. Phải sửa app logic và test nghiệp vụ.

### 16.6. Rubric đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| **Hiểu ENTRYPOINT/CMD** | Giải thích đúng executable, arguments, override và JSON vs shell semantics |
| **PID 1 và signal** | Phân biệt direct app/parent shell/init, handler/reaping và grace vs SIGKILL |
| **Code đúng** | Dockerfile non-root exec-form, worker handler rõ deadline, không dùng tail để giữ container |
| **Tính toàn vẹn dữ liệu** | Ack/commit/idempotency, crash recovery và converter cleanup rõ ràng |
| **Kubernetes** | Grace/preStop/readiness/sidecars phù hợp, không phụ thuộc thứ tự ngầm |
| **Kiểm thử** | Cả positive/negative tests, evidence và trạng thái `NOT_RUN` ban đầu |
| **Supply chain** | Image digest/provenance, command override authorization, không lộ secrets trong logs |
| **Vận hành** | Có monitoring, canary, alert owner, rollback và incident response có kiểm soát |

## 17. Những nhầm lẫn thường gặp về ENTRYPOINT, CMD và PID 1

| Nhận định chưa đúng | Vì sao sai hoặc thiếu điều kiện | Cách sửa/kiểm tra |
| --- | --- | --- |
| “`CMD` và `ENTRYPOINT` giống nhau, dùng cái nào cũng được.” | Một cái thường chỉ executable, cái kia cho default args hoặc default command | Xem final OCI config và test `docker run image ARGS` |
| “Dùng mảng JSON là app chắc chắn nhận SIGTERM.” | Exec-form có thể chạy **shell** hoặc supervisor; app còn phải xử lý TERM | Xem PID 1 thật, test signal path và handler |
| “Shell-form ENTRYPOINT không vấn đề vì script đã chạy được.” | App có thể là child, shell không forward stop hoặc không reap | `exec` chương trình cuối hoặc dùng init phù hợp |
| “`ENTRYPOINT ["sh","-c","app"]` là exec-form app.” | Exec-form này chạy **`sh`**, không phải app trực tiếp | Dùng `ENTRYPOINT ["app"]` hoặc script có `exec` |
| “`exec` có thể gọi xong rồi chạy lệnh cleanup ở dòng sau.” | `exec` thay process; dòng sau **không chạy** nếu exec thành công | Đặt cleanup trong app shutdown handler hoặc kiến trúc riêng |
| “`CMD ["--port", "$PORT"]` được Docker expand env.” | JSON exec form không shell expand | App đọc env hoặc wrapper `exec` với quoting đúng |
| “`$@` không cần dấu ngoặc kép.” | Không quote có thể split args theo whitespace/globbing | Dùng `"$@"` khi truyền args từ shell wrapper |
| “`STOPSIGNAL SIGTERM` tự bảo đảm handler được chạy.” | Chỉ định loại signal, không sửa PID 1/handler hoặc thời hạn | Kiểm tra app nhận signal và thoát đúng grace |
| “Mọi process đều tự chết khi shell PID 1 nhận TERM.” | Shell không mặc định forward tới mọi child/grandchild | App/parent process quản lý children hoặc init/supervisor |
| “PID 1 có semantics signal giống process thường.” | Linux PID 1 trong namespace có xử lý signal mặc định đặc biệt | Đăng ký handler và test khi app thực sự là PID 1 |
| “Zombies ngốn CPU nên chỉ cần thêm CPU limit.” | Zombie chủ yếu giữ process table entry, cần parent `wait` | Reap children, PIDs monitor/limit và process tree test |
| “Tini giúp worker commit DB an toàn.” | Init forward/reap, không thay business transaction logic | Ack/commit/idempotency và graceful worker code |
| “`docker kill` là cách tốt nhất để test graceful.” | Mặc định kill có thể dùng SIGKILL; không có grace giống `docker stop` | Test `docker stop --timeout` và riêng crash recovery |
| “Có log SIGTERM là không mất request.” | Có thể nhận TERM nhưng đóng listener/DB sai hoặc quá hạn | Đối chiếu request IDs, in-flight completion, state/queue |
| “Đổi exit code sang 0 là đã shutdown graceful.” | Exit code chỉ một phần evidence; dữ liệu có thể chưa commit | Test integrity, queue/DB reconciliation, forced term metrics |
| “`terminationGracePeriodSeconds: 30` là 30 giây sau preStop.” | Grace bắt đầu **trước** preStop | Tính hook + app + margin vào cùng budget |
| “`preStop sleep` luôn ngăn traffic mới.” | Routing cập nhật bất đồng bộ và hook có thể tiêu grace | Handler readiness/drain + đo EndpointSlice/LB propagation |
| “Kubernetes luôn gửi SIGTERM, không quan tâm image `STOPSIGNAL`.” | CRI có thể tôn trọng image stop signal; feature-gated override cũng có thể tồn tại | Xác minh runtime/version và ứng dụng xử lý tín hiệu đã chọn |
| “Sidecar nào cũng dừng sau main container.” | Native restartable init sidecar có semantics riêng; container thường không có thứ tự chung | Review PodSpec loại sidecar và test shutdown ordering |
| “Healthcheck xanh nghĩa tiến trình nghiệp vụ còn chạy.” | Shell/tail PID 1 vẫn sống khi child app đã chết | Probe đúng service, app là process chính, kiểm tra process tree |
| “Tăng grace vô hạn là giải pháp an toàn.” | Có thể kéo dài rollout và vẫn không giải quyết deadlock/ack | Bounded shutdown, retry/checkpoint, SLO và rollback |
| “SIGTERM handler chắc chắn chạy khi node OOM/mất điện.” | SIGKILL/power loss không chạy userspace handlers | Crash-safe data model, backup và reconciliation |
| “Image ký đúng thì entrypoint không có rủi ro.” | Image có thể được ký nhưng vẫn có PID 1 sai, hoặc deployment override khác | Static + runtime tests, image digest và admission review |
| “App cần bắt signal nên phải chạy root/privileged.” | Một app thông thường có thể xử lý tín hiệu được gửi cho chính process của nó | Non-root, capability drop và test trong đúng runtime |

## 18. Checklist trước khi phát hành image và vận hành workload

### 18.1. Cấu hình Dockerfile/image

- [ ] Final image có `ENTRYPOINT`/`CMD` đúng chức năng; biết executable và mọi đối số mặc định.
- [ ] Ưu tiên **exec form mảng JSON**, không dùng shell-form cho server foreground nếu không có lý do được chứng minh.
- [ ] Nếu cần wrapper shell, nó chỉ làm việc ngắn và dùng **`exec` vào process chính**, truyền `"$@"` đúng ranh giới args.
- [ ] Script entrypoint tồn tại, executable, có shebang hợp lệ và shell thật sự có trong runtime image.
- [ ] Không để `tail -f /dev/null`, shell vô hạn hoặc daemonize che cái chết của ứng dụng chính.
- [ ] `STOPSIGNAL` được hiểu và thống nhất với handler của app; không đặt SIGQUIT/custom signal thiếu kiểm thử.
- [ ] Final image `USER` non-root phù hợp, code/entrypoint không writable ngoài nhu cầu; rootless daemon nếu dùng được đánh giá riêng.
- [ ] Image chỉ chứa dependency/init binary cần thiết, được scan/SBOM/provenance và pin digest theo release policy.
- [ ] Không bake secret vào `ENTRYPOINT`/`CMD`/image layers; không in credential trong startup/shutdown logs.

### 18.2. PID 1, child processes và shutdown ứng dụng

- [ ] Đã xác minh **PID 1 thực tế** từ runtime, không chỉ đọc Dockerfile.
- [ ] App hoặc init nhận và xử lý **stop signal thực tế** của Docker/Compose/Kubernetes trong môi trường mục tiêu.
- [ ] App có handler/bounded shutdown, không đợi job, connection hay file lock vô thời hạn.
- [ ] App chuyển readiness sang drain và ngừng nhận request/job mới theo contract.
- [ ] In-flight work kết thúc hoặc được cancel/retry theo quy tắc idempotent; dữ liệu đã commit/ack có bằng chứng.
- [ ] Nếu có subprocess, parent/supervisor có chiến lược forward signal, cancel, wait và xử lý zombie/orphan.
- [ ] Nếu dùng init như Tini, đã kiểm tra version/source, signal forwarding/group option và exit status; không dùng init như thay thế business shutdown.
- [ ] Hoàn tất cleanup/flush/log/connection close trước deadline, để lại margin và metric shutdown duration.
- [ ] Hệ thống chịu được SIGKILL/OOM/node crash với cơ chế recovery riêng, không phụ thuộc callback luôn chạy.

### 18.3. Docker/Compose/Kubernetes lifecycle

- [ ] Docker stop timeout và signal được đặt theo measured budget, không dựa vào mặc định một cách mù quáng.
- [ ] Compose `entrypoint`, `command`, `init`, `stop_signal`, `stop_grace_period` không vô tình override thiết kế image.
- [ ] Kubernetes `command`/`args`, image stop signal, runtime/CRI và feature support được kiểm chứng.
- [ ] Pod `terminationGracePeriodSeconds` đủ cho **preStop + drain + in-flight + cleanup + margin**; budget đã thử.
- [ ] `preStop` nếu có phải ngắn, idempotent, có runtime executable/API phù hợp và không mở endpoint quản trị công khai.
- [ ] Readiness/liveness/startup probes đo đúng mục tiêu; readiness không bị nhầm với liveness khi đang drain.
- [ ] Có test EndpointSlice/Service/load balancer propagation, connection draining và retry theo app protocol.
- [ ] Không phụ thuộc thứ tự TERM ngầm giữa containers thường; native sidecar lifecycle được xác minh theo feature/version.
- [ ] Không force-delete StatefulSet/stateful Pods ngoài runbook có đánh giá fencing, lease và consistency.

### 18.4. CI, kiểm thử, quan sát và ứng phó sự cố

- [ ] CI static kiểm tra final image `Entrypoint`/`Cmd`/`StopSignal`, áp linter tương thích và có exception review.
- [ ] Positive test `docker stop`/Kubernetes terminate chứng minh app nhận TERM, hoàn tất request/job đúng và exit trong hạn.
- [ ] Negative/crash test riêng chứng minh handler không chạy vẫn không gây mất dữ liệu ngoài contract.
- [ ] Test child process spawn/reaping, long request, queue commit–ack gap, DB timeout, sidecar logs và resource pressure phù hợp.
- [ ] Test result lưu image digest, runtime version, policy revision, expected/observed, timestamps, exit/reason, request IDs và owner.
- [ ] Rootful/privileged/hostPID/secret/shell override ngoài baseline bị giới hạn bởi CI/deployment authorization và admission.
- [ ] Monitoring có shutdown latency, forced termination rate, PIDs/zombie trends, OOM, readiness transitions, 5xx/reset, queue duplicates và log coverage.
- [ ] Có alert owner, canary guardrails, rollback image/manifest và kiểm tra dữ liệu sau rollout.
- [ ] IR playbook phân biệt cấu hình sai, outage, image tampering, credential leak và node compromise; không coi mọi SIGKILL là bằng chứng tấn công.
- [ ] Mọi thay đổi base image, runtime, stop signal, child processes, Pod lifecycle, dependency/queue semantics đều kích hoạt review và test lại.

## Tài liệu tham khảo chính thức

Các liên kết dưới đây hướng dẫn kiểm chứng **theo phiên bản Docker, Compose, Kubernetes và CRI đang vận hành**. Chúng cung cấp đặc tả và hành vi nền tảng, không thay thế test trên môi trường thực tế:

1. [Dockerfile reference — ENTRYPOINT, CMD, SHELL và STOPSIGNAL](https://docs.docker.com/reference/dockerfile/).
2. [Docker Build checks — JSONArgsRecommended](https://docs.docker.com/reference/build-checks/json-args-recommended/).
3. [Docker CLI — docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/).
4. [Docker CLI — docker container run](https://docs.docker.com/reference/cli/docker/container/run/).
5. [Docker Compose container/service specification](https://docs.docker.com/reference/compose-file/container-spec/).
6. [Kubernetes — Termination of Pods](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/).
7. [Kubernetes — Container Lifecycle Hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/).

## Kết luận

**`ENTRYPOINT`, `CMD` và xử lý tín hiệu là một hợp đồng vòng đời giữa image, ứng dụng và container runtime.** `ENTRYPOINT` định nghĩa executable; `CMD` cung cấp tham số/lệnh mặc định; **exec form** giúp tránh shell trung gian không cần thiết nhưng **không tự viết signal handler**. PID 1 trong Linux có trách nhiệm đặc biệt với tín hiệu và children; vì vậy ứng dụng hoặc init phải **nhận stop signal, quản lý subprocess, ngừng nhận việc, hoàn tất hoặc rollback công việc đang chạy và thoát trong ngân sách được đo**.

Trong `DEVSECOPS_CONTAINER_SECURITY`, shutdown an toàn không chỉ là “container đã dừng”: cần bảo đảm **request, giao dịch, queue acknowledgments và dữ liệu không bị xử lý sai**, đồng thời giữ **non-root, quyền Linux tối thiểu, image provenance/SBOM, secrets, Pod policies, logging và runtime monitoring**. Một thiết kế đáng tin phải được kiểm chứng qua **image config cuối cùng, process tree thật, tín hiệu thực tế, test graceful lẫn abrupt stop, readiness/traffic draining và dữ liệu sau restart**. Khi đủ bằng chứng, Docker Compose và Kubernetes mới có thể điều phối rollout/recovery một cách có thể dự đoán, thay vì phụ thuộc vào `SIGKILL`, `sleep` tùy tiện hoặc force deletion.

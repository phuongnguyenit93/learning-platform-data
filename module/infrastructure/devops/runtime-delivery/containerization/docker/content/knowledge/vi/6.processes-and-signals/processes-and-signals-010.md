# Chẩn đoán tiến trình còn sót, tín hiệu không tới và mã thoát bất thường

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích quan hệ giữa **tiến trình chính (PID 1)**, tiến trình con, tiến trình mồ côi (*orphan*) và tiến trình zombie trong Linux container.
- Phân tích vì sao `docker stop` đôi khi chờ hết thời gian rồi buộc dừng, dù ứng dụng tưởng như đã nhận `SIGTERM`.
- Sử dụng `docker ps`, `docker top`, `docker inspect`, `docker logs` và `docker events` để thu thập bằng chứng theo đúng thứ tự.
- Phân biệt mã thoát của Docker CLI với mã thoát của tiến trình trong container; diễn giải hợp lý các mã 0, 1, 125, 126, 127, 137, 139 và 143.
- Sửa lỗi chuyển tiếp tín hiệu, thu hồi tiến trình con và shutdown không sạch bằng `exec`, handler, `--init`, Dockerfile và Docker Compose khi phù hợp.
- Thiết kế quy trình chẩn đoán và khôi phục có kiểm soát, giữ được bằng chứng trước khi restart hoặc xóa container.

## 1. Bối cảnh: container “đã dừng” hay tiến trình “vẫn còn”?

Trong Docker, vòng đời container gắn với **tiến trình chính** mà runtime khởi chạy. Thông thường trên Linux, tiến trình đó có **PID 1 trong PID namespace** của container. Ứng dụng chính có thể tạo tiến trình con và thread; Docker không xem mỗi tiến trình con như một container độc lập.

Một tình huống dễ gặp: triển khai API mới bằng Compose, chạy `docker compose down` hoặc `docker stop`, nhưng thao tác dừng rất lâu; sau đó container có mã thoát 137. Một tình huống khác: container đang chạy bình thường, nhưng `docker top` cho thấy nhiều tiến trình `<defunct>`; hoặc `docker logs` báo “terminated” nhưng container vẫn còn `running`.

Ba loại sự cố này cần phân biệt:

1. **Tiến trình còn sót**: tiến trình con không được quản lý đúng, zombie không được thu hồi, hoặc một tiến trình chạy ngoài nơi bạn tưởng.
2. **Tín hiệu không tới ứng dụng cần nhận**: Docker gửi đến PID 1 nhưng shell/wrapper không chuyển tiếp tới child; ứng dụng không có handler; hoặc tiến trình bị kẹt nên không phản ứng.
3. **Mã thoát bất thường**: chương trình tự trả lỗi, bị signal, hết RAM, không chạy được command hoặc bị Docker CLI/daemon từ chối trước khi tạo container.

Mục tiêu chẩn đoán là xác định **tiến trình nào**, **đã xảy ra hành động gì**, **ở thời điểm nào** và **bằng chứng nào xác nhận nguyên nhân**, trước khi thay đổi chính sách restart hoặc giới hạn tài nguyên.

## 2. PID 1, cây tiến trình và trách nhiệm của init

### 2.1. Tiến trình chính quyết định trạng thái container

Ví dụ một container có shell làm tiến trình chính, shell khởi chạy ứng dụng:

~~~text
PID namespace của container

PID 1  /bin/sh -c "node server.js"  (tiến trình chính của container)
└── PID 7  node server.js             (tiến trình con thực sự phục vụ HTTP)
    └── PID 19  worker                 (tiến trình con khác)
~~~

Docker theo dõi PID 1 do runtime khởi chạy. Khi PID 1 kết thúc, container được xem là đã kết thúc; việc còn thấy ứng dụng trong log hoặc trên host trước đó không khiến Docker coi dịch vụ là đang chạy.

Trong một PID namespace Linux thông thường, khi **tiến trình init của namespace (PID 1) kết thúc**, kernel chấm dứt những tiến trình còn lại trong namespace. Vì vậy đừng dựa vào việc chạy một tiến trình nền bằng `&` rồi để PID 1 thoát để “giữ dịch vụ sống”. Nếu thực sự quan sát thấy tiến trình tồn tại ngoài container, hãy xác định PID namespace, host, Docker Engine và mức độ chia sẻ tài nguyên trước khi kết luận nó là “tiến trình của container đã dừng”.

### 2.2. PID 1 khác tiến trình Linux thông thường ở điểm nào?

Trong Linux, tiến trình init của PID namespace có một số ngữ nghĩa tín hiệu đặc biệt. Nếu ứng dụng chạy làm PID 1 **không cài đặt handler phù hợp**, không nên mặc định rằng mọi tín hiệu có hành vi mặc định “kết thúc tiến trình” sẽ hoạt động giống tiến trình bình thường. Đây là một lý do thường khiến `docker stop` chờ lâu hơn mong đợi.

Ngoài ra, PID 1 (hoặc một tiến trình được đăng ký làm *child subreaper*) có trách nhiệm **thu hồi trạng thái của những tiến trình con đã kết thúc** bằng các thao tác `wait()` phù hợp. Nếu không làm việc này, bảng tiến trình có thể tích lũy zombie.

### 2.3. Orphan và zombie là hai trạng thái khác nhau

| Hiện tượng | Định nghĩa | Hậu quả và cách xử lý |
| --- | --- | --- |
| **Orphan process** | Tiến trình **còn sống**, nhưng tiến trình cha ban đầu đã kết thúc; nó được nhận nuôi bởi init hoặc một subreaper phù hợp. | Không mặc định là lỗi. Cần xem vì sao parent thoát, ai quản lý child và child có nên tiếp tục chạy không. |
| **Zombie process** | Tiến trình **đã kết thúc**, nhưng parent chưa gọi `wait()` để nhận trạng thái thoát; trên Linux thường có trạng thái `Z` hoặc `<defunct>`. | Không tiếp tục tiêu thụ CPU như chương trình đang chạy nhưng vẫn giữ một mục trong bảng tiến trình; nhiều zombie có thể ảnh hưởng giới hạn PIDs. |
| **Tiến trình treo** | Vẫn tồn tại và có thể đang bị chặn I/O, deadlock hoặc chờ tài nguyên. | Không đồng nghĩa zombie. Cần xem trạng thái `S`, `D`, `R` và stack/log phù hợp. |
| **Container exited** | Tiến trình chính của container đã kết thúc; Docker ghi nhận exit code. | Cần kiểm tra lý do PID 1 kết thúc, chứ không chỉ đếm child. |

Một zombie đã chết **không thể được “sửa” bằng cách gửi `SIGKILL` vào chính PID zombie**. Cần parent thu hồi bằng `wait()`, hoặc xử lý parent theo cách khiến tiến trình zombie được một init/subreaper hoạt động đúng nhận nuôi và reap. Không tùy tiện kill parent trên production vì có thể làm dừng cả dịch vụ.

Ví dụ cây tiến trình:

~~~mermaid
flowchart TD
    A["PID 1 / init hoặc ứng dụng chính"] --> B["Worker manager"]
    B --> C["Child A: đang chạy"]
    B --> D["Child B: đã thoát, chưa wait()<br/>Z / defunct"]
    B -. "Nếu manager kết thúc" .-> E["Child còn sống được reparent<br/>cho init/subreaper phù hợp"]
~~~

**Nguyên tắc vận hành:** Tách bạch “tiến trình vẫn chạy”, “tiến trình đã chết nhưng chưa reap” và “container đã kết thúc”. Chúng có nguyên nhân và biện pháp khắc phục khác nhau.

## 3. Kiểm tra tiến trình bằng Docker CLI

Trước khi đi vào container, xác minh **đúng Docker Engine** và **đúng container**:

~~~bash
docker context show
docker info --format 'Engine={{.Name}} Version={{.ServerVersion}}'
docker ps -a --no-trunc
~~~

Với nhiều môi trường, nên chỉ rõ context cho lệnh chẩn đoán:

~~~bash
docker --context team-staging ps -a
docker --context team-staging top ten-container
~~~

`team-staging` và `ten-container` chỉ là tên minh họa, phải thay bằng context/container thật. Đối với production, ưu tiên các lệnh **chỉ đọc** trước.

### 3.1. Trạng thái và thông tin tiến trình chính

~~~bash
docker inspect --format \
  'Name={{.Name}} Status={{.State.Status}} Running={{.State.Running}} PID={{.State.Pid}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} Error={{.State.Error}}' \
  ten-container
~~~

Các trường đáng chú ý:

- `State.Status`: thường là `created`, `running`, `paused`, `exited` hoặc `restarting`.
- `State.Pid`: PID tiến trình chính nhìn từ Linux host/VM chạy daemon; không nhất thiết giống PID bên trong namespace.
- `State.ExitCode`: mã thoát được daemon lưu khi container dừng; khi đang chạy, giá trị chưa phản ánh một lần kết thúc mới.
- `State.OOMKilled`: daemon có ghi nhận việc container bị kill do thiếu bộ nhớ hay không; đây là **một bằng chứng**, không phải bộ phân loại mọi kiểu SIGKILL.
- `State.Error`, `State.StartedAt`, `State.FinishedAt`: hỗ trợ nhận diện lỗi khởi chạy và trình tự sự kiện.

Lưu ý Docker Desktop chạy Linux daemon trong môi trường Linux ảo hóa. PID host/VM mà Docker trả về không nhất thiết là một PID có ý nghĩa trực tiếp trên Windows/macOS.

### 3.2. Xem cây tiến trình

~~~bash
docker top ten-container
~~~

Trên **Docker Engine Linux**, có thể yêu cầu các cột phù hợp với công cụ `ps` phía host:

~~~bash
docker top ten-container -eo pid,ppid,stat,comm
~~~

Tùy cài đặt, cú pháp và các cột có thể khác. `PID`/`PPID` ở kết quả `docker top` thường được trình bày theo góc nhìn của Docker Engine/host, khác với PID namespace bên trong container. Cột `STAT` giúp nhận diện:

| Trạng thái Linux thường gặp | Ý nghĩa khái quát |
| --- | --- |
| `R` | Đang chạy hoặc sẵn sàng được lập lịch. |
| `S` | Đang chờ sự kiện có thể bị ngắt. |
| `D` | Chờ không ngắt được (thường liên quan I/O kernel). |
| `T` hoặc `t` | Bị dừng/tracing theo ngữ nghĩa của công cụ quan sát. |
| `Z` | Zombie: đã kết thúc nhưng chưa được parent reap. |

Một tiến trình bị kẹt ở trạng thái `D` có thể không kết thúc ngay cả khi đã yêu cầu kill, vì kernel còn chờ một thao tác không ngắt được. Cần kiểm tra I/O, storage, network filesystem và tình trạng kernel; **không suy ra chỉ từ một ảnh chụp `ps` rằng Docker đang lỗi**.

Nếu container có shell và các công cụ cần thiết:

~~~bash
docker exec ten-container sh -c 'ps -o pid,ppid,stat,args'
docker exec ten-container sh -c 'cat /proc/1/status'
~~~

Hai lệnh `exec` chỉ dùng với container đang chạy và không paused. Image tối giản hoặc distroless có thể không chứa `sh`/`ps`; khi đó dùng `docker top`, `docker inspect` và công cụ quan sát trên host đã được phép, thay vì thay đổi image production chỉ để thêm tiện ích.

## 4. Tín hiệu Linux liên quan đến Docker

Tín hiệu là một cơ chế Linux thông báo cho tiến trình về sự kiện hoặc yêu cầu xử lý. Một tín hiệu có thể được xử lý bằng handler, bị chặn theo cơ chế hỗ trợ hoặc dẫn đến hành động mặc định; một số tín hiệu không thể bắt hay bỏ qua.

| Tín hiệu | Số thường gặp trên Linux | Vai trò trong vận hành container |
| --- | --- | --- |
| `SIGTERM` | 15 | Yêu cầu dừng có kiểm soát; ứng dụng nên ngừng nhận công việc mới, xử lý phần đang làm và thoát. |
| `SIGINT` | 2 | Ngắt từ terminal như Ctrl+C trong ngữ cảnh thích hợp; không phải lúc nào cũng giống stop signal của container. |
| `SIGHUP` | 1 | Nhiều ứng dụng dùng để reload cấu hình; hành vi tùy chương trình, không phải cam kết từ Docker. |
| `SIGQUIT` | 3 | Một số runtime dùng để in chẩn đoán hoặc thoát; cần biết ngữ nghĩa riêng của ứng dụng. |
| `SIGKILL` | 9 | Kernel kết thúc tiến trình; không thể bị chương trình bắt, trì hoãn bằng handler hoặc bỏ qua. |
| `SIGSTOP` / `SIGCONT` | 19 / 18 trên nhiều Linux architecture | Dừng và tiếp tục tiến trình ở mức tín hiệu; khác cơ chế freezer của `docker pause`. |
| `SIGSEGV` | 11 | Lỗi truy cập bộ nhớ không hợp lệ, thường liên quan crash native code. |
| `SIGABRT` | 6 | Chương trình chủ động abort hoặc runtime phát hiện lỗi nghiêm trọng. |

Số hiệu của một số signal có thể khác theo kiến trúc Unix/Linux; nên dùng **tên tín hiệu** trong lệnh Docker để dễ đọc.

### 4.1. `docker stop`: yêu cầu kết thúc, rồi mới ép buộc

~~~bash
docker stop --timeout 20 ten-container
~~~

Theo mặc định, Docker gửi **stop signal** tới tiến trình chính của container. Nếu image/container không cấu hình tín hiệu khác, stop signal thường là `SIGTERM`. Docker chờ tiến trình thoát trong khoảng grace period; nếu quá hạn, daemon gửi `SIGKILL`.

~~~mermaid
sequenceDiagram
    participant O as Operator
    participant D as Docker Engine
    participant P as PID 1 / app
    O->>D: docker stop --timeout 20
    D->>P: stop signal (mặc định SIGTERM)
    alt App shutdown đúng hạn
        P-->>D: exit
        D-->>O: Container stopped
    else Quá thời hạn
        D->>P: SIGKILL
        D-->>O: Container forcibly stopped
    end
~~~

Thời gian chờ mặc định thường là **10 giây cho Linux container** và **30 giây cho Windows container**, nhưng có thể được đổi ở Docker daemon, cấu hình container hoặc tùy chọn của lệnh. Không dựa vào một giá trị mặc định khi thiết kế thời gian shutdown của hệ thống.

### 4.2. `docker kill`: gửi tín hiệu ngay, không tự thực hiện chu trình stop

~~~bash
# Gửi SIGTERM rõ ràng
docker kill --signal=SIGTERM ten-container

# Khi không chỉ định tín hiệu, docker kill mặc định dùng SIGKILL
docker kill ten-container
~~~

Trong trường hợp SIGTERM, nếu tiến trình không xử lý và không thoát, `docker kill --signal=SIGTERM` **không tự chờ một khoảng rồi tiếp tục bằng SIGKILL** theo luồng `docker stop`. Khi dùng SIGKILL mặc định, ứng dụng không có cơ hội thực hiện shutdown handler.

Không gửi `SIGKILL` ngay khi gặp lỗi chậm shutdown nếu hệ thống còn có thể thu thập log/metrics và cần flush state. Đánh giá deadline, dữ liệu đang xử lý và ý nghĩa của việc dừng cưỡng bức.

### 4.3. Stop signal có thể được tùy chỉnh

Trong Dockerfile:

~~~dockerfile
STOPSIGNAL SIGTERM
~~~

Khi tạo container:

~~~bash
docker run -d --name ten-container --stop-signal SIGTERM ten-image:tag
~~~

Kiểm tra cấu hình:

~~~bash
docker inspect --format 'StopSignal={{.Config.StopSignal}} StopTimeout={{.HostConfig.StopTimeout}}' ten-container
~~~

`STOPSIGNAL` hoặc `--stop-signal` thay đổi tín hiệu Docker sử dụng khi **dừng container**; nó không tự bảo đảm ứng dụng nhận hoặc xử lý đúng tín hiệu, và không tự sửa lỗi shell wrapper không chuyển tiếp.

## 5. Tại sao tín hiệu “không tới” ứng dụng?

Hãy tách **Docker đã gửi tín hiệu đến PID 1** và **ứng dụng mong muốn đã xử lý tín hiệu**. Chúng không đồng nghĩa.

### 5.1. Shell làm PID 1 nhưng không forward tín hiệu tới child

Ví dụ Dockerfile có shell form:

~~~dockerfile
FROM alpine:3.21
COPY server /usr/local/bin/server
ENTRYPOINT /usr/local/bin/server
~~~

Theo shell form, Docker khởi động một shell để chạy câu lệnh; cấu trúc có thể là:

~~~text
PID 1  /bin/sh -c "/usr/local/bin/server"
└── PID 7  /usr/local/bin/server
~~~

Khi Docker gửi stop signal cho **PID 1**, shell không mặc nhiên chuyển tiếp mọi tín hiệu tới child. Nếu shell không xử lý/forward, ứng dụng server có thể không được thông báo để flush, đóng connection hoặc ghi trạng thái.

Sửa bằng **exec form**:

~~~dockerfile
FROM alpine:3.21
COPY server /usr/local/bin/server
ENTRYPOINT ["/usr/local/bin/server"]
~~~

Lúc này tiến trình server trở thành tiến trình chính trong container và có thể xử lý tín hiệu trực tiếp.

Nếu cần shell script để chuẩn bị môi trường, nên dùng `exec` ở cuối:

~~~sh
#!/bin/sh
set -e

# Kiểm tra điều kiện và chuẩn bị các thành phần chỉ cần chạy một lần.
echo "Starting server"

# Thay thế shell bằng ứng dụng, bảo toàn tín hiệu tới ứng dụng chính.
exec /usr/local/bin/server "$@"
~~~

Chỉ dùng `exec` cho ứng dụng chính **không tự động quản lý tất cả tiến trình con**. Ứng dụng vẫn cần xử lý shutdown và reap các child mà nó tạo ra.

### 5.2. PID 1 không có handler hoặc bỏ qua tín hiệu

Một chương trình vốn chỉ được thiết kế chạy dưới init system thông thường có thể không cài handler `SIGTERM`. Khi trở thành PID 1 của PID namespace, chương trình gặp ngữ nghĩa tín hiệu khác dự kiến.

Khắc phục phù hợp là sửa ứng dụng để bắt tín hiệu dừng, kiểm thử trước khi đưa vào image và triển khai với grace period đủ cho shutdown.

### 5.3. Có handler nhưng ứng dụng không thoát đúng hạn

Ngay cả khi nhận `SIGTERM`, ứng dụng có thể đang:

- Chờ một request/transaction không có timeout phù hợp.
- Chờ worker con hoặc hàng đợi không kết thúc.
- Giữ lock dẫn đến deadlock.
- Chặn trong I/O hoặc hệ thống tệp gặp trục trặc.
- Thực hiện flush dữ liệu lâu hơn thời gian chờ của Docker.

Trong các trường hợp này, nên thu thập timeline, dump/metrics được phép và log ở mức ứng dụng để phân biệt **“chưa nhận tín hiệu”** với **“đã nhận nhưng không hoàn tất shutdown”**.

### 5.4. Gửi tín hiệu sai đích

Với container đang `paused`, tiến trình có thể chưa chạy handler cho tới khi được `unpause`. Nếu CLI đang trỏ sai Docker context, tín hiệu có thể được gửi tới một daemon khác hoặc nhận lỗi không tìm thấy container.

Ngoài ra, tiến trình child tạo từ `docker exec -d` **không thay thế PID 1**; gửi stop signal tới container không phải cơ chế tự động gửi tín hiệu độc lập cho mọi tiến trình exec đã tạo. Thiết kế quy trình dưới một process supervisor hợp lý và theo dõi ứng dụng chính thay vì dựa vào thao tác exec nền.

## 6. Thu hồi zombie với `--init`, Tini và subreaper

Khi ứng dụng spawn child nhưng không gọi `wait()` đúng cách, zombie có thể tích lũy. Một init nhỏ trong container giúp **forward signal** và **reap child đã được nhận nuôi**.

Docker có tùy chọn `--init`:

~~~bash
docker run --rm --init alpine:3.21 sh -c 'echo "main process"; sleep 2'
~~~

Trên các Docker Engine Linux hỗ trợ, `--init` đặt một init nhỏ (thường `docker-init` dựa trên Tini) làm PID 1. Init sau đó chạy chương trình chính, chuyển tiếp các tín hiệu thích hợp và thu hồi những child mà nó có trách nhiệm reap.

~~~text
PID 1  docker-init / tini
└── PID 7  ứng dụng hoặc script chính
    ├── PID 11  child đang làm việc
    └── PID 12  child khác
~~~

**Giới hạn của `--init`:** Nó không sửa một ứng dụng đang deadlock; không biến tiến trình con đang chạy thành “không còn”; và không bảo đảm child mà ứng dụng còn là parent nhưng không gọi `wait()` sẽ luôn được init thu hồi ngay. Parent của một zombie vẫn cần thực hiện trách nhiệm reap của nó, hoặc child phải được reparent đúng cách.

Nếu ứng dụng cần giám sát nhiều dịch vụ phức tạp, nên cân nhắc **tách dịch vụ thành các container khác nhau** hoặc dùng một supervisor được thiết kế đúng cho ca đó. Đừng chạy nhiều daemon độc lập rồi chỉ dùng `tail -f /dev/null` để giữ PID 1 sống: cấu hình như vậy che giấu thất bại của tiến trình thực sự phục vụ công việc.

## 7. Giải mã exit code: 0, 125, 126, 127, 137, 139, 143

Trên Unix/Linux, exit code do chương trình chủ động trả về thường nằm trong khoảng 0–255 khi được truyền tới shell. Theo **quy ước phổ biến**, shell biểu diễn tiến trình kết thúc bởi tín hiệu `N` bằng giá trị **128 + N**. Đây là quy ước chẩn đoán hữu ích nhưng **không phải một quy tắc chứng minh nguyên nhân chỉ từ một con số**.

| Mã | Cách hiểu thường gặp | Bước xác minh |
| --- | --- | --- |
| **0** | Ứng dụng báo thành công / thoát bình thường theo quy ước. | Đối chiếu log và việc hoàn tất nhiệm vụ, nhất là service không nên tự thoát. |
| **1** | Lỗi chung do chương trình hoặc shell báo. | Đọc log, cấu hình và thông báo lỗi ứng dụng. |
| **2** | Thường được shell/công cụ dùng cho lỗi cú pháp, tham số hoặc cách sử dụng; ý nghĩa tùy ứng dụng. | Tìm ý nghĩa trong tài liệu/định nghĩa của lệnh. |
| **125** | Với `docker run`, thường là lỗi từ Docker/CLI/daemon khi khởi chạy, trước khi lệnh container vận hành như dự định. | Xem stderr của lệnh Docker, xác minh container đã được tạo chưa. |
| **126** | Với `docker run`, command được tìm thấy nhưng không thể thực thi (ví dụ không phải executable). | Xem permissions, kiến trúc/format binary và image. |
| **127** | Với `docker run` hoặc shell, thường không tìm thấy executable/command. | Kiểm tra `ENTRYPOINT`, `CMD`, đường dẫn và nội dung image. |
| **134** | Thường liên quan `SIGABRT` (128 + 6), hoặc chương trình chủ động trả mã đó. | Xem crash dump/runtime log và signal nếu có. |
| **137** | Thường là `SIGKILL` (128 + 9). | Phân biệt OOM, hết grace period, lệnh kill và sự kiện hạ tầng. |
| **139** | Thường là `SIGSEGV` (128 + 11). | Xem stack trace/core dump, native library, lỗi bộ nhớ. |
| **143** | Thường là `SIGTERM` (128 + 15), có thể là kết quả dừng có chủ đích. | Đối chiếu với lệnh stop, lịch triển khai và log shutdown. |

### 7.1. Phân biệt mã của CLI và mã của container

Lệnh `docker run` có thể trả **125, 126, 127** do vấn đề khởi động. Một chương trình bên trong container cũng **có thể tự `exit 125`**; vì vậy khi điều tra cần biết con số đang lấy từ:

- **Exit status của câu lệnh CLI** trong terminal/CI, chẳng hạn `$?` sau `docker run`.
- **`State.ExitCode` của container đã được tạo** mà Docker daemon ghi nhận.
- **Mã thoát của một lệnh chạy bằng `docker exec`**, không nhất thiết là mã thoát của PID 1.

Một lần `docker run` thất bại trước khi container được tạo có thể không để lại đối tượng để `docker inspect`. Đừng cố diễn giải nó như container đã chạy rồi crash.

### 7.2. 137 không đồng nghĩa chắc chắn OOM

Ví dụ có thể dẫn đến 137:

1. Container vượt giới hạn bộ nhớ và kernel chọn kill tiến trình.
2. `docker stop` gửi SIGTERM nhưng ứng dụng không thoát đúng hạn; Docker dùng SIGKILL.
3. Operator hoặc một thành phần khác gửi SIGKILL.
4. Hạ tầng/runtime kết thúc tiến trình theo cách dẫn tới cùng kết quả.

Để xác minh, đọc đồng thời:

~~~bash
docker inspect --format \
  'Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} Started={{.State.StartedAt}} Finished={{.State.FinishedAt}}' \
  ten-container

docker logs --timestamps --tail 100 ten-container
docker events --since 15m --filter type=container --filter container=ten-container
~~~

`docker events` là luồng theo dõi; sau khi xem đủ, nhấn **Ctrl+C**. Nếu `OOMKilled=true` thì Docker đã ghi nhận OOM kill. Nếu `OOMKilled=false`, mã 137 vẫn có thể xuất phát từ timeout hoặc SIGKILL trực tiếp; cần đối chiếu log kernel, events của runtime và hệ thống giám sát. Không mặc định tăng RAM chỉ vì thấy 137.

### 7.3. 143 có thể là shutdown dự kiến

Một ứng dụng chưa tự xử lý SIGTERM có thể kết thúc do tác động mặc định của tín hiệu và để lại mã 143 theo quy ước shell/runtime. Đây có thể xảy ra **trong một đợt triển khai có chủ đích**, không tự động là lỗi.

Ngược lại, ứng dụng bắt SIGTERM, flush state thành công rồi `exit(0)` có thể báo mã 0. Vì thế **đừng đặt yêu cầu “mọi container đều phải exit 0 khi stop” mà không xét loại workload và hợp đồng shutdown của ứng dụng**.

## 8. Quy trình chẩn đoán có bằng chứng

Khi có hiện tượng “container không chịu dừng” hoặc “dịch vụ tự thoát”, dùng trình tự sau:

~~~mermaid
flowchart TD
    A["Xác minh context và container"] --> B["docker inspect: status, exit, OOM, PID"]
    B --> C{"Container còn chạy?"}
    C -->|Có| D["docker top + logs<br/>PID 1, child, zombie, handler"]
    C -->|Không| E["logs + events + cấu hình start<br/>phân biệt exit code / CLI failure"]
    D --> F{"Nhận SIGTERM?"}
    F -->|Không rõ| G["Kiểm tra shell wrapper, PID 1,<br/>stop signal và trạng thái paused"]
    F -->|Có nhưng không thoát| H["Kiểm tra worker, timer, I/O,<br/>deadline và grace period"]
    E --> I["Phân loại OOM, signal, command<br/>hoặc lỗi ứng dụng"]
    G --> J["Điều chỉnh một nguyên nhân<br/>và kiểm thử trên staging"]
    H --> J
    I --> J
~~~

### Bước 1 — Xác định sự kiện và phạm vi

Ghi tên container/ID, Docker context, hostname của Docker Engine, thời điểm bắt đầu/kết thúc, tác vụ deploy/healthcheck gần nhất. Khi có nhiều instance, xác định instance nào bị lỗi và instance nào đang phục vụ traffic.

### Bước 2 — Thu thập trạng thái trước khi thay đổi

~~~bash
docker ps -a --no-trunc --filter name=ten-container
docker inspect --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} PID={{.State.Pid}}' ten-container
docker inspect --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}} StopSignal={{.Config.StopSignal}}' ten-container
docker logs --timestamps --tail 200 ten-container
~~~

Nếu lệnh `docker logs` trả ít thông tin, kiểm tra logging driver và nơi ứng dụng thực sự ghi log. Nó chủ yếu hiển thị stdout/stderr được Docker thu thập theo driver hỗ trợ; log ghi riêng vào file bên trong container có thể không xuất hiện.

### Bước 3 — Kiểm tra cây tiến trình khi còn chạy

~~~bash
docker top ten-container
~~~

Tìm shell làm PID 1, tiến trình con không thuộc supervisor mong đợi, zombie, số lượng worker tăng liên tục, trạng thái `D` hoặc chuỗi parent/child bất thường.

### Bước 4 — Ghép timeline với sự kiện

~~~bash
docker events --since 30m --filter type=container --filter container=ten-container
~~~

Đọc sự kiện như `start`, `die`, `kill`, `oom`, `restart` khi có. Dòng sự kiện tồn tại hay không phụ thuộc khoảng thời gian và những gì daemon còn ghi nhận; thiếu event không đủ để phủ nhận một sự cố.

### Bước 5 — Khoanh đúng nguyên nhân và thử sửa có kiểm soát

- Nếu **PID 1 là shell wrapper**: xem cách khởi chạy, ưu tiên `exec` hoặc handler forward đúng.
- Nếu **nhiều zombie**: xem parent nào chưa reap, dùng init/subreaper nếu phù hợp và sửa logic quản lý process.
- Nếu **137 + OOM evidence**: kiểm tra memory limit, memory metrics, nguyên nhân tăng tiêu thụ.
- Nếu **137 + stop timeout**: tối ưu shutdown handler, kiểm tra timeout các dependency, cân chỉnh grace period có cơ sở.
- Nếu **127 hoặc 126**: xác minh binary, permissions, working directory và platform/architecture của image.
- Nếu **139/134**: thu thập crash dump/stack trace theo chính sách, xem native code hoặc runtime.

Chỉ restart/redeploy khi đã biết cần làm gì và đã lưu bằng chứng đủ để xử lý nguyên nhân về sau.

## 9. Thực hành A: tín hiệu được xử lý và container thoát sạch

Bài thực hành dưới đây dùng image `alpine:3.21` trong **Docker Engine Linux**, không yêu cầu source code bên ngoài. Ví dụ là cú pháp Bash/Zsh; trên PowerShell có thể nhập mỗi lệnh trên một dòng như đã viết. Chỉ chạy trên môi trường thực hành do bạn quản lý.

### Tạo container có trap SIGTERM

~~~bash
docker run -d --name sig-grace-lab --restart=no alpine:3.21 sh -c 'trap "echo received-TERM; exit 0" TERM; while :; do sleep 1 & wait $!; done'
~~~

Giải thích:

- Shell là PID 1, **có đăng ký trap** cho `SIGTERM`.
- Vòng lặp tạo `sleep` ở background và dùng `wait` để quản lý child; cách viết này cho shell cơ hội xử lý trap khi tín hiệu làm gián đoạn wait.
- Khi nhận SIGTERM, shell in `received-TERM` và tự thoát với mã 0.

Kiểm tra rồi dừng:

~~~bash
docker top sig-grace-lab
docker stop --timeout 3 sig-grace-lab
docker inspect --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}}' sig-grace-lab
docker logs --tail 20 sig-grace-lab
~~~

Kết quả thường thấy: log có `received-TERM`, container `exited`, exit code 0, `OOMKilled=false`. Thời điểm stop và lập lịch process có thể làm log khác đôi chút. Nếu muốn chạy lại lab, xóa container cũ bằng `docker rm sig-grace-lab` trước khi tạo container cùng tên.

~~~bash
docker rm sig-grace-lab
~~~

**Bài học:** Có handler và quản lý child đúng cho phép ứng dụng thoát có kiểm soát. Khi chương trình thực sự là ứng dụng server, hãy hiện thực handler ở ngôn ngữ của ứng dụng, không dựa vào shell trap để bọc mãi mọi service.

## 10. Thực hành B: SIGTERM bị bỏ qua, kết thúc do hết hạn

Để tái hiện trường hợp stop bị timeout mà không phải chờ quá lâu, tạo một container **cố tình bỏ qua TERM**:

~~~bash
docker run -d --name sig-timeout-lab --restart=no alpine:3.21 sh -c 'trap "" TERM; while :; do sleep 1; done'
~~~

Thử dừng với thời gian chờ ngắn:

~~~bash
docker stop --timeout 2 sig-timeout-lab
docker inspect --format 'Status={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}}' sig-timeout-lab
docker logs --tail 20 sig-timeout-lab
~~~

Kết quả thường gặp trên Linux: `Status=exited`, `Exit=137` và `OOM=false` do Docker phải dùng SIGKILL sau khi chờ hai giây. Đây là **ví dụ có chủ đích**, không chứng minh tất cả container exit 137 đều do stop timeout. Lịch trình và môi trường host có thể ảnh hưởng quan sát.

~~~bash
docker rm sig-timeout-lab
~~~

**Tự suy luận:** Nếu chỉ nhìn exit code 137, bạn có thể nhầm với OOM. Việc so sánh `State.OOMKilled`, thời điểm `docker stop` và bằng chứng từ Docker events giúp phân biệt.

## 11. Thực hành C: mã thoát do chương trình tự quyết định

Chạy một lệnh cố tình thoát với mã 23, **không dùng `--rm`** để giữ metadata cho việc quan sát:

~~~bash
docker run --name sig-exit-lab alpine:3.21 sh -c 'echo leaving-with-23; exit 23'
docker inspect --format 'Status={{.State.Status}} Exit={{.State.ExitCode}}' sig-exit-lab
docker logs sig-exit-lab
docker rm sig-exit-lab
~~~

Ở Bash, exit status của `docker run` ngay sau lệnh có thể xem bằng `echo $?`; ở PowerShell có thể xem qua `$LASTEXITCODE`. Giá trị 23 được chương trình chủ động trả về nên không có lý do suy ra SIGKILL, OOM hoặc vấn đề daemon.

Để kiểm tra trường hợp command không tồn tại mà không ảnh hưởng container đang chạy:

~~~bash
# Ví dụ dự kiến thất bại vì image Alpine không có lệnh này
docker run --rm alpine:3.21 khong-co-lenh-nay
~~~

Với `docker run`, kết quả thường là mã 127 và thông báo không tìm thấy chương trình. Khi điều tra, ghi cả **stderr của Docker CLI** vì một số lỗi khởi chạy không để lại container có thể inspect.

## 12. Dockerfile: thiết kế ENTRYPOINT để tín hiệu tới đúng nơi

Hãy so sánh hai cách khai báo:

**Vấn đề thường gặp — shell form:**

~~~dockerfile
FROM alpine:3.21
COPY app /usr/local/bin/app
ENTRYPOINT /usr/local/bin/app
~~~

Shell trở thành lớp trung gian; nếu không có logic forward signal, ứng dụng có thể không được yêu cầu shutdown đúng cách.

**Khuyến nghị — exec form:**

~~~dockerfile
FROM alpine:3.21
COPY app /usr/local/bin/app
ENTRYPOINT ["/usr/local/bin/app"]
STOPSIGNAL SIGTERM
~~~

Tiến trình `app` là tiến trình chính và cần cài handler SIGTERM/cleanup phù hợp. `STOPSIGNAL` chỉ ghi rõ tín hiệu dùng để stop, không tự viết logic xử lý tín hiệu cho ứng dụng.

Khi cần entrypoint script:

~~~dockerfile
FROM alpine:3.21
COPY app /usr/local/bin/app
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
~~~

Nội dung `entrypoint.sh` minh họa:

~~~sh
#!/bin/sh
set -e

echo "Preparing runtime..."
# Thêm bước chuẩn bị thực sự cần thiết tại đây.

exec /usr/local/bin/app "$@"
~~~

`exec` thay thế shell bằng ứng dụng nên không để lại một shell wrapper không xử lý signal giữa Docker và app. **Các file app, script trong ví dụ là giả định**; cần có binary hợp lệ, permissions thực thi và kiến trúc phù hợp trước khi build.

## 13. Docker Compose: cấu hình init, stop signal và grace period

Compose cho phép khai báo các tùy chọn liên quan vòng đời tiến trình:

~~~yaml
services:
  worker:
    image: alpine:3.21
    init: true
    command:
      - sh
      - -c
      - |
        trap 'echo received-TERM; exit 0' TERM
        while :; do
          sleep 1 &
          wait $$!
        done
    stop_signal: SIGTERM
    stop_grace_period: 20s
    restart: "no"
~~~

Giải thích:

- `init: true` đặt init nhỏ làm tiến trình chính để forward signal và reap những child nó có trách nhiệm thu hồi.
- `command` là một danh sách tham số rõ ràng; shell được gọi có chủ đích để chạy ví dụ.
- `$$!` là cách **escape dấu `$` trong Compose**, để shell bên trong container nhận đúng `$!` (PID của background job gần nhất) sau khi Compose xử lý biến.
- `stop_signal: SIGTERM` đặt tín hiệu dừng khi gọi Compose stop/down theo hành vi backend.
- `stop_grace_period: 20s` yêu cầu Compose chờ tối đa khoảng 20 giây để container thoát trước khi ép dừng.
- `restart: "no"` giữ lab không tự chạy lại, thuận tiện quan sát exit status.

Với file `compose.yaml` đã lưu trong một thư mục thực hành, các lệnh là:

~~~bash
docker compose -f compose.yaml config
docker compose -f compose.yaml up -d
docker compose -f compose.yaml ps
docker compose -f compose.yaml stop worker
docker compose -f compose.yaml logs --tail 30 worker
docker compose -f compose.yaml ps -a
docker compose -f compose.yaml down
~~~

**Chọn đúng project và context** trước khi gọi `stop` hoặc `down`. Nếu cần dùng staging, viết rõ `docker --context team-staging compose -f compose.yaml ...` cho từng lệnh và chỉ thực hiện khi đã xác minh daemon đích.

### Restart policy có thể che dấu crash

Nếu đặt `restart: always` hoặc `restart: on-failure`, một container thoát có thể được daemon khởi động lại theo policy. Khi chỉ xem `docker ps`, bạn có thể thấy container đang `running` mà bỏ lỡ các lần crash gần đây.

Hãy kiểm tra thêm:

~~~bash
docker inspect --format 'RestartCount={{.RestartCount}} Status={{.State.Status}} Exit={{.State.ExitCode}}' ten-container
docker logs --timestamps --tail 100 ten-container
~~~

Giá trị exit code trên một container đã chạy lại phản ánh **trạng thái hiện tại/lần dừng được lưu**, không phải lịch sử đầy đủ tất cả lần restart. Sử dụng metrics, logs và Docker events để dựng chuỗi sự kiện. Một service có `healthcheck` báo `unhealthy` cũng không tự được Docker Engine độc lập restart chỉ vì unhealthy, trừ khi có thành phần điều phối/chính sách khác thực hiện.

## 14. Bảng quyết định theo triệu chứng

| Hiện tượng | Giả thuyết đầu tiên cần kiểm tra | Bằng chứng | Cách khắc phục hướng tới nguyên nhân |
| --- | --- | --- | --- |
| `docker stop` luôn chờ hết timeout | PID 1 không xử lý/forward TERM hoặc app shutdown bị kẹt. | `docker top`, `Entrypoint`/`Cmd`, thời gian `stop`, log handler. | Dùng exec form, thêm handler và deadline cho shutdown, xem lại grace period. |
| Container có hàng trăm `<defunct>` | Parent không gọi `wait()` để reap child. | `docker top ... stat` với nhiều `Z`, quan hệ PPID. | Sửa quản lý child, dùng init/subreaper khi phù hợp. |
| Ứng dụng server còn child nhưng container exited | PID 1 kết thúc; container phụ thuộc tiến trình chính. | `State.Status`/`ExitCode`, process tree trước khi thoát, log. | Giữ server làm tiến trình chính; supervisor đúng hoặc tách service. |
| Exit 137 cùng `OOMKilled=true` | Cgroup memory limit bị vượt và kernel xử lý OOM. | Memory events, memory usage/limit, logs kernel. | Sửa memory leak, giới hạn concurrency hoặc cân chỉnh memory budget. |
| Exit 137 với `OOMKilled=false` sau `docker stop` | SIGTERM không hoàn tất; Docker gửi SIGKILL khi hết hạn. | Timeline stop/event, log, trạng thái PID 1. | Sửa handler, I/O, timeout; xác định grace period thích hợp. |
| Exit 139 | Crash do SIGSEGV hoặc chương trình trả đúng mã 139. | Core dump, stack trace, native code/log runtime. | Debug crash, kiểm tra binary và thư viện. |
| Exit 143 sau deploy | Tiến trình bị SIGTERM khi dừng hợp lệ. | Lịch deploy, event, log shutdown. | Xác định đây có phải kết thúc mong đợi; tránh cảnh báo sai. |
| Exit 126 hoặc 127 khi khởi chạy | Không thực thi được hoặc không tìm thấy command. | Stderr Docker, Dockerfile `ENTRYPOINT`/`CMD`, file mode. | Sửa path, shebang, quyền execute, image/architecture. |
| Container chạy nhưng API không phục vụ | PID 1 vẫn sống nhưng app phụ thuộc đã chết hoặc bị treo. | `docker top`, app metrics, healthcheck, port/log. | Thiết kế process supervision/healthcheck, fail fast hoặc restart đúng cơ chế. |
| Không thể `docker exec` hoặc gửi tín hiệu | Container đã exited/paused, daemon sai, quyền thiếu. | Context, `docker ps -a`, `docker inspect`, lỗi từ CLI. | Chọn đúng daemon, xác minh trạng thái, quyền và thao tác phù hợp. |

Không tự động áp dụng một “lệnh chữa mọi lỗi” như `docker kill -9` hoặc `docker restart` cho toàn bộ bảng. Chúng có thể làm dịch vụ tạm hoạt động lại nhưng khiến thông tin sự cố bị mất, gây gián đoạn mới hoặc làm tăng nguy cơ mất dữ liệu.

## 15. Tình huống thực tế: một worker bị dừng cưỡng bức mỗi lần deploy

Giả sử một worker xử lý hàng đợi đặt trong container. Sau mỗi lần deploy, log dừng đột ngột, Docker ghi `Exit=137`, worker mới lên nhưng một số tác vụ bị xử lý lại.

**Quan sát đã có:**

1. Pipeline gọi `docker compose stop worker` trước khi cập nhật image.
2. `docker inspect` cho thấy `OOMKilled=false`, thời điểm exit trùng với đợt deploy.
3. `docker top` trước khi dừng cho thấy PID 1 là shell, ứng dụng worker là PID con.
4. Trong log của worker không có dòng “received SIGTERM” hay “finish current job”.
5. Lệnh stop chờ đúng khoảng grace period rồi container kết thúc.

Từ các bằng chứng này, giả thuyết ưu tiên là **PID 1 shell không forward tín hiệu tới worker**, hoặc worker đã nhận nhưng không kịp hoàn thành shutdown. Cần xem Dockerfile/entrypoint và thử trên staging bằng công việc có deadline đã biết.

**Thiết kế sửa đổi có thể kiểm thử:**

- Chạy ứng dụng worker trực tiếp bằng exec form hoặc `exec` ở cuối entrypoint script.
- Worker nhận SIGTERM, ngừng nhận tác vụ mới, đánh dấu shutdown, chờ task đang xử lý trong giới hạn có kiểm soát.
- Cấu hình `stop_grace_period` phù hợp với deadline tối đa của task và hệ thống điều phối.
- Thiết kế task idempotent để khởi chạy lại không gây ghi trùng khi có crash hoặc buộc kill.
- Quan sát log handler, latency dừng, exit code và event sau đợt deploy thử nghiệm.

**Không thể kết luận** từ mã 137 riêng lẻ rằng máy thiếu RAM hoặc Docker Engine bị lỗi. Timeline và cây tiến trình đưa ra hướng kiểm chứng có giá trị hơn.

## 16. Câu hỏi tự kiểm tra

**Câu 1.** `docker stop` đã gửi SIGTERM cho PID 1, nhưng ứng dụng Node.js là child của một shell. Vì sao Node.js có thể không nhận SIGTERM?

*Gợi ý đáp án:* Docker nhắm tới tiến trình chính/PID 1. Shell không mặc nhiên forward tín hiệu tới child. Dùng exec form, `exec` trong entrypoint hoặc viết forward logic phù hợp.

**Câu 2.** Trên Linux, thấy nhiều tiến trình `Z` nhưng CPU chúng gần 0. Đó có phải bằng chứng chương trình vẫn chạy ngầm không?

*Gợi ý đáp án:* Không. `Z` nghĩa là tiến trình đã kết thúc nhưng parent chưa thu hồi trạng thái. Cần tìm parent và cơ chế `wait()`.

**Câu 3.** `ExitCode=137` và `OOMKilled=false`. Có thể kết luận chắc chắn daemon đã dùng SIGKILL sau stop timeout không?

*Gợi ý đáp án:* Chưa. Cần đối chiếu lệnh stop, Docker events và các tác nhân có thể gửi SIGKILL khác. `OOMKilled=false` chỉ làm giảm khả năng một số dạng OOM được Docker ghi nhận.

**Câu 4.** Một container sử dụng `--init`, nhưng ứng dụng vẫn deadlock khi shutdown. `--init` có chữa được không?

*Gợi ý đáp án:* Không. Init nhỏ giúp forward signal và reap các child phù hợp; nó không sửa deadlock hoặc logic shutdown của ứng dụng.

**Câu 5.** Vì sao `docker run ... missing-command` thường trả 127 nhưng `docker run ... sh -c 'exit 127'` cũng có thể trả 127?

*Gợi ý đáp án:* Cùng một mã có thể xuất phát từ lỗi khởi chạy hoặc chương trình chủ động thoát. Cần nhìn stderr, thông tin container tồn tại và `State.ExitCode`, không chỉ nhìn con số.

**Câu 6.** Worker chạy lại liên tục nhưng `docker ps` luôn thấy trạng thái `running`. Bạn xem gì tiếp theo?

*Gợi ý đáp án:* Kiểm tra restart policy, `RestartCount`, log theo timestamp, Docker events và các số đo sẵn có; trạng thái running là ảnh chụp tại thời điểm đọc.

**Câu 7.** Vì sao không nên dùng `docker pause` để kiểm tra một ứng dụng có xử lý SIGTERM đúng hay không?

*Gợi ý đáp án:* Pause dùng freezer cgroup để đình chỉ tiến trình; ứng dụng không được thực thi handler trong khoảng đóng băng. Muốn kiểm tra shutdown phải gửi stop signal trong điều kiện vận hành có thể kiểm soát.

## 17. Tổng kết để áp dụng khi vận hành

Mỗi lần chẩn đoán vấn đề tiến trình Docker, hãy tách ba tầng: **PID 1 và cây tiến trình**, **cơ chế gửi/nhận tín hiệu**, **mã thoát và trình tự sự kiện**. Orphan khác zombie; PID 1 không tự đảm bảo forward/reap; `docker stop` khác `docker kill`; và mã 137 không tự chứng minh OOM.

Thiết kế đúng cần ứng dụng xử lý SIGTERM, khởi chạy bằng exec form hoặc entrypoint có `exec`, dùng `--init` khi cần quản lý child, thiết lập grace period có cơ sở và theo dõi sự cố qua `inspect`, `top`, `logs`, `events`. Những nguyên tắc này giúp deploy bằng Dockerfile và Compose ổn định hơn, xử lý lỗi có bằng chứng và giảm dừng cưỡng bức trong hệ thống production.

## Tài liệu tham khảo chính thức

- [Docker Docs — docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/): stop signal, timeout và SIGKILL sau grace period.
- [Docker Docs — docker container kill](https://docs.docker.com/reference/cli/docker/container/kill/): gửi tín hiệu cho tiến trình chính của container.
- [Docker Docs — Run multiple processes in a container](https://docs.docker.com/engine/containers/multi-service_container/): trách nhiệm của tiến trình chính, init và quản lý child.
- [Docker Docs — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): exit status 125/126/127, `--init` và stop options.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): exec form, shell form, `ENTRYPOINT` và `STOPSIGNAL`.
- [Docker Docs — Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/): `init`, `stop_signal` và `stop_grace_period`.
- [Docker Docs — docker container top](https://docs.docker.com/reference/cli/docker/container/top/) và [docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): quan sát tiến trình và trạng thái container.

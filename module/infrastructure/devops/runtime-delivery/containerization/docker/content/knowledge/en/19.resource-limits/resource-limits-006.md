# Giới hạn số tiến trình và nguy cơ tạo quá nhiều tiến trình con

## 1. Vì sao một container cần giới hạn số tiến trình?

Một ứng dụng chạy trong container có thể trông rất đơn giản: một tiến trình chính lắng nghe HTTP, một vài worker xử lý nền và một số thread phục vụ I/O. Khi có tải lớn hoặc lỗi lập trình, số tác vụ thực thi có thể tăng bất thường: mỗi request sinh thêm một process, worker khởi chạy child process nhưng không thu hồi, chương trình tạo thread mới vô hạn, hoặc một script lặp việc gọi lệnh hệ thống. Kết quả có thể là **không tạo thêm được tiến trình**, request thất bại, healthcheck không chạy, hoặc host Docker bị cạn tài nguyên nếu không có cơ chế kiểm soát.

Bản chất của vấn đề không nằm ở việc image lớn hay nhỏ. Một image chỉ vài MB vẫn có thể tạo hàng trăm hoặc hàng nghìn tác vụ nếu chương trình bên trong liên tục gọi `fork`, `clone`, `pthread_create` hoặc tương đương. Ngay cả khi container có giới hạn CPU và bộ nhớ, **số lượng tiến trình/thread** vẫn là một chiều tài nguyên cần được quản lý riêng.

Docker Engine trên Linux cung cấp cơ chế giới hạn số tác vụ trong container bằng **PIDs controller của cgroups**, thường được cấu hình qua `docker run --pids-limit` hoặc `pids_limit` trong Docker Compose. Giới hạn này giúp khoanh vùng một kiểu lỗi tiêu thụ tài nguyên, nhưng không thay thế việc sửa lỗi lập trình, thiết kế worker pool, xử lý tiến trình con hoặc giám sát.

Bài thuộc chương **Giới hạn tài nguyên** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**, liên hệ kiến trúc Docker Engine, image/container, Dockerfile, BuildKit, Compose, mạng, volume, kiểm soát tài nguyên và vận hành an toàn.

Sau bài học, bạn có thể:

- Giải thích sự khác nhau giữa **PID namespace** và **PIDs cgroup controller**.
- Hiểu vì sao **thread cũng có thể chiếm hạn mức PIDs**, không chỉ các process hiển thị dưới tên chương trình.
- Cấu hình `--pids-limit` bằng Docker CLI và `pids_limit` bằng Compose.
- Phân biệt giới hạn PIDs với `--cpus`, `--memory`, `--ulimit nproc` và giới hạn file descriptors.
- Nhận diện nguyên nhân tăng tiến trình: process leak, thread leak, retry không kiểm soát, worker pool và zombie/orphan.
- Sử dụng `docker stats`, `docker top`, `docker inspect`, application logs và `pids.current`/`pids.events` để chẩn đoán.
- Thực hành quan sát số tiến trình bằng một bài lab **hữu hạn**, không thực hiện fork bomb không giới hạn.
- Xác định ngưỡng hợp lý, thiết kế backpressure, cảnh báo và ứng phó khi container đạt trần PIDs.

## 2. Hiểu đúng “process”, “thread”, “PID” và “tiến trình con”

### 2.1 Process và thread ở Linux

**Process** là một tiến trình thực thi có không gian địa chỉ và tài nguyên theo mô hình của hệ điều hành. Một process có thể có một hoặc nhiều **thread**, tức các luồng thực thi chia sẻ nhiều tài nguyên của cùng process.

Ví dụ:

- Một ứng dụng Python dùng `multiprocessing` có thể tạo nhiều process con.
- Một JVM có thể chỉ xuất hiện như một process Java ở góc nhìn đơn giản, nhưng bên trong tồn tại nhiều Java/native threads.
- Một server HTTP có thể sử dụng một master process và nhiều worker process.
- Một chương trình Node.js có một main event loop, nhưng cũng có thể dùng worker threads, thread pool và child processes.
- Một shell script chạy nhiều lệnh `sleep` với dấu `&` sẽ tạo các tiến trình con chạy nền.

Ở Linux, PIDs controller tính các **tasks** thuộc cgroup: trong thực tế, điều này bao gồm những luồng thực thi của process nhiều thread. Do đó, **giới hạn PIDs không chỉ là số dòng process khác nhau trong một màn hình `ps` đơn giản**.

### 2.2 PID, PPID và quan hệ cha–con

Mỗi task/process có định danh trong PID namespace tương ứng. Trong cách quan sát process thông thường:

- **PID** là số định danh tiến trình theo namespace đang được xem.
- **PPID** là PID của tiến trình cha ở góc nhìn đó.
- **Child process** là tiến trình được tạo bởi một tiến trình khác theo cơ chế hệ điều hành.
- **Thread** có thể chia sẻ một thread-group ID với các thread khác trong cùng process, nhưng vẫn tiêu thụ task slot.

Ví dụ khái niệm:

```text
PID 1: init hoặc ứng dụng chính
└── PID 7: web-server master
    ├── PID 13: worker A
    ├── PID 14: worker B
    └── PID 15: worker C
        └── PID 21: lệnh xử lý ảnh con
```

Cây process có thể thay đổi theo runtime và cách `PID 1` được tổ chức. Trong Docker, không nên mặc định mọi ứng dụng có một PID 1 là server trực tiếp: với `docker run --init`, một init nhỏ nhận vai trò PID 1 và ứng dụng thường là process con của nó.

### 2.3 Một container không nhất thiết chỉ có một process

Docker thường khuyến khích một container có **một vai trò dịch vụ chính** với vòng đời rõ ràng. Điều đó **không có nghĩa** container bị giới hạn kỹ thuật ở đúng một process. Web server có thể tạo worker, chương trình có thể gọi subprocess, và runtime có thể dùng nhiều threads.

Rủi ro xuất hiện khi khả năng sinh thêm task không có **giới hạn hữu hạn** hoặc không có cơ chế thu hồi khi công việc kết thúc.

## 3. Hai tầng khác nhau: PID namespace và PIDs controller

### 3.1 PID namespace giải quyết vấn đề “nhìn thấy ai?”

Linux PID namespace giúp tách góc nhìn process của container với host và với các container khác. Một tiến trình có thể hiển thị PID nhỏ như `1` trong container, trong khi trên host nó có PID khác.

PID namespace chủ yếu liên quan đến:

- Khả năng nhìn và tương tác với các tiến trình theo namespace.
- Số PID được trình bày trong container.
- Hành vi PID 1, thu hồi child process và tín hiệu.
- Mức cô lập process theo chính sách container.

**PID namespace không tự áp đặt một trần nhỏ cho tổng số process/thread container được phép tạo.** Một container có namespace riêng vẫn có thể tiêu thụ tài nguyên kernel của host nếu không có giới hạn phù hợp.

### 3.2 PIDs cgroup controller trả lời “được có bao nhiêu task?”

Trên Linux, **control groups (cgroups)** quản lý và giới hạn tài nguyên của một tập process/task. Với PIDs controller, kernel có thể theo dõi số task trong một cgroup và các cgroup con của nó, đồng thời từ chối tạo task mới khi đạt giới hạn hiệu lực.

```mermaid
flowchart TD
    H["Linux host: tập tài nguyên process/task hữu hạn"] --> CG["Cgroup hierarchy: PIDs controller"]
    CG --> C1["Container A: pids.max = 64"]
    CG --> C2["Container B: pids.max = 128"]
    C1 --> M["Main process + init"]
    C1 --> W["Child processes / worker processes"]
    C1 --> T["Threads do các process tạo ra"]
    C2 --> B["Tasks của container B"]
    C1 -.-> NS["PID namespace: góc nhìn PID riêng"]
    C2 -.-> NS2["PID namespace khác"]
```

Khi container A đạt trần, một yêu cầu tạo task mới trong phạm vi của nó có thể bị kernel từ chối, dù container B còn khả năng tạo task theo hạn mức của B. Tính cô lập này chỉ có ý nghĩa khi PIDs controller được cấu hình và cưỡng chế đúng ở host/Engine.

**Giới hạn PIDs không bảo đảm host không bao giờ hết tài nguyên.** Một process có thể dùng quá nhiều CPU/memory/file descriptors, và nhiều container cùng có trần PIDs cao vẫn có thể làm host bị áp lực. Hệ thống còn có giới hạn cấp host và cgroup cha.

### 3.3 Cgroup v1 và cgroup v2

Tên file kiểm soát PIDs có những điểm tương đồng nhưng đường dẫn có thể khác:

| Cơ chế | Ví dụ file | Ý nghĩa |
| --- | --- | --- |
| Cgroup v2 | `pids.max` | Số task tối đa trong cgroup và phạm vi con, hoặc `max` nếu không đặt giới hạn ở cấp đó |
| Cgroup v2 | `pids.current` | Số task hiện được tính trong cgroup và các cgroup con |
| Cgroup v2 | `pids.events` | Bộ đếm sự kiện PIDs, thường có trường `max` cho lần yêu cầu tạo task bị từ chối do giới hạn |
| Cgroup v1 PIDs | `pids.max`, `pids.current`, `pids.events` dưới mount của controller | Vai trò tương tự; vị trí mount và cách quan sát phụ thuộc hệ thống |

Ví dụ đường dẫn có thể gặp:

```text
# Cgroup v2 trong một số Linux containers:
/sys/fs/cgroup/pids.max
/sys/fs/cgroup/pids.current
/sys/fs/cgroup/pids.events

# Cgroup v1 ở một số môi trường:
/sys/fs/cgroup/pids/pids.max
/sys/fs/cgroup/pids/pids.current
/sys/fs/cgroup/pids/pids.events
```

Đây là các đường dẫn **thường gặp**, không cam kết container nào cũng mount những file này đúng vị trí hoặc cho phép đọc. Trên Docker Desktop, rootless Docker hoặc cgroup namespace tùy cấu hình, khả năng quan sát có thể khác. Không tự chỉnh file cgroup trên host khi chỉ cần đọc và chẩn đoán.

## 4. Vì sao sinh quá nhiều tiến trình là nguy hiểm?

### 4.1 Process leak và thread leak

**Process leak** xảy ra khi ứng dụng tạo child processes liên tục nhưng không quản lý vòng đời hoặc không kết thúc/thu hồi chúng đúng cách. **Thread leak** tương tự ở mức luồng thực thi: thread mới được tạo, tồn tại lâu không cần thiết hoặc không được join/giải phóng.

Các nguyên nhân điển hình:

1. Mỗi HTTP request tạo một tiến trình thay vì dùng worker pool giới hạn.
2. Một vòng retry gọi lại external command liên tục và không chờ lần trước kết thúc.
3. Các lệnh nền được khởi động nhưng process cha không theo dõi/`wait`.
4. Hệ thống giám sát nội bộ mở một thread riêng cho mỗi kết nối và không có timeout.
5. Một scheduler kích hoạt cùng job mới trước khi job trước kết thúc.
6. Một worker con gặp lỗi, supervisor ngay lập tức tạo worker thay thế liên tục (spawn loop).
7. Chương trình nhận yêu cầu không tin cậy có thể bị khai thác để mở quá nhiều tiến trình/threads.

### 4.2 Hiện tượng fork bomb

**Fork bomb** là mẫu lỗi hoặc tấn công mà tiến trình tạo thêm tiến trình con với tốc độ vượt khả năng tài nguyên, thường có đặc điểm tự khuếch đại. Không cần chạy một đoạn mã fork bomb để học giới hạn tài nguyên: **tạo số lượng tiến trình hữu hạn** và quan sát bộ đếm là đủ.

Giới hạn PIDs có thể ngăn một container tạo thêm task khi đạt trần, hạn chế phạm vi ảnh hưởng của kiểu tiêu thụ này. Tuy nhiên, nó **không chữa** thuật toán tạo process bất thường; ứng dụng sẽ bắt đầu gặp lỗi spawn/fork và có thể không đáp ứng request.

### 4.3 Các triệu chứng khi vượt giới hạn

Tùy runtime, ngôn ngữ, syscall và nguyên nhân, có thể gặp:

```text
fork: Resource temporarily unavailable
sh: can't fork
pthread_create: Resource temporarily unavailable
java.lang.OutOfMemoryError: unable to create native thread
OSError: [Errno 11] Resource temporarily unavailable
```

Đây là **ví dụ lỗi thường gặp**, không phải bằng chứng tự động rằng Docker đã chặn vì `--pids-limit`. Những nguyên nhân khác như memory pressure, `RLIMIT_NPROC`, kernel-wide process/thread limit hoặc cgroup cha cũng có thể gây lỗi tương tự.

Ở Linux, syscall tạo task như `fork`/`clone` thường trả lỗi kiểu `EAGAIN` khi gặp giới hạn số process/task. Chương trình phải xử lý lỗi có kiểm soát thay vì retry sát vòng lặp và làm host càng bị áp lực.

### 4.4 Tác động lan sang healthcheck và công cụ debug

Khi container gần trần PIDs:

- Ứng dụng có thể không tạo được request handler hoặc worker mới.
- Healthcheck dùng `sh`, `curl` hoặc chương trình con có thể **không khởi tạo được**, khiến trạng thái container chuyển `unhealthy`.
- `docker exec` có thể bị từ chối hoặc lỗi nếu không còn chỗ tạo process mới trong cgroup.
- Script shutdown hoặc cleanup có thể không chạy được theo kế hoạch.
- PID 1 vẫn sống, nên `docker ps` có thể hiện `running` trong khi dịch vụ không phục vụ bình thường.

Vì vậy cần chuẩn bị cách quan sát **từ phía Docker host/Engine** như `docker top`, `docker stats` và `docker inspect`, không phụ thuộc hoàn toàn vào việc exec được vào container.

## 5. Thiết lập giới hạn bằng `docker run --pids-limit`

### 5.1 Cú pháp cơ bản

Ví dụ Docker Engine Linux hỗ trợ PIDs controller:

```bash
docker run -d \
  --name pids-demo-006 \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.5 \
  --init \
  alpine:3.21 \
  sh -c 'sleep 300'
```

Ý nghĩa:

- `--pids-limit 64` yêu cầu áp dụng trần khoảng **64 tasks** trong cgroup container theo cơ chế kernel; **thread cũng có thể dùng hạn mức này**.
- `--memory 128m` đặt giới hạn bộ nhớ riêng, không thay giới hạn PIDs.
- `--cpus 0.5` kiểm soát quota CPU theo cơ chế được hỗ trợ, không thay số tasks.
- `--init` chạy init process nhỏ để hỗ trợ chuyển tiếp tín hiệu và thu hồi các tiến trình con mồ côi.
- `alpine:3.21` là image nhỏ phục vụ thí nghiệm; lệnh `sleep 300` giữ container chạy trong thời gian quan sát.

Ví dụ tạo một container mới; chỉ chạy trên Docker Engine thử nghiệm có quyền pull image. Nếu tên đã được sử dụng, chọn tên mới thay vì xóa một container không thuộc bài lab.

### 5.2 Không giới hạn nghĩa là sao?

Khi không chỉ định `--pids-limit`, hạn mức hiệu lực phụ thuộc mặc định của Docker daemon, chính sách cgroup cha, cấu hình rootless/systemd và giới hạn kernel của host. Không được hiểu “không cấu hình” là **vô hạn về mặt vật lý** hoặc luôn có một mặc định giống nhau trên mọi Engine.

Với nhiều phiên bản Docker Linux, giá trị âm thích hợp như `--pids-limit=-1` biểu thị không giới hạn ở cấp tùy chọn này; **không dùng làm cách khắc phục lâu dài** cho process leak. Hệ thống vẫn có giới hạn kernel, user, cgroup cha và tài nguyên vật lý.

Kiểm tra tham số và khả năng hỗ trợ ở môi trường cụ thể:

```bash
docker run --help
docker info
docker version
```

Trên Windows containers và các backend không dùng Linux cgroups theo cách thông thường, cấu hình/ý nghĩa của giới hạn tiến trình có thể khác hoặc không được hỗ trợ. Bài này tập trung **Linux containers trên Docker Engine hỗ trợ PIDs controller**.

### 5.3 Hạn mức không phải lệnh giết tiến trình

Khi đã đạt trần, PIDs controller thường **ngăn các tác vụ mới được tạo**. Nó không tự lựa chọn rồi giết một worker cũ để nhường chỗ. Các process hiện hữu có thể tiếp tục chạy và kết thúc bình thường, từ đó giải phóng hạn mức cho việc tạo task sau.

Đây là khác biệt với một số cơ chế **memory OOM**, trong đó hệ thống có thể kết thúc process khi áp lực bộ nhớ vượt khả năng. Không coi lỗi fork vì PIDs là bằng chứng `OOMKilled`.

### 5.4 Thay đổi giới hạn container đang chạy

Docker cung cấp `docker update` để điều chỉnh một số ràng buộc tài nguyên cho container trên các Engine hỗ trợ:

```bash
docker update --pids-limit 96 pids-demo-006
docker inspect --format '{{.HostConfig.PidsLimit}}' pids-demo-006
```

Đây chỉ là thao tác minh họa trên **container lab của chính bạn**. Khả năng cập nhật và hạn chế theo nền tảng/phiên bản cần kiểm tra bằng `docker update --help`. Trên hệ thống thật, thay đổi giới hạn nên qua Compose/deployment configuration và quy trình rollout để tránh tình trạng cấu hình runtime khác file khai báo.

Giảm giới hạn thấp hơn số tasks đang chạy không tạo ra một cơ chế “thu hồi ngay các process dư”. Nó có thể khiến việc tạo task mới bị chặn cho tới khi số tasks xuống dưới ngưỡng, ảnh hưởng tới phục vụ request và điều khiển container.

## 6. Docker Compose: cấu hình giới hạn có thể tái lập

Trong dự án Compose dùng Docker Engine Linux hỗ trợ tùy chọn, có thể đặt **`pids_limit`** trực tiếp ở service:

```yaml
services:
  bounded:
    image: alpine:3.21
    init: true
    pids_limit: 64
    mem_limit: 128m
    cpus: 0.5
    restart: "no"
    command: ["sh", "-c", "sleep 300"]
```

- `pids_limit: 64` giới hạn số tasks theo cgroups cho container của service.
- `init: true` thêm init process hỗ trợ signal forwarding và reaping; **init cũng chiếm một task**.
- `mem_limit` và `cpus` bổ sung các giới hạn khác, không thay thế PIDs.
- `restart: "no"` tránh tự khởi động lại sau khi container kết thúc trong bài lab.
- `command` giữ chương trình hoạt động trong thời gian quan sát.

Kiểm tra cấu hình sau khi tạo một project lab độc lập:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose down
```

`docker compose up -d` có thể tạo container/network; chỉ chạy trong thư mục lab và Engine được phép. `docker compose down` trong bài này không có volume dữ liệu cần dọn. Đừng dùng `docker compose down --volumes` như thói quen ở một dự án có dữ liệu thực.

Khi thay `pids_limit` trong Compose, cần **áp dụng/recreate** container theo quy trình triển khai phù hợp để cấu hình có hiệu lực ổn định. `docker compose restart` đơn thuần không bảo đảm mọi thay đổi trong service definition được áp dụng.

### 6.1 Một bản Compose không quyết định mọi môi trường

Docker Compose standalone và việc triển khai dưới Docker Swarm/Kubernetes có những schema/hành vi resource limits khác nhau. Không mặc định `pids_limit` trên Compose standalone đồng nghĩa có một trường tương ứng được mọi orchestrator chấp nhận.

Trong hệ thống có quản lý container bên ngoài, cần kiểm tra cách nền tảng đó áp dụng PIDs controller và giới hạn cấp pod/service/node. Không copy một cấu hình Compose sang công cụ khác rồi cho rằng khả năng cưỡng chế giống hệt.

## 7. Giới hạn PIDs khác CPU, RAM, ulimit và PID namespace

### 7.1 Ma trận đối chiếu

| Cơ chế | Tài nguyên hoặc phạm vi | Khi đạt ngưỡng | Có thể thay `--pids-limit`? |
| --- | --- | --- | --- |
| `--pids-limit` | Số Linux tasks trong cgroup container và phạm vi con | Tạo task mới bị từ chối theo hạn mức hiệu lực | **Đây là cơ chế đúng mục đích** |
| `--cpus` / CPU quota | Phần CPU container được dùng theo thời gian | Throttling/chậm thực thi | Không |
| `--memory` | Bộ nhớ cgroup container | Reclaim, OOM hoặc thất bại cấp phát tùy tình huống | Không |
| `--ulimit nproc` / `RLIMIT_NPROC` | Giới hạn process/thread theo **real user ID** trong ngữ nghĩa Linux, có ngoại lệ | Spawn/thread creation có thể bị từ chối | **Không tương đương, không đảm bảo cô lập per-container** |
| `--ulimit nofile` | Số file descriptors mà một process có thể mở | Mở file/socket mới lỗi | Không |
| PID namespace | Góc nhìn và cô lập định danh process | Không định nghĩa một quota task nhỏ | Không |
| Host `kernel.pid_max` và giới hạn hệ thống | Không gian PID/threads cấp host | Tạo process có thể lỗi ở cấp toàn host | Không thay chính sách riêng từng container |

Giới hạn theo tài nguyên cần được thiết kế **kết hợp**, vì workload tiêu thụ cả CPU, RAM, descriptors, I/O, sockets và số tasks.

### 7.2 Vì sao `nproc` không thay `pids-limit`?

`RLIMIT_NPROC` có hành vi dựa vào real UID và các quy tắc/ngoại lệ của Linux; không phải bộ đếm độc lập tuyệt đối chỉ của một Docker container. Trong một số trường hợp, những process cùng UID ở nhiều nơi có thể ảnh hưởng nhau; tài khoản đặc quyền hoặc capabilities đặc biệt có thể được miễn áp dụng theo quy tắc kernel.

Vì vậy, muốn hạn chế số task trong **phạm vi cgroup container**, dùng **PIDs controller**, không chỉ dựa vào:

```bash
# Ví dụ cú pháp để nhận diện, không phải cấu hình thay thế pids-limit.
docker run --ulimit nproc=64:64 alpine:3.21 true
```

Lệnh trên không tự mang lại giới hạn PIDs cgroup tương đương. Nếu cần `nproc` cho một chính sách riêng, hãy áp dụng có hiểu biết về UID/capabilities và thử nghiệm thực tế.

### 7.3 Không suy diễn `OOMKilled` từ lỗi không tạo được thread

Một runtime có thể in chữ “out of memory” dù nguyên nhân trực tiếp là **không tạo được native thread** vì số tasks, user limit, thiếu native memory hoặc ràng buộc kernel.

Để phân biệt, cần kết hợp:

```bash
docker inspect --format '{{.State.Status}} {{.State.OOMKilled}} {{.State.ExitCode}}' pids-demo-006
docker inspect --format '{{.HostConfig.PidsLimit}} {{.HostConfig.Memory}}' pids-demo-006
docker stats --no-stream pids-demo-006
```

Một container còn `running` và `OOMKilled=false` vẫn có thể đang gặp lỗi không tạo thêm process do PIDs cap. Ngược lại, exit code 137 chỉ nói rằng tiến trình bị `SIGKILL` trong bối cảnh nhất định, **không tự chứng minh OOM**.

## 8. PID 1, zombie processes và việc thu hồi tiến trình con

### 8.1 Vòng đời tiến trình con

Khi process cha tạo child, thường cần xử lý kết quả/exit status của child bằng các cơ chế như `wait`, `waitpid` hoặc API tương ứng. Nếu child đã kết thúc nhưng cha chưa thu nhận trạng thái của nó, child có thể tồn tại ở dạng **zombie** cho đến khi được reap.

Một child mồ côi (orphan) khi cha kết thúc có thể được nhận bởi process init/subreaper thích hợp. Trong PID namespace container, **PID 1 có trách nhiệm đặc biệt đối với vòng đời các tiến trình được nhận**.

Zombies có thể làm rối process table/giám sát và là dấu hiệu xử lý vòng đời kém. Việc chúng xuất hiện trong bộ đếm PIDs của cgroup tại một thời điểm phụ thuộc trạng thái kernel/cgroup accounting; vì vậy **không lấy số zombie trong `ps` làm công thức duy nhất để tính `pids.current`**. Quan trọng là ứng dụng/supervisor phải thu hồi child đúng cách.

### 8.2 Vai trò của `--init`

Khi chạy:

```bash
docker run --init --pids-limit 64 alpine:3.21 sh -c 'sleep 300'
```

Docker khởi chạy một init process nhỏ có chức năng chuyển tiếp tín hiệu và reap các tiến trình mồ côi mà nó nhận. Điều này giúp xử lý nhiều lỗi phổ biến liên quan PID 1 và child processes.

**Nhưng `--init` không tự:**

- Chặn ứng dụng tạo quá nhiều worker hoặc thread.
- Tự sửa lỗi gọi subprocess liên tục.
- Thiết lập `--pids-limit` nếu không có cấu hình riêng.
- Đảm bảo child mà ứng dụng vẫn sở hữu được thu hồi khi ứng dụng bỏ quên `wait`.
- Thay thế logic shutdown, timeout hoặc supervision của ứng dụng.

Nên dùng các công cụ/quy tắc đúng vai trò: init cho reaping/signal forwarding, PIDs controller cho trần task và ứng dụng cho lifecycle/backpressure.

### 8.3 PID 1 và tín hiệu khi stop container

Docker thường gửi tín hiệu dừng tới process khởi đầu của container, đợi một khoảng thời gian, rồi có thể dùng tín hiệu mạnh hơn nếu process không thoát. Một shell wrapper làm PID 1 và không chuyển tiếp tín hiệu đúng có thể khiến child bị kết thúc đột ngột hoặc không có thời gian cleanup.

Khuyến nghị:

- Dùng **exec form** cho `ENTRYPOINT`/`CMD` khi hợp lý.
- Nếu shell script khởi động server, dùng `exec server ...` ở bước cuối khi đúng kịch bản.
- Có handler cho `SIGTERM` và cơ chế graceful shutdown.
- Reap các subprocess/worker do ứng dụng tạo.
- Đặt thời gian shutdown phù hợp với công việc và tài nguyên.

Một quá trình shutdown tốt có thể làm giảm zombie, work còn dang dở và hiện tượng process tồn tại lâu sau khi request kết thúc.

## 9. Ước lượng trần PIDs phù hợp với workload

### 9.1 Không chọn 16, 64 hay 1.024 chỉ vì là số tròn

Giới hạn quá thấp làm dịch vụ hợp lệ không tạo được worker, thread hoặc healthcheck. Giới hạn quá cao giảm khả năng khoanh vùng khi phát sinh fork bomb hoặc thread leak.

Một cách ước lượng:

```text
PIDs budget =
  tasks của PID 1 / init và chương trình chính
+ tasks của worker processes
+ threads do các process tạo ra
+ helper processes / healthchecks / CLI exec cần thiết
+ độ dư cho peak hợp lệ và shutdown / recovery
```

Đây là **mô hình sizing**; không phải công thức chính xác cho mọi runtime. Một worker Java có thể tạo nhiều thread; một process Python có thể ít thread nhưng tạo nhiều worker process; một thư viện native có thể tạo background threads mà người viết ứng dụng không nhìn thấy ngay.

### 9.2 Ví dụ sizing có số liệu minh họa

Giả sử theo đo đạc thực tế ở tải cao hợp lệ, một container có:

| Thành phần | Số tasks minh họa |
| --- | ---: |
| Init và tiến trình chính | 2 |
| 8 worker processes, mỗi worker có 2 threads | 16 |
| Logging/metrics/helper và background threads | 8 |
| Healthcheck, lệnh quản trị, burst tạm thời | 10 |
| **Nhu cầu dự kiến khi peak** | **36** |

Có thể thử nghiệm mức trần **64 tasks** trong staging để có khoảng dư và quan sát lỗi/cảnh báo. Con số 64 **không phải khuyến nghị mặc định cho mọi dịch vụ**. Nếu runtime Java cần hàng trăm thread hoặc worker process nhiều hơn, giới hạn 64 sẽ quá thấp.

Trước khi đặt trần production, hãy đo:

- `docker stats` trong idle, peak hợp lệ và lúc scale/redeploy.
- PIDs hiện tại, mức đỉnh và tốc độ tăng theo thời gian.
- Số thread/worker tối đa theo cấu hình ứng dụng.
- Sự gia tăng khi dùng healthcheck, log agent, subprocess và rolling shutdown.
- Ảnh hưởng của giới hạn cgroup cha và số container trên một host.

### 9.3 Hạn mức tổng ở cấp host/parent

Giả sử host chạy 40 container, mỗi container đặt `--pids-limit 500`. Tổng mức tối đa lý thuyết lớn hơn nhiều so với khả năng host ở một thời điểm. Một cgroup/systemd unit cấp cha có thể áp mức thấp hơn và từ chối tạo task trước khi từng container chạm trần riêng.

Cần thiết kế **capacity ở cả cấp container và host**, có headroom cho Docker daemon, SSH, logging, monitoring và tác vụ khôi phục sự cố. Không phân phối quota lớn hơn nguồn thực quá mức mà không có kế hoạch kiểm soát.

## 10. Quan sát số process và thread bằng Docker

### 10.1 `docker stats` và cột PIDS

```bash
docker stats --no-stream pids-demo-006
```

Docker CLI thường hiển thị cột `PIDS` cho Linux containers. Giá trị này phản ánh số tasks đang được tính cho container ở góc nhìn của Engine; **không nên hiểu là số process ứng dụng độc lập** vì có thể bao gồm threads.

Ví dụ **bảng minh họa**:

```text
NAME           CPU %   MEM USAGE / LIMIT    PIDS
pids-demo-006  0.01%   2.5MiB / 128MiB     11
```

Đây không phải dữ liệu đã đo từ môi trường người học. Nếu PIDS tăng từ 11 lên 40 rồi 63 trong khi workload không đổi, đó là dấu hiệu cần điều tra; không thể kết luận process leak chỉ từ một snapshot đơn lẻ.

Có thể dùng format để tập trung vào các cột:

```bash
docker stats --no-stream \
  --format 'table {{.Name}}\t{{.PIDs}}\t{{.CPUPerc}}\t{{.MemUsage}}' \
  pids-demo-006
```

Tùy phiên bản CLI, các trường format và khả năng hiện PIDS cần kiểm tra bằng tài liệu/help của CLI đang dùng.

### 10.2 `docker top` xem process từ phía Engine

```bash
docker top pids-demo-006
```

Lệnh này đọc thông tin process qua Docker Engine/host và **không cần spawn một shell bên trong container** như `docker exec`. Vì vậy nó đặc biệt hữu ích khi container đang gần hoặc đã chạm PIDs limit, nơi `exec` có thể thất bại.

Kết quả và cách hiển thị PID/PPID là **góc nhìn của Engine/host**, không nhất thiết trùng PID nhìn trong container. Một số runtime dùng nhiều thread nhưng output `docker top` đơn giản chưa liệt kê từng thread; cần thêm metric cgroup hoặc công cụ hệ thống phù hợp.

### 10.3 `docker inspect` để xem cấu hình thay vì đoán

```bash
docker inspect --format '{{.HostConfig.PidsLimit}}' pids-demo-006
docker inspect --format '{{.HostConfig.Init}}' pids-demo-006
docker inspect --format '{{.State.Status}} {{.State.OOMKilled}}' pids-demo-006
```

Các trường giúp phân biệt:

- **PidsLimit:** giá trị giới hạn đã cấu hình cho container.
- **Init:** có dùng init theo HostConfig hay không.
- **State.Status:** container đang running/exited hoặc trạng thái khác.
- **OOMKilled:** dấu hiệu container bị OOM theo báo cáo của Engine khi có, không phải kết luận về PIDs.

`HostConfig.PidsLimit` phản ánh cấu hình Docker. Để xác định **giới hạn cgroups thực sự hiệu lực**, cần xem thêm bộ đếm/kernel khi môi trường cho phép.

### 10.4 Bộ đếm cgroup bên trong container

Nếu cgroup v2 được mount và các file có thể đọc:

```bash
docker exec pids-demo-006 sh -c '
  for f in /sys/fs/cgroup/pids.max /sys/fs/cgroup/pids.current /sys/fs/cgroup/pids.events
  do
    if [ -r "$f" ]; then
      echo "$f"
      cat "$f"
    fi
  done
'
```

Ở cgroup v1, có thể thử các file dưới `/sys/fs/cgroup/pids/`; chỉ đọc những gì tồn tại và được phép. Image tối giản có thể không có shell/cat, còn container đã chạm PIDs limit có thể không exec được. Khi đó sử dụng công cụ giám sát ở host/Engine hoặc metrics cgroup mà hệ thống đã thu thập sẵn.

Ví dụ output minh họa:

```text
/sys/fs/cgroup/pids.max
64
/sys/fs/cgroup/pids.current
11
/sys/fs/cgroup/pids.events
max 0
```

`pids.events` có bộ đếm **cộng dồn** cho các sự kiện tương ứng; để xác định một đợt vượt giới hạn cần so sánh **giá trị trước và sau** trong cùng cgroup. Không coi một số `max` khác 0 từ quá khứ là lỗi đang xảy ra ngay lúc đọc.

### 10.5 Có phải `docker events` luôn báo “PIDs limit exceeded”?

Không. Không nên chờ Docker Engine phát một sự kiện lifecycle tên “pids-limit-hit” cho mọi lần fork bị từ chối. `docker events` giúp theo dõi start, die, health status và những thay đổi Engine hỗ trợ, nhưng **PIDs cgroup events, application logs và metrics** mới là nguồn thích hợp để xác minh giới hạn tasks.

## 11. Thực hành A: tạo một số child processes hữu hạn

**Mục tiêu:** quan sát số tasks tăng lên khi shell tạo các tiến trình con, đồng thời giới hạn container bằng cgroups và kiểm tra từ ngoài. Đây là bài lab **an toàn với số tiến trình hữu hạn**, không có vòng tự nhân bản không giới hạn.

**Điều kiện:** Docker Engine Linux thử nghiệm hỗ trợ `--pids-limit`, tài nguyên CPU/RAM còn đủ, có thể pull `alpine:3.21`. Các lệnh dành cho shell kiểu POSIX; khi dùng PowerShell trên Windows có thể dùng các lệnh Docker riêng lẻ và giữ phần shell script nguyên vẹn trong dấu nháy thích hợp. Không thực hiện trên Docker host dùng chung đang quá tải.

### Bước 1 — Xác nhận context và tên lab

```bash
docker context show
docker ps -a --filter name=pids-demo-006
docker run --help
```

Nếu đã có container cùng tên, **không xóa** khi chưa xác định owner; hãy chọn tên lab mới và dùng thống nhất.

### Bước 2 — Tạo container giới hạn 64 tasks

```bash
docker run -d \
  --name pids-demo-006 \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.5 \
  --init \
  alpine:3.21 \
  sh -c 'sleep 300'
```

Kiểm tra:

```bash
docker inspect --format '{{.HostConfig.PidsLimit}}' pids-demo-006
docker stats --no-stream pids-demo-006
docker top pids-demo-006
```

Một container có `--init` thường có ít nhất một init task và một process phục vụ chương trình chính. Con số thực còn phụ thuộc image/runtime và thời điểm đo.

### Bước 3 — Tạo đúng tám tiến trình con ngủ tạm thời

Mở **terminal A** trên máy có Docker CLI:

```bash
docker exec pids-demo-006 sh -c '
  i=0
  while [ "$i" -lt 8 ]; do
    sleep 25 &
    i=$((i + 1))
  done
  wait
'
```

Lệnh chạy nhiều nhất **8 child processes `sleep`** ở một thời điểm trong vòng lặp này và kết thúc khi chúng hoàn thành. Nó không tự gọi lại chính script và không tạo một cây process theo cấp số nhân.

Trong khi terminal A đang chờ, mở **terminal B**:

```bash
docker stats --no-stream pids-demo-006
docker top pids-demo-006
docker inspect --format '{{.HostConfig.PidsLimit}}' pids-demo-006
```

Quan sát mong đợi: `PIDS` tăng so với lúc idle, còn trần vẫn là 64. Sau khi các `sleep 25` kết thúc và được `wait`, số tasks giảm. Không cần đưa container đến sát trần để hiểu mối liên hệ giữa child processes và bộ đếm.

### Bước 4 — Xem cgroup khi điều kiện cho phép

```bash
docker exec pids-demo-006 sh -c '
  for f in /sys/fs/cgroup/pids.max /sys/fs/cgroup/pids.current /sys/fs/cgroup/pids.events
  do
    if [ -r "$f" ]; then
      echo "$f"
      cat "$f"
    fi
  done
'
```

Nếu không có file ở đường dẫn giả định hoặc không thể exec, ghi nhận giới hạn môi trường. Không tự remount/đổi quyền host chỉ để chạy một bài lab.

### Bước 5 — Dọn container của lab

```bash
docker rm -f pids-demo-006
```

Chỉ xóa container **đúng do bài lab tạo**. Lệnh `docker rm -f` có thể kết thúc process đang chạy ngay, nên không sử dụng cho workload production hoặc tên chưa xác minh. Không dùng `docker system prune` để dọn bài này.

### Kết quả cần tự ghi

| Thời điểm | `docker stats PIDS` | `pids.current` nếu xem được | `pids.max` | Nhận xét |
| --- | --- | --- | --- | --- |
| Ngay sau khi chạy container | Người học tự điền | Người học tự điền | 64 khi được áp dụng | Idle |
| Khi có 8 `sleep` đang chạy | Người học tự điền | Người học tự điền | 64 | Child processes đang tồn tại |
| Sau khi `wait` hoàn tất | Người học tự điền | Người học tự điền | 64 | Tasks đã được thu hồi |

Các số thực tế có thể thay đổi do init, shell exec, các tasks do runtime tạo và thời điểm quan sát. Không coi số PIDS phải đúng một giá trị cố định mới là bài lab thành công.

## 12. Thực hành B: xác nhận giới hạn bằng một phép thử có trần

**Mục tiêu:** trong một container tách biệt, cố gắng khởi tạo **tối đa 20 lệnh `sleep`**, với trần PIDs chỉ **12**. Phép thử vẫn **hữu hạn** cả số lần sinh tiến trình lẫn thời gian chạy; tuyệt đối không thực hiện fork bomb tự nhân bản.

Chỉ thực hiện trên **Engine lab riêng**, không ở host nhạy cảm hoặc container đang phục vụ ứng dụng thật. Nếu môi trường Docker/rootless không cưỡng chế cgroup như mong muốn, dừng và ghi nhận, không tăng mức tạo task để “ép” host lỗi.

### 12.1 Ví dụ có hạn mức thấp

```bash
docker run --rm \
  --name pids-boundary-006 \
  --pids-limit 12 \
  --memory 128m \
  --cpus 0.5 \
  --init \
  alpine:3.21 \
  sh -c '
    i=0
    while [ "$i" -lt 20 ]; do
      sleep 12 &
      i=$((i + 1))
    done
    wait
  '
```

Điều cần hiểu:

- Vòng lặp có **tối đa 20 lần** thử chạy `sleep`, không có nhánh tự nhân bản vô tận.
- Mỗi `sleep` sống khoảng 12 giây nếu được tạo thành công.
- Trần 12 tasks bao gồm init/shell và các task khác thuộc cgroup, nên không có bảo đảm đúng 12 `sleep` chạy.
- Khi chạm trần, shell có thể báo lỗi kiểu `can't fork`/`Resource temporarily unavailable`; một số shell có thể dừng script sớm.
- `--rm` dọn container sau khi kết thúc, nên bài thử tập trung vào việc quan sát stdout/stderr. Muốn xem `pids.events` trong lúc chạy, phải có kênh giám sát cgroup phù hợp được chuẩn bị trước, không phụ thuộc `docker exec` lúc trần đã đầy.

Đây **không phải cách đo sức tải production**. Nó chứng minh cơ chế từ chối tạo task ở mức đơn giản, với giới hạn nhỏ để khoanh vùng tác động. Không lặp lại hàng loạt lần trên host dùng chung.

### 12.2 Nếu không thấy lỗi spawn?

Có thể vòng lặp diễn ra đủ chậm để một số `sleep` kết thúc trước khi chạm trần, builder/host áp dụng giới hạn khác, hoặc Engine/backend không hỗ trợ cấu hình theo mong đợi. Hãy kiểm tra `HostConfig.PidsLimit` và bộ đếm cgroup của container khi có, không tự tăng vòng lặp lên hàng nghìn tasks.

**Không thấy lỗi không chứng minh hệ thống thiếu bảo vệ.** Phải đọc trạng thái thực tế và xem quyền/cgroup của môi trường.

## 13. Thiết kế ứng dụng để không tạo quá nhiều tasks

### 13.1 Giới hạn concurrency ngay từ ứng dụng

Giới hạn PIDs là **lớp bảo vệ cuối**, không phải bộ điều phối công việc. Ứng dụng nên có:

- **Worker pool với kích thước tối đa hữu hạn**, thay vì spawn mỗi request.
- **Queue/backpressure:** khi quá tải, chờ có giới hạn hoặc trả `429`/`503` có chủ đích.
- **Timeout cho subprocess** và giới hạn số lệnh chạy đồng thời.
- **Cancellation:** request bị hủy thì công việc con có thể được dừng/thu hồi.
- **Retry có backoff và jitter:** không spawn worker liên tục trong vòng lặp lỗi.
- **Reaping/join:** thu hồi child processes, threads và các resource tương ứng.
- **Giới hạn runtime-specific:** số worker/thread theo cấu hình framework, task queue hoặc process manager.

### 13.2 Mô hình backpressure

```mermaid
flowchart TD
    REQUEST["Request / job mới"] --> CAP{"Worker pool còn chỗ?"}
    CAP -->|"Có"| EXEC["Giao vào worker hiện có"]
    CAP -->|"Không"| QUEUE{"Queue còn chỗ?"}
    QUEUE -->|"Có"| WAIT["Xếp hàng có timeout"]
    QUEUE -->|"Không"| REJECT["Từ chối hoặc giảm tải có kiểm soát"]
    EXEC --> DONE["Hoàn tất + trả worker"]
    WAIT --> CAP
    REJECT --> METRIC["Ghi metric và cảnh báo"]
    DONE --> METRIC
```

Không xây hệ thống bằng cách “mỗi request tạo một process rồi để kernel/Docker tự chặn khi đầy”. Khi PIDs cgroup chặn, nhiều chức năng cốt lõi đã có thể thất bại và quá trình phục hồi sẽ khó hơn.

### 13.3 Ví dụ các loại workload

| Runtime/workload | Nguồn phát sinh tasks thường gặp | Cần giới hạn |
| --- | --- | --- |
| Python web + Gunicorn | Master và worker processes; thread workers tùy cấu hình | Số workers/threads, request timeout, max requests và queue/backlog |
| Python `multiprocessing` | Process pool, tác vụ async dùng subprocess | Pool size, timeout, join, thu hồi process |
| Java/JVM | Java/native threads, compiler/GC/runtime background threads | Thread pools, executor queue, JVM/native memory, CPU quotas |
| Node.js | Worker threads, libuv thread pool, `child_process` | Worker pool/queue, concurrency và subprocess lifecycle |
| Shell/CI jobs | `xargs -P`, `make -j`, lệnh nền với `&` | Parallelism hữu hạn, `wait` và xử lý exit code |
| Go services | Goroutines không đồng nghĩa Linux threads 1:1; runtime vẫn tạo OS threads khi cần | Giới hạn goroutines/concurrency và đo OS threads thực tế |
| Image/video processing | Worker processes, codec threads, external encoder | Worker count, threads per encoder, memory và timeout |

Đừng suy ra “có 500 goroutines nên dùng 500 PIDs” hoặc “có một JVM process nên chỉ cần PIDs=2”. Phải đo những **Linux tasks thực tế** và hiểu chiến lược scheduling của runtime.

### 13.4 CPU quota có thể làm hành vi thay đổi

Ví dụ áp `--cpus 0.5` nhưng chương trình vẫn tạo 16 workers/threads, thì quota CPU bị chia nhỏ cho các tasks ấy. Tăng số worker không nhất thiết làm throughput tốt hơn, nhưng vẫn tốn PIDs, memory stacks và scheduling.

Tối ưu bằng cách kết hợp **concurrency hợp lý, CPU quota, memory limit và PIDs headroom**. Thử nghiệm dưới tải thật quan trọng hơn một công thức cố định.

## 14. Chẩn đoán sự cố cạn PIDs có hệ thống

### 14.1 Quy trình 7 bước

1. **Xác định đúng Engine/container:** `docker context show`, container name/ID và service đang ảnh hưởng.
2. **Xác nhận mức giới hạn:** `docker inspect .HostConfig.PidsLimit`; nếu có thể, đọc `pids.max`.
3. **Xem hiện tại và xu hướng:** `docker stats` / `pids.current` / dashboard history; đừng chỉ xem một snapshot.
4. **Tìm bằng chứng chạm trần:** so sánh `pids.events` trước/sau hoặc metrics tương ứng, cùng app logs có lỗi spawn/thread.
5. **Quan sát process tree từ ngoài:** `docker top`, host metrics, hoặc công cụ debug an toàn đã được chuẩn bị.
6. **Xác định nguyên nhân gốc:** worker pool mở rộng đúng tải, process leak, child không được reap, thread pool quá lớn hay giới hạn cha/host.
7. **Khắc phục có kiểm soát:** giới hạn concurrency, sửa lifecycle, điều chỉnh trần khi có dữ liệu, rollout và theo dõi sau sửa.

Nếu `docker exec` thất bại do hết PIDs, **đừng tăng quyền `--privileged` hoặc tắt bảo vệ chỉ để truy cập shell**. Hãy dùng các công cụ host-side có quyền phù hợp.

### 14.2 Phân biệt ba loại áp lực

| Dấu hiệu | Khả năng | Bằng chứng nên thu thập |
| --- | --- | --- |
| `pids.current` gần `pids.max` và `pids.events max` tăng | Đụng PIDs cgroup limit | Stats/inspect, cgroup counters, app lỗi fork |
| Memory tăng và `OOMKilled=true` | Áp lực bộ nhớ dẫn đến OOM | Memory cgroup, Docker state, kernel/app logs |
| CPU % cao, response chậm nhưng PIDs ổn định | CPU saturation/throttling hoặc code lỗi | `docker stats`, CPU throttle metrics, profiling |
| `pthread_create` lỗi nhưng PIDs còn thấp | Native memory, `nproc`, cgroup cha hoặc kernel limit | Native memory, per-UID limits, parent cgroup và host metrics |
| `docker exec` không hoạt động, PID1 vẫn chạy | Có thể hết PIDs hoặc trạng thái Engine/runtime khác | Host-side inspect/top, app logs, cgroup events |

Một sự cố có thể đồng thời chịu **nhiều giới hạn**, ví dụ thread leak làm tăng cả PIDs và memory. Đừng chỉ chỉnh một tham số rồi kết luận vấn đề đã được khắc phục.

### 14.3 Cấp cứu khi container không tạo được task mới

Thứ tự ưu tiên:

1. **Dừng khuếch đại:** tạm giảm traffic/job enqueue, chặn request kích hoạt bug nếu có thể.
2. **Thu thập bằng chứng:** số PIDs, giới hạn, log và thời điểm; tránh tạo thêm process vào cgroup đã đầy.
3. **Giải phóng công việc an toàn:** nếu ứng dụng có lệnh/API giảm worker hoặc shutdown sạch từ ngoài, dùng nó theo runbook.
4. **Tăng hạn mức tạm thời chỉ khi có cơ sở:** xem capacity host và cgroup cha; việc tăng trần có thể chỉ trì hoãn lỗi nếu code tiếp tục leak.
5. **Rollout bản sửa:** giới hạn concurrency, timeouts, reap children; tạo lại container theo cấu hình.
6. **Kiểm chứng phục hồi:** latency, throughput, healthcheck, `pids.current` và sự kiện từ chối tạo task phải ổn định.

Nếu ứng dụng đã mất khả năng phục hồi, restart/recreate có thể cần thiết, nhưng phải biết tác động đến in-flight jobs, volume và dữ liệu. Restart policy **không tự sửa** process leak; nếu lỗi tái diễn, container sẽ lại đạt trần.

## 15. Bảo mật: hạn chế tác động của fork bomb và resource exhaustion

### 15.1 PIDs limit là một lớp defense-in-depth

Một ứng dụng mở endpoint nhận dữ liệu không tin cậy có thể bị khai thác để khởi tạo nhiều child processes hoặc threads. PIDs controller làm giảm nguy cơ **một container** tiêu thụ quá nhiều task slots khi xảy ra lỗi hoặc bị tấn công.

Nhưng khả năng chống DoS còn phụ thuộc:

- Rate limiting và authentication/authorization ở API.
- Queue/backpressure và concurrency limits trong ứng dụng.
- Memory, CPU, I/O và network limits.
- Quyền runtime tối thiểu, không gắn Docker socket vào container không cần thiết.
- Phân tách tenants/containers và hạn mức ở cấp host/cgroup cha.
- Monitoring, alerting, khả năng cách ly và rollback.

Không có một tham số đơn lẻ bảo đảm container không thể gây ảnh hưởng đến host.

### 15.2 Không thử fork bomb không giới hạn

Việc chạy một đoạn script tự tạo bản sao liên tục có thể gây mất khả năng truy cập tới host, ảnh hưởng service khác và làm khó công việc phục hồi. Đối với đào tạo, **phép thử hữu hạn** với `--pids-limit` thấp, thời gian ngắn và Engine lab độc lập là đủ để quan sát hành vi.

Không kiểm tra “độ an toàn” của production bằng cách cố tạo thật nhiều tiến trình đến khi hệ thống ngừng đáp ứng. Thay vào đó, kiểm thử có ngân sách hữu hạn, kiểm soát tài nguyên và có người quản lý host.

### 15.3 Quyền và namespace không thay PIDs quota

Chạy container non-root là biện pháp tốt để giảm đặc quyền, nhưng **non-root không tự đặt quota tasks per-container**. Tương tự, PID namespace cô lập process visibility chứ không giới hạn số process mặc định.

Cấu hình `--pid=host` (nếu được hỗ trợ và cho phép) thay đổi mức cô lập **PID namespace**, không đồng nghĩa “bỏ mọi cgroup resource limits”. Tuy nhiên, chế độ này có rủi ro quan sát/tương tác process host và không nên dùng như biện pháp debug mặc định.

### 15.4 Kiểm soát sự phụ thuộc vào healthcheck

Một healthcheck là chương trình được Engine chạy định kỳ, có thể tiêu tốn thêm task slots nếu nó cần process/shell. Khi gần trần PIDs, healthcheck có thể thất bại do không fork được, làm container `unhealthy` dù PID 1 vẫn chạy.

Hãy thiết kế healthcheck:

- Nhẹ, có timeout và không tạo hàng loạt subprocess.
- Sử dụng công cụ có sẵn trong runtime image.
- Tránh thao tác nặng, không chạy migration/backup dưới dạng health probe.
- Có đủ PIDs headroom cho các tác vụ quản lý cần thiết.
- Kết hợp quan sát PIDs riêng; health status một mình không cho biết nguyên nhân.

## 16. Các lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `fork: Resource temporarily unavailable` | PIDs cap, per-UID nproc, parent cgroup hoặc host limit | So `pids.current/max/events`, kiểm tra `ulimit`/host limits |
| `docker stats` PIDS tăng mãi | Process/thread leak hoặc workload thực sự tăng | Quan sát theo thời gian, process tree, worker pool và request rate |
| Một JVM process nhưng PIDS rất cao | JVM/native threads được tính vào cgroup tasks | Đo Java thread count, tune pools/runtime và memory |
| `docker exec` không chạy nhưng PID 1 còn | Đụng hạn mức hoặc vấn đề runtime/host | Dùng `docker top`, `inspect`, host metrics; tránh exec liên tục |
| Container `unhealthy` khi PIDs gần trần | Probe không tạo được process hoặc app quá tải | Xem health log/cgroup, giảm tải và giữ headroom |
| Đặt `--cpus` thấp nhưng vẫn fork nhiều | CPU quota không giới hạn số tasks | Thêm PIDs limit và app concurrency cap |
| Đặt `--memory` nhưng process vẫn tăng | Memory limit không thay PIDs controller | Đo cả PIDs và memory, sửa process leak |
| Đặt `--ulimit nproc` tưởng là per-container | Theo UID và có ngoại lệ | Dùng `--pids-limit` cho cgroup container |
| `pids.current` thấp nhưng vẫn lỗi thread | Native memory, cgroup cha hoặc RLIMIT_NPROC | Kiểm tra parent/system limits, thread stack và app logs |
| Trần đặt quá thấp gây lỗi ngay khi startup | Runtime cần nhiều threads/helper | Đo peak hợp lệ rồi tăng trần theo capacity |
| Đã tăng trần nhưng lỗi lặp lại | Child leak/thread leak chưa được sửa | Sửa lifecycle, pool, timeout, backpressure |
| `--init` vẫn không hết leak | Init không giới hạn worker hoặc tự reap mọi child còn thuộc app | Thêm quản lý child trong app, áp PIDs quota |
| Restart liên tục vì lỗi tạo task | Startup script tạo nhiều worker vượt trần | Sửa worker count/config, kiểm tra restart policy |
| Cgroup file không có trong container | Backend khác, mount/cgroup namespace hạn chế | Quan sát từ host/metrics, xác minh Engine/cgroup version |
| `pids.events max` > 0 nhưng app hiện khỏe | Counter đã từng tăng trong quá khứ | So theo thời gian, đối chiếu thời điểm và PIDs current |
| Compose đã sửa `pids_limit` nhưng container còn cũ | Chưa áp cấu hình/recreate | `docker compose config`, triển khai lại đúng service, inspect |
| BuildKit build chạy quá nhiều process dù app có pids_limit | Giới hạn runtime không tự áp cho builder | Quản trị resource của builder/CI riêng, xem build concurrency |
| Một host vẫn cạn process dù từng container có quota | Tổng quotas, host tasks hoặc cgroup cha quá tải | Thiết kế host capacity, limits và reserved headroom |

### 16.1 Đừng nhầm sự cố tài nguyên với lỗi mạng

Một ứng dụng không thể spawn worker mới có thể trả timeout HTTP, khiến người vận hành tưởng Docker bridge hoặc DNS lỗi. Trước khi sửa firewall/network driver, xem CPU, memory, PIDs và application logs.

Ví dụ client nhận `503 Service Unavailable` trong khi container `running`; vấn đề có thể nằm ở worker pool/PIDs, không phải published port. Phải xác minh request đã đến ứng dụng và có log lỗi tạo task trước khi kết luận.

## 17. Quy trình thiết kế và triển khai giới hạn PIDs

Một quy trình thực tế có thể gồm:

1. **Phân loại workload:** web API, queue worker, Java service, data processor, CI job, shell helper.
2. **Đo baseline:** PID/thread count lúc idle, khi startup, tải peak hợp lệ và shutdown.
3. **Xác định concurrency hữu hạn:** tối đa worker, pool thread và subprocess; thêm queue/backpressure.
4. **Ước lượng trần và headroom:** đủ cho startup, probes, quản trị và đỉnh tải, nhưng không quá cao so với host.
5. **Cấu hình dưới dạng code:** `--pids-limit` hoặc Compose `pids_limit`, cùng CPU/memory limits phù hợp.
6. **Thử nghiệm tải hợp lệ:** ứng dụng phải đạt throughput/latency và không bị lỗi spawn trong tình huống dự kiến.
7. **Thử nghiệm lỗi hữu hạn:** đánh giá hành vi khi cgroup gần ngưỡng mà không tạo fork bomb.
8. **Thiết lập cảnh báo:** xu hướng PIDs, tỷ lệ sử dụng quota, tăng `pids.events max`, lỗi spawn và sức khỏe dịch vụ.
9. **Giới hạn quyền và tác động:** tránh Docker socket/privileged, đặt mức host/tenant phù hợp.
10. **Triển khai theo đợt:** canary/staging trước, theo dõi lại PIDs và rollback nếu limit quá thấp.
11. **Cập nhật runbook:** cách thu thập số liệu từ host khi `docker exec` không thể hoạt động.
12. **Rà soát định kỳ:** khi ứng dụng đổi runtime, thêm worker, bật thread pool mới hoặc thay cấu hình cgroup/backend.

Một giới hạn tốt là giới hạn **được đo và kiểm thử**, không phải số chép từ một Dockerfile khác.

## 18. Checklist nghiệm thu

### Trước khi triển khai

- [ ] Đã xác nhận môi trường **Linux containers** hỗ trợ PIDs controller.
- [ ] Đã hiểu PID namespace khác PIDs cgroup limit.
- [ ] Đã đo số tasks, gồm cả **threads**, trong tải bình thường và peak.
- [ ] Đã cấu hình worker/process/thread pool có trần hữu hạn.
- [ ] Đã xác định headroom cho init, healthcheck, exec và shutdown.
- [ ] Đã cấu hình `--pids-limit` hoặc `pids_limit` trong manifest triển khai.
- [ ] Có thêm CPU/memory limits và host capacity plan phù hợp.
- [ ] Đã kiểm tra hành vi ứng dụng khi không tạo được task mới.
- [ ] Đã xác nhận không dùng `--ulimit nproc` thay thế một cách nhầm lẫn.
- [ ] Đã thiết lập metric, logging và alert khi áp lực PIDs tăng.
- [ ] Không có script không giới hạn số subprocess; không dùng fork bomb để test.

### Sau khi triển khai

- [ ] `docker inspect` xác nhận cấu hình PidsLimit đang áp dụng.
- [ ] `docker stats` cho thấy PIDS phù hợp với tải thực tế.
- [ ] Nếu có quyền đọc, `pids.current`/`pids.max` đúng dự kiến.
- [ ] `pids.events max` không tăng bất thường trong tải hợp lệ.
- [ ] Healthcheck và lệnh quản trị vẫn chạy được với headroom.
- [ ] Container khởi động/dừng/recreate được và thu hồi child processes đúng.
- [ ] Service đáp ứng throughput/latency, không gặp lỗi fork/thread create.
- [ ] Có alert về xu hướng tăng PIDs kéo dài hoặc áp sát ngưỡng.
- [ ] Runbook sự cố có cách xử lý **không phụ thuộc docker exec**.
- [ ] Những thay đổi trong Compose/deployment được version-control và kiểm chứng sau rollout.

## 19. Câu hỏi tự kiểm tra

1. **PID namespace có tự giới hạn số process được tạo không?** Không. Nó chủ yếu tách góc nhìn PID; trần tasks cần cgroups/giới hạn tài nguyên.
2. **`--pids-limit` giới hạn chỉ process mà không tính threads?** Không. PIDs controller tính Linux tasks, nên thread cũng dùng quota.
3. **Vì sao container có một process Java nhưng PIDS vẫn cao?** Vì JVM có nhiều native threads được kernel tính là tasks.
4. **Nếu đạt `pids.max`, Docker có tự kill một worker cũ không?** Không. Kernel thường từ chối tạo task mới; các task cũ vẫn chạy.
5. **`--memory` có thay thế `--pids-limit` không?** Không. Đây là hai chiều tài nguyên khác nhau.
6. **`--cpus 0.5` có ngăn ứng dụng tạo 1.000 threads không?** Không tự ngăn. CPU quota không đặt trần thread count.
7. **`--ulimit nproc` và `--pids-limit` khác nhau thế nào?** `nproc` liên quan real UID và ngoại lệ của Linux; PIDs cgroup áp quota theo nhóm tasks.
8. **`--init` có chống fork bomb không?** Không. Init giúp reaping/forward signals, còn quota và app concurrency là các cơ chế khác.
9. **Vì sao healthcheck có thể thất bại khi PIDs cap đầy?** Probe cần tạo task để chạy; việc spawn có thể bị từ chối.
10. **`docker top` hữu ích gì khi `docker exec` thất bại?** Xem process từ phía Engine/host mà không cần khởi tạo shell trong container.
11. **`pids.current` thể hiện điều gì?** Số tasks hiện được tính trong cgroup và các cgroup con theo cơ chế controller.
12. **`pids.events max` tăng có ý nghĩa gì?** Có sự kiện không thể tạo thêm task do hạn mức PIDs tương ứng; cần đối chiếu thời gian và trạng thái.
13. **`fork: Resource temporarily unavailable` có chắc là lỗi `--pids-limit` không?** Không. Cần xem cả memory, `nproc`, cgroup cha và giới hạn hệ thống.
14. **Vì sao không nên chạy fork bomb không giới hạn để test?** Có thể làm host mất khả năng đáp ứng và ảnh hưởng các workload khác; bài lab hữu hạn là đủ.
15. **Giới hạn 64 có luôn phù hợp cho Java service không?** Không. JVM có thể cần nhiều threads; phải đo peak thực tế.
16. **Một process leak được xử lý bền vững bằng cách tăng giới hạn từ 64 lên 1.024 không?** Không. Nó chỉ trì hoãn chạm trần và tăng nguy cơ host bị ảnh hưởng.
17. **Compose dùng thuộc tính gì để giới hạn tasks ở mức container?** `pids_limit` trên service khi môi trường hỗ trợ.
18. **Vì sao cgroup cha vẫn có thể chặn tạo task dù container chưa đạt pids.max riêng?** Vì giới hạn có tính phân cấp và host còn các hạn mức khác.
19. **Chạy container non-root có loại bỏ nhu cầu đặt PIDs limit không?** Không. User không đặc quyền vẫn có thể tạo nhiều process/thread.
20. **Backpressure giúp gì?** Giữ hàng đợi/concurrency có kiểm soát và từ chối/giảm tải thay vì tạo vô hạn workers.
21. **Khi app nhận `SIGTERM`, vì sao nên xử lý child processes?** Để hoàn tất/huỷ công việc, tránh process tồn tại không kiểm soát và đảm bảo shutdown sạch.
22. **`docker stats PIDS` có đủ để khẳng định leak không?** Không. Cần lịch sử theo tải, process tree và bằng chứng lifecycle.
23. **BuildKit có tự bị giới hạn bởi `pids_limit` của service runtime không?** Không. Builder và container runtime có phạm vi resource riêng.
24. **Vì sao cần giữ headroom cho quản trị?** Vì `docker exec`, healthcheck, shell/helper và shutdown có thể cần task slots.
25. **Một rollout giới hạn PIDs đã đạt khi nào?** Khi ứng dụng chạy đúng ở peak hợp lệ, không có lỗi spawn, có bộ đếm/alert và có kịch bản khôi phục đã thử.

**Ghi nhớ:** **PID namespace giúp cô lập góc nhìn tiến trình; PIDs cgroup controller giúp giới hạn số Linux tasks (cả process và thread)** mà container có thể tạo. `--pids-limit` và Compose `pids_limit` là lớp bảo vệ hữu ích trước process/thread explosion, nhưng không thay thế worker pool hữu hạn, backpressure, reaping child processes, giới hạn CPU/RAM và giám sát. Hãy đo tải thật, đặt ngưỡng có headroom, kiểm chứng bằng `docker stats`/`inspect`/cgroup metrics và ứng phó từ phía Engine khi container không còn khả năng tạo process mới.

